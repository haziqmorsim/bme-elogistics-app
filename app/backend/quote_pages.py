"""V164F: read a supplier's quotation document page by page, keeping its layout.

A supplier quotation is often 5–6 pages: letterhead, customer and cargo details, one or more rate
tables (sometimes one price column per container size), optional charges, terms & conditions and
bank details. This module does NOT decide what a fee is. It only returns every printed line with
its cells and their horizontal position, so the reviewer's screen (quote_doc_parser.js) can read
the tables column by column and show where each fee came from (page, line).

Text PDFs are read from the text layer. 1C87: pages without text (scans, photos) are read by Claude first (the quick
model, ai_page_reader — the same month's page allowance as the invoices); Tesseract reads a page only when Claude is not
used for it (not set up, the month's pages used, or no answer).
Excel / CSV sheets come back in the same shape (one "page" per sheet, one cell per column).
"""
import hashlib
import io
import os
import re
import threading
import fast_filter
from collections import OrderedDict

MAX_PAGES = 12
_DATA_CACHE = OrderedDict()
_PAGE_CACHE = OrderedDict()
_DATA_LOCK = threading.Lock()


def _image_data(img, config):
    """pytesseract.image_to_data, remembered by picture content (the same page scanned again is instant)."""
    import pytesseract
    key = (hashlib.md5(img.tobytes()).hexdigest(), img.size, img.mode, config)
    with _DATA_LOCK:
        hit = _DATA_CACHE.get(key)
    if hit is not None:
        return hit
    d = pytesseract.image_to_data(img, config=config, output_type=pytesseract.Output.DICT)
    with _DATA_LOCK:
        _DATA_CACHE[key] = d
        while len(_DATA_CACHE) > 48:
            _DATA_CACHE.popitem(last=False)
    return d


def _mean_conf(d):
    c = []
    for t, v in zip(d.get('text', []), d.get('conf', [])):
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if v >= 0 and str(t).strip():
            c.append(v)
    return (sum(c) / len(c) if c else 0.0), len(c)
MAX_LINES_PER_PAGE = 400


def _clean(t):
    return re.sub(r'\s+', ' ', str(t or '')).strip()


# 1C23: typical OCR slips on quotation pictures (dark table headers, small print)
_OCR_FIX = [
    (re.compile(r'\b(?![Bb][Ii][Ll][Ll]\b)[A-Za-z|\[\]]{2,6}\s+[Oo0][Ff]\s+(?=[Ll]ading\b)'), 'Bill Of '),
    (re.compile(r'\((MYR|USD|SGD|RM)(?!\s?\d)[A-Z0-9]{0,4}[)\]]?(?:\s+[A-Z]?[\]|])?'), r'(\1)'),
    (re.compile(r'\b(\d{1,2})93\s+(?=(GST|SST|tax|service tax)\b)', re.I), r'\1% '),
    # 1C27: "AM 18.00" / "RN 18.00" before a price is RM (a time is written "10.00 AM", the other way round)
    (re.compile(r'(?<![A-Za-z])(?:AM|RN|BM|RW|HM|PM)(?=\s?\d[\d,]*[.,]\d{2}\b)'), 'RM'),
    (re.compile(r'(?<![A-Za-z])(?:MYB|MVR|NYR|MYA)(?=\s?\d)'), 'MYR'),
    # "« 4 =" / "X 4 =": the multiplication sign of "RM 30.00 / CBM x 4 = RM 120.00"
    (re.compile(r'(?<=[A-Za-z0-9])\s+[«»×xX%]\s*(?=\d{1,4}\s*=)'), ' x '),
    # "W/M" read as "W™M", "wM", "W1M"; "/ bl" read as "/ bi"
    (re.compile(r'(?<![A-Za-z])[Ww]\s?[™/|lI1\\]?\s?[Mm](?![A-Za-z])'), 'W/M'),
    (re.compile(r'(/\s*)[bB][iI1|](?![A-Za-z])'), r'\1BL'),
    # "RM 7,00 / M3": a decimal point read as a comma (a thousands comma has three digits after it)
    (re.compile(r'(?<=\d),(?=\d{2}(?!\d))'), '.'),
    # 1C93: a table header's words misread on a photo ("VOM", "Gurr'"), so its columns were not found
    (re.compile(r'(?<![A-Za-z])(?:VOM|U0M|UQM|U\.0\.M)(?![A-Za-z])'), 'UOM'),
    (re.compile(r'(?<![A-Za-z])[GC]urr[\u2019\'`.]?(?![A-Za-z])'), 'Curr'),
    # 1C93: "DATE : 0S NOVEMBER 2026": the day's digits read as letters
    (re.compile(r'(?<![A-Za-z0-9])([0-3Oo][0-9SsOoIilB])(?=(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+\d{2,4}\b)', re.I),
     lambda m: m.group(1).translate(str.maketrans('SsOoIilB', '55001118'))),
    # 1C93: "MYR 1.234.56": a thousands comma read as a point
    (re.compile(r'(?<![\d.,])(\d{1,3})((?:\.\d{3})+)\.(\d{2})(?![\d.,])'), lambda m: m.group(1) + m.group(2).replace('.', ',') + '.' + m.group(3)),
    # a stray quote mark or underscore OCR puts before the first word of a cell ("‘Transportation", "_Description")
    (re.compile(r"^[‘’'`_~]+(?=[A-Za-z])"), ''),
    # a list number read as "&)" ("8) Wharfage")
    (re.compile(r'^\s*&\)\s'), '8) '),
    # 1C93: "Atcost" / "ATCOST" / "fatcost" (the space lost, a cell's edge read as a letter): "At cost" — read as one
    # word the row looked like the rest of the fee above it
    (re.compile(r'(?<![A-Za-z])[fl|]?(AT|At|at)\s?(COST|Cost|cost)(?![A-Za-z])'), lambda m: m.group(1) + ' ' + m.group(2)),
    # "SDN DUN", "SON BHD": what a company's name ends with (SDN is never followed by anything but BHD)
    (re.compile(r'(?<![A-Za-z])S[DO0B][NMH](\.?\s+)B[HNM][DO0B](?![A-Za-z])'), r'SDN\1BHD'),
    (re.compile(r'(?<![A-Za-z])SDN(\.?\s+)(?!BHD)[A-Z0-9]{2,4}(\.?)(?=\s*$)'), r'SDN\1BHD\2'),
    (re.compile(r'(?<![A-Za-z])Sdn(\.?\s+)(?!Bhd)[A-Z0-9][a-z0-9]{1,3}(\.?)(?=\s*$)'), r'Sdn\1Bhd\2'),
    # "Charges {CMC}", "Outlay {if any)": a round bracket read as another one
    (re.compile(r'[\[{(]([A-Za-z][A-Za-z .&/-]{1,24})[)}\]](?!\w)'), r'(\1)'),
    # "QU0-62154", "1NV-0012": a number's prefix with its O read as a nought, its I as a one
    (re.compile(r'(?<![A-Za-z0-9])QU[0D](?=T?[-/ ]?\d{2})'), 'QUO'),
    (re.compile(r'(?<![A-Za-z0-9])[1l]NV(?=[-/ ]?\d{2})'), 'INV'),
    (re.compile(r'(?<![A-Za-z])E[OQ0]I(?![A-Za-z])'), 'EDI'),
    (re.compile(r'(?<![A-Za-z])[QD0]cean(?![a-z])'), 'Ocean'),
    (re.compile(r'(?<![A-Za-z])[QD0]CEAN(?![A-Z])'), 'OCEAN'),
    (re.compile(r'(?<![A-Za-z])[OQD0][a-z]ean(?=\s+[Ff]r)'), 'Ocean'),
    (re.compile(r'(?<=[Pp]ort )[QO0]ues\b'), 'Dues'),
    # specks between a price and its unit: "RM 720.00 — Per, Container:"
    (re.compile(r'(\d\.\d{2})\s*[\u2014\u2013~_|.,:;-]+\s*(?=(?:[Pp]er|PER)\W|/)'), r'\1 '),
    (re.compile(r'(?<![A-Za-z])([Pp]er|PER)[,.;:]\s*(?=[A-Za-z0-9])'), r'\1 '),
    (re.compile(r'((?:(?<![A-Za-z])(?:[Pp]er|PER)\s|/)\s?[A-Za-z0-9/]{2,12})\s*[:;,+\u2014\u2013~_-]+$'), r'\1'),
    (re.compile(r"(?<![A-Za-z])(RM|MYR|USD)\s?[,.;:'’`]\s?(?=\d{1,3}(?:,\d{3})*\.\d{2}(?!\d))"), r'\1 '),                      # "RM, 235.00"
    (re.compile(r'(?<=\d )[CG][RHEP83S6]M(?![A-Za-z])'), 'CBM'),                      # "12.35 CRM"
    (re.compile(r'(?<![A-Za-z])E[PO0QB][I1l!](?=\s+(?:Fee|FEE|Transm|TRANSM|Submi|Charg))'), 'EDI'),
    (re.compile(r'(?<=[Tt]on )(?!lorry)(?:[LTIl1][aoe0][rnf]{1,2}[yv])\b'), 'Lorry'),
    (re.compile(r'^(?:[l1|!I]?rn|[l1|!]m|[l1|!]?in|t[em](?=port\s+Customs))port(?=\s)'), 'Import'),
    (re.compile(r'(?<=[A-Z]{2})(?=SDN\.?\s+BHD\b)|(?<=[a-z]{2})(?=[Ss]dn\.?\s+[Bb]hd\b)'), ' '),              # "MARINESDN. BHD."
    (re.compile(r'(?<![A-Za-z])(?:[TtLIl1|][ft](?=\s+(?:incurred|required|applicable|necessary|needed|any)\b)|[Il1|][l1|](?=\s+incurred\b))'), 'If'),
    (re.compile(r'(?<![A-Za-z0-9])[iIl1|][dDoOQ0](?=\s+(?:[Tt]on(?:ner)?s?|TON(?:NER)?S?)\b)'), '10'),
    # 1D03: "4QHC", "4OHC", "2OGP", "2O'": a container's size with its nought read as a letter; "LOL", "LGL": LCL after the way it goes
    (re.compile(r"(?<![A-Za-z0-9])([24])[OQDo](?=\s?(?:'|HC|HQ|GP|DC|DV|OT|FR|RF|FT|ft|Ft)(?![A-Za-z]))"), r'\g<1>0'),
    (re.compile(r'(?<![A-Za-z0-9.,])([24])[689](?=\s?(?:HC|HQ|GP|DC|DV)(?![A-Za-z]))'), r'\g<1>0'),          # (no container is 46 or 28 feet long)
    (re.compile(r'(?<![A-Za-z0-9.,])4[0O](?:nC|HG|Hc|HO|H€|H6|NC|HC)(?![A-Za-z0-9])'), '40HC'),
    (re.compile(r'(?i:(?<=freight )|(?<=ocean )|(?<=sea )|(?<=by )|(?<=via )|(?<=mode : )|(?<=mode: ))L[OGCQ0][L1I](?![A-Za-z])'), 'LCL'),
    (re.compile(r'(?<![A-Za-z])([Pp]er|PER)(?=(?:shipment|SHIPMENT|Shipment|trip|TRIP|Trip|set|SET|Set|bl|BL|cbm|CBM|container|CONTAINER)(?![A-Za-z]))'), r'\1 '),
]


