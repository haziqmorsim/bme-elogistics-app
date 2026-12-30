"""V132A · Historical cost lookup with lockable conditions (read-only).

Answers questions like: "Subang → Port Klang, 20T lorry, B/L fee: what did we pay / get
quoted before?" across every source the system already holds:

  * Journey ledger (audited invoices + quotations, imported invoices)
  * Excel land-transport ledger (origin / destination company, tonnage, length, DO)
  * Quotation workspace (every supplier rate entered on the quotation board)
  * AI-verified invoices (fee lines reviewed in Invoice Verification)

Fee names are matched by meaning, not by identical text: "B/L", "BL FEE", "Bill of Lading",
"Bill of Lading/SMK/Telex" are the same family; "THC 40'HC" = "Terminal handling 40HC".
Each condition (fee, route, equipment, supplier, period) can be locked or released, and the
response says how many more records would appear if a lock were released.

Nothing here writes data. Figures are descriptive history, not a market price.
"""
import datetime
import difflib
import whole_parts
import functools
import math
import re
import statistics

from invoice_verification import SUPPLIER_LEGAL_ALIASES, canonical_fee, _fee_family, supplier_name_matches
import fee_names
import job_numbers   # 1C75
import place_canon
import place_same
import route_side
from invoice_scanner import VENDORS

# ───────────────────────── text helpers ─────────────────────────

_EQUIP_TOKEN = re.compile(r'^\d{1,3}(?:T|FT|HC|GP|FR|OT|RF)(?:DG)?$')
_NOISE = {'TO', 'FROM', 'EX', 'VIA', 'AND', 'DO', 'NO', 'NOT', 'SUPPLIED', 'CARGO', 'LAND', 'X', 'RM', 'MYR',
          'TYPE', 'UNSPECIFIED', 'SPECIFIED', 'PER', 'ONLY', 'ITEM', 'ITEMS', 'LINE'}


def _num(value):
    try:
        x = float(str(value).replace(',', '')) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _iso(value):
    s = str(value or '').strip()
    m = re.match(r'^(\d{4})-(\d{2})-(\d{2})', s)
    if m:
        return s[:10]
    m = re.match(r'^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$', s)
    if m:
        d, mo, y = m.groups()
        try:
            return datetime.date(int(y), int(mo), int(d)).isoformat()
        except ValueError:
            return ''
    return ''


@functools.lru_cache(maxsize=50000)
def _fee_words_cached(text):
    return tuple(w for w in canonical_fee(text).split() if not _EQUIP_TOKEN.fullmatch(w) and w not in _NOISE and not w.isdigit())


def fee_words(text):
    """Canonical fee words without equipment sizes or route noise."""
    return list(_fee_words_cached(str(text or '')))


@functools.lru_cache(maxsize=50000)
def _family(text):
    return _fee_family(text)


_SUB_SERVICE = frozenset({'TELEX', 'SMK', 'AMENDMENT', 'AMEND', 'SURRENDER', 'CORRECTION', 'COURIER', 'EXPRESS', 'SWITCH'})


@functools.lru_cache(maxsize=200000)
def fee_similarity(a, b):
    """0..1 similarity by fee meaning. Different fee families never match.

    V1C·20: when the fee map knows both names (fee_map.py — every name a fee goes by), it decides: different fees 0,
    one fee written two ways at least 0.9, a bundle or extra detail 0.6 (shown for review only)."""
    import fee_map
    ma, mb = fee_map.classify(a), fee_map.classify(b)
    if ma.types and mb.types:
        rel = fee_map.same_fee(ma, mb)
        if not rel:
            return 0.0
        base = _fee_similarity_words(a, b)
        return max(0.9, base) if rel == 'same' else min(base, 0.6)
    return _fee_similarity_words(a, b)


@functools.lru_cache(maxsize=200000)
def _fee_similarity_words(a, b):
    wa, wb = set(fee_words(a)), set(fee_words(b))
    if not wa or not wb:
        return 0.0
    fa, fb = _family(a), _family(b)
    if fa and fb:
        if fa != fb:
            return 0.0
        # Same family but a separately billed sub-service (B/L fee vs Telex release / SMK / amendment).
        qa, qb = wa & _SUB_SERVICE, wb & _SUB_SERVICE
        if qa != qb:
            missing = (qb - qa) if not qa else (qa - qb)
            only_sub = len(wb - qa - {fb.replace('BILL_OF_LADING', 'BILL_LADING')} - _SUB_SERVICE) == 0
            if missing and (not qa and len(wb) <= 2 or qa and not qb):
                return 0.0                      # "BL TELEX" is not a B/L fee; "Telex" query never matches plain B/L
            return 0.58 if only_sub else 0.6   # combined line "Bill of Lading/SMK/Telex": shown only when released
        overlap = len(wa & wb) / max(len(wa | wb), 1)
        return round(0.86 + 0.14 * overlap, 3)
    if fa or fb:
        small, big = (wa, wb) if not fa else (wb, wa)
        if small <= big:
            return 0.8
        return round(0.55 * len(wa & wb) / max(len(small), 1), 3)
    if wa == wb:
        return 1.0
    inter = len(wa & wb)
    if not inter:
        ratio = difflib.SequenceMatcher(None, ' '.join(sorted(wa)), ' '.join(sorted(wb))).ratio()
        return round(0.8 * ratio, 3) if ratio >= 0.86 else 0.0
    overlap_coefficient = inter / min(len(wa), len(wb))
    jaccard = inter / len(wa | wb)
    return round(0.55 * overlap_coefficient + 0.45 * jaccard, 3)


@functools.lru_cache(maxsize=200000)
def fee_exact(a, b):
    """Same fee in the strict sense: same family and no extra distinguishing words."""
    import fee_map
    ma, mb = fee_map.classify(a), fee_map.classify(b)
    if ma.types and mb.types:
        if fee_map.same_fee(ma, mb) != 'same':
            return False
        # a specific search ("low loader") never accepts a generic record ("transport")
        va = [v for v in ma.vehicle if not v[0].isdigit()]
        vb = [v for v in mb.vehicle if not v[0].isdigit()]
        return not va or bool(vb)
    return _fee_exact_words(a, b)


def _fee_exact_words(a, b):
    wa, wb = set(fee_words(a)), set(fee_words(b))
    if not wa or not wb:
        return False
    fa, fb = _family(a), _family(b)
    if fa != fb:
        return False
    # Every word of the search must be in the record: a specific search ("low loader")
    # never accepts a generic record ("transport"), but "B/L" accepts "Bill of Lading/SMK/Telex".
    return wa <= wb


# ───────────────────────── billing units ─────────────────────────

def strict_place(a,b):
    same=same_place(a,b)
    if same is not None:return same
    x,y=place_keys(str(a)),place_keys(str(b))
    return bool(x[0] or x[1]) and x[:2]==y[:2] and (not x[2] or not y[2] or x[2]==y[2])

def strict_uom(value):
    u=re.sub(r'[^A-Z0-9/]', '', str(value or '').upper().replace('³','3'))
    return {'M3':'CBM','PERCBM':'CBM','WM':'W/M','TRIPS':'TRIP','PERTRIP':'TRIP','KGS':'KG','TONNES':'MT','TONNE':'MT','HOURS':'HOUR','HR':'HOUR','HRS':'HOUR','DAYS':'DAY','SHP':'SHIPMENT','PERSET':'SET','PERSHIPMENT':'SHIPMENT','PERBL':'BL','B/L':'BL','PERKG':'KG','PERMT':'MT','CONTR':'CONTAINER','CNTR':'CONTAINER','CONT':'CONTAINER','CONTAINERS':'CONTAINER','PERCONTAINER':'CONTAINER'}.get(u,u) if u not in ('','UNIT','UNITS','EA','EACH','PCS','PC','UN','NO','NOS') else ''

