"""1C36 · Request (trips): the engineer asks for transport — customer, from, to, validity date and the lorries
(e.g. 20T 40ft × 1, 10T 24ft × 1). The trip is kept in a small table (bm_trip_requests) so similar earlier trips and
quotations can be found and reused, a quotation can be created from it with the suppliers' lorry rates filled in, and
the price history of the same route and lorry can be drawn per supplier.

Also the register of supplier quotations already used (bm_supplier_quote_registry): a supplier's quotation (same file,
or same supplier + same quotation number) is used for one quotation only — scanning it again shows where it was used.
"""
import datetime
import hashlib
import json
import os
import re
import uuid

import audit_actor
import db_backend as db
import job_numbers
import once
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TRIPS = '''CREATE TABLE IF NOT EXISTS bm_trip_requests (id TEXT PRIMARY KEY, payload TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL)'''
REGISTRY = '''CREATE TABLE IF NOT EXISTS bm_supplier_quote_registry (key TEXT PRIMARY KEY, kind TEXT NOT NULL,
    quotation_id TEXT NOT NULL DEFAULT '', supplier TEXT NOT NULL DEFAULT '', quote_ref TEXT NOT NULL DEFAULT '',
    trip_id TEXT NOT NULL DEFAULT '', used_by TEXT NOT NULL DEFAULT '', used_at TEXT NOT NULL)'''
MAX_LORRIES = 12


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _clean(v, n=200):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:n]


def _date(v):
    v = _clean(v, 10)
    if v and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', v):
        raise ValueError('Dates must be YYYY-MM-DD')
    return v


# ── vehicle types (mirrors web/bm_lorry.js) ──────────────────────────────────────────────────────────────────────
_FT = re.compile(r"(\d{1,2}(?:\.\d)?)\s*(?:-\s*)?(?:ft\b|feet\b|foot\b|fts\b|'(?!\s*s\b)|’|′)", re.I)
_MTR = re.compile(r'(?<![\d.])(\d{1,2}(?:\.\d)?)\s*(?:m|meter|metre|meters|metres)\b(?!\s*(?:3|³))', re.I)
_T = re.compile(r'(?<![\w.])(\d{1,3}(?:\.\d)?)\s*(?:-\s*)?(?:t|ton|tons|tonne|tonnes|tonner|mt|tan)(?![a-z])', re.I)
_CONT = re.compile(r"(?<![\d.])(20|40|45)\s*(?:['’′]|ft\b|feet\b)?\s*-?\s*(gp|dc|dv|hc|hq|rf|reefer|ot|open\s*top|fr|flat\s*rack|iso\s*tank|tank|container|ctnr|cntr|box)\b", re.I)
_KINDS = [
    ('hiab', r'\b(hiab|lorry\s*(?:with\s*)?crane|crane\s*lorry|boom\s*truck|truck\s*(?:mounted\s*)?crane|self[\s-]*loader)\b', 'lorry crane (HIAB)'),
    ('crane', r'\b(mobile\s*crane|crawler\s*crane|rough\s*terrain\s*crane|all\s*terrain\s*crane|tower\s*crane|crane)\b', 'crane'),
    ('forklift', r'\bfork\s*-?\s*lift(?:er)?\b|\bforklift\b', 'forklift'),
    ('lowloader', r'\blow\s*-?\s*(?:loader|bed|boy)\b|\blowbed\b|\blowloader\b|\bLL\b|\bmulti[\s-]*axle\b|\bmodular\s*trailer\b', 'low loader'),
    ('container', r'\bcontainers?\b|\bctnrs?\b|\bcntrs?\b|\bskeletal\b|\bskele\b', 'container'),
    ('boxvan', r'\bbox\s*-?\s*van\b|\bpanel\s*van\b|\bclosed\s*(?:van|lorry|truck|body)\b', 'box van'),
    ('curtain', r'\bcurtain\s*-?\s*sider?\b', 'curtain sider'),
    ('tipper', r'\btipper\b|\bdump\s*truck\b', 'tipper'),
    ('reefer', r'\breefer\b|\brefrigerated\b|\bchiller\s*(?:lorry|truck)\b', 'refrigerated'),
    ('primemover', r'\bprime\s*-?\s*mover\b|\btractor\s*head\b|\bhaulier\b', 'prime mover'),
    ('highfence', r'\bhigh\s*-?\s*(?:fence[ds]?|side[ds]?|sided)\b|\bpagar\s*tinggi\b', 'high fence lorry'),   # 1C59
    ('flatbed', r'\bflat\s*-?\s*bed\b|\bflatbed\b|\bflat\s*deck\b|\bopen\s*(?:trailer|deck)\b', 'flatbed'),
    ('trailer', r'\b(?:semi[\s-]*)?trailer\b|\bextendable\b', 'trailer'),
    ('van', r'\bvan\b', 'van'),
    ('lorry', r'\blorr(?:y|ies)\b|\btrucks?\b|\btonner\b|\bwheeler\b|\bcargo\s*truck\b|\bopen\s*lorry\b', 'lorry'),
]
_KINDS = [(k, re.compile(p, re.I), lab) for k, p, lab in _KINDS]
KIND_LABEL = {k: lab for k, _, lab in _KINDS}
_ROAD = {'lorry', 'flatbed', 'trailer', 'primemover', 'highfence', ''}
_CODES = {'gp': 'GP', 'dc': 'GP', 'dv': 'GP', 'box': 'GP', 'container': '', 'ctnr': '', 'cntr': '', 'hc': 'HC', 'hq': 'HC', 'rf': 'RF',
          'reefer': 'RF', 'ot': 'OT', 'opentop': 'OT', 'fr': 'FR', 'flatrack': 'FR', 'isotank': 'TANK', 'tank': 'TANK'}
_STOP = {'the', 'and', 'of', 'a', 'for', 'to', 'from', 'with', 'per', 'trip', 'rate', 'rm', 'myr', 'price', 'charge', 'charges', 'transport',
         'transportation', 'delivery', 'haulage', 'one', 'way', 'below', 'under', 'up', 'max', 'min', 'sdn', 'bhd'}


def _g(n):
    return ('%g' % n) if n is not None else ''


