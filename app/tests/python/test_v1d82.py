"""1D82 · A job saved as Excel: an SST that came as an amount stands there as an amount, without a base and a per cent that were never said; and the file comes back the same.
Synthetic data only."""
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, str(info)[:400])


import openpyxl                                  # noqa: E402
import quotation_excel_export as qx              # noqa: E402
import quotation_own_export as own               # noqa: E402

S = [({'sstAmount': '301.60', 'sstPercent': '0'}, None, 'as quoted', 301.60, 'an amount, no per cent'),
     ({'sstAmount': '80', 'sstPercent': '8', 'sstCalcBase': '1000'}, 1000, 8, 80, 'a base and a per cent that give the amount'),
     ({'sstAmount': '75', 'sstPercent': '8', 'sstCalcBase': '1000'}, 1000, 8, 75, 'an amount typed over them'),
     ({'sstAmount': '0', 'sstPercent': '0'}, 'net', 0, 0, 'no SST'),
     ({'sstAmount': '301.60'}, None, 'as quoted', 301.60, 'an amount alone'),
     ({'tax': '6', 'taxBasis': 'net', 'sstAmount': ''}, 'net', 6, 'sum', 'a per cent of the total')]
doc = {'quotationNumber': 'J2701-01', 'meta': {'project': 'PB0981', 'customer': 'Example Mill', 'origin': 'Boilermech, Subang', 'destination': 'Jakarta, Indonesia', 'date': '2027-01-02'},
       'suppliers': [{'id': 's%d' % i, 'name': 'Supplier %d Example' % (i + 1), 'discount': '0', **x[0]} for i, x in enumerate(S)],
       'sections': [{'id': 'a', 'name': 'Freight', 'rows': [{'id': 'r1', 'description': 'Ocean freight 40HC', 'bids': {'s%d' % i: {'rate': '2550', 'qty': '2', 'uom': 'CONT', 'fx': '1'} for i in range(len(S))}}]}]}
raw = qx.make_excel(doc)
raw = raw.getvalue() if hasattr(raw, 'getvalue') else raw
ws = openpyxl.load_workbook(io.BytesIO(raw)).worksheets[0]
at = {str(ws.cell(r, 1).value or ''): r for r in range(1, ws.max_row + 1)}
for i, (_x, base, pct, amount, what) in enumerate(S):
    col = 10 + 6 * i
    b, p, a = (ws.cell(at[k], col).value for k in ('SST BASE (MYR)', 'SST (%)', 'SST AMOUNT (MYR)'))
    check(what + ': the base', (b is None) if base is None else (str(b).startswith('=') if base == 'net' else b == base), b)
    check(what + ': the per cent', p == pct, p)
    check(what + ': the amount', str(a).startswith('=') if amount == 'sum' else abs((a or 0) - amount) < .001, a)
# and back again: the same SST in the job
back = own.read(openpyxl.load_workbook(io.BytesIO(raw)).worksheets[0], openpyxl.load_workbook(io.BytesIO(raw)).worksheets[0], 'x.xlsx')
d = back[0] if back else {}
d = d.get('quotation') or d
got = [(s.get('sstAmount'), s.get('tax')) for s in d.get('suppliers') or []]
check('the file comes back with the same SST amounts', [float(g[0] or 0) for g in got[:5]] == [301.6, 80, 75, 0, 301.6], got)
check('… and a per cent of the total stays one', got and got[5][0] in ('', None) and float(got[5][1] or 0) == 6, got)
# a load plan that is saved keeps where every stack stands
import packing_advice as adv                     # noqa: E402

g = {'type': 'c40h', 'keys': ['0:0:A', '1:0:B', '2:0:C'], 'on': [-1, 0, -1], 'pos': [[0, 0, 0], [2230, 15, 5]]}
check('where the stacks stand is kept', adv.clean({'groups': [g]})['groups'] == [g], adv.clean({'groups': [g]})['groups'])
for bad in ([[0, 0, 0]], [[0, 0, 0], [1, 'x', 0]], [[0, 0, 0], [2230, 15]], [[0, 0, 0], [10 ** 9, 0, 0]], 'x'):
    check('positions that are none are left out: %s' % str(bad)[:40], adv.clean({'groups': [{**g, 'pos': bad}]})['groups'] == [{k: v for k, v in g.items() if k != 'pos'}])
check('what was left out is kept with the plan', adv.clean({'groups': [g], 'left': ['9:0:Z', '', 7]})['left'] in (['9:0:Z'], ['9:0:Z', '7']), adv.clean({'groups': [g], 'left': ['9:0:Z', '', 7]})['left'])
check('a plan of before, without them, is taken as it is', adv.clean({'groups': [{k: v for k, v in g.items() if k in ('type', 'keys')}]})['groups'] == [{'type': 'c40h', 'keys': g['keys']}])
print('V1D82 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
