/* BoilerMech 1D55 (asked) . a new lorry quotation is scanned: which older quotation of this supplier has the same lorry on the same trip, and which of its prices the new
   one replaces. Only what is ticked is replaced; the other prices of the old quotation stay ("Low loader RM 3,300.00" by RM 3,150.00, the platform stays).

     BMQuoteSwap.of(rec, list, tripKey, project)  -> [{x: the old quotation, newer, rows: [{at, type, words, old, cur, now, nowCur, on}]}], the latest first
     BMQuoteSwap.picks(found, ticks)              -> [{id, rev, at: [...]}] as the server wants it. ticks: Map id -> Set of at (what is on)
     BMQuoteSwap.say(found, ticks, rm)            -> one short sentence for each quotation
     BMQuoteSwap.name(supplier, names)            -> the name the same company has here already ("Orion Group" is "Orion Lavish Trading"), or ''            */
(function (root) {
  'use strict';
  const num = v => { const x = parseFloat(v); return isFinite(x) ? x : 0; }, words = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim(), cur = l => String(l.currency || 'MYR').toUpperCase();
  const LAW = /\b(?:SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISES?|TRADING|PLT|PTE|LTD|LIMITED|GROUP|HOLDINGS?|COMPANY|MALAYSIA|M)\b/g;
  const bare = v => String(v || '').toUpperCase().replace(LAW, ' ').replace(/[^A-Z0-9]+/g, ' ').trim();
  /** one company under two names: one is the beginning of the other ("Orion Group", "Orion Lavish Trading"). A short or an everyday word alone says nothing */
  const PLAIN = new Set('LOGISTIC LOGISTICS TRANSPORT TRANSPORTATION FREIGHT EXPRESS CARGO HAULAGE SERVICE SERVICES GLOBAL INTERNATIONAL ASIA EAST WEST NEW THE GOLDEN UNITED FIRST'.split(' '));
  function company(a, b) { const A = bare(a), B = bare(b); if (!A || !B) return false; if (A.replace(/ /g, '') === B.replace(/ /g, '')) return true; const [s, l] = A.length < B.length ? [A, B] : [B, A]; return s.length >= 5 && !PLAIN.has(s) && l.startsWith(s + ' '); }
  function name(sup, names) { const S = String(sup || '').trim(), N = [...new Set((names || []).map(words).filter(Boolean))]; if (!S || N.some(n => n.toUpperCase() === S.toUpperCase() || bare(n).replace(/ /g, '') === bare(S).replace(/ /g, ''))) return ''; const F = N.filter(n => company(n, S)); return new Set(F.map(n => bare(n))).size === 1 ? F[0] : ''; }
  const key = l => words(l.type).toLowerCase().replace(/\(s\)|\blorr(?:y|ies)\b|\bcharges?\b|\bif\s+any\b/g, '').replace(/below|under|up to/g, '<').replace(/[^a-z0-9<]/g, '');
  const unit = l => /^(?:|TRIP|SHPT|LORRY|TRUCK|UNIT|LOT)$/.test(String(l.uom || '').toUpperCase()) ? 'TRIP' : String(l.uom).toUpperCase();   // one lorry, one way
  const plain = v => String(v || '').toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim();
  const rank = x => String(x.quoteDate || x.createdAt || '');

  /** one trip: the same key, or the same places in fewer words ("Kapar" of one paper is "Alpha Works, Kapar" of the other; Boilermech is Boilermech however it is written) */
  function trip(a, b, tripKey) { if (tripKey(a) === tripKey(b)) return true; const N = root.BMQuoteSame && root.BMQuoteSame.near, F = root.BMQuoteFind, ours = v => !!(F && F.ours && F.ours(v)); return !!N && (ours(a.origin) && ours(b.origin) || N(a.origin, b.origin)) && (ours(a.destination) && ours(b.destination) || N(a.destination, b.destination)); }
  function of(rec, list, tripKey, project) {
    const Q = root.BMQuoteCalc, LQ = root.BMLocalQuotes, PN = root.BMProject; if (!Q || !LQ || !rec || !(rec.lines || []).length || !words(rec.supplier) || !words(rec.destination)) return [];
    const neu = { ...rec, mode: rec.mode || 'Land', id: '\u0000new' }; if (neu.mode !== 'Land' || Q.kindOf(neu) !== 'Lorry') return [];
    const mine = words(project || rec.project), pj = x => [x.project, ...(x.alsoFor || [])].map(words).filter(Boolean), apart = x => mine && pj(x).length && !pj(x).some(p => PN ? PN.same(p, mine) : p.toUpperCase() === mine.toUpperCase());
    const cand = (list || []).filter(x => x && x.id !== rec.id && x.state !== 'Withdrawn' && !x.withdrawn && x.mode === 'Land' && company(x.supplier, rec.supplier) && !apart(x)), out = [];
    for (const x of cand) {
      // the names of the lorries are made side by side, as the page of the project does it ("20T 40ft" of one paper is "40ft" of the other)
      const W = LQ.rows([{ ...neu, project: mine || x.project || '' }, { ...x, project: mine || x.project || '' }], () => 'valid'), A = W.filter(w => w.x.id === neu.id), B = W.filter(w => w.x.id === x.id);
      const here = B.filter(w => A.some(a => trip(a.r, w.r, tripKey))); if (!here.length) continue;
      const at = l => l.at != null ? l.at : (x.lines || []).findIndex(o => o === l), rows = new Map(), seen = new Set(), later = !!(rec.quoteDate && x.quoteDate && x.quoteDate > rec.quoteDate);
      const add = (l, name_, now) => { const i = at(l); if (i < 0 || rows.has(i)) return; rows.set(i, { at: i, type: name_ || words(l.type), words: words(l.type), old: num(l.rate), cur: cur(l), now: now ? num(now.rate) : null, nowCur: now ? cur(now) : '', cond: l.cond || '', on: !!now && !later }); };
      // 1D70: a list with several places: each price says where it goes, or "Lorry 3T" stood there once for every place
      const ends = new Set(here.map(w => plain(w.r.origin) + '>' + plain(w.r.destination))).size, froms = new Set(here.map(w => plain(w.r.origin))).size, place = w => ends < 2 ? '' : (froms > 1 && words(w.r.origin) ? ' from ' + words(w.r.origin) : '') + (words(w.r.destination) ? ' to ' + words(w.r.destination) : '');
      for (const w of here) { const P = A.filter(a => a.load && a.load === w.load && trip(a.r, w.r, tripKey) && !seen.has(a)), n = P.find(a => unit(a.l) === unit(w.l) && a.rate) || (!w.load && here.length === 1 && A.length === 1 ? A[0] : null); if (n) seen.add(n); add(w.l, (w.load ? LQ.title(w, [w, ...(n ? [n] : [])]) : words(w.l.type)) + (w.load ? place(w) : ''), n && n.rate ? n.l : null); }
      if (![...rows.values()].some(r => r.now != null)) continue;                          // another lorry of this supplier: nothing here is replaced
      // the other charges of the paper ("Escort", "Additional pick up point"): the same words, the same unit
      const other = (x.lines || []).map((l, i) => [l, i]).filter(([l, i]) => !rows.has(i) && num(l.rate) > 0 && !B.some(w => at(w.l) === i)), N = (rec.lines || []).filter(l => l && num(l.rate) > 0);
      for (const [l, i] of other) { const n = N.find(o => key(o) === key(l) && unit(o) === unit(l)); rows.set(i, { at: i, type: words(l.type), words: words(l.type), old: num(l.rate), cur: cur(l), now: n ? num(n.rate) : null, nowCur: n ? cur(n) : '', cond: l.cond || '', extra: true, on: !!n && !later }); }
      const paired = new Set([...seen].map(a => a.l)), fresh = A.filter(a => !paired.has(a.l) && a.rate).length;
      out.push({ x, newer: later, fresh, rows: [...rows.values()].sort((a, b) => !!a.extra - !!b.extra || a.at - b.at) });
    }
    return out.sort((a, b) => rank(b.x).localeCompare(rank(a.x)) || String(b.x.recordNo || '').localeCompare(String(a.x.recordNo || '')));
  }
  const on = (g, ticks) => { const s = ticks && ticks.get(g.x.id); return g.rows.filter(r => s ? s.has(r.at) : r.on); };
  const picks = (found, ticks) => (found || []).map(g => ({ id: g.x.id, rev: g.x.rev || 0, at: on(g, ticks).map(r => r.at) })).filter(p => p.at.length);
  /** has the old quotation a price left when these go? (backend/quote_records.py _supersede) */
  const empty = (g, ticks) => { const gone = new Set(on(g, ticks).map(r => r.at)); return !(g.x.lines || []).some((l, i) => !gone.has(i) && (!l.cond && num(l.rate) > 0 || l.cond === 'tba')); };
  function say(g, ticks, rm) {
    const L = on(g, ticks), no = g.x.recordNo || 'the old quotation', stay = (g.x.lines || []).length - L.length; if (!L.length) return `Nothing in ${no} is replaced. Both quotations stay.`;
    const one = r => `${r.type}: ${rm(r.old, r.cur === 'MYR' ? '' : r.cur)} ${r.now == null ? 'is taken out' : r.now === r.old && r.cur === r.nowCur ? 'stays the same' : 'becomes ' + rm(r.now, r.nowCur === 'MYR' ? '' : r.nowCur)}`, ch = L.filter(r => r.now == null || r.now !== r.old || r.cur !== r.nowCur), top = ch.length ? ch : L;
    return `${top.length <= 2 ? top.map(one).join('. ') : `${L.length} prices are replaced`}. ${empty(g, ticks) ? `${no} is then out of use.` : `The other ${stay === 1 ? 'price stays' : stay + ' prices stay'} in ${no}.`}${g.fresh ? ` ${g.fresh === 1 ? '1 price is' : g.fresh + ' prices are'} new.` : ''}`;
  }
  root.BMQuoteSwap = { of, picks, say, name, on, empty, company };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteSwap;
})(typeof window !== 'undefined' ? window : globalThis);
