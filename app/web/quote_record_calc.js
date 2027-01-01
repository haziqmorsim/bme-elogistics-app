/* BoilerMech 1C85 — what a supplier's quotation comes to, fee by fee (Quote records, Start a job, the job's worksheet).
   A quote record's fees are rates per unit: per CBM, per W/M (the bigger of CBM and tonnes — 1 CBM = 1,000 kg), per KG,
   per TON, per B/L, per set, per shipment, per trip, per container, per day … with a minimum charge, a currency (and its
   exchange rate), SST or not, and whether it is charged always, only if incurred, at cost, or to be advised; an
   alternative (a tailgate truck instead of the normal one) is not counted.
     BMQuoteCalc.qty(line, cargo)       → how many units the cargo makes (cargo: {cbm, kg, trips, conts}; own — the
                                          quotation's own cargo; mine — a job's cargo on this quotation, see qty)
     BMQuoteCalc.amount(line, cargo)    → rate × qty × exchange rate, at least the minimum (MYR) — null when not counted
     BMQuoteCalc.estimate(rec, cargo)   → {sections:[{name, rows:[{line, qty, amount, counted}], total}], fees, sst, total, check}
     BMQuoteCalc.sections(rec)          → the fees under their headings, in the quotation's order
     BMQuoteCalc.unitWord(u) · condWord(c) · cargoOf(rec)
     BMQuoteCalc.loads(rec)             → what it is for: LCL, a 20ft, a 40ft, a 40HC … (1D22, below)
     BMQuoteCalc.routeLoads(recs)       → the same for the quotations of one route, side by side
     BMQuoteCalc.forLoad(rec, load)     → the quotation with the fees of one of them only ('20FT+40HC': of several)
   1C87 · how quotations are really written: a price for several of one thing ("2 x 40HC", "3 nos trailers" — the line's
   printed qty, used for the quotation's own cargo), a surcharge as a percentage of other fees ("BAF 12% of the ocean
   freight" — unit %, pctOf freight / all), a fee that is included in another price or free of charge (cond "incl"), and
   the kind of each fee (freight · port & handling · customs & documents · delivery & haulage · other) as read or as set. */
