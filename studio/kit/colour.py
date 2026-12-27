"""Balances the shots of the film and shows what was done. The numbers live in grade.json beside this file; `load` in core.py applies them.

  colour.py balance     measures every shot of the cut and writes its correction to grade.json. Shots marked "hand": true are left as they are
  colour.py board       edit/colour-01.jpg ...: every shot three times, as filmed | balanced | with the look
  colour.py check       measures the result: lost shadows, burnt whites, odd skin, jumps between neighbours. Writes edit/colour.json

grade.json: {"looks": {"main": {"contrast": 1.1, "saturation": 0.9}, "night": {"lut": "client/given/teal.cube", "strength": 0.7}},
             "shots": {"s01": {"clip": "A.mp4", "in": 3.2, "out": 5.0, "exposure": 0.3, "temp": -0.1, "tint": 0, "contrast": 1, "saturation": 1,
                               "look": "main", "hand": false}}}
exposure is in stops; temp + is warmer; tint + is pinker; contrast and saturation 1 leave things alone; what a look may hold: see `look` in curves.py.
The balance is arithmetic: it makes shots of one scene agree and knows nothing of sunsets, candles or moods. Look at the board and correct it by hand.
"""
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import curves
from core import HERE, ROOT, TABLES, clip_path, colour_vf, grades, props, recipe, subprocess

BOOK = HERE / "grade.json"
CUTS = [ROOT / "edit/timeline.json", ROOT / "edit/rough.json", HERE / "cuts.json"]


def shots():
    """(name, scene, clip, in, out) for every source of every shot, in the film's order"""
    cut = next(p for p in CUTS if p.exists())
    for s in json.loads(cut.read_text())["shots"]:
        for n, c in enumerate(s.get("sources", [])):
            yield s["id"] + (f".{n + 1}" if n else ""), s.get("scene"), clip_path(c["clip"]).name, float(c["in"]), float(c["out"])


def side_by_side(work):
    """work(shot) for every shot, a few at once"""
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as pool:
        return list(pool.map(work, list(shots())))


def stills(clip, a, b, recs, n=3, width=640):
    """n pictures spread over the stretch, BGR uint8, for each way of doing the colour. The clip is read once for all of them."""
    w, h, _ = props(clip)
    k = min(1, width / w)
    w, h, m = max(2, round(w * k / 2) * 2), max(2, round(h * k / 2) * 2), len(recs)
    ways = ";".join(f"[p{i}]{','.join(colour_vf(clip, r, (w, h)))}[q{i}]" for i, r in enumerate(recs))
    graph = f"split={m}{''.join(f'[p{i}]' for i in range(m))};{ways};{''.join(f'[q{i}]' for i in range(m))}" + (f"vstack={m}" if m > 1 else "null")
    out = []
    for i in range(n):
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{a + (b - a) * (i + .5) / n:.3f}", "-i", str(clip_path(clip)),
                              "-frames:v", "1", "-filter_complex", graph, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                             capture_output=True, check=True, cwd=TABLES).stdout
        if raw:
            out.append(np.frombuffer(raw, np.uint8).reshape(m, h, w, 3))
    if not out:
        raise ValueError(f"{clip} has no picture between {a:.2f} and {b:.2f} s")
    return [[p[i] for p in out] for i in range(m)]


def down(rec):
    return dict(rec, look_={}, grade=dict(rec["grade"], exposure=rec["grade"].get("exposure", 0) - 2, contrast=1))


def light(ims):
    """Pixels of pictures made with `down`, as linear light, RGB: two stops down nothing bright is bent towards white yet; then counted back up"""
    return curves._709(np.concatenate([im.reshape(-1, 3) for im in ims])[::5, ::-1] / 255.) * 4


