"""BoilerMech 1D24 · one line of a quotation with a price for each size: "Ocean freight: USD 385 per 20'GP / USD 693 per 40'GP / USD 808
per 40'HC", "THC 20' RM 345, 40' RM 515", "Haulage RM 740/1,332/1,406 per 20'/40'/40'HC", "Penang: 3 ton RM 650, 10 ton RM 1,200".
It was read as one price, the first, and the others stood in its remark.

    prices(text)  -> {'name', 'prices': [(size, currency, value, the words after it)], 'tail', 'kind': 'box' | 'lorry'} or None when the
                     line is no such list

A size is a container's (20GP, 40', 40HC, LCL …) or a lorry's (3 ton, 10 ton, 40ft trailer). Pure functions, used by quote_text_read.py."""
import re

_F = re.I
_KIND = r"gp|dc|dv|std|hc|hq|high\s*-?\s*cube|ot|open\s*-?\s*top|fr|flat\s*-?\s*rack|rf|rh|reefer"
_BOX = re.compile(r"(?<![A-Za-wyz0-9.,])(?:\d\s*[x×]\s*)?(?P<n>20|40|45)\s*(?P<m>['’′´`]|-?\s*(?:ft|feet|foot|footers?)\b)?\s*-?\s*(?P<k>" + _KIND + r")?(?![A-Za-z0-9])\s*['’′]?"
                  r"(?:\s*(?:containers?|cntrs?|ctnrs?)\b)?", _F)
_ALSO = re.compile(r"\s*(?:/|&|and\b)\s*(?:40\s*['’′]?\s*)?(?:hc|hq)(?![A-Za-z0-9])['’′]?", _F)          # "40'GP/HC", "40'/40'HC": one price for both
_LCL = re.compile(r"(?<![A-Za-z0-9])lcl(?![A-Za-z0-9])", _F)
_TON = re.compile(r"(?<![A-Za-z0-9.,])(?P<n>\d{1,3}(?:\.\d)?)\s*-?\s*(?:tonners?|tonnes?|tons?|tan|t)(?![A-Za-z])(?P<w>\s*(?:lorry|lorries|lori|trucks?|trailers?|low\s*-?\s*(?:loader|bed)|side\s*loader|box\s*(?:van|lorry)|open\s*(?:lorry|truck))\b)?"
                  r"|(?<![A-Za-z0-9.,])(?P<f>40|45|20)\s*-?\s*(?:ft|feet|footer|['’′])\s*(?P<w2>trailers?|low\s*-?\s*(?:loader|bed)|flat\s*-?\s*bed|lorry|trucks?)\b", _F)
_BARE = re.compile(r"(?<![A-Za-z0-9.,])(20|40|45)(?=\s*[/&,]\s*(?:20|40|45)\b)|(?<=[/&,])\s*(20|40|45)(?![\d.,A-Za-z'’′])", _F)

_M_S = re.compile(r"\s*(?:nett?\.?|only)?\s*(?:/|\bper\b|\bfor\b|\ba\b|\beach\b|@|\(|\[|[-–—:=])?\s*(?:\b(?:per|for|each|a|one)\b)?\s*", _F)          # between a price and its size
_S_M = re.compile(r"[\s:=@\-–—)(\[\]|]*(?:(?:is|at|of|containers?|cntrs?|rates?|price)\b[\s:=@\-–—)(|]*)?", _F)                                      # between a size and its price
_PER = r"(?:(?:per\s+|/\s*|a\s+|an\s+)?(?:containers?|cntrs?|ctnrs?|box|unit|trip|sets?|days?|nights?|weeks?|hours?|hrs?|cbm|m3|w\s*/\s*m|rt|b\s*/\s*l|bl|shipments?|shpt|nett?|each|only)\b)"
_NEXT = re.compile(r"[\s/,;&|+)(\]\-–—•·]*(?:" + _PER + r"[\s/,;&|+)(\]\-–—•·]*){0,2}(?:(?:and|or|dan|atau)\b[\s:]*)?", _F)
_LIST = re.compile(r"[\s/,;&|+\-–—]*(?:(?:and|or)\b\s*)?", _F)                                                                                       # between the sizes, or the prices, of a list


def _label(m):
    k = re.sub(r'[\s-]+', '', (m.group('k') or '').lower())
    k = {'hq': 'HC', 'highcube': 'HC', 'hc': 'HC', 'dc': 'GP', 'dv': 'GP', 'std': 'GP', 'gp': 'GP', 'opentop': 'OT', 'ot': 'OT', 'flatrack': 'FR', 'fr': 'FR', 'reefer': 'RF', 'rh': 'RF', 'rf': 'RF'}.get(k, "'")
    return m.group('n') + k


