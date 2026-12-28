"""1C53 · Service codes the way the BoilerMech journey is laid out (web/verification_codes.js), after the scan.

The scanner and service_classifier give every fee a first code from its own words. Many fees can only be placed with
the rest of the invoice in view: a THC is the departure one on an export and the arrival one on an import; haulage is
"factory → departure port" on a sea shipment but "factory → customer" on a lorry-only delivery; a fuel surcharge on a
trucking bill is the trucker's, not the shipping line's. This pass looks at the whole invoice once:

  * the direction — export, import, domestic sea or a delivery by road — from the printed route (POL / POD, FINAL
    DESTINATION, FROM … TO …) and the fees themselves (D/O, ocean freight, airport fees …);
  * where the destination part of the invoice starts — the first fee that says DESTINATION / IMPORT / ARRIVAL / D/O,
    or, when the page has a "DESTINATION CHARGES" heading, the first fee that comes back a second time (THC, documents,
    forwarding … are listed once for each end);
  * the exact type, also from the words as scanned ("EDIFSE", "OEPOTGATECHARGES", "LEMBAGAPELABUHAN", "MRPORT FEE"):
    seal, depot gate and port admin (04D / 06D), DG and surveys (04E), OOG surcharge (05B), duty (06E), airport handling
    at destination (06G), crane onto a lorry at the factory (01B) or onto the ship (04F), FOB packages (04G), all-in
    port-to-port packages (05D), bundled warehouse + transport (03E), delivery with a lorry crane (07E) …

A code is only changed when the rule is clear; every change says why ("reason") and keeps the first code
("codeBefore"), and a person can still change it. Codes a person set are never touched (fee['confirmed'])."""
import json
import re
from pathlib import Path


def _names():
    """The journey's service names, from the one list the pages use (web/verification_codes.js)."""
    try:
        text = (Path(__file__).resolve().parent.parent / 'web' / 'verification_codes.js').read_text(encoding='utf-8')
        return json.loads(text[text.index('{'):text.rindex('}') + 1])
    except (OSError, ValueError):
        return {}


NAMES = _names()

ORIGIN_TO_DEST = {'04A': '06A', '04B': '06B', '04C': '06C', '04D': '06D', '04E': '06D', '03B': '07G', '04F': '08A'}
DEST_TO_ORIGIN = {'06A': '04A', '06B': '04B', '06C': '04C', '06D': '04D'}

BM = r'B\W?[O0QA]\W?[I1LT]?\W?[L1I]{1,2}\W?[E3]\W?R\W?[MN]\W?[E3]\W?[CG]\W?H'   # BoilerMech as scanned
MY = re.compile(r'\b(?:MALAYSIA|PORT\s*K[EI]?LANG|KLANG|WESTPORTS?|NORTHPORT|PASIR\s+GUDANG|TANJUNG\s+PELEPAS|PTP|PENANG|BUTTERWORTH|'
                r'KUANTAN|KEMAMAN|BINTULU|KUCHING|MIRI|SIBU|TAWAU|SANDAKAN|KOTA\s+KINABALU|LAHAD\s+DATU|LABUAN|SEMPORNA|'
                r'JOHOR|SELANGOR|SUBANG|SHAH\s+ALAM|KUALA\s+LUMPUR|KLIA|SEPANG|SABAH|SARAWAK|PERAK|PAHANG|KEDAH|MELAKA|'
                r'NEGERI\s+SEMBILAN|TERENGGANU|KELANTAN|PERLIS|RAWANG|NILAI|KLUANG|' + BM + r')', re.I)
DEST_WORDS = re.compile(r'(?:\bDESTINATION\b|\bDESTIN\w*|\bDEST\b\.?|\bIMPORT\b|\bARRIVAL\b|\bD\s*/\s*O\b(?!\s*(?:NO\b|NUMBER|#|:))|'
                        r'\bDELIVERY\s+ORDER\b(?!\s*(?:NO\b|NUMBER|#|:))|\bDIO\s+(?:FEE|CHARGES?)\b)', re.I)
