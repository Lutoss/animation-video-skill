# Review

Read this before the first complete render and before every delivery. The review loop is where a correct film becomes a good one: our own promo videos needed 5 to 11 rounds, almost all because of picture defects, and individual errors survived anyway.

## Three ways of checking find three kinds of errors

| Check | Finds | Does not find |
|---|---|---|
| Automated (page check, final check, balance) | Text outside, overlap, too small or wrong font, too short reading time, idle stretches, content that sits in a corner of a sparse frame for much of the runtime, wrong length, loudness, seams | Whether the picture looks good |
| Looking at images (sheets, strips, crops) | Composition, leftovers, occlusions, contrast, style breaks, shape of a motion | Sense of pace, stutter, sound |
| The running film (only a human) | Stutter, jolts of motion, rhythm, voice, mix, overall effect | |

In other people's projects an element was visible in the browser and in the still and missing in the MP4; a stutter survived all stills and measurements and only showed during playback. Therefore: images for final acceptance come from the finished MP4, and the running film always goes to Lukas.

## A value is a diagnosis

The checks find technical faults: text too small, too short, covered, cut off, too loud, stretches where nothing moves, and films in which many frames are sparse and off-center. They do not say whether the film works. A warning is understood before it is fixed: what in the picture causes it, and what would make the picture better? After the fix compare the sheets before and after, and only then the value. Why: in one film the share of sparse, off-center stills fell from 48 to 5 % because the objects moved toward the middle and the text got an underline; the median occupied area hardly changed, from 38 to 40 % (2026-12-21).

## Three zoom levels when looking

1. **Sheet** (many small images): the shape of the whole. Per shot the start, the middle of the motion, the set state, the end. Questions: does every image have a center of gravity? Do the compositions change, or does one arrangement fill most of the sheet? Does the motif carry through? In a film for something the viewer operates: with the narration imagined away, can you tell what goes in and what comes back?
2. **Strip** (every frame of a moment): every seam from about 0.2 seconds before to 0.2 seconds after, and every key motion. Questions: how many frames does the motion last? Is every in-between frame orderly? Does anything of the old scene remain? Does an edge flash?
3. **Crop** (full resolution): font edges, frame edges, textures, everything that looked suspicious on the sheet.

In addition the sheet at phone width: whatever is unreadable there is too small.

Read every tile against the read of its shot from the storyboard: does the image show what the viewer should understand here? In the field test a ball that was supposed to bounce lay on the floor in every frame; the page check was green, it was only noticed by comparing against the read (2026-12-06).

What the page check does not see (content inside a canvas, errors lasting one frame depending on sampling, color contrast) is in `kit\README.md` under "Checks" and in the report under "Checked by nobody". Green means: the named error classes did not occur at the checked points in time.

Read images one at a time or in small groups. A batch request with many downscaled images led to invented findings.

## What you are looking for

The errors that actually occurred in our own films:

- Layers of the previous scene remain visible after the transition; a strip of the old page at the edge.
- An element covers text or another element; a half-covered word.
- Headings and cards overlap; a label on the wrong object.
- Text sticks to the edge or is cut off, especially after a camera move.
- Three-line wrap where two lines were planned.
- Bright edge or flash on a dark element.
- Text blurred or half there in the middle of fading in, exactly at the moment it is meant to be read.
- Small, low-contrast labels in corners; light dots or lines behind text.
- A single element in an otherwise empty area for several frames.
- A photo that looks like it is from another film.
- A line that ends bluntly or runs through a label.
- A sign that unintentionally looks like a loaded symbol.

Then the list "How to spot generated films" from `motion.md`.

## Recording findings

A finding is one line:

`t=12.4 · right card · title covers chip "Sales" → card 40 px down`

Rank: **P0** wrong or broken (false claim, missing element, unreadable text), **P1** bothers every viewer (overlap, leftover, idle stretch, pronunciation), **P2** polish. P0 and P1 get fixed, P2 depending on effort. No school grades: a number does not say what to change.

After every correction look at the neighbors of the changed spot again: what was moved may now cover something else.

## Fresh eyes

Whoever built it sees what they meant. Therefore, before the film goes to Lukas:

1. **A reviewer without prior knowledge**: a subagent that gets only the storyboard, the narration and the sheets and strips, not the code and not the list of what has already been fixed. Task: findings in the format above, plus the answer to the question what the film says. If the answer does not match the one thought, that is the most important finding. Do not hand the reviewer suspected defects; a reviewer who was told about a seam "found" a click there.
2. **Fact check separately**: on-screen text from the code and the transcript of the finished mix (`sound.py <project> transcript`, text in `out\_build\mix_transcript.json`; the check report says whether it belongs to the current mix) against the source list. In every one of the promo videos this check found claims that went further than the source.
3. **A different model family**: following `agent-orchestration`, Codex reviews what Claude built, and vice versa. It checks code and contract (pure function of time, markers instead of seconds, budget guard) and reads the sheets itself.

Self-reports of agents are not evidence. Every claim of a reviewer is reproduced on the image or the measurement before rebuilding.

## What Lukas checks

The running film with sound goes to Lukas together with a short list: what he should listen to (names with timestamps, per voice the biggest jumps from the voice profile with timestamps, whether the music fits the pace of the picture, mix), what he should see in playback (places where motion was only judged on strips), and which decisions are open. If there are three or more points or images belong to it, everything goes into a response artifact with embedded stills and answer fields.

His answers go into the project with their reasons. Whatever he criticizes about motion or look is entered into this skill as a rule with a one-sentence why.

## Delivery note

Every delivery includes a section with three lists:

- **Measured**: with values (length, format, loudness, peak level, wording of the mix against the script (`sound.py <project> transcript`; only if the check report calls it the transcript of the same `sound.wav`), calibrated pronunciation (where the project measures it; otherwise the names are listening points), voice profile: pace and pitch per take against the median and neighbors of the same voice, per voice, sources, page check).
- **Looked at in images**: which sheets and strips, by whom, with what result.
- **Checked by no one**: sound, whether each voice sounds consistent in itself (the voice profile measures pitch and pace, not the impression), motion in playback, everything that remained open.
