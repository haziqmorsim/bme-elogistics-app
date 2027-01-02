"""1C37 · Work Orders — the subcontract work order that used to be typed in Excel, now kept in BoilerMech.

A work order has the same parts as the Excel form: the supplier block (vendor no., supplier, address, GST reg. no.),
the delivery block (your reference, delivery date, ship to, address, attn., tel, fax), the order block (WO no.,
revision, date, PR/MR no., requestor, issued by, currency, payment terms), the item lines (no., item code,
description, tax code, task no., project no., UOM, qty, unit price, amount), notes, the terms & conditions and the
totals. It is printed on A4 (landscape, like the Excel form) to be signed.

Life: Draft → Issued (locked) → Revise (revision + 1, the issued copy is kept) → Issued again … or Cancelled.
The company letterhead and the standard terms are settings (filled from the first Excel work order imported, or typed
once) — nothing of the company is written in the code.
"""
import datetime
import hashlib
import io
import json
import math
import os
import re
import uuid

import audit_actor
import db_backend as db
import once
import whole_parts
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TABLE = '''CREATE TABLE IF NOT EXISTS bm_work_orders (id TEXT PRIMARY KEY, wo_no TEXT NOT NULL, status TEXT NOT NULL,
    payload TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)'''
SETTINGS = 'CREATE TABLE IF NOT EXISTS bm_work_order_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)'
MAX_LINES = 200
STATUSES = ('Draft', 'Issued', 'Cancelled')
HEADER_FIELDS = {
    'vendorNo': 40, 'supplier': 160, 'address': 400, 'gstRegNo': 60,
    'yourReference': 80, 'deliveryDate': 40, 'shipTo': 120, 'shipAddress': 400, 'attn': 120, 'tel': 60, 'fax': 60,
    'poDate': 10, 'prNo': 60, 'requestor': 80, 'issuedBy': 80, 'currency': 3, 'paymentTerms': 60,
}


class Conflict(Exception):
    pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds')   # 1D21: two saves in one second are two stamps ("somebody else saved it")


def _clean(v, n=200, lines=False):
    s = str(v if v is not None else '')
    if lines:
        s = '\n'.join(re.sub(r'[ \t]+$', '', x) for x in s.replace('\r\n', '\n').replace('\r', '\n').split('\n'))
        return s.strip('\n')[:n]
    return re.sub(r'\s+', ' ', s).strip()[:n]


def _num(v):
    if v is None or v == '':
        return None
    try:
        return round(float(str(v).replace(',', '').strip()), 4)
    except ValueError:
        raise ValueError('“%s” is not a number' % str(v)[:30])


def _js_round(x):
    """1C92: Math.round as the page does it — the nearest whole number, a half going up (Python's round() sends a half
    to the even number and rounds the decimal value, so the page and the server could differ by a cent)."""
    r = math.floor(x)
    return r + 1 if x - r >= 0.5 else r


def _cents(x):
    """1C92: an amount to the cent exactly as the work order page works it out (Math.round(x*100)/100): the page, the
    list, the print, the exports and the job check always show the same amount (e.g. 6.5 × 33.33 is RM 216.65 on all)."""
    x = float(x or 0)
    if not math.isfinite(x):
        return 0.0
    return _js_round(x * 100) / 100


def _jsum(values):
    """1C92: added up one after the other, as the page does (Python's sum() of decimals is compensated since 3.12)."""
    t = 0.0
    for v in values:
        t += v
    return t


_READY = set()


def _conn():
    c = db.connect(DB, timeout=15)
    # 1C44: the tables are made once per server process (not two extra statements on every request)
    key = (str(DB), os.environ.get('BOILERMECH_DATABASE_URL', ''))
    if key not in _READY:
        c.execute(TABLE)
        c.execute(SETTINGS)
        _READY.add(key)
    return c


# ── 1D01: what is only for the office is not printed on the supplier's copy ──────────────────────────────────────────────
# "Based on job J2609-06 (approved by …)", "Not in this work order: …" and "as quoted in J2609-06" were written into the notes and
# the lines, so they were printed under DESCRIPTION. They are kept apart now (jobNote: on the page, never printed).
_OFFICE_NOTE = re.compile(r'^\s*(?:Based on job |Not in this work order: )')
_AS_QUOTED = re.compile(r'(?:\s*·)?\s*\bas quoted in (?:the job|[JQ]?-?\d[\w-]*)\s*$')
_LESS_DISCOUNT = re.compile(r'^(Less discount) \(as quoted in [^()]{1,40}\)')
_COMPARED = re.compile(r'^\s*Was in the comparison: ')      # 1D02: what the OTHER suppliers quoted — never on a supplier's copy
_TWICE = re.compile(r'^(Fumigation|Insurance) — (?=.*\1)', re.I)      # "Fumigation — Fumigation of wooden cases"
_THIS_PO = re.compile(r'\b(this|our|the)(\s+)P\.?O\b\.?')
PURCHASING_CODE = '227777'                                   # the item code every line of the purchasing department's form carries
_STATE_OUR_NO = re.compile(r'please\s+state\s+our\s+p\.?\s*o\.?\s*no', re.I)


def logistics_terms(text):
    """1D02: Logistics issues work orders, not purchase orders: "this PO" in the terms is "this Work Order" (nothing else changes)."""
    return _THIS_PO.sub(lambda m: m.group(1) + m.group(2) + 'Work Order', str(text or ''))


def _clean_line(l, office, drop_code):
    """A line as the supplier reads it: without the other suppliers' prices, without its name twice, without the purchasing code."""
    if not isinstance(l, dict):
        return l
    ls = _LESS_DISCOUNT.sub(r'\1', str(l.get('description') or '')).split('\n')
    ls[0] = _TWICE.sub('', ls[0])
    for x in ls:
        if _COMPARED.match(x):
            office.append('%s — %s' % (ls[0].strip(), x.strip()[0].lower() + x.strip()[1:]))
    out = {**l, 'description': '\n'.join(x for x in ls if not _COMPARED.match(x))}
    if drop_code and out.get('itemCode') == PURCHASING_CODE:
        out['itemCode'] = ''
    return out


def tidy(wo):
    """A work order (and its earlier issued copies) as it is shown and printed: the office's own remarks taken out of the notes,
    the note above the items and the discount line, and kept in jobNote. Nothing a person typed is touched."""
    if not isinstance(wo, dict):
        return wo
    wo = dict(wo)
    ls = str(wo.get('notes') or '').split('\n')
    office = [x.strip() for x in ls if _OFFICE_NOTE.match(x)]
    if office:
        wo['notes'] = '\n'.join(x for x in ls if not _OFFICE_NOTE.match(x)).strip('\n')
    if wo.get('headNote'):
        wo['headNote'] = '\n'.join(y for x in str(wo['headNote']).split('\n') for y in [_AS_QUOTED.sub('', x)] if y.strip() or not x.strip())
    # 1D02: a draft made before from a job carries the purchasing form's item code; one saved since then says itself what it wants
    draft = wo.get('status') == 'Draft'
    fresh = draft and not wo.get('logistics') and (wo.get('source') or {}).get('kind') == 'quotation'
    if wo.get('lines'):
        wo['lines'] = [_clean_line(l, office, fresh) for l in wo['lines']]
    if draft and wo.get('terms'):
        wo['terms'] = logistics_terms(wo['terms'])
    if office:
        have = str(wo.get('jobNote') or '').strip()
        wo['jobNote'] = '\n'.join([have] * bool(have) + [x for x in office if x not in have])
    if wo.get('revisions'):
        wo['revisions'] = [tidy(x) for x in wo['revisions']]
    return wo


def shipment_note(meta):
    """The lines above the items of a logistics work order: from where to where, the cargo, the size and the term — what the job
    says, nothing made up. The first line is the route (the list reads it there)."""
    meta = meta if isinstance(meta, dict) else {}
    out = [' → '.join(x for x in (_clean(meta.get('origin'), 160), _clean(meta.get('destination'), 160)) if x)]
    if _clean(meta.get('pickupCompany'), 160):          # 1D17: a Local job says which company the lorry loads at
        out.append('Pick up from: ' + _clean(meta.get('pickupCompany'), 160))
    for x in (meta.get('via') or []) if meta.get('direction') == 'Local' and isinstance(meta.get('via'), list) else []:   # 1D55: the stops on the way
        if isinstance(x, dict) and _clean(x.get('place'), 160) and x.get('own') is not True:      # 1D59: another lorry says it in its own row, when this supplier has it
            out.append(('Also drop off at: ' if x.get('kind') == 'drop' else 'Also pick up at: ') + _clean(x.get('place'), 160))
    size = []
    for k, unit in (('cbm', 'CBM'), ('weight', 'KG')):
        n = _f(str(meta.get(k) if meta.get(k) is not None else '').replace(',', ''), None)
        if n and n > 0:
            size.append('%s %s' % (('{:,.3f}'.format(n)).rstrip('0').rstrip('.'), unit))
    cargo = ' · '.join(x for x in [_clean(meta.get('cargo'), 200)] + size if x)
    if cargo:
        out.append('Cargo: ' + cargo)
    if _clean(meta.get('term'), 40):
        out.append('Term: ' + _clean(meta.get('term'), 40))
    return '\n'.join(x for x in out if x)


# ── settings: letterhead and the standard terms ──────────────────────────────────────────────────────────────────
def get_settings():
    with _conn() as c:
        rows = c.execute('SELECT key, value FROM bm_work_order_settings').fetchall()
    out = {'letterhead': {'company': '', 'lines': []}, 'terms': '', 'footerNote': '',
           'itemCode': '', 'supplierAcceptance': True}
    for k, v in rows:
        try:
            out[k] = json.loads(v)
        except ValueError:
            pass
    if _STATE_OUR_NO.search(str(out.get('footerNote') or '')):
        out['footerNote'] = ''          # 1D01: the purchasing form's sentence (saved with an imported Excel) — not on logistics work orders
    if not out.get('logistics') and out.get('itemCode') == PURCHASING_CODE:
        out['itemCode'] = ''            # 1D02: it came with the purchasing department's Excel; typed again and saved, it is kept
    out['terms'] = logistics_terms(out.get('terms'))
    return out


def save_settings(data, actor):
    if not isinstance(data, dict):
        raise ValueError('Invalid settings')
    lh = data.get('letterhead') if isinstance(data.get('letterhead'), dict) else {}
    clean = {
        'letterhead': {'company': _clean(lh.get('company'), 120), 'lines': [_clean(x, 200) for x in (lh.get('lines') or [])[:6] if _clean(x, 200)]},
        'terms': _clean(data.get('terms'), 12000, lines=True),
        'footerNote': _clean(data.get('footerNote'), 200),
        'itemCode': _clean(data.get('itemCode'), 40),
        'supplierAcceptance': bool(data.get('supplierAcceptance', True)),
        'logistics': True,
    }
    now = _now()
    with _conn() as c:
        for k, v in clean.items():
            c.execute('INSERT INTO bm_work_order_settings(key, value, updated_at) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET '
                      'value=excluded.value, updated_at=excluded.updated_at', (k, json.dumps(v, ensure_ascii=False), now))
        audit_actor.log_event(c, 'work_order', 'settings', 'SETTINGS', actor, detail={'keys': list(clean)})
        c.commit()
    return clean


# ── numbers ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _wo_key(no):
    return re.sub(r'[^A-Z0-9]', '', str(no or '').upper())


MY_TZ = datetime.timezone(datetime.timedelta(hours=8))   # 1C91: the day is Malaysia's, also on a server that runs in UTC


def _today():
    return datetime.datetime.now(MY_TZ).date()


def _my_day(stamp):
    """A stored time (UTC) as its day in Malaysia — the approval date written in the note; a plain date stays as it is."""
    s = str(stamp or '').strip()
    if len(s) > 10 and s[10] in 'T ':
        try:
            t = datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
            if t.tzinfo is None:
                t = t.replace(tzinfo=datetime.timezone.utc)
            return t.astimezone(MY_TZ).date().isoformat()
        except ValueError:
            pass
    return s[:10]

