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


# 1D22 · a price of its own for a high cube, an open top, a flat rack or a reefer (web/fixed_price_calc.js has the same)
BOXES = {'HC': 'HC', 'HQ': 'HC', 'HIGHCUBE': 'HC', 'OT': 'OT', 'OPENTOP': 'OT', 'FR': 'FR', 'FLATRACK': 'FR', 'RF': 'RF', 'RH': 'RF', 'REEFER': 'RF'}
SIZED = {'HC': 'HC container', 'OT': 'ft open top', 'FR': 'ft flat rack', 'RF': 'ft reefer', 'FT': 'ft container'}


def unit_of(v):
    """'40ft container', "per 40'", '40 foot' -> 40FT; "40'HC", '40HQ container' -> 40HC; 'per case', 'cases' -> CASE; a unit not known
    stays as typed."""
    w = re.sub(r'^PER\s+', '', _clean(v, 40).upper()).strip(' .')
    m = re.fullmatch(r"(20|40|45)\s*(?:FT|FEET|FOOT|FOOTER|'|’)?\s*(GP|DC|DV|HC|HQ|HIGH\s?CUBE|OT|OPEN\s?TOP|FR|FLAT\s?RACK|RF|RH|REEFER)?\s*(?:CONT|CONTS|CNTR|CONTAINER|CONTAINERS)?", w)
    if m:
        k = BOXES.get(re.sub(r'\s', '', m.group(2) or ''), 'FT')
        return m.group(1) + ('FT' if m.group(1) == '45' or m.group(1) == '20' and k == 'HC' else k)
    return UNITS.get(w, w[:20])


# 1D22 · "Fumigation, 40ft container" per 40ft and "Fumigation" per 40ft are one service at one size: the same as boxIn, unitOf and
# baseName of web/fixed_price_calc.js
_BOX = re.compile(r"(^|[^\d.,a-z])(20|40|45)\s*(?:('|’|ft\b|feet\b|foot\b|footer\b)\s*)?-?\s*"
                  r"(gp|dc|dv|hc|hq|high\s*cube|ot|open\s*top|fr|flat\s*rack|rf|rh|reefer)?(?![a-z0-9])\s*(containers?\b|cntrs?\b|conts?\b)?", re.I | re.A)


def _one_box(t):
    """(size, start, end) of the only container size a name says, or None ("20ft / 40ft" says two)."""
    def first(at):
        m = _BOX.search(t[at:])
        if not m or not (m.group(3) or m.group(4) or m.group(5)):
            return None
        k = BOXES.get(re.sub(r'\s', '', (m.group(4) or '').upper()), 'FT')
        return m.group(2) + ('FT' if m.group(2) == '45' or m.group(2) == '20' and k == 'HC' else k), at + m.start() + len(m.group(1)), at + m.end()
    b = first(0)
    return b if b and not first(b[2]) else None


def unit_for(p):
    """What one price is per: its unit, or the size its name says when the unit does not say it."""
    u, b = unit_of(p.get('unit')), _one_box(str(p.get('name') or ''))
    return b[0] if b and (u == 'CONT' or re.fullmatch(r'(20|40)FT', u) and b[0][:2] == u[:2]) else u


def base_name(p):
    """The service without what the price is per: "Fumigation, 40ft container", "Document fee (per B/L)" -> "Fumigation", "Document fee"."""
    name, u = str(p.get('name') or '').strip(), unit_for(p)
    b, w = _one_box(name), _words(u)
    t = name[:b[1]] + ' ' + name[b[2]:] if b and (b[0] == u or re.fullmatch(r'(20|40|45)(FT|HC|OT|FR|RF)', u) and b[0] == u[:2] + 'FT') else name
    if w:
        t = re.sub(r'\s*(?:,\s*(?:per\s+)?|\(\s*(?:per\s+)?|\bper\s+)' + re.escape(w) + r's?\s*\)?\s*$', '', t, flags=re.I)
    t = re.sub(r'\s+,', ',', re.sub(r'\s{2,}', ' ', re.sub(r'\(\s*(?:per|for)?\s*\)', ' ', t, flags=re.I))).strip()
    t = re.sub(r'(?:\s+(?:per|for|of|a))*[\s,;:(/–—-]*$', '', t, flags=re.I).strip()
    return t if re.search(r'[a-z]{3}', t, re.I) else name


