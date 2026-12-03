/* BoilerMech 1C23 — km for every fee line, from the route survey in route_km_data.js.
   Road: Google Maps driving distance between the exact companies (the place Google matched is shown).
   Sea:  Port Klang → port along the shipping lanes (1C39: the sea-lane engine trips and quotations use).
   A shipment from Boilermech to Sibu = road Boilermech → Westport + sea Westport → Sibu.
   Names are matched however they are written (“ISPOC INTERGRATED…”, “BOILERMERCH SDN BHD · SUBANG”).
   1C39: feeKm(r) — the km one fee is divided by, the same in the fee details, its map card and Insights. */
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
    const label = legs.map(l => `${place(l.from).split(',')[0]} → ${place(l.to).split(',')[0]}: ${Number(l.km).toLocaleString('en-MY', { maximumFractionDigits: 1 })} km (${l.mode === 'road' ? (l.approx ? 'Google Maps, town level' : 'Google Maps') : l.mode === 'sea' ? 'sea lane' : 'air'})`).join(' + ');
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
  const KM_UOM = /^(?:PER\s*)?KMS?$/i;
  const short = id => place(id).split(',')[0];
  /** 1C39 · The km one fee is divided by — the same in the fee details, its map card and Insights per km:
      · the km billed on the fee line (printed on the invoice, or a quantity in KM);
      · a lorry / trucking line: the road it drives (factory → port of loading for origin trucking, port of discharge
        → site for delivery; the whole route when it is all road) × the trips billed;
      · any other fee: the whole route of the shipment (every fee of the shipment shares it).
      {km, total, trips, scope 'line' | 'route', billed, label, key} or {km: null, reason}. */
  function feeKm(r) {
    if (!r || typeof r !== 'object') return null;
    const a = r.anchors || {}, q = Number(r.quantity);
    // the km the supplier charged: a chargeable distance, or the quantity of a line billed per km
    const billed = Number(a.chargeableDistanceKm) > 0 ? Number(a.chargeableDistanceKm) : (q > 0 && KM_UOM.test(String(r.uom || '').trim()) ? q : null);
    if (billed) return { km: billed, total: billed, trips: 1, scope: 'line', billed: true,
      label: Number(a.chargeableDistanceKm) > 0 ? (a.distanceBasis || 'chargeable km on the fee line') : 'km billed (quantity in KM)' };
    // the lorry route kept with the fee when it was imported (Invoice Intelligence / AI Verification): one trip
    if (Number(a.distanceKm) > 0) {
      const t = isTrip(r) ? trips(r) : 1, km = Number(a.distanceKm);
      return { km, total: km * t, trips: t, scope: 'line', billed: true, label: a.distanceBasis || 'road km kept with the fee when it was imported' };
    }
    const rt = forRecord(r);
    if (!rt || !(rt.km > 0)) return { km: null, reason: rt && rt.reason || 'route not known' };
    if (isTrip(r)) {
      const t = trips(r), legs = rt.legs || [];
      const ship = legs.findIndex(l => l.mode !== 'road');
      if (ship >= 0) {                                    // road + sea (or air): the lorry drives one road leg of it
        const last = legs.length - 1 - legs.slice().reverse().findIndex(l => l.mode !== 'road');
        const delivery = String(r.code || '').slice(0, 2) === '07';
        const leg = delivery ? legs.slice(last + 1).filter(l => l.mode === 'road').pop() : legs.slice(0, ship).filter(l => l.mode === 'road')[0];
        if (!leg) return { km: null, reason: (delivery ? 'delivery' : 'lorry') + ' fee, but this route has no road ' + (delivery ? 'after' : 'before') + ' the ' + (legs[ship].mode === 'air' ? 'flight' : 'sea') };
        const km = Number(leg.km);
        return { km, total: km * t, trips: t, scope: 'line', key: rt.key, leg,
          label: `${short(leg.from)} → ${short(leg.to)}: ${fmt(km)} km (${leg.approx ? 'Google Maps, town level' : 'Google Maps'}) — the road leg of the shipment` };
      }
      return { km: rt.km, total: rt.km * t, trips: t, scope: 'line', key: rt.key, label: rt.label + (rt.approx ? ' — ' + rt.approx : '') };
    }
    return { km: rt.km, total: rt.km, trips: 1, scope: 'route', key: rt.key, label: rt.label + (rt.approx ? ' — ' + rt.approx : '') };
  }
  const escH = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const fmt = v => Number(v).toLocaleString('en-MY', { maximumFractionDigits: 1 });
  const money = v => Number(v).toLocaleString('en-MY', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  /** “Road KM · RM per km” of a fee (fee details). */
  function feeKmHtml(r, given) {
    const f = given || feeKm(r);
    if (!f || !(f.total > 0)) return 'Not recorded' + (f && f.reason ? ' · ' + escH(f.reason) : '');
    const net = typeof r.netRM === 'number' && Number.isFinite(r.netRM) ? r.netRM : null;
    const per = net != null ? ` · <b>RM ${money(net / f.total)} per km</b> <small>(${f.billed ? 'this fee ÷ the km on the fee line'
      : f.scope === 'line' ? 'this fee ÷ ' + (f.trips > 1 ? f.trips + ' trips × ' + fmt(f.km) + ' km' : 'the km of the trip') : 'this fee ÷ the whole route'})</small>` : '';
    return `${escH(fmt(f.km))} KM${f.trips > 1 ? ' × ' + f.trips + ' trips' : ''} <small>(${escH(f.label)})</small>${per}`;
  }
  window.BMRouteTable = { canon, route, forRecord, isTrip, trips, place, feeKm, feeKmHtml, data: D };
  // routes saved in the database (new companies) arrive a moment after the page: then the map is worked out again
  const loadSaved = () => { if (window.BMRoadKm && BMRoadKm.loadRoutes) BMRoadKm.loadRoutes().then(() => { if (window.BMCostMap) BMCostMap.refresh(); }).catch(() => {}); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(loadSaved, 400)); else setTimeout(loadSaved, 400);
})();
