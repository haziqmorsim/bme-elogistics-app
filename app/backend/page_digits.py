"""BoilerMech 1D03 · every figure of a scan compared with the other figures printed on the same page.

A reading can be sure of itself and wrong: a speck on an 8 makes it a 5, a thin 3 an 8 — and all the readings of the page say so.
But a page is printed in one or two typefaces: the same digit stands on it many times. Each digit of a price, a number or a date
is laid over the others; one that looks like another digit than it was read as is given back to be checked.

    wrong = Digits(grey, words, px_per_pt, slope).check()     words: (x0, y0, x1, y1, text, confidence)
    → [(index of the word, [(position in the text, what it looks like, how clearly)])]

Pillow only."""
import re

H, W = 30, 22                    # a digit's cell, in pixels
_TOKEN = re.compile(r"(?:RM|MYR|USD|SGD|S\$|\$)?[\d?.,/\-:]*\d[\d?.,/\-:]*")       # ? a sign that must be a digit, not known which
_SEP = '.,:/-'
# digits that look alike in most typefaces (more so when a scan is small); any other two are clearly different prints
_NEAR = {frozenset(p) for p in ('08', '06', '68', '56', '38', '89', '09', '35', '39', '69', '58', '05', '36', '03', '59')}


class Digits:
    def __init__(self, grey, words, k, slope=0.0, most=140):
        self.g, self.k, self.slope = grey, k, slope
        self.words = words
        self.same = {}
        self.cells = {}                                             # index of the word → [(place in the text, digit, picture)]
        self.mono = None
        jobs = [i for i, w in enumerate(words) if _TOKEN.fullmatch(w[4]) and len(re.findall(r'[\d?]', w[4])) >= 2 and w[3] - w[1] >= 3.5]
        jobs.sort(key=lambda i: ('?' not in words[i][4], len(re.findall(r'\d', words[i][4])) < 3, -words[i][5]))
        self.shape = {}                                             # index → (width a digit takes, height of the digits)
        for i in jobs[:most]:
            c = self._cut(words[i], key=i)
            if c:
                self.cells[i] = c
        # a speck on a digit or a line close to it makes the word look taller than the others in its size: cut again at their height
        good = [self.shape[i] for i in self.cells]
        for i in jobs[:most]:
            adv, dh = self.shape.get(i, (0, 0))
            like = sorted(h for a, h in good if abs(a - adv) <= .09 * adv)
            if len(like) >= 3 and (i not in self.cells or abs(dh - like[len(like) // 2]) > .12 * like[len(like) // 2]):
                c = self._cut(words[i], tall=like[len(like) // 2])
                if c:
                    self.cells[i] = c

    # one printed number cut into its digits
    def _cut(self, w, key=None, tall=0):
        from PIL import Image, ImageFilter, ImageOps
        x0, y0, x1, y1, t = w[:5]
        t = re.sub(r'^(?:RM|MYR|USD|SGD|S\$|\$)', lambda m: '#' * len(m.group(0)), t)
        if '#' in t:
            return None
        first = re.search(r'[\d?]', t).start()
        t = t[first:].rstrip('.,:/-')
        h = y1 - y0
        dy = self.slope * (x0 + x1) / 2
        k = self.k
        box = (int((x0 - .12 * h) * k), int((y0 + dy - .3 * h) * k), int((x1 + .12 * h) * k) + 1, int((y1 + dy + .3 * h) * k) + 1)
        box = (max(0, box[0]), max(0, box[1]), min(self.g.width, box[2]), min(self.g.height, box[3]))
        if box[2] - box[0] < 8 or box[3] - box[1] < 8:
            return None
        crop = ImageOps.invert(ImageOps.autocontrast(self.g.crop(box), cutoff=1))
        ink = crop.point(lambda v: 255 if v > 110 else 0)
        # the band of the digits: the rows with real ink around the middle (a comma's tail and the line below are not in it)
        prof = list(_flat(ink.resize((1, ink.height), Image.BOX)))
        top = max(prof)
        if top < 20:
            return None
        mid = len(prof) // 2
        a = b = mid
        lim = .22 * top
        while a > 0 and prof[a - 1] >= lim:
            a -= 1
        while b < len(prof) - 1 and prof[b + 1] >= lim:
            b += 1
        if tall and tall <= len(prof):
            # the rows of that height with the most ink
            sums = [sum(prof[r:r + tall]) for r in range(len(prof) - tall + 1)]
            a = max(range(len(sums)), key=lambda r: sums[r])
            b = a + tall - 1
        if b - a + 1 < .5 * h * k and not tall or b - a + 1 < 6:
            return None
        # where the digits begin and end: the columns with ink above the foot of the line (a comma or a point beside them is not one)
        band = ink.crop((0, a, ink.width, a + max(3, int(.72 * (b - a + 1)))))
        cols = list(_flat(band.resize((band.width, 1), Image.BOX)))
        xs = [i for i, v in enumerate(cols) if v >= 12]
        if not xs:
            return None
        # the ink of the word: Tesseract's box, a little either way
        lo, hi = int((x0 * k) - box[0]), int((x1 * k) - box[0])
        left = min((i for i in xs if i >= lo - .1 * h * k), default=xs[0])
        right = max((i for i in xs if i <= hi + .1 * h * k), default=xs[-1]) + 1
        nd, ns = len(re.findall(r'[\d?]', t)), sum(ch in _SEP for ch in t)
        # the white a digit carries on its sides (a 1 more than the others)
        lb = {False: .2 if t[0] == '1' else .085, True: .19 if t[0] == '1' else .15}
        rb = {False: .2 if t[-1] == '1' else .085, True: .19 if t[-1] == '1' else .15}
        one = {}
        for mono in (False, True):
            unit = nd + (1.0 if mono else .5) * ns - lb[mono] - rb[mono]
            one[mono] = (right - left) / unit
        dh = b - a + 1
        # a digit is .69 (narrow faces .6) to .82 of its height wide, set in a typewriter face .8 to .95
        mono = self.mono
        if mono is None:
            r = one[False] / dh
            mono = ns and r > .93 and one[True] / dh <= .95
        adv = one[bool(mono)]
        if key is not None:
            self.shape[key] = (adv, dh)
        if not .45 * dh <= adv <= 1.05 * dh:
            return None
        out, x = [], left - lb[bool(mono)] * adv
        for i, ch in enumerate(t):
            step = adv if ch.isdigit() or ch == '?' or mono else .5 * adv
            if ch.isdigit() or ch == '?':
                cell = crop.crop((int(round(x)), a, int(round(x + adv)), b + 1)).resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(.8))
                out.append((first + i, ch, cell))
            x += step
        return out

    def check(self, only=None, least=.08):
        """The digits that look like another digit of the page: see the module's text. only: the words to look at (default all)."""
        from PIL import Image, ImageChops
        by = {}
        for i, cells in self.cells.items():
            if self.words[i][5] < 55:
                continue
            for _, d, pic in cells:
                if d != '?':
                    by.setdefault(d, []).append((i, pic))
        ref = [(d, i, pic) for d, v in sorted(by.items()) for i, pic in v[:18]]
        if len(ref) < 12 or len(by) < 2:
            return []
        n = len(ref)
        strip = Image.new('L', (W * n, H), 0)
        for j, (_, _, pic) in enumerate(ref):
            strip.paste(pic, (j * W, 0))

        def means(img, k):
            v = _flat(img.resize((k, 3), Image.BOX))                 # three parts each: the rounding of one evens out
            return [(v[j] + v[k + j] + v[2 * k + j]) / 765.0 for j in range(k)]
        m1, m2 = means(strip, n), means(ImageChops.multiply(strip, strip), n)
        dev = [max(1e-4, b - a * a) ** .5 for a, b in zip(m1, m2)]

        def like(pic):
            """How much a digit is the same print as each of the page's others (correlation, the best of three places)."""
            best = [-1.0] * n
            for dx in (-1, 0, 1):
                q = Image.new('L', (W, H), 0)
                q.paste(pic, (dx, 0))
                a, = means(q, 1)
                b, = means(ImageChops.multiply(q, q), 1)
                sd = max(1e-4, b - a * a) ** .5
                t = Image.new('L', (W * n, H), 0)
                for j in range(n):
                    t.paste(q, (j * W, 0))
                for j, v in enumerate(means(ImageChops.multiply(t, strip), n)):
                    r = (v - a * m1[j]) / (sd * dev[j])
                    if r > best[j]:
                        best[j] = r
            return best
        seen, own = [], {}
        for i in (only if only is not None else list(self.cells)):
            for at, d, pic in self.cells.get(i) or ():
                score = {}
                for (rd, ri, _), v in zip(ref, like(pic)):
                    if ri != i and v > score.get(rd, -1):
                        score[rd] = v
                seen.append((i, at, d, score))
                if d in score:
                    own.setdefault(d, []).append(score[d])
        usual = {d: sorted(v)[len(v) // 2] for d, v in own.items()}
        self.same = {}                                              # index of the word → {place: the digit it cannot be told from}
        odds = {}
        self.sure = set()                                           # (index, place): as good a print of the other digit as that digit's own ones, and clearly not of this one
        for i, at, d, score in seen:
            odd = odds.setdefault(i, [])
            other = max((rd for rd in score if rd != d), key=lambda rd: score[rd], default=None)
            if other is None:
                continue
            if d == '?':
                odd.append((at, other, round(score[other] - max([v for rd, v in score.items() if rd != other] or [0]), 3) if score[other] >= .55 else 0.0))
                continue
            mine = score.get(d)
            near = frozenset((d, other)) in _NEAR
            if mine is None:                                        # a digit that stands nowhere else on the page: said only when it is the picture of another one
                if score[other] >= .9 and not near:
                    odd.append((at, other, .1))
            elif score[other] - mine >= least and score[other] >= .55:
                few = sum(1 for rd, ri, _ in ref if rd == d and ri != i) < 2       # one other of its kind on the page: that one may be the bad print
                odd.append((at, other, round((score[other] - mine) * (.5 if few else 1), 3)))
                if score[other] - mine >= .15 and score[other] >= max(.9, usual.get(other, 1) - .06):
                    self.sure.add((i, at))
            elif score[other] >= .84 and not near:
                odd.append((at, other, .08))                         # the same print read as two different digits in two places: one of the two is wrong
        # two digits of the page that are the same print (a typewriter's 0 with its dot, out of focus: all its readings say 6 or 8): the
        # rarer of the two is taken for the other one; seen twice, the rest of its kind may be a little less alike
        def alike(room):
            out = {}
            for i, at, d, score in seen:
                mine = score.get(d)
                for z, v in score.items():
                    if z != d and mine is not None and frozenset((d, z)) in _NEAR and (len(own.get(z, ())) >= 2 * len(own[d]) or z == '0' and d in '68' and own.get('0')):
                        if v >= usual[z] - .03 - room.get((d, z), 0) and v >= mine - .02 - room.get((d, z), 0):
                            out.setdefault(i, {})[at] = z
                            pairs[d, z] = pairs.get((d, z), 0) + 1
            return out
        pairs = {}
        self.same = alike({})
        twice = {p: .06 for p, n in pairs.items() if n >= 2}
        if twice:
            self.same = alike(twice)
        return [(i, odd) for i, odd in odds.items() if odd]


    # ── has the number as many digits as were read? ─────────────────────────────────────────────────────────
    def count(self):
        """{index of a word: the amount as the page's own digits spell it} — amounts whose print is a digit longer or shorter than what
        was read ("3,175.50" read "31,175.50" by every reading, "580.00" read "80.00"): the white between the digits tells."""
        jobs = []
        for i, w in enumerate(self.words):
            if re.fullmatch(r'\d{1,3}(?:,?\d{3})*\.\d{2}', w[4]) and w[3] - w[1] >= 3.5:
                c = self._columns(w)
                if c:
                    jobs.append((i, w[4]) + c)
        if len(jobs) < 3:
            return {}
        plain = lambda t: ',' in t or len(t) < 7                     # thousands with a comma, as this number has them
        own = {}
        for mono in (False, True):
            v = sorted(_white(c, a, b, _pattern(len(re.sub(r'\D', '', t)), plain(t)), t[0] == '1', t[-1] == '1', mono)[0] for _, t, c, a, b, *_ in jobs)
            own[mono] = v[len(v) // 2]
        mono = own[True] < own[False]
        if own[mono] > .5:                                              # letters run together: the white says nothing
            return {}
        out = {}
        for i, t, c, a, b, crop, y0, dh in jobs:
            n = len(re.sub(r'\D', '', t))
            mine, adv = _white(c, a, b, _pattern(n, plain(t)), t[0] == '1', t[-1] == '1', mono)
            if mine < .6:
                continue
            other = []
            for m in (n - 1, n + 1):
                if m >= 3:
                    v, one = _white(c, a, b, _pattern(m, plain(t) or m == 6), False, False, mono)
                    if v < .32 and v < .35 * mine and .5 * dh <= one <= 1.0 * dh:
                        other.append((v, m, one))
            if not other:
                continue
            v, m, one = min(other)
            cand = self._spell(crop, a, y0, dh, _pattern(m, plain(t) or m == 6), one, mono)
            if cand and cand != t:
                out[i] = cand
        return out

    def _columns(self, w):
        """The ink of a word column by column, with its true ends (a digit Tesseract left out of the box is found beside it)."""
        from PIL import Image, ImageOps
        x0, y0, x1, y1 = w[:4]
        h, k = y1 - y0, self.k
        dy = self.slope * (x0 + x1) / 2
        X0, Y0 = max(0, int((x0 - 1.6 * h) * k)), max(0, int((y0 + dy - .3 * h) * k))
        X1, Y1 = min(self.g.width, int((x1 + 1.2 * h) * k) + 1), min(self.g.height, int((y1 + dy + .3 * h) * k) + 1)
        c0, c1 = int(x0 * k) - X0, int(x1 * k) - X0
        if X1 - X0 < 8 or Y1 - Y0 < 8 or c1 - c0 < 6:
            return None
        crop = ImageOps.invert(ImageOps.autocontrast(self.g.crop((X0, Y0, X1, Y1)), cutoff=1))
        ink = crop.point(lambda v: 255 if v > 110 else 0)
        prof = _flat(ink.crop((c0, 0, c1, ink.height)).resize((1, ink.height), Image.BOX))
        top = max(prof)
        if top < 20:
            return None
        a = b = len(prof) // 2
        while a > 0 and prof[a - 1] >= .22 * top:
            a -= 1
        while b < len(prof) - 1 and prof[b + 1] >= .22 * top:
            b += 1
        dh = b - a + 1
        if dh < 6 or dh > 1.3 * h * k:
            return None
        band = ink.crop((0, a, ink.width, a + max(3, int(.72 * dh))))
        cols = _flat(band.resize((band.width, 1), Image.BOX))
        xs = [i for i in range(max(0, c0), min(len(cols), c1)) if cols[i] >= 12]
        if not xs:
            return None
        lo, hi, gap = xs[0], xs[-1], int(.42 * dh)
        near = [v[2] for v in self.words if v is not w and v[2] <= x0 + .2 * h and abs((v[1] + v[3]) / 2 - (y0 + y1) / 2) < .5 * h]
        wall = int((max(near) - 0) * k) - X0 + 2 if near else 0
        while True:
            j = next((i for i in range(lo - 1, max(-1, lo - gap - 1), -1) if i >= wall and cols[i] >= 12), None)
            if j is None:
                break
            lo = j
        while True:
            j = next((i for i in range(hi + 1, min(len(cols), hi + gap + 1)) if cols[i] >= 12), None)
            if j is None:
                break
            hi = j
        return cols, lo, hi + 1, crop, a, dh

    def _spell(self, crop, left, top, dh, pattern, adv, mono):
        """The digits of a number, each taken for the one of the page's digits it is most like; '' when one of them is like none."""
        from PIL import Image, ImageFilter
        cells, x = [], left - (.15 if mono else .085) * adv
        for ch in pattern:
            if ch == 'd':
                cells.append(crop.crop((int(round(x)), top, int(round(x + adv)), top + dh)).resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(.8)))
            x += adv if ch == 'd' or mono else .5 * adv
        ref = {}
        for i, cs in self.cells.items():
            if self.words[i][5] >= 70:
                for _, d, pic in cs:
                    if d != '?' and len(ref.setdefault(d, [])) < 8:
                        ref[d].append(pic)
        out = ''
        digits = []
        for cell in cells:
            best = sorted(((max(_alike(cell, pic) for pic in pics), d) for d, pics in ref.items()), reverse=True)
            if not best or best[0][0] < .6:
                return ''
            digits.append(best[0][1])
        it = iter(digits)
        for ch in pattern:
            out += next(it) if ch == 'd' else ch
        return out


def _pattern(n, comma):
    """How an amount of n digits is printed: d,ddd.dd"""
    s = ''
    for k in range(n - 2):
        s = 'd' + s
        if comma and (k + 1) % 3 == 0 and k + 1 < n - 2:
            s = ',' + s
    return s + '.dd'


def _white(cols, a, b, pattern, first1, last1, mono):
    """(ink where the page must be white if the print from a to b has this pattern — between its digits, over its comma and its point —
    as a share of the ink of the whole; the width of one digit)."""
    lb = (.19 if first1 else .15) if mono else .2 if first1 else .085
    rb = (.19 if last1 else .15) if mono else .2 if last1 else .085
    sep, nd = 1.0 if mono else .5, pattern.count('d')
    adv = (b - a) / max(.5, nd + sep * (len(pattern) - nd) - lb - rb)
    x, prev, seen = a - lb * adv, '', []
    for ch in pattern:
        if ch == 'd':
            if prev == 'd':
                seen.append((x - .045 * adv, x + .045 * adv))
            x += adv
        else:
            seen.append((x - .02 * adv, x + (sep + .02) * adv))
            x += sep * adv
        prev = ch
    v = []
    for p, q in seen:
        p = max(0, int(round(p)))
        c = cols[p:max(p + 1, int(round(q)))]
        v.append(sum(c) / max(1, len(c)))
    inside = sum(cols[a:b]) / max(1, b - a)
    return sum(v) / max(1, len(v)) / max(1.0, inside), adv


def _alike(p, q):
    """How much two digits are the same print (correlation, the best of three places)."""
    from PIL import Image
    y = _flat(q)
    my = sum(y) / len(y)
    sy = max(1e-6, sum((v - my) ** 2 for v in y)) ** .5
    best = -1.0
    for dx in (-1, 0, 1):
        c = Image.new('L', (W, H), 0)
        c.paste(p, (dx, 0))
        x = _flat(c)
        mx = sum(x) / len(x)
        sx = max(1e-6, sum((v - mx) ** 2 for v in x)) ** .5
        best = max(best, sum((u - mx) * (v - my) for u, v in zip(x, y)) / (sx * sy))
    return best


def _flat(img):
    get = getattr(img, 'get_flattened_data', None)
    return list(get() if get else img.getdata())
