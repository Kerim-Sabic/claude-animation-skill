# The 100-point card for a finished Short

A card for scoring a finished vertical animated Short (about 60 s) before it is published. Someone who did not build the
film scores it; a builder never scores its own film. Claude cannot hear, so the sound lines are measurements, not listening.
Motion is judged from 3-fps and 1-fps sheets unless a full-rate pass is run; say which.

**Pass rule:** 75/100 or more, no hard reject, and Opening 12/15 or more with O1 at full marks (8/8).

Why the opening carries the pass rule: on 8 of our published Shorts, scored before we knew which way the line would fall,
Opening alone split the films that kept viewers from the ones that did not (openings of the four that held: 12.5, 13.5, 14,
15; of the four that lost viewers: 3, 5, 7, 8). The totals overlapped (50-69 against 66-90.5): several weaker films were
among the best crafted. On 6 films held out from writing the rule, the opening check called 5 of 6. Small sample: re-test it
on every new film once its retention is known. Craft areas (acting, animation, look, light) did not separate at all; they
stay on the card as a quality bar, not as a forecast.

## How to examine a film

1. Sheets: 0-6 s at 3 fps, 6 s to the end at 1 fps, frame 0 at full size and at 160 px wide (`crops.py`, `pair_sheet.py`).
2. The automatic checks in `finished-film-gate.md` (file sound, colour, murk, empty shots, frame grids, look report, audio).
3. Open every sheet you made. Score from what you saw and write the timestamp next to every deduction.

## Mandatory tests

1. **First-frame test**: frame 0 at full size. What is the one subject, and what odd thing is it doing? Is any text needed to
   get it, apart from a label on the object itself?
2. **Feed test at 160 px**: can you name the subject at 160 px wide? Is a face cut by the frame edge?
3. **Silent test**: read the 0-6 s sheet with captions ignored. Do the act, the reaction and the stakes still read?
4. **Second-by-second audit**: for each second write `t | the one subject | what is new | readable at 160 px? (y/n)`.
   A dead second has nothing new (camera drift alone does not count). A set-up hold is the same place, framing and subject
   for 4 s or more, even if small things move.
5. **Character consistency**: the same character has the same model, colours and costume in every shot.
6. **Continuity**: props, damage and positions carry across cuts.
7. **Technical**: jitter or popping, intersections (CLIP), colours outside the palette (COLOUR), flicker, black or blank
   frames, any image held over 1 s with no change, and the loop seam (picture and sound).

## The card (each check scores 0, half or full)

### 1. Story and payoff: 20
| Check | 0 | half | full |
|---|---|---|---|
| S1 Premise question (5) | no question; a known fact | interesting but familiar to many | a counterintuitive "wait, why?" a non-fan wants answered |
| S2 Mocker and stakes (5) | neither | a mocker's line on screen, or stakes, not both | the mocker's line is performed on screen, and a person has something concrete to lose |
| S3 Payoff (5) | told, not shown | shown, but outside 72-85 % of the runtime, not the biggest shot, or murky | lands at 72-85 %, is the biggest shot, cause and effect read with the sound off |
| S4 Ending (5) | ends on advice, an explainer or an info card (tail over 3 s) | a sting, then an explainer tail of 3 s or less, or a weak last image | a story event or joke, cut on the sting |

### 2. Opening: 15
| Check | 0 | half | full |
|---|---|---|---|
| **O1 Frame-0 question (8)** | a person, a crowd, an ordinary scene or object at rest, or a danger or warning whose lesson viewers already know | a person doing something odd, or an odd object not yet doing anything odd (4) | an odd object doing its odd act, a juxtaposition that asks "why?" (a lighter flaring under a NO SMOKING sign; a toolbox jammed on a pedal; a hydrant spraying a street) |
| O2 160-px read (3) | no single subject at 160 px, or a face cut by the edge at frame 0 | readable but small or busy (1.5) | one subject, clear at 160 px, no face cut |
| O3 Sound and word (2) | neither | one of the two | a sound hit by frame 5 and the first word by frame 10 |
| O4 0-4 s escalation (2) | one image held | 2 distinct images, or the first shot held over 2 s | 3 or more images in 0-4 s, each adding information, the act before the reaction face |

