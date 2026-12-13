/* scenes.js: THE FILM. Everything in this file is content and design of this one film.
 *
 * Where the engine stops and the film begins:
 *   Engine (tools\render\engine.js, do not change): timeline, scene windows, transitions from script.json (scene.transition),
 *     eases, enters/exits, tracks, camera, layers, grain, AI notice, renderFrame(t), checks.
 *   Film (this file + style.css + script.json): which scene kinds exist, what is in them, when what happens.
 *
 * Rules the engine cannot enforce:
 *   - Times always as anchors: 'visible+0.2', 'end-0.5', a marker from the narration ('price'), '#scene.end'.
 *     A bare number means "seconds after the scene start"; absolute seconds ({absolute: 3.2}) only as an exception.
 *   - What changes per frame, only through api.enter/exit/move/camera/counter or api.everyFrame(t => ...), and only from t.
 *   - Positions as a share of width/height, sizes through --short in style.css: then the same film also works in portrait.
 *   - An element the engine moves belongs to it: do not set transform, opacity and clip-path yourself.
 */

// Measures shared by several scenes and the leitmotif (shares of width/height)
const TEMPLATE = {
  ring: [0.74, 0.5],                 // center of the rings in scene 1
  shapesX: [0.30, 0.50, 0.70],       // shapes in scene 2
  shapesY: 0.47,
  travel: 0.04,                      // camera in scene 2: arrives from -0.04 of the width and stands before text comes
  arrive: 0.6,                       // s after visible, then the camera stands
  line: [[0.40, 0.66], [0.50, 0.50], [0.60, 0.58], [0.72, 0.40], [0.84, 0.34]],
  lineFrom: 1.15,                    // s after the marker {number}: the line starts when the counter stands (one after the other, not at once)
  draw: 1.2,                         // s, duration of the line drawing in scene 3
};
const px = (p, api) => [p[0] * api.width, p[1] * api.height];

