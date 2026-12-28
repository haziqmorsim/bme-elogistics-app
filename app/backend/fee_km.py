"""1C40 · The km and the tonnes of a fee line — the server's copy of web/route_km_table.js (BMRouteTable), so the
quotation's history check and the assistant measure a fee exactly as the fee details, its map card and Insights do.

  fee_km(r)  the km one fee is divided by:
             · the km the supplier charged (a chargeable distance, or a quantity in KM);
             · the lorry route kept with the fee when it was imported (one trip × the trips billed);
             · a lorry / trucking line: the road it drives (factory → port of loading for origin trucking, port of
               discharge → site for delivery; the whole route when it is all road) × the trips billed;
             · any other fee: the whole route of the shipment.
  lorry_t(r) the size of the lorry paid for (rated tonnes — not the cargo).
  cargo_t(r) the weight of the cargo (on the line, printed for the shipment, or the project's).

The places and the km come from web/route_km_data.js (the route survey), read here as it is: one set of data, two
copies of the same rules, kept equal by tests/python/test_v1c40_fee_km_parity.py."""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_DATA = None
_RX = None
_MEMO = {}


def _data():
    global _DATA, _RX
    if _DATA is None:
        try:
            txt = (ROOT / 'web' / 'route_km_data.js').read_text(encoding='utf-8')
            _DATA = json.loads(txt[txt.index('{'):txt.rindex('}') + 1])
        except (OSError, ValueError):
            _DATA = {'aliases': [], 'places': {}, 'routes': {}}
        _RX = []
        for pattern, pid in _DATA.get('aliases') or []:
            try:
                _RX.append((re.compile(pattern), pid))
            except re.error:
                continue
    return _DATA


def _r1(x):
    """Rounded to 0.1 as JavaScript's Math.round(x * 10) / 10 does (half up)."""
    return math.floor(float(x) * 10 + 0.5) / 10


def fmt(v):
    """1,583.2 / 45.1 / 286 — as Number.toLocaleString('en-MY', {maximumFractionDigits: 1})."""
    x = math.floor(abs(float(v)) * 10 + 0.5) / 10
    s = '{:,.1f}'.format(x)
    if s.endswith('.0'):
        s = s[:-2]
    return ('-' if float(v) < 0 and x else '') + s


def _norm(s):
    return re.sub(r'\s+', ' ', str('' if s is None else s).upper()).strip()


def canon(text):
    """One id per real place, however it is written (BMRouteTable.canon)."""
    _data()
    u = _norm(text)
    if u in _MEMO:
        return _MEMO[u]
    pid = None
    for rx, i in _RX:
        if rx.search(u):
            pid = i
            break
    _MEMO[u] = pid
    return pid


def place(pid):
    return (_data()['places'].get(pid) or {}).get('name') or pid


def _short(pid):
    return place(pid).split(',')[0]


def _leg(a, b):
    R = _data()['routes']
    f = R.get(a + '>' + b)
    if f:
        return {'from': a, 'to': b, **f}
    f = R.get(b + '>' + a)
    return {'from': a, 'to': b, 'reverse': True, **f} if f else None


def _saved(origin, dest, saved):
    """A route kept in the database (bm_road_km: typed by a person, or worked out in Invoice Intelligence)."""
    if not saved:
        return None
    import road_km
    k = road_km.pair_key(origin, dest)
    r = saved.get(k) if k else None
    if not r or r.get('status') not in ('ok', 'manual'):
        return None
    try:
        km = float(r.get('km'))
    except (TypeError, ValueError):
        return None
    if not km > 0:
        return None
    typed = r.get('status') == 'manual' or bool(r.get('confirmed'))
    return {'km': km, 'mode': 'road', 'legs': [], 'key': 'S:' + k, 'approx': '' if typed else 'estimate — check',
            'label': '%s → %s: %s km (%s)' % (re.split(r'[,·]', str(origin))[0], re.split(r'[,·]', str(dest))[0], r.get('km'),
                                             'typed by a person' if typed else 'OpenStreetMap estimate')}


def _mode_word(l):
    if l.get('mode') == 'road':
        return 'Google Maps, town level' if l.get('approx') else 'Google Maps'
    return 'sea lane' if l.get('mode') == 'sea' else 'air'


