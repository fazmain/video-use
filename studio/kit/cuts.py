"""The approved screenplay as plain cuts, straight from cuts.json. The starting point: a whole film on the first day.

Give any stretch that deserves more its own scene file and put it in film.json; this one keeps playing the rest.
It shows the first source of each shot, cropped to fill the frame, at the speed that fits its slot.
"""
import json

from core import FPS, HERE, H, W, Src, cover, fit, fr, np, view

SHOTS = json.loads((HERE / "cuts.json").read_text())["shots"]


class Scene:
    def __init__(self, times):
        self.play = {}
        for t in times:
            i = fr(t + .5 / FPS)
            s = next((s for s in reversed(SHOTS) if fr(s["t0"]) <= i), SHOTS[0])
            if s.get("sources"):
                c = s["sources"][0]
                u = (i / FPS - s["t0"]) / (s["t1"] - s["t0"])
                self.play[i] = c["clip"], min(max(c["in"] + u * (c["out"] - c["in"]), c["in"]), c["out"]), id(s)
        self.src = {}
        for key in {p[2] for p in self.play.values()}:
            at = [p[1] for p in self.play.values() if p[2] == key]
            clip = next(p[0] for p in self.play.values() if p[2] == key)
            self.src[key] = Src(clip, min(at), max(at), fit(clip, cover(clip))), cover(clip)

    def frame(self, i):
        if i not in self.play:
            return np.zeros((H, W, 3), np.float32)
        _, t, key = self.play[i]
        src, w = self.src[key]
        return view(src.near(t), w=w), 0