def lorry(text):
    """Any way a vehicle is written ('20T 40ft', '40 ft, below 22T', '50T mobile crane', '40HC container', '10-wheeler'
    …) → {'kind', 'feet', 'tonnes', 'container', 'wheels', 'axles', 'label', 'known', 'sized', 'words'}."""
    s = str(text or '')
    kind = next((k for k, rx, _ in _KINDS if rx.search(s)), '')
    container = ''
    c = _CONT.search(s)
    if c:
        container = c.group(1) + _CODES.get(re.sub(r'\s+', '', c.group(2).lower()), '')
        if not kind or kind in _ROAD or kind == 'reefer':
            kind = 'container'
    f = _FT.search(s)
    m = None if f else _MTR.search(s)
    t = _T.search(s)
    feet = float(f.group(1)) if f else (float(round(float(m.group(1)) * 3.2808)) if m else None)
    if feet is None and container:
        feet = float(container[:2])
    tonnes = float(t.group(1)) if t else None
    if tonnes is not None and not 0 < tonnes <= 1500:
        tonnes = None
    w = re.search(r'(\d{1,2})\s*-?\s*wheel(?:er|s)?\b', s, re.I)
    a = re.search(r'(\d)\s*-?\s*(?:axle|axles|line)\b', s, re.I)
    wheels = float(w.group(1)) if w else None
    axles = float(a.group(1)) if a else None
    if not kind and (tonnes is not None or feet is not None or wheels is not None):
        kind = 'lorry'
    parts = [(_g(tonnes) + 'T') if tonnes is not None else '',
             (container + ('ft' if len(container) == 2 else '') + ' container') if container else ((_g(feet) + 'ft') if feet is not None else ''),
             ('extendable trailer' if kind == 'trailer' and re.search(r'extendable', s, re.I) else KIND_LABEL[kind]) if kind and kind not in ('lorry', 'container') else '',
             ('%d-wheeler' % wheels) if wheels else '', ('%d-axle' % axles) if axles else '']
    known = (feet is not None or tonnes is not None or bool(container) or wheels is not None or (bool(kind) and kind != 'lorry')
             or (kind == 'lorry' and bool(re.search(r'\b(lorry|truck|tonner)\b', s, re.I))))
    words = [x for x in re.sub(r'[^a-z0-9 ]+', ' ', s.lower()).split() if len(x) > 1 and x not in _STOP and not re.fullmatch(r'\d+(t|ft|m)?', x)]
    label = ' '.join(x for x in parts if x) or (KIND_LABEL.get(kind, '') if known else _clean(s, 60))
    return {'kind': kind, 'feet': feet, 'tonnes': tonnes, 'container': container, 'wheels': wheels, 'axles': axles,
            'lowLoader': kind == 'lowloader', 'label': label, 'known': known, 'words': words,
            'sized': feet is not None or tonnes is not None or bool(container) or wheels is not None}


def _same_kind(a, b):
    if a == b:
        return 0
    if a == 'highfence':
        return None                # 1C59: a high fence lorry asked — an open lorry or a flatbed is not it
    if a in ('lorry', '') and b in ('curtain', 'boxvan'):
        return 5                   # 1C59: a plain lorry asked — a curtain sider or a box van carries it too
    if a in _ROAD and b in _ROAD:
        return (3 if b == 'primemover' else 0) if a in ('lorry', '') else 5
    if {a, b} == {'boxvan', 'van'}:
        return 5
    if {a, b} == {'container', 'primemover'}:
        return 10
    return None


def lorry_fits(want, offer):
    """(score 0–100, why): the same kind of vehicle, the same length, carries / lifts at least what was asked."""
    why = []
    if not want.get('known'):
        a, b = set(want.get('words') or []), set(offer.get('words') or [])
        sc = round(len(a & b) / len(a) * 70) if a else 0
        return (sc, 'matched by its words') if sc >= 40 else (0, '')
    k = _same_kind(want.get('kind') or '', offer.get('kind') or '')
    if k is None:
        return 0, 'a ' + KIND_LABEL.get(offer.get('kind') or '', 'different vehicle')
    score = 50 - k
    wf, wt, of, ot = want.get('feet'), want.get('tonnes'), offer.get('feet'), offer.get('tonnes')
    if wf is not None:
        if of is None:
            score -= 20
            why.append('length not printed')
        elif abs(of - wf) <= (1 if max(wf, of) >= 30 else 0.5):
            score += 30
        else:
            return 0, 'different length (%gft)' % of
    wc, oc = want.get('container') or '', offer.get('container') or ''
    if wc and oc and wc != oc:
        if wc[:2] != oc[:2]:
            return 0, 'a %sft container' % oc
        score -= 8 if len(wc) > 2 and len(oc) > 2 else 2
    if wt is not None:
        if ot is None:
            score -= 20
            why.append('tonnes not printed')
        elif ot + 0.01 < wt:
            return 0, 'carries less (%gT)' % ot
        else:
            score += 20 - min(15, (ot - wt) * (0.5 if wt >= 40 else 1.5))
            if ot > wt:
                why.append('bigger (%gT)' % ot)
    elif want.get('kind') and want.get('kind') == offer.get('kind') and not want.get('sized'):
        score += 30
    for dim in ('wheels', 'axles'):
        w, o = want.get(dim), offer.get(dim)
        if w is not None:
            if o is None:
                score -= 8
            elif o < w:
                return 0, '%d-%s' % (o, dim[:-1])
            elif o > w:
                score -= 5
    top = 50 + (30 if wf is not None else 0) + (20 if wt is not None else (30 if want.get('kind') and not want.get('sized') else 0))
    score = round(min(100, score / top * 100))
    return (0 if score < 40 else score), ', '.join(why)


def _trips(v):
    """1C52: how many times the same set of vehicles goes (the quotation quantity is trips × vehicles)."""
    try:
        n = int(float(v)) if v not in (None, '') else 1
    except (TypeError, ValueError, OverflowError):   # 1C92: also 'Infinity'
        raise ValueError('Number of trips must be a whole number')
    if not 1 <= n <= 999:
        raise ValueError('Number of trips must be between 1 and 999')
    return n


def _lorries(items):
    out = []
    for x in (items or [])[:MAX_LORRIES]:
        if not isinstance(x, dict):
            continue
        typ = _clean(x.get('type'), 80)
        if not typ:
            continue
        spec = lorry(typ)
        try:
            qty = int(float(x.get('qty') or 1))
        except (TypeError, ValueError, OverflowError):   # 1C92: 'Infinity' / a number too big is not a count of lorries
            qty = 1
        out.append({'type': spec['label'] if spec['known'] else typ, 'kind': spec['kind'], 'feet': spec['feet'], 'tonnes': spec['tonnes'],
                    'container': spec['container'], 'wheels': spec['wheels'], 'axles': spec['axles'], 'lowLoader': spec['lowLoader'],
                    'known': spec['known'], 'qty': max(1, min(qty, 99)), 'note': _clean(x.get('note'), 160)})
    if not out:
        raise ValueError('Add at least one vehicle, e.g. "20T 40ft", "40ft container" or "50T crane"')
    return out


# ── trips ────────────────────────────────────────────────────────────────────────────────────────────────────────
_READY = set()


def _conn():
    c = db.connect(DB, timeout=15)
    # 1C44: the tables are made once per server process (not two extra statements on every request)
    key = (str(DB), os.environ.get('BOILERMECH_DATABASE_URL', ''))
    if key not in _READY:
        c.execute(TRIPS)
        c.execute(REGISTRY)
        _READY.add(key)
    return c


def _geo(v, name):
    """1C38: the picked place of From / To (position from the place list or OpenStreetMap) — only while the text is
    still that place."""
    if not isinstance(v, dict):
        return None
    try:
        lat, lon = float(v.get('lat')), float(v.get('lon'))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or _clean(v.get('name'), 200) != name:
        return None
    return {'name': name, 'lat': round(lat, 5), 'lon': round(lon, 5), 'area': _clean(v.get('area'), 160), 'kind': _clean(v.get('kind'), 2)}