def uom_class(value):
    u = re.sub(r"[^A-Z0-9/]", '', str(value or '').upper())
    if not u or u in ('UNIT', 'UNITS', 'UN', 'EA', 'EACH', 'PCS', 'PC', 'NOS', 'NO'):
        return ''
    if re.fullmatch(r'(?:\d{2}(?:GP|HC|HQ|DC|DV|FR|OT|RF|FT)(?:DG)?|CONTR?|CONTAINERS?|CNTR|BOX|TEU|FEU|PERCONTAINER)', u):
        return 'CONTAINER'
    if u in ('CBM', 'M3', 'M³', 'RT', 'W/M', 'WM', 'PERRT', 'REVENUETON', 'FRT', 'FREIGHTTON', 'PERCBM'):
        return 'VOLUME'
    if u in ('KG', 'KGS', 'TON', 'TONS', 'TONNE', 'TONNES', 'MT', 'PERKG'):
        return 'WEIGHT'
    if u in ('TRIP', 'TRIPS', 'TRUCK', 'LORRY', 'PERTRIP', 'VEHICLE'):
        return 'TRIP'
    if u in ('DAY', 'DAYS', 'WEEK', 'WEEKS', 'WK', 'WKS', 'HOUR', 'HOURS', 'HR', 'HRS', 'MONTH', 'MONTHS'):
        return 'TIME'
    return 'LUMP'


UOM_LABELS = {'CONTAINER': 'per container', 'VOLUME': 'per CBM / RT', 'WEIGHT': 'per weight', 'TRIP': 'per trip',
              'TIME': 'per time unit', 'LUMP': 'per set / job / shipment'}


# ───────────────────────── places ─────────────────────────

_PLACES = (
    (r'\bWEST\s*PORT\b|\bNORTH\s*PORT\b|\bPORT\s*KLANG\b|\bPELABUHAN\s+KLANG\b|\bPKL\b|\bP\.\s*KLANG\b|\bPTKLANG\b', 'PORT KLANG'),
    (r'\bBOILER\s*ME?R?CH\b|\bSUBANG(?:\s+JAYA)?\b|\bBSB\b', 'SUBANG'),
    (r'\bSHAH\s+ALAM\b', 'SHAH ALAM'),
    (r'\bKLIA\b|\bKUALA\s+LUMPUR\s+INT\w*', 'KLIA'),
    (r'\bKUALA\s+LUMPUR\b', 'KUALA LUMPUR'),
    (r'\bPASIR\s+GUDANG\b', 'PASIR GUDANG'),
    (r'\bTANJUNG\s+PELEPAS\b|\bTG\.?\s*PELEPAS\b|\bPTP\b', 'TANJUNG PELEPAS'),
    (r'\bPENANG\b|\bPULAU\s+PINANG\b|\bBUTTERWORTH\b|\bPRAI\b', 'PENANG'),
    (r'\bKUANTAN\b|\bGEBENG\b', 'KUANTAN'),
    (r'\bBINTULU\b', 'BINTULU'), (r'\bSIBU\b', 'SIBU'), (r'\bTAWAU\b', 'TAWAU'), (r'\bLAHAD\s+DATU\b', 'LAHAD DATU'),
    (r'\bSANDAKAN\b', 'SANDAKAN'), (r'\bKOTA\s+KINABALU\b|\bKK\s+PORT\b', 'KOTA KINABALU'), (r'\bKUCHING\b', 'KUCHING'),
    (r'\bMIRI\b', 'MIRI'), (r'\bRAWANG\b', 'RAWANG'), (r'\b(?<!PORT\s)KLANG\b', 'KLANG'),
    (r'\bSURABAYA\b', 'SURABAYA'), (r'\bJAKARTA\b|\bTANJUNG\s+PRIOK\b', 'JAKARTA'), (r'\bABIDJAN\b', 'ABIDJAN'),
    (r'\bSINGAPORE\b', 'SINGAPORE'), (r'\bSHANGHAI\b|\bPUDONG\b', 'SHANGHAI'),
)
_STATES = {'SELANGOR', 'JOHOR', 'PAHANG', 'PERAK', 'KEDAH', 'KELANTAN', 'TERENGGANU', 'MELAKA', 'MALACCA',
           'SABAH', 'SARAWAK', 'PERLIS', 'NEGERI', 'SEMBILAN', 'PUTRAJAYA', 'LABUAN', 'MALAYSIA', 'INDONESIA'}
# 1D45: the words of the other countries say no more than a state does ("Shanghai, China" and "Ningbo, China" were one place)
_STATES |= {w for c in route_side._COUNTRIES for w in c.upper().replace('-', ' ').split() if len(w) >= 4 and w not in ('GUINEA', 'NEW')} | {'KOREA', 'KINGDOM', 'EMIRATES'}
_PLACE_STOP = {'SDN', 'BHD', 'BERHAD', 'ENGINEERING', 'INDUSTRIES', 'INDUSTRY', 'ENTERPRISE', 'TRADING', 'COMPANY', 'CO',
               'PALM', 'OIL', 'MILL', 'ESTATE', 'PLANTATION', 'GROUP', 'HOLDINGS', 'LIMITED', 'LTD', 'PT', 'THE',
               'INTEGRATED', 'INTERGRATED', 'SUSTAINABLE', 'NOT', 'SUPPLIED', 'STATED', 'SITE', 'FACTORY', 'PORT',
               'JETTY', 'WAREHOUSE', 'CITY', 'TOWN', 'JALAN', 'LOT', 'KAWASAN', 'ARAH', 'PERINDUSTRIAN', 'TAMAN',
               'BANDAR', 'BATU', 'QUALITY', 'ONTIME', 'SERVICES', 'LOGISTICS', 'GLOBAL', 'INTERNATIONAL', 'AIR'}


@functools.lru_cache(maxsize=50000)
def place_keys(text):
    """Return ({canonical places}, {fallback tokens}, {states})."""
    s = ' ' + re.sub(r'[^A-Z0-9 ]', ' ', str(text or '').upper().replace('BOILERMERCH', 'BOILERMECH')) + ' '
    strong = set()
    for pattern, key in _PLACES:
        if re.search(pattern, s):
            strong.add(key)
            s = re.sub(pattern, ' ', s)
    words = [w for w in s.split() if len(w) >= 4 and not w.isdigit()]
    states = {w for w in words if w in _STATES}
    weak = {w for w in words if w not in _STATES and w not in _PLACE_STOP}
    return frozenset(strong), frozenset(weak), frozenset(states)


@functools.lru_cache(maxsize=50000)
def _canon(text):
    try:
        return place_canon.canon(text)
    except Exception:  # noqa: BLE001 — a name the rules cannot read is simply not known
        return None


def _company(pid):
    """A specific company / mill (not a town, a port or 'address not printed')."""
    return bool(pid) and pid != 'X' and not pid.startswith(('T_', 'S_')) and pid not in ('PK', 'KLIA', 'PVG')


def same_place(a, b):
    """1C23: True / False when both are known places (one id however each is written), None when unknown."""
    x, y = _canon(str(a or '')), _canon(str(b or ''))
    if not x or not y or 'X' in (x, y):
        return None
    if x == y:
        return True
    return False if (_company(x) and _company(y)) or (x.startswith('S_') and y.startswith('S_')) else None


def _where(text):
    """1D45: a mill or factory that is known, with the town it is in ("KKS Seri Intan" is in Teluk Intan); any other text as it is"""
    pid = _canon(str(text or ''))
    return place_canon.P[pid][0] if pid and pid != 'X' and pid in place_canon.P else str(text or '')


@functools.lru_cache(maxsize=200000)
def place_score(query, value):
    # 1C23: two known companies are the same place or not — “Refracon (Kampung Baru Subang)” is not Boilermech
    # Subang, “Cathay, Klang” is not “Julik, Klang”; “ISPOC INTERGRATED” is “ISPOC INTEGRATED … O8L”
    if not str(query or '').strip():
        return 1.0
    same = same_place(query, value)
    if same is not None:
        return 1.0 if same else 0.0
    qs, qw, qst = place_keys(query)
    vs, vw, vst = place_keys(value)
    # 1D45: by the towns both name and how far apart they are — one word in common ("Sungai Petani", "Sungai Buloh"; "China") made two places one, and a name
    # with no word of four letters was every place
    x, y = _where(query), _where(value)
    n, away = place_same.place(x, y)
    if ('PORT KLANG' in qs) != ('PORT KLANG' in vs):
        return 0.6 if n >= 2 else 0.0                             # Port Klang the port, Klang the town
    if place_same.one_town(x, y) or qs & vs and not away:
        return 1.0
    if n >= 2:
        return 0.6                                                # the next town: close, another trip
    if n == 1 or qst & vst and not qs and not qw and not away:
        return 0.75 if not qs and not qw else 0.5                 # "Pahang" asked finds every place of Pahang; "Kuantan" asked is not proven by "Pahang"
    return 0.0


