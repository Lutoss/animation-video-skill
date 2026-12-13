/* pruefung.js: maschinelle Bildprüfung in der Seite (render.mjs pruefen ruft window.Pruefung.alle()).
 * Gerastert über den ganzen Film (Standard alle 0,1 s) plus Proben kurz nach jedem Szenenwechsel.
 * Jede Meldung nennt Zeit, Szene, Element/Text, Wert und die verletzte Schwelle. Fehler brechen den Bau ab, Warnungen nicht.
 * Schwellen im Drehbuchkopf unter "pruefung" überschreibbar; Längen relativ zur kurzen Bildseite (K).
 * Abschalten mit Begründung: "pruefung": {"aus": {"stand": "Standbild am Ende ist gewollt"}}.
 * Einzelne Elemente: data-pruefung="rand lesezeit ueberlappung" (oder "frei" für alle drei), "hintergrund" (zählt nicht als Inhalt),
 * "canvas-inhalt" (ein Canvas zählt als Inhalt; was darin steht, prüft niemand), "zaehler" (setzt api.zaehler: nur der Endwert
 * braucht Lesezeit). Text zählt nur, soweit er nach clip-path und overflow der Vorfahren sichtbar ist.
 */
(function () {
  'use strict';
  const STD = {
    rand: 0.05,             // Sicherheitsrand je Seite, Anteil von K (1080p: 54 px)
    min_schrift: 0.026,     // kleinste Schrift, Anteil von K (1080p: 28 px)
    lesezeit_basis: 0.5, lesezeit_je_wort: 0.3,   // s; jeder Textblock so lange gut sichtbar
    sichtbar_ab: 0.85,      // wirksame Deckkraft, ab der Text als gut sichtbar gilt
    leer_max: 1.5,          // s ohne sichtbaren Inhalt in einer Szene
    stand_max: 3.0,         // s ohne jede Bildänderung (Warnung)
    max_woerter: 25,        // Wörter gleichzeitig im Bild (Warnung)
    raster: 0.1,            // s zwischen zwei Proben (Standard: max(0,1, 1/fps); gesetzt: mindestens ein Bild)
    ueberlappung: 0.3,      // Anteil der kleineren Zeilenhöhe, ab dem Text-auf-Text zählt
    aus: {},
  };
  const NAMEN = ['rand', 'ueberlappung', 'schrift', 'ersatzschrift', 'lesezeit', 'leer_erstes_bild', 'leer', 'stand', 'woerter', 'rest', 'schriftdatei', 'messbar', 'nur_canvas'];
  const GENERISCH = ['serif', 'sans-serif', 'monospace', 'cursive', 'fantasy', 'system-ui', 'ui-sans-serif', 'ui-serif', 'ui-monospace', 'math', 'emoji'];
  const SVG_MALT = ['path', 'line', 'polyline', 'polygon', 'circle', 'ellipse', 'rect', 'text', 'image', 'use'];

  function alle(opt = {}) {
    const O = Object.assign({}, STD, window.FILM.drehbuch.pruefung || {});
    const aus = O.aus || {};
    for (const k in aus) if (!NAMEN.includes(k)) throw new Error(`pruefung.aus: "${k}" gibt es nicht (${NAMEN.join(', ')})`);
    const I = window.Motor.info(), SZ = window.Motor.szenen();
    const W = I.breite, H = I.hoehe, K = I.kurz, FPS = I.fps, TOTAL = I.total;
    const RAND = O.rand * K, MINS = O.min_schrift * K;
    if ((window.FILM.drehbuch.pruefung || {}).raster === undefined) O.raster = Math.max(STD.raster, 1 / FPS);
    if (!(Number.isFinite(O.raster) && O.raster >= 1 / FPS - 1e-9)) throw new Error(`pruefung.raster = ${O.raster}: mindestens ein Bild (${(1 / FPS).toFixed(4)} s)`);
    const RASTER = opt.jedesBild ? 1 / FPS : O.raster;
    const buehne = document.getElementById('buehne');
    const meldungen = [], gesehen = new Map();
    const r2 = x => Math.round(x * 100) / 100;

    function melde(stufe, pruefung, t, szene, element, wert, schwelle, text) {
      const key = [pruefung, szene, element].join('|');
      if (gesehen.has(key)) { gesehen.get(key).anzahl++; return; }
      const m = { stufe: aus[pruefung] ? 'abgeschaltet' : stufe, pruefung, t: r2(t), szene, element, wert, schwelle, text, anzahl: 1 };
      if (aus[pruefung]) m.grund = aus[pruefung];
      gesehen.set(key, m); meldungen.push(m);
    }

    // ---------------------------------------------------------------- Hilfen
    let cache = new Map();
    function sicht(e) {                       // wirksame Deckkraft eines Elements bis zur Bühne (inkl. Masken/Zeichnen)
      if (!e || e === buehne) return 1;
      if (cache.has(e)) return cache.get(e);
      const cs = getComputedStyle(e);
      let v;
      if (cs.display === 'none' || cs.visibility === 'hidden') v = 0;
      else {
        v = parseFloat(cs.opacity);
        if (e._sicht !== undefined) v *= e._sicht;
        if (v > 0.001) v *= sicht(e.parentElement); else v = 0;
      }
      cache.set(e, v); return v;
    }
    const istRahmen = e => !!(e.closest && e.closest('[data-pruefung~="rahmen"]'));
    const ausnahme = (e, was) => !!(e.closest && (e.closest(`[data-pruefung~="${was}"]`) || e.closest('[data-pruefung~="frei"]')));
    function besitzer(e) {
      const s = e.closest('[data-szene]'); if (s) return s.dataset.szene;
      const sec = e.closest('section.szene'); if (sec) return sec.dataset.id;
      return 'film';
    }
    function block(e) {
      for (let x = e; x && x !== buehne; x = x.parentElement) {
        if (x instanceof SVGElement) { if (x.tagName === 'text') return x; continue; }
        if (x.classList.contains('mw-wort')) continue;
        const d = getComputedStyle(x).display;
        if (d !== 'inline' && d !== 'inline-block' && d !== 'contents') return x;
      }
      return e;
    }
    const auszug = s => { s = s.replace(/\s+/g, ' ').trim(); return s.length > 48 ? s.slice(0, 47) + '…' : s; };
    function beschreibe(e) {
      const b = block(e);
      const tag = b.tagName.toLowerCase() + (b.className && typeof b.className === 'string' ? '.' + b.className.split(/\s+/).filter(Boolean).join('.') : '');
      return `${tag} „${auszug(b.textContent || '')}“`;
    }
    // wirksame Matrix eines Elements ohne Verschiebung: Einzeleigenschaften rotate und scale, dann transform
    // (Reihenfolge der CSS-Spezifikation: translate, rotate, scale, transform; Verschiebungen ändern Größe und Form nicht).
    // getComputedStyle().transform enthält rotate und scale nicht.
    function eigeneMatrix(cs) {
      const m = new DOMMatrix();
      const rot = cs.rotate && cs.rotate !== 'none' ? cs.rotate.trim().split(/\s+/) : null;
      if (rot) {
        const grad = parseFloat(rot[rot.length - 1]) * (/rad$/.test(rot[rot.length - 1]) ? 180 / Math.PI : /turn$/.test(rot[rot.length - 1]) ? 360 : 1);
        const achse = rot.length === 1 ? [0, 0, 1] : rot.length === 2 ? { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] }[rot[0]] : rot.slice(0, 3).map(Number);
        m.rotateAxisAngleSelf(...achse, grad);
      }
      if (cs.scale && cs.scale !== 'none') {
        const s = cs.scale.trim().split(/\s+/).map(v => (v.endsWith('%') ? parseFloat(v) / 100 : parseFloat(v)));
        m.scaleSelf(s[0], s.length > 1 ? s[1] : s[0], s.length > 2 ? s[2] : 1);
      }
      if (cs.transform && cs.transform !== 'none') m.multiplySelf(new DOMMatrix(cs.transform));
      return m;
    }
    // wirksame Matrix bis zur Bühne; genutzt von der Schrifthöhe und von „nur verschoben?“ vor dem Kreis-Clip
    let skCache = new Map();
    function matrix(e) {
      if (!e || e === buehne) return new DOMMatrix();
      if (skCache.has(e)) return skCache.get(e);
      const m = matrix(e.parentElement).multiply(eigeneMatrix(getComputedStyle(e)));
      skCache.set(e, m); return m;
    }
    // Höhe senkrecht zur transformierten Grundlinie: |det| / Länge der Grundlinie (Scherung und Stauchung machen klein,
    // Drehung nicht); eine zusammengefallene Grundlinie hat Höhe 0
    const hoehe = m => { const g = Math.hypot(m.a, m.b); return g < 1e-9 ? 0 : Math.abs(m.a * m.d - m.b * m.c) / g; };
    function schriftGroesse(el) {
      const fs = parseFloat(getComputedStyle(el).fontSize);
      if (el instanceof SVGElement) { const m = el.getScreenCTM && el.getScreenCTM(); return fs * (m ? hoehe(m) : 1); }
      return fs * hoehe(matrix(el));
    }

    // ---------------------------------------------------------------- Masken: clip-path und overflow der Vorfahren
    // Liefert Bedingungen in Bildschirmkoordinaten: rechteck (inset, overflow), kreis (iris rein), loch (iris raus).
    // Bühne, Szenenabschnitte und Ebenen zählen nicht: Text außerhalb des Bilds soll die Randprüfung sehen.
    let klCache = new Map();
    const px = (v, bezug) => v.endsWith('%') ? parseFloat(v) / 100 * bezug : parseFloat(v);
    function eigeneMasken(x) {
      const out = [], cs = getComputedStyle(x);
      if (x.classList && (x.classList.contains('szene') || x.classList.contains('ebene') || x.id === 'szenen')) return out;
      const b = x.getBoundingClientRect();
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') out.push({ typ: 'rechteck', l: b.left, t: b.top, r: b.right, u: b.bottom });
      const cp = cs.clipPath;
      if (cp && cp !== 'none') {
        let m;
        if ((m = cp.match(/^inset\(([^)]*)\)/))) {
          const v = m[1].split(/\s+round\s+/)[0].trim().split(/\s+/);
          const [o, re, u, li] = [v[0], v[1] || v[0], v[2] || v[0], v[3] || v[1] || v[0]];
          out.push({ typ: 'rechteck', l: b.left + px(li, b.width), t: b.top + px(o, b.height), r: b.right - px(re, b.width), u: b.bottom - px(u, b.height) });
        } else if ((m = cp.match(/^circle\(([^()]*)\)$/))) {
          // unter Drehung, Skalierung oder Scherung passen Kreis (lokal) und Box (Bildschirm) nicht zusammen: nicht auswerten
          const M = matrix(x), nurVerschoben = [M.a - 1, M.b, M.c, M.d - 1].every(v => Math.abs(v) < 1e-6);
          out.push((nurVerschoben && kreis(m[1], b)) || { typ: 'unbekannt' });
        } else if ((m = cp.match(/M([\d.\-]+) ([\d.\-]+) a([\d.]+)/))) {
          out.push({ typ: 'loch', x: b.left + +m[1] + +m[3], y: b.top + +m[2], R: +m[3] });
        } else out.push({ typ: 'unbekannt' });
      }
      return out;
    }
    // circle(<radius> at <x> <y>) auf die Rahmenbox: Prozent, px, Schlüsselwörter; ohne Lage die Mitte, ohne Radius closest-side
    function kreis(s, b) {
      const [rs, ps] = s.trim().split(/(?:^|\s+)at\s+/);
      const w = b.width, h = b.height, kw = { left: '0%', top: '0%', center: '50%', right: '100%', bottom: '100%' };
      const pos = (ps || '50% 50%').trim().split(/\s+/).map(v => kw[v] || v);
      const laenge = /^-?[\d.]+(px|%)$|^0$/;
      if (pos.length !== 2 || !pos.every(v => laenge.test(v))) return null;
      const x = px(pos[0], w), y = px(pos[1], h), r = (rs || '').trim() || 'closest-side';
      const seiten = [Math.abs(x), Math.abs(w - x), Math.abs(y), Math.abs(h - y)];
      let R;
      if (r === 'closest-side') R = Math.min(...seiten);
      else if (r === 'farthest-side') R = Math.max(...seiten);
      else if (laenge.test(r)) R = px(r, Math.hypot(w, h) / Math.SQRT2);
      else return null;
      return { typ: 'kreis', x: b.left + x, y: b.top + y, R };
    }
    function masken(e) {
      if (!e || e === buehne) return [];
      if (klCache.has(e)) return klCache.get(e);
      const m = eigeneMasken(e).concat(masken(e.parentElement));
      klCache.set(e, m); return m;
    }
    const ecken = r => [[r.left, r.top], [r.right, r.top], [r.left, r.bottom], [r.right, r.bottom]];
    const abstand = (r, x, y) => Math.hypot(Math.max(r.left - x, 0, x - r.right), Math.max(r.top - y, 0, y - r.bottom));
    /** sichtbarer Teil eines Rechtecks nach den Masken: {r, voll} oder null (ganz verdeckt) */
    function klipp(e, rect) {
      // moeglich: wäre voll, wenn jede unbekannte Maske alles zeigte (obere Schranke der Lesezeit)
      let r = { left: rect.left, top: rect.top, right: rect.right, bottom: rect.bottom }, voll = true, unbekannt = false, moeglich = true;
      for (const c of masken(e)) {
        if (c.typ === 'rechteck') {
          const n = { left: Math.max(r.left, c.l), top: Math.max(r.top, c.t), right: Math.min(r.right, c.r), bottom: Math.min(r.bottom, c.u) };
          if (n.right - n.left < 0.5 || n.bottom - n.top < 0.5) return null;
          if (n.left > r.left + 0.5 || n.top > r.top + 0.5 || n.right < r.right - 0.5 || n.bottom < r.bottom - 0.5) voll = moeglich = false;
          r = n;
        } else if (c.typ === 'kreis') {
          if (abstand(r, c.x, c.y) >= c.R) return null;
          if (!ecken(r).every(([x, y]) => Math.hypot(x - c.x, y - c.y) <= c.R)) voll = moeglich = false;
        } else if (c.typ === 'loch') {
          if (ecken(r).every(([x, y]) => Math.hypot(x - c.x, y - c.y) <= c.R)) return null;
          if (abstand(r, c.x, c.y) < c.R) voll = moeglich = false;
        } else { voll = false; unbekannt = true; }        // unbekannte Maskenform: nicht als vollständig lesbar werten, Sichtbarkeit nicht messbar
      }
      return { r, voll, unbekannt, moeglich };
    }
    const woerterVon = s => (s.trim() ? s.trim().split(/\s+/).length : 0);
    function farbeSichtbar(c) { if (!c || c === 'transparent') return false; const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return true; const p = m[1].split(',').map(x => parseFloat(x)); return p.length < 4 || p[3] > 0.02; }
    function malt(e) {
      if (e.dataset && e.dataset.pruefung && /hintergrund/.test(e.dataset.pruefung)) return false;
      if (e.classList && (e.classList.contains('ebene') || e.classList.contains('szene'))) return false;
      const cs = getComputedStyle(e);
      if (e instanceof SVGElement) {
        const tag = e.tagName.toLowerCase();
        if (!SVG_MALT.includes(tag)) return false;
        if (tag === 'text' || tag === 'image' || tag === 'use') return true;
        return (cs.fill !== 'none' && farbeSichtbar(cs.fill)) || (cs.stroke !== 'none' && farbeSichtbar(cs.stroke));
      }
      // Canvas: was darin gezeichnet ist, sieht die Prüfung nicht; Inhalt nur, wenn ausdrücklich markiert
      if (e.tagName === 'CANVAS') return !!e.closest('[data-pruefung~="canvas-inhalt"]');
      if (['IMG', 'VIDEO'].includes(e.tagName)) return true;
      for (const n of e.childNodes) if (n.nodeType === 3 && n.nodeValue.trim()) return true;
      if (farbeSichtbar(cs.backgroundColor) || cs.backgroundImage !== 'none' || cs.boxShadow !== 'none') return true;
      for (const s of ['Top', 'Right', 'Bottom', 'Left']) if (parseFloat(cs['border' + s + 'Width']) > 0 && farbeSichtbar(cs['border' + s + 'Color'])) return true;
      return false;
    }
    function sichtbarerInhalt(e) {
      if (!malt(e) || sicht(e) < 0.2) return false;
      const k = klipp(e, e.getBoundingClientRect());
      if (!k) return false;
      const r = k.r;
      const x0 = Math.max(0, r.left), x1 = Math.min(W, r.right), y0 = Math.max(0, r.top), y1 = Math.min(H, r.bottom);
      if (x1 - x0 < 2 || y1 - y0 < 2) return false;
      // Vollflächen-Hintergrund; ein Canvas kommt hier nur an, wenn er als canvas-inhalt markiert ist (malt), und bleibt Inhalt
      if ((r.right - r.left) * (r.bottom - r.top) >= 0.9 * W * H && !(e instanceof SVGElement && e.tagName !== 'svg') && e.tagName !== 'CANVAS') return false;
      return true;
    }
    // true: Inhalt da; 'canvas': nur markierte Canvas (deren Pixel niemand prüft); false: nichts
    function inhaltDa(wurzeln) {
      let canvas = false;
      for (const w of wurzeln) {
        if (!w) continue;
        if (sicht(w) < 0.2) continue;
        for (const e of w === buehne ? w.querySelectorAll('*') : [w, ...w.querySelectorAll('*')]) {
          if (!sichtbarerInhalt(e)) continue;
          if (e.tagName !== 'CANVAS') return true;
          canvas = true;
        }
      }
      return canvas ? 'canvas' : false;
    }

    // ---------------------------------------------------------------- Probezeitpunkte
    // jedesBild (bild, pruefen): alle tatsächlichen Bildzeiten n / fps; sonst Raster (vorschau)
    const zeiten = new Set([0]);
    const NB = Math.round(TOTAL * FPS);
    if (opt.jedesBild) for (let n = 1; n < NB; n++) zeiten.add(n / FPS);
    else for (let i = 1; i * RASTER < TOTAL; i++) zeiten.add(r2(i * RASTER));
    zeiten.add(Math.max(0, (NB - 1) / FPS));
    const nachWechsel = [];
    I.szenen.forEach((s, k) => { if (k) for (const d of [1 / FPS, 0.1, 0.3]) { const t = s.sichtbar + d; if (t < TOTAL) { zeiten.add(t); nachWechsel.push({ t, k }); } } });
    const proben = [...zeiten].sort((a, b) => a - b);
    // Szenen, die zur Zeit t in einem Übergang stehen (die neue und die alte); nur deren Abschnitte sind dann ausgenommen
    const imUebergang = t => {
      const ids = new Set();
      I.szenen.forEach((s, k) => { if (k && s.ein && s.ein.bis > s.ein.von && t >= s.ein.von && t < s.ein.bis) { ids.add(s.id); ids.add(I.szenen[k - 1].id); } });
      return ids;
    };
    const inUebergang = (e, ids) => { if (!ids.size) return false; const sec = e.closest('section.szene'); return !!(sec && ids.has(sec.dataset.id)); };
    const szeneBei = t => { for (let k = I.szenen.length - 1; k >= 0; k--) if (t >= I.szenen[k].sichtbar) return I.szenen[k]; return I.szenen[0]; };
    const imFenster = (t, f) => f.some(([a, b]) => t >= a - 1e-6 && t <= b + 1e-6);

    const bloecke = new Map();     // Block -> {laeufe, start, woerter, text, szene}
    const glyphen = new Map();     // "style|weight|family" -> Set(Zeichen)
    const leer = I.szenen.map(() => ({ von: null, max: 0, bei: 0 }));
    const nurCanvas = I.szenen.map(() => ({ von: null, teile: [] }));
    // ganze Bilder in [p, q), gekappt an der Ausgabebildzahl NB (Filmlänge kein Vielfaches eines Bilds)
    const bild = x => Math.min(NB, Math.ceil(x * FPS - 1e-6));
    const bilderIn = ([p, q]) => bild(q) - bild(p);
    let erstesBild = true;         // Ergebnis von inhaltDa für Bild 0 (true, 'canvas' oder false)
    let stand = { sig: null, von: 0 }, maxWoerter = new Map();
    const fertig = [], standUnbekannt = new Set();   // abgeschlossene Textfassungen; Szenen mit jeBild ohne Signatur

    proben.forEach((t, pi) => {
      window.renderFrame(t);
      cache = new Map(); skCache = new Map(); klCache = new Map();
      if (window.Motor.ohneSignatur.length) window.Motor.ohneSignatur.forEach(id => standUnbekannt.add(id));
      const sz = szeneBei(t), ueIds = imUebergang(t);
      const ab = [];
      const walker = document.createTreeWalker(buehne, NodeFilter.SHOW_TEXT);
      const blockStatus = new Map();
      let woerter = 0, n;
      while ((n = walker.nextNode())) {
        if (!n.nodeValue.trim()) continue;
        const e = n.parentElement;
        const v = sicht(e);
        const b = block(e);
        if (!blockStatus.has(b)) blockStatus.set(b, { voll: true, max: true, teil: false });
        const bs = blockStatus.get(b);
        if (v < 0.2) { bs.voll = bs.max = false; continue; }
        const range = document.createRange(); range.selectNodeContents(n);
        // sichtbarer Teil nach Masken (clip-path, overflow der Vorfahren); ganz verdeckter Text zählt nicht
        const roh = [...range.getClientRects()].filter(r => r.width >= 1 && r.height >= 1);
        const rects = [];
        for (const r0 of roh) { const k = klipp(e, r0); if (!k) continue; if (!k.voll) bs.voll = false; if (!k.moeglich) bs.max = false; if (k.unbekannt) bs.unbekannt = true; const r = k.r; r.width = r.right - r.left; r.height = r.bottom - r.top; rects.push(r); }
        if (rects.length < roh.length) bs.voll = bs.max = false;
        if (!rects.length) { bs.voll = bs.max = false; continue; }
        bs.teil = true;
        if (v < O.sichtbar_ab) bs.voll = bs.max = false;
        let imBild = false;
        for (const r of rects) { const cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2; if (cx < 0 || cx > W || cy < 0 || cy > H) bs.voll = bs.max = false; if (r.right > 0 && r.left < W && r.bottom > 0 && r.top < H) imBild = true; }
        const rahmen = istRahmen(e), wer = besitzer(e);
        if (!rahmen && imBild) woerter += woerterVon(n.nodeValue);       // nur Text, der im Bild sichtbar ist
        const uebergang = inUebergang(e, ueIds);                      // filmweite Ebenen und Überlagerung werden immer geprüft
        // Ersatzschrift: Zeichen je Schrift sammeln
        const cs = getComputedStyle(e);
        const fam = cs.fontFamily.split(',')[0].replace(/["']/g, '').trim();
        const gk = `${cs.fontStyle}|${cs.fontWeight}|${fam}`;
        if (!glyphen.has(gk)) glyphen.set(gk, { zeichen: new Map(), t, wer, el: beschreibe(e) });
        const gz = glyphen.get(gk).zeichen;
        for (const c of n.nodeValue) if (c.trim() && !gz.has(c)) gz.set(c, { t, wer, el: beschreibe(e) });
        if (uebergang) continue;
        // Mindestschrift (nur gut sichtbarer Text)
        if (v >= O.sichtbar_ab) {
          const fs = schriftGroesse(e);
          if (fs < MINS - 0.01) melde('fehler', 'schrift', t, wer, beschreibe(e), `${r2(fs)} px`, `${r2(MINS)} px (${O.min_schrift} × ${K})`, 'Schrift zu klein');
        }
        // Sicherheitsrand
        if (!ausnahme(e, 'rand')) {
          const rd = rahmen ? 0 : RAND;            // Rahmen-Ebenen sitzen gewollt im Sicherheitsrand, müssen aber ganz im Bild liegen
          for (const r of rects) {
            const ueber = Math.max(rd - r.left, r.right - (W - rd), rd - r.top, r.bottom - (H - rd));
            if (ueber > 0.5) { melde('fehler', 'rand', t, wer, beschreibe(e), `${r2(ueber)} px über den Rand`, rahmen ? 'ganz im Bild (Rahmen-Ebene)' : `Rand ${r2(RAND)} px (${O.rand} × ${K})`, r.right < 0 || r.left > W || r.bottom < 0 || r.top > H ? 'Text außerhalb des Bildes' : 'Text im Sicherheitsrand oder angeschnitten'); break; }
          }
        }
        if (!ausnahme(e, 'ueberlappung')) for (const r of rects) ab.push({ r, n, e, b, wer });
      }
      // Text gegen Text
      {
        for (let i = 0; i < ab.length; i++) for (let j = i + 1; j < ab.length; j++) {
          const A = ab[i], B = ab[j];
          if (A.n === B.n) continue;
          const ox = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left);
          const oy = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
          if (ox > 4 && oy > O.ueberlappung * Math.min(A.r.height, B.r.height)) {
            const ea = beschreibe(A.e), eb = beschreibe(B.e);
            if (ea === eb && A.b === B.b && oy < 0.5 * Math.min(A.r.height, B.r.height)) continue;   // Zeilen eines Blocks mit enger Zeilenhöhe
            melde('fehler', 'ueberlappung', t, A.wer === B.wer ? A.wer : `${A.wer}/${B.wer}`, `${ea} / ${eb}`, `${r2(ox)} × ${r2(oy)} px`, `> 4 px und > ${O.ueberlappung} × Zeilenhöhe`, 'Text überlappt Text');
          }
        }
      }
      // Lesezeit: Läufe, in denen ein Block vollständig gut sichtbar ist
      for (const [b, bs] of blockStatus) {
        const txt = b.textContent || '';
        let B = bloecke.get(b);
        if (B && B.inhalt !== txt) {
          // Textwechsel im selben Block: neue Lesezeit. Die alte Fassung wird geprüft, außer sie wächst nur weiter
          // (Schreibmaschine) oder der Block ist ein Zähler (api.zaehler: nur der Endwert muss lesbar sein).
          laufEnde(B, t);
          const zaehlt = !txt.startsWith(B.inhalt) && !b.closest('[data-pruefung~="zaehler"]');
          if (zaehlt && B.teil) fertig.push(B);
          B = null;
        }
        if (!B) { B = { lauf: null, best: 0, laufMax: null, bestMax: 0, woerter: woerterVon(txt), text: auszug(txt), inhalt: txt, wer: besitzer(b), teil: false, el: b }; bloecke.set(b, B); }
        if (bs.teil) B.teil = true;
        if (bs.unbekannt) B.unbekannt = true;
        if (bs.voll && bs.teil) { if (B.lauf === null) B.lauf = t; }
        else laufEnde(B, t, 'sicher');
        if (bs.max && bs.teil) { if (B.laufMax === null) B.laufMax = t; }     // höchstens mögliche Lesezeit: unmessbar zählt als sichtbar
        else laufEnde(B, t, 'max');
      }
      for (const [b, B] of bloecke) if (!blockStatus.has(b)) laufEnde(B, t);
      // zu viele Wörter
      if (!maxWoerter.has(sz.id) || maxWoerter.get(sz.id).n < woerter) maxWoerter.set(sz.id, { n: woerter, t });
      // Leerlauf
      if (t === 0) {
        const film = [...document.querySelectorAll('.mw-filmebene:not(.mw-rahmen)')];
        // dieselben Wurzeln wie die Szenenprüfung (Szene 1 samt entflohener Elemente) plus filmweite Ebenen
        erstesBild = inhaltDa([...(I.szenen.length ? [SZ[0].el, ...SZ[0].entflohen.map(r => r.el)] : []), ...film]);
        if (!erstesBild) melde('fehler', 'leer_erstes_bild', 0, SZ[0] ? SZ[0].id : 'film', 'erstes Bild', 'nichts sichtbar', 'Inhalt ab Bild 0', 'Das erste Bild ist das Vorschaubild und darf nicht leer sein');
      }
      I.szenen.forEach((s, k) => {
        if (t < s.sichtbar || t >= s.ende) return;
        const L = leer[k];
        const da = inhaltDa([SZ[k].el, ...SZ[k].entflohen.map(r => r.el)]);
        // Abschnitte, in denen nur markierte Canvas das Bild „nicht leer“ machen (Warnung nur_canvas)
        const C = nurCanvas[k];
        if (da === 'canvas' && C.von === null) C.von = t;
        if ((da !== 'canvas' || pi === proben.length - 1 || proben[pi + 1] >= s.ende) && C.von !== null) {
          C.teile.push([C.von, da !== 'canvas' ? t : Math.min(s.ende, proben[pi + 1] !== undefined ? proben[pi + 1] : TOTAL)]);
          C.von = null;
        }
        if (!da && L.von === null) L.von = t;
        if ((da || pi === proben.length - 1 || proben[pi + 1] >= s.ende) && L.von !== null) {
          const ende = da ? t : Math.min(s.ende, proben[pi + 1] !== undefined ? proben[pi + 1] : TOTAL);
          // erlaubte Abschnitte abziehen, jeden verbleibenden zusammenhängenden Rest gegen leer_max prüfen
          let teile = [[L.von, ende]];
          for (const [x, y] of s.leer_erlaubt) teile = teile.flatMap(([p, q]) => [[p, Math.min(q, x)], [Math.max(p, y), q]]).filter(([p, q]) => q - p > 1e-6);
          // in ganzen Bildern zählen (rundungsstabil): Fehler erst bei mehr als leer_max × fps leeren Bildern; jeden Rest melden
          const bilder = bilderIn;
          const grenze = Math.round(O.leer_max * FPS * 1e6) / 1e6;
          for (const lang of teile.filter(x => bilder(x) > grenze))
            melde('fehler', 'leer', lang[0], s.id, `${r2(lang[0])} bis ${r2(lang[1])} s`, `${r2(lang[1] - lang[0])} s nichts sichtbar (${bilder(lang)} Bilder)`, `${O.leer_max} s`, 'Szene zeigt nichts (erstes Element früher zeigen oder im Segment "leer_erlaubt": true)');
          L.von = null;
        }
      });
      // Stillstand
      // jeBild ohne Rückgabe: Änderung unbekannt, Stillstand dort nicht prüfbar (zählt nicht als Stand, steht im Bericht)
      const sig = window.Motor.ohneSignatur.length ? '?' + t : window.Motor.inhaltSignatur;
      if (sig !== stand.sig) { pruefeStand(t); stand = { sig, von: t }; }
      // Rest der alten Szene
      for (const w of nachWechsel.filter(x => x.t === t)) {
        const alte = new Set(I.szenen.slice(0, w.k).map(s => s.id));
        for (const e of buehne.querySelectorAll('[data-szene]')) {
          if (!alte.has(e.dataset.szene)) continue;
          const vis = sicht(e);
          if (vis >= 0.2 && sichtbarerInhalt(e)) melde('fehler', 'rest', t, e.dataset.szene, beschreibe(e), `Deckkraft ${r2(vis)}`, `unsichtbar ab ${r2(I.szenen[w.k].sichtbar)} s (Szene ${I.szenen[w.k].id})`, 'Rest der alten Szene nach dem Wechsel sichtbar');
        }
      }
    });
    function laufEnde(B, t, welcher) {
      if (welcher !== 'max' && B.lauf !== null) {
        if (t - B.lauf > B.best) { B.best = t - B.lauf; B.bestBei = B.lauf; }
        B.lauf = null;
      }
      if (welcher !== 'sicher' && B.laufMax !== null) { B.bestMax = Math.max(B.bestMax, t - B.laufMax); B.laufMax = null; }
    }
    function pruefeStand(tEnde) {
      if (stand.sig === null) return;
      const d = tEnde - stand.von;
      if (d > O.stand_max) {
        const s = szeneBei(stand.von);
        const erlaubt = I.szenen.some(x => imFenster(stand.von, x.stand_erlaubt) || imFenster(tEnde - 0.01, x.stand_erlaubt));
        if (!erlaubt) melde('warnung', 'stand', stand.von, s.id, `${r2(stand.von)} bis ${r2(tEnde)} s`, `${r2(d)} s ohne Änderung`, `${O.stand_max} s`, 'Bild steht still (im Segment "stand_erlaubt": true, wenn gewollt)');
      }
    }
    pruefeStand(TOTAL);
    for (const B of bloecke.values()) laufEnde(B, TOTAL);
    for (const B of [...fertig, ...bloecke.values()]) {
      const b = B.el;
      if (!B.teil || !B.woerter || ausnahme(b, 'lesezeit') || istRahmen(b)) continue;   // Rahmen (Kopfzeile, KI-Hinweis) steht dauerhaft und darf gedämpft sein
      const soll = O.lesezeit_basis + O.lesezeit_je_wort * B.woerter;
      // messbar nur, wenn die höchstens mögliche Zeit das Soll erreichen könnte; sonst ist der Fehler sicher
      if (B.best + 1e-6 < soll - RASTER / 2 && B.unbekannt && B.bestMax + 1e-6 >= soll - RASTER / 2) melde('warnung', 'messbar', B.bestBei !== undefined ? B.bestBei : 0, B.wer, `${b.tagName.toLowerCase()} „${B.text}“`, 'clip-path-Form nicht auswertbar', `Lesezeit ${r2(soll)} s`, 'Sichtbarkeit nicht messbar: Lesezeit am Streifen von Hand prüfen');
      else if (B.best + 1e-6 < soll - RASTER / 2) melde('fehler', 'lesezeit', B.bestBei !== undefined ? B.bestBei : 0, B.wer, `${b.tagName.toLowerCase()} „${B.text}“`, B.best ? `${r2(B.best)} s gut sichtbar` : 'nie vollständig gut sichtbar', `${r2(soll)} s (${O.lesezeit_basis} + ${O.lesezeit_je_wort} × ${B.woerter} Wörter)`, 'Lesezeit zu kurz');
    }
    // Bild 0 nur durch einen markierten Canvas (auch auf einer filmweiten Ebene) „nicht leer“: genau einmal zählen
    if (erstesBild === 'canvas' && I.szenen.length && !nurCanvas[0].teile.some(([p]) => p < 1e-9)) nurCanvas[0].teile.unshift([0, 1 / FPS]);
    I.szenen.forEach((s, k) => {
      const teile = nurCanvas[k].teile.filter(x => bilderIn(x) > 0);
      if (!teile.length) return;
      const n = teile.reduce((a, x) => a + bilderIn(x), 0);
      const zahl = opt.jedesBild ? `${n} Bilder` : `etwa ${n} Bilder (aus dem Raster geschätzt)`;
      melde('warnung', 'nur_canvas', teile[0][0], s.id, teile.map(([p, q]) => `${r2(p)} bis ${r2(q)} s`).join(', '), `${zahl} nur markierter Canvas`, 'anderer sichtbarer Inhalt', 'Nur ein markierter Canvas macht das Bild nicht leer; ob der Canvas leer ist, prüft niemand: Bogen ansehen');
    });
    for (const [id, x] of maxWoerter) if (x.n > O.max_woerter) melde('warnung', 'woerter', x.t, id, `${x.n} Wörter`, `${x.n} Wörter gleichzeitig`, `${O.max_woerter}`, 'Zu viele Wörter gleichzeitig im Bild');

    // ---------------------------------------------------------------- Ersatzschrift je Zeichen
    const ctx = document.createElement('canvas').getContext('2d');
    const mass = font => (c => { ctx.font = font; const m = ctx.measureText(c); return [m.width, m.actualBoundingBoxLeft, m.actualBoundingBoxRight, m.actualBoundingBoxAscent, m.actualBoundingBoxDescent].map(v => Math.round(v * 100)).join(','); });
    for (const [gk, g] of glyphen) {
      const [stil, gewicht, fam] = gk.split('|');
      if (GENERISCH.includes(fam.toLowerCase())) { melde('warnung', 'ersatzschrift', g.t, g.wer, g.el, fam, 'benannte Schrift', `Generische Familie "${fam}": welche Schrift greift, hängt vom Rechner ab; nicht prüfbar`); continue; }
      const fM = mass(`${stil} ${gewicht} 64px "${fam}", monospace`), fS = mass(`${stil} ${gewicht} 64px "${fam}", serif`);
      const nM = mass(`${stil} ${gewicht} 64px monospace`), nS = mass(`${stil} ${gewicht} 64px serif`);
      const fehlt = [...g.zeichen.keys()].filter(c => fM(c) === nM(c) && fS(c) === nS(c));
      if (fehlt.length === g.zeichen.size) melde('fehler', 'ersatzschrift', g.t, g.wer, g.el, `Schrift "${fam}" fehlt`, 'Schrift vorhanden', `"${fam}" (${gewicht}) ist weder installiert noch geladen; es greift eine Ersatzschrift`);
      else if (fehlt.length) {
        const wo = g.zeichen.get(fehlt[0]);      // Element, in dem das erste fehlende Zeichen zuerst vorkam
        melde('fehler', 'ersatzschrift', wo.t, wo.wer, wo.el, `Zeichen ${fehlt.map(c => `„${c}“ U+${c.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')}`).join(', ')}`, `alle Zeichen in "${fam}"`, 'Einzelne Zeichen fallen auf eine Ersatzschrift');
      }
    }
    for (const f of I.schriftfehler) melde('fehler', 'schriftdatei', 0, 'film', f, 'Datei nicht ladbar', '@font-face lädt', `Schriftdatei für "${f}" fehlt oder ist kaputt`);

    const zahl = s => meldungen.filter(m => m.stufe === s).length;
    const canvas = [...new Set([...buehne.querySelectorAll('canvas')].map(besitzer))];
    return {
      info: I,
      schwellen: Object.assign({}, O, { rand_px: r2(RAND), min_schrift_px: r2(MINS) }),
      proben: proben.length, jedes_bild: !!opt.jedesBild,
      canvas, stand_nicht_pruefbar: [...standUnbekannt],
      meldungen: meldungen.sort((a, b) => (a.stufe === b.stufe ? a.t - b.t : a.stufe === 'fehler' ? -1 : 1)),
      fehler: zahl('fehler'), warnungen: zahl('warnung'), abgeschaltet: zahl('abgeschaltet'),
    };
  }
  window.Pruefung = { alle, STANDARD: STD };
})();
