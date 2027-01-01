"""1D72 · Lines of a quotation that hold more than one look of the same thing, put so that the reader sees one fee on a line.

  two_lists   a list of fees set in two columns beside each other ("Storage RM 120.00/day      Port dues RM 35.00/cntr"): the left list, then the
              right one. Only the left one was read, the other fees were lost.
  many_at     "VGM fee - 3 x 40HC @ RM 80.00" with 240.00 in the amount column: 240.00 is for the three, the price of one stands in the name.
              It was kept as 240.00 each, three times.
Both only act on what the paper proves itself: two prices on the line, or a sum that comes out to the sen."""
import re

_F = re.I
CUR = r'(?:RM|MYR|USD|US\$|SGD|S\$|EUR|CNY|RMB|IDR|THB|GBP|AUD|JPY)'
NUM = r'\d[\d,]*(?:\.\d{1,4})?'
NO_CHARGE = re.compile(r'\b(?:liabilit\w*|liable|limited\s+to|limit\s+of|not\s+exceed\w*|claims?|compensat\w*|penalt\w*|overdue|late\s+payments?|interest|credit\s+(?:limit|terms?|facility)|'
                       r'insured\s+(?:up\s+to|for)|cover(?:age|ed)\s+(?:up\s+to|of)|legal\s+(?:fees?|costs?)|liabiliti|faedah|denda\s+lewat)\b', _F)


def no_charge(text):
    """1D72 · "Our liability is limited to RM 50,000.00 per shipment", "Interest 1.5% per month on overdue accounts": money is named, nothing is charged for
    the shipment."""
    for s in re.split(r'(?<=[.;])\s+(?=[A-Z])', str(text or '')):
        at = [m.start() for m in re.finditer(r'(?:' + CUR + r')\s*\d[\d,]*(?:\.\d+)?|\d[\d,]*\.\d{2}\b', s, _F)]
        hit = NO_CHARGE.search(s)
        if at and not (len(at) == 1 and hit and hit.start() < at[0]):
            return False
    return bool(re.search(r'\d', str(text or '')) and NO_CHARGE.search(str(text or '')))


_PRICE = re.compile(r'^\W*(?:' + CUR + r')?\s*' + NUM + r'(?:\s*(?:' + CUR + r'))?\s*(?:(?:/|per\b|each\b)\s*[\w/\'. ]{1,24}|[A-Za-z][A-Za-z/]{1,11})?\W*$', _F)
_WORD_PRICE = re.compile(r'^\W*(?:(?:at|as\s+per)\s+(?:cost|receipt)|incl(?:uded|usive|\.)?|foc|free|waived|t\.?b\.?a\.?|n/?a|nil|-)\W*$', _F)


def _named(t):
    """a cell that is the name of a fee (not a size, a place or a remark)"""
    import fee_map
    import quote_prose as QP
    s = re.sub(r'^\W*\d{1,2}[.)]\s*', '', str(t or '')).strip()
    return bool(re.search(r'[A-Za-z]{2}', s)) and not re.search(r'[:;]$', s) and len(s) <= 70 and bool(QP._is_service(s) or fee_map.classify(s).types)


def _priced(t):
    return bool(_PRICE.match(t) and re.search(r'(?:' + CUR + r')|\.\d{2}\b|/|\bper\b', t, _F))


_DOTS = re.compile(r'\s*(?:\.\s?){5,}\s*|\s*\u2026{2,}\s*|\s*_{4,}\s*|\s*(?:\u00b7\s?){4,}\s*')


def no_dots(rows):
    """"Seal fee ............ RM 25.00 / container": the dots lead the eye from the name to its price, they are a gap between two cells."""
    out = []
    for r in rows:
        if not any(_DOTS.search(c['t']) for c in r.cells):
            out.append(r)
            continue
        cells = []
        for c in r.cells:
            t, at, w = c['t'], 0, max(1.0, c['x1'] - c['x0']) / max(1, len(c['t']))
            for m in list(_DOTS.finditer(t)) + [None]:
                a, b = at, m.start() if m else len(t)
                if t[a:b].strip():
                    cells.append({'t': t[a:b].strip(), 'x0': c['x0'] + a * w, 'x1': c['x0'] + b * w})
                at = m.end() if m else b
        if cells:
            out.append(type(r)(cells, page=r.page, y=r.y, ocr=r.ocr, src=r.src))
    return out


