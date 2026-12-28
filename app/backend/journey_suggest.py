"""1D29 · The service each fee of an approved invoice is suggested to go to in Journey.

The scan gives every fee a first code from the paper alone. When the fees go to Journey much more is known: the job (an
Export, an Import, a lorry inside Malaysia), the fee of the job each line was matched to and the heading it stands under,
and how the same fee of the same supplier was filed before. The suggestion is made again with all of it:

  1. which end of the trip — said by the words ("Destination THC", "Import customs"), by the heading of the job's fee
     ("Destination charges"), by a place in the words ("THC Kuching"), by the paper's own heading (the scan saw it), else
     by the job: the port fees of an Export are at departure, those of an Import at arrival;
  2. what kind of fee it is → its service at that end;
  3. the same fee of the same supplier in Journey, filed the same way each time, wins over 2: a correction made once by
     the manager is the suggestion the next time.

Every suggestion says why, and "check" when it is a guess. Nothing is saved here: a person confirms, and a service that a
person confirmed already in the review is never changed."""
import collections
import re

import fee_codes
import fee_names
import service_classifier

DEST = re.compile(r'\bDESTINATION\b|\bDEST\b|\bIMPORT\b|\bARRIVAL\b|\bDISCHARG\w*|\bP\.?O\.?D\b|\bPORT\s+(?:TO|→|-)\s+(?:SITE|DOOR|MILL|CUSTOMER|FACTORY)\b|'
                  r'\bD\s*/\s*O\s*(?:FEE|CHARGE)|\bDELIVERY\s+ORDER\b', re.I)
ORIGIN = re.compile(r'\bORIGIN\b|\bEXPORT\b|\bDEPARTURE\b|\bPORT\s+OF\s+LOADING\b|\bP\.?O\.?L\b|\bEX[\s-]?WORKS?\b|\bEXW\b|\bF\.?O\.?B\b|\b(?:FACTORY|WAREHOUSE)\s+(?:TO|→|-)\s+(?:THE\s+)?PORT\b|\b(?:TO|→)\s+(?:THE\s+)?PORT\b', re.I)
TRANS = re.compile(r'\bTRAN\w*PO\w*|\bHAULAGE\b|\bHAULIER\b|\bTRUCK\w*|\bLORRY\b|\bLOW\s*-?BED\b|\bLOW\s*LOADER\b|\bPRIME\s+MOVER\b|\bTRAILER\b|\bCARTAGE\b|\bDRAYAGE\b|'
                   r'\bFLAT\s*BED\b|\bDELIVERY\b(?!\s+ORDER)|\bDELIVER\b|\bPICK\s*-?\s*UP\b|\bCOLLECTION\b|\bEXTRA\s+(?:DROP|STOP|TRIP)\b|\b(?:DROP|STOP)\s*OFF\b|\bOVERNIGHT\b|\bTRIPS?\b', re.I)
