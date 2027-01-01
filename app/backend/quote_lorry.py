"""BoilerMech 1D45 · a haulier's quotation: one trip, and a price for each lorry.

    TRANSPORTATION : EXAMPLE TOWN, PERAK (PB0958)                  NO. | FROM  | TO           | DESCRIPTION | TYPE OF LORRY | UOM  | RATE
    a)  40 ft, below    1  TRIP  1,450.00                           1  | Klang | Example Town | Low loader  | 35T, 40ft     | TRIP | RM 3,300.00
        22T                                                                                    Cargo        | 20T, 40ft     | TRIP | RM 1,450.00
    Additional pick up point(s)   40ft   200.00                                                Additional pick up point(s)          RM   150.00

The general reader (quote_text_read.py) takes such a table fee by fee. Here the lorry is the fee, and its size stands in a column of its own, over two
lines, over the prices, or in a sentence; the trip stands in the title, in two columns, or in "From : … / To : …" under the first item.

    better(out, doc, rows) -> the general reading `out` with its lorries, its trip and its heading as this kind of paper writes them;
                              out itself when it is another kind of paper
    tidy(rec)              -> a quote record, whoever read it: the size is in the fee's name, the unit is the trip, the mode is the lorry
    sure(rec, text)        -> True when every price written in the text stands beside its own lorry: nothing is left to ask
Synthetic examples only."""
import copy
import functools
import re

_F = re.I | re.A

# ── a price ───────────────────────────────────────────────────────────────────────────────────────────────────────────
_NUM = r'\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{1,6}\.\d{2}|\d{2,6}'
_PER = r'(?:/-|nett?\b|(?:each|setiap)(?=\W*$)|(?:/\s*(?:per\s+)?|per\s+|each\s+)?(?:one\s+way\s+)?(?:trips?|way|lorry|lori|truck|trailer|load|journey|unit|point|location|place|hours?|hrs?|jam|days?|hari|nights?|malam|person|pax|orang|helper|worker|shipment|shpt|job|lot|sehala|setrip|sejam|sehari)\b)'
_PRICE = re.compile(rf'^[\s:=@|_—–-]{{0,3}}(?P<c>RM|MYR|R\s?M)?[\s.:]*(?P<v>{_NUM})\s*(?P<u>(?:{_PER}\W*){{0,2}})[\s.,|_*)]{{0,3}}$', _F)
_PAIR = re.compile(rf'^\W{{0,2}}(?:RM|MYR)?\s*(?P<v>{_NUM})\s+(?:RM|MYR)?\s*(?P<w>{_NUM})\W{{0,2}}$', _F)
_TAIL = re.compile(rf'^(?P<d>.*?[A-Za-z0-9)\'’].*?)(?:[\s.:=@_…·|—–-]*?)\s*(?P<c>\bRM|\bMYR|(?<=\.)RM)\s*(?P<v>{_NUM})\s*(?P<u>(?:{_PER}\W*){{0,2}})[\s.,)]*$', _F)
_DOTS = re.compile(rf'^(?P<d>.*?[A-Za-z0-9)\'’].*?)\s*(?:\.{{3,}}|…+|_{{3,}}|-{{3,}}|\s[:=–-]\s|:\s)\s*(?P<c>)(?P<v>\d{{1,3}}(?:,\d{{3}})+(?:\.\d{{2}})?|\d{{2,6}}\.\d{{2}})\s*(?P<u>(?:{_PER}\W*){{0,2}})[\s.,)]*$', _F)
_ONLY_RM = re.compile(r'^\W*(?:RM|MYR|R\s?M)\W*$', _F)
_NO_PRICE = re.compile(r'^\W*(?:(?:RM|MYR)\s*)?(?:[-\u2013\u2014]+|t\.?\s?b\.?\s?[acd]\.?|n\s?/?\s?a|nil|to\s*be(?:\s*(?:advised|confirmed|quoted|determined))?|advised|confirmed|(?:up)?on\s+request|(?:up)?on|request'
                       r'|p\.?\s?o\.?\s?a\.?|(?:please\s+)?call|by\s+quotation|case\s+by\s+case|(?:to\s+)?quote(?:d)?\s+separately|price\s+on\s+application|not\s+(?:available|applicable|quoted)|no\s+(?:quote|rate|price|service)|pending|later)\W*$', _F)      # the price is open

# ── the size of a lorry ───────────────────────────────────────────────────────────────────────────────────────────────
_MEASURE = re.compile(r"(?<![A-Za-z\d.])(?<!\d,)(?P<n>\d{1,3}(?:\.\d)?)\s*-?\s*(?:(?P<t>(?:metric\s+)?(?:tonners?|tonnes?|tons?|tan|mt|t))(?![A-Za-z])|(?P<f>(?:footers?|feet|foot|fts?|kaki)(?![A-Za-z])|['’′`´]{1,2}))", _F)
_LOWS = r'low(?:er)?\s*-?\s*(?:loader|bed(?:d?er)?|boy)s?|lo\s*-\s*(?:loader|bed)s?|l\s*/\s*loaders?'      # 1D53 (asked): every way a low loader is written; "Low boy 45ft" was read as "Lorry 45ft"
_CAR = r'(?:lorr(?:y|ies)|lori|trucks?|trailers?|treler|' + _LOWS + r'|prime\s*-?\s*movers?|movers?|vans?|hiab|with\s+crane|crane|tippers?|tankers?|(?:self|side)\s*-?\s*(?:loader|lifter)s?|tilt\s*-?\s*(?:tray|bed)s?|car\s*carriers?|(?:step|drop)\s*-?\s*decks?|(?:\d{1,2}\s*-?\s*)?wheelers?)'
_BODY = r'(?:flat\s*-?\s*beds?|curtain(?:\s*-?\s*sid(?:er|ed|e))?|side\s*-?\s*curtain|sid(?:er|ed)|taut\s*-?\s*liner|box|canvas|canopy|open|cargo|rigid|wing(?:\s*van)?|general|covered|platform|side\s*-?\s*loader|loader|extendable|step\s*-?\s*deck|tail\s*-?\s*(?:gate|lift)|normal|standard|air\s*-?\s*ride|bonded|refrigerated|chiller|multi\s*-?\s*axles?|modular|hydraulic|high\s*-?\s*(?:fence|side)[ds]?|closed|enclosed|panel|extended|telescopic|flat\s*-?\s*(?:deck|top))'
_GLUE = r"(?:below|under|max(?:imum)?\.?|up\s*to|not\s+(?:more|exceeding)\s+than?|exceed(?:ing)?|cap(?:acity)?\.?|less\s+than|load(?:ing)?|weight|length|long|body|type|with|and|or|size|tonnage|gross|gvw|bdm)"
_BETWEEN = re.compile(rf"^(?:[\s,/()&;:.+<≤|_x\u00d7–—-]|(?<=\()[LWHP](?=\))|{_CAR}\b|{_BODY}\b|{_GLUE}(?![A-Za-z]))*$", _F)
NO_LENGTH = (41, 42, 43, 44, 46, 47, 49)                                       # no lorry is so long: a 40 or a 45 of a scan
_LEFT = re.compile(rf"(?:(?:{_CAR}|{_BODY}|below|under|max\.?|<|≤)(?:[\s,/()&:-]+|$))+$", _F)
_RIGHT = re.compile(rf"^(?:[\s,/&-]*(?:{_CAR}|{_BODY})(?![A-Za-z]))+", _F)
_PIECE = re.compile(rf"^(?:[\s,/()&;:.+<≤'’′|x–—-]|(?:low|side|flat|bed|tail|lift|gate|prime|step|deck|mover)(?![A-Za-z])|\d{{1,3}}(?:\.\d)?|{_CAR}\b|{_BODY}\b|{_GLUE}(?![A-Za-z])|(?:metric\s+)?(?:tonners?|tonnes?|tons?|tan|mt|t|footers?|feet|foot|fts?|kaki)(?![A-Za-z]))+$", _F)
_VEHICLE = re.compile(rf'\b{_CAR}\b', _F)
_LOW = re.compile(r'\b(?:' + _LOWS + r')\b', _F)
_CRANE = re.compile(r'\bhiab\b|\b(?:lorry|lori|truck)\s*-?\s*(?:with\s*)?crane\b|\bcrane\s*-?\s*(?:lorry|truck)\b|\bwith\s+crane\b', _F)

_ROADS = re.compile(r'\b(?:lorr(?:y|ies)|lori|trucks?|trailers?|treler|low\s*-?\s*(?:loader|bed)s?|transport(?:ation)?|pengangkutan|haulage|deliver(?:y|ies)|trips?|sehala)\b', _F)
_OTHER = re.compile(r'\b(?:ocean|sea\s*-?\s*freight|vessels?|voyage|bill\s+of\s+lading|b\s*/\s*l|h?bl\s+fee|thc|lcl|fcl|cfs|air\s*-?\s*freight|awb|baf|caf|consol\w*|barges?|lct|landing\s+craft|customs?\s+(?:clearance|declaration|forwarding)|k[1289]\s+(?:form|declaration)'
                    r'|(?:20|40|45)\s*[\'’]?\s*(?:gp|dc|dv|hc|hq|rf|ot|fr)|containers?|cbm|m3|w\s*/\s*m|per\s+kg|freight\s+charges?)\b', _F)
# hired with a lorry, but no lorry: "Kren 25 tan", "Forklift 3 ton"
_MACHINE = re.compile(r'\b(?:(?<!lorry )(?<!lori )(?<!truck )(?:cranes?|kren)(?!\s*-?\s*(?:lorr|lori|truck))|fork\s*-?\s*lifts?|excavators?|jengkaut|back\s*-?\s*hoes?|gen\s*-?\s*sets?|generators?|rollers?|winch(?:es)?|chain\s*blocks?|(?:man|scissor|sky)\s*-?\s*lifts?|jacks?|riggers?|rigging)\b', _F)
_CARRIES = re.compile(r'\b(?:lorr(?:y|ies)|lori|trucks?|trailers?|treler|low\s*-?\s*(?:loader|bed)s?|hiab|transport\w*|deliver\w*|haul\w*)\b', _F)
# charged only when it happens: another stop, waiting, a night, hands, a cancelled trip
EXTRA = re.compile(r'\b(?:add(?:itional|\'?l)?\s+(?:(?:pick|drop|deliver|point|stop|location|trip|labou?r|charge|collection|unload|load)\w*)|additional|extra|tambahan|multi\s*-?\s*(?:drop|point|stop)|over\s*-?\s*night|bermalam|waiting|menunggu|stand\s*-?\s*by|detention|demurrage'
                   r'|labou?rs?|helpers?|attendants?|kelindan|manpower|cancel\w*|pembatalan|over\s*-?\s*time|sundays?|public\s+holidays?|weekends?|night\s+deliver\w*|after\s+office|re-?\s*deliver\w*|return\s+empty|if\s+(?:any|required|applicable|incurred)|optional|jika\s+(?:ada|perlu)|surcharge)\b', _F)
_CHARGE = re.compile(r'\b(?:(?:un)?loading|toll|permit|escort|police|charges?|fees?|packing|lashing|securing|insurance|handling|storage|rigg\w*|weekend|deliver(?:y|ies))\b', _F)
_MORE_HEAD = re.compile(r'^\W*(?:additional|extra|other|optional|add\s*-?\s*on|tambahan|caj\s+(?:tambahan|lain))(?:\s+(?:charges?|items?|services?|costs?|caj))?(?:\s*\([^)]*\))?[\s:;.–—-]*$', _F)

# ── the headings of the table ─────────────────────────────────────────────────────────────────────────────────────────
_ROLES = (
    ('no', r'(?:no|bil|item|s\s*/?\s*n|sr|#)(?:\s*no)?\.?'),
    ('back', r'(?:.*\b(?:return|round|two\s*-?\s*way|2\s*-?\s*way|pergi\s+balik)\b.*)'),
    ('amount', r'(?:(?:sub\s*-?\s*)?total|amount|jumlah|nett?)(?:\s+(?:amount|price|charges?|rate|cost|harga))?(?:\s*\(?\s*(?:rm|myr)\s*\)?)?'),
    ('rate', r'(?:.*\b(?:rates?|prices?|charges?|cost|harga|kadar|caj|tariff|sehala|one\s*way)\b.*|\(?(?:rm|myr)\)?|\(?(?:rm|myr)\)?\s*(?:/|per)\s*trip|per\s+trip)'),
    ('size', r'(?:(?:types?|mode)\s+of\s+transport|transport\s+types?|dimensions?.*|.*\b(?:lorr(?:y|ies)|lori|trucks?|vehicles?|trailers?|kenderaan|tonnage|capacity|kapasiti|length|panjang|transporters?|load\s*size|equipment)\b.*|size|type|jenis|weight|tons?|ton(?:ne)?s?|max\.?\s*(?:load|weight).*)'),
    ('route', r'(?:route|routing|laluan|journey|trip\s+from.*|from\s*(?:-|–|/|to|→|>)+\s*to|destination\s+from\s*/?\s*to)'),
    ('from', r'(?:from|origin|ex|dari|collection|pick\s*-?\s*up|loading)(?:\s*(?:at|point|place|location|address|from))?(?:\s*\(.*\))?'),
    ('to', r'(?:to|destinations?|deliver(?:y|ed)?|ke|destinasi|unloading|drop(?:\s*-?\s*off)?|locations?|lokasi|places?|areas?|towns?|site)(?:\s*(?:to|at|point|place|location|address))?(?:\s*\(.*\))?'),
    ('state', r'(?:state|negeri|region|province|zone)'),
    ('qty', r'(?:qty|quantity|kuantiti|nos?\.?\s*of\s*(?:trips?|lorr\w+)|trips?)\.?'),
    ('unit', r'(?:unit|uom|u\s*/?\s*o\s*/?\s*m|basis|per|unit\s+of\s+\w+)\.?'),
    ('note', r'(?:remarks?|notes?|catatan|comments?)'),
    ('desc', r'(?:descriptions?(?:\s+of\s+\w+)?|particulars?|service(?:s|\s+type)?|details?|butiran|perkara|keterangan|scope.*|cargo|goods)'))
_ROLE_RX = [(k, re.compile(r'^\W*' + p + r'\W*$', _F)) for k, p in _ROLES]


def _role(t):
    t = re.sub(r'\s+', ' ', str(t or '')).strip()
    return next((k for k, rx in _ROLE_RX if rx.match(t)), '') if t and len(t) <= 44 else ''


def _value(t):
    t = str(t or '').replace(' ', '')
    m = re.fullmatch(r'(\d{1,3}(?:[.,]\d{3})*|\d+)[.,](\d{1,2})', t)
    if m:
        return float(re.sub(r'[.,]', '', m.group(1)) + '.' + m.group(2))
    return float(re.sub(r'[.,]', '', t))


def _mend(t):
    """The slips of a scan in a cell with a lorry's size: "24 ft, below LOT" → 10T, "207, 40ft" → 20T, 40ft, "Aoft" → 40ft, "ST" → 5T."""
    s = re.sub(r'(?<![\w.])[lIi|]\s?(?=[0O]\s?T\b)', '1', str(t or ''))          # "l0T"
    s = re.sub(r'(?<=[a-z])(?=\d{1,2}\s?(?:tan|tons?|tonnes?|kaki|ft|T)\b)', ' ', s)                                # "Lori10tan"
    s = re.sub(r'(?<![\w.])[iIl|](?=\d\s?(?:[il]f|f[tl]|ft)\b)', '1', s)         # "i7if"
    s = re.sub(r'(?<=\d)\s?(?:[il]f)\b', 'ft', s)
    s = re.sub(r'(?<=[,/T])(\s?[12]) (?=\d\s?(?:f[tl]|feet)\b)', r'\1', s)       # "5T,1 7ft"
    s = re.sub(r'(?<![\w.])[Aa4][oO0]\s[il]t\b', '40 ft', s)                    # "AO it,"
    s = re.sub(r'(?<=\d)\s?[li]on\b', ' ton', s)                                # "3 lon"
    s = re.sub(r'(?<![\w.])St(?=\s*[,/]\s*\d)', '5T', s)
    s = re.sub(r'(?<![\w.])[S5][Tti1lI]\s?,\s?(?=1[678]\s?(?:ft|FT)\b)', '5T, ', s)      # "Si, 17ft": a lorry of 17 ft is one of 5 tons
    s = re.sub(r'\b(Lori|Lorry)\s*[iIl|t]\s*(?=(?:tan|ton)\b)', r'\1 1 ', s)
    s = re.sub(r'(?<=\d)(?=(?:tan|ton|kaki|footer)\b)', ' ', s)
    s = re.sub(r'(?<![\w.])[lIL|1][Oo0]\s?T\b', '10T', s)
    s = re.sub(r'(?<![\w.])2[Oo]\s?T\b', '20T', s)
    s = re.sub(r'(?<=\d)\s?[hb]t\b', 'ft', s)                                  # "17ht"
    s = re.sub(r'(?<![\w.])[Aa4][oO0]\s?tt\b', '40ft', s)                     # "Aott"
    s = re.sub(r'(?<![\w.])([24])[oO]0(?=\s?(?:ft|FT|feet)\b)', r'\g<1>0', s)   # "4O0ft"
    s = re.sub(r'(?<![\w.])A?[Aa4][oO0](?=\s?FT\b)', '40', s)                 # "AOFT TRAILER", "A40FT"
    s = re.sub(r'(?<![\w.])(?!40\s?f)[Aa4][oO0]\s?(?=f[tl]\b|foot|feet|kaki|\'|’)', '40 ', s)
    s = re.sub(r'(?<![\w.])2[oO]\s?(?=f[tl]\b|foot|feet|kaki|\'|’)', '20 ', s)
    s = re.sub(r'(?<=\d)\s?f[l1]\b', ' ft', s)
    s = re.sub(r'(?<![\w.])(20|40|45)\s?F(?:\s+[l|I1])?\s+(?=TRAILER\b)', r'\1FT ', s)      # "40F l TRAILER"
    s = re.sub(r'^\W*[/|!IlLiJj\\]\s?(?=ton\b)', '1 ', s)                       # "/ton", "iton"
    s = re.sub(r'(?<![\w.])([1358])[1Il](?=\s*,\s*1[0-9]\s?(?:ft|FT|feet)\b)', r'\1T', s)      # "51, 17ft": no lorry of 17 ft carries 51 tons
    s = re.sub(r'(?<=T, )(\d{2})\s?f(?=\W*$)', r'\1ft', s)                      # "5T, 17f"
    s = re.sub(r'(?<=\dT, )(11|14|17|20|24|40|45)\s?[)\]}]?\W*$', r'\1ft', s)      # "20T, 40)"
    s = re.sub(r'(?<![\w.])(\d{1,2})\s?r(?=\W*$)', r'\1T', s)                    # "20r" ("20 f" can be both)
    s = re.sub(r'(?<![\w.])[lI|]\s?T\b', '1T', s)
    s = re.sub(r'(?<![\w.])S\s?T\b(?!\s*\d{4})', '5T', s)
    s = re.sub(r'(?<![\w.])B\s?T\b', '8T', s)
    s = re.sub(r"(?<![\w.])(\d{1,2})[7?](?=\s*[,./]?\s*(?:\d{2}|[Aa4][oO0])\s*(?:ft|feet|'))", r'\1T', s)       # "37, 15ft"
    s = re.sub(r'\((1|3|5|8|10|12|15|20|25|30|35|40)[7?]\)', r'(\1T)', s)      # "Rawang - Kulim (107)"
    s = re.sub(r'(?<=\bbelow )(\d{1,2})[7?]\b(?!\s*(?:T|ton))', r'\1T', s, flags=re.I)
    return s


def _body(w):
    import quote_loads
    return quote_loads.hard_of(w)


def sizes(text):
    """The lorries a text names: [{'a', 'b' (where), 't' tonnes, 'f' feet, 'low', 'crane'}]. "40 ft, below 22T" is one, "3T 5T 10T" are three."""
    s, out = str(text or ''), []
    for m in _MEASURE.finditer(s):
        n = float(m.group('n'))
        kind = 't' if m.group('t') else 'f'
        p = out[-1] if out else None
        near = p is not None and _BETWEEN.match(s[p['b']:m.start()])
        if near and kind == 't' and p.get('t') and (re.search(r'\b(?:crane|hiab)\W*(?:of\s*)?$', s[p['b']:m.start()], _F) or re.match(r'\s*(?:crane|hiab)\b', s[m.end():], _F)) and n < p['t']:
            p['b'], p['lift'] = m.end(), True                                 # "lorry 10 ton with 5T crane": what its crane lifts
            continue
        if near and kind == 'f' and p.get('f') is not None and re.search(r'[x\u00d7]\s*$', s[p['b']:m.start()], _F):
            p['b'] = m.end()                                                  # "24ft x 8ft x 8ft": the deck's width and height
            continue
        if kind == 't' and not .5 <= n <= 120 or kind == 'f' and not 8 <= n <= 90 or kind == 'f' and '.' in m.group('n'):
            continue
        feet, tons = (p.get('f'), n) if near and kind == 't' else (n, p.get('t')) if near else (None, None)
        if near and p.get(kind) is None and not (feet and tons and feet >= 40 and tons < 10 and not s[p['b']:m.start()].strip()):      # ("40 ft 3 ton" are the lorries of two rows)
            p[kind], p['b'] = n, m.end()
        elif near and (p[kind] == n or re.search(r'(?:max|below|under|up\s*to|<|≤|cap)\w*\W*$', s[p['b']:m.start()], _F)):
            p['b'] = m.end()
        else:
            out.append({'a': m.start(), 'b': m.end(), 't': None, 'f': None, kind: n})
    for i, g in enumerate(out):
        lo, hi = out[i - 1]['b'] if i else 0, out[i + 1]['a'] if i + 1 < len(out) else len(s)
        m = _LEFT.search(s[lo:g['a']])
        if m:
            g['a'] = lo + m.start()
        m = _RIGHT.match(s[g['b']:hi])
        if m:
            g['b'] += m.end()
        if s[g['a']:g['b']].count('(') > s[g['a']:g['b']].count(')') and re.match(r'\s*\)', s[g['b']:hi]):
            g['b'] += re.match(r'\s*\)', s[g['b']:hi]).end()
            m = _RIGHT.match(s[g['b']:hi])
            if m:
                g['b'] += m.end()
        w = s[g['a']:g['b']]
        g['body'] = _body(w)
        g['low'], g['crane'] = bool(_LOW.search(w)), bool(_CRANE.search(w)) or bool(g.pop('lift', False))
    return out


_NUM_OF = lambda v: format(v, 'g')      # noqa: E731


def _ident(l):
    """One lorry of a table: "10T open" and "10T box" of one paper are two (1D53)."""
    import quote_loads
    soft = quote_loads.soft_of(l.get('name'))
    return (l.get('key') + ' ' + soft if soft else l.get('key')) if l.get('key') else str(l.get('name') or '').lower()


def key(g):
    """The lorry as the rest of the system calls it (quote_loads.vehicle_of): '10T', '40ft', '40ft low loader'."""
    f, t = g.get('f'), g.get('t')
    size = _NUM_OF(f) + 'ft' if f in (40, 45) else _NUM_OF(t) + 'T' if t else _NUM_OF(f) + 'ft' if f else ''
    return ' '.join(x for x in (size, 'low loader' if g.get('low') else 'crane' if g.get('crane') else g.get('body') or '') if x)


def _said(text, g=None, kind=''):
    """The lorry's name as printed, tidied: "Lorry 40 ft, below 22T", "Low loader 35T, 40ft", "45ft trailer (max 15 ton)"."""
    w = re.sub(r'\s+', ' ', text[g['a']:g['b']] if g else text).strip(' ,;:-–—|_/&.')
    if w.count('(') != w.count(')'):
        w = w.replace('(', ' ').replace(')', ' ') if w.count('(') + w.count(')') == 1 else w
    w = re.sub(r'\s*,\s*', ', ', re.sub(r'\s+', ' ', w)).strip(' ,')
    w = re.sub(rf'\b({_CAR})(?:\s+(?:size|type))?\s*[:–-]\s*(?=\d)', r'\1 ', w, flags=_F)      # "Lorry : 10 ton, 24 ft"
    if w.isupper() and len(re.findall(r'[A-Z]{3,}', w)):
        w = re.sub(r'[A-Z]{2,}', lambda m: m.group(0).lower() if m.group(0) not in ('FT', 'MT', 'HIAB') else m.group(0).lower() if m.group(0) == 'FT' else m.group(0), w)
    for a, b in ((r'\btan\b', 'ton'), (r'\bkaki\b', 'ft'), (r'\btreler\b', 'trailer'), (r'\blori\b', 'lorry'), (r'\bFT\b', 'ft')):
        w = re.sub(a, b, w, flags=_F if a != r'\bFT\b' else 0)
    if not _VEHICLE.search(w) and not (kind != 'low' and kind != 'crane' and re.match(r'(?:\d[\w\s,]{1,14}\s)?(?:curtain\s*-?\s*sid(?:e|er|ed)|flat\s*-?\s*bed)', w, _F)):
        w = {'low': 'Low loader ', 'crane': 'Lorry crane ', 'cargo': 'Cargo lorry '}.get(kind, 'Lorry ') + w
    elif kind == 'low' and not _LOW.search(w):
        w = 'Low loader ' + w
    elif kind == 'crane' and not _CRANE.search(w):
        w = 'Lorry crane ' + re.sub(r'\b(?:lorry|crane)\b\s*', '', w, flags=_F)
    return (w[:1].upper() + w[1:])[:120]


def _kind_in(t):
    return 'low' if _LOW.search(t) else 'crane' if _CRANE.search(t) or re.fullmatch(r'\W*(?:with\s+)?crane\W*', t, _F) else 'cargo' if re.search(r'\bcargo\b', t, _F) and len(t) <= 24 else ''


# ── the table: its headings, its prices ───────────────────────────────────────────────────────────────────────────────
def _over(a, b):
    return min(a['x1'], b['x1']) - max(a['x0'], b['x0'])


def _mid(c):
    return (c['x0'] + c['x1']) / 2


_HEAD1 = (r'(?:pick\s*-?\s*up(?:\s+point)?|drop\s*-?\s*off(?:\s+point)?|loading|unloading|from|to|origin|destination|deliver(?:y|ed)(?:\s+to)?|location|description|particulars?|remarks?'
          r'|(?:types?\s+of\s+)?lorry(?:\s+(?:sizes?|types?))?|capacity|tonnage|vehicle|size|uom|u\.o\.m\.?|unit(?:\s+(?:price|rate))?|qty|quantity|(?:rate|price|amount|charges?|total)(?:\s*\((?:rm|myr)\)|\s+(?:rm|myr))?|no\.?|item)')
