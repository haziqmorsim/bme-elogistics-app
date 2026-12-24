"""BoilerMech 1D03 · Claude's reading of a scanned invoice page checked before it is believed.

Claude copies the page and, under it, lists the invoice's main figures again (ai_page_reader, PART 2). Two copies of the same
print must be the same: an invoice number that differs by one character, an amount that is in one and not in the other, is a
misreading by one of them. A number has no arithmetic to prove it, so it is also looked for by Tesseract at the head of the
page — a reader that makes other mistakes than Claude does.

  summary(parsed, fields, text, …)   what is missing in the reading filled from the list, what the two do not agree on → reasons
  head(img), numbers(parsed, head)   the invoice number and the date seen by Tesseract too: 'same', 'other' (and what it reads), ''
  decide(first, second, other)       the number two of the three readers agree on

A reason sends the page to the stronger model once, as before; what is still open is said on the invoice."""
import re

import invoice_layout as L

_key = L._plain


def _printed(v, text_key):
    """The figure or word is somewhere in the copied page, character by character."""
    k = _key(v)
    return bool(k) and k in text_key


def _amount(v):
    n = L.num(str(v or '').replace('RM', '').replace('MYR', '').strip())
    return round(n[0], 2) if n else None


def _figure_in(v, figures):
    return v is None or any(abs(abs(v) - f) < .006 for f in figures)


def _rows(fields, figures):
    """The charges of the list as the layout reader's rows; None when one of their amounts is not on the copied page."""
    out = []
    for i, (d, q, u, p, a, t, g) in enumerate(fields.get('rows') or []):
        net, tax, gross, rate = _amount(a), _amount(t), _amount(g), _amount(p)
        if net is None and gross is None:
            continue
        # a figure worked out instead of copied (an amount with tax the table does not print) is left out
        gross = gross if _figure_in(gross, figures) else None
        tax = tax if _figure_in(tax, figures) else None
        unseen = 0
        if not _figure_in(net, figures):
            # the copy has it a digit different: one such figure may stand, when the list's own lines then come to the printed total
            unseen = next((f for f in figures if net is not None and L.slip(f, net)), 0) if not any(x.get('unseen') for x in out) else 0
            if gross is None and not unseen:
                return None
            net = net if unseen else None
        qn = L.num(q)
        u = L._PER.sub('', u or '')                                   # "per trip", "/cntr" → the unit
        d = re.sub(r'(?i)\s+(?:per\s+|/\s?)%s$' % re.escape(u), '', d) if u else d
        dec = lambda s: len(s.split('.')[1]) if re.fullmatch(r'[\d,]+\.\d+', s or '') else 0
        out.append({'desc': d, 'qty': qn[0] if qn else None, 'qty_d': qn[1] if qn else 0, 'uom': u or None, 'rate': rate, 'rate_d': dec(p) or 2, 'net': net, 'tax': tax, 'gross': gross,
                    'raw': '   '.join(x for x in (d, q, u, p, a, t, g) if x), 'more': [], 'i': i, 'y': None, 'section': '', 'no': i + 1, 'unseen': unseen})
    return out


