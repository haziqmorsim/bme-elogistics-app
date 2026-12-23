"""V1C·9 — packing lists that are pictures: a photocopier scan, a PDF made of pictures, a photo.

A scan has no numbers in it, only ink. Reading ink can go wrong, and a packing list carries more than a thousand numbers,
so nothing here is taken on trust:

  1. THE TABLE IS FOUND BY ITS RULES. The page is straightened (photocopies are never quite straight), the long vertical
     lines give the columns, the lines of text give the rows. Every cell is then a small picture of one value.
  2. EVERY NUMBER IS READ TWICE, in two different ways: once alone (the cell cut out, enlarged, read as one line) and once
     in its column (the whole column read top to bottom). Only digits are allowed in a number column.
  3. EVERY PACKAGE ROW HAS TO PROVE ITSELF:   L × W × H × packages = the volume printed on the row
                                              weight × packages    = the total weight printed beside it
     and the rows have to add up to the total row of the list. A row that proves itself is right — two misreads that
     cancel each other out in such a product do not happen. A row that does not is repaired only when exactly one of
     its numbers is in doubt and the arithmetic leaves one value for it; otherwise it is put on the review list.
  4. NOTHING IN DOUBT IS HIDDEN. The review list shows, for every value that is not proven, the piece of the scan it
     was read from, next to a field to type the right value in. Item quantities have no arithmetic to prove them, so
     they count as read only when both readings agree — the others are on the review list as well.

Pure Pillow + the OCR engine the system already uses (Tesseract; Windows' own OCR as a stand-in): no new package.
"""
import base64
import io
import math
import os
import re
import fast_filter
import threading
from concurrent.futures import ThreadPoolExecutor

SHORT_SIDE = 2480            # every page is brought to A4 at 300 dpi before anything is measured on it
MAX_PAGES = 80
MAX_REVIEW_CROPS = 80
DIGITS = '0123456789.,-'
ROLE_WORDS = (('pkg', ('PACKAGES', 'PACKAGE', 'PKG')), ('code', ('ITEMS CODE', 'ITEM CODE', 'CODE')), ('desc', ('DESCRIPTION', 'DESCRIPTIONS')),
              ('qty', ('QTY', 'QUANTITY')), ('uom', ('UOM', 'UNIT')), ('kg', ('WEIGHT', 'KGS', 'GROSS WEIGHT')), ('cbm', ('VOLUME', 'TOTAL VOLUME', 'M3', 'CBM')),
              ('pickup', ('PICK-UP POINT', 'PICK UP POINT', 'PICKUP', 'PICK-UP')), ('no', ('NO',)))
HEADER = {'pkg': 'NO. OF PACKAGES', 'no': 'NO', 'code': 'ITEMS CODE', 'desc': 'DESCRIPTION', 'qty': 'QTY', 'uom': 'UOM', 'kg': 'WEIGHT (KGS)', 'l': 'L', 'w': 'W', 'h': 'H',
          'cbm': 'TOTAL VOLUME', 'pickup': 'PICK-UP POINT', 'kgTotal': 'TOTAL WEIGHT', 'note': ''}
NUMERIC_ROLES = ('qty', 'kg', 'l', 'w', 'h', 'cbm', 'kgTotal')
WHOLE = ('qty', 'kg', 'kgTotal', 'no')                      # columns printed without decimals


IMAGE_TYPES = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp', '.webp', '.gif')
PROGRESS = {}                # job id -> {'file', 'page', 'pages'}: where a running read is (the page that uploaded it asks)
_job = threading.local()


def follow(job):
    """The read started next on this thread reports its progress under `job` (None = stop reporting)."""
    _job.id = str(job)[:40] if job else None
    if job and len(PROGRESS) > 200:
        PROGRESS.clear()


def _tell(name, page, pages):
    job = getattr(_job, 'id', None)
    if job:
        PROGRESS[job] = {'file': name, 'page': page, 'pages': pages}


def is_image(name, blob=b''):
    low = (name or '').lower()
    return low.endswith(IMAGE_TYPES) or blob[:3] == b'\xff\xd8\xff' or blob[:8] == b'\x89PNG\r\n\x1a\n' or blob[:4] in (b'II*\x00', b'MM\x00*')


class ScanError(ValueError):
    pass


class ScanRows(list):
    """The rows of one scanned list, as read_sheet wants them, with where every cell came from."""
    meta = None


def _pil():
    from PIL import Image, ImageFilter, ImageOps
    return Image, ImageFilter, ImageOps


def _data(im):
    return list(im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata())


def _tess():
    import ocr_engine
    st = ocr_engine.status()
    if st['engine'] == 'none':
        raise ScanError('This is a scan (a picture of the pages), and it cannot be read on this computer: ' + ocr_engine.message())
    if st['engine'] == 'windows':
        ocr_engine.install_fallback()
    import pytesseract
    try:
        import ocr_timeouts
        ocr_timeouts.install()   # V1C22: Tesseract limits scaled for slower computers
    except Exception:
        pass
    return pytesseract, st['engine']


# ───────── the page: straight, at one size, ink or paper ─────────
def otsu(g):
    """The grey level that best separates ink from paper."""
    h = g.histogram()
    total = sum(h)
    sum_all = sum(i * h[i] for i in range(256))
    wb = sb = 0
    best, thr = -1.0, 128
    for t in range(256):
        wb += h[t]
        if not wb:
            continue
        wf = total - wb
        if not wf:
            break
        sb += t * h[t]
        mb, mf = sb / wb, (sum_all - sb) / wf
        v = wb * wf * (mb - mf) ** 2
        if v > best:
            best, thr = v, t
    return thr


def _rows_dark(b):
    Image = _pil()[0]
    return [255 - v for v in _data(b.resize((1, b.height), Image.BOX))]


def skew_angle(g):
    """How far the page is turned (degrees, ±2.5): the angle at which the lines of text and the rules are sharpest."""
    Image = _pil()[0]
    s = g.resize((900, max(1, round(g.height * 900 / g.width))), Image.BILINEAR)
    t = otsu(s)
    b = s.point(lambda v: 0 if v < t else 255)

    def score(a):
        p = _rows_dark(b.rotate(a, resample=Image.NEAREST, fillcolor=255))
        return sum((p[i] - p[i - 1]) ** 2 for i in range(1, len(p)))
    best = max((score(a / 10), a / 10) for a in range(-25, 26, 2))[1]
    return max((score(best + d / 100), best + d / 100) for d in range(-20, 21, 5))[1]


def prepare(img):
    """-> (grey, ink-or-paper, angle). The page at SHORT_SIDE px across its short side, turned straight."""
    Image = _pil()[0]
    g = img.convert('L')
    short = min(g.size)
    if short != SHORT_SIDE:
        sc = SHORT_SIDE / short
        g = g.resize((round(g.width * sc), round(g.height * sc)), Image.BICUBIC if sc > 1 else Image.LANCZOS)
    a = skew_angle(g)
    if abs(a) >= 0.05:
        g = g.rotate(a, resample=Image.BICUBIC, fillcolor=255)
    t = min(max(otsu(g), 110), 200)
    return g, g.point(lambda v: 0 if v < t else 255), a


