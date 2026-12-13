/* serie.js: die acht Szenenarten der Betriebsart Serie (Kurslektionen), übernommen aus dem Lektions-Baukasten vom 29.11.2026
 * und auf den Motor umgestellt. Zuschalten im Drehbuchkopf: "serie": true (oder {"kopfzeile": "Kurs · Lektion 3"}).
 * Arten: titel, aussage, begriff, gegenueberstellung, textbeispiel, liste, faustregel, abspann.
 * Text mit Markup [Wort|marke|stil] hebt "Wort" an der Marke hervor; stil ist akzent (Standard) oder leise.
 * Gesetzt für 1920×1080; Farben und Schriften kommen aus stil.css (Variablen siehe serie.css).
 */
(function () {
  'use strict';
  const M = window.Motor;
  const DAUER = { auf: 0.5, hervor: 0.45, streich: 0.45, linie: 0.45 };
  let FARBE = null;
  function hex(c) {
    c = (c || '').trim();
    if (c.startsWith('#')) { let h = c.slice(1); if (h.length === 3) h = h.split('').map(x => x + x).join(''); const n = parseInt(h, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
    const m = c.match(/[\d.]+/g); return m ? m.slice(0, 3).map(Number) : [128, 128, 128];
  }
  function farben() {
    if (FARBE) return FARBE;
    const cs = getComputedStyle(document.documentElement);
    FARBE = {};
    for (const k of ['text', 'text-2', 'leise', 'akzent', 'akzent-tinte', 'akzent-ton', 'flaeche-hell']) FARBE[k] = hex(cs.getPropertyValue('--s-' + k));
    return FARBE;
  }
  const rgb = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;
  const mischen = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
  const STIL = {
    akzent: () => ({ bg: farben()['akzent-ton'], fg: farben()['akzent-tinte'], linie: farben().akzent }),
    leise: () => ({ bg: farben()['flaeche-hell'], fg: farben().leise, linie: farben().leise }),
  };
  const stil = name => { if (name && !STIL[name]) throw new Error(`Stil "${name}" gibt es in der Serie nicht (nur akzent oder leise)`); return STIL[name || 'akzent'](); };
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const MARKUP = /\[([^\]|]+)(?:\|([A-Za-z0-9_]*))?(?:\|([a-z]+))?\]/g;

  // Hilfen auf der Motor-API: einblenden mit kleinem Hub, Hervorheben, Streichen, Unterstreichen, Text mit Markup
  function hilfen(api) {
    const P = (t, t0, d) => M.fortschritt(t, t0, d, 'fahrt');
    const h = {
      el: (tag, cls, html) => api.html(tag, cls || '', html === undefined ? '' : html),
      auf: (e, t) => api.ein(e, { absolut: t }, 'hub', { weg: 18, dauer: DAUER.auf }),
      hervor(e, t, f) {
        const s = stil(f); e.style.setProperty('--hvbg', rgb(s.bg));
        api.jeBild(tt => { const p = P(tt, t, DAUER.hervor); e.style.setProperty('--p', p.toFixed(4)); e.style.color = rgb(mischen(farben().text, s.fg, p)); return p.toFixed(3); });
        return e;
      },
      streich(e, t) { api.jeBild(tt => { const p = P(tt, t, DAUER.streich); e.style.setProperty('--p', p.toFixed(4)); e.style.color = rgb(mischen(farben().text, farben().leise, p)); return p.toFixed(3); }); return e; },
      unterstreich(e, t, f) { e.style.setProperty('--ulc', rgb(stil(f).linie)); api.jeBild(tt => { const p = P(tt, t, DAUER.linie); e.style.setProperty('--p', p.toFixed(4)); return p.toFixed(3); }); return e; },
      text(s, tStandard) {
        const box = document.createElement('span');
        let last = 0, m; MARKUP.lastIndex = 0;
        const str = String(s);
        while ((m = MARKUP.exec(str))) {
          if (m.index > last) box.appendChild(document.createTextNode(str.slice(last, m.index)));
          const sp = h.el('span', 'hv', esc(m[1])); box.appendChild(sp);
          h.hervor(sp, m[2] ? api.zeit(m[2]) : (tStandard !== undefined ? tStandard : api.sichtbar) + 0.6, m[3]);
          last = m.index + m[0].length;
        }
        if (last < str.length) box.appendChild(document.createTextNode(str.slice(last)));
        return box;
      },
    };
    return h;
  }
  const eintrag = x => (typeof x === 'string' ? { text: x } : x);
  function rahmen(root, h) { const b = h.el('div', 'serie-inhalt'); root.appendChild(b); return b; }
  function ueberschrift(box, inh, api, h) {
    if (!inh.ueberschrift) return;
    const u = h.el('div', 'ueberschrift'); u.appendChild(h.text(inh.ueberschrift)); box.appendChild(u);
    h.auf(u, api.zeit(inh.bei_ueberschrift));
  }

  M.art('titel', (root, inh, api) => {
    const h = hilfen(api), box = rahmen(root, h);
    const t0 = api.sichtbar + 0.2, stehtSchon = api.sichtbar - 1;   // Kicker (sonst Titel) steht ab Bild 0: das erste Bild ist das Vorschaubild
    if (inh.kicker) { const k = h.el('div', 'kicker akzent', esc(inh.kicker)); box.appendChild(k); h.auf(k, api.zeit(inh.bei_kicker, stehtSchon)); }
    const tT = api.zeit(inh.bei, inh.kicker ? t0 + 0.35 : stehtSchon);
    const t1 = h.el('h1'); t1.appendChild(h.text(inh.titel || window.FILM.drehbuch.titel, tT)); box.appendChild(t1);
    h.auf(t1, tT);
    if (inh.untertitel) { const u = h.el('div', 'unter'); u.appendChild(h.text(inh.untertitel)); box.appendChild(u); h.auf(u, api.zeit(inh.bei_untertitel, t0 + 0.9)); }
  });

  M.art('aussage', (root, inh, api) => {
    const h = hilfen(api), box = rahmen(root, h);
    if (inh.kicker) { const k = h.el('div', 'kicker', esc(inh.kicker)); box.appendChild(k); h.auf(k, api.zeit(inh.bei_kicker)); }
    const t = api.zeit(inh.bei);
    const s = h.el('div', 'satz'); s.appendChild(h.text(inh.satz, t)); box.appendChild(s); h.auf(s, t);
  });

  M.art('begriff', (root, inh, api) => {
    const h = hilfen(api), box = rahmen(root, h), bei = inh.bei || {};
    const k = h.el('div', 'kicker akzent', esc(inh.kicker || 'Begriff'));
    const w = h.el('div', 'wort', esc(inh.begriff));
    box.append(k, w); h.auf(k, api.zeit(bei.begriff)); h.auf(w, api.zeit(bei.begriff));
    if (inh.definition) { const tD = api.zeit(bei.definition, api.zeit(bei.begriff) + 0.6); const d = h.el('div', 'def'); d.appendChild(h.text(inh.definition, tD)); box.appendChild(d); h.auf(d, tD); }
    if (inh.beispiel) {
      const tB = api.zeit(bei.beispiel, api.zeit(bei.begriff) + 1.2);
      const b = h.el('div', 'karte bsp'); b.append(h.el('div', 'lbl', esc(inh.beispiel_label || 'Zum Beispiel')));
      const tx = h.el('div', 'txt'); tx.appendChild(h.text(inh.beispiel, tB)); b.appendChild(tx);
      box.appendChild(b); h.auf(b, tB);
    }
  });

  M.art('gegenueberstellung', (root, inh, api) => {
    const h = hilfen(api), box = rahmen(root, h);
    ueberschrift(box, inh, api, h);
    const sp = h.el('div', 'spalten'); box.appendChild(sp);
    for (const [seite, std] of [['links', 'leise'], ['rechts', 'akzent']]) {
      const s = inh[seite] || {}, st = s.stil || std;
      if (!STIL[st]) throw new Error(`stil "${st}" gibt es nicht (nur akzent oder leise)`);
      const col = h.el('div', 'spalte ' + st), tk = api.zeit(s.bei);
      const k = h.el('div', 'kopf'); k.appendChild(h.text(s.kopf || '', tk)); col.appendChild(k);
      const ul = h.el('ul'); col.appendChild(ul); sp.appendChild(col);
      h.auf(col, tk);
      (s.eintraege || []).forEach((x, i) => {
        x = eintrag(x); const ti = api.zeit(x.bei, tk + 0.5 + 0.4 * i);
        const li = h.el('li'); li.appendChild(h.text(x.text, ti)); ul.appendChild(li); h.auf(li, ti);
      });
    }
  });

  M.art('textbeispiel', (root, inh, api) => {
    const h = hilfen(api), box = rahmen(root, h);
    ueberschrift(box, inh, api, h);
    const reihe = h.el('div', 'reihe'); box.appendChild(reihe);
    const marks = (inh.markierungen || []).map(eintrag);
    const mitNotiz = marks.some(m => m.art === 'notiz') && !inh.nachher;
    function block(text, quelle, cls, tAuf, mk) {
      const b = h.el('div', cls); if (quelle) b.appendChild(h.el('div', 'quelle', esc(quelle)));
      const z = h.el('div', 'zitat');
      const rs = [];
      for (const m of mk) {
        let from = 0, idx = -1;
        for (let k = 0; k < (m.nr || 1); k++) { idx = text.indexOf(m.wort, from); if (idx < 0) break; from = idx + m.wort.length; }
        if (idx < 0) throw new Error(`Markierung "${m.wort}" nicht im Text gefunden`);
        rs.push({ a: idx, b: idx + m.wort.length, m });
      }
      rs.sort((x, y) => x.a - y.a);
      let last = 0;
      rs.forEach(r => {
        if (r.a < last) throw new Error(`Markierungen überlappen: "${r.m.wort}"`);
        if (r.a > last) z.appendChild(document.createTextNode(text.slice(last, r.a)));
        const art = r.m.art || 'markieren', t = api.zeit(r.m.bei, tAuf + 0.8);
        let wi = 0, s = null;
        text.slice(r.a, r.b).split(/(\s+)/).forEach(w => {        // je Wort ein Span: Striche bleiben beim Umbruch auf der Zeile
          if (!w) return;
          if (/^\s+$/.test(w)) { z.appendChild(document.createTextNode(w)); return; }
          s = h.el('span', art === 'streichen' ? 'st' : art === 'notiz' ? 'ul' : 'hv', esc(w));
          const tw = t + 0.12 * wi++;
          if (art === 'streichen') h.streich(s, tw); else if (art === 'notiz') h.unterstreich(s, tw, r.m.farbe); else h.hervor(s, tw, r.m.farbe);
          z.appendChild(s);
        });
        r.el = s; r.t = t; last = r.b;
      });
      if (last < text.length) z.appendChild(document.createTextNode(text.slice(last)));
      b.appendChild(z);
      return { b, z, rs };
    }
    const tV = api.zeit(inh.bei);
    const vor = block(inh.text, inh.quelle, 'vorher', tV, marks);
    reihe.appendChild(vor.b); h.auf(vor.b, tV);
    if (inh.nachher) {
      const n = eintrag(inh.nachher);
      vor.b.style.flex = '1 1 0'; vor.z.style.fontSize = '50px'; vor.b.classList.add('mit-nachher');
      if (!inh.quelle) vor.b.insertBefore(h.el('div', 'quelle', 'Vorher'), vor.z);
      const tN = api.zeit(n.bei, tV + 2);
      const na = block(n.text, n.quelle || 'Nachher', 'nachher', tN, (n.markierungen || []).map(eintrag));
      na.b.style.flex = '1 1 0'; na.z.style.fontSize = '50px';
      reihe.appendChild(na.b); h.auf(na.b, tN);
    } else {
      vor.b.style.width = mitNotiz ? '1080px' : '1400px';
    }
    if (mitNotiz) {
      api.nachLayout(() => {          // Randnotizen nach dem Layout platzieren (Schriften sind geladen, deterministisch)
        const rr = reihe.getBoundingClientRect(), zr = vor.z.getBoundingClientRect();
        let minY = -1e9;
        vor.rs.filter(r => r.m.art === 'notiz').forEach(r => {
          const wr = r.el.getBoundingClientRect();
          const n = h.el('div', 'rand'); n.appendChild(h.text(r.m.notiz || '', r.t));
          n.style.color = rgb(stil(r.m.farbe).fg); reihe.appendChild(n);
          const y = Math.max(wr.top - rr.top - 4, minY);
          n.style.left = (zr.right - rr.left + 60) + 'px'; n.style.top = y + 'px';
          minY = y + n.getBoundingClientRect().height + 24;
          const st = h.el('div', 'strich'); st.style.background = rgb(stil(r.m.farbe).linie);
          const x0 = wr.right - rr.left + 10, x1 = zr.right - rr.left + 48, yy = wr.bottom - rr.top - 6;
          st.style.left = x0 + 'px'; st.style.top = yy + 'px'; st.style.width = (x1 - x0) + 'px';
          reihe.appendChild(st);
          h.auf(n, r.t + 0.15);
          api.jeBild(t => { const p = M.fortschritt(t, r.t, DAUER.linie, 'fahrt'); st.style.transform = `scaleX(${p.toFixed(4)})`; st.style.opacity = (0.8 * (p > 0 ? 1 : 0)).toString(); return p.toFixed(3); });
        });
      });
    }
  });

  M.art('liste', (root, inh, api) => {
    const h = hilfen(api), box = rahmen(root, h);
    ueberschrift(box, inh, api, h);
    const nummeriert = inh.nummeriert !== false;
    const ol = h.el(nummeriert ? 'ol' : 'ul'); box.appendChild(ol);
    (inh.punkte || []).forEach((x, i) => {
      x = eintrag(x); const t = api.zeit(x.bei, api.sichtbar + 0.4 + 0.6 * i);
      const li = h.el('li'); li.appendChild(nummeriert ? h.el('span', 'nr', String(i + 1)) : h.el('span', 'pkt'));
      li.appendChild(h.text(x.text, t)); ol.appendChild(li); h.auf(li, t);
    });
  });

  M.art('faustregel', (root, inh, api) => {
    const h = hilfen(api), box = rahmen(root, h);
    const k = h.el('div', 'kicker akzent', esc(inh.kicker || 'Faustregel'));
    const t = api.zeit(inh.bei);
    const c = h.el('div', 'karte'); const r = h.el('div', 'regel'); r.appendChild(h.text(inh.regel, t)); c.appendChild(r);
    if (inh.zusatz) { const z = h.el('div', 'zusatz'); z.appendChild(h.text(inh.zusatz)); c.appendChild(z); h.auf(z, api.zeit(inh.bei_zusatz, t + 1.0)); }
    box.append(k, c); h.auf(k, api.zeit(inh.bei_kicker)); h.auf(c, t);
  });

  M.art('abspann', (root, inh, api) => {
    const h = hilfen(api), box = rahmen(root, h);
    let t = api.sichtbar + 0.2;
    (inh.zeilen || []).forEach(z => { const e = h.el('div', 'zeile'); e.appendChild(h.text(z)); box.appendChild(e); h.auf(e, t); t += 0.3; });
    if (inh.quellen && inh.quellen.length) {
      const q = h.el('div', 'quellen'); q.appendChild(h.el('div', '', 'Quellen'));
      inh.quellen.forEach(x => q.appendChild(h.el('div', '', esc(x))));
      box.appendChild(q); h.auf(q, t); t += 0.3;
    }
    if (inh.stimme) { const s = h.el('div', 'stimme', esc(inh.stimme)); box.appendChild(s); h.auf(s, t); }   // Hinweiszeile nur auf Wunsch
  });

  // optionale Kopfzeile über allen Szenen außer titel und abspann (Rahmen-Ebene, zählt nicht als Inhalt)
  const sc = window.FILM.drehbuch.serie;
  if (sc && typeof sc === 'object' && sc.kopfzeile) {
    M.ebene('ueber', (root, api) => {
      const k = api.el('div', 'serie-kopf', sc.kopfzeile); root.appendChild(k);
      const fenster = M.szenen().filter(s => !['titel', 'abspann'].includes(s.art)).map(s => [s.von, s.bis]);
      api.jeBild(t => { const an = fenster.some(([a, b]) => t >= a && t < b); k.style.opacity = an ? '0.75' : '0'; return an ? 1 : 0; });
    }, { rahmen: true });
  }
})();
