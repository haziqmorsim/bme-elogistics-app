"""1D30 · ask a supplier for a price with a link. Someone here says what has to be shipped (from, to, the containers or the cargo, by when) and
gets one link for each supplier. The supplier opens it without an account, types a price for each fee (or adds its own quotation), and sends it.
It waits here for the approval; approved, it is a quotation in Quote Data and jobs can take its prices. Nothing else of the system can be seen
through a link: not the project, not who else was asked, not what others quote."""
import datetime
import hashlib
import json
import re
import secrets
import threading
import uuid
from pathlib import Path

import audit_actor
import db_backend as db
import job_numbers

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TABLE = ('CREATE TABLE IF NOT EXISTS bm_price_requests (id TEXT PRIMARY KEY, token TEXT NOT NULL UNIQUE, status TEXT NOT NULL, '
         'payload TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)')
# waiting for the supplier · its prices are here · sent back to the supplier · it cannot quote this · approved · turned down · the link was stopped
STATUS = ('sent', 'answered', 'returned', 'declined', 'approved', 'rejected', 'stopped')
OPEN = ('sent', 'returned', 'declined')                # the supplier may type (an answer not decided yet may be corrected as well)
SIZES = ('20FT', '40FT', '40HC', '20OT', '40OT', '20FR', '40FR', '20RF', '40RF')
MODES = {'FCL': 'Containers', 'LCL': 'LCL (shared container)', 'Land': 'Lorry', 'Air': 'Air freight', 'Conventional': 'Vessel or barge'}
PER = {'CONT': 'container', 'W/M': 'CBM or tonne', 'CBM': 'CBM', 'KG': 'kg', 'TON': 'tonne', 'BL': 'B/L', 'SET': 'set', 'SHPT': 'shipment', 'TRIP': 'trip', 'DAY': 'day', 'HOUR': 'hour'}
MIN = ('W/M', 'CBM', 'KG', 'TON')           # charged by size or weight: there may be a minimum
# 1D41: the same list as web/bm_currency.js
CURRENCIES = ('MYR', 'USD', 'SGD', 'IDR', 'CNY', 'EUR', 'THB', 'VND', 'PHP', 'JPY', 'KRW', 'TWD', 'HKD', 'INR', 'BND', 'AUD', 'GBP', 'AED', 'PGK', 'KHR', 'LAK', 'MMK')
MAX_FEES, MAX_FILE, MAX_SENT = 40, 4 * 1024 * 1024, 30       # 4 MB: what the cloud server takes in one piece (the page makes photos small)
_READY = set()
_LOCK = threading.RLock()


class LinkClosed(Exception):
    """The link is stopped or its last day is over; the words say which."""


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _clean(v, n=200):
    return ' '.join(str(v if v is not None else '').split())[:n]


def _text(v, n=1000):
    return re.sub(r'[ \t]+', ' ', re.sub(r'\r\n?', '\n', str(v or ''))).strip()[:n]


def _date(v, what):
    v = _clean(v, 20)
    if not v:
        return ''
    try:
        return datetime.date.fromisoformat(v).isoformat()
    except ValueError:
        raise ValueError(what + ': choose the date')


def _num(v, what, lo=0.0, hi=10_000_000.0, to=4):
    s = str(v if v is not None else '').replace(',', '').strip()
    if not s:
        return None
    try:
        x = float(s)
    except ValueError:
        raise ValueError(f'{what}: “{_clean(v, 20)}” is not a number')
    if not lo <= x <= hi:          # (nan is not between them either)
        raise ValueError(f'{what}: this number cannot be right')
    return round(x, to)


def _conn():
    c = db.connect(DB, timeout=20)
    if str(DB) not in _READY:
        c.execute(TABLE)
        c.commit()
        _private(c)
        _READY.add(str(DB))
    return c


def _private(c):
    """The keys of the links are in this table: only the server reads it, not Supabase's own web address for tables."""
    try:
        for role in ('anon', 'authenticated'):
            if c.execute('SELECT 1 FROM pg_roles WHERE rolname=?', (role,)).fetchone():
                c.execute('REVOKE ALL ON TABLE bm_price_requests FROM ' + role)
        c.commit()
    except Exception:  # noqa: BLE001 — another database, or not ours to change: as the other tables
        try:
            c.rollback()
        except Exception:  # noqa: BLE001
            pass


def _row(c, where, value):
    r = c.execute(f'SELECT payload,token,status,updated_at FROM bm_price_requests WHERE {where}=?', (value,)).fetchone()
    if not r:
        raise KeyError('This price request is not there any more')
    return dict(json.loads(r[0]), token=r[1], status=r[2], updatedAt=r[3])


def _put(c, rec, new=False):
    now = _now()
    body = json.dumps({k: v for k, v in rec.items() if k not in ('token', 'status', 'updatedAt', 'ended')}, ensure_ascii=False)
    if new:
        c.execute('INSERT INTO bm_price_requests(id,token,status,payload,created_at,updated_at) VALUES(?,?,?,?,?,?)', (rec['id'], rec['token'], rec['status'], body, now, now))
    else:
        c.execute('UPDATE bm_price_requests SET status=?,payload=?,updated_at=? WHERE id=?', (rec['status'], body, now, rec['id']))


