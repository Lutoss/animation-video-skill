/* engine.js: motion engine of the animation-video kit.
 *
 * Contract: window.renderFrame(t) sets the whole state of the stage for time t (seconds) and returns a signature
 * (same signature = same frame, render.mjs then does not capture it again). Nothing depends on the previous frame:
 * no state between frames, no CSS animations/transitions (engine.css blocks them), no Math.random, no Date.now,
 * no requestAnimationFrame state. Randomness only through Engine.random(seed).
 *
 * Data: window.FILM = { script, timeline, images:{name:url} } (film.py writes it to out\_build\data.js).
 * The film brings its own scene kinds in scenes.js: Engine.kind('name', (root, content, api) => { ... }).
 * Film-wide layers: Engine.layer('under'|'over', (root, api) => { ... }), grain: Engine.grain({...}).
 * The API table is in kit\README.md.
 */
(function () {
  'use strict';
  let W = 1920, H = 1080, FPS = 30, K = 1080, TOTAL = 0, DB = null, TL = null;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const mix = (a, b, k) => a + (b - a) * k;

  // ------------------------------------------------------------------ Eases (easing by role)
  function bezier(x1, y1, x2, y2) {
    const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
    const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
    const sx = u => ((ax * u + bx) * u + cx) * u, sy = u => ((ay * u + by) * u + cy) * u, dx = u => (3 * ax * u + 2 * bx) * u + cx;
    function solve(x) {
      let u = x;
      for (let i = 0; i < 8; i++) { const e = sx(u) - x; if (Math.abs(e) < 1e-7) return u; const d = dx(u); if (Math.abs(d) < 1e-7) break; u -= e / d; }
      let a = 0, b = 1; u = x;
      for (let i = 0; i < 60; i++) { const v = sx(u); if (Math.abs(v - x) < 1e-7) break; if (x > v) a = u; else b = u; u = (a + b) / 2; }
      return u;
    }
    return u => { u = clamp(u); return (u === 0 || u === 1) ? u : sy(solve(u)); };
  }
  /** damped spring in closed form, normalized to u in [0,1] (settled at u=1). damping 0.7–0.85 calm, 0.4–0.6 playful */
  function springEase(damping = 0.75) {
    const z = Math.max(0.05, damping);
    const w = Math.log(1000) / Math.min(z, 1);
    if (z >= 1) return u => { u = clamp(u); return u >= 1 ? 1 : 1 - Math.exp(-w * u) * (1 + w * u); };
    const wd = w * Math.sqrt(1 - z * z);
    return u => { u = clamp(u); if (u >= 1) return 1; return 1 - Math.exp(-z * w * u) * (Math.cos(wd * u) + (z * w / wd) * Math.sin(wd * u)); };
  }
  function overshootEase(s = 1.7) { const c3 = s + 1; return u => { u = clamp(u); return 1 + c3 * Math.pow(u - 1, 3) + s * Math.pow(u - 1, 2); }; }
  const EXPO = 1 - Math.pow(2, -10);
  const ease = {
    linear: u => clamp(u),                                                        // only rotation and progress
    arrive: u => { u = clamp(u); return (1 - Math.pow(2, -10 * u)) / EXPO; },     // long run-out (expo.out)
    leave: u => { u = clamp(u); return u * u * u; },                              // accelerating (power3.in)
    travel: u => { u = clamp(u); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; },  // soft on both ends
    soft: u => -(Math.cos(Math.PI * clamp(u)) - 1) / 2,                            // very soft, for opacity and color
    overshoot: overshootEase(1.7),
    spring: springEase(0.75),
    push: bezier(0.7, 0, 0.2, 1),                                                 // strong, for pushes and wipes
    bezier, withOvershoot: overshootEase, withSpring: springEase,
  };
  function easeOf(k, dflt) {
    if (typeof k === 'function') return k;
    if (k === undefined || k === null) return easeOf(dflt);
    if (Array.isArray(k)) return bezier(...k);
    const f = ease[k];
    if (typeof f !== 'function' || ['bezier', 'withOvershoot', 'withSpring'].includes(k)) throw new Error(`Ease "${k}" does not exist`);
    return f;
  }

  /** Default durations in seconds. Leave shorter than arrive, total stagger capped. */
  const DURATION = {
    flash: 0.15, short: 0.25, medium: 0.4, arrive: 0.6, leave: 0.4, spring: 0.9, draw: 1.0, counter: 1.4, travel: 1.2,
    word: 0.08, line: 0.14, list: 0.09, stagger_max: 0.5,
    transition: { cut: 0, fade: 0.6, push: 0.55, wipe: 0.6, iris: 0.7, zoom: 0.6 },
    boil: 12,                 // redraws per second for hand-made looks
  };
  const progress = (t, t0, d, k = 'travel') => d > 0 ? easeOf(k)((t - t0) / d) : (t >= t0 ? 1 : 0);

  // ------------------------------------------------------------------ Values, tracks, stagger
  function colorToRgb(c) {
    if (typeof c !== 'string') return null;
    const m = c.trim().match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i);
    if (!m) return null;
    let h = m[1]; if (h.length === 3) h = h.split('').map(x => x + x).join('');
    const n = parseInt(h, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255];
  }
  function between(a, b, k) {
    if (typeof a === 'number') return mix(a, b, k);
    const ca = colorToRgb(a), cb = colorToRgb(b);
    if (ca && cb) return `rgb(${ca.map((v, i) => Math.round(mix(v, cb[i], k))).join(',')})`;
    if (Array.isArray(a)) return a.map((v, i) => between(v, b[i], k));
    if (a && typeof a === 'object') { const o = {}; for (const key in a) o[key] = between(a[key], b[key], k); return o; }
    return k < 1 ? a : b;
  }
  /** Keyframe track: keys = [[t, value, ease?], ...] with absolute times; ease applies to the way to this key. */
  function track(keys, dflt = 'travel') {
    const ks = keys.map(k => ({ t: k[0], v: k[1], k: easeOf(k[2], dflt) })).sort((a, b) => a.t - b.t);
    if (!ks.length) throw new Error('Track without keyframes');
    return t => {
      if (t <= ks[0].t) return ks[0].v;
      const last = ks[ks.length - 1];
      if (t >= last.t) return last.v;
      let i = 0; while (ks[i + 1].t <= t) i++;
      const a = ks[i], b = ks[i + 1];
      return between(a.v, b.v, b.k((t - a.t) / (b.t - a.t)));
    };
  }
  /** Offsets for n elements: the next one starts before the previous one is done; total stagger at most max. */
  function stagger(n, gap = DURATION.list, max = DURATION.stagger_max) {
    if (n <= 1) return [0];
    const a = Math.min(gap, max / (n - 1));
    return Array.from({ length: n }, (_, i) => i * a);
  }

  // ------------------------------------------------------------------ Seeded randomness, hash, boil
  function hash(s) { s = String(s); let h = 0x811c9dc5; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); } return h >>> 0; }
  function random(seed) {
    let a = (typeof seed === 'number' ? seed : hash(seed)) >>> 0;
    return () => { a = (a + 0x6D2B79F5) >>> 0; let x = a; x = Math.imul(x ^ (x >>> 15), x | 1); x ^= x + Math.imul(x ^ (x >>> 7), x | 61); return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
  }
  /** Redraw step: integer, changes rate times per second ("boiling" of hand-drawn lines) */
  const boil = (t, rate = DURATION.boil) => Math.floor(t * rate + 1e-6);
  /** Offset [dx, dy] in [-strength, strength], boiled (jumps rate times per second), different per seed */
  function wiggle(t, seed, strength = 1, rate = DURATION.boil) { const r = random(hash(seed) ^ boil(t, rate)); return [(r() * 2 - 1) * strength, (r() * 2 - 1) * strength]; }

  // ------------------------------------------------------------------ Elements and their motions
  const DIRECTION = { down: [0, 1], up: [0, -1], left: [-1, 0], right: [1, 0] };
  const SVGNS = 'http://www.w3.org/2000/svg';
  const GEOMETRY = ['path', 'line', 'polyline', 'polygon', 'circle', 'ellipse', 'rect'];
  const REG = new Map();          // element -> record
  function record(el, sz) {
    let r = REG.get(el);
    if (!r) { r = { el, sz, anims: [], length: null }; REG.set(el, r); sz.elements.push(r); }
    return r;
  }
  function state(r, t) {
    const st = { x: 0, y: 0, yp: 0, s: 1, r: 0, o: 1, clip: null, shown: 1, draw: null, undraw: 0 };
    for (const a of r.anims) apply(st, a, t);
    return st;
  }
  function setInset(st, side, value) {
    if (!st.clip) st.clip = [0, 0, 0, 0];
    const i = { up: 0, right: 1, down: 2, left: 3 }[side];
    st.clip[i] = Math.max(st.clip[i], value);
  }
  const OPPOSITE = { left: 'right', right: 'left', up: 'down', down: 'up' };
  function apply(st, a, t) {
    if (a.type === 'move') {
      for (const k in a.tracks) {
        const v = a.tracks[k](t);
        if (k === 'x') st.x += v; else if (k === 'y') st.y += v; else if (k === 'scale') st.s *= v;
        else if (k === 'rotate') st.r += v; else if (k === 'opacity') st.o *= v;
      }
      return;
    }
    const u = a.d > 0 ? clamp((t - a.t0) / a.d) : (t >= a.t0 ? 1 : 0);
    const p = a.ease(u), o = a.opt;
    if (a.type === 'enter') {
      switch (a.kind) {
        case 'rise': { const w = o.distance !== undefined ? o.distance : 0.04 * K; const [dx, dy] = DIRECTION[o.from || 'down'];
          st.x += dx * w * (1 - p); st.y += dy * w * (1 - p); st.o *= ease.arrive(clamp(u * 1.6)); break; }
        case 'fade': st.o *= p; break;
        case 'wipe': { const from = o.from || 'left'; setInset(st, OPPOSITE[from], (1 - p) * 100); st.shown *= p; break; }
        case 'scale': st.s *= mix(o.from !== undefined ? o.from : 0.6, 1, p); st.o *= clamp(u / 0.35); break;
        case 'spring': st.s *= mix(o.from !== undefined ? o.from : 0.3, 1, p); st.o *= clamp(u / 0.2); break;
        case 'draw': st.draw = p; st.shown *= p > 0.01 ? 1 : 0; break;
        // mask: the element slides up from behind its own bottom edge (edge = its place in the layout)
        case 'mask': if (p < 1) { st.yp += (1 - p) * 100; setInset(st, 'down', (1 - p) * 100); } break;
        default: throw new Error(`Enter "${a.kind}" does not exist`);
      }
    } else {
      switch (a.kind) {
        case 'rise': { const w = 0.6 * (o.distance !== undefined ? o.distance : 0.04 * K); const [dx, dy] = DIRECTION[o.to || 'up'];
          st.x += dx * w * p; st.y += dy * w * p; st.o *= 1 - p; break; }
        case 'fade': st.o *= 1 - p; break;
        case 'wipe': { const to = o.to || 'right'; setInset(st, OPPOSITE[to], p * 100); st.shown *= 1 - p; break; }
        case 'scale': st.s *= mix(1, o.to !== undefined ? o.to : 0.8, p); st.o *= 1 - p; break;
        case 'draw': st.undraw = p; st.shown *= p < 0.99 ? 1 : 0; break;
        case 'mask': if (p > 0) { st.yp -= p * 100; setInset(st, 'up', p * 100); } break;   // up behind the top edge
        default: throw new Error(`Exit "${a.kind}" does not exist`);
      }
    }
  }
  function put(r, st) {
    const s = r.el.style;
    const tr = (st.x || st.y || st.yp || st.r || st.s !== 1)
      ? `translate(${st.x.toFixed(2)}px, ${st.y.toFixed(2)}px)${st.yp ? ` translateY(${st.yp.toFixed(3)}%)` : ''} rotate(${st.r.toFixed(3)}deg) scale(${st.s.toFixed(4)})` : 'none';
    const op = st.o.toFixed(4);
    // inset(0) clips at the border box, descenders reach beyond it: no clipping, no clip-path
    const clip = st.clip && st.clip.some(v => v > 1e-3) ? `inset(${st.clip.map(v => v.toFixed(3) + '%').join(' ')})` : 'none';
    s.transform = tr; s.opacity = op; s.clipPath = clip;
    let dash = '';
    if (r.length !== null && (st.draw !== null || st.undraw)) {
      const L = r.length, drawn = st.draw === null ? 1 : st.draw;
      s.strokeDasharray = `${L.toFixed(2)} ${(L + 2).toFixed(2)}`;
      s.strokeDashoffset = (L * (1 - drawn) - L * st.undraw).toFixed(2);
      dash = s.strokeDashoffset;
    }
    r.el._shown = st.shown;           // for checks.js: share that masks/drawing reveal
    return tr + op + clip + dash;
  }

  // ------------------------------------------------------------------ Scenes and transitions
  const KINDS = Object.create(null), LAYERS = [];   // no prototype: a kind called "constructor" is unknown, not Object
  let SZ = [], FILMSZ = null, EDGES = [], FONT_ERRORS = [];
  const TR = {
    cut: { ease: 'linear', in() {}, out() {} },
    fade: { ease: 'soft', in(p, o, z) { z.op *= p; z.blend = 'plus-lighter'; z.shown *= p; }, out(p, o, z) { z.op *= 1 - p; z.shown *= 1 - p; } },
    push: { ease: 'push',
      in(p, o, z) { const [dx, dy] = DIRECTION[o.direction || 'left']; z.tx -= dx * (1 - p) * W; z.ty -= dy * (1 - p) * H; },
      out(p, o, z) { const [dx, dy] = DIRECTION[o.direction || 'left']; z.tx += dx * p * W; z.ty += dy * p * H; } },
    wipe: { ease: 'push',
      in(p, o, z) { const r = o.direction || 'right'; z.clip = insetText(r, 'in', p); z.shown *= p; },
      out(p, o, z) { const r = o.direction || 'right'; z.clip = insetText(r, 'out', p); z.shown *= 1 - p; } },
    iris: { ease: 'travel',
      in(p, o, z) { const [cx, cy, R] = irisGeometry(o); z.clip = `circle(${(p * R).toFixed(2)}px at ${cx}px ${cy}px)`; z.shown *= p; },
      out(p, o, z) { const [cx, cy, R] = irisGeometry(o); const r = (p * R).toFixed(2);
        z.clip = `path(evenodd, "M0 0H${W}V${H}H0Z M${cx - r} ${cy} a${r} ${r} 0 1 0 ${2 * r} 0 a${r} ${r} 0 1 0 ${-2 * r} 0Z")`; z.shown *= 1 - p; } },
    // fade and zoom: opacities add up to 1 (old 1 − q, new q, new with plus-lighter in the isolated group #scenes);
    // so every pixel is a mix of the two source frames and never brighter than both.
    zoom: { ease: 'linear',
      in(p, o, z) { const [cx, cy] = irisGeometry(o); z.s *= mix(0.75, 1, ease.arrive(p)); z.op *= ease.soft((p - 0.2) / 0.6); z.blend = 'plus-lighter'; z.shown *= ease.soft((p - 0.2) / 0.6); z.origin = `${cx}px ${cy}px`; },
      out(p, o, z) { const [cx, cy] = irisGeometry(o); z.s *= mix(1, o.factor || 2.5, ease.leave(p)); z.op *= 1 - ease.soft((p - 0.2) / 0.6); z.shown *= 1 - ease.soft((p - 0.2) / 0.6); z.origin = `${cx}px ${cy}px`; } },
  };
  function insetText(r, which, p) {
    // r = direction the edge travels. The new scene appears behind the edge, the old one disappears ahead of it.
    const v = which === 'in' ? (1 - p) * 100 : p * 100;
    const side = which === 'in' ? r : OPPOSITE[r];
    const i = { up: 0, right: 1, down: 2, left: 3 }[side];
    const a = [0, 0, 0, 0]; a[i] = v;
    return `inset(${a.map(x => x.toFixed(3) + '%').join(' ')})`;
  }
  function irisGeometry(o) {
    const cx = Math.round((o.x !== undefined ? o.x : 0.5) * W), cy = Math.round((o.y !== undefined ? o.y : 0.5) * H);
    const R = Math.max(Math.hypot(cx, cy), Math.hypot(W - cx, cy), Math.hypot(cx, H - cy), Math.hypot(W - cx, H - cy)) + 2;
    return [cx, cy, R];
  }
  function transitionOf(def) {
    let u = def.transition !== undefined ? def.transition : (DB.transition !== undefined ? DB.transition : 'fade');
    if (typeof u === 'string') { const [kind, direction] = u.split('-'); u = { kind, direction }; }
    u = Object.assign({}, u);
    if (!TR[u.kind]) throw new Error(`Transition "${u.kind}" does not exist (${Object.keys(TR).join(', ')})`);
    if (u.duration === undefined) u.duration = DURATION.transition[u.kind];
    if (u.direction !== undefined && !DIRECTION[u.direction]) throw new Error(`Direction "${u.direction}" does not exist (left, right, up, down)`);
    return u;
  }

  // ------------------------------------------------------------------ Time anchors
  function timeAnchor(sz, at, dflt) {
    if (at === undefined || at === null || at === '') return dflt !== undefined ? dflt : sz.visible + 0.1;
    if (typeof at === 'number') return sz.a + at;                         // offset from the scene start
    if (typeof at === 'object' && typeof at.absolute === 'number') return at.absolute;   // exception
    const m = String(at).match(/^\s*(.+?)\s*(?:([+-])\s*(\d*\.?\d+))?\s*$/);
    if (!m) throw new Error(`Time "${at}" not understood`);
    const name = m[1], off = m[2] ? (m[2] === '-' ? -1 : 1) * parseFloat(m[3]) : 0;
    let base;
    if (name === 'start') base = sz.a;
    else if (name === 'visible') base = sz.visible;
    else if (name === 'end') base = sz.end;
    else if (name.startsWith('#')) {
      const [id, part = 'start'] = name.slice(1).split('.');
      const s = SZ.find(x => x.id === id);
      if (!s) throw new Error(`Scene "${id}" does not exist (time "${at}" in ${sz.id})`);
      if (!['start', 'visible', 'end'].includes(part)) throw new Error(`"${at}": after #scene only .start, .visible or .end`);
      base = part === 'start' ? s.a : s[part];
    } else if (name.startsWith('@')) {
      const [id, part] = name.slice(1).split('.');
      const s = TL.segments.find(x => x.id === id);
      if (!s) throw new Error(`Segment "${id}" does not exist (time "${at}" in ${sz.id})`);
      base = part === 'end' ? s.end : s.start;
    } else {
      const v = Object.hasOwn(TL.markers, name) ? TL.markers[name] : undefined;   // own entries only: 'valueOf' is no marker
      if (v === undefined) throw new Error(`Marker {${name}} is in no narration text (time "${at}" in ${sz.id})`);
      base = v;
    }
    return base + off;
  }

  // ------------------------------------------------------------------ API for scenes and layers
  function makeApi(sz, root) {
    const time = (at, dflt) => sz.film && typeof at === 'number' ? at : timeAnchor(sz, at, dflt);
    function tag(e) { if (e.setAttribute) e.setAttribute(sz.film ? 'data-layer' : 'data-scene', sz.id); return e; }
    function prepare(el, transform) {
      if (el instanceof SVGElement) { el.style.transformBox = 'fill-box'; el.style.transformOrigin = '50% 50%'; }
      else if (transform && !el.style.display) {
        const d = el.isConnected ? getComputedStyle(el).display : (['SPAN', 'A', 'B', 'I', 'EM', 'STRONG'].includes(el.tagName) ? 'inline' : 'block');
        if (d === 'inline') el.style.display = 'inline-block';      // transform has no effect on inline elements
      }
    }
    function words(el) {
      if (el._words) return el._words;
      const spans = [], w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), nodes = [];
      let n; while ((n = w.nextNode())) nodes.push(n);
      for (const k of nodes) {
        const parts = k.nodeValue.split(/(\s+)/), frag = document.createDocumentFragment();
        for (const x of parts) {
          if (!x) continue;
          if (/^\s+$/.test(x)) frag.appendChild(document.createTextNode(x));
          else { const s = document.createElement('span'); s.className = 'mw-word'; s.textContent = x; tag(s); frag.appendChild(s); spans.push(s); }
        }
        k.parentNode.replaceChild(frag, k);
      }
      el._words = spans; return spans;
    }
    function geometry(el) {
      if (el instanceof SVGGeometryElement) return [el];
      return [...el.querySelectorAll(GEOMETRY.join(','))];
    }
    const api = {
      id: sz.id, scene: sz.def, content: sz.content, root,
      get start() { return sz.a; }, get visible() { return sz.visible; }, get end() { return sz.end; },
      width: W, height: H, short: K, fps: FPS, ease, DURATION,
      time,
      el(tagName, cls, text) { const e = document.createElement(tagName); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return tag(e); },
      html(tagName, cls, html) { const e = document.createElement(tagName); if (cls) e.className = cls; e.innerHTML = html; return tag(e); },
      svg(tagName, attrs = {}, children = []) {
        const e = document.createElementNS(SVGNS, tagName);
        for (const k in attrs) e.setAttribute(k, attrs[k]);
        for (const c of children) e.appendChild(c);
        return tag(e);
      },
      image(name, cls) {
        const url = (window.FILM.images || {})[name];
        if (!url) throw new Error(`Image "${name}" is not in assets\\images (scene ${sz.id})`);
        const e = document.createElement('img'); e.src = url; if (cls) e.className = cls; return tag(e);
      },
      /** Enter: kind rise | fade | wipe | scale | spring | mask | draw | words | lines (words/lines: opt.kind picks the kind per word/line) */
      enter(el, at, kind = 'rise', opt = {}) {
        const t0 = time(at);
        if (kind === 'words' || kind === 'lines') {
          const spans = words(el);
          const fs = parseFloat(getComputedStyle(el).fontSize) || 0.04 * K;
          const o2 = Object.assign({ distance: 0.35 * fs }, opt, { kind: undefined });
          const sub = opt.kind || 'rise';
          if (kind === 'words') {
            const off = stagger(spans.length, opt.gap !== undefined ? opt.gap : DURATION.word, opt.max !== undefined ? opt.max : DURATION.stagger_max);
            spans.forEach((s, i) => api.enter(s, { absolute: t0 + off[i] }, sub, o2));
          } else {
            sz.afterLayout.push(() => {
              const lines = [];
              for (const s of spans) { const y = Math.round(s.getBoundingClientRect().top); let z = lines.find(q => Math.abs(q.y - y) < 4); if (!z) lines.push(z = { y, s: [] }); z.s.push(s); }
              lines.sort((a, b) => a.y - b.y);
              const off = stagger(lines.length, opt.gap !== undefined ? opt.gap : DURATION.line, opt.max !== undefined ? opt.max : DURATION.stagger_max * 2);
              lines.forEach((z, i) => z.s.forEach(s => api.enter(s, { absolute: t0 + off[i] }, sub, o2)));
            });
          }
          return spans;
        }
        if (kind === 'draw') {
          const gs = geometry(el);
          if (!gs.length) throw new Error(`draw needs SVG paths (scene ${sz.id})`);
          gs.forEach((g, i) => {
            const r = record(g, sz); r.length = g.getTotalLength();
            r.anims.push({ type: 'enter', kind, t0: t0 + (opt.stagger || 0) * i, d: opt.duration !== undefined ? opt.duration : DURATION.draw, ease: easeOf(opt.ease, 'travel'), opt });
          });
          return el;
        }
        const dflt = { rise: 'arrive', fade: 'arrive', wipe: 'arrive', scale: 'overshoot', spring: 'spring', mask: 'arrive' }[kind];
        if (!dflt) throw new Error(`Enter "${kind}" does not exist (rise, fade, wipe, scale, spring, mask, draw, words, lines)`);
        prepare(el, kind !== 'fade' && kind !== 'wipe');
        const d = opt.duration !== undefined ? opt.duration : (kind === 'spring' ? DURATION.spring : DURATION.arrive);
        const k = kind === 'spring' && opt.damping !== undefined && opt.ease === undefined ? springEase(opt.damping) : easeOf(opt.ease, dflt);
        record(el, sz).anims.push({ type: 'enter', kind, t0, d, ease: k, opt });
        return el;
      },
      /** Exit within the scene: kind rise | fade | wipe | scale | mask | draw */
      exit(el, at, kind = 'rise', opt = {}) {
        const t0 = time(at);
        if (kind === 'draw') {
          geometry(el).forEach(g => { const r = record(g, sz); if (r.length === null) r.length = g.getTotalLength();
            r.anims.push({ type: 'exit', kind, t0, d: opt.duration !== undefined ? opt.duration : 0.6, ease: easeOf(opt.ease, 'travel'), opt }); });
          return el;
        }
        if (!['rise', 'fade', 'wipe', 'scale', 'mask'].includes(kind)) throw new Error(`Exit "${kind}" does not exist (rise, fade, wipe, scale, mask, draw)`);
        const targets = el._words && opt.each ? el._words : [el];
        targets.forEach(z => { prepare(z, kind === 'rise' || kind === 'scale' || kind === 'mask');
          record(z, sz).anims.push({ type: 'exit', kind, t0, d: opt.duration !== undefined ? opt.duration : DURATION.leave, ease: easeOf(opt.ease, 'leave'), opt }); });
        return el;
      },
      /** free motion through keyframe tracks per property: x, y (px), scale, rotate (degrees), opacity */
      move(el, tracks, dflt = 'travel') {
        prepare(el, true);
        const fns = {};
        for (const k in tracks) {
          if (!['x', 'y', 'scale', 'rotate', 'opacity'].includes(k)) throw new Error(`move does not know "${k}" (x, y, scale, rotate, opacity)`);
          fns[k] = api.track(tracks[k], dflt, 'move.' + k);
        }
        const zs = Object.values(tracks).flat().map(k => time(k[0]));            // for sheets: when something moves
        record(el, sz).anims.push({ type: 'move', tracks: fns, t0: Math.min(...zs), d: Math.max(...zs) - Math.min(...zs) });
        return el;
      },
      /** Track with time anchors: [[at, value, ease?], ...] -> function of t */
      // keys must be in time order: sorting would silently reverse the direction for a swapped marker (2026-12-13)
      track(keys, dflt = 'travel', name = 'track') {
        const ts = keys.map(k => time(k[0]));
        for (let i = 1; i < ts.length; i++) {
          // the same target time computed two ways ('start+0.2' against {absolute: 0.3}) is equal, not an error;
          // aligned so that the stable sort keeps the order of the jump
          if (ts[i] < ts[i - 1] && ts[i - 1] - ts[i] <= 1e-6) { ts[i] = ts[i - 1]; continue; }
          if (ts[i] >= ts[i - 1]) continue;
          const b = j => `${JSON.stringify(keys[j][0])} (${ts[j].toFixed(3)} s)`;
          throw new Error(`Track "${name}" in scene ${sz.id}: key ${i + 1} at ${b(i)} is before key ${i} at ${b(i - 1)}; give keys in time order`);
        }
        return track(keys.map((k, i) => [ts[i], k[1], k[2]]), dflt);
      },
      progress(at, duration, k = 'travel') { const t0 = time(at); return t => progress(t, t0, duration, k); },
      /** let several elements enter staggered */
      stagger(els, at, kind = 'rise', opt = {}) {
        const t0 = time(at);
        const off = stagger(els.length, opt.gap !== undefined ? opt.gap : DURATION.list, opt.max !== undefined ? opt.max : DURATION.stagger_max);
        els.forEach((e, i) => api.enter(e, { absolute: t0 + off[i] }, kind, opt));
        return off.map(o => t0 + o);
      },
      /** camera as transform of the world: x, y (px), zoom (1 = normal), rotate (degrees), each as a track */
      camera(tracks, dflt = 'travel') {
        if (sz.film) throw new Error('The camera exists only in scenes');
        sz.camera = {};
        for (const k in tracks) {
          if (!['x', 'y', 'zoom', 'rotate'].includes(k)) throw new Error(`camera does not know "${k}" (x, y, zoom, rotate)`);
          sz.camera[k] = api.track(tracks[k], dflt, 'camera.' + k);
        }
      },
      /** another layer with a parallax factor (0 = stands still, 1 = world, >1 = foreground) */
      layer(factor, { front = factor > 1 } = {}) {
        const e = document.createElement('div'); e.className = 'mw-layer'; e.dataset.factor = factor;
        if (front) sz.el.appendChild(e); else sz.el.insertBefore(e, sz.el.firstChild);
        sz.layers.push({ el: e, f: factor });
        return e;
      },
      counter(el, { from = 0, to, at, duration = DURATION.counter, ease: k = 'arrive', format } = {}) {
        const t0 = time(at), f = format || (v => String(Math.round(v)));
        el.dataset.check = ((el.dataset.check || '') + ' counter').trim();   // reading time applies only to the final value
        if (!el.firstChild) el.appendChild(document.createTextNode(''));
        const node = el.firstChild;
        sz.custom.push(t => { const s = f(mix(from, to, progress(t, t0, duration, k))); if (node.nodeValue !== s) node.nodeValue = s; return s; });
        node.nodeValue = f(from);
        return el;
      },
      /** own drawing function per frame; fn(t) may depend only on t and returns a signature */
      everyFrame(fn) { sz.custom.push(fn); },
      afterLayout(fn) { sz.afterLayout.push(fn); },
      get overlay() { return OVER; },
      random, hash, boil, wiggle, staggerTimes: stagger, clamp, mix,
    };
    return api;
  }

  // ------------------------------------------------------------------ Build
  function build() {
    DB = window.FILM.script; TL = window.FILM.timeline;
    W = DB.width; H = DB.height; FPS = DB.fps; K = Math.min(W, H); TOTAL = TL.total;
    document.documentElement.style.setProperty('--mw-width', W + 'px');
    document.documentElement.style.setProperty('--mw-height', H + 'px');
    document.documentElement.style.setProperty('--short', K + 'px');
    document.body.style.width = W + 'px'; document.body.style.height = H + 'px';
    const time = {}; TL.segments.forEach(s => (time[s.id] = s));
    DB.segments.forEach(s => { if (!time[s.id]) throw new Error(`Segment ${s.id} is missing from the timeline (timeline stale?)`); });
    SZ = [];
    DB.segments.forEach(s => {
      if (s.scene) SZ.push({ id: s.id, def: s.scene, segs: [s.id] });
      else if (SZ.length) SZ[SZ.length - 1].segs.push(s.id);
      else throw new Error('The first segment needs a scene');
    });
    SZ.forEach(sz => {
      sz.a = time[sz.segs[0]].start; sz.e = time[sz.segs[sz.segs.length - 1]].end;
      const { kind, transition, content, ...rest } = sz.def;
      sz.kind = kind; sz.content = content !== undefined ? content : rest;
      sz.elements = []; sz.custom = []; sz.afterLayout = []; sz.layers = []; sz.camera = null;
    });
    // transition window: centered on the boundary between the end of the old and the start of the new scene
    SZ.forEach((sz, k) => {
      if (k === 0) { sz.enter = null; sz.from = -Infinity; sz.visible = 0; return; }
      const prev = SZ[k - 1];
      const g = Math.min(sz.a, Math.max((prev.e + sz.a) / 2, prev.a));
      const tr = transitionOf(sz.def);
      const roomBefore = g - prev.visible, roomAfter = sz.e - g;
      const d = Math.max(0, Math.min(tr.duration, roomBefore, roomAfter));
      sz.enter = Object.assign(tr, { from: g - d / 2, to: g + d / 2, boundary: g, easeFn: easeOf(tr.ease, TR[tr.kind].ease) });
      if (d === 0) sz.enter.to = sz.enter.from = g;
      sz.from = sz.enter.from; sz.visible = sz.enter.to;
    });
    SZ.forEach((sz, k) => { const n = SZ[k + 1]; sz.next = n || null; sz.to = n ? n.enter.to : Infinity; sz.end = n ? n.enter.from : TOTAL; });

    const stage = document.getElementById('scenes');
    for (const sz of SZ) {
      const fn = KINDS[sz.kind];
      if (!fn) throw new Error(`Unknown scene kind "${sz.kind}" (segment ${sz.id}); known: ${Object.keys(KINDS).join(', ') || 'none'}`);
      const sec = document.createElement('section'); sec.className = `mw-scene kind-${sz.kind}`; sec.dataset.id = sz.id;
      const root = document.createElement('div'); root.className = 'mw-layer mw-world'; root.dataset.factor = 1;
      sec.appendChild(root); stage.appendChild(sec);
      sz.el = sec; sz.layers.push({ el: root, f: 1 });
      if (sz.def.background) sec.style.background = sz.def.background;
      sec.style.display = 'block';
      fn(root, sz.content, makeApi(sz, root));
      sz.afterLayout.forEach(f => f());
      sec.style.display = 'none';
      if (sz.enter && sz.enter.edge !== false && ['wipe', 'iris'].includes(sz.enter.kind) && sz.enter.to > sz.enter.from) {
        const kd = document.createElement('div'); kd.className = 'mw-edge'; stage.appendChild(kd);
        EDGES.push({ el: kd, sz });
      }
    }
    // elements a scene places outside its section (e.g. in api.overlay) are always computed
    for (const sz of SZ) sz.escaped = sz.elements.filter(r => !sz.el.contains(r.el));

    // film-wide layers
    FILMSZ = { id: 'film', film: true, a: 0, visible: 0, end: TOTAL, elements: [], custom: [], afterLayout: [], layers: [] };
    const ai = DB.ai_notice;
    const aiText = typeof ai === 'string' ? ai : (ai && ai.text) || '';
    if (aiText) {
      const until = typeof ai === 'object' && ai.until !== undefined ? ai.until : TOTAL + 1;
      LAYERS.push({ where: 'over', frame: true, fn: (root, api) => {
        const e = api.el('div', 'mw-ai', aiText);
        e.style.cssText += `left:${Math.round(0.06 * K)}px; bottom:${Math.round(0.06 * K)}px; font-size:${Math.round(0.03 * K)}px;`;
        root.appendChild(e);
        api.move(e, { opacity: [[0, 1], [Math.max(0, until - 0.4), 1], [until, 0, 'leave']] });
      } });
    }
    for (const ly of LAYERS) {
      const c = document.createElement('div'); c.className = 'mw-film-layer' + (ly.frame ? ' mw-frame' : '');
      c.style.cssText = 'position:absolute;inset:0;';
      if (ly.frame) c.dataset.check = 'frame';
      (ly.where === 'under' ? UNDER : OVER).appendChild(c);
      const before = FILMSZ.elements.length, beforeC = FILMSZ.custom.length;
      ly.fn(c, makeApi(FILMSZ, c));
      FILMSZ.elements.slice(before).forEach(r => (r.frame = !!ly.frame));
      FILMSZ.custom.slice(beforeC).forEach(f => (f.frame = !!ly.frame));
    }
    FILMSZ.afterLayout.forEach(f => f());
  }

  function transitionState(sz, t) {
    const z = { tx: 0, ty: 0, s: 1, op: 1, clip: '', blend: '', shown: 1, origin: '50% 50%' };
    const run = (tr, which) => {
      const u = tr.to > tr.from ? clamp((t - tr.from) / (tr.to - tr.from)) : 1;
      TR[tr.kind][which](tr.easeFn(u), tr, z);
    };
    if (sz.enter && t < sz.enter.to) run(sz.enter, 'in');
    if (sz.next && t >= sz.next.enter.from && sz.next.enter.to > sz.next.enter.from) run(sz.next.enter, 'out');
    return z;
  }
  function putSection(sz, z) {
    const s = sz.el.style;
    const tr = (z.tx || z.ty || z.s !== 1) ? `translate(${z.tx.toFixed(2)}px, ${z.ty.toFixed(2)}px) scale(${z.s.toFixed(4)})` : 'none';
    s.transform = tr; s.transformOrigin = z.origin; s.opacity = z.op.toFixed(4); s.clipPath = z.clip || 'none';
    s.mixBlendMode = z.blend || 'normal';
    // shrunk scene in a zoom: background surfaces beyond the frame edge (.surface, inset -10 %) cover the gap instead of the stage showing through
    s.overflow = z.s < 1 ? 'visible' : '';
    sz.el._shown = z.shown;
    // the signature carries what is set, at the precision it is set with (opacity had three decimals here and four in the
    // style: the first frames of a slow fade were reused; same error as in putCamera, 2026-12-21)
    return tr + z.origin + s.opacity + z.clip + z.blend + s.overflow;
  }
  function putCamera(sz, t) {
    if (!sz.camera) return '';
    const c = sz.camera;
    const x = c.x ? c.x(t) : 0, y = c.y ? c.y(t) : 0, z = c.zoom ? c.zoom(t) : 1, r = c.rotate ? c.rotate(t) : 0;
    const sig = [];
    for (const e of sz.layers) {
      const f = e.f, s = (1 + (z - 1) * f).toFixed(5);
      e.el.style.transform = `scale(${s}) rotate(${(r * f).toFixed(4)}deg) translate(${(-x * f).toFixed(2)}px, ${(-y * f).toFixed(2)}px)`;
      // SVG text gets its scaled font only on layout; a CSS scale of an ancestor does not trigger one, so the font size
      // of an earlier frame would remain (the frame would depend on its predecessor). When the scale changes,
      // re-insert the SVG roots: fresh layout with the current scale.
      if (e.scale !== s) {
        e.scale = s;
        for (const svg of e.el.querySelectorAll('svg')) if (svg.querySelector('text') && !(svg.parentElement && svg.parentElement.closest('svg'))) svg.parentNode.insertBefore(svg, svg.nextSibling);
      }
      sig.push(e.el.style.transform);
    }
    // The signature is the transform that is applied, per layer. Rounded more coarsely than the transform (three decimals
    // against five for the scale), a slow move stood still in the signature while the picture changed: render.mjs reused
    // stale frames, and the seam check found them (2026-12-21, test_picture_camera_reuse).
    return sig.join(';');
  }
  function putEdges(t) {
    for (const k of EDGES) {
      const tr = k.sz.enter, s = k.el.style;
      if (t < tr.from || t >= tr.to) { s.display = 'none'; continue; }
      const p = tr.easeFn((t - tr.from) / (tr.to - tr.from));
      s.display = 'block'; s.background = ''; s.border = ''; s.borderRadius = '';
      const thick = Math.max(4, Math.round(0.012 * K));
      if (tr.kind === 'wipe') {
        const r = tr.direction || 'right', color = tr.color || 'var(--accent, #e0572e)';
        s.background = color; s.transform = 'none';
        if (r === 'right' || r === 'left') { const x = r === 'right' ? p * W : (1 - p) * W; s.left = (x - thick / 2).toFixed(1) + 'px'; s.top = '0px'; s.width = thick + 'px'; s.height = H + 'px'; }
        else { const y = r === 'down' ? p * H : (1 - p) * H; s.top = (y - thick / 2).toFixed(1) + 'px'; s.left = '0px'; s.height = thick + 'px'; s.width = W + 'px'; }
      } else {
        const [cx, cy, R] = irisGeometry(tr), r = p * R;
        s.left = (cx - r).toFixed(1) + 'px'; s.top = (cy - r).toFixed(1) + 'px'; s.width = s.height = (2 * r).toFixed(1) + 'px';
        s.borderRadius = '50%'; s.border = `${thick}px solid ${tr.color || 'var(--accent, #e0572e)'}`; s.transform = 'translate(-' + thick + 'px,-' + thick + 'px)';
        s.boxSizing = 'content-box';
      }
    }
  }
  // everyFrame without a return value: the frame must not be reused (signature with t), but stillness cannot be checked there
  // taken at load time: a scene element with the id "over" or "under" must not be found instead
  const UNDER = document.getElementById('under'), OVER = document.getElementById('over');
  let NO_SIG = new Set();
  // who = null: frame layer, not content, never reported (a scene may itself be called "frame")
  function sigOf(fn, t, who) { const v = fn(t); if (v === undefined) { if (who !== null) NO_SIG.add(who); return 't' + t; } return String(v); }

  window.renderFrame = function (t) {
    const content = [], frame = [];
    NO_SIG = new Set();
    for (const sz of SZ) {
      const on = t >= sz.from && t < sz.to;
      if (!on) {
        if (sz.el.style.display !== 'none') sz.el.style.display = 'none';
        for (const r of sz.escaped) content.push(put(r, state(r, t)));
        continue;
      }
      sz.el.style.display = 'block';
      content.push(sz.id, putSection(sz, transitionState(sz, t)), putCamera(sz, t));
      for (const r of sz.elements) content.push(put(r, state(r, t)));
      for (const fn of sz.custom) content.push(sigOf(fn, t, sz.id));
    }
    putEdges(t);
    content.push(EDGES.map(k => k.el.style.display === 'block' ? k.el.style.left + k.el.style.top + k.el.style.width : '').join(''));
    for (const r of FILMSZ.elements) (r.frame ? frame : content).push(put(r, state(r, t)));
    for (const fn of FILMSZ.custom) (fn.frame ? frame : content).push(sigOf(fn, t, fn.frame ? null : 'film'));
    window.Engine.noSignature = [...NO_SIG];
    window.Engine.contentSignature = content.join('|');
    return window.Engine.contentSignature + '#' + frame.join('|');
  };

  // ------------------------------------------------------------------ Loading: fonts, images
  async function load() {
    const fonts = [...document.fonts];
    await Promise.all(fonts.map(f => f.status === 'loaded' ? null : f.load().catch(() => FONT_ERRORS.push(f.family.replace(/["']/g, '')))));
    await document.fonts.ready;
    const images = window.FILM.images || {};
    await Promise.all(Object.entries(images).map(([name, url]) => new Promise((ok, fail) => {
      const i = new Image(); i.src = url;
      i.decode().then(ok, () => fail(new Error(`Image ${name} cannot be loaded/decoded`)));
    })));
  }

  function info() {
    const segTime = Object.create(null); TL.segments.forEach(s => (segTime[s.id] = s));
    const markerSeg = Object.create(null); TL.segments.forEach(s => (s.words || []).forEach(w => (w.markers || []).forEach(m => (markerSeg[m] = s.id))));
    for (const [m, v] of Object.entries(TL.markers || {})) {   // marker without a following word (end of text): the last segment that has started by then
      if (m in markerSeg) continue;
      const s = TL.segments.filter(x => x.start <= v + 1e-6).pop();
      if (s) markerSeg[m] = s.id;
    }
    return {
      width: W, height: H, fps: FPS, short: K, total: TOTAL, font_errors: FONT_ERRORS,
      scenes: SZ.map(sz => {
        const anim = [];
        for (const r of sz.elements) for (const a of r.anims) anim.push([a.t0, a.t0 + a.d, a.type]);
        // settled/motion: from the enters; move counts only in scenes without enters (a continuous rotation settles nothing)
        const inWindow = a => a[1] > sz.visible && a[0] < sz.end;
        let enters = anim.filter(a => a[2] === 'enter' && inWindow(a));
        if (!enters.length) enters = anim.filter(a => a[2] === 'move' && inWindow(a));
        const lo = sz.visible + 0.05, hi = Math.max(lo, sz.end - 0.05);
        const settled = clamp(enters.length ? Math.max(...enters.map(a => a[1])) + 0.1 : lo, lo, hi);
        let best = (lo + settled) / 2, bestN = 0;
        for (let t = lo; t <= settled; t += 1 / FPS) { const n = enters.filter(a => a[0] <= t && t < a[1]).length; if (n > bestN) { bestN = n; best = t; } }
        // the first segment of the scene also covers the pause before it (the scene starts in the middle of the pause)
        const windows = key => DB.segments.filter(s => sz.segs.includes(s.id) && s[key])
          .map(s => [s.id === sz.segs[0] ? Math.min(sz.visible, segTime[s.id].start) : segTime[s.id].start, segTime[s.id].end]);
        return {
          id: sz.id, kind: sz.kind, a: sz.a, e: sz.e, from: Number.isFinite(sz.from) ? sz.from : 0, to: Number.isFinite(sz.to) ? sz.to : TOTAL,
          visible: sz.visible, end: sz.end, segments: sz.segs,
          enter: sz.enter ? { kind: sz.enter.kind, from: sz.enter.from, to: sz.enter.to, boundary: sz.enter.boundary } : null,
          settled, motion: best, allow_empty: windows('allow_empty'), allow_still: windows('allow_still'),
          camera: !!sz.camera,
          // assign markers through their segment (a marker at a segment start or at the end of text is not always inside the scene's visible window)
          markers: Object.entries(TL.markers || {}).filter(([k, v]) => (k in markerSeg ? sz.segs.includes(markerSeg[k]) : v >= sz.visible && v < sz.end)).sort((a, b) => a[1] - b[1]),
          // ends of the enters a marker triggers (for sheets: "settled state" after each marker)
          enter_ends: anim.filter(a => a[2] === 'enter' || a[2] === 'move').map(a => [a[0], a[1]]),
        };
      }),
    };
  }

  window.Engine = {
    kind(name, fn) { KINDS[name] = fn; },
    layer(where, fn, { frame = false } = {}) { LAYERS.push({ where, fn, frame }); },
    /** grain as a frame layer above everything: strength 0..1 (0.04–0.08 subtle), rate = changes per second */
    grain({ strength = 0.06, rate = DURATION.boil, frequency = 0.9 } = {}) {
      LAYERS.push({ where: 'over', frame: true, fn: (root, api) => {
        const w = Math.ceil(W / 2), h = Math.ceil(H / 2);
        const svg = api.svg('svg', { width: w, height: h, viewBox: `0 0 ${w} ${h}`, class: 'mw-grain' });
        const turb = api.svg('feTurbulence', { type: 'fractalNoise', baseFrequency: frequency, numOctaves: 2, seed: 1, stitchTiles: 'stitch' });
        const filt = api.svg('filter', { id: 'mw-grain-f', x: 0, y: 0, width: '100%', height: '100%' },
          [turb, api.svg('feColorMatrix', { type: 'saturate', values: 0 })]);
        svg.append(api.svg('defs', {}, [filt]), api.svg('rect', { width: w, height: h, filter: 'url(#mw-grain-f)' }));
        svg.style.transform = 'scale(2)'; svg.style.opacity = strength; svg.style.mixBlendMode = 'overlay';
        root.appendChild(svg);
        // seed salt 'korn' kept from the German version: the grain pattern of every frame stays identical
        api.everyFrame(t => { const k = boil(t, rate); turb.setAttribute('seed', String(1 + (hash('korn' + k) % 997))); return k; });
      } });
    },
    async start() {
      await load();
      build();
      window.renderFrame(0);
      window.READY = true;
    },
    info, scenes: () => SZ, filmLayer: () => FILMSZ,
    ease, DURATION, progress, track, stagger, random, hash, boil, wiggle, clamp, mix, bezier,
    contentSignature: '', noSignature: [],
  };
})();