def route(origin_text, dest_text, saved=None):
    """km between two places written any way: {km, mode, legs, label, approx, key, from, to} or {km: None, reason}."""
    a, b = canon(origin_text), canon(dest_text)
    if not a or not b:
        return _saved(origin_text, dest_text, saved) or {
            'km': None, 'reason': ('origin' if not a else 'destination') + ' not recognised: ' + str(origin_text if not a else dest_text)}
    if a == 'X' or b == 'X':
        return {'km': None, 'reason': 'address not printed on the invoice'}
    if a == b:
        return {'km': None, 'reason': 'same place (no transport between two places)'}
    legs = []
    direct = _leg(a, b)
    if direct:
        legs = [direct]
    elif b == 'KLIA' or a == 'PVG':
        x = _leg('PVG', 'KLIA')
        if x:
            legs = [x]
    elif b.startswith('S_') and not a.startswith('S_'):              # to a port across the sea: lorry to Westport, then the ship
        sea = _leg('PK', b)
        road = None if a == 'PK' else _leg(a, 'PK')
        if sea and (a == 'PK' or road):
            legs = [road, sea] if road else [sea]
    elif a.startswith('S_') and not b.startswith('S_'):              # imported: ship to Port Klang, then the lorry
        sea = _leg(a, 'PK')
        road = None if b == 'PK' else _leg('PK', b)
        if sea and (b == 'PK' or road):
            legs = [sea, road] if road else [sea]
    if not legs:
        return _saved(origin_text, dest_text, saved) or {
            'km': None, 'reason': 'route not surveyed yet: %s → %s' % (place(a), place(b)), 'from': a, 'to': b}
    km = _r1(sum(float(l.get('km') or 0) for l in legs))
    modes = {l.get('mode') for l in legs}
    mode = ('road+sea' if 'road' in modes else 'sea') if 'sea' in modes else legs[0].get('mode')
    label = ' + '.join('%s → %s: %s km (%s)' % (_short(l['from']), _short(l['to']), fmt(l.get('km') or 0), _mode_word(l)) for l in legs)
    return {'km': km, 'mode': mode, 'legs': legs, 'label': label, 'approx': '; '.join(l['approx'] for l in legs if l.get('approx')),
            'key': a + '>' + b, 'from': a, 'to': b, 'fromName': place(a), 'toName': place(b)}


def for_record(r, saved=None):
    """The route of one fee line (origin / destination, else the route printed on the invoice)."""
    if not isinstance(r, dict):
        return None
    out = route(r.get('origin'), r.get('dest'), saved)
    if out.get('km') is None and (r.get('sourceFrom') or r.get('sourceTo')):
        alt = route(r.get('sourceFrom') or r.get('origin'), r.get('sourceTo') or r.get('dest'), saved)
        if alt.get('km') is not None:
            out = alt
    return out


_TRIP_WORDS = re.compile(r'\b(LORRY|LORRIES|TRAILER|TRUCK|TRUCKING|CARTAGE|DRAYAGE|HAULAGE|TRANSPORT(ATION)?|DELIVERY|PRIME MOVER|LOWBED|LOW BED)\b', re.I)
# 1C41: a crane / forklift hire that loads a lowbed is not a lorry trip (only codes 02 / 07 are trips whatever they say)
_LIFT_WORDS = re.compile(r'\b(CRANE|FORK\s*-?\s*LIFT|LIFTING|RIGGING)\b', re.I)
_TRIP_UOM = re.compile(r'^(PER\s*)?(TRIPS?|TRUCKS?|LORR(Y|IES)|UNITS?|TRAILERS?|NOS?)$')
_KM_UOM = re.compile(r'^(?:PER\s*)?KMS?$', re.I)


def _num(v):
    try:
        x = float(str(v).replace(',', '')) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def is_trip(r):
    """Lorry / trucking lines carry the km per trip; other fees share the route once per shipment."""
    if re.match(r'0[27]', str(r.get('code') or '')):
        return True
    d = str(r.get('description') or '')
    return bool(_TRIP_WORDS.search(d)) and not _LIFT_WORDS.search(d)


def trips(r):
    q = _num(r.get('quantity'))
    u = str(r.get('uom') or '').upper()
    return q if q is not None and 0 < q <= 50 and _TRIP_UOM.match(u) else 1


_BEFORE_PLACE = re.compile(r"^(?:(?:LORRY|LORRIES|TRAILER|TRUCK|TRUCKING|CARTAGE|DRAYAGE|HAULAGE|TRANSPORT(?:ATION)?|DELIVERY|PRIME MOVER|LOW ?BED|LOW LOADER|CONTAINER|INLAND|CHARGES?|FEES?|COST|FROM|EX|PICK[ -]?UP)(?![A-Z])\s*|\d+\s*(?:TON(?:NER|NE)?S?|T|FT|HC|GP|')(?![A-Z])\s*|[-:,(]\s*)+")
_AFTER_PLACE = re.compile(r"\s*(?:\(|,?\s+\d+\s*(?:TON|T\b|FT|HC|GP|')|-\s).*$")


