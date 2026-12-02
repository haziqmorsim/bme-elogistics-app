"""V164F: read a supplier's quotation document page by page, keeping its layout.

A supplier quotation is often 5–6 pages: letterhead, customer and cargo details, one or more rate
tables (sometimes one price column per container size), optional charges, terms & conditions and
bank details. This module does NOT decide what a fee is. It only returns every printed line with
its cells and their horizontal position, so the reviewer's screen (quote_doc_parser.js) can read
the tables column by column and show where each fee came from (page, line).

Text PDFs are read from the text layer; pages without text are OCR'd (Tesseract) when available.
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
]


def ocr_fix(lines):
    for ln in lines:
        for c in ln['cells']:
            for rx, rep in _OCR_FIX:
                c['t'] = rx.sub(rep, c['t'])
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
        if not t or (conf < 20 and not (conf >= 5 and re.fullmatch(r"[A-Za-z][A-Za-z&'/-]{2,}", t))):
            continue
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


def _light_on_dark(grey):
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
        d = _image_data(work, '--psm 6')
        conf, n = _mean_conf(d)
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


def _words_from_data(d, work):
    to_pt = 600.0 / max(1, work.width)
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


def _alternate_readings(img):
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
        return 'larger', _words_from_data(_image_data(w, '--psm 6'), w)

    def columns():
        w = grey
        if w.width < 2000:
            f = min(3.0, 2480.0 / max(1, w.width))
            w = w.resize((int(w.width * f), int(w.height * f)), Image.LANCZOS)
        w = _light_on_dark(w)
        return 'by column', _words_from_data(_image_data(w, '--psm 4'), w)

    def cleaned():
        w, _ = _prep_picture(img)
        return 'cleaned', _words_from_data(_image_data(w, '--psm 4'), w)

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


def _keep_picture(img):
    """Keep the picture for a moment (database) so its extra readings can be made later; returns the reference."""
    import scan_parts
    buf = io.BytesIO()
    img.convert('RGB').save(buf, format='PNG')
    return scan_parts.keep_blob(buf.getvalue(), 'quote-picture')


def alternates_for(ref):
    """The three extra readings of a kept picture (see image_pages)."""
    import scan_parts
    from PIL import Image
    blob = scan_parts.take_blob(ref)
    return _alternate_readings(Image.open(io.BytesIO(blob)))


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
    words, _ = _ocr_image_words(img)
    page = {'page': 1, 'sheet': _clean(name)[:60], 'ocr': True, 'width': 600, 'lines': ocr_fix(lines_from_words(words)), 'noText': not words}
    # 1C23: a picture with prices on it (a quotation table) is read in more ways — see _alternate_readings
    if sum(1 for w in words if _AMOUNT.search(w[4])) >= 3 or sum(1 for w in words if re.search(r'\d{2}', w[4])) >= 6:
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
