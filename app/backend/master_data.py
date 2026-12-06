"""1C52 · Master list of projects and From → To routes.

Only a system administrator adds or changes them; everybody else picks from them (Request, quote records). Nothing is
deleted: a project or route no longer used is archived and can be restored, so older requests and quotations that
name it still read correctly.

Project: {projectNo, name, customer, notes}. Route: {from, to, notes} — the same From → To once (in either case).
An administrator can start the lists from the values already used in requests and quotations (suggestions()).
"""
import datetime
import json
import re
import uuid

import audit_actor
import db_backend as db
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TABLE = '''CREATE TABLE IF NOT EXISTS bm_master_data (id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL)'''
KINDS = ('project', 'route')
_READY = set()


class Conflict(ValueError):
    pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _clean(v, n=200):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:n]


def _key(v):
    return re.sub(r'[^A-Z0-9]', '', str(v or '').upper())


def _conn():
    c = db.connect(DB, timeout=20)
    if str(DB) not in _READY:
        c.execute(TABLE)
        c.commit()
        _READY.add(str(DB))
    return c


def _admin(actor):
    if (actor or {}).get('role') != 'admin':
        raise PermissionError('Only a system administrator can add or change projects and routes in the master list')


def _all(c):
    out = []
    for i, kind, p, created, updated in c.execute('SELECT id,kind,payload,created_at,updated_at FROM bm_master_data').fetchall():
        x = json.loads(p)
        x.update({'id': i, 'kind': kind, 'createdAt': x.get('createdAt') or created, 'updatedAt': updated})
        out.append(x)
    return out


def _label(x):
    return f"{x.get('from')} → {x.get('to')}" if x.get('kind') == 'route' else ' · '.join(v for v in (x.get('projectNo'), x.get('name')) if v)


def listing(include_archived=False):
    """{'projects': [...], 'routes': [...]} sorted for pickers; archived ones only when asked (administrators)."""
    with _conn() as c:
        rows = _all(c)
    keep = [x for x in rows if include_archived or x.get('active', True)]
    for x in keep:
        x['label'] = _label(x)
    projects = sorted((x for x in keep if x['kind'] == 'project'), key=lambda x: (not x.get('active', True), str(x.get('projectNo') or '')))
    routes = sorted((x for x in keep if x['kind'] == 'route'), key=lambda x: (not x.get('active', True), str(x.get('from') or '').lower(), str(x.get('to') or '').lower()))
    return {'projects': projects, 'routes': routes}


def get(item_id):
    with _conn() as c:
        row = c.execute('SELECT id,kind,payload,created_at,updated_at FROM bm_master_data WHERE id=?', (item_id,)).fetchone()
    if not row:
        return None
    x = json.loads(row[2])
    x.update({'id': row[0], 'kind': row[1], 'updatedAt': row[4]})
    x['label'] = _label(x)
    return x


def find_route(item_id):
    x = get(item_id) if item_id else None
    return x if x and x.get('kind') == 'route' else None


def has(kind):
    """Is there at least one active item of this kind (then pickers must use the list)?"""
    return any(x.get('active', True) for x in listing()['projects' if kind == 'project' else 'routes'])


def project_known(project_no, master=None):
    """Is this project in the master list (active)? master: a listing() already read."""
    k = _key(project_no)
    return bool(k) and any(_key(x.get('projectNo')) == k for x in (master or listing())['projects'])


def route_for(origin, dest, master=None):
    """The active master route with this From and To (any case/spacing), or None. master: a listing() already read."""
    a, b = _key(origin), _key(dest)
    return next((x for x in (master or listing())['routes'] if _key(x.get('from')) == a and _key(x.get('to')) == b), None)


def _check(kind, data):
    if kind == 'project':
        no = _clean(data.get('projectNo'), 40).upper()
        if not no:
            raise ValueError('A project needs its project number')
        return {'projectNo': no, 'name': _clean(data.get('name'), 160), 'customer': _clean(data.get('customer'), 160), 'notes': _clean(data.get('notes'), 500)}
    a, b = _clean(data.get('from'), 200), _clean(data.get('to'), 200)
    if not a or not b:
        raise ValueError('A route needs both From and To')
    if _key(a) == _key(b):
        raise ValueError('From and To are the same place')
    out = {'from': a, 'to': b, 'notes': _clean(data.get('notes'), 500)}
    for side in ('fromGeo', 'toGeo'):
        g = data.get(side)
        if isinstance(g, dict):
            try:
                lat, lon = float(g.get('lat')), float(g.get('lon'))
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    out[side] = {'lat': round(lat, 6), 'lon': round(lon, 6), 'name': _clean(g.get('name'), 200),
                                 **{k: _clean(g.get(k), 120) for k in ('area', 'kind') if _clean(g.get(k), 120)}}
            except (TypeError, ValueError):
                pass
    try:
        km = float(data.get('distanceKm')) if data.get('distanceKm') not in (None, '') else None
        if km is not None and 0 < km < 20000:
            out['distanceKm'] = round(km, 1)
    except (TypeError, ValueError):
        pass
    return out


