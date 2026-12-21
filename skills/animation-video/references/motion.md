# Motion

Read this before you animate a scene, and again before you look at the first render. This was the biggest gap in our own films: one fade-in pattern for everything, one curve, transitions only as opacity, hardly any camera. Frame by frame they were tidy; in playback they felt like animated slides.

The function names are in `kit\README.md`. This file says when which motion is right. Numbers are starting values for 30 frames per second; checking happens on the strip (see `review.md`).

## Principles

1. **Motion has a cause.** Something arrives because it is needed, from where it comes from, triggered by something visible or spoken. Motion without a cause is decoration and reads as "generated".
2. **One focus per moment.** The eye follows what moves. If two things move equally strongly, you see neither.
3. **Move fast, hold long.** Pace comes from the change: brisk through the unimportant, standstill on the meaning. Before a resolution, 0.3 to 0.75 seconds of stillness.
4. **Nothing moves at the same time in the same way.** Parts start offset, overlap and settle. Mirror-identical motion left and right looks mechanical.
5. **A title that has landed stands still.** Constant wobble is no substitute for motion. Exception: characters and handmade things may breathe or "boil".
6. **A hold is not a freeze.** Holding a read means: what is read does not move, the camera does not travel, and nothing new competes for the eye. It does not mean that every pixel stands. Beside the reading focus a motif breathes, something reacts to what just arrived, a layer in the background drifts; in a shot without text to read the camera may drift (see "Camera"). The short standstill before a resolution (principle 3) stays a real standstill. The axis `motion` of the look draw says how things move, not how much: in a calm film too, every marker changes something in the picture.

Why principle 6: of two films built from one brief, the one Lukas called boring and sterile stood completely still for 55 % of its running time (32 holds of half a second or more, the longest 4.5 s). The one of which he said it had more animation and was much more gripping stood still for 2 %, and the two earlier promo films he held against the first for 1 % and 0 % (2026-12-21). The still film had drawn `calm` and built it as little motion: cards arrive, then nothing happens until the next card. The other one changed its picture on each of its 29 markers and turned one drawn object into the next. The final check measures the share and warns from a quarter of the running time (`kit\README.md`, "Standing still"); it sees that something moves, not whether it matters.

## Easing by role

One curve for everything was the most visible mistake. Choose by what the motion does:

| Role | Curve | Value as Bézier (example) | Duration |
|---|---|---|---|
| Arrival (something enters the frame and stays) | fast start, long ease-out | `(0.16, 1, 0.3, 1)` | 0.3 to 0.6 s, at most 0.8 s |
| Exit (something leaves the frame) | slow start, accelerates | `(0.3, 0, 0.8, 0.15)` | 50 to 75 % of the arrival |
| Travel (camera, color change, shifting within the frame) | soft on both ends | `(0.2, 0, 0, 1)` | 0.9 to 1.3 s for large moves |
| Emphasis (stamp, number jumps, card lands) | overshoot | back-off 1.4 to 1.7 | 0.3 to 0.45 s |
| Living things (note, character, object with weight) | damped spring | damping 0.7 to 0.85 premium, 0.4 to 0.6 playful | until it rests |
| Rotation, progress, counter | linear | | by content |

Position and size may overshoot and spring, opacity and color never. Overshoot and spring suit paper, collage and characters; in sober type and UI films use them sparingly or not at all (the sources contradict each other here; the resolution is the picture type).

At a seam the curves mirror: what leaves accelerating enters decelerating.

## Staggering

Several elements of the same kind come one after another, and the next starts when the previous one has arrived 30 to 50 %.

- Letters: 1 frame apart. Words: 60 to 120 ms. List items and cards: 40 to 80 ms, up to 150 ms for weighty elements.
- The whole stagger lasts at most 0.5 seconds; with many elements the gap gets smaller, not the stagger longer.
- Stagger in reading direction or away from the trigger.
- Spoken lists do not stagger: there each item arrives at its marker.
- A sequence with fixed intervals (camera stops, tile by tile) and a word marker do not share a stretch: the sequence ends before the marker or begins after it, and its intervals are computed from the room up to there. Why: after a new take the marker fell between the fixed stops, and the checking angle jumped back and forth in the contact sheet; the page check does not see this, only the strip in single frames (2026-12-11). After every new take, look at the strips of such stretches again.

## Entrances and exits

Vary the kind by content, and keep it the same per element type across the film (all headings the same, all cards the same):

