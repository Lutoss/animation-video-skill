/* szenen.js: DER FILM. Alles in dieser Datei ist Inhalt und Gestaltung dieses einen Films.
 *
 * Wo der Motor aufhört und der Film anfängt:
 *   Motor (werkzeug\render\motor.js, nicht ändern): Zeitleiste, Szenenfenster, Übergänge aus drehbuch.json (szene.uebergang),
 *     Kurven, Ein-/Ausstiege, Spuren, Kamera, Ebenen, Korn, KI-Hinweis, renderFrame(t), Prüfungen.
 *   Film (diese Datei + stil.css + drehbuch.json): welche Szenenarten es gibt, was darin steht, wann was passiert.
 *
 * Regeln, die der Motor nicht erzwingen kann:
 *   - Zeiten immer als Anker: 'sichtbar+0.2', 'ende-0.5', eine Marke aus dem Sprechtext ('preis'), '#szene.ende'.
 *     Eine nackte Zahl heißt "Sekunden nach Szenenbeginn"; absolute Sekunden ({absolut: 3.2}) nur ausnahmsweise.
 *   - Was sich je Bild ändert, nur über api.ein/aus/bewege/kamera/zaehler oder api.jeBild(t => ...), und das nur aus t.
 *   - Positionen als Anteil von Breite/Höhe, Größen über --kurz in stil.css: dann geht derselbe Film auch hochkant.
 *   - Ein Element, das der Motor bewegt, gehört ihm: transform, opacity und clip-path nicht selbst setzen.
 */

// Maße, die mehrere Szenen und das Leitmotiv teilen (Anteile von Breite/Höhe)
const VORLAGE = {
  ring: [0.74, 0.5],                 // Mittelpunkt der Ringe in Szene 1
  formenX: [0.30, 0.50, 0.70],       // Formen in Szene 2
  formenY: 0.47,
  fahrt: 0.04,                       // Kamera in Szene 2: kommt von -0.04 der Breite an und steht, bevor Text kommt
  ankunft: 0.6,                      // s nach sichtbar, dann steht die Kamera
  linie: [[0.40, 0.66], [0.50, 0.50], [0.60, 0.58], [0.72, 0.40], [0.84, 0.34]],
  linieAb: 1.15,                     // s nach der Marke {zahl}: die Linie beginnt, wenn der Zähler steht (nacheinander, nicht gleichzeitig)
  zeichnen: 1.2,                     // s, Dauer des Linienzeichnens in Szene 3
};
const px = (p, api) => [p[0] * api.breite, p[1] * api.hoehe];

