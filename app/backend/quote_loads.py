"""BoilerMech 1D22 · what a supplier's quotation is for: LCL, a 20ft, a 40ft, a 40HC … — the same rules as the browser
(web/quote_record_calc.js: boxes, boxesOf, vehicleOf, kindOf, loads, forLoad). On one route some quotations are LCL and some
for a container, and one paper often has a price for each container size side by side: every load has its own price.

    loads(rec)          -> ['LCL', '20FT', '40HC'], ['LORRY 10T', 'LORRY 40ft'], ['BARGE 300ft'], ['AIR'] …
    route_loads(recs)   -> the same for several quotations side by side: a lorry whose size is not written goes with the only size the others say
    for_load(rec, load) -> the quotation with the fees of that load only; None when it has no price for it
    boxes_of(line)      -> the container sizes one fee is for ([]: every size)
    same_size(a, b)     -> False when two fees are for different sizes (a 40HC's freight is not a 20ft's, a 10-tonne lorry not a 40ft trailer)
    name(load)          -> '40HC', '20ft', 'LCL', 'Lorry 10T' …

tests/python/test_v1d22.py checks that the browser and the server give every quotation the same loads and totals."""
import re

import quote_kinds

_F = re.I | re.A
NAMES = {'LCL': 'LCL', '20FT': '20ft', '40FT': '40ft', '40HC': '40HC', '45HC': '45HC', '20OT': '20ft open top', '40OT': '40ft open top', '20FR': '20ft flat rack', '40FR': '40ft flat rack',
         '20RF': '20ft reefer', '40RF': '40ft reefer', 'CONT': 'Container', 'LORRY': 'Lorry', 'BARGE': 'Barge', 'AIR': 'Air', 'COURIER': 'Courier', 'OTHER': 'Other cargo'}
_AT = {k: i for i, k in enumerate(NAMES)}

_MARK = r"(?:['’′`´]|ft\b|fts\b|feet\b|foot\b|footers?\b)"
_KIND = r'(?:gp|dc|dv|dry|std|hc|hq|high[\s-]*cube|hi[\s-]*cube|ot|open[\s-]*top|fr|flat[\s-]*rack|rf|rh|reefer)'
_BOTH = re.compile(rf'\b(20|40)\s*(?:and|&|/|,|\+|-)\s*(40|45)(?=\s*-?\s*(?:{_MARK}|{_KIND}\b))', _F)            # "20/40GP", "20/40'"
_GP_HC = re.compile(rf'\b40\s*({_MARK})?\s*(gp|dc|dv)?\s*(?:and|&|/|,|\+)\s*(?:40\s*{_MARK}?\s*-?\s*)?(?:hc|hq)\b', _F)   # "40GP/HC", "40'/40'HC"
_ONE = re.compile(rf'(^|[^\d.,])(20|40|45)(?:\s*-?\s*({_MARK}))?(?:\s*-?\s*({_KIND})(?![a-z0-9]))?', _F)
_MEASURED = re.compile(r'^(?:CBM|W/M|RT|M3|KG|TON)$')
_LCL = re.compile(r'\blcl\b|less\s+than\s+(?:a\s+)?(?:full\s+)?container', _F)
_FCL = re.compile(r'\bfcl\b|full\s+container', _F)


