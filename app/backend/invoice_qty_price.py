"""1C28: quantity and unit price of a scanned invoice line, checked against its own printed amount.

OCR often reads the amount right but slips on the small figures beside it: "1.0L0UNIT", "1, 000UNIT", "L.O00UNIT",
"12 /untT", "30,00", or takes the exchange rate "1.0000" for the quantity. The line amount (NET) is the figure the
scanner proves against the invoice totals, so it is trusted here; quantity × unit price must give it.

For every line whose quantity × unit price is not its amount — or that only "adds up" as 1 × the amount while the line
itself prints a separate unit price — the printed figures on the line are searched for the pair that multiplies to the
amount. A pair is used only when it is the single best explanation; the line then says what was changed. Lines in a
foreign currency (an exchange rate is involved) are left alone."""
import re

_UNITISH = r'(?:/?\s*(?:UNIT|UN1T|UNlT|UNTT|UNT|UNI|W\s*/?\s*M|WIM|CBM|M3|TON|TONS|SET|TRIP|BL|CNTR|CTNR|PCS|KG|LOT|JOB|DAY|DAYS|HR|HRS))\b'
_QTY_UNIT = re.compile(r'\s*/?\s*(?:UNIT|UN1T|UNlT|UNTT|UNT|W\s*/?\s*M|WIM|CBM|M3)\b', re.I)   # a quantity column, not "10 TON LORRY"
_FOREIGN = re.compile(r'\b(USD|US\$|SGD|S\$|EUR|RMB|CNY|IDR|THB|JPY|AUD|GBP)\b', re.I)


def _num_token(t):
    """'1.0L0' → 1.01, 'L.O00' → 1.0, '1, 000' (already joined) → 1.0; None when it is not a number."""
    if not re.search(r'\d', t):
        return None
    s = t.replace('L', '1').replace('l', '1').replace('I', '1').replace('|', '1').replace('O', '0').replace('o', '0')
    if not re.fullmatch(r'\d+(?:[.,]\d+)?', s):
        return None
    try:
        return float(s.replace(',', '.'))
    except ValueError:
        return None


def _figures(raw):
    """Every printed figure on the line, in order: (value, decimals, followed_by_unit, position)."""
    text = str(raw or '')
    if not re.search(r'USD|US\$|S\$|SGD', text, re.I):
        text = re.sub(r'\$(?=\d)', '5', text)                                                 # "$50.00" = 550.00
    text = re.sub(r'(?<=\d)[,.]\s*(?=\d{3}\s*' + _UNITISH + ')', '.', text, flags=re.I)        # "1, 000UNIT", "1,000UNIT" = 1.000
    text = re.sub(r'(?<=\d),(?=\d{2}(?!\d))', '.', text)                                        # "30,00" (decimal comma)
    text = re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))', '', text)                                        # "5,292.00"
    out = []
    for m in re.finditer(r'[0-9LlIO|][0-9LlIO|.,]*', text):
        tok = m.group(0).rstrip('.,')
        if not tok or not re.search(r'\d', tok) or re.fullmatch(r'[LlIO|]+', tok):
            continue
        if re.match(r"\s*['’′]\s*(?:HC|GP|FT|DV|RF|OT|FR|HQ|DG|TON)", text[m.end():m.end() + 8], re.I):
            continue                                                                            # 40'HC, 20'GP: a container
        if re.search(r'[A-Za-z]', text[m.end():m.end() + 1] or '') and not re.match(_UNITISH, text[m.end():m.end() + 8], re.I) \
                and not re.fullmatch(r'[0-9LlIO|]+[.,]\d{2,3}', tok):
            continue                                                                            # part of a code like 40HC, K2
            # (a money figure with a tick mark read as a letter — "2.75V", "35.00Y" — is still a figure)
        v = _num_token(tok)
        if v is None:
            continue
        dec = len(tok.split('.')[-1]) if '.' in tok else 0
        unit = bool(_QTY_UNIT.match(text[m.end():m.end() + 10]))
        out.append((v, dec, unit, m.start()))
    return out


def _clean(v, places):
    return abs(v * 10 ** places - round(v * 10 ** places)) < 1e-6