# ───────────────────────── equipment ─────────────────────────

def equipment_set(text):
    return set(_equipment_cached(str(text or '')))


@functools.lru_cache(maxsize=50000)
def _equipment_cached(text):
    s = text.upper()
    s = re.sub(r'(\d+)\.0+\s*(FT|T)\b', r'\1\2', s)
    s = re.sub(r"(\d{1,3})\s*-\s*\d{1,3}\s*FT\b", r'\1FT', s)  # 15-17FT -> 15FT (lower bound class)
    out = set()
    for size, unit in re.findall(r'(?<![A-Z0-9.])(\d{1,3})\s*(FT|FEET|TONNES?|TONS?|MT|T)(?![A-Z])', s):
        n = int(size)
        if n <= 0:
            continue
        out.add(f'{n}FT' if unit in ('FT', 'FEET') else f'{n}T')
    for n, kind, dg in re.findall(r"(?<![A-Z0-9])(20|40|45)\s*['’`]?\s*(HC|HQ|GP|DC|DV|FR|OT|RF|FLAT\s*RACK|OPEN\s*TOP|REEFER)\s*(DG)?\b", s):
        kind = re.sub(r'\s+', '', kind).replace('HQ', 'HC').replace('DC', 'GP').replace('DV', 'GP')
        kind = {'FLATRACK': 'FR', 'OPENTOP': 'OT', 'REEFER': 'RF'}.get(kind, kind)
        out.add(n + kind + dg)
    if re.search(r'\bLOW\s*-?\s*LOADER\b|\bLOWBED\b|\bLOW\s*BED\b|(?:^|[\s/])LL(?:[\s/]|$)', s):
        out.add('LOW LOADER')
    if re.search(r'\bPRIME\s+MOVER\b', s):
        out.add('PRIME MOVER')
    return frozenset(out)


_BOX_KIND = re.compile(r'(?:20|40|45)(?:HC|GP|FR|OT|RF)')
_BOX_FEET = re.compile(r"(?<![\d.,])(20|40|45)\s*(?:['’′`]|FT\b|FEET\b|FOOT(?:ER)?\b)")
_BY_LORRY = re.compile(r'\b(?:LORR(?:Y|IES)|TRUCKS?|TRAILERS?|PRIME\s*MOVERS?|LOW\s*-?\s*(?:LOADER|BED)S?|FLAT\s*-?\s*BEDS?|TONNERS?|TRANSPORT\w*)\b')
_PER_BOX = re.compile(r'(?:PER)?(?:CONT(?:AINER)?S?|CONTR|CNTRS?|CTNR|BOX)')


def only_box(texts):
    """1D45: the one container size a job or a quotation names ('40HC'; the length of a lorry is no container): its price "per container" that says no size is for
    that one. '' when it names two sizes, or none. The page has the same rule for the job that asks (hgBox in web/quotation_workbench.js)."""
    kinds, feet = set(), set()
    for t in texts:
        t = str(t or '').upper()
        kinds |= {x for x in equipment_set(t) if _BOX_KIND.fullmatch(x)}
        if not _BY_LORRY.search(t):
            feet |= set(_BOX_FEET.findall(t))
    kinds |= {f + 'GP' for f in feet if not any(k.startswith(f) for k in kinds)}
    return kinds.pop() if len(kinds) == 1 else ''


def _for_box(equipment, uom, box):
    """the size of a price per container that says none is the only one its job or quotation names"""
    if box and _PER_BOX.fullmatch(re.sub(r'[^A-Z]', '', str(uom or '').upper())) and not any(x[:2] in ('20', '40', '45') for x in equipment):
        return equipment | {box}
    return equipment


def equipment_label(items):
    order = lambda x: (0 if x.endswith('T') and x[:-1].isdigit() else 1 if x.endswith('FT') else 2, x)
    return ' · '.join(sorted(items, key=order))


# ───────────────────────── source normalisation ─────────────────────────

_RATE = re.compile(r'^(?:(RM|MYR|US|USD|SGD|EUR)\s*)?(\d+(?:,\d{3})*(?:\.\d+)?)', re.I)


def _quote_bid_price(bid):
    if not isinstance(bid, dict) or bid.get('notApplicable'):
        return None
    m = _RATE.match(str(bid.get('rate') or '').strip())
    if not m:
        return None
    value = _num(m.group(2))
    qty = _num(bid.get('qty'))
    fx = _num(bid.get('fx') or 1) or 1
    currency = (m.group(1) or 'MYR').upper()
    if value is None or value < 0 or not qty or qty <= 0 or not str(bid.get('uom') or '').strip():
        return None
    if currency not in ('MYR', 'RM') and not fx > 1:
        return None
    return round(value * fx, 4), round(value * qty * fx, 2), qty


def _land_fee_text(r):
    display = str(r.get('equipmentDisplay') or '')
    vehicle = 'LOW LOADER ' if re.search(r'(?:^|[\s/])LL(?:[\s/]|$)', display.upper()) else ''
    return 'TRANSPORT ' + vehicle + 'LORRY'


def _last_route(value):
    # 1C23: a known place is one id however it is written (spelling slips on invoices no longer hide the last price)
    pid = _canon(str(value or ''))
    if pid and pid != 'X':
        return 'PLACE:' + pid
    # Keep the actual pickup/delivery site, including meaningful lot numbers.
    value = str(value or '').upper().replace('BOILERMERCH', 'BOILERMECH')
    value = re.sub(r'\b(?:SDN|BHD|BERHAD)\b', ' ', value)
    key = ' '.join(re.findall(r'[A-Z0-9]+', value))
    return '' if key in ('UNKNOWN', 'N A', 'NA', 'NOT SUPPLIED', 'NOT STATED', 'NOT RECORDED') else key


def _last_equipment(text):
    # Preserve exact decimal sizes and explicit ranges; a 15–17FT class isn't 15FT.
    text = str(text or '').upper().replace('–', '-').replace('—', '-')
    tokens = set()
    def take(match):
        a, b, unit = match.groups()
        suffix = 'FT' if unit in ('FT', 'FEET', 'FOOT') else 'T'
        size = format(float(a), 'g')
        tokens.add((size + '-' + format(float(b), 'g') if b else size) + suffix)
        return ' '
    remaining = re.sub(r'(?<![A-Z0-9.])(\d+(?:\.\d+)?)\s*(?:-\s*(\d+(?:\.\d+)?)\s*)?(FT|FEET|FOOT|TONNES?|TONS?|T)\b', take, text)
    tokens.update(equipment_set(re.sub(r'\b\d+(?:\.\d+)?\s*MT\b', ' ', remaining)))
    for pattern, label in ((r'\bFLAT[ -]?BED\b', 'FLATBED'), (r'\bLORRY CRANE\b', 'LORRY CRANE'),
                           (r'\bTANKER\b', 'TANKER'), (r'\bCARGO(?: LORRY| TRUCK)?\b', 'CARGO'),
                           (r'\bFCL\b', 'FCL'), (r'\bLCL\b', 'LCL')):
        if re.search(pattern, remaining):
            tokens.add(label)
    return tokens


def _equipment_value(value, unit):
    text = str(value or '').strip()
    return text + unit if re.fullmatch(r'\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?', text) else text


def _history_evidence(row):
    excel = row.get('excelSource')
    excel = excel if isinstance(excel, dict) else {}
    page = str(row.get('sourcePages') or '')
    pdf_id = str(row.get('pdfDocumentId') or '')
    return {
        'document': str(row.get('sourceDocument') or ''),
        'location': page or str(row.get('source') or ''),
        'pdfId': int(pdf_id) if re.fullmatch(r'[1-9]\d{0,14}', pdf_id) else None,
        'workbookSha': str(row.get('sourceWorkbookSha') or ''),
        'excel': bool(row.get('isExcelSource') or excel),
        'sheet': str(excel.get('source_sheet') or ''),
        'row': excel.get('source_row'),
    }


