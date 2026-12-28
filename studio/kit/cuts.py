"""The approved screenplay as it stands, straight from cuts.json. The starting point: a whole film on the first day.

Give any stretch that deserves more its own scene file and put it in film.json; this one keeps playing the rest.
It shows the first source of each shot, cropped to fill the frame, at the speed that fits its slot, and plays the joins of joins.py.
A shot may also have an "image" (a file in the project) instead of a source, and "text": see letters.py for what it can do.
"""
import functools
import json

from core import FILM, FPS, HERE, H, ROOT, S, W, Src, cover, cv2, fit, fr, np, view
from joins import picture, shots_at

SHOTS = json.loads((HERE / "cuts.json").read_text())["shots"]


def when(s, i):
    """the moment of the clip at film frame i: inside its slot between in and out, under a join a little before or after"""
    c = s["sources"][0]
    a, b = fr(s["t0"]), fr(s["t1"])
    t = c["in"] + (i / FPS - s["t0"]) / (s["t1"] - s["t0"]) * (c["out"] - c["in"])
    return max(t, 0) if not a <= i < b else min(max(t, c["in"]), c["out"])


@functools.lru_cache(8)
def still(name):
    f = cv2.imread(str(ROOT / name))
    if f is None:
        raise SystemExit(f"cannot read the picture {name}")
    return f.astype(np.float32)


def written(s, i, f):
    """the words of a shot, and in a sketch what will be drawn there one day"""
    if s.get("text"):
        from letters import cursor, put, typed, width
        for t in s["text"] if isinstance(s["text"], list) else [s["text"]]:
            t = t if isinstance(t, dict) else {"text": t}
            size, font, since = t.get("size", 78), t.get("font", "serif:italic"), i / FPS - s["t0"] - t.get("at", .3)
            now = typed(t["text"], since, 0) if t.get("typed") else t["text"]
            x, y = t.get("x", .5 - width(t["text"], size, font) / 2), t.get("y", .52)
            f = put(f, now, x, y, size, font, a=1. if t.get("typed") else min(max(since / .5, 0), 1))
            if t.get("typed") and since > -.3:
                f = cursor(f, x + width(now, size, font) + size * .1 / 1920, y, size)
    elif FILM.get("sketch") and s.get("graphic") and not s.get("sources") and not s.get("image"):
        from letters import put, width
        words, rows = s["graphic"].split(), [""]
        for w in words:
            if width(rows[-1] + " " + w, 40, "sans") > .7:
                rows.append("")
            rows[-1] = (rows[-1] + " " + w).strip()
        for k, r in enumerate(rows[:5]):
            f = put(f, r, .15, .45 + k * .06, 40, "sans", a=.6)
    return f


class Scene:
    def __init__(self, times):
        need = {}
        for t in times:
            i = fr(t + .5 / FPS)
            for s in shots_at(SHOTS, i):
                if s.get("sources"):
                    need.setdefault(SHOTS.index(s), []).append(when(s, i))
        self.src = {}
        for k, at in need.items():
            clip = SHOTS[k]["sources"][0]["clip"]
            self.src[k] = Src(clip, min(at), max(at), fit(clip, cover(clip))), cover(clip)

    def draw(self, s, i):
        return written(s, i, self.under(s, i))

    def under(self, s, i):
        if s.get("sources"):
            src, w = self.src[SHOTS.index(s)]
            return view(src.near(when(s, i)), w=w)
        if s.get("image"):
            return view(still(s["image"]), w=(1 - .06 * (i / FPS - s["t0"]) / (s["t1"] - s["t0"])) * min(1, still(s["image"]).shape[0] * W / H / still(s["image"]).shape[1]))
        return np.zeros((H, W, 3), np.float32)

    def frame(self, i):
        return picture(SHOTS, i, self.draw), 0
