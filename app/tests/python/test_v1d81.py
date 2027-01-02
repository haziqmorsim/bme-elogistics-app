"""1D81: the invoice in a PDF with many pages is found by itself, the other papers are left alone, each invoice keeps its own pages,
the delivery order of a trip is found behind it, and a part of the quantity at the quoted rate is explained by the system.
Synthetic data only."""
import io
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'backend')]
import pymupdf                                         # noqa: E402
import invoice_pages as ip                             # noqa: E402

ok = bad = 0


def check(name, good, info=''):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '<-', str(info)[:700])


# ── papers as they come behind an invoice ─────────────────────────────────────────────────────────────
def pdf(*pages):
    d = pymupdf.open()
    for rows in pages:
        p = d.new_page(width=595, height=842)
        y = 60
        for r in rows:
            for x, t in zip((50, 150, 250, 330, 470), r if isinstance(r, tuple) else (r,)):
                if t:
                    p.insert_text((x, y), t, fontsize=10)
            y += 18
    return d.tobytes()


def invoice(no, fees, to='Boilermech Sdn Bhd', by='ZETA TRANSPORT EXAMPLE SDN BHD', page='', total=True):
    s = sum(f[-1] for f in fees)
    return [by, '18, Jalan Contoh 12, 41000 Klang, Selangor', 'TAX INVOICE', *([page] if page else []), ('Invoice No', ': ' + no), ('Date', ': 15/01/2027'), ('Bill To', ': ' + to), ('Terms', ': 30 days'),
            ('No', 'Date', 'DO No', 'Description', 'Amount (RM)'),
            *[(str(i + 1), '05/01/2027', f[0], f[1], '%s' % format(f[2], ',.2f')) for i, f in enumerate(fees)],
            *([('', '', '', 'Total (RM)', format(s, ',.2f'))] if total else [])]


def order(no, way):
    return ['ZETA TRANSPORT EXAMPLE SDN BHD', 'DELIVERY ORDER', 'DO No: %s    Date 05/01/2027    Lorry VAA 1001' % no, 'Deliver to: Example Mill', way, 'Received in good order by: ____________']


QUOTE = ['ZETA TRANSPORT EXAMPLE SDN BHD', 'QUOTATION', 'To: Boilermech Sdn Bhd', 'We are pleased to quote as follows', ('1', 'Subang to Penang', '40ft trailer', 'per trip', '2,050.00')]
PO = ['BOILERMECH SDN BHD', 'PURCHASE ORDER', 'To: Zeta Transport Example Sdn Bhd', ('1', 'Transport to Penang', '', '', '2,050.00')]
REPORT = ['ZETA TRANSPORT EXAMPLE SDN BHD', 'DELIVERY JOB REPORT', 'Loading origin: Subang', 'Destination: Penang', 'Driver: Example']
GOODS = ['BOILERMECH SDN BHD', 'COMMERCIAL INVOICE', 'Invoice No: BME-CI-0099', ('1', 'Boiler parts', '12 PKG', '', '48,000.00'), ('', '', '', 'Total', '48,000.00')]
BL = ['EXAMPLE LINE', 'BILL OF LADING', 'Shipper: Boilermech Sdn Bhd', 'Port of loading: Port Klang', 'Port of discharge: Jakarta']
A = [('DO 88101', 'Subang to Penang', 2050.0), ('DO 88102', 'Subang to Kuantan', 1130.0)]
B = [('DO 88103', 'Subang to Ipoh', 1100.0)]
C = [('DO 88104', 'Subang to Melaka', 700.0), ('DO 88105', 'Subang to Melaka', 700.0)]


def sees(*pages):
    L = ip.look(pdf(*pages))
    return ip.choose(L), L