_VEHICLE = re.compile(r'(LORRY|BARGE)(?: ((?:\d x )?(?:\d+(?:\.\d+)?(?:T|ft))?) ?(crane|low loader|lowbed|platform|side loader|self loader|tipper|tanker|reefer|modular|step deck|extendable|curtain sider|box|open|high fence|van|trailer|lorry)?)?')
_MANY = re.compile(r"(?:^|[^\d.,x\u00d7])([2-9])\s*(?:x|\u00d7|units?(?:\s+of)?|nos?\.?(?:\s+of)?)\s*(?:(?:low\s*-?\s*(?:loader|bed)s?|lorr(?:y|ies)|lori|trucks?|trailers?|cargo)\s+)*(?=\d{1,3}(?:\.\d)?\s*-?\s*(?:tonners?|tonnes?|tons?|mt\b|t\b|ft|feet|foot|['\u2019\u2032]))", _F)      # "2 x 10T lorry"
_ROAD = re.compile(r'\blorr(?:y|ies)\b|\btrucks?\b|\btrailers?\b|\bprime\s*-?\s*movers?\b|\b(?:low(?:er)?\s*-?\s*(?:loader|bed(?:d?er)?|boy)|lo\s*-\s*(?:loader|bed)|l\s*/\s*loader)s?\b|\bflat\s*-?\s*beds?\b|\bplatforms?\b(?!\s*(?:fee|charge|lift))|\bvans?\b|\btonners?\b|\bwheelers?\b|\bhiab\b|\btippers?\b|\bside\s*-?\s*(?:loader|lifter)s?\b|\bself\s*-?\s*loaders?\b|\btilt\s*-?\s*(?:tray|bed)s?\b|\bcar\s*carriers?\b|\bcurtain\s*-?\s*side(?:r|d)?s?\b|\b(?:step|drop)\s*-?\s*decks?\b|\bmulti\s*-?\s*axles?\b|\b(?:tanker|refrigerated)\s*(?:lorry|truck)?(?=\s*\d|$)', _F)
_LIFT = re.compile(r'\bcranes?\b|\bfork\s*-?\s*lifts?\b|\bexcavators?\b|\bboom\s*lifts?\b', _F)
_VESSEL = re.compile(r'\bbarges?\b|\blanding\s*crafts?\b|\blct\b|\bvessels?\b|\btugs?\b', _F)
_FEET = re.compile(r"(?:^|[^\d.])(\d{2,3})\s*-?\s*(?:(?:ft|fts|feet|foot|footers?)\b|['’′])", _F)
_TONS = re.compile(r'(?:^|[^\d.a-z])(\d{1,3}(?:\.\d)?)\s*-?\s*(?:tonners?|tonnes?|tons?|mt|t)(?![a-z])', _F)
# 1D53 (asked): the same rules as HARD and SOFT of web/quote_record_calc.js. HARD: another vehicle, always apart ("Tipper 10T" and "Lorry 10T" were one sum). SOFT: the body
# of a lorry: a flatbed and a curtain sider are two only when one haulier has a price for each
KIND_NAME = {'crane': 'Lorry crane', 'low loader': 'Low loader', 'lowbed': 'Lowbed', 'platform': 'Platform', 'side loader': 'Side loader', 'self loader': 'Self loader', 'tipper': 'Tipper', 'tanker': 'Tanker lorry', 'reefer': 'Refrigerated lorry', 'modular': 'Multi-axle trailer', 'step deck': 'Step deck trailer', 'extendable': 'Extendable trailer', 'curtain sider': 'Curtain sider', 'box': 'Box lorry', 'open': 'Open lorry', 'high fence': 'High fence lorry', 'van': 'Van', 'trailer': 'Trailer', 'lorry': 'Lorry'}
_HARD = [
    ('low loader', re.compile(r'\b(?:low(?:er)?\s*-?\s*(?:loader|bed(?:d?er)?|boy)|lo\s*-\s*(?:loader|bed)|l\s*/\s*loader)s?\b', _F)),
    ('crane', re.compile(r'\bhiab\b|\b(?:lorry|lori|truck)\s*(?:mounted\s*)?(?:with\s*)?crane\b|\bcrane\s*(?:lorry|truck)\b|\b(?:lorry|lori|truck)\b.*\bwith\s+(?:\d+\s*-?\s*t\w*\s+)?crane\b|\bboom\s*truck\b', _F)),
    ('side loader', re.compile(r'\bside\s*-?\s*(?:loader|lifter)s?\b', _F)),
    ('platform', re.compile(r'\bplatforms?\b|\bflat\s*-?\s*(?:bed|deck|top)s?\b', _F)),
    ('self loader', re.compile(r'\bself\s*-?\s*loaders?\b|\btilt\s*-?\s*(?:tray|bed|deck)s?\b|\bcar\s*carriers?\b|\btow\s*trucks?\b', _F)),
    ('tipper', re.compile(r'\btippers?\b|\btipping\s*(?:lorry|truck|trailer)\b|\bdump\s*(?:trucks?|lorr(?:y|ies))\b', _F)),
    ('tanker', re.compile(r'\btanker\b|\btank\s*(?:truck|lorry)\b', _F)),
    ('reefer', re.compile(r'\brefrigerated\b|\bchiller\s*(?:lorry|truck|van)\b|\breefer\s*(?:lorry|truck|van)\b|\b(?:frozen|cold)\s*(?:lorry|truck)\b', _F)),
    ('modular', re.compile(r'\bmulti\s*-?\s*axles?\b|\bmodular\b|\bhydraulic\s*(?:axles?|trailers?)\b|\bspmt\b', _F)),
    ('step deck', re.compile(r'\b(?:step|drop)\s*-?\s*(?:deck|frame)s?\b', _F)),
    ('extendable', re.compile(r'\bextend[ai]ble\b|\bextended\s*(?:trailer|lorry|truck|flat\s*-?\s*bed)\b|\btelescopic\s*trailer\b', _F)),
]
_SOFT = [
    ('curtain sider', re.compile(r'\bcurtain(?:\s*-?\s*sid(?:e|er|ed))?s?\b|\btaut\s*-?\s*liners?\b|\bside\s*-?\s*curtain\b', _F)),
    ('high fence', re.compile(r'\bhigh\s*-?\s*(?:fence|side)[ds]?\b', _F)),
    ('open', re.compile(r'\bopen\s*-?\s*(?:lorry|truck|trailer|deck|body|cargo)\b', _F)),
    ('box', re.compile(r'\bbox\s*-?\s*(?:van|lorry|truck|body)\b|(?<!\bnot\s)\b(?:closed|covered|enclosed|canvas|canopy|panel)\b(?!\s*(?:by|under|in|for)\b)|\bwing\s*-?\s*van\b', _F)),
    ('van', re.compile(r'\bvans?\b', _F)),
]
_LOW = _HARD[0][1]
_ODD = re.compile(r'(crane|low loader|lowbed|platform|side loader|self loader|tipper|tanker|reefer|modular|step deck|extendable|curtain sider|box|open|high fence|van)$')
_UP_TO = re.compile(r'(?:[<\u2264]|\b(?:below|under|up\s*to|less\s+than))\s*\d+(?:\.\d+)?\s*-?\s*t|\bt(?:on(?:ne)?s?)?\s*(?:and|&|or)\s*(?:below|under)\b', _F)


