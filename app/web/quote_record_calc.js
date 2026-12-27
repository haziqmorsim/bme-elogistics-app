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
  /** the cargo a record was quoted for (what its own estimate uses): its CBM and weight, and — 1C87 — the trips and the
   *  containers it priced (the most on one of its fees), so that other quotations are compared for as many. own: the
   *  record's own fees use their printed qty */
  function cargoOf(rec) {
    const c = (rec && rec.cargo) || {}; const most = u => Math.max(1, ...((rec && rec.lines) || [])
      .filter(l => !l.alt && !l.cond && String(l.uom || '').toUpperCase() === u && n(l.qty) > 0).map(l => n(l.qty)));
    return { cbm: n(c.cbm), kg: n(c.kg), trips: most('TRIP'), conts: most('CONT'), own: (rec && rec.id) || true };
  }
  function qty(line, cargo) {
    cargo = cargo || {}; const u = String(line.uom || 'TRIP').toUpperCase(); const cbm = n(cargo.cbm), kg = n(cargo.kg);
    // the quotation itself: each fee for as many as it priced ("2 x 40HC"), else one — the trips and containers of the
    // cargo (the most priced on one fee) are for comparing other quotations with it
    if (cargo.own && COUNTED.test(u)) return n(line.qty) > 0 ? n(line.qty) : 1;
    // 1C87 · a job's cargo on the supplier's own quotation (cargo.mine): the trips and the containers the job says, else
    // the quotation's printed quantity ("crane × 2 days", "escort × 1 trip"); the job's CBM and weight for the rest
    if (cargo.mine && COUNTED.test(u)) { const said = u === 'TRIP' ? n(cargo.trips) : u === 'CONT' ? n(cargo.conts) : null;
      return said > 0 ? said : n(line.qty) > 0 ? n(line.qty) : 1; }
    if (u === 'CBM') return cbm != null ? cbm : 1;
    if (u === 'W/M') { const w = Math.max(cbm || 0, kg != null ? kg / 1000 : 0); return w > 0 ? Math.round(w * 1000) / 1000 : 1; }
    if (u === 'KG') return kg != null ? kg : 1;
    if (u === 'TON') return kg != null ? Math.round(kg / 10) / 100 : 1;
    if (u === 'TRIP') return n(cargo.trips) || 1;
    if (u === 'CONT') return n(cargo.conts) || 1;
    if (u === '%') return null;
    return 1;
  }
  /** what the line comes to in MYR, at least its minimum; null for a line not counted (if incurred, at cost, to be
   *  advised, an alternative, a percentage, no rate) */
  function amount(line, cargo, force) {
    if (!line || (!force && (line.cond || line.alt))) return null;
    const r = n(line.rate); if (r == null || r === 0) return null; const q = qty(line, cargo); if (q == null) return null;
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
  function estimate(rec, cargo) {
    cargo = cargo || cargoOf(rec); const pct = n(rec && rec.sstPercent) || 0;
    // another quotation's cargo: as many trips and containers, but not its printed quantities
    if (cargo.own && cargo.own !== true && !(rec && rec.id === cargo.own)) cargo = { ...cargo, own: false };
    if (cargo.mine && cargo.mine !== true && !(rec && rec.id === cargo.mine)) cargo = { ...cargo, mine: false };
    let fees = 0, sst = 0, missing = 0;
    const secs = sections(rec).map(sec => ({ name: sec.name, rows: sec.lines.map(line => { const a = amount(line, cargo);
      return { line, qty: qty(line, cargo), amount: a, counted: a != null }; }) }));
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
    fees = Math.round(fees * 100) / 100; sst = Math.round(sst * 100) / 100;
    const total = Math.round((fees + sst) * 100) / 100;
    // the supplier's own total, when written, against what the fees read come to (for the quote's own cargo only)
    const qt = (rec && rec.quotedTotal) || {}; const theirs = n(qt.total) != null ? n(qt.total) : n(qt.before);
    const mine = n(qt.total) != null ? total : fees;
    const near = v => Math.abs(v - theirs) <= Math.max(1, theirs * 0.005);
    const check = theirs != null ? { theirs, mine, diff: Math.round((mine - theirs) * 100) / 100, ok: near(mine) } : null;
    // 1C87: a charge written only in their terms that every shipment pays is counted here; their printed total may leave it out
    if (check && !check.ok) {
      let extra = 0;
      for (const row of all) { const l = row.line;
        if (row.counted && l.from === 'terms' && !l.cond && !l.alt) extra += row.amount * (n(qt.total) != null && l.sst ? 1 + pct / 100 : 1); }
      extra = Math.round(extra * 100) / 100;
      if (extra > 0 && near(mine - extra)) { check.ok = true; check.terms = Math.round((mine - theirs) * 100) / 100; }
    }
    return { sections: secs, fees, sst, total, sstPercent: pct, missing, check };
  }
  /* 1C85 · the kind of a fee, to compare quotations that list different fees: each fee by its kind (quote_aligner.js
     families), else by its words and its heading. */
  const BUCKETS = [['freight', 'Freight & surcharges'], ['port', 'Port & handling'], ['docs', 'Customs & documents'], ['haul', 'Delivery & haulage'], ['other', 'Other fees']];
  const KINDS = new Set(BUCKETS.map(b => b[0]));
  const FAM = { freight: /^(OCEAN_FREIGHT|AIR_FREIGHT|BUNKER|LSF|LSS|RATE_RESTORATION|CMC|CHANNEL|RECOVERY|THC_INCREASE|ECRS|ADJUSTMENT|WAR_CONGESTION|PEAK_GRI|VGM)$/,
    port: /^(THC|CFS_LCL|HANDLING_ADMIN|GATE_DEPOT|STUFFING|PORT_CHARGES|STORAGE|SEAL)$/,
    docs: /^(CUSTOMS|DOCUMENTATION|BILL_OF_LADING|DELIVERY_ORDER|PERMIT_ESCORT|SURVEY_INSPECTION|TAX|EDI|COURIER)$/, haul: /^(HAULAGE|CRANE|TOLL|WAITING)$/ };
  // 1C87 · words of each kind beyond the fee families — English and Malay, as quotations write them
  const W_OTHER = /fumigat|insurance|insurans|ispm|phyto|cancel|batal|penalt|bank\s+charge|admin\s+for\s+payment|discount|rebate|potongan|diskaun/i;
  const W_ALLIN = /\ball[\s-]*in\b|door[\s-]*to[\s-]*(door|port)|port[\s-]*to[\s-]*door|\bd2d\b|\bdtd\b|\bddp\b|\bdap\b\s+rate|total\s+package|lump\s*sum\s+(rate|price)\s+for\s+(the\s+)?shipment/i;
  const W_HAUL = /transport|haulage|lorry|lorries|truck|trailer|flatbed|low\s*-?(bed|loader)|prime\s+mover|deliver|pick[\s-]*up|collection|cartage|tipper|wheeler|\b\d{1,2}\s*-?\s*(t|ton|tonne)s?\b.*\b(lorry|truck)|crane|forklift|rigg|lifting|hiab|mobili[sz]|demobili[sz]|manpower|man\s*power|labou?r|worker|unload|offload|loading|escort\s+vehicle|waiting|standby|toll|overnight|pengangkutan|\blori\b|\btrak\b|treler|hantar|penghantaran|memunggah|punggah|\bmuat\b|pekerja|buruh|menunggu|\btol\b|kren/i;
  const W_DOCS = /custom|kastam|declar|pengisytiharan|borang|document|dokumen|permit|lesen|licen[cs]e|\bk[1-9]\b|smk|forwarding|agency|ejen|miti|micci|sirim|endorse|cpc|certificate|sijil|\bcoo\b|form\s+[a-z]\b|\bb\s*\/\s*l\b|bill\s+of\s+lading|way\s*bill|\bawb\b|\bd\s*\/\s*o\b|delivery\s+order|\bedi\b|manifest|telex|courier|duty|duti|cukai|\btax\b/i;
  const W_PORT = /terminal|\bthc\b|handling|pengendalian|depot|gate|cfs|warehouse|gudang|storage|simpanan|stuff|port\s+(charge|due)|pelabuhan|wharf|berth|attendance|removal|lift\s*(on|off)|lolo|seal|demurrage|detention|plug|reefer|scanning|\bweigh(ing|bridge)?\b/i;
  const W_FREIGHT = /freight|tambang|\bbaf\b|\bcaf\b|\blss\b|\blsf\b|bunker|fuel|surcharge|\bgri\b|peak\s+season|\bpss\b|vessel|shipping\s+line|sea\s+transport|ocean|air\s+cargo/i;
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
    if (/^\s*(1\s*x\s*)?(20|40|45)\s*'?\s*(gp|dc|dv|hc|hq|fr|ot|rf|ft)?\s*'?\s*(container)?\s*$/i.test(t)) return rec && rec.mode === 'Land' ? 'haul' : 'freight';
    if (/stevedor|tally|lashing/i.test(t)) return 'port';
    if (/^\s*(any\s+)?(other|others|misc\w*|sundr\w*|lain-lain)\b|\bincidental\s+charges?\b/i.test(t) && !f) return 'other';
    if (/\bagency\s+(fee|charges?)\b|customs?\s+agent|ejen/i.test(t)) return 'docs';
    if (W_ALLIN.test(t) && !/^(HAULAGE)$/.test(f)) return 'freight';
    if (/\b(ocean|sea|air|coastal|barge|marine)\s+freight\b|^\s*freight\b/i.test(t)) return 'freight';
    if (/^(CBM|W\/M|TON|KG)$/.test(u) && /\b(to|ex)\b/i.test(t) && !W_HAUL.test(t) && !/^(THC|CFS_LCL|HANDLING_ADMIN|STORAGE)$/.test(f)) return 'freight';
    if (/escort\s+(vehicle|car)|pilot\s+(vehicle|car)/i.test(t)) return 'haul';
    if (/\b(permit|lesen|licen[cs]e)\b/i.test(t)) return 'docs';
    for (const k of ['freight', 'port', 'docs', 'haul']) if (FAM[k].test(f)) return k;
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
  root.BMQuoteCalc = { qty, amount, estimate, sections, unitWord, condWord, cargoOf, bucketOf, includedKinds, gaps, pctOn, BUCKETS, KINDS, UNIT_WORD, UNIT_HINT, COND_WORD };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteCalc;
})(typeof window !== 'undefined' ? window : globalThis);