def long_lines(b, kh=160, kv=96, dark=40):
    """Masks of the long horizontal and vertical runs of ink — the rules of the table.

    A run counts only when a whole window of kh (kv) pixels is ink. Bold words photocopy into blobs that are almost solid
    for the width of a word, so the windows are longer than any word, and a horizontal "rule" thicker than 10 px is a
    line of bold text, not a rule — it is left alone."""
    Image = _pil()[0]
    W, H = b.size
    hm, vm = Image.new('L', (W, H), 0), Image.new('L', (W, H), 0)
    for off in range(0, kh, kh // 4):
        src = b.crop((off, 0, off + (W - off) // kh * kh, H))
        if src.width < kh:
            continue
        m = src.resize((src.width // kh, H), Image.BOX).point(lambda v: 255 if v < dark else 0)
        # thickness: where 10 rows in a row are all "line", it is text
        for o2 in (0, 5):
            part = m.crop((0, o2, m.width, o2 + (H - o2) // 10 * 10))
            thick = part.resize((m.width, part.height // 10), Image.BOX).point(lambda v: 255 if v == 255 else 0).resize(part.size, Image.NEAREST)
            if thick.getbbox():
                grown = Image.new('L', m.size, 0)
                grown.paste(thick, (0, o2))
                grown = grown.resize((m.width, H), Image.NEAREST)
                # take the whole thick band out (a little above and below as well)
                band = [255 if v else 0 for v in _data(grown.resize((1, H), Image.BOX))]
                for y, v in enumerate(band):
                    if v:
                        m.paste(0, (0, max(0, y - 12), m.width, min(H, y + 13)))
        hm.paste(255, (off, 0), m.resize(src.size, Image.NEAREST))
    for off in range(0, kv, kv // 4):
        src = b.crop((0, off, W, off + (H - off) // kv * kv))
        if src.height < kv:
            continue
        m = src.resize((W, src.height // kv), Image.BOX).point(lambda v: 255 if v < dark else 0).resize(src.size, Image.NEAREST)
        vm.paste(255, (0, off), m)
    return hm, vm


def _runs(vals, thr, min_len=1, gap=0):
    out, s = [], None
    for i, v in enumerate(vals):
        if v > thr:
            if s is None:
                s = i
        elif s is not None:
            out.append([s, i])
            s = None
    if s is not None:
        out.append([s, len(vals)])
    merged = []
    for r in out:
        if merged and r[0] - merged[-1][1] <= gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return [r for r in merged if r[1] - r[0] >= min_len]


def grid(b):
    """The vertical rules of the table (x positions) and where the table starts and ends on the page."""
    Image, _, ImageOps = _pil()
    hm, vm = long_lines(b)
    W, H = b.size
    cover = [255 - v for v in _data(ImageOps.invert(vm).resize((W, 1), Image.BOX))]            # share of the page height a rule covers
    rules = [(a + z) // 2 for a, z in _runs(cover, 255 * 0.12, 1, 3)]
    if len(rules) < 2:
        return hm, vm, rules, 0, H
    rd = _data(vm.crop((rules[0] - 3, 0, rules[-1] + 4, H)).resize((1, H), Image.BOX))
    ys = _runs(rd, 0.5, 20, 60)
    top, bot = (ys[0][0], ys[-1][1]) if ys else (0, H)
    return hm, vm, rules, top, bot


def bands(clean, strips, top, bot):
    """The lines of text of the table: y-ranges in which any column has ink."""
    Image = _pil()[0]
    H = clean.height
    ink = bytearray(H)
    for x0, x1 in strips:
        for xa in range(x0, x1, 120):                     # narrow slices, so one small digit still shows in the mean
            col = _data(clean.crop((xa, 0, min(x1, xa + 120), H)).resize((1, H), Image.BOX))
            for y in range(top, bot):
                if col[y] < 252:
                    ink[y] = 1
    out, s = [], None
    for y in range(top, bot + 1):
        v = ink[y] if y < bot else 0
        if v and s is None:
            s = y
        elif not v and s is not None:
            if y - s >= 6:
                out.append((s, y))
            s = None
    return out


# ───────── reading ─────────
def _words(tess, im, numeric, psm, scale, engine):
    Image = _pil()[0]
    if scale != 1:
        im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
    cfg = f'--psm {psm}' + (f' -c tessedit_char_whitelist={DIGITS}' if numeric and engine == 'tesseract' else '')
    d = tess.image_to_data(im, config=cfg, output_type=tess.Output.DICT)
    out = []
    for i, t in enumerate(d['text']):
        t = str(t).strip()
        if t:
            out.append({'t': t, 'x': d['left'][i] / scale, 'y': d['top'][i] / scale, 'w': d['width'][i] / scale, 'h': d['height'][i] / scale})
    return out


TAG = {'plain': 'p', 'sharp': 's', 'soft': 'x', 'char': 'c', 'word': 'w'}      # how a reading is named: p2 = the cell, plain, enlarged twice
TEXT_H = 17                  # the height of a line of print the enlargements are made for (A4 at 300 dpi, small Excel print)
SHARP = (5, 150, 3)          # unsharp mask after enlarging: a photocopy blurs "17" into something read as "7"


def _ink(clean, box):
    """The ink in a cell -> (bbox inside the box, width / height) or None when there is none worth reading (a speck of
    photocopier dust is not a digit: it is small, or it is only a few dots)."""
    c = clean.crop(box)
    bb = c.point(lambda v: 255 - v).getbbox()
    if not bb:
        return None
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    if h < 8 or w < 3:
        return None
    dark = c.crop(bb).histogram()[0]
    if dark < 22:
        return None
    return bb, w / h


def _bar(clean, box, bb, lo=0.35, hi=1.0):
    """The longest run of ink across a band of a figure (by default its lower two thirds), as a share of its width: a 4
    has its cross-bar (about 1.0), a 1 only its stem and foot (well under)."""
    c = clean.crop(box).crop(bb)
    w, h = c.size
    if w < 3 or h < 6:
        return 1.0
    px, best = c.load(), 0
    for y in range(int(h * lo), max(int(h * lo) + 1, int(h * hi))):
        run = cur = 0
        for x in range(w):
            if px[x, y] < 128:
                cur += 1
                run = max(run, cur)
            else:
                cur = 0
        best = max(best, run)
    return best / w


def _cell_text(tess, grey, clean, box, numeric, engine, scale=3, mode='sharp'):
    """One cell alone: cut out around its ink, enlarged, read as a single line. None = nothing printed in the cell.
    Modes fail in different places, which is what makes a second reading worth having:
      'sharp' enlarged, then sharpened (a photocopy blurs "17" into "7") · 'plain' enlarged only (a lone thin "1" survives) ·
      'soft'  lightly sharpened, read without the digits-only restriction ("1/1" keeps its stroke) ·
      'char'  like 'sharp' but told that the cell holds one single character ·
      'word'  enlarged only, read as one word: fails on a lone digit, but not where a line reading turns "2,550" into "2,950"."""
    Image, ImageFilter, ImageOps = _pil()
    x0, y0, x1, y1 = box
    ink = _ink(clean, box)
    if not ink:
        return None
    bb = ink[0]
    pad = 8
    c = grey.crop((max(0, x0 + bb[0] - pad), max(0, y0 + bb[1] - pad), min(grey.width, x0 + bb[2] + pad), min(grey.height, y0 + bb[3] + pad)))
    c = ImageOps.expand(c, border=12, fill=255)
    if mode == 'soft':
        c = c.filter(ImageFilter.UnsharpMask(2, 100, 2))
    c = c.resize((max(1, round(c.width * scale)), max(1, round(c.height * scale))), Image.LANCZOS)
    if mode in ('sharp', 'char'):
        c = c.filter(ImageFilter.UnsharpMask(*SHARP))
    white = numeric and engine == 'tesseract' and mode != 'soft'
    # 1C64b: a quantity may be printed "1/1" (one short, one long): its cells keep the stroke instead of reading "11"
    cfg = f'--psm {10 if mode == "char" else 8 if mode == "word" else 7}' + (f' -c tessedit_char_whitelist={DIGITS}{"/" if numeric == "qty" else ""}' if white else '')
    return str(tess.image_to_string(c, config=cfg)).strip()


_LOOKALIKE = str.maketrans({'O': '0', 'o': '0', 'D': '0', 'Q': '0', 'l': '1', 'I': '1', '|': '1', 'i': '1', '!': '1', 'Z': '2', 'z': '2', 'S': '5', 's': '5',
                            'B': '8', 'G': '6', 'b': '6', 'g': '9', 'q': '9', 'A': '4', 'T': '7', '?': '7', '’': '', "'": '', '`': '', '"': '', ' ': '', '_': '', '~': '', ':': '.', ';': ','})


def number(text, decimals=None):
    """A number as it stands in a cell -> (value, canonical text) or (None, '').

    "12,000" 12000 · "6.75" · "12,23" 12.23 (a comma before two digits is the decimal point misread) · "8,500." 8500 ·
    "-4,300--" 4300 (pieces of the box drawn around it). `decimals` = how many decimals the column prints (2 for sizes):
    with it, "4.300" in a column of whole numbers is 4300."""
    t = str(text or '').translate(_LOOKALIKE)
    t = re.sub(r'[^0-9.,-]', '', t).strip('-.,')
    t = t.replace('-', '')
    if not t or not re.search(r'\d', t):
        return None, ''
    if re.fullmatch(r'\d{1,3}(,\d{3})+(\.\d+)?', t):
        t = t.replace(',', '')
    elif re.fullmatch(r'\d{1,3}(\.\d{3})+', t) and decimals == 0:
        t = t.replace('.', '')
    elif re.fullmatch(r'\d+,\d{1,2}', t):
        t = t.replace(',', '.')
    elif re.fullmatch(r'\d+,\d{3}', t) and decimals == 0:
        t = t.replace(',', '')
    else:
        t = t.replace(',', '')
    if t.count('.') > 1:
        head, _, tail = t.rpartition('.')
        t = head.replace('.', '') + '.' + tail
    try:
        v = float(t)
    except ValueError:
        return None, ''
    return v, t


def _similar(a, b):
    import difflib
    return difflib.SequenceMatcher(None, a, b).ratio()


def _role_of(text):
    """Which column a heading names (fuzzy: bold headings photocopy badly)."""
    t = re.sub(r'[^A-Z0-9 /-]', ' ', str(text or '').upper())
    t = re.sub(r'\s+', ' ', t).strip()
    if not t:
        return None, 0
    best, score = None, 0.0
    words = t.split()
    for role, names in ROLE_WORDS:
        for nm in names:
            n = len(nm.split())
            cands = [' '.join(words[i:i + n]) for i in range(max(1, len(words) - n + 1))] + [t]
            s = max(_similar(c, nm) for c in cands)
            if role == 'no' and t != 'NO':
                s = 0
            if s > score:
                best, score = role, s
    return (best, score) if score >= 0.72 else (None, score)


def read_page(img, tess, engine, pool, carry=None):
    """One page -> {'rows': [[cell]], 'roles': [...], 'bands', 'strips', 'grey', ...}; cell = {'t', 'alt', 'box', 'ink'}.
    `carry` = the columns of the page before (a page that does not repeat the heading keeps them)."""
    Image, ImageFilter, _ = _pil()
    g, b, angle = prepare(img)
    hm, vm, rules, top, bot = grid(b)
    if len(rules) < 6:
        return None
    clean = b.copy()
    clean.paste(255, (0, 0), hm.filter(fast_filter.MaxFilter(3)))
    clean.paste(255, (0, 0), vm.filter(fast_filter.MaxFilter(3)))
    grey = g.copy()                                        # the grey page without its rules: what the reader is shown
    grey.paste(255, (0, 0), hm.filter(fast_filter.MaxFilter(5)))
    grey.paste(255, (0, 0), vm.filter(fast_filter.MaxFilter(5)))
    strips = [(rules[i] + 4, rules[i + 1] - 3) for i in range(len(rules) - 1)]
    if g.width - rules[-1] > 60:
        strips.append((rules[-1] + 4, g.width - 8))        # notes printed outside the table ("OK-9/2/23")
    bs = bands(clean, strips, top, bot)
    if not bs:
        return None

    def strip_read(si, numeric, scale):
        x0, x1 = strips[si]
        out = {}
        for w in _words(tess, grey.crop((x0, top, x1, bot)), numeric, 6, scale, engine):
            yc = top + w['y'] + w['h'] / 2
            bi = next((i for i, (y0, y1) in enumerate(bs) if y0 - 3 <= yc <= y1 + 3), None)
            if bi is not None:
                out.setdefault(bi, []).append(w)
        return {bi: ' '.join(w['t'] for w in sorted(ws, key=lambda w: w['x'])) for bi, ws in out.items()}

    # 1. every column as text, top to bottom — gives the heading (which column is which) and all the words
    text = list(pool.map(lambda si: strip_read(si, False, 2), range(len(strips))))
    # 2. the heading, read on its own: a tall narrow column read as a whole can lose a short bold word such as QTY
    zone = bs[min(len(bs) - 1, 11)][1] + 6

    def zone_read(si):
        x0, x1 = strips[si]
        out = {}
        for w in _words(tess, grey.crop((x0, top, x1, zone)), False, 6, 3, engine):
            yc = top + w['y'] + w['h'] / 2
            bi = next((i for i, (y0, y1) in enumerate(bs) if y0 - 3 <= yc <= y1 + 3), None)
            if bi is not None:
                out.setdefault(bi, []).append(w)
        return {bi: ' '.join(w['t'] for w in sorted(ws, key=lambda w: (round(w['y'] / 12), w['x']))) for bi, ws in out.items()}
    ztext = list(pool.map(zone_read, range(len(strips))))

    def figures(bi):                                       # in how many columns of this line a number stands: a line of goods has several
        return sum(1 for si in range(len(strips)) if re.fullmatch(r'\d[\d.,]*', (ztext[si].get(bi) or text[si].get(bi) or '').strip()))
    first_goods = next((bi for bi in range(min(len(bs), 12)) if figures(bi) >= 3), min(len(bs), 12))
    hdr_end = -1
    for bi in range(first_goods):
        if sum(1 for si in range(len(strips)) if _role_of(ztext[si].get(bi, ''))[0]) >= 2:
            hdr_end = bi
    roles = [None] * len(strips)
    if hdr_end >= 0:
        found = []
        for si in range(len(strips)):
            r, sc = _role_of(' '.join(ztext[si].get(bi, '') for bi in range(hdr_end + 1)))
            if r:
                found.append((sc, si, r))
        for sc, si, r in sorted(found, key=lambda f: (-f[0], f[1])):
            if r not in roles:
                roles[si] = r
        for si in range(len(strips)):                      # the heading as the reader will see it
            for bi in range(hdr_end + 1):
                if ztext[si].get(bi):
                    text[si][bi] = ztext[si][bi]
    elif carry and len(carry[0]) == len(strips):
        roles = list(carry[0])
    roles = _fill_roles(roles, text, bs, hdr_end)
    # 3. the number columns. Every value is read in two ways that fail in different places — plain, and sharpened (a photocopy
    #    blurs "17" into "7"; sharpening can close a "5" into a "9") — first the column as a whole (cheap), then, where the two
    #    do not say the same, the cell alone. Two readings that agree are taken; two that differ are never settled by a vote:
    #    the sheet's own sums decide (package rows), or the width of the ink (quantities), or a person does.
    num_cols = [si for si, r in enumerate(roles) if r in NUMERIC_ROLES]
    body = range(hdr_end + 1, len(bs))
    role_at = {si: roles[si] for si in num_cols}
    # how tall the figures are: the reader is best at figures about 34 px high, so every enlargement below is set from the
    # print itself ("enlarge twice" = twice a 17-px figure). Small print is enlarged more, large print less.
    hs = sorted(ink[0][3] - ink[0][1] for ink in (_ink(clean, (strips[si][0], bs[bi][0] - 2, strips[si][1], bs[bi][1] + 2))
                                                     for si in num_cols for bi in list(body)[::3][:30]) if ink)
    fit = max(0.4, min(2.0, TEXT_H / hs[len(hs) // 2])) if len(hs) >= 3 else 1.0
    num = lambda t, si: number(t, 0 if role_at[si] in WHOLE else None)[0] if t else None

    def col_read(job):
        si, mode = job
        x0, x1 = strips[si]
        y0, y1 = max(0, bs[hdr_end + 1][0] - 24) if hdr_end + 1 < len(bs) else top, min(g.height, bot + 12)
        im = grey.crop((x0, y0, x1, y1))
        z = 2 * fit
        im = im.resize((round(im.width * z), round(im.height * z)), Image.LANCZOS)
        if mode == 'sharp':
            im = im.filter(ImageFilter.UnsharpMask(*SHARP))
        out = {}
        for w in _words(tess, im, True, 6, 1, engine):
            yc = y0 + (w['y'] + w['h'] / 2) / z
            bi = next((i for i in body if bs[i][0] - 3 <= yc <= bs[i][1] + 3), None)
            if bi is not None:
                out.setdefault(bi, []).append(w)
        return {bi: ''.join(w['t'] for w in sorted(ws, key=lambda w: w['x'])) for bi, ws in out.items()}
    cjobs = [(si, mode) for si in num_cols for mode in ('plain', 'sharp')]
    column = dict(zip(cjobs, pool.map(col_read, cjobs)))
    box_of = lambda bi, si: (strips[si][0], bs[bi][0] - 2, strips[si][1], bs[bi][1] + 2)
    R = {(bi, si): {'cp': column[(si, 'plain')].get(bi, ''), 'cs': column[(si, 'sharp')].get(bi, '')} for bi in body for si in num_cols}
    ink = {k: _ink(clean, box_of(*k)) for k in R}
    qty_col = roles.index('qty') if 'qty' in roles else None

    def alone(job):
        bi, si, mode, scale = job
        return _cell_text(tess, grey, clean, box_of(bi, si), 'qty' if si == qty_col else True, engine, scale * fit, mode)

    def cells_read(jobs):
        jobs = [j for j in dict.fromkeys(jobs) if (TAG[j[2]] + str(j[3])) not in R[(j[0], j[1])]]
        for (bi, si, mode, scale), t in zip(jobs, pool.map(alone, jobs)):
            R[(bi, si)][TAG[mode] + str(scale)] = t or ''
    pair = lambda k: [(k[0], k[1], 'plain', 2), (k[0], k[1], 'sharp', 2)]
    # the width of the digits on this page, measured where the two column readings agree
    model = DIGIT_W
    if qty_col is not None:
        model = _widths([((num(R[(bi, qty_col)]['cp'], qty_col), 'same' if R[(bi, qty_col)]['cp'] and num(R[(bi, qty_col)]['cp'], qty_col) == num(R[(bi, qty_col)]['cs'], qty_col) else ''),
                          ink[(bi, qty_col)][1] if ink[(bi, qty_col)] else None) for bi in body])
    fits = lambda k, v: not ink[k] or _width_ok(ink[k][1], v, model)

    def agreed(k, a, b):
        x, y = num(R[k].get(a), k[1]), num(R[k].get(b), k[1])
        return x if x is not None and x == y else None
    # where the column readings differ, one of them is missing although the cell shows ink, or a quantity is wider or
    # narrower than its ink: the cell alone, both ways
    todo, challenge = [], set()
    for k in R:
        v = agreed(k, 'cp', 'cs')
        if (v is None and (ink[k] or R[k]['cp'] or R[k]['cs'])) or (v is not None and k[1] == qty_col and not fits(k, v)):
            todo += pair(k)
        elif v is not None and k[1] == qty_col and ink[k]:
            # 1C64b: a quantity has no sum to prove it, and the two column readings can share a mistake ("2" as "11", both
            # times). Every quantity is also read alone, twice: only where those two agree on another number is it disputed
            todo += pair(k)
            challenge.add(k)
    cells_read(todo)
    # a row of a package proves itself: L × W × H × packages = volume, weight × packages = total weight. Where it does not,
    # every cell of the row is read alone, both ways and at another size, so that the right figure is among the readings
    by_role = {r: si for si, r in enumerate(roles) if r in NUMERIC_ROLES}

    def first(k):
        r = R[k]
        for a, b in (('p2', 's2'), ('cp', 'cs')):
            v = agreed(k, a, b)
            if v is not None:
                return v
        return next((num(r[t], k[1]) for t in ('s2', 'cs', 'p2', 'cp') if num(r.get(t), k[1]) is not None), None)
    more = []
    for bi in body:
        if _row_kind(lambda r: first((bi, by_role[r])) if r in by_role else None)[0] == 'bad':
            for r in PACK:
                if r in by_role:
                    k = (bi, by_role[r])
                    more += pair(k) + [(bi, by_role[r], 'plain', 3), (bi, by_role[r], 'sharp', 3)]
    # a quantity whose two cell readings still differ: once more without the digits-only restriction ("1/1" keeps its stroke)
    if qty_col is not None:
        for bi in body:
            k = (bi, qty_col)
            if 'p2' in R[k] and k not in challenge and (agreed(k, 'p2', 's2') is None or not fits(k, agreed(k, 'p2', 's2'))):
                more += [(bi, qty_col, 'soft', 3), (bi, qty_col, 'plain', 3), (bi, qty_col, 'sharp', 3)] + ([(bi, qty_col, 'char', 2)] if ink[k] and ink[k][1] < 0.9 else [])
    cells_read(more)
    # the figures of a package row once more, read as single words: a reading that fails in other places than the line
    # readings above. It only adds a candidate — which one is right, the row's sums and the total row decide.
    if all(r in by_role for r in ('l', 'w', 'h')):
        cells_read([(bi, by_role[r], 'word', 2) for bi in body if all(first((bi, by_role[x])) for x in ('l', 'w', 'h')) for r in PACK if r in by_role])
    # a quantity of two figures or more, agreed by the line readings: once more as a single word (it fails elsewhere — a
    # black-and-white scan turns "300" into "360" for the line reader, not for the word reader). Where the two disagree,
    # the cell is read at more sizes and the clear majority stands; without one, it is for a person to look at.
    vote = {}
    if qty_col is not None:
        two = []
        for bi in body:
            k = (bi, qty_col)
            v = agreed(k, 'p2', 's2') if 'p2' in R[k] else agreed(k, 'cp', 'cs')
            if v is not None and v >= 10:
                two.append((bi, qty_col, 'word', 2))
        cells_read(two)
        disputed = []
        for bi, si, _, _ in two:
            k = (bi, si)
            v = agreed(k, 'p2', 's2') if 'p2' in R[k] else agreed(k, 'cp', 'cs')
            w = R[k].get('w2', '')
            if w and len(re.sub(r'\D', '', w)) == len(str(int(v))) and num(w, si) != v:
                disputed.append(k)
        cells_read([(bi, si, m, sc) for bi, si in disputed for m, sc in (('plain', 1), ('sharp', 1), ('plain', 1.5), ('sharp', 1.5), ('word', 1.5), ('word', 3), ('soft', 2))])
        for k in disputed:
            got = [num(R[k][t], k[1]) for t in R[k] if R[k][t]]
            got = [x for x in got if x is not None]
            tally = sorted(((got.count(x), x) for x in set(got)), reverse=True)
            vote[k] = tally[0][1] if tally and (len(tally) == 1 or tally[0][0] >= 1.5 * tally[1][0]) else None
    done = {}
    for k in R:
        r, role = R[k], role_at[k[1]]
        texts = [r[t] for t in ('s2', 'p2', 'cs', 'cp', 's3', 'p3', 'c2') if r.get(t)]
        # the word reading counts only where it differs in a figure, not in what it is known to lose (a decimal point, a digit)
        w2, main = r.get('w2', ''), next((t for t in texts if num(t, k[1]) is not None), '')
        if w2 and main and len(re.sub(r'\D', '', w2)) == len(re.sub(r'\D', '', main)) and (role in WHOLE or re.search(r'[.,]', w2)):
            texts.append(w2)
        cell, col_ = agreed(k, 'p2', 's2'), agreed(k, 'cp', 'cs')
        v, state = None, 'empty'
        if 'p2' not in r or (k in challenge and (cell is None or cell == col_)):
            v, state = col_, ('same' if col_ is not None else 'empty')   # the column readings agreed and nothing spoke against them
        elif cell is not None and (col_ is None or col_ == cell):
            v, state = cell, 'same'
        elif texts:
            v, state = first(k), 'doubt'
            if role == 'qty':
                # the two readings of the cell differ (often: one of them saw nothing). The readings at another size have a
                # say: one number and nothing against it is that number; otherwise the most-read one is shown, and flagged
                c_ = _candidates(texts, 'qty')
                if len(c_) == 1 and c_[0][1] >= 2:
                    v, state = c_[0][0], 'same'
                elif c_ and col_ is not None and c_[0][0] == col_ and c_[0][1] >= 3 and len(c_) == 2 and c_[1][1] == 1:
                    v, state = col_, 'voted'               # 1C64b: both column readings and one cell reading against a single other
                elif c_:
                    v = c_[0][0] if c_[0][1] > (c_[1][1] if len(c_) > 1 else 0) else v
        if role == 'qty' and texts:
            m = next((m_ for m_ in (re.fullmatch(r'(\d{1,3})\s*/\s*(\d{1,3})', str(r.get(t_) or '').strip()) for t_ in ('x3', 'p2', 's2', 'p3', 's3', 'c2')) if m_), None)
            if m and all(re.sub(r'\D', '', x) in (m.group(1) + m.group(2), m.group(1), m.group(2)) for x in texts):
                v, state, texts = f'{m.group(1)}/{m.group(2)}', 'same', [f'{m.group(1)}/{m.group(2)}']   # "1/1": one short, one long
            elif ink[k] and (state == 'doubt' or (v is not None and not fits(k, v))):
                kept = _candidates(_by_shape(texts, ink[k][1], model), 'qty')
                if len(_candidates(texts, 'qty')) > 1 and len(kept) == 1:
                    v, state = kept[0][0], 'voted'         # the width of the ink told the readings apart
                elif v is not None and not fits(k, v):
                    state = 'odd'                          # the readings agree, but the ink is too wide or too narrow for the number
            if v is None and state != 'same':
                state = 'doubt' if (ink[k] or texts) else 'empty'
        if v is None and state == 'empty' and ink[k] and role == 'qty':
            state = 'doubt'                                # ink in the cell and no reading gave a number
        if role == 'qty' and ink[k] and isinstance(v, (int, float)):
            # 1C64b: a "1" with a long flag is read as 4. A 4 has its cross-bar low and a narrow top; a 1 a wide flag on top
            # and only its stem and foot below. Read as 4 without that shape: flagged; read both ways: the shape decides
            got = {num(t, k[1]) for t in texts} - {None}
            low, top = _bar(clean, box_of(*k), ink[k][0]), _bar(clean, box_of(*k), ink[k][0], 0, 0.3)
            is4, is1 = low >= 0.9 and top <= 0.6, low < 0.9 and top >= 0.7
            if got and got <= {1.0, 4.0} and len(got) == 2 and is1 != is4:
                v, state = (4.0 if is4 else 1.0), 'voted'
            elif v == 4 and state in ('same', 'voted') and not is4:
                state = 'odd'
        if role == 'qty' and k in vote:
            alts = [t for t in (r.get(x) for x in r) if t and num(t, k[1]) is not None]
            texts = list(dict.fromkeys(texts + alts))
            v, state = (vote[k], 'voted') if vote[k] is not None else (v, 'doubt')
        done[k] = {'v': v, 'state': state, 'reads': texts, 'ink': bool(ink[k]) or bool(texts)}
    # the package numbers are bold and carry the whole structure: read each of them alone as well
    pkg_col = roles.index('pkg') if 'pkg' in roles else 0
    pjobs = list(body)
    pbox = {bi: (strips[pkg_col][0], bs[bi][0] - 2, strips[pkg_col][1], bs[bi][1] + 2) for bi in pjobs}
    palone = dict(zip(pjobs, pool.map(lambda bi: _cell_text(tess, grey, clean, pbox[bi], False, engine, 3, 'plain'), pjobs)))
    rows = []
    for bi in body:
        row = []
        for si in range(len(strips)):
            box = (strips[si][0], bs[bi][0], strips[si][1], bs[bi][1])
            if si in num_cols:
                row.append(dict(done[(bi, si)], t=done[(bi, si)]['reads'][0] if done[(bi, si)]['reads'] else '', box=box))
            elif si == pkg_col:
                a, c = palone.get(bi), text[si].get(bi, '')
                row.append({'t': a if a else c, 'reads': [x for x in (a, c) if x], 'ink': a is not None, 'box': box})
            else:
                row.append({'t': text[si].get(bi, ''), 'reads': [], 'ink': bool(text[si].get(bi)), 'box': box})
        rows.append(row)
    head = [' '.join(text[si].get(bi, '') for bi in range(0, hdr_end + 1)).strip() for si in range(len(strips))]
    return {'rows': rows, 'roles': roles, 'head': head, 'bands': bs[hdr_end + 1:], 'strips': strips, 'grey': g, 'read': grey, 'angle': angle, 'top': top, 'bot': bot,
            'hdr': hdr_end >= 0, 'headTop': bs[0][0] if hdr_end >= 0 else None}


def _candidates(reads, role, wide=False):
    """Every number the readings of one cell could mean, most-voted first: [(value, votes)].
    wide=True adds what a lost decimal point would give ("675" in a column of sizes = 6.75) with no vote of its own."""
    count, order = {}, []
    for t in reads:
        v = number(t, 0 if role in WHOLE else None)[0]
        if v is None or (role in WHOLE and not float(v).is_integer()):
            continue
        v = round(v, 3)
        if v not in count:
            order.append(v)
        count[v] = count.get(v, 0) + 1
    if wide and role not in WHOLE:
        for v in list(order):
            if v >= 100 and float(v).is_integer() and round(v / 100, 3) not in count:
                count[round(v / 100, 3)] = 0
                order.append(round(v / 100, 3))
    return sorted(((v, count[v]) for v in order), key=lambda c: -c[1])


DIGIT_W = (0.45, 0.66, 0.09)      # ink width ÷ height of "1", of any other digit, of the gap between two digits


def _widths(samples):
    """How wide the digits of this page are, measured on the quantities all readings agree on.
    samples: [((value, state), width ÷ height)] -> (w of "1", w of another digit, gap); the usual values where too few agree."""
    one, other, two = [], [], []
    for (v, st), ratio in samples:
        if st != 'same' or not ratio or v is None:
            continue
        t = str(int(v))
        if t == '1':
            one.append(ratio)
        elif len(t) == 1:
            other.append(ratio)
        elif len(t) == 2 and '1' not in t:
            two.append(ratio)
    med = lambda a: sorted(a)[len(a) // 2]
    w1 = med(one) if len(one) >= 4 else DIGIT_W[0]
    wd = med(other) if len(other) >= 6 else DIGIT_W[1]
    gap = max(0.05, min(0.14, med(two) - 2 * wd)) if len(two) >= 4 and len(other) >= 6 else DIGIT_W[2]
    if not (0.25 <= w1 < wd <= 1.0):
        return DIGIT_W
    return w1, wd, gap


def _width_of(value, model):
    """How wide (÷ its height) the ink of a whole number is on this page."""
    w1, wd, gap = model
    t = str(int(round(float(value))))
    return sum(w1 if ch == '1' else wd for ch in t) + gap * (len(t) - 1)


def _width_ok(ratio, value, model):
    """The ink is as wide as this number would be (a dropped or an added digit is at least half a digit off). A single
    figure: a "1" is narrow and every other figure is wide — a narrow ink read as "7" is a "1" misread, and the reverse."""
    t = str(int(round(float(value))))
    if len(t) == 1:
        mid = (model[0] + model[1]) / 2
        return ratio < mid + 0.06 if t == '1' else mid - 0.06 < ratio <= model[1] + 0.3
    return abs(ratio - _width_of(value, model)) <= 0.3 + 0.08 * (len(t) - 1)


def _by_shape(reads, ratio, model):
    """Readings that differ, and the width of the ink: when exactly one of the numbers read fits that width, the readings that
    say otherwise are dropped and the shape counts as one more reading for it."""
    cands = _candidates(reads, 'qty')
    if len(cands) < 2:
        return reads
    off = sorted((abs(ratio - _width_of(v, model)), v) for v, _ in cands)
    if _width_ok(ratio, off[0][1], model) and off[1][0] >= off[0][0] + 0.17:
        keep = off[0][1]
        return [t for t in reads if number(t, 0)[0] == keep] + [str(int(keep))]
    return reads


def _fits(l, w, h, cbm, k):
    calc = l * w * h * k
    return abs(cbm - calc) <= max(0.02, calc * 0.01)


PACK = ('l', 'w', 'h', 'cbm', 'kg', 'kgTotal')


def _row_kind(val):
    """How the numbers of one line stand to each other. val(role) -> number or None.
    -> (kind, k, proved, failed): kind 'blank' (no package numbers) · 'total' (the total row at the foot) · 'other' (a helper
       line: "3 ×", the weight of a group) · 'ok' · 'bad'; k = how many packages the line's own arithmetic says;
       proved = the roles in an equation that holds; failed = which equation does not ('volume', 'weight', 'size')."""
    l, w, h, cbm, kg, kt = (val(r) for r in PACK)
    if not any(x for x in (l, w, h, cbm, kg, kt)):
        return 'blank', None, (), ()
    if not (l or w or h) and kg and (cbm or kt):
        return 'total', None, (), ()
    if not (l and w and h):
        if cbm and sum(1 for x in (l, w, h) if x) >= 1:
            return 'bad', None, (), ('size',)              # a package row with one of its sizes not read
        return 'other', None, (), ()                       # "3 ×" / the weight of a group: lines the sheet adds for the reader
    if not kg:
        return 'bad', None, (), ('size',)
    k, proved, failed = None, [], []
    if cbm:
        k = max(1, round(cbm / (l * w * h)))
        if _fits(l, w, h, cbm, k):
            proved += ['l', 'w', 'h', 'cbm']
        else:
            failed.append('volume')
            k = None
    if kt:
        k2 = max(1, round(kt / kg))
        if abs(kt - kg * k2) > 1 or (k is not None and k2 != k):
            failed.append('weight')
        else:
            k = k2
            proved += ['kg', 'kgTotal']
    return ('bad' if failed else 'ok'), k, tuple(proved), tuple(failed)


def _ways(cands, k_fix=None):
    """Every way to read the six numbers of a package row so that its sums hold, as {role: value} — only the ways that
    prove the most (both sums where the row prints both). cands: role -> [values], most trusted first. k_fix: how many
    packages the row stands for, where no total weight is read to prove it (a figure misread by a factor must not be
    "explained" as nine packages)."""
    import itertools
    opts = [cands.get(r) or [None] for r in PACK]
    found, most = [], 0
    for combo in itertools.islice(itertools.product(*opts), 20000):
        v = dict(zip(PACK, combo))
        kind, k, proved, _ = _row_kind(v.get)
        if kind != 'ok' or len(proved) < 4 or (k_fix is not None and not v['kgTotal'] and k != k_fix):
            continue
        most = max(most, len(proved))
        found.append((len(proved), v))
    out, seen = [], set()
    for n, v in found:
        key = (v['l'], v['w'], v['h'], v['kg'])
        if n == most and key not in seen:
            seen.add(key)
            out.append(v)
    return out


def _loops(value):
    """How many closed loops the digits of a number have (8 two; 0, 4, 6, 9 one). Blur and sharpening close an open figure —
    a 5 turns into a 9, a 3 into an 8 — far more often than they open one: of two readings, fewer loops is the likelier."""
    return sum({'8': 2, '0': 1, '4': 1, '6': 1, '9': 1}.get(ch, 0) for ch in str(int(round(float(value or 0)))))


def _near(a, b):
    """Two numbers as printed differ by one character: a digit dropped, added or misread ("2.4" for "2.47")."""
    x, y = (f'{v:.2f}'.rstrip('0').rstrip('.') for v in (a, b))
    if x == y:
        return True
    if abs(len(x) - len(y)) > 1:
        return False
    if len(x) == len(y):
        return sum(1 for p, q in zip(x, y) if p != q) == 1
    lo, hi = sorted((x, y), key=len)
    return any(hi[:i] + hi[i + 1:] == lo for i in range(len(hi)))


def _solve(val):
    """A package row whose volume does not add up although its weight does: when changing ONE of length, width, height or
    volume by a single character makes L × W × H × packages = volume exactly, that is the figure — "2.4" was "2.47".
    -> (role, value) or None (nothing fits, or more than one figure would)."""
    l, w, h, cbm, kg, kt = (val.get(r) for r in PACK)
    if not (l and w and h and cbm and kg and kt):
        return None
    k = max(1, round(kt / kg))
    if abs(kt - kg * k) > 1:
        return None
    hits = []
    for role, others in (('l', w * h), ('w', l * h), ('h', l * w)):
        x = round(cbm / (k * others), 2)
        if 0.02 <= x <= 40 and abs(round(x * others * k, 2) - cbm) <= 0.006 and _near(x, val[role]):
            hits.append((role, x))
    x = round(l * w * h * k, 2)
    if _near(x, cbm):
        hits.append(('cbm', x))
    return hits[0] if len(hits) == 1 else None


def _fill_roles(roles, text, bs, hdr_end):
    """Columns the heading did not name are told by what stands in them: after the weight come L, W, H; the first number
    column right of the pick-up point is the boxed total weight; the widest column of words is the description."""
    n = len(roles)
    body = range(hdr_end + 1, len(bs))

    def share_numeric(si):
        vals = [text[si].get(bi, '') for bi in body if text[si].get(bi)]
        return (sum(1 for v in vals if number(v)[0] is not None and not re.search(r'[A-Za-z]{2,}', v)) / len(vals), len(vals)) if vals else (0, 0)
    if 'kg' in roles:
        k = roles.index('kg')
        nxt = [si for si in range(k + 1, n) if roles[si] is None][:3]
        if len(nxt) == 3 and 'l' not in roles and nxt == [k + 1, k + 2, k + 3]:
            roles[k + 1], roles[k + 2], roles[k + 3] = 'l', 'w', 'h'
        if 'cbm' not in roles and k + 4 < n and roles[k + 4] is None:
            roles[k + 4] = 'cbm'
    if 'desc' not in roles:
        free = [si for si in range(n) if roles[si] is None]
        if free:
            wide = max(free, key=lambda si: sum(len(text[si].get(bi, '')) for bi in body))
            roles[wide] = 'desc'
    if 'cbm' in roles and 'kgTotal' not in roles:
        for si in range(roles.index('cbm') + 1, n):
            if roles[si] is None:
                sh, cnt = share_numeric(si)
                if cnt >= 2 and sh >= 0.7:
                    roles[si] = 'kgTotal'
                    break
    if 'pkg' not in roles and roles and roles[0] is None:
        roles[0] = 'pkg'
    if 'qty' not in roles and 'desc' in roles:             # the quantity stands right of the description, before the unit
        d = roles.index('desc')
        # 1D01: the one column between the description and the unit is the quantity, however badly its figures read as words
        # (a lone "1" reads as "al") — it was left out without a word when its heading was not read either
        between = d + 2 < n and roles[d + 1] is None and roles[d + 2] == 'uom'
        if d + 1 < n and roles[d + 1] is None and (between or share_numeric(d + 1)[0] >= 0.7):
            roles[d + 1] = 'qty'
    if 'qty' in roles and 'uom' not in roles and roles.index('qty') + 1 < n and roles[roles.index('qty') + 1] is None:
        roles[roles.index('qty') + 1] = 'uom'
    if 'desc' in roles and 'no' not in roles:
        d = roles.index('desc')
        if d >= 2 and roles[1] is None:
            roles[1] = 'no'
        if d >= 3 and roles[2] is None:
            roles[2] = 'code'
    return ['note' if r is None else r for r in roles]


# ───────── the words that carry the structure: package numbers, counts, units ─────────
PACK_WORDS = ('PACKAGE', 'PACKAGES', 'CASE', 'CASES', 'CRATE', 'CRATES', 'PALLET', 'PALLETS', 'BUNDLE', 'BUNDLES', 'SKID', 'SKIDS', 'BOX', 'BOXES',
              'UNIT', 'UNITS', 'PCS', 'DRUM', 'DRUMS', 'ROLL', 'ROLLS', 'COIL', 'COILS', 'PKG', 'PKGS')
UOMS = ('PCS', 'PC', 'NOS', 'NO', 'SET', 'SETS', 'UNIT', 'UNITS', 'LGHS', 'LGTHS', 'LGTH', 'LGHT', 'LGH', 'LENGTH', 'LENGTHS', 'BAGS', 'BAG', 'BALES', 'BALE', 'ROLLS', 'ROLL', 'PAILS', 'PAIL',
        'METER', 'METERS', 'FT', 'SHTS', 'CAN', 'CANS',
        'TINS', 'TIN', 'COILS', 'COIL', 'SEC', 'LOT', 'LOTS', 'KG', 'KGS', 'MTR', 'M', 'PRS', 'PAIRS', 'PAIR', 'SHT', 'SHEETS', 'SHEET', 'BOX', 'BOXES', 'DRUM', 'DRUMS',
        'CTN', 'CTNS', 'PKT', 'PKTS', 'BTL', 'BTLS', 'LITRE', 'LTR', 'EA', 'X')
_TO_LETTER = str.maketrans({'0': 'O', '1': 'I', '5': 'S', '8': 'B', '6': 'G', '2': 'Z', '|': 'I', '!': 'I', '$': 'S'})
_ID_LOOK = {'1': 'LI', 'l': 'LI', 'I': 'LI', '|': 'LI', '!': 'LI', '6': 'GC', '0': 'ODQ', '8': 'B', '7': 'T', '5': 'S', '2': 'Z', 'C': 'G', 'G': 'C', 'O': 'DQ', 'D': 'O', 'Q': 'O', 'i': 'LI'}


def _best_word(word, vocab, floor=0.74):
    w = re.sub(r'[^A-Z]', '', str(word or '').upper().translate(_TO_LETTER))
    if not w:
        return ''
    if w in vocab:
        return w
    best = max(vocab, key=lambda v: (_similar(w, v), -abs(len(v) - len(w))))
    return best if _similar(w, best) >= floor else ''


def fix_uom(text):
    t = str(text or '').strip()
    if not t or t in ('-', '—', '–', '_'):
        return t
    return _best_word(t, UOMS, 0.66) or t.upper()


def fix_pkg_cell(text, prefix=''):
    """'1-3' -> 'L-3' (when the list numbers its packages L-…), 'L—55 T0' -> 'L-55 TO', '(11 CRATE5)' -> '(11 CRATES)'."""
    t = re.sub(r'\s+', ' ', re.sub(r'[—–_~=−‐‑]+', '-', str(text or ''))).strip()
    t = re.sub(r'^([A-Za-z|!]{1,3})\s*[.:]\s*(?=\d)', r'\1-', t)                 # "L.7" / "L:7": the hyphen read as a dot
    if not t:
        return ''
    m = re.match(r'^[(\[{|I]\s*([0-9OIlS|]{1,4})\s*([A-Za-z0-9$|!]{2,9})\s*[)\]}|I]?\.?$', t)
    if m:
        n = number(m.group(1))[0]
        word = _best_word(m.group(2), PACK_WORDS)
        if n and word:
            return f'({int(n)} {word})'
    m = re.match(r'^([A-Za-z0-9|!]{1,3})\s*-\s*([0-9OIlSBZ|]{1,4})([A-Za-z]?)\s*((?:T[O0o]|10|TQ)\.?)?$', t)
    if m:
        pre, num = m.group(1).upper(), number(m.group(2))[0]
        if prefix and pre != prefix and len(pre) == len(prefix) and all(a == b or b in _ID_LOOK.get(a, '') for a, b in zip(m.group(1), prefix)):
            pre = prefix
        pre = pre.translate(_TO_LETTER) if not re.fullmatch(r'[A-Z]{1,3}', pre) else pre
        if num is not None and re.fullmatch(r'[A-Z]{1,3}', pre):
            return f'{pre}-{int(num)}{m.group(3).upper()}' + (' TO' if m.group(4) else '')
    if re.fullmatch(r'T[O0o]\.?', t):
        return 'TO'
    return t


def _dominant_prefix(cells):
    count = {}
    for t in cells:
        m = re.match(r'^\s*([A-Z]{1,3})\s*[-—–]\s*\d{1,4}', str(t or ''))
        if m:
            count[m.group(1)] = count.get(m.group(1), 0) + 1
    return max(count, key=count.get) if count else ''


# ───────── pages -> the rows of the list ─────────
def _pdf_pages(blob):
    """-> (number of pages, generator of the pages as grey images at A4 / 300 dpi)."""
    Image = _pil()[0]
    try:
        import fitz
        doc = fitz.open(stream=blob, filetype='pdf')
    except Exception as exc:
        raise ScanError('This PDF could not be opened: ' + str(exc)[:120])
    n = len(doc)
    if n > MAX_PAGES:
        raise ScanError(f'This scan has {n} pages; at most {MAX_PAGES} can be read at once')

    def pages():
        for page in doc:
            r = page.rect
            z = SHORT_SIDE / max(1.0, min(r.width, r.height))
            pm = page.get_pixmap(matrix=fitz.Matrix(z, z))
            yield Image.frombytes('RGB' if getattr(pm, 'n', 3) >= 3 else 'L', (pm.width, pm.height), pm.samples).convert('L')
    return n, pages()


def _image_pages(blob):
    Image = _pil()[0]
    try:
        im = Image.open(io.BytesIO(blob))
        n = min(getattr(im, 'n_frames', 1), MAX_PAGES)
    except Exception:
        raise ScanError('This picture could not be opened. Use PDF, PNG, JPG or TIFF.')

    def pages():
        for i in range(n):
            im.seek(i)
            yield im.convert('L')
    return n, pages()


def _turned(img, tess, engine, pool, carry):
    """The page read the right way up: as scanned, or turned when it was fed in sideways / upside down."""
    Image = _pil()[0]
    first = read_page(img, tess, engine, pool, carry)
    if first and first['hdr']:
        return first
    if first and carry:
        w, prev = [b - a for a, b in first['strips']], carry[1]
        off = lambda a, b: max(abs(x - y) / max(x, y) for x, y in zip(a, b)) if len(a) == len(b) else 9
        if off(w, prev) <= 0.2 or off(w, prev) <= off(w[::-1], prev):
            return first
        p = read_page(img.transpose(Image.ROTATE_180), tess, engine, pool, carry)   # the same columns, mirrored: upside down
        if p:
            p['turn'] = True
            return p
        return first
    best = first
    for turn in (Image.ROTATE_180, Image.ROTATE_90, Image.ROTATE_270):
        p = read_page(img.transpose(turn), tess, engine, pool, carry)
        if p and p['hdr']:
            p['turn'] = True
            return p
        if p and not best:
            best = p
    return best


LABELS = r'END\s*USERS?|SERIAL\s*NO|CAPACITY|DATE|MODEL|PACKING\s+LIST|PROJECT'
HEAD_WORDS = r'\b(?:MEASUREMENTS?|WEIGHT|TOTAL|VOLUME|DESCRIPTIONS?|ITEMS?|CODE|QTY|UOM|PICK|POINT|PACKAGES?|KGS?|NO\.? OF)\b'


def _info_lines(grey, y1, tess, engine, table_top=0):
    """What stands above the goods (end user, serial no., capacity, date): one cell per label, so "SERIAL NO.: BMWT 0777" is found
    wherever on its line it stands. Words of the table heading that share a line with it are cut off; inside the table frame
    (below `table_top`) only labelled cells are kept — the heading itself is written out in its canonical form."""
    words = _words(tess, grey.crop((0, 0, grey.width, max(40, y1))), False, 6, 1, engine)
    lines = []
    for w in sorted(words, key=lambda w: (w['y'] + w['h'] / 2, w['x'])):
        for ln in lines:
            if abs(ln['y'] - (w['y'] + w['h'] / 2)) <= max(8, w['h'] * 0.6):
                ln['w'].append(w)
                break
        else:
            lines.append({'y': w['y'] + w['h'] / 2, 'w': [w]})
    out = []
    for ln in lines:
        t = ' '.join(w['t'] for w in sorted(ln['w'], key=lambda w: w['x']))
        t = re.sub(r'[|\[\]{}_~=]+', ' ', t)
        parts = [x.strip() for x in re.split(r'(?=\b(?:' + LABELS + r')\b)', t, flags=re.I) if x.strip()]
        cells = []
        for x in parts:
            labelled = bool(re.match(LABELS, x, re.I))
            if labelled and not re.match(r'PACKING', x, re.I):
                m = re.search(HEAD_WORDS, x[6:], re.I)
                if m:
                    x = x[:6 + m.start()].strip()
            if x and (labelled or ln['y'] < table_top):
                cells.append(re.sub(r'\s+', ' ', x))
        if cells:
            out.append(cells)
    return out


COLS = ['pkg', 'no', 'code', 'desc', 'qty', 'uom', 'kg', 'l', 'w', 'h', 'cbm', 'pickup', 'kgTotal']


def _value(text, role):
    """The number of a cell as the sheet reader wants it: a number, or '' when nothing readable stands there."""
    v = number(text, 0 if role in WHOLE else None)[0]
    if v is None:
        return ''
    return int(v) if float(v).is_integer() and role in WHOLE else v




def _jpeg(img, q=70):
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=q)
    return buf.getvalue()


def _is_total(out):
    c = {r: out[i] for i, r in enumerate(COLS)}
    return not c['pkg'] and c['kg'] not in ('', None) and c['cbm'] not in ('', None) and c['l'] in ('', None) and c['h'] in ('', None)


def read_images(images, name='', total=0):
    """Pages (PIL images) -> [ScanRows], one per table: the grid read_sheet reads, plus .meta = where every value came from
    and how sure it is. A new table starts at a heading that follows a total row (a second shipment in the same scan)."""
    import time
    tess, engine = _tess()
    t0 = time.time()
    out_sheets, cur, carry = [], None, None
    shared = {'pages': [], 'engine': engine, 'nPages': 0, 'skipped': [], 'turned': [], 'name': name}
    workers = max(2, min(8, (os.cpu_count() or 4)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for pi, img in enumerate(images):
            shared['nPages'] += 1
            _tell(name, pi + 1, total or pi + 1)
            P = _turned(img, tess, engine, pool, carry)
            if not P or 'kg' not in P['roles'] or 'l' not in P['roles']:
                shared['skipped'].append(pi + 1)
                shared['pages'].append(None)
                continue
            roles = P['roles']
            notes = [i for i, r in enumerate(roles) if r == 'note']
            if cur is None or (P['hdr'] and cur.meta['closed']):
                cur = ScanRows()
                cur.meta = dict(shared=shared, cells={}, closed=False, firstPage=pi + 1, **{k: shared[k] for k in ('engine', 'name')})
                out_sheets.append(cur)
                for line in _info_lines(P['read'], P['bands'][0][0] if P['bands'] else P['top'], tess, engine, P['top']):
                    cur.append(line)
                cur.append([HEADER[c] for c in COLS] + [''] * len(notes))
            rows, cells = cur, cur.meta['cells']
            carry = (roles, [b - a for a, b in P['strips']])
            shared['pages'].append(_jpeg(P['grey']))
            if P.get('turn'):
                shared['turned'].append(pi + 1)
            col = {r: roles.index(r) for r in COLS if r in roles}
            prefix = _dominant_prefix(fix_pkg_cell(r[col['pkg']]['t']) for r in P['rows']) if 'pkg' in col else ''
            for r in P['rows']:
                ri, out = len(rows), []
                where = {'page': pi, 'y0': r[0]['box'][1], 'y1': r[0]['box'][3]}
                # the numbers of the line as read; then the line as a whole has to add up
                val, state, reads = {}, {}, {}
                for role in NUMERIC_ROLES:
                    c = r[col[role]] if role in col else None
                    reads[role] = c['reads'] if c else []
                    val[role], state[role] = (c['v'], c['state']) if c else (None, 'empty')
                kind, k, proved, failed = _row_kind(lambda x: val[x] if isinstance(val[x], (int, float)) else None)
                if kind in ('ok', 'bad'):
                    def cand_of(wide):
                        out = {}
                        for role in PACK:
                            cs_ = [v for v, _ in _candidates(reads[role], role, wide)]
                            out[role] = ([val[role]] if val[role] is not None else []) + [v for v in cs_ if v != val[role]]
                        return out
                    # what the readings say first; a lost decimal point ("675" for 6.75) only where nothing read adds up
                    ways = _ways(cand_of(False), k if kind == 'ok' else 1) or (_ways(cand_of(True), 1) if kind == 'bad' else [])
                    pick = None
                    if len(ways) == 1:
                        pick = ways[0]
                    elif len(ways) > 1:
                        # more than one reading adds up (a "5" or a "9" in the weight and in the total weight alike): the one
                        # that keeps most of what was read stands for now, and the row is marked — the total row may settle it
                        pick = min(ways, key=lambda v: (_loops(v['kg']), sum(1 for x in PACK if v[x] != val[x])))
                        cells[(ri, 'ways')] = ways
                    elif 'volume' in failed and 'weight' not in failed:
                        one = _solve(val)
                        if one:
                            pick = dict(val, **{one[0]: one[1]})
                    if pick:
                        for role in PACK:
                            if pick[role] != val[role]:
                                state[role] = 'arith'
                            val[role] = pick[role]
                        kind, k, proved, failed = _row_kind(val.get)
                    if kind == 'bad':
                        if 'volume' in failed or 'size' in failed:
                            for role in ('l', 'w', 'h', 'cbm'):
                                if val[role] is not None or reads[role]:
                                    state[role] = 'doubt'
                        if 'weight' in failed:
                            state['kgTotal'] = 'doubt'
                        cells[(ri, 'row')] = failed
                    for role in proved:
                        if state[role] != 'arith':
                            state[role] = 'proved'
                    if (ri, 'ways') in cells:
                        for role in ('l', 'w', 'h', 'kg'):
                            if len({w_[role] for w_ in cells[(ri, 'ways')]}) > 1:
                                state[role] = 'doubt'
                if k:
                    cells[(ri, 'k')] = k
                if kind in ('ok', 'bad'):
                    cells[(ri, 'kind')] = kind
                for ci, role in enumerate(COLS):
                    c = r[col[role]] if role in col else None
                    if c is None:
                        out.append('')
                        continue
                    t = c['t']
                    if role in NUMERIC_ROLES:
                        v = val[role]
                        t = '' if v is None else (v if isinstance(v, str) else int(v) if role in WHOLE else v)
                        if v is not None or reads[role] or state[role] == 'doubt':
                            cells[(ri, ci)] = dict(where, box=c['box'], reads=reads[role], state=state[role], role=role)
                    elif role == 'pkg':
                        both = [fix_pkg_cell(x, prefix) for x in c['reads']] or ['']
                        # two readings of the number: the one that looks like a package number or a count note stands
                        t = next((x for x in both if re.match(r'^[A-Z]{1,3}-\d', x) or _NOTE.match(x)), both[0])
                        if t:
                            cells[(ri, ci)] = dict(where, box=c['box'], reads=c['reads'], state='text', role=role)
                    elif role == 'uom':
                        t = fix_uom(t)
                    elif role == 'no':
                        t = t.strip()
                        t = _value(t, 'no') if re.fullmatch(r'[\dOIlS|.,]{1,3}', t or '') else ('' if t in ('-', '—', '.', ',') else t)
                    elif role == 'code':
                        t = t.strip()
                    out.append(t)
                for ni in notes:
                    out.append(r[ni]['t'])
                if any(x not in ('', None) for x in out):
                    rows.append(out)
                    cells[(ri, 'band')] = where
                    if _is_total(out):
                        cur.meta['closed'] = True
    if not out_sheets:
        raise ScanError('No packing-list table was found on this scan: the pages need the ruled table with its columns (description, weight, L / W / H). '
                        'If the scan is very faint or cut off, scan it again at 300 dpi, or upload the Excel file.')
    shared['seconds'] = round(time.time() - t0, 1)
    return out_sheets


def sheets(blob, name=''):
    """A scanned PDF or a picture -> [(sheet name, ScanRows)]."""
    low = (name or '').lower()
    total, pages = _pdf_pages(blob) if (low.endswith('.pdf') or blob[:5] == b'%PDF-') else _image_pages(blob)
    found = read_images(pages, name, total)
    return [('scan' if len(found) == 1 else f'scan {i + 1}', rows) for i, rows in enumerate(found)]


# ───────── the list as a whole: counts, numbering, totals — and what is left for a person to look at ─────────
C = {r: i for i, r in enumerate(COLS)}
_NOTE = re.compile(r'^\(\s*(\d{1,4})\s*([A-Z]{2,9})\s*\)$', re.I)
FIELD = {'qty': 'quantity', 'kg': 'weight', 'l': 'length', 'w': 'width', 'h': 'height', 'cbm': 'volume', 'kgTotal': 'total weight'}


def _block_cells(rows, r, i):
    """The package-number cells of package i: [(row, text)] from its first row to the row before the next package."""
    pk = r['packages']
    end = min(len(rows), pk[i]['row'] + 6, pk[i + 1]['row'] if i + 1 < len(pk) else len(rows))
    return [(j, str(rows[j][0] or '').strip()) for j in range(pk[i]['row'], max(end, pk[i]['row'] + 1))]


def _span(rows, r, i):
    """-> (prefix, first number, last number, row of the cell holding the last number or None) of package i; None when its
    number is not of the plain kind (L-12A, no number)."""
    import packing_list as PL
    blk = _block_cells(rows, r, i)
    text = ' '.join(t for _, t in blk if not _NOTE.match(t))
    m = PL.RANGE.match(text)
    if m and int(m.group(4)) >= int(m.group(2)):
        last_row = next((j for j, t in blk if re.search(r'(?<!\d)' + m.group(4) + r'\s*$', t) and not _NOTE.match(t)), None)
        return m.group(1).upper(), int(m.group(2)), int(m.group(4)), last_row
    m = PL.PKG_ID.match(text)
    if m and not m.group(3):
        return m.group(1).upper(), int(m.group(2)), int(m.group(2)), None
    return None


def _fix_counts(rows, r, cells, fixes):
    """A line of identical packages says how many it stands for three times: in its numbers ("L-55 TO L-65"), in the note
    under them ("(11 CRATES)") and in its arithmetic (volume ÷ L × W × H, total weight ÷ weight). Where the arithmetic and one
    of the two wordings agree, the third was misread and is put right."""
    changed = False
    pk = r['packages']
    for i, p in enumerate(pk):
        ri = p['line'] - 1
        k = cells.get((ri, 'k'))
        if not k or k == p['n']:
            continue
        by_weight = (cells.get((ri, C['kgTotal'])) or {}).get('state') in ('proved', 'arith')
        if not (by_weight or k <= 40):
            continue                                       # 1 % of a big volume is more than one package: not proof enough
        blk = _block_cells(rows, r, i)
        note = next(((j, int(m.group(1)), m.group(2).upper()) for j, t in blk for m in [_NOTE.match(t)] if m and j >= p['line'] - 1), None)
        sp = _span(rows, r, i)
        n_range = sp[2] - sp[1] + 1 if sp else None
        if note and note[1] != k and (n_range == k or (n_range == 1 and sp[3] is None and k > 1 and by_weight) or (n_range in (None, 1) and k == 1)):
            rows[note[0]][0] = f'({k} {note[2]})'
            fixes.append({'id': p['id'], 'row': note[0], 'text': f'{p["id"]}: the note read as “({note[1]} {note[2]})” is ({k} {note[2]}) — volume and weight are those of {k}'})
            changed = True
        elif sp and n_range != k and sp[3] is not None and (note is None or note[1] == k):
            prev, nxt = (_span(rows, r, i - 1) if i else None), (_span(rows, r, i + 1) if i + 1 < len(pk) else None)
            pre, a, b, last_row = sp
            if prev and prev[0] == pre and prev[2] + 1 == a:
                new_b = a + k - 1
                rows[last_row][0] = re.sub(r'\d+\s*$', str(new_b), str(rows[last_row][0]))
                fixes.append({'id': p['id'], 'row': last_row, 'text': f'{pre}-{a} to {pre}-{new_b}: the last number was read as {b}; {k} packages by volume and weight'})
                changed = True
            elif nxt and nxt[0] == pre and nxt[1] - 1 == b:
                new_a = b - k + 1
                rows[p['row']][0] = re.sub(r'\d+', str(new_a), str(rows[p['row']][0]), count=1)
                fixes.append({'id': p['id'], 'row': p['row'], 'text': f'{pre}-{new_a} to {pre}-{b}: the first number was read as {a}; {k} packages by volume and weight'})
                changed = True
    return changed


def _fix_ids(rows, r, fixes):
    """Package numbers run on (L-7, L-8, L-9 …). One that does not fit between its two neighbours, while the number that would
    fit is missing, was misread — "L-8" read as "L-3"."""
    changed = False
    pk = r['packages']
    spans = [_span(rows, r, i) for i in range(len(pk))]
    for i in range(1, len(pk) - 1):
        a, b, c = spans[i - 1], spans[i], spans[i + 1]
        if not (a and b and c) or not (a[0] == c[0]):
            continue
        n = b[2] - b[1] + 1
        want = a[2] + 1
        if (b[0], b[1]) == (a[0], want) or want + n != c[1]:
            continue
        if b[3] is None:
            rows[pk[i]['row']][0] = f'{a[0]}-{want}'
        elif b[3] == pk[i]['row']:
            rows[pk[i]['row']][0] = f'{a[0]}-{want} TO {a[0]}-{want + n - 1}'
        else:
            rows[pk[i]['row']][0] = f'{a[0]}-{want} TO'
            rows[b[3]][0] = f'{a[0]}-{want + n - 1}'
        spans[i] = (a[0], want, want + n - 1, b[3])
        fixes.append({'id': pk[i]['id'], 'row': pk[i]['row'],
                      'text': (f'{a[0]}-{want}: its number could not be read; it stands between {a[0]}-{a[2]} and {c[0]}-{c[1]}' if pk[i]['id'].startswith(UNREAD + '-')
                               else f'{a[0]}-{want}: its number was read as “{pk[i]["id"]}”, but it stands between {a[0]}-{a[2]} and {c[0]}-{c[1]}')})
        changed = True
    return changed


UNREAD = 'XX'                # the prefix a package gets whose number could not be read (renumbered or shown as "?")


def _unnumbered(rows, cells):
    """A line with the weight and sizes of a package, whose package-number cell came out empty: on a sheet these numbers stand
    on the package's own line, so the line is a package — its number was lost. Without this it would be added to the package
    above (or dropped). It gets a stand-in number; _fix_ids gives it the real one when its neighbours tell it."""
    import packing_list as PL
    n = 0
    for (ri, what), kind in sorted((k, v) for k, v in cells.items() if k[1] == 'kind'):
        if str(rows[ri][0] or '').strip():
            continue
        above = next((j for j in range(ri - 1, max(-1, ri - 4), -1) if PL.PKG_ID.match(str(rows[j][0] or ''))), None)
        if above is not None:
            numbers_between = any(cells.get((j, 'kind')) for j in range(above, ri))
            range_end = any(str(rows[j][0] or '').upper().rstrip().endswith('TO') for j in range(max(0, above - 2), above))
            if not numbers_between and not range_end:
                continue                                   # the package number stands a line or two above its figures
        n += 1
        rows[ri][0] = f'{UNREAD}-{n}'


def _page_image(shared, pi, cache={}):
    Image = _pil()[0]
    key = (id(shared), pi)
    if key not in cache:
        cache.clear()
        cache[key] = Image.open(io.BytesIO(shared['pages'][pi])).convert('L') if shared['pages'][pi] else None
    return cache[key]


def crop(shared, where, box=None, width=1400):
    """The line of the scan a value was read from, as a small picture (data URL); the cell in question framed."""
    from PIL import ImageDraw
    Image = _pil()[0]
    page = _page_image(shared, where['page'])
    if page is None:
        return ''
    y0, y1 = max(0, where['y0'] - 34), min(page.height, where['y1'] + 34)
    im = page.crop((0, y0, page.width, y1)).convert('RGB')
    if box:
        d = ImageDraw.Draw(im)
        d.rectangle((box[0] - 5, box[1] - y0 - 5, box[2] + 5, box[3] - y0 + 5), outline=(214, 40, 40), width=4)
    f = width / im.width
    im = im.resize((width, max(24, round(im.height * f))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=62)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')


def _locate(name, rows, ris):
    """Which package and which item line the grid rows `ris` are -> {row: (package index, item index)}."""
    import packing_list as PL
    if not ris:
        return {}
    tagged = [list(x) for x in rows]
    for ri in ris:
        tagged[ri][C['qty']] = 7000000 + ri
    r = PL.read_sheet(name, tagged, printed=True) or {'packages': []}
    out = {}
    for pi, p in enumerate(r['packages']):
        for ii, it in enumerate(p.get('items') or []):
            q = it.get('qty') or 0
            if q >= 7000000 and int(q) - 7000000 in ris:
                out[int(q) - 7000000] = (pi, ii)
    return out


def _texts(reads, role):
    seen = []
    for t in reads:
        v = number(t, 0 if role in WHOLE else None)[1]
        if v and v not in seen:
            seen.append(v)
    return seen


def _num_text(v):
    return f'{v:,.0f}' if isinstance(v, (int, float)) and float(v).is_integer() else (f'{v:,.2f}' if isinstance(v, float) else str(v))


def _drop_specks(rows, cells):
    """1C64b: a size or volume read with more decimals than its column is printed with ("1.177" where the column shows
    1.17, 0.87, 7.93) is a speck of dirt read as a digit: that reading is dropped, and when the readings left agree the
    value stands."""
    def dec(t):
        t = number(t, None)[1]
        return len(t.split('.')[1]) if '.' in t else 0
    seen, size = {}, {}
    for c in cells.values():
        if isinstance(c, dict) and c.get('role') in ('l', 'w', 'h', 'cbm') and c.get('state') in ('proved', 'same', 'voted', 'arith') and c.get('reads'):
            seen.setdefault(c['role'], []).append(dec(c['reads'][0]))
            v = number(c['reads'][0], None)[0]
            if v is not None:
                size.setdefault(c['role'], []).append(v)
    for (ri, ci), c in cells.items():
        if not (isinstance(c, dict) and c.get('role') in ('l', 'w', 'h', 'cbm') and c.get('state') == 'doubt'):
            continue
        col = seen.get(c['role']) or []
        if len(col) < 8:
            continue
        top = sorted(col)[int(len(col) * 0.97)]            # the decimals the column is printed with
        keep = [t for t in c['reads'] if dec(t) <= top]
        vals_ = size.get(c['role']) or []
        if c['role'] in ('l', 'w', 'h') and vals_ and sorted(vals_)[int(len(vals_) * 0.97)] < 30:
            # sizes in metres: "125," next to "1.25" is the same figure with its decimal point lost
            keep = [t for t in keep if (number(t, None)[0] or 0) < 30]
        vals = {number(t, None)[0] for t in keep} - {None}
        if keep and len(vals) == 1 and len(keep) < len(c['reads']):
            v = vals.pop()
            rows[ri][ci] = v
            c['state'] = 'voted'
            ways = cells.get((ri, 'ways'))
            if isinstance(ways, list):
                left = [w for w in ways if w.get(c['role']) == v]
                if left:
                    cells[(ri, 'ways')] = left


def settle(name, rows):
    """A scanned table -> the sheet as packing_list reads it (or None), with r['scan']: how it was read, what arithmetic put
    right, and the short list of values a person should look at — each with the line of the scan it came from."""
    import packing_list as PL
    meta, cells, shared = rows.meta, rows.meta['cells'], rows.meta['shared']
    # the boxed TOTAL WEIGHT cell is the hardest thing on the page (its frame runs through the digits). Where it alone
    # disagrees with weight × packages, it is set aside: the weights are then proved by the total row at the foot instead
    open_w = {}
    for (ri, what), failed in list(cells.items()):
        if what == 'row' and failed == ('weight',):
            open_w[ri] = rows[ri][C['kgTotal']]
            rows[ri][C['kgTotal']] = ''
    _unnumbered(rows, cells)
    _drop_specks(rows, cells)
    r = PL.read_sheet(name, rows, printed=True)
    if not r:
        return None
    fixes = []
    for _ in range(3):
        if not (_fix_counts(rows, r, cells, fixes) or _fix_ids(rows, r, fixes)):
            break
        r = PL.read_sheet(name, rows, printed=True)
    grand = r.get('grand')
    kg_off = (sum(p['kg'] for p in r['packages']) - grand['kg']) if grand else None
    # rows that add up in more than one reading (weight 2,550 or 2,950, the total weight beside it alike), and rows whose
    # TOTAL WEIGHT cell was set aside: the total row at the foot is the judge. Exactly one choice makes the packages add up
    # to it — that one is taken; none or several — the rows stay on the list of things to look at.
    amb = {ri: ways for (ri, what), ways in list(cells.items()) if what == 'ways' and len({w['kg'] for w in ways}) > 1}
    settled = set()
    if grand and (amb or open_w):
        import itertools
        n_of = {p['line'] - 1: p['n'] for p in r['packages']}
        opts = [[(ri, kg, None) for kg in sorted({w['kg'] for w in ways})] for ri, ways in amb.items() if ri in n_of]
        for ri, kt in open_w.items():
            if ri in amb or ri not in n_of:
                continue
            alt = [(ri, rows[ri][C['kg']], None)]
            if isinstance(kt, (int, float)) and float(kt / n_of[ri]).is_integer() and kt / n_of[ri] != rows[ri][C['kg']]:
                alt.append((ri, int(kt / n_of[ri]), kt))
            opts.append(alt)
        free = {o[0][0] for o in opts}
        base = sum(p['kg'] for p in r['packages'] if p['line'] - 1 not in free)
        good = []
        if 0 < len(opts) <= 14:
            for combo in itertools.product(*opts):
                if abs(base + sum(kg * n_of[ri] for ri, kg, _ in combo) - grand['kg']) <= 1:
                    good.append(combo)
                    if len(good) > 1:
                        break
        if len(good) == 1:
            for ri, kg, kt in good[0]:
                p = next(p for p in r['packages'] if p['line'] - 1 == ri)
                was = rows[ri][C['kg']]
                others = sorted({w['kg'] for w in amb.get(ri, [])} | {was} | ({int(kt / n_of[ri])} if kt is not None else set()) - {kg})
                if kg != was:
                    rows[ri][C['kg']] = int(kg)
                    if kt is not None:
                        rows[ri][C['kgTotal']] = kt
                    elif isinstance(rows[ri][C['kgTotal']], (int, float)):
                        rows[ri][C['kgTotal']] = int(kg * n_of[ri])
                if others:
                    fixes.append({'id': p['id'], 'row': ri, 'text': f'{p["id"]}: weight {_num_text(int(kg))} kg (also read as {" / ".join(_num_text(o) for o in others)}) — with it the packages add up to the total row'})
                for ci in (C['kg'], C['kgTotal']):
                    if (ri, ci) in cells and cells[(ri, ci)]['state'] == 'doubt':
                        cells[(ri, ci)]['state'] = 'arith' if kg != was else 'proved'
                settled.add(ri)
            r = PL.read_sheet(name, rows, printed=True)
            grand = r.get('grand')
            kg_off = sum(p['kg'] for p in r['packages']) - grand['kg']
    # a volume cell that is one character off what its row's sizes give (3.48 for 5.48): the total row at the foot decides
    if grand and grand.get('cbm'):
        vol = []
        for (ri, what), failed in list(cells.items()):
            if what != 'row' or 'volume' not in failed:
                continue
            p = next((p for p in r['packages'] if p['line'] - 1 == ri), None)
            read = rows[ri][C['cbm']]
            if p and isinstance(read, (int, float)) and p['cbmSheet'] is not None:
                calc = round(p['cbmEach'] * p['n'], 2)
                if calc != read and _near(calc, read):
                    vol.append((ri, p, read, calc))
        s_sheet = sum((p['cbmSheet'] if p['cbmSheet'] is not None else p['cbm']) for p in r['packages'])
        if vol and abs(s_sheet - grand['cbm']) > 0.006:
            import itertools
            good = [c for c in itertools.product(*[[(ri, read), (ri, calc)] for ri, p, read, calc in vol]) if
                    abs(s_sheet + sum(v - rows[ri][C['cbm']] for ri, v in c) - grand['cbm']) <= 0.006 + 0.005 * len(vol)]
            if len(good) == 1:
                for ri, v in good[0]:
                    if v != rows[ri][C['cbm']]:
                        p = next(p for x, p, a, b in vol if x == ri)
                        fixes.append({'id': p['id'], 'row': ri, 'text': f'{p["id"]}: volume {v:.2f} m³ (read as {rows[ri][C["cbm"]]}) — it is what its sizes give, and with it the rows add up to the total row'})
                        rows[ri][C['cbm']] = v
                        if (ri, C['cbm']) in cells:
                            cells[(ri, C['cbm'])]['state'] = 'arith'
                        for x in ('l', 'w', 'h'):              # the sizes the volume was worked out from now stand proved
                            if (ri, C[x]) in cells and cells[(ri, C[x])]['state'] == 'doubt':
                                cells[(ri, C[x])]['state'] = 'proved'
                        cells.pop((ri, 'row'), None)
                r = PL.read_sheet(name, rows, printed=True)
                grand = r.get('grand')
                kg_off = (sum(p['kg'] for p in r['packages']) - grand['kg']) if grand else None
    # 1C64b: a size one character off ("1.77" for "1.17") on a row whose volume is right: when the printed volumes of the
    # packages add up to the total row, the volume of the row is proved, and changing ONE size by one character so that
    # L × W × H × packages gives it exactly is the reading (the same rule as _solve, which needs the row's own weights)
    if grand and grand.get('cbm'):
        pk0 = r['packages']
        s_sheet = sum((p['cbmSheet'] if p['cbmSheet'] is not None else p['cbm']) for p in pk0)
        changed = False
        if abs(s_sheet - grand['cbm']) <= max(0.05, 0.005 * len(pk0)):
            for (ri, what), failed in list(cells.items()):
                if what != 'row' or 'volume' not in failed:
                    continue
                p = next((p for p in pk0 if p['line'] - 1 == ri), None)
                row = rows[ri]
                l, w, h, read = (row[C[x]] for x in ('l', 'w', 'h', 'cbm'))
                if not p or not all(isinstance(v, (int, float)) and v > 0 for v in (l, w, h, read)):
                    continue
                n, hits = p['n'], []
                for role, others in (('l', w * h), ('w', l * h), ('h', l * w)):
                    x = round(read / (n * others), 2)
                    if 0.02 <= x <= 40 and x != row[C[role]] and abs(round(x * others * n, 2) - read) <= 0.006 and _near(x, row[C[role]]):
                        hits.append((role, x))
                if len(hits) != 1:
                    continue
                role, x = hits[0]
                fixes.append({'id': p['id'], 'row': ri, 'text': f'{p["id"]}: {FIELD[role]} {x:g} m (read as {row[C[role]]:g}) — with it L × W × H gives the '
                                                                f'volume printed on the row, and the volumes add up to the total row'})
                row[C[role]] = x
                for y in ('l', 'w', 'h', 'cbm'):
                    if (ri, C[y]) in cells and isinstance(cells[(ri, C[y])], dict):
                        cells[(ri, C[y])]['state'] = 'arith' if y == role else 'proved'
                rest = tuple(f for f in failed if f != 'volume')
                if rest:
                    cells[(ri, 'row')] = rest
                else:
                    cells.pop((ri, 'row'), None)
                changed = True
        if changed:
            r = PL.read_sheet(name, rows, printed=True)
            grand = r.get('grand')
            kg_off = (sum(p['kg'] for p in r['packages']) - grand['kg']) if grand else None
    # 1C64b: the weights proved by the total row — a TOTAL WEIGHT cell that is one character off weight × packages
    # ("7,100" for "1,100") was misread, not mistyped on the sheet: it is set to what the row gives, and said so
    if grand and kg_off is not None and abs(kg_off) <= 1:
        changed = False
        for (ri, what), failed in list(cells.items()):
            if what != 'row' or 'weight' not in failed:
                continue
            p = next((p for p in r['packages'] if p['line'] - 1 == ri), None)
            kt = rows[ri][C['kgTotal']]
            if not p or not isinstance(kt, (int, float)) or not isinstance(p['kgEach'], (int, float)):
                continue
            want = p['kgEach'] * p['n']
            if abs(kt - want) > 1 and _near(want, kt):
                fixes.append({'id': p['id'], 'row': ri, 'text': f'{p["id"]}: total weight {_num_text(int(want))} kg (read as {_num_text(kt)}) — '
                                                                f'it is weight × packages, and the weights add up to the total row'})
                rows[ri][C['kgTotal']] = int(want) if float(want).is_integer() else want
                if (ri, C['kgTotal']) in cells and isinstance(cells[(ri, C['kgTotal'])], dict):
                    cells[(ri, C['kgTotal'])]['state'] = 'arith'
                rest = tuple(f for f in failed if f != 'weight')
                if rest:
                    cells[(ri, 'row')] = rest
                else:
                    cells.pop((ri, 'row'), None)
                changed = True
        if changed:
            r = PL.read_sheet(name, rows, printed=True)
            grand = r.get('grand')
            kg_off = (sum(p['kg'] for p in r['packages']) - grand['kg']) if grand else None
    total_ok = None
    if grand:
        total_ok = not any(i.get('kind') == 'total' for i in r['issues'])
    weights_proved = bool(grand) and kg_off is not None and abs(kg_off) <= 1
    pk = r['packages']
    for p in pk:
        if p['id'].startswith(UNREAD + '-'):
            p['id'] = '?' + p['id'][len(UNREAD) + 1:]      # shown as "?1" until it is given its number by hand
    by_line = {p['line'] - 1: i for i, p in enumerate(pk)}
    page_of = lambda ri: (cells.get((ri, 'band')) or {}).get('page')
    state = {}
    for k, c in cells.items():
        if isinstance(c, dict) and c.get('role') in NUMERIC_ROLES:
            state[c['state']] = state.get(c['state'], 0) + 1
    review, listed = [], set()

    def entry(kind, ri, text, box=None, **more):
        band = cells.get((ri, 'band'))
        review.append(dict({'kind': kind, 'page': band['page'] + 1 if band else None, 'pkg': None, 'id': '', 'item': None, 'field': '', 'value': '',
                            'reads': [], 'text': text, 'where': band, 'box': box}, **more))
    # 1. quantities whose readings differ with no majority, were read only once, or could not be read at all
    weak = sorted(k for k, c in cells.items() if isinstance(c, dict) and c.get('role') == 'qty' and c['state'] in ('doubt', 'single', 'odd'))
    where = _locate(name, rows, {ri for ri, _ in weak})
    for ri, ci in weak:
        c = cells[(ri, ci)]
        seen = _texts(c['reads'], 'qty')
        v = rows[ri][ci]
        if ri in where:
            pi, ii = where[ri]
            it = pk[pi]['items'][ii]
            head = f'{pk[pi]["id"]} · {it.get("desc", "")[:50]}'
            more = dict(pkg=pi, id=pk[pi]['id'], item=ii, desc=it.get('desc', '')[:60])
        elif v == '' and str(rows[ri][C['desc']] or '').strip():
            head, more = str(rows[ri][C['desc']])[:50], {}
        else:
            continue                                       # a number in the quantity column of a line that is no item
        if v == '':
            text = f'{head}: there is something in the quantity cell that could not be read'
        elif len(seen) > 1:
            text = f'{head}: quantity read as {v} (also read as {", ".join(x for x in seen if x != str(v))})'
        elif c['state'] == 'odd':
            text = f'{head}: quantity read as {v}, but the shape of the print does not fit that number'
        else:
            text = f'{head}: quantity read as {v}, by one reading only'
        entry('qty', ri, text, c['box'], field='qty', value=v, reads=seen, **more)
    # 2. package rows: their own numbers do not agree, they agree in more than one reading, or a size stayed in doubt
    todo = {}
    for (ri, what), failed in cells.items():
        if what == 'row' and not (failed == ('weight',) and (weights_proved or ri in settled)):
            todo[ri] = failed
    for ri in amb:
        if ri not in settled:
            todo.setdefault(ri, ('ways',))
    for (ri, ci), c in cells.items():
        if isinstance(c, dict) and c.get('role') in ('kg', 'l', 'w', 'h') and c['state'] == 'doubt' and ri in by_line and ri not in todo and ri not in settled:
            todo[ri] = ('read',)
    for pi, p in enumerate(pk):
        if p['id'].startswith('?') and p['line'] - 1 not in todo:
            todo[p['line'] - 1] = ('unread',)
    # a line that carries weight and sizes like a package, but did not become one (its package number could not be read)
    for (ri, what), kind in cells.items():
        if what == 'kind' and ri not in by_line and ri not in todo:
            todo[ri] = ('orphan',)
    for ri, failed in sorted(todo.items()):
        pi = by_line.get(ri)
        row = rows[ri]
        l, w, h, cbm, kg = (row[C[x]] for x in ('l', 'w', 'h', 'cbm', 'kg'))
        if pi is None:
            entry('row', ri, f'A line with weight {_num_text(kg) if kg != "" else "?"} kg and sizes {l} × {w} × {h} m did not become a package — its package number could not be read. '
                             'Add it by hand (All packages › Add a package)')
            continue
        p = pk[pi]
        if failed == ('unread',):
            text = f'{p["id"]}: a package of {_num_text(p["kgEach"])} kg, {p["L"]} × {p["W"]} × {p["H"]} m — its package number could not be read. Give it its number'
        elif failed == ('ways',):
            ks = sorted({w_['kg'] for w_ in amb.get(ri, [])})
            text = (f'{p["id"]}: the weight reads {" or ".join(_num_text(x) for x in ks)} kg — the row adds up either way' if len(ks) > 1
                    else f'{p["id"]}: the sizes read in more than one way that adds up')
        elif failed == ('read',):
            bad = [FIELD[c['role']] for (r2, ci), c in cells.items() if r2 == ri and isinstance(c, dict) and c.get('role') in ('kg', 'l', 'w', 'h') and c['state'] == 'doubt']
            text = f'{p["id"]}: {", ".join(bad)} read in two ways, and nothing on the row can prove which'
        elif 'weight' in failed and 'volume' not in failed:
            text = (f'{p["id"]}: weight {_num_text(kg)} kg × {p["n"]} does not give the TOTAL WEIGHT cell, read as {_num_text(open_w.get(ri, row[C["kgTotal"]]))} kg'
                    + (' — and the packages do not add up to the total row' if grand else ' — and the sheet has no total row to settle it'))
        elif 'size' in failed:
            text = f'{p["id"]}: one of length, width, height or weight could not be read'
        else:
            text = f'{p["id"]}: {l} × {w} × {h} m × {p["n"]} = {p["cbm"]:.2f} m³, but the volume column reads {cbm}'
        entry('row', ri, text, pkg=pi, id=p['id'])
        listed.add(ri)
    # 3. what the sheet reader itself found: a number missing in the sequence, the total row, a package without sizes
    for it in r['issues']:
        ri = (it.get('row') or 0) - 1
        band = cells.get((ri, 'band'))
        it['page'] = band['page'] + 1 if band else None
        if ri in listed and it.get('kind') in ('volume', 'weight'):
            continue
        entry(it.get('kind') or 'check', ri, it.get('text', ''), pkg=by_line.get(ri), id=it.get('pkg') or '')
    for pg in shared['skipped']:
        review.append({'kind': 'page', 'page': pg, 'pkg': None, 'id': '', 'item': None, 'field': '', 'value': '', 'reads': [], 'where': None, 'box': None,
                       'text': f'Page {pg}: no packing-list table was found on it, so nothing was read from this page'})
    review.sort(key=lambda x: (x['page'] or 0, x['where']['y0'] if x.get('where') else 0))
    for n, x in enumerate(review):
        w, box = x.pop('where', None), x.pop('box', None)
        x['img'] = crop(shared, w, box) if (w and n < MAX_REVIEW_CROPS) else ''
    for f in fixes:
        f['page'] = (page_of(f.pop('row')) or 0) + 1
    r['reading']['source'] = 'scan'
    r['scan'] = {'engine': meta.get('engine') or shared.get('engine'), 'pages': shared['nPages'], 'seconds': shared.get('seconds'), 'skipped': shared['skipped'],
                 'turned': shared['turned'], 'numbers': sum(state.values()), 'proved': state.get('proved', 0) + state.get('arith', 0), 'agreed': state.get('same', 0),
                 'voted': state.get('voted', 0), 'repaired': state.get('arith', 0), 'doubt': state.get('doubt', 0) + state.get('single', 0) + state.get('odd', 0),
                 'totalOk': total_ok, 'weightsByTotal': len(open_w) if weights_proved else 0, 'fixes': fixes[:40], 'review': review}
    return r