def name_leg(text):
    """1D32: the road a lorry fee names itself ("Haulage Subang to Port Klang") — on a job by sea the job's own route says nothing about it"""
    two = re.split(r'\s+(?:TO|→|->|=>)\s+', _norm(text), maxsplit=1)
    if len(two) != 2:
        return None
    a, b = canon(_BEFORE_PLACE.sub('', two[0])), canon(_AFTER_PLACE.sub('', two[1]))
    if not a or not b or a == b or 'X' in (a, b):
        return None
    leg = _leg(a, b)
    return leg if leg and leg.get('mode') == 'road' and (leg.get('km') or 0) > 0 else None


def fee_km(r, saved=None):
    """The km one fee is divided by (BMRouteTable.feeKm): {km, total, trips, scope, billed, label, key} or {km: None, reason}."""
    if not isinstance(r, dict):
        return None
    a = r.get('anchors') if isinstance(r.get('anchors'), dict) else {}
    q = _num(r.get('quantity'))
    chg = _num(a.get('chargeableDistanceKm'))
    billed = chg if chg and chg > 0 else (q if q and q > 0 and _KM_UOM.match(str(r.get('uom') or '').strip()) else None)
    if billed:
        return {'km': billed, 'total': billed, 'trips': 1, 'scope': 'line', 'billed': True,
                'label': (a.get('distanceBasis') or 'chargeable km on the fee line') if chg and chg > 0 else 'km billed (quantity in KM)'}
    dk = _num(a.get('distanceKm'))
    if dk and dk > 0:
        t = trips(r) if is_trip(r) else 1
        return {'km': dk, 'total': dk * t, 'trips': t, 'scope': 'line', 'billed': True,
                'label': a.get('distanceBasis') or 'road km kept with the fee when it was imported'}
    rt = for_record(r, saved)
    own = name_leg(r.get('description')) if is_trip(r) and (not rt or not (rt.get('km') or 0) > 0 or any(l.get('mode') != 'road' for l in rt.get('legs') or [])) else None
    if own:
        t, km = trips(r), float(own['km'])
        return {'km': km, 'total': km * t, 'trips': t, 'scope': 'line', 'key': own['from'] + '>' + own['to'], 'leg': own,
                'label': '%s → %s: %s km (%s) — the trip the fee names' % (_short(own['from']), _short(own['to']), fmt(km), 'Google Maps, town level' if own.get('approx') else 'Google Maps')}
    if not rt or not (rt.get('km') or 0) > 0:
        return {'km': None, 'reason': (rt or {}).get('reason') or 'route not known'}
    if is_trip(r):
        t = trips(r)
        legs = rt.get('legs') or []
        ship = next((i for i, l in enumerate(legs) if l.get('mode') != 'road'), -1)
        if ship >= 0:                                                    # road + sea (or air): the lorry drives one road leg
            last = max(i for i, l in enumerate(legs) if l.get('mode') != 'road')
            delivery = str(r.get('code') or '')[:2] == '07'
            road_after = [l for l in legs[last + 1:] if l.get('mode') == 'road']
            road_before = [l for l in legs[:ship] if l.get('mode') == 'road']
            leg = (road_after[-1] if road_after else None) if delivery else (road_before[0] if road_before else None)
            if not leg and not delivery and not r.get('code') and ship == 0 and road_after:   # 1D32: an import: the lorry drives after the sea
                leg = road_after[-1]
            if not leg:
                return {'km': None, 'reason': '%s fee, but this route has no road %s the %s' % (
                    'delivery' if delivery else 'lorry', 'after' if delivery else 'before', 'flight' if legs[ship].get('mode') == 'air' else 'sea')}
            km = float(leg['km'])
            return {'km': km, 'total': km * t, 'trips': t, 'scope': 'line', 'key': rt['key'], 'leg': leg,
                    'label': '%s → %s: %s km (%s) — the road leg of the shipment' % (
                        _short(leg['from']), _short(leg['to']), fmt(km), 'Google Maps, town level' if leg.get('approx') else 'Google Maps')}
        return {'km': rt['km'], 'total': rt['km'] * t, 'trips': t, 'scope': 'line', 'key': rt['key'],
                'label': rt['label'] + (' — ' + rt['approx'] if rt.get('approx') else '')}
    return {'km': rt['km'], 'total': rt['km'], 'trips': 1, 'scope': 'route', 'key': rt['key'],
            'label': rt['label'] + (' — ' + rt['approx'] if rt.get('approx') else '')}


