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
  const sizeOf = s => { const f = FEET.exec(s), t = TONS.exec(s); return { f: f ? +f[1] : 0, t: t ? +t[1] : 0, kind: C().factsOf(s).kind }; };

  /** an extra of the paper ("Additional pick up point (<10T)") that is for this lorry, or for every lorry */
  function isFor(e, load, z) {
    // 1D55: a platform or a low loader whose size is not written is a big one: "below 10T" is not for it, "40ft" is
    const s = String(e.type || ''), up = BELOW.exec(s) || UPTO.exec(s), big = z.f >= 40 || !z.f && !z.t && /^(?:low|platform|modular|extendable|side loader|curtain sider)$/.test(z.kind || ''); if (up) return big ? false : !z.t || z.t <= +up[1];
    const o = sizeOf(s), v = C().vehicleOf({ ...e, cond: '' }, 'LORRY'); if (v) return 'LORRY ' + v === load || big && /^(?:4[05]ft|[234]0T(?: 4[05]ft)?)$/.test(v); return !(o.f || o.t) || big && !z.f && (o.f >= 40 || o.t >= 20) || (o.f ? o.f === z.f : o.t === z.t);
  }
  /** state(x): 'valid', 'soon', 'future', 'expired' or 'withdrawn' */
  function rows(list, state) {
    const Q = C(), all = []; if (!Q) return all; const job = w => words(w.x.project || w.r.destination).toLowerCase();
    for (const x of list || []) {
      const out = [];
      if (!(x.mode === 'Land' || !x.mode) || Q.kindOf(x) !== 'Lorry') continue; const st = state ? state(x) : 'valid';
      for (const r of Q.trips(x)) {
        const L = (r.lines || []).filter(l => l && String(l.type || '').trim()), bare = Q.bareIn(L), car = l => Q.vehicleOf({ ...l, cond: '' }, 'LORRY') || bare.get(l) || '', open = l => !(num(l.rate) > 0) && (!l.cond || l.cond === 'tba');
        const main = L.filter(l => (!l.cond || l.cond === 'tba') && (num(l.rate) > 0 || open(l))), sized = main.filter(car), of = sized.length ? sized : main.filter(l => /^(haul|freight)$/.test(Q.bucketOf(l, r))).slice(0, 1);
        const plus = main.filter(l => !of.includes(l) && num(l.rate) > 0 && (!car(l))), extra = L.filter(l => l.cond && l.cond !== 'tba' && l.cond !== 'incl' && num(l.rate) > 0);
        // 1D47: one price whose own words name no lorry: the lorry the paper speaks of ("Low loader" over the table, or in the cargo) is the one it is for
        const told = of.length === 1 && !car(of[0]) ? only(L.filter(l => l !== of[0]), x, r) : '';
        of.forEach((l, i) => { const own = car(l), v = own || told, z = sizeOf(own ? l.type : told || l.type); if (!z.f && !z.t && l.section) Object.assign(z, own ? sizeOf(l.section) : {}); { const k = C().hardOf(v); if (k) z.kind = k === 'low loader' ? 'low' : k; }
          out.push({ id: r.id + '#' + i, x, r, l, load: v ? 'LORRY ' + v : '', raw: v ? 'LORRY ' + v : '', name: v, body: C().bodyOf(own ? l : { type: v }) || (z.kind === 'low' ? 'low loader' : z.kind), ...z, st, rate: num(l.rate), sst: l.sst ? num(x.sstPercent) : 0, plus, extra: extra.filter(e => isFor(e, v ? 'LORRY ' + v : '', z)) }); });
      }
      all.push(...classed(out));
    }
    // 1D53 (asked): a flatbed and a curtain sider (or a van and a box lorry) are two lorries at a place where one haulier has a price for each
    const near = new Map(); for (const w of all) { const k = job(w); if (!near.has(k)) near.set(k, []); near.get(k).push(w); }
    for (const W of near.values()) { const soft = Q.softPairs([...new Map(W.map(w => [w.r.id, w.r.lines])).values()]); if (soft.size) for (const w of W) if (w.cls && !w.kind) { const c = w.cls.slice(6), k = Q.withBody(c, w.l, soft); if (k !== c) { w.load = (w.split ? w.load : w.cls) + k.slice(c.length); w.bodied = true; } } }
    // a haulier of this project (or this place) with a price for a lowbed and another for a low loader: they are two lorries there, for every haulier
    const pair = new Set(all.filter(w => Q.lowPair(w.r.lines)).map(job));
    if (pair.size) for (const w of all) if (w.kind === 'low' && pair.has(job(w)) && Q.isBed(w.l)) w.load = w.load.replace(/low loader$/, 'lowbed');
    // one haulier has two prices for a class ("20T 40ft" and "40ft"): the others stand with the one written as theirs
    for (const W of near.values()) { const two = new Set(W.filter(w => w.split).map(w => w.load)); if (two.size) for (const w of W) if (!w.split && w.load && !w.kind && !/ x /.test(w.load)) { const k = 'LORRY ' + [w.t ? w.t + 'T' : '', w.f ? w.f + 'ft' : '', w.bodied ? w.load.replace(/^.*(?:T|ft) /, '') : ''].filter(Boolean).join(' '); if (two.has(k) && !W.some(o => o !== w && o.r.id === w.r.id && o.load === k)) w.load = k; } }
    // 1D52 (asked): "20ft 40T" of one haulier and "20ft" of another are one lorry, one line; a price that names no lorry stands with the only lorry the others name
    if (Q.oneSet) { const G = new Map(); for (const w of all) { const k = job(w); if (!G.has(k)) G.set(k, []); G.get(k).push(w); }
      for (const W of G.values()) {
        const I = W.filter(w => w.load).map(w => ({ w, n: w.r.id, k: w.load, x: { f: w.f, t: w.t, kind: w.kind || (w.bodied ? w.load.replace(/^.*(?:T|ft) /, '') : ''), n: / x /.test(w.load) ? +w.load.slice(6, 7) || 1 : 1 } })), O = Q.oneSet(I); for (const i of I) i.w.load = O.get(i);
        const names = [...new Set(W.map(w => w.load).filter(Boolean))], plain = names.filter(k => !Q.ODD.test(k) && !Q.BARE.test(k)), to = plain.length === 1 ? plain[0] : names.length === 1 ? names[0] : '';
        if (to) for (const w of W) if ((!w.load && !(Q.ODD.test(to) && Q.named(w.l)) || Q.BARE.test(w.load) && !Q.ODD.test(to) && !Q.BARE.test(to)) && !W.some(o => o.r.id === w.r.id && o.load === to)) w.load = to;
      } }
    // a low loader whose length one haulier leaves out goes with the only length the others write
    for (const k of ['low loader', 'lowbed']) { const low = new Set(all.filter(w => w.load.endsWith('ft ' + k)).map(w => w.load)); if (low.size === 1) for (const w of all) if (w.load === 'LORRY ' + k && !(Q.onlyCar(w.l) && all.some(o => o.r.id === w.r.id && o.load === [...low][0]))) w.load = [...low][0]; }
    // 1D53: "3T 14ft" of a haulier with two prices for a 3T and the 3T of the others go by one name: one line, unless one haulier has a price in both
    const jobs = new Map(); for (const w of all) if (w.load) { const k = job(w); if (!jobs.has(k)) jobs.set(k, new Map()); const m = jobs.get(k); if (!m.has(w.load)) m.set(w.load, []); m.get(w.load).push(w); }
    for (const m of jobs.values()) { const T = new Map(); for (const [k, W] of m) { const t = title(W[0], W), o = T.get(t); if (!o) { T.set(t, [k, W]); continue; } if (W.some(w => o[1].some(x => x.r.id === w.r.id))) { for (const w of [...o[1], ...W]) w.split = true; continue; } const to = Q.LORRY_SIZE[k] ? k : o[0]; for (const w of [...o[1], ...W]) w.load = to; T.set(t, [to, [...o[1], ...W]]); } }
    return all;
  }
  /** the lorry the other lines or the cargo of the paper name, when it is one */
  function only(L, x, r) {
    const Q = C(), S = new Set(L.map(l => Q.vehicleOf({ ...l, cond: '' }, 'LORRY')).filter(Boolean)); if (S.size === 1) return [...S][0]; if (S.size) return '';
    const said = [r.consignee, (x.cargo || {}).text, (x.cargo || {}).pkgs, x.notes].filter(Boolean).join(' | '); return Q.LOWS.test(said) && !/\b(?:if|extra|additional|exclud\w*|not\s+incl\w*|without|add(?:ed)?|surcharge)\b/i.test(said) ? 'low loader' : '';
  }
  /** 1D47 (asked): "20T, 40ft", "40 ft, below 22T" and "20T" are one lorry, the 20T; "24 ft, below 10T" and "10T, 24ft" the 10T. Unless one paper has two prices for it:
   *  then each keeps its own size */
  function classed(L) {
    const Q = C(), n = new Map(); for (const w of L) { const c = w.load && !w.kind && !/ x /.test(w.load) && Q.lorryClass ? 'LORRY ' + Q.lorryClass(w.f, w.t) : w.load; w.cls = c === 'LORRY ' ? w.load : c; const k = w.r.id + '|' + w.cls; if (!n.has(k)) n.set(k, new Set()); n.get(k).add([w.f, w.t].join()); }
    for (const w of L) if (w.cls && n.get(w.r.id + '|' + w.cls).size > 1) w.split = true;
    for (const w of L) { const k = Q.ODD.exec(w.cls || ''); w.load = !w.split ? w.cls : 'LORRY ' + [/ x /.test(w.cls) ? w.cls.slice(6, 9).trim() : '', w.t ? w.t + 'T' : '', w.f ? w.f + 'ft' : '', k ? k[1] : ''].filter(Boolean).join(' '); } return L;
  }

  /* ── what is typed ── */
  const DROP = new Set('lorry lori lorries truck trucks trailer trailers trip trips to from ke dari by and dan the a price harga rate'.split(' '));
  function read(text) {
    let s = ' ' + String(text || '').toLowerCase().replace(/[\u2019\u2032]/g, "'").replace(/\u2192|->|,|;|\//g, ' ') + ' '; const out = { f: 0, t: 0, n: [], kind: '', words: [], what: '' }, Q = C(), h = Q.HARD.find(x => x[1].test(s)) || (/\bcrane\b/.test(s) ? ['crane', /\bcrane\b/] : null) || Q.SOFT.find(x => x[1].test(s));
    if (h) { out.kind = h[0] === 'low loader' ? 'low' : h[0]; out.what = Q.KIND_NAME[h[0]].toLowerCase(); s = s.replace(h[1], ' '); }
    s = s.replace(/(^|\s)(\d{2,3})\s*-?\s*(?:ft|fts|feet|foot|footers?|kaki|f|')(?=\s)/, (m, a, v) => { out.f = +v; return ' '; });
    s = s.replace(/(^|\s)(\d{1,3}(?:\.\d)?)\s*-?\s*(?:tonners?|tonnes?|tons?|tan|mt|t)(?=\s)/, (m, a, v) => { out.t = +v; return ' '; });
    for (const w of s.trim().split(/\s+/)) { if (!w || DROP.has(w) || /^[-\u2013\u2014.:]+$/.test(w)) continue; if (/^\d{1,2}$/.test(w)) out.n.push(w); else out.words.push(w); }
    return out;
  }
  const asks = P => !!(P.f || P.t || P.n.length || P.kind);
  /** is it the lorry asked for: 40ft is "40 ft, below 22T" and "20T, 40ft"; 10T is "24 ft, below 10T" */
  function sizeOk(P, w) {
    // 1D47: by the class: "20T" typed finds "40 ft, below 22T", "24ft" the 10T of every haulier
    const Q = C(); if (!P.kind && !w.kind && !P.n.length && (P.f || P.t) && Q && Q.lorryClass && w.cls && w.cls === 'LORRY ' + Q.lorryClass(P.f, P.t)) return true;
    if (P.kind && w.kind !== P.kind && w.body !== P.kind) return false; if (P.f && w.f && P.f !== w.f || P.t && w.t && P.t !== w.t) return false; if ((P.f || P.t) && !(P.f && w.f === P.f || P.t && w.t === P.t)) return false;
    return P.n.every(v => String(w.t) === v || String(w.f || '').startsWith(v));
  }
  const flat = v => String(v == null ? '' : v).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''), tight = v => flat(v).replace(/[^a-z0-9]/g, '');
  function placeOk(P, w, kept) {
    if (!P.words.length) return { n: 100 }; const k = w.r.id; if (kept.has(k)) return kept.get(k); const { x, r } = w, codes = [x.project, ...(x.alsoFor || []), ...(x.usedFor || []).map(u => u.project), x.quoteRef, x.recordNo, x.supplier].map(tight).filter(Boolean);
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
  const loadAt = w => (/^LORRY 4[05]ft/.test(w.load) || w.f >= 40 ? 100 + (w.f || 40) : parseFloat((/^LORRY (\d+(?:\.\d+)?)T/.exec(w.load || '') || [])[1]) || w.t || (w.f ? w.f / 2.4 : 999)) + (w.kind === 'low' ? 400 : w.kind === 'crane' ? 300 : w.kind ? 200 : w.bodied ? .3 : 0);
  /** 1D47 (asked): the lorry by its class, the tonnes and the feet together: "20T 40ft", "10T 24ft", "Low loader 30T 45ft" — the same name for every haulier; the words of
   *  the paper stand under it. L: the prices of this lorry side by side (a low loader has the tonnes they agree on); a lorry of an uncommon length keeps its own feet */
  const title = (w, L) => {
    const all = L || [w], one = k => { const S = [...new Set(all.map(x => x[k]).filter(Boolean))]; return S.length === 1 ? S[0] : 0; }, std = !all.some(x => x.split) && C() && C().LORRY_SIZE && C().LORRY_SIZE[w.load];
    if (std) { const Q = C(), T = w.load.slice(6), f = one('f'), N = Q.plainName(w.load) + ' '; return N + (f && Q.lorryClass && T !== '40ft' && Q.lorryClass(f, 0) !== T ? `${T} ${f}ft` : std); }
    const v = (o => o && (C().BARE.test(o[0]) ? [o[0], '', o[1]] : [o[0], o[1].replace(C().ODD, '').trim(), (C().ODD.exec(o[1]) || [])[1]]))(/^LORRY (.+)$/.exec(w.load || '')); if (!v) return ''; const KIND = C().KIND_NAME, low = [v[1], v[2]].includes('low loader') && all.every(x => C() && C().isBed && x.l && C().isBed(x.l) === true), kind = low ? 'Lowbed' : KIND[v[2]], size = v[1], t = one('t'), f = one('f');
    return [kind || C().plainName(f ? f + 'ft' : size), / x /.test(size) || /T.*ft/.test(size) ? size : [/T/.test(size) ? size : t ? t + 'T' : '', /ft/.test(size) ? size : f ? f + 'ft' : ''].filter(Boolean).join(' ')].filter(Boolean).join(' ');
  };
  /** the lorry in words, as the paper means it: "40 ft lorry, below 22T" is "40ft, below 22T" */
  const lorry = w => { const s = String((w.l || {}).type || ''), up = BELOW.exec(s) || UPTO.exec(s), t = w.t ? (up && +up[1] === w.t ? 'below ' : '') + w.t + 'T' : ''; return ((w.kind === 'low' ? (C() && C().isBed && C().isBed(w.l || {}) ? 'Lowbed ' : 'Low loader ') : w.kind ? C().KIND_NAME[w.kind] + ' ' : '') + [w.f ? w.f + 'ft' : '', t].filter(Boolean).join(', ')).trim() || 'Lorry'; };
  // 1D47: one project to one place is one trip, also when one haulier writes "Boilermech, Subang" and the other "Klang / Subang Jaya": where each starts stands under its name
  const ours = r => F() && F().ours && F().ours(r.origin) ? 1 : 0;
  function groups(list, key) {
    const G = new Map(); for (const w of list) { const k = key(w.r); if (!G.has(k)) G.set(k, { key: k, rows: [], n: 0 }); const g = G.get(k); g.rows.push(w); g.n = Math.max(g.n, w.n || 0); }
    for (const g of G.values()) {
      const use = w => /valid|soon/.test(w.st) ? 0 : w.st === 'future' ? 1 : 2; g.rows.sort((a, b) => loadAt(a) - loadAt(b) || use(a) - use(b) || (a.rate || 1e12) - (b.rate || 1e12)); const by = new Map(); for (const w of g.rows) if (w.rate && /valid|soon/.test(w.st) && !w.l.currency?.replace('MYR', '') && w.load) { const k = w.load + '|' + (w.l.uom || ''); if (!by.has(k)) by.set(k, []); by.get(k).push(w); }
      for (const L of by.values()) if (new Set(L.map(w => w.x.supplier)).size > 1) { const low = Math.min(...L.map(w => w.rate)); if (L.some(w => w.rate - low > .004)) for (const w of L) w.low = Math.abs(w.rate - low) < .005; }
      g.r = g.rows.map(w => w.r).sort((a, b) => ours(b) - ours(a) || String(b.origin + b.destination).length - String(a.origin + a.destination).length)[0]; g.projects = [...new Set(g.rows.map(w => String(w.x.project || '').trim()).filter(Boolean))];
    }
    return [...G.values()].sort((a, b) => b.n - a.n || String(b.rows.reduce((m, w) => (w.x.createdAt || '') > m ? w.x.createdAt : m, '')).localeCompare(String(a.rows.reduce((m, w) => (w.x.createdAt || '') > m ? w.x.createdAt : m, ''))));
  }

  /* ── the page ── */
  const PER = 8, FOUND = { valid: 'valid today', soon: 'ending in 30 days', ask: 'to ask new rates for', future: 'starting later', ended: 'expired', all: 'in all' }, NONE = { valid: 'None is valid today', soon: 'None ends in the next 30 days', ask: 'Nobody needs to be asked', future: 'None starts later', ended: 'None has expired', all: 'There is none' };
  /** the lorry prices of S.list. H.head: the page of one project (1D49): its own title, no search box, a button for each of its routes */
  function page(S, H) {
    const { esc, UI, rm } = H, all = rows(S.list, H.stKey), live = all.filter(w => /valid|soon/.test(w.st)), ended = all.filter(w => /expired|withdrawn/.test(w.st)), later = all.filter(w => w.st === 'future'), V = S.loc, pools = { valid: live, soon: all.filter(w => w.st === 'soon'), ask: H.asks ? all.filter(w => H.asks(w.x)) : [], future: later, ended, all };
    if (!pools[V.st] || !pools[V.st].length) V.st = live.length || !H.head ? 'valid' : later.length ? 'future' : 'ended'; if (!(V.more instanceof Set)) V.more = new Set();
    const nS = new Set(live.map(w => H.supKey(w.x.supplier))).size, head = H.head || `<section class="ql-head"><div><h2>Local Quotes</h2><p>${all.length ? `<b>${live.length}</b> lorry price${live.length === 1 ? '' : 's'} valid today from <b>${nS}</b> haulier${nS === 1 ? '' : 's'}. Type what you need and take the one price you want.` : 'The lorry prices of the hauliers inside Malaysia, each on a line of its own.'}</p></div><div class="ql-acts">${H.newBtn}${H.scanBtn}</div></section>`;
    if (!all.length) return head + `<section class="ql-list"><div class="ql-none"><span>No lorry quotation yet. Scan one: every lorry on it comes here with its own price.</span></div></section>`;
    // 1D49 (asked): a project can go to several places: each has its button, and its own card
    const ways = H.head ? [...new Map(all.map(w => [H.tripKey(w.r), w.r])).entries()] : []; if (V.rt && !ways.some(([k]) => k === V.rt)) V.rt = ''; const onWay = L => V.rt ? L.filter(w => H.tripKey(w.r) === V.rt) : L;
    const got = Object.fromEntries(Object.entries(pools).map(([k, L]) => [k, find(onWay(L), V.q)])), R = got[V.st], sizes = new Map(); for (const w of R.place) if (w.load) { const s = sizes.get(w.load) || { load: w.load, n: 0, at: loadAt(w), L: [] }; s.L.push(w); s.name = title(w, s.L); s.n++; sizes.set(w.load, s); }
    if (V.size && !sizes.has(V.size)) V.size = ''; const ofSize = r => V.size ? r.place.filter(w => w.load === V.size) : r.near ? [] : r.rows, list = V.size ? R.place.filter(w => w.load === V.size) : R.rows, G = groups(list, H.tripKey), P = UI.pageOf(G, S.at, PER); S.at = P.at;
    const chips = [...sizes.values()].sort((a, b) => a.at - b.at), typed = asks(R.P), count = k => k === V.st ? list.length : ofSize(got[k]).length;
    const states = [['valid', 'Valid', 'ok'], ['soon', 'Ending in 30 days', 'soon'], ['ask', 'Ask for new rates', 'soon'], ['future', 'Starting later', 'later'], ['ended', 'Expired', 'end'], ['all', 'All', '']].map(([k, w, tone]) => [k, w, count(k), tone]).filter(([k, , n]) => n || k === V.st || ['valid', 'soon', 'ended', 'all'].includes(k));
    // 1D55 (asked: too much at once): on the page of a project each route is one line until it is opened, the first one is open; the lorry is chosen from a list
    const calm = !!H.head, routes = !calm && ways.length > 1 ? `<div class="ql-locsz ql-locrt" role="group" aria-label="From and to"><button type="button" class="ql-btn sm" data-locrt="" aria-pressed="${!V.rt}">All routes <b>${ways.length}</b></button>${ways.map(([k, r]) => `<button type="button" class="ql-btn sm" data-locrt="${esc(k)}" aria-pressed="${V.rt === k}">${esc(r.origin)} \u2192 ${esc(r.destination)}</button>`).join('')}</div>` : '';
    const tools = `<section class="ql-tools open ql-loctools" role="search">${routes}${H.head ? '' : `<label class="ql-f"><span>Project number or place, and the lorry</span><input type="search" data-locq value="${esc(V.q)}" placeholder="e.g. PB0958 40ft, or Kulim 10T" aria-label="Find a lorry price" autocomplete="off"></label>`}
      <div class="ql-locbar">${calm ? chips.length > 1 ? UI.field('Lorry', 'data-locsizes', [['', `All lorries (${R.place.length})`], ...chips.map(s => [s.load, `${s.name} (${s.n})`])], V.size, 'st lorry') : '' : chips.length > 1 ? `<div class="ql-locsz" role="group" aria-label="The lorry"><button type="button" class="ql-btn sm" data-locsize="" aria-pressed="${!V.size && !typed}">All lorries <b>${R.place.length}</b></button>${chips.map(s => `<button type="button" class="ql-btn sm" data-locsize="${esc(s.load)}" aria-pressed="${V.size === s.load || !V.size && typed && !R.near && R.rows.some(w => w.load === s.load)}">${esc(s.name)} <b>${s.n}</b></button>`).join('')}</div>` : ''}
      ${H.head ? UI.field('Status', 'data-locsts', states.map(([k, w, n]) => [k, `${w} (${n})`]), V.st, 'st') : V.st !== 'valid' || count('future') || count('ended') ? UI.states(states, V.st, 'data-locst') : ''}</div></section>`;
    const other = !list.length || R.near && !V.size ? ['valid', 'future', 'ended', 'all'].filter(k => k !== V.st).map(k => [k, got[k]]).filter(([, r]) => r.rows.length && !r.near)[0] : null;
    const want = [R.P.f ? R.P.f + 'ft' : '', R.P.t ? R.P.t + 'T' : '', ...R.P.n, R.P.what].filter(Boolean).join(' '), away = list.length && list.every(w => w.say) ? [...new Set(list.map(w => w.say))][0] : '';
    const note = R.near && !V.size && list.length ? `<div class="ql-note"><span>No price for <b>${esc(want)}</b> here. These are the other lorries.</span>${other ? `<button type="button" class="ql-btn sm" data-locst="${other[0]}">Show ${other[1].rows.length} ${FOUND[other[0]]}</button>` : ''}</div>` : away ? `<div class="ql-note"><span>Nothing goes there itself. These are close by.</span></div>` : '';
    const body = !list.length ? `<section class="ql-list"><div class="ql-none"><span>${other ? `${NONE[V.st]}, but found: <b>${other[1].rows.length} ${FOUND[other[0]]}</b>.` : V.q.trim() ? 'No lorry price matches.' : NONE[V.st] + '.'}</span>${other ? `<button type="button" class="ql-btn sm ql-main" data-locst="${other[0]}">Show ${other[1].rows.length === 1 ? 'it' : 'them'}</button>` : V.q ? '<button type="button" class="ql-btn sm" data-locclear>Show all</button>' : ''}</div></section>`
      : P.rows.map((g, i) => group(g, H, V, calm && G.length > 1 ? (V.fold instanceof Map && V.fold.has(g.key) ? V.fold.get(g.key) : !!V.size || i === 0 && P.at === 0 ? 'open' : 'shut') : '')).join('') + UI.pager(G.length, P.at, PER, 'data-qpage', 'trip');
    return head + tools + note + `<div class="ql-locs">${body}</div>`;
  }
  const UNIT = { TRIP: 'per trip', DAY: 'per day', HOUR: 'per hour', TON: 'per ton', UNIT: 'per unit' }, foreign = l => l.currency && l.currency !== 'MYR' ? l.currency : '', words = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim();
  /** 1D53 (asked): the body the prices of one lorry agree on: 'low loader', 'side loader', 'tipper', 'flatbed' ...; '' (a plain lorry) when the papers say none, or not the same one */
  const lookOf = (w, L) => { if (w.kind) return w.kind === 'low' ? 'low loader' : w.kind; const S = [...new Set((L && L.length ? L : [w]).map(x => x.body || ''))]; return S.length === 1 ? S[0] : ''; };
  /** the lorry, drawn as the paper names it: a low loader low, a tipper with its body up, a flatbed open ... The longer it is, the longer the drawing, so that a size is seen before it is read.
   *  L: the other prices of the same lorry */
  function drawing(w, all) {
    const look = lookOf(w, all), f = w.f || ({ 1: 10, 1.5: 12, 2: 13, 3: 14, 5: 17, 8: 21, 10: 24 }[w.t]) || (w.t > 10 || /low|side loader|modular|step|extend/.test(look) ? 40 : 20), L = Math.round(Math.max(14, Math.min(54, f * 1.2))), y = 22, r = v => Math.round(v * 10) / 10;
    const wheel = x => `<circle cx="${r(x)}" cy="${y}" r="2.6"/>`, bx = d => `<path class="bx" d="${d}"/>`, arm = d => `<path class="arm" d="${d}"/>`, rect = (x, t, wd, h) => `<rect class="bx" x="${r(x)}" y="${r(t)}" width="${r(wd)}" height="${r(h)}" rx="1.2"/>`;
    const deck = bx(`M2 ${y - 5.5}h${L}v2.6H2z`), slats = (a, b, n, t, h) => arm([...Array(n)].map((_, i) => `M${r(a + (b - a) * i / (n - 1))} ${t}v${h}`).join('')), many = n => Math.max(3, Math.round(L / n));
    if (look === 'van') { const W = Math.max(26, L + 8); return svg('van', bx(`M2 ${y - 1}V${y - 12}q0-2 2-2h${W - 11}q1.5 0 2.5 1.5l3 5 3.5 1.5q1 .5 1 1.8V${y - 1}z`) + arm(`M${W - 9.5} ${y - 11.5}v5h6`) + wheel(8) + wheel(W - 6)); }
    const cab = `<path d="M${L + 4} ${y - 1}V${y - 11}h5.5l3.5 4.5V${y - 1}z"/>`, back = f >= 30 ? wheel(8) + wheel(14.5) : wheel(L > 26 ? 9 : 7);
    const body = {
      'low loader': () => bx(`M2 ${y - 4}h${L - 9}l3-5h7v2.5h-5l-3 5H2z`),
      'step deck': () => bx(`M2 ${y - 5}h${r(L * .66)}v-3.5h${r(L * .34)}v2.6h${r(3 - L * .34)}v3.5H2z`),
      modular: () => bx(`M2 ${y - 6}h${L}v2.6H2z`) + [...Array(Math.max(4, Math.round((L - 8) / 6)))].map((_, i) => wheel(5 + i * 6)).join(''),
      extendable: () => bx(`M2 ${y - 5.5}h${r(L * .4)}v2.6H2z`) + bx(`M${r(L * .6)} ${y - 5.5}H${L + 2}v2.6H${r(L * .6)}z`) + arm(`M${r(L * .4)} ${y - 4.2}H${r(L * .6)}M${r(L * .28)} ${y - 11}H${r(L * .74)}m-3-2.5 3 2.5-3 2.5M${r(L * .28 + 3)} ${y - 13.5}l-3 2.5 3 2.5`),
      platform: () => deck + arm(`M${L + 1.2} ${y - 5.5}v-7`),
      open: () => deck + arm(`M2.8 ${y - 5.5}v-4M${r(L * .35)} ${y - 5.5}v-4M${r(L * .68)} ${y - 5.5}v-4M${L + 1.2} ${y - 5.5}v-7`),
      'high fence': () => deck + arm(`M2.8 ${y - 14}H${L + 1.2}M2.8 ${y - 9.8}H${L + 1.2}`) + slats(2.8, L + 1.2, many(6), y - 14, 8.5),
      'curtain sider': () => rect(2, y - 14, L, 12) + slats(5, L - 1, many(4.5), y - 11.5, 7) + arm(`M2 ${y - 12}h${L}`),
      box: () => rect(2, y - 14, L, 12) + arm(`M${r(2 + Math.min(7, L / 3))} ${y - 14}v12M${r(2 + Math.min(7, L / 3) + 2.4)} ${y - 9}v2.5`),
      reefer: () => rect(2, y - 14, L, 12) + `<path d="M${L + 2} ${y - 13}h3.5v5H${L + 2}z"/>` + arm(`M${r(L / 2 + 1)} ${y - 12}v8m-3.5-6 7 4m0-4-7 4`),
      crane: () => deck + arm(`M${L - 1} ${y - 5.5}v-9.5L${r(Math.max(4, L * .42))} ${y - 18}l-1.5 6`),
      'side loader': () => deck + rect(7, y - 13, L - 10, 7) + arm(`M5 ${y - 5.5}v-10.5h4M${L} ${y - 5.5}v-10.5h-4`),
      'self loader': () => bx(`M2 ${y - 1.5}L${L + 2} ${y - 9.5}v2.6L9 ${y - 1.5}z`) + arm(`M${r(L * .62)} ${y - 6.5}l${r(L * .1)} 4`),
      tipper: () => bx(`M4 ${y - 8}L${r(L * .9)} ${y - 18.5}l2.5 7L8 ${y - 3}z`) + arm(`M${r(L * .55)} ${y - 9}l3 6M4 ${y - 2.6}h${L}`),
      tanker: () => `<rect class="bx" x="2" y="${y - 13.5}" width="${L}" height="10.5" rx="5"/>` + arm(`M${r(L * .36)} ${y - 13.5}v10.5M${r(L * .68)} ${y - 13.5}v10.5`)
    }[look] || (() => rect(2, y - 14, L, 12));
    return svg(look, body() + cab + (look === 'modular' ? '' : back) + wheel(L + 7.5));
  }
  const svg = (look, inner) => `<svg class="ql-truck" data-look="${look || 'lorry'}" viewBox="0 0 72 27" width="72" height="27" aria-hidden="true">${inner}</svg>`;
  /** one trip: a line for each lorry with its lowest price, the other hauliers of it one click away. One lorry asked for: every haulier is there at once */
  function group(g, H, V, fold) {
    if (fold === true) fold = 'open'; if (fold === false) fold = 'shut';
    if (fold === 'shut') { const { esc, rm } = H, P = g.rows.filter(w => w.rate && !foreign(w.l)).map(w => w.rate), lo = Math.min(...P), hi = Math.max(...P), nS = new Set(g.rows.map(w => H.supKey(w.x.supplier))).size, nL = new Set(g.rows.map(w => w.load || words(w.l.type).toLowerCase())).size;
      return `<section class="ql-list ql-loc shut"><button type="button" class="ql-locfold" data-locfold="${esc(g.key)}" data-on="1" aria-expanded="false"><b>${esc(g.r.origin)} \u2192 ${esc(g.r.destination)}</b><span>${nS} haulier${nS === 1 ? '' : 's'}, ${nL} lorr${nL === 1 ? 'y' : 'ies'}${P.length ? `, ${rm(lo)}${hi - lo > .004 ? ' to ' + rm(hi) : ''}` : ''}</span><i>Open</i></button></section>`; }
    const { esc, rm } = H, one = !!H.head || g.projects.length === 1 && g.rows.every(w => String(w.x.project || '').trim()), pj = H.head ? [] : g.projects.map(H.pjName), sizes = new Map();
    for (const w of g.rows) { const k = w.load || 'l|' + words(w.l.type).toLowerCase(); if (!sizes.has(k)) sizes.set(k, []); sizes.get(k).push(w); }
    const open = sizes.size === 1, n = new Set(g.rows.map(w => H.supKey(w.x.supplier))).size;
    const body = [...sizes].map(([k, L]) => {
      const id = g.key + '|' + k, all = L, by = new Map(); if (H.head) for (const w of L) if (w.rate && !/expired|withdrawn/.test(w.st)) { const s = H.supKey(w.x.supplier); if (!by.has(s)) by.set(s, []); by.get(s).push(w); }
      // 1D57: one haulier with two prices for this lorry ("keep both"): both are shown, with a button to delete the one that is wrong
      const two = new Set([...by.values()].filter(W => new Set(W.map(w => w.x.id)).size > 1).flat()), on = open || two.size > 0 || V.more.has(id), first = L[0], can = w => w.rate && first.rate && w.l.uom === first.l.uom && foreign(w.l) === foreign(first.l), rest = L.length - 1;
      return L.slice(0, on ? L.length : 1).map((w, i) => row(w, H, one, { sub: i > 0, all, dup: two.has(w), from: words(w.r.origin) !== words(g.r.origin) && !(H.head && ours(w.r) && ours(g.r)) ? words(w.r.origin) : '', more: i || open || two.size || !rest ? '' : `<button type="button" class="ql-link" data-locmore="${esc(id)}" aria-expanded="${on}">${on ? 'Show the first only' : `${rest} more price${rest === 1 ? '' : 's'}`}</button>`, over: i && can(w) ? w.rate - first.rate : null })).join('');
    }).join('');
    // what is charged only when it happens: said once for each haulier, not beside every lorry
    const extra = new Map(); for (const w of g.rows) for (const e of w.extra) { const s = H.short(w.x.supplier); if (!extra.has(s)) extra.set(s, new Map()); extra.get(s).set(words(e.type).toLowerCase().replace(/\(s\)|\blorr(?:y|ies)\b|\bcharges?\b/g, '').replace(/below|under|up to/g, '<').replace(/[^a-z0-9<]/g, '') + '|' + num(e.rate), e); }
    const foot = [...extra].map(([s, m]) => `<li><b>${esc(s)}</b> ${[...m.values()].map(e => `<span>${esc(words(e.type))} <span class="nb">${rm(num(e.rate), foreign(e))}</span></span>`).join(', ')}</li>`).join('');
    const also = H.alsoFor && !H.head ? [...new Set(g.rows.flatMap(w => H.alsoFor(w.x)))] : [], share = H.share && (H.head || pj.length === 1 && one) ? 'loc|' + g.key : '', start = H.routeJob ? H.routeJob(g) : '';
    return `<section class="ql-list ql-loc${H.head ? ' calm' : ''}" aria-label="${esc(g.r.origin)} to ${esc(g.r.destination)}"><header class="ql-loch"><h3>${esc(g.r.origin)} → ${esc(g.r.destination)}${fold === 'open' ? ` <button type="button" class="ql-link ql-shut" data-locfold="${esc(g.key)}" data-on="" aria-expanded="true">Close</button>` : ''}</h3><p>${[...pj.map(v => `<b class="pj">${esc(v)}</b>`), ...(also.length ? [`<span>also for ${also.slice(0, 4).map(v => `<b>${esc(v)}</b>`).join(', ')}</span>`] : []), ...(g.r.consignee ? [`<span>${esc(g.r.consignee)}</span>`] : []), ...(g.rows[0].say ? [`<span>${esc(g.rows[0].say)}</span>`] : []), `<span>${n} haulier${n === 1 ? '' : 's'}</span>`].join('')}</p>${share || start ? `<div class="ql-lochb">${start}${share ? H.share.btn(share, g.rows.map(w => w.x.id)) : ''}</div>` : ''}</header>${share ? H.share.html(share) : ''}${body}${foot ? H.head ? `<details class="ql-locx"${V.ex ? ' open' : ''}><summary>Only if needed (${[...extra.values()].reduce((n, m) => n + m.size, 0)})</summary><ul>${foot}</ul></details>` : `<div class="ql-locx"><span>Only if needed</span><ul>${foot}</ul></div>` : ''}</section>`;
  }
  function row(w, H, one, o) {
    const { esc, rm } = H, { x, l } = w, cur = foreign(l), off = /expired|withdrawn/.test(w.st), name = title(w) || lorry(w), said = words(l.type), doc = H.docLink(x);
    // the words of the paper under the name, when they are other words
    const plain = v => words(v).toLowerCase().replace(/^(?:transportation|transport|lorry|lori|trucking|haulage)\b[\s,:-]*/, '').replace(/\blorry\b/g, '').replace(/feet|foot/g, 'ft').replace(/tonner|tonnes?|tons?/g, 't').replace(/[^a-z0-9]/g, ''), small = said && plain(said) && plain(said) !== plain(name) ? words(said.replace(/^(?:transportation|transport)\b[\s,:-]*(?=\S)/i, '').replace(/\s+,/g, ',')).replace(/^./, c => c.toUpperCase()) : '';
    return `<div class="ql-tr${off ? ' ql-off' : ''}${o.sub ? ' sub' : ''}" data-go data-locopen="${esc(x.id)}" data-load="${esc(w.raw)}"><span class="d">${o.sub ? '' : drawing(w, o.all)}</span><span class="z"><button type="button" class="ql-name" data-locopen="${esc(x.id)}" data-load="${esc(w.raw)}" title="Open the quotation">${esc(w.name || w.f || w.t || w.kind ? name : said || name)}</button>${small ? `<small class="b">${esc(small)}</small>` : ''}</span>
      <span class="p">${w.rate ? `<b>${rm(w.rate, cur)}</b>${w.low ? ' <em class="ql-lowest">Lowest</em>' : ''}${o.over > .004 ? ` <em class="ql-over">+${rm(o.over, cur)}</em>` : ''}${o.more}<small class="b">${UNIT[l.uom] || 'per trip'}${w.sst && !cur ? `, <span class="nb">${rm(w.rate * (1 + w.sst / 100))} with SST</span>` : ''}</small>` : '<span class="ql-off">To be advised</span>'}${w.plus.length ? `<small class="b plus">Also charged: ${w.plus.map(e => `${esc(words(e.type))} <span class="nb">${rm(num(e.rate), foreign(e))}</span>`).join(', ')}</small>` : ''}</span>
      <span class="s"><b>${esc(H.short(x.supplier))}</b><small class="b">${esc([x.quoteRef || x.recordNo, H.from ? H.from(x) : one ? '' : H.pjName(x.project || '')].filter(Boolean).join(', '))}${doc ? ` ${doc}` : ''}</small>${o.from ? `<small class="b">from ${esc(o.from)}</small>` : ''}${o.dup ? `<small class="b ql-dup">Two prices from this haulier${x.quoteDate && H.day ? `, this one of ${H.day(x.quoteDate)}` : ''}</small>${H.twice ? H.twice(w) : ''}` : ''}</span>
      <span class="v">${H.when ? H.when(x) : `<span class="ql-pill t-${{ valid: 'ok', soon: 'soon', future: 'later', expired: 'end' }[w.st] || 'none'}">${esc(H.stWords(x).replace(' \u00b7 ', ', '))}</span>`}${H.askBtn && !o.sub ? H.askBtn(x) : ''}</span>
      <span class="g">${w.rate && !off && H.canJob && !H.head ? `<button type="button" class="ql-btn sm" data-locjob="${esc(w.id)}" title="A job with this lorry and its price only">Start a job</button>` : ''}</span></div>`;
  }
  root.BMLocalQuotes = { rows, read, find, groups, page, lorry, title, drawing, lookOf, loadAt, sizeOk };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMLocalQuotes;
})(typeof window !== 'undefined' ? window : globalThis);