- **Text** appears line by line or word by word out of a mask (the line slides out from behind an edge) or is written. Fade-in with a lift from below on every element counts as a signature of generated films.
- **Areas and cards** land (scale from 0.9 with slight overshoot, or a drop with spring) or are drawn open.
- **Lines, arrows, underlines** are drawn, in reading direction, with the arrival curve.
- **Numbers** count for 1.2 to 1.6 seconds and then hold; tabular figures, so nothing jitters.
- **Images and photos** never by opacity alone (looks ghostly, Video A): reveal, slide in, lay down on a card.
- **Exits** are shorter and less noticeable than entrances. What is no longer needed leaves before the next thing comes. Leftovers of the old scene were a mistake in three of our own films.

Every helper that reveals or draws something needs the zero case: at progress 0 nothing is visible, not even a dot at the start of the line (collage prototype and Video A).

## Transitions

Every seam between two shots gets a kind with a cause in the picture. Two to five kinds per film, deliberately distributed; the crossfade between two different worlds is the fallback of last resort.

| Kind | When | Measure |
|---|---|---|
| Hard cut | Same world, new thought; on the beat or a stressed word | 0 frames; optionally darken by 40 % for 3 frames before |
| Cut on motion | Both sides move in the same direction at the same speed | Cut in the middle of the motion |
| Push | The world is larger than the frame: the next place lies next to it | 0.5 to 0.8 s, travel curve |
| Wipe with an object | An element of the scene (sheet of paper, band, hand) pulls the new scene open | 0.5 to 0.7 s |
| Zoom through | A detail of the old scene becomes the new world | in 0.35 s accelerating, out 0.65 s |
| Color flood | Change of act; a color area fills the frame | about 0.4 s |
| Motif carries | One element stays put or flies on while everything else changes | as long as the motif's motion |
| Crossfade | Time passes, same place | 0.4 to 0.5 s |

One main direction per film (for example always onward to the right); a change of direction needs a reason. Between two views of the same surface, even a short bright flash looks like flicker.

## Camera

The camera is a transform of the world. It turns slides into a place.

- Build shots as sections of a larger surface and travel through it instead of switching slides ("sets instead of cards"). Video C (one long stone, the camera wanders) was the most distinctive of our own films.
- In calm passages the camera drifts slightly: zoom from 1.0 to about 1.05 over the shot, or about 2 % per second. On a title that is being read, it stands still.
- Depth comes from layers at different speeds: foreground faster, background slower, distance smaller and paler. Text meant to be read gets hardly any parallax (in Video B texts drifted away during the move).
- Large moves 0.9 to 1.3 seconds with the travel curve; while reading, the text and the camera stand still (principle 6 says what may still live beside it).
- Fast motion at 30 frames per second looks harsh. Remedy: move shorter and more decisively, motion blur only in the direction of motion and only on the fastest frame, or render at 60 frames per second.

## Secondary action

What makes the difference between correct and alive are small reactions: a note lands and its neighbor shifts a little; a line reaches a symbol and it answers with a short pulse; a stack sways under its weight. Exactly such a detail was praised in the model film (a swaying tower of books). Plan one such reaction per shot, no more.

Handmade things may "boil": lines and edges are re-randomized 8 to 12 times per second, positions run smoothly. Every element has its own seed, otherwise a moving object shifts the randomness of everything drawn after it and everything flickers.

## Rhythm to music

In films with a voice the picture follows the voice, and the music is aligned at one to three points (entry, turn, close). In films without a voice with reading text (`no_voice`) the reading text is the clock, and the music is aligned the same way. Only when the music carries the film and there is no text to read is the beat the clock: frames per beat = frame rate × 60 / BPM, every beat is computed from its index and not accumulated (rounded beat lengths drift apart otherwise), cuts sit on the beat, layout changes on the bar.

## How to spot generated films

Go through this list after the first complete render and note every hit as a finding:

- Every element arrives the same way.
- One curve and one duration in the whole film.
- Transitions only as a crossfade or fade through the background.
- Shots in which nothing happens for seconds after the build-up, or in which everything happens at once.
- The whole picture frozen between the entrances; the holds add up to a quarter of the running time or more (the final check reports the share).
- The camera stands still the whole film.
- Text appears long before or after its spoken word.
- Large empty areas without intent; everything in the same column.
- Illustrations that are only moved, never changed.
- One sound per element; the same swoosh everywhere.
- Constant wobble without content.
- Progress bar, header, page counter in a film that is not a lesson video.

## Judging motion without seeing it

An agent does not see motion, only images. Therefore:

- For every key motion and every seam, render a strip in single frames and count: how many frames does the motion last, how many frames does the result hold before the next thing begins?
- In the middle of the motion the picture must still look orderly. A frame in which two elements cross or text is cut off is seen by the viewer.
- The first and the last state of every shot each need a frame on the sheet.
- What only shows in playback (stutter, a jolt of motion, sense of pace) goes to Lukas as a named point.