got, L = sees(PO, QUOTE, REPORT, invoice('ZTE-3301', A), order('88101', 'Subang to Penang'), order('88102', 'Subang to Kuantan'), GOODS, BL)
check('the invoice stands on page 4 of 8: only that page is read', got['read'] == [4], [(f['page'], f['kind']) for f in L])
check('… and every other page is known for what it is', got['papers'] == {1: 'PURCHASE ORDER', 2: 'QUOTATION', 3: 'JOB REPORT', 5: 'DELIVERY ORDER', 6: 'DELIVERY ORDER', 7: 'GOODS INVOICE', 8: 'BILL OF LADING'}, got['papers'])
got, L = sees(invoice('ZTE-3302', A, page='Page 1 of 2', total=False), [('3', '06/01/2027', 'DO 88109', 'Subang to Ipoh', '1,100.00'), ('', '', '', 'Total (RM)', '4,280.00'), 'E. & O. E.', 'Page 2 of 2'], order('88101', 'Subang to Penang'))
check('an invoice of two pages keeps its second page, which has no title', got['read'] == [1, 2], [(f['page'], f['kind'], f['of'], f['total']) for f in L])
got, L = sees(invoice('ZTE-3303', A), order('88101', 'Subang to Penang'), invoice('ZTE-3399', B, to='Example Glove Sdn Bhd'), invoice('ZTE-3304', C))
check('an invoice made out to another company is left out, and said', got['read'] == [1, 4] and got['others'] == [3], (got, [(f['page'], f['to']) for f in L]))
got, L = sees(PO, QUOTE, order('88101', 'Subang to Penang'))
none = ip.nothing(L)
check('no invoice in it: nothing is read, nothing is made up', not [p for p in got['read'] if L[p - 1]['kind'] == 'INVOICE'] and none['invoices'] == [] and none['pagesScanned'] == [] and none['pageCount'] == 3, got)
check('the name of our company, also read badly', all(ip._name_like(x) for x in ('BOILERMECH SDN BHD', 'B0ILERMECH', 'Bill to: SOILERNECH SDN', 'BOLLERMECH')) and not any(ip._name_like(x) for x in ('BEACH MECHANIC', 'BOILER PARTS', 'EXAMPLE MILL')))
check('titles', [ip.kind_of(x) for x in ('TAX INVOICE', 'DELIVERY ORDER\nInvoice No: INV-1', 'COMMERCIAL INVOICE', 'PROFORMA INVOICE', 'GOODS RETURNED VOUCHER', 'WEIGHBRIDGE TICKET', 'GATE PASS')] ==
      ['INVOICE', 'DELIVERY ORDER', 'GOODS INVOICE', 'GOODS INVOICE', 'GOODS RETURNED', 'WEIGHING TICKET', 'GATE PASS'], [ip.kind_of(x) for x in ('TAX INVOICE', 'DELIVERY ORDER\nInvoice No: INV-1', 'COMMERCIAL INVOICE', 'PROFORMA INVOICE', 'GOODS RETURNED VOUCHER', 'WEIGHBRIDGE TICKET', 'GATE PASS')])
check('page numbers in a few words', ip.spec([1, 7, 8, 9]) == '1,7-9' and ip.spec([4]) == '4')

# a scan: no words in the file, the pages are pictures
if shutil.which('tesseract'):
    src = pymupdf.open(stream=pdf(PO, QUOTE, invoice('ZTE-3305', A), order('88101', 'Subang to Penang')), filetype='pdf')
    scan = pymupdf.open()
    for i, p in enumerate(src):
        pic = p.get_pixmap(dpi=150).tobytes('jpg')
        q = scan.new_page(width=595, height=842)
        q.insert_image(q.rect, stream=pic, rotate=90 if i == 2 else 0)          # the invoice lies on its side
    got = ip.find(scan.tobytes())
    check('a scanned PDF, the invoice lying on its side: found, too', got['read'] == [3] and got['papers'].get(4) == 'DELIVERY ORDER', {k: v for k, v in got.items() if k != 'looks'})

# ── each invoice keeps its own pages and its own delivery orders ──────────────────────────────────────────
blob = pdf(invoice('ZTE-3311', A), invoice('ZTE-3312', B), invoice('ZTE-3399', [('DO 88190', 'Kulim to Ipoh', 900.0)], to='Example Glove Sdn Bhd'), invoice('ZTE-3313', C),
           order('88102', 'Subang to Kuantan'), order('88104', 'Subang to Melaka'), order('88103', 'Subang to Ipoh'), order('88101', 'Subang to Penang'), order('88105', 'Subang to Melaka'))
looks = ip.look(blob)
inv = lambda no, page, fees: {'invoiceRef': no, 'pages': [page], 'fees': [{'description': f[1], 'netRM': f[2], 'rawText': '1 05/01/2027 %s VAA 1001 %s' % f[:2], 'page': page} for f in fees], 'warnings': ['Check page %d' % page]}
kept = {}


def stage(name, data):
    kept[name] = pymupdf.open(stream=data, filetype='pdf')
    return 'token%d' % len(kept)