### 3. Character acting: 15
| Check | 0 | half | full |
|---|---|---|---|
| C1 Reaction faces (5) | too small to read | readable, generic | big, specific reactions on the beat |
| C2 Acting on the line (5) | frozen puppets | the face changes, the body stays posed | face and body change on the words; the listener reacts |
| C3 Costume and consistency (5) | can't tell who is who, or the model changes | mostly clear | the costume says the role; the model is identical across shots |

### 4. Animation craft: 15
| Check | 0 | half | full |
|---|---|---|---|
| A1 Body motion (5) | sliding, rigid | posed; little anticipation or follow-through | anticipation, arcs and weight on the key actions |
| A2 Effects (5) | unreadable, or flat starbursts over faces | readable but flat, blobby or murky | water, fire, smoke and debris read and have shape |
| A3 Camera and transitions (5) | jitter, unmotivated moves | static wides, messy dissolves | motivated push-ins and moves, clean transitions |

### 5. Visual identity: 10
| Check | 0 | half | full |
|---|---|---|---|
| V1 Own world (5) | generic | partly generic sets | a world and props unique to this film |
| V2 One look (5) | flat infographic or UI inserts over 6 s in total | inserts of 4-6 s, or in another style | no style break; any explanation is staged in the film's own world |

### 6. Pacing: 10
| Check | 0 | half | full |
|---|---|---|---|
| P1 Live seconds (5) | under 75 % | 75-90 % | 90 % or more of the seconds have something new |
| P2 Set-up holds (5) | 2 or more set-ups held 4 s or more | one | none |

### 7. Light and composition: 5
| Check | 0 | half | full |
|---|---|---|---|
| L1 Light (3) | any murky second in a story beat | dim but separated (1.5) | the subject is lit and separated; no murky seconds |
| L2 Composition (2) | faces cropped by the edge in 3 or more shots | captions over faces, or 1-2 edge crops (1) | subjects inside the safe area; captions clear of faces |

### 8. Sound: 5 (measured, 1 point each)
Mix at -14 ± 1 LUFS · voice over bed in speech 18 dB or more · speech clearance under 5 dB for 1.0 s or less in total · first
sound by frame 5 · no silent tail at the seam (last 150 ms above -45 dB, or a sound that carries into frame 0).

### 9. Technical: 5
T1 no flicker, popping, black or blank frames (2) · T2 no intersections (1) · T3 loop: the last frame flows into frame 0, in
the same place or on the same subject (2; 1 if loose).

## Hard rejects (these override any total)

1. **Unreadable frame 0**: at 160 px there is no single nameable subject (a crowd, a busy wide).
2. **Murky payoff**: any second of the spectacle or payoff that `murk_check.py` flags.
3. **A face cut off**: a speaking or reacting character whose eyes or mouth are cut by the frame edge for 0.5 s or more,
   unless it is a deliberate extreme close-up.
4. **A broken loop**: the film ends on black, a fade, a blank or washed-out frame, an end card, or a sound cut mid-word.

## Most common defects we found (8 films, with timestamps in the original audit)

1. Explainer or info-card tails, often in a flat-diagram style that breaks the look (5 of 8).
2. The same set-up held 4 s or more (6 of 8).
3. Faces cropped by the frame edge, or a caption over a mouth (5 of 8).
4. A silent tail at the loop seam: last 150 ms at -54 to -66 dB (6 of 8).
5. The payoff before 72 % of the runtime (5 of 8).

## Score entry

Film, file, date, examiner, full-rate pass (y/n), each check with timestamps, the second-by-second audit, hard rejects, total,
the opening condition, **PASS / FAIL**, and the 3 fixes that would gain the most points. When the film's retention comes in,
add it next to the score and re-check the opening rule.
