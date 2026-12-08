"""1C59 · Delivery log: the lorry that came, its photos and its times — one record per trip.

Each delivery is kept as one JSON record (bm_deliveries), linked to a Request (trip), a Work Order, a project and the
DO number. It holds:
  · the vehicle that really came — plate, type (open / high fence / flatbed / low loader / HIAB …), length, tonnes,
    haulier, driver's name and phone (no identity-card number);
  · the times — at the factory (arrived, loaded, left) and at the site (arrived, unloaded); the waiting beyond the free
    hours is worked out from them, not taken from the haulier's claim;
  · the photos of each step (lorry with its plate, the load secured from four sides, the package marks, unloading at
    site, the signed DO / POD, and any damage) — compressed in the phone to a few hundred KB, kept in the storage
    bucket (R2) like the other evidence, never in Supabase; Supabase keeps only this small record;
  · what the AI read from the photos (plate, DO number) — offered, never written over what a person typed.
The vehicle that came is compared with the one ordered on the Request / Work Order ("High fence 10T 24ft ordered,
open lorry came").
"""
import base64
import datetime
import hashlib
import io
import json
import os
import re
import uuid
from pathlib import Path

import audit_actor
import db_backend as db

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TABLE = '''CREATE TABLE IF NOT EXISTS bm_deliveries (id TEXT PRIMARY KEY, dl_no TEXT NOT NULL, status TEXT NOT NULL,
    payload TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)'''
MAX_FILE = 8 * 1024 * 1024
MAX_PHOTOS = 60
STATUSES = ('Planned', 'At factory', 'Loaded', 'On the way', 'At site', 'Delivered', 'Closed', 'Cancelled')
VEHICLE_TYPES = ('Open lorry', 'High fence lorry', 'Box van', 'Curtain sider', 'Refrigerated truck', 'Tipper', 'Van',
                 'Lorry crane (HIAB)', 'Flatbed / trailer', 'Extendable trailer', 'Low loader', 'Prime mover + trailer', 'Container', 'Other')
# (key, label, required, hint) — the order the photos are taken in
STEPS = (
    ('arrival', 'Lorry at the factory', True, 'The whole lorry with its number plate readable'),
    ('deck', 'Empty deck before loading', False, 'The deck and its condition before anything is loaded'),
    ('front', 'Loaded & secured — front', True, 'From the front: the load and its lashing'),
    ('back', 'Loaded & secured — back', True, 'From the back'),
    ('left', 'Loaded & secured — left', True, 'From the left side'),
    ('right', 'Loaded & secured — right', True, 'From the right side'),
    ('marks', 'Package marks / labels', True, 'Case marks, package numbers and labels'),
    ('unload', 'Unloading at site', True, 'The load arriving / being unloaded at the site'),
    ('pod', 'Signed DO / POD', True, 'The signed delivery order or proof of delivery (photo or PDF)'),
    ('damage', 'Damage / issue', False, 'Anything damaged, wet, shifted or missing'),
    ('other', 'Other', False, 'Weighbridge ticket, gate pass, permit …'),
)
STEP_KEYS = {s[0] for s in STEPS}
# 1C63: the photo / document list goes by the stages of a delivery, and each delivery may have its own list
# (items deleted, added, renamed, moved, made required or not). Without one it uses the team's standard list,
# or this built-in one. The keys of the built-in items stay as they were (old deliveries keep their photos).
STAGES = ('Planned', 'At factory', 'Loaded', 'On the way', 'At site', 'Delivered', 'Any time')
STEP_STAGE = {'docs': 'Planned', 'arrival': 'At factory', 'deck': 'At factory', 'front': 'Loaded', 'back': 'Loaded', 'left': 'Loaded',
              'right': 'Loaded', 'marks': 'Loaded', 'unload': 'At site', 'pod': 'Delivered', 'damage': 'Any time', 'other': 'Any time'}
DEFAULT_STEPS = [{'key': 'docs', 'label': 'Documents', 'required': False, 'stage': 'Planned',
                  'hint': 'The order, DO, packing list or a permit — a photo or a PDF'}] + \
    [{'key': k, 'label': l, 'required': r, 'hint': h, 'stage': STEP_STAGE.get(k, 'Any time')} for k, l, r, h in STEPS]
MAX_STEPS = 40
SETTING_KEY = 'delivery_steps'


def _clean_steps(v):
    """A photo / document list from the page: 1–40 items, each with a key, a name, a stage and whether it is needed."""
    if not isinstance(v, list) or not 1 <= len(v) <= MAX_STEPS:
        raise ValueError('The list needs 1 to %d items' % MAX_STEPS)
    out, seen = [], set()
    for x in v:
        if not isinstance(x, dict):
            raise ValueError('Invalid list item')
        key = str(x.get('key') or '').strip().lower()
        if not re.fullmatch(r'[a-z0-9_]{1,24}', key) or key in seen:
            raise ValueError('Invalid list item')
        label = _clean(x.get('label'), 60)
        if not label:
            raise ValueError('Every item needs a name')
        stage = x.get('stage') if x.get('stage') in STAGES else 'Any time'
        seen.add(key)
        out.append({'key': key, 'label': label, 'hint': _clean(x.get('hint'), 160), 'required': bool(x.get('required')), 'stage': stage})
    return out


