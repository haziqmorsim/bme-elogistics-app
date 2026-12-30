"""BoilerMech 1D07 · price tables that are not one fee and one price a row, put into that shape before they are read.

    From           To            3 ton     10 ton    40ft trailer        Item            Units  Days  Rate/Day   Amount
    Example Works  Example Mill  450.00    980.00    1,850.00            Mobile crane    1      3     1,800.00   5,400.00

    ORIGIN CHARGES         DESTINATION CHARGES                           Description     USD       MYR
    THC          550.00    D/O fee      180.00                           Ocean freight   780.00
                                                                         THC                       550.00
unfold(rows) gives the same rows with
  · a price for every lorry, destination or weight break on a row of its own ("Example Works → Example Mill — 10 ton | 980.00")
  · two tables standing side by side one under the other
  · units × days as the quantity, a price under "USD" said as USD
and leaves every other row alone. A table is only touched when its heading says what it is and its rows fit under it."""
import re

_F = re.I
NUM = r'\d{1,3}(?:,\d{3})+(?:\.\d{1,4})?|\d+(?:\.\d{1,4})?'
_PRICE = re.compile(r'^\W*(?:(?:RM|MYR|USD|US\$|SGD|S\$|EUR)\s*)?(?P<n>' + NUM + r')(?:/-)?\W*$', _F)
_CURS = {'RM': 'RM', 'MYR': 'RM', 'USD': 'USD', 'US$': 'USD', 'SGD': 'SGD', 'S$': 'SGD', 'EUR': 'EUR', 'CNY': 'CNY', 'RMB': 'CNY', 'THB': 'THB', 'IDR': 'IDR'}
_LORRY = re.compile(r"^\W*(?:rate\s+)?(?:(?:lorry|lori|truck|trailer)\s*)?\d{1,2}(?:\.\d)?\s*-?\s*(?:t|tons?|tonnes?|tonners?|tan|mt|wheelers?)\b[\w\s'/()-]{0,24}$|^\W*(?:(?:20|40|45)\s*(?:'|ft|feet|footer|-?\s*foot(?:er)?)?\s*)?(?:side\s*-?\s*loader|low\s*-?\s*(?:loader|bed)|flat\s*-?\s*bed|curtain\s*-?\s*sider|trailer|box\s+van|van|pick\s*-?\s*up|lorry\s+crane|crane\s+lorry|hiab|prime\s+mover)s?(?:\s*\([^()]*\))?\W*$", _F)
_BOX = re.compile(r"^\W*(?:rate\s+)?(?:\(?(?:rm|myr|usd|sgd|us\$)\)?\s*(?:/|per\b)?\s*)?(?:1\s*x\s*)?(?:20|40|45)\s*(?:'|ft|feet|footer)?\s*(?:gp|dc|dv|hc|hq|ot|fr|rf|std)?(?:\s*(?:container|cntr))?\s*(?:/?\s*\(?(?:rm|myr|usd|sgd)\)?)?\W*$", _F)
_BREAK = re.compile(r"^\W*(?:(?:min(?:imum)?\.?|above|below|over|under|up\s+to|up\s*to|more\s+than|less\s+than|<|>|≥|≤|\+|-)\s*)?\d[\d,.]*\s*(?:kgs?|cbm|m3|tons?|t|mt|pallets?|trips?|cartons?|pcs|units?)?\s*(?:(?:-|–|to|~)\s*\d[\d,.]*\s*)?(?:kgs?|cbm|m3|tons?|t|mt|k|pallets?|trips?|cartons?|pcs|units?)\s*(?:&|and)?\s*(?:above|below|up|\+)?\W*$|^\W*[+-]\s*\d{2,5}\s*k?(?:gs?)?\W*$", _F)
_PLACE = re.compile(r'^\W*(?:from|origin|pick[\s-]*up(?:\s+(?:point|location))?|collection|pol|port\s+of\s+loading|loading\s+(?:point|port)|dari)\W*$', _F)
_PLACE2 = re.compile(r'^\W*(?:to|destination|deliver(?:y|ed)?(?:\s+(?:to|point|location|place))?|drop(?:[\s-]*off)?(?:\s+point)?|pod|port\s+of\s+discharge|discharge\s+port|unloading\s+point|ke|route|lane|locations?|laluan|areas?|site|zone|region|state|city|town|(?:delivery|drop|service|coverage)\s+(?:area|zone|region|location)s?|(?:area|zone|region)\s*(?:/|of)\s*\w+)\W*$', _F)
_DESC = re.compile(r'^\W*(?:(?:charges?|service|item|job|work|cost|goods)\s+(?:descriptions?|details?|items?)|types?\s+of\s+(?:charges?|services?|works?)|descriptions?|particulars?|charges?|items?|services?|fees?|details?|perkara|butiran|scope|cost\s+items?)(?:\s+of\s+(?:charges|services|works?))?\W*$', _F)
_NO = re.compile(r'^\W*(?:no\.?|item|s/?n|bil\.?|#)\W*$', _F)
_UNIT = re.compile(r'^\W*(?:unit|uom|basis|per|remarks?|notes?|transit(?:\s+time)?|lead\s*time|delivery\s+time|t\s?[/il1|]\s?t|currency|validity|frequency|carriers?|liners?|shipping\s+line|sailings?(?:\s+days?)?|free\s*time|et[da])\W*$', _F)
_COUNT = re.compile(r"^\W*(?:qty|quantity|no\.?\s+of\s+(?:units?|sets?|pax|workers?|men|persons?|trips?|cranes?|lorr(?:y|ies))|units?|sets?|pax|nos\.?|men|manpower)\W*$", _F)
_DAYS = re.compile(r'^\W*(?:no\.?\s+of\s+)?(?P<u>days?|hours?|hrs?|nights?|shifts?|weeks?|months?|hari|jam)\W*$|^\W*duration(?:\s*\((?P<u2>days?|hours?|hrs?)\))?\W*$', _F)
_TOTAL = re.compile(r'^\W*(?:sub[\s-]*total|grand\s+total|total|jumlah|sst|service\s+tax|gst|nett?\b)', _F)
_OUT = {'day': 'per day', 'hour': 'per hour', 'hr': 'per hour', 'night': 'per night', 'shift': 'per shift', 'week': 'per week', 'month': 'per month', 'hari': 'per day', 'jam': 'per hour'}


def _is_price(t):
    m = _PRICE.match(t)
    return bool(m) and not re.fullmatch(r"\W*(?:19|20)\d{2}\W*|\W*(?:20|40|45)\s*['\u2019\u2032]\W*", t)          # (1D24: "40'" heads a column, it is no price)


def _mid(c):
    return (c['x0'] + c['x1']) / 2


