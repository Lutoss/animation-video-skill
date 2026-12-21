// Deterministic frame renderer: loads index.html in headless Chromium, calls window.renderFrame(t) per frame,
// takes a screenshot over CDP and pipes the PNGs to FFmpeg (origin: lesson kit and video B, generalised).
// Width, height and fps come from the script in data.js. Usage (film.py does this):
//   node render.mjs <data.js> <project> frames <spec.json>               stills  spec {frames:[{t, file, scale?, clip?}]}
//   node render.mjs <data.js> <project> video  <out.mp4> <n0> <n1>        video part, frames n0 to n1-1 (H.264, no sound)
//   node render.mjs <data.js> <project> check  <out.json> [every-frame]   page check (checks.js), JSON; grid or every frame
//   node render.mjs <data.js> <project> sheets <spec.json>               contact sheets/strips  spec {sheets:[{file, title, columns, tiles:[{t|png, label, scale?, clip?}]}], frames?: as in mode frames}
//   node render.mjs <data.js> <project> hash   <out.json> <t,t,..> [folder]  determinism: two pages, the second in reverse
//                                                                        order; on a difference, diff image and region in [folder]
//   node render.mjs - - shot <file.html> <out.png> [width] [height]      screenshot of any local page
// Exit: 0 good, 2 page errors/FFmpeg error, 3 error in the page (build or frame; message with file and line),
//       4 wrong usage, 5 Chromium missing.
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import path from 'node:path';
import fs from 'node:fs';

const [dataFile, project, mode, ...rest] = process.argv.slice(2);
const here = path.dirname(fileURLToPath(import.meta.url));
const ARGS = ['--force-device-scale-factor=1', '--hide-scrollbars', '--font-render-hinting=none', '--disable-lcd-text',
  '--allow-file-access-from-files', '--disable-gpu-driver-bug-workarounds',
  '--disable-gpu',    // without it: sporadic differences observed in scaled canvases and gradients; cause suspected (references\render.md, 2026-12-11)
  '--disable-partial-raster'];   // rasterise every frame completely: without grain, the edge under an element changed per frame differed
                                 // from the reference (up to 21 steps); with the flag equal, render time unchanged (test_picture_partial_raster, 2026-12-13)
if (!mode) { console.error('Usage: node render.mjs <data.js> <project> <mode> ...'); process.exit(4); }

// Errors from the page (e.g. ReferenceError in scenes.js while rendering a frame) with file, line and stack, exit 3
function pageFailure(e) {
  const s = String(e && e.stack || e).replace(/^page\.evaluate: /, '').replace(/file:\/\/\/[^\s)]*\//g, '');
  console.error('ERROR in the page (scenes.js, style.css or data):\n' + s.split('\n').slice(0, 12).join('\n'));
  process.exit(3);
}
process.on('unhandledRejection', pageFailure);
process.on('uncaughtException', pageFailure);

let browser;
try { browser = await chromium.launch({ args: ARGS }); }
catch (e) {
  if (/Executable doesn't exist|browserType\.launch/.test(String(e))) {
    console.error(`Chromium missing (Playwright browser not installed): cd "${here}" && npx playwright install chromium`);
    process.exit(5);
  }
  throw e;
}
let pageErrors = 0;
// The stills of the balance measurement are an addition at the end of the mode sheets: from the first of them on, page
// errors no longer decide the exit, they only leave the measurement out (also one that arrives while the browser closes).
let optional = false, optionalErrors = 0, afterClose = null;

if (mode === 'shot') {
  const [file, out, w, h] = rest;
  const page = await browser.newPage({ viewport: { width: parseInt(w || '1920'), height: parseInt(h || '1080') }, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.resolve(file)).href);
  await page.waitForTimeout(400);
  await page.screenshot({ path: out });
  await browser.close();
  process.exit(0);
}

// data.js is "window.FILM = {...};" -> size and fps without a browser
const txt = fs.readFileSync(dataFile, 'utf-8');
const FILM = JSON.parse(txt.slice(txt.indexOf('=') + 1, txt.lastIndexOf(';')));
const W = FILM.script.width, H = FILM.script.height, FPS = FILM.script.fps;

