"""1D43 · a ruled table of a PDF read by its lines, not by where its words happen to stand.

In a ruled table the lines say what belongs together: a description over three lines beside one price, a unit in a box that stands over
several rows, a heading over two columns. The words' places alone leave that to be guessed.

    strikes(page)       -> the places of words crossed out on the page (an old price), as rectangles
    lines(page, words)  -> the page's lines as quote_pages.lines_from_words gives them, each row of a ruled table one line with its cells in
                           their columns — or None when no table on the page would read differently

Only a second way to read: quote_text_read takes it when the first one leaves something open and this one does not."""
import re

NEAR = 2.2


def _rules(page):
    """([(y, x0, x1)], [(x, y0, y1)]) — the level and the upright lines drawn on the page."""
    flat, up = [], []
    for d in page.get_drawings():
        for it in d.get('items') or []:
            if it[0] == 'l':
                a, b = it[1], it[2]
                if abs(a.y - b.y) < 1 and abs(a.x - b.x) > 3:
                    flat.append(((a.y + b.y) / 2, min(a.x, b.x), max(a.x, b.x)))
                elif abs(a.x - b.x) < 1 and abs(a.y - b.y) > 3:
                    up.append(((a.x + b.x) / 2, min(a.y, b.y), max(a.y, b.y)))
            elif it[0] == 're':
                r = it[1]
                w, h = abs(r.width), abs(r.height)
                if h < 2.5 and w > 3:
                    flat.append(((r.y0 + r.y1) / 2, r.x0, r.x1))
                elif w < 2.5 and h > 3:
                    up.append(((r.x0 + r.x1) / 2, r.y0, r.y1))
                elif w > 12 and h > 7 and d.get('type') in ('s', 'fs') and d.get('color'):
                    flat += [(r.y0, r.x0, r.x1), (r.y1, r.x0, r.x1)]
                    up += [(r.x0, r.y0, r.y1), (r.x1, r.y0, r.y1)]
        if len(flat) + len(up) > 8000:
            return [], []
    return flat, up


def strikes(page, flat=None):
    """[(x0, y0, x1, y1)] of the words a line runs through: from about where they begin to about where they end, at half their height. A
    ruling of a table or an underline is none."""
    out = []
    try:
        for a in page.annots() or []:
            if a.type and a.type[0] == 11:                      # a strike-out put on in a PDF program
                out.append(tuple(a.rect))
        if flat is None:
            flat = _rules(page)[0]
        if not flat and not out:
            return []
        words = page.get_text('words')
        marks = list(out)
        out = [tuple(w[:4]) for w in words if any(min(w[2], m[2]) - max(w[0], m[0]) > .6 * (w[2] - w[0]) and m[1] - 1 <= (w[1] + w[3]) / 2 <= m[3] + 1 for m in marks)]
        for y, a, b in flat:
            hit = [w for w in words if w[1] + .36 * (w[3] - w[1]) < y < w[1] + .74 * (w[3] - w[1]) and min(b, w[2]) - max(a, w[0]) > .6 * (w[2] - w[0])]
            if hit and a >= min(w[0] for w in hit) - 4 and b <= max(w[2] for w in hit) + 4 and any(re.search(r'\w', w[4]) for w in hit):
                out += [tuple(w[:4]) for w in hit]
    except Exception:  # noqa: BLE001 — a page whose drawings cannot be read
        return []
    return out


def _way(page):
    """Which way the words of the page run: (1, 0) as usual, else the way of most of its letters."""
    n = {}
    for b in page.get_text('dict', flags=0).get('blocks') or []:
        for ln in b.get('lines') or []:
            k = tuple(int(round(v)) for v in ln.get('dir') or (1, 0))
            n[k] = n.get(k, 0) + sum(len(s.get('text') or '') for s in ln.get('spans') or [])
    most = max(n, key=n.get, default=(1, 0))
    return most if n.get(most, 0) >= .7 * sum(n.values()) and n.get(most, 0) >= 40 else (1, 0)


def standing(page):
    """A typed page that lies on its side or upside down in the file (a wide sheet printed on a tall page, a page turned in a PDF program): its
    words came out as single letters in no order. → the page upright (a copy), or the page itself."""
    try:
        if _way(page) == (1, 0):
            return page
        import pymupdf as fitz
        for turn in (90, 270, 180):
            new = fitz.open()
            w, h = (page.cropbox.width, page.cropbox.height)
            up = new.new_page(width=h if turn != 180 else w, height=w if turn != 180 else h)
            up.show_pdf_page(up.rect, page.parent, page.number, rotate=turn)
            if _way(up) == (1, 0) and up.get_text('words'):
                up.keep = new                                     # the copy lives as long as its page
                return up
    except Exception:  # noqa: BLE001 — as it is
        pass
    return page


