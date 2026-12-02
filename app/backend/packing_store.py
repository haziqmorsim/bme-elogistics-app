"""V1C·5: what people decide about packing, kept between sessions (one small table).

    size      the real size of an item that the packing list does not state (entered once in the 3D view, used on
              every later list that carries the same item)
    standard  the packing method chosen as the standard for a component (which earlier package to pack like)
    plan      a packing plan worked out in the 3D view for one packing list (items moved, packages resized / removed)
    sec       a package description filed under another category than the built-in rules give it

Rows are small JSON documents keyed by (kind, key). Nothing here is ever taken from an uploaded file automatically.
"""
import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import db_backend as db
import audit_actor

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
KINDS = ('size', 'standard', 'plan', 'sec')
MAX_VALUE = 400_000
_ready = False
_lock = threading.Lock()


class StoreError(ValueError):
    pass


def _connect():
    global _ready
    cx = db.connect(DB, timeout=15)
    if not _ready:
        with _lock:
            if not _ready:
                cx.execute('CREATE TABLE IF NOT EXISTS bm_packing_store (kind TEXT NOT NULL, k TEXT NOT NULL, v TEXT NOT NULL DEFAULT \'{}\', '
                           'actor TEXT NOT NULL DEFAULT \'\', updated_at TEXT NOT NULL, PRIMARY KEY (kind, k))')
                cx.commit()
                _ready = True
    return cx


def _key(kind, key):
    if kind not in KINDS:
        raise StoreError('Unknown kind')
    k = ' '.join(str(key or '').split())[:200]
    if len(k) < 1:
        raise StoreError('Key missing')
    return k


def _num(v, lo, hi):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise StoreError('Size must be a number')
    if x != x or x < lo or x > hi:
        raise StoreError(f'Size must be between {lo:g} and {hi:g} m')
    return round(x, 4)


def clean_size(v):
    """A saved item size: tube {d,l} · box {a,b,c} · beam {h,b,l,sec} · shell {d,l,t} — metres, sane bounds."""
    if not isinstance(v, dict):
        raise StoreError('Size missing')
    k = str(v.get('k') or '')
    if k == 'tube':
        return {'k': 'tube', 'd': _num(v.get('d'), 0.003, 6), 'l': _num(v.get('l'), 0.01, 30), 'stand': bool(v.get('stand'))}
    if k == 'shell':
        return {'k': 'shell', 'd': _num(v.get('d'), 0.05, 8), 'l': _num(v.get('l'), 0.05, 30), 't': _num(v.get('t') or 0.008, 0.001, 0.2)}
    if k == 'beam':
        sec = str(v.get('sec') or 'I').upper()[:1]
        return {'k': 'beam', 'sec': sec if sec in 'ICL' else 'I', 'h': _num(v.get('h'), 0.01, 3), 'b': _num(v.get('b'), 0.01, 3), 'l': _num(v.get('l'), 0.05, 30)}
    if k == 'box':
        dims = sorted([_num(v.get('a'), 0.001, 30), _num(v.get('b'), 0.001, 30), _num(v.get('c'), 0.001, 30)], reverse=True)
        return {'k': 'box', 'a': dims[0], 'b': dims[1], 'c': dims[2]}
    raise StoreError('Unknown shape')


def get_all(kind):
    if kind not in KINDS:
        raise StoreError('Unknown kind')
    with _connect() as cx:
        rows = cx.execute('SELECT k,v,actor,updated_at FROM bm_packing_store WHERE kind=? ORDER BY updated_at DESC LIMIT 5000', (kind,)).fetchall()
    out = {}
    for r in rows:
        try:
            out[r[0]] = json.loads(r[1] or '{}')
        except ValueError:
            continue
    return out


def get(kind, key):
    k = _key(kind, key)
    with _connect() as cx:
        r = cx.execute('SELECT v,actor,updated_at FROM bm_packing_store WHERE kind=? AND k=?', (kind, k)).fetchone()
    if not r:
        return None
    try:
        return {'value': json.loads(r[0] or '{}'), 'by': r[1], 'at': r[2]}
    except ValueError:
        return None


def put(kind, key, value, actor=None):
    k = _key(kind, key)
    if kind == 'size':
        value = clean_size(value)
    elif kind == 'sec':
        value = {'sec': ' '.join(str((value or {}).get('sec') or '').split())[:40].upper()}
        if len(value['sec']) < 2:
            raise StoreError('Category missing')
    elif not isinstance(value, dict):
        raise StoreError('Value missing')
    text = json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    if len(text) > MAX_VALUE:
        raise StoreError('Too large to save')
    at = datetime.now(timezone.utc).isoformat()
    who = audit_actor.actor_name(actor)
    with _connect() as cx:
        cx.execute('INSERT INTO bm_packing_store(kind,k,v,actor,updated_at) VALUES(?,?,?,?,?) '
                   'ON CONFLICT(kind,k) DO UPDATE SET v=excluded.v, actor=excluded.actor, updated_at=excluded.updated_at', (kind, k, text, who, at))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'packing-' + kind, k[:60], 'save', actor, after={'key': k[:80]})
        cx.commit()
    return {'kind': kind, 'key': k, 'value': value, 'by': who, 'at': at}


def delete(kind, key, actor=None):
    k = _key(kind, key)
    with _connect() as cx:
        cx.execute('DELETE FROM bm_packing_store WHERE kind=? AND k=?', (kind, k))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'packing-' + kind, k[:60], 'delete', actor, before={'key': k[:80]})
        cx.commit()
    return {'deleted': True, 'kind': kind, 'key': k}


def rename_list(old, new, actor=None):
    """A saved packing list got another name: its packing plan and the standards that point at it follow.
    Returns how many entries moved."""
    old_k, new_k = plan_key(old), plan_key(new)
    if not old_k or not new_k or old_k == new_k:
        return 0
    at = datetime.now(timezone.utc).isoformat()
    who = audit_actor.actor_name(actor)
    n = 0
    with _connect() as cx:
        r = cx.execute("SELECT v FROM bm_packing_store WHERE kind='plan' AND k=?", (old_k,)).fetchone()
        if r:
            cx.execute("DELETE FROM bm_packing_store WHERE kind='plan' AND k=?", (new_k,))
            cx.execute("UPDATE bm_packing_store SET k=?, actor=?, updated_at=? WHERE kind='plan' AND k=?", (new_k, who, at, old_k))
            n += 1
        for k, v in cx.execute("SELECT k,v FROM bm_packing_store WHERE kind='standard'").fetchall():
            try:
                d = json.loads(v or '{}')
            except ValueError:
                continue
            if isinstance(d, dict) and d.get('list') == old:
                d['list'] = new[:80]
                cx.execute("UPDATE bm_packing_store SET v=?, actor=?, updated_at=? WHERE kind='standard' AND k=?",
                           (json.dumps(d, ensure_ascii=False, separators=(',', ':')), who, at, k))
                n += 1
        cx.commit()
    return n


def plan_key(label):
    return re.sub(r'\s+', ' ', str(label or '')).strip()[:80]
