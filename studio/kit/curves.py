"""The arithmetic of colour: from what a camera recorded to what a screen shows, as one 3D table that ffmpeg applies.

  curves.py KIND OUT.cube      the table that makes footage of this kind look normal; KIND is a name below or a .cube file

Order, always the same: undo the camera's curve -> light, linear, Rec.709 -> exposure, temperature, tint -> back to the screen with a soft
shoulder -> contrast, saturation -> the look. With nothing asked for, ordinary footage comes out exactly as it went in.
"""
import sys
from pathlib import Path

import numpy as np

D65 = (.3127, .3290)
REC709 = ((.64, .33), (.30, .60), (.15, .06))
REC2020 = ((.708, .292), (.170, .797), (.131, .046))
SIZE = 65


# From the makers' published formulas. Each takes the recorded number, 0-1, and gives light with middle grey at 0.18.
def slog3(x):
    return np.where(x >= 171.2102946929 / 1023, 10 ** ((x * 1023 - 420) / 261.5) * .19 - .01, (x * 1023 - 95) * .01125 / (171.2102946929 - 95))


def vlog(x):
    return np.where(x >= .181, 10 ** ((x - .598206) / .241514) - .00873, (x - .125) / 5.6)


def flog(x):
    return np.where(x >= .100537775223865, (10 ** ((x - .790453) / .344676) - .009468) / .555556, (x - .092864) / 8.735631)


def flog2(x):
    return np.where(x >= .100686685370811, (10 ** ((x - .384316) / .245281) - .064829) / 5.555556, (x - .092864) / 8.799461)


def nlog(x):
    return np.where(x >= 452 / 1023, np.exp((x * 1023 - 619) / 150), np.clip(x * 1023 / 650, 0, None) ** 3 - .0075)


def clog3(x):
    y = np.where(x > .15277891, (10 ** ((x - .12240537) / .36726845) - 1) / 14.98325, (x - .12512219) / 1.9754798)
    return .9 * np.where(x < .097465473, -(10 ** ((.12783901 - x) / .36726845) - 1) / 14.98325, y)


def dlog(x):
    return np.where(x > .14, (10 ** (3.89616 * x - 2.27752) - .0108) / .9892, (x - .0929) / 6.025)


def applelog(x):
    return np.where(x >= 47.28711236 * .06641088 ** 2, 2 ** ((x - .69336945) / .08550479) - .00964052, np.sqrt(np.clip(x, 0, None) / 47.28711236) - .05641088)


def hlg(x):
    return 3.75 * np.where(x <= .5, x * x / 3, (np.exp((x - .55991073) / .17883277) + .28466892) / 12)  # 3.75: middle grey to 0.18


def pq(x):
    p = np.clip(x, 0, 1) ** (1 / 78.84375)
    nits = 10000 * (np.clip(p - .8359375, 0, None) / (18.8515625 - 18.6875 * p)) ** (1 / .1593017578125)
    return (nits / 203) ** (1 / 1.2)  # 203 nits is paper white; the power undoes the screen's own contrast


def _709(x):
    return np.where(x < .081, x / 4.5, ((np.clip(x, 0, None) + .099) / 1.099) ** (1 / .45))


def _screen(x):
    x = np.clip(x, 0, None)
    return np.where(x < .018, x * 4.5, 1.099 * x ** .45 - .099)


# kind: curve, the camera's primaries, whether the formula counts raw file numbers (64 is black) instead of decoded video
KINDS = {
    "sdr": (_709, REC709, False),
    "hlg": (hlg, REC2020, False),
    "pq": (pq, REC2020, False),
    "applelog": (applelog, REC2020, False),
    "slog3": (slog3, ((.766, .275), (.225, .800), (.089, -.087)), True),        # S-Gamut3.Cine
    "slog3-sgamut3": (slog3, ((.730, .280), (.140, .855), (.100, -.050)), True),
    "vlog": (vlog, ((.730, .280), (.165, .840), (.100, -.030)), True),
    "flog": (flog, REC2020, True),
    "flog2": (flog2, REC2020, True),
    "nlog": (nlog, REC2020, True),
    "clog3": (clog3, ((.740, .270), (.170, 1.140), (.080, -.100)), True),       # Cinema Gamut
    "dlog": (dlog, ((.71, .31), (.21, .88), (.09, -.08)), True),                # not D-Log M: its curve is unpublished, use DJI's own .cube
}


def to_xyz(prim):
    m = np.array([[x / y, 1, (1 - x - y) / y] for x, y in prim]).T
    x, y = D65
    return m * np.linalg.solve(m, np.array([x / y, 1, (1 - x - y) / y]))


def to_709(prim):
    return np.linalg.solve(to_xyz(REC709), to_xyz(prim))


LUMA = to_xyz(REC709)[1]


def read_cube(path):
    """a .cube file as (table indexed [r, g, b], low, high); 1D tables too"""
    n, one, lo, hi, rows = 0, False, [0.] * 3, [1.] * 3, []
    for line in Path(path).read_text(errors="replace").splitlines():
        w = line.split()
        if not w or w[0].startswith("#") or w[0] == "TITLE":
            continue
        if w[0] in ("LUT_3D_SIZE", "LUT_1D_SIZE"):
            n, one = int(w[1]), "1D" in w[0]
        elif w[0] == "DOMAIN_MIN":
            lo = [float(v) for v in w[1:4]]
        elif w[0] == "DOMAIN_MAX":
            hi = [float(v) for v in w[1:4]]
        elif w[0].endswith("INPUT_RANGE"):
            lo, hi = [float(w[1])] * 3, [float(w[2])] * 3
        elif w[0][0] in "-.0123456789":
            rows.append([float(v) for v in w[:3]])
    t = np.array(rows)
    if n < 2 or len(t) != (n if one else n ** 3):
        raise ValueError(f"{path} is not a usable .cube file")
    return (t if one else t.reshape(n, n, n, 3).transpose(2, 1, 0, 3)), np.array(lo), np.array(hi)


