"""1C53 · Key fields read across the whole scan, after each page was read on its own.

A page often has the answer that the label on another page (or another invoice of the same upload) left out:

  * the main container / equipment type ("40HC", "40FR", "20GP", "LCL", "FCL", "TRUCK") from the fees and the printed
    container list — what the audited ledger calls "container";
  * where the cargo went when no POL / POD label was printed: the route written in a fee or remark line
    ("20FT SUBANG JAYA TO EXAMPLE CITY", "FROM EXAMPLECO, SUBANG JAYA TO EXAMPLE TOWN, JOHOR"), the most common one on
    a trucking bill with many trips;
  * a place name the scan misread by one letter ("MIRT, SARAWAK" → MIRI), when exactly one known town fits;
  * the payment term of an invoice where it could not be read, when the same supplier's other invoices in the same
    upload all print one term (marked, to be checked);
  * the project of an invoice that lists the same containers as another invoice of the upload with a project
    (fumigation, haulage and freight bills of one shipment).

Everything taken from elsewhere says where it came from, so a person can check it."""
import collections
import re
from pathlib import Path

try:
    import invoice_scanner as _sc
except Exception:   # noqa: BLE001
    _sc = None

# ------------------------------------------------------------------ known places (the From / To list of the app)
_GAZ = None
_LOCAL = set()     # names of places in Malaysia
_STATES = set()    # the Malaysian states
_PRIMARY = {}      # a place's own name (not its other names) → its state / country


def gazetteer():
    """{UPPER NAME: name} of the towns, ports and states the app knows (web/bm_places_data.js)."""
    global _GAZ
    if _GAZ is not None:
        return _GAZ
    _GAZ = {}
    try:
        import json
        text = (Path(__file__).resolve().parent.parent / 'web' / 'bm_places_data.js').read_text(encoding='utf-8')
        states = json.loads(_array_at(text, text.index('states:[') + 7))
        rows = json.loads(_array_at(text, text.index('p:[') + 2))
        m = re.search(r'\blocal\s*:\s*(\d+)', text)
        local = int(m.group(1)) if m else 16
        for k, name in enumerate(states):
            _GAZ[name.upper()] = name
            if k < local:
                _LOCAL.add(name.upper())
                _STATES.add(name)
        for row in rows:
            if not row or not isinstance(row[0], str):
                continue
            if len(row) > 4 and isinstance(row[4], int) and 0 <= row[4] < len(states):
                _PRIMARY.setdefault(row[0].upper(), states[row[4]].upper())
            names = [row[0]] + [a for a in (row[5] if len(row) > 5 and isinstance(row[5], list) else []) if isinstance(a, str)]
            for name in names:     # the place and the other names it goes by
                _GAZ.setdefault(name.upper(), name)
                if len(row) > 4 and isinstance(row[4], int) and row[4] < local:
                    _LOCAL.add(name.upper())
    except (OSError, ValueError):
        pass
    return _GAZ


def in_malaysia(place):
    """True when the place (or its state) is a Malaysian one the app knows ('SUBANG JAYA', 'NILAI', 'MIRI, SARAWAK')."""
    gaz = gazetteer()
    for part in re.split(r'[,/]', str(place or '').upper()):
        words = re.findall(r'[A-Z]+', part)
        for b in range(len(words), 0, -1):            # the town as written first ("SUBANG JAYA …", "NILAI")
            if ' '.join(words[:b]) in _LOCAL:
                return True
        for a in range(1, len(words)):                # … or a Malaysian state written after it
            name = ' '.join(words[a:])
            if name in _LOCAL and name in gaz and gaz[name] in _STATES:
                return True
    return False


def _array_at(text, start):
    """The JSON array that starts at text[start] ('['), brackets inside strings ignored."""
    depth, quote, esc = 0, False, False
    for i in range(start, len(text)):
        c = text[i]
        if quote:
            if esc:
                esc = False
            elif c == '\\':
                esc = True
            elif c == '"':
                quote = False
        elif c == '"':
            quote = True
        elif c == '[':
            depth += 1
        elif c == ']':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError('unterminated array')


def fix_place(value):
    """'MIRT, SARAWAK, MALAYSIA' → 'MIRI, SARAWAK, MALAYSIA': the first word is changed only when it is not a known
    place itself and exactly one known one-word place of the same length, in the state written after it, differs from
    it in one letter."""
    v = str(value or '')
    m = re.match(r'^([A-Za-z]{4,12})(?=$|\s*,)', v)     # the town alone before the state ("MIRT, SARAWAK"), not "LAHAD DATU"
    if not m:
        return v
    word = m.group(1).upper()
    gaz = gazetteer()
    if not gaz or word in gaz or any(k.startswith(word + ' ') for k in gaz):
        return v
    near = sorted({k for k in _PRIMARY if ' ' not in k and len(k) == len(word) and sum(a != b for a, b in zip(k, word)) == 1})
    rest = v[m.end():].upper()
    # only with the state written after the town, and it must be that town's state ("MIRT, SARAWAK" → MIRI) — a name
    # alone could be a real place abroad that the list does not know (a foreign port one letter from a Malaysian town)
    near = [k for k in near if _PRIMARY[k] and _PRIMARY[k] in rest]
    if len(near) != 1:
        return v
    fixed = near[0] if m.group(1).isupper() else gaz[near[0]]
    return fixed + v[m.end():]