// glatter Pfad durch Punkte (Catmull-Rom als kubische Bézierkurven)
function glatterPfad(pts) {
  const f = v => v.map(x => x.toFixed(1)).join(',');
  let d = `M ${f(pts[0])}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    d += ` C ${f([p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6])} ${f([p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6])} ${f(p2)}`;
  }
  return d;
}
const farbe = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

// ------------------------------------------------------------------ Szene 1: Auftakt
Motor.art('auftakt', (root, inh, api) => {
  const W = api.breite, H = api.hoehe, K = api.kurz;
  // Hintergrund: Ringe auf einer eigenen Ebene (Parallaxe 0.5), drehen sich linear, zwei werden gezeichnet
  const tief = api.ebene(0.5);
  const [cx, cy] = px(VORLAGE.ring, api);
  const ringe = api.svg('svg', { class: 'voll', width: W, height: H });
  const r = [0.12, 0.22, 0.34].map((f, i) => api.svg('circle', { cx, cy, r: f * K, fill: 'none', stroke: i ? 'var(--linie)' : 'var(--akzent)',
    'stroke-width': i ? 3 : 5, opacity: i ? 1 : 0.55 }));
  const gruppe = api.svg('g', {}, r);                    // dreht um den Ringmittelpunkt (transform-box: fill-box)
  ringe.appendChild(gruppe); tief.appendChild(ringe);
  // Sekunden statt Marke: die Ringe laufen vor dem ersten Wort an (r[1] schon vor Bild 0, damit Bild 0 Bewegung zeigt)
  api.ein(r[1], -0.4, 'zeichne', { dauer: 1.4 });
  api.ein(r[2], 0.2, 'zeichne', { dauer: 1.4, kurve: 'ankunft' });
  api.bewege(gruppe, { drehung: [['start', 0], ['ende', 24, 'linear']] });

  // Kicker und Titel ohne Einstieg: Bild 0 ist das Vorschaubild und zeigt schon das Thema
  const kicker = api.el('div', 'klein akzent', 'VORLAGE');
  kicker.style.cssText = `left:${0.083 * W}px; top:${0.30 * H}px; font-weight:600; letter-spacing:0.14em;`;
  const titel = api.el('h1', 'held', inh.titel);
  titel.style.cssText = `left:${0.083 * W}px; top:${0.36 * H}px; max-width:${0.5 * W}px;`;
  const unter = api.el('div', 'text neben', inh.unterzeile);
  unter.style.cssText = `left:${0.083 * W}px; top:${0.66 * H}px; color: var(--leise);`;
  root.append(kicker, titel, unter);

  api.ein(unter, 'unter', 'maske', { dauer: 0.6 });                 // an der Marke {unter}: schiebt sich hinter der eigenen Unterkante hervor
  // alle drei Zeilen gehen als Ganzes, fertig bevor der Schub beginnt; den Übergang tragen die Ringe
  for (const e of [kicker, titel, unter]) api.aus(e, 'ende-0.75', 'blende', { dauer: 0.35 });
  // keine Kamera: Text wird gelesen, Bewegung kommt von den Ringen
});

// ------------------------------------------------------------------ Szene 2: Formen
Motor.art('formen', (root, inh, api) => {
  const W = api.breite, H = api.hoehe, K = api.kurz;
  // Punkteraster als Hintergrund auf Ebene 0.35: zeigt die Kamerafahrt als Parallaxe
  const hinten = api.ebene(0.35);
  const raster = api.svg('svg', { class: 'voll', width: W, height: H, 'data-pruefung': 'hintergrund' });
  const g = Math.round(0.05 * K);
  raster.innerHTML = `<defs><pattern id="vorlage-punkte" width="${g}" height="${g}" patternUnits="userSpaceOnUse">
    <circle cx="${g / 2}" cy="${g / 2}" r="${Math.max(2, K * 0.0028)}" fill="var(--linie)"/></pattern></defs>
    <rect x="${-0.2 * W}" y="${-0.2 * H}" width="${1.4 * W}" height="${1.4 * H}" fill="url(#vorlage-punkte)" data-pruefung="hintergrund"/>`;
  hinten.appendChild(raster);

  // Überschrift auf einer stehenden Ebene (Faktor 0): sie fährt nicht mit der Kamera
  const fest = api.ebene(0, { vorn: true });
  const kopf = api.el('h2', 'titel', inh.ueberschrift);
  kopf.style.cssText = `left:${0.083 * W}px; top:${0.15 * H}px;`;
  fest.appendChild(kopf);
  api.ein(kopf, 'sichtbar+0.05', 'woerter', { art: 'maske' });     // Wort für Wort aus der Maske

  const gr = 0.24 * K, y = VORLAGE.formenY * H;
  const formen = VORLAGE.formenX.map((fx, i) => {
    const s = api.svg('svg', { width: gr, height: gr, viewBox: '0 0 100 100' });
    s.style.cssText = `position:absolute; left:${fx * W - gr / 2}px; top:${y - gr / 2}px; overflow:visible;`;
    if (i === 0) s.appendChild(api.svg('circle', { cx: 50, cy: 50, r: 48, fill: 'var(--akzent)' }));
    if (i === 1) s.appendChild(api.svg('rect', { x: 4, y: 4, width: 92, height: 92, rx: 18, fill: 'var(--zweit)' }));
    if (i === 2) s.appendChild(api.svg('path', { d: 'M50 4 L96 92 L4 92 Z', fill: 'none', stroke: 'var(--tinte)', 'stroke-width': 6, 'stroke-linejoin': 'round' }));
    root.appendChild(s);
    return s;
  });
  // drei Arten anzukommen, jede an ihrer Marke im Text: {ueberschwung}, {feder}, {dreieck}
  const marken = ['ueberschwung', 'feder', 'dreieck'];
  api.ein(formen[0], marken[0], 'skalier');
  api.ein(formen[1], marken[1], 'feder', { daempfung: 0.5 });
  api.ein(formen[2], marken[2], 'zeichne', { dauer: 0.9 });

  // der Name kommt kurz nach seiner Form (Ursache, dann Beschriftung)
  const namen = inh.namen.map((n, i) => {
    const e = api.el('div', 'text neben', n);
    e.style.cssText = `left:${VORLAGE.formenX[i] * W - 0.11 * W}px; width:${0.22 * W}px; top:${y + gr / 2 + 0.035 * H}px; text-align:center;`;
    root.appendChild(e);
    api.ein(e, `${marken[i]}+0.15`, 'hub');
    return e;
  });

  // die Feder verlässt die Szene vorzeitig (Ausstieg innerhalb der Szene)
  api.aus(formen[1], 'ende-1.0', 'skalier');
  api.aus(namen[1], 'ende-1.0', 'hub');

  // Kamera kommt an und steht, bevor die Namen erscheinen; das Raster läuft mit Faktor 0.35 langsamer (Tiefe)
  api.kamera({ x: [['sichtbar', -VORLAGE.fahrt * W], [`sichtbar+${VORLAGE.ankunft}`, 0]] });
});

// ------------------------------------------------------------------ Szene 3: Linie
Motor.art('linie', (root, inh, api) => {
  const W = api.breite, H = api.hoehe, K = api.kurz;
  const pts = VORLAGE.linie.map(p => px(p, api));
  const svg = api.svg('svg', { class: 'voll', width: W, height: H });
  const linie = api.svg('path', { d: glatterPfad(pts), fill: 'none', stroke: 'var(--zweit)', 'stroke-width': 0.011 * K, 'stroke-linecap': 'round' });
  svg.appendChild(linie);
  root.appendChild(svg);
  // Reihenfolge: erst der Zähler, dann die Linie, dann der Satz auf dem gesetzten Bild (eine Sache zur Zeit)
  const tZ = api.zeit(`zahl+${VORLAGE.linieAb}`);   // die Linie hat kein Wort im Text: sie startet, wenn der Zähler an {zahl} steht
  api.ein(linie, { absolut: tZ }, 'zeichne', { dauer: VORLAGE.zeichnen, kurve: 'fahrt' });

  // Punkte auf der Linie springen auf, wenn die Linie sie erreicht (Ursache, dann Reaktion)
  const L = linie.getTotalLength();
  const erreicht = f => { let a = 0, b = 1; for (let i = 0; i < 30; i++) { const m = (a + b) / 2; if (api.kurve.fahrt(m) < f) a = m; else b = m; } return tZ + VORLAGE.zeichnen * a; };
  for (const f of [0.32, 0.66]) {
    const p = linie.getPointAtLength(f * L);
    const c = api.svg('circle', { cx: p.x, cy: p.y, r: 0.016 * K, fill: 'var(--grund)', stroke: 'var(--zweit)', 'stroke-width': 0.008 * K });
    svg.appendChild(c);
    api.ein(c, { absolut: erreicht(f) }, 'feder', { daempfung: 0.45, dauer: 0.7 });
  }

  const zahl = api.el('div', 'held akzent', '0');
  zahl.style.cssText = `left:${0.083 * W}px; top:${0.17 * H}px; font-variant-numeric: tabular-nums;`;
  const einheit = api.el('div', 'klein neben', inh.einheit);
  einheit.style.cssText = `left:${0.083 * W}px; top:${0.17 * H + 0.13 * K}px;`;
  const satz = api.el('div', 'titel', inh.satz);
  satz.style.cssText = `left:${0.083 * W}px; top:${0.80 * H}px; max-width:${0.8 * W}px;`;
  root.append(zahl, einheit, satz);
  api.ein(zahl, 'zahl', 'hub');
  api.zaehler(zahl, { von: 0, bis: inh.zahl, bei: 'zahl', dauer: 1.0 });   // Lesezeit gilt nur für den Endwert
  api.ein(einheit, 'zahl+0.2', 'hub');
  api.ein(satz, 'satz', 'zeilen', { art: 'maske' });               // an {satz}; pause_davor im Drehbuch lässt der Linie Zeit
});

// ------------------------------------------------------------------ Leitmotiv: ein Punkt wandert durch alle Szenen
Motor.ebene('ueber', (root, api) => {
  const W = api.breite, H = api.hoehe, K = api.kurz;
  const punkt = api.el('div', 'motiv'); root.appendChild(punkt);
  const ring = px(VORLAGE.ring, api), y2 = VORLAGE.formenY * H;
  // dieselbe Kamera wie in Szene 2, damit der Punkt auf dem Kreis bleibt
  const kamX = api.spur([['#formen.sichtbar', -VORLAGE.fahrt * W], [`#formen.sichtbar+${VORLAGE.ankunft}`, 0]]);
  const aufKreis = t => [VORLAGE.formenX[0] * W - kamX(t), y2];
  const tA = api.zeit('#auftakt.ende'), tB = api.zeit('#formen.sichtbar'), tC = api.zeit('#linie'), tZ = api.zeit(`zahl+${VORLAGE.linieAb}`);
  // unsichtbarer Messpfad: dieselbe Linie wie in Szene 3; Punkte einmal beim Aufbau vorberechnet, je Bild nur nachschlagen
  const mess = api.svg('svg', { width: 1, height: 1, style: 'position:absolute; visibility:hidden' });
  const pfad = api.svg('path', { d: glatterPfad(VORLAGE.linie.map(p => px(p, api))) });
  mess.appendChild(pfad); root.appendChild(mess);
  const L = pfad.getTotalLength(), N = 400;
  const tabelle = Array.from({ length: N + 1 }, (_, i) => { const p = pfad.getPointAtLength(L * i / N); return [p.x, p.y]; });
  const aufPfad = f => { const u = api.klemme(f) * N, i = Math.min(N - 1, Math.floor(u)), k = u - i;
    return [api.mische(tabelle[i][0], tabelle[i + 1][0], k), api.mische(tabelle[i][1], tabelle[i + 1][1], k)]; };
  const start = { x: tabelle[0][0], y: tabelle[0][1] }, tFertig = tZ + VORLAGE.zeichnen;
  const akzent = farbe('--akzent'), grund = farbe('--grund');
  const aufgehen = api.fortschritt(-0.25, 0.9, api.kurve.mitFeder(0.55));   // im ersten Bild schon halb aufgegangen
  // am Ziel atmet der Punkt ruhig weiter: das Bild steht nie ganz, während der Schlusssatz gelesen wird
  const groesse = t => aufgehen(t) * (t > tFertig ? 1 + 0.1 * Math.sin(Math.PI * (t - tFertig) / 1.6) ** 2 : 1);
  const aufKreisFarbe = api.spur([['#formen.sichtbar', akzent], ['#formen.sichtbar+0.3', grund], ['#formen.ende', grund], ['#linie.sichtbar', akzent]], 'sanft');
  api.jeBild(t => {
    let x, y;
    if (t < tA) [x, y] = ring;
    else if (t < tB) { const k = api.kurve.schub((t - tA) / (tB - tA)), z = aufKreis(tB); x = api.mische(ring[0], z[0], k); y = api.mische(ring[1], z[1], k); }
    else if (t < tC) [x, y] = aufKreis(t);
    else if (t < tZ) { const k = api.kurve.fahrt((t - tC) / (tZ - tC)), z = aufKreis(tC); x = api.mische(z[0], start.x, k); y = api.mische(z[1], start.y, k); }
    else [x, y] = aufPfad(Motor.fortschritt(t, tZ, VORLAGE.zeichnen, 'fahrt'));
    const s = groesse(t);
    punkt.style.transform = `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) scale(${s.toFixed(4)})`;
    punkt.style.background = aufKreisFarbe(t);
    return punkt.style.transform + punkt.style.background;
  });
});

// Korn über allem (Rahmen-Ebene, zählt nicht als Inhalt); Stärke 0 schaltet es praktisch ab
Motor.korn({ staerke: 0.05 });