def _road(v):
    """1C38: road distance and driving time worked out by the system (never typed)."""
    if not isinstance(v, dict):
        return None
    out = {}
    for k in ('km', 'straightKm', 'carMin', 'lorryMin'):
        try:
            x = float(v.get(k))
            out[k] = round(x, 1) if 0 <= x < 60000 else None
        except (TypeError, ValueError):
            out[k] = None
    out.update({'estimated': bool(v.get('estimated')), 'noRoad': bool(v.get('noRoad')), 'source': _clean(v.get('source'), 200)})
    # 1C39: across the sea — road to the port, the sea leg, road from the port (no map lines kept)
    if v.get('mode') in ('road', 'road+sea', 'sea'):
        out['mode'] = v['mode']
    try:
        if 0 < int(v.get('engine') or 0) < 100:
            out['engine'] = int(v['engine'])
    except (TypeError, ValueError):
        pass
    for k in ('roadKm', 'seaKm', 'seaHours'):
        try:
            x = float(v.get(k))
            if 0 <= x < 60000:
                out[k] = round(x, 1)
        except (TypeError, ValueError):
            pass
    for k in ('portFrom', 'portTo'):
        if v.get(k):
            out[k] = _clean(v.get(k), 120)
    if isinstance(v.get('legs'), list):
        legs = []
        for l in v['legs'][:6]:
            if not isinstance(l, dict) or l.get('mode') not in ('road', 'sea'):
                continue
            leg = {'mode': l['mode'], 'from': _clean(l.get('from'), 120), 'to': _clean(l.get('to'), 120), 'estimated': bool(l.get('estimated'))}
            for k in ('km', 'lorryMin', 'carMin', 'hours'):
                try:
                    x = float(l.get(k))
                    if 0 <= x < 60000:
                        leg[k] = round(x, 1)
                except (TypeError, ValueError):
                    pass
            legs.append(leg)
        if legs:
            out['legs'] = legs
    return out if out['km'] is not None or out['noRoad'] else None


class Conflict(Exception):
    """1C93: someone else changed the trip while it was open — nothing is saved; the page keeps what was typed and
    asks: their version, or mine over it. `info` says which revision is stored now, by whom and when."""
    def __init__(self, message, info):
        super().__init__(message)
        self.info = info


# 1C93: what a person edits on the form — only a change of these makes a new revision (the road distance worked out by
# the system, a job linked, a review, a quotation deleted do not: a page open meanwhile is not told "someone else …")
CONTENT_KEYS = ('customer', 'origin', 'destination', 'project', 'validFrom', 'validUntil', 'date', 'lorries', 'trips', 'notes',
                'requestedBy', 'jobs', 'split', 'originGeo', 'destinationGeo')


def _content(t):
    out = {k: t.get(k) for k in CONTENT_KEYS}
    out['stops'] = [{'id': x.get('id'), 'name': x.get('name'), 'geo': x.get('geo')} for x in (t.get('stops') or []) if isinstance(x, dict)]
    return out


def _rev(v):
    """The revision a page read: none yet is 0; anything that is not a whole number never matches."""
    if v in (None, ''):
        return 0
    if isinstance(v, bool):
        return -1
    try:
        return int(v)
    except (TypeError, ValueError):
        return -1


def save(data, actor):
    if not isinstance(data, dict):
        raise ValueError('Invalid trip')
    customer = _clean(data.get('customer'), 160)
    origin = _clean(data.get('origin'), 200)
    dest = _clean(data.get('destination'), 200)
    if not customer or not origin or not dest:
        raise ValueError('Customer, From and To are required')
    fresh = '' if _clean(data.get('id'), 40) else once.new_id(data)
    trip_id = _clean(data.get('id'), 40) or fresh or str(uuid.uuid4())
    if not re.fullmatch(r'[0-9a-fA-F-]{36}', trip_id):
        raise ValueError('Invalid trip id')
    now = _now()
    who = audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # 1C92: one writer at a time — two new trips never get the same number
        row = c.execute('SELECT payload FROM bm_trip_requests WHERE id=?', (trip_id,)).fetchone()
        if not row and _clean(data.get('id'), 40):
            # 1C93: a trip opened on this page and deleted by someone else meanwhile — not made again under a new number
            raise KeyError('This trip was deleted by someone else while you had it open — save it as a new trip')
        old = json.loads(row[0]) if row else {}
        if row and fresh:   # 1D21: the same new form sent again (the answer of the first was lost): a change of the trip it made
            data = dict(data, rev=data.get('rev') or 1)
        number = old.get('tripNo')
        if not number:
            top = 0                                          # the highest number given so far (a deleted trip's number is not reused)
            for (p,) in c.execute('SELECT payload FROM bm_trip_requests').fetchall():
                m = re.fullmatch(r'T-(\d+)', str(json.loads(p).get('tripNo') or ''))
                top = max(top, int(m.group(1)) if m else 0)
            number = 'T-%04d' % (top + 1)
        trip = dict(old)
        trip.pop('routeId', None)   # 1C53: the 1C52 master route link is gone
        trip.update({'id': trip_id, 'tripNo': number, 'customer': customer, 'origin': origin, 'destination': dest,
                     'project': _clean(data.get('project'), 60), 'validUntil': _date(data.get('validUntil')),
                     'validFrom': _date(data.get('validFrom')),   # 1C69: validity is a range (from … to)
                     'date': _date(data.get('date')) or old.get('date') or job_numbers.my_day(now),
                     'lorries': _lorries(data.get('lorries')), 'trips': _trips(data.get('trips')), 'notes': _clean(data.get('notes'), 1000),
                     'requestedBy': _clean(data.get('requestedBy'), 80) or old.get('requestedBy') or who,
                     'updatedAt': now, 'updatedBy': who})
        if trip.get('validFrom') and trip.get('validUntil') and trip['validFrom'] > trip['validUntil']:
            raise ValueError('“Valid from” is after “valid until” — check the validity dates')
        # 1C64: drops on the way and several jobs on the lorry (see trip_jobs)
        import trip_jobs
        if 'stops' in data:
            trip['stops'] = trip_jobs.clean_stops(data.get('stops'))
        if 'jobs' in data or 'stops' in data:
            jobs = trip_jobs.clean_jobs(data.get('jobs') if 'jobs' in data else trip.get('jobs'), trip.get('stops') or [])
            trip['jobs'] = jobs if len(jobs) > 1 else []
        if 'split' in data:
            trip['split'] = trip_jobs.clean_split(data.get('split'))
        trip['projects'] = trip_jobs.projects(trip.get('jobs') or [], trip.get('project') or '')
        og, dg = _geo(data.get('originGeo'), origin), _geo(data.get('destinationGeo'), dest)
        rt = _road(data.get('route')) if og and dg else None
        trip.update({'originGeo': og, 'destinationGeo': dg, 'route': rt, 'distanceKm': rt.get('km') if rt else None})
        trip.setdefault('createdAt', now)
        trip.setdefault('createdBy', who)
        trip.setdefault('createdByUserId', (actor or {}).get('id'))
        trip.setdefault('status', 'New')
        if row:
            # 1C93: changed by someone else while this page had it open (another revision) — refused, unless what is sent
            # is exactly what is stored (the same person's save that went through but whose answer was lost)
            same = _content(old) == _content(trip)
            if 'rev' in data and not same and _rev(data.get('rev')) != _rev(old.get('rev')) and not once.mine(old, actor):
                raise Conflict('Someone else changed this trip while you had it open — nothing was saved; your changes are still on the page.',
                               {'rev': _rev(old.get('rev')), 'by': old.get('revBy') or old.get('updatedBy') or '', 'at': old.get('revAt') or old.get('updatedAt') or ''})
            if not same:
                trip.update({'rev': _rev(old.get('rev')) + 1, 'revAt': now, 'revBy': who})
        else:
            trip.update({'rev': 1, 'revAt': now, 'revBy': who})
        once.stamp(trip, actor)
        if row:
            c.execute('UPDATE bm_trip_requests SET payload=?,updated_at=? WHERE id=?', (json.dumps(trip, ensure_ascii=False), now, trip_id))
        else:
            c.execute('INSERT INTO bm_trip_requests(id,payload,created_at,updated_at) VALUES(?,?,?,?)',
                      (trip_id, json.dumps(trip, ensure_ascii=False), now, now))
        c.commit()
    return trip


