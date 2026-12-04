"""V1C22: road kilometres for land-transport fees, so RM per km can be compared without opening Google Maps.

The distance is looked up once per origin → destination pair and kept in the database (table bm_road_km):
  · automatically: OpenStreetMap place search + OSRM driving route (done by the browser, which already reaches
    those services; the server only stores the result), marked as an estimate;
  · or typed by a person (confirmed = 1), which always wins over the estimate.
Only land legs are measured (Service Codes 02x origin trucking and 07x destination delivery). Sea and air legs
never get a road distance.
"""
import json
import re
import time

TABLE = ('CREATE TABLE IF NOT EXISTS bm_road_km (pair_key TEXT PRIMARY KEY, origin TEXT, dest TEXT, '
         'origin_query TEXT, dest_query TEXT, origin_point TEXT, dest_point TEXT, km REAL, minutes REAL, '
         'status TEXT, source TEXT, confirmed INTEGER, updated_at TEXT, updated_by TEXT)')

NOISE = re.compile(r'\((?:[^)]*(?:NOT PRINTED|ADDRESS|N/A)[^)]*)\)|\bCONSIGNEE NOT PRINTED\b|\bADDRESS NOT PRINTED\b', re.I)
ROAD_STAGES = ('02', '07')
STATUSES = ('ok', 'no_road', 'not_found', 'manual')


def place(text):
    """Comparable form of a place name: upper case, no '(ADDRESS NOT PRINTED)', single spaces."""
    t = NOISE.sub(' ', str(text or ''))
    t = re.sub(r'[^A-Z0-9]+', ' ', t.upper()).strip()
    return t


def pair_key(origin, dest):
    a, b = place(origin), place(dest)
    return '%s>%s' % (a, b) if a and b and a != b else ''


def road_leg(record):
    """(from, to) of the lorry trip a fee pays for. A fee keeps the whole shipment route (factory → Surabaya); the
    road part is factory → port of loading for origin trucking (02x) and port of discharge → site for delivery
    (07x), when those ports are written on the record (sourceFrom / sourceTo)."""
    code = str(record.get('code') or '')[:2]
    origin, dest = record.get('origin') or '', record.get('dest') or ''
    src_from, src_to = record.get('sourceFrom') or '', record.get('sourceTo') or ''
    if code == '02' and place(src_from) and place(src_from) not in (place(origin), place(dest)):
        return origin, src_from
    if code == '07' and place(src_to) and place(src_to) not in (place(origin), place(dest)):
        return src_to, dest
    return origin, dest


def is_road_fee(record):
    code = str(record.get('code') or '')
    return code[:2] in ROAD_STAGES and bool(pair_key(*road_leg(record)))


def ensure_table(conn):
    conn.execute(TABLE)


def load(conn):
    ensure_table(conn)
    rows = conn.execute('SELECT pair_key, origin, dest, origin_query, dest_query, origin_point, dest_point, km, '
                        'minutes, status, source, confirmed, updated_at, updated_by FROM bm_road_km').fetchall()
    keys = ('pairKey', 'origin', 'dest', 'originQuery', 'destQuery', 'originPoint', 'destPoint', 'km', 'minutes',
            'status', 'source', 'confirmed', 'updatedAt', 'updatedBy')
    return {r[0]: dict(zip(keys, r)) for r in rows}


# 1C44: every page load asks for the known road distances — read through a fingerprinted snapshot (snapshots.py), so
# the table travels from Supabase only after a distance changed; the fingerprint covers every column of every row
VERSION_SQL = ("SELECT md5(coalesce(string_agg(pair_key || '|' || coalesce(origin,'') || '|' || coalesce(dest,'') || '|' || "
               "coalesce(origin_query,'') || '|' || coalesce(dest_query,'') || '|' || coalesce(origin_point,'') || '|' || "
               "coalesce(dest_point,'') || '|' || coalesce(CAST(km AS TEXT),'') || '|' || coalesce(CAST(minutes AS TEXT),'') || '|' || "
               "coalesce(status,'') || '|' || coalesce(source,'') || '|' || coalesce(CAST(confirmed AS TEXT),'') || '|' || "
               "coalesce(updated_at,'') || '|' || coalesce(updated_by,''), ',' ORDER BY pair_key), '')) FROM bm_road_km")