def ended(rec, day=None):
    return bool(rec.get('replyBy')) and rec['replyBy'] < (day or job_numbers.today().isoformat())


def _shown(rec):
    return dict(rec, ended=ended(rec))


# ── the fees a supplier is asked for, in the words a supplier uses (nothing of our stages or codes) ───────────────────────────────
def usual_fees(mode, direction):
    """[(name, per, asked by default)] for this kind of shipment."""
    exp, imp = direction == 'Export', direction == 'Import'
    if mode == 'FCL':
        L = [('Ocean freight', 'CONT', 1), ('Terminal handling charge (THC)', 'CONT', 1), ('B/L fee', 'BL', not imp), ('Delivery order (D/O) fee', 'BL', imp), ('Seal fee', 'CONT', not imp),
             ('Documentation fee', 'SET', 1), ('Customs clearance', 'SET', 1), ('Haulage', 'CONT', 1), ('Low sulphur surcharge (LSS)', 'CONT', 0), ('Depot gate charge', 'CONT', 0), ('Fumigation', 'CONT', 0)]
    elif mode == 'LCL':
        L = [('Ocean freight', 'W/M', 1), ('CFS charge', 'W/M', 1), ('Terminal handling charge (THC)', 'W/M', 1), ('B/L fee', 'BL', not imp), ('Delivery order (D/O) fee', 'BL', imp),
             ('Documentation fee', 'SET', 1), ('Customs clearance', 'SET', 1), ('Lorry', 'TRIP', 1), ('Low sulphur surcharge (LSS)', 'W/M', 0)]
    elif mode == 'Air':
        L = [('Air freight', 'KG', 1), ('Airway bill fee', 'SET', 1), ('Terminal charge', 'KG', 1), ('Customs clearance', 'SET', 1), ('Lorry', 'TRIP', 1)]
    elif mode == 'Conventional':
        L = [('Sea freight', 'SHPT', 1), ('Loading', 'SHPT', 1), ('Unloading', 'SHPT', 1), ('Port charges', 'SHPT', 1), ('Customs clearance', 'SET', exp or imp), ('Lorry', 'TRIP', 1), ('Lashing', 'SHPT', 0)]
    else:
        L = [('Lorry', 'TRIP', 1), ('Escort', 'TRIP', 0), ('Permit', 'SET', 0), ('Waiting time', 'HOUR', 0), ('Crane', 'DAY', 0)]
    return [{'name': n, 'per': p, 'on': bool(x)} for n, p, x in L]


def _fees(items):
    out, seen = [], set()
    for x in items or []:
        if not isinstance(x, dict):
            continue
        name = _clean(x.get('name'), 120)
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append({'id': 'f%d' % (len(out) + 1), 'name': name, 'per': x.get('per') if x.get('per') in PER else 'SHPT'})
    if not out:
        raise ValueError('Tick at least one fee to ask for')
    if len(out) > MAX_FEES:
        raise ValueError(f'At most {MAX_FEES} fees')
    return out


def _load(data):
    mode = data.get('mode') if data.get('mode') in MODES else ''
    if not mode:
        raise ValueError('Choose what is shipped: containers, LCL, a lorry …')
    L = {'mode': mode, 'cbm': _num(data.get('cbm'), 'CBM', 0, 100_000), 'kg': _num(data.get('kg'), 'Weight', 0, 100_000_000), 'pkgs': _clean(data.get('pkgs'), 40), 'cargo': _clean(data.get('cargo'), 300)}
    if mode == 'FCL':
        L['size'] = data.get('size') if data.get('size') in SIZES else '40HC'
        L['n'] = int(_num(data.get('n'), 'How many containers', 1, 200) or 1)
    elif mode == 'Land':
        L['vehicle'] = _clean(data.get('vehicle'), 60)
        L['n'] = int(_num(data.get('n'), 'How many trips', 1, 200) or 1)
    elif mode in ('LCL', 'Air') and not L['cbm'] and not L['kg']:
        raise ValueError('Type the CBM or the weight of the cargo: the supplier needs it for the price')
    return {k: v for k, v in L.items() if v not in (None, '')}


def size_words(size):
    return {'20FT': '20ft', '40FT': '40ft', '40HC': '40ft HC', '20OT': '20ft open top', '40OT': '40ft open top', '20FR': '20ft flat rack', '40FR': '40ft flat rack', '20RF': '20ft reefer', '40RF': '40ft reefer'}.get(size, size)


def load_words(L):
    """"2 x 40ft HC containers", "LCL, 12.5 CBM, 3,400 kg", "Lorry 10T, 2 trips"."""
    m, n = L.get('mode'), L.get('n') or 1
    head = (f"{n} x {size_words(L.get('size'))} container{'' if n == 1 else 's'}" if m == 'FCL' else ('Lorry' + (' ' + L['vehicle'] if L.get('vehicle') else '') + f", {n} trip{'' if n == 1 else 's'}") if m == 'Land'
            else 'LCL' if m == 'LCL' else 'Air freight' if m == 'Air' else 'Vessel or barge')
    more = [f"{L['cbm']:,.10g} CBM" if L.get('cbm') else '', f"{L['kg']:,.10g} kg" if L.get('kg') else '', L.get('pkgs') or '']
    return ', '.join([head] + [x for x in more if x])