def _under(c, heads):
    """The index of the heading a cell stands under: the one it overlaps, else the nearest."""
    over = [(min(c['x1'], h['x1']) - max(c['x0'], h['x0']), -i) for i, h in enumerate(heads)]
    best = max(over)
    if best[0] > 0:
        return -best[1]
    return min(range(len(heads)), key=lambda i: min(abs(_mid(c) - _mid(heads[i])), abs(c['x0'] - heads[i]['x0']), abs(c['x1'] - heads[i]['x1'])))


def _column_of(rows, i, heads):
    """A function: the index of the heading a cell of the table under rows[i] belongs to. A sheet sets its headings to the left and
    its figures to the right of the same column, so a figure can stand nearer to the next heading: the way that fits all the
    figures is taken — between the left edges of the headings, between their right edges, or the nearest."""
    figs, last = [], rows[i]
    for r in _table(rows, i):
        if r.y - last.y > 40 or _TOTAL.match(r.text):
            break
        figs += [c for c in r.cells if _is_price(c['t'])]
        last = r
    hs = sorted(range(len(heads)), key=lambda k: heads[k]['x0'])

    def left(c):
        k = [h for h in hs if heads[h]['x0'] - 4 <= c['x0']]
        if not k:
            return None
        n = hs[len(k)] if len(k) < len(hs) else None
        return k[-1] if n is None or c['x1'] <= heads[n]['x0'] + 4 else None

    def right(c):
        k = [h for h in hs if heads[h]['x1'] + 4 >= c['x1']]
        if not k:
            return None
        p = hs[len(hs) - len(k) - 1] if len(k) < len(hs) else None
        return k[0] if p is None or c['x0'] >= heads[p]['x1'] - 4 else None
    for way in (left, right):
        at = [way(c) for c in figs]
        if figs and None not in at and any(min(c['x1'], heads[k]['x1']) - max(c['x0'], heads[k]['x0']) <= 0 for c, k in zip(figs, at)):
            return lambda c, way=way: way(c) if _is_price(c['t']) else _under(c, heads)
    return lambda c: _under(c, heads)


def _new(r, cells):
    """A row like r with other cells (its place on the page kept)."""
    q = object.__new__(type(r))
    for k in type(r).__slots__:
        setattr(q, k, getattr(r, k))
    q.cells = sorted((dict(c) for c in cells if str(c['t']).strip()), key=lambda c: c['x0'])
    q.text = ' '.join(c['t'] for c in q.cells)
    return q


def _table(rows, i, most=60):
    """The rows under a heading at i: until a wide gap with words after it, another page, a total."""
    out = []
    for j in range(i + 1, min(len(rows), i + 1 + most)):
        r = rows[j]
        if r.page != rows[i].page or r.src != rows[i].src:
            break
        out.append(r)
    return out


# ── a price for every lorry / destination / weight break ────────────────────────────────────────────────────────────
_AIR = re.compile(r'^[^\w+<>≥≤-]*(?P<s>[-+<>≥≤]|above|over|below|under|up\s+to|min(?:imum)?\.?)?\s*(?P<n>\d{2,4})\s*(?:k|kgs?)?\s*(?P<e>\+|&\s*(?:above|up)|(?:-|–|to)\s*\d{2,4}\s*(?:k|kgs?)?)?\W*$', _F)
_MIN = re.compile(r'^\W*(?:m|min(?:imum)?\.?(?:\s+(?:charges?|rate|amount))?)\W*(?:\((?:rm|myr|usd)\)\W*)?$', _F)


def _air_head(cells):
    """1D33 · an air tariff ("Air Freight | Min | -45 | +45 | +100 | +300", "Destination | M | N | 45 | 100 | 300"): (names, prices, others,
    the minimum's column) — each price column named with its weight ("+45kg") — or None. Every fee of such a table was lost."""
    if len(cells) < 4 or re.match(r'^\W*(?:\d|[mn]\W*$|min)', cells[0]['t'], _F):
        return None
    names, prices, others, least, ns = [cells[0]], [], [], None, []
    for c in cells[1:]:
        t = c['t'].strip()
        m = _AIR.match(t)
        if _MIN.match(t) and least is None:
            least = c
        elif re.match(r'^\W*(?:n|normal)\W*$', t, _F):
            prices.append(dict(c, t='-45kg'))
        elif m and (len(t) <= 9 or re.search(r'kg', t, _F)):
            low = m.group('s') and re.match(r'-|<|≤|below|under|up', m.group('s'), _F)
            ns.append(int(m.group('n')))
            prices.append(dict(c, t=('-' if low else '+') + m.group('n') + 'kg' if not re.match(r'(?:-|–|to)', m.group('e') or '', _F) else re.sub(r'\s*(?:k|kgs?)?\W*$', 'kg', t, flags=_F)))
        elif _UNIT.match(t) or _NO.match(t):
            others.append(c)
        elif not prices and least is None and (_PLACE.match(t) or _PLACE2.match(t) or _DESC.match(t)):
            names.append(c)
        else:
            return None
    if len(ns) < 2 or ns != sorted(ns) or not (45 in ns or 100 in ns or any(re.match(r'^\W*[-+<>≥≤]', c['t']) for c in cells[1:])):
        return None
    return names, prices, others, least


def _matrix_head(cells):
    """(the columns that name the row, the columns of prices, the others) of a heading, or None."""
    names, prices, others = [], [], []
    for c in cells:
        t = c['t'].strip()
        if _PLACE.match(t) or _PLACE2.match(t) or _DESC.match(t):
            if prices:
                return None
            names.append(c)
        elif _LORRY.match(t) or _BOX.match(t) or _BREAK.match(t):
            prices.append(c)
        elif _NO.match(t) or _UNIT.match(t):
            others.append(c)
        else:
            return None
    if not names or len(prices) < 2:
        return None
    return names, prices, others


def _parted(cells):
    """Two headings that came as one cell because they stand close ("10 ton lorry 40ft trailer") are two again."""
    out = []

    def ok(t):
        return _LORRY.match(t) or _BOX.match(t) or _BREAK.match(t)
    for c in cells:
        w = c['t'].split()
        cuts = [n for n in range(1, len(w)) if ok(' '.join(w[:n])) and ok(' '.join(w[n:])) and re.match(r'\W*(?:\d|low|side|flat|curtain|box|above|below|over|trailer|prime|van)', w[n], _F)]
        if cuts and len(re.findall(r'\d+', c['t'])) >= 2:
            n = next((k for k in cuts if re.match(r'\W*\d', w[k])), cuts[-1])
            x = c['x0'] + (c['x1'] - c['x0']) * (len(' '.join(w[:n])) + .5) / len(c['t'])
            out += _parted([dict(c, t=' '.join(w[:n]), x1=x - 1)]) + [dict(c, t=' '.join(w[n:]), x0=x + 1)]
        else:
            out.append(c)
    return out


