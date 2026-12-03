"""1C40 · The Excel transport register keeps the same trips on two sheets; a trip is counted once (Journey, Insights,
the history check and Ask AI all read the register through land_analysis.records_for_assistant). Synthetic rows."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
import land_analysis as land  # noqa: E402
import unified_excel  # noqa: E402

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:300])


def row(sheet, n, do, inv='INV-1', rm=1700, date='2026-08-28', status='SUGGESTED', **extra):
    return {'source_sheet': sheet, 'source_row': n, 'row_key': '%s-%d' % (sheet, n), 'do_no': do, 'invoice_no': inv, 'invoice_rm': rm,
            'delivery_date': date, 'classification_status': status, 'origin_company': 'Example Factory', 'destination_company': 'Example Mill',
            'origin': 'TOWN A', 'destination': 'STATE B', 'supplier': 'Example Haulage', 'invoice_date': '2026-09-02', **extra}


D, A = 'Analysis (DAILY UPDATE )', 'Analysis'
rows = [row(D, 7, 'A15895'), row(A, 161, 'A15895'),                       # one trip on both sheets
        row(D, 8, 'A15896'),                                               # only on the daily sheet
        row(A, 162, 'A99999'),                                             # only on the old sheet
        row(D, 19, 'A15909'), row(D, 474, 'A15909'), row(A, 170, 'A15909'),  # twice on one sheet, once on the other
        row(D, 30, 'A15950', status='SUGGESTED'), row(A, 180, 'A15950', status='CONFIRMED'),  # a confirmed copy wins a tie
        row(D, 40, 'A16000', rm=900), row(A, 190, 'A16000', rm=950),       # different amounts: two charges
        row(D, 50, '', inv='INV-2'), row(A, 200, '', inv='INV-2'),        # no delivery order: never merged
        row(D, 60, 'A17000', fee_description='Toll charges'), row(A, 210, 'A17000', fee_description='Toll charges')]  # fee lines: not trips
out = land.one_row_per_trip([dict(r) for r in rows])
key = lambda r: (r['source_sheet'], r['source_row'])
kept = {key(r) for r in out}
check('a trip on both sheets is kept once (the daily update sheet)', (D, 7) in kept and (A, 161) not in kept)
check('… and says where its copy was', next(r for r in out if key(r) == (D, 7))['also_in'] == [{'sheet': A, 'row': 161, 'row_key': A + '-161'}])
check('rows on one sheet only are kept', (D, 8) in kept and (A, 162) in kept)
check('a trip entered twice on one sheet stays twice; its copy on the other sheet goes', (D, 19) in kept and (D, 474) in kept and (A, 170) not in kept)
check('a confirmed classification is the copy kept', (A, 180) in kept and (D, 30) not in kept)
check('different amounts are two charges', (D, 40) in kept and (A, 190) in kept)
check('without a delivery order nothing is merged', (D, 50) in kept and (A, 200) in kept)
check('fee lines of the fee register are not trips', (D, 60) in kept and (A, 210) in kept)
check('nothing else removed', len(out) == len(rows) - 3, len(out))
fee = unified_excel.to_fee(dict(next(r for r in out if key(r) == (D, 7)), source_row=7, row_key='x'))
check('the fee record says the copy was counted once', 'counted once' in fee['auditNote'] and 'Analysis row 161' in fee['auditNote'], fee['auditNote'])
check('… and keeps the id its copy had (an edit or archive made on the copy still finds the trip)', fee['aliasIds'] == [unified_excel.record_id(A, A + '-161')], fee.get('aliasIds'))
page = open(APP / 'web' / 'index.html', encoding='utf-8').read()
check('the page applies an edit made on a copy to the trip, and keeps a trip one of whose copies was archived',
      'BM_ALIAS.get(id)' in page and 'aliasIds.some(a=>!archived[a])' in page)
check('the generated file is marked, an older one is made again at start', unified_excel.GENERATION in open(APP / 'backend' / 'unified_excel.py', encoding='utf-8').read()
      and "not unified_excel.is_current(WEB/'excel_unified_records.js')" in open(APP / 'server.py', encoding='utf-8').read())
print('V1C40 EXCEL TRIP TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
