"""1C80: a packing list is a draft until the cargo is packed — and it is saved again and again on the way there.

Every time a saved list is saved again with other package rows, the copy before it is kept here as an earlier draft
(the package rows only, never the file), so the page can show:
  · the drafts of one list, in order (Draft 1, 2, 3 … with their totals, who saved them and when),
  · what changed from one draft to another, package by package — added, taken off, changed (size, weight, how many,
    item lines), or only given another number — and what that does to the packages, the m³ and the weight,
  · and an earlier draft can be brought back (the current one is kept as a draft first).
A list is marked final by hand. Saving other rows after that makes it a draft again, and says so.
"""
import base64
import json
import math
import re
import threading
import uuid
import zlib
from datetime import datetime, timezone
from pathlib import Path

import db_backend as db
import audit_actor

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
MAX_DRAFTS = 20          # earlier drafts kept for one list (the oldest go first; Draft 1 is always kept)
_ready = False
_lock = threading.Lock()
UUID = r'[a-fA-F0-9-]{36}'


class DraftError(ValueError):
    pass


def ensure(cx):
    global _ready
    if not _ready:
        with _lock:
            if not _ready:
                cx.execute('CREATE TABLE IF NOT EXISTS bm_packing_list_drafts (id TEXT PRIMARY KEY, list_id TEXT NOT NULL, draft_no INTEGER NOT NULL, '
                           'file TEXT NOT NULL DEFAULT \'\', totals TEXT NOT NULL DEFAULT \'{}\', packages TEXT NOT NULL DEFAULT \'\', '
                           'saved_at TEXT NOT NULL DEFAULT \'\', saved_by TEXT NOT NULL DEFAULT \'\')')
                cx.execute('CREATE TABLE IF NOT EXISTS bm_packing_list_state (list_id TEXT PRIMARY KEY, draft_no INTEGER NOT NULL DEFAULT 1, '
                           'status TEXT NOT NULL DEFAULT \'draft\', changed_at TEXT NOT NULL DEFAULT \'\', changed_by TEXT NOT NULL DEFAULT \'\', '
                           'reopened INTEGER NOT NULL DEFAULT 0)')
                cx.commit()
                _ready = True
    return cx


def _connect():
    return ensure(db.connect(DB, timeout=15))


def _pack(packages):
    return 'z:' + base64.b64encode(zlib.compress(json.dumps(packages, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), 6)).decode('ascii')


def _unpack(text):
    text = text or ''
    try:
        if text.startswith('z:'):
            return json.loads(zlib.decompress(base64.b64decode(text[2:])).decode('utf-8'))
        return json.loads(text or '[]')
    except Exception:  # noqa: BLE001 — a row that cannot be read is an empty draft, never a crash
        return []


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return f if math.isfinite(f) else 0.0


def _txt(v, n=200):
    return ' '.join(str(v if isinstance(v, (str, int, float)) and not isinstance(v, bool) else '').split())[:n]


def _id(p):
    return _txt(p.get('id'), 80)


def _items(p):
    return [(_txt(i.get('desc')).upper(), round(_num(i.get('qty')), 3), _txt(i.get('uom'), 12).upper())
            for i in (p.get('items') if isinstance(p.get('items'), list) else []) if isinstance(i, dict) and _txt(i.get('desc'))]


def _n(p):
    return max(1, int(round(_num(p.get('n')) or 1)))


def _dims(p):
    return tuple(round(_num(p.get(k)), 3) for k in ('L', 'W', 'H'))


def _kg_each(p):
    return round(_num(p.get('kgEach')) or (_num(p.get('kg')) / _n(p)), 2)


def _content(p):
    """What a package is, without its number: how many, its size and weight, what is inside."""
    return (_n(p), _dims(p), _kg_each(p), tuple(sorted(_items(p))))


def _cbm(p):
    d = _dims(p)
    return d[0] * d[1] * d[2] * _n(p)


