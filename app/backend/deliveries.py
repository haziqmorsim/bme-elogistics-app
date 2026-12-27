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
import secrets
import uuid
from pathlib import Path

import audit_actor
import db_backend as db
import once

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
        if key.startswith('sp_'):
            continue                       # 1C64: the POD of a drop on the way comes from the drops, not from the list
        if not re.fullmatch(r'[a-z0-9_]{1,24}', key) or key in seen:
            raise ValueError('Invalid list item')
        label = _clean(x.get('label'), 60)
        if not label:
            raise ValueError('Every item needs a name')
        stage = x.get('stage') if x.get('stage') in STAGES else 'Any time'
        seen.add(key)
        out.append({'key': key, 'label': label, 'hint': _clean(x.get('hint'), 160), 'required': bool(x.get('required')), 'stage': stage})
    if not out:
        raise ValueError('The list needs 1 to %d items' % MAX_STEPS)
    return out


def base_steps(d):
    """The list this delivery uses: its own, or the built-in one."""
    own = (d or {}).get('steps')
    if isinstance(own, list) and own:
        return own
    return DEFAULT_STEPS


def stop_step_key(stop_id):
    return 'sp_' + re.sub(r'[^a-z0-9]', '', str(stop_id))[:12]


def steps_of(d):
    """1C64: the list, and the signed DO / POD of every drop on the way (the last drop has the list's own POD)."""
    base = base_steps(d)
    stops = (d or {}).get('stops') or []
    if not stops:
        return base
    extra = [{'key': stop_step_key(s['id']), 'label': 'Signed DO / POD — drop %d · %s' % (i + 1, s.get('name') or ''),
              'hint': 'The DO signed at this drop, or a photo of the goods unloaded there', 'required': True, 'stage': 'At site', 'stop': s['id']}
             for i, s in enumerate(stops)]
    return list(base) + extra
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
        c.execute(LINK_TABLE)
        c.execute(DEVICE_TABLE)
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


# 1C63: the part before the dash is the team's choice (Deliveries → Numbering); the number after it runs on by itself.
# {YY} {MM} {YYYY} become the year and month, so the default DL{YY}{MM} gives DL2612-001, DL2612-002 … and starts
# again at 001 the next month; a fixed prefix such as BM-DL gives BM-DL-001, BM-DL-002 … for good.
PREFIX_KEY = 'delivery_no_prefix'
DEFAULT_PREFIX = 'DL{YY}{MM}'


def clean_prefix(v):
    v = re.sub(r'\s+', '', str(v or '')).upper()
    v = v.replace('{YYYY}', '\x01').replace('{YY}', '\x02').replace('{MM}', '\x03')
    if not v or len(v) > 30 or not re.fullmatch(r'[A-Z0-9/_.\x01\x02\x03-]+', v) or v.endswith('-'):
        raise ValueError('The prefix may use letters, digits and / _ . - (up to 20), with {YY} {MM} {YYYY} for the year and month — e.g. DL{YY}{MM} or BM-DL')
    v = v.replace('\x01', '{YYYY}').replace('\x02', '{YY}').replace('\x03', '{MM}')
    if len(re.sub(r'\{Y+\}|\{MM\}', 'xx', v)) > 20:
        raise ValueError('The prefix is too long (up to 20 characters)')
    return v


def _prefix(c):
    try:
        row = c.execute('SELECT value FROM bm_app_settings WHERE key=?', (PREFIX_KEY,)).fetchone()
        return clean_prefix(json.loads(row[0])) if row else DEFAULT_PREFIX
    except Exception:  # noqa: BLE001 — no setting yet, or one that no longer reads
        return DEFAULT_PREFIX


def _resolve(pattern, today=None):
    t = today or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date()   # 1C91: Malaysia's day (the server runs in UTC)
    return pattern.replace('{YYYY}', t.strftime('%Y')).replace('{YY}', t.strftime('%y')).replace('{MM}', t.strftime('%m'))


def next_number(today=None, conn=None, prefix=None):
    """{prefix}-{nnn}: one more than the highest number with this prefix (read in the saving transaction)."""
    c = conn or _conn()
    pre = _resolve(prefix or _prefix(c), today)
    top = 0
    rows = c.execute("SELECT dl_no FROM bm_deliveries WHERE dl_no LIKE ?", (pre + '-%',)).fetchall()
    for (no,) in rows:
        m = re.fullmatch(re.escape(pre) + r'-(\d{1,6})', str(no or ''))
        if m:
            top = max(top, int(m.group(1)))
    return '%s-%03d' % (pre, top + 1)


def number_prefix():
    with _conn() as c:
        return _prefix(c)


def set_number_prefix(prefix, actor):
    """The part before the dash for new deliveries (None: back to DL{YY}{MM}). Managers and admins."""
    if str((actor or {}).get('role') or '').lower() not in ('admin', 'manager', 'coo'):
        raise PermissionError('Only a manager or an admin can change the numbering')
    with _conn() as c:
        if prefix is None or str(prefix).strip().upper() == DEFAULT_PREFIX:
            c.execute('DELETE FROM bm_app_settings WHERE key=?', (PREFIX_KEY,))
            pre = DEFAULT_PREFIX
        else:
            pre = clean_prefix(prefix)
            c.execute('INSERT INTO bm_app_settings(key, value, updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, '
                      'updated_at=excluded.updated_at', (PREFIX_KEY, json.dumps(pre), _now()))
        audit_actor.log_event(c, 'delivery_settings', PREFIX_KEY, 'NUMBERING', actor, detail={'prefix': pre})
        c.commit()
        return {'prefix': pre, 'nextNumber': next_number(conn=c, prefix=pre)}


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


def _time_loc(v):
    """1C63: where Now was pressed — {'how': 'now', 'loc': {lat, lon, acc}} or {'how': 'now', 'locNote': 'Location not shared'}."""
    if not isinstance(v, dict):
        return None
    try:
        lat, lon = float(v.get('lat')), float(v.get('lon'))
        if -90 <= lat <= 90 and -180 <= lon <= 180 and (lat, lon) != (0.0, 0.0):
            acc = v.get('acc')
            acc = int(max(0, min(float(acc), 100000))) if isinstance(acc, (int, float)) else None
            out = {'how': 'now', 'loc': {'lat': round(lat, 6), 'lon': round(lon, 6), 'acc': acc}}
            if v.get('chosen') in ('from', 'to'):          # no location on this device: the place was picked (factory / site)
                out['loc']['chosen'] = v['chosen']
            return out
    except (TypeError, ValueError):
        pass
    note = str(v.get('note') or '').strip()[:60]
    return {'how': 'now', 'locNote': note} if note else None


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
            'driverNotes': len([1 for x in d.get('driverNotes') or [] if isinstance(x, dict) and x.get('text')]),
            'chargeableHours': w['chargeableHours'], 'mismatch': vehicle_check(d),
            'pod': any(p.get('step') == 'pod' for p in d.get('photos') or []), 'updatedAt': d.get('updatedAt'),
            'createdAt': d.get('createdAt') or '', 'createdBy': d.get('createdBy') or '', 'updatedBy': d.get('updatedBy') or '',
            'lastChange': (((d.get('history') or [{}])[-1] or {}).get('what') or '').split(' · ')[0],
            'driverLink': bool(isinstance(d.get('driverLink'), dict) and _link_live(d['driverLink'], d)),
            'jobs': _jobs_summary(d), 'drops': len(d.get('stops') or []) + 1}


