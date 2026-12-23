"""BoilerMech 1D03 · several Tesseract readings of one page put together word by word.

Read once, a scan loses a line here, a decimal point there and a letter in between — each reading (larger, smaller, softer, by
columns) somewhere else. The words of the readings are laid over each other by their place on the page, and every place gets
what most readings say; a well-formed amount and a known word count a little more, a speck only one reading saw is left out.
Where the readings do not agree on a figure, the place is given back as unsure: the price is shown to be checked.

    words, unsure = agree([words of reading 1, words of reading 2, …])      a word: (x0, y0, x1, y1, text, confidence)

Pure functions, no picture work."""
import re

_AMOUNT = re.compile(r'(?:RM|MYR|USD|SGD)?\s?-?\(?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}\)?')
_NUMBER = re.compile(r'(?:RM|MYR|USD|SGD)?\s?[\d.,/\-:]*\d[\d.,/\-:]*%?')
_MARKS = re.compile(r'^[\s|\[\]{}\\_~`^=*·•—–\-.,:;\'"“”‘’<>°«»!]+$')
_digits = lambda t: re.sub(r'\D', '', t)
_LIKE = str.maketrans('SsOoIl|§', '55001115')


def _same(t):
    """The text as it is compared: quotes and dashes alike, a colon close to its word, no specks around a figure."""
    t = str(t or '').replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').replace('—', '-').replace('–', '-')
    t = re.sub(r'\s+', ' ', t).strip()
    t = re.sub(r'\s+:', ':', t)
    t = re.sub(r'^[il1|{\[(]([A-Z]{2,6})[il1|}\])]$', r'(\1)', t)                       # "(CMC)" as "{CMC}", "iCMCi"
    t = re.sub(r'^((?:RM|MYR|USD|SGD)?\s?\d{1,3}),(\d{3})(\d{2})$', r'\1,\2.\3', t)                       # "RM2,37500": its point was not seen
    m = re.fullmatch(r'[\s"\'.,:;|~_*`=+<>\[\]{}°-]*((?:RM|MYR|USD|SGD)?\s?[\dSsOoIl|§]{1,3}(?:[.,]?[\dSsOoIl|§]{3})*[.,][\dSsOoIl|§]{2})[\s"\'.,:;|~_*`=+<>\[\]{}°-]*', t)
    if m and len(re.findall(r'\d', m.group(1))) * 2 >= len(re.findall(r'[\dSsOoIl|§]', m.group(1).replace('RM', '').replace('MYR', '').replace('USD', '').replace('SGD', ''))):
        k = re.match(r'(?:RM|MYR|USD|SGD)?\s?', m.group(1)).end()
        minus = '-' if re.match(r'\s*-\d', t) else ''
        v = m.group(1)[k:].translate(_LIKE)
        t = minus + m.group(1)[:k] + re.sub(r'[.,](\d\d)$', r'.\1', re.sub(r'\.(?=\d{3}(?!\d))', ',', v))
    return t


def of(data, scale=1.0):
    """The words of one reading (pytesseract.image_to_data, Output.DICT) in points, with the lines they were read in."""
    out, line = [], {}
    n = len(data.get('text') or [])
    for i in range(n):
        t = str(data['text'][i]).strip()
        if not t:
            continue
        try:
            c = float(data['conf'][i])
        except (TypeError, ValueError):
            c = -1.0
        x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
        if c < 0 or w <= 0 or h <= 0:
            continue
        if h > 6 * max(6, w) and len(t) <= 2 or re.fullmatch(r'[|\[\]{}\\_~`]+', t):          # a ruling
            t = '|'
        elif c < 45 and w > 1.6 * h * max(1, len(t)):                                          # a line or a smudge read as letters
            continue
        out.append((x / scale, y / scale, (x + w) / scale, (y + h) / scale, t, c))
        if t != '|' and len(t) > 1:
            line.setdefault((data['block_num'][i], data['par_num'][i], data['line_num'][i]), []).append(out[-1])
    return out, line