def steps_of(d):
    """The list this delivery uses: its own, or the built-in one."""
    own = (d or {}).get('steps')
    if isinstance(own, list) and own:
        return own
    return DEFAULT_STEPS
TIMES = ('arrived', 'loaded', 'departed', 'siteArrived', 'delivered')
TYPES = {'application/pdf': '.pdf', 'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp'}


class Conflict(Exception):
    pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds')


def _clean(v, n=200):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:n]


def _num(v, lo=0, hi=1000):
    if v in (None, ''):
        return None
    try:
        x = float(str(v).replace(',', ''))
    except ValueError:
        raise ValueError('“%s” is not a number' % str(v)[:30])
    if not lo <= x <= hi:
        raise ValueError('“%s” is out of range' % str(v)[:30])
    return round(x, 2)


def _time(v):
    """A local date-time as the browser sends it (YYYY-MM-DDTHH:MM), or ''."""
    v = _clean(v, 25)
    if v and not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?', v):
        raise ValueError('Times must be date and time (YYYY-MM-DDTHH:MM)')
    return v[:16]


_READY = set()


def _conn():
    c = db.connect(DB, timeout=15)
    key = (str(DB), os.environ.get('BOILERMECH_DATABASE_URL', ''))
    if key not in _READY:
        c.execute(TABLE)
        c.execute('CREATE TABLE IF NOT EXISTS bm_private_evidence_blobs (sha256 TEXT PRIMARY KEY, data BYTEA NOT NULL, '
                  'size_bytes BIGINT NOT NULL, created_at TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS bm_app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)')
        try:
            audit_actor._ensure(c)
        except Exception:  # noqa: BLE001 — the audit table is made elsewhere too
            pass
        c.commit()
        _READY.add(key)
    return c


def _who(actor):
    a = actor or {}
    return _clean(a.get('displayName') or a.get('username') or 'Someone', 80)


def next_number(today=None, conn=None):
    """DL{yymm}-{nnn}: one more than the highest number of this month (read in the saving transaction)."""
    stamp = (today or datetime.date.today()).strftime('%y%m')
    top = 0
    rows = (conn or _conn()).execute("SELECT dl_no FROM bm_deliveries WHERE dl_no LIKE ?", ('DL%s-%%' % stamp,)).fetchall()
    for (no,) in rows:
        m = re.fullmatch(r'DL%s-(\d{1,5})' % stamp, str(no or ''))
        if m:
            top = max(top, int(m.group(1)))
    return 'DL%s-%03d' % (stamp, top + 1)


# ── what the record says ─────────────────────────────────────────────────────────────────────────────────────────
def _hours(a, b):
    try:
        t1 = datetime.datetime.fromisoformat(a)
        t2 = datetime.datetime.fromisoformat(b)
    except (TypeError, ValueError):
        return None
    h = (t2 - t1).total_seconds() / 3600
    return round(h, 2) if h >= 0 else None


def waiting(d):
    """Hours at the factory and at the site, and what is over the free hours (the waiting a haulier may charge)."""
    t = d.get('times') or {}
    free = d.get('freeHours')
    free = 3.0 if free is None else float(free)
    at_factory = _hours(t.get('arrived'), t.get('departed') or t.get('loaded'))
    at_site = _hours(t.get('siteArrived'), t.get('delivered'))
    over = lambda h: None if h is None else round(max(0.0, h - free), 2)
    return {'freeHours': free, 'factoryHours': at_factory, 'siteHours': at_site,
            'factoryOver': over(at_factory), 'siteOver': over(at_site),
            'chargeableHours': round(sum(x for x in (over(at_factory), over(at_site)) if x), 2)}


def _lorry_parse(text):
    try:
        import trip_requests
        return trip_requests.lorry(text)
    except Exception:  # noqa: BLE001
        return None


def vehicle_check(d):
    """The vehicle that came against the one ordered: '' when it fits (or nothing to compare), else what differs."""
    ordered = _clean(d.get('ordered'), 160)
    v = d.get('vehicle') or {}
    came = ' '.join(x for x in (v.get('type') or '', ('%sft' % _fmt(v.get('feet'))) if v.get('feet') else '',
                                 ('%sT' % _fmt(v.get('tonnes'))) if v.get('tonnes') else '') if x).strip()
    if not ordered or not (v.get('type') or v.get('feet') or v.get('tonnes')):
        return ''
    try:
        import trip_requests
        want, have = trip_requests.lorry(ordered), trip_requests.lorry(came)
        fit = trip_requests.lorry_fits(want, have)
    except Exception:  # noqa: BLE001
        return ''
    score = fit[0] if isinstance(fit, (list, tuple)) else (fit.get('score') if isinstance(fit, dict) else fit)
    try:
        score = float(score)
    except (TypeError, ValueError):
        return ''
    if score > 0:
        return ''
    # 1C60: the right kind of vehicle whose size is simply not written in yet is not "not as ordered"
    why = fit[1] if isinstance(fit, (list, tuple)) and len(fit) > 1 else ''
    if why and all(part.strip().endswith('not printed') for part in str(why).split(',')):
        return ''
    return 'Ordered: %s — came: %s' % (ordered, came or 'not recorded')


