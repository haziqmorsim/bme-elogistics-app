"""BoilerMech 1D03 · a scanned or photographed page made upright, flat and evenly lit before anyone reads it.

A page put on the scanner sideways or upside down gave no invoice at all; a phone picture lost its lower half in the shadow; a
page fed at an angle of four degrees mixed the rows of its table. Claude reads such pictures better than Tesseract, but it
too makes mistakes on turned pages. So before the first reading:

  turn(img)        which way up the page is (0 / 90 / 180 / 270), from the direction of its lines and Tesseract's
                   orientation check
  flat(img)        a picture of a sheet on a desk: the sheet alone, its four corners pulled square
  even(img)        a shadow or a dark corner lightened, page by page, letters left as they are
  straight(img)    turned by up to 14 degrees: straightened

  upright(page)    a PDF page: the same page when nothing is wrong with it (nearly always — nothing is changed then), else a new
                   one-page document with the corrected picture: every reading after that works on it
  picture(img)     the same for a picture file (JPG, PNG); the way up the phone wrote into the file (EXIF) is followed

Pillow only (no numpy): it runs the same on the office PC and on the cloud host."""
import re

import fast_filter


STRAIGHTEN = 1.0                  # degrees a scan may slope before it is turned straight (its ruled lines cannot be told from letters before that)


def _small(img, longest):
    f = longest / max(img.size)
    return img.resize((max(1, int(img.width * f)), max(1, int(img.height * f))), 3 if f >= 1 else 4) if f != 1 else img   # BICUBIC / BOX


def _ink(grey, blur=9):
    """What is darker than the paper around it, whatever the light: 255 = ink."""
    from PIL import ImageChops, ImageFilter
    bg = grey.filter(fast_filter.MaxFilter(blur if blur % 2 else blur + 1)).filter(ImageFilter.BoxBlur(blur))
    d = ImageChops.subtract(bg, grey)
    return d.point(lambda v: 255 if v > 40 else 0)


