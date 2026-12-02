"""V1C·21 — read the charge table of any invoice and prove it with the printed total.

Vendor-specific readers know a few layouts; a new layout, a photocopy or an OCR slip can make them miss rows
("4 fees on the page, 1 found"). This reader works on any layout:

  1. finds the printed totals (Sub total / Total / Total amount due / Taxable amount / Grand total − tax …);
  2. takes every table row that carries money (between the column header and the totals);
  3. for each row lists what its amount may be — the plain amount column, amount + tax + gross, quantity × unit price;
  4. chooses, for all rows together, the amounts that add up EXACTLY to a printed total.

Only a table that adds up to the printed total is used ("validated"); otherwise the rows are offered for review.
OCR misreads are cleaned first: '5.274.31' → 5274.31, '80,00' → 80.00, '130. 00' → 130.00, stray | { } ) marks.
"""
import itertools
import re

MONEY = re.compile(r'(?<![\d.,])(\d{1,3}(?:[,.]\d{3})+[.,]\d{2}|\d+[.,]\d{2}|\d+\.\s\d{2})(?![\d.,]?\d)')
HEADER = re.compile(r'\b(?:PARTICULARS|[DO0]\s?[eo]?scr[il1|]pt[il1|]on|CHARGE\s+DESCRIPTION|CHARGES?\s+DETAILS?)\b', re.I)
TOTAL_LINE = re.compile(r'\b(?:SUB\s*-?\s*TOTAL|TOTAL|TAXABLE\s+AMOUNT|AMOUNT\s+DUE|GRAND\s+TOTAL|NET\s+TOTAL)\b', re.I)
END_LINE = re.compile(r'\b(?:SUB\s*-?\s*TOTAL|TOTAL\b(?!\s+(?:CONTAINER|VOLUME|PACKAGES?|PKGS?|WEIGHT|GROSS|NET\s+WEIGHT|CBM|M3|QTY|QUANTITY|CASES|PIECES|NO\.?\s+OF))|TAXABLE\s+AMOUNT|AMOUNT\s+DUE|GRAND\s+TOTAL|RINGGIT\s+MALAYSIA|RINGGIT\b|BANK\s+DETAILS|E\s*&\s*O\.?E)', re.I)
NOT_A_ROW = re.compile(r'\b(?:WEIGHT|KG\s*\(S\)|MEAS|VOLUME|CHARGEABLE|TEL|FAX|PHONE|A/C|ACCOUNT|SWIFT|TAX\s+ID|SST\s+NO|GST\s+NO|'
                       r'REG(?:ISTRATION)?\s+NO|INVOICE\s+NO|DATE|ETA|ETD|PAGE|TERMS|BRN|MSIC|TIN|SUM\s+INSURED|INSURED|EXCHANGE\s+RATE|EX\s+RATE|'
                       r'BALANCE\s*B\s*/?\s*F(?:ORWARD)?|B\s*/\s*F|C\s*/\s*F|CARRIED\s+FORWARD|BROUGHT\s+FORWARD)\b', re.I)
TAX_RATES = (0.0, 6.0, 8.0, 10.0, 5.0)


def money(token):
    """'5.274.31' → 5274.31, '21,918.40' → 21918.40, '80,00' → 80.0, '130. 00' → 130.0, '1 450.00' → 1450.0"""
    t = re.sub(r'\s', '', str(token))
    m = re.fullmatch(r'([\d.,]*?)[.,](\d{2})', t)
    if not m:
        return None
    whole = re.sub(r'[.,]', '', m.group(1)) or '0'
    try:
        return round(float(whole + '.' + m.group(2)), 2)
    except ValueError:
        return None


def clean(line):
    s = str(line or '')
    s = re.sub(r'§(?=[\d,.]*\d[.,]\d{2}\b)', '5', s)     # '§,097.87' — OCR's 5
    s = re.sub(r'[|{}\[\]\\“”"‘’`°~_«»¢]', ' ', s)
    s = re.sub(r'(?<=\d)\)', ' ', s)            # '80.00)' — the table border
    s = re.sub(r'(?<=\d);(?=\d)', '.', s)
    s = re.sub(r'(?<=\d)\s+\.\s?(?=\d{2}\b)', '.', s)   # '130 .00'
    s = re.sub(r'(?<=\d)\.\s(?=\d{2}\b)', '.', s)            # '1, 272. 00'
    s = re.sub(r'(?<=\d),\s(?=\d{3}[.,]\d{2}\b)', ',', s)  # 'MYR 1, 200.00'
    return re.sub(r'\s+', ' ', s).strip()


def amounts(line):
    return [v for v in (money(m.group(1)) for m in MONEY.finditer(clean(line))) if v is not None]


_SURE = set()


def sure_totals(lines):
    """NET totals confirmed by the invoice's own arithmetic: total incl. tax − total tax."""
    printed_totals(lines)
    return set(_SURE)