def pictures(page):
    """Is there something on the page to look at besides its words: a picture of some size, or many drawings (letters drawn as shapes)?"""
    try:
        area = abs(page.rect)
        return any(abs((i['bbox'][2] - i['bbox'][0]) * (i['bbox'][3] - i['bbox'][1])) >= .04 * area for i in page.get_image_info()) or len(page.get_drawings()) > 60
    except Exception:  # noqa: BLE001
        return True


def without(words, struck):
    return [w for w in words if not any(abs(w[0] - s[0]) < .5 and abs(w[1] - s[1]) < .5 for s in struck)] if struck else words


def _edges(vals):
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > NEAR:
            out.append(v)
    return out


def lines(page, words, plain):
    """plain: the lines read the usual way (what stands outside the tables is taken from them)."""
    flat, up = _rules(page)
    if len(flat) < 3 or len(up) < 3:
        return None
    box = {}
    for w in words:
        x, y = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
        left = max((q for q, a, b in up if q <= x and a - NEAR <= y <= b + NEAR), default=None)
        right = min((q for q, a, b in up if q > x and a - NEAR <= y <= b + NEAR), default=None)
        top = max((q for q, a, b in flat if q <= y and a - NEAR <= x <= b + NEAR), default=None)
        low = min((q for q, a, b in flat if q > y and a - NEAR <= x <= b + NEAR), default=None)
        if None not in (left, right, top, low) and w[0] >= left - 3 and w[2] <= right + 3:
            box.setdefault((round(left, 1), round(right, 1), round(top, 1), round(low, 1)), []).append(w)
    if len(box) < 4:
        return None
    # the boxes that touch each other are one table
    boxes, tables = list(box), []
    for b in sorted(boxes, key=lambda b: (b[2], b[0])):
        at = [t for t in tables if any(b[0] <= q[1] + NEAR * 2 and q[0] <= b[1] + NEAR * 2 and b[2] <= q[3] + NEAR * 2 and q[2] <= b[3] + NEAR * 2 for q in t)]
        new = [b]
        for t in at:
            new += t
            tables.remove(t)
        tables.append(new)
    import mail_html
    import quote_pages
    done = []
    for t in tables:
        xs, ys = _edges([v for b in t for v in b[:2]]), _edges([v for b in t for v in b[2:]])
        # rows and columns that no box with words touches still count: the rulings between them
        lo, hi, a_, b_ = ys[0], ys[-1], xs[0], xs[-1]
        ys = _edges(ys + [q for q, a, b in flat if lo < q < hi and b - a > .3 * (b_ - a_) and a >= a_ - 4 and b <= b_ + 4])
        if len(xs) < 3 or len(ys) < 3:
            continue
        # only a table of prices: the boxes of a form ("Client: … | Quote date: …") stay as they stand
        paid = {round(b[2], 0) for b in t if any(_FIG.match(str(w[4])) for w in box[b])}
        if len(paid) < 2:
            continue
        near = lambda v, es: min(range(len(es)), key=lambda k: abs(es[k] - v))      # noqa: E731
        # … and a form whose boxes touch the table's is not of it: from the heading over the first price
        says = {}
        for b in t:
            says.setdefault(near(b[2], ys), []).append(' '.join(str(w[4]) for w in box[b]))
        first = min(near(b[2], ys) for b in t if any(_FIG.match(str(w[4])) for w in box[b]))
        head = first
        while head > 0 and first - head < 3 and len(says.get(head - 1) or []) >= 2 and not any(re.search(r':\s*$|^\s*:|\d{4}|@', x) for x in says[head - 1]):
            head -= 1
        ys = ys[head:]
        t = [b for b in t if b[2] >= ys[0] - NEAR]
        if len(ys) < 3:
            continue
        rows = [[] for _ in ys[:-1]]
        for b in t:
            ws = sorted(box[b], key=lambda w: ((w[1] + w[3]) / 2, w[0]))
            said = []
            for ln in quote_pages.lines_from_words(ws):
                more = ' '.join(c['t'] for c in ln['cells'])
                if said and _join(said[-1], more) == said[-1] + more:
                    said[-1] += more
                else:
                    said.append(more)
            c0, c1, r0, r1 = near(b[0], xs), near(b[1], xs), near(b[2], ys), near(b[3], ys)
            if r0 < len(rows):
                rows[r0].append((c0, {'lines': said, 'wide': max(1, c1 - c0), 'high': max(1, r1 - r0), 'tables': 0}))
        if sum(1 for r in rows if len(r) > 1) < 2:
            continue
        # the empty boxes between: a cell keeps its column
        over, full = {}, []
        for r in rows:
            r.sort(key=lambda x: x[0])
            line, col = [], 0
            for c, cell in r:
                while col < c:
                    if not over.get(col):
                        line.append({'lines': [], 'wide': 1, 'high': 1, 'tables': 0})
                    col += 1
                line.append(cell)
                col = c + cell['wide']
            for k in list(over):
                over[k] -= 1
                if over[k] <= 0:
                    del over[k]
            for c, cell in r:
                if cell['high'] > 1:
                    for k in range(c, c + cell['wide']):
                        over[k] = cell['high'] - 1
            full.append(line or [{'lines': [], 'wide': 1, 'high': 1, 'tables': 0}])
        out, _real = mail_html._table(full)
        got = []
        for ln in out:
            got.append([{'t': c.strip(), 'x0': round(xs[min(k, len(xs) - 1)] + 2, 1), 'x1': round((xs[k + 1] if k + 1 < len(xs) else xs[-1] + 20) - 2, 1)} for k, c in enumerate(ln.split('\t')) if c.strip()])
        done.append((ys[0], ys[-1], [g for g in got if g], xs[0], xs[-1]))
    if not done:
        return None
    # what stands outside the tables as the first way has it, on the same lines
    within = lambda ln, c: any(a - 1 < ln['y'] < b + 1 and p - 3 < (c['x0'] + c['x1']) / 2 < q + 3 for a, b, _r, p, q in done)      # noqa: E731
    rest = [(ln['y'], [c for c in ln['cells'] if not within(ln, c)]) for ln in plain]
    blocks = [(y, 0, [cells]) for y, cells in rest if cells] + [(a, b, rows) for a, b, rows, _p, _q in done]
    blocks.sort(key=lambda x: x[0])
    out, y, last = [], 0.0, None
    for top, low, rows in blocks:
        for k, cells in enumerate(rows):
            y += 18.0 if low and k else min(60.0, max(12.0 if not low else 18.0, top - (last if last is not None else top - 20)))
            out.append({'y': round(y, 1), 'cells': [dict(c) for c in cells]})
        last = low or top
    same = lambda a: [tuple(c['t'] for c in ln['cells']) for ln in a]      # noqa: E731
    changed = same(out) != same(plain)
    return out[:quote_pages.MAX_LINES_PER_PAGE] if changed else None


