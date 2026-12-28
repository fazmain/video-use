# studio

A film crew of agents for Claude Code. You talk to one of them, the producer, and tell it what you see before you. Give it clips, a song, a voice recording or a script if you
have them. The producer runs the others: they watch everything, measure the music, clean and lay out the voice, write a screenplay, cut a rough version, finish the
film and review it. You choose between three moving sketches of different films, then say yes or no to
the screenplay, the rough cut and the film.
Local open-source tools only; nothing is uploaded.

## Install
In Claude Code:

```
/plugin marketplace add fazmain/video-use
/plugin install studio@video-use
```

It needs ffmpeg and Python 3.10 or newer. The first film installs the other tools in `~/.cache/studio`; the first voice adds a speech recogniser and a noise model (about 1 GB). They
are downloaded once and run on your machine: your recording is never uploaded.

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

## Finding your film, and changing it
Before anything is written you see at least three different films, ten to fifteen seconds each, made from your own clips with music and voice. Pick one, mix two, or send all of them back.
Later, say what you want changed in your own words ("the middle drags, the bridge is lovely, louder at the end"). Every sentence is taken up as a note, only the shots concerned are
made again, and you get the old and the new side by side with an answer to each thing you said. Anything that changed without being asked for is pointed out.

## Colour
Log footage (Sony S-Log3, Panasonic V-Log, Fujifilm F-Log and F-Log2, Nikon N-Log, Canon Log 3, DJI D-Log, Apple Log) and HDR (HLG, PQ) are converted
by the makers' published formulas. The shots of a scene are then balanced to each other, and one look, the director's or your own `.cube`, goes over the
film. You see every shot before and after with the rough cut. Files often do not say that they are log, so tell it your camera. DJI's D-Log M has no
published formula: put DJI's `.cube` in the folder. A film comes out in ordinary colour (SDR, Rec.709), not HDR.

## Subtitles
Give it an `.srt`, or a script to be put on screen when nobody speaks. The words are burnt in and delivered beside the film as `out/film.srt`. The checks
catch lines that go by too fast to read or overlap.

## Your voice
Record a voiceover on a phone, mistakes and all, and hand it over with the clips. The voice agent finds every word, keeps the best take of each line, leaves the stumbles out, takes the
noise away, evens out loudness and tone, lightly corrects the pitch and writes the subtitles. The film is then cut to your pauses, and the music steps back while you speak. A better recording later
takes the place of the first without a new cut. `voice/sound.json` holds the dials (noise, pitch, deeper or higher, livelier or calmer, warm or clear), and
`voice/before-after.wav` lets you hear the difference. Echo and distortion can only partly be repaired.

## What it remembers
Every agent starts fresh, so everything that matters is written down: your words in `BRIEF.md`, decisions in the journal, your taste in `~/.claude/studio/client.md` (on your
own machine; add to it with `studio.py client "..."`), and what earlier films taught in [LESSONS.md](LESSONS.md). A new producer can take over any film with `studio.py status`.

## How it is kept honest
- `studio.py` checks every stage: no footage used twice, cuts on the music, no dangerous flashing, no dark picture on the song's big moments.
- An approval covers the exact files approved. Change them and it is void.
- Hooks log every agent run, refuse changes to your clips and stop the crew from approving its own work.

## What the editor starts from
`studio.py kit PROJECT` puts a small renderer in the project with the approved screenplay already playing, joins included, so there is a whole film to
look at within minutes. The editor then replaces stretches with scenes of its own. It renders in short segments, redoes only what changed, and never
starts more at once than the memory allows.

The production line is described in [PIPELINE.md](PIPELINE.md), and each role in [agents/](agents). They are plain text: other coding agents can follow
them too, without the hooks.
