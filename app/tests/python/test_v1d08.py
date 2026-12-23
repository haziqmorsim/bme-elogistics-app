"""1D08 · Claude's readings of quotations and invoices checked against a second reader: a price on the wrong line, in the wrong currency or
unit, a row left out, two prices that changed places, an answer that stops half way. Synthetic files and answers only."""
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
os.environ['ANTHROPIC_API_KEY'] = 'sk-ant-test'
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


import ai_agent      # noqa: E402
import ai_answer_cache as AC      # noqa: E402
import ai_quote_read as A      # noqa: E402
import quote_pages as QP      # noqa: E402
import quote_text_read as Q      # noqa: E402

ai_agent.configured = lambda: True
ai_agent.provider = lambda: 'claude'
KEPT = {}
AC.get = lambda kind, k: KEPT.get(k)
AC.put = lambda kind, k, v: KEPT.__setitem__(k, json.loads(json.dumps(v)))


# ── Claude's copy of a scanned page: every way the columns can come
def table(text, lost=None):
    doc = {'kind': 'pdf', 'pages': [{'page': 1, 'ocr': True, 'aiRead': True, 'width': 600, 'lines': QP.text_lines(text, lost)}], 'pageCount': 1}
    r = A.reconcile(A.record_from(Q.reading(doc)))
    return [(l['type'], l['rate'], l.get('currency')) for l in r['lines'] if l.get('rate')], r


HEAD = 'EXAMPLE LOGISTICS SDN BHD\nQUOTATION\n\n'
WANT = [('Seal Fee', 22.5, 'MYR'), ('Documentation', 150.0, 'MYR'), ('Delivery Order Fee', 270.0, 'MYR')]
got, r = table(HEAD + 'Description   Unit   Qty   Unit Price (RM)   Amount (RM)\nSeal Fee   /cntr   1   22.50   22.50\nDocumentation   set   1   150.00   150.00\n'
               'Delivery Order Fee   B/L   1   270.00   270.00\nTotal   -   -   -   442.50\n')
check('an empty cell written as "-"', got == WANT and r['quotedTotal'].get('total') == 442.5, (got, r['quotedTotal']))
got, r = table(HEAD + '| Description | Unit | Qty | Unit Price (RM) | Amount (RM) |\n|---|---|---|---|---|\n| Seal Fee | /cntr | 1 | 22.50 | 22.50 |\n| Documentation | set | 1 | 150.00 | 150.00 |\n'
               '| Delivery Order Fee | B/L | 1 | 270.00 | 270.00 |\n| **Total** | | | | **442.50** |\n')
check('a table copied with bars', got == WANT and r['quotedTotal'].get('total') == 442.5, (got, r['quotedTotal']))
got, r = table(HEAD + 'Description   Unit   Qty   Unit Price (RM)   Amount (RM)\nA   ORIGIN CHARGES\nA1   Seal Fee   /cntr   1   22.50   22.50\nA2   Documentation   set   1   150.00   150.00\n'
               'Sub-total A   172.50\nB   DESTINATION CHARGES\nB1   Delivery Order Fee   B/L   1   270.00   270.00\nSub-total B   270.00\nGRAND TOTAL (A+B)   442.50\n')
check('item numbers with no heading over them', got == WANT and not r.get('lump'), got)
got, r = table(HEAD + 'Description           Unit      USD      MYR\nOcean Freight         /cntr     815.00\nCustoms Clearance     per set            250.00\nTelex Release         B/L       115.50\n')
check('the currency of the column it is printed under', [x[2] for x in got] == ['USD', 'MYR', 'USD'], got)
lost = []
table(HEAD + 'Description   Unit   USD   MYR\nOcean Freight   /cntr   815.00\nCustoms Clearance   per set   250.00\n', lost)
check('a copy that lost the column says so', bool(lost), lost)
lost = []
table(HEAD + 'Description   Unit   USD   MYR\nOcean Freight   /cntr   815.00   -\nCustoms Clearance   per set   -   250.00\n', lost)
check('… and one that kept it does not', not lost, lost)


class Copier:
    LAST = type('L', (), {'why': ''})()

    def __init__(self, *texts):
        self.texts, self.asked = texts, []

    def transcribe(self, png, tier=1):
        self.asked.append(tier)
        return self.texts[tier - 1]

    def model(self, tier=1):
        return 'model-%d' % tier