TRANSPORT = re.compile(r'(?:\bTRAN\w{0,2}S?\w{0,2}PO\w*|\w*ORTATION\b|\bHAULAGE\b|\bHAULIER\b|\bTRUCK\w*|\bLORRY\b|\bLOW\s*BED\b|'
                       r'\bLOWBED\b|\bLOW\s+LOADER\b|\bPRIME\s+MOVER\b|\bTRAILER\b|\bDOUBLE\s+AXLE\b|\bDELIVERY\b(?!\s+ORDER)|'
                       r'\bLAND\s+TRANSPORT\b)', re.I)
SEA = re.compile(r'\b(?:OCEAN|OGEAN|SEA|VESSEL|BILL\s+OF\s+LADING|B\s*/\s*L|BL\s+FEE|THC|TERMINAL\s+HANDLING|FREIGHT|PORT\s+CHARGES?|'
                 r'SEAL|DEPOT|GATE|EDI|SMK|VGM|TELEX|LCL|FCL|JETTY|WHARF|LSS|BAF|BUNKER|LOW\s+SULPHUR)\b', re.I)
AIR = re.compile(r'\b(?:AIR\s*FREIGHT|AIRPORT|MRPORT|AWB|MAWB|HAWB|KLIA|FCZ|FOZ|\(AIR\)|AIR\s+CARGO|BREAK\s*BULK)\b', re.I)
PORT_END = re.compile(r'\b(?:TO|INTO|UNTIL)\s+(?:THE\s+)?(?:PORT|WESTPORTS?|NORTHPORT|JETTY|WHARF|TERMINAL)\b|\bTO\s+PORT\s*K[EI]?LANG\b|'
                      r'\bDIRECT\s+LOADING\b|\bCONTAINER\s+HAULAGE\b|\bHAULAGE\b|\bLOW\s*BED|\bLOWBED\b|\bLOW\s+LOADER\b|\bFOR\s+LOADING\b|'
                      r'\bON\s+\d+\b|\bON\s+\d{2}\s*[\'’]?\s*(?:GP|HC|FT|HQ)\b|\b\d+\s*WAY\b', re.I)
HEADING = re.compile(r'\b(?:[DO0]?ESTINATION|DESTIN\w+|IMPORT|ARRIVAL)\s+(?:LOCAL\s+)?CHARGES?\b|\bCHARGES?\s+(?:AT|@)\s+DESTINATION\b', re.I)

# the kind of charge, to see where a fee comes back a second time (one list for each end of the trip)
KINDS = (('THC', r'TERMINAL\s*HANDLING|\bTHC\b'), ('DOC', r'DOCUM'), ('FWD', r'FORWARD'), ('EDI', r'\bE[DO0][I1!L](?!\w)|\bEDI\w*'),
         ('SMK', r'\bSMK\b'), ('PORT', r'PORT\s*CHARGES|CHANNEL|JETTY'), ('CUSTOM', r'CUSTOM|EXAMINATION'),
         ('HAUL', r'HAULAGE'), ('BL', r'LADING|\bB\s*/\s*L\b|BL\s+FEE'))


def _desc(f):
    import service_classifier
    return re.sub(r'\s+', ' ', service_classifier.malay(f.get('description') or f.get('rawText') or '')).upper()


def _core(t):
    """The fee words without the scan's row marks in front ('I 12. DEPOT…', 'H 21 HAULAGE…', 'T 9 TRANSPORT…')."""
    t = re.sub(r'^[^A-Z0-9]*(?:[A-Z]{1,2}[^A-Z0-9]+(?=\d))?(?:\d{1,3}\b[^A-Z0-9]*)?', '', t)
    return t.strip()


def _kind(t):
    for name, rx in KINDS:
        if re.search(rx, t):
            return name
    return ''


