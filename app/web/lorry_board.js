/* BoilerMech 1D47 (asked) · the lorry prices of a job by road, side by side: a line for each lorry (1T, 3T, 5T, 10T, 40ft, low loader …), a column for each haulier. The
   lorries ticked are the fees of the job, each on a row of its own with every haulier's price for it; "20T, 40ft" of one and "40 ft, below 22T" of the other are one row.

     BMLorryBoard.build(list, H)             {rows: [{k, name, cells: {haulier: the price}}], sups, extra} of [{r: a quotation, one trip, say}], the newest paper first in a cell
     BMLorryBoard.html(B, on, H)             the table; on: {lorries: Map(k → how many), off: Set(hauliers left out)}
     BMLorryBoard.total(B, on, key, trips)   what the lorries ticked come to at one haulier: {sum, sst, missing}
     BMLorryBoard.chosen(B, on, ctx)         the rows and the prices for the job, as BMJobLorryPick.chosen gives them */
(function (root) {
  'use strict';
  const LQ = () => root.BMLocalQuotes, num = v => { const x = parseFloat(v); return isFinite(x) ? x : 0; }, words = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim(), cent = v => Math.round(v * 100) / 100;
  const foreign = l => l.currency && l.currency !== 'MYR' ? l.currency : '', ringgit = l => foreign(l) ? num(l.fx) : 1;
  const age = r => (String(r.quoteDate || '') || String(r.createdAt || '')) + '|' + String(r.createdAt || '');
  /** H.normSup(name): one haulier under two spellings. H.max: how many hauliers a job can have */
  function build(list, H) {
    const Q = LQ(), B = { rows: [], sups: [], extra: [] }; if (!Q || !list || !list.length) return B;
    const at = new Map(list.map(x => [x.r, x])), W = Q.rows(list.map(x => x.r)).filter(w => w.load || w.rate), rows = new Map(), sups = new Map(), extra = new Map(); if (!W.length) return B;
    for (const w of W) {
      const key = H.normSup(w.x.supplier), k = w.load || 'LORRY', from = at.get(w.x) || {}; if (!key) continue;
      if (!sups.has(key)) sups.set(key, { key, name: words(w.x.supplier), papers: [], n: 0 }); if (!rows.has(k)) rows.set(k, { k, name: w.load ? Q.title(w) : 'Lorry, size not written', at: w.load ? Q.loadAt(w) : 9999, w, cells: {} });
      const c = { w, r: w.x, l: w.l, rate: cent(w.rate * ringgit(w.l)), said: words(w.l.type), sst: w.sst, plus: w.plus, say: from.say || '' }, cells = rows.get(k).cells, had = cells[key];
      if (!had) cells[key] = { ...c, more: [] }; else if (c.rate > 0 && (!(had.rate > 0) || age(c.r) > age(had.r))) cells[key] = { ...c, more: [...had.more, had] }; else had.more.push(c);
    }
    B.rows = [...rows.values()].sort((a, b) => a.at - b.at); for (const r of B.rows) if (r.w.load) r.name = Q.title(r.w, Object.values(r.cells).map(c => c.w));
    for (const row of B.rows) {
      const L = Object.entries(row.cells).filter(([, c]) => c.rate > 0), unit = new Set(L.map(([, c]) => String(c.l.uom || 'TRIP').toUpperCase())); if (L.length > 1 && unit.size === 1) { const lo = Math.min(...L.map(([, c]) => c.rate)); if (L.some(([, c]) => c.rate - lo > .004)) row.low = lo; }
      for (const [key, c] of Object.entries(row.cells)) { const s = sups.get(key); if (c.rate > 0) s.n++; if (!s.papers.some(p => p.r === c.r)) s.papers.push({ r: c.r, say: c.say }); for (const e of c.w.extra) { if (!extra.has(key)) extra.set(key, new Map()); extra.get(key).set(words(e.type).toLowerCase() + num(e.rate), e); } }
    }
    B.sups = [...sups.values()].filter(s => s.papers.length).sort((a, b) => b.n - a.n || a.name.localeCompare(b.name)); B.extra = B.sups.filter(s => extra.has(s.key)).map(s => ({ s, L: [...extra.get(s.key).values()] })); return B;
  }
  const taking = (B, on) => B.rows.filter(r => on.lorries.has(r.k)), able = (B, on, s) => { const T = taking(B, on); return !T.length || T.some(r => (r.cells[s.key] || {}).rate > 0); }, going = (B, on) => B.sups.filter(s => !on.off.has(s.key) && able(B, on, s));
  /** the hauliers of the job; more than it can have: those with a price for every lorry ticked and the lowest total */
  function using(B, on, max) {
    const A = going(B, on), m = max || 6; if (A.length <= m || !taking(B, on).length) return A.slice(0, m);
    const best = new Set(A.map(s => ({ s, t: total(B, on, s.key, 1) })).sort((a, b) => a.t.missing.length - b.t.missing.length || a.t.all - b.t.all).slice(0, m).map(x => x.s)); return A.filter(s => best.has(s));
  }
  const qtyOf = (c, n, trips) => /^(TRIP|LOT|SET|UNIT|SHPT|)$/.test(String(c.l.uom || '').toUpperCase()) ? n * (trips || 1) : n;
  /** the fees a haulier always charges beside the lorry ("Tailgate RM 80"): once a trip */
  function always(B, on, key) { const M = new Map(); for (const r of taking(B, on)) { const c = r.cells[key]; if (c && c.rate > 0) for (const l of c.plus) M.set(words(l.type).toLowerCase(), { l, c }); } return [...M.values()]; }
  const T1 = (B, on, key) => taking(B, on).some(r => (r.cells[key] || {}).rate > 0);
  function total(B, on, key, trips) {
    let sum = 0, sst = 0; const missing = [];
    for (const r of taking(B, on)) { const c = r.cells[key]; if (!c || !(c.rate > 0)) { missing.push(r.name); continue; } const a = c.rate * qtyOf(c, on.lorries.get(r.k) || 1, trips); sum += a; sst += a * (c.sst || 0) / 100; }
    for (const { l, c } of always(B, on, key)) { const a = num(l.rate) * ringgit(l) * (trips || 1); sum += a; sst += l.sst ? a * num(c.r.sstPercent) / 100 : 0; }
    if (T1(B, on, key)) for (const [k, n] of viaOf(on)) { const f = stop(B, on, key, k); if (!f) { missing.push(VS().WORD[k].toLowerCase()); continue; } const a = num(f.l.rate) * ringgit(f.l) * n * (trips || 1); sum += a; sst += f.l.sst ? a * num(f.c.r.sstPercent) / 100 : 0; }
    return { sum: cent(sum), sst: cent(sst), all: cent(sum + sst), missing };
  }
  /** 1D55 (asked) · the stops on the way (on.via: {pick, drop}): what each haulier asks for one, by the lorry ticked (the dearest when several lorries are) */
  const VS = () => root.BMJobStops, viaOf = on => ['pick', 'drop'].map(k => [k, (on.via || {})[k] || 0]).filter(([, n]) => n > 0);
  function stop(B, on, key, kind) { let best = null; for (const r of taking(B, on)) { const c = r.cells[key]; if (!c || !(c.rate > 0)) continue; const l = VS() && VS().fee(c.w.extra, kind); if (l && (!best || num(l.rate) * ringgit(l) > num(best.l.rate) * ringgit(best.l))) best = { l, c }; } return best && num(best.l.rate) * ringgit(best.l) > 0 ? best : null; }
  const UNIT = { TRIP: '', DAY: 'a day', HOUR: 'an hour', TON: 'a ton' };
  /** H: {esc, money, doc(r): the link to the paper, open: can a quotation be opened, trips, when(r): how long it is valid, title, sub, max, pick: false for a list to look at} */
  function html(B, on, H) {
    const { esc, money } = H, T = taking(B, on), use = new Set((T.length ? using(B, on, H.max) : going(B, on)).map(s => s.key)), pick = H.pick !== false, more = T.length ? going(B, on).length - use.size : 0, max = H.max || 6, N = B.sups.length, tot = new Map(B.sups.map(s => [s.key, total(B, on, s.key, H.trips)])), full = B.sups.filter(s => use.has(s.key) && !tot.get(s.key).missing.length), low = T.length && full.length > 1 ? Math.min(...full.map(s => tot.get(s.key).all)) : null, many = low != null && full.some(s => tot.get(s.key).all - low > .004);
    const head = s => `<th scope="col" class="${pick && !use.has(s.key) ? 'off' : ''}">${pick ? `<label><input type="checkbox" data-lb-sup="${esc(s.key)}"${use.has(s.key) ? ' checked' : ''}${able(B, on, s) ? '' : ' disabled title="No price for the lorry ticked"'} aria-label="Compare ${esc(s.name)}"><b lang="en">${esc(s.name)}</b></label>` : `<b lang="en">${esc(s.name)}</b>`}${s.papers.map(p => `<small>${H.open ? `<button type="button" class="lb-a" data-lb-open="${esc(p.r.id)}">${esc(p.r.recordNo || 'Open')}</button>` : esc(p.r.recordNo || '')}${H.doc && H.doc(p.r) ? ` ${H.doc(p.r)}` : ''}<i${H.ended && H.ended(p.r) ? ' class="end"' : ''}>${esc(H.when ? H.when(p.r) : '')}</i>${p.say ? `<i>${esc(p.say)}</i>` : ''}${H.act ? H.act(p.r) : ''}</small>`).join('')}</th>`;
    const cell = (r, s) => { const c = r.cells[s.key], n = `<span class="lb-who">${esc(s.name)}</span>`; if (!c) return `<td class="none">${n}<span>no price</span></td>`; if (!(c.rate > 0)) return `<td class="none">${n}<span>${foreign(c.l) ? `needs the ${esc(foreign(c.l))} rate` : 'to be advised'}</span></td>`; const lo = r.low != null && Math.abs(c.rate - r.low) < .005;
      return `<td class="${lo ? 'low' : ''}${pick && !use.has(s.key) ? ' off' : ''}">${n}<b>RM ${money(c.rate)}</b>${lo ? '<em>Lowest</em>' : ''}<small>${esc([c.said.replace(/^(?:transportation|transport)\b[\s,:-]*(?=\S)/i, ''), UNIT[String(c.l.uom || '').toUpperCase()] || ''].filter(Boolean).join(', '))}${s.papers.length > 1 ? ` <span class="nb">(${esc(c.r.recordNo || '')})</span>` : ''}</small></td>`; };
    const line = r => { const ok = on.lorries.has(r.k), n = on.lorries.get(r.k) || 1; return `<tr class="${ok ? 'on' : ''}"><th scope="row">${pick ? `<label><input type="checkbox" data-lb-lorry="${esc(r.k)}"${ok ? ' checked' : ''}>` : '<span class="lb-l">'}${LQ().drawing(r.w, Object.values(r.cells).map(c => c.w))}<b>${esc(r.name)}</b>${pick ? '</label>' : '</span>'}${ok && pick ? `<span class="lb-n" role="group" aria-label="How many ${esc(r.name)}"><button type="button" data-lb-n="${esc(r.k)}" data-d="-1" aria-label="One less"${n < 2 ? ' disabled' : ''}>\u2212</button><span>${n}</span><button type="button" data-lb-n="${esc(r.k)}" data-d="1" aria-label="One more">+</button></span>` : ''}</th>${B.sups.map(s => cell(r, s)).join('')}</tr>`; };
    // 1D58 (asked): what is ticked as a stop is seen here at once, with what each haulier asks for it
    const halt = ([k, n]) => `<tr class="on lb-stop"><th scope="row"><span class="lb-l"><b>${esc(VS().NAME[k])}</b></span>${n > 1 ? `<small>${n} stops</small>` : ''}</th>${B.sups.map(s => { const f = use.has(s.key) ? stop(B, on, s.key, k) : null, w = `<span class="lb-who">${esc(s.name)}</span>`; return f ? `<td>${w}<b>RM ${money(num(f.l.rate) * ringgit(f.l))}</b><small>${n > 1 ? 'a stop' : esc(words(f.l.type))}</small></td>` : `<td class="none">${w}<span>${use.has(s.key) ? 'no price' : 'not in this job'}</span></td>`; }).join('')}</tr>`;
    const sum = s => { const t = tot.get(s.key), n = `<span class="lb-who">${esc(s.name)}</span>`; if (!use.has(s.key)) return `<td class="none">${n}<span>not in this job</span></td>`; const lo = many && !t.missing.length && Math.abs(t.all - low) < .005; return `<td class="${lo ? 'low' : ''}">${n}<b>RM ${money(t.all)}</b>${lo ? '<em>Lowest</em>' : ''}<small>${t.sst ? `incl. SST RM ${money(t.sst)}` : 'no SST'}${t.missing.length ? `<i>no price for ${esc(t.missing.join(', '))}</i>` : ''}</small></td>`; };
    const plus = pick ? [...new Set(B.sups.filter(s => use.has(s.key)).flatMap(s => always(B, on, s.key).map(({ l }) => `${s.name}: ${words(l.type)} RM ${money(num(l.rate) * ringgit(l))}`)))] : [];
    return `<div class="lb${N > 9 ? ' lb-many' : N > 4 ? ' lb-dense' : ''}" style="--lb:${N}"><div class="lb-h"><b>${esc(H.title || 'Lorry prices')}</b>${H.sub ? `<span>${esc(H.sub)}</span>` : ''}${pick && B.rows.length > 1 ? `<button type="button" class="lb-a" data-lb-all="${T.length === B.rows.length ? 0 : 1}">${T.length === B.rows.length ? 'Untick all lorries' : 'Tick every lorry'}</button>` : ''}</div>
     ${H.note ? `<p class="lb-ask lb-end" role="status">${esc(H.note)}</p>` : ''}${pick && !T.length ? '<p class="lb-ask" role="status">Tick the lorry this job needs. Two lorries? Tick both: each gets a row of its own in the job.</p>' : more > 0 && pick ? `<p class="lb-ask" role="status">A job compares up to ${max} suppliers. The ${max} lowest are ticked. For another one, untick one of them first.</p>` : ''}
     <table class="lb-t"><thead><tr><th scope="col">Lorry</th>${B.sups.map(head).join('')}</tr></thead><tbody>${B.rows.map(line).join('')}${pick && T.length ? viaOf(on).map(halt).join('') : ''}</tbody>${pick && T.length ? `<tfoot><tr><th scope="row">This job<small>${esc(T.map(r => (on.lorries.get(r.k) > 1 ? on.lorries.get(r.k) + ' x ' : '') + r.name).join(' + '))}${viaOf(on).map(([k, n]) => ` + ${n > 1 ? n + ' x ' : ''}${VS().WORD[k].toLowerCase()}`).join('')}${H.trips > 1 ? `, ${H.trips} trips` : ''}</small></th>${B.sups.map(sum).join('')}</tr></tfoot>` : ''}</table>
     ${plus.length ? `<p class="lb-x"><b>Always charged</b> ${esc(plus.join('; '))}</p>` : ''}${B.extra.length ? `<p class="lb-x"><b>Only if needed</b> ${B.extra.map(({ s, L }) => `${esc(s.name)}: ${L.map(e => `${esc(words(e.type))} RM ${money(num(e.rate) * ringgit(e))}`).join(', ')}`).join('; ')}</p>` : ''}</div>`;
  }
  /** what the job is made of. ctx: {trips, max, today, uom(l): the unit of the job, quote(c): where the price came from} */
  function chosen(B, on, ctx) {
    const T = taking(B, on), S = using(B, on, ctx.max), types = T.map(r => ({ key: 'LB:' + r.k, label: r.k === 'LORRY' ? 'Lorry' : /^\d/.test(r.name) ? 'Lorry ' + r.name : r.name, kind: 'lorry', n: on.lorries.get(r.k) || 1, section: 'Lorry transport' })); for (const t of types) t.name = t.label;
    const more = new Map(), sups = S.map(s => {
      const cells = [], q = c => ({ src: 'qr', id: ctx.paper(c.r.id), ref: c.r.recordNo || 'Quote record', where: 'Quote records', validUntil: c.r.validUntil || '', state: c.r.state === 'Expired' ? 'expired' : 'valid', route: `${words(c.r.origin)} \u2192 ${words(c.r.destination)}`, at: ctx.today }); let sst = 0;
      for (const r of T) { const c = r.cells[s.key], n = on.lorries.get(r.k) || 1; if (!c || !(c.rate > 0)) continue; const u = String(c.l.uom || 'TRIP').toUpperCase(), qty = qtyOf(c, n, ctx.trips), fx = foreign(c.l); sst += c.rate * qty * (c.sst || 0) / 100;
        cells.push({ typeKey: 'LB:' + r.k, rate: c.rate, qty, uom: u === 'SHPT' ? 'SET' : u, quote: { ...q(c), lineId: String(ctx.lineAt(c.r, c.l)), vehicle: c.said, rate: c.rate, per: u, lorries: n, sst: num(c.sst), ...(fx ? { currency: fx, fx: num(c.l.fx), quoted: `${fx} ${num(c.l.rate).toFixed(2)}` } : {}) } }); }
      for (const { l, c } of always(B, on, s.key)) { const name = words(l.type), k = 'LX:' + (root.BMFeeTypes && root.BMFeeTypes.classify(name).types.join('+') || name.toLowerCase()), rate = cent(num(l.rate) * ringgit(l)); if (!more.has(k)) more.set(k, { key: k, label: name, name, kind: 'quote', fkind: 'haul', extra: true, n: 1, section: 'Lorry transport', dqty: String(ctx.trips), duom: 'TRIP', explain: 'always charged beside the lorry' });
        const u = String(l.uom || 'TRIP').toUpperCase(); sst += l.sst ? rate * ctx.trips * num(c.r.sstPercent) / 100 : 0; cells.push({ typeKey: k, rate, qty: ctx.trips, uom: u === 'SHPT' ? 'SET' : u, quote: { ...q(c), lineId: String(ctx.lineAt(c.r, l)), vehicle: name, rate, per: u, lorries: 1, sst: l.sst ? num(c.r.sstPercent) : 0 } }); }
      const openKeys = [];
      for (const [k, n] of viaOf(on)) { const f = stop(B, on, s.key, k), key = 'VIA:' + k; if (!f) { openKeys.push(key); continue; } const rate = cent(num(f.l.rate) * ringgit(f.l)), qty = n * (ctx.trips || 1), fx = foreign(f.l); sst += f.l.sst ? rate * qty * num(f.c.r.sstPercent) / 100 : 0;
        cells.push({ typeKey: key, rate, qty, uom: 'TRIP', quote: { ...q(f.c), lineId: String(ctx.lineAt(f.c.r, f.l)), vehicle: words(f.l.type), rate, per: 'TRIP', lorries: n, sst: f.l.sst ? num(f.c.r.sstPercent) : 0, ...(fx ? { currency: fx, fx: num(f.l.fx), quoted: `${fx} ${num(f.l.rate).toFixed(2)}` } : {}) } }); }
      return { name: s.name, cells, openKeys, sst: Math.round(sst * 1e6) / 1e6 };
    });
    const via = viaOf(on).map(([k, n]) => ({ key: 'VIA:' + k, label: VS().NAME[k], name: VS().NAME[k], kind: 'quote', fkind: 'haul', stop: k, n, section: 'Lorry transport', dqty: String(n * (ctx.trips || 1)), duom: 'TRIP', explain: `${n} stop${n === 1 ? '' : 's'} on the way` }));
    return { types: [...types, ...more.values(), ...(T.length ? via : [])], suppliers: sups, papers: [...new Set(S.flatMap(s => T.map(r => r.cells[s.key]).filter(c => c && c.rate > 0).map(c => c.r.recordNo)))] };
  }
  root.BMLorryBoard = { build, html, total, chosen, using, going };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMLorryBoard;
})(typeof window !== 'undefined' ? window : globalThis);
