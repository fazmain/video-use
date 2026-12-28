"""The voice of a film: finds every word of a recording, keeps the best take of each line, cleans it and puts it where the film wants it.

Run through `studio.py voice PROJECT [RECORDING] [--script FILE]`, which has the right Python. In the project it writes
  voice/heard.json      every word that was said and when; made once for each recording
  voice/lines.json      the lines of the script: from, to = where they are in the recording, at = when they are said in the film, words
  voice/raw.wav         the recording; voice/sound.json says how it is made to sound better (polish.py), voice/before-after.wav lets you hear it
  voice/voice.wav       the polished voice as long as the film needs it, every line at its "at"
  edit/subtitles.srt    the same words as subtitles

Change an "at" in lines.json and run it again without a recording: voice and subtitles follow.
Give a second recording and the lines keep the times they have, so the picture stays in step; a line may run up to 8% faster or slower for that.
--fresh forgets the old times and takes the pauses as they were spoken. Speech is recognised on this machine; only the model is downloaded, once.
"""
import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000
BEND = .08          # how much faster or slower a line may be made to fit
PADS = .06, .14     # kept before and after a line
SKIP = re.compile(r"[^\w]+")


def bare(text):
    return SKIP.sub("", text.lower().replace("&", "and"))


def sound(path, rate=SR, chain=None):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), *(["-af", chain] if chain else []), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode or not r.stdout:
        sys.exit(f"cannot read {path}: {r.stderr.decode()[-300:]}")
    return np.frombuffer(r.stdout, np.float32)


# --- hearing ---------------------------------------------------------------------------------------------------------

def hear(recording, book, language, model):
    """[[word, from, to]] of a recording, from the local recogniser or from voice/heard.json when it is about the same recording"""
    sha = hashlib.sha256(Path(recording).read_bytes()).hexdigest()[:16]
    if book.is_file():
        old = json.loads(book.read_text())
        if old.get("recording") == sha:
            return old["words"]
    from faster_whisper import WhisperModel
    name = model or ("small.en" if language == "en" else "small")
    print(f"listening ({name}) ...", flush=True)
    segments, _ = WhisperModel(name, device="cpu", compute_type="int8").transcribe(
        sound(recording, 16000), language=language, word_timestamps=True, condition_on_previous_text=False)
    words = [[w.word.strip(), round(float(w.start), 3), round(float(w.end), 3)] for s in segments for w in s.words if bare(w.word)]
    words = [w for k, w in enumerate(words) if w[2] - w[1] > .03 or not k or bare(w[0]) != bare(words[k - 1][0])]      # the recogniser's own echo
    if not words:
        sys.exit("no words found in this recording")
    book.write_text(json.dumps({"recording": sha, "file": Path(recording).name, "model": name, "words": words}, indent=0))
    return words


def read_script(text):
    """[(line, starts a new part, [words before a break])]: one line for each sentence; an empty row in the script starts a new part.
    A | in the script is not spoken: a new subtitle starts there, and nothing is put together across it."""
    out, text = [], re.sub(r"[ \t]*\|[ \t]*", "\0 ", text)
    for part in re.split(r"\n\s*\n", text.replace("\r", "").strip()):
        first = True
        for row in part.split("\n"):
            # a full stop ends a sentence, but not in "2 a.m., and" or "Dr. Who"
            for s in re.sub(r"([.!?…][\"”’)\0]*)\s+(?=[\"“‘(]*[A-Z0-9])", r"\1\n", row.strip()).split("\n"):
                if bare(s):
                    words = [w for w in s.split() if bare(w)]
                    out.append((s.replace("\0", "").strip(), first, [k for k, w in enumerate(words, 1) if "\0" in w]))
                    first = False
    return out


def takes(line, words, least=.72):
    """Every place where the line was said: [(first word, after the last, how alike)]"""
    want, said = bare(line), [bare(w[0]) for w in words]
    compare, found = difflib.SequenceMatcher(None, "", want, autojunk=False), []
    for i in range(len(words)):
        best, text = None, ""
        for j in range(i, len(words)):
            text += said[j]
            if len(text) < len(want) * .7:
                continue
            if len(text) > len(want) * 1.35 + 4:
                break
            compare.set_seq1(text)
            if compare.quick_ratio() > (best[2] if best else least - .01):          # the quick one is never lower than the real one
                like = compare.ratio()
                if not best or like > best[2]:
                    best = i, j + 1, like
        if best and best[2] >= least:
            found.append(best)
    return found


