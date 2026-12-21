"""V164F: read a supplier's quotation document page by page, keeping its layout.

A supplier quotation is often 5–6 pages: letterhead, customer and cargo details, one or more rate
tables (sometimes one price column per container size), optional charges, terms & conditions and
bank details. This module does NOT decide what a fee is. It only returns every printed line with
its cells and their horizontal position, so the reviewer's screen (quote_doc_parser.js) can read
the tables column by column and show where each fee came from (page, line).

Text PDFs are read from the text layer. 1C87: pages without text (scans, photos) are read by Claude first (the quick
model, ai_page_reader — the same month's page allowance as the invoices); Tesseract reads a page only when Claude is not
used for it (not set up, the month's pages used, or no answer).
Excel / CSV sheets come back in the same shape (one "page" per sheet, one cell per column).
"""
import hashlib
import io
import os
import re
import threading
from collections import OrderedDict

MAX_PAGES = 12
_DATA_CACHE = OrderedDict()
_DATA_LOCK = threading.Lock()


def _image_data(img, config):
    """pytesseract.image_to_data, remembered by picture content (the same page scanned again is instant)."""
    import pytesseract
    key = (hashlib.md5(img.tobytes()).hexdigest(), img.size, img.mode, config)
    with _DATA_LOCK:
        hit = _DATA_CACHE.get(key)
    if hit is not None:
        return hit
    d = pytesseract.image_to_data(img, config=config, output_type=pytesseract.Output.DICT)
    with _DATA_LOCK:
        _DATA_CACHE[key] = d
        while len(_DATA_CACHE) > 48:
            _DATA_CACHE.popitem(last=False)
    return d


def _mean_conf(d):
    c = []
    for t, v in zip(d.get('text', []), d.get('conf', [])):
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if v >= 0 and str(t).strip():
            c.append(v)
    return (sum(c) / len(c) if c else 0.0), len(c)
MAX_LINES_PER_PAGE = 400


def _clean(t):
    return re.sub(r'\s+', ' ', str(t or '')).strip()


# 1C23: typical OCR slips on quotation pictures (dark table headers, small print)
_OCR_FIX = [
    (re.compile(r'\b(?![Bb][Ii][Ll][Ll]\b)[A-Za-z|\[\]]{2,6}\s+[Oo0][Ff]\s+(?=[Ll]ading\b)'), 'Bill Of '),
    (re.compile(r'\((MYR|USD|SGD|RM)[A-Z0-9]{0,4}[)\]]?(?:\s+[A-Z]?[\]|])?'), r'(\1)'),
    (re.compile(r'\b(\d{1,2})93\s+(?=(GST|SST|tax|service tax)\b)', re.I), r'\1% '),
    # 1C27: "AM 18.00" / "RN 18.00" before a price is RM (a time is written "10.00 AM", the other way round)
    (re.compile(r'(?<![A-Za-z])(?:AM|RN|BM|RW|HM|PM)(?=\s?\d[\d,]*[.,]\d{2}\b)'), 'RM'),
    (re.compile(r'(?<![A-Za-z])(?:MYB|MVR|NYR|MYA)(?=\s?\d)'), 'MYR'),
    # "« 4 =" / "X 4 =": the multiplication sign of "RM 30.00 / CBM x 4 = RM 120.00"
    (re.compile(r'(?<=[A-Za-z0-9])\s+[«»×xX%]\s*(?=\d{1,4}\s*=)'), ' x '),
    # "W/M" read as "W™M", "wM", "W1M"; "/ bl" read as "/ bi"
    (re.compile(r'(?<![A-Za-z])[Ww]\s?[™/|lI1\\]?\s?[Mm](?![A-Za-z])'), 'W/M'),
    (re.compile(r'(/\s*)[bB][iI1|](?![A-Za-z])'), r'\1BL'),
    # "RM 7,00 / M3": a decimal point read as a comma (a thousands comma has three digits after it)
    (re.compile(r'(?<=\d),(?=\d{2}(?!\d))'), '.'),
    # 1C93: a table header's words misread on a photo ("VOM", "Gurr'"), so its columns were not found
    (re.compile(r'(?<![A-Za-z])(?:VOM|U0M|UQM|U\.0\.M)(?![A-Za-z])'), 'UOM'),
    (re.compile(r'(?<![A-Za-z])[GC]urr[\u2019\'`.]?(?![A-Za-z])'), 'Curr'),
    # 1C93: "DATE : 0S NOVEMBER 2026": the day's digits read as letters
    (re.compile(r'(?<![A-Za-z0-9])([0-3Oo][0-9SsOoIilB])(?=(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+\d{2,4}\b)', re.I),
     lambda m: m.group(1).translate(str.maketrans('SsOoIilB', '55001118'))),
    # 1C93: "MYR 1.234.56": a thousands comma read as a point
    (re.compile(r'(?<![\d.,])(\d{1,3})((?:\.\d{3})+)\.(\d{2})(?![\d.,])'), lambda m: m.group(1) + m.group(2).replace('.', ',') + '.' + m.group(3)),
    # a stray quote mark or underscore OCR puts before the first word of a cell ("‘Transportation", "_Description")
    (re.compile(r"^[‘’'`_~]+(?=[A-Za-z])"), ''),
    # a list number read as "&)" ("8) Wharfage")
    (re.compile(r'^\s*&\)\s'), '8) '),
    # 1C93: "Atcost" / "ATCOST" / "fatcost" (the space lost, a cell's edge read as a letter): "At cost" — read as one
    # word the row looked like the rest of the fee above it
    (re.compile(r'(?<![A-Za-z])[fl|]?(AT|At|at)\s?(COST|Cost|cost)(?![A-Za-z])'), lambda m: m.group(1) + ' ' + m.group(2)),
    (re.compile(r'(?<![A-Za-z])([Pp]er|PER)(?=(?:shipment|SHIPMENT|Shipment|trip|TRIP|Trip|set|SET|Set|bl|BL|cbm|CBM|container|CONTAINER)(?![A-Za-z]))'), r'\1 '),
]