def next_number(today=None):
    """WO{yy}-{nnnn}: one more than the highest number of this year in BoilerMech."""
    yy = (today or _today()).strftime('%y')
    top = 0
    with _conn() as c:
        for (no,) in c.execute('SELECT wo_no FROM bm_work_orders').fetchall():
            m = re.fullmatch(r'WO%s-?(\d{1,6})' % yy, _wo_key(no)) or re.fullmatch(r'WO%s(\d{1,6})' % yy, _wo_key(no))
            if m:
                top = max(top, int(m.group(1)))
    return 'WO%s-%04d' % (yy, top + 1)


# ── validation and totals ────────────────────────────────────────────────────────────────────────────────────────
def _date(v):
    s = _clean(v, 30)
    if not s:
        return ''
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', s):
        return s
    for fmt in ('%d-%b-%Y', '%d %b %Y', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%d-%b-%y', '%d/%m/%y'):
        try:
            return datetime.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError('Dates must be like 2026-10-26 (got “%s”)' % s)


def _lines(items):
    out = []
    for x in (items or [])[:MAX_LINES]:
        if not isinstance(x, dict):
            continue
        desc = _clean(x.get('description'), 4000, lines=True)
        qty, price = _num(x.get('qty')), _num(x.get('unitPrice'))
        if not desc and qty is None and price is None:
            continue
        if not desc:
            raise ValueError('Every item needs a description')
        amount = _cents(qty * price) if (qty is not None and price is not None) else _num(x.get('amount'))
        out.append({'id': _clean(x.get('id'), 40) or str(uuid.uuid4()), 'itemCode': _clean(x.get('itemCode'), 40), 'description': desc,
                    'taxCode': _clean(x.get('taxCode'), 20), 'taskNo': _clean(x.get('taskNo'), 40), 'projectNo': _clean(x.get('projectNo'), 40).upper(),
                    'uom': _clean(x.get('uom'), 20).upper(), 'qty': qty, 'unitPrice': price, 'amount': amount})
    return out


def totals(wo):
    lines = wo.get('lines') or []
    sub = _cents(_jsum(l.get('amount') or 0 for l in lines))   # 1C92: as the page works it out
    qty = sum(l.get('qty') or 0 for l in lines)
    sst_mode = wo.get('sstMode') or 'none'
    if sst_mode == 'percent':
        sst = _js_round(sub * float(wo.get('sstPercent') or 0)) / 100
    elif sst_mode == 'amount':
        sst = _cents(wo.get('sstAmount'))
    else:
        sst = 0.0
    return {'items': len(lines), 'qty': round(qty, 4), 'subtotal': sub, 'sst': sst, 'total': _cents(sub + sst)}


def _normalise(data, old=None):
    if not isinstance(data, dict):
        raise ValueError('Invalid work order')
    wo = dict(old or {})
    head = data.get('header') if isinstance(data.get('header'), dict) else {}
    h = {}
    for k, n in HEADER_FIELDS.items():
        h[k] = _clean(head.get(k), n, lines=k in ('address', 'shipAddress'))
    h['poDate'] = _date(head.get('poDate')) or _today().isoformat()
    h['deliveryDate'] = _clean(head.get('deliveryDate'), 40)
    h['currency'] = (h['currency'] or 'MYR').upper()
    if not h['supplier']:
        raise ValueError('Supplier is required')
    wo['header'] = h
    no = _clean(data.get('woNo'), 30).upper()
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9/\-]{2,29}', no):
        raise ValueError('Work order number must be like WO26-1422')
    wo['woNo'] = no
    wo['lines'] = _lines(data.get('lines'))
    if not wo['lines']:
        raise ValueError('Add at least one item')
    wo['headNote'] = _clean(data.get('headNote'), 4000, lines=True)
    wo['notes'] = _clean(data.get('notes'), 8000, lines=True)
    if 'jobNote' in data:
        wo['jobNote'] = _clean(data.get('jobNote'), 4000, lines=True)
    wo['terms'] = logistics_terms(_clean(data.get('terms'), 12000, lines=True))
    wo['logistics'] = True
    mode = data.get('sstMode') if data.get('sstMode') in ('none', 'percent', 'amount') else 'none'
    wo['sstMode'] = mode
    wo['sstPercent'] = _num(data.get('sstPercent')) or 0
    wo['sstAmount'] = _num(data.get('sstAmount')) or 0
    wo['supplierAcceptance'] = bool(data.get('supplierAcceptance', True))
    # 1C64: the jobs this work order serves on one lorry (several projects, several drops) and how the cost is shared
    if any(k in data for k in ('jobs', 'stops', 'split')):
        import trip_jobs
        wo['stops'] = trip_jobs.clean_stops(data.get('stops') if 'stops' in data else wo.get('stops'))
        jobs = trip_jobs.clean_jobs(data.get('jobs') if 'jobs' in data else wo.get('jobs'), wo['stops'])
        wo['jobs'] = jobs if len(jobs) > 1 else []
        wo['split'] = trip_jobs.clean_split(data.get('split') if 'split' in data else wo.get('split'))
    # 1C42: where it came from (an approved quotation) — kept once set; a duplicate starts without it
    src = data.get('source') if isinstance(data.get('source'), dict) else None
    if src and src.get('kind') == 'quotation' and re.fullmatch(r'[0-9a-fA-F-]{36}', str(src.get('id') or '')):
        import job_numbers   # 1C75: the job's number comes back as J-<n> from the page — kept as Q-<n>
        wo['source'] = {'kind': 'quotation', 'id': str(src['id']), 'number': job_numbers.stored(src.get('number')) or _clean(src.get('number'), 30),
                        'supplierId': _clean(src.get('supplierId'), 40)}
    elif 'source' in data and not src:
        wo.pop('source', None)
    wo['totals'] = totals(wo)
    return wo


# ── store ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _summary(p):
    t = p.get('totals') or totals(p)
    return {'id': p['id'], 'woNo': p.get('woNo'), 'revision': p.get('revision', 0), 'status': p.get('status'),
            'supplier': (p.get('header') or {}).get('supplier'), 'vendorNo': (p.get('header') or {}).get('vendorNo'),
            'poDate': (p.get('header') or {}).get('poDate'), 'requestor': (p.get('header') or {}).get('requestor'),
            'projects': sorted({l.get('projectNo') for l in p.get('lines') or [] if l.get('projectNo')}),
            'items': t['items'], 'subtotal': t['subtotal'], 'sst': t['sst'], 'total': t['total'],
            'currency': (p.get('header') or {}).get('currency') or 'MYR',
            'issuedAt': p.get('issuedAt'), 'updatedAt': p.get('updatedAt'), 'updatedBy': p.get('updatedBy'),
            'createdAt': p.get('createdAt'), 'createdBy': p.get('createdBy'),   # 1C63: the list says who made it
            'firstLine': ((p.get('lines') or [{}])[0].get('description') or '').split('\n')[0][:90],
            **_route_of(p),   # 1C69: the list search reads "from A to B"
            'source': p.get('source') or None, 'signed': bool(p.get('signedCopy')), 'reviews': _reviews(p),
            'signedAt': (p.get('signedCopy') or {}).get('at') or '', 'auto': bool(p.get('autoFromApproval')),   # 1C70: the progress
            'cancelReason': _clean(p.get('cancelReason'), 160) if p.get('status') == 'Cancelled' else ''}


def _route_of(p):
    """1C69 · where a work order goes: the route its job wrote at the top ("A → B · as quoted in Q-12"), else the ship-to
    address as the destination."""
    note = str(p.get('headNote') or '').split('\n')[0].split(' · ')[0]
    if ' → ' in note:
        a, b = note.split(' → ', 1)
        return {'origin': a.strip()[:160], 'destination': b.strip()[:160]}
    return {'origin': '', 'destination': str((p.get('header') or {}).get('shipAddress') or '').strip()[:160]}


def _reviews(p):
    import record_review
    return record_review.summary(p)


# 1C44: the list, the supplier memory and the work orders made from each quotation come from one index. On the cloud
# server it is a compressed snapshot whose fingerprint is worked out inside PostgreSQL (snapshots.py): opening Work
# Orders, a quotation or a request no longer downloads every work order from Supabase — only when one changed.
VENDOR_FIELDS = ('vendorNo', 'supplier', 'address', 'gstRegNo', 'attn', 'tel', 'fax', 'paymentTerms', 'currency')
INDEX_VERSION_SQL = "SELECT md5(coalesce(string_agg(id || '@' || md5(payload), ',' ORDER BY id), '')) FROM bm_work_orders"
# the snapshot keeps summaries: when _summary() gains a field the key changes, so no older copy is ever used
INDEX_KEY = 'work_orders_index_1c99'   # 1C52: summaries carry the reviews · 1C56: each supplier's items · 1C63: who created it · 1C69: the route · 1C70: signed when, made by the approval


ITEM_MEMORY = 30


def _remember_items(vendor, w):
    """1C56 · the items this supplier was given before (newest first, one per description) — picked again in a click.
    'orders': its newest work orders (number, item count) — their items are read when "use all items" is pressed."""
    items = vendor['items']
    if len(vendor['orders']) < 3 and w.get('lines'):        # the newest work orders, whole ("use all items of WO-…")
        vendor['orders'].append({'id': w.get('id') or '', 'woNo': w.get('woNo') or '', 'n': len(w.get('lines') or [])})
    if len(items) >= ITEM_MEMORY:
        return
    have = {re.sub(r'\s+', ' ', i['description']).strip().upper() for i in items}
    for l in w.get('lines') or []:
        d = str(l.get('description') or '').strip()
        k = re.sub(r'\s+', ' ', d).upper()
        if not d or k in have:
            continue
        have.add(k)
        items.append({'description': d[:600], 'itemCode': l.get('itemCode') or '', 'taxCode': l.get('taxCode') or '',
                      'uom': l.get('uom') or '', 'qty': l.get('qty'), 'unitPrice': l.get('unitPrice'),
                      'projectNo': l.get('projectNo') or '', 'taskNo': l.get('taskNo') or '', 'woNo': w.get('woNo') or ''})
        if len(items) >= ITEM_MEMORY:
            break


def _build_index(c):
    orders, seen = [], {}
    for (p,) in c.execute('SELECT payload FROM bm_work_orders ORDER BY updated_at DESC').fetchall():
        w = tidy(json.loads(p))
        orders.append(_summary(w))
        h = w.get('header') or {}
        key = re.sub(r'[^A-Z0-9]', '', (h.get('supplier') or '').upper())
        if key and key not in seen:
            seen[key] = {k: h.get(k, '') for k in VENDOR_FIELDS}
            seen[key]['items'] = []
            seen[key]['orders'] = []
        if key and w.get('status') != 'Cancelled':
            _remember_items(seen[key], w)
    return {'orders': orders, 'vendors': sorted(seen.values(), key=lambda v: str(v.get('supplier') or '').lower())}


def _index():
    import snapshots
    try:
        with _conn() as c:
            return snapshots.cached(c, INDEX_KEY, INDEX_VERSION_SQL, (), _build_index)
    except Exception:  # noqa: BLE001 — the plain read, as before
        with _conn() as c:
            return _build_index(c)


def list_orders():
    return [dict(o) for o in _index()['orders']]


def get(wo_id):
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (wo_id,)).fetchone()
    if not row:
        raise KeyError('Work order not found')
    return tidy(json.loads(row[0]))


def _unique(c, wo_id, no):
    for oid, other in c.execute('SELECT id, wo_no FROM bm_work_orders').fetchall():
        if oid != wo_id and _wo_key(other) == _wo_key(no):
            raise Conflict('Work order %s already exists — use another number' % no)


