"""BoilerMech 1D45 · a haulier's list on a scan or a photo: the cells of its table that were not read right ("ST, i7if" for 5T, 17ft; "LEG" for Klang;
"22T" alone, its first line "40 ft, below" lost; no price in a row) are looked at once more, each on its own and larger. What two looks say is put there;
where they do not agree the page stays as it was read, and nothing outside the table is touched. BM_LORRY_LOOK=0 turns it off.

  again(words, unsure, pics, page_width, slope, until) → (words, unsure)
      words   [(x0, y0, x1, y1, text, conf)] in points, the page's slope taken out of y       unsure   as page_ocr.page_words has them
      pics    a function that gives (the page without its ruled lines, the page as it is), grey, of one size
Synthetic examples only."""
import array
import copy
import os
import re
import time
from collections import Counter

_F = re.I
_LORRY = re.compile(r'lorr[yi]|\blori\b|truck|trailer|vehicle|capac|tonnage|\bsize|\btrip\b|\btons?\b|\d\s?ft\b', _F)
_MONEY = re.compile(r'(?<![\w.,])(?:(?:RM|MYR)\s*)?(?P<v>\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,6}\.\d{2})(?![\d.,]*\d)', _F)
_TRASH = re.compile(r'[|\[\]{}_~`^\u00ab\u00bb\u201c\u201d"\u2018\u2019\u00b0\u00a2\u00a9\u00ae\\]+')
MOST = 16                                                                      # cells of one page


def _straight(pic, slope):
    """The page turned upright: its rows level, its columns too."""
    from PIL import Image
    return pic if abs(slope) < .0012 else pic.transform(pic.size, Image.AFFINE, (1, -slope, 0, slope, 1, 0), Image.BICUBIC, fillcolor=255)


def _ink(dark, box, down):
    """How much of every row (down) or column of a piece of the page is ink."""
    from PIL import Image
    c = dark.crop(tuple(int(round(v)) for v in box)).convert('F')
    if min(c.size) < 1:
        return []
    a = array.array('f')
    a.frombytes(c.resize((1, c.height) if down else (c.width, 1), Image.BOX).tobytes())
    return [v / 255.0 for v in a]


def _runs(prof, least, join, thin):
    """[(from, to)] of the parts with ink; parts nearer than join are one, those thinner than thin are specks."""
    out, at = [], None
    for i, v in enumerate(list(prof) + [0.0]):
        if v > least:
            at = i if at is None else at
        elif at is not None:
            if out and at - out[-1][1] <= join:
                out[-1][1] = i
            else:
                out.append([at, i])
            at = None
    return [tuple(r) for r in out if r[1] - r[0] >= thin]


def _white(prof, at, step, need):
    """From here to the first white band this wide: where the column ends."""
    run, i = 0, at
    while 0 <= i < len(prof):
        run = run + 1 if prof[i] <= .012 else 0
        if run >= need:
            return i - step * (need - 1)
        i += step
    return max(0, min(len(prof) - 1, i))


def _said(crop, tall, many, more=False):
    """What three looks at one cell say, line by line (more: two others). tall: a line's height in pixels."""
    import pytesseract
    import side_by_side
    from PIL import Image, ImageFilter, ImageOps
    if crop.width < 8 or crop.height < 6:
        return []
    f = 46.0 / max(1.0, tall)

    def at(k):
        im = crop.resize((max(1, int(crop.width * k)), max(1, int(crop.height * k))), Image.LANCZOS)
        return ImageOps.expand(ImageOps.autocontrast(im, cutoff=(1, 5)), 26, 255)
    big = at(f * 1.35 if more else f)
    ways = (big.filter(ImageFilter.GaussianBlur(2.2)), at(f * .82).filter(ImageFilter.UnsharpMask(2, 120, 0))) if more else (big, at(f * .7), big.filter(ImageFilter.GaussianBlur(1.6)))
    got = side_by_side.run([lambda im=im: pytesseract.image_to_string(im, config='--psm %d --oem 1' % (6 if many else 7), lang='eng', timeout=8) for im in ways])
    out = []
    for ok, t in got:
        lines = [re.sub(r'\s+', ' ', _TRASH.sub(' ', ln)).strip(" .:;-='") for ln in (t.split('\n') if ok else [])]
        out.append([ln for ln in lines if re.search(r'[A-Za-z0-9]', ln)])
    return [t for t in out if t]


def _most(votes, sure=1.01):
    """The answer at least two of the votes give and no other nearly as often (sure: how many times more), else None. votes: [(answer, …)]"""
    n = Counter(v[0] for v in votes).most_common(2)
    return n[0][0] if n and n[0][1] >= 2 and (len(n) == 1 or n[0][1] >= sure * n[1][1]) else None


def _asked(said, names, read=(), sure=1.01):
    """What a cell says: (the answer, [the looks that give it]) — two more looks when the first ones do not agree on one — or None."""
    votes = [(names(t), t) for t in said() + list(read)]
    votes = [v for v in votes if v[0]]
    best = _most(votes, sure)
    if best is None and votes:
        votes += [v for v in [(names(t), t) for t in said(True)] if v[0]]
        best = _most(votes, sure)
    return (best, [t for v, t in votes if v == best]) if best is not None else None