ROAD_EXTRA = re.compile(r'\bTOLL\b|\bWAITING\b|\bESCORT\b|\bDEMOB\w*|\bMOB(?:ILI[SZ]ATION)?\b|\bJPJ\b|\bROAD\s+PERMIT\b|\bLAYOVER\b|\bSTANDBY\b', re.I)
SITE = re.compile(r'\b(?:AT|ON)[\s-]*(?:THE\s+)?(?:(?:JOB|PROJECT|CUSTOMER\W?S?|CLIENT\W?S?)\s*)?SITE\b|\bSITE\s+(?:CRANE|UNLOADING|WORK)', re.I)
LIFT = re.compile(r'\bCRAN(?:E|AGE)\b|\bLIFTING\b|\bRIGGING\b|\b(?:UN|OFF)[\s-]?LOADING\b|\bFORK\s?-?LIFT\b', re.I)
AIR = re.compile(r'\bAIR\s*-?FREIGHT\b|\bAWB\b|\bAIR\s*WAY\s*BILL\b|\bKLIA\b|\bAIRPORT\b', re.I)
# the kinds this pass places itself: (words, service at departure, service at arrival, in words)
KINDS = tuple((re.compile(rx, re.I), o, d, w) for rx, o, d, w in (
    (r'\bIMPORT\s+(?:DUTY|TAX)|\bDUT(?:Y|IES)\b|\bVAT\b|\bSALES\s+TAX\b', '06E', '06E', 'import duty or tax'),
    (r'^\W*(?:SST|GST|SERVICE\s+TAX)\b', '04I', '04I', 'service tax'),
    (r'\bINSURANCE\b', '05C', '05C', 'cargo insurance'),
    (r'\bFUMIGAT\w*|\bHEAT\s+TREAT\w*|\bISPM\b', '03C', '03C', 'fumigation'),
    (r'\bSWITCH\w*\b.*\bB\s*/?\s*L\b|\bA[MF]S\b|\bENS\b|\bACI\b|\bISF\b', '04A', '04A', 'export documents'),
    (r'\bK\s?-?\s?2\b', '04C', '04C', 'export customs form K2'),
    (r'\bK\s?-?\s?1\b', '06C', '06C', 'import customs form K1'),
    (r'\bCOC\b|\bCERTIFICATE\s+OF\s+CONFORMITY\b|\bBSC\b|\bCTN\b|\bPVOC\b|\bSONCAP\b', '04H', '06A', 'compliance certificate'),
    (r'\bDEMURRAGE\b|\bDETENTION\b|\bSTORAGE\b|\bWAREHOUS(?:E|ING)\s+(?:RENT\w*|CHARGES?|FEES?|STORAGE)\b', '03A', '03A', 'storage or detention'),
    (r'\bD\s*/\s*O\b\s*(?:FEE|CHARGES?)?\W*$|\bDELIVERY\s+ORDER\b|\bDO\s+FEE\b', '06A', '06A', 'delivery order'),
    (r'\bDE-?STUFF\w*|\bUN-?STUFF\w*|\bDEVANN?ING\b', '03B', '07G', 'unstuffing'),
    (r'\bSTUFFING\b|\bVANNING\b', '03B', '03B', 'stuffing'),
    (r'\bCONTAINER\s+(?:CLEAN|WASH)\w*|\bDEPOT\b|\bGATE\s*(?:IN|OUT|PASS|CHARGES?|FEES?)\b|\bSEAL\b', '04D', '06D', 'seal, depot or gate'),
    (r'\bMANIFEST\b|\bAMENDMENT\b|\bCONSIGNMENT\s+NOTE\b|\bCERTIFICATE\s+OF\s+ORIGIN\b|\bCOO\s+FEE\b|\bFORM\s+[DEA]\b|\bCOURIER\b|\bAWB\b|\bAIR\s*WAY\s*BILL\b', '04A', '06A', 'shipping documents'),
    (r'\bBARGE\s+(?:RAMP|LANDING|HANDLING)|\bJETTY\b|\bWHARF\w*|\bLOCAL\s+CHARGES?\b|\bLIFT\s*-?\s*(?:ON|OFF)\b|\bISPS\b|\bPORT\s+(?:DUES?|CHARGES?|HANDLING)\b|\bCFS\b|\bLCL\s+(?:CHARGES?|HANDLING)\b|\bTHC\b|\bTERMINAL\s+HANDLING\b|\bDTHC\b|\bOTHC\b', '04B', '06B', 'terminal or port charge'),
    (r'\bCUSTOMS?\b|\bK\s?-?\s?[1-9]\b|\bFORWARDING\b|\bDECLARATION\b|\bEXAMINATION\b|\bAGENCY\s+(?:FEES?|CHARGES?)\b|\bBROKERAGE\b', '04C', '06C', 'customs or forwarding'),
))
FUEL = re.compile(r'\b(?:FUEL|DIESEL)\s+(?:SURCHARGE|ADJUST\w*)|\bFSC\b', re.I)
SEAFUEL = re.compile(r'\bBUNKER\b|\bMARINE\b|\bLOW\s*SUL\w*|\bEMERGENCY\b|\bBAF\b|\bEBS\b|\bLSS\b|\bAIR\b', re.I)
_STOP = {'SDN', 'BHD', 'THE', 'PORT', 'JAYA', 'BARU', 'KOTA', 'KUALA', 'NEW', 'CITY', 'TOWN', 'EAST', 'WEST', 'NORTH', 'SOUTH', 'MALAYSIA', 'SARAWAK', 'SABAH', 'INDONESIA', 'CHINA', 'MILL', 'PALM', 'SITE', 'BOILERMECH'}