def save(data, actor):
    fresh = '' if _clean((data or {}).get('id'), 40) else once.new_id(data)
    wo_id = _clean((data or {}).get('id'), 40) or fresh or str(uuid.uuid4())
    if not re.fullmatch(r'[0-9a-fA-F-]{36}', wo_id):
        raise ValueError('Invalid work order id')
    now = _now()
    who = audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # 1C92: one writer at a time (the number check, the someone-saved-first check)
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (wo_id,)).fetchone()
        old = tidy(json.loads(row[0])) if row else None
        if old and fresh and not once.mine(old, actor):   # 1D21: the same new form sent again, and somebody changed the work order it made
            raise Conflict('This work order was saved already as %s and changed since — open it from the list' % old.get('woNo'))
        if old and old.get('status') != 'Draft':
            raise Conflict('This work order is %s — press Revise to change it' % old.get('status', '').lower())
        if old and data.get('updatedAt') and old.get('updatedAt') and data['updatedAt'] != old['updatedAt'] and not once.mine(old, actor):
            raise Conflict('Someone else saved this work order a moment ago — open it again')
        if not row and data.get('updatedAt'):            # 1C99: deleted while this copy was open — never brought back silently
            gone = c.execute("SELECT action, actor_name FROM bm_change_audit WHERE entity_type='work_order' AND entity_id=? ORDER BY id DESC LIMIT 1", (wo_id,)).fetchone()
            if gone and gone[0] == 'DELETE':
                raise Conflict('This work order was deleted by %s meanwhile. To keep your copy, press Duplicate and save it as a new one.' % (gone[1] or 'someone'))
        wo = _normalise(data, old)
        wo.pop('autoFromApproval', None)   # 1C68: a person saved it — no longer only "made by the approval"
        renumbered = ''
        try:
            _unique(c, wo_id, wo['woNo'])
        except Conflict:
            # 1C43: two people started a new work order at the same time and got the same suggested number — the
            # second one simply gets the next free number (a number typed by hand still has to be changed by hand)
            if row or not data.get('autoNumber') or not re.fullmatch(r'WO\d{2}-\d{4,6}', wo['woNo']):
                raise
            taken = wo['woNo']
            yy = taken[2:4]
            top = 0
            for (other,) in c.execute('SELECT wo_no FROM bm_work_orders').fetchall():
                m = re.fullmatch(r'WO%s-?(\d{1,6})' % yy, _wo_key(other))
                if m:
                    top = max(top, int(m.group(1)))
            wo['woNo'] = 'WO%s-%04d' % (yy, top + 1)
            renumbered = taken
            _unique(c, wo_id, wo['woNo'])
        wo.update({'id': wo_id, 'status': 'Draft', 'updatedAt': now, 'updatedBy': who})
        once.stamp(wo, actor)
        if not row:
            # 1C39: a work order imported from Excel keeps the revision printed on it (a new one starts at 0)
            try:
                rev = int(float(data.get('revision') or 0))
            except (TypeError, ValueError, OverflowError):   # 1C92: also 'Infinity'
                rev = 0
            wo['revision'] = rev if 0 <= rev <= 99 else 0
        wo.setdefault('revision', 0)
        wo.setdefault('createdAt', now)
        wo.setdefault('createdBy', who)
        wo.setdefault('history', [])
        if not row:
            wo['history'].append({'at': now, 'by': who, 'action': 'Created'})
            c.execute('INSERT INTO bm_work_orders(id, wo_no, status, payload, created_at, updated_at) VALUES(?,?,?,?,?,?)',
                      (wo_id, wo['woNo'], 'Draft', json.dumps(wo, ensure_ascii=False), now, now))
        else:
            c.execute('UPDATE bm_work_orders SET wo_no=?, status=?, payload=?, updated_at=? WHERE id=?',
                      (wo['woNo'], 'Draft', json.dumps(wo, ensure_ascii=False), now, wo_id))
        audit_actor.log_event(c, 'work_order', wo_id, 'SAVE' if row else 'CREATE', actor, before=old, after=wo,
                              detail={'woNo': wo['woNo'], 'total': wo['totals']['total']}, coalesce_minutes=10 if row else 0)
        c.commit()
    return dict(wo, renumberedFrom=renumbered) if renumbered else wo


def _transition(wo_id, actor, fn, action):
    now = _now()
    who = audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # 1C92: Issue / Revise / Cancel by two people at once — one after the other
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (wo_id,)).fetchone()
        if not row:
            raise KeyError('Work order not found')
        old = json.loads(row[0])
        wo = fn(tidy(old), now, who)
        wo['updatedAt'] = now
        wo['updatedBy'] = who
        wo.setdefault('history', []).append({'at': now, 'by': who, 'action': action, 'revision': wo.get('revision', 0)})
        wo['history'] = wo['history'][-80:]
        c.execute('UPDATE bm_work_orders SET status=?, payload=?, updated_at=? WHERE id=?',
                  (wo['status'], json.dumps(wo, ensure_ascii=False), now, wo_id))
        audit_actor.log_event(c, 'work_order', wo_id, action.upper().replace(' ', '_'), actor, before=old, after=wo, detail={'woNo': wo.get('woNo')})
        c.commit()
    return wo


def issue(wo_id, actor):
    def go(wo, now, who):
        if wo.get('status') != 'Draft':
            raise Conflict('Only a draft can be issued')
        if not wo.get('lines'):
            raise ValueError('Add at least one item')
        wo['status'] = 'Issued'
        wo['issuedAt'] = now
        wo['issuedBy'] = who
        return wo
    return _transition(wo_id, actor, go, 'Issued')


def review(wo_id, note, actor):
    """1C52: anyone with the Review right marks a draft or issued work order as reviewed (nothing else changes)."""
    import record_review

    def go(wo, now, who):
        if wo.get('status') == 'Cancelled':
            raise Conflict('A cancelled work order is not reviewed')
        try:
            record_review.add(wo, actor, note, wo.get('status'))
        except record_review.AlreadyReviewed as exc:
            raise Conflict(str(exc))
        return wo
    return _transition(wo_id, actor, go, 'Reviewed')


def revise(wo_id, reason, actor):
    reason = _clean(reason, 300)
    if len(reason) < 5:
        raise ValueError('Write what changes in this revision (e.g. “Add payment term”)')

    def go(wo, now, who):
        if wo.get('status') != 'Issued':
            raise Conflict('Only an issued work order is revised')
        keep = {k: wo.get(k) for k in ('woNo', 'revision', 'header', 'lines', 'headNote', 'notes', 'terms', 'sstMode', 'sstPercent',
                                       'sstAmount', 'totals', 'issuedAt', 'issuedBy')}
        if wo.get('signedCopy'):
            keep['signedCopy'] = wo['signedCopy']          # 1C45: the signed copy stays with the revision it signs
        wo.pop('signedCopy', None)
        wo.setdefault('revisions', []).append(keep)
        wo['revisions'] = wo['revisions'][-20:]
        wo['revision'] = int(wo.get('revision') or 0) + 1
        wo['revisionNote'] = reason
        wo['status'] = 'Draft'
        wo.pop('issuedAt', None)
        return wo
    return _transition(wo_id, actor, go, 'Revision %s started: %s' % ('', reason))


def cancel(wo_id, reason, actor):
    reason = _clean(reason, 300)
    if len(reason) < 5:
        raise ValueError('Write why the work order is cancelled')

    def go(wo, now, who):
        if wo.get('status') == 'Cancelled':
            raise Conflict('Already cancelled')
        wo['status'] = 'Cancelled'
        wo['cancelledAt'] = now
        wo['cancelReason'] = reason
        return wo
    return _transition(wo_id, actor, go, 'Cancelled')


# ── 1C45: the signed copy — the issued work order printed, signed and scanned (or photographed) back ──────────────
SIGNED_MAX = 15 * 1024 * 1024
SIGNED_TYPES = {'application/pdf': '.pdf', 'image/jpeg': '.jpg', 'image/png': '.png'}


def _sniff(blob):
    head = bytes(blob[:8])
    if head.startswith(b'%PDF-'):
        return 'application/pdf'
    if head.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    return ''


def attach_signed(wo_id, blob, filename, actor):
    """Keep the signed copy of an issued work order. The file is kept like invoice evidence (storage bucket, or the
    database without one), found again by its SHA-256; replacing it keeps the earlier one in the history."""
    if not isinstance(blob, (bytes, bytearray)) or not 100 <= len(blob) <= SIGNED_MAX:
        raise ValueError('The signed copy must be a PDF or a photo under 15 MB')
    kind = _sniff(blob)
    if not kind:
        raise ValueError('Upload the signed copy as a PDF, JPG or PNG')
    blob = bytes(blob)
    digest = hashlib.sha256(blob).hexdigest()
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', _clean(filename, 120)) or ('signed' + SIGNED_TYPES[kind])
    current = get(wo_id)
    if current.get('status') != 'Issued':
        raise Conflict('The signed copy belongs to an issued work order')
    import cloud_store
    with _conn() as c:
        # kept in the storage bucket; without one (or when it cannot be reached) in the database, as invoice evidence
        c.execute('CREATE TABLE IF NOT EXISTS bm_private_evidence_blobs (sha256 TEXT PRIMARY KEY, data BYTEA NOT NULL, '
                  'size_bytes BIGINT NOT NULL, created_at TEXT NOT NULL)')
        cloud_store.save_blob(c, digest, blob)
        c.commit()

    def go(wo, now, who):
        if wo.get('status') != 'Issued':
            raise Conflict('The signed copy belongs to an issued work order')
        if wo.get('signedCopy'):
            wo['signedEarlier'] = ((wo.get('signedEarlier') or []) + [wo['signedCopy']])[-10:]
        wo['signedCopy'] = {'sha': digest, 'name': name, 'type': kind, 'size': len(blob), 'at': now, 'by': who,
                            'revision': int(wo.get('revision') or 0)}
        return wo
    return _transition(wo_id, actor, go, 'Signed copy attached')


def signed_copy(wo_id, revision=None):
    """(details, bytes) of the signed copy — of the current revision, or of an earlier issued revision."""
    wo = get(wo_id)
    meta = wo.get('signedCopy')
    if revision is not None and int(revision) != int(wo.get('revision') or 0):
        meta = next((r.get('signedCopy') for r in wo.get('revisions') or [] if int(r.get('revision') or 0) == int(revision)), None)
    if not meta or not re.fullmatch(r'[0-9a-f]{64}', str(meta.get('sha') or '')):
        raise KeyError('No signed copy for this work order yet')
    import cloud_store
    with _conn() as c:
        blob = cloud_store.load_blob(c, meta['sha'])
    if blob is None:
        raise KeyError('The signed copy could not be found in the storage')
    return dict(meta, woNo=wo.get('woNo')), blob


def delete(wo_id, actor):
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')   # 1C92: one writer at a time
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (wo_id,)).fetchone()
        if not row:
            raise KeyError('Work order not found')
        wo = json.loads(row[0])
        # 1D02: a cancelled work order can be deleted too (the change log keeps what it said) — not one with a signed copy
        if wo.get('status') == 'Cancelled':
            if wo.get('signedCopy') or any(isinstance(x, dict) and x.get('signedCopy') for x in wo.get('revisions') or []):
                raise Conflict('%s has a signed copy — it stays in the list, marked Cancelled' % (wo.get('woNo') or 'This work order'))
        elif wo.get('status') != 'Draft' or wo.get('revision') or wo.get('issuedAt') or wo.get('revisions'):
            raise Conflict('Only a draft that was never issued, or a cancelled work order, can be deleted — cancel it first')
        c.execute('DELETE FROM bm_work_orders WHERE id=?', (wo_id,))
        audit_actor.log_event(c, 'work_order', wo_id, 'DELETE', actor, before=wo, detail={'woNo': wo.get('woNo')})
        c.commit()
    return {'ok': True}


def vendors():
    """The suppliers of earlier work orders (newest details first) — the form fills itself when one is chosen."""
    return [dict(v) for v in _index()['vendors']]


# ── 1C42: a work order from an approved quotation ────────────────────────────────────────────────────────────
_RATE = re.compile(r'(?:(RM|MYR|US|USD|SGD|EUR)\s*)?(\d+(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)', re.I)
FROM_STATUSES = ('Finalized', 'Manager Approved')


def _rate(raw):
    m = _RATE.search(str(raw if raw is not None else '').strip())
    if not m:
        return None, 'MYR'
    cur = (m.group(1) or 'MYR').upper()
    cur = {'RM': 'MYR', 'US': 'USD'}.get(cur, cur)
    return float(m.group(2).replace(',', '')), cur


def _f(v, default=None):
    try:
        x = float(str(v).replace(',', '').strip())
        return x if x == x else default
    except (TypeError, ValueError):
        return default


