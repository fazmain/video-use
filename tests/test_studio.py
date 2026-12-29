import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

TOOL = Path(__file__).parents[1] / "studio" / "studio.py"
sys.path.insert(0, str(TOOL.parent))
spec = importlib.util.spec_from_file_location("studio", TOOL)
studio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(studio)

LEN = {"a.mp4": 10.0, "b.mp4": 10.0}


def shot(i, t0, t1, clip, a, b):
    return {"id": f"s{i}", "t0": t0, "t1": t1, "sources": [{"clip": clip, "in": a, "out": b}]}


def errors(*shots, total=3, motifs=()):
    return studio.check_shots(list(shots), LEN, total, motifs)[0]


def test_clean_cut_list_passes():
    assert errors(shot(1, 0, 1, "a.mp4", 0, 1), shot(2, 1, 2, "a.mp4", 4, 5), shot(3, 2, 3, "b.mp4", 0, 1)) == []


def test_same_moment_twice_fails_even_for_a_motif():
    s = [shot(1, 0, 1, "a.mp4", 0, 2), shot(2, 1, 2, "b.mp4", 0, 1), shot(3, 2, 3, "a.mp4", 1, 3)]
    assert any("both show a.mp4" in e for e in errors(*s, motifs=["a.mp4"]))


def test_clip_returning_later_needs_a_motif():
    s = [shot(1, 0, 1, "a.mp4", 0, 1), shot(2, 1, 2, "b.mp4", 0, 1), shot(3, 2, 3, "a.mp4", 5, 6)]
    assert any("comes back" in e for e in errors(*s))
    assert errors(*s, motifs=["a.mp4"]) == []


def test_transition_neighbours_may_share_frames():
    assert errors(shot(1, 0, 1, "a.mp4", 0, 2), shot(2, 1, 3, "a.mp4", 1.5, 4)) == []


@pytest.mark.parametrize("bad, words", [
    (shot(2, 1.5, 3, "b.mp4", 0, 1), "previous shot ends"),
    (shot(2, 1, 3, "b.mp4", 9, 12), "outside the clip"),
    (shot(2, 1, 3, "zzz.mp4", 0, 1), "unknown clip"),
    (shot(2, 1, 2, "b.mp4", 0, 1), "should end at"),
])
def test_broken_cut_lists(bad, words):
    assert any(words in e for e in errors(shot(1, 0, 1, "a.mp4", 0, 1), bad))


def cli(*args):
    return subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True)


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