def best_pair(raw, net, qty=None, price=None, tol=0.011):
    """(quantity, unit price, why) that explains the amount, or None."""
    if net is None or net <= 0:
        return None
    figs = _figures(raw)
    if not figs:
        return None
    cands = {}

    def add(q, p, score, why, kind):
        if q <= 0 or p <= 0 or q > 100000:
            return
        key = (round(q, 4), round(p, 4))
        c = cands.get(key)
        if c is None:
            cands[key] = [score, why, {kind}]
            return
        c[2].add(kind)
        if score > c[0]:
            c[0], c[1] = score, why
    first = figs[0][3]
    rate_like = lambda v: abs(v - 1) < 1e-9          # "1.00" / "1.0000" — the exchange-rate column, not a price
    net_pos = next((pos for v, _, _, pos in figs if abs(v - net) < 0.005), None)
    for i, (q, qd, qunit, qpos) in enumerate(figs):
        if rate_like(q) and not qunit:
            continue              # "1.00" in the exchange-rate column is not a quantity
        for p, pd, _, ppos in figs[i + 1:]:
            if rate_like(p) or abs(q * p - net) > tol:
                continue
            if net_pos is not None and ppos > net_pos and abs(p - net) >= 0.005:
                continue          # figures after the amount are tax rates and totals, not the unit price
            if abs(p - net) < 0.005 and q != 1:
                continue
            score = 4 + (2 if qunit else 0) + (1 if qd == 3 else 0) + (1 if pd == 2 else 0) - (3 if qpos == first and not qunit else 0)
            if abs(p - net) < 0.005:
                score -= 3        # "1 × the amount" explains every line; a separate unit price says more
            add(q, p, score, 'quantity and unit price printed on the line give the amount', 'pair')
        # a quantity printed with its unit, the unit price lost: price = amount ÷ quantity
        if qunit and q > 0 and not rate_like(q) and _clean(net / q, 2):
            add(q, round(net / q, 2), 2 + (1 if qd == 3 else 0), 'unit price = amount ÷ the quantity printed on the line', 'q-printed')
    # the unit price printed, the quantity lost: quantity = amount ÷ price. Only a whole number of containers / trips /
    # units counts (2 to 100, at a price of 20 or more, both printed on the line) — a 3-decimal quantity worked out this
    # way proves nothing (any small price divides any amount to 3 decimals), unless the printed quantity is the same
    # number with a lost first digit ("i0.978UNIT" for 10.978, "2A477UNIT" for 2.477).
    # quantities printed cleanly (digits only) with their unit — "1L.OOOUNIT" is a garbled 1.000 and decides nothing
    printed_qty = []
    for m in re.finditer(r'(?<![\w.,])(\d+(?:[.,]\d+)?)\s*/?\s*(?:UNIT|UN1T|UNT|W\s*/?\s*M|WIM|CBM|M3)[a-z]?\b', str(raw or ''), re.I):
        try:
            printed_qty.append(float(m.group(1).replace(',', '.')))
        except ValueError:
            pass
    for p, pd, punit, ppos in figs:
        if punit:
            continue              # "2.36 W/M", "1.117UNIT": a quantity, not a unit price
        if pd == 0 and p >= 20 and net_pos is None and _clean(net / p, 0) and 2 <= net / p <= 100:
            add(round(net / p), p, 1, 'quantity = amount ÷ the unit price printed on the line', 'p-int')
            continue
        if pd == 2 and p > 0 and not rate_like(p):
            if abs(p - net) < 0.005:
                if not any(abs(v - 1) > 1e-9 for v in printed_qty):     # "606 UNIT … 5,500.00": not one unit
                    add(1.0, p, 1, 'the amount is one unit', 'p-printed')
                continue
            if net_pos is not None and ppos > net_pos:
                continue          # printed after the amount: a tax rate or a total
            q = round(net / p, 3)
            if q <= 0 or abs(q * p - net) > 0.0051:
                continue
            if _clean(q, 0) and 2 <= q <= 100 and p >= 20 and net_pos is not None:
                add(q, p, 4, 'quantity = amount ÷ the unit price printed on the line', 'p-printed')
            qd = _digits(q)
            for v, vdec, vunit, vpos in figs:
                vd = _digits(v)
                if vpos >= ppos or abs(v - q) < 1e-6:
                    continue
                if len(vd) >= 3 and vd != qd and qd.endswith(vd):
                    add(q, p, 7, 'quantity = amount ÷ the unit price; the printed quantity %s lost a digit' % ('%g' % v), 'suffix')
                    break
                if vdec == 0 and len(qd) >= 3 and any(abs(v - q * 10 ** k) < 1e-6 * 10 ** k for k in range(1, 5)):
                    add(q, p, 7, 'quantity = amount ÷ the unit price; the printed quantity %s lost its decimal point' % ('%g' % v), 'suffix')
                    break
    if not cands:
        return None
    ranked = sorted(cands.items(), key=lambda kv: -kv[1][0])
    (bq, bp), (bs, why, kinds) = ranked[0]
    if len(ranked) > 1 and ranked[1][1][0] == bs:
        return None           # two equally good explanations: leave it to the reviewer
    return bq, bp, why, kinds


