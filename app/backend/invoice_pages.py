"""BoilerMech 1D81 · the invoice in a PDF with many pages.

A supplier sends the invoice with everything behind it in one PDF: delivery orders, job reports, photos, quotations, purchase
requisitions, customs forms, or a whole month of invoices. Nobody has to say which page is the invoice: every page is looked at
quickly — its own text, or a quick reading of a small picture of it — and only the pages of the invoice are then read in full. The
rest is left alone.

  look(blob, pages)      what each page is: [{page, kind, us, total, of, ref, money, words, text}]
  choose(looks)          the pages to read, and what the others are
  find(blob)             both, for a server that reads the whole PDF in one go

kind: 'INVOICE', the title of another paper ('DELIVERY ORDER', 'QUOTATION' …), 'PICTURE' (photos, a page with no words), or ''
when the page does not say what it is. Such a page is read when it can be the next page of an invoice, never taken for one."""
import re

LOOK_DPI = 140                 # a page is looked at, not read: the title, the number, the amounts
TOP = .45                      # where a paper says what it is
MAX_PAGES = 300
MAX_READ = 50                  # invoice pages read in full in one go

# papers that come with an invoice, besides those invoice_scanner knows (quotation, delivery order, packing list, work order …)
_PAPERS = tuple((k, re.compile(r'^\W*' + p + r'\W*$', re.I)) for k, p in (
    ('BILL OF LADING', r'(?:(?:HOUSE|MASTER|OCEAN|NEGOTIABLE|NON-?\s?NEGOTIABLE|DRAFT|ORIGINAL|MULTIMODAL\s+TRANSPORT|COMBINED\s+TRANSPORT)\s+)*(?:BILL\s+OF\s+LADING|SEA\s?WAYBILL|WAYBILL|AIR\s?WAYBILL)(?:\s+(?:DRAFT|ORIGINAL|COPY|NO\b.*))?'),
    ('CONSIGNMENT NOTE', r'(?:LORRY\s+|TRANSPORT\s+)?CONSIGNMENT\s+NOTES?'),
    ('CUSTOMS FORM', r'(?:.*\b(?:JABATAN\s+KASTAM|KASTAM\s+DIRAJA|ROYAL\s+(?:MALAYSIAN\s+)?CUSTOMS)\b.*|(?:BORANG\s+)?KASTAM\s+(?:NO\.?\s*)?\d.*|DECLARATION\s+OF\s+GOODS\s+(?:IMPORTED|EXPORTED|TO\s+BE).*|CUSTOMS\s+(?:DECLARATION|FORM).*)'),
    ('CERTIFICATE', r'(?:CERTIFICATE\s+OF\s+(?:ORIGIN|INSURANCE|FUMIGATION|ANALYSIS|WEIGHT|COMPLETION|INSPECTION).*|(?:FUMIGATION|INSURANCE|PHYTOSANITARY|INSPECTION|TEST)\s+CERTIFICATE.*|MARINE\s+(?:CARGO\s+)?(?:INSURANCE\s+)?(?:POLICY|CERTIFICATE).*)'),
    ('GATE PASS', r'(?:GATE\s+PASS|EXIT\s+PASS|EQUIPMENT\s+INTERCHANGE\s+RECEIPT|CONTAINER\s+INTERCHANGE.*|E\.?I\.?R\.?)'),
    ('BOOKING', r'(?:BOOKING\s+(?:CONFIRMATION|NOTE|ACKNOWLEDG\w+).*|SHIPPING\s+(?:INSTRUCTIONS?|ADVICE|ORDER)|(?:NOTICE\s+OF\s+ARRIVAL|ARRIVAL\s+NOTICE)|CONTAINER\s+LOAD(?:ING)?\s+(?:PLAN|LIST)|CARGO\s+MANIFEST)'),
    ('WEIGHING TICKET', r'(?:WEIGH(?:ING|BRIDGE|T)\s+(?:TICKET|SLIP|NOTE)|WEIGHBRIDGE.*)'),
    ('RECEIPT', r'(?:(?:E-?|PAYMENT\s+|CASH\s+|TAX\s+)?RECEIPT|RESIT(?:\s+RASMI)?|PAYMENT\s+(?:VOUCHER|ADVICE|SLIP)|REMITTANCE\s+ADVICE|TRANSACTION\s+(?:RECEIPT|SLIP|STATUS))'),
    ('REPORT', r'(?:(?:DELIVERY|JOB|SITE|SURVEY|INSPECTION|SERVICE|DAMAGE|PHOTO)\s*(?:/\s*JOB\s*)?REPORT.*|PROOF\s+OF\s+DELIVERY.*|TIME\s?SHEET.*|TRIP\s+(?:SHEET|RECORD|LIST)S?)'),
    ('PURCHASE ORDER', r'(?:PURCHASE\s+(?:ORDER|REQUISITION|REQUEST).*|LOCAL\s+ORDER)'),
    ('GOODS RETURNED', r'GOODS?\s+(?:RETURN(?:ED)?|RECEIVED?)\s+(?:VOUCHER|NOTE)S?.*'),
    ('TERMS AND CONDITIONS', r'(?:STANDARD\s+|GENERAL\s+|TRADING\s+)*(?:TERMS\s*(?:AND|&)\s*CONDITIONS|CONDITIONS\s+OF\s+(?:CARRIAGE|CONTRACT|BUSINESS|TRADE|SALE)).*'),
))
_GOODS = re.compile(r'^\W*(?:COMMERCIAL|CUSTOMS|SHIPPING|EXPORT|PRO\s?-?\s?FORMA)\s+INVOICE\b.*$', re.I)   # of the goods, or only an offer
_HEAD = re.compile(r'^\W*(?:(?:SERVICE\s+|SALES\s+)?TAX\s+|E-?\s?|CASH\s+|ORIGINAL\s+|FREIGHT\s+|DEBIT\s+|CREDIT\s+)?(?:INVOICE|INVOIS|BILL|(?:DEBIT|CREDIT)\s+NOTE)'
                   r'\W*(?:ORIGINAL|DUPLICATE|TRIPLICATE|COPY|PAGE\s*\d.*)?\W*$', re.I)
