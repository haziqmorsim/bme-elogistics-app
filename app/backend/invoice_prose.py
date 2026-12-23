"""BoilerMech 1D06 · an invoice whose charges are written as sentences.

    Particulars                                                            Amount (RM)
    1  Being charges for transporting 1 unit panel from Example Works to
       Example Mill on 05/12/2026 by 40ft low bed trailer                     2,300.00
    2  Labour for lashing, 6 workers x 1 day                                     850.00

The readers before this one found the amounts, but took the numbers inside a sentence ("8,500 kg", "6 workers x 1 day",
"9.00am to 4.00pm") for quantities and prices, and gave the words of one charge to the next when the amount stands on the last
line. Here a table of only [No] Description Amount is read charge by charge: a charge begins at its number, after a wider gap, or
where its amount is; its words are kept as printed.

  charges(rows)                    [(description, amount)] or None when the page is not written like that
  put_right(parsed, rows, make)    the descriptions of the same amounts; the charges themselves when they add up to the total

Nothing is changed when it does not fit exactly. Pure functions; synthetic examples only."""
import re

_F = re.I
_MONEY = re.compile(r'^\W*(?:(?:RM|MYR)\s*)?(?P<n>\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2})\W*$', _F)
_TAIL = re.compile(r'\s+(?:(?:RM|MYR)\s*)?(?P<n>\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2})\s*$', _F)
_HEAD_D = re.compile(r'\b(?:descriptions?|particulars?|details?|butiran|keterangan|perkara|services?\s+rendered)\b', _F)
_HEAD_A = re.compile(r'\b(?:amount|amt|total|jumlah|rm|myr|price|harga)\b', _F)
_HEAD_OTHER = re.compile(r'\b(?:qty|quantity|kuantiti|uom|unit|rate|kadar|tax|sst|disc\w*|code|date|tarikh|lorry|vehicle|from|to|d/?o|ref\w*|weight|cbm)\b', _F)
_TOTAL = re.compile(r'^\W*(?:sub[\s-]*total|grand\s+total|total|nett?\b|jumlah|service\s+tax|sst|gst|sales\s+tax|tax\b|discount|less\s*(?::|discount|rebate|deposit|advance|credit)|rounding|amount\s+(?:due|payable)|balance|ringgit|e\s*\.?\s*&\s*o)', _F)
_REF = re.compile(r'^\W*(?:ref\b|refer|your\s+ref|our\s+ref|d\s*/?\s*o\b\.?\s*(?:no)?|p\s*/?\s*o\s*(?:no|:)|lorry\s+no|vehicle\s+no|as\s+per\s+attached|remarks?\b|note\b|date\s*:|\(?[A-Z]{1,3}\s?\d{1,4}\s?[A-Z]?\s+on\b)', _F)
_NO = re.compile(r'^\W?(\d{1,2})\s*[.)]?$')
_NO_IN = re.compile(r'^\(?(\d{1,2})\s*[.)]\s+(?=[A-Za-z])')
_LABEL = re.compile(r'\b(?:invoice\s+(?:no|date|to)|bill\s+to|attn|attention|terms?|tel|fax|page|project\s+no|p\.?\s*/?\s*o\.?\s+no|date)\b\s*\.?\s*:|^\W*to\s*:|\btel\b', _F)


def _num(m):
    return float(m.group('n').replace(',', ''))


def _line(r):
    """(number of the charge or None, its words, amount or None, more than one column of words, where the amount ends)."""
    cells = [c for c in r.cells if c.t.strip()]
    amt = end = None
    if cells:
        m = _MONEY.match(cells[-1].t)
        if m and len(cells) > 1:
            amt, end = _num(m), cells[-1].x1
            cells = cells[:-1]
            while cells and re.fullmatch(r'\W*(?:RM|MYR)\W*', cells[-1].t, _F):
                cells = cells[:-1]
    no = None
    if cells and len(cells) > 1:
        m = _NO.match(cells[0].t)
        if m:
            no, cells = int(m.group(1)), cells[1:]
        elif len(cells) == 2 and re.fullmatch(r'[A-Za-z0-9|!]{1,2}[.:,)]?', cells[0].t.strip()) and re.match(r'[A-Z(\d]', cells[1].t.strip()):
            no, cells = -1, cells[1:]                       # a scan's "1." read as "lz" or "ie": some number
    t = ' '.join(c.t for c in cells).strip()
    if no is None:
        m = _NO_IN.match(t)
        if m:
            no, t = int(m.group(1)), t[m.end():]
    return no, t, amt, len(cells) > 1, end


def _body(rows):
    """The rows of the charges: from the table's heading (or the line that opens them) to the first total. None: another kind of table."""
    head = start = None
    for i, r in enumerate(rows):
        t = r.text
        if _HEAD_D.search(t) and _HEAD_A.search(t) and not re.search(r'\d\.\d{2}\b', t):
            if _HEAD_OTHER.search(re.sub(r'\b(?:services?\s+rendered|amount\s*\(?\s*(?:rm|myr)?\)?|(?:unit\s+)?total)\b', '', t, flags=_F)):
                return None
            head = i
            break
    lines = [_line(r) for r in rows]
    first = next((i for i in range(0 if head is None else head + 1, len(rows)) if lines[i][2] is not None and not _TOTAL.match(lines[i][1])), None)
    if first is None:
        return None
    if head is not None:
        start = head + 1
    else:
        # no heading: up from the first amount while the lines belong together
        start = first
        while start > 0 and first - start < 6:
            t, q = rows[start - 1], rows[start]
            if _LABEL.search(t.text) or t.text.rstrip().endswith(':') or len([c for c in t.cells if c.t.strip()]) > 2 or q.y - t.y > 1.9 * max(t.h, q.h, 6) \
                    or not re.search(r'[a-z]{3}', t.text) or abs(t.cells[-1 if lines[start - 1][0] is not None else 0].x0 - q.cells[-1 if lines[start][0] is not None and lines[start][2] is None else 0].x0) > 60:
                break
            start -= 1
    stop = next((i for i in range(first, len(rows)) if _TOTAL.match(rows[i].text)), None)
    if stop is None:
        stop = max(i for i in range(first, len(rows)) if lines[i][2] is not None) + 1
    return [(rows[i], lines[i]) for i in range(start, stop) if rows[i].text.strip()]


