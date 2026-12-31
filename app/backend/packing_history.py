"""V165B: saved packing lists, so a new list can be compared with earlier shipments.

Only the parsed package rows are kept (package no., description, weight, L / W / H, how many identical
packages) — never the Excel file. Saving a list with the same label again (e.g. PB0911 draft -> final)
replaces the earlier copy, because dimensions keep changing until the cargo is packed.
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
MAX_LISTS = 300
MAX_PACKAGES = 1500
_ready = False
_lock = threading.Lock()


class HistoryError(ValueError):
    pass


def _connect():
    global _ready
    cx = db.connect(DB, timeout=15)
    if not _ready:
        with _lock:
            if not _ready:
                cx.execute('CREATE TABLE IF NOT EXISTS bm_packing_list_history (id TEXT PRIMARY KEY, label TEXT NOT NULL, '
                           'file TEXT NOT NULL DEFAULT \'\', info TEXT NOT NULL DEFAULT \'{}\', totals TEXT NOT NULL DEFAULT \'{}\', '
                           'packages TEXT NOT NULL DEFAULT \'[]\', saved_at TEXT NOT NULL, saved_by TEXT NOT NULL DEFAULT \'\')')
                cx.commit()
                try:
                    import packing_drafts
                    packing_drafts.ensure(cx)                 # 1C80: the earlier drafts of a list, and whether it is final
                except Exception:  # noqa: BLE001
                    pass
                _ready = True
    return cx


def _s(v, n=120):
    return ' '.join(str(v if v is not None else '').split())[:n]


def _f(v, lo=0.0, hi=1e7):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if x != x or x < lo or x > hi:
        return None
    return x


MAX_ITEMS = 160


def _items(items):
    out = []
    for i in (items or [])[:MAX_ITEMS]:
        if not isinstance(i, dict) or not _s(i.get('desc'), 120):
            continue
        no = _f(i.get('no'), 0, 999)
        out.append({'no': int(no) if no else None, 'code': _s(i.get('code'), 24), 'desc': _s(i.get('desc'), 120), 'more': _s(i.get('more'), 200),
                    'qty': _f(i.get('qty'), 0, 1e7), 'uom': _s(i.get('uom'), 8)})
    return out


def _unmeasured(rows):
    """Package numbers that carry no weight / size on the sheet: kept so the list can say what is still missing."""
    out = []
    for u in (rows or [])[:60]:
        if isinstance(u, dict) and _s(u.get('id'), 30):
            out.append({'id': _s(u.get('id'), 30), 'desc': _s(u.get('desc'), 90), 'sec': _s(u.get('sec'), 40), 'secRaw': _s(u.get('secRaw'), 80),
                        'ptype': _s(u.get('ptype'), 12), 'pickup': _s(u.get('pickup'), 30), 'items': _items(u.get('items'))})
    return out


def clean_list(item):
    """Accept a list as returned by packing_list.analyze and keep only known, bounded fields."""
    if not isinstance(item, dict):
        raise HistoryError('Packing list missing')
    label = _s(item.get('label'), 80)
    if len(label) < 2:
        raise HistoryError('Packing list needs a name (project or serial no.)')
    pk = []
    for p in (item.get('packages') or [])[:MAX_PACKAGES]:
        if not isinstance(p, dict):
            continue
        n = int(_f(p.get('n'), 1, 10000) or 1)
        kg_each, L, W, H = _f(p.get('kgEach')), _f(p.get('L'), 0, 60), _f(p.get('W'), 0, 60), _f(p.get('H'), 0, 60)
        if not kg_each or not L or not W or not H:
            continue
        each = L * W * H
        per = p.get('per') if isinstance(p.get('per'), dict) else None
        pk.append({'id': _s(p.get('id'), 30), 'n': n, 'desc': _s(p.get('desc'), 90), 'cat': _s(p.get('cat'), 40) or 'Other',
                   'key': _s(p.get('key'), 60), 'kgEach': kg_each, 'kg': kg_each * n, 'L': round(L, 3), 'W': round(W, 3), 'H': round(H, 3),
                   'cbmEach': round(each, 4), 'cbm': round(each * n, 4), 'sheet': _s(p.get('sheet'), 60),
                   # V1C: who packed it (pick-up point), delivery order, lorry, packing date and what is inside
                   'pickup': _s(p.get('pickup'), 30), 'doNo': _s(p.get('doNo'), 20), 'doDate': _s(p.get('doDate'), 10),
                   'packDate': _s(p.get('packDate'), 10), 'lorry': _s(p.get('lorry'), 30), 'code': _s(p.get('code'), 20),
                   # V1C·5: the section of the sheet, how it is packed (case / crate / bundle) and every item line
                   'sec': _s(p.get('sec'), 40), 'secRaw': _s(p.get('secRaw'), 80), 'ptype': _s(p.get('ptype'), 12),
                   'per': {'qty': _f(per.get('qty'), 0, 1e6), 'uom': _s(per.get('uom'), 6), 'pack': _s(per.get('pack'), 12)} if per and _f(per.get('qty'), 0, 1e6) else None,
                   'items': _items(p.get('items'))})
        if p.get('entered'):
            pk[-1]['entered'] = True                     # V1C·7: weight and size typed in by hand (the sheet had none)
        if p.get('edited'):
            pk[-1]['edited'] = True                      # V1C·9: corrected by hand after reading (a scan, a typing slip)
    if not pk:
        raise HistoryError('No packages to save')
    info = {k: _s(v, 80) for k, v in (item.get('info') or {}).items() if k in ('title', 'endUser', 'serial', 'date', 'project', 'capacity', 'model')}
    # V1C·8: how completely the sheet was read when it was uploaded (the reading check), kept with the list
    rd = item.get('reading')
    if isinstance(rd, list) and rd and all(isinstance(x, dict) for x in rd):
        info['reading'] = {'rows': int(sum(_f(x.get('rows')) or 0 for x in rd)), 'items': int(sum(_f(x.get('items')) or 0 for x in rd)),
                           'packages': int(sum(_f(x.get('packages')) or 0 for x in rd)), 'readOk': all(bool(x.get('readOk')) for x in rd),
                           'sheetOk': all(bool(x.get('sheetOk')) for x in rd), 'source': _s(rd[0].get('source'), 8)}
    else:
        old = (item.get('info') or {}).get('reading')
        if isinstance(old, dict):
            info['reading'] = {'rows': int(_f(old.get('rows')) or 0), 'items': int(_f(old.get('items')) or 0), 'packages': int(_f(old.get('packages')) or 0),
                               'readOk': bool(old.get('readOk')), 'sheetOk': bool(old.get('sheetOk')), 'source': _s(old.get('source'), 8)}
    sc = (item.get('info') or {}).get('scan')
    if isinstance(sc, dict):
        # V1C·9: the list was read from a scan: how many pages, with what, and how many values were still to be looked at
        info['scan'] = {'pages': int(_f(sc.get('pages'), 0, 500) or 0), 'engine': _s(sc.get('engine'), 16), 'open': int(_f(sc.get('open'), 0, 5000) or 0)}
    um = _unmeasured(item.get('unmeasured') or (item.get('info') or {}).get('unmeasured'))
    if um:
        info['unmeasured'] = um
    if info.get('capacity') and not info.get('model'):
        import packing_list
        info['model'] = packing_list.model_key(info['capacity'])
    kg = sum(p['kg'] for p in pk)
    cbm = sum(p['cbm'] for p in pk)
    totals = {'packages': sum(p['n'] for p in pk), 'lines': len(pk), 'kg': round(kg, 1), 'cbm': round(cbm, 3),
              'freightTons': round(sum(max(p['cbm'], p['kg'] / 1000) for p in pk), 2), 'density': round(kg / cbm, 1) if cbm else None}
    return {'label': label, 'file': _s(item.get('file'), 160), 'info': info, 'totals': totals, 'packages': pk}


_LATER_TEXT = ('pickup', 'doNo', 'doDate', 'packDate', 'lorry', 'code', 'sec', 'secRaw', 'ptype')


def upgrade(packages):
    """Rows saved by an earlier version lack what was added later (the item lines in V1C, the section of the sheet and
    the kind of package in V1C·5). Give every row the same shape, so no page has to guess what a saved row contains."""
    import packing_sections
    rows = [p for p in (packages or []) if isinstance(p, dict)]
    for p in rows:
        p['items'] = [i for i in p['items'] if isinstance(i, dict)] if isinstance(p.get('items'), list) else []
        for k in _LATER_TEXT:
            if not isinstance(p.get(k), str):
                p[k] = ''
        if p['sec'] in packing_sections.RENAMED:
            p['sec'] = ''                                # a section that has since been split (PAINT & CHEMICALS): sorted anew when read
        if not isinstance(p.get('per'), dict):
            p['per'] = None
        p['n'] = int(_f(p.get('n'), 1, 10000) or 1)
        for k in ('kg', 'kgEach', 'cbm', 'cbmEach', 'L', 'W', 'H'):
            p[k] = _f(p.get(k), 0, 1e9) or 0.0
        for k in ('id', 'desc', 'cat', 'key', 'sheet'):
            p[k] = _s(p.get(k), 160)
    return rows


def measure(rec, sizes):
    """A package that is on the sheet without weight and size gets them by hand, so the list is complete.
    rec: a cleaned list (clean_list); sizes: {package no.: {'L', 'W', 'H', 'kg'}} in metres and kg.
    Returns the list again with those packages among the measured ones (marked 'entered'), totals worked out anew."""
    import packing_list
    if not isinstance(sizes, dict) or not sizes:
        raise HistoryError('Enter the weight and the size of the package')
    info = dict(rec.get('info') or {})
    left, pk, done = [], [dict(p) for p in rec['packages']], []
    for u in info.get('unmeasured') or []:
        v = sizes.get(u['id'])
        if not isinstance(v, dict):
            left.append(u)
            continue
        L, W, H, kg = _f(v.get('L'), 0.02, 40), _f(v.get('W'), 0.02, 40), _f(v.get('H'), 0.02, 40), _f(v.get('kg'), 0.1, 500000)
        if not (L and W and H and kg):
            raise HistoryError(f"{u['id']}: enter length, width and height in metres (0.02 – 40) and the weight in kg")
        row = {'id': u['id'], 'n': 1, 'desc': u.get('desc') or '', 'cat': packing_list.category(u.get('desc') or ''), 'key': packing_list.item_key(u.get('desc') or ''),
               'kgEach': kg, 'L': L, 'W': W, 'H': H, 'sheet': '', 'pickup': u.get('pickup') or '', 'sec': u.get('sec') or '', 'secRaw': u.get('secRaw') or '',
               'ptype': u.get('ptype') or '', 'items': u.get('items') or [], 'entered': True}
        # where it stands on the sheet: after the last package of its section
        at = max((i for i, p in enumerate(pk) if p.get('sec') == row['sec']), default=len(pk) - 1) + 1
        pk.insert(at, row)
        done.append(u['id'])
    if not done:
        raise HistoryError('That package is not waiting for a size on this list')
    info['unmeasured'] = left
    out = clean_list({'label': rec['label'], 'file': rec.get('file') or '', 'info': info, 'packages': pk, 'unmeasured': left})
    out['unmeasured'] = left
    return out


MAX_EDITS = 400


def correct(rec, edits):
    """A list corrected by hand — a number the scan could not prove, a typing slip on the sheet, a package that is missing.
    rec: a cleaned list (clean_list). edits, applied in order, each naming the package by its place in the list ('at') and,
    as a safeguard against a list that changed meanwhile, by its number ('id'):
        {'op': 'set', 'at', 'id', 'fields': {id, desc, n, kgEach, L, W, H, pickup}, 'items': [{desc, qty, uom}] (optional)}
        {'op': 'qty', 'at', 'id', 'item': index, 'qty': number}
        {'op': 'remove', 'at', 'id'}
        {'op': 'add', 'after': index or -1, 'fields': {...}, 'items': [...]}
    Returns the list again, the touched packages marked 'edited', category, volume and totals worked out anew."""
    import packing_list
    if not isinstance(edits, list) or not edits:
        raise HistoryError('Nothing to change')
    if len(edits) > MAX_EDITS:
        raise HistoryError('Too many changes at once')
    pk = [dict(p) for p in rec['packages']]
    info = dict(rec.get('info') or {})

    def at(e):
        i = e.get('at')
        if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(pk):
            raise HistoryError('That package is not on the list any more — reload the list and try again')
        if e.get('id') is not None and _s(e.get('id'), 30) != pk[i]['id']:
            raise HistoryError(f"The list changed meanwhile: package {i + 1} is {pk[i]['id']}, not {_s(e.get('id'), 30)}")
        return i

    def fields(p, f, new=False):
        if not isinstance(f, dict):
            raise HistoryError('Package details missing')
        name = _s(f.get('id', p.get('id')), 30)
        if len(name) < 1:
            raise HistoryError('The package needs a number (for example L-12)')
        desc = _s(f.get('desc', p.get('desc')), 90)
        n = _f(f.get('n', p.get('n', 1)), 1, 10000)
        kg, L, W, H = (_f(f.get('kgEach', p.get('kgEach')), 0.1, 500000), _f(f.get('L', p.get('L')), 0.02, 40),
                       _f(f.get('W', p.get('W')), 0.02, 40), _f(f.get('H', p.get('H')), 0.02, 40))
        if not n or float(n) != int(n):
            raise HistoryError(f'{name}: the number of packages is a whole number, 1 or more')
        if not (kg and L and W and H):
            raise HistoryError(f'{name}: enter the weight of one package in kg and its length, width and height in metres (0.02 – 40)')
        if desc != p.get('desc') or new:
            p['cat'], p['key'] = packing_list.category(desc), packing_list.item_key(desc)
        p.update({'id': name, 'desc': desc, 'n': int(n), 'kgEach': kg, 'L': L, 'W': W, 'H': H, 'pickup': _s(f.get('pickup', p.get('pickup')), 30).upper(),
                  'edited': True})
        return p

    def items(p, rows):
        if not isinstance(rows, list):
            raise HistoryError('Item lines missing')
        old = p.get('items') or []
        out = []
        for j, it in enumerate(rows[:MAX_ITEMS]):
            if not isinstance(it, dict) or not _s(it.get('desc'), 120):
                continue
            f = it.get('from')                          # the line it was before (keeps its code and note when lines above were removed)
            keep = old[f] if isinstance(f, int) and not isinstance(f, bool) and 0 <= f < len(old) else {}
            q = it.get('qty')
            if q not in (None, '') and _f(q, 0, 1e7) is None:
                raise HistoryError(f"{p['id']} · {_s(it.get('desc'), 40)}: the quantity is a number")
            out.append({'no': keep.get('no'), 'code': _s(it.get('code', keep.get('code')), 24), 'desc': _s(it.get('desc'), 120), 'more': _s(it.get('more', keep.get('more')), 200),
                        'qty': _f(q, 0, 1e7) if q not in (None, '') else None, 'uom': _s(it.get('uom', keep.get('uom')), 8).upper()})
        p['items'] = out
        p['edited'] = True

    for e in edits:
        if not isinstance(e, dict):
            raise HistoryError('Unknown change')
        op = e.get('op')
        if op == 'set':
            i = at(e)
            fields(pk[i], e.get('fields') or {})
            if e.get('items') is not None:
                items(pk[i], e.get('items'))
        elif op == 'qty':
            i = at(e)
            its = [dict(x) for x in (pk[i].get('items') or [])]
            j = e.get('item')
            if not isinstance(j, int) or isinstance(j, bool) or not 0 <= j < len(its):
                raise HistoryError(f"{pk[i]['id']}: that item line is not on the list any more")
            q = _f(e.get('qty'), 0, 1e7)
            if q is None:
                raise HistoryError(f"{pk[i]['id']} · {its[j]['desc'][:40]}: the quantity is a number")
            its[j]['qty'] = q
            pk[i]['items'], pk[i]['edited'] = its, True
        elif op == 'remove':
            i = at(e)
            if len(pk) == 1:
                raise HistoryError('The last package cannot be removed — delete the list instead')
            pk.pop(i)
        elif op == 'add':
            after = e.get('after')
            if not isinstance(after, int) or isinstance(after, bool) or not -1 <= after < len(pk):
                after = len(pk) - 1
            if len(pk) >= MAX_PACKAGES:
                raise HistoryError('The list is full')
            near = pk[after] if after >= 0 else {}
            p = fields({'sheet': near.get('sheet', ''), 'sec': near.get('sec', ''), 'secRaw': near.get('secRaw', ''), 'items': []}, e.get('fields') or {}, new=True)
            items(p, e.get('items') or [{'desc': p['desc'], 'qty': None, 'uom': ''}])
            if any(q['id'].upper() == p['id'].upper() for q in pk):
                raise HistoryError(f"{p['id']} is on the list already — change that package instead")
            pk.insert(after + 1, p)
        else:
            raise HistoryError('Unknown change')
    ids = [p['id'].upper() for p in pk]
    twice = next((x for x in ids if ids.count(x) > 1), None)
    if twice and len(set(ids)) < len({p['id'].upper() for p in rec['packages']}):
        raise HistoryError(f'{twice} would be on the list twice')
    um = info.get('unmeasured') or rec.get('unmeasured') or []
    out = clean_list({'label': rec['label'], 'file': rec.get('file') or '', 'info': info, 'packages': pk, 'unmeasured': um})
    out['unmeasured'] = out['info'].get('unmeasured') or []
    return out


_ROWS_VERSION = ("SELECT md5(coalesce(string_agg(id || '@' || coalesce(saved_at,'') || '#' || md5(coalesce(label,'') || coalesce(info,'') "
                 "|| coalesce(totals,'') || coalesce(packages,'')), ',' ORDER BY id), '')) FROM bm_packing_list_history")


def _saved_rows(cx):
    """1C56 · the saved lists through a compressed snapshot (snapshots.py): the packing page and every Ask AI question
    that looked at packing lists downloaded every saved list with all its packages from Supabase each time."""
    def build(c):
        return [list(r) for r in c.execute('SELECT id,label,file,info,totals,saved_at,saved_by,packages FROM bm_packing_list_history '
                                           'ORDER BY saved_at DESC LIMIT ?', (MAX_LISTS,)).fetchall()]
    try:
        import snapshots
        return snapshots.cached(cx, 'packing_lists_1c56', _ROWS_VERSION, (), build)
    except Exception:  # noqa: BLE001 — the plain read, as before
        try:
            cx.rollback()
        except Exception:  # noqa: BLE001
            pass
        return build(cx)


def list_totals():
    """1C65: the saved packing lists with their totals only (no package rows) — for the quotation header's CBM / weight."""
    with _connect() as cx:
        rows = _saved_rows(cx)
    out = []
    for r in rows:
        info = json.loads(r[3] or '{}')
        t = json.loads(r[4] or '{}')
        out.append({'id': r[0], 'label': r[1], 'file': r[2], 'project': info.get('project') or '', 'endUser': info.get('endUser') or '',
                    'savedAt': r[5], 'savedBy': r[6], 'packages': t.get('packages'), 'kg': t.get('kg'), 'cbm': t.get('cbm'),
                    'freightTons': t.get('freightTons')})
    return out


