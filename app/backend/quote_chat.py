"""1D45 · A haulier's prices in the words of a message: an e-mail, a text from a phone, a letter.

    Subang to Kulim            |  For 40ft trailer Subang to Kulim RM 1,450, Subang to Taiping RM 1,250.
    10T - RM 1,150             |  10 ton: Kulim RM 1,150, Taiping RM 980. Not include toll.
    40ft - RM 1,450            |
    Subang to Taiping          |  Kulim - 10T RM1150 / 40ft RM1450
    10T - RM 980               |  Taiping - 10T RM980 / 40ft RM1250

It has no columns: a place, a lorry and a price are known by what they are, and a price belongs to the place and the lorry that were said last before it
(or, when the message says the price first, right after it). Every price has to be understood, each lorry has one price for one trip, and the places are
places that are known; otherwise nothing is said here and the general reader's words stand.

read(rows) → what quote_lorry.read() gives: {'lines', 'extras', 'used', 'head', 'leave'}, or None. 'leave' are the prices of something else (waiting time, a
crane by the day, a toll): the general reader names them."""
import functools
import re

import quote_lorry as L

_F = re.I
_NUM = r'\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{1,6}\.\d{2}|\d{2,6}'
_MONEY = re.compile(rf'(?:(?P<c>\bRM|\bMYR|\bR\s?M(?=\s?\d))\s*[:.]?\s*|(?<![\w./,]))(?:(?P<k>\d{{1,2}}(?:\.\d{{1,2}})?)\s?k\b|(?P<v>{_NUM})(?![\d])(?!,\d))(?P<d>\s?/-)?', _F)
_STATE = r'(?:perak|kedah|perlis|penang|pulau\s+pinang|p\.?\s?pinang|selangor|johor|melaka|malacca|negeri\s+sembilan|n\.?\s?sembilan|n\.?\s?9|pahang|terengganu|kelantan|sabah|sarawak|labuan|singapore)'
_MORE = r'(?:\s+(?:hi\s*-?\s*tech(?:\s+park)?|industrial\s+(?:park|estate|area|zone)|free\s+(?:trade\s+)?zone|town|city|area|site|port|jetty))?'
_ADDRESS = re.compile(r'\b(?:jalan|jln|lorong|persiaran|lebuh|taman|lot|no\.?\s*\d+\s*,|tel|fax|h/?p|e-?mail|registered|office)\b|\b\d{5}\b(?!\s*(?:kg|/))|\S@\S|www\.', _F)
_TO = re.compile(r'\b(?:to|ke|deliver(?:y|ed)?(?:\s+(?:to|at))?|destination|destinasi|unload(?:ing)?(?:\s+at)?|drop(?:\s*-?\s*off)?(?:\s+(?:at|to))?|pergi|hantar(?:\s+ke)?|for)\s*:?\s*$|[\u53bb\u5230\u81f3]\s*$', _F)
_FROM = re.compile(r'\b(?:from|ex|dari|origin|pick\s*-?\s*up(?:\s+(?:from|at|point))?|collect(?:ion)?(?:\s+(?:from|at))?|load(?:ing)?(?:\s+(?:from|at))?|ambil(?:\s+(?:dari|di))?)\s*[:.-]?\s*$|[\u4ece\u5f9e]\s*$', _F)
_ARROW = r'(?:-+>|=+>|→|➔|➡\ufe0f?|➜|⇒|⟶|»|>|\u53bb|\u5230|\u81f3)'      # (the last three: "to" in Chinese)
_WAY = re.compile(rf'^\s*(?:\((?=[^)]*$))?\s*(?:to|ke|until|hingga|sampai|{_ARROW}|–|—|-|~)\s*$', _F)
# what a price can be for besides a lorry's trip: the general reader names it
_FEE = re.compile(r'\b(?:tolls?|permits?|handling|lashing|escorts?|police|storage|packing|ferry|feri|jetty|parking|weigh\w*|diesel|fuel|documentation|loading\s+(?:charge|fee|bay)|unload\w*\s+(?:charge|fee)|upah|crane|kren|fork\s*-?\s*lift|excavator|surcharge|gps|fumigation|sst|tax'
                  r'|tambah(?:an)?|extra|additional)\b', _F)
