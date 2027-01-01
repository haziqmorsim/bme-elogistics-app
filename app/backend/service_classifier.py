"""V1C·21 — every scanned fee gets a Service Code automatically.

People who scan invoices should not have to know the BoilerMech journey segments (01A packing … 08A site crane).
After the scanner's own suggestion, any fee still without a code is classified here:
  1. OCR spelling is straightened word by word ("Trandport" → TRANSPORT, "Lenght" → LENGTH);
  2. fee_map recognises the fee type (about 70 types: THC, B/L, D/O, cranage, fumigation, surcharges …);
  3. the side (export / origin or import / destination) comes from the words on the line, then from the other
     fees on the same invoice; BoilerMech mostly ships out, so origin is the default;
  4. words alone decide when no type is recognised (freight, surcharge, transport, certificate …).
The code is always filled; the reason says it was classified automatically, and a person can still change it.
"""
import difflib
import re

import fee_map

# fee type → (origin / export code, destination / import code)
TYPE_CODE = {
    'THC_RATE_INCREASE': ('04B', '06B'), 'THC': ('04B', '06B'), 'LCL_HANDLING': ('03B', '06B'), 'LOCAL_CONTAINER_HANDLING': ('04B', '06B'),
    'HANDLING': ('04B', '06B'), 'PORT_CHARGES': ('04B', '06B'), 'ISPS': ('04B', '06B'),
    'CHANNEL_MAINTENANCE': ('04B', '06B'), 'JETTY': ('04B', '06B'), 'GATE_PASS': ('04B', '06B'),
    'DEPOT_GATE': ('04B', '06B'), 'LIFT_ON_OFF': ('04B', '06B'), 'CONTAINER_MAINTENANCE': ('04B', '06B'),
    'CONTAINER_CLEANING': ('04B', '06B'), 'SEAL': ('04A', '06A'),
    'RATE_RESTORATION': ('05B', '05B'), 'FREIGHT_RATE_SURCHARGE': ('05B', '05B'), 'LOW_SULPHUR': ('05B', '05B'), 'LOW_SULPHUR_FUEL': ('05B', '05B'), 'LOW_SULPHUR_ANY': ('05B', '05B'),
    'BAF': ('05B', '05B'), 'TAF': ('05B', '05B'), 'FAF': ('05B', '05B'), 'CAF': ('05B', '05B'), 'GRI': ('05B', '05B'),
    'PEAK_SEASON': ('05B', '05B'), 'WAR_RISK': ('05B', '05B'), 'CONGESTION': ('05B', '05B'),
    'IMBALANCE': ('05B', '05B'), 'SABAH_SURCHARGE': ('05B', '05B'), 'COST_RECOVERY': ('05B', '05B'),
    'EMERGENCY_SURCHARGE': ('05B', '05B'), 'OVERLENGTH': ('05B', '05B'), 'OVERWEIGHT': ('05B', '05B'),
    'OOG': ('04E', '06C'), 'DG_SUBMISSION': ('04E', '06C'), 'DG_SURVEY': ('04E', '06C'), 'DG_SURCHARGE': ('05B', '05B'),
    'HAULAGE_RECOVERY': ('02G', '07A'), 'TRANSPORT': ('02G', '07A'), 'ESCORT': ('02G', '07A'),
    'AGENCY_RECOVERY': ('04C', '06C'), 'AGENCY': ('04C', '06C'), 'FORWARDING': ('04C', '06C'),
    'CUSTOMS_EXAMINATION': ('04C', '06C'), 'CUSTOMS_DECLARATION': ('04C', '06C'), 'CUSTOMS_CLEARANCE': ('04C', '06C'),
    'IMPORT_DUTY': ('06C', '06C'), 'VAT': ('06C', '06C'), 'PERMIT': ('04C', '06A'), 'INSURANCE': ('04C', '06C'),
    'DISBURSEMENT': ('04C', '06C'), 'LOCAL_CHARGES': ('04B', '06B'),
    'VGM': ('04A', '04A'), 'TELEX': ('04A', '06A'), 'SMK': ('04A', '06A'), 'EDI': ('04A', '06A'),
    'BILL_OF_LADING': ('04A', '06A'), 'AIR_WAYBILL': ('04A', '06A'), 'MANIFEST': ('04A', '06A'), 'DOCUMENTATION': ('04A', '06A'),
    'EFC': ('04A', '06A'), 'DELIVERY_ORDER': ('06A', '06A'),
    'FUMIGATION': ('03C', '03C'), 'SURVEY': ('04E', '06C'),
    'DETENTION': ('03A', '03A'), 'DEMURRAGE': ('03A', '03A'), 'STORAGE': ('03A', '03A'), 'WAITING': ('02G', '07A'), 'CANCELLATION': ('02G', '07A'),
    'STUFFING': ('03B', '03B'), 'LOADING_UNLOADING': ('03B', '08A'), 'CRANE': ('04F', '08A'),
    'FORKLIFT': ('03B', '08A'), 'LASHING': ('01A', '01A'), 'PACKING': ('01A', '01A'),
    'AIR_FREIGHT': ('05A', '05A'), 'OCEAN_FREIGHT': ('05A', '05A'),
    # 1D33
    'CANAL': ('05B', '05B'), 'EMISSION': ('05B', '05B'), 'AMS': ('04A', '06A'), 'ENS': ('04A', '06A'), 'ISF': ('04A', '06A'), 'CARGO_TRACKING_NOTE': ('04A', '06A'), 'CERTIFICATE_OF_CONFORMITY': ('04A', '06A'),
    'CERTIFICATE_OF_ORIGIN': ('04A', '06A'), 'COURIER': ('04A', '06A'), 'PHYTOSANITARY': ('03C', '03C'), 'ISPM': ('03C', '03C'), 'OOG_INSPECTION': ('04E', '06C'),
    'EXTRA_DROP': ('02G', '07A'), 'SHUNTING': ('02G', '07A'), 'WAREHOUSE_HANDLING': ('03B', '08A'),
    # 1C58
    'REMOTE_AREA': ('02G', '07A'), 'TOLL': ('02G', '07A'), 'ADDITIONAL_JOB': ('02G', '07A'), 'AIRPORT': ('04B', '06B'),
    'FREE_ZONE': ('04C', '06C'), 'BREAKBULK': ('04B', '06B'), 'FOB_PACKAGE': ('04G', '04G'),
    # 1D72
    'REDELIVERY': ('02G', '07A'), 'RETURN_TRIP': ('02G', '07A'), 'EMPTY_RETURN': ('02G', '07A'), 'MOBILISATION': ('04F', '08A'), 'RIGGING': ('04F', '08A'), 'CONTAINER_DAMAGE': ('04B', '06B'),
    'CONTAINER_DEPOSIT': ('04B', '06B'), 'REEFER': ('04B', '06B'), 'EIR': ('04B', '06B'), 'EXTRA_MOVE': ('04B', '06B'), 'TALLY': ('04B', '06B'), 'INSPECTION': ('04E', '06C'), 'BOND': ('04C', '06C'),
    'FREE_TIME': ('03A', '03A'), 'LABELLING': ('01A', '01A'),
}
WORDS = ('TRANSPORT', 'TRANSPORTATION', 'CHARGES', 'CHARGE', 'FREIGHT', 'SURCHARGE', 'SURCHARGES', 'DOCUMENTATION',
         'CLEARANCE', 'CUSTOMS', 'CUSTOM', 'FUMIGATION', 'HANDLING', 'STORAGE', 'LENGTH', 'CERTIFICATE', 'TRUCKING',
         'HAULAGE', 'FORWARDING', 'TERMINAL', 'DELIVERY', 'ORDER', 'INSPECTION', 'CRANAGE', 'UNLOADING', 'LOADING',
         'WAREHOUSE', 'PACKING', 'DESTINATION', 'ORIGIN', 'ATTENDANCE', 'SURVEY', 'PERMIT', 'INSURANCE')