def direction(doc):
    """'export' / 'import' / 'domestic' (sea or air inside Malaysia) / 'road' (a delivery by lorry only) / ''."""
    o, d = str(doc.get('origin') or ''), str(doc.get('dest') or '')
    fees = ' | '.join(_desc(f) for f in doc.get('fees') or [])
    ctx = ' | '.join(str(x) for x in (doc.get('_ctx') or []) + list(doc.get('printedRefs') or []))
    sea_or_air = bool(SEA.search(fees) or AIR.search(fees))
    if o and d:
        om, dm = _malaysian(o), _malaysian(d)
        if om and not dm:
            return 'export'
        if dm and not om:
            return 'import'
        if om and dm:
            return 'domestic' if sea_or_air else 'road'
    if re.search(r'\bIMPORT\b|\bD\s*/\s*O\s+(?:FEE|CHARGES?)\b|\bDELIVERY\s+ORDER\b', fees + ' ' + ctx) and not re.search(r'\bEXPORT\b', ctx):
        return 'import'
    if not sea_or_air and TRANSPORT.search(fees):
        return 'road'
    if re.search(r'\bEXPORT\b', fees + ' ' + ctx):
        return 'export'
    if d and _malaysian(d) and not o:
        return 'domestic' if sea_or_air else 'road'
    return ''


def _malaysian(place):
    if MY.search(place):
        return True
    try:
        from scan_keywords import in_malaysia
        return in_malaysia(place)
    except Exception:   # noqa: BLE001
        return False


def _set(f, code, why):
    if not code or f.get('code') == code:
        return False
    f.setdefault('codeBefore', f.get('code') or '')
    f['code'], f['stage'] = code, code[:2]
    f['reason'] = why
    f['codeRefined'] = True
    return True


