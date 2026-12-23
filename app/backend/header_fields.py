"""V1C·21 — invoice number and date that are right, not just "something that looks like one".

Every supplier prints its invoice numbers the same way (Unimaju IVL-2609/124, CNC I29561IN / E67892IN,
FM Global 01PAGIN26023553S …). OCR on a 200 dpi office scan bends them: IVL- becomes WL-, IML-, TVL-, the slash
disappears or turns into a 1, a 6 becomes an 8. So:
  1. each supplier's number has a pattern (SHAPES); OCR slips are mapped back onto it (O→0 in a digit place …);
  2. many suppliers put the year and month in the number (IVL-2609/… is September 2026): when the invoice date
     is known and the number's year-month differs only by look-alike digits (8↔6, 9↔0 …) the date decides;
  3. several readings are compared — the first OCR pass, a 300 dpi pass, and the number cut out next to its
     "INVOICE NO" label and read again on its own — and the one that fits the pattern (most often) wins.
A number that fits no pattern is kept as read, with a warning; nothing is invented.
"""
import re
from collections import Counter

import fast_filter

# '#' = a digit; other characters are printed as they are. Several shapes per supplier when they have several kinds.
SHAPES = {  # noqa
    'QEL': ['QELF#########'], 'WHM': ['WHM#######'], 'LUX': ['L-INV########'], 'CARELINK': ['IN-####-###'],
    'LINKS': ['PK #####'], 'UNIMAJU': ['IVL-####/###'], 'VANGUARD': ['#####'], 'ENG THAI': ['ET####/D###', 'ET####/####'],
    'CLS': ['IV/####/###'], 'TROPICANA': ['DN-######'], 'CNC': ['I#####IN', 'E#####IN', 'E####CN'], 'FTL': ['######'],
    'FM GLOBAL': ['01PAGIN########S'], 'NHS': ['NHS-####'], 'ENSIGN': ['YID########'], 'ALLIANZ': ['STDN##############'],
}
# where the year-month sits in the digits of the number (index of YY in the digit string), when it does
YYMM_AT = {'QEL': 0, 'WHM': 0, 'LUX': 0, 'CARELINK': 0, 'UNIMAJU': 0, 'ENG THAI': 0, 'CLS': 0, 'ENSIGN': 0,
           'ALLIANZ': 0, 'FM GLOBAL': 0}
YY_ONLY = {'FM GLOBAL'}
TO_DIGIT = str.maketrans({'O': '0', 'Q': '0', 'D': '0', 'U': '0', 'I': '1', 'L': '1', '|': '1', '!': '1', 'T': '1',
                          'J': '1', 'S': '5', '$': '5', '§': '5', 'B': '8', 'Z': '2', 'G': '6', 'A': '4', 'g': '9',
                          'o': '0', 'l': '1', 'i': '1', 's': '5', 'b': '6', 'z': '2', 'q': '9'})
LOOK_ALIKE = {('6', '8'), ('8', '6'), ('9', '0'), ('0', '9'), ('0', '8'), ('8', '0'), ('5', '6'), ('6', '5'),
              ('3', '8'), ('8', '3'), ('1', '7'), ('7', '1'), ('2', '7'), ('7', '2'), ('6', '0'), ('0', '6'),
              ('9', '8'), ('8', '9'), ('5', '8'), ('8', '5'), ('4', '1'), ('1', '4')}


def shapes(short):
    return SHAPES.get(str(short or '').upper(), [])


def fits(short, ref):
    return any(_match(s, ref) for s in shapes(short))


def _match(shape, ref):
    rx = '^' + ''.join(r'\d' if c == '#' else re.escape(c) for c in shape) + '$'
    return bool(re.match(rx, str(ref or '')))


DC = r'[0-9OQDUILTJ|!SBZGA$§]'
LIKE = {'0': '[0OQD]', '1': '[1IL|!]', '/': r'[/\\|I1L7]', '-': r'[-.~_]', ' ': r'\s', 'I': '[I1L|!T]', 'O': '[O0QD]',
        'S': '[S5$8]', 'N': '[NH]', 'D': '[D0O]', 'V': '[VWU]', 'L': '[L1I|]', 'T': '[T7I1Y]', 'E': '[EF]'}


def _tolerant(literal, optional=True):
    out = ''
    for c in literal:
        cls = LIKE.get(c, re.escape(c) if not c.isalpha() else '[A-Z]')
        out += '(?:%s)%s' % (cls, '?' if optional else '')
    return out


