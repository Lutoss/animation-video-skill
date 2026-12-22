# Picture: look, type, composition, imagery

Read this in phase 3, before `style.css` and the keyframes are made. The look is decided once, recorded as variables in `style.css` and then not reinvented from scene to scene. It fixes ground, color, type, the way things are drawn, texture, motion and music. How a shot is arranged is not part of it: that is decided shot by shot ("Composition").

## Motifs come before the look

In a one-off that promotes or explains, write into `look.md` before the draw which two or three things from the viewer's world the film shows as pictures: objects, figures, places (the alarm clock, the pile of invoices, the people at their desks). For each: what it stands for, what changes about it in the film, and how it is made, drawn in code, generated or real material, with the share of the budget for generated images. The draw then decides the style they are drawn in, not whether the film has pictures: every value of the axis `shapes` is a way of drawing them. Cards, chips, windows and text boxes are layout and count as none of the motifs. A motif carries the statement of its scene: the scene would not work without it, and what changes about it can be said in one sentence. A small picture beside a text card decorates and is not a motif. A motif that only arrives and leaves is an illustration; the ones that carry a film change in front of the viewer: they fill, open, break, or become the next motif.

Why: the draw knows nothing about the purpose of the film, and without motifs a value like `cards_interface` reads as permission for a film made of text boxes. Of two films built from one brief, the one that drew `cards_interface` contains no picture, only rounded rectangles, and spent nothing on images; the other drew `line_drawing` and built its objects as drawings in code. The two earlier promo films Lukas found more gripping each rest on a handful of illustrations (2026-12-21). Pictures need not cost money, but their absence must be a decision and not the result of the draw. Lukas said of the film with the drawn objects that it had more animation and was much more gripping; its opening showed the problem only as a short question. That its motifs and how they change made the difference is our reading of his verdict, he did not weigh the reasons (2026-12-21).

In a how-to film the motifs are the things the viewer will have in front of them when they follow along: the folder, the file, the line they type, the answer they get. They are drawn so that the viewer recognizes them on their own screen, with names, order and wording as in the real thing, simplified but not invented, and each step changes one of them. An invented picture for the idea stands beside them only if it does not hide the thing the viewer has to find. Written ahead of the first how-to film built with this kit and not yet tried on one (2026-12-21).

A series decides its imagery once, with its first episode, which Lukas approves; later lessons do not repeat this step.

## The look comes from the material and from the draw