def review(trip_id, note, actor):
    """1C52: anyone with the Review right marks a request as reviewed (nothing else changes)."""
    import record_review
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_trip_requests WHERE id=?', (trip_id,)).fetchone()
        if not row:
            raise KeyError('Request not found')
        trip = json.loads(row[0])
        try:
            entry = record_review.add(trip, actor, note, trip.get('status') or '')
        except record_review.AlreadyReviewed as exc:
            raise ValueError(str(exc))
        c.execute('UPDATE bm_trip_requests SET payload=?,updated_at=? WHERE id=?', (json.dumps(trip, ensure_ascii=False), entry['at'], trip_id))
        audit_actor.log_event(c, 'trip_request', trip_id, 'REVIEW', actor, detail={'tripNo': trip.get('tripNo'), 'role': entry['role']})
        c.commit()
    return trip


def link_quotation(trip_id, quotation_id, quotation_number, how, actor):
    now = _now()
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_trip_requests WHERE id=?', (trip_id,)).fetchone()
        if not row:
            raise KeyError('Trip not found')
        trip = json.loads(row[0])
        trip['quotationId'] = _clean(quotation_id, 40)
        import job_numbers
        trip['quotationNumber'] = _clean(job_numbers.stored(quotation_number) or quotation_number, 20)   # 1C75: kept as Q-<n>
        trip['status'] = 'Reused quotation' if how == 'reuse' else 'Quotation created'
        trip['updatedAt'] = now
        trip['updatedBy'] = audit_actor.actor_name(actor)
        c.execute('UPDATE bm_trip_requests SET payload=?,updated_at=? WHERE id=?', (json.dumps(trip, ensure_ascii=False), now, trip_id))
        c.commit()
    return trip


def chains(trips, quotes, templates, orders, deliveries, invoices=None):
    """1C65: where each request has got to — its quotation (status, chosen or lowest supplier and total), other
    quotations made for it (revisions), the work orders made from them and the deliveries on the road for it.
    quotes: quotation_board.list_docs(); templates: quotation_templates index (totals); orders: workorders.list_orders();
    deliveries: deliveries.list_deliveries(). Returns {tripId: chain}."""
    qby = {q.get('id'): q for q in quotes or []}
    info = {t.get('id'): t for t in templates or []}
    for_trip = {}
    for q in quotes or []:
        if q.get('tripId'):
            for_trip.setdefault(q['tripId'], []).append(q)
    def price(q):
        t = (info.get(q.get('id')) or {}).get('totals') or {}
        sups = [x for x in t.get('suppliers') or [] if isinstance(x, dict)]
        chosen = next((x for x in sups if q.get('selectedSupplierId') and x.get('id') == q.get('selectedSupplierId')), None)
        done = sorted([x for x in sups if x.get('complete') and (x.get('gross') or 0) > 0], key=lambda x: x.get('gross') or 0)
        return ({'name': chosen.get('name'), 'gross': chosen.get('gross')} if chosen else None,
                {'name': done[0].get('name'), 'gross': done[0].get('gross'), 'of': len(sups), 'complete': len(done)} if done else None)
    out = {}
    for t in trips or []:
        tid = t.get('id')
        mine = [q for q in for_trip.get(tid, [])]
        main = qby.get(t.get('quotationId')) if t.get('quotationId') else None
        if main and main not in mine:
            mine.insert(0, main)
        if not main and mine:
            main = mine[0]
        qids = {q.get('id') for q in mine}
        wos = [o for o in orders or [] if ((o.get('source') or {}).get('id') in qids) and o.get('status') != 'Cancelled']
        wonos = {o.get('woNo') for o in wos if o.get('woNo')}
        dls = [d for d in deliveries or [] if d.get('status') != 'Cancelled' and (d.get('tripId') == tid or (d.get('woNo') and d.get('woNo') in wonos))]
        chosen, low = price(main) if main else (None, None)
        st = (main or {}).get('status') or ''
        # 1C66: the supplier's invoice checked in AI Verification against these quotations (invoices=None: not allowed to see them)
        invs = [r for r in invoices or [] if r.get('quoteId') in qids]
        if invs and all(r.get('workflowStage') == 'COO_APPROVED' for r in invs):
            stage = 'Invoice checked'
        elif any(d.get('status') in ('Delivered', 'Closed') for d in dls):
            stage = 'Delivered'
        elif dls:
            stage = 'On the road'
        elif wos:
            stage = 'Work order'
        elif st == 'Finalized':
            stage = 'Approved'
        elif main:
            stage = 'Quotation'
        else:
            stage = 'Requested'
        out[tid] = {
            'stage': stage,
            'quotation': {'id': main.get('id'), 'number': main.get('quotationNumber') or '', 'status': st, 'chosen': chosen, 'lowest': low,
                          'reviewed': bool(main.get('reviews') or main.get('cooReviewed'))} if main else None,
            'missing': bool(t.get('quotationId') and t.get('quotationId') not in qby),
            'revisions': [{'id': q.get('id'), 'number': q.get('quotationNumber') or '', 'status': q.get('status') or ''} for q in mine if q is not main][:6],
            'workOrders': [{'id': o.get('id'), 'woNo': o.get('woNo') or '', 'status': o.get('status') or '', 'signed': bool(o.get('signed')),
                            'supplier': o.get('supplier') or '', 'total': o.get('total')} for o in wos][:6],
            'deliveries': [{'id': d.get('id'), 'no': d.get('no') or '', 'status': d.get('status') or '', 'date': d.get('date') or '',
                            'woNo': d.get('woNo') or '', 'pod': bool(d.get('pod'))} for d in dls][:8],
            'invoices': None if invoices is None else [{'id': r.get('id'), 'invoiceRef': r.get('invoiceRef') or '', 'stage': r.get('workflowStage') or '',
                                                        'supplier': r.get('supplier') or '', 'quoteId': r.get('quoteId') or ''} for r in invs][:6],
            'checkable': None if invoices is None or not main or st != 'Finalized' or not main.get('selectedSupplierId') else
                         {'quoteId': main.get('id'), 'supplierId': main.get('selectedSupplierId')},
        }
    return out