def _words(unit):
    u = str(unit or '')
    m = re.fullmatch(r'(20|40|45)(FT|HC|OT|FR|RF)', u)
    return m.group(1) + SIZED[m.group(2)] if m else 'container' if u == 'CONT' else u if '/' in u or u in ('CBM', 'RT') else u.lower()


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


def letters(v):
    return re.sub(r'[\W_]+', '', str(v or '').upper())            # 1D22: every letter counts, not only A to Z


def _same(a):
    # 1D22: "Harbour Example" and "Harbour Example Sdn Bhd" are one supplier, as on the page (hk in web/fixed_prices.js)
    who = str(a.get('supplier') or '').upper()
    who = letters(re.sub(r'\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b', '', who)) or letters(who) or who.strip()
    return (a.get('kind'), letters(base_name(a)), who, letters(unit_for(a)))


def _public(row):
    q = json.loads(row[1] or '{}')
    q.update({'id': row[0], 'createdAt': row[2], 'updatedAt': row[3], 'updatedBy': row[4], 'unit': unit_of(q.get('unit'))})   # 1D22: "40HC container" typed before is 40HC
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


def create_many(prices, actor):
    """1D22 · one supplier's prices for a service typed together (a 20ft, a 40ft, a 40HC …): all of them are saved, or none and what is
    wrong is said. Sent again after a lost answer they are the same prices (`newId` of each)."""
    if not isinstance(prices, list) or not prices:
        raise PriceError('Write a price in RM for at least one of them')
    if len(prices) > 40:
        raise PriceError('At most 40 prices at a time')
    recs = [(clean_price(q), once.new_id(q) or str(uuid.uuid4())) for q in prices]
    twice = {_same(r) for r, _ in recs}
    if len(twice) < len(recs):
        raise PriceError('Two of these prices are per the same thing: keep one of them')
    now, who = _now(), _who(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        have = {r[0]: r for r in c.execute('SELECT id, payload, updated_at FROM bm_fixed_prices').fetchall()}
        if len(have) + len(recs) > MAX_ROWS:
            raise PriceError('The list is full (%d prices) — delete old ones first' % MAX_ROWS)
        for rec, pid in recs:
            old = have.get(pid)
            if old:
                if not once.mine(json.loads(old[1] or '{}'), actor, old[2]):
                    raise PriceError('These prices were saved already and changed since — they are in the list')
                was = json.loads(old[1] or '{}')
                if all(was.get(k) == rec[k] for k in rec):
                    continue
                _no_twin(c, rec, pid)                      # sent again, one of them corrected meanwhile
                once.stamp(rec, actor, now)
                c.execute('UPDATE bm_fixed_prices SET kind=?, supplier=?, payload=?, updated_at=?, updated_by=? WHERE id=?', (rec['kind'], rec['supplier'], json.dumps(rec, ensure_ascii=False), now, who, pid))
                audit_actor.log_event(c, 'fixed_price', pid, 'UPDATE', actor, before=was, after=rec)
                continue
            _no_twin(c, rec)
            once.stamp(rec, actor, now)
            c.execute('INSERT INTO bm_fixed_prices(id, kind, supplier, payload, created_at, updated_at, updated_by) VALUES(?,?,?,?,?,?,?)',
                      (pid, rec['kind'], rec['supplier'], json.dumps(rec, ensure_ascii=False), now, now, who))
            audit_actor.log_event(c, 'fixed_price', pid, 'CREATE', actor, after=rec)
        c.commit()
    return [get(pid) for _, pid in recs]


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
        if _same(rec) != _same(json.loads(r[0] or '{}')):   # 1D22: two prices that were the same thing before can still be changed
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
