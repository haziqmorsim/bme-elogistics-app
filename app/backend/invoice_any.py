"""BoilerMech 1D00 · an invoice of any layout — for a supplier (or a new layout) the scanner has no rules for.

invoice_scanner.parse_page reads a page's text, whoever read the page (the PDF's own text, Claude's page reading, Tesseract).
Its rules know the usual suppliers and numbered tables. This module looks at the same lines again, by what they say:

  number(lines)    the invoice number under any label ("INV NO", "No. Invois", "Invoice EPW-77 | 9 Dec 2026", "No. : 0004512"
                   under an INVOICE title) — never a D/O, PO, phone, registration or project number
  date(lines)      the invoice date ("Tarikh", "Dated", the only date above the table) — never the due date
  supplier(lines)  the company that prints the invoice: above "Bill To", with or without "Sdn Bhd" — never BoilerMech
  totals(lines)    the totals as printed: before tax, tax, total ("TOTAL 6,670.00 124.00 6,794.00", "Jumlah Besar",
                   "NETT TOTAL" after a discount) — each proved by the others
  rows(lines)      the charge lines, with or without row numbers, a wrapped description, an amount without cents

improve(parsed, lines, make_fee) puts them in only where the page's own reading has nothing, or where the rows read here add up to a
printed total and those read before do not. Nothing is guessed: rows that prove nothing are only used when there were none,
and they say so. Pure functions; synthetic examples only."""
import re

_F = re.I
DEC = r'\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2}'
MONEY = re.compile(rf'(?<![\w.,/-])(?P<neg>\(|-)?\s*(?:(?P<cur>RM|MYR)\s*)?(?P<n>{DEC})\)?(?![\d%/-])(?:\s*(?:RM|MYR)\b)?|(?<![\w.,])(?P<cur2>RM|MYR)\s*(?P<n2>\d{{1,3}}(?:,\d{{3}})+|\d+)(?![\d.,%])', _F)
SUFFIX = re.compile(r'\b(?:sdn\.?\s*b[hn]d|bhd|berhad|enterprise|ent\.?|trading|services?|logistics?|transport(?:ation)?|haulage|works|agenc(?:y|ies)|freight|shipping|forwarding|express|industries|engineering|crane|marketing|plt|holdings?'
                    r'|pengangkutan|perusahaan|syarikat|pte\.?\s*ltd|co\.?\s*,?\s*ltd|limited|brothers|resources|fumigation|control|rigging|packing|solutions?|movers?|supply|suppliers?|contractor|construction)\b', _F)
BUYER = re.compile(r'boiler\s*mech', _F)
_NOISE_NAME = re.compile(r'[!©®\\{}~^=<>_?\[\]*]|\bquotation\b', _F)


def buyer_line(t):
    """BoilerMech's own name, also as a scan misreads it ("BOLLERMECH", "Boftermech")."""
    if BUYER.search(t):
        return True
    import difflib
    return any(difflib.SequenceMatcher(None, w.lower(), 'boilermech').ratio() >= .72 for w in re.findall(r'[A-Za-z]{7,}', t))


def is_invoice(lines):
    """The page is an invoice, a bill or a debit note, with money on it — not the D/O, packing list, photo or purchase order
    scanned behind it (their numbers and dates are not an invoice's)."""
    top = lines[:30]
    titled = any(TITLE.search(l) and not re.search(r'\b(?:quotation|purchase\s+order|delivery\s+order|packing\s+list)\b', l, _F) for l in top)
    return titled and any(money(l) for l in lines)


TO = re.compile(r'^\W*(?:bill(?:ed)?\s*to|sold\s+to|invoice\s+to|to\b\s*[:.]?|m\s*/\s*s\b|messrs|customer|kepada|attn|attention|deliver(?:ed|y)?\s+to|ship\s+to|consignee|client|pelanggan)', _F)
TITLE = re.compile(r'\b(?:tax\s+invoice|e-?invoice|invoice|invois|bill|debit\s+note|cash\s+bill)\b', _F)
ENDS = re.compile(r'^\W*(?:sub\s*-?\s*total|total|grand|nett?\b\s*(?:total|amount|payable)|amount\s+(?:due|payable|before|excl)|balance|jumlah|sst\b|service\s+tax|sales\s+tax|tax\b|cukai|gst\b|discount|less\b|rounding|diskaun'
                  r'|ringgit|malaysian?\s+ringgit|rm\s*[:=]?\s*total|terms|payment|please|note|bank|e\s*&\s*o)', _F)