def _valid_invoice_date(value):
    try:
        return datetime.date.fromisoformat(_iso(value)).isoformat()
    except ValueError:
        return ''


def _last_billing_unit(value):
    unit = strict_uom(value)
    return {'PERB/L':'BL','PERBOL':'BL','PERBILLOFLADING':'BL',
            'CONT':'CONTAINER','CONTAINERS':'CONTAINER','PERCONTAINER':'CONTAINER',
            'PERCONT':'CONTAINER','PERCONTR':'CONTAINER','PERCNTR':'CONTAINER',
            'PERSEAL':'SEAL','PERJOB':'JOB'}.get(unit,unit)


def _last_fee_scope(value):
    name = re.sub(r'\s+PER\s+(?:B\s*/\s*L|BL|BILL OF LADING)\s*$', '', value, flags=re.I)
    return _family(name), frozenset(fee_words(name))


@functools.lru_cache(maxsize=100000)
def _last_same_fee(a, b):
    """1D48: one fee under two names ("BAF", "Bunker adjustment factor"), as in the history of the Analysis; before, only the same words counted"""
    import fee_map
    import same_price
    if _last_fee_scope(a) == _last_fee_scope(b) and (fee_map.same_fee(a, b) or not (fee_map.classify(a).types and fee_map.classify(b).types)):
        return True
    return fee_map.same_fee(a, b) == 'same' and same_price.one_ride(a, b)          # LSS and LSF stay two charges


def _last_route_pair(origin, destination):
    return _last_route(origin), _last_route(destination)


def _last_invoice_rate_eligible(entry, today):
    ref = entry.get('ref') or ''
    date = entry.get('invoiceDate') or ''
    return bool((entry.get('trusted') or entry.get('recorded')) and entry.get('qty')
                and (entry.get('unitRate') or 0)>0 and _last_route(ref)
                and not re.match(r'^(?:CREDIT NOTE|CN[\s/\d-])',ref,re.I)
                and date and date<=today and not entry.get('excludedForLastPrice'))


def _last_equipment_matches(fee, equipment, uom, entry):
    requested = _last_equipment(equipment + ' ' + fee + ' ' + uom)
    sensitive = (uom_class(uom) == 'CONTAINER' or _family(fee) in ('TRANSPORT', 'INLAND_TRANSPORT') or
                 re.search(r'\b(?:HAULAGE|TRANSPORT(?:ATION)?|TRUCK(?:ING)?|LORRY|LOW LOADER|OCEAN FREIGHT|SEA FREIGHT|BARGE FREIGHT)\b', fee_names.standard(fee)))
    if sensitive and not any(re.search(r'\d', item) for item in requested):
        return bool(re.search(r'\b(?:OCEAN|SEA|BARGE) FREIGHT\b', fee_names.standard(fee))
                    and _last_billing_unit(uom) in ('CBM','RT','W/M') and requested == entry.get('lastEquipment',set()))
    return requested == entry.get('lastEquipment',set())


def _supplier_text(value):
    name = ' '.join(re.findall(r'[A-Z0-9]+', str(value or '').upper()))
    return re.sub(r'\s+(?:SDN BHD|SENDIRIAN BERHAD|BERHAD|BHD)$', '', name)


_SUPPLIER_CODES = {_supplier_text(name): _supplier_text(code) for name, code in VENDORS}
_SUPPLIER_CODES.update({_supplier_text(name): _supplier_text(code)
                        for code, names in SUPPLIER_LEGAL_ALIASES.items() for name in names})


def supplier_history_matches(requested, *names):
    """Match exact normalized supplier names and known aliases, without fuzzy company-name similarity."""
    requested = _supplier_text(requested)
    if not requested:
        return False
    key = _SUPPLIER_CODES.get(requested, requested)
    return any(key == _SUPPLIER_CODES.get(name, name) for name in map(_supplier_text, names) if name)


def last_quote_price(entries, *, fee, origin, destination, equipment, uom, supplier, today=None):
    today = (today or job_numbers.today()).isoformat()
    if not fee_words(fee) or not _supplier_text(supplier):
        return {'count': 0, 'latest': [], 'median': None}
    route = _last_route_pair(origin, destination)
    unit = _last_billing_unit(uom)
    supplier_rows = [row for row in entries if supplier_history_matches(supplier, row.get('supplier'), row.get('supplierShort'))]
    same_fee = [row for row in supplier_rows if row['basis']=='ACTUAL' and _last_same_fee(fee,row['fee'])]
    same_route = [row for row in same_fee if all(route) and _last_route_pair(row['origin'],row['dest'])==route]
    eligible = [row for row in same_route if _last_invoice_rate_eligible(row,today)]
    same_unit = [row for row in eligible if unit and _last_billing_unit(row['uom'])==unit]
    bundled = re.compile(r'\b(?:INCLUSIVE OF|INCLUDES?|BUNDLED|LUMP[ -]?SUM|ALL[ -]?IN)\b',re.I)
    matched = [row for row in same_unit if not (bundled.search(fee) or bundled.search(row['fee']))
               and _last_equipment_matches(fee,equipment,uom,row)]
    # Recency comes from the printed invoice date.
    rows = _dedupe([dict(entry, date=entry['invoiceDate'], feeText=entry['fee']) for entry in matched])
    rows.sort(key=lambda row: (row['date'], row['trusted'], row['ref']), reverse=True)
    if not rows:
        if not same_fee:
            has_quote = any(row['basis']=='QUOTED' and _last_same_fee(fee,row['fee'])
                            and all(route) and _last_route_pair(row['origin'],row['dest'])==route
                            for row in supplier_rows)
            reason = 'quote_on_file' if has_quote else 'no_invoice_fee'
        elif not same_route:
            reason = 'different_route'
        elif not eligible:
            reason = 'incomplete_invoice'
        elif not same_unit:
            reason = 'different_uom'
        else:
            reason = 'equipment_or_bundle'
        return {'count':0,'latest':[],'median':None,'reason':reason}
    latest = [row for row in rows if row['date'] == rows[0]['date']]
    row = latest[0]
    return {
        'count': len(rows),
        'median': _stats(rows).get('median') if all(row['trusted'] for row in rows) else None,
        'latest': [{
            'rate': row['unitRate'], 'date': row['date'], 'supplier': row['supplier'], 'ref': row['ref'],
            'origin': row['origin'], 'destination': row['dest'], 'uom': row['uom'], 'qty': row['qty'], 'net': row['net'],
            'equipment': equipment_label(row['lastEquipment']), 'trusted': row['trusted'], 'evidence': row['evidence'],
        }],
        'latestCount': len(latest),
        'ambiguous': len({round(item['unitRate'], 4) for item in latest}) > 1,
    }