def quote_supplier_lines(doc, supplier_id):
    """The fee lines of one supplier of a quotation, as work-order items: [{description, uom, qty, rate, currency, fx,
    myr}], the lines left out ({name, why}) and the supplier's discount / SST as quoted."""
    out, left = [], []
    row_names = {str(r.get('id')): (_clean(str(r.get('name') or '').split('\n')[0], 120) or 'Fee')
                 for sec in doc.get('sections') or [] for r in sec.get('rows') or [] if r.get('id')}
    import quotation_board
    cover = quotation_board.covers(doc, supplier_id)   # 1C79: a lump sum says everything it covers, also the fees marked "included in" it
    for sec in doc.get('sections') or []:
        for r in sec.get('rows') or []:
            name = _clean(r.get('name') or r.get('description'), 400) or 'Fee'
            b = (r.get('bids') or {}).get(supplier_id)
            if not isinstance(b, dict):
                left.append({'name': name, 'why': 'not quoted by this supplier'})
                continue
            if b.get('notApplicable'):
                inc = row_names.get(str(b.get('includedIn') or '')) or _clean(b.get('includedIn'), 120)   # 1C68: the fee's name, not its id
                left.append({'name': name, 'why': ('included in ' + inc) if inc else 'not applicable'})
                continue
            rate, cur = _rate(b.get('rate'))
            qty, fx = _f(b.get('qty')), _f(b.get('fx'), 1.0) or 1.0
            uom = _clean(b.get('uom'), 20).upper()
            if rate is None or qty is None or qty <= 0 or not uom:
                left.append({'name': name, 'why': 'rate, quantity or unit missing'})
                continue
            parts = whole_parts.of(b)                   # 1D30: a whole quotation taken by kind of fee: the supplier is told its own fees
            if parts:
                out += [{'description': p['description'], 'section': name[:80], 'uom': p['uom'] or 'LOT', 'qty': p['qty'], 'rate': p['rate'], 'currency': 'MYR', 'fx': 1.0, 'myr': round(p['rate'], 4)} for p in parts]
                continue
            details = [x for x in (_clean(r.get('tonnage'), 20), (_clean(r.get('lengthFt'), 10) + 'FT') if _clean(r.get('lengthFt'), 10) else '',
                                   _clean(r.get('measurement'), 40)) if x and x.upper() not in name.upper()]
            desc = name + (' (' + ' · '.join(details) + ')' if details else '')
            inc = [_clean(x, 60) for x in cover.get(str(r.get('id')), []) + whole_parts.names(b) if _clean(x, 60)][:16]      # 1D72: a sum of fees changed by hand: the supplier is told what it is for
            if inc:   # 1C68: an inclusive price says on the work order what it covers (1C79: every fee, even when the name says "incl.")
                have = desc.lower()
                inc = [x for x in inc if x.lower() not in have]
                if inc:
                    desc += '\nIncluding ' + ', '.join(inc)
            out.append({'description': desc, 'section': _clean(sec.get('name'), 80), 'uom': uom, 'qty': qty, 'rate': rate, 'currency': cur,
                        'fx': fx if cur != 'MYR' else 1.0, 'myr': round(rate * (fx if cur != 'MYR' else 1.0), 4)})
    return out, left


def _svc_amount(x):
    rate, cur = _rate(x.get('rate'))
    q = _f(x.get('qty'), None) if str(x.get('qty') if x.get('qty') is not None else '').strip() else 1.0
    return _cents(rate * q) if rate is not None and rate >= 0 and q and q > 0 and cur != 'USD' else None


def svc_kind(x):
    """1D16: what is one and the same service. Fumigation is fumigation; two "Other service" lines are the same only when they
    have the same name (a survey and a courier are both paid, whoever charges them)."""
    k = str(x.get('kind') or 'Other service')
    return k + '|' + re.sub(r'[^A-Z0-9]', '', str(x.get('name') or '').upper()) if k == 'Other service' else k


def _svc_counted(doc):
    """1C85: the fumigation / insurance / other service lines of a job that count — the same rule as the job page: per
    kind of service one supplier, the one picked, else the cheapest; a kind quoted by one supplier only: all its lines."""
    L = [x for x in doc.get('services') or [] if isinstance(x, dict)]
    sup = lambda x: _clean(x.get('supplier'), 160).upper()
    kinds = {}
    for x in L:
        kinds.setdefault(svc_kind(x), []).append(x)
    out = []
    for same in kinds.values():
        names = list(dict.fromkeys(sup(y) for y in same))
        if len(names) < 2:
            out += same
            continue
        picked = next((y for y in same if y.get('pick')), None)
        if picked:
            best = sup(picked)
        else:
            tot = lambda n: sum((_svc_amount(y) if _svc_amount(y) is not None else float('inf')) for y in same if sup(y) == n)
            best = min(names, key=tot)
        out += [y for y in same if sup(y) == best]
    return out


def _svc_key(name):
    return 'svc:' + re.sub(r'[^A-Z0-9]', '', _clean(name, 160).upper())[:36]


def service_suppliers(doc):
    """1C85: the suppliers of a job's fumigation / insurance / other services that count — each gets its own work order
    (never on the forwarder's): [{id: 'svc:…', name, lines: [{description, uom, qty, rate}], left: [...], total}]."""
    groups = {}
    for x in _svc_counted(doc):
        name = _clean(x.get('supplier'), 160)
        if not name:
            continue
        g = groups.setdefault(_svc_key(name), {'id': _svc_key(name), 'name': name, 'lines': [], 'left': [], 'total': 0.0})
        kind, own = _clean(x.get('kind'), 60), _clean(x.get('name'), 300)
        what = own if own and kind.lower() in own.lower() else ' — '.join(v for v in (kind, own) if v) or 'Service'
        rate, cur = _rate(x.get('rate'))
        q = _f(x.get('qty'), None) if str(x.get('qty') if x.get('qty') is not None else '').strip() else 1.0
        if rate is None or not q or q <= 0 or cur == 'USD':
            g['left'].append({'name': what, 'why': 'rate or quantity missing' if cur != 'USD' else 'quoted in USD — no exchange rate'})
            continue
        note = _clean(x.get('note'), 400)
        note = '' if _COMPARED.match(note) else note[:200]          # 1D02: never the other suppliers' prices
        g['lines'].append({'description': what + ('\n' + note if note else ''), 'uom': _clean(x.get('uom'), 20).upper() or 'LOT', 'qty': q, 'rate': rate})
        g['total'] = _cents(g['total'] + rate * q)
    return [g for g in groups.values() if g['lines'] or g['left']]


def job_suppliers(doc):
    """1C85: every supplier a job gives work to — the forwarder chosen (or each forwarder when none is chosen yet) and each
    service supplier — with the work orders already made for it. A work order is always for one supplier."""
    qid = _clean(doc.get('id'), 40)
    made = {}
    for o in list_orders():
        src = o.get('source') or {}
        if src.get('id') == qid and o.get('status') != 'Cancelled':
            made.setdefault(src.get('supplierId') or '', []).append({'id': o.get('id'), 'woNo': o.get('woNo'), 'status': o.get('status')})
    sel = _clean(doc.get('selectedSupplierId'), 40)
    sups = [s for s in doc.get('suppliers') or [] if isinstance(s, dict) and _clean(s.get('name'), 160)]
    out = []
    for s in sups:
        if sel and s.get('id') != sel:
            continue
        lines = quote_supplier_lines(doc, s.get('id'))[0]
        # a work order made before 1C85 has no supplier written: it is the chosen forwarder's
        wo = made.get(s.get('id'), []) + (made.get('', []) if s.get('id') == sel or len(sups) == 1 else [])
        out.append({'id': s.get('id'), 'name': _clean(s.get('name'), 160), 'kind': 'forwarder' if sel else 'quoted',
                    'total': _cents(_jsum(l['myr'] * l['qty'] for l in lines)), 'workOrders': wo})
    for g in service_suppliers(doc):
        out.append({'id': g['id'], 'name': g['name'], 'kind': 'service', 'total': g['total'], 'workOrders': made.get(g['id'], [])})
    return out


def quotation_choices():
    """Approved quotations a work order can be made from (newest first), with the work orders already made."""
    import quotation_board
    made = {}
    for w in _index()['orders']:
        src = w.get('source') or {}
        if src.get('kind') == 'quotation' and src.get('id'):
            made.setdefault(src['id'], []).append({'id': w.get('id'), 'woNo': w.get('woNo'), 'status': w.get('status')})
    out = []
    for q in quotation_board.list_docs():
        if q.get('status') in FROM_STATUSES:
            out.append({k: q.get(k) for k in ('id', 'quotationNumber', 'status', 'customer', 'project', 'origin', 'destination', 'selectedSupplierId', 'updatedAt')}
                       | {'workOrders': made.get(q.get('id'), [])})
    return out


def _live_for(doc, supplier_id):
    """1C90: the job's work orders for one supplier that are not cancelled. A work order made before 1C85 has no supplier
    written: it is the chosen forwarder's (or the only supplier's)."""
    qid = _clean(doc.get('id'), 40)
    sid = _clean(supplier_id, 40)
    sel = _clean(doc.get('selectedSupplierId'), 40)
    sups = [s for s in doc.get('suppliers') or [] if isinstance(s, dict) and _clean(s.get('name'), 160)]
    legacy = not sid.startswith('svc:') and (sid == sel or len(sups) == 1)
    out = []
    for o in list_orders():
        src = o.get('source') or {}
        if not qid or src.get('id') != qid or o.get('status') == 'Cancelled':
            continue
        own = _clean(src.get('supplierId'), 40)
        if own == sid or (not own and legacy):
            out.append({'id': o.get('id'), 'woNo': o.get('woNo'), 'status': o.get('status')})
    return out


