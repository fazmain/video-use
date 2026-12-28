"""The approved screenplay as it stands, straight from cuts.json. The starting point: a whole film on the first day.

Give any stretch that deserves more its own scene file and put it in film.json; this one keeps playing the rest.
It shows the first source of each shot, cropped to fill the frame, at the speed that fits its slot, and plays the joins of joins.py.
"""
import json

from core import FPS, HERE, H, W, Src, cover, fit, fr, np, props, view
from joins import picture, shots_at

SHOTS = json.loads((HERE / "cuts.json").read_text())["shots"]


def when(s, i):
    """the moment of the clip at film frame i: inside its slot between in and out, under a join a little before or after"""
    c = s["sources"][0]
    a, b = fr(s["t0"]), fr(s["t1"])
    t = c["in"] + (i / FPS - s["t0"]) / (s["t1"] - s["t0"]) * (c["out"] - c["in"])
    return max(t, 0) if not a <= i < b else min(max(t, c["in"]), c["out"])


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
        if not s.get("sources"):
            return np.zeros((H, W, 3), np.float32)
        src, w = self.src[SHOTS.index(s)]
        return view(src.near(when(s, i)), w=w)

    def frame(self, i):
        return picture(SHOTS, i, self.draw), 0
