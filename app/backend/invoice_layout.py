"""BoilerMech 1D03 · an invoice read by its layout: what stands beside or under a label, and the columns of its table.

The scanner's own rules (invoice_scanner.py) know the usual suppliers. Any other invoice was read as lines of text, where
"Invoice No.   Terms" above "P099741   30 days" has lost what belongs to what — so the number came out as the word "Terms", a
project number or a postcode. Here the page is read with its rows and columns (page_cells.py):

  header(rows)   the invoice number and date by their labels — beside or under them; every other label (terms, due date, PO,
                 job, customer code, registration number …) owns its own value, so none of those can be taken instead
  issuer(rows)   the company that prints the invoice, its whole name
  table(rows)    the charges by the columns of the table's own heading: quantity, unit, price, amount, tax, total
  totals(rows)   before tax, tax, total, discount, rounding — and the amount in words

and proved the way a person checks an invoice: quantity × price = amount on every line, amount + tax = total, the lines add up
to the printed total, the total is the amount in words. One figure misread by the scan is put right only when two of these
independently say the same figure; what cannot be proved is said (doubts), never kept quiet.

read(rows, today) → {no, date, supplier, rows, net, sst, gross, …, proved, doubts}. Pure functions; synthetic examples only."""
import datetime
import re

_F = re.I
# ── small helpers ───────────────────────────────────────────────────────────────────────────────────────────
MONTHS = {'jan': 1, 'feb': 2, 'mac': 3, 'mar': 3, 'apr': 4, 'mei': 5, 'may': 5, 'jun': 6, 'jul': 7, 'ogo': 8, 'aug': 8, 'sep': 9,
          'okt': 10, 'oct': 10, 'nov': 11, 'dis': 12, 'dec': 12}
_MW = r'(?:jan(?:uar[yi])?|feb(?:ruar[yi])?|mac|mar(?:ch)?|apr(?:il)?|mei|may|june?|jun|jula?i?|july|ogos?|aug(?:ust)?|sept?(?:ember)?|okt(?:ober)?|oct(?:ober)?|nov(?:ember)?|dis(?:ember)?|dec(?:ember)?)'
_D1 = re.compile(r'(?<![\w/.\-])(?P<d>\d{1,2})\s?(?:st|nd|rd|th)?\s?(?P<s>[-/.,\s])\s?(?P<m>' + _MW + r'|\d{1,2})\.?\s?[-/.,\s]\s?(?P<y>(?:19|20)\d{2}|\d{2})(?![\w/])(?![.\-]\d)', _F)
_D2 = re.compile(r'(?<![\w/.\-])(?P<y>20\d{2})\s?[-/.]\s?(?P<m>\d{1,2})\s?[-/.]\s?(?P<d>\d{1,2})(?![\w/])(?![.\-]\d)')
_D3 = re.compile(r'(?<![\w/.\-])(?P<m>' + _MW + r')\.?\s?[-/.\s]?\s?(?P<d>\d{1,2})\s?(?:st|nd|rd|th)?\s?[,\-/.\s]\s?(?P<y>20\d{2})(?!\w)', _F)
_D4 = re.compile(r'(?<![\w/.\-])(?P<d>\d{2})(?P<m>' + _MW + r')(?P<y>20\d{2}|\d{2})(?![\w/])', _F)
_LOOK = str.maketrans('OoQlLI|!iSsBZz', '00011111155822')


def find_dates(text):
    """[(date as dd/mm/yyyy, start, end)] of every whole date printed in the text."""
    text = str(text or '')
    out, taken = [], []
    for rx in (_D2, _D3, _D1, _D4):
        for m in rx.finditer(text):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            d, mo, y = int(m.group('d')), m.group('m'), int(m.group('y'))
            mo = MONTHS.get(mo[:3].lower()) if mo[:1].isalpha() else int(mo)
            if rx is _D1 and m.group('s').isspace() and not m.group('m')[:1].isalpha():
                continue                                                 # "20 12 2026": three numbers, not a date
            y += 2000 if y < 100 else 0
            if mo and mo > 12 >= d:                                     # month first (12/27/2026)
                d, mo = mo, d
            try:
                day = datetime.date(y, mo, d)
            except (ValueError, TypeError):
                continue
            if 1995 <= y <= 2099:
                out.append((day.strftime('%d/%m/%Y'), m.start(), m.end()))
                taken.append((m.start(), m.end()))
    return sorted(out, key=lambda x: x[1])


def scan_date(text):
    """find_dates, also through a scan's slips inside the figures (O for 0, l for 1) and a slash read as 1 or lost."""
    text = re.sub(r'(?<=\d[-/.]\d) (?=\d[-/.]\d{4}(?!\d))', '', str(text or ''))        # "26/1 1/2026", a figure standing apart
    got = find_dates(text)
    if got:
        return got[0][0]
    t = text
    m = re.search(r'(?<![\w])([0-9OoQlLI|!SsBZz]{1,2})\s?([-/.,])\s?([0-9OoQlLI|!SsBZz]{1,2}|' + _MW + r')\s?([-/.,])\s?([0-9OoQlLI|!SsBZz]{2,4})(?!\w)', t, _F)
    if m and len(re.findall(r'\d', m.group(0))) >= 4:
        mo = m.group(3) if m.group(3)[:3].lower() in MONTHS else m.group(3).translate(_LOOK)
        got = find_dates('%s/%s/%s' % (m.group(1).translate(_LOOK), mo, m.group(5).translate(_LOOK)))
        if got:
            return got[0][0]
    m = re.search(r'(?<!\d)([0-3]\d)[1lI/|.\-\s]?([01]\d)[1lI/|.\-\s]?(20[2-3]\d)(?!\d)', t)
    if m:
        got = find_dates('%s/%s/%s' % m.groups())
        if got:
            return got[0][0]
    return ''


def day_first(text):
    """(date, the other way it can be read): "04.21.2026" on a scan is month first, or — here the day is printed first — a month with a
    figure misread: 04/11/2026. The other way is '' when there is only one."""
    v = scan_date(text)
    m = _D1.search(str(text or ''))
    if v and m and not m.group('m')[:1].isalpha() and int(m.group('m')) > 12 >= int(m.group('d')) > 0:
        mo = m.group('m')[-1]
        for x in ('1' + mo, '0' + mo):
            if 1 <= int(x) <= 12:
                return '%02d/%s/%s' % (int(m.group('d')), x, v[-4:]), v
    return v, ''


def likely_date(day, today=None):
    """A date an invoice can carry: not years back, not months ahead."""
    try:
        d = datetime.datetime.strptime(str(day or ''), '%d/%m/%Y').date()
    except ValueError:
        return False
    today = today or datetime.date.today()
    return today - datetime.timedelta(days=4 * 366) <= d <= today + datetime.timedelta(days=62)


# ── labels ──────────────────────────────────────────────────────────────────────────────────────────────────
_INV = r'(?:[il1|!t\[]n[vy][o0q][il1|!t][cg][eco]s?|invois|inv)'
_NO = r'(?:n[o0]s?|num(?:ber)?|nombor|nbr|nr|#|id|ref(?:erence)?(?:\s*n[o0])?|bil(?:angan)?|code)'
_LABELS = [
    # (type, strength, pattern)
    ('no', 100, r'(?:(?:service\s+|sales\s+)?tax\s+|e[- ]?|commercial\s+|cash\s+|our\s+|original\s+)?' + _INV + r'\s*[./]?\s*' + _NO + r'\.?(?!\w)'),
    ('no', 100, r'(?:no|nombor|bil|number)\.?\s*(?:' + _INV + r')\.?(?!\s*(?:date|\w*\s*tarikh))(?!\w)'),
    ('no', 95, r'(?:cash\s+)?bill\s*\.?\s*(?:n[o0]|num(?:ber)?|#|ref)\.?(?!\w)'),
    ('no', 95, r'(?:debit\s+note|d/?n)\s*\.?\s*(?:n[o0]|num(?:ber)?|#)\.?(?!\w)'),
    ('no', 95, r'(?:credit\s+note|c/?n)\s*\.?\s*(?:n[o0]|num(?:ber)?|#)\.?(?!\w)'),
    ('no', 62, r'(?:ref(?:erence)?|against|related|applied\s+to)\.?\s+(?:tax\s+)?' + _INV + r'\s*[./]?\s*(?:' + _NO + r')?\.?(?!\w)'),       # a credit note names the invoice it is for
    ('no', 70, r'doc(?:ument)?\s*\.?\s*(?:n[o0]|num(?:ber)?|#|ref)\.?(?!\w)'),
    ('no', 45, r'our\s+ref(?:erence)?\s*\.?\s*(?:n[o0]\.?)?(?!\w)'),
    ('no', 40, r'(?:n[o0]\.?\s*[:#]|(?<![\w/.])n[o0]\.?(?=\s*$)|(?<![\w/.])n[o0]\.\s(?=\s*[A-Z0-9/_-]*\d{3})|number\s*:|#(?=\s*[:A-Z0-9]))'),
    ('date', 100, r'(?:tax\s+)?(?:' + _INV + r'|bill|doc(?:ument)?|issue|billing|debit\s+note|credit\s+note)\s*[./]?\s*d[ao]t[eo]d?\.?(?!\w)'),
    ('date', 100, r'd[ao]te\s*(?:of\s+)?(?:issued?|' + _INV + r')(?!\w)|tarikh\s*(?:invois|bil|keluar)(?!\w)'),
    ('date', 70, r'(?<![\w/])(?:d[ao]t[eo]d?|tarikh)\.?(?!\w)'),
    ('nodate', 100, r'(?:tax\s+)?(?:' + _INV + r'|bill)\s*\.?\s*(?:' + _NO + r')?\.?\s*(?:/|&|and|,)\s*(?:' + _INV + r'\s*)?d[ao]te\.?(?!\w)'),
    ('nodate', 100, r'(?:' + _INV + r'|bill)\s*d[ao]te\s*(?:/|&|and)\s*(?:no|number)\.?(?!\w)'),
    # labels that own what stands beside or under them — so it is never taken as the invoice's number or date
    ('x', 0, r'(?:payment\s+|credit\s+)?due\s*(?:d[ao]te|on|by)?(?!\w)|d[ao]te\s+due|payment\s+(?:d[ao]te|due)|tarikh\s+(?:akhir|matang)'),
    ('x', 0, r'(?:delivery|arrival|arrive[d]?|service|job|ship(?:ment|ping|ped)?|loading|departure|received?|print(?:ed|ing)?|expiry|validation|completion|order|po|p/o|do|d/o|customs?|form|eta|etd|etb|sailing|survey|collection|pick\s*up|flight|on\s*board|statement|posting|period|value|b/?l|value)\s*d[ao]te[ds]?(?!\w)'),
    ('x', 0, r'd[ao]te\s*(?:&|and|/)\s*time|d[ao]te\s+(?:of\s+)?(?:delivery|arrival|service|job|shipment|loading|departure|receipt|received|printed|survey|treatment|sailing)'),
    ('terms', 0, r'(?:payment\s+|credit\s+)?terms?(?:\s+of\s+payment)?(?!\s*(?:&|and)\s*cond)(?!\w)|terma(?!\w)|credit\s+period'),
    ('x', 0, r'your\s+(?:ref(?:erence)?|order|p\.?/?o)\s*\.?\s*(?:n[o0]\.?)?(?!\w)|rujukan\s+anda'),
    ('x', 0, r'(?:cust(?:omer)?|client|debtor|buyer|vendor|supplier|consignee|shipper|pelanggan)\s*\.?\s*(?:a/?c|acc(?:oun)?t|code|id|n[o0]|ref(?:erence)?|p\.?/?o|order|kod|tin|brn)\s*\.?\s*(?:n[o0]\.?)?(?!\w)'),
    ('x', 0, r'(?:job|file|trip|case|ticket|order|sales\s+order|s/?o|work\s*order|w/?o|wo|jo|j/?o|l\.?p\.?o|p\.?\s?[/.]?\s?o|purchase\s+order|d\.?\s?[/.]?\s?o|delivery\s+order|g\.?r\.?n|indent|requisition|pr|contract|agreement|tender|loa|project|proj|site|shipment|shpt|consignment|booking|bkg|quotation|quote|quo|qtn|rfq|manifest|permit|licen[cs]e|form|k[1289]|customs?(?:\s+form)?|declaration|seal|container|cntr|ctnr|lorry|truck|vehicle|trailer|driver|voyage|voy|flight|vessel|policy|cert(?:ificate)?|claim|serial|item|cheque|receipt|official\s+receipt|batch|route)\s*\.?\s*(?:n[o0]s?|num(?:ber)?|#|ref(?:erence)?|id|code|name)\s*\.?(?!\w)'),
    ('x', 0, r'(?:[hmo]?b\s?/?\s?l|bill\s+of\s+lading|[hm]?awb|s/?w/?b)\s*\.?\s*(?:n[o0]|num(?:ber)?|#)?\.?(?!\w)'),
    ('x', 0, r'(?:p\.?/?o|d/o|s/o|w/o)\.?(?=\s*[:#])'),
    ('x', 0, r'(?:job|project|vessel|voyage|voy|vessel\s*/\s*voy(?:age)?|flight|container|cntr|lorry|truck|driver|booking|manifest|quotation|contract|shipment|site|route|subject|re)\s*(?=[:#])'),
    ('x', 0, r'(?:a\s?/\s?c|acc(?:oun)?t)\s*\.?\s*(?:n[o0]|num(?:ber)?|#|code|name)?\s*\.?(?=\s*[:.]|\s*$|\s+\d)'),
    ('x', 0, r'(?:tel(?:ephone)?|phone|fax|faks|h\s?/?\s?p|hand\s*phone|mobile|contact|hotline|whatsapp|e-?mail|emel|web(?:site)?)\s*\.?\s*(?:n[o0]\.?)?(?!\w)'),
    ('x', 0, r'(?:(?:sst|gst|service\s+tax|sales\s+tax|tax|tourism\s+tax)\s*(?:reg(?:istration)?|id|n[o0]|lic\w*)|tin|brn|ssm|roc|msic|nric|co(?:mpany)?|business|reg(?:istration|n|d)?|register)\s*\.?\s*(?:reg(?:istration|n|\.)?|code)?\s*\.?\s*(?:n[o0]|num(?:ber)?|id|#)?\s*\.?(?=\s*[:.#(]|\s*$|\s+[A-Z]?\d)'),
    ('x', 0, r'sales\s*(?:man|person|agent|rep(?:resentative)?|exec(?:utive)?)|agent|attn|attention|p\.?i\.?c|contact\s+person|prepared\s+by|issued\s+by|handled\s+by|user|cashier|operator|branch|dep(?:t|artment)|division|u\.?p\.?(?=\s*[:.])'),
    ('x', 0, r'page(?:\s*n[o0]\.?)?|m/?s(?=\s|:|\.|$)|muka\s*surat|sheet'),
    ('x', 0, r'(?:et[abcd]|atd|ata)(?:\s*[/,]\s*et[abcd])?(?!\w)|p\.?o\.?[ld](?!\w)|port\s+of\s+\w+|place\s+of\s+\w+|origin|destination|from(?=\s*[:.])|to(?=\s*[:.])|consignee|shipper|notify(?:\s+party)?|carrier|commodity|incoterms?|service\s+type|mode'),
    ('x', 0, r'currency|curr\.?(?!\w)|(?:ex(?:change)?\.?\s*)?rate(?=\s*[:.])|r\.?o\.?e\.?(?!\w)|weight|measurement|volume|packages|gross\s+wt|chargeable'),
    ('x', 0, r'uuid|unique\s+identifier|e-?invoice\s+(?:code|type|status|version)|validation\s+link|classification|original\s+' + _INV + r'\s*(?:n[o0]|ref)\.?'),
    ('x', 0, r'(?:bill(?:ed)?|sold|invoice|deliver(?:ed|y)?|ship(?:ped)?|send)\s*to(?!\w)|kepada(?!\w)|customer(?=\s*[:.]|\s*$)|messrs'),
]
_LAB = [(t, s, re.compile(r'(?<![A-Za-z0-9])(?:' + p + r')', _F)) for t, s, p in _LABELS]
_SEP = re.compile(r"^[\s:.,#=>\-–—|;*'`´‘’]+")                         # ("Bill No," on a scan: the comma is a full stop, not the number)
TITLE = re.compile(r'(?<![\w/])(?:(?:service\s+|sales\s+)?tax\s+|e[- ]?|commercial\s+|cash\s+|sales\s+|original\s+)?(?:[il1|!]nv[o0][il1|!][cg]e|invois|bill|debit\s+(?:note|advice)|credit\s+note)(?!\w)', _F)


def find_labels(t):
    """[(start, end, type, strength)] of the labels in a piece of text, the longest one where several fit."""
    hits = []
    t = re.sub(r"(?<=[A-Za-z])[’‘'`´,](?=\s|$)", ' ', t)                     # a speck after a word: "INVOICE’ NUMBER", "invoice No,"
    for typ, s, rx in _LAB:
        for m in rx.finditer(t):
            if m.end() > m.start():
                hits.append((m.start(), m.end(), typ, s))
    hits.sort(key=lambda h: (h[0] - h[1], -h[3]))
    out = []
    for h in hits:
        if all(h[1] <= o[0] or h[0] >= o[1] for o in out):
            out.append(h)
    out.sort()
    for i, h in enumerate(out):
        if h[2] == 'no' and h[3] <= 45 and h[0] > 0:
            # "Comainer Noc TGHU9726517": the number of whatever stands before it, unless that word is the invoice itself, misread
            m = re.search(r'(?<![A-Za-z])([A-Za-z]{4,})[\s.]*$', t[:h[0]])
            if m and not (i and out[i - 1][1] > m.start()) and not _means_invoice(m.group(1)):
                out[i] = (m.start(), h[1], 'x', 0)
    return out


def _means_invoice(w):
    import difflib
    return any(difflib.SequenceMatcher(None, w.lower(), k).ratio() >= .7 for k in ('invoice', 'invois', 'document', 'number', 'bill', 'debit', 'credit', 'note', 'reference', 'serial', 'running', 'sales'))


def as_number(v, strong=True):
    """The invoice number in a value text, or '' when it cannot be one."""
    v = _SEP.sub('', str(v or '')).strip(' \t,;:*_(){}<>"\'“”‘’')
    v = re.sub(r'^(?:[+»«>=~¢©®°•·.,:;_—–\-]+\s*|[a-z]\s+(?=[A-Z0-9][A-Z0-9/\-]{3,}(?:\s|$)))+(?=[A-Za-z0-9€£$§|!\[\]])', '', v)      # the colon as a scan reads it: "+: M82001", "i SB378697"
    v = re.sub(r'^[$§](?=[A-Z0-9]*\d[\d/\-]*)(?!\d{1,3}(?:,\d{3})*\.\d{2}\b)', 'S', v)
    v = re.sub(r'^£(?=\w*\d)', 'E', re.sub(r'^€(?=\w*\d)', 'C', v))
    v = re.sub(r'^[|!\[\]](?=[A-Z][A-Z/\-]*\d|V)', 'I', v).strip('|[]')
    if not v:
        return ''
    ds = find_dates(v)
    if ds and ds[0][1] > 3 and re.search(r'\d', v[:ds[0][1]]):               # "INV-26113693 / December 17, 2026": the date printed after it
        v = v[:ds[0][1]].rstrip(' /&,|-–(')
    v = re.sub(r'(?<=[A-Za-z0-9])\s?([/\-–—_])\s?(?=[A-Za-z0-9])', lambda m: '-' if m.group(1) in '–—' else m.group(1), v)
    v = re.sub(r'^([A-Z]{1,4}[-/]?\d{2,6}) (\d{1,2}-\d{3,6})$', r'\1\2', v)               # "TI261 1-3963": a bent line, one number
    if re.fullmatch(r'[A-Z]{1,6}[\s\-/]\d{2,4}\s\d{3,6}', v) and not find_dates(v):
        return v                                                     # "SI 26 0713": printed with spaces
    m = re.match(r'(?:([A-Za-z]{1,6}(?:[/\-][A-Za-z]{1,4})?)\s(?=[\d/\-]))?([A-Za-z0-9?][A-Za-z0-9/_.\-?]*)', v)
    if not m:
        return ''
    tok = m.group(0).rstrip('.,-_/')
    rest = v[m.end():].strip(' .,)(')
    if m.group(1) and re.fullmatch(r'(?i)no|nos|date|dated|page|rm|myr|lot|jalan|jln|tel|fax|days?|nett?|dtd|on|to|of|ref|the', m.group(1)):
        return ''
    if re.fullmatch(r'(?i)[A-Z]{3}[UJZ][\s-]?\d{6}-?\d?|[A-Z]{3}U(?=(?:\D*\d){3})[\dSTOIBZGQ]{7}', tok):      # a container's number
        return ''
    digits = len(re.findall(r'[\d?]', tok)) if re.search(r'\d', tok) else 0          # "CI26?2053": Claude marks a figure it cannot read
    core = re.sub(r'[^\w?]', '', tok)
    if digits < (2 if strong else 3) or len(core) < (3 if strong else 4) or len(tok) > 30:
        return ''
    if find_dates(tok) or find_dates(v[:22]) and find_dates(v[:22])[0][1] == 0:
        return ''
    if re.fullmatch(r'(?:19|20)\d\d', tok) or re.fullmatch(r'\d{1,3}(?:,\d{3})*\.\d{1,2}|\d+\.\d{2}', tok) or re.fullmatch(r'\+?6?0\d{1,2}-?\d{6,8}', tok) and not strong:
        return ''
    if re.match(r'(?i)(?:days?|months?|weeks?|%|of\s+\d|kg|cbm|m3|units?|pkgs?|ton)\b', rest):
        return ''
    if not strong and (rest and re.match(r'[A-Za-z]{3,}|,', v[m.end():].strip()) or re.fullmatch(r'\d{5}', tok) and rest):
        return ''                                                # "No. 71, Jalan …", "47600 Example City"
    return tok


def upper_look(no):
    """A small l in a number of capitals and figures: the capital I (after a letter) or the figure 1 (after a figure)."""
    s = str(no or '')
    if re.search(r'[A-Z]', s) and re.search(r'\d', s) and re.search(r'[coswxz]', s) and not re.search(r'[a-bd-kmnp-rtuvy]', s):
        s = re.sub(r'[coswxz]', lambda m: m.group(0).upper(), s)             # "OsB2647429": these letters are the same print, small or large
    if re.search(r'[a-km-z]', s) or not re.search(r'l', s):
        return s
    s = re.sub(r'(?<=\d)l(?=[\d/\-]|$)', '1', s)
    return s.replace('l', 'I')


def look_alikes(no, date=''):
    """(the number as it was most likely printed, True when a letter and a figure that look the same leave a doubt). For a scan
    only: "S12026-00884" is SI2026-00884 (the year), "1NV-2611" is INV-2611, "26O7" is 2607."""
    s = upper_look(no)
    t = re.sub(r'(?i)^[1l|](?=NV)', 'I', s)
    t = re.sub(r'(?<=\d)[OoQ](?=\d)', '0', t)
    t = re.sub(r'(?<=\d)[lI|](?=\d)', '1', t)
    t = re.sub(r'(?<=[A-Z])1(?=20[2-3]\d(?:\D|\d{1,6}\b))', 'I', t)
    t = re.sub(r'(?<=[A-Z])0(?=20[2-3]\d(?:\D|\d{1,6}\b))', 'O', t)
    m = re.match(r'^\d\d/(\d\d)/20(\d\d)$', str(date or ''))
    if m:
        ym = m.group(2) + m.group(1)
        t = re.sub(r'(?:(?<=[A-Z])|^)1(?=' + ym + r'[\d/\-])', 'I', t)
        t = re.sub(r'(?<=[A-Z])0(?=' + ym + r')', 'O', t)
        # "T12611-3963" on an invoice of October 2026: TI, SI, CI, PI with a year and a month after them, whichever month it is
        t = re.sub(r'^([TSCP])1(?=' + m.group(2) + r'(?:0[1-9]|1[0-2])[\d/\-])', r'\1I', t)
    doubt = t != s or bool(re.match(r'^[1I](?:20)?2[4-9](?:0[1-9]|1[0-2])\d', t))      # I2611… or 12611…
    # a figure standing alone after letters, or a letter alone among them, that has a twin: I and 1, O and 0, S and 5
    if re.search(r'[A-Z][105](?=[/\-]|20\d\d)|^[105](?=[A-Z]{2})|(?<![A-Z])[ISOB](?=\d{4,}$)|[A-Z][IOSB](?=\d{2,}$)', t):
        doubt = True
    return t, doubt


