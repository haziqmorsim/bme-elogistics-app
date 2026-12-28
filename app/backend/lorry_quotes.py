"""1C77 · Lorry Quotes (Shipping › Lorry Quotes) — the hauliers' rate cards, kept and compared.

A haulier sends its rates: a 10 ton lorry so much a trip, a 20 ton so much, a lorry crane so much a day … valid until a
date, and which lorries it can give (available, a few a week, only on request). One record a quotation:

    supplier, their reference, the date of the quotation, valid from / valid until, who to call, notes
    lines: the vehicle, from → to (or blank: any route), the rate in RM and what it is per (trip / day / hour / ton /
           month), whether the lorry is available, a note (book 3 days ahead, tolls not included …)

The page compares the suppliers' rates vehicle by vehicle (and route by route); an expired quotation stays in the list,
marked, and never counts as the lowest. One JSON record a quotation in bm_lorry_quotes; every change is written to the
audit log with what was there before. Same access as the other Shipping pages: reading needs Quotation view, changing
needs Quotation edit (server.py checks it before this module is called).
"""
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
TABLE = ('CREATE TABLE IF NOT EXISTS bm_lorry_quotes (id TEXT PRIMARY KEY, supplier TEXT NOT NULL, valid_until TEXT NOT NULL DEFAULT \'\', '
         'payload TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by TEXT NOT NULL DEFAULT \'\')')
PER = ('Trip', 'Day', 'Hour', 'Ton', 'Month', 'Lot')
AVAIL = ('Available', 'Limited', 'On request', 'Not available')
TOLL = ('Included', 'At cost', 'Not stated')   # toll & permits
MAX_LINES = 80
MAX_QUOTES = 5000
UUID = re.compile(r'[a-fA-F0-9-]{36}')
DATE = re.compile(r'\d{4}-\d{2}-\d{2}')
_ready = set()
_lock = threading.Lock()


class QuoteError(ValueError):
    pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds')   # 1D21: two saves in one second are two stamps


def _today():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()   # 1C91: Malaysia's day (the server runs in UTC)


def _clean(v, n=200):
    return ' '.join(str(v if v is not None else '').split())[:n]


def _text(v, n=1000):
    """Notes keep their lines (a supplier's terms are often a list)."""
    s = str(v if v is not None else '').replace('\r\n', '\n').replace('\r', '\n')
    s = '\n'.join(' '.join(x.split()) for x in s.split('\n'))
    return re.sub(r'\n{3,}', '\n\n', s).strip()[:n]


def _date(v, what, required=False):
    s = _clean(v, 10)
    if not s:
        if required:
            raise QuoteError('%s is needed' % what)
        return ''
    if not DATE.fullmatch(s):
        raise QuoteError('%s: write the date as YYYY-MM-DD' % what)
    try:
        datetime.date.fromisoformat(s)
    except ValueError:
        raise QuoteError('%s: %s is not a date' % (what, s)) from None
    return s


def _money(v, what):
    s = str(v if v is not None else '').strip().replace(',', '')
    s = re.sub(r'^(RM|MYR)\s*', '', s, flags=re.I)
    if s == '':
        return None
    try:
        x = float(s)
    except ValueError:
        raise QuoteError('%s: "%s" is not an amount' % (what, _clean(v, 20))) from None
    if not 0 <= x <= 10_000_000:
        raise QuoteError('%s: the amount is out of range' % what)
    return round(x, 2)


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
        raise KeyError('Lorry quote not found')
    return s.lower()


PER_WORDS = {'TRIP': 'Trip', 'TRIPS': 'Trip', 'JOB': 'Trip', 'DAY': 'Day', 'DAYS': 'Day', 'HOUR': 'Hour', 'HOURS': 'Hour', 'HR': 'Hour', 'HRS': 'Hour',
             'TON': 'Ton', 'TONS': 'Ton', 'TONNE': 'Ton', 'TONNES': 'Ton', 'MT': 'Ton', 'T': 'Ton', 'MONTH': 'Month', 'MONTHS': 'Month', 'LOT': 'Lot', 'LUMP SUM': 'Lot'}


def _per(v):
    """1C79: the unit a rate is for — "tonne", "per trip", "TRIPS" read as the known unit (an unknown word stays a trip)."""
    w = re.sub(r'^PER\s+', '', re.sub(r'\s+', ' ', str(v if isinstance(v, (str, int, float)) else '').strip().upper()))
    return v if v in PER else PER_WORDS.get(w, 'Trip')