_GLUED = re.compile(r'^\s*(?P<n>(?:(?:RM|MYR|USD|US\$|SGD|EUR)\s*)?(?:' + NUM + r'))\s+(?P<w>(?:/?\s*[A-Za-z]|\d)[^\s].{0,30}|\d.{0,30})\s*$', _F)


def _unglue(rows, i):
    """A price set to the right and the unit beside it, so close that they are one cell ("21.00 Set" under Rate | Basis): two cells again."""
    heads = rows[i].cells
    if len(heads) > 2 and _NO.match(heads[0]['t']):
        for r in _table(rows, i):                                 # "1 (normal working hours)" across No | Description
            c = r.cells[0] if r.cells else None
            m = re.match(r'^(\d{1,3}[.)]?)\s+(\S.*)$', c['t']) or r.ocr and re.match(r'^(\d{1,2})((?:as|to|for|from|by|the|cargo|normal)\s.*|[A-Z][a-z]{2}.*)$', c['t']) if c else None
            if m and c['x0'] < heads[1]['x0'] - 1 < c['x1'] and not re.match(r'(?:x|units?|nos?|sets?|tons?|ft|feet)\b', m.group(2), _F):
                r.cells[0:1] = [dict(c, t=m.group(1), x1=heads[1]['x0'] - 2), dict(c, t=m.group(2), x0=heads[1]['x0'])]
    price = [bool(re.search(r'rate|price|amount|harga|\b(?:rm|myr|usd|sgd)\b|charge|cost|qty|quantity|kadar', c['t'], _F) or _BOX.match(c['t']) or _LORRY.match(c['t']) or _BREAK.match(c['t'])) for c in heads]
    for r in _table(rows, i):
        k = 0
        while k < len(r.cells):
            c = r.cells[k]
            m = _GLUED.match(c['t'])
            h = next((n for n in range(1, len(heads)) if m and price[n - 1] and c['x0'] < heads[n]['x0'] < c['x1'] + 2 and (c['x0'] >= heads[n - 1]['x0'] - 25)), None)
            if h is not None and not any(q is not c and q['x0'] < c['x0'] and _mid(q) > heads[h - 1]['x0'] and _is_price(q['t']) for q in r.cells):
                x = c['x0'] + (c['x1'] - c['x0']) * (len(m.group('n')) + .5) / len(c['t'])
                r.cells[k:k + 1] = [dict(c, t=m.group('n').strip(), x1=min(x, heads[h]['x0']) - 1),
                                    dict(c, t=m.group('w').strip(), x0=max(x, heads[h]['x0']) + 1, x1=max(c['x1'], heads[h]['x0'] + 5))]
            k += 1


def _two_lines(rows, i):
    """A heading on two lines — "Description | Rate (RM)" over "20'GP | 40'GP | 40'HC | Unit" — as one row, or None."""
    if i + 1 >= len(rows):
        return None
    a, b = rows[i], rows[i + 1]
    if a.page != b.page or not 0 < b.y - a.y <= (28 if all(_BOX.match(c['t']) for c in b.cells) else 18) or len(b.cells) < 2 or len(a.cells) < 2:
        return None
    price = [c for c in b.cells if _LORRY.match(c['t']) or _BOX.match(c['t']) or _BREAK.match(c['t'])]
    if len(price) < 2 or not all(c in price or _UNIT.match(c['t']) or _PLACE.match(c['t']) or _PLACE2.match(c['t']) for c in b.cells):
        return None
    left = [c for c in a.cells if _DESC.match(c['t']) or _PLACE.match(c['t']) or _PLACE2.match(c['t']) or _NO.match(c['t'])]
    over = [c for c in a.cells if c not in left and re.search(r'\b(?:rate|price|amount|charges?|container|size|lorry|truck|type|rm|myr|usd|cost|tariff|weight|volume)\b', c['t'], _F)]
    rest = [c for c in a.cells if c not in left and c not in over]
    if not left or not over or any(not _UNIT.match(c['t']) for c in rest) or max(c['x1'] for c in left if not _NO.match(c['t'])) > min(c['x0'] for c in price) + 6:
        return None
    m = re.search(r'\b(RM|MYR|USD|SGD|EUR)\b', ' '.join(c['t'] for c in over), _F)
    return _new(a, left + rest + [dict(c, t=c['t'] + (' (%s)' % m.group(1).upper() if m and c in price and '(' not in c['t'] else '')) for c in b.cells])


def _kind(prices):
    ts = [c['t'].strip() for c in prices]
    return 'break' if all(_BREAK.match(t) and not _LORRY.match(t) and not _BOX.match(t) for t in ts) else 'box' if all(_BOX.match(t) for t in ts) else 'lorry'


def _join_row(names, by):
    """"Example Works" under From, "Example Mill" under To → "Example Works → Example Mill"."""
    a = next((by.get(i, '') for i, c in enumerate(names) if _PLACE.match(c['t'].strip())), '')
    b = next((by.get(i, '') for i, c in enumerate(names) if _PLACE2.match(c['t'].strip())), '')
    d = next((by.get(i, '') for i, c in enumerate(names) if _DESC.match(c['t'].strip())), '')
    way = '%s → %s' % (a, b) if a and b else a or b
    return ' — '.join(x for x in (d, way) if x)