@pytest.fixture
def project(tmp_path):
    (tmp_path / "in").mkdir()
    ff("-f", "lavfi", "-i", "testsrc=s=320x180:r=30:d=4", tmp_path / "in/a.mp4")
    ff("-f", "lavfi", "-i", "mandelbrot=s=320x180:r=30", "-t", 4, tmp_path / "in/b.mp4")
    ff("-f", "lavfi", "-i", "sine=440:d=4", tmp_path / "song.wav")
    (tmp_path / "brief.md").write_text("make it good")
    p = tmp_path / "p"
    r = cli("init", p, "--clips", tmp_path / "in", "--song", tmp_path / "song.wav", "--brief", tmp_path / "brief.md", "--no-directions")
    assert r.returncode == 0, r.stderr
    ff("-i", tmp_path / "song.wav", "-t", 2, p / "music/song.wav")
    (p / "music/map.json").write_text(json.dumps({"film_duration": 2, "beats": [0, 1], "bars": [0], "hits": [1], "sections": [{"from": 0, "energy": 5}]}))
    (p / "screenplay/SCREENPLAY.md").write_text("A film.")
    cut = {"shots": [shot(1, 0, 1, "a.mp4", 0, 1), shot(2, 1, 2, "b.mp4", 0, 1)]}
    for f in ("screenplay/shots.json", "edit/rough.json", "edit/timeline.json"):
        (p / f).write_text(json.dumps(cut))
    ff("-f", "lavfi", "-i", "testsrc=s=1920x1080:r=30:d=2", "-i", p / "music/song.wav", "-af", "volume=0.5",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", p / "out/film.mp4")
    (p / "edit/rough.mp4").write_bytes((p / "out/film.mp4").read_bytes())
    return p


def test_nothing_is_cut_before_the_screenplay_is_approved(project):
    r = cli("check", project, "rough")
    assert r.returncode == 1 and "has not approved the current screenplay" in r.stdout
    assert cli("gate", project, "screenplay", "approve", "--by", "client").returncode == 0
    r = cli("check", project, "rough")
    assert r.returncode == 0, r.stdout


def test_changing_the_screenplay_voids_its_approval(project):
    cli("gate", project, "screenplay", "approve", "--by", "client")
    (project / "screenplay/SCREENPLAY.md").write_text("Another film.")
    assert cli("check", project, "rough").returncode == 1


def test_asking_for_changes_does_not_open_the_gate(project):
    cli("gate", project, "screenplay", "changes", "--by", "client", "--note", "braver")
    assert cli("check", project, "rough").returncode == 1


def test_final_needs_a_passing_review_of_this_very_film(project):
    for g in ("screenplay", "rough"):
        r = cli("gate", project, g, "approve", "--by", "client")
        assert r.returncode == 0, r.stderr
    r = cli("check", project, "final")
    assert r.returncode == 0, r.stdout
    review = project / "review/review-1.json"
    review.write_text(json.dumps({"film_sha": "old", "verdict": "pass"}))
    assert cli("gate", project, "final", "approve", "--by", "client").returncode != 0
    review.write_text(json.dumps({"film_sha": cli("sha", project).stdout.strip(), "verdict": "pass"}))
    r = cli("gate", project, "final", "approve", "--by", "client")
    assert r.returncode == 0, r.stderr


def test_journal_keeps_checks_gates_notes_and_evidence(project, tmp_path):
    report = tmp_path / "report.md"
    report.write_text("what the agent said")
    cli("check", project, "screenplay")
    cli("gate", project, "screenplay", "approve", "--by", "client", "--note", "go")
    r = cli("note", project, "done", "logged 2 clips", "--who", "logger", "--data", '{"tokens": 1200}', "--file", report)
    assert r.returncode == 0, r.stderr
    cli("note", project, "done", "logged more", "--who", "logger", "--data", '{"tokens": 300}')
    assert cli("journal", project).returncode == 0
    text = (project / "JOURNAL.md").read_text()
    for part in ("screenplay: ok", "screenplay: approve", "  - go", "logged 2 clips", "tokens 1,500", "report.md"):
        assert part in text
    assert len(list((project / "journal").iterdir())) == 1


def scene(k):
    """A moving picture whose frames all differ: a bright patch drifting over a slope."""
    import math
    return bytes(int(40 + 3 * x + 150 * math.exp(-((x - 4 - k * 1.3 % 24) ** 2 + (y - 3 - k * 0.7 % 12) ** 2) / 9)) for y in range(18) for x in range(32))


def other(k):
    return bytes((x * (k + 3) * 7 + y * 31 * (k % 5 + 1)) % 200 + 20 for y in range(18) for x in range(32))


def test_same_footage_under_two_names_is_found_and_refused():
    a, b = [scene(k) for k in range(12)], [other(k) for k in range(6)] + [scene(k) for k in range(12)]
    twins = studio.find_twins({"a.mp4": a, "b.mp4": b, "c.mp4": [other(k + 9) for k in range(9)]}, 2)
    assert [(t[0], t[3]) for t in twins] == [("a.mp4", "b.mp4")]
    assert twins[0][4] - twins[0][1] == 3
    shots = [shot(1, 0, 1, "a.mp4", 1, 3), shot(2, 1, 2, "b.mp4", 4.5, 6)]
    assert "same footage" in studio.check_twins(shots, twins)[0]
    shots[1]["sources"][0].update({"in": 7, "out": 8})  # the same take, but a later part of it
    assert studio.check_twins(shots, twins) == []


def test_flash_check():
    def film(period, bright=220, area=576):
        return [bytes([bright if t // period % 2 else 10] * area + [10] * (576 - area)) for t in range(60)]
    assert studio.flashes(film(3), 30)            # five flashes a second
    assert not studio.flashes(film(15), 30)       # one a second
    assert not studio.flashes(film(3, 60), 30)    # too dim to matter
    assert not studio.flashes(film(3, 220, 100), 30)  # too small to matter


def test_picture_must_answer_the_song():
    song = [{"from": 0, "energy": 3}, {"from": 2, "energy": 9, "name": "drop"}, {"from": 5, "energy": 2}]

    def film(*parts):
        return [bytes([v + t % 2] * 576) for v, n in parts for t in range(n)]
    assert "dark" in studio.missed_moments(film((60, 70), (5, 20), (90, 90)), 30, song)[0]
    assert "nothing" in studio.missed_moments(film((60, 180)), 30, song)[0]
    assert not studio.missed_moments(film((60, 60), (160, 120)), 30, song)


HOOK = TOOL.parent / "hooks/hook.py"


def hook(**h):
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(h), capture_output=True, text=True)
    assert r.returncode == 0 and not r.stderr, r.stderr
    return r.stdout


def test_opening_a_folder_finds_everything_and_keeps_the_clients_gates(tmp_path):
    d = tmp_path / "holiday"
    (d / "day 1").mkdir(parents=True), (d / "day 2").mkdir()
    for f in ("day 1/a.mp4", "day 2/a.mp4"):
        ff("-f", "lavfi", "-i", "testsrc=s=64x36:r=30:d=1", d / f)
    ff("-f", "lavfi", "-i", "sine=440:d=1", d / "song.mp3")
    (d / "notes.txt").write_text("the red boat matters")
    p = tmp_path / "film"
    r = cli("init", p, "--clips", d, "--brief", "quiet, two minutes", "--hand-over", "screenplay")
    assert r.returncode == 0, r.stderr
    assert len(list((p / "clips").iterdir())) == 2 and (p / "client/given/notes.txt").is_file()
    assert (p / "BRIEF.md").read_text() == "quiet, two minutes\n"
    r = cli("gate", p, "rough", "changes", "--by", "Claude, standing in for the client")
    assert r.returncode == 1 and "kept the rough gate" in r.stderr


def test_agent_runs_write_themselves_into_the_journal(project, tmp_path):
    def line(sec, kind, **m):
        return json.dumps({"type": kind, "timestamp": f"2026-01-01T00:00:{sec:02d}.000Z", "message": m})
    use = {"input_tokens": 10, "cache_creation_input_tokens": 5, "output_tokens": 7}
    tool = [{"type": "tool_use", "id": "t1"}]
    t = tmp_path / "agent.jsonl"
    t.write_text("\n".join([line(0, "user", content=f"Log the clips in {project}."), line(9, "assistant", id="m1", usage=use, content=[]),
                            line(9, "assistant", id="m1", usage=use, content=tool)]))
    h = dict(hook_event_name="SubagentStop", agent_id="abc", agent_type="studio:logger", agent_transcript_path=str(t),
             cwd="/", last_assistant_message="## Two clips logged\nmore")
    hook(**h), hook(**h)  # the second stop did nothing new
    t.write_text(t.read_text() + "\n" + line(20, "user", content="again") + "\n" + line(25, "assistant", id="m2", usage=use, content=[]))
    hook(**h)
    runs = [e for e in map(json.loads, (project / "journal.jsonl").read_text().splitlines()) if e["kind"] == "done"]
    assert [e["who"] for e in runs] == ["logger"] * 2 and runs[0]["text"] == "Two clips logged" and "round 2" in runs[1]["text"]
    assert runs[0]["data"] == {"seconds": 9, "tool_calls": 1, "tokens_read": 15, "tokens_written": 7}
    assert runs[1]["data"]["seconds"] == 5 and all((project / f).is_file() for e in runs for f in e["files"])


def test_guard_rails(project):
    def ask(tool, agent=None, **args):
        return "deny" in hook(hook_event_name="PreToolUse", tool_name=tool, tool_input=args, cwd="/", **({"agent_type": agent} if agent else {}))
    assert ask("Write", file_path=str(project / "state.json")) and ask("Edit", file_path=str(project / "clips/a.mp4"))
    assert not ask("Write", file_path=str(project / "edit/x.py")) and not ask("Write", file_path="/tmp/state.json")
    gate = 'python3 "/x/studio.py" gate P rough approve --by me'
    assert ask("Bash", "studio:editor", command=gate) and not ask("Bash", "studio:client", command=gate) and not ask("Bash", command=gate)
    assert not ask("Bash", "studio:editor", command="python3 studio.py check P rough")


def test_kit_plays_the_screenplay_and_redoes_only_what_changed(project):
    home = Path(os.environ.get("STUDIO_HOME") or Path.home() / ".cache/studio") / "venv/bin/python"
    py = next((p for p in (sys.executable, str(home)) if Path(p).exists() and not subprocess.run([p, "-c", "import cv2"], capture_output=True).returncode), None)
    if not py:
        pytest.skip("needs OpenCV: run studio.py setup")
    r = cli("kit", project)
    assert r.returncode == 0, r.stderr
    assert cli("kit", project).returncode != 0  # it is the editor's by now
    src = project / "edit/src"
    env = os.environ | {"FILM_H": "180", "FILM_CACHE": str(project / "cache")}

    def render(*a):
        r = subprocess.run([py, str(src / "render.py"), *a], capture_output=True, text=True, env=env)
        return r.returncode, r.stdout + r.stderr
    code, said = render()
    assert code == 0 and "1 segments" in said, said
    film = project / "cache/film180.mp4"
    assert studio.duration(film) == pytest.approx(2, abs=.05)
    assert "0 segments" in render()[1]

    # a scene of the editor's own that leans on a file of its own: a change there must be noticed
    (src / "helper.py").write_text("LIGHT = 200")
    (src / "s02.py").write_text("from core import *\nimport helper\nclass Scene:\n    def __init__(self, times): pass\n"
                                "    def frame(self, i): return np.full((H, W, 3), helper.LIGHT, np.float32), 0\n")
    f = json.loads((src / "film.json").read_text())
    (src / "film.json").write_text(json.dumps(f | {"scenes": [["cuts", 0], ["s02", 1]]}))
    code, said = render()
    assert code == 0 and "2 segments" in said, said
    (src / "helper.py").write_text("LIGHT = 90")
    code, said = render("--finish", str(project / "x.mp4"))
    assert code != 0 and "out of date" in said
    assert "1 segments" in render()[1]
    assert render("--finish", str(project / "x.mp4"))[0] == 0

    (src / "helper.py").write_text("LIGHT = 1 / 0")
    code, said = render()
    assert code != 0 and "ZeroDivisionError" in said


def test_a_fast_moment_can_be_seen_frame_by_frame(project, tmp_path):
    r = cli("sheet", project / "out/film.mp4", tmp_path / "s.jpg", "--every", "--from", "0.5", "--to", "1")
    assert r.returncode == 0, r.stderr
    assert sorted(p.name for p in tmp_path.glob("s-*.jpg")) == ["s-01.jpg", "s-02.jpg"]


def test_missing_credits_are_mentioned(project):
    for g in ("screenplay", "rough"):
        cli("gate", project, g, "approve", "--by", "client")
    assert "CREDITS.txt" in cli("check", project, "final").stdout
    (project / "out/CREDITS.txt").write_text("Music: someone")
    assert "CREDITS.txt" not in cli("check", project, "final").stdout


def test_a_source_edge_inside_the_frame_is_found(tmp_path):
    def film(name, *drawn):
        ff("-f", "lavfi", "-i", "color=black:s=1920x1080:r=30:d=1", "-vf", ",".join(drawn), "-pix_fmt", "yuv420p", tmp_path / name)
        return studio.cut_edges(tmp_path / name)
    arm = "drawbox=x=900:y={}:w=60:h=700:color=white:t=fill"
    assert "28 px inside the top" in film("cut.mp4", arm.format(30))[0]
    assert not film("leaves_the_frame.mp4", arm.format(0))
    assert not film("in_the_middle.mp4", arm.format(200))
    assert not film("round.mp4", "geq=lum='255*lt(hypot(X-960,Y-560),520)':cb=128:cr=128")


def test_status_is_quick_and_does_not_play_the_films(project, monkeypatch, capsys):
    monkeypatch.setattr(studio, "check_film", lambda *a, **k: pytest.fail("status measured a film"))
    studio.cmd_status(type("A", (), {"project": str(project)}))
    assert "review" in capsys.readouterr().out
    (project / "out/film.mp4").unlink()
    assert "missing out/film.mp4" in studio.check(project, "final", measure=False)[0]


def film_project(tmp_path, clips, shots):
    """a project with the kit in place; clips: name -> kind"""
    for d in ("clips", "edit/src", "music"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    (tmp_path / "clips.tsv").write_text("name\tseconds\tcolour\n" + "".join(f"{n}\t1\t{k}\n" for n, k in clips.items()))
    for f in (p for p in (TOOL.parent / "kit").iterdir() if p.is_file()):
        (tmp_path / "edit/src" / f.name).write_bytes(f.read_bytes())
    (tmp_path / "edit/src/film.json").write_text(json.dumps({"fps": 30, "size": [1920, 1080], "length": 1, "sound": "music/s.wav", "scenes": [["cuts", 0]]}))
    (tmp_path / "edit/src/cuts.json").write_text(json.dumps({"shots": shots}))
    return dict(os.environ, FILM_CACHE=str(tmp_path / "cache"), PYTHONDONTWRITEBYTECODE="1")


def kit(root, env, code):
    r = subprocess.run([sys.executable, "-c", code], cwd=root / "edit/src", env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


COLOURS = [(.18, .18, .18), (.02, .02, .02), (.3, .2, .12), (.05, .12, .3), (.1, .25, .08)]  # light, Rec.709: grey, near black, skin, blue, green


def write_patches(path, kind):
    """The colours above as a camera would record them. Written apart from the kit's own arithmetic, from the makers' encoding formulas."""
    np = pytest.importorskip("numpy")
    x = np.array(COLOURS)
    wide = {"slog3": [[.64585, .25911, .09504], [.08776, .75966, .15257], [.03696, .12936, .83368]],     # Rec.709 to S-Gamut3.Cine
            "hlg": [[.6274, .3293, .0433], [.0691, .9195, .0114], [.0164, .0880, .8956]]}                 # Rec.709 to Rec.2020 (BT.2087)
    if kind == "slog3":
        v = (420 + np.log10((x @ np.array(wide["slog3"]).T + .01) / .19) * 261.5 - 64) / 876              # file numbers, written as video levels
        tags = []
    elif kind == "hlg":
        e = x @ np.array(wide["hlg"]).T / 3.75
        v = np.where(e <= 1 / 12, np.sqrt(3 * e), .17883277 * np.log(np.maximum(12 * e - .28466892, 1e-9)) + .55991073)
        tags = ["-color_trc", "arib-std-b67", "-color_primaries", "bt2020", "-colorspace", "bt2020nc"]
    else:
        v = np.where(x < .018, 4.5 * x, 1.099 * x ** .45 - .099)
        tags = []
    row = np.repeat(np.clip(v, 0, 1), 256, 0)
    raw = (np.repeat(row[None], 720, 0) * 65535 + .5).astype("<u2").tobytes()
    m = "bt2020" if kind == "hlg" else "bt709"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", "1280x720", "-r", "10", "-i", "-", "-vf",
                    f"scale=out_color_matrix={m}:out_range=tv:flags=accurate_rnd,format=yuv444p10le,loop=9:1", *tags, "-c:v", "libx264", "-qp", "4",
                    str(path)], input=raw, check=True)


@pytest.mark.parametrize("kind", ["sdr", "slog3", "hlg"])
def test_clips_come_out_in_their_true_colours(tmp_path, kind):
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    env = film_project(tmp_path, {"a.mp4": kind}, [])
    write_patches(tmp_path / "clips/a.mp4", kind)
    if kind == "hlg":
        assert studio.recorded_as(tmp_path / "clips/a.mp4", studio.probe(tmp_path / "clips/a.mp4")) == "hlg"
    got = kit(tmp_path, env, "import json; from core import load; print(json.dumps(load('a.mp4', 0, .2)[0][360, 128::256, ::-1].tolist()))")
    x = np.array(COLOURS)
    want = 255 * np.where(x < .018, 4.5 * x, 1.099 * x ** .45 - .099)
    assert np.abs(np.array(got) - want).max() <= 3, (got, want.round())


def curves():
    pytest.importorskip("numpy")
    s = importlib.util.spec_from_file_location("curves", TOOL.parent / "kit/curves.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


@pytest.mark.parametrize("kind, grey", [("slog3", 420 / 1023), ("vlog", .4233), ("flog", .4593), ("flog2", .391), ("nlog", .3637), ("clog3", .3434),
                                        ("dlog", .3988), ("applelog", .4883), ("hlg", .38), ("pq", .38)])
def test_every_camera_curve_puts_middle_grey_where_its_maker_says(kind, grey):
    assert abs(float(curves().KINDS[kind][0](grey)) - .18) < .003


def test_colour_changes_only_what_it_is_asked_to(tmp_path):
    c = curves()
    import numpy as np
    v = np.random.RandomState(1).rand(500, 3)
    assert np.array_equal(c.develop(v), v)
    grey = np.array([[.3, .3, .3]])
    assert abs(c._709(c.develop(grey, grade={"exposure": 1}))[0, 0] / c._709(grey)[0, 0] - 2) < .01
    warm, pink = c.develop(grey, grade={"temp": .3})[0], c.develop(grey, grade={"tint": .3})[0]
    assert warm[0] > .3 > warm[2] and pink[1] < .3 < pink[0]
    assert abs(warm @ c.LUMA - .3) < .01                                      # warmer, not brighter
    for g in ({"exposure": 3}, {"contrast": 2}):                              # nothing is clipped off: the order of tones survives
        ramp = c.develop(np.repeat(np.linspace(0, 1, 50)[:, None], 3, 1), grade=g)[:, 0]
        assert (np.diff(ramp) > 0).all() and ramp[-1] == 1
    c.write_cube(tmp_path / "same.cube", 9)
    assert np.abs(c.develop(v, kind="same.cube", folder=tmp_path) - v).max() < 1e-4
    c.write_cube(tmp_path / "dark.cube", 17, grade={"exposure": -1})
    half = c.develop(v, look_={"lut": "dark.cube", "strength": .5}, folder=tmp_path)
    assert half.mean() < v.mean() - .03 and half.mean() > c.develop(v, grade={"exposure": -1}).mean()


def test_how_a_clip_was_recorded_is_found_out(tmp_path):
    def kind(name, *args, tail=b""):
        p = tmp_path / name
        ff("-f", "lavfi", "-i", args[0], "-t", 1, *args[1:], p)
        p.write_bytes(p.read_bytes() + tail)
        return studio.recorded_as(p, studio.probe(p))
    assert kind("a.mp4", "testsrc=s=320x180") == "sdr"
    assert kind("b.mp4", "testsrc=s=320x180", tail=b'<Item name="CaptureGammaEquation" value="s-log3-cine"/><Item name="CaptureColorPrimaries" value="s-gamut3-cine"/>') == "slog3"
    assert kind("c.mp4", "testsrc=s=320x180", tail=b'<Item name="CaptureGammaEquation" value="s-log3"/><Item name="CaptureColorPrimaries" value="s-gamut3"/>') == "slog3-sgamut3"
    assert kind("d.mp4", "testsrc=s=320x180", "-metadata", "comment=Shot in V-Log") == "vlog"
    assert kind("e.mp4", "testsrc=s=320x180", "-metadata", "comment=DJI D-Log M") == "sdr"      # no published curve: never guess one
    assert kind("f.mp4", "testsrc=s=320x180", "-vf", "hue=s=0.1,lutyuv=y=90+val/4") == "sdr?"


def test_grading_redoes_only_what_it_touches_and_the_check_follows(tmp_path):
    pytest.importorskip("cv2")
    shots = [dict(shot(1, 0, 4, "a.mp4", 0, 3.9), scene=1), dict(shot(2, 4, 8, "b.mp4", 0, 3.9), scene=1)]
    env = film_project(tmp_path, {"a.mp4": "sdr", "b.mp4": "sdr"}, shots)
    src = tmp_path / "edit/src"
    (src / "film.json").write_text(json.dumps({"fps": 5, "size": [320, 180], "length": 8, "sound": "music/s.wav", "scenes": [["cuts", 0]]}))
    env["FILM_H"] = "180"
    room = "gradients=s=320x180:r=5:c0=0x303030:c1=0xe0e0e0:n=2:speed=0.00001:seed=3:d=4"
    ff("-f", "lavfi", "-i", room, tmp_path / "clips/a.mp4")
    ff("-f", "lavfi", "-i", room + ",lutrgb=r=val*0.55:g=val*0.6:b=val*0.75", tmp_path / "clips/b.mp4")
    ff("-f", "lavfi", "-i", "sine=d=8", tmp_path / "music/s.wav")

    def go(*args):
        r = subprocess.run([sys.executable, *args], cwd=src, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr + r.stdout
        return r.stdout

    assert "one scene: the" in go("colour.py", "check")
    go("colour.py", "balance")
    b = json.loads((src / "grade.json").read_text())
    assert b["shots"]["s2"]["exposure"] > .2 and b["shots"]["s2"]["temp"] > .1 and b["shots"]["s1"]["exposure"] <= 0     # darker and bluer: lifted, warmed
    assert "nothing stands out" in go("colour.py", "check")
    go("colour.py", "board")
    assert (tmp_path / "edit/colour-01.jpg").stat().st_size > 5000
    assert "2 segments" in go("render.py") and "0 segments" in go("render.py")
    b["shots"]["s2"].update(exposure=.9, hand=True)
    (src / "grade.json").write_text(json.dumps(b))
    said, notes = [], []
    studio.check_colour(tmp_path, shots, said, notes)
    assert "have changed" in said[0]
    assert "1 segments" in go("render.py")
    go("colour.py", "balance")
    assert json.loads((src / "grade.json").read_text())["shots"]["s2"]["exposure"] == .9       # a hand-made choice stays


def test_naming_a_curve_changes_how_a_clip_is_shown(project, tmp_path):
    pytest.importorskip("numpy")
    assert cli("colour", project, "a.mp4", "polaroid").returncode != 0
    plain = tmp_path / "1.png"
    assert cli("sheet", project / "clips/a.mp4", plain, "--count", 1).returncode == 0
    assert cli("colour", project, "all", "slog3").returncode == 0
    assert studio.recorded(project) == {"a.mp4": "slog3", "b.mp4": "slog3"}
    r = cli("sheet", project / "clips/a.mp4", tmp_path / "2.png", "--count", 1)
    assert r.returncode == 0, r.stderr
    assert plain.read_bytes() != (tmp_path / "2.png").read_bytes()


def test_subtitles_are_burnt_in_checked_and_redone_alone(tmp_path):
    cv2 = pytest.importorskip("cv2")
    env = film_project(tmp_path, {"a.mp4": "sdr"}, [dict(shot(1, 0, 8, "a.mp4", 0, 7.9))])
    src = tmp_path / "edit/src"
    (src / "film.json").write_text(json.dumps({"fps": 5, "size": [640, 360], "length": 8, "sound": "music/s.wav", "scenes": [["cuts", 0]],
                                               "words": {"file": "edit/subtitles.srt", "size": 160}}))
    env["FILM_H"] = "360"
    ff("-f", "lavfi", "-i", "color=0x202020:s=640x360:r=5:d=8", tmp_path / "clips/a.mp4")
    ff("-f", "lavfi", "-i", "sine=d=8", tmp_path / "music/s.wav")
    srt = tmp_path / "edit/subtitles.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:03,000\nHello\nthere\n\n2\n00:00:05,000 --> 00:00:07,000\nAgain\n")

    def go():
        r = subprocess.run([sys.executable, "render.py"], cwd=src, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr + r.stdout
        return r.stdout

    out = go()
    film = out.strip().splitlines()[-1]
    seen = cv2.VideoCapture(film)
    peak = [f.max() for ok, f in iter(seen.read, (False, None))]
    assert peak[10] > 200 and peak[2] < 80 and peak[20] < 80 and peak[30] > 200
    assert "0 segments" in go()
    srt.write_text(srt.read_text().replace("Again", "Once more"))
    assert "1 segments" in go()
    errors, notes = [], []
    studio.check_words(srt, 8, errors, notes)
    assert not errors and not [n for n in notes if "LOOK" in n]
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nThis is far too much to read in one second flat\n\n2\n00:00:01,500 --> 00:00:09,000\nx\n")
    studio.check_words(srt, 8, errors, notes)
    assert len(errors) == 2


def test_dark_subtitles_on_white(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(Path(studio.__file__).parent / "kit"))
    from words import Words
    (tmp_path / "w.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nSnow\n\n2\n00:00:03,000 --> 00:00:05,000\nNight\n")
    w = Words({"fps": 5, "words": {"file": "w.srt", "size": 200, "dark": [[0, 2]]}}, tmp_path, 180, 320)
    white, black = np.full((180, 320, 3), 235, np.float32), np.zeros((180, 320, 3), np.float32)
    assert w.draw(white, 5).min() < 60 and w.draw(black, 20).max() > 200


# --- joins ---

def test_a_film_of_nothing_but_short_cuts_is_called_rough():
    long = {"a.mp4": 100.0}
    shots = [shot(i, i, i + 1, "a.mp4", 3 * i + 1, 3 * i + 2) for i in range(12)]
    err, notes = [], []
    studio.check_joins(shots, long, err, notes)
    assert not err and any("feels rough" in n for n in notes)
    for s in shots[1::2]:
        s["transition_in"] = {"kind": "light", "length": .5}
    notes.clear()
    studio.check_joins(shots, long, err, notes)
    assert not err and not [n for n in notes if "LOOK" in n]
    shots[3]["transition_in"] = {"kind": "starwipe"}
    shots[5]["transition_in"] = {"kind": "dark", "length": 1.6}
    shots[6]["sources"][0]["in"], shots[7]["sources"][0]["in"] = 18, 0.05
    studio.check_joins(shots, long, err, notes)
    assert any("starwipe" in e for e in err) and any("lasts longer" in e for e in err) and any("no footage left" in n for n in notes)


def test_a_jump_in_the_light_is_noticed_only_at_plain_cuts():
    n = studio.W * studio.H
    frames = [bytes([20] * n)] * 30 + [bytes([200] * n)] * 30
    s = [shot(1, 0, 1, "a.mp4", 0, 1), shot(2, 1, 2, "b.mp4", 0, 1)]
    assert studio.jolts(frames, 30, s) == ["1.0"]
    s[1]["transition_in"] = {"kind": "dissolve"}
    assert studio.jolts(frames, 30, s) == []


def test_every_join_starts_with_one_picture_and_ends_with_the_other(tmp_path):
    pytest.importorskip("cv2")
    env = film_project(tmp_path, {}, [])
    env["FILM_H"] = "180"
    out = kit(tmp_path, env, """
import json, numpy as np, joins
from core import H, W
y, x = np.mgrid[:H, :W].astype(np.float32)
a = np.dstack([x / W * 200 + 20] * 3); b = np.dstack([y / H * 200 + 20] * 3)
more = {"match": {"a": [.3, .5, .2], "b": [.6, .5, .4]}, "push": {"at": [.3, .4]}}
res = {}
for k in joins.KINDS:
    for way in (["left", "right", "up", "down"] if k == "whip" else [""]):
        shots = [{"id": "a", "t0": 0, "t1": 2}, {"id": "b", "t0": 2, "t1": 4, "transition_in": {"kind": k, "length": 1, "way": way, **more.get(k, {})}}]
        f = {i: joins.picture(shots, i, lambda s, i: a if s["id"] == "a" else b) for i in range(40, 80)}
        assert all(v.shape == (H, W, 3) and np.isfinite(v).all() and v.min() > -1 and v.max() < 256 for v in f.values()), k
        d = lambda p, q: float(np.abs(p - q).mean())
        res[k + way] = [d(f[40], a), d(f[45], a), d(f[74], b), d(f[79], b), max(d(f[i], f[i + 1]) for i in range(40, 79)), len(joins.shots_at(shots, 60)), len(joins.shots_at(shots, 44))]
print(json.dumps(res))
""")
    assert len(out) == 11
    for k, (a0, a1, b1, b0, step, during, before) in out.items():
        assert a0 == b0 == 0 and a1 < 6 and b1 < 6, (k, a1, b1)
        assert step < 60, (k, step)      # no jump anywhere on the way
        assert (during, before) == (2, 1)


# --- the voice ---

SCRIPT = "The first line is here. Then comes the second one.\n\nAt the end we say goodbye."


def spoken(path, words, length, freq=300):
    """a recording with a tone wherever a word is said, over a little noise; words: (text, from, to)"""
    np, sf = pytest.importorskip("numpy"), pytest.importorskip("soundfile")
    t = np.arange(int(length * 48000)) / 48000
    x = np.random.RandomState(0).normal(0, .001, len(t))
    for _, a, b in words:
        x += .3 * np.sin(2 * np.pi * freq * t) * ((t >= a) & (t < b))
    sf.write(path, x, 48000)


def said(text, at, each=.25):
    return [(w, round(at + k * each, 3), round(at + k * each + each - .03, 3)) for k, w in enumerate(text.split())]


def lay(p, recording, words, *args):
    """voice.py with the words already heard, so that no speech model is needed"""
    import hashlib
    (p / "voice").mkdir(exist_ok=True)
    (p / "voice/heard.json").write_text(json.dumps({"recording": hashlib.sha256(recording.read_bytes()).hexdigest()[:16], "words": [list(w) for w in words]}))
    if not (p / "voice/sound.json").exists():
        (p / "voice/sound.json").write_text('{"noise": 0, "pitch": 0}')      # the noise model would have to be fetched
    return subprocess.run([sys.executable, str(TOOL.with_name("voice.py")), str(p), str(recording), *map(str, args)], capture_output=True, text=True)


TAKE = said("The first line", 1) + said("The first line is here.", 3) + said("Then comes the second one.", 4.6) + said("um", 7) \
    + said("At the and we say goodbye.", 12)


def test_voice_keeps_the_good_takes_and_later_recordings_keep_the_times(tmp_path):
    np, sf = pytest.importorskip("numpy"), pytest.importorskip("soundfile")
    p = tmp_path / "p"
    p.mkdir()
    (tmp_path / "script.txt").write_text(SCRIPT)
    spoken(tmp_path / "one.wav", TAKE, 15)
    r = lay(p, tmp_path / "one.wav", TAKE, "--script", tmp_path / "script.txt")
    assert r.returncode == 0, r.stderr
    assert "left out: 1.0 s: The first line" in r.stdout and "um" in r.stdout
    first = json.loads((p / "voice/lines.json").read_text())["lines"]
    assert [x["text"] for x in first] == ["The first line is here.", "Then comes the second one.", "At the end we say goodbye."]
    assert abs(first[0]["from"] - 3) < .05 and abs(first[2]["to"] - 13.47) < .05            # the good take, to its real end
    assert first[0]["at"] == .8 and first[2]["at"] - first[1]["film"][-1][2] < 2.7          # the long hole is closed
    x, sr = sf.read(p / "voice/voice.wav")
    loud = lambda a, b: float(np.abs(x[int(a * sr):int(b * sr)]).mean())
    a, b = first[1]["film"][-1][2], first[2]["at"]
    assert loud(first[2]["at"] + .02, first[2]["at"] + .2) > 30 * loud(a + .2, b - .1)
    subs, bad = studio.read_srt(p / "edit/subtitles.srt")
    assert not bad and " ".join(" ".join(s[2].split()) for s in subs) == " ".join(SCRIPT.split())

    # a later reading: other pauses, a little slower
    again = said("The first line is here.", .5, .265) + said("Then comes the second one.", 4, .24) + said("At the end we say goodbye.", 6, .4)
    spoken(tmp_path / "two.wav", again, 10)
    r = lay(p, tmp_path / "two.wav", again)
    assert r.returncode == 0, r.stderr
    second = json.loads((p / "voice/lines.json").read_text())["lines"]
    assert [x["at"] for x in second] == [x["at"] for x in first]
    assert abs(second[0]["film"][-1][2] - first[0]["film"][-1][2]) < .03                    # fitted
    assert second[2]["bend"] == .92                                                         # and never bent further than this

    # a time changed by hand is followed without a recording
    book = json.loads((p / "voice/lines.json").read_text())
    book["lines"][2]["at"] += 1
    (p / "voice/lines.json").write_text(json.dumps(book))
    r = subprocess.run([sys.executable, str(TOOL.with_name("voice.py")), str(p)], capture_output=True, text=True)
    assert r.returncode == 0 and abs(studio.read_srt(p / "edit/subtitles.srt")[0][-1][0] - book["lines"][2]["at"]) < .01


def test_another_script_does_not_take_the_old_times(tmp_path):
    pytest.importorskip("soundfile")
    p = tmp_path / "p"
    p.mkdir()
    spoken(tmp_path / "one.wav", TAKE, 15)
    (tmp_path / "s.txt").write_text(SCRIPT)
    (tmp_path / "t.txt").write_text("Then comes the second one. The first line is here.")
    assert lay(p, tmp_path / "one.wav", TAKE, "--script", tmp_path / "s.txt").returncode == 0
    before = (p / "voice/lines.json").read_text()
    r = lay(p, tmp_path / "one.wav", TAKE, "--script", tmp_path / "t.txt")
    assert r.returncode and "--fresh" in r.stderr and (p / "voice/lines.json").read_text() == before


def test_music_makes_room_for_the_voice_and_the_checks_follow(project, tmp_path):
    np, sf = pytest.importorskip("numpy"), pytest.importorskip("soundfile")
    pytest.importorskip("scipy")
    words = said("One short line.", .3, .3)
    spoken(tmp_path / "v.wav", words, 2, 700)
    (tmp_path / "s.txt").write_text("One short line.")
    assert any("not been found" in e for e in _with_recording(project))
    assert lay(project, tmp_path / "v.wav", words, "--script", tmp_path / "s.txt", "--start", .4).returncode == 0
    shots = json.loads((project / "edit/rough.json").read_text())["shots"]

    def voice():
        err, notes = [], []
        studio.check_voice(project, shots, 2, err, notes, "rough")
        return err, notes

    assert any("mix.py" in e for e in voice()[0])
    assert cli("kit", project).returncode == 0
    r = subprocess.run([sys.executable, "mix.py"], cwd=project / "edit/src", capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads((project / "edit/src/film.json").read_text())["sound"] == "edit/sound.wav"
    err, notes = voice()
    assert not err, err
    x, sr = sf.read(project / "edit/sound.wav")
    x = x[:, 0]

    def tone(a, b, f=440):
        k = np.arange(int(a * sr), int(b * sr))
        return abs((x[k] * np.exp(-2j * np.pi * f * k / sr) * np.hanning(len(k))).mean())
    assert len(x) == 2 * sr and np.abs(x).max() < .9
    assert 20 * np.log10(tone(.6, 1.1, 700) / tone(.6, 1.1)) > 9                            # the voice is over the music
    # subtitles that went out of step, and a voice that is longer than the film
    srt = project / "edit/subtitles.srt"
    srt.write_text(srt.read_text().replace("00:00:00,400", "00:00:01,200"))
    assert any("in step" in e for e in voice()[0])
    errs = []
    studio.check_voice(project, shots, 1.2, errs, [], "rough")
    assert any("too late" in e for e in errs)


def _with_recording(p):
    (p / "voice").mkdir()
    (p / "voice/recording.wav").write_bytes(b"x")
    return studio.check(p, "brief")[0]


def test_a_voice_among_the_files_is_not_taken_for_the_song(tmp_path):
    (tmp_path / "in").mkdir()
    ff("-f", "lavfi", "-i", "testsrc=s=320x180:r=30:d=1", tmp_path / "in/a.mp4")
    for f in ("song", "me"):
        ff("-f", "lavfi", "-i", "sine=440:d=1", tmp_path / f"in/{f}.wav")
    assert "--voice" in cli("init", tmp_path / "p", "--clips", tmp_path / "in").stderr
    r = cli("init", tmp_path / "p", "--clips", tmp_path / "in", "--voice", tmp_path / "in/me.wav")
    assert r.returncode == 0 and "song.wav" in r.stdout and (tmp_path / "p/voice/recording.wav").exists()


def polisher(monkeypatch):
    pytest.importorskip("scipy")
    pytest.importorskip("soundfile")
    monkeypatch.syspath_prepend(str(TOOL.parent))
    import polish
    return polish


def test_pitch_correction_takes_cracks_and_leaves_a_healthy_melody(monkeypatch):
    polish = polisher(monkeypatch)
    import numpy as np
    t = np.arange(0, 2, .01)
    melody = 3 * np.sin(2 * np.pi * 1.2 * t) - 1.5 * t                                      # accents, and a sentence that falls
    assert np.abs(polish.correction(t, melody, float(np.median(melody)), .4, 1)).max() < .35
    crack = 9 * np.exp(-((t - 1) / .06) ** 2)
    moved = polish.correction(t, melody + crack, float(np.median(melody)), .4, 1)
    assert moved[100] < -2 and np.abs(moved[(t < .7) | (t > 1.3)]).max() < .35
    slip = melody + 12 * ((t > .5) & (t < .6))                                              # the tracker's own mistake
    assert np.abs(polish.correction(t, slip, float(np.median(melody)), .4, 1)[(t > .51) & (t < .59)]).max() == 0
    assert polish.correction(t, melody + 6, 6., .4, 1).mean() < -1                          # a line read far too high
    assert np.abs(polish.correction(t, melody + crack, 0., 0, 1)).max() == 0


def test_a_dull_uneven_recording_is_evened_out_and_nothing_moves_in_time(monkeypatch, tmp_path):
    polish = polisher(monkeypatch)
    import numpy as np
    from scipy.signal import butter, sosfilt
    sr, r = polish.SR, np.random.RandomState(0)
    lines, x = [(.5, 1.5), (2, 3), (3.5, 4.5)], np.zeros(5 * 48000)
    for (a, b), loud in zip(lines, (.3, .04, .3)):
        x[int(a * sr):int(b * sr)] = loud * r.normal(size=int(b * sr) - int(a * sr))
    dull = sosfilt(butter(2, 450, "low", fs=sr, output="sos"), x).astype(np.float32)
    y, told = polish.polish(dull, lines, {"noise": 0, "pitch": 0}, tmp_path / "ba.wav")
    assert len(y) == len(dull) and (tmp_path / "ba.wav").is_file()
    part = lambda v, k: v[int(lines[k][0] * sr):int(lines[k][1] * sr)]
    gap = lambda v: polish.level(part(v, 0)) - polish.level(part(v, 1))
    assert gap(dull) > 15 and gap(y) < gap(dull) - 7
    lift = told["tone_db"]
    assert lift[4000] - lift[400] > 3 and max(lift.values()) <= 6
    first = lambda v: np.flatnonzero(np.abs(v) > .1 * np.abs(v).max())[0] / sr
    assert abs(first(y) - first(dull)) < .004
    with pytest.raises(SystemExit):
        polish.polish(dull, lines, {"pich": 1})


def test_a_deeper_voice_keeps_its_length(monkeypatch):
    polish = polisher(monkeypatch)
    parselmouth = pytest.importorskip("parselmouth")
    import numpy as np
    t = np.arange(48000 * 2) / 48000
    x = np.zeros(len(t))
    for h in range(1, 20):
        x += np.sin(2 * np.pi * 150 * h * t) / h * .05
    y, told = polish.tune(x, [(.2, 1.8)], 0, shift=-2)
    f = parselmouth.Sound(y[24000:72000], 48000).to_pitch().selected_array["frequency"]
    assert len(y) == len(x) and abs(np.median(f[f > 0]) - 150 * 2 ** (-2 / 12)) < 1.5


def test_noise_goes_and_the_voice_stays(monkeypatch):
    polish = polisher(monkeypatch)
    build = polish.BUILDS.get((polish.platform.system(), polish.platform.machine()))
    if not build or not (Path.home() / ".cache/studio/bin" / f"deep-filter-{build[0]}").is_file():
        pytest.skip("the noise model was never fetched here")
    import numpy as np
    x = np.random.RandomState(0).normal(0, .02, 3 * 48000)
    y = polish.quieten(x, .8)
    assert len(y) == len(x) and -45 < polish.level(y[48000:]) - polish.level(x[48000:]) < -15


def test_a_new_producer_finds_what_was_said_and_decided(project, tmp_path):
    cli("note", project, "decision", "no words on the last picture", "--who", "director")
    cli("gate", project, "screenplay", "changes", "--by", "Client", "--note", "the cuts are too rough")
    out = cli("status", project).stdout
    assert "the cuts are too rough" in out and "no words on the last picture" in out
    env = dict(os.environ, STUDIO_CLIENT=str(tmp_path / "me" / "client.md"))
    go = lambda *a: subprocess.run([sys.executable, str(TOOL), "client", *a], env=env, capture_output=True, text=True).stdout
    assert "nothing is known" in go()
    go("likes long quiet shots")
    assert "likes long quiet shots" in go()


def test_every_role_is_on_the_line_and_every_command_in_the_books_exists():
    here = TOOL.parent
    line = (here / "PIPELINE.md").read_text()
    for card in (here / "agents").glob("*.md"):
        assert f"agents/{card.name}" in line, card.name
    import re
    commands = set(re.findall(r'add_parser\("(\w+)"\)', TOOL.read_text()))
    for f in [here / "PIPELINE.md", *(here / "agents").glob("*.md")]:
        assert set(re.findall(r"`S (\w+)", f.read_text())) <= commands, f.name


def test_the_script_can_say_where_a_subtitle_ends(monkeypatch):
    polisher(monkeypatch)
    import voice
    script = voice.read_script("Before I am excited about it, | I check. | So I stop. |\n\nThe end.")
    assert [(s[0], s[1]) for s in script] == [("Before I am excited about it, I check.", True), ("So I stop.", False), ("The end.", True)]
    assert [x[0] for x in voice.read_script('They said "Yes." Then no.')] == ['They said "Yes."', "Then no."]
    t, lines = 0., []
    for text, _, breaks in script:
        words = []
        for w in text.split():
            words.append([w, t, t + .15])
            t += .16
        lines.append({"film": words, "breaks": breaks})
    assert [s[2] for s in voice.subtitles(lines)] == ["Before I am excited about it,", "I check.", "So I stop.", "The end."]


def test_a_join_of_ones_own_is_checked_for_footage_too():
    s = [shot(1, 0, 2, "a.mp4", 0, 2), shot(2, 2, 4, "b.mp4", 0.1, 2.1)]
    s[1]["transition_in"] = {"kind": "own", "how": "the lamp becomes the moon", "length": 1}
    err, notes = [], []
    studio.check_joins(s, LEN, err, notes)
    assert not err and any("no footage left" in n for n in notes)


def test_a_film_is_played_once_and_the_crew_hears_when_it_is_done(project, monkeypatch):
    plays = []
    monkeypatch.setattr(studio, "check_film", lambda path, total, e, n, *a: plays.append(path) or n.append("seen"))
    monkeypatch.setattr(studio, "lookalikes", lambda *a: [])
    for _ in range(2):
        assert "seen" in studio.check(project, "final")[1]
    assert len(plays) == 1
    with open(project / "out/film.mp4", "ab") as f:
        f.write(b"x")
    studio.check(project, "final")
    assert len(plays) == 2
    assert "waiting for the client" in cli("check", project, "rough").stdout


def test_a_sheet_shows_the_moments_it_names(tmp_path):
    cv2 = pytest.importorskip("cv2")
    ff("-f", "lavfi", "-i", "color=black:s=320x180:r=30:d=6,geq=lum='16+30*floor(T)':cb=128:cr=128", tmp_path / "f.mp4")
    out = cli("sheet", tmp_path / "f.mp4", tmp_path / "s.jpg", "--count", 6).stdout
    assert "the first at 0.00" in out
    g = cv2.imread(str(tmp_path / "s.jpg"), 0)
    shade = [int(g[g.shape[0] // 2, int((k + .5) * g.shape[1] / 6)]) for k in range(6)]
    assert shade[0] < 5 and all(25 < b - a < 45 for a, b in zip(shade, shade[1:])), shade


def test_black_and_white_film_is_not_taken_for_log(tmp_path):
    ff("-f", "lavfi", "-i", "color=0x707070:s=320x180:r=10:d=1,noise=alls=30", "-vf", "hue=s=0", tmp_path / "a.mp4")
    assert studio.recorded_as(tmp_path / "a.mp4", studio.probe(tmp_path / "a.mp4")) == "sdr"


def test_letters_are_typed_and_taken_away(tmp_path):
    pytest.importorskip("PIL")
    env = film_project(tmp_path, {}, [])
    env["FILM_H"] = "180"
    out = kit(tmp_path, env, """
import json, numpy as np, letters as l
from core import H, W
f = np.zeros((H, W, 3), np.float32)
g = l.cursor(l.put(f, "Hello", .3, .5, 200, "DejaVu Sans", glow=.1), .8, .5, 200)
print(json.dumps({"typed": [l.typed("Hello", t, 1, back=3) for t in (.9, 1.1, 2, 4)], "seen": float(g.max()), "wide": l.width("Hello", 200, "DejaVu Sans"),
                  "left": int(np.flatnonzero(g.max((0, 2)) > 100)[0])}))
""")
    assert out["typed"][0] == "" and "Hello".startswith(out["typed"][1]) and 0 < len(out["typed"][1]) < 5 and out["typed"][2] == "Hello" and out["typed"][3] == ""
    assert out["seen"] > 150 and .1 < out["wide"] < .5 and abs(out["left"] - .3 * 320) < 8


def three(root):
    def d(i, at, **more):
        return {"id": i, "title": f"Film {i}", "logline": "One sentence.", "feel": "calm", "different": "the order", "risk": "none", "music_from": at, **more}
    a = [shot(1, 0, 4, "a.mp4", 0, 3), shot(2, 4, 8, "b.mp4", 0, 3)]
    a[1]["transition_in"] = {"kind": "dissolve", "length": .5}
    b = [{"id": "s01", "t0": 0, "t1": 4, "graphic": "a door drawn in one line"}, {"id": "s02", "t0": 4, "t1": 8, "text": {"text": "Go.", "typed": True}}]
    c = [{"id": "s01", "t0": 0, "t1": 8, "image": "directions/key.png"}]
    (root / "directions").mkdir(exist_ok=True)
    ff("-f", "lavfi", "-i", "color=0xC04020:s=800x800", "-frames:v", 1, root / "directions/key.png")
    ff("-f", "lavfi", "-i", "sine=300:d=2", "-af", "volume=4", root / "directions/mix.wav")
    book = {"directions": [d("A", 0, shots=a), d("B", 1, shots=b), d("C", 0, shots=c, sound="directions/mix.wav", look={"saturation": 0})]}
    (root / "directions/directions.json").write_text(json.dumps(book))
    return book


def test_the_client_chooses_between_films_before_one_is_written(project, monkeypatch):
    cv2 = pytest.importorskip("cv2")
    monkeypatch.setattr(studio, "measuring", lambda extra=None: sys.executable)
    book = three(project)
    r = cli("check", project, "screenplay")
    assert "has not approved the current directions" in r.stdout
    assert "sketch is missing" in cli("check", project, "directions").stdout
    monkeypatch.chdir(project.parent)
    studio.cmd_sketch(SimpleNamespace(project=project.name, ids=[]))
    r = cli("check", project, "directions")
    assert r.returncode == 0, r.stdout
    assert abs(studio.duration(project / "directions/directions.mp4") - 33) < .3 and (project / "directions/compare.jpg").is_file()

    def middle(name, t):
        cap = cv2.VideoCapture(str(project / f"directions/{name}.mp4"))
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * 30))
        return cap.read()[1]
    assert middle("A", 2).std() > 30 and middle("B", 2).max() > 80 and middle("B", 6).max() > 150          # footage, a described frame, typed words
    f = middle("C", 4)[200:300, 400:500].reshape(-1, 3).mean(0)
    assert 20 < f[0] < f[1] < f[2] and f[2] > 120                                                                  # a drawn key frame keeps its colour and fills the frame

    r = cli("gate", project, "directions", "approve", "--by", "client")
    assert r.returncode == 1 and "--pick" in r.stderr
    assert cli("gate", project, "directions", "approve", "--by", "client", "--pick", "Z").returncode == 1
    r = cli("gate", project, "directions", "approve", "--by", "client", "--pick", "A+C", "--note", "A in the colours of C")
    assert r.returncode == 0, r.stderr
    assert cli("check", project, "screenplay").returncode == 0
    assert "approved by client: A+C" in cli("status", project).stdout
    book["directions"][0]["title"] = "Another"
    (project / "directions/directions.json").write_text(json.dumps(book))
    assert cli("check", project, "screenplay").returncode == 1


def test_directions_that_are_no_choice_are_sent_back(project):
    book = three(project)
    book["directions"] = [book["directions"][0], dict(book["directions"][0], id="B", risk="")]
    (project / "directions/directions.json").write_text(json.dumps(book))
    out = cli("check", project, "directions").stdout
    assert "at least three" in out and "direction B: say its risk" in out and "really two films" in out


def test_every_word_of_the_client_is_taken_up():
    book = {"said": "Love the opening. The middle drags, and it's too dark at 0:42!\nMusic louder please", "notes": [
        {"said": "The middle drags"}, {"said": "too dark at 0:42"}]}
    left, foreign = studio.rounds.unanswered(book)
    assert left == ["love the opening", "music louder please"] and not foreign
    book["notes"] += [{"said": "love the opening"}, {"said": "Music louder"}, {"said": "add a sunset"}]
    assert studio.rounds.unanswered(book) == ([], ["add a sunset"])


def test_a_round_shows_what_changed_and_what_was_not_asked_for(project, monkeypatch):
    pytest.importorskip("cv2")
    monkeypatch.setattr(studio, "measuring", lambda extra=None: sys.executable)
    cli("gate", project, "screenplay", "approve", "--by", "client")
    cut = {"shots": [shot(k + 1, k * 2, k * 2 + 2, "a.mp4", 0, 1) for k in range(4)]}
    film, plan = project / "edit/rough.mp4", project / "edit/rough.json"

    def make(colours, volume=.2):
        ff(*[x for c in colours for x in ("-f", "lavfi", "-i", f"color={c}:s=640x360:r=30:d=2")], "-f", "lavfi", "-i", f"sine=300:d=8,volume={volume}",
           "-filter_complex", "[0][1][2][3]concat=n=4", "-pix_fmt", "yuv420p", film)
    make(["red", "green", "blue", "gray"])
    plan.write_text(json.dumps(cut))
    assert "own words" in cli("gate", project, "rough", "changes", "--by", "client").stderr
    r = cli("gate", project, "rough", "changes", "--by", "client", "--note", "The green one is ugly. I love the blue")
    assert r.returncode == 0 and "round-1/round.json" in r.stdout, r.stderr
    cli("gate", project, "rough", "changes", "--by", "client", "--note", "and make it louder")                 # said later, about the same film
    path = project / "client/round-1/round.json"
    book = json.loads(path.read_text())
    assert "louder" in book["said"] and not (project / "client/round-2").exists()
    errors = []
    studio.rounds.check(project, "rough", errors, [])
    assert any("no note takes it up" in e for e in errors)
    book["notes"] = [{"said": "The green one is ugly", "kind": "picture", "shots": ["s2"], "done": "it is orange now"},
                     {"said": "I love the blue", "kind": "keep", "shots": ["s3"]}, {"said": "make it louder", "kind": "sound", "done": "6 dB more"}]
    book["notes"][0]["shots"] = ["s99"]
    path.write_text(json.dumps(book))
    studio.rounds.check(project, "rough", errors, [])
    assert any("no such shot" in e for e in errors)
    book["notes"][0]["shots"] = ["s2"]
    path.write_text(json.dumps(book))
    make(["red", "orange", "blue", "white"])
    studio.cmd_changes(SimpleNamespace(project=project))
    errors, notes = [], []
    studio.rounds.check(project, "rough", errors, notes)
    assert not errors
    assert any("s4 changed without being asked for" in n for n in notes) and any("the sound is as before" in n for n in notes)
    assert not any("s2" in n or "s3" in n for n in notes if "LOOK" in n)
    assert studio.duration(project / "client/round-1/compare.mp4") > 3
    make(["red", "orange", "yellow", "gray"], .6)
    errors = []
    studio.rounds.check(project, "rough", errors, [])
    assert any("not compared yet" in e for e in errors)
    studio.cmd_changes(SimpleNamespace(project=project))
    notes = []
    studio.rounds.check(project, "rough", [], notes)
    assert any("wanted them to stay" in n for n in notes) and not any("sound" in n for n in notes)
    cli("gate", project, "rough", "changes", "--by", "client", "--note", "give me the blue back")                # an answer to the new film
    assert (project / "client/round-2/round.json").is_file() and json.loads(path.read_text())["closed"]


def test_a_film_that_is_wrong_as_a_whole_is_not_mended_in_the_edit(project):
    cli("gate", project, "rough", "changes", "--by", "client", "--note", "this is not what I see")
    path = project / "client/round-1/round.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | {"notes": [{"said": "this is not what I see", "kind": "whole"}]}))
    assert "go back to the directions" in cli("check", project, "rough").stdout


def test_a_changed_shot_redoes_only_its_own_stretch(tmp_path):
    pytest.importorskip("cv2")
    shots = [{"id": f"s{k:02d}", "t0": k * 6, "t1": k * 6 + 6, "graphic": "black"} for k in range(4)]
    env = film_project(tmp_path, {}, shots)
    film = tmp_path / "edit/src/film.json"
    film.write_text(json.dumps(json.loads(film.read_text()) | {"length": 24}))
    code = """
import json, render
print(json.dumps([[j[1] // 30, render.mark(j)] for j in render.segments()]))
"""
    old = kit(tmp_path, env, code)
    shots[2]["graphic"] = "white"
    (tmp_path / "edit/src/cuts.json").write_text(json.dumps({"shots": shots}))
    new = kit(tmp_path, env, code)
    assert [a[0] for a, b in zip(old, new) if a != b] == [12, 16] and len(new) == 6


def test_the_music_is_back_at_once_where_the_film_turns(tmp_path):
    pytest.importorskip("scipy"), pytest.importorskip("soundfile")
    env = film_project(tmp_path, {}, [])
    out = kit(tmp_path, env, """
import json, mix
lines = [{"film": [["a", 1, 2]]}, {"film": [["b", 5, 6]]}]
at = lambda v, t: float(v[int(t * mix.SR), 0])
soft, open_ = mix.speaking(lines, 8 * mix.SR), mix.speaking(lines, 8 * mix.SR, [2.02])
print(json.dumps([[at(v, t) for t in (1.9, 2.0, 2.05, 3.5, 5.5)] for v in (soft, open_)]))
""")
    assert out[0][2] > .9 and out[1] == [1, 1, 0, 0, 1]