# ── the invoice's number, date and other header values ──────────────────────────────────────────────────────
def _pairs(rows, stop):
    """Every label of the header area with the text that belongs to it: [(type, strength, text, how, row, label x0)]."""
    lab = {}
    for i, r in enumerate(rows[:stop + 3]):
        for k, c in enumerate(r.cells):
            lab[(i, k)] = find_labels(c.t)
        # "Na, | Date | Your Ref | Terms": the "No." of a row of labels as a poor scan reads it
        if len(r.cells) >= 3 and sum(bool(lab[(i, k)]) for k in range(len(r.cells))) >= 2:
            for k, c in enumerate(r.cells):
                if not lab[(i, k)] and c.c is not None and re.fullmatch(r'[NHM][aoeu0c][.,:;]?', c.t):
                    lab[(i, k)] = [(0, len(c.t), 'no', 40)]
    out = []
    used = set()

    def pure(i, k):
        """A cell that is a label only (nothing of its own after it)."""
        L = lab.get((i, k)) or []
        if not L:
            return False
        c = rows[i].cells[k]
        tail = _SEP.sub('', c.t[L[-1][1]:]).strip()
        return not tail and not c.t[:L[0][0]].strip(' .:(*|')

    for i, r in enumerate(rows[:stop]):
        for k, c in enumerate(r.cells):
            L = lab[(i, k)]
            for n, (a, b, typ, s) in enumerate(L):
                nxt = L[n + 1][0] if n + 1 < len(L) else len(c.t)
                val = _SEP.sub('', c.t[b:nxt]).strip()
                if val:
                    out.append((typ, s, val, 'beside', i, c.x0, c))
                    continue
                if n + 1 < len(L):
                    continue                                       # a label right after it in the same cell
                # the next cell on its right, unless that is a label too
                if k + 1 < len(r.cells):
                    c2 = r.cells[k + 1]
                    L2 = lab[(i, k + 1)]
                    lead = c2.t[:L2[0][0]] if L2 else c2.t
                    lead = _SEP.sub('', lead).strip()
                    if lead and not (L2 and L2[0][0] <= 1):
                        out.append((typ, s, lead, 'right', i, c.x0, c2))
                        # nothing under it is taken when what stands beside it fits
                        if typ == 'x' or (typ == 'no' and as_number(lead, s > 60)) or (typ == 'date' and scan_date(lead)) or typ == 'terms':
                            used.add((i, k + 1))
                            continue
                # under it: the row of labels over the row of values
                below = _under(rows, lab, i, k, stop + 3)
                if below:
                    out.append((typ, s - 5 if s else 0, below[2].t if below[3] is None else below[3], 'under', i, c.x0, below[2]))
    return out


def _under(rows, lab, i, k, stop):
    """The cell under label cell k of row i: (row, index, cell, text before a label in it) or None."""
    r = rows[i]
    c = r.cells[k]
    for j in range(i + 1, min(i + 3, len(rows), stop + 1)):
        q = rows[j]
        if q.exact and q.y - r.y > 3.6 * max(r.h, 6):
            break
        # labels only (another row of labels): what is under them is not under this one
        here = [(m, x) for m, x in enumerate(q.cells)]
        if r.exact:
            em = max(r.h, 5.0)
            over = [(m, x) for m, x in here if x.x0 < c.x1 + 1.2 * em and x.x1 > c.x0 - 1.2 * em]
            # a wide text under several labels belongs to the one it starts under
            over = [(m, x) for m, x in over if not any(o is not c and o.x0 > c.x0 and x.x0 >= o.x0 - .6 * em for o in r.cells)
                    and not any(o is not c and o.x1 < c.x0 and x.x0 < o.x1 for o in r.cells)]
            pick = min(over, key=lambda mx: min(abs(mx[1].x0 - c.x0), abs((mx[1].x0 + mx[1].x1) / 2 - (c.x0 + c.x1) / 2))) if over else None
        else:
            pick = _by_order(r, q, k, lab, i, j)
        if not pick:
            continue
        m, x = pick
        L = lab.get((j, m))
        if L is None:
            L = find_labels(x.t)
        if L and L[0][0] <= 1:
            return None                                           # a label under a label: this one has no value
        return j, m, x, _SEP.sub('', x.t[:L[0][0]]).strip() if L else None
    return None


def _by_order(r, q, k, lab, i, j):
    """Text only (no places): the labels of row r matched in order with the cells of row q, by what each can hold."""
    A, B = r.cells, q.cells
    if len(A) == len(B):
        return k, B[k]
    if not B:
        return None

    def cost(ca, La, cb):
        t = La[-1][2] if La else ''
        v = cb.t
        off = min(3.0, abs(ca.x0 - cb.x0) / 12.0)
        if t == 'nodate':
            return (0 if scan_date(v) and len(v) > 12 else 5) + off * .3
        if t == 'date':
            return (0 if scan_date(v) else 6) + off * .3
        if t == 'no':
            return (0 if as_number(v) else 6) + off * .3
        if t == 'terms':
            return (0 if re.search(r'(?i)days?|net|c\.?o\.?d|cash|hari', v) else 3) + off * .3
        return (1.5 if scan_date(v) else 1.0) + off * .3
    n, m = len(A), len(B)
    INF = 1e9
    D = [[INF] * (m + 1) for _ in range(n + 1)]
    P = {}
    for a in range(n + 1):
        for b in range(m + 1):
            if a == b == 0:
                D[0][0] = 0
                continue
            best = (INF, None)
            if a:
                best = min(best, (D[a - 1][b] + 2.0, 'a'))
            if b:
                best = min(best, (D[a][b - 1] + 2.4, 'b'))
            if a and b:
                best = min(best, (D[a - 1][b - 1] + cost(A[a - 1], lab.get((i, a - 1)), B[b - 1]), 'm'))
            D[a][b], P[(a, b)] = best
    a, b = n, m
    while a or b:
        w = P[(a, b)]
        if w == 'm':
            if a - 1 == k:
                return b - 1, B[b - 1]
            a, b = a - 1, b - 1
        elif w == 'a':
            if a - 1 == k:
                return None
            a -= 1
        else:
            b -= 1
    return None


def header(rows, stop=None, today=None):
    """{'no', 'noHow', 'noSure', 'noOthers', 'date', 'dateHow', 'dateSure', 'dateOthers', 'terms'}"""
    stop = min(len(rows), stop if stop is not None else 40)
    pairs = _pairs(rows, stop)
    title = next((i for i, r in enumerate(rows[:stop]) if TITLE.search(r.text) and len(r.text) < 90), None)
    nos, days = [], []
    owned = set()
    for typ, s, val, how, i, x0, cell in pairs:
        if typ in ('x', 'terms') and how != 'under':
            owned.add(re.sub(r'\W', '', as_number(val, True)).upper())
    both = []
    for typ, s, val, how, i, x0, cell in pairs:                       # "Invoice No / Date"   "EF-100 / 05/12/2026"
        if typ == 'nodate':
            ds = find_dates(val)
            if ds:
                both.append(('date', s, val[ds[0][1]:ds[0][2]], how, i, x0, cell))
                val = (val[:ds[0][1]] if ds[0][1] > 2 else val[ds[0][2]:]).strip(' /&,|-')
            both.append(('no', s, val, how, i, x0, cell))
    for typ, s, val, how, i, x0, cell in both + pairs:
        place = {'beside': 6, 'right': 4, 'under': 0}[how]
        if typ == 'no':
            if getattr(cell, 'c', None) is not None:                            # "INV-20261 18594" on a scan: the white beside a 1 is no space
                val = re.sub(r'^(\W*[A-Za-z]{1,6}[-/]?[A-Z0-9/-]*\d{2,}) (\d{3,6})(?=\W*$)', r'\1\2', val)
            v = as_number(val, s > 60)
            if not v:
                continue
            pts = s + place
            if s <= 45:                                                 # a bare "No.": near the title, not a postcode, not someone else's
                pts += 12 if title is not None and -6 <= i - title <= 14 else -15
                if re.fullmatch(r'\d{5}', v):
                    pts -= 14
                if re.fullmatch(r'\d{6,7}-[A-Za-z]|\d{12}', v):
                    continue
            if re.sub(r'\W', '', v).upper() in owned:
                pts -= 30
            elif re.match(r'(?i)(?:inv|iv|ti|si|bill?|dn|cn|tax)[\-/ ]?\w*\d', v):       # it says itself what it is
                pts += 8
            nos.append((pts, -i, v, how, s, cell))
        elif typ == 'date':
            v = scan_date(val)
            if v:
                bent = not find_dates(val)                                    # pieced together from a smudged print: never sure
                other = ''
                if getattr(cell, 'c', None) is not None and day_first(val)[1]:
                    v, other = day_first(val) if cell.c < 80 else day_first(val)[::-1]
                days.append((s + place + (0 if likely_date(v, today) else -60) - (30 if bent else 0), -i, v, how, 20 if bent else min(s, 60) if other else s, cell))
                if other:
                    days.append((s + place - 1 + (0 if likely_date(other, today) else -60), -i, other, how, 60, cell))
    # beside or under the title: "TAX INVOICE  EF-26-10021", "Invoice EPW-77 | 9 Dec 2026"
    if title is not None:
        r = rows[title]
        for k, c in enumerate(r.cells):
            m = TITLE.search(c.t)
            if not m:
                continue
            tail = c.t[m.end():]
            L = find_labels(tail)
            cand = [(tail[:L[0][0]] if L else tail, 34)] + ([(r.cells[k + 1].t, 30)] if k + 1 < len(r.cells) and not find_labels(r.cells[k + 1].t) else [])
            for t, p in cand:
                v = as_number(t, False)
                if v and re.sub(r'\W', '', v).upper() not in owned:
                    nos.append((p, -title, v, 'beside the title', 30, c))
            for q in rows[title:title + 2]:
                for c2 in q.cells:
                    for d in find_dates(c2.t):
                        if not find_labels(c2.t[:d[1]]):
                            days.append((36 if q is r else 24, -title, d[0], 'beside the title', 30, c2))
        if not nos:
            for q in rows[title + 1:title + 4]:
                for c in q.cells:
                    if not find_labels(c.t) and re.fullmatch(r'[A-Z]{1,6}[\-/ ]?[A-Z0-9/\-]*\d{3,}[A-Z0-9/\-]*', c.t.strip()):
                        nos.append((14, -q.i, c.t.strip(), 'under the title', 10, c))
    if not days:
        free = []
        for r in rows[:stop]:
            for c in r.cells:
                for d in find_dates(c.t):
                    if likely_date(d[0], today) and not [x for x in find_labels(c.t[:d[1]]) if x[2] != 'date'] and not _claimed(pairs, c):
                        free.append((10, -r.i, d[0], 'the only date above the table', 5, c))
        if len({d[2] for d in free}) == 1:
            days = free
    nos.sort(key=lambda x: (-x[0], -x[1]))
    days.sort(key=lambda x: (-x[0], -x[1]))
    out = {'no': '', 'noHow': '', 'noSure': False, 'noOthers': [], 'noCell': None, 'dateCell': None, 'date': '', 'dateHow': '', 'dateSure': False, 'dateOthers': [], 'terms': ''}
    if nos:
        b = nos[0]
        out.update(no=b[2], noHow=b[3], noCell=b[5], noScore=b[0])
        k = re.sub(r'\W', '', b[2]).upper()
        out['noOthers'] = [x[2] for x in nos[1:] if re.sub(r'\W', '', x[2]).upper() != k and x[0] >= b[0] - 12][:3]
        out['noSure'] = '?' not in b[2] and (b[4] >= 70 and not out['noOthers'] or b[4] >= 40 and b[0] >= 50 and not out['noOthers'])
    if days:
        b = days[0]
        out.update(date=b[2], dateHow=b[3], dateScore=b[0], dateCell=b[5])
        out['dateOthers'] = [x[2] for x in days[1:] if x[2] != b[2] and x[0] >= b[0] - 12][:3]
        out['dateSure'] = b[4] >= 70 and not out['dateOthers'] and likely_date(b[2], today)
    t = next((p for p in pairs if p[0] == 'terms' and re.search(r'(?i)\d+\s*(?:days?|hari)|c\.?\s?o\.?\s?d|cash|net\s*\d', p[2])), None)
    if t:
        out['terms'] = t[2][:40]
    return out


def _claimed(pairs, cell):
    return any(p[6] is cell and p[0] in ('x', 'terms') for p in pairs)


# ── who prints the invoice ──────────────────────────────────────────────────────────────────────────────────
_SDN = r'(?:s\s?d\s?n\.?[\s.,\-]*b\s?[hn]\s?d\b\.?|(?<![A-Za-z])[s5][dopb0][nmh]\.?[\s.,\-]+[b8][hn][do0]\b\.?)'                    # (and "SON BHD", "SPN BHD" of a scan)
_LEGAL = re.compile(_SDN + r'|\bberhad\b|\benterprises?\b|\btrading\b|\bplt\b|\bpte\.?\s*ltd\b\.?|\bco\.?\s*,?\s*ltd\b\.?|\blimited\b|\bl\.?l\.?c\b|\binc\b\.?|\bagenc(?:y|ies)\b|\bpt\.?\s(?=[A-Z])', _F)
_TRADE = re.compile(r'\b(?:logistics?|transport(?:ation)?|haulage|freight|shipping|forwarding|express|crane|cargo|marine|lorry|movers?|packing|fumigation|customs|works|services?|industries|engineering|supply|rigging|resources|holdings?|pengangkutan|perusahaan|syarikat|solutions?|group|lines?)\b', _F)
_BUYER = re.compile(r'b\s?[o0]\s?[il1|]\s?[lt1|]\s?e\s?r\s?m\s?[ec]\s?c\s?h', _F)
_TO = re.compile(r'^\W*(?:(?:bill(?:ed)?|sold|invoice|deliver(?:ed|y)?|ship(?:ped)?|send)\s*to\b|to\b\s*[:.]|to$|m\s*/\s*s\b|messrs|customer\b|kepada|attn|attention|consignee|client|pelanggan)', _F)
_ADDR = re.compile(r'\b(?:jalan|jln|lot\s+\d|taman|tel|fax|no\.?\s*\d|e-?mail|www|persiaran|kawasan|industrial\s+(?:park|area|estate)|selangor|kuala\s+lumpur|lorong|lebuh|bandar|floor|level|block|blok|menara|wisma|p\.?\s*o\.?\s*box)\b', _F)


def buyer_line(t):
    if _BUYER.search(t):
        return True
    import difflib
    return any(difflib.SequenceMatcher(None, w.lower(), 'boilermech').ratio() >= .72 for w in re.findall(r'[A-Za-z]{7,}', t))


def _company(t):
    """The company name in a piece of text, to the end of its legal form; '' when there is none."""
    t = re.sub(r'^\W*(?:from\s*:|issued\s+by\s*:?|supplier\s*:|for\s+and\s+on\s+behalf\s+of|for\s+(?=[A-Z]))\s*', '', t, flags=_F)
    t = re.sub(r'(?<=[A-Z]{3})(?=SDN\.?\s*BHD\b)|(?<=[a-z]{3})(?=[Ss]dn\.?\s*[Bb]hd\b)', ' ', t)                       # "FREIGHTSDN BHD"
    m = None
    for m2 in _LEGAL.finditer(t):
        if m is None or m2.start() - m.end() < 14 and not re.search(r'[,(/]', t[m.end():m2.start()]):
            m = m2
    if m:
        name = t[:m.end()]
    else:
        ws = list(_TRADE.finditer(t))
        if not ws or len(t) > 60:
            return ''
        name = t[:ws[-1].end()]
    name = re.sub(r'^\W*(?:invoice|invois|tax\s+invoice|original|copy)\b\s*', '', name, flags=_F)
    name = re.sub(r'\s*\(?\s*(?:co(?:mpany)?\.?\s*(?:reg\.?\s*)?no\.?\s*:?\s*)?\(?\s*(?:\d{12}|\d{5,9}\s*-\s*[A-Z])\s*\)?.*$', '', name, flags=_F).strip(' ,-:;|*')
    letters = sum(ch.isalpha() for ch in name)
    own = re.findall(r'[A-Za-z&]+', _LEGAL.sub(' ', name))
    if not any(re.match(r'[A-Z&]', w) and len(w) >= 2 for w in own) or sum(map(len, own)) < 3:     # "SDN BHD", "ani SDN BHD": the name itself was not read
        return ''
    if len(name) < 5 or letters < 5 or letters < .62 * len(name.replace(' ', '')) or len(name) > 80:
        return ''
    return re.sub(r'\s+', ' ', re.sub(_SDN, lambda x: x.group(0) if re.fullmatch(r'(?i)sdn\.?\s?bhd\.?', x.group(0)) else 'SDN BHD', name, flags=_F))


def issuer(rows, stop=None):
    """(name, how, sure): the company at the top of the page, never BoilerMech or a company it is billed or delivered to."""
    stop = min(len(rows), stop if stop is not None else 40)
    best = []
    to_x = None
    for i, r in enumerate(rows[:stop]):
        for k, c in enumerate(r.cells):
            if _TO.search(c.t):
                to_x = (i, c.x0, c.x1)
            t = c.t
            # the title or "Bill to" in the same piece of text
            t = re.split(r'\s+(?=(?:tax\s+)?invoice\b|invois\b|bill\s+to\b)|\s{3,}', t, flags=_F)[0]
            if buyer_line(t) or re.search(r'\b(?:bank|cheques?|payable|a/?c|account)\b', t, _F) or \
                    re.match(r'^\W*(?:(?:bill(?:ed)?|sold|invoiced?|ship(?:ped)?|deliver(?:ed)?)\s+to|customer|consignee|kepada|attn|attention)\b\s*[:.]?', t, _F):
                continue
            n = _company(t)
            if not n or _ADDR.search(n) and not _LEGAL.search(n):
                continue
            under_to = to_x is not None and i - to_x[0] <= 6 and (abs(c.x0 - to_x[1]) < 40 or not r.exact) and i > to_x[0]
            pts = (30 if _LEGAL.search(n) else 12) + max(0, 12 - i) + (0 if not under_to else -26)
            if r.exact:
                pts += min(12, 6 * (r.h / max(1.0, _typical(rows)) - 1))          # the letterhead is printed large
            best.append((pts, -i, n, under_to))
    if not best:
        # the whole name on two cells or with the letterhead broken: look further down (a stamp of the issuer at the foot)
        for r in rows[stop:]:
            for c in r.cells:
                n = _company(c.t)
                if n and _LEGAL.search(n) and not buyer_line(c.t) and not re.search(r'\b(?:bank|cheques?|payable|a/?c|account)\b', c.t, _F):
                    return n, 'named at the foot of the page', False
        m = next((re.search(r'(?:payable\s+to|account\s+name|a/?c\s+name|beneficiary)\s*[:.\-"\']*\s*(.{6,70})', r.text, _F) for r in rows if re.search(r'payable\s+to|account\s+name|a/?c\s+name|beneficiary', r.text, _F)), None)
        n = _company(m.group(1).strip(' "\'')) if m else ''
        return (n, 'who the cheque is payable to', False) if n and not buyer_line(n) else ('', '', False)
    best.sort(key=lambda x: (-x[0], -x[1]))
    b = best[0]
    return b[2], 'printed at the top', b[0] >= 34 and not b[3]