res = ip.finish({'invoices': [inv('ZTE-3311', 1, A), inv('ZTE-3312', 2, B), inv('ZTE-3313', 4, C)], 'pagesScanned': [1, 2, 4]}, looks, blob, 'january.pdf', stage)
a, b, c = res['invoices']
check('all the invoices first, all the delivery orders behind them: each invoice gets its own', (a['sourcePages'], b['sourcePages'], c['sourcePages']) == ([1, 5, 8], [2, 7], [4, 6, 9]), [d.get('sourcePages') for d in res['invoices']])
check('… in a PDF of its own, named after its pages, without the invoice of the other company', list(kept) == ['january p1 5 8.pdf', 'january p2 7.pdf', 'january p4 6 9.pdf'] and [len(k) for k in kept.values()] == [3, 2, 3] and a['pdfScanToken'] == 'token1', list(kept))
check('… and the page of each trip\'s delivery order is its page there', [f['doPage'] for f in a['fees']] == [3, 2] and [f['doPage'] for f in c['fees']] == [2, 3] and '88101' in kept['january p1 5 8.pdf'][2].get_text(), [f.get('doPage') for f in a['fees'] + c['fees']])
check('… pages are counted in the new PDF, also in the remarks', a['pages'] == [1] and c['pages'] == [1] and c['warnings'] == ['Check page 1'] and c['fees'][0]['page'] == 1, c)
check('what was found is said', res['found'] == {'of': 9, 'pages': [1, 2, 4], 'papers': {str(p): 'DELIVERY ORDER' for p in range(5, 10)}, 'others': [3], 'left': 0}, res['found'])

one = pdf(invoice('ZTE-3314', A), order('88101', 'Subang to Penang'), order('88102', 'Subang to Kuantan'), QUOTE)
kept.clear()
res = ip.finish({'invoices': [inv('ZTE-3314', 1, A)], 'pagesScanned': [1]}, ip.look(one), one, 'one.pdf', stage)
check('one invoice: the whole PDF stays with it', list(kept) == ['one.pdf'] and res['sourceFile'] == 'one.pdf' and res['pdfScanToken'] == 'token1' and 'sourcePages' not in res['invoices'][0] and [f['doPage'] for f in res['invoices'][0]['fees']] == [2, 3], (list(kept), res['invoices'][0]['fees']))


def orders(fees, *papers):
    d = inv('ZTE-1', 1, fees)
    p = pdf(invoice('ZTE-1', fees), *papers)
    ip.match_orders([d], ip.look(p), 1 + len(papers))
    return [f.get('doPage') for f in d['fees']]


check('one trip and one delivery order behind it: that is the one, also when its number is not the same', orders([('', 'From Subang to Kulim', 1550.0)], order('99999', 'Kulim')) == [2])
check('… two of them and no number: nobody knows which, none is taken', orders([('', 'From Subang to Kulim', 1550.0)], order('99998', 'Kulim'), order('99999', 'Kulim')) == [None])
check('… the sea freight has no delivery order', orders([('', 'Ocean freight 40HC', 2450.0)], order('99999', 'Port Klang')) == [None])
two = [('DO 7001', 'Subang to Penang', 2050.0), ('DO 7002', 'Subang to Ipoh', 1450.0)]
phone = ['ZETA TRANSPORT EXAMPLE SDN BHD', 'Tel 03-7001 2345', *order('90017', 'Subang to Kulim')[1:]]
check('a short number counts only behind the word', orders(two, phone, order('7001', 'Subang to Penang'), phone) == [3, None], orders(two, phone, order('7001', 'Subang to Penang'), phone))
check('… and what is left over goes together when there is one of each', orders(two, phone, order('7001', 'Subang to Penang'), REPORT) == [3, 2], orders(two, phone, order('7001', 'Subang to Penang'), REPORT))
check('the numbers a trip prints', ip.order_numbers({'deliveryOrderRefs': 'A 16071, DO2611/024'}) == {'A16071', 'D02611024'} and ip.order_numbers({'rawText': 'THC 800.00'}) == set())
huge = ip.cut(blob, [1, 5, 8], most=len(ip.cut(blob, [1])[0]) + 10)
check('too big to keep: the papers at the end are left out, the invoice never', huge[1][0] == 1 and len(huge[1]) < 3, huge[1])
d = {'pages': [1], 'fees': [{'page': 1, 'doPage': 8}]}; ip._renumber(d, {1: 1, 5: 2})
check('… and a delivery order that is not in it any more is not looked for on page 1', 'doPage' not in d['fees'][0], d)