def from_quotation(doc, actor, supplier_id=''):
    """A new, unsaved work order from an approved quotation: the winning (or chosen) supplier, its quoted lines at the
    quoted rates and quantities, its discount and SST, the customer and route as delivery. Returns {'order': draft}
    or {'needSupplier': [...]} when the quotation has no winner yet and none was chosen, or {'existing': {...}} when
    the job already has a work order for that supplier (1C90: it is opened — never a second one for the same supplier)."""
    import quotation_board
    import job_numbers
    status = quotation_board.current_status(doc)
    number = job_numbers.display(_clean(doc.get('quotationNumber'), 30))   # 1C75: J-<n>, as people see it
    if status not in FROM_STATUSES:
        raise ValueError('%s is “%s” — a work order is made from a job the manager has approved' % (number or 'This job', status))
    if str(supplier_id or '').startswith('svc:'):
        live = _live_for(doc, str(supplier_id)[:40])
        if live:
            g = next((x for x in service_suppliers(doc) if x['id'] == str(supplier_id)[:40]), {})
            return {'existing': live[0], 'number': number, 'supplier': g.get('name') or ''}
        return _from_service(doc, actor, str(supplier_id)[:40], number)
    if not str(supplier_id or '').strip():
        # 1C85: a job that gives work to several suppliers (the forwarder, fumigation, insurance …): one work order each —
        # the page lists them, with the work orders already made, and the person makes (or opens) each one
        work = job_suppliers(doc)
        if len(work) > 1 and any(x['kind'] == 'service' for x in work):
            return {'chooseSupplier': work, 'number': number}
    sups = [s for s in doc.get('suppliers') or [] if isinstance(s, dict) and _clean(s.get('name'), 160)]
    sid = _clean(supplier_id, 40) or _clean(doc.get('selectedSupplierId'), 40)
    if not sid or not any(s.get('id') == sid for s in sups):
        if len(sups) == 1:
            sid = sups[0]['id']
        else:
            return {'needSupplier': [{'id': s.get('id'), 'name': _clean(s.get('name'), 160),
                                      'total': _cents(_jsum(l['myr'] * l['qty'] for l in quote_supplier_lines(doc, s.get('id'))[0]))} for s in sups]}
    sup = next(s for s in sups if s.get('id') == sid)
    live = _live_for(doc, sid)
    if live:
        return {'existing': live[0], 'number': number, 'supplier': _clean(sup.get('name'), 160)}
    lines, left = quote_supplier_lines(doc, sid)
    if not lines:
        raise ValueError('%s has no complete quoted line for %s' % (number or 'The job', _clean(sup.get('name'), 160)))
    discount = max(0.0, _f(sup.get('discount'), 0.0) or 0.0)
    currencies = {l['currency'] for l in lines}
    one = len(currencies) == 1 and not discount
    cur = next(iter(currencies)) if one else 'MYR'
    meta = doc.get('meta') or {}
    project = _clean(meta.get('project'), 40).upper()
    settings = get_settings()
    who = audit_actor.actor_name(actor)
    known = {re.sub(r'[^A-Z0-9]', '', v['supplier'].upper()): v for v in vendors()}
    v = known.get(re.sub(r'[^A-Z0-9]', '', _clean(sup.get('name'), 160).upper()), {})
    items = []
    for l in lines:
        price = l['rate'] if one else l['myr']
        note = '' if one or l['currency'] == 'MYR' else ' — quoted %s %s × %s' % (l['currency'], ('%.4f' % l['rate']).rstrip('0').rstrip('.'), ('%.4f' % l['fx']).rstrip('0').rstrip('.'))
        items.append({'id': str(uuid.uuid4()), 'itemCode': settings.get('itemCode') or '', 'description': l['description'] + note, 'taxCode': '',
                      'taskNo': '', 'projectNo': project, 'uom': l['uom'], 'qty': l['qty'], 'unitPrice': round(price, 4),
                      'amount': _cents(l['qty'] * round(price, 4))})
    if discount:
        items.append({'id': str(uuid.uuid4()), 'itemCode': '', 'description': 'Less discount', 'taxCode': '',
                      'taskNo': '', 'projectNo': project, 'uom': 'LOT', 'qty': 1, 'unitPrice': -_cents(discount), 'amount': -_cents(discount)})
    sst_amount = str(sup.get('sstAmount') if sup.get('sstAmount') is not None else '').strip()
    if sst_amount != '':
        amt = max(0.0, _f(sst_amount, 0.0) or 0.0)
        sst = {'sstMode': 'amount' if amt else 'none', 'sstAmount': _cents(amt), 'sstPercent': 0}
    else:
        pct = max(0.0, _f(sup.get('tax'), 0.0) or 0.0)
        sst = {'sstMode': 'percent' if pct else 'none', 'sstPercent': pct, 'sstAmount': 0}
    # 1C75: the person who asked for the job is the requestor (the one who approves issues it); the supplier's own
    # quotation number (read when its quotation was added to the job) is "Your reference"
    requestor = _clean(meta.get('requestedBy'), 80) or _clean(doc.get('createdBy'), 80) or who
    your_ref = ''
    try:
        import trip_requests
        key = re.sub(r'[^A-Z0-9]', '', _clean(sup.get('name'), 160).upper())
        refs = trip_requests.quote_refs_of(doc.get('id'))
        mine = [r['quoteRef'] for r in refs if key and re.sub(r'[^A-Z0-9]', '', str(r['supplier']).upper()) == key]
        your_ref = _clean(mine[0] if len(mine) == 1 else '', 80)
    except Exception:
        pass
    approved = next((h for h in reversed(doc.get('decisionHistory') or []) if isinstance(h, dict) and h.get('action') in ('finalize', 'to_coo', 'finalize_by_invoice')), {})
    wo = {
        'id': '', 'isNew': True, 'woNo': next_number(), 'revision': 0, 'status': 'Draft',
        'header': {'vendorNo': v.get('vendorNo', ''), 'supplier': _clean(sup.get('name'), 160), 'address': v.get('address', ''), 'gstRegNo': v.get('gstRegNo', ''),
                   'yourReference': your_ref, 'deliveryDate': _day_said(meta.get('deliveryDate')), 'shipTo': _ship_to(meta), 'shipAddress': _clean(meta.get('destination'), 400),
                   'attn': v.get('attn', ''), 'tel': v.get('tel', ''), 'fax': v.get('fax', ''), 'poDate': _today().isoformat(), 'prNo': '',
                   'requestor': requestor, 'issuedBy': who, 'currency': cur, 'paymentTerms': v.get('paymentTerms', '')},
        'lines': items,
        'headNote': shipment_note(meta),
        'notes': '', 'jobNote': 'Based on job %s%s.' % (number or '', (' (approved by %s on %s)' % (approved.get('by') or '', _my_day(approved.get('at')))) if approved.get('by') else '')
                 + ('\nNot in this work order: ' + '; '.join('%s — %s' % (x['name'], x['why']) for x in left[:12]) if left else ''),
        'terms': settings.get('terms') or '', 'supplierAcceptance': settings.get('supplierAcceptance', True) is not False,
        'source': {'kind': 'quotation', 'id': _clean(doc.get('id'), 40), 'number': _clean(doc.get('quotationNumber'), 30), 'supplierId': sid},
        **sst,
    }
    if len(meta.get('jobs') or []) > 1:     # 1C64: a quotation for several jobs on one lorry: the work order keeps them
        import trip_jobs
        try:
            wo['stops'] = trip_jobs.clean_stops(meta.get('stops'))
            wo['jobs'] = trip_jobs.clean_jobs(meta.get('jobs'), wo['stops'])
            wo['split'] = trip_jobs.clean_split(meta.get('split'))
        except ValueError:
            pass
    wo['totals'] = totals(wo)
    return {'order': wo, 'left': left, 'quotedTotal': _cents(_jsum(l['myr'] * l['qty'] for l in lines) - discount)}


def _day_said(v):
    """1D86: the delivery date of a job on its work order as every other date there: 10-Jan-2027, not 2027-01-10; words ("2 weeks") stay."""
    m = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})(?:T.*)?', str(v or '').strip())
    try:
        return datetime.date(*map(int, m.groups())).strftime('%d-%b-%Y') if m else _clean(v, 40)
    except ValueError:
        return _clean(v, 40)


def _ship_to(meta):
    """Where the goods go: the customer — of an Import (1D14) the customer box holds the shipper, so the site or the destination."""
    if meta.get('direction') == 'Import':
        return _clean(meta.get('site') or meta.get('destination'), 120)
    if meta.get('direction') == 'Local':
        return _clean(meta.get('customer') or meta.get('site') or meta.get('destination'), 120)
    return _clean(meta.get('customer'), 120)


def _from_service(doc, actor, key, number):
    """1C85: the work order of one service supplier of a job (fumigation, insurance …): its own lines only."""
    g = next((x for x in service_suppliers(doc) if x['id'] == key), None)
    if not g:
        raise ValueError('%s has no other service supplier “%s” any more' % (number or 'The job', key[4:]))
    if not g['lines']:
        raise ValueError('%s: no complete line for %s (%s)' % (number or 'The job', g['name'], '; '.join(x['why'] for x in g['left'][:3])))
    meta = doc.get('meta') or {}
    project = _clean(meta.get('project'), 40).upper()
    settings = get_settings()
    who = audit_actor.actor_name(actor)
    known = {re.sub(r'[^A-Z0-9]', '', v['supplier'].upper()): v for v in vendors()}
    v = known.get(re.sub(r'[^A-Z0-9]', '', g['name'].upper()), {})
    items = [{'id': str(uuid.uuid4()), 'itemCode': settings.get('itemCode') or '', 'description': l['description'], 'taxCode': '', 'taskNo': '',
              'projectNo': project, 'uom': l['uom'], 'qty': l['qty'], 'unitPrice': round(l['rate'], 4), 'amount': _cents(l['qty'] * round(l['rate'], 4))}
             for l in g['lines']]
    requestor = _clean(meta.get('requestedBy'), 80) or _clean(doc.get('createdBy'), 80) or who
    approved = next((h for h in reversed(doc.get('decisionHistory') or []) if isinstance(h, dict) and h.get('action') in ('finalize', 'to_coo', 'finalize_by_invoice')), {})
    wo = {
        'id': '', 'isNew': True, 'woNo': next_number(), 'revision': 0, 'status': 'Draft',
        'header': {'vendorNo': v.get('vendorNo', ''), 'supplier': g['name'], 'address': v.get('address', ''), 'gstRegNo': v.get('gstRegNo', ''),
                   'yourReference': '', 'deliveryDate': _day_said(meta.get('deliveryDate')), 'shipTo': _ship_to(meta), 'shipAddress': _clean(meta.get('destination'), 400),
                   'attn': v.get('attn', ''), 'tel': v.get('tel', ''), 'fax': v.get('fax', ''), 'poDate': _today().isoformat(), 'prNo': '',
                   'requestor': requestor, 'issuedBy': who, 'currency': 'MYR', 'paymentTerms': v.get('paymentTerms', '')},
        'lines': items,
        'headNote': shipment_note(meta),
        'notes': '', 'jobNote': 'Based on job %s%s — the %s for this job, quoted by %s (a work order of its own, apart from the forwarder\'s).' % (
            number or '', (' (approved by %s on %s)' % (approved.get('by') or '', _my_day(approved.get('at')))) if approved.get('by') else '',
            ' / '.join(dict.fromkeys(l['description'].split(' — ')[0].split('\n')[0].lower() for l in g['lines'])), g['name'])
                 + ('\nNot in this work order: ' + '; '.join('%s — %s' % (x['name'], x['why']) for x in g['left'][:12]) if g['left'] else ''),
        'terms': settings.get('terms') or '', 'supplierAcceptance': settings.get('supplierAcceptance', True) is not False,
        'source': {'kind': 'quotation', 'id': _clean(doc.get('id'), 40), 'number': _clean(doc.get('quotationNumber'), 30), 'supplierId': key, 'service': True},
        'sstMode': 'none', 'sstPercent': 0, 'sstAmount': 0,
    }
    wo['totals'] = totals(wo)
    return {'order': wo, 'left': g['left'], 'quotedTotal': g['total']}


def ensure_from_quotation(doc, actor):
    """1C68: the moment the manager approves a quotation, its work order exists — a Draft made from the approved supplier's
    lines (the same as "From approved quotation"), to be checked, issued, printed and signed. Nothing is made when the
    quotation already has a work order that is not cancelled, or when no supplier was chosen.
    Returns {'made': {...}} / {'existing': {...}} / {'skipped': why}."""
    import quotation_board
    if quotation_board.current_status(doc) not in FROM_STATUSES:
        return {'skipped': 'not approved'}
    # 1C85: one work order for each supplier the job gives work to — the forwarder chosen and each fumigation / insurance
    # supplier — never two suppliers on one work order; a supplier that has one already is left as it is
    made, existing = [], []
    for sp in job_suppliers(doc):
        if sp['kind'] == 'quoted':
            continue                      # no forwarder chosen yet: nothing is made for the forwarders
        if sp['workOrders']:
            existing += sp['workOrders']
            continue
        try:
            one = _ensure_one(doc, actor, sp['id'])
        except ValueError:
            continue
        if one:
            made.append(one)
    if made:
        return {'made': made[0], 'all': made, 'existing': existing}
    if existing:
        return {'existing': existing[0]}
    return {'skipped': 'no supplier chosen'}


def _ensure_one(doc, actor, supplier_id):
    r = from_quotation(doc, actor, supplier_id)
    if 'order' not in r:
        return None
    wo = dict(r['order'])
    wo.pop('isNew', None)
    wo['id'] = ''
    wo['autoNumber'] = True
    saved = save(wo, actor)
    with _conn() as c:   # marked as made by the approval — until a person saves it (save() drops the mark)
        c.execute('BEGIN IMMEDIATE')   # 1C92: one writer at a time
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (saved['id'],)).fetchone()
        if row:
            p = json.loads(row[0])
            p['autoFromApproval'] = True
            c.execute('UPDATE bm_work_orders SET payload=? WHERE id=?', (json.dumps(p, ensure_ascii=False), saved['id']))
            c.commit()
    return {'id': saved.get('id'), 'woNo': saved.get('woNo'), 'status': saved.get('status'), 'left': len(r.get('left') or []), 'supplier': wo['header'].get('supplier')}