def quantity(per, L):
    """How many times a price counts for this shipment."""
    n = L.get('n') or 1
    if per == 'CONT':
        return float(n) if L.get('mode') == 'FCL' else 1.0
    if per == 'TRIP':
        return float(n) if L.get('mode') in ('Land', 'FCL') else 1.0
    if per == 'CBM':
        return float(L.get('cbm') or 1)
    if per == 'W/M':
        return max(float(L.get('cbm') or 0), float(L.get('kg') or 0) / 1000.0) or 1.0
    if per == 'KG':
        return float(L.get('kg') or 1)
    if per == 'TON':
        return (float(L.get('kg') or 0) / 1000.0) or 1.0
    return 1.0


# ── made here ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _what(data):
    """The shipment asked about, checked: the same for every supplier."""
    o, d = _clean(data.get('origin'), 160), _clean(data.get('destination'), 160)
    if not o or not d:
        raise ValueError('Type From and To')
    if o.lower() == d.lower():
        raise ValueError('From and To are the same place')
    if not _clean(data.get('project'), 60):                   # 1D41: its quotation is kept under this number, a job finds it by it
        raise ValueError('Write the project number, e.g. PB0923')
    load, fees = _load(data.get('load') if isinstance(data.get('load'), dict) else {}), _fees(data.get('fees'))
    geo = lambda k: data.get(k) if isinstance(data.get(k), dict) else None
    return {'origin': o, 'destination': d, 'originGeo': geo('originGeo'), 'destinationGeo': geo('destinationGeo'), 'direction': data.get('direction') if data.get('direction') in ('Export', 'Import', 'Domestic') else '',
            'load': load, 'fees': fees, 'readyDate': _date(data.get('readyDate'), 'Cargo ready'), 'project': __import__('project_no').shown(_clean(data.get('project'), 60)), 'message': _text(data.get('message'), 600)}


def _last_day(v):
    day = _date(v, 'Answer by') or (job_numbers.today() + datetime.timedelta(days=14)).isoformat()
    if day < job_numbers.today().isoformat():
        raise ValueError('Answer by: this day is over already')
    return day


def _firm(n):
    import quote_records as qr
    return re.sub(r'(SENDIRIAN|SDN|BERHAD|BHD|PLT)+$', '', qr._key(n))     # "… Sdn Bhd" and without it: one supplier


def _next_no(c):
    pre = 'PR' + job_numbers.today().strftime('%y%m') + '-'
    used = set()
    for (p,) in c.execute('SELECT payload FROM bm_price_requests').fetchall():
        m = re.fullmatch(re.escape(pre) + r'(\d{2,4})', str(json.loads(p).get('no') or ''))
        if m:
            used.add(int(m.group(1)))
    return pre, used


def create(data, actor):
    """One request for each supplier named (or one link without a name). Returns them, newest last."""
    if not isinstance(data, dict):
        raise ValueError('Nothing to ask for yet')
    what, reply = _what(data), _last_day(data.get('replyBy'))
    names = list(dict.fromkeys(_clean(x, 160) for x in (data.get('suppliers') or [])[:30] if _clean(x, 160))) or ['']
    asked = _clean(data.get('batch'), 60)
    out = []
    with _LOCK, _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        if asked:                                               # the same form sent twice (its first answer was lost)
            had = [dict(json.loads(p), token=t, status=s, updatedAt=u) for p, t, s, u in c.execute('SELECT payload,token,status,updated_at FROM bm_price_requests ORDER BY created_at').fetchall()]
            had = [x for x in had if x.get('batch') == asked]
            if had:
                c.rollback()
                return [_shown(x) for x in had]
        out = _make(c, names, what, reply, asked or str(uuid.uuid4()), actor)
        c.commit()
    return [_shown(x) for x in out]


def _make(c, names, what, reply, batch, actor):
    out = []
    pre, used = _next_no(c)
    for name in names:
        n = next(i for i in range(1, 10000) if i not in used)
        used.add(n)
        rec = {'id': str(uuid.uuid4()), 'token': secrets.token_urlsafe(32), 'status': 'sent', 'no': pre + '%02d' % n, 'batch': batch, 'supplier': name, **what, 'replyBy': reply,
               'createdAt': _now(), 'createdBy': audit_actor.actor_name(actor), 'createdByUserId': (actor or {}).get('id'), 'contact': _clean((actor or {}).get('email'), 160)}
        _put(c, rec, new=True)
        audit_actor.log_event(c, 'price_request', rec['id'], 'CREATE', actor, detail={'no': rec['no'], 'supplier': name})
        out.append(rec)
    return out


def _batch(c, batch):
    return [x for x in (dict(json.loads(p), token=t, status=s, updatedAt=u) for p, t, s, u in c.execute('SELECT payload,token,status,updated_at FROM bm_price_requests').fetchall()) if x.get('batch') == batch]