async function openFilm() {
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.error('[page]', m.text()); });
  page.on('pageerror', e => { optional ? optionalErrors++ : pageErrors++; console.error('[page error]', e.message); });
  page.on('requestfailed', r => { optional ? optionalErrors++ : pageErrors++; console.error('[not loaded]', decodeURI(r.url())); });
  let pu = pathToFileURL(path.resolve(project)).href; if (!pu.endsWith('/')) pu += '/';
  const q = new URLSearchParams({ data: pathToFileURL(path.resolve(dataFile)).href, project: pu });
  await page.goto(pathToFileURL(path.join(here, 'index.html')).href + '?' + q.toString());
  await page.waitForFunction(() => window.READY === true || window.ERROR, null, { timeout: 120000 });
  const error = await page.evaluate(() => window.ERROR);
  if (error) { console.error('Build failed:', error); await browser.close(); process.exit(3); }
  const cdp = await page.context().newCDPSession(page);
  let lastSig = null, lastKey = null, lastBuf = null;
  const st = { reused: 0, grabbed: 0 };
  // one frame at time t; same signature and same clip -> the last buffer is reused
  async function grab(t, { scale = 1, clip = null, fresh = false } = {}) {
    const sig = await page.evaluate(tt => window.renderFrame(tt), t);
    const c = clip || { x: 0, y: 0, width: W, height: H };
    const key = JSON.stringify([c, scale]);
    if (!fresh && sig === lastSig && key === lastKey && lastBuf) { st.reused++; return lastBuf; }
    await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    const { data } = await cdp.send('Page.captureScreenshot', {
      format: 'png', optimizeForSpeed: true, captureBeyondViewport: false, clip: { ...c, scale } });
    lastSig = sig; lastKey = key; lastBuf = Buffer.from(data, 'base64'); st.grabbed++;
    return lastBuf;
  }
  return { page, grab, st };
}

const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