def _rule(t, side, dg):
    """(code, why) for one fee from its own words, or (None, '') when the first code stands."""
    dest = side == 'dest'
    o = lambda a, b: b if dest else a   # noqa: E731
    if re.search(r'\bDUTY\b|\bDUTIES\b|\bIMPORT\s+TAX\b|\bDUTY\s*&\s*TAX\b|\bSALES\s+TAX\s+ON\s+IMPORT', t):
        return '06E', 'import duty / taxes at the destination'
    if re.search(r'\bDESTINATION\s+LOCAL\s+CHARGES?\b|\bLOCAL\s+CHARGES?\s+(?:AT\s+)?DESTINATION\b', t):
        return '06F', 'destination local charges (bundled)'
    if re.search(r'\bWAREHOUSE\s*(?:AND|&)\s*TRANSPORT', t) or re.search(r'\bTRANSPORT\w*\s*(?:AND|&)\s*WAREHOUSE', t):
        return '03E', 'warehouse and transport charged together'
    if re.search(r'\bLORRY\s+CRANE\b.*\bDELIVER|\bDELIVER\w*\b.*\bLORRY\s+CRANE\b|\bCRANE\b.*\bFOR\s+DELIVERY\b', t):
        return '07E', 'delivery with the lorry crane unloading on site'
    if re.search(r'\bTRANSPORT\w*\s*\(\s*SEA\s*\)|\bSEA\s+(?:TRANSPORT\w*|FREIGHT)\b', t):
        return '05A', 'freight by sea'
    if re.search(r'\bALL[\s-]*IN\b', t) and re.search(r'\bEX\.?\s|\bPORT\b|\bJETTY\b|\bDOOR\s+TO\s+(?:DOOR|PORT)\b', t):
        return '05D', 'all-in port-to-port package'
    if re.search(r'\bFOB\b', t) and re.search(r'\bPORT\b|\bINCLUD|\bPACKAGE\b', t):
        return '04G', 'FOB package at the departure port'
    if re.search(r'\bOOG\b|\bOUT\s+OF\s+GAUGE\b|\bOVER\s*SIZE', t) and re.search(r'\bSURCHARGE', t):
        return '05B', 'out-of-gauge surcharge on the freight'
    if re.search(r'^\W*[LI1]\s?S\s?S\b|\bLOW\s*SULPHUR|\bBUNKER\b|\bB\.?A\.?F\b|\bEBS\b|\bGRI\b|\bGENERAL\s+RATE', t):
        return '05B', 'bunker / low-sulphur surcharge on the freight'
    if re.search(r'\bSURVEY', t) or (re.search(r'\bDG\b|\bDANGEROUS\b|\bHAZARD|\bIMO\b', t) and re.search(r'\bSURCHARGE|\bFEE|\bPERMIT|\bDECLARATION|\bCHARGE', t)):
        return o('04E', '06D'), 'dangerous goods / survey'
    if re.search(r'\bLEMBAGA\s*PELABUHAN|\bPORT\s+AUTHORITY\b|\bLPK\b', t):
        return (o('04E', '06D'), 'port authority charge on a DG shipment') if dg else (o('04D', '06D'), 'port authority / admin charge')
    if re.search(r'\bSEAL\b', t):
        return o('04D', '06D'), 'container seal'
    if re.search(r'[DO0]EPOT\s*GATE|\bGATE\s*(?:CHARGES?|FEES?|PASS|IN\b|OUT\b)|\bSOLAS\b', t):
        return o('04D', '06D'), 'depot / gate charge'
    if re.search(r'\bCMC\b|\bCONTAINER\s+MAINTENANCE\b|\bAGENCY\s+RECOVERY\b|\bPORT\s+ADMIN', t):
        return o('04D', '06D'), 'container maintenance / port admin recovery'
    # 1D28: the fee says itself that it is at the site: stage 08, whatever the side of the invoice
    if re.search(r'\bCRAN(?:E|AGE)\b|\bLIFTING\b|\bRIGGING\b|\b(?:UN|OFF)[\s-]?LOADING\b|\bFORK\s?LIFT\b|\bPOSITIONING\b', t) and \
            re.search(r'\b(?:AT|ON)[\s-]*(?:THE\s+)?(?:(?:JOB|PROJECT|CUSTOMER\W?S?|CLIENT\W?S?)\s*)?SITE\b', t):
        return '08A', 'crane / unloading at the site'
    if re.search(r'\b(?:MARINE|CARGO|TRANSIT)\b[A-Z\s/&-]*\bINSURANCE\b', t):
        return '05C', 'marine cargo insurance'
    if re.search(r'\bCRANE\b|\bLIFTING\b|\bRIGGING\b|\bCRANAGE\b', t):
        if re.search(r'\bLOW\s*BED|\bLOWBED\b|\bLOW\s+LOADER\b|\bLORRY\b|\bTRUCK\b|\bTRAILER\b|\bFACTORY\b', t) and not re.search(r'\bVESSEL\b|\bSHIP\b', t):
            return '01B', 'crane loading onto the lorry at the factory'
        if re.search(r'\bVESSEL\b|\bSHIP\b|\b(?:20|40)\s*[\'’′]?\s*FR\b|\bFLAT\s*RACK\b|\bPORT\b|\bWHARF\b', t):
            return o('04F', '08A'), 'crane loading the cargo at the port'
    if re.search(r'\bDIRECT\s*LOADING\b|\bVESSEL\s+LOADING\b', t):
        return '04F', 'direct loading onto the vessel'
    if dest and re.search(r'\b(?:AIR|MR|AR|NR)PORT\b|\bF[CO0]Z\b|\bBREAK\s*BULK\b', t):
        return '06G', 'handling at the destination airport'
    if re.search(r'TERMINAL\s*HANDLING|\bTHC\b|\bPORT\s*CHARGES?|\bCHANNEL\s+MAINTENANCE|\bWHARFAGE\b|\bJETTY\s+CHARGES?', t) or \
            re.fullmatch(r'\W*HANDLING\s+CHARGES?\W*', t):
        return o('04B', '06B'), 'terminal / port charge'
    if re.search(r'EXAMINATION|EX\s?AMINATION|CUSTOMS?\s*(?:CLEARANCE|CLEARANGE|HANDLING|ATTENDANCE|EXAM)', t):
        return o('04C', '06C'), 'customs clearance / examination'
    if re.search(r'\bE[DO0][I1!L](?!\w)|\bEDI\w*|OF\s*LADING|\b(?:BI\w{0,6})?[LT]ADING\b|\bB\s*/\s*L\s+(?:FEE|CHARGES?)\b|\bBL\s+FEE\b|'
                 r'\bSMK\b|\bTELEX\b|\bVGM\b|\bMANIFEST\b|DOCUM', t) and not re.search(r'\bD\s*/\s*O\b|\bDELIVERY\s+ORDER\b', t):
        return o('04A', '06A'), 'shipping documents / EDI / B/L'
    return None, ''


