# Trial: which agent editor should replace video-use?

Four tools get the same clips, song and brief. Checked on 2026-12-27, Linux, CPU only.

| Tool | Driven by | Needs | Your music | Licence |
|---|---|---|---|---|
| HyperFrames | Claude Code / Codex | nothing | beats, downbeats, tempo, sections | Apache-2.0 |
| OpenMontage | Claude Code / Codex | nothing | plays it; its bundled `music-to-video` skill cuts to it | AGPL-3.0 |
| VideoAgent (Light Mode) | its own agent | OpenRouter key | plays it and can listen to it; no beat detection | MIT |
| Crayotter (optional) | its own agents | Alibaba DashScope key | **not supported** | **non-commercial only** |

HyperFrames and OpenMontage have no model that watches video natively here: Claude Code looks at sampled frames.
VideoAgent export is fixed at 1280x720 landscape, 24 fps.

## Run it

Put 5-10 clips in `trial/media/clips/` and one track at `trial/media/song.<ext>` (both git-ignored), then:

```bash
trial/setup.sh
```
```bash
trial/prepare.sh
```

- **HyperFrames:** in `~/trial/runs/hyperframes`, ask the agent to read `~/trial/src/hyperframes/skills/hyperframes/SKILL.md`
  and make the brief, cutting on `~/trial/runs/song.json`. The CLI is `~/trial/hf/node_modules/.bin/hyperframes`.
- **OpenMontage:** open the agent in `~/trial/src/openmontage` (Python: `~/trial/venv-openmontage`) and give it the brief,
  "use only my footage in ~/trial/runs/openmontage/source, no stock, no generated media".
- **VideoAgent / Crayotter:** these upload your clips to the provider and cost money.

```bash
trial/run_keyed.sh videoagent "<brief>"
```

## Brief (identical for all)

> Make a __-second __ (landscape/vertical) video from these clips and this song. Mood: __. Must include: __. Avoid: __.
> Pick the shots and the story yourself. No narration or captions.

## Rules

1. One attempt each, no hints about which shots are good. Then one round of the same feedback to all.
2. Agents may not see each other's output. Watch the results without knowing which tool made them.
3. Record time, cost and every manual rescue. A failed run counts as a result.

## Score (1-5 each)

| | HyperFrames | OpenMontage | VideoAgent | Crayotter |
|---|---|---|---|---|
| Picked the best moments | | | | |
| Has a story or build | | | | |
| Cuts fit the music | | | | |
| Technical quality | | | | |
| Followed feedback | | | | |
| Would you only tweak it? (yes/no) | | | | |

**Decision:** if any tool earns "yes", adopt and improve it. If none does, build only the director layer (footage map +
music map + planning and review agents) on the best parts, and keep an existing renderer.
