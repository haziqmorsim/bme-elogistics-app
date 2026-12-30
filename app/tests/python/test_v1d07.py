"""1D07 · Quotations in Excel and PDF with every kind of table: what an Excel sheet shows (the currency in a cell's format, hidden columns
and sheets, formulas), a price for every lorry or size, two tables side by side, units × days, options, a charge in every column.
Synthetic workbooks only."""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
os.environ.pop('ANTHROPIC_API_KEY', None)
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


import sheet_cells as SC      # noqa: E402
import quote_text_read as Q      # noqa: E402
import supplier_document_import as sdi      # noqa: E402

# ── what a number format prints
for v, f, want in ((780.0, '[$USD] #,##0.00', 'USD 780.00'), (780.0, '"RM"#,##0.00', 'RM 780.00'), (780.5, '[$RM-43E]#,##0.00;[Red]-[$RM-43E]#,##0.00', 'RM 780.50'), (0.06, '0%', '6%'), (3.0, '0" days"', '3 days'),
                   (85.0, '"USD "0.00"/CBM"', 'USD 85.00 /CBM'), (1234.5, '#,##0.00', '1,234.50'), (0.0, '#,##0.00', '0.00'), (12, 'General', 12), ('text', '0%', 'text')):
    check('shown %r %s' % (v, f), SC.shown(v, f) == want, SC.shown(v, f))
check('a plain $ in a quotation in ringgit says nothing', SC.shown(5.0, '_("$"* #,##0.00_)', False) == '5.00')
cells = {(1, 1): 3.0, (1, 2): 250.0, (2, 1): 2.0, (2, 2): 100.0}
forms = {(1, 3): '=A1*B1', (2, 3): '=A2*B2', (3, 3): '=SUM(C1:C2)', (4, 3): '=ROUND(C3*6%,2)', (5, 3): '=C3+C4', (6, 3): '=C6', (7, 3): '=VLOOKUP(A1,B:C,2)', (8, 3): '=A1/0'}
run = lambda k: SC.worked_out(forms[k], 'S', lambda s, r, c: cells.get((r, c)), lambda s, r, c: forms.get((r, c)))
check('formulas saved without a result', [run(k) for k in ((1, 3), (3, 3), (4, 3), (5, 3))] == [750, 950, 57, 1007], [run(k) for k in list(forms)[:5]])
check('a formula that goes round, a lookup, a division by nothing', [run(k) for k in ((6, 3), (7, 3), (8, 3))] == [None] * 3)


def book(rows, more=None, **k):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    for r, row in enumerate(rows, 1):
        for c, v in enumerate(row, 1):
            if v is not None:
                fmt = None
                if isinstance(v, tuple):
                    v, fmt = v
                x = ws.cell(r, c, v)
                if fmt:
                    x.number_format = fmt
    if more:
        more(wb, ws)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


HEAD = [['EXAMPLE LOGISTICS SDN BHD'], ['Quotation No :', 'EX-26-118'], ['Date :', '15/12/2026'], ['From', 'Example Works'], ['To', 'Example Mill'], []]
END = [[], ['Payment term : 30 days'], ['Rates are subject to space.']]


def fees(rows, more=None, name='q.xlsx'):
    r = Q.read(book(HEAD + rows + END, more), name)['record']
    return r, [(l['type'], l['rate'], l['currency'], l['uom'], bool(l.get('alt'))) for l in r['lines']]


r, f = fees([['Description', 'Unit', 'Rate (RM)'], ['Haulage', 'per trip', 1200], ['Lashing', 'lot', 250]])
check('the plain table', f == [('Haulage', 1200, 'MYR', 'TRIP', False), ('Lashing', 250, 'MYR', 'LOT', False)], f)
check('labels in one cell, values in the next', (r['origin'], r['destination'], r['quoteRef'], r['quoteDate']) == ('Example Works', 'Example Mill', 'EX-26-118', '2026-12-15'), r)
check('terms under the table are terms, not the last fee', 'Payment term' in r['terms'], r['terms'])
r, f = fees([['Description', 'Unit', 'Rate'], ['Ocean freight', 'per container', (780, '[$USD] #,##0.00')], ['Haulage', 'per container', (650, '"RM"#,##0.00')]])
check('the currency is in the format', [(x[1], x[2]) for x in f] == [(780, 'USD'), (650, 'MYR')], f)


