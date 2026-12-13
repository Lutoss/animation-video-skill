// Deterministischer Bild-Renderer: lädt index.html in Headless-Chromium, ruft window.renderFrame(t) je Bild auf,
// nimmt per CDP einen Screenshot und leitet PNGs an FFmpeg (Herkunft: Lektions-Baukasten und Video B, verallgemeinert).
// Breite, Höhe und fps kommen aus dem Drehbuch in daten.js. Aufruf (film.py macht das):
//   node render.mjs <daten.js> <projektordner> bilder  <spec.json>         Standbilder  spec {bilder:[{t, datei, skala?, clip?}]}
//   node render.mjs <daten.js> <projektordner> video   <out.mp4> <n0> <n1> Videoabschnitt Bild n0 bis n1-1 (H.264, ohne Ton)
//   node render.mjs <daten.js> <projektordner> pruefen <out.json> [jedes-bild]  Seitenprüfung (pruefung.js), JSON; Raster oder jedes Bild
//   node render.mjs <daten.js> <projektordner> boegen  <spec.json>         Kontaktbögen/Streifen  spec {boegen:[{datei, titel, spalten, kacheln:[{t|png, label, skala?, clip?}]}]}
//   node render.mjs <daten.js> <projektordner> hash    <out.json> <t,t,..> [ordner]  Determinismus: zwei Seiten, zweite in umgekehrter
//                                                                          Reihenfolge; bei Abweichung Differenzbild und Bereich in [ordner]
//   node render.mjs - - shot <datei.html> <out.png> [breite] [hoehe]      Screenshot einer beliebigen lokalen Seite
// Exit: 0 gut, 2 Seitenfehler/FFmpeg-Fehler, 3 Fehler in der Seite (Aufbau oder Bild; Meldung mit Datei und Zeile),
//       4 Aufruf falsch, 5 Chromium fehlt.
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import path from 'node:path';
import fs from 'node:fs';

const [daten, projekt, mode, ...rest] = process.argv.slice(2);
const here = path.dirname(fileURLToPath(import.meta.url));
const ARGS = ['--force-device-scale-factor=1', '--hide-scrollbars', '--font-render-hinting=none', '--disable-lcd-text',
  '--allow-file-access-from-files', '--disable-gpu-driver-bug-workarounds',
  '--disable-gpu'];   // ohne: sporadische Abweichungen in skalierten Canvas und Verläufen beobachtet; Ursache vermutet (references\render.md, 11.12.2026)
if (!mode) { console.error('Aufruf: node render.mjs <daten.js> <projekt> <modus> ...'); process.exit(4); }

// Fehler aus der Seite (z. B. ReferenceError in szenen.js beim Rendern eines Bilds) mit Datei, Zeile und Stack melden, Exit 3
function seitenFehler(e) {
  const s = String(e && e.stack || e).replace(/^page\.evaluate: /, '').replace(/file:\/\/\/[^\s)]*\//g, '');
  console.error('FEHLER in der Seite (szenen.js, stil.css oder Daten):\n' + s.split('\n').slice(0, 12).join('\n'));
  process.exit(3);
}
process.on('unhandledRejection', seitenFehler);
process.on('uncaughtException', seitenFehler);

let browser;
try { browser = await chromium.launch({ args: ARGS }); }
catch (e) {
  if (/Executable doesn't exist|browserType\.launch/.test(String(e))) {
    console.error(`Chromium fehlt (Playwright-Browser nicht installiert): cd "${here}" && npx playwright install chromium`);
    process.exit(5);
  }
  throw e;
}
let pageErrors = 0;

if (mode === 'shot') {
  const [datei, out, w, h] = rest;
  const page = await browser.newPage({ viewport: { width: parseInt(w || '1920'), height: parseInt(h || '1080') }, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.resolve(datei)).href);
  await page.waitForTimeout(400);
  await page.screenshot({ path: out });
  await browser.close();
  process.exit(0);
}

// daten.js ist "window.FILM = {...};" -> Größe und fps ohne Browser lesen
const txt = fs.readFileSync(daten, 'utf-8');
const FILM = JSON.parse(txt.slice(txt.indexOf('=') + 1, txt.lastIndexOf(';')));
const W = FILM.drehbuch.breite, H = FILM.drehbuch.hoehe, FPS = FILM.drehbuch.fps;

