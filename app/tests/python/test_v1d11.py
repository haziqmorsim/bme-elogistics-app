"""1D11 · what thirty-eight made-up quotations and invoices showed on the live site: units left in the names of the charges, the pages
of a longer invoice taken for invoices of their own, who a cheque is payable to, who the invoice is sent to. Synthetic pages only."""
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


import ai_page_check as C      # noqa: E402
import ai_page_reader as R      # noqa: E402
import fee_codes      # noqa: E402
import invoice_layout as L      # noqa: E402
import invoice_scanner as S      # noqa: E402
import page_cells      # noqa: E402
import scan_keywords      # noqa: E402
import service_classifier      # noqa: E402

HEAD = 'No   Description   Unit   Qty   Unit Price (RM)   Amount (RM)\n'
TOP = ('ALPHA SAMPLE FREIGHT SDN BHD\nNo. 3, Jalan Contoh 5, 40000 Example Town   Tel: 03-5555 1234\nTAX INVOICE\nTo : BOILERMECH SDN BHD   Invoice No. : EX/26/94759\n'
       'Attn : Logistics Department   Date : 13/10/2026\nLot 1, Example Industrial Park   Terms : 30 Days\n')
ROWS = [('Gate Charges', 'per 40HC', 1, 25.0), ('Haulage Factory to Port', 'per trip', 3, 1898.0), ('Fumigation Certificate', '/set', 2, 249.4), ('Customs Clearance', 'per shipment', 1, 300.0),
        ('CFS Charges', '/m3', 2, 66.0), ('Bill of Lading Fee', 'per B/L', 1, 150.0), ('Lift On Lift Off', 'CTR', 2, 60.0), ('Seal Fee', '/cntr', 1, 40.0), ('EDI Fee', 'per set', 1, 35.0),
        ('Terminal Handling Charge', 'per cont', 2, 804.1), ('Export Declaration K2', '/set', 1, 90.0), ('Delivery Order Fee', '/BL', 1, 180.0)]
f2 = lambda v: format(v, ',.2f')


def lines(a, b):
    return ''.join('%d   %s   %s   %d   %s   %s\n' % (i + 1, d, u, q, f2(r), f2(q * r)) for i, (d, u, q, r) in list(enumerate(ROWS))[a:b])


NET = round(sum(q * r for _, _, q, r in ROWS), 2)

# ── the unit's cell is no part of the charge's name
p = S.parse_page(1, TOP + HEAD + lines(0, 12) + 'TOTAL (RM)   %s\n' % f2(NET), 'Claude page reading')
check('names without their units', [f['description'] for f in p['fees']] == [r[0] for r in ROWS], [f['description'] for f in p['fees']])
check('the units themselves', [f.get('uom') for f in p['fees']] == ['40HC', 'TRIP', 'SET', 'SHIPMENT', 'M3', 'B/L', 'CTR', 'CNTR', 'SET', 'CONT', 'SET', 'BL'], [f.get('uom') for f in p['fees']])
check('quantities and amounts', [(f['quantity'], f['netRM']) for f in p['fees']] == [(q, round(q * r, 2)) for _, _, q, r in ROWS], p['fees'][:3])
p1 = S.parse_page(1, TOP + HEAD + lines(0, 6) + 'continued on next page\n', 'Claude page reading')
check('a first page without a total: the same', [f['description'] for f in p1['fees']] == [r[0] for r in ROWS[:6]] and p1['fees'][1].get('uom') == 'TRIP' and p1['fees'][1].get('unitPrice') == 1898.0,
      [(f['description'], f.get('uom')) for f in p1['fees']])
check('a unit in the words of a table without a unit column stays', 'per trip' in ' '.join(f['description'] for f in S.parse_page(1, TOP + 'No   Description   Amount (RM)\n1   Lorry rental per trip   900.00\n2   Toll   30.00\nTOTAL (RM)   930.00\n', 'Claude page reading')['fees']))
rows = C._rows({'rows': [['Seal Fee /cntr', '1', '/cntr', '40.00', '40.00', '', ''], ['Gate Charges', '1', 'per 40HC', '25.00', '25.00', '', '']]}, [40.0, 25.0])
check('… in Claude\'s own list too', [(r['desc'], r['uom']) for r in rows] == [('Seal Fee', 'cntr'), ('Gate Charges', '40HC')], rows)