def _dest_start(fees, doc):
    """Index of the first destination fee, or None. A fee that says it is a destination charge starts that part; with a
    "DESTINATION CHARGES" heading on the page, so does the first charge printed a second time (not right after itself)."""
    marked = next((i for i, f in enumerate(fees) if DEST_WORDS.search(_core(_desc(f)))), None)
    # 1D30: on an import invoice "Import customs clearance" is one of the arrival fees, not the start of them: the fees before it are at
    # arrival too ("Ocean freight, THC, D/O fee, Import customs …") — unless the same fee stands on both sides of it
    if marked is not None and direction(doc) == 'import' and not re.search(r'\bORIGIN\b|\bEXPORT\b|\bEX[\s-]?WORKS\b|\bEXW\b', ' | '.join(_desc(f) for f in fees)):
        kinds = lambda L: {_kind(_core(_desc(f))) for f in L} - {None, ''}
        if not kinds(fees[:marked]) & kinds(fees[marked:]):
            marked = None
    heading = any(isinstance(c, (list, tuple)) and len(c) > 1 and c[1] == 'dest' for c in doc.get('sectionCuts') or []) or \
        any(HEADING.search(str(x)) for x in doc.get('_ctx') or [])
    again = None
    if heading:
        seen = {}
        for i, f in enumerate(fees):
            k = _kind(_core(_desc(f)))
            if k and k in seen and seen[k] < i - 1:
                again = i
                break
            if k:
                seen[k] = i
    found = [x for x in (marked, again) if x is not None]
    return min(found) if found else None


def _route(t):
    try:
        from invoice_scanner import route_from_text
        return route_from_text(re.sub(r'\s*[→]\s*', ' TO ', t))
    except Exception:   # noqa: BLE001
        return None


