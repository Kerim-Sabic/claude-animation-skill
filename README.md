# claude-animation-skill

A [Claude Code](https://docs.claude.com/en/docs/claude-code) skill that makes animated videos better by **measuring
instead of guessing**.

You give Claude a target: a reference clip, an approved earlier render, or the last round of your own video. The skill
finds where on screen your render differs most, works out why (colour, placement, blur, outline, shading, layout), and
fixes one thing at a time. It keeps a change only when a full render proves it is closer. Then it builds a side-by-side
video so you can judge the result yourself.

It also checks a **finished film before you post it**: is the file sound and loud enough, are there weird colours, murky
seconds or empty shots, does any character break for a frame or two, how far is the film from the look you are aiming at,
and can the words be heard over the effects. Then it scores the film on a 100-point card whose pass rule comes from real
retention data: the opening decides.

It came out of about 100 rounds of rebuilding short cartoon clips frame for frame, and then a week of making and publishing
animated story Shorts every day. Tuning by eye kept producing frames that "looked a bit better" while the real gap barely
moved. This loop is what actually closed it.

**Works with any renderer:** Remotion, Three.js, Blender, After Effects, Unity, Unreal, hand-drawn. Every tool reads
plain video files and stills.

## What's inside

```
skills/animation-quality/
  SKILL.md                      the method Claude follows
  references/
    quality-recipe.md           15 ordered stages from first render to finished quality, with a stop condition each
    finished-film-gate.md       the checks to run on a finished film, pass lines, the frame-by-frame character pass
    scorecard.md                the 100-point card, hard rejects, and why the opening carries the pass rule
    shorts-craft.md             what holds viewers in a vertical animated story Short, each rule with its evidence
    tools.md                    every tool: options, output, how to read it
    lessons.md                  the traps those rounds ran into, by topic
    comparison-video.md         the review package (videos, close-ups, short README)
  scripts/
    diffmap.py                  where is the difference, region by region; KEEP / REVERT against a baseline
    error_split.py              is a region's difference colour, placement, blur or missing detail?
    register.py                 where does our character sit and how big is it, part by part, vs the reference?
    set_register.py             is the background off because of the camera or the layout?
    head_profile.py             how is a face shaded: lit core, shade plateau, terminator, light direction
    outline_profile.py          outline width and ink colour by side; thick / thin ratio
    edge_profile.py             edge softness (blur, depth of field), PASS / FAIL against the reference
    limb_track.py               legs, arms and poles: position, width, colour per frame
    colour_solve.py             input colours that render closest to the reference, through your own light and grade
    crops.py                    labelled close-up sheets
    panel_video.py              side-by-side videos with labels and one audio track per panel
    measurelib.py               shared helpers
    -- finished-film checks --
    qa_video.py                 every frame and the sound: black, frozen, pops, flicker, decode errors, LUFS, true peak
    colour_check.py             neon, colours outside the film's own palette, glow washes, casts, grade jumps
    murk_check.py               seconds that are dark and flat at once
    blank_scan.py               stretches where the picture is nearly empty
    frame_grids.py              every frame in grids, one set per shot, for the frame-by-frame character pass
    look_report.py              one page of PASS / WARN / FAIL against a reference look (darks, places, holds, hit size,
                                depth layers, captions, colour script, frame 0 at feed size)
    pair_sheet.py               reference and ours at full size and at 160 px feed size
    speech_clearance.py         where effects or music sit on the narrator's words (from stems)
    voice_over_bed.py           how loud the bed is under the voice, from a finished mix (optional, heavy)
```

## Install

1. Requirements: Python 3.10+, and `ffmpeg` / `ffprobe` on your PATH.
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-audio.txt   # optional, only for voice_over_bed.py (installs PyTorch)
   ```
2. Copy the skill folder where Claude Code looks for skills:
   - for all your projects: `~/.claude/skills/animation-quality/`
   - for one project: `<your-project>/.claude/skills/animation-quality/`
   ```bash
   git clone https://github.com/Kerim-Sabic/claude-animation-skill.git
   cp -r claude-animation-skill/skills/animation-quality ~/.claude/skills/
   ```
3. Start Claude Code in your animation project and ask in plain words. For example:
   - "Make shot 3 look like ref/shot3.mp4."
   - "Why does this render look cheap next to the reference?"
   - "Did my lighting change help? Compare renders/v6.mp4 with renders/v5.mp4."
   - "Build me a before / after video of the last two renders."
   - "Is final.mp4 ready to post? Check it frame by frame and score it."
   - "Why did this Short lose viewers in the first seconds?"

The tools also work on their own, without Claude:
```bash
python skills/animation-quality/scripts/diffmap.py ref.mp4 ours.mp4 --out diff/base --heat 4
python skills/animation-quality/scripts/panel_video.py --out compare.mp4 REFERENCE=ref.mp4 NOW=ours.mp4
python skills/animation-quality/scripts/colour_check.py final.mp4 --out qa/colour
python skills/animation-quality/scripts/look_report.py final.mp4
```
Every script prints its full usage with `-h`.

## The loop in one screen

1. **Baseline**: render, then `diffmap.py` ranks the screen regions by their share of the difference.
2. **Watch both at normal size** and write down the 3-6 differences a viewer sees first. That list decides "done".
3. **Name the cause** of the top region with a measurement: `error_split.py` first, then the right property tool.
4. **Change one thing behind a knob**, try 2-4 values as stills, score them, look at 1:1 crops.
5. **Full render**: `diffmap.py --baseline` prints KEEP only if the mean went down and no region got worse. A gain you
   can't see at normal size gets reverted anyway.
6. **Show it** with `panel_video.py` and `crops.py`, and repeat.

## Before you post: the gate in one screen

1. **File and sound**: `qa_video.py` (0 open flags, -14 LUFS, true peak -1.5 dBTP or lower).
2. **Picture**: `colour_check.py`, `murk_check.py`, `blank_scan.py`, then `look_report.py` against your reference look.
3. **Characters, every frame**: `frame_grids.py`, and someone opens every grid of every shot with a character.
4. **Words**: `speech_clearance.py` (4 s or less of speech under 8 dB).
5. **Score it**: someone who did not build it uses `scorecard.md`. Pass = 75+, no hard reject, and the opening at 12/15 with
   frame 0 at full marks: an odd object doing its odd act.

## Use it responsibly

- **Reference clips are for study, not copying.** Measure their craft (line weight, shading, light, colour, softness,
  timing) and keep your own characters, designs, text and sound. Keep reference footage, and every frame or crop made
  from it, private. Respect the copyright of whoever made it.
- The numbers rank the work. Your eye decides what is good.
- The Shorts rules are principles measured on real films, including the best-performing channel in one niche. Use them to
  make your own work better; never copy anyone's characters, scripts, titles or voice.

## Licence

MIT. See [LICENSE](LICENSE).
