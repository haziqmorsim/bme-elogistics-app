"""1D16 · Quote Data › Fixed Prices: prices that do not change from job to job (fumigation per 40ft container, per case,
insurance per shipment, a forwarder's document fee …). One row a price: the service, what is charged, the supplier, RM, the unit, until when (blank = no
end date) and a note. A job adds one with a click: the supplier, the price and the unit are filled in, the quantity comes
from the job's own containers, CBM or weight (web/fixed_price_calc.js).

A job keeps the price it took. Changing or deleting a price here never changes a job. Every change is in the audit log."""
import datetime
import json
import re
import threading
import uuid
from pathlib import Path

import audit_actor
import db_backend as db
import once

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
KINDS = ('Fumigation', 'Insurance', 'Other service', 'Forwarder fee')   # the last one: a fee of the comparison, in that forwarder's column
MAX_ROWS = 2000
TABLE = ("CREATE TABLE IF NOT EXISTS bm_fixed_prices (id TEXT PRIMARY KEY, kind TEXT NOT NULL, supplier TEXT NOT NULL, payload TEXT NOT NULL, "
         "created_at TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by TEXT NOT NULL DEFAULT '')")
UUID = re.compile(r'[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}')
_lock = threading.Lock()
_ready = set()


class PriceError(ValueError):
    pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()   # with the fraction: two saves in one second are two stamps


def _today():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()


def _clean(v, n=200):
    return ' '.join(str(v if v is not None else '').split())[:n]


def _conn():
    c = db.connect(DB, timeout=15)
    with _lock:
        key = str(DB)
        if key not in _ready:
            c.execute(TABLE)
            c.commit()
            _ready.add(key)
    return c


def _who(actor):
    a = actor or {}
    return _clean(a.get('display_name') or a.get('username') or a.get('email') or 'Someone', 80)


def _id(v):
    s = str(v or '')
    if not UUID.fullmatch(s):
        raise KeyError('This price is not in the list any more')
    return s.lower()


UNITS = {'CONT': 'CONT', 'CONTS': 'CONT', 'CNTR': 'CONT', 'CONTAINER': 'CONT', 'CONTAINERS': 'CONT',
         'CASE': 'CASE', 'CASES': 'CASE', 'CS': 'CASE', 'CRATE': 'CRATE', 'CRATES': 'CRATE', 'PACKAGE': 'PACKAGE', 'PACKAGES': 'PACKAGE', 'PKG': 'PACKAGE',
         'PKGS': 'PACKAGE', 'PALLET': 'PALLET', 'PALLETS': 'PALLET', 'CBM': 'CBM', 'M3': 'CBM', 'M³': 'CBM', 'RT': 'RT', 'W/M': 'RT', 'FRT': 'RT',
         'TON': 'TON', 'TONS': 'TON', 'TONNE': 'TON', 'TONNES': 'TON', 'MT': 'TON', 'KG': 'KG', 'KGS': 'KG', 'TRIP': 'TRIP', 'TRIPS': 'TRIP',
         'SHIPMENT': 'SHIPMENT', 'SHIPMENTS': 'SHIPMENT', 'SHPT': 'SHIPMENT', 'SHP': 'SHIPMENT', 'SET': 'SET', 'SETS': 'SET', 'LOT': 'LOT', 'JOB': 'JOB',
         'BL': 'B/L', 'B/L': 'B/L', 'DAY': 'DAY', 'DAYS': 'DAY'}


def unit_of(v):
    """'40ft container', "per 40'", '40 foot' -> 40FT; 'per case', 'cases' -> CASE; a unit not known stays as typed."""
    w = re.sub(r'^PER\s+', '', _clean(v, 40).upper()).strip(' .')
    m = re.fullmatch(r"(20|40|45)\s*(?:FT|FEET|FOOT|FOOTER|'|’)?\s*(?:CONT|CONTS|CNTR|CONTAINER|CONTAINERS)?", w)
    if m:
        return m.group(1) + 'FT'
    return UNITS.get(w, w[:20])


def _words(unit):
    u = str(unit or '')
    return u[:2] + 'ft container' if re.fullmatch(r'\d\dFT', u) else 'container' if u == 'CONT' else u if '/' in u or u in ('CBM', 'RT') else u.lower()


