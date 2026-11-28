# Lessons: the traps a hundred rounds ran into

Grouped by topic, in the order of `quality-recipe.md`. The numbers are from real rounds and only indicate size.

## Process: where to look and how to decide
- **Start every round with the whole clip at normal size, beside the reference**, and list what a viewer sees first.
  Keep only what a full render shows is better, AND what is visible at normal size: several measurable gains nobody could
  see were reverted; one that read clearly as "warmer, brighter faces" was kept.
- **Measure on the reference's own pixels**, not on annotation boxes or by eye from a crop sheet (annotated feet sat
  15-25 px below the real ones). Read directions (left / right, up / down) from a tool's output, never from a crop.
- **Split the error before touching a knob.** A set band that "looked blurry" split into colour and placement in about
  equal parts, with blur negligible and sharpening worse: that ruled out the depth-of-field knob before any render.
- **Mask the characters before blaming them.** A top "character" row in a close-up was mostly set pixels. For an exact
  character-vs-set split, render one still with the character hidden.
- **Rank variants with the clip metric**, never plain RGB difference: the two ranked every variant of one railing in
  opposite directions. Score every region, not only the whole frame.
- **Test hiding something with a toggle still before deleting it**: the gap may be the layout behind it. Check that a
  knob actually changes pixels before tuning it.
- **Stills can mislead; the full render decides.** A sky that won in stills lost in the video (the video's sky came
  out brighter). A camera change that improved the mean broke a transition.
- **Tag each kept change GENERAL or THIS-CLIP.** General = a reusable rule that helps any video. This-clip = per-frame
  keys and hand values that only fit this reference. The next video starts from the general list only.

## Registration: characters
- **Register a character before testing its shading.** A correct shading model drawn on a head that sat ~20 px off and
  ~10 % short scored WORSE (the shade fell on the reference's lit chin); after registering, the same region dropped by
  about a quarter.
- **Look at the masks before trusting the numbers.** A strict colour test dropped the shaded half of a face and the
  offsets came out 20-40 px wrong.
- **Under a strong grade, anchor on the most saturated garment.** Face and hat colour tests picked up sky under a sunset
  grade; a saturated shirt held.
- **Size before placement.** A figure "in the right place" was 1.2-1.3x too big. Scale about the head so placement stays.
- **Register every frame of a moving character, legs and shadows too.** A walk bob out of phase swung the head offset
  from 0 to ~50 px within 4 frames; a per-frame shift table fixed it. Legs can be far off while the head is fine.
- **Track a character to the last frame it is visible**, through dissolves. "He's slow" turned out to mean "he stops":
  match step timing and stride, not only position.
- **A head can be in the right place while its face is not.** Measure eyes and mouth against the chin; a head pitch can
  move the features without moving the outline.
- **Scaling a head changes more than the head**: the face centre moves and the outline thickens.

## Registration: set and surfaces
- **Register the background per frame too.** A far layer drifted up to ~20 px against the ground over a hold. Tilting
  the whole camera fixed the set and broke the near layers: move the far layer only.
- **A shift search on a repetitive pattern (clapboard, bricks) is not a registration**: offsets disagreed from -60 to
  +80 px. Compare runs of two distinctive colours down a few columns instead.
- **Check where each surface lands before solving its colour.** One building row sat ~130 px off, and the colour solve
  had been averaging colours in the wrong places.
- **A geometry fix can score worse at the old colours and still win after a re-solve.** Fix geometry, re-render the
  toggles, re-solve, then compare.
- **Moving one set piece moves its neighbours' problems**: moving a far row away uncovered sky; moving a wall changed
  what hid the props in front of it.

## Colour solving
- **Solve colours, don't pick them**: through a grade or haze, a light-grey input can render as a dark blue-grey.
- **A muted solve can mean misplaced, not mis-coloured.** The solver pays for misplaced edges by greying thin bright
  surfaces (white trim came out as mud). Fix placement first.
- **Give each distinct surface its own knob** (window casings vs corner boards, sign face vs frame). Hidden default
  colours in your renderer (a default door colour, curtains that mix in the wall colour) are colour sources too: expose
  them.
- **Hold light thin surfaces that land on dark reference pixels**, and bound inputs near today's hue under a strong warm
  light: a bounded solve (about ±56) rendered better than the free one.
- **Predictions run optimistic**: ~0.2 on a sharp set, ~0.6 on a heavy depth-of-field background. Always render and score.
- **Solve frames must cover every camera phase**, and the mask must cover animals, props and effects as well as
  characters.
- **A two-zone flat colour needs no new feature**: copy the geometry in a second colour, fade it in with a soft patch,
  and solve both.

## Sky, light and shadow
- **Measure the sky as a column profile** (colour by screen height). Where the gradient turns pale above the roofs was
  worth about a third of that band's error.
- **A flat sky does not render flat**: glow, haze and grade add a height-dependent veil (+30 red measured on a sunset).
  Fit and invert it per row.
- **A sky change reaches checks far from the sky**: any colour box or edge point with sky behind it.
- **Toggle each shade source before touching the light.** Leftover decoration (shadow strips painted where nothing casts
  them) made a wall far too dark.
- **Check the light's direction before adding shadow casters**: casters lit from the wrong side throw stripes across the
  characters. A soft shadow map turns thin casters into one blurred patch.
- **Line a shadow up before changing its tone**; a corrected shadow can score worse until the ground it uncovers has the
  right colour.

## Sharpness and blur
- **Sharpness comes last**: a sharper set loses until placement and colours are right.
- **Measure background blur against depth.** One cartoon reference's background blur was flat across depths (~8 px edge
  spread, a "layer blur"); ours grew with distance. Capping the maximum blur reproduced it.
