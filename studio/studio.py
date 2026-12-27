#!/usr/bin/env python3
"""studio: the production line for agent-made films. Standard library + ffmpeg only.

  studio.py init   PROJECT --clips DIR --song FILE --brief FILE
  studio.py status PROJECT
  studio.py check  PROJECT STAGE          stages: brief log music screenplay rough final review
  studio.py note   PROJECT KIND TEXT --who NAME [--data JSON] [--file PATH ...]
                                          kinds: start done decision problem fix lesson cost human
  studio.py journal PROJECT               writes JOURNAL.md, the whole production in order
  studio.py sha    PROJECT                fingerprint of the finished film, for the reviewer
  studio.py gate   PROJECT GATE approve|changes --by NAME [--note TEXT]     gates: screenplay rough final

A stage can only pass once everything before it has passed, and an approval is tied to the exact files
approved: change the screenplay and its approval is void. Every check and gate writes itself into the journal.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

STAGES = ["brief", "log", "music", "screenplay", "rough", "final", "review"]
# gate -> the files whose exact contents the client approved
GATES = {"screenplay": ["screenplay/SCREENPLAY.md", "screenplay/shots.json"],
         "rough": ["edit/rough.json", "edit/rough.mp4"],
         "final": ["out/film.mp4"]}
BEFORE = {"rough": ["screenplay"], "final": ["screenplay", "rough"], "review": ["screenplay", "rough"]}
KINDS = ["start", "done", "decision", "problem", "fix", "lesson", "cost", "human"]
TAIL = 0.15  # seconds a film may differ from its timeline


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    p = run(["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt:format=duration", "-of", "json", str(path)])
    return json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip() else {}


def duration(path):
    return float(probe(path).get("format", {}).get("duration", 0))


def load(path, errors):
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        errors.append(f"missing {path}")
    except json.JSONDecodeError as e:
        errors.append(f"{path} is not valid JSON: {e}")


def digest(root, files):
    h = hashlib.sha256()
    for f in files:
        p = root / f
        if not p.is_file():
            return None
        h.update(f.encode() + b"\0")
        with p.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
    return h.hexdigest()


def state(root):
    p = root / "state.json"
    return json.loads(p.read_text()) if p.is_file() else {"gates": {}, "history": []}


def approved(root, gate):
    g = state(root)["gates"].get(gate)
    return bool(g and g["decision"] == "approve" and g["sha"] == digest(root, GATES[gate]))


def record(root, kind, who, text, **extra):
    """Append one event. Events are never edited or removed."""
    e = {"at": extra.pop("at", None) or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "kind": kind, "who": who, "text": text}
    e.update({k: v for k, v in extra.items() if v})
    with (root / "journal.jsonl").open("a") as f:
        f.write(json.dumps(e, ensure_ascii=False) + "\n")


def clips(root):
    out = {}
    for line in (root / "clips.tsv").read_text().splitlines()[1:]:
        name, dur, *_ = line.split("\t")
        out[name] = float(dur)
    return out


def check_shots(shots, clip_len, total, motifs=()):
    """The rules every cut list must obey. Returns (errors, stats)."""
    err, pieces, blocks = [], {}, {}
    if not shots:
        return ["no shots"], {}
    t = 0.0
    for i, s in enumerate(shots):
        sid = s.get("id", f"#{i + 1}")
        try:
            t0, t1 = float(s["t0"]), float(s["t1"])
        except (KeyError, TypeError, ValueError):
            err.append(f"{sid}: needs numeric t0 and t1")
            continue
        if abs(t0 - t) > 0.021:
            err.append(f"{sid}: starts at {t0:.2f}, but the previous shot ends at {t:.2f}")
        if t1 <= t0:
            err.append(f"{sid}: ends before it starts")
        t = t1
        sources = s.get("sources", [])
        if not sources and not s.get("graphic"):
            err.append(f'{sid}: no sources (set "graphic" to say what is on screen instead)')
        for src in sources:
            c = src.get("clip")
            if c not in clip_len:
                err.append(f"{sid}: unknown clip {c}")
                continue
            a, b = float(src.get("in", -1)), float(src.get("out", -1))
            if not 0 <= a < b <= clip_len[c] + 0.05:
                err.append(f"{sid}: {c} {a:.2f}-{b:.2f} is outside the clip (0-{clip_len[c]:.2f})")
            pieces.setdefault(c, []).append((a, b, i, sid))
            runs = blocks.setdefault(c, [])
            if runs and i - runs[-1][1] <= 1:
                runs[-1][1] = i
            else:
                runs.append([i, i])
    for c, ps in pieces.items():
        ps.sort()
        for (a0, b0, i0, s0), (a1, b1, i1, s1) in zip(ps, ps[1:]):
            # neighbours may share frames: that is a transition, not a repeat
            if a1 < b0 - 0.02 and abs(i0 - i1) > 1:
                err.append(f"repeat: {s0} and {s1} both show {c} {a1:.2f}-{min(b0, b1):.2f}")
        if len(blocks[c]) > 1 and c not in motifs:
            err.append(f"repeat: {c} comes back in {len(blocks[c])} separate places; allowed only for an approved motif")
    if abs(t - total) > TAIL:
        err.append(f"shots end at {t:.2f}, the film should end at {total:.2f}")
    lens = sorted(float(s["t1"]) - float(s["t0"]) for s in shots if "t0" in s and "t1" in s)
    return err, {"shots": len(shots), "clips": len(pieces), "shortest": round(lens[0], 2),
                 "median": round(lens[len(lens) // 2], 2), "longest": round(lens[-1], 2)}


def on_music(shots, music):
    """Share of cuts within a frame and a half of a measured musical event."""
    marks = sorted(float(x) for k in ("beats", "bars", "hits") for x in music.get(k, []))
    cuts = [float(s["t0"]) for s in shots[1:]]
    if not marks or not cuts:
        return 0.0
    return sum(min(abs(c - m) for m in marks) <= 0.05 for c in cuts) / len(cuts)


def check_film(path, total, errors, notes, full):
    info = probe(path)
    if not info:
        errors.append(f"missing or unreadable {path}")
        return
    d = float(info["format"]["duration"])
    if abs(d - total) > TAIL:
        errors.append(f"{path.name} runs {d:.2f} s, expected {total:.2f}")
    kinds = {s["codec_type"]: s for s in info["streams"]}
    if "audio" not in kinds:
        errors.append(f"{path.name} has no sound")
    v = kinds.get("video", {})
    if full and (v.get("width"), v.get("height"), v.get("pix_fmt"), v.get("codec_name")) != (1920, 1080, "yuv420p", "h264"):
        errors.append(f"{path.name} must be 1920x1080 H.264 yuv420p, got {v}")
    r = run(["ffmpeg", "-nostdin", "-hide_banner", "-threads", "2", "-i", str(path), "-vf",
             "scale=320:-2,blackdetect=d=0.1:pix_th=0.06:pic_th=0.999,freezedetect=n=-60dB:d=1", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r):
        notes.append(f"black {float(a):.2f}-{float(b):.2f} s: is it intended?")
    for a in re.findall(r"freeze_start: ([\d.]+)", r):
        notes.append(f"picture frozen from {float(a):.2f} s: is it intended?")
    loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", r)
    peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)
    if loud:
        notes.append(f"loudness {loud[-1]} LUFS, true peak {peak[-1] if peak else '?'} dBFS")
    if full and peak and float(peak[-1]) > -0.5:
        errors.append(f"true peak {peak[-1]} dBFS will clip; keep it at or under -1")


def lookalikes(path, shots, motifs=()):
    """Shots far apart that look the same on screen, whatever the cut list says."""
    n = 32 * 18
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(path), "-vf",
                          "fps=10,scale=32:18,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    thumbs = []
    for s in shots:
        k = int((float(s["t0"]) + float(s["t1"])) / 2 * 10) * n
        f = raw[k:k + n]
        if len(f) < n:
            continue
        m = sum(f) / n
        v = [x - m for x in f]
        e = sum(x * x for x in v) ** 0.5
        if e / n ** 0.5 > 6:  # skip near-flat frames, where everything matches everything
            thumbs.append((s, [x / e for x in v]))
    out = []
    for i, (a, va) in enumerate(thumbs):
        for b, vb in thumbs[i + 1:]:
            ca, cb = ({x["clip"] for x in s.get("sources", [])} for s in (a, b))
            if float(b["t0"]) - float(a["t1"]) < 1 or (ca & cb and ca & cb <= set(motifs)):
                continue
            r = sum(x * y for x, y in zip(va, vb))
            if r > 0.95:
                out.append(f"{a['id']} ({float(a['t0']):.1f} s) and {b['id']} ({float(b['t0']):.1f} s) look alike ({r:.2f})")
    return out


def check(root, stage):
    errors, notes = [], []
    for g in BEFORE.get(stage, []):
        if not approved(root, g):
            errors.append(f"the client has not approved the current {g}")
    if stage == "brief":
        for f in ("BRIEF.md", "clips.tsv"):
            if not (root / f).is_file() or not (root / f).stat().st_size:
                errors.append(f"missing {f}")
        return errors, notes
    clip_len = clips(root)
    if stage == "log":
        moments = 0
        for c, d in clip_len.items():
            log = load(root / "log" / f"{c}.json", errors)
            if not log:
                continue
            if not log.get("summary"):
                errors.append(f"log/{c}.json: no summary")
            for m in log.get("moments", []):
                if not 0 <= float(m.get("in", -1)) < float(m.get("out", -1)) <= d + 0.05:
                    errors.append(f"log/{c}.json: moment {m.get('in')}-{m.get('out')} is outside 0-{d:.2f}")
                moments += 1
            if not log.get("moments") and not log.get("unusable"):
                errors.append(f"log/{c}.json: no moments, and no reason given in \"unusable\"")
        notes.append(f"{len(clip_len)} clips, {moments} usable moments")
        return errors, notes
    music = load(root / "music" / "map.json", errors) or {}
    total = float(music.get("film_duration", 0))
    if stage == "music" or not total:
        for k in ("film_duration", "beats", "bars", "hits", "sections"):
            if not music.get(k):
                errors.append(f"music/map.json: missing {k}")
        for k in ("beats", "bars", "hits"):
            v = music.get(k, [])
            if v != sorted(v) or any(not 0 <= x <= total for x in v):
                errors.append(f"music/map.json: {k} must be in order and inside the film")
        song = root / "music" / "song.wav"
        if not song.is_file():
            errors.append("missing music/song.wav (the edit of the song the film is cut to)")
        elif abs(duration(song) - total) > 0.05:
            errors.append(f"music/song.wav runs {duration(song):.2f} s, map.json says {total:.2f}")
        return errors, notes
    play = load(root / "screenplay" / "shots.json", errors) or {}
    motifs = play.get("motifs", [])
    if stage == "screenplay":
        if not (root / "screenplay" / "SCREENPLAY.md").is_file():
            errors.append("missing screenplay/SCREENPLAY.md")
        shots = play.get("shots", [])
    else:
        cut = "rough.json" if stage == "rough" else "timeline.json"
        shots = (load(root / "edit" / cut, errors) or {}).get("shots", [])
    e, stats = check_shots(shots, clip_len, total, motifs)
    errors += e
    notes.append(f"cut list: {stats}; {on_music(shots, music):.0%} of cuts on the music; motifs: {motifs or 'none'}")
    if stage == "rough":
        check_film(root / "edit" / "rough.mp4", total, errors, notes, full=False)
    if stage in ("final", "review"):
        film = root / "out" / "film.mp4"
        check_film(film, total, errors, notes, full=True)
        if film.is_file():
            notes += lookalikes(film, shots, motifs)
    if stage == "review":
        rs = sorted((root / "review").glob("review-*.json"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))
        rev = load(rs[-1], errors) if rs else errors.append("missing review/review-1.json")
        if rev:
            if rev.get("film_sha") != digest(root, GATES["final"]):
                errors.append(f"{rs[-1].name} is about a different version of the film")
            if rev.get("verdict") != "pass":
                errors.append(f"{rs[-1].name}: the reviewer asks for changes")
    return errors, notes


def cmd_init(a):
    root = Path(a.project)
    if (root / "clips.tsv").exists():
        sys.exit(f"{root} already holds a project")
    files = sorted(p for p in Path(a.clips).iterdir() if p.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".mpg", ".mpeg"})
    if not files:
        sys.exit(f"no video files in {a.clips}")
    for d in ("clips", "log", "music", "screenplay", "edit", "out", "review"):
        (root / d).mkdir(parents=True, exist_ok=True)
    rows = ["name\tseconds\twidth\theight\tfps\tsound"]
    for p in files:
        info = probe(p)
        v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), None)
        if not v:
            print(f"skipped, no picture: {p.name}", file=sys.stderr)
            continue
        n, m = (int(x) for x in v["r_frame_rate"].split("/"))
        (root / "clips" / p.name).symlink_to(p.resolve())
        sound = "yes" if any(s["codec_type"] == "audio" for s in info["streams"]) else "no"
        rows.append(f"{p.name}\t{float(info['format']['duration']):.3f}\t{v['width']}\t{v['height']}\t{n / m:.3f}\t{sound}")
    (root / "clips.tsv").write_text("\n".join(rows) + "\n")
    (root / "music" / ("source" + Path(a.song).suffix)).symlink_to(Path(a.song).resolve())
    (root / "BRIEF.md").write_text(Path(a.brief).read_text())
    (root / "state.json").write_text(json.dumps({"gates": {}, "history": []}, indent=1))
    record(root, "start", "studio", f"project opened with {len(rows) - 1} clips")
    print(f"{len(rows) - 1} clips ready in {root}")


def cmd_check(a):
    root = Path(a.project)
    errors, notes = check(root, a.stage)
    record(root, "check", "studio", f"{a.stage}: {'not ready' if errors else 'ok'}", notes=notes, errors=errors[:10])
    for n in notes:
        print("note:", n)
    for e in errors[:40]:
        print("FAIL:", e)
    if len(errors) > 40:
        print(f"FAIL: ...and {len(errors) - 40} more")
    print(f"{a.stage}: {'not ready' if errors else 'ok'}")
    sys.exit(bool(errors))


def cmd_gate(a):
    root = Path(a.project)
    if a.decision == "approve":
        errors, _ = check(root, {"final": "review"}.get(a.gate, a.gate))
        if errors:
            sys.exit("cannot approve yet:\n  " + "\n  ".join(errors[:20]))
    sha = digest(root, GATES[a.gate])
    if not sha:
        sys.exit(f"nothing to decide on: {', '.join(GATES[a.gate])}")
    st = state(root)
    entry = {"gate": a.gate, "decision": a.decision, "by": a.by, "note": a.note, "sha": sha,
             "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    st["gates"][a.gate] = entry
    st["history"].append(entry)
    tmp = root / "state.json.tmp"
    tmp.write_text(json.dumps(st, indent=1))
    os.replace(tmp, root / "state.json")
    record(root, "gate", a.by, f"{a.gate}: {a.decision}", note=a.note, sha=sha[:12])
    print(f"{a.gate}: {a.decision} by {a.by}")


def cmd_note(a):
    root = Path(a.project)
    kept = []
    for f in a.file:  # keep the evidence with the entry: briefs given to agents, their reports, stills
        src = Path(f)
        dst = root / "journal" / f"{time.strftime('%m%d-%H%M%S', time.gmtime())}-{src.name}"
        dst.parent.mkdir(exist_ok=True)
        shutil.copy2(src, dst)
        kept.append(str(dst.relative_to(root)))
    record(root, a.kind, a.who, a.text, at=a.at, data=json.loads(a.data) if a.data else None, files=kept)


def cmd_journal(a):
    root = Path(a.project)
    events = sorted((json.loads(x) for x in (root / "journal.jsonl").read_text().splitlines()), key=lambda e: e["at"])
    total = {}
    for e in events:
        for k, v in (e.get("data") or {}).items():
            if isinstance(v, (int, float)):
                total[k] = total.get(k, 0) + v
    out = ["# Production journal", "", "Totals: " + (", ".join(f"{k} {v:,}" for k, v in total.items()) or "none recorded"), ""]
    day = None
    for e in events:
        if e["at"][:10] != day:
            day = e["at"][:10]
            out += [f"## {day} (UTC)", ""]
        extra = [e["note"]] if e.get("note") else []
        extra += [f"FAIL: {x}" for x in e.get("errors", [])] + e.get("notes", [])
        extra += [", ".join(f"{k} {v:,}" if isinstance(v, (int, float)) else f"{k} {v}" for k, v in e["data"].items())] if e.get("data") else []
        extra += [f"kept: {x}" for x in e.get("files", [])]
        out.append(f"- **{e['at'][11:16]} {e['kind']}** ({e['who']}) {e['text']}")
        out += [f"  - {x}" for x in extra]
    (root / "JOURNAL.md").write_text("\n".join(out) + "\n")
    print(root / "JOURNAL.md")


def cmd_status(a):
    root = Path(a.project)
    for s in STAGES:
        errors, _ = check(root, s)
        gate = ""
        if s in GATES:
            g = state(root)["gates"].get(s)
            gate = "  gate: " + ("approved by " + g["by"] if approved(root, s) else "changes asked" if g and g["decision"] == "changes"
                                 else "approval void, files changed" if g else "waiting for the client")
        print(f"{'ok ' if not errors else '...'} {s:<11}{gate}{'  ' + errors[0] if errors else ''}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("init"); p.add_argument("project"); p.set_defaults(f=cmd_init)
    for o in ("--clips", "--song", "--brief"):
        p.add_argument(o, required=True)
    p = sub.add_parser("status"); p.add_argument("project"); p.set_defaults(f=cmd_status)
    p = sub.add_parser("note"); p.add_argument("project"); p.add_argument("kind", choices=KINDS); p.add_argument("text"); p.set_defaults(f=cmd_note)
    p.add_argument("--who", required=True); p.add_argument("--data"); p.add_argument("--file", action="append", default=[]); p.add_argument("--at")
    p = sub.add_parser("journal"); p.add_argument("project"); p.set_defaults(f=cmd_journal)
    p = sub.add_parser("sha"); p.add_argument("project"); p.set_defaults(f=lambda a: print(digest(Path(a.project), GATES["final"])))
    p = sub.add_parser("check"); p.add_argument("project"); p.add_argument("stage", choices=STAGES); p.set_defaults(f=cmd_check)
    p = sub.add_parser("gate"); p.add_argument("project"); p.add_argument("gate", choices=GATES)
    p.add_argument("decision", choices=["approve", "changes"]); p.add_argument("--by", required=True); p.add_argument("--note", default="")
    p.set_defaults(f=cmd_gate)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