def hard_of(text):
    s = str(text or '')
    return next((k for k, rx in _HARD if rx.search(s)), '')


def soft_of(text):
    s = str(text or '')
    return next((k for k, rx in _SOFT if rx.search(s)), '')


def fam(load):
    """The family a load belongs to: LORRY for a LORRY 10T."""
    return re.split(r'[ +]', str(load or ''))[0]


_LORRY_SIZE = {'LORRY 1T': '1T 10ft', 'LORRY 3T': '3T 14ft', 'LORRY 5T': '5T 17ft', 'LORRY 10T': '10T 24ft', 'LORRY 40ft': '20T 40ft'}


def name(load):
    if load in _LORRY_SIZE:
        return ('Trailer ' if load == 'LORRY 40ft' else 'Lorry ') + _LORRY_SIZE[load]                     # 1D47: the tonnes and the feet together (loadName of quote_record_calc.js)
    v = _VEHICLE.fullmatch(str(load or ''))
    if v and ' ' in load:
        return ' '.join(x for x in ('Barge' if v.group(1) == 'BARGE' else KIND_NAME.get(v.group(3), 'Trailer' if re.search(r'(?:^|[ T])4[05]ft$', load) else 'Lorry'), v.group(2)) if x)
    return NAMES.get(load) or str(load or '').capitalize()


def order(load):
    v = _VEHICLE.fullmatch(str(load or ''))
    size = (float(re.search(r'[\d.]+(?=T|ft)', v.group(2)).group()) + (100 if v.group(2).endswith('ft') else 0) + (.2 if ' x ' in v.group(2) else 0)) if v and v.group(2) else 0
    return _AT.get(fam(load), 99) + (size / 2000 + (.5 if v.group(3) else 0) if v else 0)


def vehicle_of(line, family='LORRY'):
    """The vehicle a fee is for: '10T', '40ft', '35T low loader', '10T crane'; for a barge its length. '' when it does not say. '2 x 10T': the price of two
    lorries together is not the price of one (1D45)."""
    l = line or {}
    num = lambda x: str(int(float(x))) if float(x) == int(float(x)) else str(float(x))
    for at in ('type', 'section'):
        s = str(l.get(at) or '')
        f, w = _FEET.search(s), _TONS.search(s)
        if family == 'BARGE':
            if _VESSEL.search(s) and f:
                return num(f.group(1)) + 'ft'
            continue
        if l.get('cond') and w and not f and _UP_TO.search(s):
            continue                                          # 1D45: "Additional pick up point, lorry below 10T" is for every lorry up to that size
        what = hard_of(s)
        if not _ROAD.search(s) and what != 'crane' and (_LIFT.search(s) or not f and not w or quote_kinds.kind(l) not in ('haul', 'freight') or at != 'type'):
            continue
        if not _ROAD.search(s) and what != 'crane' and quote_kinds._type_of(s) not in ('', 'TRANSPORT', 'CRANE', 'OCEAN_FREIGHT'):
            continue                                          # 1D62: "TAF 20'", "Manpower 20'" are no lorries of 20 ft
        size = f.group(1) + 'ft' if f and f.group(1) in ('40', '45') else num(w.group(1)) + 'T' if w else num(f.group(1)) + 'ft' if f else ''
        many = _MANY.search(s) if size else None
        size = (many.group(1) + ' x ' if many else '') + size
        if size or what:
            return ' '.join(x for x in (size, what) if x)
    return ''