bad, good = HEAD + 'Description   Unit   USD   MYR\nOcean Freight   /cntr   815.00\nCustoms Clearance   per set   250.00\n', HEAD + 'Description   Unit   USD   MYR\nOcean Freight   /cntr   815.00   -\nCustoms Clearance   per set   -   250.00\n'
c = Copier(bad, good)
out = QP._ai_read(c, 'x')
check('the stronger model copies such a page once', c.asked == [1, 2] and out.get('model') == 'model-2', (c.asked, out))
c = Copier(bad, bad)
out = QP._ai_read(c, 'x')
check('… and when it cannot either, the page is read by the system', 'lines' not in out and out.get('why'), out)

# ── Claude's reading against a file with its own text
import openpyxl      # noqa: E402


def book(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    for x in rows:
        ws.append(x)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


XL = book([['EXAMPLE LOGISTICS SDN BHD'], ['QUOTATION'], [], ['Description', 'Unit', 'USD', 'MYR'], ['Ocean Freight', 'per container', 815.0, None], ['Customs Clearance', 'per set', None, 250.0],
           ['CFS charges', 'per CBM', None, 45.5], ['Delivery Order Fee', 'per B/L', None, 180.0]])
text = A._blocks_for(XL, 'q.xlsx')[0]['text']
check('Claude sees which column a price is in', 'Customs Clearance | per set |  | 250.00' in text and 'Ocean Freight | per container | 815.00 | ' in text, text)
RIGHT = [dict(description='Ocean Freight', rate=815.0, unit='CONT', currency='USD'), dict(description='Customs Clearance', rate=250.0, unit='SET', currency='MYR'),
         dict(description='CFS charges', rate=45.5, unit='CBM', currency='MYR'), dict(description='Delivery Order Fee', rate=180.0, unit='BL', currency='MYR')]


def ask(blob, name, *answers):
    """The record made from these answers of Claude, one after the other, and how often it was asked."""
    asked = []

    def send(body, deadline=None, **k):
        a = answers[min(len(asked), len(answers) - 1)]
        asked.append(body)
        t = a if isinstance(a, str) else json.dumps({'supplier': 'EXAMPLE LOGISTICS SDN BHD', 'lines': a, 'quotedTotal': {}})
        return {'content': [{'type': 'text', 'text': t}], 'stop_reason': 'end_turn'}
    ai_agent._send = send
    KEPT.clear()
    return A.read_record(blob, name)['record'], asked


def but(i, **k):
    rows = [dict(x) for x in RIGHT]
    rows[i].update(k)
    return rows


rec, asked = ask(XL, 'q.xlsx', RIGHT)
check('a right reading is asked for once and nothing is marked', len(asked) == 1 and not any(rec.get(k) for k in ('unsure', 'unread', 'unprinted')), (len(asked), rec))
swap = but(1, rate=180.0)
swap[3]['rate'] = 250.0
for name, wrong, where in (('a price under the other currency', but(1, currency='USD'), 'Customs Clearance'), ('per shipment instead of per CBM', but(2, unit='SHPT'), 'CFS charges'),
                           ('a figure misread', but(3, rate=160.0), 'Delivery Order Fee'), ('two prices that changed places', swap, 'Customs Clearance')):
    rec, asked = ask(XL, 'q.xlsx', wrong, RIGHT)
    check(name + ': asked again and put right', len(asked) == 2 and not rec.get('unsure') and [l['rate'] for l in rec['lines']] == [815.0, 250.0, 45.5, 180.0], (len(asked), rec.get('unsure')))
    rec, asked = ask(XL, 'q.xlsx', wrong)
    check(name + ': marked when Claude keeps to it', where in [u['text'] for u in rec.get('unsure') or []] or rec.get('unprinted'), (rec.get('unsure'), rec.get('unprinted')))
rec, asked = ask(XL, 'q.xlsx', RIGHT[:2] + RIGHT[3:])
check('a row left out is shown', any(u['text'] == 'CFS charges' for u in rec.get('unread') or []), rec.get('unread'))
kept = next(iter(KEPT.values()), {})
ai_agent._send = lambda *a, **k: 1 / 0
again = A.read_record(XL, 'q.xlsx')
check('the reading kept for the same file keeps what is to be checked', again.get('cached') and again['record'].get('unread') == rec.get('unread'), again.get('cached'))

# ── an answer that cannot be read, or is cut off
whole = json.dumps({'supplier': 'EXAMPLE LOGISTICS SDN BHD', 'lines': RIGHT, 'quotedTotal': {}})
rec, asked = ask(XL, 'q.xlsx', whole[:-1] + ',}\n\nAll figures {checked}.')
check('a comma too many and words after it', len(rec['lines']) == 4 and len(asked) == 1, len(asked))
rec, asked = ask(XL, 'q.xlsx', whole[:200], RIGHT)
check('half an answer is asked for again', len(rec['lines']) == 4 and len(asked) == 2, len(asked))
try:
    ask(XL, 'q.xlsx', 'I cannot read this.')
    check('no answer at all: the system reads the file', False)
except ValueError:
    check('no answer at all: the system reads the file', True)

# ── the second reader of a scan
look = {'rows': [('EDI Fee', {1.0, 30.5}), ('CFS Charges', {2.0, 988.0}), ('Seal Fee', {3.0, 20.0}), ('Ocean Freight LCL', {4.0, 3272.75}), ('Ocean Freight 40HC', {4625.0})], 'maybe': {}, 'blur': False}
rec_ = lambda *v, **k: {'lines': [{'type': t, 'rate': x, 'uom': 'SHPT'} for (t, _), x in zip(look['rows'], v)], 'check': dict({'ok': False, 'theirs': None}, **k)}
said = Q.against(look, rec_(50.5, 980.0, 20.0, 3272.75, 4625.0))
none_ = Q.against({'rows': [('Import Clearance', {235.0}), ('Port Dues', {40.0})], 'maybe': {}}, {'lines': [{'type': 'Import Clearance', 'rate': 335.0, 'uom': 'SHPT'}, {'type': 'Port Dues', 'rate': 90.0, 'uom': 'SHPT'}], 'check': {}})
check('every price misread is said too', [u['other'] for u in none_] == [['235.00'], ['40.00']], none_)
check('two misread out of five are said', [(u['text'], u['other']) for u in said] == [('EDI Fee', ['30.50']), ('CFS Charges', ['988.00'])], said)
check('all right: nothing is said', not Q.against(look, rec_(30.5, 988.0, 20.0, 3272.75, 4625.0)))
good_ = {'ok': True, 'theirs': 8936.25, 'diff': 0.0}
said = Q.swapped(look, rec_(30.5, 20.0, 988.0, 3272.75, 4625.0, **good_))
check('two prices that changed places add up all the same', sorted(u['text'] for u in said) == ['CFS Charges', 'Seal Fee'], said)
check('… and nothing is said of the right ones', not Q.swapped(look, rec_(30.5, 988.0, 20.0, 3272.75, 4625.0, **good_)))

look2 = {'rows': look['rows'] + [('Waiting Time (if incurred)', {95.0})], 'maybe': {}, 'blur': False}
r_ = rec_(30.5, 988.0, 20.0, 3272.75, 4625.0, **good_)
r_['lines'].append({'type': 'Waiting Time', 'rate': 950.0, 'uom': 'HOUR', 'cond': 'if'})
check('a fee the total leaves out is compared all the same', [u['text'] for u in Q.uncounted(look2, r_)[0]] == ['Waiting Time'], Q.uncounted(look2, r_))
r_['lines'][-1]['rate'] = 95.0
check('… and nothing is said of it when it is right', Q.uncounted(look2, r_) == ([], []), Q.uncounted(look2, r_))
r_['lines'].pop()
check('… left out, it is shown', [u['text'] for u in Q.uncounted(look2, r_)[1]] == ['Waiting Time (if incurred)'], Q.uncounted(look2, r_))

basis = {'rows': [], 'maybe': {}, 'units': [('CFS Charges', {45.5}, ['CBM']), ('Seal Fee', {20.0}, ['USD', '/cntr'])]}
r_ = {'lines': [{'type': 'CFS Charges', 'rate': 45.5, 'uom': 'SHPT'}, {'type': 'Seal Fee', 'rate': 20.0, 'uom': 'CONT', 'currency': 'MYR'}], 'check': {}}
check('a unit or a currency the scan does not have beside the price', [u['other'] for u in Q.other_basis(basis, r_)] == [['per CBM'], ['USD 20.00']], Q.other_basis(basis, r_))
r_['lines'][0]['uom'], r_['lines'][1]['currency'] = 'CBM', 'USD'
check('… and nothing when they are as printed', not Q.other_basis(basis, r_), Q.other_basis(basis, r_))

# ── an answer that takes too long is not waited for three times
import time      # noqa: E402
import importlib      # noqa: E402
importlib.reload(ai_agent)
import requests      # noqa: E402
tries = []


def slow(*a, **k):
    tries.append(1)
    raise requests.exceptions.ReadTimeout('slow')


real, requests.post = requests.post, slow
try:
    ai_agent._send({'model': 'm', 'messages': []}, time.time() + 5)
except ai_agent.AIUnavailable:
    pass
finally:
    requests.post = real
check('a slow answer is asked for once, then the system reads', len(tries) == 1, len(tries))

# ── an invoice page that does not say "invoice no."
import ai_page_check as CK      # noqa: E402
import invoice_scanner as SC      # noqa: E402
import ai_page_reader as APR      # noqa: E402
page = 'EXAMPLE SHIPPING SDN BHD\nINVOICE\nCustomer:    Inv. No.\nBOILERMECH SDN BHD    0002803\nInv. Date\n13/11/2026\nDetails    Amount (MYR)\nDocumentation Fee    RM 125.00\nGRAND TOTAL    RM 125.00\n'
CK.numbers = lambda parsed, head: (('other', '0002603'), ('same', parsed.get('invoiceDate')))
parsed = SC.parse_page(1, page, 'Claude page reading')
why, _ = SC._ai_checked(parsed, page, 1, APR, {'no': '0002803', 'date': '13/11/2026', 'supplier': 'EXAMPLE SHIPPING SDN BHD', 'net': '', 'tax': '', 'total': '125.00', 'disc': '',
                                               'rows': [['Documentation Fee', '', '', '', '125.00', '', '']]}, object())
check('its number is checked with the second reader too', not APR.invoice_like(page) and 'invoice number' in why, (APR.invoice_like(page), why, parsed.get('invoiceRef')))

cell = lambda *t: type('R', (), {'cells': [type('C', (), {'t': x})() for x in t]})()
seen_ = type('H', (), {'rows': [cell('Ocean Freight', '1,250.00'), cell('Toll Charges', '85.00'), cell('Seal Fee', '20.00')]})()
fees_ = lambda *v: {'fees': [{'description': d, 'netRM': x} for d, x in zip(('Ocean Freight', 'Toll Charges', 'Seal Fee'), v)]}
check('two charges of an invoice whose amounts changed places', sorted(CK.places(fees_(85.0, 1250.0, 20.0), seen_)) == ['Ocean Freight', 'Toll Charges'], CK.places(fees_(85.0, 1250.0, 20.0), seen_))
check('… and none when each is on its own line', CK.places(fees_(1250.0, 85.0, 20.0), seen_) == [])

# ── one invoice over three pages, only the first with its number on it
from reportlab.pdfgen import canvas      # noqa: E402


def three(total):
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(595, 842))
    rows, k = [('Ocean Freight', 1250.0), ('Seal Fee', 20.0), ('Documentation Fee', 85.5), ('EDI Fee', 30.0), ('Toll Charges', 64.5), ('Gate Charges', 150.0), ('Permit Fee', 200.0)], 0
    for page, n in enumerate((3, 2, 2)):
        y = 800
        if page == 0:
            for x, yy, t in ((40, 800, 'EXAMPLE FORWARDING SDN BHD'), (250, 770, 'TAX INVOICE'), (40, 740, 'BOILERMECH SDN BHD'), (350, 740, 'Invoice No. : INV-10455'), (350, 724, 'Date : 12/11/2026')):
                c.drawString(x, yy, t)
            y = 690
        for x, t in ((40, 'No'), (70, 'Description'), (480, 'Amount (RM)')):
            c.drawString(x, y, t)
        for d, v in rows[k:k + n]:
            k += 1
            y -= 18
            c.drawString(40, y, str(k))
            c.drawString(70, y, d)
            c.drawRightString(540, y, format(v, ',.2f'))
        c.drawString(400, y - 30, 'continued on next page' if page < 2 else 'TOTAL (RM)')
        if page == 2:
            c.drawRightString(540, y - 30, format(total, ',.2f'))
        c.showPage()
    c.save()
    return b.getvalue()


