#!/usr/bin/env python3
"""studio: the production line for agent-made films. Standard library + ffmpeg only.

  studio.py setup                         installs the measuring tools in their own place; prints the Python to use and this machine's limits
  studio.py init   PROJECT --clips DIR [--song FILE] [--voice FILE] [--brief FILE|TEXT] [--hand-over GATE,GATE] [--no-directions]
                                          the song may lie among the clips; --hand-over names the gates a stand-in may decide;
                                          --no-directions only when the client already said exactly which film it is
  studio.py status PROJECT                where the film stands, the client's last words and the last decisions: enough for a new producer to go on
  studio.py client [TEXT]                 what is known of the client's taste, from film to film; with TEXT, adds to it
  studio.py check  PROJECT STAGE          stages: brief log directions music screenplay rough final review
  studio.py twins  PROJECT                finds the same footage hiding in two clips; writes log/twins.json
  studio.py sketch PROJECT [ID ...]       plays the directions in directions/directions.json as short moving sketches, and all of them in one film
  studio.py changes PROJECT               after a round of changes: lays the new film beside the one the client saw, shot by shot
  studio.py kit    PROJECT                puts the render kit in edit/src/, with the approved screenplay already playing as plain cuts
  studio.py sheet  FILM OUT.jpg [--from S --to S --count N]     frames of a film in order, to judge it by eye
  studio.py sheet  FILM OUT.jpg --every --from S --to S         every frame, large, eight to a sheet: for fast moments
                                          (clips recorded in HDR or a camera's log curve are shown as they are meant to look)
  studio.py colour PROJECT CLIP|all KIND  says how clips were recorded, when the files do not: sdr hlg pq slog3 vlog ... or a .cube file
  studio.py voice  PROJECT [RECORDING] [--script FILE] [--fresh]
                                          a voiceover: finds its words, keeps the best take of each line, cleans it, writes voice/ and the
                                          subtitles. A later recording takes the times of the first, so the picture stays in step
  studio.py note   PROJECT KIND TEXT --who NAME [--data JSON] [--file PATH ...]
                                          kinds: start done decision problem fix lesson cost human
  studio.py journal PROJECT               writes JOURNAL.md, the whole production in order
  studio.py sha    PROJECT                fingerprint of the finished film, for the reviewer
  studio.py gate   PROJECT GATE approve|changes --by NAME [--note TEXT]     gates: directions screenplay rough final
                                          at the directions, --pick A (or A+C) says which; "changes" at rough or final opens a round, see rounds.py

A stage can only pass once everything before it has passed, and an approval is tied to the exact files
approved: change the screenplay and its approval is void. Every check and gate writes itself into the journal.
"""
import argparse, hashlib, json, math, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from operator import mul
from pathlib import Path

import rounds

STAGES = ["brief", "log", "directions", "music", "screenplay", "rough", "final", "review"]
# gate -> the files whose exact contents the client approved
GATES = {"directions": ["directions/directions.json", "directions/directions.mp4"],
         "screenplay": ["screenplay/SCREENPLAY.md", "screenplay/shots.json"],
         "rough": ["edit/rough.json", "edit/rough.mp4"],
         "final": ["out/film.mp4"]}
BEFORE = {"music": ["directions"], "screenplay": ["directions"], "rough": ["directions", "screenplay"], "final": ["directions", "screenplay", "rough"],
          "review": ["directions", "screenplay", "rough"]}
KINDS = ["start", "done", "decision", "problem", "fix", "lesson", "cost", "human"]
W, H = 32, 18  # size of the pictures used for comparing frames
VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".mpg", ".mpeg", ".avi", ".mts", ".mxf"}
SOUND = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".aif", ".aiff"}
WORDS = {".srt", ".vtt", ".ass", ".txt", ".md", ".cube"}
TAIL = 0.15  # seconds a film may differ from its timeline


def run(cmd, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)


def probe(path):
    p = run(["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,color_transfer:stream_tags:format=duration:format_tags", "-of", "json", str(path)])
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


LOGS = {r"s-?log-?3\W*s-?gamut-?3(?!\W*cine)": "slog3-sgamut3", r"s-?log-?3": "slog3", r"\bv-?log\b": "vlog", r"f-?log-?2": "flog2", r"\bf-?log\b": "flog",
        r"\bn-?log\b": "nlog", r"c(anon)?[- ]?log-?3": "clog3", r"\bd-?log\b(?![- ]?m)": "dlog", r"apple\W?log": "applelog"}


