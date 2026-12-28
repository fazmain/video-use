"""Shared picture tools for a film made as code. Copied into a project's edit/src/ by `studio.py kit`; change it there as the film needs.

film.json beside this file holds the settings. FILM_H picks the height the film is made at: 540 for looking, 1080 for the finish.
Pictures are float32 or uint8 arrays, BGR, 0-255. Lengths written in 1080 terms are multiplied by S.
Clips come out of `load` and `Src` with their colour already done: camera curve undone, shot balanced, look applied (grade.json, see colour.py).
"""
import functools
import hashlib
import json
import math
import os
import re
import subprocess
import threading
from pathlib import Path

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):  # each segment is its own process; one thread each
    os.environ.setdefault(_k, "1")
import cv2
import numpy as np

import curves
from words import Words

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("FILM_ROOT", HERE.parents[1])).resolve()
FILM = json.loads((HERE / "film.json").read_text())
FPS = FILM["fps"]
FULL_W, FULL_H = FILM["size"]
H = int(os.environ.get("FILM_H", "540"))
S = H / FULL_H                          # pixels here per pixel of the finished film
W = round(FULL_W * S / 2) * 2
LENGTH = FILM["length"]
CACHE = Path(os.environ.get("FILM_CACHE", Path.home() / ".cache/studio/work" /
                            f"{ROOT.name}-{hashlib.sha1(str(ROOT).encode()).hexdigest()[:8]}")).resolve()
TABLES = CACHE / "colour"
TABLES.mkdir(parents=True, exist_ok=True)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def fr(t):
    """The frame a cut at time t lands on: at the hit or the one just before it, never after."""
    return int(math.floor(t * FPS + 1e-4))


def smooth(x, a, b):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def quint(u):
    """0 to 1 with a soft start and a soft landing, for camera moves."""
    u = float(np.clip(u, 0, 1))
    return u * u * u * (u * (6 * u - 15) + 10)


# --- clips -----------------------------------------------------------------------------------------------------------

def clip_path(name):
    p = ROOT / "clips" / name
    if p.exists():
        return p
    found = sorted(q for q in (ROOT / "clips").iterdir() if q.stem == name)
    if not found:
        raise FileNotFoundError(f"no clip {name} in {ROOT / 'clips'}")
    return found[0]


@functools.lru_cache(None)
def props(clip):
    """width, height (as shown, after any rotation) and frame rate"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,r_frame_rate:stream_side_data=rotation", "-of", "json", str(clip_path(clip))],
                       capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    rates = [int(a) / int(b) for a, b in (s[k].split("/") for k in ("avg_frame_rate", "r_frame_rate")) if int(b) and int(a)]
    turn = next((int(d["rotation"]) for d in s.get("side_data_list", []) if "rotation" in d), 0)
    w, h = s["width"], s["height"]
    return (h, w, rates[0]) if turn % 180 else (w, h, rates[0])


@functools.lru_cache(None)
def interlaced(clip):
    """True if the clip stores two half-pictures per frame (old video): those show as combs on anything that moves. Measured once, then kept."""
    p = clip_path(clip)
    kept = CACHE / "interlaced" / f"{p.stem}-{p.stat().st_size}"
    if kept.exists():
        return kept.read_text() == "1"
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(p), "-vf", "idet", "-frames:v", "240", "-an", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    m = re.findall(r"Multi frame detection: TFF:\s*(\d+) BFF:\s*(\d+) Progressive:\s*(\d+)", r)
    yes = bool(m) and int(m[-1][0]) + int(m[-1][1]) > 2 * int(m[-1][2])
    kept.parent.mkdir(exist_ok=True)
    tmp = kept.with_name(f"{kept.name}.{os.getpid()}")
    tmp.write_text("1" if yes else "0")
    os.replace(tmp, kept)
    return yes


@functools.lru_cache(None)
def recorded():
    """how each clip's colour was recorded, from clips.tsv: sdr, hlg, slog3 ... or a .cube file"""
    p = ROOT / "clips.tsv"
    rows = [x.split("\t") for x in p.read_text().splitlines()] if p.exists() else [[]]
    return {x[0]: x[rows[0].index("colour")] for x in rows[1:]} if "colour" in rows[0] else {}