key_ = os.environ.pop('ANTHROPIC_API_KEY', None)
inv = SC.scan_pdf(three(1800.0), '', True)['invoices']
check('a page between, with neither number nor total, is the invoice\'s own', [(i['invoiceRef'], i['pages'], len(i['fees'])) for i in inv] == [('INV-10455', [1, 2, 3], 7)] and not any('_held' in i for i in inv),
      [(i['invoiceRef'], i['pages'], len(i['fees'])) for i in inv])
inv = SC.scan_pdf(three(1900.0), '', True)['invoices']
check('… only when everything comes to the total printed on the last page', len(inv[0]['fees']) == 3, [(i['invoiceRef'], i['pages'], len(i['fees'])) for i in inv])
os.environ['ANTHROPIC_API_KEY'] = key_ or ''

two = ('EXAMPLE SHIPPING ENTERPRISE\nInvoice\nInvoice No.    : SI2026-10227\nInvoice Date    : 21/10/2026\nDESCRIPTION    BASIS    AMOUNT (MYR)\nOcean Freight Charges\n'
       'Bunker Adjustment Factor    2 CTR x RM 290.00    580.00\nSeal Fee    1 UNIT x RM 30.00    30.00\nSub-total    610.00\nOrigin Local Charges\n'
       'Customs Declaration Fee    1 SHPT x RM 180.00    180.00\nStorage Charges    1 DAY x RM 35.00    35.00\nSub-total    5,215.00\nTotal Payable    5,825.00\n')
