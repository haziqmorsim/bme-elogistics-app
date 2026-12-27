"""1D19 · Quote Data › Fixed Prices › Import from Excel: a price list (the file "Export to Excel" makes, or a sheet of one's
own with a heading row that names at least the price and what it is for) read into rows to check. Each row says whether it
is new, changes a price that is here, is here already, or cannot be used and why. Nothing is saved here: the page shows
the rows, and fixed_prices.save_many() saves the ones that were left ticked."""
import csv
import datetime
import io
import re

import fixed_prices as fp

MAX_BYTES = 6 * 1024 * 1024
MAX_ROWS = 500
HEADS = {
    'kind': ('service', 'service type', 'type of service', 'category', 'kind', 'type'),
    'name': ('what is charged', 'description', 'descriptions', 'item', 'items', 'charge', 'charges', 'fee', 'fees', 'fee name', 'particular', 'particulars', 'details', 'name'),
    'supplier': ('supplier', 'supplier name', 'vendor', 'vendor name', 'company', 'company name', 'forwarder', 'provider'),
    'rate': ('price', 'price rm', 'price myr', 'rate', 'rate rm', 'rate myr', 'unit price', 'unit price rm', 'unit rate', 'fixed price', 'amount', 'amount rm', 'cost', 'rm', 'myr'),
    'unit': ('per', 'unit', 'units', 'uom', 'per unit', 'unit of measure', 'charge unit', 'basis', 'charged per'),
    'validUntil': ('valid until', 'valid till', 'valid to', 'validity', 'expiry', 'expiry date', 'end date', 'until'),
    'note': ('note', 'notes', 'remark', 'remarks', 'comment', 'comments')}
_HEAD = {w: k for k, ws in HEADS.items() for w in ws}
# a fee of a forwarder's own quotation, when the file has no service column (the page lets it be changed before saving)
_FORWARDER = re.compile(r'\b(edi|seal|document(s|ation)?|b/?l|bill of lading|telex|handling|thc|terminal|customs|clearance|forwarding|delivery order|d/?o|lift|agency|processing|permit|declaration)\b', re.I)
_MONTH = {m: i + 1 for i, m in enumerate(('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'))}


def _text(v):
    if v is None:
        return ''
    if isinstance(v, bool):
        return ''
    if isinstance(v, float):
        return repr(round(v, 6)).rstrip('0').rstrip('.') if abs(v) < 1e15 else ''
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.isoformat()[:10]
    return ' '.join(str(v).split())


def _sheets(blob, name):
    """[(sheet, rows)] — .xlsx, .xls or .csv; a merged cell gives its value to every row it covers."""
    low = str(name or '').lower()
    if blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        import ole_files
        return [(n, rows) for n, visible, rows in ole_files.read_xls(blob, max_cols=40) if visible and rows]
    if blob[:2] == b'PK':
        import warnings
        import openpyxl
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            wb = openpyxl.load_workbook(io.BytesIO(blob), data_only=True)
        out = []
        for ws in wb.worksheets:
            if ws.sheet_state != 'visible':
                continue
            rows = [list(r) for r in ws.iter_rows(max_row=min(ws.max_row or 1, 3000), max_col=min(ws.max_column or 1, 40), values_only=True)]
            for m in ws.merged_cells.ranges:
                if m.min_col == m.max_col and m.min_row <= len(rows) and m.min_col <= len(rows[0]):   # one name written once for several rows
                    for r in range(m.min_row, min(m.max_row, len(rows))):
                        rows[r][m.min_col - 1] = rows[m.min_row - 1][m.min_col - 1]
            out.append((ws.title, rows))
        return out
    if low.endswith(('.csv', '.txt', '.tsv')) and b'\x00' not in blob[:4000]:
        try:
            txt = blob.decode('utf-8-sig')
        except UnicodeDecodeError:
            txt = blob.decode('cp1252', 'replace')
        head = txt[:4000]
        delim = max('\t;,', key=head.count)
        return [('', [r for r in csv.reader(io.StringIO(txt), delimiter=delim)][:3000])]
    raise fp.PriceError('Choose an Excel file (.xlsx or .xls) or a CSV file')