@functools.lru_cache(None)
def grades():
    p = HERE / "grade.json"
    return json.loads(p.read_text()) if p.exists() else {}


def recipe(clip, a, b, book=None):
    """everything that decides the colour of this stretch: the numbers of the shot in grade.json that shares most of it"""
    book, name = grades() if book is None else book, clip_path(clip).name
    kind = recorded().get(name, "sdr").rstrip("?")
    mine = [g for g in book.get("shots", {}).values() if g["clip"] == name]
    g = max(mine, key=lambda g: min(b, g["out"]) - max(a, g["in"]), default={})
    g = {k: g[k] for k in ("exposure", "temp", "tint", "contrast", "saturation", "look") if k in g}
    return {"kind": kind, "look_": book.get("looks", {}).get(g.pop("look", "main")) or {}, "grade": g}


def colour_id(rec):
    """changes when anything that decides the colour changes, the .cube files too"""
    h = hashlib.sha1(json.dumps(rec, sort_keys=True).encode())
    for f in (HERE / "curves.py", ROOT / rec["kind"], ROOT / (rec["look_"].get("lut") or "")):
        if f.is_file():
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


@functools.lru_cache(None)
def colour_tags(clip):
    """matrix and range as ffmpeg's scale wants them. Files that do not say follow the custom: Rec.601 below 720 lines, Rec.709 above."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_space,color_range,pix_fmt",
                        "-of", "json", str(clip_path(clip))], capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    kind = recorded().get(clip_path(clip).name, "sdr").rstrip("?")
    small = min(props(clip)[:2]) < 720
    matrix = {"bt709": "bt709", "smpte170m": "bt601", "bt470bg": "bt601", "bt2020nc": "bt2020", "smpte240m": "smpte240m", "fcc": "fcc"}.get(
        s.get("color_space"), "bt2020" if kind in ("hlg", "pq") else "bt601" if small else "bt709")
    return matrix, s.get("color_range") == "pc" or s.get("pix_fmt", "").startswith("yuvj")


def colour_vf(clip, rec, size=None):
    """ffmpeg filters that take a clip's own numbers to finished colour, in 12 bits until the very end. Run them in the folder TABLES.
    rec None: exactly as filmed"""
    matrix, full = colour_tags(clip)
    vf = [f"scale={f'{size[0]}:{size[1]}:' if size else ''}in_color_matrix={matrix}:in_range={'pc' if full else 'tv'}:"
          "flags=lanczos+accurate_rnd+full_chroma_int"]
    if rec is None or (rec["kind"] == "sdr" and not rec["look_"] and all(rec["grade"].get(k, d) == d for k, d in (
            ("exposure", 0), ("temp", 0), ("tint", 0), ("contrast", 1), ("saturation", 1)))):
        return vf + ["format=bgr24"]
    p = TABLES / f"{colour_id(rec)}{'-full' if full else ''}.cube"
    if not p.exists():
        tmp = p.with_name(f"{p.name}.{os.getpid()}-{threading.get_ident()}")
        curves.write_cube(tmp, **rec, full=full, folder=ROOT)
        os.replace(tmp, p)
    return vf + ["format=gbrp12le", f"lut3d=file={p.name}:interp=tetrahedral", "format=bgr24"]


USED = {}  # which colour this process gave to which stretch; render.py keeps it, so that a new grade redoes only the segments it touches


def fit(clip, w=1.):
    """The size to load a clip at when view(..., w=w) is the closest you go. Large footage at full size does not fit in memory."""
    a, b, _ = props(clip)
    k = min(1., W / (w * a))
    return max(2, round(a * k / 2) * 2), max(2, round(b * k / 2) * 2)


def load(clip, a, b, size=None):
    """Every frame from a to b seconds at the clip's own rate (uint8), colour done. Interlaced clips are repaired."""
    w, h, f = props(clip)
    rec = recipe(clip, a, b)
    USED[f"{clip}\t{a}\t{b}"] = colour_id(rec)
    vf = (["bwdif=mode=send_frame"] if interlaced(clip) else []) + colour_vf(clip, rec, size)
    if size:
        w, h = size
    n = int(round((b - a) * f)) + 1
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{max(a - .0005, 0):.4f}", "-i", str(clip_path(clip)),
                          "-frames:v", str(n), "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         capture_output=True, check=True, cwd=TABLES).stdout
    k = len(raw) // (w * h * 3)
    if not k:
        raise ValueError(f"{clip} has no picture at {a:.2f} s")
    return np.frombuffer(raw[:k * w * h * 3], np.uint8).reshape(k, h, w, 3)