WHAT = ('origin', 'destination', 'originGeo', 'destinationGeo', 'direction', 'load', 'fees', 'readyDate', 'project', 'message')


def more(rid, data, actor):
    """The same shipment asked of other suppliers too. One that has a link for it already gets no second one."""
    names = list(dict.fromkeys(_clean(x, 160) for x in (data.get('suppliers') or [])[:30] if _clean(x, 160)))
    if not names:
        raise ValueError('Type the name of the supplier')
    reply = _last_day(data.get('replyBy'))
    with _LOCK, _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rec = _row(c, 'id', rid)
        have = {_firm(x['supplier']) for x in _batch(c, rec['batch']) if x.get('supplier')}
        new = [n for n in names if _firm(n) not in have]
        if not new:
            c.rollback()
            raise ValueError(f'{names[0]} has a link for this shipment already')
        out = _make(c, new, {k: rec.get(k) for k in WHAT}, reply, rec['batch'], actor)
        c.commit()
    return [_shown(x) for x in out]


def change(rid, data, actor):
    """The shipment corrected on every link of it, as long as nobody has answered: the links stay the same."""
    what, reply = _what(data), _last_day(data.get('replyBy'))
    with _LOCK, _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rec = _row(c, 'id', rid)
        every = _batch(c, rec['batch'])
        if any(x.get('answer') for x in every):
            c.rollback()
            raise ValueError('A supplier has sent its prices already. Use “Copy” to ask again with the change')
        for x in every:
            if x['status'] == 'stopped':
                continue
            x.update(what, replyBy=reply, changedAt=_now(), changedBy=audit_actor.actor_name(actor))
            if x['status'] == 'declined':
                x.update(status='sent')
            _put(c, x)
            audit_actor.log_event(c, 'price_request', x['id'], 'CHANGE', actor, detail={'no': x.get('no'), 'supplier': x.get('supplier')})
        c.commit()
    return [_shown(dict(x, updatedAt=_now())) for x in every]


def listing():
    with _conn() as c:
        rows = c.execute('SELECT payload,token,status,updated_at FROM bm_price_requests ORDER BY created_at DESC,id').fetchall()
    return [_shown(dict(json.loads(p), token=t, status=s, updatedAt=u)) for p, t, s, u in rows]


def get(rid):
    with _conn() as c:
        return _shown(_row(c, 'id', rid))


def _change(rid, actor, action, fn):
    with _LOCK, _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rec = _row(c, 'id', rid)
        fn(rec)
        _put(c, rec)
        audit_actor.log_event(c, 'price_request', rid, action, actor, detail={'no': rec.get('no'), 'supplier': rec.get('supplier')})
        c.commit()
    return get(rid)


def stop(rid, actor):
    def fn(rec):
        if rec['status'] in ('approved', 'rejected'):
            raise ValueError('This price was decided already')
        rec.update(status='stopped', stoppedBy=audit_actor.actor_name(actor), stoppedAt=_now())
    return _change(rid, actor, 'STOP', fn)


def reopen(rid, actor, reply_by=''):
    """More time, or a stopped link working again."""
    day = _last_day(reply_by)

    def fn(rec):
        if rec['status'] in ('approved', 'rejected'):
            raise ValueError('This price was decided already')
        rec['replyBy'] = day
        if rec['status'] == 'stopped':
            rec['status'] = 'answered' if rec.get('answer') else 'sent'
    return _change(rid, actor, 'REOPEN', fn)


def send_back(rid, note, actor):
    note = _text(note, 600)
    if len(note) < 3:
        raise ValueError('Write what the supplier has to change')

    def fn(rec):
        if rec['status'] != 'answered':
            raise ValueError('There is no price to send back')
        rec.update(status='returned', note=note, returnedBy=audit_actor.actor_name(actor), returnedAt=_now())
        if ended(rec):
            rec['replyBy'] = (job_numbers.today() + datetime.timedelta(days=7)).isoformat()
    return _change(rid, actor, 'SEND_BACK', fn)


def reject(rid, note, actor):
    def fn(rec):
        if rec['status'] != 'answered':
            raise ValueError('There is no price to decide')
        rec.update(status='rejected', decidedBy=audit_actor.actor_name(actor), decidedAt=_now(), decisionNote=_text(note, 600))
    return _change(rid, actor, 'REJECT', fn)


def days_words(a):
    d = lambda n: f'{n} day' + ('' if n == 1 else 's')
    return ' '.join(x for x in (f"On the way: {d(a['transitDays'])}." if a.get('transitDays') else '', f"Free at the port: {d(a['freeDays'])}." if a.get('freeDays') else '') if x)