def _shape_rx(shape):
    parts = re.split(r'(#+)', shape)
    rx = ''
    if parts[0]:
        rx += '(' + _tolerant(parts[0]) + r')[\s:.]*'
    else:
        rx += '()'
    for k, part in enumerate(parts[1:]):
        if part.startswith('#'):
            rx += '(%s{%d})' % (DC, len(part))
        elif k < len(parts) - 2:
            rx += r'\s?' + _tolerant(part) + r'\s?'
        elif part:
            rx += r'\s?(' + _tolerant(part) + ')'
    return rx


def _candidates(shape, text):
    """Every way the shape lines up with the text: (cost, start, digit groups)."""
    rx = re.compile(_shape_rx(shape))
    ngroups = shape.count('#') and len(re.findall('#+', shape))
    out = []
    for i in range(len(text)):
        if i and text[i - 1].isdigit():
            continue
        m = rx.match(text, i)
        if not m:
            continue
        groups = m.groups()
        lead = groups[0] or ''
        digits = groups[1:1 + ngroups]
        if m.end() < len(text) and text[m.end()].isdigit():
            continue
        mapped = [g.translate(TO_DIGIT) for g in digits]
        if not all(d.isdigit() for d in mapped):
            continue
        letters = sum(not c.isdigit() for g in digits for c in g)
        missing = len(re.sub(r'[^A-Z0-9]', '', re.match(r'^[^#]*', shape).group(0))) - len(re.sub(r'[^A-Z0-9|!]', '', lead))
        tail = re.search(r'[^#]*$', shape).group(0)
        tail_got = groups[1 + ngroups] if len(groups) > 1 + ngroups else ''
        tail_missing = len(tail.strip()) - len((tail_got or '').strip()) if tail.strip() else 0
        out.append((letters * 2 + max(0, missing) + tail_missing * 2, i, mapped))
    return sorted(out)


def fit(short, raw, date=''):
    """The supplier's invoice number read from `raw` (OCR text at / near the number), or ''."""
    return fit_cost(short, raw, date)[0]


def fit_cost(short, raw, date=''):
    """(number, cost): cost 0 = every printed letter and digit matched, higher = more OCR slips mapped."""
    text = ' ' + str(raw or '').upper().replace('£', 'E').replace('€', 'E') + ' '
    best = None
    for shape in shapes(short):
        if shape.endswith('CN') and 'CN' not in text:
            continue
        for cost, start, digits in _candidates(shape, text):
            ref = _build(shape, digits)
            if short == 'CNC' and not shape.endswith('CN'):
                # CNC: import bills run I29xxx, export E6xxxx; an E printed right before the digits says export too
                export = digits[0][0] == '6'
                if export != shape.startswith('E'):
                    continue
            if short == 'ENG THAI' and ('/D' in shape) != bool(re.search(r'/\s?D', text)):
                continue
            if short == 'VANGUARD' and not ref.startswith('2'):
                continue
            if best is None or cost < best[0]:
                best = (cost, ref)
            break
    return (_date_fix(short, best[1], date), best[0]) if best else ('', 99)


def _build(shape, digits):
    out, k = [], 0
    for part in re.split(r'(#+)', shape):
        if part.startswith('#'):
            d = digits[k]
            out.append(d[-len(part):] if len(d) >= len(part) else d)
            k += 1
        else:
            out.append(part)
    return ''.join(out)


def date_fix(short, ref, date, strict=True):
    return _date_fix(short, ref, date, strict)