def _typical(rows):
    hs = sorted(r.h for r in rows) or [10.0]
    return hs[len(hs) // 2]


# ── figures ─────────────────────────────────────────────────────────────────────────────────────────────────
_NUM = re.compile(r'^\(?[-–]?\s?(?:RM|MYR|USD|SGD|EUR|US\$|S\$|\$)?\s?[-–]?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)\)?(?:\s?(?:CR|DR|-))?$', _F)
_NUM_EU = re.compile(r'^\(?[-–]?\s?(?:RM|MYR|USD|SGD|EUR|IDR|RP|\$)?\.?\s?(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+,\d{2})\)?$', _F)
_BLANK = re.compile(r'^(?:[-–—.]{1,3}|n/?a|nil|foc|f\.o\.c\.?|free|incl(?:uded|\.)?|waived|tba|zr|nt|xx)$', _F)
CURRENCY = r'(?:RM|MYR|USD|SGD|EUR|GBP|CNY|RMB|IDR|THB|AUD|JPY|HKD)'
UNITS = {'UNIT', 'UNITS', 'SET', 'SETS', 'TRIP', 'TRIPS', 'CTR', 'CTRS', 'CNTR', 'CNTRS', 'CONT', 'CONTAINER', 'CONTAINERS', 'BL', 'B/L', 'BLS', 'CBM', 'M3', 'W/M', 'WM', 'RT', 'R/T', 'KG', 'KGS', 'MT', 'TON', 'TONS', 'TONNE', 'DAY', 'DAYS',
         'HOUR', 'HOURS', 'HR', 'HRS', 'LOT', 'LOTS', 'PCS', 'PC', 'NO', 'NOS', 'SHPT', 'SHPTS', 'SHP', 'SHIPMENT', 'SHIP', 'JOB', 'JOBS', 'PKG', 'PKGS', 'PALLET', 'PALLETS', 'PLT', 'PLTS', 'HARI', 'JAM', 'LS', 'LUMPSUM', 'L/S', 'PAX', 'MAN', 'EA', 'EACH',
         'DOC', 'DOCS', 'TEU', 'FEU', 'CASE', 'CASES', 'CRATE', 'CRATES', 'CTN', 'CTNS', 'MONTH', 'MONTHS', 'WEEK', 'WEEKS', 'TRP', 'ENTRY', 'FORM', 'PERMIT', 'TXN', 'M2', 'SQM', 'KM', 'LITRE', 'UNT', 'PERSON', 'ROUND', 'TIME', 'TIMES', '%'}
_TAXCODE = re.compile(r'^(?:SV|SR|ZR|ZRL|ES|EP|OS|NT|NA|N|T|S|Z|ST|SST|TX|SVT|EXM|E|NR|SST-?(?:SV|NA|\d+)|SV-?\d{1,2}|SR-?\d{1,2}|S\d{1,2}|ST-?\d{1,2}|TX-?\d{1,2}|OP|DS|0?[0-9]{1,2}%)$', _F)


def num(t, eu=False):
    """(value, decimals) of a printed figure, or None. Reads through a scan's slips when the rest is digits."""
    s = str(t or '').strip().strip('|_*"\'“”‘’')
    s = re.sub(r"(?<=\d)[;:'’](?=\d{3}(?!\d))", ',', s)                    # "1;515.00": the comma of a scan
    neg = bool(re.match(r'^\(.*\d.*\)$', s) or re.match(r'^(?:RM|MYR|USD|\$)?\s?[-–]\s?(?:RM|MYR|USD|\$)?\s?\d', s, _F) or re.search(r'\d\s?(?:CR|-)$', s, _F))
    if eu:
        m = _NUM_EU.match(s)
        if m:
            v = m.group(1).replace('.', '').replace(',', '.')
            return (-float(v) if neg else float(v)), len(v.split('.')[1]) if '.' in v else 0
    m = _NUM.match(s)
    if not m:
        u = re.sub(r'^(?:RM|MYR|USD|\$)\s?', '', s, flags=_F).strip('.,:;()')
        d = len(re.findall(r'\d', u))
        if d >= 2 and re.fullmatch(r'[\dOoQlI|!SsBZ,.\s]+', u) and d >= .6 * len(re.sub(r'[,.\s]', '', u)):
            u = u.translate(_LOOK).replace(' ', '')
            u = re.sub(r'[.,](?=\d{3}(?:[.,]|$))', ',', u)
            u = re.sub(r',(?=\d{2}$)', '.', u)
            m = _NUM.match(u)
        if not m:
            return None
    v = m.group(1).replace(',', '')
    return (-float(v) if neg else float(v)), len(v.split('.')[1]) if '.' in v else 0


_ONES = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
_TENS = {w: (i + 2) * 10 for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}
_MS = {'satu': 1, 'dua': 2, 'tiga': 3, 'empat': 4, 'lima': 5, 'enam': 6, 'tujuh': 7, 'lapan': 8, 'sembilan': 9, 'sepuluh': 10, 'sebelas': 11, 'kosong': 0}


def _word_value(w, vocab):
    if w in vocab:
        return w
    if len(w) >= 4:
        import difflib
        g = difflib.get_close_matches(w, vocab, 1, .8)
        return g[0] if g else None
    return None


_VOCAB = list(_ONES) + list(_TENS) + ['fourty', 'hundred', 'thousand', 'million', 'and', 'cents', 'cent', 'sen', 'only', 'sahaja', 'ringgit', 'dan', 'ratus', 'ribu', 'juta', 'puluh', 'belas', 'seratus', 'seribu'] + list(_MS)


def in_words(text):
    """The amount written in words ("RINGGIT MALAYSIA ONE THOUSAND THREE HUNDRED AND CENTS EIGHTY ONLY" → 1300.80), or None."""
    t = str(text or '').lower()
    t = re.sub(r'(\d{1,2})\s*/\s*100', lambda m: ' cents ' + m.group(1) + ' ', t)
    raw = re.findall(r'[a-z]+|\d{1,2}(?=\s*(?:sen|cents?)?\b)', t.replace('-', ' '))
    seq = [w if w.isdigit() else _word_value(w, _VOCAB) for w in raw]
    if sum(1 for w in seq if w and not w.isdigit() and w not in ('and', 'dan', 'only', 'sahaja', 'ringgit', 'cents', 'cent', 'sen')) < 2:
        return None
    start = next((i for i, w in enumerate(seq) if w and w not in ('and', 'dan', 'only', 'sahaja', 'ringgit') and not w.isdigit()), None)
    if start is None:
        return None
    total = cur = 0
    cents = None
    seen = False
    i = start
    part = 'rm'
    val = 0

    def flush():
        return total + cur
    while i < len(seq):
        w = seq[i]
        if w is None:
            if seen and raw[i] in ('ringgit', 'malaysia', 'malaysian', 'rm', 'myr'):
                i += 1
                continue
            if not seen:
                i += 1
                continue
            return None                                     # a word that is no number: not read for certain
        if w in ('only', 'sahaja'):
            break
        if w in ('and', 'dan', 'ringgit'):
            i += 1
            continue
        if w in ('cents', 'cent', 'sen'):
            if part == 'rm':
                rest = [x for x in seq[i + 1:] if x and x not in ('only', 'sahaja', 'and')]
                if rest and (rest[0].isdigit() or rest[0] in _ONES or rest[0] in _TENS or rest[0] in _MS or rest[0] == 'fourty'):
                    val, total, cur, part = flush(), 0, 0, 'cents'          # "… AND CENTS EIGHTY"
                else:
                    c = cur                                            # "… AND EIGHTY CENTS": the last group is the cents
                    val, total, cur, part = None, total, c, 'done'
                    break
            i += 1
            continue
        seen = True
        if w.isdigit():
            if part == 'cents':
                cur += int(w)
            i += 1
            continue
        if w in _ONES:
            cur += _ONES[w]
        elif w in _TENS or w == 'fourty':
            cur += _TENS.get(w, 40)
        elif w in _MS:
            nx = seq[i + 1] if i + 1 < len(seq) else ''
            if nx == 'belas':
                cur += 10 + _MS[w]
                i += 1
            elif nx == 'puluh':
                cur += 10 * _MS[w]
                i += 1
            else:
                cur += _MS[w]
        elif w == 'seratus':
            cur += 100
        elif w == 'seribu':
            total += 1000
        elif w in ('hundred', 'ratus'):
            # "one thousand three hundred": only the unit before it
            u = cur % 100 or 1
            cur = cur - cur % 100 + u * 100 if cur % 100 else (cur or 1) * 100
        elif w in ('thousand', 'ribu'):
            total += (cur or 1) * 1000
            cur = 0
        elif w in ('million', 'juta'):
            total += (cur or 1) * 1000000
            cur = 0
        i += 1
    if part == 'cents':
        cents = total + cur
        return round(val + cents / 100, 2) if seen and cents < 100 else None
    if part == 'done':
        # the cents were written after the ringgit: split "… hundred and three AND eighty CENTS" at its last "and"
        ws = [x for x in seq[start:] if x]
        k = next((j for j, x in enumerate(ws) if x in ('cents', 'cent', 'sen')), None)
        a = max((j for j in range(k) if ws[j] in ('and', 'dan')), default=None)
        if a is None:
            return None
        r = in_words(' '.join(ws[:a]) + ' only')
        c = in_words('zero hundred ' + ' '.join(ws[a + 1:k]))
        c = None if c is None else c
        c2 = sum(_ONES.get(x, _TENS.get(x, 0)) for x in ws[a + 1:k])
        return round(r + c2 / 100, 2) if r is not None and c2 < 100 else None
    return float(flush()) if seen else None


# ── the totals ──────────────────────────────────────────────────────────────────────────────────────────────
_T_DISC = re.compile(r'\b(?:discount|diskaun|rebate|less\s*:?\s*disc)', _F)
_T_ROUND = re.compile(r'\bround(?:ing|ed)?\b(?!\s*trip)|pelarasan', _F)
_T_TAX = re.compile(r'\b(?:sst|service\s*tax|sales\s*tax|s/?tax|gst|vat|tax\s*(?:amount|amt|total|payable|\d)|(?:total|add|plus|\+)\s*:?\s*(?:sst|tax|service\s*tax)|cukai)\b|^\W*tax\b', _F)
_T_NET = re.compile(r'\bsub[\s\-.]*total|\bjumlah\s+(?:kecil|sebelum|bersih)|(?:total|amount|jumlah)\s*(?:\(?(?:rm|myr)\)?)?\s*\(?\s*(?:excl|before|exc\b|w/?o|without|ex\.?\s+tax)|\btaxable\s+(?:amount|total)|\bnett?\s+(?:amount|total)|^\W*(?:nett?|amount)\W*$', _F)
_T_GROSS = re.compile(r'\bgrand\s*total|\bgross\s*(?:total|amount)|\btotal\s*(?:amount\s*)?(?:payable|due|incl|inc\b|with\s+tax|after\s+tax)|\b(?:amount|balance|amt)\s*(?:due|payable|outstanding)|\bjumlah\s+(?:besar|keseluruhan|perlu|akhir|selepas)|\btotal\b|\bjumlah\b|\bpayable\b|\btotai\b|\bt[o0]ta[l1i]\b', _F)
_T_PAID = re.compile(r'\b(?:deposit|down\s*-?payment|advance|pre-?paid|(?:amount|less|already)\s*:?\s*paid|payments?\s+(?:received|made)|paid\s+(?:amount|to\s+date)|bayaran\s+(?:pendahuluan|diterima))\b', _F)
_T_NOT = re.compile(r'\b(?:reg(?:istration)?\.?\s*n[o0]|interest|overdue|bank|a/?c|account|sum\s+insured|weight|volume|packages|pkgs|cbm|kgs?|containers?|pages?|deposit\s+paid|brought\s+forward|exchange|rate\s*:|charged|will\s+be|b/f|c/f)\b', _F)


_T_WORDS = {'total', 'sub', 'subtotal', 'grand', 'net', 'nett', 'gross', 'amount', 'amt', 'due', 'payable', 'before', 'after', 'excl', 'excluding', 'exclusive', 'exc', 'ex', 'incl', 'including', 'inclusive', 'inc', 'tax',
            'taxes', 'taxable', 'sst', 'gst', 'vat', 'service', 'sales', 'stax', 'rm', 'myr', 'sr', 'zr', 'sv', 'charges', 'charge', 'charged', 'invoice', 'balance', 'add', 'plus', 'less', 'on', 'of', 'the', 'for', 'local', 'all', 'this', 'to', 'be',
            'paid', 'pay', 'in', 'ringgit', 'malaysia', 'jumlah', 'besar', 'kecil', 'keseluruhan', 'sebelum', 'selepas', 'cukai', 'perkhidmatan', 'jualan', 'perlu', 'dibayar', 'akhir', 'bersih', 'value', 'price', 'with', 'without', 'wo', 'rounding',
            'rounded', 'round', 'adjustment', 'adj', 'discount', 'disc', 'diskaun', 'rebate', 'special', 'pelarasan', 'from', 'customer', 'outstanding', 'payment', 'included', 'above', 'deposit', 'advance', 'received', 'already', 'final', 'overall',
            'fees', 'fee', 'cost', 'and', 'totai', 'tota', 'subtotai', 'item', 'items', 'your', 'you', 'please', 'is', 'as', 'at', 'rate', 'termasuk', 'harga', 'summary', 'down', 'date', 'now', 'by'}


def _foreign(w):
    """The words of a line that no line of totals has ("ABCD SST Bill of Lading": a charge with its tax code, not the tax)."""
    import difflib
    out = []
    for x in re.findall(r"[A-Za-z]{3,}", w):
        x = x.lower()
        if x in _T_WORDS or len(x) >= 5 and difflib.get_close_matches(x, _T_WORDS, 1, .8):
            continue
        out.append(x)
    return out


_TAX_ON = re.compile(r'^\W*(?:(?:add|plus)\b\W*)?(?:sst|gst|vat|(?:sales?\s*(?:&|and)\s*)?(?:service|sales)\s*tax|cukai(?:\s+perkhidmatan)?)\b\W*(?:@?\s*\d{1,2}(?:\.\d+)?\s*%\W*)?(?:on|ke\s+atas)\b(?!.*\b(?:fee|permit|refund|submission)\b)', _F)


def kind_of_total(label):
    """'net' | 'tax' | 'gross' | 'disc' | 'round' | '' — by the words before the figure."""
    w = re.sub(r'\bS[uo0][bhtlf6]\W{0,3}[tl][o0]t[a4][l1i|]\b', 'Sub Total', str(label or '').strip(), flags=_F)            # "Suttotal", "Sub-lotal"
    if not w or len(w) > 70:
        return ''
    if _TAX_ON.match(w):
        return 'tax'                                      # 1D72: "SST 6% on our services": the tax, whatever it is on
    k = _kind_of_total(w)
    if k and (n := len(_foreign(w))) and (n >= 2 or k in ('tax', 'taxin', 'round')):
        return ''
    return k


def _kind_of_total(w):
    if _T_PAID.search(w):
        return 'paid'
    if _T_NOT.search(w):
        return ''
    if _T_TAX.search(w) and re.search(r'\b(?:included|incl\.?|inclusive)\W*(?:above|in\s+(?:the\s+)?(?:total|price|above))?\W*$', w, _F) and not re.search(r'total|amount', w, _F):
        return 'taxin'
    if _T_ROUND.search(w) and not _T_GROSS.search(re.sub(r'\bround\w*', '', w, flags=_F)):
        return 'round'
    if _T_DISC.search(w) and not re.search(r'after|before', w, _F):
        return 'disc'
    incl = re.search(r'\bincl(?:ud\w*|us\w*|\.|\b)|\binc\.?\b|with\s+(?:sst|tax)|after\s+(?:sst|tax)', w, _F)
    excl = re.search(r'\bexcl(?:ud\w*|us\w*|\.|\b)|\bexc\.?\b|before\s+(?:sst|tax)|without|w/?o\s', w, _F)
    if excl and re.search(r'total|amount|amt|jumlah|charges', w, _F):
        return 'net'
    if incl and re.search(r'total|amount|amt|jumlah|payable', w, _F):
        return 'gross'
    if _T_NET.search(w) and not re.search(r'\bnett?\s+total\b', w, _F):
        return 'net'
    if _T_TAX.search(w) and not re.search(r'\btotal\s+amount\b|payable\s+amount', w, _F):
        return 'tax'
    if re.search(r'\bnett?\s+total\b', w, _F):
        return 'nett'                                     # before tax beside a tax, else after a discount: told by the figures
    if _T_GROSS.search(w):
        return 'gross' if not re.fullmatch(r'\W*(?:total|jumlah|t[o0]ta[l1i])\W*(?:rm|myr|\(rm\)|\(myr\))?\W*', w, _F) else 'total'
    return ''


def _figs(cells, eu=False):
    """The figures of some cells in order: [(value, decimals, x0, x1, text)]."""
    out = []
    for c in cells:
        ws = c.words or [(c.x0, c.x1, c.t, c.c)]
        k = 0
        while k < len(ws):
            t = ws[k][2]
            x1 = ws[k][1]
            j = k + 1
            # "RM 1,020.00", "1, 020.00", "( 70.00 )": printed or read apart
            if re.fullmatch(r'(?i)\(?-?(?:RM|MYR|USD|SGD|\$|US\$)\.?:?|[-(]', t) and j < len(ws):
                t, x1, j = (t.strip(':.') + ws[j][2]), ws[j][1], j + 1
                t = re.sub(r'(?i)^(\(?-?)(?:RM|MYR|USD|SGD|US\$|\$)(?=[\d(\-])', r'\1', t)
            if j < len(ws) and re.fullmatch(r'\(?\d{1,3},', t) and re.fullmatch(r'\d{3}(?:\.(?:\d{2,3})?)?\)?', ws[j][2]):      # ("1, 272. 00" too)
                t, x1, j = t + ws[j][2], ws[j][1], j + 1
            if j < len(ws) and re.fullmatch(r'\(?[\d,]*\d\.', t) and re.fullmatch(r'\d{2}\)?', ws[j][2]):
                t, x1, j = t + ws[j][2], ws[j][1], j + 1
            if j < len(ws) and t.startswith('(') and ws[j][2] == ')':
                t, j = t + ')', j + 1
            v = num(t.strip('.,:;') if not re.search(r'\.\d', t) else t.rstrip('.,:;'), eu)
            if v is not None:
                out.append((v[0], v[1], ws[k][0], x1, t))
            k = j
    return out


def totals(rows, start, eu=False, sen=False):
    """The block of totals under the table: {'net','tax','gross','disc','round','words','lines':[(kind, value, row)], 'first': row}."""
    got = {'net': [], 'tax': [], 'gross': [], 'total': [], 'nett': [], 'disc': [], 'round': [], 'paid': [], 'taxin': []}
    lines, first, words, left = [], None, None, None
    for r in rows[start:]:
        cells = r.cells
        full = r.text
        if words is None and re.search(r'(?i)\b(?:ringgit|malaysian?|only|sahaja|cents?|hundred|thousand|ribu|ratus)\b', full) and re.search(r'(?i)hundred|thousand|ratus|ribu|ringgit|only', full):
            w = in_words(full)
            if w is None and r.i + 1 < len(rows):                      # broken over two lines
                w = in_words(full + ' ' + rows[r.i + 1].text)
            if w and w >= 1:
                words = w
        # label cells and their figures, left to right: "Sub Total  8,160.00   SST 6%  489.60"
        k = 0
        while k < len(cells):
            c = cells[k]
            m = re.match(r'^(.*?[A-Za-z%).:])\s*(?:[:=]\s*)?((?:(?:RM|MYR)\s?)?\(?-?\d[\d,.]*\)?(?:\s+(?:(?:RM|MYR)\s?)?\(?-?\d[\d,.]*\)?)*)$', c.t.strip(), _F)
            label, figs = c.t, []
            if m and kind_of_total(re.sub(r'\d+(?:\.\d+)?\s*%.*$', '', m.group(1)) or m.group(1)):
                label = m.group(1)
                cut = len(label.split())
                ws = c.words[cut:] if len(c.words) > cut else []
                from page_cells import Cell
                figs = _figs([Cell(' '.join(w[2] for w in ws), ws[0][0], ws[-1][1], None, ws)], eu) if ws else []
            kind = kind_of_total(re.sub(r'(?:@\s*)?\d+(?:\.\d+)?\s*%', ' ', label).strip(' :@()'))
            if not kind:
                k += 1
                continue
            j = k + 1
            while j < len(cells) and not (re.search(r'[A-Za-z]{3}', re.sub(CURRENCY, '', cells[j].t)) and kind_of_total(cells[j].t)):
                figs += _figs([cells[j]], eu)
                j += 1
            figs = [f for f in figs if not (f[4].endswith('%'))]
            if sen and len(figs) >= 2 and re.fullmatch(r'\d{2}', figs[-1][4]) and figs[-2][0] == int(figs[-2][0]):
                figs = figs[:-2] + [(round(figs[-2][0] + figs[-1][0] / 100, 2), 2, figs[-2][2], figs[-1][3], figs[-2][4] + '.' + figs[-1][4])]
            if figs:
                if first is None and kind != 'disc':
                    first = r.i
                lines.append((kind, [f[0] for f in figs], r.i, label))
                if len(figs) >= 3 and kind in ('gross', 'total', 'net', 'nett') and abs(figs[-3][0] + figs[-2][0] - figs[-1][0]) < .025:
                    got['net'].append((figs[-3][0], r.i))
                    got['tax'].append((figs[-2][0], r.i))
                    got['gross'].append((figs[-1][0], r.i))
                elif got['paid'] and kind in ('gross', 'total', 'nett'):
                    lines.pop()                                                # what is left to pay after a deposit: not the invoice's total
                    left = figs[-1][0]
                else:
                    got[kind].append((figs[-1][0], r.i))
            k = j
    out = _settle(got, words, lines, first)
    if left is not None and got['paid']:
        out['whole'] = round(left + sum(abs(v) for v, _ in got['paid']), 2)       # the balance and what is paid already: the invoice's total again
    return out


def _settle(got, words, lines, first):
    """Which of the figures read are the net, the tax and the total: the set that agrees with itself (and with the words)."""
    out = {'net': None, 'tax': None, 'gross': None, 'disc': None, 'round': None, 'words': words, 'lines': lines, 'first': first, 'ok': False, 'cands': []}
    nets = [v for v, _ in got['net']] + [v for v, _ in got['nett']] + [v for v, _ in got['total']]
    gross = [v for v, _ in got['gross']] + [v for v, _ in got['nett']] + [v for v, _ in got['total']]
    taxes = [v for v, _ in got['tax']]
    discs = [abs(v) for v, _ in got['disc']] + [0.0]
    rounds = [v for v, _ in got['round']] + [0.0]
    out['cands'] = sorted({round(v, 2) for v in nets + gross})
    out['discs'] = [abs(v) for v, _ in got['disc'] if v]
    if got['taxin'] and gross:                                            # "Total 1,110.00   SST 6% included 62.83"
        t, g = got['taxin'][-1][0], gross[-1]
        if .004 < t <= .121 * (g - t) + .02:
            out.update(net=round(g - t, 2), tax=t, gross=g, ok=True, inclusive=True)
            return out
    best = None
    tsum = round(sum(taxes), 2) if len(taxes) > 1 else None
    for g in dict.fromkeys(gross):
        for n in dict.fromkeys(nets):
            for t in list(dict.fromkeys(taxes)) + ([tsum] if tsum else []) + [0.0]:
                if t and not 0 <= t <= .121 * abs(n) + .02:
                    continue
                for d in dict.fromkeys(discs):
                    for rd in dict.fromkeys(rounds):
                        if abs(n - d + t + rd - g) > .021 and not (rd == 0 and got['round'] and abs(n - d + t - g) <= .05):
                            continue
                        same = n == g and not t
                        pts = 4 + (3 if t else 0) + (2 if d else 0) + (1 if rd else 0) - (2 if same else 0) + (4 if words and abs(words - g) < .011 else 0) \
                            + (1 if any(abs(g - v) < .005 for v, _ in got['gross']) else 0) + (1 if any(abs(n - v) < .005 for v, _ in got['net']) else 0) \
                            - (3 if taxes and not t and any(taxes) else 0)
                        if best is None or pts > best[0]:
                            best = (pts, n, t, g, d, rd)
    if best and best[1] == best[3] and not best[2] and not best[4] and any(taxes) and got['net'] and abs(got['net'][0][0] - best[3]) > .011:
        best = None                                                    # before tax, tax and total are printed and one of them is misread: not "the total alone"
    if best:
        _, n, t, g, d, rd = best
        single = n == g and not t and not d
        out.update(net=n, tax=t if t or taxes else None, gross=g, disc=d or None, round=rd or None, ok=not single or bool(words and abs(words - g) < .011), single=single)
    else:
        g = next((v for v, _ in reversed(got['gross'])), None)
        if g is None:
            g = next((v for v, _ in reversed(got['total'] + got['nett'])), None)
        n = next((v for v, _ in got['net']), None)
        t = tsum if tsum is not None else (taxes[-1] if taxes else None)
        out.update(net=n, tax=t, gross=g)
        # one of three misread: the amount in words and the other two tell it
        d0 = next((d for d in discs if d), None)
        if words and g is not None and abs(words - g) > .011 and n is not None and t is not None and abs(n + t - words) < .011:
            out.update(gross=words, ok=True, fixed='total', gross_read=g)
        elif n is not None and d0 and g is not None and g < n + (t or 0):
            # a discount, and the total under it does not fit: the amount in words says it, else it stays a doubt
            hit = next((x for x in dict.fromkeys([t or 0, 0]) if words and abs(n - d0 + x - words) < .011), None)
            out.update(disc=d0)
            if hit is not None:
                out.update(gross=words, tax=hit or out['tax'], ok=True, fixed='total', gross_read=g if abs(g - words) > .011 else None)
        elif words and g is not None and abs(words - g) < .011:
            if n is not None and t is None and 0 < g - n <= .121 * n + .02:
                out.update(tax=round(g - n, 2), ok=True, fixed='tax')
            elif t is not None and n is None:
                out.update(net=round(g - t, 2), ok=True, fixed='net')
        elif g is None and words:
            out.update(gross=words)
    if out['gross'] is None and out['net'] is not None:
        out['assumed'] = out['tax'] is None                          # only the total before tax could be read
        out['gross'] = round(out['net'] - (out['disc'] or 0) + (out['tax'] or 0) + (out['round'] or 0), 2) if out['tax'] is not None else out['net']
    if out['net'] is None and out['gross'] is not None:
        out['net'] = round(out['gross'] - (out['tax'] or 0), 2)
    return out


# ── the table of charges ────────────────────────────────────────────────────────────────────────────────────
_CS = r'(?:\s*[(\[]?\s*(?:in\s+)?(?:rm|myr|usd|sgd|us\$|s\$|\$|ringgit(?:\s+malaysia)?)\s*[)\]]?)?'
_COLS = [
    ('no', r'(?:no|n0|nos|item|item\s*no|bil|#|s\s?/?\s?n[o0]?|sr|line|ln|seq|itm|sl)'),
    ('code', r'(?:charge|item|acc|account|gl|service|stock|product|job)?\s*(?:code|kod)'),
    ('tcode', r'(?:tax|sst|gst)\s*(?:code|type|cat(?:egory)?|ind)'),
    ('trate', r'(?:tax|sst|gst|s/?tax)\s*(?:rate)?\s*\(?%\)?|(?:tax|sst|gst)\s*rate|%|rate\s*%'),
    ('disc', r'disc(?:ount)?\.?\s*(?:%|\(%\)|amt|amount)?' + _CS),
    ('ex', r'(?:ex|exch|exchange|conv\w*)\.?\s*(?:rate)|r\.?o\.?e'),
    ('cur', r'curr?(?:ency)?|ccy'),
    ('sen', r'sen|cts?|cents?|¢|ct\.?'),
    ('gross', r'(?:total|gross|grand\s+total|nett?\s+total|line\s+total)\s*(?:amount|amt)?\s*(?:payable)?' + _CS + r'|(?:total|amount|amt|price)?\s*\(?\s*(?:incl?|including|inclusive|after|with)\.?\s*(?:of\s*)?(?:\d+%\s*)?(?:sst|tax|gst|s/?tax)?\s*\)?' + _CS + r'|total\s*(?:rm|myr)?\s*\(?incl.*'),
    ('net', r'(?:nett?\s*)?(?:amount|amt|jumlah|value|sum|total\s+price|ext(?:ended)?\s*(?:price|amt|amount)?|charges?|fee|fees|price\s+total)' + _CS + r'|nett?' + _CS + r'|(?:total|amount|amt)?\s*\(?\s*(?:excl?|excluding|before|exclusive|w/?o)\.?\s*(?:of\s*)?(?:sst|tax|gst|s/?tax)?\s*\)?' + _CS + r'|sub[\s-]*total' + _CS + r'|taxable\s*(?:amount|amt|value)?' + _CS + r'|(?:rm|myr|ringgit(?:\s+malaysia)?|r\.m\.?)|(?:rm|myr)\s+(?:amount|sen|cts?)|jumlah\s*harga|(?:amount|total)\s*(?:excl|before).*'),
    ('tax', r'(?:\d+(?:\.\d+)?\s*%\s*)?(?:sst|gst|tax|s/?tax|service\s*tax|sales\s*tax|cukai|vat)\s*(?:@?\s*\(?\d+(?:\.\d+)?\s*%\)?)?\s*(?:amt|amount|payable|value)?' + _CS),
    ('rate', r'(?:unit|u)?\s*[/.]?\s*(?:price|rate|cost|harga|charge)(?:\s*(?:/|per)\s*unit|\s*seunit)?' + _CS + r'|(?:price|rate|harga)\s*(?:/|per)\s*\w+' + _CS + r'|unit\s*(?:amount|amt|charge)' + _CS + r'|@|unit\s*' + r'(?:rm|myr)'),
    ('uom', r'u\s?/?\s?o\s?/?\s?m|unit|u\s?/\s?m|um|basis|per|unit\s+of\s+measure(?:ment)?|satuan|unit\s*type'),
    ('qty', r"q'?\s?ty|qnty|quantity|kuantiti|quant|units|volume|vol|pax|no\.?\s*of\s*\w+|qty\s*/?\s*(?:unit|uom)|days?|trips?|hours?|bil\.?\s*unit|w/?m|cbm|rt|kgs?|tonnage"),
    ('x', r'(?:service|job|do|d/o|delivery|trip|loading)?\s*(?:date|tarikh)|(?:d\s?[/.]?\s?o|lorry|truck|vehicle|container|cntr|job|ref(?:erence)?|b/?l|invoice|plate|project|po|docket|ticket|time\s*sheet|size|type|category|hrs|from|to|route|origin|destination|driver|seal|remarks?|account)\.?\s*(?:no|number|ref|#)?'),
    ('desc', r'.*(?:d[eo]scr[il1|]pt[il1|]on|particu[l1i]ars?|butiran|perkara|keterangan|details|nature\s+of).*|desc|(?:type\s+of\s+|our\s+|charge\s+|item\s+)?(?:charges?|services?|items?|works?)(?:\s+rendered)?'),
]
_COLRX = [(t, re.compile(r'^(?:' + p + r')$', _F)) for t, p in _COLS]


def col_type(t):
    s = re.sub(r'\s+', ' ', re.sub(r'^[\W_]+|[\s:.\-_*]+$', '', str(t or '')) if str(t or '').strip() not in ('#', '@', '%') else str(t).strip())
    if not s or len(s) > 60:
        return ''
    s = s.replace('0TY', 'QTY').replace('Oty', 'Qty').replace('OTY', 'QTY').replace('Otv', 'Qty')
    for typ, rx in _COLRX:
        if rx.match(s):
            return typ
    m = re.fullmatch(r"(?:20|40|45)\s*(?:['’′`]|ft|feet)?\s*(?:gp|hc|hq|dc|dv|fr|ot|rf)?\W*((?:unit\s*)?(?:q'?\s?ty|quantity|rate|price|cost))" + _CS, s, _F)
    if m:                                                              # 1D62: "20' Qty", "40HC Rate"
        return 'qty' if re.match(r'(?i)q', m.group(1)) else 'rate'
    return ''


class _Col:
    __slots__ = ('type', 'x0', 'x1', 't')

    def __init__(self, typ, x0, x1, t):
        self.type, self.x0, self.x1, self.t = typ, x0, x1, t

    def __repr__(self):
        return '%s[%s]' % (self.type, self.t)


_GLUED = re.compile(r'(?<=[a-z)%])(?=[A-Z(])|(?<=\))(?=[A-Za-z])|(?<=[A-Z]{2})(?=[A-Z][a-z])')


def _head_cells(r):
    """The column headings of a row: whole cells, or a cell that holds two headings printed close together."""
    out = []
    for c in r.cells:
        t = col_type(c.t)
        ws = c.words or [(c.x0, c.x1, c.t, None)]
        if not t and any(_GLUED.search(w[2]) for w in ws):                # "ItemDESCRIPTION", "RATE (RM)AMOUNT (RM)": printed without a gap
            ws2 = []
            for x0, x1, w, cf in ws:
                at, one = x0, (x1 - x0) / max(1, len(w))
                for p in [p for p in _GLUED.split(w) if p] or [w]:
                    ws2.append((at, at + one * len(p), p, cf))
                    at += one * len(p)
            ws = ws2
        # "No Description", "Qty UOM": two headings close together
        k = next((k for k in (1, 2) if k < len(ws) and t in ('desc', 'qty') and col_type(' '.join(w[2] for w in ws[:k])) in ('no', 'qty', 'code', 'uom')
                  and col_type(' '.join(w[2] for w in ws[k:])) in ('desc', 'uom', 'qty', 'code')), None)
        if k and not (t == 'desc' and re.fullmatch(r'(?i)item|service|charge', ws[0][2]) and len(ws) == 2 and k == 1 and not re.match(r'(?i)desc|part', ws[1][2])):
            out += [_Col(col_type(' '.join(w[2] for w in p)), p[0][0], p[-1][1], ' '.join(w[2] for w in p)) for p in (ws[:k], ws[k:])]
            continue
        if t and (len(ws) == 1 or t != 'desc' or len(ws) <= 5):
            out.append(_Col(t, c.x0, c.x1, c.t))
            continue
        # split into known headings, the fewest pieces
        if t and len(ws) > 1 and t == 'desc' and col_type(ws[0][2]) in ('no', 'qty', 'code', 'uom') and col_type(' '.join(w[2] for w in ws[1:])) == 'desc':
            out += [_Col(col_type(ws[0][2]), ws[0][0], ws[0][1], ws[0][2]), _Col('desc', ws[1][0], ws[-1][1], ' '.join(w[2] for w in ws[1:]))]
            continue
        n = len(ws)
        best = [None] * (n + 1)
        best[0] = (0, [])
        for a in range(n):
            if best[a] is None:
                continue
            for b in range(a + 1, min(n, a + 6) + 1):
                txt = ' '.join(w[2] for w in ws[a:b])
                ty = col_type(txt)
                if ty and not (ty == 'desc' and b - a > 4):
                    cand = (best[a][0] + 1, best[a][1] + [_Col(ty, ws[a][0], ws[b - 1][1], txt)])
                elif b - a == 1:
                    cand = (best[a][0] + 6, best[a][1] + [_Col('?', ws[a][0], ws[b - 1][1], txt)])
                else:
                    continue
                if best[b] is None or cand[0] < best[b][0]:
                    best[b] = cand
        got = best[n][1] if best[n] else []
        if got and sum(1 for g in got if g.type == '?') <= .34 * len(got):
            out += [g for g in got if g.type != '?']
        else:
            out.append(_Col('x', c.x0, c.x1, c.t))
    # 1D29: "Charges | Basis | Qty | Rate | Total (RM)": the first column holds the fees' names (they were taken for amounts, and lost)
    first = next((c for c in out if c.type not in ('no', 'code')), None)
    if first is not None and first.type == 'net' and re.fullmatch(r'\W*(?:charges?|fees?)\W*', first.t, _F) and not any(c.type == 'desc' for c in out) \
            and any(c.type in ('net', 'gross') for c in out if c is not first):
        first.type = 'desc'
    return out


def _beside(r, q):
    """Two rows that are one printed line of a crooked copy: closer than two lines can be, nothing of one over the other. → the row, or None."""
    if not (r.exact and q.exact) or abs(q.y - r.y) > .8 * min(r.h, q.h) or any(a.x0 < b.x1 and b.x0 < a.x1 for a in r.cells for b in q.cells):
        return None
    return type(r)(sorted(r.cells + q.cells, key=lambda c: c.x0), (r.y + q.y) / 2, max(r.h, q.h), True, q.i)


def find_head(rows, start=0):
    """(row index, columns, last row of the heading) of the table's heading, or (None, [], None)."""
    best = None
    for i in range(start, len(rows)):
        r, i0 = rows[i], i
        if i + 1 < len(rows) and len(r.cells) <= 8 and len(rows[i + 1].cells) <= 8 and any(col_type(c.t) for c in r.cells) and any(col_type(c.t) for c in rows[i + 1].cells):
            r = _beside(r, rows[i + 1]) or r
            i = r.i
        if len(r.text) > 170 or len(re.findall(r'\d[\d,]*\.\d{2}\b', r.text)) >= 1:
            continue
        cols = _head_cells(r)
        kinds = [c.type for c in cols]
        money = sum(k in ('net', 'gross', 'rate', 'tax') for k in kinds)
        known = len({k for k in kinds if k not in ('x', '?')})
        unknown = sum(1 for k in kinds if k in ('x', '?'))
        if known < 2 or not money or 'desc' not in kinds and known < 3 or unknown > known + 1:
            continue
        # a line of the letterhead or of the header ("Date  Terms  Amount Due") is not a table's heading
        pts = known * 2 + money + (2 if 'desc' in kinds else 0) - unknown * .5
        end = i
        # a heading over two lines: "Unit" over "Price", "Amount" over "(RM)"
        if i + 1 < len(rows):
            q = rows[i + 1]
            words = [w for c in q.cells for w in c.t.split()]
            if words and not any(re.search(r'\d{2}', w) for w in words) and len(q.text) < 90 and \
                    all(col_type(c.t) or re.fullmatch(r'(?i)[(\[]?\s*(?:rm|myr|usd|%|excl?\.?|incl?\.?|tax|sst|price|rate|amount|amt|no\.?|code|unit|total|\d%|of|sst\)|tax\)|excl\.?\s+\w+|incl\.?\s+\w+)\s*[)\]]?', c.t) for c in q.cells):
                cols2 = _head_cells(q)
                if r.exact:
                    cols = _merge_heads(r, q, cols, cols2)
                elif len(q.cells) == len(r.cells):
                    cols = [_Col(col_type(a.t + ' ' + b.t) or col_type(a.t) or 'x', min(a.x0, b.x0), max(a.x1, b.x1), a.t + ' ' + b.t) for a, b in zip(r.cells, q.cells)]
                end = i + 1
        if best is None or pts > best[0] + 1.5:
            best = (pts, i0, cols, end)
    return (best[1], best[2], best[3]) if best else (None, [], None)


def _merge_heads(r, q, c1, c2):
    out = [_Col(c.type, c.x0, c.x1, c.t) for c in c1]
    for b in c2:
        near = [a for a in out if a.x0 < b.x1 + 3 and a.x1 > b.x0 - 3]
        if near:
            a = max(near, key=lambda a: min(a.x1, b.x1) - max(a.x0, b.x0))
            t = a.t + ' ' + b.t
            a.type, a.t, a.x0, a.x1 = col_type(t) or (a.type if a.type != 'x' else b.type), t, min(a.x0, b.x0), max(a.x1, b.x1)
        else:
            out.append(b)
    out.sort(key=lambda c: c.x0)
    return out


# an atom of a row: one figure, one unit, one code or a run of words
class _Atom:
    __slots__ = ('k', 't', 'x0', 'x1', 'v', 'd', 'c')

    def __init__(self, k, t, x0, x1, v=None, d=0, c=None):
        self.k, self.t, self.x0, self.x1, self.v, self.d, self.c = k, t, x0, x1, v, d, c

    def __repr__(self):
        return '%s:%s' % (self.k, self.t)


# 1D11: a unit printed with its "per" is that unit, not the end of the description ("Seal Fee per")
_PER = re.compile(r'^(?:/\s?|(?:charged?\s+)?per\s+|se(?=[- ]?(?:trip|unit|set|hari|jam)\b)[- ]?)(?=[A-Za-z0-9])', _F)


def is_unit(t):
    t = str(t or '').strip(' .')
    return t.upper() in UNITS or bool(re.fullmatch(r"\d{2}'?\s?(?:GP|HC|HQ|FT|DC|RF|OT|FR)", t, _F))


def _kind(t, eu=False):
    if re.fullmatch(r'\d+(?:\.\d+)?\s?%', t):
        return 'P', float(t.rstrip('% ')), 0
    if re.fullmatch(CURRENCY + r'\.?', t, _F):
        return 'C', None, 0
    n = num(t, eu)
    if n is None and re.fullmatch(r'\d{1,3}[.)]', t):                     # a row number: "1.", "12)"
        return 'N', float(t[:-1]), 0
    if n is not None and not re.fullmatch(r'\d{1,2}[-/]\d{1,2}', t):
        return 'N', n[0], n[1]
    if is_unit(_PER.sub('', t)):                                           # "TRIP", "per trip", "/cntr", "per 40HC"
        return 'U', None, 0
    if _BLANK.match(t) or re.fullmatch(r'\?{1,4}', t):                      # "?": Claude could not make the cell out (a stamp over it)
        return 'B', 0.0, 0
    if _TAXCODE.match(t):
        return 'K', None, 0
    if find_dates(t) and find_dates(t)[0][1] == 0 and find_dates(t)[0][2] >= len(t) - 1:
        return 'D', None, 0
    return 'T', None, 0


_QXR = re.compile(r"^(?P<q>\d{1,5}(?:\.\d{1,3})?)\s*(?P<u>[A-Za-z][A-Za-z/.]{0,9}|\d{2}'?\s?(?:HC|GP|FT|HQ|RF|OT|FR|DC))?\s*(?:x|@|×|\*)\s*(?:RM|MYR|USD)?\s*(?P<r>\d[\d,]*\.\d{2})(?:\s*(?:/|per)\s*[A-Za-z]+)?$", _F)


def _atoms(r, eu=False, code=False, unit=False):
    """Alternatives of the row cut into atoms: a figure at the start or the end of some words may be its row number, its
    quantity — or part of the words ("Lorry 10 Ton")."""
    alts = [([], 0.0)]                                                  # (atoms, what the cuts inside printed cells cost)
    for c in r.cells:
        ws = c.words or [(c.x0, c.x1, c.t, c.c)]
        # figures printed or read in two pieces are one
        joined, k = [], 0
        while k < len(ws):
            x0, x1, t, cf = ws[k]
            j = k + 1
            if re.fullmatch(r'(?i)\(?-?(?:RM|MYR|USD|SGD|\$|US\$)\.?:?', t) and j < len(ws) and num(ws[j][2], eu):
                t, x1, j = ws[j][2], ws[j][1], j + 1
            if j < len(ws) and re.fullmatch(r'\(?\d{1,3}(?:,\d{3})*,', t) and re.fullmatch(r'\d{3}(?:[.,]\d{2})?\)?', ws[j][2]):
                t, x1, j = t + ws[j][2], ws[j][1], j + 1
            if j < len(ws) and re.fullmatch(r'\(?[\d,]*\d\.', t) and re.fullmatch(r'\d{2}\)?', ws[j][2]) and len(ws) > 1 and not (k == 0 and len(t) <= 3 and len(ws) > 2):
                t, x1, j = t + ws[j][2], ws[j][1], j + 1
            if t.lower() == 'per' and j < len(ws) and is_unit(ws[j][2]):
                t, x1, j = 'per ' + ws[j][2], ws[j][1], j + 1
            elif t == '/' and j < len(ws) and is_unit(ws[j][2]):
                t, x1, j = '/' + ws[j][2], ws[j][1], j + 1
            joined.append((x0, x1, t, cf))
            k = j
        kinds = [_kind(w[2], eu) for w in joined]
        cell_kind = _kind(c.t, eu)
        qxr = _QXR.match(c.t)                                             # "3 TRIP x RM 1,035.00": the quantity, unit and price in one cell
        if qxr:
            a = _Atom('Q', c.t, c.x0, c.x1, None, 0, c.c)
            alts = [(x + [a], w_) for x, w_ in alts]
            continue
        if len(joined) == 1 or cell_kind[0] in ('D', 'U'):
            w = joined[0]
            a = _Atom(cell_kind[0], c.t if len(ws) == 1 or cell_kind[0] in ('D', 'U') else w[2], c.x0, c.x1, cell_kind[1] if cell_kind[0] in ('D', 'U') or len(ws) == 1 else kinds[0][1], cell_kind[2] if len(ws) == 1 else kinds[0][2], c.c)
            if cell_kind[0] == 'T' and len(joined) == 1 and len(ws) > 1:
                a = _Atom(kinds[0][0], w[2], w[0], w[1], kinds[0][1], kinds[0][2], c.c)
            alts = [(x + [a], w_) for x, w_ in alts]
            continue

        def cut(lo, hi):
            """words lo..hi are one run of text, the others single atoms"""
            out = [_Atom(kinds[m][0], joined[m][2], joined[m][0], joined[m][1], kinds[m][1], kinds[m][2], joined[m][3]) for m in range(0, lo)]
            if hi > lo:
                out.append(_Atom('T', ' '.join(w[2] for w in joined[lo:hi]), joined[lo][0], joined[hi - 1][1]))
            return out + [_Atom(kinds[m][0], joined[m][2], joined[m][0], joined[m][1], kinds[m][1], kinds[m][2], joined[m][3]) for m in range(hi, len(joined))]
        text = [m for m, k_ in enumerate(kinds) if k_[0] in ('T', 'D')]
        if not text:
            opts = [(cut(0, 0), 0.0)]
        else:
            lo, hi = 0, len(joined)
            tail = hi
            while tail > text[-1] + 1:
                tail -= 1
            head = text[0]
            opts = [(cut(lo, hi), 0.0)]
            if code and head == 0 and len(joined) > 1 and re.fullmatch(r'[A-Z]{1,5}[-_/.]?\d{1,5}[A-Z]?|[A-Z]{2,5}|\d{2,5}[A-Z]{1,3}', joined[0][2]):
                opts.append((cut(1, hi), .2))
            for a in ({0, head} | ({1} if head >= 1 else set())):
                for b in ({hi, tail} | {m for m in range(tail, hi)}):
                    if (a, b) != (lo, hi) and b > a:
                        opts.append((cut(a, b), (.15 if a else 0) + ((.2 if unit else .55) if b < hi and kinds[b][0] == 'U' else .3 if b < hi else 0)))
        if len(alts) * len(opts) > 24:
            opts = opts[:max(1, 24 // len(alts))]
        alts = [(x + o, w_ + v_) for x, w_ in alts for o, v_ in opts]
    return alts


_SKIP_COL = {'qty': .5, 'uom': .5, 'tax': .5, 'tcode': .4, 'no': .5, 'code': .5, 'rate': .6, 'net': 2.0, 'gross': 1.2, 'desc': 1.6, 'x': .3, 'cur': .3, 'ex': .3, 'disc': .3, 'trate': .3, 'sen': .9}
_SKIP_ATOM = {'Q': .4, 'N': 4.0, 'T': 2.5, 'U': 1.0, 'K': .8, 'B': .3, 'C': .2, 'D': .8, 'P': .8}
_COST = {
    'N': {'no': 0, 'qty': 0, 'rate': 0, 'net': 0, 'tax': 0, 'gross': 0, 'disc': .3, 'ex': .3, 'uom': 3, 'desc': 3, 'code': 2.5, 'trate': 1.5, 'tcode': 2.5, 'x': 1.0, 'cur': 4, 'sen': 0},
    'U': {'uom': 0, 'qty': 2, 'desc': 1.5, 'tcode': 2, 'x': 1, 'code': 2, 'cur': 3},
    'K': {'tcode': 0, 'tax': 1.5, 'uom': 2, 'desc': 2, 'code': 1.5, 'x': 1.5, 'cur': 3, 'trate': 1, 'net': 3, 'gross': 3},
    'B': {'no': 2, 'qty': .3, 'rate': .3, 'net': .5, 'tax': .1, 'gross': .5, 'disc': .1, 'ex': .2, 'uom': .4, 'desc': 2.5, 'code': .5, 'trate': .2, 'tcode': .3, 'x': .3, 'cur': 1},
    'T': {'desc': 0, 'x': .5, 'code': 1.0, 'uom': 2.0, 'no': 3},
    'C': {'cur': 0, 'uom': 1.5, 'rate': 1, 'net': 1, 'tcode': 2, 'x': 1, 'desc': 2, 'gross': 1},
    'D': {'x': 0, 'desc': 1.0, 'code': 2},
    'Q': {'uom': 0, 'qty': 0, 'rate': .2, 'x': .2, 'desc': 1.2, 'code': 1.5},
    'P': {'trate': 0, 'tax': 1, 'disc': .5, 'desc': 2, 'tcode': .5, 'x': 1},
}


def _align(atoms, cols, em, exact, cents=False):
    """The atoms of a row put into the columns, in order: (cost, [column index or None per atom])."""
    n, m = len(atoms), len(cols)
    INF = 1e9
    # D[a][b][s]: a atoms and b columns done; s=1 when atom a-1 sits in column b-1 (more words may join it)
    D = [[[INF, INF] for _ in range(m + 1)] for _ in range(n + 1)]
    P = {}
    D[0][0][0] = 0.0

    def put(a, b):
        x, c = atoms[a], cols[b]
        v = _COST[x.k].get(c.type, 4.0)
        if x.k == 'N':
            if c.type == 'no':
                v = 0 if x.d == 0 and 0 < x.v <= 300 and x.v == int(x.v) and a == 0 else 4
            elif c.type == 'qty':
                v = .15 if x.d == 2 else 0
                if x.v is not None and x.v <= 0:
                    v = 2
            elif c.type in ('rate', 'net', 'gross', 'tax'):
                v = 0 if x.d >= 2 else (1.0 if c.type == 'rate' else 3.4) if cents and x.d == 0 else .5 if x.d == 0 and x.v and x.v >= 10 else .9
            elif c.type == 'sen':
                v = 0 if re.fullmatch(r'\d{2}', x.t) else 4
            elif c.type == 'trate':
                v = .1 if x.v in (0, 5, 6, 8, 10) else 3
        elif x.k == 'T':
            if c.type == 'code':
                v = .3 if re.fullmatch(r'[A-Z0-9][A-Z0-9\-_/.]{1,9}', x.t) else 3
            elif c.type == 'uom':
                v = 1.2 if re.fullmatch(r'[A-Za-z/.0-9\' ]{1,10}', x.t) else 3
        if exact:
            gap = max(0.0, x.x0 - c.x1, c.x0 - x.x1)
            off = min(abs(x.x1 - c.x1), abs(x.x0 - c.x0), abs((x.x0 + x.x1) / 2 - (c.x0 + c.x1) / 2))
            v += min(6.0, .9 * gap / em) + min(1.2, .12 * off / em)
            if c.type in ('desc', 'x') and x.k == 'T' and x.x0 >= c.x0 - em:
                v -= min(6.0, .9 * gap / em) + min(1.2, .12 * off / em) - min(.5, .02 * gap / em)
        return v
    for a in range(n + 1):
        for b in range(m + 1):
            for s in (0, 1):
                cur = D[a][b][s]
                if cur >= INF:
                    continue
                if b < m:                                                   # leave the column empty
                    v = cur + _SKIP_COL.get(cols[b].type, .4)
                    if v < D[a][b + 1][0]:
                        D[a][b + 1][0], P[(a, b + 1, 0)] = v, (a, b, s, 'c')
                if a < n:                                                   # leave the atom out
                    v = cur + _SKIP_ATOM[atoms[a].k]
                    if v < D[a + 1][b][s]:
                        D[a + 1][b][s], P[(a + 1, b, s)] = v, (a, b, s, 'a')
                if a < n and b < m:
                    v = cur + put(a, b)
                    if v < D[a + 1][b + 1][1]:
                        D[a + 1][b + 1][1], P[(a + 1, b + 1, 1)] = v, (a, b, s, 'm')
                if a < n and s == 1 and b and cols[b - 1].type in ('desc', 'x'):       # more words of the same column
                    v = cur + .35 + (put(a, b - 1) if atoms[a].k != 'T' else 0) * .8
                    if exact and b < m and atoms[a].x0 > cols[b].x0 - .3 * em:
                        v += 3.0                                             # it stands under the next heading
                    if v < D[a + 1][b][1]:
                        D[a + 1][b][1], P[(a + 1, b, 1)] = v, (a, b, s, 's')
    s = 0 if D[n][m][0] <= D[n][m][1] else 1
    cost = D[n][m][s]
    where = [None] * n
    a, b = n, m
    while a or b:
        pa, pb, ps, w = P[(a, b, s)]
        if w == 'm':
            where[a - 1] = b - 1
        elif w == 's':
            where[a - 1] = b - 1
        a, b, s = pa, pb, ps
    return cost, where


def _near(q, r, a, dq=0, dr=2):
    """quantity × price is the amount, as far as the printed decimals can tell."""
    if q is None or r is None or a is None:
        return False
    tol = .0151 + abs(r) * (.5 * 10 ** -dq if dq else 0) * (1 if dq >= 1 else 0) + abs(q) * (.5 * 10 ** -dr if dr > 2 else 0)
    return abs(q * r - a) <= min(tol, max(.02, abs(a) * .004))


def _values(atoms, where, cols):
    v = {}
    v['figs'] = [x.v for x in atoms if x.k == 'N']
    for x in atoms:
        if x.k == 'Q':
            m = _QXR.match(x.t)
            v.update(qty=float(m.group('q')), qty_d=len(m.group('q').split('.')[1]) if '.' in m.group('q') else 0, rate=float(m.group('r').replace(',', '')), rate_d=2, qxr=True)
            if m.group('u'):
                v['uom'] = m.group('u').upper()
    for x, w in zip(atoms, where):
        if w is None or x.k == 'Q':
            continue
        ty = cols[w].type
        if ty in ('desc', 'x') and cols[w].type == 'desc':
            v['desc'] = (v['desc'] + ' ' + x.t) if v.get('desc') else x.t
            if x.c is not None and re.search(r'[A-Za-z]{3}', x.t):
                v['desc_c'] = min(v.get('desc_c', 100.0), x.c)
        elif ty == 'x':
            v['x'] = (v['x'] + ' ' + x.t) if v.get('x') else x.t
        elif ty in ('no', 'qty', 'rate', 'net', 'tax', 'gross', 'disc', 'ex', 'trate', 'sen'):
            if x.k in ('N', 'P'):
                v[ty], v[ty + '_d'], v[ty + '_c'] = x.v, x.d, x.c
            elif x.k == 'B' and ty in ('tax', 'net', 'gross', 'rate'):
                v[ty + '_blank'] = True
        else:
            v[ty] = _PER.sub('', x.t) if ty == 'uom' and is_unit(_PER.sub('', x.t)) else x.t
    if v.get('sen') is not None and 'sen_d' in v:                                 # "1,250 | 50" under RM and Sen
        k = 'net' if v.get('net') is not None else 'gross' if v.get('gross') is not None else None
        if k and v[k] == int(v[k]):
            v[k], v[k + '_d'] = round(v[k] + v['sen'] / 100, 2), 2
    return v


_NOT_ROW = re.compile(r'\b(?:cheques?|crossed|payable\s+to|account\s+(?:no|payee|name)|e\s*&\s*o\.?\s*e|bank|receipt\s+of|computer\s+generated|signature|continue[ds]?\s+(?:on\s+)?(?:next|page)|c/f|b/f|carried\s+forward|brought\s+forward|page\s+\d+\s+of|(?:invoice\s+)?certification|price\s*/?\s*i?\s*qty\s+checked|passed\s+for|checked\s+by|received\s+by|approved\s+by|verified\s+by)\b', _F)
_SECTION = re.compile(r'^\W*(?:(?:[A-H]|[IVX]{1,4}|\d{1,2})\s?[.)\-:]\s*)?(?:(?:ocean|sea|air|local|origin|destination|import|export|freight|customs?|inland|delivery|port|other|handling|transport(?:ation)?|disbursement|land|terminal|reimbursement|haulage)\s*){1,3}(?:charges?|freight|fees?)?\s*(?:at\s+[\w ]{3,25}|[-–:]\s*[\w ]{0,25})?\s*[:.]?\W*$', _F)


_SUM_CELL = re.compile(r'\W*(?:s[uo0][bhtlf6]|grand|nett?|page|invoice|jumlah)?\W{0,3}(?:[tl][o0]t[a4][l1i|]s?|jumlah(?:\s+(?:kecil|besar))?)\W*(?:(?:amount|payable|due|charges|excl\w*|before|sst|tax|rm|myr)\W*){0,4}', _F)


def table(rows, head, cols, end, tot_from, eu=False):
    """The rows of the table by its columns: [{no, desc, qty, uom, rate, net, tax, gross, …, raw, i}], unpriced lines joined to theirs."""
    body = [r for r in rows[end + 1:tot_from] if not _NOT_ROW.search(r.text) and not (_T_PAID.search(r.text) and any(f[0] < 0 for f in _figs(r.cells)))]      # "Less: deposit paid (260.00)"
    # "oO . Sub Total 6,127.72": a total between or under the charges is none of them (with the tax column beside it, it made the last total)
    body = [r for r in body if not (len(_figs(r.cells, eu)) <= 2 and any(_SUM_CELL.fullmatch(c.t.strip()) for c in r.cells))]
    if not body:
        return [], 0.0
    exact = rows[head].exact if head is not None else body[0].exact
    em = max(4.0, _typical(body))
    amb = []
    for k, c in enumerate(cols):
        opts = [c.type]
        if c.type == 'uom' and re.fullmatch(r'(?i)units?', c.t.strip(' .:')):
            opts = ['uom', 'qty']
        if c.type == 'qty' and re.fullmatch(r'(?i)units|trips?|days?|hours?|vol(?:ume)?', c.t.strip(' .:')):
            opts = ['qty', 'uom']
        if c.type == 'tax' and re.fullmatch(r'(?i)tax|sst|gst', c.t.strip(' .:')):
            opts = ['tax', 'tcode', 'trate']
        if c.type == 'trate':
            opts = ['trate', 'tax']
        if c.type == 'gross' and not any(o.type == 'net' for o in cols):
            opts = ['net']                                                    # one money column under "Total": the amount
        amb.append(opts)
    combos = [[]]
    for o in amb:
        combos = [x + [y] for x in combos for y in o]
        combos = combos[:12]
    atoms = [_atoms(r, eu, any(c.type == 'code' for c in cols), head is not None and any(c.type in ('uom', 'qty') for c in cols)) for r in body]
    figs = [x for a in atoms for x in min(a, key=lambda z: len(z[0]))[0] if x.k == 'N' and (x.d == 2 or x.v and x.v >= 20)]
    cents = sum(x.d == 2 for x in figs) >= max(1, .5 * len(figs)) and not any(c.type == 'sen' for c in cols)
    best = None
    for types in combos:
        cs = [_Col(t, c.x0, c.x1, c.t) for t, c in zip(types, cols)]
        if exact:
            cs = _spread(cs, body, atoms, em)
        total, got = 0.0, []
        for r, alts in zip(body, atoms):
            top = None
            for at, pen in alts:
                c, w = _align(at, cs, em, exact, cents)
                c += pen
                v = _values(at, w, cs)
                q, p, a, t, g = (v.get(k) for k in ('qty', 'rate', 'net', 'tax', 'gross'))
                if q is not None and p is not None and a is not None:
                    c += -1.6 if _near(q, p, a, v.get('qty_d', 0), v.get('rate_d', 2)) or v.get('ex') and _near(q, p * v['ex'], a, v.get('qty_d', 0)) else 1.0
                elif p is not None and a is not None and abs(p - a) < .006:
                    c -= .4
                if a is not None and t is not None and g is not None:
                    c += -1.2 if abs(a + t - g) < .016 else 1.0
                elif a is not None and g is not None and abs(a - g) < .006:
                    c -= .4
                if top is None or c < top[0] - 1e-9:
                    top = (c, v, at, w)
            total += top[0]
            got.append((r, top[1], top[0]))
        if best is None or total < best[0] - .3:
            best = (total, got, cs)
    if not best:
        return [], 0.0
    got = _group(best[1], best[2], em, exact)
    for f in got:
        _own_unit(f)
    return got, best[0]


_TAIL_UNIT = re.compile(r"^(?P<d>.*[A-Za-z)].*?)\s+(?:(?P<p>per\s+|/\s?)(?P<u>[A-Za-z0-9/']{2,9})|(?P<b>CTRS?|CNTRS?|CONT|SHPTS?|CBM|W/M|TRIPS?))$")


def _own_unit(f):
    """1D11: a table copied without its "Unit" heading, or a unit misread by a letter ("/sct"): on a line whose quantity × price is its
    amount, "Seal Fee per 40HC" is the Seal Fee, per 40HC."""
    if f.get('uom') or not f.get('desc') or not _near(f.get('qty'), f.get('rate'), f.get('net'), f.get('qty_d') or 0, f.get('rate_d') or 2):
        return
    m = _TAIL_UNIT.match(f['desc'])
    if not m:
        # left out of the row as the table has no column for it: it stands after the name in the printed line
        t = re.sub(r'\s+', ' ', str(f.get('raw') or ''))
        k = t.find(re.sub(r'\s+', ' ', f['desc']))
        n = re.match(r"\s*(?:per |/ ?)?([A-Za-z0-9/']{2,9})\s+[\d,.]+\s", t[k + len(re.sub(r'\s+', ' ', f['desc'])):]) if k >= 0 else None
        if n and is_unit(n.group(1)) and not n.group(1).isdigit():
            f['uom'] = n.group(1)
        return
    u = m.group('u') or m.group('b')
    if not is_unit(u):
        if m.group('p').strip() != '/':
            return
        import difflib
        near = difflib.get_close_matches(u.upper(), ('SET', 'CNTR', 'SHPT', 'TRIP', 'UNIT', 'CONT', 'CBM', 'LOT', 'DAY'), 1, .6)
        if not near:
            return
        u = near[0]
    f['desc'], f['uom'] = m.group('d'), u


def _spread(cols, body, atoms, em):
    """The columns as wide as what is printed in them: figures stand under their heading, often wider than it."""
    out = [_Col(c.type, c.x0, c.x1, c.t) for c in cols]
    for _ in range(2):
        lo, hi = [[] for _ in out], [[] for _ in out]
        for alts in atoms:
            at = min(alts, key=lambda z: len(z[0]))[0]
            _, w = _align(at, out, em, True)
            for x, k in zip(at, w):
                if k is not None and x.k != 'T':
                    lo[k].append(x.x0)
                    hi[k].append(x.x1)
        for k, c in enumerate(out):
            if len(lo[k]) >= 2:
                lo[k].sort()
                hi[k].sort()
                a, b = lo[k][len(lo[k]) // 2], hi[k][len(hi[k]) // 2]
                nxt = out[k + 1].x0 if k + 1 < len(out) else 1e9
                prv = out[k - 1].x1 if k else -1e9
                c.x0 = min(c.x0, max(a, prv)) if a < c.x1 else c.x0
                c.x1 = max(c.x1, min(b, nxt)) if b > c.x0 else c.x1
    return out


_IS_TOTAL = re.compile(r'^\W*(?:(?:add|less|plus|\+)\s*:?\s*)?(?:(?:sub|grand|nett?|gross)[\s\-.]*(?:total|amount)|(?:total|amount|balance|jumlah)(?:\s+(?:amount|amt|due|payable|before|after|excl\w*\.?|incl\w*\.?|with|of|charges?|sst|tax|gst|service|sales|besar|kecil|keseluruhan|perlu|dibayar|rm|myr))*|(?:sst|gst|service\s*tax|sales\s*tax|s/?tax|tax|cukai)(?:\s+(?:amount|amt|payable|total))*|round\w*(?:\s+adj\w*)?|discount|diskaun)\s*(?:[@(]?\s*\d+(?:\.\d+)?\s*%\s*\)?)?\s*(?:\(?(?:rm|myr)\)?)?\s*[:.]?\W*$', _F)


def _wordy(x):
    w = re.findall(r'[A-Za-z]+', x)
    good = [y for y in w if len(y) >= 3 and re.search(r'[aeiouy]', y, _F)]
    return bool(good) and sum(map(len, good)) >= .4 * max(1, len(re.sub(r'[\s\d.,:/()&-]', '', x)))


def _a_fee(t):
    import fee_map
    return bool(fee_map.classify(str(t or '')).types)


def _words_below(got, money, exact):
    """1D72 · Which lines without an amount belong to the charge under them: "Seal fee" over "as per our quotation | 1 | 42.07 | 42.07" is one charge, the amount
    stands on its last line (its name went to the charge above). The widest gap between two lines parts two charges; where the gaps are alike, the name of a fee
    does not belong to a line that has one already."""
    down, at = set(), [k for k, (_, v, _) in enumerate(got) if money(v)]
    for a, b in zip(at, at[1:]):
        if b - a < 2:
            continue
        rows = [got[k][0] for k in range(a, b + 1)]
        gaps = [q.y - p.y for p, q in zip(rows, rows[1:])]
        if min(gaps) <= 0:
            continue
        big = max(range(len(gaps)), key=lambda g: gaps[g])
        if gaps[big] > max(g for j, g in enumerate(gaps) if j != big) + (1.5 if exact else 3.0):
            down |= set(range(a + 1 + big, b))
        elif _a_fee(got[b - 1][1].get('desc') or got[b - 1][0].text) and not _a_fee(got[b][1].get('desc')) and _a_fee(got[a][1].get('desc')):
            down.add(b - 1)
    return down


def _group(got, cols, em, exact):
    """Lines → charges: the priced line and the words above or below it that belong to it."""
    money = lambda v: v.get('net') is not None or v.get('gross') is not None
    dcol = next((c for c in cols if c.type == 'desc'), None)
    numbered = [v['no'] for _, v, _ in got if v.get('no')]
    by_no = len(numbered) >= 1 and numbered[0] in (1, 2) and all(b == a + 1 or b > a for a, b in zip(numbered, numbered[1:])) and \
        len(numbered) >= .6 * sum(1 for _, v, _ in got if money(v))
    out, pend, section = [], [], ''
    lefts = sorted(next((c.x0 for c in r.cells if re.search(r'[A-Za-z]{3}', c.t)), 0) for r, v, _ in got if money(v))
    left = lefts[len(lefts) // 2] if exact and lefts else None
    first_priced = next((k for k, (_, v, _) in enumerate(got) if money(v)), None)
    last_text = got and not money(got[-1][1]) and _wordy(got[-1][0].text)
    above = first_priced is not None and first_priced > 0 and not last_text and not by_no and \
        sum(1 for a, b in zip(got, got[1:]) if not money(a[1]) and money(b[1])) >= sum(1 for _, v, _ in got if money(v))
    apart, down, named = None, set() if above or by_no else _words_below(got, money, exact), None
    for at_, (r, v, cost) in enumerate(got):
        text = r.text.strip()
        d = (v.get('desc') or '').strip(' |:;,')
        lab = re.split(r'\s(?=(?:RM|MYR)?\s?[\d(][\d,.]*\)?(?:\s|$))', re.sub(r'(?:@\s*)?\d+(?:\.\d+)?\s*%', ' ', text))[0]
        if (_IS_TOTAL.match(lab) or _TAX_ON.match(lab)) and not v.get('no'):                        # a line of totals between or under the charges is no charge
            t = _figs(r.cells)
            if out and t and kind_of_total(lab) == 'tax' and out[-1].get('tax') is None and out[-1].get('net') and 0 < t[-1][0] <= .101 * out[-1]['net'] + .02 and out[-1]['i'] >= r.i - 1 - len(out[-1]['more']):
                out[-1]['tax'], out[-1]['tax_line'] = t[-1][0], True            # the tax of the charge above, on a line of its own
            if pend:
                pend = []
            continue
        if not money(v):
            if v.get('no') and by_no:
                out.append(dict(v, raw=r.wide, i=r.i, y=r.y, desc=d, more=[], section=section))
                continue
            if not _wordy(text) or find_labels(text) and re.search(r':', text) and not re.search(r'(?i)lorry|truck|trip|from|to\b|date|ref|do\b|d/o|container', text):
                continue
            if left is not None and len(r.cells) == 1 and r.cells[0].x0 < left - .5 * em and len(text) < 45 and not by_no and not re.match(r'^[a-z(]', text):
                section = text.strip(' :.-')                                  # a heading stands left of the charges under it
                continue
            if _SECTION.match(text) and len(text) < 45 and not (exact and dcol and r.cells[0].x0 > dcol.x0 + .5 * em and out):
                section, named = text.strip(' :.-'), at_
                continue
            if above or at_ in down:
                pend.append(d or text)
            elif out:
                out[-1]['more'].append(d or text)
                apart = r
            else:
                pend.append(d or text)
            continue
        cur = out[-1] if out else None
        if apart is not None and not d and not v.get('no') and cur is not None and cur['more'] and 0 <= r.y - apart.y <= .9 * max(6.0, r.h):
            d = cur['more'].pop()                                            # one line of a bent page in two pieces: its words stand a little above its figures
        apart = None
        if by_no and not v.get('no') and cur is not None and not money(cur):
            cur.update({k: x for k, x in v.items() if k not in ('desc', 'no') and x is not None})      # the amounts under the words of its number
            if d:
                cur['more'].append(d)
            cur['raw'] += '   ' + r.wide
            continue
        f = dict(v, raw=r.wide, i=r.i, y=r.y, desc=d, more=[], section=section)
        if pend:
            if above or not out or at_ - 1 in down:
                f['desc'] = ' '.join(pend[-3:] + [d]).strip()
            pend = []
        elif named is not None and named == at_ - 1 and re.match(r'(?:[a-z(]|(?:As\s+per|Per|For|Being|Ref)\b)', d) and not _a_fee(d) and _a_fee(section):
            f['desc'] = section + ' ' + d                                        # 1D72: "Ocean Freight" over "as per quotation for the shipment above | 3 | 4,731.12": no heading, its name
        out.append(f)
    out = [f for f in out if money(f) or f.get('no') and f.get('desc')]
    out = [f for f in out if re.search(r'[A-Za-z]{2}', (f.get('desc') or '') + ' '.join(f['more']) + str(f.get('x') or '')) or (f.get('net') or f.get('gross') or 0) > 0]   # a speck read as "0"
    lead = [re.match(r'^(\d{1,3})[.)]?\s+(?=\S)', f.get('desc') or '') for f in out]
    if out and all(lead) and not any(f.get('no') for f in out) and [int(m.group(1)) for m in lead] == list(range(1, len(out) + 1)) and (len(out) > 1 or not any(c.type == 'qty' for c in cols)):
        for f, m in zip(out, lead):
            f['no'], f['desc'] = int(m.group(1)), f['desc'][m.end():]
    for f in out:
        m = re.match(r'^(\d{1,2})[.)]\s+(?=[A-Za-z])', f.get('desc') or '')
        if m and not f.get('no'):
            f['no'], f['desc'] = int(m.group(1)), f['desc'][m.end():]
        m = re.match(r'^(\d{1,4}\.\d{3})\s+(?=[A-Za-z])', f.get('desc') or '')
        if m and f.get('qty') is None and any(c.type == 'qty' for c in cols):          # "4.000 Waiting Time  $5.00  340.00": the quantity in front of the words
            f['qty'], f['qty_d'], f['desc'] = float(m.group(1)), 3, f['desc'][m.end():]
        f['desc'] = re.sub(r'\s+', ' ', f.get('desc') or '').strip(' |:;,-')
        if not f['desc'] and f['more']:
            f['desc'] = f['more'].pop(0)
        if not f['desc']:
            f['desc'] = re.sub(r'\s+', ' ', str(f.get('x') or f.get('code') or ''))
    return out


# ── proof: the lines against each other, against the totals and against the amount in words ───────────────────
_ALIKE = {('6', '8'), ('9', '0'), ('0', '8'), ('5', '6'), ('3', '8'), ('1', '7'), ('2', '7'), ('0', '6'), ('8', '9'), ('5', '8'), ('1', '4'), ('3', '5'), ('5', '9'), ('4', '9'), ('2', '3'), ('0', '3'), ('6', '4'), ('7', '9'), ('5', '3'), ('6', '9')}


_MEASURED = re.compile(r'\b(?:cbm|m3|w/?m|kgs?|tons?|tonnes?|mt|rt|frt|km|lcl|cu)\b', _F)          # what is charged by weight or measure: a quantity with decimals


def slip(a, b, dec=2):
    """b printed, a read: the same figure but for one or two digits a scan mixes up, a lost comma or a lost digit."""
    if a is None or b is None:
        return False
    x, y = (('%.' + str(dec) + 'f') % abs(v) for v in (a, b))
    if x == y:
        return True
    if len(x) == len(y):
        dif = [(p, q) for p, q in zip(x, y) if p != q]
        return len(dif) == 1 or len(dif) == 2 and all((p, q) in _ALIKE or (q, p) in _ALIKE for p, q in dif)
    s, l = sorted((x.replace('.', ''), y.replace('.', '')), key=len)
    return len(l) - len(s) == 1 and any(l[:i] + l[i + 1:] == s for i in range(len(l)))


def _one_digit(a, b):
    """Two amounts that differ in a single figure, one a scan takes for the other."""
    x, y = '%.2f' % abs(a), '%.2f' % abs(b)
    dif = [(p, q) for p, q in zip(x, y) if p != q]
    return len(x) == len(y) and len(dif) == 1 and (dif[0] in _ALIKE or dif[0][::-1] in _ALIKE)


def _points(v, d, most):
    """A figure as read, and what it is when its decimal point was lost or read as a figure."""
    out = [v]
    if v is not None and not d and v == int(v) and v >= 100:
        s = str(int(v))
        for n in range(2, most + 1):
            if len(s) > n:
                out.append(int(s) / 10 ** n)                             # 72500 → 725.00
            if len(s) > n + 1:
                out.append(int(s[:-n - 1] + s[-n:]) / 10 ** n)             # 3600 → 3.00
    return out


def _sum(fees, k='net'):
    return round(sum(f.get(k) or 0 for f in fees), 2)


def _tax_taken(fees):
    """The tax taken for the amount: 85.80 | 5.15, 4,245.00 | 254.70 — to the cent 6 or 8 per cent of the price, line after line."""
    rated = [f for f in fees if f.get('net') is not None and (f.get('rate') or 0) > 0 and not f.get('tax') and f.get('gross') is None]
    if not rated:
        return
    base = lambda f: round((f.get('qty') if f.get('qty') is not None else 1) * f['rate'], 2)
    for r in (6, 8):
        hits = [f for f in rated if f['net'] > .5 and abs(round(base(f) * r / 100, 2) - f['net']) <= .0101]
        rest = [f for f in rated if f not in hits and not (abs(f['net']) < .005 and base(f) > 1)]
        if len(hits) >= 2 and len(hits) > 2 * len(rest):
            for f in rated:
                if f not in rest:
                    f['net'], f['tax'] = base(f), f['net']
                    f['net_c'], f['tax_line'] = f.get('rate_c'), True
            return


def _before_tax(fees):
    """The last column taken for the amount while the line prints amount, tax and total ("40.25  3.22  43.47")."""
    priced = [f for f in fees if f.get('net') is not None]
    if not priced or any(f.get('tax') for f in priced):
        return
    got = []
    for f in priced:
        v = [x for x in f.get('figs') or [] if x is not None]
        a = f['net']
        hit = next(((x, y) for i, x in enumerate(v) for y in v[i + 1:] if .004 < y <= .121 * x + .02 and abs(x + y - a) < .011 and x < a), None)
        if hit is None and a > 5:
            # the amount itself cannot be read ("1,38Q.75 SR  82.85  1,463.60"): the tax and the total of the line tell it, to the cent
            hit = next(((round(a - y, 2), y) for y in reversed(v) if .2 < y < .2 * a and any(abs((a - y) * r / 100 - y) <= .0101 for r in (6, 8))), None)
            if hit is None:                                                 # nor the tax: quantity × price and 6 or 8 per cent on it
                hit = next(((round(q * p, 2), round(a - round(q * p, 2), 2)) for i, q in enumerate(v) for p in v[i + 1:] if q >= .01 and q * p > 5
                            and any(abs(round(q * p, 2) * (100 + r) / 100 - a) <= .0101 for r in (6, 8))), None)
        if hit is None and len(v) >= 3 and v[-1] == a:
            # the total misread beside an amount and its 6 or 8 per cent ("310.00  18.60  320.60"); no tax on the line ("602.00  0.00  600.00")
            hit = next(((x, y) for i, x in enumerate(v[:-1]) for y in v[i + 1:-1] if y > .2 and x > .8 * a and any(abs(x * r / 100 - y) <= .0101 for r in (6, 8)) and slip(a, round(x + y, 2))), None)
            if hit is None and abs(v[-2]) < .1 and slip(v[-3], a):
                hit = (a, 0.0)
        got.append(hit or ((a, 0.0) if v.count(a) >= 2 else None))
    if any(g and g[1] for g in got) and all(got):
        for f, (x, y) in zip(priced, got):
            f['gross'], f['net'], f['tax'], f['tax_last'] = f['net'], x, y, True
            if y and f.get('rate') is not None and not _near(f.get('qty') if f.get('qty') is not None else 1, f['rate'], x, f.get('qty_d', 0), f.get('rate_d', 2)):
                # the columns stand one place off: the quantity and the price are the two figures that make the amount
                v = [z for z in f.get('figs') or [] if z]
                f['qty'], f['rate'] = next(((q, p) for i, q in enumerate(v) for p in v[i + 1:] if p != y and abs(round(q * p, 2) - x) < .011), (None, None))
                f['qty_d'], f['rate_d'] = 0 if f['qty'] is None or f['qty'] == int(f['qty']) else 2, 2
                f['uom'] = f.get('uom') if re.search(r'[A-Za-z]', str(f.get('uom') or '')) else ''


def tax_fits(nets, t):
    """The tax printed is 6, 8, 10 or 5 per cent of the lines or of some of them (told for certain only for a few lines)."""
    if t is None or abs(t) < .005:
        return True
    s = sum(nets)
    if t > .1005 * s + .02:
        return False
    if len(nets) > 7:
        return True
    import itertools
    for n in range(len(nets), 0, -1):
        for part in itertools.combinations(nets, n):
            b = sum(part)
            if any(abs(b * r / 100 - t) <= .011 + .005 * n for r in (6, 8, 10, 5)):
                return True
    return False


def _taxed_at(a, t):
    """t is 6, 8, 10 or 5 per cent of a, to the cent."""
    return bool(a) and t is not None and any(abs(a * r / 100 - t) <= .0101 for r in (6, 8, 10, 5))


def _row_tax(fees):
    """Lines that print amount, tax and total: the one of the three the other two speak against is put right. → how many lines stay
    that contradict themselves."""
    left = 0
    for f in fees:
        a, t, g = f.get('net'), f.get('tax'), f.get('gross')
        if a is None or t is None or g is None or abs(a + t - g) <= .011:
            continue
        ways = [(k, v) for k, v, ok in (('tax', round(g - a, 2), _taxed_at(a, round(g - a, 2)) or abs(g - a) <= .011), ('gross', round(a + t, 2), _taxed_at(a, t)),
                                        ('net', round(g - t, 2), _taxed_at(round(g - t, 2), t))) if ok and slip(f[k], v)]
        if len(ways) == 1:
            k, v = ways[0]
            f[k + '_read'], f[k] = f[k], v
        else:
            left += 1
    return left


def _zero_ways(v, most=3):
    """A figure, and what it is when some of its 6s and 8s are zeros with a stroke or a dot through them: [(value, changes)]."""
    import itertools
    if v is None:
        return [(None, 0)]
    s = '%.2f' % abs(v)
    at = [i for i, ch in enumerate(s) if ch in '68' and i]
    out = [(v, 0)]
    for n in range(1, min(most, len(at)) + 1):
        for pick in itertools.combinations(at, n):
            out.append((float(''.join('0' if i in pick else ch for i, ch in enumerate(s))) * (1 if v >= 0 else -1), n))
    return out


def as_zeros(fees, tot):
    """The page with those of its 6s and 8s taken for zeros (a typewriter's 0 has a stroke or a dot) that make every line agree with itself
    — amount + tax = total, quantity × price = amount — and the lines with the totals. → (fees, tot) or None when there is no one such way."""
    import copy
    import itertools
    if tot.get('disc') or tot.get('round'):
        return None
    N, T, G = tot.get('net'), tot.get('tax'), tot.get('gross')
    if G is None and N is None or any(f.get('net') is None for f in fees) or not fees:
        return None
    opts, told = [], 0
    for f in fees:
        q, ways = f.get('qty'), []
        for a, ca in _zero_ways(f['net']):
            for g, cg in _zero_ways(f.get('gross')):
                for t, ct in _zero_ways(f.get('tax')):
                    ok = None
                    if t is not None and g is not None:
                        ok = abs(a + t - g) <= .011 and (abs(t) < .005 or _taxed_at(a, t))
                    elif g is not None:
                        ok = abs(a - g) <= .011 or _taxed_at(a, round(g - a, 2))
                    elif t is not None and abs(t) > .005:
                        ok = _taxed_at(a, t)
                    if ok is False:
                        continue
                    for p, cp in _zero_ways(f.get('rate'), 2):
                        fits = _near(q if q is not None else 1, p, a, f.get('qty_d', 0), f.get('rate_d', 2)) if p is not None else None
                        if fits is False and (q is not None or cp):
                            continue
                        ways.append((ca + cg + ct + cp, not (ok or fits), a, t, g, p))
        if not ways:
            return None
        ways.sort(key=lambda w: w[:2])
        told += not ways[0][1]
        seen, mine = set(), []
        for w in ways:
            if w[2] not in seen and w[0] <= ways[0][0] + (1 if w[1] else 0):
                seen.add(w[2])
                mine.append(w)
        opts.append(mine[:4])
    size = 1
    for o in opts:
        size *= len(o)
    if size > 3000 or told < max(1, .5 * len(fees)):
        return None
    hits = []
    for pick in itertools.product(*opts):
        S = round(sum(w[2] for w in pick), 2)
        St = round(sum(w[3] or 0 for w in pick), 2)
        c = sum(w[0] for w in pick)
        for n, cn in _zero_ways(N):
            if n is not None and abs(S - n) > .011 and not (G is not None and abs(n - G) < .005):
                continue
            for t, ct in _zero_ways(T):
                if t is not None and St and abs(St - t) > .011 + .005 * len(fees):
                    continue
                tx = t if t is not None else St
                for g, cg in _zero_ways(G):
                    if g is not None and abs(S + tx - g) > .011:
                        continue
                    if not c and (cn or ct or n is None or not t):          # nothing in the lines speaks for it: a line of 80.00 not seen makes a 6 or an 8 of the total a 0 as well
                        continue
                    hits.append((c + cn + ct + cg, pick, S if n is None or abs(S - n) <= .011 else n, t, g))
    hits.sort(key=lambda h: h[0])
    if not hits or not hits[0][0] or len(hits) > 1 and hits[1][0] == hits[0][0] and [w[2] for w in hits[1][1]] != [w[2] for w in hits[0][1]]:
        return None
    _, pick, n, t, g = hits[0]
    out = []
    for f, w in zip(fees, pick):
        f = copy.deepcopy(f)
        if abs(f['net'] - w[2]) > .004:
            f['net_read'] = f['net']
        f['net'], f['tax'], f['gross'], f['rate'] = w[2], w[3], w[4], w[5]
        out.append(f)
    new = {round(x, 2): y for x, y in ((N, n), (T, t), (G, g)) if x is not None}
    lines = [(k, [new.get(round(v, 2), v) for v in vs], i, x) for k, vs, i, x in tot.get('lines') or []]
    return out, dict(tot, net=n if N is not None else None, tax=t, gross=g, ok=True, lines=lines, cands=[new.get(round(v, 2), v) for v in tot.get('cands') or []])


def solve(fees, tot, taxed=False):
    """The charges proved with the printed totals; a figure two proofs agree on replaces one misread. → dict"""
    notes, doubts = [], []
    typed = bool(tot.get('typed'))                                       # a PDF's own text: nothing misread, a quantity or price that does not fit is printed so
    if not typed and sum(1 for f in fees if f.get('net') is not None and f.get('net_d') == 2) >= max(2, .6 * len(fees)):
        # "Ref DO 10234 … 7": a speck in the amount column, read without decimals where the others have them, is no charge
        for f in [f for f in fees if f.get('net') is not None and f.get('net_d') == 0 and f['net'] < 100 and (f.get('net_c') or 0) < 60 and f.get('rate') is None and f.get('qty') is None and f.get('gross') is None and f.get('net_c') is not None]:
            k = fees.index(f)
            if k:
                fees[k - 1].setdefault('more', []).append(f.get('desc') or '')
            fees = fees[:k] + fees[k + 1:]
    for f in fees:
        a, t, g, q, p = (f.get(k) for k in ('net', 'tax', 'gross', 'qty', 'rate'))
        if a is None and g is not None:
            f['net'] = a = round(g - (t or 0), 2)
        if a is not None and g is not None and t is None and .004 < g - a <= .121 * a + .02:
            f['tax'] = t = round(g - a, 2)
        # a decimal point the scan lost or read as a figure ("3600" for 3.00, "72500" for 725.00): the reading that fits its line
        if p is not None and not _near(q if q is not None else 1, p, a, f.get('qty_d', 0), f.get('rate_d', 2)):
            ways = []
            for i, q2 in enumerate(_points(q, f.get('qty_d', 0), 3)):
                for j, p2 in enumerate(_points(p, f.get('rate_d', 2), 2)):
                    for k, a2 in enumerate(_points(a, f.get('net_d', 2), 2)):
                        if (i or j or k) and q2 is not None and a2 is not None and _near(q2, p2, a2, 2, 2):
                            ways.append((bool(i) + bool(j) + 1.5 * bool(k), q2, p2, a2))
            if ways:
                _, f['qty'], f['rate'], f['net'] = min(ways)
                f['qty_d'] = f['rate_d'] = 2
                q, p, a = f['qty'], f['rate'], f['net']
        if a is None and p is not None:                                       # the amount cannot be read: quantity × price
            f['net'], f['net_how'] = round((q if q is not None else 1) * p * (f.get('ex') or 1), 2), 'quantity × price'
            a = f['net']
        # one column of money under two headings ("Price" and "Amount" for one unit)
        if q is None and p is not None and a is not None and p > 0 and abs(a / p - round(a / p)) < .0005 and 1 < a / p <= 60 and not f.get('ex'):
            f['qty'], f['qty_how'] = float(round(a / p)), 'amount ÷ price'
    _tax_taken(fees)
    _before_tax(fees)
    clash = 0 if typed else _row_tax(fees)
    N, T, G, W = tot.get('net'), tot.get('tax'), tot.get('gross'), tot.get('words')
    B = tot.get('whole')
    if B is not None and G is not None and abs(B - G) > .011 and slip(G, B) and not (W and abs(W - G) < .011):
        notes.append('The printed total was read as %s; the balance due and the amount paid say %s' % (format(G, ',.2f'), format(B, ',.2f')))
        N, G = (B if N is not None and abs(N - G) < .011 else N), B
    if tot.get('gross_read') is not None and W:
        notes.append('The printed total was read as %s; the amount in words and the other figures say %s' % (format(tot['gross_read'], ',.2f'), format(W, ',.2f')))
    D, RD = tot.get('disc') or 0, tot.get('round') or 0
    free = [f for f in fees if f.get('net') is None and f.get('net_blank')]          # "FOC", "-" in the amount column
    priced = [f for f in fees if f.get('net') is not None]
    rowq = lambda f: _near(f.get('qty') if f.get('qty') is not None else 1, f.get('rate'), f['net'], f.get('qty_d', 0), f.get('rate_d', 2)) or \
        f.get('ex') and f.get('rate') is not None and _near(f.get('qty') or 1, f['rate'] * f['ex'], f['net'], f.get('qty_d', 0))
    eq = lambda a, b, tol=.011: a is not None and b is not None and abs(a - b) <= tol
    goals = {}                                                             # what the lines may add up to: value → what it proves

    def goal(v, why):
        if v is not None:
            goals.setdefault(round(v, 2), why)
    if tot.get('ok') and N is not None:
        goal(N, 'net')
    for v in [N] + [x for k, vs, _, _ in tot.get('lines') or [] if k in ('net', 'nett', 'total', 'gross') for x in vs[-1:]]:
        goal(v, 'printed')
    if G is not None:
        goal(round(G - (T or 0) + D - RD, 2), 'total less tax')
    if W:
        goal(round(W - (T or 0) + D - RD, 2), 'words')
    S = _sum(priced)
    if not T and G is not None and any(f.get('tax_line') or f.get('tax_last') for f in priced):
        goal(round(G - _sum(priced, 'tax') + D - RD, 2), 'the total less the tax of the lines')
    whole = bool(priced) and len(priced) == len(fees) - len(free)
    before_disc = {}
    if not D and G is not None and whole:
        # "Less discount (40.00)" straight over the total, no sub-total before it: the lines less the discount come to the total
        for d in tot.get('discs') or []:
            v = round(G - (T or 0) + d - RD, 2)
            if .004 < d < .6 * max(S, v) and v not in goals:
                goal(v, 'the total and the discount')
                before_disc[v] = d
    if whole and T and G is not None and eq(S, G) and not eq(S, N) and .004 < T <= .121 * (G - T) + .02:
        # the lines are printed with the tax in them: each less its tax — when that comes to the total before tax
        rt = next((r for r in (6, 8, 10, 5) if abs((G - T) * r / 100 - T) < .02 + .005 * len(priced)), None)
        if rt and eq(_sum([{'net': round(f['net'] / (1 + rt / 100), 2)} for f in priced]), G - T, .01 + .005 * len(priced)):
            for f in priced:
                f['gross'], f['net'] = f['net'], round(f['net'] / (1 + rt / 100), 2)
                f['tax'], f['rate'] = round(f['gross'] - f['net'], 2), None
            off = round(G - T - _sum(priced), 2)
            if off:
                big = max(priced, key=lambda f: f['net'])
                big['net'], big['tax'] = round(big['net'] + off, 2), round(big['tax'] - off, 2)
            notes.append('The amounts on the lines include the tax (%g%%): each is shown before tax' % rt)
            N = round(G - T, 2)
            goals = {N: 'the total less the tax'}
        else:
            doubts.append('tax')
            goals.pop(round(G, 2), None)
        S = _sum(priced)
    if whole and goals and not any(eq(S, g, .004) for g in goals):
        # a cent off: the last figure of one amount misread ("36.40" for 3.31 × 11.00) — its quantity × price and the printed total say which
        for f in priced:
            v = round((f.get('qty') if f.get('qty') is not None else 1) * f['rate'] * (f.get('ex') or 1), 2) if f.get('rate') is not None else None
            if v is not None and .004 < abs(v - f['net']) < .095 and slip(f['net'], v) and any(eq(round(S - f['net'] + v, 2), g, .004) for g in goals):
                f['net_read'], f['net'] = f['net'], v
                S = _sum(priced)
                break
    tol = .011 + .005 * max(0, len(priced) - 3)                            # rounding of each line
    hit = next((g for g in goals if eq(S, g, .011)), None)
    if hit is None:
        hit = next((g for g in goals if eq(S, g, min(.05, tol))), None)
    # 1D71: a tax printed as 0.00 on a PDF's own text is no tax: the lines are the total (three sections, "SST 0.00": only the first one was taken)
    if hit is not None and taxed and not T and not (typed and T == 0) and G is not None and eq(S, G) and not (N is not None and not eq(N, G)):
        # a table with a tax column whose lines come to the last total: before tax only when no line has any tax
        if not all(f.get('tax') == 0 or f.get('tax_blank') or f.get('gross') is not None and f.get('gross_c') is None and eq(f['gross'], f['net']) or f.get('gross') is not None and eq(f['gross'], f['net']) for f in priced):
            hit = None
            goals.pop(round(S, 2), None)
            doubts.append('tax')
    St = _sum(priced, 'tax')
    if hit is None and whole:
        # one line's amount misread: its quantity × price (or total less tax) makes the sum right
        for f in priced:
            other = []
            if f.get('rate') is not None:
                other.append((round((f.get('qty') if f.get('qty') is not None else 1) * f['rate'] * (f.get('ex') or 1), 2), 'quantity × price'))
            if f.get('gross') is not None:
                other.append((round(f['gross'] - (f.get('tax') or 0), 2), 'total less tax'))
            for v, why in other:
                # only a figure that can have been misread for the other: a line not seen at all can make the same difference by chance
                if not slip(f['net'], v) and (f.get('net_c') is None or f['net_c'] >= 60):
                    continue
                g = next((g for g in goals if v > 0 and abs(v - f['net']) > .011 and eq(round(S - f['net'] + v, 2), g)), None)
                if g is not None:
                    notes.append('%s: the amount was read as %s; %s and the printed total both say %s' % (f['desc'][:50] or 'a line', format(f['net'], ',.2f'), why, format(v, ',.2f')))
                    f['net_read'], f['net'], hit = f['net'], v, g
                    break
            if hit is not None:
                break
        if hit is None:
            # one amount read with a wrong digit, no price printed beside it: the total says which — only when a single line can be it
            ways, v_less = [], lambda x: x[1] < x[0]['net'] - .055 and x[0].get('net_c') is not None and _one_digit(x[0]['net'], x[1]) and \
                not any(f is not x[0] and eq(f['net'], x[0]['net'] - x[1]) for f in priced)      # (nor a line that is no charge)
            for g in goals:
                for f in priced:
                    v = round(g - (S - f['net']), 2)
                    if v > 0 and abs(v - f['net']) > .011 and slip(f['net'], v) and not rowq(f):
                        ways.append((f, v, g))
            if len({(id(f), v) for f, v, g in ways}) == 1 and v_less(ways[0]) and (tot.get('ok') and N is not None and T and eq(N + T, G) or W and any(k in ('gross', 'total', 'nett') and eq(vs[-1], W) for k, vs, _, _ in tot.get('lines') or [])):
                # the lines come to more than a total that proves itself: no line left out can be the reason, only this figure
                f, v, hit = ways[0]
                f['net_read'], f['net'] = f['net'], v
                if f.get('gross') is not None and f.get('tax') is not None:
                    f['gross'] = round(v + f['tax'], 2)
                notes.append('%s: the amount was read as %s; the printed total says %s' % (f['desc'][:50] or 'a line', format(f['net_read'], ',.2f'), format(v, ',.2f')))
            elif len({(id(f), v) for f, v, g in ways}) == 1 and (tot.get('ok') or W):
                # said, not changed: a line that was not seen at all would make the same difference
                f, v, _ = ways[0]
                f['maybe'] = v
                notes.append('%s: read as %s; the lines come to the printed total only if it is %s' % (f['desc'][:50] or 'a line', format(f['net'], ',.2f'), format(v, ',.2f')))
    S = _sum(priced)
    if hit is not None and hit in before_disc:
        D, N, tot = before_disc[hit], S, dict(tot, disc=before_disc[hit], net=S)
    proved = hit is not None and whole
    if proved and any(f.get('gross') is not None and not -.021 <= f['gross'] - f['net'] <= .121 * abs(f['net']) + .02 for f in priced):
        proved, hit = False, None                                       # a line's total that is not its amount and a tax: another column was taken for the amounts
    if proved and sum(1 for f in priced if not f['net'] and (f.get('rate') or 0) > 0 and f.get('qty') != 0) >= max(1, .5 * len(priced)):
        proved, hit = False, None                                       # prices without amounts: another column was taken for the amounts
    if proved and not typed and sum(1 for f in priced if (f.get('rate') or 0) > 0 and f['net'] < .125 * f['rate'] and not rowq(f)) >= max(2, .5 * len(priced)):
        proved, hit = False, None                                       # ... amounts of an eighth of the price at most: that is the tax
    if proved and clash:
        proved, hit = False, None                                       # a line whose amount and tax do not make its total: more than the sum is misread
    if proved and G is not None and not tot.get('assumed') and not eq(G, S - D + (T or 0) + RD, .05) and not -.05 <= G - (S - D + RD) <= .121 * S + .02 and not (W and eq(W, S - D + (T or 0) + RD, .05)):
        proved, hit = False, None                                       # the lines come to a sub-total, not to the invoice's total: more lines follow
    how = goals.get(hit) if proved else None
    # every line right by itself, and the amount in words says the same total: a printed figure was misread. (A total that only
    # looks like the sum is no proof: a line of 50.00 not seen changes one digit of it.)
    if not proved and whole and priced and W and all(rowq(f) for f in priced):
        gg = round(S - D + (T or 0) + RD, 2)
        if eq(gg, W):
            G, N, proved, how = W, S, True, 'every line and the amount in words'
    if proved:
        # amounts copied onto each other's lines: every quantity × price that does not fit its own line is the amount of another one
        off = [(f, round((f.get('qty') if f.get('qty') is not None else 1) * f['rate'], 2)) for f in priced if f.get('rate') is not None and not rowq(f) and not f.get('ex') and not f.get('disc')]
        if len(off) >= 2 and sorted(v for _, v in off) == sorted(round(f['net'], 2) for f, _ in off):
            notes.append('The amounts of %s stood on each other\'s lines as read; quantity × price says which is which' % ' and '.join((f['desc'] or 'a line')[:40] for f, _ in off[:3]))
            for f, v in off:
                f['net_read'], f['net'], f['swapped'] = f['net'], v, True
                f['tax'] = f['gross'] = None
        # quantity and price made right by the amount
        for f in priced:
            q, p, a = f.get('qty'), f.get('rate'), f['net']
            if p is None or rowq(f) or f.get('ex') or f.get('disc'):
                continue
            q_ = a / p if p else 0
            if typed and q is not None:
                f['odd'] = True
            elif q is not None and p and q_ > 0 and abs(q_ - round(q_, 3)) < 5e-4 and slip(q, round(q_, 3), 3 if q_ != round(q_, 2) else 2 if q_ != round(q_) else 0):
                other = q and slip(p, round(a / q, 2)) and _near(q, round(a / q, 2), a, f.get('qty_d', 0))
                sure = (f.get('qty_c') or 80) - (f.get('rate_c') or 80)
                if other and (sure > 10 or sure > -10 and '$' in str(f.get('raw') or '')):          # "2   $20.00   1,040.00": 2 × 520.00, not 52 × 20.00
                    f['rate_read'], f['rate'] = p, round(a / q, 2)
                else:
                    f['qty_read'], f['qty'] = q, round(q_, 3)
                    if other and sure > -10:
                        f['odd'] = True                                  # either of the two may be the one misread: shown
            elif q and slip(p, round(a / q, 2)) and _near(q, round(a / q, 2), a, f.get('qty_d', 0)):
                f['rate_read'], f['rate'] = p, round(a / q, 2)
            elif q is None and .01 < q_ and (abs(q_ - round(q_)) < .0015 or _MEASURED.search(str(f.get('uom') or '')) or _MEASURED.search(f.get('desc') or '')):
                f['qty'], f['qty_how'] = round(q_, 3), 'amount ÷ price'
            elif q is None and len(whole_ := [n for n in range(2, 41) if abs(round(a / n, 2) * n - a) < .001 and slip(p, round(a / n, 2))]) == 1:
                # no quantity read, and a price that goes into the amount only with one of its figures changed: 60.60 = 4 × 15.15, read 18.15
                f['qty'], f['qty_how'], f['rate_read'], f['rate'] = float(whole_[0]), 'amount ÷ price', p, round(a / whole_[0], 2)
            else:
                f['odd'] = True                                          # quantity, price and amount do not fit: shown
        if N is None or not eq(N, S, .05):
            N = S
        if St and (T is None or not T) and (tot.get('assumed') or G is not None and eq(G, N)) and any(k == 'tax' for k, *_ in tot.get('lines') or []) | bool(tot.get('assumed')):
            T, G = St, round(N - D + St + RD, 2)                         # the total with tax could not be read: worked out from the lines
            doubts.append('total')
        # the tax and the total: what is printed, when the two agree with the lines; else the one a second proof speaks for
        if W and eq(W, N - D + (T or 0) + RD, .05):
            if G is not None and not eq(G, W):
                notes.append('The printed total was read as %s; the amount in words, the lines and the tax say %s' % (format(G, ',.2f'), format(W, ',.2f')))
            G = W
        elif W and not T and G is not None and not eq(W, G) and -.011 <= W - (N - D + RD) <= .121 * N + .02:
            if eq(G, N - D + RD) and not tax_fits([f['net'] for f in priced], round(W - G, 2)):
                notes.append('The amount in words says %s, the printed total %s' % (format(W, ',.2f'), format(G, ',.2f')))
            else:
                G = W
        elif W and G is not None and not eq(W, G) and not T and abs(W - G) > .055:
            notes.append('The amount in words says %s, the printed total %s' % (format(W, ',.2f'), format(G, ',.2f')))
        if G is None and W:
            G = W
        if G is not None:
            t = round(G - N + D - RD, 2)
            if T is not None and T and eq(T, t, .05):
                pass
            elif T is not None and T:
                exact = lambda x: any(eq(round((N - D) * r / 100, 2), x, .011) for r in (6, 8, 10, 5)) or St and eq(St, x, .005 + .005 * len(priced))
                by_t, by_g = exact(T), exact(t) and 0 < t <= .121 * N + .02
                if by_t and not by_g:
                    notes.append('The printed total was read as %s; the lines and the tax come to %s' % (format(G, ',.2f'), format(N - D + T + RD, ',.2f')))
                    G = round(N - D + T + RD, 2)
                elif by_g and not by_t:
                    notes.append('The tax was read as %s; the lines and the printed total say %s' % (format(T, ',.2f'), format(t, ',.2f')))
                    T = t
                elif slip(G, round(N - D + T + RD, 2)) and not slip(T, t):       # the total one misread digit away, the tax several
                    notes.append('The printed total was read as %s; the lines and the tax come to %s' % (format(G, ',.2f'), format(N - D + T + RD, ',.2f')))
                    G = round(N - D + T + RD, 2)
                else:
                    doubts.append('total')
            elif .004 < t <= .055 and N > 5:
                T, RD = (0.0 if T is not None else None), round(RD + t, 2)     # a cent or two between the lines and the total: rounding, no tax
                tot = dict(tot, round=RD)
            elif t > .004:
                # a tax nobody printed: only when it is a tax by its size, on a page that speaks of one
                if t <= .121 * N + .02 and (taxed or tot.get('taxed') or T == 0) and tax_fits([f['net'] for f in priced], t) or St and eq(St, t):
                    T = t
                else:
                    doubts.append('total')
            elif t < -.05:
                doubts.append('total')
            else:
                T = 0.0 if T is not None else None
        elif St:
            T, G = St, round(N + St, 2)
    else:
        if G is not None and N is not None and T is None and .004 < G - N <= .121 * N + .02:
            T = round(G - N, 2)
        doubts.append('amounts')
    if proved and T and St and not eq(St, T, .02 + .005 * len(priced)):
        # the tax of the lines does not add up to the tax printed: a line's tax misread — amount × rate tells it
        rate = next((r for r in (6, 8, 10, 5) if any(f.get('tax') and abs(f['net'] * r / 100 - f['tax']) < .011 for f in priced)), None)
        if rate:
            for f in priced:
                if f.get('tax') and abs(f['net'] * rate / 100 - f['tax']) > .011 and abs(St - f['tax'] + round(f['net'] * rate / 100, 2) - T) < .03:
                    f['tax'] = round(f['net'] * rate / 100, 2)
                    break
    for f in priced:
        if f.get('tax') is not None and f.get('tax') > .121 * abs(f['net']) + .02:
            f['tax'] = None
        f['gross'] = round(f['net'] + f['tax'], 2) if f.get('tax') is not None else f.get('gross')
    if proved and free:
        fees = [f for f in fees if f not in free]                            # nothing charged: no charge line
    if not proved and not priced:
        doubts = ['no charge lines'] if 'no charge lines' not in doubts else doubts
    return {'rows': fees, 'net': N, 'tax': T, 'gross': G, 'disc': tot.get('disc'), 'round': tot.get('round'), 'proved': proved, 'how': how,
            'rowproof': bool(priced) and all(rowq(f) for f in priced), 'notes': notes, 'doubts': doubts}


_SIZE_HEAD = r"(?<![\d.])(20|40|45)\s*(?:['’′`]|ft\b|feet\b)?\s*(gp|hc|hq|dc|dv|fr|ot|rf)?"
_QTY_HEAD, _RATE_HEAD = r"(?:q'?\s?ty|quantity|no\.?\s+of\s+(?:cntr|container)s?|units?)", r'(?:unit\s*)?(?:rate|price|u/?\s?price|cost)'


def _by_size(rows, head, end, start):
    """1D62: a quantity and a price for each size of container on one line ("20' Qty | 20' Rate | 40' Qty | 40' Rate | Total"): a charge for each size, as quotations write them.
    The lines of the table as charges, or None on any other page (or when a line does not come to its amount)."""
    if head is None:
        return None
    spec = []                                                          # [('q' | 'r', size, middle of the heading)] from left to right
    one = [(c, re.fullmatch(r'\W*(?:%s\W*(?P<a>%s|%s)|(?P<b>%s|%s)\W*%s)%s\W*' % (_SIZE_HEAD, _QTY_HEAD, _RATE_HEAD, _QTY_HEAD, _RATE_HEAD, _SIZE_HEAD, _CS), c.t.strip(), _F))
           for r in rows[head:end + 1] for c in r.cells]
    for c, m in one:
        if m:
            size = (m.group(1) or m.group(5)) + (m.group(2) or m.group(6) or "'").upper().replace('HQ', 'HC').replace('DC', 'GP').replace('DV', 'GP')
            spec.append(('q' if re.fullmatch(_QTY_HEAD, m.group('a') or m.group('b'), _F) else 'r', size, (c.x0 + c.x1) / 2))
    if not spec:                                                       # the sizes over the heading, "Qty  Rate" under each of them
        for k in range(max(0, head - 1), end + 1):
            over = [re.fullmatch(r'\W*%s(?:\s*(?:container|cntr))?\W*' % _SIZE_HEAD, c.t.strip(), _F) for c in rows[k].cells]
            sizes = [m.group(1) + (m.group(2) or "'").upper().replace('HQ', 'HC').replace('DC', 'GP').replace('DV', 'GP') for m in over if m]
            if len(sizes) >= 2 and k + 1 < len(rows):
                under = [('q' if re.fullmatch(r'\W*' + _QTY_HEAD + r'\W*', c.t.strip(), _F) else 'r', (c.x0 + c.x1) / 2) for c in rows[k + 1].cells
                         if re.fullmatch(r'\W*(?:%s|%s)%s\W*' % (_QTY_HEAD, _RATE_HEAD, _CS), c.t.strip(), _F)]
                if len(under) == 2 * len(sizes):
                    spec = [(a, sizes[n // 2], x) for n, (a, x) in enumerate(under)]
                    end = max(end, k + 1)
                    break
    n = len(spec) // 2
    if n < 2 or len(spec) != 2 * n or [a for a, _, _ in spec] not in (['q', 'r'] * n, ['r', 'q'] * n) or any(spec[2 * k][1] != spec[2 * k + 1][1] for k in range(n)):
        return None
    out, split = [], 0
    for r in rows[end + 1:start]:
        figs = _figs([type(c)(c.t, c.x0, c.x1, c.c, [(a, b, '0' if _BLANK.match(t) else t, z) for a, b, t, z in (c.words or [(c.x0, c.x1, c.t, c.c)])], c.y, c.h) for c in r.cells])
        if not figs or not re.search(r'[A-Za-z]', r.cells[0].t if not re.fullmatch(r'\W*\d*\W*', r.cells[0].t) else r.text):
            continue
        amount = figs[-1][0]
        mine = figs[-(2 * n + 1):-1]
        if len(mine) < 2 * n and r.exact and len(mine) % 2 == 0:        # the cells of a size it has none of are empty
            full = [(0.0, 0, 0, 0, '')] * (2 * n)
            for f in mine:
                k = min(range(2 * n), key=lambda k: abs(spec[k][2] - (f[2] + f[3]) / 2))
                full[k] = f
            mine = full
        if len(mine) != 2 * n:
            return None
        pairs = [(mine[2 * k][0], mine[2 * k + 1][0]) if spec[0][0] == 'q' else (mine[2 * k + 1][0], mine[2 * k][0]) for k in range(n)]
        if abs(round(sum(q * p for q, p in pairs), 2) - amount) > .02 or not amount:
            return None
        cut = next((f[2] for f in mine if f[4]), figs[-1][2])
        words = ' '.join(w[2] for c in r.cells for w in (c.words or [(c.x0, c.x1, c.t, c.c)]) if w[0] < cut) if r.exact else re.split(r'\s(?=[\d(][\d,.]*(?:\s|$))', r.text)[0]
        no = re.match(r'^(\d{1,3})[.)]?\s+(?=\S)', words)
        desc = re.sub(r'\s+', ' ', words[no.end():] if no else words).strip(' |:;,-')
        for (q, p), size in zip(pairs, [spec[2 * k][1] for k in range(n)]):
            if q and p:
                split += 1
                out.append({'desc': '%s %s' % (desc, size), 'qty': q, 'qty_d': 0, 'rate': p, 'rate_d': 2, 'net': round(q * p, 2), 'net_d': 2, 'gross': round(q * p, 2), 'raw': r.wide, 'i': r.i, 'y': r.y, 'more': [], 'section': ''})
    return out if split >= 2 else None


_TAXED = re.compile(r'^\W*(?:total\s+|sub\s*-?\s*total\s+)?(?:(?:amount|amt|charges?)\s+)?(?:taxable|sst\s*-?\s*able|vatable|standard\s*-?\s*rated|subject\s+to\s+(?:sst|tax|service\s+tax))\s*(?:amount|amt|value|total|charges?|supply|supplies)?' + _CS + r'\W*$', _F)
_UNTAXED = re.compile(r'^\W*(?:total\s+|sub\s*-?\s*total\s+)?(?:(?:amount|amt|charges?)\s+)?(?:non\s*-?\s*(?:taxable|taxed|tax|sst)|not\s+(?:taxable|subject\s+to\s+(?:sst|tax))|(?:tax\s*-?\s*|sst\s*-?\s*)?exempt(?:ed)?|zero\s*-?\s*rated|tax\s*-?\s*free|out\s+of\s+scope)\s*(?:amount|amt|value|total|charges?|supply|supplies)?' + _CS + r'\W*$', _F)


def _two_amounts(rows, head, cols, end):
    """1D62: the charges with tax and those without it in two columns ("Taxable | Non-Taxable"): every charge has its amount in one of them. They are one column of amounts, and
    the two totals under them are one total before tax. The charges of the second column were left out. → (rows, cols), untouched on any other page."""
    a = [c for c in cols if _TAXED.match(c.t)] if head is not None else []
    b = [c for c in cols if _UNTAXED.match(c.t)] if head is not None else []
    out = type(rows)(rows)
    if hasattr(rows, 'slope'):
        out.slope = rows.slope
    cell = type(rows[0].cells[0]) if rows and rows[0].cells else None
    changed = False
    if len(a) == len(b) == 1 and abs(cols.index(a[0]) - cols.index(b[0])) == 1:
        a, b = a[0], b[0]
        x0, x1 = min(a.x0, b.x0), max(a.x1, b.x1)
        body = rows[end + 1:]
        em = max(4.0, _typical(body)) if body else 5.0
        exact = rows[head].exact
        for r in body:
            ws = [w for c in r.cells for w in (c.words or [(c.x0, c.x1, c.t, c.c)])]
            k, got = len(ws), []
            while k and len(got) < 2:
                w = ws[k - 1]
                f = num(w[2])
                blank = bool(_BLANK.match(w[2]))
                if not blank and (f is None or f[1] != 2 and f[0]) or exact and not (w[1] > x0 and w[0] < x1 + em):
                    if exact and w[0] >= x1 + em:
                        k -= 1                                      # a column to the right of the two
                        continue
                    break
                got.append((w, 0.0 if blank else f[0]))
                k -= 1
            if len(got) < 2 or not exact and all(v for _, v in got):
                continue
            # one of the two is empty ("-", "0.00"), or a line of totals with one under each
            v = round(sum(v for _, v in got), 2)
            gone = {id(w) for w, _ in got}
            keep, cells = next((w for w, x in got if x == v), got[0][0]), []
            for c in r.cells:
                left = [w for w in (c.words or [(c.x0, c.x1, c.t, c.c)]) if id(w) not in gone]
                if not c.words and any(w[2] == c.t and w[0] == c.x0 for w, _ in got):
                    left = []
                if left:
                    cells.append(cell(' '.join(w[2] for w in left), left[0][0], max(w[1] for w in left), c.c, left, c.y, c.h))
            t = format(v, ',.2f')
            cells.append(cell(t, keep[0], keep[1], keep[3], [(keep[0], keep[1], t, keep[3])], r.y, r.h))
            cells.sort(key=lambda c: c.x0)
            out[r.i] = type(r)(cells, r.y, r.h, r.exact, r.i)
        k = min(cols.index(a), cols.index(b))
        cols = cols[:k] + [_Col('net', x0, x1, 'Amount')] + cols[k + 2:]
        changed = True
    # "Total Taxable 996.68", "Total Non-Taxable 1,922.09": the total before tax is both
    two = {}
    for r in out[(end if end is not None else -1) + 1:]:
        for n, c in enumerate(r.cells):
            m = re.match(r'^(.*?[A-Za-z)])\s*:?\s*((?:(?:RM|MYR)\s?)?[\d,]+\.\d{2})$', c.t.strip(), _F)
            lab, fig = (m.group(1), m.group(2)) if m else (c.t, next((x.t for x in r.cells[n + 1:] if num(x.t)), ''))
            kind = 'untaxed' if _UNTAXED.match(lab) else 'taxed' if _TAXED.match(lab) else ''
            v = num(re.sub(r'^(?:RM|MYR)\s?', '', fig, flags=_F)) if kind and fig else None
            if v and v[1] == 2 and re.search(r'total|amount|amt|value|charges', lab, _F):
                two.setdefault(kind, []).append((r, v[0]))
                break
    if len(two.get('taxed', ())) == len(two.get('untaxed', ())) == 1 and two['taxed'][0][0] is not two['untaxed'][0][0]:
        (p, v), (q, w) = two['taxed'][0], two['untaxed'][0]
        last = p.cells[-1]
        t = format(round(v + w, 2), ',.2f')
        out[p.i] = type(p)([cell('Sub Total', p.cells[0].x0, p.cells[0].x1, None, [], p.y, p.h), cell(t, last.x0, last.x1, last.c, [(last.x0, last.x1, t, last.c)], p.y, p.h)], p.y, p.h, p.exact, p.i)
        out[q.i] = type(q)([cell('-', q.cells[0].x0, q.cells[0].x0 + 3, None, [], q.y, q.h)], q.y, q.h, q.exact, q.i)
        changed = True
    return (out, cols) if changed else (rows, cols)


def _sen(rows, head, cols):
    """Ringgit and sen printed in two columns ("1,250 | 50"): one figure again (1,250.50) in every row, so that the charges and
    the totals are read like any other. → (rows, cols), untouched on a page without such columns."""
    said = [c for c in cols if c.type == 'sen']
    found, other = [], 0
    for r in rows[head + 1 if head is not None else 0:]:
        ws = [w for c in r.cells for w in (c.words or [(c.x0, c.x1, c.t, c.c)]) if re.search(r'\w', w[2])]
        figs = 0
        while figs < len(ws) and re.fullmatch(r"\W*(?:RM)?[\dOoQ][\d,.;:'OoQ]*\W*", ws[-1 - figs][2]):
            figs += 1
        if figs < 2:
            other += figs == 1 and bool(num(ws[-1][2])) and num(ws[-1][2])[1] == 2
            continue
        m = re.fullmatch(r'\W*([\dOoQ]{2})\W*', ws[-1][2])
        n = re.fullmatch(r"\W*(?:RM)?(\d{1,3}(?:[,.;:']?\d{3})*)\W*", ws[-2][2], _F)
        if m and n:
            found.append((r, ws, figs, m.group(1).translate(_LOOK)))
        else:
            other += any((num(w[2]) or (0, 0))[1] == 2 for w in ws)
    none = sum(1 for f in found if f[3] == '00')
    if not found or other > len(found) // 3 or not said and (len(found) < 2 or none < 2 or none < .5 * len(found)):
        return rows, cols
    exact, em = found[0][0].exact, max(4.0, _typical([f[0] for f in found]))
    at = sorted(f[1][-1][0] for f in found if f[3] == '00' or said) or [0]
    at = said[-1].x0 if exact and said and any(abs(x - said[-1].x0) < 2.5 * em for x in at) else at[len(at) // 2]
    usual = sorted(f[2] for f in found)[len(found) // 2]
    out, right = type(rows)(rows), None
    if hasattr(rows, 'slope'):
        out.slope = rows.slope
    for r, ws, figs, sen in found:
        if exact and abs(ws[-1][0] - at) > 2.5 * em or not exact and sen != '00' and figs < usual and num(ws[-2][2])[0] < 10 and not kind_of_total(re.split(r'\s(?=\d)', r.text)[0].strip(' :')):
            continue                                                       # the sen of this row were not read: its last figure is the ringgit
        pairs = [(ws[-2], ws[-1], sen)]
        if len(said) >= 2 and figs >= 4 and re.fullmatch(r'\W*[\dOoQ]{2}\W*', ws[-3][2]) and re.fullmatch(r"\W*(?:RM)?(\d{1,3}(?:[,.;:']?\d{3})*)\W*", ws[-4][2], _F):
            pairs.append((ws[-4], ws[-3], re.sub(r'\W', '', ws[-3][2]).translate(_LOOK)))      # the unit price in two columns as well
        gone = {id(w) for p in pairs for w in p[:2]}
        cells = []
        for c in r.cells:
            keep = [w for w in (c.words or [(c.x0, c.x1, c.t, c.c)]) if id(w) not in gone]
            keep = keep if c.words or not any(w[2] == c.t and w[0] == c.x0 for p in pairs for w in p[:2]) else []
            if keep and re.search(r'\w', ' '.join(w[2] for w in keep)):
                cells.append(type(c)(' '.join(w[2] for w in keep), keep[0][0], max(w[1] for w in keep), c.c, keep, c.y, c.h))
        for a, b, two in pairs:
            t = '%s.%s' % (re.sub(r'[^\d,]', '', re.sub(r"[.;:'](?=\d{3})", ',', a[2])), two)
            conf = [x for x in (a[3], b[3]) if x is not None]
            cells.append(type(r.cells[0])(t, a[0], b[1], min(conf) if conf else None, [(a[0], b[1], t, min(conf) if conf else None)], r.cells[-1].y, r.cells[-1].h))
        cells.sort(key=lambda c: c.x0)
        out[r.i] = type(r)(cells, r.y, r.h, r.exact, r.i)
        right = max(right or 0, ws[-1][1])
    new = []
    for c in cols:
        if c.type == 'sen' and new:
            new[-1].x1 = max(new[-1].x1, c.x1)
            continue
        new.append(_Col(c.type, c.x0, c.x1, c.t))
    return out, new


_BF = re.compile(r'\b(?:b\s?/\s?f|brought\s+(?:forward|down)|(?:amount|balance|total)\s+from\s+(?:the\s+)?(?:previous|last)\s+page|from\s+(?:previous|last)\s+page)\b', _F)
_CF = re.compile(r'\b(?:c\s?/\s?f|carried\s+(?:forward|down|over)|(?:to\s+)?(?:next\s+page|be\s+continued))\b', _F)
_CURS = re.compile(r'(?<![A-Za-z])(?:(USD|SGD|EUR|GBP|CNY|RMB|IDR|THB|AUD|JPY|HKD)(?![A-Za-z])|(US\s?\$|U\.S\.\s?DOLLARS?|US\s+DOLLARS?)|(S\$)|(€)|(£))', _F)
_RINGGIT = re.compile(r'(?<![A-Za-z])(?:RM|MYR|RINGGIT)(?![A-Za-z])', _F)
_XRATE = re.compile(r'(?:\bex(?:ch(?:ange)?)?\.?\s*rate|\br\.?\s?o\.?\s?e\.?(?![A-Za-z])|\bconversion(?:\s+rate)?|\brate\s+of\s+exchange|(?:USD|US\$|SGD|EUR|GBP|CNY)\s*1(?:\.0+)?\s*=|@\s*(?:RM|MYR))[^\d\n]{0,16}(\d{1,2}\.\d{2,6})(?!\d)', _F)


def _cur(t):
    m = _CURS.search(str(t or ''))
    return '' if not m else (m.group(1) or '').upper().replace('RMB', 'CNY') or ('USD' if m.group(2) else 'SGD' if m.group(3) else 'EUR' if m.group(4) else 'GBP')


def _forward(rows, a):
    """The amount brought forward from the page before, and the one carried forward to the next: {'bf': 290.0, 'cf': None}."""
    out = {'bf': None, 'cf': None}
    for r in rows[a:]:
        f = [x for x in _figs(r.cells) if x[1] == 2 or x[0] >= 100]
        if f and len(r.text) < 90:
            for k, rx in (('bf', _BF), ('cf', _CF)):
                if rx.search(r.text) and not (k == 'cf' and _BF.search(r.text)):
                    out[k] = f[-1][0]
    return out


def _once_each(fees):
    """The charges without a line that a reading gave twice — the same row number, words and figures as the line before it. → (fees, its
    words) or None."""
    import copy
    same = lambda a, b: a.get('no') and a.get('no') == b.get('no') and a.get('desc') == b.get('desc') and a.get('net') is not None and all(a.get(k) == b.get(k) for k in ('qty', 'rate', 'net', 'tax'))
    again = [i for i in range(1, len(fees)) if same(fees[i], fees[i - 1])]
    if not again:
        return None
    return [copy.deepcopy(f) for i, f in enumerate(fees) if i not in again], fees[again[0]].get('desc') or ''


def _less(tot, bf):
    """The page's totals without the amount brought forward: what the lines of this page add up to."""
    less = lambda v: None if v is None else round(v - bf, 2)
    return dict(tot, net=less(tot.get('net')), gross=less(tot.get('gross')), words=less(tot.get('words')), discs=[],
                lines=[(k, [less(v) for v in vs] if k in ('net', 'nett', 'total', 'gross') else vs, i, t) for k, vs, i, t in tot.get('lines') or []], cands=[less(v) for v in tot.get('cands') or []])


def _solve(fees, tot, taxed, page):
    """solve(), on a page of an invoice of several: its lines and the amount brought forward come to the total, or to the
    amount carried forward to the next page."""
    import copy
    bf, cf = page.get('bf') or 0, page.get('cf')
    if not bf and cf is None:
        was = copy.deepcopy(fees) if not tot.get('typed') else None
        res = solve(fees, tot, taxed)
        if was and not res['proved'] and any(f.get('net_c') is not None for f in was):       # (read by Tesseract)
            alt = as_zeros(was, tot)
            if alt:
                res2 = solve(alt[0], alt[1], taxed)
                if res2['proved']:
                    res2['notes'] = list(res2['notes']) + ['The 0 of this typeface reads like a 6 or an 8 here; taken for a 0 where the line and the total say so']
                    return res2
        return res
    if cf is not None and (tot.get('gross') is None or tot['gross'] == cf):
        mine = [f for f in fees if f.get('net') is not None]
        if mine and len(mine) == len(fees) and abs(_sum(mine) + bf - cf) < .011:
            res = solve(fees, {'net': round(cf - bf, 2), 'ok': True, 'lines': [('net', [round(cf - bf, 2)], 0, '')]}, False)
            return dict(res, net=None, tax=None, gross=None, how='carried forward', open=True) if res['proved'] else res
    if bf:
        res = solve(copy.deepcopy(fees), _less(tot, bf), taxed)
        if res['proved']:
            add = lambda v: None if v is None else round(v + bf, 2)
            return dict(res, net=add(res['net']), gross=add(res['gross']), how='with the amount brought forward', bf=bf)
    return solve(fees, tot, taxed)


def _without(tot, rm):
    """The totals without the line in ringgit under them ("TOTAL RM 10,902.50" below "TOTAL USD 2,450.00"): the lines are in the other money."""
    lines = [x for x in tot.get('lines') or [] if not (x[0] in ('net', 'nett', 'total', 'gross') and abs(x[1][-1] - rm) < .005)]
    if not any(k in ('net', 'nett', 'total', 'gross') for k, *_ in lines) or len(lines) == len(tot.get('lines') or []):
        return tot
    got = {'net': [], 'tax': [], 'gross': [], 'total': [], 'nett': [], 'disc': [], 'round': [], 'paid': [], 'taxin': []}
    for k, vs, i, _ in lines:
        got[k].append((vs[-1], i))
    return _settle(got, None, lines, tot.get('first'))


def foreign(rows, cols, start):
    """{'code': 'USD', 'rate': 4.45 | None, 'rm': 10902.5 | None} when the amounts of the page are not ringgit: told by the heading of
    the amount column and the lines of totals. None for a page in ringgit (a price in USD beside an amount in RM is one)."""
    heads = ' '.join(c.t for c in cols if c.type in ('net', 'gross', 'tax'))
    lines = []
    for r in rows[start:start + 14]:
        lab = re.split(r'\s(?=[\d(])', r.text)[0]
        if (_figs(r.cells) or in_words(r.text)) and (kind_of_total(re.sub(_CURS, ' ', re.sub(_RINGGIT, ' ', lab)).strip(' :()')) or in_words(r.text)):
            lines.append(r)
    totals_ = ' '.join(r.text for r in lines)
    code = _cur(heads) or _cur(totals_)
    if not code or _RINGGIT.search(heads):
        return None
    own = [r for r in lines if _RINGGIT.search(r.text) and _figs(r.cells)]
    text = '\n'.join(r.text for r in rows)
    m = _XRATE.search(text)
    rate = float(m.group(1)) if m and .01 < float(m.group(1)) < 30 else None
    if own and not _cur(' '.join(r.text for r in lines if r not in own)) and not _cur(heads):
        return None                                                     # the total is ringgit
    rm = _figs(own[-1].cells)[-1][0] if own else None
    return {'code': code, 'rate': rate, 'rm': rm}


_TPL = [['no', 'desc', 'qty', 'uom', 'rate', 'net'], ['no', 'desc', 'qty', 'uom', 'rate', 'net', 'tax', 'gross'], ['no', 'desc', 'net', 'tax', 'gross'], ['no', 'desc', 'net'], ['qty', 'uom', 'desc', 'rate', 'net'], ['no', 'desc', 'uom', 'qty', 'rate', 'net', 'tax', 'gross']]


def _european(rows):
    a = b = 0
    for r in rows:
        for w in r.text.split():
            a += bool(re.fullmatch(r'\D{0,3}\d{1,3}(?:\.\d{3})+(?:,\d{2})\D?|\D{0,3}\d+,\d{2}', w))
            b += bool(re.fullmatch(r'\D{0,3}\d{1,3}(?:,\d{3})+(?:\.\d{2})?\D?|\D{0,3}\d+\.\d{2}', w))
    return a >= 2 and a > 2 * b


def next_invoice(rows):
    """The row where another invoice begins on the same page (two small bills scanned on one sheet), or None: under a total stands an
    invoice number's own label with another number, and under that charges with a total of their own."""
    label = lambda r: re.split(r'\s(?=(?:RM|MYR)?\s?[\d(])', re.sub(r'(?:@\s*)?\d+(?:\.\d+)?\s*%', ' ', r.text))[0].strip(' :')
    nos = []
    for typ, s, val, how, i, x0, cell in _pairs(rows, len(rows)):
        v = as_number(val, True) if typ == 'no' and s >= 95 else ''
        if v:
            nos.append((i, re.sub(r'\W', '', v).upper()))
    nos.sort()
    if len({v for _, v in nos}) < 2:
        return None
    totals_ = [r.i for r in rows if kind_of_total(label(r)) in ('total', 'gross', 'net', 'nett') and _figs(r.cells)]
    lines = [r.i for r in rows if _priced(r) and not kind_of_total(label(r)) and not _NOT_ROW.search(r.text)]
    i1, v1 = nos[0]
    for i2, v2 in nos:
        if v2 == v1 or not any(i1 < p <= t < i2 for p in lines for t in totals_) or not any(i2 < p <= t for p in lines for t in totals_):
            continue
        last, cut = max(t for t in totals_ if t < i2), None
        for r in rows[last + 1:i2 + 1]:
            if _NOT_ROW.search(r.text) or buyer_line(r.text):
                continue
            if _company(r.text) or any(m and m.start() <= 3 and len(c.t.split()) <= 6 for c in r.cells for m in [TITLE.search(c.t)]):
                cut = r.i
                break
        if cut is not None:
            return cut
    return None


def read(rows, today=None):
    """The whole page: see the top of this file."""
    out = {'no': '', 'date': '', 'supplier': '', 'rows': [], 'net': None, 'tax': None, 'gross': None, 'proved': False, 'doubts': [], 'notes': [],
           'rowproof': False, 'how': '', 'disc': None, 'round': None, 'words': None, 'tot': {}}
    if not rows:
        return out
    cut = next_invoice(rows)
    if cut:                                                                  # one is read; that there is another is said (apply)
        rest = [type(r)(r.cells, r.y, r.h, r.exact, n) for n, r in enumerate(rows[cut:])]
        r2, rows = read(rest, today), rows[:cut]
        out['more'] = [{'no': r2['no'], 'total': r2['gross'] if r2['gross'] is not None else r2['net']}] + list(r2.get('more') or [])
    eu = _european(rows)
    head, cols, end = find_head(rows)
    typed = rows[0].exact and all(c.c is None for r in rows for c in r.cells)
    rows, cols = _two_amounts(rows, head, cols, end)
    rows, cols = _sen(rows, head, cols)
    page = _forward(rows, end + 1 if head is not None else 0)
    best = None
    if head is not None:
        starts = _total_starts(rows, end + 1)
        for s in starts:
            tot = totals(rows, s, eu, any(c.type == 'sen' for c in cols))
            tot['typed'] = typed
            fx = foreign(rows, cols, s)
            if fx and fx['rm'] is not None:
                tot = dict(_without(tot, fx['rm']), typed=typed)
            sized = _by_size(rows, head, end, s)
            got, cost = (sized, 0.0) if sized else table(rows, head, cols, end, s, eu)
            tot['taxed'] = any(c.type in ('tax', 'trate') or c.type == 'gross' and any(o.type == 'net' for o in cols) for c in cols) or \
                any(kind_of_total(re.sub(r'\d+(?:\.\d+)?\s*%', ' ', c.t)) == 'tax' for q in rows[s:] for c in q.cells)
            res = _solve(got, tot, tot['taxed'], page)
            if res['proved'] and s < starts[0] and res['gross'] is not None and abs(res['gross'] - (res['net'] or 0) + (res['disc'] or 0) - (res['tax'] or 0) - (res['round'] or 0)) > .051:
                res = dict(res, proved=False, doubts=list(res['doubts']) + ['amounts'])      # 1D71: the sub-total of one section; the charges of the next ones are no tax
            if not res['proved'] and not typed:
                once = _once_each(got)
                if once:
                    res2 = _solve(once[0], tot, tot['taxed'], page)
                    if res2['proved']:
                        res = res2
                        res['notes'] = list(res['notes']) + ['%s: the line was read twice and counted once' % (once[1][:50] or 'A line')]
            res['tot'], res['start'] = tot, s
            if best is None or (res['proved'], len(res['rows']) and not res['doubts']) > (best['proved'], len(best['rows']) and not best['doubts']):
                best = res
            if res['proved']:
                break
    if best is None or not best['proved']:
        # no heading that can be read (or one that proves nothing): the usual columns, whichever make the lines add up
        own = lambda t: any(l[1] >= len(t.rstrip(' .:')) - 1 or t[l[1]:l[1] + 2].strip()[:1] == ':' for l in find_labels(t))
        first = end + 1 if head is not None else next((r.i for r in rows if _priced(r, eu) and not kind_of_total(re.split(r'\s(?=[\d(])', r.text)[0]) and not own(r.cells[0].t)), None)
        if first is not None:
            for s in _total_starts(rows, first):
                tot = dict(totals(rows, s, eu), typed=typed)
                for tpl in _TPL:
                    cs = [_Col(t, 0, 0, t) for t in tpl]
                    body = [r for r in rows[first:s]]
                    if not body:
                        continue
                    ex = [r.exact for r in body]
                    for r in body:
                        r.exact = False
                    try:
                        got, cost = table(rows, None, cs, first - 1, s, eu)
                    finally:
                        for r, e in zip(body, ex):
                            r.exact = e
                    tot['taxed'] = any(kind_of_total(re.sub(r'\d+(?:\.\d+)?\s*%', ' ', c.t)) == 'tax' for q in rows[s:] for c in q.cells)
                    res = _solve(got, tot, tot['taxed'], page)
                    res['tot'], res['start'], res['tpl'] = tot, s, True
                    if best is None or res['proved'] and not best['proved'] or not best['rows'] and res['rows']:
                        best = res
                    if res['proved']:
                        break
                if best and best['proved']:
                    break
    top = head if head is not None else (best['rows'][0]['i'] if best and best['rows'] else min(len(rows), 40))
    hd = header(rows, top, today)
    if not hd['no'] or not hd['date']:                                       # printed under the table (a few layouts)
        h2 = header(rows, len(rows), today) if len(rows) > top else {}
        for k in ('no', 'date'):
            if not hd[k] and h2.get(k) and h2.get(k + 'Score', 0) >= 70:
                for x in ('', 'How', 'Sure', 'Others', 'Score', 'Cell'):
                    if k + x in h2:
                        hd[k + x] = h2[k + x]
    name, how, sure = issuer(rows, top)
    out.update(hd)
    out.update(supplier=name, supplierHow=how, supplierSure=sure, head=head)
    if not (best and best['rows']) and not ((best or {}).get('tot') or {}).get('ok'):
        t = totals(rows, 0, eu)                                              # a page with the totals alone
        if t.get('ok'):
            best = dict({k: out[k] for k in ('net', 'tax', 'gross', 'disc', 'round', 'proved', 'how', 'rowproof')}, rows=[], notes=[], doubts=['no charge lines'], tot=t)
    if best:
        out.update({k: best[k] for k in ('rows', 'net', 'tax', 'gross', 'disc', 'round', 'proved', 'how', 'rowproof', 'notes', 'doubts')})
        out['tot'] = best.get('tot') or {}
        out['words'] = out['tot'].get('words')
        out['open'], out['bf'] = bool(best.get('open')), best.get('bf')
        if best['rows']:
            out['foreign'] = foreign(rows, cols, best.get('start') or 0)
            nums = [int(f['no']) for f in best['rows'] if f.get('no')]
            if not best['proved'] and len(nums) >= 2 and len(nums) >= .6 * len(best['rows']) and nums[0] <= 3 and all(b > a for a, b in zip(nums, nums[1:])) and nums[-1] <= 2 * len(nums) + 2:
                out['gaps'] = [n for n in range(1, nums[-1]) if n not in nums]          # rows 1, 2, 4: the third was not read
    return out


def _short_fee(text):
    """1D62: "THC", "R.R.", "LSS": a fee's short name has no word in it"""
    t = re.split(r'\s(?=(?:RM|MYR)?\s?[\d(])', re.sub(r'^\W*(?:\d{1,2}[.)]\s*)?\W*', '', str(text or '')))[0].strip(' :.-')
    if not re.fullmatch(r"[A-Z][A-Z./&\- ]{1,14}", t):
        return False
    try:
        import fee_map
        return bool(fee_map.classify(t).types)
    except Exception:   # noqa: BLE001
        return False


def _priced(r, eu=False):
    f = _figs(r.cells, eu)
    return bool([x for x in f if x[1] == 2]) and (_wordy(r.text) or _short_fee(r.text))


def _total_starts(rows, a):
    """Where the totals may begin: the first line of totals after the table's start, the next one when priced lines follow it."""
    out = []
    for r in rows[a:]:
        lab = re.split(r'\s(?=(?:RM|MYR)?\s?[\d(])', re.sub(r'(?:@\s*)?\d+(?:\.\d+)?\s*%', ' ', r.text))[0]
        k = kind_of_total(lab.strip(' :'))
        first = r.cells[0].t
        if k and k not in ('disc', 'round') and (_figs(r.cells) or k in ('gross', 'total', 'net')) and not re.match(r'^\d{1,2}[.)]?\s', first):
            out.append(r.i)
        elif not k and re.search(r'(?i)^\W*(?:ringgit|(?:rm|myr)\s*:?\s+[a-z]+\s+(?:hundred|thousand))', r.text) and in_words(r.text):
            out.append(r.i)
    # the last charge before the last line of totals: the totals begin after it, a sub-total between the charges does not end them
    if len(out) > 1:
        last = None
        for r in rows[a:out[-1]]:
            t = r.text
            if r.i in out or not [f for f in _figs(r.cells) if f[1] == 2] or not _wordy(t) or _NOT_ROW.search(t) or in_words(t) \
                    or re.search(r'\b(?:a/?c|account|interest|overdue|bank|swift|exchange\s+rate|sum\s+insured|cheque)\b', t, _F) or _T_PAID.search(t):
                continue
            lab = re.split(r'\s(?=(?:RM|MYR)?\s?[\d(])', re.sub(r'(?:@\s*)?\d+(?:\.\d+)?\s*%', ' ', t))[0]
            if not kind_of_total(lab.strip(' :')) and not _TAXCODE.match(r.cells[0].t):
                last = r.i
        if last is not None and last > out[0]:
            after = next((x for x in out if x > last), None)
            if after is not None:
                out = [after] + [x for x in out if x != after]
    out = out[:6]
    # a discount straight over the first line of totals belongs to them
    for s in out[:1]:
        k = s
        while k - 1 >= a and k - 1 >= s - 2 and len(_figs(rows[k - 1].cells)) == 1 and kind_of_total(re.split(r'\s(?=(?:RM|MYR)?\s?[\d(\-])', rows[k - 1].text)[0].strip(' :')) == 'disc':
            k -= 1
        if k < s:
            out.insert(1, k)
    return out + [len(rows)] if not out else out


def has_last_total(rows):
    """The page goes on past its last total ("Grand Total", "Total", "Amount Due" with a figure, then bank details, a signature …):
    a copy that stops at a sub-total, or right at a total, may have been cut short."""
    seen = False
    for r in rows:
        lab = re.split(r'\s(?=(?:RM|MYR)?\s?[\d(])', re.sub(r'(?:@\s*)?\d+(?:\.\d+)?\s*%', ' ', r.text))[0]
        k = kind_of_total(lab.strip(' :'))
        if k and _figs(r.cells):
            seen = k in ('total', 'gross')
        elif seen and _wordy(r.text):
            return True
    return False


# ── into the scanner's own form ─────────────────────────────────────────────────────────────────────────────
_plain = lambda s: re.sub(r'[^A-Z0-9]', '', str(s or '').upper())


def is_invoice(rows, r):
    """The page is an invoice by its own words: its number at an invoice number's label, or INVOICE / BILL / DEBIT NOTE as a heading."""
    if r.get('no') and (r.get('noScore') or 0) >= 90:
        return True
    for q in rows[:40]:
        for c in q.cells:
            m = TITLE.search(c.t)
            if m and m.start() <= 3 and len(c.t.split()) <= 6 and not re.search(r'(?i)certification|please|our\s|your\s|quote|state|\bbills?\s+of\s+(?:la|en)|\bbill\s+(?:fee|charge)', c.t) and \
                    not (len(q.cells) >= 3 and sum(num(x.t) is not None for x in q.cells) >= 2):      # 1D11: "9   Bill of Lading Fee   2   64.25   128.50" is a charge, no heading
                return True
    return False


def proved_total(parsed):
    """The charges read so far come to a total printed on the page (before tax, or the total less its tax)."""
    fees = parsed.get('fees') or []
    nets = [f.get('netRM') for f in fees]
    if not fees or None in nets:
        return False
    s, total = parsed.get('summary') or {}, round(sum(nets), 2)
    want = [s.get('netRM')] + ([round(s['grossRM'] - (s.get('sstRM') or 0), 2)] if s.get('grossRM') is not None else [])
    return any(w is not None and abs(w - total) < .05 for w in want)


def spelled(text):
    """A scanned line's words with the letters Tesseract mixes up put right where a fee's own word is that close ("Destutfing" →
    Destuffing, "Billot Lading" → Bill of Lading, "ED! Fee" → EDI Fee); names, numbers and everything else stay as read."""
    try:
        import quote_pages as QP
        t = re.sub(r'(?<![A-Za-z])B[il1|!I]{2,3}\s?[oO0][ftFT]\s+(?=[Ll]ading)', 'Bill of ', str(text or ''))
        t = re.sub(r'(?<![A-Za-z])E[OQ0]I(?![A-Za-z])', 'EDI', t)
        t = re.sub(r'(?<![A-Za-z])[QD0](?=cean(?![a-z])|CEAN(?![A-Z]))', 'O', t)
        t = re.sub(r"(?<![A-Za-z0-9])(4)[6@8Oo](?=\s?(?:HC|HQ|GP|DC|['\u2019](?!\d)))|(?<![A-Za-z0-9])(2)[6@8Oo](?=\s?(?:HC|GP|DC))", lambda m: (m.group(1) or m.group(2)) + '0', t)                # "46HC"
        # "MobileCrane50Ton": the spaces lost
        t = re.sub(r'\b[A-Z][a-z]{2,}(?:[A-Z][a-z]{2,}|\d{1,3}(?=[A-Z][a-z]|\b))+\b', lambda m: re.sub(r'(?<=[a-z])(?=[A-Z\d])|(?<=\d)(?=[A-Z])', ' ', m.group(0)), t)
        return QP.tonnage(QP.fee_spelling(QP._BANG.sub(lambda m: m.group(1) + 'I', t)))
    except Exception:  # noqa: BLE001 — as read
        return text


def garbled(text, sure=None):
    """Letters that make no words ("Otee Rcignntttem"): most of the words are known to nobody, and they look like none or were read unsurely."""
    import page_words as PW
    import quote_pages as QP
    ws = re.findall(r"[A-Za-z]{4,}", str(text or ''))
    if not ws or sum(PW._known(w) or w.lower() in QP._PHRASE_WORDS for w in ws) >= .5 * len(ws):
        return False
    odd = [w for w in ws if re.search(r'[^aeiouyAEIOUY]{5}|(.)\1\1', w) or not re.search(r'[aeiouyAEIOUY]', w) and not w.isupper() or re.search(r'[a-z][A-Z]{2}|[a-z][A-Z][a-z]*[A-Z]', w)]
    return bool(odd) or sure is not None and sure < 45


def apply(parsed, r, make_fee, known=False, fits=None, scan=False):
    """The page as the layout reader read it (r = read(rows)) put into `parsed`, the scanner's reading of the same page.
    known: a supplier with rules of its own — only what is missing is filled in, and its lines are replaced only when they
    prove nothing and the lines here do. fits(number): is it in that supplier's own format (None: not known)."""
    if not r:
        return parsed
    say = parsed.setdefault('ocrWarnings', [])
    fees, nets = parsed.get('fees') or [], [f.get('netRM') for f in parsed.get('fees') or []]
    was = proved_total(parsed)
    mine = [f for f in r['rows'] if f.get('net') is not None]
    titled = r.get('titled', True)
    # ── the header
    old = parsed.get('invoiceRef') or ''
    no = re.sub(r'^[1l|](?=N?V[-/]?\d{4,})', 'I', r.get('no') or '')          # 1D29: "IV-43900000" read as "1V-…"
    if no and titled:
        if known:
            if not old and (fits(no) if fits and fits(no) is not None else r.get('noSure')):
                parsed['invoiceRef'], parsed['invoiceRefEvidence'] = no, 'Invoice number at its printed label'
        else:
            if _plain(old) != _plain(no):
                if old and _plain(old) not in _plain(no) and (r.get('noScore') or 0) < 50 and re.search(r'(?i)label|pattern', parsed.get('invoiceRefEvidence') or '') and as_number(old):
                    r['noOthers'], r['noSure'] = [no] + list(r.get('noOthers') or []), False
                    no = old
                parsed['invoiceRef'], parsed['invoiceRefEvidence'] = no, 'Invoice number %s its printed label' % ('under' if r.get('noHow') == 'under' else 'beside')
            else:
                parsed['invoiceRef'] = no
            alt = [x for x in dict.fromkeys(r.get('noOthers') or []) if _plain(x) != _plain(no)][:2]
            if not r.get('noSure'):
                say.append('Invoice number read as %s%s — check the invoice number on the PDF' % (no, ' (or %s)' % ' / '.join(alt) if alt else ''))
                parsed['invoiceRefNeedsCheck'] = True
    elif not known and titled and mine and not no:
        if old and not as_number(old):
            parsed['invoiceRef'] = ''
        elif old:
            say.append('Invoice number read as %s without its label — check the invoice number on the PDF' % old)
            parsed['invoiceRefNeedsCheck'] = True
    d = r.get('date') or ''
    if d and titled and likely_date(d):
        if not known and parsed.get('invoiceDate') != d or not parsed.get('invoiceDate') and r.get('dateSure') and (r.get('dateScore') or 0) >= 60:
            parsed['invoiceDate'] = d
        if not known and not r.get('dateSure') and (r.get('dateOthers') or scan and ((r.get('dateScore') or 0) < 60 or r.get('blur'))):
            say.append('Invoice date read as %s%s — check the invoice date on the PDF' % (d, ' (or %s)' % ' / '.join(r['dateOthers'][:2]) if r.get('dateOthers') else ''))
            parsed['invoiceDateUncertain'] = True
    elif not known and titled and parsed.get('invoiceDate') and mine and not d:
        # a date the page's text has somewhere, not at an invoice date's label: a trip's or a delivery's
        say.append('Invoice date %s was not found at a date label — check the invoice date on the PDF' % parsed['invoiceDate'])
        parsed['invoiceDateUncertain'] = True
    if r.get('supplier') and not known and titled:
        have = parsed.get('supplier') or ''
        if not have or r.get('supplierSure') or _plain(have) in _plain(r['supplier']) and len(have) < len(r['supplier']) or buyer_line(have):
            parsed['supplier'], parsed['supplierEvidence'] = r['supplier'], 'Company %s; verify' % (r.get('supplierHow') or 'printed on the page')
            if scan and not r.get('supplierSure'):
                say.append('Supplier name read as %s — check the name on the PDF' % r['supplier'])
    if r.get('terms') and not parsed.get('invoiceTerms') and not known:
        parsed['invoiceTerms'], parsed['invoiceTermType'] = r['terms'], 'Payment'
    if r.get('foreign') and mine and titled:
        parsed['foreign'] = r['foreign']                                 # invoice_scanner turns the amounts into ringgit, or leaves them open
    # ── the charges
    if mine and not titled and not parsed.get('invoiceRef') and not known:
        # charges on a page without a title and a number: the next page of the invoice before it, when the two add up (invoice_scanner)
        parsed['loose'] = {'fees': [make_fee(k, f['desc'], f.get('raw') or f['desc'], round(f['net'], 2), f.get('tax'), f.get('qty') or 1, str(f.get('uom') or 'UNIT').upper()[:20], []) for k, f in enumerate(mine, 1)],
                           'net': (r.get('tot') or {}).get('net') if (r.get('tot') or {}).get('lines') else None, 'tax': r.get('tax'), 'gross': (r.get('tot') or {}).get('gross') if (r.get('tot') or {}).get('lines') else None}
        for f, x in zip(mine, parsed['loose']['fees']):
            if f.get('rate') is not None:
                x['unitPrice'] = f['rate']
    if not mine and titled and (parsed.get('invoiceRef') or no):
        # the last page of an invoice that has only the totals: before tax + tax = total, as printed
        t, s = r.get('tot') or {}, parsed.get('summary') or {}
        if t.get('ok') and t.get('net') is not None and t.get('gross') is not None and s.get('grossRM') is None and any(k in ('total', 'gross', 'nett') for k, *_ in t.get('lines') or []):
            parsed['summary'] = dict(s, netRM=t['net'], sstRM=t.get('tax'), grossRM=t['gross'], evidence={'netRM': 'Printed total before tax', 'grossRM': 'Printed total'})
    take = False
    if mine and titled:
        if r['proved']:
            same = sorted(round(n or 0, 2) for n in nets) == sorted(round(f['net'], 2) for f in mine)
            take = not known or not was and not same
        else:
            take = not known and not was and len(mine) >= len([n for n in nets if n is not None]) and bool(mine)
    if take:
        new = []
        counted = sum(1 for f in mine if f.get('qty') is not None)
        for k, f in enumerate(mine, 1):
            warn = []
            if scan and f.get('qty') is None and f.get('rate') is None and counted >= .5 * len(mine) and counted:
                warn.append('The quantity could not be read (shown as 1) — check it on the PDF')
            if r.get('chosen') and not r['proved']:
                warn.append('Hard to read: the amounts were taken from different readings of the page so that they add up — check each amount against the PDF')
            elif not r['proved']:
                warn.append('The lines do not add up to a printed total yet — check each amount against the PDF')
            if f.get('maybe') is not None:
                warn.append('Read as %s; the lines add up to the printed total only if it is %s — check it on the PDF' % (format(f['net'], ',.2f'), format(f['maybe'], ',.2f')))
            if f.get('net_read') is not None:
                warn.append('Amount read as %s and put right with %s — check it' % (format(f.get('net_read') or 0, ',.2f'), 'quantity × unit price' if f.get('swapped') else 'the printed total'))
            elif f.get('net_how'):
                warn.append('Amount cell unreadable: amount = quantity × unit price — check it')
            if f.get('odd'):
                warn.append('Quantity × unit price is not this amount as read — check the quantity and the unit price')
            desc = f['desc'] + (' ' + ' '.join(x for x in f.get('more') or [] if _wordy(x))[:140] if f.get('more') else '')
            if scan:
                desc = spelled(desc)
                if garbled(desc, f.get('desc_c')):
                    warn.append('The description is hard to read — check it on the PDF')
                elif r.get('zeros') and re.search(r'(?<!\d)1[68]\s?tons?\b', desc, _F):
                    warn.append('The 0 of this typeface can look like a 6 or an 8 — check the tonnage on the PDF')
            x = make_fee(int(f['no']) if f.get('no') and 0 < f['no'] < 1000 else k, re.sub(r'\s+', ' ', desc)[:220], f.get('raw') or desc, round(f['net'], 2),
                         f.get('tax'), f.get('qty') if f.get('qty') else 1, str(f.get('uom') or 'UNIT').upper()[:20], warn)
            if f.get('rate') is not None and not f.get('odd'):
                x['unitPrice'] = f['rate']
                if f.get('ex') and abs(f['ex'] - 1) > 1e-6 and _near(f.get('qty') or 1, f['rate'] * f['ex'], f['net'], f.get('qty_d') or 0):
                    x['exRate'] = f['ex']                              # 1D62: "4 × USD 135.00 × 4.2000": the price is in dollars, not misread
                    if re.fullmatch(r'(?i)USD|SGD|EUR|GBP|CNY|RMB|IDR|THB|AUD|JPY|HKD', str(f.get('cur') or '').strip()):
                        x['currency'] = str(f['cur']).strip().upper()
            if known and len(mine) == len(fees) and _wordy(str(fees[k - 1].get('description') or '')):
                # a supplier with rules of its own: its names for the same lines stay, the amounts are the proved ones
                old_ = fees[k - 1]
                x = dict(old_, netRM=x['netRM'], sstRM=x['sstRM'] if x.get('sstRM') is not None else old_.get('sstRM'), warnings=list(old_.get('warnings') or []) + warn)
                x['grossRM'] = round(x['netRM'] + x['sstRM'], 2) if x.get('sstRM') is not None else None
            new.append(x)
        # the words an older rule had for the same line are kept when they say more (a known fee name put right)
        parsed['fees'] = new
        s = dict(parsed.get('summary') or {})
        s.update(netRM=r['net'], sstRM=r['tax'], grossRM=r['gross'])
        if r.get('open'):
            say[:] = [w for w in say if not str(w).startswith('Discount printed')]
        s['evidence'] = {'netRM': 'Printed total before tax, by the table\'s columns' if r['proved'] else 'Read from the totals; not proved', 'grossRM': 'Printed total'}
        parsed['summary'] = s
        if r['proved']:
            say[:] = [w for w in say if not str(w).startswith('Discount printed on this invoice')]       # said below when there is one
            s.pop('discountRM', None)
            parsed['layoutProof'] = {'total': round(sum(f['net'] for f in mine), 2), 'rows': len(mine), 'how': r.get('how') or '', 'words': bool(r.get('words') and r.get('gross') is not None and abs(r['words'] - r['gross']) < .011)}
            if r.get('open') or r.get('bf'):
                parsed['layoutProof']['part'] = True                       # one page of an invoice of several: its totals are not this page's lines
        else:
            parsed['requiresManualFeeAudit'] = True
            parsed.pop('layoutProof', None)
            if r.get('chosen'):
                parsed['layoutChosen'] = True
        for n in r.get('notes') or []:
            say.append('Read by the table\'s columns: ' + n + ' — check it on the PDF')
        if r.get('gaps') and not r['proved']:
            g = ', '.join(str(n) for n in r['gaps'][:5])
            say.append('Row %s of the charges %s not read — add %s from the PDF' % (g, 'were' if len(r['gaps']) > 1 else 'was', 'them' if len(r['gaps']) > 1 else 'it'))
        if r['proved'] and 'tax' in r['doubts']:
            say.append('The tax of the lines and the tax printed under them do not agree — check the SST on the PDF')
        if r['proved'] and 'total' in r['doubts']:
            say.append('The printed total with tax could not be read for certain — check it on the PDF')
        if r.get('disc'):
            s['discountRM'] = r['disc']
            say.append('Discount printed on this invoice: the lines come to RM %s, the invoice to RM %s after a discount of RM %s — take it off the right fee before importing'
                       % tuple(format(x, ',.2f') for x in (r['net'], round(r['net'] - r['disc'], 2), r['disc'])))
    elif not known and mine and len(mine) == len(fees) and all(n is not None and abs(n - f['net']) < .006 for n, f in zip(nets, mine)):
        # 1D11: the same lines, but the older reading has the unit's cell in the description ("Seal Fee per 40HC", no unit)
        for x, f in zip(fees, mine):
            if not is_unit(f.get('uom')) or not (_near(f.get('qty'), f.get('rate'), f['net'], f.get('qty_d') or 0, f.get('rate_d') or 2)):
                continue
            a, b = _plain(x.get('description') or ''), _plain(f['desc'])
            if len(b) >= 4 and a != b and a.startswith(b) and a[len(b):] in (_plain(f['uom']), _plain('per ' + f['uom'])):
                x['description'] = re.sub(r'\s+', ' ', f['desc'])[:220]
            if _plain(x.get('description') or '') == b and not x.get('uom'):
                x['uom'], x['quantity'], x['unitPrice'] = str(f['uom']).upper()[:20], f['qty'], f['rate']
    if not take and r['proved'] and was and mine:
        parsed.setdefault('layoutProof', {'total': round(sum(f['net'] for f in mine), 2), 'rows': len(mine), 'how': r.get('how') or '', 'words': False} if len(mine) == len(fees) else None)
        if parsed.get('layoutProof') is None:
            parsed.pop('layoutProof', None)
    if not say:
        parsed.pop('ocrWarnings', None)
    return parsed