def recorded_as(path, info):
    """How a clip's colour was recorded: from what the file says, or a guess with a question mark from what the picture looks like."""
    v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), {})
    kind = {"arib-std-b67": "hlg", "smpte2084": "pq"}.get(v.get("color_transfer"))
    if kind:
        return kind
    said = json.dumps([v.get("tags", {}), info.get("format", {}).get("tags", {})])
    with open(path, "rb") as f:                         # Sony writes it into the file, near one of its ends
        ends = f.read(1 << 21)
        f.seek(max(0, path.stat().st_size - (1 << 21)))
        ends += f.read()
    sony = [m.decode() for m in re.findall(rb'Capture(?:GammaEquation|ColorPrimaries)"\s+value="([^"]{3,30})"', ends)]
    side = path.with_name(path.stem + "M01.XML")        # or beside it
    sony += re.findall(r'Capture(?:GammaEquation|ColorPrimaries)"\s+value="([^"]{3,30})"', side.read_text(errors="replace")) if side.is_file() else []
    for text in (" ".join(sony), said):
        for pattern, name in LOGS.items():
            if re.search(pattern, text, re.I):
                return name
    d, n = float(info["format"].get("duration", 0)), 6
    lum, tone = [], []
    for i in range(n):
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{d * (i + .5) / n:.3f}", "-i", str(path), "-frames:v", "1", "-vf",
                              "scale=64:36:flags=area,format=rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
        px = list(zip(raw[::3], raw[1::3], raw[2::3]))
        lum += [(a + 2 * b + c) / 4 for a, b, c in px]
        tone += [max(p) - min(p) for p in px]
    if not lum:
        return "sdr"
    if sum(tone) / len(tone) < 2.5:                                     # black and white: no log curve does that
        return "sdr"
    lum.sort()
    low, high = lum[len(lum) // 50], lum[-1 - len(lum) // 50]
    return "sdr?" if low > 28 and high < 205 and sum(tone) / len(tone) < 32 else "sdr"      # nothing dark, nothing bright, little colour


def recorded(root):
    rows = [x.split("\t") for x in (root / "clips.tsv").read_text().splitlines()]
    return {x[0]: x[rows[0].index("colour")] for x in rows[1:]} if "colour" in rows[0] else {}


def tools():
    """the Python that `setup` made, or this one"""
    home = Path(os.environ.get("STUDIO_HOME") or Path.home() / ".cache" / "studio") / "venv"
    py = home / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(py) if py.is_file() else sys.executable


def seen_right(film):
    """the filter that makes a clip of a project look as meant, or nothing, and the folder ffmpeg must run in"""
    film = Path(film).absolute()
    root = film.parent.parent
    kind = recorded(root).get(film.name, "sdr").rstrip("?") if film.parent.name == "clips" and (root / "clips.tsv").is_file() else "sdr"
    if kind == "sdr":
        return "", None
    cubes = root / "log" / "colour"
    cubes.mkdir(parents=True, exist_ok=True)
    out = cubes / f"{hashlib.sha1(kind.encode()).hexdigest()[:8]}.cube"
    if not out.is_file():
        r = run([tools(), str(Path(__file__).parent / "kit" / "curves.py"), str(root / kind) if kind.endswith(".cube") else kind, str(out)])
        if r.returncode:
            sys.exit(f"cannot show {film.name} as {kind}: {(r.stderr or r.stdout).strip().splitlines()[-1]}. Run `studio.py setup` first?")
    matrix = "in_color_matrix=bt2020:" if kind in ("hlg", "pq") else ""
    return f"scale={matrix}flags=accurate_rnd,format=gbrp12le,lut3d=file={out.name},", cubes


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


def sketched(root):
    """Films opened before there were directions, and those whose client knew exactly what they wanted, go straight to the screenplay."""
    return bool(state(root).get("directions") or (root / "directions" / "directions.json").is_file())


def sketch_id(root, d):
    """changes with everything a sketch is made of: its plan, its pictures, its own scenes, and the sound under it"""
    h = hashlib.sha256(json.dumps(d, sort_keys=True).encode())
    images = [root / s["image"] for s in d.get("shots", []) if s.get("image")]
    sound = [root / d[k] for k in ("sound", "song") if d.get(k)][:1] or sorted((root / "music").glob("source.*"))
    sound += [root / "voice" / "voice.wav"] if d.get("voice_from") is not None else []
    for p in [*sorted((root / "directions" / str(d.get("id"))).glob("*.py")), *images, *sound]:
        if p.is_file():
            h.update(p.name.encode() + p.read_bytes())
    return h.hexdigest()[:16]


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


def thumbs(path, fps, start=None, length=None):
    """Tiny grey pictures of a video, one bytes object of W*H per frame."""
    seek = (["-ss", str(start)] if start is not None else []) + (["-t", str(length)] if length is not None else [])
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", *seek, "-i", str(path), "-vf",
                          f"fps={fps},scale={W}:{H},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    return [raw[i:i + W * H] for i in range(0, len(raw) - W * H + 1, W * H)]


def unit(frame):
    """Brightness removed and scaled to length 1, so two frames compare by a dot product. None if nearly flat."""
    m = sum(frame) / len(frame)
    v = [x - m for x in frame]
    e = sum(x * x for x in v) ** 0.5
    return [x / e for x in v] if e / len(v) ** 0.5 > 7 else None


def fingerprint(frame):
    """64 bits: is each of 8x8 areas brighter than the one to its right?"""
    cell = [[0.0] * 9 for _ in range(8)]
    for y in range(8):
        ys = range(y * H // 8, max((y + 1) * H // 8, y * H // 8 + 1))
        for x in range(9):
            xs = range(x * W // 9, (x + 1) * W // 9)
            cell[y][x] = sum(frame[j * W + i] for j in ys for i in xs) / (len(ys) * len(xs))
    bits = 0
    for row in cell:
        for a, b in zip(row, row[1:]):
            bits = bits << 1 | (a > b)
    return bits


def find_twins(frames, fps):
    """frames: {clip: [frame, ...]}. Returns [[clip, from, to, other clip, from, to], ...]."""
    items, bands = [], {}
    for clip, fs in sorted(frames.items()):
        for i, f in enumerate(fs):
            u = unit(f)
            if u:
                items.append((clip, i, u, fingerprint(f)))
    hits = {}
    for n, (clip, i, u, h) in enumerate(items):
        near = set()
        for b in range(8):  # alike frames share at least one of the eight bytes
            near.update(bands.get((b, h >> 8 * b & 255), ()))
        for k in near:
            c2, j, u2, h2 = items[k]
            if c2 != clip and (h ^ h2).bit_count() <= 12 and sum(map(mul, u, u2)) > 0.975:
                hits.setdefault((c2, clip), {}).setdefault(i - j, set()).add(j)
        for b in range(8):
            bands.setdefault((b, h >> 8 * b & 255), []).append(n)
    out = []
    for (a, b), offsets in hits.items():
        seen = set()
        for off, js in sorted(offsets.items(), key=lambda kv: -len(kv[1])):
            js = sorted(js - seen)
            while js:
                run_ = [js.pop(0)]
                while js and js[0] - run_[-1] <= 2:
                    run_.append(js.pop(0))
                if len(run_) >= 1.5 * fps:
                    seen.update(range(run_[0] - 2, run_[-1] + 3))
                    out.append([a, run_[0] / fps, run_[-1] / fps, b, (run_[0] + off) / fps, (run_[-1] + off) / fps])
    return sorted(out)


def check_twins(shots, twins):
    """The same second of the world shown twice under two clip names."""
    used = {}
    for s in shots:
        for x in s.get("sources", []):
            used.setdefault(x.get("clip"), []).append((float(x.get("in", 0)), float(x.get("out", 0)), s.get("id", "?")))
    err = []
    for a, a0, a1, b, b0, b1 in twins:
        for i, o, sa in used.get(a, []):
            for j, q, sb in used.get(b, []):
                lo, hi = max(i, a0), min(o, a1)
                if min(hi + b0 - a0, q) - max(lo + b0 - a0, j) > 0.1:
                    err.append(f"repeat: {sa} ({a} {lo:.1f}-{hi:.1f}) and {sb} ({b}) are the same footage")
    return err


def flashes(frames, fps):
    """Seconds holding more than three flashes: a tenth of full brightness, up and down, over a quarter of the picture."""
    lum = [(v / 255) ** 2.2 for v in range(256)]
    ext, way, events, recent = [lum[v] for v in frames[0]] if frames else [], [0] * W * H, [], []
    for t, f in enumerate(frames):
        up = down = 0
        for i, v in enumerate(f):
            x = lum[v]
            d = x - ext[i]
            if way[i] >= 0 and d <= -0.1 and x < 0.8:
                way[i], ext[i], down = -1, x, down + 1
            elif way[i] <= 0 and d >= 0.1 and ext[i] < 0.8:
                way[i], ext[i], up = 1, x, up + 1
            elif d * way[i] > 0 or not way[i] and abs(d) < 0.02:
                ext[i] = x
        recent = (recent + [(up, down)])[-3:]
        for k in (0, 1):
            if sum(r[k] for r in recent) >= W * H / 4:
                events.append(t)
                recent = [tuple(0 if j == k else r[j] for j in (0, 1)) for r in recent]
    return sorted({int(a / fps) for a, b in zip(events, events[6:]) if b - a < fps})


def missed_moments(frames, fps, sections):
    """Places where the song steps up to something loud (6 or more) and the picture sinks into the dark, or does nothing."""
    light = [sum(f) / len(f) for f in frames]
    move = [sum(abs(x - y) for x, y in zip(a, b)) / len(a) for a, b in zip(frames, frames[1:])]
    usual, out = sorted(move)[len(move) // 2] if move else 0, []
    for was, now in zip(sections, sections[1:]):
        t = float(now["from"])
        i = round(t * fps)
        if not max(5, was.get("energy", 0)) < now.get("energy", 0) or not fps <= i <= len(move) - 2 * fps:
            continue
        before = sum(light[i - fps:i]) / fps
        third = max(1, fps // 6)
        low = min(sum(light[k:k + third]) / third for k in range(i, i + round(1.5 * fps)))
        if before > 12 and low < before / 4:
            out.append(f"the song steps up at {t:.1f} s ({now.get('name', '?')}), but the picture sinks into the dark just after")
        elif max(move[max(0, i - 3):i + 4]) < 2 * usual:
            out.append(f"the song steps up at {t:.1f} s ({now.get('name', '?')}), but nothing much changes in the picture")
    return out


def bare_edge(f, w, h, dark=18, bright=55, deep=22):
    """The side of a grey picture where bright things stop on a straight line with only black beyond it: a source's own edge, not the frame's."""
    for side in ("top", "bottom", "left", "right"):
        def line(k):
            return {"top": f[k * w:(k + 1) * w], "bottom": f[(h - 1 - k) * w:(h - k) * w], "left": f[k::w], "right": f[w - 1 - k::w]}[side]
        k = next((k for k in range(deep) if max(line(k)) > dark), 0)
        if k < 2:
            continue
        first, further = (sum(v >= bright for v in line(k + n)) for n in (1, 5))
        if first >= 8 and first >= .75 * further:      # grown shapes start narrow; a cut one is as wide at its edge as behind it
            return side, k
    return None


def cut_edges(path, w=480, h=270, fps=10):
    """Stretches of a film where the edge of the source footage shows inside the frame."""
    out, now = [], None
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(path), "-vf",
                          f"fps={fps},scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    i = 0
    while len(f := p.stdout.read(w * h)) == w * h:
        hit = bare_edge(f, w, h)
        if hit and now and now[0] == hit[0] and i - now[2] <= 2:
            now[2:] = [i, max(now[3], hit[1])]
        elif hit:
            now = [hit[0], i, i, hit[1]]
            out.append(now)
        i += 1
    p.wait()
    return [f"{a / fps:.1f}-{b / fps:.1f} s: bright things stop on a straight line up to {k * 1080 // h} px inside the {side} of the frame; "
            "does the source's own edge show?" for side, a, b, k in out if b - a >= 2]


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
        if not sources and not any(s.get(k) for k in ("graphic", "image", "text")):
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


def measured(root, path, total, errors, notes, full, sections, shots, motifs=()):
    """check_film, and the search for lookalikes in a finished film. Playing a film takes a minute, so the answer is kept for as long as nothing changes."""
    book = root / ".measured.json"
    key = hashlib.sha256(json.dumps([total, full, sections, shots, list(motifs)]).encode() + path.read_bytes() + Path(__file__).read_bytes()).hexdigest()
    old = json.loads(book.read_text()) if book.is_file() else {}
    if key not in old:
        e, n = [], []
        check_film(path, total, e, n, full, sections, shots)
        old = dict(list(old.items())[-3:]) | {key: [e, n + (lookalikes(path, shots, motifs) if full else [])]}
        book.write_text(json.dumps(old))
    errors += old[key][0]
    notes += old[key][1]


def check_film(path, total, errors, notes, full, sections=(), shots=()):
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
    frames = thumbs(path, 30)
    notes += [f"LOOK: {m}" for m in missed_moments(frames, 30, sections) + cut_edges(path)]
    blows = jolts(frames, 30, shots)
    if blows:
        notes.append(f"LOOK: the light jumps at the plain cuts at {', '.join(blows[:10])} s: meant, or should the shots be joined?")
    for t in flashes(frames, 30):
        (errors if full else notes).append(f"flashing around {t} s: more than three flashes in a second can trigger seizures")
    loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", r)
    peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)
    if loud:
        notes.append(f"loudness {loud[-1]} LUFS, true peak {peak[-1] if peak else '?'} dBFS")
    if full and peak and float(peak[-1]) > -0.5:
        errors.append(f"true peak {peak[-1]} dBFS will clip; keep it at or under -1")


def hard(shot):
    j = shot.get("transition_in") or "cut"
    return str(j.get("kind", "cut") if isinstance(j, dict) else j).lower().startswith("cut")


def check_joins(shots, clip_len, errors, notes):
    """How the shots hand over. A film of short shots and nothing but cuts feels rough, however well each cut lies on the beat."""
    known = set(re.findall(r'"(\w+)": \w+', (Path(__file__).parent / "kit" / "joins.py").read_text().split("KINDS = {")[1].split("}")[0])) | {"cut"}
    for a, b in zip([None] + shots, shots):
        j = b.get("transition_in")
        if not isinstance(j, dict):
            continue
        if j.get("kind", "cut") not in known:
            errors.append(f"{b.get('id')}: no join called {j.get('kind')!r}; there are {', '.join(sorted(known))}")
        half = float(j.get("length", .6)) / 2
        if a is None or hard(b):
            continue
        for s, end in ((a, True), (b, False)):
            if half * 2 > float(s["t1"]) - float(s["t0"]):
                errors.append(f"{b.get('id')}: the join lasts longer than {s.get('id')}")
            if not s.get("sources"):
                continue
            c = s["sources"][0]
            more = half * (float(c["out"]) - float(c["in"])) / max(float(s["t1"]) - float(s["t0"]), .01)
            if (float(c["out"]) + more > clip_len.get(c.get("clip"), 1e9) + .1) if end else (float(c["in"]) - more < -.1):
                notes.append(f"LOOK: {c.get('clip')} has no footage left under the join into {b.get('id')}: the picture will stand still there")
    cuts = [b for b in shots[1:] if hard(b)]
    lens = sorted(float(s["t1"]) - float(s["t0"]) for s in shots)
    if shots[1:]:
        notes.append(f"{len(shots) - 1} joins, {len(cuts)} of them plain cuts")
    if len(shots) > 7 and len(cuts) > .75 * (len(shots) - 1) and lens[len(lens) // 2] < 3:
        notes.append(f"LOOK: {len(cuts)} of {len(shots) - 1} joins are plain cuts between shots of about {lens[len(lens) // 2]:.1f} s. Unless the music or "
                     "the brief asks for that, it feels rough: hold shots longer, or join them (joins.py)")


def jolts(frames, fps, shots):
    """Plain cuts where the light of the whole picture jumps: the eye feels them as a blow."""
    out = []
    for s in shots[1:]:
        k = math.floor(float(s["t0"]) * fps + 1e-4)
        if hard(s) and 2 < k < len(frames) - 3:
            a, b = (sum(frames[q]) / len(frames[q]) for q in (k - 2, k + 2))
            if abs(b - a) > 45:
                out.append(f"{float(s['t0']):.1f}")
    return out


def check_voice(root, shots, total, errors, notes, stage):
    """With a voiceover the voice leads: cuts breathe with it, music makes room for it and the subtitles say what it says."""
    if not list((root / "voice").glob("*")):
        return
    book = root / "voice" / "lines.json"
    if not book.is_file():
        errors.append(f"there is a voice recording but its words have not been found: studio.py voice {root} RECORDING")
        return
    book = json.loads(book.read_text())
    lines = book["lines"]
    if book.get("missing"):
        notes.append(f"LOOK: not in the recording: {' | '.join(book['missing'])[:200]}")
    end = lines[-1]["film"][-1][2]
    if total and end > total - .3:
        errors.append(f"the voice ends at {end:.2f} s, too late for a film of {total:.2f} s")
    if stage in ("brief", "music") or not shots:
        return
    inside = [float(s["t0"]) for s in shots[1:] if any(v["film"][0][1] + .15 < float(s["t0"]) < v["film"][-1][2] - .15 for v in lines)]
    split = [t for t in inside if hard(next(s for s in shots if float(s["t0"]) == t))
             and any(a + .06 < t < b - .06 for v in lines for _, a, b in v["film"])]
    notes.append(f"voice: {len(lines)} lines until {end:.1f} s; {len(shots) - 1 - len(inside)} of {len(shots) - 1} picture changes lie between lines")
    if len(inside) > .5 * max(len(shots) - 1, 1):
        notes.append("LOOK: most picture changes come in the middle of a sentence; let the picture change where the voice breathes")
    if split:
        notes.append(f"LOOK: plain cuts in the middle of a word at {', '.join(f'{t:.2f}' for t in split[:8])} s")
    words = root / "edit" / "subtitles.srt"
    if words.is_file():
        bare = lambda w: re.sub(r"[^\w]+", "", w.lower())
        spoken = [(bare(w), a) for v in lines for w, a, _ in v["film"]]
        shown = [(bare(w), a if k == 0 else None) for a, _, text in read_srt(words)[0] for k, w in enumerate(x for x in text.split() if bare(x))]
        if [w for w, _ in spoken] != [w for w, _ in shown]:
            notes.append("LOOK: the subtitles do not say the same as the voice")
        elif any(a is not None and abs(a - b) > .35 for (_, b), (_, a) in zip(spoken, shown)):
            errors.append(f"the subtitles are not in step with the voice: run studio.py voice {root} again")
    if stage != "screenplay":
        report, voice = root / "edit" / "mix-report.json", root / "voice" / "voice.wav"
        mix = json.loads(report.read_text()) if report.is_file() else {}
        if not voice.is_file() or mix.get("voice") != hashlib.sha256(voice.read_bytes()).hexdigest()[:16]:
            errors.append("the film's sound was not mixed from this voice: run mix.py, then render.py --finish")
        else:
            over = mix["voice_over_the_rest_db"]
            notes.append(f"the voice is {min(over):.0f} to {max(over):.0f} dB over music and effects")
            if mix.get("faint"):
                notes.append(f"LOOK: the music can hardly be heard in the pauses at {', '.join(mix['faint'])} s")
            if min(over) < 9:
                notes.append(f"LOOK: line {lines[over.index(min(over))]['n']} is hard to hear over the music")


def lookalikes(path, shots, motifs=()):
    """Shots far apart that look the same on screen, whatever the cut list says."""
    frames, pics = thumbs(path, 10), []
    for s in shots:
        k = int((float(s["t0"]) + float(s["t1"])) / 2 * 10)
        v = unit(frames[k]) if k < len(frames) else None
        if v:
            pics.append((s, v))
    out = []
    for i, (a, va) in enumerate(pics):
        for b, vb in pics[i + 1:]:
            ca, cb = ({x["clip"] for x in s.get("sources", [])} for s in (a, b))
            if float(b["t0"]) - float(a["t1"]) < 1 or (ca & cb and ca & cb <= set(motifs)):
                continue
            r = sum(x * y for x, y in zip(va, vb))
            if r > 0.95:
                out.append(f"{a['id']} ({float(a['t0']):.1f} s) and {b['id']} ({float(b['t0']):.1f} s) look alike ({r:.2f})")
    return out


def check_colour(root, shots, errors, notes):
    """Only when the film is made with the kit, which does the colour."""
    grade, told = root / "edit" / "src" / "grade.json", root / "edit" / "colour.json"
    kinds, used = recorded(root), {c.get("clip") for s in shots for c in s.get("sources", [])}
    unsure = sorted(c for c in used if kinds.get(c, "").endswith("?"))
    if unsure:
        notes.append(f"LOOK: {', '.join(unsure[:5])}: flat and pale; if that is a camera's log curve, say which with `studio.py colour`")
    if not (root / "edit" / "src" / "film.json").is_file():
        return
    if not grade.is_file():
        notes.append("LOOK: no colour work yet: run colour.py balance, board and check in edit/src")
        return
    sha = hashlib.sha256(grade.read_bytes()).hexdigest()
    report = json.loads(told.read_text()) if told.is_file() else {}
    if report.get("grade") != sha:
        errors.append("the colours have changed since they were last measured: run colour.py check in edit/src")
    notes += [f"LOOK: {x}" for x in report.get("look_at", [])]
    seen = state(root)["gates"].get("rough", {})
    if seen.get("grade") and seen["grade"] != sha:
        notes.append("LOOK: the colours have changed since the client approved the rough cut: show them edit/colour-*.jpg")


def read_srt(path):
    """([[from, to, text]], blocks that make no sense)"""
    said, bad = [], []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").replace("\r", "").strip()):
        m = re.search(r"([\d:,.]+)\s*-->\s*([\d:,.]+)[^\n]*\n(.+)", block, re.S)
        if m:
            said.append([sum(float(x) * k for x, k in zip(t.replace(",", ".").split(":"), (3600, 60, 1))) for t in m.groups()[:2]] + [m[3].strip()])
        elif block:
            bad.append(block[:40])
    return said, bad


def check_words(path, total, errors, notes):
    """Subtitles must be readable at the speed they go by."""
    said, bad = read_srt(path)
    errors += [f"{path.name}: cannot read {b!r}" for b in bad]
    for (a, b, text), after in zip(said, said[1:] + [None]):
        rows, short = text.split("\n"), " ".join(text.split())[:40]
        if not 0 <= a < b <= total + .05 or (after and after[0] < b - .001):
            errors.append(f"subtitle at {a:.2f} s ({short}) runs into the next one or out of the film")
        elif len(" ".join(rows)) / (b - a) > 20 or b - a < .8:
            notes.append(f"LOOK: subtitle at {a:.2f} s goes by too fast to read, {len(' '.join(rows)) / (b - a):.0f} characters a second: {short}")
        if len(rows) > 2 or max(map(len, rows)) > 44:
            notes.append(f"LOOK: subtitle at {a:.2f} s is too long for the picture: {short}")
    notes.append(f"{len(said)} subtitles, {sum(len(s[2].split()) for s in said)} words")


def check_directions(root, clip_len, errors, notes):
    """Several films to choose from, different enough to be a choice, each to be seen moving."""
    ds = (load(root / "directions" / "directions.json", errors) or {}).get("directions", [])
    if errors:
        return
    if len(ds) < 3:
        errors.append(f"directions.json: {len(ds)} directions; the client needs at least three to choose from")
    ids = [str(d.get("id", "")) for d in ds]
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r"\w{1,12}", x) for x in ids):
        errors.append("directions.json: every direction needs an id of its own: A, B, C")
        return
    made = json.loads((root / "directions" / "made.json").read_text()) if (root / "directions" / "made.json").is_file() else {}
    used = {}
    for d in ds:
        for k in ("title", "logline", "feel", "different", "risk"):
            if not str(d.get(k) or "").strip():
                errors.append(f"direction {d['id']}: say its {k}")
        shots = d.get("shots", [])
        length = float(shots[-1].get("t1", 0)) if shots else 0
        e, _ = check_shots(shots, clip_len, length)
        if not e:
            check_joins(shots, clip_len, e, [])
        errors += [f"direction {d['id']}: {x}" for x in e]
        errors += [f"direction {d['id']}: no file {d[k]}" for k in ("sound", "song") if d.get(k) and not (root / d[k]).is_file()]
        errors += [f"direction {d['id']}: no picture {s['image']}" for s in shots if s.get("image") and not (root / s["image"]).is_file()]
        if not 8 <= length <= 20:
            errors.append(f"direction {d['id']}: the sketch lasts {length:.1f} s; 10 to 15 show a film, 8 to 20 are allowed")
        if not approved(root, "directions") and made.get(d["id"]) != sketch_id(root, d) or not (root / "directions" / f"{d['id']}.mp4").is_file():
            errors.append(f"direction {d['id']}: its sketch is missing or older than its plan: studio.py sketch {root}")
        drawn = sum(float(s["t1"]) - float(s["t0"]) for s in shots if not s.get("sources") and not s.get("image") and not s.get("text")) if not e else 0
        if length and drawn > length / 2:
            notes.append(f"LOOK: more than half of direction {d['id']} is only described on an empty frame: the client cannot see that film")
        used[d["id"]] = {(s["clip"], sec) for x in shots for s in x.get("sources", []) if not e for sec in range(int(s["in"]), int(s["out"]) + 1)}
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if used[a] and used[b] and len(used[a] & used[b]) > .6 * min(len(used[a]), len(used[b])):
                notes.append(f"LOOK: {a} and {b} are made of mostly the same moments: are they really two films?")
    if not (root / "directions" / "directions.mp4").is_file():
        errors.append(f"nothing to show the client yet: studio.py sketch {root}")
    notes.append(f"{len(ds)} directions: " + "; ".join(f"{d['id']} {d.get('title', '')}" for d in ds))


def check(root, stage, measure=True):
    """Errors and notes for a stage. Without `measure` the film itself is not played through, which takes minutes."""
    errors, notes = [], []
    for g in BEFORE.get(stage, []):
        if not approved(root, g) and (g != "directions" or sketched(root)):
            errors.append(f"the client has not approved the current {g}")
    if stage == "brief":
        for f in ("BRIEF.md", "clips.tsv"):
            if not (root / f).is_file() or not (root / f).stat().st_size:
                errors.append(f"missing {f}")
        check_voice(root, [], 0, errors, notes, stage)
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
        twins = load(root / "log" / "twins.json", errors)
        if twins is None:
            errors.append(f"look for the same footage hiding in two clips: studio.py twins {root}")
        notes.append(f"{len(clip_len)} clips, {moments} usable moments, {len(twins or [])} stretches of footage found in two clips")
        return errors, notes
    if stage == "directions":
        if sketched(root):
            check_directions(root, clip_len, errors, notes)
        else:
            notes.append("this film goes straight to the screenplay")
        return errors, notes
    music = load(root / "music" / "map.json", errors) or {}
    total = float(music.get("film_duration", 0))
    if stage == "music" or not total:
        for k in ("film_duration", "beats", "bars", "hits", "sections"):
            if not music.get(k):
                errors.append(f"music/map.json: missing {k}")
        if any("from" not in s or "energy" not in s for s in music.get("sections", [])):
            errors.append("music/map.json: every section needs from and energy (1 to 10)")
        for k in ("beats", "bars", "hits"):
            v = music.get(k, [])
            if v != sorted(v) or any(not 0 <= x <= total for x in v):
                errors.append(f"music/map.json: {k} must be in order and inside the film")
        song = root / "music" / "song.wav"
        if not song.is_file():
            errors.append("missing music/song.wav (the edit of the song the film is cut to)")
        elif abs(duration(song) - total) > 0.05:
            errors.append(f"music/song.wav runs {duration(song):.2f} s, map.json says {total:.2f}")
        check_voice(root, [], total, errors, notes, stage)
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
    twins = root / "log" / "twins.json"
    errors += e + (check_twins(shots, json.loads(twins.read_text())) if twins.is_file() else [])
    notes.append(f"cut list: {stats}; {on_music(shots, music):.0%} of cuts on the music; motifs: {motifs or 'none'}")
    if not e:
        check_joins(shots, clip_len, errors, notes)
        check_voice(root, shots, total, errors, notes, stage)
    if stage != "screenplay":
        check_colour(root, shots, errors, notes)
    words = root / "edit" / "subtitles.srt"
    if words.is_file() and stage != "screenplay":
        check_words(words, total, errors, notes)
        if stage != "rough" and (not (root / "out" / "film.srt").is_file() or (root / "out" / "film.srt").read_bytes() != words.read_bytes()):
            errors.append("out/film.srt must be the same as edit/subtitles.srt: copy it")
    if stage == "rough":
        film = root / "edit" / "rough.mp4"
        if not film.is_file():
            errors.append("missing edit/rough.mp4")
        elif measure:
            measured(root, film, total, errors, notes, False, music.get("sections", []), shots)
    if stage in ("final", "review"):
        film = root / "out" / "film.mp4"
        if not film.is_file():
            errors.append("missing out/film.mp4")
        elif measure:
            measured(root, film, total, errors, notes, True, music.get("sections", []), shots, motifs)
        if not (root / "out" / "CREDITS.txt").is_file():
            notes.append("no out/CREDITS.txt: must anyone be credited, for the music or the pictures?")
    if stage in ("rough", "final", "review"):
        rounds.check(root, "rough" if stage == "rough" else "final", errors, notes)
    if stage == "review":
        rs = sorted((root / "review").glob("review-*.json"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))
        rev = load(rs[-1], errors) if rs else errors.append("missing review/review-1.json")
        if rev:
            if rev.get("film_sha") != digest(root, GATES["final"]):
                errors.append(f"{rs[-1].name} is about a different version of the film")
            if rev.get("verdict") != "pass":
                errors.append(f"{rs[-1].name}: the reviewer asks for changes")
    return errors, notes


def measuring(extra=None):
    """The Python with the measuring tools; `extra` names one more list of packages, wanted only by some films."""
    home = Path(os.environ.get("STUDIO_HOME") or Path.home() / ".cache" / "studio") / "venv"
    py = home / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    for name in ["requirements.txt"] + ([extra] if extra else []):
        need, done = Path(__file__).parent / name, home / ("installed.txt" if name == "requirements.txt" else f"installed-{name}")
        if done.is_file() and done.read_text() == need.read_text():
            continue
        for cmd in ([] if py.exists() else [[sys.executable, "-m", "venv", str(home)]]) + [[str(py), "-m", "pip", "install", "-q", "-r", str(need)]]:
            r = run(cmd)
            if r.returncode:
                sys.exit(f"{' '.join(cmd)} failed:\n{(r.stderr or r.stdout)[-1500:]}")
        done.write_text(need.read_text())
    return py


def cmd_voice(a):
    root = Path(a.project)
    if not (root / "clips.tsv").is_file():
        sys.exit(f"{root} is not a project: studio.py init comes first")
    given = sorted((root / "voice").glob("recording.*"))
    recording = a.recording or (str(given[0]) if given and not (root / "voice" / "lines.json").is_file() else None)
    cmd = [str(measuring("voice-requirements.txt")), str(Path(__file__).with_name("voice.py")), str(root)] + ([recording] if recording else [])
    for k in ("script", "language", "model", "start"):
        cmd += [f"--{k}", str(getattr(a, k))] if getattr(a, k) is not None else []
    r = subprocess.run(cmd + (["--fresh"] if a.fresh else []), stdout=subprocess.PIPE, text=True)
    print(r.stdout, end="")
    if r.returncode:
        sys.exit(r.returncode)
    record(root, "done", "studio", f"voice laid out from {Path(recording).name if recording else 'lines.json'}", notes=r.stdout.splitlines())


def cmd_setup(a):
    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        sys.exit(f"install ffmpeg first ({', '.join(missing)} not found): apt install ffmpeg, or brew install ffmpeg")
    print(f"python: {measuring()}\ncores: {os.cpu_count()}")
    if hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names:
        print(f"memory: {os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE') / 2**30:.0f} GB")
    print(f"disk free here: {shutil.disk_usage('.').free / 2**30:.0f} GB")


def cmd_init(a):
    root, src = Path(a.project), Path(a.clips)
    if (root / "clips.tsv").exists():
        sys.exit(f"{root} already holds a project")
    if not src.is_dir():
        sys.exit(f"{src} is not a folder")
    here = [p for p in sorted(src.rglob("*")) if p.is_file() and root.resolve() not in p.resolve().parents
            and not any(x.startswith(".") for x in p.relative_to(src).parts)]
    voice = Path(a.voice).resolve() if a.voice else None
    if voice and (not voice.is_file() or not any(s["codec_type"] == "audio" for s in probe(voice).get("streams", []))):
        sys.exit(f"{a.voice} is not a readable recording")
    files = [p for p in here if p.suffix.lower() in VIDEO and p.resolve() != voice]
    songs = [Path(a.song)] if a.song else [p for p in here if p.suffix.lower() in SOUND and p.resolve() != voice]
    if not files:
        sys.exit(f"no video files in {src}")
    if len(songs) != 1:
        sys.exit("name the song with --song, and a voiceover with --voice" + (", one of: " + ", ".join(str(p) for p in songs) if songs else ": there is no sound file among the clips"))
    if not songs[0].is_file() or not any(s["codec_type"] == "audio" for s in probe(songs[0]).get("streams", [])):
        sys.exit(f"{songs[0]} is not a readable sound file")
    handed = [g for g in a.hand_over.replace(" ", "").split(",") if g]
    if set(handed) - set(GATES):
        sys.exit(f"--hand-over takes {', '.join(GATES)}")
    for d in ("clips", "log", "music", "screenplay", "edit", "out", "review", "client"):
        (root / d).mkdir(parents=True, exist_ok=True)
    colours = {}
    rows, taken = ["name\tseconds\twidth\theight\tfps\tsound\tcolour"], set()
    for p in files:
        info = probe(p)
        v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), None)
        if not v or not float(info["format"].get("duration", 0)):
            print(f"skipped, no picture: {p.name}", file=sys.stderr)
            continue
        name = p.name if p.name not in taken else "_".join(p.relative_to(src).parts)  # same name in two folders
        taken.add(name)
        n, m = (int(x) for x in v["r_frame_rate"].split("/"))
        (root / "clips" / name).symlink_to(p.resolve())
        sound = "yes" if any(s["codec_type"] == "audio" for s in info["streams"]) else "no"
        colours[name] = recorded_as(p.resolve(), info)
        rows.append(f"{name}\t{float(info['format']['duration']):.3f}\t{v['width']}\t{v['height']}\t{n / (m or 1):.3f}\t{sound}\t{colours[name]}")
    (root / "clips.tsv").write_text("\n".join(rows) + "\n")
    (root / "music" / ("source" + songs[0].suffix)).symlink_to(songs[0].resolve())
    if voice:
        (root / "voice").mkdir()
        (root / "voice" / ("recording" + voice.suffix)).symlink_to(voice)
    words = [p for p in here if p.suffix.lower() in WORDS]
    for p in words:  # subtitles, transcripts, notes and colour tables that came with the clips
        (root / "client" / "given").mkdir(exist_ok=True)
        shutil.copy2(p, root / "client" / "given" / "_".join(p.relative_to(src).parts))
    brief = a.brief
    if brief and len(brief) < 250 and "\n" not in brief and Path(brief).is_file():
        brief = Path(brief).read_text()
    if brief:
        (root / "BRIEF.md").write_text(brief.rstrip() + "\n")
    (root / "state.json").write_text(json.dumps({"handed_over": handed, "directions": not a.no_directions, "gates": {}, "history": []}, indent=1))
    record(root, "start", "studio", f"project opened with {len(rows) - 1} clips"
           + (f"; the client handed over: {', '.join(handed)}" if handed else ""))
    print(f"{len(rows) - 1} clips and {songs[0].name} ready in {root}"
          + (f"; {len(words)} text files kept in client/given" if words else "") + ("" if brief else "; BRIEF.md is still to be written"))
    kinds = {k: [n for n in colours if colours[n] == k] for k in dict.fromkeys(colours.values()) if k != "sdr"}
    for k, names in kinds.items():
        some = ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
        print(f"flat and pale, perhaps a camera's log curve that the file does not name: {some}. Look, and set it with `colour`" if k == "sdr?"
              else f"recorded as {k}, will be converted: {some}")


def cmd_colour(a):
    root = Path(a.project)
    known = re.findall(r'^    "([\w-]+)": \(', (Path(__file__).parent / "kit" / "curves.py").read_text(), re.M)
    kind = a.kind
    if kind.endswith(".cube"):
        src = next((p for p in (Path(kind), root / kind) if p.is_file()), None)
        if not src:
            sys.exit(f"no such file: {kind}")
        if root.resolve() not in src.resolve().parents:
            (root / "client" / "given").mkdir(parents=True, exist_ok=True)
            src = Path(shutil.copy2(src, root / "client" / "given" / src.name))
        kind = str(src.resolve().relative_to(root.resolve()))
    elif kind not in known:
        sys.exit(f"{kind}: not one of {', '.join(known)}, and not a .cube file")
    rows = [x.split("\t") for x in (root / "clips.tsv").read_text().splitlines()]
    if "colour" not in rows[0]:
        rows = [rows[0] + ["colour"]] + [x + ["sdr"] for x in rows[1:]]
    at, hit = rows[0].index("colour"), 0
    for x in rows[1:]:
        if a.clip in ("all", x[0]):
            x[at], hit = kind, hit + 1
    if not hit:
        sys.exit(f"no clip {a.clip}")
    (root / "clips.tsv").write_text("\n".join("\t".join(x) for x in rows) + "\n")
    record(root, "decision", "studio", f"{a.clip}: recorded as {kind}")
    print(f"{hit} clips are {kind}")


def cmd_twins(a):
    root = Path(a.project)
    cache = root / "log" / ".thumbs"
    cache.mkdir(exist_ok=True)
    usable = {}
    for c in clips(root):
        log = root / "log" / f"{c}.json"
        usable[c] = [(m["in"], m["out"]) for m in json.loads(log.read_text()).get("moments", [])] if log.is_file() else None

    def frames(c):
        f = cache / c
        if not f.is_file():
            data = b"".join(thumbs(root / "clips" / c, 2))
            f.with_suffix(".part").write_bytes(data)
            os.replace(f.with_suffix(".part"), f)
        raw = f.read_bytes()
        return c, [raw[i:i + W * H] for i in range(0, len(raw), W * H)]

    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        found = find_twins(dict(pool.map(frames, usable)), 2)
    # titles and end cards repeat too, but nobody uses those
    def used(c, t0, t1):
        return usable[c] is None or any(min(t1, b) - max(t0, a) >= 1 for a, b in usable[c])
    found = [t for t in found if used(*t[:3]) and used(*t[3:])]
    (root / "log" / "twins.json").write_text(json.dumps(found, indent=1))
    record(root, "check", "studio", f"twins: {len(found)} stretches of footage found in two clips")
    for t in found:
        print("{} {:.1f}-{:.1f} = {} {:.1f}-{:.1f}".format(*t))
    print(f"{len(found)} found")


def cmd_sheet(a):
    d = duration(a.film)
    if not d:
        sys.exit(f"cannot read {a.film}")
    t0, t1 = a.start or 0, min(a.end or d, d)
    right, where = seen_right(a.film)
    if a.every:
        if t1 - t0 > 4:
            sys.exit("--every is for fast moments: give --from and --to, four seconds apart at most")
        out = Path(a.out)
        for old in out.parent.glob(f"{out.stem}-[0-9][0-9]{out.suffix}"):
            old.unlink()
        p = run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(t0), "-t", str(t1 - t0), "-i", os.path.abspath(a.film), "-vf",
                 right + "scale=960:-2,tile=2x4:padding=4", "-fps_mode", "passthrough", "-q:v", "2", str(out.absolute().with_name(f"{out.stem}-%02d{out.suffix}"))], where)
        made = sorted(x.name for x in out.parent.glob(f"{out.stem}-[0-9][0-9]{out.suffix}"))
        sys.exit(p.stderr) if p.returncode else print(f"{', '.join(made)}: every frame of {t0:.2f}-{t1:.2f} s, eight to a sheet, left to right")
        return
    cols = 6
    rows = -(-a.count // cols)
    p = run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(t0), "-t", str(t1 - t0), "-i", os.path.abspath(a.film), "-vf",
             right + f"fps={a.count / (t1 - t0)}:round=up,scale=400:-2,tile={cols}x{rows}:padding=4", "-frames:v", "1", "-q:v", "3", os.path.abspath(a.out)], where)
    sys.exit(p.stderr) if p.returncode else print(f"{a.out}: {t0:.2f}-{t1:.2f} s, one frame every {(t1 - t0) / a.count:.2f} s, the first at {t0:.2f}, left to right")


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
    waiting = errors and all(e.startswith("the client has not approved") for e in errors)
    print(f"{a.stage}: " + ("nothing left to do for the crew; waiting for the client" if waiting else "not ready" if errors else "ok"))
    sys.exit(bool(errors))