def list_saved(with_packages=False):
    with _connect() as cx:
        rows = _saved_rows(cx)
    out = []
    for r in rows:
        pk = upgrade(json.loads(r[7] or '[]'))
        cats = {}
        for p in pk:
            c = cats.setdefault(p.get('cat') or 'Other', {'packages': 0, 'kg': 0.0, 'cbm': 0.0})
            c['packages'] += p.get('n') or 1
            c['kg'] += p.get('kg') or 0
            c['cbm'] += p.get('cbm') or 0
        rec = {'id': r[0], 'label': r[1], 'file': r[2], 'info': json.loads(r[3] or '{}'), 'totals': json.loads(r[4] or '{}'),
               'savedAt': r[5], 'savedBy': r[6], 'byCategory': {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in cats.items()}}
        info = rec['info']
        if info.get('capacity') and not info.get('model'):
            import packing_list
            info['model'] = packing_list.model_key(info['capacity'])
        rec['model'] = info.get('model', '')
        rec['itemLines'] = sum(len(p['items']) for p in pk)      # 0 = saved by a version that kept no item lines
        ven = {}
        for p in pk:
            if p.get('pickup'):
                v = ven.setdefault(p['pickup'], [0, 0.0])
                v[0] += p.get('n') or 1
                v[1] += p.get('cbm') or 0
        rec['vendors'] = [{'vendor': k, 'packages': v[0], 'cbm': round(v[1], 1)} for k, v in sorted(ven.items(), key=lambda kv: -kv[1][1])]
        # V1C·15: what is inside, as plain words, so the library can be searched for an item ("steam drum", "valve")
        words, seen = [], set()
        for p in pk:
            for w in [p.get('desc'), p.get('cat'), p.get('sec'), p.get('id'), p.get('pickup')] + [i.get('desc') for i in (p.get('items') or [])] + [i.get('code') for i in (p.get('items') or [])]:
                w = str(w or '').strip()
                if w and w.upper() not in seen:
                    seen.add(w.upper()); words.append(w)
        rec['find'] = ' | '.join(words)[:6000]
        rec['_rows'] = pk
        if with_packages:
            if any(not p.get('sec') for p in pk):       # lists saved before V1C·5
                import packing_sections
                packing_sections.tag(pk)
            rec['packages'] = pk
            rec['unmeasured'] = info.get('unmeasured') or []
        out.append(rec)
    # a list saved without item lines that has since been uploaded again under another name (PB0911 → PB0911 · 1st
    # shipment): say which list replaces it, so the old copy can be deleted with confidence
    bare = [r for r in out if not r['itemLines']]
    if bare and len(bare) < len(out):
        import packing_insight
        full = [r for r in out if r['itemLines']]
        for r in bare:
            hit = [g['label'] for g in sorted(full, key=lambda g: -len(g['_rows'])) if packing_insight.same_shipment({'packages': g['_rows']}, {'packages': r['_rows']})]
            if hit:
                r['copyOf'] = hit[:3]
    for r in out:
        r.pop('_rows', None)
    return out