# ── an invoice over three pages: "Bill of Lading Fee" is no heading, the cheque line names no company
p2 = S.parse_page(2, 'Page 2 of 3\n' + HEAD + lines(5, 9) + 'continued on next page\n', 'Claude page reading')
p3 = S.parse_page(3, 'Page 3 of 3\n' + HEAD + lines(9, 12) + 'TOTAL (RM)   %s\nE. & O. E.\nCheques should be made payable to ALPHA SAMPLE FREIGHT SDN BHD\n' % f2(NET), 'Claude page reading')
check('a charge "Bill of Lading Fee" is no title', p2.get('loose') and len(p2['loose']['fees']) == 4 and not L.is_invoice(page_cells.from_text('9   Bill of Lading Fee   per B/L   2   64.25   128.50'), {}), p2.get('loose'))
check('a bill is', L.is_invoice(page_cells.from_text('BILL\nBill No : 123'), {}))
check('who the cheque is payable to', p3['supplier'] == 'ALPHA SAMPLE FREIGHT SDN BHD', p3['supplier'])
doc = dict(S.parse_page(1, TOP + HEAD + lines(0, 5) + 'continued on next page\n', 'Claude page reading'), pages=[1])
a, b = S.join_loose(doc, dict(p2, page=2)), S.join_loose(doc, dict(p3, page=3))
check('three pages, one invoice', (a, b) == (False, True) and doc['joinedPages'] == [2], (a, b, doc.get('joinedPages'), doc.get('ocrWarnings')))
doc = dict(S.parse_page(1, TOP + HEAD + lines(0, 5) + 'continued on next page\n', 'Claude page reading'), pages=[1])
check('a charge line taken for the company\'s name does not keep the page out', S._joins(doc, dict(p2, page=2, supplier='8 Seal Fee /cntr 1 40.00 40.00')) == 'maybe')
check('another company does', S._joins(doc, dict(p2, page=2, supplier='ZENITH SAMPLE CARGO SDN BHD')) == '')
check('page 2 or 3 of an invoice wants no number of its own', S._next_page_of_invoice(p3, 'Page 3 of 3\n' + HEAD, {'no': '-', 'rows': [1]}))
check('… a first page does', not S._next_page_of_invoice(p3, 'Page 1 of 3\n' + HEAD, {'no': '', 'rows': [1]}) and not S._next_page_of_invoice(p3, HEAD, {'no': '', 'rows': [1]}))
check('… and a page that prints a label for it', not S._next_page_of_invoice(p3, 'Page 2 of 3\nInvoice No :\n' + HEAD, {'no': '', 'rows': [1]}))

# ── the route
check('who the invoice is sent to is not where the cargo goes', not p['dest'] and not p['origin'], (p['origin'], p['dest']))
check('a place at TO is', S.route_fields(['FROM : PORT KLANG', 'TO : EXAMPLE TOWN, SABAH'])['dest'].startswith('EXAMPLE TOWN'), S.route_fields(['FROM : PORT KLANG', 'TO : EXAMPLE TOWN, SABAH']))
check('the word before the place', S.route_from_text('Haulage Port Klang to Example Town') == ('Port Klang', 'Example Town'), S.route_from_text('Haulage Port Klang to Example Town'))
d = {'fees': [dict(x) for x in p['fees']], 'supplier': p['supplier']}
scan_keywords.apply({'invoices': [d]})
check('a factory and a port without a name are no places', not d.get('origin') and not d.get('dest'), (d.get('origin'), d.get('dest')))

# ── names as printed, codes
check('names keep the case they are printed in', [S.polish_ocr_fee_label(x) for x in ('Terminal Handling Charge', 'EDI Fee', 'Seal Charges', 'TERMINALHANDLING CHARGE', 'EDIFEE')] ==
      ['Terminal Handling Charge', 'EDI Fee', 'Seal Charges', 'TERMINAL HANDLING CHARGE', 'EDI FEE'], [S.polish_ocr_fee_label(x) for x in ('Terminal Handling Charge', 'EDI Fee', 'Seal Charges', 'TERMINALHANDLING CHARGE', 'EDIFEE')])
scan = {'invoices': [{'fees': [dict(x) for x in p['fees']], 'supplier': p['supplier'], 'origin': '', 'dest': ''}]}
service_classifier.fill(scan)
fee_codes.refine(scan)
g = {f['description']: f for f in scan['invoices'][0]['fees']}
check('factory to port is before the sea leg', g['Haulage Factory to Port']['code'] == '02D', g['Haulage Factory to Port'])
check('a fee that has its code is not called unrecognised', not any('Unrecognized fee description' in (f.get('warnings') or []) for f in g.values()), [(k, f.get('warnings')) for k, f in g.items()])
odd = {'invoices': [{'fees': [{'description': 'Qwzx plmk', 'netRM': 5.0, 'warnings': ['Unrecognized fee description']}]}]}
service_classifier.fill(odd)
fee_codes.refine(odd)
check('… one nobody knows still is', odd['invoices'][0]['fees'][0]['warnings'] == ['Unrecognized fee description'], odd)