_HEADS, _ALL_HEADS = re.compile(_HEAD1 + r'(?=\s|$)', _F), re.compile(rf'{_HEAD1}(?:\s+{_HEAD1}){{2,}}', _F)
_BOTH_HEADS = re.compile(rf'({_HEAD1})\s+({_HEAD1})', _F)


def _apart(cells):
    """Two headings that stand close are one cell of the page ("NO. DESTINATION", "UOM RATE"): one cell each."""
    out = []
    for c in cells:
        parts = list(_HEADS.finditer(c['t'])) if len(c['t'].split()) > 2 and _ALL_HEADS.fullmatch(c['t'].strip()) else []      # "DELIVERY DESCRIPTION Capacity UOM"
        if len(parts) > 2 and len({_role(p.group(0)) for p in parts}) == len(parts):
            at = lambda n: c['x0'] + (c['x1'] - c['x0']) * n / len(c['t'])      # noqa: E731, B023
            out += [dict(c, t=p.group(0).strip(), x0=at(p.start()), x1=at(p.end())) for p in parts]
            continue
        w = c['t'].split()
        cut = next((k for k in range(1, len(w)) if _role(' '.join(w[:k])) and _role(' '.join(w[k:])) and _role(' '.join(w[:k])) != _role(' '.join(w[k:]))), 0) if not _role(c['t']) and 1 < len(w) <= 5 else 0
        if cut:
            a = len(' '.join(w[:cut])) / max(1, len(c['t']))
            x = c['x0'] + (c['x1'] - c['x0']) * a
            out += [dict(c, t=' '.join(w[:cut]), x1=x - 1), dict(c, t=' '.join(w[cut:]), x0=x + 2)]
        else:
            out.append(c)
    return out


_HEAD_WORDS = ('from', 'origin', 'destination', 'loading', 'unloading', 'pick up', 'delivery', 'description', 'capacity', 'type of lorry', 'lorry', 'lorry size', 'vehicle', 'rate (rm)', 'price', 'unit price', 'amount', 'route', 'journey', 'remarks')


def _headed(cells):
    """The cells of a heading as a scan gives them: "Capaci" is capacity."""
    import difflib
    out = []
    for c in cells:
        if len(_apart([c])) > 1:                                               # "No. Loading" are two
            out.append(c)
            continue
        w = re.sub(r'[^a-z() ]', '', c['t'].lower()).strip()
        near = difflib.get_close_matches(w, _HEAD_WORDS, 1, .78) if len(w) >= 4 and not _role(c['t']) else ['uom'] if re.fullmatch(r'[uyvjwa][o0c][mn]', w) and not _role(c['t']) else []
        out.append(dict(c, t=near[0]) if near else c)
    return out


def _under_two(c, rows, i):
    """"Type of lorry RATE (RM)" that stands over two columns is two headings: [cell, cell], else [the cell]."""
    m = _BOTH_HEADS.fullmatch(c['t'].strip())
    if not m or _role(m.group(1)) == _role(m.group(2)) or not {_role(m.group(1)), _role(m.group(2))} <= {'size', 'unit', 'rate', 'amount'}:
        return [c]
    below = sorted((d for r in rows[i + 1:i + 14] if r.page == rows[i].page and r.src == rows[i].src and r.y - rows[i].y < 150 for d in r.cells if _over(d, c) > 0 and d['x0'] > c['x0'] - 60), key=lambda d: d['x0'])
    if len(below) < 4:
        return [c]
    left = [d for d in below if d['x0'] < below[0]['x0'] + 25]
    right = [d for d in below if d['x0'] > max(x['x1'] for x in left)]
    if len(left) + len(right) != len(below) or min(len(left), len(right)) < 2:
        return [c]
    x = min(d['x0'] for d in right) - 2
    return [dict(c, t=m.group(1), x1=min(x - 1, c['x1'])), dict(c, t=m.group(2), x0=x, x1=max(x + 5, c['x1']))]


def _heading(rows, i):
    """The headings that begin on row i, one, two or three rows of them ("Type of" over "Lorry", "DESTINATION" over FROM and TO):
    {'cols': [{'k', 't', 'x0', 'x1'}], 'end': the first row after them} or None."""
    r, more = rows[i], 0
    if len(r.cells) == 1 and _role(r.cells[0]['t']):                          # "RATE" half a line over "DESCRIPTION", "(RM)" half a line under it
        r = copy.copy(r)
        for q in rows[i + 1:i + 3]:
            if q.page != r.page or q.src != r.src or not 0 <= q.y - r.y <= 10 or not all(_role(c['t']) for c in q.cells) or any(_over(c, d) > 0 for c in q.cells for d in r.cells):
                break
            r.cells, more = sorted(r.cells + q.cells, key=lambda c: c['x0']), more + 1
    here = _headed(r.cells) if r.ocr and sum(1 for c in r.cells if _role(c['t']) or _role(c['t'].replace(' ', ''))) >= 2 else r.cells      # ("DESC RIPTION")
    if len(here) >= 2:
        here = [d for c in here for d in _under_two(c, rows, i)]
    if len(here) < 2 or not sum(1 for c in here if _role(c['t'])) >= max(1, len(here) * .4):
        return None
    cols, end = [dict(c, y=r.y) for c in _apart(here)], i + 1 + more
    for q in rows[end:end + 3]:
        if q.page != r.page or q.src != r.src or not 0 <= q.y - rows[end - 1].y <= 22 or any(_PRICE.match(c['t']) and not re.fullmatch(r'\W*(?:rm|myr)\W*', c['t'], _F) and re.search(r'\d{3}|\.\d\d', c['t']) for c in q.cells) or sizes(q.text):
            break
        words = [c for c in q.cells if _role(c['t']) or re.fullmatch(r'\W*(?:lorry|lori|truck|rate|price|charges?|trip|\(?(?:rm|myr)\)?|size|type|of|point|from|to|up|off|place|location|address|/|\W)+\W*', c['t'], _F)]
        if len(words) < max(1, len(q.cells) * .6) or any(len(re.findall(r'[A-Za-z]', c['t'])) >= 8 and not re.search(r'\b(?:lorr(?:y|ies)|truck|rates?|prices?|charges?|trips?|sizes?|types?|capacity|location|destination|address|place|description|unit)\b', c['t'], _F)
                                                                for c in q.cells if not any(c is w for w in words)):      # "Example Mill, Kulim, | per | RM": the first line of the first row
            break
        for c in _apart(q.cells):
            on = [k for k in cols if _over(c, k) > .3 * min(c['x1'] - c['x0'], k['x1'] - k['x0'])]
            if len(on) == 1 and not (_role(on[0]['t']) in ('to', 'route') and _role(c['t']) in ('from', 'to')):
                on[0]['t'] += ' ' + c['t']
                on[0]['x0'], on[0]['x1'] = min(on[0]['x0'], c['x0']), max(on[0]['x1'], c['x1'])
            else:
                if len(on) == 1 and _role(c['t']) in ('from', 'to'):
                    on[0]['over'] = True                                  # "DESTINATION" over FROM and TO
                cols.append(dict(c, y=q.y))
        end += 1
    up = rows[i - 1] if i else None
    if up is not None and up.page == r.page and up.src == r.src and 0 < r.y - up.y <= 15 and all(re.fullmatch(r'\W*(?:pick|drop|load(?:ing)?|unload(?:ing)?|types?|of|unit|lorry|rate|price|delivery|collection|\s)+\W*', c['t'], _F) for c in up.cells):
        for c in up.cells:
            on = [k for k in cols if _over(c, k) > .3 * min(c['x1'] - c['x0'], k['x1'] - k['x0'])]
            if len(on) == 1 and _role(c['t'] + ' ' + on[0]['t']):
                on[0]['t'] = c['t'] + ' ' + on[0]['t']
                on[0]['x0'], on[0]['x1'] = min(on[0]['x0'], c['x0']), max(on[0]['x1'], c['x1'])
            elif not on and _role(c['t']):                                     # "Unit Price" stands a little higher than the others
                cols.append(dict(c, y=r.y))
    ends = {_role(c['t']): c for c in cols if c['y'] > r.y and _role(c['t']) in ('from', 'to')}
    if len(ends) == 2:                                                        # "DESTINATION" stands between the two it is the heading of
        for c in cols:
            if c['y'] <= r.y and _role(c['t']) in ('to', 'route', 'from', '') and c['x0'] >= ends['from']['x0'] - 30 and c['x1'] <= ends['to']['x1'] + 30:
                c['over'] = True
    cols = [c for c in cols if not c.get('over')]
    for c in cols:
        c['k'] = _role(c['t'])
    have = {c['k'] for c in cols}
    if r.ocr and 'size' in have and not have & {'rate', 'amount', 'back'} and have & {'from', 'to', 'route'} and len(have - {''}) >= 4:                 # "RATE (RM)" that a scan read as "anh"
        for c in cols:
            if not c['k'] and any(_PRICE.match(d['t']) and _over(c, d) > -20 for q in rows[end:end + 6] for d in q.cells):
                c['k'] = 'rate'
                have.add('rate')
    if r.ocr and len(have & {'from', 'to', 'route', 'desc', 'unit', 'no', 'size'}) >= 3:                      # a heading that the scan lost, or read as something else ("LOT"): what stands under it tells
        below = [d for q in rows[end:end + 30] if q.page == r.page and q.src == r.src for d in q.cells]
        for c in cols:
            mine = [d for d in below if not c['k'] and 'size' not in have and _over(c, d) > -8 and len(d['t']) <= 24 and re.search(r'\d', d['t'])]
            if len(mine) >= 2 and sum(1 for d in mine if len(sizes(_mend(d['t']))) == 1) >= max(2, .5 * len(mine)):
                c['k'] = 'size'
                have.add('size')
        unit = next((c for c in cols if c['k'] == 'unit'), None)
        cars = []
        for d in below if 'size' not in have else ():
            m = re.match(r'^(?P<a>.*\d.*?)[\s_]*\b(?:per\s+)?trips?\W*$', d['t'].replace('_', ' '), _F) if unit and _over(d, unit) > 0 else None      # "10T, 24ft TRIP": the lorry and the unit touch
            d = dict(d, t=m.group('a').strip(), x1=min(d['x1'], unit['x0'] - 2)) if m and d['x0'] < unit['x0'] - 12 else d
            if len(sizes(_mend(d['t']))) == 1 and len(d['t']) <= 24 and not any(_over(c, d) > 0 for c in cols):      # no heading over the lorries at all
                cars.append(d)
        long = max(cars, key=lambda d: d['x1'] - d['x0'], default=None)
        if len(cars) >= 2 and all(_over(d, long) > 0 for d in cars):
            cols.append({'t': 'Lorry', 'k': 'size', 'x0': min(d['x0'] for d in cars), 'x1': max(d['x1'] for d in cars), 'y': r.y})
            have.add('size')
        paid = [d for d in below if _PRICE.match(d['t']) and re.search(r'\d,\d{3}|\d\.\d{2}', d['t'])]
        one = max(([e for e in paid if _over(d, e) > 0] for d in paid), key=len, default=[])
        paid = one if len(one) >= max(2, .75 * len(paid)) else paid           # (a price that somebody wrote beside another one stands in no column)
        if len(paid) >= 2 and not have & {'rate', 'amount', 'back'}:
            named = next((c for c in cols if c['k'] in ('', 'no', 'qty', 'note') and sum(1 for d in paid if _over(c, d) > 0) >= .8 * len(paid)), None)
            if named:                                                         # "RATE" read as "TEM"
                named['k'] = 'rate'
                have.add('rate')
        if 'size' in have and (len(paid) >= 2 or len(paid) == 1 and len(have - {''}) >= 4 and paid[0]['x0'] > max(c['x1'] for c in cols)) and not have & {'rate', 'amount', 'back'} and all(_over(d, paid[0]) > 0 for d in paid) and not any(_over(c, d) > 0 for c in cols for d in paid):
            cols.append({'t': 'Rate', 'k': 'rate', 'x0': min(d['x0'] for d in paid), 'x1': max(d['x1'] for d in paid), 'y': r.y})
            have.add('rate')
    if not have & {'rate', 'amount', 'back'} and not any(sizes(c['t']) for c in cols) or not have & {'size', 'desc', 'from', 'to', 'route'} or sum(1 for c in cols if c['k']) < max(2, len(cols) * .5):
        return None
    return {'cols': sorted(cols, key=lambda c: c['x0']), 'end': end, 'at': i}


def _col(c, cols):
    """The heading a cell stands under."""
    hit = max(cols, key=lambda h: (_over(c, h) > 0, _over(c, h) if _over(c, h) > 0 else -min(abs(_mid(c) - _mid(h)), abs(c['x0'] - h['x0']), abs(c['x1'] - h['x1']))))
    return hit if _over(c, hit) > -45 else None


_END = re.compile(r'^\W*(?:(?:the\s+)?(?:prices?|rates?|charges?|quotation)\s+(?:quoted|given|above|is|are|does|do|will|shall|valid|subject|exclud\w*|includ\w*|not)\b|the\s+above|above\s+(?:quot|rate|price)|terms?\s*(?:and|&|of)|general\s+(?:terms|conditions?)|conditions?\b|kindly|thank\s+you|we\s+(?:hope|trust|look)|yours?\s+(?:faithfully|sincerely)|(?:best\s+)?regards|validity|payment|subject\s+to)', _F)


def _bottom(rows, i, stop, cols=()):
    """The first row after the table that has row i in it: a gap, the conditions. The places can stand in the middle of a tall cell, under the prices."""
    k = i + 1
    side = [h for h in cols if h['k'] in ('from', 'to', 'route')]
    while k < stop and k <= i + 26 and rows[k].page == rows[i].page and rows[k].src == rows[i].src and not _END.match(rows[k].text) \
            and rows[k].y - rows[k - 1].y <= (90 if len(rows[k].cells) <= 3 and any(_over(c, h) > 0 and c['x1'] - c['x0'] < 160 and not re.match(r'\W*(?:remark|note)', c['t'], _F) for c in rows[k].cells for h in side) else 26):
        k += 1
    return k


def _widen(rows, head, stop):
    """A heading in the middle of a wide column does not stand over words set to its left: each column is as wide as what is written in it."""
    cols = head['cols']
    last = next((i for i in range(stop - 1, head['end'] - 1, -1) if any(_PRICE.match(c['t']) and re.search(r',\d{3}|\.\d\d', c['t']) for c in rows[i].cells)), head['end'])
    spans = sorted((c['x0'], c['x1']) for r in rows[head['end']:_bottom(rows, last, stop, cols)] for c in r.cells if sum(1 for h in cols if _over(c, h) > 1) < 2 and (c['x1'] - c['x0'] < 330 or any(h['k'] == 'desc' and _over(c, h) > 1 for h in cols)) and not EXTRA.search(c['t']) and not _MORE_HEAD.match(c['t']))
    runs = []
    for a, b in spans:
        if runs and a <= runs[-1][1] + 1.5:
            runs[-1][1] = max(runs[-1][1], b)
        else:
            runs.append([a, b])
    way = next((h for h in cols if h['k'] == 'route'), None)
    for a, b in runs:
        on = [h for h in cols if min(b, h['x1']) - max(a, h['x0']) > 0]
        if not on and way and b - a >= 24 and not any(h is not way and min(a, way['x0']) < h['x0'] < max(b, way['x1']) for h in cols):      # "Port Klang    Taiping" under ROUTE, the dash between them lost
            on = [way]
        if len(on) == 1:
            on[0]['x0'], on[0]['x1'] = min(on[0]['x0'], a), max(on[0]['x1'], b)


def _unit(t):
    t = str(t or '')
    for u, rx in (('HOUR', r'\b(?:hours?|hrs?|jam|sejam)\b'), ('DAY', r'\b(?:days?|hari|sehari|nights?|malam)\b'), ('TRIP', r'\b(?:trips?|way|lorry|lori|truck|trailer|load|journey|sehala|setrip)\b'),
                  ('UNIT', r'\b(?:units?|points?|locations?|places?|person|pax|orang|helper|worker)\b'), ('SHPT', r'\b(?:shipments?|shpt|consignments?|jobs?)\b'), ('LOT', r'\blots?\b|\blump')):
        if re.search(rx, t, _F):
            return u
    return ''


def _two_places(w):
    """Where the second of two places begins in these words ("Boilermech, Subang | Kluang, Johor", "Rawang, Selangor | Example Mill, Muar"), 0 when they are not two
    that are known."""
    import place_same
    by, longest = place_same._towns()[0], place_same._towns()[3]
    state = re.compile(_STATE + r'\W*', _F)

    def whole(words):
        """nothing but the name of one town, its state and our own name"""
        k = [place_same.norm(x) for x in words]
        i = n = 0
        while i < len(k):
            m = next((m for m in range(min(longest, len(k) - i), 0, -1) if ' '.join(k[i:i + m]) in by), 0)
            st = next((m for m in (2, 1) if state.fullmatch(' '.join(words[i:i + m]).strip(' ,'))), 0)
            if st and n:                                                       # "Prai, Penang": Penang is its state there
                i += st
            elif m:
                n, i = n + 1, i + m
            elif k[i] in ('BOILERMECH', 'SDN', 'BHD', 'M', ''):
                i += 1
            else:
                return False
        return n == 1
    for n in range(len(w) - 1, 0, -1):
        b = ' '.join(w[n:]).strip(' ,')
        if whole(w[:n]) and not state.match(b) and len(place_same._told(b).T) == 1 and (whole(w[n:]) or re.search(r'\b(?:mill|kilang|factory|ladang|estate|plant|glove|industries|sdn|bhd|site|works|warehouse)\b', b, _F)):
            return n
    return 0


def _parted(cells, cols):
    """Two cells that stand so close that they were read as one, taken apart: "EXAMPLE GLOVE SDN BHD, 3 ton" under Unloading and Type of lorry, "… to Kulim by RM"
    under Description and Rate (the figure is on the next line)."""
    size = next((h for h in cols if h['k'] == 'size'), None)
    money = [h for h in cols if h['k'] in ('rate', 'amount')]
    ends = {h['k']: h for h in cols if h['k'] in ('from', 'to')}
    out = []
    for c in cells:
        m = re.match(r'^(?P<a>[A-Z].{2,60}?)\s+(?P<b>(?:general\s+)?cargo|low\s*-?\s*loader)$', c['t'], _F) if ends else None
        if m and any(_over(c, h) > 5 for h in ends.values()) and any(_over(c, h) > 0 and h['k'] in ('desc', 'size', 'note', '') for h in cols):
            x = c['x0'] + (c['x1'] - c['x0']) * m.start('b') / len(c['t'])
            out.append({**c, 't': m.group('b'), 'x0': x})
            c = {**c, 't': m.group('a'), 'x1': x - 2}
        g = sizes(c['t']) if size and len(ends) == 2 and _over(c, size) > 0 and _over(c, ends['from']) > 5 and _over(c, ends['to']) > 5 else []
        if len(g) == 1 and g[0]['a'] > 6 and not re.search(r'\w', c['t'][g[0]['b']:]) and size['x0'] > ends['to']['x0']:      # "SHAH ALAM NIBONG TEBAL, PENANG 40FT TRAILER": the lorry first
            x = min(max(size['x0'], c['x0'] + (c['x1'] - c['x0']) * g[0]['a'] / len(c['t'])), c['x1'] - 4)
            out.append({**c, 't': c['t'][g[0]['a']:].strip(), 'x0': x})
            c = {**c, 't': c['t'][:g[0]['a']].strip(), 'x1': x - 4}
        w = c['t'].split()
        if len(ends) == 2 and ends['from']['x0'] < ends['to']['x0'] and 2 <= len(w) <= 12 and _over(c, ends['from']) > 5 and _over(c, ends['to']) > 5 \
                and not re.search(r'[:;*%]|\b(?:the|will|be|is|are|not|subject|prices?|quoted|tax|sst|valid\w*|points?|charges?|additional)\b', c['t'], _F):
            # "Boilermech, Subang Kluang, Johor", "NILAI, NEGERI PASIR" under PICK UP and DELIVERY: both are places, or a word begins where the second column does
            start = lambda k: c['x0'] + (c['x1'] - c['x0']) * (len(' '.join(w[:k])) + 1) / len(c['t'])      # noqa: E731, B023
            n = _two_places(w)
            if not n:
                k = min(range(1, len(w)), key=lambda k: abs(start(k) - ends['to']['x0']))
                n = k if abs(start(k) - ends['to']['x0']) <= 9 else 0
            if n:
                x = start(n) - 1
                out.append({**c, 't': ' '.join(w[:n]), 'x1': min(x, ends['to']['x0'] - 2)})
                c = {**c, 't': ' '.join(w[n:]), 'x0': max(x, ends['from']['x1'] + 2) if x < ends['to']['x1'] else x}
        m = re.match(r'^(?P<t>.*(?:[A-Za-z]{2}|\d\s?[Tt]\b).*?)\s+(?P<c>(?:RM|MYR)(?:\s*\d{1,3}(?:,\d{3})*\.\d{2})?|\d{1,3}(?:,\d{3})*\.\d{2})$', c['t'])      # "… to Kulim by RM", "TRIP 1,880.00"
        if m and any(_over(c, h) > 0 and h['x0'] > c['x0'] + 12 for h in money):
            to = min(h['x0'] for h in money if _over(c, h) > 0 and h['x0'] > c['x0'] + 12)
            wide_ = min(22 if len(m.group('c')) < 4 else 60, (c['x1'] - c['x0']) * (len(m.group('c')) + .5) / len(c['t']) + 6)
            out.append({**c, 't': m.group('c'), 'x0': max(to, c['x1'] - wide_)})
            c = {**c, 't': m.group('t'), 'x1': max(c['x0'] + 5, min(c['x1'] - wide_, to - 1))}
        unit = next((h for h in cols if h['k'] == 'unit'), None)
        m = re.match(r'^(?P<a>.*\d.*?)\s+per\s+(?P<c>\S.{0,20}?)\s+(?P<b>trips?|units?|lorry|load)$', c['t'], _F) if size and unit and _over(c, unit) > 0 and _over(c, size) > 0 else None
        if m:                                                                 # "40 ft, below per 22T trip": two cells of two lines each, read as one
            c = {**c, 't': m.group('a') + ' ' + m.group('c') + ' per ' + m.group('b')}
        m = re.match(r'^(?P<a>.*\d.*?|.*lorr(?:y|ies).*?)\s+(?P<b>(?:per\s+)?(?:trips?|units?)|per)$', c['t'], _F) if size else None
        if m and unit and _over(c, unit) > 0 and _over(c, size) > 0:                       # "40 ft, below TRIP" over "22T"
            x = c['x0'] + (c['x1'] - c['x0']) * m.start('b') / len(c['t'])
            out.append({**c, 't': m.group('b'), 'x0': max(x, unit['x0'])})
            c = {**c, 't': m.group('a'), 'x1': min(x, unit['x0']) - 2}
        g = sizes(c['t']) if size else []
        if len(g) == 1 and g[0]['a'] > 3 and not re.search(r'\w', c['t'][g[0]['b']:]) and re.search(r'[A-Za-z]{3}', c['t'][:g[0]['a']]) and not _VEHICLE.search(c['t'][:g[0]['a']]) \
                and _over(c, size) > 0 and any(_over(c, h) > 20 for h in cols if h['k'] in ('from', 'to', 'route') and h['x1'] <= size['x0'] + 3):
            cut = max(size['x0'], c['x0'] + (c['x1'] - c['x0']) * g[0]['a'] / max(1, len(c['t'])))
            out += [{**c, 't': c['t'][:g[0]['a']].strip(), 'x1': size['x0'] - 1}, {**c, 't': c['t'][g[0]['a']:].strip(), 'x0': min(cut, c['x1'] - 4)}]
        else:
            out.append(c)
    return sorted(out, key=lambda c: c['x0']) if len(out) != len(cells) else out


def _coin(t):
    """The 1 of a price of one thousand as a scan has it in the price's column: "RMT, 260.00", "l,260.00"."""
    return re.sub(r'^\W*(?P<c>RM|MYR|(?<!\w)[2K]M(?=\d))?\s?[TlI|!\]]\s?[,.]\s?(?=\d{3}\.\d{2}\W*$)', lambda m: ('RM' if m.group('c') else '') + '1,', t)