IMPORT_WORDS = re.compile(r'\b(?:DESTINATION|IMPORT|ARRIVAL|D/?O\b|DELIVERY\s+ORDER|DISCHARG\w*|POD\b)', re.I)
EXPORT_WORDS = re.compile(r'\b(?:ORIGIN|EXPORT|DEPARTURE|LOADING\s+PORT|POL\b)', re.I)
FALLBACK = (
    (re.compile(r'\bAIR\b.*\bFREIGHT\b|\bFREIGHT\b|\bLINE\s*HAUL\b|\bSEA\s+FREIGHT\b'), ('05A', '05A')),
    (re.compile(r'SURCHARGE|\bLENGTH\b|\bBUNKER\b'), ('05B', '05B')),
    (re.compile(r'\bTRANSPORT\w*|\bTRUCK\w*|\bHAUL\w*|\bLORRY\b|\bDELIVERY\b(?!\s+ORDER)|\bTRAILER\b'), ('02G', '07A')),
    (re.compile(r'\bCERTIFICATE\b|\bCERT\b|\bDOC\w*|\bB/?L\b|\bCOPY\b'), ('04A', '06A')),
    (re.compile(r'\bCUSTOM\w*|\bK[12]\b|\bDECLARATION\b|\bAGENCY\b|\bATTENDANCE\b'), ('04C', '06C')),
    (re.compile(r'\bPORT\b|\bTERMINAL\b|\bWHARF\w*|\bGATE\b|\bJETTY\b'), ('04B', '06B')),
    (re.compile(r'\bCRANE\w*|\bLIFT\w*|\bRIGGING\b'), ('04F', '08A')),
    (re.compile(r'\bSTORAGE\b|\bWAREHOUSE\b|\bRENT\w*\b'), ('03A', '03A')),
    (re.compile(r'\bPACK\w*|\bCRAT\w*|\bWOODEN\b'), ('01A', '01A')),
)