def choose(lines, words):
    """One take for each line, in the script's order; of two equally good ones the later: people repeat what went wrong."""
    all_takes = [takes(text, words) for text, _ in lines]
    n = max(len(words), 1)
    ends = [(0, 0., [])]                        # (after the last word used, worth, takes so far), the best for each end
    for k, found in enumerate(all_takes):
        weight, new = len(bare(lines[k][0])), {}
        for at, worth, path in ends:
            for i, j, like in [(at, at, 0.)] + found:                   # the first of these: the line was not said
                if i < at or (like and j <= i):
                    continue
                w = worth + (weight * (min(like / .95, 1) ** 2 + .05 * i / n) if like else 0)
                if j not in new or w > new[j][1]:
                    new[j] = (j, w, path + [(i, j, like) if like else None])
        ends = list(new.values())
    return max(ends, key=lambda e: e[1])[2]


def whole(chosen, wanted, words):
    """A short first or last word that was misheard belongs to the line all the same, if nobody else has it and there is no pause between."""
    used = {k for c in chosen if c for k in range(c[0], c[1])}
    out = []
    for (line, _), c in zip(wanted, chosen):
        if c:
            i, j, like = c
            script = [bare(w) for w in line.split() if bare(w)]
            if i and i - 1 not in used and bare(words[i][0]) != script[0] and words[i][1] - words[i - 1][2] < .2:
                i -= 1
            if j < len(words) and j not in used and bare(words[j - 1][0]) != script[-1] and words[j][1] - words[j - 1][2] < .2:
                j += 1
            used |= {i, j - 1}
            c = i, j, like
        out.append(c)
    return out


# --- where a line begins and ends, by the sound itself ----------------------------------------------------------------

def levels(x, rate, step=.01):
    n = int(rate * step)
    k = len(x) // n
    return 10 * np.log10((x[:k * n].reshape(k, n).astype(np.float64) ** 2).mean(1) + 1e-12)


def between(db, before, after, step=.01):
    """The quietest moment between two words: where one line can be parted from the next"""
    a = (before[1] + before[2]) / 2
    b = max((after[1] + after[2]) / 2, a + 3 * step)
    part = np.convolve(db, np.ones(5) / 5, "same")[int(a / step):int(b / step) + 1]
    low = np.flatnonzero(part <= part.min() + 1.5)
    return (int(a / step) + float(low.mean())) * step


def edges(db, a, b, left, right, step=.01):
    """The recogniser is up to half a second wrong beside a pause. Walk from inside the line to where the sound stops, between `left` and `right`."""
    quiet, loud = np.percentile(db, 8), np.percentile(db, 95)
    talk = db > quiet + max(6., .3 * (loud - quiet))
    lo, hi = max(int(left / step), 0), min(int(right / step), len(db))
    mine = np.flatnonzero(talk[lo:hi]) + lo
    if not len(mine):
        return a, b
    runs = np.split(mine, np.flatnonzero(np.diff(mine) > .28 / step) + 1)          # stretches of talk; a short gap belongs to a word
    inside = [r for r in runs if r[-1] * step > a - .15 and r[0] * step < b + .15 and len(r) > 3]
    return (inside[0][0] * step, (inside[-1][-1] + 1) * step) if inside else (a, b)


def word_times(line, heard, a, b):
    """[[word of the script, from, to]] with the times of what was heard, letters matched to letters"""
    said = [bare(w[0]) for w in heard]
    owner = [k for k, s in enumerate(said) for _ in s]
    show = [w for w in line.split() if bare(w)]
    want = [bare(w) for w in show]
    at = [None] * sum(map(len, want))
    for m in difflib.SequenceMatcher(None, "".join(want), "".join(said), autojunk=False).get_matching_blocks():
        for q in range(m.size):
            at[m.a + q] = owner[m.b + q]
    out, p = [], 0
    for w, s in zip(show, want):
        mine = [k for k in at[p:p + len(s)] if k is not None]
        out.append([w, heard[mine[0]][1] if mine else None, heard[mine[-1]][2] if mine else None])
        p += len(s)
    for k, w in enumerate(out):                                                     # words that were heard as something else: between their neighbours
        if w[1] is None:
            before = next((o[2] for o in reversed(out[:k]) if o[2] is not None), a)
            after = next((o[1] for o in out[k + 1:] if o[1] is not None), b)
            w[1], w[2] = before, max(after, before)
    out[0][1], out[-1][2] = a, b
    last = a
    for w in out:
        w[1] = min(max(w[1], last), b)
        w[2] = last = min(max(w[2], w[1]), b)
    return [[w, round(p, 3), round(q, 3)] for w, p, q in out]