def _kg(p):
    return _kg_each(p) * _n(p)


def totals(packages):
    pk = [p for p in (packages or []) if isinstance(p, dict)]
    return {'packages': sum(_n(p) for p in pk), 'lines': len(pk), 'cbm': round(sum(_cbm(p) for p in pk), 3), 'kg': round(sum(_kg(p) for p in pk), 1)}


def same(a, b):
    """Two sets of package rows that say the same thing (the same packages in the same order)."""
    a = [p for p in (a or []) if isinstance(p, dict)]
    b = [p for p in (b or []) if isinstance(p, dict)]
    return len(a) == len(b) and all(_id(x).upper() == _id(y).upper() and _content(x) == _content(y) for x, y in zip(a, b))


def _q(v):
    v = round(v, 3)
    return ('%d' % v) if v == int(v) else ('%.3f' % v).rstrip('0').rstrip('.')


def _size(d):
    return '%.2f × %.2f × %.2f m' % d


def _brief(p):
    return {'id': _id(p), 'desc': _txt(p.get('desc'), 120), 'n': _n(p), 'dims': list(_dims(p)), 'kg': round(_kg(p), 1), 'cbm': round(_cbm(p), 3),
            'sec': _txt(p.get('sec'), 60)}


def _what(a, b):
    """In words, what is different between package a (before) and b (now)."""
    out = []
    if _n(a) != _n(b):
        out.append('%d → %d packages' % (_n(a), _n(b)))
    if _dims(a) != _dims(b):
        out.append('size %s → %s' % (_size(_dims(a)), _size(_dims(b))))
    if abs(_kg_each(a) - _kg_each(b)) >= 0.5:
        out.append('weight %s → %s kg%s' % (_q(_kg_each(a)), _q(_kg_each(b)), ' each' if max(_n(a), _n(b)) > 1 else ''))
    ia, ib = {}, {}
    for d, q, u in _items(a):
        ia[(d, u)] = ia.get((d, u), 0) + q
    for d, q, u in _items(b):
        ib[(d, u)] = ib.get((d, u), 0) + q
    lines = []
    for k in ib:
        if k not in ia:
            lines.append('+ %s %s %s' % (k[0], _q(ib[k]), k[1]))
        elif abs(ia[k] - ib[k]) > 1e-9:
            lines.append('%s: %s → %s %s' % (k[0], _q(ia[k]), _q(ib[k]), k[1]))
    for k in ia:
        if k not in ib:
            lines.append('− %s %s %s' % (k[0], _q(ia[k]), k[1]))
    out += [x.strip() for x in lines[:8]]
    if len(lines) > 8:
        out.append('… and %d more item lines' % (len(lines) - 8))
    if not out and _txt(a.get('desc')).upper() != _txt(b.get('desc')).upper():
        out.append('named “%s” → “%s”' % (_txt(a.get('desc'), 60), _txt(b.get('desc'), 60)))
    return out


