"""1C52 · Quote records — a supplier's rates for one From → To route, kept to build comparisons.

The user writes the supplier name, picks the From → To route from the master list and scans the supplier's
quotation; the rates read from it (one line per vehicle: "20T 40ft", "40HC container", "50T crane" …, rate and unit)
are checked and saved as a quote record. A request for that route then compares every supplier that has a valid
quote record for it — trips × vehicles × rate — and the quotation is made from that comparison.

A record stays usable until its validity date; it can be withdrawn (kept, no longer offered) and reviewed by anyone
with the Review right. Nothing of the supplier's file is changed; its fingerprint (sha) is kept to show where it came
from.
"""
import datetime
import json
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


def listing(route_id=''):
    with _conn() as c:
        rows = _all(c)
    if route_id:
        rows = [x for x in rows if x.get('routeId') == route_id]
    return sorted((_view(x) for x in rows), key=lambda x: (x['state'] != 'Valid', str(x.get('createdAt') or '')), reverse=False)


def get(rec_id):
    with _conn() as c:
        row = c.execute('SELECT id,payload,created_at,updated_at FROM bm_quote_records WHERE id=?', (rec_id,)).fetchone()
    if not row:
        return None
    x = json.loads(row[1])
    x.update({'id': row[0], 'updatedAt': row[3]})
    return _view(x)


def for_route(origin='', dest='', route_id=''):
    """The valid quote records for a route (by master route id, or the same From and To), the newest per supplier."""
    a, b = _key(origin), _key(dest)
    best = {}
    for x in listing():
        if x['state'] != 'Valid':
            continue
        same = (route_id and x.get('routeId') == route_id) or (a and b and _key(x.get('origin')) == a and _key(x.get('destination')) == b)
        if not same:
            continue
        k = _key(x.get('supplier'))
        if k not in best or str(x.get('createdAt')) > str(best[k].get('createdAt')):
            best[k] = x
    return sorted(best.values(), key=lambda x: str(x.get('supplier') or '').lower())


def save(data, actor):
    if not isinstance(data, dict):
        raise ValueError('Invalid quote record')
    import master_data
    supplier = _clean(data.get('supplier'), 160)
    if not supplier:
        raise ValueError('Write the supplier name')
    master = master_data.listing()   # read once, before this record's own transaction
    route = master_data.find_route(_clean(data.get('routeId'), 40)) or master_data.route_for(data.get('origin'), data.get('destination'), master)
    if route:
        origin, dest = route['from'], route['to']
    else:
        if master['routes']:
            raise ValueError('Pick the From → To route from the master list — only a system administrator can add a new route (Master List)')
        origin, dest = _clean(data.get('origin'), 200), _clean(data.get('destination'), 200)
        if not origin or not dest:
            raise ValueError('From and To are required')
    project = _clean(data.get('project'), 60)
    if project and master['projects']:
        if not master_data.project_known(project, master):
            raise ValueError('Pick the project from the master list — only a system administrator can add a new project (Master List)')
        project = next((x['projectNo'] for x in master['projects'] if master_data._key(x.get('projectNo')) == master_data._key(project)), project)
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
        rec.update({'recordNo': number, 'supplier': supplier, 'routeId': (route or {}).get('id') or '', 'origin': origin, 'destination': dest,
                    'project': project, 'quoteRef': _clean(data.get('quoteRef'), 60), 'quoteDate': _date(data.get('quoteDate')),
                    'validUntil': _date(data.get('validUntil')), 'currency': (_clean(data.get('currency'), 3) or 'MYR').upper(),
                    'sstPercent': round(sst, 2), 'lines': _lines(data.get('lines')), 'notes': _clean(data.get('notes'), 1000),
                    'updatedBy': who})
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


def _changed(a, b):
    keys = ('supplier', 'routeId', 'origin', 'destination', 'lines', 'validUntil', 'sstPercent', 'currency')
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
    recs = records if records is not None else for_route(trip.get('origin'), trip.get('destination'), trip.get('routeId') or '')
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
