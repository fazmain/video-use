"""Joins between shots, for when a cut would be a bump. In cuts.json (and shots.json) a shot says how it takes over from the one before:

  "transition_in": {"kind": "light", "length": 0.8}        length in seconds, half of it on each side of the shot's t0

  dissolve  one picture fades into the other, mixed as light mixes, so it does not turn grey in the middle. Time passing, memory
  light     the first burns out into white from its bright places; the light draws back into the bright places of the second. "colour": [b, g, r]
  dark      the same with shadow: the first goes out from its dark places, the second comes up out of its own
  bright    the second shows first in the bright places of the first, then everywhere. "dark_first": true turns it round.
            "soft": 30 is how far small dark things (a match head in its flame) are overlooked
  whip      the camera swings away and arrives somewhere else. "way": left, right, up or down: the way the picture moves; follow the movement in the shots
  push      the camera goes through a point of the first into the second. "at": [x, y]
  match     a thing in the first becomes a thing in the second: "a": [x, y, size], "b": [x, y, size], centre and width as fractions of the frame.
            Both pictures are moved so that the two lie on top of each other while one fades into the other
  own       a join you build yourself; say what it is in "how". Until your scene draws it, it plays as a dissolve

Both shots run on under a join: half its length before "in" and after "out" is seen too. Look at that footage (`S sheet FILM OUT.jpg --every`).
A scene of your own can use them:  picture(SHOTS, i, draw)  with draw(shot, i) giving a shot's picture at film frame i, also a little outside its slot;
shots_at(SHOTS, i)  says which shots frame i needs.
"""
import cv2
import numpy as np

from core import FPS, H, S, W, fr, smooth

LIGHT = 222, 243, 253


def ease(u):
    u = min(max(u, 0.), 1.)
    return u * u * (3 - 2 * u)


def bright(f, r=26):
    """0-1: how bright each part of the picture is, without its details"""
    return cv2.GaussianBlur(f, (0, 0), r * S).mean(2) / 255


def flood(f, q, colour, dark=False):
    """q 0: all colour, 1: only the picture. In between the colour stays where the picture is bright (or dark)."""
    m = bright(f)
    m = 1 - np.clip(m / max(np.percentile(m, 97), .02), 0, 1) if dark else np.clip(m * 1.5, 0, 1)
    a = smooth(m + 1.15 - 2.6 * q, 0, 1).astype(np.float32)[..., None]
    return f + (np.array(colour, np.float32) - f) * a


def dissolve(a, b, u, j, n):
    x, y = (np.clip(p / 255, 0, 1) ** 1.6 for p in (a, b))
    return ((x + (y - x) * ease(u)) ** (1 / 1.6) * 255).astype(np.float32)


def light(a, b, u, j, n):
    c = j.get("colour", LIGHT)
    return flood(a, 1 - u / .5, c) if u < .5 else flood(b, (u - .5) / .5, c)


def dark(a, b, u, j, n):
    return flood(a, 1 - u / .5, (0, 0, 0), True) if u < .5 else flood(b, (u - .5) / .5, (0, 0, 0), True)


def through_bright(a, b, u, j, n):
    m = bright(a, j.get("soft", 30))
    lo, hi = np.percentile(m, (2, 98))
    m = np.clip((m - lo) / max(hi - lo, .05), 0, 1)
    m = 1 - m if j.get("dark_first") else m
    k = smooth(m - (1.2 - 1.4 * u), -.2, .2).astype(np.float32)[..., None]
    return a + (b - a) * k


