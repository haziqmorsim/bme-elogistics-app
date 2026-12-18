"""1C86 · a lorry trip is counted once, from its invoice.

The Excel land register (Land to Land) already holds most lorry trips, often before the haulier's invoice arrives, and
Journey added the register rows and the invoice fees together — a trip in both was counted twice. The invoice is what
was actually billed, so it is the one that counts:

* Invoice Intelligence finds the register row of each trip line (same haulier; same invoice number and amount, or the
  date ±3 days with the same route or DO; or the same trip with another amount) and links the line to it.
* Journey leaves out a register row that an invoice line replaces, and — for invoices imported before this link —
  a register row with the same haulier, invoice number and amount as an invoice line. The invoice line takes the
  register row's project when its own "project" is not one (a DO number was saved there by older imports).
"""
import re
from datetime import date

FACTORY_WORDS = {'SUBANG', 'JAYA', 'BOILERMECH', 'KG', 'BARU', 'KAMPUNG', 'TAMAN', 'PERINDUSTRIAN'}
NOISE = {'SDN', 'BHD', 'TO', 'FROM', 'THE', 'AND', 'OF', 'JALAN', 'JLN', 'LOT', 'NO', 'PORT', 'PELABUHAN', 'NEGERI', 'STATE',
         'PAHANG', 'PERAK', 'JOHOR', 'SELANGOR', 'KEDAH', 'KELANTAN', 'TERENGGANU', 'MELAKA', 'SEMBILAN', 'SABAH', 'SARAWAK', 'PERLIS', 'PINANG', 'PENANG'}


def compact(text):
    return re.sub(r'[^A-Z0-9]', '', str(text or '').upper())


def same_supplier(a, b):
    a, b = compact(a), compact(b)
    if len(a) < 3 or len(b) < 3:
        return False
    return a.startswith(b[:max(3, min(len(b), 6))]) or b.startswith(a[:max(3, min(len(a), 6))])


def same_ref(a, b):
    a, b = compact(a), compact(b)
    return bool(a) and a == b


def money(v):
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return None


def iso(text):
    s = str(text or '').strip()
    m = re.match(r'^(\d{4})-(\d{1,2})-(\d{1,2})', s)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r'^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})$', s)
        if not m:
            return None
        d, mo, y = map(int, m.groups())
        y += 2000 if y < 100 else 0
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def words(text):
    return {w for w in re.findall(r'[A-Z]{3,}', str(text or '').upper()) if w not in NOISE}


def place_words(text):
    return words(text) - FACTORY_WORDS


def is_factory(text):
    return bool(re.search(r'\b(?:SUBANG|BOILERM)', str(text or ''), re.I))


def same_end(a, b):
    """Two ends of a trip name the same place: both the factory, or a shared place word (MUADZAM, KAMUNTING …)."""
    if is_factory(a) and is_factory(b):
        return True
    return bool(place_words(a) & place_words(b))


def dos(text):
    """DO numbers only — "RETURN NOTE" or "GOOD RETURN VOUCHER" written in the DO box is not a number to match on."""
    return {c for c in (compact(x) for x in re.split(r'[,&;]|\s{2,}', str(text or ''))) if len(c) >= 5 and sum(ch.isdigit() for ch in c) >= 4}


def _row_ends(row):
    o = ' '.join(str(row.get(k) or '') for k in ('origin_company', 'origin'))
    d = ' '.join(str(row.get(k) or '') for k in ('destination_company', 'destination'))
    return o, d


def match(fee, supplier, invoice_ref, rows, used=None):
    """(kind, row, why): 'same' (the register row of this trip), 'differs' (that trip with another amount) or ''.
    A row the register keeps under another invoice number is never this line."""
    used = used if used is not None else set()
    net = money(fee.get('netRM'))
    when = iso(fee.get('serviceDate'))
    fo, fd = fee.get('origin') or '', fee.get('dest') or ''
    fdos = dos(fee.get('deliveryOrderRefs'))
    best = None
    for row in rows:
        key = row.get('row_key') or id(row)
        if key in used or not same_supplier(row.get('supplier'), supplier):
            continue
        amount = money(row.get('invoice_rm'))
        if amount is None:
            amount = money(row.get('quote_rm'))
        ro, rd = _row_ends(row)
        rdate = iso(row.get('delivery_date'))
        near = when is not None and rdate is not None and abs((when - rdate).days) <= 3
        route = bool(fo and fd) and same_end(fo, ro) and same_end(fd, rd)
        # the register often names the state, the invoice the town ("PERAK" / "Kamunting"): one end is enough when the
        # haulier, the amount (to the sen) and the date (±3 days) agree
        partial = bool(fo and same_end(fo, ro)) or bool(fd and same_end(fd, rd))
        do_hit = bool(fdos & dos(row.get('do_no')))
        ref_hit = same_ref(row.get('invoice_no'), invoice_ref)
        other_invoice = bool(compact(row.get('invoice_no'))) and not ref_hit      # the register has it under another invoice
        if net is not None and amount == net and (ref_hit or (near and (route or do_hit or partial))) and not other_invoice:
            why = 'invoice %s' % row.get('invoice_no') if ref_hit else ('DO %s' % row.get('do_no') if do_hit else ('same route' if route else 'same start or end, amount and date'))
            return 'same', row, why
        # the same trip (route and date within a week, or its DO) with another amount: held for a person to decide
        close = when is not None and rdate is not None and abs((when - rdate).days) <= 7
        # another amount, but still one trip's worth: a register row of RM 5,700 for three lorries is not this RM 1,900 trip
        one_trip = net is not None and amount is not None and net > 0 and 0.6 <= amount / net <= 1.4
        if best is None and not other_invoice and one_trip and amount != net and ((route and close) or do_hit or (ref_hit and route)):
            best = ('differs', row, 'same %s, register says RM %.2f' % ('DO' if do_hit else 'route', amount))

    return best or ('', None, '')