def _counts(nos):
    """1, 2, 3 … (or going on from the page before); one a scan misread (-1) counts as the number it should be."""
    known = [n - i for i, n in enumerate(nos) if n > 0]
    return len(set(known)) <= 1


def _split(body):
    """The charges: at their numbers, at the wider gaps, or by where the amounts are. None when none of these fits every charge."""
    n = len(body)
    ways = []
    at = [i for i, (_, l) in enumerate(body) if l[0] is not None]
    if at and at[0] == 0 and _counts([body[i][1][0] for i in at]):
        ways.append(at)
    if n > 1 and body[0][0].exact:
        gaps = [b[0].y - a[0].y for a, b in zip(body, body[1:])]
        base = sorted(gaps)[len(gaps) // 5]
        if base > 0 and max(gaps) >= 1.2 * base:
            ways.append([0] + [i + 1 for i, g in enumerate(gaps) if g >= 1.2 * base])
    amt = [i for i, (_, l) in enumerate(body) if l[2] is not None]
    if amt[0] == 0 and (amt[-1] != n - 1 or len(amt) == n or len(amt) == 1):
        ways.append(amt)
    if amt[-1] == n - 1 and (amt[0] != 0 or len(amt) == n):
        ways.append([0] + [i + 1 for i in amt[:-1]])
    for w in ways:
        parts = [body[a:b] for a, b in zip(w, w[1:] + [n])]
        parts = [p for p in parts if not (all(l[2] is None for _, l in p) and p[-1][1][1].rstrip().endswith(':'))]
        if parts and all(sum(l[2] is not None for _, l in p) == 1 for p in parts):
            return parts
    return None


def charges(rows):
    """[(description, amount)] of a page whose table is only words and amounts, else None."""
    if not rows:
        return None
    body = _body(list(rows))
    if not body or len(body) > 120 or sum(l[3] for _, l in body) > .15 * len(body):
        return None
    ends = [l[4] for _, l in body if l[4] is not None]
    wide = max(c.x1 for r, _ in body for c in r.cells) - min(c.x0 for r, _ in body for c in r.cells)
    if max(ends) - min(ends) > .05 * wide:
        return None                                     # the amounts do not stand under each other
    parts = _split(body)
    if not parts:
        return None
    out = []
    for p in parts:
        while len(p) > 1 and p[-1][1][2] is None and _REF.match(p[-1][1][1]):
            amount = next(l[2] for _, l in p if l[2] is not None)
            p = p[:-1]
            if all(l[2] is None for _, l in p):
                p = p + [(None, (None, '', amount, False, None))]
                break
        words = re.sub(r'\s+', ' ', ' '.join(l[1] for _, l in p)).strip(' ;')
        if not re.search(r'[A-Za-z]{3}', words):
            return None
        out.append((words, next(l[2] for _, l in p if l[2] is not None)))
    return out


_FROM_WORDS = ('description', 'originalOcrDescription', 'code', 'stage', 'service', 'reason', 'aiInterpretation', 'confidence')


def put_right(parsed, rows, make, clean=None):
    """The words of each charge as printed; the charges themselves when only these add up to the printed total."""
    got = charges(rows)
    if not got:
        return parsed
    fees = parsed.get('fees') or []
    have = [round(f.get('netRM') or 0, 2) for f in fees]
    want = [round(a, 2) for _, a in got]
    s = parsed.get('summary') or {}
    say = clean or (lambda t: t)
    if sorted(have) == sorted(want):
        left = list(got)
        for f in fees:
            i = next(i for i, (_, a) in enumerate(left) if round(a, 2) == round(f.get('netRM') or 0, 2))
            words = say(left.pop(i)[0])[:220]
            f['asPrinted'] = True                       # read whole: the clean-up of table tails has nothing to take off it
            if re.sub(r'\W', '', words).lower() == re.sub(r'\W', '', str(f.get('description') or '')).lower():
                continue
            x = make(f.get('lineNumber') or 1, words, words, f.get('netRM'), f.get('sstRM'), f.get('quantity') or 1, f.get('uom') or 'UNIT', [])
            f.update({k: x[k] for k in _FROM_WORDS if k in x})
            f['warnings'] = [w for w in f.get('warnings') or [] if 'description is hard to read' not in str(w) and 'crane location' not in str(w).lower()] + [w for w in x.get('warnings') or [] if w not in (f.get('warnings') or [])]
            f['warnings'] = list(dict.fromkeys(f['warnings']))
        return parsed
    total = [round(v, 2) for v in (s.get('netRM'), (s.get('grossRM') or 0) - (s.get('sstRM') or 0)) if v]
    if round(sum(want), 2) in total and round(sum(have), 2) not in total:
        parsed['fees'] = [make(k, say(d)[:220], d, round(a, 2), None, 1, 'UNIT', []) for k, (d, a) in enumerate(got, 1)]
        for f in parsed['fees']:
            f['asPrinted'] = True
        parsed['summary'] = dict(s, netRM=round(sum(want), 2))
        parsed['ocrWarnings'] = [w for w in parsed.get('ocrWarnings') or [] if not re.search(r'do not add up|not read — add|does not match printed', str(w))]
    return parsed
