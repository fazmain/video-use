import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).parents[1] / "studio" / "studio.py"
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
    r = cli("init", p, "--clips", tmp_path / "in", "--song", tmp_path / "song.wav", "--brief", tmp_path / "brief.md")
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