async function oeffneFilm() {
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.error('[seite]', m.text()); });
  page.on('pageerror', e => { pageErrors++; console.error('[seitenfehler]', e.message); });
  page.on('requestfailed', r => { pageErrors++; console.error('[nicht geladen]', decodeURI(r.url())); });
  let pu = pathToFileURL(path.resolve(projekt)).href; if (!pu.endsWith('/')) pu += '/';
  const q = new URLSearchParams({ daten: pathToFileURL(path.resolve(daten)).href, projekt: pu });
  await page.goto(pathToFileURL(path.join(here, 'index.html')).href + '?' + q.toString());
  await page.waitForFunction(() => window.READY === true || window.FEHLER, null, { timeout: 120000 });
  const fehler = await page.evaluate(() => window.FEHLER);
  if (fehler) { console.error('Aufbau fehlgeschlagen:', fehler); await browser.close(); process.exit(3); }
  const cdp = await page.context().newCDPSession(page);
  let lastSig = null, lastKey = null, lastBuf = null;
  const st = { reused: 0, grabbed: 0 };
  // ein Bild zur Zeit t; gleiche Signatur und gleicher Ausschnitt -> letzter Puffer wird wiederverwendet
  async function grab(t, { skala = 1, clip = null, frisch = false } = {}) {
    const sig = await page.evaluate(tt => window.renderFrame(tt), t);
    const c = clip || { x: 0, y: 0, width: W, height: H };
    const key = JSON.stringify([c, skala]);
    if (!frisch && sig === lastSig && key === lastKey && lastBuf) { st.reused++; return lastBuf; }
    await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    const { data } = await cdp.send('Page.captureScreenshot', {
      format: 'png', optimizeForSpeed: true, captureBeyondViewport: false, clip: { ...c, scale: skala } });
    lastSig = sig; lastKey = key; lastBuf = Buffer.from(data, 'base64'); st.grabbed++;
    return lastBuf;
  }
  return { page, grab, st };
}

const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