- **Sharpen only what the reference has sharp**, over the frames where it is sharp.
- **A blur cap fixes blur, not missing detail.** One set reached an edge-spread ratio of ~1.0 and still looked soft: the
  reference carried more DETAIL (ink on trim edges, regular laps, grain). Count matched edges, not only spreads.
- **Sharpening exposes every wrong small detail** (default colours, frames, letters of the wrong polarity, prop
  textures the blur hid). Fix those first. When the eye and the metric disagree on sharpness (a sign becomes readable),
  the reviewer's eye wins if the cost is small; say so.

## Ink and outline
- **A set line drawn through a character is a post-pass leak** (set ink or edge light), not a draw-order bug. Let the
  character's coverage decide, not a depth tolerance: a character standing 15 cm in front of a door was inside the
  tolerance and the door's outline showed through him.
- **Ragged dark patches plus a seam on a flat board can be two outline ids fighting** on overlapping coplanar pieces.
- **Missing heavy ink on thin parts** (railings) can be a flat dark card behind each part.
- **A part that "reads grey" can be its outline, not its fill.** A thinner line in a lighter ink is much less ink.

## Characters, garments and props
- **"The jacket looks wrong" can mean a whole panel is missing.** Measure the order of panels and lines across a garment
  on reference rows (panel, ink, shirt strip, ink, panel...), not mean box colours. Rules like "the far panel hides past
  a given turn" are assumptions: check them on the reference's turned frames.
- **"Arms inside the silhouette"** in a cartoon reference = arm roots shifted into the torso, angled out, drawn in front.
  Widening the torso lost badly.
- **A part drawn on top can hide another** ("stitch too short" was "arm drawn over the stitch").
- **Check small face extras per shot** (a straw, a cigarette): one was missing in a close-up where it was the boldest
  line in the reference.
- **Measure a hinged prop on every frame before animating it**: a cartoon door "swing" was mostly a darkening plus a
  narrowing from the free edge.
- **Props a character uses belong to the character**: a plate under a pinned hand must not slide with the table.

## Checks and noise
- **Full renders are not perfectly deterministic** (about 0.5-1 level of 8-bit value). Stills nearly are. Never claim a
  gain smaller than the noise; prove a flipped check is noise with a second identical render or 0 px changed in its box.
- **Read a colour check's distribution before chasing it**: a median sitting on a dark / bright balance flips from encode
  noise anywhere in the clip.