def _note_text(v):
    """A step note: plain text, line breaks kept, at most 1,000 characters."""
    t = str(v or '').replace('\r\n', '\n').replace('\r', '\n')
    t = re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', '', t)
    t = re.sub(r'\n{3,}', '\n\n', t).strip()
    return t[:1000]


def _fmt(x):
    try:
        f = float(x)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return str(x or '')


def checklist(d):
    have = {}
    for p in d.get('photos') or []:
        have[p.get('step')] = have.get(p.get('step'), 0) + 1
    req = [s for s in steps_of(d) if s.get('required')]
    missing = [s['label'] for s in req if not have.get(s['key'])]
    return {'done': len(req) - len(missing), 'total': len(req), 'missing': missing}


def _status_from(d):
    """The status that the times say (a person can still set it)."""
    if d.get('status') in ('Closed', 'Cancelled'):
        return d['status']
    t = d.get('times') or {}
    for key, status in (('delivered', 'Delivered'), ('siteArrived', 'At site'), ('departed', 'On the way'),
                        ('loaded', 'Loaded'), ('arrived', 'At factory')):
        if t.get(key):
            return status
    return 'Planned'


def _summary(d):
    v = d.get('vehicle') or {}
    w = waiting(d)
    ck = checklist(d)
    return {'id': d['id'], 'no': d.get('no'), 'status': d.get('status'), 'date': d.get('date') or '',
            'projectNo': (d.get('links') or {}).get('projectNo') or '', 'doNo': (d.get('links') or {}).get('doNo') or '',
            'woNo': (d.get('links') or {}).get('woNo') or '', 'tripId': (d.get('links') or {}).get('tripId') or '', 'tripLabel': (d.get('links') or {}).get('tripLabel') or '',
            'from': d.get('from') or '', 'to': d.get('to') or '', 'km': (d.get('route') or {}).get('km'), 'lorryMin': (d.get('route') or {}).get('lorryMin'), 'plate': v.get('plate') or '', 'type': v.get('type') or '',
            'haulier': v.get('haulier') or '', 'photos': len(d.get('photos') or []), 'checklist': ck,
            'notes': len([1 for x in (d.get('stepNotes') or {}).values() if isinstance(x, dict) and x.get('text')]),
            'chargeableHours': w['chargeableHours'], 'mismatch': vehicle_check(d),
            'pod': any(p.get('step') == 'pod' for p in d.get('photos') or []), 'updatedAt': d.get('updatedAt'),
            'createdAt': d.get('createdAt') or '', 'createdBy': d.get('createdBy') or '', 'updatedBy': d.get('updatedBy') or '',
            'lastChange': ((d.get('history') or [{}])[-1] or {}).get('what') or ''}


def _public(d):
    out = dict(d)
    out['waiting'] = waiting(d)
    out['checklist'] = checklist(d)
    out['mismatch'] = vehicle_check(d)
    return out


