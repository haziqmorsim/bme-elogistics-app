"""1C38 · Places and road distance for From / To (Request trips and quotations).

The browser has its own list of Malaysian, Singapore, Brunei and southern Thai towns, ports, airports, industrial parks
and postcodes (web/bm_places_data.js) and suggests from it while the user types. This module is the online part:

  search(q)       more places (estates, mills, factories, streets) from OpenStreetMap (Photon), when the list has few
  route(a, b)     the real road distance and driving time between two points, from the OpenStreetMap road network
                  (OSRM). The user never types a distance.

Both are cached (memory + the bm_place_cache table), so the same route is asked from the routing service once.
When the routing service cannot be reached the distance is estimated from the straight line and marked as estimated.
Peninsular Malaysia ↔ Borneo has no road: that is reported, not a made-up distance.
"""
import datetime
import json
import math
import os
import re
import threading
import time
import urllib.parse
import urllib.request

import db_backend as db
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
CACHE = '''CREATE TABLE IF NOT EXISTS bm_place_cache (key TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL)'''
UA = 'BoilerMech-Logistics/1.0 (internal transport quotations)'
# public OpenStreetMap routing (OSRM, car profile) — the FOSSGIS server first, the OSRM demo server second
ROUTERS = ('https://routing.openstreetmap.de/routed-car/route/v1/driving/',
           'https://router.project-osrm.org/route/v1/driving/')
PHOTON = 'https://photon.komoot.io/api/'
REGION = (99.0, 0.8, 119.5, 7.7)          # lon/lat box: Malaysia, Singapore, Brunei, southern Thailand
LORRY = 1.3                               # a laden lorry takes about 1.3 × the car's time (speed limits 70–80 km/h)
_mem = {}
_mem_lock = threading.Lock()
_turn = threading.Lock()                  # one request to the public services at a time, ≥ 1 s apart (their fair-use rule)
_last = [0.0]


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _cache_get(key):
    with _mem_lock:
        if key in _mem:
            return _mem[key]
    try:
        with db.connect(DB, timeout=10) as c:
            c.execute(CACHE)
            row = c.execute('SELECT payload FROM bm_place_cache WHERE key=?', (key,)).fetchone()
        if row:
            val = json.loads(row[0])
            with _mem_lock:
                _mem[key] = val
            return val
    except Exception:
        pass
    return None


def _cache_put(key, val):
    with _mem_lock:
        if len(_mem) > 2000:
            _mem.clear()
        _mem[key] = val
    try:
        with db.connect(DB, timeout=10) as c:
            c.execute(CACHE)
            c.execute('DELETE FROM bm_place_cache WHERE key=?', (key,))
            c.execute('INSERT INTO bm_place_cache(key,payload,created_at) VALUES(?,?,?)', (key, json.dumps(val, separators=(',', ':')), _now()))
            c.commit()
    except Exception:
        pass


def _get_json(url, timeout=6):
    if os.environ.get('BM_OFFLINE') == '1':       # 1D15: a server without internet — say so at once, no waiting
        raise OSError('no internet on this server')
    with _turn:
        wait = 1.0 - (time.monotonic() - _last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read(3_000_000).decode('utf-8'))
        finally:
            _last[0] = time.monotonic()


