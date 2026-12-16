"""1C52 · Quote records — a supplier's rates for one From → To route, kept to build comparisons.

The user writes the supplier name, the From and To (picked from the place suggestions, as in a request — 1C53: there is
no master list of routes any more) and scans the supplier's quotation; the rates read from it (one line per vehicle:
"20T 40ft", "40HC container", "50T crane" …, rate and unit)
are checked and saved as a quote record. A request for that route then compares every supplier that has a valid
quote record for it — trips × vehicles × rate — and the quotation is made from that comparison.

A record stays usable until its validity date; it can be withdrawn (kept, no longer offered) and reviewed by anyone
with the Review right. Nothing of the supplier's file is changed; its fingerprint (sha) is kept to show where it came
from.
"""
import datetime
import json
import math
import re
import uuid

import audit_actor
import db_backend as db
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TABLE = '''CREATE TABLE IF NOT EXISTS bm_quote_records (id TEXT PRIMARY KEY, payload TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL)'''
MAX_LINES = 40
_READY = set()


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date().isoformat()


def _clean(v, n=200):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:n]


def _key(v):
    return re.sub(r'[^A-Z0-9]', '', str(v or '').upper())


def _date(v):
    v = _clean(v, 10)
    if v and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', v):
        raise ValueError('Dates must be YYYY-MM-DD')
    return v


def _geo(v, name=''):
    """A place picked from the suggestions: {lat, lon, name, area, kind} — anything else is dropped."""
    if not isinstance(v, dict):
        return None
    try:
        lat, lon = float(v.get('lat')), float(v.get('lon'))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return {'lat': round(lat, 6), 'lon': round(lon, 6), 'name': _clean(v.get('name') or name, 200),
            **{k: _clean(v.get(k), 120) for k in ('area', 'kind') if _clean(v.get(k), 120)}}


def _km(a, b):
    r = math.radians
    h = math.sin(r(b['lat'] - a['lat']) / 2) ** 2 + math.cos(r(a['lat'])) * math.cos(r(b['lat'])) * math.sin(r(b['lon'] - a['lon']) / 2) ** 2
    return 12742 * math.asin(min(1.0, math.sqrt(h)))


NEAR_KM = 3.0   # two map points this close are the same pick-up / drop-off place


def same_place(text_a, geo_a, text_b, geo_b):
    """The same place: the same name (any capitals, spaces or punctuation) or, when both were picked from the
    suggestions, map points within NEAR_KM (e.g. "Boilermech, Subang" and "Boilermech Sdn Bhd, Subang")."""
    if _key(text_a) and _key(text_a) == _key(text_b):
        return True
    a, b = _geo(geo_a), _geo(geo_b)
    return bool(a and b and _km(a, b) <= NEAR_KM)


def _conn():
    c = db.connect(DB, timeout=20)
    if str(DB) not in _READY:
        c.execute(TABLE)
        c.commit()
        _READY.add(str(DB))
    return c


def _lines(items):
    out = []
    for x in (items or [])[:MAX_LINES]:
        if not isinstance(x, dict):
            continue
        typ = _clean(x.get('type'), 120)
        try:
            rate = round(float(str(x.get('rate')).replace(',', '')), 2)
        except (TypeError, ValueError):
            rate = None
        if not typ and rate is None:
            continue
        if not typ:
            raise ValueError('Every rate needs its vehicle or service, e.g. "20T 40ft"')
        if rate is None or not 0 < rate < 10_000_000:
            raise ValueError(f'The rate of "{typ}" must be a positive amount')
        out.append({'type': typ, 'rate': rate, 'uom': _clean(x.get('uom'), 20).upper() or 'TRIP', 'note': _clean(x.get('note'), 200)})
    if not out:
        raise ValueError('Add at least one rate — the vehicle (e.g. 20T 40ft) and its price')
    return out


def _all(c):
    out = []
    for i, p, created, updated in c.execute('SELECT id,payload,created_at,updated_at FROM bm_quote_records').fetchall():
        x = json.loads(p)
        x.update({'id': i, 'updatedAt': updated})
        x.setdefault('createdAt', created)
        out.append(x)
    return out