def diff(old, new):
    """What changed from `old` to `new` (two lists of package rows), package by package.
    A package is followed by its number first; a package whose number changed but nothing else is "renumbered" —
    when the packer inserts one package, every number after it moves, and that is not a change of the cargo."""
    old = [p for p in (old or []) if isinstance(p, dict)]
    new = [p for p in (new or []) if isinstance(p, dict)]
    used_old, pair, renum = set(), {}, {}

    def index(key):
        m = {}
        for i, p in enumerate(old):
            if i not in used_old:
                m.setdefault(key(p), []).append(i)
        return m

    def match(key, into):
        free = index(key)
        for j, p in enumerate(new):
            if j in pair or j in renum:
                continue
            c = free.get(key(p))
            if c:
                i = c.pop(0)
                into[j] = i
                used_old.add(i)
    match(lambda p: (_id(p).upper(), _content(p)), pair)     # 1) the same number, the same content
    match(_content, renum)                                   # 2) the same content under another number: renumbered
    # 3) what is left: the most alike first — the same goods inside (and the same size); the number only breaks a tie.
    #    A package that moved to another number AND lost two bags is still that package, not one taken off and one added.
    left_new = [j for j in range(len(new)) if j not in pair and j not in renum]
    left_old = [i for i in range(len(old)) if i not in used_old]
    if left_new and left_old and len(left_new) * len(left_old) <= 250000:
        names = lambda p: {d for d, _, _ in _items(p)}
        no, nn = {i: names(old[i]) for i in left_old}, {j: names(new[j]) for j in left_new}
        cands = []
        for j in left_new:
            for i in left_old:
                union = len(nn[j] | no[i])
                jac = len(nn[j] & no[i]) / union if union else 0.0
                same_id = bool(_id(new[j])) and _id(new[j]).upper() == _id(old[i]).upper()
                same_size = any(_dims(new[j])) and _dims(new[j]) == _dims(old[i])
                if jac >= 0.5:
                    cands.append((-(jac * 2 + (0.6 if same_size else 0) + (0.5 if same_id else 0)), j, i))
        for _, j, i in sorted(cands):
            if j not in pair and i not in used_old:
                pair[j] = i
                used_old.add(i)
    match(lambda p: _id(p).upper(), pair)                    # 4) the same number, whatever is inside it now
    rows = []
    for j, p in enumerate(new):
        if j in renum:
            a = old[renum[j]]
            rows.append({'kind': 'renumbered', 'id': _id(p), 'was': _id(a), 'now': _brief(p), 'what': ['was %s — nothing else changed' % (_id(a) or 'without a number')],
                         'dN': 0, 'dCbm': 0.0, 'dKg': 0.0, 'at': j})
        elif j in pair:
            a = old[pair[j]]
            if _content(a) != _content(p):
                moved = _id(a).upper() != _id(p).upper()
                rows.append({'kind': 'changed', 'id': _id(p), 'before': _brief(a), 'now': _brief(p), 'what': (['was %s' % (_id(a) or 'without a number')] if moved else []) + _what(a, p),
                             **({'was': _id(a)} if moved else {}),
                             'dN': _n(p) - _n(a), 'dCbm': round(_cbm(p) - _cbm(a), 3), 'dKg': round(_kg(p) - _kg(a), 1), 'at': j})
        else:
            rows.append({'kind': 'added', 'id': _id(p), 'now': _brief(p), 'what': ['new on this draft'], 'dN': _n(p), 'dCbm': round(_cbm(p), 3), 'dKg': round(_kg(p), 1), 'at': j})
    for i, a in enumerate(old):
        if i not in used_old:
            rows.append({'kind': 'removed', 'id': _id(a), 'before': _brief(a), 'what': ['no longer on the list'], 'dN': -_n(a), 'dCbm': round(-_cbm(a), 3), 'dKg': round(-_kg(a), 1), 'at': None})
    same_n = len(new) - sum(1 for r in rows if r['kind'] in ('added', 'changed', 'renumbered'))
    kept = [pair[j] for j in sorted(pair)]
    count = {k: sum(1 for r in rows if r['kind'] == k) for k in ('added', 'removed', 'changed', 'renumbered')}
    rank = {'added': 0, 'removed': 1, 'changed': 2, 'renumbered': 3}
    rows.sort(key=lambda r: (rank[r['kind']], -abs(r['dCbm']), r['id']))
    return {'rows': rows[:600], 'more': max(0, len(rows) - 600), 'count': count, 'same': same_n, 'reordered': kept != sorted(kept),
            'before': totals(old), 'now': totals(new)}


def _state(cx, list_id):
    r = cx.execute('SELECT draft_no,status,changed_at,changed_by,reopened FROM bm_packing_list_state WHERE list_id=?', (list_id,)).fetchone()
    return {'no': int(r[0] or 1), 'status': r[1] or 'draft', 'at': r[2] or '', 'by': r[3] or '', 'reopened': bool(r[4])} if r else \
        {'no': 1, 'status': 'draft', 'at': '', 'by': '', 'reopened': False}


