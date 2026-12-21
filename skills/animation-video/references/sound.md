# Sound: voice, pronunciation, music, mix

Read this before the first paid call. Commands and file formats are in `kit\sound\README.md`; this file says what the films so far have taught about good sound. An agent cannot hear the sound. Everything here serves to know anyway what is on the track.

## Order

1. Fix narration and pronunciation list (costs nothing).
2. Choose the voice: the same sentence with three to five voices, measure pace, Lukas chooses by ear (a few cents).
3. Generate takes; each is transcribed and checked word by word.
4. Determine word timings, build the timeline. From here on, the sound is the clock.
5. Music and sound effects, mix, measurement.
6. After the last change to text and pauses: transcript of the finished mix (`sound.py <project> transcript`, see "What is measured and what is not").

Before step 3 the picture works with the preview (estimated timings). A new voice or a changed sentence means new timings; picture changes cost no new take.

## Film without voice

Many short clips run silent or with music only (website header, feed without sound). Then `text` in the script is reading text: it is on screen, the markers in it drive the picture as usual, and the timeline comes from the estimate instead of from takes (header field `no_voice`, see `kit\sound\README.md`). The estimate calculates with speaking pace; reading on screen needs more time (0.5 s plus 0.3 s per word, the page check measures this). Stretch via the pause before the segment, not via longer text. Steps 2 to 4 above are dropped, music and mix stay.

## Voice

- The direction profile is written in English, also for German texts. Why: German pace instructions were ignored (155 to 179 words per minute), the English version hit 142.
- Describe pace as a number and as an attitude ("calm but fluent, about 145 words per minute"). "Slow" leads to overcorrection.
- Takes of 30 to 60 words have the most even pace. Under about 12 words the model talks past the text or reads the direction aloud; then cut after the last script word.
- The mood per segment barely steers the pace. Measure every take; if one is more than 12 % off the target, set the old one aside, re-record at most twice and take the one closest to the target. Solve the rest via pauses. Why: a take of 17 words ran at 181 words per minute; the re-recordings with "unhurried" hit 156 and 164, in English with "slow and deliberate" 190 and 170 (2026-12-11).
- A breath at the end of a take is heard as a word: trim the end.
- Voices of one model family behave differently; the choice applies to the voice, not to the model.
- The voice stays dry: no time stretching (creates phasing), no artificial room, no de-esser, no de-clicker. In the first film Lukas heard exactly that as "distortion in the background". If the length does not fit, shorten pauses or change the text.
- Bad pronunciation is never repaired with effects but re-recorded; a take costs under one cent.

## One voice per role

Every segment is a separate call without memory; the voice can therefore sound different from sentence to sentence, and an agent does not hear it. Measurement on 26 takes of three finished films (2026-12-13): the median pitch of the takes lay up to 2.2 semitones off the median of their film, between two neighbors up to 3.5; pace up to 25 % off, between neighbors up to 32 %. The same voice with the same sentence in a second recording lay up to 3.9 semitones and 37 % off the first.

