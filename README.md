# animation-video

An agent skill for building videos and animations as code: scenes in HTML, CSS, SVG and Canvas, rendered frame by frame in headless Chromium, encoded with FFmpeg, with AI voice and music on top. No video model, no editing software.

https://github.com/user-attachments/assets/9223ca23-f939-4430-b910-8dea3e38a612

The explainer film (63 s, English, with sound). Also in this repo: [MP4](https://github.com/Lutoss/animation-video-skill/raw/main/demo/explainer-en.mp4) · [subtitles](demo/explainer-en.vtt)

The film was built with this skill by a coding agent (Claude Opus). Voice and music are AI-generated through OpenRouter; the animation is code. The English and the German version together took 74 paid API calls and cost 0.32 USD.

## Why a skill for this

Coding agents can already produce a film from one prompt. The result usually looks finished and is not: text too small for a phone, lines that overlap, margins that are off, captions nobody has time to read, motion that has nothing to do with the narration. The technology was never the problem in my own films. They were weak wherever nobody measured and nobody looked.

The skill makes the agent do both:

- **Every frame is a pure function of time.** `renderFrame(t)` sets the whole state, so frames can be rendered in parallel and out of order. After each build the kit renders a sample of frames a second time and compares them.
- **Sound is the clock.** The voice is recorded first, word timings are measured, and visual events hang on markers in the script. A new take moves the picture with it.
- **Measure the technique, judge the effect.** The kit checks margins, font sizes, overlaps, reading time, empty frames and loudness, and compares a transcript of each voice take with the script, word by word after normalising spelling. A green check says the technique holds. Whether the film works is judged on the film.
- **One voice stays one voice.** Every take is a separate call without memory, so the same voice can sound different from sentence to sentence. The kit measures pace and pitch of each take and warns about outliers and jumps between neighbours, per voice.
- **No two films look alike by default.** Left alone, a model picks the obvious look every time. `film.py look` draws three directions from seven axes (ground, palette, type, shapes, texture, motion, music) and avoids what earlier films used. The agent picks one and writes down why it beats the other two. How a shot is arranged is not part of the look: every shot is arranged for what it says.
- **Then look.** Contact sheets for layout, frame strips for motion, stills from the finished MP4. What only a human can judge (sound, pronunciation, pacing) ends up as a list with timestamps instead of being reported as checked.
- **Paid calls stay inside a budget.** Before each paid call the expected price is checked against a stop limit, and every call is logged per project. It is a stop limit, not a hard cap: the billed amount can end up slightly above the estimate.

## What is in here

```
skills/animation-video/
  SKILL.md        the contract (7 rules) and the workflow (8 phases, each ending at a gate)
  references/     craft notes: brief, story, picture, motion, sound, rendering, review
  kit/            the toolbox: film.py, the render engine, the page checks, the sound tools, tests
demo/             the explainer film, its poster and subtitles
```

## Using it

1. Copy `skills/animation-video` into your agent's skill folder. For Claude Code that is `~/.claude/skills/animation-video`; for other agents see where they load skills from.
2. Ask for a film: "Build a 30-second explainer about X with the animation-video skill."

The agent starts with a brief and a storyboard. Nothing costs money before the voice is recorded: the kit builds a silent preview with estimated timings first.

### Example: a film about your own repo

Give the agent a repository and ask for a film about it:

```
Use the animation-video skill. Read the repository at [repository link] and make a 60-second
explainer film about it: why someone should use it, what it does, and what it does better
than the usual way. English voice-over with music. Budget for paid calls: 2 USD.
```

Replace `[repository link]` with the URL or a local path. If the agent is already running inside the repository, write "this repository" instead.

That is how the film at the top was made: the agent was pointed at this skill's own folder and asked for a short explainer and promo film about it. It works for an info or promo film about any project the agent can read. The agent takes each statement in the film from the repository, keeps a list of sources next to the script, and hands back the film together with the spots you should watch and listen to yourself.

To try the kit by hand:

```
python -X utf8 skills/animation-video/kit/film.py new my-film
python -X utf8 my-film/tools/film.py render
```

That creates a project from the template and renders its example film to `my-film/out/film.mp4`. On a fresh machine the kit stops once in between and prints the command that installs Chromium.

### Requirements

- Python 3.12 or newer, Node 22 with npm, `ffmpeg` and `ffprobe` on the PATH
- Chromium for Playwright (`npx playwright install chromium`, the kit tells you where)
- For voice and music: an OpenRouter key in `OPENROUTER_API_KEY` and a budget (`budget_usd`) in the film's script file; without a budget the kit makes no paid call
- For word timings and the final mix: a Python with numpy, scipy, torch and transformers; the first run downloads an alignment model of more than 1 GB
- Details and optional tools: `skills/animation-video/kit/README.md` and `kit/sound/README.md`

## License

MIT, see [LICENSE](LICENSE). The fonts under `skills/animation-video/kit/fonts` (Instrument Sans, Instrument Serif, JetBrains Mono, Caveat, Oswald, Bitter, Fraunces) are licensed under the SIL Open Font License; each folder carries its `OFL.txt`.