def facts_of(text):
    """What a text says of a lorry: (feet, tonnes, 'low' | 'crane' | '', how many together) (factsOf of web/quote_record_calc.js)."""
    s = str(text or '')
    f, w = _FEET.search(s), _TONS.search(s)
    m = _MANY.search(s) if f or w else None
    return (float(f.group(1)) if f else 0, float(w.group(1)) if w else 0, {'low loader': 'low'}.get(k, k) if (k := hard_of(s)) else 'crane' if re.search(r'\bcrane\b', s, _F) else '', int(m.group(1)) if m else 1)


def one_lorry(a, b):
    """1D52 (asked): "20ft 40T" and "20ft" are one lorry: two lorries are only two when what both write is different."""
    from trip_requests import lorry_class
    if a[2:] != b[2:]:
        return False
    if a[2] and (not a[0] and not a[1] or not b[0] and not b[1]):
        return True
    ca = lorry_class(a[0] or None, a[1] or None)
    if a[2] not in ('low', 'crane', 'modular', 'extendable') and ca and ca == lorry_class(b[0] or None, b[1] or None):
        return True
    return bool((not a[0] or not b[0] or a[0] == b[0] or lorry_class(a[0], None) == lorry_class(b[0], None)) and (not a[1] or not b[1] or a[1] == b[1]) and (a[0] and b[0] or a[1] and b[1]))


def partners(old, new):
    """{a load of the new quotation: the same lorry of the old one under another name} where there is no doubt."""
    A, B = loads(old), loads(new)

    def said(r, k):
        L = _lines(r)
        car = vehicles_in(L, 'LORRY')
        X = [facts_of('%s %s' % (l.get('type') or '', l.get('section') or '')) for l in L if 'LORRY ' + car(l) == k]
        one = lambda i: next(iter(S)) if len(S := {x[i] for x in X} - {0}) == 1 else 0
        return (one(0), one(1), X[0][2], X[0][3]) if X else None
    a = {k: said(old, k) for k in A if k.startswith('LORRY ') and k not in B}
    b = {k: said(new, k) for k in B if k.startswith('LORRY ') and k not in A}
    hit = [(x, y) for x in a for y in b if a[x] and b[y] and one_lorry(a[x], b[y])]
    return {y: x for x, y in hit if sum(p[0] == x for p in hit) == 1 and sum(p[1] == y for p in hit) == 1}


def _bed(l):
    s = next((x for x in (str((l or {}).get(k) or '') for k in ('type', 'section')) if _LOW.search(x)), '')
    return None if not s else not re.search(r'loader|\bboy\b|lowboy', s, _F)


def vehicles_in(L, family):
    """vehicle_of for the fees of one paper. 1D47 (asked): a price for a lowbed and another for a low loader are two lorries, and the lowbed goes by its own name
    (vehiclesIn of web/quote_record_calc.js)."""
    own = {_bed(l) for l in L if l.get('cond') in (None, '', 'tba') and (_money(l.get('rate')) > 0 or l.get('cond') == 'tba')} if family == 'LORRY' else set()
    two = True in own and False in own
    soft = _soft_pairs(L) if family == 'LORRY' else {}
    bare = _bare_in(L) if family == 'LORRY' else {}

    def car(l):
        v = vehicle_of(l, family) or bare.get(id(l), '')
        if id(l) in bare:
            return v
        if two and _bed(l):
            return re.sub(r'low loader$', 'lowbed', v)
        if soft and v and not _ODD.search(v) and ' x ' not in v and _class(l, v) in soft:
            c, b = _class(l, v), soft_of(l.get('type')) or soft_of(l.get('section'))
            return c + ' ' + b if b and b != soft[c] else c
        return v
    return car


_PLAIN_WORD = re.compile(r'\b(?:lorr(?:y|ies)|lori|trucks?|trailers?|transport(?:ation)?|trucking|charges?|rates?|prices?|per|trips?|by|using|one\s*way|deliver(?:y|ies))\b', _F)