def _put_state(cx, list_id, st):
    if cx.execute('SELECT 1 FROM bm_packing_list_state WHERE list_id=?', (list_id,)).fetchone():
        cx.execute('UPDATE bm_packing_list_state SET draft_no=?,status=?,changed_at=?,changed_by=?,reopened=? WHERE list_id=?',
                   (st['no'], st['status'], st['at'], st['by'], 1 if st.get('reopened') else 0, list_id))
    else:
        cx.execute('INSERT INTO bm_packing_list_state(list_id,draft_no,status,changed_at,changed_by,reopened) VALUES(?,?,?,?,?,?)',
                   (list_id, st['no'], st['status'], st['at'], st['by'], 1 if st.get('reopened') else 0))


def archive(cx, list_id, old_row, who=''):
    """Called by packing_history.save, in its transaction, when a saved list is about to be replaced by other rows:
    old_row = (file, totals json, packages json, saved_at, saved_by). Returns the number of the new current draft."""
    ensure(cx)
    st = _state(cx, list_id)
    cx.execute('INSERT INTO bm_packing_list_drafts(id,list_id,draft_no,file,totals,packages,saved_at,saved_by) VALUES(?,?,?,?,?,?,?,?)',
               (str(uuid.uuid4()), list_id, st['no'], old_row[0] or '', old_row[1] or '{}', _pack(_unpack(old_row[2])), old_row[3] or '', old_row[4] or ''))
    # keep the newest MAX_DRAFTS and always the first one
    nos = [int(r[0]) for r in cx.execute('SELECT draft_no FROM bm_packing_list_drafts WHERE list_id=? ORDER BY draft_no', (list_id,)).fetchall()]
    for n in nos[1:len(nos) - MAX_DRAFTS + 1] if len(nos) > MAX_DRAFTS else []:
        cx.execute('DELETE FROM bm_packing_list_drafts WHERE list_id=? AND draft_no=?', (list_id, n))
    was_final = st['status'] == 'final'
    st.update(no=st['no'] + 1, status='draft', reopened=was_final)     # saved again after "final": a draft again, and it says so
    if was_final:
        st.update(at=datetime.now(timezone.utc).isoformat(), by=who)
    _put_state(cx, list_id, st)
    return st['no']


def forget(cx, list_id):
    """The list was deleted: its drafts go with it."""
    ensure(cx)
    cx.execute('DELETE FROM bm_packing_list_drafts WHERE list_id=?', (list_id,))
    cx.execute('DELETE FROM bm_packing_list_state WHERE list_id=?', (list_id,))


def _check_id(list_id):
    if not re.fullmatch(UUID, str(list_id or '')):
        raise DraftError('Unknown packing list')
    return str(list_id)


def _current(cx, list_id):
    r = cx.execute('SELECT label,file,totals,packages,saved_at,saved_by,info FROM bm_packing_list_history WHERE id=?', (list_id,)).fetchone()
    if not r:
        raise KeyError('Packing list not found')
    return r


def states(ids=None):
    """{list id: {'no', 'status'}} for the Shipments table (a list never saved again is Draft 1)."""
    with _connect() as cx:
        rows = cx.execute('SELECT list_id,draft_no,status,reopened FROM bm_packing_list_state').fetchall()
    return {str(r[0]): {'no': int(r[1] or 1), 'status': r[2] or 'draft', 'reopened': bool(r[3])} for r in rows}