def record_of(rec, fx=None):
    """The answer as a quotation for Quote Data."""
    a, L = rec.get('answer') or {}, rec.get('load') or {}
    fx = {k: _num(v, f'1 {k} in RM', 0.000001, 100000, 12) for k, v in (fx or {}).items() if k in CURRENCIES and k != 'MYR' and str(v or '').strip()}
    lines = []
    for x in a.get('lines') or []:
        per = x['per']
        car = L.get('vehicle') if L.get('mode') == 'Land' and per == 'TRIP' and re.match(r'(lorry|transport|trucking)\b', x['name'], re.I) else ''     # "Lorry" of a 10T job: "Lorry 10T", so it is compared with other 10T
        line = {'type': x['name'] + (' ' + car if car and car.lower() not in x['name'].lower() else ''), 'uom': per, 'note': x.get('note') or '', 'sst': bool(x.get('sst'))}
        if x.get('cond') == 'incl':
            line.update(cond='incl', rate=None)
        else:
            line['rate'] = x['price']
            if x['currency'] != 'MYR':
                line.update(currency=x['currency'], fx=fx.get(x['currency']))
            if x.get('min'):
                line['min'] = x['min']
        if per == 'CONT' and L.get('mode') == 'FCL':
            line['load'] = L.get('size')
        q = quantity(per, L)
        if per in ('CONT', 'TRIP') and q > 1 and line.get('cond') != 'incl':
            line['qty'] = q
        if x.get('cond') == 'if':
            line['cond'] = 'if'
        lines.append(line)
    text = load_words(L)
    return {'supplier': rec.get('supplier') or a.get('company') or '', 'contact': ', '.join(x for x in (a.get('contact'), a.get('phone'), a.get('email')) if x)[:120], 'origin': rec['origin'], 'destination': rec['destination'], 'originGeo': rec.get('originGeo'),
            'destinationGeo': rec.get('destinationGeo'), 'project': rec.get('project') or '', 'quoteRef': a.get('quoteRef') or rec['no'], 'quoteDate': a.get('day') or '', 'validUntil': a.get('validUntil') or '',
            'mode': L.get('mode') or '', 'direction': rec.get('direction') or '', 'sstPercent': a.get('sstPercent') or 0, 'lines': lines, 'excludes': a.get('excludes') or '',
            'cargo': {'cbm': L.get('cbm'), 'kg': L.get('kg'), 'pkgs': L.get('pkgs') or '', 'text': text}, 'notes': '\n'.join(x for x in (a.get('notes') or '', days_words(a), f"From the supplier's own form, {rec['no']}.") if x),
            **({'source': {'sha': a['file']['sha'], 'name': a['file']['name'], 'ai': False}} if a.get('file') else {})}


def _contact(out, key, text, at):
    """The phone (of a mobile, for WhatsApp) and the e-mail a supplier wrote last."""
    mail = re.search(r'[^@\s,;<>()]+@[^@\s,;<>()]+\.[A-Za-z]{2,}', text)
    tel = ''
    for m in re.findall(r'\+?\d[\d\s().-]{7,17}\d', text):                     # a landline has no WhatsApp
        d = re.sub(r'\D', '', m)
        if re.fullmatch(r'(?:0|60)1\d{8,9}', d):
            tel = '60' + d.lstrip('6').lstrip('0')
        elif m.startswith('+') and not d.startswith('60') and 9 <= len(d) <= 14:
            tel = d
        if tel:
            break
    was = out.get(key) or ('', '', '')
    newer = at >= was[0]
    pick = lambda new, old: (new or old) if newer else (old or new)
    if mail or tel:
        out[key] = (max(at, was[0]), pick(tel, was[1]), pick(mail.group(0) if mail else '', was[2]))


def known(rec):
    """What the valid quotations of Quote Data come to today for this very shipment, the lowest of each supplier, lowest first."""
    import quote_changes
    import quote_loads
    import quote_records as qr
    L = rec['load']
    n, want = L.get('n') or 1, {'FCL': L.get('size'), 'LCL': 'LCL'}.get(L['mode'], '')
    cargo = {'cbm': L.get('cbm'), 'kg': L.get('kg'), 'conts': n if L['mode'] == 'FCL' else 1, 'trips': n if L['mode'] == 'Land' else 1}
    if L['mode'] == 'Land':
        want = quote_loads.loads(record_of({**rec, 'answer': {'lines': [{'name': 'Lorry', 'per': 'TRIP', 'price': 1, 'currency': 'MYR'}]}}))[0]
    best = {}
    for x in qr.listing():
        if x.get('state') != 'Valid' or x.get('future') or x['id'] == rec.get('recordId') or (not want and x.get('mode') != L['mode']):
            continue
        if not (qr.same_place(rec['origin'], rec.get('originGeo'), x.get('origin'), x.get('originGeo'), qr.place_key) and qr.same_place(rec['destination'], rec.get('destinationGeo'), x.get('destination'), x.get('destinationGeo'), qr.place_key)):
            continue
        one = quote_loads.for_load(x, want) if want else x
        if want and (not one or want not in quote_loads.loads(x)) or quote_changes.no_fx(one):
            continue
        t = quote_changes.estimate(one, cargo, own=False)['total']
        k = _firm(x.get('supplier'))
        if t > 0 and (k not in best or t < best[k]['total']):
            best[k] = {'id': x['id'], 'recordNo': x.get('recordNo'), 'supplier': x.get('supplier'), 'total': t, 'validUntil': x.get('validUntil') or ''}
    return sorted(best.values(), key=lambda x: x['total'])[:5]