def normalise_sources(journey=(), quotations=(), reviews=(), exclude_review='', records=()):
    """Flatten every source into comparable history entries. records (1D45): the quotations of Quote Data — source 'record', which only same_price.py looks at."""
    entries = []
    for r in journey or ():
        if not isinstance(r, dict) or r.get('_archived'):
            continue
        net = _num(r.get('netRM'))
        if net is None or net <= 0:
            continue
        currency = str(r.get('currency') or r.get('currencyCode') or 'MYR').upper()
        if currency not in ('MYR', 'RM'):
            continue
        land = r.get('equipmentEvidence') == 'EXCEL_SOURCE' and 'transport' in str(r.get('service') or '').lower()
        description = str(r.get('displayDescription') or r.get('description') or '')
        fee_text = _land_fee_text(r) if land else description
        qty = _num(r.get('quantity'))
        basis = str(r.get('basis') or '').upper()
        if basis not in ('ACTUAL','QUOTED'):continue
        date = _iso(r.get('invoiceDate')) or _iso(r.get('quoteDate')) or _iso(r.get('deliveryDate')) or _iso(r.get('serviceDate'))
        equipment = equipment_set(' '.join(str(r.get(k) or '') for k in ('equipmentDisplay', 'container', 'uom')) + ' ' + description)
        anchors = r.get('anchors')
        anchors = anchors if isinstance(anchors, dict) else {}
        last_spec = []
        if r.get('equipmentEvidence') not in ('SAME_INVOICE_CONTEXT', 'MIXED_INVOICE_CONTEXT', 'UNKNOWN'):
            last_spec = [r.get('equipmentDisplay'), r.get('container')]
        last_spec += [anchors.get('vehicleType'), _equipment_value(anchors.get('vehicleRatedTonnage') or r.get('tonnage'), 'T'),
                      _equipment_value(anchors.get('vehicleLengthFt') or r.get('lengthFt'), 'FT')]
        last_equipment = _last_equipment(' '.join(str(v) for v in [*last_spec, description, r.get('uom')] if v))
        do = re.search(r'\bDO\s+([A-Z0-9][A-Z0-9/\-]{2,30})', description.upper())
        entries.append({
            'source': 'land' if land else 'journey', 'basis': basis,
            'label': 'Land ledger (Excel)' if land else ('Journey · quotation' if basis == 'QUOTED' else 'Journey · invoice'),
            'date': date, 'supplier': str(r.get('supplierFull') or r.get('supplier') or ''),
            'supplierShort': str(r.get('supplier') or ''),
            'fee': description[:220], 'feeText': fee_text, 'origin': str(r.get('origin') or ''), 'dest': str(r.get('dest') or ''),
            'equipment': equipment, 'qty': qty if qty and qty > 0 else None, 'uom': str(r.get('uom') or ''),
            'net': round(net, 2), 'ref': str(r.get('invoiceRef') or ''), 'project': str(r.get('shipment') or r.get('projectNo') or ''),
            'doRef': do.group(1) if do else '', 'status': str(r.get('status') or ''), 'trusted': bool(r.get('verificationId') or r.get('verifiedAt') or any(t in str(r.get('auditStatus') or '').upper() for t in ('FEE_LEVEL_VERIFIED','LINE_VERIFIED')) ) and not any(t in str(r.get('amountQuality') or '').upper()+' '+str(r.get('auditStatus') or '').upper()+' '+str(r.get('status') or '').upper() for t in ('UNVERIFIED','PENDING','REJECTED','ESTIMATED','MISSING','REVIEW REQUIRED','REVIEW_REQUIRED','CHECK SOURCE')), 'recorded': bool(r.get('invoiceRef')) and not any(t in (str(r.get('amountQuality') or '')+' '+str(r.get('auditStatus') or '')).upper() for t in ('MISSING','ESTIMATED','REJECTED','UNVERIFIED')), 'verifiedKey': (str(r.get('verificationId'))+':'+str(r.get('verificationLineId'))) if r.get('verificationId') and r.get('verificationLineId') else '', 'id': f"J{r.get('id')}"})
        if land:
            # 1D45: a row of the transport register is one trip; how many lorries it names, and the day it drove (its invoice dates are often day and month turned round)
            src = r.get('excelSource') if isinstance(r.get('excelSource'), dict) else {}
            entries[-1].update(lorries=len(re.findall(r'[A-Z]{1,4}\s?\d{1,4}\s?[A-Z]?(?![A-Z0-9])', str(src.get('lorry_no') or r.get('lorryNo') or '').upper())),
                               tripDate=_iso(r.get('deliveryDate')) or _iso(r.get('serviceDate')), lorryType=str(src.get('lorry_type') or ''))
        entries[-1].update(
            invoiceDate=_valid_invoice_date(r.get('invoiceDate')), lastEquipment=last_equipment,
            evidence=_history_evidence(r),
            excludedForLastPrice=bool(r.get('excludeOperationalCost') or r.get('statutoryNotOperational') or
                re.search(r'\b(?:PENDING|REJECTED|UNVERIFIED|REVIEW[_ ]REQUIRED)\b',
                          (str(r.get('auditStatus') or '') + ' ' + str(r.get('status') or '')).upper())))
    for doc in quotations or ():
        if not isinstance(doc, dict):
            continue
        meta = doc.get('meta') or {}
        decision = str((doc.get('managementDecision') or {}).get('status') or doc.get('status') or '')
        selected = doc.get('selectedSupplierId')
        date = _iso(meta.get('date')) or _iso(doc.get('quoteDate')) or _iso(job_numbers.my_day(doc.get('updatedAt'))) or _iso(job_numbers.my_day(doc.get('createdAt')))
        suppliers = {s.get('id'): s for s in doc.get('suppliers') or [] if isinstance(s, dict)}
        bids_of = lambda row: [b for b in (row.get('bids') or {}).values() if isinstance(b, dict)]
        the_box = only_box(t for section in doc.get('sections') or [] for row in section.get('rows') or [] for t in
                           [f"{row.get('name') or ''} {row.get('container') or ''}", *(b.get('uom') for b in bids_of(row)), *(f"{p['description']} {p['uom']}" for b in bids_of(row) for p in whole_parts.of(b))])
        for section in doc.get('sections') or []:
            for row in section.get('rows') or []:
                name = str(row.get('name') or '').strip()
                if not name:
                    continue
                spec = ' '.join(str(row.get(k) or '') for k in ('tonnage', 'lengthFt', 'container', 'equipment', 'vehicleType'))
                for sid, bid in (row.get('bids') or {}).items():
                    priced = _quote_bid_price(bid)
                    if not priced:
                        continue
                    unit, net, qty = priced
                    supplier = suppliers.get(sid) or {}
                    parts = [(p['description'], p['rate'], p['amount'], p['qty'], p['uom'], f'~{n}') for n, p in enumerate(whole_parts.of(bid), 1)]      # 1D30: the fees of a whole quotation, not "Port & handling"
                    for fee, unit, net, qty, uom, part in parts or [(name, unit, net, qty, str(bid.get('uom') or ''), '')]:
                      entries.append({
                        'source': 'quotation', 'basis': 'QUOTED',
                        'label': 'Job ' + str(job_numbers.display(doc.get('quotationNumber')) or '') + (' · selected' if selected == sid and decision == 'Finalized' else ''),
                        'date': date, 'supplier': str(supplier.get('name') or ''), 'supplierShort': '',
                        'fee': fee[:220], 'feeText': fee, 'origin': str(meta.get('origin') or ''), 'dest': str(meta.get('destination') or ''),
                        'equipment': _for_box(equipment_set(fee + ' ' + spec + ' ' + uom), uom, the_box),
                        'qty': qty, 'uom': uom, 'net': net, 'unitRate': unit,
                        'ref': str(doc.get('quotationNumber') or ''), 'project': str(meta.get('project') or ''),
                        'doRef': '', 'status': decision, 'trusted': decision.upper() in ('FINALIZED','APPROVED') and selected==sid, 'id': f"Q{doc.get('id')}:{row.get('id')}{part}:{sid}",
                        'quoteId': _paper_of(bid)})
    entries += _record_entries(records)
    posted_keys={entry['verifiedKey'] for entry in entries if entry.get('verifiedKey')}
    for rec in reviews or ():
        if not isinstance(rec, dict) or (exclude_review and rec.get('id') == exclude_review):
            continue
        stage = str(rec.get('workflowStage') or 'USER_REVIEW')
        for line in rec.get('lines') or []:
            if line.get('postedId') or str(rec.get('id'))+':'+str(line.get('id')) in posted_keys:
                continue
            net = _num(line.get('netRM'))
            if net is None or net <= 0:
                continue
            description = str(line.get('description') or '')
            qty = _num(line.get('quantity'))
            ai = (line.get('aiInterpretation') or {}).get('equipment') or {}
            spec = ' '.join(str(x) for k in ('tonnage', 'lengthFt', 'containers') for x in (ai.get(k) or []))
            entries.append({
                'source': 'review', 'basis': 'ACTUAL',
                'label': 'Verified invoice' if line.get('status') == 'VerifiedQuotation' else 'Invoice in review (not approved)',
                'date': _iso(rec.get('invoiceDate')) or _iso(job_numbers.my_day(rec.get('createdAt'))),
                'supplier': str(rec.get('supplier') or ''), 'supplierShort': '',
                'fee': description[:220], 'feeText': description,
                'origin': str(line.get('origin') or rec.get('origin') or ''), 'dest': str(line.get('dest') or rec.get('dest') or ''),
                'equipment': equipment_set(description + ' ' + spec + ' ' + str(line.get('uom') or '')),
                'qty': qty if qty and qty > 0 else None, 'uom': str(line.get('uom') or ''), 'net': round(net, 2),
                'ref': str(rec.get('invoiceRef') or ''), 'project': str(rec.get('quotationNumber') or ''),
                'doRef': str(line.get('deliveryOrderRefs') or ''), 'status': stage, 'trusted': line.get('status')=='VerifiedQuotation' and bool(line.get('amountVerified')) and bool(line.get('routeVerified')) and bool(line.get('classificationVerified')), 'verifiedKey': str(rec.get('id'))+':'+str(line.get('id')) if rec.get('id') and line.get('id') else '', 'id': f"R{rec.get('id')}:{line.get('id')}"})
            entries[-1].update(
                invoiceDate=_valid_invoice_date(rec.get('invoiceDate')),
                lastEquipment=_last_equipment(' '.join(str(v) for v in (
                    description, _equipment_value(line.get('tonnage'), 'T'), _equipment_value(line.get('lengthFt'), 'FT'),
                    line.get('container'), line.get('uom')) if v)),
                evidence=_history_evidence({'sourceDocument': rec.get('sourceFile'), 'pdfDocumentId': rec.get('pdfDocumentId'),
                                            'sourcePages': line.get('page')}),
                excludedForLastPrice=str(rec.get('currency') or rec.get('currencyCode') or 'MYR').upper() not in ('RM', 'MYR'))
    for e in entries:
        if 'unitRate' not in e:
            e['unitRate'] = round(e['net'] / e['qty'], 4) if e.get('qty') else None
    return entries


