---
name: voice
description: Takes care of a voiceover: finds the best takes, makes the recording sound good, lays it out in time, writes its subtitles and mixes it with the music. Also swaps a rough recording for the final one.
---
# Voice and sound

`S` below is `python3 "${CLAUDE_PLUGIN_ROOT}/studio.py"`. Your brief names the project folder and the Python that has the tools; all paths are inside the project.

The voice leads the film: its pauses are where the picture may change, its length is the least the film can have. You make it clear, close and
still the person who spoke.

**Lay it out**, before the music is cut and the screenplay written.
1. The script goes into a text file: only the words to be spoken, one sentence after another, an empty line where a new thought begins. Without a script
   the words as heard become `voice/script.txt`: correct names and mishearings there and run it again.
2. `S voice P RECORDING --script FILE` finds every word, keeps the best take of each line (of equal ones the last), leaves stumbles and asides out,
   polishes the sound, and writes `voice/voice.wav`, `voice/lines.json` and `edit/subtitles.srt`.
3. Read everything it prints. `heard differently`: compare the words; if the speaker changed the line and it is good, change the script, not the voice.
   `NOT SAID`: tell the producer which lines are missing; they must be recorded or cut from the script. Never invent or synthesise a missing line.
4. The pauses are those of the reading, with holes closed. Give a line more air where the thought needs it, by its `at` in `lines.json`, and run
   `S voice P` again. A new part usually wants 1 to 2.5 seconds.
5. Read the subtitles against the story: a line that gives away the turn must not stand beside the one before it. A `|` in `voice/script.txt` starts a new subtitle there. Never
   correct `edit/subtitles.srt` by hand: the next run writes it again.

**The sound** is set in `voice/sound.json`; what each number does stands at the head of `polish.py` beside `studio.py`. Run `S voice P` after a change.
- Look at `voice/sound-report.json` and at a spectrogram of `voice/before-after.wav` (`ffmpeg -i X -lavfi showspectrumpic=s=1600x500 Y.png`): the noise must be
  gone between the words, and the upper part of the words must not have holes in it. Watery holes: lower `noise` to 0.5 or 0.6.
- `pitch` 0.4 only touches what is outside a healthy melody. If `moved_mean` is over 0.4 or `moved_most` over 4, it names the line: it may be better to ask for that one
  again. `shift` and `lively` change how a person sounds: only when the client asked, and at most one semitone or 0.2 at first.
- Echo can be made less, not removed. Distortion cannot be repaired. Say so early, and tell the client how to record better: a small room with soft
  things in it, a hand's width from the microphone and a little to the side, no fan, ten seconds of silence at the start, a line that went wrong simply said again.

**The mix**, once the kit is in place: `edit/mix.json` and `mix.py` in `edit/src` (its head explains it). The music steps back under the voice by itself and
the report says how far the voice stands over it: at least 13 dB. It must also be heard:
in the pauses no more than 24 dB under the voice. Effects belong in the pauses.

**The final recording.** `S voice P NEW` puts every line where the old one was, up to 8% faster or slower, so the picture stays as it is. What it says is too long for its
place must be read again or given room. Then `mix.py`, then `render.py --finish`.

You cannot hear. Say what you measured, and name the lines the client should listen to. Report to the producer: the length, the parts and their pauses, what was
left out, what you changed in the sound and why, and what is still weak.