- **Check where a check's sample point actually sits**: a "background edge" point sat on a character's jacket edge.
- **Edge checks belong on video frames**: stills and the encoded video of the same frame disagreed by ~0.1 in ratio.
- **One decoder for every number in a comparison.**
- **Write the checks and their tolerances down before you start**, for example: subject box IoU >= 0.85 every frame,
  horizon within 2 % of frame height, region colours within dE 6, luma percentiles (5 / 50 / 95) within ±8, line
  widths within ±15 %, blur widths within ±20 %, cuts, camera moves, captions and sound onsets within ±1 frame. Report a
  check you could not measure as UNSCORED with the reason, never as passed.

## Code and render hygiene
- **If a flaw shows in the video but not in a still of the same frame, look for state carried between frames** (a
  cache keyed on first use, a mask made once). A character resized every frame in a depth-of-field shot smeared because
  its blur mask was stale; stills looked clean because each still starts fresh.
- **Visibility before update**: hide or show an element before drawing it for the frame, or a clip shows an empty quad
  while stills look fine.
- **Code after an inline `//` comment is silently dropped.** One round's probe put a statement there and every still lacked
  that element; the round's conclusions had to be redone. Check edited lines for code to the right of `//`.
- **Never edit source while a batch render runs** if your runner snapshots and restores files.
- **One broken file breaks every render**: typecheck or lint before a long render.
- **Repaint every colour setting in loud tag colours on one still** to find a colour you cannot trace: whatever keeps
  its colour comes from a hard-coded path.
- **When a part moves per frame, list what it covered at rest**: the move can uncover a stripe or a gap.
- **Clean up**: render bundles and probe stills are large; delete only the ones your own run created.

## Judging by eye
- Look at crops at 1:1 or larger, not thumbnails.
- Three columns when you can: REFERENCE | BEFORE | NOW. "Better" means closer to the target, not prettier.
- Say what you saw per frame ("f40: shade now visible on the left cheek; reference still darker under the chin").
- Name what you did NOT look at.

## Finished-film checks: what each automatic check catches and misses

- **Every automatic check needs an intended list, or it fails every good film.** A murkiness check flagged the 20-second black end tail of a long video, which is on purpose. We kept a file of intended flags next to each film, so the checks only fail on real problems. *Why:* a check that fails the correct design teaches people to ignore it.
- **A per-second luma check catches murk, not dark design.** It flags a second as murky when the mean is under 70 and the spread under 40 on a 0-255 scale. It misses a dark frame that is the right mood, so a person still has to look. *Check:* the flagged seconds on the sheet, one by one.
- **A neon or white check with a fixed floor flags everything at 3 frames a second.** On the best-performing channel's films, 13-33 % of samples were flagged; on ours, 7-46 %. The counts did not separate the two sets. *Why:* a saturated but correct yellow hits the neon rule. We kept the check as a lead, and used the per-film median and spread (flag only samples three robust z-scores above the film's own median) for the real decision.
- **Sampled checks miss one-frame events.** At 3 frames a second, a one-frame pop is easy to miss. The scorecard requires a full-rate pass for jitter for this reason. *Check:* run the jitter pass at full rate before you trust a "no pops" line.
- **Calibrate every check on one known-good and one known-bad film before you trust it.** A look report scored the best-performing channel's films at 0.77-0.90 and ours at 0.53-0.73, which is the right order. But its darks rule failed two of the best-performing channel's own films, so the rule is a target, not a law. *Why:* a check that agrees with your prior is not evidence that it works.
- **Calibrate on a deliberate fixture as well.** A card turned 40 degrees was flagged as squeezed by about 25 %. A straight-on control of the same card stayed clean. A test film with one known fault per shot is the fastest way to find a check that never fires.
- **A check that measures against the wrong reference floods the report.** A limb-to-jacket check first measured against the layout's shoulder, and it flagged every frame of a parts character. Measuring against the drawn jacket edge fixed it. *Check:* look at the first 10 frames of a flagged run before you trust the run.
- **A rule about proportions needs tiers.** A 10 % limit flagged almost every close-up. Low (10-15 %), medium (15-22 %) and high (above 22 %) match what a person sees: small ratio drift in a close-up does not read, and a big one does.
- **Tracking stops at the frame edge.** Shape measures on a character that leaves the frame need a rule for when the character is off screen. We counted those frames as not checked, and said so in the report.
- **Proxies have blind spots, and the report must name them.** At 3 fps a cut under a third of a second is not seen. A set re-lit very differently counts twice in a "places" count. A hit-frame measure takes the largest change in a shot, so a fast camera move can pass as the hit. *Why:* a number without its blind spot gets trusted past its range.
- **Calibrate the places count on the same films as the rest.** Our first count used a looser cluster distance and reported 25-40 places on a film with 10. Tightening the cluster to 0.55 brought the counts in line with the measured set changes.
- **A check does not replace the grid.** Frame grids of every frame, with the flagged frames outlined in red, found the broken frames the numbers pointed to. A person still looks at the grids, because the checks cannot see 3D meshes such as hands, and they cannot judge a look.