# ── a part of the quantity at the quoted rate ─────────────────────────────────────────────────────────
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
import invoice_verification as iv                       # noqa: E402
line = lambda q, net, row='q1', **k: dict({'id': '%s-%s' % (row, net), 'quantity': q, 'uom': 'TRIP', 'netRM': net, 'quoteRowId': row, 'description': 'Subang to Melaka'}, **k)
Q = {'id': 'q1', 'qty': 2, 'uom': 'TRIP', 'total': 1400, 'unitRateRM': 700, 'description': 'Transportation 3T lorry'}
one = line(1, 700)
check('one trip of two at the quoted rate: the system says what happened', iv.part_says(one, Q, {}, [one]) == '1 of 2 TRIP on this invoice, at the quoted rate. The rest comes on another invoice.', iv.part_says(one, Q, {}, [one]))
two = [line(1, 700, id='a'), line(1, 700, id='b')]
check('two trips on two rows are the whole of it', iv.part_says(two[0], Q, {}, two) == '1 of 2 TRIP, at the quoted rate. The 2 rows together are what was quoted.', iv.part_says(two[0], Q, {}, two))
before = lambda b, **k: {'q1': dict({'before': b, 'rows': [{'invoiceRef': 'INV-1'}]}, **k)}
check('the rest was on another invoice', iv.part_says(one, Q, before(700), [one]) == '1 of 2 TRIP on this invoice, the rest was on INV-1. Together they are what was quoted.', iv.part_says(one, Q, before(700), [one]))
check('another rate, charged twice, or more than quoted: a person has to say why', iv.part_says(line(1, 750), Q, {}, []) == '' and iv.part_says(one, Q, before(1400, over=True), [one]) == '' and iv.part_says(one, Q, before(900), [one]) == '' and iv.part_says(one, None, {}, [one]) == '')
rec = {'lines': [dict(one, status='Pending', reason='', flags=[]), dict(line(1, 950, 'q2'), status='Pending', reason='Two drops, agreed by phone', flags=[])]}


class Conn:                                            # no other invoice of this job
    def execute(self, *a):
        return self

    def fetchall(self):
        return []

    def fetchone(self):
        return None


iv.write_parts(Conn(), rec, [Q])
check('… it is written by itself, marked as the system\'s own words; what a person wrote stays', rec['lines'][0].get('reasonAuto') is True and rec['lines'][0]['reason'].startswith('1 of 2 TRIP') and rec['lines'][1]['reason'] == 'Two drops, agreed by phone' and not rec['lines'][1].get('reasonAuto'), rec['lines'])
rec['lines'][0]['quoteRowId'] = None
iv.write_parts(Conn(), rec, [Q])
check('… and goes when the fee is matched with something else', not rec['lines'][0].get('reasonAuto') and rec['lines'][0]['reason'] == '', rec['lines'][0])

# ── the trip, its rate and its paper ──────────────────────────────────────────────────────────────────
src = (ROOT / 'backend' / 'invoice_verification.py').read_text(encoding='utf-8')
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('the delivery order found behind the invoice is attached when the check is made, and is not called checked', 'attach_orders(' in src and "'evidenceVerified':False" in src and "x['evidenceVerified']=True" not in src[src.index('def attach_orders('):src.index('def attach_orders(') + 1600])
check('a trip whose paper is missing is not finished because the system wrote its sentence', "not (x.get('reasonAuto')" in src or "reasonAuto') and 'SERVICE_EVIDENCE_REQUIRED'" in src, '')
check('a paper of a fee is shown in the page, with its name', "shown=mime in ('application/pdf','image/png','image/jpeg')" in srv and "filename*=UTF-8''" in srv)
check('the routes of the quick look', 'scan-parts/(source|look|choose|pages|page|state|finish)' in srv)
for f in ('backend/invoice_pages.py', 'backend/scan_parts.py', 'tests/python/test_v1d81.py'):
    check('English only: ' + f, not re.search('[\u3400-\u9fff]', (ROOT / f).read_text(encoding='utf-8')))
print(f'1D81: {ok} passed, {bad} failed')
sys.exit(1 if bad else 0)
