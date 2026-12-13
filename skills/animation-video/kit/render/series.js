/* series.js: the eight scene kinds of the series mode (course lessons), taken over from the lesson kit of 2026-11-29
 * and moved onto the engine. Switch on in the script header: "series": true (or {"header": "Course · Lesson 3"}).
 * Kinds: title, statement, term, comparison, text_example, list, rule_of_thumb, credits.
 * Text with markup [Word|marker|style] highlights "Word" at the marker; style is accent (default) or muted.
 * Set for 1920×1080; colors and fonts come from style.css (variables see series.css).
 */
(function () {
  'use strict';
  const M = window.Engine;
  const DURATION = { show: 0.5, highlight: 0.45, strike: 0.45, underline: 0.45 };
  let COLOR = null;
  function hex(c) {
    c = (c || '').trim();
    if (c.startsWith('#')) { let h = c.slice(1); if (h.length === 3) h = h.split('').map(x => x + x).join(''); const n = parseInt(h, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
    const m = c.match(/[\d.]+/g); return m ? m.slice(0, 3).map(Number) : [128, 128, 128];
  }
  function colors() {
    if (COLOR) return COLOR;
    const cs = getComputedStyle(document.documentElement);
    COLOR = {};
    for (const k of ['text', 'text-2', 'muted', 'accent', 'accent-ink', 'accent-tint', 'surface-light']) COLOR[k] = hex(cs.getPropertyValue('--s-' + k));
    return COLOR;
  }
  const rgb = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;
  const blend = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
  const STYLE = {
    accent: () => ({ bg: colors()['accent-tint'], fg: colors()['accent-ink'], line: colors().accent }),
    muted: () => ({ bg: colors()['surface-light'], fg: colors().muted, line: colors().muted }),
  };
  const style = name => { if (name && !STYLE[name]) throw new Error(`Style "${name}" does not exist in the series (only accent or muted)`); return STYLE[name || 'accent'](); };
  // default labels follow "language" in the script header (film.py defaults it to de); other languages fall back to English
  const LABELS = {
    de: { term: 'Begriff', example: 'Zum Beispiel', before: 'Vorher', after: 'Nachher', rule: 'Faustregel', sources: 'Quellen' },
    en: { term: 'Term', example: 'For example', before: 'Before', after: 'After', rule: 'Rule of thumb', sources: 'Sources' },
  };
  const label = k => (LABELS[((window.FILM || {}).script || {}).language] || LABELS.en)[k];
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const MARKUP = /\[([^\]|]+)(?:\|([A-Za-z0-9_]*))?(?:\|([a-z]+))?\]/g;

  // helpers on the engine API: show with a small rise, highlight, strike, underline, text with markup
  function helpers(api) {
    const P = (t, t0, d) => M.progress(t, t0, d, 'travel');
    const h = {
      el: (tag, cls, html) => api.html(tag, cls || '', html === undefined ? '' : html),
      show: (e, t) => api.enter(e, { absolute: t }, 'rise', { distance: 18, duration: DURATION.show }),
      highlight(e, t, f) {
        const s = style(f); e.style.setProperty('--hlbg', rgb(s.bg));
        api.everyFrame(tt => { const p = P(tt, t, DURATION.highlight); e.style.setProperty('--p', p.toFixed(4)); e.style.color = rgb(blend(colors().text, s.fg, p)); return p.toFixed(3); });
        return e;
      },
      strike(e, t) { api.everyFrame(tt => { const p = P(tt, t, DURATION.strike); e.style.setProperty('--p', p.toFixed(4)); e.style.color = rgb(blend(colors().text, colors().muted, p)); return p.toFixed(3); }); return e; },
      underline(e, t, f) { e.style.setProperty('--ulc', rgb(style(f).line)); api.everyFrame(tt => { const p = P(tt, t, DURATION.underline); e.style.setProperty('--p', p.toFixed(4)); return p.toFixed(3); }); return e; },
      text(s, tDefault) {
        const box = document.createElement('span');
        let last = 0, m; MARKUP.lastIndex = 0;
        const str = String(s);
        while ((m = MARKUP.exec(str))) {
          if (m.index > last) box.appendChild(document.createTextNode(str.slice(last, m.index)));
          const sp = h.el('span', 'hl', esc(m[1])); box.appendChild(sp);
          h.highlight(sp, m[2] ? api.time(m[2]) : (tDefault !== undefined ? tDefault : api.visible) + 0.6, m[3]);
          last = m.index + m[0].length;
        }
        if (last < str.length) box.appendChild(document.createTextNode(str.slice(last)));
        return box;
      },
    };
    return h;
  }
  const item = x => (typeof x === 'string' ? { text: x } : x);
  function frame(root, h) { const b = h.el('div', 'series-content'); root.appendChild(b); return b; }
  function heading(box, c, api, h) {
    if (!c.heading) return;
    const u = h.el('div', 'heading'); u.appendChild(h.text(c.heading)); box.appendChild(u);
    h.show(u, api.time(c.at_heading));
  }

  M.kind('title', (root, c, api) => {
    const h = helpers(api), box = frame(root, h);
    const t0 = api.visible + 0.2, alreadyThere = api.visible - 1;   // kicker (otherwise title) stands from frame 0: the first frame is the poster frame
    if (c.kicker) { const k = h.el('div', 'kicker accent', esc(c.kicker)); box.appendChild(k); h.show(k, api.time(c.at_kicker, alreadyThere)); }
    const tT = api.time(c.at, c.kicker ? t0 + 0.35 : alreadyThere);
    const t1 = h.el('h1'); t1.appendChild(h.text(c.title || window.FILM.script.title, tT)); box.appendChild(t1);
    h.show(t1, tT);
    if (c.subtitle) { const u = h.el('div', 'subtitle'); u.appendChild(h.text(c.subtitle)); box.appendChild(u); h.show(u, api.time(c.at_subtitle, t0 + 0.9)); }
  });

  M.kind('statement', (root, c, api) => {
    const h = helpers(api), box = frame(root, h);
    if (c.kicker) { const k = h.el('div', 'kicker', esc(c.kicker)); box.appendChild(k); h.show(k, api.time(c.at_kicker)); }
    const t = api.time(c.at);
    const s = h.el('div', 'sentence'); s.appendChild(h.text(c.sentence, t)); box.appendChild(s); h.show(s, t);
  });

  M.kind('term', (root, c, api) => {
    const h = helpers(api), box = frame(root, h), at = c.at || {};
    const k = h.el('div', 'kicker accent', esc(c.kicker || label('term')));
    const w = h.el('div', 'word', esc(c.term));
    box.append(k, w); h.show(k, api.time(at.term)); h.show(w, api.time(at.term));
    if (c.definition) { const tD = api.time(at.definition, api.time(at.term) + 0.6); const d = h.el('div', 'def'); d.appendChild(h.text(c.definition, tD)); box.appendChild(d); h.show(d, tD); }
    if (c.example) {
      const tB = api.time(at.example, api.time(at.term) + 1.2);
      const b = h.el('div', 'card example'); b.append(h.el('div', 'lbl', esc(c.example_label || label('example'))));
      const tx = h.el('div', 'txt'); tx.appendChild(h.text(c.example, tB)); b.appendChild(tx);
      box.appendChild(b); h.show(b, tB);
    }
  });

  M.kind('comparison', (root, c, api) => {
    const h = helpers(api), box = frame(root, h);
    heading(box, c, api, h);
    const cols = h.el('div', 'columns'); box.appendChild(cols);
    for (const [side, dflt] of [['left', 'muted'], ['right', 'accent']]) {
      const s = c[side] || {}, st = s.style || dflt;
      if (!STYLE[st]) throw new Error(`style "${st}" does not exist (only accent or muted)`);
      const col = h.el('div', 'column ' + st), tk = api.time(s.at);
      const k = h.el('div', 'head'); k.appendChild(h.text(s.head || '', tk)); col.appendChild(k);
      const ul = h.el('ul'); col.appendChild(ul); cols.appendChild(col);
      h.show(col, tk);
      (s.items || []).forEach((x, i) => {
        x = item(x); const ti = api.time(x.at, tk + 0.5 + 0.4 * i);
        const li = h.el('li'); li.appendChild(h.text(x.text, ti)); ul.appendChild(li); h.show(li, ti);
      });
    }
  });

  M.kind('text_example', (root, c, api) => {
    const h = helpers(api), box = frame(root, h);
    heading(box, c, api, h);
    const row = h.el('div', 'row'); box.appendChild(row);
    const marks = (c.marks || []).map(item);
    const withNote = marks.some(m => m.kind === 'note') && !c.after;
    function block(text, source, cls, tShow, mk) {
      const b = h.el('div', cls); if (source) b.appendChild(h.el('div', 'source', esc(source)));
      const z = h.el('div', 'quote');
      const rs = [];
      for (const m of mk) {
        let from = 0, idx = -1;
        for (let k = 0; k < (m.nth || 1); k++) { idx = text.indexOf(m.word, from); if (idx < 0) break; from = idx + m.word.length; }
        if (idx < 0) throw new Error(`Mark "${m.word}" not found in the text`);
        rs.push({ a: idx, b: idx + m.word.length, m });
      }
      rs.sort((x, y) => x.a - y.a);
      let last = 0;
      rs.forEach(r => {
        if (r.a < last) throw new Error(`Marks overlap: "${r.m.word}"`);
        if (r.a > last) z.appendChild(document.createTextNode(text.slice(last, r.a)));
        const kind = r.m.kind || 'highlight', t = api.time(r.m.at, tShow + 0.8);
        let wi = 0, s = null;
        text.slice(r.a, r.b).split(/(\s+)/).forEach(w => {        // one span per word: strokes stay on the line when wrapping
          if (!w) return;
          if (/^\s+$/.test(w)) { z.appendChild(document.createTextNode(w)); return; }
          s = h.el('span', kind === 'strike' ? 'st' : kind === 'note' ? 'ul' : 'hl', esc(w));
          const tw = t + 0.12 * wi++;
          if (kind === 'strike') h.strike(s, tw); else if (kind === 'note') h.underline(s, tw, r.m.style); else h.highlight(s, tw, r.m.style);
          z.appendChild(s);
        });
        r.el = s; r.t = t; last = r.b;
      });
      if (last < text.length) z.appendChild(document.createTextNode(text.slice(last)));
      b.appendChild(z);
      return { b, z, rs };
    }
    const tV = api.time(c.at);
    const before = block(c.text, c.source, 'before', tV, marks);
    row.appendChild(before.b); h.show(before.b, tV);
    if (c.after) {
      const n = item(c.after);
      before.b.style.flex = '1 1 0'; before.z.style.fontSize = '50px'; before.b.classList.add('with-after');
      if (!c.source) before.b.insertBefore(h.el('div', 'source', label('before')), before.z);
      const tN = api.time(n.at, tV + 2);
      const na = block(n.text, n.source || label('after'), 'after', tN, (n.marks || []).map(item));
      na.b.style.flex = '1 1 0'; na.z.style.fontSize = '50px';
      row.appendChild(na.b); h.show(na.b, tN);
    } else {
      before.b.style.width = withNote ? '1080px' : '1400px';
    }
    if (withNote) {
      api.afterLayout(() => {          // place margin notes after layout (fonts are loaded, deterministic)
        const rr = row.getBoundingClientRect(), zr = before.z.getBoundingClientRect();
        let minY = -1e9;
        before.rs.filter(r => r.m.kind === 'note').forEach(r => {
          const wr = r.el.getBoundingClientRect();
          const n = h.el('div', 'margin-note'); n.appendChild(h.text(r.m.note || '', r.t));
          n.style.color = rgb(style(r.m.style).fg); row.appendChild(n);
          const y = Math.max(wr.top - rr.top - 4, minY);
          n.style.left = (zr.right - rr.left + 60) + 'px'; n.style.top = y + 'px';
          minY = y + n.getBoundingClientRect().height + 24;
          const st = h.el('div', 'leader'); st.style.background = rgb(style(r.m.style).line);
          const x0 = wr.right - rr.left + 10, x1 = zr.right - rr.left + 48, yy = wr.bottom - rr.top - 6;
          st.style.left = x0 + 'px'; st.style.top = yy + 'px'; st.style.width = (x1 - x0) + 'px';
          row.appendChild(st);
          h.show(n, r.t + 0.15);
          api.everyFrame(t => { const p = M.progress(t, r.t, DURATION.underline, 'travel'); st.style.transform = `scaleX(${p.toFixed(4)})`; st.style.opacity = (0.8 * (p > 0 ? 1 : 0)).toString(); return p.toFixed(3); });
        });
      });
    }
  });

  M.kind('list', (root, c, api) => {
    const h = helpers(api), box = frame(root, h);
    heading(box, c, api, h);
    const numbered = c.numbered !== false;
    const ol = h.el(numbered ? 'ol' : 'ul'); box.appendChild(ol);
    (c.points || []).forEach((x, i) => {
      x = item(x); const t = api.time(x.at, api.visible + 0.4 + 0.6 * i);
      const li = h.el('li'); li.appendChild(numbered ? h.el('span', 'num', String(i + 1)) : h.el('span', 'dot'));
      li.appendChild(h.text(x.text, t)); ol.appendChild(li); h.show(li, t);
    });
  });

  M.kind('rule_of_thumb', (root, c, api) => {
    const h = helpers(api), box = frame(root, h);
    const k = h.el('div', 'kicker accent', esc(c.kicker || label('rule')));
    const t = api.time(c.at);
    const card = h.el('div', 'card'); const r = h.el('div', 'rule'); r.appendChild(h.text(c.rule, t)); card.appendChild(r);
    if (c.extra) { const z = h.el('div', 'extra'); z.appendChild(h.text(c.extra)); card.appendChild(z); h.show(z, api.time(c.at_extra, t + 1.0)); }
    box.append(k, card); h.show(k, api.time(c.at_kicker)); h.show(card, t);
  });

  M.kind('credits', (root, c, api) => {
    const h = helpers(api), box = frame(root, h);
    let t = api.visible + 0.2;
    (c.lines || []).forEach(z => { const e = h.el('div', 'line'); e.appendChild(h.text(z)); box.appendChild(e); h.show(e, t); t += 0.3; });
    if (c.sources && c.sources.length) {
      const q = h.el('div', 'sources'); q.appendChild(h.el('div', '', label('sources')));
      c.sources.forEach(x => q.appendChild(h.el('div', '', esc(x))));
      box.appendChild(q); h.show(q, t); t += 0.3;
    }
    if (c.voice) { const s = h.el('div', 'voice', esc(c.voice)); box.appendChild(s); h.show(s, t); }   // notice line only on request
  });

  // optional header above all scenes except title and credits (frame layer, does not count as content)
  const sc = window.FILM.script.series;
  if (sc && typeof sc === 'object' && sc.header) {
    M.layer('over', (root, api) => {
      const k = api.el('div', 'series-header', sc.header); root.appendChild(k);
      const windows = M.scenes().filter(s => !['title', 'credits'].includes(s.kind)).map(s => [s.from, s.to]);
      api.everyFrame(t => { const on = windows.some(([a, b]) => t >= a && t < b); k.style.opacity = on ? '0.75' : '0'; return on ? 1 : 0; });
    }, { frame: true });
  }
})();
