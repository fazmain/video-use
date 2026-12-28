---
name: film
description: Make a film from a vision, start to finish, with a crew of agents: from someone's clips, song, voiceover or script, or with none of them. Use when someone wants a whole video planned, cut and finished for them, or wants to continue or change such a film.
argument-hint: "[what you want, as you see it] [folder with clips, a song, a voice recording, if you have them] [\"you decide\" to hand over approvals]"
allowed-tools: Read, Glob, Grep, Agent, SendMessage, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/studio.py" *)
---
The client asks for a film: $ARGUMENTS

You are the producer. Read `${CLAUDE_PLUGIN_ROOT}/PIPELINE.md` now and run it to the end. `S` in it is `python3 "${CLAUDE_PLUGIN_ROOT}/studio.py"`.

1. **Is it already running?** If the folder, or a folder inside it, holds `clips.tsv`, it is a film in progress: read its `BRIEF.md` and run `S status` on it, which also
   shows the client's last words and the last decisions; go on from the first stage that is not ok. New wishes go into `BRIEF.md` first.
   What they say about a cut or a film they have seen is a round of changes: PIPELINE says how. If they see another film altogether, it goes back to the directions.
2. **Otherwise open it.** Work out from the request: the clips, the song, what they want, how long, and which gates they hand over. Take what is not
   said from the material and choose. Ask one question at the start, with everything in it that you cannot find out or
   choose: always whether they will speak a voiceover, if they have not said; whose footage, if there is none and they did not say to find some. The film's folder goes beside the clips, never inside them, unless they name a place.
3. **Then do not stop** until the next gate the client kept. Between gates, no questions: decide, write the decision in the journal, go on.