def listed(conn):
    import snapshots
    ensure_table(conn)
    try:
        rows = snapshots.cached(conn, 'road_km_1c44', VERSION_SQL, (), lambda c: list(load(c).values()))
    except Exception:  # noqa: BLE001 — the plain read, as before
        try:
            conn.rollback()
        except Exception:  # noqa: BLE001
            pass
        rows = list(load(conn).values())
    return [dict(r) for r in rows]


def _num(value, low, high):
    if value in (None, ''):
        return None
    v = float(value)
    if not (low <= v <= high):
        raise ValueError('value out of range')
    return round(v, 2)


def clean_route(item):
    """Validate one route sent by the browser; raises ValueError on anything odd."""
    if not isinstance(item, dict):
        raise ValueError('route must be an object')
    key = pair_key(item.get('origin'), item.get('dest'))
    if not key:
        raise ValueError('origin and destination are required and must differ')
    status = str(item.get('status') or 'ok')
    if status not in STATUSES:
        raise ValueError('unknown status')
    km = _num(item.get('km'), 0.1, 6000)
    if status in ('ok', 'manual') and km is None:
        raise ValueError('km required')
    point = lambda p: json.dumps([round(float(p[0]), 6), round(float(p[1]), 6)]) if isinstance(p, (list, tuple)) and len(p) == 2 else ''
    return {'pairKey': key, 'origin': str(item.get('origin'))[:200], 'dest': str(item.get('dest'))[:200],
            'originQuery': str(item.get('originQuery') or '')[:200], 'destQuery': str(item.get('destQuery') or '')[:200],
            'originPoint': point(item.get('originPoint')), 'destPoint': point(item.get('destPoint')),
            'km': km, 'minutes': _num(item.get('minutes'), 0, 100000), 'status': status,
            'source': 'Typed by a person' if status == 'manual' else str(item.get('source') or 'OpenStreetMap route (estimate)')[:120],
            'confirmed': 1 if status == 'manual' else 0}


def save(conn, routes, user=''):
    """Store routes. A confirmed (typed) distance is never replaced by an automatic estimate."""
    ensure_table(conn)
    have = load(conn)
    saved = []
    for item in routes[:500]:
        r = clean_route(item)
        old = have.get(r['pairKey'])
        if old and old.get('confirmed') and not r['confirmed']:
            continue
        conn.execute('DELETE FROM bm_road_km WHERE pair_key=?', (r['pairKey'],))
        conn.execute('INSERT INTO bm_road_km (pair_key, origin, dest, origin_query, dest_query, origin_point, '
                     'dest_point, km, minutes, status, source, confirmed, updated_at, updated_by) '
                     'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                     (r['pairKey'], r['origin'], r['dest'], r['originQuery'], r['destQuery'], r['originPoint'],
                      r['destPoint'], r['km'], r['minutes'], r['status'], r['source'], r['confirmed'],
                      time.strftime('%Y-%m-%dT%H:%M:%S'), str(user or '')[:120]))
        saved.append(r['pairKey'])
    return saved


def forget(conn, origin, dest):
    ensure_table(conn)
    conn.execute('DELETE FROM bm_road_km WHERE pair_key=?', (pair_key(origin, dest),))


def land_fees(records, routes):
    """Land-transport fees with their road km and RM per km (only when the km is known)."""
    out = []
    for r in records:
        if r.get('_archived') or not is_road_fee(r):
            continue
        leg_from, leg_to = road_leg(r)
        key = pair_key(leg_from, leg_to)
        route = routes.get(key) or {}
        km = route.get('km') if route.get('status') in ('ok', 'manual') else None
        try:
            net = float(r.get('netRM')) if r.get('netRM') not in (None, '') else None
        except (TypeError, ValueError):
            net = None
        out.append({'id': r.get('id'), 'project': r.get('projectNo') or r.get('shipment') or '',
                    'supplier': r.get('supplier') or '', 'invoiceRef': r.get('invoiceRef') or '',
                    'invoiceDate': r.get('invoiceDate') or '', 'code': r.get('code') or '',
                    'description': r.get('description') or '', 'origin': leg_from, 'dest': leg_to,
                    'shipmentRoute': '%s → %s' % (r.get('origin') or '', r.get('dest') or ''), 'container': r.get('equipmentDisplay') or r.get('container') or '',
                    'quantity': r.get('quantity'), 'uom': r.get('uom') or '', 'netRM': net, 'pairKey': key,
                    'km': km, 'kmStatus': route.get('status') or 'pending', 'kmSource': route.get('source') or '',
                    'kmConfirmed': bool(route.get('confirmed')),
                    'rmPerKm': round(net / km, 2) if net is not None and km else None})
    return out
