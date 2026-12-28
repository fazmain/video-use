"""Moving sketches of several different films, made before any of them is written. Run through `studio.py sketch PROJECT [ID ...]`.

directions/directions.json: {"directions": [{"id": "A", "title": "", "logline": "", "feel": "", "different": "", "risk": "",
  "look": {"contrast": 1.1}, "song": "music/options/slow.mp3", "music_from": 33.0, "voice_from": 8.3, "shots": [ ... ]}]}
`shots` are like those in shots.json, 10 to 15 seconds from t0 = 0, joins included. Beside `sources` a shot may have
  "image"    a picture file in the project (a drawn key frame); the camera moves slowly over it
  "text"     words in the picture: "..." or {"text": "...", "x": .3, "y": .5, "size": 84, "typed": true, "font": "serif:italic", "at": 0.5}
  "graphic"  what will be drawn here one day; a sketch writes it small on the empty frame
music_from, voice_from: the seconds of the song as the client gave it and of voice/voice.wav that are heard; leave voice_from out for none.
song: only if this direction wants another one than the client's.
sound: a finished mix of your own (spliced lines, silences, effects), used exactly as it is instead of all that; peaks under -1 dBFS.
Plain shots show their first source only: a film that lives in its joins, in type or in one long move needs a scene of its own.
A sketch lives in directions/ID/ with a copy of the kit (delete a file there to get the kit's own back), and may have scene files of its own (film.json there, as in edit/src).

Writes directions/ID.mp4, directions/directions.mp4 (all of them, each after a title card) and directions/compare.jpg.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from studio import sketch_id

HERE = Path(__file__).resolve().parent
W, H = 960, 540


def ff(*args):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg: {r.stderr[-600:]}")


def font(size):
    sys.path.insert(0, str(HERE / "kit"))
    from words import FONTS
    name = next((f for f in FONTS if Path(f).is_file()), None)
    return ImageFont.truetype(name, size) if name else ImageFont.load_default(size)


def wrapped(d, text, f, width):
    rows = [""]
    for w in text.split():
        if rows[-1] and d.textlength(rows[-1] + " " + w, font=f) > width:
            rows.append("")
        rows[-1] = (rows[-1] + " " + w).strip()
    return "\n".join(rows)


def card(d, out):
    im = Image.new("RGB", (W, H), (14, 15, 17))
    p = ImageDraw.Draw(im)
    p.text((80, 150), d["id"], (255, 172, 92), font=font(64))
    p.text((80, 240), wrapped(p, d["title"], font(44), W - 160), (240, 238, 230), font=font(44))
    p.multiline_text((80, 312), wrapped(p, d["logline"], font(24), W - 160), (170, 172, 176), font=font(24), spacing=8)
    im.save(out)


def sound(root, d, length, out):
    if d.get("sound"):
        return ff("-i", root / d["sound"], "-af", f"aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{length}", "-ar", 48000, out)
    song = root / d["song"] if d.get("song") else next((p for p in [*sorted((root / "music").glob("source.*")), root / "music/song.wav"] if p.is_file()), None)
    voice = root / "voice/voice.wav"
    talks = voice.is_file() and d.get("voice_from") is not None
    args, parts = [], []
    if song:
        args += ["-ss", d.get("music_from", 0), "-t", length, "-i", song]
        parts.append(f"[0:a]aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-20:TP=-2,apad,atrim=0:{length}[m]")
    if talks:
        args += ["-ss", d["voice_from"], "-t", length, "-i", voice]
        k = 1 if song else 0
        parts.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{length},asplit=2[v][key]" if song else
                     f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{length}[v]")
        if song:
            parts += ["[m][key]sidechaincompress=threshold=0.02:ratio=5:attack=60:release=700[low]", "[low][v]amix=2:normalize=0[x]"]
    last = "[x]" if song and talks else "[v]" if talks else "[m]"
    if not args:
        return ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", length, out)
    ff(*args, "-filter_complex", ";".join(parts) + f";{last}aresample=48000,alimiter=limit=0.8:level=false,afade=t=out:st={max(length - .7, 0)}:d=0.7[o]", "-map", "[o]", "-ar", 48000, out)


def sketch(root, d):
    here = root / "directions" / d["id"]
    here.mkdir(parents=True, exist_ok=True)
    for f in (p for p in (HERE / "kit").iterdir() if p.is_file()):
        if not (here / f.name).exists():
            shutil.copy2(f, here / f.name)
    length = float(d["shots"][-1]["t1"])
    (here / "cuts.json").write_text(json.dumps({"shots": d["shots"]}, indent=1))
    sound(root, d, length, here / "sound.wav")
    film = json.loads((here / "film.json").read_text()) if (here / "film.json").is_file() else {"scenes": [["cuts", 0]]}
    film |= {"fps": 30, "size": [1920, 1080], "length": length, "sound": f"directions/{d['id']}/sound.wav", "sketch": True, "crf": 18}
    (here / "film.json").write_text(json.dumps(film, indent=1) + "\n")
    (here / "grade.json").write_text(json.dumps({"looks": {"main": d.get("look", {})}}))
    work = Path(os.environ.get("STUDIO_HOME") or Path.home() / ".cache/studio") / "work" / f"sketch-{hashlib.sha1(str(here).encode()).hexdigest()[:10]}"
    env = dict(os.environ, FILM_H=str(H), FILM_CACHE=str(work), PYTHONDONTWRITEBYTECODE="1")
    for step in ([], ["--finish", str(root / "directions" / f"{d['id']}.mp4")]):
        r = subprocess.run([sys.executable, "render.py", *step], cwd=here, env=env, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"sketch {d['id']} does not render:\n{(r.stdout + r.stderr)[-1500:]}")


def together(root, ds):
    """one film to watch and one picture to look at"""
    out = root / "directions"
    args, chain, n = [], "", 0
    rows = []
    for d in ds:
        png, film = out / d["id"] / "card.png", out / f"{d['id']}.mp4"
        card(d, png)
        length = float(d["shots"][-1]["t1"])
        args += ["-loop", 1, "-framerate", 30, "-t", 3, "-i", png, "-f", "lavfi", "-t", 3, "-i", "anullsrc=r=48000:cl=stereo", "-i", film]
        chain += f"[{n}:v]fps=30,format=yuv420p,setsar=1,fade=t=in:d=0.4,fade=t=out:st=2.6:d=0.4[c{n}];[{n + 2}:v]fps=30,format=yuv420p,setsar=1,fade=t=out:st={length - .5}:d=0.5[f{n}];"
        n += 3
        cap, total = cv2.VideoCapture(str(film)), int(length * 30)
        row = [cv2.cvtColor(cv2.resize(cv2.imread(str(png)), (400, 225), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)]
        for k in range(6):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int((k + .5) * total / 6))
            ok, f = cap.read()
            row.append(cv2.cvtColor(cv2.resize(f, (400, 225), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB) if ok else np.zeros((225, 400, 3), np.uint8))
        rows.append(np.hstack(row))
    chain += "".join(f"[c{k}][{k + 1}:a][f{k}][{k + 2}:a]" for k in range(0, n, 3)) + f"concat=n={2 * len(ds)}:v=1:a=1[v][a]"
    ff(*args, "-filter_complex", chain, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", 19, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
       "-movflags", "+faststart", out / "directions.mp4")
    Image.fromarray(np.vstack(rows)).save(out / "compare.jpg", quality=90)


def main(root, *ids):
    root = Path(root).resolve()
    ds = json.loads((root / "directions/directions.json").read_text())["directions"]
    book = root / "directions" / "made.json"
    made = json.loads(book.read_text()) if book.is_file() else {}
    new = not (root / "directions" / "directions.mp4").is_file()
    for d in ds:
        if d["id"] in ids or (not ids and (made.get(d["id"]) != sketch_id(root, d) or not (root / "directions" / f"{d['id']}.mp4").is_file())):
            sketch(root, d)
            made[d["id"]], new = sketch_id(root, d), True
            book.write_text(json.dumps(made))
            print(f"directions/{d['id']}.mp4: {d['title']}", flush=True)
    if new and all((root / "directions" / f"{d['id']}.mp4").is_file() for d in ds):
        together(root, ds)
        print("directions/directions.mp4 and compare.jpg: all of them, one after the other")


if __name__ == "__main__":
    main(*sys.argv[1:])
