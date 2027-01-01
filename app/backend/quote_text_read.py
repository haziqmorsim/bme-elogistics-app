"""BoilerMech 1C87 · a supplier's quotation read from its own printed text, without AI — on the server.

The Quote records scan asks the AI first (ai_quote_read.read_record). When the AI is not set up, its allowance is used
or it does not answer, the quotation is read here from the lines and cells of its pages (supplier_document_import /
quote_pages: PDF text, Excel cells, OCR of a picture, an Outlook e-mail and its attachments), as quotations are written:

  · the fee tables — whatever their columns are called (Description / Particulars / Perkara, Qty, Unit / Per / Basis,
    Rate / Unit price / Caj, Amount / Jumlah, Remarks, SST), read by what each cell says (a price, "per trip", "x 2",
    "at cost", "FOC", "12%"), under their headings ("B. Origin charges — Port A", "Destination charges (MYR)");
  · fees written as text ("10-wheeler lorry (20 tonnes): RM 1,850.00 per trip", Malay too: "RM 1,200.00 sehala");
  · what quotations say without a line of their own: fees included or free ("Documentation: Included", "Tol: termasuk"),
    prices that include other fees ("inclusive of THC, B/L fee …"), charges in the notes and terms ("storage after 3 free
    days RM 45 per day" — only if incurred, from the terms), what is not included ("Excluding: duties & taxes …"),
    percentages ("BAF 12% of ocean freight"), alternatives ("Option B" when the total is for option A);
  · the totals as printed (before SST, SST, total) — then ai_quote_read.reconcile() checks the fees against them exactly
    as it checks the AI's reading — and the supplier, quotation no., date, validity, route, cargo, mode and SST rate.

    read(blob, name) -> {'record': {...}, 'sha': str, 'readBy': 'text', 'seconds': float}
    reading(doc)     -> the same JSON shape the AI answers (ai_quote_read.PROMPT_RECORD), from an extracted document
Nothing is stored. Synthetic examples only in comments and tests."""
import hashlib
import re
import time

import quote_prose as QP
import quote_sizes as QZ

_F = re.I
NUM = r'(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)'
CUR = r'RM|MYR|USD|US\$|SGD|S\$|EUR|€|CNY|RMB|IDR|THB|BND|VND|PHP|JPY|KRW|TWD|HKD|INR|AUD|GBP|AED|PGK|LAK|KHR|MMK'
_CUR = {'RM': 'MYR', 'MYR': 'MYR', 'USD': 'USD', 'US$': 'USD', 'SGD': 'SGD', 'S$': 'SGD', 'EUR': 'EUR', '€': 'EUR', 'CNY': 'CNY',
        'RMB': 'CNY', **{k: k for k in 'IDR THB BND VND PHP JPY KRW TWD HKD INR AUD GBP AED PGK LAK KHR MMK'.split()}}
MONEY = re.compile(rf'(?<![\w.,])(?:(?P<cur>{CUR})\s*)?(?P<num>{NUM})(?![\w%])(?!\s*%)', _F)
PCT = re.compile(rf'(?<![\w.,])(?P<num>{NUM})\s*%', _F)

# 1D41 · rupiah as they are written: "RP40 Juta per B/L" (40 million), "Rp 1,5 jt", "Rp. 750 ribu", "Rp 40.000.000,-" → "IDR 40,000,000"
_RP = re.compile(r'(?<![\w])(?:rp\.?|idr)\s*(?P<n>\d[\d.,]*\d|\d)(?:\s*(?P<w>juta|jt|million|mio|mil|ribu|rb|milyar|miliar|billion)\b)?(?:\s*,?\s*-(?!\d))?', _F)
_RP_WORD = {'juta': 1e6, 'jt': 1e6, 'million': 1e6, 'mio': 1e6, 'mil': 1e6, 'ribu': 1e3, 'rb': 1e3, 'milyar': 1e9, 'miliar': 1e9, 'billion': 1e9}


# 1D52: "RM 12 500.00" is twelve thousand five hundred, not RM 12 and RM 500
_WIDE = re.compile(r'(?<=(?:RM|YR|SD|GD|S\$|UR) )[1-9]\d{0,2}(?: \d{3})+(?=\.\d\d(?!\d))', _F)


def rupiah(text):
    """The rupiah amounts of a text written the way the rest of the reading knows. Dots are thousands in Indonesia, a comma the decimals."""
    def one(m):
        t, w = m.group('n'), (m.group('w') or '').lower()
        if w:
            v = float(t.replace(',', '.')) if re.fullmatch(r'\d+(?:[.,]\d{1,2})?', t) else float(re.sub(r'[.,]', '', t))
            v *= _RP_WORD[w]
        elif re.fullmatch(r'\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?', t):
            v = float(t.replace('.', '').replace(',', '.'))
        elif re.fullmatch(r'\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?', t):
            v = float(t.replace(',', ''))
        else:
            return m.group(0)
        return 'IDR ' + (format(v, ',.0f') if v == int(v) else format(v, ',.2f'))
    t = str(text or '')
    t = _WIDE.sub(lambda m: m.group(0).replace(' ', ','), t) if '.' in t else t
    return _RP.sub(one, t) if re.search(r'\brp|\bidr', t, _F) else t

# ── units: the unit cell, "per …", "/ …", and Malay ───────────────────────────────────────────────────────────────────
UNIT_WORDS = [
    ('W/M', r'\bw\s*/\s*m\b|\bwm\b|(?:^|\bper\s+|/\s*)w[il1|]m\b|\br\s*/\s*t\b|\brt\b|\bfrt\b|revenue\s+ton(?:ne)?|\b(?:m3|cbm)\s*/\s*(?:mt|ton|tonne)\b|(?:m3|cbm)\s+or\s+(?:mt|ton|tonne|1,?000\s*kgs?)|whichever\s+is\s+(?:higher|greater|more)'),
    ('CBM', r'\bcbm\b|\bm3\b|m³|cubic\s+met(?:er|re)'),
    ('KG', r'\bkgs?\b|\bkilo(?:gram)?s?\b'),
    ('BL', r'\bb\s*/\s*l\b|\bbl\b|\bhbl\b|\bmbl\b|bill\s+of\s+lading|\bawb\b|air\s*way\s*bill'),
    ('CONT', r'\bcontainers?\b|\bcntrs?\b|\bctnrs?\b|\bctrs?\b|\bcont\b|\bboxe?s?\b|\bteu\b|\bfeu\b|\b(?:20|40|45)\s*\'?\s*(?:ft|gp|dc|dv|hc|hq|fr|ot|rf)\b|\b(?:20|40|45)\s*\'|\bkontena\b'),
    ('TRIP', r'\btrips?\b|\bsehala\b|\bsetrip\b|\bone\s+way\b|\bper\s+way\b|^\W*ways?\W*$|\blorry\b|\btruck\b|\btrailer\b|\bdelivery\b|\bmove\b|\bperjalanan\b'),
    ('DAY', r'\bdays?\b|\bhari\b|\bsehari\b|\bdaily\b'),
    ('HOUR', r'\bhours?\b|\bhrs?\b|\bjam\b|\bsejam\b|\bhourly\b'),
    ('SHPT', r'\bshipments?\b|\bshpt\b|\bshipme\w*|\bconsignments?\b|\bjobs?\b|\bpenghantaran\b'),
    ('SET', r'\bsets?\b|\bdeclarations?\b|\bpermits?\b|\bborang\b|\bforms?\b|\bentry\b|\bentries\b|\bdocuments?\b'),
    ('LOT', r'\blots?\b|lump\s*-?\s*sum|\bl\s*/\s*s\b|(?:^|[/\s])l\.?s\.?\W*$|\bpakej\b|\bpackage\s+price\b'),
    ('TON', r'\btons?\b|\btonnes?\b|\bmt\b|\btan\b'),
    ('UNIT', r'\bunits?\b|\bnos?\b|\bpcs?\b|\bpce\b|\bpieces?\b|\beach\b|\bpackages?\b|\bpallets?\b|\bcases?\b|\bcrates?\b|\bcartons?\b|\bperson\b|\borang\b|\bworkers?\b'),
    ('TXN', r'\btransactions?\b|\btransa\w*|\btxn\b'),
]
_UNIT_RX = [(u, re.compile(p, _F)) for u, p in UNIT_WORDS]
_PER = re.compile(r'(?:\bper\b|/|\beach\b|\bsetiap\b|\bse(?=hala|hari|jam|trip\b))\s*(?P<w>[^,;()]{1,40})', _F)


def unit_in(text, prose=False):
    """The unit a cell or a phrase says: "per W/M per day" -> W/M, "per container" -> CONT, "lump sum" -> LOT,
    "sehala" -> TRIP. prose: only after "per" / "/" (a lorry size "3 ton" in a description is not a unit)."""
    t = str(text or '')
    if not t.strip():
        return ''
    if re.search(r'%|\bpercent\b|\bperatus\b', t, _F):
        return '%'
    if re.search(r'lump\s*-?\s*sum|\blumpsum\b|\bpakej\b', t, _F):
        return 'LOT'
    if re.search(r'\bsehala\b|\bsetrip\b', t, _F):
        return 'TRIP'
    if re.search(r'\bsejam\b', t, _F):
        return 'HOUR'
    if re.search(r'\bsehari\b', t, _F):
        return 'DAY'
    zones = [m.group('w') for m in _PER.finditer(t)] if prose else [t]
    for z in zones:
        best = None
        for u, rx in _UNIT_RX:
            m = rx.search(z)
            if m and (best is None or m.start() < best[1]):
                best = (u, m.start())
        if best:
            return best[0]
    return ''


_MONTHS = r'jan|feb|mar(?!k)|apr|may\b|mei\b|jun|jul|aug|ogos|sep|oct|okt|nov|dec|dis'


def money(text):
    """[(currency or '', value, start, end)] of the amounts written in a text (not percentages, not years in dates)."""
    out = []
    t = str(text or '')
    for m in MONEY.finditer(t):
        raw = m.group('num')
        cur = _CUR.get((m.group('cur') or '').upper(), '') if m.group('cur') else ''
        try:
            v = float(raw.replace(',', ''))
        except ValueError:
            continue
        # a date, a phone number, a year or a reference — not a price
        around = t[max(0, m.start() - 2):m.end() + 2]
        if re.search(r'\d[/\-]\d|\d[/\-]$|^[/\-]', around) and not cur:
            continue
        if not cur and re.fullmatch(r'\d{1,2}', raw) and re.match(r'(?:st|nd|rd|th)?[\s\-]*(?:%s)' % _MONTHS, t[m.end():], _F):
            continue                                                            # 1D12: "19 October 2026"
        if not cur and '.' not in raw and ',' not in raw and (len(raw) >= 5 or re.match(r'(19|20)\d\d$', raw)):
            continue
        end = m.end()
        # a date ("21.09.26", with or without a currency before it); a weight or a size ("402.00 KG", "1.00 CBM")
        if re.match(r'\.\d{2,4}\b', t[end:]) or not cur and re.match(r'\s*(?:kgs?|kilos?|cbm|m3|m³|cm|mm|metres?|meters?|tons?|tonnes?|mt|pcs|pkgs?|packages?|cases?'
                                                                     r'|cartons?|pallets?|units?|nos?|ft|feet|days?|hours?|hrs?|trips?|km)\b', t[end:], _F):
            continue
        if not cur:
            after = re.match(r'\s*(' + CUR + r')\b', t[end:], _F)
            if after:
                cur, end = _CUR.get(after.group(1).upper(), ''), end + after.end()
        if re.search(r'(?:^|[\s:=(])[-−–]$', t[max(0, m.start() - 3):m.start()]) or re.fullmatch(r'\W*[-−–]\s*', t[:m.start()]) or (t[max(0, m.start() - 1):m.start()] == '(' and t[m.end():m.end() + 1] == ')'):
            v = -v                    # a deduction: "-200.00", "(200.00)"
        out.append((cur, v, m.start(), end))
    return out


def ocr_number(t):
    """OCR of a price: "2 105 00" is 2,105.00 and "790 00" is 790.00 (the dot and comma read as spaces); "1.10000" is
    1,100.00 (the comma read as a dot, the dot lost)."""
    s = str(t or '').strip()
    m = re.fullmatch(r'(\d{1,3}(?: \d{3})*) (\d{2})', s)
    if m:
        return float(m.group(1).replace(' ', '') + '.' + m.group(2))
    m = re.fullmatch(r'(\d{1,3})[.,](\d{3})(\d{2})', s)
    if m:
        return float(m.group(1) + m.group(2) + '.' + m.group(3))
    return None


# ── conditions: included / free, at cost, to be advised, only if incurred ───────────────────────────────────────────
C_INCL = re.compile(r'\b(?:(?<!not )(?<!not be )included|(?<!not )inclusive|incl(?=\s*$)|f\.?o\.?c|free\s+of\s+charge|waived|absorbed|no\s+charge|n\s*/\s*c'
                    r'|(?<!tidak )termasuk(?:\s+dalam\s+(?:harga|caj|kadar))?|percuma|tiada\s+caj)\b|\bincl\.\s*$|\bf\.o\.c\.', _F)
C_COST = re.compile(r'\bat\s+cost\b|\bas\s+per\s+(?:(?:the\s+)?(?:official|customs?|original|actual|port|supplier)(?:.?s)?\s+)?(?:receipts?|actual|invoice|bills?)\b|\bactual\s+cost\b|\bdisbursement\b|\breimburs\w*'
                    r'|mengikut\s+resit|kos\s+sebenar|\bpass[\s-]*through\b|\bat\s+actual\b'
                    r"|\bfor\s+(?:the\s+)?(?:consignee|shipper|customer|client|buyer|receiver|your)(?:'s|’s|s)?\s+(?:own\s+)?account\b|\bto\s+be\s+borne\s+by\b"
                    r'|\bas\s+per\s+(?:the\s+)?(?:shipping\s+lines?|carriers?|liners?|port|terminal|airlines?|authorit\w+|government)\b', _F)
C_TBA = re.compile(r'\btba\b|\btbc\b|to\s+be\s+(?:advised|confirmed|quoted)|subject\s+to\s+(?:quotation|confirmation)|price\s+on\s+request|\bpoa\b'
                   r'|akan\s+dimaklumkan|upon\s+request|as\s+per\s+request|on\s+request', _F)
C_IF = re.compile(r'\bif\s+(?:requir\w*|incur\w*|applicable|any|needed|necessary|requested|occur\w*)\b|\bwhen\s+(?:required|applicable|needed|incurred)\b'
                  r'|\boptional\b|\bwhere\s+applicable\b|\bshould\s+\w+\s+be\s+required\b|\bjika\s+(?:perlu|ada|berkenaan|diperlukan)\b|\bsekiranya\b'
                  r'|\bif\s+\w+\s+(?:is|are)\s+required\b|\bapplicable\s+if\b|\bonly\s+when\b|\bupon\s+(?:request|requirement)\b', _F)
# a charge for time or extra work after a free period ("thereafter RM 80 per hour") is charged only if it happens
C_AFTER = re.compile(r'\b(?:thereafter|after|exceeding|beyond|above|selepas|melebihi|free\s+(?:time|days?|hours?|storage)|first\s+\d+\s+(?:hours?|days?)\s+(?:are\s+)?free)\b', _F)
MANDATORY = re.compile(r'\b(?:applies|apply|applicable|charged|levied|imposed|payable)\s+(?:to|on|for)\s+(?:all|every|each)\b|\bmandatory\b|\bcompulsory\b'
                       r'|\bwajib\b|\bon\s+(?:all|every|each)\s+(?:shipments?|bookings?|containers?|consignments?|orders?)\b', _F)
TIMED = re.compile(r'storage|detention|demurrage|waiting|standby|stand-by|overtime|over\s*time|overnight|menunggu|simpanan|lebih\s+masa|re-?delivery|cancel|overweight|over-?dimension', _F)


def cond_of(text, has_price):
    t = str(text or '')
    if C_TBA.search(t) and not has_price:
        return 'tba'
    if C_COST.search(t) and not has_price:
        return 'cost'
    if C_INCL.search(t) and not has_price:
        return 'incl'
    if C_IF.search(t):
        return 'if'
    if has_price and C_COST.search(t):
        return 'cost'
    return ''


# ── the row model ───────────────────────────────────────────────────────────────────────────────────────────────────
class Row:
    __slots__ = ('cells', 'text', 'page', 'y', 'ocr', 'src', 'last1', 'y1', 'alt')

    def __init__(self, cells, page=1, y=0.0, ocr=False, src=''):
        self.cells = [{'t': _rooms(rupiah(re.sub(r'\s+', ' ', str(c.get('t') or '')).strip())), 'x0': float(c.get('x0') or 0), 'x1': float(c.get('x1') or 0)}
                      for c in cells if str(c.get('t') or '').strip()]
        self.cells.sort(key=lambda c: c['x0'])
        self.text = ' '.join(c['t'] for c in self.cells)
        self.page, self.y, self.ocr, self.src, self.alt = page, float(y or 0), ocr, src, False
        self.last1, self.y1 = (self.cells[0]['x1'] if self.cells else 0.0), self.y


# 1D43 · "RM 1203, 12/F, Example Building" in a signature or a letterhead is a room, not RM 1,203
_ROOM = re.compile(r"(?<![\w/])RM\.?\s*(?=\d{1,4}(?:\s*[-/&]\s*\d{1,4})?[A-Z]?\s*,?\s*(?:\d{1,2}\s*(?:st|nd|rd|th)?\s*/?\s*(?:F\b|FL\b|FLOOR)|LEVEL\b|FLOOR\b|BLOCK\b|BLK\b|WISMA\b|MENARA\b|(?:[A-Z][\w'&.-]*\s+){1,4}(?:BUILDING|BLDG|TOWER|CENTRE|CENTER|PLAZA|MANSION|ROAD|STREET)\b))", _F)


def _rooms(t):
    return _ROOM.sub('Room ', t) if 'RM' in t.upper() else t


# (1D43: also as the mail programs of China, Taiwan, Vietnam and Germany write them)
_K_FROM = r'from|dari|daripada|von|t\u1eeb|\u53d1\u4ef6\u4eba|\u5bc4\u4ef6\u8005|\u5bc4\u4ef6\u4eba'
_K_SENT = r'sent|date|dihantar|tarikh|tanggal|gesendet|datum|ng\u00e0y|\u0111\u00e3 g\u1eedi|\u53d1\u9001\u65f6\u95f4|\u53d1\u9001\u65e5\u671f|\u65e5\u671f|\u65f6\u95f4|\u5bc4\u4ef6\u65e5\u671f|\u50b3\u9001\u6642\u9593|\u65e5\u671f'
_K_SUBJ = r'subject|perkara|subjek|betreff|ch\u1ee7 \u0111\u1ec1|\u4e3b\u9898|\u4e3b\u65e8'
_MAIL_HEAD = re.compile(r'^[\s>|*]*(?:' + _K_FROM + '|' + _K_SENT + '|' + _K_SUBJ + r'|to|cc|bcc|importance|attachments?|kepada|an|\u0111\u1ebfn|\u6536\u4ef6\u4eba|\u6284\u9001|\u526f\u672c|\u9644\u4ef6)\s*\*?\s*[:\uff1a]', _F)
_GMAIL_TOP = re.compile(r'^[\s>|*]*(?P<n>[^:<>@\t]{2,60}?)\s*<(?P<e>[^<>@\s]+@[^<>\s]+)>\s+(?P<d>\D{0,16}\d.{6,30}?\d{1,2}[:.]\d{2}.{0,12})$')          # a message printed from Gmail
_MAIL_CUT = re.compile(r'^[\s>|]*(?:-{3,}\s*(?:original\s+message|forwarded\s+message)\s*-{3,}|begin\s+forwarded\s+message\s*:|on\s.{6,80}\swrote:|pada\s.{6,80}\smenulis:|_{8,})\s*$', _F)


def _thread(lines):
    """The messages of an e-mail thread, the latest first: [(first line, line after the last, its subject line or '')], without
    their own From / Sent / To lines. A new one begins at "From: name <address>" with "Sent:" or "Subject:" under it, "-----Original
    Message-----", "On … wrote:" — not at a route written "From: Example Port A / To: Example Site" in the quotation itself."""
    starts, i, n = [], 0, len(lines)
    while i < n:
        ln = str(lines[i])
        hit = bool(_MAIL_CUT.match(ln))
        if not hit and re.match(r'^[\s>|*]*(?:' + _K_FROM + r')\s*\*?\s*[:\uff1a]', ln, _F):
            near = [str(x) for x in lines[i + 1:i + 5]]
            hit = '@' in ln and any(_MAIL_HEAD.match(x) for x in near) or any(re.match(r'^[\s>|*]*(?:' + _K_SENT.replace('date|', '').replace('tarikh|', '') + '|' + _K_SUBJ + r')\s*\*?\s*[:\uff1a]', x, _F) for x in near)
        if not hit and _GMAIL_TOP.match(ln):
            hit = any(re.match(r'^[\s>|*]*(?:to|kepada)\s*:', str(x), _F) for x in lines[i + 1:i + 3])
        if not hit:
            i += 1
            continue
        k, subject = i, ''
        while k < n and (k == i or not str(lines[k]).strip() or _MAIL_HEAD.match(str(lines[k])) or _MAIL_CUT.match(str(lines[k]))):
            if re.match(r'^[\s>|*]*(?:' + _K_SUBJ + r')\s*\*?\s*[:\uff1a]', str(lines[k]), _F):
                subject = re.sub(r'^[\s>|*]+', '', str(lines[k]))
            k += 1
        starts.append((i, k, subject))
        i = max(k, i + 1)
    out, a, subject = [], 0, ''
    for i, k, sub in starts:
        out.append((a, i, subject))
        a, subject = k, sub
    out.append((a, n, subject))
    return [x for x in out if any(str(y).strip() for y in lines[x[0]:x[1]])] or [(0, n, '')]


_FIGURE = re.compile(r'(?:(?:' + CUR + r')\s*)?(?:\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+\.\d{2})', _F)


def _offers(lines):
    """Is a price in these lines (a telephone number is none)? 1D43: a table says "Rate (RM)" once, over figures that stand alone."""
    lines = [_rooms(str(x)) for x in lines]
    rows = [x for x in ([c.strip() for c in re.split(r'\t+|\s{3,}', str(ln)) if c.strip()] for ln in lines) if len(x) > 1]
    if any(re.search(r'[A-Za-z]{3}', x[0] + x[1]) and any(_FIGURE.fullmatch(c) for c in x[1:]) for x in rows) and PRICED.search('\n'.join(' '.join(x) for x in rows)):
        return True
    if any(re.search(r"(?<![\d.,/-])\d[\d,]*(?:\.\d{1,2})?\s*/\s*(?:(?:20|40|45)\s*(?:'|gp|hc|hq|ft|dc)|cntrs?\b|ctr\b|cont(?:ainer)?s?\b|cbm\b|m3\b|w/m\b|rt\b|b/?l\b|sets?\b|trips?\b|shpt\b|shipment\b)", x, _F) for x in lines):
        return True                                                       # "O/F 1250/20gp", "Seal 25/cntr"
    return any(QP.priced(re.sub(r'^\s*(?:>\s?)+', '', str(x))) and not re.search(r'\b(?:tel|fax|h/?p|phone|mobile)\b\s*[:.]', str(x), _F) for x in lines)


def _latest_message(body, at=None):
    """The message of an e-mail thread the quotation is in: the latest one (a requote replaces the first quote) — or, 1D06, when it
    has no price ("FYI, see below"), the next one under it that has. at (1D43): the message it is, when mail_parts.view knows it
    (a picture of the prices pasted into it)."""
    lines = str(body or '').split('\n')
    parts = _thread(lines)
    if len(parts) == 1 and parts[0][0] == 0 and parts[0][1] == len(lines):
        return str(body or '')
    a, b, subject = parts[at] if at is not None and 0 <= at < len(parts) else next((x for x in parts if _offers(lines[x[0]:x[1]])), parts[0])
    return '\n'.join(([subject] if subject else []) + [re.sub(r'^\s*(?:>\s?)+', '', x) for x in lines[a:b]])


# the browser's own line at the top and the foot of a printed e-mail: "15/12/2026, 10:20   Mail - Example - Outlook", "https://… 1/3"
_PRINTED_BY = re.compile(r'^\W*(?:\d{1,4}[/.-]\d{1,2}[/.-]\d{2,4},?\s+\d{1,2}[:.]\d{2}(?:\s*[ap]m)?\b.*\b(?:mail|outlook|gmail|re|fw|fwd)\b.*|(?:https?://|about:blank|file:///)\S*(?:\s+(?:page\s+)?\d{1,3}\s*(?:/|of)\s*\d{1,3})?)\W*$', _F)


def _mail_top(lines, a):
    """1D43 · the head of the message that begins at line a, from the lines over it: {'sent', 'from', 'fromEmail', 'subject'}."""
    out, k = {}, a - 1
    while k >= 0 and a - k <= 9 and (_MAIL_HEAD.match(lines[k]) or _MAIL_CUT.match(lines[k]) or _GMAIL_TOP.match(lines[k]) or not lines[k].strip()):
        t = re.sub(r'^[\s>|*]+', '', lines[k])
        m = _GMAIL_TOP.match(t)
        if m:
            out.update({'from': m.group('n').strip(), 'fromEmail': m.group('e'), 'sent': iso_date(m.group('d'))})
        m = re.match(r'(?P<k>[^:\uff1a]{2,12})\s*\*?\s*[:\uff1a]\s*(?P<v>.*)$', t)
        if m:
            key, v = m.group('k').strip(' *').lower(), m.group('v').strip(' *')
            if re.fullmatch(_K_FROM, key, _F):
                two = re.search(r'\s(?:' + _K_SENT + r')\s*[:\uff1a]\s*(.{6,60})$', v, _F)                      # both on one line
                if two:
                    out['sent'], v = iso_date(two.group(1)), v[:two.start()]
                at = re.search(r'[\w.+-]+@[\w.-]+\w', v)
                out.update({'from': re.split(r'[<\[(]|\S+@', v)[0].strip(' "\''), 'fromEmail': at.group(0) if at else ''})
            elif re.fullmatch(_K_SENT, key, _F):
                out['sent'] = iso_date(v)
            elif re.fullmatch(_K_SUBJ, key, _F):
                out['subject'] = re.sub(r'^\s*(?:(?:re|fw|fwd)\s*:\s*)+', '', v, flags=_F)
        k -= 1
    return out


def _one_message(rows, doc=None):
    """The same for an e-mail printed to PDF or photographed: the rows of the message with the quotation. 1D43: what its head says (when it was
    sent, by whom, about what) goes to doc, as for the e-mail itself."""
    lines = ['\t'.join(c['t'] for c in r.cells) for r in rows]
    parts = _thread(lines)
    if len(parts) == 1 and parts[0][0] == 0 and parts[0][1] == len(lines):
        return rows
    a, b, _s = next((x for x in parts if _offers(lines[x[0]:x[1]])), parts[0])
    top = _mail_top(lines, a) if doc is not None else {}
    k = next((i for i, x in enumerate(parts) if x[0] == a), 0)
    while k > 0 and re.search(r'boiler\s*mech|bmgreentech', str(top.get('fromEmail') or ''), _F):      # the answers written into our own list: the message over it is the supplier's
        k -= 1
        over = _mail_top(lines, parts[k][0])
        if over.get('fromEmail'):
            top = {**top, **over}
    if top.get('sent') or top.get('fromEmail'):
        doc.update({k: v for k, v in top.items() if v and not doc.get(k)})
        if doc.get('fromEmail') and not doc.get('senderCompany') and not re.search(r'boiler\s*mech|bmgreentech', doc['fromEmail'], _F):
            import supplier_document_import as sdi
            doc['senderCompany'] = sdi._sender_company('\n'.join(lines), doc['fromEmail'])
    sub = [r for r in rows[:a] if re.match(r'^[\s>|*]*(?:subject|perkara)\s*:', r.text, _F)][-1:]
    return sub + rows[a:b]


_HEADING = re.compile(r"^(?=[A-Z])(?:[A-Za-z&/'().-]+\s+){1,5}(?:charges|costs|fees|expenses)\s*(?:\([^)]*\))?\s*:?$", _F)


_NUMBERED_HEAD = re.compile(r'^\W*(?:[A-H]|[IVX]{1,4}|\d{1,2})[.),]\s+(?:[A-Z][\w&/\'-]*\s+){0,4}(?:charges|costs|freight|fees|handling|expenses|rates)\s*:?\W*$', _F)     # "B) Local charges"


def _wrap_room(rows, r, fee):
    """How far under the row above a line of words alone still belongs to it (points). 14; on a scan, whose rows may stand closer
    than that, a line that is a heading by its own words ("Port Klang charges") and as far down as the next row of prices is one."""
    if not r.ocr and not re.fullmatch(r'\W*(?:[\w&/-]+\s+){1,3}(?:charges|costs)\W*', r.text, _F) or not r.text[:1].isupper() or not _HEADING.match(r.text) or re.search(r'(?:\b(?:and|or|of|for|to|at|with|dan|untuk|per)|[-,&/(])\s*$', fee.get('description') or '', _F):
        return 14
    ys = [q.y for q in rows if q.page == r.page and q.src == r.src and money(q.text)]
    gaps = sorted(b - a for a, b in zip(ys, ys[1:]) if 6 < b - a < 40)
    return min(14, .84 * gaps[len(gaps) // 2]) if len(gaps) >= 3 else 14


_FORM_ITEM = re.compile(r'^\W*(?:item|description|service|services|job(?:\s+description)?|scope(?:\s+of\s+works?)?|equipment|particulars?|perkara|butiran|type\s+of\s+(?:service|lorry|vehicle))\s*:\s*(?P<w>[A-Za-z0-9].{3,140})$', _F)
_FORM_QTY = re.compile(r'^\W*(?:duration|qty|quantity|kuantiti|tempoh|no\.?\s+of\s+(?:trips?|days?|units?|containers?))\s*:\s*(?P<q>\d{1,4}(?:\.\d+)?)\s*(?P<u>[A-Za-z]+)?\W*$', _F)
_FORM_RATE = re.compile(r'^\W*(?:unit\s+)?(?:rate|price|harga|kadar|cost|charges?)\s*:\s*(?P<r>(?:' + CUR + r')\s*\d.*)$', _F)
_FORM_AMT = re.compile(r'^\W*(?:amount|jumlah|line\s+total)\s*:\s*(?:' + CUR + r')\s*(?P<a>' + NUM + r')\W*$', _F)


_FORM_LABEL = re.compile(r"^\W*(?:origin|destination|from|to|pol|pod|port\s+of\s+(?:loading|discharge)|(?:loading|discharge|destination)\s+port|place\s+of\s+(?:receipt|delivery)|attn|attention|commodity|cargo|volume|equipment|weight|date|validity|"
                         r"valid\s+(?:till|until|to)|payment(?:\s+terms?)?|terms?|incoterms?|currency|mode|vessel|carrier|(?:quotation|quote)\s+(?:ref|no|date|number)\.?|(?:our\s+|your\s+)?ref(?:erence)?\.?)\W*$", _F)
# "Seal Fee @ 25/cntr", "- Haulage : RM 850.00 per container": a fee and its price written as one text
_ONE_TEXT = re.compile(r"^(?P<n>\W{0,3}[A-Za-z][A-Za-z /&().'+-]{2,58}?)\s*(?:@|:|=)\s*(?P<p>(?:" + CUR + r")?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,4})?\s*(?:(?:/|\bper\b)\s*[A-Za-z][A-Za-z/ ]{0,14})?)\s*$", _F)


def _plain_forms(rows):
    """1D29 · what a scan leaves out put back. The colons of the form at the top ("Origin | Port Klang | Validity | 25-12-2026", as often in a
    form printed without them): the value of a label gets its colon, in a form of two labels at least. A list of fees written as one text
    each ("- Seal Fee @ 25/cntr") is a name and a price. "per bi" of a scan is per B/L."""
    form = [r for r in rows[:30] if len(r.cells) in (2, 4) and all(_FORM_LABEL.match(c['t']) for c in r.cells[::2]) and not any(_FORM_LABEL.match(c['t']) or money(c['t']) and re.match(r'\W*(?:' + CUR + r')', c['t'], _F) for c in r.cells[1::2])]
    if form and len(form) + sum(1 for r in rows[:30] if ':' in r.cells[0]['t'] and _FORM_LABEL.match(r.cells[0]['t'].split(':')[0])) >= 2:
        for r in form:
            if any(':' in c['t'] for c in r.cells):
                continue
            for c in r.cells[::2]:
                c['t'] = c['t'].rstrip(' .') + ' :'
            r.text = ' '.join(c['t'] for c in r.cells)
    colon = lambda r: ':' in r.cells[0]['t'] and _FORM_LABEL.match(r.cells[0]['t'].split(':')[0])
    for a, r in enumerate(rows[:30]):                                       # "Discharge Port PORT KLANG" between two lines of a form
        m = re.match(r'^\W*(?P<l>(?:loading|discharge|destination)\s+port|port\s+of\s+(?:loading|discharge)|origin|destination)\s+(?P<v>[A-Z][\w ,.()-]{2,48})$', r.cells[0]['t'], _F) if len(r.cells) == 1 else None
        if m and a and colon(rows[a - 1]) and a + 1 < len(rows) and colon(rows[a + 1]) and not re.search(r'\b(?:charges?|fees?|handling|local)\b', m.group('v'), _F):
            r.cells[0]['t'] = r.text = m.group('l') + ' : ' + m.group('v')
    rows = [r for r in rows if not re.fullmatch(r'\W*(?:[E\u00a3\u20ac]\W{0,3}){0,2}[&\u20ac]?\W{0,3}[O0]\W{0,3}[E\u00a3\u20ac]\W*', r.text)]      # "E. & O. E.", on a scan "\u00a3. \u20ac 0. E."
    import quote_pages
    one = []
    for r in rows:
        if len(r.cells) == 2 and re.match(r'^\W*(?:exchange\s+rate|ex\.?\s*rate|roe)\b.{0,12}\b1(?:\.0+)?\s*$', r.cells[0]['t'], _F) and re.match(r'^\W*(?:rm|myr)\s*\d', r.cells[1]['t'], _F):
            r.cells = [dict(r.cells[0], t=r.cells[0]['t'].strip() + ' = ' + r.cells[1]['t'].lstrip(' =:'), x1=r.cells[1]['x1'])]     # "Exchange rate: USD 1 | RM 4.70": its "=" lost
            r.text = r.cells[0]['t']
        if r.ocr and len(r.cells) > 2 and re.fullmatch(r'\d{1,2}[\]|}]', r.cells[0]['t'].strip()):
            r.cells[0]['t'] = r.cells[0]['t'].strip()[:-1]                    # "11" read as "1]"
            r.text = ' '.join(c['t'] for c in r.cells)
        m = _ONE_TEXT.match(r.cells[0]['t']) if len(r.cells) == 1 else None
        if m and ('@' in m.group(0) or re.search(r'/|per\b', m.group('p'), _F)) and [w for w in re.findall(r'[a-z]{3,}', m.group('n').lower()) if w in quote_pages._FEE_WORDS or w.rstrip('s') in quote_pages._FEE_WORDS] and not TOTAL_RX.search(m.group('n')) \
                and not re.search(r'\b(?:rate\s+of|exchange|discount|minimum|min|if|when|is|are|valid|payment|days?|weight|sst|gst|tax)\b', m.group('n'), _F):
            one.append((r, m))
    if len(one) >= 3:
        for r, m in one:
            c = r.cells[0]
            x = c['x0'] + (c['x1'] - c['x0']) * m.start('p') / max(1, len(c['t']))
            r.cells = [dict(c, t=m.group('n').strip(), x1=x - 6), dict(c, t=m.group('p').strip(), x0=x)]
            r.text = ' '.join(c['t'] for c in r.cells)
            r.last1 = r.cells[0]['x1']
    for r in rows:
        if r.ocr:
            for c in r.cells:
                c['t'] = re.sub(r'((?:^|[^\d,.])\d{1,3})(?:,\s+|\s+,)(?=\d{3}\.\d{2}(?!\d))', r'\1,', c['t'])                  # "RM1, 219.79"
                if len(r.cells) > 1:
                    c['t'] = re.sub(r'^[\u00a2\u00a9\u00ae\u00b0\u00ab\u00bb~*_\'"`,.:;|\u2018\u2019\u201c\u201d]+\s+(?=\d[\d,]*\.\d{2}(?!\d))', '', c['t'])       # a speck before a price
                    r.text = ' '.join(x['t'] for x in r.cells)
                t = re.sub(r'((?:^|\d\s*)(?:per\s+|/\s*))(?:b\s?/?\s?[i1l|!]|8\s?/?\s?l)(?=\W*$)', r'\1BL', c['t'], flags=_F)
                if t != c['t']:
                    c['t'] = t
                    r.text = ' '.join(c['t'] for c in r.cells)
    return rows


def _forms(rows):
    """1D06: a price given as a form, one line for each word of it, made one line: "Hire of 5 ton forklift: RM 450.00 per day x 3 days"."""
    out, item, qty, rate = [], None, None, None
    for r in rows:
        t = r.text
        one = len(r.cells) == 1
        m = _FORM_ITEM.match(t) if one else None
        if m and not money(t):
            item, qty, rate = m.group('w').strip(' .'), None, None
            out.append(r)
            continue
        m = _FORM_QTY.match(t) if one and item else None
        if m:
            qty = (m.group('q'), m.group('u') or '')
            out.append(r)
            continue
        m = _FORM_RATE.match(t) if one and item else None
        if m:
            one_ = m.group('r').strip(' .')
            unit = unit_in(one_, prose=True)
            fits = qty and (not unit or not unit_in('per ' + qty[1]) or unit_in('per ' + qty[1]) == unit)
            q = Row([dict(r.cells[0], t=f"{item}: {one_}" + (f" x {qty[0]} {qty[1]}".rstrip() if fits and float(qty[0]) != 1 and re.search(r'\d\s*(?:/|per\b).{2,14}$', one_) else ''))], page=r.page, y=r.y, ocr=r.ocr, src=r.src)
            out.append(q)
            m2 = money(one_)
            rate, item = (m2[0][1], float(qty[0]) if fits else 1.0) if m2 else None, None
            continue
        m = _FORM_AMT.match(t) if one and rate else None
        if m and abs(float(m.group('a').replace(',', '')) - rate[0] * rate[1]) < .011:
            rate = None
            continue                                                  # the same price times its quantity
        out.append(r)
    return out


_COURTESY = re.compile(r"^\s*(?:(?:dear|hi|hello|hey|salam)\b[^.,!?\d]{0,30}[,!](?=\s+[A-Z][a-z])|(?:good\s+(?:day|morning|afternoon|evening)|greetings?|thank\s+you|thanks|many\s+thanks|hope\s+(?:you|this)|sorry\s+for|apolog\w+|trust\s+(?:you|this)|noted\s+with\s+thanks|well\s+noted)\b[^.!?\d]{0,110}[.!]"
                       r"|(?:further|with\s+reference|refer(?:ring|ence)?|regarding|as\s+(?:per|spoken|discussed|requested)|with\s+regards?|in\s+(?:reply|response))\b[^.,!?\d]{0,80},)\s+(?=\S.{8,})", _F)


_LY = {'hourly': 'hour', 'daily': 'day', 'weekly': 'week', 'monthly': 'month'}


def _said_plainly(t):
    """1D06: "the 5 tonner" → "the 5 ton lorry", "RM 65 an hour" → "RM 65 per hour", "RM 380 daily" → "RM 380 per day"."""
    t = re.sub(r'\b(\d{1,3})\s*-?\s*(?:tonners?|tanner)\b(?!\s+(?:lorr|truck|trailer|crane|low|van))', r'\1 ton lorry', t, flags=_F)
    t = re.sub(r'((?:RM|MYR|USD|SGD)\s*[\d,.]*\d(?:/-)?)\s+(?:an?|every|each)\s+(?=(?:hour|hr|day|night|trip|week|month|container|pallet|person|worker|unit|set|shipment)\b)', r'\1 per ', t, flags=_F)
    return re.sub(r'((?:RM|MYR|USD|SGD)\s*[\d,.]*\d(?:/-)?)\s+(hourly|daily|weekly|monthly)\b(?!\s+(?:rate|rental|charge))', lambda m: m.group(1) + ' per ' + _LY[m.group(2).lower()], t, flags=_F)


def _plain(t):
    """1D06: a line without the courtesy in front ("Thank you for your enquiry. Liner charges at cost."), unless it says the route."""
    t = _said_plainly(t)
    for _ in range(3):
        m = _COURTESY.match(t)
        if not m or re.search(r'\bfrom\b.+\bto\b|\bto\s+[A-Z]', m.group(0)):
            break
        t = t[m.end():]
    return t


def _in_columns(lines):
    """1D52 · the lines of an e-mail's tables with an empty cell in them, by their number: "THC | (nothing) | 685.00" under "Description | USD | RM" is
    RM 685.00, not USD. Only when the rows without an empty cell say how many columns there are (tabs typed to line up a text do not count)."""
    out, i = set(), 0
    while i < len(lines):
        j = i
        while j < len(lines) and '\t' in lines[j]:
            j += 1
        if j - i >= 2:
            C = [lines[k].split('\t') for k in range(i, j)]
            wide = max((len(c) for c in C if all(x.strip() for x in c)), default=0)
            gaps = [k for k, c in enumerate(C) if not all(x.strip() for x in c)]
            if wide >= 3 and all(len(C[k]) <= wide for k in gaps):
                out |= {i + k for k in gaps}
        i = max(j, i + 1)
    return out


# 1D69: "Balance b/f 12,824.86", "Total carried forward to page 2": the sum of a page, printed again on the next one — never a fee
_FORWARD = re.compile(r'\W*(?:(?:sub[\s-]*total|total|balance|amount|jumlah|baki|sum)\b\W*)?(?:b\s?/\s?f(?:wd)?|c\s?/\s?f(?:wd)?|(?:brought|carried)\s+(?:fwd|forward|down|over)|dibawa\s+ke\s+(?:hadapan|muka\s+surat(?:\s+sebelah)?))\b'
                      r'\W*(?:(?:to|from|ke|dari)\s+(?:next\s+|previous\s+)?page\W*\d{0,2}\W*)?(?:RM|MYR)?\W*(?:\d[\d,]*(?:\.\d\d)?)?\W*', _F)


# 1D69: "Deposit 50% 1,250.00 / Balance 1,250.00", "Final payment 30% upon delivery": how the total is paid — never a fee
_PAID_SO = re.compile(r'\W*(?:(?:balance|baki|remaining)(?:\s+(?:payment|due|amount|payable|of\s+payment|balance))?|(?:final|first|second|third|1st|2nd|3rd|progress|down|advance|initial)\s+payment)\b'
                      r'\W*(?:\d{1,3}\s*%\W*)?(?:(?:is\s+)?(?:payable\s+|due\s+)?(?:up)?on\s+(?:delivery|completion|arrival|collection|confirmation|loading|order)\W*)?(?:\d{1,3}\s*%\W*)?(?:RM|MYR)?\W*(?:\d[\d,]*(?:\.\d\d)?)?\W*', _F)
# 1D69: "Less 5% discount | (280.00)", "Less: Special Discount | 280.00": the per cent only says how the figure was come by
_OFF_ROW = re.compile(r'\W*(?:less\b\W*)?(?P<n>(?:(?:special|volume|trade|loyalty|further|additional|project|early\s+payment)\s+)*(?:discount|disc|diskaun|rebate)?)\W*(?:\(?\s*\d{1,2}(?:\.\d{1,2})?\s*%\s*\)?)?\W*(?P<m>(?:(?:special|volume|trade)\s+)?(?:discount|disc|diskaun|rebate)?)\W*', _F)
_ONLY_SUM = re.compile(r'\s*(?:RM|MYR)?\s*[-(–]?\s*(?:RM|MYR)?\s*\d[\d,]*\.\d\d\s*\)?\s*', _F)


def _discount_named(r):
    if not 2 <= len(r.cells) <= 3 or not _ONLY_SUM.fullmatch(r.cells[-1]['t']):
        return r
    t = ' '.join(c['t'] for c in r.cells[:-1])
    m = _OFF_ROW.fullmatch(t)
    if not m or not ('%' in t or re.match(r'\W*less\b', t, _F)) or not (m.group('n') or m.group('m') or re.match(r'\W*less\b', t, _F)):
        return r
    name = (m.group('n') or m.group('m') or 'Discount').strip()
    name = 'Discount' if re.search(r'volume|trade|project', name, _F) or not re.search(r'disc|disk|rebate', name, _F) else name[:1].upper() + name[1:]
    c = r.cells[0]
    wide = min(30.0, max(1.0, c['x1'] - c['x0']))      # (a name under the table: never the figure of the column above it)
    return Row([dict(c, t=name, x1=c['x0'] + wide), r.cells[-1]], page=r.page, y=r.y, ocr=r.ocr, src=r.src)


def rows_of(doc, plain=False):
    """Every printed line of the document in reading order: the e-mail's latest message first, then its pages and the
    pages of its attachments. OCR lines a few points apart (a skewed scan) are put back on one row. plain (1D45): as they stand on the page, before
    the tables with a price for each size are taken apart."""
    import quote_rows
    rows = []
    body = _latest_message(doc.get('body') or '', doc.get('at'))
    told = _unwrap(body)
    whole_rows = _in_columns(told)
    for i, ln in enumerate(told):
        if ln.strip():
            # a table pasted into an e-mail: its columns apart by tabs (or wide gaps)
            parts = [x for x in re.split(r'\t+|\s{3,}', _plain(ln)) if x.strip()]
            if re.match(r'^\s*\|[^|]*\|[^|]*\|', ln):                          # "| Route | 10T | 40ft |"
                parts = [x.strip() for x in _plain(ln).strip().strip('|').split('|') if x.strip()]
                if not parts or all(re.fullmatch(r'[\s:=-]+', x) for x in parts):
                    continue
            at = [j for j, x in enumerate(_plain(ln).split('\t')) if x.strip()] if i in whole_rows else []
            at = at if len(at) == len(parts) else range(len(parts))
            rows.append(Row([{'t': x, 'x0': j * 120, 'x1': j * 120 + 110} for j, x in zip(at, parts)], page=0, y=i * 12, src='body'))
    pages = list(doc.get('pages') or [])
    for s in doc.get('sources') or []:
        pages += [dict(p, _src=s.get('name') or '') for p in s.get('pages') or []]
    for pi, p in enumerate(pages, 1):
        lines = [Row([c for c in l.get('cells') or [] if not re.fullmatch(r'[\s|\[\]{}\\/_~`^]*', str(c.get('t') or ''))],
                     page=pi, y=l.get('y') or 0, ocr=bool(p.get('ocr')), src=p.get('_src') or '') for l in (p.get(doc.get('_ruled') or '') or p.get('lines')) or []]
        lines = [r for r in lines if r.cells and not _PRINTED_BY.match(r.text) and not _FORWARD.fullmatch(r.text) and not _PAID_SO.fullmatch(r.text)]
        lines = [_discount_named(r) for r in quote_rows.no_dots(lines)]
        if p.get('ocr'):
            lines = _close_gaps(_merge_ocr(quote_rows.scan_slips(lines, p)))
        rows += lines if plain else _join_wrapped(_join_paragraphs(lines))
    if pages and not body.strip():
        whole = rows
        rows = _one_message(rows, doc)
        if rows is not whole:
            doc['_printed'] = ['\t'.join(c['t'] for c in r.cells) for r in whole]                 # the thread as printed: our enquiry under the answer (_meta)
    if doc.get('_twice'):
        rows = [r for r in rows if r.src not in doc['_twice']]
    if doc.get('_quiet'):
        rows = [r for r in rows if (r.src == 'body') != (doc['_quiet'] == 'body') or not _offers(['\t'.join(c['t'] for c in r.cells)])]
    if plain:
        return rows
    import quote_grid
    return _forms(_plain_forms(quote_grid.unfold(_broken_labels(quote_rows.named_above(quote_rows.two_lists(rows))))))


def _broken_labels(rows):
    """1D43 · "Port of : HO CHI MINH," over "Discharge  VIETNAM": a label of the form at the top broken in a narrow column is one again."""
    out = []
    for r in rows:
        p = out[-1] if out else None
        if p is not None and len(out) <= 40 and p.page == r.page and p.src == r.src and 0 < r.y - p.y <= 20 and r.cells and p.cells:
            k = next((k for k, c in enumerate(p.cells) if re.fullmatch(r'\W*(?:(?:port|place|date|mode|country)\s+of)\W*', c['t'], _F)
                      and any(abs(c['x0'] - d['x0']) < 4 and re.fullmatch(r'\W*(?:loading|discharge|delivery|receipt|destination|origin|shipment|transport|quotation)\W*', d['t'], _F) for d in r.cells)), None)
            if k is not None and all(any(abs(c['x0'] - d['x0']) < 14 for c in p.cells) for d in r.cells):
                for d in r.cells:
                    c = min(p.cells, key=lambda c: abs(c['x0'] - d['x0']))
                    c['t'] = c['t'].rstrip() + ' ' + d['t'].strip()
                    c['x1'] = max(c['x1'], d['x1'])
                p.text = ' '.join(c['t'] for c in p.cells)
                continue
        out.append(r)
    return out


def _unwrap(body):
    """The lines of an e-mail, those the mail program broke at ~70-80 characters put together again."""
    out = []
    for ln in str(body or '').splitlines():
        p = out[-1] if out else ''
        if p and 60 <= len(p.split('\n')[-1].rstrip()) and '\t' not in p + ln and ln.strip() and not re.search(r'\s{3,}\S', p.strip() + ln.strip()) and not re.search(r'[.:;!?]\s*$', p) \
                and not _starts_new(ln) and re.match(r'^\s{0,2}(?:[a-z(&]|\d|RM|USD|MYR)', ln) and not (_ON_TOP.match(ln.strip()) and QP.priced(p)):
            out[-1] = p.rstrip() + '\n' + ln.strip()
        else:
            out.append(ln)
    return [x.replace('\n', ' ') for x in out]


def _starts_new(t):
    return bool(re.match(r'^\W*(?:\(?(?:\d{1,2}|[a-h]|[ivx]{1,4})[.)]\s|[•▪●*]\s?|[-–—]\s|(?:option|total|sub-?total|grand|note|remarks?|terms?|validity|valid|payment|dear|hi\b|regards|thank|sst|from|to|attn|subject|re)\b\s*[:.]?)', t, _F)
                or re.match(r'^[A-Z][\w /&().\'-]{2,40}\s*[:=–-]\s*(?:' + CUR + r')?\s*\d', t)
                or re.match(r'^(?:' + CUR + r')\s*[\d,.]+\s*(?:/\w+\s*)?[-–:]\s', t, _F))


# 1D24: "THC @ RM 408.00/40GP / RM 536.00/40HC" under a line that ended with a price: the next fee of a list, not the rest of a paragraph
_NEXT_FEE = re.compile(r"^[A-Z][\w /&().'+-]{1,48}?\s*(?:[:=@–-]\s*)?(?:" + CUR + r')\s*\d', _F)
# 1D45: "waiting time rm 50 per hour after 4 hours" under "- rm 2,310.00 - 40ft low loader, nilai to example estate"
_ON_TOP = re.compile(r"^(?:additional|extra|waiting|overnight|demurrage|detention|stand[\s-]?by|return\s+trip|toll|multi\w*|second\s+drop)\b[\w /&().'+,-]{0,60}?(?:" + CUR + r')\s*\d', _F)
_PRICE_END = re.compile(r"(?:" + CUR + r")\s*[\d,.]+\s*(?:(?:/|\bper\b|\bfor\b)\s*[\w'’/ ]{1,18})?\W*$", _F)


def _join_paragraphs(lines):
    """1D00: a paragraph printed over several lines is one text again — a line of words that runs to the right edge and does
    not end its sentence goes on with the next one ("… delivery to site by 3 ton" / "lorry RM 900 per trip.")."""
    solo = [r for r in lines if len(r.cells) == 1]
    if len(solo) < 2:
        return lines
    edge = max(r.cells[0]['x1'] for r in solo)
    out = []
    for r in lines:
        prev = out[-1] if out else None
        if prev is not None and len(r.cells) == 1 and len(prev.cells) == 1 and r.page == prev.page and 0 < r.y - getattr(prev, 'y1', prev.y) <= 17 and abs(r.cells[0]['x0'] - prev.cells[0]['x0']) < 25 \
                and len(prev.text) >= 55 and prev.last1 >= edge - 90 and not (_NEXT_FEE.match(r.text) and _PRICE_END.search(prev.text) or _ON_TOP.match(r.text) and QP.priced(prev.text)) and not re.search(r'[;!?]$', prev.text) and (not prev.text.endswith(':') or re.search(r'[.,;]\s[^.,;:]{2,16}:$', prev.text)) \
                and (not prev.text.endswith('.') or re.match(r'^[a-z]', r.text) or QP.priced(prev.text) and re.match(r'^[A-Z][a-z]+ [a-z]', r.text) and not _starts_new(r.text)) and not _starts_new(r.text) and not _DATE_LINE.match(r.text):
            prev.cells[0]['t'] += ' ' + r.cells[0]['t']
            prev.text = prev.cells[0]['t']
            prev.last1, prev.y1 = r.cells[0]['x1'], r.y
            continue
        if len(r.cells) == 1:
            r.last1, r.y1 = r.cells[0]['x1'], r.y
        out.append(r)
    return out


def _join_wrapped(lines):
    """A sentence wrapped onto the next line ("… Police escort, if required, will" / "be charged at cost.") is one row."""
    out = []
    for r in lines:
        prev = out[-1] if out else None
        if prev and len(r.cells) == 1 and len(prev.cells) == 1 and 0 < r.y - max(prev.y, prev.y1) <= 16 and re.match(r'[a-z(]', r.cells[0]['t']) and not re.match(r'\(?(?:[ivx]{1,4}|[a-h]|\d{1,2})\)\s', r.cells[0]['t'], _F) \
                and not re.search(r'[.:;!?]$', prev.text) and abs(r.cells[0]['x0'] - prev.cells[0]['x0']) < 30:
            prev.cells[0]['t'] = prev.cells[0]['t'] + ' ' + r.cells[0]['t']
            prev.cells[0]['x1'] = max(prev.cells[0]['x1'], r.cells[0]['x1'])
            prev.text = ' '.join(c['t'] for c in prev.cells)
            prev.y1 = r.y
        else:
            out.append(r)
    return out


def _close_gaps(lines):
    """1D00: a scanned sentence with one space a little wider than the others is one text, not two columns — only a gap of
    less than two letters, where no other line has a column starting, and never in front of a price that stands alone."""
    starts = [(id(r), c['x0']) for r in lines for c in r.cells[1:]]
    for r in lines:
        if len(r.cells) < 2:
            continue
        chars = sum(len(c['t']) for c in r.cells)
        avg = sum(c['x1'] - c['x0'] for c in r.cells) / max(1, chars)
        cells = [r.cells[0]]
        for c in r.cells[1:]:
            p = cells[-1]
            if c is r.cells[-1] and re.fullmatch(r'[-–—:=]', c['t']) and 0 <= c['x0'] - p['x1'] <= avg * 4 and len(p['t']) >= 40:
                p['t'] += ' ' + c['t']                  # "… Example Port D -" / "USD 32/cbm": the dash at the end of the line
                p['x1'] = c['x1']
                continue
            if 0 <= c['x0'] - p['x1'] <= avg * 4 and re.match(r'@\s*(?:' + CUR + r')?\s*\d', c['t'], _F) and len(p['t']) >= 12 and re.search(r'[;,]', p['t'] + c['t']):      # 1D72: "…; B/L fee" / "@ RM 175.00 per B/L; …" in a sentence
                p['t'] += ' ' + c['t']
                p['x1'] = c['x1']
                continue
            if 0 <= c['x0'] - p['x1'] <= avg * 1.9 and re.search(r'[a-z]{2}', p['t'] + c['t']) and len(p['t']) >= 8 and len(c['t']) >= 8 \
                    and not re.fullmatch(r'\W*(?:' + CUR + r')?\s*[\d., ]+(?:\s*/?\s*\w+)?', c['t'], _F) \
                    and not any(k != id(r) and abs(x - c['x0']) <= 5 for k, x in starts):
                p['t'] += ' ' + c['t']
                p['x1'] = c['x1']
            else:
                cells.append(c)
        if len(cells) != len(r.cells):
            r.cells = cells
            r.last1 = cells[0]['x1']
    return lines


def _merge_ocr(lines):
    """A scan's rows put back together: the halves of one row a few points apart (a skewed page puts the prices a little
    above or below their description) — first the parts that touch, then each row of prices with the row of words on the
    side most rows of prices are on."""
    def join(a, b):
        a.cells = sorted(a.cells + b.cells, key=lambda c: c['x0'])
        a.text = ' '.join(c['t'] for c in a.cells)
        a.y = min(a.y, b.y)

    def apart(a, b):
        return not any(x['x0'] < y['x1'] and y['x0'] < x['x1'] for x in a.cells for y in b.cells)
    def told(a, b):                                                        # 1D45: "Quotation :" a little lower than "OLT26-M090" beside it
        for x, y in ((a, b), (b, a)):
            if len(x.cells) == 1 and re.fullmatch(r'[A-Za-z][A-Za-z ./]{1,22}\s*:\s*', x.cells[0]['t']) and any(-2 <= c['x0'] - x.cells[0]['x1'] <= 90 for c in y.cells):
                return True
        return False
    out = []
    for r in sorted(lines, key=lambda r: r.y):
        if out and (abs(r.y - out[-1].y) <= 4 or abs(r.y - out[-1].y) <= 6.5 and told(out[-1], r)) and apart(out[-1], r):
            join(out[-1], r)
        else:
            out.append(r)
    if len(out) < 3:
        return out
    width = max(c['x1'] for r in out for c in r.cells) or 1

    def kind(r):
        words = any(re.search(r'[A-Za-z]{4,}', c['t']) and c['x0'] < width * 0.55 for c in r.cells)
        prices = any((money(c['t']) or ocr_number(c['t']) is not None) and c['x0'] > width * 0.45 for c in r.cells)
        return 'both' if words and prices else 'words' if words else 'prices' if prices else ''
    kinds = [kind(r) for r in out]
    up = down = 0
    for i, k in enumerate(kinds):
        if k != 'prices':
            continue
        a = out[i].y - out[i - 1].y if i and kinds[i - 1] == 'words' else 99
        b = out[i + 1].y - out[i].y if i + 1 < len(out) and kinds[i + 1] == 'words' else 99
        if min(a, b) <= 10:
            up, down = up + (a < b), down + (b <= a)
    if not up and not down:
        return out
    side = 1 if down >= up else -1         # the words are below the prices (1) or above them (-1)
    # 1C93: the pairs are chosen first, then the rows put out — a row of words above its prices was put out twice (alone and
    # joined); a total's own row ("6% SST | 12.34", "Grand Total | 1,234.56") is never joined to the note above it
    pair, used = {}, set()
    for i, r in enumerate(out):
        j = i + side
        if kinds[i] == 'prices' and 0 <= j < len(out) and j not in used and kinds[j] == 'words' and abs(out[j].y - r.y) <= 10 and apart(r, out[j]) \
                and not re.search(r'\b(?:sst|gst|tax|total|sub\s*-?\s*total|grand|jumlah|cukai|discount|rebate)\b', r.text, _F):
            pair[i] = j
            used.add(j)
    res = []
    for i, r in enumerate(out):
        if i in used:
            continue
        if i in pair:
            join(r, out[pair[i]])
        res.append(r)
    return sorted(res, key=lambda r: r.y)


# ── table headers ───────────────────────────────────────────────────────────────────────────────────────────────────
HEAD = [
    ('no', r'^(?:no\.?|#|bil\.?|item\s*no\.?|s\s*/?\s*n|sr\.?\s*no\.?|nos)$'),
    ('x', r'^(?:item\s+code|code|disc(?:ount)?\.?\s*(?:%|\(%\))?|gl\s+code|acc(?:ount)?\s+code|page(?:\s+no)?)$'),
    ('fx', r'^(?:ex\.?\s*rate|exch(?:ange)?\.?\s*rate|roe|rate\s+of\s+exchange|kadar\s+tukaran)$'),
    ('amount_inc', r'^(?:(?:amount|total|jumlah)\s*\(?\s*(?:inc\w*\.?|with)\s+(?:tax|sst|gst)\s*\)?|amount\s+incl\w*\.?\s+(?:of\s+)?(?:sst|tax|gst))$'),
    ('tax', r'^(?:(?:service\s+)?(?:tax|sst|gst)\s+(?:amount|amt)\.?|amaun\s+cukai|(?:service\s+tax|sst|gst)\s*\(?\s*\d{1,2}\s*%\s*\)?)$'),
    ('taxpct', r'^(?:(?:tax|sst|gst)\s*(?:rate)?\s*\(?%\)?|(?:tax|sst|gst)\s+rate(?:\s*\(?%\)?)?)$'),
    ('qty', r'^(?:qty|q\'?ty|quantity|kuantiti|no\.?\s+of\s+\w+|units?\s+qty|vol(?:ume)?\.?|chargeable\s+(?:weight|vol\w*|units?)|bill(?:able|ing)\s+(?:units?|weight))$'),
    ('min', r'^(?:min\.?|minimum(?:\s+(?:charge|amount|unit))?|min\.?\s+(?:charge|amt|unit))$'),
    ('unit', r'^(?:unit|unt|uom|u\.o\.m\.?|per|basis|charge\s+basis|unit\s+of\s+measure(?:ment)?|ukuran|unit\s*/\s*basis|unit\s+basis|sizes?|(?:container|cntr|ctnr|box)\s+(?:size|type)(?:\s*/\s*(?:type|size))?|sizes?\s*/\s*(?:unit|type)|(?:unit|type)\s*/\s*size)$'),
    ('cur', r'^(?:currency|curr\.?|ccy|mata\s+wang)$'),
    ('sst', r'^(?:sst|tax|cukai|gst|tax\s+code|sst\s*\(?y\s*/\s*n\)?|taxable)$'),
    ('remarks', r'^(?:remarks?|notes?|catatan|comments?|conditions?|keterangan\s+tambahan)$'),
    ('amount', r'^(?:amount|amt\.?|total|jumlah|line\s+total|sub\s*-?\s*total|nilai|total\s+amount|amount\s+\(?(?!(?:per|unit|tax|basis|uom)\b)\w+\)?|total\s+(?:price|cost|charges?)|extended\s+price'
               r'|ext\.?\s+price|amount\s+payable|jumlah\s+harga|harga\s+jumlah)$'),
    ('rate', r'^(?:rate|rates|unit\s+price|unit\s+rate|price|harga(?:\s+seunit)?|kadar|cost|charges?|caj|fee|rm|usd|myr|tariff|rate\s+per\s+unit'
             r'|price\s*/\s*unit|rate\s*/\s*unit|unit\s+cost|harga\s+unit|kadar\s+seunit|selling\s+rate|quoted\s+rate|per\s+[a-z0-9/]{1,8})$'),
    ('desc', r'^(?:description|descriptions|particulars?|charges?(?:\s+description)?|services?|item|items|details?|perkara|butiran|keterangan|fees?'
             r'|cost\s+items?|description\s+of\s+(?:charges|services|goods)|charge\s+items?|scope(?:\s+of\s+work)?|activity|activities'
             r'|vehicles?|equipment|lorry(?:\s+type)?|truck(?:\s+type)?|types?\s+of\s+(?:vehicles?|lorry|truck|services?|charges?|works?|equipment)|service\s+type|jenis(?:\s+\w+)?|kenderaan'
             r'|route|lane|laluan|destination|origin\s*/\s*destination|from\s*/\s*to)$'),
]
_HEAD_RX = [(k, re.compile(p, _F)) for k, p in HEAD]


_SIZE_SAID = re.compile(r"\s*\((?:\d\s*[x×]\s*)?(?:20|40|45)\s*(?:'|ft\b)?\s*(?:gp|dc|dv|hc|hq|ot|fr|rf)?\s*(?:containers?|cntrs?)?\)\s*$", _F)


def _head_role(t, seen_desc):
    """The role of a header cell — "Rate (RM)", "Caj / Charge", "Amount (USD)", "Perkara / Item"."""
    t = re.sub(r'^[^\w(#]+|[^\w)%]+$', '', t)          # OCR: "“RM", "Unit:"
    words = re.sub(r'\((?:rm|myr|usd|sgd|eur|cny|%)\)|\b(?:rm|myr|usd|sgd)\b(?=\s*$)', '', t, flags=_F).strip(' :.')
    words = _SIZE_SAID.sub('', words) or words                      # 1D52: "Charges (40HC) | MYR"
    cands = [words] + [p.strip() for p in re.split(r'\s*/\s*', words) if p.strip()]
    for c in cands:
        for k, rx in _HEAD_RX:
            if rx.search(c):
                if k == 'rate' and re.fullmatch(r'charges?|caj|fee', c, _F) and not seen_desc:
                    return 'desc'      # "Charges" first is the description column
                if k == 'desc' and re.fullmatch(r'charges?|fees?', c, _F) and seen_desc:
                    return 'rate'      # "Charge (RM)" after the description is the price
                return k
    if re.fullmatch(r'(?:rm|myr|usd|sgd|\(rm\)|\(usd\))', t.strip(), _F):
        return 'rate'
    # longer headings: "Service Description", "Total Price (RM)", "Rate per CBM"
    w = words.lower()
    if len(w) <= 40:
        if re.search(r'descript|particular|butiran|perkara', w):
            return 'desc' if not seen_desc else ''
        if re.search(r'\bamount\b|\btotal\b|\bjumlah\b', w):
            return 'amount'
        if re.search(r'\bqty\b|\bquantity\b|\bkuantiti\b', w):
            return 'qty'
        if re.search(r'\brate\b|\bprice\b|\bharga\b|\bkadar\b', w):
            return 'rate'
        if re.search(r'\bremark|\bnote', w):
            return 'remarks'
    return ''


EQ_HEAD = re.compile(r"^\W*(20|40|45)(?![.,]?\d)\s*'?\s*(?:ft|feet|foot)?\s*'?\s*(gp|dc|dv|hc|hq|ot|fr|rf|reefer|flat\s*rack|open\s*top)?\b", _F)


def eq_label(t):
    """"20'GP (RM)" -> "20GP", "40'HC" -> "40HC", "40 FT" -> "40'" — a container size heading a price column, else ''."""
    m = EQ_HEAD.match(re.sub(r'^\W*(?:/|per\b)\s*', '', re.sub(r'\((?:rm|myr|usd|sgd)\)|\b(?:rm|myr|usd|sgd)\b|us\$', '', str(t or ''), flags=_F).strip(), flags=_F).strip())
    if not m or len(str(t)) > 24:
        return ''
    kind = (m.group(2) or '').upper().replace('HQ', 'HC').replace('DV', 'GP').replace('DC', 'GP')
    return m.group(1) + (kind if kind in ('GP', 'HC', 'OT', 'FR', 'RF') else "'")


# 1D22 · a paper with prices for LCL and for containers of several sizes: the size may stand in the unit ("per 40'HC", "/ 20GP",
# "per 40'/40'HC") and LCL may be a price column beside them ("LCL / CBM | 20'GP | 40'GP | 40'HC")
_BOX_UNIT = re.compile(r"(?:^|\bper\b|\beach\b|/|\()\s*(20|40|45)\s*(?:'|’|ft\b|feet\b|footer\b)?\s*(gp|dc|dv|hc|hq|ot|fr|rf)?\b\s*'?\s*(?:(?:/|&|,|and|or)\s*(?:40)?\s*'?\s*(hc|hq))?"
                       r"\s*(?:containers?|cntrs?|ctnrs?|cont)?\s*\)?\s*$", _F)
LCL_HEAD = re.compile(r"^\W*lcl\b\W*(?:(?:rate|price)s?\W*)?(?:per\W*)?(?P<u>cbm|m3|w\s*/?\s*m|rt|frt|ton(?:ne)?s?|mt)?\W*(?:/\s*(?:mt|ton)\W*)?(?:\(?(?:rm|myr|usd|sgd)\)?)?\W*$", _F)


def box_unit(t):
    """The container size a unit says: "per 40'HC" -> "40HC", "/ 20'" -> "20'", "per 40'/40'HC" -> "40'/40HC", else ''."""
    t = str(t or '').strip()
    if not re.search(r"'|’|ft\b|feet\b|footer\b|\d\s*(?:gp|dc|dv|hc|hq|ot|fr|rf)\b", t, _F) or re.search(r'trailer|lorr|truck|bed|platform', t, _F):
        return ''                                                  # "per 40ft trailer" is a lorry
    m = _BOX_UNIT.search(t)
    if not m:
        return ''
    kind = (m.group(2) or '').upper().replace('HQ', 'HC').replace('DV', 'GP').replace('DC', 'GP')
    lab = m.group(1) + (kind or "'")
    return lab + '/40HC' if m.group(3) and m.group(1) == '40' and kind != 'HC' else lab


def _headerish(r):
    """A row that may be (part of) a table header: short words, no amounts."""
    return bool(r.cells) and not money(re.sub(r'\((?:rm|myr|usd|sgd)\)|%', '', ' '.join(c['t'] for c in r.cells if not eq_label(c['t'])), flags=_F)) and all(
        len(c['t']) <= 30 and (_head_role(c['t'], True) or _head_role(c['t'], False) or re.fullmatch(r'[\W]*[\w.%/]{1,10}(?:\s+[\w.%/()]{1,10})?[\W]*', c['t']))
        for c in r.cells)


_UNDER_HEAD = re.compile(r'^\W*(?:price|amount|rates?|cost|charges?|total|rm|myr|usd)\W*$', _F)


def stacked_header(rows, i):
    """The header at rows[i], with the one or two header lines under it (each within a line) stacked onto its columns —
    (header, rows used) or (None, 0)."""
    best = (None, 0, -1)
    for n in (1, 2, 3):
        part = rows[i:i + n]
        if len(part) < n or any(b.page != a.page or not 0 < b.y - a.y <= (24 if len(b.cells) > 1 and all(eq_label(c['t']) or LCL_HEAD.match(c['t']) for c in b.cells) else 18 if all(_UNDER_HEAD.match(c['t']) for c in b.cells) else 12) for a, b in zip(part, part[1:])):
            break
        if n > 1 and not all(_headerish(r) for r in part):
            break
        cl = []
        for c in sorted((c for r in part for c in r.cells), key=lambda c: c['x0']):
            g = next((g for g in cl if c['x0'] < g['x1'] + 2 and g['x0'] < c['x1'] + 2), None)
            if g:
                g['parts'].append(c)
                g['x0'], g['x1'] = min(g['x0'], c['x0']), max(g['x1'], c['x1'])
            else:
                cl.append({'x0': c['x0'], 'x1': c['x1'], 'parts': [c]})
        if n > 1:
            ys = {id(c): r.y for r in part for c in r.cells}
            cells = [{'t': ' '.join(p['t'] for p in sorted(g['parts'], key=lambda c: ys[id(c)])), 'x0': g['x0'], 'x1': g['x1']} for g in cl]
            h = header_of(Row(cells, page=part[0].page, y=part[0].y, ocr=part[0].ocr, src=part[0].src))
        else:
            h = header_of(rows[i])
        same_ = n > 1 and h and len(h['cols']) == best[2] and all(_UNDER_HEAD.match(c['t']) for r in part[1:] for c in r.cells)      # 1D07: "Unit | Total" over "Price | Amount"
        if h and (len(h['cols']) > best[2] or same_):
            best = (h, n, len(h['cols']))
    return best[:2]


def _exact_role(t):
    """The role of a heading by its whole text only ('' for longer headings)."""
    w = re.sub(r'\((?:rm|myr|usd|sgd|eur|cny|%)\)|\b(?:rm|myr|usd|sgd)\b(?=\s*$)', '', re.sub(r'^[^\w(#]+|[^\w)%]+$', '', t), flags=_F).strip(' :.')
    return next((k for k, rx in _HEAD_RX if w and rx.search(w)), '')


def _split_heads(cells):
    """1D03: two headings that stand so close that they came as one cell ("Item Charges | Basis | Total (RM)": every fee was lost) are
    two cells again — only when the whole is no heading and both parts are."""
    out = []
    for c in cells:
        words = c['t'].split()
        cut = None
        if 2 <= len(words) <= 9 and not _exact_role(c['t']) and not re.search(r'\b(?:service|sales)\s+tax\b', c['t'], _F):
            for n in range(1, len(words)):
                a, b = ' '.join(words[:n]), ' '.join(words[n:])
                if re.match(r'^\(', b):
                    continue
                ra, rb = _exact_role(a), _exact_role(b)
                if not rb and ra and len(words) - n >= 3 and _split_heads([{'t': b, 'x0': 0, 'x1': 10}])[1:]:
                    rb = '+'                       # 1D07: three headings in one
                if ra and rb and (ra != rb or a.lower().strip('.') == 'item'):
                    cut = (a, b)
                    break
        if cut:
            x = c['x0'] + (c['x1'] - c['x0']) * (len(cut[0]) + .5) / max(1, len(c['t']))
            out += _split_heads([{'t': cut[0], 'x0': c['x0'], 'x1': x - 1}]) + _split_heads([{'t': cut[1], 'x0': x + 1, 'x1': c['x1']}])
        else:
            out.append(c)
    return out


def _first_heading(cells, ocr=False):
    """1D24 · the heading over the fees' names when it is none of the known words: "Reesrintian | Per | Rate (RM)" (a scan's "Description"),
    "Cost element | Unit | Rate": the first cell, a word or two, when all the others are known headings and one of them is a price."""
    if len(cells) < 3 or any(_head_role(c['t'], False) == 'desc' for c in cells):
        return None
    at = 1 if _head_role(cells[0]['t'], False) in ('no', 'x') else 0
    c, rest = cells[at], cells[at + 1:]
    if len(rest) < 2 or _head_role(c['t'], False) or not re.fullmatch(r"[A-Za-z][A-Za-z\s/.&'\u2019-]{4,28}", c['t'].strip()) or len(c['t'].split()) > 3:
        return None
    roles = [('eq' if eq_label(x['t']) or LCL_HEAD.match(x['t']) else _head_role(x['t'], True)) for x in rest]
    if not ocr:
        import quote_kinds
        if quote_kinds.kind({'type': c['t']}) != 'other' or any(not r for r in roles):
            return None
    return c if set(roles) & {'rate', 'amount', 'eq', 'amount_inc'} and sum(1 for r in roles if r) >= 2 and sum(1 for r in roles if not r) <= 1 else None


def header_of(row):
    """{'cols': [(role, x0, x1)], 'cur': 'MYR'|'USD'|''} when the row is a table header, else None. A price column for each
    container size ("20'GP | 40'HC") is a column of its own: ("eq:40HC", x0, x1)."""
    if len(row.cells) < 2 or money(' '.join(c['t'] for c in row.cells if not eq_label(c['t']))) and not re.search(r'\((?:rm|usd|myr)\)', row.text, _F):
        return None
    cols, seen_desc, lcl = [], False, ''
    cells = _split_heads(row.cells) if len(row.cells) <= 9 else row.cells
    sized = any(eq_label(c['t']) for c in cells)
    named = _first_heading(cells, getattr(row, 'ocr', False))
    for c in cells:
        eq = eq_label(c['t']) if seen_desc else ''
        if eq:
            cols.append(('eq:' + eq, c['x0'], c['x1']))
            continue
        ml = LCL_HEAD.match(c['t']) if seen_desc and sized else None                  # 1D22: "LCL / CBM" beside the sizes
        if ml:
            lcl = 'CBM' if re.match(r'cbm|m3', ml.group('u') or '', _F) and '/' not in c['t'][ml.end('u'):] else 'W/M'
            cols.append(('eq:LCL', c['x0'], c['x1']))
            continue
        k = 'desc' if c is named else _head_role(c['t'], seen_desc)
        if not k:
            if len(c['t']) > 30:
                return None
            continue
        if k == 'desc':
            if seen_desc:
                if re.match(r'\W*(?:details?|scope|specifications?|particulars?)\W*$', c['t'], _F) and cols and cols[0][0] != 'no':
                    cols.append(('remarks', c['x0'], c['x1']))         # 1D07: "Service | Details": more about it
                elif re.match(r'\W*(?:details?|scope|specifications?)\W*$', c['t'], _F):
                    cols.append(('remarks', c['x0'], c['x1']))
                continue
            seen_desc = True
        cols.append((k, c['x0'], c['x1']))
    # "Item | Description": the item column is the row number (1D03: "Item." on a scan too)
    plain = lambda c: re.sub(r'^\W+|\W+$', '', c['t']).lower()
    texts = {plain(c) for c in cells}
    if 'item' in texts and not texts & {'description', 'particulars', 'details', 'charges', 'butiran', 'perkara'}:
        d = next((c for c in cells if plain(c) != 'item' and _exact_role(c['t']) == 'desc' and re.match(r'\W*(?:descript|particular|charge|detail|service)', c['t'], _F)), None)      # 1D07: "Item | Code | Description of Charges"
        if d and cells.index(d) > next(k for k, c in enumerate(cells) if plain(c) == 'item'):
            item = next(c for c in cells if plain(c) == 'item')
            cols = [('no', item['x0'], item['x1'])] + [x for x in cols if x[1] not in (item['x0'], d['x0'])] + [('desc', d['x0'], d['x1'])]
            cols.sort(key=lambda x: x[1])
    if any(k == 'desc' for k, _, _ in cols) and 'item' in texts and texts & {'description', 'particulars', 'details', 'charges', 'butiran', 'perkara'}:
        item = next(c for c in cells if plain(c) == 'item')
        cols = [('no', item['x0'], item['x1'])] + [x for x in cols if not (x[1] == item['x0'] and x[2] == item['x1'])]
        if not any(k == 'desc' for k, _, _ in cols):
            d = next(c for c in cells if plain(c) in ('description', 'particulars', 'details', 'charges', 'butiran', 'perkara'))
            # 1D03: "Item | Charges | Basis | Total (RM)": the charges' names, not a price column as well (every fee was lost)
            cols = [x for x in cols if not (x[1] == d['x0'] and x[2] == d['x1'])]
            cols.append(('desc', d['x0'], d['x1']))
        cols.sort(key=lambda x: x[1])
    if any(k == 'tax' for k, _, _ in cols) and sum(1 for k, _, _ in cols if k == 'amount') >= 2 and cols[-1][0] == 'amount':
        cols[-1] = ('amount_inc',) + tuple(cols[-1][1:])                     # 1D07: "Amount | SST 6% | Total": the total has the tax in it
    if not any(k == 'rate' for k, _, _ in cols) and sum(1 for k, _, _ in cols if k == 'amount') >= 2:
        i = next(j for j, x in enumerate(cols) if x[0] == 'amount')
        cols[i] = ('rate',) + tuple(cols[i][1:])
    roles = {('eq' if k.startswith('eq:') else k) for k, _, _ in cols}
    if 'desc' in roles and not roles & {'rate', 'amount', 'eq', 'amount_inc'}:                 # 1D24: "Description | Charge Basis" over "RM 48.00 per CBM"
        cols = [('rate',) + tuple(x[1:]) if x[0] == 'unit' and any(c['x0'] == x[1] and re.match(r'\W*(?:charge|rate|price)', c['t'], _F) for c in cells) else x for x in cols]
        roles = {('eq' if k.startswith('eq:') else k) for k, _, _ in cols}
    if 'desc' not in roles or not roles & {'rate', 'amount', 'eq', 'amount_inc'}:
        return None
    cur = ''
    m = re.search(r'\((rm|myr|usd|sgd|eur)\)', row.text, _F)
    if not m:                                                          # 1D24: "USD / 20'GP | USD / 40'HC"
        said = [re.search(r'\b(rm|myr|usd|sgd|eur)\b', c['t'], _F) for c in cells if eq_label(c['t'])]
        m = said[0] if said and all(said) and len({x.group(1).upper() for x in said}) == 1 else None
    if m:
        cur = _CUR.get(m.group(1).upper(), '')
    # 1D07: "Rate per trip (RM)", "Price / Day": the unit of every price under it
    unit = ''
    for c in cells:
        mu = re.fullmatch(r'\W*(?:rm|myr|usd|sgd|eur)\s*(?:\bper\b|/)\s*(?P<u>[A-Za-z/]+)\W*', c['t'], _F)          # 1D52: "RM / CBM"
        if mu and unit_in(mu.group('u')) not in ('', 'UNIT', '%') and not eq_label(c['t']):
            unit = unit_in(mu.group('u'))
            continue
        mu = re.search(r'\b(?:rate|price|harga|kadar|cost|charges?)\b[^/]{0,12}?(?:\bper\b|/)\s*(?P<u>[A-Za-z/]+)', c['t'], _F)
        if mu and unit_in(mu.group('u')) not in ('', 'UNIT', '%') and _head_role(c['t'], True) in ('rate', 'amount'):
            unit = unit_in(mu.group('u'))
    return {'cols': cols, 'cur': cur, 'unit': unit, 'lcl': lcl}


# ── what each cell of a fee row says ────────────────────────────────────────────────────────────────────────────────
UNIT_ONLY = (r"(?:trips?|trp|sets?|cbm|m3|w\s*/\s*m|wm|rt|frt|b\s*/\s*l|bl|awb|shipments?|shpt|shipme\w*|lots?|ls|days?|hours?|hrs?|units?|nos?|pcs|"
             r"containers?|cntrs?|ctnrs?|ctrs?|cont|pcs?|pce|kgs?|tons?|tonnes?|mt|transactions?|transa\w*|txn|hari|jam|m3\s*/\s*(?:mt|ton)|cbm\s*/\s*(?:mt|ton)|20'|40'|teu|feu|%)")


_LEAST_TAIL = re.compile(r'\s*[,;/(\[+\u2013\u2014-]?\s*(?:(?:or|with|and|subject\s+to)\s+(?:a\s+)?)?\bmin(?:imum)?\b\.?\s*(?:charges?\s*)?[:=]?\s*(?:of\s+)?(?:' + CUR + r')?\s*\d.*$', _F)


def cell_kind(t, ocr=False):
    """('money', cur, value, unit) · ('pct', value, rest) · ('qty', n) · ('unit', unit) · ('min', value) · ('cond', c) ·
    ('dash',) · ('yn', bool) · ('text',)"""
    s = re.sub(r'^[:=\s]+', '', t.strip())
    if re.fullmatch(r'[-–—]+|n\s*/\s*a|nil|-', s, _F):
        return ('dash',)
    if re.fullmatch(r'(?:y|yes|n|no|sr|zr|ex|e|t|tx)', s, _F):
        return ('yn', bool(re.fullmatch(r'(?:y|yes|sr|t|tx)', s, _F)))
    m = re.fullmatch(r'(?:min(?:imum)?\.?\s*(?:charge)?\s*[:.]?\s*)(?:(?P<cur>' + CUR + r')\s*)?(?P<num>' + NUM + r')(?:\s*(?P<u>.+))?', s, _F)
    if m:
        return ('min', float(m.group('num').replace(',', '')), m.group('u') or '')
    # 1D72: "RM 30.00 W/M (min. RM 250.00)", "RM 95.00 W/M / min RM 150.00": the price and its unit, then the least that is paid
    low = _LEAST_TAIL.search(s)
    if low and low.start() > 2:
        k = cell_kind(s[:low.start()].rstrip(' ,;/(+-\u2013\u2014'), ocr)
        if k[0] == 'money':
            return k
    p = PCT.search(s)
    # 1C93: "Value +10%) x 0.3% OR": the percentage charged is the one multiplied by, not the one added to the value
    px = next((x for x in PCT.finditer(s) if re.search(r'[x\u00d7*]\s*$', s[:x.start()])), None)
    if p and px and px.start() > p.start():
        p = px
    if p and (p.start() == 0 or not money(s[:p.start()])):
        return ('pct', float(p.group('num').replace(',', '')), s[p.end():].strip())
    m = re.fullmatch(r'(?:x\s*|×\s*)(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(x|nos?\.?|units?|pcs|trips?|containers?|cntrs?|days?|hours?|hrs?|sets?|lots?'
                     r'|b\s*/\s*ls?|shipments?|orang|kali|unit|buah|lori|trailers?|lorries|trucks?)', s, _F)
    if m:
        w = (m.group(3) or '').lower()
        return ('qty', float(m.group(1) or m.group(2)), '' if w in ('x', 'kali', 'buah', 'orang') else unit_in(w))
    if ocr:
        v = ocr_number(s)
        if v is not None:
            return ('money', '', v, '')
    # a price cell: the amount first ("RM 250.00 / set", "USD 1,450.00", "180.00 per set", "1,200.00 sehala (per trip)")
    m = re.fullmatch(r'\s*(?P<neg>[-−–(]\s*)?(?:(?P<cur>' + CUR + r')\s*)?(?P<neg2>[-−–]\s*)?(?P<num>' + NUM + r')\)?\s*(?P<cur2>' + CUR + r')?\s*'
                     r'(?P<rest>(?:(?:per|each|setiap|sehala|sejam|sehari|setrip|nett?|only|sahaja|flat|fixed|firm|all[\s-]*in(?:clusive)?)\b.*|/.*|\(.*\)|[A-Za-z][\w/.\' ]{0,20})?)\s*', s, _F)
    if m and m.group('rest') and not re.match(r'(?:per|each|setiap|sehala|sejam|sehari|setrip|nett?|only|sahaja|flat|fixed|firm|all[\s-]*in(?:clusive)?)\b|/|\(', m.group('rest'), _F) \
            and not (re.fullmatch(r'[A-Za-z][A-Za-z0-9]{0,5}(?:\s*/\s*[A-Za-z0-9]{1,6})?', m.group('rest').strip()) and unit_in(m.group('rest'))) and not re.fullmatch(UNIT_ONLY, m.group('rest').strip(' .'), _F) and not re.fullmatch(r'\s*lump\s*-?\s*sum\s*|\s*(?:one\s+)?lot\s*', m.group('rest'), _F):
        m = m if ocr and re.search(r'\.\d{2}$', m.group('num')) and len(m.group('rest').strip()) <= 4 else None      # (1D07: "RM370.00 Is" on a scan is a price)
                                                   # "40ft flatbed trailer" is words, not a price ("50.00 SET", "2.00 M3/MT" are)
    if m and not re.fullmatch(r'\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}.*', s):
        cur = _CUR.get((m.group('cur') or m.group('cur2') or '').upper(), '')
        v = float(m.group('num').replace(',', '')) * (-1 if m.group('neg') or m.group('neg2') else 1)
        rest = m.group('rest') or ''
        return ('money', cur, v, unit_in(rest) if rest else '')
    c = cond_of(s, False)
    if c and len(s) <= 60:
        return ('cond', c)
    # a unit cell: "per trip", "trip", "lump sum", "M3/MT" — not "3-ton lorry" or "Lowbed trailer" (names)
    if len(s) <= 40 and unit_in(s) and not re.search(r'\d{2,}', s) and (
            re.match(r'(?:per|each|/|setiap|lump|sehala|sejam|sehari|setrip)\b', s, _F) or re.fullmatch(UNIT_ONLY, s.strip(' .'), _F)):
        return ('unit', unit_in(s))
    return ('text',)


def _assign(cells, centers):
    """Cells (sorted by x) to columns (sorted by x), keeping their order, nearest first — {cell index: column index}.
    A cell may be left out (at a high cost) when there are more cells than columns."""
    n, m = len(cells), len(centers)
    if not n or not m:
        return {}
    INF = float('inf')
    # cost[i][j]: the best for the first i cells on the first j columns
    cost = [[INF] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        cost[0][j] = 0.0
    for i in range(1, n + 1):
        cx = (cells[i - 1]['x0'] + cells[i - 1]['x1']) / 2
        for j in range(0, m + 1):
            best, how = cost[i - 1][j] + 1000.0, ('skip', j)          # this cell left out
            if j and cost[i][j - 1] < best:
                best, how = cost[i][j - 1], ('col', j - 1)             # this column left empty
            if j and cost[i - 1][j - 1] + abs(cx - centers[j - 1]) < best:
                best, how = cost[i - 1][j - 1] + abs(cx - centers[j - 1]), ('use', j - 1)
            cost[i][j], back[i][j] = best, how
    out, i, j = {}, n, m
    while i > 0:
        how = back[i][j]
        if how is None:
            break
        if how[0] == 'use':
            out[i - 1] = how[1]
            i, j = i - 1, j - 1
        elif how[0] == 'skip':
            i -= 1
        else:
            j -= 1
    return out


TEXT_ROLES = ('no', 'desc', 'unit', 'remarks', 'cur', 'sst', 'x')
NUM_ROLES = ('qty', 'rate', 'amount', 'min', 'fx', 'tax', 'taxpct', 'amount_inc')
SST_CODE = re.compile(r'^(?:sst-?\w{0,3}|sr|zr|tx|ex|es|os|na|n/a|gst-?\w{0,3})$', _F)
SST_NO = re.compile(r'^(?:sst-?(?:na|ex|es|os|0)|zr|ex|es|os|na|n/a|gst-?(?:na|zr|ex))$', _F)


def _split_cells(cells):
    """"350.00 4.30" and "3,055.15 SST-NA" are two columns printed close — one cell each, placed by where they sit."""
    out = []
    tok = r'(?:' + NUM + r'|\d+(?:\.\d+)?\s*%|sst-?\w{0,3}|sr|zr|tx)'
    for c in cells:
        t = c['t'].strip()
        nums = re.findall(r'\d[\d,]*(?:\.\d+)?', t)
        both = re.fullmatch(r'((?:(?:' + CUR + r')\s*)?' + NUM + r')\s+((?:optional|if\s+(?:any|required|applicable|needed|incurred|requested)|only\s+(?:if|when)\b.{0,24}|when\s+(?:required|applicable))\W*)', t, _F)
        if both:                                                             # 1D24: "165.06 Optional": the price and the remark beside it
            x = c['x0'] + (c['x1'] - c['x0']) * (len(both.group(1)) + .5) / len(t)
            out += [{'t': both.group(1), 'x0': c['x0'], 'x1': x - 1}, {'t': both.group(2), 'x0': x + 1, 'x1': c['x1']}]
            continue
        near = re.fullmatch(r'((?:per\s+|/\s*)?[A-Za-z][A-Za-z/ ]{0,18}?)\s*((?:(?:' + CUR + r')\s*)?\d[\d,]*\.\d{2})', t, _F)
        if near and unit_in(near.group(1)) not in ('', '%') and not re.fullmatch(CUR, near.group(1).strip(), _F) and re.fullmatch(r'(?:per\s+|/\s*)?' + UNIT_ONLY, near.group(1).strip(), _F):
            x = c['x0'] + (c['x1'] - c['x0']) * (near.start(2) / len(t))          # 1D72: "PER CONTAINER1,217.20": the unit ran into the price beside it
            out += [{'t': near.group(1).strip(), 'x0': c['x0'], 'x1': x - 1}, {'t': near.group(2), 'x0': x, 'x1': c['x1']}]
            continue
        dash = re.fullmatch(r'([-–—])\s+((?:per\s+|/\s*)?[A-Za-z][\w/ ]{0,14})', t)
        if dash and unit_in(dash.group(2)):                                   # 1D24: "- m3": no minimum, and the unit beside it
            w = max(1.0, c['x1'] - c['x0'])
            out += [{'t': dash.group(1), 'x0': c['x0'], 'x1': c['x0'] + w / len(t)}, {'t': dash.group(2), 'x0': c['x0'] + w * 2 / len(t), 'x1': c['x1']}]
        elif re.fullmatch(tok + r'(?:\s+' + tok + r')+', t, _F) and nums and all('.' in x or ',' in x for x in nums):   # not an OCR "790 00"
            parts = list(re.finditer(r'\S+(?:\s*%)?', t))
            w = max(1.0, c['x1'] - c['x0'])
            for m in parts:
                a = c['x0'] + w * m.start() / max(1, len(t))
                b = c['x0'] + w * m.end() / max(1, len(t))
                out.append({'t': m.group(0), 'x0': a, 'x1': b})
        else:
            out.append(c)
    return out


def _numeric(k):
    return k in NUM_ROLES or k.startswith('eq:')


def _priceless(f, r, head):
    """A fee of a scanned table whose price came as no figure ("Ocean Freight - 40HC | /cntr | PAS CYA OV"), or did not come at all."""
    if f['rate'] is not None or f['amount'] is not None or f['cond'] or f.get('_eq') or not re.search(r'[A-Za-z]{3}', f['description'] or ''):
        return False
    if cond_of(f['note'] + ' ' + f['description'], False) or TOTAL_RX.search(r.text) or re.match(r'\W*(?:incl|termasuk|note|nota|remark|valid|terms?\b)', f['description'], _F):
        return False
    at = [(_col_of(c, head['cols']), c['t']) for c in r.cells]
    price = [t for k, t in at if k in ('rate', 'amount', 'amount_inc') or k.startswith('eq:')]
    # something printed in the price column that is no figure, no dash and no word of a condition; or a numbered fee with its unit and nothing there
    return any(re.search(r'\w', t) and not re.fullmatch(r'\W*(?:n\W?a|nil|free|foc|x)\W*', t, _F) for t in price) and (f['_no'] is not None or bool(f['unit'])) \
        or not price and f['_no'] is not None and bool(f['unit'])


def _col_of(c, cols):
    """The header column a cell stands under: the one it overlaps most, else the nearest."""
    best, bo = None, 0.0
    for k, x0, x1 in cols:
        o = min(c['x1'], x1) - max(c['x0'], x0)
        if o > bo:
            best, bo = k, o
    if best:
        return best
    cx = (c['x0'] + c['x1']) / 2
    return min(cols, key=lambda col: abs(cx - (col[1] + col[2]) / 2))[0]


SECTION_RX = re.compile(r'^\(?(?:[A-H]|[IVX]{1,4}|\d{1,2})[.)]\s+\S|^(?:origin|destination|export|import|local|ocean|sea|air|freight|port|customs?|clearance'
                        r'|haulage|delivery|trucking|transport\w*|incidental|optional|additional|other|lain-lain|caj|surcharges?|handling|warehouse|shipping|charges?'
                        r'|(?:door|port|cfs|cy)[\s-]+to[\s-]+(?:door|port|cfs|cy))\b', _F)
TOTAL_RX = re.compile(r'\b(?:sub[\s-]*total|grand\s+total|total|jumlah|amount\s+due|total\s+payable|nett?\s+amount)\b', _F)
_SIGN_OFF = re.compile(r'^\W*(?:(?:(?:best|kind|warm(?:est)?|thanks?|thank\s+you|many\s+thanks|tq|tks|thks|with)\W*(?:and|&|n)?\s*)*(?:regards?|rgds|wishes)|yours\s+(?:faithfully|sincerely|truly)|sincerely|cheers|thanks?(?:\s+you)?|tq|tks|thks|terima\s+kasih|sekian(?:,?\s*terima\s+kasih)?|yang\s+benar'
                       r'|sent\s+from\s+my\b.*|get\s+outlook\s+for\b.*)\W*$', _F)
_POLITE = re.compile(r'^\W*(?:we\s+(?:hope|trust|look\s+forward)|(?:should|if)\s+you\s+(?:require|have|need)\s+(?:any|further)|please\s+(?:do\s+not\s+hesitate|feel\s+free)|person\s+in\s*-?\s*charge|assuring\s+you)\b', _F)
_DISCLAIMER = re.compile(r'\b(?:confidential(?:ity)?|intended\s+(?:recipient|solely|only)|disclaimer|virus|think\s+before\s+you\s+print|privileged|sent\s+from\s+my|get\s+outlook)\b', _F)
_ADDRESS_LINE = re.compile(r'\b(?:jalan|jln|lorong|lrg|persiaran|lebuh(?:raya)?|taman|tmn|kampung|kg\.|kawasan\s+perindustrian|industrial\s+(?:park|estate|area))\b', _F)
_CARGO_LINE = re.compile(r'^\W*(?:cargo|kargo|commodity|goods|barang|measurement|volume|weight|berat|dimensions?)\s*(?:details?|description|info(?:rmation)?|size)?\s*[:;]', _F)
_DATE_LINE = re.compile(r'^\W*(?:(?:quot\w+|issued?|our|print\w*)\s+)?(?:dated?|tarikh|expir\w+(?:\s+date)?|valid(?:ity)?(?:\s+(?:until|till|up\s+to|from|date|period|to))?|effective(?:\s+date)?)\s*[:\-]\s*(?:until\s+|from\s+)?[\dA-Z]', _F)
SKIP_RX = re.compile(r'\b(?:tel|fax|phone|h/?p|e-?mail|www\.|http|website|bank(?!\s*(?:charges?|fees?|commission|handling))|account\s+no|acc\.?\s+no|swift|iban|beneficiary|signature|authori[sz]ed'
                     r'|chop|regards|yours\s+(?:faithfully|sincerely|truly)|dear\s+(?:sir|madam|all)|thank\s+you|terima\s+kasih|sekian|dengan\s+hormat'
                     r'|computer[\s-]+generated|page\s+\d+\s+of|e\.\s*&\s*o\.\s*e|standard\s+trading\s+(?:terms|conditions?)|cop(?:y|ies)\s+(?:is\s+|are\s+)?available)\b', _F)
TERMS_HEAD = re.compile(r'^\W*(?:terms(?:\s*(?:&|and)\s*conditions?)?|term\s*(?:&|and)\s*conditions?|conditions?|remarks?|notes?|important\s+notes?|general\s+notes?|syarat(?:-syarat)?'
                        r'|terma(?:\s+dan\s+syarat)?|catatan|nota)\s*:?\s*$', _F)
EXCL_RX = re.compile(r'(?:\bexclud(?:e|es|ing|ed)\b|\bnot\s+includ(?:e|es|ed|ing)\b|\bexclusive\s+of\b|\btidak\s+termasuk\b|\bkecuali\b|\bdoes\s+not\s+cover\b'
                     r'|\bnot\s+covered\b|\bwithout\b)\s*[:\-]?\s*(?P<what>.+)', _F)
INCL_RX = re.compile(r'(?:\binclusive\s+of\b|\bincluding\b|\bincl\.?\s|\binclude[sd]?\b|\btermasuk\b)\s*[:\-]?\s*(?P<what>[^.;()]+)', _F)
INFO_RX = re.compile(r'\b(?:cargo|kargo|weight|berat|cbm|m3|dimension|packages?|pkgs?|cartons?|cases?|project|projek|consignee|attn|attention|kepada|to\s*:|quotation\s+no|quote\s+no|page|name|currency|address|alamat'
                     r'|ref|rujukan|date|tarikh|validity|valid|sah|payment|bayaran|term\s*:|incoterm|pol\b|pod\b|port\s+of|via|route|laluan)\b', _F)


def _names(text):
    """"import duty & taxes, inspection fees, port storage and demurrage." -> the names, as written."""
    t = re.sub(r'\s+', ' ', str(text or '')).strip(' .;:')
    t = re.sub(r'^(?:the\s+following|all|any)\s*:?\s*', '', t, flags=_F)
    parts = re.split(r'\s*(?:,|;|\band\b|\bdan\b|\bserta\b|\bplus\b|\+|\bsuch\s+as\b|\be\.g\.|\bi\.e\.|\bincluding\b|\bseperti\b)\s*', t, flags=_F)
    out = []
    for p in parts:
        p = re.sub(r'^(?:the|all|any|charges?\s+for|caj)\s+', '', p.strip(' .;:()'), flags=_F)
        p = re.sub(r'\s+(?:are|is)\s+(?:included|excluded|not\s+included)$', '', p, flags=_F)
        if 1 < len(p) <= 60 and not re.fullmatch(r'(?:etc|others?|so\s+on|dll|lain-lain)\.?', p, _F):
            out.append(p[:1].upper() + p[1:])
    return out[:12]


def _clean_desc(t):
    t = re.sub(r'^\W*(?:\d{1,2}[.)]|[•\-–*·o]|[a-h][.)])\s+', '', str(t or '').strip())
    # "We are pleased to offer a lump sum price for …" -> "Lump sum price for …"
    t = re.sub(r'^(?:we\s+(?:are\s+pleased\s+to|would\s+like\s+to|hereby)\s+(?:offer|quote|propose)(?:\s+you)?|please\s+find(?:\s+below)?'
               r'|(?:kindly|please)\s+(?:note|be\s+informed|be\s+advised)(?:\s+that)?|note\s+that'
               r'|kami\s+(?:ingin\s+)?(?:menawarkan|mengemukakan))\s+(?:our\s+|a\s+|an\s+|the\s+)?', '', t, flags=_F)
    t = re.sub(r'\s+(?:will\s+be\s+|shall\s+be\s+|is\s+|are\s+)?(?:charged|billed|subject\s+to)\s+(?:an?\s+)?(?:additional|extra|surcharge)?\s*(?:of)?\s*$', '', t, flags=_F)
    t = re.sub(r'\s+(?:can|may|could)\s+be\s+(?:arranged|provided|offered|purchased)(?:\s+(?:at|for))?\s*$|\s+(?:is|are)\s+available(?:\s+at)?\s*$', '', t, flags=_F)
    t = re.sub(r'^(?:an?|the)\s+', '', t, flags=_F)
    t = re.sub(r'\s*(?:will\s+be\s+charged|is\s+charged|are\s+charged|shall\s+be\s+charged|charged|will\s+be|is|are|at|of|@|:|=|-|–|—|for|dikenakan|ialah|sebanyak)\s*$',
               '', t, flags=_F)
    t = re.sub(r'\s*(?:will\s+be\s+charged|is\s+charged|are\s+charged|charged|dikenakan)\s*(?:at|of)?\s*$', '', t, flags=_F)
    t = re.sub(r'\s*[|\[\]{}]+\s*$|^\s*[|\[\]{}]+\s*', '', t)
    t = re.sub(r'\s+[|]\s+', ' ', t)
    t = t.strip(' :;,-–—=.')
    return t[:1].upper() + t[1:200] if t else ''


# ── header fields ───────────────────────────────────────────────────────────────────────────────────────────────────
MONTHS = {'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'ogo': 8, 'sep': 9, 'oct': 10, 'okt': 10,
          'nov': 11, 'dec': 12, 'dis': 12}


def day_no_year(text, dated):
    """1D68: "valid until 15 Jan", "till 31/1", "Validity: Jan 2027" on a paper dated 28 December 2026 -> the first such day
    on or after the date of the paper ('' when that is more than seven months away: then nobody can say which year is meant)."""
    import calendar
    import datetime
    s = str(text or '')
    m = re.search(r'\b(?:jan|feb|mar|apr|may|mei|jun|jul|aug|ogo|sep|oct|okt|nov|dec|dis)[a-z]*\.?\s*,?\s+(20\d\d)\b', s, _F)
    if m and not re.search(r'\d{1,2}(?:st|nd|rd|th)?\s*(?:of\s+)?$', s[:m.start()], _F):
        mo, y = MONTHS[m.group(0)[:3].lower()], int(m.group(1))
        return f'{y:04d}-{mo:02d}-{calendar.monthrange(y, mo)[1]:02d}'
    try:
        day0 = datetime.date.fromisoformat(str(dated or '')[:10])
    except ValueError:
        return ''
    word = r'\b(?:until|till|til|to|by|before|on|sehingga|hingga|sampai|valid\w*|expir\w*(?:\s+date)?)\s*[:\-]?\s*(?:the\s+)?'
    m = re.search(word + r'(\d{1,2})(?:st|nd|rd|th)?\s*(?:of\s+)?[-\s]?([A-Za-z]{3,9})\b(?!\s*,?\s*\d{2,4}\b)', s, _F)
    if m and re.fullmatch(r'(?:jan|feb|mar|apr|may|mei|jun|jul|aug|ogo|sep|oct|okt|nov|dec|dis)[a-z]*', m.group(2), _F):
        d, mo = int(m.group(1)), MONTHS[m.group(2)[:3].lower()]
    else:
        m = re.search(word + r'(\d{1,2})/(\d{1,2})(?![\d/.%-])(?!\s*(?:days?|hrs?|hours?|week|month))', s, _F)
        if not m:
            return ''
        d, mo = int(m.group(1)), int(m.group(2))
    for y in (day0.year, day0.year + 1):
        try:
            day = datetime.date(y, mo, d)
        except ValueError:
            continue
        if day >= day0:
            return day.isoformat() if (day - day0).days <= 214 else ''
    return ''


def iso_date(text):
    """2026-12-31, 31/12/2026 (day first), 31-12-26, 31 Dec 2026, 31 Disember 2026, Dec 31, 2026 -> 'YYYY-MM-DD' or ''."""
    import datetime
    s = str(text or '')

    def ok(y, mo, d):
        y = y + 2000 if y < 100 else y
        try:
            return datetime.date(y, mo, d).isoformat() if 1990 < y < 2100 else ''
        except ValueError:
            return ''
    s = re.sub(r'(?<=\d[-/.]\d) (?=\d[-/.]\d{4}(?!\d))', '', s)                   # "26/1 1/2026", a figure of a scan standing apart
    m = re.search(r'\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b', s)
    if m:
        return ok(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r'\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b', s)
    if m:
        return ok(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    m = re.search(r'\b(\d{1,2})(?:st|nd|rd|th|ST|ND|RD|TH)?[\s\-/.]*([A-Za-z]{3,9})\.?[\s\-/.,]*(\d{4}|\d{2})\b', s)
    if m and m.group(2)[:3].lower() in MONTHS:
        return ok(int(m.group(3)), MONTHS[m.group(2)[:3].lower()], int(m.group(1)))
    m = re.search(r'\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th|ST|ND|RD|TH)?,?\s+(\d{4})\b', s)
    if m and m.group(1)[:3].lower() in MONTHS:
        return ok(int(m.group(3)), MONTHS[m.group(1)[:3].lower()], int(m.group(2)))
    return ''


COMPANY = re.compile(r'\b(?:sdn\.?\s*bhd|bhd|berhad|pte\.?\s*ltd|ltd|limited|llc|inc|plc|co\.|company|corporation|enterprise|trading|logistics?'
                     r'|shipping|forwarding|forwarders?|transport\w*|haulage|agency|lines|cargo|express|services|freight|crane|lift|marine|pengangkutan)\b', _F)


CO_SUFFIX = re.compile(r"\b(?:Sdn\.?\s*Bhd\.?|Sdn\.?\s*Berhad|Berhad|Bhd\.?|Pte\.?\s*Ltd\.?|Pvt\.?\s*Ltd\.?|Co\.?,?\s*Ltd\.?|Ltd\.?|Limited|L\.?L\.?C\.?|Inc\.?|PLT|GmbH|B\.?V\.?)(?![A-Za-z])", _F)
NOT_SUPPLIER = re.compile(r'^\W*(?:to|kepada|attn|attention|dear|re|ref|date|tarikh|no|company|customer|client|consignee|shipper|att|bill\s+to|'
                          r'ship\s+to|deliver(?:y)?\s+to|messrs|m/s|penerima|pelanggan|syarikat)\b', _F)


def name_case(x):
    """A company or place printed in capitals, written as a name: long words capitalised, short ones kept as codes —
    "EXAMPLE HAULAGE SDN BHD" -> "Example Haulage Sdn Bhd", "ABC GROUP" -> "ABC Group", "CFS WAREHOUSE" -> "CFS Warehouse"."""
    x = str(x or '').strip()
    if not x or not x.isupper():
        return x
    def one(w):
        core = re.sub(r'[^A-Za-z]', '', w)
        if core.lower() in ('sdn', 'bhd', 'pte', 'ltd', 'co', 'inc', 'plc', 'and', 'of', 'the', 'dan'):
            return w[:1] + w[1:].lower() if core.lower() not in ('and', 'of', 'the', 'dan') else w.lower()
        if len(core) <= 3 or re.search(r'\d', w):
            return w
        return w[:1] + w[1:].lower()
    out = ' '.join(one(w) for w in x.split())
    return out[:1].upper() + out[1:]


def _co_name(t):
    """A company's name in a cell or a sentence: the words in capitals before "Sdn Bhd" / "Pte Ltd" / "Ltd" …
    ("… you shall name EXAMPLE CO Sdn Bhd, its employees" → "EXAMPLE CO Sdn Bhd")."""
    for m in CO_SUFFIX.finditer(t):
        words = re.findall(r"[^\s]+", t[:m.start()])
        name = []
        for w in reversed(words):
            core = w.strip(",;:")
            if w.endswith((',', ';', ':')) and name:
                break
            if re.fullmatch(r"(?:[A-Z0-9][\w.'&\-]*|&|\([A-Za-z.]{1,12}\)|and|dan|of)", core) and len(name) < 7:
                name.insert(0, core)
                if w != core and w.endswith((',', ';', ':')):
                    break
                continue
            break
        while name and name[0].lower() in ('and', 'dan', 'of', '&'):
            name.pop(0)
        before = words[len(words) - len(name) - 1].strip(',;:').lower() if len(words) > len(name) else ''
        if before in ('to', 'door', 'for', 'untuk', 'ke', 'kepada', 'consignee', 'attn', 'messrs', 'm/s', 'dear', 'client', 'customer', 'site', 'deliver'):
            continue
        if name and any(re.search(r'[A-Z]{2,}|[A-Z][a-z]', w) for w in name):
            full = (' '.join(name) + ' ' + m.group(0)).strip()
            if not re.search(r'boiler\s*mech', full, _F):
                return re.sub(r'\s{2,}', ' ', full)
    return ''


PRICED = re.compile(r'(?:\b(?:' + CUR + r')(?=\s*\d|\b)|\$|\d\s*/\s*(?:trip|day|hour|container|cbm|m3|kg|set|unit)\b|\b(?:rates?|prices?|amount|charges?|costs?|harga|caj|kadar|tariff|freight|fees?|quot\w*|sebut\s+harga)\b)', _F)


def _unpriced(rows):
    """The pictures and files attached to an e-mail with no price in them (a packing list, a shipping mark, a map):
    their numbers are not fees and their names are not the supplier."""
    by_src = {}
    for r in rows:
        if r.src and r.src != 'body':
            by_src.setdefault(r.src, []).append(r.text)
    return {k for k, v in by_src.items() if not PRICED.search('\n'.join(v))}


_TRADES = re.compile(COMPANY.pattern + r'|\b(?:movers?|rentals?|hauliers?|carriers?|trucking|lorry|resources|ventures?|solutions|engineering|machinery|brothers|sons|group|global|holdings|supplies|equipment)\b', _F)


def _tail_company(body):
    """1D45 · a message that ends without "Regards": "Robin" over "Orion Lavish Trading", its address or telephone under it. The company in the last lines, written
    alone, under a person's name or over an address; '' when there is none."""
    last = body[-9:]
    small = sum(1 for r in body if r.text.islower()) >= .6 * max(1, len(body))      # everything in small letters
    person = lambda t: re.fullmatch(r"\W*(?:(?:mr|ms|mrs|en|encik|puan|cik)\.?\s+)?[A-Za-z][a-z'.]+(?:\s+[A-Za-z][A-Za-z'.]*){0,3}\W*", t) is not None and not _TRADES.search(t) and (small or not t.strip().islower())      # noqa: E731
    for i in range(len(last) - 1, 0, -1):
        t = re.sub(r'\s+', ' ', last[i].text).strip(' |*,.')
        w = re.findall(r"[A-Za-z][\w'&.-]*", t)
        if QP.priced(t):
            break
        if not _TRADES.search(t) or not 2 <= len(t.split()) <= 7 or re.search(r'[:@?]|\d{3}|\b(?:manager|executive|director|department|dept|division|team|sales|officer|coordinator|boiler\s*mech|quotation|charges?|rates?|prices?|please|we|our|your|not|the|is|are|for)\b', t, _F) \
                or NOT_SUPPLIER.search(t) or not small and sum(x[0].isupper() for x in w) < .8 * len(w):
            continue
        under = last[i + 1].text if i + 1 < len(last) else ''
        if person(last[i - 1].text) or _ADDRESS_LINE.search(under) or re.match(r'\W*(?:tel|h/?p|hp|phone|mobile|fax|no\.?\s*\d|lot\b|\+?\d[\d -]{7,})', under, _F):
            return name_case(t.title() if t.islower() else t)
    return ''


def _supplier(rows, doc):
    """The company that quotes: a company name (… Sdn Bhd, … Pte Ltd) in the letterhead, a page's footer or the e-mail's
    signature, one that is the e-mail sender's own (its words in the sender's address) first — never BoilerMech, never a
    "To:" / "Attn:" / "Company:" line or the delivery address under "Deliver to:", never a packing list's shipping mark;
    else the e-mail's sender, or a name in capitals at the very top. Written as printed, in mixed case when the
    quotation writes it so anywhere."""
    skip = _unpriced(rows)
    pages = [r for r in rows if r.src != 'body' and r.src not in skip]
    body = [r for r in rows if r.src == 'body']
    by_page = {}
    for r in pages:
        by_page.setdefault(r.page, []).append(r)
    first = by_page.get(min(by_page)) if by_page else []
    top = set(id(r) for r in (first or [])[:10])
    foot = set(id(r) for p in by_page.values() for r in p[-8:])
    sign = set(id(r) for r in body[-30:])
    dom = str(doc.get('fromEmail') or '').split('@')[-1].lower()
    root = re.sub(r'[^a-z]', '', dom.split('.')[0]) if dom and dom.split('.')[0] not in ('gmail', 'yahoo', 'hotmail', 'outlook', 'live', 'icloud') else ''
    best, seen, forms = None, {}, {}
    # 1D03: who the goods go to ("End user: …", "Transportation to :" with the name under it) quotes nothing, wherever else the name stands
    to_rx = r'\b(?:to|deliver\w*(?:\s+to)?|ship\s+to|consignee|end\s+user|penerima)\s*:'
    fold = lambda n: re.sub(r'\W|sdn|son|bhd', '', n.lower())
    receivers, before = set(), ''
    for r in [x for x in rows if x.src not in skip]:
        for k_, c in enumerate(r.cells):
            t = c['t'].strip()
            m = re.search(to_rx + r'\s*(.{4,80})$', t, _F)
            name = _co_name(m.group(1)) if m else _co_name(t) if k_ == 0 and re.search(to_rx + r'\s*$', before, _F) else ''
            if name and len(fold(name)) >= 4:
                receivers.add(fold(name))
        before = r.text
    receivers = {x for x in receivers if not (root and x.startswith(root[:5]))}
    prev = ''
    for i, r in enumerate([x for x in rows if x.src not in skip]):
        after_to = re.search(r'\b(?:to|deliver\w*(?:\s+to)?|ship\s+to|consignee|end\s+user|address|alamat|penerima)\s*:?\s*$', prev, _F)
        prev = r.text
        for c in r.cells:
            t = c['t'].strip()
            if len(t) < 4 or NOT_SUPPLIER.search(t) or t.startswith(':') or re.search(r'\bbm\s*green\s*tech\b', t, _F):
                continue
            name = _co_name(t)
            if not name:
                continue
            key = re.sub(r'\W', '', name.lower())
            if fold(name) in receivers and not (any(r is x for x in (first or rows)[:2]) and len(name) >= .8 * len(t)):
                continue
            seen[key] = seen.get(key, 0) + 1
            if not name.isupper():
                forms.setdefault(key, name)
            if after_to and c is r.cells[0]:
                continue                 # the delivery address under "Transportation to:"
            alone = len(name) >= 0.55 * len(re.sub(r'\(\s*[\dA-Z\-]{5,}\s*\)', '', t).strip())
            words = re.findall(r'[a-z]+', name.lower())
            mine = bool(root) and bool(words) and (root.startswith(words[0]) and len(words[0]) >= 3
                                                   or ''.join(w[0] for w in words[:-2] if w) == root[:max(2, len(words) - 2)])
            score = (3 if alone else 0) + (2 if id(r) in top else 0) + (2 if id(r) in foot else 0) + (3 if id(r) in sign else 0) + (4 if mine else 0)
            if best is None or score > best[0]:
                best = (score, i, name, key)
    if best and (best[0] >= 2 or seen.get(best[3], 0) > 1):
        return name_case(forms.get(best[3], best[2]))[:160]
    after = next((k for k, r in enumerate(rows) if r.src in ('body', rows[0].src) and _SIGN_OFF.match(r.text)), None) if rows else None
    for r in rows[after + 1:after + 8] if after is not None else []:      # 1D06: "Regards / Mr Example / Example Transport": no Sdn Bhd in it
        t = r.text.strip(' |*')
        if COMPANY.search(t) and len(t.split()) <= 7 and not re.search(r'[:@\d]|\b(?:manager|executive|director|department|dept|division|team|sales|officer|coordinator|boiler\s*mech)\b', t, _F) and not NOT_SUPPLIER.search(t):
            return name_case(t)[:160]
    ended = _tail_company(body)
    if ended:
        return ended[:160]
    if doc.get('senderCompany'):
        return str(doc['senderCompany']).strip()[:160]
    if re.search(r'\bpacking\s+list\b', ' '.join(r.text for r in (first or rows)[:14]), _F) and not re.search(r'\bquotation|\bsebut\s+harga', ' '.join(r.text for r in rows[:40]), _F):
        return ''                            # no quotation at all: a word of its heading is no supplier
    for r in (first or rows)[:6]:
        for c in r.cells:
            t = c['t'].strip()
            if len(t) < 4 or NOT_SUPPLIER.search(t) or re.search(r'boiler\s*mech', t, _F) or re.search(r':\s*$|^\W*(?:\w+\s+){0,2}\w+\s*:\s*\S', t) or len(re.findall(r'\d', t)) > 3 or QP.priced(t) \
                    or re.search(r'\b(?:quotation|sebut\s+harga|invoice|tel|fax|jalan|lot\s+\d|no\.\s*\d|kawasan|taman|wisma|menara|suite|level|floor)\b', t, _F) \
                    or iso_date(t) or money(t):
                continue
            letters = re.sub(r'[^A-Za-z]', '', t)
            if any(x and x in fold(t) for x in receivers) or _head_role(t, True) or _head_role(t, False) or re.search(r'\b(?:packing\s+list|subsidiary|items?\s+code|end\s+user|delivery\s+order|purchase\s+(?:order|requisition)|price\s+list|freight\s+cost|rate\s+sheet)\b', t, _F):
                continue
            caps_ = [w for w in re.findall(r"[A-Za-z][\w'&.-]*", t) if w.lower() not in ('and', 'of', 'the', 'dan')]
            if re.match(r'\W*[-•*]\s', t) or not letters.isupper() and (len(caps_) > 8 or sum(w[0].isupper() for w in caps_) < .8 * len(caps_)):
                continue                     # a sentence or a list item with "crane" or "transport" in it
            if COMPANY.search(t) or (len(letters) >= 6 and letters.isupper() and len(t) <= 60 and ':' not in t):
                return name_case(re.sub(r'\s{2,}', ' ', t))[:160]
    return name_case(best[2])[:160] if best else ''


_LABELS = (('from', r'(?:place\s+of\s+)?origin|from|pick[\s-]*up(?:\s+(?:from|at|point|address|location))?|collection(?:\s+(?:from|point))?|loading\s+(?:point|place|at)|place\s+of\s+(?:receipt|loading)|dari|asal'),
           ('to', r'(?:final\s+|place\s+of\s+)?destination|to|deliver(?:y)?\s+(?:to|at|point|address|location)|place\s+of\s+delivery|unloading\s+(?:point|place|at)|drop[\s-]*off(?:\s+(?:point|at))?|ke|destinasi'),
           ('pol', r'pol|port\s+of\s+loading|loading\s+port'), ('pod', r'pod|port\s+of\s+discharge|discharge\s+port|destination\s+port'), ('attn', r'attn|attention|u\.?\s*p\.?'))
_LAB_RX = [(k, re.compile(r'^\W*(?:' + p + r')\s*(?P<c>[:\-–]|$)\s*(?P<v>.*)$', _F)) for k, p in _LABELS]


def _whole_places(t):
    """1D22: "Shanghai, China to Boilermech, Subang" — the country or the state after a town that is known belongs to the place, it does
    not end it. Its comma is written "__" for the patterns that stop at a comma (put back by _place_commas)."""
    if ',' not in t:
        return t
    import route_side
    names, towns = route_side._known()
    last = {k for k, _ in names} | {w.upper() for w in route_side._STATE_WORDS} | {'SUBANG', 'MALAYSIA'}
    parts = re.split(r'\s*,\s+', t)
    out = parts[0]
    for x in parts[1:]:
        before = re.findall(r"[A-Za-z][\w'.]*", out)[-3:]
        after = re.findall(r"[A-Za-z][\w'.]*", x)[:3]
        town = any(' '.join(before[-n:]).upper() in towns or before[-n:] and before[-1].upper() == 'BOILERMECH' for n in (1, 2, 3))
        area = any(' '.join(after[:n]).upper() in last for n in (1, 2, 3))
        out += ('__ ' if town and area and re.match(r'[A-Za-z]', x) else ', ') + x
    return out


def _place_commas(v):
    return re.sub(r'__(?= )', ',', v) if isinstance(v, str) else v


_FEE_NAMED = re.compile(r'\b(?:clearance|declaration|customs?|permit|duty|duties|tax|thc|terminal|handling|document\w*|licen[cs]e|forwarding|charges?|fees?)\b', _F)


def _labelled(rows):
    """{'from', 'to', 'pol', 'pod', 'attn'}: a label at the start of a cell, its value after the colon or in the next cell."""
    out, ours, seen = {}, '', []

    def under(c, r):                             # 1D72: "To | Port Klang" whose colon the scan lost, right under "From | Shanghai"
        return any(k == 'from' and p == r.page and abs(x - c['x0']) <= 6 and 0 < r.y - y <= 30 for k, p, x, y in seen) and re.fullmatch(r'\W*[A-Za-z]{2,12}\W*', c['t'])
    for r in rows:
        for i, c in enumerate(r.cells):
            for k, rx in _LAB_RX:
                m = rx.match(c['t'].strip())
                if not m or k in out:
                    continue
                v = m.group('v').strip(' :.-–')
                if not v and i + 1 < len(r.cells):
                    v = r.cells[i + 1]['t'].strip(' :.-–')
                    if re.search(r':\s*$|^[^:]{2,24}:\s', r.cells[i + 1]['t']):
                        v = ''                                      # the next label, not a value
                # a place: a few words with a letter, no price, not the buyer's own name after "To :"
                if not v or len(v) > 70 or money(v) and re.search(r'\b(?:rm|usd|myr)\b', v, _F) or not re.search(r'[A-Za-z]{3}', v) \
                        or k == 'to' and (re.search(r'\bsdn\b|\bbhd\b|\bmr\b|\bms\b|\bmrs\b', v, _F) or not re.search(r'[:\-–]', c['t'] + ''.join(x['t'].strip()[:1] for x in r.cells[i + 1:i + 2])) and not under(c, r)) or iso_date(v):
                    continue
                if re.fullmatch(r'\W*(?:(?:please\s+)?(?:see|refer(?:\s+to)?|as(?:\s+per)?|per)\s+(?:the\s+)?(?:table|list|rates?|below|above|attach\w*|schedule|appendix|annex)|various|multiple|several)\b.{0,24}', v, _F):
                    continue                                         # 1D33: "Destination : as below" is no place
                if k == 'to' and re.search(r'boiler\s*mech', v, _F) and re.match(r'\W*(?:to|ke)\b', c['t'], _F):
                    ours = ours or v                                # 1D22: "To: Boilermech" is who it is for, unless "From:" is a place
                    continue
                out[k] = re.split(r'\s{2,}|\s+(?=(?:Date|Tel|Fax|Attn|Ref|Validity|Quotation)\s*(?:No\.?)?\s*:)', v)[0].strip(' ,.')
                seen.append((k, r.page, c['x0'], r.y))
                if k in ('from', 'to') and re.match(r'\W*(?:(?:final\s+)?(?:origin|destination)|place\s+of|pick|collection|loading|unloading|deliver)', c['t'], _F):
                    out['_' + k] = True                              # 1D24: "Origin: …" says a place; "From: …" may be a person
    if ours and 'to' not in out and out.get('from'):
        import route_side
        if route_side.where(out['from'])[0]:
            out['to'] = ours.strip(' ,.')
    return out


def _valid_end(text):
    """1D29 · the last day of a validity: "21 Nov 2026 - 20 Jan 2027", "from 1/12/2026 until 31/12/2026" end on the later date (the first
    one was taken, and the quotation had expired the day it was made)."""
    if re.search(r'\b20[2-9]\d\b.*[A-Za-z]\W{0,2}(?:20|2[A-Za-z])\W*$', text, _F):
        text = re.sub(r'\W{0,2}(?:20|2[A-Za-z])\W*$', '', text)                # 1D72: "to 31 October 20", cut off at the edge of the page, is not the year 2020
    D = sorted(_dates_in(text)) if re.search(r'\d\s*(?:-|–|—|to|until|till|thru|through|up\s+to|hingga|sehingga)\s*(?:the\s+)?[\dA-Za-z]', text, _F) else []
    if len(D) == 1:                          # 1D72: "From 28 December 2026 to 11 January" (no year, or cut off at the edge of the page): the first such day after it
        m = re.search(r'\d{2,4}\W*(?:-|\u2013|\u2014|to|until|till|thru|through|up\s+to|hingga|sehingga)\s*(?:the\s+)?(?P<d>\d{1,2})(?:st|nd|rd|th)?\s*(?:of\s+)?(?:(?:[-\s/]?\s*(?P<w>[A-Za-z]{3,9})\.?)|/(?P<n>\d{1,2}))(?:\W{0,2}(?:20\d?|2))?\W*$', text, _F)
        mo = (MONTHS.get(m.group('w')[:3].lower()) if m.group('w') else int(m.group('n'))) if m else None
        for y in (int(D[0][:4]), int(D[0][:4]) + 1) if mo and 1 <= mo <= 12 else ():
            day = f"{y:04d}-{mo:02d}-{int(m.group('d')):02d}"
            if iso_date(day) and day > D[0]:
                return day
        if re.match(r'\W*(?:\w+\W+){0,2}?(?:from|between|dari)\b', text, _F) and re.search(r'\d{2,4}\W*(?:-|\u2013|\u2014|to|until|till|hingga|sehingga|and)\W*\S', text, _F):
            return ''                        # "From 1 September 2026 to (unreadable)": the first day is not the last one
    return D[-1] if len(D) == 2 and D[0] < D[1] else iso_date(text)


_OTHER_DAY = re.compile(r'(?:\bexpir\w*|\bvalid\w*|\bdue|\bluput|\btamat|\be\.?t\.?[ad]\.?|\bsailing|\bclosing|\barrival|\bdeparture)\W*$', _F)      # 1D67: "Expiry date:" is not the day of the quotation


def _valid_after(sent, at):
    """1D67 · "Date: 28/12/2026   Valid until: 31/01/2027" on one line: the day after the word is the validity (the first one, the day of the
    quotation, was taken: it had expired the day it was made). "Validity: 30 days" beside a date is counted from the date, below."""
    tail = sent[at:]
    m = re.search(r'\b\d{1,3}\s*\)?\s*(?:\w{3,9}\s*\)?\s*)?(?:calendar\s+|working\s+)?(?:days?|weeks?|months?|hari|minggu|bulan)\b', tail[:60], _F)
    if m and not iso_date(tail[:m.start()]) and not re.search(r'\b(?:until|till|up\s+to|hingga|sehingga)\b', tail, _F):
        return ''
    return _valid_end(tail) if iso_date(tail) and not re.search(r'\bdays?\s+(?:from|after|of)\b', tail, _F) else _valid_end(sent)


def _meta(rows, doc):
    skip = _unpriced(rows)
    info = [r for r in rows if r.src not in skip and (not SKIP_RX.search(r.text) or re.search(r'valid|sah', r.text, _F) or QP.priced(r.text) and len(r.text) > 40 or re.search(r"\bfrom\s+[A-Z][\w ,.'&-]{2,50}\s+to\s+[A-Z]", r.text))]
    head = rows[:16]
    out = {'supplier': _supplier(rows, doc)}
    all_text = '\n'.join(r.text for r in rows)
    # the quotation no.
    # (1C93: a dash before the number is a scan's mark — "Quotation No.: —QT26000001")
    REF = (r'(?:\bquotation|\bquote|\bsebut\s+harga|\bqtn)\b\s*(?:no\.?|number|#|ref\.?)?\s*(?:[1lI|!]\s*(?=[:;]))?[:;.]?\s*[\u2014\u2013~_]?\s*([A-Z0-9][A-Z0-9\-/.]{2,30})',
           r'(?:(?:\bno\.?\s*)?(?:\bour\s+ref|\byour\s+ref|\bref(?:erence)?|\brujukan)|(?<![\w.])no\.?)\s*(?:no\.?)?\s*[:.]\s*[\u2014\u2013~_]?\s*([A-Z0-9][A-Z0-9\-/.]{2,30})')
    # 1C93: a quotation sent as a picture in an e-mail has its number at the top of the picture, not of the e-mail; and
    # "REFERENCE ABCD260001 // XYQ26_19" is written without a colon (looked for after "Quotation No.:" on the page)
    extra, per_src = [], {}
    for r in rows[len(head):]:
        per_src[r.src] = per_src.get(r.src, 0) + 1
        if r.src and r.src != 'body' and per_src[r.src] <= 12:
            extra.append(r)
    NOCOLON = (r'(?i:\b(?:our\s+ref(?:erence)?|reference|ref\.?))\s+([A-Z]{2,}[A-Z0-9]*\d[A-Z0-9]*(?:[-_/.][A-Z0-9]+)*'
               r'(?:\s*//\s*[A-Z]{2,}[A-Z0-9]*\d[A-Z0-9]*(?:[-_/.][A-Z0-9]+)*)?)')
    for rx, where in ((REF[0], head), (REF[1], head), (NOCOLON, head + extra), (REF[0], extra), (REF[1], extra)):
        for r in where:
            if rx is NOCOLON:
                m = re.search(rx, r.text)
                got = m.group(1)[:60] if m and len(m.group(1)) >= 8 and not iso_date(m.group(1)) else ''
            else:
                got = next((m.group(1).strip('.') for m in re.finditer(rx, r.text, _F)
                            if re.search(r'\d', m.group(1)) and not iso_date(m.group(1)) and not re.fullmatch(r'[\d.]{1,4}', m.group(1))
                            and not re.search(r'\b(?:project|projek|job|customer|cust|po|p\.o\.?|enquiry|inquiry)\W*$', r.text[:m.start()], _F)      # 1D67: "Project Ref: PB0958"
                            and not re.match(r'\s*,?\s*(?:jalan|jln|lorong|taman|lot|blok|block|bangunan|wisma|menara|kawasan|persiaran)\b', r.text[m.end():], _F)), '')
            if got:
                if r.ocr and re.search(re.escape(got) + r'\s\d{1,2}[/-]\d{3,}(?![\d/-])', r.text) and re.search(r'\d$', got):
                    got = re.sub(r'\s', '', re.search(re.escape(got) + r'\s\d{1,2}[/-]\d{3,}', r.text).group(0))      # 1D29: "ALX/Q268 1/7530"
                if r.ocr and re.search(r'[-/]\d{1,3}$', got):                # 1D72: "QTN/2605-7 132": a gap inside the last number
                    whole = next((c['t'].strip(' .:$') for c in r.cells if re.fullmatch(re.escape(got) + r'\s\d{2,4}', c['t'].strip(' .:$'))), '')
                    if whole and len(re.search(r'\d+ \d+$', whole).group(0)) <= 7 and not re.fullmatch(r'20\d\d', whole.split()[-1]):
                        got = whole.replace(' ', '')
                if r.ocr:                                                   # QT-, QUO- with its Q read as an O or a 0
                    got = re.sub(r'^[O0](?=T[-/]?\d)|^[O0](?=UO[-/]?\d)', 'Q', got)
                    got = re.sub(r'^QU[GCQD0](?=[-/]?\d)', 'QUO', got)
                    got = re.sub(r'^[O0](?=2[4-9][/-]\d{2,}$)', 'Q', got)                  # Q26/489
                out['quotationNo'] = got
                break
        if out.get('quotationNo'):
            break
    if not out.get('quotationNo'):                                          # 1D68: "Ref No | QT-26-0125" in two cells, with no colon
        for r in head:
            v = next((b['t'].strip() for a, b in zip(r.cells, r.cells[1:]) if re.fullmatch(r'\W*(?:our\s+)?ref(?:erence)?\.?\s*(?:no\.?|number)?\W*', a['t'], _F)), '')
            if re.fullmatch(r'[A-Z0-9][A-Z0-9\-/._]{2,30}', v, _F) and re.search(r'\d', v) and not iso_date(v):
                out['quotationNo'] = v
                break
    # the date
    for r in head:
        m = next((m for m in re.finditer(r'(?:date|tarikh|dated)\s*[:.]?\s*(?=(.{6,30}))', r.text, _F) if not _OTHER_DAY.search(r.text[:m.start()])), None)
        d = iso_date(m.group(1)) if m else ''
        if d and re.search(r're-?quote|revised|revisi|semakan', r.text, _F):
            later = [iso_date(x) for x in re.split(r'//|\||;|,|\band\b', r.text[m.start():])]
            d = ([x for x in later if x] or [d])[-1]
        if d:
            out['date'] = d
            break
    if not out.get('date'):
        for k, r in enumerate(head[:-1]):
            for c in r.cells:
                if re.fullmatch(r'\W*(?:date|tarikh|dated|quote\s+date|quotation\s+date)\W*', c['t'], _F):
                    below = [x for x in head[k + 1].cells if min(x['x1'], c['x1']) - max(x['x0'], c['x0']) > -12]
                    d = next((iso_date(x['t']) for x in below if iso_date(x['t'])), '')
                    if d:
                        out['date'] = d
                        break
            if out.get('date'):
                break
    if not out.get('date'):
        for r in head[:8]:
            d = iso_date(r.text)
            if d and not re.search(r'valid|sah|until|till|expir', r.text, _F):
                out['date'] = d
                break
    if not out.get('date') and doc.get('date'):
        out['date'] = iso_date(doc.get('date'))
    if not out.get('date') and (doc.get('sent') or re.match(r'\s*(?:fw|fwd)\s*:', str(doc.get('subject') or ''), _F)):
        # 1C93: an e-mail with no date printed: the day it was sent — a forwarded one, the day the quotation in it was sent
        sent = iso_date(str(doc.get('sent'))[:10])
        if re.match(r'\s*(?:fw|fwd)\s*:', str(doc.get('subject') or ''), _F):
            fm_ = re.search(r'\n\s*(?:sent|date)\s*:\s*([^\n]{6,60})', '\n' + str(doc.get('body') or ''), _F)
            sent = iso_date(fm_.group(1)) if fm_ else ''
        if sent:
            out['date'] = sent
    # the validity: the sentence that says it — one with a date first ("valid till 30-11-2026" over "**Valid from 1st to 30th Nov")
    HOLD = r'\b(?:good|firm|open|holds?|effective|applicable|only|remain\w*|stands?|rate|price|offer)\s+(?:until|till|up\s+to|to)\s+(?:the\s+)?\d|\b(?:sehingga|hingga)\s+\d{1,2}\s*[a-z/-]'     # "this offer is good until 15 January 2027"
    VAL = r'\bvalid|\bvalidity|\bsah\s+(?:sehingga|hingga|sampai|untuk)|\btempoh\s+sah|\bexpir(?:y|es|ation)'
    found = []
    for r in rows:
        cells = [c['t'].strip() for c in r.cells]
        paired = False
        for j, ct in enumerate(cells):
            if len(cells) > 2 and re.search(VAL, ct, _F) and len(ct) <= 40 and j + 1 < len(cells) and not iso_date(ct) and (ct.endswith(':') or iso_date(cells[j + 1])) \
                    and not re.search(r':\s*$|^\W*ref\b', cells[j + 1], _F) and re.search(r'[A-Za-z0-9]{2,}', cells[j + 1]):
                found.append((f'{ct} {cells[j + 1]}'.strip(' .*'), _valid_end(cells[j + 1]), f'{ct} {cells[j + 1]}'))
                paired = True
        if paired:
            continue
        for sent in re.split(r'(?<=[.;])\s+(?=[A-Z])', r.text):
            m = re.search(VAL, sent, _F) or (re.search(HOLD, sent, _F) if iso_date(sent) and not re.search(r'\b(?:free|storage|etd|eta|vessel|closing)\b', sent, _F) else None)
            if m and not re.search(r'\bpassport|\bpermit\s+valid|\bvalid\s+import\s+licen', sent, _F):
                note = sent[max(0, m.start() - 12):] if m.start() > 40 else sent
                found.append((re.sub(r'^\W*(?:\d{1,2}[.)]\s+|[a-z][.)]\s+)?', '', note).strip(' .*')[:160], _valid_after(sent, m.start()), sent))
    found = [x for x in found if not re.fullmatch(r'\W*(?:validity|valid|sah|tempoh\s+sah)\W*(?:ref\s*\d*\W*)?', x[0], _F)]
    worked = lambda x: re.search(r'\bend\s+of\s+(?:the|this)\s+month|\b(?:hujung|akhir)\s+bulan|\bend\s+(?:of\s+)?[A-Za-z]{3,9}\b|\bfrom\s+\d{1,2}(?:st|nd|rd|th)?\s+(?:to|until|till|-)\s+\d', x[2], _F)
    pick = next((x for x in found if x[1]), None) or next((x for x in found if worked(x)), None) or (found[0] if found else None)
    if pick:
        out['validityNote'] = pick[0]
        if pick[1]:
            out['validUntil'] = pick[1]
        else:
            m = re.search(r'\bvalid\w*\s+from\s+\d{1,2}(?:st|nd|rd|th)?\s+(?:to|until|till|-)\s+(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?(?:\s+(\d{4}))?', pick[2], _F)
            e = re.search(r'\bend\s+(?:of\s+)?([A-Za-z]{3,9})\b(?:\s+(\d{4}))?', pick[2], _F)
            if m and m.group(2)[:3].lower() in MONTHS and (m.group(3) or out.get('date')):
                y = int(m.group(3) or out['date'][:4])
                out['validUntil'] = iso_date(f'{m.group(1)} {m.group(2)[:3]} {y}')
                if not m.group(3) and out['validUntil'] and out['validUntil'] < out['date'][:10]:      # 1D68: "1st to 31st Jan" said in December
                    out['validUntil'] = iso_date(f'{m.group(1)} {m.group(2)[:3]} {y + 1}')
            elif out.get('date') and (re.search(r'\bend\s+of\s+(?:the|this)\s+month|\b(?:hujung|akhir)\s+bulan', pick[2], _F)
                                      or e and e.group(1)[:3].lower() in MONTHS):
                import calendar
                y, mo = int(out['date'][:4]), int(out['date'][5:7])
                if e and e.group(1)[:3].lower() in MONTHS:
                    m2 = MONTHS[e.group(1)[:3].lower()]
                    y = int(e.group(2)) if e.group(2) else (y + 1 if m2 < mo else y)
                    mo = m2
                out['validUntil'] = f'{y:04d}-{mo:02d}-{calendar.monthrange(y, mo)[1]:02d}'
            else:
                near = next((d_ for d_ in (day_no_year(x[2], out.get('date')) for x in found) if d_), '')
                if near:
                    out['validUntil'] = near
    # 1D03: the values that stand beside their own label, column by column ("Origin : Example Port A | Destination : Example Port B")
    lab = _labelled(rows[:40])
    for k, name in (('from', 'origin'), ('to', 'destination'), ('pol', 'pol'), ('pod', 'pod'), ('attn', 'contact')):
        v = lab.get(k)
        if v:
            out['_' + name] = v
    # payment, contact, consignee, project
    for key, rx in (('payment', r'(?:payment(?:\s+(?:terms?|conditions?))?|credit\s+terms?|terma\s+bayaran|bayaran)\s*[:\-]\s*([^.;\n]{2,40})'),
                    ('contact', r'(?:\b(?:attn\b|attention\s*[:.]|attention\s+(?=(?-i:(?:Mr|Ms|Mrs|Mdm|Miss|En|Encik|Cik|Pn|Puan|Dato|Tn|Tuan|Pak|Bu|[A-Z][a-z]+ [A-Z]))))\s*[:.]?|\bu\.?\s?p\.?\s*:)\s*([^,;\n]{2,60})'),
                    ('consignee', r'\b(?:consignee|deliver(?:y)?\s+to|site\s+address|penerima)\s*:\s*([^;\n]{2,120})'),
                    ('project', r'\b(?:project|projek|job\s+no|p\.?o\.?\s*no)\s*(?:no\.?)?\s*[:#]?\s*([A-Z]{1,4}[-\s]?\d{3,}(?:-\d+)?)')):
        m = re.search(rx, all_text, _F)
        if m:
            out[key] = m.group(1).strip(' .')
    if out.get('_contact') and out.get('contact') and out['contact'].startswith(out['_contact'][:8]):
        out['contact'] = out['_contact']
    out.pop('_contact', None)
    # the shipment: mode, direction, term, route, ports, cargo
    # what the quotation says of itself before its fee tables comes first ("FCL import, 2 x 40HC …" — not a fee named
    # "Export documentation" in the table)
    first_head = next((i for i, r in enumerate(info) if header_of(r)), None)
    pre = '\n'.join(r.text for r in info[:first_head if first_head is not None else 14])
    lead = str(doc.get('subject') or '') + '\n' + pre + '\n' + '\n'.join(r.text for r in info[:24])
    fees_text = '\n'.join(r.text for r in info[:80])
    if re.search(r'\bLCL\b|\bconsol', lead, _F):
        out['mode'] = 'LCL'
    elif re.search(r'\bFCL\b|\b\d\s*x\s*(?:20|40|45)\s*\'?\s*(?:gp|hc|hq|ft|dc)?|\b(?:20|40)\s*\'?\s*(?:gp|hc|hq)\b|\bcontainer\s+(?:haulage|unstuffing|stuffing)\b'
                   r'|\b(?:20|40|45)\s*(?:\'|ft\b|feet\b|footer\b)(?!\s*-?\s*(?:flat\s*-?\s*bed|trailer|low\s*-?\s*(?:bed|loader)|platform|open|side|lorry|truck|prime|semi))', lead, _F):
        out['mode'] = 'FCL'
    elif re.search(r'\b(?:per|/)\s*(?:cbm|m3|w\s*/\s*m)\b|\b(?:chargeable|round\s+up)\s+cbm|\bm3\s*/\s*(?:mt|ton)', fees_text, _F) \
            and re.search(r'\b(?:sea\s*freight|ocean|vessel|port|b\s*/\s*l|bill\s+of\s+lading|shipping)\b', lead + '\n' + fees_text, _F):
        out['mode'] = 'LCL'
    elif re.search(r'\bair\s*(?:freight|export|import|cargo|port|way)|\bairport\b|\bawb\b', lead, _F):
        out['mode'] = 'Air'
    elif re.search(r'\bcourier\b', lead, _F):
        out['mode'] = 'Courier'
    elif re.search(r'\bbarge\b|\blct\b|landing\s+craft|break\s*-?\s*bulk|conventional', lead, _F):
        out['mode'] = 'Conventional'
    elif re.search(r'\blorry|\blori\b|\btruck|\btrailer|\bhaulage|\btransport|\bpengangkutan|\bcrane|\blifting|\bdelivery\b', lead, _F):
        out['mode'] = 'Land'
    em = re.search(r"\b(\d{1,2})\s*[x×]\s*((?:20|40|45)\s*'?\s*(?:ft|gp|dc|dv|hc|hq)?)", pre, _F)
    if em:
        out['_eq'], out['_eqn'] = eq_label(em.group(2)), int(em.group(1))
    dm = re.search(r'\b(export|eksport|import)\b', pre, _F) or re.search(r'\b(export|eksport|import)\b', lead, _F)
    # 1C93: else the file's name ("… IMPORT QUOTATION.pdf")
    fm = re.search(r'(?<![A-Za-z])(export|eksport|import)(?![A-Za-z])', str((doc.get('source') or {}).get('name') or ''), _F)
    if dm:
        out['direction'] = 'Import' if dm.group(1).lower() == 'import' else 'Export'
        # 1D24: said by its fees only ("Import customs clearance"): the places of the route know better, when they are known
        out['_weak'] = not re.search(r'\b(export|eksport|import)\b', str(doc.get('subject') or '') + '\n' + '\n'.join(
            r.text for r in info[:first_head if first_head is not None else 24] if not money(r.text) and not _FEE_NAMED.search(r.text)), _F)
    elif fm:
        out['direction'] = 'Import' if fm.group(1).lower() == 'import' else 'Export'
    elif out.get('mode') == 'Land':
        out['direction'], out['_weak'] = 'Domestic', True
    m = re.search(r'\b(door[\s-]*to[\s-]*door|door[\s-]*to[\s-]*port|port[\s-]*to[\s-]*door|port[\s-]*to[\s-]*port)\b', lead, _F)
    lt = re.search(r'\b(?:inco\s*-?\s*terms?|trade\s+terms?|shipment\s+terms?|delivery\s+terms?|terma\s+penghantaran)\s*[:\-]?\s*(EXW|FOB|FCA|CFR|CIF|CPT|CIP|DAP|DPU|DDP|FOT|FAS)\b'
                   r'(?:[ \t]+([A-Z][A-Za-z]+(?:[ \t]+[A-Z][A-Za-z]+){0,3}))?', '\n'.join(x.text for x in rows[:40]), _F)
    if lt:
        out['term'] = (lt.group(1).upper() + (' ' + lt.group(2) if lt.group(2) else ''))[:40]
    elif m:
        out['term'] = re.sub(r'[\s-]+', ' ', m.group(1)).capitalize()
    else:
        m = re.search(r'\b(EXW|FOB|FCA|CFR|CIF|CPT|CIP|DAP|DPU|DDP|FOT|FAS)\b(?:[ \t]+([A-Z][A-Za-z]+(?:[ \t]+[A-Z][A-Za-z]+){0,3}))?', lead)
        if m:
            out['term'] = (m.group(1) + (' ' + m.group(2) if m.group(2) else ''))[:40]
    # 1D24: "Origin: … / Destination: …" written on the paper is its route — "Haulage to Port Klang" among its fees was taken for it
    if out.get('_origin') and out.get('_destination'):
        import route_side
        if lab.get('_from') and lab.get('_to') or route_side.where(out['_origin'])[0] and route_side.where(out['_destination'])[0]:
            out['origin'], out['destination'] = name_case(out['_origin']), name_case(out['_destination'])
    ports = bool(out.get('_pol') and out.get('_pod'))
    subject = re.sub(r'^\s*(?:(?:re|fw|fwd)\s*:\s*)+', '', str(doc.get('subject') or ''), flags=_F).strip()
    if subject:                                                              # an e-mail's subject says the route when its text does not
        info = info[:24] + [Row([{'t': subject, 'x0': 0, 'x1': 500}], page=0, y=0, src='body')] + info[24:]
        first_head = first_head if first_head is not None else None
    if not out.get('origin'):                                        # 1D24: "Route : Port A - Port B" before "Haulage from the works to Port A | 560.00" among the fees
        for r in info[:first_head if first_head is not None else 14]:
            m = re.match(r'\W*(?:laluan|route|routing|trade\s+lane|lane)\s*[:–-]\s*([A-Z][\w.&\' ]{1,40}?)\s*(?:\s(?:to|ke|[-–>→]+)\s)\s*([A-Z][\w.&\' ]{1,40}?)(?=\s*(?:[,.;(]|$))', _whole_places(r.text), _F)
            if m:
                out['origin'], out['destination'] = name_case(m.group(1).strip()), name_case(m.group(2).strip())
                break
    said_ = [r for r in info[:25] if r.text == subject or not money(r.text)]
    for r in said_ + ([] if ports else [r for r in info[:25] if not any(r is x for x in said_)]) if not out.get('origin') else []:
        t = _whole_places(r.text)
        m = re.search(r'(?:^|[:,;—–-]\s*|\b(?:from|dari|ex)\s+)([A-Z][\w.&\'() ]{1,60}?)\s*(?:→|->|=>|–>|—>)\s*([A-Z][\w.&\' ]{1,60}?)(?=\s*(?:[,.;(]|$|\s+via\b))', t) \
            or re.search(r'\b(?:from|dari|ex)\s+([A-Za-z][\w.&\' ]{1,60}?)(?:\s*\([^)]{1,14}\))?\s+(?:to|ke)\s+([A-Za-z][\w.&\' ]{1,60}?)(?=\s*(?:[,.;:(|]|$|\s+(?:per|by|via|@|for|untuk|sehala|seperti|bagi|pada|dengan|with|on|as\s+(?:follows|below)|below|berikut|is|are|was|has|have|had|at|will|shall|would|can|could|using|guna|pakai|includ\w+|inclusive|excl\w*|whichever|which|harga|ialah|adalah|only|and|rm|usd|myr|(?:in|within)\s+\d|\d+\s*[x×])\b|\s+[-–—]\s))', t, _F)
        if m and re.search(r'\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun|\d+\s*(?:am|pm)|today|now|our|we|time)\b', m.group(1) + ' ' + m.group(2), _F):
            m = None                                                 # "from Monday to Friday"
        if m and (re.match(r'(?:be|get|do|make|have|go|the\s+(?:above|following)|you|us|our)\b|(?:RM|USD|MYR)\s*\d', m.group(2), _F) or re.match(r'(?:pls|please|kindly|price|rate|lcl$|fcl$|change|reduce|increase|adjust)', m.group(1), _F)):
            m = None
        if m:
            o = re.sub(r'^(?:(?:lcl|fcl|air|sea|land|road|domestic|export|import|delivery|transport(?:ation)?|haulage|trucking|door\s+to\s+door|re)\s+)+', '',
                       m.group(1).strip(), flags=_F).strip(' :-—')
            o = re.split(r'[,—–]\s*', o)[-1].strip()
            dst = m.group(2).strip()
            o, dst = (re.sub(r'^(?:the|our)\s+', '', x, flags=_F) for x in (o, dst))
            o, dst = ('' if re.fullmatch(r'(?:your|the|same|this|site|factory|port|warehouse|\s|and|yard|location|place|premises?|of|loading|discharge|origin|destination|door|cy|cfs|pol|pod|terminal|depot)+', x, _F) and not re.search(r'your', x, _F) else x for x in (o, dst))
            def tidy(x):
                x = re.sub(r'^(?:door|cfs|cy|warehouse)\s+', '', x.strip(), flags=_F)
                c = CO_SUFFIX.search(x)
                if c and x[c.end():].strip(' ,'):
                    x = x[c.end():].strip(' ,')        # "… Sdn Bhd Example Town": the town
                return name_case(x)     # "PKG" stays a code
            if o and dst and len(o) <= 60:
                out['origin'], out['destination'] = tidy(o), tidy(dst)
                v = re.search(r'\bvia\s+([^/()]+?)\s*/\s*([^)]+?)\s*\)', t, _F)
                if v:
                    out['pol'], out['pod'] = v.group(1).strip(), v.group(2).strip()
                break
    if not out.get('origin'):
        for r in info[:24]:
            m = re.search(r'\b(?:laluan|route|routing)\s*[:\-–]\s*([A-Z][\w.&\' ]{1,40}?)\s+(?:to|ke|[-–>→]+)\s+([A-Z][\w.&\' ]{1,40}?)(?=\s*(?:[,.;(]|$))', _whole_places(r.text), _F)
            if m:
                out['origin'], out['destination'] = name_case(m.group(1).strip()), name_case(m.group(2).strip())
                break
    if not out.get('origin') and ports and not re.search(r'\d{3}|/', out['_pol'] + out['_pod']):
        out['origin'], out['destination'] = name_case(out['_pol']), name_case(out['_pod'])
    if not out.get('origin'):
        # "Our rates for 2 x 40HC import, Example Port A to Example Site:" — a route after a comma in a line about the shipment
        for r in info[:first_head if first_head is not None else 14] + [x for x in info[:25] if x.text == subject]:
            if not re.search(r'\b(?:import|export|lcl|fcl|haulage|transport\w*|delivery|shipment|rates?|freight|lorry|truck\w*|air|sea|land|cargo)\b', r.text, _F):
                continue
            line = _whole_places(r.text)
            line = re.sub(r'^\W*(?:' + _K_SUBJ + r')\s*[:\uff1a]\s*(?:(?:re|fw|fwd)\s*:\s*)*', '', line, flags=_F)
            if r.text == subject or line != _whole_places(r.text):                            # 1D43: "RFQ sea freight Port A to Port B": the place begins after the words of the matter
                line = re.sub(r'^(?:(?:rfq|rfp|request|for|quotation|quote|enquiry|inquiry|urgent|new|revised|sea|ocean|air|land|road|freight|shipment|charges?|rates?|import|export|lcl|fcl|transport(?:ation)?|haulage|delivery|from|of|(?=\w*\d)[\w./-]+)\b[\s:/,\u2013-]*)+(?=[A-Z][\w.&\' ]{1,40}?\s+to\s)', '', line, flags=_F)
            m = re.search(r'(?:^|[,;:]\s*)([A-Z][\w.&\' ]{1,40}?)\s+to\s+([A-Z][\w.&\' ]{1,40}?)(?=\s*[:.,;(]|\s*$|\s+(?:via|per|by|for|untuk)\b)', line)
            if m and not (QP._is_service(m.group(1)) and money(r.text)) and not re.match(r'(?:RM|USD|MYR)\s*\d', m.group(2)) and not re.search(r'\d', m.group(1)) and not re.match(r'(?:pls|note|price|rates?|can|able|happy|glad|ok|noted|further|reference|regard\w*|lcl$|fcl$|please|kindly|refer|reply|thank|welcome|subject|according|due|pleased|dear|hi|hello|our|we|i)\b', m.group(1), _F):
                out['origin'], out['destination'] = name_case(m.group(1).strip()), name_case(m.group(2).strip())
                break
    if not out.get('origin'):
        # the route alone on its line, the prices under it
        for k, r in enumerate(info[:14]):
            m = re.fullmatch(r"\W*([A-Z][\w.&' ]{2,40}?)\s+(?:to|ke|→|->)\s+([A-Z][\w.&' ]{2,40}?)\W*", _whole_places(r.text))
            if m and QP._is_service(m.group(1)):
                continue                                             # 1D24: "Haulage to Port Klang" is a fee of the list
            if m and any(QP.priced(x.text) or money(x.text) for x in info[k + 1:k + 4]) and not re.search(r'\b(?:mon|tues|wednes|thurs|fri|satur|sun)day|\b(?:dear|hi|please|pls|attn)\b|\d', r.text, _F):
                out['origin'], out['destination'] = name_case(m.group(1).strip()), name_case(m.group(2).strip())
                break
    if not out.get('origin'):
        m = re.search(r'\bpol\s*/\s*pod\s*[:\-]?\s*(.{2,60}?)\s+[-–—]\s+(.{2,80})', lead, _F)
        if m:
            def place(x):
                x = re.sub(r'\((?:lcl|fcl|air|sea)\)|\([^()]{25,}\)?|\(\s*\)', ' ', x, flags=_F)
                x = re.sub(r'\b(?:door|cfs|cy|warehouse)\b', ' ', x, flags=_F)
                x = re.sub(r'\(\s*([^()]+?)\s*\)', r'(\1)', re.sub(r'\s{2,}', ' ', x)).strip(' ,-–—(')
                x = re.sub(r'\s*\([^()]*$', '', x).strip()
                return name_case(x)
            if place(m.group(1)) and place(m.group(2)):
                out['origin'], out['destination'] = place(m.group(1)), place(m.group(2))
    if not out.get('origin'):
        # both on one line ("POL: Shanghai   POD: Port Klang"): each ends where the next label starts (1D22)
        po = re.search(r'\b(?:port\s+of\s+loading|loading\s+port|pol)\s*[:\-]\s*([^;\n]{2,60}?)(?=\s+(?:port\s+of\s+discharge|discharge\s+port|destination(?:\s+port)?|pod|et[ad]|vessel|carrier|validity)\s*[:\-]|[;\n]|$)', lead, _F) \
            or re.search(r'\b(?:port\s+of\s+loading|loading\s+port|pol)\s*[:\-]\s*([^;\n]{2,60})', lead, _F)
        pd = re.search(r'\b(?:port\s+of\s+discharge|discharge\s+port|pod)\s*[:\-]\s*([^;\n]{2,60})', lead, _F)
        if po and pd and not re.search(r'/', po.group(0)):
            fix = lambda x: name_case(x.strip(' .'))
            out['origin'], out['destination'] = fix(po.group(1)), fix(pd.group(1))
    if not out.get('origin') and not out.get('destination'):
        # one end only: "the lorry to Example Town is RM 1,100", "ex Example Port", "nak hantar ke Example Tapak"
        for r in info[:first_head if first_head is not None else 14] + [x for x in info[:25] if x.text == subject]:
            for x in QP.sentences(r.text):
                if not QP._is_service(x) and not QP.priced(x) and not re.search(r'\b(?:rates?|prices?|quotation|harga)\b', x, _F) or re.search(r'^\W*(?:to|attn|kepada)\s*:', x, _F):
                    continue
                m = re.search(r"\b(?:to|ke)\s+((?!Unload|Load|Lift|Deliver|Suppl|Provid|Install)(?:[A-Z][\w'’&.-]*)(?:\s+(?:[A-Z][\w'’&.-]*|of|de|\d+))*)", x)
                if m and not out.get('destination') and not re.match(r'(?:RM\s*\d*|USD|MYR|US\$?|SST|PO|Mr|Ms|Dear|You|Your|Our|We|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|Door|Port$|Site$)', m.group(1)) \
                        and re.search(r'\b(?:lorr|truck|trailer|transport|deliver|haul|freight|ship|send|trip|hantar|lori|footer|container|move|charge|rate|price|cost|offer|liner|vessel|lcl|fcl|\d\s*\'?\s*(?:hc|gp|ft)\b)', x[:m.start()] + ' ' + x[m.end():m.end() + 40], _F):
                    out['destination'] = name_case(re.sub(r'\s+(?:RM|USD|MYR)\s*\d.*$|\s+\d+$', '', m.group(1).strip(' .')))
                if m and out.get('destination') and not out.get('origin'):
                    o = re.search(r"((?:[A-Z][\w'’&.-]*\s+){1,5})$", x[:m.start()])          # "Lorry 10 ton Example Port to Example Town"
                    w = re.sub(r'^(?:(?:lorry|trucking|truck|transport|trailer|delivery|deliver|haulage|freight|rate|price|dear|hi|from|route|laluan|sea|air|land|lcl|fcl|[A-Z]{1,2})\s+)+', '', o.group(1), flags=_F).strip() if o else ''
                    if w and not re.match(r'(?:Our|The|We|Please|Kindly|Rates?|Prices?|Charges?|Cost)\b', w):
                        out['origin'] = name_case(w)
                if not m and not out.get('destination'):
                    m = re.search(r"\b(?:unload|lift|install|deliver|erect|crane|rigging|shift)\w*\b[^.;]{0,70}?\bat\s+(?:the\s+)?((?:[A-Z][\w'’&.-]*)(?:\s+[A-Z][\w'’&.-]*)*)", x)
                    if m and not re.match(r'(?:RM|USD|MYR|US\$|Our\b|Your\b|We\b)', m.group(1)):
                        out['destination'] = name_case(m.group(1).strip(' .'))
                m = re.search(r"\bex[\s-]+((?:[A-Z][\w'’&.-]*)(?:\s+[A-Z][\w'’&.-]*)*)", x)
                if m and not out.get('origin') and not re.match(r'(?:RM|USD|MYR|SST|GST|Works?$)', m.group(1)):
                    out['origin'] = name_case(m.group(1).strip(' .'))
    if not doc.get('_under') and (str(doc.get('body') or '').strip() or doc.get('_printed')) and not (out.get('origin') and out.get('destination')):
        # 1D06: a supplier answers "RM 1,350 per trip": where from and to is in our own enquiry under it
        lines = str(doc['body']).split('\n') if str(doc.get('body') or '').strip() else doc['_printed']
        parts = _thread(lines)
        used = next((x for x in parts if _offers(lines[x[0]:x[1]])), parts[0])
        for x in parts:
            if x is used or x[0] < used[0]:
                continue
            low = {'body': '\n'.join(re.sub(r'^\s*(?:>\s?)+', '', y) for y in lines[x[0]:x[1]]), 'subject': x[2], 'pages': [], '_under': True}
            got = _meta(rows_of(low), low)
            o, d = got.get('origin'), got.get('destination')
            if (o or d) and not out.get('origin') and not out.get('destination'):
                out['origin'], out['destination'] = o or '', d or ''
            elif o and not out.get('origin') and d and out.get('destination') and (d.lower() in out['destination'].lower() or out['destination'].lower() in d.lower()):
                out['origin'] = o
            for k_ in ('cargo', 'project'):
                if got.get(k_) and not out.get(k_):
                    out[k_] = got[k_]
            if out.get('origin') and out.get('destination'):
                break
    out.update({k: _place_commas(out[k]) for k in ('origin', 'destination', 'pol', 'pod') if out.get(k)})
    a, b = out.pop('_origin', ''), out.pop('_destination', '')
    if not out.get('origin') and a and b:
        out['origin'], out['destination'] = name_case(a), name_case(b)
    if out.pop('_weak', False):
        import route_side
        try:
            out['direction'] = route_side.trade(out) or out['direction']
        except Exception:  # noqa: BLE001 — a help only
            pass
    for k in ('pol', 'pod'):
        v = out.pop('_' + k, '')
        if v and not out.get(k):
            out[k] = name_case(v)
    for key, rx in (('pol', r'\b(?:pol|port\s+of\s+loading|loading\s+port)\s*[:\-]\s*([^,;\n]{2,60})'),
                    ('pod', r'\b(?:pod|port\s+of\s+discharge|discharge\s+port|destination\s+port)\s*[:\-]\s*([^,;\n]{2,60})')):
        m = re.search(rx, lead, _F)
        if m and not out.get(key):
            out[key] = m.group(1).strip(' .')
    cargo = {}
    CARGO_W = r'\b(?:cargo|kargo|weight|berat|gross|nett?|chargeable|volume|isipadu|measurements?|dimensions?|dims?|packages?|pkgs?|cases?|crates?|pallets?|cartons?|kgs?|tonnes?)\b'
    for r in info[:40]:
        t = r.text
        if money(t) and re.search(r'\b(?:rm|usd|myr)\b', t, _F) or header_of(r):
            continue
        if not re.search(CARGO_W, t, _F) and not (first_head is None or info.index(r) < first_head):
            continue            # a fee's "2.00 M3/MT" in the table is not the cargo
        m = re.search(r'\b(?:chargeable|total)?\s*(?:cbm|volume|measurement)\s*[:|]?\s*(' + NUM + r')\s*(?:cbm|m3|m³)?\s*$', t, _F)
        if m and 'cbm' not in cargo and float(m.group(1).replace(',', '')) < 500:
            cargo['cbm'] = float(m.group(1).replace(',', ''))
        m = re.search(r'chargeable\s+weight\s*[:\-]?\s*(' + NUM + r')\s*kgs?', t, _F) or re.search(r'(?<![-+<>≥≤\d.,])(?<!above )(?<!below )(?<!over )(?<!under )(?<!up to )(' + NUM + r')\s*kgs?\b(?!\s*(?:&|and)\s+(?:above|up)|\s*\+)', t, _F)      # (1D33: "+45kg" is a rate's weight step)
        if m and 'kg' not in cargo:
            cargo['kg'] = float(m.group(1).replace(',', ''))
        m = re.search(r'(' + NUM + r')\s*(?:cbm|m3|m³)\b', t, _F)
        if m and 'cbm' not in cargo:
            cargo['cbm'] = float(m.group(1).replace(',', ''))
        m = re.search(r'\b(\d{1,4})\s*(packages?|pkgs?|cases?|crates?|cartons?|pallets?|pieces|pcs|units?|bundles?|skids?)\b', t, _F)
        if m and 'pkgs' not in cargo:
            cargo['pkgs'] = f'{m.group(1)} {m.group(2).lower()}'
    if cargo:
        out['cargo'] = cargo
    m = re.search(r'\b(?:sst|service\s+tax|sales\s+tax|cukai\s+perkhidmatan)\s*(?:@|of|at|rate)?\s*(\d{1,2}(?:\.\d+)?)\s*%', all_text, _F) \
        or re.search(r'(\d{1,2}(?:\.\d+)?)\s*%\s*(?:sst|service\s+tax)', all_text, _F)
    if m:
        out['sstPercent'] = float(m.group(1))
    try:
        _mail_facts(out, rows, doc)
    except Exception:  # noqa: BLE001 — a help only: the reading stands without it
        pass
    return out


_PLACE_HEAD = (('pol', r'^(?:departure|loading|origin|pick\s*-?\s*up|from)\s*(?:place|port|point|city)?$|^(?:place|port)\s+of\s+(?:departure|loading|origin|receipt)$'),
               ('pod', r'^(?:destination|discharge|arrival|to)\s*(?:place|port|point|city)?$|^(?:place|port)\s+of\s+(?:destination|discharge|delivery|arrival)$'))
# 1D68: "Origin: Subang | Destination: Jakarta" over "Equipment: 2 x 40HC | Project No: PB0981": what stands below is the next label, not a port
_LABEL_CELL = re.compile(r':\s*$|^\W*(?:equipment|container|size|cargo|commodity|project|job|ref(?:erence)?|quot\w*|date|valid\w*|expir\w*|customer|client|attn|attention|contact|tel|fax|e-?mail|payment|terms?|currency|vessel|voyage|e\.?t\.?[ad]\.?|weight|volume|cbm|remarks?|incoterms?|mode|service|qty|quantity)\s*(?:no\.?|number|date|terms?|type|size|until|ref\.?|name|person)?\W*$', _F)
# 1D70: the same two over the heading of the fees ("Description | Qty | Rate (RM)"): a column of the table is no port either
_TABLE_HEAD = re.compile(r'^\W*(?:descriptions?|particulars?|items?|no|s\s*/?\s*n|charges?|fees?|rates?|units?|uom|qty|quantity|prices?|amounts?|(?:sub|grand)?\s*-?\s*totals?|sst|tax|currency|curr|basis|per|rm|myr|usd)\b[\s().:/a-z]*$', _F)
_SITE = re.compile(r'\b(?:project\s+site|site|mill)\b\s*(?:,|:|at\b|-|–)?\s*(?P<v>(?-i:PT|CV|Kilang|Ladang)\s+[A-Z][^,;:\n]{3,60})', _F)
_CODE = re.compile(r'(?<![A-Z0-9])((?:PB|MP|ST|PX|SB|BP|HD|PQ|PZ)\s?\d{3,5}T?)(?![A-Z0-9])')
_ID_AREA = re.compile(r'\b(?:kalimantan|sumatera|sumatra|sulawesi|papua|jawa|java|riau|jambi|aceh|lampung|bengkulu)\b(?:\s+(?:timur|barat|tengah|selatan|utara|east|west|central|south|north))?', _F)


def _mail_facts(out, rows, doc):
    """1D41 · what an e-mail quotation says of the shipment in its own way: the ports in a small table ("Departure Place | Destination Place"), the
    project number and the site in the subject or in our enquiry quoted above, a full charter by vessel, and who is addressed."""
    subject = str(doc.get('subject') or '')
    # the ports, under their headings
    for a, b in zip(rows, rows[1:]):
        if len(a.cells) < 3 or a.src != b.src or len(b.cells) != len(a.cells):
            continue
        # "Origin: | Boilermech, Subang": its value stands beside it, what is below belongs to something else
        beside = lambda i: a.cells[i]['t'].rstrip().endswith(':') and i + 1 < len(a.cells) and not a.cells[i + 1]['t'].rstrip().endswith(':') and not any(re.match(rx, a.cells[i + 1]['t'].strip(' :*'), _F) for _, rx in _PLACE_HEAD)      # noqa: E731
        got = {k: b.cells[i]['t'].strip() for k, rx in _PLACE_HEAD for i, c in enumerate(a.cells) if re.match(rx, c['t'].strip(' :*'), _F) and not beside(i)}
        if len(got) == 2 and not any(_TABLE_HEAD.match(v) for v in got.values()) and all(re.search(r'[A-Za-z]{3}', v) and len(v) <= 110 and not money(v) and not _LABEL_CELL.search(v) for v in got.values()):
            for k, v in got.items():
                out.setdefault(k, name_case(v)[:80])
            break
    if not out.get('project'):
        m = _CODE.search(subject.upper()) or _CODE.search(str((doc.get('source') or {}).get('name') or '').upper().replace('_', ' '))
        if m:
            out['project'] = re.sub(r'\s', '', m.group(1))
    if not out.get('contact'):
        m = next((m for r in rows[:6] for m in [re.match(r'^\W*(?:dear|hi|hello)\s+((?:mr|ms|mrs|miss|mdm|en|encik|cik|pn|puan|pak|bu|ibu|dato)\.?\s+[A-Z][\w.\' ]{1,30}?)\s*[,:!]?\s*$', r.text, _F)] if m), None)
        if m:
            out['contact'] = m.group(1).strip()
    text = '\n'.join(r.text for r in rows)
    if re.search(r'\b(?:full\s+(?:vessel\s+)?charter|liner\s+(?:in|out|terms?|hook)|min(?:imum)?\s+inducement|break\s*-?\s*bulk|deck\s+stowage)\b', text, _F) and not re.search(r'\bLCL\b|\b(?:20|40)\s*\'?\s*(?:gp|hc|hq)\b', text, _F):
        out['mode'] = 'Conventional'
    weak = lambda v: not v or bool(re.fullmatch(r'\W*(?:the\s+|our\s+|your\s+)?(?:project\s+|mill\s+|job\s+)?(?:sites?|premises?|mill|factory|locations?|vendors?\W*premises)\W*', str(v), _F))      # noqa: E731
    if weak(out.get('destination')):
        m = _SITE.search(subject)
        near = next((r.text for i, r in enumerate(rows[:14]) if i and re.search(r'\b(?:following|below)\b.{0,30}\bsite\s*:?\s*$', rows[i - 1].text, _F) and re.search(r'[A-Za-z]{3}', r.text)), '')
        name = (_CODE.split(m.group('v'))[0] if m else re.split(r'\s+(?:Desa|Kec|Kecamatan|Kab|Kabupaten|Jalan|Jl)\b', near)[0]).strip(' .,')
        area = _ID_AREA.search(near)
        town = re.search(r'\bKec(?:amatan)?\.?\s+([A-Z][a-z]+)', near)
        if name:
            v = re.sub(r'\s*\([^()]*\)', '', name).strip()
            out['destination'] = ', '.join(dict.fromkeys(x for x in (v, town.group(1) if town else '', name_case(area.group(0)) if area else '') if x))[:120]
    if weak(out.get('origin')) or re.fullmatch(r'(?:DR\s+)?BSB', str(out.get('origin')), _F):
        m = re.search(r'\bex\s+(BM\s+Subang|Boiler\s*mech\w*(?:[ ,]+Subang)?)\b', text, _F)
        if m or re.fullmatch(r'(?:DR\s+)?BSB', str(out.get('origin') or ''), _F):
            out['origin'] = 'Boilermech, Subang'                     # "DR BSB", "BM Subang": our own yard
    import route_side
    way = route_side.trade({k: out.get(k) for k in ('pol', 'pod')}) if out.get('pol') and out.get('pod') else ''
    if way and way != out.get('direction'):
        out['direction'] = way                                      # Port Klang to Indonesia is an export, whatever fee is called "import handling"


# ── the fees ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _fee(desc, **kw):
    f = {'description': desc, 'rate': None, 'unit': '', 'qty': None, 'min': None, 'currency': '', 'exRate': None, 'sst': None, 'cond': '',
         'alt': False, 'note': '', 'amount': None, 'section': '', 'includes': [], 'pctOf': None, 'fromTerms': False, '_no': None, '_opt': '',
         '_sec_label': ''}
    f.update(kw)
    return f


def _qty_in_desc(desc):
    """"Riggers x 2" -> 2 · "2 x 40HC" -> (2, CONT) · "(1 x 40'HC)" -> (1, CONT) — never a lorry size ("3-ton", "10-wheeler")."""
    m = re.search(r'\b(\d{1,3})\s*[x×]\s*(?:20|40|45)\s*\'?\s*(?:gp|hc|hq|ft|dc|dv|fr|ot|rf)?\b', desc, _F)
    if m:
        return float(m.group(1)), 'CONT'
    m = re.search(r'(?:^|\s)[x×]\s*(\d{1,3})\b(?!\s*(?:ton|t\b|ft|feet|m\b|mm|kg))', desc, _F)
    if m:
        return float(m.group(1)), ''
    return None, ''


def _unit_from_desc(desc, mode=''):
    """A fee with no unit written: a lorry / trailer / delivery is per trip, a container size per container, a B/L fee per
    B/L, a declaration / permit per set; else per shipment."""
    d = str(desc or '')
    u = unit_in(d, prose=True)
    if u:
        return u
    # 1D24: a size in the name is what the price is for: "Haulage 40ft", "Depot gate charges 20'" (a 40ft trailer is a lorry)
    if (mode != 'Land' and re.search(r"\b(?:20|40|45)\s*(?:ft|feet|footer)\b", d, _F) or re.search(r"\b(?:20|40|45)\s*(?:'|(?:ft|feet)\b)?\s*(?:(?:gp|hc|hq|dc)\b|'(?!\w))", d, _F)) \
            and not re.search(r'\b(?:flat\s*-?\s*bed|trailer|treler|low\s*-?\s*(?:bed|loader)|lorry|lori|truck|wheeler)\b', d, _F):
        return 'CONT'
    if re.search(r"\b(?:20|40|45)\s*(?:'|ft\b|feet\b)?\s*(?:gp|hc|hq|dc)\b|\b(?:20|40|45)\s*'(?!\w)|\bcontainers?\b|\bkontena\b", d, _F) \
            and not re.search(r'\b(?:flat\s*-?\s*bed|trailer|treler|low\s*-?\s*(?:bed|loader)|lorry|lori|truck|wheeler|maintenance|seal|deposit|cleaning|depot)\b', d, _F):
        return 'CONT'
    if re.search(r'\b(?:lorry|lori|truck|trailer|treler|flatbed|low\s*-?\s*(?:bed|loader)|prime\s+mover|wheeler|haulage|delivery(?!\s+order)|pick[\s-]*up|transport\w*'
                 r'|pengangkutan|escort)\b', d, _F):
        return 'TRIP'
    if re.search(r'\b(?:20|40|45)\s*\'?\s*(?:gp|hc|hq|ft|dc)\b|\bcontainer\b', d, _F):
        return 'CONT'
    if re.search(r'\bb\s*/\s*l\b|\b[hm]?bl\b|bill\s+of\s+lading|\bawb\b|waybill|\bdelivery\s+order\b|\bd\s*/\s*o\b', d, _F):
        return 'BL'
    if re.search(r'\bdeclaration|\bborang\b|\bk[1-9]\b|\bpermit\b|\bforms?\b|\bdocumentation\b|\bdocuments?\s+(?:fee|charges?)', d, _F):
        return 'SET'
    if re.search(r'\bcrane\b|\bforklift\b|\bkren\b', d, _F):
        return 'DAY'
    if re.search(r'mobili[sz]|lump\s*sum|\bpackage\b', d, _F):
        return 'LOT'
    return 'SHPT'


_ONCE = re.compile(r'\b(?:admin\w*|agency|agent|forwarding|edi|e-?di|manifest|(?:customs?\s+)?clearance|customs|communication|telex|processing|courier|postage|compliance|booking|amendment|dagang\s*net)\b'
                   r'|(?<!terminal\s)(?<!container\s)(?<!port\s)(?<!cargo\s)\bhandling\s+(?:fee|charges?)\b', _F)


def _unit_under_sizes(desc, mode=''):
    """1D24 · what a fee is for whose price is the same under every container size and whose unit is not written: a paper or an office fee
    once ("Agency fee | 185 | 185 | 185"), anything else for each container ("Seal fee")."""
    u = _unit_from_desc(desc, mode)
    return u if u in ('BL', 'SET') else 'SHPT' if _ONCE.search(str(desc or '')) else 'CONT'


def _row_fee(row, head, section):
    """One row of a fee table under its header → a fee, or None (no description). Each cell is read by what it says (a
    price, "per trip", "x 2", "at cost", "FOC", "12%", "Y") and the column it stands under."""
    cols = head['cols']
    desc_col = next(((x0, x1) for k, x0, x1 in cols if k == 'desc'), None)
    num_cols = sorted([(k, (x0 + x1) / 2) for k, x0, x1 in cols if _numeric(k)], key=lambda x: x[1])
    has_sst = any(k == 'sst' for k, _, _ in cols)
    f, desc_parts, notes, nums = _fee(''), [], [], []
    for c in _split_cells(row.cells):
        t = c['t']
        k = cell_kind(t, row.ocr)
        col = _col_of(c, cols)
        left = desc_col is not None and c['x1'] <= desc_col[0] + 4
        if col == 'x':
            continue                     # an item code, a discount % — not read
        if re.fullmatch(CUR, t.strip(), _F):
            f['currency'] = f['currency'] or _CUR.get(t.strip().upper(), '')
            continue                     # "RM" printed on its own before the amount
        # words stand under a column of words: "3-ton lorry" set to the right, under no heading, is the description
        if k[0] == 'text' and re.search(r'[A-Za-z]{3,}', t) and col not in TEXT_ROLES and not any(
                min(c['x1'], x1) - max(c['x0'], x0) > 0 for kk, x0, x1 in cols if kk == col):
            tcols = [x for x in cols if x[0] in TEXT_ROLES and x[0] != 'x']
            if tcols:
                col = _col_of(c, tcols)
        if col == 'desc' and k[0] == 'pct' and re.search(r'[A-Za-z]{3,}', t):
            desc_parts.append(t)          # "Marine Insurance (Cargo Value +10%) x 0.3%" is a name
            continue
        # the row number and "Option A" stand left of the description
        if col == 'no' or left and col not in ('rate', 'amount', 'qty', 'min'):
            if re.fullmatch(r'\d{1,3}(?:\.\d{1,2})?\s*[.)]?', t) and not (re.search(r'\.\d\d$', t) and any(kk in ('rate', 'amount') and x1 < desc_col[0] for kk, x0, x1 in cols if desc_col)):
                f['_no'] = int(re.match(r'\d+', t).group(0))
                continue
            if re.match(r'(?:option|opsyen|alt(?:ernative)?)\b', t, _F):
                f['_opt'] = t
                continue
        if k[0] == 'dash':
            if col in ('amount', 'amount_inc'):
                f['_dash_amount'] = True
            continue
        if col == 'desc' and k[0] in ('text', 'unit', 'cond', 'yn', 'min', 'qty'):
            desc_parts.append(t)
            continue
        if col == 'min' and k[0] == 'qty' and re.search(r'\d[.,]\d{2}\b', t):
            k = ('money', '', k[1], k[2] if len(k) > 2 else '')    # "50.00 SET" under "Minimum Unit"
        if col == 'min' and k[0] == 'min' and k[1]:
            k = ('money', '', k[1], unit_in(k[2]) if len(k) > 2 and k[2] else '')
        # 1C93: "1 TON" / "10TON" under the unit of a transport line is the lorry's size: per trip, not a price
        if k[0] == 'money' and len(k) > 3 and k[3] == 'TON' and not k[1] and k[2] == int(k[2]) and 0 < k[2] <= 60 and not re.search(r'\d[.,]\d', t) \
                and re.search(r'transport|haulage|lorry|lori\b|truck|delivery|trailer|pengangkutan', ' '.join(desc_parts) + ' ' + row.text, _F):
            f['unit'] = f['unit'] or 'TRIP'
            notes.append(t)
            continue
        if k[0] == 'money' and col == 'sst' and not k[1]:
            # 1D24: "SST | 19.80": the tax of the line (it was taken for the price); "8" or "6.00" on its own is the rate of it
            f['_sstcol'] = (k[2], bool(re.search(r'\.\d{2}\b', t)))
            continue
        if k[0] == 'money':
            if col == 'no' and not desc_parts:
                continue
            mm = re.search(r'\bmin(?:imum)?\.?\s*(?:charge\s*)?(?:of\s*)?(?P<c>(?:' + CUR + r')\s*)?(?P<n>' + NUM + r')\s*(?P<u>[A-Za-z/0-9]+)?', t, _F)
            if mm and mm.start() > 3:         # 1D07: "RM 185.00/CBM (min 2 CBM)"
                f['_minq' if not mm.group('c') and mm.group('u') and unit_in(mm.group('u')) else 'min'] = float(mm.group('n').replace(',', ''))
            nums.append((c, k))
        elif k[0] == 'pct' and col != 'sst' and re.search(r'\b(?:sst|gst|tax|cukai)\b', t, _F):
            notes.append(t)               # 1D07: "subject to 6% SST" beside a price is a remark, not the price
            f['sst'] = True
        elif k[0] == 'pct':
            if col in ('sst', 'taxpct') or nums and k[1] in (5, 6, 8, 10) and not k[2] and col not in ('rate', 'desc', 'qty', 'min'):      # (1D43: under a heading nobody knows, after the price)
                has_sst = True
            if col in ('sst', 'taxpct') or has_sst and nums and col not in ('rate', 'desc', 'qty', 'min') and not k[2]:                  # 1D29: "SST % | 8%" is the tax of the line, not a fee of 8 % of the freight
                f['sst'] = k[1] > 0
                if 0 < k[1] <= 30:
                    f['_sstpct'] = k[1]
            else:
                f['rate'], f['unit'] = k[1], '%'
                if k[2]:
                    notes.append(k[2])
        elif k[0] == 'qty':
            f['qty'] = k[1]
            if len(k) > 2 and k[2] and not f['unit']:
                f['unit'] = k[2]
                f['_weak_unit'] = k[2] == 'UNIT'
        elif k[0] == 'min':
            if unit_in(k[2]) and unit_in(k[2]) != '%':
                f['_minq'] = k[1]        # "min 1 W/M" — once the rate
            else:
                f['min'] = k[1]          # "min RM 300"
        elif k[0] == 'yn':
            # 1C93: on a scan or picture a lone "T" / "E" with no SST column is a table line's corner read as a letter
            if col == 'sst' or not has_sst and len(t) <= 3 and not (row.ocr and t.strip().upper() in ('T', 'E', 'EX')):
                f['sst'] = k[1]
        elif col == 'sst' and SST_CODE.match(t.strip()):
            f['sst'] = not SST_NO.match(t.strip())          # SR, SST-SV: taxed · ZR, SST-NA: not
        elif k[0] == 'unit':
            f['unit'] = f['unit'] or k[1]
            f['_ubox'] = f.get('_ubox') or box_unit(t)
        elif k[0] == 'cond':
            # "If any" and "AT COST" on one fee: at cost (a cost, to be advised or included outranks "if")
            f['cond'] = k[1] if (not f['cond'] or f['cond'] == 'if' and k[1] in ('cost', 'tba', 'incl')) else f['cond']
            notes.append(t)
        else:                            # words
            if col == 'cur' and re.fullmatch(CUR, t, _F):
                f['currency'] = _CUR.get(t.upper(), '')
            elif col == 'unit' and re.fullmatch(r'(?:per|/|each|setiap|se)\.?', t, _F):
                continue                 # "per" alone — its unit is on the next line ("container")
            elif col == 'unit' and unit_in(t) and len(t) <= 40:
                f['unit'] = f['unit'] or unit_in(t)
                f['_ubox'] = f.get('_ubox') or box_unit(t)              # 1D22: "per 40'HC"
                if not re.fullmatch(r'(?:per\s+)?\S+', t, _F):
                    notes.append(t)
            elif col in ('no',) and not desc_parts:
                desc_parts.append(t)
            else:
                notes.append(t)
                at_ = _AT_PRICE.search(t) if col == 'rate' and f['rate'] is None else None
                if at_ and unit_in(at_.group('u')) not in ('', '%'):          # 1D41: "Lump sum price for 512.4 m3 @ MYR 610.00 / per RT"
                    f['rate'], f['unit'] = float(at_.group('n').replace(',', '')), f['unit'] or unit_in(at_.group('u'))
                    f['currency'] = f['currency'] or _CUR.get((at_.group('c') or '').upper(), '')
                    many = re.search(r'\bfor\s+(' + NUM + r')\s*(?:m3|m³|cbm|rt|w/m|kgs?|mt|tons?)\b', t[:at_.start()], _F)
                    if many and not f['qty']:
                        f['qty'] = float(many.group(1).replace(',', ''))
                c2 = cond_of(t, False) or ('if' if col == 'remarks' and re.match(r'(?:if|jika|only\s+if|when|sekiranya)\b', t, _F) else '')
                if c2 and col in ('rate', 'amount', 'remarks', 'unit', 'qty') and len(t) <= 80:
                    f['cond'] = c2 if (not f['cond'] or f['cond'] == 'if' and c2 in ('cost', 'tba', 'incl')) else f['cond']
    desc = ' '.join(desc_parts).strip()
    if not desc and f['_no'] is None and not nums and not f['cond'] and f['rate'] is None:
        return None
    # 1D29: "Rate | Per | Qty | Description" and the line's amount at the right under no heading: it was taken for the price
    if len(nums) >= 2 and not any(k in ('amount', 'amount_inc') for k, _, _ in cols) and any(k == 'rate' for k, _, _ in cols):
        c, k = nums[-1]
        if c['x0'] > max(x1 for _, _, x1 in cols) + 12 and k[2] >= 0:
            f['amount'] = k[2]
            nums.pop()
    if f['qty'] is not None and len(nums) <= sum(1 for k, _ in num_cols if k != 'qty'):
        num_cols = [x for x in num_cols if x[0] != 'qty']                 # 1D43: "1 B/L" said the quantity: the price beside it is no quantity
    # the prices, column by column (the unit price left of the amount), in order
    at = _assign([c for c, _ in nums], [x for _, x in num_cols]) if num_cols else {}
    plain = ['rate', 'amount']
    for i, (c, k) in enumerate(nums):
        role = num_cols[at[i]][0] if i in at else (plain.pop(0) if plain else None)
        if role is None:
            continue
        if k[1]:
            f['currency'] = k[1]
        if k[3] and role.startswith('eq:'):
            f.setdefault('_equ', {})[role[3:]] = k[3]       # 1D22: "38.00/CBM" under LCL is not the unit of the containers' prices
        elif k[3]:
            f['unit'] = f['unit'] or k[3]
            f['_ubox'] = f.get('_ubox') or (box_unit(re.sub(r'^\W*(?:' + CUR + r')?\s*' + NUM, '', c['t'], count=1, flags=_F)) if k[3] == 'CONT' else '')
        if role.startswith('eq:'):
            f.setdefault('_eq', {})[role[3:]] = k[2]        # this fee's price for a 20'GP, a 40'HC …
        elif role == 'fx':
            f['exRate'] = k[2] if k[2] > 0 else None
        elif role == 'tax':
            f['_tax'] = k[2]
        elif role == 'taxpct':
            if 0 < k[2] <= 30:                  # (1C93: an amount read under the column on a photo is not a tax rate)
                f['_sstpct'] = k[2]
        elif role == 'amount_inc':
            f['_amount_inc'] = k[2]
        elif role == 'qty' and k[2] < 0:
            f['amount'] = k[2]                   # "Discount | -250.00" is no quantity
        elif role == 'qty':
            f['qty'] = k[2]
        elif role == 'min':
            f['min'] = k[2]
        elif role == 'amount' or f['unit'] == '%':
            f['amount'] = k[2]
        else:
            f['rate'] = k[2]
    if f['rate'] and f['qty'] and f['rate'] == int(f['rate']) and f['rate'] <= 60 and f['qty'] >= 20 and f['qty'] > f['rate'] and f['unit'] not in ('CBM', 'W/M', 'KG', 'TON', 'DAY', 'HOUR'):
        # 1D43: "545.00 | 1 per": the price is the one written with its sen, the bare figure is how many
        said = {k[2]: c['t'] for c, k in nums}
        if re.search(r'\.\d{2}\b', said.get(f['qty'], '')) and not re.search(r'\.\d{2}\b', said.get(f['rate'], '.00')):
            f['rate'], f['qty'] = f['qty'], f['rate']
    if f.get('_minq') and f['rate']:
        f['min'] = round(f['_minq'] * f['rate'], 2)
    if f.get('_sstcol'):                                   # 1D24: 6.00 is a tax of RM 6.00 when that is 5, 6, 8 or 10 % of the line, else a rate of 6 %
        base, (tax, sen) = f['amount'] or f['rate'] or 0, f['_sstcol']
        if any(abs(base * p / 100 - tax) < .011 for p in (5, 6, 8, 10)) or sen and tax not in (5, 6, 8, 10) and tax < .3 * base or tax == 0:
            f['_tax'] = tax
        elif tax in (5, 6, 8, 10):                         # (another figure there is a code: "Tax code" 47)
            f['sst'], f['_sstpct'] = True, tax
    # the tax printed on the line: SST on it (whatever its code), at the rate printed
    if f.get('_tax') is not None:
        f['sst'] = f['_tax'] > 0.004
    elif f.get('_amount_inc') is not None and f['amount'] is not None:
        f['sst'] = f['_amount_inc'] - f['amount'] > 0.004
    if f['exRate'] and f['currency'] in ('', 'MYR') and abs(f['exRate'] - 1) > 0.001:
        f['currency'] = f['currency'] or ''
    if f['rate'] is None and f['amount'] and f['qty'] and f['qty'] >= 20 and f['unit'] not in ('CBM', 'W/M', 'KG', 'TON', '%') and len(nums) == 2 and re.search(r'\.\d{2}\b', nums[0][0]['t']):
        many = f['amount'] / f['qty']                              # 1D43: "545.00 | container | 545.00": no price read and a quantity written with sen: it is the price
        if many >= .999 and abs(many - round(many)) < .001:
            f['rate'], f['qty'] = f['qty'], float(round(many)) if round(many) > 1 else None
    if f['rate'] is None and f['amount'] is not None and f['unit'] != '%':
        f['_whole'] = not f['qty']                    # 1D03: only its total is printed — that is for all the containers already
        f['rate'] = round(f['amount'] / (f['qty'] or 1), 4)
    if f.get('_dash_amount') and f['rate'] and not f['cond'] and f['amount'] is None and f.get('_amount_inc') is None:      # (1D43: a "-" under "SST" stands near the amounts)
        f['cond'] = 'if'                 # priced, but "-" where its amount would be: not in their total
    if f['amount'] is not None and f['rate'] and f['unit'] != '%' and f.get('_tax') is None and f.get('_amount_inc') is None:
        base = f['rate'] * (f['qty'] or 1) * (f['exRate'] or 1 if f['currency'] not in ('', 'MYR') else 1)
        ratio = f['amount'] / base if base else 0
        hit = next((p for p in (6, 8, 10, 5) if abs(ratio - (1 + p / 100)) < 0.0015), None)
        if hit:
            f['sst'], f['_sstpct'], f['_amount_taxed'], f['amount'] = True, float(hit), f['amount'], None
        elif abs(ratio - 1) < 0.0015:
            f['_untaxed'] = True
    if f['amount'] is not None and f['rate'] and f['unit'] != '%' and not f['qty']:
        q = f['amount'] / f['rate']
        if q > 1.5 and abs(q - round(q)) < 0.01 and f['currency'] in ('', 'MYR') and (f['unit'] or '') not in ('CBM', 'W/M', 'KG', 'TON'):
            f['qty'] = float(round(q))
    if not desc and nums and len(row.cells) == 2 and re.match(r'\W*(?:less\b\W*)?(?:(?:special|volume|trade|loyalty|further|additional)\s+)?(?:discount|disc\b|diskaun|rebate|rounding)', row.cells[0]['t'], _F):
        desc, notes = row.cells[0]['t'], [x for x in notes if x != row.cells[0]['t']]      # 1D72: "Less: Discount | (80.00)" under the amounts: it was lost
    f['description'] = re.sub(r'^[^\w(]+', '', desc).strip()
    if f.get('_ubox') and f['unit'] in ('', 'CONT') and f['description'] and not f.get('_eq') and not re.search(r"\b(?:20|40|45)\s*(?:'|ft\b|gp\b|dc\b|dv\b|hc\b|hq\b|ot\b|fr\b|rf\b)", f['description'], _F):
        # 1D22: "Ocean freight | 3,450.00 | per 40'HC": the size goes into the name (three "Ocean freight … per container" could not be told apart)
        f['description'], f['_eqlab'], f['unit'] = f"{f['description']} ({f['_ubox']})", f['_ubox'], 'CONT'
    if not f['unit'] and head.get('unit') and nums:
        f['unit'] = head['unit']
    f['alt'] = bool(f.get('alt') or row.alt)              # 1D07: one lorry of several, one place of several (quote_grid)
    f['note'] = '; '.join(x for x in notes if re.search(r'[^\W\d]{2}|\d{2}', x))[:200]     # 1D03: a speck read as "1," is no remark
    return f


_AT_PRICE = re.compile(r'@\s*(?P<c>' + CUR + r')\s*(?P<n>' + NUM + r')\s*(?:/\s*)?(?:per\s+|/)\s*(?P<u>[A-Za-z][\w/]{0,12})', _F)
# 1D41: "Subject to Sales & Service Tax (SST) rate of 6% on applicable services … | 6% on total FOB cost @RM35/per RT | Myr 1,076.04": the tax, not a fee
_TAX_ROW = re.compile(r'^\W*(?:subject\s+to\s+|plus\s+|add\s+)?(?:(?:malaysian?\s+)?sales?\s*(?:&|and|/)\s*servi[cs]es?\s+tax|servi[cs]es?\s+tax|sst)\b', _F)
_ALL_IN = re.compile(r'^\W*(?:\d{1,2}(?:\.\d{1,2})*[.)]?\s*)?(?:all\s+)?inclu(?:sive(?:ly)?|ding|des?)\s*(?:of\b)?\s*[:\-]?\s*', _F)
_BACK = re.compile(r'\bany\s+(?P<n>[A-Za-z][^.,;]{2,70}?)\s+(?:incur\w*|arise\w*|arising|impos\w*|levied|charged)\b[^.]{0,80}?\b(?:charge[ds]?|bill(?:ed)?|debit(?:ed)?)\s+back\b[^.]{0,60}?\b(?:as\s+per\s+receipts?|at\s+cost)', _F)


def _covered(text):
    """What an all-in price says it covers, as short names, and what else that sentence says (a minimum, a condition)."""
    t, note = str(text or ''), ''
    m = re.search(r'(?:^|[.;]\s*)(?P<n>(?:min(?:imum)?\s+inducement|subject\s+to)\b.*)$', t, _F)
    if m:
        t, note = t[:m.start()], m.group('n').strip(' .')
    out = []
    for x in re.split(r'\s*(?:,|;|\+|\.\s*\d{1,2}\.\d{1,2}\.?|\.\s+(?=[A-Z])|\s&\s|\band\b)\s*', re.sub(r'\([^()]*\)', ' ', t)):
        x = re.split(r'\s+via\s', re.sub(r'\s+', ' ', x).strip(' .:-–'))[0]
        if len(x) > 30:                                                       # "Ocean Freight Charges ex Port A to Port B via vessel": the service
            x = re.split(r'\s+(?:ex|at|via|from|for|to)\s', x)[0]
        if len(x) >= 3 and re.search(r'[A-Za-z]{3}', x) and (QP._is_service(x) or re.search(
                r'\b(?:fees?|dues?|charges?|documentation|examination|haulage|handling|transport\w*|freight|deliver\w*|crane|clearance|permits?|insurance|lashing|packing|stuffing|survey|storage|toll)\b', x, _F)):
            x = x[:1].upper() + x[1:60]
            if x.lower() not in (y.lower() for y in out):
                out.append(x)
    return out[:16], note[:120]


def _all_in(f, r, rows, i):
    """1D41 · a row that says only what its price includes ("1.1 Inclusive of forwarding fee, customs, haulage … | RM 415,044.00") under a
    heading of its own ("1. Local handling, full charter"): the fee is the heading, and what it covers is kept as such."""
    m = _ALL_IN.match(f['description'] or '')
    if not m or not (f['rate'] or f['amount']) or f['unit'] == '%':
        return f
    up = rows[i - 1] if i and rows[i - 1].src == r.src and rows[i - 1].page == r.page else None
    name = ''
    if up is not None and len(up.cells) == 1 and not [x for x in money(up.text) if x[0]] and 3 < len(up.text) <= 110 and not up.text.rstrip().endswith('.') and not TERMS_HEAD.match(up.text):
        name = re.sub(r'^\W*(?:\d{1,2}(?:\.\d{1,2})*|[A-Ha-h])[.)]\s*', '', up.text).strip(' :')
    got, more = _covered(f['description'][m.end():])
    if not got or not name:
        return f
    f['description'] = name + ', all in'
    f['includes'] = got
    f['note'] = '; '.join(x for x in (f['note'], more) if x)[:200]
    if any(re.search(r'\b(?:ocean|sea|barge|air)\s*freight', x, _F) for x in got):
        f['_kind'] = 'freight'
    return f


_CUR_SAID = re.compile(r'\s*\(\s*(?:in\s+|all\s+in\s+|quoted\s+in\s+)?(?P<c>' + CUR + r')\s*(?:(?:/|per\b)\s*(?P<u>[A-Za-z/]{1,12}))?\s*\)|\s*[-–—]?\s+(?:in\s+)?(?P<c2>USD|SGD|EUR|CNY)\s*$', _F)
_MIN_SAID = re.compile(r'\(?\s*@?\s*\bmin(?:imum)?\.?\s*(?:charges?\s*)?(?:of\s+|is\s+|[:=]\s*)?(?:' + CUR + r')\s*(?P<n>' + NUM + r')(?:\s*(?:/|per\s+)\s*(?:shipment|shpt|set|b/?l|bl))?\s*\)?', _F)
NUMBERED = re.compile(r'^(\d{1,2})(?:\.\d{1,2})?\s*[.)]?\s+(?!x\s*\d|(?:wheelers?|tons?|tan|tonnes?|t\b|ft|feet|footer|kgs?|cbm|m3|trips?|days?|hours?|hrs?|units?|nos|pcs|pallets?'
                      r'|cartons?|cases?|packages?|workers?|orang|persons?|men|man|lorr(?:y|ies)|trucks?|sets?|containers?|cntrs?)\b)(?=[A-Za-z(*])', _F)


def _finish(f, section, sec_cond, sec_cur, mode, sec_label=''):
    """The rest of a fee from its words: the unit, the quantity, the condition, what it includes, a percentage of what."""
    m = NUMBERED.match(f['description'])
    if m:
        f['description'] = f['description'][m.end():].strip()
        f['_no'] = f['_no'] if f['_no'] is not None else int(m.group(1))
    # 1C93: a scanned table whose columns were read one place off — the price under "Qty" and the tax rate under "Price"
    # (6.00 × 120.00 is not the line's 120.00): the amount is the price of one
    r_, q_, a_ = f.get('rate'), f.get('qty'), f.get('amount')
    if r_ and q_ and a_ and q_ == a_ and r_ < a_ and f['unit'] != '%' and abs(r_ * q_ - a_) > max(0.011, a_ * 0.002):
        f['rate'], f['qty'] = a_, None
    # "1,000 UNIT | 40.00 | 42.40" on a photo: the quantity 1.000 with its decimal point read as a comma — the amount says 1
    r_, q_, a_ = f.get('rate'), f.get('qty'), f.get('amount')
    if r_ and q_ and a_ and q_ >= 1000 and q_ % 1000 == 0 and f['unit'] != '%' and abs(r_ * q_ - a_) > a_ * 0.01:
        q2 = q_ / 1000
        if any(abs(r_ * q2 * k - a_) <= max(0.011, a_ * 0.002) for k in (1, 1.05, 1.06, 1.08, 1.1)):
            f['qty'] = q2 if q2 != 1 else None
    if f['rate'] and f['unit'] != '%' and (not f['qty'] or f['qty'] == 1 or f.get('amount')):
        import quote_rows
        mq_ = quote_rows.many_at(f['description'], f.get('amount') or f['rate'])
        if mq_:                                          # 1D72: "VGM fee - 3 x 40HC @ RM 80.00 | 240.00": 80.00 each, for three
            f['amount'] = f.get('amount') or f['rate']
            f['description'], f['rate'], f['qty'], f['_whole'] = mq_['name'], mq_['rate'], mq_['qty'] if mq_['qty'] != 1 else None, False
            f['unit'] = 'CONT' if mq_['size'] else unit_in(mq_['unit']) or f['unit']
            if mq_['size']:
                f['description'], f['_eqlab'] = f"{mq_['name']} ({box_unit(mq_['size']) or mq_['size']})", box_unit(mq_['size']) or mq_['size']
    d, note = f['description'], f['note']
    zero = f['rate'] == 0 and f['unit'] != '%' and not f['amount']
    d = f['description'] = re.sub(r'\s*[|\[\]{}(]+\s*$', '', d).strip()       # (1C93: and a bracket left open by a scan)
    # "Transportation to: EXAMPLE CO Sdn Bhd, Lot 1, Example Town …": the place is a note, the fee is the transport
    mt = re.match(r'^(?P<n>[A-Za-z][\w /&\-]{2,40}?)\s+(?P<w>to|from|ke|dari)\s*:\s*(?P<p>.{12,})$', d, _F)
    if mt and (re.search(r'\d', mt.group('p')) or ',' in mt.group('p')):
        d = f['description'] = mt.group('n').strip()
        note = f['note'] = (mt.group('w').capitalize() + ': ' + mt.group('p').strip(' ,.') + ('; ' + note if note else ''))[:200]
    if f['rate'] is None and f['unit'] in ('', 'SHPT') and not f['amount']:
        mp = re.search(r'[x×*]\s*(\d{1,2}(?:\.\d{1,3})?)\s*%', d)
        if mp:
            f['rate'], f['unit'] = float(mp.group(1)), '%'
            cut = min([x for x in (d.find('('), mp.start()) if x > 0] or [mp.start()])
            rest = re.sub(r'\s+(?:or|atau)\s*$', '', d[cut:].strip(), flags=_F)
            d = f['description'] = d[:cut].strip(' -–—:')
            note = f['note'] = (rest + ('; ' + note if note else ''))[:200]
            if f['cond'] in ('tba', 'cost'):
                f['cond'] = ''
    whole = f'{d} {note}'
    if not f['unit']:
        f['_nounit'] = True
        alone = re.match(r'\W*(?P<u>' + UNIT_ONLY + r')\s*(?:\W*$|\()', note, _F)
        f['unit'] = unit_in(note, prose=True) or (unit_in(alone.group('u')) if alone else '') or _unit_from_desc(d, mode)
    elif f.get('_weak_unit') and _unit_from_desc(d, mode) in ('CONT', 'TRIP', 'DAY', 'HOUR'):
        f['unit'] = _unit_from_desc(d, mode)      # "1.000 UNIT" of a container haulage: per container
    if f['unit'] == '%':
        # "Duty/Tax outlay: 3% administration fee", "Insurance 0.35%": of an amount paid for the cargo, not of the fees
        f['pctOf'] = 'value' if re.search(r'\b(?:invoice|cargo|goods|insured|declared|cif|commercial)\s+value|\bvalue\s+of\b|nilai', whole, _F) \
            or re.search(r'\b(?:duty|duties|import\s+tax|taxes|outlay|disburse\w*|insurance|premium|deposit|cukai|duti)\b', d, _F) \
            else 'all' if re.search(r'\b(?:all|total|every|other)\s+(?:the\s+)?(?:charges|fees|costs|amount)|\bon\s+(?:the\s+)?total\b|semua\s+caj', whole, _F) else 'freight'
        if not f['cond'] and re.search(r'\b(?:sundays?|saturdays?|(?:public\s+)?holidays?|weekends?|after\s+(?:office|working)|over\s*-?\s*time|night)\b', d, _F):
            f['cond'] = 'if'                                   # 1D52: 30 % on a Sunday is paid only when it is one
    q, u = _qty_in_desc(d)
    if q and not f['qty'] and f.get('_whole') and q > 1 and f['amount'] and f['rate'] == f['amount']:
        f['_split'] = q                   # 1D72: "THC - 3 x 40HC | 1,500.00" under "Amount": 1,500.00 is for the three (settled with the printed total)
        if u and f['unit'] in ('', 'SHPT', 'TRIP'):
            f['unit'] = u
    elif q and not f['qty']:
        f['qty'] = q
        if u and f['unit'] in ('', 'SHPT', 'TRIP'):
            f['unit'] = u
    has_price = f['rate'] is not None and f['rate'] != 0
    c = f['cond'] or cond_of(whole, has_price)
    if c in ('incl', 'tba') and has_price:
        c = cond_of(whole, True)          # a price beside "upon request" is charged if it is asked for
    if not c and has_price and C_AFTER.search(whole) and TIMED.search(whole):
        c = 'if'
    if not c and has_price and f['unit'] in ('DAY', 'HOUR') and not f['qty'] and not f['amount'] and re.search(r'\b(?:demurrage|detention|waiting|stand\s*-?by|overtime|overnight)\b|\bstorage\b.*\bday', d, _F):
        c = 'if'                          # 1D33: "Demurrage day 6 - 10 | per day | 120.00": paid only when it happens — it was in the total
    if sec_cond == 'if' and has_price and c in ('', 'cost'):
        c = 'if'
    f['cond'] = c
    if not has_price and not c:
        f['cond'] = 'tba'
    # "Haulage … — lift on/off included", "inclusive of ocean freight, THC …"
    if not f['includes']:
        m = INCL_RX.search(note) or re.search(r'[—–\-(,]\s*(?P<what>[\w/ &\'.]{3,60}?)\s+(?:included|inclusive|termasuk)\b', d, _F)
        if m and has_price:
            f['includes'] = _names(m.group('what'))
            if m.re is not INCL_RX and m.start() > 0:
                f['description'] = d[:m.start()].strip(' —–-(,')
    for at in ('description', 'note'):                                       # 1D24: "W/M (min RM 120)", "Ocean freight (Min USD 105)": a price like the rate is
        mm = _MIN_SAID.search(f[at] or '')
        if mm and f['rate'] and f['rate'] > 0 and f['unit'] != '%' and (f['unit'] in ('CBM', 'W/M', 'TON', 'KG') or at == 'description'):
            f['min'] = f['min'] or float(mm.group('n').replace(',', ''))
            f[at] = re.sub(r'\s{2,}', ' ', f[at][:mm.start()] + ' ' + f[at][mm.end():]).strip(' -–—,;:')
            if at == 'note' and re.fullmatch(r'\W*(?:per\s+)?' + UNIT_ONLY + r'\W*', f[at], _F):
                f[at] = ''
    d = f['description']
    # "Ocean freight (@ Min 1 M3) - Port B": a minimum of one unit
    mq = re.search(r'\(?\s*@?\s*\bmin(?:imum)?\.?\s*(?:of\s+)?(\d+(?:\.\d+)?)\s*(m3|cbm|w\s*/\s*m|wm|rt|frt|tons?|tonnes?|mt|kgs?)\b\s*\)?', d, _F)
    if mq and f['rate'] and f['rate'] > 0 and f['unit'] in ('CBM', 'W/M', 'TON', 'KG'):
        if not f['min']:
            f['min'] = round(float(mq.group(1)) * f['rate'], 2)
        d = f['description'] = re.sub(r'\s{2,}', ' ', (d[:mq.start()] + ' ' + d[mq.end():])).strip(' -–—')
    # "Emergency bunker surcharge (validity: until end of the month, subject to change monthly)": the remark is a note
    mr = re.search(r'\s*\(([^()]{18,200})\)\s*', d)
    if mr and re.search(r'\b(?:valid\w*|subject|exclud\w*|includ\w*|only|until|till|except|unloading|labou?r|minimum|maximum|based|appl(?:y|ies)|'
                        r'charged|tertakluk|kecuali|termasuk)\b', mr.group(1), _F) and len(d[:mr.start()].strip()) >= 3:
        d = f['description'] = (d[:mr.start()] + ' ' + d[mr.end():]).strip(' -–—')
        f['note'] = (mr.group(1).strip() + ('; ' + f['note'] if f['note'] else ''))[:200]
    if f['rate'] and f['rate'] > 0 and re.search(r'\b(?:discount|rebate|less\s*:|deduct\w*|potongan|diskaun)\b', d, _F):
        f['rate'] = -f['rate']             # a discount is a deduction
        if f['amount'] and f['amount'] > 0:
            f['amount'] = -f['amount']
    if section:
        f['section'] = section
        f['_sec_label'] = sec_label
    # 1D33: "LCL ocean freight per CBM" with its unit CBM: the unit stands in its own column (a sheet whose two columns ran together)
    mu = re.search(r'^(?P<n>.*[A-Za-z)].{2,}?)\s+per\s+(?P<u>[A-Za-z/]{2,12})$', f['description'], _F)
    if mu and f['unit'] and unit_in('per ' + mu.group('u'), prose=True) == f['unit'] and f['unit'] not in ('DAY', 'HOUR', '%') and not re.fullmatch(r'\W*(?:(?:our|the|all|unit|flat|special|best|rates?|price|charges?|cost|quote|total)\W*)+', mu.group('n'), _F):
        f['description'] = mu.group('n').strip(' -–—,')
    # 1D33: "Ocean freight (USD) | 650.00", "Air freight (RM/kg)": the name says the money; a column headed RM is RM
    mc = _CUR_SAID.search(f['description'])
    if mc and len(f['description'][:mc.start()].strip()) >= 2 and f['rate'] and f['unit'] != '%':
        said = _CUR.get(re.sub(r'\s', '', mc.group('c') or mc.group('c2')).upper(), '')
        if said and (f['currency'] or sec_cur or said) in ('', said):
            f['currency'] = said
            if mc.group('u') and f['unit'] in ('', 'SHPT', 'UNIT'):
                f['unit'] = unit_in('per ' + mc.group('u'), prose=True) or f['unit']
            f['description'] = re.sub(r'\s{2,}', ' ', f['description'][:mc.start()] + ' ' + f['description'][mc.end():]).strip(' -–—,')
            if f.get('_of'):
                f['_of'] = re.sub(r'\s{2,}', ' ', _CUR_SAID.sub(' ', f['_of'])).strip()
    f['description'] = re.sub(r'\s*\W?/\s*(?:kgs?|cbm|m3|ton|cntr|trip)\s*[)}\]](?=\s+—|$)', '', f['description'], flags=_F)      # a scan's "(RM/kg)" whose first half was read as money
    if not f['currency']:
        f['currency'] = sec_cur or 'MYR'
    if f['_opt']:
        f['note'] = (f['_opt'] + ('; ' + f['note'] if f['note'] else ''))[:200]
    # "If any; AT COST; AT COST": each remark once; brackets in pairs; "tba" beside a price says nothing
    n = re.sub(r'^(?:will\s+)?be\s+', '', (f['note'] or '').strip(), flags=_F)
    while n.endswith(')') and n.count(')') > n.count('('):
        n = n[:-1].rstrip()
    while n.startswith('(') and n.count('(') > n.count(')'):
        n = n[1:].lstrip()
    f['note'] = n
    parts, seen_n = [], set()
    for x in re.split(r';\s*', f['note'] or ''):
        if f['rate'] and re.fullmatch(r'\W*(?:tba|tbc|tbd)\W*', x.strip(), _F):
            continue
        if x.strip() and x.strip().lower() not in seen_n:
            seen_n.add(x.strip().lower())
            parts.append(x.strip())
    f['note'] = '; '.join(parts)[:200]
    # a printed 0.00: "as per receipt" is at cost, "TBA" to be advised; with nothing said, it is free
    if zero:
        f['rate'] = None
        said = f['note'] + ' ' + f['description']
        f['cond'] = 'cost' if C_COST.search(said) else 'tba' if C_TBA.search(said) else 'if' if f['cond'] == 'if' else 'incl'
    # a minimum no bigger than the price of one trip / set / BL changes nothing
    if f['min'] and f['rate'] and f['rate'] > 0 and f['unit'] not in ('CBM', 'W/M', 'TON', 'KG', '%') and f['min'] <= f['rate'] + 0.005:
        f['min'] = None
    return f


_IN_CUR = re.compile(r'\b(?:charges?|rates?|prices?|quot\w+|costs?|figures?|amounts?|fees?)\b[^.;]{0,40}?\bin\s+(?P<c>RM|MYR|USD|US\$|SGD|EUR|CNY|RMB|IDR|THB)\b(?!\s*\d)', _F)


def _own_price(t):
    """1D52 · "AWB fee RM 40.00 per AWB" on a line of its own under a table is a fee, not more words of the row above."""
    m = re.match(r'^\W*(?P<n>[A-Z][^:=]{1,40}?)\s*[:=\-–]?\s*(?:' + CUR + r')\s*' + NUM + r'\s*(?:nett?)?\s*(?:(?:per\b|/)\s*[\w/]+(?:\s*/\s*\w+)?)?\W*$', t)
    return bool(m and QP._is_service(m.group('n')) and not re.match(r'(?:min|max|incl|excl|if|for|plus|add|less|was|total|sub|with|sst|or)\b', m.group('n'), _F) and not TOTAL_RX.search(t))


_TWO = re.compile(r'BL|DO|OF|AF|HC|DG|K[1-9]', _F)          # 1D52: "BL : RM 180", "K1 : RM 80": a fee's name of two letters


def _prose_fee(text, mode='', bare=False, named=False):
    """A fee written as text: "10-wheeler lorry (20 tonnes): RM 1,850.00 per trip", "Waiting time: … thereafter RM 80.00 per
    hour", "Caj menunggu selepas 2 jam: RM 50.00 sejam", "Cargo insurance: 0.35% of the invoice value (optional)",
    "Tol: termasuk dalam harga", "Police escort, if required, will be charged at cost". None when it is not a fee."""
    t = re.sub(r'\s+', ' ', str(text or '')).strip()
    if not t or len(t) > 260 or SKIP_RX.search(t) or TOTAL_RX.search(t) and money(t) or re.search(r'exchange\s+rate|ex\.?\s*rate|kadar\s+tukaran|\broe\b', t, _F):
        return None
    t = re.sub(r'\s+=\s+(?=[A-Za-z]{3})', ': ', t)            # 1D00: "Lifting gears = FOC"
    # "Prime mover with 40ft low loader @ RM 1,600.00 x 2 trips = RM 3,200.00"
    m = re.search(r'^(?P<d>.{3,120}?)\s*@\s*(?:(?P<c>' + CUR + r')\s*)?(?P<r>' + NUM + r')\s*(?:(?:per|/)\s*(?P<p>[\w\']+))?\s*[x×]\s*(?P<q>\d+(?:\.\d+)?)\s*'
                  r'(?P<u>[A-Za-z]+)?\s*(?:=\s*(?:' + CUR + r')?\s*(?P<a>' + NUM + r'))?', t, _F)
    if m:
        name = _clean_desc(m.group('d'))
        if name:
            u = unit_in(m.group('p') or '') or unit_in(m.group('u') or '') or ''
            return _fee(name, rate=float(m.group('r').replace(',', '')), qty=float(m.group('q')), unit=u, currency=_CUR.get((m.group('c') or '').upper(), ''),
                        amount=float(m.group('a').replace(',', '')) if m.group('a') else None, note=t[m.end():].strip(' .,;:()')[:200])
    t = re.sub(r'^\W*\d{1,2}(?:\.\d{1,2})+\s+(?=[A-Za-z(])', '', t)       # "1.10 Forwarding fee …"
    mm = [x for x in money(t) if x[0] or bare and re.search(r'[.,]\d{2}$', t[x[2]:x[3]])]   # a price written as text has its currency
    pc = PCT.search(t)
    if pc and (re.search(r'\b(?:sst|gst|vat|tax|cukai|service\s+tax)\b', t, _F) or float(pc.group('num').replace(',', '')) >= 100
               or re.match(r'^\W*(?:\d{1,2}[.)]\s*)?(?:should|if|when|where|in\s+case|please|kindly|note|all|any)\b', t, _F)):
        pc = None            # "subject to 8% SST", "100% custom examination" — not a fee's percentage
        if not mm:
            return None
    if len(mm) > 1 and re.search(r'[+=]', t[mm[0][2]:]):
        return None          # "… RM 615.00 + SST 8% RM 49.20 = RM 664.20" — a sum, not a fee
    mm = mm[:1]
    if mm:
        cur, v, a, b = mm[0]
        lead, rest = t[:a], t[b:]
        lead = re.sub(r'\b(?:' + CUR + r')\s*$', '', lead, flags=_F)
        if ':' in lead:
            name, extra = lead.split(':', 1)
        else:
            m = re.search(r'[;,]\s*(?:thereafter|then|after\s+which|selepas\s+itu)\s*$|\s+(?:thereafter|then)\s*$', lead, _F)
            name, extra = (lead[:m.start()], lead[m.start():]) if m else (lead, '')
        name = _clean_desc(name)
        fr = re.match(r'^free\s+(storage|detention|demurrage|waiting(?:\s+time)?|parking|standby|stand-by)\s+(?:time\s+)?(?:for\s+)?(?:the\s+first\s+|up\s+to\s+)?(\d+)\s*(days?|hours?|hrs?|jam|hari)\b', name, _F)
        if fr:
            name = f"{fr.group(1)[:1].upper() + fr.group(1)[1:].lower()} after {fr.group(2)} free {fr.group(3).lower()}"
        elif re.search(r'\bfree\s+time\b|\bhours?\s+(?:are\s+)?free\b', name, _F) and not TIMED.search(name):
            name = 'Waiting time after ' + name[:1].lower() + name[1:]
        import quote_kinds
        import quote_rows
        if quote_rows.NO_CHARGE.search(name):
            return None                                      # 1D72: "Our liability is limited to RM 50,000.00 per shipment"
        if re.match(r'(?:total\s+)?(?:sum\s+insured|insured\s+(?:value|sum|amount)|(?:cargo|invoice|declared|goods|cif|fob)\s+value|credit\s+limit|value\s+of\s+(?:cargo|goods))\b', name, _F):
            return None                                      # "Sum insured: RM 480,000.00" is no charge
        if not name or len(name) < 3 and not _TWO.fullmatch(name) or re.fullmatch(r'[\d\W]+', name) or INFO_RX.search(re.sub(r'(?<=[A-Za-z]\s)\d[\d.,]*\s*(?:cbm|m3|kgs?|pallets?|cartons?|ctns?|pkgs?)\b', '', name, flags=_F) if re.match(r'\W*(?i:ex|from|to|dari|ke)\s+[A-Z]', name) else name) and quote_kinds.kind({'type': name}) == 'other' \
                and not re.search(r'\b(?:fee|charges?|caj|rate|upah|freight|cost|kos)\b', name, _F) and not __import__('fee_map').classify(name).types:      # (1D72: "Cargo insurance RM 325.00/shpt" is a fee)
            return None
        if pc and pc.start() < a:
            if re.search(r'\bmin(?:imum)?\.?\s*(?:charge\s*)?(?:of\s*)?$', lead, _F) and not re.search(r'[+=]\s*$', lead):
                f = _prose_fee(t[:mm[0][2]].rstrip(' ,;(') , mode, bare, named)       # the percentage, then "minimum RM 50"
                if f and f['unit'] == '%':
                    f['min'] = v
                    f['currency'] = f['currency'] or (_CUR.get(cur.upper(), '') if cur else '')
                    f['note'] = re.sub(r'\s+', ' ', t[pc.end():]).strip(' .,;:()')[:200]
                    return f
            return None
        unit = unit_in(rest, prose=True) or unit_in(rest) if re.match(r'\s*(?:per\b|/|sehala|sejam|sehari|setrip|each|setiap|an?\s+(?:day|trip|hour|week|month|set|container|shipment|unit|pallet|way)\b|\()', rest, _F) else ''
        rest_note = re.sub(r'^\s*(?:(?:(?:/\s*per\b|per\b|/)\s*[\w\'.]+(?:\s*/\s*[\w\'.]+)?|sehala|sejam|sehari|setrip)\s*)+', '', rest, flags=_F)
        if re.match(r'\s*(?:or|atau)\b', rest_note, _F):
            rest_note = re.sub(r'^\s*/\s*', '', rest)          # "per m3 or MT (round up)" is said whole
        else:
            per = re.findall(r'(?:/\s*per\b|\bper\b|/)\s*([\w\'.]+)', rest[:len(rest) - len(rest_note)])
            if len(per) > 1 and unit and unit_in('per ' + per[1], prose=True) not in ('', unit):
                rest_note = ('per ' + ' per '.join(per[1:]) + ' ' + rest_note).strip()     # "per cbm per day": per day, said
        many = re.match(r'^\s*[x×]\s*(\d{1,4}(?:\.\d+)?)\s*(?:[A-Za-z]+)?\b', rest_note) if unit else None
        if many:
            rest_note = rest_note[many.end():]                 # "RM 450.00 per day x 3 days"
        low = QP._MIN_N.search(rest_note) if unit in ('CBM', 'W/M', 'TON', 'KG', 'HOUR', 'DAY', 'TRIP') else None
        least = round(float(low.group('q').replace(',', '')) * v, 2) if low and v > 0 and (unit_in('per ' + low.group('u'), prose=True) or unit) in (unit, 'CBM' if unit == 'W/M' else unit) else None
        f = _fee(name, rate=v, min=least, qty=float(many.group(1)) if many else None, currency=_CUR.get(cur.upper(), '') if cur else '', unit=unit or '', includes=QP.covers(rest) if '(' in rest or ',' in rest else [],
                 note=re.sub(r'\s+', ' ', (extra.strip(' ,;:') + ' ' + rest_note).strip(' .,;:()'))[:200])
        return f
    if pc:
        times = next((x for x in PCT.finditer(t) if x.start() > pc.start() and re.search(r'[x\u00d7*]\s*$', t[:x.start()])), None)
        if times:                                              # "Marine insurance (cargo value + 10%) x 0.3%": 0.3 % is charged
            pc = times
        lead = t[:pc.start()]
        if times:
            lead = re.sub(r'\s*\(?[^()]*\bvalue\b[^()]*\)?\s*[x\u00d7*]\s*$|\s*[x\u00d7*]\s*$', '', lead, flags=_F) or lead
        name = _clean_desc(lead.split(':', 1)[0])
        if not name or len(name) < 3 or __import__('quote_rows').NO_CHARGE.search(name):
            return None
        f = _fee(name, rate=float(pc.group('num').replace(',', '')), unit='%', note=t[pc.end():].strip(' .,;()')[:200])
        return f
    # no figure: "Tol: termasuk dalam harga", "Documentation: FOC", "Police escort, if required, will be charged at cost",
    # "Lifting permit (JPJ) - at cost"
    c = 'incl' if C_INCL.search(t) else 'cost' if C_COST.search(t) else 'tba' if C_TBA.search(t) else ''
    if not c:
        return None
    m = re.match(r'^\W*(?:\d{1,2}[.)]\s+|[•\-*]\s*)?([^:,]{3,50}?)\s*(?::|,|\s+[-–—]\s+|\s+(?:will|is|are|shall|akan|adalah)\b|\s+(?P<dl>as\s+per|at\s+cost|subject\s+to|mengikut)\b)', t, _F)
    if not m:
        return None
    name = _clean_desc(m.group(1))
    import quote_kinds
    if not name or len(name.split()) > 7 or re.search(r'\b(?:rates?|prices?|harga|quotation|above|all|our)\b', name, _F) \
            or (not named and not (c == 'incl' and re.match(r'^[^:]{3,40}:\s*(?:included|inclusive|foc|free|termasuk)', t.strip(), _F)) and quote_kinds.kind({'type': name}) == 'other' and not re.search(r'\b(?:fee|charges?|caj|upah|cost)\b', name, _F)):
        return None
    return _fee(name, cond=c, note=(t[m.start('dl'):] if m.group('dl') else t[m.end():]).strip(' .,;:')[:200])


def _reckoned(cells):
    """1D29 · "THC 40HC | 575.00 | CTR | x 2 | 1,150.00" under no heading: a price, how many and the amount that agree say themselves what
    each figure is — {'rate', 'qty', 'unit', 'amount', 'currency'}, else None. Never for words that are no fee, never for one figure alone."""
    if not 4 <= len(cells) <= 7 or not re.search(r'[A-Za-z]{3}|\b(?:[BD]\s*/\s*[LO]|[OA]\s*[/.]\s*F)\b', cells[0]) or TOTAL_RX.search(cells[0]) or SKIP_RX.search(cells[0]) or _CARGO_LINE.match(cells[0]):
        return None
    price, qty, unit, cur = [], None, '', ''
    for c in [y for x in cells[1:] for y in (lambda m: m.groups() if m and unit_in(m.group(1)) else (x,))(re.fullmatch(r'\s*((?:per\s+|/\s*)?[A-Za-z/]{2,12}?)\s*(x\s*\d{1,3})\s*', x, _F))]:
        c = c.strip()
        if re.fullmatch(CUR, c, _F):
            cur = cur or _CUR.get(c.upper(), '')
            continue
        k = cell_kind(c)
        if k[0] == 'qty':
            if qty is not None:
                return None
            qty = float(re.search(r'\d+(?:\.\d+)?', c).group(0))
        elif k[0] == 'money' and k[2] >= 0:
            price.append(k[2])
            cur, unit = cur or k[1], unit or k[3]
        elif k[0] == 'unit' or unit_in(c) and re.fullmatch(r'(?:per\s+|/\s*)?[A-Za-z/]{1,12}', c, _F):
            unit = unit or unit_in(c)
        else:
            return None
    if len(price) == 3 and qty is None:                    # "2 | 575.00 | CTR | 1,150.00", "575 | 2 | 1,150": the small whole number is how many
        n = next((x for x in sorted(price[:2]) if x == int(x) and 0 < x <= 200), None)
        if n is None:
            return None
        price.remove(n)
        qty = n
    if len(price) != 2 or qty is None or not qty or not unit or unit == '%':
        return None
    if cur not in ('', 'MYR'):                             # 1D75: "3 | USD 985.00 | 11,609.31": the price in USD, the amount in RM ("3 USD" was taken for the price)
        fx, lo_hi = price[1] / (price[0] * qty) if price[0] > 0 else 0, {'USD': (3.2, 5.5), 'EUR': (3.8, 6.2), 'SGD': (2.6, 3.9), 'CNY': (.5, .8)}.get(cur)
        if lo_hi and lo_hi[0] <= fx <= lo_hi[1]:
            return {'rate': price[0], 'qty': qty, 'unit': unit, 'currency': cur, 'exRate': round(fx, 4)}
        return {'rate': price[0], 'qty': qty, 'unit': unit, 'currency': cur} if abs(fx - 1) < 1e-6 else None
    if abs(price[0] * qty - price[1]) > .011:
        return None
    return {'rate': price[0], 'qty': qty, 'unit': unit, 'amount': price[1], 'currency': cur}


def _pair(cells):
    """1D29 · "Depot gate charge | : 34.49 /container", "Haulage | 1,025 per trip": a list of fees that writes no RM. Only a service's name with
    a price and its unit and nothing else ("Haulage | 3 trips" is how many; a weight or a volume is no price)."""
    if len(cells) != 2 or not (QP._is_service(cells[0]) or len(cells[0]) <= 48 and re.match(r'\W*[A-Za-z]', cells[0]) and __import__('fee_map').classify(cells[0]).types) or TOTAL_RX.search(cells[0]) or SKIP_RX.search(cells[0]) or _CARGO_LINE.match(cells[0]) or re.search(r'\b(?:free|validity|days?|hours?)\b', cells[0], _F):
        return None
    c = re.sub(r'^[:=\s]+', '', cells[1])
    m = re.fullmatch(r'(?P<n>' + NUM + r')\s*(?P<u>(?:/\s*|per\s+|each\s+)?[A-Za-z][A-Za-z/]{1,12})\.?', c, _F)
    if not m or unit_in(m.group('u')) in ('', '%'):
        return None
    v, said = float(m.group('n').replace(',', '')), bool(re.match(r'/|per|each', m.group('u'), _F))
    if not said and (unit_in(m.group('u')) in ('KG', 'CBM', 'TON', 'W/M', 'DAY', 'HOUR') or v < 20 and '.' not in m.group('n') or re.search(r'[a-z]s$', m.group('u'))):
        return None
    return {'rate': v, 'unit': unit_in(m.group('u'))}


def _cells_fee(r, mode=''):
    """A fee written across a few cells, no table header above it: "1. | Ocean Freight | : MYR 370.00 per cbm",
    "1.3 Agency fee | RM 200.00/per shpt | RM 200.00", "a. | Normal Truck | : MYR 400.00 per trip"."""
    cells = [c['t'].strip() for c in r.cells if c['t'].strip()]
    no, sub = None, ''
    if cells:
        mno = re.match(r'^\W*(\d{1,2})(?:\.\d{1,2})*[.)]?\s+(?=[A-Za-z(])', cells[0])
        if mno:
            no, cells[0] = int(mno.group(1)), cells[0][mno.end():]
    while cells and re.fullmatch(r'\(?(?:\d{1,2}(?:\.\d{1,2})?|[a-h]|[ivx]{1,4})[.)]?|[•\-*·]', cells[0], _F):
        m = re.match(r'\(?(\d{1,2})', cells[0])
        if m and no is None:
            no = int(m.group(1))
        if re.fullmatch(r'\(?[a-h][.)]', cells[0], _F):
            sub = cells[0].strip('().').lower()
        cells = cells[1:]
    if len(cells) < 2 or money(cells[0]) and not re.search(r'[A-Za-z]{3,}', re.sub(r'\b(?:' + CUR + r')\b', '', cells[0], flags=_F)):
        return None
    if re.match(r'\W*(?:incl(?:udes?|uding|usive|\.)|termasuk)\b', cells[0], _F):
        return None             # 1C93: "Include local charges at POL … | 1,234.56" — what the fee above includes
    m = re.match(r'^\(?([a-h])[.)]\s+', cells[0], _F)
    if m:
        sub = m.group(1).lower()
        cells[0] = cells[0][m.end():]
    # 1C93: a quantity in the cell before the currency column ("1 | MYR | 0.00") is not "1 MYR"
    cells = cells[:1] + [c for k, c in enumerate(cells[1:], 1)
                         if not (re.fullmatch(r'\d{1,3}', c) and k + 1 < len(cells) and re.fullmatch(CUR, cells[k + 1], _F))]
    r_ = _reckoned(cells) or _pair(cells)        # 1D29
    if r_:
        f = _fee(_clean_desc(cells[0]), **r_)
        f['_no'], f['_sub'] = no, sub
        return f
    least = None                                 # 1D24: "Port charges (Min RM 80) | RM 48/CBM", "CFS | RM 43 per CBM (min RM 115)"
    for k, c in enumerate(cells):
        ms = _MIN_SAID.search(c)
        if ms and (k == 0 or money(c[:ms.start()] + ' ' + c[ms.end():]) or k > 1):
            least, cells[k] = float(ms.group('n').replace(',', '')), (c[:ms.start()] + ' ' + c[ms.end():]).strip(' ,;:')
            break
    cells = [c for c in cells if c]
    rest = ' '.join(cells[1:])
    if len(cells) < 2:
        return None
    if not (money(rest) or PCT.search(rest) or cond_of(rest, False)) or TOTAL_RX.search(cells[0]) or SKIP_RX.search(cells[0]):
        return None
    f = _prose_fee(cells[0].rstrip(' :') + ': ' + re.sub(r'^[:=\s]+', '', rest), mode, named=True)
    if not f:
        return None
    if not f['unit']:
        # 1C93: the unit in a cell of its own ("1 | SET | MYR | 150.00") when the table's header was not read
        u = next((unit_in(c) for c in cells[1:] if re.fullmatch(UNIT_ONLY, c, _F) and unit_in(c) not in ('', '%')), '')
        if u:
            f['unit'] = u
    mm = money(rest)
    if len(mm) >= 2 and f['unit'] != '%' and not re.search(r'[+=]', rest):
        f['amount'] = mm[-1][1]            # "RM 54.00/per m3 or MT … RM 162.00": the line's amount at the end
        f['note'] = re.sub(r'\s*(?:' + CUR + r')?\s*' + NUM + r'\s*$', '', f['note'], flags=_F).strip(' ,;')
    mn = re.search(r'\bmin(?:imum)?\b[^\d\n]{0,25}?(?:(?:' + CUR + r')\s*)(' + NUM + r')', rest, _F)
    if mn and f['rate'] and float(mn.group(1).replace(',', '')) != f['rate']:
        f['min'] = float(mn.group(1).replace(',', ''))
    # 1C93: a row of a table whose header was not read (a scan): "MYR | 120.00 1.00 | 120.00 SST-SV | 6.00 | 7.20 | 127.20" —
    # the price is the number that times the quantity gives the line's amount, not the tax percentage after it
    vals = [v for _, v, _, _ in mm][:8]
    if len(vals) >= 3 and f['unit'] != '%' and not re.search(r'[+=x×]', rest, _F):
        for i in range(len(vals) - 2):
            p_, q_, a_ = vals[i], vals[i + 1], vals[i + 2]
            if p_ > 0 and 0 < q_ <= 1000 and a_ > 0 and abs(p_ * q_ - a_) <= max(0.011, a_ * 0.002):
                if f['rate'] != p_:
                    f['rate'], f['amount'] = p_, a_
                    if q_ != 1 and not f.get('qty'):
                        f['qty'] = q_
                break
    if least and f['rate'] and f['unit'] != '%':
        f['min'] = f['min'] or least
    f['_no'], f['_sub'] = no, sub
    return f


def _excluded_names(t):
    """"Rates exclude permits and unloading." / "Duties and taxes are not included." / "Tidak termasuk: …" -> the names."""
    # 1D41: "7. Fumigation work is not included on above offer rate and …", "1. Marine insurance excluded and shall be client's own responsibility"
    m = re.match(r'^\W*(?:\d{1,2}[.)]\s*|[•\-*]\s*)?(?P<what>[A-Za-z][^.:;]{2,60}?)\s+(?:(?:are|is)\s+)?(?:not\s+included|excluded)\s+(?:(?:in|on|from|under)\s+(?:the\s+|our\s+)?(?:above\b|quot\w*|offer\b|rates?\b|price\b)|and\s+(?:shall|will|to\s+be|is|are)\b)', t.strip(), _F)
    if m and not re.match(r'(?:the\s+)?(?:above|our|all)?\s*(?:rates?|prices?|charges|quotation|offer)\b', m.group('what'), _F):
        return _names(m.group('what'))
    m = re.match(r'^\W*(?:\d{1,2}[.)]\s+|[•\-*]\s*)?(?:(?:the\s+)?(?:above\s+)?(?:rates?|prices?|charges|quotation|harga|kadar)\s+(?:do(?:es)?\s+not\s+include|exclud\w*)\s+)?'
                 r'(?P<what>[A-Za-z][^.:;]{2,80}?)\s+(?:are|is)\s+(?:not\s+included|excluded|not\s+covered)\s*\.?$', t.strip(), _F)
    if m:
        return _names(m.group('what'))
    ex = EXCL_RX.search(t)
    if ex and re.match(r'\W*(?:prior|further|advance|any\s+(?:prior|further))?\s*notice\b', ex.group('what'), _F):
        return []                                         # 1D41: "subject to change without prior notice" leaves nothing out
    what = re.split(r'(?<=[a-z)])\.\s+(?=["“”*\'A-Z])|\s[*“”]', ex.group('what'), maxsplit=1)[0] if ex else ''      # 1D45: "… handling charge and storage. *Additional services will be provided as agreed"
    return [x for x in _names(what) if not re.match(r'(?:shall|will|on|apply|applies|prior|be|to\s+be|is|are|or|of)\b', x, _F)] if ex else []


def _included_names(t):
    """"Toll and fuel included." / "Tol dan diesel termasuk." -> ['Toll', 'Fuel'] (fees the prices include, said once)."""
    if re.search(r'\bnot\s+(?:be\s+)?(?:included|inclusive)|\btidak\s+termasuk|\bexclud', t, _F):
        return []
    m = re.match(r'^\W*(?:\d{1,2}[.)]\s+|[•\-*]\s*)?(?P<what>[A-Za-z][^.:;]{2,60}?)\s+(?:are\s+|is\s+)?(?:included|inclusive|foc|free\s+of\s+charge|termasuk)\s*\.?$', t.strip(), _F)
    if not m or re.search(r'\b(?:rates?|prices?|charges?|harga|kadar|quotation|above|all)\b', m.group('what'), _F):
        return []
    return _names(m.group('what'))


_DEDUCTS = re.compile(r'\b(?:discount\w*|rebate\w*|less|deduct\w*|credit\w*|refund\w*|waive\w*|off|offset|promo\w*|special|offer|goodwill|adjustment|rounding|potongan|diskaun|tolak|advance|deposit|paid|return\w*)\b', _F)


_REST_SAME = re.compile(r"\b(?:(?:the\s+)?(?:rest|others?|balance|remaining)|all\s+other|other)(?:\s+(?:of\s+(?:the\s+)?)?(?:charges?|rates?|prices?|costs?|items?|fees?|terms?(?:\s+and\s+conditions?)?))*\s+(?:is\s+|are\s+|all\s+|to\s+|will\s+|still\s+|shall\s+)*(?:remains?|same|unchanged|maintain\w*|as\s+(?:per\s+)?(?:quoted|before|previous|below|earlier)|no\s+change|stay)\b"
                        r"|\blain[\s-]*lain\s+(?:harga\s+)?(?:sama|kekal)\b", _F)


def _uncoded(out):
    """1D08 · "A1 Seal Fee, A2 Documentation, B1 Delivery" in most of the fees: item numbers, not part of their names."""
    rx = re.compile(r'^([A-HJ])\s?[.\-]?(\d{1,2})[.)]?\s+(?=[A-Za-z(])')
    lines = out.get('lines') or []
    got = [(l, m) for l in lines for m in [rx.match(str(l.get('description') or ''))] if m]
    codes = {(m.group(1), int(m.group(2))) for _, m in got}
    if len(got) >= 2 and len(got) >= .6 * len(lines) and len(codes) == len(got) and any(n == 1 for _, n in codes) and all(n == 1 or (a, n - 1) in codes for a, n in codes):
        for l, m in got:
            l['description'] = l['description'][m.end():]
    return out


def _held_longer(out, doc, body):
    """1D43 · "We can extend the validity until 31 January", written over the quotation it is about: the new last day."""
    if doc.get('_under') or not body.strip() or re.search(r'boiler\s*mech|bmgreentech', str(doc.get('fromEmail') or ''), _F):
        return
    lines = body.split('\n')
    parts = _thread(lines)
    at = doc.get('at')
    used = at if at is not None else next((i for i, x in enumerate(parts) if _offers(lines[x[0]:x[1]])), 0)
    if not used or used >= len(parts):
        return
    ours = lambda a: bool(re.search(r'boiler\s*mech|bmgreentech', str(_mail_top(lines, a).get('fromEmail') or ''), _F))      # noqa: E731
    for s in re.split(r'(?<=[.;!?])\s+|\n', '\n'.join('\n'.join(lines[x[0]:x[1]]) for x in parts[:used] if not ours(x[0]))):
        if re.search(r'\bvalid\w*|\bextend\w*|\bhold\b|\bsah\b', s, _F) and not re.search(r'\?\s*$|^\W*(?:can|could|may|please|pls|kindly)\b|\b(?:cannot|unable|not\s+able|can\s*n[o\u2019\']?t)\b', s, _F):
            day = _valid_end(s)
            if day and day > str(out.get('validUntil') or '') and day >= str(doc.get('sent') or '')[:10]:
                out['validUntil'], out['validityNote'] = day, s.strip()[:160]
                return


def _state(doc):
    """What a reading of doc depends on: the same state, the same reading. Pages, files and their words are told apart by the object they are (they
    live as long as doc does)."""
    out = []
    for k in sorted(doc):
        v = doc[k]
        if k in ('_kept', '_words'):
            continue
        if isinstance(v, (list, tuple)):
            v = tuple(id(x) if isinstance(x, (dict, list)) else x for x in v)
        elif isinstance(v, (set, frozenset)):
            v = frozenset(v)
        elif isinstance(v, dict):
            v = id(v)
        out.append((k, v))
    return tuple(out)


def reading(doc):
    """1D44 · one file is asked for several times — to choose the way its table is read, to compare it, to give it: read once for each way, the
    answer kept with doc."""
    import copy
    kept = doc.setdefault('_kept', {})
    try:
        at = _state(doc)
        hit = kept.get(at)
    except TypeError:                                   # something in it that cannot be compared: read, as before
        return _read_now(doc)
    if hit is None:
        before = dict(doc)
        out = _read_now(doc)
        kept[at] = (copy.deepcopy(out), {k: v for k, v in doc.items() if k not in before or before[k] is not v})
        return out
    doc.update(hit[1])
    return copy.deepcopy(hit[0])


def _read_now(doc):
    """The quotation read, a haulier's price list of lorries as such a paper is written (1D45: quote_lorry.py)."""
    import quote_lorry
    out = _read_general(doc)
    return quote_lorry.better(out, doc, rows_of(doc, plain=True))


def _read_general(doc):
    """The quotation read (_reading) — and, 1D06, when an e-mail changes a price of the quotation under it ("haulage can go down
    to RM 900, the rest remains"), that quotation with the new price in it."""
    out = _uncoded(_reading(doc))
    printed = not str(doc.get('body') or '').strip() and bool(doc.get('_printed'))             # 1D43: an e-mail printed to PDF is one too
    body = '\n'.join(doc['_printed']) if printed else str(doc.get('body') or '')
    _held_longer(out, doc, body)
    if doc.get('_under') or not body.strip() or doc.get('pages') and not printed or not _REST_SAME.search(_latest_message(body, doc.get('at'))):
        return out
    lines = body.split('\n')
    parts = _thread(lines)
    k = next((i for i, x in enumerate(parts) if _offers(lines[x[0]:x[1]])), None)
    if k is None:
        return out
    new = [l for l in out.get('lines') or [] if l.get('rate') and l.get('unit') != '%']
    for x in parts[k + 1:]:
        old = _reading({'body': '\n'.join(re.sub(r'^\s*(?:>\s?)+', '', y) for y in lines[x[0]:x[1]]), 'subject': x[2], 'pages': [], '_under': True})
        had = [l for l in old.get('lines') or [] if l.get('rate') or l.get('cond')]
        if len([l for l in had if l.get('rate')]) < 2 or len(had) <= len(new):
            continue
        import quote_kinds
        words = lambda l: {w for w in re.findall(r'[a-z]{3,}', str(l.get('description') or '').lower())} - {'the', 'for', 'and', 'per', 'charge', 'charges', 'fee', 'fees', 'rate', 'price', 'from', 'cost', 'example', 'new', 'can', 'reduce', 'reduced', 'our'}
        used = set()
        for l in new:
            size = lambda y: set(re.findall(r"\b(?:20|40|45)|\b\d{1,3}(?=\s*-?\s*t)", str(y.get('description') or '')))
            fit = [(len(words(l) & words(h)) * 2 + (quote_kinds.family(h.get('description') or '') == quote_kinds.family(l.get('description') or '') not in (None, '', 'OTHER') and not (quote_kinds.family(h.get('description') or '') == 'PERMIT_ESCORT')) + bool(size(l) & size(h)) - 3 * bool(size(l) and size(h) and not size(l) & size(h)), -i, h)
                   for i, h in enumerate(had) if id(h) not in used and h.get('unit') != '%']
            best_ = max(fit, key=lambda z: z[:2]) if fit else None
            if best_ and best_[0] >= 1:
                h = best_[2]
                used.add(id(h))
                h['note'] = (('was %s; ' % format(h['rate'], ',.2f') if h.get('rate') else '') + str(h.get('note') or '')).strip('; ')
                h.update(rate=l['rate'], amount=None, currency=l.get('currency') or h.get('currency'))
            else:
                had.append(l)
        for c in re.split(r'[,;.\n]|\s&\s|\band\b', _latest_message(body)):      # "permit waived"
            if re.search(r'\b(?:waived?|foc|free\s+of\s+charge|no\s+charge|percuma)\b', c, _F) and not re.search(r'\bnot\b|n[o\']t\s+(?:able|waive)|\bunable\b|\bcannot\b|\d', c, _F):
                w = {x for x in re.findall(r'[a-z]{3,}', c.lower())}
                for h in had:
                    if id(h) not in used and words(h) and words(h) <= w:
                        used.add(id(h))
                        h['note'] = ('was %s; waived; ' % format(h['rate'], ',.2f') if h.get('rate') else 'waived; ') + str(h.get('note') or '')
                        h['note'] = h['note'].strip('; ')
                        h.update(rate=0, amount=0)
        out['lines'], out['quotedTotal'] = had, {}
        for q in ('excludes', 'terms'):
            out[q] = out.get(q) or old.get(q)
        for q in ('origin', 'destination', 'validUntil', 'validityNote', 'sstPercent', 'mode', 'quotationNo'):
            if not out.get(q) and old.get(q):
                out[q] = old[q]
        out['lump'] = False
        break
    return out


_TON_CELL = re.compile(r"^\W*(?:\d{1,3}(?:\.\d)?\s*-?\s*(?:tonners?|tonnes?|tons?|tan|t|wheelers?)\b[\w\s'/()-]{0,20}|(?:20|40|45)\s*-?\s*(?:ft|feet|footer|')\s*(?:trailer|low\s*-?\s*(?:loader|bed)|flat\s*-?\s*bed|lorry|truck)[\w\s]{0,12})\W*$", _F)


def _next_size(last, f, r):
    """1D24 · a row of a table with no name of its own, only a size and a price, under a fee with another size: that fee for this size. A lorry's
    size stands in a cell of its own too ("Trucking | 3 ton | 650" over "| 10 ton | 1,200")."""
    if f['description'] or f['_no'] is not None or f['rate'] is None or f['cond'] or not last.get('description') or last.get('unit') == '%':
        return None
    lab, was = f.get('_ubox') or '', last.get('_eqlab') or ''
    if lab and was and lab != was:
        base = re.sub(r"\s*\((?:%s)\)$" % re.escape(was), '', last['description'])
        return dict(f, description=f'{base} ({lab})', _eqlab=lab, unit='CONT', note='', includes=[])
    ton = lambda cells: next((c['t'].strip() for c in cells if _TON_CELL.match(c['t'])), '')
    size = ton(r.cells)
    if size and not lab:
        base = last.get('_of') or last['description']
        own = last.get('_ton') or next((x for x in re.split(r';\s*', last.get('note') or '') if _TON_CELL.match(x)), '')
        if own and own.lower() != size.lower():
            if not last.get('_ton'):
                last['description'], last['_ton'], last['_of'] = f'{base} — {own}', own, base
                last['note'] = '; '.join(x for x in re.split(r';\s*', last['note']) if x != own)
            return dict(f, description=f'{base} — {size}', unit='TRIP', note='', includes=[], alt=True, _ton=size, _of=base)
    return None


def _same_sizes(t, known):
    """1D52 · "THC : RM 455/685/685" under "O/F 20GP/40GP/40HC : USD 500/900/950": the same sizes in the same order. None when the count is another."""
    m = re.match(r'^(?P<n>[^\d:=]*[A-Za-z][^\d:=]*?)\s*[:=\-–|]*\s*(?P<c>' + CUR + r')\s*(?P<p>' + NUM + r'(?:\s*/\s*' + NUM + r')+)\s*(?P<e>\D{0,40})$', t, _F) if known else None
    p = [float(x.replace(',', '')) for x in re.split(r'\s*/\s*', m.group('p'))] if m else []
    if not p or len(p) != len(known) or not all(p):
        return None
    c = _CUR.get(m.group('c').upper(), '')
    return {'name': m.group('n').strip(' .:;,-–—|'), 'prices': [(lab, c, v, '') for (lab, _), v in zip(known, p)], 'tail': m.group('e').strip(' .,;:/|)-–—'), 'kind': known[0][1]}


def _by_size(r, head, section, sec_cond, sec_cur, mode, sec_label, in_terms, above, known=None):
    """1D24 · the fees of a line that has a price for each size (quote_sizes.py): one for each, named with its size; None when it is no such line."""
    import quote_kinds
    z = QZ.prices(' | '.join(c['t'] for c in r.cells), money, table=bool(head) and len(r.cells) >= 2) or _same_sizes(' '.join(c['t'] for c in r.cells), known)
    if not z:
        return None
    if known is not None:
        known[:] = [(x[0], z['kind']) for x in z['prices']]
    named = lambda x: _clean_desc(re.sub(r'^\W*(?:(?:\d{1,2}(?:\.\d{1,2})*[.)]?\s*\|?|\(?[a-h][.)])\s+(?=[A-Za-z(]))?', '', re.sub(r'\s*\|\s*', ' ', x)).strip(' :'))
    name = named(z['name'])
    if not name and above and not QP.sentence_like(above) and not re.search(r'\b(?:from|to|date|ref|attn|valid\w*)\b', above, _F):
        name = named(above)
    if not name:
        name = 'Ocean freight' if z['kind'] == 'box' and mode in ('FCL', 'LCL', '') and not re.search(r'local|origin|destination|haulage|deliver|transport', section, _F) else 'Transport' if z['kind'] == 'lorry' else 'Charges'
    if len(name) > 110 or len(name.split()) > 7 and not QP._is_service(name) and quote_kinds.kind({'type': name}) == 'other':
        return None                              # a sentence: read as one (quote_prose.py)
    if re.search(r'\b(?:we|please|pleased|kindly|offer|quote|quoting|our\s+(?:rates?|price))\b', name, _F):
        return None
    tail, out = z['tail'], []
    every = unit_in(re.sub(r'^\s*(?=[A-Za-z/])', 'per ', tail) if re.match(r'\s*(?:cntr|container|trip|day|set|shpt)', tail, _F) else tail, prose=True)
    free = re.search(r'\b(?:after|selepas|beyond)\b.*\b(?:days?|hours?|hari|jam)\b|\bfree\s+(?:time|days?)\b', name, _F)
    for n, (lab, cur, v, w) in enumerate(z['prices']):
        u = unit_in(w if re.match(r'\s*(?:/|per\b|a\b|an\b)', w, _F) else 'per ' + w, prose=True) if re.search(r'[A-Za-z]{2}', re.sub(r'\b(?:per|for|each|and|or|a|an)\b', '', w, flags=_F)) else ''
        u = u or every
        if z['kind'] == 'lorry':
            f = _fee(f'{name} — {lab}', rate=v, unit=u if u not in ('', 'CONT') else 'TRIP', currency=cur, alt=n > 0)
        else:
            f = _fee(f'{name} ({lab})', rate=v, unit=u if u and not (lab == 'LCL' and u == 'CONT') else 'W/M' if lab == 'LCL' else 'CONT', currency=cur, _eqlab=lab)
        note = re.sub(r'^\W*(?:(?:per|/)\s*)?(?:containers?|cntrs?|ctnrs?|trips?|box)\b\W*', '', tail, flags=_F).strip(' .,;:')
        f['note'] = note[:200]
        g = _finish(f, '' if in_terms else section, 'if' if in_terms else sec_cond, sec_cur, mode, sec_label)
        if free and g['rate'] and not g['cond']:
            g['cond'] = 'if'
        g['fromTerms'] = bool(in_terms)
        out.append(g)
    return out


_FX_SAID = [re.compile(p, _F) for p in (
    r'(?:usd|us\$|sgd|s\$|eur)\s*1(?:\.0+)?\s*(?:=|:|@|to|is)\s*(?:rm|myr)\s*(' + NUM + r')',
    r'(?<![\d.])1(?:\.0+)?\s*(?:usd|us\$|sgd|s\$|eur)\s*(?:=|:|@|to|is)?\s*(?:rm|myr)\s*(' + NUM + r')',             # 1D24: "Exchange rate: 1 USD = RM 4.10"
    r'\b(?:usd|us\$|sgd|eur)\s*(?:/|-|to)\s*(?:rm|myr)\s*(?:=|:|@|is)?\s*(\d\.\d{2,4})\b',
    r'(?:exchange\s+rate|ex\.?\s*rate|rate\s+of\s+exchange|kadar\s+tukaran|\broe\b)[^\d\n]{0,40}?(\d\.\d{2,4})\b',
    r'(?:rm|myr)\s*(\d\.\d{2,4})\s*(?:/|per|to|=)\s*(?:usd|us\$|sgd|eur)\b')]


def _rate_of_exchange(text):
    """What one dollar is in ringgit, as the quotation says it ("USD 1 = RM 4.35", "1 USD = RM 4.10", "ROE: 4.35", "USD/MYR 4.35"); else None."""
    for rx in _FX_SAID:
        for m in rx.finditer(text):
            v = float(m.group(1).replace(',', ''))
            if .5 < v < 10 and abs(v - 1) > .001:
                return v
    return None


_FX_LIKELY = {'USD': (3.3, 5.3), 'SGD': (2.8, 3.9), 'EUR': (4.0, 6.0), 'CNY': (.5, .8), 'BND': (2.8, 3.9)}


def _fx_by_amount(fees):
    """1D24 · a price in USD with its amount in ringgit beside it ("USD 1,135.00 | 2 | 9,307.00") says the rate of exchange, when the
    lines that do agree on it."""
    said = {}
    for f in fees:
        lo = _FX_LIKELY.get(f['currency'] or '')
        if not lo or not f['rate'] or not f['amount'] or f['unit'] == '%' or f.get('exRate'):
            continue
        v = f['amount'] / (f['rate'] * (f['qty'] or 1))
        said.setdefault(f['currency'], []).append((v, .006 / (f['rate'] * (f['qty'] or 1))) if lo[0] <= v <= lo[1] else (None, 0))
    out = {}
    for cur, L in said.items():
        if all(v for v, _ in L):
            v0, e0 = min(L, key=lambda x: x[1])
            if all(abs(v - v0) <= e + e0 + 1e-9 for v, e in L):
                r = next((round(v0, n) for n in (2, 3, 4) if abs(round(v0, n) - v0) <= e0 + 1e-9), None)
                if r:
                    out[cur] = r
    return out


_AFTER_TABLE = re.compile(r'^\W*(?:validity\b|valid\s+(?:until|till|for|up|thru)\b|payment\b(?!\s+(?:charges?|fees?|handling))|credit\s+(?:terms?|period)\b|terms?\s+of\s+payment\b|exchange\s+rate\b'
                          r'|(?:this|our|the\s+above)\s+(?:quotation|quote|offer|rates?|prices?)\b|(?:above|quoted|all)\s+(?:rates?|prices?|charges?)\b|(?:the\s+)?(?:rates?|prices?|charges?)\s+(?:is|are|quoted|above|shall|will)\b'
                          r'|subject\s+to\b|sebut\s*harga\s+ini\b|harga\s+(?:di\s*atas|sah)\b|tempoh\s+sah\b|bayaran\b|terma\b)', _F)


def _reading(doc):
    """An extracted quotation (supplier_document_import.extract(…, with_pages=True)) → the reading, in the AI's JSON shape."""
    rows = rows_of(doc)
    meta = _meta(rows, doc)
    mode = meta.get('mode') or ''
    fees, totals, terms, excludes = [], [], [], []
    head, section, sec_cond, sec_cur, in_terms, sec_label, pending, parent = None, '', '', '', False, '', None, ''
    last_fee, last_row = None, None
    fx = None
    alltext = doc['_words'] = '\n'.join(r.text for r in rows)
    fx = _rate_of_exchange(alltext)
    # a picture or file attached to the e-mail with no price in it (a packing list, a shipping mark, a map) has numbers
    # that are not fees
    unpriced = _unpriced(rows)
    chat = [r for r in rows if r.src == 'body'] if not doc.get('pages') and not doc.get('sources') and len(alltext) <= 700 else \
        rows if len(alltext) <= 700 and len(rows) <= 14 and not any(len(r.cells) >= 3 for r in rows) and re.search(r'(?m)^\W*(?:hi|hello|boss|bro|dear|salam|morning)\b|\b(?:can\s+do|confirm|tq|thks|harga)\b', alltext, _F) else []
    if not PRICED.search(alltext) and not any(a_['v'] >= 50 and QP._is_service(QP.strip_words(x[:a_['a']][-60:])) for r in chat for x in QP.sentences(r.text) for a_ in QP._amounts(x, True)):
        unpriced |= {r.src for r in rows}    # no price anywhere (a packing list scanned by mistake): no fees from it
    prose = {'fees': fees, 'subject': QP.subject_of([r.text for r in rows]), 'before': '', 'covers': [], 'excludes': excludes, 'terms': terms, 'mode': mode}
    skip, src, signed, said_line = 0, None, False, ''
    top_line = had_table = False
    size_at, sizes_, known = _size_heads(rows), [], []          # 1D43 · known: the sizes of the line above (1D52)
    blocks = []                                      # 1D07: "OPTION A - by trailer" over a table: (its name, the fees before it, the totals before it)
    for i, r in enumerate(rows):
        if skip:
            skip -= 1
            continue
        if r.src in unpriced:
            continue
        if r.src != src:
            # another file of the e-mail: its own tables and headings
            if src is not None:
                head, section, sec_cond, sec_cur, in_terms, sec_label, parent = None, '', '', '', False, '', ''
                last_fee, last_row = None, None
            src, signed = r.src, False
        t = r.text
        if _SIGN_OFF.match(t) and fees:
            signed = True                    # the sender's name, address and telephone from here on: no terms, no more words of a fee
            head, last_fee, last_row, pending = None, None, None, None
        # a wrapped sum ("… = RM" / "664.20")
        if re.search(r'(?:=|\+)\s*(?:' + CUR + r')?\s*$', t, _F) and i + 1 < len(rows) and money(rows[i + 1].text):
            t = t + ' ' + rows[i + 1].text
            skip = 1
        if len(r.cells) >= 3 and not re.search(r'\d[.,]\d{2}\b', t) and len(re.findall(r'\b(?:vessel|voyage|voy|etd|eta|closing|cut[\s-]*off|t/?t|transit)\b', t, _F)) >= 2:
            head, last_fee, pending = None, None, None          # 1D07: a sailing schedule under the fees
            last_row = r
            continue
        if i in size_at:
            sizes_.append((len(fees), size_at[i]))
            head, last_fee, last_row, pending, section, sec_label, sec_cond, in_terms = None, None, r, None, '', '', '', False
            continue
        mo = _OPTION_HEAD.match(t)
        if mo and len(r.cells) <= 2 and not re.search(r'\b(?:' + CUR + r')\s*\d|\d[.,]\d', t, _F) and not in_terms and any(money(x.text) for x in rows[i + 1:i + 7] if x.src == r.src and x.page == r.page):
            blocks.append((t.strip(' :.-–'), len(fees), len(totals)))
            last_fee, last_row, pending, section, sec_label, sec_cond = None, r, None, '', '', ''
            continue
        if blocks and len(r.cells) <= 2 and not money(t) and re.search(r'\b(?:both|all|either)\s+options?\b|\bcommon\s+(?:charges|costs)\b', t, _F):
            blocks.append(('', len(fees), len(totals)))
        # the table header — on one line, or two or three ("Ex." over "Rate"; "Rate (RM)  Unit" over "No  Description")
        h, used = stacked_header(rows, i) if not skip else (None, 0)
        if h:
            skip = used - 1
            head, last_fee, had_table = h, None, True
            if h['cur']:
                sec_cur = h['cur']
            in_terms = False
            last_row = r
            continue
        if head and len(r.cells) <= 2 and re.fullmatch(r'\(?(rm|myr|usd|sgd)\)?', t.strip(), _F):
            sec_cur = _CUR.get(re.sub(r'\W', '', t).upper(), sec_cur)
            continue
        said_cur = _IN_CUR.search(t) if not head and len(t) <= 140 and not money(t) else None
        if said_cur:
            sec_cur = _CUR.get(said_cur.group('c').upper(), sec_cur)          # 1D52: "Below are our charges in USD:"
        if TERMS_HEAD.match(t):
            in_terms, head = True, None
            continue
        if _DATE_LINE.match(t) and iso_date(t) and not re.search(r'\b(?:' + CUR + r')\s*\d', t, _F):
            continue                                                          # 1D29: "Dated : 20 Dec 26" is no fee of RM 26
        if _CARGO_LINE.match(t) and not re.search(r'\b(?:' + CUR + r')\b|\bper\b', t, _F):
            continue                                                          # "Cargo : 2 packages, 12.35 CRM, 7500 KGS": how much there is, not what it costs
        if not head and not fees and i < 12 and _ADDRESS_LINE.search(t) and not re.search(r'\b(?:' + CUR + r')\b|\bper\b|/', re.sub(r'\d+\s*/\s*\d+', '', t), _F):
            continue                                                          # "No. 40, Jalan Contoh 9, 49288 Example Town" over the table, read as 9492.88
        # 1D24: one line with a price for each size ("THC 20' RM 345, 40' RM 515"; "Haulage | 20'/40'/40'HC | 740/1,332/1,406")
        if len(r.cells) <= 6 and not TOTAL_RX.search(t) and not (head and any(k.startswith('eq:') for k, _, _ in head['cols'])):
            each = _by_size(r, head, section, sec_cond, sec_cur, mode, sec_label, in_terms, said_line if last_row is not None and last_row.page == r.page and r.y - last_row.y < 30 else '', known)
            if each:
                fees += each
                last_fee, last_row, pending = None, r, None
                continue
        said_line = t if len(t) <= 60 and not money(t) and len(r.cells) <= 2 else ''
        # 1D00: a paragraph, a chat message, a price for the whole job — read sentence by sentence (quote_prose.py)
        summed = had_table and len(money(t)) >= 2 and re.search(r'[+=]', t) and re.search(r'\b(?:sst|tax|total|jumlah)\b', t, _F)      # how the table's total is made up
        if not head and not in_terms and len(r.cells) <= 2 and not _cells_like(r) and not summed:
            got = _prose_row(t, prose, section, sec_cond, sec_cur, mode, sec_label)
            if got is not None:
                fees += got
                last_fee, last_row, pending = None, r, None
                if got:
                    parent = ''
                continue
            prose['before'] = t if len(t) <= 160 else ''
            if t.rstrip().endswith(':') or re.search(r'\b(?:as\s+(?:per\s+)?(?:below|follow\w*)|below|berikut)\b', t, _F):
                prose['heading'] = t
        if re.search(r'\b(?:hundred|thousand|million|ratus|ribu|juta)\b', t, _F) and re.search(r'\b(?:only|sahaja|sahaja\.)\b', t, _F):
            if TOTAL_RX.search(t) and money(t):
                totals.append(t)
            continue                     # the amount in words ("… EIGHTY-SIX CENTS ONLY")
        # the totals as printed ("USD charges … + local charges … + SST 8% on the local charges RM 121.60" says the SST)
        if len(money(t)) >= 2 and re.search(r'[+=]', t) and re.search(r'\b(?:sst|tax|total|jumlah)\b', t, _F):
            totals.append(t)
            last_fee, last_row = None, r
            continue
        if TOTAL_RX.search(t) and money(t) and not (head and _looks_fee(r, head)):
            totals.append(t)
            last_fee, last_row, pending = None, r, None
            continue
        if top_line and head and len(r.cells) == 1 and not money(t) and i + 1 < len(rows) and rows[i + 1].page == r.page and last_row is not None \
                and 0 < rows[i + 1].y - r.y < min(16, r.y - max(last_row.y, last_row.y1) + .5):
            f2 = _row_fee(rows[i + 1], head, section)
            if f2 and f2['_no'] is not None and f2['rate'] is not None and not (re.match(r'[a-z(]', t) and re.match(r'[A-Z]', f2['description'])):
                pending, last_row = _fee(t), r        # 1D07: "Haulage" over "3 | cargo: boiler parts | 1,040.50", as the rows before it
                pending['_below'] = True
                continue
        tn = re.sub(r'^\W*(?:\d{1,2}(?:\.\d{1,2})*[.)]?|[a-h][.)])\s*[–-]?\s*', '', t)
        if re.match(r'^\W*(?:sst|service\s+tax|sales\s+tax|gst|cukai)\b', tn, _F) and money(t) and (re.match(r'^\W*(?:sst|gst|(?:service|sales)\s+tax)\s*(?:\(?\s*@?\s*\d{1,2}\s*%\s*\)?)?\s*(?:(?:' + CUR + r')\s*)?[\d,.]+\W*$', tn, _F) or not (head and _looks_fee(r, head))):
            totals.append(t)
            last_fee, last_row = None, r
            continue
        if _TAX_ROW.match(tn) and len(r.cells) >= 2 and PCT.search(t) and not PCT.search(r.cells[-1]['t']) and [x for x in money(r.cells[-1]['t']) if x[1] >= 1 and x[0] in ('', 'MYR')]:
            totals.append('SST RM ' + format(money(r.cells[-1]['t'])[-1][1], ',.2f'))
            meta['sstPercent'] = float(PCT.search(t).group('num'))
            meta['sstNote'] = ' '.join(c['t'] for c in r.cells[1:-1])[:160]
            terms.append(' '.join(c['t'] for c in r.cells[:-1]))
            last_fee, last_row = None, r
            continue
        if len(r.cells) == 2 and not money(t) and re.fullmatch(r'\W*(?:own\s+(?:arrangements?|account|a/c|risk|cost)|(?:by|for|under)?\s*(?:the\s+)?(?:own|buyer|client|consignee|customer|shipper|others|your)(?:.?s)?\s*(?:own\s+)?(?:arrangements?|account|a/c|scope|side|cost)?|not\s+included|excluded)\W*', r.cells[1]['t'], _F):
            excludes += [re.sub(r'^\W*(?:\d{1,2}[.)]\s*)?', '', r.cells[0]['t']).strip(' :')[:80]]          # 1D41: "3. Marine insurance | Own arrangement"
            terms.append(t)
            last_fee, last_row = None, r
            continue
        ex = EXCL_RX.search(t)
        if ex and not money(t) and not PCT.search(t) and not TOTAL_RX.search(t) and len(re.split(r'(?<=[.!?])\s+(?=[A-Z•\d])', t.strip())) == 1:
            excludes += _excluded_names(t)
            terms.append(t)
            continue
        if SKIP_RX.search(t) and not money(t):
            if in_terms:
                terms.append(t)
            continue
        # a heading of the fees ("B. Origin charges — Port A", "Destination charges (MYR)", "Optional", "SITE WORK")
        priced = money(t) if not _NUMBERED_HEAD.match(t) else []                          # (1D24: the "2." of "2. LOCAL CHARGES" is no price)
        caps = len(r.cells) == 1 and t.isupper() and len(re.sub(r'[^A-Z]', '', t)) >= 6 and not priced and not TOTAL_RX.search(t) and not cond_of(t, False) \
            and not (last_fee is not None and last_row is not None and r.page == last_row.page and r.y - last_row.y < 14)
        if caps and head:
            sec_label = t.strip()
            section = re.sub(r'^(?:[A-H]|[IVX]{1,4}|\d{1,2})[.)]\s+', '', t).strip().capitalize()
            sec_cond = 'if' if re.search(r'optional|if\s+(?:applicable|any|required)|incidental', t, _F) else ''
            last_fee = None
            last_row = r
            continue
        # 1C93: "(B) Incidental charges: | (Only incur when applicable)" — a scan puts the bracketed note in a cell of its own
        if not priced and not (t.rstrip().endswith('.') and re.search(r'\b(?:from|dari|ex)\b.+\b(?:to|ke)\b|→', t, _F)) and (len(r.cells) == 1 or len(r.cells) == 2 and (re.fullmatch(r'\(?(?:rm|myr|usd|sgd|eur)\)?', r.cells[1]['t'], _F)
                                                          or re.fullmatch(r'\(\s*[A-Za-z][A-Za-z\s/&,\-]{2,48}\)', r.cells[1]['t'].strip())
                                                          and (re.match(r'\(?(?:[A-H]|[IVX]{1,4})[.)]\s', r.cells[0]['t']) or r.cells[0]['t'].rstrip().endswith(':')))) \
                and len(t) <= 80 and not re.search(r'[:=]\s*[^\s(]', t) and not re.search(r'\b(?:to|from|ke|dari|at|for|untuk)\s*:\s*$', t, _F) \
                and '→' not in t and SECTION_RX.search(t) and not cond_of(t, False) == 'cost' \
                and not INFO_RX.search(re.sub(r'\b(?:local|port)\b', '', t, flags=_F)) and not (head and last_fee and not (_NUMBERED_HEAD.match(t) or i + 1 < len(rows) and rows[i + 1].page == r.page and header_of(rows[i + 1])) and r.y - (last_row.y if last_row else 0) < _wrap_room(rows, r, last_fee) and r.page == (last_row.page if last_row else 0)):
            sec_label = t.strip()
            section = re.sub(r'^\(?(?:[A-H]|[IVX]{1,4}|\d{1,2})[.)]\s+', '', t).strip()
            section = re.sub(r'\s*\((?:rm|myr|usd|sgd)\)\s*', ' ', section, flags=_F).strip()
            section = re.sub(r'\s*:\s*(?=\()', ' ', section).strip(' :')
            sec_cond = 'if' if re.search(r'if\s+(?:applicable|any|required|incurred)|optional|not\s+included\s+in\s+the\s+total|incidental|jika\s+(?:perlu|ada)|when\s+applicable', t, _F) else ''
            cm = re.search(r'\((rm|myr|usd|sgd|eur)\)', t, _F)
            sec_cur = _CUR.get(cm.group(1).upper(), '') if cm else (sec_cur if head else '')
            # a heading inside the table ("Destination Charges (MYR)" between its rows) keeps the table's columns
            nxt = [x for x in rows[i + 1:i + 4] if x.page == r.page and x.src == r.src]
            if not (head and any(_looks_fee(x, head) for x in nxt)):
                head = None
            last_fee, in_terms, pending = None, False, None
            continue
        if head and not in_terms and len(r.cells) == 1 and not [x for x in money(t) if x[0]] and _AFTER_TABLE.match(t) and not any(_looks_fee(x, head) for x in rows[i + 1:i + 3] if x.src == r.src and x.page == r.page):
            head, last_fee, pending = None, None, None                       # 1D24: "Validity : 60 days …", "Subject to SST 6%." close under it are no fee of the table
        # 1D07: a gap after the last fee and only words from here on: the table is over ("Payment term : 30 days" gave the fee above it days)
        if head and last_row is not None and not in_terms and len(r.cells) == 1 and not money(t) and (r.page != last_row.page or r.y - max(last_row.y, last_row.y1) >= 18) \
                and not any(_looks_fee(x, head) for x in rows[i:i + 9] if x.src == r.src and x.page == r.page):
            head, last_fee, pending = None, None, None
        # one long line of words under a table ("Storage at destination after free time: RM 3.00 per W/M per day") is text
        prose_row = len(r.cells) == 1 and (len(t) > 40 and bool(money(t) or PCT.search(t) or cond_of(t, False)) or _own_price(t))
        if prose_row and head and not in_terms and not [x for x in money(t) if x[0]] and i + 1 < len(rows) and rows[i + 1].page == r.page and 0 < rows[i + 1].y - r.y < 16 \
                and not TOTAL_RX.search(rows[i + 1].text):
            f2 = _row_fee(rows[i + 1], head, section)
            if f2 and not f2['description'] and (f2['_no'] is not None or f2['rate'] is not None or f2['cond'] or f2['amount'] is not None):
                pending = _fee(t)
                last_row = r
                continue
        if head and not in_terms and not prose_row:
            near = bool(last_row and r.page == last_row.page and 0 <= r.y - max(last_row.y, last_row.y1) < 16)
            # a minimum on its own line under a fee ("Min | 80.00/BL", "MIN MYR 150.00/shipment")
            mn = re.match(r'^\W*min(?:imum)?\b', t, _F)
            if mn and last_fee and near and money(t):
                last_fee['min'] = abs(money(t)[0][1])
                last_row = r
                continue
            f = _row_fee(r, head, section)
            only_desc = f is not None and f['_no'] is None and f['rate'] is None and f['amount'] is None and not f['cond'] and not f.get('_eq') \
                and all(_col_of(c, head['cols']) in ('desc', 'no', 'x') for c in r.cells)
            same = bool(f and f.get('_eq')) and len(f['_eq']) > 1 and max(f['_eq'].values()) - min(f['_eq'].values()) < 0.005
            each = f['unit'] or _unit_under_sizes(f['description'], mode) if same else ''
            if f and f.get('_eq') and f['rate'] is None and same and not ('LCL' in f['_eq'] and each == 'CONT'):
                # the same price under every size ("Delivery order fee | 150.00 | 150.00"): one fee — per B/L, set or shipment when
                # its name says so, else per container
                g = dict(f, rate=list(f['_eq'].values())[0], unit=each, _eq=None, includes=list(f['includes']))
                fees.append(_finish(g, section, sec_cond, sec_cur, mode, sec_label))
                last_fee, last_row, pending = fees[-1], r, None
                continue
            if f and f.get('_eq') and f['rate'] is None:
                # one fee for each container size ("Ocean freight (40HC)"): the size shipped is charged, the others are
                # alternatives
                for lab, v in f['_eq'].items():
                    own = (f.get('_equ') or {}).get(lab) or f['unit']
                    if lab == 'LCL' and own in ('', 'CONT'):          # 1D22: by the CBM, a paper fee (B/L, customs) once; 1D24: "per container" is said of the other columns,
                        u = _unit_from_desc(f['description'], 'LCL')  # and what costs as much as a whole container's is no price of one CBM ("Seal fee | 50 | 50 | 50")
                        own = u if u in ('BL', 'SET') else 'SET' if same else head.get('lcl') or 'W/M'
                    g = dict(f, description=f"{f['description']} ({lab})", rate=v, unit=own or 'CONT', _eq=None, includes=list(f['includes']))
                    g['_eqlab'] = lab
                    fees.append(_finish(g, section, sec_cond, sec_cur, mode, sec_label))
                last_fee, last_row, pending = fees[-1], r, None
                continue
            more = _next_size(last_fee, f, r) if f and last_fee is not None and last_row is not None and r.page == last_row.page and 0 < r.y - max(last_row.y, last_row.y1) < 30 and not f.get('_eq') else None
            if more:                                               # 1D24: "Sea freight | 20'GP | 385" over "(nothing) | 40'HC | 808": the same fee for the next size
                fees.append(_finish(more, section, sec_cond, sec_cur, mode, sec_label))
                last_fee, last_row, pending = fees[-1], r, None
                continue
            if f and r.ocr and not only_desc and _priceless(f, r, head):
                f['cond'], f['_garbled'], f['note'] = 'tba', True, ''          # 1D03: its price could not be read: the fee stays, and is said
            if f and not only_desc and (f['rate'] is not None or f['amount'] is not None or f['cond'] or cond_of(f['note'] + ' ' + f['description'], False)):
                if pending and (f['_no'] is None or not f['description'] or pending.get('_below')):
                    top_line = top_line or bool(pending.get('_below'))
                    # its description on the line(s) above ("Transportation to:" / "EXAMPLE CO …" / "… | 2,500.00 per trip")
                    f['description'] = (pending['description'] + ' ' + f['description']).strip()
                    f['_no'] = f['_no'] if f['_no'] is not None else pending['_no']
                    f['_opt'] = f['_opt'] or pending['_opt']
                pending = None
                # 1C93: a scan's smudge or table corner read as a row ("'1 | 9 | 9", "i | 0.3%"): no name, no fee
                if not f['description'] or r.ocr and not re.search(r'[A-Za-z]{2}|\b(?:20|40|45)\s*\'|\b[OABD]\s?/\s?[FLO]\b', f['description']):      # (1D24: "O/F" is one)
                    last_row = r
                    continue
                # 1C93: "Include local charges at POL such as … | 1,234.56" under a fee says what that fee includes
                f = _all_in(f, r, rows, i)                       # 1D41
                if last_fee is not None and re.match(r'\W*(?:incl(?:udes?|uding|usive|\.)|termasuk)\b', f['description'], _F):
                    last_fee['note'] = ((last_fee['note'] + '; ') if last_fee['note'] else '') + f['description'][:120]
                    last_row = r
                    continue
                fees.append(_finish(f, section, sec_cond, sec_cur, mode, sec_label))
                last_fee, last_row = fees[-1], r
                continue
            if f and f['_no'] is not None and f['rate'] is None and f['amount'] is None and not f['cond'] and i + 1 < len(rows) \
                    and rows[i + 1].page == r.page and 0 < rows[i + 1].y - r.y < 16:
                # "3 | Customs clearance for" … "  the import permit | 250.00" — its price on the next line
                pending = f
                last_row = r
                continue
            remark = bool(re.match(r'^\W*(?:above|all\s+(?:the\s+)?(?:above|rates?|prices?|charges)|the\s+above|subject\s+to|note|nota|remarks?|\*)', t, _F))
            if only_desc and not remark and i + 1 < len(rows) and rows[i + 1].page == r.page and 0 < rows[i + 1].y - r.y < 16 and not pending \
                    and not TOTAL_RX.search(rows[i + 1].text) and not re.match(r'^\W*(?:sst|gst|service\s+tax|sales\s+tax)\b', rows[i + 1].text, _F):
                f2 = _row_fee(rows[i + 1], head, section)
                # 1D07: the number and the price stand at the last line of a cell of two or three: the line belongs to the row below when it
                # stands nearer to it than to the row above
                below = f2 is not None and f2['_no'] is not None and f2['rate'] is not None and last_row is not None and last_row.page == r.page \
                    and not (re.match(r'[a-z(]', t) and re.match(r'[A-Z]', f2['description'])) and rows[i + 1].y - r.y1 < r.y - max(last_row.y, last_row.y1) - .6
                if f2 and (not f2['description'] or below) and (f2['_no'] is not None or f2['rate'] is not None or f2['cond']):
                    pending = _fee(t)
                    pending['_below'] = below
                    last_row = r
                    continue
            if only_desc:
                exm = EXCL_RX.search(t) or re.search(r'^(?P<what>[^.:]{3,80}?)\s+(?:is\s+|are\s+)?(?:excluded|not\s+included)\b', t, _F)
                if (pending or t.rstrip().endswith(':')) and not remark:
                    pending = pending or _fee('')
                    pending['description'] = (pending['description'] + ' ' + t).strip()
                elif remark and re.search(r'\b(?:sst|gst|tax|cukai)\b', t, _F):
                    terms.append(t)
                elif exm and not money(t):
                    excludes += _names(exm.group('what'))
                    terms.append(t)
                elif re.match(r'^\W*(?:\*|note\b|nota\b|remark)', t, _F) or re.search(r'\bvalid', t, _F):
                    terms.append(t)          # a note under the table, not a word of the fee above
                elif last_fee and near:
                    _continue(last_fee, r, head)
                last_row = r
                continue
            pending = None
            if f and f['_no'] is None and not f['_opt'] and last_fee and near:
                # the rest of the row above, wrapped ("(1 x 40'HC)" … "container" … "customs clearance at destination …")
                _continue(last_fee, r, head)
                last_row = r
                continue
            if f is None and last_fee and near and not money(t):
                _continue(last_fee, r, head)
                last_row = r
                continue
        # a fee across a few cells without a header ("1. | Ocean Freight | : MYR 370.00 per cbm"; an e-mail's tab columns)
        cf = _cells_fee(r, mode) if len(r.cells) >= 2 and not in_terms else None
        if cf:
            if cf.get('_sub') and parent:
                cf['description'] = f"{parent} - {cf['description']}"
                cf['_parent'] = parent
            elif not cf.get('_sub'):
                parent = ''
            fees.append(_finish(cf, section, sec_cond, sec_cur, mode, sec_label))
            last_fee, last_row = None, r
            continue
        lab = re.match(r'^\W*(?:\d{1,2}[.)]\s*)?([A-Z][^:]{2,60}?)\s*:?\s*$', t)
        if lab and not any(x[0] for x in money(t)) and len(r.cells) <= 2 and not head and re.match(r'^\W*\d{1,2}[.)]', t):
            parent = lab.group(1).strip()        # "4. Delivery Charges" — the options under it are named with it
        # fees written as text, and charges in the notes / terms — sentence by sentence
        sents = [x for x in re.split(r'(?<=[.!?])\s+(?=[A-Z•\d])', t) if x.strip()] if len(r.cells) <= 2 else [t]
        got = False
        for sent in sents:
            lbl = re.match(r'^\W*(?:remarks?|notes?|nota|catatan|important|attention|p\.\s*s\.?)\s*[:\-]\s*', sent, _F)
            if lbl:
                sent = sent[lbl.end():]
                sent = sent[:1].upper() + sent[1:]
            lab2 = re.match(r'^\W*(?:\d{1,2}[.)]\s*)?([A-Za-z(][\w /&().\'+-]{2,60}?)\s*[:=]\s*' + NUM + r'\s*(?:nett?)?\W*$', sent, _F) if not in_terms and len(r.cells) == 1 else None
            pf = _prose_fee(sent, mode, bare=bool(lab2 and QP._is_service(lab2.group(1))))
            if pf:
                from_terms = in_terms or bool(lbl) or (bool(fees) and not head and (C_AFTER.search(sent) is not None or TIMED.search(pf['description']) is not None))
                # a charge in the terms is charged only if it happens — unless every shipment pays it (then it counts)
                mand = bool(pf['rate']) and MANDATORY.search(sent) is not None and not C_IF.search(sent)
                pf = _finish(pf, '' if from_terms else section, 'if' if from_terms and pf['rate'] and not mand else sec_cond, sec_cur, mode, sec_label)
                if from_terms and pf['rate'] and pf['cond'] == '' and not mand:
                    pf['cond'] = 'if'
                pf['fromTerms'] = bool(from_terms and (pf['cond'] in ('if', 'cost', 'tba') or mand))
                fees.append(pf)
                got = True
                continue
            inc = re.search(r'\b(?:our\s+)?(?:rates?|prices?|charges?|quotation|harga|kadar)\s+(?:above\s+)?(?:is\s+|are\s+)?(?:include|includes|including|inclusive\s+of|termasuk)\s+(?P<what>[^.;]+)', sent, _F)
            names = _names(inc.group('what')) if inc else _included_names(sent)
            if names:
                for n in names:
                    fees.append(_finish(_fee(n, cond='incl'), '', '', sec_cur, mode))
                got = True
                continue
            ex = EXCL_RX.search(sent)
            if ex and not money(sent) and not PCT.search(sent) and not TOTAL_RX.search(sent):
                excludes += _excluded_names(sent)
        if got:
            last_fee = None
        if (in_terms or (fees and not head) or got) and not _POLITE.match(t) and not (signed and not got and not re.search(r'\b(?:valid|payment|exclu|not\s+includ|subject\s+to|terms|conditions?|note|remarks?|sst|free)', t, _F)) and not _DISCLAIMER.search(t):
            terms.append(t)
        last_row = r
    if len(fees) > 1 and not blocks:                         # 1D07: "SST 6% | 1 | LOT | 2,760.00" as a row of the table is the tax, not a fee
        for f in list(fees):
            m = re.fullmatch(r'\W*(?:sst|gst|(?:service|sales)\s+tax)\s*\(?\s*@?\s*(\d{1,2})\s*%?\s*\)?\W*', f['description'] or '', _F)
            rest = sum((x['rate'] or 0) * (x['qty'] or 1) for x in fees if x is not f and x['unit'] != '%')
            if m and f['rate'] and f['unit'] != '%' and abs(f['rate'] - rest * float(m.group(1)) / 100) < max(1, rest * .002):
                fees.remove(f)
                totals.append('SST %s%% RM %.2f' % (m.group(1), f['rate']))
                meta['sstPercent'] = meta.get('sstPercent') or float(m.group(1))
    for r in rows:                                           # 1D41: "any toll gate fee incurred … will be charged back to shipper as per receipt"
        m = _BACK.search(r.text) if r.src not in unpriced else None
        n = re.sub(r'\s+', ' ', re.sub(r'["\u201c\u201d\u2018\u2019]', '', m.group('n'))).strip(' /') if m else ''
        n = n[:1].upper() + n[1:80]
        first = lambda x: ' '.join(re.findall(r'[a-z]+', str(x or '').lower())[:2])      # noqa: E731
        if n and not any(first(f['description']) == first(n) for f in fees):
            fees.append(_finish(_fee(n, cond='cost', note='charged back as per receipt'), '', '', sec_cur, mode))
            fees[-1]['fromTerms'] = True
    for (a_, label), z_ in zip(sizes_, [x[0] for x in sizes_[1:]] + [len(fees)]):
        for f in fees[a_:z_]:
            if f['rate'] and not f.get('fromTerms') and not re.search(r"\blcl\b|\b(?:20|40|45)\s*(?:'|ft|gp|hc|hq|dc|ot|fr|rf)", f['description'], _F):
                f['description'] = f['description'].rstrip(' :') + ' (' + label + ')'
    chosen = _option_blocks(fees, totals, blocks)
    lump = _prose_end(fees, totals, prose, mode, sec_cur)
    if not chosen:
        _options(fees, totals)
    _option_totals(fees, totals)
    _named_total(fees, totals)
    shipped = meta.pop('_eq', '') or ''
    _sizes(fees, shipped)
    if shipped and mode == 'FCL' and not (meta.get('cargo') or {}).get('pkgs') and not any(f.get('_eqlab') for f in fees):
        meta['cargo'] = {**(meta.get('cargo') or {}), 'text': f"{meta.get('_eqn') or 1} x {shipped.replace(chr(39), 'ft')}"}          # 1D22: what it is for, when no fee says it
    if re.search(r'whichever\s+(?:is\s+)?(?:higher|greater|more)|\bper\s+w\s*/\s*m\b|\bw\s*/\s*m\s+basis|revenue\s+ton|freight\s+ton', '\n'.join(r.text for r in rows), _F):
        import quote_kinds
        for f in fees:            # an LCL quotation charged by W/M: its rates "per CBM" are per W/M
            if f['unit'] in ('CBM', 'TON') and quote_kinds.kind({'type': f['description'], 'section': f['section'], 'uom': f['unit']}) in ('freight', 'port'):
                f['unit'] = 'W/M'
    if (meta.get('mode') or '') in ('', 'Land'):
        # 1D24: "O/F | W/M | 130.00" beside "Trucking to site": the freight of a sea shipment says what it is, not the lorry that brings it
        import quote_kinds
        main = [f for f in fees if f['rate'] and f['unit'] != '%' and quote_kinds.kind({'type': f['description'], 'section': f['section'], 'uom': f['unit']}) == 'freight' and not re.search(r'\b(?:road|land|inland|rail|air)\s*freight|\blorr|\btruck|\btrailer', f['description'], _F)]
        if main and re.search(r'\b(?:ocean|sea\s*freight|sea|o\s*/\s*f|vessel|baf|bunker|lss|b\s*/\s*l|bill\s+of\s+lading|thc|cfs|port|lcl|fcl)\b', ' '.join(f['description'] + ' ' + f['section'] + (' b/l' if f['unit'] == 'BL' else '') for f in fees), _F):
            was, now = meta.get('mode') or '', 'LCL' if all(f['unit'] in ('CBM', 'W/M') for f in main) else 'FCL' if any(f['unit'] == 'CONT' or f.get('_eqlab') for f in main) else ''
            if now:
                meta['mode'] = mode = now
                if was == 'Land' and meta.get('direction') == 'Domestic':
                    import route_side
                    meta['direction'] = route_side.trade(meta)
    # 1D03: "CFS charges | per CBM | 741.00" with only the total printed, for 12.35 CBM: RM 60.00 per CBM (it was kept as 741.00 per CBM)
    cg = meta.get('cargo') or {}
    for f in fees:
        many = cg.get('cbm') if f['unit'] in ('CBM', 'W/M') else cg.get('kg') if f['unit'] == 'KG' else (cg.get('kg') or 0) / 1000 if f['unit'] == 'TON' else None
        if f.get('_whole') and f.get('amount') and many and many > 0 and abs(many - 1) > .001:
            one = f['amount'] / many
            if abs(one * 100 - round(one * 100)) < .011 * max(1.0, 100 / many) and round(one, 2) > 0 and abs(round(one, 2) * many - f['amount']) <= .011:
                f['rate'], f['_whole'] = round(one, 2), False
    n_box = meta.pop('_eqn', 0) or 0
    if n_box > 1:
        for f in fees:        # "2 x 40HC": a fee per container is for two (unless its own quantity is written)
            if f['unit'] == 'CONT' and not f['qty'] and not f['alt'] and not f['cond'] and not f.get('_whole'):
                f['qty'] = float(n_box)
    if any(f.get('_amount_taxed') for f in fees):
        for f in fees:               # the other lines' amounts have no tax in them
            if f.get('_untaxed'):
                f['sst'] = False
    if not meta.get('sstPercent') and any(f.get('_sstpct') for f in fees):
        meta['sstPercent'] = max(f.get('_sstpct') or 0 for f in fees)      # "SST 8%" in the SST column
    _sst_lines(fees, meta, '\n'.join(r.text for r in rows))
    q = _totals(totals)
    import quote_rows
    quote_rows.settle(fees, q)
    quote_rows.tidy(fees, unit_in, box_unit)
    if mode == 'FCL' and shipped:
        quote_rows.per_box(fees, n_box or 1)
    if mode == 'FCL' and n_box > 1:
        quote_rows.haul_trips(fees, n_box, q, meta.get('sstPercent'))
    if not [f for f in fees if f['rate'] and not f['cond']] and (q.get('before') or q.get('total')):
        # one price for the whole job ("Total lump sum: RM 12,000.00") — kept as one fee, as quoted
        fees.append(_finish(_fee('Lump sum, as quoted', rate=q.get('before') or (q['total'] - (q.get('sst') or 0)), unit='LOT',
                                 sst=bool(q.get('sst'))), '', '', sec_cur, mode))
        lump = True
        if prose['covers']:
            fees[-1]['includes'] = prose['covers'][:12]
    if any(r.ocr for r in rows):
        # "DEC 48": what was read of a stamp ("RECEIVED 18 DEC 2026") is no fee
        fees = [f for f in fees if not re.fullmatch(r'\W*(?:jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec|received|approved|checked|verified|by|date|paid|copy|original)\W*', f['description'] or '', _F)]
        for f in fees:                                                       # a speck before a scanned price is no minus ("-155.00" for a waiting time)
            if f['rate'] is not None and f['rate'] < 0 and not _DEDUCTS.search(' '.join((f['description'] or '', f['note'] or '', f['section'] or ''))):
                f['rate'], f['amount'] = -f['rate'], abs(f['amount']) if f.get('amount') else f.get('amount')
    lines, by_amount_ = [], {} if fx else _fx_by_amount(fees)
    for f in fees:
        if f['currency'] and f['currency'] != 'MYR' and (fx or not f['exRate'] and by_amount_.get(f['currency'])):
            f['exRate'] = fx or by_amount_[f['currency']]
        lines.append({'section': f['section'], 'description': f['description'], 'rate': f['rate'], 'unit': f['unit'] or 'SHPT',
                      'qty': f['qty'], 'min': f['min'], 'currency': f['currency'] or 'MYR', 'exRate': f['exRate'], 'sst': bool(f['sst']),
                      'cond': f['cond'], 'alt': f['alt'], 'includes': f['includes'], 'pctOf': f['pctOf'], 'fromTerms': f['fromTerms'],
                      'note': f['note'], 'amount': f['amount'], **({'kind': f['_kind']} if f.get('_kind') else {}), **({'_garbled': True} if f.get('_garbled') and f['rate'] is None else {})})
    out = dict(meta)
    if lump:
        out['lump'] = True
    if any(f.get('_prose') for f in fees):
        out['prose'] = True
    import quote_rows
    out.update({'lines': quote_rows.twice(lines, _dedupe(lines), q), 'quotedTotal': q, 'excludes': excludes[:20], 'terms': '\n'.join(terms)[:3000]})
    return out


def _cells_like(r):
    """Two cells that are a fee and its price ("Ocean freight | RM 370.00 per cbm") — not a sentence broken by a wide gap."""
    return len(r.cells) == 2 and not re.search(r'[a-z]\s+(?:is|are|at|we|our|will)\s*$', r.cells[0]['t'], _F)


UNIT_OF = {'each': 'UNIT', 'night': 'DAY', 'nights': 'DAY', 'week': 'UNIT', 'weeks': 'UNIT', 'month': 'UNIT', 'months': 'UNIT', 'lump sum': 'LOT', '%': '%', 'way': 'TRIP', 'ways': 'TRIP',
           'load': 'TRIP', 'loads': 'TRIP', 'lori': 'TRIP', 'crane': 'UNIT', 'visit': 'UNIT', 'visits': 'UNIT', 'time': 'UNIT', 'times': 'UNIT', 'man': 'UNIT', 'men': 'UNIT', 'pax': 'UNIT'}


def _prose_unit(u):
    u = str(u or '').strip().lower()
    if re.search(r'trailer|lorr|truck|low\s*-?\s*(?:bed|loader)|flat|loader|prime\s+mover|voyage|drop', u):
        return 'TRIP' if 'drop' not in u else 'UNIT'
    if re.fullmatch(r'pax|person|man|men|orang', u):
        return 'UNIT'
    return UNIT_OF.get(u) or ('BL' if re.search(r'b\s*/?\s*l\b', u) else '') or unit_in('per ' + u) if u else ''


_BOTH_TOTALS = re.compile(r'^\W*(?:(?:grand|sub|net)[\s-]*)?(?:total|jumlah)\b(?:\s*\([^)]*\))?\W*(?:' + CUR + r')\s*' + NUM + r'\s*(?:[+&,/]|and|dan)\s*(?:' + CUR + r')\s*' + NUM + r'\W*$', _F)


def _prose_row(t, P, section, sec_cond, sec_cur, mode, sec_label):
    """The fees of a row of sentences; None when it is not one (a heading, "Name: RM 1.00", a total) — read as before.
    P keeps what the sentences say between them: what the price covers, what it leaves out, the words before."""
    t = _said_plainly(t)
    sents = QP.sentences(t)
    if not sents:
        return None
    if re.match(r'^\W*(?:(?:remarks?|notes?|nota|catatan|important|attention)\s*[:\-]|(?:sst|gst|service\s+tax)\b)', t, _F) or any(re.search(r'=', x) and re.search(r'\b(?:sst|gst|tax)\b', x, _F) for x in sents):
        return None             # a note, the SST, or a sum with its tax ("… + SST 6% = MYR 924.32"): read as before
    if _BOTH_TOTALS.match(t):
        return None             # 1D52: "Total : USD 960 + RM 1,550"
    words = len(re.findall(r'[A-Za-z]{2,}', t))
    if P.get('list') and not QP.priced(t) and re.match(r'^\W*(?:[-–•*▪●]|\(?(?:\d{1,2}|[a-z])[.)])\s*\S', t):
        whole_ = re.sub(r'^\W*(?:\(?(?:\d{1,2}|[a-z])[.)]\s*)?', '', t).strip(' .;')
        names = [whole_[:1].upper() + whole_[1:]] if len(whole_) <= 60 else QP._list(whole_)
        if names:
            key = 'excludes' if P['list'] == 'ex' else 'covers'
            P[key] += [n for n in names if n not in P[key]]
            return []
    P['list'] = ''
    if t.rstrip().endswith(':') and not QP.priced(t) and len(t) <= 140:
        if re.search(r'\b(?:not\s+includ\w+|exclud\w+|exclusions?|exclusive|(?:tidak|belum)\s+termasuk)\b', t, _F):
            P['list'] = 'ex'
            return []
        if re.search(r'\b(?:includ\w+|inclusive|covers?|covering|consists?\s+of|scope(?:\s+of\s+works?)?|inclusions?|termasuk|skop(?:\s+kerja)?)\b', t, _F):
            P['list'] = 'in'
            return []
    if not QP.sentence_like(t) and not (len(sents) > 1 and len(QP._amounts(t)) == 1 and QP.priced(sents[-1]) and re.match(r'^\W*(?:thank|good|further|noted|well|as\s|with|refer|for\s|please|kindly|dear|hi\b)', sents[0], _F) and QP._is_service(sents[-1])):
        # no price in it: "The price is inclusive of toll and fuel. Loading and unloading are by others."
        if words < 3 or money(t) or PCT.search(t):
            return None
        hit = False
        for x in sents:
            out_, cov = QP.leaves_out(x), QP.covers(x)
            both = out_ and cov and re.search(r'\b(?:but|however|except|while|tapi|kecuali)\b', x, _F)
            if both:                                 # "Toll is included in the price, but DGC is not."
                P['excludes'] += [n for n in out_ if n not in P['excludes']]
                P['covers'] += [n for n in cov if n not in out_ and n.lower() not in [y.lower() for y in P['covers']]]
                hit = True
            elif out_ and not C_INCL.search(re.sub(r'\bnot\s+(?:be\s+)?inclu\w+', '', x)):
                P['excludes'] += [n for n in out_ if n not in P['excludes']]
                hit = True
            elif cov and not out_ and len(x) < 400:
                P['covers'] += [n for n in cov if n.lower() not in [y.lower() for y in P['covers']]]
                P.setdefault('covtext', []).append(x)
                hit = True
        if hit and len(sents) == 1:
            P['terms'].append(t)
            return []
        return None if not hit else _unpriced_fees([x for x in sents if not QP.leaves_out(x) and not QP.covers(x)], mode, sec_cur)
    if SKIP_RX.search(t) and len(sents) == 1 and not QP._is_service(t):
        return None
    if re.search(r'exchange\s+rate|\broe\b|(?:usd|sgd|eur)\s*1(?:\.0+)?\s*=', t, _F) and len(QP._amounts(t)) <= 2:
        return None
    out, any_fee, before, scope = [], False, P.get('before') or '', []
    P['row'] = P.get('row', 0) + 1
    for x in sents:
        # "customs USD 350 per entry, duty and VAT at cost" / "Escort police at cost + 10% admin": the fee without a price by itself
        cz = re.search(r'(?:^|[,;]\s*(?:and\s+)?|\s+and\s+)(?P<n>[A-Za-z][A-Za-z /&]{2,40}?\s+(?:(?:is|are|will\s+be|to\s+be)\s+)?(?:(?:charged|billed)\s+)?(?:at\s+(?:cost|actual)|as\s+per\s+(?:actual|receipts?|tariff|liner)))\b[^,;]*$', x, _F)
        if cz and QP.priced(x) and QP._is_service(cz.group('n')) and not re.search(r'\b(?:rm|usd|myr)\s*\d', x[cz.start():], _F):
            got_ = _unpriced_fees([cz.group('n')], mode, sec_cur)
            if got_:
                out += got_
                x = x[:cz.start()].rstrip(' ,;')
                if not QP.priced(x):
                    continue
        fz = re.match(r'^\W*(?P<n>[A-Za-z][A-Za-z /&]{2,30}?\s+(?:is\s+|are\s+)?(?:foc|free\s+of\s+charge|waived))\b[^,;]*[,;]\s*(?=\S)', x, _F)
        if fz and QP._is_service(fz.group('n')):                      # "Sea freight FOC (absorbed by us), you only pay local charges RM 1,460"
            got_ = _unpriced_fees([re.sub(r'\s+(?:is\s+|are\s+)?(foc|free\s+of\s+charge|waived)$', r': \1', fz.group('n'), flags=_F)], mode, sec_cur)
            if got_:
                out += got_
                x = x[fz.end():]
        fs = QP.fees_of(x, bare=True)
        real = [f for f in fs if not f.get('role')]
        P.setdefault('old', []).extend(f['v'] for f in fs if f.get('role') == 'old')
        for f in fs:
            if f.get('role') == 'min' and out and out[-1].get('rate') and not out[-1].get('min'):
                out[-1]['min'] = f['v']             # "RM 0.42/kg. Minimum charge RM 90 per consignment."
        if not real and QP._amounts(x) and not [f for f in fs if f.get('role') == 'tax'] and not QP.leaves_out(x) and not TOTAL_RX.search(x):
            any_fee = True                          # a figure that is no fee: a payment term, a limit of liability, an old price
            continue
        if not real:
            tx = [f for f in fs if f.get('role') == 'tax']
            o_, cov = QP.leaves_out(x), QP.covers(x)
            if o_:
                scope.append(('ex', o_))
                cov = [n for n in cov if n not in o_] if re.search(r'\b(?:but|however|except|while|tapi|kecuali)\b', x, _F) else []
            if cov:
                scope.append(('in', cov, x))
            elif o_:
                pass
            elif tx:
                P.setdefault('tot', []).append(x)        # "SST 8% is RM 420.00."
            else:
                out += _unpriced_fees([x], mode, sec_cur)
            if not QP.priced(x):
                before = x
            continue
        o_ = QP.leaves_out(x)
        if o_:
            scope.append(('ex', o_))
        for f in real:
            # the total of a list ("Total: RM 1,950.00") is read with the totals; a total that names no fee of its own
            if f['total'] and re.match(r'\W*(?:with|if|using|by|kalau|dengan)\s', f['lead'], _F) and (out or P.get('fees')):
                f['total'], f['alt'], f['anon'] = False, True, False
                f['name'] = re.sub(r'\s*\b(?:the\s+)?(?:grand\s+)?total\b.*$', '', f['lead'].strip(), flags=_F).strip(' ,') or f['name']        # "With 50T crane the total becomes RM 9,400"
            if f['total'] and not f['lump'] and not f['incl'] and not re.search(r'\b(?:cost|price|charges?|amount|harga|kos)\b.*\b(?:for|of|to|untuk|bagi)\b', f['lead'] + ' ' + f['tail'][:60], _F) \
                    and len(real) == 1 and (f['anon'] or not QP._is_service(re.sub(r'\b(?:grand|sub|total|jumlah)\b', '', f['name'], flags=_F))):
                if len(sents) == 1:
                    return None
                bef = re.search(r'\b(?:before|excl\w*(?:\s+of)?|exclusive\s+of|without|w/o)\s*(?:\d+\s*%\s*)?(?:sst|tax|gst)\b|\+\s*(?:\d+\s*%\s*)?(?:sst|tax)', x, _F)
                P.setdefault('tot', []).append('Total before SST: RM %.2f' % f['v'] if bef else x if TOTAL_RX.search(x) else 'Total: ' + x)
                continue
            any_fee = True
            said_ = (out + (P.get('fees') or []))[-1:]
            if said_ and not f['unit'] and said_[0].get('rate') and re.search(r'\b(?:roughly|approx\w*|about|around|therefore|so|i\.e|equals?|estimated|total)\b', f['lead'], _F) \
                    and any(abs(float(n_.replace(',', '')) * said_[0]['rate'] - f['v']) < .011 for n_ in re.findall(NUM, f['lead']) if float(n_.replace(',', '')) > 1):
                continue                             # "… around 210 km so it is roughly RM 798": the rate said before, worked out
            if f.get('calc') and f['amount'] and not QP._is_service(f['name'].split(' weight')[0]) and any(o.get('rate') == f['v'] for o in out + (P.get('fees') or [])):
                continue                             # "Your shipment weight 1,250 kg x RM 0.95 = RM 1,187.50": the rate said before
            if f.get('calc') and any(o.get('rate') == f['v'] and o.get('unit') == (_prose_unit(f['unit']) or o.get('unit')) for o in out + (P.get('fees') or [])):
                continue
            g = _fee(f['name'], rate=f['v'], currency=f['cur'], unit=_prose_unit(f['unit']), qty=f['qty'], min=f['min'], cond=f['cond'],
                     amount=f['amount'], includes=list(f['incl']), note=_prose_note(f), alt=f['alt'], _opt=f['opt'])
            if g['alt'] and not g['cond'] and not (out or P.get('fees')):
                g['alt'] = False                                 # the only lorry so far is the one
            g.update(_prose=True, _anon=f['anon'], _lump=f['lump'], _total=f['total'], _before=before, _said=x, _one=len(real) == 1, _u=f['unit'], _size=f.get('size'), _box=f.get('box'), _row=P['row'], _twin=f.get('twin'))
            if f.get('minof') and g['unit'] in ('CBM', 'W/M', 'TON', 'KG') and unit_in('per ' + f['minof']) == 'KG' and g['unit'] == 'TON':
                g['min'] = round(g['min'] / 1000, 2)
            out.append(g)
        before = x if len(x) <= 200 else ''
    if not any_fee and not out:
        if P.get('tot') and P['tot'][-1] in sents and len(sents) > 1:
            pass
        elif not scope:
            return None
    for z in scope:
        if z[0] == 'ex':
            P['excludes'] += [n for n in z[1] if n not in P['excludes']]
        else:
            P['covers'] += [n for n in z[1] if n.lower() not in [y.lower() for y in P['covers']]]
            P.setdefault('covtext', []).append(z[2])
    P['before'] = before
    done = []
    for g in out:
        if not g.get('_prose'):
            done.append(g)
            continue
        keep = {k: g[k] for k in g if k.startswith('_')}
        cond, incl, alt, f_qty = g['cond'], g['includes'], g['alt'], g['qty']
        if g['_anon'] and not g['description']:
            g['description'] = 'Price'
        g = _finish(g, section, sec_cond, sec_cur, mode, sec_label)
        if keep['_u'] and _prose_unit(keep['_u']) == 'TRIP':
            g['unit'] = 'TRIP'                       # "2 x 40ft trailer …, RM 1,750/trailer"
        g.update({k: v for k, v in keep.items() if k not in ('_no', '_sec_label')})
        g['alt'] = alt
        if not f_qty and g['qty'] and not keep['_u']:
            g['qty'] = None                          # "Labour (5 men x 2 days) RM 1,800": the price is for all of it
        if incl:
            g['includes'] = incl[:12]
        g['description'] = g['description'][:1].upper() + g['description'][1:]
        if g['cond'] == 'if' and (TIMED.search(g['description']) or C_AFTER.search(g['_said'])):
            g['fromTerms'] = True                    # charged only if it happens: said with the terms
        if not cond and g['cond'] == 'if' and sec_cond != 'if' and not QP._IF.search(g['description'] + ' ' + g['_said']):
            g['cond'] = ''
        done.append(g)
    return done


def _prose_note(f):
    t = re.sub(r'\s+', ' ', (f['note'] + '; ' if f['note'] else '') + (f['tail'] or '')).strip(' ,.;-–')
    if f.get('from_after') or QP.covers(t):
        t = f['note']
    return re.sub(r'^(?:and|or|plus|with|,)\s+', '', t, flags=_F).strip(' ,.;')[:160]


def _unpriced_fees(sents, mode, sec_cur):
    """Fees said without a price: "Handling fee is waived", "Customs duty as per actual receipt"."""
    out = []
    for x in sents:
        m = re.match(r"^\W*for\s+(?:the\s+)?(?P<n>[^,.:;\d]{3,50}?),?\s+(?:we|it|this|these|they)\s+(?:will|shall|would)\s+(?P<w>.*\b(?:as\s+per|at)\b.*)$", x, _F)
        if m and C_COST.search(m.group('w')):
            x = m.group('n') + ' ' + C_COST.search(m.group('w')).group(0)        # "For duty and SST we will bill you back as per customs receipt"
        pf = _prose_fee(re.sub(r'\s+=\s+', ': ', x), mode) if not QP.priced(x) else None
        if pf and pf['rate'] is None:
            out.append(_finish(pf, '', '', sec_cur, mode))
    return out


_ONE_SIZE = re.compile(r"\b\d{1,3}(?:\.\d)?\s*-?\s*(?:tons?|tonnes?|tan|t|ft|feet|footer|'\s*(?:gp|hc|hq|dc|fr|ot)?|gp|hc|hq|dc)(?![a-z])", _F)
_BOX_NAME = re.compile(r"^\W*(?:\d+\s*[x×]\s*)?(20|40|45)\s*'?\s*(?:ft|feet|footer)?\s*(gp|dc|dv|hc|hq|fr|ot|rf)?\b(?:\s*container)?\W*$", _F)


def _prose_end(fees, totals, P, mode, sec_cur):
    """What the sentences say together: the name of a price that has none of its own (from the words before it, or what the
    message is about), a break-down that adds up to the price, sizes of one lorry or container, what the price covers —
    and True when the quotation is one price for the whole job."""
    mine = [f for f in fees if f.get('_prose')]
    # "the line has implemented GRI of USD 200 … our freight will be USD 1,150 inclusive of the GRI": it is in that price
    for f in [x for x in mine if x['rate']]:
        if any(f['description'].lower() in [y.lower() for y in g['includes']] and (g['rate'] or 0) > f['rate'] and g['currency'] == f['currency'] for g in mine if g is not f):
            fees.remove(f)
            mine.remove(f)
    # "Original RM 13,500 / Discount RM 500 / Nett RM 13,000": the discount is in the price already
    for f in [x for x in fees if x['rate'] and x['rate'] < 0]:
        if any(abs(o + f['rate'] - (x['rate'] or 0)) < .011 for o in P.get('old') or [] for x in [y for y in fees if y is not f]):
            fees.remove(f)
            if f in mine:
                mine.remove(f)
    if not mine:
        totals += [x for x in P.get('tot') or [] if x not in totals]
        # one line with its price ("Rigging works for 1 lot   RM 32,000.00") and under it what that price covers
        one = [f for f in fees if f['rate'] and f['rate'] > 0 and f['unit'] != '%' and f['cond'] in ('', 'cost') and not f['alt']]
        if len(one) != 1 or not P['covers']:
            return False
        f = one[0]
        f['includes'] = (f['includes'] + [n for n in P['covers'] if n.lower() not in [y.lower() for y in f['includes']]])[:12]
        if len(P['covers']) < 2 or f['unit'] not in ('', 'SHPT', 'LOT') or (f['qty'] or 1) != 1:
            return False
        f['unit'] = 'LOT'
        if not re.search(r'lump\s*-?\s*sum|\ball[\s-]*in\b|\bpackage\b|\bpakej\b|turn\s*-?key', f['description'], _F):
            d = f['description']
            f['description'] = ('Lump sum — ' + (d[:1].lower() + d[1:] if re.match(r'[A-Z][a-z]', d) else d))[:200]
        return True
    worth = lambda f: f['amount'] or (f['rate'] or 0) * (f['qty'] or 1)
    live = lambda: [f for f in fees if f['rate'] and f['rate'] > 0 and f['unit'] != '%' and f['cond'] in ('', 'cost') and not f['alt']]
    # the price and its break-down
    for f in list(mine):
        rest = [x for x in live() if x is not f]
        if (f['_anon'] or f['_lump'] or f['_total'] or not f['unit'] or f['unit'] in ('SHPT', 'LOT') or not f['_u'] and re.search(r'\d\s*(?:nett?)?\s*\(', f['_said'])) and f in fees and len(rest) >= 2 and len({x['currency'] for x in rest + [f]}) == 1:
            if not (f['_anon'] or f['_lump'] or f['_total']) and all(x.get('_said') == f['_said'] for x in rest) and not re.search(r'[(:]|\b(?:break\s*-?down|consist|compris|made\s+up|being|includ|as\s+follows|i\.?e\b|iaitu)', f['_said'] if f['_said'].count(':') <= len(rest) else f['_said'].replace(':', ' '), _F):
                continue                  # "lashing RM 1,550, haulage RM 420 and customs RM 1,130": a list, though the first is the sum of the others
            s_ = sum(worth(x) for x in rest)
            if abs(s_ - worth(f)) <= max(0.05, worth(f) * 0.0005) or (f['_anon'] or f['_lump'] or f['_total']) and any(abs(s_ * k - worth(f)) <= max(0.05, worth(f) * 0.0005) for k in (1.06, 1.08, 1.1)):
                fees.remove(f)
                mine.remove(f)
                totals.append('Total: RM %.2f' % worth(f))
                break
    for f in list(mine):              # "The additional cost is RM 700 (truck standby 4 hours RM 280, return trip RM 420)"
        same_ = [x for x in mine if x is not f and x['_row'] == f['_row'] and x['rate'] and not x['alt'] and x['currency'] == f['currency']]
        if len(same_) >= 2 and not f['_u'] and re.search(r'\d\s*(?:nett?)?\s*[(:]', f['_said']) and f['_said'] == same_[0]['_said'] and abs(sum(worth(x) for x in same_) - worth(f)) <= .05 and worth(f) > max(worth(x) for x in same_):
            fees.remove(f)
            mine.remove(f)
            totals.append('Total: RM %.2f' % worth(f))
            for x in same_:
                x['cond'], x['fromTerms'] = '', False
            break
    rest = [x for x in live() if not x.get('_total')]
    for f in list(mine):              # "The total comes to RM 9,000" beside the fees it adds up
        if f['_total'] and not f['_lump'] and rest and f not in rest and not f['includes']:
            fees.remove(f)
            mine.remove(f)
            totals.append('Total: RM %.2f' % worth(f))
    totals += [x for x in P.get('tot') or [] if x not in totals]
    # sizes of the same lorry / container: one is used, the others are alternatives ("20 footer rate to Example Town is …
    # and 40 footer is …", "Lorry 3 tan … Lorry 5 tan …")
    prev = None
    for f in mine:
        m = _ONE_SIZE.findall(f['description'])
        key = set(re.findall(r'[a-z]{3,}', _ONE_SIZE.sub(' ', f['description']).lower())) - {'rate', 'price', 'lorry', 'lori', 'truck', 'the', 'for', 'container', 'footer', 'transport', 'trailer'}
        same = prev and len(m) == 1 and not (re.match(r'\W*\d+\s*[x×]\s', f['description']) and re.match(r'\W*\d+\s*[x×]\s', prev[2]['description'])) and prev[1] and prev[1] != m[0].lower().replace(' ', '') and prev[2]['_row'] == f['_row'] and (not key or not prev[0] or key == prev[0]) and prev[2]['unit'] == f['unit'] \
            and prev[2]['cond'] == f['cond'] and not f['_opt'] and not f['amount']
        if same:
            prev[2]['_size'] = f['_size'] = True
        elif prev and len(m) == 1 and not re.match(r'\W*\d+\s*[x×]\s', f['description']) and prev[1] and prev[1] != m[0].lower().replace(' ', '') and prev[2]['_row'] == f['_row'] and key and prev[0] and (key <= prev[0] or prev[0] <= key) and f['cond'] == prev[2]['cond'] and not f['amount']:
            prev[2]['_size'] = f['_size'] = True
        if not same or not prev:
            prev = (key, m[0].lower().replace(' ', '') if len(m) == 1 else '', f)
    order = []                            # "USD 3,150 per 40'HC and USD 1,850 per 20'GP … THC RM 550 & RM 380": the same sizes in the same order
    for k, f in enumerate(mine):
        if f.get('_box') and not order and k + 1 < len(mine) and mine[k + 1].get('_box') and mine[k + 1]['_box'] != f['_box']:
            order = [f['_box'], mine[k + 1]['_box']]
        if f.get('_twin') and k and not mine[k - 1].get('_box') and not f.get('_box') and mine[k - 1]['unit'] in ('', 'SHPT', 'CONT') and f['unit'] in ('', 'SHPT', 'CONT'):
            if order:
                mine[k - 1]['_box'], f['_box'] = order
            f['description'], f['_anon'] = mine[k - 1]['description'], False
            f['alt'] = f['alt'] or not order
    for f in mine:
        if f.get('_box'):                 # "USD 2,150/20GP and USD 3,480/40HC"
            f['description'] = (f['description'] if f['description'] not in ('', 'Price') else 'Freight') + f" ({f['_box']})"
            f['_anon'], f['_eqlab'], f['unit'] = False, f['_box'], 'CONT'
    group = [f for f in mine if f.get('_size') or _BOX_NAME.match(f['description'])]
    if len({_prose_unit(f['_u']) for f in group if f['_u']}) > 1:
        group = [f for f in group if _BOX_NAME.match(f['description'])]      # "RM 3,350/trip (1 x 40ft trailer)" and "RM 1,480/day (25T crane)": two things
    if len(group) > 1 and not any(f['alt'] or f['_opt'] for f in group):
        for f in group:
            m = _BOX_NAME.match(f['description'])
            f['_eqlab'] = (m.group(1) + (m.group(2) or 'GP').upper().replace('HQ', 'HC').replace('DC', 'GP').replace('DV', 'GP')) if m else 'z' + f['description'][:24]
            if m and f['unit'] in ('', 'SHPT', 'UNIT', 'TRIP') and not re.search(r'trip|way|lori|lorry', str(f['_u'] or ''), _F):      # 1D06: "20ft : RM 1,300 / trip"
                f['unit'] = 'CONT'
    # a price with no name of its own
    for f in mine:
        if re.fullmatch(r'\W*\d+\s+(?:packages?|pkgs?|pallets?|crates?|boxes|cartons?|ctns?|cases?|units?|items?|pcs)\b\s*(?:\([^)]*\))?\W*', f['description'], _F):
            f['description'], f['_anon'] = 'Price', True         # how many packages is the cargo, not the name of the charge
            d2d = re.search(r'\b(door|port|site|factory|warehouse)\s*(?:to|-)\s*(?:to\s*-?\s*)?(door|port|site|factory|warehouse)\b', f['_said'], _F)
            if d2d:
                f['description'], f['_anon'] = f'{d2d.group(1).capitalize()} to {d2d.group(2).lower()} delivery', False
        if re.match(r'^(?:ex|from|dari)\s', f['description'], _F):
            f['description'], f['_anon'] = ('Freight ' if f['unit'] in ('CBM', 'W/M', 'CONT', 'KG') else 'Transport ') + f['description'][:1].lower() + f['description'][1:], False
        if f['description'] and f['description'] != 'Price' and not f['_anon'] and QP._is_service(f['description']):
            continue
        w = QP.strip_words(re.sub(r'\s*[.:]\s*$', '', f['_before'])) if f['_before'] and not QP.priced(f['_before']) else ''
        w = re.split(r'[.,;]\s', w)[0] if w and not QP.leaves_out(f['_before']) else ''
        w = w if w and len(w) <= 70 and QP._is_service(w) and not re.search(r'\b(?:thank|enquir|inquir|regard|contact|attach|hesitate)', w, _F) else ''
        if not w and P.get('heading'):
            h = QP.strip_words(P['heading'].rstrip(' :'))
            w = h if h and len(h) <= 70 and QP._is_service(h) else ''
        w = w or P['subject']
        if not w and f['description'] in ('', 'Price'):
            w = {'TRIP': 'Transport', 'CBM': 'Freight', 'W/M': 'Freight', 'KG': 'Freight', 'TON': 'Transport', 'CONT': 'Freight'}.get(f['unit'], '') or ('the job, as quoted' if f['_lump'] else 'Rate, as quoted')
        if w:
            own = f['description'] if f['description'] not in ('', 'Price') else ''
            f['description'] = (w[:1].upper() + w[1:] + (' — ' + own if own and own.lower() not in w.lower() else ''))[:200]
            f['_anon'] = False
        if QP._TIMED.search(f['description']) and not f['cond'] and not f['_lump']:
            f['cond'], f['fromTerms'] = 'if', True
        if re.match(r'^(?:ex|from|dari)\s', f['description'], _F):
            f['description'] = ('Freight ' if f['unit'] in ('CBM', 'W/M', 'CONT', 'KG') else 'Transport ') + f['description'][:1].lower() + f['description'][1:]
    for f in mine:
        basis = re.search(r'\bper\s+(cbm|m3|w/m|rt|kg|ton(?:ne)?|mt|trip|container|day|hour)\s+basis\b', f['_said'], _F)
        if basis and not f['_u']:                # "on a per CBM basis: RM 310 for Example Isle and RM 345 for Example City"
            f['unit'] = _prose_unit(basis.group(1))
            f['_u'] = basis.group(1)
        if re.search(r'\btrips?\b', f['description'], _F) and f['unit'] in ('', 'SHPT', 'UNIT'):
            f['unit'] = 'TRIP'
        if f['unit'] in ('', 'SHPT') and not f['_u']:
            f['unit'] = _unit_from_desc(f['description'], mode)
            if f['unit'] == 'SHPT' and re.search(r'\b(?:deliver(?:ing|y)?|haul(?:ing)?|shift(?:ing)?|mov(?:e|ing)|send(?:ing)?|hantar)\b(?!\s+order)', f['description'], _F):
                f['unit'] = 'TRIP'
    # one price for the whole job
    main = live()
    lump = False
    carry = re.compile(r'\b(?:collect\w*|pick\s*-?\s*up|deliver\w*|transport\w*|lorr\w+|truck\w*|trailer|lori|hantar\w*)\b', _F)
    services = lambda names: (lambda k: len(k) - max(0, sum(1 for n in k if carry.search(n) and not re.search(r'\b(?:load|unload|crane|pack|install)', n, _F)) - 1) if len(k) == 2 and any(re.search(r"\d\s*-?\s*(?:tons?|tan|ft|')", n, _F) for n in k) else len(k))(
        [n for n in names if QP._is_service(n) and not re.match(r'(?:toll|fuel|diesel|tol\b|minyak|petrol|driver)', n, _F)])
    if len(main) == 1 and main[0].get('_prose'):
        f = main[0]
        words_ = re.search(r'\b(?:hundred|thousand|ratus|ribu)\b[^.]{0,60}\b(?:only|sahaja)\b', f['_said'], _F)      # the price written out in words: for all of it
        whole = bool(f['_lump']) or f['_total'] or not f['_u'] and services(re.split(r'\s*(?:,|&|\band\b|\bdan\b)\s*', f['description'], flags=_F)) >= 2 or bool(words_) and not f['_u'] or _prose_unit(f['_u']) in ('', 'SHPT', 'LOT') and (services(f['includes'] + P['covers']) >= 2 or bool(re.search(
            r'\bfor\s+(?:the\s+|this\s+)?(?:above|subject|said|whole|captioned|entire)?\s*(?:mentioned\s+)?(?:job|works?|shipment|project|scope|service)\b', f['_said'], _F)))
        lump = whole and _prose_unit(f['_u']) not in ('CBM', 'W/M', 'KG', 'TON', 'CONT', 'DAY', 'HOUR', '%') and f['unit'] != 'CONT'
    if P['covers']:
        to = main if len(main) == 1 else [f for f in mine if f.get('_eqlab')] or [f for f in main if f.get('_lump')]
        if to:
            for f in to:
                f['includes'] = (f['includes'] + [n for n in P['covers'] if n.lower() not in [y.lower() for y in f['includes']]])[:12]
        elif len(main) > 1:
            fees += [_finish(_fee(n, cond='incl'), '', '', sec_cur, mode) for n in P['covers'][:8]]
    if lump:
        f = main[0]
        if _prose_unit(f['_u']) in ('', 'SHPT', 'LOT'):
            f['unit'] = 'LOT'
        f['cond'] = '' if f['cond'] != 'if' else f['cond']
        if not re.search(r'lump\s*-?\s*sum|\ball[\s-]*in\b|\bpackage\b|\bpakej\b|turn\s*-?key', f['description'], _F):
            d = f['description']
            lab = 'All-in price — ' if re.search(r'\ball[\s-]*in(?:clusive)?\b', f['_said'], _F) else 'Lump sum — '
            f['description'] = (lab + (d[:1].lower() + d[1:] if re.match(r'[A-Z][a-z]', d) and not re.match(r'(?:Example|Port)\b', d) else d))[:200]
    return lump


def _looks_fee(row, head):
    """A row of the fee table, not its totals: no cell is a total label ("Total (MYR)", "Grand Total"), the fee is not one."""
    f = _row_fee(row, head, '')
    # 1D24: a price under every size ("Ocean Freight | 385 | 693 | 808") is a fee too: a heading between the sizes and the first fee took the
    # columns away, and with them every price
    if not f or not f['description'] or f['rate'] is None and not f.get('_eq') or TOTAL_RX.search(f['description']) and not re.search(r'\b(?:fee|charges?|caj|surcharge)\b', f['description'], _F):
        return False
    return not any(re.match(r'^\W*(?:sub[\s-]*total|grand\s+total|total|jumlah|amount\s+due|sst|gst|service\s+tax|sales\s+tax|cukai)\b', c['t'], _F) for c in row.cells)


_BULLET = re.compile(r'^\s*(?:[-–—*•▪●✓]|\(?(?:\d{1,2}|[a-h]|[ivx]{1,4})[.)])\s+(?=\S)', _F)


_NOTE_WORDS = re.compile(r'\b(?:payment|terms?|conditions?|valid(?:ity)?|quotation|quoted|prices?|rates?\s+(?:are|is|above|quoted|valid|subject)|subject\s+to|exclu\w+|includ\w+'
                         r'|insur\w+|owner\W?s\s+risk|duties|demurrage|detention|storage|bayaran|syarat|sah\s+(?:sehingga|hingga|untuk)|tertakluk)\b', _F)


def _fee_words(t):
    """Does a line speak of a charge? ("North Example Land District", a line of an address whose comma the scan lost, does not.)"""
    import quote_pages
    return bool([w for w in re.findall(r'[a-z]{4,}', t.lower()) if (w in quote_pages._FEE_WORDS or w.rstrip('s') in quote_pages._FEE_WORDS) and w not in ('land', 'port', 'road', 'north', 'south', 'east', 'west', 'park', 'site', 'district')])


def _continue(f, row, head):
    # 1D03: a note with a bullet under the table ("- Payment term: 30 days from invoice date") is no part of the last fee's name
    # — a second line of the name can start with a dash as well ("- CFS warehouse / consignee's premises"): only a sentence or a term is a note
    if len(row.cells) == 1 and _BULLET.match(row.cells[0]['t']) and len(row.cells[0]['t'].split()) >= 4 and not money(row.cells[0]['t']) and (
            row.cells[0]['t'].rstrip().endswith('.') or _NOTE_WORDS.search(row.cells[0]['t'])):
        return
    if re.match(r'^\W*(?:exchange\s+rate|ex\.\s*rate|rate\s+of\s+exchange|roe\b|kadar\s+tukaran)', row.text, _F):
        return                                                       # 1D29: the rate of exchange under the table
    # 1D72: "Free time 7 days combined demurrage and detention." right under the table is a sentence of its own, not more words of the last fee
    if len(row.cells) == 1 and re.match(r'^\W*(?:free\s+time\b|our\s+(?:liability|rates?|quotation)|(?:the\s+|any\s+)?cargo\s+(?:above|over|exceeding|more)|rates?\s+(?:above\s+)?(?:exclude|include|are|is|quoted|valid|subject)|'
                                           r'payment\b|interest\b|above\s+(?:rates?|charges|prices)|all\s+(?:rates?|charges|prices))', row.cells[0]['t'], _F) and len(row.cells[0]['t'].split()) >= 5:
        return
    # (the bullet itself is often lost on a scan)
    if len(row.cells) == 1 and row.ocr and len(row.cells[0]['t'].split()) >= 5 and not money(row.cells[0]['t']) and re.match(
            r'^\W*(?:payment\s+terms?|terms?\s+(?:of|and)|validity|(?:all|the\s+above|above|our)\s+(?:cargo|goods|rates?|prices?|charges|shipments?)|rates?\s+(?:are|is|above|quoted)|standard\s+trading|duties\s+and'
            r'|quotation\s+(?:is|valid)|subject\s+to)\b', row.cells[0]['t'], _F):
        return
    desc_col = next(((x0, x1) for k, x0, x1 in head['cols'] if k == 'desc'), None)
    unit_col = next(((x0 + x1) / 2 for k, x0, x1 in head['cols'] if k == 'unit'), None)
    for c in row.cells:
        cx = (c['x0'] + c['x1']) / 2
        t = c['t'].strip()
        if unit_col is not None and abs(cx - unit_col) < 30 and unit_in(t) and len(t) <= 30 and (not f['unit'] or not unit_in(str(f['note']), prose=True)):
            f['unit'] = unit_in(t)
        elif unit_col is not None and abs(cx - unit_col) < 30 and re.fullmatch(r'[A-Z]{1,6}', t):
            continue                     # the end of a unit word wrapped ("SHIPME" / "NT", "TRANSA" / "CTION")
        elif re.fullmatch(r'[\d,.\s]+', t) or re.fullmatch(r'(?:' + CUR + r')\s*[\d,.]+', t, _F):
            continue                     # an amount wrapped onto the next line
        elif re.match(r'^\W*(?:(?:all|the|above|these)\s+)+(?:rates?|prices?|charges|fees|quotes?)\b|^\W*(?:(?:\d{1,2}(?:\.\d+)?\s*%\s*)?(?:sst|service\s+tax|sales\s+tax)\b).*\b(?:appl\w+|charge\w*|subject|extra|items?|marked|exclud\w*|includ\w*)\b', t, _F) and not re.search(r'\d{3}', t):
            continue                     # 1D33: "All rates in RM per kg" under the table is said of every fee, it is not the end of the last one's name
        elif re.match(r'^\W*(?:include[sd]?|including|inclusive\s+of|incl\.?|termasuk)\b\s*:?\s*', t, _F):
            m = re.match(r'^\W*(?:include[sd]?|including|inclusive\s+of|incl\.?|termasuk)\b\s*:?\s*(?P<what>.+)', t, _F)
            if m and f['rate']:
                f['includes'] = f['includes'] or _names(m.group('what'))
            f['note'] = (f['note'] + '; ' + t if f['note'] else t)[:200]
        elif re.match(r'^\W*(?:applicable|appicable|if\b|only\b|subject|based|by\b|via\b|as\s+per|exclud|not\s+includ|valid|note|remark|charged|payable|jika|tertakluk|mengikut)', t, _F):
            f['note'] = (f['note'] + '; ' + t if f['note'] else t)[:200]
            if not f['rate'] and not f['cond']:
                f['cond'] = cond_of(t, False) or f['cond']
        elif desc_col and c['x0'] < desc_col[1] + 30:
            q, u = _qty_in_desc(c['t'])
            if q:
                f['qty'] = f['qty'] or q
                if u and f['unit'] in ('', 'SHPT', 'TRIP', 'UNIT'):
                    f['unit'] = u
            elif re.match(r'^(?:to|from|ke|dari):', f['note'], _F) and (re.search(r'\d', c['t']) or c['t'].rstrip(' .').endswith(',') or ',' in c['t'] or row.ocr and not _fee_words(c['t'])):
                f['note'] = (f['note'] + ' ' + c['t']).strip(' .')[:200]       # the rest of the address
            else:
                f['description'] = (f['description'] + ' ' + c['t']).strip()[:200]
        else:
            f['note'] = (f['note'] + ' ' + c['t']).strip()[:200]
            m = INCL_RX.search(f['note'])
            if m and f['rate']:
                f['includes'] = _names(m.group('what'))


_OPTION_HEAD = re.compile(r'^\W*(?:option|opsyen|alternative|proposal|scenario|pilihan)\s*(?:no\.?\s*)?[#(]?\s*(?:[A-H]|\d{1,2}|[IVX]{1,4})\b(?!\s*(?:and|or|&|/|,))[)\s:.–—-]*(?P<w>.{0,90})$', _F)


# 1D43 · "LCL" / "FCL 20GP" / "For 1 x 40HC container:" alone on a line, the fees of that size under it
_SIZE_HEAD = re.compile(r"^\W*(?:(?:for|by|via|sea\s*freight|rates?|charges?|option|shipment|per)\b[\s:.-]*)*(?:(?P<l>lcl)|(?:fcl\b[\s:.,/-]*)?(?:\d{1,2}\s*x\s*)?(?P<s>(?:20|40|45)\s*(?:'|\u2019|ft\b|feet\b|footer\b)?\s*(?:gp|dc|dv|hc|hq|ot|fr|rf)?))(?:[\s:.,-]*(?:containers?|cntrs?|shipments?|basis|rates?|charges?|cargo))*\W*$", _F)


def _size_heads(rows):
    """{row: "LCL" / "20GP"} — only when there are two sizes or more, each with prices under it."""
    out = {}
    for i, r in enumerate(rows):
        m = _SIZE_HEAD.match(r.text) if len(r.cells) == 1 and len(r.text) <= 44 else None
        if m and any(money(x.text) for x in rows[i + 1:i + 5] if x.src == r.src):
            size = eq_label(m.group('s')) if m.group('s') else ''
            if m.group('l') or size:
                out[i] = 'LCL' if m.group('l') else {"20'": '20ft', "40'": '40ft', "45'": '45ft'}.get(size, size)
    return out if len(set(out.values())) > 1 else {}


def _option_blocks(fees, totals, blocks):
    """1D07: a table for each option, under its own heading. One of them is taken: the first counts, with its own total; the fees of the
    others are alternatives and say which option they are of. True when there are two or more."""
    ends = [b[1] for b in blocks[1:]] + [len(fees)]
    parts = [(name, fees[a:z], tot) for (name, a, tot), z in zip(blocks, ends)]
    real = [p for p in parts if p[0] and any(f['rate'] for f in p[1])]
    if len(real) < 2:
        return False
    for n, (name, mine, _) in enumerate(real):
        for f in mine:
            f['alt'] = f['alt'] or n > 0
            f['note'] = (name[:60] + ('; ' + f['note'] if f['note'] else ''))[:200]
    second = real[1][2]
    after = next((b[2] for b in blocks if not b[0]), len(totals))
    if real[0][2] < second:                                  # each option has its total: the first one's is the quotation's
        totals[second:after] = []
    return True


def _options(fees, totals):
    """Option A / Option B: the option the printed total is for is charged, the others are alternatives."""
    opts = [f for f in fees if re.match(r'(?:option|opsyen|alternative|alt\.?)\s*\w*', f['_opt'] or f['description'], _F)]
    if len(opts) < 2:
        for f in fees:
            if re.match(r'^(?:or|atau)\b', f['description'], _F):
                f['alt'] = True
        return
    key = lambda f: re.sub(r'\W', '', (re.match(r'(?:option|opsyen|alternative|alt\.?)\s*(\w*)', f['_opt'] or f['description'], _F).group(1) or '')).lower()
    base = None
    for t in totals:
        m = re.search(r'(?:option|opsyen)\s*(\w+)', t, _F)
        if m:
            base = m.group(1).lower()
    for i, f in enumerate(opts):
        f['alt'] = (key(f) != base) if base else i > 0


def _named_total(fees, totals):
    """"Total (10-ton lorry + 25-ton crane): RM 3,000.00": the printed total names the fees it is for — the others of
    the same kind (the 3-ton lorry) are alternatives."""
    import quote_kinds
    for t in totals:
        m = re.search(r'\b(?:total|jumlah)\w*\s*(?:for\s+|untuk\s+)?\(([^()]{3,120})\)', t, _F)
        if not m or not re.search(r'\+|\band\b|\bdan\b|&', m.group(1), _F):
            continue
        names = [x.strip() for x in re.split(r'\s*(?:\+|&|\band\b|\bdan\b)\s*', m.group(1), flags=_F) if x.strip()]
        key = lambda x: set(re.findall(r'[a-z]{3,}|\d+(?:\.\d+)?', x.lower()))
        priced = [f for f in fees if f['rate'] and not f['cond'] and not f['alt']]
        hit = []
        for n in names:
            k = key(n)
            match = [f for f in priced if k and k <= key(f['description'])]
            if len(match) != 1:
                hit = []
                break
            hit.append(match[0])
        if not hit:
            continue
        kinds = {quote_kinds.kind({'type': f['description'], 'uom': f['unit']}) for f in hit}
        for f in priced:
            if f not in hit and quote_kinds.kind({'type': f['description'], 'uom': f['unit']}) in kinds:
                f['alt'] = True
        return


def _option_totals(fees, totals):
    """"Total: Normal truck – MYR 872.00 + SST 6% = MYR 924.32" / "Tailgate truck – MYR 1,072.00 + SST 6% = MYR 1,136.32": a
    total for each option — the fees named only in the later ones are alternatives."""
    labels = []
    for t in totals:
        if '=' in t and '+' in t:
            m = re.match(r'^\W*(?:(?:\d{1,2}|[a-z])[.)]\s*)?(?:total\w*\s*(?:charges?)?\s*[:\-]?\s*)?(?:(?:\d{1,2}|[a-z])[.)]\s*)?'
                         r'([A-Za-z][A-Za-z .&/()\-]{2,40}?)\s*(?:[–—:\-~|]\s*){0,3}(?:' + CUR + r')', t, _F)    # 1C93: "—-", or none, on a scan
            if m:
                labels.append(m.group(1).strip().lower())
    if len(labels) < 2:
        return
    words = lambda x: set(re.findall(r'[a-z]{3,}', x.lower())) - {'charges', 'charge', 'total', 'the', 'and', 'for', 'fee'}
    base = words(labels[0])
    for lab in labels[1:]:
        w = words(lab) - base
        for f in fees:
            if w and w <= words(f['description']) and not f['cond']:
                f['alt'] = True


def _sizes(fees, shipped):
    """Fees with a price for each container size (or for LCL): the size shipped ("1 x 40HC") is charged, the other sizes are
    alternatives; when the quotation does not say, the first one is charged."""
    labs = []
    for f in fees:
        if f.get('_eqlab') and f['_eqlab'] not in labs:
            labs.append(f['_eqlab'])
    if len(labs) < 2:
        return

    def fit(lab, want):
        """3 the same size · 2 one of the two it is for ("40'/40HC") · 1 a 40-foot of no kind said · 0 another size"""
        hits = [3 if '/' not in lab else 2 if p == want else 0 for p in lab.split('/') if p == want]
        return max(hits + [1 for p in lab.split('/') if p[:2] == want[:2] and "'" in (p[2:], want[2:])] + [0])
    use = shipped if shipped and any(fit(x, shipped) for x in labs) else labs[0].split('/')[0]
    groups = {}
    for f in fees:
        if f.get('_eqlab'):
            groups.setdefault((re.sub(r'\s*\([^()]*\)$', '', f['description']).lower(), f['section']), []).append(f)
    # 1D22: fee by fee — "THC per 40'/40'HC" is the 40HC's too, and "Ocean freight (40GP)" is not charged beside "(40HC)"
    for g in groups.values():
        top = max(fit(f['_eqlab'], use) for f in g)
        for f in g:
            f['alt'] = not top or fit(f['_eqlab'], use) < top


def _sst_lines(fees, meta, text):
    """Which fees carry SST: an SST column; "items 4-7" / "items 1, 3, 5"; "on local charges A, B, D only"; "on the local
    charges"; none ("SST not applicable", "exempted"); else the fees that are not freight (Malaysian SST is on local
    services) — reconcile() tries the others when the total says so."""
    import quote_kinds
    if any(f['sst'] is not None for f in fees):
        for f in fees:
            f['sst'] = bool(f['sst'])
        return
    if re.search(r'\b(?:sst|tax)\s+(?:not\s+applicable|exempt\w*|n/?a)\b|\bnot\s+subject\s+to\s+sst\b|\bno\s+sst\b|\bsst\s*:\s*nil\b|\bwithout\s+sst\b', text, _F) \
            and not re.search(r'\bsst\s*\d', text, _F):
        for f in fees:
            f['sst'] = False
        meta['sstPercent'] = 0.0
        return
    if not meta.get('sstPercent'):
        for f in fees:
            f['sst'] = False
        return
    m = re.search(r'\b(?:sst|tax|cukai)[^.\n]{0,80}?\bitems?\s*(?:no\.?\s*)?([\d\s,&\-–and]+)', text, _F) \
        or re.search(r'\bitems?\s*(?:no\.?\s*)?([\d\s,&\-–and]+)\)?[^.\n]{0,40}\b(?:sst|taxable)', text, _F)
    if m:
        nos = set()
        for a, b in re.findall(r'(\d+)\s*[-–]\s*(\d+)', m.group(1)):
            nos.update(range(int(a), int(b) + 1))
        nos.update(int(x) for x in re.findall(r'\d+', re.sub(r'\d+\s*[-–]\s*\d+', '', m.group(1))))
        if nos:
            for f in fees:
                f['sst'] = f['_no'] in nos
            return
    m = re.search(r'\b(?:sst|tax)[^\n]{0,60}?\b(?:on\s+)?(?:local\s+)?charges?\s+([A-H](?:\s*[,&]\s*[A-H]|\s+and\s+[A-H])*)\s+only', text, _F)
    if m:
        letters = set(re.findall(r'[A-H]', m.group(1)))
        for f in fees:
            f['sst'] = bool(re.match(r'([A-H])[.)]\s', f.get('_sec_label') or '') and f['_sec_label'][0] in letters)
        if any(f['sst'] for f in fees):
            return
    local = re.search(r'\b(?:sst|tax)[^.\n]{0,60}\blocal\s+charges\b|\blocal\s+charges\b[^.\n]{0,40}\bsst\b', text, _F)
    for f in fees:
        k = quote_kinds.kind({'type': f['description'], 'section': f['section'], 'uom': f['unit']})
        here = k != 'freight' or re.search(r'\b(?:vgm|solas|verified\s+gross\s+mass|weigh(?:ing|bridge))\b', f['description'], _F)      # 1D75: the weighing of the container is done here, for all that it stands with the freight
        f['sst'] = bool(here) and (not local or (f['currency'] or 'MYR') == 'MYR') and f['cond'] != 'incl' and (f['currency'] or 'MYR') in ('MYR', 'USD', 'SGD', 'EUR', 'CNY')     # 1D41: Malaysian SST is not on a fee in rupiah


def _amounts(t):
    """The amounts of a totals line, each with the words before it — "Sub-total RM 1,400.00  SST RM 40.00  Total RM 1,440.00"
    -> [('Sub-total RM', 1400.0), ('SST RM', 40.0), ('Total RM', 1440.0)]. An amount has a currency, cents or thousands."""
    sig = [x for x in money(t) if x[0] or re.search(r'[.]\d{2}$|,\d{3}', re.sub(r'^\D+', '', t[x[2]:x[3]]))]
    if not sig:
        o = re.search(r'(?<![\d.,])(\d{1,3}(?: \d{3})* \d{2})\s*$', t)       # OCR: "Subtotal 2 105 00"
        if o:
            return [(t[:o.start(1)], ocr_number(o.group(1)))]
        mm = money(t)
        return [(t[:mm[-1][2]], mm[-1][1])] if mm else []
    out, prev = [], 0
    for cur, v, a, b in sig:
        out.append((t[prev:a], v))
        prev = b
    return out


def _totals(lines):
    """The printed totals — before SST, the SST, the total — from the totals lines, amount by amount."""
    befores, sst, plain, grand, eq = [], None, [], [], []
    for t in lines:
        # 1D07: a total under "Amount | SST | Total": "Total 5,935.50 338.40 6,273.90"
        m3 = re.match(r'^\W*(?:grand\s+)?(?:total|jumlah)\b[^\d]{0,20}(' + NUM + r')\s+(?:(?:' + CUR + r')\s*)?(' + NUM + r')\s+(?:(?:' + CUR + r')\s*)?(' + NUM + r')\W*$', t, _F)
        if m3:
            a, b, c = (float(x.replace(',', '')) for x in m3.groups())
            if abs(a + b - c) < .021 and b < .2 * a:
                befores, sst, grand = [a], b, [c]
                break
        for label, v in _amounts(t):
            lab = label.strip()
            if v is None:
                continue
            if re.search(r'=\s*(?:' + CUR + r')?\s*$', lab, _F) and '+' in t[:t.find(lab) + len(lab) if lab else 0]:
                eq.append(v)            # "… + SST 8% RM 49.20 = RM 664.20" (not "USD 1.00 = RM 4.40")
            elif re.search(r'\bsub[\s-]*total\b|\b(?:before|excl\w*\.?|exclusive\s+of|excluding|w/o|without|sebelum)\s+(?:of\s+)?(?:service\s+)?(?:sst|tax|gst|cukai)\b'
                           r'|\btotal\s*\(?\s*(?:before|excl\w*|exclusive|excluding|w/o|without)\b|\bjumlah\s+(?:kecil|sebelum)\b|\bnett?\s+(?:total|amount)\b|\bamount\s+before\b', lab, _F):
                befores.append(v)
            elif re.search(r'grand\s+total|total\s+payable|amount\s+(?:due|payable)|jumlah\s+(?:besar|keseluruhan)|keseluruhan|\b(?:after|incl\w*\.?|with|including|selepas)\s+(?:of\s+)?(?:service\s+)?(?:sst|tax|gst|cukai)\b', lab, _F):
                grand.append(v)
            elif re.search(r'^\W*(?:\+\s*)?(?:sst|service\s+tax|sales\s+tax|gst|tax|cukai)\b', lab, _F) or re.search(r'\b(?:sst|gst|service\s+tax|cukai)\b', lab, _F):
                sst = v
            elif re.search(r'\b(?:total|jumlah)\b', lab, _F):
                plain.append(v)
    total = (grand or eq[:1] or [None])[-1]
    before = None
    if len(befores) > 1:
        before = round(sum(befores), 2)       # a sub total for each part ("Origin", "Destination")
    elif befores:
        before = befores[0]
    if total is None and plain:
        total = plain[-1]
        if len(plain) > 1 and before is None and plain[0] < total:
            before = plain[0]
    elif plain and before is None and sst is not None:
        before = plain[0]
    if total is not None and before is not None and sst is None and total > before:
        sst = round(total - before, 2)
    if before is not None and sst is not None and total is None:
        total = round(before + sst, 2)
    if total is not None and before is not None and abs(total - before) < 0.005:
        before = None
    return {k: v for k, v in (('before', before), ('sst', sst), ('total', total)) if v is not None}


def _dedupe(lines):
    out, seen = [], set()
    for l in lines:
        k = (l['description'].lower(), l['rate'], l['unit'], l['cond'])
        if k in seen:
            continue
        seen.add(k)
        out.append(l)
    return out


def left_over(text, rec):
    """1D00 · every amount with a currency printed in the quotation that is in none of the fees read, their minimums or line
    amounts, nor in the totals: [{'amount': 'RM 8,000.00', 'text': the words around it}]. A price nobody read is shown to the
    user instead of being lost. SST, an old price, a cargo value, a bank or liability figure is not one."""
    known = set()
    add = lambda v: known.add(round(abs(float(v)), 2)) if isinstance(v, (int, float)) else None
    c = rec.get('cargo') or {}
    for l in rec.get('lines') or []:
        r, q = l.get('rate') or 0, l.get('qty') or 1
        for v in (r, l.get('min'), r * q, r * (c.get('cbm') or 0), r * (c.get('kg') or 0), r * (c.get('kg') or 0) / 1000, l.get('amount')):
            add(v)
        for k in (1.05, 1.06, 1.08, 1.1):
            add(r * q * k)
            add(r * q * (k - 1))
        for f in QP._amounts(str(l.get('note') or '') + ' ' + str(l.get('type') or '')):
            add(f['v'])
    for v in (rec.get('quotedTotal') or {}).values():
        add(v)
    out, seen = [], set()
    for line in str(text or '').splitlines():
        for s in QP.sentences(line):
            am = [a for a in QP._amounts(s) if a['cur'] and not a['pct']]
            for i, a in enumerate(am):
                v = round(abs(a['v']), 2)
                lead = s[am[i - 1]['b'] if i else 0:a['a']]
                # 1D12: "Our normal rate for … is RM 2,630 per trip; however we are happy to reduce it to RM 2,280"
                if QP.was_normal(lead, s[a['b']:]):
                    continue
                # 1D24: "POL | POD | USD / 20 | USD / 40" of a scan that lost the foot marks: sizes, not prices of USD 20 and USD 40
                if v in (20, 40, 45) and re.fullmatch(r'\W*%d\W*' % v, re.sub(r'(?i)rm|myr|usd|sgd|us\$|\$', '', s[a['a']:a['b']])) and \
                        len(re.findall(r"(?<![\d.,])(?:20|40|45)(?![\d.,])\W*(?:gp|hc|hq|ft|dc)?", s, _F)) > 1 and not re.search(r'\d{3}|\d\.\d', s):
                    continue
                if v == int(v) and v <= 60 and re.search(r'\b(?:by|using|with|dengan)\s*$', lead, _F):
                    continue                                                 # 1D45: "… to Kulim by 40 RM" over "ft lorry 1,820.00": a lorry
                if v in known or v in seen or v < 1 or QP._TAX.search(lead) or QP._OLD.search(lead) or QP._VALUE.search(lead) or TOTAL_RX.search(lead) or SKIP_RX.search(lead) \
                        or re.search(r'=\s*$|\btherefore\b|\bthus\b|exchange|\brate\s+of\b|\(\s*$|\byour\s+(?:price|budget|target)|paid[\s-]*up|penalt|interest|claim', lead, _F):
                    continue
                seen.add(v)
                w0, w1 = max(0, a['a'] - 60), min(len(s), a['b'] + 40)
                out.append({'amount': ({'MYR': 'RM'}.get(a['cur'], a['cur']) + ' ' + format(v, ',.2f')), 'text': ('…' if w0 else '') + s[w0:w1].strip() + ('…' if w1 < len(s) else '')})
        # 1D29: "Port Charges  114.21 ctr": a fee's name and its price, no currency before it, and none of the line's figures is in a fee
        m = re.match(r'^(?P<n>\W{0,3}(?:\d{1,2}[.)]?\s+)?[A-Za-z][^\d]{3,60}?)(?P<v>\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2})(?!\d)\s*(?P<u>.{0,24})$', line.strip())
        if m and rec.get('lines') and not iso_date(line) and not re.search(r'\d\.\d{2}\.\d', line) and _fee_words(m.group('n')) and not (TOTAL_RX.search(line) or SKIP_RX.search(line) or QP._TAX.search(line) or QP._OLD.search(line) or QP._VALUE.search(line)) \
                and not re.search(r'%|\b(?:exchange|cbm|kgs?|weight|volume|total|balance|paid)\b', line, _F):
            V = [round(float(x.replace(',', '')), 2) for x in re.findall(r'\d[\d,]*\.\d{2}(?!\d)', line)]
            if V[0] >= 1 and not any(v in known or v in seen for v in V):
                seen.add(V[0])
                out.append({'amount': 'RM ' + format(V[0], ',.2f'), 'text': line.strip()[:100]})
    return out[:8]


def not_printed(text, rec):
    """The fees whose price is printed nowhere in the text — a figure made up or misread (an AI's reading is checked so)."""
    flat = re.sub(r'(?<=\d),(?=\d{3}\b)', '', str(text or ''))
    nums = {round(float(x), 4) for x in re.findall(r'\d+(?:\.\d+)?', flat)} | {round(float(x) * 1000, 4) for x in re.findall(r'(\d+(?:\.\d+)?)\s?k\b', flat, _F)}
    out = []
    for l in rec.get('lines') or []:
        r = l.get('rate')
        if r and round(abs(r), 4) not in nums and not any(abs(abs(r) * k - n) < 0.011 for k in (1.05, 1.06, 1.08, 1.1) for n in nums):
            out.append(str(l.get('type') or '')[:80])
    return out


# ── 1D03 · a scan's prices its readers do not agree on ──────────────────────────────────────────────
def _figure(t):
    """The amount a piece of text is, or None."""
    m = re.fullmatch(r'\W*(?:' + CUR + r')?\s*(' + NUM + r')\W*', str(t or ''), _F)
    return round(float(m.group(1).replace(',', '')), 4) if m else None


def _amounts_of(l):
    """Everything a fee's price can be printed as: the price, its amount, its minimum."""
    r, q = l.get('rate'), l.get('qty') or 1
    out = [r, l.get('min'), l.get('_amount'), l.get('amount')]
    if r:
        out += [r * q] + [r * k for k in (1.05, 1.06, 1.08, 1.1)] + [r * q * k for k in (1.05, 1.06, 1.08, 1.1)]
    return [round(abs(float(v)), 2) for v in out if isinstance(v, (int, float))]


def exact(rec):
    """The fees read come to the printed total to the cent (a digit misread in a scan can be "near enough")."""
    c = rec.get('check') or {}
    return bool(c.get('ok') and c.get('theirs') is not None and (abs(c.get('diff') or 0) <= .055 or c.get('printed')))     # 1D41: every amount is the printed one, only their addition is out


def scan_doubts(doc, rec, proven=()):
    """[{'amount', 'text', 'other': […]}] — the fees whose price the readings of the scan did not agree on (page_words.py). A
    reading that adds up to the printed total has none, but for a fee the total leaves out (1D08: "if incurred", an alternative)."""
    proves = exact(rec)
    counted = {str(l.get('type') or '')[:80] for l in rec.get('lines') or [] if not l.get('cond') and not l.get('alt')} if proves else set()
    pages = list(doc.get('pages') or []) + [p for s in doc.get('sources') or [] for p in s.get('pages') or []]
    out = []
    for p in pages:
        for d in p.get('doubts') or []:
            v = _figure(d['t'])
            other = [t for t in d.get('alt') or [] if _figure(t) is not None and _figure(t) != v]
            if v is None and not other:
                continue
            # the fee on the line it stands on; else the fee with that price
            near = min((ln for ln in p.get('lines') or []), key=lambda ln: abs((ln.get('y') or 0) - d['y']), default=None)
            name = next((c['t'] for c in (near or {}).get('cells') or [] if re.search(r'[A-Za-z]{3}', c['t']) and _figure(c['t']) is None), '') if near and abs((near.get('y') or 0) - d['y']) <= 6 else ''
            priced = [l for l in rec.get('lines') or [] if v is not None and v >= 1 and round(v, 2) in _amounts_of(l)]
            named = [l for l in rec.get('lines') or [] if name and _alike_words(name, l.get('type')) >= .6]
            hit = next((l for l in named if l in priced), None) or (priced[0] if priced else None) or (named[0] if named and other and (v is None or v < 1 or v >= 10) else None)
            if hit is None or (hit.get('type'), hit.get('rate')) in proven:
                continue
            row = {'amount': d['t'], 'text': str(hit.get('type') or '')[:80], 'other': other[:2]}
            if row not in out:
                out.append(row)
    # a price without its two decimals where the others of the page have them: the point may not have been seen ("RM237500")
    for p in pages:
        cells = [c['t'].strip() for ln in p.get('lines') or [] for c in ln.get('cells') or []] if p.get('ocr') else []
        whole = [m for m in (re.fullmatch(r'(?:' + CUR + r')?\s*(\d{4,8}|\d{1,3}(?:,\d{3})+)', t, _F) for t in cells) if m]
        if not whole or len(whole) > sum(1 for t in cells if re.fullmatch(r'(?:' + CUR + r')?\s*[\d,]+\.\d{2}', t, _F)):
            continue
        for m in whole:
            v = float(m.group(1).replace(',', ''))
            hit = next((l for l in rec.get('lines') or [] if l.get('rate') == v), None)
            if hit and v >= 1000 and not any(o['text'] == str(hit.get('type') or '')[:80] for o in out) and (hit.get('type'), hit.get('rate')) not in proven:
                out.append({'amount': m.group(1), 'text': str(hit.get('type') or '')[:80], 'other': [format(v / 100, ',.2f')]})
    return [x for x in out if x['text'] not in counted][:12]


def ref_doubt(doc, ref):
    """What else the quotation's number was read as on the scan, the likeliest first (at most two)."""
    key = lambda t: re.sub(r'[^A-Z0-9]', '', str(t or '').upper())
    for p in list(doc.get('pages') or []) + [p for s in doc.get('sources') or [] for p in s.get('pages') or []]:
        for d in p.get('doubts') or []:
            if len(key(d['t'])) >= 5 and key(d['t']) in (key(ref), re.sub(r'^Q', 'O', key(ref))):
                other = [t for t in dict.fromkeys(str(t).strip(' .,:;') for t in d.get('alt') or []) if key(t) not in (key(ref), key(d['t'])) and abs(len(key(t)) - len(key(ref))) <= 1 and re.search(r'\d{3}', t)]
                return other[:2]
    return []


_MIXED = {frozenset(p) for p in ('08', '06', '68', '56', '38', '89', '09', '35', '39', '58', '17', '14', '49', '27', '05', '12', '69', '23', '46', '71')}


def _misread(a, b):
    """Two amounts one of which can be the other misread: as many digits, one of them different or two that a scan mixes up."""
    x, y = format(abs(a), '.2f'), format(abs(b), '.2f')
    if len(x) != len(y):                                             # 1D29: "RM570.00" read as "RM5570.00": a digit too many right behind the RM
        return abs(len(x) - len(y)) == 1 and max(x, y, key=len)[1:] == min(x, y, key=len) and max(x, y, key=len)[0] == max(x, y, key=len)[1]
    d = [frozenset((p, q)) for p, q in zip(x, y) if p != q]
    return 0 < len(d) <= 1 or len(d) <= 3 and all(p in _MIXED for p in d)


def by_amount(raw):
    """1D03 · a scan's fee whose price × quantity is not its printed amount: one of the figures was misread. Put right when only one
    of them can be the other misread (185.06 × 8 against 1,480.00 → 185.00); else the fee is given back to be checked."""
    marks = []
    cargo = raw.get('cargo') or {}
    for l in raw.get('lines') or []:
        try:
            r, q, a = float(l.get('rate') or 0), float(l.get('qty') or 0), float(l.get('amount') or 0)
        except (TypeError, ValueError):
            continue
        if r <= 0 or a <= 0 or l.get('unit') == '%' or str(l.get('currency') or 'MYR').upper() not in ('', 'MYR'):
            continue
        near = lambda x, y: abs(x - y) <= max(.02, abs(y) * .0015)
        many = [q] if q else [1.0] + [float(v) for v in (cargo.get('cbm'), cargo.get('kg'), (cargo.get('kg') or 0) / 1000) if v]
        if any(near(r * x * k, a) for x in many for k in (1, 1.05, 1.06, 1.08, 1.1)) or l.get('min') and near(float(l['min']), a):
            l['_agrees'] = q > 1 or any(near(r * x, a) for x in many[1:])             # two different figures that prove each other
            continue
        if not q and str(l.get('unit') or '').upper() not in ('CBM', 'W/M', 'KG', 'TON') and a / r > 1.5 and abs(a / r - round(a / r)) < .01:
            continue                                                    # "2 x 40HC": the printed amount is for two
        best = None
        for x in many:
            r2, a2 = round(a / x, 4), round(r * x, 2)
            clean = abs(r2 * 100 - round(r2 * 100)) < .02
            fits = (clean and _misread(r, r2), _misread(a, a2))
            if any(fits):
                best = (r2, a2, fits)
                break
        name = str(l.get('description') or '')[:80]
        round_ = lambda v: format(v, '.2f')[-1] in '05'
        if best and best[2][0] and (not best[2][1] or round_(best[0]) and not round_(r)):
            l['rate'], l['_agrees'] = best[0], True
        elif best and best[2][1] and (not best[2][0] or round_(best[1]) and not round_(a)):
            l['amount'], l['_agrees'] = best[1], True
        else:
            r2 = round(a / (many[0] or 1), 2)
            marks.append({'amount': format(r, ',.2f'), 'text': name, 'other': [format(r2, ',.2f')] if near(r2 * (many[0] or 1), a) else []})
    return marks


def by_total(raw, doc, rec):
    """1D03 · a scan's figures its readings do not agree on, chosen so that the fees come to the printed total to the cent: the record,
    or None when no choice (or more than one) does."""
    import copy
    import itertools
    import ai_quote_read
    if (rec.get('check') or {}).get('theirs') is None:
        return None
    pages = list(doc.get('pages') or []) + [p for s in doc.get('sources') or [] for p in s.get('pages') or []]
    opts = []
    lines = raw.get('lines') or []
    for p in pages:
        for d in p.get('doubts') or []:
            v = _figure(d['t'])
            alt = [a for a in (_figure(t) for t in d.get('alt') or []) if a is not None and a != v and a > 0]
            if v is None or not alt:
                continue
            for i, l in enumerate(lines):
                r, a, q = l.get('rate'), l.get('amount'), l.get('qty') or 1
                if r and abs(r - v) < .006:
                    opts.append((i, 'rate', r, [x for x in alt]))
                elif r and a and abs(a - v) < .006:
                    opts.append((i, 'amount', a, [x for x in alt]))
    seen, uniq = set(), []
    for o in opts:
        if o[:2] not in seen:
            seen.add(o[:2])
            uniq.append(o)
    if not uniq or len(uniq) > 5:
        return None
    hits = []
    for pick in itertools.product(*[[o[2]] + o[3][:3] for o in uniq]):
        if all(v == o[2] for o, v in zip(uniq, pick)):
            continue
        r2 = copy.deepcopy(raw)
        for (i, k, old, _), v in zip(uniq, pick):
            l = r2['lines'][i]
            if v == old:
                continue
            q = l.get('qty') or 1
            if k == 'rate':
                if l.get('amount') and abs(l['amount'] - old * q) < .02:
                    l['amount'] = round(v * q, 2)
                l['rate'] = v
            else:
                l['amount'] = v
                if abs((l.get('rate') or 0) * q - old) < .02:
                    l['rate'] = round(v / q, 4)
        got = ai_quote_read.reconcile(ai_quote_read.record_from(r2))
        if exact(got):
            hits.append((sum(v != o[2] for o, v in zip(uniq, pick)), got, pick))
    if not hits:
        return None
    hits.sort(key=lambda h: h[0])
    if len(hits) > 1 and hits[1][0] == hits[0][0]:
        return None
    _, got, pick = hits[0]
    got['check'].setdefault('fixed', []).extend('%s: %s — with the other reading (%s) the fees do not come to the printed total' % (
        str(lines[o[0]].get('description') or '')[:60], format(v, ',.2f'), format(o[2], ',.2f')) for o, v in zip(uniq, pick) if v != o[2])
    return got


_LETTERS = ((re.compile(r'\bo\s?/\s?f\b', _F), ' ocean freight '), (re.compile(r'\ba\s?/\s?f\b', _F), ' air freight '), (re.compile(r'\bb\s?/\s?l\b|\bbl\b', _F), ' bill lading '),
            (re.compile(r'\bd\s?/\s?o\b|\bdo(?=\s+(?:fee|charge))', _F), ' delivery order '))


def _alike_words(a, b):
    """0..1: how many words of a fee's name another reading of it has (letters a scan mixes up count as the same). 1D24: "O/F" and "B/L"
    are words too — a fee called "O/F" was like no other, not even itself."""
    def fold(t):
        t = str(t or '')
        for rx, w in _LETTERS:
            t = rx.sub(w, t)
        return [re.sub(r'[il1|]', 'l', re.sub(r'[o0q]', 'o', w)) for w in re.findall(r'[a-z0-9]{2,}', t.lower())]
    x, y = fold(a), fold(b)
    if not x or not y:
        return 0.0
    import difflib
    n = sum(1 for w in x if any(w == v or len(w) >= 4 and difflib.SequenceMatcher(None, w, v).ratio() >= .75 for v in y))
    return n / max(1, min(len(x), len(y)) if len(x) > 1 and len(y) > 1 else max(len(x), len(y)))


def _fee_key(t):
    """1D24 · a fee's name for telling whether two readings mean the same one, its container size in one way of writing: "THC (40')",
    "THC 40GP" and "THC (40FT)" are the same, "THC (40HC)" is another."""
    import quote_loads as QL
    t = str(t or '')[:90]
    bare = QL._ONE.sub(lambda m: m.group(1) + ' ' if m.group(3) or m.group(4) else m.group(0), QL._GP_HC.sub(' ', t))
    return re.sub(r'\W+', '', bare).lower(), tuple(sorted('40GP' if b == '40' else b for b in QL.boxes(t)))


def _unsized(t):
    """A fee's name without its container size and LCL / FCL, and the sizes it says."""
    import quote_loads as QL
    t = str(t or '')
    bare = QL._ONE.sub(lambda m: m.group(1) + ' ' if m.group(3) or m.group(4) else m.group(0), QL._GP_HC.sub(' ', t))
    return re.sub(r'\(\s*\)|\b[lf]cl\b', ' ', bare, flags=_F), {'40GP' if b == '40' else b for b in QL.boxes(t)}


def _own_rows(l, rows):
    """1D24 · the rows of a second reading that are this fee's: [amounts] and how alike the names are. "Sea freight" and below it "40'HC": a
    price for a 40HC is looked for on the row of the 40HC, not on the one of the 20'."""
    name, size = _unsized(l.get('type'))
    by = []
    for n, am in rows:
        if n:
            bare, has = _unsized(n)
            by.append((_alike_words(name, bare), has, am))
    top = max((a for a, _, _ in by), default=0.0)
    same = [x for x in by if x[0] >= .75 and x[0] >= top - .01]
    if size and any(has & size for _, has, _ in same):
        same = [x for x in same if x[1] & size]
    return [am for _, _, am in same], top


def _sizes_below(rows):
    """1D24 · "THC | 20FT | 370.00", and below it "40FT | 592.00": the second row has only a size — it is the THC's as well."""
    import quote_loads as QL
    out, last = [], ''
    for n, am in rows:
        bare, size = _fee_key(n)
        only = bool(size) and not re.sub(r'(?:^|(?<=\d))(?:rm|myr|usd|sgd|eur|per|cntr|container)+|\d+', '', bare)
        if only and am and last:
            n = (last + ' ' + n)[:160]
        elif re.search(r'[A-Za-z]{2}', n or ''):
            last = re.sub(QL._ONE, lambda m: m.group(1) + ' ' if m.group(3) or m.group(4) else m.group(0), n)[:120] if am else ''
        out.append((n, am))
    return out


_UNIT_CELL = re.compile(r'(?:(?:per|/|each)\s*)?(?:shpt|shipment|set|b/?l|bill|cont(?:ainer)?|cntr|ctr|teu|feu|trip|lot|unit|pcs?|cbm|m3|m\u00b3|w/?m|rt|r/t|kgs?|mt|tons?|tonnes?|pallets?|'
                        r"packages?|pkgs?|day|hour|hr|txn|doc(?:ument)?|entry|lump\s*sum|l/?s|declaration|container|(?:20|40|45)\s*['\u2019]?\s*(?:ft|gp|hc|hq|ot|fr|rf|dc|std)?)s?|rm|myr|usd|sgd", _F)


def _row_figures(r):
    """The prices on a row: 1D08, a cell that is a figure with its decimals too, whatever unit stands after it ("25.50 | UNIT")."""
    k = {round(float(m.group(1)) * 1000, 2) for m in re.finditer(r'(?<![\w.,])(?:rm|myr|usd)?\s*(\d{1,3}(?:\.\d{1,2})?)\s?k\b(?!\s*\d)', r.text, _F)}      # 1D12: "RM2.6k per day"
    return k | {round(abs(v), 2) for _, v, _, _ in money(r.text)} | {round(x, 2) for x in (ocr_number(c['t']) for c in r.cells) if x is not None} | \
        {float(c['t'].strip().replace(',', '')) for c in r.cells if re.fullmatch(r'\d{1,3}(?:,?\d{3})*\.\d{2}', c['t'].strip())}


def _look_of(rows_, pages, doc=None):
    """What a reading of the scan's rows says about its prices (second_look, quick_look)."""
    rows, maybe, per = [], {}, []
    for r in rows_:
        am = _row_figures(r)
        said = [c['t'].strip() for c in r.cells if _UNIT_CELL.fullmatch(c['t'].strip()) and not c['t'].strip().isdigit()]
        # 1D08: without the unit printed beside it: "EDI Fee /shpt" is the EDI Fee (its price read differently went by unsaid)
        words = [c['t'] for c in r.cells if re.search(r'[A-Za-z]{2}', c['t'])]
        rows.append((' '.join(words[:1] + [w for w in words[1:] if not _UNIT_CELL.fullmatch(w.strip())]), am))
        if am and said:
            per.append((rows[-1][0], am, said))
    for p in pages:
        for d in p.get('doubts') or []:
            vs = [round(v, 2) for v in (_figure(t) for t in [d['t']] + list(d.get('alt') or [])) if v is not None]
            for v in vs:
                maybe.setdefault(v, set()).update(x for x in vs if x != v)
    rows = _sizes_below(rows)
    # a column of totals ("Basis | Total (RM)"): what stands there is the amount, not a price per unit
    if any(not am and re.search(r'\b(?:total|amount|jumlah)\b', t, _F) and not re.search(r'\b(?:rate|price|harga|kadar)\b', t, _F) and len(t) < 90 for t, am in rows):
        per = []
    return {'rows': rows, 'maybe': maybe, 'units': [x for x in per if x[0]], 'blur': any(p.get('blur') for p in pages), 'doc': doc}


def _paragraphs(rows):
    """The rows of a scan, those of one paragraph together: a line that goes on in the next one is one sentence with it → [[row, …]]."""
    out, wide = [], max([r.cells[-1].get('x1', 0) for r in rows] or [0])
    full = False
    for r in rows:
        if out and full and len(r.cells) <= 2:
            out[-1].append(r)
        else:
            out.append([r])
        t = r.text.strip()
        full = len(r.cells) <= 2 and r.cells[-1].get('x1', 0) >= .72 * wide and len(t.split()) >= 5 and not re.search(r'[.:]$', t)
    return out


def quick_look(pictures):
    """1D11: the pictures Claude is given, read once by Tesseract (second_look reads a page five to ten times): enough when it sees every
    price where Claude read it (confirms). → as second_look, or None."""
    import page_ocr
    rows, blur = [], False
    for n, img in enumerate(pictures, 1):
        h = page_ocr.Head(img, 1.0)
        blur = blur or h.blur
        rows += [Row([{'t': c.t, 'x0': c.x0, 'x1': c.x1} for c in r.cells], page=n, y=getattr(r, 'y', 0) or 0, ocr=True) for r in h.rows]
    parts = _paragraphs([r for r in rows if r.cells])
    got = _look_of([p[0] for p in parts if len(p) == 1], [{'blur': blur}])
    for p in parts:                                     # a paragraph is one row: the fee's name may stand on the line above its price
        if len(p) > 1:
            got['rows'].append((' '.join(r.text for r in p), set().union(*[_row_figures(r) for r in p])))
    got['text'] = '\n'.join(' '.join(r.text.strip() for r in p) for p in parts)
    got['doc'] = {'body': '', 'pages': [{'page': n, 'ocr': True, 'lines': [{'y': r.y, 'cells': r.cells} for r in rows if r.page == n and r.cells]} for n in range(1, len(pictures) + 1)]}      # 1D24: for crossed()
    return got if got['rows'] else None


def confirms(look, rec):
    """1D11: this one reading of the scan has every price of the record on the line of its own fee, per the same unit, sees no fee that is left
    out, and no total the record does not have: nothing is left to compare."""
    if not look or look.get('blur') or not (rec.get('check') or {}).get('ok'):
        return False
    lines = [l for l in rec.get('lines') or [] if l.get('rate')]
    if not lines:
        return False
    rows = [x for x in look['rows'] if x[0] and x[1]]
    text = look.get('text') or ''
    seen = set().union(*[am for _, am in look['rows']]) if look['rows'] else set()
    for l in lines:
        if l.get('uom') == '%':
            if not re.search(r'(?<![\d.,])%s\s*%%' % re.escape('%g' % l['rate']), text):
                return False
            continue
        price = {round(abs(float(l['rate'])), 2)}
        on, top = _own_rows(l, rows)
        # 1D12: a sentence, a table with the fees along its top: no line has the fee's name beside its price — the price must be there
        if top >= .75 and not any(price & am for am in on) or top < .75 and not price & seen:
            return False
    if text and left_over(text, rec):
        return False
    open_ = {**rec, 'check': {}}
    if against(look, open_) or other_basis(look, open_) or missed(look, open_) or swapped(look, rec) or any(crossed(look, rec)):
        return False
    if (rec.get('check') or {}).get('theirs') is None and any(TOTAL_RX.search(n) and any(v >= 5 for v in am) for n, am in look['rows']):
        return False
    return True


def missed_in(quick, other, rec):
    """missed(), and 1D12 the prices of a scan's sentences in none of the fees ("… and RM 35.00 per set for the EDI submission"): only those
    that both readings of the scan have."""
    out = missed(other, rec)
    text = (quick or {}).get('text') or ''
    if not text or exact(rec):
        return out
    seen = set().union(*[am for _, am in other['rows']]) if other.get('rows') else set()
    have = {x['amount'] for x in out}
    for x in left_over(text, rec):
        v = _figure(x['amount'])
        if v is not None and round(v, 2) in seen and format(v, ',.2f') not in have:
            out.append({'amount': format(v, ',.2f'), 'text': x['text'][:110]})
    return out[:6]


def second_look(blob, name=''):
    """The scanned pages of a quotation read by Tesseract, for comparing Claude's prices with: {'rows': [(text, {amount, …})],
    'maybe': {amount: {other readings of it}}} — or None when nothing in it is a scan."""
    import supplier_document_import as sdi
    with _turn():
        doc = sdi.extract(blob, name, store=False, with_pages=True, ai=False)
    pages = [p for p in list(doc.get('pages') or []) + [p for s in doc.get('sources') or [] for p in s.get('pages') or []] if p.get('ocr')]
    if not pages:
        return None
    return _look_of(rows_of({'pages': pages}), pages, doc)


def against(look, rec):
    """The fees of a reading whose price the second reader did not find on their line: [{'amount', 'text', 'other': […]}] — a figure
    read differently, two prices that changed places. Nothing is said when the second reader saw too little of the page to compare."""
    if not look or exact(rec):
        return []
    lines = [l for l in rec.get('lines') or [] if l.get('rate') and l.get('uom') != '%']
    rows = [x for x in look['rows'] if x[1]]
    seen = set(look['maybe'])
    for _, am in rows:
        seen |= am
    mine = [set(_amounts_of(l)) for l in lines]
    found = sum(1 for m in mine if m & seen)
    # 1D08: it saw the page well enough too when it read a price beside nearly every fee's name (two misread out of four were not said)
    beside = sum(1 for l in lines if any(any(v >= 5 for v in am) and _alike_words(l.get('type'), n) >= .75 for n, am in rows if n))
    if not lines or found < max(1, .5 * len(lines)) and beside < len(lines) and not (found >= .3 * len(lines) and beside >= .75 * len(lines)):
        return []
    # (a small whole number beside the price is the item number or a quantity)
    money_ = lambda vs: [format(v, ',.2f') for v in sorted((v for v in vs if v % 1 or v >= 10 or max(vs) < 10), reverse=True)[:2]]
    out = []
    for l, m in zip(lines, mine):
        same = _own_rows(l, rows)[0]
        near = set().union(*same) if same else set()
        maybe = set().union(*[look['maybe'].get(v, set()) for v in near]) if near else set()
        if same and (m & near or m & maybe):
            continue
        if not same and m & seen:
            continue
        others = {v for v in near if v >= 1} if same else set()
        # its own line shows other figures (a lone 1 or 40 is a quantity or a size, not the price)
        if same and not any(v >= 5 for v in others):
            if m & seen:
                continue
            others = set()
        elif not same and found < .7 * len(lines):
            continue
        out.append({'amount': format(l['rate'], ',.2f'), 'text': str(l.get('type') or '')[:80], 'other': money_(others)})
    return out[:12]


_TAX_LINE = re.compile(r'^\W*(?:(?:add|plus|less)\W+)?(?:sst|gst|(?:service|sales)\s*(?:&\s*service\s*)?tax|tax|cukai\w*|discount|diskaun|rounding(?:\s*adj\w*)?|jumlah(?:\s*besar)?|nett?)\b(?:\s*(?:amount|rm|myr|payable))?[\s\d%@().,:\-]*$', re.I)


_BY_CARGO = {'CBM', 'W/M', 'KG', 'TON'}


def quotation_first(sources):
    """1D43 · the files of an e-mail with the quotation in front: conditions of trade, a company profile or our packing list attached before it were
    taken for the first page, and the date and the route of the quotation were not seen."""
    def weight(s):
        lines = ['\t'.join(str(c.get('t') or '') for c in ln.get('cells') or []) for p in s.get('pages') or [] for ln in p.get('lines') or []]
        text = '\n'.join(lines)
        if not lines or s.get('kind') == 'error':
            return -5
        fees = sum(1 for ln in set(lines) if ('\t' in ln or len(ln) < 70) and not re.search(r'\bliab|\bexceed', ln, _F) and (_offers([ln]) or re.search(r'\d[\d,]*\.\d{2}\b', ln)))
        return min(fees, 12) + (4 if re.search(r'\bquot(?:ation|e)\b|\bsebut\s*harga\b|\brate\s+(?:sheet|card|offer)\b', text[:1500], _F) else 0) \
            - (12 if re.search(r'\bpacking\s+list\b', text[:600], _F) and not re.search(r'\bquotation\b', text[:600], _F) else 0) - (12 if re.search(r'\b(?:terms\s+(?:and|&)\s+conditions|trading\s+(?:terms|conditions)|company\s+profile)\b', text[:200], _F) else 0)
    return [s for _w, _i, s in sorted((-weight(s), i, s) for i, s in enumerate(sources))] if len(sources) > 1 else sources


def _said_twice(doc):
    """1D43 · "In short: ocean freight RM 900, THC RM 450 — details attached": the prices of the message are the ones of its file. They are read from
    the file, where the quantity and the unit stand; the message's lines with a price are left out. doc remembers it."""
    if '_quiet' in doc or not doc.get('sources') or not str(doc.get('body') or '').strip() and len(doc['sources']) < 2:
        return
    doc['_quiet'] = ''
    try:
        rates = lambda d: sorted(round(float(l['rate']), 2) for l in _reading(d).get('lines') or [] if l.get('rate') and l.get('unit') != '%')      # noqa: E731
        inside = lambda a, b: bool(a) and all(x in b and (b.remove(x) or True) for x in a)      # noqa: E731
        said, filed = rates({**doc, 'sources': []}), rates({**doc, 'body': ''})
        each = [(s, rates({**doc, 'body': '', 'sources': [s]})) for s in doc['sources']] if len(doc['sources']) > 1 else []
        gone = set()                                                  # the same quotation attached twice, as a PDF and as a workbook
        for i, (s, r) in enumerate(each):
            if len(r) > 1 and s.get('name') and any(k != i and k not in gone and (len(q) > len(r) or len(q) == len(r) and k < i) and inside(r, list(q)) for k, (_s, q) in enumerate(each)):
                gone.add(i)
        if gone:
            doc['_twice'] = {each[i][0]['name'] for i in gone} - {s.get('name') for i, (s, _r) in enumerate(each) if i not in gone}
            filed = rates({**doc, 'body': ''})
        if inside(said, list(filed)):
            doc['_quiet'] = 'body'
        elif len(filed) > 1 and inside(filed, list(said)):
            doc['_quiet'] = 'files'
    except Exception:  # noqa: BLE001 — both are read, as before
        pass


def _by_the_rules(doc):
    """1D43 · a PDF with tables is read in more ways than one: by where its words stand, as always; by the lines of its tables; and by what
    stands close together (page_grid). Another way is taken only when it proves as much as the first and
      · says the names of the fees from their beginning ("base rate, subject to space" was the last line of "Ocean freight from port …"), or
      · leaves nothing odd that the first one has (2,50 containers, a quantity for a price), or
      · reads more: a price, a unit, one figure less left open.
    doc remembers which."""
    pages = list(doc.get('pages') or []) + [p for s in doc.get('sources') or [] for p in s.get('pages') or []]
    kinds = [k for k in ('ruled', 'near') if any(p.get(k) for p in pages)]
    if '_ruled' in doc or not kinds:
        return
    import difflib
    import ai_quote_read
    import quote_loads
    flat = lambda t: re.sub(r'\W', '', str(t or '').lower())      # noqa: E731

    def way(kind):
        d = {**doc, '_ruled': kind}
        got = reading(d)
        rec = ai_quote_read.reconcile(ai_quote_read.record_from(got))
        priced = [l for l in rec.get('lines') or [] if l.get('rate')]
        return {'exact': bool(exact(rec)), 'open': len(left_over(d['_words'], rec)), 'n': len(priced), 'units': sum(1 for l in priced if l.get('uom') not in ('SHPT', '', None)),
                'odd': sum(1 for l in priced if l.get('uom') in ('CONT', 'BL', 'SET', 'TRIP', 'SHPT', 'LOT') and l.get('qty') and abs(l['qty'] - round(l['qty'])) > .001),
                'times': [(float(l['rate']), float(l['qty'])) for l in priced if (l.get('qty') or 1) > 1], 'trips': quote_loads.named_places(rec) if got.get('lorry') else 0, 'lorry': bool(got.get('lorry')),
                'rates': sorted(round(float(l['rate']), 2) for l in priced), 'named': [(round(float(l['rate']), 2), flat(l.get('type'))) for l in priced]}

    def better(b, a):
        left, names = list(b['rates']), list(b['named'])
        whole = [round(r * q, 2) for r, q in b['times']]
        one = sum(1 for r in a['rates'] if r not in b['rates'] and r in whole)      # "15,000.06" for three was read as the price of one
        kept = all(r in left and (left.remove(r) or True) for r in a['rates'] if not (one and r not in b['rates'] and r in whole))
        cut = lost = 0                                                # names of a that begin in the middle of b's; names b does not have
        for r, n in a['named']:
            same = [x for x in names if x[0] == r]
            hit = next((x for x in same if x[1] == n), None) or next((x for x in same if n and n in x[1]), None) \
                or max(same, key=lambda x: difflib.SequenceMatcher(None, n, x[1]).ratio(), default=None)
            if hit is None or n and n not in hit[1] and difflib.SequenceMatcher(None, n, hit[1]).find_longest_match(0, len(n), 0, len(hit[1])).size < .4 * len(n):
                lost += 1
                continue
            names.remove(hit)
            cut += hit[1] != n and not hit[1].startswith(n[:8])
        if b['exact'] < a['exact']:
            return False
        if a['lorry'] and not b['lorry'] and all(r < 30 for r in b['rates'] if r not in a['rates']):      # 1D45: "3 ton" of a row without a price is no fee more
            return False
        if b['trips'] != a['trips'] and b['rates'] == a['rates'] and b['open'] <= a['open']:      # 1D45: the lorries of a list with the place each of them goes to
            return b['trips'] > a['trips']
        if b['lorry'] != a['lorry'] and b['rates'] == a['rates'] and b['open'] <= a['open']:      # … and with their sizes, not "Transport charges from Subang Jaya,"
            return b['lorry']
        if b['odd'] < a['odd'] and b['open'] <= a['open'] and b['n'] >= a['n']:
            return True
        if one and kept and b['odd'] <= a['odd'] and b['open'] <= a['open'] and b['n'] >= a['n']:
            return True
        if b['exact'] and b['odd'] <= a['odd'] and (not a['exact'] or b['n'] >= a['n'] and b['open'] < a['open']):
            return True
        return kept and b['open'] <= a['open'] and b['units'] >= a['units'] and b['odd'] <= a['odd'] and (
            b['n'] > a['n'] and len({n for _r, n in b['named']}) > len({n for _r, n in a['named']}) or b['open'] < a['open'] or b['units'] > a['units'] and b['n'] == a['n'] or cut >= max(1, lost) and b['n'] == a['n'])
    doc['_ruled'] = ''
    try:
        best_ = way('')
        for k in kinds:
            new = way(k)
            if better(new, best_):
                best_, doc['_ruled'] = new, k
    except Exception:  # noqa: BLE001 — the first way stands
        doc['_ruled'] = ''


def _all_scan(blob):
    """1D44 · a PDF whose first pages are pictures without a word: it has no text of its own to look at. A bundle of 45 scanned pages was read by
    Tesseract for a minute and a quarter here, only to be told that — and then it was sent to Claude as it would have been at once."""
    if blob[:4] != b'%PDF':
        return False
    try:
        import pymupdf as fitz
        import page_image
        with _turn(), fitz.open(stream=blob, filetype='pdf') as pdf:
            first = [pdf[i] for i in range(min(3, len(pdf)))]
            return len(first) > 2 and all(not p.get_text('text').strip() and page_image.scanned(p) for p in first)
    except Exception:  # noqa: BLE001 — looked at as before
        return False


def exact_look(blob, name=''):
    """1D08 · a file with its own text (Excel, a typed PDF, an e-mail) as the second reader of Claude's answer: its rows are exact.
    → {'look': as second_look, 'mine': the system's own fees, 'text'} — or None when a page of it is a picture."""
    import supplier_document_import as sdi
    if str(name).lower().endswith('.txt'):
        doc = {'body': blob.decode('utf-8', 'replace'), 'pages': []}
    else:
        if _all_scan(blob):
            return None
        with _turn():
            doc = sdi.extract(blob, name, store=False, with_pages=True, ai=False)
    pages = list(doc.get('pages') or []) + [p for s in doc.get('sources') or [] for p in s.get('pages') or []]
    if any(p.get('ocr') for p in pages) or not pages and not (doc.get('body') or '').strip():
        return None
    _by_the_rules(doc)
    _said_twice(doc)
    rows, text = [], []
    for r in rows_of(doc):
        text.append(r.text)
        am = _row_figures(r)
        words = [c['t'] for c in r.cells if re.search(r'[A-Za-z]{2}', c['t'])]
        rows.append((' '.join(words[:1] + [w for w in words[1:] if not _UNIT_CELL.fullmatch(w.strip())]), am))
    import ai_quote_read
    mine = ai_quote_read.reconcile(ai_quote_read.record_from(reading(doc)))
    return {'look': {'rows': _sizes_below(rows), 'maybe': {}, 'blur': False}, 'mine': mine, 'text': '\n'.join(text), 'doc': doc}


def _pairs(seen, rec):
    """1D24 · the fees of Claude's reading beside the system's own of the same file, line by line: the same fee (its name without the
    container size, and the size) at the same price are a pair. What is left on both sides is paired by name: the same fee with another
    price, or the price under another size. → (pairs, [(line, own line)] that differ, the system's own lines with nothing beside them)."""
    import difflib
    import quote_loads as QL

    def words(l):
        t = str(l.get('type') or '')[:160]
        for rx, w in _LETTERS:
            t = rx.sub(w, t)
        t = QL._ONE.sub(lambda m: m.group(1) + ' ' if m.group(3) or m.group(4) else m.group(0), QL._GP_HC.sub(' ', t))
        return re.findall(r'[a-z0-9]{2,}', re.sub(r'\b[lf]cl\b|\bper\b.*$', ' ', t, flags=_F).lower())

    def load(l):
        t = str(l.get('type') or '')
        b = {'40GP' if x == '40' else x for x in QL.boxes(t + ' ' + str(l.get('uom') or ''))} | {'%gT' % float(x) for x in QL._TONS.findall(t)}
        return b or ({'LCL'} if re.search(r'\blcl\b', t, _F) else set())
    alike = lambda w, v: w == v or min(len(w), len(v)) >= 4 and (w.startswith(v) or v.startswith(w) or difflib.SequenceMatcher(None, w, v).ratio() >= .84)

    def near(x, y):
        """(the larger share of one name's words found in the other, both shares together)"""
        if not x or not y:
            return 0.0, 0.0
        p, q = sum(1 for w in x if any(alike(w, v) for v in y)) / len(x), sum(1 for w in y if any(alike(w, v) for v in x)) / len(y)
        return max(p, q), p + q
    L = [(l, words(l), load(l)) for l in rec.get('lines') or [] if l.get('rate')]
    M = [(m, words(m), load(m)) for m in seen['mine'].get('lines') or [] if m.get('rate')]
    price = lambda l, m: (abs(l['rate'] - m['rate']) < .006 if '%' in (l.get('uom'), m.get('uom')) else bool(set(_amounts_of({**l, 'min': None})) & set(_amounts_of({**m, 'min': None}))))
    sim = {(i, j): near(x[1], y[1]) for i, x in enumerate(L) for j, y in enumerate(M)}
    fits = lambda x, y: not x[2] or not y[2] or bool(x[2] & y[2])
    pairs, li, mj = [], set(), set()
    for i, j in sorted((k for k, v in sim.items() if v[0] >= .75 and fits(L[k[0]], M[k[1]]) and price(L[k[0]][0], M[k[1]][0])), key=lambda k: (-sim[k][1], abs(k[0] - k[1]))):
        x, y = L[i], M[j]
        # one line for a price that is the same under every size covers all of them (on either side)
        if (i in li and (x[2] or not y[2])) or (j in mj and (y[2] or not x[2])):
            continue
        li.add(i)
        mj.add(j)
        pairs.append((x[0], y[0]))
    differ = []
    left = sorted(((sim[i, j], i, j) for i in range(len(L)) for j in range(len(M)) if i not in li and j not in mj and sim[i, j][0] >= .75 and sim[i, j][1] >= 1.2),
                  key=lambda k: (-k[0][1], not (L[k[1]][2] == M[k[2]][2]), not fits(L[k[1]], M[k[2]]), abs(k[1] - k[2])))
    gone, took = set(), set()
    for _, i, j in left:
        if i in gone or j in took:
            continue
        gone.add(i)
        took.add(j)
        differ.append((L[i][0], M[j][0]))
    return pairs, differ, [y[0] for j, y in enumerate(M) if j not in mj and j not in took]


def _mine_of(look):
    """The system's own reading of the rows a second look at a scan gave (worked out once), or None."""
    if 'mine' not in look:
        look['mine'] = None
        if look.get('doc'):
            try:
                import ai_quote_read
                look['mine'] = ai_quote_read.reconcile(ai_quote_read.record_from(reading(look['doc'])))
            except Exception:  # noqa: BLE001 — a check only
                pass
    return look['mine']


def crossed(look, rec):
    """1D24 · the line-by-line comparison (_pairs) for a scan: prices that changed places between two fees, two sizes or two ports, and a
    line of the table that is in none of the fees. A figure the second reader itself reads wrongly says nothing here: a price counts
    only when it stands on another line of the same table. → ([{'amount', 'text', 'other'}], [{'amount', 'text'}])"""
    mine = _mine_of(look) if look else None
    lines = [l for l in rec.get('lines') or [] if l.get('rate')]
    if not mine or not lines:
        return [], []
    pairs, differ, alone = _pairs({'mine': mine}, rec)
    if len(pairs) < max(1, .5 * len(lines)) and not (len(pairs) + len(differ) >= .8 * len(lines) and len(lines) <= 4):
        return [], []
    fig, near = (lambda v: format(v, ',.2f')), (lambda a, b: abs(a - b) < .006)
    turned = [(l, m) for l, m in differ if any(near(l['rate'], y['rate']) for x, y in differ if x is not l) and any(near(m['rate'], x['rate']) for x, y in differ if x is not l)]
    known = {v for l in rec.get('lines') or [] for v in _amounts_of(l)} | {round(abs(v), 2) for v in (rec.get('quotedTotal') or {}).values() if isinstance(v, (int, float))}
    out = [] if exact(rec) else [{'amount': fig(m['rate']), 'text': str(m.get('type') or '')[:80]} for m in alone
                                 if m.get('uom') != '%' and m['rate'] >= 5 and not known & set(_amounts_of(m)) and len(re.findall(r'[A-Za-z]{3,}', str(m.get('type') or ''))) and not _ADDRESS_LINE.search(str(m.get('type') or ''))]
    return [{'amount': fig(l['rate']), 'text': str(l.get('type') or '')[:80], 'other': [fig(m['rate'])]} for l, m in turned][:12], out[:6]


def apart(seen, rec):
    """1D08 · what Claude read differently from a file with its own text: a price beside another fee's name, two prices that changed
    places, a currency or a basis (per CBM / per shipment) the table does not give → [{'amount', 'text', 'other'}]. 1D24: line by line
    against the system's own reading (_pairs) — two prices that changed places in a table of ports, or between two sizes, went by unsaid."""
    look, mine = seen['look'], seen['mine']
    fig, name = (lambda v: format(v, ',.2f')), (lambda l: str(l.get('type') or '')[:80])
    pairs, differ, _ = _pairs(seen, rec)
    sure = {(name(l), fig(l['rate'])) for l, _ in pairs}
    # a long description over several rows has other figures beside it: the system's own reading of the table says the same price
    out = [x for x in against(look, rec) or swapped(look, rec) if (x['text'], x['amount']) not in sure]
    said = {(x['text'], x['amount']) for x in out}
    # the same fee with another price in the system's reading: not when only Claude's comes to the printed total, or it could read little of the file
    if not (exact(rec) and not exact(mine)) and len(pairs) >= max(1, .4 * (len(pairs) + len(differ))):
        import quote_loads as QL
        for l, m in differ:
            if (name(l), fig(l['rate'])) in said:
                continue
            size = [QL.name('40FT' if b == '40GP' else b) for b in (QL.boxes(m.get('type')) or ['40GP'])[:1] if QL.boxes(m.get('type'))]
            out.append({'amount': fig(l['rate']), 'text': name(l), 'other': [fig(m['rate']) if abs(m['rate'] - l['rate']) >= .006 or not size else 'for ' + size[0]]})
            said.add((name(l), fig(l['rate'])))
    for l, _ in pairs:
        if (name(l), fig(l['rate'])) in said:
            continue
        same = [m for k, m in pairs if k is l]
        cur, unit = {m.get('currency') or 'MYR' for m in same}, {str(m.get('uom') or '').upper() for m in same}
        have = str(l.get('uom') or '').upper()
        if (l.get('currency') or 'MYR') not in cur:
            out.append({'amount': fig(l['rate']), 'text': name(l), 'other': [sorted(cur)[0] + ' ' + fig(l['rate'])]})
        elif ((have in _BY_CARGO) != any(u in _BY_CARGO for u in unit) and len({u in _BY_CARGO for u in unit}) == 1 or (have == '%') != ('%' in unit)):
            out.append({'amount': fig(l['rate']), 'text': name(l), 'other': ['per ' + UNIT_WORDS.get(sorted(unit)[0], sorted(unit)[0].lower())]})
    return out[:12]


def _dates_in(text):
    """1D24 · every date printed in a text, as YYYY-MM-DD: a numeric one day first — month first too when the paper writes one that can only be so."""
    out, t = set(), re.sub(r'\s+', ' ', str(text or ''))
    num = [tuple(int(x) for x in m.groups()) for m in re.finditer(r'(?<![\d/.-])(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?![\d/])', t)]
    american = any(a <= 12 < b <= 31 for a, b, _ in num)
    for a, b, y in num:
        out |= {iso_date('%d/%d/%d' % (a, b, y))} | ({iso_date('%d/%d/%d' % (b, a, y))} if american else set())
    out |= {iso_date(m.group(0)) for m in re.finditer(r'(?<!\d)\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?!\d)', t)}
    out |= {iso_date(m.group(0)) for m in re.finditer(r'(?<!\d)\d{1,2}(?:st|nd|rd|th)?[\s\-/.]{0,3}[A-Za-z]{3,9}\.?[\s\-/.,]{0,3}(?:\d{4}|\d{2})(?!\d)', t, _F)}
    out |= {iso_date(m.group(0)) for m in re.finditer(r'\b[A-Za-z]{3,9}\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b', t, _F)}
    return out - {''}


def head_apart(seen, rec, name=''):
    """1D24 · the head of a quotation as Claude read it, held against the file's own text: the number, the date, the validity, the way
    it goes. → (what is put right: {field: value} — Claude's stands nowhere in the file and the one beside its label does —, what is
    to be checked: {field: [the other reading]})."""
    mine, text = seen['mine'], seen['text'] or ''
    flat = lambda t: re.sub(r'[^A-Z0-9]', '', str(t or '').upper())
    fix, odd, all_ = {}, {}, flat(text) + ' ' + flat(re.sub(r'\.\w{2,5}$', '', str(name or '')))
    a, b = flat(rec.get('quoteRef')), flat(mine.get('quoteRef'))
    if not a and b:
        fix['quoteRef'] = mine['quoteRef']
    elif a and a not in all_:
        if b and b in all_:
            fix['quoteRef'] = mine['quoteRef']
        elif len(a) >= 4 and text:
            odd['quoteRef'] = []
    elif a and b and a not in b and b not in a:
        odd['quoteRef'] = [mine['quoteRef']]
    dates = _dates_in(text)
    x, y = rec.get('quoteDate') or '', mine.get('quoteDate') or ''
    if x != y and y and (not x or x not in dates and y in dates):
        fix['quoteDate'] = y
    elif x and dates and x not in dates and x != y:
        odd['quoteDate'] = [y] if y else []
    x, y = rec.get('validUntil') or '', mine.get('validUntil') or ''
    if x != y and y:
        if not x or x not in dates and y in dates:
            fix['validUntil'] = y
        elif not (x in dates and y not in dates) and not (rec.get('validityCounted') and 'quoteDate' in fix):
            odd['validUntil'] = [y]
    elif x and not y and x not in dates and not re.search(r'\b(?:valid\w*|expir\w*|sah\b|until|till|sehingga|hingga|effective)', text, _F):
        odd['validUntil'] = []
    words = lambda t: {w for w in re.findall(r'[a-z]{4,}', str(t or '').lower())} - {'port', 'city', 'malaysia', 'from', 'boilermech'}
    o, d, mo, md = (words(r.get(k)) for r, k in ((rec, 'origin'), (rec, 'destination'), (mine, 'origin'), (mine, 'destination')))
    if o & md and d & mo and not o & mo and not d & md:
        odd['route'] = [f"{mine['origin']} \u2192 {mine['destination']}"]
    p, q = rec.get('sstPercent'), mine.get('sstPercent')
    if p and q and abs(p - q) > .01 and not exact(rec):
        odd['sstPercent'] = ['%g' % q]
    return fix, odd


def beside(seen, rec):
    """1D24 · the minimum charge printed beside a fee that Claude gives without it, or with another one: taken from the table (the same fee
    at the same price in both readings) → what was put right, in words."""
    said = []
    for l, m in _pairs(seen, rec)[0]:
        if m.get('min') and str(l.get('uom') or '').upper() in _BY_CARGO and str(m.get('uom') or '').upper() in _BY_CARGO and abs((l.get('min') or 0) - m['min']) > .011:
            l['min'] = m['min']
            said.append(f"{l['type']}: minimum {m['min']:,.2f} (printed beside it)")
    return said


def invented(seen, rec):
    """1D24 · fees with a price that is printed, but for another fee: more fees at RM 275.00 than times 275.00 stands in the file."""
    import quote_loads as QL
    text = seen['text'] or ''
    if not text or exact(rec):
        return []
    nums, low = {}, re.sub(r'[^a-z0-9]+', ' ', text.lower())
    for x in re.findall(r'(?<![\d.])\d+(?:\.\d+)?', re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)):
        nums[round(float(x), 2)] = nums.get(round(float(x), 2), 0) + 1
    paired = {id(l) for l, _ in _pairs(seen, rec)[0]}
    by = {}
    for l in rec.get('lines') or []:
        if l.get('rate') and l.get('uom') != '%':
            by.setdefault(round(abs(l['rate']), 2), []).append(l)
    out = []
    for v, ls in by.items():
        names = {_fee_key(l.get('type'))[0] for l in ls}
        if not nums.get(v) or len(names) <= nums[v]:
            continue
        for l in ls:
            w = re.findall(r'[a-z0-9]{3,}', re.sub(QL._ONE, ' ', str(l.get('type') or '')).lower())
            if id(l) not in paired and w and sum(1 for x in w if re.search(r'\b' + x, low)) < .6 * len(w):
                out.append(str(l.get('type') or '')[:80])
    return out[:6]


def left_out(seen, rec):
    """1D08 · a fee of a file with its own text that is in none of Claude's lines (a row of the table skipped) → [{'amount', 'text'}]."""
    mine = seen['mine']
    if exact(rec) and not exact(mine) or mine.get('lump') != rec.get('lump'):
        return []
    free = [l for l in rec.get('lines') or []]
    out, later = [], []
    for m in [m for m in mine.get('lines') or [] if m.get('rate')]:
        v = {round(abs(m['rate']), 2)}
        fits = [l for l in free if v & set(_amounts_of(l)) or l.get('uom') == '%' and l.get('rate') == m['rate']]
        best_ = max(fits, key=lambda l: _alike_words(m.get('type'), l.get('type')), default=None)
        if best_ is not None and _alike_words(m.get('type'), best_.get('type')) >= .5:
            free = [l for l in free if l is not best_]
        else:
            later.append((m, v))
    import quote_loads as QL
    for m, v in later:
        # 1D24: "Seal fee | 50 | 50 | 50" under 20', 40' and 40HC given as one line "Seal fee 50 per container": all three are in it
        if (QL.boxes(m.get('type')) or re.search(r'\blcl\b', str(m.get('type') or ''), _F)) and any(
                v & set(_amounts_of(l)) and (l.get('currency') or 'MYR') == (m.get('currency') or 'MYR') and not QL.boxes(l.get('type')) and _fee_key(l.get('type'))[0] == re.sub('lcl$', '', _fee_key(m.get('type'))[0])
                for l in rec.get('lines') or []):
            continue
        fit = next((l for l in free if v & set(_amounts_of(l)) or l.get('rate') == m['rate']), None)
        if fit is not None:
            free = [l for l in free if l is not fit]
            continue
        if any(_alike_words(m.get('type'), l.get('type')) >= .75 and str(m.get('type'))[:80] != '' for l in free):
            continue                                                # the fee is there with another price: said by apart()
        cur = {'MYR': 'RM'}.get(m.get('currency') or 'MYR', m.get('currency'))
        out.append({'amount': cur + ' ' + format(m['rate'], ',.2f') if m.get('uom') != '%' else '%g%%' % m['rate'], 'text': str(m.get('type') or '')[:80]})
    return out[:8]


UNIT_WORDS = {'CBM': 'CBM', 'W/M': 'W/M', 'KG': 'kg', 'TON': 'ton', 'SHPT': 'shipment', 'BL': 'B/L', 'CONT': 'container', 'LOT': 'lump sum', 'TXN': 'transaction', '%': '%'}


def swapped(look, rec):
    """1D08 · two fees whose prices changed places: the printed total proves nothing about them (their sum is the same). Said only when
    the second reader saw each price on the other fee's line → [{'amount', 'text', 'other'}]."""
    if not look:
        return []
    lines = [l for l in rec.get('lines') or [] if l.get('rate') and l.get('uom') != '%']
    at = []
    for l in lines:
        same = _own_rows(l, [x for x in look['rows'] if x[0] and x[1]])[0]
        at.append(set().union(*same) if same else set())
    own = [set(_amounts_of(l)) for l in lines]
    out = []
    for i, l in enumerate(lines):
        if not at[i] or own[i] & at[i]:
            continue
        j = next((j for j in range(len(lines)) if j != i and at[j] and not own[j] & at[j] and own[i] & at[j] and any(own[k] & at[i] for k in range(len(lines)) if k != i)), None)
        if j is not None:
            out.append({'amount': format(l['rate'], ',.2f'), 'text': str(l.get('type') or '')[:80], 'other': [format(v, ',.2f') for v in sorted((v for v in at[i] if any(v in o for o in own)), reverse=True)[:2]]})
    return out[:12]


def other_basis(look, rec):
    """1D08 · fees read per CBM where the scan has "/shpt" beside the price (or the other way round), or in ringgit where it has "USD"."""
    import quote_records as R
    if not look or exact(rec):
        return []
    out = []
    for l in rec.get('lines') or []:
        if not l.get('rate') or l.get('uom') == '%':
            continue
        name, own = str(l.get('type') or '')[:80], set(_amounts_of(l))
        rows = [x for x in look.get('units') or [] if own & x[1] and _alike_words(name, x[0]) >= .75]
        if len(rows) != 1:
            continue
        curs = {w.upper().replace('RM', 'MYR') for w in rows[0][2] if re.fullmatch(r'rm|myr|usd|sgd', w, _F)}
        per = {'CONT' if re.match(r'\W*(?:per\s*)?(?:20|40|45)', w, _F) else R.unit(w) for w in rows[0][2] if not re.fullmatch(r'rm|myr|usd|sgd', w, _F)}
        have, lorry = str(l.get('uom') or '').upper(), re.search(r'\b(?:lorry|truck|trailer|transport\w*|haulage|delivery|crane|forklift)\b', name, _F)
        if len(curs) == 1 and (l.get('currency') or 'MYR') not in curs:
            out.append({'amount': format(l['rate'], ',.2f'), 'text': name, 'other': [next(iter(curs)) + ' ' + format(l['rate'], ',.2f')]})
        elif len(per) == 1 and not (lorry and 'TON' in per | {have}):
            u = next(iter(per))
            if u == 'CONT' and re.search(r'\blcl\b', name, _F):
                continue                                                  # 1D24: "per container" stands beside the prices of the containers; the one under LCL is per CBM
            if u in UNIT_KNOWN and have in UNIT_KNOWN and (u in _BY_CARGO) != (have in _BY_CARGO):
                out.append({'amount': format(l['rate'], ',.2f'), 'text': name, 'other': ['per ' + UNIT_WORDS.get(u, u.lower())]})
    return out[:8]


UNIT_KNOWN = _BY_CARGO | {'SHPT', 'SET', 'BL', 'CONT', 'TRIP', 'LOT', 'UNIT', 'TXN', 'DAY', 'HOUR'}


def uncounted(look, rec):
    """1D08 · the fees the printed total says nothing about ("if incurred", an alternative): compared with the second reader although the
    rest adds up → (prices read differently, such fees it saw that are in no line)."""
    if not look:
        return [], []
    open_ = {**rec, 'check': {}}
    names = {str(l.get('type') or '')[:80] for l in rec.get('lines') or [] if l.get('rate') and (l.get('cond') or l.get('alt'))}
    return ([x for x in against(look, open_) if x['text'] in names and x.get('other')],
            [x for x in missed(look, open_) if re.search(r'\bif\b.{0,12}\b(?:incur|requir|appl|any|need)|\boptional\b|jika\s+(?:perlu|ada)', x['text'], _F)])


def missed(look, rec):
    """Fees the second reader saw whose price is in none of the fees read: [{'amount', 'text'}] — a line that was skipped."""
    if not look or exact(rec):
        return []
    import quote_kinds
    known = set()
    for l in rec.get('lines') or []:
        known |= set(_amounts_of(l))
        for f in QP._amounts(str(l.get('note') or '') + ' ' + str(l.get('type') or '')):
            known.add(round(abs(f['v']), 2))
        c = rec.get('cargo') or {}
        known |= {round((l.get('rate') or 0) * v, 2) for v in (c.get('cbm') or 0, (c.get('kg') or 0) / 1000, c.get('kg') or 0)}
    for v in (rec.get('quotedTotal') or {}).values():
        if isinstance(v, (int, float)):
            known.add(round(abs(v), 2))
    out = []
    for name, am in look['rows']:
        real = [v for v in am if v >= 5]
        if not name or not real or TOTAL_RX.search(name) or SKIP_RX.search(name) or _TAX_LINE.match(name):
            continue
        if not re.search(r'[A-Za-z]{2}', re.sub(r'(?i)\b(?:rm|myr|usd|sgd|per|cntr|container)s?\b', '', _unsized(name)[0])):
            continue                                                       # 1D24: the row of the sizes under a heading ("20'GP | 40'HQ")
        # 1D24: "Lot 7, Jalan Pelabuhan …, 42000 Port Klang" on a letterhead is no charge of 7.00 for the port
        if _ADDRESS_LINE.search(name) and all(re.search(r'(?<![\d.,])%d(?![\d]|[.,]\d)' % v, name) for v in real if v == int(v)) and all(v == int(v) for v in real) \
                and not re.search(r'\b(?:rm|myr|usd|sgd)\b', name, _F):
            continue
        # "12.35 CBM" is about the cargo; "Unstuffing Charges MYR 50.00 CBM" is a charge
        fee = quote_kinds.kind({'type': name}) != 'other' and re.search(r'\b(?:MYR|RM|USD|SGD|charges?|fees?|freight|surcharges?|handling|clearance)\b', name, re.I) and ':' not in name
        if INFO_RX.search(name) and not fee:
            continue
        word = re.findall(r'[a-z]{4,}', name.lower())      # 1D12: a stamp over the line left one word of it ("Ocean … 16")
        if len(word) == 1 and any(word[0] in str(l.get('type') or '').lower() for l in rec.get('lines') or []):
            continue
        if any(_alike_words(name, l.get('type')) >= .75 for l in rec.get('lines') or []) or quote_kinds.kind({'type': name}) == 'other':
            continue
        if any(v in known or look['maybe'].get(v, set()) & known for v in am):
            # its price is among the fees read: left out all the same when every fee with that price has a line of its own in the scan
            mine = [l for l in rec.get('lines') or [] if set(_amounts_of(l)) & {v for v in real}]
            if not mine or any(_alike_words(name, l.get('type')) >= .45 for l in rec.get('lines') or []) or \
                    not all(any(n2 != name and _alike_words(n2, l.get('type')) >= .75 and am2 & set(_amounts_of(l)) for n2, am2 in look['rows']) for l in mine):
                continue
        out.append({'amount': format(max(real), ',.2f'), 'text': name[:80]})
    return out[:6]


PDF_TURN = None          # the server's lock: the PDF library reads one document at a time (server.py sets it)


class _turn:
    def __enter__(self):
        self.lock = PDF_TURN
        self.held = bool(self.lock) and self.lock.acquire(timeout=60)

    def __exit__(self, *a):
        if self.held:
            self.lock.release()


def plain_text(blob, name=''):
    """The words of a quotation as they are in the file, quickly and without OCR ('' for a scan or a picture)."""
    try:
        if blob[:4] == b'%PDF':
            import fitz
            import page_cells
            with _turn(), fitz.open(stream=blob, filetype='pdf') as pdf:
                if any(len(p.get_text('text').strip()) >= 50 and not page_cells.genuine(p, p.get_text('text')) for p in list(pdf)[:30]):
                    return ''                                          # 1D03: a scanner's own reading under the picture is no exact text
                return '\n'.join(' '.join(b[4].split()) for p in list(pdf)[:30] for b in p.get_text('blocks', sort=True) if b[6] == 0)
        if str(name).lower().endswith('.txt'):
            return blob.decode('utf-8', 'replace')
        import eml_files
        if eml_files.is_mail(blob, name):
            m = eml_files.read(blob, name)
            return _latest_message(m.get('body') or '') if not m.get('attachments') else ''
    except Exception:  # noqa: BLE001 — a check only
        pass
    return ''


def read_text(text):
    """A quotation pasted as text (an e-mail, a chat message)."""
    t0 = time.time()
    import ai_quote_read
    raw = reading({'body': str(text or '')[:60000], 'pages': []})
    rec = ai_quote_read.reconcile(ai_quote_read.record_from(raw))
    rec['unread'] = left_over(_latest_message(str(text or '')), rec)
    rec['unread'] += [u for u in raw.get('_left') or [] if not any(u['amount'] == x['amount'] for x in rec['unread'])]
    return {'record': rec, 'readBy': 'text', 'prose': bool(raw.get('prose')), 'seconds': round(time.time() - t0, 2)}


def best(blob, name='', ai=True):
    """1D00 · the quotation read by the system, and by Claude when that leaves something open (nothing adds up to a printed
    total and a price is in no fee, or no fee was found; 1D07: a file with its own text whose every price is in a fee needs no
    second reader). Claude's reading is taken when it adds up, or when every price it
    gives is printed in the quotation and it leaves no more prices out than the system's."""
    txt = str(name).lower().endswith('.txt')
    if txt:
        mine = read_text(blob.decode('utf-8', 'replace'))
    else:
        import supplier_document_import as sdi
        with _turn():
            doc = sdi.extract(blob, name, store=False, with_pages=True)
            mine = read(blob, name, doc=doc)
    rec = mine['record']
    proven = lambda r: bool((r.get('check') or {}).get('ok') and (r.get('check') or {}).get('theirs') is not None) and (exact(r) or not mine.get('scan'))
    priced = [l for l in rec.get('lines') or [] if l.get('rate')]
    if proven(rec) or not ai or priced and (mine.get('prose') or not mine.get('scan')) and not rec.get('unread'):
        return mine
    # 1D38: a scan with no printed total, copied by the quick model: when Tesseract sees every price beside the same fee, two readers agree and
    # the strong model is not waited for (fifteen seconds and more, after the eight of the first)
    pages = [] if txt else [p for p in list(doc.get('pages') or []) + [p for x in doc.get('sources') or [] for p in x.get('pages') or []] if p.get('aiRead')]
    try:
        import ai_agent
        import ai_quote_read
        if pages and priced and not rec.get('unread') and not rec.get('unsure'):
            quick = quick_look([ai_quote_read._picture(b) for b in ai_quote_read._blocks_for(blob, name) if b.get('type') == 'image'])
            if confirms(quick, rec):
                return {**mine, 'asked': True, 'twice': True}
        if not ai_quote_read.enabled() or ai_agent.paused():
            return mine
        got = ai_quote_read.read_saving(blob, name, later=bool(pages))     # 1D38: the first reader's copy is what it is compared with, not ten seconds of Tesseract
        if got.get('readBy') == 'text':
            return {**mine, 'asked': True}
    except Exception:  # noqa: BLE001 — the system's reading stands
        return mine
    mine['asked'] = True                       # 1D10: Claude has read this file: the page does not ask it a second time in another way
    r2 = got.get('record') or {}
    if got.get('later') and pages and not exact(r2):
        bad, gone = ai_quote_read._compared(_look_of(rows_of({'pages': pages}), pages, doc), None, r2)
        if bad:
            r2['unsure'] = bad
        if gone:
            r2['unread'] = gone
    if not [l for l in r2.get('lines') or [] if l.get('rate')]:
        return mine
    if proven(r2) or not priced or not r2.get('unprinted') and len(r2.get('unread') or []) <= len(rec.get('unread') or []):
        return {**mine, 'record': r2, 'readBy': 'ai', 'model': got.get('model')}
    return mine


def quote_project_clean(v):
    import quote_project
    return quote_project.clean(v)


def project_said(doc, name=''):
    """1D63 · our project number, wherever the paper, its subject or the name of its file has it"""
    import quote_project
    doc = doc or {}
    return quote_project.find(doc.get('_words') or doc.get('body') or '', doc.get('subject'), [name, (doc.get('source') or {}).get('name'), *[(s.get('source') or {}).get('name') or s.get('name') for s in doc.get('sources') or [] if isinstance(s, dict)]])


def read(blob, name='', doc=None):
    """{'record': a quote record draft read from the text (nothing stored), 'sha', 'readBy': 'text', 'seconds'}. doc (1D10): its pages,
    when they were read already."""
    import ai_quote_read
    import supplier_document_import as sdi
    t0 = time.time()
    if doc is None:
        import quote_pages
        was, quote_pages.ONCE.on = getattr(quote_pages.ONCE, 'on', False), True      # 1D44: the page's other readings are for the workbench: made (and dropped) here, two seconds a page
        try:
            doc = sdi.extract(blob, name, store=False, with_pages=True)
        finally:
            quote_pages.ONCE.on = was
    _by_the_rules(doc)
    _said_twice(doc)
    raw = reading(doc)
    scan = any(p.get('ocr') for p in list(doc.get('pages') or []) + [p for s in doc.get('sources') or [] for p in s.get('pages') or []])
    marks = by_amount(raw) if scan else []
    rec = ai_quote_read.reconcile(ai_quote_read.record_from(raw))
    if scan and not exact(rec):
        rec = by_total(raw, doc, rec) or rec
    if not (rec.get('check') or {}).get('ok') or (rec.get('check') or {}).get('theirs') is None or scan and not exact(rec):
        rec['unread'] = left_over(doc['_words'], rec)       # 1D00: a price in no fee is shown, not lost
        rec['unread'] += [u for u in raw.get('_left') or [] if not any(u['amount'] == x['amount'] for x in rec['unread'])]
        said = scan_doubts(doc, rec, {(re.sub(r'\s+', ' ', str(l.get('description') or '')).strip()[:200], l.get('rate')) for l in raw.get('lines') or [] if l.get('_agrees')})
        said += [m for m in marks if not any(m['text'][:40] == x['text'][:40] for x in said)]
        said = [{'amount': 'no price', 'text': re.sub(r'\s+', ' ', str(l.get('description') or '')).strip()[:80], 'other': []} for l in raw.get('lines') or [] if l.get('_garbled')] + [{'amount': format(l['rate'], ',.2f'), 'text': re.sub(r'\s+', ' ', str(l.get('description') or '')).strip()[:80], 'other': []} for l in raw.get('lines') or [] if l.get('_nosize')] + said
        said = [x for n, x in enumerate(said) if x['amount'] == 'no price' or not any((x['amount'], x['text']) == (y['amount'], y['text']) and not x['other'] for y in said[:n])]      # 1D45: one mark for one doubt
        if said:
            rec['unsure'] = said[:12]
        if any(p.get('blur') for p in list(doc.get('pages') or []) + [p for x in doc.get('sources') or [] for p in x.get('pages') or []]):
            rec['blur'] = True
    elif scan:
        said = scan_doubts(doc, rec, {(re.sub(r'\s+', ' ', str(l.get('description') or '')).strip()[:200], l.get('rate')) for l in raw.get('lines') or [] if l.get('_agrees')})
        if said:
            rec['unsure'] = said
    import quote_lorry
    quote_lorry.name_the_lorry(rec, doc.get('_words'))
    rec['project'] = project_said(doc, name) or quote_project_clean(rec.get('project'))      # 1D63 · 1D64: a number, never an address
    if scan and rec.get('quoteRef'):
        other = ref_doubt(doc, rec['quoteRef'])
        if other:
            rec['refOther'] = other                                          # the quotation's number, read in more than one way
    return {'record': rec, 'sha': hashlib.sha256(blob).hexdigest(), 'readBy': 'text', 'prose': bool(raw.get('prose')), 'scan': scan, 'seconds': round(time.time() - t0, 2)}