def _normalise(data, old=None):
    old = old or {}
    d = dict(old)
    links = dict(old.get('links') or {})
    for k, n in (('tripId', 60), ('tripLabel', 160), ('woId', 60), ('woNo', 40), ('projectNo', 60), ('doNo', 80)):
        if k in (data.get('links') or {}):
            links[k] = _clean(data['links'][k], n)
    d['links'] = links
    for k, n in (('from', 200), ('to', 200), ('cargo', 300), ('ordered', 160), ('notes', 2000)):
        if k in data:
            d[k] = _clean(data[k], n) if k != 'notes' else str(data[k] or '')[:2000]
    if 'date' in data:
        v = _clean(data['date'], 10)
        if v and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', v):
            raise ValueError('The date must be YYYY-MM-DD')
        d['date'] = v
    if 'vehicle' in data:
        v = dict(old.get('vehicle') or {})
        nv = data.get('vehicle') or {}
        if 'plate' in nv:
            v['plate'] = re.sub(r'\s+', ' ', str(nv.get('plate') or '').upper()).strip()[:20]
        if 'type' in nv:
            t = _clean(nv.get('type'), 40)
            v['type'] = t if not t or t in VEHICLE_TYPES else 'Other'
        if 'feet' in nv:
            v['feet'] = _num(nv.get('feet'), 0, 80)
        if 'tonnes' in nv:
            v['tonnes'] = _num(nv.get('tonnes'), 0, 300)
        if 'fenceFt' in nv:
            v['fenceFt'] = _num(nv.get('fenceFt'), 0, 20)
        for k, n in (('haulier', 120), ('driver', 80), ('phone', 30)):
            if k in nv:
                v[k] = _clean(nv.get(k), n)
        if v.get('phone') and not re.fullmatch(r'[0-9+\-() ]{6,30}', v['phone']):
            raise ValueError('The phone number can hold digits, spaces, + and - only')
        d['vehicle'] = v
    if 'times' in data:
        t = dict(old.get('times') or {})
        for k in TIMES:
            if k in (data.get('times') or {}):
                t[k] = _time(data['times'][k])
        d['times'] = t
    if 'load' in data:
        d['load'] = _load(data.get('load'))
    for k in ('fromGeo', 'toGeo'):
        if k in data:
            d[k] = _geo(data.get(k))
    if 'route' in data:
        d['route'] = _route(data.get('route'))
    if 'freeHours' in data:
        d['freeHours'] = _num(data.get('freeHours'), 0, 48)
    if 'steps' in data:
        if data.get('steps') is None:
            d.pop('steps', None)
        else:
            d['steps'] = _clean_steps(data.get('steps'))
        keys = {x['key'] for x in steps_of(d)}
        # nothing is thrown away: photos of a removed item go to "Other" (added back when needed), its note too
        orphans = [p for p in (d.get('photos') or []) if p.get('step') not in keys]
        lost = {k: v for k, v in (d.get('stepNotes') or {}).items() if k not in keys and isinstance(v, dict) and v.get('text')}
        if orphans or lost:
            if 'other' not in keys:
                d['steps'] = list(steps_of(d)) + [{'key': 'other', 'label': 'Other', 'hint': 'Kept from items taken off the list',
                                                    'required': False, 'stage': 'Any time'}]
            d['photos'] = [dict(p, step='other', fromStep=p.get('step')) if p.get('step') not in keys else p for p in d.get('photos') or []]
            if lost:
                labels = {x['key']: x['label'] for x in steps_of(old)}
                notes = dict(d.get('stepNotes') or {})
                extra = '\n'.join('%s: %s' % (labels.get(k, k), v['text']) for k, v in lost.items())
                cur = (notes.get('other') or {}).get('text') or ''
                notes['other'] = dict(notes.get('other') or {}, text=_note_text((cur + '\n' if cur else '') + extra))
                for k in lost:
                    notes.pop(k, None)
                d['stepNotes'] = notes
    if 'stepNotes' in data:
        # 1C62: a note under each photo step — what others should know about that part (who / when added in save())
        keys = {x['key'] for x in steps_of(d)}
        notes = {k: dict(v) for k, v in (d.get('stepNotes') or {}).items() if isinstance(v, dict) and k in keys}
        new = data.get('stepNotes')
        if not isinstance(new, dict):
            raise ValueError('Invalid step notes')
        for k, v in new.items():
            if k not in keys:
                continue
            text = v.get('text') if isinstance(v, dict) else v
            text = _note_text(text)
            if text:
                notes[k] = dict(notes.get(k) or {}, text=text)
            else:
                notes.pop(k, None)
        d['stepNotes'] = notes
    if data.get('status'):
        s = _clean(data['status'], 20)
        if s not in STATUSES:
            raise ValueError('Unknown status')
        d['status'] = s
        d['statusSet'] = s in ('Closed', 'Cancelled')
    if not d.get('statusSet'):
        d['status'] = _status_from(d)
    return d


def _geo(v):
    """A place picked on the map: its name, area and position (nothing else)."""
    if not isinstance(v, dict):
        return None
    try:
        lat, lon = float(v.get('lat')), float(v.get('lon'))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return {'name': _clean(v.get('name'), 160), 'area': _clean(v.get('area'), 120), 'lat': round(lat, 6), 'lon': round(lon, 6),
            'kind': _clean(v.get('kind'), 20)}


def _route(v):
    """The road distance and the driving time between the two places (the drawn line is not kept)."""
    if not isinstance(v, dict):
        return None
    out = {}
    for k, hi in (('km', 40000), ('straightKm', 40000), ('lorryMin', 100000), ('carMin', 100000), ('roadKm', 40000), ('seaKm', 40000), ('seaHours', 10000)):
        try:
            x = float(v.get(k)) if v.get(k) not in (None, '') else None
        except (TypeError, ValueError):
            x = None
        if x is not None and 0 <= x <= hi:
            out[k] = round(x, 1)
    out['estimated'] = bool(v.get('estimated'))
    out['noRoad'] = bool(v.get('noRoad'))
    out['source'] = _clean(v.get('source'), 200)
    if isinstance(v.get('legs'), list):
        out['legs'] = [{'mode': _clean(l.get('mode'), 10), 'km': round(float(l.get('km') or 0), 1)} for l in v['legs'][:8] if isinstance(l, dict)]
    return out if out.get('km') is not None else None