def _val(m):
    v = float((m.group('n') or m.group('n2')).replace(',', ''))
    return -v if m.group('neg') else v


def money(t):
    return [(_val(m), m.start(), m.end()) for m in MONEY.finditer(str(t or ''))]


# ── the header ──────────────────────────────────────────────────────────────────────────────────────────────────────
_TOKEN = r"(?P<v>(?:[A-Z]{1,6}[ ]?)?(?=[A-Z0-9/_.\-]*\d)[A-Z0-9][A-Z0-9/_.\-]{1,24})"
_LABEL = re.compile(r"\b(?:(?:tax\s+|e-?\s*)?inv(?:oice|ois)?|bill|invois|debit\s+note|cash\s+bill)\s*\.?\s*(?:no|number|num|nombor|bil|ref(?:erence)?|#|id)?\s*\.?\s*[:#>\-|]*\s*" + _TOKEN, _F)
_LABEL2 = re.compile(r"\b(?:no|nombor|bil|ref)\.?\s*(?:invois|invoice|inv|bill)\s*\.?\s*[:#>\-|]*\s*" + _TOKEN, _F)
_PLAIN = re.compile(r"(?:^|\s{1,})(?:(?:no|nombor|number|#)\s*\.?\s*[:#>\-]|#)\s*" + _TOKEN, _F)
_OTHER_NO = re.compile(r"\b(?:polic\w*|polis\w*|certificate|cert|sijil|endorsement|cover\s+note|[ohm]\s*/?\s*b\s*/?\s*l|[hm]?awb|booking|bkg|siono|si\b|d\s*/?\s*o|p\s*/?\s*o|b\s*/?\s*l|tel|fax|phone|h\s*/?\s*p|sst|gst|tin|brn|co(?:mpany)?|reg(?:istration|\.)?|job|project|account|a\s*/?\s*c|acc|quotation|order|delivery|lorry|vehicle|vessel|voyage|container|seal|page|customer|po|jalan|lot|pic|msic|cheque|item|service\s+tax|bank)\b[\s.:/]*(?:reg\S*\s*)?$", _F)
MONTH = r'(?:jan|feb|mac|mar|apr|mei|may|jun|jul|ogo|aug|sept?|okt|oct|nov|dis|dec)[a-z]*'
DATE = re.compile(rf'(?<![\d/.\-])(?:(?P<d>\d{{1,2}})\s*(?:st|nd|rd|th)?\s*[-/. ]\s*(?P<m>\d{{1,2}}|{MONTH})\s*[-/., ]\s*(?P<y>20\d{{2}}|\d{{2}})|(?P<y2>20\d{{2}})[-/.](?P<m2>\d{{1,2}})[-/.](?P<d2>\d{{1,2}}))(?![\d/\-])', _F)
_MON = {'jan': 1, 'feb': 2, 'mac': 3, 'mar': 3, 'apr': 4, 'mei': 5, 'may': 5, 'jun': 6, 'jul': 7, 'ogo': 8, 'aug': 8, 'sep': 9, 'okt': 10, 'oct': 10, 'nov': 11, 'dis': 12, 'dec': 12}


def dates_in(t):
    import datetime
    out = []
    for m in DATE.finditer(str(t or '')):
        d, mo, y = (m.group('d'), m.group('m'), m.group('y')) if m.group('d') else (m.group('d2'), m.group('m2'), m.group('y2'))
        mo = _MON.get(mo[:3].lower()) if mo[:1].isalpha() else int(mo)
        y = int(y) + (2000 if len(y) == 2 else 0)
        try:
            day = datetime.date(y, mo, int(d))
            out.append((day.strftime('%d/%m/%Y'), m.start(), m.end()))
        except (ValueError, TypeError):
            pass
    return out