def whip(a, b, u, j, n):
    way = j.get("way", "left")
    if way in ("up", "down"):
        a, b = a.transpose(1, 0, 2), b.transpose(1, 0, 2)
    if way in ("right", "down"):
        a, b = a[:, ::-1], b[:, ::-1]
    w = a.shape[1]
    x = u ** 3 * (u * (6 * u - 15) + 10)
    blur = max(int(30 * u * u * (1 - u) ** 2 / max(n, 1) * w * 1.3), 1)          # rather more than the shutter would give: the eye expects it
    # both pictures run on as their own mirror image and melt into each other where they meet: no edge flies past
    first, then = np.concatenate([a[:, ::-1], a, a[:, ::-1], a], 1), np.concatenate([b, b[:, ::-1], b, b[:, ::-1]], 1)
    p = w + int(x * w)
    lo, hi = p - blur, p + w + blur
    k = smooth(np.arange(lo, hi) / w, 1.7, 2.3).astype(np.float32)[None, :, None]
    f = first[:, lo:hi] * (1 - k) + then[:, lo:hi] * k
    f = cv2.blur(cv2.blur(f, (blur, 1)), (max(blur // 2, 1), 1))[:, blur:blur + w]
    if way in ("right", "down"):
        f = f[:, ::-1]
    return np.ascontiguousarray(f.transpose(1, 0, 2) if way in ("up", "down") else f).astype(np.float32)


def moved(f, x, y, X, Y, k, full=False):
    """k times as large, with the point x, y of the picture at X, Y of the frame. full: larger where that is needed to leave no empty edge"""
    if full:
        k = max(k, *(q for p, P in ((x, X), (y, Y)) for q in (P / max(p, .02), (1 - P) / max(1 - p, .02))))
    m = np.float32([[k, 0, X * W - k * x * W], [0, k, Y * H - k * y * H]])
    return cv2.warpAffine(f, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def push(a, b, u, j, n):
    x, y = j.get("at", (.5, .5))

    def at(v):
        v = min(max(v, 0), 1)
        s, k = ease(v), float(smooth(v, .3, .62))
        fa = moved(a, x, y, x, y, 2.6 ** (s * s * 1.6)) if k < 1 else None                  # the way in speeds up,
        fb = moved(b, .5, .5, .5, .5, 1 + .5 * (1 - v) ** 2.2, True) if k > 0 else None     # the way out settles
        return fb if fa is None else fa if fb is None else fa + (fb - fa) * k
    shutter = .8 / max(n, 1)
    return np.mean([at(u + shutter * (c / 6 - .5)) for c in range(7)], 0) if .04 < u < .96 else at(u)


def match(a, b, u, j, n, back=False):
    (ax, ay, aw), (bx, by, bw) = (j["b"], j["a"]) if back else (j["a"], j["b"])
    if aw > bw and not back:                                           # always the smaller one grows; the other way round it is the same film backwards
        return match(b, a, 1 - u, j, n, True)
    v = ease(u / .8)
    x, y, w = ax + (bx - ax) * v, ay + (by - ay) * v, aw ** (1 - v) * bw ** v
    return dissolve(moved(a, ax, ay, x, y, w / aw, True), moved(b, bx, by, x, y, w / bw, True), (u - .42) / .5, j, n)


KINDS = {"dissolve": dissolve, "light": light, "dark": dark, "bright": through_bright, "whip": whip, "push": push, "match": match, "own": dissolve}


def join_at(shots, i):
    """(shot before, shot after, 0-1, the join, frames it lasts) when frame i lies in a join, or None"""
    for p, s in zip(shots, shots[1:]):
        j = s.get("transition_in")
        if isinstance(j, dict) and j.get("kind", "cut") != "cut":
            a, b = fr(s["t0"] - j.get("length", .6) / 2), fr(s["t0"] + j.get("length", .6) / 2)
            if a <= i < b:
                return p, s, (i - a + .5) / (b - a), j, b - a
    return None


def shots_at(shots, i):
    j = join_at(shots, i)
    return list(j[:2]) if j else [next((s for s in reversed(shots) if fr(s["t0"]) <= i), shots[0])]


def picture(shots, i, draw):
    j = join_at(shots, i)
    if not j:
        return draw(shots_at(shots, i)[0], i)
    a, b, u, how, n = j
    if how["kind"] not in KINDS:
        raise ValueError(f"no join called {how['kind']!r}: {', '.join(KINDS)}")
    return KINDS[how["kind"]](draw(a, i).astype(np.float32), draw(b, i).astype(np.float32), u, how, n)
