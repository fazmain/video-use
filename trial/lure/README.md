# LURE: the first film made by the `studio` pipeline

2:28, 1920x1080. A line is lowered into the dark; everything we meet on the way down is hanging on it. 47 shots, 83 clips,
93% of cuts on the music. Agents found the clips and the song, wrote the screenplay and cut the film. Claude stood in for the
client at every gate, because the real client asked for a surprise.

This is the whole record except the video and the song: start with [JOURNAL.md](JOURNAL.md).

| | |
|---|---|
| [BRIEF.md](BRIEF.md) | what was asked |
| [screenplay/](screenplay/SCREENPLAY.md) | the approved screenplay, its shot list and board |
| [client/](client/) | the client's notes, round by round |
| [edit/](edit/) | the final cut list, the editor's notes and the code that drew it |
| [review/](review/) | three reviews, each by a new reviewer: changes, changes, pass |
| [music/](music/) | the measured music map |
| [clips.tsv](clips.tsv) | where every clip came from |
| [CREDITS.txt](CREDITS.txt) | credit that must go with the film |

`edit/src` has paths of the machine it ran on; it is here to read, not to run. New films use `studio/kit`.

What it taught is built into the plugin: every-frame sheets, checks for faded drops, look-alikes and a source's own edge
showing, memory limits, and a quick `status`.

Not tested by this run: whether the pipeline can do it without steering. The producer here was also its author.
