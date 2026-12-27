# Notes after the second review

`out/film.mp4`: form and length as before (4440 pictures, 148.0 s, 351 MB). No clip's times changed, so `timeline.json` is the same. I cannot watch it play: what follows comes from every changed picture in sheets, stills at full size and measurements.

## Client's notes 6, one by one
| note | what is there now |
|---|---|
| 1. Long-armed squid 100.0-104.9 | One smooth push in instead of a slow pull back. Hardly moving until 102, then in on the knot: from 1.95 to about 2.6 times the clip's own size (it ended at 1.7). The knot stays large to the cut. The clip's top edge is outside the frame on every picture, by 3 clip pixels or more. The wide opening picture (100.03-100.4) is half a percent closer and 5% lower in the clip, because the edge was inside it too, unseen in black |
| 2. Shoal 106.4-110.9 | 4.9% closer (the turned clip needs 3.9% to cover the frame). All four corners covered on every picture |
| 3. Squid's tail 88.5-89.15 | The last fifth of the body fades into the dark |
| 4. Glass squid 29.2-29.9 | Its body fades out over its last third, before the clip cuts it |
| 5. Blue jelly, red jelly | Every thread that leaves the clip's picture thins out over about a fifth of the picture's height, each at its own length, so the ends form no line. Both animals carry this wherever they are seen (39.0-46.7). The bells are unchanged |
| 6. Grey fish 85.3-88.4 | The patch has the grey of the skin around it and is 13% darker |

## The search for more edges, over all 4440 pictures
1. By geometry: every scene was played again at half size. For each source picture that is moved, turned or enlarged, its edge was projected onto the screen, and the finished picture was measured across that edge and across lines parallel to it up to 110 pixels inside: is it lit on one side and black on the other? At most five exposures were tested where a picture is made of many.
2. On the finished film: along all four sides, does light stop at one common depth with black outside it? Run on the old film, this finds 103.33-104.87 on its own; on the new one that is gone. It cannot see slanted strips; for those (the shoal) there is the first test. A search for standing upright and level lines found only the cable and the word.

What was marked, and is not a fault: the opening ice (6.7-7.8), the robot's light in the grey fish's pupil, the round inner edges of the iris and the ring of animals (125.5-136.2), and natural outlines (the grey fish, the eel, the cape, the hanging loop at 104.8).
One leftover of this kind, not changed: round the yellow jelly (13.8-16.4) its clip's water leaves a faint box, mostly 1 to 3 of 255 levels of blue where I measured it. I saw it only when the picture was made six times brighter.

## New against old
3632 of 4440 pictures are identical to the last bit. Changed: 29.4-29.95, 38.9-46.75, 85.2-89.16, 100.0-104.9, 106.4-110.9. Another 154 lie in the same encoded segments: after a slight blur no spot in them differs by more than 3.5 of 255 levels. Inside the grey fish's shot only the patch changed.
The check says "final: ok"; its questions about black and still pictures are the same as before, all intended. No flashes.

## Still weak
- At 102.4-103 the lower part of the frame is still dark: the clip has nothing above its edge, so the camera cannot lift the knot to the middle there.

# Notes after the first review

Where this differs from the above, the above is right.

`out/film.mp4`: same length and form as before (1920x1080, 30 pictures a second, 4440 pictures, 148.0 s, H.264 yuv420p, AAC 48 kHz, 351 MB). I cannot watch it play: what follows comes from every affected picture at full size, strips and measurements.

