"""V1C·21 — a second, sharper look at every scanned page.

The first OCR pass reads the page at ~170 dpi. Office scanners (e.g. the Apeos copier) store pages at 200 dpi in
black and white, so the first pass even throws detail away. This pass renders the page at 300 dpi and reads it twice:
as running text and as rows rebuilt from word positions. It then
  * finds the supplier when the first pass could not (smudged letterhead);
  * re-reads the invoice number in the supplier's own number format (header_fields), using every reading and the
    number cut out beside its "INVOICE NO" label;
  * fills a missing invoice date;
  * hands both readings to the table check, which keeps whichever adds up to the printed total.
Nothing here guesses: a value is only replaced by one that fits the supplier's format or a printed label.
"""
import re
from collections import Counter
from datetime import datetime, timedelta

import header_fields as HF

DATE_LABELS = r'(?:INVOICE\s+|BILL\s+|DOCUMENT\s+|ISSUE\s+)?DATE\s*:?'


def plausible(date):
    """dd/mm/yyyy from 2020 up to a month from today."""
    try:
        d = datetime.strptime(str(date or ''), '%d/%m/%Y')
    except ValueError:
        return False
    return datetime(2020, 1, 1) <= d <= datetime.now() + timedelta(days=31)

DPI = 300


def render(page, dpi=DPI, max_pixels=12_000_000, colour=False):
    import pymupdf as fitz
    from PIL import Image, ImageOps
    w, h = float(page.rect.width), float(page.rect.height)
    scale = dpi / 72.0
    if w * h * scale * scale > max_pixels:
        scale *= (max_pixels / (w * h * scale * scale)) ** 0.5
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    rgb = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    return (ImageOps.grayscale(rgb), rgb) if colour else ImageOps.grayscale(rgb)


def ink_dropout(rgb):
    """1C23: the printed invoice is black; the RECEIVED stamp, the INVOICE CERTIFICATION box, ticks and handwriting
    are blue / red / green ink. Coloured pixels become paper, so the print under a stamp can be read.
    Returns None for a black-and-white scan (nothing to remove). Pillow only."""
    from PIL import Image, ImageChops, ImageOps
    hsv = rgb.convert('HSV')
    _, sat, val = hsv.split()
    ink = ImageChops.multiply(sat.point(lambda v: 255 if v > 60 else 0), val.point(lambda v: 255 if v > 35 else 0))
    if not ink.getbbox():
        return None
    ink = ink.filter(__import__('PIL.ImageFilter', fromlist=['MaxFilter']).MaxFilter(3))   # the soft edge of a pen line too
    grey = ImageOps.grayscale(rgb)
    return Image.composite(Image.new('L', grey.size, 255), grey, ink)


def dropout_header_lines(rgb, normalized):
    """Lines of the top part of the page read with the coloured ink removed ([] for a black-and-white page)."""
    import pytesseract
    clean = ink_dropout(rgb)
    if clean is None:
        return []
    top = clean.crop((0, 0, clean.width, int(clean.height * 0.42)))
    text = pytesseract.image_to_string(top, config='--psm 6', lang='eng', timeout=40)
    return [normalized(x) for x in text.splitlines() if normalized(x)]


def read(page, normalized):
    """{'image', 'lines', 'pos', 'words'} for one PDF page (raises when Tesseract is unavailable)."""
    import pytesseract
    import ocr_engine
    img, rgb = render(page, colour=True)
    # 1C23: the two full-page readings run side by side (two single-threaded Tesseract processes), and the header
    # once more with the stamps / ticks / handwriting (coloured ink) removed
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_text = pool.submit(pytesseract.image_to_string, img, config='--psm 4', lang='eng', timeout=60)
        f_data = pool.submit(pytesseract.image_to_data, img, config='--psm 6', lang='eng', output_type=pytesseract.Output.DICT, timeout=60)
        f_drop = pool.submit(dropout_header_lines, rgb, normalized)
        text, d = f_text.result(), f_data.result()
        try:
            dropout = f_drop.result()
        except Exception:
            dropout = []
    words = [(d['left'][i], d['top'][i], d['width'][i], d['height'][i], d['text'][i], d['line_num'][i])
             for i in range(len(d['text'])) if str(d['text'][i]).strip()]
    pos = [' '.join(w[4] for w in row) for row in ocr_engine.rows_from_words(words)]
    return {'image': img, 'text': text,
            'lines': [normalized(x) for x in text.splitlines() if normalized(x)],
            'pos': [normalized(x) for x in pos if normalized(x)],
            'dropout': dropout,
            'words': [w[:5] for w in words]}


def blurred_lines(image, normalized):
    import pytesseract
    from PIL import ImageFilter
    text = pytesseract.image_to_string(image.filter(ImageFilter.GaussianBlur(1.2)), config='--psm 6', lang='eng', timeout=60)
    return [normalized(x) for x in text.splitlines() if normalized(x)]


