/* BoilerMech 1C85 — what a supplier's quotation comes to, fee by fee (Quote records, Start a job, the job's worksheet).
   A quote record's fees are rates per unit: per CBM, per W/M (the bigger of CBM and tonnes — 1 CBM = 1,000 kg), per KG,
   per TON, per B/L, per set, per shipment, per trip, per container, per day … with a minimum charge, a currency (and its
   exchange rate), SST or not, and whether it is charged always, only if incurred, at cost, or to be advised; an
   alternative (a tailgate truck instead of the normal one) is not counted.
     BMQuoteCalc.qty(line, cargo)       → how many units the cargo makes (cargo: {cbm, kg, trips, conts})
     BMQuoteCalc.amount(line, cargo)    → rate × qty × exchange rate, at least the minimum (MYR) — null when not counted
     BMQuoteCalc.estimate(rec, cargo)   → {sections:[{name, rows:[{line, qty, amount, counted}], total}], fees, sst, total, check}
     BMQuoteCalc.sections(rec)          → the fees under their headings, in the quotation's order
     BMQuoteCalc.unitWord(u) · condWord(c) · cargoOf(rec) */
(function (root) {
  'use strict';
  const UNIT_WORD = { CBM: 'CBM', 'W/M': 'W/M', KG: 'kg', TON: 'ton', BL: 'B/L', SET: 'set', SHPT: 'shipment', TRIP: 'trip', CONT: 'container', DAY: 'day', HOUR: 'hour', LOT: 'lot', UNIT: 'unit', TXN: 'transaction', '%': '%' };
  const UNIT_HINT = { CBM: 'per cubic metre', 'W/M': 'per CBM or tonne, whichever is more (1 CBM = 1,000 kg)', KG: 'per kilogram', TON: 'per tonne', BL: 'per bill of lading', SET: 'per set', SHPT: 'per shipment', TRIP: 'per trip', CONT: 'per container', DAY: 'per day', HOUR: 'per hour', LOT: 'lump sum', UNIT: 'per unit', TXN: 'per transaction', '%': 'a percentage' };
  const COND_WORD = { '': 'Always', if: 'If incurred', cost: 'At cost', tba: 'To be advised' };
  const unitWord = u => UNIT_WORD[String(u || 'TRIP').toUpperCase()] || String(u || '').toLowerCase();
  const condWord = c => COND_WORD[c || ''] || '';
  const n = v => { const x = parseFloat(String(v == null ? '' : v).replace(/,/g, '')); return isFinite(x) ? x : null; };
  /** the cargo a record was quoted for (what its own estimate uses) */
  function cargoOf(rec) { const c = (rec && rec.cargo) || {}; return { cbm: n(c.cbm), kg: n(c.kg), trips: 1, conts: 1 }; }
  function qty(line, cargo) {
    cargo = cargo || {}; const u = String(line.uom || 'TRIP').toUpperCase(); const cbm = n(cargo.cbm), kg = n(cargo.kg);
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
    const r = n(line.rate); if (r == null || r <= 0) return null; const q = qty(line, cargo); if (q == null) return null;
    const fx = line.currency && line.currency !== 'MYR' ? (n(line.fx) || null) : 1; if (fx == null) return null;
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
  function estimate(rec, cargo) {
    cargo = cargo || cargoOf(rec); const pct = n(rec && rec.sstPercent) || 0;
    let fees = 0, sst = 0, missing = 0;
    const secs = sections(rec).map(sec => { let total = 0;
      const rows = sec.lines.map(line => { const a = amount(line, cargo); const counted = a != null;
        if (counted) { total += a; fees += a; if (line.sst) sst += a * pct / 100; }
        else if (!line.cond && !line.alt) missing++;
        return { line, qty: qty(line, cargo), amount: a, counted }; });
      return { name: sec.name, rows, total: Math.round(total * 100) / 100 }; });
    fees = Math.round(fees * 100) / 100; sst = Math.round(sst * 100) / 100;
    const total = Math.round((fees + sst) * 100) / 100;
    // the supplier's own total, when written, against what the fees read come to (for the quote's own cargo only)
    const qt = (rec && rec.quotedTotal) || {}; const theirs = n(qt.total) != null ? n(qt.total) : n(qt.before);
    const mine = n(qt.total) != null ? total : fees;
    const check = theirs != null ? { theirs, mine, diff: Math.round((mine - theirs) * 100) / 100, ok: Math.abs(mine - theirs) <= Math.max(1, theirs * 0.005) } : null;
    return { sections: secs, fees, sst, total, sstPercent: pct, missing, check };
  }
  /* 1C85 · the kind of a fee, to compare quotations that list different fees: each fee by its kind (quote_aligner.js
     families), else by its words and its heading. */
  const BUCKETS = [['freight', 'Freight & surcharges'], ['port', 'Port & handling'], ['docs', 'Customs & documents'], ['haul', 'Delivery & haulage'], ['other', 'Other fees']];
  const FAM = { freight: /^(OCEAN_FREIGHT|AIR_FREIGHT|BUNKER|LSF|LSS|RATE_RESTORATION|CMC|CHANNEL|RECOVERY|THC_INCREASE|ECRS|ADJUSTMENT|WAR_CONGESTION|PEAK_GRI|VGM)$/,
    port: /^(THC|CFS_LCL|HANDLING_ADMIN|GATE_DEPOT|STUFFING|PORT_CHARGES|STORAGE|EDI)$/,
    docs: /^(CUSTOMS|DOCUMENTATION|BILL_OF_LADING|DELIVERY_ORDER|PERMIT_ESCORT|SURVEY_INSPECTION|TAX)$/, haul: /^(HAULAGE)$/ };
  function bucketOf(l) {
    const t = String((l && l.type) || ''), sec = String((l && l.section) || '').toLowerCase(), u = String((l && l.uom) || '').toUpperCase();
    let f = ''; try { f = root.BMQuoteAligner ? root.BMQuoteAligner.family(t) || '' : ''; } catch (_) { f = ''; }
    if (/fumigat|insurance|ispm/i.test(t)) return 'other';
    if (/\b(ocean|sea|air)\s+freight\b|^\s*freight\b/i.test(t)) return 'freight';
    for (const k of ['freight', 'port', 'docs', 'haul']) if (FAM[k].test(f)) return k;
    // "Port Klang to Miri" at so much per CBM is the sea freight; a heading says the rest
    if (/^(CBM|W\/M|TON|KG)$/.test(u) && /\b(to|ex)\b/i.test(t) && !/transport|lorry|truck|deliver|haulage/i.test(t)) return 'freight';
    if (/transport|haulage|lorry|truck|deliver|trucking/i.test(t)) return 'haul';
    if (/custom|declar|document|permit|\bk[1-9]\b|smk|forwarding|agency|miti|micci|endorse|cpc/i.test(t)) return 'docs';
    if (/terminal|\bthc\b|handling|depot|gate|cfs|warehouse|storage|stuff|port charge|attendance|removal/i.test(t)) return 'port';
    if (/freight|door to port|port to port|sea|ocean|vessel|shipping/.test(sec)) return 'freight';
    if (/deliver|haulage|transport|trucking/.test(sec)) return 'haul';
    if (/custom|document|clearance|forwarding/.test(sec)) return 'docs';
    if (/terminal|handling|port|local charge|destination|origin/.test(sec)) return 'port';
    return 'other';
  }
  root.BMQuoteCalc = { qty, amount, estimate, sections, unitWord, condWord, cargoOf, bucketOf, BUCKETS, UNIT_WORD, UNIT_HINT, COND_WORD };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.BMQuoteCalc;
})(typeof window !== 'undefined' ? window : globalThis);