def cast(x, clipped=None):
    """How far the brightest greyish parts (cloud, foam, paper, stone) are from grey, in stops: (warmth, pinkness), or None if there are none.
    Everything greyish would be a poor judge: grass and water at dusk are greyish too, and pull good shots half a stop off."""
    y = x @ curves.LUMA
    ok = (y > .05) & (np.ptp(x, axis=1) < .45 * x.max(1))
    if clipped is not None:
        ok &= x.max(1) < clipped
    if ok.mean() < .03:
        return None
    r, g, b = np.median(np.log2(np.maximum(x[ok & (y >= np.percentile(y[ok], 85))], 1e-4)), 0)
    return float(r - b), float(r + b - 2 * g)


def level(x):
    """How bright the picture is, in stops around middle grey: its middle and its bright parts, leaving out plain black"""
    y = x @ curves.LUMA
    y = y[y > .003]
    return float(np.log2(np.percentile(y, [50, 90]) / .18).mean()) if len(y) > 200 else None


def balance():
    old = json.loads(BOOK.read_text()) if BOOK.exists() else {}
    book, seen = {"looks": old.get("looks", {"main": {}}), "shots": {}}, []

    def measure(shot):
        _, _, clip, a, b = shot
        rec = dict(recipe(clip, a, b, {}), look_={}, grade={})
        plain, dim = stills(clip, a, b, (rec, down(rec)))
        x = light(dim)
        skin = [np.median(px @ curves.LUMA[::-1]) / 255 for px in faces(plain)]
        return (*shot, rec["kind"], level(x), cast(x, .95 if rec["kind"] == "sdr" else None), np.median(skin) if skin else None)

    seen = side_by_side(measure)
    for me in seen:
        name, scene, clip, a, b, kind, lv, tone, skin = me
        was = old.get("shots", {}).get(name, {})
        if was.get("hand") and was["clip"] == clip:
            book["shots"][name] = dict(was, **{"in": a, "out": b})
            continue
        near = [s for s in seen if s[1] == scene] if scene is not None else [me]
        levels, casts = [s[6] for s in near if s[6] is not None], [s[7] for s in near if s[7]]
        most = .5 if kind == "sdr" else 1.
        ev = 0. if lv is None or len(levels) < 2 else float(np.clip((np.median(levels) - lv) * .6, -most, most))
        if skin and (ev < 0 and skin < .6 or ev > 0 and skin > .5):
            ev = 0.                         # a face that is well lit matters more than the sky behind it
        temp = tint = 0.
        if tone:                            # to where the scene is, and a third of the way from there to neutral; small differences are left alone
            temp, tint = (float(np.clip(q * .67 - w, -.7, .7)) if abs(q * .67 - w) > .1 else 0. for q, w in zip(np.median(casts, 0), tone))
        book["shots"][name] = {"clip": clip, "in": a, "out": b, "exposure": round(ev, 2) if abs(ev) > .1 else 0, "temp": round(temp, 2),
                               "tint": round(tint, 2), "contrast": 1, "saturation": 1, "look": was.get("look", "main"), "hand": False}
        print("{:8s} {:24.24s} {:8.8s} exposure {exposure:+.2f}  temp {temp:+.2f}  tint {tint:+.2f}".format(name, clip, kind, **book["shots"][name]))
    BOOK.write_text(json.dumps(book, indent=1) + "\n")
    print(f"{BOOK}: {len(book['shots'])} shots. Now look at them: colour.py board")