def _digits(v):
    """10.978 → '10978', 0.978 → '0978', 477 → '477', 1.0 → '1'."""
    s = ('%.3f' % v).rstrip('0').rstrip('.')
    return s.replace('.', '')


def fix_fee(fee, measures=()):
    """measures: the shipment's chargeable quantities (W/M, m³) printed elsewhere on the invoice — a quantity on the line
    that equals one of them is the line's real quantity."""
    net = fee.get('netRM')
    try:
        net = float(net)
    except (TypeError, ValueError):
        return False
    raw = str(fee.get('rawText') or fee.get('originalOcrText') or '')
    if not raw or _FOREIGN.search(raw) or str(fee.get('currency') or 'MYR').upper() not in ('', 'MYR', 'RM'):
        return False
    q, p = fee.get('quantity'), fee.get('unitPrice')
    try:
        q = float(q) if q is not None else None
        p = float(p) if p is not None else None
    except (TypeError, ValueError):
        q = p = None
    ok = q is not None and p is not None and q > 0 and abs(round(q * p, 2) - net) <= 0.011
    if ok:
        # A line that already adds up is changed only on strong proof: both figures printed on the line give the amount,
        # a printed unit price gives a whole quantity, a printed unit price gives a quantity whose digits the printed
        # quantity lost ("i0.978UNIT 6.00 65.87" = 10.978 × 6.00), or (for "1 × the amount") the quantity printed with
        # its unit is the shipment's chargeable measure. Unless the line was "1 × the amount", its own quantity or unit
        # price printed on the line keeps it as it is ("2.214UNIT 350Y 7.75": the price 3.50 was worked out from the
        # amount, which is right even though the printed price itself was misread).
        figs = _figures(raw)
        printed = lambda v, d=0.005: any(abs(f[0] - v) < d for f in figs)
        one_x_amount = abs(q - 1) < 1e-9 and abs(p - net) < 0.006
        if not one_x_amount and printed(q, 0.0005) and printed(p) and abs(q * p - net) <= 0.0051:
            return False          # 1D72: "3 | 235.00 | 3 | 765.00 | 3,000.00": 3 x 235.00 stands there and is the amount; 0.235 x 3,000.00 was made of it
        pick = best_pair(raw, net, q, p, tol=0.0051)
        strong = False
        if pick:
            nq, np_, why, kinds = pick
            if (abs(nq - q) < 1e-6 and abs(np_ - p) < 1e-6) or (one_x_amount and abs(np_ - net) < 0.005):
                return False
            strong = 'pair' in kinds or 'suffix' in kinds or ('p-printed' in kinds and _clean(nq, 0) and nq >= 2) or \
                ('q-printed' in kinds and one_x_amount and any(abs(nq - m) < 0.0005 for m in measures if m and abs(m - 1) > 1e-9))
            if strong and not one_x_amount and 'suffix' not in kinds and (printed(q, 0.0005) or printed(p, 0.011)):
                strong = False
        if not strong:
            # "2.000UNIT 469.91 469.91 469.91 0.00 469.91": the unit price printed is the amount itself (price = sub-total
            # = total), and quantity × price does not give the amount exactly — the quantity was misread; it is 1
            amount_times = sum(1 for f in figs if abs(f[0] - net) < 0.005)
            if one_x_amount or abs(q * p - net) <= 0.0051 or amount_times < 3 or printed(p):
                return False
            nq, np_, why = 1.0, round(net, 2), 'the unit price printed is the amount; quantity 1'
    else:
        pick = best_pair(raw, net, q, p)
        if not pick:
            # nothing read but "1 SET" / "1 / UNIT" printed in the quantity column: the amount is one unit
            if (q is None or q <= 0) and p is None and re.search(
                    r'(?<![\d.,])1[.,]?\s+(?:\S{1,3}\s+)?(?:SETS?|UNITS?|SHPT?|TRIPS?|JOBS?|LOTS?|CNTRS?|unit|set|ser|onit|unt|uni)\b', raw):
                pick = (1.0, round(net, 2), 'quantity 1 printed; the amount is one unit', {'p-printed'})
            else:
                return False
        nq, np_, why, kinds = pick
    fee['ocrQuantity'], fee['ocrUnitPrice'] = q, p
    fee['quantity'], fee['unitPrice'] = nq, np_
    fee.setdefault('warnings', []).append('Quantity %s × unit price %s re-read from the line (%s) — check' % (('%g' % nq), ('%.2f' % np_), why))
    return True