def suppliers(origin='', destination=''):
    """The suppliers known here, for the form, and the ones that have a quotation on this route."""
    import quote_records as qr
    seen, route = {}, {}
    firm, contacts = _firm, {}
    rows = qr.listing()
    for x in rows:
        n = _clean(x.get('supplier'), 160)
        if n:
            seen.setdefault(firm(n), n)
            _contact(contacts, firm(n), str(x.get('contact') or ''), str(x.get('createdAt') or ''))
            if origin and destination and qr.same_place(origin, None, x.get('origin'), None) and qr.same_place(destination, None, x.get('destination'), None):
                route.setdefault(firm(n), n)
    for x in listing():
        a = x.get('answer') or {}
        n = x.get('supplier') or a.get('company')
        if n:
            seen.setdefault(firm(n), n)
            _contact(contacts, firm(n), ' '.join((a.get('phone') or '', a.get('email') or '')), str(a.get('at') or ''))
    import route_side
    return {'contacts': {seen[k]: {'phone': v[1], 'email': v[2]} for k, v in contacts.items() if k in seen}, 'suppliers': sorted(seen.values(), key=str.lower), 'route': sorted(route.values(), key=str.lower)[:12], 'direction': route_side.trade({'origin': origin, 'destination': destination})}


def same_before(rec):
    """The valid quotation of the same supplier on this route, if Quote Data has one: replace it, or keep both?"""
    import quote_records as qr
    data = record_of(rec)
    k = qr._key(data['supplier'])
    return [{'id': x['id'], 'recordNo': x.get('recordNo'), 'validUntil': x.get('validUntil') or '', 'state': x.get('state')} for x in qr.listing()
            if qr._key(x.get('supplier')) == k and x.get('state') != 'Withdrawn' and (x.get('mode') or data['mode']) == data['mode'] and x['id'] != rec['id']
            and qr.same_place(rec['origin'], rec.get('originGeo'), x.get('origin'), x.get('originGeo'), qr.place_key)
            and qr.same_place(rec['destination'], rec.get('destinationGeo'), x.get('destination'), x.get('destinationGeo'), qr.place_key)][:5]


def approve(rid, actor, fx=None, replace_id='', seen='', by_file=False):
    """Approved: a quotation of its own in Quote Data, or the new prices of the one that is there."""
    import quote_records as qr
    with _LOCK:
        rec = get(rid)
        if rec['status'] == 'approved':
            return rec                                         # pressed twice
        if rec['status'] != 'answered':
            raise ValueError('There is no price to approve')
        a = rec['answer']
        if seen and seen != a.get('at'):
            raise ValueError('The supplier changed its prices while you were looking. These are the new ones: please look again')
        if not a.get('lines') and by_file:                          # only a file: it was scanned in Quote records, nothing to add
            return _change(rid, actor, 'APPROVE', lambda r: r.update(status='approved', byFile=True, decidedBy=audit_actor.actor_name(actor), decidedAt=_now()))
        if not a.get('lines'):
            raise ValueError('The supplier sent only a file. Scan it in Quote records, or send it back and ask for the prices')
        need = sorted({x['currency'] for x in a['lines'] if x.get('currency', 'MYR') != 'MYR' and x.get('cond') != 'incl'})
        data = record_of(rec, fx)
        missing = [c for c in need if not any(l.get('currency') == c and l.get('fx') for l in data['lines'])]
        if missing:
            raise ValueError('Type what 1 ' + missing[0] + ' is in RM')
        # the quotation gets this request's own id, so a second try after a lost answer changes the same one
        made = qr.replace(replace_id, data, f"New prices from the supplier's form ({rec['no']})", actor) if replace_id else qr.save({**data, 'newId': rec['id']}, actor, need_project=False)
        if a.get('file'):                                       # 1D41: the file the supplier added is the quotation's document
            import quote_documents
            quote_documents.link('record', made['id'], {'sha256': a['file']['sha'], 'ext': a['file']['ext'], 'name': a['file']['name'], 'size': a['file'].get('size') or 0}, actor)

        def fn(r):
            r.update(answer=a, status='approved', decidedBy=audit_actor.actor_name(actor), decidedAt=_now(), recordId=made['id'], recordNo=made.get('recordNo'), replaced=bool(replace_id))
        return _change(rid, actor, 'APPROVE', fn)


def remove(rid, actor):
    with _LOCK, _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rec = _row(c, 'id', rid)
        c.execute('DELETE FROM bm_price_requests WHERE id=?', (rid,))
        audit_actor.log_event(c, 'price_request', rid, 'DELETE', actor, detail={'no': rec.get('no'), 'supplier': rec.get('supplier')})
        c.commit()
    return {'deleted': rid}