# 1C27: OCR letter slips in fee words ("Whartage", "YGM Submission", "Seal FCC") repaired — only by the swaps OCR makes
# (t/f, c/e, r/n, l/i/1, v/y, o/0 …), never by guessing: a word is changed only when a known fee word is that close.
_FEE_WORDS = set('''
acknowledgement adjustment admin administration agency amendment amount application approval bill bills bunker
cancellation cargo certificate channel charge charges charter clearance collection congestion consolidation container
containers cost coordination courier crane customs declaration delivery demurrage depot description destination
detention devanning document documentation documents dues emergency equipment escort examination export factor fee fees
fuel fumigation freight gate handling haulage import inspection insurance labour labor lading lashing lift lifting
loading local lorry maintenance manifest marine mover order origin packing peak permit pickup pilotage port prime
processing quantity rate rates recovery release remarks restoration risk road route seal seals season security service
services shipment shipping storage stuffing submission subtotal sulphur surcharge surrender survey telex terminal toll
total transport transportation trailer trip trucking unit unloading verification vessel wharfage warehouse weighing
klang westport northport kuching bintulu sibu miri labuan sandakan tawau kinabalu penang pasir gudang johor kuantan
kemaman tanjung pelepas subang shah alam selangor sabah sarawak lahad datu boilermech
unstuffing destuffing forklift factory overtime standby manpower rigging mobilisation demobilisation mobilization
demobilization airfreight seafreight incurred required quotation validity lashing
'''.split())
# place names are repaired only when long enough to be unmistakable ("Kiang" → Klang); short ones ("Miri") are only kept
_PLACES = set('klang westport northport kuching bintulu sibu miri labuan sandakan tawau kinabalu penang pasir gudang johor kuantan '
              'kemaman tanjung pelepas subang shah alam selangor sabah sarawak lahad datu boilermech'.split())
_KEEP_WORDS = {'custom', 'marina', 'tail', 'tall', 'cast', 'parts', 'farm', 'form', 'mini', 'mill', 'main', 'gate', 'date', 'part', 'sale', 'sales', 'rate', 'fare', 'free', 'feet'}
_ACRONYMS = {'vgm', 'edi', 'thc', 'lss', 'lsf', 'baf', 'caf', 'cfs', 'cmc', 'isps', 'fee'}
_CONFUSE = {frozenset(p) for p in ['tf', 'ce', 'rn', 'li', 'l1', 'i1', 'vy', 'o0', 'ef', 'hb', 'uv', 's5', 'gq', 'il', 'cg', 'ij', 'ao']}
_CONFUSE_LONG = _CONFUSE | {frozenset(p) for p in ['fp', 'ae', 'ir', 'qd', 'uy']}                   # 1D03: "Pactory", "Fraight" — in words, never in codes (FAF, FCA)


def _cost(a, b, alike=_CONFUSE):
    """Edit cost where a letter OCR typically mistakes for another costs 0.4 and anything else costs 1."""
    n, m = len(a), len(b)
    prev = [j * 1.0 for j in range(m + 1)]
    for i in range(1, n + 1):
        cur = [i * 1.0] + [0.0] * m
        for j in range(1, m + 1):
            sub = 0.0 if a[i - 1] == b[j - 1] else (0.4 if frozenset((a[i - 1], b[j - 1])) in alike else 1.0)
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + sub)
        prev = cur
    return prev[m]


_SPELL_CACHE = {}


def _fee_word(word):
    low = word.lower()
    if low in _FEE_WORDS or low in _KEEP_WORDS or (low.endswith(('s', 'es')) and (low[:-1] in _FEE_WORDS or low[:-2] in _FEE_WORDS)) or not low.isalnum() or sum(ch.isalpha() for ch in low) < 3 or any(ch.isdigit() and ch not in '015' for ch in low):
        return word
    hit = _SPELL_CACHE.get(low)
    if hit is None:
        hit = ''
        if len(low) >= 4 and low.isalpha() or (len(low) >= 5 and low[0].isalpha()):
            # two letters OCR makes of one ("rl"/"cl" for d, "rn" for m, "vv" for w, "ii" for u) count as one slip
            forms = {low: 0.0}
            for a, b in (('rl', 'd'), ('cl', 'd'), ('rn', 'm'), ('vv', 'w'), ('ii', 'u'), ('li', 'h'), ('w', 'tu'), ('lin', 'im'), ('m', 'rn'), ('n', 'rt'), ('h', 'lh')):
                i = low.find(a)
                while i >= 0:
                    forms.setdefault(low[:i] + b + low[i + len(a):], .4)
                    i = low.find(a, i + 1)
            best = sorted(min((_cost(f, w, _CONFUSE_LONG if len(low) >= 6 else _CONFUSE) + extra, w) for f, extra in forms.items()) for w in _FEE_WORDS
                          if len(w) >= 5 or w not in _PLACES if any(abs(len(w) - len(f)) <= 1 for f in forms))
            if best and best[0][0] <= .85 and (len(best) < 2 or best[1][0] > best[0][0]):
                hit = best[0][1]
            # 1D03: a long word with two slips ("Deciaraton"): only when no other word is half as near
            elif best and len(low) >= 9 and best[0][0] <= 1.5 and (len(best) < 2 or best[1][0] >= best[0][0] + 2):
                hit = best[0][1]
            # a long word with one stray letter ("Whartfage"): only when nothing else is anywhere near
            elif best and len(low) >= 8 and best[0][0] <= 1.0 and (len(best) < 2 or best[1][0] >= best[0][0] + .6) or best and len(low) == 6 and best[0][0] <= 1.0 and len(best[0][1]) == 7 and (len(best) < 2 or best[1][0] >= best[0][0] + 1):
                hit = best[0][1]
        elif len(low) == 3 and word.isupper():
            best = sorted((_cost(low, w), w) for w in _ACRONYMS if len(w) == 3)
            if best and best[0][0] <= (.8 if best[0][1] == 'fee' else .4) and (len(best) < 2 or best[1][0] > best[0][0]):
                hit = best[0][1]
        _SPELL_CACHE[low] = hit
        if len(_SPELL_CACHE) > 20000:
            _SPELL_CACHE.clear()
    if not hit:
        return word
    if word.isupper():
        return hit.upper()
    if word[:1].isupper():
        return hit[:1].upper() + hit[1:]
    return hit


_FEE_AFTER = re.compile(r"\b([A-Za-z]{3,})(\s+)(bee|fce|fec|tee|fe|fo|foe|pee|fre|bees|fces|tees)\b(?=\s*(?:[:|.\-–(]|$)|\s+(?:RM|MYR|USD)?\s*\d)", re.I)


def fee_spelling(text):
    text = re.sub(r"[A-Za-z][A-Za-z0-9]*", lambda m: _fee_word(m.group(0)), text)
    # "Seal bee", "Documentation FO": a fee word followed by a short slip at the end of the name is "Fee"
    def fee(m):
        if m.group(1).lower() not in _FEE_WORDS:
            return m.group(0)
        w = m.group(3)
        out = 'Fees' if w.lower().endswith('s') and len(w) > 3 else 'Fee'
        return m.group(1) + m.group(2) + (out.upper() if w.isupper() and len(w) > 2 else out)
    return _FEE_AFTER.sub(fee, text)


# 1C27: a unit on its own in a cell, misread: "ser" / "seT" → SET, "ceM" / "C8M" → CBM, "TRlP" → TRIP
_UOM_WORDS = ['SET', 'CBM', 'TRIP', 'UNIT', 'BL', 'KG', 'TON', 'CNTR', 'SHPT', 'JOB', 'LOT', 'DOC', 'PCS', 'TEU', 'FEU', 'RT', 'M3', 'HOUR', 'DAY']
_UOM_CONFUSE = _CONFUSE | {frozenset(p) for p in ['rt', 'ec', 'b8', 'be', 'i1', 's5', 'mn', 'gc', 'pr', 'o0', 'il', 'ji']}


_UOM_AFTER = {'shot': 'shpt', 'shp': 'shpt', 'shpi': 'shpt', 'sbpt': 'shpt', 'supt': 'shpt', 'skpt': 'shpt', 'shipmert': 'shipment', 'shapment': 'shipment',
              'entr': 'cntr', 'ontr': 'cntr', 'cnir': 'cntr', 'cnt': 'cntr', 'ba': 'BL', 'bi': 'BL', 'br': 'BL', 'b1': 'BL', 'bil': 'BL', 'hou': 'hour', 'houc': 'hour', 'haur': 'hour'}


# what a scan makes of "/hr"
_HR_LOOKS = {'for', 'foe', 'fol', 'far', 'fhr', 'ior', 'ioe', 'ior', 'loe', 'lor', 'jhr', 'thr', 'bhr', 'ihr', 'ihe', 'Ihr', 'Ihe', 'lhr', 'ite', 'ie', 'or', 'ar', 'Ju', 'Ar', 'Ay', 'Ayr', 'Ahr', 'hr', 'hrr', 'inr'}