def board():
    out = ROOT / "edit"
    for p in out.glob("colour-[0-9][0-9].jpg"):
        p.unlink()

    def row(shot):
        name, _, clip, a, b = shot
        rec = recipe(clip, a, b)
        r = np.full((384, 1932, 3), 24, np.uint8)
        g = "  ".join(f"{k} {v:+.2f}" for k, v in rec["grade"].items() if k in ("exposure", "temp", "tint") and v)
        three = stills(clip, a, b, (None, dict(rec, look_={}), rec), 1)
        for i, ((im,), said) in enumerate(zip(three, (f"{name}  {clip}  as filmed ({rec['kind']})", f"balanced  {g}", "with the look"))):
            k = min(640 / im.shape[1], 360 / im.shape[0])
            im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
            h, w = im.shape[:2]
            r[22 + (360 - h) // 2:22 + (360 - h) // 2 + h, i * 646 + (640 - w) // 2:i * 646 + (640 - w) // 2 + w] = im
            cv2.putText(r, said, (i * 646 + 4, 15), 0, .45, (230, 230, 230), 1, cv2.LINE_AA)
        return r

    rows = side_by_side(row)
    for i in range(0, len(rows), 5):
        cv2.imwrite(str(out / f"colour-{i // 5 + 1:02d}.jpg"), np.vstack(rows[i:i + 5]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"{out}/colour-01.jpg to colour-{-(-len(rows) // 5):02d}.jpg: {len(rows)} shots, five to a sheet")


def faces(ims):
    """nose and cheeks of every face, as pixels"""
    h, w = ims[0].shape[:2]
    find, out = cv2.FaceDetectorYN.create(str(HERE / "faces.onnx"), "", (w, h), .7), []
    for im in ims:
        found = find.detect(im)[1]
        for x, y, fw, fh in (f[:4] for f in found) if found is not None else ():
            if fw >= 28:
                out.append(im[max(0, int(y + .45 * fh)):int(y + .7 * fh), max(0, int(x + .25 * fw)):int(x + .75 * fw)].reshape(-1, 3))
    return [p for p in out if len(p)]


def hue(px):
    """angle and strength of a patch's colour. Skin of every shade lies near 123 degrees and seldom above 0.2; it differs mostly in lightness"""
    b, g, r = np.median(px, 0) / 255.
    y = np.array([r, g, b]) @ curves.LUMA
    u, v = (b - y) / 1.8556, (r - y) / 1.5748
    return float(np.degrees(np.arctan2(v, u)) % 360), float(np.hypot(u, v))


def check():
    def measure(shot):
        _, _, clip, a, b = shot
        rec = recipe(clip, a, b)
        plain, done, dim = stills(clip, a, b, (dict(rec, look_={}, grade={}), rec, down(rec)))
        return plain, done, light(dim)

    said, last = [], None
    for (name, scene, *_), (plain, done, x) in zip(shots(), side_by_side(measure)):
        p, d = (np.concatenate([im.reshape(-1, 3) for im in ims]).astype(np.float32) for ims in (plain, done))
        gone = float(((d.max(1) < 5) & (p.max(1) > 20)).mean())
        burnt = float(((d.min(1) > 250) & (p.min(1) < 240)).mean())
        if gone > .03:
            said.append(f"{name}: {gone:.0%} of the picture lost its shadow detail to black")
        if burnt > .02:
            said.append(f"{name}: {burnt:.0%} of the picture burnt out to white")
        skin = [hue(px) for px in faces(done)]
        if skin:
            angle, strong = np.median(skin, 0)
            wrong = "is hardly coloured: fine only if the look is meant to be that pale" if strong < .04 else "leans red or pink" if angle < 110 else \
                "leans yellow or green" if angle > 134 else "is too strongly coloured, as if sunburnt" if strong > .19 else ""
            if wrong:
                said.append(f"{name}: skin {wrong}")
        lv, tone = level(x), cast(x)
        if last and last[1] == scene and scene is not None:
            if None not in (lv, last[2]) and abs(lv - last[2]) > 1.5:
                said.append(f"{last[0]} to {name}, one scene: the light jumps by {abs(lv - last[2]):.1f} stops")
            if tone and last[3] and max(abs(q - w) for q, w in zip(tone, last[3])) > .5:
                said.append(f"{last[0]} to {name}, one scene: the colour of the light jumps")
        last = name, scene, lv, tone
    sha = hashlib.sha256(BOOK.read_bytes()).hexdigest() if BOOK.exists() else ""
    (ROOT / "edit/colour.json").write_text(json.dumps({"grade": sha, "look_at": said}, indent=1) + "\n")
    print("\n".join(said) or "nothing stands out")


if __name__ == "__main__":
    todo = {"balance": balance, "board": board, "check": check}
    if len(sys.argv) != 2 or sys.argv[1] not in todo:
        sys.exit(__doc__)
    todo[sys.argv[1]]()