def _paper_of(bid):
    """1D45: the quotation of Quote Data a price of a job was taken from ('' when it was typed)"""
    q = bid.get('quote') if isinstance(bid, dict) else None
    return str(q.get('id') or '') if isinstance(q, dict) and q.get('src') == 'qr' else ''


def _record_entries(records):
    """1D45: every price of the quotations kept in Quote Data, in ringgit, dated by the quotation: a price quoted for this route is known also when no job took it."""
    import quote_loads
    out = []
    for r in records or ():
        if not isinstance(r, dict) or r.get('withdrawn') or not r.get('id'):
            continue
        date = _iso(r.get('quoteDate')) or _iso(job_numbers.my_day(r.get('createdAt')))
        the_box = only_box(f"{ln.get('section') or ''} {ln.get('type') or ''} {ln.get('uom') or ''}" for ln in r.get('lines') or [] if isinstance(ln, dict))
        for i, ln in enumerate(r.get('lines') or []):
            if not isinstance(ln, dict) or str(ln.get('uom') or '').strip() == '%' or ln.get('cond') == 'incl':
                continue
            rate, currency = _num(ln.get('rate')), str(ln.get('currency') or 'MYR').upper()
            fx = 1.0 if currency in ('MYR', 'RM', '') else _num(ln.get('fx')) or 0.0
            name = str(ln.get('type') or '').strip()
            if not name or not rate or rate <= 0 or not fx or fx <= 0:              # USD without its rate: no price in ringgit
                continue
            uom = str(ln.get('uom') or '')
            # a haulier's list with prices for several places: each price is for its own trip; the size of a lorry or a container can stand in the heading above the fee
            o, d = str(r.get('origin') or ''), str(r.get('destination') or '')
            away = quote_loads.away_of(ln) if r.get('mode') == 'Land' else None
            to = away['to'] if away and away['to'] and place_same.place(away['to'], d)[0] < 3 else ''
            start = away['from'] if away and away['from'] and place_same.place(away['from'], o)[0] < 3 else ''
            if to or start:
                name, o, d = away['name'], start or o, to or d
            size = equipment_set(name + ' ' + uom) or equipment_set(f"{ln.get('load') or ''} {ln.get('section') or ''}")
            out.append({'source': 'record', 'basis': 'QUOTED', 'label': 'Quote Data', 'date': date, 'supplier': str(r.get('supplier') or ''), 'supplierShort': '',
                        'fee': name[:220], 'feeText': name, 'origin': o, 'dest': d, 'equipment': _for_box(size, uom, the_box),
                        'qty': 1.0, 'uom': uom, 'net': round(rate * fx, 2), 'unitRate': round(rate * fx, 4), 'ref': str(r.get('recordNo') or ''), 'project': str(r.get('project') or ''),
                        'doRef': '', 'status': '', 'trusted': False, 'id': f"D{r['id']}:{i}", 'quoteId': str(r['id']), 'quoteRef': str(r.get('quoteRef') or '')})
    return out


def _dedupe(rows):
    """One charge recorded in several places (ledger + review, two Excel sheets) counts once."""
    seen = {}
    rank = {'review': 0, 'journey': 1, 'land': 2, 'quotation': 3, 'record': 3}
    for e in rows:
        ref = re.sub(r'[^A-Z0-9]', '', (e.get('ref') or e.get('doRef') or '').upper())
        if e.get('verifiedKey'):
            key = ('verified',e['verifiedKey'])
        elif e['source'] in ('quotation', 'record'):
            key = (e['id'],)
        else:
            key = (ref or e['id'], round(e['net'], 2), e.get('date') or '', str(e.get('supplier') or '').upper(), str(e.get('origin') or '').upper(), str(e.get('dest') or '').upper(), e.get('qty'), strict_uom(e.get('uom')),
                   e['doRef'].upper() if e['source'] == 'land' else ' '.join(fee_words(e['feeText'])))
        current = seen.get(key)
        if current is None or rank[e['source']] < rank[current['source']]:
            seen[key] = e
    return list(seen.values())


# ───────────────────────── search ─────────────────────────

LOCKABLE = ('route', 'equipment', 'uom', 'supplier', 'period')


def _percentile(values, q):
    if not values:
        return None
    values = sorted(values)
    if len(values) == 1:
        return values[0]
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def _stats(rows):
    values = [r['unitRate'] for r in rows if isinstance(r.get('unitRate'), (int, float)) and r['unitRate'] > 0]
    if not values:
        return {'n': 0}
    rows = [r for r in rows if isinstance(r.get('unitRate'), (int,float)) and r['unitRate']>0]
    dated = sorted([r for r in rows if r.get('date')], key=lambda r: (r['date'], str(r.get('ref') or ''), str(r.get('id') or '')), reverse=True)
    latest = dated[0] if dated else rows[0]
    same_day = sorted({round(r['unitRate'], 2) for r in dated if r.get('date') == latest.get('date')}) if dated else []
    return {'n': len(values), 'min': round(min(values), 2), 'max': round(max(values), 2),
            'mean': round(statistics.fmean(values), 2), 'median': round(statistics.median(values), 2),
            'p25': round(_percentile(values, .25), 2), 'p75': round(_percentile(values, .75), 2),
            'latest': {'unitRate': round(latest['unitRate'], 2), 'date': latest.get('date'), 'supplier': latest.get('supplier'),
                       'ref': latest.get('ref'), 'basis': latest.get('basis'), 'sameDayRates': same_day if len(same_day) > 1 else []}}