_NOT_ONE = re.compile(r'\b(?:insur\w*|cover(?:age|ed)?|liab\w*|value|worth|claims?|compensat\w*|deposit|invoice\s+(?:no|value)|budget|target|previous(?:ly)?|last\s+(?:time|price|rate|quot\w*)|old\s+(?:price|rate)|was|instead\s+of|usually|normal(?:ly)?\s+(?:price|rate))\b', _F)
_IF = re.compile(r'^\W*(?:if|kalau|jika|bila)\b|\bif\s+(?:you|more|\d|confirm|book|take|order)|\b(?:for|above|over)\s+\d+\s+trips?\b', _F)
_TOTAL = re.compile(r'\b(?:grand\s+|sub\s*-?\s*)?(?:total|jumlah)\b', _F)
_BACK = re.compile(r'\b(?:return(?:\s+(?:trip|way|load))?|round\s*-?\s*trip|two\s*-?\s*way|2\s*-?\s*way|pergi\s+balik|balik|go\s+and\s+return|back\s*-?\s*load)\b', _F)
_SIZED = re.compile(r'\b(?:weight|wt|cargo|goods|berat|(?<!full )(?<!full-)load|kapasiti|total|about|around|approx\w*|only)\s*(?:is|of|:|=|~)?\s*$', _F)
_CARS = re.compile(r'\b(?:low\s*-?\s*(?:loader|bed)s?|(?:lorry|lori|truck)\s*-?\s*crane|crane\s*-?\s*(?:lorry|truck)|hiab|side\s*-?\s*loaders?|vans?)\b', _F)


@functools.lru_cache(maxsize=1)
def _towns():
    """One pattern with every town of Malaysia that is known, the longest name first."""
    import route_side
    names = {k for k, _, _, here in route_side._rows() if here and 'boilermech' not in k}
    names |= {'subang', 'subang jaya', 'port klang', 'pelabuhan klang', 'jb', 'kl', 'kota kinabalu', 'singapore'}
    words = '|'.join(re.escape(n).replace(r'\ ', r'\s+').replace(' ', r'\s+') for n in sorted(names, key=lambda n: (-len(n), n)))
    return re.compile(rf"(?<![\w'])(?P<o>(?:boiler\s?mech(?:\s+sdn\.?\s*bhd\.?)?(?:\s*,?\s*subang(?:\s+jaya)?)?|(?:our|your)\s+(?:factory|plant|warehouse|store|yard|workshop)|kilang\s+(?:anda|tuan))|(?:{words}){_MORE}(?:\s*,\s*{_STATE}|\s*\(\s*{_STATE}\s*\))?|{_STATE})(?![\w'])", _F)


def _name(t):
    t = re.sub(r'\s+', ' ', str(t or '')).strip(' ,.;:=-–—()/')
    if t.islower():                                                            # typed on a phone
        t = re.sub(r"[a-z][\w'’]*", lambda m: m.group(0)[:1].upper() + m.group(0)[1:], t)
    return 'Boilermech, Subang' if re.match(r'(?:boiler\s?mech|(?:our|your)\s|kilang\s+(?:anda|tuan))', t, _F) else re.sub(r'\s*\(\s*([^)]*)\)?$', r', \1', t)


def _site(s, a):
    """Where the words before a town begin that belong to it ("to Example Mill, Taiping")."""
    m = re.search(r"(?:\b(?i:to|ke|at|from|dari|ex)\s+|[→>:–—-]\s*|\(\s*|^\s*)(?P<n>[A-Z][\w&.'’()/ -]{2,60}?)\s*[,–-]?\s*$", s[:a])
    n = m and re.split(r'\b(?:to|ke|at|from|dari|di|ex)\b\s*', m.group('n'), flags=_F)[-1]
    if not n or not n[0].isalpha() or re.search(r'[.!?:]\s*$', n):
        return a
    if L.sizes(m.group('n')) or re.search(r'\d{3}|\bRM\b', m.group('n')) or L._VEHICLE.search(m.group('n')) or L._ROADS.search(m.group('n')) or re.match(r'(?:rate|price|harga|dear|hi|the|our|for|please|pls|total|per|pick\w*|drop|deliver\w*|collect\w*|load\w*|unload\w*)\b', n, _F):
        return a
    return m.end('n') - len(n)