# 1C58: real fee words that look like another one — never "corrected" ("LADING" is not LOADING)
KEEP = {'LADING', 'LANDING', 'BILLING', 'SEAWAY', 'TELEX', 'RELEASE', 'MANIFEST', 'DEMURRAGE', 'DETENTION', 'LASHING',
        'WHARFAGE', 'CRANAGE', 'OUTSKIRT', 'BREAKBULK', 'BUNKER', 'SURRENDER', 'EXAMINATION', 'FORKLIFT', 'STUFFING',
        'SURVEY', 'SEALING', 'PARKING', 'ESCORT', 'AIRPORT', 'LIFTING', 'RIGGING', 'DUNNAGE', 'SHORTAGE', 'PERMIT', 'MOBILE'}


# 1D12: Malay fee words, so that "Caj pengangkutan …" gets the code of a transport charge
MALAY = tuple((re.compile(r'\b(?:%s)\b' % a, re.I), b) for a, b in (
    (r'pengangkutan|penghantaran|angkut\w*|lori', 'TRANSPORT'), (r'menunggu', 'WAITING TIME'), (r'dokumentasi|dokumen', 'DOCUMENTATION'), (r'kren', 'CRANE'),
    (r'pe?mu?nggahan|punggah\w*|memunggah', 'UNLOADING'), (r'penyimpanan|simpanan', 'STORAGE'), (r'insurans', 'INSURANCE'), (r'pelabuhan', 'PORT CHARGES'),
    (r'pelepasan\s+kastam|kastam', 'CUSTOMS CLEARANCE'), (r'wasap(?:an)?|pewasapan', 'FUMIGATION'), (r'tol', 'TOLL'), (r'pembungkusan', 'PACKING')))


def malay(text):
    t = str(text or '')
    for rx, en in MALAY:
        t = rx.sub(en, t)
    return t


def spell(text):
    """Straighten OCR / typing slips in fee words: 'Trandport Charges' → 'TRANSPORT CHARGES'."""
    out = []
    for w in re.split(r'(\W+)', malay(text).upper()):
        if len(w) >= 6 and w.isalpha() and w not in WORDS and w not in KEEP:
            hit = difflib.get_close_matches(w, WORDS, n=1, cutoff=0.8)
            out.append(hit[0] if hit else w)
        else:
            out.append(w)
    return ''.join(out)


def side_of(desc, doc_side='export'):
    if IMPORT_WORDS.search(desc):
        return 'import'
    if EXPORT_WORDS.search(desc):
        return 'export'
    return doc_side


def classify(desc, doc_side='export', neighbours=()):
    """(code, reason) — never an empty code."""
    text = spell(desc)
    side = side_of(text, doc_side)
    pick = 1 if side == 'import' else 0
    f = fee_map.classify(desc)            # 1C58: the words as written first (with the known misspellings), …
    if not f.types:
        f = fee_map.classify(text)        # … then with OCR slips straightened
    for t in f.types:
        if t in TYPE_CODE:
            return TYPE_CODE[t][pick], 'classified automatically as %s (%s side)' % (t.replace('_', ' ').lower(),
                                                                                        'destination' if pick else 'origin')
    if re.search(r'\bCERTIFICATE\b', text) and '03C' in neighbours:
        return '03C', 'classified automatically: certificate on a fumigation invoice'
    for rx, codes in FALLBACK:
        if rx.search(text):
            return codes[pick], 'classified automatically from the fee words (%s side)' % ('destination' if pick else 'origin')
    common = [c for c in neighbours if c]
    if common:
        best = max(dict.fromkeys(common), key=common.count)   # 1C53: a tie goes to the code seen first (was random per run)
        return best, 'classified automatically like the other fees on this invoice'
    return ('06C' if pick else '04C'), 'classified automatically as general forwarding (no fee words recognised)'


def doc_side(doc):
    codes = [str(f.get('code') or '') for f in doc.get('fees') or []]
    imp = sum(c[:2] in ('06', '07', '08') for c in codes)
    exp = sum(c[:2] in ('01', '02', '03', '04') for c in codes)
    return 'import' if imp > exp else 'export'