# ------------------------------------------------------------------ container numbers and types
_LETTER = {c: v for c, v in zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', [10, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 24, 25, 26, 27, 28, 29,
                                                              30, 31, 32, 34, 35, 36, 37, 38])}
_DIGIT_FIX = str.maketrans('OoQDIlL|SsZzB$§?', '0000111155228550')


def check_digit_ok(code):
    """ISO 6346: 'CAIU9291110' → True when the last digit is the check digit of the first ten characters."""
    if not re.fullmatch(r'[A-Z]{4}\d{7}', code):
        return False
    total = sum((_LETTER[c] if c.isalpha() else int(c)) * (2 ** i) for i, c in enumerate(code[:10]))
    return total % 11 % 10 == int(code[10])


def container_numbers(texts):
    """Container numbers printed in the texts (owner code + 7 digits); a number read with letters for digits counts
    only when its check digit then fits."""
    out = []
    for t in texts:
        for owner, rest in re.findall(r'\b([A-Z]{3}[UJZ])\s?([0-9OQDIlL|SZB$§?]{7})(?![0-9A-Z])', str(t or '').upper()):
            if rest.isdigit():
                code = owner + rest
            else:
                code = owner + rest.translate(_DIGIT_FIX)
                if not (code[4:].isdigit() and check_digit_ok(code)):
                    continue
            if code not in out:
                out.append(code)
    return out


_TYPES = (('40FR', r"(?<!\d)40\s*['’′`]?\s*(?:FT\s*)?(?:FR\b|F/R\b|FLAT\s*-?\s*RACK)"),
          ('20FR', r"(?<!\d)20\s*['’′`]?\s*(?:FT\s*)?(?:FR\b|F/R\b|FLAT\s*-?\s*RACK)"),
          ('40OT', r"(?<!\d)40\s*['’′`]?\s*(?:FT\s*)?(?:OT\b|OPEN\s*TOP)"),
          ('20OT', r"(?<!\d)20\s*['’′`]?\s*(?:FT\s*)?(?:OT\b|OPEN\s*TOP)"),
          ('40HC', r"(?<!\d)40\s*['’′`;]?\s*1?\s*(?:FT\s*)?H\s*1?\s*[CQGO0](?:\b|(?=[^A-Z]))|(?<!\d)40\s*['’′]?\s*HIGH\s*CUBE|(?<!\d)4[0G]\W?HC\b"),
          ('40GP', r"(?<!\d)40\s*['’′`;]?\s*(?:FT\s*)?(?:G\s*P|DC|DV)\b|(?<!\d)40\s*['’′]?\s*GENERAL"),
          ('20GP', r"(?<!\d)20\s*['’′`;]?\s*(?:FT\s*)?(?:G\s*P|DC|DV)\b|(?<!\d)206P\b|(?<!\d)20\s*['’′]?\s*GENERAL"),
          ('40FT', r"(?<!\d)40\s*(?:FT\b|FEET\b|FOOTER\b|['’′`](?!\s*(?:H|G|F|O|1H)))"),
          ('20FT', r"(?<!\d)20\s*(?:FT\b|FEET\b|FOOTER\b|['’′`](?!\s*(?:H|G|F|O|1H)))"))


def main_type(doc):
    """The main container / equipment type of an invoice ('' when none is printed)."""
    texts = []
    for f in doc.get('fees') or []:
        texts.append(str(f.get('description') or '') + ' ' + str(f.get('rawText') or ''))
    texts += [str(x) for x in (doc.get('printedRefs') or []) + (doc.get('_ctx') or [])]
    text = ' | '.join(texts).upper()
    count = collections.Counter()
    for name, rx in _TYPES:
        for m in re.finditer(rx, text):
            q = re.search(r'(\d{1,3})\s*[X×]\s*$', text[max(0, m.start() - 6):m.start()])
            count[name] += int(q.group(1)) if q else 1
    # a size that is also written with its type counts for the type ("40'HC" is not a second 40FT)
    for size in ('40', '20'):
        typed = sum(v for k, v in count.items() if k.startswith(size) and not k.endswith('FT'))
        if typed:
            count.pop(size + 'FT', None)
    if count:
        best = max(count.items(), key=lambda kv: (kv[1], -[n for n, _ in _TYPES].index(kv[0])))[0]
        return best
    if re.search(r'\bL\.?\s?C\.?\s?L\b', text):
        return 'LCL'
    if re.search(r'\bF\.?\s?C\.?\s?L\b', text):
        return 'FCL'
    return ''