def quotation_deleted(quotation_id, quotation_number, actor, others=()):
    """1C65: a quotation was deleted — the request it was made for no longer points to it. When another quotation was
    made for the same request (a duplicate / revision: others = [(id, number)] newest first) the request points to that
    one; otherwise it is open again and says which quotation was deleted."""
    quotation_id = _clean(quotation_id, 40)
    if not quotation_id:
        return []
    now = _now()
    changed = []
    with _conn() as c:
        rows = c.execute('SELECT id,payload FROM bm_trip_requests WHERE payload LIKE ?', ('%' + quotation_id + '%',)).fetchall()
        for tid, payload in rows:
            trip = json.loads(payload)
            if trip.get('quotationId') != quotation_id:
                continue
            nxt = next(((i, n) for i, n in others if i and i != quotation_id), None)
            log = trip.get('quotationLog') if isinstance(trip.get('quotationLog'), list) else []
            log.append({'at': now, 'by': audit_actor.actor_name(actor), 'what': 'deleted', 'quotationNumber': _clean(quotation_number, 20)})
            trip['quotationLog'] = log[-20:]
            if nxt:
                trip['quotationId'], trip['quotationNumber'] = _clean(nxt[0], 40), _clean(nxt[1], 20)
                trip['status'] = 'Quotation created'
            else:
                trip.pop('quotationId', None)
                trip.pop('quotationNumber', None)
                trip['status'] = 'Open'
            trip['updatedAt'] = now
            trip['updatedBy'] = audit_actor.actor_name(actor)
            c.execute('UPDATE bm_trip_requests SET payload=?,updated_at=? WHERE id=?', (json.dumps(trip, ensure_ascii=False), now, tid))
            changed.append(trip)
        c.commit()
    return changed


# 1C44: the trips are read through a compressed snapshot (snapshots.py) whose fingerprint is worked out inside
# PostgreSQL — opening Requests, or the "similar trips" check while a trip is typed, no longer downloads every trip
# from Supabase each time; only after a trip changed
TRIPS_VERSION_SQL = "SELECT md5(coalesce(string_agg(id || '@' || md5(payload), ',' ORDER BY id), '')) FROM bm_trip_requests"


def _all_trips(c):
    return [json.loads(r[0]) for r in c.execute('SELECT payload FROM bm_trip_requests ORDER BY updated_at DESC').fetchall()]


def list_trips(limit=300):
    import snapshots
    try:
        with _conn() as c:
            rows = snapshots.cached(c, 'trip_requests_1c44', TRIPS_VERSION_SQL, (), _all_trips)
    except Exception:  # noqa: BLE001 — the plain read, as before
        with _conn() as c:
            rows = _all_trips(c)
    return [dict(t) for t in rows[:max(0, int(limit))]]


def delete(trip_id, actor):
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_trip_requests WHERE id=?', (trip_id,)).fetchone()
        if not row:
            raise KeyError('Trip not found')
        trip = json.loads(row[0])
        # 1C37: the person who made it, a manager or an administrator deletes a trip; its quotation stays as it is
        role = (actor or {}).get('role')
        mine = trip.get('createdByUserId') == (actor or {}).get('id') or not trip.get('createdByUserId')
        if not mine and role not in ('manager', 'admin', 'coo'):
            raise PermissionError('Only the person who requested this trip, a manager or an administrator can delete it')
        c.execute('DELETE FROM bm_trip_requests WHERE id=?', (trip_id,))
        c.commit()
    return {'ok': True}


# ── similar earlier trips and quotations ─────────────────────────────────────────────────────────────────────────
def _words(s):
    return {w for w in re.findall(r'[a-z0-9]+', str(s or '').lower()) if w not in ('sdn', 'bhd', 'the', 'and', 'of', 'm', 'plt', 'enterprise', 'co')}


def _same_place(a, b):
    import cost_history
    if not str(a or '').strip() or not str(b or '').strip():
        return 0.0
    return cost_history.place_score(str(a), str(b))


def _name_score(a, b):
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / max(1, min(len(wa), len(wb)))


def _lorry_overlap(want, have):
    """Share of the requested lorries that the other trip / quotation also had (same feet, enough tonnes)."""
    if not want:
        return 0.0
    hit = 0
    for w in want:
        w = lorry(w.get('type'))
        for h in have:
            if lorry_fits(w, lorry(h.get('type')))[0] >= 70:
                hit += 1
                break
    return hit / len(want)


def _route(o1, d1, o2, d2):
    """How well two routes agree, in either direction (Subang → Pasir Gudang = Pasir Gudang → Subang)."""
    same = min(_same_place(o1, o2), _same_place(d1, d2))
    back = min(_same_place(o1, d2), _same_place(d1, o2))
    return max(same, back)


def similar(data):
    """Earlier trips and quotations with the same customer / route / lorries (best first)."""
    want = _lorries(data.get('lorries')) if data.get('lorries') else []
    customer, origin, dest = data.get('customer'), data.get('origin'), data.get('destination')
    own = _clean(data.get('id'), 40)
    found = []
    for t in list_trips(500):
        if t.get('id') == own:
            continue
        route = _route(origin, dest, t.get('origin'), t.get('destination'))
        cust = _name_score(customer, t.get('customer'))
        lor = _lorry_overlap(want, t.get('lorries') or [])
        if route < 0.75 and cust < 0.8:
            continue
        score = route * 50 + cust * 25 + lor * 25
        found.append({'kind': 'trip', 'id': t['id'], 'number': t.get('tripNo'), 'customer': t.get('customer'),
                      'origin': t.get('origin'), 'destination': t.get('destination'), 'validUntil': t.get('validUntil'),
                      'lorries': [l['type'] + (' × %d' % l['qty'] if l.get('qty', 1) > 1 else '') for l in t.get('lorries') or []],
                      'quotationId': t.get('quotationId') or '', 'quotationNumber': t.get('quotationNumber') or '',
                      'date': t.get('date'), 'score': round(score), 'sameRoute': route >= 0.75, 'sameLorries': bool(want) and lor >= 0.99})
    import quotation_board
    linked = {f['quotationId'] for f in found if f.get('quotationId')}
    for q in quotation_board.list_docs():
        if q['id'] in linked:
            continue                                         # already shown with its trip
        if q.get('origin'):
            route = _route(origin, dest, q.get('origin'), q.get('destination'))
        else:
            route = max(_same_place(dest, q.get('destination')), _same_place(origin, q.get('destination'))) * 0.9
        cust = _name_score(customer, q.get('customer'))
        if route < 0.75 and cust < 0.8:
            continue
        found.append({'kind': 'quotation', 'id': q['id'], 'number': q.get('quotationNumber'), 'customer': q.get('customer'),
                      'origin': q.get('origin') or '', 'destination': q.get('destination'), 'project': q.get('project'),
                      'status': q.get('status'), 'date': job_numbers.my_day(q.get('updatedAt')), 'score': round(route * 60 + cust * 40),
                      'sameRoute': route >= 0.75, 'cooReviewed': q.get('cooReviewed')})
    found.sort(key=lambda x: str(x.get('date') or ''), reverse=True)      # newest first …
    found.sort(key=lambda x: -x['score'])                                   # … within the same score
    return {'matches': found[:12], 'lorries': want}