def state(x, today=None):
    """'Withdrawn', 'Expired' (validity date passed) or 'Valid'."""
    if x.get('withdrawn'):
        return 'Withdrawn'
    if x.get('validUntil') and x['validUntil'] < (today or _today()):
        return 'Expired'
    return 'Valid'


def _view(x):
    import record_review
    return {**x, 'state': state(x), 'reviews': record_review.summary(x)}


def listing():
    with _conn() as c:
        rows = _all(c)
    return sorted((_view(x) for x in rows), key=lambda x: (x['state'] != 'Valid', str(x.get('createdAt') or '')), reverse=False)


def get(rec_id):
    with _conn() as c:
        row = c.execute('SELECT id,payload,created_at,updated_at FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
    if not row:
        return None
    x = json.loads(row[1])
    x.update({'id': row[0], 'updatedAt': row[3]})
    return _view(x)


def for_route(origin='', dest='', origin_geo=None, dest_geo=None):
    """The valid quote records for a route (the same From and the same To — by name, or by map point when both were
    picked from the suggestions), the newest per supplier."""
    if not (_key(origin) or _geo(origin_geo)) or not (_key(dest) or _geo(dest_geo)):
        return []
    best = {}
    for x in listing():
        if x['state'] != 'Valid':
            continue
        if not (same_place(origin, origin_geo, x.get('origin'), x.get('originGeo'))
                and same_place(dest, dest_geo, x.get('destination'), x.get('destinationGeo'))):
            continue
        k = _key(x.get('supplier'))
        if k not in best or str(x.get('createdAt')) > str(best[k].get('createdAt')):
            best[k] = x
    return sorted(best.values(), key=lambda x: str(x.get('supplier') or '').lower())


def save(data, actor):
    if not isinstance(data, dict):
        raise ValueError('Invalid quote record')
    supplier = _clean(data.get('supplier'), 160)
    if not supplier:
        raise ValueError('Write the supplier name')
    origin, dest = _clean(data.get('origin'), 200), _clean(data.get('destination'), 200)
    if not origin or not dest:
        raise ValueError('From and To are required')
    if _key(origin) == _key(dest):
        raise ValueError('From and To cannot be the same place')
    project = _clean(data.get('project'), 60).upper()
    try:
        sst = float(data.get('sstPercent') or 0)
    except (TypeError, ValueError):
        raise ValueError('SST must be a percentage')
    if not 0 <= sst <= 30:
        raise ValueError('SST must be between 0 and 30 %')
    rec_id = _clean(data.get('id'), 40)
    now, who = _now(), audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # one writer at a time (numbering, duplicates)
        rows = _all(c)
        old = next((x for x in rows if x['id'] == rec_id), None) if rec_id else None
        if rec_id and not old:
            raise KeyError('Quote record not found')
        number = (old or {}).get('recordNo')
        if not number:
            top = max([int(m.group(1)) for m in (re.fullmatch(r'QR-(\d+)', str(x.get('recordNo') or '')) for x in rows) if m] or [0])
            number = 'QR-%04d' % (top + 1)
        rec = dict(old or {})
        rec.pop('routeId', None)   # 1C53: the 1C52 master route link is gone
        rec.update({'recordNo': number, 'supplier': supplier, 'origin': origin, 'destination': dest,
                    'originGeo': _geo(data.get('originGeo'), origin), 'destinationGeo': _geo(data.get('destinationGeo'), dest),
                    'project': project, 'quoteRef': _clean(data.get('quoteRef'), 60), 'quoteDate': _date(data.get('quoteDate')),
                    'validUntil': _date(data.get('validUntil')), 'validFrom': _date(data.get('validFrom')),   # 1C69: from … to
                    'currency': (_clean(data.get('currency'), 3) or 'MYR').upper(),
                    'sstPercent': round(sst, 2), 'lines': _lines(data.get('lines')), 'notes': _clean(data.get('notes'), 1000),
                    'updatedBy': who})
        if rec.get('validFrom') and rec.get('validUntil') and rec['validFrom'] > rec['validUntil']:
            raise ValueError('“Valid from” is after “valid until” — check the validity dates')
        src = data.get('source')
        if isinstance(src, dict) and not rec.get('source'):
            rec['source'] = {'sha': _clean(src.get('sha'), 64), 'name': _clean(src.get('name'), 200), 'ai': bool(src.get('ai'))}
        for k in ('id', 'updatedAt', 'state'):
            rec.pop(k, None)
        if old:
            rec.pop('reviews', None) if _changed(old, rec) else None   # a changed record is reviewed again
            c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, rec_id))
        else:
            rec_id = str(uuid.uuid4())
            rec.update({'createdAt': now, 'createdBy': who, 'createdByUserId': (actor or {}).get('id')})
            c.execute('INSERT INTO bm_quote_records(id,payload,created_at,updated_at) VALUES(?,?,?,?)', (rec_id, json.dumps(rec, ensure_ascii=False), now, now))
        audit_actor.log_event(c, 'quote_record', rec_id, 'UPDATE' if old else 'CREATE', actor, detail={'recordNo': number, 'supplier': supplier})
        c.commit()
    return get(rec_id)