def _unfold_matrix(rows, i, top=None):
    """rows[i] is the heading ("From | To | 3 ton | 10 ton"): (the new rows, how many old ones they stand for) or None."""
    cells = _parted(rows[i].cells)
    air = _air_head(rows[i].cells)
    got = air[:3] if air else _matrix_head(cells)
    if not got:
        return None
    names, prices, others = got
    least = air[3] if air else None                          # 1D33: the least that is charged ("Min | -45kg | +45kg")
    kind = 'break' if air else _kind(prices)
    places = any(_PLACE.match(c['t'].strip()) or _PLACE2.match(c['t'].strip()) for c in names)
    if kind == 'box' and not places:
        return None                                          # "20'GP | 40'HC" beside a description: read by its columns already
    said = ' '.join(c['t'] for r in ([rows[i - 1]] if i else []) + [rows[i]] for c in r.cells)
    cur = next((_CURS[m.upper()] for m in re.findall(r'\b(RM|MYR|USD|SGD|EUR)\b', said, _F)), '')
    per = 'per trip' if kind == 'lorry' else 'per container' if kind == 'box' else ''
    if kind == 'break':
        u = re.search(r'\b(cbm|m3|tons?|mt)\b|kgs?\b', ' '.join(c['t'] for c in prices) + ' ' + said, _F)
        per = 'per ' + ('cbm' if u and re.match(r'cbm|m3', u.group(0), _F) else 'ton' if u and re.match(r't|mt', u.group(0), _F) else 'kg')
    heads = names + prices + others + ([least] if least else [])
    order = sorted(range(len(heads)), key=lambda k: _mid(heads[k]))
    line = [heads[k] for k in order]
    col = _column_of(rows, i, line)
    out, used, last, n_rows = [], 0, None, 0
    rows_by, made, made_z = {}, 0, []
    for r in _table(rows, i):
        if r.y - (last.y if last else rows[i].y) > 40 or _TOTAL.match(r.text):
            break
        by, vals, extra, bad, mn = {}, {}, {}, False, ''
        for c in r.cells:
            h = line[col(c)]
            t = c['t'].strip()
            if any(h is x for x in prices):
                if _is_price(t) or re.fullmatch(r'\W*(?:-+|–|n\s*/?\s*a|nil|tba|tbc|poa|on\s+request)\W*', t, _F):
                    vals[next(k for k, x in enumerate(prices) if x is h)] = t
                else:
                    bad = True
            elif h is least:
                mn = t if _is_price(t) else ''
            elif any(h is x for x in names):
                k = next(k for k, x in enumerate(names) if x is h)
                by[k] = (by.get(k, '') + ' ' + t).strip()
            else:
                extra[h['t']] = t
        if bad or not vals:
            if n_rows and not vals and not bad and len(r.cells) <= len(names) and r.y - last.y < 16 and by and all(k in rows_by for k in by) \
                    and not re.search(r'^\W*(?:[A-Z]|\d{1,2}|[IVX]{1,4})[.)]\s|\b(?:charges?|freight|rates?|costs?|surcharges?)\b|\b(?:fees?|rm|myr|usd|sgd)\b|\bregards\b|^\W*(?:dear|best|thanks?|valid\w*|note|remarks?)\b', r.text, _F):      # 1D24: "B) Local charges" is the next table's name
                for k, t in by.items():                      # the rest of a place that did not fit its cell
                    rows_by[k] += ' ' + t
                for q, z in zip(out[-made:], made_z):
                    q.cells[0]['t'] = (_join_row(names, rows_by) or name + ' ' + r.text) + z
                    q.text = ' '.join(c['t'] for c in q.cells)
                used, last = used + 1, r
                continue
            break
        name = _join_row(names, by) if not air or any(_PLACE.match(c['t'].strip()) or _PLACE2.match(c['t'].strip()) for c in names) else by.get(0, '')
        if air and re.fullmatch(r'\W*(?:(?:unit\s+)?(?:rates?|price)\b)?\W*(?:rm|myr|usd|sgd)?\W*(?:(?:per\b|/)\W*kgs?)?\W*', name, _F):
            name = names[0]['t'].strip() if re.search(r'freight|\bair\b|cargo', names[0]['t'], _F) else 'Air freight'      # 1D52: "Air freight | Min | +45kg" over "Rate RM/kg | 150 | 5.20"
        if air and name and not re.search(r'freight|\bair\b|rate|charge|surcharge|cargo', name, _F):
            name = 'Air freight ' + ('' if re.search(r'\bto\b|→|[A-Z]{3}\s*[-–/]\s*[A-Z]{3}', name) else 'to ') + name      # a tariff names the place only
        if not name:
            if not last or len(names) < 1:
                break
            name = _join_row(names, rows_by)
        else:
            if len(names) > 1 and n_rows and 0 not in by:
                by[0] = rows_by.get(0, '')                   # "Example Works" printed once for the rows under it
                name = _join_row(names, by)
            rows_by = by
        unit = next((extra[c['t']] for c in others if re.match(r'\W*(?:unit|uom|basis|per)\b', c['t'], _F) and c['t'] in extra), '') or per
        note = '; '.join('%s %s' % (c['t'].strip(' :'), extra[c['t']]) if re.match(r'\W*transit', c['t'], _F) else extra[c['t']] for c in others if c['t'] in extra and not _NO.match(c['t'].strip()) and not re.match(r'\W*(?:unit|uom|basis|per)\b', c['t'], _F))
        made, made_z = 0, []
        for k in sorted(vals):
            if not _is_price(vals[k]):
                continue
            z = ' — ' + re.sub(r'\s*\(?\b(?:RM|MYR|USD|SGD)\b\)?\s*(?:/|per\b)?\s*|^\W*rate\s+', '', prices[k]['t'].strip(), flags=_F).strip(' :/')
            v = vals[k] if re.search(r'[A-Z]', vals[k], _F) or not cur or cur == 'RM' else '%s %s' % (cur, vals[k])
            q = _new(r, [{'t': name + z, 'x0': 0, 'x1': 200}, {'t': v, 'x0': 260, 'x1': 300}, {'t': unit, 'x0': 320, 'x1': 380}, {'t': note, 'x0': 400, 'x1': 500}] + ([{'t': mn, 'x0': 520, 'x1': 560}] if mn else []))
            q.y = r.y + k * .01
            out.append(q)
            made += 1
            made_z.append(z)
        used, last, n_rows = used + 1, r, n_rows + 1
    if not n_rows:
        return None
    # one lorry is used, not all of them: the first price counts, the others are alternatives; so are other places, unless one trip
    # goes on where the other ends (works → port, port → mill)
    trips = list(dict.fromkeys(q.cells[0]['t'].rsplit(' — ', 1)[0] for q in out))
    ends = [t.rsplit(' — ', 1)[-1].split(' → ') for t in trips]
    on = [True] + [not places or len(b) == 2 and len(a) == 2 and a[1].lower() == b[0].lower() for a, b in zip(ends, ends[1:])]
    if places and not all(on):
        on = [True] + [False] * (len(on) - 1)
    seen = set()
    for q in out:
        t = q.cells[0]['t'].rsplit(' — ', 1)[0]
        q.alt = t in seen or not on[trips.index(t)]
        seen.add(t)
    head = _new(rows[i], [{'t': 'Description', 'x0': 0, 'x1': 200}, {'t': 'Rate (%s)' % cur if cur == 'RM' else 'Rate', 'x0': 260, 'x1': 300}, {'t': 'Unit', 'x0': 320, 'x1': 380}, {'t': 'Remarks', 'x0': 400, 'x1': 500}] + ([{'t': 'Min', 'x0': 520, 'x1': 560}] if least else []))
    return [head] + out, used + 1


# ── a column for every charge ("Crane | Rate per day | Overtime per hour | Mobilisation"), or for every option ───────────
_THING = re.compile(r"^\W*(?:(?:crane|lorry|truck|vehicle|trailer|equipment|container|machine(?:ry)?|forklift|barge|vessel)?\s*(?:capacity|size|type|model|tonnage)?|(?:type|size)\s+of\s+\w+|equipment|container|vehicles?|cranes?|lorr(?:y|ies)|item|descriptions?|jenis(?:\s+\w+)?)\W*(?:\([^()]*\))?\W*$", _F)
_CHARGE = re.compile(r"\b(?:freight|thc|terminal|haulage|charges?|fees?|surcharge|overtime|o\.?t\.?|mob(?:ili[sz]ation)?|demob\w*|waiting|standby|lashing|transport|deliver\w*|collection|loading|unloading|customs?|clearance|document\w*|b/?l|d/?o|edi|seal|permit|escort|toll|trucking|handling|per\s+(?:day|hour|trip|week|month|shift)|/\s*(?:day|hour|hr|trip|week|month)|daily|hourly|weekly|monthly|normal\s+hours?|sundays?|weekends?|public\s+holidays?|first\s+\d+|1st\s+\d+)\b", _F)
_PLAIN_HEAD = re.compile(r'^\W*(?:unit\s+)?(?:rates?|price|amount|total|jumlah|harga|cost|qty|quantity|tax|sst|min(?:imum)?)(?:\s+charges?)?\W*(?:\((?:rm|myr|usd)\))?\W*$|^\W*(?:amount|total)\b|^\W*(?:ex\.?\s*rate|roe)\W*$', _F)


