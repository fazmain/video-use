"""What the client wants changed, taken word by word, and the proof that this changed and nothing else. Standard library + ffmpeg only.

`studio.py gate PROJECT rough|final changes --note "their words"` opens a round and keeps the film as they saw it. Then
client/round-N/round.json: {"gate", "by", "at", "said": the client's words as they came, "notes": [
  {"said": "the middle drags", "means": "s08 to s10 hold after their thought is over", "kind": "length", "shots": ["s08", "s09"],
   "to": "editor", "done": "s08 is 1.1 s shorter, s09 joins the match"}]}
kind: picture (joins and colour too), words, sound, length, keep (praise, or something that must stay: nothing to do) or
      whole (the film is not what they had in mind: that is not an edit, it goes back to the directions).
Every part of `said` belongs to a note, quoted as they said it; `done` is the answer they will read.
"""
import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

KINDS = "picture", "words", "sound", "length", "keep", "whole"
FILMS = {"rough": ("edit/rough.mp4", "edit/rough.json"), "final": ("out/film.mp4", "edit/timeline.json")}      # gate -> film, cut list
FILLER = set("a an and are as at be but by do for had has have he her his i in is it its just me my no not of oh ok on or our please she so that the their them then there "
             "they this to too very was we were with you your also well thanks thank hi hello yes".split())
SEEN = 4                                                                    # grey levels: from here on a shot looks different


def plain(text):
    return re.sub(r"[^\w]+", " ", text.lower().replace("'", "").replace("’", "")).strip()


def put(path, book):
    path.write_text(json.dumps(book, indent=1, ensure_ascii=False))


def every(root):
    return sorted((root / "client").glob("round-*/round.json"), key=lambda p: int(p.parent.name.split("-")[1]))


def current(root):
    """the round that is still open"""
    return next((p for p in reversed(every(root)) if not json.loads(p.read_text()).get("closed")), None)


def stamp(root, book):
    """the film as it is now, and what the notes point at: a comparison holds for as long as neither changes"""
    h = hashlib.sha256()
    for f in FILMS[book["gate"]]:
        h.update((root / f).read_bytes() if (root / f).is_file() else b"-")
    return {"film": h.hexdigest()[:16], "notes": hashlib.sha256(json.dumps([[n.get("said"), n.get("shots")] for n in book["notes"]]).encode()).hexdigest()[:16]}


def begin(root, gate, words, by):
    """A new round, or more words for the open one as long as the client has not been shown an answer to it."""
    last = current(root)
    if last:
        book = json.loads(last.read_text())
        if book["gate"] == gate and (book.get("compared") or {}).get("film") != stamp(root, book)["film"]:
            book["said"] = book["said"] + "\n" + words.strip()
            put(last, book)
            return last
        close(root, (book["gate"],))
    n = int(every(root)[-1].parent.name.split("-")[1]) + 1 if every(root) else 1
    here, (film, cut) = root / "client" / f"round-{n}", (root / f for f in FILMS[gate])
    here.mkdir(parents=True)
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(film), "-vf", "scale=-2:540", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", str(here / "before.mp4")], capture_output=True, text=True)
    if r.returncode or not cut.is_file():
        shutil.rmtree(here)
        raise SystemExit(f"cannot keep the film as it was: {r.stderr[-300:] or 'no ' + cut.name}")
    shutil.copy2(cut, here / "before.json")
    if (root / "edit/subtitles.srt").is_file():
        shutil.copy2(root / "edit/subtitles.srt", here / "before.srt")
    put(here / "round.json", {"gate": gate, "by": by, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "said": words.strip(), "notes": []})
    return here / "round.json"


def unanswered(book):
    """what the client said that no note takes up, and notes that are not in their words"""
    whole, foreign = f" {plain(book['said'])} ", []
    text = whole
    for n in sorted(book["notes"], key=lambda n: -len(n.get("said", ""))):
        part = f" {plain(n.get('said', ''))} "
        if not part.strip() or part not in whole:
            foreign.append(n.get("said", ""))
        else:
            text = text.replace(part, " | ", 1)
    return [p.strip() for p in text.split("|") if len([w for w in p.split() if w not in FILLER]) > 1], foreign


def check(root, gate, errors, notes):
    """The open round must be answered before the film goes back to the client."""
    last = current(root)
    if not last or json.loads(last.read_text())["gate"] != gate:
        return
    book, name, bad = json.loads(last.read_text()), last.parent.name, []
    left, foreign = unanswered(book)
    bad += [f"{name}: the client also said “{p[:90]}”: no note takes it up" for p in left]
    bad += [f"{name}: a note quotes “{p[:60]}”, which the client did not say" for p in foreign]
    cuts = [p for p in (last.parent / "before.json", root / FILMS[gate][1]) if p.is_file()]
    here = {s.get("id") for p in cuts for s in json.loads(p.read_text())["shots"]}
    for n in book["notes"]:
        said = n.get("said", "")[:60]
        if n.get("kind") not in KINDS:
            bad.append(f"{name}: “{said}” needs a kind: {', '.join(KINDS)}")
        elif n["kind"] == "whole":
            bad.append(f"{name}: “{said}” is about the whole film: go back to the directions, not to the edit")
        elif set(n.get("shots", [])) - here:
            bad.append(f"{name}: “{said}” points at {', '.join(sorted(set(n['shots']) - here))}: there is no such shot, before or now")
        elif n["kind"] != "keep" and not n.get("done"):
            bad.append(f"{name}: “{said}” is not answered yet")
    if not bad and book.get("compared") != stamp(root, book):
        bad.append(f"{name}: old and new film are not compared yet: studio.py changes {root}")
    errors += bad
    if bad:
        return
    seen = json.loads((last.parent / "compare.json").read_text())
    changed = {k for k, v in seen["looks"].items() if v > SEEN} | set(seen["joins"]) | set(seen["came"])
    length = {k for k, v in seen["moved"].items() if "long" in v} | set(seen["gone"]) | set(seen["came"])
    asked = {s for n in book["notes"] if n["kind"] != "keep" for s in n.get("shots", [])}
    stay = {s for n in book["notes"] if n["kind"] == "keep" for s in n.get("shots", [])} - asked
    for n in book["notes"]:
        mine = set(n.get("shots", []))
        same = {"picture": mine and not mine & (changed | length), "length": mine and not mine & length, "sound": not seen["sound"], "words": not seen["words"]}.get(n["kind"])
        if same:
            notes.append(f"LOOK: {', '.join(sorted(mine)) + ': ' if mine else ''}the {n['kind']} is as before, although the client said “{n['said'][:60]}”")
    if (changed | length) & stay:
        notes.append(f"LOOK: {', '.join(sorted((changed | length) & stay))} changed, and the client wanted them to stay")
    if (changed | length) - asked - stay:
        notes.append(f"LOOK: {', '.join(sorted((changed | length) - asked - stay))} changed without being asked for: tell the client why, or put them back")
    if seen["sound"] and not any(n["kind"] in ("sound", "length", "words") for n in book["notes"]):
        notes.append("LOOK: the sound changed, and nobody asked for that")
    notes.append(f"{name}: {len(changed | length)} of {len(seen['looks']) + len(seen['came'])} shots changed"
                 + (f"; client/{name}/compare.mp4 shows them beside the old ones" if (last.parent / "compare.mp4").is_file() else ""))


def close(root, gates):
    last = current(root)
    if last:
        book = json.loads(last.read_text())
        if book["gate"] in gates:
            put(last, book | {"closed": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