1. Run `film.py look` (free). It draws three directions from seven axes (`kit\look\axes.json`: ground, palette, type, shapes, texture, motion, music) that differ clearly from each other and from the register of built looks, and writes `look-draw.json` into the project. Ground, type and music repeat no value of the last two built looks, because they are what you see and hear first.
2. **Look trial** in `look-trial\` in the project: `python -X utf8 tools\film.py new look-trial --no-npm` creates it including fonts, `python -X utf8 tools\film.py --project look-trial preview` builds it with the main project's tools. Each direction is built as one keyframe of the same core moment, three scenes, each sets its variables at its root and its background via `scene.background`; the core moment is carried by one of the motifs, the same one in all three tiles, so that each tile shows how this direction draws it (a tile with only text and boxes tests the fonts, not the look); in a film for something the viewer operates the core moment is the shot that shows it at work (`story.md`, "Show the tool at work"); each tile is arranged the way its direction works best; `preview` shows them large in the scene sheets and side by side in `phone_360px_keyframes.png`.
3. **The draw proposes, the agent chooses.** Per candidate write into `look.md` what its tile does for this film: does it show the thought and the motifs, does it make the viewer want the next picture, is it legible for the audience, does it meet brand requirements. Then choose the one with the strongest effect for this film, not the safest and not merely the most legible one, say why it beats the other two, and record it: `film.py look --choose 2 --reason agent`. What a still cannot show (`motion`, `music`) is judged against the storyboard: what moves in this film, and at what pace. If none carries the thought, `film.py look --choose none` draws once more in the project; if again none carries, take the best one and say in `look.md` what is missing. Every earlier draw stays as `look-draw.old-<n>.json`. Why: the draw is there to put three different directions on the table, because models left alone pick the obvious one; it knows nothing about which of them works. From 2026-12-13 on the script also drew the winner, after two agents had picked the same look from different draws; of two films built by the same model from one brief, the one with the drawn winner was judged much weaker than the one built without this skill, and the reviewer named the drawn look as one of the causes (2026-12-21). Changed by Lukas, 2026-12-22; in the one comparison since then he again preferred the film built without this skill, so the change has not been shown to help. Against repetition the register and the lock on ground, type and music remain; if the looks in the register move closer together again, that is the reason to look at this step first.
4. At most two axes of the chosen candidate may be swapped for another value, each with a justification. Before the choice is final, hold the candidate's `music` against its `motion`: a picture that jumps, springs or cuts on its markers gets a bed with a pulse, a bed without a rhythm section belongs under a picture that flows. If the two pull apart, swapping `music` is one of the two swaps, and the new value is none that the last two built looks used. `no_music` is no contradiction to any motion, and a client's or a series' music stands (step 5). Why: the draw picks music and motion independently of each other (`sound.md`, "Music", with the verdict behind this, 2026-12-21).
5. A client's brand requirements and the approved look of a series take precedence over the draw; the draw then applies only to the axes they leave free: `film.py look --given ground,music` (axis names from `kit\look\axes.json`) draws the other axes and records the given ones in `look-draw.json`; `--redraw` and `--choose none` keep them, `--given` on `--redraw` replaces them (`--given none` draws all again). Fix only what the brief really fixes, not what you would like. `look.md` names the brief's value for each given axis, and for the register line after delivery the nearest value in `axes.json`, marked there as from the brief. If the brief fixes every axis there is nothing to draw (`film.py look` aborts): no draw, no candidates, no look trial of three and no `look-draw.json`; `look.md` holds the look from the brief, axis by axis with the brief's value and the nearest value in `axes.json`, and the motifs. Why: without the option the draw gave `no_music` to a brief that asked for music, and three more axes the brief had fixed (2026-12-21). If the film is for third parties or starts a series, Lukas sees the look trial and chooses; his judgment takes precedence over the draw. Order: show the look trial, wait for his answer, only then `--choose <number> --reason lukas`; before his answer no choice is saved, not even your own. With all axes from the brief there is nothing to choose: Lukas sees the brief's look in the look trial and approves it, without `--choose`. Why: a saved choice cannot be overwritten, so his judgment would come too late (Codex review 14, 2026-12-13).
6. `look.md` in the project records: the motifs (written before the draw), seed, the three candidates, what each does for this film, the choice with its reason and every deviation. If the brief fixes all axes (step 5): the motifs and the look from the brief, axis by axis, instead of seed, candidates and choice.

Why: two films by different agents shared the same base layer (warm paper with grain, the same three fonts in the same roles, felt piano in D major), because template and reference offered a finished look and language models pick the obvious without a nudge. Real variety needs real randomness from a script and a template that does not invite keeping it (2026-12-13). So the template carries only gray placeholders; as long as they are in `style.css`, `preview`, `check` and `render` report the notice `template_look`.

## Register

After delivery the lead enters the look in `kit\look\used.json` (film, date, the id per axis); the building agent supplies this line with the delivery. Why: the draw only avoids looks it knows (2026-12-13).

## The look is a decision Lukas sees

Before more than the keyframes exist, Lukas gets to see the sheet if the film is for third parties or starts a series. Why: the first version of the course lesson in dark website colors failed after the complete build ("the colors clash"); the light version with one accent was accepted (2026-11-29). A sheet costs minutes, a rebuild hours. Record his judgment with its reason in the project; for the collage prototype the reason for the dissatisfaction is still missing today.

## Color

Fixed rules:

- Contrast for text at least 4.5 to 1, for large type 3 to 1. A brand color that looks good as an area often needs a darker variant for text.
- Red and green only as meaning (wrong, right), never as decoration.
- Neighboring areas differ in lightness, not only in hue.
- An accent, if the palette has one, marks what matters right now and nothing else.

Taste: ground and palette are in `look.md`. In painted and paper-like looks pure black and white look harsh; there ink is a warm dark. Gradients, glow and glass surfaces are allowed if `look.md` justifies them as the film's idea; unjustified they remain the signature of generated films (2026-12-13).

## Type

Fixed rules:

- Five sizes per film are enough. Starting values for 1080 pixels height: display 200 to 260, big number 112 to 132, title 64 to 84, label 44, note 28 to 36.
- Lower limit: 2.6 % of the short side of the frame (28 pixels at 1080). For films embedded small or watched on a phone, 40 pixels; the type in Video B had to grow by 20 to 40 % afterwards.
- Titles at most two lines and six words per line, broken by hand.
- At most about 25 words on screen at the same time.
- Fonts live as files in the project (`assets\fonts`, with the glyphs for umlauts and ß) and are loaded before the first frame. System font only if the film is never built on another machine.
- No dashes in on-screen text, prefer a colon or comma (Lukas' writing style).

Taste: character and roles of the fonts come from the axis `type` in `look.md`; few families, each with a clearly different role. Typography is the cheapest lever for a professional picture (2026-12-10). The seven families in `kit\fonts` (Instrument Sans, Instrument Serif, JetBrains Mono, Caveat as handwriting, Oswald as a condensed display face, Bitter as a slab serif, Fraunces as a display face with character; `new` installs them including license) are the stock available without download, not a prescription for roles; with them every value of the axis `type` can be built from the kit (2026-12-13). Any other free font with a license file in the project is equally allowed. The same distribution as a film in the register (grotesque for everything, italic serif as the highlight, mono for labels) is not a decision but the habit the draw is meant to break (2026-12-13).

## Composition

- **Every shot is arranged for what it says**, and the storyboard notes how. The stock: one object large and cropped, text in the free corner; one thing in the center; a wide place with the figure small in it; foreground, middle and background; a grid of fields the content moves between; a slanted main axis; one large world the camera travels through; two halves, where two things are really compared. Titles sit where the shot needs them. Neighboring shots differ in arrangement or scale, unless the sameness itself says something (before and after, a ritual that repeats). After the first preview look at the sheet as a whole: if one arrangement fills most of it, usually an object beside a text, and the sameness says nothing, rebuild shots instead of moving elements; if it says something, `look.md` names what. A series keeps the arrangements of its scene kinds. Why: until 2026-12-22 composition was an axis of the draw and all titles of a film shared one edge. A film that drew "side by side" put an object beside a text in nearly every shot and was judged much weaker than a film built from the same brief without this skill, whose arrangement changed from shot to shot (2026-12-21; one pair of films, so a likely cause and not a proven one).
- Margins: text and important elements stay within 90 % of the area, titles within 80 %. At 1080 pixels height that is at least 60 to 80 pixels of distance; in Video A a card stuck 15 pixels from the edge.
- Every picture has a center of gravity. Empty space is intended or a mistake: in our own films one element often stood in a corner and two thirds were empty. The kit measures this as `balance` (`kit\README.md`, "Checks"): one still per second, and a warning when a quarter of them or more are sparse and off-center. On a warning, fill the frame (the motifs, a larger scale, the ground itself as a picture), center the content, or give the empty side a job that the viewer sees; a reason in `look.md` plus `checks.off.balance` is for the look whose idea is the empty side. The rate is a hint, not a goal: after the fix compare the sheets, not the number (`review.md`, "A value is a diagnosis"). Why a check: the sentence above stood here since 2026-12-06 and one of the two films of 2026-12-21 was still sparse and off-center in 43 % of its stills (one per second), with margins and overlap green. Building up a scene from its heading in the upper left is how this happens: the template's sample film does it too and is not a model for composition.
- The bottom fifth stays free for subtitles if the film gets them. This also applies to the permanent notice (AI notice, source): at the bottom left, subtitles covered it on long lines (2026-12-11). The kit does not check this; a check frame with the subtitle file burned in shows it.
- Elements cover each other only on purpose. After every move of an element, check its neighbors in the still (a covered chip in Video A was only caught by the fact check).
- Half-covered text stays readable as half a word and is distracting; show it fully or cover it fully.
- Elements that shrink become unreadable: text that is still on screen after scaling down must keep the lower limit or give way.
- The first frame is the thumbnail in every feed: sharp, not empty, not just a logo.

## Imagery

The criticism of the model film was: good illustrations, too little actual animation. So plan what can change about an image before you generate it.

- **Drawn in code** (SVG, canvas): everything that should deform, draw itself or transform. Simple vector shapes as a substitute for illustrations look plain (collage prototype; again in a film made only of rounded rectangles, 2026-12-21); draw in code what needs motion and fetch the rest as images. Which things the film shows is settled before the draw ("Motifs come before the look").
- **Generated images**: textures, illustrations, objects. Rules from the promo videos:
  - Several motifs on one collection sheet per call, on white, without shadows; cut them out afterwards. Three calls per film were enough.
  - A fixed style block at the end of every prompt (technique, palette as hex values, stroke width), optionally a reference image. For strict two-color work, additionally a palette remap in the script.
  - No text in the image: all text is set in code. The prompt excludes letters, numbers, logos and watermarks.
  - Order motifs in parts if parts should move (character and arm, object and lid).
  - A photo in an illustrated film breaks the style; if it must be, as an object in the picture (print, card) and in the film's color space.
  - Models and prices change: check the catalog before the first call (skill `openrouter`). As of 2026-10: one image about 0.14 USD; one model kept two colors more strictly, another delivered native 16:9.
- **Real material**: screen recordings of the real interface instead of rebuilt ones. If an animated pointer points at a control, its position is measured on the screenshot. Embedded material with a low frame rate stutters even in the 60-frame master.
- **Symbols with history**: for historical or folkloric imagery, set the symbol limits before generating and look at the finished stills specifically for them, including ornaments that happen to look like a loaded sign (Video C: one figure had to be retouched).
- **Logos**: only as the rights holder's original file, unchanged; otherwise the word mark as text. No third-party logos at all.

## Texture

Grain, vignette and other textures only if the look demands it (axis `texture` in `look.md`); the template has grain switched off because it was in every film, whether it needed it or not (2026-12-13). If used, they lie as a separate layer above the picture and are seeded. Grain multiplies the file size: the web version then needs a bitrate cap. Low-frequency noise with too much contrast produces cloudy patches on large areas (seen in one of our own films).

## Formats

Width, height and frame rate are in the script header. Landscape 1920 × 1080 is the default; for portrait (1080 × 1920) the composition is rebuilt, not cropped, and room stays free at the top, bottom and right for the platform's controls. Decide the format in phase 0.

## AI notice

A notice of AI generation goes on screen only on request (`brief.md`, "Law"). If it comes, it is an element of the composition from the first frame and is planned along; burned in afterwards it collided with a label and cost a second encode.