MAX_HISTORY = 20


def replace(rec_id, data, reason, actor):
    """1C83 · the supplier sent a new quotation for this route: it replaces the record's rates. The record keeps its
    number (QR-0007), its supplier and its route; the user says why (required); what it had before — the rates, the
    validity, the reference, the file — is kept in its history, newest first, with who replaced it, when and why.
    A withdrawn or expired record is usable again with the new rates; its reviews start again."""
    if not isinstance(data, dict):
        raise ValueError('Invalid quote record')
    why = _clean(reason, 300)
    if len(why) < 3:
        raise ValueError('Write why this quotation is replaced — e.g. "new rates from 1 Jan"')
    lines = _lines(data.get('lines'))
    try:
        sst = float(data.get('sstPercent') or 0)
    except (TypeError, ValueError):
        raise ValueError('SST must be a percentage')
    if not 0 <= sst <= 30:
        raise ValueError('SST must be between 0 and 30 %')
    vf, vu = _date(data.get('validFrom')), _date(data.get('validUntil'))
    if vf and vu and vf > vu:
        raise ValueError('“Valid from” is after “valid until” — check the validity dates')
    now, who = _now(), audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # one writer at a time
        row = c.execute('SELECT payload FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
        if not row:
            raise KeyError('Quote record not found')
        rec = json.loads(row[0])
        named = _clean(data.get('supplier'), 160)
        if named and _key(named) != _key(rec.get('supplier')) and not (_key(rec.get('supplier')) and (_key(rec.get('supplier')) in _key(named) or _key(named) in _key(rec.get('supplier')))):
            raise ValueError(f'This quotation is from {named}, the record is {rec.get("supplier")}\'s — save it as a new quote record instead')
        before = {k: rec.get(k) for k in ('quoteRef', 'quoteDate', 'validFrom', 'validUntil', 'currency', 'sstPercent', 'lines', 'notes', 'source')}
        before.update({'replacedAt': now, 'replacedBy': who, 'replacedByUserId': (actor or {}).get('id'), 'reason': why,
                       'wasState': state(rec)})
        history = [h for h in (rec.get('history') or []) if isinstance(h, dict)]
        rec['history'] = [before] + history[:MAX_HISTORY - 1]
        rec.update({'quoteRef': _clean(data.get('quoteRef'), 60), 'quoteDate': _date(data.get('quoteDate')),
                    'validFrom': vf, 'validUntil': vu, 'currency': (_clean(data.get('currency'), 3) or rec.get('currency') or 'MYR').upper(),
                    'sstPercent': round(sst, 2), 'lines': lines, 'notes': _clean(data.get('notes'), 1000),
                    'withdrawn': False, 'withdrawnAt': '', 'replacedAt': now, 'updatedBy': who})
        src = data.get('source')
        rec['source'] = {'sha': _clean(src.get('sha'), 64), 'name': _clean(src.get('name'), 200), 'ai': bool(src.get('ai'))} if isinstance(src, dict) and (src.get('sha') or src.get('name')) else None
        if not rec['source']:
            rec.pop('source')
        rec.pop('reviews', None)   # new rates are reviewed again
        for k in ('id', 'updatedAt', 'state'):
            rec.pop(k, None)
        c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, rec_id))
        audit_actor.log_event(c, 'quote_record', rec_id, 'REPLACE', actor, detail={'recordNo': rec.get('recordNo'), 'reason': why})
        c.commit()
    return get(rec_id)