def _good_no(v, line, at):
    v = re.sub(r'(?<=\d)[A-Z][a-z]{3,}.*$', '', v).strip(' .:-_/')
    if len(re.sub(r'\W', '', v)) < 3 or not re.search(r'\d', v) or dates_in(v) or re.fullmatch(r'(?:19|20)\d\d', v) or re.fullmatch(r'\d+\.\d{2}|\d{1,2}(?:st|nd|rd|th)', v, _F):
        return ''
    if len(re.findall(r'\d', v)) < 2 or ' ' in v and len(re.findall(r'\d', v)) < 3 or re.match(r'(?:job|po|do|so|quo|qtn|cn)\b', v, _F):
        return ''
    if _OTHER_NO.search(line[:at]):
        return ''
    return v


def likely(day):
    """A date an invoice can have: not in another decade (a misread year), not months ahead."""
    import datetime
    d = datetime.datetime.strptime(day, '%d/%m/%Y').date()
    today = datetime.date.today()
    return today - datetime.timedelta(days=4 * 366) <= d <= today + datetime.timedelta(days=92)


def number(lines):
    """The invoice number, or ''."""
    head = lines[:40]
    for rx in (_LABEL2, _LABEL):
        for i, l in enumerate(head):
            for m in rx.finditer(l):
                v = _good_no(m.group('v'), l, m.start())
                if v and not re.match(r'(?:date|terms|to|no|of|for)\b', v, _F):
                    return v
    title = next((i for i, l in enumerate(head) if TITLE.search(l) and len(l) < 70), None)
    if title is not None:
        for l in head[max(0, title - 6):title + 14]:
            for m in _PLAIN.finditer(l):
                v = _good_no(m.group('v'), l, m.start('v') - len(m.group(0).strip()) if False else m.start())
                if v:
                    return v
    # the label above its value: "INVOICE NO   DATE" / "EF-100   05/12/2026"
    for i, l in enumerate(head[:-1]):
        if re.search(r'\b(?:invoice|inv|invois|bill)\s*\.?\s*(?:no|number|#)', l, _F) and not re.search(r'\d{3}', l):
            for m in re.finditer(r'(?<!\S)' + _TOKEN + r'(?!\S)', head[i + 1]):
                v = _good_no(m.group('v'), head[i + 1], m.start())
                if v and len(v) >= 4:
                    return v
    return ''


_NOT_INV_DATE = re.compile(r'\b(?:due|deliver\w*|arrival|etd|eta|received|service|job|shipment|loading|expiry|valid\w*|print\w*|payment|from|do|d/o|p/?o)\s*(?:date)?\s*[:.\-]?\s*$', _F)


def date(lines, stop=None):
    head = lines[:stop if stop else 40]
    for rx in (r'\b(?:invoice|inv|invois|bill|document|doc)\s*\.?\s*(?:date|dated)\b', r'\btarikh(?:\s+invois)?\b', r'\bdated?\b'):
        for i, l in enumerate(head):
            for m in re.finditer(rx, l, _F):
                if _NOT_INV_DATE.search(l[:m.start()]):
                    continue
                got = [d for d in dates_in(l) if d[1] >= m.end()] or ([d for d in dates_in(head[i + 1])][:1] if i + 1 < len(head) and not dates_in(l) else [])
                if got:
                    return got[0][0]
    for i, l in enumerate(head[:20]):                                  # "Invoice    10th December 2026"
        if TITLE.search(l) and len(l) < 70 and dates_in(l) and not _NOT_INV_DATE.search(l[:dates_in(l)[0][1]]):
            return dates_in(l)[0][0]
    found = [d for l in head for d in dates_in(l) if not _NOT_INV_DATE.search(l[:d[1]])
             and not re.search(r'\b(?:et[ad]\w*|p\.?\s*o\.?\s*[ld]|vessel|voy\w*|arriv\w*|deliver\w*|due|shipment|loading|discharge|port|booking|valid\w*|b/?l)\b', l, _F)]
    return found[0][0] if len({d[0] for d in found}) == 1 else ''