def _bare_in(L):
    """1D53: "Trailer", "Van" or "Lorry" with no size beside the price of another vehicle: one to choose from, never added up with it (bareIn of web/quote_record_calc.js)."""
    P = [l for l in L if l.get('cond') in (None, '', 'tba') and (_money(l.get('rate')) > 0 or l.get('cond') == 'tba')]
    if len(P) < 2 or any(re.search(r'\bprime\s*-?\s*mover', str(l.get('type') or ''), _F) for l in P):
        return {}
    cars, cand = [], []
    for l in P:
        if vehicle_of({**l, 'cond': ''}):
            cars.append(l)
            continue
        t = str(l.get('type') or '')
        b = soft_of(t)
        k = b or ('trailer' if re.search(r'\btrailers?\b', t, _F) else 'lorry' if re.search(r'\blorr(?:y|ies)\b|\blori\b|\btrucks?\b', t, _F) else '')
        rest = next(rx for n, rx in _SOFT if n == b).sub(' ', t, count=1) if b else t
        if k and not re.sub(r'\W+', '', _PLAIN_WORD.sub(' ', rest)):
            cand.append((l, k))
    if len(cars) + len({k for _, k in cand}) < 2:
        return {}
    return {id(l): k for l, k in cand if any(o is not l and unit_of(o) == unit_of(l) and (any(o is c for c in cars) or any(o is x and q != k for x, q in cand)) for o in P)}


def _class(l, v):
    from trip_requests import lorry_class
    for at in ('type', 'section'):
        s = str(l.get(at) or '')
        f, w = _FEET.search(s), _TONS.search(s)
        if f or w:
            return lorry_class(float(f.group(1)) if f else None, float(w.group(1)) if w else None) or v
    return v


def _soft_pairs(L):
    """1D53: the classes of lorry one paper prices with two bodies ("10T open", "10T box"): {class: the body that stands for the plain lorry}."""
    B = {}
    for l in L:
        if l.get('cond') not in (None, '', 'tba') or not (_money(l.get('rate')) > 0 or l.get('cond') == 'tba'):
            continue
        v = vehicle_of({**l, 'cond': ''})
        if v and not _ODD.search(v) and ' x ' not in v:
            B.setdefault(_class(l, v), []).append(soft_of(l.get('type')) or soft_of(l.get('section')))
    return {c: '' if '' in S else 'open' if 'open' in S else S[0] for c, S in B.items() if len(set(S)) > 1}


def is_box(load):
    return bool(re.match(r'^(?:\d\d[A-Z]{2}|CONT)$', str(load or '')))


def unit_of(line):
    """The unit of a line; "per 40HC" is per container."""
    u = str((line or {}).get('uom') or 'TRIP').upper().strip()
    return 'CONT' if re.match(r"^(?:20|40|45)\s*'?\s*(?:FT|GP|DC|DV|HC|HQ|OT|FR|RF|RH)?\s*(?:CONTAINER)?$", u) else u


def boxes(text):
    """The container sizes a text names: 20FT, 40GP, 40HC, 45HC, 40OT …; '40' for a 40-foot container of no kind said."""
    s = str(text or '')
    if not re.search(r'20|40|45', s):
        return []
    t = _GP_HC.sub(lambda m: ('40GP ' if m.group(2) else "40' ") + '40HC', s)
    t = _BOTH.sub(r"\1' \2", t)
    out = []
    for m in _ONE.finditer(t):
        size, mark, kind = m.group(2), m.group(3), re.sub(r'[\s-]+', '', (m.group(4) or '').lower())
        if not mark and not kind:
            continue
        b = (size + 'OT' if kind in ('ot', 'opentop') else size + 'FR' if kind in ('fr', 'flatrack') else size + 'RF' if kind in ('rf', 'rh', 'reefer') else '45HC' if size == '45'
             else '20FT' if size == '20' else '40HC' if kind in ('hc', 'hq', 'highcube', 'hicube') else '40GP' if kind else '40')
        if b not in out:
            out.append(b)
    return out


_BOX_KIND = re.compile(r"(?:20|40|45)\s*(?:['’′`´]|ft\b|fts\b|feet\b|foot\b|footers?\b)?\s*-?\s*(?:gp|dc|dv|dry|std|hc|hq|high[\s-]*cube|hi[\s-]*cube|ot|open[\s-]*top|fr|flat[\s-]*rack|rf|rh|reefer)(?![a-z0-9])|container|\bcntr", _F)


def is_lorry(text):
    """1D51: "Low loader 30T 45ft" is a lorry of 45 feet, not a 45HC; "Lorry 20T 40ft" is not a 40ft container (quote_record_calc.js isLorry)."""
    s = str(text or '')
    return bool((_LOW.search(s) or _ROAD.search(s) and _TONS.search(s) or _FEET.search(s) and _TONS.search(s) and not re.search('haulage', s, _F)) and not _BOX_KIND.search(s))