def drop_auto_drafts(quotation_id, actor):
    """1C68: the approval was taken back — the draft work order made by that approval goes with it (only an untouched-by-
    issue Draft made automatically; an issued or hand-made one stays). Returns the numbers removed."""
    gone = []
    for o in list_orders():
        if (o.get('source') or {}).get('id') != quotation_id or o.get('status') != 'Draft':
            continue
        try:
            full = get(o['id'])
        except KeyError:
            continue
        if full.get('autoFromApproval') and not full.get('issuedAt') and not full.get('revision'):
            try:
                delete(o['id'], actor)
                gone.append(o.get('woNo'))
            except (Conflict, KeyError):
                pass
    return gone


def live_for(quotation_id):
    """1D05: the work orders of a job that are not cancelled: [{'woNo','supplier','status'}]."""
    return [{'woNo': str(o.get('woNo') or ''), 'supplier': str(o.get('supplier') or ''), 'status': str(o.get('status') or '')}
            for o in list_orders() if (o.get('source') or {}).get('id') == quotation_id and o.get('status') != 'Cancelled']


# ── import of an Excel work order (.xls / .xlsx) ─────────────────────────────────────────────────────────────────
def _grid(blob, name=''):
    if blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        import ole_files
        for _, visible, rows in ole_files.read_xls(blob, max_cols=80):
            if visible and rows:
                return rows
        raise ValueError('The Excel file has no visible sheet')
    if blob.startswith(b'PK'):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(blob), data_only=True, read_only=True)
        for ws in wb.worksheets:
            rows = [list(r)[:80] for r in ws.iter_rows(min_row=1, max_row=min(ws.max_row or 600, 600), values_only=True)]
            if any(any(v not in (None, '') for v in r) for r in rows):
                return rows
        raise ValueError('The Excel file is empty')
    raise ValueError('Choose the Excel work order (.xls or .xlsx)')