def _size(v):
    """1D22 · "20ft (RM)", "40'HC", "LCL / CBM" heading a column of prices: the unit of the prices under it, else ''."""
    t = re.sub(r'\((?:rm|myr)\)|\b(?:rm|myr|price|rate|per|each)\b', ' ', _text(v), flags=re.I)
    t = re.sub(r'\blcl\b\W*(?=\S)|^\W*lcl\W*$', lambda m: 'CBM' if re.fullmatch(r'\W*lcl\W*', m.group(0), re.I) and m.end() == len(t) else '', t, flags=re.I).strip(' /:-')
    u = fp.unit_of(t) if t else ''
    return u if re.fullmatch(r'(?:20|40|45)(?:FT|HC|OT|FR|RF)', u) and re.search(r"ft|'|’|gp|hc|hq|ot|fr|rf|cont|cube|top|rack|reefer|feet|foot", t, re.I) or u in ('CBM', 'RT', 'B/L', 'CASE', 'SHIPMENT', 'SET') else ''


def _heading(rows):
    """(row index, {field: column}, {column: unit}) of the heading row, or None. The last one: a price list with a column for each
    container size ("20ft | 40ft | 40HC | CBM"), each a price of its own."""
    for i, r in enumerate(rows[:40]):
        cols, sizes = {}, {}
        for j, v in enumerate(r):
            k = _HEAD.get(re.sub(r'[^a-z0-9]+', ' ', _text(v).lower()).strip())
            if k and k not in cols:
                cols[k] = j
            elif not k and _size(v) and _size(v) not in sizes.values():
                sizes[j] = _size(v)
        if not any(re.match(r'\d\d', u) for u in sizes.values()):
            sizes = {}
        if ('rate' in cols or sizes) and ('name' in cols or 'supplier' in cols) and len(cols) + len(sizes) >= 2:
            return i, cols, sizes
    return None


def _kind(said, name):
    t = said.strip().lower()
    for k in fp.KINDS:
        if t == k.lower():
            return k
    if re.search(r'fumigat', t or name.lower()):
        return 'Fumigation'
    if re.search(r'insuran', t or name.lower()):
        return 'Insurance'
    return 'Forwarder fee' if 'forwarder' in t or not t and _FORWARDER.search(name) else 'Other service'


def _until(v):
    """An ISO date, '' for no end date; words that are no date come back as they are (clean_price refuses them)."""
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.isoformat()[:10]
    t = _text(v)
    if not t or re.fullmatch(r'(no end date|no expiry|open|nil|none|n/?a|-+|—|–|ended .*)', t, re.I):
        return ''
    m = re.fullmatch(r'(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T].*)?', t)
    if m:
        y, mo, d = m.groups()
    else:
        m = re.fullmatch(r'(\d{1,2})[-/. ](\d{1,2}|[A-Za-z]{3,9})\.?[-/., ]+(\d{4}|\d{2})', t)   # day first, as everywhere in the app
        if not m:
            return t
        d, mo, y = m.groups()
        mo = _MONTH.get(mo[:3].lower(), 0) if mo.isalpha() else mo
        y = '20' + y if len(y) == 2 else y
    try:
        return datetime.date(int(y), int(mo), int(d)).isoformat()
    except ValueError:
        return t


def _price(rate, unit, name):
    """The price and what it is per: "RM 300 / case" in one cell, or "Fumigation per case" when no column says it."""
    if isinstance(rate, (int, float)) and not isinstance(rate, bool):
        r = _text(float(rate))
    else:
        r = _text(rate)
        m = re.fullmatch(r'((?:RM|MYR)?\s*[\d,]+(?:\.\d+)?)\s*(?:/|per)\s*(.{1,30})', r, re.I)
        if m:
            r, unit = m.group(1), unit or m.group(2)
    if not unit:
        m = re.search(r'\bper\s+((?:20|40|45)\s*(?:ft|\')?\s*(?:gp|hc|hq)?\s*(?:container)?|[a-z/]{2,12})\s*\)?$', name, re.I)
        unit = m.group(1) if m else ''
    return r, unit