LABEL_LINE = re.compile(r'\b(?:INVOICE|INV|BILL|DEBIT\s+NOTE|CREDIT\s+NOTE|DOCUMENT)\s*(?:NO|NUMBER|#)\b|\bNO\s*[.:]', re.I)


def number_settles_date(short, ref, date, votes, future):
    """V1C22: the invoice number's year-month (IVL-2609/… = September 2026) settles two date cases.

    · a tie: the readings split evenly between two dates (24/08/2026 twice, 24/09/2026 twice) — the one whose
      month and year the number carries wins;
    · only the year is impossible (30/07/2028 on every reading of a 2026 invoice) — when at least three readings
      agree on day and month, the number's month is the same, and the year differs only by look-alike digits
      (8 for 6), the number's year is used.
    Returns (date, warning) or None. Nothing is changed without the number agreeing."""
    yymm = HF.yymm(short, ref)
    if len(yymm) != 4:
        return None
    yy, mm = yymm[:2], yymm[2:]
    if date and votes:
        best = max(votes.values())
        if votes.get(date, 0) >= best and not (date[8:10] == yy and date[3:5] == mm):
            tied = [d for d, v in votes.items() if v >= best and d != date and d[8:10] == yy and d[3:5] == mm]
            if len(tied) == 1:
                return tied[0], ('Invoice date readings were split between %s and %s; %s matches the invoice number %s '
                                 '— check the date' % (date, tied[0], tied[0], ref))
            # 1C28: the strongest date rests on one reading only and its month is not the number's ("24/03/2026" for
            # IVL-2609/…), while one other reading is (24/09/2026 from a bent "2410912026"): the number settles it.
            # Several readings that agree still decide on their own.
            agree = [d for d in votes if d != date and d[8:10] == yy and d[3:5] == mm]
            if len(agree) == 1 and date[8:10] == yy and votes.get(date, 0) <= 1:
                return agree[0], ('Invoice date readings were %s and %s; %s matches the invoice number %s — check the date'
                                  % (date, agree[0], agree[0], ref))
    if not date and future:
        dm, n = Counter(), Counter()
        for d, v in future.items():
            dm[d[:5]] += v
        top, weight = dm.most_common(1)[0]
        years = {d[6:] for d in future if d[:5] == top}
        if weight >= 1.5 and len(dm) == 1 and len(years) == 1 and top[3:5] == mm:
            have = years.pop()[2:]
            if have != yy and all(a == b or (a, b) in HF.LOOK_ALIKE for a, b in zip(have, yy)):
                fixed = '%s/20%s' % (top, yy)
                if plausible(fixed):
                    return fixed, ('Invoice date read as %s/20%s (a year that cannot be); the invoice number %s says '
                                   '20%s — check the date' % (top, have, ref, yy))
    return None


_MON = ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')


def _printed_whole(date, evidence):
    """True when the dd/mm/yyyy date stands on its evidence line with real separators (11/02/2026, 12-DEC-26)."""
    m = re.match(r'^(\d{2})/(\d{2})/(\d{4})$', str(date or ''))
    if not m:
        return False
    d, mo, y = m.groups()
    day = r'0?' + str(int(d)) if d.startswith('0') else d
    mon = '(?:%s|%s|%s)' % (mo, str(int(mo)), _MON[int(mo) - 1])
    return bool(re.search(r'(?<!\d)%s\s*[/.\-]\s*%s\s*[/.\-]\s*(?:%s|%s)(?!\d)' % (day, mon, y, y[2:]), str(evidence), re.I))