def cmd_gate(a):
    root = Path(a.project)
    if "standing in" in a.by.lower() and a.gate not in state(root).get("handed_over", GATES):
        sys.exit(f"the client kept the {a.gate} gate: show them the work and wait for their answer")
    if a.decision == "approve":
        errors, _ = check(root, {"final": "review"}.get(a.gate, a.gate))
        if errors:
            sys.exit("cannot approve yet:\n  " + "\n  ".join(errors[:20]))
    ids = [str(d.get("id")) for d in json.loads((root / GATES["directions"][0]).read_text())["directions"]] if a.gate == "directions" and a.decision == "approve" else []
    picked = [x for x in re.split(r"[+,\s]+", a.pick or "") if x]
    if ids and (not picked or set(picked) - set(ids)):
        sys.exit(f"which direction did the client choose? --pick {' or '.join(ids)}, or several: --pick {'+'.join(ids[:2])}")
    if a.decision == "changes" and a.gate in rounds.FILMS and not a.note.strip():
        sys.exit("--note: what did the client say? Their own words, all of them")
    sha = digest(root, GATES[a.gate])
    if not sha:
        sys.exit(f"nothing to decide on: {', '.join(GATES[a.gate])}")
    st = state(root)
    grade = root / "edit" / "src" / "grade.json"
    entry = {"gate": a.gate, "decision": a.decision, "by": a.by, "note": a.note, "sha": sha,
             "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if picked:
        entry["pick"] = "+".join(picked)
    book = rounds.begin(root, a.gate, a.note, a.by) if a.decision == "changes" and a.gate in rounds.FILMS else None      # before the gate is written: it can fail
    if a.decision == "approve":
        rounds.close(root, ("rough", "final") if a.gate == "directions" else (a.gate,))
    if a.gate == "rough" and grade.is_file():
        entry["grade"] = hashlib.sha256(grade.read_bytes()).hexdigest()
    st["gates"][a.gate] = entry
    st["history"].append(entry)
    tmp = root / "state.json.tmp"
    tmp.write_text(json.dumps(st, indent=1))
    os.replace(tmp, root / "state.json")
    record(root, "gate", a.by, f"{a.gate}: {a.decision}" + (f" {entry['pick']}" if picked else ""), note=a.note, sha=sha[:12])
    print(f"{a.gate}: {a.decision} by {a.by}")
    if book:
        print(f"{book.relative_to(root)} holds their words and the film as they saw it. Break the words into notes there; rounds.py says how")


def cmd_sketch(a):
    root = Path(a.project)
    if not (root / "directions" / "directions.json").is_file():
        sys.exit("write directions/directions.json first; the head of directions.py says how")
    r = subprocess.run([str(measuring()), str(Path(__file__).with_name("directions.py")), str(root), *a.ids], stdout=subprocess.PIPE, text=True)
    print(r.stdout, end="")
    if r.returncode:
        sys.exit(r.returncode)
    record(root, "done", "studio", "directions sketched", notes=r.stdout.splitlines())


def cmd_changes(a):
    root = Path(a.project)
    book = rounds.current(root)
    if not book:
        sys.exit("no round of changes is open: the client's words come first, with `studio.py gate PROJECT rough|final changes --by NAME --note \"...\"`")
    said = json.loads(book.read_text())
    film, cut = (root / f for f in rounds.FILMS[said["gate"]])
    left, foreign = rounds.unanswered(said)
    if left or foreign or not film.is_file():
        errors = []
        rounds.check(root, said["gate"], errors, [])
        sys.exit("\n".join(errors) or f"no {film.relative_to(root)}")
    now = rounds.stamp(root, said)
    r = subprocess.run([str(measuring()), str(Path(__file__).with_name("compare.py")), str(book.parent), str(film), str(cut), str(root / "edit" / "subtitles.srt")])
    if r.returncode:
        sys.exit(r.returncode)
    rounds.put(book, json.loads(book.read_text()) | {"compared": now})
    errors, notes = [], []
    rounds.check(root, said["gate"], errors, notes)
    record(root, "done", "studio", f"{book.parent.name}: old and new film compared", notes=notes, errors=errors)
    print("\n".join([f"note: {n}" for n in notes] + [f"FAIL: {e}" for e in errors]))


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
            if isinstance(v, (int, float)) and "total" not in k:  # a running total must not be added up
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


def cmd_kit(a):
    """Every film so far needed the same machinery under its pictures; only the scenes should be new."""
    root = Path(a.project)
    play, dst = root / "screenplay" / "shots.json", root / "edit" / "src"
    if not play.is_file():
        sys.exit(f"no {play}: the kit starts from the screenplay's cut list")
    if (dst / "film.json").exists():
        sys.exit(f"{dst} already has the kit; it is yours to change now")
    shots = json.loads(play.read_text())["shots"]
    songs = sorted((root / "music").glob("song.*"), key=lambda p: p.suffix != ".wav")
    if not songs:
        sys.exit("no song in music/")
    dst.mkdir(parents=True, exist_ok=True)
    for f in sorted(p for p in (Path(__file__).parent / "kit").iterdir() if p.is_file()):
        shutil.copy2(f, dst / f.name)
    shutil.copy2(play, dst / "cuts.json")
    film = {"fps": 30, "size": [1920, 1080], "length": shots[-1]["t1"], "sound": str(songs[0].relative_to(root)), "scenes": [["cuts", 0]]}
    (dst / "film.json").write_text(json.dumps(film, indent=1) + "\n")
    record(root, "start", "studio", f"render kit placed in edit/src with {len(shots)} shots as plain cuts")
    print(f"{dst}: run render.py there with the Python from `studio.py setup`; its head explains the rest")


def cmd_status(a):
    root = Path(a.project)
    for s in STAGES:
        errors, _ = check(root, s, measure=False)
        gate = ""
        if s in GATES:
            g = state(root)["gates"].get(s)
            if s == "directions" and not sketched(root):
                continue
            gate = "  gate: " + ("approved by " + g["by"] + (f": {g['pick']}" if g.get("pick") else "") if approved(root, s) else "changes asked" if g and g["decision"] == "changes"
                                 else "approval void, files changed" if g else "waiting for the client")
        print(f"{'ok ' if not errors else '...'} {s:<11}{gate}{'  ' + errors[0] if errors else ''}")
    print("The films were not measured here; `check` does that.")
    book = rounds.current(root)
    if book:
        print(f"\nopen: {book.relative_to(root)}, asked for at the {json.loads(book.read_text())['gate']} gate")
    log = root / "journal.jsonl"
    events = [json.loads(x) for x in log.read_text().splitlines()] if log.is_file() else []
    for title, kinds, n in (("the client, last", ("gate", "human"), 3), ("decided, last", ("decision",), 5), ("open or solved problems, last", ("problem", "fix"), 4)):
        some = [e for e in events if e["kind"] in kinds][-n:]
        if some:
            print(f"\n{title}:")
        for e in some:
            print(f"- {e['at'][:16].replace('T', ' ')} {e['who']}: {e['text']}{' | ' + e['note'] if e.get('note') else ''}")


def cmd_client(a):
    book = Path(os.environ.get("STUDIO_CLIENT") or Path.home() / ".claude" / "studio" / "client.md")
    if a.text:
        book.parent.mkdir(parents=True, exist_ok=True)
        with open(book, "a", encoding="utf-8") as f:
            f.write(f"- {time.strftime('%Y-%m-%d', time.gmtime())}: {a.text}\n")
    print(f"{book}:\n{book.read_text(encoding='utf-8')}" if book.is_file() else f"nothing is known yet ({book})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("init"); p.add_argument("project"); p.set_defaults(f=cmd_init)
    p.add_argument("--clips", required=True); p.add_argument("--song"); p.add_argument("--voice"); p.add_argument("--brief"); p.add_argument("--hand-over", default="")
    p.add_argument("--no-directions", action="store_true")
    p = sub.add_parser("setup"); p.set_defaults(f=cmd_setup)
    p = sub.add_parser("status"); p.add_argument("project"); p.set_defaults(f=cmd_status)
    p = sub.add_parser("note"); p.add_argument("project"); p.add_argument("kind", choices=KINDS); p.add_argument("text"); p.set_defaults(f=cmd_note)
    p.add_argument("--who", required=True); p.add_argument("--data"); p.add_argument("--file", action="append", default=[]); p.add_argument("--at")
    p = sub.add_parser("colour"); p.add_argument("project"); p.add_argument("clip"); p.add_argument("kind"); p.set_defaults(f=cmd_colour)
    p = sub.add_parser("voice"); p.add_argument("project"); p.add_argument("recording", nargs="?"); p.set_defaults(f=cmd_voice)
    p.add_argument("--script"); p.add_argument("--language"); p.add_argument("--model"); p.add_argument("--start", type=float); p.add_argument("--fresh", action="store_true")
    p = sub.add_parser("client"); p.add_argument("text", nargs="?"); p.set_defaults(f=cmd_client)
    p = sub.add_parser("twins"); p.add_argument("project"); p.set_defaults(f=cmd_twins)
    p = sub.add_parser("sketch"); p.add_argument("project"); p.add_argument("ids", nargs="*"); p.set_defaults(f=cmd_sketch)
    p = sub.add_parser("changes"); p.add_argument("project"); p.set_defaults(f=cmd_changes)
    p = sub.add_parser("kit"); p.add_argument("project"); p.set_defaults(f=cmd_kit)
    p = sub.add_parser("sheet"); p.add_argument("film"); p.add_argument("out"); p.set_defaults(f=cmd_sheet)
    p.add_argument("--from", dest="start", type=float); p.add_argument("--to", dest="end", type=float); p.add_argument("--count", type=int, default=48)
    p.add_argument("--every", action="store_true")
    p = sub.add_parser("journal"); p.add_argument("project"); p.set_defaults(f=cmd_journal)
    p = sub.add_parser("sha"); p.add_argument("project"); p.set_defaults(f=lambda a: print(digest(Path(a.project), GATES["final"])))
    p = sub.add_parser("check"); p.add_argument("project"); p.add_argument("stage", choices=STAGES); p.set_defaults(f=cmd_check)
    p = sub.add_parser("gate"); p.add_argument("project"); p.add_argument("gate", choices=GATES)
    p.add_argument("decision", choices=["approve", "changes"]); p.add_argument("--by", required=True); p.add_argument("--note", default=""); p.add_argument("--pick")
    p.set_defaults(f=cmd_gate)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