def _flows(p, r, right):
    """Is r the rest of the sentence that began on the line p above it? Its first word had no room there."""
    if p.src == 'body' or p.page != r.page or p.src != r.src or len(p.cells) != 1 or len(r.cells) != 1 or len(p.text) < 45 or not 0 < r.y - p.y <= 24:
        return False
    dash = re.compile(r'\W*[-–]\s*(?:RM|MYR)[\s:.]*\d', _F)                           # "45ft trailer" / "- RM 1,650"
    if re.search(r'[.:;!?]\s*$', p.text) or not r.text.split() or re.match(r'\W*(?:[-•*·]|\(?\d{1,2}[.)])\s', r.text) and not (dash.match(r.text) and not dash.match(p.text)):
        return False
    if re.search(rf'(?:{_NUM})\s*(?:/-)?\s*(?:nett?|per\s+trip|/\s*trip|only|each)?\s*$', p.text, _F) and not re.match(r'[a-z(]', r.text):
        return False                                                         # a price ends the line, a new one begins
    a = p.cells[0]
    w = (a['x1'] - a['x0']) / max(1, len(a['t']))
    return a['x1'] + w * (len(r.text.split()[0]) + 6) > right[p.page]


def _tokens(rows):
    """The message as one text and what is in it: (text, [(begin, end, kind, value)], where each row begins)."""
    text, at, right = '', [], {}
    for r in rows:
        right[r.page] = max(right.get(r.page, 0), r.cells[-1]['x1'] if r.cells else 0)
    for i, r in enumerate(rows):
        if i and _flows(rows[i - 1], r, right):
            text = text[:-1] + ' '
        at.append(len(text))
        text += re.sub(r'[\u2013\u2014]', '-', r.text) + '\n'
    T, busy = [], []
    free = lambda a, b: all(b <= x or a >= y for x, y in busy)      # noqa: E731
    lines = [(m.start(), m.end()) for m in re.finditer(r'[^\n]+', text)]
    for lo, hi in lines:
        line = text[lo:hi]
        for g in L.sizes(line):
            if (_SIZED.search(line[:g['a']]) or re.match(r'\s*(?:each\b|/\s*(?:unit|pcs?)\b|per\s+(?:unit|pcs?|piece)\b)', line[g['b']:], _F)) and not re.search(r'\b(?:lorr|lori|truck|trailer)', line[g['a']:g['b']], _F):      # "cargo weight 8 ton", "2 boilers 25 ton each"
                busy.append((lo + g['a'], lo + g['b']))
                continue
            n = re.match(r'\s+(?:with|c/w|w/)\s+(?:tail\s*-?\s*(?:gate|lift)|canvas|canopy|crane|curtain)\b', line[g['b']:], _F)
            T.append((lo + g['a'], lo + g['b'] + (n.end() if n else 0), 'size', dict(g, text=line[g['a']:g['b'] + (n.end() if n else 0)])))
            busy.append((lo + g['a'], lo + g['b']))
        for m in _CARS.finditer(line):
            if free(lo + m.start(), lo + m.end()):
                T.append((lo + m.start(), lo + m.end(), 'size', {'a': 0, 'b': len(m.group(0)), 't': None, 'f': None, 'low': bool(L._LOW.search(m.group(0))), 'crane': bool(L._CRANE.search(m.group(0))), 'text': m.group(0)}))
                busy.append((lo + m.start(), lo + m.end()))
        if _ADDRESS.search(line):
            continue
        for m in _towns().finditer(line):
            if free(lo + m.start(), lo + m.end()):
                T.append((lo + m.start(), lo + m.end(), 'place', _name(m.group('o'))))
                busy.append((lo + m.start(), lo + m.end()))
    P, sure, odd = [], False, []
    for m in _MONEY.finditer(text):
        a, b = m.span()
        if not free(a, b):
            continue
        if re.match(r'\s*(?:%|kgs?\b|km\b|mm\b|cm\b|m\b|x\s*\d|am\b|pm\b|hrs?\b|hours?\b|days?\b|jam\b|hari\b|pax\b|pcs\b|units?\b|tan\b)', text[b:b + 12], _F) and not m.group('c'):
            continue
        before = text[max(0, a - 24):a]
        look = bool(re.search(r',\d{3}|\.\d\d$', m.group('v') or ''))
        if m.group('k') and not m.group('c'):
            continue
        v = float(m.group('v').replace(',', '')) if m.group('v') else round(float(m.group('k')) * 1000, 2)
        line = text[text.rfind('\n', 0, a) + 1:text.find('\n', b)]
        strong = bool(m.group('c') or m.group('d'))
        if not strong:
            if re.search(r'\d[/.-]\s?\Z|\b(?:no|ref|lot|jalan|job|code|po|inv)[ .:#-]*\Z|(?-i:[A-Z]{2})-?\Z', before, _F) or re.match(r'[/.-]\s?\d', text[b:b + 4]) or L._CODE.search(line) and L._CODE.search(line).start() <= a - (text.rfind('\n', 0, a) + 1) < L._CODE.search(line).end():
                if look:
                    odd.append(v)
                continue
            if not look:
                beside = 100 <= v <= 9999 and any(t[1] <= a and not text[t[1]:a].strip(' :=@-') and '\n' not in text[t[1]:a] for t in T)      # "10T subang kulim 1150 taiping 980"
                if not 60 <= v <= 30000 or not (beside or re.search(r'[:=@-]\s*$', before) or re.match(r'\s*(?:\n|$|/|per\b|nett?\b|one\s*way|sehala|only|sahaja|,|;|\.\s)', text[b:b + 12], _F)) or 2020 <= v <= 2035 and re.search(r'\b(?:jan|feb|mac|mar|apr|mei|may|jun|jul|ogos|aug|sep|okt|oct|nov|dis|dec)\w*\W*$|/\s*$', before, _F):
                    continue
                if _ADDRESS.search(line):
                    continue
        elif not v:
            continue
        P.append((a, b, 'price', (v, strong)))
        sure = sure or strong
    if sure:                                                                   # "RM" beside some: a number without it is a price only with ".00" or ","
        P = [p for p in P if p[3][1] or re.search(r',\d{3}|\.\d\d$', text[p[0]:p[1]])]
    n = 0
    while n < len(P):                                                          # "RM1,150 x 2 trips = RM2,300", "RM1,150 + 6% SST = RM1,219"
        m = re.match(r'\s*(?:nett?|each|per\s+trip|/\s*trip)?\s*(?:[x\u00d7*]\s*(?P<q>\d{1,2})\s*(?:trips?|nos?\.?|units?|lorr(?:y|ies)|loads?)?|\+\s*(?:SST|GST|tax)?\s*\d{1,2}\s*%\s*(?:SST|GST|tax)?)\s*[=:]\s*', text[P[n][1]:], _F)
        if m and n + 1 < len(P) and P[n + 1][0] == P[n][1] + m.end():
            P[n] = P[n][:3] + (P[n][3] + (int(m.group('q')) if m.group('q') else None, P[n + 1][3][0] if m.group('q') else None),)
            del P[n + 1]
        n += 1
    return ('' if odd else text), sorted(T + P, key=lambda t: t[0]), at      # (a figure that looks like a price and is none that is understood: nothing is said)