def save(item, actor=None, as_label=None):
    if as_label and isinstance(item, dict):
        item = dict(item, label=str(as_label))               # 1C80: saved as the next draft of this saved list
    rec = clean_list(item)
    at = datetime.now(timezone.utc).isoformat()
    who = audit_actor.actor_name(actor)
    with _connect() as cx:
        old = cx.execute('SELECT id,file,totals,packages,saved_at,saved_by FROM bm_packing_list_history WHERE label=?', (rec['label'],)).fetchone()
        rid = old[0] if old else str(uuid.uuid4())
        draft = None
        if old:
            # 1C80: a list stays a draft and is saved again and again — the copy before is kept as an earlier draft
            # (only when the package rows really differ), so the page can say what changed
            try:
                import packing_drafts
                before = json.loads(old[3] or '[]')
                if not packing_drafts.same(before, rec['packages']):
                    draft = packing_drafts.archive(cx, rid, old[1:], who)
            except Exception:  # noqa: BLE001 — keeping the earlier draft must never stop the save
                draft = None
        if old:
            cx.execute('UPDATE bm_packing_list_history SET file=?,info=?,totals=?,packages=?,saved_at=?,saved_by=? WHERE id=?',
                       (rec['file'], json.dumps(rec['info']), json.dumps(rec['totals']), json.dumps(rec['packages']), at, who, rid))
        else:
            cx.execute('INSERT INTO bm_packing_list_history(id,label,file,info,totals,packages,saved_at,saved_by) VALUES(?,?,?,?,?,?,?,?)',
                       (rid, rec['label'], rec['file'], json.dumps(rec['info']), json.dumps(rec['totals']), json.dumps(rec['packages']), at, who))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'packing-list', rid, 'replace' if old else 'save', actor,
                                  after={'label': rec['label'], 'cbm': rec['totals']['cbm'], 'kg': rec['totals']['kg']})
        cx.commit()
    return {'id': rid, 'label': rec['label'], 'replaced': bool(old), 'totals': rec['totals'], 'draft': draft}


