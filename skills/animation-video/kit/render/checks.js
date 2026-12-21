/* checks.js: machine frame checks in the page (render.mjs check calls window.Checks.all()).
 * Sampled across the whole film (default every 0.1 s) plus samples shortly after each scene change.
 * Each finding names time, scene, element/text, value and the violated threshold. Errors abort the build, warnings do not.
 * Thresholds can be overridden in the script header under "checks"; lengths relative to the short frame side (K).
 * Switch off with a reason: "checks": {"off": {"still": "still frame at the end is intended"}}.
 * Single elements: data-check="margin reading_time overlap" (or "free" for all three), "background" (does not count as content),
 * "canvas-content" (a canvas counts as content; nobody checks what is in it), "counter" (set by api.counter: only the final
 * value needs reading time). Text counts only as far as it is visible after clip-path and overflow of its ancestors.
 */
(function () {
  'use strict';
  const DEFAULTS = {
    margin: 0.05,           // safe margin per side, share of K (1080p: 54 px)
    min_font: 0.026,        // smallest font, share of K (1080p: 28 px)
    reading_base: 0.5, reading_per_word: 0.3,   // s; every text block well visible this long
    visible_from: 0.85,     // effective opacity from which text counts as well visible
    empty_max: 1.5,         // s without visible content in a scene
    still_max: 3.0,         // s without any frame change (warning)
    max_words: 25,          // words in the frame at the same time (warning)
    grid: 0.1,              // s between two samples (default: max(0.1, 1/fps); when set: at least one frame)
    overlap: 0.3,           // share of the smaller line height from which text-on-text counts
    off: {},
  };
  // 'balance' is measured by film.py on the pixels of one still per second and 'standing_still' on the finished MP4, not here;
  // the names are known so that checks.off accepts them
  const NAMES = ['margin', 'overlap', 'font_size', 'fallback_font', 'reading_time', 'empty_first_frame', 'empty', 'still', 'words', 'leftover', 'font_file', 'measurable', 'canvas_only', 'balance', 'standing_still'];
  const GENERIC = ['serif', 'sans-serif', 'monospace', 'cursive', 'fantasy', 'system-ui', 'ui-sans-serif', 'ui-serif', 'ui-monospace', 'math', 'emoji'];
  const SVG_PAINTS = ['path', 'line', 'polyline', 'polygon', 'circle', 'ellipse', 'rect', 'text', 'image', 'use'];

  function all(opt = {}) {
    const O = Object.assign({}, DEFAULTS, window.FILM.script.checks || {});
    const off = O.off || {};
    for (const k in off) if (!NAMES.includes(k)) throw new Error(`checks.off: "${k}" does not exist (${NAMES.join(', ')})`);
    const I = window.Engine.info(), SZ = window.Engine.scenes();
    const W = I.width, H = I.height, K = I.short, FPS = I.fps, TOTAL = I.total;
    const MARGIN = O.margin * K, MINS = O.min_font * K;
    if ((window.FILM.script.checks || {}).grid === undefined) O.grid = Math.max(DEFAULTS.grid, 1 / FPS);
    if (!(Number.isFinite(O.grid) && O.grid >= 1 / FPS - 1e-9)) throw new Error(`checks.grid = ${O.grid}: at least one frame (${(1 / FPS).toFixed(4)} s)`);
    const GRID = opt.everyFrame ? 1 / FPS : O.grid;
    const stage = document.getElementById('stage');
    const findings = [], seen = new Map();
    const r2 = x => Math.round(x * 100) / 100;

    function report(level, check, t, scene, element, value, threshold, text) {
      const key = [check, scene, element].join('|');
      if (seen.has(key)) { seen.get(key).count++; return; }
      const m = { level: off[check] ? 'disabled' : level, check, t: r2(t), scene, element, value, threshold, text, count: 1 };
      if (off[check]) m.reason = off[check];
      seen.set(key, m); findings.push(m);
    }

    // ---------------------------------------------------------------- Helpers
    let cache = new Map();
    function shown(e) {                       // effective opacity of an element up to the stage (incl. masks/drawing)
      if (!e || e === stage) return 1;
      if (cache.has(e)) return cache.get(e);
      const cs = getComputedStyle(e);
      let v;
      if (cs.display === 'none' || cs.visibility === 'hidden') v = 0;
      else {
        v = parseFloat(cs.opacity);
        if (e._shown !== undefined) v *= e._shown;
        if (v > 0.001) v *= shown(e.parentElement); else v = 0;
      }
      cache.set(e, v); return v;
    }
    const isFrame = e => !!(e.closest && e.closest('[data-check~="frame"]'));
    const exempt = (e, what) => !!(e.closest && (e.closest(`[data-check~="${what}"]`) || e.closest('[data-check~="free"]')));
    function owner(e) {
      const s = e.closest('[data-scene]'); if (s) return s.dataset.scene;
      const sec = e.closest('section.mw-scene'); if (sec) return sec.dataset.id;
      return 'film';
    }
    function block(e) {
      for (let x = e; x && x !== stage; x = x.parentElement) {
        if (x instanceof SVGElement) { if (x.tagName === 'text') return x; continue; }
        if (x.classList.contains('mw-word')) continue;
        const d = getComputedStyle(x).display;
        if (d !== 'inline' && d !== 'inline-block' && d !== 'contents') return x;
      }
      return e;
    }
    const excerpt = s => { s = s.replace(/\s+/g, ' ').trim(); return s.length > 48 ? s.slice(0, 47) + '…' : s; };
    function describe(e) {
      const b = block(e);
      const tag = b.tagName.toLowerCase() + (b.className && typeof b.className === 'string' ? '.' + b.className.split(/\s+/).filter(Boolean).join('.') : '');
      return `${tag} "${excerpt(b.textContent || '')}"`;
    }
    // effective matrix of an element without translation: the individual properties rotate and scale, then transform
    // (order of the CSS spec: translate, rotate, scale, transform; translations do not change size and shape).
    // getComputedStyle().transform does not contain rotate and scale.
    function ownMatrix(cs) {
      const m = new DOMMatrix();
      const rot = cs.rotate && cs.rotate !== 'none' ? cs.rotate.trim().split(/\s+/) : null;
      if (rot) {
        const deg = parseFloat(rot[rot.length - 1]) * (/rad$/.test(rot[rot.length - 1]) ? 180 / Math.PI : /turn$/.test(rot[rot.length - 1]) ? 360 : 1);
        const axis = rot.length === 1 ? [0, 0, 1] : rot.length === 2 ? { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] }[rot[0]] : rot.slice(0, 3).map(Number);
        m.rotateAxisAngleSelf(...axis, deg);
      }
      if (cs.scale && cs.scale !== 'none') {
        const s = cs.scale.trim().split(/\s+/).map(v => (v.endsWith('%') ? parseFloat(v) / 100 : parseFloat(v)));
        m.scaleSelf(s[0], s.length > 1 ? s[1] : s[0], s.length > 2 ? s[2] : 1);
      }
      if (cs.transform && cs.transform !== 'none') m.multiplySelf(new DOMMatrix(cs.transform));
      return m;
    }
    // effective matrix up to the stage; used by the font height and by "only translated?" before the circle clip
    let mxCache = new Map();
    function matrix(e) {
      if (!e || e === stage) return new DOMMatrix();
      if (mxCache.has(e)) return mxCache.get(e);
      const m = matrix(e.parentElement).multiply(ownMatrix(getComputedStyle(e)));
      mxCache.set(e, m); return m;
    }
    // height perpendicular to the transformed baseline: |det| / length of the baseline (shear and squash make it small,
    // rotation does not); a collapsed baseline has height 0
    const height = m => { const g = Math.hypot(m.a, m.b); return g < 1e-9 ? 0 : Math.abs(m.a * m.d - m.b * m.c) / g; };
    function fontSize(el) {
      const fs = parseFloat(getComputedStyle(el).fontSize);
      if (el instanceof SVGElement) { const m = el.getScreenCTM && el.getScreenCTM(); return fs * (m ? height(m) : 1); }
      return fs * height(matrix(el));
    }

    // ---------------------------------------------------------------- Masks: clip-path and overflow of the ancestors
    // Returns conditions in screen coordinates: rect (inset, overflow), circle (iris in), hole (iris out).
    // Stage, scene sections and layers do not count: the margin check should see text outside the frame.
    let clCache = new Map();
    const px = (v, ref) => v.endsWith('%') ? parseFloat(v) / 100 * ref : parseFloat(v);
    function ownMasks(x) {
      const out = [], cs = getComputedStyle(x);
      if (x.classList && (x.classList.contains('mw-scene') || x.classList.contains('mw-layer') || (x.id === 'scenes' && x.parentElement === stage))) return out;
      const b = x.getBoundingClientRect();
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') out.push({ type: 'rect', l: b.left, t: b.top, r: b.right, u: b.bottom });
      const cp = cs.clipPath;
      if (cp && cp !== 'none') {
        let m;
        if ((m = cp.match(/^inset\(([^)]*)\)/))) {
          const v = m[1].split(/\s+round\s+/)[0].trim().split(/\s+/);
          const [o, re, u, li] = [v[0], v[1] || v[0], v[2] || v[0], v[3] || v[1] || v[0]];
          out.push({ type: 'rect', l: b.left + px(li, b.width), t: b.top + px(o, b.height), r: b.right - px(re, b.width), u: b.bottom - px(u, b.height) });
        } else if ((m = cp.match(/^circle\(([^()]*)\)$/))) {
          // under rotation, scaling or shear, circle (local) and box (screen) do not match: do not evaluate
          const M = matrix(x), onlyTranslated = [M.a - 1, M.b, M.c, M.d - 1].every(v => Math.abs(v) < 1e-6);
          out.push((onlyTranslated && circle(m[1], b)) || { type: 'unknown' });
        } else if ((m = cp.match(/M([\d.\-]+) ([\d.\-]+) a([\d.]+)/))) {
          out.push({ type: 'hole', x: b.left + +m[1] + +m[3], y: b.top + +m[2], R: +m[3] });
        } else out.push({ type: 'unknown' });
      }
      return out;
    }
    // circle(<radius> at <x> <y>) on the border box: percent, px, keywords; without position the center, without radius closest-side
    function circle(s, b) {
      const [rs, ps] = s.trim().split(/(?:^|\s+)at\s+/);
      const w = b.width, h = b.height, kw = { left: '0%', top: '0%', center: '50%', right: '100%', bottom: '100%' };
      const pos = (ps || '50% 50%').trim().split(/\s+/).map(v => kw[v] || v);
      const length = /^-?[\d.]+(px|%)$|^0$/;
      if (pos.length !== 2 || !pos.every(v => length.test(v))) return null;
      const x = px(pos[0], w), y = px(pos[1], h), r = (rs || '').trim() || 'closest-side';
      const sides = [Math.abs(x), Math.abs(w - x), Math.abs(y), Math.abs(h - y)];
      let R;
      if (r === 'closest-side') R = Math.min(...sides);
      else if (r === 'farthest-side') R = Math.max(...sides);
      else if (length.test(r)) R = px(r, Math.hypot(w, h) / Math.SQRT2);
      else return null;
      return { type: 'circle', x: b.left + x, y: b.top + y, R };
    }
    function masks(e) {
      if (!e || e === stage) return [];
      if (clCache.has(e)) return clCache.get(e);
      const m = ownMasks(e).concat(masks(e.parentElement));
      clCache.set(e, m); return m;
    }
    const corners = r => [[r.left, r.top], [r.right, r.top], [r.left, r.bottom], [r.right, r.bottom]];
    const distance = (r, x, y) => Math.hypot(Math.max(r.left - x, 0, x - r.right), Math.max(r.top - y, 0, y - r.bottom));
    /** visible part of a rectangle after the masks: {r, full} or null (fully hidden) */
    function clipRect(e, rect) {
      // possible: would be full if every unknown mask showed everything (upper bound of the reading time)
      let r = { left: rect.left, top: rect.top, right: rect.right, bottom: rect.bottom }, full = true, unknown = false, possible = true;
      for (const c of masks(e)) {
        if (c.type === 'rect') {
          const n = { left: Math.max(r.left, c.l), top: Math.max(r.top, c.t), right: Math.min(r.right, c.r), bottom: Math.min(r.bottom, c.u) };
          if (n.right - n.left < 0.5 || n.bottom - n.top < 0.5) return null;
          if (n.left > r.left + 0.5 || n.top > r.top + 0.5 || n.right < r.right - 0.5 || n.bottom < r.bottom - 0.5) full = possible = false;
          r = n;
        } else if (c.type === 'circle') {
          if (distance(r, c.x, c.y) >= c.R) return null;
          if (!corners(r).every(([x, y]) => Math.hypot(x - c.x, y - c.y) <= c.R)) full = possible = false;
        } else if (c.type === 'hole') {
          if (corners(r).every(([x, y]) => Math.hypot(x - c.x, y - c.y) <= c.R)) return null;
          if (distance(r, c.x, c.y) < c.R) full = possible = false;
        } else { full = false; unknown = true; }        // unknown mask shape: do not count as fully readable, visibility not measurable
      }
      return { r, full, unknown, possible };
    }
    const wordsOf = s => (s.trim() ? s.trim().split(/\s+/).length : 0);
    function colorVisible(c) { if (!c || c === 'transparent') return false; const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return true; const p = m[1].split(',').map(x => parseFloat(x)); return p.length < 4 || p[3] > 0.02; }
    function paints(e) {
      if (e.dataset && e.dataset.check && /background/.test(e.dataset.check)) return false;
      if (e.classList && (e.classList.contains('mw-layer') || e.classList.contains('mw-scene'))) return false;
      const cs = getComputedStyle(e);
      if (e instanceof SVGElement) {
        const tag = e.tagName.toLowerCase();
        if (!SVG_PAINTS.includes(tag)) return false;
        if (tag === 'text' || tag === 'image' || tag === 'use') return true;
        return (cs.fill !== 'none' && colorVisible(cs.fill)) || (cs.stroke !== 'none' && colorVisible(cs.stroke));
      }
      // canvas: the check does not see what is drawn in it; content only when explicitly marked
      if (e.tagName === 'CANVAS') return !!e.closest('[data-check~="canvas-content"]');
      if (['IMG', 'VIDEO'].includes(e.tagName)) return true;
      for (const n of e.childNodes) if (n.nodeType === 3 && n.nodeValue.trim()) return true;
      if (colorVisible(cs.backgroundColor) || cs.backgroundImage !== 'none' || cs.boxShadow !== 'none') return true;
      for (const s of ['Top', 'Right', 'Bottom', 'Left']) if (parseFloat(cs['border' + s + 'Width']) > 0 && colorVisible(cs['border' + s + 'Color'])) return true;
      return false;
    }
    function visibleContent(e) {
      if (!paints(e) || shown(e) < 0.2) return false;
      const k = clipRect(e, e.getBoundingClientRect());
      if (!k) return false;
      const r = k.r;
      const x0 = Math.max(0, r.left), x1 = Math.min(W, r.right), y0 = Math.max(0, r.top), y1 = Math.min(H, r.bottom);
      if (x1 - x0 < 2 || y1 - y0 < 2) return false;
      // full-frame background; a canvas only gets here when it is marked as canvas-content (paints), and stays content
      if ((r.right - r.left) * (r.bottom - r.top) >= 0.9 * W * H && !(e instanceof SVGElement && e.tagName !== 'svg') && e.tagName !== 'CANVAS') return false;
      return true;
    }
    // true: content present; 'canvas': only marked canvases (whose pixels nobody checks); false: nothing
    function contentPresent(roots) {
      let canvas = false;
      for (const w of roots) {
        if (!w) continue;
        if (shown(w) < 0.2) continue;
        for (const e of w === stage ? w.querySelectorAll('*') : [w, ...w.querySelectorAll('*')]) {
          if (!visibleContent(e)) continue;
          if (e.tagName !== 'CANVAS') return true;
          canvas = true;
        }
      }
      return canvas ? 'canvas' : false;
    }

    // ---------------------------------------------------------------- Sample times
    // everyFrame (render, check): all actual frame times n / fps; otherwise the grid (preview)
    const times = new Set([0]);
    const NB = Math.round(TOTAL * FPS);
    if (opt.everyFrame) for (let n = 1; n < NB; n++) times.add(n / FPS);
    else for (let i = 1; i * GRID < TOTAL; i++) times.add(r2(i * GRID));
    times.add(Math.max(0, (NB - 1) / FPS));
    const afterChange = [];
    I.scenes.forEach((s, k) => { if (k) for (const d of [1 / FPS, 0.1, 0.3]) { const t = s.visible + d; if (t < TOTAL) { times.add(t); afterChange.push({ t, k }); } } });
    const samples = [...times].sort((a, b) => a - b);
    // scenes that are in a transition at time t (the new and the old one); only their sections are exempt then
    const inTransitionAt = t => {
      const ids = new Set();
      I.scenes.forEach((s, k) => { if (k && s.enter && s.enter.to > s.enter.from && t >= s.enter.from && t < s.enter.to) { ids.add(s.id); ids.add(I.scenes[k - 1].id); } });
      return ids;
    };
    const inTransition = (e, ids) => { if (!ids.size) return false; const sec = e.closest('section.mw-scene'); return !!(sec && ids.has(sec.dataset.id)); };
    const sceneAt = t => { for (let k = I.scenes.length - 1; k >= 0; k--) if (t >= I.scenes[k].visible) return I.scenes[k]; return I.scenes[0]; };
    const inWindow = (t, f) => f.some(([a, b]) => t >= a - 1e-6 && t <= b + 1e-6);

    const blocks = new Map();      // block -> {runs, start, words, text, scene}
    const glyphs = new Map();      // "style|weight|family" -> Set(characters)
    const empty = I.scenes.map(() => ({ from: null, max: 0, at: 0 }));
    const onlyCanvas = I.scenes.map(() => ({ from: null, parts: [] }));
    // whole frames in [p, q), capped at the output frame count NB (film length not a multiple of a frame)
    const frame = x => Math.min(NB, Math.ceil(x * FPS - 1e-6));
    const framesIn = ([p, q]) => frame(q) - frame(p);
    let firstFrame = true;         // result of contentPresent for frame 0 (true, 'canvas' or false)
    let still = { sig: null, from: 0 }, maxWords = new Map();
    const finished = [], stillUnknown = new Set();   // completed text versions; scenes with everyFrame without a signature

    samples.forEach((t, pi) => {
      window.renderFrame(t);
      cache = new Map(); mxCache = new Map(); clCache = new Map();
      if (window.Engine.noSignature.length) window.Engine.noSignature.forEach(id => stillUnknown.add(id));
      const sz = sceneAt(t), trIds = inTransitionAt(t);
      const ab = [];
      const walker = document.createTreeWalker(stage, NodeFilter.SHOW_TEXT);
      const blockState = new Map();
      let words = 0, n;
      while ((n = walker.nextNode())) {
        if (!n.nodeValue.trim()) continue;
        const e = n.parentElement;
        const v = shown(e);
        const b = block(e);
        if (!blockState.has(b)) blockState.set(b, { full: true, max: true, part: false });
        const bs = blockState.get(b);
        if (v < 0.2) { bs.full = bs.max = false; continue; }
        const range = document.createRange(); range.selectNodeContents(n);
        // visible part after masks (clip-path, overflow of ancestors); fully hidden text does not count
        const raw = [...range.getClientRects()].filter(r => r.width >= 1 && r.height >= 1);
        const rects = [];
        for (const r0 of raw) { const k = clipRect(e, r0); if (!k) continue; if (!k.full) bs.full = false; if (!k.possible) bs.max = false; if (k.unknown) bs.unknown = true; const r = k.r; r.width = r.right - r.left; r.height = r.bottom - r.top; rects.push(r); }
        if (rects.length < raw.length) bs.full = bs.max = false;
        if (!rects.length) { bs.full = bs.max = false; continue; }
        bs.part = true;
        if (v < O.visible_from) bs.full = bs.max = false;
        let inFrame = false;
        for (const r of rects) { const cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2; if (cx < 0 || cx > W || cy < 0 || cy > H) bs.full = bs.max = false; if (r.right > 0 && r.left < W && r.bottom > 0 && r.top < H) inFrame = true; }
        const isFr = isFrame(e), who = owner(e);
        if (!isFr && inFrame) words += wordsOf(n.nodeValue);       // only text that is visible in the frame
        const transition = inTransition(e, trIds);                  // film-wide layers and the overlay are always checked
        // fallback font: collect characters per font
        const cs = getComputedStyle(e);
        const fam = cs.fontFamily.split(',')[0].replace(/["']/g, '').trim();
        const gk = `${cs.fontStyle}|${cs.fontWeight}|${fam}`;
        if (!glyphs.has(gk)) glyphs.set(gk, { chars: new Map(), t, who, el: describe(e) });
        const gz = glyphs.get(gk).chars;
        for (const c of n.nodeValue) if (c.trim() && !gz.has(c)) gz.set(c, { t, who, el: describe(e) });
        if (transition) continue;
        // minimum font size (only well visible text)
        if (v >= O.visible_from) {
          const fs = fontSize(e);
          if (fs < MINS - 0.01) report('error', 'font_size', t, who, describe(e), `${r2(fs)} px`, `${r2(MINS)} px (${O.min_font} × ${K})`, 'Font too small');
        }
        // safe margin
        if (!exempt(e, 'margin')) {
          const rd = isFr ? 0 : MARGIN;            // frame layers sit in the safe margin on purpose, but must lie fully in the frame
          for (const r of rects) {
            const over = Math.max(rd - r.left, r.right - (W - rd), rd - r.top, r.bottom - (H - rd));
            if (over > 0.5) { report('error', 'margin', t, who, describe(e), `${r2(over)} px beyond the margin`, isFr ? 'fully in the frame (frame layer)' : `margin ${r2(MARGIN)} px (${O.margin} × ${K})`, r.right < 0 || r.left > W || r.bottom < 0 || r.top > H ? 'Text outside the frame' : 'Text in the safe margin or cut off'); break; }
          }
        }
        if (!exempt(e, 'overlap')) for (const r of rects) ab.push({ r, n, e, b, who });
      }
      // text against text
      {
        for (let i = 0; i < ab.length; i++) for (let j = i + 1; j < ab.length; j++) {
          const A = ab[i], B = ab[j];
          if (A.n === B.n) continue;
          const ox = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left);
          const oy = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
          if (ox > 4 && oy > O.overlap * Math.min(A.r.height, B.r.height)) {
            const ea = describe(A.e), eb = describe(B.e);
            if (ea === eb && A.b === B.b && oy < 0.5 * Math.min(A.r.height, B.r.height)) continue;   // lines of one block with tight line height
            report('error', 'overlap', t, A.who === B.who ? A.who : `${A.who}/${B.who}`, `${ea} / ${eb}`, `${r2(ox)} × ${r2(oy)} px`, `> 4 px and > ${O.overlap} × line height`, 'Text overlaps text');
          }
        }
      }
      // reading time: runs in which a block is fully and well visible
      for (const [b, bs] of blockState) {
        const txt = b.textContent || '';
        let B = blocks.get(b);
        if (B && B.content !== txt) {
          // text change in the same block: new reading time. The old version is checked, unless it only keeps growing
          // (typewriter) or the block is a counter (api.counter: only the final value must be readable).
          runEnd(B, t);
          const counts = !txt.startsWith(B.content) && !b.closest('[data-check~="counter"]');
          if (counts && B.part) finished.push(B);
          B = null;
        }
        if (!B) { B = { run: null, best: 0, runMax: null, bestMax: 0, words: wordsOf(txt), text: excerpt(txt), content: txt, who: owner(b), part: false, el: b }; blocks.set(b, B); }
        if (bs.part) B.part = true;
        if (bs.unknown) B.unknown = true;
        if (bs.full && bs.part) { if (B.run === null) B.run = t; }
        else runEnd(B, t, 'sure');
        if (bs.max && bs.part) { if (B.runMax === null) B.runMax = t; }     // highest possible reading time: unmeasurable counts as visible
        else runEnd(B, t, 'max');
      }
      for (const [b, B] of blocks) if (!blockState.has(b)) runEnd(B, t);
      // too many words
      if (!maxWords.has(sz.id) || maxWords.get(sz.id).n < words) maxWords.set(sz.id, { n: words, t });
      // empty
      if (t === 0) {
        const film = [...document.querySelectorAll('.mw-film-layer:not(.mw-frame)')];
        // the same roots as the scene check (scene 1 including escaped elements) plus film-wide layers
        firstFrame = contentPresent([...(I.scenes.length ? [SZ[0].el, ...SZ[0].escaped.map(r => r.el)] : []), ...film]);
        if (!firstFrame) report('error', 'empty_first_frame', 0, SZ[0] ? SZ[0].id : 'film', 'first frame', 'nothing visible', 'content from frame 0', 'The first frame is the poster frame and must not be empty');
      }
      I.scenes.forEach((s, k) => {
        if (t < s.visible || t >= s.end) return;
        const L = empty[k];
        const there = contentPresent([SZ[k].el, ...SZ[k].escaped.map(r => r.el)]);
        // stretches in which only marked canvases make the frame "not empty" (warning canvas_only)
        const C = onlyCanvas[k];
        if (there === 'canvas' && C.from === null) C.from = t;
        if ((there !== 'canvas' || pi === samples.length - 1 || samples[pi + 1] >= s.end) && C.from !== null) {
          C.parts.push([C.from, there !== 'canvas' ? t : Math.min(s.end, samples[pi + 1] !== undefined ? samples[pi + 1] : TOTAL)]);
          C.from = null;
        }
        if (!there && L.from === null) L.from = t;
        if ((there || pi === samples.length - 1 || samples[pi + 1] >= s.end) && L.from !== null) {
          const end = there ? t : Math.min(s.end, samples[pi + 1] !== undefined ? samples[pi + 1] : TOTAL);
          // subtract allowed stretches, check every remaining contiguous rest against empty_max
          let parts = [[L.from, end]];
          for (const [x, y] of s.allow_empty) parts = parts.flatMap(([p, q]) => [[p, Math.min(q, x)], [Math.max(p, y), q]]).filter(([p, q]) => q - p > 1e-6);
          // count in whole frames (stable under rounding): error only above empty_max × fps empty frames; report every rest
          const frames = framesIn;
          const limit = Math.round(O.empty_max * FPS * 1e6) / 1e6;
          for (const long of parts.filter(x => frames(x) > limit))
            report('error', 'empty', long[0], s.id, `${r2(long[0])} to ${r2(long[1])} s`, `${r2(long[1] - long[0])} s nothing visible (${frames(long)} frames)`, `${O.empty_max} s`, 'Scene shows nothing (show the first element earlier or set "allow_empty": true in the segment)');
          L.from = null;
        }
      });
      // stillness
      // everyFrame without a return value: change unknown, stillness not checkable there (does not count as still, is in the report)
      const sig = window.Engine.noSignature.length ? '?' + t : window.Engine.contentSignature;
      if (sig !== still.sig) { checkStill(t); still = { sig, from: t }; }
      // leftover of the old scene
      for (const w of afterChange.filter(x => x.t === t)) {
        const old = new Set(I.scenes.slice(0, w.k).map(s => s.id));
        for (const e of stage.querySelectorAll('[data-scene]')) {
          if (!old.has(e.dataset.scene)) continue;
          const vis = shown(e);
          if (vis >= 0.2 && visibleContent(e)) report('error', 'leftover', t, e.dataset.scene, describe(e), `opacity ${r2(vis)}`, `invisible from ${r2(I.scenes[w.k].visible)} s (scene ${I.scenes[w.k].id})`, 'Leftover of the old scene visible after the change');
        }
      }
    });
    function runEnd(B, t, which) {
      if (which !== 'max' && B.run !== null) {
        if (t - B.run > B.best) { B.best = t - B.run; B.bestAt = B.run; }
        B.run = null;
      }
      if (which !== 'sure' && B.runMax !== null) { B.bestMax = Math.max(B.bestMax, t - B.runMax); B.runMax = null; }
    }
    function checkStill(tEnd) {
      if (still.sig === null) return;
      const d = tEnd - still.from;
      if (d > O.still_max) {
        const s = sceneAt(still.from);
        const allowed = I.scenes.some(x => inWindow(still.from, x.allow_still) || inWindow(tEnd - 0.01, x.allow_still));
        if (!allowed) report('warning', 'still', still.from, s.id, `${r2(still.from)} to ${r2(tEnd)} s`, `${r2(d)} s without change`, `${O.still_max} s`, 'Frame stands still (set "allow_still": true in the segment if intended)');
      }
    }
    checkStill(TOTAL);
    for (const B of blocks.values()) runEnd(B, TOTAL);
    for (const B of [...finished, ...blocks.values()]) {
      const b = B.el;
      if (!B.part || !B.words || exempt(b, 'reading_time') || isFrame(b)) continue;   // frame (header, AI notice) stays permanently and may be dimmed
      const target = O.reading_base + O.reading_per_word * B.words;
      // measurable only if the highest possible time could reach the target; otherwise the error is certain
      if (B.best + 1e-6 < target - GRID / 2 && B.unknown && B.bestMax + 1e-6 >= target - GRID / 2) report('warning', 'measurable', B.bestAt !== undefined ? B.bestAt : 0, B.who, `${b.tagName.toLowerCase()} "${B.text}"`, 'clip-path shape cannot be evaluated', `reading time ${r2(target)} s`, 'Visibility not measurable: check the reading time on the strip by hand');
      else if (B.best + 1e-6 < target - GRID / 2) report('error', 'reading_time', B.bestAt !== undefined ? B.bestAt : 0, B.who, `${b.tagName.toLowerCase()} "${B.text}"`, B.best ? `${r2(B.best)} s well visible` : 'never fully well visible', `${r2(target)} s (${O.reading_base} + ${O.reading_per_word} × ${B.words} words)`, 'Reading time too short');
    }
    // frame 0 "not empty" only through a marked canvas (also on a film-wide layer): count exactly once
    if (firstFrame === 'canvas' && I.scenes.length && !onlyCanvas[0].parts.some(([p]) => p < 1e-9)) onlyCanvas[0].parts.unshift([0, 1 / FPS]);
    I.scenes.forEach((s, k) => {
      const parts = onlyCanvas[k].parts.filter(x => framesIn(x) > 0);
      if (!parts.length) return;
      const n = parts.reduce((a, x) => a + framesIn(x), 0);
      const count = opt.everyFrame ? `${n} frames` : `about ${n} frames (estimated from the grid)`;
      report('warning', 'canvas_only', parts[0][0], s.id, parts.map(([p, q]) => `${r2(p)} to ${r2(q)} s`).join(', '), `${count} only marked canvas`, 'other visible content', 'Only a marked canvas keeps the frame from being empty; nobody checks whether the canvas is empty: look at the sheet');
    });
    for (const [id, x] of maxWords) if (x.n > O.max_words) report('warning', 'words', x.t, id, `${x.n} words`, `${x.n} words at the same time`, `${O.max_words}`, 'Too many words in the frame at the same time');

    // ---------------------------------------------------------------- Fallback font per character
    const ctx = document.createElement('canvas').getContext('2d');
    const measure = font => (c => { ctx.font = font; const m = ctx.measureText(c); return [m.width, m.actualBoundingBoxLeft, m.actualBoundingBoxRight, m.actualBoundingBoxAscent, m.actualBoundingBoxDescent].map(v => Math.round(v * 100)).join(','); });
    for (const [gk, g] of glyphs) {
      const [style, weight, fam] = gk.split('|');
      if (GENERIC.includes(fam.toLowerCase())) { report('warning', 'fallback_font', g.t, g.who, g.el, fam, 'named font', `Generic family "${fam}": which font applies depends on the machine; not checkable`); continue; }
      const fM = measure(`${style} ${weight} 64px "${fam}", monospace`), fS = measure(`${style} ${weight} 64px "${fam}", serif`);
      const nM = measure(`${style} ${weight} 64px monospace`), nS = measure(`${style} ${weight} 64px serif`);
      const missing = [...g.chars.keys()].filter(c => fM(c) === nM(c) && fS(c) === nS(c));
      if (missing.length === g.chars.size) report('error', 'fallback_font', g.t, g.who, g.el, `font "${fam}" missing`, 'font present', `"${fam}" (${weight}) is neither installed nor loaded; a fallback font applies`);
      else if (missing.length) {
        const where = g.chars.get(missing[0]);      // element in which the first missing character appeared first
        report('error', 'fallback_font', where.t, where.who, where.el, `characters ${missing.map(c => `"${c}" U+${c.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')}`).join(', ')}`, `all characters in "${fam}"`, 'Single characters fall back to a fallback font');
      }
    }
    for (const f of I.font_errors) report('error', 'font_file', 0, 'film', f, 'file not loadable', '@font-face loads', `Font file for "${f}" is missing or broken`);

    const count = s => findings.filter(m => m.level === s).length;
    const canvas = [...new Set([...stage.querySelectorAll('canvas')].map(owner))];
    return {
      info: I,
      thresholds: Object.assign({}, O, { margin_px: r2(MARGIN), min_font_px: r2(MINS) }),
      samples: samples.length, every_frame: !!opt.everyFrame,
      canvas, still_unchecked: [...stillUnknown],
      findings: findings.sort((a, b) => (a.level === b.level ? a.t - b.t : a.level === 'error' ? -1 : 1)),
      errors: count('error'), warnings: count('warning'), disabled: count('disabled'),
    };
  }
  window.Checks = { all, DEFAULTS };
})();