def _uom_cell(t, priced=False):
    raw = t.strip()
    if priced and raw.strip("'\"`\u2018\u2019. ") in _HR_LOOKS:                     # the unit of a line with a price
        return '/hr'
    if priced and re.fullmatch(r"[/fFlI1|('][ceo]?[ernit]{0,2}n?t[ert]{1,2}", raw) and len(raw) >= 5 and raw.lower() != 'letter':                     # "fernter", "fentr"
        return '/cntr'
    if priced and re.fullmatch(r"[/Il1|('f]\s?(?:[wWnNmM]|rn|in)[38]", raw):                     # "/w3", "Im8"
        return '/m3'
    if re.fullmatch(r'[/IlfTti1|!][hnba][reyn]' if priced else r'/[hn][reyn]', raw) and raw.lower() != 'ten':          # "far", "Ihe", "/nr" alone in its cell
        return '/hr'
    # 1D03: "/entr", "f/entr", "per Shot", "Per M8": a unit behind its stroke or "per"
    m = re.fullmatch(r"(?:[fFlI1|]\s?)?(/\s?|[Pp]er\s+|PER\s+)([A-Za-z][A-Za-z0-9/]{1,8})", raw)
    if m:
        lead = '/' if '/' in m.group(1) else m.group(1)
        w = m.group(2).replace('/', '')
        to = _UOM_AFTER.get(w.lower())
        if not to and w.upper() not in _UOM_WORDS and 3 <= len(w) <= 5:
            v = _uom_cell(w)
            to = v if v != w else None
        if to:
            return lead + (to.upper() if w.isupper() or len(to) == 2 else to)
        return lead + m.group(2) if raw[:1] not in '/pP' else t
    if not (2 <= len(raw) <= 5) or not re.fullmatch(r"[A-Za-z0-9!|]+", raw) or raw.isdigit():
        return t
    if raw.upper() in _UOM_WORDS:
        return raw.upper() if len(raw) >= 3 and not raw.isupper() and not raw.islower() else t
    low = raw.lower().replace('!', 'i').replace('|', 'i')
    best = []
    for w in _UOM_WORDS:
        wl = w.lower()
        if len(wl) != len(low):
            continue
        cost = sum(0 if a == b else (.4 if frozenset((a, b)) in _UOM_CONFUSE else 1) for a, b in zip(low, wl))
        best.append((cost, w))
    best.sort()
    if best and best[0][0] <= (.4 if len(low) <= 2 or len(low) == 3 and raw.islower() else .8) and (len(best) < 2 or best[1][0] > best[0][0]):
        return best[0][1]
    return t


# 1D03: fee names as they are written on most quotations — a name of a scan with a word that is none is compared with them as a whole
_PHRASES = [p.strip() for p in """Bill of Lading Fee, Bill of Lading, EDI Fee, EDI Transmission Fee, Delivery Order Fee, Documentation Fee, Terminal Handling Charge, Terminal Handling Charges, Origin THC,
    Destination THC, Port Dues, Port Charges, Wharfage Charges, Low Sulphur Surcharge, Bunker Adjustment Factor, Currency Adjustment Factor, Emergency Bunker Surcharge, Peak Season Surcharge,
    Ocean Freight, Ocean Freight LCL, Sea Freight, Air Freight, Export Declaration, Import Declaration, Export Customs Clearance, Import Customs Clearance, Customs Clearance, Customs Examination,
    Forwarding Fee, Handling Fee, Handling Charges, Agency Fee, Container Seal Fee, VGM Submission Fee, Haulage Factory to Port, Haulage Port to Site, Haulage Charges, Transportation Charges,
    Trucking Charges, Mobile Crane, Lorry Crane, Forklift Hire, Forklift Rental, Low Loader, Low Loader to Mill, Low Bed Trailer, Waiting Time, Overtime Charges, Storage Charges, Demurrage Charges,
    Detention Charges, Stuffing Charges, Unstuffing Charges, Destuffing Charges, CFS Charges, Lashing and Securing, Wooden Crate Packing, Fumigation Charges, Marine Insurance, Insurance Premium,
    Toll Charges, Fuel Surcharge, Permit Fee, Escort Fee, Container Deposit, Container Cleaning, Telex Release Fee, Certificate of Origin, Cargo Handling Charges, Warehouse Handling Charges,
    Destination Handling Charges, Origin Handling Charges, Port Congestion Surcharge, Heavy Lift Surcharge, Manifest Fee, Amendment Fee, Courier Charges, Lorry to Site, Lorry to Mill""".split(',')]


_PHRASE_WORDS = {w.lower() for p in _PHRASES for w in p.split()} | {'per', 'at', 'for', 'the', 'by', 'from', 'thc', 'or'}


_CARRIER = r'(?:crane|kren|lorry|lori|truck|trailer|low\s?(?:bed|loader)|prime\s?mover)'
_NO_TON = r'(5|6|7|8|9|10|12|15|20|25|30)[68]'


def tonnage(t):
    """"Mobile Crane 58 Ton", "Lorry 1@ Ton": a crane or a lorry of a size nobody has — its 0 (with a stroke or a dot through it) was read
    as an 8 or a 6. (What the cargo weighs is never touched.)"""
    t = re.sub(r'(?<=\d)@(?=\s?(?:tons?|tonnes?|ft)\b)', '0', str(t or ''), flags=re.I)
    t = re.sub(r'(\b' + _CARRIER + r'\s*[-(]?\s*)' + _NO_TON + r'(?=\s?(?:tons?|tonnes?)\b)', r'\g<1>\g<2>0', t, flags=re.I)
    return re.sub(r'(?<![\d.,])' + _NO_TON + r'(?=\s?(?:tons?|tonnes?)\s+(?:mobile\s+|rough\s+terrain\s+)?' + _CARRIER + r')', r'\g<1>0', t, flags=re.I)


def phrase_spelling(t):
    """"Rill of hading Mee" → Bill of Lading Fee: a fee's name of a scan with letters that make no word, taken for the usual name it is
    clearly nearest to as a whole. Anything else stays as it was read."""
    import page_words
    m = re.fullmatch(r"(\W*(?:\d{1,2}[.)]\s+)?(?:\d{1,3}\s?(?:[Tt]on|TON|ft)\s+)?)([A-Za-z][A-Za-z !|/&'-]{6,34}?)(\s*(?:\(.*|-\s?\d.*)?)", str(t or ''))
    if not m:
        return t
    name = m.group(2)
    known = lambda w: any(x in _FEE_WORDS or x in _PHRASE_WORDS or x in _KEEP_WORDS for x in (w.lower(), w.lower().rstrip('s')))
    ws = re.findall(r"[A-Za-z!|]+", name)
    odd = [w for w in ws if not known(w)]
    if len(ws) < 2 or not odd or '/' in name or min(map(len, odd)) < 3 or any(w.isupper() and len(w) <= 4 for w in ws) and not name.isupper():
        return t
    low = name.lower()
    best = sorted((page_words._cost(low, p.lower()), p) for p in _PHRASES if abs(len(p) - len(low)) <= 2)
    # one strange word: a single letter of it may be wrong ("Landing Fee" is no Handling Fee); several: about one letter in each
    if not best or best[0][0] > (1.0 if len(odd) == 1 else 1.1 * len(odd)) or best[0][0] > .2 * len(low):
        return t
    rival = next((c for c, p in best[1:] if best[0][1].lower().rstrip('s') != p.lower().rstrip('s')), 9)
    if rival - best[0][0] < .8:
        return t
    return m.group(1) + (best[0][1].upper() if name.isupper() else best[0][1]) + m.group(3)


_BANG = re.compile(r'\b([A-Z]{2,})[!|](?=\s|$|[:,.)])')


def ocr_fix(lines):
    usd = any(re.search(r'\b(USD|US\$|S\$|SGD)\b|US\$|S\$', c['t']) for ln in lines for c in ln['cells'])
    for ln in lines:
        priced = any(re.fullmatch(r'(?:RM\s?|MYR\s?|USD\s?)?\d[\d,]*\.\d{2}', c['t'].strip()) for c in ln['cells'])
        for c in ln['cells']:
            for rx, rep in _OCR_FIX:
                c['t'] = rx.sub(rep, c['t'])
            c['t'] = _BANG.sub(lambda m: m.group(1) + 'I', c['t'])        # "ED!" → EDI
            # "$3.00" / "$.00" on a quote with no dollar prices anywhere: the 5 was read as "$"
            if not usd:
                c['t'] = re.sub(r'(?<![A-Za-z$])\$(?=\.\d{2}\b|\d[\d,]*\.\d{2}\b|\d\s?(?:[Tt]on|TON|ft|FT)\b)', '5', c['t'])
            c['t'] = tonnage(phrase_spelling(fee_spelling(c['t'])) if priced else fee_spelling(c['t']))
            c['t'] = _uom_cell(c['t'], priced)
    return lines


