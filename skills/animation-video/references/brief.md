# Brief, budget, facts, law, delivery

Read this in phase 0 and again before delivery. It says what must be settled before the first frame and what an assignment looks like for an agent that builds the film alone.

## The brief

A film starts with one page `brief.md` in the project. If a detail is missing and does not block, make an assumption and write it in as an assumption; Lukas corrects on the keyframe sheet more cheaply than in a conversation beforehand.

| Field | Content |
|---|---|
| The one thought | One sentence the viewer can repeat afterwards |
| The viewer's problem | What bothers, costs or fails the viewer today, in their own words and without the product in the sentence. A one-off that promotes or explains opens with it (`story.md`, "Building blocks"); for a how-to film it is where the viewer is stuck, and it comes before the first step, not before the product; for a series it is the problem the series answers, and how a lesson opens is decided with the first episode. "None" only for a pure motion clip, with the reason |
| Model films | One to three films, our own or others', whose effect this one should reach, and for each what should carry over (opening, imagery, pace, tone). "None named" is an answer; then the builder picks its own and writes them in as an assumption |
| Audience and venue | Who sees it where (website header, LinkedIn, course platform, presentation), with or without sound |
| Mode | One-off or series; for a series, the decision in force with its date |
| Length and format | Seconds, aspect ratio, frame rate; portrait is a separate build |
| Sound | Voice yes or no, language, music yes or no |
| AI notice on screen | No, unless Lukas wants it; then wording and duration |
| Material | Logos, screenshots, photos, texts that Lukas supplies; what is missing |
| Facts | Which claims the film makes and where they come from |
| Budget | Paid calls: amount, for what, approved by whom; with the share planned for generated images, or "none, all imagery is drawn in code" |
| Delivery | What exists at the end (see below) and who signs off |

The fields "The viewer's problem" and "Model films" are required since 2026-12-21. Why: a brief that names only the product gets a film about the product. The brief for two films built that day named neither: one film opened with the solution and went through the functions without a single picture, and the earlier films Lukas held against it as more gripping were not known to either builder.

## Budget and approval

Silent preview, stills, sheets and the render cost nothing. Voice, music and generated images run through OpenRouter and are paid.

- Paid calls only after Lukas' go with task and amount. A go applies to the named project; if scope or amount changes, ask again. Until then, build everything that works without: script, look, motion with estimated timings.
- The kit's budget guard gets the approved amount as its stop limit: it starts no further call whose expected price would exceed it, but it is not a hard cap (details and guide values in `sound.md`, "Costs"). So leave some slack in the go below the amount Lukas is willing to pay at most.
- The key is never read, printed or written into a project file; the tools resolve it themselves (skill `openrouter`). After a project with a key issued specifically for it, remind Lukas to rotate it.
- Whatever goes to a paid service leaves the machine: no content from local-only projects in prompts for voice, music or images.

## Facts and sources

A promo film claims something. In every one of our own promo videos, the fact check found statements that went further than their source.

- `sources.md` in the project: for each claim the verbatim quote from the source, the location (file and line, or address with retrieval date) and the sentence the film makes of it.
- Check the rendered text, not the planned one: pull on-screen text from the code, narration from the transcript of the finished mix (`sound.py <project> transcript`).
- Superlatives, guarantees, numbers and comparisons ("the fastest", "always", "saves 40 %") need a source or are cut. Numbers from client projects only with the client's approval.
- Universal statements are claims: check "every", "everything", "only", "frame by frame" one by one against the exceptions the source itself names. Why: in the explainer film about the skill, four such sentences survived the building agent's own fact check and were only caught by the cross-check ("Every frame hangs on a word", although the contract names exceptions; 2026-12-11).
- What the picture displays is also a claim. A display (check mark, green value, counter) changes only once the picture shows the state; numbers on screen are computed from what is visible and the way the source measures; a worked example is labeled as an example and adds up. Why: in the same film "overlap 0 px" showed green while the lines still lay on top of each other, and a call bounced off a limit it would have fit into by the numbers.
- The fact check is done by a different model family than the one that wrote the text.
- Check proper names, product names and prices against the current version of the website or offer, not against memory.
- Open factual questions stay marked as open in the delivery.