def boxes_of(line):
    if not line:
        return []
    if line.get('load'):
        return [] if line['load'] in ('ALL', 'LCL') else ['40GP' if line['load'] == '40FT' else line['load']]
    if is_lorry(line.get('type')):
        return []
    note = str(line.get('note') or '')
    for v in (line.get('type'), line.get('uom'), line.get('section'), note if re.search(r'(?:\bper|/)\s*(?:20|40|45)', note, _F) else ''):
        b = boxes(v)
        if b:
            return b
    return []


_NOWHERE = re.compile(r"(?:(?:THE|YOUR|OUR|JOB|PROJECT|CUSTOMERS?|CONSIGNEES?|BUYERS?|SAME|ANY|EACH|ONE) )*(?:SITES?|JOBSITE|FACTORY|PREMISES?|DOOR|WARE ?HOUSE|YARD|PORT|WHARF|JETTY|DEPOT|CUSTOMER|CONSIGNEE|DESTINATION|PLACES?|LOCATIONS?|STORE|POINTS?|STATE|AREA)$")


# "Transport from Klang to Kulim, Kedah by 10T lorry": the whole trip in the words of one fee
_BY_LORRY = re.compile(r"^(?:[Tt]ransport(?:ation)?|[Dd]eliver(?:y|ies)|[Tt]rucking|[Hh]aulage|[Tt]rips?|[Pp]engangkutan)(?:\s+(?:charges?|costs?|services?|rates?))?\s+(?:from\s+(?P<a>[A-Z][^()]{2,60}?)\s+)?to\s+(?P<b>[A-Z][^()]{2,60}?)\s+(?:by|using|with|via)\s+(?:an?\s+|one\s+|1\s+x\s+)?(?P<v>\S.{1,60})$")


def away_of(line):
    """1D45: the place a lorry's price names besides the trip of its paper ("Lorry 10T to Ipoh", "Lorry 10T from Rawang"): {'to', 'from', 'name': the lorry without
    them}, None when it names none. awayOf in web/quote_record_calc.js is the same rule."""
    t = str((line or {}).get('type') or '').strip()
    try:
        priced = float(str((line or {}).get('rate') or 0).replace(',', '')) > 0
    except ValueError:
        priced = False
    if not line or line.get('cond') or not priced or not re.search(r'\s(?:to|from)\s+[A-Z]', t):
        return None
    m = _BY_LORRY.match(t)
    if m and vehicle_of({'type': m.group('v'), 'uom': 'TRIP'}):
        end = lambda x: '' if _NOWHERE.match(re.sub(r'[^A-Z0-9]+', ' ', str(x or '').upper()).strip()) else re.sub(r'[\s.,;]+$', '', x or '')      # noqa: E731
        if end(m.group('b')) or end(m.group('a')):
            return {'to': end(m.group('b')), 'from': end(m.group('a')), 'name': m.group('v')[:1].upper() + m.group('v')[1:]}
    back = re.search(r',?\s*\(?return trip\)?$', t, re.I)
    t = t[:back.start()].strip() if back else t
    got = {}
    for word in ('to', 'from'):
        m = re.match(r'^(.*\S)\s+' + word + r'\s+([A-Z][^()]{2,70})$', t)
        if m:
            t = m.group(1)
            place = re.sub(r'[^A-Z0-9]+', ' ', m.group(2).upper()).strip()
            got[word] = '' if _NOWHERE.match(place) else re.sub(r'[\s.,;]+$', '', m.group(2))
    if not (got.get('to') or got.get('from')) or not (vehicle_of({'type': t, 'uom': 'TRIP'}) or _ROAD.search(t)):
        return None
    return {'to': got.get('to', ''), 'from': got.get('from', ''), 'name': t + (', return trip' if back else '')}


def named_places(rec):
    """how many lorries of a quotation name a place of their own that is known, less those that name one nobody knows: of two readings of one paper the one that knows more"""
    if rec.get('mode') != 'Land':
        return 0
    import quote_lorry
    named = [a for a in (away_of(l) for l in rec.get('lines') or []) if a]
    return sum(1 if quote_lorry._known(v) else -1.5 for a in named for v in (a['to'], a['from']) if v)


def same_size(a, b):
    p, q = boxes_of(a), boxes_of(b)
    if p and q:
        return any(x == y or x[:2] == y[:2] and '40' in (x, y) for x in p for y in q)
    v, w = (vehicle_of(x, 'BARGE') or vehicle_of(x) for x in (a, b))
    return not v or not w or v == w or not vehicle_of(a, 'BARGE') and not vehicle_of(b, 'BARGE') and one_lorry(facts_of(a.get('type')), facts_of(b.get('type')))