def _date_fix(short, ref, date, strict=True):
    """Year-month inside the number vs the invoice date: fix look-alike digits only, never a real difference."""
    if short not in YYMM_AT or not ref:
        return ref
    m = re.match(r'^(\d{2})/(\d{2})/(\d{4})$', str(date or ''))
    if not m:
        # no date read: only a year that cannot be (later than this year) is corrected, from today's year
        from datetime import datetime
        yy = '%02d' % (datetime.now().year % 100)
        digits = re.sub(r'\D', '', ref)
        start = 2 if short == 'FM GLOBAL' else YYMM_AT[short]
        have = digits[start:start + 2]
        if len(have) == 2 and have > yy and all(a == b or (a, b) in LOOK_ALIKE for a, b in zip(have, yy)):
            digits = digits[:start] + yy + digits[start + 2:]
            it = iter(digits)
            return ''.join(next(it) if c.isdigit() else c for c in ref)
        return ref
    want = m.group(3)[2:] + ('' if short in YY_ONLY else m.group(2))
    digits = re.sub(r'\D', '', ref)
    start = YYMM_AT[short]
    if short == 'FM GLOBAL':
        start = 2                          # 01PAGIN|26|…: the digits of '01PAGIN26…' are 0,1,2,6…
    have = digits[start:start + len(want)]
    if have == want or len(have) != len(want):
        return ref
    # a year-month that can exist is kept as printed (the date may be the misread one); only an impossible one
    # (year 28 on a 2026 invoice, month 13) is corrected from the date
    fixed = list(have)
    # year: an impossible year (28 on a 2026 invoice) is corrected when the digits look alike
    if have[:2] != want[:2] and all(a == b or (a, b) in LOOK_ALIKE for a, b in zip(have[:2], want[:2])) \
            and (strict is False or int(have[:2]) > int(want[:2])):
        fixed[:2] = want[:2]
    # month: only an impossible month (00, 13 …), or when asked (the date was read the same way twice)
    if len(have) >= 4 and have[2:4] != want[2:4]:
        mm = int(have[2:4])
        if (not 1 <= mm <= 12 or strict is False) and all(a == b or (a, b) in LOOK_ALIKE for a, b in zip(have[2:4], want[2:4])):
            fixed[2:4] = want[2:4]
    fixed = ''.join(fixed)
    if fixed == have:
        return ref
    digits = digits[:start] + fixed + digits[start + len(fixed):]
    it = iter(digits)
    return ''.join(next(it) if c.isdigit() else c for c in ref)


def yymm(short, ref):
    """'2609' from IVL-2609/124 (year and month inside the number), or ''."""
    if short not in YYMM_AT:
        return ''
    digits = re.sub(r'\D', '', str(ref or ''))
    start = 2 if short == 'FM GLOBAL' else YYMM_AT[short]
    return digits[start:start + (2 if short in YY_ONLY else 4)]


def best_ref(short, readings, date=''):
    """(ref, how) from several raw readings (strings): the cleanest fit first (fewest OCR slips mapped), then the
    value read most often."""
    best, counts = {}, Counter()
    for r in readings:
        if not r:
            continue
        r = re.sub(r'\b[B8][1I][0O]-?\d{4}-?\d{6,8}\b', ' ', str(r))   # 1C23: the SST registration no. is never the invoice no.
        value, cost = fit_cost(short, r, date)
        if value:
            best[value] = min(best.get(value, 99), cost)
            counts[value] += 1
    m0 = re.match(r'^(\d{2})/(\d{2})/(\d{4})$', str(date or ''))
    if m0 and short in YYMM_AT and short not in YY_ONLY:
        # a number whose year-month cannot exist (IV/1844/… read from the B/L number) is not this invoice's number
        yy = int(m0.group(3)[2:])
        for v in list(best):
            ym = yymm(short, v)
            if len(ym) == 4 and not (1 <= int(ym[2:]) <= 12 and yy - 1 <= int(ym[:2]) <= yy):
                best.pop(v); counts.pop(v, None)
    if not best:
        return '', ''
    # 1C23: suppliers that print the year-month in the number (IV/2608/…): a reading that agrees with the invoice date
    # wins over one that does not (a stamp over the number, or the B/L number beside it, reads as a wrong number)
    m = re.match(r'^(\d{2})/(\d{2})/(\d{4})$', str(date or ''))
    if m and short in YYMM_AT and len(best) > 1:
        want = m.group(3)[2:] + ('' if short in YY_ONLY else m.group(2))
        agree = {v for v in best if yymm(short, v) == want}
        if agree:
            for v in best:
                if v not in agree:
                    best[v] += 3
    value = min(best, key=lambda v: (best[v], -counts[v]))
    LAST_SHARE[0] = counts[value] / max(1, sum(counts.values()))
    return value, 'read %d of %d times in the supplier\'s number format' % (counts[value], sum(counts.values()))


LAST_SHARE = [0.0]