def clean_quote(q):
    """What may be saved: bounded fields, a known unit and availability, dates as dates, at least one priced line."""
    if not isinstance(q, dict):
        raise QuoteError('Nothing to save')
    supplier = _clean(q.get('supplier'), 80)
    if len(supplier) < 2:
        raise QuoteError('Who quoted? Write the supplier')
    valid_from = _date(q.get('validFrom'), 'Valid from')
    valid_until = _date(q.get('validUntil'), 'Valid until', required=True)
    if valid_from and valid_from > valid_until:
        raise QuoteError('"Valid until" is before "Valid from"')
    lines, seen = [], set()
    for i, ln in enumerate((q.get('lines') if isinstance(q.get('lines'), list) else [])[:MAX_LINES + 1]):
        if not isinstance(ln, dict):
            continue
        vehicle = _clean(ln.get('vehicle'), 60)
        rate = _money(ln.get('rate'), 'Line %d' % (i + 1))
        if not vehicle and rate is None and not _clean(ln.get('from')) and not _clean(ln.get('to')):
            continue                                           # an empty row left at the end of the table
        if not vehicle:
            raise QuoteError('Line %d: which lorry? (e.g. 10T lorry, 20T 40ft, lorry crane)' % (i + 1))
        per = _per(ln.get('per'))
        avail = ln.get('availability') if ln.get('availability') in AVAIL else 'Available'
        lid = str(ln.get('id') or '')
        if not re.fullmatch(r'[a-f0-9]{10}', lid) or lid in seen:
            lid = uuid.uuid4().hex[:10]
        seen.add(lid)
        units = str(ln.get('units') if ln.get('units') is not None else '').strip()
        if units:
            try:
                units = int(float(units))
            except (ValueError, OverflowError):
                raise QuoteError('Line %d: how many lorries — "%s" is not a number' % (i + 1, _clean(ln.get('units'), 12))) from None
            if not 0 <= units <= 999:
                raise QuoteError('Line %d: how many lorries — out of range' % (i + 1))
        else:
            units = None                                       # not said
        lines.append({'id': lid, 'vehicle': vehicle, 'from': _clean(ln.get('from'), 80), 'to': _clean(ln.get('to'), 80), 'units': units,
                      'rate': rate, 'per': per, 'availability': avail, 'availNote': _clean(ln.get('availNote'), 80),
                      'note': _clean(ln.get('note'), 160)})
    if len(lines) > MAX_LINES:
        raise QuoteError('At most %d lines on one quotation' % MAX_LINES)
    if not lines:
        raise QuoteError('Add at least one lorry and its rate')
    if not any(x['rate'] is not None for x in lines):
        raise QuoteError('Write the rate of at least one lorry')
    t = q.get('terms') if isinstance(q.get('terms'), dict) else {}
    def _int(v, what, hi):
        sv = str(v if v is not None else '').strip()
        if sv == '':
            return None
        try:
            x = float(sv)
        except ValueError:
            raise QuoteError('%s: "%s" is not a number' % (what, _clean(v, 12))) from None
        if not 0 <= x <= hi:
            raise QuoteError('%s: out of range' % what)
        return int(x) if x == int(x) else round(x, 1)
    terms = {'toll': t.get('toll') if t.get('toll') in TOLL else 'Not stated',          # what the rate leaves out changes the real cost
             'waitFree': _int(t.get('waitFree'), 'Free waiting (hours)', 72),
             'waitRate': _money(t.get('waitRate'), 'Waiting (RM per hour)'),
             'payDays': _int(t.get('payDays'), 'Payment (days)', 365)}
    return {'supplier': supplier, 'ref': _clean(q.get('ref'), 60), 'quoteDate': _date(q.get('quoteDate'), 'Quotation date'), 'terms': terms,
            'validFrom': valid_from, 'validUntil': valid_until, 'contact': _clean(q.get('contact'), 80), 'phone': _clean(q.get('phone'), 40),
            'notes': _text(q.get('notes'), 1000), 'lines': lines,
            # 1C78: read from the supplier's own file (Excel / PDF / scan) — its name, kept with the quotation
            'source': {'name': _clean((q.get('source') or {}).get('name'), 120), 'ai': bool((q.get('source') or {}).get('ai'))} if isinstance(q.get('source'), dict) and (q.get('source') or {}).get('name') else None}


def state(q, today=None):
    """'valid', 'soon' (ends within 14 days), 'expired' or 'future' (not valid yet)."""
    t = today or _today()
    if q.get('validUntil') and q['validUntil'] < t:
        return 'expired'
    if q.get('validFrom') and q['validFrom'] > t:
        return 'future'
    if q.get('validUntil'):
        try:
            left = (datetime.date.fromisoformat(q['validUntil']) - datetime.date.fromisoformat(t)).days
        except ValueError:
            left = 99
        if left <= 14:
            return 'soon'
    return 'valid'