## Characters on cards

- **Much of the gap to the best-performing channel in the niche is the set and the light, not only the characters.** Its characters are flat cards like ours. Its sets are lit, deep, textured, and different every 3-6 seconds, and its hero prop is often sculpted. *Why:* this moved the effort from redrawing characters to lighting and staging them.
- **Turn a flat card toward the lens, not away from it.** A card turned 40 degrees from the lens measured about 25 % narrower on screen. A card turned about 48 degrees measured a head-to-torso ratio 58 % above the drawing. *Check:* the card's width-to-height ratio on screen against its true ratio, every frame.
- **Measure proportions in the frame, not on the drawing.** A pitched camera or a card turn changes what the head and torso look like, even when the drawing is correct. *Check:* head-to-torso and leg-to-torso ratios in the rendered frame.
- **A limb that jumps in length between two frames is a pop.** A 15 % change between frames is the working limit we use. *Check:* the drawn length of each limb, frame to frame.
- **Stick arms must start at the jacket's anchor.** A join gap of a few pixels at 1080 wide reads as a broken arm when the arm moves. *Check:* the start of each arm against its anchor on the body, in head widths.
- **A limb across a face for two or more frames is a fail.** A one-frame cross can be a pose; two frames read as a mistake. *Check:* the on-screen length of each limb inside the face outline, against 12 % of the face width.
- **Eyes that are too big with heavy lids read as bored.** On the best-performing channel in the niche, the eyes are 3-4 % of the frame width and read at 160 px. Ours were about 8-9 % with heavy lids, and they read flat even when the line was not. *Check:* the 160 px still.
- **Leave room for the prop.** A face at 90 % of the frame width leaves no room for a prop or an overlay. The best-performing channel in the niche keeps close-up heads at 40-85 % of the width, and uses the 85 % only for a joke beat. *Check:* the head box as a share of the frame width.
- **Line weight follows the shot.** The best-performing channel's strokes are 3-4 px in wide shots and 8-14 px in close-ups. A uniform 6-8 px line eats a small character in a wide shot. *Check:* the median dark stroke per shot size.
- **Show the prop at a contact, not the hand on the surface.** The best-performing channel in the niche does not show a 3D hand close to the lens. Our close-up hands were both a clipping risk and an uncanny one. *Check:* at each contact frame, the prop is in frame and the hand is not the subject.
- **A costume is the cast list.** Each role needs one readable mark, and it stays the same in every shot, so a viewer can tell the characters apart at a glance. *Check:* a row of stills of each character, side by side.

## Effects and water