def summary(parsed, fields, text, make_fee, known=False, fits=None):
    """Puts what only the list has into `parsed`; returns the reasons to look at the page again."""
    why = []
    if not fields:
        return why
    tk = _key(text)
    seen_ = str(text or '')
    try:                                                              # ringgit and sen in two columns: the list has them as one figure
        import page_cells
        rows_ = page_cells.from_text(seen_)
        head_, cols_, _ = L.find_head(rows_)
        joined = L._sen(rows_, head_, cols_)[0]
        if joined is not rows_:
            seen_ += '\n' + '\n'.join(r.text for r in joined)
    except Exception:  # noqa: BLE001
        pass
    figures = [abs(f[0]) for f in (L.num(w) for w in re.findall(r'\(?-?[\d][\d,]*(?:\.\d+)?\)?', seen_)) if f]
    # ── the number
    b = L.as_number(fields.get('no') or '', True)
    a = parsed.get('invoiceRef') or ''
    if b:
        if _key(a) == _key(b):
            parsed['aiNumberTwice'] = True
        elif not _printed(b, tk):
            why.append('invoice number')                             # copied twice, not the same both times
            parsed['aiNumberOther'] = b
            if not a:
                parsed['invoiceRef'], parsed['invoiceRefEvidence'] = b, 'Listed by Claude; not found in its copy of the page'
        elif not a:
            parsed['invoiceRef'], parsed['invoiceRefEvidence'], parsed['aiNumberTwice'] = b, 'Listed by Claude as the invoice number', True
        else:
            fa, fb = (fits(a), fits(b)) if fits else (None, None)
            take = fb and not fa or not (fa and not fb) and not known and parsed.get('invoiceRefNeedsCheck')
            if fa and not fb:
                parsed['aiNumberTwice'] = True                          # the supplier's own format says which
            else:
                why.append('invoice number')
                parsed['aiNumberOther'] = a if take else b
            if take:
                parsed['invoiceRef'], parsed['invoiceRefEvidence'] = b, 'Listed by Claude as the invoice number'
    # ── the date
    d = L.scan_date(fields.get('date') or '')
    have = parsed.get('invoiceDate') or ''
    if d and L.likely_date(d):
        if d == have:
            parsed.pop('invoiceDateUncertain', None)
        elif not have:
            parsed['invoiceDate'] = d
            if not any(x[0] == d for ln in str(text).splitlines() for x in L.find_dates(ln)):
                why.append('invoice date')
        else:
            why.append('invoice date')
            parsed['aiDateOther'] = d
            if parsed.get('invoiceDateUncertain'):
                parsed['aiDateOther'], parsed['invoiceDate'] = have, d
    # ── the company
    s = re.sub(r'\s+', ' ', fields.get('supplier') or '').strip()
    if s and not known and not L.buyer_line(s) and len(s) >= 4:
        mine = parsed.get('supplier') or ''
        words = [w for w in re.findall(r'[A-Za-z]{3,}', s)]
        if words and sum(w.upper() in tk for w in words) >= .6 * len(words) and _key(mine) != _key(s):
            n = L._company(s) or s
            if not mine or L.buyer_line(mine) or _key(mine) in _key(n) or not L._LEGAL.search(mine) and L._LEGAL.search(n) or _key(n) not in _key(mine) and L._LEGAL.search(n):
                parsed['supplier'], parsed['supplierEvidence'] = n[:120], 'Named by Claude as the issuer; verify'
    # ── the charges
    rows = _rows(fields, figures)
    fees = parsed.get('fees') or []
    if any(f.get('tripDetails') for f in fees):
        return why
    nets = [f.get('netRM') for f in fees]
    if fields.get('rows') and rows is None:
        why.append('amounts')                                        # an amount of the list is not on the copied page
        rows = []
    if rows:
        tot = {'net': _amount(fields.get('net')), 'tax': _amount(fields.get('tax')), 'gross': _amount(fields.get('total')), 'disc': abs(_amount(fields.get('disc')) or 0) or None, 'round': None, 'words': None, 'lines': [], 'ok': False}
        for ln in str(text or '').splitlines():
            if re.search(r'(?i)hundred|thousand|ratus|ribu', ln):
                w = L.in_words(ln)
                if w and w >= 1:
                    tot['words'] = w
        N, T, G = tot['net'], tot['tax'], tot['gross']
        seen = all(_figure_in(x, figures) for x in (N, T, G) if x is not None)
        if N is not None and G is not None:
            tot['ok'] = abs(N - (tot['disc'] or 0) + (T or 0) - G) < .06
        elif G is not None and N is None:
            tot['net'] = round(G - (T or 0) + (tot['disc'] or 0), 2)
            tot['ok'] = True
        r = L.solve(rows, tot, bool(T))
        if any(f.get('unseen') for f in rows) and not r['proved']:
            why.append('amounts')
            return why
        other = sorted(round(f['net'], 2) for f in rows if f.get('net') is not None)
        mine = sorted(round(n, 2) for n in nets if n is not None)
        proved = L.proved_total(parsed)
        if r['proved'] and seen and not proved:
            r.update(no='', date='', supplier='', titled=True, tot=tot, words=tot['words'])
            keep = {k: parsed.get(k) for k in ('invoiceRef', 'invoiceDate', 'supplier', 'invoiceRefNeedsCheck', 'invoiceDateUncertain')}
            notes = list(parsed.get('ocrWarnings') or [])
            for f in rows:
                if f.get('unseen'):
                    r['notes'] = list(r['notes']) + ['%s: the amount was read as %s and as %s; with %s the lines come to the printed total' % (
                        (f['desc'] or 'A line')[:50], format(f['unseen'], ',.2f'), format(f['net'], ',.2f'), format(f['net'], ',.2f'))]
            L.apply(parsed, r, make_fee, known, None)
            parsed.update({k: v for k, v in keep.items() if v is not None})
            parsed['ocrWarnings'] = notes + [w for w in parsed.get('ocrWarnings') or [] if w not in notes and not re.search(r'(?i)invoice (?:number|date)', w)]
        elif proved and r['proved'] and other != mine and len(other) == len(mine):
            why.append('amounts')                                    # both add up, to different lines
        elif not proved and not r['proved'] and other and other != mine:
            why.append('amounts')
        elif proved and other == mine:
            parsed['aiAmountsTwice'] = True
        # the totals of the list and of the copy
        have = parsed.get('summary') or {}
        for a_, b_ in ((have.get('grossRM'), G), (have.get('sstRM') or None, T or None)):
            if a_ is not None and b_ is not None and abs(a_ - b_) > .011 and not (tot['disc'] and abs(a_ - b_) - tot['disc'] < .011):
                why.append('total')
                break
        # 1D08: the copy gave no total (its figure did not fit the lines) and the list has one that does: discount and tax taken in
        if G is not None and have.get('grossRM') is None and mine and None not in nets:
            fits_ = abs(sum(mine) - (tot['disc'] or 0) + (T or 0) - G) < .06
            if fits_:
                parsed['summary'] = dict(have, grossRM=G, evidence=dict(have.get('evidence') or {}, grossRM='Listed by Claude; the lines come to it'))
            if not fits_ or not _figure_in(G, figures):
                why.append('total')
    return why