def _up(*parts):
    return re.sub(r'\s+', ' ', ' '.join(str(p or '') for p in parts)).strip().upper()


def _towns(place):
    """The words of a place that name it: "Kuching, Sarawak" → {KUCHING}."""
    return {w for w in re.findall(r'[A-Z]{4,}', _up(place)) if w not in _STOP}


def way_of(meta, words=''):
    """'export', 'import', 'domestic' (by sea or air inside Malaysia) or 'road', from the job."""
    d, o, t = str(meta.get('direction') or ''), str(meta.get('origin') or ''), str(meta.get('destination') or '')
    if d == 'Local':
        return 'road'
    if d == 'Import':
        return 'import'
    if o and t and fee_codes._malaysian(o) and fee_codes._malaysian(t):
        return 'domestic' if fee_codes.SEA.search(words) or AIR.search(words) or fee_codes.direction({'origin': o, 'dest': t}) == 'domestic' or _over_sea(o, t) else 'road'
    return 'export'


def _over_sea(o, t):
    import route_side
    a, b = route_side.side(o), route_side.side(t)
    return bool(a and b and a != b)


def side_of(words, section, meta, way, seen=''):
    """(side, where it comes from): 'dest' / 'origin'; the source is '' when it is only the usual side of such a job."""
    for text, src in ((words, 'its name'), (section, 'the heading in the job')):
        d, o = DEST.search(text), ORIGIN.search(text)
        if d and not o:
            return 'dest', src
        if o and not d:
            return 'origin', src
    if way != 'road' and not re.search(r'\s(?:TO|→)\s', words):
        there, here = _towns(meta.get('destination')), _towns(meta.get('origin'))
        w = set(re.findall(r'[A-Z]{4,}', words))
        if way == 'import':
            here, there = here, there | {'KLANG', 'NORTHPORT', 'WESTPORT', 'WESTPORTS'}
        else:
            here = here | {'KLANG', 'NORTHPORT', 'WESTPORT', 'WESTPORTS'}
        if w & (there - here):
            return 'dest', 'the place in its name'
        if w & (here - there):
            return 'origin', 'the place in its name'
    if seen in ('dest', 'origin'):
        return seen, 'the heading on the invoice'
    return ('dest' if way == 'import' else 'origin'), ''


def _trip(words, side, way, meta):
    """The service of a lorry fee, by where it goes."""
    if re.search(r'\bRETURN\b|\bEMPTY\b|\bBACKHAUL\b', words):
        return ('02C', 'the way back to the factory') if way == 'road' else (('02F', 'to the depot') if side != 'dest' else ('07D', 'lorry at the destination'))
    if re.search(r'\bLORRY\s*-?\s*CRANE\b|\bCRANE\s+LORRY\b|\bHIAB\b', words) and (way == 'road' or side == 'dest' or 'DELIVER' in words):
        return '07E', 'delivery with a lorry crane that unloads'
    if way == 'road':
        return ('02D', 'lorry to the port') if re.search(r'\b(?:TO|→)\s+(?:THE\s+)?(?:PORT|WESTPORTS?|NORTHPORT|JETTY|WHARF)\b(?!\s*KLANG\s+(?:SITE|MILL))', words) and not _towns(meta.get('destination')) & set(re.findall(r'[A-Z]{4,}', words)) \
            else ('02B', 'lorry to the customer or the site')
    m = re.search(r'^(.*?)\s(?:TO|→)\s(.*)$', words)
    if m:
        a, b = m.group(1), m.group(2)
        there, here = _towns(meta.get('destination')), _towns(meta.get('origin'))
        A, B = set(re.findall(r'[A-Z]{4,}', a)), set(re.findall(r'[A-Z]{4,}', b))
        if re.search(r'\bSITE\b|\bMILL\b|\bCUSTOMER\b|\bDOOR\b', b) or (B & there) or (A & there) or re.search(r'\bBOILER\s?MECH\b', b):
            return '07D', 'lorry to the site or the customer', 1
        if re.search(r'\bPORT\b|\bJETTY\b|\bWHARF\b|WESTPORT|NORTHPORT|\bKLANG\b', b) and way != 'import':
            return '02D', 'lorry to the departure port', 1
    return ('07D', 'lorry at the destination') if side == 'dest' else ('02D', 'lorry to the departure port')


