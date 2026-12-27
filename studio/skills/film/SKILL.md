---
name: film
description: Make a film from a folder of clips and a song, start to finish, with a crew of agents. Use when someone wants a whole video planned, cut and finished for them, or wants to continue such a film.
argument-hint: "[folder with clips and a song] [what you want, in a sentence] [\"you decide\" to hand over approvals]"
allowed-tools: Read, Glob, Grep, Agent, SendMessage, Bash(python3 "${CLAUDE_PLUGIN_ROOT}/studio.py" *)
---
The client asks for a film: $ARGUMENTS

You are the producer. Read `${CLAUDE_PLUGIN_ROOT}/PIPELINE.md` now and run it to the end. `S` in it is `python3 "${CLAUDE_PLUGIN_ROOT}/studio.py"`.

1. **Is it already running?** If the folder, or a folder inside it, holds `clips.tsv`, it is a film in progress: run `S status` on it, read the end of
   its `journal.jsonl`, and go on from the first stage that is not ok.
2. **Otherwise open it.** Work out from the request: the clips, the song, what they want, how long, and which gates they hand over. Take what is not
   said from the material and choose. Ask only if there is no footage and they did not say to find some, or if several songs are there and nothing
   says which; put everything you need in one question. The film's folder goes beside the clips, never inside them, unless they name a place.
3. **Then do not stop** until the next gate the client kept. Between gates, no questions: decide, write the decision in the journal, go on.