def _ends(text, T):
    """Two places with "to" between them are a trip; one after "from" is where it starts."""
    out, i = [], 0
    while i < len(T):
        a, b, k, v = T[i]
        if k != 'place':
            out.append(T[i])
            i += 1
            continue
        n = T[i + 1] if i + 1 < len(T) else None
        gap = text[b:n[0]] if n else ''
        s = _site(text[:a].split('\n')[-1], len(text[:a].split('\n')[-1]))
        s = text.rfind('\n', 0, a) + 1 + s
        s = a if i and s < T[i - 1][1] else s                                  # ("Kulim, Alor Setar": the place before it is no part of its name)
        full = re.sub(r'\s+', ' ', text[s:a] + ' ' + v).strip() if s < a else v
        if n and n[2] == 'place' and '\n' not in gap.strip(' '):
            m = re.match(rf'^\s*(?:to|ke|{_ARROW}|-)\s*(?P<n>[A-Z][\w&.\'’()/ -]{{1,60}}?)\s*[,-]?\s*$', gap, _F)
            slash = re.fullmatch(r'\s*/?\s*', gap) and re.match(r'(?:boiler|subang)', v, _F)
            if _WAY.match(gap) or slash or m and not re.search(r'\d{3}|\bRM\b', m.group('n')) and not L.sizes(m.group('n')) and not L._VEHICLE.search(m.group('n')):
                site = m.group('n').strip() + ', ' if m and not _WAY.match(gap) else ''
                out.append((s, n[1], 'ends', (full, site + n[3])))
                i += 2
                continue
        # "Subang to Example Mill": the second place is nobody's town, the words say that it is one
        m = re.match(rf"\s*(?:\bto\b|\bke\b|{_ARROW})\s*(?P<n>[A-Z][\w&.'’()-]*(?:\s+[A-Z(][\w&.'’()-]*){{0,5}})(?=\s*(?:[:,;.(\n]|$|-|=|@|\bRM|\b(?i:by|using|with|at|is|for|per|dengan)\b|\d))", text[b:b + 90])
        if m and not L._VEHICLE.search(m.group('n')) and not L.sizes(m.group('n')) and not re.search(r'\d{3}|\bRM\b', m.group('n')):
            out.append((s, b + m.end(), 'ends', (full, m.group('n').strip(' .,'))))
            i += 1
            while i < len(T) and T[i][0] < b + m.end():
                i += 1
            continue
        before = text[max(0, s - 30):s]
        kind = 'from' if _FROM.search(before.split('\n')[-1]) else 'to'
        out.append((s, b, kind, full))
        i += 1
    return out


