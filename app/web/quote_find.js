/* BoilerMech 1D45 (asked) · which quotations of Quote Data are for a job: by its project number, or by where it goes, or by who receives it. One of them is
   enough ("Kulim" typed as the destination, or only the customer), and however each supplier writes the place: "Kulim, Kedah", "KULIM HI-TECH PARK",
   "Example Glove Sdn Bhd, 09000 Kulim", "Kuilm".

     BMQuoteFind.of(job, quote)      null, or {k, n, say}: k 'project' | 'trip' | 'to' | 'who' | 'near', n: how sure (100 … 40), say: the reason in words
     BMQuoteFind.list(job, quotes)   [{r, k, n, say}], the surest first
     BMQuoteFind.place(a, b)         how two places stand: 3 the same, 2 close by, 1 one is the state or country of the other, 0 another place
     BMQuoteFind.one(a, b)           for comparing prices: one town, not the one beside it
     BMQuoteFind.who(a, b)           are two names the same company or site
   job: {project, origin, destination, customer, site}; quote: a quote record. Without the list of places (bm_places_data.js) the words decide. */
(function (root) {
  'use strict';
  const LAW = 'SDN BHD BERHAD SENDIRIAN PTE LTD LIMITED PLT ENTERPRISE TRADING HOLDINGS HOLDING GROUP COMPANY CORPORATION RESOURCES INDUSTRIES INDUSTRY INDUSTRIAL PT CV TBK INC LLC CO M THE AND OF DAN'.split(' ');
  const TRADE = new Set('PALM OIL MILL MILLS KILANG SAWIT KELAPA LADANG ESTATE PLANT PLANTATION FACTORY WORKS SITE PROJECT GLOVE GLOVES RUBBER LATEX FOOD FOODS STEEL BIOMASS ENERGY POWER PRODUCTS MANUFACTURING ENGINEERING GLOBAL PRIMA JAYA MAJU UNITED ASIA MALAYSIA INDONESIA EXAMPLE WAREHOUSE YARD PREMISES VENDOR'.split(' '));
  // words that many places begin with: "Batu Pahat" and "Batu Gajah" are two towns
  const LAND = new Set('BATU BUKIT SUNGAI KUALA KOTA TANJUNG TELUK PARIT PASIR PADANG PULAU SIMPANG KAMPUNG BANDAR TAMAN SERI SRI ALOR AIR LUBUK GUNUNG HULU HILIR UTARA SELATAN TIMUR BARAT BHARU LAMA BESAR KECIL JALAN KAWASAN PERINDUSTRIAN LOT PORT JETTY TERMINAL PELABUHAN WHARF CITY TOWN NORTH SOUTH EAST WEST CENTRAL NEW SAN HO CHI PHASE FASA ZON ZONE FREE HI TECH PARK LADANG'.split(' '));
  const STATE = { JOHOR: 0, KEDAH: 1, KELANTAN: 2, MELAKA: 3, 'NEGERI SEMBILAN': 4, PAHANG: 5, PENANG: 6, PERAK: 7, PERLIS: 8, SABAH: 9, SARAWAK: 10, SELANGOR: 11, TERENGGANU: 12, 'KUALA LUMPUR': 13, LABUAN: 14, PUTRAJAYA: 15 };
  const FOLD = [[/\bPULAU PINANG\b|\bP PINANG\b/g, 'PENANG'], [/\bM[AE]LL?AA?[CK]{1,3}A\b/g, 'MELAKA'], [/\bJOHORE\b/g, 'JOHOR'], [/\bN SEMBILAN\b|\bNS\b|\bN9\b/g, 'NEGERI SEMBILAN'], [/\bTANJONG\b|\bTG\b|\bTJ\b/g, 'TANJUNG'], [/\bSG (?=[A-Z]{3})/g, 'SUNGAI '], [/\bSUNGEI\b/g, 'SUNGAI'],
    [/\bBKT\b/g, 'BUKIT'], [/\bKG\b/g, 'KAMPUNG'], [/\bTELOK\b|\bTLK\b/g, 'TELUK'], [/\bAYER\b/g, 'AIR'], [/\bKOTA BA(?:HA?)?RU\b|\bKOTA BAHRU\b/g, 'KOTA BHARU'], [/\bJOHOR BA(?:HA)?RU\b|\bJOHOR BHARU\b|\bJB\b/g, 'JOHOR BAHRU'], [/\bPERAI\b/g, 'PRAI'], [/\bALOR STAR\b/g, 'ALOR SETAR'],
    [/\bPKG\b|\bPELABUHAN KLANG\b|\bPORT KELANG\b/g, 'PORT KLANG'], [/\bBKH\b/g, 'BUKIT KAYU HITAM'], [/\bKL\b/g, 'KUALA LUMPUR'], [/\bKCH\b/g, 'KUCHING'], [/\bBTU\b/g, 'BINTULU'], [/\bHCMC\b|\bHOCHIMINH\b|\bSAIGON\b/g, 'HO CHI MINH'], [/\bKALTIM\b/g, 'KALIMANTAN TIMUR'], [/\bSRI\b/g, 'SERI'], [/\bULU\b/g, 'HULU']];
  const kept = new Map(), keep = (k, f) => { if (kept.has(k)) return kept.get(k); if (kept.size > 9000) kept.clear(); const v = f(); kept.set(k, v); return v; };
  /** capitals, no signs, the usual spellings one way */
  const norm = v => keep('n|' + v, () => { let t = String(v == null ? '' : v).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim(); for (const [rx, to] of FOLD) t = t.replace(rx, to); return t.replace(/\s+/g, ' ').trim(); });
  const ours = v => /\bBOILER ?MECH\b|\bBSB\b|\bSUBANG\b|\bPORT KLANG\b|\bKLANG\b|\bWEST ?PORT\b|\bNORTH ?PORT\b|\bSHAH ALAM\b|\bPULAU INDAH\b/.test(norm(v)) && !/\bPT\b|\bINDONESIA\b/.test(norm(v));

  /* ── the towns that are known ── */
  let index = null, from = null;
  function towns() {
    const D = root.BM_PLACES_DATA; if (index && from === D) return index; from = D; index = { by: new Map(), states: (D && D.states) || [], local: (D && D.local) || 16, long: 1 };
    const lands = index.lands = new Set(((D && D.states) || []).map(norm).concat('MALAYSIA')), both = n => { const m = /\(([A-Z][^)]*)\)/.exec(n), out = [norm(n.replace(/\(.*\)/, ''))]; if (m && !lands.has(norm(m[1]))) out.push(norm(m[1])); return out; };      // "KLIA (Kuala Lumpur International Airport)" has two names
    for (const r of (D && D.p) || []) for (const n of [r[0], ...(r[5] || [])]) for (const k of both(String(n))) { if (k.length < 4 || LAND.has(k) || TRADE.has(k)) continue; const L = index.by.get(k) || []; L.push({ n: r[0], lat: r[1], lon: r[2], st: r[4], q: r[3][0] === 'q' }); index.by.set(k, L); index.long = Math.max(index.long, k.split(' ').length); }
    kept.clear(); return index;
  }
  /** the towns, the state and the country a text names, the parts that are a company's name left out when there is another: {T: [[{lat, lon, st}, …], …], st, words} */
  function told(v) {
    return keep('t|' + v, () => {
      const X = towns(), part = String(v == null ? '' : v).split(/[,;\n\u00b7]|\s[-\u2013\u2014]\s/).map(p => norm(p)).filter(Boolean), park = p => /\b(?:INDUSTRIAL (?:PARK|ESTATE|AREA|ZONE)|(?:HI ?TECH|TECHNOLOGY|BUSINESS|HALAL|LOGISTICS?) PARK|KAWASAN (?:PERINDUSTRIAN|INDUSTRI)|FREE (?:TRADE|INDUSTRIAL) ZONE)\b/.test(p) && !/\b(?:SDN|BHD|LTD|LIMITED|PLT)\b/.test(p),      // 1D52: "Alor Gajah Industrial Park" is a place, not a company
        firm = p => !X.lands.has(p) && !park(p) && (/^(PT|CV) /.test(p) || p.split(' ').some(w => LAW.includes(w) && w.length > 2) || p.split(' ').some(w => TRADE.has(w)));      // the part "Indonesia" is no company
      const read = p => { const w = p.split(' '), out = []; let rest = []; for (let i = 0; i < w.length;) { let hit = null; for (let n = Math.min(X.long, w.length - i); n > 0; n--) { const k = w.slice(i, i + n).join(' '), L = X.by.get(k); if (L) { hit = { L, n, k }; break; } } if (hit) { out.push(hit); i += hit.n; } else { rest.push(w[i]); i++; } } return { out, rest }; };
      let st = null; for (const p of part) for (const k of Object.keys(STATE)) if ((' ' + p + ' ').includes(' ' + k + ' ')) st = STATE[k];
      // "Butterworth, Penang": Penang is the state there; alone it is a town too
      const R = part.map(p => ({ p, firm: firm(p), ...read(p) })), towns1 = L => { const H = L.flatMap(r => r.out), own = H.filter(h => !(h.k in STATE)); return (own.length ? own : H.filter(h => /^(KUALA LUMPUR|MELAKA|PENANG|LABUAN|PUTRAJAYA)$/.test(h.k))).map(h => h.L); };
      let T = towns1(R.filter(r => !r.firm)); if (!T.length) T = towns1(R);
      // 1D52: "Padnag Besar", "Butterwroth": no town of that name, and only one that is a letter away
      if (!T.length) for (const r of R) if (!r.firm && !r.out.length && !X.lands.has(r.p) && !(r.p in STATE)) { const p = r.p.replace(/\b\d+\b/g, ' ').replace(/^(?:SITE AT|SITE|TO|AT) /, '').replace(/\s+/g, ' ').trim(); if (p.length < 6 || /\d/.test(p)) continue; const L = near(p); if (L) { T = [L]; break; } }
      const S0 = part.filter(p => p !== 'MALAYSIA'), isState = part.length > 0 && S0.every(p => p in STATE) && !(/^(KUALA LUMPUR|LABUAN|PUTRAJAYA|MELAKA)$/.test(S0[0]) || S0.length > 1); if (isState) T = [];
      if (st != null) T = T.map(L => { const s = L.filter(x => x.st === st); return s.length ? s : L; });
      const own = p => p.split(' ').filter(w => w.length > 2 && !/^\d+$/.test(w) && !LAW.includes(w) && !LAND.has(w) && !TRADE.has(w) && !(w in STATE)), words = own(norm(v)), rest = R.filter(r => !r.firm && !X.lands.has(r.p)).flatMap(r => own(r.p));
      const far = X.states.slice(X.local).map(norm).filter(c => c.length > 3 && (' ' + norm(v) + ' ').includes(' ' + c + ' ')), nation = c => c.replace(/^SOUTHERN /, '');
      const land = new Set(far.length ? far.map(nation) : st != null || /\bMALAYSIA\b/.test(norm(v)) ? ['MALAYSIA'] : T.flat().map(t => t.st < X.local ? 'MALAYSIA' : nation(norm(X.states[t.st]))));
      return { T, st, isState, words, rest, name: R.filter(r => r.firm).map(r => r.p).join(' '), far, land };
    });
  }
  function near(p) { return keep('s|' + p, () => { let hit = null; for (const [k, L] of towns().by) { if (k[0] !== p[0] || Math.abs(k.length - p.length) > 1 || k.length < 6 || !slip(p, k)) continue; const m = L.filter(x => st0(x)); if (!m.length) continue; if (hit && !hit.some(a => m.some(b => km(a, b) < 12))) return null; hit = hit || m; } return hit; }); }
  const st0 = x => x.st < (index ? index.local : 16);      // in Malaysia only: abroad two towns are often a letter apart
  const km = (a, b) => { const r = Math.PI / 180, h = Math.sin((b.lat - a.lat) * r / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin((b.lon - a.lon) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };
  const geo = g => g && isFinite(g.lat) && isFinite(g.lon != null ? g.lon : g.lng) && g.lat !== null ? { lat: +g.lat, lon: +(g.lon != null ? g.lon : g.lng) } : null;
  /** one letter more, one less, one other, two that changed places — in a word of five letters or more */
  function slip(a, b) { const n = a.length, m = b.length; if (Math.min(n, m) < 5 || Math.abs(n - m) > 1) return false; let i = 0; while (i < n && i < m && a[i] === b[i]) i++; if (i < 1) return false; return a.slice(i + 1) === b.slice(i + 1) || a.slice(i) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2); }
  const like = (a, b) => a === b || slip(a, b), starts = (typed, w) => typed.length >= 3 && w.startsWith(typed);

  /** how two places stand to each other (typed: a is what somebody is typing: "kul" is Kulim) → {n: 3 … 0, km} */
  function place(a, b, ga, gb, typed) {
    const x = norm(a), y = norm(b); if (!x || !y) return { n: 0 }; if (x === y) return { n: 3, km: 0 }; const A = told(a), B = told(b), g = geo(ga), h = geo(gb);
    if (g && h) { const d = km(g, h), at = ((B.T[0] || [])[0] || {}).n || ''; if (d < 12) return { n: 3, km: d, at }; if (d < 45) return { n: 2, km: d, at }; if (d > 150 && A.T.length && B.T.length) return { n: 0, km: d }; }
    // the towns both name: the nearest pair
    const P = A.T.length ? A.T.flat() : g ? [g] : [], Q = B.T.length ? B.T.flat() : h ? [h] : []; let near = null;
    let at = ''; for (const p of P) for (const q of Q) { const d = km(p, q); if (near == null || d < near) { near = d; at = q.n || p.n || ''; } }
    if (near != null) { if (near < 12) return { n: 3, km: near, at }; if (A.T.length && B.T.length) return near < 45 ? { n: 2, km: near, at } : { n: 0, km: near }; }
    // two countries: another place, also when only one of the towns is in the list
    if (A.land.size && B.land.size && ![...A.land].some(c => B.land.has(c))) return { n: 0, km: 9999 };
    if (A.isState || B.isState) { const s = A.isState ? A.st : B.st, o = A.isState ? B : A; if (s != null && o.st === s && !o.words.length) return { n: 3 };      // "Penang" and "Penang Port"
      const st = new Set([o.st, ...o.T.flat().map(t => t.st)]); if (s == null) return { n: st.size && [...st].some(v => v != null && v < 16) ? 1 : 0 }; return { n: st.has(s) ? 1 : 0 }; }
    // a country, or a place abroad that the list does not have
    if (A.far.length && !A.words.filter(w => !A.far.some(c => c.split(' ').includes(w))).length) return { n: B.far.some(c => A.far.includes(c)) || B.T.flat().some(t => A.far.includes(norm(towns().states[t.st]))) ? 1 : 0 };
    if (A.T.length && B.T.length) return { n: 0 };
    // two companies: by their names. One place has a town that is known and the other text has none: every word of that text stands in the first
    // (or they stand in one town that the list does not have)
    if (A.name && B.name) { const [s, l] = A.rest.length <= B.rest.length ? [A.rest, B.rest] : [B.rest, A.rest]; return { n: who(A.name, B.name, typed) || s.length && s.every(w => l.some(v => like(w, v))) ? 3 : 0 }; }
    const V = A.words, W = B.words; if (!V.length || !W.length) return { n: typed && x.length >= 3 && (' ' + y).includes(' ' + x) ? 3 : 0 };
    const [s, l] = A.T.length && !B.T.length ? [W, V] : B.T.length && !A.T.length ? [V, W] : V.length <= W.length ? [V, W] : [W, V], exact = (A.T.length || B.T.length) && !!(s === V ? A : B).name;
    const hits = s.filter(w => l.some(v => (exact ? w === v : like(w, v)) || typed && s === V && starts(w, v))).length;
    if (hits === s.length) return { n: 3 }; const S = root.BMSmartSearch; if (typed && S && S.placeMatch) try { if (S.placeMatch(b, a, { box: true })) return { n: 2 }; } catch (_) { /* by the words above */ }
    return { n: 0 };
  }
  /** stricter than place() = 3, for comparing prices: the same town by its name ("Kulim Hi-Tech Park" and "Kulim"), not the town beside it (backend/place_same.py one_town) */
  function one(a, b) { const v = place(a, b); if (v.n !== 3 || !v.km || v.km <= 3) return v.n === 3; const A = told(a), B = told(b), lands = new Set([...A.far, ...B.far].flatMap(c => c.split(' '))); return A.words.some(w => B.words.includes(w) && !lands.has(w)); }
  /** the same company, mill or site: every word of the shorter name is in the longer one, and one of them is a name (not only "palm oil mill") */
  function who(a, b, typed) {
    const firm = v => told(v).name || v, near = (x, y) => x === y || x.length > 5 && slip(x, y);      // the company's part of "Vega Glove Sdn Bhd, Kulim"; "Damai" and "Dumai" are two
    const cut = v => norm(v).replace(/\bKILANG (?:KELAPA )?SAWIT\b/, 'PALM OIL MILL').replace(/\bKILANG\b/, 'MILL').replace(/\bLADANG\b/, 'ESTATE').split(' ').filter(w => w.length > 1 && !/^\d+$/.test(w) && !LAW.includes(w)), A = cut(firm(a)), B = cut(firm(b)); if (!A.length || !B.length) return false;
    const [s, l] = A.length <= B.length ? [A, B] : [B, A], own = w => w.length >= 3 && !TRADE.has(w) && !LAND.has(w) && !(w in STATE) && !towns().by.has(w);
    if (!s.some(own)) { const P = v => String(v == null ? '' : v).split(/[,;\n]/).map(x => cut(x).join(' ')).filter(Boolean), Q = P(b); return A.join(' ') === B.join(' ') || P(a).some(p => p.includes(' ') && Q.includes(p)); } return s.every(w => l.some(v => near(w, v) || typed && s === A && starts(w, v)));
  }

  /** the town of a place typed with a company and an address before it: "Example Glove Sdn Bhd, Lot 12, Kulim, Kedah" is Kulim there */
  function short(v) { const T = told(v).T, L = T.length ? T[T.length - 1] : null, n = L && L[0] ? L[0].n : ''; return n && has(v).length > n.length + 14 ? n : has(v); }
  /** 1D49: its own project number, one it was given in Quote Data as well, or the number of a job that took a price of it */
  const forNo = (no, r) => [r.project, ...(r.alsoFor || []), ...(r.usedFor || []).map(u => u.project)].some(n => n && sameNo(no, n));
  const PJ = () => root.BMProject, sameNo = (a, b) => PJ() ? PJ().same(a, b) : !!norm(a) && norm(a) === norm(b);
  const has = v => String(v == null ? '' : v).trim();
  /** the names a quotation gives to where it goes */
  const ends = r => [r.destination, r.consignee, r.pod].filter(has), begins = r => [r.origin, r.pol].filter(has);
  const top = L => L.reduce((m, x) => x.n > m.n || x.n === m.n && x.km != null && (m.km == null || x.km < m.km) ? x : m, { n: 0 });
  function of(job, r) {
    if (!job || !r) return null;
    if (has(job.project) && forNo(job.project, r)) return { k: 'project', n: 100, say: 'this project' };
    let o = has(job.origin), d = has(job.destination), og = job.originGeo, dg = job.destinationGeo, F = ends(r), G = begins(r), fg = r.destinationGeo, bg = r.originGeo;
    // goods that come to us: the other end is where they come from
    const inward = d && ours(d) && o && !ours(o); if (inward) { [o, d] = [d, o]; [og, dg] = [dg, og]; [F, G] = [G, F]; [fg, bg] = [bg, fg]; }
    if (d && ours(d)) d = '';                                            // our own yard at both ends says nothing
    let to = { n: 0 }; if (d) { const at0 = inward ? r.origin : r.destination, port = inward ? r.pol : r.pod, E = F.map((x, i) => ({ x, ...place(d, x, dg, i ? null : fg, true) })), main = E.find(v => v.x === at0);
      // where it goes decides, then its port; the same company in another town is another delivery
      to = top(E.filter(v => v.x === at0 || v.x === port)); if (main && main.n < 3 && main.km != null) to = to.n === 3 ? { n: 2, km: main.km, by: true } : main; }
    const home = !o || ours(o) && G.some(ours) || G.some((x, i) => place(o, x, og, i ? null : bg, true).n >= 2), away = !!o && !home;
    if (to.n === 3) return away ? { k: 'to', n: 60, say: 'same place, sent from elsewhere', at: to.at } : { k: 'trip', n: 80, say: o ? 'same trip' : 'same destination', at: to.at };
    // the same company somewhere else is another delivery
    if (d && to.n === 0 && to.km > 60) return null;
    const it = d ? short(d) : '', name = [job.site, job.customer, d && (told(d).name || !told(d).T.length) ? d : ''].find(v => has(v) && !/\bBOILER ?MECH\b|\bBSB\b/.test(norm(v)) && F.some(x => who(v, x, true)));      // our own name is on every paper
    if (name) { const its = has(r.consignee) && who(name, r.consignee, true) ? has(r.consignee) : has(name) === d ? 'the same company' : has(name);      // in the next town: perhaps their other factory, so it is said
      return to.km > 12 && !to.by ? { k: 'near', n: 50, at: to.at, say: `for ${its}, ${Math.round(to.km)} km from ${it}` } : { k: 'who', n: away ? 50 : 70, say: 'for ' + its }; }
    if (to.n === 2 && !away) return { k: 'near', n: 45, at: to.at, say: to.by ? 'by way of ' + it : to.km ? `${Math.round(to.km)} km from ${it}` : 'close to ' + it };
    if (to.n === 1 && !away) return { k: 'near', n: 40, say: 'in ' + it };
    return null;
  }
  /** a haulier's list with prices for several places (BMQuoteCalc.trips) has the project number of its paper on each of them: the project's one is the place the job goes
      to, the trip of the paper when the job does not say. → the others */
  function strays(job, quotes) {
    const by = new Map(), out = new Set(); for (const r of quotes || []) if (r.paperId) { const g = by.get(r.paperId) || []; g.push(r); by.set(r.paperId, g); }
    for (const g of by.values()) {
      if (g.length < 2 || !(job && has(job.project) && forNo(job.project, g[0]))) continue;
      const at = g.map(r => { const m = of({ ...job, project: '' }, r); return m ? m.n : 0; }), top1 = Math.max(...at), keep = top1 >= 60 ? at.map(n => n === top1) : g.map((r, i) => !i);
      g.forEach((r, i) => { if (!keep[i]) out.add(r); });
    }
    return out;
  }
  const RANK = { Valid: 0, Expired: 2, Withdrawn: 3 };
  /** 1D65 · the copies of one quotation for several projects are offered once: the one of the job's project, else the first one. A copy whose prices were changed stands for itself */
  function onceEach(L) {
    const key = r => `${r.copyOf || r.paperId || r.id}|${norm(r.origin)}|${norm(r.destination)}|${r.state}|${(r.lines || []).map(l => `${l.type}:${l.rate}:${l.currency || ''}:${l.uom || ''}`).join(',')}`, best = new Map();
    for (const x of L) { const k = key(x.r), b = best.get(k); if (!b || x.n > b.n || x.n === b.n && b.r.copyOf && !x.r.copyOf) best.set(k, x); }
    return L.filter(x => best.get(key(x.r)) === x);
  }
  function list(job, quotes) {
    const drop = strays(job, quotes);
    return onceEach((quotes || []).map(r => ({ r, m: r.state === 'Withdrawn' || drop.has(r) ? null : of(job, r) })).filter(x => x.m).map(x => ({ r: x.r, ...x.m })))
      .sort((a, b) => b.n - a.n || (RANK[a.r.state] || 0) + !!a.r.future - (RANK[b.r.state] || 0) - !!b.r.future || String(b.r.quoteDate || b.r.createdAt || '').localeCompare(String(a.r.quoteDate || a.r.createdAt || '')));
  }
  /** the list of places, asked for once (it is not on every page from the beginning) */
  let asked = null;
  function ready() { if (root.BM_PLACES_DATA) return Promise.resolve(true); if (asked) return asked; const P = root.BMPlaces; return asked = P && P.load ? P.load().then(() => true, () => false) : Promise.resolve(false); }
  root.BMQuoteFind = { of, list, strays, place: (a, b) => place(a, b).n, far: (a, b) => place(a, b).km, one, who, ours, ready, norm };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteFind;
})(typeof window !== 'undefined' ? window : globalThis);