def read(blob, name=''):
    if not blob or len(blob) > MAX_BYTES:
        raise fp.PriceError('The file must be under %d MB' % (MAX_BYTES // 1048576))
    try:
        sheets = _sheets(blob, name)
    except fp.PriceError:
        raise
    except Exception:  # noqa: BLE001 — not a workbook that can be opened (damaged, or locked with a password)
        raise fp.PriceError('This file could not be opened. Save it again as .xlsx without a password, then import it') from None
    have = {fp._same(x): x for x in fp.list_prices()}
    out, seen, used, more = [], {}, [], 0
    for title, rows in sheets:
        head = _heading(rows)
        if not head:
            continue
        top, cols, sizes = head
        used.append(title)
        for i in range(top + 1, len(rows)):
            r = rows[i]
            get = lambda k: r[cols[k]] if k in cols and cols[k] < len(r) else None   # noqa: E731
            words = {k: _text(get(k)) for k in HEADS}
            many = [(r[j], u) for j, u in sizes.items() if j < len(r) and _text(r[j]) and not re.fullmatch(r'[-–—]+|n/?a|nil', _text(r[j]), re.I)]
            if not words['rate'] and not many and not (words['name'] and words['supplier']):
                continue                                # an empty row, a title between two groups or a note under the table
            if _HEAD.get(re.sub(r'[^a-z0-9]+', ' ', words['rate'].lower()).strip()) == 'rate':
                continue                                # the heading again, on the next printed page
            if len(out) >= MAX_ROWS:
                more += 1
                continue
            for value, per in ([(get('rate'), words['unit'])] if words['rate'] or not many else []) + many:      # 1D22: a price under each size
                rate, unit = _price(value, per, words['name'])
                q = {'kind': _kind(words['kind'], words['name']), 'name': words['name'][:160], 'supplier': words['supplier'][:80], 'rate': rate[:20], 'unit': unit[:40],
                     'validUntil': _until(get('validUntil'))[:20], 'note': words['note'][:300]}
                out.append(check(q, have, seen, i + 1, title, guessed=not words['kind'], dated='validUntil' in cols))
    if not used:
        raise fp.PriceError('No price list was found. The heading row needs at least a price and a description or a supplier, for example: '
                            'Service, What is charged, Supplier, Price (RM), Per, Valid until')
    if not out:
        raise fp.PriceError('The file has the headings but no price under them')
    return {'rows': out, 'more': more, 'counts': {k: sum(1 for x in out if x['state'] == k) for k in ('new', 'change', 'same', 'bad')}}


def check(q, have, seen, row, sheet='', guessed=False, dated=True):
    """One row against the list: {'row', 'state': new | change | same | bad, 'why', 'price', 'id', 'stamp', 'was'}."""
    x = {'row': row, 'sheet': sheet, 'state': 'bad', 'why': '', 'price': q, 'id': '', 'stamp': '', 'was': None}
    try:
        rec = fp.clean_price(q)
    except fp.PriceError as exc:
        x['why'] = str(exc)
        return x
    x['price'], key = rec, fp._same(rec)
    if guessed and key not in have:                     # the file does not say the service: the price that is here says it
        key = next((k for k in ((kind,) + key[1:] for kind in fp.KINDS) if k in have), key)
        rec['kind'] = key[0]
    if key in seen:
        x['why'] = 'The same as row %d' % seen[key]
        return x
    seen[key] = row
    old = have.get(key)
    if not old:
        x['state'] = 'new'
        return x
    for k in ('name', 'supplier'):                      # 1D22: "Fumigation" under 40ft is "Fumigation, 40ft container" here: its name stays
        if fp.letters(rec[k]) != fp.letters(old.get(k)):
            rec[k] = old.get(k)
    x.update(id=old['id'], stamp=old['updatedAt'], was={k: old.get(k) for k in ('rate', 'validUntil', 'note')})
    # a file without the column (or with an empty note) does not empty what is here
    rec['note'] = rec['note'] or str(old.get('note') or '')
    if not dated:
        rec['validUntil'] = str(old.get('validUntil') or '')
    x['state'] = 'same' if (round(float(old.get('rate') or 0), 4), str(old.get('validUntil') or ''), str(old.get('note') or '')) == (rec['rate'], rec['validUntil'], rec['note']) else 'change'
    return x
