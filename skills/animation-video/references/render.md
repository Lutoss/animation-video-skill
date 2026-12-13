# Rendering: contract, traps, encoder

Read this when an image in the MP4 looks different from the still, when a render flickers or hangs, or before you bring a third-party library or another framework into the film. Commands and parameters are in `kit\README.md`.

## Why the contract is so strict

The film is rendered in several sections at the same time, each in its own browser, and stills jump directly to a point in time. No frame can rely on the previous one having been drawn. Everything else follows from this:

- The state of every element is computed from `t` and set completely (position, opacity, visibility), including the resting state before the entrance and after the exit.
- Randomness comes from a generator with a fixed seed or from a hash of element and time grid.
- No CSS animations, no transitions, no animation classes of a CSS framework, no `setTimeout`, no wall clock.
- Fonts and images are loaded and decoded before the page reports ready.
- Layout is measured once after loading, not in every frame.

## Failure patterns and their cause

| Symptom | Cause | Remedy |
|---|---|---|
| Element present in the still, not in the MP4 (or the other way round) | State depended on an earlier frame or on a one-time set command that the jump skipped | Set state in every frame from `t`; in timeline libraries put the target state into the motion instead of an isolated set command |
| Shape gets stuck when seeking to individual frames | A property was interpolated as a string (polygon in `clip-path`) | Interpolate numbers and build the string from them |
| First frame empty or without fonts | Page reported ready before fonts, images or an asynchronous build-up were done | Wait for everything; the kit's page check finds fallback fonts and an empty first frame |
| Flicker or flash at specific places | Seam between two sections rendered in parallel; bright edge of a transition; layer of the old scene still visible | Look at the kit's final check (seams); strip across the transition |
| Everything flickers as soon as an object moves | One shared random stream for all elements | Own seed per element |
| Dot or stroke remnant before a line that is only drawn later | The drawing helper already draws a piece at progress 0 | Handle the zero case: invisible at 0 |
| Transition takes forever in the real browser, not in the render | Time was summed from capped frame intervals in the preview player | Preview and render read the same function of `t` |
| Special characters broken | Page charset missing | `<meta charset="utf-8">` as the first line in the head |
| Motion stutters despite a high frame rate | Embedded recording itself has only a few frames per second | Check source material, re-record or stage it as a sequence of stills |
| Web version huge | Grain and texture; fixed quality level without a cap | Bitrate cap or two passes with a target bitrate |
| Determinism check reports a deviation although there is no randomness in the code | A large SVG is scaled or rotated via CSS transform; the browser takes over the raster resolution of the previous frame | Use the engine's camera and look at the check's difference image; zoom and rotation of large SVG worlds as SVG transform |
| Without `--disable-gpu` sporadic deviations between the two render pages in gradients and downscaled canvases, often after camera moves (up to 82 levels; in one trial 4 of 12 runs, with the flag 0 of 5) | Suspected, not confirmed: rasterizing via the GPU process is not reproducible | `render.mjs` starts Chromium with `--disable-gpu`; do not remove the flag (`willReadFrequently` and `--disable-accelerated-2d-canvas` are not enough; 2026-12-11) |
| Without grain, the edge under an element that changes every frame (breathing dot above the template's line) deviated by 4 to 8 pixels per frame, depending on render order (cross-check without grain, template: 8 pixels by 21 levels at 14.6 s, 7 pixels by 28 levels at 14.8333 s) | Supported by cross-check: Chromium re-rasterizes only the changed area, the edge then depends on the previous frame; only switching this flag on or off toggles the deviation | `render.mjs` starts Chromium with `--disable-partial-raster`; render time unchanged (template 14.9 s vs. 15.6 s), `test_picture_partial_raster.py` (2026-12-13) |
| Offset of an SVG element disappears | The engine sets CSS `transform` and thereby overwrites the `transform` attribute on the same element | Outer group with the attribute, inner one for the engine |
| Crossfade or zoom turns white on a light background, both scenes look double-exposed | Two opaque scenes add up | Look at a strip across every overlapping transition; on a light, opaque background prefer push, wipe or cut on motion |
| Text is seen by no check | It is drawn into a canvas | Always set text as HTML or SVG; canvas only for drawing and texture |
| Render hangs without an error message | Page error, file not loaded | The renderer aborts on page errors; read the section's log |

## Third-party libraries in the film

An animation library is allowed if it can be driven as a function of time: create the timeline paused, with absolute positions and named labels instead of chained delays, and set it to `t` in every frame. Before using it, check license and status; information as of 2026-12-06:

- **GSAP**: free also for commercial work, but proprietary and not open source; the vendor can change the license.
- **anime.js**, **p5.js** with brush extension, **rough.js** (in Video A for hand-drawn lines): MIT.
- Anything that only replaces the JavaScript clock (older capture tools) renders CSS animations and embedded videos wrong and is no foundation.

## Other routes and when they fit

The kit is the default because it is proven on this machine, raises no license questions and every line is visible. The alternatives, in case a brief suggests them (all information as of 2026-12-06, check again before deciding):

- **Remotion** (React): large ecosystem, studio with preview. Company license required for for-profit organizations with four or more employees (25 USD per seat and month or 0.01 USD per render with a minimum amount); free for individuals and up to three employees.
- **HyperFrames** (HTML with time attributes, Apache-2.0): own renderer with very strict frame control. The accompanying skill reports usage to the vendor and asks for account and plan; install only after consulting Lukas.
- **Manim** (Python, MIT): strong for mathematics and diagrams, weak for typography and collage.
- **Motion Canvas** (MIT): good editor, but no official headless route.

## Encoder

The kit's settings are the proven ones: sections as H.264 with color information for BT.709, joined without re-encoding the picture, sound as AAC at 48 kHz, start information at the beginning of the file. Deviate only with a reason:

- Intermediate frames lossless (PNG through a pipe). Lossy single frames plus video encoding visibly cost quality on textures.
- Frames that do not change are reused. An element that changes minimally in every frame (progress bar, grain) prevents this and doubles the render time.
- Master in high quality, next to it a web version with a cap on size or bitrate.

## Environment on Lukas' PC

- Node 22, FFmpeg on the path, Playwright pinned per project to one version (for which Chromium is already installed).
- WebGL (and so three.js) works despite `--disable-gpu` via the software renderer SwiftShader: WebGL2 triangle rendered via `render`, inner pixels in the MP4 red as drawn, determinism equal; without the flag the same renderer (2026-12-11).
- Python: the picture side runs with any interpreter. Alignment and mix need `C:\Python314\python.exe` (numpy, scipy, torch, transformers); Python 3.12 lacks these packages.
- No Bash scripts; the older projects with `build.sh` only ran in a Linux sandbox. Let paths to the page be built via a file URL, do not assemble them as strings.
- Render times as a guide: 55 seconds of film in 3 to 10 minutes with four to six parallel sections, depending on effort per frame; the 4.5-minute lesson in 95 seconds, because two thirds of the frames were repeats.

## Checking determinism

Rendering the same frame twice and in a different order and comparing the hashes is part of the final check. Equality holds on this machine; between machines, font, browser version and graphics driver can change individual pixels. Whoever needs bit-identical results across machines pins browser and fonts and renders in a container.