// smooth path through points (Catmull-Rom as cubic Bézier curves)
function smoothPath(pts) {
  const f = v => v.map(x => x.toFixed(1)).join(',');
  let d = `M ${f(pts[0])}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    d += ` C ${f([p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6])} ${f([p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6])} ${f(p2)}`;
  }
  return d;
}
const color = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

// ------------------------------------------------------------------ Scene 1: opening
Engine.kind('opening', (root, content, api) => {
  const W = api.width, H = api.height, K = api.short;
  // background: rings on their own layer (parallax 0.5), rotate linearly, two are drawn
  const deep = api.layer(0.5);
  const [cx, cy] = px(TEMPLATE.ring, api);
  const rings = api.svg('svg', { class: 'full', width: W, height: H });
  const r = [0.12, 0.22, 0.34].map((f, i) => api.svg('circle', { cx, cy, r: f * K, fill: 'none', stroke: i ? 'var(--line)' : 'var(--accent)',
    'stroke-width': i ? 3 : 5, opacity: i ? 1 : 0.55 }));
  const group = api.svg('g', {}, r);                     // rotates around the ring center (transform-box: fill-box)
  rings.appendChild(group); deep.appendChild(rings);
  // seconds instead of a marker: the rings start before the first word (r[1] already before frame 0, so that frame 0 shows motion)
  api.enter(r[1], -0.4, 'draw', { duration: 1.4 });
  api.enter(r[2], 0.2, 'draw', { duration: 1.4, ease: 'arrive' });
  api.move(group, { rotate: [['start', 0], ['end', 24, 'linear']] });

  // kicker and title without an enter: frame 0 is the poster frame and already shows the topic
  const kicker = api.el('div', 'small accent', 'TEMPLATE');
  kicker.style.cssText = `left:${0.083 * W}px; top:${0.30 * H}px; font-weight:600; letter-spacing:0.14em;`;
  const title = api.el('h1', 'hero', content.title);
  title.style.cssText = `left:${0.083 * W}px; top:${0.36 * H}px; max-width:${0.5 * W}px;`;
  const sub = api.el('div', 'text label', content.subtitle);
  sub.style.cssText = `left:${0.083 * W}px; top:${0.66 * H}px; color: var(--muted);`;
  root.append(kicker, title, sub);

  api.enter(sub, 'sub', 'mask', { duration: 0.6 });                  // at the marker {sub}: slides up from behind its own bottom edge
  // all three lines leave as a whole, done before the push begins; the rings carry the transition
  for (const e of [kicker, title, sub]) api.exit(e, 'end-0.75', 'fade', { duration: 0.35 });
  // no camera: text is being read, motion comes from the rings
});

// ------------------------------------------------------------------ Scene 2: shapes
Engine.kind('shapes', (root, content, api) => {
  const W = api.width, H = api.height, K = api.short;
  // dot grid as background on layer 0.35: shows the camera move as parallax
  const back = api.layer(0.35);
  const grid = api.svg('svg', { class: 'full', width: W, height: H, 'data-check': 'background' });
  const g = Math.round(0.05 * K);
  grid.innerHTML = `<defs><pattern id="template-dots" width="${g}" height="${g}" patternUnits="userSpaceOnUse">
    <circle cx="${g / 2}" cy="${g / 2}" r="${Math.max(2, K * 0.0028)}" fill="var(--line)"/></pattern></defs>
    <rect x="${-0.2 * W}" y="${-0.2 * H}" width="${1.4 * W}" height="${1.4 * H}" fill="url(#template-dots)" data-check="background"/>`;
  back.appendChild(grid);

  // heading on a standing layer (factor 0): it does not travel with the camera
  const fixed = api.layer(0, { front: true });
  const head = api.el('h2', 'title', content.heading);
  head.style.cssText = `left:${0.083 * W}px; top:${0.15 * H}px;`;
  fixed.appendChild(head);
  api.enter(head, 'visible+0.05', 'words', { kind: 'mask' });      // word by word out of the mask

  const gr = 0.24 * K, y = TEMPLATE.shapesY * H;
  const shapes = TEMPLATE.shapesX.map((fx, i) => {
    const s = api.svg('svg', { width: gr, height: gr, viewBox: '0 0 100 100' });
    s.style.cssText = `position:absolute; left:${fx * W - gr / 2}px; top:${y - gr / 2}px; overflow:visible;`;
    if (i === 0) s.appendChild(api.svg('circle', { cx: 50, cy: 50, r: 48, fill: 'var(--accent)' }));
    if (i === 1) s.appendChild(api.svg('rect', { x: 4, y: 4, width: 92, height: 92, rx: 18, fill: 'var(--second)' }));
    if (i === 2) s.appendChild(api.svg('path', { d: 'M50 4 L96 92 L4 92 Z', fill: 'none', stroke: 'var(--ink)', 'stroke-width': 6, 'stroke-linejoin': 'round' }));
    root.appendChild(s);
    return s;
  });
  // three ways to arrive, each at its marker in the text: {overshoot}, {spring}, {triangle}
  const markers = ['overshoot', 'spring', 'triangle'];
  api.enter(shapes[0], markers[0], 'scale');
  api.enter(shapes[1], markers[1], 'spring', { damping: 0.5 });
  api.enter(shapes[2], markers[2], 'draw', { duration: 0.9 });

  // the name comes shortly after its shape (cause, then label)
  const names = content.names.map((n, i) => {
    const e = api.el('div', 'text label', n);
    e.style.cssText = `left:${TEMPLATE.shapesX[i] * W - 0.11 * W}px; width:${0.22 * W}px; top:${y + gr / 2 + 0.035 * H}px; text-align:center;`;
    root.appendChild(e);
    api.enter(e, `${markers[i]}+0.15`, 'rise');
    return e;
  });

  // the spring leaves the scene early (exit within the scene)
  api.exit(shapes[1], 'end-1.0', 'scale');
  api.exit(names[1], 'end-1.0', 'rise');

  // the camera arrives and stands before the names appear; the grid runs slower with factor 0.35 (depth)
  api.camera({ x: [['visible', -TEMPLATE.travel * W], [`visible+${TEMPLATE.arrive}`, 0]] });
});

// ------------------------------------------------------------------ Scene 3: line
Engine.kind('line', (root, content, api) => {
  const W = api.width, H = api.height, K = api.short;
  const pts = TEMPLATE.line.map(p => px(p, api));
  const svg = api.svg('svg', { class: 'full', width: W, height: H });
  const line = api.svg('path', { d: smoothPath(pts), fill: 'none', stroke: 'var(--second)', 'stroke-width': 0.011 * K, 'stroke-linecap': 'round' });
  svg.appendChild(line);
  root.appendChild(svg);
  // order: first the counter, then the line, then the sentence on the settled frame (one thing at a time)
  const tZ = api.time(`number+${TEMPLATE.lineFrom}`);   // the line has no word in the text: it starts when the counter stands at {number}
  api.enter(line, { absolute: tZ }, 'draw', { duration: TEMPLATE.draw, ease: 'travel' });

  // points on the line pop up when the line reaches them (cause, then reaction)
  const L = line.getTotalLength();
  const reached = f => { let a = 0, b = 1; for (let i = 0; i < 30; i++) { const m = (a + b) / 2; if (api.ease.travel(m) < f) a = m; else b = m; } return tZ + TEMPLATE.draw * a; };
  for (const f of [0.32, 0.66]) {
    const p = line.getPointAtLength(f * L);
    const c = api.svg('circle', { cx: p.x, cy: p.y, r: 0.016 * K, fill: 'var(--ground)', stroke: 'var(--second)', 'stroke-width': 0.008 * K });
    svg.appendChild(c);
    api.enter(c, { absolute: reached(f) }, 'spring', { damping: 0.45, duration: 0.7 });
  }

  const number = api.el('div', 'hero accent', '0');
  number.style.cssText = `left:${0.083 * W}px; top:${0.17 * H}px; font-variant-numeric: tabular-nums;`;
  const unit = api.el('div', 'small label', content.unit);
  unit.style.cssText = `left:${0.083 * W}px; top:${0.17 * H + 0.13 * K}px;`;
  const sentence = api.el('div', 'title', content.sentence);
  sentence.style.cssText = `left:${0.083 * W}px; top:${0.80 * H}px; max-width:${0.8 * W}px;`;
  root.append(number, unit, sentence);
  api.enter(number, 'number', 'rise');
  api.counter(number, { from: 0, to: content.number, at: 'number', duration: 1.0 });   // reading time applies only to the final value
  api.enter(unit, 'number+0.2', 'rise');
  api.enter(sentence, 'sentence', 'lines', { kind: 'mask' });        // at {sentence}; pause_before in the script gives the line time
});

// ------------------------------------------------------------------ Leitmotif: a dot travels through all scenes
Engine.layer('over', (root, api) => {
  const W = api.width, H = api.height, K = api.short;
  // own layer (will-change): without grain above it, Chromium redrew only the area around the breathing dot, and the
  // edge of the line below came out differently depending on the previous frame (up to 21 steps; 2026-12-13). Since then
  // render.mjs rasterizes every frame anew (--disable-partial-raster); the own layer does no harm and stays as a second safeguard.
  const stage = api.svg('svg', { class: 'full', width: W, height: H, style: 'will-change: transform' });
  const dot = api.svg('circle', { cx: 0, cy: 0, r: 0, fill: 'var(--accent)' });
  stage.appendChild(dot); root.appendChild(stage);
  const ring = px(TEMPLATE.ring, api), y2 = TEMPLATE.shapesY * H;
  // the same camera as in scene 2, so that the dot stays on the circle
  const camX = api.track([['#shapes.visible', -TEMPLATE.travel * W], [`#shapes.visible+${TEMPLATE.arrive}`, 0]]);
  const onCircle = t => [TEMPLATE.shapesX[0] * W - camX(t), y2];
  const tA = api.time('#opening.end'), tB = api.time('#shapes.visible'), tC = api.time('#line'), tZ = api.time(`number+${TEMPLATE.lineFrom}`);
  // invisible measuring path: the same line as in scene 3; points precomputed once while building, per frame only looked up
  const meas = api.svg('svg', { width: 1, height: 1, style: 'position:absolute; visibility:hidden' });
  const path = api.svg('path', { d: smoothPath(TEMPLATE.line.map(p => px(p, api))) });
  meas.appendChild(path); root.appendChild(meas);
  const L = path.getTotalLength(), N = 400;
  const table = Array.from({ length: N + 1 }, (_, i) => { const p = path.getPointAtLength(L * i / N); return [p.x, p.y]; });
  const onPath = f => { const u = api.clamp(f) * N, i = Math.min(N - 1, Math.floor(u)), k = u - i;
    return [api.mix(table[i][0], table[i + 1][0], k), api.mix(table[i][1], table[i + 1][1], k)]; };
  const start = { x: table[0][0], y: table[0][1] }, tDone = tZ + TEMPLATE.draw;
  const accent = color('--accent'), ground = color('--ground');
  const popUp = api.progress(-0.25, 0.9, api.ease.withSpring(0.55));   // already half popped up in the first frame
  // at the goal the dot keeps breathing calmly: the frame never stands fully still while the closing sentence is read
  const size = t => popUp(t) * (t > tDone ? 1 + 0.1 * Math.sin(Math.PI * (t - tDone) / 1.6) ** 2 : 1);
  const onCircleColor = api.track([['#shapes.visible', accent], ['#shapes.visible+0.3', ground], ['#shapes.end', ground], ['#line.visible', accent]], 'soft');
  api.everyFrame(t => {
    let x, y;
    if (t < tA) [x, y] = ring;
    else if (t < tB) { const k = api.ease.push((t - tA) / (tB - tA)), z = onCircle(tB); x = api.mix(ring[0], z[0], k); y = api.mix(ring[1], z[1], k); }
    else if (t < tC) [x, y] = onCircle(t);
    else if (t < tZ) { const k = api.ease.travel((t - tC) / (tZ - tC)), z = onCircle(tC); x = api.mix(z[0], start.x, k); y = api.mix(z[1], start.y, k); }
    else [x, y] = onPath(Engine.progress(t, tZ, TEMPLATE.draw, 'travel'));
    const r = (Math.max(0, size(t)) * 0.017 * K).toFixed(2);   // a negative radius would be invalid
    const sig = `${x.toFixed(2)},${y.toFixed(2)},${r},${onCircleColor(t)}`;
    dot.setAttribute('cx', x.toFixed(2)); dot.setAttribute('cy', y.toFixed(2)); dot.setAttribute('r', r);
    dot.setAttribute('fill', onCircleColor(t));
    return sig;
  });
});

// grain above everything (frame layer, does not count as content): off as long as the look does not ask for it (look.md, axis texture)
// Engine.grain({ strength: 0.05 });