# ------------------------------------------------------------------ the scan as a whole
def _norm(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())


def _route_lines(doc):
    lines = []
    for f in doc.get('fees') or []:
        lines += [str(f.get('description') or ''), str(f.get('rawText') or '')]
    lines += [str(x) for x in doc.get('_ctx') or []]
    out = []
    for x in lines:
        x = re.sub(r'\s*→\s*', ' TO ', x)
        x = re.sub(r'^.*?·\s*', '', x)                 # "Land transport · Subang → Example Town"
        x = re.sub(r'^\W*\d{1,3}[.)]?\s+(?=[A-Za-z])', '', x)   # the printed row number
        if x.strip():
            out.append(x)
    return out


def _route_fill(doc):
    if not _sc or (doc.get('dest') and doc.get('origin')):
        return
    dests, origins = collections.Counter(), collections.Counter()
    for line in _route_lines(doc):
        r = _sc.route_from_text(line)
        if not r:
            continue
        a, b = _sc.clean_place(r[0]), _sc.clean_place(r[1])
        if b and not re.search(r'\b(?:VESSEL|CARGO|LOAD|SITE|CUSTOMER|WAREHOUSE|DEPOT|YARD|STORE|PORT\s+KLANG\s+STORE)\b|^\W*(?:FACTORY|PORT|JETTY|TERMINAL|AIRPORT|DOOR|CY|CFS)\W*$', b, re.I):
            dests[b.upper()] += 1
        if a and not re.fullmatch(r'(?:THE\s+)?(?:FACTORY|PORT|SITE|WAREHOUSE|DEPOT|YARD|STORE|JETTY|CUSTOMER|TERMINAL|AIRPORT|DOOR|CY|CFS)', a.strip(), re.I):     # 1D11: no place's name
            origins[a.upper()] += 1
    if dests and not doc.get('dest'):
        best = dests.most_common(1)[0][0]
        doc['dest'] = best
        doc['destEvidence'] = 'Route written in the fees / remarks' + (' (most trips)' if len(dests) > 1 else '')
    if origins and not doc.get('origin'):
        doc['origin'] = origins.most_common(1)[0][0]


# 1C54: the code a supplier already has in Journey, when the scanner's own name for it differs (the ledger's code wins)
LEDGER_CODES = {'CARELINK': ('CLC', 'CARELINK'), 'FM GLOBAL': ('FM', 'FMG', 'FM GLOBAL')}


def ledger_code(short, full, known):
    """The supplier code to use: the scanner's code when Journey already uses it (or nothing is known), else the code
    Journey uses for the same supplier (only the listed aliases — never a guess from initials, which could merge two
    different suppliers)."""
    short = str(short or '').strip()
    known = {str(k).strip().upper() for k in known or () if str(k).strip()}
    if not short or not known or short.upper() in known:
        return short
    for code in LEDGER_CODES.get(short.upper(), ()):
        if code in known:
            return code
    return short


def apply(scan, known_suppliers=None):
    """Fill / correct the key fields of every invoice of a scan result in place; returns the number of fields set."""
    docs = [d for d in scan.get('invoices') or [] if isinstance(d, dict)]
    n = 0
    for d in docs:
        code = ledger_code(d.get('supplierShort'), d.get('supplier'), known_suppliers)
        if code and code != d.get('supplierShort'):
            d.setdefault('ocrWarnings', []).append('Supplier code %s as already used in Journey (scanned as %s)' % (code, d.get('supplierShort')))
            d['supplierShort'] = code
            n += 1
    for d in docs:
        try:
            for key in ('origin', 'dest'):
                v = str(d.get(key) or '')
                if v and _sc:
                    clean = _sc.clean_place(v)
                    if clean and clean != v:
                        d[key] = clean
                if d.get(key):
                    fixed = fix_place(d[key])
                    if fixed != d[key]:
                        d.setdefault('ocrWarnings', []).append('Place "%s" read as "%s" — check the PDF' % (d[key], fixed))
                        d[key] = fixed
                        n += 1
            before = (d.get('origin'), d.get('dest'))
            _route_fill(d)
            n += before != (d.get('origin'), d.get('dest'))
            kind = main_type(d)
            way = ''
            try:
                import fee_codes
                way = fee_codes.direction(d)
            except Exception:   # noqa: BLE001
                pass
            moves = any(re.search(r'\bTRAN\w{0,2}S?\w{0,2}PO\w*|ORTATION|HAULAGE|TRUCK|LORRY|TRAILER|DELIVERY(?!\s+ORDER)|LAND\s+TRANSPORT|→',
                                  str(f.get('description') or ''), re.I) for f in d.get('fees') or [])
            if way == 'road' and moves and kind not in ('LCL', 'FCL'):
                kind = (kind + ' · ' if kind else '') + 'TRUCK'
            if kind:
                d['containerType'] = kind
                old = str(d.get('container') or '')
                if _norm(kind.split(' · ')[0]) not in _norm(old):
                    d['container'] = kind + (' · ' + old if old else '')
                    n += 1
        except Exception:   # noqa: BLE001 — never lose a scan over a key field
            continue
    n += _terms_by_supplier(docs)
    n += _project_by_containers(docs)
    return n


