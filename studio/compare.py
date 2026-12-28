"""Old film against new after a round of changes. Run through `studio.py changes PROJECT`; see rounds.py.

Looks at every shot that is in both films, wherever it now lies in time, and writes into client/round-N/
  compare.json   which shots look different, which moved or changed length, new joins, changed words, where the sound differs
  compare.jpg    each shot that was asked about or that changed: three frames before, three after
  compare.mp4    those passages side by side, before on the left, with the sound of the new film
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from directions import ff, font, wrapped
from rounds import SEEN
from studio import read_srt

w, h, FPS = 48, 27, 30


def small(film, fps=FPS):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(film), "-vf", f"fps={fps}:round=up,scale={w}:{h}:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    n = len(raw) // (w * h * 3)
    return np.frombuffer(raw[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)


def loud(film):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(film), "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    n = len(x) // 4000
    return 10 * np.log10((x[:n * 4000].reshape(n, 4000).astype(np.float64) ** 2).mean(1) + 1e-6)          # every half second


def apart(f, g):
    """how different two small pictures are: all over, or strongly in one place"""
    d = np.abs(f.astype(np.float32) - g.astype(np.float32)).mean(-1)
    return max(float(d.mean()), float(np.percentile(d, 98)) / 4)


def same_moment(p, q, u):
    """where in the old shot, 0 to 1, lies what the new one shows at u"""
    a, b = (s["sources"][0] if s.get("sources") else {} for s in (p, q))
    if not a or not b or a.get("clip") != b.get("clip"):
        return u
    return (b["in"] + u * (b["out"] - b["in"]) - a["in"]) / max(a["out"] - a["in"], .01)


def frame(cap, t):
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(int(t * cap.get(cv2.CAP_PROP_FPS)), 0))
    ok, f = cap.read()
    return cv2.cvtColor(cv2.resize(f, (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB) if ok else np.zeros((180, 320, 3), np.uint8)


def main(folder, film, shots, words):
    folder, words = Path(folder), Path(words)
    old = {s["id"]: s for s in json.loads((folder / "before.json").read_text())["shots"]}
    new = {s["id"]: s for s in json.loads(Path(shots).read_text())["shots"]}
    book = json.loads((folder / "round.json").read_text())
    a, b = small(folder / "before.mp4"), small(film)
    out = {"looks": {}, "moved": {}, "joins": [], "gone": sorted(set(old) - set(new)), "came": sorted(set(new) - set(old))}
    for k in [k for k in new if k in old]:
        p, q = old[k], new[k]
        la, lb = p["t1"] - p["t0"], q["t1"] - q["t0"]
        d, missed = [], 0
        edge = [min(max(float((s.get("transition_in") or {}).get("length", .6)) if isinstance(s.get("transition_in"), dict) else .1, .1) / s_len, .4) for s, s_len in ((p, la), (q, lb))]
        for u in np.linspace(max(edge), 1 - max(edge), 9):                                  # not under the joins: those are compared as they are written
            v = same_moment(p, q, u)
            if not .02 <= v <= .98:
                missed += 1
                continue
            i, j = round((p["t0"] + v * la) * FPS), round((q["t0"] + u * lb) * FPS)
            if i < len(a) and j < len(b):                                                   # the best of three neighbours: a frame early or late is not a change
                d.append(min(apart(a[i], b[m]) for m in (j - 1, j, j + 1) if 0 <= m < len(b)))
        out["looks"][k] = round(max(d, default=0), 1) if missed < 5 else 99.                # another part of the clip
        if (p.get("transition_in") or "cut") != (q.get("transition_in") or "cut"):
            out["joins"].append(k)
        if abs(la - lb) > .05:
            out["moved"][k] = f"{la:.1f} -> {lb:.1f} s long"
        elif abs(p["t0"] - q["t0"]) > .05:
            out["moved"][k] = f"{q['t0'] - p['t0']:+.1f} s"
    before = folder / "before.srt"
    said_then, said_now = ([s[2] for s in read_srt(f)[0]] if f.is_file() else [] for f in (before, words))
    out["words"] = [s for s in said_now if s not in said_then] + [s for s in said_then if s not in said_now]
    x, y = loud(folder / "before.mp4"), loud(film)
    n = min(len(x), len(y))
    out["sound"] = [k / 2 for k in range(n) if abs(x[k] - y[k]) > 1.5 and max(x[k], y[k]) > -50] + ([n / 2] if abs(len(x) - len(y)) > 1 else [])
    (folder / "compare.json").write_text(json.dumps(out, indent=1))

    asked = [s for note in book["notes"] for s in note.get("shots", [])]
    show = list(dict.fromkeys([s for s in asked if s in new and s in old] + [k for k, v in out["looks"].items() if (v > SEEN or k in out["joins"] or "long" in out["moved"].get(k, "")) and k not in asked]))[:16]
    for f in ("compare.jpg", "compare.mp4"):
        (folder / f).unlink(missing_ok=True)
    if not show:
        return
    said = {s: note["said"] for note in book["notes"] for s in note.get("shots", [])}
    ca, cb = cv2.VideoCapture(str(folder / "before.mp4")), cv2.VideoCapture(str(film))
    rows = []
    for k in show:
        im = Image.new("RGB", (6 * 324 + 12, 180 + 34), (20, 20, 22))
        ImageDraw.Draw(im).text((6, 6), f"{k}   before {old[k]['t0']:.1f} s | after {new[k]['t0']:.1f} s   {said.get(k, 'not asked for')}"[:150], (235, 235, 235), font=font(17))
        for side, (cap, s) in enumerate(((ca, old[k]), (cb, new[k]))):
            for c, u in enumerate((.2, .5, .8)):
                im.paste(Image.fromarray(frame(cap, s["t0"] + u * (s["t1"] - s["t0"]))), (side * (3 * 324 + 12) + c * 324, 34))
        rows.append(np.asarray(im))
    Image.fromarray(np.vstack(rows)).save(folder / "compare.jpg", quality=90)

    args, chain, runs = ["-i", folder / "before.mp4", "-i", film], "", []
    for k in sorted(show, key=lambda k: new[k]["t0"]):                                        # neighbours play in one go
        if runs and abs(new[k]["t0"] - new[runs[-1][-1]]["t1"]) < .05 and old[k]["t0"] - old[runs[-1][-1]]["t1"] < .05:
            runs[-1].append(k)
        else:
            runs.append([k])
    ends = {}
    for n, r in enumerate(runs):
        a0, a1 = max(old[r[0]]["t0"] - .7, 0), old[r[-1]]["t1"] + .7
        b0, b1 = max(new[r[0]]["t0"] - .7, 0), new[r[-1]]["t1"] + .7
        length = min(max(a1 - a0, b1 - b0), 20)
        bar = Image.new("RGB", (1280, 80), (14, 15, 17))
        p = ImageDraw.Draw(bar)
        p.text((16, 6), "BEFORE", (150, 150, 155), font=font(18))
        p.text((656, 6), "NOW", (255, 172, 92), font=font(18))
        p.text((16, 40), wrapped(p, " / ".join(dict.fromkeys(said[k] for k in r if k in said)) or "not asked for", font(20), 1240).split("\n")[0], (235, 235, 235), font=font(20))
        bar.save(folder / f"bar{n}.png")
        args += ["-loop", 1, "-framerate", 30, "-t", f"{length:.3f}", "-i", folder / f"bar{n}.png"]
        for src, name, x0, x1 in ((0, "a", a0, a1), (1, "b", b0, b1)):
            chain += f"[{src}:v]trim={x0:.3f}:{x1:.3f},setpts=PTS-STARTPTS,fps=30,scale=640:360,setsar=1,tpad=stop_mode=clone:stop_duration=30,trim=0:{length:.3f}[{name}{n}];"
        chain += f"[1:a]atrim={b0:.3f}:{b1:.3f},asetpts=PTS-STARTPTS,aresample=48000,apad,atrim=0:{length:.3f}[s{n}];[{n + 2}:v]fps=30,setsar=1,format=yuv420p[t{n}];" \
                 f"[a{n}][b{n}]hstack,format=yuv420p[p{n}];[t{n}][p{n}]vstack[v{n}];"
    chain += "".join(f"[v{n}][s{n}]" for n in range(len(runs))) + f"concat=n={len(runs)}:v=1:a=1[v][o]"
    ff(*args, "-filter_complex", chain, "-map", "[v]", "-map", "[o]", "-c:v", "libx264", "-crf", 21, "-preset", "veryfast", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
       folder / "compare.mp4")
    for n in range(len(runs)):
        (folder / f"bar{n}.png").unlink()


if __name__ == "__main__":
    main(*sys.argv[1:])
