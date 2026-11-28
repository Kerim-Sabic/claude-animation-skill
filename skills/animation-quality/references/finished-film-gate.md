# The finished-film gate: what to run before anyone publishes

The recipe (`quality-recipe.md`) makes a shot closer to a target. This page is the last step: a finished film, checked end to
end, before it goes out. Automatic checks first (minutes, no reference needed), then a person looks at the frames they point
to, then someone who did not build the film scores it on `scorecard.md`.

Run from the skill folder (or give full paths). `FILM` is the final file exactly as it will be uploaded: same encode, same
audio. Checking a pre-encode render misses what the encoder adds (true-peak overs after AAC, colour range errors).

## 1. Automatic pass (about 5 minutes for a 60 s film)

| Run | Pass line we use | What a failure usually is |
|---|---|---|
| `python scripts/qa_video.py FILM --out qa/` | 0 open flags; -14 ± 1 LUFS; true peak -1.5 dBTP or lower; no silence of 1.5 s or more unless intended | a black or frozen gap from a failed render chunk, a one-frame pop at a splice, a limiter set too hot (set it to about -2.0 dBTP: AAC adds about 0.5 dB) |
| `python scripts/colour_check.py FILM --out colour/` | every flagged range looked at and explained | a neon patch, a glow wash on a face, one shot graded colder than its neighbours, a lilac or green cast from a coloured light |
| `python scripts/murk_check.py FILM` | no murky second in the payoff; none in a story beat | a night shot with no lit subject; a fog or smoke layer over the whole frame |
| `python scripts/blank_scan.py FILM` | every listed stretch looked at | a camera aimed at a wall after a re-frame, a subject culled outside its range, a set that did not load |
| `python scripts/look_report.py FILM [--reference ref.json]` | no FAIL you cannot explain; WARNs looked at | washed-out saturation, no darks, a hit that changes too little of the frame, captions too small, a frame 0 subject too small at 160 px |
| `python scripts/speech_clearance.py --voice voice.wav --bed sfx.wav music.wav ...` | 4.0 s or less of speech under 8 dB | an effect or music swell sitting on a line; duck the effect, don't raise the voice |
| `python scripts/voice_over_bed.py FILM` (optional, heavy) | voice over bed 19-21 dB in speech | the bed too loud (under 17 dB) or the film sounds empty (over 24 dB) |
| loop seam: last 150 ms vs first 150 ms | sound in the last 150 ms (above -45 dB), last frame flows into frame 0 | a fade to silence or black at the end |

For the seam, a quick measurement: `ffmpeg -sseof -0.15 -i FILM -vn -af volumedetect -f null -` (read mean_volume) and
`crops.py --frames 0,LAST LABEL=FILM` to see the last frame beside frame 0.

## 2. The frame-by-frame character pass

Characters break for one or two frames: a hand through a face during a turn, a squeezed card at the edge of a wide lens, a
head that detaches on a cut. Sheets every 10 frames never show them, and neither does watching at speed.

1. `python scripts/frame_grids.py FILM --out grids/` puts every frame into grids, one set per shot.
2. A person (or a reviewer that can see images) opens every grid of every shot with a character and lists each frame where a
   character looks broken, squeezed, stretched, badly proportioned, or passes through something (CLIP).
3. If your engine can report geometry, add an automatic per-frame check and pass its JSON with `--integrity`, so its hits
   are framed in red. Ours checks, per frame and per character: a flat card turned against the camera so it squeezes or
   stretches by more than 8 %; wide-lens stretch near the frame edge; scale outside 0.92-1.08; head-to-torso and
   legs-to-torso proportions on screen against the design (beyond 10 %); parts detached; a limb drawn across the face. Any
   HIGH hit blocks the film. Geometry finds clips the picture hides too, so judge each hit on the frame.
4. Fix every hit, re-render, and run the grids again on the changed shots.

## 3. Defect words (use them the same way in every report)

- **CLIP**: an object, body or limb passing into or through another (a hand through a table, feet in the floor, a card
  through a wall, a prop through a face).
- **COLOUR**: a hue or saturation outside the scene's palette, a neon or oversaturated patch, a colour cast, banding, a glow
  wash, or one shot's grade not matching its neighbours.
- **MURK**: a second that is dark and flat at once (see `murk_check.py`).
- **HOLD**: the same set-up for 4 s or more.
- **CROP**: a face cut by the frame edge, or covered by a caption.

## 4. Then the card

`scorecard.md`: 100 points, hard rejects, and the opening rule. The examiner writes a timestamp next to every deduction and
lists the 3 fixes worth the most points. A film that passes the automatic gate can still fail the card; a film that scores
well on the card can still be held for a CLIP or a hard reject.

## Report honestly

Say what you ran and what it printed, which grids and frames you opened, what you could not check (nobody listened; motion
judged from 3-fps sheets), and what is still open. Never write "passed" for a check you did not run.
