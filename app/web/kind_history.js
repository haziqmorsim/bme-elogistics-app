/* BoilerMech 1D45 (asked) · the earlier prices of a kind of fee. A job that takes whole quotations has a row for each kind ("Freight & surcharges"): each supplier's own
   fees of that kind added up. Such a sum was compared with the price of single fees; it is compared with the same sum of the earlier quotations now: the same route, the
   same load (a 40HC with a 40HC), worked out for the cargo of this job. And each fee in the row can be looked at on its own.

     BMKindHistory.kindOf(row)                        'freight' | 'port' | 'docs' | 'haul' | 'other', '' when the row is one fee
     BMKindHistory.fees(row, suppliers)               the fees in it: [{key, name, uom, bids: {supplierId: {rate, qty, uom, amount}}}], those most suppliers have first
     BMKindHistory.facts(doc, records)                {load, cargo, used} of the job, null when it cannot be told
     BMKindHistory.history(doc, row, records, any)    {suppliers: [{supplier, points}], left: {route, size, fx}, facts}, as /api/quotation-trips/fee-history gives it */
(function (root) {
  'use strict';
  const C = () => root.BMQuoteCalc, F = () => root.BMQuoteFind;
  const num = v => { const x = Number(String(v == null ? '' : v).replace(/,/g, '')); return Number.isFinite(x) && x > 0 ? x : null; };
  const same = v => String(v || '').toLowerCase().replace(/\s+and\s+/g, ' & ').replace(/\s+/g, ' ').trim();
  const rowOf = row => (C() && C().kindOfRow((row && row.name) || '')) || null;          // 1D51: also "Delivery & haulage, Low loader"
  function kindOf(row) { const x = rowOf(row); return x ? x.kind : ''; }
  /* jobs made before 1D30 kept the words only: "THC 1,370.00 · Seal fee 50.00"; the unit is the one the quotation has beside that fee */
  function words1(q) {
    const LP = root.BMJobLorryPick, rec = LP && LP.records ? { lines: LP.records().filter(r => String(r.paperId || r.id) === String(q.id)).flatMap(r => r.lines || []) } : null, out = [];
    for (const t of String(q.vehicle || '').split(' \u00b7 ')) {
      const m = /^(.*\S)\s+(\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})$/.exec(t.trim()), a = m ? Number(m[2].replace(/,/g, '')) : 0; if (!m) return [];
      const l = rec && (rec.lines || []).find(x => same(x.type) === same(m[1]) && num(x.rate)), one = l ? num(l.rate) * (/^(MYR|RM|)$/i.test(String(l.currency || '')) ? 1 : num(l.fx) || 0) : 0, n = one > 0 ? Math.round(a / one * 1000) / 1000 : 0;
      out.push(n > 0 && Math.abs(one * n - a) < .011 ? { name: m[1], amount: a, rate: Math.round(one * 100) / 100, qty: n, uom: String(l.uom || '').toUpperCase() } : { name: m[1], amount: a, rate: a, qty: 1, uom: '' });
    }
    return out;
  }
  /** the fees a supplier's price is made of, as the job kept them (backend/whole_parts.py: not when the price of several was changed by hand since) */
  function partsOf(bid) {
    const q = bid && bid.quote; if (!q || bid.notApplicable || num(bid.qty) !== 1 || String(q.per || '').toUpperCase() !== 'LOT' || q.lineId) return [];
    const P = Array.isArray(q.parts) && q.parts.length ? q.parts.map(p => ({ name: String(p.d || '').trim(), amount: Number(p.a), rate: num(p.r) || Number(p.a), qty: num(p.q) || 1, uom: String(p.u || '').toUpperCase() })).filter(p => p.name && p.amount > 0) : words1(q);
    const now = num(bid.rate) || 0; if (Math.abs(P.reduce((t, p) => t + p.amount, 0) - now) <= .05) return P;
    if (P.length !== 1 || !(now > 0)) return [];      // 1D72: one fee in it: what was typed over the price is the price of that fee (as whole_parts.py)
    const r = Math.round(now / P[0].qty * 100) / 100; return [Math.abs(r * P[0].qty - now) < .005 ? { ...P[0], amount: now, rate: r } : { ...P[0], amount: now, rate: now, qty: 1, uom: 'LOT' }];
  }
  const family = t => { try { return root.BMQuoteAligner ? root.BMQuoteAligner.family(t) || '' : ''; } catch (_) { return ''; } };
  /** what two suppliers call the same fee: its family and the size it is for, else its words */
  const feeKey = p => { const Q = C(), size = Q ? (Q.boxesOf({ type: p.name, uom: p.uom }).join('/') || (Q.lorryOf ? Q.lorryOf(p.name) : Q.vehicleOf({ type: p.name }, 'LORRY')) || '') : '', f = family(p.name); return (f ? 'F:' + f : 'T:' + same(Q ? Q.feeName({ type: p.name }) : p.name)) + '|' + size; };
  function fees(row, suppliers) {
    const G = new Map(); if (!kindOf(row)) return [];
    // 1D46: whose fee is whose, as Start a job finds it (fee_types.js)
    const FT = root.BMFeeTypes, all = (suppliers || []).map(s => ({ s, P: partsOf((row.bids || {})[s.id]) })), { of: OF, info } = (() => {      // 1D52: the lorries of the suppliers side by side, as Start a job has them: "40 footer trailer" is the "Lorry 20T 40ft"
      const Q = C(), X = all.map(x => ({ rec: { mode: '', lines: [] }, lines: x.P.map(p => ({ type: p.name, uom: p.uom, rate: p.rate })) })), K = Q && Q.kindRows ? Q.kindRows(X) : null, of = new Map(); if (!K) return { of, info: new Map() };
      X.forEach((x, n) => x.lines.forEach((l, i) => of.set(all[n].P[i], K.of.get(l)))); return { of, info: new Map(K.rows.map(r => [r.id, r])) }; })(), sz = p => { const r = info.get(OF.get(p)); return r ? r.size || '' : feeKey(p).split('|').pop(); }, unit = u => /^(SHPT|BL)$/.test(u) ? 'SET' : u, many = new Set(all.flatMap(x => x.P.map(sz)).filter(Boolean)).size > 1, A = FT && FT.align ? FT.align(all.map(x => x.P.map(p => ({ name: p.name, unit: unit(p.uom), size: many ? sz(p) : '' })))) : null;
    for (const [n, { s, P }] of all.entries()) { const used = new Set(); for (const [i0, p] of P.entries()) { const k = feeKey(p) + '|' + p.uom, r = A && A.of[n][i0]; let key = A ? feeKey({ ...p, name: A.rows[r].names[0] }) + '|' + A.rows[r].units[0] : k; for (let i = 2; used.has(key) || A && G.has(key) && G.get(key).at !== r; i++) key = key.replace(/#\d+$/, '') + '#' + i; used.add(key); const g = G.get(key) || { key, at: r, name: A ? FT.clearest(A.rows[r].names) : p.name, uom: p.uom, bids: {} }; g.bids[s.id] = { name: p.name, rate: p.rate, qty: p.qty, uom: p.uom, amount: p.amount }; G.set(key, g); } }
    const n = g => Object.keys(g.bids).length, top = g => Math.max(...Object.values(g.bids).map(b => b.amount)); return [...G.values()].sort((a, b) => n(b) - n(a) || top(b) - top(a));
  }
  /** 1D46: the job says itself which fee went into which of its rows; the earlier prices are put together the same way, so that the two sums hold the same fees */
  const nameKey = t => { const Q = C(); return same(Q && Q.feeName ? Q.feeName({ type: t }) : t); };
  function ownKinds(doc) { const M = new Map(); for (const { r, k } of kindRows(doc)) for (const b of Object.values(r.bids || {})) for (const p of partsOf(b)) { const n = nameKey(p.name); M.set(n, M.has(n) && M.get(n) !== k ? '' : k); } return M; }
  const kindIn = (l, r, own) => (own && own.get(nameKey(l.type))) || C().bucketOf(l, r);
  const sums = (e, r, own, fit) => { const by = {}; for (const s of (e && e.sections) || []) for (const x of s.rows) if (x.counted && !(Number(x.line.rate) < 0) && (!fit || fit(x.line))) { const k = kindIn(x.line, r, own); by[k] = (by[k] || 0) + x.amount; } return by; };
  const kindRows = doc => ((doc && doc.sections) || []).flatMap(s => s.rows || []).map(r => ({ r, k: kindOf(r) })).filter(x => x.k);
  /** which load the job ships and for which cargo: the ones that give the prices its suppliers have in it */
  function facts(doc, records) {
    const Q = C(), R = new Map(), used = new Set(), M = (doc && doc.meta) || {}, rows = kindRows(doc), own = ownKinds(doc); let guess = null; if (!Q) return null;
    for (const r of records || []) { const k = String(r.paperId || r.id); R.set(k, [...(R.get(k) || []), r]); }                                                        // each place of a haulier's list
    for (const s of ((doc && doc.sections) || [])) for (const r of s.rows || []) for (const b of Object.values(r.bids || {})) if (b && b.quote && b.quote.src === 'qr') used.add(String(b.quote.id));
    for (const s of (doc && doc.suppliers) || []) {
      const mine = rows.map(({ r, k }) => ({ k, P: partsOf((r.bids || {})[s.id]), id: String((((r.bids || {})[s.id] || {}).quote || {}).id || '') })).filter(x => x.P.length); const those = mine.length && R.get(mine[0].id); if (!those) continue;
      const all = mine.flatMap(x => x.P), most = us => Math.max(0, ...all.filter(p => us.includes(p.uom)).map(p => p.qty)) || null, want = {}; for (const x of mine) want[x.k] = (want[x.k] || 0) + x.P.reduce((t, p) => t + p.amount, 0);
      const cargo = { cbm: num(M.cbm) || most(['CBM', 'W/M']), kg: num(M.weight) || most(['KG']) || (most(['TON', 'MT']) || 0) * 1000 || null, trips: most(['TRIP']), conts: most(['CONT', 'CONTAINER']) };
      for (const r0 of those) for (const load of [...new Set([Q.quotedLoad(r0), ...Q.loads(r0)])]) for (const c of [{ ...cargo, mine: r0.id }, Q.cargoOf(r0)]) {
        const v = Q.forLoad(r0, load) || r0, by = sums(Q.estimate(v, c), r0, own); if (Object.keys(want).every(k => Math.abs((by[k] || 0) - want[k]) <= .05)) return { load, cargo, used, own, rec: r0 };
      }
      const r0 = those[0]; if (!guess) { const names = new Set(all.map(p => same(p.name))), hit = Q.loads(r0).map(load => ({ load, n: ((Q.forLoad(r0, load) || { lines: [] }).lines || []).filter(l => !l.alt && names.has(same(l.type))).length })).sort((a, b) => b.n - a.n)[0]; if (hit && hit.n) guess = { load: hit.load, cargo, used, own }; }   // a price in USD whose rate was typed in the job
    }
    return guess;
  }
  /** the fees of one row that is for one size: the lorry or the container each line names */
  const inSize = (v, size) => { if (!size) return () => true; const Q = C(), S = Q.sizesIn(v, (v.lines || []).filter(l => !l.alt && !l.cond)), F = root.BMFeeTypes; return l => Q.fitSize([size], S.get(l) || '', Q.factsOf(l.type), !!F && size !== 'other fees' && F.classify(l.type).types.join() === 'TRANSPORT') === size; };
  const words = left => { const W = { route: 'on another route', size: 'of another size', fx: 'without the exchange rate' }, L = Object.keys(W).filter(k => left[k]).map(k => left[k] + ' ' + W[k]); return L.length ? 'Left out: ' + L.join(', ') + '.' : ''; };
  const day = r => { const m = /^(\d{4}-\d{2}-\d{2})/.exec(String(r.quoteDate || '')); if (m) return m[1]; const t = new Date(r.createdAt || ''); return isNaN(t) ? '' : `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`; };
  const ourEnd = (a, b) => F().ours(a) && F().ours(b), end = (a, b) => !!a && !!b && (ourEnd(a, b) || F().one(a, b));
  function history(doc, row, records, any) {
    const Q = C(), kind = kindOf(row), J = facts(doc, records), M = (doc && doc.meta) || {}, out = new Map(), left = {}, plus = k => { left[k] = (left[k] || 0) + 1; }; if (!Q || !F() || !kind || !J || J.load.includes('+')) return { kind, lorry: String((row && row.name) || ''), suppliers: [], left, facts: J, count: 0, anyRoute: !!any, note: J ? 'This job ships two sizes: look at one fee at a time.' : 'The prices of this row were typed by hand: there is nothing to compare the sum with.' };
    const seen = new Set();
    for (const r of records || []) {
      if (r.state === 'Withdrawn' || J.used.has(String(r.paperId || r.id))) continue; const here = end(M.origin, r.origin) && end(M.destination, r.destination), fits = Q.loads(r).includes(J.load) || !!J.rec && /^LORRY /.test(J.load) && Q.routeLoads([J.rec, r])[1].includes(Q.routeLoads([J.rec, r])[0][Q.loads(J.rec).indexOf(J.load)]);
      if (!here && !any) { if (fits) plus('route'); continue; } if (!fits) { plus('size'); continue; }
      const v = Q.forLoad(r, J.load) || r, fit = inSize(v, (rowOf(row) || {}).size), by = sums(Q.estimate(v, { ...J.cargo, mine: r.id }), r, J.own, fit), lines = (v.lines || []).filter(l => !l.alt && !l.cond && fit(l) && kindIn(l, r, J.own) === kind);
      if (lines.some(l => Q.noFx({ lines: [l] }).length)) { plus('fx'); continue; } if (!(by[kind] > 0)) continue;
      const rate = Math.round(by[kind] * 100) / 100, date = day(r), k = [same(r.supplier), rate, date || r.id].join('|'); if (seen.has(k)) continue; seen.add(k);      // the same paper saved twice
      const p = { date, rate, uom: 'LOT', basis: 'QUOTED', source: 'record', ref: r.recordNo || '', project: r.project || '', route: `${r.origin || ''} → ${r.destination || ''}`, id: 'D' + (r.paperId || r.id) + ':', qty: 1, net: rate, label: 'Quote Data', equipment: Q.loadName(J.load, true),
        fee: lines.map(l => l.type).join(', ').slice(0, 300) }; if (!out.has(r.supplier)) out.set(r.supplier, []); out.get(r.supplier).push(p);
    }
    const suppliers = [...out].map(([supplier, L]) => { const points = L.sort((a, b) => a.date.localeCompare(b.date)), v = points.map(p => p.rate).sort((a, b) => a - b), m = v.length >> 1;
      return { supplier, points, n: points.length, latest: points[points.length - 1], min: v[0], max: v[v.length - 1], median: v.length % 2 ? v[m] : Math.round((v[m - 1] + v[m]) * 50) / 100, actual: 0, quoted: points.length }; }).sort((a, b) => b.n - a.n || a.supplier.localeCompare(b.supplier));
    const label = String((row && row.name) || '').split('\n')[0].trim(), n = J.cargo, what = [Q.isBoxLoad(J.load) && n.conts > 1 ? n.conts + ' x ' + Q.loadName(J.load) : Q.loadName(J.load, true), n.trips > 1 ? n.trips + ' trips' : '', /^(LCL|AIR)$/.test(J.load) && n.cbm ? n.cbm + ' CBM' : '', /^(LCL|AIR)$/.test(J.load) && n.kg ? n.kg + ' kg' : ''].filter(Boolean).join(', ');
    return { kind, lorry: label, origin: any ? 'any place' : M.origin || '', destination: any ? 'any place' : M.destination || '', anyRoute: !!any, suppliers, left, facts: J, what, count: suppliers.reduce((t, s) => t + s.n, 0),
      note: `${label}: what each earlier quotation ${any ? 'of any route' : 'of this route'} asks for it, for this job's cargo (${what}). ${words(left)}` };
  }
  root.BMKindHistory = { kindOf, fees, facts, history, partsOf };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMKindHistory;
})(typeof window !== 'undefined' ? window : globalThis);