_STAMP = re.compile(r'\bPASSED\s+FOR\s+PAYM|\bINVOICE\s+CERTIF|\bPRICE\s*/?\s*QTY\s+CHECKED', re.I)       # the chop accounts puts on the invoice itself
_MONEY = re.compile(r'(?<![\d.,])\d{1,3}(?:[, ]?\d{3})*[.,]\d{2}(?![\d.,])')
_TOTAL = re.compile(r'\b(?:GRAND\s+|NETT?\s+|INVOICE\s+)?(?:TOTAL|JUMLAH|AMOUNT\s+(?:DUE|PAYABLE))\b', re.I)
_GOES_ON = re.compile(r'\b(?:C\s?/\s?F|CARR(?:Y|IED)\s+FORWARD|CONTINUE[DS]?|TO\s+BE\s+CONTINUED|NEXT\s+PAGE)\b', re.I)
_PAGE_OF = re.compile(r'\bPAGE\s*(?:NO\.?|NUMBER)?\s*[:.]?\s*(\d{1,3})\s*(?:OF|/)\s*(\d{1,3})\b', re.I)
_REF = re.compile(r'\b(?:INVOICE|INVOIS|INV)\.?\s*(?:NO|NUMBER|#)?\.?\s*[:.#]?\s+([A-Z0-9][A-Z0-9/\-]{3,24})', re.I)
# a page with no title left (a logo, a faint scan) still says what it is by what only an invoice has
_SIGNS = tuple(re.compile(p, re.I) for p in (
    r'\b(?:SST|GST|SERVICE\s+TAX|SALES\s+TAX)\b.{0,24}\d', r'\b(?:CHEQUES?|CHQ|PAYABLE\s+TO|BANK(?:ER)?S?\s*(?:A/?C|ACCOUNT|NAME|DETAILS|:)|BENEFICIARY|SWIFT)\b',
    r'\bTERMS?\b.{0,20}\b(?:\d{1,3}\s*DAYS?|C\.?\s?O\.?\s?D|CASH)\b', r'\bE\.?\s?&\s?O\.?\s?E\b', r'\b(?:BILL|INVOICE|SOLD|CHARGE)\s+TO\b', r'\b(?:INVOICE|INV)\.?\s*(?:NO|NUMBER|DATE|#)'))


