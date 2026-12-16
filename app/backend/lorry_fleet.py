"""1C82 · the company's lorry types, as their plates say — used by the Packing List load plan (packing_lorry.js).

One list for everybody, kept in the database (table bm_lorry_fleet, one row). Each type:
  rigid lorry             name, deck L / W, load height, deck height, BDM (gross), BTM (unladen), how much of the unladen
                          weight is on the front axle, its axles (BG1, BG2 …: limit in kg, where it is in metres from
                          the front of the deck — the steering axle is ahead of the deck, so negative)
  prime mover + trailer   the trailer's BDM / BTM, king pin and axles; the prime mover's BGK (gross for the combination),
                          BK (unladen), wheelbase, fifth wheel, steering axle and drive axle(s)
  and whether it is used, how many there are (blank: as many as needed) and the rate per trip (blank: not known).
Every figure is checked for range; nothing else is stored. Until it is saved, the typical types of packing_lorry.js are
used (the plate of the real lorry decides).
"""
import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import db_backend as db
import audit_actor

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
MAX_TYPES = 24
_ready = False
_lock = threading.Lock()


class FleetError(ValueError):
    pass


def _connect():
    global _ready
    cx = db.connect(DB, timeout=15)
    if not _ready:
        with _lock:
            if not _ready:
                cx.execute('CREATE TABLE IF NOT EXISTS bm_lorry_fleet (id TEXT PRIMARY KEY, payload TEXT NOT NULL DEFAULT \'[]\', '
                           'saved_at TEXT NOT NULL DEFAULT \'\', saved_by TEXT NOT NULL DEFAULT \'\')')
                cx.commit()
                _ready = True
    return cx


def _s(v, n):
    if isinstance(v, (dict, list, tuple, set)) or v is None:
        return ''
    return ' '.join(str(v).split())[:n]


def _n(v, what, lo, hi, required=True, allow_neg=False):
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise FleetError('%s is missing' % what)
        return None
    if isinstance(v, bool):
        raise FleetError('%s: not a number' % what)
    try:
        x = float(str(v).replace(',', ''))
    except ValueError:
        raise FleetError('%s: "%s" is not a number' % (what, _s(v, 12))) from None
    if x != x or not lo <= x <= hi:
        raise FleetError('%s: %s is out of range (%s to %s)' % (what, _s(v, 12), lo, hi))
    return round(x, 3)


def _axles(lst, who, need, lo_x, hi_x):
    out = []
    for k, a in enumerate((lst if isinstance(lst, list) else [])[:6]):
        if not isinstance(a, dict):
            continue
        name = _s(a.get('name'), 12) or 'BG%d' % (k + 1)
        out.append({'name': name, 'limit': _n(a.get('limit'), '%s %s limit (kg)' % (who, name), 500, 40000),
                    'x': _n(a.get('x'), '%s %s position (m)' % (who, name), lo_x, hi_x)})
    if len(out) < need:
        raise FleetError('%s: give at least %d axle%s with its limit and position' % (who, need, '' if need == 1 else 's'))
    return sorted(out, key=lambda a: a['x'])