# ── price history per supplier for the route and the lorries ─────────────────────────────────────────────────────
def history(entries, origin, dest, lorry_text, band=0, exclude_ref='', any_route=False):
    """Price history of one route (either direction) and one vehicle type, per supplier, oldest first.
    Same type = the same kind of vehicle, the same length and the same tonnes. band > 0 also takes the same kind and
    length with up to `band` tonnes more (each point keeps its own type)."""
    import cost_history
    want = lorry(lorry_text)
    try:
        band = max(0.0, min(float(band or 0), 20.0))
    except (TypeError, ValueError):
        band = 0.0
    kind = want['kind']
    fees = ['Crane hire'] if kind == 'crane' else ['Forklift hire'] if kind == 'forklift' else ['Crane hire', 'Transport'] if kind == 'hiab' else ['Transport']
    seen, rows = set(), []
    for fee in fees:
        # 1C67: "Any route" — the same vehicle type on every route (each point keeps its own route)
        res = cost_history.search(entries, fee=fee, origin='' if any_route else origin, destination='' if any_route else dest,
                                  locks=() if any_route else ('route',), reverse=True, limit=5000)
        if res.get('error'):
            return {'error': res['error'], 'suppliers': []}
        for r in res.get('results') or []:
            k = (r.get('source'), r.get('ref'), r.get('date'), r.get('supplier'), r.get('unitRate'), r.get('fee'))
            if k not in seen:
                seen.add(k)
                rows.append(r)
    by, names = {}, {}
    for r in rows:
        if r.get('unitRate') is None or r['unitRate'] <= 0:
            continue
        if exclude_ref and r.get('source') == 'quotation' and (str(r.get('ref') or '') == exclude_ref or job_numbers.same(r.get('ref'), exclude_ref)):
            continue                                         # the quotation being compared is not its own history
        have = lorry('%s %s' % (r.get('fee') or '', str(r.get('equipment') or '').replace('·', ' ')))
        crane_rec = have['kind'] in ('crane', 'forklift')
        if crane_rec != (kind in ('crane', 'forklift')) and kind != 'hiab':
            continue
        if want['known']:
            if not have['known'] or _same_kind(kind, have['kind']) is None:
                continue
            if want['feet'] is not None and (have['feet'] is None or abs(have['feet'] - want['feet']) > 1):
                continue
            if want['container'] and have['container'] and want['container'][:2] != have['container'][:2]:
                continue
            if want['tonnes'] is not None:
                if have['tonnes'] is None or not want['tonnes'] <= have['tonnes'] <= want['tonnes'] + band:
                    continue
            elif want['sized'] is False and have['kind'] != kind:
                continue
            if want['wheels'] is not None and have['wheels'] is not None and have['wheels'] != want['wheels']:
                continue
            same = ((want['tonnes'] is None or have['tonnes'] == want['tonnes']) and (want['kind'] == have['kind'] or (want['kind'] in _ROAD and have['kind'] in _ROAD))
                    and (not want['container'] or not have['container'] or want['container'] == have['container'] or len(want['container']) == 2))
        else:
            if lorry_fits(want, have)[0] < 40:
                continue
            same = True
        if not band and not same:
            continue
        name = _clean(r.get('supplier'), 80) or 'Supplier not recorded'
        key = cost_history._supplier_text(name)
        key = cost_history._SUPPLIER_CODES.get(key, key) or name          # "ABC Haulage" = "ABC HAULAGE SDN BHD"
        names.setdefault(key, []).append(name)
        by.setdefault(key, []).append({'date': r.get('date') or '', 'rate': r['unitRate'], 'uom': (r.get('uom') or '').upper(),
                                       'basis': r.get('basis') or '', 'source': r.get('source') or '', 'ref': r.get('ref') or '',
                                       'project': r.get('project') or '', 'equipment': have['label'] if have['known'] else (r.get('equipment') or ''),
                                       'sameType': same, 'fee': _clean(r.get('fee'), 120),
                                       'route': '%s → %s' % (r.get('origin') or '', r.get('dest') or ''),
                                       # 1C71: the Analysis card — where it came from, and as it was billed
                                       'id': r.get('id') or '', 'qty': r.get('qty'), 'net': r.get('net'), 'label': r.get('label') or ''})
    suppliers = []
    for key, pts in by.items():
        name = max(set(names[key]), key=lambda n: (names[key].count(n), len(n)))
        pts.sort(key=lambda p: (p['date'] or '9999', p['rate']))
        rates = sorted(p['rate'] for p in pts)
        mid = len(rates) // 2
        median = rates[mid] if len(rates) % 2 else round((rates[mid - 1] + rates[mid]) / 2, 2)
        dated = [p for p in pts if p['date']]
        suppliers.append({'supplier': name, 'points': pts, 'n': len(pts), 'latest': (dated or pts)[-1], 'min': rates[0], 'max': rates[-1],
                          'median': median, 'actual': sum(1 for p in pts if p['basis'] == 'ACTUAL'),
                          'quoted': sum(1 for p in pts if p['basis'] == 'QUOTED')})
    suppliers.sort(key=lambda x: (-x['n'], x['supplier'].lower()))
    return {'lorry': want['label'], 'band': band, 'origin': origin, 'destination': dest, 'suppliers': suppliers,
            'count': sum(x['n'] for x in suppliers),
            'anyRoute': bool(any_route),
            'note': ('Any route, the same vehicle type — each point shows its route; a longer route costs more. ' if any_route else
                     'Same route (either direction) and the same vehicle type only. ') + 'Invoiced = ACTUAL, quoted = supplier quotation.'}


# ── supplier quotations already used ─────────────────────────────────────────────────────────────────────────────
def _norm(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())


def quote_ref(text):
    """The supplier's own quotation number printed on it ('Ref No : AB26-Q001', 'Quotation : QX26-01')."""
    t = str(text or '')
    for pat in (r'(?:ref(?:erence)?\s*no|quot(?:ation|e)\s*(?:no|number|ref)|our\s*ref|q(?:uote|tn)\s*#)\s*\.?\s*[:#.]?\s*([A-Z0-9][A-Z0-9/\-().]{3,30})',
                r'\bquotation\s*[:#]\s*([A-Z0-9][A-Z0-9/\-().]{3,30})'):
        m = re.search(pat, t, re.I)
        if m:
            ref = m.group(1).strip(' .()')
            if re.search(r'\d', ref) and not re.fullmatch(r'\d{1,2}[./-]\d{1,2}[./-]\d{2,4}', ref):
                return ref
    return ''


