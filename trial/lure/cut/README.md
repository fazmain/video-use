# How the film is built

**`rough.json` and `rough.mp4` are the approved rough cut. Do not write to them.** The source here is now that of the finish.

The finish is made in three steps:

    LURE_H=1080 $PY render.py                     # only segments that are missing or changed; joined to film1080.mp4 in the scratch folder
    bash finish.sh                                # out/film.mp4: same pictures, sound encoded, no tool names inside
    $PY make_json.py ../timeline.json             # the list of what is on screen

All code is in `edit/src/`. One setting decides the size of everything: `LURE_H` (540 for the rough cut, 1080 for the finish). The pictures are always made from the original clips, never from the rough cut.

    cd edit/src;  PY=/root/trial/fall-venv/bin/python

    $PY render.py                     # the whole film; renders only segments that are missing or whose code changed
    $PY render.py 88 97               # only the segments that touch 88 to 97 seconds, always again
    $PY render.py --join              # only put the segments and the sound together
    LURE_H=1080 $PY render.py         # the same film at 1920x1080

The 540 film is written to `film540.mp4` in the scratch folder. The 1080 film is written to `film1080.mp4` in the scratch folder, not into the project. Settings: `LURE_OUT` (output file), `LURE_WORKERS` (default 4), `LURE_STEP` (seconds per segment, default 4), `LURE_CACHE` (scratch folder for segments and prepared animals), `LURE_ROOT` (project), `LURE_FONT`.

Each segment is its own process. A new one starts only when there is a core and enough memory for it; one that is killed for memory is tried again.

| file | what it is |
|---|---|
| `s01_surface.py` ... `s12_line.py` | the scenes, in order. Each has `Scene(times)` and `frame(number)` |
| `s06_drop.py` | the squid of the drop; played by scenes 5 and 7. `render.py` does not notice changes in this file (nor in `gold_mask.py` and `lid.py`): render the seconds by hand |
| `gold_mask.py` | outlines of the gold fish, drawn by hand, by the clip's picture number |
| `lid.py`, `lid.npz`, `lid_fit.py` | takes the three marks off the robot's lid; the measured path of the lid; the one-time fit of its shading |
| `strip.py` | every picture between two times, straight from the scenes: `strip.py out.jpg 10 300 88.2 90.6` |
| `core.py` | loading (old interlaced video is repaired here), optical flow, keying, grain, encoder |
| `track_open.py`, `data/open.json` | measured movement of the ice and place of the cable |
| `sound.py` | the song and the ice; writes `sound.wav` in the scratch folder. Delete that file to make it again |
| `make_json.py` | writes the list of shots, from the lists the scenes use, to the file you name |
| `peek.py` | contact sheets without rendering: `peek.py out.jpg 6 420 s10_stare 112.5 113.3 114+5 115:118:9` |
| `stills.py` | single frames: `LURE_H=1080 stills.py ../tests1080 name:s12_line:143.4` |
| `cand.py` | contact sheet of candidate irises |

If you change how an animal is cut out in scene 3 or 4, or a clip in the ring of scene 11, delete its file in the scratch `cache/` folder; those are not rebuilt by themselves.