def fill(scan, service_names=None):
    """Give every fee of the scan a Service Code (only fees that have none are touched)."""
    names = service_names or {}
    for doc in scan.get('invoices') or []:
        side = doc_side(doc)
        neighbours = [str(f.get('code') or '') for f in doc.get('fees') or []]
        after_destination = False
        for f in doc.get('fees') or []:
            here = side
            if IMPORT_WORDS.search(spell(f.get('description') or '')):
                after_destination = True                     # 'SMK FEE - DESTINATION': the destination part starts
            elif after_destination:
                here = 'import'
            if str(f.get('code') or '').strip() and (not names or f['code'] in names):
                if names and not f.get('service'):
                    f['service'] = names.get(f['code'], '')
                if not f.get('stage'):
                    f['stage'] = str(f['code'])[:2]
                continue
            code, why = classify(f.get('description') or f.get('rawText') or '', here, neighbours)
            f['code'] = code
            f['stage'] = code[:2]
            f['service'] = names.get(code, f.get('service') or '')
            f['reason'] = why
            f['autoClassified'] = True
            if f.get('warnings') and not re.search(r'like the other fees|no fee words', why):
                f['warnings'] = [w for w in f['warnings'] if w != 'Unrecognized fee description']      # 1D11: it was recognised here
        if doc.get('sectionCuts'):
            apply_sections(doc, cuts=doc['sectionCuts'])     # V1C22: 'DESTINATION CHARGES:' heading on the PDF
            for f in doc.get('fees') or []:
                if names and f.get('code') in names:
                    f['service'] = names[f['code']]
    return scan


# V1C22: a printed section heading ('DESTINATION CHARGES:') decides origin / destination for the rows under it.
SECTION_DEST = re.compile(r'^\W*(?:DESTINATION|IMPORT|ARRIVAL|POD)\s+(?:CHARGES?|SERVICES?|COSTS?|FEES?)\s*:?\W*(?:\S{1,2}\W*)?$', re.I)
SECTION_ORIGIN = re.compile(r'^\W*(?:ORIGIN|EXPORT|POL)\s+(?:CHARGES?|SERVICES?|COSTS?|FEES?)\s*:?\W*(?:\S{1,2}\W*)?$', re.I)
# 1C53: trucking under the destination heading is 07D (07F does not exist in the code list)
TO_DEST = {'04A': '06A', '04B': '06B', '04C': '06C', '04D': '06D', '02G': '07D', '02H': '07D', '02D': '07D'}
TO_ORIGIN = {'06A': '04A', '06B': '04B', '06C': '04C', '06D': '04D', '07D': '02D'}


def _key(text):
    return re.sub(r'[^A-Z0-9]', '', str(text or '').upper())[:14]


def _row_no(text):
    m = re.match(r'^\W{0,3}(\d{1,3})\b\W*\s*[A-Za-z]', str(text or ''))
    return int(m.group(1)) if m else None


def section_cuts(text):
    """[[first printed row number, 'dest'|'origin'], …] for each section heading on a page."""
    lines = [l for l in str(text or '').splitlines() if l.strip()]
    cuts = []
    for i, l in enumerate(lines):
        side = 'dest' if SECTION_DEST.search(l) else 'origin' if SECTION_ORIGIN.search(l) else None
        if not side:
            continue
        first = next((_row_no(x) for x in lines[i + 1:i + 6] if _row_no(x) is not None), None)
        if first is not None:
            cuts.append([first, side])
    return cuts


def apply_sections(parsed, text=None, cuts=None):
    """Move each fee to the origin or destination code family according to the section heading it is printed
    under. The rows are placed by their printed row numbers (No. 1, 2 … under the heading starts at 10): the
    heading's position is the number of the first numbered row after it. Pages without a heading, or rows without
    a printed number, are left alone. Returns the number of codes changed."""
    cuts = cuts if cuts is not None else section_cuts(text)
    if not cuts:
        return 0
    cuts = sorted(tuple(c) for c in cuts)
    changed = 0
    for f in parsed.get('fees') or []:
        row = _row_no(f.get('rawText'))
        if row is None:
            continue
        side = 'origin'
        for first, s in cuts:
            if row >= first:
                side = s
        code = str(f.get('code') or '')
        if re.search(r'\bD/?O\b|DELIVERY\s+ORDER|\bDIO\b', str(f.get('description') or ''), re.I):
            continue
        new = TO_DEST.get(code) if side == 'dest' else TO_ORIGIN.get(code)
        if new and new != code:
            f['code'], f['stage'] = new, new[:2]
            f['reason'] = 'printed under the %s section of the invoice' % ('destination' if side == 'dest' else 'origin')
            changed += 1
    return changed