# --- the recording made good ------------------------------------------------------------------------------------------

def polished(root, book):
    """voice/clean.wav from voice/raw.wav, again whenever the settings, the lines or the recording have changed"""
    from polish import DEFAULT, polish
    here = root / "voice"
    want = here / "sound.json"
    if not want.is_file():
        want.write_text(json.dumps(DEFAULT, indent=1) + "\n")
    lines = [(s["from"], s["to"]) for s in book["lines"]]
    mark = hashlib.sha256(want.read_bytes() + (here / "raw.wav").read_bytes() + Path(__file__).with_name("polish.py").read_bytes() + repr(lines).encode()).hexdigest()[:16]
    done = here / "sound-report.json"
    if done.is_file() and (here / "clean.wav").is_file() and json.loads(done.read_text()).get("of") == mark:
        return
    raw, _ = sf.read(here / "raw.wav", dtype="float32")
    x, told = polish(raw, lines, json.loads(want.read_text()), here / "before-after.wav")
    sf.write(here / "clean.wav", x, SR, subtype="FLOAT")
    done.write_text(json.dumps({"of": mark} | told, indent=1))
    was, now = told["noise_under_voice_db"]
    print(f"polished: noise {was} -> {now} dB under the voice; pitch moved by {told['pitch'].get('moved_mean', 0)} semitones on average, "
          f"{told['pitch'].get('moved_most', 0)} at most"
          f"{' (line ' + str(book['lines'][told['pitch']['most_in']]['n']) + ')' if told['pitch'].get('moved_most') else ''}; hear voice/before-after.wav")


def loudness(path):
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    i, p = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r), re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r)
    return float(i[-1]) if i else float("-inf"), float(p[-1]) if p else float("-inf")


def bent(x, k):
    """k times as long at the same pitch"""
    if abs(k - 1) < .004:
        return x
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"atempo={1 / k:.5f}", "-f", "f32le", "-"],
                       input=x.astype(np.float32).tobytes(), capture_output=True)
    return np.frombuffer(r.stdout, np.float32) if r.returncode == 0 and r.stdout else x


# --- times in the film ------------------------------------------------------------------------------------------------

def flow(lines, start):
    """First times: the pauses as they were spoken, without the holes where a take was left out, and a breath at least between parts."""
    t = start
    for k, s in enumerate(lines):
        if k:
            gap = s["from"] - lines[k - 1]["to"] if s.pop("run") else (1.1 if s["part"] else .45)
            t += min(max(gap, .9), 2.6) if s["part"] else min(max(gap, .12), 1.5)
        else:
            s.pop("run", 0)
        s["at"] = round(t, 3)
        t += s["to"] - s["from"]


def keep(lines, old):
    """The times of the recording before this one, line for line; a few other words in a line do not matter. Returns what does not fit."""
    was = {o["n"]: o for o in old}
    for s in lines:
        o = was.get(s["n"])
        if not o or difflib.SequenceMatcher(None, bare(o["text"]), bare(s["text"]), autojunk=False).ratio() < .5:
            sys.exit(f"line {s['n']} was not in the last recording ({s['text'][:50]}), so the old times mean nothing: add --fresh, and cut the picture to the new times")
    bad = []
    for s, after in zip(lines, lines[1:] + [None]):
        o = was[s["n"]]
        s["at"], now = o["at"], s["to"] - s["from"]
        k = min(max((o["to"] - o["from"]) * o.get("bend", 1) / now, 1 - BEND), 1 + BEND)
        s["bend"] = round(k, 4)
        s.pop("run", 0)
        room = was[after["n"]]["at"] - o["at"] if after else 1e9
        if now * k > room - .08:
            bad.append(f"line {s['n']} is {now * k - room + .08:.1f} s too long for its place: {s['text'][:50]}")
    return bad


# --- subtitles --------------------------------------------------------------------------------------------------------

