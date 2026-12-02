"""V157B regression tests: equipment written as "2 x 20GP", sheet choice, FCL workbooks.

Run:  python RUN_ALL_TESTS.py
      (BM_V157A_DB_TESTS=1 also runs the one-time equipment update against a TEST database)
"""
import copy, json, os, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '←', str(info)[:300])


import equipment_text as et
import lcl2026_convert as conv
import quotation_board as board
import quotation_excel_import as qx

cases = {
    ' 6 X 20FT GP, 1 x 20ft  DG,   ': [('6', '20GP'), ('1', '20GP DG')],
    '22 X 40FT HQ  ,   5 X 40FT FR': [('22', '40HC'), ('5', '40FR')],
    '1 X 40FT OT': [('1', '40OT')], '3 X 40FT FR , 1 X 20FT FR': [('3', '40FR'), ('1', '20FR')],
    '2 x 20GP': [('2', '20GP')], '2x40HC': [('2', '40HC')], '1 x 40HCDG': [('1', '40HC DG')],
    "2 X 20' GP DG": [('2', '20GP DG')], '3 x Low loader': [('3', 'Low loader')], '2 x flat rack 40ft': [('2', '40FR')],
    "10 x 40'HC & 2 x 20GP": [('10', '40HC'), ('2', '20GP')], '1 case': [], '1 x 40ft': [('1', '40FT')],
    '2 x 20GP, 3 x 20GP': [('5', '20GP')],
}
for text, want in cases.items():
    got = [(p['qty'], p['type']) for p in et.parse_plan(text)]
    check('plan ' + text.strip(), got == want, got)
check('normalize 40HQ', et.normalize_type('40HQ') == '40HC')
check('normalize keeps LCL', et.normalize_type('LCL') == 'LCL')

# FCL workbooks: header equipment goes to each supplier; totals = Excel
src = 'quotation_source_evidence/'
pb42 = qx.parse(open(src + 'PB0942_original.xlsx', 'rb').read())
check('PB0942 CNC plan', pb42['equipment'][0] == [{'qty': '6', 'type': '20GP'}, {'qty': '1', 'type': '20GP DG'}, {'qty': '22', 'type': '40HC'}, {'qty': '5', 'type': '40FR'}], pb42['equipment'][0])
check('PB0942 UNIMAJU plan (its own columns)', [p['qty'] + 'x' + p['type'] for p in pb42['equipment'][2]] == ['1x20GP DG', '28x40HC', '1x40OT', '3x40FR', '1x20FR'], pb42['equipment'][2])
check('PB0942 totals still reconcile', all(t['reconciled'] for t in pb42['totals']))
pb31 = qx.parse(open(src + 'PB0931_original.xlsx', 'rb').read())
check('PB0931 conventional vessel plan', pb31['equipment'][0] == [{'qty': '1', 'type': 'Conventional Vessel / barge (248 PACAKAGES)'}], pb31['equipment'][0])

# editor import: choose any sheet of a many-sheet workbook
lcl = open(src + 'LCL_Sea_Freight_Year_2026.xlsx', 'rb').read()
first = qx.parse(lcl)
check('sheet list has all 59 sheets', len(first['sheetList']) == 59, len(first['sheetList']))
pick = qx.parse(lcl, 'ST6961')
check('chosen sheet is returned', pick['sheet'] == 'ST6961')
check('chosen sheet: Excel totals (FTL Excel error flagged)', [(t['computed'], t['reconciled']) for t in pick['totals']] == [(1220.0, False), (2590.9, True), (2332.62, True)], pick['totals'])
check('chosen sheet: discount + equipment', pick['discount'][0] == '174.48' and pick['equipment'][0][0]['type'].startswith('LCL'), (pick['discount'], pick['equipment']))
try:
    qx.parse(lcl, 'NO SUCH SHEET'); check('unknown sheet rejected', False)
except ValueError:
    check('unknown sheet rejected', True)

# whole-workbook import reads FCL sheets too
for name, want in (('PB0931', [305911.6, 267431.8, 299164.8]), ('PB0942', [1197894.5, 0.0, 1174784.82])):
    out = conv.convert(src + name + '_original.xlsx', name + '_original.xlsx')
    d = out['documents'][0]
    board.validate(copy.deepcopy(d))
    rec = d['excelSource']['reconciliation']
    check(name + ' workbook import totals = Excel', [x['quotationTotal'] for x in rec] == want and all(x['match'] and x['excelTotal'] is not None for x in rec), rec)
    check(name + ' equipment plan filled', all(s['equipmentPlan'] for s in d['suppliers'] if s['name'] != 'CLS' or name != 'PB0942'), [s['equipmentPlan'] for s in d['suppliers']])

# LCL payload: every supplier now has QTY + type
payload = json.load(open('data/quotation_lcl2026_payloads.json', encoding='utf-8'))
plans = [s['equipmentPlan'] for d in payload['documents'] for s in d['suppliers']]
check('LCL plans have QTY + type', all(p and all(x['qty'] and x['type'] for x in p) for p in plans))
check('mode + shared quantity', {'qty': '1', 'type': 'LCL (1 case)'} in [x for p in plans for x in p])
check('no-mode sheet uses the quantity line', [{'qty': '15', 'type': 'packages'}] in plans)

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quotation_lcl2026_import as imp
    print('equipment update (one time):', len(imp.update_equipment_plans()))
    check('equipment update runs once', imp.update_equipment_plans() == [])

print(f'\nV157B PYTHON TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