def _sizes_of(t, both=False):
    """[(start, end, size, kind)] — the sizes named in a text. both: "40'/40'HC" is one, for the two of them."""
    out = []
    for m in _TON.finditer(t):
        out.append((m.start(), m.end(), re.sub(r'\s+', ' ', t[m.start():m.end()]).strip(), 'lorry'))         # as it is printed: "3T", "10 ton lorry"
    for m in _BOX.finditer(t):
        if (m.group('m') or m.group('k')) and not any(a <= m.start() < b for a, b, _, _ in out):
            lab, end = _label(m), len(t[:m.end()].rstrip())
            also = _ALSO.match(t, end) if both and lab in ("40'", '40GP') else None
            out.append((m.start(), also.end() if also else end, lab + '/40HC' if also else lab, 'box'))
    for m in _LCL.finditer(t):
        out.append((m.start(), m.end(), 'LCL', 'box'))
    if any(k == 'box' for _, _, _, k in out):
        for m in _BARE.finditer(t):                  # "per 20/40/40HC"
            g = 1 if m.group(1) else 2
            a, b = m.span(g)
            near = [x for x in out if x[3] == 'box' and (0 <= x[0] - b <= 3 or 0 <= a - x[1] <= 3)]
            if near and not any(x[0] < b and a < x[1] for x in out):
                out.append((a, b, m.group(g) + "'", 'box'))
        out.sort()
        for m in _BARE.finditer(t):                  # the one before a bare one just taken
            g = 1 if m.group(1) else 2
            a, b = m.span(g)
            if any(x[3] == 'box' and (0 <= x[0] - b <= 3 or 0 <= a - x[1] <= 3) for x in out) and not any(x[0] < b and a < x[1] for x in out):
                out.append((a, b, m.group(g) + "'", 'box'))
    return sorted(out)


def prices(text, money, table=False):
    """The line as a list of prices, one for each size. money: quote_text_read.money (the amounts of a text, with where they stand);
    table: the line is a row of a table of fees — a figure needs no currency there."""
    t = str(text or '')
    if len(t) > 260 or not table and re.search(r'[a-z\d][.!?]\s+[A-Z][a-z]+\s+[a-z]', t):
        return None                                  # (more than one sentence: read as sentences)
    for both, kind in ((False, 'box'), (True, 'box'), (False, 'lorry')):
        S = _sizes_of(t, both)
        L = [x for x in S if x[3] == kind]
        if len({x[2] for x in L}) < 2:
            continue
        masked = t
        for a, b, _, _ in S:
            masked = masked[:a] + '\u00a7' * (b - a) + masked[b:]
        M = [(a, b, cur, v) for cur, v, a, b in money(re.sub(r'(?<=\d)/(?=\d)|(?<=\u00a7)/|/(?=\u00a7)', ' ', masked)) if v >= 1]
        if len(M) != len(L) or not (table or any(c for _, _, c, _ in M)):
            continue
        got = _pairs(t, L, M)
        if not got:
            continue
        cur, out = '', []
        first = next((c for _, _, c, _ in M if c), '')
        ends = sorted([x[0] for x in L] + [x[0] for x in M] + [len(t)])
        for (_, _, lab, _), (_, b, c, v) in got:
            cur = c or cur or first
            out.append((lab, cur, v, t[b:next(e for e in ends if e >= b)].strip(' ,;|&')))
        if len({x[0] for x in out}) < len(out):
            continue
        a, b = min(L[0][0], M[0][0]), max(L[-1][1], M[-1][1])
        name = re.sub(r"(?:[\s:=@(\[/|–—-]|\b(?:per|for|at|is|are|rates?\s+(?:is|are))\b)+$", '', t[:a], flags=_F).strip(' .:;,-–—|')
        return {'name': name, 'prices': out, 'tail': t[b:].strip(' .,;:/|)-–—'), 'kind': kind}
    return None


def _pairs(t, S, M):
    """The sizes and the prices of a line two by two: price after price ("USD 385/20' USD 693/40'"), size before price, or a list of
    each ("20'/40'/40HC: 385/693/808"); None when they do not stand so."""
    n = len(S)
    fits = lambda rx, a, b: a <= b and bool(rx.fullmatch(t[a:b]))
    if all(M[i][0] < S[i][0] for i in range(n)) and all(S[i][0] < M[i + 1][0] for i in range(n - 1)):
        if all(fits(_M_S, M[i][1], S[i][0]) for i in range(n)) and all(fits(_NEXT, S[i][1], M[i + 1][0]) for i in range(n - 1)):
            return list(zip(S, M))
    if all(S[i][0] < M[i][0] for i in range(n)) and all(M[i][0] < S[i + 1][0] for i in range(n - 1)):
        if all(fits(_S_M, S[i][1], M[i][0]) for i in range(n)) and all(fits(_NEXT, M[i][1], S[i + 1][0]) for i in range(n - 1)):
            return list(zip(S, M))
    one = lambda L: all(fits(_LIST, L[i][1], L[i + 1][0]) for i in range(n - 1))
    if one(S) and one(M):
        a, b = (S, M) if S[-1][0] < M[0][0] else (M, S)
        gap = t[a[-1][1]:b[0][0]] if a[-1][1] <= b[0][0] else 'x' * 99
        if len(gap) <= 40 and not re.search(r'\d', gap) and (len(gap) <= 14 or re.search(r'\bper\b|:|\|', gap)):
            return list(zip(S, M))
    return None
