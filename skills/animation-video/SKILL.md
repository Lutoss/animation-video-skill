---
name: animation-video
description: "Load before building a video or animation as code (HTML/JS scenes rendered frame by frame in headless Chromium, FFmpeg, AI voice, music): explainer, course lesson, short motion clip, promo film. For a new promo film load the skill promo-film instead, if it is installed. Also before revising or reviewing a film built with this kit."
---

# Video and animation as code

Here a film is made as a program: scenes in HTML, CSS, SVG and canvas, rendered frame by frame in headless Chromium, FFmpeg encodes and mixes, plus an AI voice and, as needed, music and generated images. No video model, no editing software. The skill brings the kit (`kit\`), the craft (`references\`) and the lessons from six of our own films and the evaluation of other people's projects (as of 2026-12-06).

The technique was never the problem in our own films. They were weak where nobody measured and nobody looked: motion, rhythm, composition. So for every film: first the idea and the **reads**, then keyframes, then motion, and look after every step.

## First check whether this is the right tool

- A new promo film: skill `promo-film`, if it is installed; it is only an order template, without this kit and these rules. This skill stays the route for promo films when Lukas names it or the film was built with this kit. Why: from one brief for one project two pairs of films were built, each pair by one model, and both times Lukas preferred the film built from the order alone, the second time after this skill had been revised for that reason (2026-12-21 and 2026-12-22). Other kinds of film have not been compared.
- Filmed footage, photorealism or a video model: skill `agent-orchestration`, there the reference on image and video generation.
- Spatial 3D scenes: skill `threejs-3d`; the render contract below applies there just the same.
- An interactive page that stays in the browser and never becomes an MP4: normal frontend, this skill only for `references\motion.md`.

## Two modes

- **One-off** (promo film, explainer, clip of 10 to 90 s): free scenes as code, own imagery, music bed, camera, transitions with an idea. The effort goes into design and the review loop.
- **Series** (course lessons, 2 to 5 min, many episodes): script JSON with fixed scene kinds, voice only. The effort goes into the first episode; its look is approved by Lukas before the second is made (the first, dark course version failed, 2026-11-29).

## The contract

These eight points apply in every film. The kit checks most of them; where it cannot, that is noted.

1. **Every frame is a pure function of time.** `renderFrame(t)` sets the whole state; no state between frames, no CSS animations or transitions, no unseeded randomness, no real-time clock. Why: the sections are rendered in parallel and frames out of order; whatever depends on the previous frame is missing in the MP4, although it was there in the still.
2. **The sound is the clock.** First the finished voice, word timings from it, then every picture event hangs on a **marker** in the narration. In films without a voice the reading text is the clock (header field `no_voice`, the timeline comes from the estimate, pauses stretch the reading time), in pure music films the beat sheet. Second values in scene code are the exception. Why: a new recording shifts everything; with markers the picture moves along.
3. **The film length is computed in exactly one place** (the timeline). Picture, sound and subtitles read it.
4. **Design before volume.** No scene code before a storyboard with reads, no look without a draw and a look trial (if the brief fixes all seven axes: no draw, the look trial shows the brief's look), no full render before checked keyframes, no second episode before the first is approved.
5. **Looking is mandatory, and at the right thing.** Sheets for composition, strips for motion, the finished MP4 for everything that only shows in playback. What only a human can judge (sound, pronunciation of one-off names, sense of pace, stutter) stands as an open point in the delivery and is not reported as checked.
6. **Measure the technique, judge the effect on the film.** The kit measures loudness, wording of the takes and of the finished mix (`sound.py <project> transcript`), reading time, overlap, margins, where the content stands in the frame (`balance`) and how long the finished film stands completely still (`standing_still`); the pronunciation of names that occur several times is measured by a separate script in the project (`references\sound.md`, "Measuring a name"), and without it such a name is a listening point. Whether the film works is judged by looking at it, and in the end by Lukas: a green check or a low warning rate says nothing about that and is never a design goal (`references\review.md`, "A value is a diagnosis"). AI listening and visual reviewers provide hints, never the approval (the same mix got 6.5 and 9.8 out of 10; a reviewer reported fixed defects that did not exist).
7. **Paid work only within the approved budget.** Voice, transcription, music and images run through OpenRouter and are tier 1 per `agent-orchestration`: go from Lukas with amount, stop limit in the script, own cost log per project.
8. **The agent builds the film itself, with the kit.** Storyboard, `look.md`, `script.json`, `scenes.js` (where the film has one) and `style.css` are written by hand, scene by scene, with a look at the sheets after every step. The tooling is `film.py` and what the kit copies into the project. The scene kinds the kit builds from a hand-written `script.json` (series) are the kit. Not part of a film project: a generator of your own that writes scenes or the script, a build script or wrapper of your own around `film.py`, and acceptance, viewing or mix scripts beside the kit's checks. Three things stay free. First, what is part of the film: functions inside `scenes.js` that draw or move something, and an animation library driven as a function of time (`references\render.md`); code that produces scenes or the script from data is a generator, wherever it stands. Second, single commands for looking and for preparing material: an FFmpeg or ffprobe call, a still pulled from the MP4, a generated image remapped to the palette, a version at another loudness. Third, the one measurement that `references\sound.md` names as a separate step in the project: calibrated pronunciation; the transcript of the finished mix is a kit command (`sound.py <project> transcript`), not a script of your own. A gate stays a gate: where the kit has no command for something a gate requires, do it with single commands and say so in the delivery; only what no gate requires may be left out, named as a gap. Another renderer (`references\render.md`, "Other routes") is a different route, decided with the brief and not during the build. A habit or standing rule to script whatever repeats does not apply to building a film. Why: decided by Lukas, 2026-12-21: the agent builds the video itself, not through tools or helper scripts of its own. Not yet compared on films.

## Process

Every phase ends at a gate. Only when it is met does the next one begin; the phases after it do not matter until then.

| Phase | What is made | Gate | Read |
|---|---|---|---|
| 0 Brief | Brief: purpose, audience, the viewer's problem, model films, length, format, language, sources, limits, budget, delivery | Every line of the brief is filled or named as an open question for Lukas | `references\brief.md` |
| 1 Workbench | Project folder from the kit; the template's sample film is built | `film.py render` runs through on this machine, the MP4 exists | `kit\README.md` |
| 2 Idea and script | One thought, three storylines in words, one chosen; storyboard with part and reads per shot; narration | Every shot has its reads with duration; no read overlaps another; every factual claim has its source. One-off that promotes or explains: the storyboard marks hook, problem and turn with their second, and the problem is on screen before the product or the solution is seen or named; without a problem the gate is not met. A film for something the viewer operates also marks the shot that shows it at work, with input and answer quoted (`story.md`, "Show the tool at work"). In a how-to film the problem is where the viewer is stuck, and it comes before the first step instead of before the product (`story.md`, "Building blocks"). A series decides how a lesson opens with its first episode, which Lukas approves; later lessons follow it | `references\story.md` |
| 3 Look and keyframes | One-off that promotes or explains: first the motifs in `look.md` (two or three things from the viewer's world that the film shows as pictures, how each is made, what it costs). Then the look trial from the draw (`film.py look`, three tiles of the same core moment in `look-trial\`), what each candidate does for this film, the choice with its reason (`film.py look --choose 2 --reason agent`), all in `look.md` (if the brief fixes all seven axes: no draw, `look.md` holds the look from the brief axis by axis); `style.css`, imagery, per marker the set state as a static image (the sheets from `preview` show one image per marker) | One-off that promotes or explains: motifs named before the draw, and one of them, the same one, carries the core moment in every tile of the look trial (a series decides its imagery once, with its first episode); the choice justified in `look.md` against the other two and recorded in `look-draw.json` (by the agent or by Lukas; with all axes from the brief instead: no `look-draw.json`, the brief's look axis by axis in `look.md`); no more `template_look` notice; sheets looked at, and no single arrangement fills most of the film without a reason in `look.md` (`picture.md`, "Composition"; a series keeps its scene kinds); page check green; no `balance` warning, or its reason in `look.md` and in `checks.off`; readable at phone width. For a series and for every film for third parties: Lukas has seen the look | `references\picture.md` |
| 4 Sound | Preview with estimated timings, then takes, timeline, mix | Every take word for word equal to the script; voice profile read per voice, outliers re-recorded or noted as a listening point; names that occur several times measured or noted as a listening point for Lukas; music without voices; loudness on target. Film without voice: timeline from the reading text is in place | `references\sound.md` |
| 5 Motion | Scenes on markers, entrances and exits, transitions, camera | Every shot has its strip; every transition has a visible cause; the list "How to spot generated films" is ticked off | `references\motion.md` |
| 6 Review loop | Findings list, corrections, cross-check | No open P0 and P1; fresh eyes and a different model family have reviewed; delivery note written | `references\review.md` |
| 7 Delivery | Master, web version, subtitles, script, sources, costs, report | Final check on the finished MP4 green; open listening and viewing points for Lukas as a list with timestamps | `references\brief.md` |

Before phase 4 nothing costs money. The preview with estimated timings is enough to build script, look and most of the motion; the voice comes when the script is settled.

For learning a new look or a new style, the ten-second test applies: one sentence, three keyframes, fully rendered and looked at, before the whole film is planned.

## What to read when

| Task | File |
|---|---|
| Commands, script format, engine functions, checks and thresholds | `kit\README.md`, `kit\sound\README.md` |
| Clarify the brief (with the viewer's problem and model films), budget, facts and sources, law and AI notice, delivery, assignment for an autonomous run | `references\brief.md` |
| Idea, dramaturgy (hook, problem, turn), showing a tool at work, reads, storyboard, narration | `references\story.md` |
| Motifs, look draw and look trial, color, type, composition and balance, margins, generated images, formats | `references\picture.md` |
| Easing, durations, staggering, transitions, camera, text in motion, typical weaknesses | `references\motion.md` |
| Voice, pronunciation, word timings, music, sound effects, mix | `references\sound.md` |
| Rendering traps, determinism, encoder, third-party frameworks | `references\render.md` |
| Sheets, strips, findings list, cross-check, what only a human can check | `references\review.md` |

## Done means

- The kit's final check is green on the finished MP4, and its report is attached.
- The delivery note separates three things: measured, looked at in images, checked by no one.
- Lukas has a list of the places he has to hear or see in playback, with timestamps. Without it the film is built but not approved.
- Nothing is published or sent; Lukas decides that.