# 1C27: OCR letter slips in fee words ("Whartage", "YGM Submission", "Seal FCC") repaired — only by the swaps OCR makes
# (t/f, c/e, r/n, l/i/1, v/y, o/0 …), never by guessing: a word is changed only when a known fee word is that close.
_FEE_WORDS = set('''
acknowledgement adjustment admin administration agency amendment amount application approval bill bills bunker
cancellation cargo certificate channel charge charges charter clearance collection congestion consolidation container
containers cost coordination courier crane customs declaration delivery demurrage depot description destination
detention devanning document documentation documents dues emergency equipment escort examination export factor fee fees
fuel fumigation freight gate handling haulage import inspection insurance labour labor lading lashing lift lifting
loading local lorry maintenance manifest marine mover order origin packing peak permit pickup pilotage port prime
processing quantity rate rates recovery release remarks restoration risk road route seal seals season security service
services shipment shipping storage stuffing submission subtotal sulphur surcharge surrender survey telex terminal toll
total transport transportation trailer trip trucking unit unloading verification vessel wharfage warehouse weighing
klang westport northport kuching bintulu sibu miri labuan sandakan tawau kinabalu penang pasir gudang johor kuantan
kemaman tanjung pelepas subang shah alam selangor sabah sarawak lahad datu boilermech
'''.split())
# place names are repaired only when long enough to be unmistakable ("Kiang" → Klang); short ones ("Miri") are only kept
_PLACES = set('klang westport northport kuching bintulu sibu miri labuan sandakan tawau kinabalu penang pasir gudang johor kuantan '
              'kemaman tanjung pelepas subang shah alam selangor sabah sarawak lahad datu boilermech'.split())
_KEEP_WORDS = {'mini', 'mill', 'main', 'gate', 'date', 'part', 'sale', 'sales', 'rate', 'fare', 'free', 'feet'}
_ACRONYMS = {'vgm', 'edi', 'thc', 'lss', 'lsf', 'baf', 'caf', 'cfs', 'cmc', 'isps', 'fee'}
_CONFUSE = {frozenset(p) for p in ['tf', 'ce', 'rn', 'li', 'l1', 'i1', 'vy', 'o0', 'ef', 'hb', 'uv', 's5', 'gq', 'il', 'cg', 'ij']}


def _cost(a, b):
    """Edit cost where a letter OCR typically mistakes for another costs 0.4 and anything else costs 1."""
    n, m = len(a), len(b)
    prev = [j * 1.0 for j in range(m + 1)]
    for i in range(1, n + 1):
        cur = [i * 1.0] + [0.0] * m
        for j in range(1, m + 1):
            sub = 0.0 if a[i - 1] == b[j - 1] else (0.4 if frozenset((a[i - 1], b[j - 1])) in _CONFUSE else 1.0)
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + sub)
        prev = cur
    return prev[m]


_SPELL_CACHE = {}


def _fee_word(word):
    low = word.lower()
    if low in _FEE_WORDS or low in _KEEP_WORDS or (low.endswith(('s', 'es')) and (low[:-1] in _FEE_WORDS or low[:-2] in _FEE_WORDS)) or not low.isalnum() or sum(ch.isalpha() for ch in low) < 3 or any(ch.isdigit() and ch not in '015' for ch in low):
        return word
    hit = _SPELL_CACHE.get(low)
    if hit is None:
        hit = ''
        if len(low) >= 4 and low.isalpha() or (len(low) >= 5 and low[0].isalpha()):
            # two letters OCR makes of one ("rl"/"cl" for d, "rn" for m, "vv" for w, "ii" for u) count as one slip
            forms = {low: 0.0}
            for a, b in (('rl', 'd'), ('cl', 'd'), ('rn', 'm'), ('vv', 'w'), ('ii', 'u'), ('li', 'h'), ('m', 'rn'), ('n', 'rt'), ('h', 'lh')):
                i = low.find(a)
                while i >= 0:
                    forms.setdefault(low[:i] + b + low[i + len(a):], .4)
                    i = low.find(a, i + 1)
            best = sorted(min((_cost(f, w) + extra, w) for f, extra in forms.items()) for w in _FEE_WORDS
                          if len(w) >= 5 or w not in _PLACES if any(abs(len(w) - len(f)) <= 1 for f in forms))
            if best and best[0][0] <= .85 and (len(best) < 2 or best[1][0] > best[0][0]):
                hit = best[0][1]
            # a long word with one stray letter ("Whartfage"): only when nothing else is anywhere near
            elif best and len(low) >= 8 and best[0][0] <= 1.0 and (len(best) < 2 or best[1][0] >= best[0][0] + .6):
                hit = best[0][1]
        elif len(low) == 3 and word.isupper():
            best = sorted((_cost(low, w), w) for w in _ACRONYMS if len(w) == 3)
            if best and best[0][0] <= (.8 if best[0][1] == 'fee' else .4) and (len(best) < 2 or best[1][0] > best[0][0]):
                hit = best[0][1]
        _SPELL_CACHE[low] = hit
        if len(_SPELL_CACHE) > 20000:
            _SPELL_CACHE.clear()
    if not hit:
        return word
    if word.isupper():
        return hit.upper()
    if word[:1].isupper():
        return hit[:1].upper() + hit[1:]
    return hit


_FEE_AFTER = re.compile(r"\b([A-Za-z]{3,})(\s+)(bee|fce|fec|tee|fe|fo|foe|bees|fces|tees)\b(?=\s*(?:[:|.\-–(]|$)|\s+(?:RM|MYR|USD)?\s*\d)", re.I)