def _word_space(words):
    """The gap between the words of a line on this page, as a share of the letters' height, and a half more (a typewriter face sets
    its words three times as far apart as a printed one)."""
    rows, gaps = {}, []
    hs = sorted(w[3] - w[1] for w in words)
    h = max(1.0, hs[len(hs) // 2] if hs else 8.0)
    for w in sorted(words, key=lambda w: w[0]):
        rows.setdefault(round((w[1] + w[3]) / 2 / h), []).append(w)
    for ws in rows.values():
        gaps += [(b[0] - a[2]) / max(1.0, a[3] - a[1], b[3] - b[1]) for a, b in zip(ws, ws[1:]) if b[0] > a[2]]
    gaps = sorted(g for g in gaps if g < 2.2)
    return min(1.9, 1.5 * gaps[len(gaps) // 2]) if len(gaps) >= 12 else 0.0


def _uprights(page):
    """1D07: the upright lines of the tables drawn on a page, [(x, top, bottom)] — a figure and the unit in the next box of a ruled
    table can stand closer than two words of a sentence."""
    out = []
    try:
        for d in page.get_drawings():
            for it in d.get('items') or []:
                if it[0] == 'l' and abs(it[1].x - it[2].x) < 1 and abs(it[1].y - it[2].y) > 5:
                    out.append(((it[1].x + it[2].x) / 2, min(it[1].y, it[2].y), max(it[1].y, it[2].y)))
                elif it[0] == 're':
                    r = it[1]
                    if r.width < 2.5 and r.height > 5:
                        out.append(((r.x0 + r.x1) / 2, r.y0, r.y1))
                    elif r.width > 12 and 8 < r.height < 400 and d.get('type') in ('s', 'fs') and d.get('color'):
                        out += [(r.x0, r.y0, r.y1), (r.x1, r.y0, r.y1)]
            if len(out) > 6000:
                return []
    except Exception:  # noqa: BLE001 — a drawing that cannot be read: the words alone say the columns
        return []
    return out


def lines_from_words(words, space=0.0, uprights=()):
    """words: (x0, y0, x1, y1, text). Returns [{'y', 'cells': [{'t', 'x0', 'x1'}]}] top to bottom.
    Words on one printed line are grouped by their vertical centre; a horizontal gap clearly wider
    than a space starts a new cell (a new column)."""
    ws = [(float(w[0]), float(w[1]), float(w[2]), float(w[3]), _clean(w[4])) for w in words if _clean(w[4])]
    if not ws:
        return []
    hs = sorted(max(.5, w[3] - w[1]) for w in ws)
    h = hs[len(hs) // 2] or 8.0
    ws.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    rows = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if rows and abs(yc - rows[-1]['y']) <= h * 0.55:
            r = rows[-1]
            r['w'].append(w)
            r['y'] = (r['y'] * (len(r['w']) - 1) + yc) / len(r['w'])
        else:
            rows.append({'y': yc, 'w': [w]})
    out = []
    for r in rows:
        r['w'].sort(key=lambda w: w[0])
        tall = sorted(w[3] - w[1] for w in r['w'])[len(r['w']) // 2]
        cells = []
        for w in r['w']:
            if cells:
                gap = w[0] - cells[-1]['x1']
                chars = max(1, sum(len(x[4]) for x in r['w']))
                avg = sum(x[2] - x[0] for x in r['w']) / chars       # average character width on this line
                ruled = gap > .5 and (len(cells) > 1 or re.search(r'\d', w[4]) or re.search(r'\d\S*$', cells[-1]['t'])) and any(cells[-1]['x1'] - .8 <= x <= w[0] + .8 and a <= (w[1] + w[3]) / 2 <= b for x, a, b in uprights)
                # 1D43: "5,291.00" set to the right and "per container" to the left of the next column stand as close as two words
                beside = gap > .42 * tall and re.fullmatch(r'(?:(?:RM|MYR|USD)\s*)?[\d,]*\d\.\d{2}', cells[-1]['t']) and re.match(r'[A-Za-z/]', w[4]) and not space
                if gap <= max(h * 0.6, avg * 1.25, space * tall) and not ruled and not beside:
                    cells[-1]['t'] += ' ' + w[4]
                    cells[-1]['x1'] = w[2]
                    continue
            cells.append({'t': w[4], 'x0': round(w[0], 1), 'x1': round(w[2], 1)})
        out.append({'y': round(r['y'], 1), 'cells': cells})
    return out[:MAX_LINES_PER_PAGE]


def _page_image(page, scale=3.0):
    import pymupdf as fitz
    from PIL import Image
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    return Image.frombytes('RGB', (pix.width, pix.height), pix.samples).convert('L')


class Words(list):
    """The words of a page; unsure: the figures its readings do not agree on ([(text, {text: weight}, x0, y0, x1, y1)]); blur: the
    picture is out of focus."""
    unsure = ()
    blur = False


def _agreed_words(img, page_width, width=None, seconds=60.0):
    """1D03: the page read several ways and put together word by word (page_words.py), or None when that gives nothing."""
    if os.environ.get('BM_OCR_LAYOUT', '1') == '0':
        return None
    try:
        import page_ocr
        # the AI's second look, the text reading and the e-mail reader go over the same page one after the other: read once
        key = (hashlib.md5(img.tobytes()).hexdigest(), img.size, img.mode, round(page_width, 1), width)
        with _DATA_LOCK:
            hit = _PAGE_CACHE.get(key)
        if hit is None:
            words, unsure, n = page_ocr.page_words(img, page_width, width, most=3, seconds=seconds)
            hit = (words, unsure, page_ocr._steep(page_ocr._grey(img)) < page_ocr.OUT_OF_FOCUS)
            if n >= 3:       # not one cut short because the file has many pages
                with _DATA_LOCK:
                    _PAGE_CACHE[key] = hit
                    while len(_PAGE_CACHE) > 12:
                        _PAGE_CACHE.popitem(last=False)
        words, unsure, blur = hit
    except Exception:  # noqa: BLE001 — the one reading as before
        return None
    if len(words) < 3:
        return None
    out = Words(w[:5] for w in words)
    out.unsure = [(u[0], dict(u[1])) + tuple(u[2:]) for u in unsure if re.search(r'\d', u[0])]
    out.blur = blur
    return out


_SPECK_L = re.compile(r"^(?:[«»‘’“”'\"`°^~_|=+*•·,:;\\<>]+\s*|\.(?=[A-Za-z]))+(?=[A-Za-z0-9(])")
_SPECK_R = re.compile(r"(?<=[A-Za-z0-9)%])\s*[«»‘’“”\"`°^~_|=+*•·;\\<>]+$")
_PRICED = re.compile(r'(?:(?:RM|MYR|USD|SGD)\s?)?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}')


def _despeck(lines):
    """1D03: what a photocopy adds to the cells of a line — a quote mark, a dash, a tilde before or after the words, a lone mark in the
    middle of a row — taken off; two words run together parted ("OceanFreight", "PerM3")."""
    for ln in lines:
        cells = []
        priced = [c for c in ln['cells'] if _PRICED.fullmatch(c['t'].strip())]
        for c in ln['cells']:
            t = c['t'].strip()
            if len(ln['cells']) > 2 and re.fullmatch(r'\W{1,3}', t) and any(p['x0'] > c['x1'] for p in priced):
                continue                                                 # a mark before the price is no "nil"
            size = re.search(r"\b(?:20|40|45)\s?['’]$", t)
            t = _SPECK_L.sub('', t)
            t = t if size else _SPECK_R.sub('', t)
            t = re.sub(r'^-(?=(?:Per|per|PER)\s?[A-Z0-9])', '', t)
            t = re.sub(r'(?<=[A-Za-z])[‘’“”"`](?=[A-Z])', ' ', t)
            t = re.sub(r'\b([Pp]er|PER)(?=(?:M3|m3|[Tt]rip|[Hh]our|[Dd]ay|[Uu]nit|[Ss]et|[Cc]ont|[Cc]ntr|[Ss]hpt|[Ss]hipment|BL|B/L|CBM|KG|40HC|20GP)\b)', r'\1 ', t)
            t = re.sub(r'\b([Ii]f|IF)(?=(?:incurred|required|applicable|INCURRED|REQUIRED|APPLICABLE)\b)', r'\1 ', t)
            t = re.sub(r'([a-z]{2,})([A-Z][a-z]{2,})', lambda m: m.group(1) + ' ' + m.group(2) if m.group(2).lower() in _FEE_WORDS and re.search(r'[A-Za-z]+$', m.group(1)) else m.group(0), t)
            if t:
                c['t'] = t
                cells.append(c)
        ln['cells'] = cells
    return [ln for ln in lines if ln['cells']]


def _item_numbers(lines):
    """The running numbers of a table's first column with one of them read as a letter ("I", "S", "7h")."""
    firsts = [ln['cells'][0] for ln in lines if len(ln['cells']) >= 3]
    nums = [c for c in firsts if re.fullmatch(r'\d{1,2}[.)]?', c['t'].strip())]
    for c in firsts:
        t = c['t'].strip()
        if re.fullmatch(r'[IlitSsZzBOogq|!]|\d{1,2}[A-Za-z|]', t) and sum(1 for n in nums if abs(n['x0'] - c['x0']) <= 5) >= 2:
            c['t'] = re.sub(r'\D', '', t) or {'I': '1', 'l': '1', 'i': '1', 't': '1', '|': '1', '!': '1', 'S': '5', 's': '5', 'Z': '2', 'z': '2', 'B': '8', 'O': '0', 'o': '0', 'g': '9', 'q': '9'}[t]
    return lines


_HEADS = ('Description', 'Particulars', 'Charges', 'Item', 'Qty', 'Quantity', 'Unit', 'UOM', 'Basis', 'Rate', 'Rate (RM)', 'Unit Price', 'Unit Price (RM)', 'Price', 'Amount', 'Amount (RM)', 'Total', 'Total (RM)',
          'Currency', 'Curr', 'Remarks', 'Service Tax', 'Tax Amount', 'Minimum')


def _heading_words(lines):
    """A table's heading with one of its words misread ("Oty", "Arnount (RM)") — its column was not known, and the quantity taken for the
    price. Only in a row where the other cells are headings."""
    import page_words as PW
    import quote_text_read as Q
    for ln in lines:
        cs = ln['cells']
        if len(cs) < 3 or any(re.search(r'\d', c['t']) for c in cs) or any(len(c['t']) > 26 for c in cs):
            continue
        roles = [Q._head_role(c['t'], True) or Q._head_role(c['t'], False) for c in cs]
        if sum(1 for r in roles if r) < 2 or all(roles) or not any(r in ('rate', 'amount', 'desc', 'unit') for r in roles):
            continue
        for c, r in zip(cs, roles):
            if r:
                continue
            t = re.sub(r'^\W+|[^\w)]+$', '', c['t'])
            best = sorted((PW._cost(t.lower(), h.lower()), h) for h in _HEADS if abs(len(h) - len(t)) <= 2)
            if best and best[0][0] <= max(1.0 if len(t) <= 4 else 0, .28 * len(best[0][1])) and (len(best) < 2 or best[1][0] > best[0][0] + .2):
                c['t'] = best[0][1]
    return lines


def _tidy(words):
    """The words of a scan → its lines, with what a scan does to units and decimal points put right."""
    lines = _despeck(ocr_fix(lines_from_words(words, _word_space(words))))
    _item_numbers(lines)
    try:
        _heading_words(lines)
        import page_words
        page_words.lost_points(lines)
        page_words.fix_units(lines)
    except Exception:  # noqa: BLE001
        pass
    return [ln for ln in lines if any(re.search(r'\w', c['t']) for c in ln['cells'])]


def _doubts(words):
    """[{'t', 'alt', 'y'}] — prices of the page its readings do not agree on."""
    out = []
    for t, tally, x0, y0, x1, y1 in getattr(words, 'unsure', ()) or ():
        alt = [q for q in sorted(tally, key=lambda q: -tally[q]) if q != t and re.search(r'\d', q)][:3]
        out.append({'t': t, 'alt': alt, 'y': round((y0 + y1) / 2, 1), 'x0': round(x0, 1)})
    return out


def _ocr_words(page, img=None, seconds=45.0):
    """Tesseract word boxes in PDF points, or [] when OCR is not installed."""
    try:
        import invoice_scanner
        if not invoice_scanner._tesseract_binary_ready():
            return []
    except Exception:
        pass
    try:
        import page_image
        good = _agreed_words(img if img is not None and img.mode == 'RGB' else page_image.raster(page), float(page.rect.width), seconds=seconds)
        if good:
            return good
    except Exception:  # noqa: BLE001
        pass
    scale = 3.0
    try:
        if img is None:
            img = _page_image(page, scale)
        else:
            img, scale = img.convert('L'), img.width / max(1.0, float(page.rect.width)) if page is not None else scale
        # V1C·13: a page scanned or photographed a little turned is straightened first, so a far column
        # (the unit, the remark) stays on its own row instead of sliding onto the next one
        try:
            import invoice_scanner
            img, _ = invoice_scanner._deskew(img)
        except Exception:
            pass
        # 1C27: white-on-colour headers and dot leaders, the same as a picture of a quotation
        try:
            img = _light_on_dark(img.convert('L'), tight=True)
        except Exception:
            pass
        img = _try_erase_leaders(img)
        img = _try_erase_rulings(img)   # 1C93: a ruled table's lines are not read as letters
        d = _image_data(img, '--psm 6')
        # V1B: a weak read (faint scan, coloured table headers) is read a second way and the clearer one kept
        conf, n = _mean_conf(d)
        if conf < 72 or n < 25:
            try:
                work, up = _prep_picture(img)
                d2 = _image_data(work, '--psm 4')
                conf2, n2 = _mean_conf(d2)
                if (conf2 - conf) > 4 and n2 >= n * .8:
                    k = 1.0 / up
                    d = dict(d2, left=[x * k for x in d2['left']], top=[x * k for x in d2['top']],
                             width=[x * k for x in d2['width']], height=[x * k for x in d2['height']])
            except Exception:
                pass
    except Exception:
        return []
    out = []
    for i, t in enumerate(d.get('text', [])):
        t = _clean(t)
        try:
            conf = float(d['conf'][i])
        except (TypeError, ValueError):
            conf = -1
        # V1C·13: Tesseract can be unsure of a plain word it read right ('Seal Fee' at 14): whole words stay
        # 1C93: and a well-formed amount ("1234.56" at 19 in a photographed total's box)
        if not t or (conf < 20 and not (conf >= 5 and (re.fullmatch(r"[A-Za-z][A-Za-z&'/-]{2,}", t)
                                                       or re.fullmatch(r'\d{1,3}(?:,\d{3})+\.\d{2}|\d{1,7}\.\d{2}', t)))
                     and not re.fullmatch(r'[\u2014\u2013-]?[A-Z]{1,5}[-/]?\d{5,}', t)):     # a reference ("QT26000001")
            continue
        t = re.sub(r'^[\u2014\u2013-](?=[A-Z]{1,5}[-/]?\d{5,}$)', '', t)
        x, y, w, hh = d['left'][i] / scale, d['top'][i] / scale, d['width'][i] / scale, d['height'][i] / scale
        out.append((x, y, x + w, y + hh, t))
    return out


def _runs(mask, length, vertical):
    """Pixels on straight runs of at least `length` set pixels (255) — table rulings. Pillow only (no numpy):
    doubling AND-shifts find the run starts, doubling OR-shifts paint the whole run back."""
    from PIL import Image, ImageChops
    w, h = mask.size

    def shift(im, d, back):
        out = Image.new('L', im.size, 0)
        if vertical:
            if back:
                out.paste(im.crop((0, 0, w, h - d)), (0, d))
            else:
                out.paste(im.crop((0, d, w, h)), (0, 0))
        else:
            if back:
                out.paste(im.crop((0, 0, w - d, h)), (d, 0))
            else:
                out.paste(im.crop((d, 0, w, h)), (0, 0))
        return out
    if length <= 1 or length >= (h if vertical else w):
        return Image.new('L', mask.size, 0)
    run, s = mask, 1
    while s * 2 <= length:
        run = ImageChops.darker(run, shift(run, s, False))
        s *= 2
    if length - s > 0:
        run = ImageChops.darker(run, shift(run, length - s, False))
    paint, s = run, 1
    while s * 2 <= length:
        paint = ImageChops.lighter(paint, shift(paint, s, True))
        s *= 2
    if length - s > 0:
        paint = ImageChops.lighter(paint, shift(paint, length - s, True))
    return paint


def _box_sides(dark, rule, maxlen):
    """1C93: dark pixels on a straight vertical run that meets a ruling both above and below within maxlen pixels — the
    short sides of a ruled box (a total's cell, a one-row table), too short to count as rulings on their own. Left behind
    they were read as letters ("I | 6% SST | l") and the number beside them was lost. Pillow only: R(p) ("a ruling above
    p, dark all the way") doubles like _runs — R2s(p) = Rs(p) or (Ds(p) and Rs(p - s))."""
    from PIL import Image, ImageChops
    w, h = dark.size

    def shift(im, d, down):
        out = Image.new('L', im.size, 0)
        if down:
            out.paste(im.crop((0, 0, w, h - d)), (0, d))      # out(y) = im(y - d)
        else:
            out.paste(im.crop((0, d, w, h)), (0, 0))          # out(y) = im(y + d)
        return out
    if maxlen < 2 or h < 4:
        return Image.new('L', dark.size, 0)
    reach = []
    for down in (True, False):
        r = ImageChops.darker(dark, shift(rule, 1, down))
        d, s = dark, 1
        while s < maxlen:
            r = ImageChops.lighter(r, ImageChops.darker(d, shift(r, s, down)))
            d = ImageChops.darker(d, shift(d, s, down))
            s *= 2
        reach.append(r)
    return ImageChops.darker(reach[0], reach[1])


def _erase_rulings(grey, thr=160, grow=3):
    """1C93: a scanned or photographed table's ruled lines turned white, the letters left as they are (grey, not made
    black-and-white: thin decimal points survive). Tesseract read the borders as letters ("1|Ocean", "[50.00") and lost
    whole rows of a ruled table; with the lines gone the same scan reads like the PDF's own text. A line is a straight run
    far longer than any letter: across, a sixth of a page column; down, more than a tall title letter."""
    from PIL import Image, ImageChops, ImageFilter
    g = grey.convert('L')
    dark = g.point(lambda v: 255 if v < thr else 0)
    th = max(18, int(g.width / 120))
    across = _runs(dark, th * 6, False)
    down = _runs(dark, max(th * 3, int(g.height * 0.035)), True)
    lines = ImageChops.lighter(across, down)
    if not lines.getbbox():
        return g, False
    # the short sides of boxes too — found on the dark core of the lines only: on a soft picture the light edge of a line
    # touches the letters beside it ("45.00" lost its 5)
    try:
        core = dark if thr <= 160 else g.point(lambda v: 255 if v < 160 else 0)
        lines = ImageChops.lighter(lines, _box_sides(core, across.filter(fast_filter.MaxFilter(3)), th * 8))
    except Exception:       # the long lines alone are still taken out
        pass
    lines = lines.filter(fast_filter.MaxFilter(grow))     # the soft edge of the line goes with it
    return Image.composite(Image.new('L', g.size, 255), g, lines), True


def _try_erase_rulings(img):
    try:
        return _erase_rulings(img)[0]
    except Exception:
        return img


def _prep_picture(img):
    """Pictures of quotations (e-mail screenshots, phone photos): coloured table headers have white text,
    and table rulings confuse OCR. Enlarge, turn light-on-dark areas around, binarise and remove long lines.
    V1C: Pillow only — works without numpy."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    img = img.convert('L')
    up = 1.0
    if img.width < 2400:
        up = min(3.0, 2400.0 / max(1, img.width))
        img = img.resize((int(img.width * up), int(img.height * up)), Image.LANCZOS)
    blur = img.filter(ImageFilter.BoxBlur(max(8, int(12 * up))))
    dark_bg = blur.point(lambda v: 255 if v < 110 else 0)
    a = Image.composite(ImageOps.invert(img), img, dark_bg)
    dark = a.point(lambda v: 255 if v < 150 else 0)
    th = int(22 * up)
    lines = ImageChops.lighter(_runs(dark, th * 3, True), _runs(dark, th * 8, False))
    dark = ImageChops.subtract(dark, lines)
    return ImageOps.invert(dark), up


def _light_on_dark(grey, tight=False):
    """White text on a coloured / dark band (table headers in e-mail screenshots) made dark on light, nothing else
    touched. Each pixel is compared with its own background (a median at quarter size, so text does not count and
    band edges stay sharp): on a white page that is the picture unchanged, on a dark band the text comes out dark.
    No thresholding, so decimal points and thin strokes survive."""
    from PIL import Image, ImageChops, ImageFilter, ImageOps
    W, H = grey.size
    if min(W, H) < 64:
        return grey
    bg = grey.reduce(4).filter(ImageFilter.MedianFilter(7))
    dark = bg.point(lambda v: 255 if v < 130 else 0)
    if dark.histogram()[255] < 0.004 * bg.width * bg.height:
        return grey
    # only wide bands (table headers, coloured title bars): a logo, a stamp or a QR code is left as it is
    dark = _runs(dark, max(8, int(dark.width * 0.25)), False)
    if not dark.getbbox():
        return grey
    # 1C23: close the gaps the white letters leave in a band (else a strip through the text stays dark), and take the
    # band colour from its darkest neighbourhood (the paint), not a median that the letters lighten
    dark = dark.filter(fast_filter.MaxFilter(7)).filter(fast_filter.MinFilter(7))
    paint = grey.reduce(4).filter(fast_filter.MinFilter(5)).filter(ImageFilter.MedianFilter(5))
    bg = Image.composite(paint, bg, dark)
    back = bg.resize((W, H), Image.BILINEAR)
    near = dark.filter(fast_filter.MaxFilter(5)).resize((W, H), Image.BILINEAR).point(lambda v: 255 if v >= 64 else 0)
    if tight:
        # 1C27 scanned PDF pages: only where the page really is dark (the band), not the white paper next to it — else the
        # band's edge turns into a thick black frame that Tesseract reads as a picture and skips the header inside it.
        # (Not for pictures: e-mail screenshots with light coloured bands read better the original way.)
        band = grey.point(lambda v: 255 if v < 170 else 0).filter(fast_filter.MaxFilter(9)).filter(fast_filter.MinFilter(9))
        near = ImageChops.darker(near, band)
    # 1C23: the text is stretched against its own band colour — white on green (grey 107) becomes black on white,
    # not mid-grey, so the section names ("Destination Charges (MYR) - Sibu") read as cleanly as black print
    diff = ImageChops.difference(grey, back)
    room = back.point(lambda v: max(40, 255 - v))
    from PIL import ImageMath
    ev = getattr(ImageMath, 'lambda_eval', None)
    if ev is not None:
        text = ev(lambda a: a['convert'](255 - a['min'](a['d'] * 255 / a['r'], 255), 'L'), d=diff, r=room)
    else:
        text = ImageMath.eval("convert(255 - min(d * 255 / r, 255), 'L')", d=diff, r=room)
    return Image.composite(text, grey, near)


def _flat(img):
    get = getattr(img, 'get_flattened_data', None)
    return list(get() if get else img.getdata())


# 1C27: price lists with dot leaders ("Seal Fee ........ RM 25.00")
def _only_dots(faint, x0, y0, x1, y1, h):
    """1D03: on a page fed a little crooked the letters without upper strokes ("ocumen" of "Documentation") also stand in the
    lower half of their line — and were wiped out as a dotted leader. Dots and dashes are low: every piece of the run, a line's
    height wide, has ink no higher than a third of the line."""
    n = tall = 0
    for a in range(x0, x1, max(4, h)):
        box = faint.crop((a, y0, min(x1, a + h), y1)).convert('L').getbbox()
        if box:
            n += 1
            tall += box[3] - box[1] > max(4, .3 * h)
    return n > 0 and tall <= .2 * n


def _erase_leaders(grey):
    """Dot leaders ("Seal Fee ........ RM 25.00") made white: Tesseract reads the dots as letters and glues them to the
    fee name ("S@aliFees cscpase"). A leader is a long stretch of a text line where every bit of ink sits at the foot
    of the line (dots / dashes) and nothing reaches up into the letters' height; a decimal point, a comma or an
    ellipsis is far too short to count."""
    from PIL import Image
    W, H = grey.size
    # leader dots are often printed light (and blur fades them): the cut-off sits between the paper and the darkest ink
    hist = grey.histogram(); total = sum(hist); acc = 0; dark = 0; paper = 255
    for v in range(256):
        acc += hist[v]
        if acc >= total * .005 and not dark: dark = v or 1
        if acc >= total * .5: paper = v; break
    cutoff = dark + .8 * max(20, paper - dark)
    faint = grey.point(lambda v: 255 if v < cutoff else 0).convert('F')
    rows = _flat(faint.resize((1, H), Image.BOX))
    bands, y = [], 0
    while y < H:
        if rows[y] > 0:
            y0 = y
            while y < H and rows[y] > 0: y += 1
            if y - y0 >= 8: bands.append((y0, y))
        y += 1
    out = grey.copy(); erased = 0
    if not bands: return out, 0
    usual = sorted(b - a for a, b in bands)[len(bands) // 2]
    for y0, y1 in bands:
        h = y1 - y0; cut = y0 + int(h * .55)
        if h > 1.6 * usual: continue      # two printed lines touching: not safe to judge
        up = _flat(faint.crop((0, y0, W, cut)).resize((W, 1), Image.BOX))
        lo = _flat(faint.crop((0, cut, W, y1)).resize((W, 1), Image.BOX))
        x = 0
        while x < W:
            if up[x] <= 20 and lo[x] > 0:
                # a run of columns with no ink above the foot: count separate blobs at the foot
                x0 = x; blobs = 0; last_ink = x; prev = False; inked = 0
                while x < W and up[x] <= 20 and x - last_ink <= h:
                    on = lo[x] > 0
                    if on and not prev: blobs += 1
                    if on: last_ink = x; inked += 1
                    prev = on; x += 1
                x1 = last_ink + 1
                # dots (6+), or dots blurred into one faint line: nothing printed reaches only the foot of a line for that long
                if (x1 - x0) >= 3 * h and (blobs >= 6 or inked >= .6 * (x1 - x0)) and _only_dots(faint, x0, y0, x1, y1, h):
                    out.paste(255, (x0, cut - 1, x1, y1 + 1)); erased += 1
            else:
                x += 1
    return out, erased


def _try_erase_leaders(w):
    try:
        return _erase_leaders(w)[0]
    except Exception:
        return w


def _ocr_image_words(img):
    """Word boxes for a picture (PIL image), scaled so the picture is a 600-point wide page."""
    try:
        import invoice_scanner
        if not invoice_scanner._tesseract_binary_ready():
            return [], 1.0
    except Exception:
        pass
    good = _agreed_words(img, 600.0, img.width * max(1.0, min(3.0, 2480.0 / max(1.0, img.width))) if img.width < 2000 else None)
    if good:
        return good, 600.0 / max(1, img.width)
    try:
        import pytesseract  # noqa: F401
        from PIL import Image
        # V1C: like a scanned PDF page — first the plain picture (grey, about 300 dpi for an A4 width), and only when
        # that read is weak the cleaned-up picture (coloured headers turned round, rulings removed); the clearer
        # read is kept. Pictures read only the cleaned-up way lost decimal points ("12.75" -> "1275").
        work = img.convert('L')
        if work.width < 2000:
            f = min(3.0, 2480.0 / max(1, work.width))
            work = work.resize((int(work.width * f), int(work.height * f)), Image.LANCZOS)
        work = _light_on_dark(work)
        try:
            import invoice_scanner
            work, _ = invoice_scanner._deskew(work)      # V1C·13: a photo taken a little turned is straightened
        except Exception:
            pass
        try:
            work, _ = _erase_leaders(work)
        except Exception:
            pass
        d = _image_data(work, '--psm 6')
        conf, n = _mean_conf(d)
        # 1C93: a picture with a ruled table (a photo of a printed quotation, a screenshot of a table) is read a second way
        # with its lines turned white — light grey screen lines too — and the clearer read is kept
        try:
            clear, found = _erase_rulings(work, thr=200, grow=5)
            if found:
                d2 = _image_data(clear, '--psm 6')
                conf2, n2 = _mean_conf(d2)
                if conf2 >= conf and n2 >= n * .9:
                    d, work, conf, n = d2, clear, conf2, n2
        except Exception:
            pass
        if conf < 72 or n < 25:
            try:
                alt, up = _prep_picture(img)
                d2 = _image_data(alt, '--psm 4')
                conf2, n2 = _mean_conf(d2)
                if (conf2 - conf) > 4 and n2 >= n * .8:
                    d, work = d2, alt
            except Exception:
                pass
    except Exception:
        return [], 1.0
    to_pt = 600.0 / max(1, work.width)
    out = []
    for i, t in enumerate(d.get('text', [])):
        t = _clean(t)
        try:
            conf = float(d['conf'][i])
        except (TypeError, ValueError):
            conf = -1
        # a low-confidence word is kept when it is a real word or number ("At cost" in a coloured cell)
        if not t or conf < 0 or (conf < 20 and (len(t) < 2 or not re.search(r'[A-Za-z0-9]{2}', t))):
            continue
        # a ruling, tick or smudge read as letters: far too wide for its height and length ("et" 2104 px wide)
        if conf < 40 and d['width'][i] > 1.3 * max(1, d['height'][i]) * max(1, len(t)):
            continue
        x, y, w, hh = d['left'][i] * to_pt, d['top'][i] * to_pt, d['width'][i] * to_pt, d['height'][i] * to_pt
        out.append((x, y, x + w, y + hh, t))
    return out, to_pt


def _words_from_data(d, work, page_width=600.0):
    to_pt = page_width / max(1, work.width)
    out = []
    for i, t in enumerate(d.get('text', [])):
        t = _clean(t)
        try:
            conf = float(d['conf'][i])
        except (TypeError, ValueError):
            conf = -1
        if not t or conf < 0 or (conf < 20 and (len(t) < 2 or not re.search(r'[A-Za-z0-9]{2}', t))):
            continue
        if conf < 40 and d['width'][i] > 1.3 * max(1, d['height'][i]) * max(1, len(t)):
            continue
        x, y, w, hh = d['left'][i] * to_pt, d['top'][i] * to_pt, d['width'][i] * to_pt, d['height'][i] * to_pt
        out.append((x, y, x + w, y + hh, t))
    return out


_AMOUNT = re.compile(r'\d[\d,]*[.,]\d{2}\b')


def _alternate_readings(img, page_width=600.0):
    """1C23: other ways to read the same quotation picture. OCR engines differ between PCs (Tesseract versions, its
    language files, Windows' own OCR): one engine loses a decimal point or a band of white-on-colour text that the next
    reads well. The reviewer's screen reads every version and keeps the one whose fees add up to the printed total."""
    from PIL import Image
    from concurrent.futures import ThreadPoolExecutor
    grey = img.convert('L')

    def big():
        f = min(4.5, 3600.0 / max(1, grey.width))
        w = grey.resize((int(grey.width * f), int(grey.height * f)), Image.LANCZOS) if f > 1.05 else grey
        w = _light_on_dark(w)
        w = _try_erase_leaders(w)
        return 'larger', _words_from_data(_image_data(w, '--psm 6'), w, page_width)

    def columns():
        w = grey
        if w.width < 2000:
            f = min(3.0, 2480.0 / max(1, w.width))
            w = w.resize((int(w.width * f), int(w.height * f)), Image.LANCZOS)
        w = _light_on_dark(w)
        w = _try_erase_leaders(w)
        return 'by column', _words_from_data(_image_data(w, '--psm 4'), w, page_width)

    def cleaned():
        w, _ = _prep_picture(img)
        return 'cleaned', _words_from_data(_image_data(w, '--psm 4'), w, page_width)

    out = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for fut in [pool.submit(fn) for fn in (big, columns, cleaned)]:
            try:
                label, words = fut.result(timeout=240)
            except Exception:
                continue
            if words:
                out.append({'label': label, 'lines': ocr_fix(lines_from_words(words))})
    return out


def _priced(words):
    return sum(1 for w in words if _AMOUNT.search(w[4])) >= 3 or sum(1 for w in words if re.search(r'\d{2}', w[4])) >= 6


def _keep_picture(img, page_width=600.0):
    """Keep the picture for a moment (database) so its extra readings can be made later; returns the reference."""
    import scan_parts
    buf = io.BytesIO()
    img.convert('RGB').save(buf, format='PNG')
    return scan_parts.keep_blob(buf.getvalue(), 'quote-picture' if page_width == 600.0 else 'quote-page:%.1f' % page_width)


def alternates_for(ref):
    """The three extra readings of a kept picture (see image_pages) or scanned PDF page (see pdf_pages)."""
    import scan_parts
    from PIL import Image
    blob, name = scan_parts.take_blob(ref, with_name=True)
    width = 600.0
    if str(name or '').startswith('quote-page:'):
        try:
            width = float(name.split(':', 1)[1])
        except ValueError:
            pass
    return _alternate_readings(Image.open(io.BytesIO(blob)), width)


# ── 1C87 · a scanned page read by Claude first; Tesseract only when Claude is not used ─────────────────────────────
_COPY_PRICE = re.compile(r'(?:RM|MYR|USD|SGD)?\s*-?\(?\d{1,3}(?:,\d{3})*\.\d{2}\)?|(?:RM|MYR|USD|SGD)\s*[\d,.]+', re.I)
_COPY_CODE = re.compile(r'[A-Z]{0,2}\s?\d{0,3}[a-z]?[.)]?|\([a-z\d]{1,3}\)|[ivx]{1,4}[.)]?', re.I)
_COPY_FIRST = re.compile(r'(?i)\s*(?:no\b|item\b|s/?n\b|sr\b|#|bil\b|code|ref|desc|particular|charge|service|fee|scope|butiran|perkara|keterangan|route|origin|from|dest|zone|port|location|lorry|vehicle|truck|type)')


_COPY_MONEY = re.compile(r'(?i)\b(?:rate|price|amount|amt|rm|myr|usd|sgd|unit|uom|qty|total|harga|jumlah|kadar|kuantiti)\b')


def _in_columns(head, rows):
    """1D08 · a table copied with its columns under each other (the spaces kept): a row with a cell left out has its figures under
    the heading they are printed under. Where the spaces tell nothing, the amount of a total or a discount is in the last money column.
    → True: a price stands under one of two currencies and the copy does not tell which."""
    n = len(head)
    short = [r for r in rows if len(r) < n]
    full = [r for r in rows if len(r) == n]
    if not short or any(c.get('at') is None for r in [head] + rows for c in r):
        return False

    def over(c):       # the headings this cell is printed under
        hits = [k for k, h in enumerate(head) if c['at'][0] < h['at'][1] and h['at'][0] < c['at'][1]]
        return hits[0] if len(hits) == 1 else None
    wide = sum(any(b['at'][0] - a['at'][1] >= 5 for a, b in zip(r, r[1:])) for r in short)
    if full and all(over(c) in (k, None) for r in full for k, c in enumerate(r)) and sum(over(c) is None for r in full for c in r) <= len(full) * n * .1 \
            or not full and wide * 2 > len(short) and all(over(c) is not None for r in short for c in r):
        for r in short:
            to = [over(c) for c in r]
            if None not in to and len(set(to)) == len(to):
                for c, k in zip(r, to):
                    c['x0'], c['x1'] = k * 10, k * 10 + 9
        return False
    money = [k for k in range(n) if sum(bool(_COPY_PRICE.fullmatch(r[k]['t'])) for r in full) * 2 > len(full)]
    if money:
        for r in short:
            if len(r) == 2 and _COPY_PRICE.fullmatch(r[1]['t']) and re.search(r'(?i)total|discount|rebate|jumlah|diskaun|\bsst\b|\btax\b', r[0]['t']):
                r[1]['x0'], r[1]['x1'] = money[-1] * 10, money[-1] * 10 + 9
    # a price under one of two currencies, and nothing says which
    of = {('MYR' if re.search(r'(?i)\bRM\b|MYR', h['t']) else m.group(0).upper()) for h in head for m in [re.search(r'(?i)\b(?:RM|MYR|USD|SGD|EUR|CNY|JPY|GBP|AUD|THB|IDR)\b', h['t'])] if m}
    return len(of) > 1 and any(sum(bool(_COPY_PRICE.fullmatch(c['t'])) for c in r) == 1 and not re.search(r'(?i)RM|MYR|USD|SGD', ' '.join(c['t'] for c in r)) for r in short)


def _under_heads(lines, lost=None):
    """1D08 · in a copied page the columns are only counted: a heading row with one cell less than the rows under it (nothing is
    printed over the item numbers, or over the names) stands one place to the right."""
    for i, ln in enumerate(lines):
        cells = ln['cells']
        n = len(cells)
        if not 2 <= n <= 9 or any(_COPY_PRICE.fullmatch(c['t']) for c in cells) or any(len(c['t']) > 40 for c in cells) or any(':' in c['t'] for c in cells) \
                or cells[-1]['x0'] != (n - 1) * 10:
            continue
        rows = []
        for r in lines[i + 1:i + 60]:
            c = r['cells']
            if any(_COPY_PRICE.fullmatch(x['t']) for x in c):
                rows.append(c)
            elif len(c) >= 3 and not rows and r is not lines[i + 1] and not any(_COPY_PRICE.fullmatch(x['t']) for x in c):
                break
        if _in_columns(cells, rows) and lost is not None:
            lost.append(i)
        rows = [c for c in rows if len(c) >= n]
        full = [c for c in rows if len(c) == n + 1 and c[-1]['x0'] == n * 10]
        if len(full) < 1 or len(full) * 2 < len(rows):
            continue
        coded = bool(_COPY_MONEY.search(' '.join(c['t'] for c in cells))) and sum(bool(_COPY_CODE.fullmatch(c[0]['t'])) for c in full) == len(full) and not re.match(r'(?i)\s*(?:no\b|item\b|s/?n\b|sr\b|#|bil\b|code)', cells[0]['t'])
        named = not any(_COPY_CODE.fullmatch(c[0]['t']) for c in full) and not _COPY_FIRST.match(cells[0]['t']) and not _COPY_PRICE.fullmatch(full[0][0]['t'])
        if coded or named:
            for c in cells:
                c['x0'] += 10
                c['x1'] += 10
            if coded:
                cells.insert(0, {'t': 'No', 'x0': 0, 'x1': 9})


def text_lines(text, lost=None):
    """Claude's transcription → lines of cells (columns are 3+ spaces or a tab apart; the column number is the
    position, as for a pasted text or an Excel sheet)."""
    out = []
    for i, raw in enumerate(str(text or '').replace('\r', '').split('\n')):
        raw = raw.replace('\t', '    ').strip()
        if not raw or re.fullmatch(r'\|?[\s:|+-]*-{2,}[\s:|+-]*\|?', raw):      # 1D08: and the rule of a markdown table
            continue
        # 1D08: a table copied with bars between its columns, a cell left empty between two bars keeps its place
        bars = raw.count('|') >= 2
        parts = re.split(r'\s*\|\s*', raw.strip('|') if raw[0] == '|' == raw[-1] else raw) if bars else re.split(r'\s{3,}', raw)
        cells, at = [], 0
        bars = bars or any(re.fullmatch(r'\s*[-\u2013\u2014]\s*', q) for q in parts)      # nothing left out: every cell has its place
        for j, part in enumerate(parts):
            at = max(at, raw.find(part, at)) if part else at
            t = _clean(re.sub(r'^\*\*(.+?)\*\*$', r'\1', part.strip()))
            if t and not (len(parts) > 1 and re.fullmatch(r'[-\u2013\u2014]', t)):       # 1D08: "-" stands for an empty cell in the copy
                cells.append({'t': t, 'x0': j * 10, 'x1': j * 10 + 9, 'at': None if bars else (at, at + len(part))})
            at += len(part)
        if cells:
            out.append({'y': i * 11, 'cells': cells})          # 1D08: a line's height, as on a printed page
    _under_heads(out, lost)
    for ln in out:
        for c in ln['cells']:
            c.pop('at', None)
    return out[:MAX_LINES_PER_PAGE]


def _ai_reader():
    """ai_page_reader when Claude reads scanned pages now (set up, not paused, pages left this month), else None."""
    if os.environ.get('BM_QUOTE_AI_PAGES', '1') == '0':
        return None
    try:
        import ai_page_reader as apr
        if apr.enabled() and not apr._paused() and apr.used_this_month() < apr._limit():
            return apr
    except Exception:  # noqa: BLE001
        pass
    return None


def _png_of_image(img, longest=1800):
    import ai_page_reader
    return ai_page_reader.encode(img)            # 1D03: as large as the model can see it (small print was read a size smaller)


def _ai_read(apr, png):
    """{'lines', 'model'} from Claude, or {'why'} when Claude gave no reading (Tesseract reads the page then). The
    reason is taken in the thread that asked (ai_page_reader keeps it per thread)."""
    if not png:
        return {'why': 'no page picture'}
    try:
        text = apr.transcribe(png, 1)
    except Exception as e:  # noqa: BLE001
        return {'why': type(e).__name__}
    if text is None:
        try:
            why = (getattr(apr.LAST, 'why', '') or '')[:120]
        except Exception:  # noqa: BLE001
            why = ''
        return {'why': why or 'no answer'}
    lost, tier = [], 1
    lines = text_lines(text, lost)
    if lost:                       # 1D08: a column left out of the copy, the currency of a price with it: the stronger model copies the page once
        try:
            again, gone = apr.transcribe(png, 2) if apr.model(2) else None, []
        except Exception:  # noqa: BLE001
            again = None
        if again is not None:
            again = text_lines(again, gone)
        if again and not gone:
            lines, tier = again, 2
        else:
            return {'why': 'the columns of the table could not be told apart'}
    return {'lines': lines, 'model': apr.model(tier)}

def image_pages(blob, name='picture', ai=True):
    from PIL import Image, ImageOps
    img = Image.open(io.BytesIO(blob))
    try:
        img.seek(0)
    except Exception:
        pass
    try:  # phone photos: the way the camera held it (EXIF orientation), so the lines run left to right
        # 1D03: and the sheet alone out of a photo of a desk, its shadow lightened, a crooked or turned one straightened
        import page_image
        img = page_image.picture(img)
    except Exception:
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass
    try:  # V1C·13: the page that sent the picture shows "OCR"
        import scan_progress as _sp
        _sp.tell('ocr', 0, 1)
    except Exception:
        pass
    apr = _ai_reader() if ai else None
    if apr:
        try:
            got = _ai_read(apr, _png_of_image(img))
        except Exception as e:  # noqa: BLE001
            got = {'why': type(e).__name__}
        if 'lines' in got:
            return {'pages': [{'page': 1, 'sheet': _clean(name)[:60], 'ocr': True, 'aiRead': True, 'aiModel': got['model'],
                               'width': 600, 'lines': got['lines'], 'noText': not got['lines']}], 'pageCount': 1, 'truncated': False}
        why = got['why']
    else:
        why = ''
    words, _ = _ocr_image_words(img)
    page = {'page': 1, 'sheet': _clean(name)[:60], 'ocr': True, 'width': 600, 'lines': _tidy(words), 'noText': not words}
    if _doubts(words):
        page['doubts'] = _doubts(words)
    if getattr(words, 'blur', False):
        page['blur'] = True
    if why:
        page['aiWhy'] = why
    # 1C23: a picture with prices on it (a quotation table) is read in more ways — see _alternate_readings
    if _priced(words) and not getattr(ONCE, 'on', False):
        if os.environ.get('BM_HOSTED') == '1':
            # 1C26 cloud (one CPU): the three extra readings are made only when the page finds that the normal reading
            # does not add up to the printed total (quotation_workbench.js asks /supplier-quote/alternates)
            try:
                page['alternatesLater'] = _keep_picture(img)
            except Exception:
                page['alternates'] = _alternate_readings(img)
        else:
            try:
                page['alternates'] = _alternate_readings(img)
            except Exception:
                page['alternates'] = []
    return {'pages': [page], 'pageCount': 1, 'truncated': False}


ONCE = threading.local()       # 1D38: ONCE.on — this thread only compares prices: the other ways of reading a page are for the workbench


def pdf_pages(blob, ocr=True, ai=True):
    import pymupdf as fitz
    pages = []
    try:  # V1C·13: live progress for the page that sent the quotation ("2 of 5 pages read")
        import scan_progress as _sp
        job = _sp.current()
    except Exception:
        _sp = job = None
    with fitz.open(stream=blob, filetype='pdf') as pdf:
        total = len(pdf)
        if _sp:
            _sp.tell_job(job, 'reading', 0, min(total, MAX_PAGES))
        todo, kept = [], []
        for i, page in enumerate(pdf):
            if i >= MAX_PAGES:
                break
            import page_grid
            page = page_grid.standing(page)                                # 1D43: a typed page lying on its side
            words = [w for w in page.get_text('words') if _clean(w[4])]
            struck = page_grid.strikes(page) if words else []
            words = page_grid.without(words, struck)                       # 1D43: an old price crossed out is no price
            need = sum(len(_clean(w[4])) for w in words) < 25 and ocr
            bare = ocr and bool(words) and sum(len(_clean(w[4])) for w in words) < 80 and not page_grid.pictures(page)
            if bare:
                need = False                                                # 1D43: the last page with only "Yours faithfully" is no scan
            if not need and ocr and words and not bare:
                # 1D03: a scanner's own invisible reading laid over the picture, or a font whose letters come out wrong: read as a scan
                try:
                    import page_cells
                    if not page_cells.genuine(page, page.get_text('text')) and page_cells.pictured(page):
                        need, words = True, []
                except Exception:
                    pass
            pages.append({'page': i + 1, 'ocr': False, 'width': round(float(page.rect.width), 1),
                          'lines': lines_from_words(words, uprights=_uprights(page) if words and not need else ()), 'noText': not words})
            if words and not need:
                try:  # 1D43: a ruled table by its lines: the second way to read it (quote_text_read.exact_look)
                    ruled = page_grid.lines(page, words, pages[-1]['lines'])
                    if ruled:
                        pages[-1]['ruled'] = ruled
                except Exception:  # noqa: BLE001
                    pass
                try:
                    near = page_grid.bands(page, words, pages[-1]['lines'])      # … and one without boxes by what stands close together
                    if near:
                        pages[-1]['near'] = near
                except Exception:  # noqa: BLE001
                    pass
            if need:
                try:  # 1D03: scanned sideways, upside down or crooked, a photo: put right before anyone reads it
                    import page_image
                    page, keep = page_image.upright(page)
                    if keep is not None:
                        kept.append(keep)
                        pages[-1]['width'] = round(float(page.rect.width), 1)
                except Exception:
                    pass
                todo.append((len(pages) - 1, page))
        # 1C87: Claude reads the scanned pages first (several at a time — the server only waits); a page Claude gave
        # no reading for goes on to Tesseract below
        apr = _ai_reader() if todo and ai else None
        if apr:
            pngs = []
            for _, page in todo:
                try:
                    pngs.append(apr.prepare(page))
                except Exception:  # noqa: BLE001
                    pngs.append(None)
            from concurrent.futures import ThreadPoolExecutor
            import pdf_turn
            with pdf_turn.away(), ThreadPoolExecutor(max_workers=max(1, min(4, len(todo)))) as pool:      # 1D10: others may read their PDF meanwhile
                got = list(pool.map(lambda png: _ai_read(apr, png), pngs))
            rest = []
            for (k, page), g in zip(todo, got):
                if 'lines' not in g:
                    pages[k]['aiWhy'] = g['why']
                    rest.append((k, page))
                    continue
                pages[k].update({'ocr': True, 'aiRead': True, 'aiModel': g['model'], 'lines': g['lines'], 'noText': not g['lines']})
            if _sp:
                _sp.tell_job(job, 'ocr', len(pages) - len(rest), len(pages))
            todo = rest
        # V1B: scanned pages are read side by side (each page is its own Tesseract process)
        if todo:
            import os
            from concurrent.futures import ThreadPoolExecutor
            # pictures are made one page at a time (the PDF library is not shared between threads); OCR in parallel
            done = [len(pages) - len(todo)]
            import threading
            lock = threading.Lock()

            def tick():
                with lock:
                    done[0] += 1
                    if _sp:
                        _sp.tell_job(job, 'ocr', done[0], len(pages))
            if _sp:
                _sp.tell_job(job, 'ocr', done[0], len(pages))
            if len(todo) == 1:
                results = [_ocr_words(todo[0][1])]
                tick()
            else:
                imgs = []
                for _, page in todo:
                    try:
                        import page_image
                        imgs.append(page_image.raster(page))
                    except Exception:
                        imgs.append(None)
                import types
                import ocr_timeouts
                import pdf_turn
                flat = [types.SimpleNamespace(rect=types.SimpleNamespace(width=float(p.rect.width))) for _, p in todo]      # all that is asked of a page once its picture is made
                halt = getattr(ocr_timeouts.HALT, 'now', None)
                # (1D38: the pictures are made: others may read their PDF meanwhile — three photographed pages held everybody up for half a minute)
                import side_by_side
                n_ = max(1, min(4, os.cpu_count() or 2, len(todo)))
                with pdf_turn.away(), side_by_side.busy(n_ - 1), ThreadPoolExecutor(max_workers=n_) as pool:
                    def one(pi):
                        ocr_timeouts.HALT.now = halt
                        try:
                            # (many pages: fewer readings of each, the whole quotation within two minutes)
                            return _ocr_words(pi[0], pi[1], max(6.0, 80.0 / len(todo))) if pi[1] is not None else []
                        finally:
                            tick()
                    results = list(pool.map(one, zip(flat, imgs)))
            for (k, _), words in zip(todo, results):
                if words:
                    pages[k].update({'ocr': True, 'lines': _tidy(words), 'noText': False})
                    if _doubts(words):
                        pages[k]['doubts'] = _doubts(words)
                    if getattr(words, 'blur', False):
                        pages[k]['blur'] = True
            # 1C27: a scanned quotation page with prices is read in more ways too, like a picture (see image_pages)
            for (k, page), words in zip(todo, results):
                if not words or not _priced(words) or getattr(ONCE, 'on', False):
                    continue
                try:
                    img = _page_image(page)
                    width = pages[k]['width']
                    if os.environ.get('BM_HOSTED') == '1':
                        pages[k]['alternatesLater'] = _keep_picture(img, width)
                    elif len(todo) <= 3:
                        pages[k]['alternates'] = _alternate_readings(img, width)
                except Exception:
                    pass
    return {'pages': pages, 'pageCount': total, 'truncated': total > MAX_PAGES}


def sheet_pages(sheets):
    """[(name, rows)] from Excel / CSV → the same page shape; the column number is the position."""
    pages = []
    import cell_lines
    import sheet_cells
    for n, (name, rows) in enumerate(sheets[:MAX_PAGES]):
        lines, rows, more = [], sheet_cells.as_prices(rows), 0
        for r_i, row in enumerate(rows[:MAX_LINES_PER_PAGE]):
            # 1D45: a row of tall cells, the prices one under the other in one of them: as many rows as lines
            each = cell_lines.split([str(v).split('\n') if isinstance(v, str) else [''] if v is None else [_clean(v)] for v in row]) if any(isinstance(v, str) and '\n' in v for v in row or []) else None
            if each:
                for k, part in enumerate(each):
                    cells = [{'t': _clean(v), 'x0': c_i * 10, 'x1': c_i * 10 + 9} for c_i, v in enumerate(part) if _clean(v)]
                    if cells:
                        lines.append({'y': (r_i + more + k) * 11, 'cells': cells})
                more += len(each) - 1
                continue
            cells = []
            for c_i, v in enumerate(row or []):
                if v is None:
                    continue
                if isinstance(v, float) and v.is_integer() and abs(v) < 1e12:
                    v = int(v)
                t = _clean(v.isoformat()[:10] if hasattr(v, 'isoformat') else v)
                if t:
                    cells.append({'t': t, 'x0': c_i * 10, 'x1': c_i * 10 + 9})
            if cells:
                lines.append({'y': (r_i + more) * 11, 'cells': cells})          # 1D07: a row's height, as on a printed page (a row left empty is a gap)
        pages.append({'page': n + 1, 'sheet': _clean(name)[:60], 'ocr': False, 'width': 400, 'lines': lines, 'noText': not lines})
    return {'pages': pages, 'pageCount': len(sheets), 'truncated': len(sheets) > MAX_PAGES}