def supplier(lines):
    """The issuer's name as printed, or ''."""
    cut = next((i for i, l in enumerate(lines[:30]) if TO.search(l)), min(len(lines), 14))
    best = ''
    for l in lines[:max(cut, 1)][:14]:
        # 1D21: from the table's heading on there are charges, not the issuer ("1 Transportation 3T trip … 101.00 101.00" was
        # taken for a company, so every page of one invoice had another "supplier" and became an invoice of its own)
        if re.search(r'\bdescription\b', l, _F) and re.search(r'\b(?:amount|qty|quantity|unit\s*price|rate)\b', l, _F):
            break
        if re.match(r'\W*\d{1,3}[.)]?\s+\S', l) and re.search(r'\d\.\d{2}\b', l):
            continue
        # the title or the buyer on the same line: "EXAMPLE CO SDN BHD    INVOICE"
        t = re.split(r'\s+(?=(?:tax\s+)?invoice\b|invois\b|bill\s+to\b)|\s{3,}|\|', l, flags=_F)[0]
        t = re.sub(r'\(?\s*(?:co(?:mpany)?\.?\s*(?:reg\.?\s*)?no\.?\s*:?\s*)?\(?\s*(?:\d{12}|\d{5,9}\s*-\s*[A-Z])\s*\)?.*$', '', t, flags=_F)
        t = re.sub(r'^\W*(?:invoice|invois|tax\s+invoice|original|copy)\b\s*', '', t, flags=_F).strip(' ,.-:;')
        if len(t) < 5 or buyer_line(t) or _NOISE_NAME.search(t) or re.search(r'\b(?:jalan|jln|lot\s+\d|taman|tel|fax|no\.?\s*\d|e-?mail|www|date|tarikh|page|persiaran|kawasan|industrial\s+park|selangor|kuala\s+lumpur|terms)\b', t, _F) or dates_in(t):
            continue
        letters = sum(ch.isalpha() for ch in t)
        if letters < 5 or letters < .6 * len(t.replace(' ', '')) or len(t) > 80:
            continue
        if SUFFIX.search(t):
            if re.search(r'\bsdn\.?\s*b[hn]d|\bberhad|\bplt\b|\bltd\b|enterprise|trading', t, _F):
                return re.sub(r'\s+', ' ', t)
            best = best or t
    return re.sub(r'\s+', ' ', best)


# ── the totals ──────────────────────────────────────────────────────────────────────────────────────────────────────
_NET = re.compile(r'sub\s*-?\s*total|total\s*\(?\s*(?:excl|before|exc\b|w/?o|without)|(?:amount|total)\s+(?:excl\w*|before)|taxable\s+amount|jumlah\s+(?:kecil|sebelum)|nett?\s+amount', _F)
_TAXL = re.compile(r'\b(?:sst|service\s+tax|sales\s+tax|gst|tax\s+amount|total\s+(?:tax|sst)|cukai)\b', _F)
_GROSS = re.compile(r'grand\s*total|total\s+(?:payable|due|amount\s+(?:due|payable)|incl\w*|inc\b)|amount\s+(?:due|payable)|balance\s+du\w*|nett?\s+(?:total|payable)|jumlah\s+(?:besar|keseluruhan|perlu)|total\s*\(?\s*(?:rm|myr)\b|\btotal\b|\bjumlah\b', _F)