def place(desc, section='', meta=None, first='', seen='', way=''):
    """{'code', 'why', 'check'} for one fee in its job. first: the code of the scan, kept when no rule here says better."""
    meta = meta or {}
    t = _up(service_classifier.spell(fee_names.standard(desc)))
    sec = _up(section)
    way = way or way_of(meta, t)
    side, src = side_of(t, sec, meta, way, seen)
    end = {'dest': 'at arrival', 'origin': 'at departure'}[side]
    by = f'{end} ({src} says so)' if src else f'{end} (an {"Import" if way == "import" else "Export"} job)'
    out = lambda c, w, check=False: {'code': c, 'why': w[:1].upper() + w[1:], 'check': bool(check), 'said': src}   # noqa: E731
    if re.search(r'\bSURVEY', t):
        return out('06D' if side == 'dest' else '04E', f'survey, {by}')
    if re.search(r'\(\s*SEA\s*\)|\bSEA\s+TRANSPORT', t):
        return out('05A', 'freight by sea')
    if re.search(r'\bALL[\s-]*IN\b', t) and re.search(r'\bPORT\b|\bEX\b', t):
        return out('05D', 'all-in package from port to port')
    if SITE.search(t) and LIFT.search(t):
        return {**out('08A', 'crane or unloading at the site'), 'sure': True}
    if FUEL.search(t) and not SEAFUEL.search(t):
        return out('02H', 'fuel of the lorry') if way == 'road' or TRANS.search(t) or re.search(r'HAUL|TRUCK|TRANSPORT|LORRY', sec) else out('05B', 'surcharge on the freight', True)
    if re.search(r'\bSTUFFING\b', t) and not re.search(r'\b(?:DE|UN)-?\s?STUFF', t):
        return out('03B', 'stuffing')
    if re.search(r'\bPACK(?:ING|AGING)\b|\bCRAT(?:E|ING)\b|\bWOODEN\b|\bLASHING\b|\bCHOK?C?KING\b|\bDUNNAGE\b|\bSHRINK\s*WRAP', t) and not re.search(r'\bPACKING\s+LIST\b', t):
        return out('01A', 'packing and securing')
    for rx, a, b, w in KINDS:
        if rx.search(t):
            c = b if side == 'dest' else a
            fixed = a == b
            return {**out(c, w if fixed else f'{w}, {by}', not fixed and way == 'road'), 'sure': fixed}
    if LIFT.search(t) and not TRANS.search(t):
        if re.search(r'\bFACTORY\b|\bBOILER\s?MECH\b', t):
            return out('08A', 'unloading at our factory') if way == 'import' else out('01B', 'loading at the factory')
        if re.search(r'\bPORT\b|\bVESSEL\b|\bSHIP\b|\bWHARF\b|\bJETTY\b', t):
            return out('08A' if side == 'dest' else '04F', f'crane at the port, {by}')
        if side == 'dest' or way == 'road':
            return out('08A', 'crane or unloading where the goods arrive', not src)
        return out('04F' if re.search(r'\bCRAN|\bLIFT|\bRIGG', t) else '03B', 'where the crane worked is not said' if re.search(r'\bCRAN|\bLIFT|\bRIGG', t) else 'where it was unloaded is not said', True)
    if (TRANS.search(t) or ROAD_EXTRA.search(t)) and not re.search(r'\bFREIGHT\b|\bBARGE\b|\bVESSEL\b', t):
        if re.search(r'\bWAREHOUSE\b', t) and re.search(r'\bAND\b|&|\+', t):
            return out('03E', 'warehouse and lorry charged together')
        c, w, *named = _trip(t, side, way, meta)
        r = out(c, w)
        if named:
            r['said'] = 'its name'
        return r
    d = {'origin': meta.get('origin') or '', 'dest': meta.get('destination') or '', 'fees': []}
    new, why = fee_codes._rule(t, side, bool(re.search(r'\bDG\b|\bDANGEROUS\b', t)))
    if new:
        return out(new, f'{why.split(" / ")[0]}, {by}' if new[:2] in ('04', '06') else why)
    code, reason = service_classifier.classify(desc, 'import' if side == 'dest' else 'export')
    vague = bool(re.search(r'no fee words|like the other', reason))
    if vague and first:
        code = first
    if not vague and src and side == 'origin' and code in fee_codes.DEST_TO_ORIGIN:
        code = fee_codes.DEST_TO_ORIGIN[code]
    return out(code, 'the name of the fee says little' if vague else 'read from the name of the fee' + ('' if code[:2] in ('01', '03', '05') else f', {by}'), vague or bool(d['fees']))