// Bogen: Kacheln (PNG-Puffer + Beschriftung) in einem Raster, Beschriftung eingebrannt
async function komponiere(kacheln, { titel = '', spalten = 4, datei }) {
  const kw = Math.max(...kacheln.map(k => k.w));
  const gap = 12, sp = Math.min(spalten, kacheln.length);
  const breite = sp * kw + (sp + 1) * gap;
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>
    body{margin:0;background:#202124;color:#e8eaed;font:600 18px/1.25 "Segoe UI",Arial,sans-serif;width:${breite}px}
    h1{font-size:20px;margin:0;padding:${gap}px ${gap}px 0}
    .g{display:grid;grid-template-columns:repeat(${sp},${kw}px);gap:${gap}px;padding:${gap}px}
    figure{margin:0} img{display:block;width:${kw}px;height:auto;outline:1px solid #5f6368}
    figcaption{padding-top:4px;font-weight:400;font-size:16px;white-space:nowrap;overflow:hidden}
    figcaption b{color:#fbbc04;font-weight:700}</style></head><body>
    ${titel ? `<h1>${esc(titel)}</h1>` : ''}<div class="g">${kacheln.map(k =>
      `<figure><img src="data:image/png;base64,${k.buf.toString('base64')}"><figcaption>${k.label}</figcaption></figure>`).join('')}</div></body></html>`;
  const p = await browser.newPage({ viewport: { width: breite, height: 400 }, deviceScaleFactor: 1 });
  await p.setContent(html, { waitUntil: 'load' });
  fs.mkdirSync(path.dirname(datei), { recursive: true });
  await p.screenshot({ path: datei, fullPage: true });
  await p.close();
}

function pngGroesse(buf) { return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) }; }

if (mode === 'bilder') {
  const spec = JSON.parse(fs.readFileSync(rest[0], 'utf-8'));
  const { grab } = await oeffneFilm();
  for (const b of spec.bilder) {
    fs.mkdirSync(path.dirname(b.datei), { recursive: true });
    fs.writeFileSync(b.datei, await grab(b.t, { skala: b.skala || 1, clip: b.clip, frisch: true }));
  }
} else if (mode === 'video') {
  const [out, a, b] = rest;
  const n0 = parseInt(a), n1 = parseInt(b);
  const { grab, st } = await oeffneFilm();
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
    '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-tune', 'animation',
    '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
    '-x264-params', `keyint=${2 * Math.round(FPS)}:min-keyint=${Math.round(FPS)}`, '-r', String(FPS), out],
    { stdio: ['pipe', 'inherit', 'inherit'] });
  let ffFehler = null;
  ff.on('error', e => { ffFehler = e; });
  ff.stdin.on('error', e => { ffFehler = e; });
  const t0 = Date.now();
  for (let n = n0; n < n1; n++) {
    if (ffFehler) break;
    const buf = await grab(n / FPS);
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if ((n - n0) % 150 === 0) console.log(`${path.basename(out)} Bild ${n}/${n1} ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  }
  ff.stdin.end();
  const code = await new Promise(r => ff.on('close', r));
  if (code !== 0 || ffFehler) { console.error('ffmpeg Exit', code, ffFehler ? String(ffFehler) : ''); pageErrors++; }
  console.log(`${path.basename(out)} fertig: ${n1 - n0} Bilder, ${st.reused} wiederverwendet, ${((Date.now() - t0) / 1000).toFixed(1)} s`);
} else if (mode === 'pruefen') {
  const { page } = await oeffneFilm();
  const r = await page.evaluate(jb => window.Pruefung.alle({ jedesBild: jb }), rest[1] === 'jedes-bild');
  fs.writeFileSync(rest[0], JSON.stringify(r, null, 1), 'utf-8');
} else if (mode === 'boegen') {
  const spec = JSON.parse(fs.readFileSync(rest[0], 'utf-8'));
  const { grab } = await oeffneFilm();
  for (const bg of spec.boegen) {
    const kacheln = [];
    for (const k of bg.kacheln) {
      const buf = k.png ? fs.readFileSync(k.png) : await grab(k.t, { skala: k.skala || bg.skala || 0.25, clip: k.clip, frisch: true });
      const g = pngGroesse(buf);
      kacheln.push({ buf, label: k.label, w: k.anzeige_breite || bg.anzeige_breite || g.w });
    }
    await komponiere(kacheln, { titel: bg.titel, spalten: bg.spalten || 4, datei: bg.datei });
    console.log('Bogen', bg.datei);
  }
} else if (mode === 'hash') {
  // rest: <out.json> <t,t,..> [bildordner]  Bei Abweichung: Differenzbild und Bereich (A | B) in den Bildordner
  const [out, liste, bildordner] = rest;
  const ts = liste.split(',').map(Number);
  const sha = buf => createHash('sha256').update(buf).digest('hex');
  const a = await oeffneFilm();
  const h1 = {}, bufA = {};
  for (const t of ts) { bufA[t] = await a.grab(t, { frisch: true }); h1[t] = sha(bufA[t]); }
  await a.page.close();
  const b = await oeffneFilm();                       // frische Seite, umgekehrte Reihenfolge
  const h2 = {}, bufB = {};
  for (const t of [...ts].reverse()) { bufB[t] = await b.grab(t, { frisch: true }); h2[t] = sha(bufB[t]); }
  const verschieden = ts.filter(t => h1[t] !== h2[t]);
  // Sichtbarkeitsschwelle: höchstens 2 Farbstufen auf höchstens max(0,01 % der Fläche, 64 Pixel) gelten als nicht sichtbar,
  // egal woher sie kommen (1080p: 207 Pixel; Anlass: hub-Einstieg mit 1 Pixel/1 Stufe). Alles darüber ist ein Fehler
  const details = [], rauschen = [], RAUSCHEN = 2, RAUSCHEN_ANTEIL = 0.0001, RAUSCHEN_MIN = 64;
  if (verschieden.length) {
    const ordner = bildordner || path.join(path.dirname(out), '..', 'pruefung');
    fs.mkdirSync(ordner, { recursive: true });
    const dp = await browser.newPage({ viewport: { width: 400, height: 300 }, deviceScaleFactor: 1 });
    for (const t of verschieden) {
      // im Browser vergleichen: Bereich, Pixelzahl, größte Abweichung; Differenzbild = Bild A blass, abweichende Pixel rot
      const r = await dp.evaluate(async ([sa, sb, vor]) => {
        const lade = s => new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.src = 'data:image/png;base64,' + s; });
        const [ia, ib] = await Promise.all([lade(sa), lade(sb)]);
        const w = ia.width, h = ia.height;
        const ca = document.createElement('canvas'); ca.width = w; ca.height = h; const xa = ca.getContext('2d'); xa.drawImage(ia, 0, 0);
        const cb = document.createElement('canvas'); cb.width = w; cb.height = h; const xb = cb.getContext('2d'); xb.drawImage(ib, 0, 0);
        const A = xa.getImageData(0, 0, w, h), B = xb.getImageData(0, 0, w, h), D = xa.createImageData(w, h);
        let n = 0, max = 0, x0 = w, y0 = h, x1 = -1, y1 = -1;
        for (let i = 0; i < A.data.length; i += 4) {
          const d = Math.max(Math.abs(A.data[i] - B.data[i]), Math.abs(A.data[i + 1] - B.data[i + 1]), Math.abs(A.data[i + 2] - B.data[i + 2]));
          const g = (A.data[i] + A.data[i + 1] + A.data[i + 2]) / 3 * 0.35 + 160;
          if (d) { n++; max = Math.max(max, d); const p = i / 4, x = p % w, y = (p - x) / w; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
            D.data[i] = 255; D.data[i + 1] = D.data[i + 2] = Math.max(0, 200 - 8 * d); } else { D.data[i] = D.data[i + 1] = D.data[i + 2] = g; }
          D.data[i + 3] = 255;
        }
        const cd = document.createElement('canvas'); cd.width = w; cd.height = h; cd.getContext('2d').putImageData(D, 0, 0);
        const bw = x1 - x0 + 1, bh = y1 - y0 + 1, pad = 8;
        const cx = document.createElement('canvas'); cx.width = 2 * bw + 3 * pad; cx.height = bh + 2 * pad;
        const xx = cx.getContext('2d'); xx.fillStyle = '#202124'; xx.fillRect(0, 0, cx.width, cx.height);
        xx.drawImage(ca, x0, y0, bw, bh, pad, pad, bw, bh); xx.drawImage(cb, x0, y0, bw, bh, 2 * pad + bw, pad, bw, bh);
        return { pixel: n, flaeche: w * h, max, bereich: [x0, y0, x1, y1], diff: cd.toDataURL('image/png').split(',')[1], ab: cx.toDataURL('image/png').split(',')[1] };
      }, [bufA[t].toString('base64'), bufB[t].toString('base64')]);
      // unter der Sichtbarkeitsschwelle: keine Abweichung, nur vermerkt
      if (r.max <= RAUSCHEN && r.pixel <= Math.max(RAUSCHEN_ANTEIL * r.flaeche, RAUSCHEN_MIN)) { rauschen.push({ t, pixel: r.pixel, anteil: r.pixel / r.flaeche, max_abweichung: r.max }); continue; }
      const name = `determinismus_t${t.toFixed(3)}`;
      fs.writeFileSync(path.join(ordner, name + '_diff.png'), Buffer.from(r.diff, 'base64'));
      fs.writeFileSync(path.join(ordner, name + '_bereich_A_B.png'), Buffer.from(r.ab, 'base64'));
      details.push({ t, pixel: r.pixel, max_abweichung: r.max, bereich: r.bereich, diff: name + '_diff.png', bereich_bild: name + '_bereich_A_B.png' });
    }
    await dp.close();
  }
  const abw = details.map(d => d.t);
  fs.writeFileSync(out, JSON.stringify({ zeiten: ts, gleich: abw.length === 0, hashes_gleich: verschieden.length === 0, abweichend: abw, details, rauschen, hash: h1 }, null, 1), 'utf-8');
} else {
  console.error('unbekannter Modus', mode); await browser.close(); process.exit(4);
}
await browser.close();
if (pageErrors) { console.error(`${pageErrors} Seitenfehler`); process.exit(2); }
