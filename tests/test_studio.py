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