EDITABLE = (('endUser', 80), ('serial', 40), ('date', 20), ('capacity', 30), ('project', 40))


def edit(rid, fields, actor=None):
    """V1C·8: correct a saved list by hand — its name, and what the heading of the sheet said (customer, serial no.,
    date, boiler model). Packages, sizes and weights are not touched here. A field sent empty is cleared.
    Renaming carries the packing plan and the standards that point at this list over to the new name."""
    import packing_list
    if not re.fullmatch(r'[a-fA-F0-9-]{36}', str(rid or '')):
        raise HistoryError('Unknown packing list')
    if not isinstance(fields, dict):
        raise HistoryError('Nothing to change')
    with _connect() as cx:
        row = cx.execute('SELECT label,info FROM bm_packing_list_history WHERE id=?', (rid,)).fetchone()
        if not row:
            raise KeyError('Packing list not found')
        old_label, info = row[0], json.loads(row[1] or '{}')
        before = {'label': old_label, **{k: info.get(k, '') for k, _ in EDITABLE}}
        label = _s(fields.get('label'), 80) if 'label' in fields else old_label
        if len(label) < 2:
            raise HistoryError('The list needs a name (at least 2 characters)')
        if label != old_label and cx.execute('SELECT id FROM bm_packing_list_history WHERE label=? AND id<>?', (label, rid)).fetchone():
            raise HistoryError(f'“{label}” is already the name of another saved list')
        for k, n in EDITABLE:
            if k in fields:
                v = _s(fields.get(k), n)
                if v:
                    info[k] = v
                else:
                    info.pop(k, None)
        if 'capacity' in fields:
            if info.get('capacity'):
                info['model'] = packing_list.model_key(info['capacity'])
            else:
                info.pop('model', None)
        after = {'label': label, **{k: info.get(k, '') for k, _ in EDITABLE}}
        if after == before:
            return {'id': rid, 'label': label, 'changed': False, 'info': info}
        cx.execute('UPDATE bm_packing_list_history SET label=?,info=? WHERE id=?', (label, json.dumps(info), rid))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'packing-list', rid, 'edit', actor, before=before, after=after)
        cx.commit()
    moved = 0
    if label != old_label:
        import packing_store
        moved = packing_store.rename_list(old_label, label, actor=actor)
    return {'id': rid, 'label': label, 'was': old_label, 'changed': True, 'info': info, 'model': info.get('model', ''), 'moved': moved}


def delete(rid, actor=None):
    if not re.fullmatch(r'[a-fA-F0-9-]{36}', str(rid or '')):
        raise HistoryError('Unknown packing list')
    with _connect() as cx:
        row = cx.execute('SELECT label FROM bm_packing_list_history WHERE id=?', (rid,)).fetchone()
        if not row:
            raise KeyError('Packing list not found')
        cx.execute('DELETE FROM bm_packing_list_history WHERE id=?', (rid,))
        try:
            import packing_drafts
            packing_drafts.forget(cx, rid)                    # 1C80: its earlier drafts go with it
            import packing_advice
            packing_advice.forget(cx, rid)                    # 1D66: and its saved plans
        except Exception:  # noqa: BLE001
            pass
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'packing-list', rid, 'delete', actor, before={'label': row[0]})
        cx.commit()
    return {'deleted': True, 'label': row[0]}