def printed_totals(lines):
    """Every amount printed as a total before tax (and the grand totals less their tax)."""
    out, grand, taxes, exact_grand = [], [], [], []
    # 1C28: where the numbered charge rows end and how large they print — a smudged totals row is only looked for below
    # them, and its total incl. tax must be larger than what any charge row prints
    row_at = [i for i, line in enumerate(lines) if _NUMBERED.match(clean(line)) and amounts(line)]   # not "1. All cheques …"
    last_row = row_at[-1] if row_at else len(lines)
    def typical(vals):            # a row's usual size: the middle of its figures (one misread "5500.00" does not count)
        vals = sorted(vals)
        return vals[len(vals) // 2] if vals else 0
    row_max = max((typical(amounts(lines[i])) for i in row_at), default=0)
    for at, line in enumerate(lines):
        c = clean(line)
        up0 = c.upper()
        if re.search(r'SUM\s+INSURED|INSURED\s+(?:VALUE|AMOUNT)', up0):
            continue
        # V1C22: insurance debit notes print 'Premium Payable Excluding Service Tax 6,332.01' and
        # 'Service Tax Payable 506.56' / 'Add : Service Tax 506.56' without the word TOTAL
        if not TOTAL_LINE.search(c):
            vals = amounts(c)
            if len(vals) == 1 and re.search(r'\b(?:PAYABLE|AMOUNT|PREMIUM)\b.*\bEXCLUD(?:ING|E)\s+(?:SERVICE\s+|SALES\s+)?TAX\b', up0):
                out += vals
            elif len(vals) == 1 and re.search(r'^\W*(?:ADD\s*:?\s*)?(?:SERVICE|SALES)\s+TAX(?:\s+PAYABLE)?\b', up0) \
                    and not re.search(r'REG|\bNO\b|\bID\b|SUBJECT|INCLUD|EXCLUD|%', up0):
                taxes += vals
            elif at > last_row:
                g, t = _unlabelled_total(c, vals)
                if g and g > row_max:          # the total incl. tax is larger than any one charge row
                    grand.append(g); exact_grand.append(g); taxes.append(t)
            continue
        vals = amounts(c)
        if not vals:
            m = re.search(r'(?<![\d.,])(\d{1,3}(?:,\d{3})*)\s(\d{2})\s*$', c)   # 'RM 54 24' — the point not printed
            vals = [float(m.group(1).replace(',', '') + '.' + m.group(2))] if m else []
        if not vals:
            continue
        up = c.upper()
        if re.search(r'GRAND\s+TOTAL|TOTAL\s+PAYABLE|TOTAL\s+INCL', up):
            grand += vals
            if 'ROUNDED' not in up:
                exact_grand.extend(vals)
            continue
        if re.search(r'\bTAX\s+TOTAL\b|^\W*(?:SST|GST|TAX)\b|TOTAL\s+(?:SERVICE\s+|SALES\s+)?(?:TAX|SST|GST)\b(?!\s*\(?\s*EXCL)', up) \
                and not re.search(r'EXCL|BEFORE\s+TAX|INCL', up):
            taxes += vals
            continue
        if re.search(r'INCLUD(?:ING|E)\s+(?:SERVICE\s+)?TAX|INCL(?:USIVE)?\.?\s+(?:OF\s+)?(?:SERVICE\s+)?TAX|INC\.?\s+TAX', up) \
                and not re.search(r'EXCLUD', up):
            grand += vals
            if 'ROUNDED' not in up:
                exact_grand.extend(vals)
            continue
        if len(vals) >= 2 and min(vals) < 0.2 * max(vals) and min(vals) > 0:
            # 'Total amount due 250.50 250.50 15.03 265.53': the small one is the tax, the largest (3+ values) the
            # total incl. tax — the amount before tax is the one wanted (and gross − tax, when OCR garbled it)
            tax = min(vals)
            if len(vals) >= 3:
                g = vals[-1]                     # the last column is the total incl. tax
                out += [v for v in vals if v not in (tax, g)] + [round(g - tax, 2)]
            else:                                # 'net  tax' or 'tax  total incl. tax': both readings offered
                out += [v for v in vals if v != tax] + [round(max(vals) - tax, 2)]
            continue
        out += vals
    # a '(Rounded)' payable is rounded to 5 sen: it is not NET + tax when the exact total is printed too
    pairs = [(g, t) for g in exact_grand for t in taxes if 0 < t < g]
    _SURE.clear()
    _SURE.update(round(g - t, 2) for g, t in pairs
                 if any(abs(round((g - t) * r / 100, 2) - t) <= 0.01 for r in (5.0, 6.0, 8.0, 10.0)))
    for g, t in pairs:
        out.append(round(g - t, 2))
    out += grand
    if pairs:
        # a printed NET total that does not fit 'NET + tax = total incl. tax' was misread ('$04.00' for 904.00)
        fits = {round(g - t, 2) for g, t in pairs}
        out = [v for v in out if v in fits or v in grand or not any(abs(v - f) > 0.02 for f in fits)
               or any(abs(v + t - g) <= 0.02 for g, t in pairs)]
    return [v for v in dict.fromkeys(out) if v > 0]


_NUMBERED = re.compile(r'^\s*\d{1,2}\s*[.)»,°]?\s+[A-Za-z]')


def _unlabelled_total(c, vals):
    """1C28: the totals row with its label lost to a stamp or a smudge — "SRO PHL GE . 826.50 826.50 49.59 876.09".
    Taken only when it proves itself: three or four amounts, the last one is an earlier one plus a tax at a real rate
    (5 / 6 / 8 / 10 %), and nothing on the line reads like a charge row. → (total incl. tax, tax) or (None, None)."""
    if not 3 <= len(vals) <= 4 or re.match(r'^\s*\d{1,2}\s*[.)»,°]?\s+[A-Za-z]', c) or re.search(r'\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}', c):
        return None, None
    words = re.findall(r'[A-Za-z]{3,}', c)
    if any(re.match(r'(?i)(?:FEES?|CHARGES?|FREIGHT|HANDLING|TRANSPORT\w*|HAULAGE|SERVICE|DOCUMENT\w*|DECLARATION|PERMIT|'
                    r'STORAGE|THC|VGM|EDI|UNIT|MYR|USD|TRIP|LORRY|TON)$', w) for w in words) or len(words) > 4:
        return None, None
    try:
        import quote_pages
        if any(w.lower() in quote_pages._FEE_WORDS for w in words):
            return None, None            # real words (a place, a fee): a charge or trip row, not a smudged total
    except Exception:
        pass
    # the sub-total printed twice (Sub Total, Total excl. SST): a single charge row prints its amount once
    twice = [v for v in vals[:-1] if vals.count(v) >= 2]
    if not twice:
        return None, None
    g = vals[-1]
    for t in vals[:-1]:
        for n in twice:
            if n is t or not 0 < t < n:
                continue
            if abs(round(n + t, 2) - g) <= 0.011 and any(abs(round(n * r / 100, 2) - t) <= 0.011 for r in (5.0, 6.0, 8.0, 10.0)):
                return g, t
    return None, None


def grand_totals(lines):
    out = []
    for line in lines:
        c = clean(line)
        if re.search(r'GRAND\s+TOTAL|TOTAL\s+PAYABLE|TOTAL\s+INCL', c, re.I):
            out += amounts(c)
    return [v for v in dict.fromkeys(out) if v > 0]


def _desc(text):
    """The words of a row before its numbers: '2 SMK FEE* 1 SET MYR 30.00 …' → 'SMK FEE'."""
    c = clean(text)
    c = re.sub(r'^\s*\d{1,2}\s?[.)}\]]?\s+(?=[A-Za-z])', '', c)            # row number ('12)', '13}')
    cut = re.search(r'\s(?:\d+(?:[.,]\d+)?\s*(?:UNIT|SET|TRIP|DAY|DAYS|W/M|SHP|SHIP|KGS?|M3r?|CBM|CNTR|LOT|LUMP|UN|WM)\b|MYR|RM\b|USD|SGD|EUR|@'
                    r'|[\dtLl][.,][\da-z]{4,5}\b|\d{1,3}(?:[,.]\d{3})*[.,]\d{2}\b|\d+\s*$|\d+\s+\d)', ' ' + c)
    d = (' ' + c)[:cut.start()] if cut else c
    d = re.sub(r'^\s*(?:Additional|[JlI]?ob)\s*[:;]\s*', '', d.strip(), flags=re.I)
    d = re.sub(r'\b([A-Z]{2})[OQ0]{1,2}(\d{3}[A-Z]?)\b', r'\g<1>0\2', d)          # 'PBO908', 'PBOQ906' → PB0908, PB0906
    d = re.sub(r'^[A-Z]{3,5}\s+(?:SST|GST|SR|ZR|TX)\s+(?=[A-Za-z])', '', d)          # FTL: 'SFRL SST Ocean Freight'
    d = _STAMP.sub(' ', d)
    d = re.sub(r'[*#]+', '', d)
    d = re.sub(r'(?<=[A-Z])FEE\b', ' FEE', d)                      # 'EDIFEE' → 'EDI FEE'
    for _ in range(4):                                               # '… 1 ser', '… 125.24', '… 1 LUMPSUM', '… 47.3gOUNIT'
        if re.search(r'(?i)\s\d+(?:st|nd|rd|th)\s+\d+\s*(?:m3|m³|cbm|ft|tons?)\s*$|\s\d+\s*(?:m3|m³|cbm|ft|tons?)\s*$', d):
            break                                                    # 'Charges for 1st 10m3' is the fee itself
        d = re.sub(r'\s+\d[\w.,]*\s*(?:[A-Za-z]{1,8})?$|\s+[a-z]$|\s+\W+$|(?:\s+[:;,\-—|]+\s*[A-Za-z]{0,2})+$', '', d).strip(' .:-/,—')
    d = re.sub(r'\bDIO\b', 'D/O', re.sub(r'\bBIL\b', 'B/L', d))
    d = re.sub(r'^[A-Z]?[a-z]{1,2}\s+(?=[A-Z]{3,})', '', d)                       # 'Va TRANSPORTATION' (a misread row number)
    d = re.sub(r'[:\s]+(?:TRIP|UNIT|SET|LOT|SHIP|SHPT)$', '', d)                   # a UOM left without its quantity
    d = re.sub(r'\b(STUFFING|LOADING|LIFTING|HANDLING|UNLOADING|PACKING|LASHING)AND\b', r'\1 AND', d)
    d = re.sub(r'\s+', ' ', d)
    d = re.sub(r'\bIst\b', '1st', re.sub(r'\(\s+', '(', re.sub(r'\s+\)', ')', d)))
    if d.count('(') > d.count(')'):
        d += ')'
    elif d.count(')') > d.count('('):
        d = d.replace(')', '', d.count(')') - d.count('('))
    return d.strip()


COLUMN_WORDS = re.compile(r'(?i)\b(?:qty|quantity|uom|unit|price|amount|amt|rate|tax|total|cur(?:rency)?|code|ex\.?)\b')
HEADER_ONLY = re.compile(r'(?i)(?:\W*(?:amount|amt|excl|exel|incl|tax|rate|qty|quantity|unit|price|total|description|'
                         r'code|uom|curr(?:ency)?|myr|rm|usd|ex|sst|gst|id|no|per|net|gross|value)\W*)+')
TAX_ROW = re.compile(r'(?i)^\s*(?:add\s*:?\s*)?(?:service\s+tax|sales\s+tax|sst|gst|tax)(?:\s+(?:payable|amount|@?\s*\d+\s*%))*(?:\s+\S{1,5})?\s*$')
_STAMP = re.compile(r'\b(?:PRICE\s*[/I1l]?\s*QTY|PRICEIQTY|CHECKED|PASSED\s+FOR\s+PAYMENT|INVOICE\s+CERTIFICATION|CERTIFICATION|GRN|PO\s*/?\s*NO|RECEIVED)\b', re.I)


def _meaningful(desc):
    words = [w for w in re.findall(r'[A-Za-z]+', re.sub(r'\b[A-Z]{3,4}\d{6,7}\b', ' ', desc or '')) if len(w) >= 3]
    return len(words) >= 1 and not re.fullmatch(r'(?i)\s*(?:charges?\s+for\b.*|for\b.*)', desc or '')


def _options(vals, line):
    """What the amount of one row may be, the likeliest first: (amount, tax, how).

    A value is the amount when the row proves it: its tax (6 % / 8 % / 10 %) is printed — even when OCR lost the
    decimal point ('1990' for 19.90) — or amount + tax is the printed total incl. tax. This survives a misread amount
    cell ('6,600.00' for 6,500.00) when the unit price, tax and gross agree."""
    c = clean(line)
    while len(vals) >= 2 and vals[-1] in (5.0, 6.0, 8.0, 10.0) and vals[-2] > vals[-1]:
        vals = vals[:-1]                         # '… 4,500.00 6.00' — the last column read is the tax rate
    cents = {int(x) for x in re.findall(r'(?<![\d.,])(\d{2,6})(?![\d.,]?\d)', c)}
    have = set(vals)
    scored = []
    for pos, v in enumerate(vals):
        if v < 1.0:
            continue                                 # a tax of a few cents proves nothing
        score, tax = 0, None
        for r in (6.0, 8.0, 10.0, 5.0):
            t = round(v * r / 100, 2)
            hit_tax = t in have or (v >= 10 and t >= 0.5 and int(round(t * 100)) in cents)
            hit_gross = round(v + t, 2) in have
            if hit_tax or hit_gross:
                score = max(score, 2 * hit_tax + 2 * hit_gross)
                tax = t
        if 0.0 in have and vals.count(v) >= 2:
            score = max(score, 1)
            tax = tax if tax is not None else 0.0
        if score:
            scored.append((score, pos, v, tax))
    proved, weak = _row_arithmetic(vals, c) if vals else ([], [])
    opts = list(proved)
    opts += [(v, t, 'amount proved by its tax / total incl. tax') for sc, pos, v, t in sorted(scored, key=lambda x: (-x[0], x[1]))]
    n = len(vals)
    if n >= 1:
        opts.append((vals[-1], None, 'amount column'))
    for r in (6.0, 8.0, 10.0):                       # only the total incl. tax was read: 5.83 = 5.50 + 6 %
        net = round(vals[-1] / (1 + r / 100), 2) if n else 0
        if n and net > 0 and abs(round(net * (1 + r / 100), 2) - vals[-1]) < 0.005 and net not in [o[0] for o in opts]:
            opts.append((net, round(vals[-1] - net, 2), 'total incl. %g %% tax, tax taken off' % r))
            break
    rep = [v for v in vals if vals.count(v) >= 2 and v > 0 and v != vals[-1]]
    if rep:                                          # 'MYR 35.00 1.0000 35,00 6.00 240 37.40': unit price = amount
        opts.append((rep[0], None, 'printed twice (unit price = amount)'))
    # quantity × unit price when the amount cell is missing: 'Transport charges | 2 | 40.00'
    q = re.search(r'(?<![\d.,])(\d{1,3})\s+(?:[A-Za-z/]{1,5}\s+)?(?:MYR\s+|RM\s+)?\d[\d,.]*[.,]\d{2}\s*$', c)
    if q and n == 1 and 1 < int(q.group(1)) <= 200:
        opts.append((round(int(q.group(1)) * vals[-1], 2), None, 'quantity × unit price (amount cell unreadable)'))
    if n >= 2:
        opts.append((vals[-2], None, 'second-last column'))
    opts += weak
    if n >= 2:
        opts.append((max(vals), None, 'largest amount'))
    seen, out = set(), []
    for a, t, how in opts:
        if a > 0 and a not in seen:
            seen.add(a)
            out.append((round(a, 2), t, how))
    return out[:5]


LOOK = {frozenset(p) for p in ('14', '17', '38', '39', '56', '58', '68', '08', '09', '89', '06', '27', '35', '13')}


def look_alike(a, b):
    """Two amounts that differ in one digit OCR often confuses (1↔4, 3↔9, 6↔8 …): '4,500.00' printed for 1,500.00."""
    x, y = '%.2f' % a, '%.2f' % b
    if len(x) != len(y) or x == y:
        return False
    diff = [(p, q) for p, q in zip(x, y) if p != q]
    return len(diff) == 1 and frozenset(diff[0]) in LOOK


def _row_arithmetic(vals, c):
    """Amounts that two independent parts of the row agree on: quantity × unit price, the tax at 6 / 8 / 10 / 5 %,
    the total incl. tax — so one misread cell ('960,00' for 360.00) is outvoted by the others."""
    have = [v for v in vals if v > 0]
    words = c.split()
    qtys = set()
    for k, w in enumerate(words):
        if k == 0:
            continue                                     # the row number
        m = re.fullmatch(r'(\d{1,3})[.,]?0{0,4}', w.strip('\'"*'))
        if m and 1 < int(m.group(1)) <= 500 and not re.fullmatch(r'\d{1,3}[.,]\d{2}', w):
            qtys.add(int(m.group(1)))
    rates = [r for r in (6.0, 8.0, 10.0, 5.0) if r in have or re.search(r'\b%d\s?%%' % r, c)] or [6.0, 8.0, 10.0, 5.0]
    fx = {float(x) for x in re.findall(r'(?<![\d.,])(\d\.\d{3,6})(?![\d.,]?\d)', c)
          if 0.1 < float(x) < 20 and abs(float(x) - round(float(x))) > 0.001}     # 1.0000 / 4.0000 is not a rate
    # a unit price printed with 3 decimals ('30.000', '102.500') and amounts whose decimal point OCR lost ('3000')
    prices3 = {round(float(x.replace(',', '')), 2) for x in re.findall(r'(?<![\d.,])(\d{1,3}(?:,\d{3})*\.\d{3})(?![\d.,]?\d)', c)}
    nodot = {round(int(x) / 100, 2) for x in re.findall(r'(?<![\d.,%])(\d{3,7})(?![\d.,%]?\d)', c)}
    cands = set(have) | prices3 | nodot
    top = max(list(have) + list(nodot) + [0]) + 0.01      # no amount is larger than the largest number on its row
    for q in qtys:
        for p in have:
            if q * p <= top:
                cands.add(round(q * p, 2))
    for f in fx:                                          # foreign-currency rows: USD price × exchange rate
        for p in have:
            cands.add(round(p * f, 2))
            for q in qtys:
                cands.add(round(q * p * f, 2))
    for r in rates:
        for t in set(have) | nodot:
            if t != r:
                cands.add(round(t * 100 / r, 2))
                cands.add(round(t / (1 + r / 100), 2))
    out, weak = [], []
    for v in cands:
        if v <= 0:
            continue
        src = set()
        if v in have:
            src.add('printed')
        elif v in nodot:
            src.add('printed (decimal point lost)')

        if v in prices3 and 'printed' not in src:
            src.add('unit price (3 decimals)')
        if v <= top and any(round(q * p, 2) == v and p != v for q in qtys for p in have):
            src.add('quantity × unit price')
        if any(abs(p * f - v) <= 0.011 or any(abs(q * p * f - v) <= 0.011 for q in qtys) for f in fx for p in have if p != v):
            src.add('price × exchange rate')
        best_r, tax_src = None, set()
        seen = set(have) | nodot
        for r in rates:
            t, g = round(v * r / 100, 2), round(v * (1 + r / 100), 2)
            here = {x for x, ok in (('tax', t in seen and t != r and t >= 0.5), ('total incl. tax', g in seen and g != v)) if ok}
            if len(here) > len(tax_src):
                best_r, tax_src = r, here
        src |= tax_src
        tax = round(v * best_r / 100, 2) if best_r else None
        if len(src) >= 2 and not (src == {'printed', 'quantity × unit price'} and len(qtys) > 2) \
                and src - {'printed', 'printed (one digit unclear)', 'printed (decimal point lost)'}:
            arith = len(src - {'printed', 'printed (decimal point lost)', 'unit price (3 decimals)'})
            out.append(((arith, len(src)), 'printed' in src, v, tax, 'amount proved by ' + ' + '.join(sorted(src))))
        elif src and src != {'printed'}:
            weak.append((v, tax, 'amount from the row\'s ' + next(iter(src)) + ' only'))
    out.sort(key=lambda x: (-x[0][0], -x[0][1], not x[1], -x[2]))
    weak.sort(key=lambda x: 'quantity' in x[2])            # a printed tax is better evidence than a guessed quantity
    return [(v, t, how) for n, pr, v, t, how in out[:2]], weak[:2]


PAGE_BREAK = '\f'


def table_rows(lines):
    """Rows of the charge table: [{desc, amounts, options, raw}] (no choice made yet).

    Lines of several pages are separated by PAGE_BREAK: each page's table is read on its own (its own header, its
    own SUB TOTAL), so an invoice continued on a second page is read whole."""
    if PAGE_BREAK in lines:
        out, chunk = [], []
        for line in list(lines) + [PAGE_BREAK]:
            if line == PAGE_BREAK:
                if chunk:
                    out += _page_rows(chunk)
                chunk = []
            else:
                chunk.append(line)
        return out
    return _page_rows(lines)


def _page_rows(lines):
    rows, start, context, tail = [], 0, '', None
    # the table's own header names its columns (Qty, Amount, Tax … on its line or the next two) — not
    # 'Description of goods' above it
    best = None
    for i, line in enumerate(lines):
        if HEADER.search(line) and not re.search(r'(?i)of\s+goods|goods\s+desc', line):
            score = len(COLUMN_WORDS.findall(' '.join(lines[i:i + 3])))
            if best is None or score > best[0] or (score == best[0] and score >= 2):
                best = (score, i)
    start = best[1] + 1 if best else 0
    for line in lines[start:]:
        c = clean(line)
        if END_LINE.search(c) and rows:
            break
        if END_LINE.search(c):
            continue
        vals = amounts(c)
        d = _desc(c)
        if not vals and tail is not None and len(c) <= 40 and re.search(r'[A-Za-z0-9]', c):
            more = re.sub(r"\b(20|40|45)\s?[1l|I'’]?\s?(HC|GP|HQ|FR|OT|RF|DV)\b", r"\1'\2", c.strip(' -:'))
            tail['desc'] = (tail['desc'] + ' ' + more)[:160]          # 'FORWARDING CHARGES ON' + "40'HC"
            tail = None
            continue
        tail = None
        if not vals:
            # a description line without money ("Job : LCL Fumigation - ST7111") explains the next priced row
            if re.search(r'[A-Za-z]{3,}', d or '') and not NOT_A_ROW.search(c) and not HEADER_ONLY.fullmatch(d) \
                    and len(COLUMN_WORDS.findall(c)) < 2:
                context = d
            continue
        if NOT_A_ROW.search(c) and not re.search(r'\b(?:CHARGE|FEE|FREIGHT|SURCHARGE|TRANSPORT|HANDLING)\b', c, re.I):
            continue
        if re.search(r'(?:\d+\s?,\s?){3,}\d', c) and len(vals) <= 3 and not re.match(r'^\W{0,2}\d{1,2}\s', line):
            continue                                 # '22,25,27,30,32 …' — a list of case numbers, not money
        if re.search(r'(?i)\b(?:SST|GST|SERVICE\s+TAX|SALES\s+TAX)\b\s*@?\s*\d{1,2}\s?%', c) and not re.search(r'(?i)\b(?:CHARGE|FEE|FREIGHT)', d):
            continue                                 # 'SST 6% (RM) 582.60' — the tax line
        if TAX_ROW.search(d) or re.search(r'(?i)\b(?:excluding|subject\s+to|inclusive\s+of|including)\b.*\btax\b', d):
            continue                                 # 'Service Tax Payable 506.56' is the tax, not a fee
        if not _meaningful(d):
            d = (context + (' — ' + d if d and re.search(r'[A-Za-z]{2,}', d) else '')).strip(' —') if context else d
        if not d or not re.search(r'[A-Za-z]{3,}', d):
            if not (d and re.search(r'[A-Za-z]{2}', d) and re.match(r'^\W{0,2}\d{1,2}\s?[.)}\]]?\s', line)):
                continue                             # a numbered row keeps a short name ('EDI' read as 'Eb')
        if HEADER_ONLY.fullmatch(d):
            continue                                 # 'Amount', 'Excl. Tax' — a column read on its own, not a row
        if not re.search(r'[A-Za-z]{3,}', re.sub(r'(?i)\b(?:MYR|RM|USD|SST|SV|SR|TX)\b', '', c)):
            continue                                 # '99.00 1,590.00' — the far columns of a row, read apart from it
        rows.append({'desc': d[:160], 'amounts': vals, 'options': _options(vals, c), 'raw': line})
        tail = rows[-1] if re.search(r'(?i)\b(?:ON|FOR|FROM|TO|OF|PER|VIA|AND)$', d) else None
        continue
    return [r for r in rows if r['options']]


def read(lines, max_tries=50000, extra_totals=()):
    """{'rows': [{desc, net, sst, how, raw}], 'total': printed total matched or None, 'validated': bool, 'totals': [...]}

    extra_totals: printed totals read elsewhere on the invoice (e.g. a footer read by another OCR pass)."""
    lines = [x for x in (l if l == PAGE_BREAK else str(l).strip() for l in lines) if x]
    rows = table_rows(lines)
    totals = printed_totals(lines)
    sure = set(_SURE)
    return _solve(rows, totals, grand_totals(lines), max_tries, extra_totals, sure)


def _solve(rows, totals, grands, max_tries=50000, extra_totals=(), sure=()):
    totals = list(totals) + [round(float(t), 2) for t in extra_totals if isinstance(t, (int, float)) and t > 0 and round(float(t), 2) not in totals]
    result = {'rows': [], 'total': None, 'validated': False, 'totals': totals}
    if not rows:
        return result
    choice = None

    def direct(combo):
        s = round(sum(o[0] for o in combo), 2)
        return next((t for t in totals if abs(s - t) <= 0.011), None)

    def matches(combo):
        s = round(sum(o[0] for o in combo), 2)
        hit = next((t for t in totals if abs(s - t) <= 0.011), None)
        if hit is None and any(o[1] for o in combo):
            # amounts + their own taxes = a printed grand total (the NET total line may be unreadable, e.g.
            # '4,277.00' for 1,277.00, or only the total incl. tax is printed)
            g = round(s + sum(o[1] or 0 for o in combo), 2)
            if any(abs(g - x) <= 0.011 for x in list(grands) + list(totals)):
                hit = s
        return hit
    if totals or grands:
        # the reading closest to each row's likeliest amount is wanted: try every row at its first option, then
        # one row at its second option, two rows … (cheapest change first). A full product search finds
        # coincidental sums when a table has many rows.
        found = _cheapest(rows, direct, max_tries)
        if not found:
            found = _cheapest(rows, matches, max_tries)
            if found:
                s_net = round(sum(o[0] for o in found[0]), 2)
                # the grand total settled it, but a printed NET total close by says otherwise: not proved
                if any(abs(t - s_net) > 0.011 and abs(t - s_net) < 0.05 * s_net for t in totals):
                    found = None
        if found:
            choice, result['total'] = found
            result['validated'] = True
        else:
            # a row that is not a charge (a stray line with a number) may be the difference: drop one row at a time
            for skip in range(len(rows)):
                rest = rows[:skip] + rows[skip + 1:]
                if not rest:
                    continue
                found = _cheapest(rest, matches, 20000, max_cost=2)
                if found:
                    rows = rest
                    choice, result['total'] = found
                    result['validated'] = True
                    break
    if not result['validated'] and len(rows) == 1 and len(sure) == 1:
        # one charge on the invoice, and NET + tax = total incl. tax is printed: that NET is the charge
        t = next(iter(sure))
        choice, result['total'], result['validated'] = [(t, None, 'the only charge = printed NET total (NET + tax = total incl. tax)')], t, True
    if result['validated'] and any(str(o[2]).startswith("amount from the row's") for o in (choice or [])):
        result['validated'] = False                  # a row settled by one clue only is not proof
        result['total'] = None
    if result['validated'] and not complete(rows):
        result['validated'] = False                  # printed row numbers have a gap: a row was missed
        result['total'] = None
        result['incomplete'] = True
    if choice is None:
        choice = [r['options'][0] for r in rows]
    result['rows'] = [{'desc': r['desc'], 'net': o[0], 'sst': o[1], 'how': o[2], 'raw': r['raw']} for r, o in zip(rows, choice)]
    return result


PENALTY = (('amount proved', 0), ('amount column', 1), ('printed twice', 1), ('total incl.', 1),
           ('quantity × unit price (amount cell', 1), ("amount from the row's", 2), ('second-last', 3), ('largest', 3))


def _penalty(option):
    how = option[2] if len(option) > 2 else ''
    return next((p for k, p in PENALTY if how.startswith(k)), 2)


def proved(option):
    return (option[2] if len(option) > 2 else '').startswith('amount proved')


def row_number(raw):
    m = re.match(r'^\W{0,3}(?:[A-Za-z]{1,2}\s+)?(\d{1,2})\s?[.)}\]]?\s+\S', str(raw or ''))
    return int(m.group(1)) if m else None


def complete(rows):
    """False when the rows carry printed numbers (1, 2, 3 …) and some numbers in between are missing."""
    nums = [row_number(r['raw']) for r in rows]
    unnumbered = sum(n is None for n in nums)
    nums = [n for n in nums if n is not None]
    if len(nums) < 3 or len(nums) < 0.6 * len(rows):
        return True
    # read in page order; numbering may restart (a new page or a 'DESTINATION CHARGES' section): a smaller number
    # starts a new run. Gaps inside a run are rows that were not read.
    missing, prev = 0, None
    for n in nums:
        if prev is not None and n > prev:
            missing += n - prev - 1
        prev = n
    return missing <= unnumbered                       # a row whose number OCR lost may fill a gap


def _cheapest(rows, matches, max_tries=50000, max_cost=6):
    """(combo, total) whose sum matches a printed total, changing as little as possible from each row's likeliest
    amount. A printed total can settle ONE uncertain cell; it is never allowed to settle two or more at once
    (with many rows a wrong mix can add up by chance) — rows whose own arithmetic proves them may change freely."""
    n = len(rows)
    tries = [0]
    pen = [[_penalty(o) for o in r['options']] for r in rows]

    def combos(budget, start, picked, forced):
        yield picked, forced
        for i in range(start, n):
            for k in range(1, len(rows[i]['options'])):
                if str(rows[i]['options'][k][2]).startswith("amount from the row's"):
                    continue                             # one clue only: may be shown, never used to prove a total
                if not proved(rows[i]['options'][k]) and any(proved(o) for o in rows[i]['options']):
                    continue                             # the row's own arithmetic says otherwise
                c = pen[i][k] if pen[i][k] else 1
                if c > budget:
                    continue
                f = forced + (0 if proved(rows[i]['options'][k]) else 1)
                if f > 1:
                    continue
                picked[i] = k
                yield from combos(budget - c, i + 1, picked, f)
                picked[i] = 0

    found = []
    for picked, forced in combos(max_cost, 0, [0] * n, 0):
        tries[0] += 1
        if tries[0] > max_tries:
            break
        combo = [rows[i]['options'][picked[i]] for i in range(n)]
        hit = matches(combo)
        if hit is not None:
            cost = sum(pen[i][picked[i]] or (1 if picked[i] else 0) for i in range(n))
            found.append((cost, forced, combo, hit))
    if not found:
        return None
    found.sort(key=lambda x: (x[0], x[1]))
    if len(found) > 1 and found[0][0] == found[1][0] and abs(sum(o[0] for o in found[0][2]) - sum(o[0] for o in found[1][2])) < 0.01 \
            and [o[0] for o in found[0][2]] != [o[0] for o in found[1][2]]:
        return None                                      # two different readings fit equally well: not proved
    return found[0][2], found[0][3]


def positional_lines(image, psm=6):
    """Rows rebuilt from word positions (a far-right amount column comes back on its row)."""
    import pytesseract
    import ocr_engine
    d = pytesseract.image_to_data(image, config=f'--psm {psm}', lang='eng', output_type=pytesseract.Output.DICT, timeout=40)
    words = [(d['left'][i], d['top'][i], d['width'][i], d['height'][i], d['text'][i], d['line_num'][i])
             for i in range(len(d['text'])) if str(d['text'][i]).strip()]
    return [' '.join(w[4] for w in row) for row in ocr_engine.rows_from_words(words)]


def best(*readings):
    """The reading to use: a validated one (most rows), else the one whose rows hang together best — most rows whose
    amount is proved by its own printed tax, fewest rows without such proof."""
    ok = [r for r in readings if r and r.get('validated')]
    if ok:
        return max(ok, key=lambda r: len(r['rows']))
    have = [r for r in readings if r and r.get('rows')]
    if not have:
        return readings[0] if readings else None
    def coherence(r):
        proved = sum('proved' in (x.get('how') or '') for x in r['rows'])
        return (proved - 0.5 * (len(r['rows']) - proved), -len(r['rows']))
    return max(have, key=coherence)
