/* motor.js: Bewegungsmotor des Baukastens animation-video.
 *
 * Vertrag: window.renderFrame(t) setzt den gesamten Zustand der Bühne für die Zeit t (Sekunden) und gibt eine Signatur
 * zurück (gleiche Signatur = gleiches Bild, render.mjs nimmt es dann nicht neu auf). Nichts hängt vom vorigen Bild ab:
 * kein Zustand zwischen Bildern, keine CSS-Animationen/Transitions (motor.css sperrt sie), kein Math.random, kein Date.now,
 * kein requestAnimationFrame-Zustand. Zufall nur über Motor.zufall(seed).
 *
 * Daten: window.FILM = { drehbuch, timeline, bilder:{name:url} } (schreibt film.py nach out\_bau\daten.js).
 * Der Film bringt in szenen.js eigene Szenenarten mit: Motor.art('name', (root, inhalt, api) => { ... }).
 * Filmweite Ebenen: Motor.ebene('unter'|'ueber', (root, api) => { ... }), Korn: Motor.korn({...}).
 * Die Tabelle der API steht in kit\LIESMICH.md.
 */
(function () {
  'use strict';
  let W = 1920, H = 1080, FPS = 30, K = 1080, TOTAL = 0, DB = null, TL = null;
  const klemme = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const mische = (a, b, k) => a + (b - a) * k;

  // ------------------------------------------------------------------ Kurven (Easing nach Rolle)
  function bezier(x1, y1, x2, y2) {
    const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
    const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
    const sx = u => ((ax * u + bx) * u + cx) * u, sy = u => ((ay * u + by) * u + cy) * u, dx = u => (3 * ax * u + 2 * bx) * u + cx;
    function loese(x) {
      let u = x;
      for (let i = 0; i < 8; i++) { const e = sx(u) - x; if (Math.abs(e) < 1e-7) return u; const d = dx(u); if (Math.abs(d) < 1e-7) break; u -= e / d; }
      let a = 0, b = 1; u = x;
      for (let i = 0; i < 60; i++) { const v = sx(u); if (Math.abs(v - x) < 1e-7) break; if (x > v) a = u; else b = u; u = (a + b) / 2; }
      return u;
    }
    return u => { u = klemme(u); return (u === 0 || u === 1) ? u : sy(loese(u)); };
  }
  /** gedämpfte Feder in geschlossener Form, auf u in [0,1] normiert (bei u=1 eingeschwungen). daempfung 0.7–0.85 ruhig, 0.4–0.6 verspielt */
  function feder(daempfung = 0.75) {
    const z = Math.max(0.05, daempfung);
    const w = Math.log(1000) / Math.min(z, 1);
    if (z >= 1) return u => { u = klemme(u); return u >= 1 ? 1 : 1 - Math.exp(-w * u) * (1 + w * u); };
    const wd = w * Math.sqrt(1 - z * z);
    return u => { u = klemme(u); if (u >= 1) return 1; return 1 - Math.exp(-z * w * u) * (Math.cos(wd * u) + (z * w / wd) * Math.sin(wd * u)); };
  }
  function ueberschwung(s = 1.7) { const c3 = s + 1; return u => { u = klemme(u); return 1 + c3 * Math.pow(u - 1, 3) + s * Math.pow(u - 1, 2); }; }
  const EXPO = 1 - Math.pow(2, -10);
  const kurve = {
    linear: u => klemme(u),                                                       // nur Drehung und Fortschritt
    ankunft: u => { u = klemme(u); return (1 - Math.pow(2, -10 * u)) / EXPO; },   // langer Auslauf (expo.out)
    abgang: u => { u = klemme(u); return u * u * u; },                            // beschleunigend (power3.in)
    fahrt: u => { u = klemme(u); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; },  // beidseitig weich
    sanft: u => -(Math.cos(Math.PI * klemme(u)) - 1) / 2,                          // sehr weich, für Deckkraft und Farbe
    ueberschwung: ueberschwung(1.7),
    feder: feder(0.75),
    schub: bezier(0.7, 0, 0.2, 1),                                                // kräftig, für Schübe und Wische
    bezier, mitUeberschwung: ueberschwung, mitFeder: feder,
  };
  function kurveVon(k, std) {
    if (typeof k === 'function') return k;
    if (k === undefined || k === null) return kurveVon(std);
    if (Array.isArray(k)) return bezier(...k);
    const f = kurve[k];
    if (typeof f !== 'function' || ['bezier', 'mitUeberschwung', 'mitFeder'].includes(k)) throw new Error(`Kurve "${k}" gibt es nicht`);
    return f;
  }

  /** Standard-Dauern in Sekunden. Abgang kürzer als Ankunft, Gesamtstaffel gedeckelt. */
  const DAUER = {
    blitz: 0.15, kurz: 0.25, mittel: 0.4, ankunft: 0.6, abgang: 0.4, feder: 0.9, zeichnen: 1.0, zaehler: 1.4, fahrt: 1.2,
    wort: 0.08, zeile: 0.14, liste: 0.09, staffel_max: 0.5,
    uebergang: { schnitt: 0, blende: 0.6, schub: 0.55, wisch: 0.6, iris: 0.7, zoom: 0.6 },
    kochen: 12,               // Neuzeichnungen pro Sekunde für handgemachte Looks
  };
  const fortschritt = (t, t0, d, k = 'fahrt') => d > 0 ? kurveVon(k)((t - t0) / d) : (t >= t0 ? 1 : 0);

  // ------------------------------------------------------------------ Werte, Spuren, Staffel
  function farbeZuRgb(c) {
    if (typeof c !== 'string') return null;
    const m = c.trim().match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i);
    if (!m) return null;
    let h = m[1]; if (h.length === 3) h = h.split('').map(x => x + x).join('');
    const n = parseInt(h, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255];
  }
  function zwischen(a, b, k) {
    if (typeof a === 'number') return mische(a, b, k);
    const ca = farbeZuRgb(a), cb = farbeZuRgb(b);
    if (ca && cb) return `rgb(${ca.map((v, i) => Math.round(mische(v, cb[i], k))).join(',')})`;
    if (Array.isArray(a)) return a.map((v, i) => zwischen(v, b[i], k));
    if (a && typeof a === 'object') { const o = {}; for (const key in a) o[key] = zwischen(a[key], b[key], k); return o; }
    return k < 1 ? a : b;
  }
  /** Keyframe-Spur: keys = [[t, wert, kurve?], ...] mit absoluten Zeiten; kurve gilt für den Weg zu diesem Key. */
  function spur(keys, std = 'fahrt') {
    const ks = keys.map(k => ({ t: k[0], v: k[1], k: kurveVon(k[2], std) })).sort((a, b) => a.t - b.t);
    if (!ks.length) throw new Error('Spur ohne Keyframes');
    return t => {
      if (t <= ks[0].t) return ks[0].v;
      const last = ks[ks.length - 1];
      if (t >= last.t) return last.v;
      let i = 0; while (ks[i + 1].t <= t) i++;
      const a = ks[i], b = ks[i + 1];
      return zwischen(a.v, b.v, b.k((t - a.t) / (b.t - a.t)));
    };
  }
  /** Versätze für n Elemente: das nächste startet, bevor das vorige fertig ist; Gesamtstaffel höchstens max. */
  function staffel(n, abstand = DAUER.liste, max = DAUER.staffel_max) {
    if (n <= 1) return [0];
    const a = Math.min(abstand, max / (n - 1));
    return Array.from({ length: n }, (_, i) => i * a);
  }

  // ------------------------------------------------------------------ Zufall mit Seed, Hash, Kochen
  function hash(s) { s = String(s); let h = 0x811c9dc5; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); } return h >>> 0; }
  function zufall(seed) {
    let a = (typeof seed === 'number' ? seed : hash(seed)) >>> 0;
    return () => { a = (a + 0x6D2B79F5) >>> 0; let x = a; x = Math.imul(x ^ (x >>> 15), x | 1); x ^= x + Math.imul(x ^ (x >>> 7), x | 61); return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
  }
  /** Stufe der Neuzeichnung: ganzzahlig, wechselt rate-mal pro Sekunde ("Kochen" handgezeichneter Linien) */
  const kochen = (t, rate = DAUER.kochen) => Math.floor(t * rate + 1e-6);
  /** Versatz [dx, dy] in [-staerke, staerke], gekocht (springt rate-mal pro Sekunde), je seed anders */
  function wackel(t, seed, staerke = 1, rate = DAUER.kochen) { const r = zufall(hash(seed) ^ kochen(t, rate)); return [(r() * 2 - 1) * staerke, (r() * 2 - 1) * staerke]; }

  // ------------------------------------------------------------------ Elemente und ihre Bewegungen
  const RICHTUNG = { unten: [0, 1], oben: [0, -1], links: [-1, 0], rechts: [1, 0] };
  const SVGNS = 'http://www.w3.org/2000/svg';
  const GEOMETRIE = ['path', 'line', 'polyline', 'polygon', 'circle', 'ellipse', 'rect'];
  const REG = new Map();          // Element -> Datensatz
  function datensatz(el, sz) {
    let r = REG.get(el);
    if (!r) { r = { el, sz, anims: [], laenge: null }; REG.set(el, r); sz.elemente.push(r); }
    return r;
  }
  function zustand(r, t) {
    const st = { x: 0, y: 0, yp: 0, s: 1, r: 0, o: 1, clip: null, sicht: 1, zeichne: null, wegzeichnen: 0 };
    for (const a of r.anims) wirke(st, a, t);
    return st;
  }
  function insetSetzen(st, seite, wert) {
    if (!st.clip) st.clip = [0, 0, 0, 0];
    const i = { oben: 0, rechts: 1, unten: 2, links: 3 }[seite];
    st.clip[i] = Math.max(st.clip[i], wert);
  }
  const GEGEN = { links: 'rechts', rechts: 'links', oben: 'unten', unten: 'oben' };
  function wirke(st, a, t) {
    if (a.typ === 'bewege') {
      for (const k in a.spuren) {
        const v = a.spuren[k](t);
        if (k === 'x') st.x += v; else if (k === 'y') st.y += v; else if (k === 'skala') st.s *= v;
        else if (k === 'drehung') st.r += v; else if (k === 'deckkraft') st.o *= v;
      }
      return;
    }
    const u = a.d > 0 ? klemme((t - a.t0) / a.d) : (t >= a.t0 ? 1 : 0);
    const p = a.kurve(u), o = a.opt;
    if (a.typ === 'ein') {
      switch (a.art) {
        case 'hub': { const w = o.weg !== undefined ? o.weg : 0.04 * K; const [dx, dy] = RICHTUNG[o.von || 'unten'];
          st.x += dx * w * (1 - p); st.y += dy * w * (1 - p); st.o *= kurve.ankunft(klemme(u * 1.6)); break; }
        case 'blende': st.o *= p; break;
        case 'wisch': { const von = o.von || 'links'; insetSetzen(st, GEGEN[von], (1 - p) * 100); st.sicht *= p; break; }
        case 'skalier': st.s *= mische(o.von !== undefined ? o.von : 0.6, 1, p); st.o *= klemme(u / 0.35); break;
        case 'feder': st.s *= mische(o.von !== undefined ? o.von : 0.3, 1, p); st.o *= klemme(u / 0.2); break;
        case 'zeichne': st.zeichne = p; st.sicht *= p > 0.01 ? 1 : 0; break;
        // Maske: das Element schiebt sich von unten hinter seiner eigenen Unterkante hervor (Kante = Platz im Layout)
        case 'maske': if (p < 1) { st.yp += (1 - p) * 100; insetSetzen(st, 'unten', (1 - p) * 100); } break;
        default: throw new Error(`Einstieg "${a.art}" gibt es nicht`);
      }
    } else {
      switch (a.art) {
        case 'hub': { const w = 0.6 * (o.weg !== undefined ? o.weg : 0.04 * K); const [dx, dy] = RICHTUNG[o.nach || 'oben'];
          st.x += dx * w * p; st.y += dy * w * p; st.o *= 1 - p; break; }
        case 'blende': st.o *= 1 - p; break;
        case 'wisch': { const nach = o.nach || 'rechts'; insetSetzen(st, GEGEN[nach], p * 100); st.sicht *= 1 - p; break; }
        case 'skalier': st.s *= mische(1, o.bis !== undefined ? o.bis : 0.8, p); st.o *= 1 - p; break;
        case 'zeichne': st.wegzeichnen = p; st.sicht *= p < 0.99 ? 1 : 0; break;
        case 'maske': if (p > 0) { st.yp -= p * 100; insetSetzen(st, 'oben', p * 100); } break;   // nach oben hinter die Oberkante
        default: throw new Error(`Ausstieg "${a.art}" gibt es nicht`);
      }
    }
  }
  function setze(r, st) {
    const s = r.el.style;
    const tr = (st.x || st.y || st.yp || st.r || st.s !== 1)
      ? `translate(${st.x.toFixed(2)}px, ${st.y.toFixed(2)}px)${st.yp ? ` translateY(${st.yp.toFixed(3)}%)` : ''} rotate(${st.r.toFixed(3)}deg) scale(${st.s.toFixed(4)})` : 'none';
    const op = st.o.toFixed(4);
    // inset(0) schneidet an der Rahmenkante, Unterlängen ragen darüber: ohne Beschnitt kein clip-path
    const clip = st.clip && st.clip.some(v => v > 1e-3) ? `inset(${st.clip.map(v => v.toFixed(3) + '%').join(' ')})` : 'none';
    s.transform = tr; s.opacity = op; s.clipPath = clip;
    let dash = '';
    if (r.laenge !== null && (st.zeichne !== null || st.wegzeichnen)) {
      const L = r.laenge, drawn = st.zeichne === null ? 1 : st.zeichne;
      s.strokeDasharray = `${L.toFixed(2)} ${(L + 2).toFixed(2)}`;
      s.strokeDashoffset = (L * (1 - drawn) - L * st.wegzeichnen).toFixed(2);
      dash = s.strokeDashoffset;
    }
    r.el._sicht = st.sicht;           // für pruefung.js: Anteil, den Masken/Zeichnen freigeben
    return tr + op + clip + dash;
  }

  // ------------------------------------------------------------------ Szenen und Übergänge
  const ARTEN = {}, EBENEN = [];
  let SZ = [], FILMSZ = null, KANTEN = [], SCHRIFTFEHLER = [];
  const UE = {
    schnitt: { kurve: 'linear', rein() {}, raus() {} },
    blende: { kurve: 'sanft', rein(p, o, z) { z.op *= p; z.blend = 'plus-lighter'; z.sicht *= p; }, raus(p, o, z) { z.op *= 1 - p; z.sicht *= 1 - p; } },
    schub: { kurve: 'schub',
      rein(p, o, z) { const [dx, dy] = RICHTUNG[o.richtung || 'links']; z.tx -= dx * (1 - p) * W; z.ty -= dy * (1 - p) * H; },
      raus(p, o, z) { const [dx, dy] = RICHTUNG[o.richtung || 'links']; z.tx += dx * p * W; z.ty += dy * p * H; } },
    wisch: { kurve: 'schub',
      rein(p, o, z) { const r = o.richtung || 'rechts'; z.clip = insetText(r, 'rein', p); z.sicht *= p; },
      raus(p, o, z) { const r = o.richtung || 'rechts'; z.clip = insetText(r, 'raus', p); z.sicht *= 1 - p; } },
    iris: { kurve: 'fahrt',
      rein(p, o, z) { const [cx, cy, R] = irisMass(o); z.clip = `circle(${(p * R).toFixed(2)}px at ${cx}px ${cy}px)`; z.sicht *= p; },
      raus(p, o, z) { const [cx, cy, R] = irisMass(o); const r = (p * R).toFixed(2);
        z.clip = `path(evenodd, "M0 0H${W}V${H}H0Z M${cx - r} ${cy} a${r} ${r} 0 1 0 ${2 * r} 0 a${r} ${r} 0 1 0 ${-2 * r} 0Z")`; z.sicht *= 1 - p; } },
    // Blende und Zoom: Deckkräfte ergänzen sich zu 1 (alt 1 − q, neu q, neu mit plus-lighter in der isolierten Gruppe #szenen);
    // so ist jedes Pixel eine Mischung der beiden Quellbilder und nie heller als beide.
    zoom: { kurve: 'linear',
      rein(p, o, z) { const [cx, cy] = irisMass(o); z.s *= mische(0.75, 1, kurve.ankunft(p)); z.op *= kurve.sanft((p - 0.2) / 0.6); z.blend = 'plus-lighter'; z.sicht *= kurve.sanft((p - 0.2) / 0.6); z.origin = `${cx}px ${cy}px`; },
      raus(p, o, z) { const [cx, cy] = irisMass(o); z.s *= mische(1, o.faktor || 2.5, kurve.abgang(p)); z.op *= 1 - kurve.sanft((p - 0.2) / 0.6); z.sicht *= 1 - kurve.sanft((p - 0.2) / 0.6); z.origin = `${cx}px ${cy}px`; } },
  };
  function insetText(r, wer, p) {
    // r = Richtung, in die die Kante läuft. Neue Szene erscheint hinter der Kante, alte verschwindet vor ihr.
    const v = wer === 'rein' ? (1 - p) * 100 : p * 100;
    const seite = wer === 'rein' ? r : GEGEN[r];
    const i = { oben: 0, rechts: 1, unten: 2, links: 3 }[seite];
    const a = [0, 0, 0, 0]; a[i] = v;
    return `inset(${a.map(x => x.toFixed(3) + '%').join(' ')})`;
  }
  function irisMass(o) {
    const cx = Math.round((o.x !== undefined ? o.x : 0.5) * W), cy = Math.round((o.y !== undefined ? o.y : 0.5) * H);
    const R = Math.max(Math.hypot(cx, cy), Math.hypot(W - cx, cy), Math.hypot(cx, H - cy), Math.hypot(W - cx, H - cy)) + 2;
    return [cx, cy, R];
  }
  function uebergangVon(def) {
    let u = def.uebergang !== undefined ? def.uebergang : (DB.uebergang !== undefined ? DB.uebergang : 'blende');
    if (typeof u === 'string') { const [art, richtung] = u.split('-'); u = { art, richtung }; }
    u = Object.assign({}, u);
    if (!UE[u.art]) throw new Error(`Übergang "${u.art}" gibt es nicht (${Object.keys(UE).join(', ')})`);
    if (u.dauer === undefined) u.dauer = DAUER.uebergang[u.art];
    if (u.richtung !== undefined && !RICHTUNG[u.richtung]) throw new Error(`Richtung "${u.richtung}" gibt es nicht (links, rechts, oben, unten)`);
    return u;
  }

  // ------------------------------------------------------------------ Zeitanker
  function zeitAnker(sz, bei, std) {
    if (bei === undefined || bei === null || bei === '') return std !== undefined ? std : sz.sichtbar + 0.1;
    if (typeof bei === 'number') return sz.a + bei;                       // Versatz zum Szenenbeginn
    if (typeof bei === 'object' && typeof bei.absolut === 'number') return bei.absolut;   // Ausnahme
    const m = String(bei).match(/^\s*(.+?)\s*(?:([+-])\s*(\d*\.?\d+))?\s*$/);
    if (!m) throw new Error(`Zeitangabe "${bei}" unverständlich`);
    const name = m[1], off = m[2] ? (m[2] === '-' ? -1 : 1) * parseFloat(m[3]) : 0;
    let basis;
    if (name === 'start') basis = sz.a;
    else if (name === 'sichtbar') basis = sz.sichtbar;
    else if (name === 'ende') basis = sz.ende;
    else if (name.startsWith('#')) {
      const [id, teil = 'start'] = name.slice(1).split('.');
      const s = SZ.find(x => x.id === id);
      if (!s) throw new Error(`Szene "${id}" gibt es nicht (Zeitangabe "${bei}" in ${sz.id})`);
      if (!['start', 'sichtbar', 'ende'].includes(teil)) throw new Error(`"${bei}": nach #szene nur .start, .sichtbar oder .ende`);
      basis = teil === 'start' ? s.a : s[teil];
    } else if (name.startsWith('@')) {
      const [id, teil] = name.slice(1).split('.');
      const s = TL.segmente.find(x => x.id === id);
      if (!s) throw new Error(`Segment "${id}" gibt es nicht (Zeitangabe "${bei}" in ${sz.id})`);
      basis = teil === 'ende' ? s.end : s.start;
    } else {
      const v = TL.marken[name];
      if (v === undefined) throw new Error(`Marke {${name}} steht in keinem Sprechtext (Zeitangabe "${bei}" in ${sz.id})`);
      basis = v;
    }
    return basis + off;
  }

  // ------------------------------------------------------------------ API für Szenen und Ebenen
  function machApi(sz, root) {
    const zeit = (bei, std) => sz.film && typeof bei === 'number' ? bei : zeitAnker(sz, bei, std);
    function merke(e) { if (e.setAttribute) e.setAttribute(sz.film ? 'data-ebene' : 'data-szene', sz.id); return e; }
    function vorbereiten(el, transform) {
      if (el instanceof SVGElement) { el.style.transformBox = 'fill-box'; el.style.transformOrigin = '50% 50%'; }
      else if (transform && !el.style.display) {
        const d = el.isConnected ? getComputedStyle(el).display : (['SPAN', 'A', 'B', 'I', 'EM', 'STRONG'].includes(el.tagName) ? 'inline' : 'block');
        if (d === 'inline') el.style.display = 'inline-block';      // Transform wirkt nicht auf Inline-Elemente
      }
    }
    function woerter(el) {
      if (el._woerter) return el._woerter;
      const spans = [], w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), knoten = [];
      let n; while ((n = w.nextNode())) knoten.push(n);
      for (const k of knoten) {
        const teile = k.nodeValue.split(/(\s+)/), frag = document.createDocumentFragment();
        for (const x of teile) {
          if (!x) continue;
          if (/^\s+$/.test(x)) frag.appendChild(document.createTextNode(x));
          else { const s = document.createElement('span'); s.className = 'mw-wort'; s.textContent = x; merke(s); frag.appendChild(s); spans.push(s); }
        }
        k.parentNode.replaceChild(frag, k);
      }
      el._woerter = spans; return spans;
    }
    function geometrie(el) {
      if (el instanceof SVGGeometryElement) return [el];
      return [...el.querySelectorAll(GEOMETRIE.join(','))];
    }
    const api = {
      id: sz.id, szene: sz.def, inhalt: sz.inhalt, root,
      get start() { return sz.a; }, get sichtbar() { return sz.sichtbar; }, get ende() { return sz.ende; },
      breite: W, hoehe: H, kurz: K, fps: FPS, kurve, DAUER,
      zeit,
      el(tag, klasse, text) { const e = document.createElement(tag); if (klasse) e.className = klasse; if (text !== undefined) e.textContent = text; return merke(e); },
      html(tag, klasse, html) { const e = document.createElement(tag); if (klasse) e.className = klasse; e.innerHTML = html; return merke(e); },
      svg(tag, attrs = {}, kinder = []) {
        const e = document.createElementNS(SVGNS, tag);
        for (const k in attrs) e.setAttribute(k, attrs[k]);
        for (const c of kinder) e.appendChild(c);
        return merke(e);
      },
      bild(name, klasse) {
        const url = (window.FILM.bilder || {})[name];
        if (!url) throw new Error(`Bild "${name}" liegt nicht in assets\\bilder (Szene ${sz.id})`);
        const e = document.createElement('img'); e.src = url; if (klasse) e.className = klasse; return merke(e);
      },
      /** Einstieg: art hub | blende | wisch | skalier | feder | maske | zeichne | woerter | zeilen (woerter/zeilen: opt.art wählt die Art je Wort/Zeile) */
      ein(el, bei, art = 'hub', opt = {}) {
        const t0 = zeit(bei);
        if (art === 'woerter' || art === 'zeilen') {
          const spans = woerter(el);
          const fs = parseFloat(getComputedStyle(el).fontSize) || 0.04 * K;
          const o2 = Object.assign({ weg: 0.35 * fs }, opt, { art: undefined });
          const unter = opt.art || 'hub';
          if (art === 'woerter') {
            const off = staffel(spans.length, opt.abstand !== undefined ? opt.abstand : DAUER.wort, opt.max !== undefined ? opt.max : DAUER.staffel_max);
            spans.forEach((s, i) => api.ein(s, { absolut: t0 + off[i] }, unter, o2));
          } else {
            sz.nachLayout.push(() => {
              const zeilen = [];
              for (const s of spans) { const y = Math.round(s.getBoundingClientRect().top); let z = zeilen.find(q => Math.abs(q.y - y) < 4); if (!z) zeilen.push(z = { y, s: [] }); z.s.push(s); }
              zeilen.sort((a, b) => a.y - b.y);
              const off = staffel(zeilen.length, opt.abstand !== undefined ? opt.abstand : DAUER.zeile, opt.max !== undefined ? opt.max : DAUER.staffel_max * 2);
              zeilen.forEach((z, i) => z.s.forEach(s => api.ein(s, { absolut: t0 + off[i] }, unter, o2)));
            });
          }
          return spans;
        }
        if (art === 'zeichne') {
          const gs = geometrie(el);
          if (!gs.length) throw new Error(`zeichne braucht SVG-Pfade (Szene ${sz.id})`);
          gs.forEach((g, i) => {
            const r = datensatz(g, sz); r.laenge = g.getTotalLength();
            r.anims.push({ typ: 'ein', art, t0: t0 + (opt.staffel || 0) * i, d: opt.dauer !== undefined ? opt.dauer : DAUER.zeichnen, kurve: kurveVon(opt.kurve, 'fahrt'), opt });
          });
          return el;
        }
        const std = { hub: 'ankunft', blende: 'ankunft', wisch: 'ankunft', skalier: 'ueberschwung', feder: 'feder', maske: 'ankunft' }[art];
        if (!std) throw new Error(`Einstieg "${art}" gibt es nicht (hub, blende, wisch, skalier, feder, maske, zeichne, woerter, zeilen)`);
        vorbereiten(el, art !== 'blende' && art !== 'wisch');
        const d = opt.dauer !== undefined ? opt.dauer : (art === 'feder' ? DAUER.feder : DAUER.ankunft);
        const k = art === 'feder' && opt.daempfung !== undefined && opt.kurve === undefined ? feder(opt.daempfung) : kurveVon(opt.kurve, std);
        datensatz(el, sz).anims.push({ typ: 'ein', art, t0, d, kurve: k, opt });
        return el;
      },
      /** Ausstieg innerhalb der Szene: art hub | blende | wisch | skalier | maske | zeichne */
      aus(el, bei, art = 'hub', opt = {}) {
        const t0 = zeit(bei);
        if (art === 'zeichne') {
          geometrie(el).forEach(g => { const r = datensatz(g, sz); if (r.laenge === null) r.laenge = g.getTotalLength();
            r.anims.push({ typ: 'aus', art, t0, d: opt.dauer !== undefined ? opt.dauer : 0.6, kurve: kurveVon(opt.kurve, 'fahrt'), opt }); });
          return el;
        }
        if (!['hub', 'blende', 'wisch', 'skalier', 'maske'].includes(art)) throw new Error(`Ausstieg "${art}" gibt es nicht (hub, blende, wisch, skalier, maske, zeichne)`);
        const ziele = el._woerter && opt.einzeln ? el._woerter : [el];
        ziele.forEach(z => { vorbereiten(z, art === 'hub' || art === 'skalier' || art === 'maske');
          datensatz(z, sz).anims.push({ typ: 'aus', art, t0, d: opt.dauer !== undefined ? opt.dauer : DAUER.abgang, kurve: kurveVon(opt.kurve, 'abgang'), opt }); });
        return el;
      },
      /** freie Bewegung über Keyframe-Spuren je Eigenschaft: x, y (px), skala, drehung (Grad), deckkraft */
      bewege(el, spuren, std = 'fahrt') {
        vorbereiten(el, true);
        const fns = {};
        for (const k in spuren) {
          if (!['x', 'y', 'skala', 'drehung', 'deckkraft'].includes(k)) throw new Error(`bewege kennt "${k}" nicht (x, y, skala, drehung, deckkraft)`);
          fns[k] = api.spur(spuren[k], std);
        }
        const zs = Object.values(spuren).flat().map(k => zeit(k[0]));            // für Bögen: wann sich etwas bewegt
        datensatz(el, sz).anims.push({ typ: 'bewege', spuren: fns, t0: Math.min(...zs), d: Math.max(...zs) - Math.min(...zs) });
        return el;
      },
      /** Spur mit Zeitankern: [[bei, wert, kurve?], ...] -> Funktion von t */
      spur(keys, std = 'fahrt') { return spur(keys.map(k => [zeit(k[0]), k[1], k[2]]), std); },
      fortschritt(bei, dauer, k = 'fahrt') { const t0 = zeit(bei); return t => fortschritt(t, t0, dauer, k); },
      /** mehrere Elemente gestaffelt einsteigen lassen */
      staffel(els, bei, art = 'hub', opt = {}) {
        const t0 = zeit(bei);
        const off = staffel(els.length, opt.abstand !== undefined ? opt.abstand : DAUER.liste, opt.max !== undefined ? opt.max : DAUER.staffel_max);
        els.forEach((e, i) => api.ein(e, { absolut: t0 + off[i] }, art, opt));
        return off.map(o => t0 + o);
      },
      /** Kamera als Transform der Welt: x, y (px), zoom (1 = normal), drehung (Grad), je als Spur */
      kamera(spuren, std = 'fahrt') {
        if (sz.film) throw new Error('Kamera gibt es nur in Szenen');
        sz.kamera = {};
        for (const k in spuren) {
          if (!['x', 'y', 'zoom', 'drehung'].includes(k)) throw new Error(`kamera kennt "${k}" nicht (x, y, zoom, drehung)`);
          sz.kamera[k] = api.spur(spuren[k], std);
        }
      },
      /** weitere Ebene mit Parallaxe-Faktor (0 = steht, 1 = Welt, >1 = Vordergrund) */
      ebene(faktor, { vorn = faktor > 1 } = {}) {
        const e = document.createElement('div'); e.className = 'ebene'; e.dataset.faktor = faktor;
        if (vorn) sz.el.appendChild(e); else sz.el.insertBefore(e, sz.el.firstChild);
        sz.ebenen.push({ el: e, f: faktor });
        return e;
      },
      zaehler(el, { von = 0, bis, bei, dauer = DAUER.zaehler, kurve: k = 'ankunft', format } = {}) {
        const t0 = zeit(bei), f = format || (v => String(Math.round(v)));
        el.dataset.pruefung = ((el.dataset.pruefung || '') + ' zaehler').trim();   // Lesezeit gilt nur für den Endwert
        if (!el.firstChild) el.appendChild(document.createTextNode(''));
        const knoten = el.firstChild;
        sz.eigen.push(t => { const s = f(mische(von, bis, fortschritt(t, t0, dauer, k))); if (knoten.nodeValue !== s) knoten.nodeValue = s; return s; });
        knoten.nodeValue = f(von);
        return el;
      },
      /** eigene Zeichenfunktion je Bild; fn(t) darf nur von t abhängen und gibt eine Signatur zurück */
      jeBild(fn) { sz.eigen.push(fn); },
      nachLayout(fn) { sz.nachLayout.push(fn); },
      get ueberlagerung() { return document.getElementById('ueber'); },
      zufall, hash, kochen, wackel, staffelZeiten: staffel, klemme, mische,
    };
    return api;
  }

  // ------------------------------------------------------------------ Aufbau
  function bauen() {
    DB = window.FILM.drehbuch; TL = window.FILM.timeline;
    W = DB.breite; H = DB.hoehe; FPS = DB.fps; K = Math.min(W, H); TOTAL = TL.total;
    document.documentElement.style.setProperty('--breite', W + 'px');
    document.documentElement.style.setProperty('--hoehe', H + 'px');
    document.documentElement.style.setProperty('--kurz', K + 'px');
    document.body.style.width = W + 'px'; document.body.style.height = H + 'px';
    const zeit = {}; TL.segmente.forEach(s => (zeit[s.id] = s));
    DB.segmente.forEach(s => { if (!zeit[s.id]) throw new Error(`Segment ${s.id} fehlt in der Zeitleiste (Zeitleiste veraltet?)`); });
    SZ = [];
    DB.segmente.forEach(s => {
      if (s.szene) SZ.push({ id: s.id, def: s.szene, segs: [s.id] });
      else if (SZ.length) SZ[SZ.length - 1].segs.push(s.id);
      else throw new Error('Das erste Segment braucht eine Szene');
    });
    SZ.forEach(sz => {
      sz.a = zeit[sz.segs[0]].start; sz.e = zeit[sz.segs[sz.segs.length - 1]].end;
      const { art, uebergang, inhalt, ...rest } = sz.def;
      sz.art = art; sz.inhalt = inhalt !== undefined ? inhalt : rest;
      sz.elemente = []; sz.eigen = []; sz.nachLayout = []; sz.ebenen = []; sz.kamera = null;
    });
    // Übergangsfenster: zentriert auf der Grenze zwischen Ende der alten und Beginn der neuen Szene
    SZ.forEach((sz, k) => {
      if (k === 0) { sz.ein = null; sz.von = -Infinity; sz.sichtbar = 0; return; }
      const prev = SZ[k - 1];
      const g = Math.min(sz.a, Math.max((prev.e + sz.a) / 2, prev.a));
      const ue = uebergangVon(sz.def);
      const platzVor = g - prev.sichtbar, platzNach = sz.e - g;
      const d = Math.max(0, Math.min(ue.dauer, platzVor, platzNach));
      sz.ein = Object.assign(ue, { von: g - d / 2, bis: g + d / 2, grenze: g, kurveFn: kurveVon(ue.kurve, UE[ue.art].kurve) });
      if (d === 0) sz.ein.bis = sz.ein.von = g;
      sz.von = sz.ein.von; sz.sichtbar = sz.ein.bis;
    });
    SZ.forEach((sz, k) => { const n = SZ[k + 1]; sz.naechste = n || null; sz.bis = n ? n.ein.bis : Infinity; sz.ende = n ? n.ein.von : TOTAL; });

    const buehne = document.getElementById('szenen');
    for (const sz of SZ) {
      const fn = ARTEN[sz.art];
      if (!fn) throw new Error(`Unbekannte Szenenart "${sz.art}" (Segment ${sz.id}); bekannt: ${Object.keys(ARTEN).join(', ') || 'keine'}`);
      const sec = document.createElement('section'); sec.className = `szene art-${sz.art}`; sec.dataset.id = sz.id;
      const root = document.createElement('div'); root.className = 'ebene welt'; root.dataset.faktor = 1;
      sec.appendChild(root); buehne.appendChild(sec);
      sz.el = sec; sz.ebenen.push({ el: root, f: 1 });
      if (sz.def.grund) sec.style.background = sz.def.grund;
      sec.style.display = 'block';
      fn(root, sz.inhalt, machApi(sz, root));
      sz.nachLayout.forEach(f => f());
      sec.style.display = 'none';
      if (sz.ein && sz.ein.kante !== false && ['wisch', 'iris'].includes(sz.ein.art) && sz.ein.bis > sz.ein.von) {
        const kd = document.createElement('div'); kd.className = 'mw-kante'; buehne.appendChild(kd);
        KANTEN.push({ el: kd, sz });
      }
    }
    // Elemente, die eine Szene außerhalb ihres Abschnitts ablegt (z. B. in api.ueberlagerung), werden immer berechnet
    for (const sz of SZ) sz.entflohen = sz.elemente.filter(r => !sz.el.contains(r.el));

    // filmweite Ebenen
    FILMSZ = { id: 'film', film: true, a: 0, sichtbar: 0, ende: TOTAL, elemente: [], eigen: [], nachLayout: [], ebenen: [] };
    const ki = DB.ki_hinweis;
    const kiText = typeof ki === 'string' ? ki : (ki && ki.text) || '';
    if (kiText) {
      const bis = typeof ki === 'object' && ki.bis !== undefined ? ki.bis : TOTAL + 1;
      EBENEN.push({ lage: 'ueber', rahmen: true, fn: (root, api) => {
        const e = api.el('div', 'mw-ki', kiText);
        e.style.cssText += `left:${Math.round(0.06 * K)}px; bottom:${Math.round(0.06 * K)}px; font-size:${Math.round(0.03 * K)}px;`;
        root.appendChild(e);
        api.bewege(e, { deckkraft: [[0, 1], [Math.max(0, bis - 0.4), 1], [bis, 0, 'abgang']] });
      } });
    }
    for (const eb of EBENEN) {
      const c = document.createElement('div'); c.className = 'mw-filmebene' + (eb.rahmen ? ' mw-rahmen' : '');
      c.style.cssText = 'position:absolute;inset:0;';
      if (eb.rahmen) c.dataset.pruefung = 'rahmen';
      document.getElementById(eb.lage === 'unter' ? 'unter' : 'ueber').appendChild(c);
      const vor = FILMSZ.elemente.length, vorE = FILMSZ.eigen.length;
      eb.fn(c, machApi(FILMSZ, c));
      FILMSZ.elemente.slice(vor).forEach(r => (r.rahmen = !!eb.rahmen));
      FILMSZ.eigen.slice(vorE).forEach(f => (f.rahmen = !!eb.rahmen));
    }
    FILMSZ.nachLayout.forEach(f => f());
  }

  function uebergangsZustand(sz, t) {
    const z = { tx: 0, ty: 0, s: 1, op: 1, clip: '', blend: '', sicht: 1, origin: '50% 50%' };
    const tue = (ue, wer) => {
      const u = ue.bis > ue.von ? klemme((t - ue.von) / (ue.bis - ue.von)) : 1;
      UE[ue.art][wer](ue.kurveFn(u), ue, z);
    };
    if (sz.ein && t < sz.ein.bis) tue(sz.ein, 'rein');
    if (sz.naechste && t >= sz.naechste.ein.von && sz.naechste.ein.bis > sz.naechste.ein.von) tue(sz.naechste.ein, 'raus');
    return z;
  }
  function setzeAbschnitt(sz, z) {
    const s = sz.el.style;
    const tr = (z.tx || z.ty || z.s !== 1) ? `translate(${z.tx.toFixed(2)}px, ${z.ty.toFixed(2)}px) scale(${z.s.toFixed(4)})` : 'none';
    s.transform = tr; s.transformOrigin = z.origin; s.opacity = z.op.toFixed(4); s.clipPath = z.clip || 'none';
    s.mixBlendMode = z.blend || 'normal';
    // verkleinerte Szene im Zoom: Hintergrundflächen über den Bildrand (.flaeche, inset -10 %) decken die Lücke, statt dass die Bühne durchscheint
    s.overflow = z.s < 1 ? 'visible' : '';
    sz.el._sicht = z.sicht;
    return tr + z.op.toFixed(3) + z.clip + z.blend;
  }
  function setzeKamera(sz, t) {
    if (!sz.kamera) return '';
    const c = sz.kamera;
    const x = c.x ? c.x(t) : 0, y = c.y ? c.y(t) : 0, z = c.zoom ? c.zoom(t) : 1, r = c.drehung ? c.drehung(t) : 0;
    for (const e of sz.ebenen) {
      const f = e.f, s = (1 + (z - 1) * f).toFixed(5);
      e.el.style.transform = `scale(${s}) rotate(${(r * f).toFixed(4)}deg) translate(${(-x * f).toFixed(2)}px, ${(-y * f).toFixed(2)}px)`;
      // SVG-Text bekommt seine skalierte Schrift nur beim Layout; eine CSS-Skalierung des Vorfahren löst keins aus, dann
      // bliebe die Schriftgröße eines früheren Bilds stehen (Bild hinge vom Vorgänger ab). Bei geänderter Skala die
      // SVG-Wurzeln neu einhängen: frisches Layout mit der aktuellen Skala.
      if (e.skala !== s) {
        e.skala = s;
        for (const svg of e.el.querySelectorAll('svg')) if (svg.querySelector('text') && !(svg.parentElement && svg.parentElement.closest('svg'))) svg.parentNode.insertBefore(svg, svg.nextSibling);
      }
    }
    return [x, y, z, r].map(v => v.toFixed(3)).join(',');
  }
  function setzeKanten(t) {
    for (const k of KANTEN) {
      const ue = k.sz.ein, s = k.el.style;
      if (t < ue.von || t >= ue.bis) { s.display = 'none'; continue; }
      const p = ue.kurveFn((t - ue.von) / (ue.bis - ue.von));
      s.display = 'block'; s.background = ''; s.border = ''; s.borderRadius = '';
      const dicke = Math.max(4, Math.round(0.012 * K));
      if (ue.art === 'wisch') {
        const r = ue.richtung || 'rechts', farbe = ue.farbe || 'var(--akzent, #e0572e)';
        s.background = farbe; s.transform = 'none';
        if (r === 'rechts' || r === 'links') { const x = r === 'rechts' ? p * W : (1 - p) * W; s.left = (x - dicke / 2).toFixed(1) + 'px'; s.top = '0px'; s.width = dicke + 'px'; s.height = H + 'px'; }
        else { const y = r === 'unten' ? p * H : (1 - p) * H; s.top = (y - dicke / 2).toFixed(1) + 'px'; s.left = '0px'; s.height = dicke + 'px'; s.width = W + 'px'; }
      } else {
        const [cx, cy, R] = irisMass(ue), r = p * R;
        s.left = (cx - r).toFixed(1) + 'px'; s.top = (cy - r).toFixed(1) + 'px'; s.width = s.height = (2 * r).toFixed(1) + 'px';
        s.borderRadius = '50%'; s.border = `${dicke}px solid ${ue.farbe || 'var(--akzent, #e0572e)'}`; s.transform = 'translate(-' + dicke + 'px,-' + dicke + 'px)';
        s.boxSizing = 'content-box';
      }
    }
  }
  // jeBild ohne Rückgabe: Bild darf nicht wiederverwendet werden (Signatur mit t), Stillstand ist dort aber nicht prüfbar
  let OHNE_SIG = new Set();
  function sigVon(fn, t, wer) { const v = fn(t); if (v === undefined) { OHNE_SIG.add(wer); return 't' + t; } return String(v); }

  window.renderFrame = function (t) {
    const inhalt = [], rahmen = [];
    OHNE_SIG = new Set();
    for (const sz of SZ) {
      const an = t >= sz.von && t < sz.bis;
      if (!an) {
        if (sz.el.style.display !== 'none') sz.el.style.display = 'none';
        for (const r of sz.entflohen) inhalt.push(setze(r, zustand(r, t)));
        continue;
      }
      sz.el.style.display = 'block';
      inhalt.push(sz.id, setzeAbschnitt(sz, uebergangsZustand(sz, t)), setzeKamera(sz, t));
      for (const r of sz.elemente) inhalt.push(setze(r, zustand(r, t)));
      for (const fn of sz.eigen) inhalt.push(sigVon(fn, t, sz.id));
    }
    setzeKanten(t);
    inhalt.push(KANTEN.map(k => k.el.style.display === 'block' ? k.el.style.left + k.el.style.top + k.el.style.width : '').join(''));
    for (const r of FILMSZ.elemente) (r.rahmen ? rahmen : inhalt).push(setze(r, zustand(r, t)));
    for (const fn of FILMSZ.eigen) (fn.rahmen ? rahmen : inhalt).push(sigVon(fn, t, fn.rahmen ? 'rahmen' : 'film'));
    OHNE_SIG.delete('rahmen');
    window.Motor.ohneSignatur = [...OHNE_SIG];
    window.Motor.inhaltSignatur = inhalt.join('|');
    return window.Motor.inhaltSignatur + '#' + rahmen.join('|');
  };

  // ------------------------------------------------------------------ Laden: Schriften, Bilder
  async function laden() {
    const fonts = [...document.fonts];
    await Promise.all(fonts.map(f => f.status === 'loaded' ? null : f.load().catch(() => SCHRIFTFEHLER.push(f.family.replace(/["']/g, '')))));
    await document.fonts.ready;
    const bilder = window.FILM.bilder || {};
    await Promise.all(Object.entries(bilder).map(([name, url]) => new Promise((ok, fail) => {
      const i = new Image(); i.src = url;
      i.decode().then(ok, () => fail(new Error(`Bild ${name} lässt sich nicht laden/dekodieren`)));
    })));
  }

  function info() {
    const segZeit = {}; TL.segmente.forEach(s => (segZeit[s.id] = s));
    const markeSeg = {}; TL.segmente.forEach(s => (s.woerter || []).forEach(w => (w.marken || []).forEach(m => (markeSeg[m] = s.id))));
    for (const [m, v] of Object.entries(TL.marken || {})) {   // Marke ohne folgendes Wort (Textende): das letzte Segment, das bis dahin begonnen hat
      if (m in markeSeg) continue;
      const s = TL.segmente.filter(x => x.start <= v + 1e-6).pop();
      if (s) markeSeg[m] = s.id;
    }
    return {
      breite: W, hoehe: H, fps: FPS, kurz: K, total: TOTAL, schriftfehler: SCHRIFTFEHLER,
      szenen: SZ.map(sz => {
        const anim = [];
        for (const r of sz.elemente) for (const a of r.anims) anim.push([a.t0, a.t0 + a.d, a.typ]);
        // gesetzt/Bewegung: aus den Einstiegen; bewege zählt nur in Szenen ohne Einstiege (eine Dauerdrehung setzt nichts)
        const imFenster = a => a[1] > sz.sichtbar && a[0] < sz.ende;
        let ein = anim.filter(a => a[2] === 'ein' && imFenster(a));
        if (!ein.length) ein = anim.filter(a => a[2] === 'bewege' && imFenster(a));
        const lo = sz.sichtbar + 0.05, hi = Math.max(lo, sz.ende - 0.05);
        const gesetzt = klemme(ein.length ? Math.max(...ein.map(a => a[1])) + 0.1 : lo, lo, hi);
        let best = (lo + gesetzt) / 2, bestN = 0;
        for (let t = lo; t <= gesetzt; t += 1 / FPS) { const n = ein.filter(a => a[0] <= t && t < a[1]).length; if (n > bestN) { bestN = n; best = t; } }
        // das erste Segment der Szene deckt auch die Pause davor ab (die Szene beginnt mitten in der Pause)
        const fenster = key => DB.segmente.filter(s => sz.segs.includes(s.id) && s[key])
          .map(s => [s.id === sz.segs[0] ? Math.min(sz.sichtbar, segZeit[s.id].start) : segZeit[s.id].start, segZeit[s.id].end]);
        return {
          id: sz.id, art: sz.art, a: sz.a, e: sz.e, von: Number.isFinite(sz.von) ? sz.von : 0, bis: Number.isFinite(sz.bis) ? sz.bis : TOTAL,
          sichtbar: sz.sichtbar, ende: sz.ende, segmente: sz.segs,
          ein: sz.ein ? { art: sz.ein.art, von: sz.ein.von, bis: sz.ein.bis, grenze: sz.ein.grenze } : null,
          gesetzt, bewegung: best, leer_erlaubt: fenster('leer_erlaubt'), stand_erlaubt: fenster('stand_erlaubt'),
          kamera: !!sz.kamera,
          // Marken über ihr Segment zuordnen (eine Marke am Segmentanfang oder am Textende liegt nicht immer im Sichtfenster der Szene)
          marken: Object.entries(TL.marken || {}).filter(([k, v]) => (k in markeSeg ? sz.segs.includes(markeSeg[k]) : v >= sz.sichtbar && v < sz.ende)).sort((a, b) => a[1] - b[1]),
          // Ende der Einstiege, die eine Marke auslöst (für Bögen: "gesetzter Zustand" nach jeder Marke)
          ein_enden: anim.filter(a => a[2] === 'ein' || a[2] === 'bewege').map(a => [a[0], a[1]]),
        };
      }),
    };
  }

  window.Motor = {
    art(name, fn) { ARTEN[name] = fn; },
    ebene(lage, fn, { rahmen = false } = {}) { EBENEN.push({ lage, fn, rahmen }); },
    /** Korn als Rahmen-Ebene über allem: staerke 0..1 (0.04–0.08 dezent), rate = Wechsel pro Sekunde */
    korn({ staerke = 0.06, rate = DAUER.kochen, frequenz = 0.9 } = {}) {
      EBENEN.push({ lage: 'ueber', rahmen: true, fn: (root, api) => {
        const w = Math.ceil(W / 2), h = Math.ceil(H / 2);
        const svg = api.svg('svg', { width: w, height: h, viewBox: `0 0 ${w} ${h}`, class: 'mw-korn' });
        const turb = api.svg('feTurbulence', { type: 'fractalNoise', baseFrequency: frequenz, numOctaves: 2, seed: 1, stitchTiles: 'stitch' });
        const filt = api.svg('filter', { id: 'mw-korn-f', x: 0, y: 0, width: '100%', height: '100%' },
          [turb, api.svg('feColorMatrix', { type: 'saturate', values: 0 })]);
        svg.append(api.svg('defs', {}, [filt]), api.svg('rect', { width: w, height: h, filter: 'url(#mw-korn-f)' }));
        svg.style.transform = 'scale(2)'; svg.style.opacity = staerke; svg.style.mixBlendMode = 'overlay';
        root.appendChild(svg);
        api.jeBild(t => { const k = kochen(t, rate); turb.setAttribute('seed', String(1 + (hash('korn' + k) % 997))); return k; });
      } });
    },
    async start() {
      await laden();
      bauen();
      window.renderFrame(0);
      window.READY = true;
    },
    info, szenen: () => SZ, filmEbene: () => FILMSZ,
    kurve, DAUER, fortschritt, spur, staffel, zufall, hash, kochen, wackel, klemme, mische, bezier,
    inhaltSignatur: '', ohneSignatur: [],
  };
})();