def _load(v):
    """The load plan kept with the delivery: which packing list (and DO), the packages typed by hand, the vehicle shown."""
    if not isinstance(v, dict):
        return None
    pk = []
    for p in (v.get('packages') or [])[:60]:
        if not isinstance(p, dict):
            continue
        row = {'id': _clean(p.get('id'), 40) or 'Package'}
        for k, hi in (('L', 60), ('W', 20), ('H', 20), ('kgEach', 200000)):
            row[k] = _num(p.get(k), 0, hi) or 0
        row['n'] = int(_num(p.get('n'), 1, 200) or 1)
        if row['L'] and row['W'] and row['H']:
            pk.append(row)
    veh = v.get('vehicle') if isinstance(v.get('vehicle'), dict) else {}
    summ = v.get('summary') if isinstance(v.get('summary'), dict) else {}
    return {'listId': _clean(v.get('listId'), 60), 'doNo': _clean(v.get('doNo'), 80), 'packages': pk,
            'vehicle': {k: _clean(veh.get(k), 40) for k in ('type', 'feet', 'tonnes', 'fenceFt') if veh.get(k) not in (None, '')},
            'summary': {'label': _clean(summ.get('label'), 80), 'count': int(_num(summ.get('count'), 0, 100000) or 0),
                        'total': int(_num(summ.get('total'), 0, 100000) or 0), 'kg': _num(summ.get('kg'), 0, 10 ** 7) or 0,
                        'spacePct': _num(summ.get('spacePct'), 0, 100) or 0,
                        'warn': [_clean(w, 160) for w in (summ.get('warn') or [])[:6]]}, 'at': _now()}


# ── packing lists for the load planner ───────────────────────────────────────────────────────────────────────────
def packing_lists():
    """The saved packing lists with the DO numbers in them (no package rows — those come with packing_list(id))."""
    import packing_history
    out = []
    for r in packing_history.list_saved():
        rows = r.get('_rows') or []
        out.append({'id': r['id'], 'label': r.get('label') or r.get('file') or 'Packing list', 'savedAt': r.get('savedAt'),
                    'packages': sum(int(p.get('n') or 1) for p in rows),
                    'dos': sorted({str(p.get('doNo') or '').strip() for p in rows if str(p.get('doNo') or '').strip()})[:200]})
    return out


def packing_list(list_id):
    import packing_history
    rec = next((r for r in packing_history.list_saved() if r['id'] == str(list_id)), None)
    if not rec:
        raise KeyError('Packing list not found')
    keep = ('id', 'desc', 'n', 'L', 'W', 'H', 'kgEach', 'kg', 'ptype', 'doNo', 'lorry', 'cat')
    return {'id': rec['id'], 'label': rec.get('label'), 'packages': [{k: p.get(k) for k in keep} for p in rec.get('_rows') or []][:2000]}


# ── read / write ─────────────────────────────────────────────────────────────────────────────────────────────────
def list_deliveries(limit=400):
    with _conn() as c:
        rows = c.execute('SELECT payload FROM bm_deliveries ORDER BY updated_at DESC LIMIT %d' % int(limit)).fetchall()
    return [_summary(json.loads(r[0])) for r in rows]


def get(dl_id):
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_deliveries WHERE id=?', (str(dl_id),)).fetchone()
    if not row:
        raise KeyError('Delivery not found')
    return json.loads(row[0])


def get_public(dl_id):
    return _public(get(dl_id))