def fee_spelling(text):
    text = re.sub(r"[A-Za-z][A-Za-z0-9]*", lambda m: _fee_word(m.group(0)), text)
    # "Seal bee", "Documentation FO": a fee word followed by a short slip at the end of the name is "Fee"
    def fee(m):
        if m.group(1).lower() not in _FEE_WORDS:
            return m.group(0)
        w = m.group(3)
        out = 'Fees' if w.lower().endswith('s') and len(w) > 3 else 'Fee'
        return m.group(1) + m.group(2) + (out.upper() if w.isupper() and len(w) > 2 else out)
    return _FEE_AFTER.sub(fee, text)


# 1C27: a unit on its own in a cell, misread: "ser" / "seT" → SET, "ceM" / "C8M" → CBM, "TRlP" → TRIP
_UOM_WORDS = ['SET', 'CBM', 'TRIP', 'UNIT', 'BL', 'KG', 'TON', 'CNTR', 'SHPT', 'JOB', 'LOT', 'DOC', 'PCS', 'TEU', 'FEU', 'RT', 'M3', 'HOUR', 'DAY']
_UOM_CONFUSE = _CONFUSE | {frozenset(p) for p in ['rt', 'ec', 'b8', 'be', 'i1', 's5', 'mn', 'gc', 'pr', 'o0', 'il', 'ji']}


def _uom_cell(t):
    raw = t.strip()
    if not (2 <= len(raw) <= 5) or not re.fullmatch(r"[A-Za-z0-9!|]+", raw) or raw.isdigit():
        return t
    if raw.upper() in _UOM_WORDS:
        return raw.upper() if len(raw) >= 3 and not raw.isupper() and not raw.islower() else t
    low = raw.lower().replace('!', 'i').replace('|', 'i')
    best = []
    for w in _UOM_WORDS:
        wl = w.lower()
        if len(wl) != len(low):
            continue
        cost = sum(0 if a == b else (.4 if frozenset((a, b)) in _UOM_CONFUSE else 1) for a, b in zip(low, wl))
        best.append((cost, w))
    best.sort()
    if best and best[0][0] <= (.4 if len(low) <= 2 else .8) and (len(best) < 2 or best[1][0] > best[0][0]):
        return best[0][1]
    return t


_BANG = re.compile(r'\b([A-Z]{2,})[!|](?=\s|$|[:,.)])')


def ocr_fix(lines):
    usd = any(re.search(r'\b(USD|US\$|S\$|SGD)\b|US\$|S\$', c['t']) for ln in lines for c in ln['cells'])
    for ln in lines:
        for c in ln['cells']:
            for rx, rep in _OCR_FIX:
                c['t'] = rx.sub(rep, c['t'])
            c['t'] = _BANG.sub(lambda m: m.group(1) + 'I', c['t'])        # "ED!" → EDI
            # "$3.00" / "$.00" on a quote with no dollar prices anywhere: the 5 was read as "$"
            if not usd:
                c['t'] = re.sub(r'(?<![A-Za-z$])\$(?=\.\d{2}\b|\d[\d,]*\.\d{2}\b)', '5', c['t'])
            c['t'] = fee_spelling(c['t'])
            c['t'] = _uom_cell(c['t'])
    return lines