def describe(row):
    o, d = _row_ends(row)
    return 'Excel land register · %s %s → %s · %s · RM %s%s' % (
        row.get('project_no') or 'no project', (row.get('origin') or o).strip(), (row.get('destination') or d).strip(),
        row.get('delivery_date') or 'no date', '%.2f' % money(row.get('invoice_rm') if row.get('invoice_rm') is not None else row.get('quote_rm') or 0),
        (' · invoice ' + row['invoice_no']) if row.get('invoice_no') else '')


def excel_id(row):
    import hashlib
    return 10_000_000 + int(hashlib.sha256((str(row.get('source_sheet')) + ':' + str(row.get('row_key'))).encode()).hexdigest()[:11], 16)


def mark_scan(scan_result, rows):
    """Link every trip line of a scan to the register row of the same trip (the invoice will count, not the row)."""
    n = 0
    used = set()
    for doc in scan_result.get('invoices') or []:
        supplier = doc.get('supplierShort') or doc.get('supplier') or ''
        trip = None
        for f in doc.get('fees') or []:
            probe = f
            if f.get('tripDetails'):
                trip = f
            elif f.get('tripExtra') and trip is not None:
                # a charge under a trip (pickup point, waiting): the register keeps it as a row of its own with the same
                # amount — from the pickup place, or to the trip's destination
                pick = re.search(r'pick\s*-?\s*up(?:\s+point)?\s*[:(]?\s*([^()·]+?)\s*\)?(?:\s*\(trip|\s*$|·)', str(f.get('description') or ''), re.I)
                probe = dict(f, origin=(pick.group(1) if pick else trip.get('origin')), dest=trip.get('dest'), deliveryOrderRefs='')
            else:
                continue
            kind, row, why = match(probe, supplier, doc.get('invoiceRef'), rows, used)
            if f.get('tripExtra') and kind != 'same':
                continue
            if not kind or not row.get('row_key') or not row.get('source_sheet'):
                continue
            used.add(row.get('row_key'))
            f['excelRowId'] = excel_id(row)
            f['excelRowNote'] = describe(row) + ' (' + why + ')'
            f['excelRowSame'] = kind == 'same'
            n += 1
    return n


PROJECT = re.compile(r'^(?:PB|MP|ST|PT|P|T)[O0]?\d{3,5}[A-Z]?(?:-\w+)?$', re.I)


def count_once(records):
    """Journey: drop the Excel register rows that an invoice line replaces. Returns the rows left out."""
    excel = [r for r in records if r.get('isExcelSource')]
    if not excel:
        return []
    by_id = {r.get('id'): r for r in excel}
    gone = {}
    invoices = [r for r in records if not r.get('isExcelSource') and not r.get('_archived')]
    for r in invoices:                                   # linked when the invoice was imported
        x = by_id.get(r.get('replacesExcelId'))
        if x is not None:
            gone[id(x)] = (x, r)
    index = {}
    for x in excel:
        key = (compact(x.get('invoiceRef')), money(x.get('netRM')))
        if key[0] and key[1] is not None and id(x) not in gone:
            index.setdefault(key, []).append(x)
    taken = {id(v[1]) for v in gone.values()}
    for r in invoices:                                   # imported before the link: same haulier, invoice no. and amount
        if id(r) in taken:
            continue
        for x in index.get((compact(r.get('invoiceRef')), money(r.get('netRM'))), []):
            if id(x) in gone or not same_supplier(x.get('supplier'), r.get('supplier') or r.get('supplierFull')):
                continue
            gone[id(x)] = (x, r)
            break
    for x, r in gone.values():
        own = str(r.get('shipment') or '').strip()
        if not PROJECT.match(own) and PROJECT.match(str(x.get('shipment') or '')):
            r['projectFromExcel'] = own
            r['shipment'] = r['projectNo'] = x['shipment']
        r['countedInHistory'] = 'This trip is also a row of the Excel land register (%s, RM %s) — Journey counts this invoice line, not that row' % (
            x.get('sourcePages') or x.get('source') or 'row', '%.2f' % (money(x.get('netRM')) or 0))
    out = [x for x, _ in gone.values()]
    keep = [r for r in records if not any(r is x for x in out)]
    records[:] = keep
    return out
