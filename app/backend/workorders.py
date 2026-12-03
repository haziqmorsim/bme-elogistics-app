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
import io
import json
import re
import uuid

import audit_actor
import db_backend as db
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
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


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


def _conn():
    c = db.connect(DB, timeout=15)
    c.execute(TABLE)
    c.execute(SETTINGS)
    return c


# ── settings: letterhead and the standard terms ──────────────────────────────────────────────────────────────────
def get_settings():
    with _conn() as c:
        rows = c.execute('SELECT key, value FROM bm_work_order_settings').fetchall()
    out = {'letterhead': {'company': '', 'lines': []}, 'terms': '', 'footerNote': 'Please state our PO No., WO No. & Project No. in your DO & Invoice',
           'itemCode': '', 'supplierAcceptance': True}
    for k, v in rows:
        try:
            out[k] = json.loads(v)
        except ValueError:
            pass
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


def next_number(today=None):
    """WO{yy}-{nnnn}: one more than the highest number of this year in BoilerMech."""
    yy = (today or datetime.date.today()).strftime('%y')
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
        amount = round((qty if qty is not None else 0) * (price if price is not None else 0), 2) if (qty is not None and price is not None) else _num(x.get('amount'))
        out.append({'id': _clean(x.get('id'), 40) or str(uuid.uuid4()), 'itemCode': _clean(x.get('itemCode'), 40), 'description': desc,
                    'taxCode': _clean(x.get('taxCode'), 20), 'taskNo': _clean(x.get('taskNo'), 40), 'projectNo': _clean(x.get('projectNo'), 40).upper(),
                    'uom': _clean(x.get('uom'), 20).upper(), 'qty': qty, 'unitPrice': price, 'amount': amount})
    return out


def totals(wo):
    lines = wo.get('lines') or []
    sub = round(sum(l.get('amount') or 0 for l in lines), 2)
    qty = sum(l.get('qty') or 0 for l in lines)
    sst_mode = wo.get('sstMode') or 'none'
    if sst_mode == 'percent':
        sst = round(sub * float(wo.get('sstPercent') or 0) / 100, 2)
    elif sst_mode == 'amount':
        sst = round(float(wo.get('sstAmount') or 0), 2)
    else:
        sst = 0.0
    return {'items': len(lines), 'qty': round(qty, 4), 'subtotal': sub, 'sst': sst, 'total': round(sub + sst, 2)}


def _normalise(data, old=None):
    if not isinstance(data, dict):
        raise ValueError('Invalid work order')
    wo = dict(old or {})
    head = data.get('header') if isinstance(data.get('header'), dict) else {}
    h = {}
    for k, n in HEADER_FIELDS.items():
        h[k] = _clean(head.get(k), n, lines=k in ('address', 'shipAddress'))
    h['poDate'] = _date(head.get('poDate')) or datetime.date.today().isoformat()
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
    wo['terms'] = _clean(data.get('terms'), 12000, lines=True)
    mode = data.get('sstMode') if data.get('sstMode') in ('none', 'percent', 'amount') else 'none'
    wo['sstMode'] = mode
    wo['sstPercent'] = _num(data.get('sstPercent')) or 0
    wo['sstAmount'] = _num(data.get('sstAmount')) or 0
    wo['supplierAcceptance'] = bool(data.get('supplierAcceptance', True))
    wo['totals'] = totals(wo)
    return wo


# ── store ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _summary(p):
    t = p.get('totals') or totals(p)
    return {'id': p['id'], 'woNo': p.get('woNo'), 'revision': p.get('revision', 0), 'status': p.get('status'),
            'supplier': (p.get('header') or {}).get('supplier'), 'vendorNo': (p.get('header') or {}).get('vendorNo'),
            'poDate': (p.get('header') or {}).get('poDate'), 'requestor': (p.get('header') or {}).get('requestor'),
            'projects': sorted({l.get('projectNo') for l in p.get('lines') or [] if l.get('projectNo')}),
            'items': t['items'], 'total': t['total'], 'currency': (p.get('header') or {}).get('currency') or 'MYR',
            'issuedAt': p.get('issuedAt'), 'updatedAt': p.get('updatedAt'), 'updatedBy': p.get('updatedBy'),
            'firstLine': ((p.get('lines') or [{}])[0].get('description') or '').split('\n')[0][:90]}