def _jobs_summary(d):
    import trip_jobs
    return trip_jobs.summary(d.get('jobs') or [], d.get('stops') or [], d.get('split') or 'auto', (d.get('route') or {}).get('km'))


def _public(d):
    out = dict(d)
    if isinstance(d.get('driverLink'), dict):
        out['driverLink'] = dict(d['driverLink'], active=_link_live(d['driverLink'], d))
    out['waiting'] = waiting(d)
    out['checklist'] = checklist(d)
    out['mismatch'] = vehicle_check(d)
    out['jobSummary'] = _jobs_summary(d)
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
    # 1C64: one lorry, several jobs and several drops (see trip_jobs)
    import trip_jobs
    if 'stops' in data:
        d['stops'] = trip_jobs.clean_stops(data.get('stops'))
        ids = {x['id'] for x in d['stops']}
        d['stopTimes'] = {k: v for k, v in (d.get('stopTimes') or {}).items() if k in ids}
        d['stopTimesBy'] = {k: v for k, v in (d.get('stopTimesBy') or {}).items() if k in ids}
    if 'jobs' in data:
        d['jobs'] = trip_jobs.clean_jobs(data.get('jobs'), d.get('stops') or [])
        if len(d['jobs']) == 1:        # one job is the delivery itself: its project, work order, DO and cargo
            j0 = d['jobs'][0]
            links.update({'projectNo': j0.get('project') or links.get('projectNo') or '', 'woNo': j0.get('wo') or links.get('woNo') or '',
                          'doNo': j0.get('doNo') or links.get('doNo') or ''})
            if j0.get('cargo'):
                d['cargo'] = j0['cargo']
            d['jobs'] = []
    elif 'stops' in data and d.get('jobs'):
        d['jobs'] = trip_jobs.clean_jobs(d['jobs'], d.get('stops') or [])     # a job of a removed drop goes to the last drop
    if 'split' in data:
        d['split'] = trip_jobs.clean_split(data.get('split'))
    if d.get('jobs'):
        j0 = d['jobs'][0]                # the first job is shown where one project / WO / DO is (lists, search, older pages)
        links.update({'projectNo': j0.get('project') or '', 'woNo': j0.get('wo') or '', 'doNo': j0.get('doNo') or ''})
        d['projects'] = trip_jobs.projects(d['jobs'])
    else:
        d.pop('projects', None)
    if 'stopTimes' in data and isinstance(data.get('stopTimes'), dict):
        ids = {x['id'] for x in d.get('stops') or []}
        st = {k: dict(v) for k, v in (d.get('stopTimes') or {}).items()}
        for k, v in data['stopTimes'].items():
            if k in ids and isinstance(v, dict):
                cur = st.setdefault(k, {})
                for kind in ('arrived', 'delivered'):
                    if kind in v:
                        cur[kind] = _time(v[kind])
        d['stopTimes'] = st
    if 'steps' in data or 'stops' in data:
        if 'steps' not in data:
            pass
        elif data.get('steps') is None:
            d.pop('steps', None)
        else:
            d['steps'] = _clean_steps(data.get('steps'))
        keys = {x['key'] for x in steps_of(d)}
        # nothing is thrown away: photos of a removed item go to "Other" (added back when needed), its note too
        orphans = [p for p in (d.get('photos') or []) if p.get('step') not in keys]
        lost = {k: v for k, v in (d.get('stepNotes') or {}).items() if k not in keys and isinstance(v, dict) and v.get('text')}
        if orphans or lost:
            if 'other' not in keys:
                d['steps'] = list(base_steps(d)) + [{'key': 'other', 'label': 'Other', 'hint': 'Kept from items taken off the list',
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


def stamp(dl_id=None):
    """1C63: a tiny check the open pages make every few seconds — has anything changed? (one delivery, or the list)"""
    with _conn() as c:
        if dl_id:
            row = c.execute('SELECT updated_at FROM bm_deliveries WHERE id=?', (str(dl_id),)).fetchone()
            if not row:
                raise KeyError('Delivery not found')
            return {'stamp': row[0]}
        row = c.execute('SELECT COUNT(*), MAX(updated_at) FROM bm_deliveries').fetchone()
    return {'stamp': '%s|%s' % (int(row[0] or 0), row[1] or '')}


def get(dl_id):
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_deliveries WHERE id=?', (str(dl_id),)).fetchone()
    if not row:
        raise KeyError('Delivery not found')
    return json.loads(row[0])


def get_public(dl_id):
    pub = _public(get(dl_id))
    if isinstance(pub.get('driverLink'), dict) and pub['driverLink'].get('active'):
        try:                                               # when the driver last opened it, and how much was sent
            with _conn() as c:
                row = c.execute('SELECT last_used_at, uses FROM bm_delivery_links WHERE link_id=? AND delivery_id=?', (pub['driverLink']['id'], pub['id'])).fetchone()
            if row:
                pub['driverLink'] = dict(pub['driverLink'], lastUsedAt=row[0], sent=int(row[1] or 0))
            with _conn() as c:
                dev = c.execute('SELECT info, bound_at FROM bm_delivery_link_devices WHERE link_id=?', (pub['driverLink']['id'],)).fetchone()
            pub['driverLink'] = dict(pub['driverLink'], phone=({'name': dev[0], 'since': dev[1]} if dev else None))
        except Exception:  # noqa: BLE001
            pass
    return pub


def save(data, actor):
    if not isinstance(data, dict):
        raise ValueError('Invalid delivery')
    dl_id = _clean(data.get('id'), 40)
    now, who = _now(), _who(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        fresh = '' if dl_id else once.new_id(data)
        row = c.execute('SELECT payload FROM bm_deliveries WHERE id=?', (dl_id or fresh,)).fetchone() if dl_id or fresh else None
        if row and fresh:   # 1D21: the same new form sent again (the answer of the first was lost): it goes on with the delivery it made
            made = json.loads(row[0])
            if not once.mine(made, actor):
                raise Conflict('This delivery was saved already as %s and changed since — open it from the list' % made.get('no'))
            dl_id, data = fresh, dict(data, id=fresh, updatedAt=made.get('updatedAt'))
        if dl_id and not row:
            raise KeyError('This delivery was deleted by someone else while you had it open. Copy what you need, then start a New delivery.')
        old = json.loads(row[0]) if row else None
        # 1C62: a save of notes only changes those notes — nothing else can be overwritten, so it does not wait for
        # the latest version (a photo may have arrived a second ago); the same note: the last one written counts
        notes_only = set(data) <= {'id', 'updatedAt', 'stepNotes'}
        if old and old.get('updatedAt') and data.get('updatedAt') and data['updatedAt'] != old['updatedAt'] and not notes_only and not once.mine(old, actor):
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
            d['id'] = fresh or str(uuid.uuid4())
            d['no'] = next_number(conn=c)
            d['createdAt'], d['createdBy'] = now, who
            if (actor or {}).get('id') is not None:
                d['createdById'] = actor['id']
            d.setdefault('photos', [])
            d.setdefault('date', datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat())   # 1C91: Malaysia's day
        d['updatedAt'], d['updatedBy'] = now, who
        once.stamp(d, actor)
        # 1C63: who wrote each time (Now, typed, or filled from a photo)
        tb = dict((old or {}).get('timesBy') or {})
        for k in TIMES:
            a, b = ((old or {}).get('times') or {}).get(k) or '', (d.get('times') or {}).get(k) or ''
            if a != b:
                if b:
                    tb[k] = {'by': who, 'at': now}
                    loc = _time_loc((data.get('timesLoc') or {}).get(k) if isinstance(data.get('timesLoc'), dict) else None)
                    if loc:
                        tb[k].update(loc)
                else:
                    tb.pop(k, None)
            elif b and isinstance(data.get('timesLoc'), dict) and isinstance(tb.get(k), dict):
                # 1C63: the place of a time already written (tried again, or picked: at the factory / at the site)
                loc = _time_loc(data['timesLoc'].get(k))
                if loc:
                    e = dict(tb[k]); e.pop('loc', None); e.pop('locNote', None); e.update(loc); e['how'] = tb[k].get('how') or loc['how']
                    e['locBy'], e['locAt'] = who, now
                    tb[k] = e
        d['timesBy'] = tb
        sb = {k: dict(v) for k, v in ((old or {}).get('stopTimesBy') or {}).items() if k in (d.get('stopTimes') or {})}
        for sid, cur in (d.get('stopTimes') or {}).items():
            was = ((old or {}).get('stopTimes') or {}).get(sid) or {}
            for kind in ('arrived', 'delivered'):
                a, b = was.get(kind) or '', cur.get(kind) or ''
                if a != b:
                    if b:
                        sb.setdefault(sid, {})[kind] = {'by': who, 'at': now}
                    else:
                        (sb.get(sid) or {}).pop(kind, None)
        d['stopTimesBy'] = sb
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
        if callable(what):                                 # 1D21: the words may need the change itself (which photo it was)
            what = what(d, result)
        if not d.get('statusSet'):
            d['status'] = _status_from(d)
        d['updatedAt'], d['updatedBy'] = now, who
        d['history'] = (d.get('history') or [])[-80:] + [{'at': now, 'by': who, 'what': what}]
        c.execute('UPDATE bm_deliveries SET status=?, payload=?, updated_at=? WHERE id=?',
                  (d['status'], json.dumps(d, ensure_ascii=False, separators=(',', ':')), now, d['id']))
        audit_actor.log_event(c, 'delivery', d['id'], what.split(' · ')[0].upper().replace(' ', '_')[:40], actor, detail={'no': d.get('no')})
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


def _step_name(d, photo):
    """' · Loaded & secured — front': which item of the list a photo belongs to (for the history)."""
    name = next((x.get('label') for x in steps_of(d) if x.get('key') == (photo or {}).get('step')), '')
    return ' · ' + name if name else ''


def add_photo(dl_id, blob, step, filename, taken_at, note, actor, via=None):
    """Keep one photo (or the signed DO / POD as a PDF) of a delivery step. The same file twice is kept once."""
    if isinstance(blob, (bytes, bytearray)) and len(blob) > MAX_FILE:
        raise ValueError('A photo or PDF must be under 8 MB')
    blob = bytes(blob) if isinstance(blob, (bytes, bytearray)) else b''
    kind = _sniff(blob)
    if not kind or len(blob) < 200:                        # 1D21: a text file or a broken photo is not "too big"
        raise ValueError('This file is not a photo or a PDF. Send a photo (JPG, PNG, WebP) or a PDF')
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
        if via:
            p['via'] = via                                 # sent through a driver link
        photos.append(p)
        # the times follow the photos when nobody typed them: the lorry's photo is its arrival, the signed POD its delivery
        t = d.setdefault('times', {})
        tb = d.setdefault('timesBy', {})
        local = _local(p['takenAt'])
        for keys, k in ((('arrival',), 'arrived'), (('front', 'back', 'left', 'right'), 'loaded'), (('unload',), 'siteArrived'), (('pod',), 'delivered')):
            if step in keys and not t.get(k):
                t[k] = local
                tb[k] = {'by': who, 'at': now, 'from': 'photo', **({'via': via} if via else {})}
        return p
    pub, photo = _change(dl_id, actor, go, lambda d, p: 'Photo added' + _step_name(d, p))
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
    pub, _ = _change(dl_id, actor, go, lambda d, p: 'Photo removed' + _step_name(d, p))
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
    try:
        res = ai_agent._post(body, 40)
    except ai_agent.AIUnavailable as exc:              # 1C99: used up, refused or busy — the photo is kept, the person types it
        print('Photo reading: ' + str(exc)[:200], flush=True)
        if auto:
            return {'delivery': get_public(dl_id), 'read': None, 'filled': [], 'skipped': True}
        raise ValueError('Claude is not available right now, so the photo was not read. It is kept — type the plate and the D/O number in.') from None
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
_REF_IDX = {'stamp': None, 'rows': []}


def ref_index():
    """1C67: the references of every delivery (number, DO numbers, plate, work order) — read again only when a delivery
    was added or changed (one tiny stamp query), not on every invoice scan (Supabase egress). 1C70: with its status,
    date and proof-of-delivery photo too — the Work Orders page shows each work order's lorry from here, not by reading
    every delivery again each time it opens."""
    st = stamp()['stamp']
    if _REF_IDX['stamp'] != st:
        with _conn() as c:
            raws = c.execute('SELECT payload FROM bm_deliveries ORDER BY updated_at DESC LIMIT 2000').fetchall()
        rows = []
        for (raw,) in raws:
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            L = d.get('links') or {}
            rows.append({'id': d.get('id'), 'no': d.get('no') or '', 'plate': (d.get('vehicle') or {}).get('plate') or '',
                         'doNos': [x for x in [L.get('doNo'), *[j.get('doNo') for j in d.get('jobs') or [] if isinstance(j, dict)]] if x],
                         'woNo': L.get('woNo') or '', 'woId': L.get('woId') or '',
                         'status': d.get('status') or 'Planned', 'date': d.get('date') or '',
                         'pod': any(isinstance(x, dict) and x.get('step') == 'pod' for x in d.get('photos') or []), 'photos': len(d.get('photos') or [])})
        _REF_IDX.update(stamp=st, rows=rows)
    return _REF_IDX['rows']


def find_for_refs(text, orders=()):
    """Deliveries whose DO number, plate or delivery number appears in the text of a fee line. 1D21: when none does and the
    work order of this invoice is known (`orders`), the deliveries made from that work order — marked `sameOrder`, the
    person decides which of them is the trip on the invoice."""
    def key(x):
        return re.sub(r'[^A-Z0-9]', '', str(x or '').upper())
    words = {re.sub(r'[^A-Z0-9]', '', w) for w in re.split(r'[\s,;/·]+', str(text or '').upper())}
    words = {w for w in words if len(w) >= 4}
    orders = {key(x) for x in orders or [] if key(x)}
    if not words and not orders:
        return []
    out = []
    hits = []
    for r in ref_index():
        keys = {re.sub(r'[^A-Z0-9]', '', str(x or '').upper()) for x in (r['plate'], r['no'], *r['doNos'])}   # 1C64: every job's DO
        keys.discard('')
        if keys & words:
            hits.append(r['id'])
    same_order = not hits and bool(orders)
    if same_order:
        hits = [r['id'] for r in ref_index() if key(r['woNo']) in orders and r['status'] != 'Cancelled']
    for dl_id in hits[:10]:
        try:
            d = get(dl_id)
        except KeyError:
            continue
        s = _summary(d)
        s['podPhotos'] = [{'id': p['id'], 'type': p['type'], 'name': p.get('name') or '', 'step': p['step']}
                          for p in d.get('photos') or [] if p.get('step') in ('pod', 'arrival', 'unload', 'docs') or str(p.get('step')).startswith('sp_')]
        names = {x['key']: x['label'] for x in steps_of(d)}
        s['stepNotes'] = {names.get(k, k): v.get('text') for k, v in (d.get('stepNotes') or {}).items() if isinstance(v, dict) and v.get('text')}
        if same_order:
            s['sameOrder'] = True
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
    nb = {}
    try:
        with _conn() as c:
            pre = _prefix(c)
            nb = {'numberPrefix': pre, 'nextNumber': next_number(conn=c, prefix=pre), 'defaultPrefix': DEFAULT_PREFIX}
    except Exception:  # noqa: BLE001
        nb = {'numberPrefix': DEFAULT_PREFIX, 'defaultPrefix': DEFAULT_PREFIX}
    return {**nb, 'steps': team or DEFAULT_STEPS, 'builtInSteps': DEFAULT_STEPS, 'teamSteps': team, 'stages': list(STAGES),
            'vehicleTypes': list(VEHICLE_TYPES), 'statuses': list(STATUSES)}


# ── 1C63: a driver link — one delivery, the photos and the times, nothing else ─────────────────────────────────────
# The office makes a link for the driver of a delivery and sends it (WhatsApp). The driver needs no account: the link
# opens a page with this delivery's number, date, route and plate, its photo list and its times — no prices, no DO /
# project / work order, no other delivery, no menu. The driver can take or attach photos (and remove only their own)
# and press Now for a time (with where it was pressed); a time the office wrote stays as it is. The link is a long
# random key of which only a fingerprint (SHA-256) is kept, so the database alone gives nobody a working link. It stops
# when the office stops it, when a new one is made, when its days run out, when the delivery is Closed or Cancelled,
# and (unless the office turned that off) two hours after the delivery is Delivered.
LINK_TABLE = ('CREATE TABLE IF NOT EXISTS bm_delivery_links (token_hash TEXT PRIMARY KEY, link_id TEXT NOT NULL, delivery_id TEXT NOT NULL, '
              'created_at TEXT NOT NULL, created_by TEXT NOT NULL, created_by_id TEXT, expires_at TEXT NOT NULL, auto_stop INTEGER NOT NULL, '
              'label TEXT, revoked_at TEXT, revoked_by TEXT, last_used_at TEXT, uses INTEGER NOT NULL)')
LINK_DAYS = (1, 3, 7, 14, 30, 60, 90)
SIGNIN_TRIES, SIGNIN_LOCK_MIN = 5, 15
LINK_GRACE_H = 2
LINK_MAX_WRITES = 400


class LinkStopped(Exception):
    """The driver link is no longer active."""


class LinkOtherPhone(Exception):
    """The driver link is in use on another phone (or this browser keeps no cookie)."""


class LinkNeedsSignIn(Exception):
    """1C63: the driver types their name and phone number once, on their phone, before the delivery opens."""


class LinkSignInLocked(Exception):
    """Too many wrong phone numbers in a row — wait a while (or the office makes a new link)."""


def _digits(phone):
    """A phone number to compare: digits only, without +60 / the leading 0 (012-345 6789 = +6012 345 6789)."""
    d = re.sub(r'\D', '', str(phone or ''))
    if d.startswith('60') and len(d) >= 10:
        d = d[2:]
    return d.lstrip('0')


# 1C63: a link works on one phone only — the first that opens it. Forwarded to anyone else it shows nothing. The
# phone is known by a random key in a cookie of its own (only its fingerprint is kept here); the office can let
# another phone open it (a new phone, another browser).
DEVICE_TABLE = ('CREATE TABLE IF NOT EXISTS bm_delivery_link_devices (link_id TEXT PRIMARY KEY, device_hash TEXT NOT NULL, '
                'info TEXT, bound_at TEXT NOT NULL)')


def _dhash(device):
    return hashlib.sha256(('bm-driver-device:' + str(device or '')).encode()).hexdigest()


def _phone_name(ua):
    ua = str(ua or '')
    os_ = ('iPhone' if 'iPhone' in ua else 'iPad' if 'iPad' in ua else 'Android phone' if 'Android' in ua else 'Windows PC' if 'Windows' in ua
           else 'Mac' if 'Macintosh' in ua else 'Device')
    br = ('Samsung Internet' if 'SamsungBrowser' in ua else 'Edge' if 'Edg/' in ua else 'Firefox' if ('Firefox' in ua or 'FxiOS' in ua)
          else 'Chrome' if ('Chrome' in ua or 'CriOS' in ua) else 'Safari' if 'Safari' in ua else 'browser')
    if 'WhatsApp' in ua or 'FBAN' in ua or 'Instagram' in ua:
        br = 'in-app browser'
    return os_ + ' · ' + br


def _bind(c, link_id, device, ua, need=False, check='', signin=None):
    """The first phone that opens the link keeps it; any other is refused.
    1C63: on a link that asks for it (need), the phone is kept only after the driver typed their name and phone number,
    and the number is the one the office has for the driver (check) — 5 wrong numbers wait 15 minutes."""
    if not device or not re.fullmatch(r'[A-Za-z0-9_-]{30,64}', str(device)):
        raise LinkOtherPhone('nocookie')
    h = _dhash(device)
    row = c.execute('SELECT device_hash FROM bm_delivery_link_devices WHERE link_id=?', (link_id,)).fetchone()
    if row:
        if row[0] != h:
            raise LinkOtherPhone('other')
        return False
    info = _phone_name(ua)
    if need:
        if signin is None:
            raise LinkNeedsSignIn('sign in')
        name, num = signin
        key = 'dlsign:' + link_id
        tr = c.execute('SELECT value FROM bm_app_settings WHERE key=?', (key,)).fetchone()
        tr = json.loads(tr[0]) if tr else {}
        since = _parse(tr.get('at')) if tr.get('at') else None
        now_dt = datetime.datetime.now(datetime.timezone.utc)
        if since and (now_dt - since).total_seconds() > SIGNIN_LOCK_MIN * 60:
            tr = {}
        if int(tr.get('n') or 0) >= SIGNIN_TRIES:
            raise LinkSignInLocked('locked')
        if check and num != check:
            tr = {'n': int(tr.get('n') or 0) + 1, 'at': tr.get('at') or _iso(now_dt)}
            c.execute('INSERT INTO bm_app_settings(key, value, updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, '
                      'updated_at=excluded.updated_at', (key, json.dumps(tr), _now()))
            c.commit()
            if tr['n'] >= SIGNIN_TRIES:
                raise LinkSignInLocked('locked')
            raise ValueError('This phone number is not the one BoilerMech has for this delivery. Check it and try again.')
        c.execute('DELETE FROM bm_app_settings WHERE key=?', (key,))
        info = name + ' · ' + info
    try:
        c.execute('INSERT INTO bm_delivery_link_devices(link_id, device_hash, info, bound_at) VALUES(?,?,?,?)', (link_id, h, info[:80], _now()))
        c.commit()
    except Exception:  # noqa: BLE001 — two first requests at once: the one that was kept decides
        try:
            c.rollback()
        except Exception:  # noqa: BLE001
            pass
        row = c.execute('SELECT device_hash FROM bm_delivery_link_devices WHERE link_id=?', (link_id,)).fetchone()
        if not row or row[0] != h:
            raise LinkOtherPhone('other')
    return True


def driver_link_release(dl_id, actor):
    """Let another phone open the driver link (the driver changed phone or browser)."""
    d0 = get(dl_id)
    link = d0.get('driverLink') or {}
    if not link.get('id') or not _link_live(link, d0):
        raise Conflict('There is no driver link on to release')
    with _conn() as c:
        c.execute('DELETE FROM bm_delivery_link_devices WHERE link_id=?', (link['id'],))
        c.commit()
    _change(dl_id, actor, lambda d, now, who: True, 'Driver link opened for another phone')
    return get_public(dl_id)


def _hash(tok):
    return hashlib.sha256(('bm-driver-link:' + str(tok or '')).encode()).hexdigest()


def _iso(dt):
    return dt.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'


def _parse(iso):
    try:
        return datetime.datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None


def _link_live(link, d, now=None):
    """Is this link still on? (stopped, expired, delivery closed / cancelled, two hours after Delivered)"""
    if not link or link.get('stoppedAt'):
        return False
    now = now or datetime.datetime.now(datetime.timezone.utc)
    exp = _parse(link.get('expiresAt'))
    if not exp or now >= exp:
        return False
    if (d.get('status') or '') in ('Closed', 'Cancelled'):
        return False
    if link.get('autoStop', True):
        dv = (d.get('times') or {}).get('delivered')
        if dv:
            try:
                t = datetime.datetime.strptime(dv, '%Y-%m-%dT%H:%M').replace(tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
            except ValueError:
                t = None
            # 1D21: two hours after it was SENT — a driver without signal sends the photos of the afternoon in the evening
            # (the signed DO says 14:00): the link used to stop at once and the photos still waiting on the phone were lost
            sent = _parse(((d.get('timesBy') or {}).get('delivered') or {}).get('at'))
            if t and sent and sent.tzinfo and sent > t:
                t = sent
            if t and now >= t + datetime.timedelta(hours=LINK_GRACE_H):
                return False
    return True


def driver_link_make(dl_id, actor, label='', days=7, auto_stop=True, phone=None):
    """A new link for the driver (any earlier one stops). The key is given back once; only its fingerprint is kept."""
    days = int(days) if str(days).isdigit() and int(days) in LINK_DAYS else 7
    if not (actor or {}).get('id'):
        raise PermissionError('Sign in to make a driver link')
    label = _clean(label, 60)
    tok = secrets.token_urlsafe(32)
    link_id = uuid.uuid4().hex[:10]
    now_dt = datetime.datetime.now(datetime.timezone.utc)
    d0 = get(dl_id)
    # 1C63: the driver types their name and this phone number to open the link (once, on their phone)
    phone = _clean(phone if phone is not None else ((d0.get('vehicle') or {}).get('phone') or ''), 30)
    if phone and not (7 <= len(_digits(phone)) <= 12 and re.fullmatch(r'[0-9+\-() ]{6,30}', phone)):
        raise ValueError("Type the driver's phone number (for example 012-345 6789)")
    info = {'id': link_id, 'by': _who(actor), 'at': _iso(now_dt), 'expiresAt': _iso(now_dt + datetime.timedelta(days=days)),
            'days': days, 'autoStop': bool(auto_stop), 'label': label, 'signIn': True, 'checkPhone': phone}

    if (d0.get('status') or '') in ('Closed', 'Cancelled'):
        raise Conflict('This delivery is %s — a driver link is not needed' % d0['status'].lower())
    who0 = _who(actor)
    with _conn() as c:
        c.execute('UPDATE bm_delivery_links SET revoked_at=?, revoked_by=? WHERE delivery_id=? AND revoked_at IS NULL', (info['at'], who0, d0['id']))
        c.execute('INSERT INTO bm_delivery_links(token_hash, link_id, delivery_id, created_at, created_by, created_by_id, expires_at, auto_stop, label, uses) '
                  'VALUES(?,?,?,?,?,?,?,?,?,0)', (_hash(tok), link_id, d0['id'], info['at'], who0, str(actor.get('id')), info['expiresAt'], 1 if auto_stop else 0, label))
        c.commit()

    def go(d, now, who):
        d['driverLink'] = dict(info)
        v = d.setdefault('vehicle', {})
        if phone and not v.get('phone'):
            v['phone'] = phone
        if label and not v.get('driver'):
            v['driver'] = label
        return info
    pub, info = _change(dl_id, actor, go, 'Driver link made' + (' for ' + label if label else ''))
    return {'token': tok, 'path': os.environ.get('BM_BASE_PATH', '') + '/driver/' + tok, 'link': pub.get('driverLink'), 'delivery': pub}


def driver_link_stop(dl_id, actor):
    d0 = get(dl_id)
    with _conn() as c:
        c.execute('UPDATE bm_delivery_links SET revoked_at=?, revoked_by=? WHERE delivery_id=? AND revoked_at IS NULL', (_now(), _who(actor), d0['id']))
        c.commit()

    def go(d, now, who):
        if isinstance(d.get('driverLink'), dict) and not d['driverLink'].get('stoppedAt'):
            d['driverLink'] = dict(d['driverLink'], stoppedAt=now, stoppedBy=who)
        return True
    pub, _ = _change(dl_id, actor, go, 'Driver link stopped')
    return pub


def driver_probe(tok):
    """Does this server open the link? (LinkStopped when not; nothing is counted, changed or bound to a phone)"""
    _link(tok, touch=False, preview=True)
    return True


def _link(tok, write=False, touch=True, device=None, ua='', preview=False, signin=None):
    """The link of a key, with its delivery — or LinkStopped (one plain message: nothing about why or what)."""
    if not isinstance(tok, str) or not re.fullmatch(r'[A-Za-z0-9_-]{30,64}', tok):
        raise LinkStopped('stopped')
    with _conn() as c:
        row = c.execute('SELECT link_id, delivery_id, created_by, created_by_id, expires_at, auto_stop, label, revoked_at, uses FROM bm_delivery_links '
                        'WHERE token_hash=?', (_hash(tok),)).fetchone()
        if not row or row[7]:
            raise LinkStopped('stopped')
        drow = c.execute('SELECT payload FROM bm_deliveries WHERE id=?', (row[1],)).fetchone()
        if not drow:
            raise LinkStopped('stopped')
        d = json.loads(drow[0])
        link = {'id': row[0], 'expiresAt': row[4], 'autoStop': bool(row[5]), 'label': row[6] or ''}
        if not _link_live(link, d):
            raise LinkStopped('stopped')
        if write and int(row[8] or 0) >= LINK_MAX_WRITES:
            raise LinkStopped('stopped')
        if not preview:
            dlk = d.get('driverLink') or {}
            mine_ = dlk.get('id') == row[0]
            _bind(c, row[0], device, ua, need=bool(mine_ and dlk.get('signIn')), check=_digits(dlk.get('checkPhone')) if mine_ else '', signin=signin)
        if touch:
            c.execute('UPDATE bm_delivery_links SET last_used_at=?, uses=uses+? WHERE token_hash=?', (_now(), 1 if write else 0, _hash(tok)))
            c.commit()
    actor = {'id': row[3], 'displayName': 'Driver' + (' ' + row[6] if row[6] else ''), 'username': 'driver-link:' + row[0], 'role': 'driver-link'}
    link['makerId'] = row[3]
    return link, d, actor


def driver_sign_in(tok, name, phone, device=None, ua=''):
    """1C63: the driver types their name and phone number; the phone is kept for the link (only that phone opens it)."""
    name = _clean(name, 40)
    if len(name) < 2:
        raise ValueError('Type your name')
    num = _digits(phone)
    if not 7 <= len(num) <= 12:
        raise ValueError('Type your phone number (for example 012-345 6789)')
    link, d, actor = _link(tok, device=device, ua=ua, signin=(name, num))
    try:   # the office page and the list show it at once (and the history keeps it)
        _change(d['id'], actor, lambda dd, now, who: None, 'Driver link opened by %s (%s)' % (name, _phone_name(ua)))
    except Exception:  # noqa: BLE001
        pass
    return driver_view(tok, device, ua)


def driver_view(tok, device=None, ua='', preview=False, touch=True):
    """What the driver sees: this delivery's number, date, route and plate, its photo list and its times — nothing else.
    touch=False: the page checking every few seconds for what the office changed (not counted as a use)."""
    link, d, _ = _link(tok, touch=touch, device=device, ua=ua, preview=preview)
    mine = lambda x: x.get('via') == link['id']
    tb = d.get('timesBy') or {}
    v = d.get('vehicle') or {}
    return {'no': d.get('no'), 'date': d.get('date') or '', 'status': d.get('status') or 'Planned', 'from': d.get('from') or '', 'to': d.get('to') or '',
            'plate': v.get('plate') or '', 'expiresAt': link['expiresAt'], 'autoStop': link['autoStop'], 'driver': link['label'],
            'steps': [{k: x.get(k) for k in ('key', 'label', 'hint', 'required', 'stage')} for x in steps_of(d)],
            'photos': [{'id': p['id'], 'step': p.get('step'), 'type': p.get('type'), 'takenAt': p.get('takenAt'), 'mine': mine(p)} for p in d.get('photos') or []],
            'times': {k: (d.get('times') or {}).get(k) or '' for k in TIMES},
            'timesBy': {k: {'mine': mine(tb[k]), 'how': tb[k].get('how') or tb[k].get('from') or '',
                            'place': bool((tb[k].get('loc') or {}).get('lat') is not None)} for k in TIMES if isinstance(tb.get(k), dict)},
            'stops': [{'id': x['id'], 'name': x.get('name') or '', 'times': {k: ((d.get('stopTimes') or {}).get(x['id']) or {}).get(k) or '' for k in ('arrived', 'delivered')},
                       'by': {k: {'mine': mine(e), 'place': bool((e.get('loc') or {}).get('lat') is not None)}
                              for k, e in ((d.get('stopTimesBy') or {}).get(x['id']) or {}).items() if isinstance(e, dict)}}
                      for x in d.get('stops') or []],
            # 1C64: the notes the driver wrote from this link (notes of an earlier driver's link are not shown)
            'notes': [{'id': n['id'], 'text': n.get('text') or '', 'at': n.get('at') or '', 'cid': n.get('cid') or ''}
                      for n in d.get('driverNotes') or [] if isinstance(n, dict) and mine(n)],
            'checklist': checklist(d), 'stamp': d.get('updatedAt') or '', 'preview': bool(preview), 'phone': _link_phone(link['id']) if preview else None}


def _link_phone(link_id):
    """Office preview only: which phone the driver opened the link on (None = not opened yet)."""
    try:
        with _conn() as c:
            dev = c.execute('SELECT info, bound_at FROM bm_delivery_link_devices WHERE link_id=?', (link_id,)).fetchone()
        return {'name': dev[0], 'since': dev[1]} if dev else None
    except Exception:  # noqa: BLE001
        return None


def driver_photo(tok, blob, step, filename, taken, base_url='', device=None, ua=''):
    link, d, actor = _link(tok, write=True, device=device, ua=ua)
    r = add_photo(d['id'], blob, step, filename, taken, '', actor, via=link['id'])
    _tell(r['delivery'], link, actor, None, base_url)
    return {'photo': {'id': r['photo']['id'], 'step': r['photo']['step'], 'type': r['photo']['type'], 'takenAt': r['photo'].get('takenAt'), 'mine': True}}


def driver_photo_bytes(tok, photo_id, thumb=False, device=None, ua='', preview=False):
    _, d, _ = _link(tok, touch=False, device=device, ua=ua, preview=preview)
    return photo_bytes(d['id'], photo_id, thumb=thumb)


def driver_remove(tok, photo_id, device=None, ua=''):
    link, d, actor = _link(tok, write=True, device=device, ua=ua)
    p = next((x for x in d.get('photos') or [] if x.get('id') == photo_id), None)
    if not p or p.get('via') != link['id']:
        raise PermissionError('Only a photo sent from this link can be removed here')
    remove_photo(d['id'], photo_id, actor)
    return {'ok': True}


NOTE_MAX = 1000
NOTES_MAX = 60


def driver_note(tok, text, cid='', base_url='', device=None, ua=''):
    """1C64: a note the driver writes (a delay, a road closed, damage, who signed). cid: the phone's own id for the note,
    so a note sent again after no signal is kept once."""
    link, d, actor = _link(tok, write=True, device=device, ua=ua)
    text = re.sub(r'[ \t]+', ' ', str(text or '').replace('\r', '')).strip()
    text = re.sub(r'\n{3,}', '\n\n', text)
    if not text:
        raise ValueError('Type the note first')
    if len(text) > NOTE_MAX:
        raise ValueError('A note is at most %d characters — split it in two' % NOTE_MAX)
    cid = str(cid or '')[:40] if re.fullmatch(r'[A-Za-z0-9_-]{6,40}', str(cid or '')) else ''
    if cid and any(isinstance(n, dict) and n.get('cid') == cid and n.get('via') == link['id'] for n in d.get('driverNotes') or []):
        return driver_view(tok, device, ua)                       # already here (sent again after no signal)

    def go(dd, now, who):
        notes = [n for n in dd.get('driverNotes') or [] if isinstance(n, dict)]
        if sum(1 for n in notes if n.get('via') == link['id']) >= NOTES_MAX:
            raise ValueError('Too many notes on this delivery — call BoilerMech')
        n = {'id': uuid.uuid4().hex[:12], 'text': text, 'at': now, 'by': who, 'via': link['id'], 'cid': cid}
        dd['driverNotes'] = notes + [n]
        return n
    pub, n = _change(d['id'], actor, go, 'Driver note')
    _tell(pub, link, actor, 'note:' + n['id'], base_url)
    return driver_view(tok, device, ua)


def driver_note_remove(tok, note_id, device=None, ua=''):
    """The driver takes back a note sent from this link (the history keeps that it was written)."""
    link, d, actor = _link(tok, write=True, device=device, ua=ua)
    if not any(isinstance(n, dict) and n.get('id') == note_id and n.get('via') == link['id'] for n in d.get('driverNotes') or []):
        raise PermissionError('Only a note written from this link can be removed here')

    def go(dd, now, who):
        dd['driverNotes'] = [n for n in dd.get('driverNotes') or [] if not (isinstance(n, dict) and n.get('id') == note_id)]
    _change(d['id'], actor, go, 'Driver note removed')
    return driver_view(tok, device, ua)


def _was(old, val=''):
    """1D21: the history keeps the time itself, and the one it replaced."""
    def show(t):
        try:
            return datetime.datetime.strptime(str(t)[:16], '%Y-%m-%dT%H:%M').strftime('%d %b %Y, %H:%M')
        except ValueError:
            return str(t or '')
    return (' ' + show(val) if val else '') + (' (was %s)' % show(old) if old and old != val else '')


def _driver_time_off(tok, link, d, actor, key, device, ua):
    """1D21: Now pressed by mistake (the wrong line): the driver takes his own time off again. Never a time of the office."""
    m = re.fullmatch(r'stop:([a-z0-9]{6,16}):(arrived|delivered)', str(key or ''))
    if not m and key not in TIMES:
        raise ValueError('Unknown time')

    def places(dd):
        if m:
            return ((dd.get('stopTimes') or {}).get(m.group(1)) or {}, (dd.get('stopTimesBy') or {}).get(m.group(1)) or {}, m.group(2))
        return dd.get('times') or {}, dd.get('timesBy') or {}, key
    t, by, k = places(d)
    if not t.get(k):
        return driver_view(tok, device, ua)
    if (by.get(k) or {}).get('via') != link['id']:
        raise PermissionError('The office has filled this time already')

    def go(dd, now, who):
        t2, by2, k2 = places(dd)
        t2.pop(k2, None)
        by2.pop(k2, None)
    word = _stop_word(d, key) or TIME_WORDS.get(key, key)
    _change(d['id'], actor, go, 'Time taken off from the driver link · ' + word + _was(t.get(k)))
    return driver_view(tok, device, ua)


def driver_time(tok, key, value, loc, base_url='', device=None, ua='', off=False):
    """A time pressed (or picked) by the driver. A time the office wrote is not changed from the link."""
    link, d, actor = _link(tok, write=True, device=device, ua=ua)
    if off:
        return _driver_time_off(tok, link, d, actor, str(key or ''), device, ua)
    m = re.fullmatch(r'stop:([a-z0-9]{6,16}):(arrived|delivered)', str(key or ''))
    if m:
        return _driver_stop_time(tok, link, d, actor, m.group(1), m.group(2), value, loc, base_url, device, ua)
    if key not in TIMES:
        raise ValueError('Unknown time')
    val = _time(value)
    if not val:
        raise ValueError('Pick a date and a time')
    old = (d.get('timesBy') or {}).get(key) or {}
    if (d.get('times') or {}).get(key) and old.get('via') != link['id']:
        raise PermissionError('The office has filled this time already')

    def go(dd, now, who):
        dd.setdefault('times', {})[key] = val
        e = {'by': who, 'at': now, 'how': 'now', 'via': link['id']}
        l = _time_loc(loc)
        if l:
            e.update(l)
        dd.setdefault('timesBy', {})[key] = e
        return e
    pub, _ = _change(d['id'], actor, go, 'Time from the driver link · ' + TIME_WORDS.get(key, key) + _was((d.get('times') or {}).get(key), val))
    _tell(pub, link, actor, key, base_url)
    return driver_view(tok, device, ua)


def _driver_stop_time(tok, link, d, actor, sid, kind, value, loc, base_url, device, ua):
    """1C64: arrived at / unloaded at a drop on the way."""
    stop = next((x for x in d.get('stops') or [] if x['id'] == sid), None)
    if not stop:
        raise ValueError('That drop is no longer on this delivery — reload the page')
    val = _time(value)
    if not val:
        raise ValueError('Pick a date and a time')
    old = ((d.get('stopTimesBy') or {}).get(sid) or {}).get(kind) or {}
    if ((d.get('stopTimes') or {}).get(sid) or {}).get(kind) and old.get('via') != link['id']:
        raise PermissionError('The office has filled this time already')

    def go(dd, now, who):
        if not any(x['id'] == sid for x in dd.get('stops') or []):
            raise ValueError('That drop is no longer on this delivery — reload the page')
        dd.setdefault('stopTimes', {}).setdefault(sid, {})[kind] = val
        e = {'by': who, 'at': now, 'how': 'now', 'via': link['id']}
        l = _time_loc(loc)
        if l:
            e.update(l)
        dd.setdefault('stopTimesBy', {}).setdefault(sid, {})[kind] = e
        return e
    was = ((d.get('stopTimes') or {}).get(sid) or {}).get(kind)
    pub, _ = _change(d['id'], actor, go, 'Time from the driver link · ' + (_stop_word(d, 'stop:%s:%s' % (sid, kind)) or '') + _was(was, val))
    _tell(pub, link, actor, 'stop:%s:%s' % (sid, kind), base_url)
    return driver_view(tok, device, ua)


def _stop_word(d, key):
    """'arrived at drop 1 (EXAMPLE TOWN)' for a time key of a drop on the way."""
    m = re.fullmatch(r'stop:([a-z0-9]{6,16}):(arrived|delivered)', str(key or ''))
    if not m:
        return None
    stops = d.get('stops') or []
    i = next((n for n, x in enumerate(stops) if x['id'] == m.group(1)), None)
    name = 'drop %d (%s)' % (i + 1, stops[i].get('name') or '') if i is not None else 'a drop'
    return ('arrived at ' if m.group(2) == 'arrived' else 'unloaded at ') + name


# ── 1C63: the office hears what the driver sends — a time at once, photos at most every ten minutes (one e-mail
# listing them) — in the bell and by e-mail, to who made the driver link and who made the delivery
TIME_WORDS = {'arrived': 'arrived at the factory', 'loaded': 'loaded and secured the lorry', 'departed': 'left the factory',
              'siteArrived': 'arrived at the site', 'delivered': 'unloaded / delivered'}
PHOTO_MAIL_MIN = 10


def _tell(d, link, actor, key, base_url=''):
    try:
        import workflow_notify
        now_dt = datetime.datetime.now(datetime.timezone.utc)
        skey = 'dlmail:' + d['id']
        with _conn() as c:
            row = c.execute('SELECT value FROM bm_app_settings WHERE key=?', (skey,)).fetchone()
        last = _parse(json.loads(row[0]).get('at')) if row else None
        fresh = [p for p in d.get('photos') or [] if p.get('via') == link['id'] and (not last or (_parse(p.get('at')) or now_dt) > last)]
        if key is None and last and now_dt - last < datetime.timedelta(minutes=PHOTO_MAIL_MIN):
            return                                         # photos: the next e-mail lists these too
        if key is None and not fresh:
            return
        names = {x['key']: x['label'] for x in steps_of(d)}
        counts = {}
        for p in fresh:
            counts[names.get(p.get('step'), p.get('step'))] = counts.get(names.get(p.get('step'), p.get('step')), 0) + 1
        who = actor.get('displayName') or 'The driver'
        route = ' → '.join(x for x in (d.get('from'), d.get('to')) if x)
        lines = []
        if key and key.startswith('note:'):                # 1C64: a note from the driver
            n = next((x for x in d.get('driverNotes') or [] if isinstance(x, dict) and x.get('id') == key[5:]), {})
            title = '%s · %s wrote a note' % (d.get('no'), who)
            lines.append('%s wrote: “%s”' % (who, (n.get('text') or '')[:600]))
        elif key:
            word = _stop_word(d, key)
            if word:                                       # 1C64: a drop on the way
                sid, kind = key.split(':')[1:]
                e = ((d.get('stopTimesBy') or {}).get(sid) or {}).get(kind) or {}
                when = (((d.get('stopTimes') or {}).get(sid) or {}).get(kind) or '').replace('T', ' ')
            else:
                word = TIME_WORDS.get(key, key)
                e = (d.get('timesBy') or {}).get(key) or {}
                when = (d.get('times') or {}).get(key, '').replace('T', ' ')
            place = ''
            if (e.get('loc') or {}).get('lat') is not None:
                place = ' · place: https://www.google.com/maps?q=%s,%s' % (e['loc']['lat'], e['loc']['lon'])
            elif e.get('locNote'):
                place = ' · ' + e['locNote']
            title = '%s · %s %s' % (d.get('no'), who, word)
            lines.append('%s %s at %s%s.' % (who, word, when, place))
        else:
            title = '%s · %s sent %d photo%s' % (d.get('no'), who, len(fresh), '' if len(fresh) == 1 else 's')
        if counts:
            lines.append('Photos from the driver: ' + ', '.join('%s (%d)' % (k, v) for k, v in counts.items()) + '.')
        ck = checklist(d)
        lines.append('Status: %s · photos needed: %d of %d.' % (d.get('status'), ck['done'], ck['total']))
        if route:
            lines.append('Route: ' + route)
        if d.get('vehicle', {}).get('plate'):
            lines.append('Lorry: ' + d['vehicle']['plate'])
        people = [x for x in (link.get('makerId'), d.get('createdById')) if x not in (None, '')]
        workflow_notify.delivery_event(d['id'], people, title, '\n'.join(lines), base_url, stage='driver-' + ('note' if (key or '').startswith('note:') else key or 'photos'))
        with _conn() as c:
            c.execute('INSERT INTO bm_app_settings(key, value, updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at',
                      (skey, json.dumps({'at': _iso(now_dt)}), _now()))
            c.commit()
    except Exception:  # noqa: BLE001 — a notice must never stop the driver's photo or time
        pass
