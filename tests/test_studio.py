import importlib.util
import json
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
    (p / "music/map.json").write_text(json.dumps({"film_duration": 2, "beats": [0, 1], "bars": [0], "hits": [1], "sections": [{}]}))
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
