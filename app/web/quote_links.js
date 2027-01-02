/* BoilerMech 1D62 · 1D63 (asked) — a price of a job that came from Quote Data, looked at again: is its quotation still there, is the fee still in it, is the price the same?
   Nothing is changed by itself: the job says it, the user takes the new price or keeps his.
   1D63: the supplier's other valid quotations for the same project and route are looked at too. A fee that only moved to a newer quotation, at the same price, is not a change.
     BMQuoteLinks.check(doc, records, {paperId, normSup}) → [{row, no, name, sid, supplier, kind, was, now, type, as, ref, id, lineId, quoteRef, route, file, parts, sig}]
        kind: 'price' another price now · 'line' the fee is not there any more · 'gone' the quotation was deleted · 'old' it is out of use · 'parts' several fees in one price
              (now: what they come to with the new figures, next: the fees; neither when it cannot be worked out)
        ref, id: the quotation the price came from; toRef, toId: the one that has the fee now, when it is another
     BMQuoteLinks.where(q, supplier, project, records, {…}) → {ref, id} of the quotation that has this price now, null when it is where it was
   records: the quotations as Quote Data has them ([] says nothing). Pure: no page, no network. */
(function (root) {
  'use strict';
  const words = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim(), plain = v => words(v).toUpperCase().replace(/[^A-Z0-9]+/g, ''), num = v => { const x = Number(String(v == null ? '' : v).replace(/^\s*(?:RM|MYR)\s*/i, '').replace(/,/g, '')); return words(v) && isFinite(x) ? x : null; };
  const near = (a, b) => a != null && b != null && Math.abs(a - b) <= 0.011, ringgit = l => !l.currency || l.currency === 'MYR';
  // a rate that goes into the job as it stands: no percentage, no minimum, no other currency
  const simple = l => ringgit(l) && Number(l.rate) > 0 && !(Number(l.min) > 0) && words(l.uom) !== '%';
  const rank = (a, b) => { const T = root.BMFeeTypes, Q = root.BMQuoteCalc; if (plain(a) === plain(b)) return 100; const s = Q && Q.sameLorry ? Q.sameLorry(a, b) : null; if (s === false) return 0; return T && T.rank ? T.rank(a, b) : s ? 80 : 0; };
  /** the line a price was taken from, as the quotation has it now: the same words, else the one fee that is the same */
  function lineOf(lines, type, rate, least) {
    const L = lines.filter(l => l && l.rate != null && Number(l.rate) > 0), own = L.filter(l => plain(l.type) === plain(type));
    if (own.length) return own.find(l => near(Number(l.rate), rate)) || own[0];
    const like = L.map(l => [rank(type, l.type), l]).filter(x => x[0] >= (least || 70)).sort((a, b) => b[0] - a[0]);
    return (like.find(x => near(Number(x[1].rate), rate)) || (like.length === 1 || like.length > 1 && like[0][0] > like[1][0] ? like[0] : null) || [])[1] || null;
  }
  const lines = R => R.flatMap(r => [...(r.lines || []), ...(r.hiddenLines || [])]), sup = v => plain(words(v).replace(/\b(?:sdn\.?|bhd\.?|berhad|\(m\))(?=\s|$|,|\.)/gi, ' '));
  const oneTrip = (a, b) => { if (plain(a.origin) === plain(b.origin) && plain(a.destination) === plain(b.destination)) return true; const C = root.BMQuoteCalc; if (!C || !C.tripGroups || !words(a.destination) || !words(b.destination)) return false; try { return C.tripGroups([a, b]).length === 1; } catch (_) { return false; } };
  function book(records, o) {
    const id = o && o.paperId || (typeof o === 'function' ? o : v => String(v || '').split('~')[0]), norm = o && o.normSup || sup, by = new Map(); for (const r of records || []) { const k = id(r.id); (by.get(k) || by.set(k, []).get(k)).push(r); }
    /** the supplier's other quotations in use for the same project and the same route, the newest first */
    const others = (q, supplier, project) => { const own = by.get(id(q.id)), was = own ? own[0] : null, [a, b] = String(q.route || '').split(/\s*\u2192\s*/), trips = own || [{ id: 'a', origin: a || '', destination: b || '', lines: [] }], P = root.BMProject, pj = was && words(was.project) || project;
      return [...by].filter(([k, R]) => k !== id(q.id) && R.some(r => r.state === 'Valid') && norm(R[0].supplier) === norm(was ? was.supplier : supplier) && (P && P.same ? P.same(R[0].project, pj) : plain(R[0].project) === plain(pj)) && plain(pj)).map(([k, R]) => ({ k, R: R.filter(r => trips.some(t => oneTrip(t, r))) })).filter(x => x.R.length)
        .sort((x, y) => String(y.R[0].quoteDate || y.R[0].createdAt || '').localeCompare(String(x.R[0].quoteDate || x.R[0].createdAt || ''))); };
    return { id, by, others };
  }
  /** 1D84: what a price of several fees comes to with the new figures, {now, next: its fees}. Only when it can be worked out: nobody typed another total over it, and each fee that
      changed has its quantity and is still charged in the same way */
  function whole(q, P, was) {
    const cent = v => Math.round(v * 100 + 1e-6) / 100, again = (p, x) => { const n = num(p.q); return n > 0 && near(num(p.r) * n, num(p.a)) && plain(x.unit) === plain(p.u) ? { ...p, r: x.now, a: cent(x.now * n) } : null; }, by = new Map(P.map(x => [x.p, x])); if (!near(q.parts.reduce((n, p) => n + (num(p.a) || 0), 0), was) || q.parts.some(p => words(p.u) === '%')) return {}; const next = [];      // (a surcharge in % of the others: its figure changes with them)
    for (const p of q.parts) { const x = by.get(p); if (!x) { next.push(p); continue; } if (x.now == null) continue;
      const y = again(p, x); if (!y) return {}; next.push(y); }
    for (const x of P) if (x.was == null) { const y = again(x.p, x); if (!y) return {}; next.push(y); }
    return { now: cent(next.reduce((n, p) => n + num(p.a), 0)), next };
  }
  function check(doc, records, o) {
    const out = []; if (!doc || !(records || []).length) return out; const B = book(records, o); let no = 0;
    for (const s of doc.sections || []) for (const row of s.rows || []) { no++; for (const sup1 of doc.suppliers || []) {
      const b = (row.bids || {})[sup1.id], q = b && b.quote; if (!q || q.src !== 'qr' || !q.id || b.notApplicable || num(b.rate) == null) continue;
      const R = B.by.get(B.id(q.id)), r0 = R ? R[0] : {}, base = { row: row.id, no, name: words(String(row.name || '').split('\n')[0]), sid: sup1.id, supplier: words(sup1.name), ref: q.ref || '', id: R ? B.id(q.id) : '', quoteRef: words(r0.quoteRef), route: R ? [r0.origin, r0.destination].map(words).filter(Boolean).join(' \u2192 ') : words(q.route), file: words((r0.source || {}).name), was: num(b.rate), type: words(q.vehicle) };
      const say = (kind, more) => { const x = { ...base, kind, ...more }; x.sig = [kind, kind === 'parts' ? '' : x.now ?? '', (x.parts || []).map(p => p.type + ':' + (p.now ?? '')).join(',')].join('|'); if (q.kept !== x.sig) out.push(x); };
      const used = R && !R.every(r => r.state === 'Withdrawn'), mine = used ? lines(R) : []; let rest = null; const more = () => rest || (rest = B.others(q, sup1.name, (doc.meta || {}).project));
      if (Array.isArray(q.parts) && q.parts.length) {                       // several fees in one price: each of them
        const P = [], per = p => Number(p.q) === 1 && /^(?:CBM|M3|W\/?M|RT|KGS?|TONS?|MT)$/i.test(words(p.u)), same = (l, p) => near(Number(l.rate), num(p.r)) || near(Number(l.rate), num(p.a));
        for (const p of q.parts) { const l = lineOf(mine, p.d, p.r); if (l && (!simple(l) || same(l, p) || per(p))) continue;
          const at = more().map(x => ({ x, l: lineOf(lines(x.R), p.d, p.r, 80) })).filter(z => z.l), hit = at.find(z => same(z.l, p) || !simple(z.l) || per(p)); if (hit) continue;
          const y = l || (at.length ? at[0].l : null); P.push({ type: words(p.d), was: num(p.r), now: y ? Number(y.rate) : null, p, unit: y ? words(y.uom) : '' }); }
        for (const p of Array.isArray(q.off) ? q.off : []) { const y = lineOf(mine, p.d, p.r, 100); if (y && simple(y)) P.push({ type: words(p.d), was: null, now: Number(y.rate), p, unit: words(y.uom) }); }   // 1D84: deleted there, taken out here, and put back there
        if (P.length) { const k = !R ? 'gone' : !used ? 'old' : 'parts'; say(k, { parts: P.map(({ type, was, now }) => ({ type, was, now })), by: words(r0.replacedByNo), ...(k === 'parts' ? whole(q, P, base.was) : {}) }); } continue;
      }
      const vague = q.lineId === '' || words(q.per) === '%' || q.quoted || q.min || q.fx || q.currency;      // (lineId '': several fees in one price, saved before each was kept with it)
      const l = vague ? null : lineOf(mine, q.vehicle, num(q.rate)), right = x => near(Number(x.rate), num(q.rate)) || near(Number(x.rate), base.was);
      if (used && (vague || l && (!simple(l) || right(l)))) continue;
      if (vague) { say(R ? 'old' : 'gone', { by: words(r0.replacedByNo) }); continue; }
      const at = more().map(x => ({ x, l: lineOf(lines(x.R), q.vehicle, num(q.rate), 80) })).filter(z => z.l && simple(z.l)); if (at.some(z => right(z.l))) continue;      // the same price in another quotation of this supplier
      if (l) { say('price', { now: Number(l.rate), as: words(l.type) }); continue; }
      if (at.length) { const r = at[0].x.R[0]; say('price', { now: Number(at[0].l.rate), as: words(at[0].l.type), toRef: r.recordNo || '', toId: at[0].x.k, lineId: String(at[0].l.at ?? (r.lines || []).indexOf(at[0].l)), toRoute: [r.origin, r.destination].map(words).join(' \u2192 '), until: r.validUntil || '' }); continue; }
      const z = R ? R.flatMap(r => r.replacedLines || []).find(x => plain(x.type) === plain(q.vehicle)) : null; say(!R ? 'gone' : !used ? 'old' : 'line', { by: words(z && z.byNo || r0.replacedByNo) });
    } }
    return out;
  }
  /** a price that is in another quotation of the supplier now: the mark beside it opens that one */
  function where(q, supplier, project, records, o) {
    if (!q || q.src !== 'qr' || !(records || []).length) return null; const B = book(records, o), R = B.by.get(B.id(q.id)); if (Array.isArray(q.parts) || !q.lineId && q.lineId !== 0) return null;
    if (R && !R.every(r => r.state === 'Withdrawn') && lineOf(lines(R), q.vehicle, num(q.rate))) return null;
    const x = B.others(q, supplier, project).find(z => { const l = lineOf(lines(z.R), q.vehicle, num(q.rate), 80); return l && near(Number(l.rate), num(q.rate)); }); return x ? { id: x.k, ref: x.R[0].recordNo || '' } : null;
  }
  root.BMQuoteLinks = { check, lineOf, where };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteLinks;
})(typeof window !== 'undefined' ? window : globalThis);
