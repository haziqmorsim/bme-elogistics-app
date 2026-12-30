"""1D52: quotations written in ways that were misread: an empty cell in an e-mail's table (a ringgit fee taken for US dollars), a column for each currency or each
shipping line, prices "455/685/685", fees of two letters, percentages beside a lorry, a discount; project numbers typed in other ways. Synthetic only."""
import os
import sys
from email.message import EmailMessage
from pathlib import Path

for k in list(os.environ):
    if 'ANTHROPIC' in k or k.startswith('BM_AI') or 'DATABASE_URL' in k:
        os.environ.pop(k)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
import ai_quote_read as A  # noqa: E402
import ole_files  # noqa: E402
import project_no as P  # noqa: E402
import quote_loads as QL  # noqa: E402

n = bad = 0
END = '\n\nBest regards,\nAlex Example\nNova Freight Services Sdn. Bhd.\nTel: 03-3000 1234\n'


def check(name, ok, info=''):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print('FAIL', name, str(info)[:600])


def table(rows):
    return '<table border=1>' + ''.join('<tr>' + ''.join('<td><p>%s</p></td>' % c for c in r) + '</tr>' for r in rows) + '</table>'


def read(text='', rows=None, before='', after=''):
    m = EmailMessage()
    m['From'], m['To'], m['Subject'], m['Date'] = 'Alex Example <alex@novafreight.example.com>', 'Lily <lily@boilermech.example>', 'RE: RFQ Port Klang to Kuching', 'Tue, 15 Dec 2026 10:20:00 +0800'
    if rows:
        html = '<p>Dear Lily,</p>' + before + table(rows) + after + '<p>Best regards,</p><p>Alex Example</p><p>Nova Freight Services Sdn. Bhd.</p>'
        m.set_content(ole_files._html_to_text(html).replace('\t', '\n\n'))
        m.add_alternative('<html><body>' + html + '</body></html>', subtype='html')
    else:
        m.set_content('Dear Lily,\n\n' + text + END)
    out = A.read_saving(m.as_bytes(), 'q.eml')
    return out, [(l['type'], l.get('rate'), l['uom'], l.get('currency') or 'MYR') for l in out['record']['lines']]


def has(L, word, rate, uom='', cur='MYR'):
    return any(word.lower() in t.lower() and r is not None and abs(r - rate) < .006 and (not uom or u == uom) and c == cur for t, r, u, c in L)


def case(name, want, count=None, **k):
    out, L = read(**k)
    check(name, all(has(L, *w) for w in want) and (count is None or len(L) == count), L)
    return out


# an empty cell keeps its place: RM 685.00 was read as USD 685.00
case('USD | RM', [('Ocean', 850, 'CONT', 'USD'), ('THC', 685, 'CONT'), ('B/L', 180, 'BL')], 3, rows=[['Description', 'USD', 'RM', 'Unit'], ['Ocean freight 40HC', '850.00', '', 'Cont'], ['THC 40HC', '', '685.00', 'Cont'], ['B/L fee', '', '180.00', 'BL']])
case('USD | SGD | MYR', [('Ocean', 780, 'CONT', 'USD'), ('PSA', 360, 'CONT', 'SGD'), ('Klang', 685, 'CONT'), ('DO', 250, 'BL')], 4,
     rows=[['Charges', 'Unit', 'USD', 'SGD', 'MYR'], ['Ocean freight 40HC', 'Cont', '780.00', '', ''], ['PSA THC', 'Cont', '', '360.00', ''], ['Port Klang THC', 'Cont', '', '', '685.00'], ['DO fee', 'BL', '', '', '250.00']])