def hide(wb, ws):
    ws.column_dimensions['C'].hidden = True
    ws.row_dimensions[len(HEAD) + 3].hidden = True
    w = wb.create_sheet('Costing')
    w.sheet_state = 'hidden'
    w.append(['Description', 'Rate (RM)'])
    w.append(['Haulage', 900.0])


r, f = fees([['Description', 'Unit', 'Cost', 'Rate (RM)', 'Amount (RM)'], ['Haulage', 'per trip', 900, 1200, 1200], ['Not quoted', 'lot', 90, 99, 99], ['Lashing', 'lot', 200, 250, 250], ['TOTAL', None, None, None, 1450]], hide)
check('hidden rows, columns and sheets are not read', [x[:2] for x in f] == [('Haulage', 1200), ('Lashing', 250)] and r['quotedTotal'] == {'total': 1450}, (f, r['quotedTotal']))
r, f = fees([['Description', 'Qty', 'Rate (RM)', 'Amount (RM)'], ['Haulage', 2, 1200, '=B8*C8'], ['Lashing', 1, 250, '=B9*C9'], ['Total', None, None, '=SUM(D8:D9)']])
check('formulas are worked out', r['quotedTotal'] == {'total': 2650} and r['check']['ok'], (f, r['quotedTotal']))

r, f = fees([['From', 'To', '3 ton lorry', '10 ton lorry'], ['Example Works', 'Example Mill', 450, 980], ['Example Works', 'Example Port', 300, 760]])
check('a price for every trip and lorry', [x[:2] for x in f] == [('3 ton lorry', 450), ('10 ton lorry', 980), ('3 ton lorry to Example Port', 300), ('10 ton lorry to Example Port', 760)]
      and (r['origin'], r['destination']) == ('Example Works', 'Example Mill')      # 1D45: the first place is the trip of the paper, the others say where they go
      and [x[4] for x in f] == [False, True, True, True] and {x[3] for x in f} == {'TRIP'}, f)