- The normal case is one speaker for the whole film. A second or third voice is a decision in the script with a reason (conversation between several people, quote from another person, emphasis), not a remedy for a failed take; it goes as `voice` on the segment, with its own direction text in `voice_directions` (`kit\sound\README.md`). Why: Lukas has allowed several voices for emphasis and conversations (2026-12-13); a voice change in the middle of the narration otherwise sounds like a mistake.
- Every role keeps its voice and its direction text across the whole film; within a role everything below applies. The voice profile measures per voice: its own median, jump only against the previous take of the same voice.
- One direction text for all segments of a role. `mood` is a light coloring of the same voice, not a change of role: one base mood for the film, deviations only at turning points and in small steps. Why: the two takes with −25 % pace had moods with pauses and a quiet ending ("a short beat before the last sentence", "ending on a quiet note"), the highest takes of both explainer films "warm, slower" (2026-12-13).
- After `assemble` read the voice profile (`out\_build\voice-profile.json`, warnings also in `sound.json` and in the check report `out\review\report.md`): re-record outliers, at most twice, then take the take closest to the median and the neighbors of its voice. This is how to do it without loss: `sound.py <project> set-aside <id>` stores the take as `takes\<id>.attempt-<n>.flac` (+ `.json`), `sound.py <project> takes` re-records with the same prompt, `assemble` measures; if an earlier attempt is better, `sound.py <project> set-aside <id> <n>` puts it back (the current one becomes an attempt itself; rejected if its transcript no longer matches the text in the script). The last step after the selection is always `assemble`: every take change makes the sound build stale, and `render` aborts until then. A take replaced by a prompt or voice change is likewise stored as an attempt, never overwritten. If a voice has fewer than three takes, there is no median comparison for it (notice line); then only the jump to the previous take of this voice and listening remain. Why: a re-recording is a new throw, not a fine adjustment; in the measurement it scattered more than the takes of one film among each other.
- Re-recording in a correction round: the new take is measured against its neighbors. If it does not fit after two attempts, re-record the neighbors or the paragraph as well; the budget for this belongs in the approval. Why: in the first film four of six takes came from a later round; the step between old and new round is a jump that only the measurement against the neighbor shows (2026-12-13).
- The length of a take did not explain the deviation in the measurement (takes under 9 s speaking time on average 0.92 semitones off the median, longer ones 0.87); no separate rule follows from this.
- What the measurement does not replace: the places with the biggest jumps go into the listening list for Lukas with timestamps. The voice profile does not report loudness and timbre: after the voice chain all takes of a film lay within 2.4 LU, and the spectral centroid varied as much within a take as between takes. Whether Lukas hears exactly these differences has not been compared yet.

## Pronunciation

The most expensive class of errors in the films so far: a name sounded different in two scenes, the AI listening check missed it, the transcription wrote it "correctly", and it took two rounds with Lukas.

- **Before the first take** write a pronunciation list: every proper name, every abbreviation, every foreign word with the intended sound. Clarify with Lukas if there are two common variants (spelled out the German or the English way).
- **The speech synthesis gets the phonetic spelling**, not the written form ("Kwahsir" plus a comparison word for the stress). The spelling on screen stays correct.
- **Sentence structure has a say.** A name directly before the next noun was slurred; at the end of a sentence before a pause it worked. Rather rebuild the sentence than bend the measurement.
- **Direction notes rub off.** A note about one word changed another word spelled similarly. Keep notes as narrow as possible and check the neighboring words too.
- **What occurs several times in the film and matters is measured**, calibrated against reference recordings of the right and the wrong variant, and the build aborts if a take deviates. The kit has no command for it; it is a short script in the project (two of our promo films had one each, the smaller about 40 lines), written as in "Measuring a name" below. Without this measurement the name is a listening point in the delivery, with the timestamp of every occurrence.
- **What cannot be measured** (one-off names, some words) Lukas listens to. These places are listed with timestamps in the delivery. In the series, uncertain proper names appear only on screen and not in the narration.
- **A transcription proves words, not pronunciation.** It wrote mispronounced words correctly and correctly pronounced words wrong.
- **A name the transcription spells differently stays a deviation; it is not explained away.** A take passes the word check only if its transcript matches the display text or the `tts` text word for word (numbers and articles aside). If the transcription writes a correctly spoken name another way (an invented company name, say), the attempt fails, and after `sound.attempts` attempts the segment has no take. A `tts` text spelled the way the transcription writes the name lets the take pass, but it also changes what the voice is told to say: then measure the name (below) or listen to it. In the finished mix, `transcript` shows such a name as a deviation; it goes with its time into the delivery note as a listening point. There is no field for accepted spellings: one was built on 2026-12-21 and withdrawn after three review rounds, because, tied into the overrun cut and the take cache, it accepted wrong takes. Why: without any rule, an agent rebuilt sentences, gave the voice a wrong name and struck two names from the narration to get takes through the check (2026-12-21).

### Measuring a name

