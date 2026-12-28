"""Renders the film described by film.json, in short segments that are kept and can be redone alone.

  render.py                    every segment that is missing or out of date, then the whole film  -> CACHE/film<height>.mp4
  render.py 88 97              only the segments between 88 and 97 seconds, always again
  render.py --join             only put the segments and the sound together
  render.py --finish OUT.mp4   the same as --join, but the delivery file: clean metadata, ready for the web
  render.py --look OUT.jpg A B [STEP]    the frames from A to B seconds on one sheet, straight from the scenes, nothing rendered
FILM_H=1080 before any of these makes it full size. FILM_WORKERS limits how many segments run side by side.

film.json: {"fps": 30, "size": [1920, 1080], "length": 148.0, "sound": "edit/sound.wav", "scenes": [["s01_open", 0.0], ["s02_fall", 13.2]]}
A scene is a file beside this one with  class Scene:  __init__(self, times)  and  frame(self, i) -> picture.
`times` are the film times this segment needs, so load only those stretches. A segment is out of date when its scene, or a file
beside it that the scene imports or names, or the colour (grade.json) of a clip it loads, or a subtitle in it (words.py), has changed.
"""
import ast
import functools
import hashlib
import importlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
import traceback

from core import CACHE, FILM, FPS, H, HERE, LENGTH, ROOT, USED, W, WORDS, Pipe, colour_id, finished, fr, recipe, sheet

STEP = 4  # seconds in a segment, about
DIR = CACHE / f"seg{H}"
MEMORY = DIR / "memory.json"  # what one segment of each scene really took, in GB
FIRST_GUESS = 1.5 if H <= 720 else 3.0


def segments():
    names = [n for n, _ in FILM["scenes"]]
    at = [fr(t) for _, t in FILM["scenes"]] + [round(LENGTH * FPS)]
    if at[0] != 0 or any(b <= a for a, b in zip(at, at[1:])):
        sys.exit("film.json: scenes must start at 0 and follow each other in time")
    out = []
    for m, a, b in zip(names, at, at[1:]):
        n, step = max(1, round((b - a) / FPS / STEP)), round(STEP * FPS)          # always from the scene's start, so that a longer film keeps its first part
        edge = [a + step * k for k in range(n)] + [b]
        out += [(m, x, y) for x, y in zip(edge, edge[1:])]
    return out


def uses(module, seen=None):
    """this scene's file, every file beside it that it imports, directly or through another, and every data file there that they name"""
    seen = set() if seen is None else seen
    path = HERE / f"{module}.py"
    if path.name in seen or not path.exists():
        return seen
    seen.add(path.name)
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and 0 < len(node.value) < 100 and "\n" not in node.value:
            if node.value not in ("film.json", "grade.json") and (HERE / node.value).is_file():
                seen.add(node.value)
        for name in [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []:
            uses(name.split(".")[0], seen)
    return seen


@functools.lru_cache(None)
def tag(module):
    h = hashlib.md5(json.dumps([FPS, FILM["size"]]).encode())
    for name in sorted(uses(module) - {"render.py", "words.py"} - ({"cuts.json"} if module == "cuts" else set())):
        h.update((HERE / name).read_bytes())
    return h.hexdigest()[:12]


def mark(j):
    """what a segment was made from. In cuts.py a changed shot redoes only the segments that show it."""
    m, x, y = j
    near, shots = [], json.loads((HERE / "cuts.json").read_text())["shots"] if m == "cuts" else []
    for s, after in zip(shots, shots[1:] + [{}]):
        under = [float(j.get("length", .6)) / 2 + .1 if isinstance(j, dict) else 0 for j in (s.get("transition_in"), after.get("transition_in"))]
        near += [s] if s["t1"] + under[1] > x / FPS and s["t0"] - under[0] < y / FPS else []
    return tag(m) + (hashlib.md5(json.dumps(near).encode()).hexdigest()[:8] if near else "") + WORDS.mark(x, y)


def file(j):
    return DIR / f"{j[1]:05d}_{j[2]:05d}_{j[0]}.mp4"


def fresh(j):
    t = file(j).with_suffix(".tag")
    if not file(j).exists() or not t.exists():
        return False
    made, *used = t.read_text().split("\n")
    used = json.loads(used[0]) if used else {}
    return made == mark(j) and all(colour_id(recipe(c, float(a), float(b))) == k for (c, a, b), k in ((u.split("\t"), k) for u, k in used.items()))


def one(m, x, y):
    t, p, made = time.time(), file((m, x, y)), mark((m, x, y))
    part = p.with_suffix(".part")
    scene = importlib.import_module(m).Scene([i / FPS for i in range(x, y)])
    pipe = Pipe(part, crf=FILM.get("crf", 14))
    for i in range(x, y):
        pipe.put(finished(scene, i))
    pipe.close()
    os.replace(part, p)
    p.with_suffix(".tag").write_text(made + "\n" + json.dumps(USED))
    gb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e9 if sys.platform == "darwin" else 1e6)
    d = time.time() - t
    print(f"{x / FPS:7.2f}-{y / FPS:7.2f} {m:14s} {d:6.1f} s, {d / (y - x):.2f} a frame, {gb:.2f} GB", flush=True)