def slope_of(lines):
    """How much lower the lines of the page lie per point to the right, over all the readings of it."""
    import page_cells
    seen = []
    for line in lines:
        _, m = page_cells._level([], line)
        if m:
            seen.append(m)
    if len(seen) * 2 < len(lines):
        return 0.0
    seen.sort()
    return seen[len(seen) // 2]


def level(words, m):
    return [(w[0], w[1] - m * (w[0] + w[2]) / 2, w[2], w[3] - m * (w[0] + w[2]) / 2, w[4], w[5]) for w in words] if m else words


def _vocabulary():
    import quote_pages as QP
    more = ('invoice quotation date total amount description price unit qty quantity currency reference customer attention remarks basis ocean sea air truck day hour '
            'trip per set lump sum sub grand tax service incurred cost advised included excluded subject validity days from the and for with your our no tel fax email page jalan '
            'taman sdn bhd company limited berhad site mill boiler parts packages pallets cases origin destination freight weight gross net volume payment terms conditions '
            'monday january february march april may june july august september october november december').split()
    return QP._FEE_WORDS | set(more)


_VOC = []
_UNIT_WORD = re.compile(r"(?:/|per\s)?\s?(?:container|cont|cntrs?|ctr|cbm|m3|w/m|b/?l|sets?|shipment|shpt|trips?|days?|hours?|hrs?|units?|pcs?|kgs?|tons?|lot|job|awb|rt|mt|[24]0(?:'|hc|hq|gp|ft)?)\.?", re.I)


def _known(t):
    if not _VOC:
        try:
            _VOC.append(_vocabulary())
        except Exception:  # noqa: BLE001
            _VOC.append(set())
    if _UNIT_WORD.fullmatch(t):
        return True
    ws = re.findall(r'[A-Za-z]{3,}', t)
    return bool(ws) and all(w.lower() in _VOC[0] or w.lower().rstrip('s') in _VOC[0] for w in ws)


def _worth(t, c):
    """What one reading's text counts: its confidence, how it is formed."""
    v = .4 + .6 * max(0.0, min(c, 100.0)) / 100
    if _AMOUNT.fullmatch(t):
        v += .3
    elif re.search(r'\d[A-Za-z]\d|\d[.,]\d{1,2}[A-Za-z]|[A-Za-z]\d[.,]\d', t) and not re.search(r'\d(?:x|X)\d', t):
        v -= .25                                                  # a letter among the figures of a price
    elif _UNIT_WORD.fullmatch(t):
        v += .5                                                   # (Tesseract is never sure of "/hr")
    elif _known(t):
        v += .25
    if re.search(r'[{}\[\]|~^\u00a7\u00a9\u00ae\u00ab\u00bb]', t):
        v -= .15
    return v


def _letterwise(texts):
    from collections import Counter
    n, m = Counter(len(t) for t in texts).most_common(1)[0]
    vs = [t for t in texts if len(t) == n]
    if m < 3:
        return ''
    out = ''
    for i in range(n):
        ch, k = Counter(v[i] for v in vs).most_common(1)[0]
        if k * 2 <= len(vs):
            return ''
        out += ch
    return out


def agree(readings):
    """→ (words, unsure): the words of the page as the readings agree on them; unsure: [(text, {text: weight}, x0, y0, x1, y1)] —
    places with a figure the readings do not agree on."""
    readings = [[w for w in r if w[4] != '|'] for r in readings]
    n = len(readings)
    if n == 1:
        return sorted(readings[0], key=lambda w: (w[1], w[0])), []
    flat = [(k, w) for k, r in enumerate(readings) for w in r]
    if not flat:
        return [], []
    hs = sorted(w[3] - w[1] for _, w in flat)
    typical = hs[len(hs) // 2] or 6.0
    # words of different readings at the same place belong together
    order = sorted(range(len(flat)), key=lambda i: flat[i][1][1])
    up = list(range(len(flat)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    open_ = []
    for i in order:
        k, w = flat[i]
        open_ = [j for j in open_ if flat[j][1][3] > w[1] - .2 * typical]
        for j in open_:
            q, v = flat[j]
            if q == k:
                continue
            dy = min(w[3], v[3]) - max(w[1], v[1])
            dx = min(w[2], v[2]) - max(w[0], v[0])
            if dy >= .5 * min(w[3] - w[1], v[3] - v[1]) and dx >= .35 * min(w[2] - w[0], v[2] - v[0]) and max(w[3] - w[1], v[3] - v[1]) <= 2.6 * min(w[3] - w[1], v[3] - v[1]) + 1:
                a, b = root(i), root(j)
                if a != b:
                    up[b] = a
        open_.append(i)
    groups = {}
    for i in range(len(flat)):
        groups.setdefault(root(i), []).append(flat[i])
    out, unsure, from_ = [], [], {}                                # from_: a word kept → the reading it stands in
    try:
        from quote_pages import _HR_LOOKS as hr
    except Exception:  # noqa: BLE001
        hr = ()
    for g in groups.values():
        by = {}
        for k, w in g:
            by.setdefault(k, []).append(w)
        said = []                                                 # (text, confidence, words)
        for k, ws in by.items():
            ws = _in_order(ws)
            t = _same(' '.join(w[4] for w in ws))
            if re.match(r'[/Ifl|!1tj(\[]\s?[A-Za-z]', t) and len(t) <= 9 and len(ws) == 1:          # "fhr", "Ihr", "/br": the same "/hr" to each other
                u = unit_spelling(t)
                if u.startswith('/') and u.lower() != t.lower():
                    t, ws = u, [ws[0][:4] + (u, ws[0][5])]
            if len(ws) == 1 and t.strip('\'"`. ') in hr and _after_price(readings[k], ws[0], typical):               # "or", "ite", "Ay": the "/hr" beside its price
                t, ws = '/hr', [ws[0][:4] + ('/hr', max(ws[0][5], 50.0))]
            m = re.fullmatch(r"['\"`,.]\s?([A-Za-z0-9]{2,5})", t) if len(ws) == 1 else None
            if m and _UNIT_WORD.fullmatch('/' + m.group(1)) and re.search('[A-Za-z]', m.group(1)):               # "'hr": of its stroke only the top was seen
                t, ws = '/' + m.group(1), [ws[0][:4] + ('/' + m.group(1), ws[0][5])]
            if t and not _MARKS.match(t):
                said.append((t, sum(w[5] * len(w[4]) for w in ws) / max(1, sum(len(w[4]) for w in ws)), ws, k))
        if not said:
            marks = [ws for ws in by.values() if len(ws) == 1 and re.fullmatch(r'[-–—:]', ws[0][4])]
            if len(marks) * 2 > n:                                # a dash in an empty cell, a colon apart from its label
                out.extend(marks[0])
            continue
        missing = n - len(said)
        tally = {}
        for t, c, ws, k in said:
            tally[t] = tally.get(t, 0.0) + _worth(t, c)
        # the same figures with and without their point: one form of it, the one with the point when it is well formed
        for t in list(tally):
            if t in tally and _AMOUNT.fullmatch(t):
                if t + '0' in tally:                                    # "638.200": the last digit read twice, the amount is the same
                    tally[t] += tally.pop(t + '0')
                for q in list(tally):
                    if q != t and re.fullmatch(r'(?:RM|MYR|USD|SGD)?[\d., ]+', q) and _digits(q) == _digits(t) and not _AMOUNT.fullmatch(q):
                        tally[t] += .6 * tally.pop(q)
        best = max(tally, key=lambda t: (tally[t], len(t)))
        total = sum(tally.values())
        mine = [x for x in said if x[0] == best]
        wide = lambda x: sum(w[2] - w[0] for w in x[2])
        top = sorted(mine, key=lambda x: (round(wide(x), 1), -x[1]))[(len(mine) - 1) // 2]          # not the widest box: a speck beside a word widens it
        top = (top[0], max(x[1] for x in mine), top[2], top[3])
        # nobody else saw it: a real word or a well-formed figure read clearly stays, a speck does not
        if missing and len(said) <= missing:
            letters = re.search(r'[A-Za-z]{3,}', best) or _NUMBER.fullmatch(best) and len(_digits(best)) >= 2
            if not (letters and top[1] >= (80 if len(said) * 2 < n else 62) or _known(best) and top[1] >= 50 or _AMOUNT.fullmatch(best) and top[1] >= 55):
                continue
        # specks: every reading makes something else of them
        most = sum(1 for x in said if x[0] == best)
        if most < 2 and n > 1 and len(said) > 1 and top[1] < 72 and not _known(best) and not unit_spelling(best) and not _AMOUNT.fullmatch(best) and not re.search(r'\d{2}|[A-Za-z]{5}', best):
            continue
        if re.fullmatch(r'[^\dA-Z]{1,3}|[A-Za-z]{1,2}|[^A-Za-z\d]+[A-Za-z]{0,2}', best) and not _known(best) and not unit_spelling(best) and sum(x[1] for x in said) / len(said) < 45 + 12 * missing and best.lower() not in ('no', 'to', 'x', 'bl', 'kg', 'mt', 'rm', 'by', 'of', 'at', 'in', 'or', 'if', 'on', 'pc', 'hr', '@', '%', '&'):
            continue
        text, words = best, top[2]
        if _same(' '.join(w[4] for w in words)) == best and ' '.join(w[4] for w in words) != best and (_NUMBER.fullmatch(best) or re.fullmatch(r'\([A-Z]{2,6}\)', best)):
            words = [(words[0][0], min(w[1] for w in words), words[-1][2], max(w[3] for w in words), best, top[1])]
        if len(tally) > 1 and tally[best] < .5 * total:
            v = _letterwise([t for t, _, _, _ in said])
            if v and v not in tally and (not re.search(r'\d', v) or _NUMBER.fullmatch(v) or not _NUMBER.fullmatch(best)):
                like = next((ws for t, _, ws, _ in said if len(t) == len(v) and [i for i, ch in enumerate(t) if ch == ' '] == [i for i, ch in enumerate(v) if ch == ' ']), None)
                if like and len(v.split(' ')) == len(like):
                    text, words = v, [w[:4] + (p, w[5]) for w, p in zip(like, v.split(' '))]
        out.extend(words)
        for w in words:
            from_[w] = top[3]
        if re.search(r'\d', text) or any(re.search(r'\d{2}', t) for t in tally):
            ref = re.fullmatch(r'[A-Z]{1,5}[-/]?[A-Z0-9/-]*\d{3,}[A-Z0-9/-]*', text)                  # a number with letters: these count as well
            plain = (lambda t: re.sub(r'[^A-Z0-9]', '', t.upper())) if ref else _digits
            other = [t for t in sorted(tally, key=lambda t: -tally[t]) if t != text and plain(t) != plain(text)]
            if other and tally.get(text, 0) < 2.2 * max(tally[t] for t in other):
                b = (min(w[0] for w in words), min(w[1] for w in words), max(w[2] for w in words), max(w[3] for w in words))
                unsure.append((text, {t: round(w, 2) for t, w in tally.items()}) + b)
    out.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    return _close_boxes(_once(out, typical, from_)), unsure


def _after_price(words, w, typical):
    """A word alone in the column after a price ("100.50     /hr") — not one of a sentence ("RM 100.00 or 5%")."""
    y = (w[1] + w[3]) / 2
    row = [v for v in words if v is not w and v[4] != '|' and abs((v[1] + v[3]) / 2 - y) < .5 * typical]
    left = [v for v in row if v[2] <= w[0] + .3 * typical and re.search(r'[A-Za-z0-9]', v[4])]
    if not left or not _AMOUNT.fullmatch(_same(max(left, key=lambda v: v[2])[4])):
        return False
    gap = w[0] - max(v[2] for v in left)
    right = min([v[0] for v in row if v[0] >= w[2] - .3 * typical] or [w[2] + 99])
    return 1.1 * typical <= gap <= 9 * typical and right - w[2] > 1.1 * typical


def _once(words, typical, from_=None):
    """One word for one place: what two groups of readings both kept ("SERVICES SERVICES") is the surer one of them. Two words that
    one and the same reading has are two words, though their boxes overlap ("Port Klang to …": the "to" was lost). from_: word → reading."""
    drop = set()
    for i, w in enumerate(words):
        for j in range(i + 1, len(words)):
            v = words[j]
            if (v[1] + v[3]) / 2 - (w[1] + w[3]) / 2 > .6 * typical:
                break
            dx = min(w[2], v[2]) - max(w[0], v[0])
            if dx > .5 * min(w[2] - w[0], v[2] - v[0]) and i not in drop and j not in drop and not (from_ and w[4] != v[4] and from_.get(w, -1) == from_.get(v, -2)):
                a, b = (len(w[4]) * max(20.0, w[5]), i), (len(v[4]) * max(20.0, v[5]), j)
                drop.add(min(a, b)[1])
    return [w for i, w in enumerate(words) if i not in drop]


def _close_boxes(words):
    """An amount whose box a speck made wider ends where the other amounts of its column end — else the unit beside it seems part of it."""
    am = [w for w in words if _AMOUNT.fullmatch(w[4])]
    if len(am) < 4:
        return words
    one = sorted((w[2] - w[0]) / len(w[4]) for w in am)[len(am) // 2]
    out = []
    for w in words:
        if _AMOUNT.fullmatch(w[4]) and w[2] - w[0] > 1.28 * one * len(w[4]):
            ends = sorted(v[2] for v in am if v is not w and w[0] + .75 * one * len(w[4]) <= v[2] <= w[2] - .5 * one)
            col = max(ends, key=lambda x: sum(1 for y in ends if abs(y - x) <= 2), default=None)
            if col is not None and sum(1 for y in ends if abs(y - col) <= 2) >= 2:
                w = (w[0], w[1], col, w[3], w[4], w[5])
        out.append(w)
    return out


def _in_order(ws):
    """The words of one reading at one place, line by line and left to right."""
    ws = sorted(ws, key=lambda w: w[0])
    if len(ws) < 2:
        return ws
    h = max(w[3] - w[1] for w in ws)
    ys = [(w[1] + w[3]) / 2 for w in ws]
    if max(ys) - min(ys) > .6 * h:
        ws.sort(key=lambda w: (round((w[1] + w[3]) / 2 / max(1.0, h)), w[0]))
    return ws


# ── a price whose decimal point was not seen ───────────────────────────────────────────────────────
def lost_points(lines):
    """[{'y', 'cells': [{'t', 'x0', 'x1'}]}]: "24050" in a column where every other amount is printed with its two decimals is 240.50
    (a printed 24 thousand would be 24,050.00 there). Returns how many were put right."""
    cells = [(ln, c) for ln in lines for c in ln['cells']]
    pointed = [c for _, c in cells if re.fullmatch(r'(?:(?:RM|MYR|USD|SGD)\s?)?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}', c['t'].strip())]
    n = 0
    for _, c in cells:
        t = c['t'].strip()
        m = re.fullmatch(r'((?:(?:RM|MYR|USD|SGD)\s?)?)(\d{1,3}(?:,\d{3})*|\d{3,7})', t)
        if not m or len(_digits(m.group(2))) < 3:
            continue
        col = [p for p in pointed if abs(p['x1'] - c['x1']) <= 5]
        plain = [q for _, q in cells if q is not c and abs(q['x1'] - c['x1']) <= 5 and re.fullmatch(r'(?:(?:RM|MYR|USD|SGD)\s?)?[\d,]{1,9}', q['t'].strip())]
        if len(col) >= 3 and len(plain) * 4 <= len(col) or len(col) >= 2 and not plain and not re.search(r',\d{3}$', m.group(2)):
            d = _digits(m.group(2))
            # 1D07: how wide it is printed tells a price without cents ("430") from one whose point was not seen ("4.30"): the point takes half
            # a figure's room
            one = sorted((p['x1'] - p['x0']) / (len(_digits(p['t'])) + .5 * len(re.findall(r'[.,]', p['t']))) for p in col if not re.match(r'[A-Z]', p['t'].strip()) and p['x1'] > p['x0'])
            if one and not m.group(1) and len(d) <= 4:
                w, room = one[len(one) // 2], c['x1'] - c['x0'] - .5 * m.group(2).count(',') * one[len(one) // 2]
                if room < (len(d) + .27) * w and room > (len(d) - .6) * w:
                    continue
            v = int(d[:-2])
            c['t'] = m.group(1) + (f'{v:,}' if any(',' in p['t'] for p in pointed) else str(v)) + '.' + d[-2:]
            n += 1
    return n


# ── the unit beside a price, misread ("/m3" as "Im3", "/cntr" as "fentr", "Per Shpt" as "Per Shot") ───────────────────────
_UNITS = ('container', 'cont', 'cntr', 'cbm', 'm3', 'w/m', 'bl', 'b/l', 'set', 'shipment', 'shpt', 'trip', 'day', 'hour', 'hr', 'unit', 'pc', 'pcs', 'kg', 'ton', 'lot', 'job', 'awb', 'hbl', 'ctr', '40hc', '20gp',
          'pallet', 'package', 'document', 'permit', 'entry', 'man', 'lorry')
_SPELL = {}


def unit_spelling(t):
    """The unit a misread cell stands for, or '' — only what a scan makes of it, one reading clearly the nearest."""
    raw = re.sub(r'\s+', ' ', str(t or '')).strip(' .,;:_~*\'"`|')
    if not 2 <= len(raw) <= 14 or re.fullmatch(r'[\d.,]+', raw):
        return ''
    if raw in _SPELL:
        return _SPELL[raw]
    low = raw.lower()
    best = []
    for u in _UNITS:
        for form in ('/' + u, 'per ' + u, u):
            if abs(len(form) - len(low)) <= 2:
                best.append((_cost(low, form), form))
    best.sort()
    hit = ''
    if best and best[0][0] <= max(.45, .17 * len(best[0][1])):
        # "pc" and "pcs", "trip" and "/trip" say the same unit; two different units as near as each other: not decided
        plain = lambda f: re.sub(r'^(?:/|per )', '', f)
        rival = next((c for c, f in best[1:] if plain(f).rstrip('s') != plain(best[0][1]).rstrip('s')), 9)
        if rival >= best[0][0] + .35:
            hit = best[0][1]
    if hit == low:
        hit = ''
    if hit and raw.upper() == raw and re.search('[A-Z]', raw):
        hit = hit.upper()
    elif hit.startswith('per '):
        hit = 'Per' + hit[3:]
    if len(_SPELL) > 5000:
        _SPELL.clear()
    _SPELL[raw] = hit
    return hit


_CLOSE = {frozenset(p) for p in ['/i', '/l', '/1', '/f', '/t', '/j', '/|', '/!', '/(', '/)', '/[', 'ce', 'co', 'eo', 'rn', 'rt', 'li', 'l1', 'i1', 'o0', 'hb', 'b8', 's5', 'gq', 'g9', 'pr', 'po', 'mn', 'uv', 'tf', 'yv', 'nh', 'ti',
                                 'tl', 'm8', 'dc', 'do', 'ae', 'ao', 'q0', '3s', '38', 'qo', 'qg', 'ah', 'bh']}


def _cost(a, b):
    prev = [j * .9 for j in range(len(b) + 1)]
    for i in range(1, len(a) + 1):
        cur = [i * .9]
        for j in range(1, len(b) + 1):
            x, y = a[i - 1], b[j - 1]
            sub = 0.0 if x == y else .35 if frozenset((x, y)) in _CLOSE else 1.0
            gap = .3 if y == ' ' or x == ' ' else .9
            cur.append(min(prev[j] + (.3 if x == ' ' else .9), cur[-1] + (.3 if y == ' ' else .9) if gap else 9, prev[j - 1] + sub))
        prev = cur
    return prev[-1]


def fix_units(lines):
    """The misread cells of a unit column put right: a cell just right of a price, or under a "Unit / Basis / Per" heading, that
    is no unit as it stands but looks like one. Only on a page where other cells of the same column are units."""
    import quote_text_read as Q
    price = re.compile(r'^(?:(?:RM|MYR|USD|SGD)\s?)?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}$')
    cells = [(ln, i, c) for ln in lines for i, c in enumerate(ln['cells'])]
    good = [c for _, _, c in cells if len(c['t']) <= 14 and re.search('[A-Za-z]', c['t']) and Q.unit_in(c['t']) and (re.match(r'(?:/|per\b)', c['t'], re.I) or re.fullmatch(Q.UNIT_ONLY, c['t'].strip(), re.I))]
    heads = [c for _, _, c in cells if re.fullmatch(r'(?:charge\s+)?(?:unit|uom|per|basis|unt|unit\s*/\s*basis)\W*', c['t'].strip(), re.I)]
    n = 0
    for ln, i, c in cells:
        t = c['t'].strip()
        if not 2 <= len(t) <= 14 or price.match(t) or any(c is g for g in good) or any(c is h for h in heads):
            continue
        beside = i > 0 and price.match(ln['cells'][i - 1]['t'].strip()) or i + 1 < len(ln['cells']) and re.match(r'^[\d.,]+$', ln['cells'][i + 1]['t'].strip())
        same = sum(1 for g in good if abs(g['x0'] - c['x0']) <= 5)
        under = any(abs(h['x0'] - c['x0']) <= 8 for h in heads)
        if same >= 1 and beside or under and (beside or same):
            u = unit_spelling(t)
            if u:
                c['t'] = u
                n += 1
    return n
