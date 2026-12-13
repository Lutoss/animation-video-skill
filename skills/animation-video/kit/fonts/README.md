# Fonts in the kit

Free fonts for films, each with its licence file `OFL.txt` in the same folder. `film.py new` copies the folders
to `<project>\assets\fonts\<family>\` and overwrites nothing that is already there. A font file leaves
its folder only together with `OFL.txt` (Lukas, 2026-12-10; occasion: in the field test an agent copied font files
without the licence text from another project).

Source of all files: `https://github.com/google/fonts`, branch `main`, folder `ofl/<family>/`, retrieved on
2026-12-10. Licence: SIL Open Font License 1.1 (free for films and commercial use; do not sell the font itself
on its own, include `OFL.txt` when passing the files on). Checked on the files (fontTools 4.66.1): axes
as below, and every file contains ä ö ü ß Ä Ö Ü „ “ –.

## Instrument Sans (`instrumentsans\`)

Plain, modern grotesque with clear shapes: default for title, text and labels, the template uses
it. Variable: `wght` 400–700, `wdth` 75–100 (`font-stretch` 75 % to 100 %); no weight below 400.

| File | in the repo | sha256 |
|---|---|---|
| `InstrumentSans-Variable.ttf` | `InstrumentSans[wdth,wght].ttf` | `b24f1812584816958afcf22e22d08e44318c5e51651e25d2438efdde389b33b1` |
| `InstrumentSans-Italic-Variable.ttf` | `InstrumentSans-Italic[wdth,wght].ttf` | `a74203cc5066a3b2f8de1a7b0887ef897773c2319dc86c911f8e85350cde0d07` |

```css
@font-face { font-family: "Instrument Sans"; src: url("assets/fonts/instrumentsans/InstrumentSans-Variable.ttf") format("truetype");
  font-weight: 400 700; font-stretch: 75% 100%; font-style: normal; font-display: block; }
@font-face { font-family: "Instrument Sans"; src: url("assets/fonts/instrumentsans/InstrumentSans-Italic-Variable.ttf") format("truetype");
  font-weight: 400 700; font-stretch: 75% 100%; font-style: italic; font-display: block; }
```

## Instrument Serif (`instrumentserif\`)

Narrow, elegant display serif: for a quote, a headline or a calm contrast to Instrument Sans, not
for body text or small labels. Static, only 400 (the browser would fake bold).

| File | in the repo | sha256 |
|---|---|---|
| `InstrumentSerif-Regular.ttf` | `InstrumentSerif-Regular.ttf` | `498efd461f6ddfcb7a111bf9a565709d2085d48201d501ead960d93e84ffbb88` |
| `InstrumentSerif-Italic.ttf` | `InstrumentSerif-Italic.ttf` | `08939b8bdf534afec24ae0ef5e03f948940cd9a8fe08e7fecbad040e62327385` |

```css
@font-face { font-family: "Instrument Serif"; src: url("assets/fonts/instrumentserif/InstrumentSerif-Regular.ttf") format("truetype");
  font-weight: 400; font-style: normal; font-display: block; }
@font-face { font-family: "Instrument Serif"; src: url("assets/fonts/instrumentserif/InstrumentSerif-Italic.ttf") format("truetype");
  font-weight: 400; font-style: italic; font-display: block; }
```

## JetBrains Mono (`jetbrainsmono\`)

Readable monospace font for code, commands, file names and columns of numbers. Variable: `wght` 100–800; no
italic in the kit.

| File | in the repo | sha256 |
|---|---|---|
| `JetBrainsMono-Variable.ttf` | `JetBrainsMono[wght].ttf` | `48715a42ec242c21e9f02692891e147d022299a52e48d5e413e1a942193ffeda` |

```css
@font-face { font-family: "JetBrains Mono"; src: url("assets/fonts/jetbrainsmono/JetBrainsMono-Variable.ttf") format("truetype");
  font-weight: 100 800; font-style: normal; font-display: block; }
```

## Added on 2026-12-13: Caveat, Oswald, Bitter, Fraunces

So that every value of the axis `type` in the look draw can be built from the kit (`handwritten_notes` and `display_face` were
drawn without a matching font being there). Download approved by Lukas on 2026-12-13, only for these four
families. Source: `https://github.com/google/fonts`, commit `97b86ff6f36da243cc5de16185f9e82eebec2970` (state of
`main` on 2026-12-13), folder `ofl/<family>/`, address per file
`https://raw.githubusercontent.com/google/fonts/97b86ff6f36da243cc5de16185f9e82eebec2970/ofl/<family>/<file in the repo>`.
Checked in the download folder before taking them over: file header TrueType, `OFL.txt` names "SIL OPEN FONT LICENSE Version 1.1"
and the family, cmap contains ä ö ü ß Ä Ö Ü „ “ (fontTools), and rendered in Chromium with its own glyphs for
„Größe Übermaß: Ärger, Öl, äöü ß ÄÖÜ „Grüße““ (German test string).