def _said(line, rx):
    return bool(rx.search(str(line.get('type') or '')) or rx.search(str(line.get('section') or '')))


def _lcl_line(l):
    return l['load'] == 'LCL' if l.get('load') else not boxes_of(l) and _said(l, _LCL)


def _box_line(l):
    return is_box(l['load']) if l.get('load') else bool(boxes_of(l)) or unit_of(l) == 'CONT' or _said(l, _FCL)


def _bare(text):
    """A fee's name without its size."""
    t = _BOTH.sub(' ', _GP_HC.sub(' ', str(text or '')))
    return _ONE.sub(lambda m: m.group(1) + ' ' if m.group(3) or m.group(4) else m.group(0), t)


def _base(l):
    # the letters of any language: two Chinese names are not the same fee
    sec = re.sub(r'\d{2}(?:ft|gp|hc|hq|dc)', '', ''.join(c for c in str(l.get('section') or '').lower() if c.isalpha() or c in '0123456789'))
    return sec + '|' + ''.join(c for c in re.sub(r'\b(?:lcl|fcl|per|containers?|cntrs?|size|the|for|x)\b', ' ', _bare(l.get('type')).lower()) if c.isalpha())


def _lines(rec):
    return [l for l in (rec or {}).get('lines') or [] if isinstance(l, dict)]


def kind_of(rec):
    """By the CBM (LCL), for a container, a lorry, a barge, by air … as its mode says, else its fees."""
    ls = _lines(rec)
    text, m = ' | '.join(str(l.get('type') or '') for l in ls), str((rec or {}).get('mode') or '')
    if m in ('Air', 'Courier'):
        return m
    if re.search(r'barge|landing\s*craft|\blct\b|\btug\b', text, _F) or m == 'Conventional':
        return 'Barge'
    vol = sum(1 for l in ls if not l.get('cond') and re.match(r'^(?:CBM|W/M|KG)$', str(l.get('uom') or ''), _F))
    if m == 'LCL' or not m and vol and vol * 2 >= sum(1 for l in ls if not l.get('cond')):
        return 'LCL'
    if m == 'FCL' or re.search(r"\b(?:20|40|45)\s*'?\s*(?:gp|hc|hq|dc|rf|ot|fr)\b|container", text, _F):
        return 'Container'
    if m == 'Land' or re.search(r'lorry|truck|trailer|prime\s*mover|crane|\b\d+(?:\.\d+)?\s*(?:t|ton|tonne)s?\b', text, _F):
        return 'Lorry'
    return m or 'Other'


def _money(v):
    try:
        return float(str(v or 0).replace(',', ''))
    except ValueError:
        return 0.0


def loads(rec):
    """The loads a quotation has a price for, LCL first, then the containers from the smallest."""
    if not rec:
        return []
    kind = kind_of(rec)
    family = kind.upper()
    priced = [l for l in _lines(rec) if l.get('cond') in (None, '', 'cost')]
    if family in ('LORRY', 'BARGE'):
        car = vehicles_in(_lines(rec), family)
        said = {car(l) for l in priced if l.get('cond') == 'cost' or _money(l.get('rate')) > 0} - {''}
        return sorted((f'{family} {v}' for v in said), key=lambda k: (order(k), k)) or [family]
    if kind not in ('LCL', 'Container'):
        return [family]
    main = [l for l in priced if quote_kinds.kind(l, rec) == 'freight']
    lcl = kind == 'LCL' or any(_lcl_line(l) for l in priced) or any(_box_line(l) for l in main) and any(_MEASURED.match(unit_of(l)) and not _box_line(l) for l in main)
    out = ['LCL'] if lcl else []
    if kind == 'Container' or any(_box_line(l) for l in main):
        src = next((L for L in (main, [l for l in priced if quote_kinds.kind(l, rec) == 'haul'], priced) if any(boxes_of(l) for l in L)), [])
        said = {b for l in src for b in boxes_of(l)}
        if not said:
            cg = rec.get('cargo') or {}
            said = set(boxes(f"{cg.get('text') or ''} {cg.get('pkgs') or ''}"))
        # "40'" alone is a 40ft; beside a 40HC it is a 40ft of its own only when one fee has both prices
        own40 = '40GP' in said or '40' in said and ('40HC' not in said or any('40' in boxes_of(a) and ('40HC' in boxes_of(a) or any(b is not a and '40HC' in boxes_of(b) and _base(a) == _base(b) for b in src)) for a in src))
        L = {('40FT' if own40 else '') if b in ('40', '40GP') else b for b in said} - {''}
        out += sorted(L, key=lambda b: _AT.get(b, 99)) or ['CONT']
    return out