o = case('a discount is a line of its own', [('forklift', 450), ('discount', -250)], 3, rows=[['Description', 'Qty', 'Unit', 'Unit price (RM)', 'Amount (RM)'], ['Transport 40ft', '2', 'Trip', '1,900.00', '3,800.00'], ['Forklift', '1', 'Day', '450.00', '450.00'], ['Discount', '', '', '', '-250.00'], ['Total', '', '', '', '4,000.00']])
check('and the total is proven', o['record']['quotedTotal'].get('total') == 4000 and o['settled'], o['record'].get('quotedTotal'))
case('amount only, the quantity left empty', [('Toll', 85), ('Permit', 350, 'SET')], 3, rows=[['Item', 'Description', 'Qty', 'UOM', 'Unit Price (RM)', 'Amount (RM)'], ['1', 'Haulage', '2', 'Trip', '780.00', '1,560.00'], ['2', 'Toll', '', '', '', '85.00'], ['3', 'Permit', '', 'Set', '350.00', '350.00'], ['', 'Total', '', '', '', '1,995.00']])
# headings
case('Charges (40HC) | MYR', [('THC', 685, 'CONT'), ('Doc', 180, 'BL'), ('Seal', 25, 'CONT')], 3, rows=[['Charges (40HC)', 'MYR'], ['THC (per cntr)', '685'], ['Doc fee (per BL)', '180'], ['Seal (per cntr)', '25']])
case('RM / CBM', [('LCL', 95, 'CBM'), ('CFS', 68, 'CBM')], 2, rows=[['Services', 'RM / CBM', 'Min (RM)'], ['LCL freight', '95.00', '95.00'], ['CFS charges', '68.00', '136.00']])
case('Export and Import over the sizes', [('Export THC (20GP', 455), ('Export THC (40HC', 685), ('Import THC (20GP', 500), ('Import THC (40HC', 750)], 4, rows=[['Charges', 'Export', '', 'Import', ''], ['', '20GP', '40HC', '20GP', '40HC'], ['THC', '455.00', '685.00', '500.00', '750.00']])
case('a column for each shipping line', [('Ocean', 850, 'CONT', 'USD'), ('Ocean', 820, 'CONT', 'USD'), ('B/L', 200)], rows=[['Charges', 'OOCL', 'COSCO'], ['Ocean freight 40HC', 'USD 850.00', 'USD 820.00'], ['THC', 'RM 685.00', 'RM 685.00'], ['B/L', 'RM 180.00', 'RM 200.00']])
case('an air tariff, and the fee written under it', [('Air freight', 5.2, 'KG'), ('+300kg', 4.1, 'KG'), ('AWB', 40)], 4, rows=[['Air freight KUL - SIN', 'Min', '+45kg', '+100kg', '+300kg'], ['Rate RM/kg', '150.00', '5.20', '4.60', '4.10']], after='<p>AWB fee RM 40.00 per AWB</p>')
# lines of text
case('the same sizes in the next line', [('O/F', 500, 'CONT', 'USD'), ('O/F', 950, 'CONT', 'USD'), ('THC', 455, 'CONT'), ('40HC', 685, 'CONT'), ('BL', 180)], 7, text='O/F 20GP/40GP/40HC : USD 500/900/950\nTHC : RM 455/685/685\nBL : RM 180')
case('fees of two letters', [('BL', 180), ('DO', 100), ('K1', 80)], 4, text='THC : RM 500\nBL : RM 180\nDO : RM 100\nK1 : RM 80')
case('RM 12 500.00', [('Ocean', 12500, 'CONT'), ('THC', 1370, 'CONT')], 2, text='Ocean freight : RM 12 500.00 per 40HC\nTHC : RM 1 370.00 per 40HC')
case('charges in USD', [('Ocean', 850, '', 'USD'), ('BAF', 120, '', 'USD')], text='Below are our charges in USD:\n\nOcean freight 40HC 850\nBAF 120')
case('a total in two currencies is no fee', [('O/F', 420, 'CONT', 'USD'), ('BL', 180, 'BL')], 3, text='O/F : USD 420/cont\nTHC : RM 685/cont\nBL : RM 180/bl\nTotal : USD 420 + RM 865')
out, L = read('Transport 40ft Subang to Melaka RM 1,300.00 per trip\nFuel surcharge : 5%\nInsurance : 0.3% of cargo value\nSurcharge for Sunday / public holiday : 30%')
check('percentages beside a lorry', has(L, 'fuel', 5, '%') and has(L, 'insurance', .3, '%') and has(L, 'sunday', 30, '%') and len(L) == 4, L)
check('30 % on a Sunday is paid only on a Sunday', [l.get('cond') for l in out['record']['lines'] if 'unday' in l['type']] == ['if'], out['record']['lines'])
out, L = read('Price is RM850 for 5 ton lorry from Subang to Seremban. If use 10 ton is RM1050.')
check('"If use 10 ton": the other lorry', has(L, '5 ton', 850, 'TRIP') and has(L, '10 ton lorry', 1050, 'TRIP') and not any(l.get('cond') for l in out['record']['lines']), out['record']['lines'])
# project numbers, as web/project_no.js
for a, b, w in (('PB0958', 'PB958', 1), ('PB0958', '0958', 1), ('PB0958', 'P.B. 0958', 1), ('PO 4500012345', '4500012345', 1), ('PBO958', 'PB0958', 1), ('PB O958', 'pb-0958', 1), ('PB0958A', 'PB0958', 0), ('PB0958-1', 'PB0958', 0), ('PB0958', 'MP0958', 0), ('958', 'PB0958', 0)):
    check(a + ' and ' + b, P.same(a, b) is bool(w) and P.same(b, a) is bool(w), (P.keys(a), P.keys(b)))