1. **Reference recordings with the same voice and the same direction**: the right variant and at least one wrong one (the variant the model tends to, or the other common reading). The model smooths out a deliberately misspelled prompt, so wrong references come from real words of the same voice with the wrong sound, or by splicing parts of recordings. Several recordings per variant, so that the spread within a variant is known.
2. **Cut the word**: the word times `s`/`e` in `timeline.json` are already film time (the segment start is added in). Cut from the mix `out\_build\sound.wav` with them directly; cut from the take `takes\<id>.flac` with `s` and `e` minus the segment's `start`. A few hundredths of a second of margin; the same cut for the references.
3. **Features**: duration of the word, the first two formants (F1, F2) in the middle of the stressed vowel, and pitch (median and course) over the word. Which feature separates depends on the word: a different vowel shows in the formants, a different stress in duration and pitch.
4. **Calibrate thresholds per voice and per word** on the references: they must accept every right reference and demonstrably reject the wrong one. If no feature separates right from wrong references, the method does not work for this word; then it is a listening point. Thresholds do not transfer to another voice or another word; the method does.
5. **The build aborts** when a take lies outside the thresholds: re-record it, never bend the threshold toward the take. The measurement goes into the delivery with its values.

Needs: Python with `praat-parselmouth` (formants and pitch through Praat) and `numpy`; paid are only the reference recordings (one take each). Written from two scripts in our own promo films (2026-12-21); a script that follows this description has not been built from it yet.

## Word timings

Ranking by reliability in our own projects:

1. Local forced alignment against the known text (free, in the kit): the text is fixed, only the timings are searched.
2. A transcription model with stable word timings (2026-10: `google/gemini-3.5-transcribe`).
3. Whisper: timings varied by up to 0.8 seconds between two runs, short words were missing, in long mixes whole passages were missing. Good enough for the word check of takes, not as a clock.

Write out numbers in the narration; the check compares via a normal form, because transcriptions write digits.

## Music

- The sound picture (instrumentation, tempo range, character) follows the axis `music` from the draw in `look.md`; the film chooses the key. Why: two films without this requirement both ended up with felt piano in D major at about 94 BPM (2026-12-13).
- Music and motion are a pair: a picture that jumps, springs or cuts on its markers gets a bed with a pulse, a bed without a rhythm section belongs under a picture that flows. The pair is checked when the look is chosen, where a swap of `music` counts as one of the two swaps the draw allows (`picture.md`, "The look comes from the material and from the draw", step 4); the music prompt then follows the value in `look.md`. Why: the draw picks music and motion independently of each other. The film that drew springy motion and an ambient pad was the one Lukas preferred as a picture, and he said its music did not fit; the brushed jazz under the calmer film from the same brief fit better (2026-12-21). That is one verdict, and he did not say what was wrong with the music: pulse against pad is our reading of it. Whether the music fits stays his call, and the hand-over asks him.
- The prompt names the time structure (quiet intro until second x, entry at y, outro), key, tempo, instrumentation, and leaves the mids free where the voice sits. Ask for instrumental explicitly.
- Generate two to three variants and check each with two different transcription models for voices. Two delivered variants contained spoken ad snippets. One model alone hallucinates whole sentences on instrumental music; only the agreement of two counts.
- Measure the entry in the file and place it in a speech pause, about half a second before the next sentence.
- If the length does not fit: cut on the bar instead of stretching or fading out early. End with a natural outro or a long soft fade (about 3 seconds).
- A synthetic placeholder is not a result; whoever has no music delivers without and says so.
- For music-driven films, choose the track first, then the beat sheet, then the picture.
- Composing music in code that nobody can hear is a risk; a calculation error muted the whole track in someone else's project. If you do: clamp values, check for invalid numbers, measure levels.

## Sound effects

- Every sound effect has a visible cause in the picture and sits on its frame or one frame after.
- Few, varied; one swoosh per element is heard as a template. Rather one upbeat for a group.
- Quiet and smooth under speech. Crackle and grain under the voice sound like distortion.
- Sound effects sit 3 to 6 dB above the music bed and below the voice.

## Mix

