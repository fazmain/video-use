# studio

A film crew of agents for Claude Code. You give it a folder of clips, a song and a sentence. It watches everything, measures the music, writes a
screenplay, cuts a rough version, finishes the film and has it reviewed. You say yes or no three times: screenplay, rough cut, film.
Local open-source tools only; nothing is uploaded.

## Install
In Claude Code:

```
/plugin marketplace add fazmain/video-use
/plugin install studio@video-use
```

It needs ffmpeg and Python 3.10 or newer. The first film installs the other tools in `~/.cache/studio`.

## Make a film

```
/studio:film ~/Videos/iceland two minutes, quiet and huge, no words on screen
```

- **The folder** holds the clips and one song. Subtitles, transcripts and notes in it are read too.
- **No clips or music?** Say so ("find the footage yourself, surprise me") and a scout looks for public-domain and freely licensed material.
- **Want fewer questions?** Say which approvals you give away: "you decide the screenplay and the rough cut". A stand-in client judges those.
- **Stopped halfway?** Run `/studio:film` on the same folder and it goes on from there.

Everything lands in one project folder: the film in `out/film.mp4`, the plan in `screenplay/`, and the whole production, with every decision,
check, cost and mistake, in `JOURNAL.md`.

## How it is kept honest
- `studio.py` checks every stage: no footage used twice, cuts on the music, no dangerous flashing, no dark picture on the song's big moments.
- An approval covers the exact files approved. Change them and it is void.
- Hooks log every agent run, refuse changes to your clips and stop the crew from approving its own work.

## What the editor starts from
`studio.py kit PROJECT` puts a small renderer in the project with the approved screenplay already playing as plain cuts, so there is a whole film to
look at within minutes. The editor then replaces stretches with scenes of its own. It renders in short segments, redoes only what changed, and never
starts more at once than the memory allows.

The production line is described in [PIPELINE.md](PIPELINE.md), and each role in [agents/](agents). They are plain text: other coding agents can follow
them too, without the hooks.