def refine_doc(doc):
    """Adjust the codes of one scanned invoice in place; returns the number of codes changed."""
    fees = [f for f in doc.get('fees') or [] if isinstance(f, dict)]
    if not fees:
        return 0
    way = direction(doc)
    ctx = ' | '.join(_desc(f) for f in fees) + ' | ' + ' | '.join(str(x).upper() for x in (doc.get('_ctx') or []) + list(doc.get('printedRefs') or []))
    air = bool(AIR.search(ctx))
    sea = bool(SEA.search(' | '.join(_desc(f) for f in fees)))
    dg = bool(re.search(r'\bDG\b|\bDANGEROUS\b|\bIMO\s+CLASS|\bUN\s?\d{4}\b', ctx)) or any(str(f.get('code') or '') == '04E' for f in fees)
    fumigation = sum('FUMIGAT' in _desc(f) for f in fees) >= 1 and sum(str(f.get('code') or '') == '03C' for f in fees) >= max(1, len(fees) // 2)
    road_fees = sum(1 for f in fees if TRANSPORT.search(_desc(f)) or _route(_desc(f)))
    trucking = road_fees >= max(1, len(fees) // 2) and not sea and not air
    ware_moves = bool(re.search(r'\bWAREHOUSE\b[^|]{0,60}\bT[OE0]\b[^|]{0,60}\bWAREHOUSE\b|\bT[OE0]\s+\w+\s+WAREHOUSE\b', ctx)) and \
        not re.search(r'\bTO\s+[A-Z ]{0,25}\b(?:JETTY|WHARF)\b', ctx)
    start = _dest_start(fees, doc)
    changed = 0
    for i, f in enumerate(fees):
        if f.get('confirmed') or f.get('codeLocked'):
            continue
        t = _core(_desc(f))
        code = str(f.get('code') or '')
        marked = bool(DEST_WORDS.search(t))
        dest = (i >= start or marked) if start is not None else (marked or way == 'import')
        if way == 'road' and TRANSPORT.search(t) and not marked:
            dest = False    # a lorry job has no arrival port: its trips are factory → customer
        side = 'dest' if dest and code[:2] != '05' else 'origin'
        new, why = _rule(t, side, dg)
        if not new and fumigation and code != '03C' and re.search(r'\bCALL[\s-]*OUT\b|\bADDITIONAL\b|\bTRANSPORT|\bCERTIFICATE\b|\bSURCHARGE\b|\bJOB\b', t):
            new, why = '03C', 'part of the fumigation job'
        if not new and re.search(r'\bFUEL\s+SURCHARGE\b|/\s*LIT(?:RE|ER)\b', t) and not re.search(r'\bBUNKER\b|\bMARINE\b|\bEMERGENCY\b|\bEFS\b|\bEBS\b', t):
            if trucking or way == 'road' or any(str(x.get('code') or '')[:2] in ('02', '07') for x in fees if x is not f) or '/LIT' in t.replace(' ', ''):
                new, why = '02H', 'fuel surcharge on the trucking'
        # 1D11: the fee says itself where it goes: from the factory to the port is before the sea leg on any invoice
        if not new and TRANSPORT.search(t) and re.search(r'\b(?:FACTORY|WAREHOUSE|WORKS)\s+(?:TO|→|-)\s+(?:DEPARTURE\s+)?(?:PORT|JETTY|WHARF|WESTPORTS?|NORTHPORT)\b', t):
            new, why = '02D', 'factory / warehouse → departure port'
        route = None if new else _route(t)
        if not new and (TRANSPORT.search(t) or (route and not SEA.search(t) and not AIR.search(t))) and \
                (code[:2] in ('02', '04', '') or code == '07D') and not re.search(r'\bFREIGHT\b|\bCRANE\b', t):
            if side == 'dest':
                new, why = '07D', 'delivery from the arrival port / airport'
            elif re.search(r'\bDELIVERY\b', t) and (sea or air) and way != 'import' and not PORT_END.search(t):
                new, why = '07D', 'delivery at the destination (after the sea / air leg)'
            elif ware_moves and re.fullmatch(r'TRAN\w*\s+(?:BY\s+\S+\s+\S+\s+)?CHARGES?(?:\s+\d{1,3})?\W*', t):
                new, why = '02F', 'between the warehouses / depot (printed route)'
            elif way == 'road' or trucking:
                new, why = ('02D', 'factory → departure port or jetty') if PORT_END.search(t) and re.search(r'\bPORT\b|\bJETTY\b|\bWHARF\b', t) \
                    else ('02B', 'factory → customer / site by road')
            elif way in ('export', 'domestic') or PORT_END.search(t) or sea:
                new, why = '02D', 'factory / warehouse → departure port'
        if not new and side == 'dest' and code in ORIGIN_TO_DEST and code[:2] in ('04', '03'):
            new, why = ORIGIN_TO_DEST[code], 'destination charge (%s)' % (
                'printed as destination' if marked else 'import shipment' if start is None else 'listed with the destination charges')
        if not new and side == 'origin' and code in DEST_TO_ORIGIN and not marked and (start is not None or way in ('export', 'domestic')):
            new, why = DEST_TO_ORIGIN[code], 'departure charge (listed before the destination charges)'
        if not new and code and NAMES and code not in NAMES and code.startswith('07'):
            new, why = '07D', 'destination trucking'
        if new and _set(f, new, 'set from the whole invoice: ' + why):
            changed += 1
    changed += _land_ends(fees)
    for f in fees:                                       # 1D11: a fee that has its code now is no unknown fee any more
        if f.get('code') and f.get('warnings') and not re.search(r'like the other fees|no fee words', str(f.get('reason') or '')):
            f['warnings'] = [w for w in f['warnings'] if w != 'Unrecognized fee description']
    return changed


# 1C86 · a lorry trip's stage from its two ends, the way the Excel land register places its rows (land_analysis
# .suggest_service): into the factory is the return transport (02C), factory to factory 02E, to a port 02D, a printed
# return from the factory to a supplier / subcontractor 02A, every other trip a delivery to the customer / site (02B).
# A charge printed under a trip (pickup point, waiting) takes the stage of its trip.
FACTORY = re.compile(r'\b(?:BOILERM\w*|(?:KG\.?\s*|KAMPUNG\s+)?(?:BARU\s+)?SUBANG(?:\s+JAYA)?|TAMAN\s+PERINDUSTRIAN\s+SUBANG|FACTORY)\b', re.I)
LAND_NAMES = {'02A': 'Factory ↔ supplier / subcontractor transfers', '02B': 'Factory → inland customer / site delivery',
              '02C': 'Site → factory return transport', '02D': 'Factory / warehouse → departure port or jetty',
              '02E': 'Factory ↔ factory / domestic inland transport'}


def _land_ends(fees):
    n, trip = 0, None
    for f in fees:
        if f.get('tripDetails'):
            trip = f
        code = str(f.get('code') or '')
        if f.get('confirmed') or f.get('codeLocked') or code[:2] != '02' or code in ('02F', '02H'):
            continue
        if f.get('tripExtra') and trip is not None and trip.get('code', '')[:2] == '02':
            new, why = trip['code'], 'charge of the trip above it (%s)' % (trip.get('routeText') or '')
        elif f.get('tripDetails') and f.get('origin') and f.get('dest'):
            o, d = str(f['origin']), str(f['dest'])
            back = bool(f.get('returnTrip')) or bool(re.search(r'\bRETURN', str(f.get('deliveryOrderRefs') or ''), re.I))
            if FACTORY.search(d) and FACTORY.search(o):
                new, why = '02E', 'factory to factory'
            elif FACTORY.search(d):
                new, why = '02C', 'back to the factory' + (' (printed as a return)' if back else '')
            elif re.search(r'\b(?:PORT|JETTY|WHARF|TERMINAL|WESTPORTS?|NORTHPORT)\b', d, re.I) and not re.search(r'\bPELABUHAN\s+KLANG\b', o, re.I):
                new, why = '02D', 'to the departure port'
            elif FACTORY.search(o) and back:
                new, why = '02A', 'returned from the factory to the supplier / subcontractor'
            else:
                new, why = '02B', 'delivery to the customer / site'
        else:
            continue
        if _set(f, new, 'lorry trip: ' + why):
            f['service'] = LAND_NAMES.get(new, f.get('service'))
            n += 1
    return n


def refine(scan, service_names=None):
    """Every invoice of a scan result; service_names ({code: name}) refreshes the service text of changed fees."""
    names = {**NAMES, **(service_names or {})}
    n = 0
    for doc in scan.get('invoices') or []:
        try:
            n += refine_doc(doc)
        except Exception:   # noqa: BLE001 — never lose a scan over a code
            continue
        if names:
            for f in doc.get('fees') or []:
                if f.get('codeRefined') and f.get('code') in names:
                    f['service'] = names[f['code']]
    return n