## Client's notes 5, one by one
| note | what is there now |
|---|---|
| 1. Gold strike 90.66-91.20 | Clip pictures 624 to 640, one after the other, cut out whole along outlines drawn by hand for each (`src/gold_mask.py`). Two pictures of a still fish, the curl, the gold flank, then it shoots out left; the last picture shows only the end of the tail. The dark body and tail stay joined, with a dim blue rim of the real water behind them. No added blur. One bright square of the clip's coding on its cheek is softened. My earlier note that the clip holds "only square coding blocks" there was wrong |
| 2. One body | Ribbon and bristled tail are joined on every picture from 25.2 to 26.5: the last fifth of the ribbon is bent so that its tip lies inside the tail. On six pictures its tip was in shadow and green; it has the colour of the rest now. From 25.6 to 25.9 the ribbon whips; there it steps in the clip's own pictures, not in blended ones. All eight joins were then looked at from 13.9 to 33.4. Two more let go and are repaired the same way: the lure's thread and the yellow jelly (14.9-16.3 and 24.0-24.6, there was a gap), and the yellow stalk and the squid (29.2-33.3, the stalk stuck out beside the neck) |
| 3. Robot | The emblem and the two printed marks are gone. The lid was followed picture by picture; each mark is replaced by the lid's own shading from around it, calmed over time, with fine structure from clean lid. Looked at enlarged through the whole shot: no edge, no flicker. The robot in the pupil is a black outline in its clip (A094): no marks on it |
| 4. 114.67 | The black has the shape of this fish's own pupil, an oval with one straight side, drawn by hand |
| 5. 34.35 | The push goes into the eye's real dark pupil. That darkness widens first, soft; the web comes up inside it dim and blurred, and gets its edge and its light as it grows |
| 6. Hook | The tube and the cone it hangs from sink to almost nothing. Each step is about 1.4 times closer than the one before (it was 1.1 to 1.2). The first is wider than before, the last ends where it ended before, not closer. The reviewer asked for a tighter start; with the end fixed, that and bigger jumps exclude each other |
| 7. LURE | Fully lit half a second longer: a quarter earlier, a quarter later. Black from 147.6. Length unchanged |
| 8. White arms | From 88.5 the arms are about a third darker, with their suckers and folds raised and fine grain where the clip is burnt. The same treatment runs on to 90.65, or the arms would change at the cut on 89.906. The broad lower arm holds almost no detail in the clip: it is calmer now, not richer |

## New against old
Both films were compared picture by picture. 3465 of 4440 pictures are identical to the last bit. The changed stretches are 14.90-16.3, 24.0-24.65, 25.2-26.95, 29.15-34.93, 52.4-58.4, 88.50-91.20, 97.20-100.0, 114.63-115.03 and 144.95-147.67. 243 more pictures lie in the same encoded segments and are not bit for bit equal: encoding noise only. After a slight blur no spot in them differs by more than 4 of 255 levels. In the robot shot only the lid's marks changed.

The check says "final: ok". Its black at the end is now 147.57-147.97 and the still word begins at 145.53; both are intended, like the lines answered below.

## Still weak
- The gold fish is enlarged about 2.7 to 3 times from old, coarse video; its flank is nearly burnt out for five pictures.
- The rhythm of the hook's bigger jumps and of the curl needs a human eye in motion.

# Notes on the finish, before the first review

Where this differs from the above, the above is right.

`out/film.mp4`: 1920x1080, 30 pictures a second, 4440 pictures, 148.0 s, H.264 yuv420p, AAC 48 kHz, 351 MB, peak -1.3 dBFS, faststart, no tool names or paths inside. `edit/timeline.json` describes it. I cannot watch it play: what follows comes from full-size stills, strips and measurements.