_FIG = re.compile(r'^\W*(?:(?:RM|MYR|USD|US\$|SGD|EUR|IDR)\s*)?(?:\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d+\.\d{2})(?!\d)\W*$', re.I)
_BOXES = re.compile(r"^\W*(?:20|40|45)\s*(?:'|\u2019|ft|feet)?\s*(?:gp|dc|dv|hc|hq|ot|fr|rf)?\W*$|^\W*lcl\W*$", re.I)


def _join(a, b):
    """The next line of a cell under the one before: a word or a figure broken by a narrow box ("Containe" / "r", "3,995.0" / "0") is one."""
    if re.search(r'[A-Za-z]{4,}$', a) and re.fullmatch(r'[a-z]{1,2}', b) or re.search(r'\d[.,]\d{0,2}$', a) and re.fullmatch(r'\d{1,2}', b) or re.fullmatch(r'[A-Z]{2,3}', a) and re.fullmatch(r'[A-Z]', b):
        return a + b
    return a + ' ' + b


def bands(page, words, plain):
    """1D43 · a table without boxes: a description over several lines with its price beside the first, the middle or the last of them. What
    belongs together stands closer than what does not (or between two level lines). → the lines with every such row on one, or None."""
    L = [{'y': ln['y'], 'cells': [dict(c) for c in ln['cells']]} for ln in plain]
    # a line stands where its first words stand: a price set half a line lower moved the middle of the line
    for ln in L:
        at = [(w[1] + w[3]) / 2 for w in words if abs(w[0] - ln['cells'][0]['x0']) < .6 and abs((w[1] + w[3]) / 2 - ln['y']) < 9]
        ln['was'] = ln['y']
        if at:
            ln['y'] = min(at, key=lambda v: abs(v - ln['y']))
    priced = lambda ln: any(_FIG.match(c['t']) for c in ln['cells'][1:]) or len(ln['cells']) > 1 and bool(_FIG.match(ln['cells'][0]['t']))      # noqa: E731
    hs = sorted(w[3] - w[1] for w in words)
    h = hs[len(hs) // 2] if hs else 10.0
    wide = [i for i, ln in enumerate(L) if len(ln['cells']) >= 3 and priced(ln)]
    across = len(wide) == 1 and sum(1 for c in L[wide[0]]['cells'] if _FIG.match(c['t'])) >= 3        # the fees side by side over one line of prices
    if len(wide) < 2 and not across:
        return None
    # from the heading over the first price (and the first lines of its description) to the last price: the form over the table stays as it stands
    a, z = wide[0], wide[-1]
    while a > 0 and wide[0] - a < 9 and L[a]['y'] - L[a - 1]['y'] < 2 * h and not any(re.search(r':\s*$|^\s*:|^[A-Z][\w ./]{1,24}\s:?\s*:\s', c['t']) for c in L[a - 1]['cells']) and not (len(L[a - 1]['cells']) == 1 and len(L[a - 1]['cells'][0]['t']) > 64):
        a -= 1
    while z + 1 < len(L) and L[z + 1]['y'] - L[z]['y'] < 1.25 * h and len(L[z + 1]['cells']) == 1 and not priced(L[z + 1]):
        z += 1
    part = L[a:z + 1]
    flat, _up = _rules(page)
    x0, x1 = min(c['x0'] for ln in part for c in ln['cells']), max(c['x1'] for ln in part for c in ln['cells'])
    level = sorted({round(y, 0) for y in _edges([y for y, p, q in flat if q - p > .45 * (x1 - x0) and part[0]['y'] - 2 * h < y < part[-1]['y'] + 2 * h])})
    gaps = [q['y'] - p['y'] for p, q in zip(part, part[1:])]
    def grouped(apart):
        out = [[part[0]]]
        for k, ln in enumerate(part[1:]):
            if apart(k):
                out.append([ln])
            else:
                out[-1].append(ln)
        paid = [sum(1 for ln in g if priced(ln)) for g in out]
        good = any(len(g) > 1 for g in out) and sum(1 for n in paid if n == 1) >= (1 if across else 2) and sum(1 for n in paid if n > 1) <= .1 * len(out)
        return out if good else None
    groups = None
    if len(level) >= max(4, .6 * sum(1 for ln in part if priced(ln))):
        groups = grouped(lambda k: any(part[k]['y'] < y < part[k + 1]['y'] for y in level))
    if groups is None:
        some = sorted(gaps)
        for j in range(len(some) - 2, -1, -1):                       # the widest gap that can still be one between the lines of a cell
            if some[j] <= 1.3 * h and some[j + 1] >= 1.15 * some[j]:
                cut = (some[j] + some[j + 1]) / 2
                groups = grouped(lambda k: gaps[k] > cut)
                if groups:
                    break
    if not groups:
        return None
    out, y = [{'y': ln['was'], 'cells': ln['cells']} for ln in L[:a]], L[a]['y']
    last = None
    for g in groups:
        y += 0 if last is None else max(18.0, g[0]['y'] - last)
        last = g[-1]['y']
        if len(g) == 1 or sum(1 for ln in g if priced(ln)) > 1 or all(len(ln['cells']) == 1 for ln in g):      # (words alone: no row of the table)
            for k, ln in enumerate(g):
                y += 0 if k == 0 else ln['y'] - g[k - 1]['y']
                out.append({'y': round(y, 1), 'cells': ln['cells']})
            continue
        lines_, cur = [ln['cells'] for ln in g], ''
        if any(sum(1 for c in cs if _BOXES.match(c['t'])) >= 2 for cs in lines_):         # "Rate (RM)" over "20'GP | 40'GP | 40'HC"
            keep = []
            for cs in lines_:
                boxes = sum(1 for c in cs if _BOXES.match(c['t'])) >= 2
                for c in cs:
                    m = re.search(r'\b(RM|MYR|USD|SGD)\b', c['t'], re.I)
                    if not boxes and m and re.fullmatch(r'\W*(?:(?:unit\s+)?(?:rates?|prices?|amount|charges?)\W*)?(?:in\s+)?\(?(?:RM|MYR|USD|SGD)\)?\W*', c['t'], re.I):
                        cur = m.group(1).upper()
                keep.append(cs if boxes else [c for c in cs if not re.fullmatch(r'\W*(?:(?:unit\s+)?(?:rates?|prices?|amount)\W*)?(?:in\s+)?(?:\(?(?:RM|MYR|USD|SGD)\)?)?\W*', c['t'], re.I)])
            lines_ = keep
            for cs in lines_:
                for c in cs:
                    if cur and _BOXES.match(c['t']):
                        c['t'] += ' (%s)' % cur
        cols = []
        for cs in lines_:
            for c in cs:
                hit = next((q for q in cols if min(q['x1'], c['x1']) - max(q['x0'], c['x0']) > 0), None)
                if hit is None:
                    cols.append(dict(c))
                else:
                    hit['t'] = _join(hit['t'], c['t'])
                    hit['x0'], hit['x1'] = min(hit['x0'], c['x0']), max(hit['x1'], c['x1'])
        cols.sort(key=lambda c: c['x0'])
        out.append({'y': round(y, 1), 'cells': cols})
    shift = (y - last) if last is not None else 0.0
    out += [{'y': round(ln['was'] + max(0.0, shift), 1), 'cells': ln['cells']} for ln in L[z + 1:]]
    return out