def _size(lines):
    """The lorry a cell names: its key and how clean it is said, None when it names none or two."""
    import quote_lorry as L
    t = L._mend(' '.join(lines))
    g = L.sizes(t)
    if len(g) != 1 or g[0]['f'] in L.NO_LENGTH:
        return None
    rest = re.sub(r'\b(?:cargo|lorry|lori|truck|trailer|treler|below|under|max|up|to|low|loader|bed|box|open|with|crane|and|above|over|curtain|sider|tonner|footer|van|x|gp|hc|hq|dc|std|trips?|per)\b', ' ', t[:g[0]['a']] + ' ' + t[g[0]['b']:], flags=_F)
    return (g[0]['t'], g[0]['f'], g[0]['low'], g[0]['crane']), len(re.findall(r'[A-Za-z0-9]', rest)) + 2 * len(re.findall(r'[\d%]', rest))      # ("0% 20T": a figure of "40 ft, 20T")


def _place(lines):
    """The town a cell names, '' when none of its words is one that is known (a state alone is no town)."""
    import place_same as P
    import quote_lorry as L
    t = ' '.join(lines)
    if not re.search(r'[A-Za-z]{3}', t):
        return ''
    if L.ours(t) or re.search(r'\bsubang\b', t, _F):
        return 'ours'
    bare = re.sub(r'\b' + L._STATE + r'\b', ' ', t, flags=_F)
    if re.search(r'[A-Za-z]{3}', bare) and not P._told(bare).T:
        return ''                                                             # "MESES TEBAL, PENANG": only the state is understood
    towns = P._told(t).T
    return '+'.join(sorted({x[0][0] for x in towns if x})) or ('a state' if re.fullmatch(L._STATE, re.sub(r'[^a-z ]', ' ', t.lower()).strip(), _F) else '')


def _route(lines):
    """The two towns a cell "Subang - Example Mill, Kulim" goes between, None when one of them is not understood."""
    import quote_lorry as L
    ends = L._two_ends(' '.join(lines))
    a, b = (_place([ends[0]]), _place([ends[1]])) if ends else ('', '')
    return (a, b) if a and b else None


def _sentence(lines):
    """The lorry and the two towns of "Transport from Klang to Example Mill, Kulim by 10T lorry", None when one of them is not understood."""
    import quote_lorry as L
    t = L._mend(' '.join(lines))
    g, by = L.sizes(t), re.search(r'\b(?:by|using|with|via)\s+(?:an?\s+)?(?P<v>[^.;:]{2,60})$', t, _F)
    size, ends = _size([by.group('v') if by else t]) if len(g) == 1 and not re.search(r'\d', t[g[0]['b']:]) else None, L._sentence_ends(t)      # ("by 20T, 4O0ft lorry": something is left that was not understood)
    if by and size and size[1] > 1:
        return None                                                           # "by Sf, 17ft lorry"
    a, b = (_place([ends[0]]), _place([ends[1]])) if ends else ('', '')
    return (size[0], a, b) if size and a and b else None


def _rows(words):
    import quote_pages as QP
    from quote_text_read import Row
    lines = QP.ocr_fix(QP.lines_from_words([w[:5] for w in words]))
    return [r for r in (Row(x['cells'], page=1, y=x.get('y') or 0, ocr=True) for x in lines) if r.cells]


def _table(rows):
    """The heading of a list of lorries: a column with them, or a sentence for every trip. None without one, or when its "Size" is not a lorry's."""
    import quote_lorry as L
    for i in range(len(rows)):
        h = L._heading(rows, i)
        have = {c['k'] for c in h['cols']} if h else set()
        if not have & {'rate', 'amount'} or not ('size' in have and len([c for c in h['cols'] if c['k']]) >= 3 or 'desc' in have):
            continue
        L._widen(rows, h, len(rows))
        size, under = next((c for c in h['cols'] if c['k'] == 'size'), None), rows[h['end']:h['end'] + 40]
        if size:
            named = [bool(L.sizes(L._mend(c['t']))) for r in under for c in r.cells if L._over(c, size) > .5 * (c['x1'] - c['x0']) and re.search(r'\d', L._mend(c['t']))]
            return h if any(named) and sum(named) >= .25 * len(named) else None
        said = [c['t'] for r in under for c in r.cells if re.search(r'\bfrom\b.+\bto\b', c['t'], _F)]
        paid = sum(1 for r in under if any(L._PRICE.match(c['t']) and re.search(r'\d,\d{3}|\d\.\d\d', c['t']) for c in r.cells))
        return h if len(said) >= max(1, .5 * paid) and any(L.sizes(L._mend(c['t'])) for r in under for c in r.cells if re.search(r'[A-Za-z]{3}', c['t'])) else None      # (one haulage among the fees of a shipment is no list of lorries)
    return None