_dis = None


def flow(a, b, scale=.5):
    """how every point of a moves to reach b"""
    global _dis
    if _dis is None:
        _dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    g = [cv2.cvtColor(cv2.resize(np.clip(q, 0, 255).astype(np.uint8), None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA),
                      cv2.COLOR_BGR2GRAY) for q in (a, b)]
    return cv2.resize(cv2.GaussianBlur(_dis.calc(g[0], g[1], None), (0, 0), 1.5), (a.shape[1], a.shape[0])) / scale


def tween(a, b, u, both=None):
    """The picture u of the way from a to b, moved along optical flow. Where the two directions disagree it blends instead of tearing."""
    a32, b32 = a.astype(np.float32), b.astype(np.float32)
    if u < .02:
        return a32
    if u > .98:
        return b32
    ab, ba = both or (flow(a, b), flow(b, a))
    gy, gx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(np.float32)

    def move(im, f, k):
        return cv2.remap(im, gx + k * f[:, :, 0], gy + k * f[:, :, 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    off = ab + move(ba, ab, 1)
    bad = cv2.GaussianBlur(smooth(np.hypot(off[:, :, 0], off[:, :, 1]), 1.5, 5.).astype(np.float32), (0, 0), 3)[:, :, None]
    return (move(a32, ab, -u) * (1 - u) + move(b32, ba, u - 1) * u) * (1 - bad) + (a32 * (1 - u) + b32 * u) * bad


class Src:
    """A stretch of a clip kept in memory. near(t): the closest real frame. mid(t): a made in-between, for slow motion."""

    def __init__(self, clip, a, b, size=None):
        self.f = props(clip)[2]
        self.a = math.floor(max(a, 0) * self.f + 1e-3) / self.f  # start exactly on a frame, so two segments of one shot always agree
        self.F = load(clip, self.a, b + 2 / self.f, size)
        self._flow = (None, None)

    def _at(self, t):
        return float(min(max((t - self.a) * self.f, 0), len(self.F) - 1))

    def near(self, t):
        return self.F[int(round(self._at(t)))]

    def mid(self, t):
        q = self._at(t)
        k = int(q)
        if k >= len(self.F) - 1:
            return self.F[-1].astype(np.float32)
        if self._flow[0] != k:
            self._flow = (k, (flow(self.F[k], self.F[k + 1]), flow(self.F[k + 1], self.F[k])))
        return tween(self.F[k], self.F[k + 1], q - k, self._flow[1])


# --- pictures --------------------------------------------------------------------------------------------------------

def view(im, cx=.5, cy=.5, w=1., ang=0, dx=0, dy=0, border=cv2.BORDER_CONSTANT):
    """Crop to the film's frame. cx, cy, w: centre and width as fractions of the picture; ang: degrees; dx, dy: where the centre lands."""
    h0, w0 = im.shape[:2]
    k = W / (w * w0)
    m = cv2.getRotationMatrix2D((cx * w0 - .5, cy * h0 - .5), ang, k)
    m[0, 2] += (W - 1) / 2 - (cx * w0 - .5) + dx * W
    m[1, 2] += (H - 1) / 2 - (cy * h0 - .5) + dy * H
    if k < .75:
        im = cv2.GaussianBlur(im, (0, 0), .42 / k)
    return cv2.warpAffine(im, m, (W, H), flags=cv2.INTER_LINEAR if k < .75 else cv2.INTER_CUBIC, borderMode=border).astype(np.float32)


def enlarged(clip, w=1.):
    """How many times view(..., w=w) enlarges this clip in the finished film. Past about 2, look at it full size before you rely on it."""
    return FULL_W / (w * props(clip)[0])


def cover(clip):
    """the largest w for view() that leaves no empty edge"""
    a, b, _ = props(clip)
    return min(1., b * FULL_W / (a * FULL_H))


def saturate(f, k):
    g = f.mean(2, keepdims=True)
    return g + (f - g) * k


def rolloff(f, k=165., p=1.15):
    """soft shoulder: bright parts bend towards white instead of clipping"""
    return 255 * (1 - np.exp(-(np.clip(f, 0, None) / k) ** p))


def crisp(f, amt=.35, r=1.1):
    return np.clip(f + amt * (f - cv2.GaussianBlur(f, (0, 0), r * H / 540)), 0, 255)


def lift(f, floor=10, ramp=60, spill=.45):
    """Something bright on a dark, uneven background: the background goes to black, the thing keeps its light."""
    g = f.astype(np.float32)
    low = cv2.GaussianBlur(cv2.erode(cv2.resize(g, (64, 36), interpolation=cv2.INTER_AREA), np.ones((9, 9))), (0, 0), 6)
    low = cv2.resize(low, (g.shape[1], g.shape[0]))
    a = smooth((g - low).max(2), floor, floor + ramp)[:, :, None]
    return np.clip((g - low * spill) * a, 0, 255).astype(np.float32)


def largest(mask, keep=.12, grow=9):
    """Keep the biggest pieces of a 0-1 mask; drop specks."""
    n, lab, st, _ = cv2.connectedComponentsWithStats((mask > .4).astype(np.uint8))
    if n < 2:
        return mask
    ok = np.zeros(n, np.float32)
    ok[1:] = st[1:, 4] > st[1:, 4].max() * keep
    return mask * cv2.GaussianBlur(cv2.dilate(ok[lab], np.ones((grow, grow))), (0, 0), 2)


_noise = None


def grain(f, i, amt=1.):
    """Fine grain: strongest in the middle tones, none in true black. The same frame always gets the same grain."""
    global _noise
    if _noise is None:
        g = np.random.RandomState(7).normal(0, 1, (H + 256, W + 256)).astype(np.float32)
        if H > 720:
            g = cv2.GaussianBlur(g, (0, 0), .75)
        _noise = g / g.std()
    a, b = np.random.RandomState(1000 + i).randint(0, 256, 2)
    top = np.clip(f.max(2), 0, 255)
    k = (.35 + 3.4 * np.sqrt(top / 255) * (1 - .45 * top / 255)) * (top > 1.2)
    return f + (_noise[a:a + H, b:b + W] * k * amt)[:, :, None]


WORDS = Words(FILM, ROOT, H, W)


def finished(scene, i):
    """Frame i of a scene as it goes on disk, subtitles on top. A scene returns a picture, or (picture, amount of grain)."""
    r = scene.frame(i)
    f, g = r if isinstance(r, tuple) else (r, 1.)
    if f.shape != (H, W, 3):
        raise ValueError(f"frame {i} is {f.shape}, not {(H, W, 3)}")
    return np.clip(WORDS.draw(grain(f.astype(np.float32), i, g), i) + .5, 0, 255).astype(np.uint8)


class Pipe:
    """Frames in, H.264 out."""

    def __init__(self, path, crf=14, preset="medium"):
        self.p = subprocess.Popen(["ffmpeg", "-y", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                                   "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                                   "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264",
                                   "-threads", "2", "-crf", str(crf), "-preset", preset, "-g", str(2 * round(FPS)),
                                   "-video_track_timescale", "30000", "-f", "mp4", str(path)], stdin=subprocess.PIPE)

    def put(self, f):
        self.p.stdin.write(f.tobytes())

    def close(self):
        self.p.stdin.close()
        if self.p.wait():
            raise RuntimeError("ffmpeg could not write the pictures")


def sheet(ims, cols, path, labels=None, w=320, gap=3):
    h = round(w * FULL_H / FULL_W)
    out = np.full((-(-len(ims) // cols) * (h + gap), cols * (w + gap), 3), 30, np.uint8)
    for i, im in enumerate(ims):
        im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
        for c, th in ((0, 3), (255, 1)) if labels else ():
            cv2.putText(im, str(labels[i]), (4, 12), 0, .38, (c, c, c), th, cv2.LINE_AA)
        y, x = i // cols * (h + gap), i % cols * (w + gap)
        out[y:y + h, x:x + w] = im
    if not cv2.imwrite(str(path), out):
        raise OSError(f"could not write {path}")
