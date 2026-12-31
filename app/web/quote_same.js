/* 1D44 · is this quotation in Quote Data already? (asked: the same quotation scanned a second time was saved without a word)
   Until 1D43 only the same file or the same quotation number was noticed: a quotation with no number, scanned from another copy of
   the file, came in twice. Now two quotations of one supplier are held side by side: number, dates, every price.

     of(a, b)        -> '' | 'file' (the same file) | 'same' (the same quotation) | 'number' (its number, with other prices)
                        | 'again' (the same prices, sent on another day) | 'like' (all prices and the day agree, the number does not)
     among(x, list)  -> [{ x: the one kept, k }], the surest first
     twins(list)     -> Map(id of the one saved later -> { x: the one saved first, k }), only the sure ones
   A pure file: the server asks the same question when a quotation is saved (quote_same.py). */
(function (root) {
  'use strict';
  const norm = v => String(v || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  const sup = v => norm(String(v || '').toUpperCase().replace(/\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|PTE|LTD|LIMITED|M)\b/g, ''));
  const alike = (a, b) => { a = sup(a); b = sup(b); return !!a && !!b && (a === b || Math.min(a.length, b.length) >= 4 && (a.includes(b) || b.includes(a))); };
  const rates = x => [...(x.lines || []), ...(x.hiddenLines || [])].filter(l => l && Number(l.rate) > 0).map(l => `${String(l.currency || 'MYR').toUpperCase()} ${Number(l.rate).toFixed(2)}`);
  /** the words that name a place: "Kuching port, Sarawak" is Kuching; the state or the country only when nothing else is written */
  const PLAIN = new Set('PORT KOTA KUALA THE DOOR EAST WEST NORTH SOUTH NEW'.split(' ')), WIDE = new Set('SARAWAK SABAH SELANGOR JOHOR PERAK KEDAH PAHANG TERENGGANU KELANTAN PERLIS MELAKA MALACCA NEGERI SEMBILAN MALAYSIA INDONESIA THAILAND VIETNAM CHINA INDIA JAPAN KOREA TAIWAN PHILIPPINES AUSTRALIA GERMANY BANGLADESH PAKISTAN'.split(' '));
  const words = v => { const W = String(v || '').toUpperCase().split(/[^A-Z0-9]+/).filter(w => w.length > 2 && !PLAIN.has(w)), N = W.filter(w => !WIDE.has(w)); return N.length ? N : W; };
  const hits = (w, B) => B.some(v => v.startsWith(w) || w.startsWith(v));
  const away = (a, b) => { const A = words(a), B = words(b); return !!A.length && !!B.length && !A.some(w => hits(w, B)); };
  const near = (a, b) => { if (norm(a) === norm(b)) return true; const A = words(a), B = words(b); return !!A.length && !!B.length && (A.every(w => hits(w, B)) || B.every(w => hits(w, A))); };
  const top = x => Math.max(0, ...(x.lines || []).filter(l => l && Number(l.rate) > 0 && l.uom !== '%').map(l => Number(l.rate)));
  const shas = x => [String((x.source || {}).sha || ''), ...(x.files || []).map(f => String(f.sha || ''))].filter(s => s.length >= 16);
  /** what it comes to: as printed, and as its fees come to here — one paper read by two people (or typed in) has other lines but one total */
  const kept = new WeakMap();
  function money(x) {
    if (kept.has(x)) return kept.get(x); const q = x.quotedTotal || {}, C = root.BMQuoteCalc, out = [q.total, q.before].map(Number);
    if (C && C.estimate && (x.lines || []).length) try { const e = C.estimate(x, C.cargoOf(x)); out.push(Number(e.total), Number(e.fees)); } catch (_) { /* a record without a cargo */ }
    const v = out.filter(n => n >= 50); kept.set(x, v); return v;
  }
  const paid = (a, b) => { const B = money(b); return B.length > 0 && money(a).some(m => B.some(n => Math.abs(m - n) < .051)); };
  function common(a, b) { const m = new Map(); for (const r of a) m.set(r, (m.get(r) || 0) + 1); let n = 0; for (const r of b) if (m.get(r)) { m.set(r, m.get(r) - 1); n++; } return n; }
  const root0 = x => x && (x.copyOf || x.id) || '';
  function of(a, b) {
    if (root0(a) && root0(a) === root0(b)) return '';            // 1D65: the copy of a quotation for another project is not "saved twice"
    if (!a || !b || a.id && a.id === b.id || (a.apart || []).includes(b.id) || (b.apart || []).includes(a.id)) return '';
    const S = new Set(shas(b)), file = shas(a).some(s => S.has(s)); if (!file && !alike(a.supplier, b.supplier)) return '';
    const A = rates(a), B = rates(b), n = common(A, B), less = Math.min(A.length, B.length), more = Math.max(A.length, B.length), all = more > 0 && n === more;
    const like = less > 0 && n >= .8 * less && n >= .5 * more && Math.abs(top(a) - top(b)) < .005;
    const ra = norm(a.quoteRef), rb = norm(b.quoteRef), one = ra.length >= 3 && ra === rb, other = ra.length >= 3 && rb.length >= 3 && ra !== rb;
    const day = !!a.quoteDate && a.quoteDate === b.quoteDate, days = !!a.quoteDate && !!b.quoteDate && !day, till = !!a.validUntil && a.validUntil === b.validUntil;
    const here = near(a.origin, b.origin) && near(a.destination, b.destination);
    const far = away(a.origin, b.origin) || away(a.destination, b.destination);
    if (file && (!less || n >= .5 * less && !far && !other)) return 'file';      // one paper can hold two quotations: another route or number is the other one
    if (one) return like ? (days ? 'again' : 'same') : 'number';
    if (!like && !days && !other && (day || till) && paid(a, b)) return far ? 'like' : 'same';
    if (!like || more < 3 && !here) return '';                       // one price of the day on another route is another quotation
    if (days) return all && here && !other ? 'again' : '';
    if (other) return all && day && here ? 'like' : '';
    if (far) return all && day ? 'like' : '';                       // every price and the day, but to another place: said, not stopped
    return day || till || all ? 'same' : '';
  }
  const ORDER = { file: 0, same: 1, number: 2, like: 3, again: 4 };
  const among = (x, list) => (list || []).filter(y => y && y.state !== 'Withdrawn').map(y => ({ x: y, k: of(x, y) })).filter(t => t.k).sort((p, q) => ORDER[p.k] - ORDER[q.k]).slice(0, 5);
  function twins(list) {
    const by = new Map(), out = new Map(), when = x => String(x.createdAt || '') + String(x.recordNo || '').padStart(16);
    for (const x of list || []) { if (!x || x.state === 'Withdrawn') continue; const k = sup(x.supplier).slice(0, 4); if (!by.has(k)) by.set(k, []); by.get(k).push(x); }
    for (const L of by.values()) { L.sort((a, b) => when(a) < when(b) ? -1 : 1); L.forEach((x, i) => { for (let j = 0; j < i; j++) { const k = of(x, L[j]); if ((k === 'file' || k === 'same') && !out.has(L[j].id)) { out.set(x.id, { x: L[j], k }); break; } } }); }
    return out;
  }
  root.BMQuoteSame = { of, among, twins, alike, near };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteSame;
})(typeof window !== 'undefined' ? window : globalThis);
