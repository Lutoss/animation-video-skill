# animation-video kit: picture part

Explainer films as code: every frame is a pure function of the time t, rendered in Chromium (Playwright 1.61.0) and passed as PNG to ffmpeg (libx264). The sound part (`sound\`, own section in `sound\README.md`) delivers timeline and mix; the picture part only reads `timeline.json` or `out\_build\timeline_preview.json` and `out\_build\sound.wav`.

Projects from before 2026-12-13 keep their German copy of the tools (`werkzeug\`); there is no translation layer.

Requirements: Python 3.12 or 3.14 (standard library only), Node 22 with npm, ffmpeg and ffprobe in the PATH. Always `python -X utf8`. Chromium for Playwright once per machine: `npx playwright install chromium` in `tools\render` (if it is missing, `film.py` aborts with exactly this command).

## Commands

| Command | Cost | does |
|---|---|---|
| `python -X utf8 kit\film.py new <target folder> [--series] [--no-npm] [--overwrite]` | none | creates the project from `template\` (with `--series` from `template\series\`: example script with the eight series kinds, `style.css`, no `scenes.js`), copies `film.py`, `render\`, `sound\`, `look\`, `template\` to `tools\`, runs `npm install` there. Before the first write it checks the target: if one of the project files or any file under `tools\` is there, it copies nothing and names the first one found. To update the tools in an existing project: `--overwrite` replaces the files under `tools\` and creates missing project files; existing `script.json`, `scenes.js`, `style.css` stay untouched. A series project is updated with `--series --overwrite`: without `--series` the one-off's `scenes.js` counts as a missing project file, is created and loaded too |
| `python -X utf8 tools\film.py look [--seed N] [--count 3] [--redraw]` | none | look draw (phase 3, no Chromium needed): draws for each candidate one value from each of the eight axes in `look\axes.json`; any two candidates differ in at least five axes, none matches an entry in `look\used.json` in more than three, and `ground`, `type` and `music` take no value of the last two entries there (otherwise draw again; after 20 000 attempts abort with a reason). Without `--seed` the seed comes from the operating system and is printed; the same seed and the same files give the same draw. Writes `look-draw.json` into the project; if one is already there, abort until `--redraw` sets it aside as `look-draw.old-<n>.json` (next free number, never overwritten); `round` counts all draws of the project from these files. More in `references\picture.md` |
| `python -X utf8 tools\film.py look --choose 1,3` | none | choice among the candidates that carry the idea after the look trial: among several the script draws with the seed of the draw (same seed, same choice); a single number needs `--reason single` (only this one carries), `--reason lukas` (Lukas chose) or `--reason agent` (decision after the second draw; allowed only once an earlier draw carries `reason: none`). Writes `choice: {carry, number, drawn, reason}` to `look-draw.json`; an existing choice stays (abort). `--choose none` records `reason: none` and draws again (the old draw becomes `look-draw.old-<n>.json`); if none has carried before in the project, also across a `--redraw`, it aborts, then the agent decides with a reason (`--choose <number> --reason agent`) |
| `python -X utf8 tools\film.py preview` | none | check the script, estimated timeline (`sound.py <project> preview`, new on every run), page check on a grid, sheets, `out\review\report.md` |
| `… check [--page-only]` | none | like preview, but with the best timeline (finished `timeline.json` before preview) and the page check on every frame; if an `out\film.mp4` exists, it is measured (not with `--page-only`, which returns before the measurement and writes no new `final_check.json`; without `out\build.json` only the seams are missing: "Seams not checked"); writes `out\_build\final_check.json` (with voice also `voice_profile`: reference to `voice-profile.json`, `ok`, `evaluable`, count of `warnings` and `notes`; an unreadable voice profile becomes the line "Voice profile not evaluable" and stops nothing) |
| `… render [--parts N] [--anyway]` | none | page check on every frame (red = abort; `--anyway` renders for viewing and still ends with exit 1), parallel rendering in N parts (default: up to 4), MP4 (+ `sound.wav` if the timeline says `"silent": false`), web version, poster, determinism, final check, `build.json`, `out\_build\final_check.json`, report |
| `… sound` | **paid** | `sound.py <project> takes` (budget from `budget_usd`), then `sound.py <project> assemble` |
| `… all` | **paid** | `sound`, then `render` |
| `… strip <t> [duration] [--tile px]` | none | every frame around t (default 0.5 s) as a strip: the view of motion and transitions. Many frames: shorter `duration` or smaller `--tile` (default 300 px width); details with `crop` |
| `… crop <t> <x> <y> [width height]` | none | crop at full resolution around (x, y), default 640×360 |
| `python -X utf8 kit\film.py balance <mp4> [--every <seconds>] [--json <file>.json]` | none | occupied area and centre of gravity of any finished MP4 with the measure and thresholds of the check `balance` (see Checks), on the same frames a project is measured on: frame 0, then one frame every `--every` seconds counted in frames of the file (default 1 s, in a film under 8 s an eighth of its length). Needs only ffmpeg and ffprobe, no project and no browser, so it also measures films that were not built with this kit; it reads the first video stream and refuses a file with a variable frame rate (any time stamp that is off the grid of the base rate by more than the file's own time base rounds away), because it counts frames and their times would be wrong (convert such a file to a constant rate first). `--json` writes the values; the name must end in `.json` and is never the film itself. Exit 0 also with a warning, 1 if the file cannot be read or an option is refused |

Project folder: `--project <folder>` before the command; otherwise the folder above `tools\` (if `script.json` lies there), otherwise the current directory. Paths with spaces work. Exit 0 = good, 1 = check red or abort (one line of reason).

Way of working: `preview` after every change, look at the sheets, for questions of motion `strip`. Only when the preview is green and the sheets are right, `render`.

## Folders

```
<project>\
  script.json   scenes.js   style.css
  look-draw.json   look.md                                  (look draw and drawn choice from film.py look; carries/does not carry per candidate, references\picture.md)
  look-trial\                                               (trial project: tools\film.py new look-trial --no-npm, built with tools\film.py --project look-trial preview)
  assets\images\  assets\fonts\  assets\music\  assets\sfx\
                  (assets\fonts\<family>\: fonts from kit\fonts with OFL.txt, created by new, never overwritten)
  takes\  timeline.json  costs.jsonl                        (sound part)
  out\film.mp4  film_web.mp4  poster.jpg  build.json  film.vtt
  out\review\     sheet_*.png (per scene, several with many keyframes), strip_change*.png (every transition frame by frame),
                  phone_360px_keyframes.png, mp4_stills.png, determinism_t*_diff.png and
                  determinism_t*_region_A_B.png (only on a difference), report.md
  out\_build\     data.js, timeline_preview.json, checks.json, balance.json, balance\ (its stills), final_check.json, determinism.json, part*.mp4, logs
  tools\          copy of kit\ (film.py, render\, sound\, look\, template\, fonts\; node_modules only here)
```

`film.py` moves the automatically created sheets of the previous run to `out\review\_old\` instead of deleting them; `_old` holds exactly one previous version. Strips (`strip_t…`) and crops made by hand stay.

Sheets per scene: first frame (frame 0 for scene 1), per marker in the narration the settled state shortly after it (the marker belongs to the scene of its segment; several markers on the same frame, also with "first frame" or "last frame", share one tile; without markers: "motion" and "settled"), an in-between frame for gaps over 3 s, last frame (the last frame of the film for the last scene); six tiles per sheet. So every beat has a keyframe.

## script.json

Header (everything optional except `segments`):

| Field | Default | Meaning |
|---|---|---|
| `title`, `language` | –, `de` | |
| `width`, `height` | 1920, 1080 | whole even numbers from 64; 1080×1920 and 1080×1080 render as well (the template is laid out for 16:9, see below) |
| `fps` | 30 | whole number from 1 to 120; 29.97 is rejected (picture and sound part compute in whole frames) |
| `lead_in`, `pause`, `lead_out` | sound part | seconds before the first, between and after the segments |
| `voice`, `direction`, `pronunciation`, `budget_usd`, `music` | | sound part |
| `no_voice` | `false` | `true`: film without a voice. `text` is reading text in the picture; `sound.py <project> assemble` builds the timeline from the same estimate as the preview (`source: "reading_text"`, no takes, nothing paid; music and sound effects remain possible). Stretch reading time with `pause_before` |
| `ai_notice` | none | Set only on request (`references\brief.md`, "Law"): text or `{"text": "…", "until": 4}`; frame layer from frame 0. In the series the credits show a notice line only if their field `voice` has a text |
| `series` | off | `true` or `{"header": "Course · Lesson 3"}`: loads the eight scene kinds from `render\series.js` (then `scenes.js` is optional) |
| `poster` | first scene, "settled" | point in time in seconds for `poster.jpg` |
| `checks` | see Checks | override thresholds, disable checks with a reason |

`segments[]`: `id`, `text` (narration and display text, markers `{name}` before a word), `duration` (required with `text: ""` and only effective there; with text the speaking or reading time sets the length), `scene`, `allow_empty`, `allow_still`, plus the fields of the sound part (`tts`, `mood`, `pause_before`). A segment with `scene` starts a scene; one without continues the previous one.

`pause_before` and the scene boundary: the boundary between two scenes lies in the middle of the pause between the last word of the old and the first word of the new scene (`engine.js`, transition window), the transition window centred on it. More `pause_before` is therefore split half and half: +0.4 s lengthen the previous scene by 0.2 s and give the new one 0.2 s more before its first word (measured that way in the trial run). A longer pause always lengthens both sides; if only the previous scene should stand longer, append a silent segment with `duration` to the end of the previous scene.

Reading time can only be stretched between segments (`pause_before`, silent segment), not between two markers of the same segment: there the word times set the distance. If a place in the middle of a sentence needs more time, split the segment at that place and give the second part a `pause_before`.

`scene`: `{"kind": "<name from Engine.kind>", "content": {…}, "transition": …, "background": "#f3efe6"}`. Instead of `content`, the content fields may also sit directly in `scene` (that is how the series writes them). `background` gives the scene an opaque background.

`transition` (the transition *into* this scene): `cut`, `fade`, `push`, `wipe`, `iris`, `zoom`, with a direction as text (`"push-left"`, `"wipe-up"`) or as an object `{"kind": "iris", "duration": 0.7, "direction": "left", "x": 0.26, "y": 0.47, "factor": 2.5, "color": "#e4572e", "edge": true}` (x, y as a share of the frame width/height). The window is centred on the scene boundary. Fade and zoom mix the scenes with opacities that add up to 1 (`plus-lighter` in a group of its own): no gray hole, no blow-out; measured on an opaque light ground, no pixel gets brighter than in both scenes (`test_picture_fixes`). In the zoom the new scene is at first smaller than the frame; make background surfaces larger than the frame (`.surface`, `inset: -10%`), otherwise the stage shows through briefly at the edge. Push moves both scenes; wipe and iris draw an accent edge on request.

## scenes.js and the engine

```js
Engine.kind('shapes', (root, content, api) => {
  const title = api.el('h2', 'title', content.title); root.appendChild(title);
  api.enter(title, 'visible', 'words');                   // word by word from the scene becoming visible
  const circle = api.svg('circle', { cx: 400, cy: 500, r: 90 }); /* … hang into an <svg> … */
  api.enter(circle, 'circle+0.4', 'scale');               // 0.4 s after the marker {circle} in the narration
  api.exit(title, 'end-1.0', 'rise');
  api.camera({ x: [['visible', 0], ['end', -0.04 * api.width]] });
});
Engine.grain({ strength: 0.05 });                         // film-wide grain as a frame layer, only if the look asks for it
```

Time anchors (wherever `at` appears): number = seconds from the scene start; `'visible'`, `'start'`, `'end'`, `'marker'` (name of a marker `{marker}` from a narration; a marker must not be called `start`, `visible` or `end`, because these names are the scene anchors and would win: the script check refuses them, as it refuses the segment ids `total`, the key of the sum in `sound.json`, and `film`, the name of the film-wide layers in the check report, and the name `__proto__`), `'@segid'` (segment start), `'@segid.end'`, `'#sceneid'`, `'#sceneid.visible'`, `'#sceneid.end'`, all with `±x` (`'end-0.4'`); `{absolute: 12.3}`. Without a value: `visible + 0.1`. This also holds for the keys in `move`, `track` and `camera`: a number counts from the scene start, not from the film start. In a scene that starts at 8 s, `[[2, 0], [3, 300]]` is therefore 10 to 11 s of film; absolute: `[[{absolute: 10}, 0], [{absolute: 11}, 300]]`.

Eases by role (`api.ease.<name>`, as text wherever `ease` appears): `arrive` (expo.out, default for enters), `leave` (power3.in, exits), `travel` (cubic inOut, motion and camera), `soft` (sine, opacity and color), `overshoot` (back.out 1.7), `spring` (damped spring, settled at u = 1), `push` (bezier 0.7, 0, 0.2, 1), `linear`; your own with `Engine.ease.bezier(x1, y1, x2, y2)`, `withOvershoot(s)`, `withSpring(damping)`.

Durations (`Engine.DURATION`): flash 0.15 · short 0.25 · medium 0.4 · arrive 0.6 · leave 0.4 · spring 0.9 · draw 1.0 · counter 1.4 · travel 1.2 · word 0.08 · line 0.14 · list 0.09 · stagger_max 0.5 · transitions cut 0, fade 0.6, push 0.55, wipe 0.6, iris 0.7, zoom 0.6.

### Scene API (`api`)

| Name | Purpose | Example |
|---|---|---|
| `id`, `scene`, `content`, `root` | segment id, scene definition, content, root element of the scene | |
| `start`, `visible`, `end` | times of the scene (absolute, s) | `api.visible + 0.3` |
| `width`, `height`, `short`, `fps` | frame dimensions; `short` = shorter side, basis of all sizes | `0.04 * api.short` |
| `time(at, dflt?)` | resolve a time anchor (`dflt` if `at` is empty) | `api.time(content.at, api.visible)` |
| `el(tag, class, text)`, `html(…)`, `svg(tag, attrs, children)` | create elements | `api.el('div', 'text', 'Hello')` |
| `image(name, class)` | image from `assets\images\` | `api.image('logo.png')` |
| `enter(el, at, kind, opt)` | enter: `rise` (opt `from`, `distance`), `fade`, `wipe` (`from`), `scale` (`from`), `spring` (`damping`), `mask` (the element slides up from behind its own bottom edge; recommended for text), `draw` (SVG paths, `stagger`), `words`, `lines` (`kind` = kind per word/line, also `'mask'`; `gap`, `max`); all with `duration`, `ease` | `api.enter(t, 'visible', 'lines', {kind: 'mask'})` |
| `exit(el, at, kind, opt)` | exit: `rise` (`to`), `fade`, `wipe` (`to`), `scale` (`to`), `mask` (upwards behind the top edge), `draw` | `api.exit(t, 'end-0.4')` |
| `move(el, tracks, dflt)` | keyframes per property `x`, `y`, `scale`, `rotate`, `opacity` | `api.move(p, {x: [[0, 0], [2, 300, 'overshoot']]})` |
| `track(keys, dflt)` | keyframe track → function of t; values: number, `#rrggbb`, array, object. Keys in time order (same time = jump); otherwise the build aborts with scene, track and the two keys, also in `move` and `camera` | `const f = api.track([['visible', '#000'], [3, '#e4572e']])` |
| `progress(at, duration, ease)` | 0…1 as a function of t | |
| `stagger(els, at, kind, opt)` | staggered enters (overlapping, total ≤ `stagger_max`) | `api.stagger(points, 'visible+0.5')` |
| `camera(tracks)` | world camera: `x`, `y`, `zoom`, `rotate` as tracks | |
| `layer(factor, {front})` | parallax layer (0 stands, 1 world, > 1 foreground) | `api.layer(0.35)` |
| `counter(el, {from, to, at, duration, ease, format})` | count a number up; the reading time applies only to the final value | |
| `everyFrame(fn)` | own drawing per frame; `fn(t)` depends only on t and returns a signature (without a return value stillness cannot be checked there and the report says so) | |
| `afterLayout(fn)` | measure after the fonts have loaded (for example path lengths, text lines) | |
| `overlay` | film-wide layer above all scenes for elements that outlive the scene; they keep being checked | |
| `random(seed)`, `hash`, `boil(t, rate)`, `wiggle(t, seed, strength)` | seeded randomness, hand-made look ("boiling" 12×/s). `hash(text)` gives an integer from 0 to 4 294 967 295 (FNV-1a, 32 bit, unsigned), not a number between 0 and 1; for 0 to 1 use `api.random(seed)()` or `hash(x) / 4294967296`. `random(seed)` gives a function that returns the next number in [0, 1) on every call | `const r = api.random('points')` |
| `staggerTimes`, `clamp`, `mix` | helpers | |

Global: `Engine.kind(name, fn)` (a name registered again replaces the earlier function, also a kind of the series), `Engine.layer(where, fn, {frame})` (film-wide layer `under`/`over`; `frame: true` = not part of the content, such as a header or logo), `Engine.grain({strength, rate, frequency})`, `Engine.info()`, `Engine.scenes()`, as well as `ease`, `DURATION`, `track`, `stagger`, `random`, `hash`, `boil`, `wiggle`, `clamp`, `mix`, `bezier`.

Rules the engine enforces: CSS animations and transitions are switched off, also on `::before`, `::after` and `::marker` (everything runs through t); `Math.random` and `Date` do not belong in scenes (the determinism check finds them). An error in `scenes.js` arrives with file, line and stack.

Rules it cannot enforce:
- Own films bring their font as a file: `assets\fonts\`, through `@font-face` in `style.css`; the engine waits for it. The template uses Instrument Sans from `kit\fonts` (licence, origin and ready `@font-face` blocks there; 2026-12-10), because a file in the project renders the same on every machine, a system font like "Segoe UI" does not.
- Text belongs in HTML or SVG, never in a canvas: what is drawn in a canvas is not seen by the check. A canvas counts as content only if it (or an ancestor) carries `data-check="canvas-content"`, then also full-frame (2026-12-11; whether it shows anything nobody checks, see warning `canvas_only`); every scene with a canvas appears in the report under "checked by nobody".
- An element the engine moves (`enter`, `exit`, `move`) belongs to it: it sets CSS `transform`, `opacity` and `clip-path`. An SVG `transform` attribute on the same element gets lost; way out: put the attribute on an outer `<g>` and let the inner element be moved.
- `api.camera` over SVG text: the engine redraws SVG with text on every zoom change (otherwise Chromium would keep the raster resolution of the previous frame). That costs time with very large SVGs, but is deterministic.
- A frame is reused in `render` only if `renderFrame` returns the same signature, and the signature of the camera is the transform it applies. Until 2026-12-21 it was rounded more coarsely than the transform, so a slow move (zoom 1 to 1.02 over a calm scene) put stale frames into the MP4 and the seam check reported "MP4 deviates from the freshly rendered reference"; the opacity of a scene transition had the same gap (three decimals against four) and is fixed with it. Projects created before that date get the fix with `film.py new <project> --overwrite`, a series project with `--series --overwrite` (`test_picture_camera_reuse.py`). The signature of an own `api.everyFrame` function must likewise change whenever its drawing changes.

### Series mode

`python -X utf8 kit\film.py new <target> --series` creates a series project: `script.json` with `"series": {"header": "…"}` and one scene of each of the eight kinds `title`, `statement`, `term`, `comparison`, `text_example`, `list`, `rule_of_thumb`, `credits` (fields as in the lesson kit), plus `style.css`, no `scenes.js` (the scenes of the one-off template refer to its scenes and do not fit the series). Colors through `--s-*` variables or the variables from `style.css`; layout for 1920×1080.

## Checks

The page check (`render\checks.js`) checks every actual frame in `render` and `check`; `preview` samples faster on a grid (every 0.1 s, below 10 fps every frame, plus 1 frame, 0.1 s and 0.3 s after every scene change), so an error lasting only one frame shows up only in `render`/`check` or in a strip. Every message names time, scene, element with text, measured value and threshold. Errors abort `render`, warnings do not.

What counts is what can be seen: font height perpendicular to the transformed baseline, over all transformations up to the stage, also the CSS individual properties `rotate` and `scale` (rotated stays the same size, squashed or sheared gets smaller; SVG too). Text that has collapsed to zero width or height cannot be seen and is not checked as a font, text only with the part that remains after `clip-path` and `overflow` of the ancestors (a text in a wipe or mask enter is fully readable only afterwards; text that is cut away does not count as content). Evaluated are `inset()` and `circle()` (px, percent, keywords, without a position the centre, without a radius `closest-side`; a circle under rotation, scaling or shear counts as not evaluable). For a shape that cannot be evaluated, the check also counts the highest possible reading time (the shape shows everything): if that is not enough either, it stays a reading time error, otherwise the warning `measurable` comes. If the text of a block changes, its reading time starts anew (exceptions: text that only keeps growing, and `api.counter`). During a transition, margin, font size and overlap are suspended only for the two scenes involved; film-wide layers and `overlay` are checked throughout. The word count counts only text in the picture.

| Check | Level | Threshold (1080p) |
|---|---|---|
| `margin` | error | text in the safe margin: 0.05 × K = 54 px; frame layers may go into the margin, but must lie fully in the frame |
| `overlap` | error | text on text: > 4 px wide and > 0.3 × line height |
| `font_size` | error | well visible text smaller than 0.026 × K = 28 px |
| `fallback_font` | error, warning | error: font not loaded or single characters fall back to a fallback font (names character and element); warning: generic family (such as `sans-serif`), which font applies depends on the machine, not checkable |
| `font_file` | error | `@font-face` file missing or does not load |
| `reading_time` | error | every text block at least 0.5 + 0.3 s per word well visible (opacity ≥ 0.85, fully in the frame) |
| `empty_first_frame` | error | frame 0 is the poster frame and needs content |
| `empty` | error | more than 1.5 s nothing visible in a scene, counted in whole frames (at 30 fps from 46 empty frames; every section that is too long is reported) (`"allow_empty": true` in the segment exempts its time; a remainder before or after counts on its own) |
| `leftover` | error | element of an old scene still visible after the change |
| `still` | warning | more than 3 s without a change in the picture (`"allow_still": true` in the segment) |
| `words` | warning | more than 25 words in the frame at the same time |
| `measurable` | warning | reading time not measurable because a `clip-path` shape cannot be evaluated; check by hand on the strip |
| `canvas_only` | warning | frames of a scene in which only a marked canvas (`canvas-content`) makes the frame "not empty": time ranges and number of frames (in `preview` estimated from the grid); whether the canvas is empty nobody checks, look at the sheet |
| `standing_still` | warning | the whole picture is frozen for a quarter of the running time or more; measured by `film.py` on the finished MP4 in the final check, see "Standing still" below |
| `balance` | warning | a quarter or more of the measured stills are sparse (less than 50 % of the frame occupied) and off-centre (centre of gravity of the content 15 % of the frame or more from the middle); measured by `film.py` on pixels, see below |

`balance` is not a page check: `preview`, `check` and `render` render frame 0 and then one still per second (a film under 8 s: one per eighth of its length, so that a short clip is not judged on two or three stills) and `film.py` measures each on a grid of 16 × 9 blocks. A block is occupied if 2 % of its pixels lie more than 24 colour steps off the block's median colour, or if its median lies more than 24 steps off the ground; the ground is the median colour of all blocks, or of the outer ring of blocks if most of the ring differs from that: a guess that keeps a flat shape over more than half of the frame as content as long as the ground still holds most of the frame edge. Per still it gives the occupied share and the centre of gravity of the occupied blocks; the warning is about the film, because one sparse, off-centre frame can be intended and a quarter of the stills is a habit; with fewer than four stills there is no finding, because one still would already be a quarter. The values are in `out\_build\balance.json`, the line and the warning with the times in `report.md` and on the console, the summary in `build.json` (written by `render`). It never changes the exit, and if the measurement itself fails (a still missing or left over from an earlier run, a page error while the stills are taken, ffmpeg), the run goes on and the report says `not measured` with the cause; `balance.json` then holds the cause instead of values, unless it cannot be written, in which case only the report is current. `"checks": {"off": {"balance": "<reason>"}}` marks it as intended; the thresholds are fixed. In `balance.json`, `finding` is what was measured and `warning` whether it is reported: `warning` is false when the check is switched off with a reason. A series gets the measurement without the warning (its layout is fixed and approved with the first episode), and so does the template's sample film while the note `template_look` applies.

Calibration (2026-12-21, four finished films at one frame per second): the film that prompted the check 43 % of the frames sparse and off-centre (median occupied 38 %), a sparse but centred film on a paper ground 12 % (33 %), two illustrated films 0 % (60 % and 95 %). Occupied area alone does not separate the first two; the centre of gravity does. With the offset threshold at 12 % instead of 15 % the second film reaches 18 %, at 18 % the first drops to 27 %. Every film threshold from 13 % to 43 % separates these four films the same way: 25 % is a choice inside that range, not a measured boundary, and it rests on one film that should warn and three that should not. Treat a share near 25 % as a reason to look at the sheets, not as a verdict. The share counts stills; it stands for the runtime only as far as one still stands for its second.

`balance` is a heuristic on pixels, not a judgement of the picture. Where it is blind: content with 24 colour steps or less of contrast against the ground counts as ground (light grey rings on grey); a vignette, screen lines, a structured or layered background, burnt-in bars and a second colour field count as occupied, so looks like `split_field`, `deep_layers` or `screen_lines` warn late or never (black bars above and below with one small motif at the edge measure as 78 % occupied and centred); it never says whether the occupied part is worth looking at. Where it warns without a fault: a flat shape that also fills most of the frame edge is taken for the ground and the strip beside it for the content (a shape over the left three quarters measures as 25 % occupied at the right edge), so `close_cropped` and a split other than half and half can warn; a composition whose idea is the empty side (`left_edge`, one word at the edge in `type_as_image`) warns by design, and the reason in `checks.off.balance` is for exactly that. A scene that builds up from one side is counted while it is lopsided, also when its final state is balanced. Portrait and other formats are scaled onto the same 16 × 9 grid.

Override and disable thresholds in the header (disable only with a reason, it appears in the report):

```json
"checks": {"margin": 0.04, "reading_per_word": 0.25, "still_max": 4,
           "off": {"words": "Credits deliberately list all sources"}}
```

Note `template_look` (not a page check): `preview`, `check` and `render` compare the color values of the CSS variables in the project's `style.css` with those in `tools\template\style.css`. If all variables of the template still carry their value, console and `report.md` show "Note: style.css still carries the template's placeholder look; develop the look with film.py look". It is not in `checks.json` and does not change the exit, so that phase 1 stays green; series projects (`"series"` in the header) do not get it (2026-12-13).

Keys: `margin`, `min_font`, `reading_base`, `reading_per_word`, `visible_from`, `empty_max`, `still_max`, `max_words`, `grid`, `overlap`, `off`. Every value must be a finite number in a sensible range (`grid` at least one frame long; without a value max(0.1 s, one frame) applies), otherwise `film.py` aborts before the browser starts. Single elements are exempted by `data-check="margin"`, `"reading_time"`, `"overlap"`, `"free"` (all three) or `"background"` (does not count as content); `"canvas-content"` lets a canvas count as content.

Timeline: `render`, `check`, `strip` and `crop` take an existing `timeline.json` (`source` `sound` or `reading_text`) only if `sound.py <project> status` reports it as current; otherwise abort with the line `stale: <reason>` and the full command for `sound.py <project> assemble`. Whether sound is expected is decided by its field `silent` alone: with `false`, `out\_build\sound.wav` must be there (otherwise abort) and is muxed and measured, with `true` the film is built silent. Without `timeline.json` the preview estimate applies, always silent.

Final check on the MP4 (`render`, or `check` without `--page-only` with an existing MP4, both write `out\_build\final_check.json`): ffprobe (codec h264, dimensions, fps, yuv420p, frame count, duration, audio track yes/no as expected), loudness through ebur128 with sound (integrated at most 1.0 LU off −16 LUFS, true peak at most −1.0 dBTP, missing measurements are an error; measured, not listened to), seams of the parts rendered in parallel (4 MP4 frames each against a freshly rendered reference; finds shifted parts and stale MP4s, but a shifted frame only where something moves; without `out\build.json` "Seams not checked"), black frames and single holds from 2 s (report only; since 2026-12-21 a hold that runs to the end of the film is counted up to the last frame, so a film that ends on two still seconds now lists them), the share of the running time in which the picture stands still (warning, next paragraph), determinism (per scene the settled frame, plus motion, middles of the transitions and 8 grid points over the whole running time, duplicate times drop out; at most max(16, number of scenes + 8) frames, short films with few scenes have fewer, a 2 s film with one scene 9; second page in reverse order; on a difference, diff image and region A | B to `out\review\`, time and region in the report. Exact equality is kept apart: "all hashes equal" only if it is true. The tolerance is a visibility threshold: at most 2 color steps on at most max(0.01 % of the area, 64 pixels) count as invisible, wherever they come from (1080p: 207 pixels; the occasion was the `rise` enter of small text with 1 pixel off by 1 step). Such differences are only noted; a real error that stays below this goes unnoticed. Everything above is an error), stills from the MP4 as a sheet. Result in `out\build.json` and `out\review\report.md`; the report separates "measured", "created for viewing" and "checked by nobody" (there also canvas content and scenes in which stillness cannot be checked).

Standing still: FFmpeg's `freezedetect` (`n=-60dB`) lists every stretch of the finished MP4 in which the whole picture is frozen for 0.5 s or more (a hold at the end of the film counts up to its last frame); the share of the running time in such holds is in `final_check.json` under `measured.standing_still` (`share`, `holds`, `seconds`, `longest_s`) and in the report. From 25 % `render` and `check` print a warning; the exit code does not change. If the standstill is intended (a poster, a reading text over a still picture), `"checks": {"off": {"standing_still": "<reason>"}}` switches the warning off, and the report names the reason where the warning would have stood; the page check `still` (one stretch over 3 s) is a different check with its own switch. A series and the template's sample film are measured without the warning. Why: of two films built from one brief, the one judged boring and sterile was the one that stood still (2026-12-21). Calibration on four finished films that day: the film that prompted the measurement 55 % (32 holds, 45 of 82 s, the longest 4.5 s), three films judged lively 2 %, 1 % and 0 %. Every threshold from 2 % to 55 % separates them the same way, so the 25 % rest on one film. With holds counted from 0.25 s the four measure 69 %, 11 %, 2 % and 2 %, from 1 s 42 %, 0 %, 0 % and 0 %. Limits: a stretch counts as frozen while the mean difference between two frames stays under a thousandth of the brightness range, so a blinking cursor or a small pulse in a large frame is still standstill, and a moving grain, boiling edges or a camera drift make a film measure 0 % however little happens in it. The measurement sees that something moves, not whether it matters; whether a film is lively is judged in playback.

What no code checks: motion in the running film (only on strips and sheets), color contrast, content, effect, legal matters. The sheets count as checked only once someone has opened them.

## Known limits (state of the cross-check, 2026-12-07)

Open after five review rounds. None of these cases occurs in a film built according to this guide; whoever runs into one finds the cause here.

- `scale` or `rotate` as a CSS individual property on an inline element is not drawn by Chromium, the font and circle checks still include it: false red or false green. Scaling belongs on block or inline-block elements.
- `new` stops at files under `tools\`, not at empty folders: a folder named `tools\film.py` gives an unusable project. A file on a required folder path (`assets`, `out\review`, `tools\render`, a family folder under `assets\fonts`) aborts with an error in the middle of copying.
- `new` adds only missing files in `assets\fonts` and compares no contents: if a different `OFL.txt` or a folder with the name of a font file is already there, it stays, and font and licence text then do not match (2026-12-10).
- `preview` can miss a frame below 10 fps through rounding; `render` and `check` check every frame.
- The final marker of a segment that is followed by the next one without a pause appears on the sheet of the next scene.
- `words` counts a cut-off text node in full.
- What the empty check counts as content (text, border, background color, every `background-image`, even a transparent gradient) nobody checks for visible pixels; an element that paints nothing visible can hide `empty` and `canvas_only`. This also happens when a registered overlay fades in a gradient through `api.everyFrame` from alpha 0; because the first-frame check sees registered overlays, such an element can also pass frame 0. So fade in through the opacity (`api.enter`, `api.move`), which the check sees (2026-12-11).
- An element in `api.overlay` that was never registered through `api.enter`, `api.exit` or `api.move` does not count as content for `empty_first_frame` and `empty`: false red, existed before. Way out: register the element, for example with `api.move(el, {opacity: [[0, 1], [1, 1]]})` (2026-12-11).
- If the film length has a half-frame remainder (2.15 s at 30 fps = 64.5 frames), `film.py` renders 64 frames (Python rounds to even), the page check checks 65 (JavaScript rounds up); `empty` and `canvas_only` can then count one frame too many. Way out: film length without a half-frame remainder (2026-12-11).
- A marked canvas in `api.overlay` that stays visible after the scene change and is only drawn empty triggers `leftover` (since 2026-12-11 also full-frame ones, smaller ones before that): the check sees no canvas pixels. Way out: fade the canvas out with `api.exit` or opacity 0. A false red is intended here, a false green would be worse.
- Partial raster is switched off: `render.mjs` starts Chromium with `--disable-partial-raster`, so that every frame is rasterised completely anew. Why: without grain, in the template at the edge of the breathing dot where it crosses the line, 4 to 8 pixels differed by up to 21 steps, depending on the render order; the grain had hidden this so far because it changed every frame completely. With the flag equal, without it red (`test_picture_partial_raster.py`), render time of the template on average 14.9 s with against 15.6 s without (three runs each). That Chromium otherwise rerasters only the changed area is supported by this counter-test, not read in the Chromium code. The dot's own layer in the template (`will-change: transform`) dates from before and stays (2026-12-13).
- The paid routes (voice, word times, music, images) had only run against fakes up to this state.

## Template

`template\`: 17.3 s, 1920×1080, three scenes, without a voice (`"no_voice": true`). The segments carry the reading text that is in the picture, with six markers (`{sub}`, `{overshoot}`, `{spring}`, `{triangle}`, `{number}`, `{sentence}`); six events in `scenes.js` hang on markers: subtitle line (`{sub}`), circle (`{overshoot}`), square (`{spring}`), triangle (`{triangle}`), counter (`{number}`) and final sentence (`{sentence}`); derived from them the shape names (marker + 0.15 s), the unit (`'number+0.2'`) and the line (`{number}` + 1.15 s). On scene boundaries hang the heading of the shapes (`'visible+0.05'`), the camera (`visible` to `visible+0.6`) and all exits (`'end-…'`); seconds from the scene start only for the rings before the first word. The reading time is stretched through `pause_before` (at the end through `lead_out`), not through thresholds. To switch to a voice: remove `no_voice`, set `voice`, then `film.py sound` (**paid**); the markers stay, their times then come from the recording. The sample film is not a model for composition: its scenes build up from a heading in the upper left, and `balance` measures 44 % of its stills as sparse and off-centre (no warning while the note `template_look` applies; rebuilding the template is open, 2026-12-21). It is no model for how much moves either: it stands completely still for 70 % of its running time, most of it reading time (measured, same exemption). Opening: the title stands from frame 0 (the poster frame shows the topic), subtitle line at `{sub}` out of the mask; kicker, title and subtitle line leave as a whole before the push, the rings carry the transition; the rings rotate, no camera while reading. Labels you must read for the content (subtitle line, shape names, unit) have `--fs-label` (0.06 × K = 65 px), so that they are readable in the phone sheet without zooming in. Shapes: heading on a standing layer word by word out of the mask, the camera arrives and stands before the first shape; each shape at its marker, its name 0.15 s after it. Line: one after the other the counter at `{number}`, the line 1.15 s after it (it has no word of its own in the text), then the final sentence at `{sentence}` out of the mask on the settled frame. Transitions push and iris, an accent dot as a film-wide motif (SVG circle on its own layer, path points computed once in advance). Colors are gray placeholders, the grain is off (call as a comment at the end of `scenes.js`): the look comes in phase 3 from `film.py look` (2026-12-13). It is laid out for 16:9: in portrait and square format it renders, but rightly reports margin and overlap errors.

## Measurements (this PC, 2026-12-06)

Template (marker version), 520 frames, 17.33 s: `render` 47.2 s in total (page check on all 526 samples, every frame; `preview` 180 samples on the grid), of which rendering 19.4 s in 4 parts (≈ 67 s of compute time per video minute), 50 frames reused; `film.mp4` 0.78 MB; determinism 16 frames, all hashes equal. Earlier measurement on the 402-frame version: checking every frame instead of the grid cost under 0.3 s, under 1 % of `render`.

## Tests

```
python -X utf8 -m unittest discover -s kit\tests -p "test_picture_*.py" -v
```

Offline, no paid calls; they work in `%TEMP%\animation-video-test-picture\` (create a project there with `new`, `npm install` on the first run). Every check is shown green once on the template and red once on a built-in defect; `test_picture_fixes.py` holds one test per fixed finding of fix round 1. `ANIMATION_KIT=<kit folder>` runs the same tests against another state of the kit (that is how it was shown that they are red without the fixes), `ANIMATION_TEST_DIR` sets the working folder.
