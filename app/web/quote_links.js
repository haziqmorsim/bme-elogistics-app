/* BoilerMech 1D62 (asked) — a price of a job that came from Quote Data, looked at again: is its quotation still there, is the fee still in it, is the price the same?
   A price corrected or deleted in Quote Data stayed in the job without a word. Nothing is changed by itself: the job says it, the user takes the new price or keeps his.
     BMQuoteLinks.check(doc, records, paperId) → [{row, sid, kind: 'price' | 'line' | 'gone' | 'old' | 'parts', was, now, type, ref, parts, sig}]
   records: the quotations as Quote Data has them (all of them; [] says nothing). Pure: no page, no network. */
(function (root) {
  'use strict';
  const words = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim(), plain = v => words(v).toUpperCase().replace(/[^A-Z0-9]+/g, ''), num = v => { const x = Number(String(v == null ? '' : v).replace(/^\s*(?:RM|MYR)\s*/i, '').replace(/,/g, '')); return words(v) && isFinite(x) ? x : null; };
  const near = (a, b) => a != null && b != null && Math.abs(a - b) <= 0.011, ringgit = l => !l.currency || l.currency === 'MYR';
  // a rate that goes into the job as it stands: no percentage, no minimum, no other currency
  const simple = l => ringgit(l) && Number(l.rate) > 0 && !(Number(l.min) > 0) && words(l.uom) !== '%';
  const rank = (a, b) => { const T = root.BMFeeTypes, Q = root.BMQuoteCalc; if (plain(a) === plain(b)) return 100; const s = Q && Q.sameLorry ? Q.sameLorry(a, b) : null; if (s === false) return 0; return T && T.rank ? T.rank(a, b) : s ? 80 : 0; };
  /** the line a price was taken from, as the quotation has it now: the same words, else the one fee that is the same */
  function lineOf(lines, type, rate) {
    const L = lines.filter(l => l && l.rate != null && Number(l.rate) > 0), own = L.filter(l => plain(l.type) === plain(type));
    if (own.length) return own.find(l => near(Number(l.rate), rate)) || own[0];
    const like = L.map(l => [rank(type, l.type), l]).filter(x => x[0] >= 70).sort((a, b) => b[0] - a[0]);
    return (like.find(x => near(Number(x[1].rate), rate)) || (like.length === 1 || like.length > 1 && like[0][0] > like[1][0] ? like[0] : null) || [])[1] || null;
  }
  function check(doc, records, paperId) {
    const out = [], id = paperId || (v => String(v || '').split('~')[0]), by = new Map(); if (!doc || !(records || []).length) return out;
    for (const r of records) { const k = id(r.id); (by.get(k) || by.set(k, []).get(k)).push(r); }
    for (const s of doc.sections || []) for (const row of s.rows || []) for (const sup of doc.suppliers || []) {
      const b = (row.bids || {})[sup.id], q = b && b.quote; if (!q || q.src !== 'qr' || !q.id || b.notApplicable || num(b.rate) == null) continue;
      const R = by.get(id(q.id)), base = { row: row.id, name: words(String(row.name || '').split('\n')[0]), sid: sup.id, supplier: words(sup.name), ref: q.ref || 'its quotation', id: id(q.id), was: num(b.rate), type: words(q.vehicle) };
      const say = (kind, more) => { const x = { ...base, kind, ...more }; x.sig = [kind, x.now ?? '', (x.parts || []).map(p => p.type + ':' + (p.now ?? '')).join(',')].join('|'); if (q.kept !== x.sig) out.push(x); };
      if (!R) { say('gone'); continue; }
      if (R.every(r => r.state === 'Withdrawn')) { say('old', { by: words((R[0] || {}).replacedByNo) }); continue; }
      const lines = R.flatMap(r => [...(r.lines || []), ...(r.hiddenLines || [])]);
      if (Array.isArray(q.parts) && q.parts.length) {                       // several fees in one price: each of them
        const P = []; for (const p of q.parts) { const l = lineOf(lines, p.d, p.r); if (!l) { P.push({ type: words(p.d), was: num(p.a), now: null }); continue; }
          if (!simple(l) || near(Number(l.rate), num(p.r)) || near(Number(l.rate), num(p.a)) || Number(p.q) === 1 && /^(?:CBM|M3|W\/?M|RT|KGS?|TONS?|MT)$/i.test(words(p.u))) continue; P.push({ type: words(p.d), was: num(p.r), now: Number(l.rate) }); }
        if (P.length) say('parts', { parts: P }); continue;
      }
      if (q.lineId === '') continue;                                       // several fees in one price, saved before each was kept with it: they cannot be told apart
      if (words(q.per) === '%' || q.quoted || q.min || q.fx || q.currency) continue;
      const l = lineOf(lines, q.vehicle, num(q.rate));
      if (!l) { const z = R.flatMap(r => r.replacedLines || []).find(x => plain(x.type) === plain(q.vehicle)); say('line', z && z.byNo ? { by: words(z.byNo) } : {}); continue; }
      if (!simple(l) || near(Number(l.rate), num(q.rate)) || near(Number(l.rate), base.was)) continue;
      say('price', { now: Number(l.rate) });
    }
    return out;
  }
  root.BMQuoteLinks = { check, lineOf };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteLinks;
})(typeof window !== 'undefined' ? window : globalThis);