r, f = fees([['Description', 'Rate (RM)', None, 'Unit'], [None, "20'GP", "40'HC", None], ['THC', 520, 780, 'per container'], ['Seal', 25, 25, 'per container']])
check('sizes under one heading on two lines', [x[1] for x in f if x[0].startswith('THC')] == [520, 780], f)
r, f = fees([['Destination', '+45kg', '+100kg'], ['Example City', 12.5, 11], ['Example Bay', 14, 13]])
check('weight breaks', [x[1] for x in f] == [12.5, 11, 14, 13] and {x[3] for x in f} == {'KG'}, f)
r, f = fees([['ORIGIN CHARGES', None, None, 'DESTINATION CHARGES'], ['Description', 'RM', None, 'Description', 'RM'], ['THC', 550, None, 'D/O fee', 180], ['EDI fee', 35, None, 'Unstuffing', 420]])
check('two tables side by side', [x[1] for x in f] == [550, 35, 180, 420], f)
r, f = fees([['Item', 'No. of Unit', 'No. of Days', 'Rate/Day (RM)', 'Amount (RM)'], ['Mobile crane', 2, 3, 1800, 10800], ['Supervisor', 1, 3, 350, 1050], ['TOTAL', None, None, None, 11850]])
check('units × days', [(l['qty'], l['uom']) for l in r['lines']] == [(6, 'DAY'), (3, 'DAY')] and r['check']['ok'], r['lines'])
r, f = fees([['Description', 'USD/CBM', 'MYR/CBM'], ['Ocean freight', 38, None], ['CFS charges', None, 42]])
check('a column for each currency', [x[1:4] for x in f] == [(38, 'USD', 'CBM'), (42, 'MYR', 'CBM')], f)
r, f = fees([['OPTION A - by trailer'], ['Description', 'Amount (RM)'], ['Haulage', 1200], ['Lashing', 250], ['Total', 1450], [], ['OPTION B - by sea'], ['Description', 'Amount (RM)'], ['Freight', 900], ['Local charges', 300], ['Total', 1200]])
check('two options: the first counts, with its own total', [x[4] for x in f] == [False, False, True, True] and r['quotedTotal'] == {'total': 1450}, (f, r['quotedTotal']))
r, f = fees([['Description', 'Option 1', 'Option 2'], ['Haulage', 1200, 1400], ['Lashing', 250, 200]])
check('options in columns', [(x[1], x[4]) for x in f] == [(1200, False), (250, False), (1400, True), (200, True)], f)
r, f = fees([['Crane Capacity', 'Rate per day (8 hrs)', 'Overtime per hour', 'Mobilisation'], ['25 ton', 900, 180, 500], ['50 ton', 1600, 260, 800]])
check('a charge in every column', [(x[1], x[3], x[4]) for x in f] == [(900, 'DAY', False), (180, 'HOUR', False), (500, f[2][3], False), (1600, 'DAY', True), (260, 'HOUR', True), (800, f[5][3], True)], f)
r, f = fees([['No', 'Description', 'Unit', 'Rate (RM)'], [1, 'Crane rental'], [None, '- 25 ton', 'per day', 900], [None, '- 50 ton', 'per day', 1600]])
check('prices under a name of their own', [x[0] for x in f] == ['Crane rental — 25 ton', 'Crane rental — 50 ton'] and [x[4] for x in f] == [False, True], f)
r, f = fees([['Description', 'Qty', 'Unit Price', 'Amount', 'SST 6%', 'Total (RM)'], ['Haulage', 1, 1000, 1000, 60, 1060], ['Lashing', 2, 100, 200, 12, 212], ['Total', None, None, 1200, 72, 1272]])
check('amount, tax and total columns', [x[1] for x in f] == [1000, 100] and r['quotedTotal'] == {'before': 1200, 'sst': 72, 'total': 1272}, (f, r['quotedTotal']))
r, f = fees([['Description', 'Rate per trip (RM)', 'Remarks'], ['Haulage', 1200, 'subject to 6% SST'], ['Permit', 150, None]])
check('the unit in the heading; a remark with per cent', [x[1::2] for x in f] == [(1200, 'TRIP'), (150, 'TRIP')], f)
r, f = fees([['RM', 'Per', 'Charge Description'], [320.5, 'trip', 'Haulage'], [95, 'set', 'Permit']])
check('the price first, its name last', [x[:2] for x in f] == [('Haulage', 320.5), ('Permit', 95)], f)
r, f = fees([['Charges', 'Rate (RM)', 'Unit'], ['Haulage', 1200, 'per trip'], [], ['SAILING SCHEDULE'], ['Vessel', 'Voyage', 'ETD', 'ETA'], ['EXAMPLE STAR', '118E', '18 Dec 2026', '24 Dec 2026']])
check('a sailing schedule is no fee', [x[1] for x in f] == [1200], f)

# ── files that do not open say why
for data, name, word in ((b'PK\x03\x04garbage', 'a.xlsx', 'damaged'), (b'%PDF-1.4 broken', 'a.pdf', 'damaged'), (b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'\0' * 600 + 'EncryptedPackage'.encode('utf-16-le'), 'a.xlsx', 'password')):
    try:
        sdi.extract(data, name, store=False, with_pages=True)
        check(name + ' ' + word, False, 'opened')
    except ValueError as exc:
        check(name + ' ' + word, word in str(exc), exc)

# ── a scan: a price printed without cents is not divided by a hundred
import page_words as W      # noqa: E402
row = lambda y, t, a, b: {'y': y, 'cells': [{'t': 'Fee', 'x0': 50, 'x1': 80}, {'t': t, 'x0': a, 'x1': b}]}
ln = [row(10, '255.00', 330, 359), row(25, '430', 343, 359), row(40, '310.00', 330, 359), row(55, '545.00', 330, 359)]
W.lost_points(ln)
check('430 stays 430', ln[1]['cells'][1]['t'] == '430', ln[1])
ln = [row(10, '255.00', 330, 359), row(25, '43000', 330, 359), row(40, '310.00', 330, 359), row(55, '545.00', 330, 359)]
W.lost_points(ln)
check('43000 with the room of a point is 430.00', ln[1]['cells'][1]['t'] == '430.00', ln[1])

wb = open(os.path.join(ROOT, 'web/quotation_workbench.js'), encoding='utf-8').read()
check('the workbench compares the two readings', 'function qaServerBetter(' in wb and wb.count('qaServerBetter(') >= 3)
for f_ in ('backend/quote_grid.py', 'backend/sheet_cells.py', 'backend/quote_text_read.py'):
    check(f_ + ' is in English', not re.search('[\u4e00-\u9fff]', open(os.path.join(ROOT, f_), encoding='utf-8').read()))

print('1D07: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