def totals(lines):
    """{'net','sst','gross','disc','at'}: read from the bottom up, kept only when they agree with each other."""
    net = sst = gross = disc = None
    at = None
    for i in range(len(lines) - 1, -1, -1):
        l = lines[i]
        vals = [v for v, _, _ in money(l)]
        if not vals and re.match(r'^\W*(?:grand|total|sub|nett?|amount|balance|jumlah)', l, _F):
            g = re.search(rf'(?:RM|MYR)\s*({DEC})\s*$', l, _F)         # a scan ran the words together: "BALANCE DUMYR 22,700.00"
            vals = [float(g.group(1).replace(',', ''))] if g else []
        if not vals:
            continue
        w = re.split(r'(?:RM|MYR)?\s*[\d(]', l, maxsplit=1)[0] or l
        if re.search(r'\b(?:deposit|down\s*-?payment|advance|pre-?paid|paid|payments?\s+(?:received|made)|bayaran)\b', w, _F) and not re.search(r'\bto\s+be\s+paid\b', w, _F):
            gross = None if gross is not None and net is None and sst is None else gross      # what was "left to pay" under it is not the invoice's total
            continue
        if re.search(r'\b(?:discount|diskaun|less)\b', w, _F) and len(w) < 40:
            disc = abs(vals[-1]) if disc is None else disc
            at = i
            continue
        if not re.match(r'^\W*(?:[A-Za-z&/()%\d\s.]{0,14}\s)?(?:sub|total|grand|nett?|amount|balance|jumlah|sst|service|sales|tax|cukai|gst|taxable)', l, _F):
            continue
        if len(vals) >= 3 and _GROSS.search(w) and abs(vals[-3] + vals[-2] - vals[-1]) < .02:
            net, sst, gross = vals[-3], vals[-2], vals[-1]
            at = i
            break
        v = vals[-1]
        if _NET.search(w) and not re.search(r'incl', w, _F):
            if net is None:
                net = v
                at = i
        elif _TAXL.search(w) and not re.search(r'\bincl|\breg|\bno\b|\bid\b', w, _F):
            sst = v if sst is None else sst
            at = i
        elif _GROSS.search(w):
            if gross is None:
                gross = v
            elif net is None and v < gross:
                net = v
            at = i
    if net is None and gross is not None:
        net = round(gross - (sst or 0) + (disc or 0), 2) if (sst is not None or disc) else gross
    if gross is None and net is not None:
        gross = round(net + (sst or 0) - (disc or 0), 2)
    if sst is not None and net is not None and sst > .13 * abs(net) + .02:
        # "the tax" is the net or the total under another name, or the net found is the tax: work it out from the total
        if gross is not None and gross > sst and sst <= .13 * (gross - sst) + .02:
            net = round(gross - sst + (disc or 0), 2)
        elif gross is not None and gross >= net:
            sst = round(gross - net + (disc or 0), 2) or None
        else:
            sst = None
    if sst and net is not None and gross is not None and not disc and abs(net - gross) < .005 and sst <= .13 * (gross - sst) + .02:
        net = round(gross - sst, 2)                      # "Total" printed twice, the tax between them
    ok = net is not None and gross is not None and abs(net + (sst or 0) - (disc or 0) - gross) < .06
    if not ok and net is not None and gross is not None and sst is None and gross > net:
        sst, ok = round(gross - net + (disc or 0), 2), True
    return {'net': net, 'sst': sst, 'gross': gross, 'disc': disc, 'at': at, 'ok': ok}


# ── the charge lines ────────────────────────────────────────────────────────────────────────────────────────────────
_HEAD = re.compile(r'\b(?:description|particulars?|butiran|perkara|details?|item|service|charges?|keterangan)\b', _F)
_HEAD2 = re.compile(r'\b(?:amount|total|jumlah|rm|myr|price|rate|harga|qty|quantity|kuantiti|unit)\b', _F)
_UNIT = r'(?:units?|sets?|trips?|ctrs?|cntrs?|containers?|bl|b/l|cbm|m3|w/m|rt|kgs?|mt|tons?|days?|hours?|hrs?|lots?|pcs|nos?|shpt|shipment|job|pkgs?|pallets?|hari|jam|ls)'


_NOT_ROW = re.compile(r'\b(?:cheques?|crossed|payable\s+to|account\s+(?:no|payee)|e\s*&\s*o\.?\s*e|bank|receipt\s+of|computer\s+generated|signature)\b', _F)


def _name(d):
    """The charge's own words: the code and tax columns before it and the quantity after it taken off
    ("ABCD SST | Ocean freight - LCL 1.000 | SHIP" is "Ocean freight - LCL")."""
    parts = [x.strip() for x in re.split(r'\|', d) if re.search(r'[A-Za-z]{2}', x)]
    if len(parts) > 1 and re.fullmatch(r'\W*[A-Z0-9]{2,6}(?:\s+\W*(?:SST|SR|ZR|NT|TX)\W*)?', parts[0]):
        parts = parts[1:]
    if len(parts) == 1:
        d = parts[0]
    if len(parts) > 1:
        words = lambda x: len(re.findall(r'[A-Za-z]', re.sub(r'\b(?:SST|SR|ZR|NT|TX|SHIP|UNIT|SET|SHPT|MYR|RM)\b', '', x)))
        best = max(parts, key=words)
        # "Transport charges | Example Port to Example Mill": the name and its details stay together
        d = ' '.join(x for x in parts if x is best or words(x) >= 8) if words(best) else d
    d = re.sub(rf'\s+\d{{1,3}}(?:[.,]\d{{3,4}}|\.)\s*(?:{_UNIT}|ship)?\W*(?:[A-Za-z]\W*)?$', '', d, flags=_F)
    return d.strip(' |:;,-@\\~') or d