def point(text):
    """'3.0738,101.5183' → (lat, lon)."""
    m = re.fullmatch(r'\s*(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*', str(text or ''))
    if not m:
        raise ValueError('A place needs its position (lat,lon) — pick it from the list')
    lat, lon = float(m.group(1)), float(m.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError('Position out of range')
    return round(lat, 5), round(lon, 5)


def straight_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def island(p):
    """'borneo' (Sabah, Sarawak, Labuan, Brunei) or 'mainland' (Peninsula incl. Penang by its bridges, Singapore,
    Thailand) — there is no road between the two."""
    return 'borneo' if p[1] >= 109.0 else 'mainland'


def _decode_polyline(s, precision=5):
    pts, i, lat, lon, f = [], 0, 0, 0, 10 ** precision
    while i < len(s):
        for which in (0, 1):
            shift = result = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                result |= (b & 0x1f) << shift
                shift += 5
                if b < 0x20:
                    break
            d = ~(result >> 1) if result & 1 else result >> 1
            if which == 0:
                lat += d
            else:
                lon += d
        pts.append([round(lat / f, 5), round(lon / f, 5)])
    return pts


def _thin(pts, n=240):
    if len(pts) <= n:
        return pts
    step = (len(pts) - 1) / (n - 1)
    return [pts[round(i * step)] for i in range(n)]


def _drive(a, b):
    """Road a → b from OSRM: dict, 'noroute', or None when no routing service answered (then err is in the dict)."""
    a, b = (round(a[0], 5), round(a[1], 5)), (round(b[0], 5), round(b[1], 5))
    key = 'drive:%.5f,%.5f;%.5f,%.5f' % (a[0], a[1], b[0], b[1])
    hit = _cache_get(key)
    if hit:
        return hit
    coords = '%.5f,%.5f;%.5f,%.5f' % (a[1], a[0], b[1], b[0])          # OSRM wants lon,lat
    err = ''
    for base_url in ROUTERS:
        try:
            d = _get_json(base_url + coords + '?overview=simplified&geometries=polyline&alternatives=false&steps=false')
        except Exception as e:                                          # unreachable, slow, refused — try the next one
            err = str(e)[:120]
            continue
        if d.get('code') == 'NoRoute':
            _cache_put(key, 'noroute')
            return 'noroute'
        rs = d.get('routes') or []
        if d.get('code') != 'Ok' or not rs or not rs[0].get('distance'):
            err = str(d.get('code') or 'no route')[:60]
            continue
        r = rs[0]
        try:
            pts = _thin(_decode_polyline(r.get('geometry') or ''))
        except Exception:
            pts = []
        out = {'km': round(r['distance'] / 1000.0, 1), 'carMin': round(r.get('duration', 0) / 60.0),
               'line': pts or [list(a), list(b)], 'snapped': [w.get('distance') for w in d.get('waypoints') or []][:2]}
        _cache_put(key, out)
        return out
    return {'unreachable': True, 'err': err}


# 1C39: the company's everyday leg, measured exactly in the route survey (Google Maps, 1 Dec 2026). A trip or quotation
# over the same two places says the same km as the fee records in Journey and Insights.
KNOWN_ROAD = [((3.03, 101.584), (2.9488, 101.3082), 45.1, 'BoilerMech ↔ Westports: Google Maps driving distance (route survey)')]


def _known_road(a, b):
    for p, q, km, src in KNOWN_ROAD:
        if (straight_km(a, p) < 0.6 and straight_km(b, q) < 0.6) or (straight_km(a, q) < 0.6 and straight_km(b, p) < 0.6):
            return km, src
    return None


def _road_leg(a, b, label_a='', label_b=''):
    """One lorry leg: OSRM, or the straight line × 1.25 when no routing service answered (marked estimated)."""
    line = straight_km(a, b)
    if line < 0.3:
        return {'mode': 'road', 'km': round(line, 1), 'carMin': 1, 'lorryMin': 1, 'estimated': False, 'line': [list(a), list(b)],
                'from': label_a, 'to': label_b}
    known = _known_road(a, b)
    if known:
        leg = _road_leg_measured(a, b, label_a, label_b, line)
        if leg is None:
            return None
        k = known[0] / leg['km'] if leg['km'] else 1.0
        return {**leg, 'km': known[0], 'carMin': round(leg['carMin'] * k) if not leg['estimated'] else round(known[0] / 55 * 60),
                'lorryMin': round(leg['lorryMin'] * k) if not leg['estimated'] else round(known[0] / 45 * 60), 'estimated': False,
                'known': known[1]}
    return _road_leg_measured(a, b, label_a, label_b, line)


def _road_leg_measured(a, b, label_a, label_b, line):
    d = _drive(a, b)
    if d == 'noroute':
        return None
    if d.get('unreachable'):
        km = line * (1.25 if line > 30 else 1.35)
        return {'mode': 'road', 'km': round(km, 1), 'carMin': round(km / 80 * 60), 'lorryMin': round(km / 60 * 60), 'estimated': True,
                'line': [list(a), list(b)], 'from': label_a, 'to': label_b, 'detail': d.get('err', '')}
    return {'mode': 'road', 'km': d['km'], 'carMin': d['carMin'], 'lorryMin': round(d['carMin'] * LORRY), 'estimated': False,
            'line': d['line'], 'from': label_a, 'to': label_b, 'snapped': d.get('snapped')}


SEA_KMH = 14 * 1.852          # a feeder / general cargo ship at about 14 knots
ENGINE = 4          # route results: 3 = 1C39 (sea lanes + open-water shortcuts); 4 = 1C64 (far places on one continent go by sea)
# 1C64: on one piece of land but farther apart than this (Subang → Abidjan, Shanghai, Chennai, Dubai…) the goods go by
# sea: road to the nearest port, the shipping lane, road from the port. Never a lorry estimate across continents.
FAR_KM = 1500


def _sea_trip(a, b, ma, mb):
    """Road to the port, sea along the shipping lanes, road from the port: the legs and the totals."""
    import sea_lanes
    def port_for(p, mass):
        near = sea_lanes.nearest_ports(p, mass, n=1) if mass is not None else []
        if not near:                                                   # no port listed on that land: the nearest one
            q = min(sea_lanes.ports(), key=lambda q: straight_km(p, (q['lat'], q['lon'])))
            return q
        return near[0][0]
    pa, pb = port_for(a, ma), port_for(b, mb)
    A, B = (pa['lat'], pa['lon']), (pb['lat'], pb['lon'])
    legs = []
    if straight_km(a, A) > 1.0:
        r1 = _road_leg(a, A, '', pa['name'])
        if r1:
            legs.append(r1)
    sea = sea_lanes.sea_route(A, B)
    if not sea:
        return None
    legs.append({'mode': 'sea', 'km': sea['km'], 'hours': round(sea['km'] / SEA_KMH, 1), 'line': sea['line'],
                 'from': pa['name'], 'to': pb['name'], 'estimated': True})
    if straight_km(B, b) > 1.0:
        r2 = _road_leg(B, b, pb['name'], '')
        if r2:
            legs.append(r2)
    road = [l for l in legs if l['mode'] == 'road']
    total = round(sum(l['km'] for l in legs), 1)
    line = []
    for l in legs:
        line += l['line'] if not line else l['line'][1:]
    return {'km': total, 'legs': legs, 'mode': 'road+sea' if road else 'sea', 'portFrom': pa['name'], 'portTo': pb['name'],
            'roadKm': round(sum(l['km'] for l in road), 1), 'seaKm': sea['km'], 'seaHours': round(sea['km'] / SEA_KMH, 1),
            'lorryMin': round(sum(l['lorryMin'] for l in road)), 'carMin': round(sum(l['carMin'] for l in road)),
            'estimated': any(l.get('estimated') and l['mode'] == 'road' for l in legs), 'line': line,
            'source': 'Road: OpenStreetMap road network (OSRM) · Sea: along the shipping lanes, worked out by the system '
                      '(usually within about 3% of published port-to-port distances; no map service measures sea routes)'}


def route(a, b):
    """Distance a → b. a, b: (lat, lon). On the same land: by road (km, car and lorry minutes, the line). Across the
    sea (Peninsula ↔ Sabah / Sarawak, abroad): road to the nearest port, sea along the shipping lanes, road from the
    port — with each leg. estimated=True when a road leg had to be estimated (routing service not reachable)."""
    import sea_lanes
    a, b = (round(a[0], 5), round(a[1], 5)), (round(b[0], 5), round(b[1], 5))
    line = straight_km(a, b)
    base = {'straightKm': round(line, 1), 'from': list(a), 'to': list(b)}
    if line < 0.05:
        return {**base, 'km': 0.0, 'carMin': 0, 'lorryMin': 0, 'source': 'Same place', 'estimated': False, 'line': [list(a), list(b)]}
    key = 'route4:%.5f,%.5f;%.5f,%.5f' % (a[0], a[1], b[0], b[1])     # route4: 1C64 far places by sea
    hit = _cache_get(key)
    if hit:
        return {**hit, 'cached': True}
    try:
        ma, mb = sea_lanes.landmass(*a), sea_lanes.landmass(*b)
    except Exception:                                                  # no land data: the old Peninsula / Borneo rule
        ma, mb = island(a), island(b)
    out = None
    far = line > FAR_KM
    if ma is not None and ma == mb and not far:
        leg = _road_leg(a, b)
        if leg:
            out = {**base, 'km': leg['km'], 'carMin': leg['carMin'], 'lorryMin': leg['lorryMin'], 'estimated': leg['estimated'],
                   'mode': 'road', 'line': leg['line'], 'snapped': leg.get('snapped'),
                   'source': 'Estimated (straight line × 1.25) — the road map service could not be reached; it is worked out again next time'
                   if leg['estimated'] else (leg['known'] if leg.get('known') else 'Road distance · OpenStreetMap road network (OSRM)'), 'at': _now()}
            if not leg['estimated'] and not leg.get('known') and (leg['km'] < line * 0.98 or leg['km'] > line * 2.6 + 15):
                out['check'] = 'Unusual detour for this distance — check the From / To places'
    if out is None:                                                    # across the sea, or no road between them
        trip = _sea_trip(a, b, ma, mb)
        if trip is not None and far and ma is not None and ma == mb:
            trip['source'] = ('Overseas — %s km apart in a straight line, so by sea: lorry to the port, the shipping lane, '
                              'lorry from the port. ' % format(round(line), ',')) + trip['source']
            trip['overseas'] = True
        if trip is None and far and ma is not None and ma == mb:      # no port found: say so, never a lorry estimate
            return {**base, 'km': None, 'noRoad': True, 'overseas': True, 'estimated': False, 'line': [list(a), list(b)],
                    'source': 'Overseas — no shipping lane could be worked out between these places'}
        if trip is None:
            return {**base, 'km': None, 'noRoad': True, 'estimated': False, 'line': [list(a), list(b)],
                    'source': 'No road and no shipping lane found between these places'}
        out = {**base, **trip, 'at': _now()}
    out['engine'] = ENGINE
    if not out.get('estimated'):
        _cache_put(key, out)
    return out


_KIND = {'industrial': 'i', 'aerodrome': 'a', 'harbour': 'p', 'port': 'p', 'ferry_terminal': 'p', 'factory': 'i', 'works': 'i',
         'warehouse': 'i', 'city': 't', 'town': 't', 'village': 't', 'suburb': 't', 'hamlet': 't', 'neighbourhood': 't'}


def search(q, near=None):
    """More places from OpenStreetMap: estates, mills, factories, streets. [{name, area, lat, lon, kind}]."""
    q = re.sub(r'\s+', ' ', str(q or '')).strip()[:80]
    if len(q) < 3:
        return {'places': []}
    key = 'search:' + q.lower()
    hit = _cache_get(key)
    if hit is not None:
        return {'places': hit, 'cached': True}
    # 1C39: worldwide (customers abroad, foreign ports), with places near Malaysia first
    near = near or (3.1, 101.6)
    params = {'q': q, 'limit': '10', 'lang': 'en', 'lat': '%.4f' % near[0], 'lon': '%.4f' % near[1], 'location_bias_scale': '0.3'}
    try:
        d = _get_json(PHOTON + '?' + urllib.parse.urlencode(params), timeout=5)
    except Exception as e:
        return {'places': [], 'error': 'Online place search is not reachable right now', 'detail': str(e)[:120]}
    out, seen = [], set()
    for f in d.get('features') or []:
        p = f.get('properties') or {}
        g = (f.get('geometry') or {}).get('coordinates') or []
        if len(g) < 2 or not p.get('name') and not p.get('street'):
            continue
        name = p.get('name') or ' '.join(x for x in (p.get('housenumber'), p.get('street')) if x)
        area = ', '.join(dict.fromkeys(x for x in (p.get('district'), p.get('city') or p.get('county'), p.get('state'),
                                                   p.get('postcode'), p.get('country') if p.get('countrycode') != 'MY' else '') if x and x != name))
        k = (name.lower(), round(g[1], 3), round(g[0], 3))
        if k in seen:
            continue
        seen.add(k)
        out.append({'name': name[:120], 'area': area[:160], 'lat': round(g[1], 5), 'lon': round(g[0], 5),
                    'kind': _KIND.get(p.get('osm_value'), 'o'), 'country': p.get('countrycode') or ''})
    _cache_put(key, out)
    return {'places': out}