def save(data, actor):
    if not isinstance(data, dict):
        raise ValueError('Invalid delivery')
    dl_id = _clean(data.get('id'), 40)
    now, who = _now(), _who(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT payload FROM bm_deliveries WHERE id=?', (dl_id,)).fetchone() if dl_id else None
        if dl_id and not row:
            raise KeyError('Delivery not found')
        old = json.loads(row[0]) if row else None
        # 1C62: a save of notes only changes those notes — nothing else can be overwritten, so it does not wait for
        # the latest version (a photo may have arrived a second ago); the same note: the last one written counts
        notes_only = set(data) <= {'id', 'updatedAt', 'stepNotes'}
        if old and old.get('updatedAt') and data.get('updatedAt') and data['updatedAt'] != old['updatedAt'] and not notes_only:
            raise Conflict('Someone else changed this delivery a moment ago — reload it and make your change again')
        if not old and 'steps' not in data:
            team = _team_steps(c)
            if team:
                data = dict(data, steps=team)
        d = _normalise(data, old)
        noted = []
        if 'stepNotes' in data:
            before = (old or {}).get('stepNotes') or {}
            labels = {x['key']: x['label'] for x in steps_of(old) + steps_of(d)}
            for k, v in (d.get('stepNotes') or {}).items():
                if (before.get(k) or {}).get('text') != v.get('text'):
                    v['at'], v['by'] = now, who
                    noted.append(labels.get(k, k))
            noted += ['%s (removed)' % labels.get(k, k) for k in before if k not in (d.get('stepNotes') or {})]
        if not old:
            d['id'] = str(uuid.uuid4())
            d['no'] = next_number(conn=c)
            d['createdAt'], d['createdBy'] = now, who
            d.setdefault('photos', [])
            d.setdefault('date', datetime.date.today().isoformat())
        d['updatedAt'], d['updatedBy'] = now, who
        # 1C63: who wrote each time (Now, typed, or filled from a photo)
        tb = dict((old or {}).get('timesBy') or {})
        for k in TIMES:
            a, b = ((old or {}).get('times') or {}).get(k) or '', (d.get('times') or {}).get(k) or ''
            if a != b:
                if b:
                    tb[k] = {'by': who, 'at': now}
                else:
                    tb.pop(k, None)
        d['timesBy'] = tb
        listed = old is not None and 'steps' in data and steps_of(old) != steps_of(d)
        what = 'Saved' if old else 'Created'
        if listed:
            what = 'Photo list changed' if set(data) <= {'id', 'updatedAt', 'steps'} else what + ' · photo list changed'
        if old and noted and set(data) <= {'id', 'updatedAt', 'stepNotes'}:
            what = 'Note — ' + ', '.join(noted)[:150]
        elif noted:
            what += ' · note — ' + ', '.join(noted)[:120]
        d['history'] = ((old or {}).get('history') or [])[-80:] + [{'at': now, 'by': who, 'what': what}]
        raw = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
        if row:
            c.execute('UPDATE bm_deliveries SET dl_no=?, status=?, payload=?, updated_at=? WHERE id=?',
                      (d['no'], d['status'], raw, now, d['id']))
        else:
            c.execute('INSERT INTO bm_deliveries(id, dl_no, status, payload, created_at, updated_at) VALUES(?,?,?,?,?,?)',
                      (d['id'], d['no'], d['status'], raw, now, now))
        audit_actor.log_event(c, 'delivery', d['id'], 'SAVE' if old else 'CREATE', actor, detail={'no': d['no'], 'status': d['status']},
                              coalesce_minutes=10)
        c.commit()
    return _public(d)


def _change(dl_id, actor, fn, what):
    now, who = _now(), _who(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT payload FROM bm_deliveries WHERE id=?', (str(dl_id),)).fetchone()
        if not row:
            raise KeyError('Delivery not found')
        d = json.loads(row[0])
        result = fn(d, now, who)
        if not d.get('statusSet'):
            d['status'] = _status_from(d)
        d['updatedAt'], d['updatedBy'] = now, who
        d['history'] = (d.get('history') or [])[-80:] + [{'at': now, 'by': who, 'what': what}]
        c.execute('UPDATE bm_deliveries SET status=?, payload=?, updated_at=? WHERE id=?',
                  (d['status'], json.dumps(d, ensure_ascii=False, separators=(',', ':')), now, d['id']))
        audit_actor.log_event(c, 'delivery', d['id'], what.upper().replace(' ', '_')[:40], actor, detail={'no': d.get('no')})
        c.commit()
    return _public(d), result


def delete(dl_id, actor):
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT payload FROM bm_deliveries WHERE id=?', (str(dl_id),)).fetchone()
        if not row:
            raise KeyError('Delivery not found')
        d = json.loads(row[0])
        if d.get('photos'):
            raise Conflict('A delivery with photos is kept — set it to Cancelled instead')
        c.execute('DELETE FROM bm_deliveries WHERE id=?', (str(dl_id),))
        audit_actor.log_event(c, 'delivery', str(dl_id), 'DELETE', actor, detail={'no': d.get('no')})
        c.commit()
    return {'ok': True}


# ── photos and documents ─────────────────────────────────────────────────────────────────────────────────────────
def _sniff(blob):
    head = bytes(blob[:12])
    if head.startswith(b'%PDF-'):
        return 'application/pdf'
    if head.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'image/webp'
    return ''


def _thumb(blob, kind):
    """A small JPEG of the photo (or of a PDF's first page) for the lists — about 20 KB."""
    try:
        from PIL import Image, ImageOps
        if kind == 'application/pdf':
            import pymupdf as fitz
            with fitz.open(stream=blob, filetype='pdf') as pdf:
                page = pdf[0]
                scale = 420 / max(page.rect.width, page.rect.height)
                pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
        else:
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(blob))).convert('RGB')
        w, h = img.size
        img.thumbnail((420, 420))
        out = io.BytesIO()
        img.save(out, format='JPEG', quality=72, optimize=True)
        return out.getvalue(), (w, h)
    except Exception:  # noqa: BLE001
        return None, (None, None)


def _store(c, blob):
    import cloud_store
    digest = hashlib.sha256(blob).hexdigest()
    cloud_store.save_blob(c, digest, blob)
    return digest


