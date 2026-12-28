"""Makes a raw voice recording sound better without making it somebody else's. Used by voice.py; the settings of a film are in voice/sound.json:

  noise   0.8   room noise, hum, clicks and some of the echo: 0 off, 1 everything the model can find. Lower it if the voice sounds watery
  pitch   0.4   light correction: cracks and squeaks are drawn back, a trembling voice is calmed, a line read much
                higher or lower than the rest comes closer. A healthy melody is left alone. 0 off
  shift   0     the whole voice in semitones; -1 is a little deeper. The sound of the throat stays as it is, so it does not turn into a cartoon
  lively  1     1.2 makes a flat reading a little more varied, 0.8 calmer
  tone    "natural", "warm", "clear" or "off": the microphone's faults are evened out towards how a voice sounds up close
  level   0.7   lines spoken too softly or loudly come closer to the others; loud syllables are held, sharp s softened. 0 off

After a change run `studio.py voice PROJECT`: nothing is recognised again. voice/before-after.wav plays one line raw, then polished, equally loud.
The noise model is DeepFilterNet 3 (MIT/Apache), the pitch is moved by Praat (GPL); both run here. The model is fetched once.
"""
import hashlib
import os
import platform
import subprocess
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.signal import butter, fftconvolve, firwin2, sosfiltfilt, welch

SR = 48000
DEFAULT = {"noise": .8, "pitch": .4, "shift": 0, "lively": 1, "tone": "natural", "level": .7}
URL = "https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-"
BUILDS = {  # system, machine -> file, its fingerprint
    ("Linux", "x86_64"): ("x86_64-unknown-linux-musl", "70775e251eee44c0f2451a1e833326cf8bcbbe304d3e7cd12851e6fce72ef7da"),
    ("Linux", "aarch64"): ("aarch64-unknown-linux-gnu", "14e02a1c0028f3ca0bdf83b62b3336e56ba0556894ef295a95e8573f06557166"),
    ("Darwin", "x86_64"): ("x86_64-apple-darwin", "d3be84003acb7c23e738ad7f70a158ec779a8d233a82e7fa3e717d112eb5b50f"),
    ("Darwin", "arm64"): ("aarch64-apple-darwin", "4601e7f4e4c03e59a4c5b5000216ef3add3e808799cfccd95e14e83ea4611081"),
    ("Windows", "AMD64"): ("x86_64-pc-windows-msvc.exe", "75e11fa16445f560cb6b021521ddb89e89270d13b83089705d98776f58fd7915"),
}
# how loud each part of a voice is on average, dB (after the long-term average speech spectrum of Byrne et al., 1994)
BANDS = np.array([100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000])
VOICE = np.array([54.4, 57.7, 56.8, 60.2, 60.3, 59, 62.1, 62.1, 60.5, 56.8, 53.7, 53, 52, 48.7, 48.1, 46.8, 45.6, 44.5, 44.3, 43.7, 43.4])


def ffmpeg(x, chain):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", chain, "-ar", str(SR), "-f", "f32le", "-"],
                       input=x.astype(np.float32).tobytes(), capture_output=True)
    y = np.frombuffer(r.stdout, np.float32)
    return np.pad(y, (0, max(len(x) - len(y), 0)))[:len(x)].astype(np.float64) if len(y) else x


def level(x):
    return 10 * np.log10(float((np.asarray(x, np.float64) ** 2).mean()) + 1e-12)


# --- noise ------------------------------------------------------------------------------------------------------------

def denoiser():
    """The noise model's program, fetched once and checked, or None"""
    build, sha = BUILDS.get((platform.system(), platform.machine()), (None, None))
    if not build:
        return None
    exe = Path(os.environ.get("STUDIO_HOME") or Path.home() / ".cache" / "studio") / "bin" / ("deep-filter-" + build)
    if not exe.is_file():
        try:
            data = urllib.request.urlopen(URL + build, timeout=120).read()
        except OSError:
            return None
        if hashlib.sha256(data).hexdigest() != sha:
            print("LOOK: the noise model that was downloaded is not the expected file; it is not used")
            return None
        exe.parent.mkdir(parents=True, exist_ok=True)
        part = exe.with_name(exe.name + ".part")
        part.write_bytes(data)
        part.chmod(0o755)
        part.replace(exe)
    return exe