def _txt(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.strftime('%Y-%m-%d')
    return str(v).rstrip()          # the indentation of the terms is kept


def import_excel(blob, name=''):
    """The Excel work order form → a draft (not saved), plus the letterhead and the terms it carries."""
    rows = [[_txt(v) for v in r] for r in _grid(blob, name)]
    cell = lambda r, c: rows[r][c] if 0 <= r < len(rows) and 0 <= c < len(rows[r]) else ''
    vals = lambda r, c0, c1: [(c, rows[r][c].strip()) for c in range(c0, min(c1, len(rows[r]))) if rows[r][c].strip() not in ('', ':')]
    find = lambda pat, rmax=60: next(((r, c) for r in range(min(rmax, len(rows))) for c in range(len(rows[r])) if re.fullmatch(pat, rows[r][c].strip(), re.I)), None)
    head_at = find(r'description', 120)
    if not head_at or not find(r'\s*work\s*order\s*', 40):
        raise ValueError('This does not look like a work order (no “WORK ORDER” title or item table)')
    hr = head_at[0]
    # the columns of the item table, from its header row
    cols = {}
    for c, v in vals(hr, 0, 80):
        k = re.sub(r'[^a-z]', '', v.lower())
        for key, pat in (('no', r'^no$'), ('itemCode', r'^itemcode'), ('description', r'^description'), ('taxCode', r'^taxcode'),
                         ('taskNo', r'^taskno'), ('projectNo', r'^projno|^projectno'), ('uom', r'^uom'), ('qty', r'^qty'),
                         ('unitPrice', r'^unitprice'), ('amount', r'^amount')):
            if re.search(pat, k) and key not in cols:
                cols[key] = c
    # letterhead: the lines above the title
    title = find(r'\s*work\s*order\s*', 40)
    letter = [' '.join(x[1] for x in vals(r, 0, 80)) for r in range(0, title[0]) if vals(r, 0, 80)]
    lh = {'company': letter[0] if letter else '', 'lines': [re.sub(r'\s+', ' ', x) for x in letter[1:6]]}
    # the three header blocks: labels on the left, values after the colon
    label_of = lambda v: re.sub(r'[^a-z/]', '', v.lower())
    left = mid = right_col = None
    for r in range(title[0], hr):
        for c, v in vals(r, 0, 80):
            lv = label_of(v)
            if lv == 'vendorno':
                left = c
            elif lv == 'yourreference':
                mid = c
            elif lv == 'pono':
                right_col = c
    if left is None or mid is None or right_col is None:
        raise ValueError('The supplier / order blocks of the work order were not found')
    h = {k: '' for k in HEADER_FIELDS}
    ALL_LABELS = {'vendorno', 'supplier', 'address', 'gstregno', 'yourreference', 'deliverydate', 'shipto', 'attn', 'telno', 'faxno',
                  'pono', 'revision', 'podate', 'pr/mrno', 'prno', 'mrno', 'requestor', 'issuedby', 'currency', 'paymentterms', 'page'}

    def block(c0, c1, labels):
        """labels in column range c0..; a value is the first text right of the label (same row, or the next row)."""
        found = []
        for r in range(title[0], hr):
            for c, v in vals(r, c0, c0 + 4):
                if c < c1 and label_of(v) in labels:
                    found.append((r, labels[label_of(v)]))
        found.sort()
        out = {}
        for i, (r, key) in enumerate(found):
            nxt = found[i + 1][0] if i + 1 < len(found) else hr
            got = []
            for rr in range(r, nxt):
                got += [v for cc, v in vals(rr, c0 + 3, c1) if label_of(v) not in ALL_LABELS]
            out[key] = got
        return out
    lb = block(left, mid, {'vendorno': 'vendorNo', 'supplier': 'supplier', 'address': 'address', 'gstregno': 'gstRegNo'})
    mb = block(mid - 1, right_col, {'yourreference': 'yourReference', 'deliverydate': 'deliveryDate', 'shipto': 'shipTo',
                                    'address': 'shipAddress', 'attn': 'attn', 'telno': 'tel', 'faxno': 'fax'})
    for k, v in list(lb.items()) + list(mb.items()):
        h[k] = '\n'.join(v) if k in ('address', 'shipAddress') else ' '.join(v)
    # the order block: its values stand one under the other in the same order as its labels (in the Excel form the
    # values are a row lower than their labels further down), so they are matched in order
    order_labels = []
    values = []
    for r in range(title[0], hr):
        for c, v in vals(r, right_col - 2, 80):
            lv = label_of(v)
            if lv in ('pono', 'revision', 'podate', 'pr/mrno', 'prno', 'mrno', 'requestor', 'issuedby', 'currency', 'paymentterms', 'page'):
                order_labels.append(lv)
            elif c > right_col + 3 and v.strip():
                values.append(v.strip())
    mapping = {'pono': 'woNo', 'revision': 'revision', 'podate': 'poDate', 'pr/mrno': 'prNo', 'prno': 'prNo', 'mrno': 'prNo',
               'requestor': 'requestor', 'issuedby': 'issuedBy', 'currency': 'currency', 'paymentterms': 'paymentTerms', 'page': 'page'}
    order = {mapping[l]: v for l, v in zip(order_labels, values)}
    # sanity: a currency code where the currency belongs
    if order.get('currency') and not re.fullmatch(r'[A-Z]{3}', order['currency']):
        for k in ('issuedBy', 'paymentTerms'):
            if re.fullmatch(r'[A-Z]{3}', order.get(k, '')):
                order['currency'], order[k] = order[k], order['currency']
    for k in ('prNo', 'requestor', 'issuedBy', 'paymentTerms'):
        h[k] = order.get(k, '')
    h['currency'] = order.get('currency') or 'MYR'
    try:
        h['poDate'] = _date(order.get('poDate'))
    except ValueError:
        h['poDate'] = ''
    # items: a row with a number in NO. starts an item; text-only rows continue its description
    lines, head_note, notes, terms, cur, zone = [], [], [], [], None, 'items'
    end_row = len(rows)
    for r in range(hr + 1, len(rows)):
        joined = ' '.join(v for _, v in vals(r, 0, 80))
        if re.search(r'please state our po|total\s+\w*\s*excl', joined, re.I):
            end_row = r
            break
    footer_note = ''
    for r in range(hr + 1, len(rows)):
        joined = ' '.join(v for _, v in vals(r, 0, 80))
        if re.search(r'please state our po', joined, re.I):
            footer_note = re.sub(r'^=\s*"|"$', '', joined.strip())
    for r in range(hr + 1, end_row):
        desc = cell(r, cols.get('description', 7))
        no = cell(r, cols.get('no', 0))
        if re.fullmatch(r'\d{1,3}', no or ''):
            cur = {'id': str(uuid.uuid4()), 'itemCode': cell(r, cols.get('itemCode', 2)), 'description': desc.rstrip(),
                   'taxCode': cell(r, cols['taxCode']) if 'taxCode' in cols else '', 'taskNo': cell(r, cols['taskNo']) if 'taskNo' in cols else '',
                   'projectNo': cell(r, cols['projectNo']) if 'projectNo' in cols else '', 'uom': cell(r, cols['uom']) if 'uom' in cols else '',
                   'qty': cell(r, cols['qty']) if 'qty' in cols else '', 'unitPrice': cell(r, cols['unitPrice']) if 'unitPrice' in cols else '',
                   'amount': cell(r, cols['amount']) if 'amount' in cols else ''}
            lines.append(cur)
            zone = 'items'
            continue
        if re.match(r'\s*(bm\s*)?t\s*&\s*c\b|terms\s*(&|and)\s*conditions', desc, re.I):
            zone = 'terms'
        elif zone == 'items' and cur is not None and re.match(r'\s*(payment\s+milestones?|remarks?|notes?)\b', desc, re.I):
            zone = 'notes'
        if zone == 'terms':
            terms.append(desc.rstrip())
        elif cur is None:
            head_note.append(desc.rstrip())
        elif zone == 'notes':
            notes.append(desc.rstrip())
        else:
            cur['description'] += '\n' + desc.rstrip()
    for l in lines:
        l['description'] = l['description'].strip('\n ').replace('\n \n', '\n\n')
        l['description'] = re.sub(r'\n{3,}', '\n\n', l['description'])
    if not lines:
        raise ValueError('No items found in the work order')
    strip = lambda xs: '\n'.join(xs).strip('\n ').replace('\n \n', '\n\n')
    term_text = strip(terms)
    term_text = re.sub(r'^\s*(bm\s*)?t\s*&\s*c\s*:?-?\s*\n?', '', term_text, flags=re.I)
    draft = {'woNo': (order.get('woNo') or '').upper(), 'revision': int(float(order.get('revision') or 0)) if re.fullmatch(r'\d+(\.0)?', order.get('revision') or '') else 0,
             'header': h, 'lines': lines, 'headNote': strip(head_note), 'notes': strip(notes), 'terms': term_text,
             'sstMode': 'none', 'sstPercent': 0, 'sstAmount': 0}
    # SST amount printed under the totals
    for r in range(end_row, len(rows)):
        joined = ' '.join(v for _, v in vals(r, 0, 80))
        if re.search(r'\bsst\s+amount\b', joined, re.I):
            nums = [float(v.replace(',', '')) for _, v in vals(r, 0, 80) if re.fullmatch(r'-?[\d,]+(\.\d+)?', v)]
            if nums and nums[-1] > 0:
                draft.update({'sstMode': 'amount', 'sstAmount': nums[-1]})
    item_code = next((l['itemCode'] for l in lines if l['itemCode']), '')
    return {'draft': draft, 'letterhead': lh, 'terms': term_text, 'footerNote': footer_note, 'itemCode': item_code,
            'printedTotal': next((float(v.replace(',', '')) for r in range(end_row, len(rows)) for _, v in vals(r, 0, 80)[-1:]
                                  if re.search(r'incl', ' '.join(x for _, x in vals(r, 0, 80)), re.I) and re.fullmatch(r'[\d,]+(\.\d+)?', v)), None)}


# ── 1C63: items from a file, so nobody types them one by one ─────────────────────────────────────────────────────────
# Any Excel (.xls / .xlsx), CSV or PDF with an item table — a supplier quotation, a BOQ, a price list, an earlier work
# order. The table is the row with a description column plus a quantity, price or amount column; every row under it
# with a description becomes an item (text-only rows continue the description above). An Excel work order form gives
# the whole order (supplier, order details, items). A scanned PDF has no text to read and is refused with a plain message.
_COLS = (('no', r'^(no|item|itemno|sn|sno|bil|line)$'), ('itemCode', r'^(itemcode|code|partno|partcode|stockcode|sku)'),
         ('description', r'^(item)?(description|desc|particular|detail|scope|specification|service|work)|^items?(details?)?$'),
         ('taxCode', r'^taxcode'), ('taskNo', r'^taskno'), ('projectNo', r'^(projno|projectno|project|proj)'),
         ('qty', r'^(qty|quantity|qnty|qtys|quan)'),
         ('unitPrice', r'^(unit(price|rate|cost)|rate|price|unitcost|priceunit|rateunit|ratemyr|ratem)'),
         ('uom', r'^(uom|unit|units|unitofmeasure|measure)$'),
         ('amount', r'^(amount|total|totalprice|amountrm|amountmyr|totalrm|totalamount|lineamount|nettamount|netamount|amt|extended)'))
_TOTAL = re.compile(r'^\s*(grand\s+|nett?\s+|sub\s*-?\s*)?total\b|^\s*total\s+(amount|payable|price)|^\s*(sst|gst|service\s+tax|sales\s+tax|tax|vat|discount|less|rounding|deposit)\b', re.I)
_STOP = re.compile(r'^\s*(terms?\s*(and|&)\s*conditions?|t\s*&\s*c\b|remarks?\b|notes?\s*:|bank\b|payment\s*terms?|validity|thank\s*you|prepared\s+by|yours\s+(faithfully|sincerely)|authori[sz]ed|signature|e\s*&\s*o\s*e)', re.I)
_ITEMNO = re.compile(r'^(\d{1,3}(\.\d{1,3}){0,2}[.)]?|\(\d{1,3}\))$')
_SECTION = re.compile(r'^\(?([A-Z]|[IVX]{1,4}|[a-z])[.)]?$')


def _key(v):
    return re.sub(r'[^a-z]', '', str(v or '').lower())


def _n(v):
    """'1,500.00' · 'RM 1,500.00' · '(200.00)' · '450/trip' → a number; anything else → None."""
    s = str(v or '').strip()
    if not s:
        return None
    s = re.sub(r'(?i)^(rm|myr|usd|sgd)\s*|\s*(rm|myr)$', '', s).replace(',', '').strip()
    neg = s.startswith('(') and s.endswith(')')
    s = re.sub(r'\s*/\s*[A-Za-z]+\.?$', '', s.strip('()').strip())
    if not re.fullmatch(r'-?\d+(\.\d+)?', s):
        return None
    x = float(s)
    return -x if neg else x


def _qty(v):
    """'3' → (3, '') · '2 nos' / '1 LOT' / '2.5 m3' → (2, 'NOS') …"""
    s = str(v or '').strip().replace(',', '')
    if not s:
        return None, ''
    x = _n(s)
    if x is not None:
        return x, ''
    m = re.fullmatch(r'(\d+(?:\.\d+)?)\s*([A-Za-z][A-Za-z0-9/.]{0,7})', s)
    return (float(m.group(1)), m.group(2).upper().rstrip('.')) if m else (None, '')


def _head(rows):
    """Where the item table starts: (row, columns, rows the header takes). A header may take two rows ('Unit' over 'Price')."""
    def match(row):
        cols = {}
        for c, v in enumerate(row):
            k = _key(v)
            if not k:
                continue
            for key, pat in _COLS:
                if key not in cols and re.search(pat, k):
                    cols[key] = c
                    break
        return cols
    ok = lambda cols: 'description' in cols and bool({'qty', 'unitPrice', 'amount'} & set(cols))
    for hr, row in enumerate(rows[:250]):
        row = [str(v).strip() if v is not None else '' for v in row]
        cols = match(row)
        nxt = [str(v).strip() if v is not None else '' for v in rows[hr + 1]] if hr + 1 < len(rows) else []
        if cols and nxt and any(nxt) and not any(_n(v) is not None or _ITEMNO.match(v) for v in nxt if v):
            w = max(len(row), len(nxt))
            two = match([(a + ' ' + b).strip() for a, b in zip(row + [''] * (w - len(row)), nxt + [''] * (w - len(nxt)))])
            if ok(two) and len(two) > len(cols):
                return hr, two, 2
        if ok(cols):
            return hr, cols, 1
        if 'description' not in cols and 'no' in cols and _key(row[cols['no']]) in ('item', 'items') and {'qty', 'unitPrice', 'amount'} & set(cols):
            cols['description'] = cols.pop('no')          # 'Item' is the description column here
            return hr, cols, 1
    return None


def _table_items(rows, geom=None):
    """rows of cell texts (and, for a PDF, where each row sits on the page) → {'items', 'subtotal', 'total'}.
    Section titles, sub-totals and taxes are left out; the terms after the total end the table. In a PDF the lines of
    one item are put back together by their spacing on the page (the numbers may sit on its first or middle line)."""
    h = _head(rows)
    if not h:
        return None
    hr, cols, hn = h
    cell = lambda r, k: (str(r[cols[k]]).strip() if k in cols and cols[k] < len(r) and r[cols[k]] is not None else '')
    recs = []
    for i, r in enumerate(rows):
        if i < hr + hn:
            continue
        r = [str(v).strip() if v is not None else '' for v in r]
        if not any(r):
            continue
        desc, no = cell(r, 'description'), cell(r, 'no')
        if not no and 'no' not in cols:                    # '1  Lorry 10T …' — the number printed in front of the text
            m = re.match(r'^(\d{1,3}(?:\.\d{1,3}){0,2}[.)]?|\(\d{1,3}\))\s+(\S.*)$', desc)
            if m:
                no, desc = m.group(1), m.group(2)
        if _key(desc) in ('description', 'descriptions', 'particulars', 'particular', 'details') or (no and _key(no) in ('no', 'item')):
            continue                                       # the header again, on the next page
        q, qu = _qty(cell(r, 'qty'))
        recs.append({'i': i, 'no': no, 'desc': desc, 'qty': q, 'qu': qu, 'uom': cell(r, 'uom'), 'price': _n(cell(r, 'unitPrice')),
                     'amt': _n(cell(r, 'amount')), 'text': ' '.join(v for v in r if v), 'first': next((v for v in r if v), ''),
                     'code': cell(r, 'itemCode'), 'tax': cell(r, 'taxCode'), 'task': cell(r, 'taskNo'), 'proj': cell(r, 'projectNo')})
    if geom and recs:                                      # a PDF: one item's lines sit closer together than two items
        gaps = []
        for a, b in zip(recs, recs[1:]):
            ga, gb = geom[a['i']], geom[b['i']]
            gaps.append(gb[1] - ga[2] if gb[0] == ga[0] else 999)
        small = sorted(g for g in gaps if 0 <= g < 999)
        lim = (small[len(small) // 4] * 1.6 + 1.5) if small else 0
        blocks, cur = [], None
        for k, r in enumerate(recs):
            num = r['qty'] is not None or r['price'] is not None or r['amt'] is not None
            special = bool(_TOTAL.match(r['desc'] or r['first']) or _STOP.match(r['first']) or (_SECTION.match(r['no'] or '') and not num))
            if cur is None or special or cur['special'] or (k and gaps[k - 1] > lim) or (r['no'] and cur['no']) or (num and cur['num']):
                cur = dict(r, lines=[r['desc']] if r['desc'] else [], num=num, special=special)
                blocks.append(cur)
                continue
            if r['desc']:
                cur['lines'].append(r['desc'])
            for f in ('no', 'qty', 'qu', 'uom', 'price', 'amt', 'code', 'tax', 'task', 'proj'):
                if cur.get(f) in (None, '') and r.get(f) not in (None, ''):
                    cur[f] = r[f]
            cur['num'] = cur['num'] or num
            cur['text'] += ' ' + r['text']
        for b in blocks:
            b['desc'] = '\n'.join(b['lines'])
        recs = blocks
    numbered = sum(1 for r in recs if _ITEMNO.match(r['no'] or '')) >= 2
    items, cur, pend, sub, total, after_total = [], None, [], None, None, False

    def last_num(r):
        for x in (r['amt'], r['price']):
            if x is not None:
                return x
        return next((_n(t) for t in reversed(r['text'].split()) if _n(t) is not None), None)
    for r in recs:
        lead = r['desc'] or r['first']
        if _TOTAL.match(lead) or (not r['desc'] and _TOTAL.match(r['text'])):
            v = last_num(r)
            if re.match(r'\s*sub', lead, re.I):
                sub = v if sub is None else sub
            elif re.match(r'\s*((grand|nett?)\s+)?total', lead, re.I):
                total = v
                after_total = True
            cur, pend = None, []
            continue
        if _STOP.match(r['first']) or _STOP.match(lead):
            break
        num = r['qty'] is not None or r['price'] is not None or r['amt'] is not None
        isno = bool(_ITEMNO.match(r['no'] or ''))
        if after_total and not (isno and num):
            break                                          # what follows the totals: terms, bank, signature
        if not num and (_SECTION.match(r['no'] or '') or (not r['no'] and r['desc'].endswith(':'))
                        or (not numbered and not pend and r['desc'].isupper() and len(r['desc']) < 60 and '\n' not in r['desc'])):
            cur, pend = None, []                          # a section title ('A  TRANSPORTATION')
            continue
        if numbered:
            if isno:
                cur = {'r': r, 'desc': r['desc']}
                items.append(cur)
            elif cur is not None:
                if r['desc']:
                    cur['desc'] = (cur['desc'] + '\n' + r['desc']).strip()
                for f in ('qty', 'qu', 'uom', 'price', 'amt'):
                    if cur['r'].get(f) in (None, '') and r.get(f) not in (None, ''):
                        cur['r'][f] = r[f]
            continue
        if num:
            d = r['desc']
            if not d and pend:
                d, pend = '\n'.join(pend), []
            elif pend and cur is not None:
                cur['desc'] = (cur['desc'] + '\n' + '\n'.join(pend)).strip()
                pend = []
            elif pend:
                d, pend = '\n'.join(pend + [d]), []
            if not d:
                continue
            cur = {'r': r, 'desc': d}
            items.append(cur)
        elif r['desc']:
            pend.append(r['desc'])
    if pend and cur is not None:
        cur['desc'] = (cur['desc'] + '\n' + '\n'.join(pend)).strip()
    out = []
    for it in items[:300]:
        r = it['r']
        qty, price, amt = r['qty'], r['price'], r['amt']
        if price is None and amt is not None:
            price = round(amt / qty, 4) if qty else amt
            qty = qty if qty else 1
        if qty is None and price is not None and amt is not None and price:
            q = amt / price
            qty = round(q, 4) if abs(q - round(q)) < 1e-6 else None
        if qty is None and price is not None:
            qty = 1
        check = bool(amt is not None and qty is not None and price is not None and abs(qty * price - amt) > max(0.02, abs(amt) * 0.005))
        desc = '\n'.join(re.sub(r'[ \t]+', ' ', x).strip() for x in it['desc'].split('\n') if x.strip())
        if not desc:
            continue
        out.append({'itemCode': r['code'][:40], 'description': desc[:2000], 'taxCode': r['tax'][:20], 'taskNo': r['task'][:20], 'projectNo': r['proj'][:30],
                    'uom': (r['uom'] or r['qu']).upper().strip('.')[:10], 'qty': qty, 'unitPrice': price,
                    'amount': amt if amt is not None else (_cents(qty * price) if qty is not None and price is not None else None),
                    'no': r['no'], 'check': check})
    return {'items': out, 'subtotal': sub, 'total': total}


def _pdf_rows(blob):
    """A PDF with text → rows of cells, by the positions of its words (the item table's header gives the columns)."""
    import packing_pdf
    try:
        doc = packing_pdf._open(blob)
    except ImportError:                                   # no PyMuPDF: read the words with pdfplumber instead
        doc = None
    if doc is not None:
        try:
            pages = [packing_pdf._lines(packing_pdf._page_words(p)) for p in doc]
        finally:
            try:
                doc.close()
            except Exception:
                pass
    else:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(blob)) as pdf:
            pages = [packing_pdf._lines([{'x0': float(w['x0']), 'y0': float(w['top']), 'x1': float(w['x1']), 'y1': float(w['bottom']), 't': str(w['text']).strip()}
                                         for w in (pg.extract_words(keep_blank_chars=False, use_text_flow=False) or []) if str(w['text']).strip()]) for pg in pdf.pages]
    if sum(len(ln['w']) for pg in pages for ln in pg) < 8:
        raise ValueError('This PDF is a scan (a picture) — there is no text to read. Upload the Excel, or type the items.')
    rows, bands, geom = [], None, []
    for pno, lines in enumerate(pages):
        for ln in lines:
            gap = 0.9 * max(1.0, sorted(w['y1'] - w['y0'] for w in ln['w'])[len(ln['w']) // 2])
            runs = _split_head(packing_pdf._runs(ln, gap))
            y0, y1 = min(w['y0'] for w in ln['w']), max(w['y1'] for w in ln['w'])
            geom.append((pno, y0, y1))
            if bands is None or any(_key(r['t']) in ('description', 'descriptions', 'particulars', 'particular', 'details') for r in runs):
                if any(re.search(_COLS[2][1], _key(r['t'])) for r in runs) and len(runs) >= 2:
                    bands = [((r['x0'] + r['x1']) / 2, r['x0'], r['x1']) for r in runs]
                    rows.append([r['t'] for r in runs])
                    continue
            if bands is None:
                rows.append([r['t'] for r in runs])
                continue
            row = [''] * len(bands)
            for r in runs:                                # each phrase goes to the column it overlaps most (or the nearest)
                best = max(range(len(bands)), key=lambda i: (min(r['x1'], bands[i][2] + 8) - max(r['x0'], bands[i][1] - 8), -abs((r['x0'] + r['x1']) / 2 - bands[i][0])))
                row[best] = (row[best] + ' ' + r['t']).strip()
            rows.append(row)
    return rows, geom


def _split_head(runs):
    """'Item Particulars' read as one phrase (the words sit close) → two header cells."""
    out = []
    for r in runs:
        ws = r['t'].split()
        if len(ws) >= 2 and re.fullmatch(_COLS[0][1], _key(ws[0])) and re.search(_COLS[2][1], _key(' '.join(ws[1:]))):
            cut = r['x0'] + (r['x1'] - r['x0']) * (len(ws[0]) + 0.5) / max(1, len(r['t']))
            out.append(dict(r, t=ws[0], x1=cut - 1))
            out.append(dict(r, t=' '.join(ws[1:]), x0=cut + 1))
        else:
            out.append(r)
    return out


def import_items(blob, name=''):
    """{'lines': [...], 'header': {...} (an Excel work order form only), 'kind': 'workorder' | 'table', 'count': n}"""
    low = (name or '').lower()
    geom = None
    if blob[:5] == b'%PDF-' or low.endswith('.pdf'):
        rows, geom = _pdf_rows(blob)
    elif blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' or blob.startswith(b'PK'):
        try:
            d = import_excel(blob, name)
            if d.get('draft', {}).get('lines'):
                ls = [l for l in d['draft']['lines'] if str(l.get('description') or '').strip()]
                return {'lines': ls, 'header': d['draft'].get('header') or {}, 'kind': 'workorder', 'count': len(ls)}
        except ValueError:
            pass
        rows = [[_txt(v) for v in r] for r in _grid(blob, name)]
    elif low.endswith('.csv') or low.endswith('.txt'):
        import csv
        text = blob.decode('utf-8-sig', errors='replace')
        rows = list(csv.reader(io.StringIO(text), delimiter='\t' if text.count('\t') > text.count(',') else ','))
    else:
        raise ValueError('Choose an Excel (.xls / .xlsx), CSV or PDF file')
    t = _table_items(rows, geom)
    if t is None:
        raise ValueError('No item table found — the file needs a Description column with a Qty, Price or Amount column')
    if not t['items']:
        raise ValueError('The item table is empty')
    return {'lines': t['items'], 'header': {}, 'kind': 'table', 'count': len(t['items']), 'subtotal': t['subtotal'], 'total': t['total']}


# ── 1C70 · where each work order has got to ─────────────────────────────────────────────────────────────────────────
# (The supplier's invoice is not part of it: it was taken off the work order on request in 1C66 — AI Verification and
# the Request's "Where this request is" show it.)
DELIVERED = ('Delivered', 'Closed')
STAGES = ('Draft', 'To sign', 'To deliver', 'On the road', 'Delivered', 'Cancelled')


def _day(v):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', str(v or ''))
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _since(v, today):
    d = _day(_my_day(v))      # 1D75: a kept time is UTC: what was made this morning before 8 was "1 day" old at once
    return max(0, (today - d).days) if d else None


def progress(orders, quotes=None, templates=None, deliveries=None, today=None):
    """Where each work order has got to — for the list, its overview and the work order itself: {woId: {...}}.
      job         the approved job it was made from: number, status, and that supplier's approved amount before SST
                  (the job's own totals, as on the worksheet) — diff = the work order's amount before SST minus it
                  (MYR only; None when it cannot be told)
      deliveries  the lorries planned or sent for it (Delivery log, by its WO number)
      stage       Draft · To sign · To deliver · On the road · Delivered · Cancelled; days = since the step it waits on began
                  (Delivered = every lorry planned for it has delivered)
      unsigned    on the road or delivered while the signed copy is not kept yet
    Read only; built from the summaries the pages already read (no job is opened)."""
    today = today or _today()
    qby = {q.get('id'): q for q in quotes or [] if isinstance(q, dict)}
    tby = {t.get('id'): t for t in templates or [] if isinstance(t, dict)}
    dby = {}
    for d in deliveries or []:
        k = _wo_key(d.get('woNo'))
        if k and d.get('status') != 'Cancelled':
            dby.setdefault(k, []).append(d)
    out = {}
    for o in orders or []:
        src = o.get('source') or {}
        cur = (o.get('currency') or 'MYR').upper()
        sub = float(o.get('subtotal') if o.get('subtotal') is not None else (o.get('total') or 0))
        job = None
        if src.get('kind') == 'quotation' and src.get('id'):
            q, t = qby.get(src['id']), tby.get(src['id'])
            sups = ((t or {}).get('totals') or {}).get('suppliers') or []
            sp = next((x for x in sups if isinstance(x, dict) and x.get('id') == src.get('supplierId')), None)
            net = sp.get('net') if sp and isinstance(sp.get('net'), (int, float)) else None
            job = {'id': src['id'], 'number': src.get('number') or (q or {}).get('quotationNumber') or '',
                   'status': (q or {}).get('status') or '', 'gone': q is None and t is None,
                   'supplier': (sp or {}).get('name') or '', 'net': net,
                   'diff': _cents(sub - net) if net is not None and cur == 'MYR' else None}
        dls = sorted(dby.get(_wo_key(o.get('woNo')), []), key=lambda d: str(d.get('date') or ''))
        dl = [{'id': d.get('id'), 'no': d.get('no') or '', 'status': d.get('status') or 'Planned', 'date': d.get('date') or '',
               'plate': d.get('plate') or '', 'pod': bool(d.get('pod')), 'photos': d.get('photos') or 0} for d in dls]
        status = o.get('status')
        if status == 'Cancelled':
            stage, since = 'Cancelled', None
        elif status == 'Draft':
            stage, since = 'Draft', _since(o.get('createdAt') or o.get('updatedAt'), today)
        elif dl and all(d['status'] in DELIVERED for d in dl):
            stage, since = 'Delivered', None
        elif dl:   # one lorry still out is "on the road", even when another has delivered; days = the earliest still out
            stage, since = 'On the road', _since(next(d['date'] for d in dl if d['status'] not in DELIVERED), today)
        elif o.get('signed'):
            stage, since = 'To deliver', _since(o.get('signedAt'), today)
        else:
            stage, since = 'To sign', _since(o.get('issuedAt'), today)
        out[o.get('id')] = {'stage': stage, 'days': since, 'job': job, 'deliveries': dl, 'signed': bool(o.get('signed')),
                            'unsigned': status == 'Issued' and not o.get('signed') and stage in ('On the road', 'Delivered')}
    return out


def _desc_key(v):
    return re.sub(r'\s+', ' ', str(v or '').split('\n')[0]).strip().lower()


def job_check(wo, doc):
    """What the work order says against what the manager approved in its job (the same supplier's lines, rates and
    quantities, its discount): {job, approved, amount, diff, lines: [{what: changed|added|missing, ...}]}. MYR, or the
    one currency the supplier quoted in. Read only."""
    import quotation_board
    src = wo.get('source') or {}
    sid = src.get('supplierId') or ''
    # 1D02: the work order of a fumigation / insurance supplier is checked against that service's own lines
    svc = next((g for g in service_suppliers(doc) if g['id'] == sid), None) if sid.startswith('svc:') else None
    sup = {'id': sid, 'name': svc['name']} if svc else next((x for x in doc.get('suppliers') or [] if isinstance(x, dict) and x.get('id') == sid), None)
    out = {'job': {'id': doc.get('id'), 'number': _clean(doc.get('quotationNumber'), 30), 'status': quotation_board.current_status(doc),
                   'supplier': _clean((sup or {}).get('name'), 160), 'chosen': bool(svc) or doc.get('selectedSupplierId') == sid},
           'lines': []}
    if not sup:
        out['note'] = 'The supplier of this work order is no longer in the job'
        return out
    lines, left = ([{**l, 'myr': l['rate'], 'currency': 'MYR'} for l in svc['lines']], svc['left']) if svc else quote_supplier_lines(doc, sid)
    cur = (wo.get('header') or {}).get('currency') or 'MYR'
    curs = {l['currency'] for l in lines}
    same_cur = len(curs) == 1 and next(iter(curs)) == cur
    if cur != 'MYR' and not same_cur:
        out['note'] = 'The work order is in %s and the job in another currency — not compared' % cur
        return out
    price = (lambda l: l['rate']) if same_cur else (lambda l: l['myr'])
    discount = max(0.0, _f(sup.get('discount'), 0.0) or 0.0)
    want = [{'description': l['description'], 'qty': l['qty'], 'uom': l['uom'], 'rate': round(price(l), 4), 'amount': _cents(l['qty'] * round(price(l), 4))} for l in lines]
    if discount:
        want.append({'description': 'Less discount', 'qty': 1, 'uom': 'LOT', 'rate': -_cents(discount), 'amount': -_cents(discount), 'discount': True})
    have = [dict(l) for l in wo.get('lines') or []]
    used = set()
    for w in want:
        k = _desc_key(w['description'])
        j = next((i for i, l in enumerate(have) if i not in used and (_desc_key(l.get('description')) == k or (w.get('discount') and _desc_key(l.get('description')).startswith('less discount')))), None)
        if j is None:
            out['lines'].append({'what': 'missing', 'description': w['description'].split('\n')[0], 'job': w})
            continue
        used.add(j)
        l = have[j]
        a = _cents(l.get('amount'))
        if abs(a - w['amount']) >= 0.005 or abs(float(l.get('qty') or 0) - w['qty']) > 1e-6 or (str(l.get('uom') or '').upper() != w['uom'] and not w.get('discount')):
            out['lines'].append({'what': 'changed', 'description': w['description'].split('\n')[0], 'job': w,
                                 'wo': {'qty': l.get('qty'), 'uom': l.get('uom') or '', 'rate': l.get('unitPrice'), 'amount': a, 'no': j + 1}})
    for i, l in enumerate(have):
        if i not in used and (l.get('amount') or 0):
            out['lines'].append({'what': 'added', 'description': str(l.get('description') or '').split('\n')[0][:160],
                                 'wo': {'qty': l.get('qty'), 'uom': l.get('uom') or '', 'rate': l.get('unitPrice'), 'amount': _cents(l.get('amount')), 'no': i + 1}})
    approved = _cents(_jsum(w['amount'] for w in want))
    amount = totals(wo)['subtotal']
    out.update({'currency': cur, 'approved': approved, 'amount': amount, 'diff': _cents(amount - approved), 'left': left[:12],
                'approvedLines': want[:MAX_LINES]})   # the page compares the lines as they are typed, before a save
    return out