def strong_ref(ref):
    """A quotation number distinctive enough to stand for one document (letters and digits, 6+ characters)."""
    n = _norm(ref)
    return n if len(n) >= 6 and re.search(r'[A-Z]', n) and re.search(r'\d', n) else ''


def registry_keys(sha='', supplier='', ref=''):
    keys = []
    if sha and re.fullmatch(r'[0-9a-f]{64}', str(sha)):
        keys.append(('sha:' + sha, 'same file'))
    if strong_ref(ref):
        keys.append(('ref:' + strong_ref(ref), 'same quotation number'))
    return keys


def quote_refs_of(quotation_id):
    """1C75: the suppliers' own quotation numbers used in a job — [{supplier, quoteRef}] (for the work order's
    "Your reference")."""
    if not quotation_id:
        return []
    try:
        with _conn() as c:
            rows = c.execute("SELECT supplier,quote_ref FROM bm_supplier_quote_registry WHERE quotation_id=? AND quote_ref IS NOT NULL AND quote_ref<>''",
                             (str(quotation_id),)).fetchall()
    except Exception:
        return []
    seen, out = set(), []
    for sup, ref in rows:
        k = (_norm(sup), str(ref).strip().upper())
        if k not in seen:
            seen.add(k)
            out.append({'supplier': sup or '', 'quoteRef': str(ref).strip()})
    return out


def check_used(sha='', supplier='', ref='', quotation_id=''):
    """Where this supplier quotation was used before (not counting the quotation being edited)."""
    keys = registry_keys(sha, supplier, ref)
    if not keys:
        return []
    out = []
    import quotation_board
    with _conn() as c:
        for key, kind in keys:
            row = c.execute('SELECT quotation_id,supplier,quote_ref,trip_id,used_by,used_at FROM bm_supplier_quote_registry WHERE key=?', (key,)).fetchone()
            if not row or (quotation_id and row[0] == quotation_id):
                continue
            try:
                q = quotation_board.get_doc(row[0]) if row[0] else None
            except Exception:
                q = None
            if row[0] and q is None:
                continue                                   # that quotation was deleted: the supplier quote is free again
            out.append({'match': kind, 'quotationId': row[0], 'quotationNumber': (q or {}).get('quotationNumber') or '',
                        'project': ((q or {}).get('meta') or {}).get('project') or '', 'supplier': row[1], 'quoteRef': row[2],
                        'tripId': row[3], 'usedBy': row[4], 'usedAt': row[5]})
    return out


def register(sha, supplier, ref, quotation_id, trip_id, actor):
    used = check_used(sha, supplier, ref, quotation_id)
    if used:
        u = used[0]
        raise PermissionError('This supplier quotation%s was already used in %s%s on %s — it cannot be used again.' % (
            (' (' + u['quoteRef'] + ')') if u.get('quoteRef') else '', job_numbers.display(u.get('quotationNumber')) or 'another job',
            (' · ' + u['project']) if u.get('project') else '', job_numbers.day_text(u.get('usedAt'))))
    now = _now()
    who = audit_actor.actor_name(actor)
    with _conn() as c:
        for key, kind in registry_keys(sha, supplier, ref):
            c.execute('INSERT INTO bm_supplier_quote_registry(key,kind,quotation_id,supplier,quote_ref,trip_id,used_by,used_at) '
                      'VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET quotation_id=excluded.quotation_id, supplier=excluded.supplier, '
                      'quote_ref=excluded.quote_ref, trip_id=excluded.trip_id, used_by=excluded.used_by, used_at=excluded.used_at',
                      (key, kind, _clean(quotation_id, 40), _clean(supplier, 120), _clean(ref, 40), _clean(trip_id, 40), who, now))
        c.commit()
    return {'ok': True}


def document_text(extracted):
    """All printed text of an extracted supplier document (PDF / Excel pages, e-mail body and attachments)."""
    out = [str(extracted.get('body') or '')]

    def add(pages):
        for p in pages or []:
            for ln in p.get('lines') or []:
                out.append(' '.join(str(c.get('t') or '') for c in ln.get('cells') or []))
    add(extracted.get('pages'))
    for src in extracted.get('sources') or []:
        add(src.get('pages'))
    return '\n'.join(x for x in out if x)


def file_sha(blob):
    return hashlib.sha256(blob or b'').hexdigest()


# ── 1C37: the same supplier quotation already put into another quotation, found by its content ──────────────────
def _fee_words(s):
    return {w for w in re.findall(r'[a-z]{3,}|\d+(?:ft|t|gp|hc)?', str(s or '').lower())
            if w not in ('the', 'and', 'for', 'per', 'with', 'charges', 'charge', 'fee', 'fees', 'rate', 'trip', 'from')}


def _norm_fee(s):
    s = str(s or '').lower()
    s = re.sub(r"(\d+)\s*(?:'|’|ft|feet|foot)\s*(gp|hc|hq|dc|ot|fr|rf)?", lambda m: m.group(1) + (m.group(2) or 'ft'), s)
    return re.sub(r'(\d+(?:\.\d)?)\s*(?:t|ton|tons|tonne|tonnes|mt)\b', r'\1t', s)


def _same_fee(a, b):
    """The same charge written two ways: the same vehicle ("Crane hire — 50T crane" = "50 Ton mobile crane"), the
    same fee family and words ("Ocean Freight 20'GP" = "O/F 20GP"), or enough shared words."""
    va, vb = lorry(a), lorry(b)
    if va['known'] and vb['known'] and va['sized'] and vb['sized']:
        # a quotation row carries the vehicle that was asked for ("20T 40ft"), the supplier's line the one offered
        # ("40 ft, below 22T"): the same kind and length, a few tonnes apart, is the same line
        if _same_kind(va['kind'], vb['kind']) is None:
            return False
        if va['feet'] is not None and vb['feet'] is not None and abs(va['feet'] - vb['feet']) > 1:
            return False
        if va['container'] and vb['container'] and va['container'][:2] != vb['container'][:2]:
            return False
        if va['tonnes'] is not None and vb['tonnes'] is not None and abs(va['tonnes'] - vb['tonnes']) > max(5, 0.25 * max(va['tonnes'], vb['tonnes'])):
            return False
        return (va['feet'] is not None and vb['feet'] is not None) or (va['tonnes'] is not None and vb['tonnes'] is not None) or bool(va['container'] and vb['container'])
    try:
        import cost_history
        if cost_history.fee_similarity(str(a), str(b)) >= 0.8:
            ea, eb = cost_history.equipment_set(a), cost_history.equipment_set(b)
            if not ea or not eb or ea == eb:
                return True
    except Exception:
        pass
    wa, wb = _fee_words(_norm_fee(a)), _fee_words(_norm_fee(b))
    if not wa or not wb:
        return False
    return len(wa & wb) / min(len(wa), len(wb)) >= 0.5