def _row(r, i, head):
    """One row of the table: {'texts': [cells of words], 'v': its price, 'amount', 'qty', 'unit', 'back': the price of the return trip} —
    v None when it has no price."""
    cols = head['cols'] if head else []
    out = {'i': i, 'r': r, 'texts': [], 'v': None, 'amount': None, 'qty': None, 'unit': '', 'back': None, 'cur': False}
    money = []
    for c in _parted(r.cells, cols):
        t = c['t'].strip()
        if head and _NO_PRICE.match(t) and (_col(c, cols) or {}).get('k') in ('rate', 'amount', 'back'):      # "To be advised", "-": a row that is open
            out['open'] = t
            continue
        if _ONLY_RM.match(t):
            out['cur'] = True
            continue
        if len(t) > 40 and re.search(r'.{6}\bremarks?\s*:', t, _F):              # a tall cell of a workbook: what it says of the goods, then its remarks
            t = re.split(r'\bremarks?\s*:', t, maxsplit=1, flags=_F)[0].strip()
            c = dict(c, t=t)
        h = _col(c, cols) if cols else None
        k = h['k'] if h else ''
        if r.ocr and k in ('rate', 'amount', 'back') and not _PRICE.match(t):
            t = re.sub(r'(?<=\.\d\d)\s+\S{1,2}$', '', _coin(t))              # ("1,405.00 v": the tick of a pen)
            t = re.sub(r'^(?!\d+\s)(?!RM|MYR|\S*,\s)\S{1,4}\s+(?=(?:RM\s*)?\d{1,3}(?:,\d{3})*\.\d{2}\W*$)', '', t)      # "«2S 1,200.00": a ruled line of the table beside it
            u = re.match(r'^(?:(?!\S*\d\.\d\d|\S*,\s)\S{1,5}\s+){1,3}(?=(?:RM|MYR)\s*\d{1,3}(?:,\d{3})*\.\d{2}\W*$)', t)      # "i -(RM1 RM1,685.00": the ring of a pen round it
            if u:
                t, out['vague'] = t[u.end():], True
        m = _PRICE.match(t)
        strong = bool(m) and bool(m.group('c') or re.search(r',\d{3}|\.\d{2}$', m.group('v')))
        if m and (strong or k in ('rate', 'amount', 'back') and _value(m.group('v')) >= 30 or out['cur'] and _value(m.group('v')) >= 30) and not (k in ('size', 'no', 'qty') and not strong):
            money.append((_value(m.group('v')), k, c, _unit(m.group('u'))))
            continue
        p = _PAIR.match(t)
        if p and re.search(r'\.\d{2}|,\d{3}', p.group('v')) and re.search(r'\.\d{2}|,\d{3}', p.group('w')):
            mid = _mid(c)
            money += [(_value(p.group('v')), 'rate', dict(c, x1=mid), ''), (_value(p.group('w')), 'amount', dict(c, x0=mid), '')]
            continue
        if k == 'qty' and re.fullmatch(r'\W*\d{1,3}\W*', t) or len(cols) == 0 and re.fullmatch(r'\d{1,2}', t) and money == [] and out['texts']:
            out['qty'] = float(re.sub(r'\D', '', t))
            continue
        q = re.fullmatch(r'\W*(\d{1,3})\s*(?:x\s*)?(trips?|nos?|units?|lorr(?:y|ies))\W*', t, _F)
        if q and (k in ('qty', 'unit') or not cols):
            out['qty'], out['unit'] = float(q.group(1)), 'TRIP'
            continue
        if r.ocr and (k == 'size' or not cols) and not sizes(t) and len(sizes(_mend(t))) == 1 and len(t) <= 6:      # "LOT" under the lorries of a scan is 10T
            out['texts'].append({**c, 't': _mend(t), 'k': k})
            continue
        if re.fullmatch(r'\W*(?:per\s+|/\s*)?(?:trips?|way|lorry|load|unit|hours?|days?|nights?|lot|person|pax|point|shipment|shpt|job)(?:\s*\(?one\s*way\)?)?\W*', t, _F) and (k in ('unit', 'qty') or out['texts'] or k == '' and cols):
            out['unit'] = out['unit'] or _unit(t)
            continue
        if re.fullmatch(r'\W*(?:\d{1,2}|[a-j]|[ivx]{1,4})\s*[.)]?\W*', t, _F) and (k in ('no', '') or not out['texts']) and not (k == 'size'):
            out['no'] = t
            continue
        if re.fullmatch(r'[\W_]*', t) or k == 'unit' and len(t) <= 4 or k == 'qty' and len(t) <= 2:
            continue
        m = _TAIL.match(t) or _DOTS.match(t)
        if m and not money and len(t) <= 160:
            out['texts'].append({**c, 't': m.group('d').strip(' .:=@_…|–—-'), 'k': k})
            money.append((_value(m.group('v')), 'rate', c, _unit(m.group('u'))))
            out['cur'] = True
            continue
        out['texts'].append({**c, 'k': k})
    if r.ocr and re.fullmatch(r'[\W_]*', str(out.get('open') or 'x')) and any(c['k'] in ('rate', 'amount') and re.search(r'[A-Za-z0-9]{2}', c['t']) for c in out['texts']):
        del out['open']                                                       # "PRAD 209 SS -": a price that was crossed out is no "-"
    if r.ocr and len(money) > 1 and any(k == 'size' for _, k, _, _ in money) and any(k in ('rate', 'amount', 'back', '') for _, k, _, _ in money):      # "51.17" under the lorries is "5T, 17"
        out['texts'] += [{**c, 'k': k} for _, k, c, _ in money if k == 'size']
        money = [x for x in money if x[1] != 'size']
    if money:
        by = {}
        for v, k, c, u in money:
            by.setdefault(k if k in ('rate', 'amount', 'back') else 'rate', []).append(v)
            out['unit'] = out['unit'] or u
        rates = by.get('rate') or []
        out['v'] = rates[0] if rates else (by.get('amount') or by.get('back'))[0]
        rest = rates[1:] + (by.get('amount') or [])
        out['amount'] = rest[-1] if rates and rest else None
        out['back'] = (by.get('back') or [None])[0] if rates else None
        if len(money) > 3 or rates and len(rates) > 2:
            out['many'] = True
    return out


def _y(x):
    """How high a row of the table stands: the middle of its price, also when "RM" is a line of its own over the figure."""
    return x.get('y', x['r'].y)


def _cut(rows, i, c, t, main=()):
    """"… by 1" over "ton lorry": the number at the end of the line above belongs to the unit that begins this one."""
    r = rows[i]
    if not i or not re.match(r'\W*(?:tons?|tan|tonnes?|ft|feet|kaki|T)\b', t):
        return t
    up = next((d for d in rows[i - 1].cells if rows[i - 1].page == r.page and 0 < r.y - rows[i - 1].y <= 16 and abs(d['x0'] - c['x0']) < 25), None) or next(
        (d for d in (rows[i - 2].cells if i > 1 else []) if rows[i - 2].page == r.page and 0 < r.y - rows[i - 2].y <= 16 and abs(d['x0'] - c['x0']) < 25), None)      # (its price between the two lines)
    m = re.search(r'(?<![\w.,])\d{1,2}(?:\.\d)?(?=\s*(?:RM|MYR)?\s*$)', up['t'], _F) if up and not any(m['i'] in (i - 1, i - 2) and m['v'] is not None and up in m['r'].cells for m in main) else None
    return m.group(0).strip() + ' ' + t if m else t


def _loose(rows, main, head, X):
    """The lines of the lorry's column that have no price of their own: the rest of a size written over two or three lines, before or after."""
    lo, hi = main[0]['i'], main[-1]['i']
    lo = max(head['end'] if head else 0, lo - 2)
    out = []
    for i in range(lo, min(len(rows), hi + 4)):
        r = rows[i]
        if r.page != rows[main[0]['i']].page or r.src != rows[main[0]['i']].src or any(m['i'] == i for m in main):
            continue
        if i > hi and (r.y - rows[i - 1].y > (30 if len(r.cells) == 1 and _PIECE.match(r.text) else 20) or len(r.cells) == 1 and _over(r.cells[0], X) < .5 * (r.cells[0]['x1'] - r.cells[0]['x0'])):
            break
        for c in _parted(r.cells, head['cols'] if head else []):
            t = _mend(c['t']) if r.ocr else c['t']
            if _over(c, X) < .3 * (c['x1'] - c['x0']) or not re.search(r'[A-Za-z0-9]', t) or re.fullmatch(r'\W*(?:\d{1,2}|[a-j])\W{1,2}', t):
                continue
            t = _cut(rows, i, c, t, main)
            if _PIECE.match(t) or sizes(t):
                out.append({'y': r.y, 'i': i, 't': t})
    return out


def _attach(main, loose, first, block=None):
    """Each loose line to its price: the row above it (a cell written from its top), the nearest one (from its middle), or the row below.
    The way that leaves one whole size beside every price is taken."""
    def way(kind):
        put = {id(m): [] for m in main}
        for p in loose:
            here = [m for m in main if block.get(m['i']) == block[p['i']]] if block and p['i'] in block else main
            before = [m for m in here if m['i'] < p['i']]
            after = [m for m in here if m['i'] > p['i']]
            a, b = before[-1] if before else None, after[0] if after else None
            if kind == 'above':
                m = a or b
            elif kind == 'below':
                m = b or a
            else:
                m = a if b is None or a is not None and p['y'] - _y(a) <= _y(b) - p['y'] else b
            if m is not None:
                put[id(m)].append(p)
        score, text = 0.0, {}
        for m in main:
            parts = sorted([(m['i'], first[id(m)])] + [(p['i'], p['t']) for p in put[id(m)]], key=lambda x: x[0])
            t = re.sub(r'\s+', ' ', ' '.join(x for _, x in parts if x)).strip()
            text[id(m)] = t
            g = sizes(t)
            if m.get('extra'):
                continue
            score += (1 if len(g) == 1 else -1 if len(g) > 1 else 0) * (1 if m['v'] is not None else .4) + (.2 if len(g) == 1 and g[0]['t'] and g[0]['f'] else 0) - (.3 if re.search(r'(?:below|under|max\.?|\(|,|&)\s*$', t, _F) else 0) - (.3 if t.count('(') != t.count(')') else 0)
            if len(g) == 1 and m['r'].ocr and any(p['t'] for p in put[id(m)]) and not _PIECE.match(t):      # "22T SET": the end of the size above beside one that was not read
                score -= .6
        return score, text, put
    ways = [way(k) for k in ('above', 'near', 'below')]
    return max(ways, key=lambda w: round(w[0], 3))[1:]


def _index(no):
    """"b)" → 2, "3." → 3"""
    s = re.sub(r'\W', '', str(no or '')).lower()
    return int(s) if s.isdigit() else ord(s) - 96 if len(s) == 1 and 'a' <= s <= 'z' else None


def _asked_for(said):
    """"To be advised", "TBA", "on request": a price that is still to come. Not "-", "n/a", "no service"."""
    return bool(re.search(r'[A-Za-z]{3}|t\.?\s?b|\bto\s+be|\bon\b', said, _F)) and not re.search(r'\b(?:not|no|nil)\b', said, _F)


def _apart_again(rows, real, text, put, first):
    """Two whole sizes beside one price ("3T, 14ft" and under it "5T, 17ft", in a list where every size is written like that): two rows, and the other one's price
    was not read. Each price keeps the size on its own line; the other rows are given back: [[(row, words)]]."""
    kind = lambda t: [(bool(g['t']), bool(g['f'])) for g in sizes(t)]      # noqa: E731
    kinds = {k[0] for x in real for k in [kind(text[id(x)])] if len(k) == 1}
    out = []
    if len(kinds) != 1:
        return out
    whole = [next(iter(kinds))]
    say = lambda g: ' '.join(t for _, t in g)      # noqa: E731
    for x in real:
        if len(kind(text[id(x)])) < 2 or not first[id(x)].strip():
            continue
        groups, now = [], []
        for p in sorted([(x['i'], first[id(x)])] + [(p['i'], p['t']) for p in put[id(x)]], key=lambda p: p[0]):
            if now and kind(say(now)) == whole and len(kind(say(now + [p]))) > 1:
                groups.append(now)
                now = []
            now = now + [p]
        groups.append(now)
        if len(groups) > 1 and all(kind(say(g)) == whole for g in groups):
            text[id(x)] = next(say(g) for g in groups if x['i'] in [i for i, _ in g])
            out += [g for g in groups if x['i'] not in [i for i, _ in g]]
    return out


def _blocks(rows, lo, hi, real, X):
    """The lines of one cell stand closer than two rows of a table: {row: the block of lines it is in}. {} when they all stand alike, or when it does not leave one
    price and one size in most of the blocks."""
    lo, hi = max(0, lo), min(hi, len(rows))
    near = lambda i: rows[i].page == rows[i - 1].page and rows[i].src == rows[i - 1].src      # noqa: E731
    g = sorted({round(rows[i].y - rows[i - 1].y, 1) for i in range(lo + 1, hi) if near(i) and 3 < rows[i].y - rows[i - 1].y < 70})
    most, best, words = 0, {}, {}
    for a, b in zip(g, g[1:]):
        if b < 1.28 * a or a > 26:
            continue
        of, n, said, paid = {}, 0, {}, {}
        for i in range(lo, hi):
            n += i > lo and not (near(i) and rows[i].y - rows[i - 1].y <= (a * b) ** .5)
            of[i] = n
            said[n] = said.get(n, '') + ' ' + ' '.join(_cut(rows, i, c, _mend(c['t']) if rows[i].ocr else c['t']) for c in rows[i].cells if _over(c, X) >= .3 * (c['x1'] - c['x0']) and not _PRICE.match(c['t']))
        for x in real:
            paid[of.get(x['i'])] = paid.get(of.get(x['i']), 0) + 1
        good = sum(1 for k, v in paid.items() if v == 1 and k in said and len(sizes(said[k])) == 1)
        if good >= most:
            most, best, words = good, of, said
    if most < max(1 if len(real) == 1 and real[0]['r'].ocr else 2, .6 * len(real)):
        return {}
    # a block with no price and nothing but a piece of a cell ("(20 Ton)", "Low loader" beside "trip") is no row: its piece goes where it always went
    paid = {best.get(x['i']) for x in real}
    whole = {k for i, k in best.items() if len(sizes(words.get(k, ''))) == 1 for c in rows[i].cells if re.search(r'[A-Za-z0-9]', c['t']) and (_over(c, X) < .3 * (c['x1'] - c['x0']) or _sentence_ends(c['t'], False))}
    return {i: k for i, k in best.items() if k in paid or k in whole}


def _in_grid(r):
    """A row of a workbook: its cells stand where the reader puts the columns of a sheet (0-9, 10-19, …)."""
    return len(r.cells) > 1 and all(c['x0'] % 10 == 0 and c['x1'] % 10 == 9 for c in r.cells)


def _bare(R, main, block=None):
    """The rows of the table that say a lorry or a place and have no price ("to be advised"; a price that a scan lost): what they say belongs to no other row.
    With a number of its own: one that no price stands beside. Without: a whole row's height away from the prices above and below it — nearer, it is the first or the
    last line of their cells."""
    goes = lambda T: any(c.get('k') in ('from', 'to', 'route') or c.get('k') == 'desc' and _sentence_ends(c['t'], False) for c in T)      # noqa: E731
    way = lambda a, b: abs(_y(a) - _y(b)) if a['r'].page == b['r'].page and a['r'].src == b['r'].src else 999      # noqa: E731
    real = [m for m in main if not m.get('extra')]
    open_ = [x for x in R if x['v'] is None and real[0]['i'] - 6 <= x['i'] <= real[-1]['i'] + 6]
    def in_turn(x):
        """A number of its own; a letter between the letters of the prices around it ("b)" after "a)", before "c)")."""
        if re.search(r'\d', str(x['no'])):
            return True
        n, up, low = _index(x['no']), [_index(m.get('no')) for m in real if m['i'] < x['i'] and _index(m.get('no'))], [_index(m.get('no')) for m in real if m['i'] > x['i'] and _index(m.get('no'))]
        return n is not None and bool(up or low) and (not up or up[-1] < n) and (not low or n < low[0])
    numbered = [x for x in open_ if x.get('no') and in_turn(x)]
    for m in main:                                                             # "RM" over "1,505.00": the number stands on the line between them
        if not m.get('no') and numbered:
            n = min(numbered, key=lambda x: way(x, m))
            if way(n, m) <= 16:
                numbered = [x for x in numbered if x is not n]
    gaps = sorted(way(a, b) for a, b in zip(real, real[1:]))
    pitch = next((g for g in gaps if g >= 9), 0)
    own = any(m.get('no') for m in main) or bool([x for x in open_ if x.get('no')])
    out = []
    for x in open_:
        cells = [dict(c, t=_mend(c['t'])) if x['r'].ocr and c.get('k') == 'size' else c for c in x['texts']]
        lorry, place = [c for c in cells if c.get('k') in ('size', 'desc') and sizes(c['t'])], goes(cells)
        whole = lorry and _in_grid(x['r']) and any(c.get('k') in ('from', 'to', 'route', 'desc', 'unit') for c in cells)      # a row of a workbook with its own lorry and more
        if not x.get('open') and not whole and (own and not x['r'].ocr and not any(n is x for n in numbered) or (not own or x['r'].ocr and not any(n is x for n in numbered)) and not (lorry and place and pitch < 200 and all(way(x, m) >= (.7 * pitch if pitch >= 12 else 16) for m in main)) or not (lorry or place)):
            continue
        out.append(dict(x, texts=cells, cells=lorry, extra=False, own=any(n is x for n in numbered)))
    if block:                                                                  # a block of lines with a lorry and no price in it: one row
        paid, one = {block.get(m['i']) for m in main}, {}
        for x in sorted(out, key=lambda x: (not x['cells'], not x.get('open'))):
            k = -x['i'] - 1 if x['cells'] and x['own'] else block.get(x['i'], -x['i'] - 1)
            if k not in paid:
                one.setdefault(k, x)
                one[k]['open'] = one[k].get('open') or x.get('open')
        out = list(one.values())
        taken = paid | {block.get(x['i']) for x in out}
        for x in R:
            k = block.get(x['i'])
            if x['v'] is not None or k is None or k in taken or not real[0]['i'] - 6 <= x['i'] <= real[-1]['i'] + 6:
                continue
            cells = [dict(c, t=_mend(c['t'])) if x['r'].ocr and c.get('k') == 'size' else c for c in x['texts']]
            lorry = [c for c in cells if c.get('k') == 'size' and sizes(c['t']) and len(c['t']) <= 40 or c.get('k') == 'desc' and _sentence_ends(c['t'], False)]
            if lorry and not EXTRA.search(x['r'].text) and not _END.match(x['r'].text):
                taken.add(k)
                out.append(dict(x, texts=cells, cells=[c for c in lorry if sizes(c['t'])], extra=False, open=x.get('open') or next((y['open'] for y in R if block.get(y['i']) == k and y.get('open')), None)))
    return out


def _count(l):
    """"2 x 10 ton lorry": how many lorries the price is for, and whether it is said for each of them; (1, False) for one."""
    t = str(l.get('said') or l.get('words') or '')
    m = next((m for g in sizes(t) if key(g) == l.get('key') for m in [re.search(r'(?:^|[^\d.,x\u00d7])([2-9])\s*(?:x|\u00d7|units?(?:\s+of)?|nos?\.?(?:\s+of)?)\s*(?:(?:low\s*-?\s*(?:loader|bed)s?|lorr(?:y|ies)|lori|trucks?|trailers?|cargo)\s+)*$', t[:g['a']], _F)] if m), None)
    r = l['x'].get('r')
    return (int(m.group(1)), re.search(r'\beach\b|\bper\s+(?:lorry|unit|truck|trailer)\b|@|\bsetiap\b', t + ' ' + (r.text if r is not None else ''), _F) is not None) if m else (1, False)


def _far(a, b):
    """Letters to change to make b of a."""
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _goods(t, own=None):
    """What a row of the table says that it carries ("Generator set 500kVA to Kulim" → "Generator set 500kVA"), '' when it only names the lorry and the trip."""
    t = str(t or '')
    for g in reversed(sizes(t)):
        if not own or any(g[k] and g[k] == own[k] for k in ('t', 'f')):         # ("Forklift 3 ton" on a 40ft trailer keeps its 3 ton)
            t = t[:g['a']] + ' ' + t[g['b']:]
    t = re.sub(r'(?<![\w.])[2-9]\s*(?:[x\u00d7](?=\s|$)|units?\b)', ' ', re.sub(rf'(?:RM|MYR)?\s*(?<![\w.])(?:{_NUM})(?![\w.])', ' ', t), flags=_F)      # ("2 x" of "2 x 10T lorry")
    t = re.split(r'\s*\b(?:from|dari|to|ke|ex)\b', ' ' + t, maxsplit=1, flags=_F)[0]
    t = re.sub(rf'\b(?:{_CAR}|{_BODY}|transport\w*|deliver\w*|haulage|trucking|pengangkutan|charges?|rates?|cost|service|services|by|using|with|for|of|per|trips?|one|way|size|type|below|under|max|and|or|the|a|via|goods|items|your|our)\b', ' ', t, flags=_F)
    t = re.sub(r'\s+', ' ', t).strip(' ,.;:()/&+-–—*•')
    return t if len(re.findall(r'[A-Za-z]', t)) >= 4 and not _known(t) and not EXTRA.search(t) else ''


