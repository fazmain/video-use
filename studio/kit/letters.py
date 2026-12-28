"""Words that are part of the picture (not subtitles): typed, fading, glowing, moving without steps.

  f = put(f, "an orchestra", .3, .5, 84)            the base line starts at x, y (fractions of the frame); size as at 1080 lines
  f = put(f, typed(TEXT, t, 7.3), .3, .5, 84)       typed from 7.3 s on, unevenly, as people do;  back=12.6 takes it away again
  f = cursor(f, .3 + width(now, 84), .5, 84, blink(t))
`font` is a file or the name of an installed font, "Georgia:italic". An open font of your own goes into edit/fonts/ with its licence.
"""
import functools
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from core import H, ROOT, S, W, cv2, np, smooth

PAPER = np.array([226, 238, 246], np.float32)          # blue, green, red
AMBER = np.array([92, 172, 255], np.float32)


@functools.lru_cache(None)
def find(font):
    for p in (Path(font), ROOT / font, ROOT / "edit" / "fonts" / font):
        if p.is_file():
            return str(p)
    try:
        return subprocess.run(["fc-match", "-f", "%{file}", font], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        raise SystemExit(f"cannot look up the font {font!r} on this machine: put a font file in edit/fonts/ and name it") from None


@functools.lru_cache(64)
def load(font, size):
    return ImageFont.truetype(find(font), size)


def width(text, size, font="serif:italic"):
    """in fractions of the frame"""
    return load(font, size * 4).getlength(text) / 4 * S / W


@functools.lru_cache(256)
def ink(text, size, font):
    f, pad = load(font, max(size * S, 1)), int(size * S)
    im = Image.new("L", (int(f.getlength(text)) + 2 * pad + 2, 3 * pad + 1))
    ImageDraw.Draw(im).text((pad, 2 * pad), text, 255, font=f, anchor="ls")
    return np.asarray(im, np.float32) / 255, pad


def halo(m, r):
    """a wide soft glow, made small and blown up"""
    s = cv2.resize(m, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(s, (0, 0), max(r * S / 8, .6)), (W, H))[..., None]


def put(f, text, x, y, size, font="serif:italic", colour=PAPER, a=1., glow=0., scale=1., blur=0.):
    if a <= .003 or not text:
        return f
    m, pad = ink(text, size, font)
    k = np.float32([[scale, 0, x * W - pad * scale], [0, scale, y * H - 2 * pad * scale]])
    m = cv2.warpAffine(m, k, (W, H), flags=cv2.INTER_LINEAR)
    if blur > 0:
        m = cv2.GaussianBlur(m, (0, 0), blur * S)
    if glow:
        f = f + halo(m, 22) * colour * glow * a
    return f + (colour - f) * (m * a)[..., None]


def typed(text, t, start, pace=.058, back=None, back_pace=.015):
    """how much of the text stands at t: a letter every `pace` seconds or so, taken away from `back` on"""
    at = start + np.cumsum([0] + [pace * (1.7 if c == " " else .75 + .5 * ((ord(c) * 7 + k * 13) % 10) / 10) for k, c in enumerate(text)])[:-1]
    n = int((at <= t).sum())
    return text[:max(n - int((t - back) / back_pace) - 1, 0) if back is not None and t >= back else n]


def blink(t, period=1.1):
    return .25 + .75 * float(smooth(.5 + .5 * np.cos(t * 2 * np.pi / period), .25, .75))


def cursor(f, x, y, size, a=1., colour=AMBER, glow=1.):
    """a bar after the last letter; y is the base line"""
    if a <= .003:
        return f
    h, w = size * .86 * S, max(size * .05, 2.6) * S
    x0, y0, y1 = x * W, y * H - h * .82, y * H + h * .18
    c, r = np.arange(W) + .5, np.arange(H) + .5
    m = np.outer(np.clip(np.minimum(r - y0, y1 - r) + .5, 0, 1), np.clip(np.minimum(c - x0, x0 + w - c) + .5, 0, 1)).astype(np.float32)
    f = f + (halo(m, 60) * 2.2 + halo(m, 200) * 2.5) * colour * glow * a
    return f + (colour - f) * (m * a)[..., None]