_TN = re.compile(r'(?<![\w.])(\d{1,3}(?:\.\d)?)\s*(?:-\s*)?(?:T|TON|TONS|TONNE|TONNES|TONNER|MT)(?![A-Z])', re.I)
_NOT_LORRY = re.compile(r'\b(?:MOBILE\s+CRANE|CRAWLER\s+CRANE|TOWER\s+CRANE|FORK\s*-?\s*LIFT)', re.I)


def lorry_t(r):
    """The size of the lorry a transport line paid for, in tonnes ("20T/40FT", "10 TON LORRY") — not the cargo."""
    if not isinstance(r, dict):
        return None
    a = r.get('anchors') if isinstance(r.get('anchors'), dict) else {}
    if not (is_trip(r) or re.search(r'road|lorry', str(a.get('transportMode') or ''), re.I) or a.get('vehicleRatedTonnage')):
        return None
    texts = [(a.get('vehicleRatedTonnage'), 'lorry size on the transport record'), (r.get('tonnage'), 'lorry size on the fee line'),
             (' '.join(str(x) for x in (a.get('vehicleType'), r.get('equipmentDisplay')) if x), 'equipment'),
             (r.get('description'), 'fee description')]
    for text, src in texts:
        t = str(text or '')
        if not t or _NOT_LORRY.search(t):
            continue
        m = _TN.search(t)
        if not m:
            continue
        v = float(m.group(1))
        if 0 < v <= 60:
            return {'t': v, 'label': fmt(v) + ' t lorry', 'src': src}
    return None


def cargo_t(r):
    """The weight of the cargo in tonnes: billed on the line, printed for the shipment, or the project's cargo weight."""
    if not isinstance(r, dict):
        return None
    a = r.get('anchors') if isinstance(r.get('anchors'), dict) else {}
    sa = r.get('shipmentAnchors') if isinstance(r.get('shipmentAnchors'), dict) else {}
    q = _num(r.get('quantity'))
    u = str(r.get('uom') or '').strip().upper()
    pos = lambda v: (_num(v) if (_num(v) or 0) > 0 else None)
    v = pos(a.get('chargeableWeightKg')) or pos(a.get('weightKg')) or (q if q and q > 0 and re.match(r'^(?:PER\s*)?KGS?$', u) else None) \
        or (q * 1000 if q and q > 0 and re.match(r'^(?:PER\s*)?(?:MT|TONS?|TONNES?)$', u) else None)
    if v:
        return {'t': v / 1000, 'scope': 'line', 'src': 'billed weight on the fee line'}
    v = pos(sa.get('shipmentWeightKg'))
    if v:
        return {'t': v / 1000, 'scope': 'shipment', 'src': 'shipment weight printed on the invoice'}
    v = pos(r.get('weightKg'))
    if v:
        return {'t': v / 1000, 'scope': 'project', 'src': 'project cargo weight'}
    return None


def measures(r, saved=None):
    """km and tonnes of a fee line, with RM per km / per lorry tonne / per t·km for its NET (the history check, the assistant)."""
    net = _num(r.get('netRM'))
    f = fee_km(r, saved) or {}
    lt = lorry_t(r)
    ct = cargo_t(r)
    out = {'km': f.get('km'), 'kmTotal': f.get('total'), 'trips': f.get('trips'), 'kmScope': f.get('scope'), 'kmLabel': f.get('label') or f.get('reason') or '',
           'kmBilled': bool(f.get('billed')), 'lorryT': lt['t'] if lt else None, 'lorryLabel': lt['label'] if lt else '',
           'cargoT': ct['t'] if ct else None, 'cargoScope': ct['scope'] if ct else '', 'cargoSrc': ct['src'] if ct else ''}
    if net and net > 0:
        total = f.get('total') or 0
        out['perKm'] = round(net / total, 2) if total > 0 else None
        trips_n = f.get('trips') or (trips(r) if is_trip(r) else 1)
        out['perLorryT'] = round(net / (lt['t'] * trips_n), 2) if lt else None
        out['perTkm'] = round(net / (lt['t'] * total), 4) if lt and total > 0 and f.get('scope') == 'line' else None
        out['perCargoT'] = round(net / ct['t'], 2) if ct and ct['scope'] == 'line' else None
    return out