def _wordy(x):
    """Printed words, not what a scan makes of a stamp or a signature ("Reo! STOAG a a AP")."""
    w = re.findall(r'[A-Za-z]+', x)
    good = [y for y in w if len(y) >= 4 and re.search(r'[aeiou]', y, _F) and (y.isupper() or y.islower() or y.istitle())]
    return bool(good) and sum(map(len, good)) >= .55 * len(re.sub(r'[\s\d.,:/()&-]', '', x))


def _row(l):
    """A priced line → {desc, vals: numbers after the description, q, u} or None."""
    mm = [m for m in MONEY.finditer(l)]
    if not mm:
        return None
    # the money columns at the end of the line: from the first amount after which only numbers, units, codes follow
    k = len(mm) - 1
    if re.search(r'[A-Za-z]{4,}', re.sub(r'\b(?:RM|MYR|SST\S*|SV\d*|ZR|NA|' + _UNIT + r')\b', '', l[mm[-1].end():], flags=_F)):
        return None                       # words after the last amount: a sentence, not a row
    while k > 0 and not re.search(r'[A-Za-z]{3,}', re.sub(r'\b(?:RM|MYR|USD|SST\S*|SV\d*|ZR|NA|' + _UNIT + r')\b', '', l[mm[k - 1].end():mm[k].start()], flags=_F)):
        k -= 1
    desc = l[:mm[k].start()]
    vals = [_val(m) for m in mm[k:]]
    q = u = None
    t = re.search(rf'(?P<q>\d{{1,4}}(?:\.\d{{1,3}})?)\s*(?P<u>{_UNIT})?\s*(?:@|x)?\s*$', desc.rstrip(' |'), _F)
    if t and t.start() > 3 and not re.search(r'[A-Za-z]\s*$', desc[:t.start()].rstrip() if False else '') and re.search(r'[A-Za-z]{3}', desc[:t.start()]):
        q, u, desc = float(t.group('q')), t.group('u'), desc[:t.start()]
    lead = re.match(rf'^\s*(?P<q>\d{{1,4}}(?:\.\d+)?)\s*(?P<u>{_UNIT})\s+(?=[A-Za-z])', desc, _F)
    if lead and q is None:
        q, u, desc = float(lead.group('q')), lead.group('u'), desc[lead.end():]
    no = None
    n = re.match(r'^\s*(\d{1,2})[.)]?\s+(?=[A-Za-z(])', desc)
    if n:
        no, desc = int(n.group(1)), desc[n.end():]
    desc = re.sub(r'\s*\b(?:RM|MYR|SV\s?\d*|ZR|SST[- ]?\w{0,3})\s*$', '', desc.strip(' |:;,-@'), flags=_F).strip(' |:;,-@')
    if len(re.findall(r'[A-Za-z]', re.sub(rf'\b{_UNIT}\b', '', desc, flags=_F))) < 3 or _NOT_ROW.search(desc):
        return None                       # no words of its own ("6 DAY 48.00 288.00": the description is printed elsewhere)
    return {'no': no, 'desc': re.sub(r'\s+', ' ', _name(desc)), 'vals': vals, 'q': q, 'u': (u or '').upper(), 'raw': l}


def _net_by(r, way):
    v = r['vals']
    if way == 'last':
        return v[-1]
    if way == 'tax':                       # net, tax, total
        for i in range(len(v) - 2):
            if abs(v[i] + v[i + 1] - v[i + 2]) < .02 and v[i] > v[i + 1]:
                return v[i]
        if len(v) >= 2 and abs(v[-1] - v[-2]) < .005:
            return v[-1]
        return v[-1] if len(v) <= 2 else None
    if way == 'qty':                       # quantity x price
        if r['q'] and len(v) >= 2:
            for a in v[1:]:
                if abs(r['q'] * v[0] - a) <= max(.011, a * .0006):
                    return a
        return v[-1] if len(v) == 1 else None
    if way == 'first':
        return v[0]
    return None


