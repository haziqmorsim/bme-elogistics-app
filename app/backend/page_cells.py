"""BoilerMech 1D03 · the words of a page, put back into its printed rows and columns.

Whoever read the page — the PDF's own text, Tesseract (words with their places) or Claude (a copy of the page as text, its
columns apart by spaces) — the layout readers (invoice_layout.py) get the same thing: rows from top to bottom, each a list of
cells from left to right. What stands beside or under a label ("Invoice No." above "EF-100") can only be told with that; a
page read as plain lines has lost it.

  from_pdf(page)     exact places, from the PDF's own words
  from_ocr(data)     exact places, from pytesseract.image_to_data (Output.DICT)
  from_text(text)    the order only: cells are what is apart by a tab, a bar or two spaces and more

Pure functions, no picture work."""
import re


class Cell:
    __slots__ = ('t', 'x0', 'x1', 'c', 'words', 'y', 'h')

    def __init__(self, t, x0, x1, c=None, words=None, y=0.0, h=0.0):
        self.t, self.x0, self.x1, self.c, self.words, self.y, self.h = t, x0, x1, c, words or [], y, h

    def __repr__(self):
        return '%s@%d-%d' % (self.t, self.x0, self.x1)


class Rows(list):
    """The rows of a page; slope: how much lower a line lies per point to the right (already taken out of their places)."""
    slope = 0.0


class Row:
    __slots__ = ('cells', 'y', 'h', 'exact', 'i')

    def __init__(self, cells, y, h=10.0, exact=True, i=0):
        self.cells, self.y, self.h, self.exact, self.i = cells, y, h, exact, i

    @property
    def text(self):
        return ' '.join(c.t for c in self.cells)

    @property
    def wide(self):
        """The row as text with its columns apart."""
        return '   '.join(c.t for c in self.cells)

    def __repr__(self):
        return '<%d %s>' % (self.y, ' | '.join(c.t for c in self.cells))


_DUST_L = re.compile(r'^[‘’“”"`«»°~^*_]+(?=[A-Za-z0-9(])')            # what a copy puts before and after a word
_DUST_R = re.compile(r'(?<=[A-Za-z0-9).,])[‘“”"`«»°~^*_]+$')
_MARK = re.compile(r'^[\s|\[\]{}\\_~`^=*·•—–\-.,:;\'"“”‘’<>°«»]+$')


_MONEY = re.compile(r'(?i)(?:RM|MYR|USD|SGD|US\$|\$)[.:]?')


def _tight(ws):
    """The words of a cell with an amount that came in pieces put together: "MYR 1, 272. 00" → "MYR 1,272.00". ws: (x0, x1, text, …)."""
    out = []
    for w in ws:
        if out:
            a, t = out[-1], str(w[2])
            before = str(out[-2][2]) if len(out) > 1 else ''
            paid = _MONEY.match(a[2]) or _MONEY.fullmatch(before) or len(out) == 1
            if re.fullmatch(r'(?:\D{0,3}\(?)?\d{1,3}(?:,\d{3})*,', a[2]) and re.fullmatch(r'\d{3}(?:\.(?:\d{2,3})?)?\)?', t) and (paid or '.' in t) \
                    or re.fullmatch(r'(?:\D{0,3}\(?)?\d{1,3}(?:,\d{3})*\.', a[2]) and re.fullmatch(r'\d{2}\)?', t) and (',' in a[2] or _MONEY.match(a[2]) or _MONEY.fullmatch(before)):
                out[-1] = (a[0], w[1], a[2] + t) + tuple(min(x, y) if x is not None and y is not None else x if y is None else y for x, y in zip(a[3:], w[3:]))
                continue
        out.append((w[0], w[1], str(w[2])) + tuple(w[3:]))
    return out