def list_orders():
    with _conn() as c:
        rows = c.execute('SELECT payload FROM bm_work_orders ORDER BY updated_at DESC').fetchall()
    return [_summary(json.loads(r[0])) for r in rows]


def get(wo_id):
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (wo_id,)).fetchone()
    if not row:
        raise KeyError('Work order not found')
    return json.loads(row[0])


def _unique(c, wo_id, no):
    for oid, other in c.execute('SELECT id, wo_no FROM bm_work_orders').fetchall():
        if oid != wo_id and _wo_key(other) == _wo_key(no):
            raise Conflict('Work order %s already exists — use another number' % no)


def save(data, actor):
    wo_id = _clean((data or {}).get('id'), 40) or str(uuid.uuid4())
    if not re.fullmatch(r'[0-9a-fA-F-]{36}', wo_id):
        raise ValueError('Invalid work order id')
    now = _now()
    who = audit_actor.actor_name(actor)
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (wo_id,)).fetchone()
        old = json.loads(row[0]) if row else None
        if old and old.get('status') != 'Draft':
            raise Conflict('This work order is %s — press Revise to change it' % old.get('status', '').lower())
        if old and data.get('updatedAt') and old.get('updatedAt') and data['updatedAt'] != old['updatedAt']:
            raise Conflict('Someone else saved this work order a moment ago — open it again')
        wo = _normalise(data, old)
        _unique(c, wo_id, wo['woNo'])
        wo.update({'id': wo_id, 'status': 'Draft', 'updatedAt': now, 'updatedBy': who})
        if not row:
            # 1C39: a work order imported from Excel keeps the revision printed on it (a new one starts at 0)
            try:
                rev = int(float(data.get('revision') or 0))
            except (TypeError, ValueError):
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
                              detail={'woNo': wo['woNo'], 'total': wo['totals']['total']})
        c.commit()
    return wo


def _transition(wo_id, actor, fn, action):
    now = _now()
    who = audit_actor.actor_name(actor)
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (wo_id,)).fetchone()
        if not row:
            raise KeyError('Work order not found')
        old = json.loads(row[0])
        wo = fn(dict(old), now, who)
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


def revise(wo_id, reason, actor):
    reason = _clean(reason, 300)
    if len(reason) < 5:
        raise ValueError('Write what changes in this revision (e.g. “Add payment term”)')

    def go(wo, now, who):
        if wo.get('status') != 'Issued':
            raise Conflict('Only an issued work order is revised')
        keep = {k: wo.get(k) for k in ('woNo', 'revision', 'header', 'lines', 'headNote', 'notes', 'terms', 'sstMode', 'sstPercent',
                                       'sstAmount', 'totals', 'issuedAt', 'issuedBy')}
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


def delete(wo_id, actor):
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_work_orders WHERE id=?', (wo_id,)).fetchone()
        if not row:
            raise KeyError('Work order not found')
        wo = json.loads(row[0])
        if wo.get('status') != 'Draft' or wo.get('revision') or wo.get('issuedAt') or wo.get('revisions'):
            raise Conflict('Only a draft that was never issued can be deleted — cancel it instead')
        c.execute('DELETE FROM bm_work_orders WHERE id=?', (wo_id,))
        audit_actor.log_event(c, 'work_order', wo_id, 'DELETE', actor, before=wo, detail={'woNo': wo.get('woNo')})
        c.commit()
    return {'ok': True}


def vendors():
    """The suppliers of earlier work orders (newest details first) — the form fills itself when one is chosen."""
    seen = {}
    with _conn() as c:
        rows = c.execute('SELECT payload FROM bm_work_orders ORDER BY updated_at DESC').fetchall()
    for (p,) in rows:
        h = (json.loads(p).get('header') or {})
        key = re.sub(r'[^A-Z0-9]', '', (h.get('supplier') or '').upper())
        if key and key not in seen:
            seen[key] = {k: h.get(k, '') for k in ('vendorNo', 'supplier', 'address', 'gstRegNo', 'attn', 'tel', 'fax', 'paymentTerms', 'currency')}
    return sorted(seen.values(), key=lambda v: v['supplier'].lower())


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