# ------------------------------------------------------------------ cutting a field out next to its label
def label_crop(image, words, label_rx, width=0.34, below=False, top=0.45):
    """Picture of the value printed right of (or under) a label, e.g. 'INVOICE NO' — in the page header only, and
    not a 'DUE DATE' / 'ETA DATE' / 'PRINT DATE'."""
    W, H = image.size
    for i in range(len(words)):
        if words[i][1] > top * H:
            continue
        if i and re.fullmatch(r'(?i)DUE|ETA|ETD|PRINT|DELIVERY|ISSUE[D]?|EXPIRY|SHIP(?:MENT)?|ARRIVAL|DEPARTURE|LOADING|INVOICE\s*DUE|SST|GST|TIN|SSM|BRN|REG\.?|A/C|ACCOUNT|TEL|FAX|CO\.?|ROC|B/L|D/O|PO', str(words[i - 1][4])) \
                and abs(words[i - 1][1] - words[i][1]) < words[i][3]:
            continue
        for j in (1, 2, 3):
            seq = words[i:i + j]
            if len(seq) < j:
                continue
            text = ' '.join(w[4] for w in seq)
            if not re.fullmatch(label_rx, text, re.I):
                continue
            if any(abs(w[1] - seq[0][1]) > seq[0][3] for w in seq):
                continue
            x1 = max(w[0] + w[2] for w in seq)
            y0 = min(w[1] for w in seq)
            h = max(w[3] for w in seq)
            if below:
                box = (max(0, seq[0][0] - h), y0 + h, min(W, seq[0][0] + int(width * W)), min(H, y0 + int(3.2 * h)))
            else:
                box = (x1 + 2, max(0, y0 - int(.45 * h)), min(W, x1 + int(width * W)), min(H, y0 + int(1.5 * h)))
            if box[2] - box[0] > 10 and box[3] - box[1] > 6:
                return image.crop(box)
    return None


def read_crop(crop, whitelist=None):
    import pytesseract
    from PIL import Image
    if crop is None:
        return ''
    g = crop.convert('L')
    g = g.resize((g.width * 2, g.height * 2), Image.LANCZOS)
    cfg = '--psm 7' + (' -c tessedit_char_whitelist=' + whitelist if whitelist else '')
    try:
        return pytesseract.image_to_string(g, config=cfg, timeout=8).strip()
    except Exception:
        return ''


def read_crop_variants(crop, whitelist=None):
    """The same cut-out read several ways (enlarged 2-4x, black/white, strokes thinned) — small print on a
    200 dpi office scan reads differently each way; the readings are voted on by the caller."""
    import pytesseract
    from PIL import Image, ImageFilter, ImageOps
    if crop is None:
        return []
    import os
    from concurrent.futures import ThreadPoolExecutor
    g0 = crop.convert('L')
    cfg = '--psm 7' + (' -c tessedit_char_whitelist=' + whitelist if whitelist else '')

    def one(variant):
        sc, thin = variant
        g = g0.resize((g0.width * sc, g0.height * sc), Image.LANCZOS).point(lambda v: 255 if v > 128 else 0)
        if thin:
            g = g.filter(fast_filter.MaxFilter(thin))
        try:
            return pytesseract.image_to_string(ImageOps.expand(g, 20, 255), config=cfg, timeout=6).strip()
        except Exception:
            return None
    # 1C23: the six readings run side by side (each Tesseract is its own single-threaded process) — the same
    # readings in the same order, in a third of the time; fewer side by side inside a multi-page batch worker
    side = 2 if os.environ.get('BM_OCR_PREFETCH') == '0' else 3
    # 1C50: three readings first; when all three read the same, the other three would only repeat it — the three are
    # counted twice (the same weight in the vote as six agreeing readings) and three Tesseract runs are saved
    with ThreadPoolExecutor(max_workers=side) as pool:
        first = list(pool.map(one, ((3, 0), (4, 0), (3, 3))))
        if all(first) and len({re.sub(r'\s+', '', x.upper()) for x in first}) == 1:
            return first + first
        got = first + list(pool.map(one, ((4, 3), (2, 3), (4, 5))))
    return [x for x in got if x is not None]


def page_words(image):
    import pytesseract
    d = pytesseract.image_to_data(image, config='--psm 11', output_type=pytesseract.Output.DICT, timeout=40)
    return [(d['left'][i], d['top'][i], d['width'][i], d['height'][i], d['text'][i])
            for i in range(len(d['text'])) if str(d['text'][i]).strip()]


WHITELIST = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-/ '
LABELS = r'(?:TAX\s+)?INVOICE\s*(?:NO|NUMBER)\.?\s*:?|INV\.?\s*NO\.?\s*:?|BILL\s*NO\.?\s*:?|NO\.?\s*:?|DEBIT\s*NOTE\s*NO\.?\s*:?'