def free_gb():
    try:
        with open("/proc/meminfo") as f:
            return next(int(x.split()[1]) for x in f if "MemAvailable" in x) / 1e6
    except OSError:  # not Linux: stay careful
        return 6.0


def render(jobs):
    """One process a segment, started when there is a core and the memory for it. One killed for memory is tried again, alone if need be."""
    known = json.loads(MEMORY.read_text()) if MEMORY.exists() else {}
    slots = int(os.environ.get("FILM_WORKERS", os.cpu_count() or 2))
    todo, running, tries, bad, t = list(jobs), {}, {}, 0, time.time()
    start_free = free_gb() * .85
    print(f"{len(todo)} segments at {W}x{H}, up to {slots} side by side, {start_free:.1f} GB to use", flush=True)
    try:
        while todo or running:
            def need(j):
                return known.get(j[0], FIRST_GUESS) * 1.1
            for j in sorted(todo, key=need, reverse=True):
                if len(running) < slots and (not running or sum(need(r) for r in running.values()) + need(j) <= start_free):
                    p = subprocess.Popen([sys.executable, str(HERE / "render.py"), "--one", j[0], str(j[1]), str(j[2])],
                                         stdout=open(file(j).with_suffix(".log"), "w"), stderr=subprocess.STDOUT)
                    running[p] = j
                    todo.remove(j)
            time.sleep(.2)
            for p in [p for p in running if p.poll() is not None]:
                j = running.pop(p)
                said = file(j).with_suffix(".log").read_text().strip()
                print(said or f"{j} stopped with code {p.returncode}", flush=True)
                if p.returncode == 0:
                    known[j[0]] = max(known.get(j[0], 0), float(said.split()[-2]))
                    MEMORY.write_text(json.dumps(known))
                    continue
                tries[j] = tries.get(j, 0) + 1
                if p.returncode < 0 and tries[j] < 3:
                    known[j[0]] = need(j) * 1.5
                    todo.append(j)
                else:
                    bad += 1
    finally:
        for p in running:  # stopped early: leave nothing behind
            p.terminate()
    print(f"done in {time.time() - t:.0f} s, {bad} failed", flush=True)
    return bad


def join(out, clean=False):
    seg = segments()
    missing = [j for j in seg if not file(j).exists()]
    if missing:
        sys.exit(f"{len(missing)} segments are not rendered, the first at {missing[0][1] / FPS:.2f} s")
    old = [j for j in seg if not fresh(j)]
    if old:
        said = f"{len(old)} segments are out of date, the first at {old[0][1] / FPS:.2f} s"
        if clean:
            sys.exit(said + ": render them before the finish")
        print(said, flush=True)
    lst = DIR / "list.txt"
    lst.write_text("".join("file '{}'\n".format(str(file(j)).replace("'", "'\\''")) for j in seg))
    snd = ROOT / FILM["sound"]
    extra = ["-bsf:v", "filter_units=remove_types=6", "-map_metadata", "-1", "-map_chapters", "-1", "-fflags", "+bitexact",
             "-flags:v", "+bitexact", "-flags:a", "+bitexact"] if clean else []
    subprocess.run(["ffmpeg", "-y", "-nostdin", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(snd), "-map", "0:v",
                    "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-t", f"{LENGTH:.4f}"] + extra +
                   ["-movflags", "+faststart", str(out)], check=True)
    print(out)


def look(out, a, b, step=1):
    want = [i for i in range(round(a * FPS), round(b * FPS) + 1, step) if i < round(LENGTH * FPS)]
    if len(want) > 240:
        sys.exit(f"{len(want)} frames is too many for one sheet; give a bigger step")
    ims = []
    for m in dict.fromkeys(n for n, x, y in segments() for i in want if x <= i < y):
        mine = [i for i in want if any(n == m and x <= i < y for n, x, y in segments())]
        scene = importlib.import_module(m).Scene([i / FPS for i in mine])
        ims += [finished(scene, i) for i in mine]
    sheet(ims, 6, out, [f"{i / FPS:.2f}" for i in want], 420)
    print(out)


def main(a):
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that being stopped also stops the segments
    if a[:1] == ["--one"]:
        try:
            one(a[1], int(a[2]), int(a[3]))
        except Exception:
            print(f"{a[1:]}\n{traceback.format_exc()}", flush=True)
            sys.exit(1)
        return
    if a[:1] == ["--look"]:
        return look(a[1], float(a[2]), float(a[3]), int(a[4]) if len(a) > 4 else 1)
    DIR.mkdir(parents=True, exist_ok=True)
    if a[:1] == ["--finish"]:
        return join(a[1], clean=True)
    if a[:1] != ["--join"]:
        seg = segments()
        jobs = [j for j in seg if j[1] / FPS < float(a[1]) and j[2] / FPS > float(a[0])] if a else [j for j in seg if not fresh(j)]
        if render(jobs):
            sys.exit(1)
        if not all(file(j).exists() for j in seg):
            return
    join(CACHE / f"film{H}.mp4")


if __name__ == "__main__":
    main(sys.argv[1:])