def overview(list_id, against=None):
    """The drafts of one saved list and what changed since the draft before (or since draft `against`)."""
    list_id = _check_id(list_id)
    with _connect() as cx:
        cur = _current(cx, list_id)
        st = _state(cx, list_id)
        rows = cx.execute('SELECT draft_no,file,totals,saved_at,saved_by FROM bm_packing_list_drafts WHERE list_id=? ORDER BY draft_no DESC', (list_id,)).fetchall()
        drafts = [{'no': int(r[0]), 'file': r[1] or '', 'totals': _json(r[2]), 'savedAt': r[3] or '', 'savedBy': r[4] or ''} for r in rows]
        pick = None
        if drafts:
            try:
                want = int(against) if against not in (None, '') else drafts[0]['no']
            except (TypeError, ValueError):
                want = drafts[0]['no']
            pick = want if any(d['no'] == want for d in drafts) else drafts[0]['no']
        changes = None
        if pick is not None:
            old = cx.execute('SELECT packages FROM bm_packing_list_drafts WHERE list_id=? AND draft_no=?', (list_id, pick)).fetchone()
            changes = diff(_unpack(old[0]) if old else [], _unpack(cur[3]))
    return {'id': list_id, 'label': cur[0], 'no': st['no'], 'status': st['status'], 'statusAt': st['at'], 'statusBy': st['by'], 'reopened': st['reopened'],
            'current': {'no': st['no'], 'file': cur[1] or '', 'totals': _json(cur[2]), 'savedAt': cur[4] or '', 'savedBy': cur[5] or ''},
            'drafts': drafts, 'against': pick, 'changes': changes}


def _json(text):
    try:
        v = json.loads(text or '{}')
        return v if isinstance(v, dict) else {}
    except (TypeError, ValueError):
        return {}


def compare_upload(list_id, packages):
    """A list read from a file, not saved yet, against the saved list it may be the next draft of."""
    list_id = _check_id(list_id)
    if not isinstance(packages, list):
        raise DraftError('Nothing to compare')
    with _connect() as cx:
        cur = _current(cx, list_id)
        st = _state(cx, list_id)
    d = diff(_unpack(cur[3]), packages[:3000])
    moved = d['count']['added'] + d['count']['removed'] + d['count']['changed']
    lines = max(1, max(d['before']['lines'], d['now']['lines']))
    return {'id': list_id, 'label': cur[0], 'no': st['no'], 'status': st['status'], 'savedAt': cur[4] or '', 'savedBy': cur[5] or '',
            'changes': d, 'alike': round(max(0.0, 1 - moved / lines), 3), 'identical': moved == 0 and not d['count']['renumbered'] and not d['reordered']}


def set_status(list_id, status, actor=None):
    list_id = _check_id(list_id)
    if status not in ('draft', 'final'):
        raise DraftError('The status is "draft" or "final"')
    who = audit_actor.actor_name(actor)
    with _connect() as cx:
        cur = _current(cx, list_id)
        st = _state(cx, list_id)
        before = st['status']
        st.update(status=status, at=datetime.now(timezone.utc).isoformat(), by=who, reopened=False)
        _put_state(cx, list_id, st)
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'packing-list', list_id, 'final' if status == 'final' else 'draft', actor, before={'status': before}, after={'label': cur[0], 'draft': st['no']})
        cx.commit()
    return {'id': list_id, 'no': st['no'], 'status': status, 'statusAt': st['at'], 'statusBy': who}


def restore(list_id, no, actor=None):
    """Bring an earlier draft back as the current one. The current rows are kept as a draft first — nothing is lost."""
    list_id = _check_id(list_id)
    try:
        no = int(no)
    except (TypeError, ValueError):
        raise DraftError('Which draft?') from None
    import packing_history
    with _connect() as cx:
        cur = _current(cx, list_id)
        row = cx.execute('SELECT file,packages FROM bm_packing_list_drafts WHERE list_id=? AND draft_no=?', (list_id, no)).fetchone()
        if not row:
            raise KeyError('That draft is no longer kept')
        label, info = cur[0], _json(cur[6])
    r = packing_history.save({'label': label, 'file': row[0] or '', 'info': info, 'packages': _unpack(row[1])}, actor)
    return {'id': r['id'], 'label': r['label'], 'no': r.get('draft'), 'restored': no}