## Client's notes 4, one by one
| note | what is there now |
|---|---|
| 1. Squid | The three pictures of the burst are kept. From 88.50 the textured part of the clip (25.62 s on, instead of 24.1 s) runs without a gap to 90.65, a little wider, with real suckers, folds and skin. One arm in it is still burnt out from 88.5 to about 89.1 and part of it to 89.8: only its shading is mine. Arms that lost their link to the body are left out |
| 2. Eel | Starts one step closer (the frame shows 0.62 of the clip's width instead of 0.84); steps 2 and 3 are closer as well, step 4 is unchanged. Enlarged 2.4, 2.9, 3.6, 4.5 |
| 3. Gold streak | Five pictures of a sharp fish, then the strike. They are now drawn out along the fish's own path and are gold, not white. It thins out and leaves the frame. The drawing out is mine, the light and the path are the clip's |
| 4. A074 | Left as it is |
| 5. Last shot | Specks of snow removed, encoded finer than the rest. The thread is whole up to the frame edge and dissolves at its foot when the fish goes; before, it had a thin place and a smudge. L moved 14 pixels toward U: the straight gaps are 128, 138 and 141 pixels, which looks even because L is open on the right. The E is at least 130 pixels from the thread |
| 6. Full-size look | 60 or so full pictures looked at, dark ones also brightened three times; every picture compared by computer with its neighbours. Found and repaired: (a) motion blur in the fall showed as separate copies at 29.5 and other kicks, now smooth; (b) the comb jelly's water was full of dark squares, now a plain blue; (c) the rose iris at 119.9 had comb lines of old video; (d) the grouper stood still for one picture at 73.23, and the robot for part of one at 56.57. No banding found: the grain covers it. The teeth on the arms of the knot (110.9-112.4) are the animal's own hooks |

## Answers to the check's lines
| line | intended? |
|---|---|
| black 52.17-52.40 | yes: the end of the throat, the breath before the robot |
| black 81.63-82.03 | yes: the big fish has left; the pupil begins as black |
| black 97.00-97.20 | yes: black after the cape, before the white hook |
| black 136.17-136.40 | yes: the pupil has swallowed the frame; the thread comes out of it |
| black 147.30-147.97 | yes: the end |
| frozen from 136.43 | yes: only a thin thread on black, moving slowly. It does move |
| frozen from 146.07 | yes: the word and the thread hold still to be read, then fade |
| LOOK | the check gave no such line |

## Still weak
- 88.40-88.50: the insides of the white arms are painted shading, for three pictures; one arm stays too white until about 89.1.
- 33.7-34.4 squid's eye, 50-52 last animals of the throat, 134.9-136.2 the ring as it closes: soft at full size.
- 97.2-100.0: the hook is a white shape, not a photograph.
- The rhythm of the drop, the first eel step and the streak need a human eye in motion.

The parts below were written for the rough cut. Where they differ from the above, the above is right.

# Notes on the rough cut, second round

`rough.mp4`: 960x540, 30 pictures a second, 148.0 s, music in place. I cannot watch it play. Everything below comes from still pictures, strips of consecutive frames and measurements, so the rhythm needs a human eye.

## Client's notes 3, one by one
| note | | what is there now |
|---|---|---|
| 1. The drop | met | On 88.406 the eye is torn past the lens and white squid arms (A121, not used before) burst out of its pupil. Mean light goes 49, 93, 132 in two pictures and the arms fill the frame in the third. Pulled closer on 89.156 and 89.531, flung open on 89.906, closer again on 90.281. Dimmest picture until the gold fish: 21. Proof: `tests2/drop_88.2-90.6.jpg`. Two limits. The arms are pure white in the clip, so inside them there is only shading I added; suckers and edges are real. And from 91.2 the eel is, as before, a small animal on black (mean light about 8) |
| 2. Gold fish | met | 0.56 s instead of 1.3 s, starts in mid strike and never hangs. It ends as a gold streak across the frame, enlarged up to 12 times: a streak, not a fish |
| 3. Yellow feeler | met | Both feelers run from the red seed into the squid. Only their solid part is used, stretched to the old length and drawn together at the end. `tests2/feelers_28.4-32.2.jpg` |
| 4. Irises | met | 18 instead of 23 before the ring, 5 instead of 7 under it. Out: the second A012 and A046, three of A074, two of A080, A009, and A040 and A089 under the ring. In: two unused clips, A002 and A097, and A117. A074 is one long dive and still gives five irises, each of another place and colour (violet, yellow and red, blue, red and white, grey under the ring). If the clip itself counts, those are the ones to look at |
| 5. Irises grow | met | From the size of the last stare at 118.4 to 2.6 times that at 125.5, with a small push on each new iris. It touches the top and bottom of the frame at about 122.5 and covers the corners at the end; then it snaps back. `tests2/irises_118.4-125.7.jpg` |
| 6. Ring | met | Teal, navy and green water keyed to black round A106, A034, A041 and A053. Looked at 128.0, 130.4, 133.5, 135.0 and 135.4, brightened |
| 7. Stare 6 | met | Swapped: A113 is out, the red octopus A070 is in. Enlarged 3.0 times instead of 4.3 |
| 8. Squid's eye | met | A fifth wider (closeness 2.6 instead of 3.27; the frame shows 1.26 times as much). Still soft |
| 9. Cape | met | Softer mask, and the last step ends wider (0.31 of the picture instead of 0.26) |
| 10. Hook | met | No colour left in it. The sleeve is white; last step kept |

"Met" is my own reading of stills and strips. I have not seen it play.

## Departures from the screenplay
| where | screenplay | what is there now, and why |
|---|---|---|
| 6.0-7.9 | the ice line widens into the gap | the two halves of the real ice slide apart and the gap is found underneath. No cut and no dissolve |
| 10.4-12.7 | four pieces of the cable time-lapse | same four, in-points moved by up to 0.65 s to keep crane lettering out. Each photograph is held for two frames |
| 12.8-13.2 | cut from cable to thread | the cable thins, turns blue, bends and is the thread |
| 13.2-34.4 | camera places in the fall | a wide view added at 29.2; closest views pulled back; the silver tail (24.7-26.2) is passed wide and fast; more time on the red seed and the squid. The camera now leaves each place from where it really stood; before, it jumped back for one frame on every kick |
| 34.4-52.4 | animals open at the centre | the flesh tears along each animal's own arms and ribs. Nothing is punched out |
| 79.6-81.9 | the fish leaves | in the clip a fin is still in frame when the end card arrives, so the frame slides off the fish |
| 81.9-88.4 | halibut from 14.8 s | from 14.30 s, so that the last beat before the drop is still |
| 88.4-90.7 | the halibut bolts, black, gold fish | squid arms out of the pupil, see note 1 |
| 90.7-91.2 | gold fish from 20.25 / 21.0 s | one cut, from 20.96 s |
| 97.2-100.0 | hook, four steps | the last step stops wider; white only |
| 110.9-112.4 | the knot | the sponge the arms grip is dark as well as the water. The frame pushes in until the centre fills it |
| 118.4-130.4 | 37 irises | 23, growing. See notes 4 and 5 above |
| 125.5-136.4 | ring of 26 animals | two replaced: A008 (cut off by its picture edge) by A089, A066 (blurred) by A042 |
| 131.9-136.4 | pupil closes | one jump closer on every beat; the black passes the corners at 136.17 |
| 136.4-148.0 | two takes of A098, change at 143 | one take at a quarter speed. The second take sits differently and the change would have shown |

## Client's earlier notes
1. **Joins and openings**: done. Judge at full size in `tests1080/`.
2. **Irises**: replaced by notes 4 and 5 above. Grey smoke, cream ring and blue-and-red ring stay out; joints are dissolved.
3. **Silver tail**: done, enlarged 1.4 to 1.8 times until 26.2, then 3.0 as the camera moves on.
4. **Knot**: partly. The water is black. A little brown sponge texture is left, dim, so the knot has something to hold.
5. **Colour**: as asked. The hunt climbs from violet to red to white, which the client has now approved.
6. **Sound**: done. Ice from A005 at 44.27 s, placed so a creak falls on the crack at 1.42; about -31 dB, gone by 10.4. The song is untouched except 0.4 dB lower, to keep the peak under -1 dBFS.
7. **Flashing**: no second has more than three flashes over a quarter of the picture, at either size. The first version of the new drop did; its light now rises once and falls, and the shake is slow. Please keep it that way. Biggest changes: 88.4, 97.0, 112.4, 118.4, 124.4, 125.5. Red covers 61% of the frame for a moment at 34.9 (inside the squid's eye) and about 40% at 96.9.
8. **Last shot**: every picture is averaged with its neighbours along optical flow, which removes coding noise; a third of the usual grain. Enlarged 1.6 times at rest, the cleanest picture in the film, but 3.2 times while only the thread is seen.

## How much each source is enlarged at 1920
Over about 4 is soft. "Moving" means it is only seen that large during a move.

| shot | clip | enlarged |
|---|---|---|
| ice, gap | A005 | 2.0-2.7 |
| cable | A045 | 1.7-1.8 |
| lure and thread, 14.9 | A098 | 5.9 for 0.75 s (thread only), otherwise 2.4-3.7 |
| yellow seed | A004 | 1.5-3.6 |
| blue ribbon | A101 | 1.7-3.7 |
| white and teal | A027 | 2.2-4.6 |
| flower column | A079 | 1.7-3.8 |
| silver tail | A023, A024 | 1.4-1.8; 3.0 at 26.2 |
| red seed | A123 | 1.3-3.5 |
| squid | A099 | 2.4-5.2; 5.2-5.9 at 33.7-34.4 |
| throat: web, gold, blue bell | A043, A126, A013 | up to 3.2, 3.0, 2.5 |
| throat: red bell | A013 | up to 2.7 |
| **throat: last two** | A048, A039 | up to **5.1 and 5.5** just before they pass the lens |
| robot; comb jelly; big fish | A115; A059; A091 | 1.6; 1.3; 1.0 |
| pupil | A104 | 1.5 at rest, 20 at the very start when only black and a rim are seen |
| robot in the pupil | A094 | 3 at 82.2, falling |
| the drop | A121 | up to 3.7 after the burst |
| gold fish | A129 | up to about 4 |
| eel, four steps | A090 | 2.4, 2.9, 3.6, **4.5** |
| cape, four steps | A100 | 2.3, 3.1, 4.2, 4.9 for 0.4 s |
| hook, four steps | A088 | 3.8, 5.2, 6.1, **7.0**: works as a white shape on black, not as a photograph |
| one line; shoals | A017; A068; A006 | 1.5 then 2.0; 2.0; 2.8 |
| knot | A095 | 1.7 to 3.8 |
| stare | A109, A116, A073, A075, A057, A070, A049, A067, A069 | 3.2, 3.4, 3.5, 3.9, 3.1, 3.0, 3.1, **4.4**, 2.3 |
| irises | all | up to about 2.6 times more than last round at the end of the growth; the 1920 sources are placed last. A056 (124.1) is the most stretched |
| ring | 26 clips | 0.3-2.9 with the whole ring in view (A125 most, then A018 1.7). The two looks from inside (2.2 closer) take A125 to 6 and A018 to 3.5. **In the last two beats, 134.9-136.2, the camera is 2.7 to 9.4 closer and everything is soft**; the pupil fills the middle by then |
| last shot | A098 | 3.2 on the thread, 1.6 at rest |

Real 1920x1080 frames of the risky places are in `tests1080/`.

## Checks
Frame count 4440. Song at zero lag against `music/song.wav`. Peak -1.3 dBFS, -15.1 LUFS. All cells of the irises and all clips tested for hard cuts, titles and logos inside the used part; irises were changed because of it (cartoon hearts, titles, a hidden cut). Thirty of the clips are really interlaced video inside a normal file; they are repaired on loading.
Black on purpose: 52.17-52.40, 81.63-82.03, 97.00-97.20, 136.17-136.40, from 147.30.

## Known weak places
- 33.7-34.4: squid's eye soft at full size.
- A104 is dark by choice; on a dim screen the skin around the pupil may be lost.

## Time for the 1920x1080 film (measured)
This round only the changed segments were rendered: 21.6-37.9, 85.7-101.2, 115.4-118.4 and 118.4-136.4. The rest are last round's files. About 12 minutes at 1920x1080. For the whole film, from last round:
The whole film was rendered once at 1920x1080: 1909 s, about 32 minutes, 37 segments, none failed, 341 MB. I ran small jobs beside it for part of that time, so alone it may be a little faster. The throat (34.3-52.4) is by far the heaviest, 3 to 9 s a picture; memory allows three of its segments side by side. The stills in `tests1080/` are frames of that render; the film itself lies in the scratch folder and is not a finish.

## Sound under the opening
For the first five seconds the song itself is almost silent (-64 to -34 dB), so the ice at about -31 to -33 dB is what is heard. By 9 s the song is well above it.

## Running it beside other jobs
At 12:20 UTC the machine ran out of memory while I was rendering, and the kernel killed three idle `climax.py` processes (1607-1609) that were not mine. My load was very probably the cause. The test films they had made are intact. `render.py` now looks at the free memory when it starts, but does not look again while it runs.