def save(kind, data, actor):
    """Adds or changes one project or route (administrators only)."""
    _admin(actor)
    if kind not in KINDS:
        raise ValueError('Unknown master list')
    if not isinstance(data, dict):
        raise ValueError('Invalid item')
    item = _check(kind, data)
    item_id = _clean(data.get('id'), 40)
    now, who = _now(), audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # one writer at a time (numbering, duplicates)
        rows = _all(c)
        same = (lambda x: _key(x.get('projectNo')) == _key(item['projectNo'])) if kind == 'project' else \
               (lambda x: _key(x.get('from')) == _key(item['from']) and _key(x.get('to')) == _key(item['to']))
        dup = next((x for x in rows if x['kind'] == kind and x['id'] != item_id and same(x)), None)
        if dup:
            raise Conflict(('Project ' + dup['projectNo'] if kind == 'project' else 'The route ' + _label(dup)) + ' is already in the master list'
                           + ('' if dup.get('active', True) else ' (archived — restore it instead)'))
        old = next((x for x in rows if x['id'] == item_id), None) if item_id else None
        if item_id and not old:
            raise KeyError('Item not found')
        rec = {**(old or {}), **item, 'active': (old or {}).get('active', True), 'updatedBy': who}
        for k in ('id', 'kind', 'label', 'updatedAt'):
            rec.pop(k, None)
        if not old:
            item_id = str(uuid.uuid4())
            rec.update({'createdAt': now, 'createdBy': who})
            c.execute('INSERT INTO bm_master_data(id,kind,payload,created_at,updated_at) VALUES(?,?,?,?,?)', (item_id, kind, json.dumps(rec, ensure_ascii=False), now, now))
        else:
            c.execute('UPDATE bm_master_data SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, item_id))
        audit_actor.log_event(c, 'master_' + kind, item_id, 'UPDATE' if old else 'CREATE', actor, before=old, after=rec, detail={'label': _label({**rec, 'kind': kind})})
        c.commit()
    return get(item_id)


def set_active(item_id, active, actor):
    """Archives (False) or restores (True) a project or route — administrators only; nothing is deleted."""
    _admin(actor)
    now, who = _now(), audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # one writer at a time (numbering, duplicates)
        row = c.execute('SELECT payload,kind FROM bm_master_data WHERE id=?', (item_id,)).fetchone()
        if not row:
            raise KeyError('Item not found')
        rec = json.loads(row[0])
        rec['active'] = bool(active)
        rec['updatedBy'] = who
        c.execute('UPDATE bm_master_data SET payload=?,updated_at=? WHERE id=?', (json.dumps(rec, ensure_ascii=False), now, item_id))
        audit_actor.log_event(c, 'master_' + row[1], item_id, 'RESTORE' if active else 'ARCHIVE', actor, detail={'label': _label({**rec, 'kind': row[1]})})
        c.commit()
    return get(item_id)


def suggestions(trips=(), quotations=()):
    """Projects and routes already written in requests and quotations that are not in the master list yet, the most
    used first: {'projects': [{projectNo, customer, uses}], 'routes': [{from, to, uses}]}."""
    have = listing(include_archived=True)
    known_p = {_key(x.get('projectNo')) for x in have['projects']}
    known_r = {(_key(x.get('from')), _key(x.get('to'))) for x in have['routes']}
    projects, routes = {}, {}
    for src in list(trips or []) + list(quotations or []):
        if not isinstance(src, dict):
            continue
        meta = src.get('meta') if isinstance(src.get('meta'), dict) else src
        no = _clean(meta.get('project'), 40).upper()
        if no and _key(no) not in known_p and len(_key(no)) >= 3:
            p = projects.setdefault(_key(no), {'projectNo': no, 'customer': _clean(meta.get('customer'), 160), 'uses': 0})
            p['uses'] += 1
            if not p['customer']:
                p['customer'] = _clean(meta.get('customer'), 160)
        a, b = _clean(meta.get('origin'), 200), _clean(meta.get('destination'), 200)
        if a and b and _key(a) != _key(b) and (_key(a), _key(b)) not in known_r:
            r = routes.setdefault((_key(a), _key(b)), {'from': a, 'to': b, 'uses': 0})
            r['uses'] += 1
    return {'projects': sorted(projects.values(), key=lambda x: (-x['uses'], x['projectNo']))[:300],
            'routes': sorted(routes.values(), key=lambda x: (-x['uses'], x['from'].lower(), x['to'].lower()))[:300]}


def import_items(items, actor):
    """Adds the suggested projects and routes an administrator ticked: [{kind, ...}]. Returns how many were added."""
    _admin(actor)
    added, skipped = 0, []
    for it in (items or [])[:300]:
        if not isinstance(it, dict) or it.get('kind') not in KINDS:
            continue
        try:
            save(it['kind'], {k: v for k, v in it.items() if k not in ('id', 'kind', 'uses')}, actor)
            added += 1
        except (Conflict, ValueError) as exc:
            skipped.append(str(exc)[:120])
    return {'added': added, 'skipped': skipped[:20]}