def lines_from_words(words):
    """words: (x0, y0, x1, y1, text). Returns [{'y', 'cells': [{'t', 'x0', 'x1'}]}] top to bottom.
    Words on one printed line are grouped by their vertical centre; a horizontal gap clearly wider
    than a space starts a new cell (a new column)."""
    ws = [(float(w[0]), float(w[1]), float(w[2]), float(w[3]), _clean(w[4])) for w in words if _clean(w[4])]
    if not ws:
        return []
    hs = sorted(max(.5, w[3] - w[1]) for w in ws)
    h = hs[len(hs) // 2] or 8.0
    ws.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    rows = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if rows and abs(yc - rows[-1]['y']) <= h * 0.55:
            r = rows[-1]
            r['w'].append(w)
            r['y'] = (r['y'] * (len(r['w']) - 1) + yc) / len(r['w'])
        else:
            rows.append({'y': yc, 'w': [w]})
    out = []
    for r in rows:
        r['w'].sort(key=lambda w: w[0])
        cells = []
        for w in r['w']:
            if cells:
                gap = w[0] - cells[-1]['x1']
                chars = max(1, sum(len(x[4]) for x in r['w']))
                avg = sum(x[2] - x[0] for x in r['w']) / chars       # average character width on this line
                if gap <= max(h * 0.6, avg * 1.25):
                    cells[-1]['t'] += ' ' + w[4]
                    cells[-1]['x1'] = w[2]
                    continue
            cells.append({'t': w[4], 'x0': round(w[0], 1), 'x1': round(w[2], 1)})
        out.append({'y': round(r['y'], 1), 'cells': cells})
    return out[:MAX_LINES_PER_PAGE]


def _page_image(page, scale=3.0):
    import pymupdf as fitz
    from PIL import Image
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    return Image.frombytes('RGB', (pix.width, pix.height), pix.samples).convert('L')


def _ocr_words(page, img=None):
    """Tesseract word boxes in PDF points, or [] when OCR is not installed."""
    try:
        import invoice_scanner
        if not invoice_scanner._tesseract_binary_ready():
            return []
    except Exception:
        pass
    scale = 3.0
    try:
        if img is None:
            img = _page_image(page, scale)
        # V1C·13: a page scanned or photographed a little turned is straightened first, so a far column
        # (the unit, the remark) stays on its own row instead of sliding onto the next one
        try:
            import invoice_scanner
            img, _ = invoice_scanner._deskew(img)
        except Exception:
            pass
        # 1C27: white-on-colour headers and dot leaders, the same as a picture of a quotation
        try:
            img = _light_on_dark(img.convert('L'), tight=True)
        except Exception:
            pass
        img = _try_erase_leaders(img)
        img = _try_erase_rulings(img)   # 1C93: a ruled table's lines are not read as letters
        d = _image_data(img, '--psm 6')
        # V1B: a weak read (faint scan, coloured table headers) is read a second way and the clearer one kept
        conf, n = _mean_conf(d)
        if conf < 72 or n < 25:
            try:
                work, up = _prep_picture(img)
                d2 = _image_data(work, '--psm 4')
                conf2, n2 = _mean_conf(d2)
                if (conf2 - conf) > 4 and n2 >= n * .8:
                    k = 1.0 / up
                    d = dict(d2, left=[x * k for x in d2['left']], top=[x * k for x in d2['top']],
                             width=[x * k for x in d2['width']], height=[x * k for x in d2['height']])
            except Exception:
                pass
    except Exception:
        return []
    out = []
    for i, t in enumerate(d.get('text', [])):
        t = _clean(t)
        try:
            conf = float(d['conf'][i])
        except (TypeError, ValueError):
            conf = -1
        # V1C·13: Tesseract can be unsure of a plain word it read right ('Seal Fee' at 14): whole words stay
        # 1C93: and a well-formed amount ("1234.56" at 19 in a photographed total's box)
        if not t or (conf < 20 and not (conf >= 5 and (re.fullmatch(r"[A-Za-z][A-Za-z&'/-]{2,}", t)
                                                       or re.fullmatch(r'\d{1,3}(?:,\d{3})+\.\d{2}|\d{1,7}\.\d{2}', t)))
                     and not re.fullmatch(r'[\u2014\u2013-]?[A-Z]{1,5}[-/]?\d{5,}', t)):     # a reference ("QT26000001")
            continue
        t = re.sub(r'^[\u2014\u2013-](?=[A-Z]{1,5}[-/]?\d{5,}$)', '', t)
        x, y, w, hh = d['left'][i] / scale, d['top'][i] / scale, d['width'][i] / scale, d['height'][i] / scale
        out.append((x, y, x + w, y + hh, t))
    return out


def _runs(mask, length, vertical):
    """Pixels on straight runs of at least `length` set pixels (255) — table rulings. Pillow only (no numpy):
    doubling AND-shifts find the run starts, doubling OR-shifts paint the whole run back."""
    from PIL import Image, ImageChops
    w, h = mask.size

    def shift(im, d, back):
        out = Image.new('L', im.size, 0)
        if vertical:
            if back:
                out.paste(im.crop((0, 0, w, h - d)), (0, d))
            else:
                out.paste(im.crop((0, d, w, h)), (0, 0))
        else:
            if back:
                out.paste(im.crop((0, 0, w - d, h)), (d, 0))
            else:
                out.paste(im.crop((d, 0, w, h)), (0, 0))
        return out
    if length <= 1 or length >= (h if vertical else w):
        return Image.new('L', mask.size, 0)
    run, s = mask, 1
    while s * 2 <= length:
        run = ImageChops.darker(run, shift(run, s, False))
        s *= 2
    if length - s > 0:
        run = ImageChops.darker(run, shift(run, length - s, False))
    paint, s = run, 1
    while s * 2 <= length:
        paint = ImageChops.lighter(paint, shift(paint, s, True))
        s *= 2
    if length - s > 0:
        paint = ImageChops.lighter(paint, shift(paint, length - s, True))
    return paint


def _box_sides(dark, rule, maxlen):
    """1C93: dark pixels on a straight vertical run that meets a ruling both above and below within maxlen pixels — the
    short sides of a ruled box (a total's cell, a one-row table), too short to count as rulings on their own. Left behind
    they were read as letters ("I | 6% SST | l") and the number beside them was lost. Pillow only: R(p) ("a ruling above
    p, dark all the way") doubles like _runs — R2s(p) = Rs(p) or (Ds(p) and Rs(p - s))."""
    from PIL import Image, ImageChops
    w, h = dark.size

    def shift(im, d, down):
        out = Image.new('L', im.size, 0)
        if down:
            out.paste(im.crop((0, 0, w, h - d)), (0, d))      # out(y) = im(y - d)
        else:
            out.paste(im.crop((0, d, w, h)), (0, 0))          # out(y) = im(y + d)
        return out
    if maxlen < 2 or h < 4:
        return Image.new('L', dark.size, 0)
    reach = []
    for down in (True, False):
        r = ImageChops.darker(dark, shift(rule, 1, down))
        d, s = dark, 1
        while s < maxlen:
            r = ImageChops.lighter(r, ImageChops.darker(d, shift(r, s, down)))
            d = ImageChops.darker(d, shift(d, s, down))
            s *= 2
        reach.append(r)
    return ImageChops.darker(reach[0], reach[1])


def _erase_rulings(grey, thr=160, grow=3):
    """1C93: a scanned or photographed table's ruled lines turned white, the letters left as they are (grey, not made
    black-and-white: thin decimal points survive). Tesseract read the borders as letters ("1|Ocean", "[50.00") and lost
    whole rows of a ruled table; with the lines gone the same scan reads like the PDF's own text. A line is a straight run
    far longer than any letter: across, a sixth of a page column; down, more than a tall title letter."""
    from PIL import Image, ImageChops, ImageFilter
    g = grey.convert('L')
    dark = g.point(lambda v: 255 if v < thr else 0)
    th = max(18, int(g.width / 120))
    across = _runs(dark, th * 6, False)
    down = _runs(dark, max(th * 3, int(g.height * 0.035)), True)
    lines = ImageChops.lighter(across, down)
    if not lines.getbbox():
        return g, False
    # the short sides of boxes too — found on the dark core of the lines only: on a soft picture the light edge of a line
    # touches the letters beside it ("45.00" lost its 5)
    try:
        core = dark if thr <= 160 else g.point(lambda v: 255 if v < 160 else 0)
        lines = ImageChops.lighter(lines, _box_sides(core, across.filter(ImageFilter.MaxFilter(3)), th * 8))
    except Exception:       # the long lines alone are still taken out
        pass
    lines = lines.filter(ImageFilter.MaxFilter(grow))     # the soft edge of the line goes with it
    return Image.composite(Image.new('L', g.size, 255), g, lines), True


def _try_erase_rulings(img):
    try:
        return _erase_rulings(img)[0]
    except Exception:
        return img


def _prep_picture(img):
    """Pictures of quotations (e-mail screenshots, phone photos): coloured table headers have white text,
    and table rulings confuse OCR. Enlarge, turn light-on-dark areas around, binarise and remove long lines.
    V1C: Pillow only — works without numpy."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    img = img.convert('L')
    up = 1.0
    if img.width < 2400:
        up = min(3.0, 2400.0 / max(1, img.width))
        img = img.resize((int(img.width * up), int(img.height * up)), Image.LANCZOS)
    blur = img.filter(ImageFilter.BoxBlur(max(8, int(12 * up))))
    dark_bg = blur.point(lambda v: 255 if v < 110 else 0)
    a = Image.composite(ImageOps.invert(img), img, dark_bg)
    dark = a.point(lambda v: 255 if v < 150 else 0)
    th = int(22 * up)
    lines = ImageChops.lighter(_runs(dark, th * 3, True), _runs(dark, th * 8, False))
    dark = ImageChops.subtract(dark, lines)
    return ImageOps.invert(dark), up


def _light_on_dark(grey, tight=False):
    """White text on a coloured / dark band (table headers in e-mail screenshots) made dark on light, nothing else
    touched. Each pixel is compared with its own background (a median at quarter size, so text does not count and
    band edges stay sharp): on a white page that is the picture unchanged, on a dark band the text comes out dark.
    No thresholding, so decimal points and thin strokes survive."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    W, H = grey.size
    if min(W, H) < 64:
        return grey
    bg = grey.reduce(4).filter(ImageFilter.MedianFilter(7))
    dark = bg.point(lambda v: 255 if v < 130 else 0)
    if dark.histogram()[255] < 0.004 * bg.width * bg.height:
        return grey
    # only wide bands (table headers, coloured title bars): a logo, a stamp or a QR code is left as it is
    dark = _runs(dark, max(8, int(dark.width * 0.25)), False)
    if not dark.getbbox():
        return grey
    # 1C23: close the gaps the white letters leave in a band (else a strip through the text stays dark), and take the
    # band colour from its darkest neighbourhood (the paint), not a median that the letters lighten
    dark = dark.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
    paint = grey.reduce(4).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MedianFilter(5))
    bg = Image.composite(paint, bg, dark)
    back = bg.resize((W, H), Image.BILINEAR)
    near = dark.filter(ImageFilter.MaxFilter(5)).resize((W, H), Image.BILINEAR).point(lambda v: 255 if v >= 64 else 0)
    if tight:
        # 1C27 scanned PDF pages: only where the page really is dark (the band), not the white paper next to it — else the
        # band's edge turns into a thick black frame that Tesseract reads as a picture and skips the header inside it.
        # (Not for pictures: e-mail screenshots with light coloured bands read better the original way.)
        band = grey.point(lambda v: 255 if v < 170 else 0).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
        near = ImageChops.darker(near, band)
    # 1C23: the text is stretched against its own band colour — white on green (grey 107) becomes black on white,
    # not mid-grey, so the section names ("Destination Charges (MYR) - Sibu") read as cleanly as black print
    diff = ImageChops.difference(grey, back)
    room = back.point(lambda v: max(40, 255 - v))
    from PIL import ImageMath
    ev = getattr(ImageMath, 'lambda_eval', None)
    if ev is not None:
        text = ev(lambda a: a['convert'](255 - a['min'](a['d'] * 255 / a['r'], 255), 'L'), d=diff, r=room)
    else:
        text = ImageMath.eval("convert(255 - min(d * 255 / r, 255), 'L')", d=diff, r=room)
    return Image.composite(text, grey, near)