def key(desc):
    """The name of a fee without sizes, numbers and marks: "1. THC 40HC (2 x)" and "THC 20ft" are one fee."""
    t = _up(service_classifier.spell(fee_names.standard(desc)))
    t = re.sub(r'\b\d+\s*[Xx*]\s*', ' ', t)
    t = re.sub(r"\b\d+\s*(?:FT|FEET|'|GP|HC|HQ|FR|OT|TON(?:NE)?S?|T|CBM|KGS?|M3)\b", ' ', t)
    return ' '.join(re.findall(r'[A-Z]{2,}|\bK\d\b', t))[:80]


def book(records):
    """How each fee was filed before: {(name, way): [(supplier, code)], …}, the newest last."""
    B = collections.defaultdict(list)
    for r in sorted((r for r in records or () if isinstance(r, dict)), key=lambda r: str(r.get('createdAt') or '')):
        c, k = str(r.get('code') or ''), key(r.get('description') or '')
        if not re.fullmatch(r'\d{2}[A-Z]{1,2}', c) or len(k) < 3 or r.get('tripDetails'):
            continue
        B[(k, _way_rec(r))].append((_sup(r.get('supplier')), c, bool(r.get('suggestedCode')) and r.get('suggestedCode') != c))
    return B


def _sup(name):
    return re.sub(r'[^A-Z0-9]', '', re.sub(r'\b(?:SDN|BHD|BERHAD|\(?M\)?|LOGISTICS?|CO|LTD)\b', '', _up(name)))[:12]


def _way_rec(r):
    o, d = str(r.get('origin') or ''), str(r.get('dest') or r.get('destination') or '')
    om, dm = bool(o) and fee_codes._malaysian(o), bool(d) and fee_codes._malaysian(d)
    if om and dm:
        return 'home'
    return 'import' if dm and o else 'export'


def before(B, desc, supplier, way):
    """(code, how many) when the same fee was filed the same way before, else ('', 0). Its own supplier first; of other
    suppliers only when at least three agree. The newest count: two in a row filed anew are a correction, and so is one
    where a person chose another service than the one suggested (then how many is at least 3)."""
    L = B.get((key(desc), 'home' if way in ('road', 'domestic') else way)) or []
    mine = [x for x in L if x[0] and x[0] == _sup(supplier)][-5:]
    if mine and mine[-1][2]:
        return mine[-1][1], max(3, sum(x[1] == mine[-1][1] for x in mine))
    own = [x[1] for x in mine]
    for X, need in ((own, 1), ([x[1] for x in L][-8:], 3)):
        if not X:
            continue
        c, n = collections.Counter(X).most_common(1)[0]
        if len(X) >= 2 and X[-1] == X[-2]:
            c, n = X[-1], X.count(X[-1])
        if n >= need and (n / len(X) >= .8 or (len(X) >= 2 and X[-1] == X[-2] and X is own)):
            return c, n
    return '', 0


def seen_side(why, way):
    """The end of the trip that the paper itself shows (its heading, its second list of fees, the fees after its destination part begins), else ''."""
    if re.search(r'printed as destination|listed with the destination', why) or (way in ('export', 'domestic') and '(destination side)' in why):
        return 'dest'
    if re.search(r'listed before the destination', why):
        return 'origin'
    return ''