def clean_price(q):
    if not isinstance(q, dict):
        raise PriceError('Nothing to save')
    kind = q.get('kind') if q.get('kind') in KINDS else 'Other service'
    supplier = _clean(q.get('supplier'), 80)
    if len(supplier) < 2:
        raise PriceError('Whose price is it? Write the supplier')
    unit = unit_of(q.get('unit'))
    if not unit or re.fullmatch(r'[\d\s.,]+', unit):          # 1D21: "1,250.50" there is the price, typed in the box of the unit
        raise PriceError('The price is per what? Write the unit, e.g. 40ft container or case')
    s = re.sub(r'^(RM|MYR)\s*', '', str(q.get('rate') if q.get('rate') is not None else '').strip(), flags=re.I)
    if not s:
        raise PriceError('Write the price in RM')
    if ',' in s and re.fullmatch(r'\d{1,3}(,\d{3})+(\.\d*)?', s):   # 1D19: 1,250.00 — but "40,5" is not 405
        s = s.replace(',', '')
    if not re.fullmatch(r'\d{1,8}(\.\d{1,4})?', s) or not 0 < float(s) <= 10_000_000:
        raise PriceError('"%s" is not a price in RM' % _clean(q.get('rate'), 20))
    name = _clean(q.get('name'), 160)
    if not name:
        if kind in ('Other service', 'Forwarder fee'):
            raise PriceError('Write what is charged')
        name = kind
    until = _clean(q.get('validUntil'), 10)
    if until:
        try:
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', until):
                raise ValueError
            datetime.date.fromisoformat(until)
        except ValueError:
            raise PriceError('Valid until: "%s" is not a date' % until) from None
    return {'kind': kind, 'name': name, 'supplier': supplier, 'rate': round(float(s), 4), 'unit': unit, 'validUntil': until, 'note': _clean(q.get('note'), 300)}


def _same(a):
    k = lambda v: re.sub(r'[^A-Z0-9]', '', str(v or '').upper())
    return (a.get('kind'), k(a.get('name')), k(a.get('supplier')), k(a.get('unit')))


def _public(row):
    q = json.loads(row[1] or '{}')
    q.update({'id': row[0], 'createdAt': row[2], 'updatedAt': row[3], 'updatedBy': row[4]})
    q['expired'] = bool(q.get('validUntil') and q['validUntil'] < _today())
    return q


COLS = 'SELECT id, payload, created_at, updated_at, updated_by FROM bm_fixed_prices '


def list_prices():
    with _conn() as c:
        rows = [_public(r) for r in c.execute(COLS).fetchall()]
    return sorted(rows, key=lambda x: (KINDS.index(x['kind']) if x.get('kind') in KINDS else 9, str(x.get('supplier')).upper(), str(x.get('name')).upper(), str(x.get('unit'))))


def get(pid):
    pid = _id(pid)
    with _conn() as c:
        r = c.execute(COLS + 'WHERE id=?', (pid,)).fetchone()
    if not r:
        raise KeyError('This price is not in the list any more')
    return _public(r)


def _no_twin(c, rec, but=None):
    for pid, payload in c.execute('SELECT id, payload FROM bm_fixed_prices WHERE kind=?', (rec['kind'],)).fetchall():
        old = json.loads(payload or '{}')
        if pid != but and _same(old) == _same(rec):
            raise PriceError('%s already has a price for %s per %s (RM %s) — change that one' % (old.get('supplier'), old.get('name'), _words(old.get('unit')), format(old.get('rate') or 0, ',.2f')))


def create(q, actor):
    rec = clean_price(q)
    now, who, pid = _now(), _who(actor), once.new_id(q) or str(uuid.uuid4())
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        made = c.execute('SELECT payload, updated_at FROM bm_fixed_prices WHERE id=?', (pid,)).fetchone()
        if made and not once.mine(json.loads(made[0] or '{}'), actor, made[1]):
            raise PriceError('This price was saved already and changed since — it is in the list')
        if not made:
            if c.execute('SELECT COUNT(*) FROM bm_fixed_prices').fetchone()[0] >= MAX_ROWS:
                raise PriceError('The list is full (%d prices) — delete old ones first' % MAX_ROWS)
            _no_twin(c, rec)
            once.stamp(rec, actor, now)
            c.execute('INSERT INTO bm_fixed_prices(id, kind, supplier, payload, created_at, updated_at, updated_by) VALUES(?,?,?,?,?,?,?)',
                      (pid, rec['kind'], rec['supplier'], json.dumps(rec, ensure_ascii=False), now, now, who))
            audit_actor.log_event(c, 'fixed_price', pid, 'CREATE', actor, after=rec)
            c.commit()
    return update(pid, dict(q, stamp=made[1]), actor) if made else get(pid)   # 1D21: the same new form sent again changes the price it made