def rows(lines, tot):
    """(rows with their net, proved by the printed total: True / False)."""
    end = tot['at'] if tot.get('at') is not None else len(lines)
    head = next((i for i, l in enumerate(lines[:end]) if _HEAD.search(l) and _HEAD2.search(_HEAD.sub('', l, count=1)) and not money(l) and len(l) < 120), None)
    first = next((i for i, l in enumerate(lines[:end]) if i > (head if head is not None else 1) and not TO.search(l) and not ENDS.match(l) and _row(l)), None)
    if first is None:
        return [], False
    out, pend = [], []
    begin = head + 1 if head is not None else first
    for l in lines[begin:end]:
        r = None if ENDS.match(l) else _row(l)
        if r and tot.get('sst') and re.search(r'\b(?:service\s+tax|sales\s+tax|sst|cukai)\W*$', r['desc'], _F) and abs(r['vals'][-1] - tot['sst']) < .005:
            continue                   # the tax on a line of its own among the charges
        if r:
            r['before'], pend = pend, []
            r['after'] = []
            out.append(r)
        elif re.search(r'invoice\s+cert\w*|checked\s+(?:by|o)|passed\s+for|received\s+by', l, _F) or re.fullmatch(r'(?:\W*\b(?:tax|code|rm|myr|rate|unit|qty|amount|price|no|uom|excl|incl|sst|description|total)\b\W*)+', l.strip(), _F):
            continue                   # a stamp on the paper, the second line of the table's header
        elif re.search(r'[A-Za-z]{3}', l) and not ENDS.match(l) and not _TAXL.match(l) and len(l) <= 140:
            pend.append(l.strip())
            if out:
                out[-1]['after'].append(l.strip())
        elif ENDS.match(l) and money(l) and out and re.match(r'^\W*(?:sub\s*-?\s*total)', l, _F):
            pend = []
    if len(out) > 1 and any(any(r['vals']) for r in out):
        out = [r for r in out if any(r['vals'])] or out       # a line of 0.00 beside lines with money is no charge
    if not out:
        return [], False
    want = [x for x in (tot.get('net'), tot.get('gross') if not tot.get('sst') else None) if x is not None]
    best = None
    for way in ('qty', 'tax', 'last', 'first'):
        nets = [_net_by(r, way) for r in out]
        if any(n is None for n in nets):
            nets = [n if n is not None else _net_by(r, 'tax') if _net_by(r, 'tax') is not None else r['vals'][-1] for n, r in zip(nets, out)]
        if any(abs(sum(nets) - w) < .05 for w in want):
            best = nets
            break
    proved = best is not None
    nets = best or [_net_by(r, 'qty') if _net_by(r, 'qty') is not None else _net_by(r, 'tax') if _net_by(r, 'tax') is not None else r['vals'][-1] for r in out]
    # the words of a wrapped description: under its price, or above it when the first row has words before it
    above = bool(out[0]['before']) and not (out[-1]['after'] and len(out) > 1 and not out[0]['after'])
    for k, (r, n) in enumerate(zip(out, nets)):
        r['net'] = round(n, 2)
        v = r['vals']
        i = next((j for j, x in enumerate(v) if abs(x - n) < .005), None)
        r['sst'] = v[i + 1] if i is not None and i + 2 < len(v) and abs(v[i] + v[i + 1] - v[i + 2]) < .02 else None
        if r['q'] and v and not (abs(r['q'] * v[0] - n) <= max(.011, abs(n) * .0006)) and abs(v[0] - n) > .005:
            r['q'] = None
        more = [x for x in (r['before'] if above else r['after']) if _wordy(x) and not re.match(r'^\W*(?:ocean|local|origin|destination)\s+charges\W*$', x, _F)][:3]
        if above:
            r['desc'] = ' '.join(more + [r['desc']])[:220]
        else:
            r['desc'] = ' '.join([r['desc']] + [x for x in more if len(x) <= 70])[:220]
    return out, proved


