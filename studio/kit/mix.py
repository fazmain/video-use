"""Voice, music and effects into the film's sound. Run it after the voice, the music or an effect changes:  python mix.py

edit/mix.json, all of it optional:
  {"voice": "voice/voice.wav", "music": "music/song.wav", "effects": [{"file": "edit/hum.wav", "gain": -3, "at": 2.6, "under_voice": -6}],
   "duck": 9, "clear": 13, "music_level": -20, "loudness": -16, "open": [42.57]}
duck: how many dB the music steps back while somebody speaks. clear: how far the voice stands over it at least; it steps back more for that.
music_level: LUFS of the music where nobody does. loudness: LUFS of the whole.
open: moments where the music is back in full at once, not slowly after the voice: a turn that lands on the end of a word.
The music goes down a moment before each line and stays down through short breaths, so it does not pump. In the range where words are understood
(1 to 4 kHz) it gives way a little more. Writes edit/sound.wav, names it in film.json, and writes edit/mix-report.json for the checks. Then `render.py --finish`.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

ROOT = Path(__file__).resolve().parents[2]
SR = 48000


def db(v):
    return 10 ** (v / 20)


def read(path):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode:
        sys.exit(f"cannot read {path}: {r.stderr.decode()[-200:]}")
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)


def lufs(x):
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       input=x.astype(np.float32).tobytes(), capture_output=True).stderr.decode()
    i, p = re.findall(r"I:\s+(-?[\d.]+) LUFS", r), re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)
    return (float(i[-1]) if i else -70.), (float(p[-1]) if p else -70.)


def placed(x, n, at=0.):
    out, p = np.zeros((n, 2)), int(at * SR)
    x = x[max(-p, 0):]
    p = max(p, 0)
    x = x[:max(n - p, 0)]
    out[p:p + len(x)] = x
    return out


def speaking(lines, n, opens=(), breath=1.1, before=.3, rise=.35, fall=.8):
    """0 to 1 for every sample: 1 while somebody speaks and in the short breaths between"""
    runs = []
    for s in lines:
        a, b = s["film"][0][1], s["film"][-1][2]
        if runs and a - runs[-1][1] < breath:
            runs[-1][1] = b
        else:
            runs.append([a, b])
    t, v = np.arange(0, n, 480) / SR, np.zeros(-(-n // 480))
    for a, b in runs:
        v = np.maximum(v, np.interp(t, [a - before - rise, a - before, b + .1, b + .1 + fall], [0, 1, 1, 0]))
    v = v * v * (3 - 2 * v)
    for o in opens:
        until = min([s["film"][0][1] - before - rise for s in lines if s["film"][0][1] > o], default=n / SR)
        v[(t >= o - .005) & (t < until)] = 0
    return np.interp(np.arange(n), np.arange(len(v)) * 480, v)[:, None]


def main():
    plan = json.loads((ROOT / "edit/mix.json").read_text()) if (ROOT / "edit/mix.json").is_file() else {}
    n = round(json.loads((ROOT / "edit/src/film.json").read_text())["length"] * SR)
    voice, book = ROOT / plan.get("voice", "voice/voice.wav"), ROOT / "voice/lines.json"
    lines = json.loads(book.read_text())["lines"] if book.is_file() and voice.is_file() else []
    if lines and lines[-1]["film"][-1][2] > n / SR:
        sys.exit(f"the voice ends at {lines[-1]['film'][-1][2]:.2f} s and the film at {n / SR:.2f}: make the film longer")
    talk = speaking(lines, n, plan.get("open", [])) if lines else np.zeros((n, 1))
    low, duck = talk * plan.get("duck", 9), plan.get("duck", 9)
    music = placed(read(ROOT / plan.get("music", "music/song.wav")), n)
    if lines:
        music *= db(plan.get("music_level", -20) - lufs(music)[0])
        middle = sosfiltfilt(butter(1, [1000, 4000], "band", fs=SR, output="sos"), music, axis=0)
        music = (music - middle * talk * .35) * db(-low)
    rest = music
    for e in plan.get("effects", []):
        rest = rest + placed(read(ROOT / e["file"]), n, e.get("at", 0)) * db(e.get("gain", 0) + talk * e.get("under_voice", 0))
    x, over, faint = rest, [], []
    if lines:
        v = placed(read(voice), n)
        x = rest + v
        ear = butter(2, [250, 4000], "band", fs=SR, output="sos")                    # where speech is understood
        clear = lambda bed: [min(10 * np.log10(((a[p:q] ** 2).mean() + 1e-12) / ((c[p:q] ** 2).mean() + 1e-12)), 40.) for a, c in
                             [(sosfiltfilt(ear, v, axis=0), sosfiltfilt(ear, bed, axis=0))] for p, q in
                             [(int(s["film"][0][1] * SR), int(s["film"][-1][2] * SR)) for s in lines]]
        # where the music swells under a line it steps back further, by up to 8 dB
        more, k = np.clip(plan.get("clear", 13) - np.array(clear(rest)), 0, 8), np.arange(0, n, 480) / SR
        extra = np.interp(k, [t for s in lines for t in (s["film"][0][1], s["film"][-1][2])], np.repeat(more, 2))
        rest = rest * db(-np.interp(np.arange(n) / SR, k, extra)[:, None] * talk)
        x = rest + v
        for s, d in zip(lines, clear(rest)):
            over.append(round(float(d), 1))
            if d < 9:
                print(f"LOOK: line {s['n']} is only {d:.0f} dB over the music and effects: {s['text'][:50]}")
        loud = 10 * np.log10(np.mean([(v[int(s["film"][0][1] * SR):int(s["film"][-1][2] * SR)] ** 2).mean() for s in lines]) + 1e-12)
        ends = [(s["film"][0][1], s["film"][-1][2]) for s in lines]
        for a, b in zip([0] + [e[1] for e in ends], [e[0] for e in ends] + [n / SR]):
            if b - a > 1.2:                                                           # a pause long enough to hear what is under the voice
                d = loud - 10 * np.log10((rest[int((a + .4) * SR):int((b - .3) * SR)] ** 2).mean() + 1e-12)
                if d > 24:
                    faint.append(f"{a:.1f}-{b:.1f}")
        if faint:
            print(f"LOOK: in the pauses at {', '.join(faint)} s the music lies more than 24 dB under the voice: hardly anybody will hear it there")
    for _ in range(3):                                                                # the ceiling takes a little loudness away; give it back
        x = x * db(plan.get("loudness", -16) - lufs(x)[0])
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af",
                            "aresample=192000,alimiter=limit=0.82:level=false:attack=5:release=90,aresample=48000", "-f", "f32le", "-"],
                           input=x.astype(np.float32).tobytes(), capture_output=True)
        x = placed(np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64), n)
    level, peak = lufs(x)
    sf.write(ROOT / "edit/sound.wav", x, SR, subtype="PCM_24")
    film = ROOT / "edit/src/film.json"
    told = json.loads(film.read_text())
    if told.get("sound") != "edit/sound.wav":
        film.write_text(json.dumps(told | {"sound": "edit/sound.wav"}, indent=1) + "\n")
    sha = hashlib.sha256(voice.read_bytes()).hexdigest()[:16] if lines else ""
    (ROOT / "edit/mix-report.json").write_text(json.dumps({"voice": sha, "voice_over_the_rest_db": over, "faint": faint, "duck": duck, "lufs": level, "peak": peak}))
    print(f"edit/sound.wav: {level:.1f} LUFS, peak {peak:.1f} dBFS" + (f"; the voice is {min(over):.0f} to {max(over):.0f} dB over the rest" if over else ""))


if __name__ == "__main__":
    main()
