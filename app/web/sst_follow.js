/* BoilerMech 1D84 — the SST of a supplier in a job goes along with its prices.
   A job has the SST of a quotation as one amount, and only some of the fees carry it. A price that changes, goes away or comes back changes the SST by its own part, and by nothing else.
     BMSstFollow.snap(doc, price)                        → the prices as they are now (price: what a price comes to in ringgit, as the page has it)
     BMSstFollow.follow(before, doc, pctIn, zero, price) → [{s, was, now, base}] what the SST of a supplier is after a change. Nothing for an SST that somebody typed by hand
     BMSstFollow.ofParts(parts)                   → {pct, mix} of several fees in one price, null when one of them does not say it
   pctIn(quote) → {pct, mix} or null: the SST in a price, in %. mix: the % of the fees that carry it, when a fee without SST stands in the same price; 0 when they are all alike.
   Pure: no page, no network. */
(function (root) {
  'use strict';
  const num = v => { if (v === '' || v == null) return null; const x = Number(v); return Number.isFinite(x) ? x : null; }, cent = v => Math.round(v * 100 + 1e-6) / 100;
  function snap(doc, price) {
    const R = (doc.sections || []).flatMap(s => s.rows || []);
    return new Map((doc.suppliers || []).map(s => [s.id, { sst: String(s.sstAmount ?? '').trim(), discount: num(s.discount) || 0, rows: R.flatMap(r => {
      const b = (r.bids || {})[s.id]; if (!b || b.notApplicable) return [];
      const rate = num(String(b.rate ?? '').replace(/^\s*[A-Za-z]{2,3}\s*|,/g, '')) || 0, net = price ? price(b) || 0 : rate * (num(b.qty) || 0) * (num(b.fx) || 1);      // ("USD 650" with its exchange rate)
      return rate && net ? [{ rate, one: net / rate, net, quote: b.quote ? { ...b.quote } : null }] : []; }) }]));
  }
  // in a price of fees with and without SST, a total typed by hand does not say which fee changed: its SST stays the one of the quotation
  const typed = (x, k) => { const said = num(x.quote.rate); return !!k.mix && said != null && Math.abs(x.rate - said) > .011; };
  const taxOf = (x, pctIn) => { const k = x.quote ? pctIn(x.quote) : null; return k ? (typed(x, k) ? num(x.quote.rate) * x.one : x.net) * k.pct / 100 : 0; };
  const blank = (x, pctIn) => !x.quote || !pctIn(x.quote) ? x.net : 0;                     // a price that does not say its SST
  const baseOf = (x, pctIn) => { const k = x.quote ? pctIn(x.quote) : null; return !k || !(k.pct > 0) ? 0 : k.mix ? taxOf(x, pctIn) * 100 / k.mix : x.net; };
  function follow(before, doc, pctIn, zero, price) {
    const now = snap(doc, price), out = [], sum = (L, f) => L.reduce((n, x) => n + f(x), 0);
    for (const s of doc.suppliers || []) {
      const a = before && before.get(s.id), b = now.get(s.id); if (!a || !a.sst || a.sst !== b.sst) continue;      // no SST, or it was changed in the same step
      const had = num(a.sst); if (had == null || !(had > 0) && !(zero && zero.has(s.id))) continue;
      const was = sum(a.rows, x => taxOf(x, pctIn)), is = sum(b.rows, x => taxOf(x, pctIn)), off = had - was; let next = null, base = sum(b.rows, x => baseOf(x, pctIn));
      // rows put together or filled from somewhere else in one step: what had a quotation has none now, or the other way round. Then nobody can say what the SST is
      if (Math.abs(is - was) > .004 && Math.abs(sum(a.rows, x => blank(x, pctIn)) - sum(b.rows, x => blank(x, pctIn))) > .011) continue;
      if (Math.abs(off) < .05) next = is;
      else if (off < 0 && a.discount > 0 && -off <= a.discount * .1 + .05) next = is + off;                         // a discount took its own SST off
      else { const n = sum(a.rows, x => x.net), flat = n > 0 && a.rows.some(x => x.quote) ? [6, 8].find(p => Math.abs(n * p / 100 - had) < .02) : 0; if (flat) { base = sum(b.rows, x => x.net); next = base * flat / 100; } }
      if (next == null) continue; next = cent(Math.max(0, next)); if (Math.abs(next - had) > .004) out.push({ s, was: had, now: next, base: cent(base) });
    }
    return out;
  }
  function ofParts(parts) {
    const P = parts || []; if (!P.length || P.some(p => num(p.s) == null)) return null;
    const all = P.reduce((n, p) => n + (num(p.a) || 0), 0), S = new Set(P.map(p => num(p.s))); if (S.size === 1) return { pct: [...S][0], mix: 0 };
    return { pct: all ? P.reduce((n, p) => n + (num(p.a) || 0) * num(p.s), 0) / all : 0, mix: Math.max(...S) };
  }
  root.BMSstFollow = { snap, follow, ofParts };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMSstFollow;
})(typeof window !== 'undefined' ? window : globalThis);