def search(entries, *, fee, origin='', destination='', equipment='', supplier='', uom='', locks=('route', 'equipment', 'uom'),
           months=0, fee_mode='similar', current=None, sources=('journey', 'land', 'quotation', 'review'),
           reverse=False, today=None, limit=150, strict=False, trust='verified'):
    fee = str(fee or '').strip()
    if not fee_words(fee):
        return {'error': 'Type a fee name, e.g. "B/L fee", "THC 40HC" or "Transport 20T"'}
    locks = {x for x in (locks or ()) if x in LOCKABLE}
    want_equipment = equipment_set(equipment) or (equipment_set(fee) if 'equipment' in locks else set())
    want_uom = uom_class(uom)
    threshold = 0.62
    today = today or job_numbers.today()
    if isinstance(today, str):
        today = datetime.date.fromisoformat(today[:10])
    since = (today - datetime.timedelta(days=int(months) * 30.44)).isoformat() if months and int(months) > 0 else ''
    candidates = []
    for e in entries:
        if e['source'] not in sources or e.get('unitRate') is None:
            continue
        if strict:
            if not ((e.get('trusted') or (trust=='recorded' and e.get('recorded'))) and e.get('qty') and e.get('date') and e.get('ref') and e['basis']=='ACTUAL' and origin and destination and strict_uom(uom) and strict_uom(uom)==strict_uom(e.get('uom'))):continue
            if set(fee_words(fee))!=set(fee_words(e['feeText'])):continue
            if (equipment_set(equipment) or equipment_set(fee)) != e['equipment']:continue
            if _family(fee) in ('TRANSPORT','INLAND_TRANSPORT') and not (equipment_set(equipment) or equipment_set(fee)):continue
            if not strict_place(origin,e['origin']) or not strict_place(destination,e['dest']):continue
        score = fee_similarity(fee, e['feeText'])
        if score < 0.55:
            continue
        checks = {'fee': score >= threshold and (fee_mode != 'exact' or fee_exact(fee, e['feeText']))}
        o = place_score(str(origin or ''), e['origin']) if str(origin).strip() else 1.0
        d = place_score(str(destination or ''), e['dest']) if str(destination).strip() else 1.0
        if reverse and not (o >= 0.75 and d >= 0.75):
            ro = place_score(str(origin or ''), e['dest']) if str(origin).strip() else 1.0
            rd = place_score(str(destination or ''), e['origin']) if str(destination).strip() else 1.0
            if ro >= 0.75 and rd >= 0.75:
                o, d = ro, rd
        checks['route'] = o >= 0.75 and d >= 0.75
        record_uom = uom_class(e.get('uom'))
        checks['uom'] = (not want_uom) or (not record_uom) or record_uom == want_uom
        checks['equipment'] = (not want_equipment) or want_equipment <= e['equipment']
        checks['supplier'] = (not str(supplier).strip()) or supplier_name_matches(supplier, e['supplier']) or (
            bool(e.get('supplierShort')) and supplier_name_matches(supplier, e['supplierShort']))
        checks['period'] = (not since) or (bool(e.get('date')) and e['date'] >= since)
        candidates.append((e, score, checks, round(min(o, d), 2)))
    active = locks | {'fee'}
    passing = [c for c in candidates if all(c[2][k] for k in active)]
    deduped = _dedupe([dict(c[0], feeScore=c[1], routeScore=c[3], matched=c[2]) for c in passing])
    deduped.sort(key=lambda e: (e.get('date') or '', e['feeScore']), reverse=True)
    # What would releasing each lock add? Helps the user widen a search that is too narrow.
    unlock = {}
    for key in sorted(active - {'fee'}):
        rest = active - {key}
        more = _dedupe([c[0] for c in candidates if all(c[2][k] for k in rest)])
        unlock[key] = max(0, len(more) - len(deduped))
    if fee_mode == 'exact':
        loose = [c for c in candidates if c[1] >= threshold and all(c[2][k] for k in active - {'fee'})]
        unlock['feeSimilar'] = max(0, len(_dedupe([c[0] for c in loose])) - len(deduped))
    contexts = {(e['basis'],strict_uom(e.get('uom')),str(e['origin']).upper(),str(e['dest']).upper(),tuple(sorted(e['equipment'])),tuple(sorted(fee_words(e['feeText'])))) for e in deduped}
    stats = _stats(deduped) if strict or (len(contexts)==1 and all(strict_uom(e.get('uom')) and e.get('trusted') for e in deduped)) else {'n':0}
    by_basis = {b: _stats([e for e in deduped if e['basis'] == b]) if stats.get('n') else {'n':0} for b in ('ACTUAL', 'QUOTED')}
    comparison = None
    cur = _num(current)
    if cur is not None and cur > 0 and stats.get('n'):
        values = sorted(e['unitRate'] for e in deduped if e.get('unitRate') is not None and e['unitRate'] > 0)
        below = sum(1 for v in values if v < cur - 0.005)
        comparison = {'value': round(cur, 2), 'vsMedianPct': round((cur - stats['median']) / stats['median'] * 100, 1) if stats['median'] else None,
                      'vsLatestPct': round((cur - stats['latest']['unitRate']) / stats['latest']['unitRate'] * 100, 1) if stats['latest']['unitRate'] else None,
                      'percentile': round(below / len(values) * 100), 'abovePct': round(sum(1 for v in values if v > cur + 0.005) / len(values) * 100), 'aboveMax': cur > stats['max'] + 0.005, 'belowMin': cur < stats['min'] - 0.005}
    uoms = {}
    for e in deduped:
        u = (e.get('uom') or '—').upper()
        uoms[u] = uoms.get(u, 0) + 1
    results = []
    for e in deduped[:limit]:
        item = {k: e[k] for k in ('source', 'basis', 'label', 'date', 'supplier', 'fee', 'origin', 'dest', 'qty', 'uom', 'net',
                                  'unitRate', 'ref', 'project', 'doRef', 'status', 'feeScore', 'routeScore', 'matched')}
        item['equipment'] = equipment_label(e['equipment'])
        item['unitRate'] = round(e['unitRate'], 2) if e.get('unitRate') is not None else None
        item['id'] = str(e.get('id') or '')          # 1C71: where the price came from (Q<job>:…, R<invoice check>:…, J<record>) — the Analysis card opens it
        results.append(item)
    return {
        'criteria': {'fee': fee, 'feeFamily': _fee_family(fee) or 'GENERAL', 'feeWords': fee_words(fee), 'origin': origin,
                     'destination': destination, 'equipment': equipment_label(want_equipment), 'supplier': supplier,
                     'uom': uom, 'uomClass': want_uom, 'uomLabel': UOM_LABELS.get(want_uom, 'any billing unit'),
                     'locks': sorted(active), 'months': int(months or 0), 'feeMode': fee_mode, 'reverse': bool(reverse)},
        'count': len(deduped), 'results': results, 'stats': stats, 'byBasis': by_basis, 'unlock': unlock,
        'uoms': dict(sorted(uoms.items(), key=lambda kv: -kv[1])), 'comparison': comparison,
        'sources': {s: sum(1 for e in deduped if e['source'] == s) for s in ('journey', 'land', 'quotation', 'review')},
        'note': 'Past prices are shown as they were recorded. Check the route, the lorry and the unit before you compare.'}


# ── Ask AI: "price history" questions ─────────────────────────────────────────────
_HISTORY_TRIGGER = re.compile(
    r'(price\s*history|history\s*(?:price|cost|rate)|past\s*(?:price|cost|rate)s?|historical\s*(?:price|cost|rate)s?|'
    r'previous\s*(?:price|cost|rate)s?|last\s*(?:price|paid|quoted|time)|(?:how\s+much|what)\s+(?:did|do|have)\s+we\s+(?:usually\s+)?pa(?:y|id)|上次|上一次|最近一次|'
    r'usually\s+(?:pay|cost|charge)|normal\s+(?:price|rate)|typical\s+(?:price|rate)|median\s+(?:price|rate)|'
    r'历史价|以往|以前|之前的?价|过去的?价|平时.*价|通常.*价|harga\s+(?:lepas|dahulu|sejarah|sebelum|biasa))', re.I)