def through(v, cube):
    """colours (..., 3) through a table, blending between its points"""
    t, lo, hi = cube
    n = len(t)
    p = np.clip((v - lo) / (hi - lo), 0, 1) * (n - 1)
    if t.ndim == 2:
        return np.stack([np.interp(p[..., c], np.arange(n), t[:, c]) for c in range(3)], -1)
    k = np.minimum(p.astype(int), n - 2)
    f, out = p - k, 0
    for i in range(8):
        d = [(i >> c) & 1 for c in range(3)]
        w = np.prod([f[..., c] if d[c] else 1 - f[..., c] for c in range(3)], 0)
        out = out + w[..., None] * t[k[..., 0] + d[0], k[..., 1] + d[1], k[..., 2] + d[2]]
    return out


def shoulder(c, top, knee):
    """leaves everything under the knee alone and bends the rest so that `top` lands exactly on white"""
    if top <= 1:
        return c
    m = (top - knee) / (1 - knee)
    u = np.clip((c - knee) / (top - knee), 0, 1)
    return np.where(c > knee, knee + (1 - knee) * m * u / (1 + (m - 1) * u), c)


def steeper(c, k, pivot=.42):
    """contrast around middle grey; black and white stay where they are"""
    c = np.clip(c, 0, 1)
    return np.where(c < pivot, pivot * (c / pivot) ** k, 1 - (1 - pivot) * ((1 - c) / (1 - pivot)) ** k)


def gains(g):
    """what exposure (stops), temp (+ is warmer) and tint (+ is pinker) do to red, green and blue light"""
    t, m = g.get("temp", 0) / 2, g.get("tint", 0) / 2
    k = 2. ** np.array([t, -m, -t])
    return k / (k @ LUMA) * 2. ** g.get("exposure", 0)


def look(c, g, folder="."):
    """The film's own colours, on a picture that is already right. All parts are optional:
    contrast, saturation (1 = as is), shadows / highlights ([r, g, b] to add there, about -.05 to .05), fade (lifts black), lut (a .cube), strength (0-1)"""
    v = steeper(c, g.get("contrast", 1))
    y = (v @ LUMA)[..., None]
    v = y + (v - y) * g.get("saturation", 1)
    v = v + np.array(g.get("shadows", [0, 0, 0])) * 4 * y * (1 - y) ** 2 + np.array(g.get("highlights", [0, 0, 0])) * 4 * y * y * (1 - y)
    v = v + g.get("fade", 0) * (1 - v)
    if g.get("lut"):
        v = through(np.clip(v, 0, 1), read_cube(Path(folder) / g["lut"]))
    return c + (v - c) * g.get("strength", 1)


def develop(v, kind="sdr", grade=None, look_=None, full=False, folder="."):
    """recorded colours (..., 3), 0-1, to finished ones. `full`: the file uses the whole range of numbers, not video levels."""
    g = grade or {}
    if kind.endswith(".cube"):
        v, kind = np.clip(through(v, read_cube(Path(folder) / kind)), 0, 1), "sdr"
    curve, prim, raw = KINDS[kind]
    k = gains(g)
    if kind == "sdr" and np.allclose(k, 1):
        c = v
    else:
        x = curve((v * 876 + 64) / 1023 if raw and not full else v)
        if kind != "sdr":
            x = x @ to_709(prim).T
            y = np.clip(x @ LUMA, 0, None)[..., None]
            low = np.minimum(x.min(-1, keepdims=True), 0)
            x = y + (x - y) * np.where(low < 0, y / np.maximum(y - low, 1e-9), 1)    # colours a screen cannot show: less colour, same light
        top = float(_screen(curve(np.array(1.)) * k.max()))
        c = shoulder(_screen(x * k), top, .8 if kind == "sdr" else .7)
    c = steeper(c, g["contrast"]) if g.get("contrast", 1) != 1 else c
    if g.get("saturation", 1) != 1:
        y = (c @ LUMA)[..., None]
        c = y + (c - y) * g["saturation"]
    return np.clip(look(c, look_, folder) if look_ else c, 0, 1)


def write_cube(path, size=SIZE, **how):
    n = np.linspace(0, 1, size)
    b, g, r = np.meshgrid(n, n, n, indexing="ij")       # red runs fastest
    t = develop(np.stack([r, g, b], -1).reshape(-1, 3), **how)
    with open(path, "w") as f:
        f.write(f"LUT_3D_SIZE {size}\n")
        np.savetxt(f, t, "%.5f")


if __name__ == "__main__":
    if len(sys.argv) != 3 or not (sys.argv[1] in KINDS or sys.argv[1].endswith(".cube")):
        sys.exit(f"{__doc__}\nkinds: {', '.join(KINDS)}")
    write_cube(sys.argv[2], kind=sys.argv[1])