// Sheet: tiles (PNG buffer + label) in a grid, label burnt in
async function compose(tiles, { title = '', columns = 4, file }) {
  const kw = Math.max(...tiles.map(k => k.w));
  const gap = 12, sp = Math.min(columns, tiles.length);
  const width = sp * kw + (sp + 1) * gap;
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>
    body{margin:0;background:#202124;color:#e8eaed;font:600 18px/1.25 "Segoe UI",Arial,sans-serif;width:${width}px}
    h1{font-size:20px;margin:0;padding:${gap}px ${gap}px 0}
    .g{display:grid;grid-template-columns:repeat(${sp},${kw}px);gap:${gap}px;padding:${gap}px}
    figure{margin:0} img{display:block;width:${kw}px;height:auto;outline:1px solid #5f6368}
    figcaption{padding-top:4px;font-weight:400;font-size:16px;white-space:nowrap;overflow:hidden}
    figcaption b{color:#fbbc04;font-weight:700}</style></head><body>
    ${title ? `<h1>${esc(title)}</h1>` : ''}<div class="g">${tiles.map(k =>
      `<figure><img src="data:image/png;base64,${k.buf.toString('base64')}"><figcaption>${k.label}</figcaption></figure>`).join('')}</div></body></html>`;
  const p = await browser.newPage({ viewport: { width, height: 400 }, deviceScaleFactor: 1 });
  await p.setContent(html, { waitUntil: 'load' });
  fs.mkdirSync(path.dirname(file), { recursive: true });
  await p.screenshot({ path: file, fullPage: true });
  await p.close();
}

function pngSize(buf) { return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) }; }

if (mode === 'frames') {
  const spec = JSON.parse(fs.readFileSync(rest[0], 'utf-8'));
  const { grab } = await openFilm();
  for (const b of spec.frames) {
    fs.mkdirSync(path.dirname(b.file), { recursive: true });
    fs.writeFileSync(b.file, await grab(b.t, { scale: b.scale || 1, clip: b.clip, fresh: true }));
  }
} else if (mode === 'video') {
  const [out, a, b] = rest;
  const n0 = parseInt(a), n1 = parseInt(b);
  const { grab, st } = await openFilm();
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
    '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-tune', 'animation',
    '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
    '-x264-params', `keyint=${2 * Math.round(FPS)}:min-keyint=${Math.round(FPS)}`, '-r', String(FPS), out],
    { stdio: ['pipe', 'inherit', 'inherit'] });
  let ffError = null;
  ff.on('error', e => { ffError = e; });
  ff.stdin.on('error', e => { ffError = e; });
  const t0 = Date.now();
  for (let n = n0; n < n1; n++) {
    if (ffError) break;
    const buf = await grab(n / FPS);
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if ((n - n0) % 150 === 0) console.log(`${path.basename(out)} frame ${n}/${n1} ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  }
  ff.stdin.end();
  const code = await new Promise(r => ff.on('close', r));
  if (code !== 0 || ffError) { console.error('ffmpeg exit', code, ffError ? String(ffError) : ''); pageErrors++; }
  console.log(`${path.basename(out)} done: ${n1 - n0} frames, ${st.reused} reused, ${((Date.now() - t0) / 1000).toFixed(1)} s`);
} else if (mode === 'check') {
  const { page } = await openFilm();
  const r = await page.evaluate(ef => window.Checks.all({ everyFrame: ef }), rest[1] === 'every-frame');
  fs.writeFileSync(rest[0], JSON.stringify(r, null, 1), 'utf-8');
} else if (mode === 'sheets') {
  const spec = JSON.parse(fs.readFileSync(rest[0], 'utf-8'));
  const { grab, page } = await openFilm();
  for (const sh of spec.sheets) {
    const tiles = [];
    for (const k of sh.tiles) {
      const buf = k.png ? fs.readFileSync(k.png) : await grab(k.t, { scale: k.scale || sh.scale || 0.25, clip: k.clip, fresh: true });
      const g = pngSize(buf);
      tiles.push({ buf, label: k.label, w: k.display_width || sh.display_width || g.w });
    }
    await compose(tiles, { title: sh.title, columns: sh.columns || 4, file: sh.file });
    console.log('Sheet', sh.file);
  }
  // optional stills from the same page (film.py: the frames of the balance measurement)
  // An addition to the sheets: neither an exception nor a page error in here fails them. film.py measures the stills
  // only if frames_done was written for this run (its token), so leftovers of an earlier run are never measured. The
  // file is written after the browser has closed, when no page error can arrive any more.
  const frames = spec.frames || [];
  if (frames.length) {
    await page.evaluate(() => 0);   // one round trip: page errors of the sheets have arrived and still count for the exit
    optional = true;
    let stills = 0;
    try {
      for (const b of frames) {
        fs.mkdirSync(path.dirname(b.file), { recursive: true });
        fs.writeFileSync(b.file, await grab(b.t, { scale: b.scale || 1, clip: b.clip, fresh: true }));
        stills++;
      }
    } catch (e) {
      console.log('Balance stills incomplete: ' + (e && e.message || e));
    }
    afterClose = () => {
      if (optionalErrors) console.log(`Balance stills: ${optionalErrors} page errors, the balance is not measured`);
      else if (spec.frames_done && stills === frames.length) {
        fs.writeFileSync(spec.frames_done.file, JSON.stringify({ token: spec.frames_done.token, count: stills }));
      }
    };
  }
} else if (mode === 'hash') {
  // rest: <out.json> <t,t,..> [image folder]  On a difference: diff image and region (A | B) into the image folder
  const [out, list, imageFolder] = rest;
  const ts = list.split(',').map(Number);
  const sha = buf => createHash('sha256').update(buf).digest('hex');
  const a = await openFilm();
  const h1 = {}, bufA = {};
  for (const t of ts) { bufA[t] = await a.grab(t, { fresh: true }); h1[t] = sha(bufA[t]); }
  await a.page.close();
  const b = await openFilm();                       // fresh page, reverse order
  const h2 = {}, bufB = {};
  for (const t of [...ts].reverse()) { bufB[t] = await b.grab(t, { fresh: true }); h2[t] = sha(bufB[t]); }
  const different = ts.filter(t => h1[t] !== h2[t]);
  // Visibility threshold: at most 2 colour steps on at most max(0.01 % of the area, 64 pixels) count as not visible,
  // whatever their source (1080p: 207 pixels; cause: rise entry with 1 pixel/1 step). Anything above is an error
  const details = [], noise = [], NOISE = 2, NOISE_SHARE = 0.0001, NOISE_MIN = 64;
  if (different.length) {
    const folder = imageFolder || path.join(path.dirname(out), '..', 'review');
    fs.mkdirSync(folder, { recursive: true });
    const dp = await browser.newPage({ viewport: { width: 400, height: 300 }, deviceScaleFactor: 1 });
    for (const t of different) {
      // compare in the browser: region, pixel count, largest difference; diff image = image A faded, differing pixels red
      const r = await dp.evaluate(async ([sa, sb]) => {
        const load = s => new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.src = 'data:image/png;base64,' + s; });
        const [ia, ib] = await Promise.all([load(sa), load(sb)]);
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
        return { pixel: n, area: w * h, max, region: [x0, y0, x1, y1], diff: cd.toDataURL('image/png').split(',')[1], ab: cx.toDataURL('image/png').split(',')[1] };
      }, [bufA[t].toString('base64'), bufB[t].toString('base64')]);
      // below the visibility threshold: no difference, only noted
      if (r.max <= NOISE && r.pixel <= Math.max(NOISE_SHARE * r.area, NOISE_MIN)) { noise.push({ t, pixel: r.pixel, share: r.pixel / r.area, max_diff: r.max }); continue; }
      const name = `determinism_t${t.toFixed(3)}`;
      fs.writeFileSync(path.join(folder, name + '_diff.png'), Buffer.from(r.diff, 'base64'));
      fs.writeFileSync(path.join(folder, name + '_region_A_B.png'), Buffer.from(r.ab, 'base64'));
      details.push({ t, pixel: r.pixel, max_diff: r.max, region: r.region, diff: name + '_diff.png', region_image: name + '_region_A_B.png' });
    }
    await dp.close();
  }
  const differing = details.map(d => d.t);
  fs.writeFileSync(out, JSON.stringify({ times: ts, equal: differing.length === 0, hashes_equal: different.length === 0, differing, details, noise, hash: h1 }, null, 1), 'utf-8');
} else {
  console.error('unknown mode', mode); await browser.close(); process.exit(4);
}
await browser.close();
if (afterClose) { try { afterClose(); } catch (e) { console.log('Balance stills: ' + (e && e.message || e)); } }
if (pageErrors) { console.error(`${pageErrors} page errors`); process.exit(2); }