def clean_type(t):
    if not isinstance(t, dict):
        raise FleetError('A lorry type could not be read')
    name = _s(t.get('name'), 60)
    if len(name) < 2:
        raise FleetError('Give the lorry type a name (e.g. 40ft trailer)')
    kind = 'semi' if t.get('kind') == 'semi' else 'rigid'
    tid = _s(t.get('id'), 24)
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,24}', tid or ''):
        tid = uuid.uuid4().hex[:10]
    who = name
    out = {'id': tid, 'name': name, 'kind': kind, 'on': t.get('on') is not False, 'low': bool(t.get('low')),
           'count': None if t.get('count') in (None, '') else int(_n(t.get('count'), who + ': how many', 0, 999)),
           'rate': _n(t.get('rate'), who + ': rate per trip (RM)', 0, 1e6, required=False),
           'deckL': _n(t.get('deckL'), who + ': deck length (m)', 1.5, 30), 'deckW': _n(t.get('deckW'), who + ': deck width (m)', 1, 4),
           'maxH': _n(t.get('maxH'), who + ': load height (m)', .3, 5), 'deckY': _n(t.get('deckY'), who + ': deck height (m)', .2, 2.5, required=False) or 1.2,
           'gross': _n(t.get('gross'), who + ': BDM / gross (kg)', 1000, 200000), 'tare': _n(t.get('tare'), who + ': BTM / unladen (kg)', 300, 100000)}
    # 1C82: a fence along the sides (0 = none) and how far a stack may rise above it
    out['fenceH'] = _n(t.get('fenceH'), who + ': fence height (m)', 0, 3.5, required=False) or 0
    out['overFence'] = _n(t.get('overFence'), who + ': above the fence (m)', 0, 3, required=False)
    if out['overFence'] is None:
        out['overFence'] = .5
    # 1C82: a special trailer (extendable, low loader: brought in for what no other type carries), how wide a load it may
    # take with a permit, and how its trip compares with a 40ft trailer (1) when it has no rate
    out['special'] = bool(t.get('special'))
    # 0 (or nothing) means none: the page sends 0 for a type without a permit width or a cost index
    out['permitW'] = _n(t.get('permitW') or None, who + ': width with a permit (m)', 1, 6, required=False) or 0
    out['cost'] = _n(t.get('cost') or None, who + ': trip compared with a 40ft trailer', .05, 20, required=False) or 0
    if out['fenceH'] and out['fenceH'] > out['maxH'] + .001:
        raise FleetError(who + ': the fence is higher than the load height')
    if out['gross'] <= out['tare']:
        raise FleetError(who + ': BDM (gross) must be more than BTM (unladen)')
    if kind == 'rigid':
        out['tareFront'] = _n(t.get('tareFront'), who + ': share of the unladen weight on the front axle', .05, .95, required=False) or .45
        out['axles'] = _axles(t.get('axles'), who, 2, -4, 30)
        if out['axles'][-1]['x'] - out['axles'][0]['x'] < .5:
            raise FleetError(who + ': the rear axle must be behind the front axle')
    else:
        out['kingpin'] = _n(t.get('kingpin'), who + ': king pin (m from the front of the deck)', 0, 5, required=False) or .9
        out['tareAt'] = .5
        out['axles'] = _axles(t.get('axles'), who + ' trailer', 1, 0, 30)
        tr = t.get('tractor') if isinstance(t.get('tractor'), dict) else {}
        front = tr.get('front') if isinstance(tr.get('front'), dict) else {}
        drive = []
        for k, a in enumerate((tr.get('drive') if isinstance(tr.get('drive'), list) else [])[:3]):
            if isinstance(a, dict):
                drive.append({'name': _s(a.get('name'), 12) or 'BG%d' % (k + 2), 'limit': _n(a.get('limit'), who + ' prime mover drive axle (kg)', 500, 40000)})
        if not drive:
            raise FleetError(who + ': give the prime mover drive axle limit (BG2)')
        out['tractor'] = {'gross': _n(tr.get('gross'), who + ': prime mover BGK (kg)', 1000, 200000, required=False),
                          'tare': _n(tr.get('tare'), who + ': prime mover BK / unladen (kg)', 1000, 40000),
                          'tareFront': _n(tr.get('tareFront'), who + ': share of the prime mover on its front axle', .05, .95, required=False) or .6,
                          'wb': _n(tr.get('wb'), who + ': prime mover wheelbase (m)', 1.5, 8),
                          'fifth': _n(tr.get('fifth'), who + ': fifth wheel from the front axle (m)', .5, 8),
                          'front': {'name': _s(front.get('name'), 12) or 'BG1', 'limit': _n(front.get('limit'), who + ': prime mover front axle (kg)', 500, 20000)},
                          'drive': drive}
        if out['tractor']['fifth'] > out['tractor']['wb'] + .5:
            raise FleetError(who + ': the fifth wheel cannot be far behind the drive axle')
        if out['axles'][0]['x'] <= out['kingpin'] + .5:
            raise FleetError(who + ': the trailer axles must be behind the king pin')
    for a in out['axles']:
        if a['x'] > out['deckL'] + 2:
            raise FleetError('%s: axle %s is %.2f m behind the front — longer than the deck' % (who, a['name'], a['x']))
    return out


def get():
    cx = _connect()
    try:
        row = cx.execute('SELECT payload, saved_at, saved_by FROM bm_lorry_fleet WHERE id=?', ('fleet',)).fetchone()
    finally:
        cx.close()
    if not row:
        return {'fleet': None, 'savedAt': '', 'savedBy': ''}
    try:
        fleet = json.loads(row[0] or '[]')
    except ValueError:
        fleet = None
    return {'fleet': fleet if isinstance(fleet, list) else None, 'savedAt': row[1] or '', 'savedBy': row[2] or ''}


def save(fleet, actor=None):
    if not isinstance(fleet, list) or not fleet:
        raise FleetError('Keep at least one lorry type')
    if len(fleet) > MAX_TYPES:
        raise FleetError('At most %d lorry types' % MAX_TYPES)
    out, ids, names = [], set(), set()
    for t in fleet:
        c = clean_type(t)
        while c['id'] in ids:
            c['id'] = uuid.uuid4().hex[:10]
        if c['name'].lower() in names:
            raise FleetError('Two lorry types are called "%s"' % c['name'])
        ids.add(c['id'])
        names.add(c['name'].lower())
        out.append(c)
    try:
        who = audit_actor.actor_name(actor) if actor else ''
    except Exception:
        who = ''
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    cx = _connect()
    try:
        cx.execute('INSERT INTO bm_lorry_fleet (id, payload, saved_at, saved_by) VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET '
                   'payload=excluded.payload, saved_at=excluded.saved_at, saved_by=excluded.saved_by',
                   ('fleet', json.dumps(out, ensure_ascii=False, separators=(',', ':')), now, who[:80]))
        try:
            audit_actor.log_event(cx, 'lorry-fleet', 'fleet', 'save', actor, after={'types': [t['name'] for t in out]})
        except Exception:
            pass
        cx.commit()
    finally:
        cx.close()
    return {'fleet': out, 'savedAt': now, 'savedBy': who[:80]}