# ── the supplier's side (the link; no account) ─────────────────────────────────────────────────────────────────────────────
def public(token, look=False):
    """What the supplier sees. look: someone of ours looks at it (it does not count as opened)."""
    with _LOCK, _conn() as c:
        rec = _row(c, 'token', token)
        if not look and not rec.get('openedAt') and rec['status'] in OPEN:
            rec['openedAt'] = _now()
            _put(c, rec)
            c.commit()
    closed = 'stopped' if rec['status'] == 'stopped' else 'ended' if ended(rec) and rec['status'] in OPEN else ''
    out = {'no': rec['no'], 'status': rec['status'], 'closed': closed, 'askedBy': rec.get('createdBy') or '', 'contact': rec.get('contact') or ''}
    if closed:
        return out
    L = rec['load']
    out.update({'supplier': rec.get('supplier') or '', 'origin': rec['origin'], 'destination': rec['destination'], 'load': load_words(L), 'cargo': L.get('cargo') or '', 'readyDate': rec.get('readyDate') or '',
                'replyBy': rec.get('replyBy') or '', 'message': rec.get('message') or '', 'note': rec.get('note') if rec['status'] == 'returned' else '',
                'fees': [{**f, 'qty': quantity(f['per'], L)} for f in rec['fees']], 'per': [{'per': k, 'word': v, 'qty': quantity(k, L)} for k, v in PER.items()],
                'canEdit': rec['status'] in OPEN + ('answered',), 'days': L['mode'] != 'Land'})
    if rec['status'] == 'declined':
        out['declined'] = rec.get('declineNote') or ''
    if rec.get('answer'):
        a = dict(rec['answer'])
        if a.get('file'):
            a['file'] = {'name': a['file']['name'], 'size': a['file'].get('size')}
        out['answer'] = a
    return out


def _writable(rec):
    if rec['status'] == 'stopped':
        raise LinkClosed('stopped')
    if rec['status'] in ('approved', 'rejected'):
        raise ValueError('BoilerMech has decided on this price already. Please contact them for a change')
    if ended(rec) and rec['status'] in OPEN:
        raise LinkClosed('ended')
    if int(rec.get('sentCount') or 0) >= MAX_SENT:
        raise ValueError('This form was sent too many times. Please contact BoilerMech')


def _answer(data, rec):
    get_ = lambda k, n=160: _clean(data.get(k), n)
    asked = {f['id']: f for f in rec['fees']}
    lines, missing = [], []
    for x in (data.get('lines') or [])[:MAX_FEES + 20]:
        if not isinstance(x, dict):
            continue
        f = asked.get(str(x.get('id') or ''))
        name = f['name'] if f else _clean(x.get('name'), 120)
        per = x.get('per') if x.get('per') in PER else (f or {}).get('per') or 'SHPT'
        cond = x.get('cond') if x.get('cond') in ('incl', 'na') else ''
        most = 100_000_000 if x.get('currency') in (None, '', 'MYR') else 1_000_000_000_000        # 1D41: rupiah
        price = None if cond else _num(x.get('price'), name or 'Price', 0, most)
        if not name:
            if price:
                raise ValueError('Write what the extra fee is')
            continue
        if cond == 'na':
            continue
        if not cond and not price:
            if f or str(x.get('price') or '').strip():
                missing.append(name)
            continue
        cur = x.get('currency') if x.get('currency') in CURRENCIES else 'MYR'
        low = _num(x.get('min'), f'The minimum of {name}', 0, most) if per in MIN and not cond else None
        lines.append({'id': f['id'] if f else '', 'name': name, 'per': per, 'price': price, 'currency': cur, 'sst': bool(x.get('sst')) and not cond, 'cond': cond, 'note': _clean(x.get('note'), 200),
                      **({'min': low} if low else {})})
    said = {str(x.get('id') or '') for x in data.get('lines') or [] if isinstance(x, dict)}
    missing += [f['name'] for i, f in asked.items() if i not in said]
    has_file = not data.get('noFile') and bool(rec.get('draftFile') or (rec.get('answer') or {}).get('file'))
    if not any(l['price'] for l in lines):
        if not has_file:
            raise ValueError('Type your prices, or add your own quotation as a file')
        lines, missing = [], []
    if missing:
        raise ValueError('No price yet for: ' + ', '.join(missing[:4]) + (' …' if len(missing) > 4 else '') + '. Type it, or choose “Included” or “Not needed”')
    a = {'company': get_('company'), 'contact': get_('contact', 120), 'phone': get_('phone', 40), 'email': get_('email', 160), 'quoteRef': get_('quoteRef', 60), 'validUntil': _date(data.get('validUntil'), 'Valid until'),
         'sstPercent': _num(data.get('sstPercent'), 'SST', 0, 30) or 0, 'lines': lines, 'excludes': _clean(data.get('excludes'), 400), 'notes': _text(data.get('notes'), 1000), 'day': job_numbers.today().isoformat(),
         **{k: int(v) for k, v in (('transitDays', _num(data.get('transitDays'), 'Days on the way', 0, 365)), ('freeDays', _num(data.get('freeDays'), 'Free days', 0, 365))) if v}}
    if not a['company']:
        raise ValueError('Type your company name')
    if not a['contact']:
        raise ValueError('Type your name')
    if not a['phone'] and not a['email']:
        raise ValueError('Type your phone number or e-mail')
    if a['email'] and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', a['email']):
        raise ValueError('This e-mail address does not look right')
    if not a['validUntil']:
        raise ValueError('Choose until when your price is valid')
    if a['validUntil'] < a['day']:
        raise ValueError('Valid until: this day is over already')
    if any(l['sst'] for l in lines) and not a['sstPercent']:
        raise ValueError('SST: choose the percentage')
    return a