(function (root) {
  'use strict';
  const UNIT_WORD = { CBM: 'CBM', 'W/M': 'W/M', KG: 'kg', TON: 'ton', BL: 'B/L', SET: 'set', SHPT: 'shipment', TRIP: 'trip', CONT: 'container', DAY: 'day', HOUR: 'hour', LOT: 'lot', UNIT: 'unit', TXN: 'transaction', '%': '%' };
  const UNIT_HINT = { CBM: 'per cubic metre', 'W/M': 'per CBM or tonne, whichever is more (1 CBM = 1,000 kg)', KG: 'per kilogram', TON: 'per tonne', BL: 'per bill of lading', SET: 'per set', SHPT: 'per shipment', TRIP: 'per trip', CONT: 'per container', DAY: 'per day', HOUR: 'per hour', LOT: 'lump sum', UNIT: 'per unit', TXN: 'per transaction', '%': 'a percentage' };
  const COND_WORD = { '': 'Always', if: 'If incurred', cost: 'At cost', tba: 'To be advised', incl: 'Included' };
  const unitWord = u => UNIT_WORD[String(u || 'TRIP').toUpperCase()] || String(u || '').toLowerCase();
  const condWord = c => COND_WORD[c || ''] || '';
  const n = v => { const x = parseFloat(String(v == null ? '' : v).replace(/,/g, '')); return isFinite(x) ? x : null; };
  // units counted in pieces: a quotation's own price for several of them is its printed qty ("2 x 40HC", "3 trips")
  const COUNTED = /^(TRIP|CONT|UNIT|SET|BL|SHPT|DAY|HOUR|LOT|TXN)$/;
  /** the unit of a line; "per 40HC" is per container (1D22) */
  const unitOf = l => { const u = String((l && l.uom) || 'TRIP').toUpperCase().trim(); return /^(20|40|45)\s*'?\s*(FT|GP|DC|DV|HC|HQ|OT|FR|RF|RH)?\s*(CONTAINER)?$/.test(u) ? 'CONT' : u; };
  /** the cargo a record was quoted for (what its own estimate uses): its CBM and weight, and — 1C87 — the trips and the
   *  containers it priced (the most on one of its fees), so that other quotations are compared for as many. own: the
   *  record's own fees use their printed qty */
  function cargoOf(rec) {
    const c = (rec && rec.cargo) || {}; const most = u => Math.max(1, ...((rec && rec.lines) || [])
      .filter(l => !l.alt && !l.cond && unitOf(l) === u && n(l.qty) > 0).map(l => n(l.qty)));
    // 1D25: no volume or weight written for the cargo: the one a fee is charged for ("45.00 x 6.5 CBM")
    const charged = (...us) => Math.max(0, ...((rec && rec.lines) || []).filter(l => !l.alt && !l.cond && us.includes(unitOf(l)) && n(l.qty) > 0).map(l => n(l.qty) * (unitOf(l) === 'TON' ? 1000 : 1))) || null;
    return { cbm: n(c.cbm) || (n(c.kg) ? null : charged('CBM', 'W/M')), kg: n(c.kg) || (n(c.cbm) ? null : charged('KG', 'TON')), trips: most('TRIP'), conts: most('CONT'), own: (rec && rec.id) || true };
  }
  /** view: the quotation the line stands in. 1D22 · contsBy (what a job ships, {'20FT': 2, '40HC': 1}): a fee counts the containers of
   *  the sizes it is for */
  // 1D24: "Container haulage 40' | 1.000 UNIT", "Depot gate | 1 UNIT": charged for each container, whatever unit it is written in
  const PER_BOX = /haulage|\bdepot\b|\bgate\b|stuffing|\bthc\b|terminal\s+handling|lift\s*-?\s*o(?:n|ff)|\bseal\b|container\s+(?:wash|clean)/i;
  // 1D75: "Haulage RM 855.00 / trip" of a quotation for 3 containers: each container is a trip of its own (as quote_rows.py box_haul)
  const BOX_HAUL = /\b(?:haulage|trucking)\b|\bcontainer\b.*\b(?:transport\w*|delivery)\b/i, ROAD_ONLY = /\b(?:lorry|lori|\d+(?:\.\d+)?\s*-?\s*(?:t|tons?|tonnes?|tonners?))\b/i;
  const boxHaul = l => unitOf(l) === 'TRIP' && BOX_HAUL.test(String(l.type || '')) && !ROAD_ONLY.test(String(l.type || ''));
  const perBox = l => unitOf(l) === 'UNIT' && (boxes(l.type).length > 0 || PER_BOX.test(String(l.type || '')));
  /** 1D34 · air freight is charged on the bigger of the weight and the size: 1 CBM = 166.67 kg (the airlines' 1:6000). The kg of the size when it is
   *  the bigger one and the quotation has a price per kg, else null. The pages say it and the user decides */
  function airKg(rec, cbm, kg) {
    if (!rec || rec.mode !== 'Air' || !(cbm > 0) || !(kg > 0) || !(rec.lines || []).some(l => !l.cond && ['KG', 'TON'].includes(unitOf(l)))) return null;
    const v = Math.round(cbm * 10000 / 6) / 10; return v > kg ? v : null; }
  function qty(line, cargo, view) {
    cargo = cargo || {}; const u = !cargo.own && !cargo.mine && perBox(line) ? 'CONT' : unitOf(line); const cbm = n(cargo.cbm), kg = n(cargo.kg);
    if (u === 'CONT' && !cargo.own && cargo.contsBy && view) { const on = view.serves && view.serves.get(line) || (view.load ? view.load.split('+') : loads(view)), v = on.reduce((t, k) => t + (n(cargo.contsBy[k]) || 0), 0); if (v > 0) return v; }
    // the quotation itself: each fee for as many as it priced ("2 x 40HC"), else one — the trips and containers of the
    // cargo (the most priced on one fee) are for comparing other quotations with it
    // 1D25: a quantity written on a fee per CBM, W/M or kg counts too (a minimum of 2 W/M, another chargeable weight)
    if (cargo.own && u !== '%' && (n(line.qty) > 0 || COUNTED.test(u))) return n(line.qty) > 0 ? n(line.qty) : 1;
    // 1C87 · a job's cargo on the supplier's own quotation (cargo.mine): the trips and the containers the job says, else
    // the quotation's printed quantity ("crane × 2 days", "escort × 1 trip"); the job's CBM and weight for the rest
    if (cargo.mine && COUNTED.test(u)) { const said = u === 'TRIP' ? n(cargo.trips) : u === 'CONT' ? n(cargo.conts) : null;
      if (said > 0) return said;
      // 1D26: "seal 10 x RM 12" of a paper for 10 containers follows the containers the job ships
      if (n(cargo.conts) > 0 && n(line.qty) > 1 && view && u !== 'TRIP' && u !== 'DAY' && u !== 'HOUR' && cargoOf(view).conts === n(line.qty)) return n(cargo.conts);
      if (n(cargo.conts) > 0 && view && boxHaul(line) && view.mode === 'FCL' && cargoOf(view).conts === (n(line.qty) || 1)) return n(cargo.conts);
      return n(line.qty) > 0 ? n(line.qty) : 1; }
    if (u === 'CBM') return cbm != null ? cbm : 1;
    if (u === 'W/M') { const w = Math.max(cbm || 0, kg != null ? kg / 1000 : 0); return w > 0 ? Math.round(w * 1000) / 1000 : 1; }
    if (u === 'KG') return kg != null ? kg : 1;
    if (u === 'TON') return kg != null ? Math.round(kg / 10) / 100 : 1;
    if (u === 'TRIP') return Math.max(n(cargo.trips) || 1, boxHaul(line) ? n(cargo.conts) || 1 : 1);
    if (u === 'CONT') return n(cargo.conts) || 1;
    if (u === '%') return null;
    // 1D24: for another quantity a crane of 2 days stays 2 days; "seal 10 x RM 12" of a paper for 10 containers follows the containers
    if (cargo.each && COUNTED.test(u) && n(line.qty) > 0) { const c = view ? cargoOf(view) : null, many = c ? Math.max(c.conts, c.trips) : 1; return many > 1 && n(line.qty) === many ? Math.max(n(cargo.conts) || 1, n(cargo.trips) || 1) : n(line.qty); }
    return 1;
  }
  /** what the line comes to in MYR, at least its minimum; null for a line not counted (if incurred, at cost, to be
   *  advised, an alternative, a percentage, no rate) */
  function amount(line, cargo, force, view) {
    if (!line || (!force && (line.cond || line.alt))) return null;
    const r = n(line.rate); if (r == null || r === 0) return null; const q = qty(line, cargo, view); if (q == null) return null;
    const fx = line.currency && line.currency !== 'MYR' ? (n(line.fx) || null) : 1; if (fx == null) return null;
    if (r < 0) return Math.round(r * q * fx * 100) / 100;   // 1C87: a discount — a deduction, no minimum
    const mn = n(line.min) || 0;
    return Math.round(Math.max(r * q * fx, mn * fx) * 100) / 100;
  }
  /** the fees under their headings, in order; a heading not written is "Charges" */
  function sections(rec) {
    const out = []; const at = new Map();
    for (const line of (rec && rec.lines) || []) { const name = String(line.section || '').trim() || 'Charges';
      if (!at.has(name)) { at.set(name, out.length); out.push({ name, lines: [] }); } out[at.get(name)].lines.push(line); }
    return out;
  }
  /** a percentage line ("BAF 12% of the ocean freight", "surcharge 10% on all charges") on the fees it is a share of:
   *  pctOf "freight" (the default) — the freight fees, "all" — every other fee; "value" (of the goods) is not counted */
  function pctOn(line) { const o = String((line && line.pctOf) || 'freight').toLowerCase(); return o === 'all' || o === 'value' ? o : 'freight'; }
  /** 1D27 · the currencies of the prices that cannot be counted, as what 1 of it is in RM is not typed: a quotation of USD 2,150 a
   *  container without the rate came to its small RM fees alone, and was "the lowest" */
  function noFx(rec) { return [...new Set(((rec && rec.lines) || []).filter(l => l.currency && l.currency !== 'MYR' && n(l.rate) && !(n(l.fx) > 0) && !l.cond && !l.alt && String(l.uom || '').toUpperCase() !== '%').map(l => l.currency))]; }
  /* 1D33 · a price for each weight ("Air Freight — -45kg", "— +45kg", "— +100kg"): the one the cargo's weight (or CBM) falls in is
     charged, the others are alternatives. Without a weight, and when more than one is counted by the person, nothing is changed. */
  const STEP = /\s*(?:[—–:(]|\s-\s|\s(?=[-+<>≥≤]))\s*(?:(-|<|≤|below|under|less\s+than|up\s*to)|(\+|>|≥|above|over|more\s+than|from|min\.?))?\s*(\d[\d,]*(?:\.\d+)?)\s*(kgs?|k|cbm|m3|tonnes?|tons?|mt)?\s*(?:(?:-|–|to)\s*(\d[\d,]*(?:\.\d+)?)\s*)?(kgs?|k|cbm|m3|tonnes?|tons?|mt)?\s*(?:\+|&\s*above|and\s+above|up)?\s*\)?\s*$/i;
  function stepOf(l) {
    if (!l || l.cond || !/^(KG|CBM|TON|W\/M)$/.test(unitOf(l)) || !(n(l.rate) > 0)) return null; const t = String(l.type || ''), m = STEP.exec(t); if (!m || !(m[4] || m[6])) return null;
    const u = String(m[4] || m[6]).toLowerCase(), by = /^k/.test(u) ? 1 : /^(cbm|m3)/.test(u) ? 0 : 1000, v = Number(m[3].replace(/,/g, '')), w = m[5] ? Number(m[5].replace(/,/g, '')) : null, base = t.slice(0, m.index).trim(); if (!base) return null;
    return { base: String(l.section || '').trim().toLowerCase() + '|' + base.toLowerCase(), vol: !by, lo: (m[1] ? 0 : v) * (by || 1), hi: (m[1] ? v : w != null ? w : Infinity) * (by || 1), over: /^(>|above|over|more)/i.test(m[2] || '') };
  }
  function forCargo(rec, cargo) {
    const L = (rec && rec.lines) || []; if (!cargo || L.length < 2) return rec; const G = new Map();
    L.forEach((l, i) => { const s = stepOf(l); if (s) { const k = s.base + '|' + s.vol; (G.get(k) || G.set(k, []).get(k)).push({ i, l, ...s }); } });
    const put = new Map();
    for (const g of G.values()) {
      const w = g[0].vol ? n(cargo.cbm) : n(cargo.kg); if (g.length < 2 || !(w > 0) || g.filter(x => !x.l.alt).length !== 1 || g.some(x => n(x.l.qty) > 0)) continue;
      const by = g.slice().sort((a, b) => a.lo - b.lo), on = by.filter(x => (x.lo < w || x.lo === w && !(x.over && by.some(y => y.hi === w))) && (w < x.hi || x.hi === Infinity || w === x.hi && !by.some(y => y.lo === w && !y.over))).pop() || (w < by[0].lo ? by[0] : by.filter(x => x.lo <= w).pop());
      if (on && on.l.alt) for (const x of g) put.set(x.i, x === on);
    }
    return put.size ? relined(rec, (l, i) => put.has(i) && !!l.alt === put.get(i) ? { ...l, alt: !put.get(i) } : l) : rec;
  }
  /** the quotation with some of its fees changed; which load each is for (forLoad) goes along */
  function relined(rec, to) { const s = rec.serves, m = s && new Map(); const lines = rec.lines.map((l, i) => { const v = to(l, i); if (m && s.has(l)) m.set(v, s.get(l)); return v; }); return { ...rec, lines, ...(m ? { serves: m } : {}) }; }
  /** 1D33 · the quotation with what 1 USD (…) is in RM where the paper does not say it: withFx(rec, {USD: 4.45}) */
  function withFx(rec, fx) { const need = noFx(rec).filter(c => n(fx && fx[c]) > 0); return need.length ? relined(rec, l => need.includes(l.currency) && !(n(l.fx) > 0) ? { ...l, fx: n(fx[l.currency]) } : l) : rec; }
  /** 1D41 · the SST of the fees marked, in per cent of them: sstShare is the part of the price that carries it ("6% on the FOB cost at RM 35
   *  per RT" of a rate of RM 810) — as quote_changes.sst_rate */
  function sstRate(rec) { const s = n(rec && rec.sstShare); return (n(rec && rec.sstPercent) || 0) * (s > 0 && s < 1 ? s : 1); }
  function estimate(rec, cargo) {
    const whole = rec; cargo = cargo || cargoOf(rec); rec = forCargo(rec, cargo); const said = n(rec && rec.sstPercent) || 0, pct = sstRate(rec);
    // another quotation's cargo: as many trips and containers, but not its printed quantities
    if (cargo.own && cargo.own !== true && !(rec && rec.id === cargo.own)) cargo = { ...cargo, own: false };
    if (cargo.mine && cargo.mine !== true && !(rec && rec.id === cargo.mine)) cargo = { ...cargo, mine: false };
    let fees = 0, sst = 0, missing = 0;
    const secs = sections(rec).map(sec => ({ name: sec.name, rows: sec.lines.map(line => { const a = amount(line, cargo, false, rec);
      return { line, qty: qty(line, cargo, rec), amount: a, counted: a != null }; }) }));
    // 1C87: then the percentages, on the fees counted above
    const all = secs.flatMap(sec => sec.rows);
    for (const row of all) { const l = row.line;
      if (String(l.uom || '').toUpperCase() !== '%' || l.cond || l.alt || !(n(l.rate) > 0)) continue;
      const on = pctOn(l); if (on === 'value') continue;
      const base = all.filter(r => r !== row && r.counted && String(r.line.uom || '').toUpperCase() !== '%' && (on === 'all' || bucketOf(r.line, rec) === 'freight'))
        .reduce((t, r) => t + r.amount, 0);
      if (base > 0) { row.amount = Math.round(n(l.rate) / 100 * base * 100) / 100; row.counted = true; row.base = Math.round(base * 100) / 100; } }
    for (const sec of secs) { let total = 0;
      for (const row of sec.rows) { const line = row.line;
        if (row.counted) { total += row.amount; fees += row.amount; if (line.sst) sst += row.amount * pct / 100; }
        else if (!line.cond && !line.alt) missing++; }
      sec.total = Math.round(total * 100) / 100; }
    fees = Math.round(fees * 100) / 100; sst = Math.round(sst * 100 + 1e-6) / 100;
    const total = Math.round((fees + sst) * 100) / 100;
    // the supplier's own total, when written, against what the fees read come to (for the quote's own cargo only)
    const qt = (rec && rec.quotedTotal) || {}; let theirs = n(qt.total) != null ? n(qt.total) : n(qt.before);
    const mine = n(qt.total) != null ? total : fees;
    const near = v => Math.abs(v - theirs) <= Math.max(1, theirs * 0.005);
    // 1D27: a paper all in USD prints its total in USD too
    const cs = [...new Set(all.filter(r => r.counted && n(r.line.rate) > 0 && String(r.line.uom || '').toUpperCase() !== '%').map(r => r.line.currency && r.line.currency !== 'MYR' ? r.line.currency + ' ' + n(r.line.fx) : 'MYR'))], fx1 = cs.length === 1 && cs[0] !== 'MYR' ? n(cs[0].split(' ')[1]) : 0;
    let cur = ''; if (theirs != null && fx1 > 0 && !near(mine)) { const was = theirs; theirs = Math.round(was * fx1 * 100) / 100; if (near(mine)) cur = cs[0].split(' ')[0]; else theirs = was; }
    let check = theirs != null ? { theirs, mine, diff: Math.round((mine - theirs) * 100) / 100, ok: near(mine), ...(cur ? { cur } : {}) } : null;
    // 1C87: a charge written only in their terms that every shipment pays is counted here; their printed total may leave it out
    if (check && !check.ok) {
      let extra = 0;
      for (const row of all) { const l = row.line;
        if (row.counted && l.from === 'terms' && !l.cond && !l.alt) extra += row.amount * (n(qt.total) != null && l.sst ? 1 + pct / 100 : 1); }
      extra = Math.round(extra * 100) / 100;
      if (extra > 0 && near(mine - extra)) { check.ok = true; check.terms = Math.round((mine - theirs) * 100) / 100; }
    }
    // 1D41: with fees hidden for now the rest cannot come to their total: it is looked at with them
    if (check && !check.ok && ((whole && whole.hiddenLines) || []).length) {
      const f = estimate({ ...whole, lines: [...whole.lines, ...whole.hiddenLines], hiddenLines: null }, cargo); if (f.check && f.check.ok) check = { ...f.check, hidden: Math.round((f.total - total) * 100) / 100 };
    }
    return { sections: secs, fees, sst, total, sstPercent: said, sstPart: pct < said, missing, check, noFx: noFx(rec) };
  }
  /* 1C85 · the kind of a fee, to compare quotations that list different fees: each fee by its kind (quote_aligner.js
     families), else by its words and its heading. */
  const BUCKETS = [['freight', 'Freight & surcharges'], ['port', 'Port & handling'], ['docs', 'Customs & documents'], ['haul', 'Delivery & haulage'], ['other', 'Other fees']];
  const KINDS = new Set(BUCKETS.map(b => b[0]));
  const FAM = { freight: /^(OCEAN_FREIGHT|AIR_FREIGHT|BUNKER|LSF|LSS|RATE_RESTORATION|CMC|CHANNEL|RECOVERY|THC_INCREASE|ECRS|ADJUSTMENT|WAR_CONGESTION|PEAK_GRI|VGM)$/,
    port: /^(THC|CLEANING|CFS_LCL|HANDLING_ADMIN|GATE_DEPOT|STUFFING|PORT_CHARGES|STORAGE|SEAL)$/,
    docs: /^(CUSTOMS|DOCUMENTATION|BILL_OF_LADING|DELIVERY_ORDER|PERMIT_ESCORT|SURVEY_INSPECTION|TAX|EDI|COURIER)$/, haul: /^(HAULAGE|CRANE|TOLL|WAITING)$/ };
  // 1C87 · words of each kind beyond the fee families — English and Malay, as quotations write them
  const W_OTHER = /fumigat|insurance|insurans|ispm|phyto|cancel|batal|penalt|bank\s+charge|admin\s+for\s+payment|discount|rebate|potongan|diskaun/i;
  const W_ALLIN = /\ball[\s-]*in\b|door[\s-]*to[\s-]*(door|port)|port[\s-]*to[\s-]*door|\bd2d\b|\bdtd\b|\bddp\b|\bdap\b\s+rate|total\s+package|lump\s*sum\s+(rate|price)\s+for\s+(the\s+)?shipment/i;
  const W_HAUL = /transport|haulage|lorry|lorries|truck|trailer|flatbed|low\s*-?(bed|loader)|prime\s+mover|deliver|pick[\s-]*up|collection|cartage|tipper|wheeler|\b\d{1,2}\s*-?\s*(t|ton|tonne)s?\b.*\b(lorry|truck)|crane|forklift|rigg|lifting|hiab|mobili[sz]|demobili[sz]|manpower|man\s*power|labou?r|worker|unload|offload|loading|escort\s+vehicle|waiting|standby|toll|overnight|pengangkutan|\blori\b|\btrak\b|treler|hantar|penghantaran|memunggah|punggah|\bmuat\b|pekerja|buruh|menunggu|\btol\b|kren|low(?:er)?\s*-?\s*(?:bed|boy|loader)|\blo\s*-\s*(?:bed|loader)|\bl\s*\/\s*loader|\bvans?\b|(?:step|drop)\s*-?\s*deck|self\s*-?\s*loader|side\s*-?\s*(?:loader|lifter)|tilt\s*-?\s*(?:tray|bed)|car\s*carrier|curtain\s*-?\s*sid|multi\s*-?\s*axle|\btanker\s*\d|flat\s*-?\s*bed|\bplatform\s*(?:lorr|truck|trailer|\d)|^\s*platform\b|\d\s*(?:t|ft|ton)\s*platform/i;
  const W_DOCS = /custom|kastam|declar|pengisytiharan|borang|document|dokumen|permit|lesen|licen[cs]e|\bk[1-9]\b|smk|forwarding|agency|ejen|miti|micci|sirim|endorse|cpc|certificate|sijil|\bcoo\b|form\s+[a-z]\b|\bb\s*\/\s*l\b|bill\s+of\s+lading|way\s*bill|\bawb\b|\bd\s*\/\s*o\b|delivery\s+order|\bedi\b|manifest|telex|courier|duty|duti|cukai|\btax\b|\bc\s*\/\s*o\b|\bhs\s+code\b|late\s+(doc\w*\s+)?submission/i;
  const W_PORT = /terminal|\bthc\b|handling|pengendalian|depot|gate|cfs|warehouse|gudang|storage|simpanan|stuff|port\s+(charge|due)|pelabuhan|wharf|berth|attendance|removal|lift\s*(on|off)|lolo|seal|demurrage|detention|plug|reefer|scanning|\bweigh(ing|bridge)?\b|pallet|handover|\beir\b/i;
  // 1D32: what belongs to the lorry although its name says fuel, detention, permit or survey
  const ROAD_FEE = /^\s*(haulage|transport\w*|trucking|lorry|inland)\b.*\b(fuel|surcharge)\b|\b(trailer|lorry|truck|prime\s+mover)\s+detention\b|\b(extra|additional)\s+drops?\b|\blast[\s-]*mile\b|\bcross[\s-]*dock|\bshunt|\btransfer\s+to\s+(the\s+)?yard\b|\bescort\b|\bjpj\b|\broad\s+permit\b|\broute\s+survey\b|\bsurvey\s+of\s+route\b/i;
  const W_FREIGHT = /freight|tambang|\bbaf\b|\bcaf\b|\blss\b|\blsf\b|bunker|fuel|surcharge|\bgri\b|peak\s+season|\bpss\b|vessel|shipping\s+line|sea\s+transport|ocean|air\s+cargo|imbalance|\bcic\b|security\s+fee|\bets\b|emission|\bcanal\b/i;
  const TYPE_KIND = {}; for (const [k, L] of Object.entries({ freight: 'IMBALANCE CANAL EMISSION EMERGENCY_SURCHARGE DG_SURCHARGE FREIGHT_RATE_SURCHARGE SABAH_SURCHARGE ALL_IN', port: 'AIRPORT FOB_PACKAGE LOCAL_CHARGES LOCAL_CONTAINER_HANDLING BREAKBULK WAREHOUSE_HANDLING FREE_ZONE',
    docs: 'AIR_WAYBILL CERTIFICATE_OF_ORIGIN CERTIFICATE_OF_CONFORMITY IMPORT_DUTY DG_SUBMISSION CARGO_TRACKING_NOTE', haul: 'EXTRA_DROP SHUNTING LOADING_UNLOADING REMOTE_AREA' })) for (const t of L.split(' ')) TYPE_KIND[t] = k;
  const typeOf = t => { try { return root.BMFeeTypes && root.BMFeeTypes.classify ? root.BMFeeTypes.classify(t).types[0] || '' : ''; } catch (_) { return ''; } };
  /** the kind of a fee: the kind it was read or set as; else by its name (the fee families of quote_aligner.js, then the
   *  words above, English and Malay); a rate per CBM / W/M / ton from one place to another is the freight; else by its heading */
  function bucketOf(l, rec) {
    if (l && KINDS.has(l.kind)) return l.kind;
    // "T.H.C.", "D.O." — the letters together first
    const t = String((l && l.type) || '').replace(/\b([A-Za-z])\.([A-Za-z])\.(?:([A-Za-z])\.?)?/g, (m, a, b, c) => a + b + (c || '')), sec = String((l && l.section) || '').toLowerCase(), u = String((l && l.uom) || '').toUpperCase();
    let f = ''; try { f = root.BMQuoteAligner ? root.BMQuoteAligner.family(t) || '' : ''; } catch (_) { f = ''; }
    if (W_OTHER.test(t)) return 'other';
    // a vehicle or a vessel on its own ("20T 40ft", "10T 24ft", "Barge 300ft", "40HC"): a lorry is delivery & haulage, a
    // barge / landing craft / tug the freight, a container size the freight — or the haulage on a land quotation
    if (/\b(barge|landing\s+craft|\blct\b|tug|vessel\s+charter|charter)\b/i.test(t) && !W_HAUL.test(t)) return 'freight';
    if (/^\s*\d{1,3}(\.\d)?\s*-?\s*(t|ton|tons|tonne|tonnes)\b/i.test(t) || /\b\d{1,2}\s*-?\s*(ft|feet|')\s*(lorry|truck|trailer|flatbed)?\s*$/i.test(t) && /\b\d{1,3}\s*-?\s*(t|ton|tonne)s?\b/i.test(t)) return 'haul';
    if (/^\s*\d{2}\s*-?\s*(ft|feet|foot|['’])\W+((below|under|up\s*to|max\.?|<|\u2264)\s*)?\d{1,2}(\.\d)?\s*-?\s*(t|ton|tons|tonne|tonnes)\b/i.test(t)) return 'haul';      // "40 ft, below 22T"
    if (/^\s*(1\s*x\s*)?(20|40|45)\s*'?\s*(gp|dc|dv|hc|hq|fr|ot|rf|ft)?\s*'?\s*(container)?\s*$/i.test(t)) return rec && rec.mode === 'Land' ? 'haul' : 'freight';
    if (/^\s*(\d\s*x\s*)?\d{1,3}(\.\d)?\s*-?\s*(tonners?|footers?)\b|^\s*(1\s*x\s*)?(?!20|40|45)\d{2}\s*-?\s*(ft|feet|foot|['’])\s*($|(to|from|lorr(y|ies)|trucks?|trailers?)\b)/i.test(t) && !/hc|hq|\bgp\b|container/i.test(t)) return 'haul';      // 1D52: "24ft", "17 footer to port", "3 tonner": a lorry by its size
    if (/stevedor|tally|lashing/i.test(t)) return 'port';
    if (/^\s*(any\s+)?(other|others|misc\w*|sundr\w*|lain-lain)\b|\bincidental\s+charges?\b/i.test(t) && !f) return 'other';
    if (ROAD_FEE.test(t)) return 'haul';
    if (/^\s*agency\s*$|\bagen(cy|ts?)\s+(fees?|charges?)\b|customs?\s+agent|ejen/i.test(t)) return 'docs';
    if (W_ALLIN.test(t) && !/^(HAULAGE)$/.test(f)) return 'freight';
    if (/\b(ocean|sea|air|coastal|barge|marine)\s+freight\b|^\s*freight\b(?!\s+forward)/i.test(t)) return 'freight';
    if (/^(CBM|W\/M|TON|KG)$/.test(u) && /\b(to|ex)\b/i.test(t) && !W_HAUL.test(t) && !/^(THC|CFS_LCL|HANDLING_ADMIN|STORAGE)$/.test(f)) return 'freight';
    if (/escort\s+(vehicle|car)|pilot\s+(vehicle|car)/i.test(t)) return 'haul';
    if (/\b(permit|lesen|licen[cs]e)\b/i.test(t)) return 'docs';
    // 1D46: over-size cargo is a surcharge of the freight, or of the lorry, not a paper; a name no family knows goes by the kind of fee it is
    const ty = typeOf(t); if (/^(OOG|OVERLENGTH|OVERWEIGHT)$/.test(ty)) return rec && rec.mode === 'Land' ? 'haul' : 'freight';
    if (ty === 'AGENCY') return 'docs'; if (ty === 'TOLL') return 'haul';      // "Toll gate fee"
    for (const k of ['freight', 'port', 'docs', 'haul']) if (FAM[k].test(f)) return k;
    if (TYPE_KIND[ty]) return TYPE_KIND[ty];
    if (W_HAUL.test(t)) return 'haul';
    if (W_DOCS.test(t)) return 'docs';
    if (W_PORT.test(t)) return 'port';
    if (W_FREIGHT.test(t)) return 'freight';
    if (/freight|door to port|port to port|sea|ocean|vessel|shipping|air/.test(sec)) return 'freight';
    if (/deliver|haulage|transport|trucking|pengangkutan|site|lifting/.test(sec)) return 'haul';
    if (/custom|document|clearance|forwarding|kastam/.test(sec)) return 'docs';
    if (/terminal|handling|port|local charge|destination|origin/.test(sec)) return 'port';
    return 'other';
  }
  /** the kinds of fee a quotation says are in another of its prices or free of charge ("THC both ends, D/O and haulage
   *  included", "Documentation: FOC") — shown as Included, not as missing, when quotations are compared */
  function includedKinds(rec) {
    const out = new Set();
    for (const l of (rec && rec.lines) || []) {
      if (l.alt) continue;
      if (l.cond === 'incl') out.add(bucketOf(l, rec));
      for (const name of Array.isArray(l.incl) ? l.incl : []) out.add(bucketOf({ type: name }, rec));
    }
    return out;
  }
  /** 1D21 · the kinds of fee most of the other quotations of a comparison charge and this one says nothing about — a
   *  quotation of the ocean freight alone came out as "the lowest" beside the complete ones, without a word. others:
   *  [{ rec, by }]. An all-in price ("door to door") has no gaps. */
  function gaps(rec, by, others) {
    if (!others.length || ((rec && rec.lines) || []).some(l => l && !l.alt && W_ALLIN.test(String(l.type || '')))) return [];
    const inc = includedKinds(rec), has = (o, k) => o.by[k] > 0 || includedKinds(o.rec).has(k);
    return ['freight', 'port', 'docs', 'haul'].filter(k => !(by[k] > 0) && !inc.has(k) && others.filter(o => has(o, k)).length * 2 > others.length);
  }

  /* ── 1D22 · what a quotation is for. On one route some quotations are LCL and some for a container, and one paper often has a
     price for a 20ft, a 40ft and a 40HC side by side: one "Container" line for all of them added a 20ft to a 40HC. Every load
     has its own price now:
       LCL · 20FT 40FT 40HC 45HC · open top, flat rack, reefer · CONT (a container, its size not written)
       · LORRY 10T, LORRY 40ft, BARGE 300ft … (LORRY, BARGE: the size not written) · AIR · COURIER · OTHER
     A line says which load it is for in its name, its unit or its heading ("THC 40'", "per 20GP", "FCL 40HC"), or as set in the
     form (line.load; 'ALL' for every load). A line that says none is for all of them (the B/L fee). ── */
  const LOADS = [['LCL', 'LCL'], ['20FT', '20ft'], ['40FT', '40ft'], ['40HC', '40HC'], ['45HC', '45HC'], ['20OT', '20ft open top'], ['40OT', '40ft open top'], ['20FR', '20ft flat rack'], ['40FR', '40ft flat rack'],
    ['20RF', '20ft reefer'], ['40RF', '40ft reefer'], ['CONT', 'Container'], ['LORRY', 'Lorry'], ['BARGE', 'Barge'], ['AIR', 'Air'], ['COURIER', 'Courier'], ['OTHER', 'Other cargo']];
  const LOAD_AT = new Map(LOADS.map(([k], i) => [k, i])), LOAD_SHORT = new Map(LOADS);
  const isBoxLoad = k => /^(\d\d[A-Z]{2}|CONT)$/.test(k);
  const VEHICLE = /^(LORRY|BARGE)(?: ((?:\d x )?(?:\d+(?:\.\d+)?(?:T|ft))?) ?(crane|low loader|lowbed|platform|side loader|self loader|tipper|tanker|reefer|modular|step deck|extendable|curtain sider|box|open|high fence|van|trailer|lorry)?)?$/;
  const MANY = /(?:^|[^\d.,x\u00d7])([2-9])\s*(?:x|\u00d7|units?(?:\s+of)?|nos?\.?(?:\s+of)?)\s*(?:(?:low\s*-?\s*(?:loader|bed)s?|lorr(?:y|ies)|lori|trucks?|trailers?|cargo)\s+)*(?=\d{1,3}(?:\.\d)?\s*-?\s*(?:tonners?|tonnes?|tons?|mt\b|t\b|ft|feet|foot|['\u2019\u2032]))/i;   // 1D45: "2 x 10T lorry": the price of two together is not the price of one
  /* 1D53 (asked): "Tipper 10T" and "Lorry 10T" were one lorry, their prices one sum; a side loader, a curtain sider were no lorry at all. HARD: another vehicle, always apart.
     SOFT: the body of a lorry: a flatbed and a curtain sider are two only when one haulier has a price for each */
  const KIND_NAME = { crane: 'Lorry crane', 'low loader': 'Low loader', lowbed: 'Lowbed', platform: 'Platform', 'side loader': 'Side loader', 'self loader': 'Self loader', tipper: 'Tipper', tanker: 'Tanker lorry', reefer: 'Refrigerated lorry', modular: 'Multi-axle trailer', 'step deck': 'Step deck trailer',
    extendable: 'Extendable trailer', 'curtain sider': 'Curtain sider', box: 'Box lorry', open: 'Open lorry', 'high fence': 'High fence lorry', van: 'Van', trailer: 'Trailer', lorry: 'Lorry' };
  const LOWS = /\b(?:low(?:er)?\s*-?\s*(?:loader|bed(?:d?er)?|boy)|lo\s*-\s*(?:loader|bed)|l\s*\/\s*loader)s?\b/i, ODD = /(crane|low loader|lowbed|platform|side loader|self loader|tipper|tanker|reefer|modular|step deck|extendable|curtain sider|box|open|high fence|van)$/;
  const HARD = [['low loader', LOWS], ['crane', /\bhiab\b|\b(?:lorry|lori|truck)\s*(?:mounted\s*)?(?:with\s*)?crane\b|\bcrane\s*(?:lorry|truck)\b|\b(?:lorry|lori|truck)\b.*\bwith\s+(?:\d+\s*-?\s*t\w*\s+)?crane\b|\bboom\s*truck\b/i], ['side loader', /\bside\s*-?\s*(?:loader|lifter)s?\b/i], ['platform', /\bplatforms?\b|\bflat\s*-?\s*(?:bed|deck|top)s?\b/i],
    ['self loader', /\bself\s*-?\s*loaders?\b|\btilt\s*-?\s*(?:tray|bed|deck)s?\b|\bcar\s*carriers?\b|\btow\s*trucks?\b/i], ['tipper', /\btippers?\b|\btipping\s*(?:lorry|truck|trailer)\b|\bdump\s*(?:trucks?|lorr(?:y|ies))\b/i], ['tanker', /\btanker\b|\btank\s*(?:truck|lorry)\b/i],
    ['reefer', /\brefrigerated\b|\bchiller\s*(?:lorry|truck|van)\b|\breefer\s*(?:lorry|truck|van)\b|\b(?:frozen|cold)\s*(?:lorry|truck)\b/i], ['modular', /\bmulti\s*-?\s*axles?\b|\bmodular\b|\bhydraulic\s*(?:axles?|trailers?)\b|\bspmt\b/i], ['step deck', /\b(?:step|drop)\s*-?\s*(?:deck|frame)s?\b/i], ['extendable', /\bextend[ai]ble\b|\bextended\s*(?:trailer|lorry|truck|flat\s*-?\s*bed)\b|\btelescopic\s*trailer\b/i]];
  const SOFT = [['curtain sider', /\bcurtain(?:\s*-?\s*sid(?:e|er|ed))?s?\b|\btaut\s*-?\s*liners?\b|\bside\s*-?\s*curtain\b/i], ['high fence', /\bhigh\s*-?\s*(?:fence|side)[ds]?\b/i], ['open', /\bopen\s*-?\s*(?:lorry|truck|trailer|deck|body|cargo)\b/i], ['box', /\bbox\s*-?\s*(?:van|lorry|truck|body)\b|(?<!\bnot\s)\b(?:closed|covered|enclosed|canvas|canopy|panel)\b(?!\s*(?:by|under|in|for)\b)|\bwing\s*-?\s*van\b/i], ['van', /\bvans?\b/i]];
  const hardOf = t => { const s = String(t || ''), h = HARD.find(x => x[1].test(s)); return h ? h[0] : ''; }, softOf = t => { const s = String(t || ''), h = SOFT.find(x => x[1].test(s)); return h ? h[0] : ''; };
  /** what the lorry looks like: 'low loader', 'tipper', 'curtain sider' ... '' for a plain one */
  const bodyOf = l => { for (const v of [l && l.type, l && l.section]) { const k = hardOf(v) || softOf(v); if (k) return k; } return ''; };
  /** the family a load belongs to: LORRY for a LORRY 10T */
  const LORRY_SIZE = { 'LORRY 1T': '1T 10ft', 'LORRY 3T': '3T 14ft', 'LORRY 5T': '5T 17ft', 'LORRY 10T': '10T 24ft', 'LORRY 40ft': '20T 40ft' };
  const loadFam = k => String(k || '').split(/[ +]/)[0];
  /** "40HC", "Lorry 10T", "20ft + 40HC"; long: "40HC container" */
  /** 1D55 (asked): the kind of the lorry is always said: a lorry of 40 or 45 ft is a trailer */
  const plainName = k => /(?:^|[ T])4[05]ft$/.test(k) ? 'Trailer' : 'Lorry';
  const loadName = (k, long) => { if (String(k).includes('+')) return String(k).split('+').map(x => loadName(x)).join(' + ');
    if (LORRY_SIZE[k]) return plainName(k) + ' ' + LORRY_SIZE[k];         // 1D47 (asked): the tonnes and the feet together
    const v = VEHICLE.exec(k || ''); if (v && k.includes(' ')) return [v[1] === 'BARGE' ? 'Barge' : KIND_NAME[v[3]] || plainName(k), v[2]].filter(Boolean).join(' ');
    const w = LOAD_SHORT.get(k) || String(k || '').charAt(0) + String(k || '').slice(1).toLowerCase(); return long && /^(20FT|40FT|40HC|45HC)$/.test(k) ? w + ' container' : long && k === 'CONT' ? 'Container, size not written' : w; };
  const loadOrder = k => { const f = loadFam(k), v = VEHICLE.exec(k || ''), size = v && v[2] ? parseFloat(/[\d.]+(?=T|ft)/.exec(v[2])[0]) + (/ft$/.test(v[2]) ? 100 : 0) + (v[2].includes(' x ') ? .2 : 0) : 0; return (LOAD_AT.has(f) ? LOAD_AT.get(f) : LOADS.length) + (v ? size / 2000 + (v[3] ? .5 : 0) : 0); };
  /** 1D47 (asked): a haulier with a price for a lowbed and another for a low loader means two lorries: then the lowbed goes by its own name. Written alone, both words mean the same one */
  const isBed = l => { const s = [l.type, l.section].map(x => String(x || '')).find(x => /\b(?:low(?:er)?\s*-?\s*(?:loader|bed(?:d?er)?|boy)|lo\s*-\s*(?:loader|bed)|l\s*\/\s*loader)s?\b/i.test(x)) || ''; return s ? !/loader|\bboy\b|lowboy/i.test(s) : null; };
  const lowPair = L => { const own = (L || []).filter(l => l && (!l.cond || l.cond === 'tba') && (n(l.rate) > 0 || l.cond === 'tba')).map(isBed); return own.includes(true) && own.includes(false); };

  const MARK = "(?:['’′`´]|ft\\b|fts\\b|feet\\b|foot\\b|footers?\\b)", KIND_OF_BOX = '(?:gp|dc|dv|dry|std|hc|hq|high[\\s-]*cube|hi[\\s-]*cube|ot|open[\\s-]*top|fr|flat[\\s-]*rack|rf|rh|reefer)';
  const BOTH = new RegExp(`\\b(20|40)\\s*(?:and|&|\\/|,|\\+|-)\\s*(40|45)(?=\\s*-?\\s*(?:${MARK}|${KIND_OF_BOX}\\b))`, 'gi');          // "20/40GP", "20/40'"
  const GP_HC = new RegExp(`\\b40\\s*(${MARK})?\\s*(gp|dc|dv)?\\s*(?:and|&|\\/|,|\\+)\\s*(?:40\\s*${MARK}?\\s*-?\\s*)?(?:hc|hq)\\b`, 'gi');   // "40GP/HC", "40'/40'HC"
  const ONE_BOX = new RegExp(`(^|[^\\d.,])(20|40|45)(?:\\s*-?\\s*(${MARK}))?(?:\\s*-?\\s*(${KIND_OF_BOX})(?![a-z0-9]))?`, 'gi');
  const boxMemo = new Map();
  /** the container sizes a text names: 20FT, 40GP, 40HC, 45HC, 40OT …; '40' for a 40-foot container of no kind said */
  function boxes(text) {
    const s = String(text || ''); if (!/(20|40|45)/.test(s)) return []; let r = boxMemo.get(s); if (r) return r;
    const out = new Set(), t = s.replace(GP_HC, (m, mk, gp) => (gp ? '40GP ' : "40' ") + '40HC').replace(BOTH, "$1' $2");
    t.replace(ONE_BOX, (m, a, size, mark, kind) => { if (!mark && !kind) return m; const k = String(kind || '').toLowerCase().replace(/[\s-]+/g, '');
      out.add(/^(ot|opentop)$/.test(k) ? size + 'OT' : /^(fr|flatrack)$/.test(k) ? size + 'FR' : /^(rf|rh|reefer)$/.test(k) ? size + 'RF' : size === '45' ? '45HC' : size === '20' ? '20FT' : /^(hc|hq|highcube|hicube)$/.test(k) ? '40HC' : k ? '40GP' : '40'); return m; });
    r = [...out]; if (boxMemo.size > 4000) boxMemo.clear(); boxMemo.set(s, r); return r;
  }
  const MEASURED = /^(CBM|W\/M|RT|M3|KG|TON)$/, LCL_WORD = /\blcl\b|less\s+than\s+(?:a\s+)?(?:full\s+)?container/i, FCL_WORD = /\bfcl\b|full\s+container/i;
  /** the sizes one fee is for ([]: every size) */
  /** 1D51: "Low loader 30T 45ft" is a lorry of 45 feet, not a 45HC (beside a 40HC its price was left out of the job); "Lorry 20T 40ft" is not a 40ft container either */
  const BOX_KIND = new RegExp(`(20|40|45)\\s*(?:${MARK})?\\s*-?\\s*${KIND_OF_BOX}(?![a-z0-9])|container|\\bcntr`, 'i');
  const isLorry = t => { const s = String(t || ''); return (/\b(?:low(?:er)?\s*-?\s*(?:loader|bed(?:d?er)?|boy)|lo\s*-\s*(?:loader|bed)|l\s*\/\s*loader)s?\b/i.test(s) || ROAD.test(s) && TONS.test(s) || FEET.test(s) && TONS.test(s) && !/haulage/i.test(s)) && !BOX_KIND.test(s); };
  function boxesOf(l) {
    if (!l) return []; if (l.load) return l.load === 'ALL' || l.load === 'LCL' ? [] : [l.load === '40FT' ? '40GP' : l.load]; if (isLorry(l.type)) return [];
    for (const v of [l.type, l.uom, l.section, /(?:\bper|\/)\s*(?:20|40|45)/i.test(String(l.note || '')) ? l.note : '']) { const b = boxes(v); if (b.length) return b; }
    return [];
  }
  /* the vehicle a fee is for, in a quotation by road or by sea on a barge. "10 ton lorry" and "40ft trailer" on one paper are two
     prices to choose from, like a 20ft and a 40HC: added up they were a price of nothing. A low loader and a lorry with a crane are
     other vehicles; a crane or a forklift alone is an extra */
  const ROAD = /\blorr(?:y|ies)\b|\btrucks?\b|\btrailers?\b|\bprime\s*-?\s*movers?\b|\b(?:low(?:er)?\s*-?\s*(?:loader|bed(?:d?er)?|boy)|lo\s*-\s*(?:loader|bed)|l\s*\/\s*loader)s?\b|\bflat\s*-?\s*beds?\b|\bplatforms?\b(?!\s*(?:fee|charge|lift))|\bvans?\b|\btonners?\b|\bwheelers?\b|\bhiab\b|\btippers?\b|\bside\s*-?\s*(?:loader|lifter)s?\b|\bself\s*-?\s*loaders?\b|\btilt\s*-?\s*(?:tray|bed)s?\b|\bcar\s*carriers?\b|\bcurtain\s*-?\s*side(?:r|d)?s?\b|\b(?:step|drop)\s*-?\s*decks?\b|\bmulti\s*-?\s*axles?\b|\b(?:tanker|refrigerated)\s*(?:lorry|truck)?(?=\s*\d|$)/i,
    LIFT = /\bcranes?\b|\bfork\s*-?\s*lifts?\b|\bexcavators?\b|\bboom\s*lifts?\b/i, VESSEL = /\bbarges?\b|\blanding\s*crafts?\b|\blct\b|\bvessels?\b|\btugs?\b/i,
    FEET = /(?:^|[^\d.])(\d{2,3})\s*-?\s*(?:(?:ft|fts|feet|foot|footers?)\b|['’′])/i, TONS = /(?:^|[^\d.a-z])(\d{1,3}(?:\.\d)?)\s*-?\s*(?:tonners?|tonnes?|tons?|mt|t)(?![a-z])/i;
  /** 1D47 (asked) · a lorry goes by its class, whatever each haulier writes: "20T, 40ft", "40 ft, below 22T" and "20T" are the 40ft lorry; "10T, 24ft", "24 ft, below 10T" and
   *  "24ft" the 10T (the 40ft one is called 20T, loadName); 17 ft and 15 ft a 5T, 14 ft and 13 ft a 3T, 11 ft and 10 ft a 1T. A low loader and a lorry with a crane go by what is written */
  function lorryClass(f, w) { if (f === 40 && w && w < 15) return w + 'T 40ft'; if (f === 40 || f === 45) return f + 'ft'; if (w) return !f && w >= 20 && w <= 22 ? '40ft' : w + 'T'; return !f ? '' : f >= 22 && f <= 26 ? '10T' : f >= 15 && f <= 18 ? '5T' : f === 13 || f === 14 ? '3T' : f >= 9 && f <= 12 ? '1T' : f + 'ft'; }
  function vehicleOf(l, fam) {
    for (const t of [l && l.type, l && l.section]) { const s = String(t || ''), f = FEET.exec(s), w = TONS.exec(s);
      if (fam === 'BARGE') { if (VESSEL.test(s) && f) return +f[1] + 'ft'; continue; }
      if (l.cond && w && !f && /(?:[<\u2264]|\b(?:below|under|up\s*to|less\s+than))\s*\d+(?:\.\d+)?\s*-?\s*t|\bt(?:on(?:ne)?s?)?\s*(?:and|&|or)\s*(?:below|under)\b/i.test(s)) continue;   // 1D45: "Additional pick up point, lorry below 10T" is for every lorry up to that size
      const what = hardOf(s), crane = what === 'crane';
      if (!ROAD.test(s) && !crane && (LIFT.test(s) || !f && !w || !/^(haul|freight)$/.test(bucketOf(l)) || t !== l.type)) continue;
      if (!ROAD.test(s) && !crane) { const ty = typeOf(s); if (ty && ty !== 'TRANSPORT' && ty !== 'CRANE' && ty !== 'OCEAN_FREIGHT') continue; }      // 1D62: "TAF 20'", "Manpower 20'" are no lorries of 20 ft
      const one = f && /^(40|45)$/.test(f[1]) ? f[1] + 'ft' : w ? +w[1] + 'T' : f ? +f[1] + 'ft' : '', many = one && MANY.exec(s), size = (many ? many[1] + ' x ' : '') + one, kind = what;
      if (size || kind) return [size, kind].filter(Boolean).join(' '); }
    return '';
  }
  /** 1D47: the lorry a fee names, by its class: '40ft', '10T', 'low loader', '45ft low loader'; '' when it names none */
  function lorryOf(text) { const s = String(text || ''), v = vehicleOf({ type: s, uom: 'TRIP' }, 'LORRY'); if (!v || / x /.test(v) || ODD.test(v)) return v; const f = FEET.exec(s), w = TONS.exec(s); return lorryClass(f ? +f[1] : 0, w ? +w[1] : 0) || v; }
  /* 1D52 (asked): one supplier writes "20ft 40T" and another only "20ft": it is one lorry. Two lorries are only two when what both write is different */
  /** what a text says of a lorry: {f: feet, t: tonnes, kind: 'low', 'crane' or '', n: how many together} */
  /** 1D53 (asked) · the words a lorry is looked for by, whatever the haulier wrote: "Lorry 40 ft, below 22T" is also "20T 40ft", a lowbed also a low loader */
  const lorryWords = l => {
    const v = l && l.cond !== 'if' ? vehicleOf({ ...l, cond: '' }, 'LORRY') : ''; if (!v) return ''; const x = factsOf(l.type);
    if (/low loader/.test(v)) return `${v} low loader lowloader low bed lowbed`; if (/crane/.test(v)) return `${v} lorry crane crane lorry hiab`;
    const c = lorryClass(x.f, x.t), s = LORRY_SIZE['LORRY ' + c] || ''; return [v, s, bodyOf(l), 'lorry', /40ft/.test(s || v) ? 'trailer' : ''].filter(Boolean).join(' ');
  };
  const factsOf = text => { const s = String(text || ''), f = FEET.exec(s), w = TONS.exec(s), m = (f || w) && MANY.exec(s); return { f: f ? +f[1] : 0, t: w ? +w[1] : 0, kind: (k => k === 'low loader' ? 'low' : k || (/\bcrane\b/i.test(s) ? 'crane' : ''))(hardOf(s)), n: m ? +m[1] : 1 }; };
  const oneLorry = (a, b) => { if (a.kind !== b.kind || a.n !== b.n) return false; if (a.kind && (!a.f && !a.t || !b.f && !b.t)) return true; if (!/^(?:low|crane|modular|extendable)$/.test(a.kind) && lorryClass(a.f, a.t) && lorryClass(a.f, a.t) === lorryClass(b.f, b.t)) return true;
    return (!a.f || !b.f || a.f === b.f || lorryClass(a.f, 0) === lorryClass(b.f, 0)) && (!a.t || !b.t || a.t === b.t) && (a.f && b.f || a.t && b.t) > 0; };
  /** the lorries of several papers side by side. L: [{n: the paper, k: its name for the lorry, x: factsOf}] -> Map item -> the name for all. Two names of one paper stay two; a name that
   *  fits two lorries stays by itself */
  function oneSet(L) {
    const N = new Map(); for (const i of L) { if (!N.has(i.k)) N.set(i.k, { k: i.k, I: [] }); N.get(i.k).I.push(i); }
    const all = a => { const one = q => { const S = [...new Set(a.I.map(i => i.x[q]).filter(Boolean))]; return S.length === 1 ? S[0] : 0; }; return { ...a.I[0].x, f: one('f'), t: one('t') }; };      // what its papers say together
    const fits = (a, b) => a !== b && !a.I.some(x => b.I.some(y => x.n === y.n)) && oneLorry(all(a), all(b)), much = a => { const x = all(a); return !!x.f + !!x.t; };
    for (;;) {
      const A = [...N.values()], C1 = new Map(A.map(a => [a, A.filter(b => fits(a, b))])); let hit = null;
      for (const [a, F] of C1) { const x = all(a), same = x.f && x.t ? F.find(b => { const y = all(b); return y.f === x.f && y.t === x.t; }) : null; if (same) { hit = [a, same]; break; } }      // written the very same way: first
      if (!hit) for (const [a, F] of C1) { F.sort((x, y) => much(y) - much(x)); const one = F.length === 1 || F.length > 1 && F.every(b => b === F[0] || fits(F[0], b)) ? F[0] : null; if (one && C1.get(one).every(c => c === a || fits(c, a) || much(one) > 1 && !C1.get(c).some(d => d !== one && d !== a && !fits(d, one)))) { hit = [a, one]; break; } }
      if (!hit) break; const [a, b] = hit, keep = LORRY_SIZE[a.k] || !LORRY_SIZE[b.k] && (much(a) > much(b) || much(a) === much(b) && a.I.length >= b.I.length) ? a : b, gone = keep === a ? b : a; keep.I.push(...gone.I); N.delete(gone.k);
    }
    const out = new Map(); for (const a of N.values()) for (const i of a.I) out.set(i, a.k); return out;
  }
  /** its name: "Lorry 40T 20ft" when that is what the papers say together */
  const sizeName = (k, X) => { const one = q => { const S = [...new Set((X || []).map(x => x[q]).filter(Boolean))]; return S.length === 1 ? S[0] : 0; }; const f = one('f'), odd = LORRY_SIZE[k] && f && k !== 'LORRY 40ft' && lorryClass(f, 0) !== k.slice(6); if (odd) return `${plainName(f + 'ft')} ${k.slice(6)} ${f}ft`; return /^LORRY \d[\d.]*(T|ft)$/.test(k) && !LORRY_SIZE[k] && one('f') && one('t') ? `${plainName(one('f') + 'ft')} ${one('t')}T ${one('f')}ft` : loadName(k, /^LORRY|^BARGE/.test(k)); };
  /** which of the rows of a job is for this fee. rows: the words of their sizes ("lorry 20t 40ft", "40hc"); '' when none is, or two could be */
  function fitSize(rows, key, x, main) {
    const plain = rows.filter(r => r && r !== REST && !hardOf(r) && !/crane|container|^\d\d(?:ft|hc)|^barge/i.test(r)); if (!key) return main && plain.length === 1 ? plain[0] : rows.includes(REST) ? REST : '';
    const nm = loadName(key, /^LORRY|^BARGE/.test(key)).toLowerCase(); if (rows.includes(nm)) return nm; const F = /^LORRY/.test(key) ? rows.filter(r => (/^(?:lorry|trailer)/i.test(r) || hardOf(r) || softOf(r)) && oneLorry(factsOf(r), x)) : isBoxLoad(key) ? rows.filter(r => /^\d\d/.test(r) && r.slice(0, 2) === key.slice(0, 2)) : []; return F.length === 1 ? F[0] : '';
  }
  /** true: one lorry, false: two different ones, null: one of them says none */
  function sameLorry(a, b) { const x = lorryOf(a), y = lorryOf(b); if (!x || !y) return null; return x === y || oneLorry(factsOf(a), factsOf(b)); }
  /** can two fees be the same one of an earlier and a later quotation: not when they are for different sizes or vehicles */
  function sameSize(a, b) {
    const p = boxesOf(a), q = boxesOf(b); if (p.length && q.length) return p.some(x => q.some(y => x === y || x.slice(0, 2) === y.slice(0, 2) && (x === '40' || y === '40')));
    const [v, w] = [a, b].map(l => vehicleOf(l, 'BARGE') || vehicleOf(l, 'LORRY')); return !v || !w || v === w || !vehicleOf(a, 'BARGE') && !vehicleOf(b, 'BARGE') && oneLorry(factsOf(a.type), factsOf(b.type));
  }
  const lclLine = l => l.load ? l.load === 'LCL' : !boxesOf(l).length && (LCL_WORD.test(String(l.type || '')) || LCL_WORD.test(String(l.section || '')));
  const boxLine = l => l.load ? isBoxLoad(l.load) : boxesOf(l).length > 0 || unitOf(l) === 'CONT' || FCL_WORD.test(String(l.type || '')) || FCL_WORD.test(String(l.section || ''));
  /** the fee without its size, to know the same fee of another size: "Ocean freight (40HC)" and "Ocean freight 20'" */
  const bare = t => String(t || '').replace(GP_HC, ' ').replace(BOTH, ' ').replace(ONE_BOX, (m, a, z, mk, k) => mk || k ? a + ' ' : m);
  const nameKey = l => bare(l.type).toLowerCase().replace(/\b(lcl|fcl|per|containers?|cntrs?|size|the|for|x)\b/g, ' ').replace(/[^\p{L}]+/gu, '');   // letters of any language: two Chinese names are not the same fee
  const feeBase = l => String(l.section || '').toLowerCase().replace(/[^\p{L}\d]+/gu, '').replace(/\d{2}(ft|gp|hc|hq|dc)/g, '') + '|' + nameKey(l);

  /** a quotation is by the CBM (LCL), for a container, a lorry, a barge, by air … as its mode says, else its fees */
  function kindOf(x) {
    const ls = (x && x.lines) || [], all = ls.map(l => l.type || '').join(' | '), m = String((x && x.mode) || '');
    if (m === 'Air') return 'Air'; if (m === 'Courier') return 'Courier';
    if (/barge|landing\s*craft|\blct\b|\btug\b/i.test(all) || m === 'Conventional') return 'Barge';
    const byVol = ls.filter(l => !l.cond && /^(CBM|W\/M|KG)$/i.test(String(l.uom || ''))).length;
    if (m === 'LCL' || (!m && byVol && byVol * 2 >= ls.filter(l => !l.cond).length)) return 'LCL';
    if (m === 'FCL' || /\b(?:20|40|45)\s*'?\s*(?:gp|hc|hq|dc|rf|ot|fr)\b|container/i.test(all)) return 'Container';
    if (m === 'Land' || /lorry|truck|trailer|prime\s*mover|crane|\b\d+(?:\.\d+)?\s*(?:t|ton|tonne)s?\b/i.test(all)) return 'Lorry';
    return m || 'Other';
  }
  const loadMemo = new WeakMap(), keptFor = rec => { let k = loadMemo.get(rec); if (!k || k.lines !== rec.lines) { k = { lines: rec.lines, views: new Map(), alias: new Map(), loads: null }; loadMemo.set(rec, k); } return k; };
  /** the loads a quotation has a price for, LCL first, then the containers from the smallest */
  function loads(rec) {
    if (!rec) return []; const kept = keptFor(rec); if (kept.loads) return kept.loads;
    const kind = kindOf(rec), fam = kind.toUpperCase();
    // a fee that is an alternative counts here: the reader keeps the price of the size that was not shipped as one
    const P = (rec.lines || []).filter(l => l && (!l.cond || l.cond === 'cost')), main = P.filter(l => bucketOf(l, rec) === 'freight');
    if (/^(LORRY|BARGE)$/.test(fam)) { const at = vehiclesIn(rec, fam), S = [...new Set(P.filter(l => n(l.rate) > 0 || l.cond === 'cost').map(l => at.get(l)).filter(Boolean))]; return (kept.loads = S.length ? S.map(v => fam + ' ' + v).sort((a, b) => loadOrder(a) - loadOrder(b) || (a < b ? -1 : 1)) : [fam]); }
    if (!/^(LCL|Container)$/.test(kind)) return (kept.loads = [fam]);
    const lcl = kind === 'LCL' || P.some(lclLine) || main.some(boxLine) && main.some(l => MEASURED.test(unitOf(l)) && !boxLine(l));
    const box = kind === 'Container' || main.some(boxLine), out = lcl ? ['LCL'] : [];
    if (box) {
      const from = [main, P.filter(l => bucketOf(l, rec) === 'haul'), P].find(L => L.some(l => boxesOf(l).length)) || [], said = new Set(from.flatMap(boxesOf));
      const cg = rec.cargo || {}; if (!said.size) for (const b of boxes(`${cg.text || ''} ${cg.pkgs || ''}`)) said.add(b);
      // "40'" alone is a 40ft; beside a 40HC it is a 40ft of its own only when one fee has both prices
      const has = (l, b) => boxesOf(l).includes(b), own40 = said.has('40GP') || said.has('40') && (!said.has('40HC') || from.some(a => has(a, '40') && (has(a, '40HC') || from.some(b => b !== a && has(b, '40HC') && feeBase(a) === feeBase(b)))));
      const L = [...new Set([...said].map(b => b === '40' || b === '40GP' ? (own40 ? '40FT' : '') : b).filter(Boolean))].sort((a, b) => loadOrder(a) - loadOrder(b));
      out.push(...(L.length ? L : ['CONT']));
    }
    return (kept.loads = out);
  }
  /** the classes of lorry that one paper prices with two bodies: Map class -> the body that stands for the plain lorry ("40ft": the trailer without a word, else the flatbed) */
  function softPairs(papers) {
    const out = new Map(); for (const L of papers) { const B = new Map(); for (const l of L || []) { if (!l || l.cond && l.cond !== 'tba' || !(n(l.rate) > 0 || l.cond === 'tba')) continue; const v = vehicleOf({ ...l, cond: '' }, 'LORRY'); if (!v || ODD.test(v) || / x /.test(v)) continue; const c = lorryOf(l.type) || lorryOf(l.section) || v; if (!B.has(c)) B.set(c, new Set()); B.get(c).add(softOf(l.type) || softOf(l.section)); }
      for (const [c, S] of B) if (S.size > 1 && (!out.has(c) || S.has(''))) out.set(c, S.has('') ? '' : S.has('open') ? 'open' : [...S][0]); }
    return out;
  }
  /** 1D53: a price whose words are a vehicle and no size ("Trailer", "Van", "Lorry") beside the price of another vehicle on the same paper: one to choose from, never added up with it.
   *  -> Map line -> 'trailer', 'lorry', 'van' ... */
  const PLAIN_WORD = /\b(?:lorr(?:y|ies)|lori|trucks?|trailers?|transport(?:ation)?|trucking|charges?|rates?|prices?|per|trips?|by|using|one\s*way|deliver(?:y|ies))\b/gi, BARE = /^LORRY (?:lorry|trailer)$/;
  /** the words are the vehicle and nothing else: "Low loader", not "Low loader permit" */
  const onlyCar = l => { const t = String(l.type || ''), h = [...HARD, ...SOFT].find(x => x[1].test(t)); return !(h ? t.replace(h[1], ' ') : t).replace(FEET, ' ').replace(TONS, ' ').replace(PLAIN_WORD, ' ').replace(/[\s\W]+/g, ''); };
  function bareIn(lines) {
    const out = new Map(), P = (lines || []).filter(l => l && (!l.cond || l.cond === 'tba') && (n(l.rate) > 0 || l.cond === 'tba')); if (P.length < 2 || P.some(l => /\bprime\s*-?\s*mover/i.test(String(l.type || '')))) return out;
    const cars = [], cand = []; for (const l of P) { if (vehicleOf({ ...l, cond: '' }, 'LORRY')) { cars.push(l); continue; } const t = String(l.type || ''), b = softOf(t), at = b && SOFT.find(x => x[0] === b), k = b || (/\btrailers?\b/i.test(t) ? 'trailer' : /\blorr(?:y|ies)\b|\blori\b|\btrucks?\b/i.test(t) ? 'lorry' : ''); if (k && !(at ? t.replace(at[1], ' ') : t).replace(PLAIN_WORD, ' ').replace(/[\s\W]+/g, '')) cand.push([l, k]); }
    if (cars.length + new Set(cand.map(x => x[1])).size < 2) return out; for (const [l, k] of cand) if (P.some(o => o !== l && unitOf(o) === unitOf(l) && (cars.includes(o) || cand.some(x => x[0] === o && x[1] !== k)))) out.set(l, k); return out;
  }
  const withBody = (c, l, soft) => { if (!soft || !soft.has(c) || ODD.test(c)) return c; const b = softOf(l.type) || softOf(l.section); return b && b !== soft.get(c) ? c + ' ' + b : c; };
  /** 1D47: the vehicle of each fee, a lorry by its class; when one paper has two prices for one class ("20T" and "40ft"), each as it is written */
  function vehiclesIn(rec, fam) {
    const L = (rec.lines || []).filter(Boolean), soft = fam === 'LORRY' ? softPairs([L]) : null, two = fam === 'LORRY' && lowPair(L), bare = fam === 'LORRY' ? bareIn(L) : null, raw = new Map(L.map(l => { const v = vehicleOf(l, fam) || bare && bare.get(l) || ''; return [l, two && isBed(l) ? v.replace(/low loader$/, 'lowbed') : v]; })); if (fam !== 'LORRY') return raw; const cls = new Map(), seen = new Map(), put = k => { if (!seen.has(k)) seen.set(k, new Set()); return seen.get(k); };
    for (const l of L) { const v = raw.get(l), c = !v || / x /.test(v) || ODD.test(v) || BARE.test('LORRY ' + v) ? v : withBody(lorryOf(l.type) || lorryOf(l.section) || v, l, soft); cls.set(l, c); if (v && !l.cond) put(c).add(v); }
    return new Map(L.map(l => { const c = cls.get(l), v = raw.get(l), b = ODD.exec(c); return [l, seen.has(c) && seen.get(c).size > 1 ? v + (b && v && !ODD.test(v) ? ' ' + b[1] : '') : c]; }));
  }
  const noSize = k => /^(LORRY|BARGE)$/.test(k) || BARE.test(k);
  /* 1D51 (asked): a 40ft lorry and a low loader were one sum in "Delivery & haulage", a 20ft and a 40HC one sum in the freight. Two sizes are two rows. */
  /** the lorry, the barge or the container each fee is for: Map line -> 'LORRY 40ft', 'LORRY 45ft low loader', '40HC' ... or '' when it says none */
  function sizesIn(rec, lines) {
    const L = lines || (rec && rec.lines) || [], v = vehiclesIn({ lines: L }, 'LORRY'), b = vehiclesIn({ lines: L }, 'BARGE'), all = rec ? loads(rec) : [], out = new Map();
    for (const l of L) { const box = sizesOf(l, all).filter(isBoxLoad), said = `${l.type || ''} ${l.section || ''}`, road = ROAD.test(said) && !(hardOf(said) === 'side loader' && all.some(isBoxLoad)); out.set(l, box.length === 1 && !road ? box[0] : v.get(l) ? 'LORRY ' + v.get(l) : b.get(l) ? 'BARGE ' + b.get(l) : box.length === 1 ? box[0] : ''); }
    return oneSize(out, l => 0);
  }
  /** "Low loader" beside one "Low loader 45ft" is that one */
  function oneSize(M, of) { const says = l => !l.cond && n(l.rate) > 0 && onlyCar(l); for (const w of Object.keys(KIND_NAME)) { const S = [...new Set(M.values())].filter(k => k.startsWith('LORRY ') && k.endsWith(' ' + w) && k !== 'LORRY ' + w); if (S.length !== 1) continue; const own = new Set([...M].filter(([l, k]) => k === S[0] && says(l)).map(([l]) => of(l))); for (const [l, k] of M) if (k === 'LORRY ' + w && !(says(l) && own.has(of(l)))) M.set(l, S[0]); } return M; }
  const REST = 'other fees', rowName = (kind, size, split, X) => { const n = (BUCKETS.find(b => b[0] === kind) || ['', kind])[1]; return !split ? n : `${n}, ${size ? sizeName(size, X) : REST}`; };
  /** the rows of a job that has one for each kind of fee. L: [{rec, lines}] of its suppliers -> {of: Map line -> row id, rows: [{id, kind, size, split, label}], split, both: Sets of kinds}.
   *  A kind is one row, unless its fees are for two sizes: then a row for each size, and one for the fees that name none. both: one quotation has two sizes of it (the job needs
   *  both); else each supplier has its own lorry */
  /** its words are a vehicle ("Lorry", "Curtain sider"): not the low loader another haulier names */
  const named = l => { const t = String(l.type || ''); return !!(softOf(t) || hardOf(t)) || /\b(?:lorr(?:y|ies)|lori|trucks?|trailers?)\b/i.test(t); };
  const ride = l => { const F = root.BMFeeTypes; return !!(F && F.classify(l.type).types.join() === 'TRANSPORT' && !/\b(?:extra|additional|add(?:ed)?|toll|escort|waiting|detention|surcharge|return|empty)\b/i.test(String(l.type || ''))); };
  function kindRows(L) {
    const X0 = new Map(), pair = L.some(({ lines }) => lowPair(lines)), soft = softPairs(L.map(x => x.lines));
    const M = new Map(), rows = new Map(), split = new Set(), both = new Set(), of = new Map();        // a lorry has its own row in the delivery, a container in every kind
    for (const [n, { rec, lines }] of L.entries()) { const S = sizesIn(rec, lines); for (const l of lines) { let z = S.get(l); if (pair && /low loader$/.test(z) && isBed(l)) z = z.replace(/low loader$/, 'lowbed'); if (/^LORRY \S/.test(z)) z = 'LORRY ' + withBody(z.slice(6), l, soft); X0.set(l, factsOf([l.type, factsOf(l.type).f || factsOf(l.type).t ? '' : l.section].filter(Boolean).join(' '))); const k = bucketOf(l, rec); M.set(l, { n, k, s: z && (k === 'haul' || isBoxLoad(z) || k === 'freight' && /^BARGE/.test(z)) ? z : '' }); } }
    for (const k of new Set([...M.values()].map(x => x.k))) {
      const X = [...M].filter(([, x]) => x.k === k), sets = () => { const T = []; for (const [, x] of X) if (x.s) (T[x.n] = T[x.n] || new Set()).add(x.s); return T.filter(Boolean); };
      const sized = oneSize(new Map(X.map(([l, x]) => [l, x.s])), l => M.get(l).n); for (const [l, x] of X) x.s = sized.get(l);
      // "THC 40'" of one paper is the "THC 40HC" of another, and the 40ft lorry the haulage of the 40HC, as long as no paper has a price for each
      const join = (a, b) => { const T = sets(); if (T.some(t => t.has(a)) && T.some(t => t.has(b)) && !T.some(t => t.has(a) && t.has(b))) for (const [, x] of X) if (x.s === a) x.s = b; };
      join('40FT', '40HC'); if (k === 'haul') { join('LORRY 40ft', '40HC'); join('LORRY 40ft', '40FT'); }
      { const I = X.filter(([, x]) => /^LORRY \S/.test(x.s)).map(([l, x]) => ({ l, n: x.n, k: x.s, x: X0.get(l) })), O = oneSet(I); for (const i of I) M.get(i.l).s = O.get(i); }
      // "Haulage to port" of a supplier that names no lorry stands with the only lorry (or container) the others name
      if (k === 'haul') for (const n of new Set(X.map(([, x]) => x.n))) { const own = X.filter(([, x]) => x.n === n), all = [...new Set(X.map(([, x]) => x.s).filter(Boolean))], one = all.filter(s => !ODD.test(s) && !BARE.test(s)), box = all.filter(isBoxLoad), to = box.length === 1 ? box[0] : one.length === 1 ? one[0] : all.length === 1 ? all[0] : ''; if (to && !own.some(([, x]) => x.s === to)) for (const [l, x] of own) if (!(ODD.test(to) && named(l)) && (!x.s && ride(l) || BARE.test(x.s) && !BARE.test(to))) x.s = to; }
      const T = sets(); if (new Set(T.flatMap(t => [...t])).size > 1) split.add(k); if (T.some(t => t.size > 1)) both.add(k);
    }
    for (const [l, { k, s }] of M) { const z = split.has(k) ? s : '', id = 'K:' + k + (split.has(k) ? '|' + z : ''); of.set(l, id); if (!rows.has(id)) rows.set(id, { id, kind: k, size: z, split: split.has(k), label: rowName(k, z, split.has(k), z && [...M].filter(([, y]) => y.k === k && y.s === z).map(([q]) => X0.get(q))) }); }
    const at = r => BUCKETS.findIndex(b => b[0] === r.kind) * 100 + (r.split ? r.size ? 1 + loadOrder(r.size) : 99 : 0);
    return { of, split, both, rows: [...rows.values()].sort((a, b) => at(a) - at(b) || (a.label < b.label ? -1 : 1)) };
  }
  /** the rows a supplier (n of N) has no price for although its quotation has one for another size of that kind and most of the others price it: the low loader beside the 40ft.
   *  An extra of one supplier (its lorry crane) is no gap of the others */
  const lackingRows = (K, n, N, has) => K.rows.filter(x => x.size && K.both.has(x.kind) && !has(n, x.id) && K.rows.some(o => o.kind === x.kind && o.size && has(n, o.id)) && [...Array(N).keys()].filter(i => i !== n && has(i, x.id)).length * 2 > N - 1);
  /** what a row of a job is: {kind, size: the words of its size, 'other fees', or ''}; null when it is one fee */
  function kindOfRow(name) { const t = String(name || '').split('\n')[0].toLowerCase().replace(/\s+and\s+/g, ' & ').replace(/\s+/g, ' ').trim(); for (const [k, n] of BUCKETS) { const w = n.toLowerCase(); if (t === w) return { kind: k, size: '' }; if (t.startsWith(w + ', ')) return { kind: k, size: t.slice(w.length + 2) }; } return null; }
  /** can a quotation for one load take the place of one for the other: the same load, or a lorry whose size is not written */
  const sameLoad = (a, b) => a === b || loadFam(a) === loadFam(b) && (noSize(a) || noSize(b));
  /** the loads the quotations of one route are compared for, a list for each. A lorry (or a barge) whose size is not written goes with the
   *  only size the others say */
  function routeLoads(recs) {
    const own = recs.map(loads), pair = recs.some(r => lowPair(r && r.lines)), soft = softPairs(recs.map(r => r && r.lines)), I = [];
    recs.forEach((r, n) => { if (!own[n].some(k => /^LORRY \S/.test(k))) return; const v = vehiclesIn(r, 'LORRY'); for (const k of own[n]) if (/^LORRY \S/.test(k)) { const L = (r.lines || []).filter(l => 'LORRY ' + v.get(l) === k), F = L.map(l => factsOf(FEET.test(l.type) || TONS.test(l.type) ? l.type : `${l.type} ${l.section || ''}`)), one = q => { const S = [...new Set(F.map(x => x[q]).filter(Boolean))]; return S.length === 1 ? S[0] : 0; };
      I.push({ n, own: k, k: pair && /low loader$/.test(k) && L.length && L.every(l => isBed(l)) ? k.replace(/low loader$/, 'lowbed') : L.length ? 'LORRY ' + withBody(k.slice(6), L[0], soft) : k, x: { f: one('f'), t: one('t'), kind: F.length ? F[0].kind : '', n: F.length ? F[0].n : 1 } }); } });
    const O = oneSet(I), of = new Map(I.map(i => [i.n + '|' + i.own, O.get(i)])), all = own.map((L, n) => [...new Set(L.map(k => { const to = of.get(n + '|' + k) || k; if (to !== k) keptFor(recs[n]).alias.set(to, k); return to; }))]);
    const sized = {}; for (const k of all.flat()) if (VEHICLE.test(k) && !noSize(k)) (sized[loadFam(k)] = sized[loadFam(k)] || new Set()).add(k);
    const only = f => { const S = [...(sized[f] || [])], P = S.filter(k => !ODD.test(k)); return P.length === 1 ? P[0] : S.length === 1 ? S[0] : f; };
    return all.map((L, i) => L.map(k => { if (!noSize(k)) return k; const to = only(loadFam(k)); if (to === loadFam(k) || L.includes(to) || BARE.test(k) && (ODD.test(to) || L.filter(x => BARE.test(x)).length > 1)) return k; if (BARE.test(k)) keptFor(recs[i]).alias.set(to, k); return to; }));
  }
  /** its own name for a load of the route ("LORRY 20ft" for "LORRY 40T", 20ft 40T); '' when it has no price for it */
  const ownLoad = (rec, k) => { if (!rec) return ''; const all = loads(rec); return all.includes(k) ? k : keptFor(rec).alias.get(k) || (all.length === 1 && noSize(all[0]) && loadFam(k) === loadFam(all[0]) ? all[0] : ''); };
  /** the fees of one load: [{i: its place in the quotation, l}]. The size that was shipped is charged and the others are marked as
   *  alternatives: under their own size they are its price. An alternative of the shipped size itself (a side loader instead of the
   *  normal truck) stays one, whatever the size */
  function linesFor(rec, load) {
    const all = loads(rec), L = rec.lines || [], fam = loadFam(load); if (!all.includes(load)) return null;
    let fits, sizeOnly, same, baseOf = null;
    if (/^(LORRY|BARGE)$/.test(fam)) { const want = load.slice(fam.length + 1), v = vehiclesIn(rec, fam);
      fits = l => !want || !v.get(l) || v.get(l) === want; sizeOnly = l => !!v.get(l); same = l => v.get(l); }
    else if (load !== 'LCL' && !isBoxLoad(load) || load === 'LCL' && all.length === 1) { fits = () => true; sizeOnly = () => false; same = () => ''; }
    else {
      const mixed = all.includes('LCL') && all.length > 1, base = new Map(L.map(l => [l, feeBase(l)])), other = (l, b) => L.some(x => x !== l && base.get(x) === base.get(l) && boxesOf(x).includes(b));
      fits = l => {
        if (load === 'LCL') return !boxLine(l); if (lclLine(l)) return false; if (mixed && MEASURED.test(unitOf(l)) && !boxLine(l)) return false;
        const B = boxesOf(l); if (!B.length || load === 'CONT') return true; const any40 = B.includes('40') || B.includes('40GP');
        if (load === '40FT') return any40; if (B.includes(load)) return true;
        return /^40/.test(load) ? any40 && !other(l, load) : /^20/.test(load) && load !== '20FT' ? B.includes('20FT') && !other(l, load) : false; };   // "THC 40'" is the 40HC's too when it has none of its own
      sizeOnly = l => boxesOf(l).length > 0 || lclLine(l) || mixed && MEASURED.test(unitOf(l)); same = l => base.get(l) + '|' + boxesOf(l).join(); baseOf = l => base.get(l);
    }
    const F = L.map((l, i) => ({ i, l })).filter(x => fits(x.l)), own = F.filter(x => sizeOnly(x.l)), of = k => own.filter(x => bucketOf(x.l, rec) === k);
    if (chargedOf(of, own)) {                                            // its freight says it: a "THC 40'" is for every 40-foot size
      // 1D24: "Ocean freight 20GP", "Ocean freight 40HC" a line each and "THC RM 345/20' RM 515/40HC" on one: the THC of the 40HC is marked as an
      // alternative (of the 20GP's), but it is what a 40HC pays
      const paid = baseOf && F.some(x => x.l.alt && sizeOnly(x.l)) ? new Set(F.filter(x => !x.l.alt).map(x => baseOf(x.l))) : null; if (!paid) return F;
      const others = new Set(L.filter(l => !l.alt && sizeOnly(l)).map(baseOf));
      return F.map(x => { const b = baseOf(x.l); if (!x.l.alt || !sizeOnly(x.l) || paid.has(b) || !others.has(b)) return x; paid.add(b); return { i: x.i, l: { ...x.l, alt: false } }; });
    }
    const real = new Set(L.filter(l => !l.alt && sizeOnly(l)).map(same)), done = new Set();
    return F.map(x => { const k = same(x.l); if (!x.l.alt || !sizeOnly(x.l) || real.has(k) || done.has(k)) return x; done.add(k); return { i: x.i, l: { ...x.l, alt: false } }; });
  }
  const chargedOf = (of, own) => (['freight', 'haul'].map(of).find(x => x.length) || own).some(x => !x.l.alt);
  /** the quotation with the fees of one load only — the same record when it has no other (a lorry whose size is not written: one price for
   *  any size); null when it has no price for it.
   *  '20FT+40HC': of several, for a shipment with both (a fee for every size once); what it has no price for is left out */
  function forLoad(rec, load) {
    if (!rec) return null; const kept = keptFor(rec); if (kept.views.has(load) && (kept.views.get(load) || !String(load || '').split('+').some(k => kept.alias.has(k)))) return kept.views.get(load);
    const put = v => { kept.views.set(load, v); return v; }, all = loads(rec), own = k => all.includes(k) ? k : kept.alias.get(k), on = String(load || '').split('+').filter(own); if (!on.length) return put(all.length === 1 && noSize(all[0]) && loadFam(load) === loadFam(all[0]) ? rec : null);
    const at = new Map(), serves = new Map(), L = rec.lines || [];
    for (const k of on) for (const { i, l } of linesFor(rec, own(k))) { const x = at.get(i); if (!x) at.set(i, { l, on: [k] }); else { x.on.push(k); if (x.l.alt && !l.alt) x.l = l; } }
    const lines = [...at].sort((a, b) => a[0] - b[0]).map(([, x]) => { serves.set(x.l, x.on); return x.l; });
    if (on.length === 1 && lines.length === L.length && lines.every((l, i) => l === L[i])) return put(rec);
    // their own total is for the load that was shipped: it stays with that one
    const theirs = all.length < 2 || L.every((l, i) => l.alt || l.cond || at.has(i)) && lines.every(l => L.includes(l));
    return put({ ...rec, lines, load: on.join('+'), serves, quotedTotal: theirs ? rec.quotedTotal : {} });
  }
  /** the loads one shipment had, when one paper is for several (2 x 20ft and a 40HC): all of them are charged, and their own total is
   *  for all of them or the number of each is printed; [] when its prices are to choose from */
  function shippedLoads(rec) {
    const kept = rec ? keptFor(rec) : null; if (!kept) return []; if (kept.shipped) return kept.shipped; const all = loads(rec), put = v => (kept.shipped = v);
    if (all.length < 2 || all.every(k => k === all[0])) return put([]);
    const sized = k => linesFor(rec, k).filter(x => !(rec.lines || [])[x.i].alt && !x.l.cond && isSized(x.l, k)), on = all.filter(k => sized(k).length); if (on.length < 2) return put([]);
    const e = estimate(rec), printed = on.filter(k => sized(k).some(x => n(x.l.qty) > 0)).length > 1;
    return put(e.check && e.check.ok || printed && !e.check ? on : []);
  }
  const isSized = (l, k) => k === 'LCL' ? lclLine(l) || MEASURED.test(unitOf(l)) : isBoxLoad(k) ? boxesOf(l).length > 0 : !!vehicleOf(l, loadFam(k));
  /** the load a quotation was quoted for: the one that is charged (their own total is for it), else its first */
  function quotedLoad(rec) { const L = loads(rec), S = shippedLoads(rec); if (S.length) return S.join('+'); return L.length < 2 ? L[0] || '' : L.find(k => { const v = forLoad(rec, k); return v === rec || v.quotedTotal === rec.quotedTotal && (rec.lines || []).some(l => l.alt); }) || L[0]; }
  /** the fee without the size it is for, as it is shown under that size: "Ocean freight (40HC)" → "Ocean freight" */
  const feeName = l => { const t = String((l && l.type) || '').trim(), w = bare(t).replace(/[([]\s*(?:\d*\s*[x×]?)?\s*(?:LCL|FCL)?\s*[)\]]/gi, ' ').replace(/^\s*(?:LCL|FCL)\b/i, ' ').replace(/(?:\s+(?:LCL|FCL|(?:per\s+)?containers?|per|for|\d+\s*x)\b|[\s,;:–—/@-]+)+$/i, '').replace(/\s{2,}/g, ' ').replace(/^[\s,;:–—/-]+/, '').trim(); return /[a-z]\W?[a-z]|[^\x00-\x7f]{2}/i.test(w) && !/^(?:to|of|in|at|or|and|nos?|rm|myr|usd|pcs?|units?|size|feet|foot|ft)$/i.test(w) ? w : t; };

  /* ── 1D23 · the form of a quotation: a paper with a price for LCL, a 20ft, a 40ft and a 40HC has four fees called "Ocean freight".
     They stand on one line, a box for each load, as the paper prints them ── */
  /** the loads one fee is for, to put it beside the same fee of another load: ['20FT'], ['40FT', '40HC'], [] for every load. all: the loads of
   *  the quotation (a rate per CBM beside container prices is the LCL's) */
  function sizesOf(l, all) {
    if (l.load) return l.load === 'ALL' ? [] : [l.load]; const forty = all && !all.includes('40FT') && all.includes('40HC') ? '40HC' : '40FT';   // "THC 40'" on a paper with a 40HC only
    const B = [...new Set(boxesOf(l).map(b => /^40(GP)?$/.test(b) ? forty : b))].sort((a, b) => loadOrder(a) - loadOrder(b)), mixed = all && all.length > 1 && all.includes('LCL');
    return B.length ? B : lclLine(l) || mixed && MEASURED.test(unitOf(l)) && !boxLine(l) ? ['LCL'] : [];
  }
  /** the fees that no load takes as its price: the alternatives of one load (a side loader instead of the normal truck) */
  function extras(rec) { const all = loads(rec), used = new Set(all.length < 2 ? [] : all.flatMap(k => linesFor(rec, k) || []).filter(x => !x.l.alt).map(x => x.i)); return new Set(((rec && rec.lines) || []).flatMap((l, i) => l.alt && !used.has(i) ? [i] : [])); }
  /** the fees that are the same but for their load, under one heading: [{at: [places in the quotation], on: [[its loads], …]}] (many: a fee
   *  that has one price so far, or none yet; split: shown one by one) */
  function together(rec) {
    const L = (rec && rec.lines) || [], all = loads(rec), own = extras(rec), M = new Map();
    L.forEach((l, i) => { if (l.split || own.has(i) || unitOf(l) === '%') return; const on = sizesOf(l, all); if (!on.length && !(l.many && !String(l.rate == null ? '' : l.rate).trim())) return;   // a price that says no load has no box to stand in
      const k = String(l.section || '').trim() + '\n' + nameKey(l), G = M.get(k) || M.set(k, []).get(k), g = on.length && G.find(x => x.on.every(o => o.length && !o.some(v => on.includes(v))));
      if (g) { g.at.push(i); g.on.push(on); } else G.push({ at: [i], on: [on] }); });
    return [...M.values()].flat().filter(g => g.at.length > 1 || L[g.at[0]].many).sort((a, b) => a.at[0] - b.at[0]);
  }

  /* 1D42 (asked) · one place written in different ways by different suppliers of the SAME project: "PT Example Lestari site", "Example Jetty to
     site" and "PT EXAMPLE LESTARI, Kalimantan Timur" are one place, and so are our yard, Port Klang and its jetties at our end. Only
     quotations of one project number are looked at like this; what each paper covers is still said beside it. */
  const PLAIN = /^(SITE|SITES|JETTY|JETTIES|PORT|PORTS|TERMINAL|WHARF|WAREHOUSE|FACTORY|MILL|MILLS|PLANT|PALM|PROJECT|PRIVATE|PUBLIC|LOCAL|AREA|YARD|DOOR|DELIVERY|PREMISES|VENDOR|VENDORS|FROM|INTO|NEAR|WITH|YOUR|THEIR|OUR|THE|AND|CITY|TOWN|KAMPUNG|JALAN|LADANG|KILANG|KELAPA|SAWIT|ESTATE|INDUSTRY|INDUSTRIES|INDUSTRIAL|HOLDINGS|GROUP|BERHAD|LIMITED|COMPANY|MALAYSIA|INDONESIA|THAILAND|PHILIPPINES|VIETNAM|CAMBODIA|LAOS|MYANMAR|SINGAPORE|BRUNEI|CHINA|INDIA|PAPUA|GUINEA|SABAH|SARAWAK|LABUAN|SELANGOR|JOHOR|PERAK|PAHANG|KEDAH|PERLIS|KELANTAN|TERENGGANU|MELAKA|PENANG|KALIMANTAN|SUMATRA|SUMATERA|SULAWESI|JAVA|JAWA|BORNEO|RIAU|JAMBI|ACEH|TIMUR|BARAT|SELATAN|UTARA|TENGAH|EAST|WEST|NORTH|SOUTH|CENTRAL|KABUPATEN|KECAMATAN|DESA|PROVINCE|REGENCY|TANJUNG|TANJONG|KUALA|KOTA|SUNGAI|BUKIT|PULAU|TELUK|BATU|BANDAR)$/;
  const OURS = /\bBOILER ?MECH\b|\bBSB\b|\bSUBANG\b|\bPORT K(?:E)?LANG\b|\bKLANG\b|\bPKG\b|\bPKL\b|\bWEST ?PORT\b|\bNORTH ?PORT\b|\bSHAH ALAM\b|\bSELANGOR\b|\bKLIA\b|\bSEPANG\b/;
  const plainUp = v => String(v || '').toUpperCase().replace(/[^A-Z0-9]+/g, ' ').trim();
  const ownWords = v => new Set(plainUp(v).split(' ').filter(w => w.length > 3 && !/^\d+$/.test(w) && !PLAIN.test(w)));
  const isOurs = v => OURS.test(plainUp(v)) && !/\bPT\b|INDONESIA/.test(plainUp(v));
  const kmApart = (a, b) => { const g = x => x && n(x.lat) != null && n(x.lon != null ? x.lon : x.lng) != null ? [n(x.lat), n(x.lon != null ? x.lon : x.lng)] : null, p = g(a), q = g(b); if (!p || !q) return null;
    const r = Math.PI / 180, h = Math.sin((q[0] - p[0]) * r / 2) ** 2 + Math.cos(p[0] * r) * Math.cos(q[0] * r) * Math.sin((q[1] - p[1]) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };
  /** the names an end of a quotation goes by: what is written as From (To), and the port there when it is the far one */
  /** 1D58: for a lorry "Example Works, Kapar, Klang" and "Alpha Works, Meru, Selangor" are fabricators, not our yard: only a text that names the yard itself, or nothing but
      the towns around it ("Subang Jaya / Klang / Port Klang, Selangor") */
  const TRADE = /^(?:WORKS?|WORKSHOPS?|ENGINEERING|FABRICAT\w*|STEEL|STEELWORKS?|METALS?|TRADING|SERVICES?|LOGISTICS?|MANUFACTUR\w*|CONSTRUCTION|INDUSTR\w*|RESOURCES|ENTERPRISES?|GLOBAL|EXAMPLE|TAMAN|PARK|TECH|PHASE|ZONE|FREE|PERINDUSTRIAN|KAWASAN)$/;
  const AROUND = /^(?:BOILERMECH|BOILER|MECH|SUBANG|JAYA|KLANG|KELANG|SHAH|ALAM|WESTPORT|NORTHPORT|INDAH|VALLEY|LEMBAH|SEPANG|KLIA|FACTORY|FACTORIES)$/;
  const yard = v => { const t = plainUp(v); return isOurs(v) && (/\bBOILER ?MECH\b|\bBSB\b|\bSUBANG\b/.test(t) || ![...ownWords(v)].some(w => !AROUND.test(w))); };
  let townSet = null;
  /** the words of the towns that are known */
  const townWord = w => { if (!townSet) { townSet = new Set(); for (const r of root.BM_PLACES_DATA.p || []) for (const t of [r[0], ...(r[5] || [])]) for (const x of ownWords(t)) townSet.add(x); } return townSet.has(w); };
  /** where a lorry loads: one company in one town. Two companies of one town are two places, and so is one company in two towns */
  const startWords = v => [...ownWords(v)].filter(w => !TRADE.test(w)), firm = L => L.some(w => !townWord(w));
  /** two companies that each load at their own place, however close the towns are */
  const apart = (a, b) => !!(root.BMQuoteFind && root.BM_PLACES_DATA) && firm(startWords(a)) && firm(startWords(b)) && !sameStart(a, b);
  function sameStart(a, b) {
    const F = root.BMQuoteFind, A = startWords(a), B = startWords(b), both = A.filter(w => B.includes(w));
    if (firm(both)) return F.place(a, b) !== 0; return (both.length > 0 || F.one(a, b)) && !(firm(A) && firm(B));
  }
  function sameEnd(a, b, ga, gb, pa, pb, start) {
    if (!plainUp(a) || !plainUp(b)) return false; if (plainUp(a) === plainUp(b)) return true;
    const A = start ? yard(a) : isOurs(a), B = start ? yard(b) : isOurs(b); if (A || B) return A && B;
    const km = kmApart(ga, gb); if (km != null && km < (start ? 15 : 60)) return true;
    if (start && root.BMQuoteFind && root.BM_PLACES_DATA) return sameStart(a, b);
    const S = root.BMSmartSearch; if (S && S.placeMatch) try { if (S.placeMatch(a, b, { box: true }) || S.placeMatch(b, a, { box: true })) return true; } catch (_) { /* by its words */ }
    const share = (x, y) => { const W = ownWords(x); return [...ownWords(y)].some(w => W.has(w) && !(start && TRADE.test(w))); };
    return share(a, b) || !isOurs(pa) && share(pa, b) || !isOurs(pb) && share(a, pb) || !isOurs(pa) && !isOurs(pb) && share(pa, pb);
  }
  function sameTrip(x, y) { return sameEnd(x.origin, y.origin, x.originGeo, y.originGeo, x.pol, y.pol, x.mode === 'Land' && y.mode === 'Land') && sameEnd(x.destination, y.destination, x.destinationGeo, y.destinationGeo, x.pod, y.pod); }
  /** the quotations of one project, those for the same trip together: [[…], …] in the order they come */
  function tripGroups(rows) {
    const out = []; for (const x of rows) { const hit = out.filter(g => g.some(y => sameTrip(x, y))); if (!hit.length) { out.push([x]); continue; } hit[0].push(x); for (const g of hit.slice(1)) { hit[0].push(...g); out.splice(out.indexOf(g), 1); } }
    return out;
  }
  /* 1D45 · a haulier's list with prices for several places. The trip of the paper has its lorries as they are ("Lorry 10T"); a lorry for another place says so in its
     name ("Lorry 10T to Ipoh", "Lorry 10T from Rawang"). For a job each place is a quotation of its own: the same paper, its own prices. The history has the same rule
     (away_of in backend/quote_loads.py). */
  const NOWHERE = /^(?:(?:THE|YOUR|OUR|JOB|PROJECT|CUSTOMERS?|CONSIGNEES?|BUYERS?|SAME|ANY|EACH|ONE) )*(?:SITES?|JOBSITE|FACTORY|PREMISES?|DOOR|WARE ?HOUSE|YARD|PORT|WHARF|JETTY|DEPOT|CUSTOMER|CONSIGNEE|DESTINATION|PLACES?|LOCATIONS?|STORE|POINTS?|STATE|AREA)$/;
  /** the place a lorry's price names besides the trip of its paper: {to, from, name: the lorry without them}, null when it names none */
  const BY_LORRY = /^(?:[Tt]ransport(?:ation)?|[Dd]eliver(?:y|ies)|[Tt]rucking|[Hh]aulage|[Tt]rips?|[Pp]engangkutan)(?:\s+(?:charges?|costs?|services?|rates?))?\s+(?:from\s+([A-Z][^()]{2,60}?)\s+)?to\s+([A-Z][^()]{2,60}?)\s+(?:by|using|with|via)\s+(?:an?\s+|one\s+|1\s+x\s+)?(\S.{1,60})$/;   // "Transport from Klang to Kulim, Kedah by 10T lorry"
  function awayOf(l) {
    let t = String((l && l.type) || '').trim(); if (!l || l.cond || !(n(l.rate) > 0) || !/\s(?:to|from)\s+[A-Z]/.test(t)) return null;
    const by = BY_LORRY.exec(t); if (by && vehicleOf({ type: by[3], uom: 'TRIP' }, 'LORRY')) { const end = x => !x || NOWHERE.test(plainUp(x)) ? '' : x.replace(/[\s.,;]+$/, ''), to = end(by[2]), from = end(by[1]); if (to || from) return { to, from, name: by[3][0].toUpperCase() + by[3].slice(1) }; }
    const back = /,?\s*\(?return trip\)?$/i.exec(t); if (back) t = t.slice(0, back.index).trim();
    const cut = word => { const m = new RegExp('^(.*\\S)\\s+' + word + '\\s+([A-Z][^()]{2,70})$').exec(t); if (!m) return ''; t = m[1]; return NOWHERE.test(plainUp(m[2])) ? '' : m[2].replace(/[\s.,;]+$/, ''); };
    const to = cut('to'), from = cut('from');
    if (!to && !from || !vehicleOf({ type: t, uom: 'TRIP' }, 'LORRY') && !ROAD.test(t)) return null;
    return { to, from, name: t + (back ? ', return trip' : '') };
  }
  /** a quotation as the trips it has prices for: [itself] for nearly all of them; of a list [its own trip, the other places …], each line with its place in the paper (at) */
  function trips(rec) {
    if (!rec || rec.mode !== 'Land' || rec.paperId || !(rec.lines || []).some(l => /\s(?:to|from)\s+[A-Z]/.test(String(l.type || '')))) return [rec];
    const G = new Map(), main = [], more = [], late = [], L = (rec.lines || []).map((l, at) => ({ ...l, at }));
    for (const l of L) {
      const open = !(n(l.rate) > 0) && (!l.cond || l.cond === 'tba') && !!vehicleOf({ ...l, cond: '' }, 'LORRY');      // a lorry whose price is still to come
      const a = awayOf(open ? { ...l, rate: 1, cond: '' } : l), to = a && a.to && !sameEnd(a.to, rec.destination, null, rec.destinationGeo, '', '') ? a.to : '', from = a && a.from && !sameEnd(a.from, rec.origin, null, rec.originGeo, '', '') ? a.from : '';
      if (!to && !from) { (l.cond && !open ? more : main).push(l); continue; }
      const k = plainUp(from) + '>' + plainUp(to); if (open) { late.push([k, { ...l, type: a.name }]); continue; }
      const g = G.get(k) || { to, from, lines: [] }; g.lines.push({ ...l, type: a.name, alt: g.lines.length > 0 }); G.set(k, g);
    }
    if (!G.size) return [rec];
    for (const [k, l] of late) if (G.has(k)) G.get(k).lines.push(l);
    const own = main.some(l => n(l.rate) > 0 && (vehicleOf(l, 'LORRY') || ROAD.test(String(l.type || '')))), names = [...G.values()].map(g => [g.from && 'from ' + g.from, g.to && 'to ' + g.to].filter(Boolean).join(' '));
    return [{ ...rec, paperId: rec.id, lines: own ? L.filter(l => main.includes(l) || more.includes(l)) : rec.lines, also: names },
      ...[...G.values()].map((g, i) => ({ ...rec, id: rec.id + '~' + (i + 2), paperId: rec.id, origin: g.from || rec.origin, destination: g.to || rec.destination, originGeo: g.from ? null : rec.originGeo, destinationGeo: g.to ? null : rec.destinationGeo,
        pol: '', pod: '', consignee: g.to ? '' : rec.consignee, quotedTotal: null, slips: [], lines: [...g.lines, ...more] }))];
  }
  /** the quotation whose From and To say the most: the name the trip goes by */
  const fullest = rows => rows.slice().sort((a, b) => !!b.destinationGeo + !!b.originGeo - !!a.destinationGeo - !!a.originGeo || /,/.test(b.destination) + /,/.test(b.origin) - /,/.test(a.destination) - /,/.test(a.origin) || String(b.origin + b.destination).length - String(a.origin + a.destination).length)[0];
  root.BMQuoteCalc = { factsOf, lorryWords, hardOf, softOf, bodyOf, bareIn, BARE, named, onlyCar, HARD, SOFT, softPairs, withBody, KIND_NAME, ODD, LOWS, oneLorry, oneSet, sizeName, fitSize, ownLoad, sizesIn, kindRows, lackingRows, kindOfRow, rowName, LORRY_SIZE, isBed, lowPair, awayOf, trips, yard, apart, sameEnd, sameTrip, tripGroups, fullest, sstRate, airKg, noFx, forCargo, withFx, qty, perBox, amount, estimate, sections, unitWord, condWord, cargoOf, bucketOf, lorryClass, lorryOf, sameLorry, includedKinds, gaps, pctOn, BUCKETS, KINDS, UNIT_WORD, UNIT_HINT, COND_WORD, kindOf, LOADS, loads, forLoad, shippedLoads, quotedLoad, routeLoads, sameLoad, loadName, plainName, loadFam, loadOrder, isBoxLoad, boxes, boxesOf, vehicleOf, sameSize, feeName, unitOf, sizesOf, extras, together, linesFor };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteCalc;
})(typeof window !== 'undefined' ? window : globalThis);
