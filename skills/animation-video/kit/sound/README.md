# Sound part of the kit (`kit\sound\`)

Reference for commands, fields and file formats. What good narration and sound look like is in the skill's references.

## Commands

| Command | Cost | Interpreter | writes |
|---|---|---|---|
| `python -X utf8 sound.py <project> preview` | none | 3.12 or 3.14, standard library only | `out\_build\timeline_preview.json` |
| `python -X utf8 sound.py <project> takes` | paid | 3.14 (needs only the standard library + ffmpeg) | `takes\<id>.flac`, `takes\<id>.json`, `takes\<id>.rejected-<hash8>-<n>.flac`, `costs.jsonl` |
| `python -X utf8 sound.py <project> assemble` | none | 3.14 (numpy, torch, transformers) | `timeline.json`, `out\film.vtt`, `out\_build\voice.wav`, `out\_build\sound.wav`, `out\_build\sound.json`; with music/SFX also `out\_build\bed.wav`, `out\_build\premix.wav`. With `no_voice` without takes and without `film.vtt`. Film with no sound at all (no spoken text, no `music`, no `sfx`): no `sound.wav`, `"silent": true`; an old `out\_build\sound.wav` moves to `out\_build\_old\` |
| `python -X utf8 sound.py <project> set-aside <id> [<n>]` | none | 3.12 or 3.14, standard library only | moves `takes\<id>.flac` and `.json` aside as `takes\<id>.attempt-<n>.*` (next free number); with `<n>` it then restores attempt n if its hash matches the script and its stored transcript matches today's text. If a rename fails, everything is undone. Deletes nothing; afterwards the sound build is stale (`status`: "takes changed"), until `assemble` runs |
| `python -X utf8 sound.py <project> status` | none | 3.12 or 3.14, standard library only | nothing; compares `script_hash` in `timeline.json` with the script and `takes_state` (content of the take files) with the takes (see "`status`") |
| `python -X utf8 sound.py <project> transcript` | paid (one transcription, about half a cent) | 3.12 or 3.14 (needs only the standard library + ffmpeg) | `out\_build\mix_transcript.json`, `out\_build\mix_transcript.wav` (16 kHz mono copy that is sent), a line in `costs.jsonl`. Transcribes the finished mix `out\_build\sound.wav` and compares it word by word with the narration of all spoken segments in order (see "Transcript of the finished mix"); exit 0 equal, 1 deviation. Also as `film.py transcript` |
| `python -X utf8 orc.py <project>` | none | any | shows the sum from `costs.jsonl` |
| `music.py <project> generate <prompt.txt> [--variants 3] [--model M]` | paid | any | `assets\music\<prompt>_v<k>.wav` + `<prompt>_v<k>.json` (sidecar file with hash) |
| `music.py <project> check <file> ...` | paid (4 transcriptions per file) | any | `assets\music\check.json` |
| `music.py <project> analyze <file> <from> <to> <min> <max>` | none | 3.14 (librosa) | output only: cut pairs on beats |
| `music.py <project> cut <file> <t1> <t2> <target.wav> [xfade_ms]` | none | numpy | shortened file, 48 kHz |
| `images.py <project> generate <prompts.json> <name> [--model M]` | paid | any, with Pillow | `assets\images\gen\<name>_<k>.png` |
| `images.py <project> cutout <image> <target.png> [--tolerance 18] [--box x0,y0,x1,y1]` | none | 3.14 (numpy, scipy, Pillow) | PNG with alpha |
| `voice_samples.py <project> <Voice> ... [--text "sentence"]` | paid (2 calls per voice) | any | `voice_samples\<Voice>.wav`, `voice_samples\measurement.json` |

`sound.py`: exit 0 = fine (exception `status`, see there), otherwise one line with the reason on stderr (`SOUND_DEBUG=1` shows the traceback). Warnings go to stderr as `WARNING: …` and into the JSON concerned; they do not abort.
If a package is missing, a message with the install command appears. The alignment model is downloaded from Hugging Face on the first `assemble` (wav2vec2-large, over 1 GB), afterwards it loads offline from the cache.

`preview` never writes `timeline.json`, `out\film.vtt` or an MP4. An existing take with the same hash is never paid for again; scenes, markers and picture fields do not go into the hash.

## Fields in the script header that the sound part reads

| Field | Default | Effect |
|---|---|---|
| `title` | `""` | placeholder `{title}` in the direction profile |
| `language` | `de` | transcription language, alignment model, word normal form; number comparison only for `de` |
| `fps` | 30 | field `fps` of the timelines; must be an integer > 0 (29.97 aborts every command with a message) |
| `voice` | `Vindemiatrix` | voice of the TTS model; narrator of the film. A second role is set as `voice` on the segment |
| `voice_directions` | – | `{Voice: direction text or path}`: own direction profile per voice (placeholders as in `direction`); without an entry `direction` applies |
| `direction` | `direction_default.txt` | direction profile as text or path (relative to the project). Placeholders: `{text}` (required), `{mood}`, `{tempo}`, `{language}`, `{pronunciation}`, `{title}` |
| `pronunciation` | `[]` | list of hints, ends up at `{pronunciation}` |
| `lead_in`, `pause`, `lead_out` | 0.6 / 0.55 / 1.2 s | silence before the first segment, between segments (per segment `pause_before`), after the last |
| `budget_usd` | none | stop limit for all paid calls (see "Budget"); must be a finite number > 0, otherwise (also `"NaN"`, `"Infinity"`, text) no paid call |
| `music` | none | `file` (relative to the project), `start` (seconds or marker name; film time at which the file starts, default 0), `gap_db` (voice above the bed during speech, default 12), `pause_gap_db` (in pauses, default 5), `fade_out` (seconds, default 3.5) |
| `sfx` | `[]` | list `{file, marker` or `time, offset, level_db}`; `level_db` relative to the voice, default −12, at most −3; a further 6 dB lower under speech |
| `sound` | see below | models and thresholds |
| `no_voice` | `false` | `true` = film without a voice: `text` is reading text in the picture and is never spoken (see "Film without a voice") |

`sound`: `tts_model` (`google/gemini-3.8-flash-tts`), `stt_model` (`openai/whisper-large-v3`), `target_wpm` (145), `tempo_tolerance` (0.12), `min_words` (12), `attempts` (3), `alignment_model` (`null` = default of the language; stored for `de` and `en`), `alignment_spelling` (`{word: spelling}` for the alignment), voice profile thresholds (see "Voice profile"; `null` switches a message off, it is measured anyway): `voice_profile_pitch_st` (2.0), `voice_profile_tempo` (0.15), `voice_profile_jump_st` (3.0), `voice_profile_jump_tempo` (0.15), `voice_profile_loudness_db` (`null`), `voice_profile_timbre` (`null`).

Segments: `id`, `text` with markers `{name}` before a word, `tts`, `mood`, `voice` (optional: another voice for this role, such as a conversation partner or a quote; otherwise the one from the header), `pause_before`, `duration` (required with `text: ""`). Duplicate markers abort. **`duration` only takes effect with empty text**; on a segment with text it is ignored, and `preview` and `assemble` warn with one line. To hold longer: raise `pause_before` of the following segment or insert a silent segment with `duration`.

## Film without a voice (`"no_voice": true`)

- `text` is reading text; the times come from the same estimate as in the preview (140 WPM, 0.25 s after punctuation).
- `preview`: as usual, but without speech warnings (short segment, tempo); all segments `"silent": true` (nothing is spoken), words and markers stay.
- `takes`: aborts with one line before a key is read or anything is sent.
- `assemble`: needs no takes; `timeline.json` with `"source": "reading_text"` and the same segments, markers and `total` as the preview. Music and sound effects from the header are mixed (no ducking, −16 LUFS); without both, "film with no sound at all" applies: `"silent": true`, no `sound.wav`.
- No subtitles: `out\film.vtt` is not written, an old one moves to `out\_old\`.
- `no_voice` is part of the fingerprint (`status`) and must be `true` or `false`.

## Checks and thresholds

| Check | when | Threshold | Consequence |
|---|---|---|---|
| Short segment | preview, takes | < `min_words` (12) words | warning |
| Duplicate marker, duplicate ID, silent segment without `duration` | all | – | abort |
| Word comparison of take against transcription | takes | word-exact in the comparison form (number word = digit, German only; the sign counts, also with a space (any Unicode whitespace, also a line break): "−5" = "− 5" = "minus fünf" ≠ "5"; a minus between two numbers ("3 − 5") and hyphens in words ("X-5") are not signs; word boundaries between words do not matter, but digits are never strung together: "zwölf" ≠ "eins zwei"; "ein" = "1") | otherwise a new attempt; after `attempts` abort, rejected files stay |
| Overrun | takes | transcript starts with the script and keeps speaking | cut after the last script word (word end, at most 0.35 s further, 20 ms before the next word), 50 ms fade-out; the transcription's words are mapped onto the comparison form as a whole, so "zwei Komma fünf" (2.5) is cut after "fünf". No cut, a rejected attempt instead, if the last word to keep and the first surplus one come from the same transcription word ("Peter-Paul", "5%") or overlap in time, or the word list does not give the transcript's comparison form. |
| Wording of the finished mix | transcript | word-exact against the narration of all spoken segments (comparison form as for the takes); extra text, for example words the transcription invents in a music pause, is a deviation | exit 1, every deviation with the words before it and the time in the mix (`DEVIATION after "…" (about 12.3 s): …`) |
| Mix not current | transcript | no `timeline.json`, `status` stale, `source` not `sound` or `silent` not `false`, or `out\_build\sound.wav` missing; nothing spoken (`no_voice`) | abort before any call |
| Tempo per take | takes, assemble | deviation > `tempo_tolerance` (12 %) from `target_wpm` | warning with measured value |
| Take missing or stale | assemble | hash ≠ script | abort |
| Budget | every send attempt | ledger + expected price > `budget_usd`, or `budget_usd` not a finite number > 0 | abort before the request |
| Frame rate | all | `fps` not an integer > 0 | abort |
| `duration` on a segment with text | preview, assemble | – | warning (no effect) |
| `takes` with `no_voice` | takes | – | abort before any network call |
| Words without alignment | assemble | at least one interpolated word | warning, count in `sound.json` |
| Voice profile per take | assemble (per voice from 3 takes) | pitch > 2.0 semitones or tempo > 15 % from the median of the same voice; jump to the previous take of the same voice > 3.0 semitones or > 15 % tempo (no jump between two voices); under 3 takes a note line instead of the median comparison | warning with take, metric, value, median, point in time; without numpy one line "Voice profile skipped" |
| Loudness | assemble | \|I + 16\| > 0.5 LUFS or TP > −1.5 dBTP; loudnorm not linear | warning |
| Gap voice/bed | assemble with music | > 1.5 dB from `gap_db` | warning |
| Music prompt without time structure `[m:ss` | music generate | – | abort before the call |
| Image prompt without `style` | images generate | – | abort before the call |

## Transcript of the finished mix

`sound.py <project> transcript` (or `film.py transcript`) after the last `assemble`: it needs a `timeline.json` that `status` reports as current, with `source` `sound` and `silent: false`, and `out\_build\sound.wav`, otherwise it aborts with `assemble` as the next step, before any call. The mix goes as a 16 kHz mono copy to `sound.stt_model` in the script's `language`, through the same budget guard as the takes. The target is the narration of all spoken segments in order; a second target uses `tts` where a segment has it (the transcription may write either), but not a mix of both per segment. Every run transcribes anew (about half a cent; there is no cache) and writes `mix_transcript.json` anew.

`film.py` reads the file in the check report and in `final_check.json` → `transcript`: `checked` (same `sound.wav` and compared against today's script, `language` and `sound.stt_model`, with `status` and the number of `deviations`), `stale` with its reason (made for another `sound.wav`, or one of the three changed since: run it again), `not readable` with its reason (no valid JSON, a documented field missing or of the wrong type, or a `status` that does not fit the deviations); the reason stands in `final_check.json` as `reason`, `none` (no transcript: the wording of the mix is not checked). Only for films with spoken narration (a music-only film gets no line); it never changes the exit. Limit: `checked` trusts the stored verdict. It checks the hash of `sound.wav`, the script hash, model, language and the form of the file; it does not compare the stored text again. Only `sound.py <project> transcript` writes the file.

## Voice profile

`voice_profile.py`, called in `assemble` on the processed track of every take (`out\_build\seg_<id>.wav`, as it goes into the mix). Per take: speech time (20 ms frames within 35 dB below the loudest frame), tempo (words per minute of speech time), median pitch (median of the voiced 40 ms windows, autocorrelation 65 to 400 Hz), loudness (ebur128), spectral centroid and share above 2 kHz. Computed per voice (field `voice` of the segment, otherwise the one from the header): against the median of that voice and against its previous take, never across two voices; if a voice has fewer than three takes, instead of the median comparison a line "Voice X: n take(s), under 3 no comparison with the median" appears in the output (there with "Voice profile: " in front) and in the check report. With several voices every warning names the voice. "late" means the take file was created more than 20 minutes after the previous one (re-recording in a later round). Needs numpy (`C:\Python314\python.exe` has it), otherwise one line and on.

Thresholds from 26 takes of three finished films (explainer de and en, one longer explainer for a second project; 2026-12-13):

| Metric | Threshold | Basis |
|---|---|---|
| Pitch against median | 2.0 semitones | 24 of 26 takes below; the two halves of a single take were already 1.2 semitones apart in the median |
| Tempo against median | 15 % | 24 of 26 takes within ±12 %, the other two at −24 and −25 % |
| Pitch jump to the neighbour | 3.0 semitones | largest jump 3.5, then 3.0 and 2.4; noise of one take half up to 3.2 |
| Tempo jump to the neighbour | 15 % | 3 of 23 jumps above (32, 25, 17 %), the next at 13 % |
| Loudness, timbre | no message | after the voice chain all takes of a film within 2.4 LU; the spectral centroid varied within a take (median 11 %, 90 % up to 24 %) as much as between takes |

Whether Lukas hears exactly these differences has not been compared; the thresholds separate outliers from measured noise, not audible from inaudible.

**`out\_build\voice-profile.json`**: `{note, thresholds, median, spread (both for the voice with the most takes), voices: {<voice>: {takes, compared, median: {wpm, f0_hz, lufs, centroid_hz, treble_db}, spread: {wpm, f0_st, lufs, centroid_hz, treble_db: [min, max]}}}, notes: [line], takes: [{id, voice, start_s, words, mood, late, duration_s, speech_time_s, wpm, f0_hz, f0_st (against the median of the same voice), lufs, centroid_hz, treble_db}], warnings: [{take, voice, metric, value, reference, t, text}], script_hash}`; `metric` is `pitch`, `tempo`, `loudness`, `timbre`, `jump_pitch` or `jump_tempo`. Without numpy `{skipped, script_hash}`, likewise on an error in the measurement with "Voice profile not evaluable: …"; the sound build continues in both cases. A take without signal (loudest 20 ms frame below −80 dBFS) gets `speech_time_s: 0`, `wpm: null`, `silent: true` and a note line and stays out of median and jumps. The warnings also appear in `sound.json` → `warnings` (prefixed with "Voice profile:") and in the check report of the picture part, as long as `script_hash` matches the timeline.

## Budget

`budget_usd` is a **stop limit before the next call, not a hard limit**. Before every send attempt this must hold: sum from `costs.jsonl` + expected price ≤ `budget_usd`. **The limit works with expected prices.** Once all attempts are billed, an overrun is at most the extra price of the last call over its expected price (against the fake server: budget 0.02, expected 0.02, actual 0.04 → 0.04 booked, the next call is stopped). **For unclear attempts the actual amount is unknown**: they count only with their reservation, the provider's bill can be higher, and several unclear attempts can also exceed the limit by more than one call. `orc.py <project>` marks such attempts as "actual amount unknown", the STOP LIMIT message as "unknown actual amount". **A hard limit exists only as a limit on the key at the provider** (at OpenRouter: credit limit of the key).

Flow per send attempt (under the lock file `.costs.lock`): check the limit → write a line with `status: "reserved"` and `reserved_usd` (expected price) → send once → complete the line: `completed` with billed costs, `http_<code>` with 0 USD on an error response from the server, or `unclear` on abort, timeout, unreadable response or an audio stream that ends without the end signal `[DONE]`. An unclear line keeps its reservation and so counts in every sum. Retries (on 402, 429, 5xx and network errors; at most 3) are attempts of their own with their own line and their own limit check.

Sum per line: billed costs, otherwise the reserved amount, otherwise (old lines without a reservation) the mean of the model (at least 0.005) or flat TTS 0.02, transcription 0.005, chat 0.10, music 0.10, image 0.25 USD. Expected prices per call: TTS 0.02, transcription 0.005, chat 0.05, music 0.15, image 0.30 USD.

## Caches

| What | reused if equal | otherwise |
|---|---|---|
| Take `takes\<id>.flac` | `hash` (TTS model, voice, complete prompt) | new take; the previous one becomes `takes\<id>.attempt-<n>.flac` (+ `.json`), rejected attempts stay as `.rejected-*`. Re-record with the same prompt: `sound.py <project> set-aside <id>`, then `takes`; restore an earlier attempt: `set-aside <id> <n>` (only if its hash matches the script) |
| Alignment in the take JSON | `alignment_hash` = `<take-hash>\|<model>\|<hash8 of alignment_spelling>` | realigned (local, free) |
| Music `assets\music\<prompt>_v<k>.wav` | hash over prompt, model, seed in `<prompt>_v<k>.json` | generated anew; the old file stays as `<prompt>_v<k>.<old hash8>.wav` (+ `.json`), without a sidecar file as `.old.wav` |
| Voice sample `voice_samples\<Voice>.wav` | `hash` in the entry of `measurement.json` (text, TTS and STT model, finished prompt, voice) | generated anew; the old file stays as `<Voice>.<old hash8>.wav`, its entry moves to `measurement.json` → `old` |

Generated files are stored under their final name (and only then cached) after a check: music and voice samples need a decodable audio stream of at least 1 s (measured is the decoded stream, not the container duration; a voice sample is checked and taken over only after an overrun is trimmed), images must open completely with Pillow, and the detected format must match the extension (`.png` = PNG, `.jpg` = JPEG). Otherwise abort; the file stays as `….broken.wav` or `….broken.png` and is not a cache hit. An existing music cache entry is checked the same way before reuse; if it is broken, it is moved aside as `….broken.wav` and generated anew. `images.py generate` needs Pillow and without it aborts before the paid call with the install command.

`measurement.json`: what counts is `text` per voice. The shared header `text` appears only if all entries have the same text.

## `status` (interface to the picture part)

`python -X utf8 sound.py <project> status` compares the fingerprint of the script with `script_hash` in `timeline.json`:

| Situation | stdout | stderr | Exit |
|---|---|---|---|
| equal | `current` | – | 0 |
| no `timeline.json` | `no timeline.json` | – | 0 |
| different, or `script_hash` missing | – | one line `stale: <reason>` | 1 |
| a file named in `music` or `sfx` is missing | – | `stale: file from music/sfx missing: <path>` | 1 |

An invalid script (for example `fps` 29.97) gives exit 1 with the message from `load`, without `stale:`.
Fingerprint (`script_hash`, 16 hex characters, sha256 over JSON with sorted keys): per segment `id`, `text`, `tts`, `duration`, `pause_before`, `mood`; from the header `lead_in`, `pause`, `lead_out`, `fps`, `voice`, `direction`, `pronunciation`, `language`, `music`, `sfx`, `sound`, `no_voice`; `voice` on the segment and `voice_directions` in the header only if they are set, so adding them did not change the hash of scripts without them. Since the English kit of 2026-12-13 the hash keys are English, so every fingerprint differs from the German tools: projects from before that date keep their hashes because they keep their German copy of the tools. English tools do not open such a project at all (`script.json` missing); a script carried over to the English schema by hand would see every take as stale. Raw values from `script.json` (missing = `null`), except `direction`: it goes in as resolved text (path → file content, empty → `direction_default.txt`), so that a changed direction file makes the timeline stale. Plus, per spoken segment (not with `no_voice`), the take hash, that is the complete spoken request (a `{title}` in the direction profile therefore counts exactly when it is spoken), and the content hash of every file named in `music` and `sfx` (replaced under the same name → stale). Not in it: `scene`, picture fields, `budget_usd`, `checks`.

## Processing

- Take: TTS delivers PCM 24 kHz mono; edge silence trimmed (−50 dB, 30/60 ms left); FLAC 24 kHz.
- Voice chain: soxr to 48 kHz, high-pass 80 Hz, compressor 2:1 from −22 dB, 8/30 ms fades. No reverb, no time stretch, no de-esser.
- Word times: local CTC alignment of the `tts` text, mapped to the display words with difflib. Each contiguous gap of words that were not aligned is split by character count between the neighbours (at the end of the segment up to the take duration); these words carry `"interpolated": true`. Words without letters (digits) drop out of the alignment and are interpolated. Marker = start of the following word.
- Ducking: fixed gain per speech block and per pause (no level-dependent ducking); pauses under 1.4 s bridged; ducking from 0.35 s before the speech starts over 0.3 s, hold 0.2 s, recover over 0.8 s, cosine ramps in dB.
- Loudness: premix in stereo; loudnorm twice, `linear=true`, −16 LUFS, target −2.0 dBTP; `measured_I` from ebur128. If the linear gain would lift the peak above −2 dBTP, first gain + limiter at −3 dBFS. Output 48 kHz stereo, 24 bit. Checked with ebur128.
- Subtitles: WebVTT, one cue per sentence, split at the comma above 84 characters.

## File formats

**Take JSON** `takes\<id>.json`:
`{hash, ok, voice, model, text, tts, duration, words, wpm, tempo_warning, attempts: [{attempt, transcript, status, diff, trimmed_at?, file?}], alignment: [[word, s, e]], alignment_hash}`. `hash` = 16 hex characters over TTS model, voice (the segment's) and complete prompt (with the direction text of that voice); another voice on the segment is therefore a new take, the others stay in the cache. `voice` in the take JSON is the voice of this take; in the cost ledger the note of a take with its own voice carries the name after it (`take s2 v1 (Guest)`). `alignment_hash` = `<hash>|<model>|<hash8 of alignment_spelling>`. On failure only `{hash, ok: false, attempts}`.

**`timeline.json` / `timeline_preview.json`**: as in the contract; `source` is `sound` or `preview`, with `no_voice` in assemble `reading_text`. In addition at the top level `script_hash` (see "`status`"), with `source: sound` also `takes_state` (sha256-16 over the take files; `status` reports "takes changed" if the takes have changed since the assemble), and `silent`: `true` = film without spoken text (no narration or `no_voice`), without music and without sound effects, then there is no `sound.wav`; otherwise `false`, and `assemble` aborts if no new `sound.wav` was created (`timeline.json` then stays unchanged). Words with an interpolated time also carry `"interpolated": true`; for aligned words the field is missing.

**`out\_build\sound.json`**:
`{note: "Sound measured (ebur128, RMS), not listened to.", total_s, silent, script_hash, interpolated_words: {total, <id>: n}, voice_profile: {file, skipped, warnings (count)}, loudness (null for a silent film): {I_LUFS, LRA_LU, TP_dBTP}, normalization: {pre_limiter, normalization_type, input_I, input_TP}, tempo_per_take: {<id>: {wpm, target_wpm, deviation, warning}}, mix: null | {gap_set_db, gap_speech_db, gap_pause_db, pause_measured_s, voice_rms_db, music: {file, start_s, gap_db, pause_gap_db, fade_out_s, regions: [{kind, from, to, gain_db}]}, sfx: [{file, start_s, level_below_voice_db, under_speech}]}, costs_usd: {total, billed, estimated, calls}, warnings: []}`.
Gap = RMS of the voice over the spoken segments minus RMS of the bed over the same places (or over the pauses after recovering, without the fade-out).

**`out\_build\mix_transcript.json`**: `{note, file: "out/_build/sound.wav", sha256 (of sound.wav, 64 hex), transcribed_at, compared_with: {script_hash, language, stt_model} (the only place of these values, defaults resolved: what the verdict was compared against; film.py reports the file stale when one differs today), status: equal | deviation, deviations: [{kind: different | missing | extra text, expected, heard, after (up to four words of the narration before the place, comparison form), word (index in the narration), t (seconds in the mix: start of the first transcription word of the place, mapped as for the overrun cut; null without word times or when the word list does not give the transcript's comparison form)}], transcript, words: [{word, start, end}]}`; film.py requires every field with its type.

**`costs.jsonl`**: per send attempt one line `{t, id, model, kind (tts|stt|chat|music|image), status (reserved|completed|unclear|http_<code>), reserved_usd, gen_id, cost_usd (null = unknown), note, error?}`. Lines of older states without `status` are still read.

**`assets\music\check.json`**: per file `{transcripts: {"<model>|<language>": text}, suspected_voice, confirmed_voice, note}`. `suspected_voice` = some model heard words; `confirmed_voice` = two different models heard words.

## Key

Order: environment variable `OPENROUTER_API_KEY`, file from `OPENROUTER_SECRETS_FILE`, first `.secrets\.env.txt` above the project folder (line `OPENROUTER_API_KEY=`). Read only once a call has passed the budget; never printed. Redaction happens in one place (`orc.Client._scrub`): every response (JSON, headers, stream chunks) and every error message, before any of it goes into `costs.jsonl`, a take JSON or the console. `OPENROUTER_BASE_URL` and `ORC_PAUSE_S` serve the tests.

## Tests

`python -X utf8 -m unittest discover -s kit\tests -p "test_sound_*.py"` (offline; the assemble test needs `C:\Python314\python.exe` and the course takes, otherwise it skips itself; `SOUND_TEST_TAKES`, `SOUND_TEST_PY312`, `SOUND_TEST_PY314`, `SOUND_TEST_TMP` override the paths; `SOUND_TEST_SOUND_DIR` points the tests at another state of `kit\sound`, to show them red against an old state).

## Run live (first real film, 2026-12-11, German and English)

`sound.py takes` (TTS and transcription, 17 recordings), `music.py generate` (3 variants), `music.py check` (Whisper and Deepgram Nova-3), `assemble` with a music bed, the alignment model for `de` and for `en`. 52 attempts in two projects, 0.30 USD, no unclear attempt, no HTTP error; the increase on the key matched the ledgers to under 0.001 USD. Observed:

- The music model delivers MP3 (44.1 kHz, 192 kbit/s) under the name `.wav`. `assemble` reads it anyway; extension and content do not match.
- Music cost 0.08 USD per variant (reserved 0.15), length 60 to 65 s for a requested 60 s. Deepgram costs 0.0043 to 0.0047 USD per call, just under the reservation of 0.005; Whisper 0.00005 to 0.0005.
- Two of three music variants contained voices that both models heard; in the third only Whisper heard words (suspected, not confirmed).
- The mood setting does not steer the tempo reliably (133 to 190 words per minute at a target of 145); the kit has no tempo control (see `references\sound.md`, "Voice").
- In the music bed the level in speech pauses was 2 to 4 dB below the voice instead of the set 5 (`pause_gap_db`), without a warning.
- The English alignment model loaded offline from the cache (only configuration and `model.safetensors` needed) and aligned 121 words without interpolation.
- `orc.Client._paid` retries by itself after an unclear attempt (up to 3 attempts, each with its own line and limit check). If you want to stop after the first unclear attempt, do not use `sound.attempts` for it; only the budget controls that. Did not occur in the run.
- There was no command for transcribing the finished mix; in the project it was a 40-line script around `orc.Client.stt`. Since 2026-12-21 it is `sound.py <project> transcript`.

## Not run live (only checked against a fake HTTP server)

- `orc.Client.chat` against the real OpenRouter service.
- `sound.py transcript` (2026-12-21): only against the fake server; whether Whisper accepts the 16 kHz copy of a long mix in one request and how it places word times in music pauses is open.
- The overrun cut in `sound.py takes` (no take spoke beyond the text).
- `images.py generate` (image model, response shape `images[0].image_url`).
- `voice_samples.py`.
- `music.py analyze` and `music.py cut` on real music; `images.py cutout` only on a synthetic motif.