# ── Claude copies a page without long thinking; a model that does not know the setting is asked without it
class Answer:
    def __init__(self, code, body):
        self.status_code, self._b, self.headers, self.text = code, body, {}, str(body)

    def json(self):
        return self._b


import requests      # noqa: E402
ASKED = []


def post(url, json=None, **kw):
    ASKED.append(dict(json))
    if OLD and 'output_config' in json:
        return Answer(400, {'error': {'message': 'output_config.effort: this model does not support the effort parameter'}})
    return Answer(200, {'content': [{'type': 'text', 'text': 'ALPHA SAMPLE FREIGHT SDN BHD\nTAX INVOICE and more words'}], 'stop_reason': 'end_turn', 'usage': {}})


requests.post = post
R.TOOK[:] = []
OLD = False
t = R._ask('aGVsbG8=', 1)
check('little thinking for a copy', t and ASKED[-1]['output_config'] == {'effort': 'low'} and len(ASKED) == 1, (t, ASKED))
OLD = True
ASKED[:] = []
t = R._ask('aGVsbG8=', 1)
check('an older model is asked without the setting', t and len(ASKED) == 2 and 'output_config' not in ASKED[-1], ASKED)
check('the seconds of each question are kept', len(R.TOOK) == 3, R.TOOK)

# ── a table copied without its unit heading, a unit misread by a letter
for hd in ('No   Description   Qty   Unit Price (RM)   Amount (RM)\n', HEAD):
    t = 'Page 3 of 3\n' + hd + '13   Lift On Lift Off (2)   per 40HC   2   78.00   156.00\n14   Bunker Adjustment Factor   CTR   1   271.00   271.00\n15   EDI Fee   /sct   2   24.00   48.00\nTOTAL (RM)   475.00\n'
    q = S.parse_page(3, t, 'Claude page reading')['loose']['fees']
    check('units without a heading', [(f['description'], f['uom']) for f in q] == [('Lift On Lift Off (2)', '40HC'), ('Bunker Adjustment Factor', 'CTR'), ('EDI Fee', 'SET')], [(f['description'], f['uom']) for f in q])

# ── a quotation's scan: one quick reading that sees every price on its own line is enough
import quote_text_read as Q      # noqa: E402

rec = {'lines': [{'type': 'Seal Fee', 'rate': 22.5, 'uom': 'CONT', 'currency': 'MYR'}, {'type': 'Documentation Fee', 'rate': 150.0, 'uom': 'SET', 'currency': 'MYR'}, {'type': 'Customs Clearance', 'rate': 300.0, 'uom': 'SHPT', 'currency': 'MYR'}],
       'check': {'ok': True, 'theirs': None}, 'quotedTotal': {}, 'cargo': {}}
look = lambda *rows, **k: dict({'rows': [(n, set(a)) for n, a in rows], 'maybe': {}, 'units': [], 'blur': False, 'doc': None}, **k)      # noqa: E731
ALL = (('Seal Fee', [22.5]), ('Documentation Fee', [150.0]), ('Customs Clearance', [300.0]))
check('every price seen', Q.confirms(look(*ALL), rec))
check('one read differently is not', not Q.confirms(look(('Seal Fee', [22.5]), ('Documentation Fee', [160.0]), ('Customs Clearance', [300.0])), rec))
check('two that changed places are not', not Q.confirms(look(('Seal Fee', [150.0]), ('Documentation Fee', [22.5]), ('Customs Clearance', [300.0])), rec))
check('a fee it did not see is not', not Q.confirms(look(*ALL[:2]), rec))
check('a charge that is in no line is not', not Q.confirms(look(*ALL, ('Haulage Charges', [650.0])), rec))
check('a printed total nobody read is not', not Q.confirms(look(*ALL, ('Total', [472.5])), rec))
check('a picture out of focus is not', not Q.confirms(look(*ALL, blur=True), rec))
check('fees that do not come to their total are not', not Q.confirms(look(*ALL), {**rec, 'check': {'ok': False, 'theirs': 500.0, 'diff': 27.5}}))
import threading      # noqa: E402

import ocr_timeouts as T      # noqa: E402

T.install()
import pytesseract      # noqa: E402
from PIL import Image      # noqa: E402

T.HALT.now = threading.Event()
T.HALT.now.set()
try:
    pytesseract.image_to_data(Image.new('L', (40, 40), 255))
    check('a reading nobody needs stops', False)
except T.NotNeeded:
    check('a reading nobody needs stops', True)
T.HALT.now = None
js = open(os.path.join(ROOT, 'web', 'quote_records.js'), encoding='utf-8').read()
check('the page asks for no second reading then', 'ai.seen && ai.record.check && ai.record.check.ok' in js)

src = open(os.path.abspath(__file__), encoding='utf-8').read()
check('English only here', not re.search('[\u4e00-\u9fff]', src))
print('test_v1d11: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