_OUR_PLACE = re.compile(r'\bLOT\s*875\b|JALAN\s+SUBANG\s*8\b|PERINDUSTRIAN\s+SUBANG|\b47620\b', re.I)
_BILLED = re.compile(r'^\W*(?:(?:BILL(?:ED)?|INVOICE[DS]?|SOLD|CHARGED?)\s+TO|BILLING\s+(?:ADDRESS|PARTY)|MESSRS\.?|CUSTOMER(?:\s+NAME)?|KEPADA|TO)\s*[:.\-]*\s*', re.I)
_COMPANY = re.compile(r'\b(?:SDN|BHD|BERHAD|LTD|LIMITED|PTE|PLT|PT|CV|GMBH|CORP(?:ORATION)?|COMPANY|ENTERPRISE|TRADING|CO\.|LLC|INC|LOGISTICS?|SHIPPING|FORWARD(?:ING|ERS?)|FREIGHT|AGENC(?:Y|IES)|TRANSPORT)\b', re.I)


def _name_like(text):
    """BOILERMECH, also as a quick reading spells it (SOILERNECH, BOLLERMECH, BO:LERMECH)."""
    import difflib
    for line in str(text or '').upper().translate(str.maketrans('01|', 'OII')).splitlines():
        t = re.sub(r'[^A-Z0-9]', '', line)
        if 'BOILERMECH' in t:
            return True
        for i in range(len(t) - 7):
            w = t[i:i + 10]
            if w[0] in 'BRS8EPDOH' and sum(c in 'BOILERMCH' for c in w) >= 7 and difflib.SequenceMatcher(None, w, 'BOILERMECH').ratio() >= .76:
                return True
    return False


def _ours(text):
    """The page names us, or our address."""
    return bool(_name_like(text) or _OUR_PLACE.search(text or ''))


def _billed(rows, us):
    """Who an invoice is made out to, when it is plainly another company ('' otherwise: not seen is not somebody else). Where we are
    named as well, only "Bill to" and the like count: "To" can be the place a lorry went to."""
    for i, l in enumerate(rows[:30]):
        cells = [c.strip() for c in re.split(r'\s{3,}|\t', l) if c.strip()]
        for k, c in enumerate(cells):
            m = _BILLED.match(c)
            if not m or us and not re.search(r'(?:BILL|INVOIC|SOLD|CHARG)', m[0], re.I):
                continue
            below = [x.strip() for x in re.split(r'\s{3,}|\t', rows[i + 1]) if x.strip()] if i + 1 < len(rows) else []
            for name in (c[m.end():], cells[k + 1] if k + 1 < len(cells) else '', below[0] if below else ''):
                if len(name.strip(' :.-')) >= 5:
                    if _COMPANY.search(name) and not _name_like(name):
                        return name.strip(' :.-')[:80]
                    break
    return ''


def kind_of(text):
    """What the page calls itself: 'INVOICE', 'GOODS INVOICE', another paper's title, or ''."""
    import invoice_scanner as s
    cells = [c.strip() for l in str(text or '').splitlines()[:45] for c in re.split(r'\s{2,}|\t|\s\|\s', l.strip()) if c.strip()]
    head = next((i for i, c in enumerate(cells) if _HEAD.match(c)), None)
    goods = next((i for i, c in enumerate(cells) if _GOODS.match(c)), None)
    paper = next(((i, k) for i, c in enumerate(cells) for k, p in _PAPERS if p.match(c)), None)
    if paper and (head is None or paper[0] < head) and (goods is None or paper[0] < goods):
        return paper[1]
    if goods is not None and (head is None or goods < head):
        return 'GOODS INVOICE'
    other = s.other_document_page(text)
    if other:
        return other
    return 'INVOICE' if head is not None or s.has_invoice_title(text) else ''


