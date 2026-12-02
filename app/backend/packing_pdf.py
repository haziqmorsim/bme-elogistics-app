"""V1C·5: a packing list saved as PDF -> the same rows the Excel reader gets (packing_list.read_sheet).

A PDF has no cells, only words with a position. This module rebuilds the table from those positions:

    1. words -> text lines (words on one height)
    2. the table header is the line with DESCRIPTION, plus the header lines around it (QTY / UOM / (KG) / L W H …)
    3. columns are the vertical bands where the data words sit; the white gaps between the bands are the cell borders
    4. every word goes into the band it overlaps; lines closer together than one row are one row (a wrapped
       description); blank rows are put back from the line spacing, because the reader uses them (a heading stands
       two rows below the previous package)
    5. the header printed again on every page is dropped; the totals row ends a table, and the next header (a 2nd
       shipment sheet) starts a new one

Nothing is guessed: a PDF that is a scan (no text), or one where no table header is found, is refused with a plain
message. And packing_list.read_file accepts a PDF only when its packages add up to the total row printed on it —
a misread column can therefore never slip through as a wrong volume.

Uses only page.get_text('words') of PyMuPDF, the call the quotation pages already rely on.
"""
import re
import statistics

MIN_WORDS = 40
RES = 2                       # coverage profile: bins per PDF point
_FOOT = re.compile(r'^(PAGE\s*)?\d+\s*(OF|/)\s*\d+$|^PAGE\s*\d+$|^-\s*\d+\s*-$', re.I)
_VOCAB = re.compile(r"^(QTY|UOM|\(?KGS?\)?|\(M\)|WEIGHT|PACKAGES?|\(M[³3]\)|M[³3]|CBM|VOLUME|POINT|CODE|DATE|STATUS|REMARKS?|TOTAL|GROSS|NETT?|L|W|H|NO\.?|OF|"
                    r"ITEMS?|PICK-?UP|PICK|UP|MEASUREMENTS?|MODEL|DESCRIPTIONS?|PACKING|D/?O|LORRY|DIMENSIONS?|\(MM?\)|\(CM\))$", re.I)
_DESC = re.compile(r'^DESCRIPTIONS?$', re.I)
# the totals row that ends a table: nothing but two to four numbers, the first of them the weight ("372,722  1122.80")
_TOTALS = re.compile(r'^(?:(?:GRAND\s+)?TOTAL\s*:?\s*)?\d[\d,]{3,}(?:\.\d+)?(?:\s+\d[\d,]*(?:\.\d+)?){1,3}$', re.I)
_MODEL = re.compile(r'^\d{4}\s*(SAT|SH|SUP)\b', re.I)


class PdfError(ValueError):
    pass


def _open(blob):
    try:
        import pymupdf as fitz
    except ImportError:                                   # older installs
        import fitz
    try:
        doc = fitz.open(stream=blob, filetype='pdf')
    except Exception as exc:
        raise PdfError('This PDF could not be opened: ' + str(exc)[:120])
    if getattr(doc, 'needs_pass', False) or getattr(doc, 'is_encrypted', False):
        raise PdfError('This PDF is password-protected. Save it without a password, or upload the Excel file.')
    return doc


def _page_words(page):
    out = []
    for w in page.get_text('words') or []:
        t = str(w[4]).strip()
        if t:
            out.append({'x0': float(w[0]), 'y0': float(w[1]), 'x1': float(w[2]), 'y1': float(w[3]), 't': t})
    return out