def _parts(text):
    """The message in lines and sentences: [(begin, end)]."""
    out, a = [], 0
    for m in re.finditer(r'\n|;|(?<=[\w)%-])\.\s+(?=[A-Z\d(•*-])', text):
        out.append((a, m.start()))
        a = m.end()
    out.append((a, len(text)))
    return [(a, b) for a, b in out if text[a:b].strip()]


def _paired(text, T):
    """"10T/40ft: RM1150/RM1450", "1150/1450 (10T/40ft)": as many lorries as prices, one after the other: {where a price begins: its lorry}."""
    by, i = {}, 0
    runs = []
    while i < len(T):
        k = T[i][2]
        j = i + 1
        while j < len(T) and T[j][2] == k and k in ('size', 'price') and re.fullmatch(r'\s*(?:/|&|,|\|)\s*(?:RM\s*)?', text[T[j - 1][1]:T[j][0]], _F):
            j += 1
        runs.append((k, T[i:j]))
        i = j
    for (k, A), (q, B) in zip(runs, runs[1:]):
        if {k, q} != {'size', 'price'}:
            continue
        S, P = (A, B) if k == 'size' else (B, A)
        gap = text[A[-1][1]:B[0][0]]
        if len(P) < 2 or '\n' in gap or not re.fullmatch(r'[\s:=@()–-]*(?:rm|at|is|rate|price|trailer|lorry|\s)*[\s:=@()–-]*', gap, _F):
            continue
        G = [t[3] for t in S]
        if len(S) == 1 and len(P) == 2 and G[0]['t'] and G[0]['f'] and re.search(r'/|&', G[0]['text']):      # read as one lorry of 10T and 40ft
            w = re.split(r'\s*[/&]\s*', G[0]['text'], maxsplit=1)
            G = [dict(g[0], text=x) for x in w for g in [L.sizes(x)] if len(g) == 1]
        if len(G) == len(P):
            by.update({p[0]: g for p, g in zip(P, G)})
    return by