def _flat(img):
    get = getattr(img, 'get_flattened_data', None)
    return list(get() if get else img.getdata())


# 1C27: price lists with dot leaders ("Seal Fee ........ RM 25.00")
def _erase_leaders(grey):
    """Dot leaders ("Seal Fee ........ RM 25.00") made white: Tesseract reads the dots as letters and glues them to the
    fee name ("S@aliFees cscpase"). A leader is a long stretch of a text line where every bit of ink sits at the foot
    of the line (dots / dashes) and nothing reaches up into the letters' height; a decimal point, a comma or an
    ellipsis is far too short to count."""
    from PIL import Image
    W, H = grey.size
    # leader dots are often printed light (and blur fades them): the cut-off sits between the paper and the darkest ink
    hist = grey.histogram(); total = sum(hist); acc = 0; dark = 0; paper = 255
    for v in range(256):
        acc += hist[v]
        if acc >= total * .005 and not dark: dark = v or 1
        if acc >= total * .5: paper = v; break
    cutoff = dark + .8 * max(20, paper - dark)
    faint = grey.point(lambda v: 255 if v < cutoff else 0).convert('F')
    rows = _flat(faint.resize((1, H), Image.BOX))
    bands, y = [], 0
    while y < H:
        if rows[y] > 0:
            y0 = y
            while y < H and rows[y] > 0: y += 1
            if y - y0 >= 8: bands.append((y0, y))
        y += 1
    out = grey.copy(); erased = 0
    if not bands: return out, 0
    usual = sorted(b - a for a, b in bands)[len(bands) // 2]
    for y0, y1 in bands:
        h = y1 - y0; cut = y0 + int(h * .55)
        if h > 1.6 * usual: continue      # two printed lines touching: not safe to judge
        up = _flat(faint.crop((0, y0, W, cut)).resize((W, 1), Image.BOX))
        lo = _flat(faint.crop((0, cut, W, y1)).resize((W, 1), Image.BOX))
        x = 0
        while x < W:
            if up[x] <= 20 and lo[x] > 0:
                # a run of columns with no ink above the foot: count separate blobs at the foot
                x0 = x; blobs = 0; last_ink = x; prev = False; inked = 0
                while x < W and up[x] <= 20 and x - last_ink <= h:
                    on = lo[x] > 0
                    if on and not prev: blobs += 1
                    if on: last_ink = x; inked += 1
                    prev = on; x += 1
                x1 = last_ink + 1
                # dots (6+), or dots blurred into one faint line: nothing printed reaches only the foot of a line for that long
                if (x1 - x0) >= 3 * h and (blobs >= 6 or inked >= .6 * (x1 - x0)):
                    out.paste(255, (x0, cut - 1, x1, y1 + 1)); erased += 1
            else:
                x += 1
    return out, erased


def _try_erase_leaders(w):
    try:
        return _erase_leaders(w)[0]
    except Exception:
        return w


def _ocr_image_words(img):
    """Word boxes for a picture (PIL image), scaled so the picture is a 600-point wide page."""
    try:
        import invoice_scanner
        if not invoice_scanner._tesseract_binary_ready():
            return [], 1.0
    except Exception:
        pass
    try:
        import pytesseract  # noqa: F401
        from PIL import Image
        # V1C: like a scanned PDF page — first the plain picture (grey, about 300 dpi for an A4 width), and only when
        # that read is weak the cleaned-up picture (coloured headers turned round, rulings removed); the clearer
        # read is kept. Pictures read only the cleaned-up way lost decimal points ("12.75" -> "1275").
        work = img.convert('L')
        if work.width < 2000:
            f = min(3.0, 2480.0 / max(1, work.width))
            work = work.resize((int(work.width * f), int(work.height * f)), Image.LANCZOS)
        work = _light_on_dark(work)
        try:
            import invoice_scanner
            work, _ = invoice_scanner._deskew(work)      # V1C·13: a photo taken a little turned is straightened
        except Exception:
            pass
        try:
            work, _ = _erase_leaders(work)
        except Exception:
            pass
        d = _image_data(work, '--psm 6')
        conf, n = _mean_conf(d)
        # 1C93: a picture with a ruled table (a photo of a printed quotation, a screenshot of a table) is read a second way
        # with its lines turned white — light grey screen lines too — and the clearer read is kept
        try:
            clear, found = _erase_rulings(work, thr=200, grow=5)
            if found:
                d2 = _image_data(clear, '--psm 6')
                conf2, n2 = _mean_conf(d2)
                if conf2 >= conf and n2 >= n * .9:
                    d, work, conf, n = d2, clear, conf2, n2
        except Exception:
            pass
        if conf < 72 or n < 25:
            try:
                alt, up = _prep_picture(img)
                d2 = _image_data(alt, '--psm 4')
                conf2, n2 = _mean_conf(d2)
                if (conf2 - conf) > 4 and n2 >= n * .8:
                    d, work = d2, alt
            except Exception:
                pass
    except Exception:
        return [], 1.0
    to_pt = 600.0 / max(1, work.width)
    out = []
    for i, t in enumerate(d.get('text', [])):
        t = _clean(t)
        try:
            conf = float(d['conf'][i])
        except (TypeError, ValueError):
            conf = -1
        # a low-confidence word is kept when it is a real word or number ("At cost" in a coloured cell)
        if not t or conf < 0 or (conf < 20 and (len(t) < 2 or not re.search(r'[A-Za-z0-9]{2}', t))):
            continue
        # a ruling, tick or smudge read as letters: far too wide for its height and length ("et" 2104 px wide)
        if conf < 40 and d['width'][i] > 1.3 * max(1, d['height'][i]) * max(1, len(t)):
            continue
        x, y, w, hh = d['left'][i] * to_pt, d['top'][i] * to_pt, d['width'][i] * to_pt, d['height'][i] * to_pt
        out.append((x, y, x + w, y + hh, t))
    return out, to_pt


def _words_from_data(d, work, page_width=600.0):
    to_pt = page_width / max(1, work.width)
    out = []
    for i, t in enumerate(d.get('text', [])):
        t = _clean(t)
        try:
            conf = float(d['conf'][i])
        except (TypeError, ValueError):
            conf = -1
        if not t or conf < 0 or (conf < 20 and (len(t) < 2 or not re.search(r'[A-Za-z0-9]{2}', t))):
            continue
        if conf < 40 and d['width'][i] > 1.3 * max(1, d['height'][i]) * max(1, len(t)):
            continue
        x, y, w, hh = d['left'][i] * to_pt, d['top'][i] * to_pt, d['width'][i] * to_pt, d['height'][i] * to_pt
        out.append((x, y, x + w, y + hh, t))
    return out


_AMOUNT = re.compile(r'\d[\d,]*[.,]\d{2}\b')


def _alternate_readings(img, page_width=600.0):
    """1C23: other ways to read the same quotation picture. OCR engines differ between PCs (Tesseract versions, its
    language files, Windows' own OCR): one engine loses a decimal point or a band of white-on-colour text that the next
    reads well. The reviewer's screen reads every version and keeps the one whose fees add up to the printed total."""
    from PIL import Image
    from concurrent.futures import ThreadPoolExecutor
    grey = img.convert('L')

    def big():
        f = min(4.5, 3600.0 / max(1, grey.width))
        w = grey.resize((int(grey.width * f), int(grey.height * f)), Image.LANCZOS) if f > 1.05 else grey
        w = _light_on_dark(w)
        w = _try_erase_leaders(w)
        return 'larger', _words_from_data(_image_data(w, '--psm 6'), w, page_width)

    def columns():
        w = grey
        if w.width < 2000:
            f = min(3.0, 2480.0 / max(1, w.width))
            w = w.resize((int(w.width * f), int(w.height * f)), Image.LANCZOS)
        w = _light_on_dark(w)
        w = _try_erase_leaders(w)
        return 'by column', _words_from_data(_image_data(w, '--psm 4'), w, page_width)

    def cleaned():
        w, _ = _prep_picture(img)
        return 'cleaned', _words_from_data(_image_data(w, '--psm 4'), w, page_width)

    out = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for fut in [pool.submit(fn) for fn in (big, columns, cleaned)]:
            try:
                label, words = fut.result(timeout=240)
            except Exception:
                continue
            if words:
                out.append({'label': label, 'lines': ocr_fix(lines_from_words(words))})
    return out


def _priced(words):
    return sum(1 for w in words if _AMOUNT.search(w[4])) >= 3 or sum(1 for w in words if re.search(r'\d{2}', w[4])) >= 6


def _keep_picture(img, page_width=600.0):
    """Keep the picture for a moment (database) so its extra readings can be made later; returns the reference."""
    import scan_parts
    buf = io.BytesIO()
    img.convert('RGB').save(buf, format='PNG')
    return scan_parts.keep_blob(buf.getvalue(), 'quote-picture' if page_width == 600.0 else 'quote-page:%.1f' % page_width)


def alternates_for(ref):
    """The three extra readings of a kept picture (see image_pages) or scanned PDF page (see pdf_pages)."""
    import scan_parts
    from PIL import Image
    blob, name = scan_parts.take_blob(ref, with_name=True)
    width = 600.0
    if str(name or '').startswith('quote-page:'):
        try:
            width = float(name.split(':', 1)[1])
        except ValueError:
            pass
    return _alternate_readings(Image.open(io.BytesIO(blob)), width)


# ── 1C87 · a scanned page read by Claude first; Tesseract only when Claude is not used ─────────────────────────────
def text_lines(text):
    """Claude's transcription → lines of cells (columns are 3+ spaces or a tab apart; the column number is the
    position, as for a pasted text or an Excel sheet)."""
    out = []
    for i, raw in enumerate(str(text or '').replace('\r', '').split('\n')):
        raw = raw.replace('\t', '    ').strip()
        if not raw:
            continue
        cells = []
        for j, part in enumerate(re.split(r'\s{3,}', raw)):
            t = _clean(part)
            if t:
                cells.append({'t': t, 'x0': j * 10, 'x1': j * 10 + 9})
        if cells:
            out.append({'y': i, 'cells': cells})
    return out[:MAX_LINES_PER_PAGE]


def _ai_reader():
    """ai_page_reader when Claude reads scanned pages now (set up, not paused, pages left this month), else None."""
    if os.environ.get('BM_QUOTE_AI_PAGES', '1') == '0':
        return None
    try:
        import ai_page_reader as apr
        if apr.enabled() and not apr._paused() and apr.used_this_month() < apr._limit():
            return apr
    except Exception:  # noqa: BLE001
        pass
    return None


def _png_of_image(img, longest=1800):
    import base64
    from PIL import ImageOps
    im = ImageOps.grayscale(img)
    k = min(1.0, longest / max(im.size))
    if k < 1.0:
        im = im.resize((max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k))))
    buf = io.BytesIO()
    im.save(buf, format='PNG')
    return base64.b64encode(buf.getvalue()).decode()