def _public(row):
    q = json.loads(row[1] or '{}')
    q['id'] = row[0]
    q['createdAt'], q['updatedAt'] = row[2], row[3]
    q['state'] = state(q)
    return q


def list_quotes():
    with _conn() as c:
        rows = c.execute('SELECT id, payload, created_at, updated_at FROM bm_lorry_quotes ORDER BY valid_until DESC, supplier').fetchall()
    return [_public(r) for r in rows]


def get(qid):
    qid = _id(qid)
    with _conn() as c:
        r = c.execute('SELECT id, payload, created_at, updated_at FROM bm_lorry_quotes WHERE id=?', (qid,)).fetchone()
    if not r:
        raise KeyError('Lorry quote not found')
    return _public(r)


def create(q, actor):
    rec = clean_quote(q)
    now, who = _now(), _who(actor)
    rec.update({'createdBy': who, 'updatedBy': who})
    qid = once.new_id(q) or str(uuid.uuid4())
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # 1C92: one writer at a time
        made = c.execute('SELECT payload, updated_at FROM bm_lorry_quotes WHERE id=?', (qid,)).fetchone()
        n = c.execute('SELECT COUNT(*) FROM bm_lorry_quotes').fetchone()[0]
        if made and not once.mine(json.loads(made[0] or '{}'), actor, made[1]):
            raise QuoteError('This quotation was saved already and changed since — open it from the list')
        if not made and n >= MAX_QUOTES:
            raise QuoteError('The list is full (%d quotations) — delete old ones first' % MAX_QUOTES)
        if not made:
            once.stamp(rec, actor, now)
            c.execute('INSERT INTO bm_lorry_quotes(id, supplier, valid_until, payload, created_at, updated_at, updated_by) VALUES(?,?,?,?,?,?,?)',
                      (qid, rec['supplier'], rec['validUntil'], json.dumps(rec, ensure_ascii=False), now, now, who))
            audit_actor.log_event(c, 'lorry_quote', qid, 'CREATE', actor, after=rec)
            c.commit()
    return update(qid, dict(q, stamp=made[1]), actor) if made else get(qid)   # 1D21: the same new form sent again changes the quotation it made


MAX_EDITS = 30
_KEPT = ('supplier', 'ref', 'quoteDate', 'validFrom', 'validUntil', 'lines', 'terms', 'notes', 'contact', 'phone')