def _crossed(rows):
    """The heading of a table with the lorries on top: a column of places ('to') and one of prices ('rate', with the words over it) for each lorry, or None."""
    import quote_lorry as L
    money = lambda c: bool(L._PRICE.match(c['t']) and re.search(r'\d,\d{3}|\d\.\d\d', c['t']))      # noqa: E731
    apart = []                                                                # "1,540.00 2,030.00" that stand close are two cells
    for r in rows:
        cells = [d for c in r.cells for d in ([p for p, _ in L._several(c)] if re.search(r'\d,\d{3}|\d\.\d\d', c['t']) else []) or [c]]
        if len(cells) != len(r.cells):
            r = copy.copy(r)
            r.cells = cells
        apart.append(r)
    rows = apart
    j = next((j for j, r in enumerate(rows) if sum(map(money, r.cells)) >= 2), None)
    if not j:
        return None
    body = []
    for r in rows[j:j + 60]:
        if body and r.y - body[-1].y > 75:
            break
        if sum(map(money, r.cells)) >= 2:
            body.append(r)
    cols = []
    for c in sorted((c for r in body for c in r.cells if money(c)), key=lambda c: c['x0']):
        on = next((d for d in cols if L._over(c, d) > 0), None)
        if on:
            on['x0'], on['x1'] = min(on['x0'], c['x0']), max(on['x1'], c['x1'])
        else:
            cols.append({'k': 'rate', 'x0': c['x0'], 'x1': c['x1'], 't': ''})
    over = [q for q in rows[:j] if 0 < rows[j].y - q.y <= 48]
    seen = [q for q in over if any(c['x0'] > cols[0]['x0'] - 12 and (L.sizes(L._mend(c['t'])) or L._PIECE.match(c['t'])) for c in q.cells)]
    for c in cols:
        c['t'] = ' '.join(d['t'] for q in seen for d in q.cells if L._over(d, c) > -4)
    sized = [g[0] for c in cols for g in [L.sizes(L._mend(c['t']))] if len(g) == 1]
    text = ' '.join(r.text for r in rows[:j])
    if len(cols) < 2 or len(sized) < max(1, .5 * len(cols)) or not (any(g['t'] for g in sized) or re.search(r'lorr[yi]|\btruck|\btrailer', text, _F)) \
            or re.search(r'\d\W*(?:GP|HC|HQ|OT|RF)\b|\bcontainer|\bfreight\b|\bCBM\b', text, _F):
        return None                                                          # "20'GP | 40'HC": the sizes of containers
    end = rows.index(seen[-1]) + 1
    side = [[c for c in r.cells if c['x1'] < cols[0]['x0']] for r in rows[end:rows.index(body[-1]) + 1]]
    place = [{'k': 'to', 't': '', 'x0': min(c['x0'] for s in side for c in s), 'x1': max(c['x1'] for s in side for c in s)}] if any(side) and all(len(s) < 2 for s in side) else []
    return {'cols': place + cols, 'end': end, 'tops': (seen[0].y, max(seen, key=lambda q: sum(1 for c in q.cells if L.sizes(L._mend(c['t'])))).y)}