def improve_header(parsed, hr, first_lines, detect_supplier, detect_invoice_ref, detect_dates):
    """Better supplier / invoice number / date from the 300 dpi reading. Returns a list of what changed."""
    changed = []
    lines = hr['lines']
    if not parsed.get('supplierShort'):
        name, short, ev = detect_supplier(lines)
        if not short:
            name2, short2, ev2 = detect_supplier(hr['pos'])
            if short2:
                name, short, ev = name2, short2, ev2
        if short:
            parsed['supplier'], parsed['supplierShort'] = name, short
            parsed['supplierEvidence'] = ev + ' (300 dpi re-read)'
            changed.append('supplier')
    short = parsed.get('supplierShort') or ''
    # invoice date: every reading votes; a date that cannot be right (a future year) does not count
    votes = Counter()
    future = Counter()                                # V1C22: whole dates whose only fault is the year
    first_date = parsed.get('invoiceDate') or ''
    def vote(src, weight=1):
        d = detect_dates(src, short).get('invoiceDate')
        if plausible(d):
            votes[d] += weight
        elif d:
            future[d] += weight
    vote(first_lines)
    # 1C28: the two 300 dpi readings come from one image; when both had to piece the date together from the same bent
    # text ("DATE 21102/2026" twice: a slash read as 1) that is one reading, not two votes against a clean
    # "DATE 11/02/2026". Two clean readings ("12-DEC-26" twice) still count twice.
    f1, f2 = detect_dates(lines, short), detect_dates(hr['pos'], short)
    d1, d2 = f1.get('invoiceDate'), f2.get('invoiceDate')
    e1, e2 = ((f.get('dateEvidence') or {}).get('invoiceDate') or '' for f in (f1, f2))
    bent_twice = bool(d1) and d1 == d2 and not _printed_whole(d1, e1) and not _printed_whole(d2, e2)
    vote(lines)
    if not bent_twice:
        vote(hr['pos'])
    if hr.get('dropout'):
        vote(hr['dropout'])
    crop = HF.label_crop(hr['image'], hr['words'], DATE_LABELS, width=0.22)
    if crop is not None:
        from invoice_scanner import ddmmyyyy
        for raw in [HF.read_crop(crop, '0123456789/-.ABCDEFGHIJKLMNOPQRSTUVWXYZ ')] + HF.read_crop_variants(crop, '0123456789/-.'):
            raw = raw.strip(' .-:')
            if not re.fullmatch(r'\d{2}[/.-](?:\d{2}|[A-Z]{3})[/.-]\d{4}', raw):
                continue                             # a cut-out must read as a whole date, nothing missing or extra
            d = ddmmyyyy(raw)
            if plausible(d):
                votes[d] += 0.5
            elif d:
                future[d] += 0.5
    if votes:
        top = max(votes, key=lambda d: (votes[d], d == first_date))
        if top != first_date and (votes[top] > votes.get(first_date, 0) or not plausible(first_date)):
            parsed['invoiceDate'] = top
            changed.append('invoiceDate')
    parsed['_dateVotes'] = votes.get(parsed.get('invoiceDate') or '', 0)
    if len(votes) > 1:
        # 1C28: the readings disagree (a stamp over the date): say so instead of trusting one silently
        parsed.setdefault('ocrWarnings', []).append('Invoice date readings disagree (%s) — check the date on the PDF'
                                                     % ' / '.join(sorted(votes)))
        parsed['invoiceDateUncertain'] = True
    if HF.shapes(short):
        date = parsed.get('invoiceDate') or ''
        readings = [parsed.get('invoiceRef') or '']
        readings.append(detect_invoice_ref(lines, short)[0])
        readings.append(detect_invoice_ref(hr['pos'], short)[0])
        for src in (first_lines[:45], lines[:45], hr['pos'][:45]):
            readings += [l for l in src if LABEL_LINE.search(l)][:6]
        # 1C23: the header with the coloured ink removed — the number under a RECEIVED stamp
        drop = hr.get('dropout') or []
        if drop:
            readings.append(detect_invoice_ref(drop, short)[0])
            readings += [l for l in drop if LABEL_LINE.search(l) or re.search(r'\bINVOICE\b', l, re.I)][:6]
        ref, how = HF.best_ref(short, readings, date)
        crop = HF.label_crop(hr['image'], hr['words'], HF.LABELS)
        if crop is not None:
            # the number cut out beside its label and read several ways: each reading votes
            ref, how = HF.best_ref(short, readings + [HF.read_crop(crop, HF.WHITELIST)] + HF.read_crop_variants(crop, HF.WHITELIST), date)
        if ref:
            fixed = number_settles_date(short, ref, parsed.get('invoiceDate') or '', votes, future)
            if fixed:
                parsed['invoiceDate'], why = fixed
                parsed.setdefault('ocrWarnings', []).append(why)
                if 'invoiceDate' not in changed:
                    changed.append('invoiceDate')
                date = parsed['invoiceDate']
        if ref and date:
            yymm = HF.yymm(short, ref)
            if len(yymm) == 4 and yymm[:2] == date[8:10] and yymm[2:] != date[3:5] and \
                    all(a == b or (a, b) in HF.LOOK_ALIKE for a, b in zip(yymm[2:], date[3:5])):
                parsed.setdefault('ocrWarnings', []).append(
                    'Invoice number %s says month %s but the date reads %s — check both on the PDF' % (ref, yymm[2:], date))
        if ref:
            parsed['invoiceRefShare'] = round(HF.LAST_SHARE[0], 2)   # how many readings agreed (for joining pages)
        old = parsed.get('invoiceRef') or ''
        dm = re.match(r'^(\d{2})/(\d{2})/(\d{4})$', str(date or ''))
        if ref and old and ref != old and dm and short in HF.YYMM_AT and HF.fits(short, old):
            # 1C23: never swap a number that agrees with the invoice date (IV/2608/… on 23/08/2026) for one that does not
            want = dm.group(3)[2:] + ('' if short in HF.YY_ONLY else dm.group(2))
            if HF.yymm(short, old) == want and HF.yymm(short, ref) != want:
                ref = old
        if ref and ref != old:
            parsed['invoiceRef'] = ref
            parsed['invoiceRefEvidence'] = 'Invoice number in %s\'s format (%s)%s' % (
                short, how, '; first reading was "%s"' % old if old else '')
            changed.append('invoiceRef')
        elif old and not ref and not HF.fits(short, old):
            parsed.setdefault('ocrWarnings', []).append(
                'Invoice number "%s" does not look like a %s number — check it on the PDF' % (old, short))
    parsed.pop('_dateVotes', None)
    return changed