def check_content(supplier, lines, quotation_id=''):
    """A supplier quotation read again (another file, a photo, the same PDF before the register existed) is found by
    its own content: the same supplier and the same fee lines at the same rates in another quotation.
    lines: [{description, rate}]. Returns {'block': [...], 'warn': [...]} — block = it is that quotation,
    warn = very similar (the user decides)."""
    import invoice_verification as iv
    import cost_history
    priced = []
    for x in (lines if isinstance(lines, list) else [])[:200]:
        if not isinstance(x, dict):
            continue
        try:
            rate = float(str((x or {}).get('rate')).replace(',', ''))
        except (TypeError, ValueError):
            continue
        if rate > 0 and str((x or {}).get('description') or '').strip():
            priced.append((str(x['description'])[:200], round(rate, 2)))
    if not priced:
        return {'block': [], 'warn': []}
    block, warn = [], []
    for doc in iv.quotation_index():
        if quotation_id and doc.get('id') == quotation_id:
            continue
        for sup in doc.get('suppliers') or []:
            rows = [r for r in sup.get('rows') or [] if r.get('rate') is not None]
            if not rows:
                continue
            used, hit = set(), 0
            for desc, rate in priced:
                for i, r in enumerate(rows):
                    if i not in used and abs(float(r['rate']) - rate) <= 0.005 and _same_fee(desc, r.get('description')):
                        used.add(i)
                        hit += 1
                        break
            if not hit:
                continue
            # the OCR name matcher is loose ("… Sdn Bhd" alone scores high), so the same supplier = the same words
            na, nb = iv.normalized(supplier), iv.normalized(sup.get('name'))
            name_ok = bool(na) and bool(nb) and (na == nb or na in iv.SUPPLIER_LEGAL_ALIASES.get(nb, set())
                                                 or nb in iv.SUPPLIER_LEGAL_ALIASES.get(na, set()) or _name_score(supplier, sup['name']) >= 0.6)
            share = hit / len(priced)                 # how much of the quotation being read is in that column
            cover = hit / len(rows)                   # how much of that column comes from it (a trip uses only some lines)
            item = {'quotationId': doc.get('id'), 'quotationNumber': doc.get('quotationNumber') or '', 'project': doc.get('project') or '',
                    'supplier': sup.get('name') or '', 'matched': hit, 'lines': len(priced), 'columnRows': len(rows), 'sameSupplier': name_ok,
                    'match': '%d fee line%s at the same rates' % (hit, '' if hit == 1 else 's')}
            # the same document: the same supplier with (nearly) all its lines, or with everything that column holds;
            # a long quotation (6+ lines) found almost whole is the same document whatever the supplier is called
            if (name_ok and hit >= 2 and (share >= 0.8 or cover >= 0.9)) or (hit >= 6 and share >= 0.9):
                block.append(item)
            elif (name_ok and (share >= 0.5 or cover >= 0.99)) or (hit >= 4 and share >= 0.7):
                warn.append(item)
    order = lambda x: (-x['matched'], x['quotationNumber'])
    return {'block': sorted(block, key=order)[:3], 'warn': sorted(warn, key=order)[:3]}


# ── 1C37: price history of any fee line (THC, ocean freight, customs …), per supplier ───────────────────────────────
def fee_history(entries, fee, origin='', dest='', equipment='', uom='', exclude_ref='', any_route=False):
    """Each supplier's earlier price of this fee: the same fee, the same route (either direction, when both ends are
    known), the same equipment (20GP / 40HC / 20T …) and the same billing unit when those are given."""
    import cost_history
    fee = _clean(fee, 200)
    if not fee:
        raise ValueError('Choose a fee line')
    locks = ['equipment', 'uom']
    if str(origin).strip() and str(dest).strip() and not any_route:   # 1C67: "Any route" leaves the route open
        locks.append('route')
    res = cost_history.search(entries, fee=fee, origin=origin if 'route' in locks else '', destination=dest if 'route' in locks else '',
                              equipment=equipment, uom=uom, locks=tuple(locks), reverse=True, limit=2000, fee_mode='similar')
    if res.get('error'):
        return {'error': res['error'], 'suppliers': []}
    by, names = {}, {}
    for r in res.get('results') or []:
        if r.get('unitRate') is None or r['unitRate'] <= 0:
            continue
        if exclude_ref and r.get('source') == 'quotation' and (str(r.get('ref') or '') == exclude_ref or job_numbers.same(r.get('ref'), exclude_ref)):
            continue
        name = _clean(r.get('supplier'), 80) or 'Supplier not recorded'
        key = cost_history._supplier_text(name)
        key = cost_history._SUPPLIER_CODES.get(key, key) or name
        names.setdefault(key, []).append(name)
        by.setdefault(key, []).append({'date': r.get('date') or '', 'rate': r['unitRate'], 'uom': (r.get('uom') or '').upper(),
                                       'basis': r.get('basis') or '', 'source': r.get('source') or '', 'ref': r.get('ref') or '',
                                       'project': r.get('project') or '', 'equipment': r.get('equipment') or '', 'sameType': True,
                                       'fee': _clean(r.get('fee'), 120), 'route': '%s → %s' % (r.get('origin') or '', r.get('dest') or ''),
                                       'id': r.get('id') or '', 'qty': r.get('qty'), 'net': r.get('net'), 'label': r.get('label') or ''})   # 1C71
    suppliers = []
    for key, pts in by.items():
        name = max(set(names[key]), key=lambda n: (names[key].count(n), len(n)))
        pts.sort(key=lambda p: (p['date'] or '9999', p['rate']))
        rates = sorted(p['rate'] for p in pts)
        mid = len(rates) // 2
        median = rates[mid] if len(rates) % 2 else round((rates[mid - 1] + rates[mid]) / 2, 2)
        dated = [p for p in pts if p['date']]
        suppliers.append({'supplier': name, 'points': pts, 'n': len(pts), 'latest': (dated or pts)[-1], 'min': rates[0], 'max': rates[-1],
                          'median': median, 'actual': sum(1 for p in pts if p['basis'] == 'ACTUAL'),
                          'quoted': sum(1 for p in pts if p['basis'] == 'QUOTED')})
    suppliers.sort(key=lambda x: (-x['n'], x['supplier'].lower()))
    eq = cost_history.equipment_label(cost_history.equipment_set(equipment)) if equipment else ''
    return {'lorry': fee + (' · ' + eq if eq else '') + (' · per ' + uom.upper() if uom else ''), 'origin': origin if 'route' in locks else 'any place',
            'destination': dest if 'route' in locks else 'any place', 'suppliers': suppliers, 'count': sum(x['n'] for x in suppliers),
            'anyRoute': 'route' not in locks,
            'note': ('Same fee, same route (either direction)' if 'route' in locks else 'Same fee, any route — each point shows its route' if any_route else 'Same fee (any route — fill in Origin and Destination to narrow it)')
                    + (', same equipment' if eq else '') + (', same unit' if uom else '') + '. Invoiced = ACTUAL, quoted = supplier quotation.'}
