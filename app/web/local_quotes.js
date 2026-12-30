/* BoilerMech 1D45 (asked) · Quote Data › Local Quotes: every lorry price of the hauliers' quotations on a line of its own. One box finds it: a project number or a
   place, and the lorry ("PB0958 40ft", "kulim 10T", "0958 24ft"). The line starts a job with that one price; the other lorries of the paper stay out of it.

     BMLocalQuotes.rows(list, state)     the lorry prices of the quotations: [{x: the quotation, r: its trip, l: the fee, load, f feet, t tons, kind, st, plus, extra}]
     BMLocalQuotes.read(text)            {f, t, n, kind, words}: what is asked for
     BMLocalQuotes.find(rows, text)      {rows, near: the lorry asked for is not there, these are the others of the place, sizes, P}
     BMLocalQuotes.groups(rows, key)     those of one trip together, the lowest price of each lorry marked
     BMLocalQuotes.page(S, H)            the page (drawn by quote_records.js, which gives its own words and buttons as H) */
(function (root) {
  'use strict';
  const C = () => root.BMQuoteCalc, F = () => root.BMQuoteFind, num = v => { const x = parseFloat(v); return isFinite(x) ? x : 0; };
  const FEET = /(?:^|[^\d.])(\d{2,3})\s*-?\s*(?:(?:ft|fts|feet|foot|footers?|kaki)\b|['\u2019\u2032])/i, TONS = /(?:^|[^\d.a-z])(\d{1,3}(?:\.\d)?)\s*-?\s*(?:tonners?|tonnes?|tons?|tan|mt|t)(?![a-z])/i;
  const BELOW = /(?:[<\u2264]|\b(?:below|under|up\s*to|less\s+than))\s*(\d{1,3}(?:\.\d+)?)\s*-?\s*t/i, UPTO = /(\d{1,3}(?:\.\d+)?)\s*-?\s*t(?:on(?:ne)?s?)?\s*(?:and|&|or)\s*(?:below|under)\b/i;
  const LOW = /\blow\s*-?\s*(?:loader|bed)s?\b/i, CRANE = /\bhiab\b|\bcrane\b/i;
  const sizeOf = s => { const f = FEET.exec(s), t = TONS.exec(s); return { f: f ? +f[1] : 0, t: t ? +t[1] : 0, kind: LOW.test(s) ? 'low' : CRANE.test(s) ? 'crane' : '' }; };

  /** an extra of the paper ("Additional pick up point (<10T)") that is for this lorry, or for every lorry */
  function isFor(e, load, z) {
    const s = String(e.type || ''), up = BELOW.exec(s) || UPTO.exec(s); if (up) return z.f >= 40 ? false : !z.t || z.t <= +up[1];
    const o = sizeOf(s), v = C().vehicleOf({ ...e, cond: '' }, 'LORRY'); if (v) return 'LORRY ' + v === load; return !(o.f || o.t) || (o.f ? o.f === z.f : o.t === z.t);
  }
  /** state(x): 'valid', 'soon', 'future', 'expired' or 'withdrawn' */
  function rows(list, state) {
    const Q = C(), out = []; if (!Q) return out;
    for (const x of list || []) {
      if (!(x.mode === 'Land' || !x.mode) || Q.kindOf(x) !== 'Lorry') continue; const st = state ? state(x) : 'valid';
      for (const r of Q.trips(x)) {
        const L = (r.lines || []).filter(l => l && String(l.type || '').trim()), car = l => Q.vehicleOf({ ...l, cond: '' }, 'LORRY'), open = l => !(num(l.rate) > 0) && (!l.cond || l.cond === 'tba');
        const main = L.filter(l => (!l.cond || l.cond === 'tba') && (num(l.rate) > 0 || open(l))), sized = main.filter(car), of = sized.length ? sized : main.filter(l => /^(haul|freight)$/.test(Q.bucketOf(l, r))).slice(0, 1);
        const plus = main.filter(l => !of.includes(l) && num(l.rate) > 0 && (!car(l))), extra = L.filter(l => l.cond && l.cond !== 'tba' && l.cond !== 'incl' && num(l.rate) > 0);
        of.forEach((l, i) => { const v = car(l), z = sizeOf(l.type), load = v ? 'LORRY ' + v : ''; if (!z.f && !z.t && l.section) Object.assign(z, v ? sizeOf(l.section) : {});
          out.push({ id: r.id + '#' + i, x, r, l, load, name: v, ...z, st, rate: num(l.rate), sst: l.sst ? num(x.sstPercent) : 0, plus, extra: extra.filter(e => isFor(e, load, z)) }); });
      }
    }
    return out;
  }

  /* ── what is typed ── */
  const DROP = new Set('lorry lori lorries truck trucks trailer trailers trip trips to from ke dari by and dan the a price harga rate'.split(' '));
  function read(text) {
    let s = ' ' + String(text || '').toLowerCase().replace(/[\u2019\u2032]/g, "'").replace(/\u2192|->|,|;|\//g, ' ') + ' '; const out = { f: 0, t: 0, n: [], kind: '', words: [] };
    if (LOW.test(s)) { out.kind = 'low'; s = s.replace(LOW, ' '); } else if (CRANE.test(s)) { out.kind = 'crane'; s = s.replace(CRANE, ' '); }
    s = s.replace(/(^|\s)(\d{2,3})\s*-?\s*(?:ft|fts|feet|foot|footers?|kaki|f|')(?=\s)/, (m, a, v) => { out.f = +v; return ' '; });
    s = s.replace(/(^|\s)(\d{1,3}(?:\.\d)?)\s*-?\s*(?:tonners?|tonnes?|tons?|tan|mt|t)(?=\s)/, (m, a, v) => { out.t = +v; return ' '; });
    for (const w of s.trim().split(/\s+/)) { if (!w || DROP.has(w) || /^[-\u2013\u2014.:]+$/.test(w)) continue; if (/^\d{1,2}$/.test(w)) out.n.push(w); else out.words.push(w); }
    return out;
  }
  const asks = P => !!(P.f || P.t || P.n.length || P.kind);
  /** is it the lorry asked for: 40ft is "40 ft, below 22T" and "20T, 40ft"; 10T is "24 ft, below 10T" */
  function sizeOk(P, w) {
    if (P.kind && w.kind !== P.kind) return false; if (P.f && w.f && P.f !== w.f || P.t && w.t && P.t !== w.t) return false; if ((P.f || P.t) && !(P.f && w.f === P.f || P.t && w.t === P.t)) return false;
    return P.n.every(v => String(w.t) === v || String(w.f || '').startsWith(v));
  }
  const flat = v => String(v == null ? '' : v).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''), tight = v => flat(v).replace(/[^a-z0-9]/g, '');
  function placeOk(P, w, kept) {
    if (!P.words.length) return { n: 100 }; const k = w.r.id; if (kept.has(k)) return kept.get(k); const { x, r } = w, codes = [x.project, x.quoteRef, x.recordNo, x.supplier].map(tight).filter(Boolean);
    const hay = flat([r.origin, r.destination, r.consignee, x.supplier, x.project, x.quoteRef, x.recordNo, x.contact].filter(Boolean).join(' ')).split(/[^a-z0-9]+/), all = codes.concat(hay);
    const left = P.words.filter(v => { const t = tight(v); return t && !(all.some(h => h.startsWith(t)) || /\d{2}/.test(t) && codes.some(c => c.includes(t))); });
    let hit = left.length ? null : { n: 100 };
    if (left.length && F()) { const said = left.join(' '), m = F().of({ destination: said, origin: '', project: '' }, { ...r, project: '', state: 'Valid' }); if (m && m.n >= 40) hit = { n: m.n >= 60 ? 80 : 40, say: m.k === 'near' ? m.say : '' }; else if (F().place(said, r.origin) === 3) hit = { n: 60 }; }
    kept.set(k, hit); return hit;
  }
  function find(list, text) {
    const P = read(text), kept = new Map(), at = []; for (const w of list) { const h = placeOk(P, w, kept); if (h) at.push({ ...w, n: h.n, say: h.say || '' }); }
    const best = at.reduce((m, w) => Math.max(m, w.n), 0), here = best >= 60 ? at.filter(w => w.n >= 60) : at;      // a place close by only when nothing goes there itself
    const got = asks(P) ? here.filter(w => sizeOk(P, w)) : here; return { P, rows: got.length ? got : here, near: asks(P) && !got.length && here.length > 0, place: here };
  }
  const loadAt = w => (w.f >= 40 ? 100 + w.f : w.t || (w.f ? w.f / 2.4 : 999)) + (w.kind === 'low' ? 400 : w.kind === 'crane' ? 300 : 0);
  /** the lorry in words: "40 ft, below 22T" is 40ft (its line says the rest), "24 ft, below 10T" is 24ft, 10T */
  const lorry = w => (w.kind === 'low' ? 'Low loader ' : w.kind === 'crane' ? 'Lorry crane ' : '') + ([w.f ? w.f + 'ft' : '', w.t && w.f < 40 ? w.t + 'T' : ''].filter(Boolean).join(', ') || (w.kind ? '' : 'Lorry'));
  function groups(list, key) {
    const G = new Map(); for (const w of list) { const k = key(w.r); if (!G.has(k)) G.set(k, { key: k, rows: [], n: 0 }); const g = G.get(k); g.rows.push(w); g.n = Math.max(g.n, w.n || 0); }
    for (const g of G.values()) {
      g.rows.sort((a, b) => loadAt(a) - loadAt(b) || (a.rate || 1e12) - (b.rate || 1e12)); const by = new Map(); for (const w of g.rows) if (w.rate && /valid|soon/.test(w.st) && !w.l.currency?.replace('MYR', '') && w.load) { const k = w.load + '|' + (w.l.uom || ''); if (!by.has(k)) by.set(k, []); by.get(k).push(w); }
      for (const L of by.values()) if (new Set(L.map(w => w.x.supplier)).size > 1) { const low = Math.min(...L.map(w => w.rate)); for (const w of L) w.low = Math.abs(w.rate - low) < .005; }
      g.r = g.rows.map(w => w.r).sort((a, b) => String(b.origin + b.destination).length - String(a.origin + a.destination).length)[0]; g.projects = [...new Set(g.rows.map(w => String(w.x.project || '').trim()).filter(Boolean))];
    }
    return [...G.values()].sort((a, b) => b.n - a.n || String(b.rows.reduce((m, w) => (w.x.createdAt || '') > m ? w.x.createdAt : m, '')).localeCompare(String(a.rows.reduce((m, w) => (w.x.createdAt || '') > m ? w.x.createdAt : m, ''))));
  }

  /* ── the page ── */
  const PER = 8, FOUND = { valid: 'valid today', future: 'starting later', ended: 'ended' };
  function page(S, H) {
    const { esc, UI, rm } = H, all = rows(S.list, H.stKey), live = all.filter(w => /valid|soon/.test(w.st)), ended = all.filter(w => /expired|withdrawn/.test(w.st)), later = all.filter(w => w.st === 'future'), V = S.loc, pools = { valid: live, future: later, ended };
    if (!pools[V.st] || !pools[V.st].length) V.st = 'valid';
    const nS = new Set(live.map(w => H.supKey(w.x.supplier))).size, head = `<section class="ql-head"><div><h2>Local Quotes</h2><p>${all.length ? `<b>${live.length}</b> lorry price${live.length === 1 ? '' : 's'} valid today from <b>${nS}</b> haulier${nS === 1 ? '' : 's'}. Each lorry has its own line.` : 'The lorry prices of the hauliers inside Malaysia, each on a line of its own.'}</p></div><div class="ql-acts">${H.newBtn}${H.scanBtn}</div></section>`;
    if (!all.length) return head + `<section class="ql-list"><div class="ql-none"><span>No lorry quotation yet. Scan one: every lorry on it comes here with its own price.</span></div></section>`;
    const R = find(pools[V.st], V.q), sizes = new Map(); for (const w of R.place) if (w.load) { const s = sizes.get(w.load) || { load: w.load, n: 0, at: loadAt(w), name: H.loadName(w.load) }; s.n++; sizes.set(w.load, s); }
    if (V.size && !sizes.has(V.size)) V.size = ''; const list = V.size ? R.place.filter(w => w.load === V.size) : R.rows, G = groups(list, H.tripKey), P = UI.pageOf(G, S.at, PER); S.at = P.at;
    const chips = [...sizes.values()].sort((a, b) => a.at - b.at), typed = asks(R.P);
    const tools = `<section class="ql-tools open" role="search"><div class="ql-fields"><label class="ql-f grow"><span>Project number or place, and the lorry</span><input type="search" data-locq value="${esc(V.q)}" placeholder="e.g. PB0958 40ft, or Kulim 10T" aria-label="Find a lorry price" autocomplete="off"></label></div>
      ${chips.length > 1 ? `<div class="ql-locsz" role="group" aria-label="The lorry"><button type="button" class="ql-btn sm" data-locsize="" aria-pressed="${!V.size && !typed}">All lorries <b>${R.place.length}</b></button>${chips.map(s => `<button type="button" class="ql-btn sm" data-locsize="${esc(s.load)}" aria-pressed="${V.size === s.load || !V.size && typed && !R.near && R.rows.some(w => w.load === s.load)}">${esc(s.name.replace(/^Lorry /, ''))} <b>${s.n}</b></button>`).join('')}</div>` : ''}
      ${UI.states([['valid', 'Valid', live.length, 'ok'], ...(later.length ? [['future', 'Starting later', later.length, 'later']] : []), ...(ended.length ? [['ended', 'Ended', ended.length, 'end']] : [])], V.st, 'data-locst')}</section>`;
    const other = !list.length || R.near && !V.size ? ['valid', 'future', 'ended'].filter(k => k !== V.st).map(k => [k, find(pools[k], V.q)]).filter(([, r]) => r.rows.length && !r.near)[0] : null;
    const want = [R.P.f ? R.P.f + 'ft' : '', R.P.t ? R.P.t + 'T' : '', ...R.P.n, R.P.kind === 'low' ? 'low loader' : R.P.kind === 'crane' ? 'lorry crane' : ''].filter(Boolean).join(' '), away = list.length && list.every(w => w.say) ? [...new Set(list.map(w => w.say))][0] : '';
    const note = R.near && !V.size && list.length ? `<div class="ql-note"><span>No price for <b>${esc(want)}</b> here. These are the other lorries.</span>${other ? `<button type="button" class="ql-btn sm" data-locst="${other[0]}">Show ${other[1].rows.length} ${FOUND[other[0]]}</button>` : ''}</div>` : away ? `<div class="ql-note"><span>Nothing goes there itself. These are close by.</span></div>` : '';
    const body = !list.length ? `<section class="ql-list"><div class="ql-none"><span>${other ? `${{ valid: 'None is valid today', future: 'None starts later', ended: 'None has ended' }[V.st]}, but found: <b>${other[1].rows.length} ${FOUND[other[0]]}</b>.` : V.q.trim() ? 'No lorry price matches.' : 'No lorry price is valid today.'}</span>${other ? `<button type="button" class="ql-btn sm ql-main" data-locst="${other[0]}">Show ${other[1].rows.length === 1 ? 'it' : 'them'}</button>` : V.q ? '<button type="button" class="ql-btn sm" data-locclear>Show all</button>' : ''}</div></section>`
      : P.rows.map(g => group(g, H)).join('') + UI.pager(G.length, P.at, PER, 'data-qpage', 'trip');
    return head + tools + note + `<div class="ql-locs">${body}</div>`;
  }
  const UNIT = { TRIP: 'per trip', DAY: 'per day', HOUR: 'per hour', TON: 'per ton', UNIT: 'per unit' };
  function group(g, H) {
    const { esc, rm } = H, one = g.projects.length === 1 && g.rows.every(w => String(w.x.project || '').trim()), pj = g.projects.map(H.pjName);
    return `<section class="ql-list ql-loc" aria-label="${esc(g.r.origin)} to ${esc(g.r.destination)}"><div class="ql-cap"><span>${one ? `<b class="pj">${esc(pj[0])}</b> ` : ''}<b>${esc(g.r.origin)} → ${esc(g.r.destination)}</b>${g.r.consignee ? ` <small>${esc(g.r.consignee)}</small>` : ''}${g.rows[0].say ? ` <small>${esc(g.rows[0].say)}</small>` : ''}</span></div>
      <div class="ql-lh"><span>Lorry</span><span>Haulier</span><span class="ql-n">Price</span><span>Validity</span><span></span></div>${g.rows.map(w => row(w, H, one)).join('')}</section>`;
  }
  function row(w, H, one) {
    const { esc, rm } = H, { x, l } = w, cur = l.currency && l.currency !== 'MYR' ? l.currency : '', off = /expired|withdrawn/.test(w.st), more = L => L.map(e => `${esc(String(e.type).replace(/\s+/g, ' ').trim())} <span class="nb">${rm(num(e.rate), e.currency)}</span>`).join(', ');
    return `<div class="ql-tr${off ? ' ql-off' : ''}" data-go data-locopen="${esc(x.id)}" data-load="${esc(w.load)}"><span class="z"><button type="button" class="ql-name" data-locopen="${esc(x.id)}" data-load="${esc(w.load)}">${esc(lorry(w))}</button><small class="b">${esc(l.type)}</small></span>
      <span class="s"><b>${esc(H.short(x.supplier))}</b><small class="b">${esc([x.quoteRef || x.recordNo, one ? '' : H.pjName(x.project || '')].filter(Boolean).join(', '))}</small>${H.docLink(x) ? `<small class="b">${H.docLink(x)}</small>` : ''}</span>
      <span class="ql-n p">${w.rate ? `<b>${rm(w.rate, cur)}</b>${w.low ? ' <em class="ql-lowest">Lowest</em>' : ''}<small class="b">${UNIT[l.uom] || 'per trip'}${w.sst && !cur ? `, ${rm(w.rate * (1 + w.sst / 100))} with SST` : ''}</small>` : '<span class="ql-off">To be advised</span>'}</span>
      <span class="v"><span class="ql-pill t-${{ valid: 'ok', soon: 'soon', future: 'later', expired: 'end' }[w.st] || 'none'}">${esc(H.stWords(x).replace(' \u00b7 ', ', '))}</span></span>
      <span class="g">${w.rate && !off && H.canJob ? `<button type="button" class="ql-btn sm" data-locjob="${esc(w.id)}" title="A job with this lorry and its price only">Start a job</button>` : ''}</span>
      ${w.plus.length || w.extra.length ? `<span class="x">${w.plus.length ? `Also charged: ${more(w.plus)}. ` : ''}${w.extra.length ? `Only if needed: ${more(w.extra)}.` : ''}</span>` : ''}</div>`;
  }
  root.BMLocalQuotes = { rows, read, find, groups, page, lorry, sizeOk };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMLocalQuotes;
})(typeof window !== 'undefined' ? window : globalThis);