def route_loads(recs):
    """The loads the quotations of one route are compared for, a list for each. A lorry (or a barge) whose size is not written goes
    with the only size the others say."""
    every = [loads(r) for r in recs]
    sizes = {f: {k for L in every for k in L if k != f and fam(k) == f} for f in ('LORRY', 'BARGE')}
    return [[next(iter(sizes[k])) if len(sizes.get(k) or ()) == 1 else k for k in L] for L in every]


def sized(load):
    """A load that says a size: a 40HC, a lorry of 10 tonnes."""
    return is_box(load) or ' ' in str(load or '')


def for_load(rec, load):
    """The quotation with the fees of one load only (a lorry whose size is not written: one price for any size); None when it has no
    price for it."""
    if not rec:
        return None
    every = loads(rec)
    if load not in every:
        return rec if len(every) == 1 and every[0] in ('LORRY', 'BARGE') and fam(load) == every[0] else None
    L, family = _lines(rec), fam(load)
    mixed = 'LCL' in every and len(every) > 1
    car = vehicles_in(L, family)

    def other(l, b):
        return any(x is not l and _base(x) == _base(l) and b in boxes_of(x) for x in L)

    def fits(l):
        if family in ('LORRY', 'BARGE'):
            want, v = load[len(family) + 1:], car(l)
            return not want or not v or v == want
        if load != 'LCL' and not is_box(load) or load == 'LCL' and len(every) == 1:
            return True
        if load == 'LCL':
            return not _box_line(l)
        if _lcl_line(l) or mixed and _MEASURED.match(unit_of(l)) and not _box_line(l):
            return False
        B = boxes_of(l)
        if not B or load == 'CONT':
            return True
        any40 = '40' in B or '40GP' in B
        if load == '40FT':
            return any40
        if load in B:
            return True
        return any40 and not other(l, load) if load.startswith('40') else load.startswith('20') and load != '20FT' and '20FT' in B and not other(l, load)

    def size_only(l):
        if family in ('LORRY', 'BARGE'):
            return bool(car(l))
        if load != 'LCL' and not is_box(load) or load == 'LCL' and len(every) == 1:
            return False
        return bool(boxes_of(l)) or _lcl_line(l) or bool(mixed and _MEASURED.match(unit_of(l)))

    def same(l):
        return car(l) if family in ('LORRY', 'BARGE') else (_base(l), tuple(boxes_of(l)))

    F = [l for l in L if fits(l)]
    own = [l for l in F if size_only(l)]
    spec = next((x for x in ([l for l in own if quote_kinds.kind(l, rec) == k] for k in ('freight', 'haul')) if x), own)   # its freight says it: a "THC 40'" is for every 40-foot size
    lines = F
    # the size that was shipped is charged and the others are marked as alternatives: under their own size they are its price. An
    # alternative of the shipped size itself (a side loader instead of the normal truck) stays one
    if any(not l.get('alt') for l in spec):
        # 1D24: "Ocean freight 20GP", "Ocean freight 40HC" a line each and "THC RM 345/20' RM 515/40HC" on one: the THC of the 40HC is marked
        # as an alternative (of the 20GP's), but it is what a 40HC pays
        if family not in ('LORRY', 'BARGE') and (load == 'LCL' or is_box(load)) and len(every) > 1 and any(l.get('alt') and size_only(l) for l in F):
            paid, others, lines = {_base(l) for l in F if not l.get('alt')}, {_base(l) for l in L if not l.get('alt') and size_only(l)}, []
            for l in F:
                b = _base(l)
                if l.get('alt') and size_only(l) and b not in paid and b in others:
                    paid.add(b)
                    l = {**l, 'alt': False}
                lines.append(l)
    else:
        real, done, lines = {same(l) for l in L if not l.get('alt') and size_only(l)}, set(), []
        for l in F:
            k = same(l)
            if l.get('alt') and size_only(l) and k not in real and k not in done:
                done.add(k)
                l = {**l, 'alt': False}
            lines.append(l)
    if len(lines) == len(L) and all(a is b for a, b in zip(lines, L)):
        return rec
    theirs = len(every) < 2 or all(l.get('alt') or l.get('cond') or any(l is x for x in F) for l in L) and all(a is b for a, b in zip(F, lines))   # their own total stays with the load that was shipped
    return {**rec, 'lines': lines, 'load': load, 'quotedTotal': rec.get('quotedTotal') if theirs else {}}