### Caveat (`caveat\`)

Handwriting, loose and readable: notes, side remarks, a personal tone; not for long texts. Variable:
`wght` 400–700.

| File | in the repo | sha256 |
|---|---|---|
| `Caveat-Variable.ttf` | `Caveat[wght].ttf` | `0bdb6b660482d31531b3945849fba5916b3ef8695da7024a9e6b9ee3c4157988` |
| `OFL.txt` | `OFL.txt` | `1f9d81d094273d82f3898a1ee8b598a717d050ecbf5ff7bede105b704880157b` |

```css
@font-face { font-family: "Caveat"; src: url("assets/fonts/caveat/Caveat-Variable.ttf") format("truetype");
  font-weight: 400 700; font-style: normal; font-display: block; }
```

### Oswald (`oswald\`)

Condensed, strong display face: lines in capitals, large numbers, posters. Variable: `wght` 200–700; no italic.

| File | in the repo | sha256 |
|---|---|---|
| `Oswald-Variable.ttf` | `Oswald[wght].ttf` | `5b38c246e255a12f5712d640d56bcced0472466fc68983d2d0410ec0457c2817` |
| `OFL.txt` | `OFL.txt` | `0fd731a904b729a4e02eaf5e8ebd06783edd9abe400e8882760160230675b652` |

```css
@font-face { font-family: "Oswald"; src: url("assets/fonts/oswald/Oswald-Variable.ttf") format("truetype");
  font-weight: 200 700; font-style: normal; font-display: block; }
```

### Bitter (`bitter\`)

Slab serif, sturdy and readable at small sizes too: text, titles, labels with a down-to-earth tone. Variable: `wght` 100–900,
with italic. (The file names "Bitter Thin" as its family internally; the name in the `@font-face` is what counts.)

| File | in the repo | sha256 |
|---|---|---|
| `Bitter-Variable.ttf` | `Bitter[wght].ttf` | `ef2b9a711fb02f1e5823b34da1b7450e0fc76793b7d733a8b41006e24916d4a7` |
| `Bitter-Italic-Variable.ttf` | `Bitter-Italic[wght].ttf` | `5e6e0af503171c9d7b4be7a22c16f474d7a638cf83a80051d825bcc58d664bc3` |
| `OFL.txt` | `OFL.txt` | `152a1e283e23b42c4940da4c72f2f5bebaa17969cb77c76d7af05903846006f1` |

```css
@font-face { font-family: "Bitter"; src: url("assets/fonts/bitter/Bitter-Variable.ttf") format("truetype");
  font-weight: 100 900; font-style: normal; font-display: block; }
@font-face { font-family: "Bitter"; src: url("assets/fonts/bitter/Bitter-Italic-Variable.ttf") format("truetype");
  font-weight: 100 900; font-style: italic; font-display: block; }
```

### Fraunces (`fraunces\`)

Display face with character (soft, old-style serif): large titles, quotes, a warm or playful tone. Variable:
`wght` 100–900, `opsz` 9–144, plus `SOFT` 0–100 and `WONK` 0–1 through `font-variation-settings`; with italic.

| File | in the repo | sha256 |
|---|---|---|
| `Fraunces-Variable.ttf` | `Fraunces[SOFT,WONK,opsz,wght].ttf` | `177ff6c0f14e5550a3c624247cd1189611d4eb65d000b14944c63d967958abbb` |
| `Fraunces-Italic-Variable.ttf` | `Fraunces-Italic[SOFT,WONK,opsz,wght].ttf` | `b24448c43702fac4ee856781d461a0dfba8d8e594b6e8e190234b75fed2c0e01` |
| `OFL.txt` | `OFL.txt` | `bdf4c22802eaf804f998195871c6b8938aac2ac14b2d78a8bd66a6f1eced833b` |

```css
@font-face { font-family: "Fraunces"; src: url("assets/fonts/fraunces/Fraunces-Variable.ttf") format("truetype");
  font-weight: 100 900; font-style: normal; font-display: block; }
@font-face { font-family: "Fraunces"; src: url("assets/fonts/fraunces/Fraunces-Italic-Variable.ttf") format("truetype");
  font-weight: 100 900; font-style: italic; font-display: block; }
```

To include a font: copy the block into `style.css`, then for example `--font: "Instrument Sans";`. No generic family like
`sans-serif` behind it; that could not be checked for fallback.
