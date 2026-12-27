# Trial: which agent editor should replace video-use?

Claude Code or Codex does all the planning, watching and editing. No other AI service and no extra API key.
Two local, open-source toolkits get the same clips, song and brief. Checked on 2026-12-27, Linux, CPU only.

| Toolkit | Your music | Licence |
|---|---|---|
| HyperFrames | measures beats, downbeats, tempo, sections | Apache-2.0 |
| OpenMontage | plays it; its bundled `music-to-video` skill cuts to it | AGPL-3.0 |

What the agents can take in directly:

| | Images | Audio | Video |
|---|---|---|---|
| Claude Code (all current Claude models) | yes | no | no |
| Codex 0.180.0 with GPT-6.3 Astra | yes | yes, per its model list; not tried here | no video tool found |
| Codex with other models | yes | no | no |

So both see video as timestamped frames. Claude Code works from measured music data (`song.json`), not by listening.
HyperFrames' beat detector fails on music with a free tempo: on the Minute Waltz it returned "no steady beat". Give it bar times by hand there.

Dropped: VideoAgent (needs OpenRouter) and Crayotter (needs Alibaba DashScope, takes no music, non-commercial licence).

## Run it

Put 5-10 clips in `trial/media/clips/` and one track at `trial/media/song.<ext>` (both git-ignored), then:

```bash
trial/setup.sh
```
```bash
trial/prepare.sh
```

No footage handy? `trial/everything-spins/fetch.sh` downloads a ready-made set (free clips, Chopin's Minute Waltz) with its own
[brief](everything-spins/BRIEF.md) and [credits](everything-spins/CREDITS.md).

- **HyperFrames:** in `~/trial/runs/hyperframes`, ask the agent to read `~/trial/src/hyperframes/skills/hyperframes/SKILL.md`
  and make the brief, cutting on `~/trial/runs/song.json`. The CLI is `~/trial/hf/node_modules/.bin/hyperframes`.
- **OpenMontage:** open the agent in `~/trial/src/openmontage` (Python: `~/trial/venv-openmontage`) and give it the brief,
  "use only my footage in ~/trial/runs/openmontage/source, no stock, no generated media".

Set no provider keys: OpenMontage has optional paid AI services that stay off without them.

## Brief (identical for all)

> Make a __-second __ (landscape/vertical) video from these clips and this song. Mood: __. Must include: __. Avoid: __.
> Pick the shots and the story yourself. No narration or captions.

## Rules

1. One attempt each, no hints about which shots are good. Then one round of the same feedback to all.
2. Agents may not see each other's output. Watch the results without knowing what made them.
3. Record time, cost and every manual rescue. A failed run counts as a result.

## Score (1-5 each)

| | HyperFrames | OpenMontage |
|---|---|---|
| Picked the best moments | | |
| Has a story or build | | |
| Cuts fit the music | | |
| Technical quality | | |
| Followed feedback | | |
| Would you only tweak it? (yes/no) | | |

**Decision:** if any tool earns "yes", adopt and improve it. If none does, build only the director layer (footage map +
music map + planning and review agents) on the best parts, and keep an existing renderer.

## Second film

[LURE](lure/README.md) was made with the `studio` pipeline that came out of this trial.