def _facts(no, text, words, whole):
    """One page from what was read of it."""
    rows = [l.strip() for l in str(text or '').splitlines() if l.strip()]
    money = sum(len(_MONEY.findall(l)) for l in rows)
    total = any(_TOTAL.search(l) and _MONEY.search(l) and not _GOES_ON.search(l) for l in rows) and not any(_GOES_ON.search(l) for l in rows[-12:])
    of = next(((int(m[1]), int(m[2])) for l in rows for m in [_PAGE_OF.search(l)] if m and 1 <= int(m[1]) <= int(m[2])), None)
    ref = next((m[1].upper() for l in rows[:45] for m in [_REF.search(l)] if m and re.search(r'\d', m[1])), '')
    kind = kind_of(text)
    if kind == 'INVOICE' and whole and not money and not any(_HEAD.match(c.strip()) for l in rows[:45] for c in re.split(r'\s{3,}|\t', l)):
        kind = ''                                                   # a delivery order that names the invoice number, and not one amount
    if _STAMP.search(text or '') and kind != 'INVOICE' or not kind and whole and sum(bool(p.search(text or '')) for p in _SIGNS) >= 3 and money:
        kind = 'INVOICE'
    us = _ours(text)
    return {'page': no, 'kind': kind, 'us': us, 'to': '' if _STAMP.search(text or '') else _billed(rows, us), 'total': total, 'of': of, 'ref': ref, 'money': money, 'words': words, 'text': text}


def _read(img, psm=6):
    """(the rows of a picture, its columns three spaces apart; how many real words)."""
    import pytesseract
    import page_cells
    d = pytesseract.image_to_data(img, lang='eng', config='--psm %d' % psm, output_type=pytesseract.Output.DICT, timeout=25)
    words = sum(1 for t, c in zip(d['text'], d['conf']) if float(c) >= 55 and re.fullmatch(r"[A-Za-z][A-Za-z&'/.,:()-]{2,}|\d[\d,./-]{3,}", str(t).strip()))
    return '\n'.join(r.wide for r in page_cells.from_ocr(d)), words