## Law

This is a checklist, not legal advice; whatever is unclear goes to Lukas as an open question.

- **AI notice**: a notice of AI generation ("Voice and music AI-generated" and similar) goes on screen only if Lukas or the brief asks for it; without that request, `ai_notice` in the script header and `voice` in the series credits stay empty (Lukas, 2026-12-11; replaces the rule of 2026-12-07 to always plan the notice until clarified). Whether a film with an AI voice or generated images must carry a notice depends on content, platform and the legal situation at the time of publication and is not settled for our own films: so for every film without a notice, the question stands in the delivery as an open point for Lukas. Labeling at upload time (platform toggle, description text) is separate from this and is Lukas' business.
- **Voice**: no imitation of a specific person. Read the voice model's terms of use for commercial use before the first client film.
- **Music**: generated music must not imitate a recognizable original; no artist or track names in the prompt. Licensed music only with proof in the project.
- **Images**: no real people, no third-party brands and logos, no style prompt "like artist X". Photos of people only with their consent.
- **Fonts and libraries**: a font file enters the project only together with its license file. The kit ships free fonts including `OFL.txt` (`kit\fonts`, copied to `assets\fonts` by `new`; 2026-12-10). If the film needs a different font and there is no license file for it, take one from the kit or a system font and report the font choice as an open point, instead of copying a file without a license from another project (as happened in the field test, 2026-12-06). Library licenses: see `render.md`.
- **Third-party code and third-party prompts** as a model: adopt the method, not the text.

## What belongs in the delivery

- Master MP4 and web version, if needed a version without music, and subtitles as a file.
- Thumbnail (the first frame or a chosen one).
- Delivery note per `review.md` (measured, looked at in images, checked by no one).
- Cost log with total and marked estimates.
- `sources.md`.
- `look.md` (seed, candidates, carries/does not carry with reason per candidate, drawn choice, deviations) and the register line for `kit\look\used.json` (film, date, the id per axis), which the lead enters after delivery (`picture.md`, "Register").
- The list for Lukas: what he should listen to and see in playback, which decisions are open.
- The project itself stays buildable: one command rebuilds the film, without paid calls, as long as text and voice stay the same.

Publishing, uploading and sending is done by Lukas or explicitly approved by him.

## Assignment for an agent that builds the film alone

The model film came out of a single long assignment to a model that then worked alone for hours. What made it work was the form of the assignment, and that can be adopted. Such an assignment contains, in its own words for the film at hand:

1. **Goal and standard**: the one thought, the audience, the viewer's problem, the model films with their paths and what should carry over from each, and the sentence that a designed film is required and animated slides fail.
2. **The skill as required reading**: load `animation-video`, keep to phases and gates.
3. **The brief** with all fields above, assumptions marked as assumptions.
4. **Fixed limits**: project folder, budget with amount, what never happens (publishing, deleting, printing keys, changing other folders).
5. **Freedom to decide**: the agent decides the design itself and justifies it in the project; it only asks when a gate requires Lukas (look for client films, paid calls above the budget). Say which effect is wanted (what the viewer feels in the first five seconds and at the end), and leave structure and tone to the agent. Why: a recommendation in the assignment becomes the film. An assignment that prescribed the tone of the voice and the thread of the story got two films in that tone along that thread (2026-12-21).
6. **Way of working**: the agent builds the film itself with the kit, without tooling of its own (`SKILL.md`, principle 8); render early and look; notes as files in the project, so a long run does not lose the thread; reviewers without prior knowledge before delivery.
7. **End state**: the delivery list above, in a fixed place.

Working in parallel pays off for material and review (generating images, fact check, fresh eyes) and rarely for the picture itself: several agents on scenes of the same film need an approved look, shared building blocks and separate files, otherwise you get five films in one. Paid calls run one after another.