def _whole(rec, meta, lines):
    """The codes with the whole invoice in view (fee_codes), now with the route of the job instead of what the paper said."""
    from invoice_scanner import suggest_code
    fees = [{'description': str(x.get('description') or ''), 'code': str(x.get('code') or '') if x.get('tripDetails') else suggest_code(str(x.get('description') or ''))[0], 'tripDetails': x.get('tripDetails'),
             'origin': x.get('origin') if x.get('tripDetails') else '', 'dest': x.get('dest') if x.get('tripDetails') else '',
             'routeText': x.get('routeText') or '', 'deliveryOrderRefs': x.get('deliveryOrderRefs') or ''} for x in lines]
    ends = (meta.get('origin') or '', meta.get('destination') or '')
    if meta.get('direction') == 'Import' and not (ends[0] and not fee_codes._malaysian(ends[0])):
        ends = ('CHINA', ends[1] or 'MALAYSIA')
    try:
        scan = service_classifier.fill({'invoices': [{'origin': ends[0], 'dest': ends[1], 'fees': fees}]}, fee_codes.NAMES)
        fee_codes.refine(scan, fee_codes.NAMES)
    except Exception:   # noqa: BLE001 — the rules of this file are enough
        return [('', '')] * len(lines)
    return [(f.get('code') or '', str(f.get('reason') or '')) for f in fees]


def _end(code):
    """Which end of the trip a service is at: 'dest', 'origin' or '' (freight, storage, packing …)."""
    return 'dest' if code[:2] in ('06', '07', '08') else 'origin' if code[:2] in ('02', '04') else ''


def suggest(rec, meta, records=(), allowed=None):
    """{line id: {'code', 'why', 'check', 'was'}} for the fees of an invoice (see the top of this file)."""
    lines = [x for x in rec.get('lines') or [] if isinstance(x, dict)]
    rows = {q.get('id'): q for q in rec.get('quoteFeeOptions') or [] if isinstance(q, dict)}
    words = ' | '.join(_up(x.get('description')) for x in lines)
    way, B, out, n = way_of(meta, words), book(records), {}, collections.Counter()
    for line, (whole, because) in zip(lines, _whole(rec, meta, lines)):
        first = str(line.get('code') or '')
        if line.get('classificationVerified') and first:
            out[line['id']] = {'code': first, 'why': 'Chosen in the review', 'check': False, 'was': first}
            continue
        q = rows.get(line.get('quoteRowId')) or {}
        desc, sec = str(line.get('description') or ''), str(q.get('section') or '')
        if line.get('tripDetails') and first[:2] == '02':
            out[line['id']] = {'code': whole if whole[:2] == '02' else first, 'why': 'The trip on the invoice', 'check': False, 'was': first}
            continue
        if line.get('codeWhy') and str(line['codeWhy']).startswith('set from the whole invoice') and first:
            whole, because = first, str(line['codeWhy'])      # the scan had the page itself: its headings
        seen = seen_side(because, way) or seen_side(str(line.get('codeWhy') or ''), way)
        because = because if because.startswith('set from the whole invoice') else ''
        s = place(desc, sec, meta, first, seen, way)
        # a bare "Transportation charges": the fee of the job it was matched to says from where to where
        if q.get('description') and (s['check'] or (TRANS.search(desc) and not re.search(r'\sto\s|→', desc, re.I))):
            s2 = place(q['description'], sec, meta, first, seen, way)
            if not s2['check'] and s2['code'] != s['code'] and (s['check'] or TRANS.search(q['description'])):
                s = {**s2, 'why': s2['why'] + ' (from the fee of the job)', 'said': s2['said'] or 'the job'}
        said = s['said'] or ('the invoice' if seen else '')
        if whole == '02B' and way != 'road' or 'import shipment' in because and not s['check'] or whole == '01B' and way == 'import' or s.get('sure'):
            because = ''       # a haulier's own invoice of an Export goes to the port; the arrival fees are named better here
        # what the whole invoice says stands, unless the words, the job's heading or a place say the other end
        if because and whole and whole != s['code'] and not (s['said'] and _end(whole) and _end(s['code']) and _end(whole) != _end(s['code'])) and s['said'] != 'the job':
            s = {'code': whole, 'why': re.sub(r'^set from the whole invoice:\s*', '', because).capitalize(), 'check': False}
        # by sea inside Malaysia both ends are on one invoice: the second THC is the one at arrival
        k = key(desc)
        n[k] += 1
        if way == 'domestic' and n[k] == 2 and s['code'][:2] == '04' and s['code'] in fee_codes.ORIGIN_TO_DEST and not said:
            s = {'code': fee_codes.ORIGIN_TO_DEST[s['code']], 'why': 'It stands twice on the invoice: the second one is at arrival', 'check': True}
        c, many = before(B, desc, rec.get('supplier'), way)
        if c and c != s['code']:
            other = _end(c) and _end(s['code']) and _end(c) != _end(s['code'])
            if not other or (not said and many >= 3):      # to the other end of the trip only on good grounds
                s = {'code': c, 'why': 'The same fee of this supplier was filed here before', 'check': False}
        elif c:
            s = {**s, 'check': False}
        if allowed is not None and s['code'] not in allowed:
            s = {'code': first if first in allowed else '', 'why': 'Choose the service', 'check': True}
        out[line['id']] = {'code': s['code'], 'why': s['why'], 'check': s['check'], 'was': first}
    return out