def _ai_read(apr, png):
    """{'lines', 'model'} from Claude, or {'why'} when Claude gave no reading (Tesseract reads the page then). The
    reason is taken in the thread that asked (ai_page_reader keeps it per thread)."""
    if not png:
        return {'why': 'no page picture'}
    try:
        text = apr.transcribe(png, 1)
    except Exception as e:  # noqa: BLE001
        return {'why': type(e).__name__}
    if text is None:
        try:
            why = (getattr(apr.LAST, 'why', '') or '')[:120]
        except Exception:  # noqa: BLE001
            why = ''
        return {'why': why or 'no answer'}
    return {'lines': text_lines(text), 'model': apr.model(1)}

def image_pages(blob, name='picture'):
    from PIL import Image, ImageOps
    img = Image.open(io.BytesIO(blob))
    try:
        img.seek(0)
    except Exception:
        pass
    try:  # phone photos: the way the camera held it (EXIF orientation), so the lines run left to right
        img = ImageOps.exif_transpose(img)
    except Exception:
        pass
    try:  # V1C·13: the page that sent the picture shows "OCR"
        import scan_progress as _sp
        _sp.tell('ocr', 0, 1)
    except Exception:
        pass
    apr = _ai_reader()
    if apr:
        try:
            got = _ai_read(apr, _png_of_image(img))
        except Exception as e:  # noqa: BLE001
            got = {'why': type(e).__name__}
        if 'lines' in got:
            return {'pages': [{'page': 1, 'sheet': _clean(name)[:60], 'ocr': True, 'aiRead': True, 'aiModel': got['model'],
                               'width': 600, 'lines': got['lines'], 'noText': not got['lines']}], 'pageCount': 1, 'truncated': False}
        why = got['why']
    else:
        why = ''
    words, _ = _ocr_image_words(img)
    page = {'page': 1, 'sheet': _clean(name)[:60], 'ocr': True, 'width': 600, 'lines': ocr_fix(lines_from_words(words)), 'noText': not words}
    if why:
        page['aiWhy'] = why
    # 1C23: a picture with prices on it (a quotation table) is read in more ways — see _alternate_readings
    if _priced(words):
        if os.environ.get('BM_HOSTED') == '1':
            # 1C26 cloud (one CPU): the three extra readings are made only when the page finds that the normal reading
            # does not add up to the printed total (quotation_workbench.js asks /supplier-quote/alternates)
            try:
                page['alternatesLater'] = _keep_picture(img)
            except Exception:
                page['alternates'] = _alternate_readings(img)
        else:
            try:
                page['alternates'] = _alternate_readings(img)
            except Exception:
                page['alternates'] = []
    return {'pages': [page], 'pageCount': 1, 'truncated': False}