def _changed(a, b):
    keys = ('supplier', 'origin', 'destination', 'lines', 'validFrom', 'validUntil', 'sstPercent', 'currency')
    return any(a.get(k) != b.get(k) for k in keys)


def _update(rec_id, actor, fn, action):
    now = _now()
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # one writer at a time (numbering, duplicates)
        row = c.execute('SELECT payload FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
        if not row:
            raise KeyError('Quote record not found')
        rec = json.loads(row[0])
        fn(rec)
        rec['updatedBy'] = audit_actor.actor_name(actor)
        c.execute('UPDATE bm_quote_records SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, rec_id))
        audit_actor.log_event(c, 'quote_record', rec_id, action, actor, detail={'recordNo': rec.get('recordNo')})
        c.commit()
    return get(rec_id)


def withdraw(rec_id, actor, back=False):
    def go(rec):
        rec['withdrawn'] = not back
        rec['withdrawnAt'] = '' if back else _now()
    return _update(rec_id, actor, go, 'RESTORE' if back else 'WITHDRAW')


def review(rec_id, note, actor):
    """Anyone with the Review right marks the quote record as reviewed."""
    import record_review

    def go(rec):
        try:
            record_review.add(rec, actor, note, state(rec))
        except record_review.AlreadyReviewed as exc:
            raise ValueError(str(exc))
    return _update(rec_id, actor, go, 'REVIEW')


def compare(trip, records=None):
    """1C52 · The comparison a request asks for: for each supplier with a valid quote record on the request's route,
    every requested vehicle gets that supplier's rate for the same vehicle (same words / size), and the total is
    trips × number of each vehicle × rate. Returns {'trips', 'suppliers': [{supplier, recordNo, lines, total, missing}],
    'cheapest'}."""
    import trip_requests
    trips = int(trip.get('trips') or 1)
    recs = records if records is not None else for_route(trip.get('origin'), trip.get('destination'), trip.get('originGeo'), trip.get('destinationGeo'))
    out = []
    for r in recs:
        lines, total, missing = [], 0.0, []
        for v in trip.get('lorries') or []:
            want = trip_requests.lorry(v.get('type') or '')
            best, best_score = None, 0
            for ln in r.get('lines') or []:
                if _key(ln.get('type')) == _key(v.get('type')):
                    score = 100
                else:
                    score = trip_requests.lorry_fits(want, trip_requests.lorry(ln.get('type') or ''))[0]
                if score >= 50 and (best is None or (score, -ln['rate']) > (best_score, -best['rate'])):
                    best, best_score = ln, score
            qty = int(v.get('qty') or 1) * trips
            if best:
                amount = round(best['rate'] * qty, 2)
                total += amount
                lines.append({'vehicle': v.get('type'), 'quoted': best['type'], 'rate': best['rate'], 'uom': best.get('uom') or 'TRIP', 'qty': qty, 'amount': amount})
            else:
                missing.append(v.get('type'))
                lines.append({'vehicle': v.get('type'), 'quoted': '', 'rate': None, 'uom': '', 'qty': qty, 'amount': None})
        sst = float(r.get('sstPercent') or 0)
        out.append({'recordId': r['id'], 'recordNo': r.get('recordNo'), 'supplier': r.get('supplier'), 'quoteRef': r.get('quoteRef'),
                    'validUntil': r.get('validUntil'), 'sstPercent': sst, 'currency': r.get('currency') or 'MYR',
                    'lines': lines, 'total': round(total, 2), 'totalWithSst': round(total * (1 + sst / 100), 2),
                    'missing': missing, 'complete': not missing})
    # the cheapest complete offer counts the SST (a supplier charging SST is dearer than the same rate without it)
    complete = [x for x in out if x['complete'] and x['total'] > 0]
    cheapest = min(complete, key=lambda x: x['totalWithSst'])['supplier'] if complete else ''
    return {'trips': trips, 'suppliers': sorted(out, key=lambda x: (not x['complete'], x['totalWithSst'])), 'cheapest': cheapest}
