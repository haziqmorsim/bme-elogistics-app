/* BoilerMech 1D20 — what the lists of Quote Data share (Quote records, Lorry Quotes, Price Requests), so that they look and
   work alike however many quotations, routes and suppliers there are:
   · views / ways / states / field / pager   the switches, the filters and the pages of a list
   · tiles                                   what a route has a price for, side by side, one of them chosen (1D22)
   · where(from, to, places, said)           Import, Export or Domestic, and the country (in Malaysia the state) of a route
   · route(from, to, end)                    a route in words: the end that differs stands out, the factory steps back
   · fit(el)                                 how wide the page is where it stands (the side menu open or not)
   · pages(id, o)                            a route, a supplier or a quotation opened from a list is a page of its own:
                                             the browser's Back button goes back to the list, F5 opens the same page again
   Styles: quote_data_ui.css (.ql). The functions that make words and HTML run in Node too (test_v1d20.js). */
(function () {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const count = (n, one, many) => `${n} ${n === 1 ? one : many || one + 's'}`;

  /* ── a route: which way it goes and what it is for ── */
  const MY = 'Malaysia', HOME = 'BOILERMECHSUBANG';
  const isHome = v => { const T = window.BMQuoteData; return !!(T && T.placeKey && T.placeKey(v) === HOME); };
  /** how far a Malaysian place is from the factory, for the routes inside Malaysia: across the sea, another state, next door */
  const far = p => !p[0] ? 1.5 : /^(Sarawak|Sabah|Labuan)$/.test(p[1] || '') ? 3 : /^(Selangor|Kuala Lumpur|Putrajaya)$/.test(p[1] || '') ? 1 : 2;
  /** {way: Import | Export | Domestic | Abroad | '', place: a country or a Malaysian state, end: 'o' | 'd' the end it is for} */
  function where(o, d, places, said) {
    const at = v => (places && places[String(v || '').trim()]) || [], a = at(o), b = at(d);
    let way = !a[0] || !b[0] ? '' : a[0] === MY ? (b[0] === MY ? 'Domestic' : 'Export') : b[0] === MY ? 'Import' : 'Abroad';
    if (!way) way = /^(Import|Export|Domestic)$/.test(said || '') ? said : a[0] && a[0] !== MY ? 'Import' : b[0] && b[0] !== MY ? 'Export' : '';
    const end = way === 'Import' ? 'o' : way === 'Export' || way === 'Abroad' ? 'd' : isHome(o) ? 'd' : isHome(d) ? 'o' : far(a) > far(b) ? 'o' : 'd', p = end === 'o' ? a : b;
    return { way, end, place: way === 'Domestic' || p[0] === MY ? p[1] || (p[0] ? MY : '') : p[0] || '' };
  }
  const WAYS = ['Export', 'Import', 'Domestic', 'Abroad', ''];
  /** the heading of the routes that belong together: "Import from China", "Domestic, Sarawak" */
  const heading = (way, place) => way === 'Import' ? (place ? 'Import from ' + place : 'Import') : way === 'Export' ? (place ? 'Export to ' + place : 'Export')
    : way === 'Domestic' ? (place && place !== MY ? 'Domestic, ' + place : 'Domestic') : way === 'Abroad' ? (place ? 'Between other countries, to ' + place : 'Between other countries') : 'Other routes';
  /** a long list of routes under headings: a country or a state with several routes has a heading of its own, the ones with a
   *  single route go together after them. of(row) → {way, place}. bare(row, name): the name without the state it stands under */
  function sections(rows, of) {
    const n = new Map(), full = v => heading(of(v).way, of(v).place), add = h => n.set(h, (n.get(h) || 0) + 1); rows.forEach(v => add(full(v)));
    const own = v => n.get(full(v)) > 1 || !of(v).way, head = v => own(v) ? full(v) : heading(of(v).way, of(v).way === 'Domestic' ? 'other states' : 'other countries');
    const at = new Map(rows.map((v, i) => [v, WAYS.indexOf(of(v).way) * 1e6 + (own(v) ? 0 : 5e5) + i])), single = rows.filter(v => !own(v)); single.forEach(v => add(head(v)));
    return { rows: rows.slice().sort((a, b) => at.get(a) - at.get(b)), head, many: h => n.get(h), bare: (v, name) => { const p = of(v).place; return own(v) && p && name.endsWith(', ' + p) ? name.slice(0, -p.length - 2) : name; } };
  }
  /** "Shanghai → Boilermech, Subang": the end the route is for in ink, the other one steps back */
  const route = (o, d, end) => `<span class="ql-rt"><span class="${end === 'd' ? 'h' : 'k'}">${esc(o)}</span> <i aria-hidden="true">→</i><span class="ql-sr"> to </span> <span class="${end === 'o' ? 'h' : 'k'}">${esc(d)}</span></span>`;

  /* ── the parts of a list ── */
  /** the ways of looking at the list: Routes | Suppliers | All quotations. items: [[key, words, how many]] */
  const views = (items, cur, attr, label) => `<div class="ql-views${items.length > 4 ? ' many' : ''}" role="tablist" aria-label="${esc(label || 'Look at the list by')}">${items.map(([k, w, n]) =>
    `<button type="button" role="tab" ${attr}="${esc(k)}" aria-selected="${k === cur}">${esc(w)}${n == null ? '' : ` <b>${n}</b>`}</button>`).join('')}</div>`;
  /** a small switch (Export | Import | Domestic, Per trip | Per day …) */
  const seg = (items, cur, attr, label) => `<div class="ql-seg${items.length > 4 ? ' many' : ''}" role="group" aria-label="${esc(label)}">${items.map(([k, w, n]) =>
    `<button type="button" ${attr}="${esc(k)}" aria-pressed="${k === cur}">${esc(w)}${n == null ? '' : ` <b>${n}</b>`}</button>`).join('')}</div>`;
  /** 1D22 · what a route or a quotation has a price for (LCL, 20ft, 40HC …), side by side; the one chosen is shown below.
   *  items: [{key, name, v: its price, sub: words, tone: of the words, warn, off: nothing valid today}] */
  const tiles = (items, cur, attr, label) => `<div class="ql-tiles" role="tablist" aria-label="${esc(label)}">${items.map(t =>
    `<button type="button" role="tab" ${attr}="${esc(t.key)}" aria-selected="${t.key === cur}"${t.off ? ' class="off"' : ''}><b>${esc(t.name)}</b>${t.v ? `<span>${esc(t.v)}</span>` : ''}<small${t.tone ? ` class="t-${t.tone}"` : ''}>${esc(t.sub)}${t.warn ? `, <i class="t-soon">${esc(t.warn)}</i>` : ''}</small></button>`).join('')}</div>`;
  /** the states with how many there are of each: one click shows them. items: [[key, words, how many, tone, title]] */
  const states = (items, cur, attr) => `<div class="ql-states" role="group" aria-label="Status">${items.map(([k, w, n, tone, t]) =>
    `<button type="button" class="ql-state${tone ? ' t-' + tone : ''}" ${attr}="${esc(k)}" aria-pressed="${k === cur}"${t ? ` title="${esc(t)}"` : ''}>${esc(w)} <b>${n}</b></button>`).join('')}</div>`;
  /** a named select. options: [[value, words]] */
  const field = (label, attr, options, cur, cls) => `<label class="ql-f${cls ? ' ' + cls : ''}"><span>${esc(label)}</span><select ${attr} aria-label="${esc(label)}">${options.map(([v, w]) =>
    `<option value="${esc(v)}"${String(v) === String(cur) ? ' selected' : ''}>${esc(w)}</option>`).join('')}</select></label>`;
  /** a page of a list: {rows, at, from} — `at` is kept inside the pages there are */
  function pageOf(rows, at, per) { const last = Math.max(0, Math.ceil(rows.length / per) - 1), p = Math.max(0, Math.min(last, Number(at) || 0)); return { rows: rows.slice(p * per, p * per + per), at: p, from: p * per }; }
  /** "26 to 50 of 132 routes", Previous, the pages, Next (nothing when it is all on one page) */
  function pager(n, at, per, attr, one, many) {
    const last = Math.ceil(n / per) - 1; if (last < 1) return '';
    const show = last < 7 ? [...Array(last + 1).keys()] : [...new Set([0, at - 1, at, at + 1, last].filter(p => p >= 0 && p <= last))];
    const nums = show.map((p, i) => `${i && p - show[i - 1] > 1 ? '<i aria-hidden="true">…</i>' : ''}<button type="button" ${attr}="${p}"${p === at ? ' aria-current="page"' : ''} aria-label="Page ${p + 1}">${p + 1}</button>`).join('');
    return `<nav class="ql-pager" aria-label="Pages"><span><b>${at * per + 1} to ${Math.min(n, at * per + per)}</b> of ${count(n, one, many)}</span><div><button type="button" class="s" ${attr}="${at - 1}"${at ? '' : ' disabled'}>Previous</button><span class="nums">${nums}</span><button type="button" class="s" ${attr}="${at + 1}"${at < last ? '' : ' disabled'}>Next</button></div></nav>`;
  }
  /** the way back and where the page is: [[words, attributes]…], the last one is the page itself */
  const crumbs = (back, items) => `<nav class="ql-crumbs" aria-label="Where this is"><button type="button" class="ql-btn" ${back}>← Back</button><ol>${items.map(([w, a]) =>
    `<li>${a ? `<button type="button" ${a}>${w}</button>` : `<span aria-current="page">${w}</span>`}</li>`).join('')}</ol></nav>`;

  /* ── a page inside the page: the browser's own history ── */
  const MODS = {};
  /** o.show(state)  draws the page of a state {p: 'list' | 'route' | …, k, g}
   *  o.hold(go)     true when something typed would be lost: the page stays, go() leaves after all
   *  o.tab()        shows the tab the page is on (the Back button can come from another tab of Quote Data) */
  function pages(id, o) {
    MODS[id] = o; const H = window.history || {}, now = () => { const s = H.state; return s && s.qd === id ? s : null; };
    const step = () => { const s = H.state; return s && s.bmv ? { bmv: s.bmv, bmn: s.bmn } : {}; };   // 1D21: the step of the whole page (bm_back.js) stays on it
    const put = (how, s) => { try { H[how]({ ...s, ...step() }, '', window.location.href); o.last = s; } catch (_) { /* a browser that does not allow it: the page works without */ } };
    o.last = now();
    return { now,
      /** the page of `s` is opened from the one shown now (which is found again where it was scrolled to) */
      open(s) { const c = now() || { qd: id, n: 0, p: 'list' }; put('replaceState', { ...c, y: Math.round(window.scrollY || 0) }); put('pushState', { ...s, qd: id, n: (c.n || 0) + 1 }); },
      /** the same page changed (another cargo of the route) */
      swap(s) { const c = now() || { n: 0 }; put('replaceState', { ...s, qd: id, n: c.n || 0 }); },
      /** one page back; `none` when nothing was opened before it */
      back(none) { const c = now(); if (c && c.n > 0) { H.back(); return; } none(); } };
  }
  if (window.addEventListener) window.addEventListener('popstate', e => {
    const s = e.state, m = s && s.qd && MODS[s.qd]; if (!m) return;
    // something typed and not saved: the page stays as it is, and asks; "Leave" goes back after all
    if (!m.free && m.hold && m.hold(() => { m.free = true; window.history.back(); })) { try { window.history.pushState(m.last || { qd: s.qd, p: 'list', n: (s.n || 0) + 1 }, '', window.location.href); } catch (_) { /* the page stays all the same */ } return; }
    m.free = false; m.last = s; if (m.tab) m.tab(); m.show(s);
    const put = () => window.scrollTo(0, s.y || 0); put(); if (window.requestAnimationFrame) window.requestAnimationFrame(put);
  });

  /* ── prices over time (1C87, for Lorry Quotes too since 1D20): a line a supplier, as long as its price holds; a dot where a
     price starts, its price at the end of the line. A supplier's earlier quotations stay on it ── */
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  /** ser: [{name, col: a colour or the name of a CSS variable, cur: the price of today, pts: [{d, until, v, id, no, ref, was, st}]}], a day
   *  as a number of days. o: {today, rm(v), day(n), open: the attribute that opens a quotation, wide: over the whole page}. → {legend, plot, earlier}
   *  The chart is drawn as wide as the place it stands in (plots(host) after each render), so that its words keep their size. */
  const PLOTS = new Map(); let plotNo = 0;
  function prices(ser, o) {
    const id = ++plotNo; PLOTS.set(id, W => plotSvg(ser, o, W)); PLOTS.delete(id - 8);
    const t = o.today, day = o.day, rm = o.rm, C = x => String(x.col).startsWith('--') ? `var(${x.col})` : x.col;
    const earlier = ser.reduce((n, x) => n + x.pts.filter(p => p.was || p.st === 'expired').length, 0);
    const legend = `<div class="qr-ph-legend">${ser.map(x => { const lp = x.pts[x.pts.length - 1], fp = x.pts[0], ch = x.pts.length > 1 ? lp.v - fp.v : null;
      return `<span style="--c:${C(x)}"><i></i><b>${esc(x.name)}</b> ${rm(x.cur != null ? x.cur : lp.v)}${ch != null && Math.abs(ch) >= .005 ? `<small class="${ch > 0 ? 'up' : 'down'}">${ch > 0 ? '▲' : '▼'} ${rm(Math.abs(ch))} since ${day(fp.d).replace(/^\d+ /, '')}</small>` : ''}${x.cur == null && lp.until != null && lp.until < t ? `<small>ended ${day(lp.until)}</small>` : ''}</span>`; }).join('')}</div>`;
    return { legend, earlier, plot: `<div class="qr-ph-plot" data-ph="${id}">${plotSvg(ser, o, (window.innerWidth || 1200) < 640 ? 340 : o.wide ? 1180 : 640)}<div class="qr-ph-tip" hidden></div></div>` };
  }
  function plots(el) {
    if (el && el.querySelectorAll) el.querySelectorAll('.qr-ph-plot[data-ph]').forEach(p => { const w = Math.min(1600, p.clientWidth), svg = p.querySelector('svg'), draw = PLOTS.get(+p.dataset.ph);
      if (w > 200 && svg && draw && Math.abs(w - svg.viewBox.baseVal.width) > 12) svg.outerHTML = draw(w); });
  }
  function plotSvg(ser, o, W) {
    const pts = ser.flatMap(x => x.pts), t = o.today, rm = o.rm, day = o.day, phone = W < 480, C = x => String(x.col).startsWith('--') ? `var(${x.col})` : x.col;
    const H = phone ? 240 : W > 900 ? 300 : 250, R = phone ? 58 : 74, T = 14, B = 26; let L = phone ? 58 : 62;
    let x0 = Math.min(...pts.map(p => p.d), t - 60), x1 = Math.max(t + 20, ...pts.map(p => p.d + 20), ...ser.map(x => { const p = x.pts[x.pts.length - 1]; return p.until != null ? Math.min(p.until, t + 400) : t + 20; }));
    const a = new Date(x0 * 864e5); a.setUTCDate(1); x0 = Math.round(a.getTime() / 864e5);
    const bb = new Date(x1 * 864e5); bb.setUTCMonth(bb.getUTCMonth() + 1, 1); x1 = Math.round(bb.getTime() / 864e5);
    const vs = pts.map(p => p.v); let y0 = Math.min(...vs), y1 = Math.max(...vs); const pad = Math.max((y1 - y0) * .18, y1 * (y1 - y0 < y1 * .004 ? .06 : .004), 1);   // 1D19: prices that differ by little are still told apart
    y0 = Math.max(0, y0 - pad); y1 += pad;
    const st = Math.pow(10, Math.floor(Math.log10((y1 - y0) / 4))), stp = [1, 2, 2.5, 5, 10].map(k => k * st).find(k => (y1 - y0) / k <= 5) || st * 10;
    y0 = Math.floor(y0 / stp) * stp; y1 = Math.ceil(y1 / stp) * stp;
    const X = d => L + (d - x0) / (x1 - x0) * (W - L - R), Y = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
    const kfmt = v => stp >= 1e5 && v >= 1e6 ? +(v / 1e6).toFixed(2) + 'M' : stp >= 1e3 && v >= 1e3 ? +(v / 1e3).toFixed(2) + 'k' : Number(v).toLocaleString('en-MY', { maximumFractionDigits: 0 });
    for (let v = y0; v <= y1 + stp / 2; v += stp) L = Math.max(L, Math.ceil(26 + kfmt(v).length * (phone ? 6.4 : 5.6)));
    let grid = ''; for (let v = y0; v <= y1 + stp / 2; v += stp) grid += `<line x1="${L}" x2="${W - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" class="g"/><text x="${L - 6}" y="${(Y(v) + 4).toFixed(1)}" class="yl">RM ${kfmt(v)}</text>`;
    const months = (x1 - x0) / 30.4, room = Math.max(2, Math.floor((W - L - R) / 52)), every = [1, 2, 3, 6].find(k => months / k <= room) || 12;
    for (const m = new Date(x0 * 864e5); m.getTime() / 864e5 <= x1; m.setUTCMonth(m.getUTCMonth() + every)) { const d = Math.round(m.getTime() / 864e5); if (d < x0 || d > x1 - 5) continue;
      grid += `<text x="${X(d).toFixed(1)}" y="${H - 8}" class="xl">${MON[m.getUTCMonth()]}${m.getUTCMonth() < every || d === x0 ? ' ' + String(m.getUTCFullYear()).slice(2) : ''}</text>`; }
    grid += `<line x1="${X(t).toFixed(1)}" x2="${X(t).toFixed(1)}" y1="${T - 4}" y2="${H - B}" class="now"/><text x="${(X(t) + 4).toFixed(1)}" y="${T + 6}" class="nowl">today</text>`;
    // 1C87: a dot where each price starts and one where the line ends (its valid-until date, or an arrow when the quotation
    // has no end date); the latest price written at the end of its line; a line that has ended is drawn fainter
    const labs = [];
    const lines = ser.map(x => { const P = x.pts; let dd = '';
      const lp = P[P.length - 1], open = lp.until == null, endD = Math.max(lp.d + 1, open ? t + 20 : Math.min(lp.until, t + 400)), ended = !open && lp.until < t;
      P.forEach((p, i) => { const end = i < P.length - 1 ? P[i + 1].d : endD;
        dd += `${i ? 'L' : 'M'}${X(p.d).toFixed(1)},${Y(p.v).toFixed(1)}H${X(Math.max(end, p.d)).toFixed(1)}`; });
      const dots = P.map(p => { const tip = `${x.name} · ${p.no}${p.ref ? ' · ' + p.ref : ''}|${rm(p.v)}|${p.was ? 'Earlier quotation from ' + day(p.d) + (p.until != null ? ' to ' + day(p.until) : '') : 'From ' + day(p.d) + (p.until != null ? ' to ' + day(p.until) : ' · no end date')}`;
        return `<g class="dot${p.was ? ' was' : ''}" data-qph="${esc(tip)}" ${o.open}="${esc(p.id)}"><circle cx="${X(p.d).toFixed(1)}" cy="${Y(p.v).toFixed(1)}" r="11" class="hit"/><circle cx="${X(p.d).toFixed(1)}" cy="${Y(p.v).toFixed(1)}" r="4.5"/></g>`; }).join('');
      const ex = X(endD), ey = Y(lp.v);
      const etip = `${x.name} · ${lp.no}|${rm(lp.v)}|${open ? 'No end date written' : (ended ? 'Ended ' : 'Valid until ') + day(lp.until)}`;
      const endMark = open ? `<path d="M${(ex - 1).toFixed(1)},${(ey - 5).toFixed(1)}L${(ex + 5).toFixed(1)},${ey.toFixed(1)}L${(ex - 1).toFixed(1)},${(ey + 5).toFixed(1)}" class="arr"/>`
        : `<circle cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="3.6" class="endc"/>`;
      labs.push({ x: ex, y: ey, t: rm(lp.v).replace('.00', ''), col: x.col, ended });
      return `<g class="ser${ended ? ' ended' : ''}" style="--c:${C(x)}"><path d="${dd}" class="ln"/><g class="dot end" data-qph="${esc(etip)}" ${o.open}="${esc(lp.id)}"><circle cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="10" class="hit"/>${endMark}</g>${dots}</g>`; }).join('');
    // the end labels: on the lines still running (on all when every line has ended), inside the plot; one that would touch
    // another is moved up or down (1D19: only then, with a thin line back to its end)
    if (labs.some(l => !l.ended)) for (let i = labs.length - 1; i >= 0; i--) if (labs[i].ended) labs.splice(i, 1);
    labs.sort((a, b) => a.y - b.y); const put = [];
    const lbl = labs.map(l => { const w = l.t.length * (phone ? 6.9 : 6.4), right = l.x + 8 + w < W - 2, a0 = right ? l.x + 8 : l.x - 4 - w, own = Math.min(H - B - 2, Math.max(T + 8, right ? l.y + 4 : l.y - 7));
      const ty = [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6].map(k => own + k * 13).find(y => y >= T + 8 && y <= H - B - 2 && !put.some(q => q.a < a0 + w + 4 && q.a + q.w > a0 - 4 && Math.abs(q.y - y) < 12.5)) ?? own;
      put.push({ a: a0, w, y: ty });
      return `${Math.abs(ty - own) > 3 ? `<path d="M${l.x.toFixed(1)},${l.y.toFixed(1)}L${(right ? a0 - 2 : a0 + w + 2).toFixed(1)},${(ty - 4).toFixed(1)}" class="lead" style="--c:${C(l)}"/>` : ''}<text x="${(right ? l.x + 8 : l.x - 4).toFixed(1)}" y="${ty.toFixed(1)}" class="endl${l.ended ? ' ended' : ''}${right ? '' : ' left'}" style="--c:${C(l)}">${esc(l.t)}</text>`; }).join('');
    return `<svg viewBox="0 0 ${W} ${H}"${phone ? ' class="sm"' : ''} role="img" aria-label="Price history of the quotations">${grid}${lines}${lbl}</svg>`;
  }
  /** point at a dot of the chart for its price */
  function tips(host) {
    host.addEventListener('mouseover', e => { const d = e.target.closest && e.target.closest('[data-qph]'); const plot = d && d.closest('.qr-ph-plot'); if (!plot) return;
      const tip = plot.querySelector('.qr-ph-tip'); const [a, b, c] = d.getAttribute('data-qph').split('|');
      tip.innerHTML = `<span>${esc(a)}</span><b>${esc(b)}</b><small>${esc(c || '')}</small>`; tip.hidden = false;
      const r = plot.getBoundingClientRect(), q = d.getBoundingClientRect(), x = q.left + q.width / 2 - r.left, y = q.top - r.top;
      tip.style.left = Math.max(4, Math.min(r.width - tip.offsetWidth - 4, x - tip.offsetWidth / 2)) + 'px'; tip.style.top = (y - tip.offsetHeight - 6 < 0 ? y + q.height + 6 : y - tip.offsetHeight - 6) + 'px'; });
    host.addEventListener('mouseout', e => { const d = e.target.closest && e.target.closest('[data-qph]'); if (!d) return; const pl = d.closest('.qr-ph-plot'); const tip = pl && pl.querySelector('.qr-ph-tip'); if (tip) tip.hidden = true; });
  }

  /** how wide the page is where it stands (the side menu may be open): data-w l, m or s, for quote_data_ui.css */
  function fit(el, watch, after) {
    const put = () => { const w = el.clientWidth; if (!w) return; const k = w < 660 ? 's' : w < 1080 ? 'm' : 'l'; if (el.dataset.w !== k) el.dataset.w = k; el.classList.toggle('ql-narrow', w < 860); plots(el); if (after) after(); };
    put(); if (watch && window.ResizeObserver) new window.ResizeObserver(put).observe(el);
  }
  /** the field that finds a route: a few letters, ↓, Enter (bm_pick.js). items: [{v, sub, k, id}] */
  function pick(input, items, take) { if (input && window.BMPick) window.BMPick.attach(input, { free: true, items: t => window.BMPick.rank(t, items, 40), pick: (v, x) => { input.blur(); take(x); } }); }

  window.BMQuoteUI = { esc, count, isHome, where, WAYS, heading, sections, route, views, seg, tiles, states, field, pageOf, pager, crumbs, pages, pick, fit, prices, plots, tips };
})();