def measures_of(inv):
    """The shipment's chargeable quantities: the header measure (m³, tonnes) and a W/M / CBM quantity that at least two
    lines of the invoice print and prove (quantity × unit price = amount; "15 W/M" read for 1.5 counts)."""
    out = set()
    sm = inv.get('shipmentMeasurements') or {}
    try:
        if sm.get('shipmentVolumeM3'):
            out.add(round(float(sm['shipmentVolumeM3']), 3))
        if sm.get('shipmentWeightKg'):
            out.add(round(float(sm['shipmentWeightKg']) / 1000, 3))
    except (TypeError, ValueError):
        pass
    seen = {}
    for fee in inv.get('fees') or []:
        try:
            q, p, n = float(fee.get('quantity')), float(fee.get('unitPrice')), float(fee.get('netRM'))
        except (TypeError, ValueError):
            continue
        if abs(q - 1) < 1e-9 or abs(q * p - n) > 0.0051:
            continue
        # the W/M printed on the line is the quantity — or the quantity with its decimal point lost ("15 W/M" for 1.5)
        if any(unit and any(abs(v - q * 10 ** k) < 0.0005 * 10 ** k for k in range(4)) for v, _, unit, _ in _figures(fee.get('rawText') or '')):
            seen[round(q, 3)] = seen.get(round(q, 3), 0) + 1
    out.update(v for v, k in seen.items() if k >= 2)
    return out


_IN_NAME = re.compile(r'\s*[(\[]?\s*(?P<q>\d{1,3}(?:\.\d{1,3})?)\s*(?:units?|cntrs?|containers?|sets?|trips?|x|cbm|m3|days?)?\s*[x×@*]\s*(?:RM|MYR)\s*(?P<p>\d[\d,]*\.\d{2})\s*(?:/\s*\w{1,10}|per\s+\w{1,10})?\s*[)\]]?\s*$', re.I)


def from_name(fee):
    """1D29: "Ocean Freight 40HC (4 x RM 2,148.98) | 8,595.92": how many and the price of one stand in the name; they give the amount."""
    m = _IN_NAME.search(str(fee.get('description') or ''))
    if not m or m.start() < 3 or str(fee.get('currency') or 'MYR').upper() not in ('', 'MYR', 'RM'):
        return False
    q, p, n = float(m.group('q')), float(m.group('p').replace(',', '')), fee.get('netRM')
    if n is None or not q or abs(q * p - float(n)) > .011 or float(fee.get('quantity') or 1) != 1:
        return False
    fee['quantity'], fee['unitPrice'] = q, p
    fee['description'] = fee['description'][:m.start()].rstrip(' -:,')
    return True


def turned(inv):
    """1D29: "Unit | Price | Qty | Net" read as quantity 530.00 at RM 4: on nearly every line the "price" is a small whole number printed
    without sen and the "quantity" is printed with them, so they changed places. → how many lines were put right."""
    swap, both = [], 0
    for f in inv.get('fees') or []:
        try:
            q, p, n = float(f.get('quantity')), float(f.get('unitPrice')), float(f.get('netRM'))
        except (TypeError, ValueError):
            continue
        if abs(q * p - n) > .011 or q == 1 and abs(p - n) < .006:
            continue
        both += 1
        raw = str(f.get('rawText') or '')
        if p == int(p) and 0 < p <= 99 and q > p and re.search(r'(?<![\d.,])' + re.escape('{:,.2f}'.format(q)) + r'(?!\d)\s+' + str(int(p)) + r'(?![\d.,])', raw) \
                and not re.search(r'\b(?:CBM|M3|KGS?|W\s*/\s*M|HOURS?|HRS?|TONS?|MT)\b', raw, re.I):
            swap.append(f)
    if swap and len(swap) < .8 * both:                      # 1D33: one line of the table alone: 5,315.00 containers at RM 2 are 2 containers at RM 5,315.00
        swap = [f for f in swap if float(f['quantity']) >= 50 and re.fullmatch(r'\W*(?:PER\s+)?(?:CTRS?|CNTRS?|CTNRS?|CONT|CONTAINERS?|TRIPS?|B\s*/?\s*L|SHPT|SHIPMENTS?|20\w*|40\w*)\W*', str(f.get('uom') or ''), re.I)]
        both = len(swap)
    if not swap or len(swap) < .8 * both:
        return 0
    for f in swap:
        f['quantity'], f['unitPrice'] = f['unitPrice'], f['quantity']
    return len(swap)


def fix(scan_result):
    n = 0
    for inv in (scan_result or {}).get('invoices') or []:
        try:
            measures = measures_of(inv)
        except Exception:
            measures = set()
        try:
            n += turned(inv)
        except Exception:
            pass
        for fee in inv.get('fees') or []:
            try:
                n += from_name(fee) or fix_fee(fee, measures)
            except Exception:
                continue
    return n