check('written one way', (P.shown('Project no: PB-9958'), P.shown('pb958 & PB0960'), P.shown('PB0958 (boiler 2)')) == ('PB9958', 'PB0958 & PB0960', 'PB0958 (BOILER 2)'))
check('20ft 40T, 20ft: one lorry; 20ft 10T: another', QL.one_lorry(QL.facts_of('Lorry 20ft 40T'), QL.facts_of('20ft lorry')) and not QL.one_lorry(QL.facts_of('Lorry 20ft 40T'), QL.facts_of('Lorry 20ft 10T')))
# an earlier price is found under the words of the supplier that gave it
import cost_history as CH  # noqa: E402
import trip_requests as TR  # noqa: E402


def earlier(*L, o='Port Klang', d='Jakarta, Indonesia', mode='FCL'):
    return CH.normalise_sources(records=[{'id': 'r%d' % i, 'recordNo': 'Q2610-%02d' % i, 'supplier': s, 'mode': mode, 'direction': 'Export', 'project': 'PB0950', 'origin': o, 'destination': d, 'quoteDate': '2026-10-15', 'state': 'Expired',
                                          'lines': [{'type': t, 'rate': r, 'uom': u, 'currency': 'MYR', 'qty': 1}]} for i, (s, t, r, u) in enumerate(L)])


def got(h):
    return sorted((s['supplier'], p['rate']) for s in h['suppliers'] for p in s['points'])


E = earlier(('Alpha', 'Customs clearance', 250, 'SET'), ('Beta', 'Forwarding fee', 280, 'SET'), ('Gamma', 'K2 declaration', 230, 'SET'), ('Delta', 'Seal fee', 50, 'SET'))
h = TR.fee_history(E, 'Customs clearance', 'Port Klang', 'Jakarta, Indonesia', uom='SET', names=['Forwarding fee', 'K2 declaration'])
check('three words for one row, three earlier prices', got(h) == [('Alpha', 250.0), ('Beta', 280.0), ('Gamma', 230.0)], got(h))
h = TR.fee_history(E, 'Customs clearance', 'Port Klang', 'Jakarta, Indonesia', uom='SET')
check('no other words: only the fee itself', ('Gamma', 230.0) not in got(h) and ('Alpha', 250.0) in got(h), got(h))
E = earlier(('Alpha', 'Lorry 20ft 40T', 1900, 'TRIP'), ('Beta', '20ft lorry', 1850, 'TRIP'), ('Gamma', '40T lorry', 1950, 'TRIP'), ('Delta', 'Lorry 20ft 10T', 900, 'TRIP'), ('Eta', 'Low loader 45ft', 4000, 'TRIP'), o='Boilermech, Subang', d='Taiping, Perak', mode='Land')
h = TR.history(E, 'Boilermech, Subang', 'Taiping, Perak', 'Lorry 20ft 40T', fee='Lorry 20ft 40T', uom='TRIP', names=['20ft lorry', '40T lorry'])
check('20ft 40T, 20ft and 40T: one lorry; 10T and the low loader are not', got(h) == [('Alpha', 1900.0), ('Beta', 1850.0), ('Gamma', 1950.0)], got(h))
print(f'V1D52: {n - bad} passed, {bad} failed')
sys.exit(1 if bad else 0)