def _pairs(text, T):
    """[{price, its lorry, from, to, the words}], [the prices of something else] in the order of the message; None when a price has no lorry or a trip is not sure."""
    out, leave = [], []
    size = frm = to = None
    everywhere = next((t[3] for t in T if t[2] == 'from'), None)
    forced = _paired(text, T)
    pending, extra_head, full = [], '', 0
    for a, b in _parts(text):
        mine = [t for t in T if a <= t[0] < b]
        price = [t for t in mine if t[2] == 'price']
        toks = [t for t in mine if t[2] != 'price']
        said = text[a:b].strip()
        if not price:
            pending += toks
            if len({'size' if t[2] == 'size' else 'place' for t in toks if t[2] != 'from'}) == 2:
                full += 1
            if (L.EXTRA.search(said) or L._MORE_HEAD.match(said)) and len(said) <= 70 and not any(t[2] in ('ends', 'to') for t in toks):
                extra_head = said.strip(' :.-*•')
            elif any(t[2] in ('ends', 'to') for t in toks):
                extra_head = ''
            continue
        for t in pending:                                                      # the lines above it: "Subang to Kulim", "10T lorry:"
            if t[2] == 'size':
                size = t[3]
            elif t[2] == 'ends':
                frm, to = t[3][0], [t[3][1]]
            elif t[2] == 'to':
                to = [t[3]]
            else:
                frm = t[3]
        heads = [t for t in pending if t[2] == 'to']
        if len(heads) > 1 and _listed(text, heads):
            to = [t[3] for t in heads]
        own = {'size' if t[2] == 'size' else 'place' for t in toks if t[2] != 'from'}
        if full > 1 or full and out and len(own) == 2:                        # a line with a lorry and a place and no price among the others: one was not seen
            return None
        pending, full = [], 0
        first = len(price) > 1 and not any(t[0] < price[0][0] and t[2] != 'from' for t in toks)      # "RM 1,150 for 10T to Kulim, RM 980 for 10T to Taiping"
        has = {p[0]: [] for p in price}
        for t in toks:
            p = next((p for p in price if p[1] <= t[0] and re.fullmatch(r'\s*(?:/-|nett?|per\s+trip)?\s*\(\s*', text[p[1]:t[0]], _F)), None)      # "RM1150 (10T)"
            if p is None:
                p = (next((p for p in reversed(price) if p[1] <= t[0]), None) or price[0]) if first or len(price) == 1 else next((p for p in price if t[0] < p[0]), None)
            if p is None:
                if t[2] == 'from':
                    frm = t[3]
                    continue
                return None                                                   # a lorry or a place after the last price of the line
            has[p[0]].append(t)
        S = [t for t in toks if t[2] == 'size']
        if len(S) == 1 and len(price) > 1 and price[-1][1] <= S[0][0] and size is None:      # "Kulim 1150, Taiping 980 (10T, from Subang)"
            size = S[0][3]
            has = {k: [t for t in v if t is not S[0]] for k, v in has.items()}
        passed = {}
        other = bool(extra_head) and not any(t[2] in ('ends', 'to') for t in toks)
        for n, p in enumerate(price):
            lo = price[n - 1][1] if n else a
            hi = price[n + 1][0] if n + 1 < len(price) else b
            words = text[lo:hi] if len(price) == 1 else text[p[0]:hi] if first else text[lo:p[0]]
            after = re.split(r',\s|\n', text[p[1]:hi])[0]
            seg = has[p[0]]
            if n and price[n - 1][0] in passed:                                # "Kulim 10T old rate RM1,100 new rate RM1,150"
                seg = [t for t in passed[price[n - 1][0]] if not any(t[2] == x[2] for x in seg)] + seg
            none = _TOTAL.search(words) or _NOT_ONE.search(text[lo:p[0]] if first else words)
            if none or _IF.search(words):
                passed[p[0]] = seg if not first else []
                if not none:
                    leave.append((p, words))
                continue
            w = re.sub(r'\b(?:un)?loading\s+(?:at|from)\b', ' ', words, flags=_F)
            told = w if len(price) > 1 else re.sub(r'\b(?:un)?loading\s+(?:at|from)\b', ' ', text[lo:p[0]], flags=_F) + ' ' + re.split(r'\b(?:exclud\w*|includ\w*|not?\s+incl\w*|incl\.?|excl\.?|nett?)\b', text[p[1]:hi], maxsplit=1, flags=_F)[0]
            there = any(t[2] in ('ends', 'to') for t in seg)
            odd = L.EXTRA.search(told) or _FEE.search(told) or L._MACHINE.search(told) and not L._CARRIES.search(told)
            if not there and (odd or other and (n or extra_head)):
                other = True
                leave.append((p, (extra_head + ', ' if extra_head and not L.EXTRA.search(w) else '') + words))
                continue
            other = False
            S, E = [t for t in seg if t[2] == 'size'], [t for t in seg if t[2] in ('ends', 'to')]
            if p[0] in forced:
                S, size = [], forced[p[0]]
            if len(S) > 1:                                                     # "10T lorry … (max 8 ton)"
                S = [t for t in S if not re.search(r'\b(?:max(?:imum)?|up\s*to|limit(?:ed)?(?:\s+to)?|not\s+(?:more|over)\s+than)\s*[.:]?\s*$', text[:t[0]], _F)] or S
            if len({L.key(t[3]) or t[3]['text'].lower() for t in S}) > 1:
                return None                                                   # "10T or 12T RM …"
            many = len(E) > 1 and all(t[2] == 'to' for t in E[1:]) and _listed(text, E)
            if len(E) > 1 and not many:
                return None                                                   # "to Kulim then Taiping RM …"
            back = bool(_BACK.search(w + ' ' + after) and not re.search(r'\bfree|kosong|empty', w + after, _F))
            if not seg and n and not back and p[0] not in forced:
                return None                                                   # a price with nothing that says what for
            if S:
                size = S[-1][3]
            if E:
                to = [t[3][1] if t[2] == 'ends' else t[3] for t in E]
                frm = E[0][3][0] if E[0][2] == 'ends' else frm
            f = [t for t in seg if t[2] == 'from']
            if f:
                frm = f[-1][3]
            if size is None:
                return None
            m = re.match(r'\s*(?:/-|nett?)?\s*\(?\s*(?:(?:/|per\b)\s*(?:one\s+|1\s+|a\s+)?([a-z]+)|(sehari|sejam|daily|hourly)\b)', after, _F)      # ("RM1,150 (1 day)" is how long it takes)
            unit = L._unit(m.group(1) or {'daily': 'day', 'hourly': 'hour'}.get(m.group(2).lower(), m.group(2))) if m else ''
            for x in to or ['']:
                out.append({'p': p, 'g': size, 'from': frm or everywhere or '', 'to': x, 'back': back, 'unit': unit if unit in ('DAY', 'HOUR') else 'TRIP', 'qty': (p[3] + (None, None))[2], 'amount': (p[3] + (None, None, None))[3]})
        if any(t[2] in ('ends', 'to') for t in toks):
            extra_head = ''
    if not out or any(l['to'] for l in out) and not all(l['to'] or l['unit'] != 'TRIP' for l in out):
        return None
    return out, leave