def _terms_by_supplier(docs):
    by = collections.defaultdict(list)
    for d in docs:
        by[_norm(d.get('supplierShort') or d.get('supplier'))].append(d)
    n = 0
    for sup, group in by.items():
        if not sup or len(group) < 2:
            continue
        printed = [str(d.get('invoiceTerms') or '').strip() for d in group if str(d.get('invoiceTerms') or '').strip()]
        if not printed:
            continue
        common = collections.Counter(_norm(t) for t in printed).most_common()
        if len(common) > 1 and common[0][1] < 2 * common[1][1]:
            continue    # the supplier's invoices disagree: nothing to copy
        term = next(t for t in printed if _norm(t) == common[0][0])
        if _sc and hasattr(_sc, 'usual_term') and not _sc.usual_term(term) and not re.search(r'FROM\s+INV', term, re.I):
            continue
        for d in group:
            if not str(d.get('invoiceTerms') or '').strip():
                d['invoiceTerms'] = term
                d['invoiceTermType'] = 'Payment'
                d['invoiceTermEvidence'] = "Not readable on this invoice — the supplier's other invoices in this upload print %s" % term
                d['invoiceTermInferred'] = True
                d.setdefault('warnings', []).append('Payment term %s taken from the same supplier\'s other invoices in this upload — check the PDF' % term)
                n += 1
    return n


_LOOSE_FIX = str.maketrans('OoQDIlL|SsZzB$§?GA', '000011115522855064')


def loose_numbers(texts):
    """Container numbers for comparing two invoices of one upload: letters the scan put for digits are read as digits
    and 'CAILI9291110' as CAIU9291110 — no check digit asked; two numbers that differ in one digit count as the same
    (see shared())."""
    out = set()
    for t in texts:
        t = re.sub(r'([A-Z]{3})(?:LI|IJ|LJ|IL|II)(?=[0-9OSGAZB$§]{6,7})', r'\1U', str(t or '').upper())
        for owner, rest in re.findall(r'\b([A-Z]{3}[UJZ])\s?([0-9OQDIL|SZB$§?GA]{7})(?![0-9A-Z])', t):
            digits = rest.translate(_LOOSE_FIX)
            if digits.isdigit():
                out.add(owner + digits)
    return out


def shared(a, b):
    """How many containers of a are also in b (same owner code, at most one digit different)."""
    n = 0
    for x in a:
        if x in b or any(y[:4] == x[:4] and sum(p != q for p, q in zip(x[4:], y[4:])) <= 1 for y in b):
            n += 1
    return n


def _project_by_containers(docs):
    boxes = []
    for d in docs:
        texts = [str(x) for x in (d.get('printedRefs') or []) + (d.get('_ctx') or [])]
        texts += [str(d.get('container') or ''), str(d.get('equipmentEvidence') or '')]
        for f in d.get('fees') or []:
            texts += [str(f.get('description') or ''), str(f.get('rawText') or '')]
        boxes.append(loose_numbers(texts))
    n = 0
    for i, d in enumerate(docs):
        if str(d.get('shipment') or '').strip() or not boxes[i]:
            continue
        best = None
        for j, other in enumerate(docs):
            proj = str(other.get('shipment') or '').strip()
            if j == i or not proj or not re.match(r'^[A-Z]{1,3}\d', proj, re.I):
                continue
            same = shared(boxes[i], boxes[j])
            if same >= 2 or (same == 1 and len(boxes[i]) == 1 and len(boxes[j]) == 1):
                if best is None or same > best[1]:
                    best = (proj, same, other.get('invoiceRef') or '')
        if best:
            d['shipment'] = best[0]
            d['projectSource'] = 'same containers as invoice %s (%d shared)' % (best[2], best[1])
            d.setdefault('warnings', []).append('Project %s: the same containers are on invoice %s — confirm it before import.' % (best[0], best[2]))
            for f in d.get('fees') or []:
                if not f.get('shipment'):
                    f['shipment'] = best[0]
            n += 1
    return n