def _no_lines(ink):
    """Long straight runs (table rulings, page borders) taken out: they say nothing about the letters."""
    from PIL import ImageChops
    try:
        from quote_pages import _runs
        w, h = ink.size
        return ImageChops.subtract(ink, ImageChops.lighter(_runs(ink, max(24, w // 14), False), _runs(ink, max(24, h // 14), True)))
    except Exception:  # noqa: BLE001
        return ink


def _profile(ink, across):
    """How sharply the lines of text stand apart, along the page (across=True) or down it."""
    from PIL import Image
    w, h = ink.size
    im = ink.resize((1, h) if across else (w, 1), Image.BOX)
    col = list((getattr(im, 'get_flattened_data', None) or im.getdata)())
    n = max(1, len(col) - 1)
    return sum((col[j + 1] - col[j]) ** 2 for j in range(n)) / n


def lying(img):
    """True when the lines of text run up and down the picture (a page turned by a quarter)."""
    g = _small(img.convert('L'), 800)
    ink = _no_lines(_ink(g, 5))
    a, b = _profile(ink, True), _profile(ink, False)
    return b > 1.6 * a and b > 2


def _osd(img):
    """(turn needed clockwise, confidence) by Tesseract's orientation check, or (None, 0)."""
    try:
        import invoice_scanner
        if not invoice_scanner._tesseract_binary_ready():
            return None, 0.0
        import pytesseract
        o = pytesseract.image_to_osd(_small(img.convert('L'), 1400), config='--psm 0 -c min_characters_to_try=20', timeout=20)
        r = int(re.search(r'Rotate: (\d+)', o).group(1)) % 360
        c = float(re.search(r'Orientation confidence: ([\d.]+)', o).group(1))
        return r, c
    except Exception:  # noqa: BLE001 — no orientation data, too few letters: not known
        return None, 0.0


def _words_seen(img):
    """How many real words a quick reading finds (to tell a page from the same page upside down)."""
    try:
        import pytesseract
        g = _small(img.convert('L'), 1700)
        h = g.height
        d = pytesseract.image_to_data(g.crop((0, 0, g.width, int(h * .5))), config='--psm 6', output_type=pytesseract.Output.DICT, timeout=25)
        return sum(1 for t, c in zip(d['text'], d['conf']) if float(c) >= 70 and re.fullmatch(r"[A-Za-z][A-Za-z&'/.-]{2,}|\d[\d,./-]{3,}", str(t).strip()))
    except Exception:  # noqa: BLE001
        return 0


def turn(img):
    """0, 90, 180 or 270: how far the picture must be turned clockwise to stand upright."""
    side = lying(img)
    r, c = _osd(img)
    if r is None:
        if not side:
            return 0
        a, b = _words_seen(img.rotate(90, expand=True)), _words_seen(img.rotate(270, expand=True))
        return (270 if a >= b else 90) if max(a, b) >= 5 else 0
    if side != (r in (90, 270)):                                  # the two disagree: read it
        if c >= 6:
            return r
        ways = (90, 270) if side else (0, 180)
    elif c >= 2.0:                                                # (a page upside down was "upright" at 1.3)
        return r
    else:
        ways = (90, 270) if side else (0, 180)
    seen = {}
    for w in ways:
        seen[w] = _words_seen(img.rotate(-w, expand=True) if w else img)
        if w == 0 and seen[0] >= 12:                              # it reads as it lies
            return 0
    if max(seen.values()) < 12:                                    # (a typewriter's letters stand in columns too: its page lying on its side looked upright)
        for w in (0, 90, 180, 270):
            if w not in seen:
                seen[w] = _words_seen(img.rotate(-w, expand=True) if w else img)
    best = max(seen, key=lambda w: (seen[w], w == 0))
    return best if seen[best] >= 5 and seen[best] >= 1.5 * sorted(seen.values())[-2] else 0


# ── a sheet of paper on a desk ──────────────────────────────────────────────────────────────────────────────
def _solve(A, y):
    n = len(y)
    M = [list(map(float, r)) + [float(v)] for r, v in zip(A, y)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(M[k][i]))
        if abs(M[p][i]) < 1e-12:
            raise ValueError('no solution')
        M[i], M[p] = M[p], M[i]
        for k in range(n):
            if k != i and M[k][i]:
                f = M[k][i] / M[i][i]
                M[k] = [a - f * b for a, b in zip(M[k], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def _split(m, least=45):
    """The two halves of a small grey picture (Otsu): the threshold, or None when it is one even surface."""
    hist = m.histogram()
    total = sum(hist)
    sumall = sum(i * h for i, h in enumerate(hist))
    wb = sb = 0
    best, thr = 0.0, 128
    for i, h in enumerate(hist):
        wb += h
        if not wb or wb == total:
            continue
        sb += i * h
        v = wb * (total - wb) * (sb / wb - (sumall - sb) / (total - wb)) ** 2
        if v > best:
            best, thr = v, i
    lo = sum(i * h for i, h in enumerate(hist[:thr + 1])) / max(1, sum(hist[:thr + 1]))
    hi = sum(i * h for i, h in enumerate(hist[thr + 1:], thr + 1)) / max(1, sum(hist[thr + 1:]))
    return thr if hi - lo >= least else None


def _papers(img):
    """Masks (255 = paper) of a sheet lying on something darker, or on something coloured (a sheet half in the shadow is darker
    than the desk, but still white paper) — none for a scan."""
    from PIL import ImageChops, ImageFilter
    s = _small(img.convert('RGB'), 300)
    _, sat, val = s.convert('HSV').split()
    out = []
    # the light of the paper around the letters; how little colour it has
    light = ImageChops.subtract(val, sat.point(lambda v: int(min(255, v * .9)))).filter(fast_filter.MaxFilter(5)).filter(ImageFilter.BoxBlur(2))
    pale = ImageChops.invert(sat.filter(fast_filter.MinFilter(5)).filter(ImageFilter.BoxBlur(2)))
    for m, least in ((light, 45), (pale, 38)):
        thr = _split(m, least)
        if thr is None:
            continue                                              # one even surface: a scan, or a sheet that fills the picture
        k = m.point(lambda v, t=thr: 255 if v > t else 0)
        w, h = k.size
        px = k.load()
        edge = [px[x, y] for x in range(w) for y in (1, h - 2)] + [px[x, y] for y in range(h) for x in (1, w - 2)]
        if sum(1 for v in edge if not v) >= .35 * len(edge):          # around a photographed sheet there is desk on most sides
            out.append(k)
    return out


def _print_outside(img, q):
    """The share of the printing that a cut along these corners would lose (q at the size of the masks)."""
    from PIL import Image, ImageChops, ImageDraw
    g = _small(img.convert('L'), 900)
    ink = _ink(g, 7)
    k = max(g.size) / 300.0
    inside = Image.new('L', g.size, 0)
    ImageDraw.Draw(inside).polygon([((x + .5) * k, (y + .5) * k) for x, y in q], fill=255)
    # the edge of the sheet itself is no printing: a band around it does not count
    band = Image.new('L', g.size, 0)
    ImageDraw.Draw(band).line([((x + .5) * k, (y + .5) * k) for x, y in q + q[:1]], fill=255, width=int(max(10, .03 * max(g.size))))
    # nor is the edge of the picture (a hair of white between a photo and the page it lies on makes the desk beside it look like ink)
    ImageDraw.Draw(band).rectangle([0, 0, g.width - 1, g.height - 1], outline=255, width=max(8, round(.014 * max(g.size))))
    ink = ImageChops.subtract(ink, band)
    n = lambda m: m.histogram()[255]
    a, b = n(ImageChops.multiply(ink, inside)), n(ImageChops.subtract(ink, inside))
    return b / max(1, a + b)


def _corners(mask):
    """The four corners of the largest light area, or None when it is no sheet of paper."""
    w, h = mask.size
    px = mask.load()
    seen = bytearray(w * h)
    best = []
    for y0 in range(0, h, 4):
        for x0 in range(0, w, 4):
            if not px[x0, y0] or seen[y0 * w + x0]:
                continue
            stack, comp = [(x0, y0)], []
            seen[y0 * w + x0] = 1
            while stack:
                x, y = stack.pop()
                comp.append((x, y))
                for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= a < w and 0 <= b < h and px[a, b] and not seen[b * w + a]:
                        seen[b * w + a] = 1
                        stack.append((a, b))
            if len(comp) > len(best):
                best = comp
    if len(best) < .2 * w * h:
        return None
    tl = min(best, key=lambda p: p[0] + p[1])
    br = max(best, key=lambda p: p[0] + p[1])
    tr = max(best, key=lambda p: p[0] - p[1])
    bl = min(best, key=lambda p: p[0] - p[1])
    q = [tl, tr, br, bl]
    area = abs(sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4))) / 2
    if area < .2 * w * h or not .82 <= len(best) / max(1.0, area) <= 1.12:
        return None
    d = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5
    if min(d(tl, tr), d(bl, br)) < .6 * max(d(tl, tr), d(bl, br)) or min(d(tl, bl), d(tr, br)) < .6 * max(d(tl, bl), d(tr, br)):
        return None
    return q


def _framed(img):
    """The photo alone when it stands on a white page of its own (a picture put into Word and saved as a PDF), or None."""
    k = max(img.size) / 300.0
    s = _small(img.convert('L'), 300)
    box = s.point(lambda v: 255 if v < 244 else 0).getbbox()
    if not box:
        return None
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if w * h > .96 * s.width * s.height or w < 60 or h < 60:
        return None
    px = s.load()
    # a photo's own edge: hardly any white along its four sides (print on a white page has white between its words)
    side = [px[x, y] for x in range(x0 + 2, x1 - 2) for y in (y0 + 2, y1 - 3)] + [px[x, y] for y in range(y0 + 2, y1 - 2) for x in (x0 + 2, x1 - 3)]
    if sum(v >= 244 for v in side) > .06 * len(side):
        return None
    return img.crop((int((x0 + 1) * k), int((y0 + 1) * k), int((x1 - 1) * k), int((y1 - 1) * k)))


def flat(img):
    """(picture of the sheet alone, True) or (img, False)."""
    try:
        inner = _framed(img)
    except Exception:  # noqa: BLE001
        inner = None
    if inner is not None:
        return _flat(inner)[0], True
    return _flat(img)


def _flat(img):
    from PIL import Image
    q = None
    try:
        found = [c for c in (_corners(m) for m in _papers(img)) if c]
        area = lambda c: abs(sum(c[i][0] * c[(i + 1) % 4][1] - c[(i + 1) % 4][0] * c[i][1] for i in range(4)))
        for c in sorted(found, key=area, reverse=True):
            if _print_outside(img, c) <= .06:                     # nothing printed may be cut off
                q = c
                break
    except Exception:  # noqa: BLE001
        q = None
    if not q:
        return img, False
    k = max(img.size) / 300.0
    q = [((x + .5) * k, (y + .5) * k) for x, y in q]
    # half a small pixel inside the edge, so no desk is left at the border
    cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
    q = [(cx + (x - cx) * .994, cy + (y - cy) * .994) for x, y in q]
    d = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5
    W = (d(q[0], q[1]) + d(q[3], q[2])) / 2
    H = (d(q[0], q[3]) + d(q[1], q[2])) / 2
    for r in (1.4142, 1 / 1.4142):
        if abs(H / W - r) < .16 * r:
            H = W * r                                          # an A4 sheet seen from the side: its real proportions
    W, H = int(W), int(H)
    if W < 300 or H < 300:
        return img, False
    to = [(0, 0), (W, 0), (W, H), (0, H)]
    A, y = [], []
    for (u, v), (px, py) in zip(to, q):
        A.append([u, v, 1, 0, 0, 0, -px * u, -px * v])
        y.append(px)
        A.append([0, 0, 0, u, v, 1, -py * u, -py * v])
        y.append(py)
    try:
        c = _solve(A, y)
    except ValueError:
        return img, False
    return img.convert('RGB').transform((W, H), Image.PERSPECTIVE, c, Image.BICUBIC, fillcolor=(255, 255, 255)), True


def _paper_light(grey):
    """The brightness of the paper around every place, at an eighth of the size (letters and small pictures do not count)."""
    from PIL import ImageFilter
    s = grey.reduce(8) if min(grey.size) >= 800 else grey.reduce(4)
    return s.filter(fast_filter.MaxFilter(9)).filter(ImageFilter.MedianFilter(9)).filter(ImageFilter.BoxBlur(8))


def even(img, force=False):
    """(grey picture with an even, white background, True) or (img, False) when the light is even already. 1D45: in colour when there is a stamp, a pen or a
    marker on it — page_ocr.py takes them out by their colour."""
    from PIL import Image
    g = img.convert('L')
    if min(g.size) < 200:
        return img, False
    bg = _paper_light(g)
    hist = bg.histogram()
    n, acc, lo, hi = sum(hist), 0, None, None
    for i, h in enumerate(hist):
        acc += h
        if lo is None and acc >= .04 * n:
            lo = i
        if hi is None and acc >= .9 * n:
            hi = i
    if not force and (hi - lo < 45 and hi >= 170 or hi < 25):
        return img, False
    # a screenshot (coloured bands in a table): drawn in a handful of plain tones — a photo's paper has them all
    tones = sorted(g.histogram(), reverse=True)
    if not force and sum(tones[:6]) >= .7 * sum(tones):
        return img, False
    full = bg.resize(g.size, Image.BILINEAR)
    levels = [30, 45, 65, 90, 120, 155, 195, 235]
    ramps = [None] + [full.point(lambda v, a=a, b=b: 0 if v <= a else 255 if v >= b else int(255 * (v - a) / (b - a))) for a, b in zip(levels, levels[1:])]

    def lit(c):
        out = None
        for b, ramp in zip(levels, ramps):
            part = c.point(lambda v, b=b: min(255, int(v * 246.0 / b)))
            out = part if out is None else Image.composite(part, out, ramp)
        return out
    try:
        import page_ocr
        ink = img.mode == 'RGB' and page_ocr.coloured(img)
    except Exception:  # noqa: BLE001
        ink = False
    return (Image.merge('RGB', [lit(c) for c in img.split()]) if ink else lit(g)), True


def angle(img, most=14.0):
    """How many degrees the lines of the page slope (what `rotate` needs to straighten them), 0 when they do not."""
    from PIL import Image
    g = _small(img.convert('L'), 1100)
    ink = _no_lines(_ink(g, 9))
    if ink.getbbox() is None:
        return 0.0

    def score(im, a):
        r = im.rotate(a, resample=Image.BILINEAR, fillcolor=0)
        # the middle of the page only: turning cuts the corners off
        w, h = r.size
        return _profile(r.crop((int(w * .1), int(h * .06), int(w * .9), int(h * .94))), True)
    # straight already (nearly every page): sharper as it is than turned half a degree either way
    level = score(ink, 0.0)
    # (a crooked page with little on it can be a little sharper at 0° than beside it: then all the angles are tried)
    if level > 0 and level >= max(score(ink, .5), score(ink, -.5)) and level >= 3.0 * max(score(ink, 1.8), score(ink, -1.8)):
        return 0.0
    half = ink.reduce(2)
    steps = [x * 1.0 for x in range(-int(most), int(most) + 1)]
    s = {a: score(half, a) for a in steps}
    best = max(steps, key=lambda a: (s[a], -abs(a)))
    fine = [round(best + x * .25, 2) for x in range(-5, 6)]
    s2 = {a: score(ink, a) for a in fine}
    best = max(fine, key=lambda a: (s2[a], -abs(a)))
    fine = [round(best + x * .08, 2) for x in range(-3, 4)]
    s3 = {a: score(ink, a) for a in fine}
    best = max(fine, key=lambda a: (s3[a], -abs(a)))
    return best if abs(best) >= .3 and s3[best] > 1.12 * level else 0.0


def picture(img, info=None):
    """A picture (PIL) upright, flat, evenly lit and straight. info (a dict) gets what was done."""
    from PIL import Image, ImageOps
    done = info if info is not None else {}
    try:
        up = ImageOps.exif_transpose(img)
        if up is not None and up.size != img.size or getattr(img, 'getexif', dict)().get(0x0112, 1) not in (1, None):
            done['exif'] = True
        img = up or img
    except Exception:  # noqa: BLE001
        pass
    if img.mode not in ('RGB', 'L'):
        base = Image.new('RGB', img.size, 'white')
        try:
            rgba = img.convert('RGBA')
            base.paste(rgba, mask=rgba.split()[3])
            img = base
        except Exception:  # noqa: BLE001
            img = img.convert('RGB')
    img, f = flat(img)
    if f:
        done['flat'] = True
    img2, e = even(img)
    if e:
        done['even'] = True
        img = img2
    r = turn(img)
    if r:
        done['turn'] = r
        img = img.rotate(-r, expand=True)
    a = angle(img)
    if abs(a) >= (STRAIGHTEN if not (f or e or r) else .35):           # smaller slopes of a scan are left to the readers, as before
        done['angle'] = a
        img = img.rotate(a, resample=Image.BICUBIC, expand=True, fillcolor='white' if img.mode == 'RGB' else 255)
    return img


def scanned(page):
    """True when a PDF page is one picture (a scan, a photo) — not typed text."""
    try:
        r = abs(page.rect)
        for i in page.get_image_info():
            b = i.get('bbox')
            if b and abs((b[2] - b[0]) * (b[3] - b[1])) >= .5 * r:
                return True
    except Exception:  # noqa: BLE001
        pass
    return False


def raster(page):
    """The page as a picture at the size it was scanned (144 to 300 dpi of the page; never a poster-size one)."""
    import pymupdf as fitz
    from PIL import Image
    w, h = float(page.rect.width), float(page.rect.height)
    k = min(4.17, 3600.0 / max(w, h))
    try:
        pic = 0.0
        for i in page.get_image_info():
            b = i['bbox']
            if abs((b[2] - b[0]) * (b[3] - b[1])) >= .4 * abs(page.rect):
                # a picture turned by the page keeps its own width and height: whichever fits
                pic = max(pic, min(max(i.get('width') or 0, i.get('height') or 0) / max(1.0, max(b[2] - b[0], b[3] - b[1])), 6.0))
        if pic:
            k = min(k, max(2.0, pic * 1.02))
    except Exception:  # noqa: BLE001
        pass
    pix = page.get_pixmap(matrix=fitz.Matrix(k, k), alpha=False)
    return Image.frombytes('RGB', (pix.width, pix.height), pix.samples)


FAINT = 1.55                      # dots per point: a page kept with fewer (a scan made small for e-mail, 72 to 110 dpi) is enlarged before it is read


def dots(page):
    """Dots per point of the one picture a scanned page is, 0 when it is not one picture."""
    try:
        for i in page.get_image_info():
            b = i['bbox']
            if abs((b[2] - b[0]) * (b[3] - b[1])) >= .8 * abs(page.rect):
                return max(i.get('width') or 0, i.get('height') or 0) / max(1.0, max(b[2] - b[0], b[3] - b[1]))
    except Exception:  # noqa: BLE001
        pass
    return 0.0


def enlarged(page, k):
    """1D81: a scan with few dots drawn four times as large, its letters smooth: blown up by the PDF library alone, "1,100.00" came
    out as anything."""
    import pymupdf as fitz
    from PIL import Image
    pix = page.get_pixmap(matrix=fitz.Matrix(k, k), alpha=False)
    img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    f = min(4.0, 4.17 / k)
    return img.resize((int(img.width * f), int(img.height * f)), Image.LANCZOS)


def upright(page, info=None):
    """(page to read, document to keep open or None). The page itself when nothing is wrong with it."""
    import io
    import pymupdf as fitz
    done = info if info is not None else {}
    try:
        k = dots(page)
        few = .8 <= k < FAINT
        new = picture(enlarged(page, k) if few else raster(page), done)
        done.pop('exif', None)
        if few:
            done['enlarged'] = True
        if not done:
            return page, None
        if set(done) == {'turn'}:
            page.set_rotation((page.rotation + done['turn']) % 360)       # turned only: nothing is drawn again
            return page, None
        b = io.BytesIO()
        new.save(b, 'PNG', compress_level=1)
        doc = fitz.open()
        W = 595.0 if new.height >= new.width else 842.0
        p = doc.new_page(width=W, height=W * new.height / new.width)
        p.insert_image(p.rect, stream=b.getvalue())
        return p, doc
    except Exception as e:  # noqa: BLE001 — the page as it is
        done.clear()
        done['error'] = type(e).__name__
        return page, None