def rows(words, width):
    """one or two rows, broken where the difference is smallest, rather after a comma"""
    text = " ".join(words)
    if len(text) <= width:
        return text
    cuts = [(abs(len(" ".join(words[:k])) - len(" ".join(words[k:]))) - (12 if words[k - 1][-1] in ",;:.!?" else 0), k) for k in range(1, len(words))]
    k = min(c for c in cuts if max(len(" ".join(words[:c[1]])), len(" ".join(words[c[1]:]))) <= max(width, len(text) // 2 + 14))[1]
    return " ".join(words[:k]) + "\n" + " ".join(words[k:])


def pieces(words, width):
    parts = []
    while len(" ".join(w[0] for w in words)) > 2 * width:
        total = len(" ".join(w[0] for w in words))
        best = min(range(1, len(words)), key=lambda k: abs(len(" ".join(w[0] for w in words[:k])) - total / 2)
                   - (18 if words[k - 1][0][-1] in ",;:.!?—" else 0) - 60 * min(words[k][1] - words[k - 1][2], .4))
        parts, words = parts + [words[:best]], words[best:]
    return [[p[0][1], p[-1][2], rows([w[0] for w in p], width)] for p in parts + [words] if p]


def subtitles(lines, width=34):
    """[(from, to, text)]: a line is one subtitle; a long one is split at a comma or a pause, never in the middle of a run of words"""
    out, fixed = [], set()                                                                         # fixed: subtitles that end where the script says so
    for s in lines:
        for a, b in zip([0] + s.get("breaks", []), s.get("breaks", []) + [None]):
            out += pieces(s["film"][a:b], width)
            if b:
                fixed.add(len(out) - 1)
    for k, s in enumerate(out):
        room = out[k + 1][0] if k + 1 < len(out) else 1e9
        s[1] = min(max(s[1] + .25, s[0] + max(1., len(s[2]) / 17)), room - .06)                    # stay long enough to be read
    joined = []
    for k, s in enumerate(out):                                                                                  # two quick short lines share one subtitle
        if joined and k - 1 not in fixed and (joined[-1][1] - joined[-1][0] < .95 or s[1] - s[0] < .95) and "\n" not in joined[-1][2] + s[2] and s[0] - joined[-1][1] < .35:
            joined[-1] = [joined[-1][0], s[1], joined[-1][2] + "\n" + s[2]]
        else:
            joined.append(s)
    return joined


def srt(subs):
    def clock(t):
        ms = round(max(t, 0) * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{k}\n{clock(a)} --> {clock(b)}\n{t}\n" for k, (a, b, t) in enumerate(subs, 1))


# --- all of it --------------------------------------------------------------------------------------------------------

def build(root, book):
    """voice.wav, the words' times in the film and the subtitles, from lines.json"""
    lines = sorted(book["lines"], key=lambda s: s["at"])
    if lines != book["lines"]:
        sys.exit("lines.json: the lines must be said in the script's order")
    polished(root, book)
    good = root / "voice" / "clean.wav"
    raw, _ = sf.read(good, dtype="float32")
    end = max(s["at"] + (s["to"] - s["from"]) * s.get("bend", 1) for s in lines)
    x = np.zeros(int((end + 1.5) * SR), np.float32)
    for k, s in enumerate(lines):
        b = s.get("bend", 1)
        before, after = s["pads"]
        a0 = max(s["from"] - before, 0)
        cut = raw[int(a0 * SR):int((s["to"] + after) * SR)].copy()
        up, down = int(min(.02, before + .004) * SR), int(min(.09, after + .008) * SR)
        cut[:up] *= np.linspace(0, 1, up)
        cut[-down:] *= np.linspace(1, 0, down)
        cut = bent(cut, b)
        p = int((s["at"] - (s["from"] - a0) * b) * SR)
        cut, p = (cut[-p:], 0) if p < 0 else (cut, p)
        x[p:p + len(cut)] += cut[:len(x) - p]
        s["film"] = [[w, round(s["at"] + (t0 - s["from"]) * b, 3), round(s["at"] + (t1 - s["from"]) * b, 3)] for w, t0, t1 in s["words"]]
        if k and s["at"] < lines[k - 1]["film"][-1][2] - .02:
            print(f"LOOK: line {s['n']} starts before line {lines[k - 1]['n']} has ended")
    sf.write(root / "voice" / "voice.wav", x, SR, subtype="PCM_24")
    level, peak = loudness(root / "voice" / "voice.wav")
    gain = min(-18 - level, 24)
    x = x * 10 ** (gain / 20)
    x = np.tanh(x * 1.0 / .8) * .8 if np.abs(x).max() > .8 else x                                 # a soft ceiling for the odd loud syllable
    sf.write(root / "voice" / "voice.wav", x, SR, subtype="PCM_24")
    (root / "edit").mkdir(exist_ok=True)
    (root / "edit" / "subtitles.srt").write_text(srt(subtitles(lines)), encoding="utf-8")
    (root / "voice" / "lines.json").write_text(json.dumps(book, indent=1, ensure_ascii=False))
    pauses = [(q["at"] - p["film"][-1][2], p["film"][-1][2], q["at"]) for p, q in zip(lines, lines[1:])]
    print(f"voice/voice.wav: {len(lines)} lines, the last word ends at {end:.2f} s; edit/subtitles.srt written")
    print("pauses to cut or breathe in: " + ", ".join(f"{a:.1f}-{b:.1f}" for g, a, b in pauses if g >= .4))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("recording", nargs="?"); ap.add_argument("--script"); ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--start", type=float, default=.8, help="when the first line is said"); ap.add_argument("--language", default="en"); ap.add_argument("--model")
    a = ap.parse_args()
    root = Path(a.project)
    here = root / "voice"
    here.mkdir(exist_ok=True)
    book_file, script = here / "lines.json", here / "script.txt"
    old = json.loads(book_file.read_text()) if book_file.is_file() else None
    if not a.recording:
        if not old:
            sys.exit("give the recording of the voice")
        return build(root, old)
    if not Path(a.recording).is_file():
        sys.exit(f"no such file: {a.recording}")
    words = hear(a.recording, here / "heard.json", a.language, a.model)
    text = Path(a.script).read_text(encoding="utf-8-sig") if a.script else script.read_text() if script.is_file() else None
    if text is None:
        text = " ".join(w[0] for w in words)
        print("no script given: the words as they were heard are the script. Read voice/script.txt, correct it and run this again")
    script.write_text(text)
    script_lines = read_script(text)
    wanted = [s[:2] for s in script_lines]
    chosen = whole(choose(wanted, words), wanted, words)
    x = sound(a.recording, 16000)
    db = levels(x, 16000)
    lines, missing, used = [], [], set()
    for n, ((line, part), c) in enumerate(zip(wanted, chosen), 1):
        if not c:
            missing.append(line)
            continue
        i, j, like = c
        left, right = between(db, words[i - 1], words[i]) if i else 0, between(db, words[j - 1], words[j]) if j < len(words) else len(x) / 16000
        t0, t1 = edges(db, words[i][1], words[j - 1][2], left, right)
        run = bool(lines) and i == lines[-1]["last"] and n == lines[-1]["n"] + 1       # said in one go with the line before
        lines.append({"n": n, "text": line, "part": part, "breaks": script_lines[n - 1][2], "from": round(t0, 3), "to": round(t1, 3), "run": run, "last": j,
                      "pads": [round(min(PADS[0], t0 - left), 3), round(min(PADS[1], right - t1), 3)],
                      "words": word_times(line, words[i:j], t0, t1)})
        used |= set(range(i, j))
        if like < .93:
            print(f"LOOK: line {n} was heard differently. Script: {line} | Heard: {' '.join(w[0] for w in words[i:j])}")
    for s in lines:
        s.pop("last")
    out, k = [], 0
    while k < len(words):                                                              # stumbles, first takes, asides
        if k not in used:
            j = k
            while j < len(words) and j not in used:
                j += 1
            out.append(f"{words[k][1]:.1f} s: {' '.join(w[0] for w in words[k:j])}")
            k = j
        k += 1
    if not lines:
        sys.exit("nothing in this recording is like the script")
    if missing:
        print("NOT SAID, or not recognisable: " + " | ".join(missing))
    if out:
        print("left out: " + "; ".join(out))
    if old and not a.fresh:
        for b in keep(lines, old["lines"]):
            print("LOOK: " + b)
    else:
        flow(lines, a.start)
    sf.write(here / "raw.wav", sound(a.recording), SR, subtype="FLOAT")
    peak = float(np.abs(x).max())
    if peak > .985:
        print("LOOK: the recording is too loud in places and may be distorted: that cannot be repaired")
    build(root, {"recording": Path(a.recording).name, "missing": missing, "lines": lines})


if __name__ == "__main__":
    main()