# ── V1C22: numbers checked against the other invoices of the same supplier in the same scan ──
def _ymd(date):
    m = re.match(r'^(\d{2})/(\d{2})/(\d{4})$', str(date or ''))
    return (m.group(3), m.group(2), m.group(1)) if m else None


def _series(short, ref):
    """(series key, running number) for numbers that count up: CNC I29853IN -> (('CNC','I#####IN'), 29853)."""
    for shape in shapes(short):
        if not _match(shape, ref):
            continue
        digits = re.sub(r'\D', '', ref)
        if short in YYMM_AT:
            start = YYMM_AT[short] + (2 if short in YY_ONLY else 4)
            if short == 'FM GLOBAL':
                start = 4
            prefix, count = digits[:start], digits[start:]
            return (short, shape, prefix), int(count) if count else None
        return (short, shape, ''), int(digits) if digits else None
    return None, None


def _one_digit_variants(ref):
    """Every number that differs from ref by one look-alike digit."""
    out = []
    for i, c in enumerate(ref):
        if not c.isdigit():
            continue
        for a, b in LOOK_ALIKE:
            if a == c:
                out.append(ref[:i] + b + ref[i + 1:])
    return out


def series_check(invoices):
    """Check each invoice number against the supplier's other invoices in the same PDF.

    Running numbers follow the date: CNC I29813IN on 11/09 comes before I29853IN on 30/09, so a page read as
    I29873IN dated 11/09 cannot be right while I29871IN is dated 30/09. (Numbers with a year-month inside, such as
    IVL-2609/1xx, are compared only with numbers of the same year-month.)
    The invoice that clashes with the most others is looked at first:
    · exactly one look-alike digit change makes it fit → it is changed, the warning says so, and the rest is
      checked again;
    · otherwise nothing is changed and every invoice still out of line gets a warning to check number and date.
    At least two other numbers of the same series with a date are needed. Returns the number of invoices flagged."""
    by_supplier = {}
    for doc in invoices:
        short = str(doc.get('supplierShort') or '').upper()
        if short in SHAPES and doc.get('invoiceRef') and _ymd(doc.get('invoiceDate')):
            by_supplier.setdefault(short, []).append(doc)
    flagged = 0
    for short, docs in by_supplier.items():
        if len(docs) < 3:
            continue

        def clashes(doc, candidate):
            key, num = _series(short, candidate)
            if key is None or num is None:
                return None
            day = _ymd(doc['invoiceDate'])
            same = [(d, _ymd(d['invoiceDate']), _series(short, d['invoiceRef'])) for d in docs if d is not doc]
            same = [(d, when, s[1]) for d, when, s in same if s[0] == key and s[1] is not None]
            if len(same) < 2:
                return None
            return [d for d, when, num2 in same
                    if num2 == num or (when < day and num2 > num) or (when > day and num2 < num)]

        for _ in range(len(docs)):
            counts = [(len(clashes(d, d['invoiceRef']) or []), i) for i, d in enumerate(docs)]
            worst = max(counts)[0]
            if not worst:
                break
            leaders = [docs[i] for n, i in counts if n == worst]
            if len(leaders) != 1:
                break
            doc = leaders[0]
            good = sorted({v for v in _one_digit_variants(doc['invoiceRef']) if clashes(doc, v) == []})
            if len(good) != 1:
                break
            doc['ocrWarnings'] = list(doc.get('ocrWarnings') or []) + [
                'Invoice number read as %s; changed to %s, the only look-alike reading that fits %s\'s other '
                'invoice numbers and dates in this PDF — check the number' % (doc['invoiceRef'], good[0], short)]
            doc['invoiceRef'] = good[0]
            doc['invoiceRefNeedsCheck'] = True
            flagged += 1
        for doc in docs:
            bad = clashes(doc, doc['invoiceRef'])
            if not bad:
                continue
            seen = ', '.join('%s dated %s' % (d['invoiceRef'], d['invoiceDate']) for d in bad[:2])
            doc['ocrWarnings'] = list(doc.get('ocrWarnings') or []) + [
                'Invoice number %s dated %s does not line up with %s in this PDF (%s numbers go up with the '
                'date) — check the number and the date on the PDF' % (doc['invoiceRef'], doc['invoiceDate'], seen, short)]
            doc['invoiceRefNeedsCheck'] = True
            flagged += 1
    return flagged