def pdf_pages(blob, ocr=True):
    import pymupdf as fitz
    pages = []
    try:  # V1C·13: live progress for the page that sent the quotation ("2 of 5 pages read")
        import scan_progress as _sp
        job = _sp.current()
    except Exception:
        _sp = job = None
    with fitz.open(stream=blob, filetype='pdf') as pdf:
        total = len(pdf)
        if _sp:
            _sp.tell_job(job, 'reading', 0, min(total, MAX_PAGES))
        todo = []
        for i, page in enumerate(pdf):
            if i >= MAX_PAGES:
                break
            words = [w for w in page.get_text('words') if _clean(w[4])]
            need = sum(len(_clean(w[4])) for w in words) < 25 and ocr
            pages.append({'page': i + 1, 'ocr': False, 'width': round(float(page.rect.width), 1),
                          'lines': lines_from_words(words), 'noText': not words})
            if need:
                todo.append((len(pages) - 1, page))
        # 1C87: Claude reads the scanned pages first (several at a time — the server only waits); a page Claude gave
        # no reading for goes on to Tesseract below
        apr = _ai_reader() if todo else None
        if apr:
            pngs = []
            for _, page in todo:
                try:
                    pngs.append(apr.prepare(page))
                except Exception:  # noqa: BLE001
                    pngs.append(None)
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=max(1, min(4, len(todo)))) as pool:
                got = list(pool.map(lambda png: _ai_read(apr, png), pngs))
            rest = []
            for (k, page), g in zip(todo, got):
                if 'lines' not in g:
                    pages[k]['aiWhy'] = g['why']
                    rest.append((k, page))
                    continue
                pages[k].update({'ocr': True, 'aiRead': True, 'aiModel': g['model'], 'lines': g['lines'], 'noText': not g['lines']})
            if _sp:
                _sp.tell_job(job, 'ocr', len(pages) - len(rest), len(pages))
            todo = rest
        # V1B: scanned pages are read side by side (each page is its own Tesseract process)
        if todo:
            import os
            from concurrent.futures import ThreadPoolExecutor
            # pictures are made one page at a time (the PDF library is not shared between threads); OCR in parallel
            done = [len(pages) - len(todo)]
            import threading
            lock = threading.Lock()

            def tick():
                with lock:
                    done[0] += 1
                    if _sp:
                        _sp.tell_job(job, 'ocr', done[0], len(pages))
            if _sp:
                _sp.tell_job(job, 'ocr', done[0], len(pages))
            if len(todo) == 1:
                results = [_ocr_words(todo[0][1])]
                tick()
            else:
                imgs = []
                for _, page in todo:
                    try:
                        imgs.append(_page_image(page))
                    except Exception:
                        imgs.append(None)
                with ThreadPoolExecutor(max_workers=max(1, min(4, os.cpu_count() or 2, len(todo)))) as pool:
                    def one(pi):
                        try:
                            return _ocr_words(pi[0], pi[1]) if pi[1] is not None else []
                        finally:
                            tick()
                    results = list(pool.map(one, zip([p for _, p in todo], imgs)))
            for (k, _), words in zip(todo, results):
                if words:
                    pages[k].update({'ocr': True, 'lines': ocr_fix(lines_from_words(words)), 'noText': False})
            # 1C27: a scanned quotation page with prices is read in more ways too, like a picture (see image_pages)
            for (k, page), words in zip(todo, results):
                if not words or not _priced(words):
                    continue
                try:
                    img = _page_image(page)
                    width = pages[k]['width']
                    if os.environ.get('BM_HOSTED') == '1':
                        pages[k]['alternatesLater'] = _keep_picture(img, width)
                    elif len(todo) <= 3:
                        pages[k]['alternates'] = _alternate_readings(img, width)
                except Exception:
                    pass
    return {'pages': pages, 'pageCount': total, 'truncated': total > MAX_PAGES}


def sheet_pages(sheets):
    """[(name, rows)] from Excel / CSV → the same page shape; the column number is the position."""
    pages = []
    for n, (name, rows) in enumerate(sheets[:MAX_PAGES]):
        lines = []
        for r_i, row in enumerate(rows[:MAX_LINES_PER_PAGE]):
            cells = []
            for c_i, v in enumerate(row or []):
                if v is None:
                    continue
                if isinstance(v, float) and v.is_integer() and abs(v) < 1e12:
                    v = int(v)
                t = _clean(v.isoformat()[:10] if hasattr(v, 'isoformat') else v)
                if t:
                    cells.append({'t': t, 'x0': c_i * 10, 'x1': c_i * 10 + 9})
            if cells:
                lines.append({'y': r_i, 'cells': cells})
        pages.append({'page': n + 1, 'sheet': _clean(name)[:60], 'ocr': False, 'width': 400, 'lines': lines, 'noText': not lines})
    return {'pages': pages, 'pageCount': len(sheets), 'truncated': len(sheets) > MAX_PAGES}