def _sheet(rows, head, start, stop):
    """The lorries of a table (or of a list) with a price each: ([line], [extra], {rows used}) or None."""
    R = [_row(rows[i], i, head) for i in range(start, stop)]
    for x, y in zip(R, R[1:]):
        two = lambda *r: len(sizes(_mend(' '.join(c['t'] for q in r for c in q['texts'] if c.get('k') in ('size', 'desc', '')))))      # noqa: E731
        if x['r'].ocr and x['v'] is not None and x['v'] == y['v'] and x['r'].page == y['r'].page and not (x.get('no') and y.get('no')) \
                and (0 < y['r'].y - x['r'].y <= 10 or 0 < y['r'].y - x['r'].y <= 17 and (bool(two(x)) != bool(two(y)) or two(x) and two(x, y) == 1)):
            x['v'] = None                                                     # one row that a scan cut in two, its price on both
    for i, x in enumerate(R):
        over = next((p for p in R[max(0, i - 2):i] if x['v'] is not None and p['v'] is None and p['cur'] and p['r'].page == x['r'].page and p['r'].src == x['r'].src and 0 < x['r'].y - p['r'].y <= 16), None)
        if over:
            x['y'] = (x['r'].y + over['r'].y) / 2
    priced = [x for x in R if x['v'] is not None and not x.get('many')]
    if not priced:
        return None
    more, seen, under = False, 0, ''
    main, extra, other = [], [], set()
    size_cols = [c for c in (head['cols'] if head else []) if c['k'] == 'size']
    if any(_MACHINE.search(c['t']) and not _CARRIES.search(c['t']) for c in size_cols):      # "Crane capacity": no list of lorries
        return None
    by_day = next((u for c in (head['cols'] if head else []) if c['k'] == 'rate' for u in [_unit(c['t'])] if u in ('DAY', 'HOUR')), '')
    for x in R:
        t = ' '.join(c['t'] for c in x['texts'])
        if x['v'] is None:
            if any(_MORE_HEAD.match(w) or re.match(r'^\W*(?:additional|extra|tambahan)\b[^.]{0,30}[:;-]\W*$', w, _F) for w in [t] + [c['t'] for c in x['texts'] if c.get('k') not in ('from', 'to')]):
                more = True
            elif seen and len(t) <= 48 and re.match(r'^\W*(?:additional|extra|tambahan)\b', t, _F) and EXTRA.search(t) and not sizes(t):
                more, under = True, t                                          # "Additional pick up point(s)" alone, its sizes and prices on the lines under it
            elif seen and more and len(x['r'].cells) == 1 and re.match(r'\W*(?:remarks?|notes?|terms|the\s+above|nota)\b', t, _F):
                break
            continue
        if x.get('many'):
            continue
        fixed = [dict(c, t=_mend(c['t']) if x['r'].ocr and (sizes(_mend(c['t'])) or c.get('k') == 'size') else c['t']) for c in x['texts']]
        fixed = [dict(c, t=_cut(rows, x['i'], c, c['t'])) if not sizes(c['t']) else c for c in fixed]
        x['texts'] = fixed
        t = ' '.join(c['t'] for c in fixed)
        x['extra'] = more or bool(EXTRA.search(t))
        x['under'] = under
        if len(t) > 170 or not x['extra'] and re.search(r'\b(?:total|jumlah|sst|service\s+tax|deposit|discount|valid|exceed|insur)\b', t, _F):
            continue
        g = [s for c in fixed for s in sizes(c['t'])]
        on = [c for c in fixed if sizes(c['t']) or c.get('k') == 'size'] or [c for c in fixed if _VEHICLE.search(c['t'])] \
            or [c for c in fixed if c.get('k') == 'desc' and re.search(r'(?:\bby|\busing|\bwith|\bvia|,|\()\s*\d{1,2}(?:\.\d)?\s*$', c['t'], _F)]      # "… to Kerteh by 1" over "ton lorry"
        own = [c for c in on if c.get('k') == 'size' and sizes(c['t'])]
        if own:                                                               # "Forklift 3 ton to Kulim | 40ft low loader": the lorry's column says it
            on, g = own, [s for c in own for s in sizes(c['t'])]
        x['unit'] = x['unit'] or by_day
        if not x['extra'] and (any(_MACHINE.search(c['t']) and not _CARRIES.search(c['t']) for c in on) or x['unit'] in ('DAY', 'HOUR') and _MACHINE.search(t) and not _CARRIES.search(t)):
            other.add(x['i'])                                                 # "Mobile crane 25 ton, per day": the general reader's
            continue
        x['cells'] = on
        if not x['extra'] and not g and not on and not head:
            continue
        main.append(x)
        seen += 1
    real = [x for x in main if not x['extra']]
    if not real:
        return None
    at = [c for x in real for c in x['cells']] + size_cols
    if not at:                                                                # the size is on the second line of the words, under the price's row
        at = [c for i in range(real[0]['i'], min(stop, real[-1]['i'] + 3)) if rows[i].page == real[0]['r'].page for c in rows[i].cells if sizes(c['t']) and not _PRICE.match(c['t'])]
        for x in real:
            x['cells'] = [c for c in x['texts'] if any(_over(c, d) > 0 for d in at)]
    if not at:
        return None
    X = {'x0': min(c['x0'] for c in at), 'x1': max(c['x1'] for c in at)}
    block = _blocks(rows, head['end'], real[-1]['i'] + 4, real, X) if head else {}
    every = sorted(main + (_bare(R, main, block) if head else []), key=lambda x: x['i'])      # … and the rows with no price of their own
    # a scan: a row that says its trip and has print under the lorries that nobody can read, its price lost, too
    dark = [dict(x, cells=[], extra=False, dark=True) for x in R if x['v'] is None and not x.get('open') and x['r'].ocr and size_cols and real[0]['i'] - 2 <= x['i'] <= real[-1]['i'] + 2 and not any(q['i'] == x['i'] for q in every)
            and any(c.get('k') == 'size' and re.search(r'[A-Za-z0-9]\W?[A-Za-z0-9]', c['t']) and not sizes(_mend(c['t'])) for c in x['texts']) and _goes(x['r'], head)
            and all(abs(_y(x) - _y(m)) >= 11 for m in real if m['r'].page == x['r'].page) and not (block and block.get(x['i']) in {block.get(m['i']) for m in real if m['i'] in block})]
    every = sorted(every + dark, key=lambda x: x['i'])
    first = {id(x): ' '.join(c['t'] for c in x['cells']) for x in every}
    text, put = _attach(every, [l for l in _loose(rows, every, head, X) if l['i'] not in other], first, block)
    alone = _apart_again(rows, real, text, put, first) if head else []
    lines, kind, was = [], '', ''
    for x in main:
        t = text[id(x)]
        g = sizes(t)
        if head and not x['extra'] and any(c['k'] == 'desc' for c in head['cols']):
            said = re.sub(r'\s+', ' ', ' '.join(c['t'] for c in _beside(rows, x, every, head, 'desc', other)))
            s = sizes(said)
            if len(s) == 1 and len(g) <= 1 and any(s[0][k] and not (g and g[0][k]) for k in ('t', 'f')) and not (g and any(g[0][k] and g[0][k] != s[0][k] for k in ('t', 'f'))):
                t = said[s[0]['a']:]
                g = sizes(t)
        if len(g) > 1 and x['r'].ocr and len({key(q) for q in g}) == 1:         # "20T, AOft … 20T, 40ft": the same cell read twice
            t = t[g[-1]['a']:]
            g = sizes(t)
        others = ' '.join(c['t'] for c in x['texts'] if c not in x['cells'] and c.get('k') not in ('from', 'to'))
        if x['extra']:
            name = ' '.join(c['t'] for c in x['texts'] if not (c in x['cells'] and _PIECE.match(c['t'])) and (c.get('k') not in ('from', 'to') or EXTRA.search(c['t']) or not any(d.get('k') not in ('from', 'to', 'size') for d in x['texts'])))
            name = re.sub(r'\s+', ' ', name).strip(' -–—•*:.@=')
            for s in sizes(name)[:1]:
                name = re.sub(r'\s*[(\[]?\s*[<≤]?\s*' + re.escape(name[s['a']:s['b']]) + r'\s*[)\]]?', ' ', name).strip(' -–—:(')
            name = name or x.get('under') or was
            was = name
            extra.append({'x': x, 'name': name, 'size': _extra_size(' '.join(c['t'] for c in x['texts']), g), 'more': more})
            continue
        dim = False
        if len(g) != 1:
            m = _VEHICLE.search(t)
            if g or not m or len(t) > 60:
                # a scan: its price and its place are read, its lorry is not (or it seems to be two)
                dim = x['r'].ocr and head is not None and len(g) in (0, 2) and any(c['k'] == 'size' for c in head['cols']) and any(c.get('k') in ('from', 'to', 'route') for c in x['texts']) and not _CHARGE.search(' '.join(c['t'] for c in x['texts']))
                if not dim:                                                  # its price is never dropped: see below
                    x['lost'] = ' '.join(c['t'] for c in x['texts']).strip()
                t, g = 'Lorry', []
            elif x['r'].ocr and re.search(r'\d', t):                         # "4DF trailer"
                x['vague'] = True
        elif x['r'].ocr and any(c.get('k') == 'size' for c in x['cells']) and re.search(r'\d|%', t[:g[0]['a']] + ' ' + t[g[0]['b']:]):
            x['vague'] = True                                                 # "0% 20T": something of the lorry was not understood
        now = _kind_in(others)                                                # "Low loader", "Cargo" beside the size; an empty cell under it means the same
        if 'lost' not in x:
            kind = now if now else kind if not re.search(r'[A-Za-z]{3}', others) and not _VEHICLE.search(t) else ''
        this = kind or _kind_in(t)
        one = g[0] if g else None
        if one is not None:
            one['low'], one['crane'] = one['low'] or this == 'low', one['crane'] or this == 'crane'
        beside = lambda k: ' '.join(c['t'] for c in _beside(rows, x, every, head, k, other)) if any(c.get('k') == k for c in x['texts'] + (head['cols'] if head else [])) else ''      # noqa: E731, B023
        lines.append({'x': x, 'dim': dim, 'name': 'Lorry' if dim else _said(t, one, this), 'key': key(one) if one else '', 'g': one, 'v': x['v'], 'back': x['back'], 'amount': x['amount'], 'qty': x['qty'],
                      'from': beside('from'), 'to': beside('to') + (', ' + beside('state') if beside('state') and beside('to') else ''), 'route': beside('route'), 'said': re.sub(r'\s+', ' ', beside('desc') or ' '.join(c['t'] for c in x['texts'])).strip(), 'words': t, 'note': ' '.join(c['t'] for c in x['texts'] if c.get('k') == 'note')})
    for l in lines:                                                            # "22T" alone in a list with "40 ft, below 22T": its first line was not read
        if l['x']['r'].ocr and l['g'] and l['g']['t'] and not l['g']['f'] and not re.search(r'below|under|max', l['words'], _F) \
                and any(q['g'] and q['g']['f'] and q['g']['t'] == l['g']['t'] and re.search(r'(?:below|under|max\.?)\s*%s\s?t' % format(l['g']['t'], 'g'), q['words'], _F) for q in lines):
            l['x']['vague'] = True
    lost = [l for l in lines if 'lost' in l['x']]
    lines = [l for l in lines if 'lost' not in l['x']]
    # (a scan with a pen across it: the places and the prices of a list with its headings are read, most of its lorries are not: each is "check")
    drawn = head is not None and real[0]['r'].ocr and any(l['g'] for l in lines) and {'size', 'rate'} <= {c['k'] for c in head['cols']} and {'to', 'route'} & {c['k'] for c in head['cols']}
    if not lines or len(lost) > .34 * (len(lines) + len(lost)) or sum(1 for l in lines if l['dim']) > (.8 if drawn else .5) * len(lines):
        return None
    # 1D45: a row whose lorry is not known keeps its price. On a typed paper it is a charge in its own words ("Weekend delivery 200.00"); on a scan, or with no word
    # at all, it stays a lorry and is marked "check". The sum of the rows, or the price above it with its tax, is no price of its own.
    whole = sum(l['v'] * (l['qty'] or 1) for l in lines)
    for l in lost:
        words = re.sub(r'\s+', ' ', l['x']['lost'])[:120]
        up = next((q['v'] for q in reversed(lines) if q['x']['i'] < l['x']['i']), 0)
        if not re.search(r'[A-Za-z]{3}', words) and any(abs(l['v'] - v) < .02 for v in (whole, up * 1.06, up * 1.08)):
            continue
        if l['x']['r'].ocr and not _CHARGE.search(words) or not re.search(r'[A-Za-z]{3}', words):
            l['dim'], l['note'] = True, words if re.search(r'[A-Za-z]{4}', words) else l['note']
            lines.append(l)
        else:
            extra.append({'x': l['x'], 'name': words, 'size': '', 'more': False})
    lines.sort(key=lambda l: l['x']['i'])
    extra.sort(key=lambda e: e['x']['i'])
    goods = [g if not (l['x']['r'].ocr and re.search(r'[a-z][A-Z]|[^\w\s,.()/&%-]', g)) else '' for l in lines for g in [_goods(l['said'], l['g'])]]      # ("CmEe": Cargo, as a scan has it)
    if any(re.fullmatch(r'\W*cargo\W*', c['t'], _F) for x in main for c in x['texts'] if c.get('k') in ('desc', 'note', '')):      # "Cargo" in every row: "Saree", "Caron arg" is how a scan has it
        goods = ['' if l['x']['r'].ocr and all(len(w) <= 6 and _far(w.lower(), 'cargo') <= 3 for w in re.findall(r'[A-Za-z]+', g)) else g for l, g in zip(lines, goods)]
    if len({g.lower() for g in goods}) > 1:                                    # "Generator set 500kVA to Kulim", "Steel plates to Kulim": each row carries something else
        for l, g in zip(lines, goods):
            if g and g.lower() not in (l['name'] + ' ' + l['note']).lower():
                l['note'] = (g + ('. ' + l['note'] if l['note'] else ''))[:200]
    # the rows with a lorry and no price: "to be advised", or a figure that the scan lost. They are shown, never left out in silence
    gaps = sorted(abs(_y(a) - _y(b)) for a, b in zip(real, real[1:]) if a['r'].page == b['r'].page)
    pitch = gaps[len(gaps) // 2] if gaps else 0
    off = {x['i'] for x in every if x['v'] is None and (x.get('open') or sizes(text[id(x)]))}      # ("Transportation from Klang to Kulim" alone, its lorries under it, is their trip)
    open_, have = [], [(m['r'], _y(m)) for m in real]
    bare = sorted([(x['i'], text[id(x)], x) for x in every if x['v'] is None] + [(g[0][0], ' '.join(t for _, t in g), None) for g in alone], key=lambda b: (b[0] < real[0]['i'], abs(b[0] - real[0]['i'])))
    for i, t, x in bare:                                                       # downwards from the first price, then upwards
        r, said = rows[i], str((x or {}).get('open') or '')
        asked = _asked_for(said)
        near = min((abs(y - r.y) for m, y in have if m.page == r.page and m.src == r.src), default=999)
        g = sizes(t)
        cell = lambda k: ' '.join(c['t'] for c in _beside(rows, x, every, head, k, other)) if x and any(c['k'] == k for c in head['cols']) else ''      # noqa: E731, B023
        ends = bool(x) and (any(c.get('k') in ('from', 'to', 'route') and re.search(r'[A-Za-z]{3}', c['t']) or c.get('k') == 'desc' and _sentence_ends(c['t'], False) for c in x['texts'])      # a lorry and where it goes: a whole row
                            or i in block and any(re.search(r'[A-Za-z]{3}', cell(k)) for k in ('from', 'to', 'route')))
        far = max(3.2 * pitch, 75) if ends and x['cells'] else max(1.6 * pitch, 42 if asked else 0)
        if not asked and (said or not r.ocr) or len(g) != 1 and not (x and x.get('dark')) or len(t) > 60 and not (x and _sentence_ends(t, False)) or EXTRA.search(r.text) or not (real[0]['i'] < i < real[-1]['i'] or near <= far):
            continue
        have.append((r, r.y))
        open_.append({'i': i, 'name': _said(t, g[0], '' if len(t) > 60 else _kind_in(t)) if len(g) == 1 else 'Lorry', 'from': cell('from'), 'to': cell('to'), 'route': cell('route'), 'said': cell('desc') or (' '.join(c['t'] for c in x['texts']) if x else ''), 'asked': asked})
    return lines, extra, {x['i'] for x in main}, sorted(open_, key=lambda o: o['i']), off | {i for g in alone for i, _ in g} | {i for i, k in block.items() if k in {block.get(i) for i in off}}


def _goes(r, head):
    """The whole trip that one line of the table says, in its route or in its two columns ("Subang to Kulim, Kedah"; "Subang" | "Kulim, Kedah"), or None."""
    at = {}
    for c in _parted(r.cells, head['cols']):
        h = _col(c, head['cols'])
        if h and h['k'] in ('from', 'to', 'route') and _over(c, h) > 0:
            at[h['k']] = (at.get(h['k'], '') + ' ' + c['t']).strip()
    if at.get('route'):
        return _two_ends(at['route'])
    whole = lambda t: bool(t) and _known(t) and not re.fullmatch(_STATE + r'\W*', t, _F)      # noqa: E731
    return (at['from'], at['to']) if whole(at.get('from')) and whole(at.get('to')) else None


def _itself(r, x, head):
    """A line beside row x that says a whole trip, as x does: a row whose price and lorry were not read. Its place is no more of x's."""
    a = _goes(x['r'], head)
    b = _goes(r, head) if a and not any(re.search(r'[,/&-]\W*$', t) for t in a) else None
    return b is not None and not any(re.match(r'[,/&a-z(-]', t) for t in b)


def _beside(rows, x, main, head, k, skip=()):
    """The words of a column that belong to one row of the table, all the lines of the cell ("Bukit Contoh," over "Kedah")."""
    out = []
    for i in range(max(head['end'], x['i'] - 3), min(len(rows), x['i'] + 4)):
        r = rows[i]
        if i != x['i'] and k in ('from', 'to', 'route') and _itself(r, x, head):
            continue
        if i in skip or i > x['i'] and _END.match(r.text) or r.page != x['r'].page or i != x['i'] and any(m['i'] == i for m in main) or min(main, key=lambda m: (abs(_y(m) - r.y), m['i']))['i'] != x['i'] or abs(r.y - _y(x)) > 34:
            continue
        # (a sentence under the table stands across several columns: it is no place)
        wide = lambda c: len([h for h in head['cols'] if _over(c, h) > 3]) > 1 and (len(r.cells) == 1 or c['x1'] - c['x0'] > 170 or len(c['t']) > 60)      # noqa: E731, B023
        out += [c for c in _parted(r.cells, head['cols']) if (_col(c, head['cols']) or {}).get('k') == k and re.search(r'[A-Za-z]{2}', c['t']) and not EXTRA.search(c['t']) and not wide(c)]
    return out


def _extra_size(t, g):
    """What lorry an extra is for: "40ft" → '40ft lorry', "<10T" → 'lorry below 10T'."""
    if not g:
        return ''
    m = re.search(r'(<|≤|\bbelow\b|\bunder\b|\bup\s*to\b)\s*(\d{1,3}(?:\.\d)?)\s*(?:t\b|tons?\b)', t, _F)
    if m and not g[0]['f']:
        return 'lorry below ' + m.group(2) + 'T'
    m = re.search(r'\b(\d{1,3}(?:\.\d)?)\s*(?:t|tons?)\s*(?:(?:and|&)\s*(?:below|under)|or\s+below)', t, _F)
    if m and not g[0]['f']:
        return 'lorry up to ' + m.group(1) + 'T'
    m = re.search(r'(>|≥|\babove\b|\bover\b)\s*(\d{1,3}(?:\.\d)?)\s*(?:t\b|tons?\b)', t, _F)
    if m and not g[0]['f']:
        return 'lorry above ' + m.group(2) + 'T'
    return key(g[0]) + ' lorry' if not g[0]['low'] else key(g[0])


_ROW = re.compile(rf'^\W{{0,2}}(?:(?:RM|MYR)?\s*(?:{_NUM})\s*){{2,}}\W{{0,2}}$', _F)


def _several(c):
    """Prices that stand close are one cell of the page ("1,300.00 910.00 1,430.00"): [(its own cell, its value)], [] when it is not only prices."""
    if not _ROW.match(c['t']):
        return []
    w = (c['x1'] - c['x0']) / max(1, len(c['t']))
    return [(dict(c, t=m.group(0), x0=c['x0'] + w * m.start(), x1=c['x0'] + w * m.end()), _value(m.group(0))) for m in re.finditer(_NUM, c['t'])]


def _figures(r):
    return any(_several(c) and re.search(r'\d{3}', c['t']) or _PAIR.match(c['t']) and re.search(r'\d{3}.*\d{3}', c['t']) or _PRICE.match(c['t']) and re.search(r'\d{3}|\.\d\d', c['t']) and not sizes(c['t']) for c in r.cells)


def _stack(rows, i, j):
    """The headings of rows i … j-1, each over its own column: "40 ft, below" over "22T" is one."""
    top = []
    for r in rows[i:j]:
        for c in r.cells:
            t = _mend(c['t']) if r.ocr else c['t']
            on = [k for k in top if _over(c, k) > .3 * min(c['x1'] - c['x0'], k['x1'] - k['x0'])]
            if len(on) == 1:
                on[0]['t'] += ' ' + t
                on[0]['x0'], on[0]['x1'] = min(on[0]['x0'], c['x0']), max(on[0]['x1'], c['x1'])
            elif not on:
                top.append(dict(c, t=t))
            elif any(sizes(k['t']) for k in on) or _PIECE.match(t):                # a word under two headings: the nearest
                k = min(on, key=lambda k: abs(_mid(k) - _mid(c)))
                k['t'] += ' ' + t
            else:
                top = [k for k in top if k not in on] + [dict(k, t=k['t']) for k in on]
    return top


def _left_of(cars):
    """Where the prices under the lorries of the heading may begin: a heading in the middle of a wide column, its prices at the left of it."""
    return cars[0]['x0'] - (max(40, .5 * min(_mid(b) - _mid(a) for a, b in zip(cars, cars[1:]))) if len(cars) > 1 else 120)


def _figured(q, cars):
    """Does the row have a price under the lorries of the heading?"""
    near = _left_of(cars)
    return any((_PRICE.match(c['t']) and re.search(r'\d{3}|\.\d\d', c['t']) or _several(c)) and _mid(c) > near for c in q.cells)


def _lead(rows, j):
    """How many rows over the first prices are the first lines of their place ("EXAMPLE GLOVE SDN BHD," a little above the prices, "IPOH, PERAK" a little under)."""
    r = rows[j]
    first = min((c['x0'] for c in r.cells if _PRICE.match(c['t']) and re.search(r'\d{3}|\.\d\d', c['t']) or _several(c)), default=0)
    here = [c for c in r.cells if c['x1'] < first]
    n = 0
    while n < 2 and j - 1 - n > 0:
        q, low = rows[j - 1 - n], rows[j - n]
        t = q.text
        if q.page != r.page or q.src != r.src or low.y - q.y > 15 or len(q.cells) > 2 or any(c['x0'] > first or _role(c['t']) or sizes(c['t']) for c in q.cells) or not re.search(r'[A-Za-z]{3}', t) or re.search(r'[:;]|\d{3}', t):
            break
        if here and not re.search(r'[,&/-]\W*$', t) and not re.match(r'\W*(?:sdn|bhd)\b', low.text, _F) and low.y - q.y > 9:
            break
        n += 1
    return n


def _more_of(rows, j, lead, cars, side):
    """The lines of the places of a table with the lorries on top that have no price beside them: {'mine': the rows, 'above': {row of prices: rows}, 'below': …}.
    Each belongs to the line of a place it stands closer to; among lines without prices, to the nearest prices."""
    r, none = rows[j], {'mine': set(), 'above': {}, 'below': {}}
    if not side:
        return none
    lo, hi = side[0]['x0'], cars[0]['x0']
    loose, paid, i = [], [], j - lead
    while i < len(rows) and rows[i].page == r.page and rows[i].src == r.src and (i == j - lead or rows[i].y - rows[i - 1].y <= 42):
        q = rows[i]
        if _figured(q, cars):
            if EXTRA.search(' '.join(c['t'] for c in q.cells if not _PRICE.match(c['t']))):
                break
            paid.append(i)
        elif len(q.cells) <= 2 and re.search(r'[A-Za-z]{2}', q.text) and not re.search(r'[:;]|\bRM\b|\d{3}', q.text) and not EXTRA.search(q.text) and all(_over(c, {'x0': lo, 'x1': hi}) > 0 and c['x0'] < hi for c in q.cells) and not _END.match(q.text):
            loose.append(i)
        else:
            break
        i += 1
    while loose and paid and loose[-1] > paid[-1] and rows[loose[-1]].y - rows[loose[-1] - 1].y > 18:
        loose.pop()                                                          # "Thank you." under the table
    if paid:
        for k in range(paid[-1] + 1, (loose[-1] if loose else 0) + 1):
            if rows[k].y - rows[k - 1].y > 18:
                loose = [x for x in loose if x < k]
                break
    loose = [x for x in loose if j - lead <= x and paid]
    if not loose:
        return none
    said = [k for k in sorted(loose + paid) if k in loose or any(c['x1'] < hi and re.search(r'[A-Za-z]{3}', c['t']) for c in rows[k].cells)]      # the rows with a line of a place
    of = {k: k for k in paid}
    todo = [k for k in loose if not re.search(r'\b(?:region|zone|area|utara|selatan|timur|barat|north\w*|south\w*|east\w*|west\w*)\b', rows[k].text, _F)]
    left = {}
    for k in todo:
        n = said.index(k)
        up, dn = said[n - 1] if n else None, said[n + 1] if n + 1 < len(said) else None
        a, b = rows[k].y - rows[up].y if up is not None else 999, rows[dn].y - rows[k].y if dn is not None else 999
        left[k] = None if abs(a - b) <= 2 else up if a < b else dn
    for k in todo:
        at, seen = k, set()
        while at not in of and at not in seen and left.get(at) is not None:
            seen.add(at)
            at = left[at]
        if at in of and at in paid:
            of[k] = at
    for k in [k for k in todo if k not in of]:                                # lines with their prices between them: together with the line they stand by, to the nearest prices
        same = [k] + [x for x in todo if x not in of and x != k and (left.get(k) == x or left.get(x) == k)]
        y = sum(rows[x].y for x in same) / len(same)
        best = min(paid, key=lambda p: abs(rows[p].y - y))
        for x in same:
            of[x] = best
    out = {'mine': set(loose), 'above': {}, 'below': {}}
    for k in sorted(todo):
        out['above' if k < of[k] else 'below'].setdefault(of[k], []).append(k)
    return out


def _across(rows, head):
    """A table with the lorries as its headings, a row for each place: ([line], …) as _sheet. The heading row(s) with the sizes stand over the prices."""
    for j in range(1, len(rows)):
        r = rows[j]
        if not _figures(r) or _figures(rows[j - 1]) or rows[j - 1].page != r.page or rows[j - 1].src != r.src:
            continue
        ways, chain = [], True
        lead = _lead(rows, j)                                                 # the first line of the first place stands above its prices
        for i in range(j - 1 - lead, max(-1, j - 5 - lead), -1):
            if rows[i].page != r.page or rows[i].src != r.src or rows[i + 1].y - rows[i].y > (42 if i == j - 1 - lead else 26) or _figures(rows[i]) or i and _figures(rows[i - 1]) and rows[i].y - rows[i - 1].y <= 18:
                break
            top = _stack(rows, i, j - lead)
            part = [c for c in rows[i].cells if _PIECE.match(_mend(c['t']) if r.ocr else c['t']) and re.search(r'[A-Za-z]{2}|\d', c['t']) and not re.search(r'\d[/.-]\d{1,2}[/.-]\d|\d{4}', c['t'])]      # its words are a part of the sizes: they begin here
            of = len(part) >= .5 * len(rows[i].cells)
            ways.append((len([c for c in top if len(sizes(c['t'])) == 1]) - 2 * len([c for c in top if len(sizes(c['t'])) > 1]), i, top, of and chain))
            chain = chain and (of or i == j - 1 - lead or all(_role(c['t']) for c in rows[i].cells))      # "To | Example Mill" above the table is no part of its heading
        n = max((w[0] for w in ways), default=0)
        ways = [w for w in ways if w[0] == n]
        n, i, top, _ = (min((w for w in ways if w[3]), key=lambda w: w[1], default=None) or max(ways, key=lambda w: w[1])) if ways else (0, 0, [], False)
        cars = [c for c in top if len(sizes(c['t'])) == 1]
        if n < 1 or not cars or any(len(sizes(c['t'])) > 1 for c in top) or any(len(c['t']) > 34 and re.search(r'\b(?:from|to|dari|ke|transport\w*|deliver\w*|charges?)\b', c['t'], _F) for c in cars):
            continue
        for q in reversed(rows[max(0, i - 2):i]):                             # "From", "Destination" stand one row higher than the sizes
            if q.page == r.page and q.src == r.src and 0 < rows[i].y - q.y <= 40:
                for c in q.cells:
                    if _role(c['t']) in ('from', 'to', 'route', 'state', 'desc', 'no', 'note') and len(c['t']) <= 24 and not any(_over(c, k) > .3 * min(c['x1'] - c['x0'], k['x1'] - k['x0']) for k in top):
                        top.append(dict(c))
        cars.sort(key=lambda c: c['x0'])
        side = [c for c in top if c not in cars and c['x1'] < cars[0]['x1']]
        for c in side + cars:
            c['k'] = _role(c['t']) if c not in cars else 'rate'
        ends_ = [c for c in side if c['k'] in ('from', 'to', 'route', 'desc')]
        _widen(rows, {'cols': sorted(side + cars, key=lambda c: c['x0']), 'end': j}, len(rows))
        lines, used, end, gone = [], set(range(i, j)), j, []
        more = _more_of(rows, j, lead, cars, side)
        while end < len(rows) and rows[end].page == r.page and rows[end].src == r.src and (end == j or rows[end].y - rows[end - 1].y <= 42):
            q = rows[end]
            if end in more['mine']:                                           # a line of a place that has its prices on another row
                used.add(end)
                end += 1
                continue
            fig, words = [], []
            for c in q.cells:
                m = _PRICE.match(c['t'])
                p = _several(c)
                near = _left_of(cars)
                if m and (m.group('c') or re.search(r'\d{3}|\.\d\d', m.group('v'))) and _mid(c) > near:
                    if len(cars) == 1 and abs(_mid(c) - _mid(cars[0])) > 110:      # "10 TON LORRY" at the left, the prices far to the right: a line over its places
                        return None
                    fig.append((c, _value(m.group('v'))))
                elif p and all(re.search(r'\d{3}|\.\d\d', x['t']) for x, _ in p) and _mid(c) > near:
                    fig += p
                elif not _ONLY_RM.match(c['t']):
                    words.append(c)
            if fig:
                at = {}
                fig.sort(key=lambda x: x[0]['x0'])
                for n_, (c, v) in enumerate(fig):
                    k = n_ if len(fig) == len(cars) else min(range(len(cars)), key=lambda n: abs(_mid(c) - _mid(cars[n])))
                    if k in at:
                        return None
                    at[k] = v
                label = ' '.join(w['t'] for w in words)
                if EXTRA.search(label) or len(label) > 120:
                    break
                if end == j and any(sizes(_mend(w['t']) if q.ocr else w['t']) and _PIECE.match(_mend(w['t']) if q.ocr else w['t']) for w in words):
                    break                                                     # its own lorry in the row: "10T, 24ft" above it is the row before, whose price a scan lost
                place = {}
                for w in [w for k_ in more['above'].get(end, ()) for w in rows[k_].cells] + words + [w for k_ in more['below'].get(end, ()) for w in rows[k_].cells]:
                    if w['x0'] > _left_of(cars) and (not side or w['x0'] > max(c['x1'] for c in side)):      # "TBA", "4S0.O0", a remark: under the lorries, no place
                        continue
                    h = _col(w, side) if side else None
                    if not h and len(ends_) == 1:                             # the only heading of a place, centred over long and short names
                        h = ends_[0]
                    k = _role(h['t']) if h else ''
                    if k in ('from', 'to', 'route', 'desc', 'note', 'state'):
                        place[k] = (place.get(k, '') + ' ' + w['t']).strip()
                if place.get('state') and place.get('to') and place['state'].lower() not in place['to'].lower():
                    place['to'] += ', ' + place['state']
                for k in range(len(cars)) if lines or len(at) > 1 or len(cars) < 3 else ():
                    if k in at:
                        continue
                    said = next((w['t'] for w in words if _NO_PRICE.match(w['t']) and min(range(len(cars)), key=lambda n: abs(_mid(w) - _mid(cars[n]))) == k and _mid(w) > near), '')      # noqa: B023
                    asked = _asked_for(said)
                    if asked or q.ocr and not said:
                        g = sizes(cars[k]['t'])[0]
                        gone.append({'i': end, 'key': key(g), 'name': _said(cars[k]['t'], g, _kind_in(cars[k]['t'])), 'from': place.get('from', ''), 'to': place.get('to', '') or (place.get('desc', '') if not _ROADS.search(place.get('desc', '')) else ''),
                                     'route': place.get('route', ''), 'said': '', 'asked': asked})
                for k in sorted(at):
                    g = sizes(cars[k]['t'])[0]
                    lines.append({'x': {'i': end, 'r': q, 'unit': 'TRIP'}, 'name': _said(cars[k]['t'], g, _kind_in(cars[k]['t'])), 'key': key(g), 'g': g, 'v': at[k], 'back': None, 'amount': None, 'qty': None, 'from': place.get('from', ''),
                                  'to': place.get('to', '') or (place.get('desc', '') if not _ROADS.search(place.get('desc', '')) else ''), 'route': place.get('route', ''), 'words': label, 'note': place.get('note', ''), 'own': True})
                used.add(end)
            elif lines and words and len(words) <= 2 and q.y - rows[end - 1].y <= 18 and side and not _END.match(q.text) and len(q.text) <= 70 and not re.search(r'[:;]|\bRM\b|\d{3}', q.text) and not EXTRA.search(q.text) and all(_over(w, {'x0': side[0]['x0'], 'x1': cars[0]['x0']}) > 0 for w in words):
                for w in words:                                             # "Bukit Contoh," over "Kedah": the place goes on
                    k = _role(_col(w, side)['t']) if _col(w, side) else ''
                    for l in [l for l in lines if l['x']['i'] == max(x['x']['i'] for x in lines)]:
                        if k in ('from', 'to'):
                            l[k] = (l[k] + ' ' + w['t']).strip()
                used.add(end)
            else:
                break
            end += 1
        if len({_ident(l) for l in lines + gone}) >= max(1, len(cars) * .6):
            if sum(1 for o in gone if not o['asked']) > max(2, .25 * (len(lines) + len(gone))):      # many empty cells: a list that does not go everywhere with every lorry
                gone = [o for o in gone if o['asked']]
            return lines, [], used, gone
    return None


_ABOUT = re.compile(rf"\b(?:lorry|lori|size|type|types|of|for|by|using|with|rates?|prices?|charges?|transport(?:ation)?|deliver(?:y|ies)|capacity|kapasiti|saiz|harga|kadar|per|trips?|one|way|{_BODY}|{_CAR}|{_GLUE})\b", _F)


def _places_on_top(rows):
    """A row for each lorry, a column for each place ("LORRY | KULIM | IPOH" over "10 TON | 1,150.00 | 850.00", or "SUBANG TO KULIM"): as _across, or None."""
    money = lambda c: _PRICE.match(c['t']) and re.search(r'\d{3}|\.\d\d', c['t']) and not sizes(c['t'])      # noqa: E731
    for j in range(1, len(rows)):
        r = rows[j]
        left = [c for c in r.cells if not money(c)]
        if not (_figures(r) and left and len(sizes(' '.join(c['t'] for c in left))) == 1) or _figures(rows[j - 1]):
            continue
        first = min((c['x0'] for c in r.cells if money(c)), default=None)
        if first is None:
            continue
        best = []
        for i in range(j - 1, max(-1, j - 4), -1):
            if rows[i].page != r.page or rows[i].src != r.src or rows[i + 1].y - rows[i].y > (42 if i == j - 1 else 20) or _figures(rows[i]):
                break
            top = [c for c in _stack(rows, i, j) if _mid(c) > first - 40]
            ends = [_two_ends(c['t']) or ('', _clean_place(c['t'])) for c in top]
            if len(top) >= 2 and all(_known(b) and (not a or _known(a)) for a, b in ends):
                best = [(c, a, b, i) for c, (a, b) in zip(top, ends)]
        if not best:
            continue
        lines, used, end = [], set(range(best[0][3], j)), j
        while end < len(rows) and rows[end].page == r.page and rows[end].src == r.src and (end == j or rows[end].y - rows[end - 1].y <= 42):
            q = rows[end]
            paid, said = [c for c in q.cells if money(c)], re.sub(r'\s+', ' ', ' '.join(_mend(c['t']) if q.ocr else c['t'] for c in q.cells if not money(c) and not _ONLY_RM.match(c['t']) and not _NO_PRICE.match(c['t'])))
            g = sizes(said)
            if not paid or len(g) != 1 or EXTRA.search(said) or len(paid) > len(best):
                break
            at = {}
            for n, c in enumerate(paid):
                k = n if len(paid) == len(best) else min(range(len(best)), key=lambda n: abs(_mid(c) - _mid(best[n][0])))      # noqa: B023
                if k in at:
                    return None
                at[k] = _value(_PRICE.match(c['t']).group('v'))
            for k in sorted(at):
                lines.append({'x': {'i': end, 'r': q, 'unit': 'TRIP'}, 'name': _said(said, g[0], _kind_in(said)), 'key': key(g[0]), 'g': g[0], 'v': at[k], 'back': None, 'amount': None, 'qty': None,
                              'from': best[k][1], 'to': best[k][2], 'route': '', 'words': said, 'note': '', 'own': True})
            used.add(end)
            end += 1
        if len(lines) >= 2 and len({l['to'] for l in lines}) >= 2:
            return lines, [], used, []
    return None


def _grouped(rows):
    """The lorry in a line of its own, and under it the places with their prices ("10 TON LORRY" / "Kulim  1,150.00" / "Ipoh  850.00" / "40FT TRAILER" / …):
    (lines, extras, rows used, []) as _across, or None."""
    lines, extra, used, cur, roles = [], [], set(), None, []
    for i, r in enumerate(rows):
        x = _row(r, i, None)
        said = re.sub(r'^\W*(?:\d{1,2}|[a-j])\s*[.)]\s+', '', ' '.join(c['t'] for c in x['texts'])).strip()
        g = sizes(said)
        if x['v'] is None:
            if len(g) == 1 and len(said) <= 60 and len(re.findall(r'[A-Za-z]', _ABOUT.sub(' ', said[:g[0]['a']] + ' ' + said[g[0]['b']:]))) <= 2:
                cur = (said, g[0])
                used.add(i)
            elif any(_role(c['t']) for c in r.cells) and all(_role(c['t']) for c in r.cells):
                roles = [dict(c, k=_role(c['t'])) for c in r.cells if _role(c['t']) in ('from', 'to')]
            elif _END.match(r.text) or g:
                cur = None
            continue
        if x.get('many') or re.search(r'\b(?:total|jumlah|deposit|discount)\b', said, _F):
            continue
        if EXTRA.search(said):
            if lines:
                extra.append({'x': x, 'name': re.sub(r'\s+', ' ', said).strip(' -\u2013\u2014:.'), 'size': _extra_size(said, g), 'more': False})
                used.add(i)
            continue
        if g:
            return None                                                       # every price has its own lorry
        if not cur or not re.search(r'[A-Za-z]{3}', said):
            continue
        at = {k: ' '.join(c['t'] for c in x['texts'] if any(h['k'] == k and _over(c, h) > -20 for h in roles)) for k in ('from', 'to')} if len(roles) == 2 else {}
        ends = (at['from'], at['to']) if at.get('from') and at.get('to') else _two_ends(said) or ('', said)
        lines.append({'x': {'i': i, 'r': r, 'unit': x['unit']}, 'name': _said(cur[0], cur[1], _kind_in(cur[0])), 'key': key(cur[1]), 'g': cur[1], 'v': x['v'], 'back': None, 'amount': None, 'qty': None,
                      'from': ends[0], 'to': ends[1], 'route': '', 'words': said, 'note': '', 'own': True})
        used.add(i)
    if len(lines) < 2 or sum(1 for l in lines if _known(l['to'])) < .6 * len(lines) or any(len(l['to']) > 60 for l in lines) or sum(1 for l in lines if len(l['x']['r'].cells) > 1) < .6 * len(lines):
        return None                                                           # (the lines of a message are read by quote_chat.py)
    return lines, extra, used, []


# ── the trip ──────────────────────────────────────────────────────────────────────────────────────────────────────────
_CO = r'(?:sdn\.?\s*bhd\.?|berhad|\(m\)|plt|enterprise|trading|holdings?|industr(?:y|ies)|corporation|resources|sdn|bhd)'
_CODE = re.compile(r'(?<![A-Z0-9])((?:PB|MP|ST|PX|SB|BP|HD|PQ|PZ)\s?-?\s?\d{3,5}T?)(?![A-Z0-9])')
_PROJECT = re.compile(r'\b(?:project|projek|job)\s*(?:code|no\.?|number|ref(?:erence)?\.?|kod|id)?\s*[:#.\-–]*\s*((?-i:[A-Z]{1,4})\s?-?\s?\d{3,6}(?:-\d+)?[A-Z]?)\b', _F)
_OURS = re.compile(r'boiler\s*-?\s*mech|\bBSB\b', _F)
_STATE = r'(?:perak|kedah|perlis|penang|pulau\s+pinang|selangor|johor|melaka|malacca|negeri\s+sembilan|n\.?\s?sembilan|pahang|terengganu|kelantan|kuala\s+lumpur|putrajaya|wilayah\s+persekutuan|sabah|sarawak|labuan|singapore|thailand)'


def ours(name):
    """Our own company, also as a scan misreads it ("Boi1ermech", "Bolermech Sdn Bhd")."""
    t = str(name or '')
    if _OURS.search(t):
        return True
    w = re.sub(r'[^a-z]', '', (re.findall(r"[A-Za-z0-9|!]+", t) or [''])[0].lower().replace('0', 'o').replace('1', 'l').replace('|', 'l').replace('!', 'l'))
    import difflib
    return len(w) >= 8 and (w.endswith('ermech') or difflib.SequenceMatcher(None, w, 'boilermech').ratio() >= .8)


def _clean_place(v):
    v = re.sub(r'(?<=[A-Za-z.)])(?:\s+/\s*|\s*/\s+)(?=[A-Z])', ' / ', re.sub(r'\s+', ' ', str(v or '')))      # "Klang" over "/Subang Jaya"
    v = re.split(r'\s*[(\[]?\s*\b(?:project|projek|job\s*(?:no|code)|proj\.)', v, maxsplit=1, flags=_F)[0]
    v = re.sub(r'(?<=[a-z])\s*\(\s*\d{1,3}\s?[A-Za-z?]{0,4}\s*\)\s*$', '', v)      # "Kulim (107)": the lorry, as a scan has it
    v = _CODE.split(re.sub(r'\b(PB|MP|BP|HD|PQ|PZ)\s?O(?=\d{2,4}\b)', r'\g<1>0', v))[0]      # ("PBO912": its 0 as a scan reads it)
    v = re.sub(r'\s*\b(?:as\s+(?:below|follows?|per)|as\s+follow\w*|seperti|berikut|below|per\s+trip|by|using|with|dengan|for|via|is|are|was|at\s+rm|rm\s*\d.*|\d+\s*(?:trips?|ton|t|ft)\b.*)\s*:?\s*$', '', v, flags=_F)
    v = re.sub(r'(?<!\w)[\'‘’`´“”"]+(?=[A-Za-z])', '', v)                         # ("Subang ‘Jaya": a speck of a scan)
    v = re.sub(r'(?<=,)\s*[:;.|~*•_°-]+\s*(?=[A-Za-z])', ' ', v)                   # ("Example Mill, : Kulim")
    v = re.sub(r'^[^A-Za-z0-9(]+', '', v).strip(' ,.;:=-–—|_/([“”"\'§*•~°')      # ("§ Gua Musang": a ruled line of the table)
    v = re.sub(r'\b[LlJj1|]poh\b', 'Ipoh', re.sub(r'\b[LJ1|]POH\b', 'IPOH', v))   # its capital I as a scan reads it
    while v.endswith(')') and v.count(')') > v.count('('):                      # "(Subang-Kulim) ="
        v = v[:-1].strip(' ,.;:=-–—|_/')
    return v + ')' if v.count('(') > v.count(')') else v


@functools.lru_cache(maxsize=1)
def _closed():
    """{"nibongtebal": "nibong tebal"}: the towns of two words as a scan that lost the space writes them."""
    import route_side
    return {k.replace(' ', ''): k for k, _, _, here in route_side._rows() if here and ' ' in k}


def _split(v):
    """A place with the customer's name before it: "Example Glove Sdn Bhd, Kulim, Kedah" → ('Example Glove Sdn Bhd', 'Kulim, Kedah')."""
    v = _clean_place(v)
    parts = v.split(',')
    if any(' ' not in p.strip() and len(p.strip()) >= 7 and p.strip().lower() in _closed() for p in parts):
        v = ', '.join(_closed().get(p.strip().lower(), p.strip()).title() if p.strip().lower() in _closed() else p.strip() for p in parts)
    m = re.match(rf'^(?P<c>.{{2,70}}?\b(?:sdn\.?\s*bhd\.?|berhad|plt|enterprise|bhd\.?|co\.?,?\s*ltd\.?|pte\.?\s*ltd\.?))(?:\s*\([^)]*\))?\s*[,;/–—-]*\s*(?P<p>.*)$', v, _F)
    if m:
        return QT_case(m.group('c').strip(' ,')), QT_case(m.group('p').strip(' ,.;-–—'))
    parts = [x.strip() for x in v.split(',') if x.strip()]
    if len(parts) >= 2 and _town(parts[-1]) and not _town(parts[0]):          # "Example Mill, Kulim, Kedah"
        k = next((i for i in range(1, len(parts)) if _town(parts[i])), None)
        if k and re.search(r'\b(?:mill|kilang|factory|ladang|estate|plant|glove|industries|site|works|warehouse|jaya|emas|oil)\b', parts[0], _F):
            return QT_case(', '.join(parts[:k])), QT_case(', '.join(parts[k:]))
    m = re.match(r'^(?P<c>.{2,60}?\b(?:mill|kilang|factory|estate|plant|glove|industries|warehouse))\s+(?P<p>[A-Za-z][A-Za-z ,]{3,50})$', v, _F)      # "Example Mill Kulim"
    if m and _town(m.group('p').split(',')[0]) and not _town(m.group('c')):
        return QT_case(m.group('c')), QT_case(m.group('p'))
    return '', QT_case(v)


def QT_case(v):
    """"GUA MUSANG, KELANTAN" → "Gua Musang, Kelantan" (GUA is no abbreviation, a company's ABC is)."""
    import quote_text_read as QT
    import route_side
    s = str(QT.name_case(route_side.proper(v)) or '')
    return s[:1].upper() + s[1:]                                             # ("Lorry 1 ton from cola eey Subang" would name no place)


def _town(t):
    """Is it the name of a town or a state that is known."""
    import route_side
    w = re.sub(r'[^a-z ]', ' ', str(t or '').lower()).strip()
    return bool(w) and (re.fullmatch(_STATE, w, _F) is not None or bool(route_side.where(t)[0]))


def _good(v):
    return bool(v) and 3 <= len(v) <= 110 and bool(re.search(r'[A-Za-z]{3}', v)) and not re.search(r'\bRM\s*\d|\d{3,}\.\d\d', v)


def _trip(rows, used, head, lines, skip=()):
    """{'from', 'to', 'site'}: the trip of the paper. In the order a reader looks: the two columns, "From : / To :", a sentence with both, a title with
    the destination alone, the customer and the town under the project number."""
    cols = {c['k']: c for c in (head['cols'] if head else []) if c['k'] in ('from', 'to', 'route')}
    A, B, C = [], [], []
    body = [i for i in sorted(used)]
    lo, hi = (min(body), max(body)) if body else (0, 0)
    low = _bottom(rows, hi, len(rows), head['cols']) if head else hi + 2
    near = [r for i, r in enumerate(rows) if (head['end'] if head else lo) <= i < low and r.page == rows[lo].page and r.src == rows[lo].src]
    # the columns: a place for each row, or one cell beside all of them
    far = lambda r, on: min((abs(rows[i].y - r.y) for i in on if rows[i].page == r.page and rows[i].src == r.src), default=999)      # noqa: E731
    beside = [r for r in near if not skip or far(r, used) <= far(r, skip)]      # (not the cells of a row that has no price)
    for k in ('from', 'to'):
        if k not in cols:
            continue
        if _each(lines, k):
            continue                                                        # (each row has its own: _places)
        got = []
        for r in beside:
            for c in r.cells:
                if EXTRA.search(c['t']) or re.match(r'\W*(?:remarks?|notes?|nota|catatan)\b|\s*[-•*·]\s', c['t'], _F):
                    continue
                h = _col(c, head['cols'])
                on = [q for q in head['cols'] if _over(c, q) > 3]
                if len(on) > 1:                                             # a remark across the table — or two short cells that stand close
                    w = c['t'].split()
                    if len(on) != 2 or not 2 <= len(w) <= 5 or k not in (on[0]['k'], on[1]['k']) or c['x1'] - c['x0'] > 150:
                        continue
                    at = (on[0]['x1'] + on[1]['x0']) / 2
                    size = (c['x1'] - c['x0']) / max(1, len(c['t']))
                    cut = min(range(1, len(w)), key=lambda n: abs(c['x0'] + size * len(' '.join(w[:n])) - at))
                    got.append(' '.join(w[:cut] if on[0]['k'] == k else w[cut:]))
                    continue
                if h is not None and h['k'] == k and _over(c, h) > 0 and re.search(r'[A-Za-z]{2}|/', c['t']) and not sizes(c['t']) and not _PRICE.match(c['t']):
                    got.append(c['t'].strip())
        v = ' '.join(t for n, t in enumerate(got) if t.lower() not in [g.lower() for g in got[:n]])      # (the same place in every row is one)
        if _good(v):
            (A if k == 'from' else B).append(v)
    head_ = rows[:max(lo, 1)] if used else rows[:40]
    other = {id(rows[i]) for i in skip}                                         # the rows of other trips that have no price
    head_ = [r for r in head_ if id(r) not in other]
    words = head_ + [r for r in near if r not in head_ and id(r) not in other]
    label = lambda rx, r: next((m for c in range(len(r.cells)) for m in [re.match(rx, ' '.join(x['t'] for x in r.cells[c:c + 2]) if c + 1 < len(r.cells) and re.fullmatch(r'\W*(?:from|to|dari|ke|destination|origin|deliver(?:y)?(?:\s+to)?|pick\s*-?\s*up(?:\s+from)?|loading(?:\s+at)?|unloading(?:\s+at)?)\s*:?\W*', r.cells[c]['t'], _F) else r.cells[c]['t'], _F)] if m), None)      # noqa: E731
    f = t = ''
    fi, back = None, None
    for i, r in enumerate(words):
        m = label(r'^\W*(?:from|dari|origin|pick\s*-?\s*up(?:\s+(?:from|at|point))?|loading(?:\s+(?:at|point))?|collection(?:\s+(?:from|at|point))?)\s*[:–-]\s*(?P<v>[A-Za-z].{2,90})$', r)
        if m and not f and _good(_clean_place(m.group('v'))) and '@' not in m.group('v'):
            f, fi = m.group('v'), i
        m = label(r'^\W*(?:to|ke|destination|deliver(?:y|ed)?(?:\s+(?:to|at|point|address))?|unloading(?:\s+(?:at|point))?|drop(?:\s*-?\s*off)?(?:\s+(?:at|point))?|site)\s*[:–-]\s*(?P<v>[A-Za-z].{2,90})$', r)
        if m and not t and ours(m.group('v')) and fi is not None and 0 <= i - fi <= 2 and not ours(f):
            back = 'Boilermech, Subang'                                      # goods fetched for us: "From : Example Steel, Kulim" over "To : Boilermech Sdn Bhd"
        if m and not t and _good(_clean_place(m.group('v'))) and not ours(m.group('v')) and '@' not in m.group('v') and not re.search(r'\b(?:attn|mr|ms|mrs|puan|encik)\b', m.group('v'), _F):
            t = m.group('v')
    if f:
        A.append(f)
    if t:
        B.append(t)
    if not (f and t):                                                          # both in one cell of a workbook: "Transportation charges From : Klang To : Example Glove Sdn Bhd"
        m = next((m for r in words for c in r.cells for m in [re.search(r'\b(?:from|dari)\s*:\s*(?P<a>[A-Z][^:]{2,70}?)\s+(?:to|ke)\s*:\s*(?P<b>[A-Z][^:]{2,90}?)\s*$', c['t'], re.I)] if m), None)
        if m and not ours(m.group('b')):
            A.append(m.group('a'))
            B.append(m.group('b'))
    # a sentence, a title: "Transportation from A to B by 10T, 24ft", also over two lines of its own column
    text = [l['words'] for l in lines if len(l.get('words') or '') > 24]
    for i, r in enumerate(words):
        for c in r.cells:
            t = c['t'].strip()
            if len(t) < 6 or _PRICE.match(t):
                continue
            n = next((d['t'].strip() for q in words[i + 1:i + 4] if q.page == r.page and q.src == r.src and 0 < q.y - r.y <= 24 for d in q.cells if _over(d, c) > .5 * min(d['x1'] - d['x0'], c['x1'] - c['x0']) and re.search(r'[A-Za-z]{2}', d['t'])), '')
            both = t + ' ' + n if n and len(t) > 14 and not re.search(r':\s*\S|@|\bRM\b', n) and not ours(n) and not sizes(n) else ''
            text += [both, t] if both and (t.endswith((',', '&', '/')) or re.search(r'\b(?:to|ke|from|dari|and|by)$', t, _F)) else [t, both] if both else [t]
        if len(r.cells) > 1:
            text.append(r.text)
    maybe = None
    for x in text:
        x = re.sub(rf'\s*[-–:]?\s*(?:RM|MYR)\s*(?:{_NUM}).*$', '', x, flags=_F)
        m = re.search(r'\b(?:from|dari|ex)\s+(?P<a>[A-Z][^:;]{2,70}?)\s+(?:to|ke)\s+(?P<b>[A-Z][^:;]{2,110}?)(?=\s*(?:[:;]|\.\s|\.?$|\s(?:by|using|with|via|as\s+(?:below|follows)|dengan|per\s+trip|for\s+\d)\b))', x, re.I)
        if m and not re.search(r'\b(?:monday|friday|time|date|office|am|pm)\b', m.group('a'), _F) and not EXTRA.search(x[:m.start()]):
            a, b = _clean_place(m.group('a')), _clean_place(m.group('b'))
            g = sizes(b)
            b = _clean_place(b[:g[0]['a']]) if g else b
            if _good(a) and _good(b) and ours(b) and not ours(a) and (_town(a) or _town(_split(a)[1])):
                back = back or 'Boilermech, Subang'
            if _good(a) and _good(b) and (not ours(b) or back):
                p = _split(b)[1]
                if ours(b) or _town(p) or _town(p.split(',')[0]):
                    A.append(a)
                    if not ours(b):
                        B.append(b)
                    maybe = None
                    break
                maybe = maybe or (a, b)                                       # a place nobody knows, or half of its name ("… ke Pasir" / "Gudang, Johor")
    if maybe:
        A.append(maybe[0])
        B.append(maybe[1])
    if not A:                                                                  # "Subang Jaya to Kulim, Kedah", "Transport Klang - Kulim": both are places that are known
        for x in text + [r.text for r in rows[lo:hi + 1] if id(r) not in other]:
            x = re.sub(r'^\W*(?:\d{1,2}|[a-z])\s*[.)]?\s+(?=[A-Z])', '', re.sub(rf'\s*(?:RM|MYR)?\s*(?:{_NUM})(?:\s+(?:{_NUM}))*\s*$', '', x, flags=_F))
            m = re.match(r'^\W*(?:(?:transport(?:ation)?|deliver(?:y|ies)|lorry|trip|route|haulage|trucking|charges?|rates?|for|:)\s*)*(?P<a>[A-Z][^:;]{2,60}?)\s*(?:\s(?:to|ke)\s|→|->|>|\s[-–—]{1,3}\s)\s*(?P<b>[A-Z][^:;]{2,110}?)\W*$', x, re.I)
            if not m:
                continue
            a, b = _clean_place(m.group('a')), _clean_place(m.group('b'))
            s, p = _split(b)
            if (ours(a) or _town(a) and not re.search(r'\d{3}|\bjalan\b', a, _F)) and (_town(p) or _town(p.split(',')[0])) and not ours(b) and _good(a) and _good(b):
                A.append(a)
                B.append(b)
                break
    if not A:                                                                  # "From Rawang", "Pick up from Rawang" in a line of its own
        v = next((m.group('v') for r in words if len(r.cells) == 1 for m in [re.match(r'^\W*(?:pick\s*-?\s*up\s+|collect(?:ion)?\s+)?(?:from|ex|dari)\s+(?P<v>[A-Z][^:;]{2,40}?)\W*$', r.text, _F)] if m and _known(m.group('v'))), '')
        if v:
            A.append(_clean_place(v))
    if not A:
        m = next((m for x in text for m in [re.search(r'\bex[\s-]+(?P<a>[A-Z][^:;(]{2,50}?)(?=\s*(?:[:;(]|$|\sto\s))', x, re.I)] if m and (ours(m.group('a')) or _town(_clean_place(m.group('a'))))), None)
        m = m or next((m for x in text + [r.text for r in head_] for m in [re.search(r'\b(?:rates?|charges?|transport(?:ation)?|deliver(?:y|ies)|lorry|trips?|price\s*list|haulage)\b[^:;]{0,40}?\b(?:from|dari)\s*:?\s+(?P<a>[A-Z][^:;(]{2,50}?)\W*$', x, re.I)]
                       if m and (ours(m.group('a')) or _town(_clean_place(m.group('a'))))), None)                       # "LORRY RATES FROM RAWANG" over a list of destinations
        if m:
            A.append(_clean_place(m.group('a')))
    for x in text:
        m = re.search(r'\b(?:transport(?:ation)?|deliver(?:y|ies)|trucking|haulage|lorry|pengangkutan|penghantaran)\b[^:;–]{0,24}?(?:\s(?:charges?|rates?|services?|cost))?\s*(?::|–|-|\bto\b|\bke\b)\s*(?:to\s+)?(?P<b>[A-Z][^:;]{2,110}?)\s*(?=[:;]|$)', x, re.I)
        if m and not re.search(r'\b(?:from|dari)\b', x, _F) and not re.search(r'\bfor\s*:?\s*$|\bno\b', x[:m.start('b')], _F):
            b = _clean_place(m.group('b'))
            s, p = _split(b)
            if _good(b) and not ours(b) and not re.search(r'\d{3}|\b(?:charges?|rates?)\b', b, _F) and (_town(p) or _town(p.split(',')[0]) or s):
                C.append(b)
                break

    def whole(i, c):
        """A cell and, when that makes the name of a town of it, the line under it ("Example Glove Sdn Bhd, Alor" / "Setar")."""
        v = c['t'].strip()
        for n in head_[i + 1:i + 3]:
            if n.page == head_[i].page and 0 < n.y - head_[i].y <= 19:
                d = next((d for d in n.cells if _over(d, c) > .5 * min(d['x1'] - d['x0'], c['x1'] - c['x0']) and not re.search(r'[:@]|\d{3}', d['t']) and not ours(d['t'])), None)
                if d and (v.endswith(',') or _town(_split(v + ' ' + d['t'])[1]) and not _town(_split(v)[1])):
                    return v + ' ' + d['t'].strip()
        return v
    for i, r in enumerate(head_):                                              # "Project code : PB 0958" over "Example Glove, Kulim"
        if not (_PROJECT.search(r.text) or _CODE.search(r.text)):
            continue
        at = next((c for c in r.cells if _PROJECT.search(c['t']) or _CODE.search(c['t'])), r.cells[0])
        m = _PROJECT.search(at['t']) or _CODE.search(at['t'])
        v = at['t'][m.end():].strip(' ,.-–')
        if re.match(r'[A-Z]', v) and len(v) <= 90 and not re.search(r'[:@]|\d{4}', v) and _split(v)[0] and _town(_split(v)[1]) and not ours(v):      # all in one cell of an e-mail
            C.append(v)
            break
        for n_, q in enumerate(head_[i + 1:i + 3], i + 1):
            if q.page != r.page or q.y - r.y > 34:
                break
            c = next((c for c in q.cells if _over(c, at) > .3 * min(c['x1'] - c['x0'], at['x1'] - at['x0'])), None)
            if c is None or re.search(r'[:@]|\d{4}', c['t']) or ours(c['t']):
                continue
            v = whole(n_, c)
            s, p = _split(v)
            if _good(v) and (s or _town(p) or ',' in v):
                C.append(v)
            break
        break
    if not any(_town(p) or _town(p.split(',')[0]) for x in B + C for p in _split(x)[1:] if p):      # the town alone near the head ("Example Glove Sdn Bhd, Kulim")
        for i, r in enumerate(head_):
            for c in r.cells:
                if re.search(r'\d{3}|[:@]|\bjalan\b|\blot\b', c['t'], _F) or r is rows[0]:
                    continue
                v = whole(i, c)
                s, p = _split(v)
                if s and p and _town(p) and not ours(s):
                    C.append(v)
    out = {'from': '', 'to': '', 'site': ''}
    if A:
        s, p = _split(A[0])
        out['from'] = 'Boilermech, Subang' if ours(A[0]) and (not p or ours(p)) else (p or s if not ours(s) or p else 'Boilermech, Subang')
    got = [_split(x) for x in B + C]
    out['site'] = next((s for s, _ in got if s and not ours(s)), '')
    towns = [p for s, p in got if p and (_town(p) or _town(p.split(',')[0]))]
    state = lambda p: re.fullmatch(r'\W*' + _STATE + r'\W*', p, _F) is not None      # noqa: E731
    best = next((p for p in towns if not state(p)), towns[0] if towns else '') or next((p for _, p in got if p), '')
    if best and ',' not in best and not state(best):                           # "Kulim" on one line, "Kedah" on another
        best += next((', ' + p.strip(' ,') for p in towns if state(p) and p.strip(' ,').lower() not in best.lower()), '')
    for p in towns[1:]:                                                        # "Kulim" in the table, "KULIM, KEDAH" in the title: the fuller one
        if p.lower().startswith(best.lower()) and len(p) > len(best) and ',' in p:
            best = p
    out['to'] = back or best or out['site']
    if back:
        out['site'] = ''
        out['from'] = QT_case(', '.join(x for x in _split(A[0]) if x)) if A else ''
    if not out['site'] and got:
        plain = [p for _, p in got if p and p != best and not _town(p)]
        out['site'] = plain[0] if plain and len(plain[0]) <= 60 and best else ''
    return out


def _known(t):
    """Is there a town that is known in it, or our own name?"""
    return ours(t) or any(_town(p) or _town(p.split(',')[0]) for p in _split(t) if p)


def _each(lines, k):
    """Has every row its own place in this column? Two lines of one cell beside two prices ("Example Glove Sdn" / "Bhd, Taiping") are not two places. One that a scan
    misread ("Lumul, Perak") among others that are known is a place too: its price is never one for the place above it. Nor is a place nobody knows ("Example
    Mill") the rest of the cell above it when every row says both ends, and one end again and again."""
    v = [str(l.get(k) or '').strip() for l in lines]
    if len(v) < 2 or not all(v) or any(re.match(r'\W*(?:sdn|bhd)\b', x, _F) for x in v):
        return False
    n = sum(1 for x in v if _known(x))
    if len({x.lower() for x in v}) == 1 or n == len(v) or len(v) > 2 and n >= .6 * len(v) and all(_good(x) for x in v):
        return True
    if not all(_good(x) for x in v) or any(re.search(r'[,/&-]\W*$|\bsdn\W*$', x, _F) or re.match(r'[a-z(,]', x) for x in v):
        return False
    if all(l.get('own') for l in lines):                                       # one row of prices for each place
        return True
    o = [str(l.get('to' if k == 'from' else 'from') or '').strip().lower() for l in lines]
    return all(o) and (len(set(o)) == 1 or all(l['x'].get('no') for l in lines))


def _two_ends(v, strict=True):
    """The From and the To of a cell "Subang - Kulim", "Klang to Example Mill, Taiping"; None when one of them is no place that is known (strict), or no place."""
    m = re.match(r'^\W*(?:from\s+)?(?P<a>[A-Z][^:;]{2,60}?)\s*(?:\s(?:to|ke)\s|→|->|>|\s?[-–—]{1,3}\s|\s[-–—]{1,3}\s?)\s*(?P<b>[A-Z][^:;]{2,90}?)\W*$', str(v or ''), re.I)
    if not m:
        import quote_chat
        t = str(v or '').strip()
        p = list(quote_chat._towns().finditer(t))                             # "Prai Temerloh": a scan lost the dash
        if len(p) == 2 and not re.sub(r'[\W_]', '', t[:p[0].start()] + t[p[0].end():p[1].start()] + t[p[1].end():]) and p[0].group('o').lower() != p[1].group('o').lower():
            return _clean_place(p[0].group('o')), _clean_place(p[1].group('o'))
        if len(p) > 1 and not re.search(r'\w', t[:p[0].start()]) and p[0].group('o').lower() != p[-1].group('o').lower() and re.match(r'\s+[A-Z]', t[p[0].end():]):
            return _clean_place(p[0].group('o')), _clean_place(t[p[0].end():])     # "Nilai  Example Glove Sdn Bhd, Lumut"
        return None
    a, b = _clean_place(m.group('a')), _clean_place(m.group('b'))
    return (a, b) if (_known(a) and _known(b) if strict else _good(a) and _good(b)) else None


def _sentence_ends(t, strict=True):
    """The From and the To a line of the table writes in its own words: "Transport from Klang to Example Mill, Kulim by 10T lorry"."""
    t = re.sub(rf'\s*(?:RM|MYR)\s*(?:{_NUM}).*$', '', str(t or ''), flags=_F)
    for g in reversed(sizes(t)):
        t = t[:g['a']] + ' | ' + t[g['b']:]
    m = re.search(r'\b(?:from|dari|ex)\s+(?P<a>[A-Z][^:;|]{2,60}?)\s+(?:to|ke)\s+(?P<b>[A-Z][^:;|]{2,90}?)(?=\s*(?:[:;|(]|\.\s|\.?$|\s(?:by|using|with|via|dengan|per\s+trip)\b))', t, re.I)
    return _two_ends(m.group('a') + ' - ' + m.group('b'), strict) if m and not EXTRA.search(t[:m.start()]) else None


def _any_ends(t, strict=True):
    """… or "Rawang - Ipoh (10T)": both places are known, the lorry stands beside them."""
    got = _sentence_ends(t, strict)
    if got:
        return got
    t = re.sub(rf'\s*(?:RM|MYR)\s*(?:{_NUM}).*$', '', str(t or ''), flags=_F)
    for g in reversed(sizes(t)):
        t = t[:g['a']] + ' ' + t[g['b']:]
    return _two_ends(re.sub(r'\(\s*\)', ' ', re.sub(r'^\W*(?:\d{1,2}|[a-j])\s*[.)]\s+', '', t)).strip(' ,;:.()-\u2013'))


def _own_ends(lines):
    """Every price with its own trip: in a column "Route" ("Subang - Kulim") or in the words of its line. Those a scan misread are kept as they are read: they are
    another place, not the one of the line above."""
    if len(lines) < 2 or any(l.get('from') or l.get('to') for l in lines):
        return
    way, k = (_two_ends, 'route') if any(l.get('route') for l in lines) else (_sentence_ends, 'said')
    ends = [way(l.get(k)) for l in lines]
    if k == 'said' and not any(ends):
        ends = [_any_ends(l.get(k)) for l in lines]
        ends = ends if all(ends) else [None] * len(lines)
    if any(ends) and not all(ends):                                            # the trip is said once, its other lorries under it (or beside it) with nothing in that cell
        bare = [not re.search(r'[A-Za-z]{3}', re.sub(rf'\b(?:{_CAR}|{_BODY}|{_GLUE}|\d+|tons?|tonnes?|tonners?|tan|mt|ft|feet|foot|footers?|kaki|t)\b', ' ', str(l.get(k) or ''), flags=_F)) for l in lines]
        for i in range(len(lines)):
            if not ends[i] and bare[i]:
                ends[i] = next((ends[j] for j in range(i - 1, -1, -1) if ends[j]), None) or next(e for e in ends if e)
    if any(ends) and not all(ends) and (k == 'route' or sum(1 for e in ends if e) >= .5 * len(ends)):
        ends = [e or way(l.get(k), False) or ('', re.sub(r'\s+', ' ', str(l.get(k) or '')).strip()[:70] if k == 'route' else '') for e, l in zip(ends, lines)]
    if ends and all(ends):
        for l, (a, b) in zip(lines, ends):
            l['from'], l['to'] = a or (next(x for x, _ in ends if x) if k == 'said' else 'Unknown place'), b or 'Unknown place'
            l['dim'] = l.get('dim') or not b or k == 'route' and not a         # marked on the form: never the price of the place above it


def _places(lines, trip):
    """A price for several destinations: the one of the title (else the first) is the trip of the paper; the others say where they go. The same for lorries that
    start from several places."""
    for l in lines:                                                            # "Subang ‘Jaya" is Subang Jaya
        for k in ('from', 'to'):
            if l.get(k):
                l[k] = re.sub(r'(?<!\w)[\'‘’`´“”"]+(?=[A-Za-z])', '', l[k])
    if any(l.get('own') and not l.get('to') for l in lines) and any(l.get('to') for l in lines):      # "10T lorry RM 650 per day" beside "Subang to Kulim 10T RM 1,150"
        return _places([l for l in lines if l.get('to')], trip)
    if len(lines) > 1 and _each(lines, 'from') and (len({l['from'].strip().lower() for l in lines}) > 1 or _known(lines[0]['from'])):
        near = lambda a, b: bool(a and b) and (ours(a) and ours(b) or a.split(',')[0].strip().lower() == b.split(',')[0].strip().lower() or a.lower() in b.lower() or b.lower() in a.lower())      # noqa: E731
        named = lambda v: 'Boilermech, Subang' if ours(v) and re.search(r'boiler\s?mech|subang', v, _F) else QT_case(_clean_place(v))      # noqa: E731
        if not trip['from'] or not any(near(l['from'], trip['from']) for l in lines):
            trip['from'] = named(lines[0]['from'])
        for l in lines:
            if not near(l['from'], trip['from']):
                l['off'] = named(l['from'])
    if not trip['from'] and lines[0].get('from') and (len(lines) == 1 or _each(lines, 'from')) and (ours(lines[0]['from']) or _good(_clean_place(lines[0]['from']))):
        v = lines[0]['from']
        trip['from'] = 'Boilermech, Subang' if ours(v) else QT_case(_clean_place(v))
    if not (_each(lines, 'to') or len(lines) == 1 and lines[0].get('to') and not trip['to']):
        return
    each = [_split(l['to'])[1] or _split(l['to'])[0] for l in lines]
    # a scan: one place that nobody knows among others that are known ("KEUANG", "GUA MUGANG") is one to be checked
    for v in (each, [l.get('from') or '' for l in lines]):
        if len(lines) > 2 and .6 * len(lines) <= sum(1 for p in v if p and _known(p)) < len(lines):
            for l, p in zip(lines, v):
                if p and l['x'].get('r') is not None and l['x']['r'].ocr and not _known(p):
                    l['x']['vague'] = True
    same = lambda a, b: a and b and (a.split(',')[0].strip().lower() == b.split(',')[0].strip().lower() or a.lower() in b.lower() or b.lower() in a.lower())      # noqa: E731
    main = next((p for p in each if same(p, trip['to'])), '') or next(p for p in each if p)
    if not trip['to'] or not any(same(p, trip['to']) for p in each):
        trip['to'] = trip['to'] if trip['to'] and len(set(each)) == 1 and _town(trip['to']) and not _known(main) else main
    elif len(main) > len(trip['to']) and ',' in main:
        trip['to'] = main
    elif _known(main) and trip['to'].lower().startswith(main.lower() + ' ') and re.search(r'[A-Za-z]{2}', re.sub(_STATE, ' ', trip['to'][len(main):], flags=_F)):
        trip['to'] = main                                                     # "Lumut Cargo": the cell of the next column is no part of the place
    mine = [l for l, p in zip(lines, each) if not p or same(p, main)]
    if not trip['from']:
        v = next((l['from'] for l in mine if l.get('from')), '')
        if v:
            trip['from'] = 'Boilermech, Subang' if ours(v) else QT_case(_clean_place(v))
    site = next((_split(l['to'])[0] for l in mine if l.get('to') and _split(l['to'])[0]), '')
    trip['site'] = trip['site'] or (site if site != trip['to'] else '')
    for l, p in zip(lines, each):
        if p and not same(p, main):
            l['away'] = p


# ── the heading of the paper ──────────────────────────────────────────────────────────────────────────────────────────
_REG = re.compile(r'^\W*(?P<n>[A-Z0-9][A-Za-z0-9&.\'’()/ -]{3,70}?)\s*[(,\[]\s*(?:(?:co(?:mpany)?|reg(?:istration)?)\.?\s*(?:no\.?)?\s*:?\s*)?(?P<r>[A-Z]{0,3}\s?\d{5,14}(?:\s*-?\s*[A-Z0-9])?(?:\s*\(\s*[A-Z]{0,3}\d{4,9}\s*-?\s*[A-Z]\s*\))?)\s*[)\]]*\W*$')


_ADDRESS = re.compile(r'\b(?:jalan|jln|lorong|persiaran|lebuh|taman|kampung|kg|batu|blok?|level|lot|unit|no\.?\s*\d|tel|telephone|phone|h/?p|hp|mobile|fax|e-?mail|www|co\.?\s*(?:reg\.?\s*)?no|reg(?:istration)?\.?\s*no|roc|ssm)\b|\b\d{5}\b', _F)
_NO_NAME = re.compile(r'[:@?]|\d{3}|^\W*(?:to|from|for)\b|\b(?:quotation|quote|sebut\s+harga|rates?|prices?|charges?|tariff|list|page|date|ref|invoice|proposal|mr|ms|mrs|puan|encik|attn|dear|jalan|jln|lot|tel|thank|regards|subject|your|our|we)\b', _F)
_CLOSING = re.compile(r'^\W*(?:yours?\s+(?:faithfully|sincerely|truly)|(?:best|kind|warm)?\s*regards|thank\s+you|thanks|yang\s+benar|sekian)\b', _F)


def _signed_for(rows):
    """The haulier in the signature: "For Example Haulage", "For and on behalf of" over its name, or a line of a company right under "Yours faithfully,"."""
    import quote_text_read as QT
    for i in range(len(rows) - 1, max(-1, len(rows) - 16), -1):
        if not _CLOSING.match(rows[i].text):
            continue
        for j in range(i + 1, min(len(rows), i + 4)):
            if rows[j].page != rows[i].page or rows[j].src != rows[i].src:
                break
            t = rows[j].cells[0]['t'].strip()
            m = re.match(r'^\W*(?:for\s+and\s+on\s+behalf\s+of|on\s+behalf\s+of|b\s*/?\s*p|for|bagi\s+pihak)\b\s*[:,]?\s*(?P<n>.*)$', t, _F)
            n = m.group('n') if m else t
            if m and not n.strip(' .,:_-') and j + 1 < len(rows):
                n = rows[j + 1].cells[0]['t']
            n = re.sub(r'\s*[(,\[]\s*(?:co\b|reg\b|[A-Z]{0,3}\s?\d{5,}).*$', '', n, flags=_F).strip(' .,:_-')
            if ours(n) or not re.match(r'[A-Z0-9]', n) or len(re.findall(r'[A-Za-z]', n)) < 4 or len(n) > 64 or _NO_NAME.search(n):
                continue
            if m or QT.COMPANY.search(n):
                return n
    return ''


def _first_line(rows):
    """The name at the head of a page that says nowhere else that it is a company: words alone on the first lines, an address or a telephone number beside or under them."""
    for i, r in enumerate(rows[:3]):
        if r.page != rows[0].page or re.match(r'\W*(?:to|attn|messrs|quotation|dear|date|ref)\b', r.text, _F):
            return ''
        t = re.sub(r'\s+', ' ', r.cells[0]['t']).strip(' ,.-')
        words = re.findall(r'[A-Za-z]{3,}', t)
        if len(t) > 64 or _NO_NAME.search(t) or _ADDRESS.search(t) or ours(t) or not re.match(r'[A-Z0-9]', t) or len(''.join(words)) < 6 or r.ocr and (len(words) < 2 or re.search(r'[^A-Za-z0-9 &.,\'’()-]', t) or any(not (w.isupper() or w.istitle()) for w in words)):
            continue
        if any(_ADDRESS.search(c['t']) for q in rows[i:i + 4] if q.page == r.page and q.y - r.y <= 70 for c in q.cells if c is not r.cells[0]):
            return t
    return ''


def _whole_name(rows, top):
    """A name in large letters that goes on in the next line ("BETA LORRY TRANSPORT SDN" over "BHD")."""
    for i, r in enumerate(rows[:3]):
        c = r.cells[0]
        if re.sub(r'\s+', ' ', c['t']).strip(' ,.-') != top:
            continue
        for q in rows[i + 1:i + 4]:
            d = q.cells[0]
            if q.page != r.page or q.y - r.y > 30:
                break
            t = re.sub(r'\s+', ' ', d['t']).strip(' ,-')
            if abs(d['x0'] - c['x0']) > 3 or not re.match(r'[A-Za-z(&]', t):
                continue
            if _NO_NAME.search(t) or _ADDRESS.search(t) or len(t) > 40:
                break
            if re.match(r'^(?:sdn\.?\s*)?(?:bhd|berhad)\.?$', t, _F) or q.y - r.y >= 16 and len(t.split()) <= 2 and (t.isupper() == top.isupper()) and t[:1].isupper():
                return top + ' ' + t
            break
        break
    return top


def letterhead(rows):
    """The company at the top of the page with its registration number beside its name ("EXAMPLE HAULAGE TRADING (NS0000001-A)"), or the one whose
    "terms and conditions of sale" the paper is under. Never our own, however a scan reads it."""
    import quote_text_read as QT
    fold = lambda t: re.sub(r'[^a-z0-9]|sdn|bhd', '', str(t).lower())      # noqa: E731
    text = [r.text for r in rows]
    signed = next((m.group('n').strip(' .,') for t in [' '.join(text)] for m in [re.search(r'\bsubject\s+to\s+(?:the\s+)?(?P<n>(?-i:[A-Z0-9])[\w&.\'’() -]{3,60}?)(?:[\'’]s)?\s+(?:standard\s+|general\s+)?(?:trading\s+)?terms\s*(?:and|&)\s*conditions?\b', t, _F)] if m), '')
    signed = '' if ours(signed) or re.match(r'(?:our|the|this|these|following|above|company|availability|confirmation)\b', signed, _F) else signed
    top = ''
    for r in rows[:6]:
        if r.page != rows[0].page:
            break
        for c in r.cells:
            m = _REG.match(c['t'])
            if m and not ours(m.group('n')) and len(re.findall(r'[A-Za-z]', m.group('n'))) >= 4 and not re.search(r'\b(?:jalan|lot|tel|fax|quotation|no\.?)\b', m.group('n'), _F):
                top = m.group('n').strip(' ,.-')
                break
        if top:
            break
    if not top and not signed and rows and rows[0].src != 'body':
        foot = {fold(c['t']) for r in rows[-10:] for c in r.cells if r is not rows[0]}
        for r in rows[:3]:
            t = re.sub(r'\s+', ' ', r.cells[0]['t']).strip(' ,.-') if len(r.cells) <= 2 else ''
            if 4 <= len(re.findall(r'[A-Za-z]', t)) and len(t) <= 64 and not _NO_NAME.search(t) and not ours(t) \
                    and (fold(t) in foot or QT.COMPANY.search(t)):
                top = t
                break
    if not top and not signed and rows:
        top = _signed_for(rows) or (_first_line(rows) if rows[0].src != 'body' else '')
    top = _whole_name(rows, top) if top else top
    if not top and signed:
        top = next((c['t'].strip() for r in rows[:5] for c in r.cells if fold(signed) and fold(c['t']).startswith(fold(signed)[:12]) and len(c['t']) <= 70), '')
    top = re.sub(r'\s*[(,]?\s*(?:co\.?|company|reg\.?|registration)?\s*(?:reg\.?\s*)?(?:no\.?\s*)?:?\s*\d{10,14}\s*(?:\(.*)?$', '', top, flags=_F).strip(' ,.-(')
    if not top:
        return QT_case(signed)
    # written in small letters anywhere on the page, it is written so
    small = next((re.sub(r'\s+', ' ', m.group(0)).strip() for t in text[1:] for m in [re.search(r'(?<![\w@.])' + r'[\s&(),.\'-]*?\s+'.join(re.escape(w) for w in re.findall(r'\w+', top)) + r'\)?(?![\w@])', t, _F)] if m and not m.group(0).isupper() and not m.group(0).islower()), '')
    if small or not top.isupper():
        return small or top
    as_signed = {w.upper(): w for w in signed.split() if not w.isupper()}     # "Example 2 Go Logistic" in the conditions: Go, not GO
    return ' '.join(as_signed.get(w, x) for w, x in zip(top.split(), QT_case(top).split()))


def _project(rows, ref):
    """The project number of the paper: beside its label ("Project code : PB 0958"), else a code of ours in the title ("… KULIM (PB0958)"), also one
    broken over two lines, and one a scan reads with the letter O."""
    flat = lambda t: re.sub(r'(?<=[A-Z]{2})[Oo](?=\d)', '0', re.sub(r'[\s-]', '', t)).upper()      # noqa: E731
    mine = re.sub(r'\W', '', str(ref or '')).upper()
    text = [re.sub(r'\b(PB|ST|MP)(\s?)[Oo](?=\d{3}\b)', r'\g<1>\g<2>0', r.text) for r in rows]
    text += [a + ' ' + b for a, b, p, q in zip(text, text[1:], rows, rows[1:]) if p.page == q.page and 0 < q.y - p.y <= 22]
    for t in text:
        m = _PROJECT.search(t)
        if m and flat(m.group(1)) not in mine:
            return flat(m.group(1))
    for t in text:
        for m in _CODE.finditer(t):
            if re.search(r'\b(?:ref(?:erence)?|quotation|quote|invoice|qtn)\s*(?:no\.?|number|#)?\s*[:.]?\s*$', t[:m.start()], _F) or flat(m.group(1)) in mine:
                continue
            return flat(m.group(1))
    return ''


def _tax(text):
    """(the SST rate, does it come on top of the prices): "The price given above does not include tax", "revised subject to SST 6%"."""
    p = re.search(r'\b(\d{1,2}(?:\.\d)?)\s*%\s*(?:of\s+)?(?:service\s+tax|sales\s+tax|sst|gst|tax)', text, _F) or re.search(r'\b(?:service\s+tax|sales\s+tax|sst|gst|tax)\)?\s*(?:of|at|@|rate|is|:|-|\()?\s*(\d{1,2}(?:\.\d)?)\s*%', text, _F)
    rate = float(p.group(1)) if p and 0 < float(p.group(1)) <= 20 else None
    if re.search(r'(?<!not )(?<!not be )\b(?:inclusive\s+of|includ(?:es?|ing|ed)|incl\.?|termasuk)\s+(?:the\s+)?(?:\d{1,2}\s*%\s*)?(?:of\s+)?(?:service\s+tax|sst|gst|tax)\b', re.sub(r'\b(?:do(?:es)?|is|are|be|was|yet|not|tidak|belum)\s+(?:not\s+|yet\s+)?(?:inclu|termasuk)\w*', ' ', text, flags=_F), _F):
        return rate, False
    if rate or re.search(r'\b(?:sst|gst|(?:service|sales)\s+tax)\s+(?:is\s+|are\s+)?(?:not\s+(?:yet\s+)?included|excluded|extra|on\s+top|to\s+be\s+added)\b', text, _F) or re.search(r'\b(?:exclud\w*|exclusive\s+of|excl\.?|not\s+inclu\w+|does\s+not\s+include|before|plus|subject\s+to|\+|tidak\s+termasuk|belum\s+termasuk)\W+(?:of\s+)?(?:any\s+)?(?:\w+\s+){0,2}?(?:service\s+tax|sst|gst|tax)\b', text, _F):
        return rate, True
    return rate, None


# ── the charges that stand in the conditions ──────────────────────────────────────────────────────────────────────────
_WHEN = ((r'cancel\w*|pembatalan', 'Last minute cancellation', 'TRIP'), (r'over\s*-?\s*night|bermalam', 'Overnight', 'DAY'), (r'waiting|menunggu|stand\s*-?\s*by|detention|demurrage', 'Waiting time', 'HOUR'),
         (r'helpers?|labou?rs?|attendants?|kelindan|manpower', 'Labour', 'UNIT'), (r'(?:add\w*|extra|multi)\W+(?:pick|drop|point|stop|deliver|location)\w*', 'Additional point', 'UNIT'),
         (r'sundays?|public\s+holidays?|weekends?', 'Sunday or public holiday', 'TRIP'), (r're-?\s*deliver\w*|return(?:ed)?\s+(?:trip|goods)', 'Re-delivery', 'TRIP'))


def _sentences(rows, used):
    """The conditions one after another, each with the lines it goes on over."""
    out, mark = [], r'^\W*(?:\d{1,2}|[a-z]|[ivx]{1,4})\s*[.)]\s*|^\s*[-•*·]\s+'
    for i, r in enumerate(rows):
        if i in used:
            continue
        p = rows[i - 1] if i else None
        on = bool(out) and p is not None and i - 1 not in used and p.page == r.page and p.src == r.src and 0 < r.y - p.y <= 18 and not re.match(mark, r.text, _F) \
            and len(p.text) >= 50 and not p.text.rstrip().endswith((':', '.'))
        if on:
            out[-1] += ' ' + r.text
        else:
            out.append(re.sub(mark, '', r.text, flags=_F))
    return out


def _conditions(rows, used, had):
    """"RM 250.00 will be charged on last minute cancellation." → a fee that is charged only when it happens."""
    out = []
    for t in _sentences(rows, used):
        m = re.findall(rf'(?:RM|MYR)\s*({_NUM})', t, _F)
        if len(m) != 1 or re.search(r'\b(?:liab\w*|insur\w*|deposit|maximum\s+claim|paid|credit\s+limit|value)\b', t, _F):
            continue
        v = _value(m[0])
        for rx, name, unit in _WHEN:
            w = re.search(rf'\b(?:{rx})\b', t, _F)
            if w and name == 'Additional point':                     # 1D55: a pick-up or a drop-off point is said: a job with a stop on the way looks for it
                pick, drop = re.search(r'\bpick\s*-?\s*up|\bcollect\w*', t, _F), re.search(r'\bdrops?\b|\bdeliver\w*|\bunload\w*', t, _F)
                name = 'Additional pick up / drop point' if pick and drop else 'Additional pick up point' if pick else 'Additional drop point' if drop else name
            if w and not any(abs(v - x) < .006 and n == name for x, n in had):
                after = re.search(r'(?:after|exceed(?:ing|s)?|more\s+than|beyond|above|selepas)\s+(?:the\s+first\s+)?(\d+)\s*(hours?|hrs?|jam)', t, _F)
                label = t.split(':')[0].strip() if ':' in t and len(t.split(':')[0]) <= 48 and re.search(rf'\b(?:{rx})\b', t.split(':')[0], _F) and not re.search(r'\bRM\b', t.split(':')[0]) else name + (f' after {after.group(1)} hours' if after and unit == 'HOUR' else '')
                out.append({'description': label[:1].upper() + label[1:], 'rate': v, 'unit': _unit(t[t.find(m[0]):]) or unit, 'cond': 'if', 'fromTerms': True, 'note': t[:200]})
                break
    return out


# ── put together ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _parts(rows):
    """The rows of one page or file after another: [(first, after the last)]."""
    out, a = [], 0
    for i in range(1, len(rows) + 1):
        if i == len(rows) or (rows[i].src, rows[i].page) != (rows[a].src, rows[a].page):
            out.append((a, i))
            a = i
    return out


def _over_page(rows, best, b):
    """The table goes on at the top of the next page: "<10T  100.00" there is one more size of the last thing on this one."""
    head, last = best.get('head'), max(best['used'], default=-9)
    if not head or b >= len(rows) or last < b - 2 or rows[b].page == rows[b - 1].page or rows[b].src != rows[b - 1].src:
        return
    more = best['extras'] and best['extras'][-1]['x']['i'] == last
    for i in range(b, min(b + 8, len(rows))):
        if sum(1 for c in rows[i].cells if _role(c['t'])) >= max(2, len(rows[i].cells) * .6):
            continue                                                           # the headings once more
        x = _row(rows[i], i, head)
        g = [s for c in x['texts'] for s in sizes(c['t'])]
        if x['v'] is None or x.get('many') or len(g) != 1 or not all(_PIECE.match(c['t']) for c in x['texts']) or rows[i].page != rows[b].page:
            break
        t = ' '.join(c['t'] for c in x['texts'])
        if more:
            best['extras'].append({'x': x, 'name': best['extras'][-1]['name'], 'size': _extra_size(t, g), 'more': best['extras'][-1].get('more')})
        else:
            s = sizes(t)
            best['lines'].append({'x': x, 'name': _said(t, s[0], ''), 'key': key(s[0]), 'g': s[0], 'v': x['v'], 'back': x['back'], 'amount': x['amount'], 'qty': x['qty'], 'from': '', 'to': '', 'route': '', 'said': '', 'words': t, 'note': ''})
        best['used'].add(i)


def read(rows, chat=True):
    """{'lines', 'extras', 'used', 'head'} of the first page with a list of lorries, or None. chat: also from the words of a message."""
    for a, b in _parts(rows):
        best = None
        got = _across(rows[a:b], None) or _places_on_top(rows[a:b]) or _grouped(rows[a:b])
        if got:
            lines, extra, used, gone = got
            best = {'lines': lines, 'extras': extra, 'used': {a + i for i in used}, 'head': None, 'across': True, 'open': [dict(o, i=o['i'] + a) for o in gone]}
            for l in lines:
                l['x']['i'] += a
            for e in extra:
                e['x']['i'] += a
            stop = next((i for i in range(a + max(used) + 1, b) if re.match(r'\W*(?:the\s+above|terms|conditions?|remarks?\s*:|kindly|thank)', rows[i].text, _F)), b)
            for i in range(a + max(used) + 1, stop):                            # the additional charges under it
                x = _row(rows[i], i, None)
                t = ' '.join(c['t'] for c in x['texts'])
                if x['v'] is not None and EXTRA.search(t) and len(t) <= 90:
                    n = re.sub(r'\s+', ' ', t).strip(' -–—•*:.@=')
                    g = sizes(n)
                    s = _extra_size(n, g)
                    for q in g[:1]:
                        n = re.sub(r'\s*[(\[]?\s*[<≤]?\s*' + re.escape(n[q['a']:q['b']]) + r'\s*[)\]]?', ' ', n).strip(' -–—:(')
                    best['extras'].append({'x': x, 'name': n, 'size': s, 'more': False})
                    best['used'].add(i)
        heads = [h for i in range(a, b) for h in [_heading(rows, i)] if h and h['end'] < b]
        for h in heads[:4] + [None]:
            start = h['end'] if h else a
            if h:
                _widen(rows, h, b)
            stop = next((i for i in range(start, b) if re.match(r'\W*(?:the\s+above\s+(?:quot|rate|price)|terms\s*(?:and|&)|general\s+(?:terms|conditions?)|kindly|thank\s+you|we\s+(?:hope|trust))', rows[i].text, _F)), b)
            got = _sheet(rows, h, start, stop)
            if got and (best is None or len(got[0]) > len(best['lines']) or len(got[0]) == len(best['lines']) and h and any(c['k'] == 'size' for c in h['cols'])):
                best = {'lines': got[0], 'extras': got[1], 'used': got[2], 'head': h, 'open': got[3], 'bare': got[4]}
            if got and h:
                break
        weak = best is None or (len(best['lines']) < 2 if best.get('across') else not best['head'] or _twice(best['lines']))
        if chat and weak:
            import quote_chat
            got = quote_chat.read(rows[a:b])                                    # the words of a message, without a table
            told = got and all(rows[a + i].src == 'body' or len(rows[a + i].cells) == 1 for i in got['used'])
            if told and (best is None or _twice(best['lines']) or len(got['lines']) > len(best['lines'])
                        or len(got['lines']) == len(best['lines']) and len({(l['from'], l['to']) for l in got['lines']}) > 1 and not any(l['to'] or l['route'] for l in best['lines'])):
                for l in got['lines']:
                    l['x']['i'] += a
                return {**got, 'used': {a + i for i in got['used']}}
            if told and best and len({(l['from'], l['to']) for l in got['lines']}) == 1:
                best['ends'] = (got['lines'][0]['from'], got['lines'][0]['to'])
        if best:
            _over_page(rows, best, b)
            return best
    return None


def _twice(lines):
    """True when two of them have the same lorry and the same trip: a price stands beside a place that is not its own."""
    k = [(_ident(l), l['from'].lower(), l['to'].lower(), l['route'].lower()) for l in lines]
    return len(set(k)) < len(k)


def better(out, doc, rows):
    """See above. Whatever goes wrong, the general reading stands."""
    try:
        import quote_rows
        rows = [r for r in rows if not quote_rows.no_charge(r.text)]           # 1D72: "Our liability is limited to RM 50,000.00" is the price of no lorry
        new = _better(out, doc, rows) or out
        if new is out and out.get('mode') == 'Land' and not out.get('supplier') and rows and not doc.get('_under'):
            new = dict(out, supplier=letterhead(rows))                         # its lorry was understood, its head was not
        if doc.get('_under'):
            return new
        new = _route(new, rows) or new
        left = _left(new, rows)
        return dict(new, _left=left) if left else new
    except Exception:  # noqa: BLE001 — a help only
        return out


def _left(out, rows):
    """The prices that stand alone in a cell of a paper about lorries and are in none of its fees: shown to the user, never lost in silence."""
    text = '\n'.join(r.text for r in rows)
    if out.get('mode') not in ('Land', '', None) and not out.get('lorry') and any(l.get('rate') for l in out.get('lines') or []) or not _MEASURE.search(text) or not _ROADS.search(text) or _OTHER.search(text):
        return []
    t = out.get('quotedTotal') or {}
    have = {round(abs(v), 2) for l in out.get('lines') or [] for r in [l.get('rate') or 0] for v in (r, l.get('amount') or 0, l.get('min') or 0, r * (l.get('qty') or 1)) if v} | {round(v, 2) for v in t.values() if isinstance(v, (int, float))}
    have |= {round(v * k, 2) for v in have for k in (1.06, 1.08, .06, .08)}
    res, seen = [], set()
    for i, r in enumerate(rows):
        if re.search(r'\b(?:total|jumlah|sst|service\s+tax|deposit|discount|balance|paid|insur\w*|value)\b', r.text, _F):
            continue
        for c in r.cells:
            m = _PRICE.match(c['t'].strip())
            v = round(_value(m.group('v')), 2) if m else 0
            if not m or v < 10 or v in have or v in seen or not (m.group('c') or re.search(r'\.\d\d$', m.group('v'))) or _no_money(rows, i, c, True):
                continue
            seen.add(v)
            res.append({'amount': 'RM ' + format(v, ',.2f'), 'text': r.text[:100]})
    return res[:8] if abs(sum(seen) - sum(have)) > .02 or len(seen) > 1 else []


def _route(out, rows):
    """A message about one trip, read well by the general reader but for its two ends ("Subang-Kulim, Kedah")."""
    a, b = str(out.get('origin') or ''), str(out.get('destination') or '')
    if a and b and not (len(a) > 2 and a.lower() in b.lower()) and _known(b) and not re.search(r'\d|\.\s', a) or not rows or not any(sizes(r.text) for r in rows):
        return None
    import quote_chat
    got = quote_chat.read(rows)
    ends = {(l['from'], l['to']) for l in got['lines']} if got else set()
    if len(ends) != 1 or not all(rows[i].src == 'body' or len(rows[i].cells) == 1 for i in got['used']):
        return None
    f, t = next(iter(ends))
    if not t or not _known(t) or f and not _known(f):
        return None
    s, p = _split(t)
    return dict(out, origin=f or (a if a.lower() not in b.lower() else ''), destination=p or s, consignee=out.get('consignee') or s)


# "RM 85.00 per metric ton", "RM 45/MT": carried by weight, whatever the lorry
_BY_TON = re.compile(rf'(?:{_NUM})\s*(?:nett?\s*)?(?:/|\bper\b)\s*(?:metric\s+|m/?)?(?:tonn?e?s?|mt|kgs?|cbm|m3)\b(?!\s*(?:lorr|lori|truck|trailer))', _F)


def _by_itself(out):
    """True when the fees of the general reading come to the total that is printed: nobody reads such a paper better."""
    t = out.get('quotedTotal') or {}
    main = [l for l in out.get('lines') or [] if l.get('rate') and not l.get('cond') and not l.get('alt') and not l.get('fromTerms')]
    if len(main) < 2 or not (t.get('before') or t.get('total')) or any(l.get('exRate') or l.get('pctOf') for l in main):
        return False
    s = sum(l.get('amount') or l['rate'] * max(l.get('qty') or 1, l.get('min') or 0) for l in main)
    return any(v and abs(s - v) < .011 for v in (t.get('before'), t.get('total')))


_COUNTED = re.compile(r'^\W*(?:.*\b(?:km|kms|kilomet(?:er|re)s?|distance|jarak|mileage)\b.*|(?:no\.?\s*of\s*)?(?:days?|hari)|(?:transit|lead)\s*(?:time|days?).*)\W*$', _F)


def _no_money(rows, i, c, any_=False):
    """A number under "KM", "Distance", "Days": how far it is, how long it takes (any_: also under "Weight", with two decimals)."""
    if re.search(r'\bRM\b', c['t'], _F) or not any_ and re.search(r'\.\d\d', c['t']):
        return False
    for r in reversed(rows[max(0, i - 60):i]):
        if r.page != rows[i].page or r.src != rows[i].src:
            break
        d = next((d for d in r.cells if _over(d, c) > .3 * min(d['x1'] - d['x0'], c['x1'] - c['x0']) and re.search(r'[A-Za-z]{2}', d['t'])), None)
        if d:
            return _COUNTED.match(d['t']) is not None or any_ and re.search(r'\b(?:weight|kgs?|cbm|m3|volume|qty|quantity|sizes?|dimensions?|tonnage|length|width|height)\b', d['t'], _F) is not None
    return False


def _lost(out, fees, rows):
    """The prices of the general reading, printed as money on the paper ("RM 650", "650.00"), that are in none of these fees."""
    text = '\n'.join(_CODE.sub(' ', r.text) for r in rows)
    alone = {round(_value(m.group('v')), 2) for i, r in enumerate(rows) for c in r.cells for m in [_PRICE.match(c['t'].strip())] if m and not _no_money(rows, i, c)}      # a cell of a table with nothing but this number
    have = {round(v, 2) for f in fees for v in (f.get('rate'), f.get('amount')) if v}
    t = out.get('quotedTotal') or {}
    have |= {round(v, 2) for v in (t.get('before'), t.get('sst'), t.get('total')) if v}
    lost, scan = [], any(r.ocr for r in rows)
    for l in out.get('lines') or []:
        v = l.get('rate')
        if not v or scan and abs(v) < 10 or round(abs(v), 2) in have or any(abs(v - a - b) < .006 for a in have for b in have if a != b):
            continue
        a, b, c = format(abs(v), ',.2f'), format(abs(v), '.2f'), format(abs(v), ',g')
        if round(abs(v), 2) in alone and abs(v) > 40 or re.search(rf'(?<![\w.,/-])(?:{re.escape(a)}|{re.escape(b)})(?![\d%]|[.,]\d)|(?:\bRM|\bMYR|\bR\s?M|\b(?:SGD|USD|EUR|IDR|THB|CNY|RMB|GBP|AUD)|\$)[ \t]*[.:]?[ \t]*(?:{re.escape(c)}|{abs(v):g})(?![\d%]|[.,]\d)', text, _F):
            lost.append(v)
    return lost


def _load(k):
    """What a lorry carries, to put the sizes in order: '10T' → 10, '40ft' → 140; None for a low loader, a lorry crane, 20 ft alone."""
    return 100 + float(k[:-2]) if re.fullmatch(r'[\d.]+ft', k) and float(k[:-2]) >= 40 else float(k[:-1]) if re.fullmatch(r'[\d.]+T', k) else None


def _out_of_line(lines):
    """On a scan: the price of a larger lorry that is less than that of a smaller one for the same trip ("810 / 20 / 1,130": a figure is lost). The one without
    which the others are in order; {id of the line}."""
    trips = {}
    for l in lines:
        if l['x']['r'].ocr and l['g'] and not l.get('dim') and _load(l['key']) is not None:
            trips.setdefault((l.get('off') or '', l.get('away') or ''), []).append((_load(l['key']), l['v'], id(l)))
    # … and the only one with sen among prices in whole ringgit (233.80 among 1,400.00, 980.00, 2,290.00)
    read = [l for l in lines if l['x']['r'].ocr]
    cents = [l for l in read if abs(l['v'] - round(l['v'])) > .004]
    out = {id(cents[0])} if len(cents) == 1 and len(read) > 2 else set()
    for t in trips.values():
        t.sort(key=lambda x: x[:2])
        level = lambda t: all(b >= a * .97 or x == y for (x, a, _), (y, b, _) in zip(t, t[1:]))      # noqa: E731
        if len(t) >= 3 and not level(t):
            step = lambda t: max(b / a for (_, a, _), (_, b, _) in zip(t, t[1:]))      # noqa: E731
            one = [(step(left), x[2]) for i, x in enumerate(t) for left in [t[:i] + t[i + 1:]] if level(left)]
            out |= {k for s, k in one if s <= 1.5 * min(one)[0]}                 # 810, 20, 1,130: the 20, not the 810
    return out


def _own_trips(lines, ends=None):
    """No word says lorry, but every price has its own trip between places that are known ("Subang - Kulim, 10T, 1,150")."""
    tons = any(l['g'] and l['g']['t'] for l in lines)
    for l in lines:
        a, b = (l['from'], l['to']) if l['from'] or l['to'] else _two_ends(l.get('route')) or ends or ('', '')
        if not ((_known(a) or not a) and _known(b) or tons and (_known(a) or _known(b))):
            return False
    return True


def _needed(out, got):
    """Is the message read better by its places? One trip that the general reader has with all its prices stays in its words ("all in, toll and permit included")."""
    if len({(l['from'].lower(), l['to'].lower()) for l in got['lines']}) > 1:
        return True
    by = {round(l['rate'], 2): l for l in out.get('lines') or [] if l.get('rate')}
    mine = [by.get(round(l['v'], 2)) for l in got['lines']]
    less = lambda m, l: bool(sizes(str(m.get('description') or ''))) and any(l['g'] and l['g'][k] and not any(g[k] for g in sizes(str(m.get('description') or ''))) for k in ('t', 'f'))      # noqa: E731 — ("10 ton" of "Lorry : 10 ton, 24 ft")
    return any(m is None or len(mine) == 1 and less(m, l) for m, l in zip(mine, got['lines'])) or any(m is None or m.get('unit') == 'CONT' or m.get('unit') in ('SHPT', '') and not _ROADS.search(str(m.get('description') or '')) for m in mine) or out.get('mode') in ('FCL', 'LCL')


_JOINED = re.compile(r'(?<=[a-z,])\s?by\s?(?=\d{1,2}(?:\.\d)?\s?(?:tonn?e?r?s?|tan|t|ft|feet|kaki)?\b)')


def _spaced(r):
    """The spaces a scan lost in the words of a trip: "… Mill, Muar, Johorby3ton lorry"."""
    t = [_JOINED.sub(' by ', re.sub(r'\b[Bb]y(?=\d)', 'by ', c['t'])) if len(c['t']) > 24 and re.search(r'by\s?\d', c['t']) else c['t'] for c in r.cells]
    if all(a == c['t'] for a, c in zip(t, r.cells)):
        return r
    q = copy.copy(r)
    q.cells = [dict(c, t=re.sub(r'\s{2,}', ' ', a)) for a, c in zip(t, r.cells)]
    q.text = ' '.join(c['t'] for c in q.cells)
    return q


def _spread(rows):
    """"10T / 40ft" beside "1,150.00 / 1,450.00": two rows of the list. The same list when there is none of it."""
    out = []
    for r in rows:
        cut = lambda t: re.split(r'\s*[/&|]\s*|\s{1,3}(?=(?:RM|MYR)?\s*(?:%s)(?:\s|$))' % _NUM, t.strip())      # noqa: E731
        paid = next((c for c in r.cells for p in [cut(c['t'])] if len(p) > 1 and all(_PRICE.match(x) and re.search(r'\d,\d{3}|\d\.\d\d|\d{3}', x) for x in p)), None)
        prices = cut(paid['t']) if paid else []
        sized, g = None, []
        for c in r.cells if paid else ():
            each = re.split(r'\s*[/&|]\s*|\s+(?:and|or|dan|atau)\s+', c['t'].strip(), flags=_F)      # "10T / 40ft"
            if len(each) != len(prices) or not all(len(sizes(x)) == 1 for x in each):
                each = [c['t'][s['a']:s['b']] for s in sizes(c['t'])]              # "3T 5T 10T"
            if c is not paid and len(each) == len(prices) and all(_PIECE.match(x) for x in each):
                sized, g = c, each
        if not sized:
            out.append(r)
            continue
        for n, v in enumerate(prices):
            q = copy.copy(r)
            q.cells = [dict(c, t=g[n].strip(' /&,') if c is sized else v if c is paid else c['t']) for c in r.cells]
            q.text, q.y = ' '.join(c['t'] for c in q.cells), r.y + .3 * n
            out.append(q)
    return out if len(out) > len(rows) else rows


def _better(out, doc, rows):
    if not rows or doc.get('_under'):
        return None
    rows = _spread([_spaced(r) if r.ocr else r for r in rows])
    text = '\n'.join(r.text for r in rows)
    if not re.search(rf'(?:{_NUM})', text) or not _MEASURE.search(text) and not _ROADS.search(text):
        return None
    had = [l for l in out.get('lines') or [] if l.get('rate')]
    low = re.sub(r'\s+', ' ', text.lower())
    if any(m.group(0).lower() in low for l in had if not l.get('fromTerms') for m in _OTHER.finditer(str(l.get('description') or '') + ' ' + str(l.get('section') or ''))):
        return None                                                          # sea, air or customs among its fees: the general reader's ("20GP" that is not on the paper is its own word for a lorry of 20 ft)
    got = read(rows)
    if got and got.get('chat') and not _needed(out, got):
        got = read(rows, False)
    if not got:
        return None
    lines, extras = got['lines'], got['extras']
    if any(_BY_TON.search(rows[i].text) for i in got['used']):
        return None
    if re.search(r'\bhaulage\b', text, _F) and not _VEHICLE.search(text) and all(l['g'] and not l['g']['t'] and l['g']['f'] in (20, 40, 45) for l in lines):
        return None                                                          # "Haulage 20' Port Klang to Subang RM 850, 40' RM 950": a container
    if not _ROADS.search(text) and not _own_trips(lines, got.get('ends')) and (len({l['key'] for l in lines if l['g'] and l['g']['t']}) < 2 or _MACHINE.search(text)):
        return None
    if any(_OTHER.search(rows[i].text) for i in got['used']):
        return None
    import quote_loads as QL
    qt = out.get('quotedTotal') or {}
    printed = [v for v in (qt.get('before'), qt.get('total')) if v]
    one = len(lines) == 1
    if one and _by_itself(out):
        return None
    if one:
        same = [l for l in had if not l.get('cond') and abs(l['rate'] - lines[0]['v']) < .006]
        if same and len([l for l in had if not l.get('cond') and not l.get('alt')]) == 1 and QL.vehicle_of({'type': same[0]['description'], 'uom': 'TRIP'}) == lines[0]['key'] and len(same[0]['description']) <= 80 and not got['head'] \
                and not any(lines[0]['g'] and lines[0]['g'][k] and not any(g[k] for g in sizes(same[0]['description'])) for k in ('t', 'f')):
            lines[0]['name'] = same[0]['description']                        # a sentence the general reader understood: its words
    _own_ends(lines)
    if not one and len({_ident(l) for l in lines}) < len(lines) and not any(l.get('to') for l in lines):
        _under(lines, rows)
    if not one and not any(l.get('to') or l.get('route') for l in lines):
        lo, hi = min(got['used']), max(got['used'])
        near = [r for i, r in enumerate(rows) if lo - 2 <= i <= hi + 1 and r.page in {rows[k].page for k in got['used']}]
        ends = [_sentence_ends(r.text) for r in near] + [_any_ends(re.sub(r'[\s,&/-]+$', '', c['t'])) for r in near for c in r.cells if len(r.cells) > 1]
        goes = []
        for e in ends:                                                         # ("Kota Bharu" and "Kota Bharu, Kelantan" are one)
            p = (_split(e[1])[1] or e[1]).split(',')[0].strip().lower() if e else ''
            if p and not any(p in q or q in p for q in goes):
                goes.append(p)
        if len(goes) > 1:
            return None                                                      # several places in the words, and none of them beside its price
    trip = {'from': '', 'to': '', 'site': ''} if got.get('chat') and any(l['to'] for l in lines) else _trip(rows, got['used'], got['head'], lines, got.get('bare') or ())      # (a message says it beside each price)
    ends = (_two_ends(lines[0].get('route')) or _sentence_ends(lines[0].get('said'))) if one and got.get('head') else None
    if ends:                                                                   # the one price says where it goes: never the place of another row
        same = lambda a, b: bool(a and b) and (ours(a) and ours(b) or a.split(',')[0].strip().lower() == b.split(',')[0].strip().lower() or a.lower() in b.lower() or b.lower() in a.lower())      # noqa: E731
        (_, a), (s, b) = _split(ends[0]), _split(ends[1])
        a, b = 'Boilermech, Subang' if ours(ends[0]) else a or ends[0], b or ends[1]
        if not same(b, trip['to']):
            trip['to'], trip['site'] = QT_case(b), s if s and not ours(s) else ''
        if not same(a, trip['from']):
            trip['from'] = a if ours(a) else QT_case(a)
    _places(lines, trip)
    rate, on_top = _tax(text)
    sst = bool(on_top)
    # every lorry of it is hired: their prices come to the printed total
    each = [sum(l['v'] * (l['qty'] or 1) for l in g) for g in ([l for l in lines if not l.get('away') and not l.get('off')], lines)]
    adds = lambda s: any(abs(s * k - p) < 1.01 for p in printed for k in (1, 1 + (rate or 0) / 100))      # noqa: E731
    every = len(lines) > 1 and adds(each[1])                                    # … those to the other places, too
    whole = every or len(lines) > 1 and adds(each[0])
    odd = _out_of_line(lines)
    fees, seen, where = [], set(), []
    for l in lines:
        first = not any(not f['alt'] for f in fees)                          # the first whose lorry is known
        many, each = _count(l)
        if many > 1 and (each or l['qty'] == many):
            l['qty'] = many
        elif many > 1 and not re.match(r'\d\s*[x\u00d7]', l['name']):
            l['name'] = f"{many} x {l['name'][:1].lower()}{l['name'][1:]}"      # the price of two lorries together
        name = l['name'] + (' from ' + l['off'] if l.get('off') else '') + (' to ' + l['away'] if l.get('away') else '')
        fees.append({'section': '', 'description': name[:200], 'rate': l['v'], 'unit': l['x'].get('unit') if l['x'].get('unit') in ('DAY', 'HOUR') else 'TRIP', 'qty': l['qty'] if l['qty'] and l['qty'] > 1 else None, 'currency': 'MYR', 'sst': sst, 'cond': '',
                     'alt': not every and (bool(l.get('away') or l.get('off')) or not (whole or first) or bool(l.get('dim')) and len(lines) > 1), 'includes': [], 'note': str(l.get('note') or '')[:200], 'kind': 'haul',
                     'amount': round(l['v'] * l['qty'], 2) if l['qty'] and l['qty'] > 1 and l['amount'] else None, 'fromTerms': False, 'min': None, 'exRate': None, 'pctOf': None})
        if l.get('dim') or id(l) in odd or l['x'].get('vague') or l['g'] and l['g']['f'] in NO_LENGTH and l['x']['r'].ocr:
            fees[-1]['_nosize'] = True                                       # marked on the form: "check this"
        if l.get('back'):
            fees.append({**fees[-1], 'description': (name + ', return trip')[:200], 'rate': l['back'], 'alt': True, 'qty': None, 'amount': None})
        where += [l['x']['i']] * (len(fees) - len(where))
        seen.add(round(l['v'], 2))
    place = lambda v: (_split(v)[1] or _split(v)[0]) if v else ''      # noqa: E731
    near = lambda a, b: bool(a and b) and (ours(a) and ours(b) or a.split(',')[0].strip().lower() == b.split(',')[0].strip().lower() or a.lower() in b.lower() or b.lower() in a.lower())      # noqa: E731
    for o in got.get('open') or []:                                            # a lorry of the list with no price: in its place among the others
        a, b = (o['from'], o['to']) if o['from'] or o['to'] else _two_ends(o['route']) or _sentence_ends(o['said'], False) or ('', '')
        a, b = 'Boilermech, Subang' if ours(a) else place(a), place(b)
        n = o['name'] + (' from ' + a if a and not near(a, trip['from']) else '') + (' to ' + b if b and not near(b, trip['to']) else '')
        at = sum(1 for i in where if i < o['i'])
        where.insert(at, o['i'])
        fees.insert(at, {'section': '', 'description': n[:200], 'rate': None, 'unit': 'TRIP', 'qty': None, 'currency': 'MYR', 'sst': False, 'cond': 'tba', 'alt': False, 'includes': [], 'note': '', 'kind': 'haul',
                         'amount': None, 'fromTerms': False, 'min': None, 'exRate': None, 'pctOf': None, **({} if o['asked'] else {'_garbled': True})})
    for e in extras:
        x = e['x']
        n = re.sub(r'^\W*\d{1,2}\s*[.)]\s+(?=[A-Za-z])', '', e['name'] or '') or 'Additional charge'
        if e.get('more') and not EXTRA.search(n):
            n = 'Additional ' + n[:1].lower() + n[1:]
        n = (n[:1].upper() + n[1:]) + (', ' + e['size'] if e['size'] else '')
        fees.append({'section': '', 'description': n[:200], 'rate': x['v'], 'unit': x['unit'] or _unit(n) if not re.search(r'\bpoint|\bdrop|\bpick', n, _F) else 'UNIT', 'qty': None, 'currency': 'MYR', 'sst': sst, 'cond': 'if', 'alt': False,
                     'includes': [], 'note': '', 'kind': 'haul', 'amount': None, 'fromTerms': False, 'min': None, 'exRate': None, 'pctOf': None})
        fees[-1]['unit'] = fees[-1]['unit'] or 'TRIP'
        seen.add(round(x['v'], 2))
    for c in _conditions(rows, got['used'], [(f['rate'], '') for f in fees]):
        fees.append({'section': '', 'qty': None, 'currency': 'MYR', 'sst': sst, 'alt': False, 'includes': [], 'kind': 'haul', 'amount': None, 'min': None, 'exRate': None, 'pctOf': None, **c})
        seen.add(round(c['rate'], 2))
    # what the general reader found elsewhere on the paper (a toll at cost, a crane by the day) stays
    lo, hi = min(got['used']), max(got['used'])
    cars = next((c for c in (got.get('head') or {}).get('cols') or [] if c['k'] == 'size'), None)      # ("207" under the lorries of a scan is 20T)
    rest = [_CODE.sub(' ', ' '.join(c['t'] for c in r.cells if not (cars and r.ocr and lo <= i <= hi and _over(c, cars) > .5 * (c['x1'] - c['x0'])))) for i, r in enumerate(rows) if i not in got['used']]
    leave = got.get('leave') or {}
    there = lambda v: round(abs(v), 2) in leave or any(re.search(r'(?<![\w.,/-])' + re.escape(w) + r'(?![\w%/-]|[.,]\d)', t) for w in {format(abs(v), ',.2f'), format(abs(v), '.2f'), format(abs(v), 'g'), format(abs(v), ',g')} for t in rest)      # noqa: E731
    inside = ' '.join(r.text for r in rows[max(0, lo - 2):hi + 3] if r.page == rows[lo].page).lower()
    def twin(l):
        """1D69: another fee of the paper that happens to cost the same as a lorry ("Fumigation … 320.00" above "40ft trailer … 320.00"):
        a row of its own, with this name and this price in it, that no lorry was read from."""
        d, v = re.sub(r'\W+', ' ', str(l.get('description') or '')).strip().lower(), abs(l['rate'])
        if len(re.findall(r'[a-z]{3,}', d)) < 1 or sizes(d) and not _MACHINE.search(d) or l.get('cond') or l.get('fromTerms') or any(re.sub(r'\W+', ' ', str(f['description'])).strip().lower() == d for f in fees):
            return False
        said = {format(v, ',.2f'), format(v, '.2f')}
        return any(i not in got['used'] and len(r.cells) > 1 and re.sub(r'\W+', ' ', r.text).strip().lower().find(d) >= 0 and any(re.search(r'(?<![\d.,])' + re.escape(w) + r'(?![\d%])', r.text) for w in said) for i, r in enumerate(rows))
    for l in out.get('lines') or []:
        v = l.get('rate')
        if v and (round(abs(v), 2) in seen and not twin(l) or not there(v) or sizes(str(l.get('description') or '')) and not l.get('cond') and not l.get('fromTerms') and (not _MACHINE.search(str(l.get('description') or '')) or _CARRIES.search(str(l.get('description') or '')))):
            continue
        if v and abs(v) <= 40 and abs(v) == int(abs(v)) and not l.get('cond') and not any(re.search(rf'(?:\bRM|\bMYR)\s*{int(abs(v))}(?![\d.,])|(?<![\d.,]){int(abs(v))}\.00(?!\d)', t, _F) for t in rest):
            continue                                                         # "1", "2" in front of the rows of a table are no prices
        d = str(l.get('description') or '')
        if not v and not l.get('cond') or not re.search(r'[A-Za-z]{3}', d) or _good(d) and d.lower() in (trip['to'].lower(), trip['from'].lower()):
            continue
        if not v and l.get('cond') == 'tba' and not EXTRA.search(d) and all(w in inside for w in re.findall(r'[a-z]{3,}', d.lower())):
            continue                                                         # the words of a cell of the table, no fee
        if not v and (sizes(d) or l.get('cond') == 'tba' and sizes(str(l.get('note') or '')) or re.search(r'transport(?:ation)?\s+charges?|kindly|quotation', d, _F) and l.get('cond') != 'incl'):
            continue
        fees.append(dict(l, sst=l.get('sst') or bool(sst and v)))
    for v, n in leave.items():                                                 # said in the message, and the general reader has it nowhere
        if not any(round(abs(f['rate']), 2) == v for f in fees if f.get('rate')):
            if not re.search(r'[A-Za-z]{4}', n) or len(n) > 90:
                return None
            fees.append({'section': '', 'description': n[:1].upper() + n[1:], 'rate': v, 'unit': 'UNIT' if re.search(r'\b(?:point|drop|pick|stop)', n, _F) else _unit(n) or 'SHPT', 'qty': None, 'currency': 'MYR', 'sst': sst, 'cond': 'if', 'alt': False, 'includes': [], 'note': '', 'kind': 'haul',
                         'amount': None, 'fromTerms': False, 'min': None, 'exRate': None, 'pctOf': None})
    if not whole and _by_itself(out) and not (got.get('chat') and not re.search(r'\btotal|\bjumlah|\bamount|\bsum\b', text, _F)):      # its fees come to the printed total: these have to, too
        s = sum(f.get('amount') or f['rate'] * (f.get('qty') or 1) for f in fees if f.get('rate') and not f.get('alt') and not f.get('cond'))
        if not any(abs(s - p) < .011 for p in printed):
            return None
    for l in out.get('lines') or []:                                           # 1D52: "Fuel surcharge : 5%", "Sunday / public holiday : 30%" beside the lorries
        d = str(l.get('description') or '')
        if l.get('unit') == '%' and l.get('rate') and re.search(r'[A-Za-z]{3}', d) and not re.search(r'\b(?:sst|gst|(?:service|sales)\s+tax)\b', d, _F) \
                and not any(f.get('unit') == '%' and f.get('rate') == l['rate'] for f in fees):
            fees.append(dict(l, fromTerms=bool(l.get('fromTerms') or l.get('cond'))))
    if _lost(out, fees, rows):
        return None                                                          # "5 ton lorry RM 750 one way. If go and return same day RM 1,050."
    new = dict(out, lines=fees, mode='Land', lorry=True)
    if not whole and not one:
        new['quotedTotal'] = {}                                              # prices to choose from have no total
    new.pop('lump', None)
    new.pop('prose', None)
    if rate is not None or sst:
        new['sstPercent'] = rate if rate is not None else out.get('sstPercent')
    src = rows[min(got['used'])].src
    paper = [r for r in rows if r.src == src]                                # the file the lorries stand in, not the few lines of the e-mail it came with
    who = letterhead(paper) or (letterhead(rows) if src != rows[0].src else '')
    name = re.sub(r'\W+', ' ', str(new.get('supplier') or '')).strip().lower()
    listed = lambda i: name in re.sub(r'\W+', ' ', rows[i].text).lower()      # noqa: E731
    table = range(got['head']['end'], _bottom(rows, hi, len(rows), got['head']['cols'])) if got.get('head') else range(lo, hi + 1) if got.get('across') else ()
    visited = len(name) > 3 and any(listed(i) for i in table) and not any(listed(i) for i in range(len(rows)) if i not in table)      # a customer in the list of places, no haulier
    if who or visited or ours(new.get('supplier')) or trip['site'] and _same_co(trip['site'], new.get('supplier')):
        new['supplier'] = who
    for k, v in (('origin', trip['from']), ('destination', trip['to']), ('consignee', trip['site'])):
        if v:
            new[k] = v
    if new.get('origin') and re.match(r'\W*(?:quotation|transport\w*|delivery|lorry|rate|price)\b', str(new['origin']), _F) and not trip['from']:
        new['origin'] = ''
    n = str(new.get('quotationNo') or '')
    m = re.search(re.escape(n) + r'(?P<r>\s*\(\s*(?:rev(?:ision|ised)?\.?\s*[A-Z0-9]{0,3}|r\d{1,2}|v\d{1,2})\s*\))', text, _F) if len(n) >= 3 else None
    if m:
        new['quotationNo'] = n + m.group('r').replace(' ', ' ')
    p = _project([r for r in paper if r.page == paper[0].page], new.get('quotationNo')) or _project([r for r in rows if r.src == 'body'], new.get('quotationNo'))
    if p:
        new['project'] = p
    m = next((m for r in rows[:30] for c in r.cells for m in [re.search(r'(?:^\W*|\s)(?:credit\s+)?terms?(?:\s+of\s+payment)?\s*[:\-–]\s*(?P<v>(?:nett?\s*)?\d{1,3}\s*(?:days?|hari)\b|c\.?o\.?d\.?\b|cash\b)', c['t'], _F)] if m), None) \
        or re.search(r'(?:terms?\s+of\s+payment|payment(?:\s+terms?)?|credit(?:\s+terms?)?)\s*[:\-–]\s*(?P<v>(?:nett?\s*)?\d{1,3}\s*(?:days?|hari)\b[^.;\n]{0,24}|c\.?o\.?d\.?\b|cash\b[^.;\n]{0,24})', text, _F)
    if m:
        new['payment'] = m.group('v').strip(' .')
    if new.get('contact'):
        new['contact'] = re.split(r'\s*(?:[(,;]|\b(?:tel?|h/?p|hand\s*phone|phone|mobile|email|e-mail|fax)\b|\bno\.?\s*:|\d{3})', str(new['contact']), maxsplit=1, flags=_F)[0].strip(' .:-') or new['contact']
    if new.get('excludes'):
        short = [re.split(r'[.;“”"*]\s|\s[-–]\s', str(x), maxsplit=1)[0].strip(' .,“”"*') for x in new['excludes']]
        new['excludes'] = [x for x in dict.fromkeys(short) if len(x) > 2 and not re.fullmatch(r'\W*(?:sst|gst|tax|(?:service|sales)\s+tax)\W*', x, _F)]
    for k in ('pol', 'pod', 'term'):
        if new.get(k) and not re.search(r'\b(?:pol|pod|port\s+of|fob|cif|exw|dap|ddp|cfr|fca)\b', text, _F):
            new.pop(k)
    new['direction'] = 'Domestic'
    try:
        import route_side
        new['direction'] = route_side.trade(new) or 'Domestic'
    except Exception:  # noqa: BLE001 — a help only
        pass
    if (new.get('cargo') or {}).get('text') and sizes(new['cargo']['text']):
        new['cargo'] = {k: v for k, v in new['cargo'].items() if k != 'text'}
    return new


def _same_co(a, b):
    f = lambda t: re.sub(r'[^a-z0-9]|sdn|bhd', '', str(t or '').lower())      # noqa: E731
    return bool(f(a)) and bool(f(b)) and (f(a) in f(b) or f(b) in f(a))


def _under(lines, rows):
    """The same lorry twice and no place in the row: each belongs to the heading above it ("KULIM, KEDAH" over its lorries)."""
    for l in lines:
        i = l['x']['i']
        for k in range(i - 1, max(-1, i - 14), -1):
            r = rows[k]
            t = re.sub(r'^\W*(?:\d{1,2}|[a-z])\s*[.)]\s*', '', r.text).strip(' :')
            if any(_PRICE.match(c['t']) for c in r.cells) or sizes(t):
                continue
            m = re.search(r'\bto\s+([A-Z].{2,60})$', t, _F)
            v = _clean_place(m.group(1) if m else t)
            if len(r.cells) <= 2 and _good(v) and (_town(v) or _town(v.split(',')[0])):
                l['to'] = v
            break


# ── a record, whoever read it ─────────────────────────────────────────────────────────────────────────────────────────
def tidy(rec):
    """A quotation by road as every reader should leave it: the size of the lorry in the name of its price (some put it in the note), a price for a
    lorry per trip, the mode a lorry — never a container because a trailer is 40 feet long — and several lorries with no total are prices to
    choose from: the first counts, the others are marked. Another kind of quotation is left as it is."""
    import quote_loads as QL
    main = [l for l in rec.get('lines') or [] if l.get('rate') and not l.get('cond') and str(l.get('uom') or '') != '%']
    if not main or rec.get('mode') not in ('Land', 'FCL', '', None, 'Other'):
        return rec
    said = lambda l: ' '.join(str(l.get(k) or '') for k in ('type', 'note'))      # noqa: E731
    if _OTHER.search(' | '.join(said(l) + ' ' + str(l.get('section') or '') for l in main)):
        return rec
    land = rec.get('mode') == 'Land'
    cars = [l for l in main if _VEHICLE.search(said(l)) or any(g['t'] or land for g in sizes(said(l)))]
    if not cars or not land and len(cars) < len(main):
        return rec
    rec['mode'] = 'Land'
    for l in cars:
        t, note = str(l.get('type') or ''), str(l.get('note') or '')
        if str(l.get('uom') or '') == 'TON' and (l.get('min') or (l.get('qty') or 1) != 1 or l['rate'] < 200):
            continue                                                         # "RM 85.00 per metric ton, minimum 25 MT per trip"
        g, n = sizes(t), sizes(note)
        if not g and len(n) == 1:                                             # "Low loader" with the note "35T, 40ft"
            size = re.sub(r'^Lorry ', '', _said(note, n[0], ''))
            t = t.rstrip(' .,;:-')
            l['type'] = (('Cargo lorry ' if re.fullmatch(r'\W*cargo\W*', t, _F) else t + ' ' if _VEHICLE.search(t) else t + ', lorry ') + size).strip()[:200]
            left = re.sub(r'\s{2,}', ' ', note[:n[0]['a']] + ' ' + note[n[0]['b']:]).strip(' ,;:.-()')
            l.pop('note', None)
            if left:
                l['note'] = left
        elif len(g) == 1 and not QL.vehicle_of(l) and not _MACHINE.search(t):                            # "Goods to Kulim, 10T, 24ft" says no lorry
            l['type'] = (t[:g[0]['a']] + _said(t, g[0], '') + t[g[0]['b']:])[:200]
        if str(l.get('uom') or '') in ('CONT', 'TON', 'UNIT', 'SHPT', '') and (g or n or _VEHICLE.search(t)):
            l['uom'] = 'TRIP'
    size = [QL.vehicle_of(l) for l in cars]
    q = rec.get('quotedTotal') or {}
    none = not any(q.get(k) for k in ('before', 'total')) or any(q.get(k) and abs(q[k] - cars[0]['rate']) < .011 for k in ('before', 'total'))
    if len(cars) > 1 and len(cars) == len(main) and all(size) and len(set(size)) == len(size) and none and not any(l.get('alt') or (l.get('qty') or 1) > 1 for l in cars):
        for l in cars[1:]:
            l['alt'] = True
    return rec


def _half_a_name(p):
    """"TEBAL, Penang": the end of the name of a town, its beginning in another cell."""
    import place_same
    by, w = place_same._towns()[0], place_same.norm(str(p or '').split(',')[0])
    return bool(w) and len(w) > 3 and w not in by and not ours(p) and not _town(str(p).split(',')[0]) and any(k.endswith(' ' + w) for k in by)


def sure(rec, text):
    """1D45 · a typed price list of lorries has no total to prove it. It is proven when every price written on the paper stands in a fee, every lorry is
    named once for the trip, and the paper says who quotes and where to."""
    import quote_loads as QL
    if any(rec.get(k) for k in ('unsure', 'unread', 'unprinted', 'blur')) or rec.get('mode') != 'Land' or not rec.get('supplier') or not rec.get('destination') or not rec.get('origin') or not rec.get('quoteDate'):
        return False
    main = [l for l in rec.get('lines') or [] if l.get('rate') and not l.get('cond')]
    cars = [QL.vehicle_of(l) for l in main]
    if not main or not all(cars) or any(l.get('uom') != 'TRIP' for l in main):
        return False
    ends = [QL.away_of(l) for l in main]
    if any(not a and _sentence_ends(l.get('type'), False) for l, a in zip(main, ends)) and len(main) > 1:
        return False                                                             # a trip in the words of a fee that is not understood
    if any(_half_a_name(p) for a in ends for p in ((a or {}).get('to'), (a or {}).get('from'))) or _half_a_name(rec['destination']) or _half_a_name(rec['origin']):
        return False
    near = [(c, l['rate']) for c, l, a in zip(cars, main, ends) if not a]
    if len(near) != len({c for c, _ in near}) or len(main) != len({(c, (a or {}).get('from', '').lower(), (a or {}).get('to', '').lower()) for c, a in zip(cars, ends)}):
        return False                                                                 # one lorry for one trip has one price
    # a larger lorry does not cost less than a smaller one on the same trip: a price beside the wrong size would
    plain = sorted((_load(c), v) for c, v in near if _load(c) is not None)
    if any(b < a * .97 for (x, a), (y, b) in zip(plain, plain[1:]) if y > x and not (x > 100 and y > 100)):
        return False
    have = {round(abs(l[k]), 2) for l in rec['lines'] for k in ('rate', 'amount', 'min') if l.get(k)}
    of = lambda t: {round(_value(m), 2) for x in [re.sub(r'\b\d{1,2}\.\d{1,2}\.\d{2,4}\b', ' ', t)] for m in re.findall(r'(?<![\w.,/-])(\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,6}\.\d{2})(?![\w%/-]|[.,]\d)', x) + re.findall(r'(?:\bRM|\bMYR)[ .:]{0,3}(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{2,6}(?:\.\d{1,2})?)(?![\d%])', x, _F)}      # noqa: E731
    said = of(str(text or ''))
    if not said or not said <= have:
        return False
    for t in str(text or '').split('\n'):                                        # 1D52: a percentage that is in no fee ("Sunday surcharge 30%")
        if re.search(r'\b(?:sst|gst|tax|payment|deposit|credit|advance|balance|interest|cukai|bayaran|discount|liab\w*|terms?)\b', t, _F):
            continue
        if any(float(p) != l.get('rate') for p in re.findall(r'(?<![\d.,])(\d{1,2}(?:\.\d{1,2})?)\s*%', t) for l in [next((l for l in rec['lines'] if l.get('uom') == '%' and l.get('rate') == float(p)), {})]):
            return False
    # a price printed in two rows is the price of two lorries: one of them was not read
    rows = [of(t) for t in str(text).split('\n') if not re.search(r'\b(?:total|jumlah|nett?|amount\s+due)\b', t, _F)]
    mine = [round(abs(l['rate']), 2) for l in rec['lines'] if l.get('rate')]
    return all(sum(1 for r in rows if v in r) <= mine.count(v) for v in said if v in mine)


# 1D47 (asked) · "Lorry RM 3,300" of a paper whose words say low loader: the price is the low loader's
_LOW_SAID = re.compile(r'\b(?:low(?:er)?|lo)\s*-?\s*(?:load(?:e?r|re)s?|loard?ers?|lowders?|bed(?:der)?s?)\b(?:\s*trailers?\b)?|\bL\s*/\s*(?:loaders?|bed)\b', _F)
_NOT_ITS_PRICE = re.compile(r'\b(?:if|when|extra|additional|surcharge|exclud\w*|not\s+includ\w*|without|unless|subject|other\s+than|instead|terms?|conditions?|remarks?)\b', _F)
_SIZE_BY = re.compile(r"(?P<t>\d{1,3}(?:\.\d)?)\s*-?\s*(?:tonners?|tonnes?|tons?|mt|t)\b|(?P<f>\d{2})\s*-?\s*(?:ft|feet|foot|['\u2019\u2032])", _F)
_WAY_IN_NAME = re.compile(r'\s*[-,]?\s*\b(?:from|dari)\s*:.*$', _F | re.S)


def name_the_lorry(rec, text):
    """The one lorry price of a haulier's paper that names no lorry gets the one the paper speaks of: the low loader in the description, over the table or beside
    "Vehicle"; and a name with the trip in it ("Transportation Charges From : … To : … a)") keeps the fee only. More than one price, or a paper that does not say: as it is."""
    import quote_loads
    if not isinstance(rec, dict) or rec.get('mode') not in ('Land', '', None):
        return rec
    lines = [l for l in rec.get('lines') or [] if isinstance(l, dict)]
    for l in lines:
        was = str(l.get('type') or '')
        if rec.get('origin') and rec.get('destination') and re.search(r'\bfrom\s*:.*\bto\s*:', was, _F | re.S):
            low = _LOW_SAID.search(was)
            short = _WAY_IN_NAME.sub('', was).strip(' -,:') or 'Transportation charges'
            l['type'] = short + (', low loader' if low and not _LOW_SAID.search(short) else '')
        elif _LOW_SAID.search(was) and not _LOW.search(was):
            l['type'] = _LOW_SAID.sub('low loader', was)          # "Lo-loader", "L/Loader", "Lower loader"
            l['type'] = l['type'][:1].upper() + l['type'][1:]
    main = [l for l in lines if (not l.get('cond') or l.get('cond') == 'tba') and quote_loads.vehicle_of({**l, 'cond': ''}) == ''
            and re.search(r'transport|lorr|truck|trailer|haul|deliver|trip|charges?$', str(l.get('type') or ''), _F)]
    if len(main) != 1 or any(quote_loads.vehicle_of({**l, 'cond': ''}) for l in lines if not l.get('cond')):
        return rec
    way = lambda was, name: name[0].upper() + name[1:] if rec.get('origin') and rec.get('destination') and re.fullmatch(r'(?:lorry\s+)?(?:deliver(?:y|ies)|transport(?:ation)?|trucking|haulage|trip)(?:\s+(?:charges?|cost|service))?\s+from\s.+', was, _F) else ''      # noqa: E731
    for s in str(text or '').split('\n'):
        m = _LOW_SAID.search(s)
        if not m or _NOT_ITS_PRICE.search(s):
            continue
        size = {k: v for x in _SIZE_BY.finditer(s) for k, v in x.groupdict().items() if v}
        name = 'low loader' + (' ' + ', '.join(x for x in (size.get('t') and size['t'] + 'T', size.get('f') and size['f'] + 'ft') if x) if size else '')
        was = str(main[0].get('type') or '').strip()
        main[0]['type'] = name[0].upper() + name[1:] if re.fullmatch(r'(?:lorry|transport(?:ation)?|trucking)?(?:\s+charges?)?', was, _F) else way(was, name) or f'{was}, {name}'
        return rec
    # 1D53: "RM 1,850.00 per trip for delivery from A to B by Lorry 10T 24ft": the one lorry the paper names
    said = {}
    for s in str(text or '').split('\n'):
        for g in sizes(s):
            w = s[g['a']:g['b']]
            if _VEHICLE.search(w) and not re.search(r'\bno\s*\.?\s*$', s[:g['a']], _F):
                said.setdefault(key(g), []).append((s, g, bool(re.search(r'\b(?:by|using|with|via|on|in)\s+(?:an?\s+|one\s+|our\s+|1\s*(?:x|unit)?\s*)?$|\b(?:lorry|vehicle|truck|transport)\s*(?:type|size)?\s*:\s*$', s[:g['a']], _F))))
    if len(said) == 1:
        (L,) = said.values()
        s, g, by = next((x for x in L if x[2]), L[0])
        was = str(main[0].get('type') or '').strip()
        if by and not _NOT_ITS_PRICE.search(s):
            name = _said(s, g)
            main[0]['type'] = name if re.fullmatch(r'(?:lorry|transport(?:ation)?|trucking)?(?:\s+charges?)?', was, _F) else way(was, name) or f'{was}, {name}'
    return rec