class _Page:
    """One list of lorries on one page: its words and its picture, both upright."""

    def __init__(self, words, unsure, rows, head, clean, grey, k, until):
        import page_ocr as PO
        self.words, self.unsure, self.lines, self.head, self.cols, self.clean, self.grey, self.k, self.until, self.left = words, unsure, rows, head, head['cols'], clean, grey, k, until, MOST
        paper, ink = PO._paper(clean)
        self.dark = clean.point(lambda v, lim=paper - .42 * (paper - ink): 255 if v < lim else 0)
        self.ruled = grey.point(lambda v, lim=paper - .3 * (paper - ink): 255 if v < lim else 0)
        self.line = max(5.0, min(sorted(w[3] - w[1] for w in words)[len(words) // 2], 14.0))      # how high a line of print is
        alone = []                                                             # a word that the readings of the page have at two heights, less than a line apart, is one
        for w in sorted(words, key=lambda w: w[1]):
            if not any(w[4] == v[4] and abs(w[0] - v[0]) < self.line and abs(w[2] - v[2]) < self.line and 0 <= w[1] - v[1] < .9 * self.line for v in alone[-40:]):
                alone.append(w)
        self.words = alone

    def look(self):
        if not self.set_out():
            return
        for c in self.money:
            self.prices(c)
        self.tell_rows()
        for c in self.cols:
            if c['k'] == 'size':
                self.lorries(c)
            elif c['k'] in ('from', 'to', 'route') or c['k'] == 'desc' and not self.size:
                self.places(c, _route if c['k'] == 'route' else _sentence if c['k'] == 'desc' else _place)
        if 'tops' in self.head:
            self.tops()

    def set_out(self):
        """Where the table and its columns are: a column ends at a white band from the heading to the last price."""
        import quote_lorry as L
        cols, line, k = self.cols, self.line, self.k
        self.size = next((c for c in cols if c['k'] == 'size'), None)
        self.money = [c for c in cols if c['k'] == 'rate'] if 'tops' in self.head else [next((c for c in cols if c['k'] == 'rate'), None) or next(c for c in cols if c['k'] == 'amount')]
        self.top = self.lines[self.head['end'] - 1].y + .8 * line
        body = self.lines[self.head['end']:]
        self.priced = [(r.y, c) for r in body for c in r.cells if L._PRICE.match(c['t']) and re.search(r'\d{3}|\.\d\d', c['t']) and any(L._over(c, m) > 0 for m in self.money)]
        if not self.priced:
            return False
        unit, desc = next((c for c in cols if c['k'] == 'unit'), None), None if self.size else next((c for c in cols if c['k'] == 'desc'), None)
        under = lambda c, h: h is not None and L._over(c, h) > .5 * (c['x1'] - c['x0'])      # noqa: E731
        ends = [c for c in cols if c['k'] in ('from', 'to', 'route', 'size', 'desc', 'unit', 'rate')]
        cell = lambda c: sum(1 for h in ends if L._over(c, h) > 0) == 1 and c['x1'] - c['x0'] < 170      # noqa: E731
        last = before = self.priced[0][0]
        for r in body:                                                         # the table ends where prices, lorries and "TRIP" stop following each other
            if r.y - last > (160 if r.y - before <= 32 else 75):               # (a row whose price was not read stands between two that were)
                break
            before = max(before, r.y)
            if r.y > last and any(any(under(c, m) for m in self.money) and re.search(r'\d[\d,.]{2,}', c['t']) or under(c, self.size) and L.sizes(L._mend(c['t']))
                                  or under(c, unit) and re.fullmatch(r'\W*(?:per|(?:per\s+)?(?:trips?|lorry|load))\W*', c['t'], _F)
                                  or desc is not None and L._over(c, desc) > 0 and re.search(r'\bfrom\b.+\bto\b', c['t'], _F) for c in r.cells):
                last = r.y
            elif r.y > last and len(ends) > 3 and sum(1 for c in r.cells if cell(c)) >= 2:      # words in two of its columns: a row whose price is not to be read
                last = r.y
        self.low = min(last + 2.2 * line, self.dark.height / k - 2)
        across, need, self.ends = _ink(self.dark, (0, self.top * k, self.dark.width, self.low * k), False), max(3, int(.55 * line * k)), {}
        for c in cols:
            if not 0 <= int((c['x0'] + c['x1']) / 2 * k) < len(across):
                return False
            a, b = _white(across, int(max(0, c['x0'] * k + 1)), -1, need) / k, _white(across, int(min(len(across) - 1, c['x1'] * k - 1)), 1, need) / k
            self.ends[id(c)] = (max([a - .25 * line] + [d['x1'] for d in cols if d is not c and d['x1'] < c['x0']]), min([b + .25 * line] + [d['x0'] for d in cols if d is not c and d['x0'] > c['x1']]))
        return True

    def bands(self, c, y0, y1):
        """The lines of print of a column between two heights."""
        (a, b), k, line = self.ends[id(c)], self.k, self.line
        return [(y0 + p / k, y0 + q / k) for p, q in _runs(_ink(self.dark, (a * k, y0 * k, b * k, y1 * k), True), .006, .12 * line * k, .32 * line * k)]

    def wide(self, c, lines):
        """From where to where the print of some lines of a column goes, None without any."""
        (a, b), k, line = self.ends[id(c)], self.k, self.line
        w = _runs(_ink(self.dark, (a * k, (lines[0][0] - .3 * line) * k, b * k, (lines[-1][1] + .3 * line) * k), False), .012, 1.2 * line * k, 2)
        return (a + w[0][0] / k, a + w[-1][1] / k) if w else None

    def may(self):
        self.left -= 1
        return self.left >= 0 and time.time() < self.until

    def looked(self, c, lines):
        """(what the looks say of some lines of print of a column, from where to where they go)"""
        k, line, at = self.k, self.line, self.wide(c, lines)
        if not at:
            return lambda more=False: [], self.ends[id(c)]
        crop = self.clean.crop(tuple(int(round(v * k)) for v in (max(0, at[0] - .35 * line), lines[0][0] - .3 * line, at[1] + .35 * line, lines[-1][1] + .3 * line)))
        return lambda more=False: _said(crop, line * k, len(lines) > 1, more), at

    def prices(self, c):
        """A line of the price's column where no price was read, or something beside it ("4 1,965.00"), or a part of it ("860.00" of 2,860.00), or a price unlike
        the others (3,775.05 among 1,405.00, 850.00)."""
        import quote_lorry as L
        line, bands = self.line, self.bands(c, self.top, self.low)
        full = [bool(re.search(r'\.00\D*$', x['t'])) for _y, x in self.priced if x and '.' in x['t']]
        full = len(full) > 2 and sum(full) >= .6 * len(full)
        a, b = self.ends[id(c)]
        mine = lambda w: a - 2 <= (w[0] + w[2]) / 2 <= b + 2      # noqa: E731
        mid = lambda w: (w[1] + w[3]) / 2      # noqa: E731
        # (figures between the lines of print, beside a price: another reading of the same one, "11290" a little over 1,120.00)
        lone = lambda w: mine(w) and re.search(r'\d', w[4]) and all(abs(mid(w) - (p + q) / 2) > .55 * line for p, q in bands)      # noqa: E731
        self.words = [w for w in self.words if not (lone(w) and any(v is not w and mine(v) and L._PRICE.match(v[4]) and not lone(v) and abs(mid(v) - mid(w)) < 1.3 * line for v in self.words))]
        self.priced = [p for p in self.priced if not p[1] or not (L._over(p[1], c) > 0) or any(mine(w) and abs(mid(w) - p[0]) < .8 * line and re.search(r'\d', w[4]) for w in self.words)]
        near = lambda y: min(((p + q) / 2 for p, q in bands), key=lambda m: abs(m - y), default=y)      # noqa: E731
        self.priced = [(near(y) if (not x or L._over(x, c) > 0) and abs(near(y) - y) < 1.1 * line else y, x) for y, x in self.priced]      # as high as it is printed, once
        broad = sorted((w[2] - w[0]) / len(w[4]) for w in self.words if mine(w) and L._PRICE.match(w[4]) and re.search(r'\.\d\d$', w[4]))
        broad, few = broad[(len(broad) - 1) // 2] if broad else 0, len(broad) < 3      # how wide a letter of a price is
        cost = sorted(L._value(m.group('v')) for w in self.words if mine(w) for m in [L._PRICE.match(w[4])] if m and re.search(r'\.\d\d$', m.group('v')))
        most = 4 * cost[len(cost) // 2] if len(cost) > 2 else 0                # "12,570.00" among 1,265.00, 1,850.00, 1,125.00: a ruled line is a 1
        at_ = lambda w: min((q for q in bands if abs(mid(w) - (q[0] + q[1]) / 2) < .6 * line), key=lambda q: abs(mid(w) - (q[0] + q[1]) / 2), default=None)      # noqa: E731
        thick = lambda w: self.thick(w[:1] + (at_(w)[0],) + w[2:3] + (at_(w)[1],)) if at_(w) else 0      # noqa: E731 — (as high as the line of print is: the box of a word can stand half a line off)
        usual = sorted(t for t in (thick(w) for w in self.words if mine(w) and L._PRICE.match(w[4]) and re.search(r'\.\d\d$', w[4])) if t)
        usual = usual[(len(usual) - 1) // 2] if usual else 0                   # how much ink a price is printed with
        round_ = sum(1 for w in self.words if mine(w) and re.search(r'\d\.00$', w[4]) and L._PRICE.match(w[4])) > 1
        comma = sum(1 for w in self.words if any(p <= (w[0] + w[2]) / 2 <= q for m in self.money for p, q in [self.ends[id(m)]]) and re.search(r'\d,\d{3}\.\d\d', w[4])) > 1
        fresh, off = [], []
        high = sorted(q - p for p, q in bands if any(mine(w) and L._PRICE.match(w[4]) and re.search(r'\.\d\d$', w[4]) and abs(mid(w) - (p + q) / 2) < .6 * line for w in self.words))
        high = max(high[(len(high) - 1) // 2], line) if len(high) > 1 else 0    # how high a line with a price is
        for y0, y1 in bands:
            here = [w for w in sorted(self.words) if mine(w) and abs(mid(w) - (y0 + y1) / 2) < .6 * line]
            text, at = ' '.join(w[4] for w in here), self.wide(c, [(y0, y1)])
            paid_ = [w for w in here if re.search(r'\d{3}|\.\d\d', w[4]) or usual and re.search(r'[A-Za-z]{3}|\d', w[4]) and not L._ONLY_RM.match(w[4]) and thick(w) > 1.45 * usual]      # ("TSSRHQD": what a stamp leaves of a price)
            blot = bool(usual) and any(thick(w) > 1.45 * usual for w in paid_)      # a stamp or a pen over it
            thin = bool(usual) and any(0 < thick(w) < .62 * usual for w in paid_ if re.search(r'\d{3}|\.\d\d', w[4]))      # a part of its print is gone
            bent = round_ and broad and any(re.fullmatch(r'\D*\d{4,}\D*', w[4]) and abs((w[2] - w[0]) / broad - len(re.sub(r'\D', '', w[4])) - (2 if len(re.sub(r'\D', '', w[4])) > 5 else 1)) > .7 for w in paid_)      # "55500" as wide as 1,590.00
            cut = bool(here and at) and (min(w[0] for w in here) - at[0] > .55 * line or at[1] - max(w[2] for w in here) > .55 * line
                                         or broad and not few and any((w[2] - w[0]) / len(w[4]) > 1.2 * broad for w in here if re.search(r'\.\d\d$', w[4])))
            ring = bool(high and paid_) and y1 - y0 > 1.5 * high                # a ring round it, a line of a signature: its first figure can be a part of that
            if here and re.fullmatch(r'[\W_]+', text) and y1 - y0 > .6 * line:    # a dash is thin: this is a price under a stamp
                gone_ = {id(w) for w in here}
                self.words, here, text = [w for w in self.words if id(w) not in gone_], [], ''
            huge = most and any(L._value(m.group('v')) > most for w in here for m in [L._PRICE.match(w[4])] if m)
            odd = full and re.search(r'\.(?!00)\d\d\D*$', text) or comma and re.search(r'(?<![\d,.])\d{4,}\.\d\d', text)      # ("2930.00" among 2,610.00 and 1,540.00: its comma was taken for a part of a digit)
            for w in paid_ if ring else ():
                self.doubt(w)
            if L._PRICE.match(text) and re.search(r'\d{3}|\.\d\d', text) and not cut and not huge and not odd and not blot and not thin and not bent or L._ONLY_RM.match(text) or L._NO_PRICE.match(text) \
                    or y1 - y0 > (2.2 if blot else 1.8) * line:
                continue
            paid = None
            if self.may():
                said, (x0, x1) = self.looked(c, [(y0, y1)])
                paid = _asked(said, lambda t: next((m.group('v') for m in [_MONEY.search(L._coin(' '.join(t)).replace(' ,', ',').replace(', ', ','))] if m), None), sure=2)
            if paid and not (blot and broad and paid_ and abs((paid_[-1][2] - paid_[-1][0]) / broad - len(paid[0])) > .7):
                fresh.append((x0, y0, x1, y1, paid[0], 70.0))
                if blot or thin or ring:
                    self.doubt(fresh[-1])
            elif paid_ and (blot or bent):                                    # no figure that can be trusted: "type the price"
                off += paid_
            elif paid_ and (cut or huge or odd or thin):
                for w in paid_:
                    self.doubt(w)
        if off:
            ys = [mid(w) for w in off]
            self.words = [w for w in self.words if not any(w is q for q in off)]
            self.priced = [p for p in self.priced if p[1] and L._over(p[1], c) <= 0 or all(abs(p[0] - y) > .7 * line for y in ys)]
        if not fresh:
            return
        figure, close = lambda t: re.sub(r'\D', '', t), lambda w, f, n: abs(mid(w) - mid(f)) < n * line      # noqa: E731
        # (a price whose place on the page was read a line too low is the same price; figures between the lines of print beside one that was read now are none)
        gone = lambda w: any(f[0] - 2 <= (w[0] + w[2]) / 2 <= f[2] + 2 and (f[1] - 1 <= mid(w) <= f[3] + 1 or figure(w[4]) == figure(f[4]) and close(w, f, 1.7)) for f in fresh) \
            or mine(w) and re.search(r'\d', w[4]) and all(abs(mid(w) - (p + q) / 2) > .5 * line for p, q in bands) and any(close(w, f, 1.5) for f in fresh)      # noqa: E731
        old = [mid(w) for w in self.words if gone(w)]
        self.words = [w for w in self.words if not gone(w)] + fresh
        self.unsure = [u for u in self.unsure if not any(f[0] - 2 <= (u[2] + u[4]) / 2 <= f[2] + 2 and f[1] - 1 <= (u[3] + u[5]) / 2 <= f[3] + 1 for f in fresh)]
        self.priced = [p for p in self.priced if not (any(abs(p[0] - o) < .7 * line for o in old) and (not p[1] or L._over(p[1], c) > 0))] + [(mid(f), None) for f in fresh]

    def thick(self, w):
        """How much ink a word has for its width: the same for every price of a column, more where a stamp or a pen is over it."""
        return sum(_ink(self.dark, tuple(v * self.k for v in w[:4]), True)) / self.k

    def doubt(self, w):
        """A price to be checked by the user."""
        if not any(u[0] == w[4] and abs(u[3] - w[1]) < self.line for u in self.unsure):
            self.unsure = list(self.unsure) + [(w[4], {w[4]: 1.0}, w[0], w[1], w[2], w[3])]

    def tell_rows(self):
        """How high the prices stand, and the rows between them that have none (a price under a stamp, "to be advised"): their lorry and their place are no part of
        the row above or below."""
        self.ys = []
        for y in sorted(p[0] for p in self.priced):
            if y <= self.low + 1 and (not self.ys or y - self.ys[-1] > .7 * self.line):
                self.ys.append(y)
        c = self.size or next((c for c in self.cols if c['k'] in ('to', 'route', 'desc')), None)
        if not c or not self.ys:
            return
        every, mid, bare = self.bands(c, self.top, self.low), lambda q: (q[0] + q[1]) / 2, []
        rules = self.rules(c)
        rooms = [(a, b, [y for y in self.ys if a < y < b], [q for q in every if a < mid(q) < b]) for a, b in zip(rules, rules[1:] + [self.low]) if b - a > 1.3 * self.line]      # (the last one: its lower line lies under the part looked at)
        if len(rooms) > 1 and sum(1 for r in rooms if len(r[2]) == 1) >= max(1, .6 * len(self.ys) - .5):      # ruled lines part the rows
            bare = [(mid(q[0]) + mid(q[-1])) / 2 for a, b, paid, q in rooms if not paid and q and len(q) <= 4]
        elif len(self.ys) > 2:                                                 # as much white between two prices as for one more row, and print in the middle of it
            steps = sorted(b - a for a, b in zip(self.ys, self.ys[1:]))
            step = steps[(len(steps) - 1) // 2]
            for a, b in zip(self.ys, self.ys[1:]):
                n = round((b - a) / step)
                if not 2 <= n <= 5 or abs((b - a) / n - step) > .25 * step or step < 1.6 * self.line:
                    continue
                for j in range(1, n):
                    at = a + j * (b - a) / n
                    q = [q for q in every if abs(mid(q) - at) < .45 * step]
                    if q:
                        bare.append((mid(q[0]) + mid(q[-1])) / 2)
        for y in sorted(bare + ([] if len(rooms) > 1 and bare else self.alone(c))):
            if all(abs(y - z) > 1.2 * self.line for z in self.ys):
                self.ys = sorted(self.ys + [y])

    def alone(self, c):
        """How high the cells stand that name a whole lorry (or a whole trip) and have no price beside them."""
        names = (lambda t: (_size(t) or (0, 9))[1] <= 1) if c is self.size else _sentence if c['k'] == 'desc' else None
        cells, mid = [], lambda q: (q[0][0] + q[-1][1]) / 2
        for q in self.bands(c, self.top, self.low) if names else ():
            if cells and q[0] - cells[-1][-1][1] <= .75 * self.line:
                cells[-1].append(q)
            else:
                cells.append([q])
        taken = sorted({min(range(len(cells)), key=lambda i: abs(mid(cells[i]) - y)) for y in self.ys}) if cells else []
        out, todo, apart = [], [i for i, q in enumerate(cells) if i not in taken and len(q) <= 4], lambda a, b: cells[b][0][0] - cells[a][-1][1]
        every = [apart(i, i + 1) for i in range(len(cells) - 1)]
        even = len(every) > 1 and max(every) <= 1.7 * min(every)               # every cell as far from the next one: each is a row
        while todo:
            white = sorted(apart(a, b) for a, b in zip(taken, taken[1:]))
            white = max(.75 * self.line, .6 * white[(len(white) - 1) // 2]) if white else 1.2 * self.line      # as far from the cells of the prices as these from each other
            found = None
            for i in todo:
                up, down = next((apart(t, i) for t in reversed(taken) if t < i), None), next((apart(i, t) for t in taken if t > i), None)
                near = min(v for v in (up, down) if v is not None)
                if even or near >= white or None not in (up, down) and near >= max(.75 * self.line, .6 * max(up, down)):      # … or in the middle between two of them
                    found = i
                    break
            if found is None:
                break
            todo.remove(found)
            q = cells[found]
            mine, read, _ = self.now(c, q)
            ok = names(read)
            if not ok and c is self.size and self.may():                        # nothing was read there, or half of it
                said, (x0, x1) = self.looked(c, q)
                got = _asked(said, lambda t: next((s[0] for s in [_size(t)] if s and s[1] <= 1), None))
                if got:
                    self.put(mine, mid(q), q, ' '.join(min(got[1], key=lambda t: _size(t)[1])), x0, x1)
                    ok = True
            if ok:
                out.append(mid(q))
                taken = sorted(taken + [found])
        return out

    def rules(self, c):
        """The ruled lines across a column (a line of print is never as dark from side to side)."""
        (a, b), k = self.ends[id(c)], self.k
        return [self.top + (p + q) / 2 / k for p, q in _runs(_ink(self.ruled, (a * k, self.top * k, b * k, self.low * k), True), .85, 2, 1)]

    def cells(self, c):
        """[(a price's height, the lines of print of its row)] of a column: a ruled line parts two rows, else the widest white between their prices."""
        line, ys, every, rules = self.line, self.ys, self.bands(c, self.top, self.low), self.rules(c)
        cut = [(0, max([r for r in rules if r < ys[0] - .3 * line], default=self.top))]      # (the last line of the heading stands above the first ruled line)
        for a, b in zip(ys, ys[1:]):
            drawn = [r for r in rules if a < r < b]
            if drawn:                                                         # (two of them: a row that is not known stands between these prices)
                cut.append((drawn[0], drawn[-1]))
                continue
            mine = [q for q in every if a - 1.6 * line < (q[0] + q[1]) / 2 < b + 1.6 * line]
            gaps = [(q[0] - p[1], -abs((q[0] + p[1]) / 2 - (a + b) / 2), (q[0] + p[1]) / 2) for p, q in zip(mine, mine[1:]) if a - .8 * line < (q[0] + p[1]) / 2 < b + .8 * line]
            cut.append((max(gaps)[2] if gaps else (a + b) / 2,) * 2)
        cut.append((next((r for r in rules if r > ys[-1]), self.low), 0))
        return [(y, [q for q in every if a[1] <= (q[0] + q[1]) / 2 <= b[0]]) for y, a, b in zip(ys, cut, cut[1:])]

    def now(self, c, lines):
        """(the words of a cell, line by line, whether all of its print was read)"""
        a, b = self.ends[id(c)]
        line, mid = self.line, lambda w: (w[1] + w[3]) / 2
        mine = [w for w in self.words if a - 1 <= (w[0] + w[2]) / 2 <= b + 1 and lines[0][0] - .5 * line <= mid(w) <= lines[-1][1] + .5 * line]
        each = [sorted((w for w in mine if min(lines, key=lambda q: abs((q[0] + q[1]) / 2 - mid(w))) == q), key=lambda w: w[0]) for q in lines]
        at = self.wide(c, lines)                                               # "17ft" of "5T, 17ft": there is print where nothing was read
        full = not at or bool(mine) and min(w[0] for w in mine) - at[0] < line and at[1] - max(w[2] for w in mine) < line
        twice = any(min(v[2], w[2]) - max(v[0], w[0]) > .5 * min(v[2] - v[0], w[2] - w[0]) for ws in each for v, w in zip(ws, ws[1:]))      # "Kuantan iuantan"
        return mine, [' '.join(w[4] for w in ws) for ws in each], full and not twice

    def put(self, mine, y, lines, text, x0, x1):
        """The words of a cell in the place of those that were read there, all of them on the line of its price."""
        gone = {id(w) for w in mine}
        self.words = [w for w in self.words if id(w) not in gone] + [(x0, y - .45 * self.line, x1, y + .45 * self.line, text, 70.0)]
        self.unsure = [u for u in self.unsure if not (x0 - 2 <= (u[2] + u[4]) / 2 <= x1 + 2 and lines[0][0] - 2 <= (u[3] + u[5]) / 2 <= lines[-1][1] + 2)]

    def lorry(self, c, y, lines):
        """One cell with a lorry's size."""
        import quote_lorry as L
        mine, read, full = self.now(c, lines)
        was = _size(read)
        if was and was[1] <= 1 and full and all(re.search(r'[A-Za-z0-9]', t) for t in read):
            if len(mine) > 1 or L._mend(' '.join(read)) != ' '.join(read):     # "51," over "17ft": told by the two lines together
                self.put(mine, y, lines, L._mend(' '.join(read)), *(self.wide(c, lines) or self.ends[id(c)]))
            return
        if not self.may():
            return
        said, (x0, x1) = self.looked(c, lines)
        got = _asked(said, lambda t: next((s[0] for s in [_size(t)] if s and s[1] <= 1), None), [read])      # ("ol 17ft": something is printed there that was not read)
        if got:
            best = min(got[1], key=lambda t: (_size(t)[1], abs(len(t) - len(lines))))
            self.put(mine, y, lines, L._mend(' '.join(best)), x0, x1)

    def lorries(self, c):
        for y, lines in self.cells(c):
            if lines and len(lines) <= 4:
                self.lorry(c, y, lines)

    def places(self, c, names):
        cells = self.cells(c)
        own = all(lines for _y, lines in cells)                                # every price has its own place in this column
        for y, lines in cells:
            if not lines or len(lines) > 5:
                continue
            mine, read, full = self.now(c, lines)
            if names is _sentence and not re.search(r'\bfrom\b|\bto\b|transport|lorr[yi]|\d\s?(?:ton|ft)\b', ' '.join(read), _F):
                continue                                                      # another charge of the list
            text = ' '.join(read)
            odd = names is not _sentence and re.search(r'[A-Z]', text) and re.search(r'(?:^|\s)(?!and\b|dan\b|via\b|to\b|sdn\b|bhd\b)[a-z]{3,}', text)      # "cola eey Subang"
            if names(read) and full and not odd and all(re.search(r'[A-Za-z]{2}', t) for t in read):
                if own and len(mine) > 1:
                    self.put(mine, y, lines, ' '.join(read), *(self.wide(c, lines) or self.ends[id(c)]))
                continue
            if not self.may():
                continue
            said, (x0, x1) = self.looked(c, lines)
            got = _asked(said, names, [read] if full and not odd else ())
            if got:
                good, odd = got[1], lambda t: len(re.findall(r'[^\w\s,.()/&\u2013\u2014-]', ' '.join(t)))
                self.put(mine, y, lines, ' '.join(max(good, key=lambda t: (good.count(t), len(t) == len(lines), -odd(t)))), x0, x1)

    def tops(self):
        """The lorries over the prices of a table that has them as its headings."""
        import quote_lorry as L
        first, y = self.head['tops']
        for c in self.money:
            if len(L.sizes(L._mend(c['t']))) != 1 or _size([c['t']]) is None:
                lines = self.bands(c, first - .9 * self.line, self.top)
                if lines and len(lines) <= 4:
                    self.lorry(c, y, lines)


def again(words, unsure, pics, page_width, slope, until):
    if os.environ.get('BM_LORRY_LOOK') == '0' or not any(_LORRY.search(str(w[4])) for w in words):
        return words, unsure
    upright = [(w[0] + slope * w[1], w[1], w[2] + slope * w[1], w[3], w[4], w[5]) for w in words]
    rows = _rows(upright)
    head = _table(rows) or _crossed(rows)
    clean, grey = pics() if head else (None, None)
    if clean is None or grey is None:
        return words, unsure
    clean, grey = _straight(clean, slope), _straight(grey.resize(clean.size) if grey.size != clean.size else grey, slope)
    page = _Page(upright, [(u[0], u[1], u[2] + slope * u[3], u[3], u[4] + slope * u[3], u[5]) for u in unsure], rows, head, clean, grey, clean.width / page_width, until)
    page.look()
    # as the page has them: a column leans as the page does
    return [(w[0] - slope * w[1], w[1], w[2] - slope * w[1], w[3], w[4], w[5]) for w in page.words], [(u[0], u[1], u[2] - slope * u[3], u[3], u[4] - slope * u[3], u[5]) for u in page.unsure]