def _listed(text, E):
    """"Kulim / Alor Setar", "Kulim, Alor Setar and Gurun": places with one price."""
    return all(re.fullmatch(r'\s*(?:/|,|&|\band\b|\bdan\b|\bor\b|\batau\b|,\s*and\b)\s*', text[a[1]:b[0]], _F) for a, b in zip(E, E[1:]))


def read(rows):
    """See above."""
    if not rows or not any(L.sizes(r.text) or _CARS.search(r.text) for r in rows):
        return None
    text, T, at = _tokens(rows)
    if not text or not any(t[2] == 'price' for t in T) or len(text) > 9000 or re.search(r'(?:\b(?:SGD|USD|EUR|IDR|THB|CNY|RMB|GBP|AUD)|[$\u20ac\u00a3\u00a5])\s*\d', text, _F):      # (another money: the general reader's)
        return None
    got = _pairs(text, _ends(text, T))
    if not got:
        return None
    lines, leave = got
    seen, out, used = {}, [], set()
    row = lambda a: max(i for i, x in enumerate(at) if x <= a)      # noqa: E731
    for l in lines:
        k = (L.key(l['g']) or l['g']['text'].lower(), L._clean_place(l['from']).lower(), L._clean_place(l['to']).lower(), l['unit'])
        v = l['p'][3][0]
        i = row(l['p'][0])
        if l['back'] and k in seen:
            seen[k]['back'] = v
            used.add(i)
            continue
        if k in seen:
            if abs(seen[k]['v'] - v) < .006:
                used.add(i)
                continue                                                      # said twice
            return None                                                       # two prices for one lorry and one trip: not understood
        g = l['g']
        out.append({'x': {'i': i, 'r': rows[i], 'unit': l['unit']}, 'name': L._said(g['text'], None, L._kind_in(g['text'])), 'key': L.key(g), 'g': g if g['t'] or g['f'] else None, 'v': v, 'back': None, 'amount': l['amount'], 'qty': l['qty'],
                    'from': _name(l['from']), 'to': _name(l['to']), 'route': '', 'said': '', 'words': '', 'note': '', 'own': True})
        seen[k] = out[-1]
        used.add(i)
    if len({bool(l['from']) for l in out}) > 1:
        f = next(l['from'] for l in out if l['from'])
        for l in out:
            l['from'] = l['from'] or f
    if len({l['to'].lower() for l in out if l['to']}) > 1 and not all(L._known(l['to']) or L._good(l['to']) for l in out if l['to']):
        return None
    tidy = lambda t: re.sub(r'\s+', ' ', _MONEY.sub(' ', t)).strip(' -:.,;(@=*•')      # noqa: E731
    return {'lines': out, 'extras': [], 'used': used, 'head': None, 'chat': True, 'leave': {round(p[3][0], 2): tidy(w) for p, w in leave}}