# ── what a scan makes of "RM 50.00" and of a unit ───────────────────────────────────────────────────────────────────────
_WIDE = {**{c: .556 for c in '0123456789abdeghnopquL'}, **{c: .278 for c in '.,/ :ftI'}, **{c: .222 for c in 'ijl'}, 'R': .722, 'M': .833, 'S': .667, 'r': .333, 'm': .833, 'w': .722, **{c: .5 for c in 'ckstvxyzJ'}, '(': .333, ')': .333, 'B': .667, 'C': .722}
_RMS = re.compile(r'^(?P<a>\W*R\s?M)\s?S\s?(?P<b>\d[\d,]*\.\d{2}\b.*)$')
_width = lambda t: sum(_WIDE.get(c, .6) for c in t)                                     # noqa: E731
_UNIT_SLIPS = ((re.compile(r'^(\W*(?:per\s+|/\s*)?)(?:centr|cnir|cntt|cntz|entr|cutr|cnlr|ontr|cmtr|critr|cnt)(s?\W*)$', _F), r'\1cntr\2'), (re.compile(r'^(\W*(?:per\s+|/\s*))(?:com|cbrn|cbrm|obm|cbin|cbn|chm|cbm\.)(\W*)$', _F), r'\1cbm\2'),
               (re.compile(r'^(\W*(?:per\s+|/\s*)?)(?:shpl|shpi|shpf|shbt|shpmt)(\W*)$', _F), r'\1shpt\2'), (re.compile(r'^(\W*(?:per\s+|/\s*)?)(?:trlp|tnp|tr1p|trp)(\W*)$', _F), r'\1trip\2'),
               (re.compile(r'^(\W*(?:per\s+|/\s*)?)(?:W[/|1lI]?M|WIM|W/N|WM)(\W*)$'), r'\1W/M\2'), (re.compile(r'^(\W*(?:per\s+|/\s*)?)(?:8/?L|B/[1I|]|B1)(\W*)$'), r'\1B/L\2'))
_SEMI = re.compile(r'(\d\.\d{2}\s*(?:/|per)\s*[A-Za-z/]{2,12})\s*:(?=\s+[A-Z][\w ()/.&-]{2,60}?\s*(?:at|@)?\s*(?:RM|MYR|USD)\s*\d)')
_PRICE_UNIT = re.compile(r'^(\W*(?:R\s?M|MYR|USD|SGD)?\s*\d[\d,]*\.\d{2}\s*)((?:/\s*|per\s+)[A-Za-z|/0-9]{2,8}\W*)$', _F)


