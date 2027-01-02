"""1D66 (asked) · the plan of a packing list that was found good: which containers or lorries it needs and what stands where. Saved for everybody.

The page works the plan out (packing_lorry.js) and checks it; "Save this plan" keeps it here, so another user who opens the list sees the same plan at once.
"Undo save" takes it off again, and the plan can be searched once more. One plan for sea containers and one for lorries of each saved list.
What is kept is which package goes on which container and what it stands on, never a drawing: the page places it again and checks every rule, so a plan that no
longer holds (the list changed, a lorry type changed) says so and is not shown as if it did.
"""
import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import audit_actor
import db_backend as db

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
KINDS = ('container', 'lorry')
RULES = ('stack', 'top', 'like', 'alone')
UUID = r'[a-fA-F0-9-]{36}'
_ready = False
_lock = threading.Lock()


class AdviceError(ValueError):
    pass


def ensure(cx):
    global _ready
    if not _ready:
        with _lock:
            if not _ready:
                cx.execute('CREATE TABLE IF NOT EXISTS bm_packing_list_advice (list_id TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL DEFAULT \'{}\', '
                           'saved_at TEXT NOT NULL DEFAULT \'\', saved_by TEXT NOT NULL DEFAULT \'\', PRIMARY KEY(list_id,kind))')
                cx.commit()
                _ready = True
    return cx


def _connect():
    return ensure(db.connect(DB, timeout=15))


def _s(v, n):
    return ' '.join(str(v).split())[:n] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ''


def _n(v, top):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not 0 <= v <= top:
        return None
    return round(float(v), 3) if isinstance(v, float) else v


def clean(plan):
    """The plan as the page sends it: bounded, plain data only. Raises AdviceError when it is no plan."""
    if not isinstance(plan, dict):
        raise AdviceError('There is no plan to save')
    lst = lambda k, n: (plan.get(k) if isinstance(plan.get(k), list) else [])[:n]      # noqa: E731
    groups, used = [], set()
    for g in lst('groups', 400):
        if not isinstance(g, dict):
            continue
        keys = [_s(k, 160) for k in (g.get('keys') if isinstance(g.get('keys'), list) else [])[:2000]]
        kind = _s(g.get('type'), 40)
        if not kind or not keys or not all(keys):
            continue
        if used & set(keys) or len(set(keys)) != len(keys):
            raise AdviceError('A package stands twice in this plan. Run the AI check again')
        used |= set(keys)
        on = g.get('on') if isinstance(g.get('on'), list) else []
        on = on if len(on) == len(keys) and all(isinstance(x, int) and not isinstance(x, bool) and -1 <= x < i for i, x in enumerate(on)) else None
        # 1D82: where each stack stands (mm from the corner, and how it is turned), so that the plan opens as it was saved without being searched again
        pos = g.get('pos') if on and isinstance(g.get('pos'), list) else []
        pos = pos if len(pos) == sum(x < 0 for x in on or []) and all(
            isinstance(p, list) and len(p) == 3 and all(isinstance(v, int) and not isinstance(v, bool) and -100 <= v <= 100000 for v in p) for p in pos) else None
        groups.append({'type': kind, 'keys': keys, **({'on': on} if on else {}), **({'pos': pos} if pos else {})})
    if not groups or len(used) > 5000:
        raise AdviceError('There is no plan to save')
    rules = plan.get('rules') if isinstance(plan.get('rules'), dict) else {}
    s = plan.get('sum') if isinstance(plan.get('sum'), dict) else {}
    out = {'v': 1, 'groups': groups, 'on': [x for x in (_s(t, 40) for t in lst('on', 60)) if x], 'view': 'after' if plan.get('view') == 'after' else 'now',
           'without': [x for x in (_s(t, 60) for t in lst('without', 2000)) if x],
           'left': [x for x in (_s(t, 160) for t in lst('left', 2000)) if x],
           'rules': {_s(k, 60): v for k, v in list(rules.items())[:2000] if v in RULES and _s(k, 60)},
           'handling': [{'id': _s(h.get('id'), 60), 'rule': h['rule'], 'why': _s(h.get('why'), 200)} for h in lst('handling', 400) if isinstance(h, dict) and h.get('rule') in RULES and _s(h.get('id'), 60)],
           'sum': {'n': len(groups), 'types': _s(s.get('types'), 300), 'least': _n(s.get('least'), 1000), 'left': _n(s.get('left'), 5000), 'packages': _n(s.get('packages'), 100000),
                   'kg': _n(s.get('kg'), 1e9), 'cbm': _n(s.get('cbm'), 1e6)}}
    return out