_ALIKE = str.maketrans({'1': 'I', 'l': 'I', '|': 'I', '0': 'O', '5': 'S', '8': 'B', '2': 'Z'})


def ref_like_before(ref, supplier, records):
    """1D29: a scanned number starting S1… when every number this supplier used before starts SI…: the letter was read as a
    digit. Only the letters in front change, only when the earlier numbers all agree (two at least) and are as long."""
    ref = str(ref or '').strip()
    who = re.sub(r'[^A-Z0-9]', '', str(supplier or '').upper())
    old = {str(r.get('invoiceRef') or '').strip().upper() for r in records or []
           if who and who in (re.sub(r'[^A-Z0-9]', '', str(r.get('supplier') or '').upper()), re.sub(r'[^A-Z0-9]', '', str(r.get('supplierFull') or '').upper()))}
    old.discard('')
    heads = {(re.match(r'[A-Z]*', x)[0], len(x)) for x in old}
    if len(old) < 2 or len(heads) != 1:
        return ref
    head, size = next(iter(heads))
    up = ref.upper()
    if not head or len(up) != size or up.startswith(head) or up[:len(head)].translate(_ALIKE) != head.translate(_ALIKE) or not up[len(head):len(head) + 1].isdigit():
        return ref
    return head + ref[len(head):]


def apply_scan(scan, records=()):
    """The same suggestions for a scan that has no job yet (Invoice Intelligence): the route printed on the invoice stands
    for the job. An invoice whose direction is not known keeps the codes of the scan."""
    n = 0
    for doc in scan.get('invoices') or []:
        fees = [f for f in doc.get('fees') or [] if isinstance(f, dict)]
        ref = ref_like_before(doc.get('invoiceRef'), doc.get('supplier'), records)
        if ref != str(doc.get('invoiceRef') or '').strip():
            doc.setdefault('ocrWarnings', None)
            doc['ocrWarnings'] = (doc['ocrWarnings'] or []) + [f"Invoice number read as {doc['invoiceRef']}; {ref} like the earlier invoices of this supplier"]
            doc['invoiceRef'] = ref
        way = fee_codes.direction(doc)
        if not fees or not way:
            continue
        meta = {'direction': {'import': 'Import', 'road': 'Local'}.get(way, 'Export'), 'origin': doc.get('origin') or '', 'destination': doc.get('dest') or ''}
        rec = {'supplier': doc.get('supplier') or '', 'lines': [
            {'id': i, 'description': f.get('description') or f.get('rawText') or '', 'code': f.get('code') or '', 'codeWhy': f.get('reason') or '', 'tripDetails': f.get('tripDetails'),
             'origin': f.get('origin') or '', 'dest': f.get('dest') or '', 'routeText': f.get('routeText') or '', 'deliveryOrderRefs': f.get('deliveryOrderRefs') or '',
             'classificationVerified': bool(f.get('confirmed') or f.get('codeLocked'))} for i, f in enumerate(fees)]}
        for i, s in suggest(rec, meta, records, fee_codes.NAMES).items():
            f = fees[i]
            if s['check'] or not s['code'] or s['code'] == f.get('code') or f.get('tripDetails') or f.get('confirmed') or f.get('codeLocked'):
                continue
            f.setdefault('codeBefore', f.get('code') or '')
            f.update({'code': s['code'], 'stage': s['code'][:2], 'service': fee_codes.NAMES.get(s['code'], ''), 'reason': 'set from the whole invoice: ' + s['why'][:1].lower() + s['why'][1:]})
            n += 1
    return n