_ROUTE_PATTERNS = (
    re.compile(r'\bfrom\s+(.+?)\s+(?:to|->|→|ke)\s+(.+?)(?=\s+(?:for|with|using|by|in|on|and|price|cost|rate|history)\b|[?,.;]|$|\s+\d{1,3}\s*(?:t|ton|tonne|ft|hc|gp)\b)', re.I),
    re.compile(r'(?:从|由)\s*([A-Za-z][A-Za-z .,\'-]{1,40}?)\s*(?:到|去|至)\s*([A-Za-z][A-Za-z .,\'-]{1,40}?)(?=\s*(?:\d|的|[一-鿿]|[?,.;]|$))'),
    re.compile(r'([A-Za-z][A-Za-z .\'-]{1,40}?)\s*(?:到|去|至|→|->)\s*([A-Za-z][A-Za-z .\'-]{1,40}?)(?=\s*(?:\d|的|[一-鿿]|[?,.;]|$))'),
    re.compile(r'\b([A-Za-z][A-Za-z .\'-]{1,40}?)\s+(?:to|ke)\s+([A-Za-z][A-Za-z .\'-]{1,30}?)(?=\s+(?:for|with|\d{1,3}\s*(?:t|ton|ft|hc|gp)\b)|[?,.;|]|$)', re.I),
)
_FILLER = re.compile(r'\b(?:what|whats|what\'s|is|was|are|the|a|an|of|for|our|we|did|do|have|pay|paid|usually|price|prices|cost|costs|rate|rates|'
                     r'history|historical|past|previous|last|how|much|show|me|tell|give|check|normal|typical|median|with|using|by|in|on|and|lorry|truck)\b', re.I)



def _tight_place(text, side):
    """Shortest piece of `text` that still names the same place ("forwarding charges Port Klang" -> "Port Klang")."""
    words = str(text or '').split()
    full = place_keys(' '.join(words))[0]
    if not full:
        return str(text or '').strip(), ''
    best, extra = ' '.join(words), ''
    rng = range(len(words)) if side == 'origin' else range(len(words), 0, -1)
    for i in rng:
        piece = words[i:] if side == 'origin' else words[:i]
        if piece and place_keys(' '.join(piece))[0] == full:
            best = ' '.join(piece)
            extra = ' '.join(words[:i] if side == 'origin' else words[i:])
    return best, extra

def parse_question(question):
    """Returns {fee, origin, destination, equipment} for a price-history question, else None."""
    q = str(question or '').strip()
    if not q or not _HISTORY_TRIGGER.search(q):
        return None
    origin = destination = ''
    q = _HISTORY_TRIGGER.sub(' | ', q)          # a route can never span across the trigger words
    rest = q
    for pat in _ROUTE_PATTERNS:
        m = pat.search(q)
        if m and place_keys(m.group(1))[0] | place_keys(m.group(1))[2] and place_keys(m.group(2))[0] | place_keys(m.group(2))[2]:
            origin, extra1 = _tight_place(m.group(1).strip(' ,.'), 'origin')
            destination, extra2 = _tight_place(m.group(2).strip(' ,.'), 'destination')
            rest = q[:m.start()] + ' ' + extra1 + ' ' + extra2 + ' ' + q[m.end():]
            break
        if m and not origin:
            origin, destination = m.group(1).strip(' ,.'), m.group(2).strip(' ,.')
            rest = q[:m.start()] + ' ' + q[m.end():]
    equipment = ' '.join(sorted(equipment_set(q)))
    fee = rest.replace('|', ' ')
    fee = re.sub(r'[一-鿿？！，。、]+', ' ', fee)
    fee = re.sub(r'\b\d{1,3}\s*(?:t|ton|tons|tonne|ft|hc|gp|hq)\b|\b\d{2}\s*[\'’]\s*(?:hc|gp|ft)\b|\blow\s*loader\b|\bprime\s*mover\b', ' ', fee, flags=re.I)
    fee = re.sub(r'\b(?:from|to|ke)\b', ' ', fee, flags=re.I)
    fee = _FILLER.sub(' ', fee)
    fee = re.sub(r'[?!:;,]+', ' ', fee)
    fee = re.sub(r'\s+', ' ', fee).strip(' -.')
    if not fee and re.search(r'transport|lorry|truck|haulage|运输|运费|lori', q, re.I):
        fee = 'Transport'
    return {'fee': fee, 'origin': origin, 'destination': destination, 'equipment': equipment}


def answer_question(question, entries, today=None):
    """Ask AI answer for a price-history question (descriptive statistics only, never a forecast)."""
    p = parse_question(question)
    if p is None:
        return None
    base = {'intent': 'price_history', 'recordCount': 0, 'sources': [], 'chart': [], 'comparisonTable': [], 'warnings': [], 'keyFindings': [],
            'suggestions': ['B/L fee price history Subang to Port Klang', 'Past price transport Port Klang to Pahang 20T', 'THC 40HC price history']}
    if not p['fee']:
        base.update({'title': 'Which fee?', 'answer': 'Tell me the fee, for example “B/L fee price history from Subang to Port Klang 20T”.'})
        return base
    locks = [k for k, ok in (('route', p['origin'] and p['destination']), ('equipment', p['equipment'])) if ok]
    tried, result, relaxed = list(locks), None, []
    while True:
        result = search(entries, fee=p['fee'], origin=p['origin'], destination=p['destination'], equipment=p['equipment'],
                        locks=tuple(tried), reverse=True, today=today, limit=60)
        if result.get('count') or not tried:
            break
        relaxed.append(tried.pop())      # drop equipment first, then route
    if result.get('error'):
        base.update({'title': 'Price history', 'answer': result['error']})
        return base
    route = f"{p['origin']} → {p['destination']}" if p['origin'] and p['destination'] else 'any route'
    cond = ' · '.join(x for x in (route, p['equipment'] or '') if x)
    if not result['count']:
        base.update({'title': f"No past price · {p['fee']}", 'answer': f"No recorded price for “{p['fee']}” ({cond}), even after releasing the conditions. Nothing was estimated."})
        return base
    s = result['stats']
    if not s.get('n'):
        base.update({'title':'Historical references · '+p['fee'],'answer':f"Found {result['count']} related recorded fee lines, but they do not establish a verified comparable unit price. No median or price variance is asserted.",'recordCount':result['count'],'priceHistory':{'criteria':result['criteria'],'stats':s,'results':result['results'][:12],'relaxed':relaxed,'unlock':result.get('unlock')},'warnings':['Check original invoice, route, billing UOM, quantity and equipment before using a historical price.']})
        return base
    names = {'route': 'route', 'equipment': 'equipment'}
    note = (f" No exact match with the {' and '.join(names[x] for x in relaxed)}, so that condition was released." if relaxed else '')
    unit = result['criteria'].get('uomLabel') or ''
    latest = s.get('latest') or {}
    text = (f"{result['count']} past price{'s' if result['count'] > 1 else ''} for “{p['fee']}” ({cond}). "
            f"Median RM {s['median']:,.2f}{(' ' + unit) if unit and not unit.startswith('any') else ''}, usual range RM {s['p25']:,.2f} – {s['p75']:,.2f}, "
            f"lowest RM {s['min']:,.2f}, highest RM {s['max']:,.2f}. Latest: RM {latest.get('unitRate', 0):,.2f} on {latest.get('date') or 'an undated record'}"
            f"{' from ' + latest['supplier'] if latest.get('supplier') else ''}.{note}")
    rows = result['results'][:12]
    by_supplier = {}
    for r in result['results']:
        by_supplier.setdefault(r['supplier'] or 'Not recorded', []).append(r['unitRate'])
    table = [{'name': k, 'basis': 'HISTORY', 'count': len(v), 'priced': len(v), 'missing': 0, 'total': sorted(v)[len(v) // 2],
              'totalDisplay': f"median RM {sorted(v)[len(v) // 2]:,.2f}", 'comparable': False} for k, v in sorted(by_supplier.items(), key=lambda kv: -len(kv[1]))][:8]
    base.update({'title': f"Price history · {p['fee']}", 'answer': text, 'recordCount': result['count'], 'comparisonTable': table,
                 'comparisonDimension': 'supplier',
                 'keyFindings': [f"{r['date'] or 'undated'} · {r['supplier'] or '—'} · {r['fee']} · {r['origin'] or '?'} → {r['dest'] or '?'} · RM {r['unitRate']:,.2f}{(' / ' + r['uom']) if r.get('uom') else ''} ({r['label']})" for r in rows[:5]],
                 'priceHistory': {'criteria': result['criteria'], 'stats': s, 'results': rows, 'relaxed': relaxed, 'unlock': result.get('unlock')},
                 'warnings': ['Past prices are descriptive: scope, volume and dates differ. Use them to question a price, not to approve it.']})
    return base