def quieten(x, amount):
    if amount <= 0:
        return x
    exe = denoiser()
    if exe:
        with tempfile.TemporaryDirectory() as d:
            sf.write(f"{d}/in.wav", np.concatenate([x, np.zeros(SR // 10)]), SR, subtype="FLOAT")
            r = subprocess.run([str(exe), "-D", "-a", f"{100 if amount >= 1 else 6 + 30 * amount:.0f}", "-o", f"{d}/out", f"{d}/in.wav"], capture_output=True)
            if r.returncode == 0:
                y, _ = sf.read(f"{d}/out/in.wav")
                return np.pad(y, (0, max(len(x) - len(y), 0)))[:len(x)]
    print("LOOK: the noise model does not run here; a simple noise filter was used instead")
    return ffmpeg(x, f"afftdn=nr={12 * amount:.0f}:tn=1")


# --- pitch ------------------------------------------------------------------------------------------------------------

def beyond(v, free):
    """what lies outside +-free"""
    return np.sign(v) * np.maximum(np.abs(v) - free, 0)


def correction(t, s, s0, amount, lively):
    """How many semitones to move each point of one line. s: its pitch over the speaker's middle; s0: the line's middle.
    The free ranges are those of healthy speech, in which sentences fall towards their end and accents leap; only what leaves them is drawn back."""
    d, grid = s - s0, np.arange(t[0], t[-1] + .01, .01)
    # the tracker sometimes slips an octave from one point to the next: hands off. A real crack climbs there and back
    part = np.cumsum(np.concatenate([[0], (np.abs(np.diff(s)) > 8) | (np.diff(t) > .04)]))
    wild = np.array([abs(np.median(d[part == k])) > 9 for k in part]) | (np.abs(d) > 15)
    if wild.all():
        return np.zeros(len(t))
    line = np.interp(grid, t[~wild], d[~wild])
    calm = gaussian_filter1d(line, 4.5)
    leap = gaussian_filter1d(line, 1.5) - median_filter(line, min(61, len(line)), mode="nearest")
    squeak = beyond(leap, 4)                                            # accents rise four semitones over their surroundings, cracks more
    at = lambda v: np.interp(t, grid, v)
    out = -min(2 * amount, 1) * at(squeak) - min(1.5 * amount, 1) * np.clip(beyond(d - at(calm), .5), -1, 1)
    out = out - min(1.5 * amount, 1) * float(beyond(np.array(s0), 3)) + (lively - 1) * np.clip(at(calm), -5, 5)
    return np.where(wild, 0, np.clip(out, -5, 5))


def tune(x, lines, amount, shift=0, lively=1):
    """Light pitch correction, line by line. Returns the sound and what was done."""
    if not (amount or shift or lively != 1):
        return x, {}
    try:
        import parselmouth
        from parselmouth.praat import call
    except ImportError:
        print("LOOK: praat-parselmouth is not installed, so the pitch was left alone")
        return x, {}
    def track(p):
        f = p.selected_array["frequency"]
        return f[f > 0]
    whole = np.concatenate([x[int(a * SR):int(b * SR)] for a, b in lines])
    f = track(parselmouth.Sound(whole, SR).to_pitch_ac(pitch_floor=60, pitch_ceiling=600))
    if len(f) < 20:
        return x, {}
    low, high = max(np.percentile(f, 25) * .72, 50), min(np.percentile(f, 75) * 1.9, 700)      # the range of this speaker
    f = track(parselmouth.Sound(whole, SR).to_pitch_ac(pitch_floor=low, pitch_ceiling=high))
    if len(f) < 20:
        return x, {}
    middle, y, moved, where = float(np.median(f)), x.copy(), [], []
    for number, (a, b) in enumerate(lines):
        p, q = max(int((a - .05) * SR), 0), min(int((b + .05) * SR), len(x))
        part = parselmouth.Sound(x[p:q], SR)
        if part.duration < 3.2 / low:
            continue
        work = call(part, "To Manipulation", .01, low, high)
        tier = call(work, "Extract pitch tier")
        n = call(tier, "Get number of points")
        if n < 8:
            continue
        t = np.array([call(tier, "Get time from index", k) for k in range(1, n + 1)])
        s = 12 * np.log2(np.array([call(tier, "Get value at index", k) for k in range(1, n + 1)]) / middle)
        move = correction(t, s, float(np.median(s)), amount, lively) + shift
        if np.abs(move).max() < .15:
            continue
        call(tier, "Remove points between", 0, part.duration)
        for k in range(n):
            call(tier, "Add point", t[k], middle * 2 ** ((s[k] + move[k]) / 12))
        call([tier, work], "Replace pitch tier")
        new = call(work, "Get resynthesis (overlap-add)").values[0][:q - p]
        new = np.pad(new, (0, q - p - len(new)))
        edge = np.minimum(np.minimum(np.arange(q - p), np.arange(q - p)[::-1]) / (.02 * SR), 1)
        y[p:q] = x[p:q] * (1 - edge) + new * edge
        moved.append(np.abs(move - shift))
        where.append(number)
    done = np.concatenate(moved) if moved else np.zeros(1)
    return y, {"middle_hz": round(middle), "range_hz": [round(low), round(high)], "moved_mean": round(float(done.mean()), 2), "moved_most": round(float(done.max()), 2),
               "most_in": where[int(np.argmax([m.max() for m in moved]))] if moved else None}


# --- tone and level ---------------------------------------------------------------------------------------------------

def balance(x, lines, tone):
    """The curve that brings the recording half way to an ordinary voice, never more than 6 dB in any place: {Hz: dB}"""
    f, p = welch(np.concatenate([x[int(a * SR):int(b * SR)] for a, b in lines]), SR, nperseg=8192)
    has = np.array([10 * np.log10(p[(f >= c / 1.122) & (f < c * 1.122)].sum() + 1e-15) for c in BANDS])
    mid = (BANDS >= 200) & (BANDS <= 4000)
    off = (VOICE - VOICE[mid].mean()) - (has - has[mid].mean())
    gain = gaussian_filter1d(.5 * np.clip(off, -12, 12), 1.2, mode="nearest")
    gain[off > 20] = 0                                                  # nothing is there to be lifted but noise
    gain = np.minimum(gain, np.where(BANDS < 125, 0, np.where(BANDS > 7000, 3, 6)))
    oct_ = lambda c, w: np.exp(-(np.log2(BANDS / c) / w) ** 2)
    return gain + {"warm": 2.5 * oct_(200, .8) - 1.5 * oct_(4000, .9), "clear": 2.5 * oct_(4500, .9) - 2 * oct_(320, .7)}.get(tone, 0)


def equalise(x, gain):
    grid = np.concatenate([[0, 60], BANDS, [14000, SR / 2]])
    amp = 10 ** (np.concatenate([[gain[0]] * 2, gain, [gain[-1]] * 2]) / 20)
    h = firwin2(4095, grid, amp, fs=SR)
    return fftconvolve(x, h, "same")                                    # symmetrical, so nothing moves in time


def ride(x, lines, amount):
    """Each line towards the middle loudness, with slow changes in the pauses"""
    each = np.array([level(x[int(a * SR):int(b * SR)]) for a, b in lines])
    move = np.clip((np.median(each) - each) * amount, -8, 8)
    t = np.array([v for a, b in lines for v in (a - .05, b + .05)])
    if len(t) > 1:
        t = np.maximum.accumulate(t)
    return x * 10 ** (np.interp(np.arange(0, len(x), 480) / SR, t, np.repeat(move, 2)).repeat(480)[:len(x)] / 20), move


# --- all of it --------------------------------------------------------------------------------------------------------

def polish(raw, lines, settings, compare=None):
    """raw: samples at 48 kHz; lines: [(from, to)] in it. The same length comes back, every word at its old place. Returns (sound, report)."""
    odd = set(settings) - set(DEFAULT)
    if odd:
        raise SystemExit(f"voice/sound.json: unknown {', '.join(sorted(odd))}; there are {', '.join(DEFAULT)}")
    how = DEFAULT | settings
    x = raw.astype(np.float64)
    speech = lambda v: level(np.concatenate([v[int(a * SR):int(b * SR)] for a, b in lines]))
    rest = np.ones(len(x), bool)
    for a, b in lines:
        rest[max(int((a - .15) * SR), 0):int((b + .25) * SR)] = False
    pauses = lambda v: float(np.percentile([level(q) for q in np.array_split(v[rest], max(rest.sum() // 2400, 1))], 40)) if rest.sum() > 4800 else None
    report = {"settings": how, "noise_under_voice_db": [round(speech(x) - pauses(x), 1) if pauses(x) else None]}
    if np.abs(x).max() > .985:
        x = ffmpeg(x * .7, "adeclip") / .7
    x = sosfiltfilt(butter(2, 70, "high", fs=SR, output="sos"), x)
    x = quieten(x, how["noise"])
    report["noise_under_voice_db"].append(round(min(speech(x) - pauses(x), 99), 1) if pauses(x) else None)
    x, report["pitch"] = tune(x, lines, how["pitch"], how["shift"], how["lively"])
    if how["tone"] != "off":
        gain = balance(x, lines, how["tone"])
        x = equalise(x, gain)
        report["tone_db"] = {int(b): round(float(g), 1) for b, g in zip(BANDS, gain)}
    x *= 10 ** ((-23 - speech(x)) / 20)
    if how["level"]:
        x, move = ride(x, lines, how["level"])
        report["lines_db"] = [round(float(m), 1) for m in move]
        x = ffmpeg(x, f"deesser=i=0.25,acompressor=threshold=-20dB:ratio={1 + 2 * how['level']:.2f}:attack=8:release=160:knee=6")
    if compare:
        a, b = max(lines, key=lambda s: min(s[1] - s[0], 8))
        a, b = max(a - .1, 0), min(b + .15, a + 10)
        one, two = (v[int(a * SR):int(b * SR)] for v in (raw.astype(np.float64), x))
        both = np.concatenate([one * 10 ** ((-22 - level(one)) / 20), np.zeros(int(.7 * SR)), two * 10 ** ((-22 - level(two)) / 20)])
        sf.write(compare, np.clip(both, -.98, .98), SR, subtype="PCM_16")
    return x.astype(np.float32), report