def _check(list_id, kind=None):
    if not re.fullmatch(UUID, str(list_id or '')):
        raise AdviceError('Save the packing list first, then its plan')
    if kind is not None and kind not in KINDS:
        raise AdviceError('The plan is for containers or for lorries')
    return str(list_id)


def of(list_id):
    """{'container': {…plan, 'savedAt', 'savedBy'}, 'lorry': …}: what is saved for one list."""
    if not re.fullmatch(UUID, str(list_id or '')):
        return {}
    with _connect() as cx:
        rows = cx.execute('SELECT kind,payload,saved_at,saved_by FROM bm_packing_list_advice WHERE list_id=?', (str(list_id),)).fetchall()
    out = {}
    for k, text, at, by in rows:
        try:
            p = json.loads(text or '{}')
        except ValueError:
            continue
        if k in KINDS and isinstance(p, dict) and p.get('groups'):
            out[k] = {**p, 'savedAt': at or '', 'savedBy': by or ''}
    return out


def put(list_id, kind, plan, actor=None):
    list_id = _check(list_id, kind)
    p, at, who = clean(plan), datetime.now(timezone.utc).isoformat(), audit_actor.actor_name(actor)
    with _connect() as cx:
        row = cx.execute('SELECT label FROM bm_packing_list_history WHERE id=?', (list_id,)).fetchone()
        if not row:
            raise KeyError('Packing list not found. Save it to the library first')
        cx.execute('DELETE FROM bm_packing_list_advice WHERE list_id=? AND kind=?', (list_id, kind))
        cx.execute('INSERT INTO bm_packing_list_advice(list_id,kind,payload,saved_at,saved_by) VALUES(?,?,?,?,?)', (list_id, kind, json.dumps(p, ensure_ascii=False, separators=(',', ':')), at, who))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'packing-list', list_id, 'plan-save', actor, after={'label': row[0], 'kind': kind, 'plan': p['sum'].get('types') or len(p['groups'])})
        cx.commit()
    return {**p, 'savedAt': at, 'savedBy': who}


def drop(list_id, kind, actor=None):
    """"Undo save": nobody sees it any more. Clicked twice: it is gone already."""
    list_id = _check(list_id, kind)
    with _connect() as cx:
        row = cx.execute('SELECT payload FROM bm_packing_list_advice WHERE list_id=? AND kind=?', (list_id, kind)).fetchone()
        if row:
            cx.execute('DELETE FROM bm_packing_list_advice WHERE list_id=? AND kind=?', (list_id, kind))
            if (actor or {}).get('id'):
                try:
                    was = (json.loads(row[0] or '{}').get('sum') or {}).get('types') or ''
                except (ValueError, AttributeError):
                    was = ''
                audit_actor.log_event(cx, 'packing-list', list_id, 'plan-undo', actor, before={'kind': kind, 'plan': was})
            cx.commit()
    return {'removed': bool(row)}


def forget(cx, list_id):
    """The list was deleted: its plans go with it."""
    ensure(cx)
    cx.execute('DELETE FROM bm_packing_list_advice WHERE list_id=?', (list_id,))


def summaries():
    """{list id: {'container': '18 × 40\\' GP …', 'lorry': …}} for the table of shipments."""
    with _connect() as cx:
        rows = cx.execute('SELECT list_id,kind,payload,saved_by FROM bm_packing_list_advice').fetchall()
    out = {}
    for i, k, text, by in rows:
        try:
            out.setdefault(str(i), {})[k] = (json.loads(text or '{}').get('sum') or {}).get('types') or ''
        except (ValueError, AttributeError):
            continue
    return out
