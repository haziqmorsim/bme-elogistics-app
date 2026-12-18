"""1C86 · a lorry trip already in the history is not counted again.

The Excel land register (Land to Land) already holds most lorry trips, often before the haulier's invoice arrives.
Journey adds the register rows and the invoice fees together, so a trip in both was counted twice.

* Invoice Intelligence: every trip line of a scanned invoice is looked up in the register. A line that is already
  there (same haulier, same amount, same invoice number — or the same date ±3 days with the same route or DO) is
  marked `alreadyInHistory` and is not imported. A line whose trip is there with a different amount is marked
  `possiblyInHistory` and is held back until someone decides.
* Journey: an invoice fee that is the same trip as a register row (same haulier, same invoice number, same amount)
  is shown but not added to the totals — the register row counts it once.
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
    """(kind, row, why) for a fee line: kind 'same' (already in the register), 'differs' (that trip, another amount) or ''."""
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
        do_hit = bool(fdos & dos(row.get('do_no')))
        ref_hit = same_ref(row.get('invoice_no'), invoice_ref)
        other_invoice = bool(compact(row.get('invoice_no'))) and not ref_hit      # the register has it under another invoice
        if net is not None and amount == net and (ref_hit or (near and (route or do_hit))) and not other_invoice:
            why = 'invoice %s' % row.get('invoice_no') if ref_hit else ('DO %s' % row.get('do_no') if do_hit else 'same route')
            return 'same', row, why
        # the same trip (route and date within a week, or its DO) with another amount: held for a person to decide
        close = when is not None and rdate is not None and abs((when - rdate).days) <= 7
        if best is None and net is not None and amount is not None and amount != net and ((route and close) or do_hit or (ref_hit and route)):
            best = ('differs', row, 'same %s, register says RM %.2f' % ('DO' if do_hit else 'route', amount))
        elif best is None and other_invoice and net is not None and amount == net and near and (route or do_hit):
            best = ('differs', row, 'same trip and amount, but the register has it under invoice %s — billed twice?' % row.get('invoice_no'))
    return best or ('', None, '')


def describe(row):
    o, d = _row_ends(row)
    return 'Excel land register · %s %s → %s · %s · RM %s%s' % (
        row.get('project_no') or 'no project', (row.get('origin') or o).strip(), (row.get('destination') or d).strip(),
        row.get('delivery_date') or 'no date', '%.2f' % money(row.get('invoice_rm') if row.get('invoice_rm') is not None else row.get('quote_rm') or 0),
        (' · invoice ' + row['invoice_no']) if row.get('invoice_no') else '')


def mark_scan(scan_result, rows):
    """Mark every trip line of a scan that is already in the land register. Returns how many lines were marked."""
    n = 0
    used = set()
    for doc in scan_result.get('invoices') or []:
        supplier = doc.get('supplierShort') or doc.get('supplier') or ''
        trip = None
        for f in doc.get('fees') or []:
            if f.get('tripDetails'):
                trip = f
            if not (f.get('tripDetails') or f.get('tripExtra')):
                continue
            if f.get('tripExtra'):
                # a charge under a trip is in the history only when its trip is, and the register row's amount has it in
                if trip is not None and trip.get('alreadyInHistory') and trip.get('_historyRow') is not None:
                    row = trip['_historyRow']
                    covered = money(row.get('invoice_rm'))
                    if covered is not None and money(f.get('netRM')) is not None and abs(covered - money(trip.get('netRM')) - money(f.get('netRM'))) < .01:
                        f['alreadyInHistory'] = trip['alreadyInHistory']
                        n += 1
                continue
            kind, row, why = match(f, supplier, doc.get('invoiceRef'), rows, used)
            if kind == 'same':
                used.add(row.get('row_key') or id(row))
                f['alreadyInHistory'] = describe(row) + ' (' + why + ')'
                f['_historyRow'] = row
                f.setdefault('warnings', []).append('Already in the history (%s) — not imported again.' % describe(row))
                n += 1
            elif kind == 'differs':
                f['possiblyInHistory'] = describe(row) + ' (' + why + ')'
                f.setdefault('warnings', []).append('This trip may already be in the history with another amount: %s. Decide before importing.' % describe(row))
                n += 1
    for doc in scan_result.get('invoices') or []:
        for f in doc.get('fees') or []:
            f.pop('_historyRow', None)
    return n


def count_once(records):
    """Journey: an invoice fee that is the same trip as an Excel register row (same haulier, invoice number and amount)
    is kept but not added to the totals again. Returns how many fees were set aside."""
    excel = [r for r in records if r.get('isExcelSource') or str(r.get('originalStage') or '').startswith('Excel')]
    index = {}
    for r in excel:
        key = (compact(r.get('invoiceRef')), money(r.get('netRM')))
        if key[0] and key[1] is not None:
            index.setdefault(key, []).append(r)
    n = 0
    for r in records:
        if r in excel or r.get('excludeOperationalCost'):
            continue
        key = (compact(r.get('invoiceRef')), money(r.get('netRM')))
        for x in index.get(key, []):
            if x.get('_countedOnce') or not same_supplier(x.get('supplier'), r.get('supplier') or r.get('supplierFull')):
                continue
            x['_countedOnce'] = True
            r['excludeOperationalCost'] = True
            r['countedInHistory'] = 'Already counted in the Excel land register (%s) — not added again' % (x.get('sourcePages') or x.get('source') or 'row')
            n += 1
            break
    for x in excel:
        x.pop('_countedOnce', None)
    return n