def update(qid, q, actor, reason=''):
    """Save a change. `q.stamp` is the updatedAt the page read: two people saving the same quotation at once — the
    second is told to read it again, nothing is overwritten."""
    qid = _id(qid)
    rec = clean_quote(q)
    now, who = _now(), _who(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # 1C92: the someone-changed-it check and the save in one go
        r = c.execute('SELECT payload, created_at, updated_at FROM bm_lorry_quotes WHERE id=?', (qid,)).fetchone()
        if not r:
            raise KeyError('Lorry quote not found')
        old = json.loads(r[0] or '{}')
        if q.get('stamp') and str(q.get('stamp')) != str(r[2]) and not once.mine(old, actor, r[2]):
            raise QuoteError('Someone changed this quotation a moment ago — it was read again; make your change once more')
        rec.update({'createdBy': old.get('createdBy') or '', 'updatedBy': who})
        if old.get('history'):
            rec['history'] = old['history']          # 1C85: an edit keeps what the quotation replaced before
        if old.get('replacedAt'):
            rec['replacedAt'] = old['replacedAt']
        # 1D25: the figures before each edit, with who changed them and why
        edits = [e for e in (old.get('edits') or []) if isinstance(e, dict)]
        if any((old.get(k) or '') != (rec.get(k) or '') for k in _KEPT):
            import quote_changes
            route = lambda l: ' → '.join(x for x in (l.get('from'), l.get('to')) if x)
            changes = quote_changes.diff(old.get('lines'), rec['lines'], type_k='vehicle', unit_k='per', route=route)
            snap = {k: old.get(k) for k in _KEPT if k != 'supplier' or old.get(k) != rec.get(k)}
            snap.update({'editedAt': now, 'editedBy': who, 'editedByUserId': (actor or {}).get('id'), 'reason': _clean(reason, 300),
                         'changes': [c for c in changes if c.get('dir') != 'same'][:60], 'changeSummary': quote_changes.summary(changes)['text']})
            edits = [snap] + edits[:MAX_EDITS - 1]
        if edits:
            rec['edits'] = edits
        once.stamp(rec, actor, now)
        c.execute('UPDATE bm_lorry_quotes SET supplier=?, valid_until=?, payload=?, updated_at=?, updated_by=? WHERE id=?',
                  (rec['supplier'], rec['validUntil'], json.dumps(rec, ensure_ascii=False), now, who, qid))
        audit_actor.log_event(c, 'lorry_quote', qid, 'UPDATE', actor, before=old, after=rec, coalesce_minutes=10)
        c.commit()
    return get(qid)


MAX_HISTORY = 20


def _sup_key(v):
    return re.sub(r'[^A-Z0-9]', '', re.sub(r'\b(SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|M)\b', '', str(v or '').upper()))


def replace(qid, q, reason, actor):
    """1C85 · the haulier sent a new quotation: it replaces this one. The record keeps its place; what it said before —
    the rates, the validity, the reference, the file — is kept in its history with who replaced it, when and why, and
    rate by rate what went up or down. The supplier must be the same."""
    qid = _id(qid)
    why = _clean(reason, 300)
    if len(why) < 3:
        raise QuoteError('Write why this quotation is replaced — e.g. "new rates from 1 Jan"')
    rec = clean_quote(q)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # 1C92: one replacement at a time
        r = c.execute('SELECT payload, updated_at FROM bm_lorry_quotes WHERE id=?', (qid,)).fetchone()
        if not r:
            raise KeyError('Lorry quote not found')
        old = json.loads(r[0] or '{}')
        # 1D21: the same replacement sent again (its answer was lost): once is enough, also for the e-mails to the managers
        again = once.mine(old, actor, r[1]) and ((old.get('history') or [{}])[0]).get('reason') == why and _figures(old) == _figures(rec)
        if not again:
            _replace(c, qid, old, rec, why, actor)
    return dict(get(qid), again=True) if again else get(qid)


def _figures(q):
    return ([{k: v for k, v in ln.items() if k != 'id'} for ln in q.get('lines') or []],
            [q.get(k) or '' for k in ('ref', 'quoteDate', 'validFrom', 'validUntil', 'notes')])


def _replace(c, qid, old, rec, why, actor):
    import quote_changes
    now, who = _now(), _who(actor)
    a, b = _sup_key(old.get('supplier')), _sup_key(rec['supplier'])
    if a and b and a != b and a not in b and b not in a:
        raise QuoteError(f'This quotation is from {rec["supplier"]}, the one to replace is {old.get("supplier")}\'s — save it as a new quotation instead')
    route = lambda l: ' → '.join(x for x in (l.get('from'), l.get('to')) if x) if (l.get('from') or l.get('to')) else ''
    changes = quote_changes.diff(old.get('lines'), rec['lines'], type_k='vehicle', unit_k='per', route=route)
    before = {k: old.get(k) for k in ('ref', 'quoteDate', 'validFrom', 'validUntil', 'lines', 'terms', 'notes', 'source', 'contact', 'phone')}
    before.update({'replacedAt': now, 'replacedBy': who, 'replacedByUserId': (actor or {}).get('id'), 'reason': why, 'wasState': state(old),
                   'changes': changes[:60], 'changeSummary': quote_changes.summary(changes)['text'],
                   'newRef': rec.get('ref'), 'newValidFrom': rec.get('validFrom'), 'newValidUntil': rec.get('validUntil')})
    history = [h for h in (old.get('history') or []) if isinstance(h, dict)]
    rec.update({'supplier': old.get('supplier') or rec['supplier'], 'createdBy': old.get('createdBy') or '', 'updatedBy': who,
                'replacedAt': now, 'history': [before] + history[:MAX_HISTORY - 1]})
    if old.get('edits'):
        rec['edits'] = old['edits']
    once.stamp(rec, actor, now)
    c.execute('UPDATE bm_lorry_quotes SET supplier=?, valid_until=?, payload=?, updated_at=?, updated_by=? WHERE id=?',
              (rec['supplier'], rec['validUntil'], json.dumps(rec, ensure_ascii=False), now, who, qid))
    audit_actor.log_event(c, 'lorry_quote', qid, 'REPLACE', actor, before=old, after=rec)
    c.commit()


def delete(qid, actor):
    qid = _id(qid)
    with _conn() as c:
        r = c.execute('SELECT payload FROM bm_lorry_quotes WHERE id=?', (qid,)).fetchone()
        if not r:
            raise KeyError('Lorry quote not found')
        c.execute('DELETE FROM bm_lorry_quotes WHERE id=?', (qid,))
        audit_actor.log_event(c, 'lorry_quote', qid, 'DELETE', actor, before=json.loads(r[0] or '{}'))   # what it said stays in the audit log
        c.commit()
    return {'deleted': qid}