def scan_slips(lines, page=None):
    """1D72 · On a scan: "RMS5,451.76" is RM 5,451.76 (the 5 read twice, once as an S) or RM 55,451.76 (a 5 read as an S): the width of the words says which;
    "centr", "/com" in the place of a unit are cntr and /cbm."""
    done = []
    for r in lines:
        for c in r.cells:
            t = c['t'].strip()
            if _SEMI.search(t):                              # "RM 90.00/container: Bunker … at RM 753.18": a semicolon read as a colon
                t = c['t'] = _SEMI.sub(r'\1;', t)
                done.append(r)
            m = _PRICE_UNIT.match(t)
            head, tail = (m.group(1), m.group(2)) if m else ('', t)
            for rx, to in _UNIT_SLIPS if m or c is not r.cells[0] else ():             # "B1" in front of a fee is its number
                if rx.match(tail):
                    c['t'] = head + rx.sub(to, tail)
                    done.append(r)
                    break
    tail = lambda t: re.sub(r'^\W*(?:R\s?M)?\s?S?\s?\d[\d,]*\.\d{2}', '', t.strip()).lower()                          # noqa: E731
    plain = [(tail(c['t']), (c['x1'] - c['x0']) / _width(c['t'])) for r in lines for c in r.cells if re.match(r'^\W*RM\s?\d[\d,]*\.\d{2}\b', c['t']) and c['x1'] > c['x0']]
    for r in lines:
        for c in r.cells:
            m = _RMS.match(c['t'].strip())
            if not m:
                continue
            a, b = m.group('a') + m.group('b'), m.group('a') + '5' + m.group('b')          # the S is a second look at the 5 behind it · the S is a 5 itself
            like = sorted(w for t, w in plain if t == tail(c['t'])) or sorted(w for _, w in plain)
            if like:
                w = (c['x1'] - c['x0']) / max(.1, like[len(like) // 2])
                da, db = abs(_width(a) - w), abs(_width(b) - w)
            else:
                da, db = (0, 9) if m.group('b').startswith('5') else (9, 0)
            c['t'], other = (b, a) if db + (.3 if m.group('b').startswith('5') else 0) < da else (a, b)
            if abs(da - db) < .35 and page is not None:                                       # nobody can say: it is marked, the user looks
                num = lambda t: re.search(r'\d[\d,]*\.\d{2}', t).group(0)                       # noqa: E731
                if not any(d.get('t') == num(c['t']) for d in page.get('doubts') or []):
                    page['doubts'] = list(page.get('doubts') or []) + [{'t': num(c['t']), 'alt': [num(other)]}]
            done.append(r)
    for r in done:
        r.text = ' '.join(c['t'] for c in r.cells)
    return lines


_ONLY_RATE = re.compile(r'^\W*(?:(?:our|unit|nett?|quoted)\s+)?(?:rates?|prices?|charges?|costs?|amount|harga(?:\s+seunit)?|kadar|caj)\s*(?:\((?:' + CUR + r')\))?\s*[:=\u2013-]\s*(?P<p>(?:(?:' + CUR + r')\s*)?\d[\d,]*(?:\.\d{1,2})?\b.*)$', _F)


def named_above(rows):
    """"1. Ocean freight" and under it "Rate: USD 900.00 per container": the price belongs to the name above it (the fee was called "Rate")."""
    out = []
    for r in rows:
        m = _ONLY_RATE.match(r.text) if len(r.cells) <= 3 else None
        p = out[-1] if m and out else None
        if p is not None and p.page == r.page and p.src == r.src and len(p.cells) <= 2 and (r.page == 0 or 0 <= r.y - p.y <= 26) and not re.search(r'(?:' + CUR + r')\s*\d|\d\.\d{2}\b', p.text, _F):
            name = re.sub(r'^\W*(?:\d{1,2}(?:\.\d{1,2})*|[a-z])\s*[.)]?\s+(?=[A-Za-z(])', '', p.text).strip(' :')
            if _named(name):
                x = p.cells[0]['x0']
                out[-1] = type(r)([{'t': p.text.strip(' :'), 'x0': x, 'x1': max(x + 1, p.cells[-1]['x1'])}, {'t': m.group('p'), 'x0': max(p.cells[-1]['x1'], x + 1) + 40, 'x1': max(p.cells[-1]['x1'], x + 1) + 140}],
                                  page=p.page, y=p.y, ocr=p.ocr, src=p.src)
                continue
        out.append(r)
    return out


def tidy(fees, unit_in, box_unit):
    """After all the lines are read: how many and the price of one that stood on a line under the name ("Ocean freight | 3,400.00" over "2 x RM 1,700.00
    per container") have become a part of the name."""
    for f in fees:
        if not f['rate'] or f['unit'] == '%' or f['qty'] and f['qty'] != 1 and not f.get('amount'):
            continue
        m = many_at(f['description'], f.get('amount') or f['rate'])
        if m:
            f['amount'] = f.get('amount') or f['rate']
            f['description'], f['rate'], f['qty'], f['_whole'] = m['name'], m['rate'], m['qty'] if m['qty'] != 1 else None, False
            f['unit'] = 'CONT' if m['size'] else unit_in('per ' + m['unit']) if m['unit'] else f['unit']
            if m['size']:
                lab = box_unit(m['size']) or m['size']
                f['description'], f['_eqlab'] = f"{m['name']} ({lab})", lab


PER_BOX = {'OCEAN_FREIGHT', 'THC', 'BAF', 'LOW_SULPHUR', 'LOW_SULPHUR_FUEL', 'LOW_SULPHUR_ANY', 'SEAL', 'VGM', 'PEAK_SEASON', 'GRI', 'CONGESTION', 'IMBALANCE', 'EFC', 'DEPOT_GATE', 'LIFT_ON_OFF', 'FUMIGATION',
           'WAR_RISK', 'CAF', 'FAF', 'RATE_RESTORATION', 'ISPS', 'PORT_CHARGES', 'CONTAINER_MAINTENANCE', 'CONTAINER_CLEANING', 'STUFFING', 'EMERGENCY_SURCHARGE', 'FREIGHT_RATE_SURCHARGE', 'THC_RATE_INCREASE', 'DETENTION', 'DEMURRAGE'}


def per_box(fees, n):
    """"Ocean freight | 2 | 1,700.00 | 3,400.00" on a quotation for 2 x 40HC that prints no unit: two containers."""
    import fee_map
    if n < 1:
        return
    for f in fees:
        if f.get('_nounit') and f['unit'] == 'SHPT' and f['rate'] and f['rate'] > 0 and (f['qty'] or 1) == n and (n > 1 and f['qty'] or n == 1) and set(fee_map.classify(f['description']).types) & PER_BOX:
            f['unit'] = 'CONT'


# a container on the road: "Haulage RM 855.00 / trip" of 3 x 20GP is three trips (not a lorry of its own: "Trucking by 3T lorry")
_BOX_HAUL = re.compile(r'\b(?:haulage|trucking)\b|\bcontainer\b.*\b(?:transport\w*|delivery)\b', re.I)
_ROAD_ONLY = re.compile(r'\b(?:lorry|lori|\d+(?:\.\d+)?\s*-?\s*(?:t|tons?|tonnes?|tonners?))\b', re.I)


def box_haul(name):
    return bool(_BOX_HAUL.search(str(name or '')) and not _ROAD_ONLY.search(str(name or '')))


def haul_trips(fees, n, totals, sst=0):
    """1D75: a haulage per trip on a quotation for several containers that writes neither how many trips nor an amount: each container is a trip
    of its own (it was counted once, for three containers). A printed total says which of the two the supplier counted."""
    L = [f for f in fees if f['unit'] == 'TRIP' and (f['rate'] or 0) > 0 and not f['qty'] and not f['alt'] and not f['cond'] and not f.get('_whole') and f.get('amount') is None and box_haul(f['description'])]
    if n < 2 or not L:
        return
    want = [v for v in (totals.get('before'), totals.get('total')) if v]
    if want:
        live = [f for f in fees if f['rate'] and f['unit'] != '%' and f['cond'] in ('', 'cost') and not f['alt']]
        if any((f['currency'] or 'MYR') != 'MYR' for f in live):
            return
        mine = {id(f) for f in L}
        net = sum(_worth(f) * (n if id(f) in mine else 1) for f in live)
        tax = sum(_worth(f) * (n if id(f) in mine else 1) for f in live if f.get('sst')) * (sst or 0) / 100
        if not any(abs(v - w) <= .055 for v in (net, net + tax) for w in want):
            return
    for f in L:
        f['qty'] = float(n)


def _halves(cells):
    """[name, price (, unit)] [name, price (, unit)] on one line -> where the second one starts, or 0"""
    if not 4 <= len(cells) <= 8:
        return 0
    T = [c['t'].strip() for c in cells]
    for k in range(2, len(T) - 1):
        a, b = T[:k], T[k:]
        if _named(a[0]) and _named(b[0]) and _priced(a[1]) and _priced(b[1]) and not any(_priced(x) or _named(x) for x in a[2:] + b[2:]) and len(a) == len(b) \
                and cells[k]['x0'] - cells[k - 1]['x1'] > 2:
            return k
    return 0


def two_lists(rows):
    """Rows → rows: where two lines or more (one under the other, their second names in one column) hold two fees each."""
    if not rows:
        return rows
    Row, out, i = type(rows[0]), [], 0
    at = [_halves(r.cells) for r in rows]
    while i < len(rows):
        if not at[i]:
            out.append(rows[i])
            i += 1
            continue
        r0, x = rows[i], rows[i].cells[at[i]]['x0']
        L, R, j, last = [], [], i, rows[i].y
        gap = None
        while j < len(rows):
            r = rows[j]
            if r.page != r0.page or r.src != r0.src or j > i and r.y - last > (gap or 30) * 1.9:
                break
            k = at[j]
            if k and abs(r.cells[k]['x0'] - x) <= 9:
                L.append((r, r.cells[:k]))
                R.append((r, r.cells[k:]))
            elif len(r.cells) >= 2 and len(r.cells) <= 4 and _named(r.cells[0]['t']) and (_priced(r.cells[1]['t']) or _WORD_PRICE.match(r.cells[1]['t'])) and abs(r.cells[0]['x0'] - x) <= 9:
                R.append((r, r.cells))                  # one list is longer than the other
            elif len(r.cells) >= 2 and len(r.cells) <= 4 and _named(r.cells[0]['t']) and (_priced(r.cells[1]['t']) or _WORD_PRICE.match(r.cells[1]['t'])) and abs(r.cells[0]['x0'] - L[0][1][0]['x0']) <= 9 \
                    and r.cells[-1]['x1'] < x:
                L.append((r, r.cells))
            elif len(r.cells) == 4 and _named(r.cells[0]['t']) and abs(r.cells[2]['x0'] - x) <= 9 and _named(r.cells[2]['t']) and all(_priced(c['t']) or _WORD_PRICE.match(c['t']) for c in (r.cells[1], r.cells[3])):
                L.append((r, r.cells[:2]))              # "D/O fee | included" in one of them
                R.append((r, r.cells[2:]))
            else:
                break
            if j > i:
                gap = min(gap or 99, max(6.0, r.y - last))
            last = r.y
            j += 1
        if sum(1 for q in range(i, j) if at[q]) < 2:
            out.append(rows[i])                         # one such line alone says nothing of a column
            i += 1
            continue
        top = out[-1] if out and out[-1].page == r0.page and len(out[-1].cells) >= 4 and len(out[-1].cells) % 2 == 0 else None
        if top is not None:                             # "Charge | Rate | Charge | Rate" over them: the headings once
            n = len(top.cells) // 2
            a, b = ([re.sub(r'\W+', ' ', c['t'].lower()).strip() for c in q] for q in (top.cells[:n], top.cells[n:]))
            if a == b:
                out[-1] = Row(top.cells[:n], page=top.page, y=top.y, ocr=top.ocr, src=top.src)
        dx = x - L[0][1][0]['x0']
        out += [Row(c, page=r.page, y=r.y, ocr=r.ocr, src=r.src) for r, c in L]
        for n, (r, c) in enumerate(R, 1):               # under the left list, each on its own line
            out.append(Row([dict(q, x0=q['x0'] - dx, x1=q['x1'] - dx) for q in c], page=r.page, y=last + n * .01, ocr=r.ocr, src=r.src))
        i = j
    return out


_Q = r'(?P<q>\d{1,4}(?:\.\d{1,4})?)'
_SIZE = r'(?P<s>(?:20|40|45)\s*(?:\'|ft|feet)?\s*(?:gp|hc|hq|dc|dv|ot|fr|rf|std)?)'
_UNIT = r'(?P<u>containers?|cntrs?|ctrs?|units?|trips?|lorr(?:y|ies)|trucks?|days?|hours?|hrs?|sets?|pcs|pallets?|packages?|pkgs?|cbm|m3|m\u00b3|w/?m|r/?t|mt|tons?|tonnes?|kgs?|b\s*/?\s*ls?|shipments?)'
_ONE = r'(?:(?P<c>' + CUR + r')\s*)?(?P<p>' + NUM + r')(?:\s*(?:/|per\s+)\s*(?P<per>[\w/]+))?'
_SAYS = (re.compile(r'\s*[-\u2013\u2014,:(\[]*\s*' + _Q + r'\s*(?:(?:[x\u00d7*]\s*)?' + _SIZE + r'\b|' + _UNIT + r'\b)?\s*\'?\s*(?:[x\u00d7*@]|at\b)\s*@?\s*' + _ONE + r'\s*[)\]]*\s*$', _F),
         re.compile(r'\s*[-\u2013\u2014,:(\[]*\s*@?\s*' + _ONE + r'\s*[x\u00d7*]\s*' + _Q + r'\s*(?:(?:[x\u00d7*]\s*)?' + _SIZE + r'\b|' + _UNIT + r'\b)?\s*\'?\s*[)\]]*\s*$', _F))


def many_at(name, figure):
    """"VGM fee - 3 x 40HC @ RM 80.00", 240.00 -> {'name': 'VGM fee', 'qty': 3, 'rate': 80, 'size': '40HC', 'unit': …}; None when the sum is another one."""
    if not figure:
        return None
    t = str(name or '')
    for rx in _SAYS:
        m = rx.search(t)
        if not m or len(re.sub(r'[^A-Za-z]', '', t[:m.start()])) < 2:
            continue
        if rx is _SAYS[0] and (re.search(CUR + r'\s*$', t[:m.start()], _F) or not (m.group('c') or m.group('u') or m.group('s')) and '.' in m.group('q') and '.' not in m.group('p')):
            continue                                    # "Seal fee RM 25.00 x 2": the price stands first
        q, p = float(m.group('q')), float(m.group('p').replace(',', ''))
        if q <= 0 or p <= 0 or q == 1 and abs(p - abs(figure)) > .005 or abs(round(q * p + 1e-9, 2) - abs(figure)) > max(.011, .00002 * abs(figure)):
            continue
        g = m.groupdict()
        return {'name': t[:m.start()].strip(' -\u2013\u2014,:(['), 'qty': q, 'rate': p, 'size': re.sub(r'\s+', '', g.get('s') or '').upper(), 'unit': g.get('per') or g.get('u') or '', 'currency': g.get('c') or ''}
    return None


def _worth(f, each=True):
    return (f['rate'] or 0) * (f['qty'] or (f.get('_split') or 1 if each else 1))


def settle(fees, totals):
    """The fees whose name says how many and whose amount stands alone ("THC - 3 x 40HC | 1,500.00"): the printed total says whether the amount is
    for all of them or for one; without one it is for all of them (it stands under "Amount")."""
    L = [f for f in fees if f.get('_split')]
    if not L:
        return
    live = [f for f in fees if f['rate'] and f['unit'] != '%' and f['cond'] in ('', 'cost') and not f['alt']]
    want = [v for v in (totals.get('before'), totals.get('total')) if v]
    near = lambda v: any(abs(v - w) <= .02 for w in want)                     # noqa: E731
    one = bool(want) and all((f['currency'] or 'MYR') == 'MYR' for f in live) and near(sum(_worth(f) for f in live)) and not near(sum(_worth(f, False) for f in live))
    for f in L:
        n = f.pop('_split')
        if one:
            f['qty'], f['amount'], f['_whole'] = n, None, False
            continue
        each = f['rate'] / n
        if abs(each * 100 - round(each * 100)) < .001 * n:
            f['rate'], f['qty'], f['_whole'] = round(each, 2), n, False


def twice(lines, once, totals):
    """The lines without the ones said twice, or all of them when the printed total counts both (two rows of a long table with one name)."""
    if len(once) == len(lines):
        return once
    worth = lambda L: round(sum((l['amount'] if l.get('amount') else (l['rate'] or 0) * (l['qty'] or 1)) for l in L if l['rate'] and l['unit'] != '%' and l['cond'] in ('', 'cost') and not l['alt']), 2)      # noqa: E731
    want = [v for v in (totals.get('before'), totals.get('total')) if v]
    if all((l['currency'] or 'MYR') == 'MYR' for l in lines) and any(abs(worth(lines) - w) <= .02 for w in want) and not any(abs(worth(once) - w) <= .02 for w in want):
        return lines
    return once