def _rows(words, em_of, exact=True, gap=1.0):
    """words: [(x0, y0, x1, y1, text, conf)] → rows. em_of(h): the letter size of a word box of height h."""
    words = [w if w[5] is None else tuple(w[:4]) + (_DUST_R.sub('', _DUST_L.sub('', str(w[4]).strip())),) + tuple(w[5:]) for w in words if str(w[4]).strip()]
    if not words:
        return []
    hs = sorted(w[3] - w[1] for w in words)
    typical = hs[len(hs) // 2] or 1.0
    rows = []
    # a dot or a speck begins no row: it joins the one it stands on
    speck = lambda w: w[5] is not None and not re.search(r'[A-Za-z0-9]', str(w[4])) or w[5] is not None and w[3] - w[1] < .4 * typical
    for w in sorted(words, key=lambda w: (speck(w), (w[1] + w[3]) / 2, w[0])):
        yc, h = (w[1] + w[3]) / 2, max(1.0, w[3] - w[1])
        best = None
        for r in rows if speck(w) else rows[-4:]:
            # on the row when their middles are close; a big letterhead word does not swallow the small line beside it
            lim = .46 * min(max(h, .8 * typical), max(r['h'], .8 * typical))
            if abs(r['y'] - yc) <= lim and (best is None or abs(r['y'] - yc) < abs(best['y'] - yc)):
                best = r
        if best is None:
            rows.append({'y': yc, 'h': h, 'w': [w]})
        else:
            n = len(best['w'])
            best['y'] = (best['y'] * n + yc) / (n + 1)
            best['h'] = max(best['h'], h) if h < 1.6 * best['h'] else best['h']
            best['w'].append(w)
    rows.sort(key=lambda r: r['y'])
    out = Rows()
    for r in rows:
        ws = sorted(r['w'], key=lambda w: w[0])
        em = em_of(sorted(w[3] - w[1] for w in ws)[int(.75 * (len(ws) - 1))])
        cells, cur = [], []
        for w in ws:
            t = str(w[4]).strip()
            if re.fullmatch(r'[|\[\]{}\\_~`]+', t):            # a ruling of the table: whatever is on its two sides is apart
                if cur:
                    cells.append(cur)
                    cur = []
                continue
            if cur and w[0] - cur[-1][2] > gap * em:
                cells.append(cur)
                cur = []
            cur.append(w)
        if cur:
            cells.append(cur)
        cs = []
        for c in cells:
            tight = _tight([(w[0], w[2], str(w[4]).strip(), w[5]) for w in c])
            t = ' '.join(w[2] for w in tight)
            if _MARK.match(t) and not re.fullmatch(r'[-–—.]{1,2}', t):
                continue
            conf = [w[5] for w in c if w[5] is not None]
            cs.append(Cell(t, c[0][0], max(w[2] for w in c), min(conf) if conf else None, tight,
                           sum((w[1] + w[3]) / 2 for w in c) / len(c), max(w[3] - w[1] for w in c)))
        if cs:
            out.append(Row(cs, r['y'], r['h'], exact))
    for i, r in enumerate(out):
        r.i = i
    return out


def from_pdf(page):
    """A PDF page's own words (points)."""
    try:
        import page_grid
        page = page_grid.standing(page)
        words = page_grid.without(page.get_text('words'), page_grid.strikes(page))      # 1D43: without what is crossed out
    except Exception:  # noqa: BLE001 — no words, no rows
        return []
    # the box of a PDF word is the font's ascender to descender: about 1.2–1.37 of the letter size; a word space is a
    # quarter of it (0.6 in a typewriter font), a column gap one and more
    return _rows([(w[0], w[1], w[2], w[3], w[4], None) for w in words], lambda h: h / 1.25, gap=.95)


def from_ocr(data, scale=1.0):
    """pytesseract.image_to_data(..., output_type=DICT) → rows (pixels ÷ scale)."""
    n = len(data.get('text') or [])
    words, line = [], {}
    for i in range(n):
        t = str(data['text'][i]).strip()
        if not t:
            continue
        try:
            conf = float(data['conf'][i])
        except (TypeError, ValueError):
            conf = None
        x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
        if h > 6 * max(6, w) and len(t) <= 2:                       # a tall thin thing read as "|" or "l": a ruling
            t = '|'
        words.append((x / scale, y / scale, (x + w) / scale, (y + h) / scale, t, conf))
        if t != '|' and len(t) > 1:
            line.setdefault((data['block_num'][i], data['par_num'][i], data['line_num'][i]), []).append(words[-1])
    words, slope = _level(words, line)
    # a word's box is its capitals, 0.72 of the letter size; the space between words is told by the page itself (a typewriter
    # font sets its words three times as far apart as a printed one)
    gaps = sorted((b[0] - a[2]) / max(1.0, a[3] - a[1], b[3] - b[1]) for ws in line.values() for a, b in zip(sorted(ws), sorted(ws)[1:]) if b[0] > a[2])
    small = [g for g in gaps if g < 2.0]
    usual = small[len(small) // 2] if len(small) >= 12 else .4
    rows = _rows(words, lambda h: h, gap=max(1.25, min(2.2, 1.85 * usual)))
    if rows:
        rows.slope = slope
    return rows


def from_words(words, slope=0.0):
    """Words with their places in points, the page's slope already out of them (page_words.agree) → rows."""
    words = [w for w in words if str(w[4]).strip()]
    rows, gaps = {}, []
    hs = sorted(w[3] - w[1] for w in words)
    h = (hs[len(hs) // 2] if hs else 8.0) or 1.0
    for w in sorted(words, key=lambda w: w[0]):
        rows.setdefault(round((w[1] + w[3]) / 2 / h), []).append(w)
    for ws in rows.values():
        gaps += [(b[0] - a[2]) / max(1.0, a[3] - a[1], b[3] - b[1]) for a, b in zip(ws, ws[1:]) if b[0] > a[2]]
    small = sorted(g for g in gaps if g < 2.0)
    usual = small[len(small) // 2] if len(small) >= 12 else .4
    out = _rows(words, lambda h: h, gap=max(1.25, min(2.2, 1.85 * usual)))
    if out:
        out.slope = slope
    return out


def _level(words, line):
    """The page's slope taken out: the words of a line as Tesseract put them together lie on one height (half a degree moves
    the amounts at the right edge onto the row below their descriptions)."""
    slopes = []
    for ws in line.values():
        ws = sorted(ws)
        if len(ws) < 3 or ws[-1][0] - ws[0][0] < 90:
            continue
        # the feet of the words; the ones with a letter below the line (g, y, comma) stand a little lower
        pts = [((w[0] + w[2]) / 2, w[3]) for w in ws if not re.search(r'[gjpqyQ,;()/$|@]', w[4])]
        if len(pts) < 3 or pts[-1][0] - pts[0][0] < 90:
            continue
        pairs = sorted((b[1] - a[1]) / (b[0] - a[0]) for i, a in enumerate(pts) for b in pts[i + 1:] if b[0] - a[0] > 60)
        if pairs:
            slopes.append((pairs[len(pairs) // 2], pts[-1][0] - pts[0][0]))
    if len(slopes) < 3:
        return words, 0.0
    slopes.sort()
    total, acc, m = sum(w for _, w in slopes), 0, 0.0
    for v, w in slopes:
        acc += w
        if acc >= total / 2:
            m = v
            break
    if abs(m) < .0008 or abs(m) > .07:
        return words, 0.0
    return [(w[0], w[1] - m * (w[0] + w[2]) / 2, w[2], w[3] - m * (w[0] + w[2]) / 2, w[4], w[5]) for w in words], m


def from_text(text, dy=12.0):
    """A copy of the page as text: one printed line per line, columns apart by a tab, a bar or two spaces and more. The places
    are only the order (exact=False)."""
    out = []
    for i, ln in enumerate(str(text or '').replace('\r', '').replace('\f', '\n').split('\n')):
        ln = ln.expandtabs(1) if '\t' not in ln else ln.replace('\t', '   ')
        if re.fullmatch(r'\s*\|?[\s:|-]*-{2,}[\s:|-]*\|?\s*', ln):        # a markdown table's rule
            continue
        cells = []
        for m in re.finditer(r'(?:[^\s|]|(?<=\S) (?=[^\s|]))+', ln):
            t = m.group(0).strip()
            t = re.sub(r'^\*\*(.+?)\*\*$', r'\1', t)
            if t and not _MARK.match(t) or re.fullmatch(r'[-–—.]{1,2}', t):
                x, ws = m.start(), []
                for w in re.finditer(r'\S+', t):
                    ws.append((x + w.start(), x + w.end(), w.group(0), None))
                ws = _tight(ws)
                cells.append(Cell(' '.join(w[2] for w in ws), m.start(), m.end(), None, ws))
        if cells:
            out.append(Row(cells, i * dy, dy * .8, False))
    for i, r in enumerate(out):
        r.i = i
    return out


def lines(rows):
    return [r.text for r in rows]


# ── is the text of a PDF page the page's own, or something laid over a picture of it? ───────────────────────────────
_READABLE = re.compile(r"[A-Za-z0-9\s.,:;/()&'\"%#@+*=<>\-–—_|!?$£€°²³•·’‘“”×~\[\]{}\\]")
_USUAL = re.compile(r'\b(?:invoice|invois|date|total|amount|no|description|qty|tax|sdn|bhd|to|from|per|rm|myr|charges?|freight|the|of|and|for|page|tel|terms|quotation|price|rate|tarikh|jumlah)\b', re.I)


def genuine(page, text):
    """False when the page's text cannot be taken as exact: a scanner's own reading laid invisibly over the picture of the page
    (its slips would pass as the PDF's own text), or a font whose letters come out as other characters. Such a page is read
    like any other scan."""
    t = str(text or '')
    body = re.sub(r'\s', '', t)
    if len(body) < 30:
        return False
    odd = sum(1 for ch in body if not _READABLE.match(ch) and not ('\u4e00' <= ch <= '\u9fff' or '\u00c0' <= ch <= '\u024f'))
    if odd > .12 * len(body):
        return False
    if len(body) >= 200 and not _USUAL.search(t):
        return False                                               # not one everyday word on a full page: a font without its letters
    try:
        area = abs(page.rect)
        big = any(abs((i['bbox'][2] - i['bbox'][0]) * (i['bbox'][3] - i['bbox'][1])) >= .6 * area for i in page.get_image_info())
        if not big:
            return True
        # words printed over a full-page picture (a letterhead as background) are visible; a scanner's are not
        seen = hidden = 0
        for s in page.get_texttrace():
            n = len(s.get('chars') or ())
            if s.get('type') == 3 or s.get('opacity', 1) == 0:
                hidden += n
            else:
                seen += n
        return hidden <= .3 * (seen + hidden)
    except Exception:  # noqa: BLE001
        return True


def pictured(page):
    """The page has something to look at besides its text (a picture, or letters drawn by a font): it can be read as a scan."""
    try:
        return bool(page.get_image_info()) or bool(page.get_fonts())
    except Exception:  # noqa: BLE001
        return False