def _picture(page):
    """A small grey picture of the page (fitz page → Pillow)."""
    import pymupdf as fitz
    from PIL import Image
    r = page.rect
    dpi = min(LOOK_DPI, 2200 * 72 / max(1.0, r.width, r.height))
    p = page.get_pixmap(dpi=max(40, int(dpi)), colorspace=fitz.csGRAY, alpha=False)
    im = Image.frombytes('L', (p.width, p.height), p.samples)
    # the grain of the paper made white: an empty half page of it kept Tesseract busy for five seconds
    h = im.histogram()
    low = max(90, max(range(128, 256), key=lambda v: h[v]) - 38)
    return im.point([min(255, v * 255 // low) if v < low else 255 for v in range(256)])


def glance(img, no):
    """What a scanned page is, from a small picture of it: the top first, the rest only when the top does not tell."""
    def top(im):
        return im.crop((0, 0, im.width, int(im.height * TOP)))
    try:
        text, words = _read(top(img))
        if words < 12:
            # sideways, upside down, or a photo
            try:
                import page_image
                turns = (270, 90) if page_image.lying(img) else (180,)
            except Exception:  # noqa: BLE001
                turns = (180,)
            tries = []
            for a in turns:
                im = img.rotate(-a, expand=True)
                t, w = _read(top(im))
                tries.append((w, t, im))
                if w >= 25:
                    break
            best = max(tries, key=lambda x: x[0])
            if best[0] >= 12 and best[0] > 1.5 * words:
                words, text, img = best
        f = _facts(no, text, words, False)
        if f['kind'] and f['kind'] != 'INVOICE':
            return f
        # an invoice: does its total stand on this page? a page that does not say what it is: is there an invoice further down?
        rest, more = _read(img.crop((0, int(img.height * TOP), img.width, img.height)))
        f = _facts(no, text + '\n' + rest, words + more, True)
        if words + more < 15 and not f['kind']:
            f['kind'] = 'PICTURE'
        return f
    except Exception as exc:  # noqa: BLE001 — a page that could not be looked at is read like before
        return {'page': no, 'kind': '', 'us': False, 'to': '', 'total': False, 'of': None, 'ref': '', 'money': 2, 'words': 0, 'text': '', 'error': type(exc).__name__}


def _own_text(page, no):
    """The facts of a page with text of its own, else None."""
    text = page.get_text('text', sort=True)
    if len(text.strip()) < 50:
        return None
    try:
        import page_cells
        if not page_cells.genuine(page, text):
            return None
    except Exception:  # noqa: BLE001
        pass
    return _facts(no, text, len(re.findall(r'[A-Za-z]{3,}', text)), True)


def _workers():
    import os
    try:
        from v46_batch_ocr import _cpu_quota
        q = _cpu_quota()
    except Exception:  # noqa: BLE001
        q = None
    n = os.cpu_count() or 2
    return max(1, min(6, int(min(n, q) if q else n - 1 if n > 2 else n)))


def look(blob, pages=None, tell=None):
    """What the pages (0-based; all of them) are. The PDF library is used by one page at a time, the quick readings run side by side."""
    import pymupdf as fitz
    import invoice_scanner as s
    import pdf_turn
    from concurrent.futures import ThreadPoolExecutor
    out = {}
    with fitz.open(stream=blob, filetype='pdf') as pdf:
        todo = list(range(len(pdf))) if pages is None else [p for p in pages if 0 <= p < len(pdf)]
        scans = []
        for i in todo:
            f = _own_text(pdf[i], i + 1)
            if f:
                out[i] = f
            else:
                scans.append(i)
        if scans and not s._tesseract_binary_ready():
            for i in scans:
                out[i] = {'page': i + 1, 'kind': '', 'us': False, 'to': '', 'total': False, 'of': None, 'ref': '', 'money': 2, 'words': 0, 'text': '', 'error': 'no OCR'}
            scans = []
        done = len(out)
        if tell:
            tell(done, len(todo))
        size = max(4, 2 * _workers())
        if scans:
            with ThreadPoolExecutor(max_workers=_workers()) as pool:
                for at in range(0, len(scans), size):
                    group = scans[at:at + size]
                    pics = [(i, _picture(pdf[i])) for i in group]
                    with pdf_turn.away():                                   # Tesseract is a program of its own: others may read their PDF meanwhile
                        for (i, _), f in zip(pics, pool.map(lambda x: glance(x[1], x[0] + 1), pics)):
                            out[i] = f
                    done += len(group)
                    if tell:
                        tell(done, len(todo))
    return [out[i] for i in todo]


def _alike(f, words):
    mine = set(re.findall(r'[A-Z]{4,}', f['text'].upper()))
    return len(mine & words) >= .45 * max(1, min(len(mine), len(words)))


def choose(looks):
    """{'read': pages to read in full, 'papers': {page: what it is}, 'alone': the PDF has no invoice, this is what it has}."""
    F = sorted(looks, key=lambda f: f['page'])
    inv = [f for f in F if f['kind'] == 'INVOICE']
    if not inv:
        inv = [f for f in F if f['kind'] == 'GOODS INVOICE']
    # an invoice made out to somebody else (the shipping line's to the forwarder, ours to a customer) is only a paper behind it; so is one
    # that names us nowhere, while others do, unless it looks like one of those (the same supplier, our name not readable)
    seen = [set(re.findall(r'[A-Z]{4,}', f['text'].upper())) for f in inv if f['us']]
    mine = [f for f in inv if not f.get('to') and (f['us'] or not seen or f['words'] < 25 or any(_alike(f, g) for g in seen))]
    others = [f['page'] for f in inv if f not in mine] if mine else []
    inv = mine or inv
    first = {f['page'] for f in inv}
    take, on = [], None
    for i, f in enumerate(F):
        if f['page'] in first:
            # "page 2 of 2" with its page 1 not recognised just before it
            if f['of'] and f['of'][0] > 1 and i and F[i - 1]['page'] not in take and F[i - 1]['kind'] == '' and F[i - 1]['page'] == f['page'] - 1:
                take.append(F[i - 1]['page'])
            take.append(f['page'])
            on = f
        elif on is not None and f['kind'] == '' and f['page'] == on['page'] + 1:
            # the page after an invoice page that does not say what it is: its next page, when the total has not come yet, or when it has amounts too
            more = on['of'] and on['of'][0] < on['of'][1]
            if more or not on['total'] or f['money'] >= 2 or (on['ref'] and len(on['ref']) >= 5 and on['ref'] in f['text'].upper()):
                take.append(f['page'])
                on = dict(f, total=f['total'] or on['total'] and not more, of=f['of'] or (more and (on['of'][0] + 1, on['of'][1])) or None, ref=f['ref'] or on['ref'])
            else:
                on = None
        else:
            on = None
    papers = {f['page']: f['kind'] for f in F if f['kind'] and f['page'] not in take}
    if not take:
        # no page says it is an invoice: those with amounts that do not say they are something else, as before
        take = [f['page'] for f in F if f['kind'] == '' and f['money']]
    return {'read': sorted(set(take))[:MAX_READ], 'papers': papers, 'left': max(0, len(set(take)) - MAX_READ), 'others': others}


def find(blob, tell=None):
    L = look(blob, tell=tell)
    return dict(choose(L), looks=L)


def spec(pages):
    """[1, 7, 8, 9] → '1,7-9'."""
    out, pages = [], sorted(set(pages))
    for p in pages:
        if out and out[-1][1] == p - 1:
            out[-1][1] = p
        else:
            out.append([p, p])
    return ','.join(str(a) if a == b else '%d-%d' % (a, b) for a, b in out)


# ── after the pages of the invoices are read ─────────────────────────────────────────────────────────────────────────
def attached(invoices):
    """An invoice of somebody else whose total is a charge of the invoice before it is only the paper behind that charge (the
    port's or the shipping line's own invoice, passed on by the forwarder). → (the invoices to check, those)."""
    def name(d):
        return re.sub(r'[^A-Z0-9]|SDN|BHD', '', str(d.get('supplierShort') or d.get('supplier') or '').upper())

    def sums(d):
        s = d.get('summary') or {}
        v = {round(float(s[k]), 2) for k in ('netRM', 'grossRM') if isinstance(s.get(k), (int, float)) and s[k] > 0}
        return v or {round(sum(float(f.get('netRM') or 0) for f in d.get('fees') or []), 2)} - {0.0}
    keep, papers = [], []
    for d in invoices:
        main = next((m for m in keep if name(m) and name(d) and name(m) != name(d) and len(m.get('fees') or []) > 1 and
                     min(d.get('pages') or [0]) > min(m.get('pages') or [0]) and
                     any(f.get('netRM') is not None and round(float(f['netRM']), 2) in sums(d) for f in m['fees'])), None)
        (papers if main else keep).append(d)
    return (keep, papers) if keep else (invoices, [])


_ORDERS = ('DELIVERY ORDER', 'DELIVERY NOTE', 'GOODS RETURNED', 'RETURN NOTE')
_TRIP = re.compile(r'\bfrom\b.{2,60}\bto\b|\u2192|\btrips?\b|\btransport|\bhaulage\b|\blorr(?:y|ies)\b|\btruck', re.I)
_DO_REF = re.compile(r'\bD\s?/?\s?O\b\W*(?:N[O0]\W*)?((?:[A-Z]{1,4}\s?-?)?\d[\w/-]{2,})', re.I)


def _trip(f):
    """A lorry trip: it says so, or it only says from where to where ("Subang to Ipoh")."""
    d = str(f.get('description') or '')
    return bool(_TRIP.search('%s %s' % (d, f.get('rawText') or ''))) or bool(re.match(r"\W*[A-Za-z][\w .,()'/-]{1,40}?\s+to\s+[A-Za-z]", d)) and not re.search(r'freight|charge|fee\b|handling|ocean|\bsea\b|\bair\b|clearance|document|insur', d, re.I)


def _same(v):
    return re.sub(r'[^A-Z0-9]', '', str(v or '').upper()).replace('O', '0')


def order_numbers(fee):
    """The delivery order numbers a trip prints: "A 16071, DO2611/024" → {'A16071', 'D02611024'}."""
    refs = [x for x in re.split(r'[,&;]|\s{2,}|\band\b', str(fee.get('deliveryOrderRefs') or '')) if re.search(r'\d{3}', x)]
    if not refs:
        refs = [m for m in _DO_REF.findall(str(fee.get('rawText') or ''))]
    return {_same(x) for x in refs if len(re.sub(r'\D', '', x)) >= 3}


def match_orders(invoices, looks, count, others=()):
    """The page of the delivery order of each trip, when its number stands on a page of the same PDF (fee['doPage']). The papers
    behind its own invoice come first; a long number may also stand further back (all the invoices first, all the orders behind them)."""
    papers = [(f['page'], _same(f['text'])) for f in looks if f['kind'] in ('DELIVERY ORDER', 'DELIVERY NOTE', 'DELIVERY LIST', 'GOODS RETURNED', 'RETURN NOTE', '') and f['text']]
    own = {int(p) for d in invoices for p in d.get('pages') or []} | {int(p) for p in others}
    papers = [(p, t) for p, t in papers if p not in own]
    for d, pages in zip(invoices, sections(invoices, count, others)):
        near = [x for x in papers if x[0] in pages or len(invoices) < 2]
        for f in d.get('fees') or []:
            for no in order_numbers(f):
                short = len(re.sub(r'\D', '', no)) < 5                         # "DO 7001": only after the word, a phone number has such digits too
                pat = re.compile((r'(?:N0|D0|0RDER|REF)' if short else r'(?:(?<!\d)|(?<=[DN]0))') + re.escape(re.sub(r'^D0(?=\d)', '', no) if short else no) + r'(?!\d)')
                hits = [p for p, t in near if pat.search(t)] or ([] if short else [p for p, t in papers if pat.search(t)])
                if hits:
                    f['doPage'] = hits[0]
                    break
        # one trip is left and one delivery order behind the invoice: that is the one, although its number was not read on both
        rest = [f for f in d.get('fees') or [] if not f.get('doPage') and _trip(f)]
        had = {f.get('doPage') for x in invoices for f in x.get('fees') or []}
        free = [f['page'] for f in looks if f['kind'] in _ORDERS and f['page'] in pages and f['page'] not in had | own]
        if len(rest) == 1 and len(free) == 1:
            rest[0]['doPage'] = free[0]


def sections(invoices, count, others=()):
    """The pages each invoice keeps as its own PDF: its own pages first, the delivery orders of its trips, then the papers behind it,
    up to the next invoice (one made out to somebody else ends it, too)."""
    own = [sorted({int(p) for p in d.get('pages') or [] if 1 <= int(p) <= count}) for d in invoices]
    orders = [sorted({int(f['doPage']) for f in d.get('fees') or [] if f.get('doPage')}) for d in invoices]
    starts = sorted([p[0] for p in own if p] + [int(p) for p in others])
    taken = {p for o in own + orders for p in o} | {int(p) for p in others}
    out = []
    for o, do in zip(own, orders):
        if not o:
            out.append([])
            continue
        end = next((s for s in starts if s > o[0]), count + 1)
        out.append(o + [p for p in do if p not in o] + [p for p in range(o[0], end) if p not in taken])
    return out


def cut(blob, pages, most=20 * 1024 * 1024):
    """Those pages (1-based) as a PDF of their own; pages at its end are left out when it gets too big to keep."""
    import pymupdf as fitz
    pages = list(pages)
    while True:
        with fitz.open(stream=blob, filetype='pdf') as src, fitz.open() as out:
            for p in pages:
                out.insert_pdf(src, from_page=p - 1, to_page=p - 1, annots=True, links=False)
            data = out.tobytes(garbage=3, deflate=True)
        if len(data) <= most or len(pages) == 1:
            return data, pages
        pages = pages[:max(1, int(len(pages) * most / len(data)))]


def _renumber(d, at):
    """The pages of an invoice as they are in its own PDF; at: {page of the upload: page there}."""
    new = lambda p: at.get(int(p), 1) if str(p or '').isdigit() else p
    words = lambda t: re.sub(r'\b([Pp]ages?\s+)(\d+(?:\s*(?:,|-|–|and)\s*\d+)*)', lambda m: m[1] + re.sub(r'\d+', lambda n: str(at.get(int(n[0]), int(n[0]))), m[2]), t) if isinstance(t, str) else t
    d['pages'] = sorted({new(p) for p in d.get('pages') or []})
    for k in ('joinedPages', 'aiCrossChecked'):
        if isinstance(d.get(k), list):
            d[k] = [new(p) for p in d[k]]
    for k in ('warnings', 'ocrWarnings'):
        if isinstance(d.get(k), list):
            d[k] = [words(t) for t in d[k]]
    for f in d.get('fees') or []:
        for k in ('page', 'pageNumber'):
            if f.get(k):
                f[k] = new(f[k])
        if f.get('doPage') and not at.get(int(f['doPage'])):        # its delivery order is not in this PDF any more (cut for its size)
            f.pop('doPage')
        elif f.get('doPage'):
            f['doPage'] = at[int(f['doPage'])]


def finish(res, looks, blob, name, stage):
    """The result of reading the chosen pages made ready for the person: the papers left alone, each invoice with a PDF of its
    own when there are several (or the file is too big to keep). stage(name, blob) keeps a PDF and gives its token. looks is None
    when the person gave the pages."""
    import pymupdf as fitz
    import invoice_pdf_library as lib
    with fitz.open(stream=blob, filetype='pdf') as pdf:
        count = len(pdf)
    if looks:
        papers = []
        if res.get('invoices'):
            res['invoices'], papers = attached(res['invoices'])
        got = choose(looks)
        res['found'] = {'of': count, 'pages': sorted({p for d in res.get('invoices') or [] for p in d.get('pages') or []}), 'papers': {str(p): k for p, k in got['papers'].items() if k != 'INVOICE'},
                        'others': sorted(set(got['others']) | {min(d.get('pages') or [0]) for d in papers}), 'left': got['left']}
    inv = res.get('invoices') or []
    if looks and inv:
        match_orders(inv, looks, count, res['found']['others'])
    if not name:
        return res
    if len(inv) < 2 and len(blob) <= lib.MAX_FILE_BYTES * .8:
        res['pdfScanToken'] = stage(name, blob)
        res['sourceFile'] = name
        return res
    base = re.sub(r'\.pdf$', '', name, flags=re.I)[:200]
    for d, pages in zip(inv, sections(inv, count, (res.get('found') or {}).get('others') or [])):
        if not pages:
            continue
        data, pages = cut(blob, pages)
        d['sourceFile'] = '%s p%s.pdf' % (base, spec(pages).replace(',', ' '))[:230] if len(pages) < count else name
        d['pdfScanToken'] = stage(d['sourceFile'], data)
        d['sourcePages'] = pages
        _renumber(d, {p: i + 1 for i, p in enumerate(pages)})
    res['sourceFile'] = name
    if len(inv) == 1:
        res['pdfScanToken'], res['sourceFile'] = inv[0].get('pdfScanToken'), inv[0].get('sourceFile')
    return res


def papers_say(res, looks):
    """What the delivery orders and checklists say is kept for the trips that print no project (load2go_rows.link_projects)."""
    read = {int(p) for p in res.get('pagesScanned') or []}
    texts, other = res.setdefault('_pageTexts', {}), res.setdefault('otherPages', [])
    have = {int(o['page']) for o in other}
    for f in looks:
        if f['page'] in read or f['page'] in have or f['kind'] in ('', 'INVOICE'):
            continue
        other.append({'page': f['page'], 'kind': f['kind']})
        if f['kind'] in ('DELIVERY ORDER', 'DELIVERY NOTE', 'DELIVERY LIST', 'LORRY CHECKLIST'):
            texts[str(f['page'])] = f['text']
    other.sort(key=lambda o: o['page'])


def scan(blob, page_spec='', ocr=True):
    """(the scan, what the pages are or None): an upload of several pages is looked through first, unless the pages were given."""
    import pymupdf as fitz
    import invoice_scanner as s
    try:
        import scan_progress as sp
        tell = lambda d, n: sp.tell('looking', d, n)
    except ImportError:
        tell = None
    with fitz.open(stream=blob, filetype='pdf') as pdf:
        count = len(pdf)
    if str(page_spec or '').strip() or count < 2 or not ocr:
        return s.scan_pdf(blob, page_spec, ocr), None
    if count > MAX_PAGES:
        raise ValueError('This PDF has %d pages. %d pages are the most in one go: split it.' % (count, MAX_PAGES))
    got = find(blob, tell)
    if not got['read']:
        return nothing(got['looks']), got['looks']
    res = s.scan_pdf(blob, spec(got['read']), ocr)
    papers_say(res, got['looks'])
    return res, got['looks']


def nothing(looks):
    """No page of the PDF is an invoice."""
    return {'scanAudit': {'selectedPages': 0, 'successfulPages': 0, 'failedPages': 0, 'feeCandidates': 0, 'unverifiedAmounts': 0, 'requiresHumanReview': True},
            'pageCount': len(looks), 'pagesScanned': [], 'otherPages': [], 'invoices': [], 'pageErrors': [], 'notice': 'No invoice was found in this PDF.'}