def improve(parsed, lines, make_fee, known=False):
    """The page's reading with what is missing put in. known: a supplier with rules of its own (only the header and the totals
    are filled; its rows are replaced only when they prove nothing and the rows here do)."""
    # a supplier whose invoices are known, and a page with neither a number nor a line by its rules: the debit note, schedule
    # or statement behind the invoice — read as one, the same amounts would be there twice
    if known and not parsed.get('fees') and not parsed.get('invoiceRef'):
        return parsed
    tot = totals(lines)
    invoice = is_invoice(lines)
    if not parsed.get('invoiceRef') and invoice:
        v = number(lines)
        if v:
            parsed['invoiceRef'], parsed['invoiceRefEvidence'] = v, 'Invoice number under its printed label'
    elif re.search(r'\d[A-Z][a-z]{3,}', parsed.get('invoiceRef') or ''):
        parsed['invoiceRef'] = re.sub(r'(?<=\d)[A-Z][a-z]{3,}.*$', '', parsed['invoiceRef'])
    if not parsed.get('invoiceDate') and invoice:
        v = date(lines)
        if v and likely(v):
            parsed['invoiceDate'] = v
    if not parsed.get('supplier') and invoice:
        v = supplier(lines)
        if v:
            parsed['supplier'], parsed['supplierEvidence'] = v, 'Company printed at the top of the invoice; verify'
    fees = parsed.get('fees') or []
    s = parsed.get('summary') or {}
    nets = [f.get('netRM') for f in fees]
    total = round(sum(n for n in nets if n is not None), 2)
    want = [x for x in (tot['net'], s.get('netRM'), None if tot['sst'] or s.get('sstRM') else tot['gross']) if x is not None]
    # the total less the tax, whichever way the page or its first reading gives them
    for g_, t_ in ((s.get('grossRM'), s.get('sstRM')), (tot['gross'], tot['sst']), (s.get('grossRM'), tot['sst']), (tot['gross'], s.get('sstRM'))):
        if g_ and t_ and 0 < t_ <= .13 * (g_ - t_) + .02:
            want.append(round(g_ - t_, 2))
    proved = bool(fees) and None not in nets and any(abs(total - w) < .05 for w in want)
    if not proved and tot['net'] is not None and not (known and fees and None not in nets and tot['sst'] and abs(tot['net'] - tot['sst']) < .05):
        got, ok = rows(lines, tot)
        # a page that had no lines and has no invoice number of its own is a schedule or an attachment of the invoice before it:
        # its amounts are that invoice's amounts again
        if got and (fees or parsed.get('invoiceRef')) and (ok or not fees and tot['ok'] and invoice):
            new = []
            for k, r in enumerate(got, 1):
                f = make_fee(r['no'] or k, r['desc'], r['raw'], r['net'], r['sst'], r['q'] or 1, r['u'] or 'UNIT',
                             ['Read from an unfamiliar invoice layout; check it against the PDF'] if ok else ['Unfamiliar invoice layout and the lines do not add up to the printed total — check each amount'])
                new.append(f)
            parsed['fees'] = fees = new
            total, proved = round(sum(r['net'] for r in got), 2), ok
    if proved and tot['ok']:
        # the printed totals, when the lines prove them
        base = next((w for w in want if abs(total - w) < .05), None)
        s = dict(s)
        if s.get('netRM') is None or abs((s.get('netRM') or 0) - total) > .05:
            s['netRM'] = base if base is not None else total
        if s.get('sstRM') and s.get('grossRM') and s['sstRM'] > .13 * abs(total) + .02 and 0 <= s['grossRM'] - total <= .13 * total + .02:
            s['sstRM'] = round(s['grossRM'] - total, 2)          # the net read again as the tax
        if s.get('sstRM') is None and tot['sst'] is not None and tot['sst'] <= .13 * abs(total) + .02:
            s['sstRM'] = tot['sst']
        if s.get('grossRM') is None and tot['gross'] is not None:
            s['grossRM'] = tot['gross']
        if tot['disc']:
            s['discountRM'] = tot['disc']
            parsed.setdefault('ocrWarnings', []).append('Discount printed on this invoice: the lines come to RM %s, the invoice to RM %s after a discount of RM %s — take it off the right fee before importing'
                                                        % tuple(format(x, ',.2f') for x in (total, round(total - tot['disc'], 2), tot['disc'])))
        s.setdefault('evidence', {})
        parsed['summary'] = s
    return parsed