parsed = SC.parse_page(1, two, 'Claude page reading')
SC.table_check(parsed, two, None, 1)
check('the sub-total of one section does not prove an invoice with more charges', len(parsed['fees']) == 4 and not parsed['tableCheck'].get('validated'), ([f['netRM'] for f in parsed['fees']], parsed['tableCheck']))

# ── an invoice over three pages, the number on the first only
import fitz      # noqa: E402


def pages(*sheets):
    pdf = fitz.open()
    for rows in sheets:
        pg = pdf.new_page(width=595, height=842)
        y = 60
        for r in rows:
            for x, t in zip((40, 70, 330, 400, 490), r):
                if t:
                    pg.insert_text((x, y), t, fontsize=10)
            y += 18
    return pdf.tobytes()


head_ = [('EXAMPLE FORWARDING SDN BHD',), ('No. 3, Jalan Contoh 5, 40000 Example Town',), ('', '', 'TAX INVOICE'), ('BOILERMECH SDN BHD', '', '', 'Invoice No. : IV26-10234'), ('', '', '', 'Date : 14/11/2026'), ('', '', '', 'Page : 1 of 3')]
cols_ = ('No', 'Description', 'Qty', 'Unit Price (RM)', 'Amount (RM)')
row_ = lambda n, d, v: (str(n), d, '1', v, v)
inv = SC.scan_pdf(pages(head_ + [cols_, row_(1, 'Ocean Freight', '1,250.00'), row_(2, 'Seal Fee', '20.00'), row_(3, 'Port Dues', '61.50'), ('', '', '', 'continued on next page')],
                        [('', '', '', 'Page 2 of 3'), cols_, row_(4, 'Documentation Fee', '150.00'), row_(5, 'Toll Charges', '85.00'), row_(6, 'Permit Fee', '40.00'), ('', '', '', 'continued on next page')],
                        [('', '', '', 'Page 3 of 3'), cols_, row_(7, 'Haulage 40ft', '780.00'), row_(8, 'Gate Charges', '35.00'), ('', '', '', 'TOTAL (RM)', '2,421.50')]), '', True)['invoices']
check('three pages are one invoice', len(inv) == 1 and inv[0]['invoiceRef'] == 'IV26-10234' and sorted(inv[0]['pages']) == [1, 2, 3], [(i.get('invoiceRef'), i.get('pages')) for i in inv])
check('… with all its charges, in order, and nothing left to say', len(inv) == 1 and [f['netRM'] for f in inv[0]['fees']] == [1250.0, 20.0, 61.5, 150.0, 85.0, 40.0, 780.0, 35.0]
      and not any('not added' in str(w) for w in inv[0].get('ocrWarnings') or []) and '_held' not in inv[0], inv and [[f['netRM'] for f in inv[0]['fees']], inv[0].get('ocrWarnings')])

for f_ in ('backend/quote_pages.py', 'backend/ai_quote_read.py', 'backend/quote_text_read.py', 'tests/python/test_v1d08.py'):
    check(f_ + ' is in English', not re.search('[\u4e00-\u9fff]', open(os.path.join(ROOT, f_), encoding='utf-8').read()))
print('1D08: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