def _unfold_charges(rows, i):
    """Rows of cranes or container sizes, a column for each charge: one fee a row."""
    heads = rows[i].cells
    if len(heads) < 3 or not _THING.match(heads[0]['t']) or re.fullmatch(r'\W*(?:no\.?|#)?\W*', heads[0]['t']):
        return None
    priced = [k for k, c in enumerate(heads) if k and _CHARGE.search(c['t']) and not _PLAIN_HEAD.match(c['t'])]
    if len(priced) < 2 or any(k not in priced and not _UNIT.match(c['t']) and not re.search(r'dimension|size|capacity|length|weight|boom|remark', c['t'], _F) for k, c in enumerate(heads) if k):
        return None
    col = _column_of(rows, i, heads)
    out, used, last, first = [], 1, rows[i], {}
    for r in _table(rows, i):
        if r.y - last.y > 40 or _TOTAL.match(r.text):
            break
        at = {}
        for c in r.cells:
            at.setdefault(col(c), []).append(c['t'])
        name = ' '.join(at.get(0, []))
        got = [(k, ' '.join(at[k])) for k in priced if k in at and _is_price(' '.join(at[k]))]
        if not name or not got:
            break
        for k, v in got:
            h = re.sub(r'\s*\((?:RM|MYR|USD)\)', '', heads[k]['t'], flags=_F).strip(' :')
            u = re.search(r'(?:\bper\s+|/\s*)(day|hour|hr|trip|week|month|shift|container|set)\b', h, _F)
            q = _new(r, [{'t': '%s — %s' % (name, h), 'x0': 0, 'x1': 200}, {'t': v, 'x0': 260, 'x1': 300}, {'t': 'per ' + u.group(1) if u else '', 'x0': 320, 'x1': 380}])
            q.y, q.alt = r.y + k * .01, bool(first) and k in first
            out.append(q)
        for k, _ in got:
            first[k] = 1
        used, last = used + 1, r
    if len({q.y // 1 for q in out}) < 1 or not out:
        return None
    return [_new(rows[i], [{'t': 'Description', 'x0': 0, 'x1': 200}, {'t': 'Rate (RM)' if not re.search(r'\bUSD\b', rows[i].text) else 'Rate', 'x0': 260, 'x1': 300}, {'t': 'Unit', 'x0': 320, 'x1': 380}])] + out, used


_LEAD = re.compile(r"^\W*(?:lane|routes?|trade|from|to|origin|destination|pol|pod|port(?:\s+of\s+\w+)?|carriers?|liners?|shipping\s+line|(?:container|cntr|equipment)(?:\s+(?:size|type))?|size|type|qty|quantity|no\.?|valid\w*|transit\s*(?:time)?)\W*$", _F)


def _unfold_lane(rows, i):
    """1D43 · the fees side by side over one line of prices, as an e-mail often has them ("Route | Ocean freight | THC | B/L fee | Haulage" over
    "Port Klang - Example Port | 1,250.00 | 450.00 | 180.00 | 900.00"): one fee a row. A second route or size is an alternative."""
    heads = rows[i].cells
    if len(heads) < 3:
        return None
    import quote_prose
    fee = lambda t: bool(_CHARGE.search(t) or quote_prose.SERVICE.search(t) or re.search(r'\bvgm\b|submission|declaration', t, _F))      # noqa: E731
    named = [k for k, c in enumerate(heads) if re.search(r'[A-Za-z]{2}', c['t']) and not _LEAD.match(c['t']) and not _PLAIN_HEAD.match(c['t']) and not _DESC.match(c['t']) and not re.search(r'\d[\d,]*\.\d{2}', c['t'])]
    if sum(1 for k in named if fee(heads[k]['t'])) < .7 * len(named):
        return None
    lead = [k for k in range(len(heads)) if k not in named]
    if len(named) < (3 if lead else 4) or any(not (_LEAD.match(heads[k]['t']) or _PLAIN_HEAD.match(heads[k]['t'])) for k in lead):
        return None
    col = _column_of(rows, i, heads)
    out, used, last = [], 1, rows[i]
    for r in _table(rows, i):
        if r.y - last.y > 40 or _TOTAL.match(r.text):
            break
        at = {}
        for c in r.cells:
            at.setdefault(col(c), []).append(c['t'])
        got = [(k, ' '.join(at[k])) for k in named if k in at]
        if sum(1 for _k, v in got if _is_price(v)) < max(2, .6 * len(got)):
            break
        size = next((' '.join(at[k]) for k in lead if k in at and _BOX.match(' '.join(at[k]))), '')
        lane = ' '.join(' '.join(at[k]) for k in lead if k in at and re.match(r'\W*(?:lane|routes?|trade|from|to|origin|destination|pol|pod|port)', heads[k]['t'], _F))
        for k, v in got:
            h = re.sub(r'\s*\((?:RM|MYR|USD|SGD)\)', '', heads[k]['t'], flags=_F).strip(' :')
            u = re.search(r'(?:\bper\s+|/\s*)([A-Za-z][A-Za-z/]{1,12})\W*$', h, _F)
            cur = re.search(r'\((RM|MYR|USD|SGD)\)', heads[k]['t'], _F)
            name = (h[:u.start()].strip(' /(') if u else h) + (' (%s)' % size.strip() if size else ' (%s)' % lane if used > 1 and lane else '')
            q = _new(r, [{'t': name, 'x0': 0, 'x1': 200}, {'t': (cur.group(1) + ' ' if cur and _is_price(v) and not re.search(r'[A-Za-z$]', v) else '') + v, 'x0': 260, 'x1': 300}] + ([{'t': 'per ' + u.group(1), 'x0': 320, 'x1': 380}] if u else []))
            q.y, q.alt = r.y + k * .01, used > 1
            out.append(q)
        used, last = used + 1, r
    if not out:
        return None
    return [_new(rows[i], [{'t': 'Description', 'x0': 0, 'x1': 200}, {'t': 'Rate' if re.search(r'\bUSD\b', rows[i].text + ' '.join(q.text for q in out)) else 'Rate (RM)', 'x0': 260, 'x1': 300}, {'t': 'Unit', 'x0': 320, 'x1': 380}])] + out, used


_OPTION = re.compile(r'^\W*(?:(?:option|opsyen|alternative|proposal|plan|package)\s*(?:[A-H]|\d|[IVX]{1,3})\b.{0,30}|(?:by|via)\s+(?:sea|air|road|land|rail|barge|trailer|lorry|vessel|truck)\b.{0,20}'
                     r'|(?:oocl|cosco|msc|maersk|mcc|cma(?:\s*-?\s*cgm)?|cnc|evergreen|emc|one|hapag(?:\s*-?\s*lloyd)?|hmm|yang\s*ming|yml|pil|wan\s*hai|whl|zim|sitc|rcl|ts\s*lines?|kmtc|sinokor|heung\s*-?\s*a|samudera|inter\s*-?\s*asia|gold\s+star|namsung|mtt|shin\s+yang|harbour\s*-?\s*link)(?:\s+lines?)?\W*)$', _F)      # 1D52: a column for each shipping line


def _one_of(rows, i):
    """"Type of vehicle | Capacity | Rate per trip": one lorry is used — the first counts, the others are alternatives."""
    heads = rows[i].cells
    if not re.match(r'^\W*(?:(?:type|size)\s+of\s+(?:vehicles?|lorr(?:y|ies)|trucks?|cranes?|trailers?)|(?:vehicle|lorry|truck|crane|trailer)s?(?:\s+(?:type|size|capacity|tonnage))?|jenis\s+(?:lori|kenderaan))\W*(?:\([^()]*\))?\W*$', heads[0]['t'], _F) \
            or any(_COUNT.match(c['t']) or _DAYS.match(c['t']) for c in heads) or not any(re.search(r'rate|price|harga|charge|\brm\b|kadar', c['t'], _F) for c in heads[1:]):
        return
    body, last = [], rows[i]
    for r in _table(rows, i):
        if r.y - last.y > 24 or len(r.cells) < 2 or not any(_is_price(c['t']) for c in r.cells):
            break
        body.append(r)
        last = r
    size = re.compile(r'\b\d{1,3}(?:\.\d)?\s*-?\s*(?:t|tons?|tonnes?|tan|ft|feet|footer|wheelers?)\b|\bvan\b|trailer|low\s*(?:bed|loader)|side\s*loader', _F)
    if len(body) >= 2 and all(size.search(r.cells[0]['t']) for r in body) and len({r.cells[0]['t'].lower() for r in body}) == len(body):
        for r in body[1:]:
            r.alt = True


_SUB = re.compile(r'^\s*(?:[-–—•*▪●>]|\(?[a-z][.)]|\(?[ivx]{1,4}[.)])\s*(?=[A-Za-z0-9])')


def _parents(rows, i):
    """"1 | Crane rental" over "- 25 ton | per day | 1,200.00", "- 50 ton | …": each price is said with what it is of. Lorries or cranes
    of several sizes under one name: one is used, the others are alternatives."""
    heads = rows[i].cells
    d = next((k for k, c in enumerate(heads) if _DESC.match(c['t'].strip()) and not _NO.match(c['t'].strip())), None)
    if d is None:
        return rows
    body, name, kids, gone = _table(rows, i), '', [], []
    price = lambda r: any(_is_price(c['t']) for c in r.cells if c['x0'] > heads[d]['x0'] + 5)

    def close():
        size = re.compile(r'^\W*\d{1,3}(?:\.\d)?\s*-?\s*(?:t|tons?|tonnes?|tan|ft|feet|footer|wheelers?)\b[\w\s]{0,12}$', _F)
        if len(kids) >= 2:
            for n, (r, c, t) in enumerate(kids):
                c['t'] = '%s — %s' % (name, t)
                r.text = ' '.join(x['t'] for x in r.cells)
                r.alt = r.alt or n > 0 and all(size.match(k[2]) for k in kids)
            gone.append(top)
    top = None
    for r in body:
        word = next((c for c in r.cells if re.search(r'[A-Za-z]{2}', c['t'])), None)
        if word is None or _TOTAL.match(r.text):
            break
        sub = _SUB.match(word['t'])
        if sub and price(r) and top is not None:
            kids.append((r, word, word['t'][sub.end():].strip()))
            continue
        close()
        kids, top = [], None
        if not price(r) and not sub and len(r.cells) <= 2 and len(word['t']) <= 60 and not re.search(r'[.:]\s*$|\bnot\b', word['t'][:-1]):
            top, name = r, word['t'].strip(' :')
    close()
    return [r for r in rows if not any(r is g for g in gone)]


def _unfold_options(rows, i):
    """"Description | Option 1 | Option 2": the first option's table, then the second's."""
    heads = rows[i].cells
    opts = [k for k, c in enumerate(heads) if _OPTION.match(c['t'])]
    names = [k for k, c in enumerate(heads) if _DESC.match(c['t'])]
    if len(opts) < 2 or len(names) != 1 or names[0] > opts[0]:
        return None
    col = _column_of(rows, i, heads)
    body, last = [], rows[i]
    for r in _table(rows, i):
        if r.y - last.y > 40 or not any(_is_price(c['t']) for c in r.cells) and r.y - last.y > 16:
            break
        body.append(r)
        last = r
    if not body:
        return None
    out, step = [], (last.y - rows[i].y) + 40
    for n, k in enumerate(opts):
        t = heads[k]['t'].strip()
        t = t if re.match(r'\W*option', t, _F) else 'Option %d - %s' % (n + 1, t)
        at = lambda r: _new(r, [c for c in r.cells if col(c) not in opts or col(c) == k])
        block = [_new(rows[i], [{'t': t, 'x0': heads[names[0]]['x0'], 'x1': heads[names[0]]['x1']}]), _new(rows[i], [dict(c, t='Rate (RM)' if h == k else c['t']) for h, c in enumerate(heads) if h not in opts or h == k])]
        block[0].y -= 12
        block += [x for x in map(at, body) if len(x.cells) > 1 or not any(_is_price(c['t']) for c in body[0].cells)]
        for x in block:
            x.y += n * step
        out += block
    return out, len(body) + 1


# ── two tables side by side ─────────────────────────────────────────────────────────────────────────────────────────
_AMT = re.compile(r'^\W*(?:(?:amount|rate|price|total|unit\s+price|charges?|cost)?\s*\(?(?:rm|myr|usd|sgd)?\)?)\W*$', _F)


def _side_heads(cells):
    """The x where the second table begins, for "Description | RM | Description | RM", else None."""
    d = [k for k, c in enumerate(cells) if _DESC.match(c['t'].strip()) and not re.fullmatch(r'\W*(?:no\.?|item)\W*', c['t'], _F)]
    if len(d) != 2 or d[1] - d[0] < 2 or len(cells) - d[1] < 2:
        return None
    a, b = cells[d[0] + 1:d[1]], cells[d[1] + 1:]
    if not any(_AMT.match(c['t']) for c in a) or not any(_AMT.match(c['t']) for c in b):
        return None
    k = d[1] - 1 if _NO.match(cells[d[1] - 1]['t']) and d[1] - 1 > d[0] + 1 else d[1]
    return (cells[k - 1]['x1'] + cells[k]['x0']) / 2


def _unfold_side(rows, i):
    x = _side_heads(rows[i].cells)
    if x is None:
        return None
    first, second, used = [], [], 0
    start = i
    if i and rows[i - 1].page == rows[i].page and 0 < rows[i].y - rows[i - 1].y < 30 and len(rows[i - 1].cells) == 2 and rows[i - 1].cells[0]['x1'] < x < rows[i - 1].cells[1]['x1'] and not _PRICE.match(rows[i - 1].cells[1]['t']):
        start = i - 1                                        # their two headings
    last = None
    for r in [rows[k] for k in range(start, i + 1)] + _table(rows, i):
        if last is not None and r.y - last.y > 40:
            break
        a, b = [c for c in r.cells if _mid(c) < x], [c for c in r.cells if _mid(c) >= x]
        if any(c['x0'] < x - 6 and c['x1'] > x + 6 for c in r.cells) and len(r.cells) == 1:
            break
        if last is not None and not b and not any(_is_price(c['t']) for c in a) and r.y - last.y > 16:
            break
        if a:
            first.append(_new(r, a))
        if b:
            second.append(_new(r, b))
        used, last = used + 1, r
    if len(second) < 2:
        return None
    low = max(r.y for r in first)
    for k, r in enumerate(second):                           # the second table under the first
        r.y = low + 20 + (r.y - second[0].y)
    return first + second, start, used


# ── units × days, a column for each currency ────────────────────────────────────────────────────────────────────────
def _unfold_days(rows, i):
    """"No. of Unit | No. of Days | Rate/Day": one quantity, per day."""
    heads = rows[i].cells
    q = next((k for k, c in enumerate(heads) if _COUNT.match(c['t'].strip())), None)
    d = next((k for k, c in enumerate(heads) if _DAYS.match(c['t'].strip())), None)
    if d is None or d == q or not any(_DESC.match(c['t'].strip()) or re.match(r'\W*(?:equipment|manpower|resources?)\W*$', c['t'], _F) for c in heads) or not any(re.search(r'rate|price|amount|total|rm\b', c['t'], _F) for c in heads):
        return None
    m = _DAYS.match(heads[d]['t'].strip())
    per = _OUT.get(re.sub(r's$', '', (m.group('u') or m.group('u2') or 'days').lower()), 'per day')
    drop = {k for k in (q, d) if k is not None}
    x = heads[q if q is not None else d]
    new = [c for k, c in enumerate(heads) if k not in drop and not re.fullmatch(r'\W*(?:unit|uom)\W*', c['t'], _F)]
    unit_at = {'x0': max(c['x1'] for c in heads) + 20, 'x1': max(c['x1'] for c in heads) + 60}
    out, used, last = [_new(rows[i], new + [dict(x, t='Qty'), dict(unit_at, t='Unit')])], 1, rows[i]
    fit, col = 0, _column_of(rows, i, heads)
    for r in _table(rows, i):
        if r.y - last.y > 40:
            break
        keep, n = [], {}
        for c in r.cells:
            k = col(c)
            mm = re.fullmatch(r'\W*(\d+(?:\.\d+)?)\s*(?:units?|nos?\.?|pax|sets?|days?|hours?|hrs?|men|hari|jam)?\W*', c['t'], _F)
            if k in drop and mm:
                n[k] = float(mm.group(1))
            else:
                keep.append(c)
        if d in n:
            v = n[d] * n.get(q, 1)
            keep += [dict(x, t='%g' % v), dict(unit_at, t=per)]
            fit += 1
        elif n:
            keep += [dict(x, t='%g' % n[q])]
        out.append(_new(r, keep) if n else r)
        used, last = used + 1, r
    return (out, used) if fit else None


def _unfold_currencies(rows, i):
    """"Description | Unit | USD | MYR": each price says its currency."""
    heads = rows[i].cells
    cur = {k: _CURS[m.group(1).upper()] for k, c in enumerate(heads) for m in [re.fullmatch(r'\W*(?:amount|rate|price|unit\s+price|charges?|cost)?\W*(RM|MYR|USD|US\$|SGD|EUR|CNY|RMB)\W*(?:amount|rate|price)?\W*(?:(?:per|/)?\s*(?:cbm|m3|w/m|container|cntr|kg|trip|day|hour|set|shipment|unit|b/l|ton))?\W*', c['t'], _F)] if m}
    ks = sorted(cur)                                         # 1D52: three or four of them too ("USD | SGD | MYR")
    if not 2 <= len(cur) <= 4 or len(set(cur.values())) != len(cur) or not any(_DESC.match(c['t'].strip()) for c in heads) or ks[-1] - ks[0] != len(ks) - 1:
        return None
    body, last = [], rows[i]
    for r in _table(rows, i):
        if r.y - last.y > 40:
            break
        body.append(r)
        last = r
    col = _column_of(rows, i, heads)
    at = [{col(c) for c in r.cells if _is_price(c['t']) and col(c) in cur} for r in body if not _TOTAL.match(r.text)]
    if any(len(x) >= 2 for x in at) or not any(at):
        return None                                          # both on one line: the same price in two currencies
    a, b = ks[0], ks[-1]
    per = re.search(r'\b(cbm|m3|w/m|container|cntr|kg|trip|day|hour|set|shipment|unit|b/l|ton)\b', heads[a]['t'] + ' ' + heads[b]['t'], _F)
    one = {'t': 'Rate' + (' per ' + per.group(1) if per else ''), 'x0': heads[a]['x0'], 'x1': heads[b]['x1']}
    out = [_new(rows[i], [c for k, c in enumerate(heads) if k not in cur] + [one])]
    for r in body:
        if _TOTAL.match(r.text):
            out.append(r)
            continue
        out.append(_new(r, [dict(c, t='%s %s' % (cur[col(c)], re.sub(r'[^\d.,]', '', c['t']))) if _is_price(c['t']) and col(c) in cur else c for c in r.cells]))
    return out, len(body) + 1


def _unfold_groups(rows, i):
    """1D52 · "Charges | Export | Import" over "20GP | 40HC | 20GP | 40HC": a table for each of the two, its fees named with it."""
    if i + 2 >= len(rows) or not _DESC.match(rows[i].cells[0]['t'].strip()):
        return None
    G, b = rows[i].cells[1:], rows[i + 1]
    if len(G) < 2 or not all(re.fullmatch(r'\W*(?:export|import|origin|destination|loading|discharge|pol|pod)(?:\s+(?:charges?|side|port))?\W*', c['t'], _F) for c in G) or len(b.cells) % len(G) \
            or not all(_BOX.match(c['t']) for c in b.cells) or b.y - rows[i].y > 28 or b.page != rows[i].page:
        return None
    n = len(b.cells) // len(G)
    S = [re.sub(r'\s+', '', c['t']).upper() for c in b.cells]
    if n < 2 or any(S[k] != S[k % n] for k in range(len(S))):
        return None
    body, last = [], b
    for r in _table(rows, i + 1):
        if r.y - last.y > 40 or _TOTAL.match(r.text) or len(r.cells) != len(b.cells) + 1 or not all(_is_price(c['t']) for c in r.cells[1:]):
            break
        body.append(r)
        last = r
    if not body:
        return None
    out = []
    for g, c in enumerate(G):
        out.append(_new(rows[i], [{'t': 'Description', 'x0': 0, 'x1': 200}] + [{'t': S[k], 'x0': 220 + k * 60, 'x1': 270 + k * 60} for k in range(n)]))
        for r in body:
            out.append(_new(r, [{'t': c['t'].strip(' :') + ' ' + r.cells[0]['t'], 'x0': 0, 'x1': 200}] + [dict(r.cells[1 + g * n + k], x0=220 + k * 60, x1=270 + k * 60) for k in range(n)]))
    for k, q in enumerate(out):                              # each on its own line, in this order
        q.y = rows[i].y + (last.y - rows[i].y) * k / len(out)
    return out, len(body) + 2


def _labels(r):
    """"From | Example Works": a label and its value in two cells of a form or a sheet."""
    if len(r.cells) in (2, 4) and all(len(r.cells[k]['t']) <= 24 and _LABEL.match(r.cells[k]['t']) for k in range(0, len(r.cells), 2)) and all(
            re.search(r'[A-Za-z0-9]{2}', r.cells[k]['t']) and not r.cells[k]['t'].lstrip().startswith(':') and not _HEADS.match(r.cells[k]['t']) for k in range(1, len(r.cells), 2)):
        return _new(r, [dict(c, t=c['t'].rstrip(' :.') + ' :') if k % 2 == 0 else c for k, c in enumerate(r.cells)])
    return r


_LABEL = re.compile(r'^\W*(?:from|to|origin|destination|pol|pod|port\s+of\s+(?:loading|discharge)|pick[\s-]*up(?:\s+(?:from|at|point))?|deliver(?:y)?(?:\s+(?:to|point|address))?|date|quot(?:e|ation)\s+(?:no|ref|date|number)\.?|ref(?:erence)?(?:\s+no)?\.?|our\s+ref\.?|validity|valid\s+(?:until|till)|supplier|company|project|cargo|commodity|weight|volume|mode|term|incoterm|dari|ke|tarikh)\s*\W*$', _F)
_HEADS = re.compile(r'^\W*(?:to|destination|description|rate|amount|unit|qty|\d+\s*(?:t|ton|ft)\b.*)\W*$', _F)


def _spaced(t):
    """A scan's heading with its spaces back: "No.ofDays" → "No. of Days", "3tonlorry" → "3 ton lorry"."""
    t = re.sub(r'(?i)\b(no|qty|rate|unit)\.?\s*of\s*(?=[A-Za-z]{3})', lambda m: m.group(1) + '. of ', t) if re.match(r'(?i)\W*(?:no|qty)\.?\s*of', t) else t
    t = re.sub(r'(?i)(\d)\s*(tons?|ft|tonnes?)(?=lorry|trailer|truck|van|low|side|flat|crane)', r'\1 \2 ', t)
    t = re.sub(r'(?i)\b(rate|price|charge|amount|unit|weekly|monthly|daily)(per|price|rate)(?=\b|[A-Z ])', r'\1 \2', t)
    return re.sub(r'(?<=[a-z]{2})(?=[A-Z][a-z]{2})', ' ', t)


def unfold(rows):
    """The rows of a quotation with every such table put into one fee, one price a row."""
    out, i = [], 0
    for r in rows:
        if r.ocr:
            for k, c in enumerate(r.cells):
                m = re.match(r'^((?:[A-Z]{2,3}\s*)?\d[\d,]*\.\d{2})\s?(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})$', c['t'])      # "48.5001/12/2026": a price and the date beside it
                if m:
                    x = c['x0'] + (c['x1'] - c['x0']) * len(m.group(1)) / len(c['t'])
                    r.cells[k:k + 1] = [dict(c, t=m.group(1), x1=x - 1), dict(c, t=m.group(2), x0=x + 1)]
                    r.text = ' '.join(q['t'] for q in r.cells)
                    break
            if len(r.cells) >= 3 and not any(_is_price(c['t']) for c in r.cells):
                r.cells = [dict(c, t=_spaced(c['t'])) for c in r.cells]
                r.text = ' '.join(c['t'] for c in r.cells)
            for c in r.cells:
                c['t'] = re.sub(r'(^|(?<=\.\d\d)\s?|(?<=/))(?:Is|IS|1s|1S|lS|ls)$', lambda m: (m.group(1) or '') + 'LS', c['t']) if len(c['t']) <= 16 else c['t']      # lump sum
                if re.search(r'(?<![\w.])(?:S\$|[$£€])[A-Z]{1,4}[/-]?\d', c['t']):      # "$Q26-8575", "£X4312-A": the S or E of a number read as money
                    c['t'] = re.sub(r'(?<![\w.])(S\$|[$£€])(?=[A-Z]{1,4}[/-]?\d)', lambda m: 'S' if '$' in m.group(1) else 'E', c['t'])
                    r.text = ' '.join(x['t'] for x in r.cells)
    while i < len(rows):
        r = rows[i]
        two = _two_lines(rows, i)
        if two:
            two.y = rows[i + 1].y
            rows = rows[:i] + [two] + rows[i + 2:]
            r = two
        if len(r.cells) >= 2 and any(_DESC.match(c['t']) for c in r.cells):
            import quote_text_read
            r.cells = quote_text_read._split_heads(r.cells)
        if len(r.cells) >= 3 and (any(_DESC.match(c['t']) for c in r.cells) or _matrix_head(_parted(r.cells))):
            _unglue(rows, i)
        if len(r.cells) >= 3:
            _one_of(rows, i)
            rows = _parents(rows, i)
            side = _unfold_side(rows, i)
            if side:
                new, start, used = side
                out = out[:len(out) - (i - start)] + unfold(new)
                i = start + used
                continue
            for way in (_unfold_groups, _unfold_matrix, _unfold_days, _unfold_currencies, _unfold_options, _unfold_charges, _unfold_lane):
                got = way(rows, i)
                if got:
                    break
            if got:
                out += got[0]
                i += got[1]
                continue
        out.append(_labels(r))
        i += 1
    return out
