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


def route(a, b):
    """Road distance a → b. a, b: (lat, lon). Returns km (1 decimal), car and lorry minutes, the line for the map,
    where it came from, and estimated=True when the routing service could not be reached."""
    a, b = (round(a[0], 5), round(a[1], 5)), (round(b[0], 5), round(b[1], 5))
    line = straight_km(a, b)
    base = {'straightKm': round(line, 1), 'from': list(a), 'to': list(b)}
    if line < 0.05:
        return {**base, 'km': 0.0, 'carMin': 0, 'lorryMin': 0, 'source': 'Same place', 'estimated': False, 'line': [list(a), list(b)]}
    if island(a) != island(b):
        return {**base, 'km': None, 'noRoad': True, 'source': 'No road between Peninsular Malaysia and Borneo — sea freight needed',
                'estimated': False, 'line': [list(a), list(b)]}
    key = 'route:%.5f,%.5f;%.5f,%.5f' % (a[0], a[1], b[0], b[1])
    hit = _cache_get(key)
    if hit:
        return {**hit, 'cached': True}
    coords = '%.5f,%.5f;%.5f,%.5f' % (a[1], a[0], b[1], b[0])          # OSRM wants lon,lat
    err = ''
    for base_url in ROUTERS:
        try:
            d = _get_json(base_url + coords + '?overview=simplified&geometries=polyline&alternatives=false&steps=false')
        except Exception as e:                                          # unreachable, slow, refused — try the next one
            err = str(e)[:120]
            continue
        if d.get('code') == 'NoRoute':
            out = {**base, 'km': None, 'noRoad': True, 'source': 'No road route found (OpenStreetMap)', 'estimated': False,
                   'line': [list(a), list(b)]}
            _cache_put(key, out)
            return out
        rs = d.get('routes') or []
        if d.get('code') != 'Ok' or not rs or not rs[0].get('distance'):
            err = str(d.get('code') or 'no route')[:60]
            continue
        r = rs[0]
        km = r['distance'] / 1000.0
        car = r.get('duration', 0) / 60.0
        try:
            pts = _thin(_decode_polyline(r.get('geometry') or ''))
        except Exception:
            pts = []
        out = {**base, 'km': round(km, 1), 'carMin': round(car), 'lorryMin': round(car * LORRY), 'estimated': False,
               'source': 'Road distance · OpenStreetMap road network (OSRM)', 'line': pts or [list(a), list(b)],
               'snapped': [w.get('distance') for w in d.get('waypoints') or []][:2], 'at': _now()}
        # a road is never shorter than the straight line, and seldom 2.5× longer — a point far from any road is said
        if km < line * 0.98 or km > line * 2.6 + 15:
            out['check'] = 'Unusual detour for this distance — check the From / To places'
        _cache_put(key, out)
        return out
    # the routing service could not be reached: estimate from the straight line (Malaysian roads ≈ 1.25 × straight)
    km = line * (1.25 if line > 30 else 1.35)
    return {**base, 'km': round(km, 1), 'carMin': round(km / 80 * 60), 'lorryMin': round(km / 60 * 60), 'estimated': True,
            'source': 'Estimated (straight line × 1.25) — the road map service could not be reached; it is worked out again next time',
            'detail': err,
            'line': [list(a), list(b)]}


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
    params = {'q': q, 'limit': '10', 'lang': 'en', 'bbox': ','.join(str(x) for x in REGION)}
    if near:
        params.update({'lat': '%.4f' % near[0], 'lon': '%.4f' % near[1]})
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
        if p.get('countrycode') not in (None, 'MY', 'SG', 'BN', 'TH'):
            continue
        name = p.get('name') or ' '.join(x for x in (p.get('housenumber'), p.get('street')) if x)
        area = ', '.join(dict.fromkeys(x for x in (p.get('district'), p.get('city') or p.get('county'), p.get('state'),
                                                   p.get('postcode')) if x and x != name))
        k = (name.lower(), round(g[1], 3), round(g[0], 3))
        if k in seen:
            continue
        seen.add(k)
        out.append({'name': name[:120], 'area': area[:160], 'lat': round(g[1], 5), 'lon': round(g[0], 5),
                    'kind': _KIND.get(p.get('osm_value'), 'o'), 'country': p.get('countrycode') or ''})
    _cache_put(key, out)
    return {'places': out}