def shown(rec, token=True):
    """A request for the page: with what the answer comes to; the link only for who may send it."""
    out = dict(rec)
    if not token:
        out.pop('token', None)
    if rec.get('answer'):
        t = total(rec['answer'], rec['load'])
        out['totals'] = [{'currency': k, 'fees': f, 'sst': s} for k, (f, s) in sorted(t.items(), key=lambda x: x[0] != 'MYR')]
        out['qty'] = {p: quantity(p, rec['load']) for p in PER}
    out['loadWords'] = load_words(rec['load'])
    out.pop('draftFile', None)
    return out


def total(a, L):
    """{currency: (fees, SST)} of an answer for the shipment asked for."""
    out = {}
    for x in a.get('lines') or []:
        if x.get('price'):
            v = max(x['price'] * quantity(x['per'], L), x.get('min') or 0)
            f, s = out.get(x['currency'], (0.0, 0.0))
            out[x['currency']] = (f + v, s + (v * (a.get('sstPercent') or 0) / 100 if x.get('sst') else 0))
    return {k: (round(f + 1e-9, 2), round(s + 1e-9, 2)) for k, (f, s) in out.items()}


def answer(token, data):
    """The supplier sends (or corrects) its prices. Returns (what it sees now, the request) — the request is for the notice."""
    if not isinstance(data, dict):
        raise ValueError('Nothing was sent')
    with _LOCK, _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rec = _row(c, 'token', token)
        _writable(rec)
        a = _answer(data, rec)
        f = rec.pop('draftFile', None) or (rec.get('answer') or {}).get('file')
        if data.get('noFile'):
            f = None
        if f:
            a['file'] = f
        had = rec.get('answer')
        first = not had
        same = had and {k: v for k, v in had.items() if k != 'at'} == json.loads(json.dumps(a))
        if not same or rec['status'] != 'answered':
            if had:
                rec['earlier'] = [had] + (rec.get('earlier') or [])[:9]
            a['at'] = _now()
            rec.update(answer=a, status='answered', answeredAt=a['at'], sentCount=int(rec.get('sentCount') or 0) + 1)
            rec.pop('note', None)
            _put(c, rec)
            audit_actor.log_event(c, 'price_request', rec['id'], 'ANSWER', {'id': rec.get('createdByUserId') or 1, 'role': 'supplier', 'displayName': 'Supplier by link: ' + a['company']}, detail={'no': rec['no']})
        c.commit()
    return public(token, look=True), dict(rec, first=first, again=bool(same))


def decline(token, data):
    """The supplier cannot quote this shipment. It may still send prices later, with the same link."""
    with _LOCK, _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rec = _row(c, 'token', token)
        _writable(rec)
        if rec['status'] == 'answered':
            raise ValueError('Your prices were sent already')
        again = rec['status'] == 'declined'
        rec.update(status='declined', declineNote=_text(data.get('reason'), 400), declinedAt=_now(), sentCount=int(rec.get('sentCount') or 0) + 1)
        _put(c, rec)
        audit_actor.log_event(c, 'price_request', rec['id'], 'DECLINE', {'id': rec.get('createdByUserId') or 1, 'role': 'supplier', 'displayName': 'Supplier by link: ' + (rec.get('supplier') or 'any')}, detail={'no': rec['no']})
        c.commit()
    return public(token, look=True), dict(rec, again=again)


KINDS = {b'%PDF': '.pdf', b'\x89PNG': '.png', b'\xff\xd8\xff': '.jpg', b'PK\x03\x04': '.xlsx'}


def add_file(token, blob, name):
    """The supplier's own quotation beside the prices: a PDF, a picture or an Excel file (looked at by its content, not its name)."""
    import supplier_document_import as sdi
    ext = next((e for k, e in KINDS.items() if blob.startswith(k)), '')
    if not ext:
        raise ValueError('Add a PDF, a photo (JPG or PNG) or an Excel file')
    if len(blob) > MAX_FILE:
        raise ValueError('The file must be under 4 MB')
    with _LOCK, _conn() as c:
        rec = _row(c, 'token', token)
        _writable(rec)
        if int(rec.get('fileCount') or 0) >= 12:
            raise ValueError('Too many files were added to this form. Please contact BoilerMech')
    stem = re.sub(r'[^\w .()-]+', ' ', Path(str(name or 'quotation')).stem).strip()[:80] or 'quotation'
    src = sdi.store_source(blob, stem + ext)
    with _LOCK, _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        rec = _row(c, 'token', token)
        _writable(rec)
        rec['draftFile'] = {'name': src['name'], 'sha': src['sha256'], 'ext': src['ext'], 'size': src['size']}
        rec['fileCount'] = int(rec.get('fileCount') or 0) + 1
        _put(c, rec)
        c.commit()
    return {'name': src['name'], 'size': src['size']}


def log_name(token):
    """For the server's log: which link, without its key."""
    return hashlib.sha256(str(token).encode()).hexdigest()[:8]