def add_photo(dl_id, blob, step, filename, taken_at, note, actor):
    """Keep one photo (or the signed DO / POD as a PDF) of a delivery step. The same file twice is kept once."""
    if not isinstance(blob, (bytes, bytearray)) or not 200 <= len(blob) <= MAX_FILE:
        raise ValueError('A photo or PDF must be under 8 MB')
    blob = bytes(blob)
    kind = _sniff(blob)
    if not kind:
        raise ValueError('Send a photo (JPG, PNG, WebP) or a PDF')
    step = _clean(step, 24)
    if not re.fullmatch(r'[a-z0-9_]{1,24}', step or ''):
        raise ValueError('Unknown photo step')
    taken = _clean(taken_at, 25)
    if taken and not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?', taken):
        taken = ''
    thumb, (w, h) = _thumb(blob, kind)
    with _conn() as c:
        digest = _store(c, blob)
        tdigest = _store(c, thumb) if thumb else ''
        c.commit()

    def go(d, now, who):
        if step not in {x['key'] for x in steps_of(d)}:
            raise ValueError('That item is no longer on the list of this delivery — reload it')
        photos = d.setdefault('photos', [])
        same = next((p for p in photos if p.get('sha') == digest and p.get('step') == step), None)
        if same:
            return same
        if len(photos) >= MAX_PHOTOS:
            raise Conflict('A delivery keeps at most %d photos' % MAX_PHOTOS)
        p = {'id': uuid.uuid4().hex[:12], 'step': step, 'sha': digest, 'thumb': tdigest, 'type': kind, 'size': len(blob),
             'w': w, 'h': h, 'name': re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', _clean(filename, 100)),
             'takenAt': taken or now, 'at': now, 'by': who, 'note': _clean(note, 300)}
        photos.append(p)
        # the times follow the photos when nobody typed them: the lorry's photo is its arrival, the signed POD its delivery
        t = d.setdefault('times', {})
        tb = d.setdefault('timesBy', {})
        local = _local(p['takenAt'])
        for keys, k in ((('arrival',), 'arrived'), (('front', 'back', 'left', 'right'), 'loaded'), (('unload',), 'siteArrived'), (('pod',), 'delivered')):
            if step in keys and not t.get(k):
                t[k] = local
                tb[k] = {'by': who, 'at': now, 'from': 'photo'}
        return p
    pub, photo = _change(dl_id, actor, go, 'Photo added')
    return {'delivery': pub, 'photo': photo}


def _local(iso):
    """An ISO time → Malaysia local YYYY-MM-DDTHH:MM (the times shown on the form)."""
    try:
        t = datetime.datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
        if t.tzinfo is None:
            return t.strftime('%Y-%m-%dT%H:%M')
        return (t.astimezone(datetime.timezone(datetime.timedelta(hours=8)))).strftime('%Y-%m-%dT%H:%M')
    except (TypeError, ValueError):
        return ''


def remove_photo(dl_id, photo_id, actor):
    def go(d, now, who):
        photos = d.get('photos') or []
        p = next((x for x in photos if x.get('id') == photo_id), None)
        if not p:
            raise KeyError('Photo not found')
        d['photos'] = [x for x in photos if x.get('id') != photo_id]
        d['removedPhotos'] = ((d.get('removedPhotos') or []) + [dict(p, removedAt=now, removedBy=who)])[-40:]
        return p
    pub, _ = _change(dl_id, actor, go, 'Photo removed')
    return pub


def photo_bytes(dl_id, photo_id, thumb=False):
    d = get(dl_id)
    p = next((x for x in d.get('photos') or [] if x.get('id') == photo_id), None)
    if not p:
        raise KeyError('Photo not found')
    sha = p.get('thumb') if thumb and p.get('thumb') else p.get('sha')
    import cloud_store
    with _conn() as c:
        blob = cloud_store.load_blob(c, sha)
    if blob is None:
        raise KeyError('The photo could not be found in the storage')
    kind = 'image/jpeg' if (thumb and p.get('thumb')) else p.get('type')
    return p, kind, blob


# ── the AI reads the plate and the DO number ────────────────────────────────────────────────────────────────────
_READ_PROMPT = """This is a photo from a lorry delivery in Malaysia (a lorry at a factory or a site, or a delivery order /
proof of delivery). Read only what is printed or written clearly. Answer JSON only:
{"plate": "the lorry's number plate, e.g. WXY 1234, or empty", "doNumber": "the delivery order / DO number, or empty",
 "haulier": "the transport company's name if it is printed, or empty"}"""