- **An ink silhouette has to test that the object is the visible surface.** Otherwise the ink draws through water. *Why:* the outline is drawn from the object's own shape, so an object that is hidden by water still gets an outline on top of it.
- **Water passing through a hull reads as a notch cut into the hull.** In a test shot, where a crest covered the hull side, the water looked cut out of the hull rather than sitting in front of it. *Fix:* give the water a bow wave and a foam line at the hull. *Check:* the hull edge where the water meets it, at full size.
- **A toon sea reads best as three or four fixed palette tones.** Map each pixel's shading normal against the sun into the tones, and add one white for foam and glints. A test with four tones read as water, and nothing could push it to neon, because no hue was boosted. *Check:* count the distinct sea colours in the frame.
- **Unreal 5.8 can build and render a toon shot from Python, headless.** Scenes, materials, water, sequences, a 9:16 camera and a render queue all ran from the command line. A 1080x1920 frame took about 25 ms of GPU time on a current consumer card. *Why:* a fast, scripted render is a real option for ocean shots.
- **Unreal 5.8's Python API cannot author Niagara effects.** It sets user parameters on an effect that someone built by hand in the editor, but it cannot add or edit emitters or modules. Spray, splashes and foam need an editor pass. *Why:* the parts that sell water are the parts a script cannot write yet.
- **Unreal's headless render still opens a small window.** Offscreen rendering was not tested. *Check:* before you promise a fully windowless pipeline, test the offscreen flag on the target machine.
- **Blender's Python API can script fluid simulation end to end.** It covers liquid with spray and foam particles, an ocean modifier, cell fracture and rigid-body bakes. This is documented in Blender's API, but we have not tested it in our pipeline, so treat it as a candidate until a spike proves it.
- **A frame-filling effect is tested by four numbers on its hit frame.** The share of the frame it covers (35 % or more), the share of near-white pixels (under 1 %), the neon share (no flag), and no murky second around it. *Why:* an effect can look big and still be a white-out or a flat star.
- **A bloom can wash a whole subject to white.** In one lit scene, the share of near-white pixels on the hit frame was 7.2 %. Cutting the warm key light from 40 to 6 and the hemisphere fill from 1.6 to 1.2 brought it to 0.85 %, and the shape came back. *Check:* the near-white share, before and after every light change.
- **Keep a blackout from going empty.** A dark frame with no light in it reads as murk. We put the emergency glow at 75 % on the cut frame, and the dark lifted over the next second. *Check:* the luma of the frames around the cut.
- **A screen-drawn path can cut through a character.** A floor glow drawn over the picture paints over a person standing in it. A glow built into the world, drawn in depth, is hidden by anything standing on it. *Why:* a screen effect has no depth, so it cannot hide behind a body.
- **A blind rating can reverse a ranking.** In one round the same effect was rated strongest of eight, and in another round its close relative rated weakest. The second round was not independent: the rater repeated the first round's wording. *Why:* a re-rating only counts when the rater has not seen the earlier wording.

## Process: builds, scoring and cadence

- **Builders never score their own film.** An independent reviewer scores every rendered film before it goes out. *Why:* a builder checks what they meant to make, and a reviewer checks what is on screen.
- **Make one validated change per cycle.** Log the hypothesis, the film, the number it should move, and what happened. When three films show no move in that number, drop the change. *Why:* if you change everything at once, you cannot say which change helped.
- **Use the strongest available model for visual work.** Our builds on the cheapest model produced mid effects and drawings that a review rated lower than the same brief on a stronger model. This is a team observation, not a measured result, so re-test it when the model changes.
- **Judge a Short at 48 hours, not at the first few hours.** Hits had about 41 % of their final views by day 1.7 and 70-84 % by days 4-7. A film that looks dead at hour 3 can climb after a second audience sees it.
- **The first batch is not the verdict.** Two films read as misses at about 68-69 % stayed-to-watch in the first half-day and climbed to 77-80 % a day later. *Check:* read the number again at 48 hours before you call a film dead.
- **Comments are not a breakout signal.** The hits in one set drew fewer comments per view than the flops. *Why:* comments track argument, and a film that answers its own question draws fewer of them.
- **Fewer, better films.** No channel in the sample with a breakout Short averaged more than about one Short a day. One strong film beats two average ones on the same channel. *Check:* the days between films on your own schedule.
- **Know the stayed-to-watch threshold for your own films.** On our set it sat between 72 % and 77 %: films at 77 % or more got a second push, and films at 72 % or below stalled at the first test. *Why:* the first frame and the first second decide that, so the opening is worth the most effort.
