/* BoilerMech 1C23 — km for every fee line, from the route survey in route_km_data.js.
   Road: Google Maps driving distance between the exact companies (the place Google matched is shown).
   Sea:  Port Klang → port along the usual shipping lane (Google Maps has no sea routes).
   A shipment from Boilermech to Sibu = road Boilermech → Westport + sea Westport → Sibu.
   Names are matched however they are written (“ISPOC INTERGRATED…”, “BOILERMERCH SDN BHD · SUBANG”). */
(function () {
  'use strict';
  const D = window.BM_ROUTE_KM || { aliases: [], places: {}, routes: {} };
  const RX = D.aliases.map(([p, id]) => [new RegExp(p), id]);
  const norm = s => String(s == null ? '' : s).toUpperCase().replace(/\s+/g, ' ').trim();
  const memo = new Map();

  function canon(text) {
    const u = norm(text);
    if (memo.has(u)) return memo.get(u);
    let id = null;
    for (const [rx, i] of RX) if (rx.test(u)) { id = i; break; }
    memo.set(u, id);
    return id;
  }
  const place = id => (D.places[id] || {}).name || id;
  const leg = (a, b) => {
    const f = D.routes[a + '>' + b];
    if (f) return Object.assign({ from: a, to: b }, f);
    const r = D.routes[b + '>' + a];
    return r ? Object.assign({ from: a, to: b, reverse: true }, r) : null;
  };
  const isPort = id => /^S_|^PK$|^KLIA$|^PVG$/.test(id || '');

  /** km between two places written any way: {km, mode, legs[], label, approx} or {km:null, reason}. */
  function route(originText, destText) {
    const a = canon(originText), b = canon(destText);
    if (!a || !b) return saved(originText, destText) || { km: null, reason: (!a ? 'origin' : 'destination') + ' not recognised: ' + (!a ? originText : destText) };
    if (a === 'X' || b === 'X') return { km: null, reason: 'address not printed on the invoice' };
    if (a === b) return { km: null, reason: 'same place (no transport between two places)' };
    let legs = [];
    const direct = leg(a, b);
    if (direct) legs = [direct];
    else if (b === 'KLIA' || a === 'PVG') { const x = leg('PVG', 'KLIA'); if (x) legs = [x]; }
    else if (/^S_/.test(b) && !/^S_/.test(a)) {          // to a port across the sea: lorry to Westport, then the ship
      const sea = leg('PK', b);
      const road = a === 'PK' ? null : leg(a, 'PK');
      if (sea && (a === 'PK' || road)) legs = road ? [road, sea] : [sea];
    } else if (/^S_/.test(a) && !/^S_/.test(b)) {        // imported: ship to Port Klang, then the lorry
      const sea = leg(a, 'PK');
      const road = b === 'PK' ? null : leg('PK', b);
      if (sea && (b === 'PK' || road)) legs = road ? [sea, road] : [sea];
    }
    if (!legs.length) return saved(originText, destText) || { km: null, reason: 'route not surveyed yet: ' + place(a) + ' → ' + place(b), from: a, to: b };
    const km = Math.round(legs.reduce((s, l) => s + Number(l.km || 0), 0) * 10) / 10;
    const mode = legs.some(l => l.mode === 'sea') ? (legs.some(l => l.mode === 'road') ? 'road+sea' : 'sea') : legs[0].mode;
    const approx = legs.map(l => l.approx).filter(Boolean);
    const label = legs.map(l => `${place(l.from).split(',')[0]} → ${place(l.to).split(',')[0]}: ${l.km} km (${l.mode === 'road' ? (l.approx ? 'Google Maps, town level' : 'Google Maps') : l.mode === 'sea' ? 'sea lane' : 'air'})`).join(' + ');
    return { km, mode, legs, label, approx: approx.join('; '), key: a + '>' + b, from: a, to: b,
      fromName: place(a), toName: place(b) };
  }

  /* a new company / route: the distance worked out automatically in Invoice Intelligence (or typed) and saved */
  function saved(o, d) {
    const r = window.BMRoadKm && BMRoadKm.cached && BMRoadKm.cached(o, d);
    if (!r) return null;
    const typed = r.status === 'manual' || r.confirmed;
    return { km: Number(r.km), mode: 'road', legs: [], key: 'S:' + r.pairKey, approx: typed ? '' : 'estimate — check',
      label: `${String(o).split(/[,·]/)[0]} → ${String(d).split(/[,·]/)[0]}: ${r.km} km (${typed ? 'typed by a person' : 'OpenStreetMap estimate'})` };
  }
  const recMemo = new WeakMap();
  /** The route of one fee line (origin / destination, else the route printed on the invoice). */
  function forRecord(r) {
    if (!r || typeof r !== 'object') return null;
    if (recMemo.has(r)) return recMemo.get(r);
    let out = route(r.origin, r.dest);
    if (out.km == null && (r.sourceFrom || r.sourceTo)) {
      const alt = route(r.sourceFrom || r.origin, r.sourceTo || r.dest);
      if (alt.km != null) out = alt;
    }
    if (out.km != null || /address not printed|same place/.test(out.reason || '')) recMemo.set(r, out);
    return out;
  }
  /** Lorry / trucking lines carry the km per trip; other fees share the route once per shipment. */
  function isTrip(r) {
    return /^0[27]/.test(String(r.code || '')) || /\b(LORRY|TRAILER|TRUCK|HAULAGE|TRANSPORT(ATION)?|DELIVERY|PRIME MOVER|LOWBED|LOW BED)\b/i.test(String(r.description || ''));
  }
  function trips(r) {
    const q = Number(r.quantity), u = String(r.uom || '').toUpperCase();
    return Number.isFinite(q) && q > 0 && q <= 50 && /^(PER\s*)?(TRIPS?|TRUCKS?|LORR(Y|IES)|UNITS?|TRAILERS?|NOS?)$/.test(u) ? q : 1;
  }
  window.BMRouteTable = { canon, route, forRecord, isTrip, trips, place, data: D };
  // routes saved in the database (new companies) arrive a moment after the page: then the map is worked out again
  const loadSaved = () => { if (window.BMRoadKm && BMRoadKm.loadRoutes) BMRoadKm.loadRoutes().then(() => { if (window.BMCostMap) BMCostMap.refresh(); }).catch(() => {}); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(loadSaved, 400)); else setTimeout(loadSaved, 400);
})();