| Quantity | Mix target | Acceptance on the finished MP4 |
|---|---|---|
| Integrated loudness | −16 LUFS; the mix warns at more than 0.5 LU deviation | −17 to −15 LUFS, otherwise error |
| True peak | −2.0 dBTP before AAC encoding (it raises by about 0.1 dB); the mix warns above −1.5 | at most −1.0 dBTP, otherwise error |
| Voice over music bed during speech | 11 to 13 dB | none; the value is in the mix report |
| Format | 48 kHz, stereo; this is how the mix writes the audio track | none; the final check does not check sample rate and channel count |

The kit always mixes to −16 LUFS. If a platform demands a different value, that is a separate version after the build and not a script field.

- Lower the bed via a speech mask with short pauses bridged: down shortly before the sentence, hold, back softly. Level-dependent ducking pumped in two films.
- Normalization in two passes with the measured values and linear gain; single-pass it pumps on short films.
- When mixing together, switch off the mixer's automatic level adjustment and set levels yourself.
- A bed that only has energy below 150 Hz is inaudible on a phone.
- Picture and sound: rather sound one frame after the picture event than before; from about 45 ms early it is noticeable.

## What is measured and what is not

The kit measures: wording of every take, pace per take, the voice profile (pace, pitch, loudness and spectral centroid per take against the film's median and against the neighbor; pitch and pace are reported), loudness and peak level (in the mix and in the finished MP4), distance of voice to bed, voices in the music, and on request the wording of the finished mix.

- **Wording of the finished mix**: `sound.py <project> transcript` (or `film.py transcript`) after the last `assemble`, a paid call of about half a cent within the budget. It compares the transcript with the narration of all spoken segments; extra text, such as words the transcription invents in a music pause, counts as a deviation and is printed with its place. Listen to every deviation: a wrong word is a new take; an invented word in a pause or a name the transcription spells differently is not, it goes with its time into the delivery note as a listening point. The check report says whether the transcript belongs to the current `sound.wav` (by its hash); every later change to text or pauses makes a new mix and the transcript stale. The fact check reads the transcript from `out\_build\mix_transcript.json`. Why: until 2026-12-21 this was a script of its own in every project.

One measurement the kit does not make; it is a separate step in the project, and without its result the name goes into the delivery note under "checked by no one" and into Lukas' listening list:

- **Calibrated pronunciation**: a short script in the project as in "Measuring a name" above. Worth it for names that occur several times.

Not measurable and therefore with Lukas: timbre and likability of the voice, stress and intonation, one-off names, whether the music suits the film, whether the mix is pleasant.

AI listening reviewers were the most expensive item in two films (up to 0.78 USD of 1.64) and the least reliable: widely scattering scores, invented defects, mixed-up files in batch requests. If at all, then one file per request, as a hint, and every claim is re-measured before rebuilding. Blind comparisons of two candidates are more robust than scores.

## Costs

Guide values from our own projects (2026-10 to 2026-11): one take 0.002 to 0.04 USD, one music variant about 0.08 USD, one image about 0.14 USD; a 55-second promo film 1.06 to 3.08 USD in total, a 4.5-minute lesson 0.33 USD. The first film with this kit (59 seconds, six takes, three music variants including check, 2026-12) cost 0.29 USD, the English version with the same music another 0.02 USD. The budget is room for quality, not a target.

- The kit's budget guard is a stop limit before the next call and not a hard cap: it calculates with expected prices, the real price is only known after the response. Once all attempts are billed, an overrun is at most the extra price of the last call. A call with an unclear outcome (abort, timeout) stays as an open reservation and counts with the expected price; what it really cost is unknown and is reported as such. A hard limit exists only as a limit on the key at the provider; Lukas sets that.
- The project's own cost log counts, not the key's counter: other runs use the same key. The counter still works as a cross-check (note the value before the first call, compare the increase after each block against the log). It books with a delay: right after a music check it was 0.03 USD behind, two minutes later it matched (2026-12-11).
- Parallel calls on one key were rejected with error 402: call one after another, wait and retry.
- Some calls report no costs; such lines must be marked as estimates in every total.
- At the end of the project, remind Lukas to rotate the key if it was issued new for the project.