def _lines(words):
    """Words on one height -> a line (sorted left to right)."""
    if not words:
        return []
    hs = sorted(w['y1'] - w['y0'] for w in words)
    tol = max(0.8, 0.28 * hs[len(hs) // 2])          # words of one line share a centre; lines of a wrapped heading can be 2.5 pt apart
    ws = sorted(words, key=lambda w: ((w['y0'] + w['y1']) / 2, w['x0']))
    lines = []
    for w in ws:
        c = (w['y0'] + w['y1']) / 2
        if lines and abs(c - lines[-1]['c']) <= tol:
            ln = lines[-1]
            ln['w'].append(w)
            ln['c'] += (c - ln['c']) / len(ln['w'])
        else:
            lines.append({'c': c, 'w': [w]})
    for ln in lines:
        ln['w'].sort(key=lambda w: w['x0'])
        ln['w'] = _unspace(ln['w'])
        ln['text'] = ' '.join(w['t'] for w in ln['w'])
    return lines


def _unspace(ws):
    """'T O T A L' — a heading whose letters are spread across the cell — is one word. Three or more single letters
    standing closer together than a letter is high are joined; 'L  W  H' (three column headings) are far apart and stay."""
    out, i = [], 0
    while i < len(ws):
        j = i
        while (j + 1 < len(ws) and len(ws[j]['t']) == 1 and len(ws[j + 1]['t']) == 1 and ws[j]['t'].isalpha() and ws[j + 1]['t'].isalpha()
               and ws[j + 1]['x0'] - ws[j]['x1'] < 0.9 * (ws[j]['y1'] - ws[j]['y0'])):
            j += 1
        if j - i >= 2:
            out.append({'x0': ws[i]['x0'], 'y0': min(w['y0'] for w in ws[i:j + 1]), 'x1': ws[j]['x1'], 'y1': max(w['y1'] for w in ws[i:j + 1]),
                        't': ''.join(w['t'] for w in ws[i:j + 1])})
        else:
            out.extend(ws[i:j + 1])
        i = j + 1
    return out


def _collapse(text):
    """'T O T A L' (letters spread across a cell) -> 'TOTAL'."""
    parts = text.split()
    if len(parts) >= 3 and all(len(p) == 1 for p in parts):
        return ''.join(parts)
    return text


def _is_header_line(ln):
    toks = _collapse(ln['text']).split()
    return bool(toks) and all(_VOCAB.match(t) for t in toks)


def _header_block(lines):
    """(first, hdr, last) line indexes of the table header on a page, or None."""
    hdr = next((i for i, ln in enumerate(lines) if any(_DESC.match(w['t']) for w in ln['w'])), None)
    if hdr is None:
        return None
    first = hdr
    while first > 0 and hdr - first < 3 and _is_header_line(lines[first - 1]):
        first -= 1
    last = hdr
    while last + 1 < len(lines) and last - hdr < 3 and _is_header_line(lines[last + 1]):
        last += 1
    return first, hdr, last


def _signature(ln):
    return tuple(sorted((w['t'].upper(), round(w['x0'] / 4)) for w in ln['w'] if _VOCAB.match(w['t'])))


def _runs(ln, gap):
    """Words of a line joined into phrases: a new phrase starts where the white space is wider than `gap`."""
    out, cur = [], None
    for w in ln['w']:
        if cur is not None and w['x0'] - cur['x1'] <= gap:
            cur['t'] += ' ' + w['t']
            cur['x1'] = w['x1']
        else:
            cur = {'x0': w['x0'], 'x1': w['x1'], 't': w['t']}
            out.append(cur)
    return out


def _bands(data_lines, header_lines, width):
    """Column bands [(x0, x1)] from where the words of the table sit."""
    n = int(width * RES) + 4
    cov = [0] * n
    for ln in data_lines:
        for w in ln['w']:
            for k in range(max(0, int(w['x0'] * RES)), min(n - 1, int(w['x1'] * RES)) + 1):
                cov[k] += 1
    thr = max(1, int(len(data_lines) * 0.004))
    bands, cur = [], None
    for k in range(n):
        on = cov[k] > thr
        if on and cur is None:
            cur = k
        if not on and cur is not None:
            bands.append([cur / RES, (k - 1) / RES])
            cur = None
    merged = []
    for b in bands:
        if merged and b[0] - merged[-1][1] < 1.2:
            merged[-1][1] = b[1]
        else:
            merged.append(b)
    # a column that only has a header (an empty ITEMS CODE column) still is a column; "ITEMS CODE" is one heading
    for ln in header_lines:
        for w in _runs(ln, 0.8 * max((x['y1'] - x['y0'] for x in ln['w']), default=6.0)):
            if not any(min(w['x1'], b[1]) - max(w['x0'], b[0]) > 0 for b in merged):
                merged.append([w['x0'], w['x1']])
                merged.sort()
                again = []
                for b in merged:
                    if again and b[0] - again[-1][1] < 1.2:
                        again[-1][1] = max(again[-1][1], b[1])
                    else:
                        again.append(b)
                merged = again
    # a band without a header of its own that touches the band on its left is the long end of that text column
    heads = [(w['x0'], w['x1']) for ln in header_lines for w in ln['w']]
    out = []
    for b in merged:
        has_head = any(min(h[1], b[1]) - max(h[0], b[0]) > 0 for h in heads)
        if out and not has_head and b[0] - out[-1][1] < 4.0:
            out[-1][1] = b[1]
        else:
            out.append(b)
    return [(b[0], b[1]) for b in out]


def _cells(ln, bands, collapse=False):
    """One line -> a cell per band (text of the words that fall into it).

    A word that overlaps a band belongs to it (the band it overlaps most). A word in the white gap between two bands is
    the end of a long text running out of its column — it stays with the word on its left when it follows it like the
    next word of a sentence; otherwise it goes to the nearest band."""
    cells = [[] for _ in bands]
    prev, prev_band = None, None
    for w in ln['w']:
        best, score = None, 0.0
        for i, b in enumerate(bands):
            ov = min(w['x1'], b[1]) - max(w['x0'], b[0])
            if ov > score:
                best, score = i, ov
        if best is None:
            if prev is not None and w['x0'] - prev['x1'] <= 0.8 * (w['y1'] - w['y0']):
                best = prev_band
            else:
                best = min(range(len(bands)), key=lambda i: min(abs(w['x0'] - bands[i][1]), abs(bands[i][0] - w['x1'])))
        cells[best].append(w['t'])
        prev, prev_band = w, best
    out = [' '.join(c) if c else None for c in cells]
    if collapse:
        out = [None if c is None else _collapse(c) for c in out]
    return out


def _pitch(pages):
    """Height of one table row: the spacing that occurs most often between two text lines."""
    gaps = []
    for lines in pages:
        for a, b in zip(lines, lines[1:]):
            g = b['c'] - a['c']
            if g > 1.5:
                gaps.append(g)
    if not gaps:
        return 10.0
    count = {}
    for g in gaps:
        k = round(g * 4)                                   # quarter-point bins
        count[k] = count.get(k, 0) + 1
    mode = max(count, key=lambda k: (count[k] + count.get(k - 1, 0) + count.get(k + 1, 0), -k)) / 4.0
    near = [g for g in gaps if abs(g - mode) <= 0.15 * mode] or [mode]
    return statistics.median(near)


def sheets(blob, name=''):
    """[(sheet name, rows)] for packing_list.read_sheet. Raises PdfError when the PDF cannot be read as a table."""
    doc = _open(blob)
    try:
        pages = []
        for page in doc:
            pages.append({'w': _page_words(page), 'width': float(page.rect.width), 'height': float(page.rect.height)})
    finally:
        try:
            doc.close()
        except Exception:
            pass
    total = sum(len(p['w']) for p in pages)
    if total < MIN_WORDS:
        # V1C·9: a scan — a picture of the list with no text in it. It is read by OCR, every value more than once, and proved
        # by the sheet's own arithmetic (packing_scan); what could not be proved is listed for a person to look at.
        import packing_scan
        return packing_scan.sheets(blob, name)
    # ── split the pages into sheets: a sheet starts at a table header and runs until a different header appears ──
    found = []                                            # {'sig', 'head': [lines], 'hblock': [lines], 'pages': [[data lines]], 'closed', 'width'}
    cur = None
    for p in pages:
        lines = [ln for ln in _lines(p['w']) if not _FOOT.match(ln['text'].strip())]
        if not lines:
            continue
        hb = _header_block(lines)
        if hb:
            first, hdr, last = hb
            sig = _signature(lines[hdr])
            if cur is None or cur['closed'] or sig != cur['sig']:
                cur = {'sig': sig, 'info': lines[max(0, first - 8):first], 'hblock': lines[first:last + 1], 'pages': [], 'closed': False, 'width': p['width'],
                       'top': []}
                found.append(cur)
            data = lines[last + 1:]
            cur['top'].append(lines[last]['c'])
        elif cur is not None:
            data = lines                                  # a page of the same table without a repeated header
            cur['top'].append(None)
        else:
            continue                                      # a cover page
        if cur['closed']:
            continue                                      # pages after the totals row that do not start a new table
        end = next((i for i, ln in enumerate(data) if _TOTALS.match(ln['text'].strip())), None)
        if end is not None:
            data = data[:end + 1]                         # the totals row is the last row of a table, wherever the page breaks
            cur['closed'] = True
        cur['pages'].append(data)
    if not found:
        raise PdfError('No packing list table was found in this PDF (it needs the column headings DESCRIPTION, WEIGHT and L / W / H). '
                       'Upload the Excel file.')
    out = []
    for si, sh in enumerate(found):
        data_all = [ln for pg in sh['pages'] for ln in pg]
        if len(data_all) < 2:
            continue
        bands = _bands(data_all, sh['hblock'], sh['width'])
        if len(bands) < 5:
            continue
        pitch = _pitch(sh['pages'])
        rows = []
        # the lines above the table: END USER / SERIAL NO / DATE / CAPACITY, one phrase per cell
        for ln in sh['info']:
            rows.append([r['t'] for r in _runs(ln, 10.0)])
        model = next((r['t'] for ln in sh['hblock'] for r in _runs(ln, 4.0) if _MODEL.match(r['t'])), '')
        if model and not any(re.search(r'CAPACITY', str(c or ''), re.I) for row in rows for c in row):
            rows.append(['MODEL : ' + model])
        for ln in sh['hblock']:
            rows.append(_cells(ln, bands, collapse=True))
        # where the rows of a full page start and end: blank rows at the top or the bottom of a page are put back from that
        firsts = [pg[0]['c'] - (top or 0) for pg, top in zip(sh['pages'], sh['top']) if pg and top is not None]
        first_off = min(firsts) if firsts else None
        lasts = [pg[-1]['c'] for pg in sh['pages'][:-1] if pg]
        last_y = max(lasts) if lasts else None
        blank = [None] * len(bands)
        for pi, (pg, top) in enumerate(zip(sh['pages'], sh['top'])):
            if not pg:
                continue
            if pi > 0 and top is not None and first_off is not None:
                for _ in range(max(0, min(8, int(round((pg[0]['c'] - top - first_off) / pitch))))):
                    rows.append(list(blank))
            prev = None
            for ln in pg:
                cells = _cells(ln, bands)
                if prev is not None and ln['c'] - prev < 0.72 * pitch:
                    # closer than a row: the same row. A cell with wrapped text is two lines high, and the other cells of
                    # that row sit half-way between them.
                    last = rows[-1]
                    for i, c in enumerate(cells):
                        if c:
                            last[i] = c if not last[i] else last[i] + ' ' + c
                    prev = ln['c']
                    continue
                if prev is not None:
                    for _ in range(max(0, min(8, int(round((ln['c'] - prev) / pitch)) - 1))):
                        rows.append(list(blank))
                rows.append(cells)
                prev = ln['c']
            if pi < len(sh['pages']) - 1 and last_y is not None:
                for _ in range(max(0, min(8, int(round((last_y - pg[-1]['c']) / pitch))))):
                    rows.append(list(blank))
        # "PACKING LIST - 2ND SHIPMENT" above a table: that table is its own shipment (a PDF has no sheet names)
        text = ' '.join(ln['text'] for ln in sh['info']).upper()
        m = re.search(r'\b(\d)\s*(ST|ND|RD|TH)\b', text) if 'SHIPMENT' in text else None
        out.append([int(m.group(1)) if m else None, rows])
    if not out:
        raise PdfError('The table in this PDF could not be read column by column. Upload the Excel file.')
    nums = [n for n, _ in out]
    named = [n for n in nums if n is not None]
    if named and len(set(named)) == len(named) and nums.count(None) <= 1:
        free = next(k for k in range(1, 10) if k not in named)          # the table without a number is the remaining shipment
        suffix = lambda k: 'ST' if k == 1 else 'ND' if k == 2 else 'RD' if k == 3 else 'TH'
        return [(f'{(n or free)}{suffix(n or free)} SHIPMENT (PDF)', rows) for n, rows in out]
    return [('PDF' if len(out) == 1 else f'PDF table {i + 1}', rows) for i, (n, rows) in enumerate(out)]