def update(pid, q, actor):
    """`q.stamp` is the updatedAt the page read: when someone saved the same price meanwhile, nothing is overwritten."""
    pid = _id(pid)
    rec = clean_price(q)
    now, who = _now(), _who(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        r = c.execute('SELECT payload, updated_at FROM bm_fixed_prices WHERE id=?', (pid,)).fetchone()
        if not r:
            raise KeyError('This price is not in the list any more')
        if q.get('stamp') and str(q.get('stamp')) != str(r[1]) and not once.mine(json.loads(r[0] or '{}'), actor, r[1]):
            raise PriceError('Someone changed this price a moment ago — it was read again; make your change once more')
        _no_twin(c, rec, pid)
        once.stamp(rec, actor, now)
        c.execute('UPDATE bm_fixed_prices SET kind=?, supplier=?, payload=?, updated_at=?, updated_by=? WHERE id=?',
                  (rec['kind'], rec['supplier'], json.dumps(rec, ensure_ascii=False), now, who, pid))
        audit_actor.log_event(c, 'fixed_price', pid, 'UPDATE', actor, before=json.loads(r[0] or '{}'), after=rec)
        c.commit()
    return get(pid)


def delete(pid, actor):
    pid = _id(pid)
    with _conn() as c:
        r = c.execute('SELECT payload FROM bm_fixed_prices WHERE id=?', (pid,)).fetchone()
        if not r:
            raise KeyError('This price is not in the list any more')
        c.execute('DELETE FROM bm_fixed_prices WHERE id=?', (pid,))
        audit_actor.log_event(c, 'fixed_price', pid, 'DELETE', actor, before=json.loads(r[0] or '{}'))
        c.commit()
    return {'deleted': pid}


def save_many(items, actor):
    """1D19 · the rows of an imported price list (fixed_price_import.read) that were left ticked: all of them, or none when one
    cannot be saved. items: [{'price': {…}, 'id': the price it changes or '', 'stamp': when that one was last saved}]."""
    if not isinstance(items, list) or not items:
        raise PriceError('Tick at least one price')
    if len(items) > 500:
        raise PriceError('At most 500 prices at a time')
    recs = []
    for i, x in enumerate(items):
        x = x if isinstance(x, dict) else {}
        try:
            recs.append((clean_price(x.get('price')), _id(x['id']) if x.get('id') else '', str(x.get('stamp') or '')))
        except KeyError as exc:
            raise PriceError(str(exc).strip("'")) from None
        except PriceError as exc:
            raise PriceError('Price %d: %s' % (i + 1, exc)) from None
    now, who, made, changed = _now(), _who(actor), 0, 0
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rows = {r[0]: (json.loads(r[1] or '{}'), str(r[2])) for r in c.execute('SELECT id, payload, updated_at FROM bm_fixed_prices').fetchall()}
        keys = {_same(p): pid for pid, (p, _) in rows.items()}
        for rec, pid, stamp in recs:
            twin = keys.get(_same(rec))
            if pid and pid not in rows:
                raise PriceError('%s, %s is not in the list any more — import the file again' % (rec['name'], rec['supplier']))
            if pid and stamp and stamp != rows[pid][1]:
                raise PriceError('Someone changed %s, %s a moment ago — import the file again' % (rec['name'], rec['supplier']))
            if twin and twin != pid:
                raise PriceError('%s already has a price for %s per %s — import the file again' % (rec['supplier'], rec['name'], _words(rec['unit'])))
            text = json.dumps(rec, ensure_ascii=False)
            if pid:
                c.execute('UPDATE bm_fixed_prices SET kind=?, supplier=?, payload=?, updated_at=?, updated_by=? WHERE id=?', (rec['kind'], rec['supplier'], text, now, who, pid))
                audit_actor.log_event(c, 'fixed_price', pid, 'UPDATE', actor, before=rows[pid][0], after=rec)
                changed += 1
            else:
                if len(rows) >= MAX_ROWS:
                    raise PriceError('The list is full (%d prices) — delete old ones first' % MAX_ROWS)
                pid = str(uuid.uuid4())
                c.execute('INSERT INTO bm_fixed_prices(id, kind, supplier, payload, created_at, updated_at, updated_by) VALUES(?,?,?,?,?,?,?)',
                          (pid, rec['kind'], rec['supplier'], text, now, now, who))
                audit_actor.log_event(c, 'fixed_price', pid, 'CREATE', actor, after=rec)
                made += 1
            rows[pid] = (rec, now)
            keys[_same(rec)] = pid
        c.commit()
    return {'made': made, 'changed': changed}