def head(img):
    """The head of the page read by Tesseract (page_ocr.Head), or None when Tesseract is not there."""
    try:
        import invoice_scanner
        import page_ocr
        if img is None or not invoice_scanner._tesseract_binary_ready():
            return None
        return page_ocr.Head(img)
    except Exception:  # noqa: BLE001 — a check that cannot be made proves nothing
        return None


_LOOK_ALIKE = {'I': '1', 'L': '1', '|': '1', 'O': '0', 'Q': '0', 'S': '5', 'B': '8', 'Z': '2', 'G': '6'}


def letters_kept(mine, other):
    """1D12 · Tesseract reads "S12026-73285" where Claude reads "SI2026-73285": the two differ only by a letter against the figure it looks
    like, inside the letters the number begins with — the letters are the likelier reading, nothing is left to ask."""
    a, b = _key(mine), _key(other)
    m = re.match(r'[A-Z]{2,5}(?=\d)', a)
    if not m or len(a) != len(b) or a == b:
        return False
    return all(x == y or i < m.end() and _LOOK_ALIKE.get(x) == y for i, (x, y) in enumerate(zip(a, b))) and b[0] == a[0]


def numbers(parsed, h):
    """(('same' | 'other' | '', what Tesseract reads) for the invoice number, the same for its date)."""
    out = []
    for f, v in ((h.number, parsed.get('invoiceRef')), (h.date, parsed.get('invoiceDate'))):
        try:
            out.append(f(v or ''))
        except Exception:  # noqa: BLE001
            out.append(('', ''))
    return out


def places(parsed, h):
    """1D08 · charges whose amounts changed places: the total proves the figures, not which charge each belongs to. Said only when
    Tesseract, which read the head of the page anyway, saw each amount on the other charge's line → their names."""
    import quote_text_read as QT
    fees = [f for f in parsed.get('fees') or [] if f.get('netRM') and f.get('description')]
    if len(fees) < 2 or not getattr(h, 'rows', None):
        return []
    rows = []
    for r in h.rows:
        am = {round(abs(n[0]), 2) for n in (L.num(c.t.replace('RM', '').replace('MYR', '').strip()) for c in r.cells) if n}
        name = ' '.join(c.t for c in r.cells if re.search(r'[A-Za-z]{3}', c.t))
        if name and am:
            rows.append((name, am))
    rec = {'lines': [{'type': str(f['description'])[:80], 'rate': abs(f['netRM']), 'uom': 'SHPT'} for f in fees]}
    return [x['text'] for x in QT.swapped({'rows': rows, 'maybe': {}}, rec)]


def decide(values):
    """[(who, number)] → (number two readers agree on, True) or (the first one's, False)."""
    vs = [(w, v) for w, v in values if v]
    if not vs:
        return '', False
    count = {}
    for _, v in vs:
        count[_key(v)] = count.get(_key(v), 0) + 1
    best = max(count, key=lambda k: count[k])
    if count[best] >= 2 and sum(1 for k in count if count[k] == count[best]) == 1:
        return next(v for _, v in vs if _key(v) == best), True
    return vs[0][1], len(count) == 1