def ai_read(dl_id, photo_id, actor, auto=False):
    """What Claude (the quick model) reads on a photo: offered on the form, and filled in only where it is empty.
    auto: the read the page asks for by itself after a photo is sent — skipped quietly when no AI key is set."""
    p, kind, blob = photo_bytes(dl_id, photo_id)
    import ai_agent
    if not ai_agent.configured() or ai_agent.provider() != 'claude':
        if auto:
            return {'delivery': get_public(dl_id), 'read': None, 'filled': [], 'skipped': True}
        raise ValueError('Reading photos needs the Claude key (ANTHROPIC_API_KEY)')
    if kind == 'application/pdf':
        import pymupdf as fitz
        with fitz.open(stream=blob, filetype='pdf') as pdf:
            page = pdf[0]
            scale = 1600 / max(page.rect.width, page.rect.height)
            blob = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).tobytes('png')
            kind = 'image/png'
    try:
        import ai_page_reader
        model = ai_page_reader.model(1)
    except Exception:  # noqa: BLE001
        model = ai_agent.fast_model()
    body = {'model': model, 'max_tokens': 300, 'messages': [{'role': 'user', 'content': [
        {'type': 'image', 'source': {'type': 'base64', 'media_type': kind, 'data': base64.b64encode(blob).decode()}},
        {'type': 'text', 'text': _READ_PROMPT}]}]}
    res = ai_agent._post(body, 40)
    text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
    m = re.search(r'\{.*\}', text, re.S)
    try:
        got = json.loads(m.group(0)) if m else {}
    except ValueError:
        got = {}
    read = {'plate': re.sub(r'\s+', ' ', str(got.get('plate') or '').upper()).strip()[:20],
            'doNumber': _clean(got.get('doNumber'), 60), 'haulier': _clean(got.get('haulier'), 120)}

    def go(d, now, who):
        for x in d.get('photos') or []:
            if x.get('id') == photo_id:
                x['ai'] = dict(read, at=now)
        v = d.setdefault('vehicle', {})
        filled = []
        if read['plate'] and not v.get('plate'):
            v['plate'] = read['plate']
            filled.append('plate')
        if read['haulier'] and not v.get('haulier'):
            v['haulier'] = read['haulier']
            filled.append('haulier')
        links = d.setdefault('links', {})
        if read['doNumber'] and not links.get('doNo'):
            links['doNo'] = read['doNumber']
            filled.append('DO number')
        return filled
    pub, filled = _change(dl_id, actor, go, 'AI read a photo')
    return {'delivery': pub, 'read': read, 'filled': filled}


# ── for AI Verification: the delivery that proves a transport fee ───────────────────────────────────────────────
def find_for_refs(text):
    """Deliveries whose DO number, plate, project or delivery number appears in the text of a fee line."""
    words = {re.sub(r'[^A-Z0-9]', '', w) for w in re.split(r'[\s,;/·]+', str(text or '').upper())}
    words = {w for w in words if len(w) >= 4}
    if not words:
        return []
    out = []
    with _conn() as c:
        rows = c.execute('SELECT payload FROM bm_deliveries ORDER BY updated_at DESC LIMIT 2000').fetchall()
    for (raw,) in rows:
        d = json.loads(raw)
        keys = {re.sub(r'[^A-Z0-9]', '', str(x or '').upper()) for x in (
            (d.get('links') or {}).get('doNo'), (d.get('vehicle') or {}).get('plate'), d.get('no'))}
        keys.discard('')
        if keys & words:
            s = _summary(d)
            s['podPhotos'] = [{'id': p['id'], 'type': p['type'], 'name': p.get('name') or '', 'step': p['step']}
                              for p in d.get('photos') or [] if p.get('step') in ('pod', 'arrival', 'unload', 'docs')]
            names = {x['key']: x['label'] for x in steps_of(d)}
            s['stepNotes'] = {names.get(k, k): v.get('text') for k, v in (d.get('stepNotes') or {}).items() if isinstance(v, dict) and v.get('text')}
            out.append(s)
    return out[:10]


def _team_steps(c):
    try:
        row = c.execute('SELECT value FROM bm_app_settings WHERE key=?', (SETTING_KEY,)).fetchone()
        return _clean_steps(json.loads(row[0])) if row else None
    except Exception:  # noqa: BLE001 — no setting yet, or an old one that no longer reads: the built-in list
        return None


def team_steps():
    with _conn() as c:
        return _team_steps(c)


def set_team_steps(steps, actor):
    """Make a list the standard one for new deliveries (or go back to the built-in list with None). Managers and admins."""
    if str((actor or {}).get('role') or '').lower() not in ('admin', 'manager', 'coo'):
        raise PermissionError('Only a manager or an admin can change the standard list')
    now = _now()
    with _conn() as c:
        if steps is None:
            c.execute('DELETE FROM bm_app_settings WHERE key=?', (SETTING_KEY,))
        else:
            raw = json.dumps(_clean_steps(steps), ensure_ascii=False)
            c.execute('INSERT INTO bm_app_settings(key, value, updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, '
                      'updated_at=excluded.updated_at', (SETTING_KEY, raw, now))
        audit_actor.log_event(c, 'delivery_steps', SETTING_KEY, 'RESET' if steps is None else 'SAVE', actor, detail={'items': len(steps or [])})
        c.commit()
    return team_steps()


def options():
    team = None
    try:
        team = team_steps()
    except Exception:  # noqa: BLE001
        team = None
    return {'steps': team or DEFAULT_STEPS, 'builtInSteps': DEFAULT_STEPS, 'teamSteps': team, 'stages': list(STAGES),
            'vehicleTypes': list(VEHICLE_TYPES), 'statuses': list(STATUSES)}
