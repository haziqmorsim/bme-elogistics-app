"""V157A regression tests: LCL 2026 workbook -> 59 quotations, 6-supplier limit, workbook import.

Run:  python RUN_ALL_TESTS.py
      (set BM_V157A_DB_TESTS=1 to also run the database import tests against a TEST database)
"""
import copy, hashlib, io, json, os, re, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '←', str(info)[:300])


import lcl2026_convert as conv
import quotation_board as board
import quotation_templates as qt

XLSX = 'quotation_source_evidence/LCL_Sea_Freight_Year_2026.xlsx'
payload = json.load(open('data/quotation_lcl2026_payloads.json', encoding='utf-8'))
raw = open(XLSX, 'rb').read()

# 1. payload = fresh conversion of the original workbook (nothing edited by hand)
fresh = conv.convert_bytes(raw)
check('payload sha256 = workbook', payload['sha256'] == hashlib.sha256(raw).hexdigest())
check('payload equals a fresh conversion', json.dumps(fresh['documents'], sort_keys=True) == json.dumps(payload['documents'], sort_keys=True))
check('59 sheets -> 59 quotations', payload['sheetCount'] == 59 and len(payload['documents']) == 59)
import openpyxl
names = openpyxl.load_workbook(io.BytesIO(raw), read_only=True).sheetnames
check('every sheet converted, in order', [d['excelSource']['sheet'] for d in payload['documents']] == names)
check('1192 fee lines', sum(len(s['rows']) for d in payload['documents'] for s in d['sections']) == 1192)

# 2. every quotation passes the server validation; stable unique IDs and keys
ids, keys = set(), set()
for d in payload['documents']:
    try:
        board.validate(copy.deepcopy(d))
    except ValueError as exc:
        check('validate ' + d['excelSource']['sheet'], False, exc)
    ids.add(d['id']); keys.add(d['meta']['sourceImportKey'])
    check('excel line rounding ' + d['id'][:8], d['meta'].get('lineRounding') == 'excel')
check('unique ids', len(ids) == 59)
check('unique source keys', len(keys) == 59 and all(k.startswith('LCL2026:') for k in keys))
check('5-supplier sheets kept whole', sorted(d['excelSource']['sheet'] for d in payload['documents'] if len(d['suppliers']) == 5)
      == sorted(['LCL - Miri ST6638', 'LCL - Miri ST6687', 'LCL - Bintulu ST6654', 'LCL - Sibu ST6494']),
      [d['excelSource']['sheet'] for d in payload['documents'] if len(d['suppliers']) == 5])

# 3. totals = Excel totals (same arithmetic as the app: full precision, rounded once)
def amount(v):
    m = re.search(r'-?\d[\d,]*\.?\d*', str(v or ''))
    return float(m.group().replace(',', '')) if m else None

known = {('LCL Surabaya MP0703T', 'ENSIGN LOGISTICS'), ('LCL Surabaya MP0703T (2)', 'ENSIGN LOGISTICS'),
         ('ST6935', 'FM GLOBAL'), ('ST6961', 'FTL')}
mism = []
for d in payload['documents']:
    rec = {r['supplier']: r for r in d['excelSource']['reconciliation']}
    for s in d['suppliers']:
        sub = 0.0
        for sec in d['sections']:
            for r in sec['rows']:
                b = r['bids'].get(s['id']) or {}
                if b.get('notApplicable') or not str(b.get('rate', '')).strip():
                    continue
                sub += amount(b['rate']) * float(b['qty']) * float(b.get('fx') or 1)
        gross = round(max(0.0, sub - float(s.get('discount') or 0)) + float(s.get('sstAmount') or 0) + 1e-9, 2)
        x = rec[s['name']]
        if x['excelTotal'] is not None and abs(gross - x['excelTotal']) >= 0.005 and (d['excelSource']['sheet'], s['name']) not in known:
            mism.append((d['excelSource']['sheet'], s['name'], gross, x['excelTotal']))
        if abs(gross - x['quotationTotal']) >= 0.005:
            mism.append(('recon', d['excelSource']['sheet'], s['name'], gross, x['quotationTotal']))
check('every supplier total equals the Excel total (except 4 noted Excel errors)', not mism, mism)
flagged = {(d['excelSource']['sheet'], r['supplier']) for d in payload['documents'] for r in d['excelSource']['reconciliation'] if not r['match']}
check('exactly the 4 Excel inconsistencies are flagged', flagged == known, flagged)
check('flagged sheets carry a Check: note', all('Check:' in d['meta']['notes'] for d in payload['documents'] if any(not r['match'] for r in d['excelSource']['reconciliation'])))

# 4. nothing lost: every non-empty cell kept, every typed value visible somewhere in the quotation
cells = sum(len(d['excelSource']['cells']) for d in payload['documents'])
wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
excel_cells = sum(1 for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value not in (None, ''))
check('every non-empty Excel cell stored with the quotation', cells == excel_cells, (cells, excel_cells))
check('fee names are one line, details hold the rest', all('\n' not in r['name'] for d in payload['documents'] for s in d['sections'] for r in s['rows']))

# 5. supplier limit is now 6 everywhere
doc = copy.deepcopy(payload['documents'][0])
base = doc['suppliers'][0]
for n, ok in ((6, True), (7, False)):
    d2 = copy.deepcopy(doc)
    d2['suppliers'] = [dict(base, id=f's{i}', name=f'S{i}') for i in range(n)]
    for sec in d2['sections']:
        for r in sec['rows']:
            r['bids'] = {}
    try:
        board.validate(d2); res = True
    except ValueError:
        res = False
    check(f'validate {n} suppliers -> {ok}', res == ok)
import quotation_excel_export as qx
five = [d for d in payload['documents'] if len(d['suppliers']) == 5][0]
try:
    blob = qx.make_excel(five)
    check('Excel export works with 5 suppliers', isinstance(blob, (bytes, bytearray)) and blob[:2] == b'PK')
except Exception as exc:
    check('Excel export works with 5 suppliers', False, exc)

# 6. templates: LCL / courier / truck tags and MEI SUN = MEISUN
tags = {}
for d in payload['documents']:
    for t in qt.summarize(d['id'], '1', d)['equipment']:
        tags[t] = tags.get(t, 0) + 1
check('LCL tag on the LCL sheets', tags.get('LCL', 0) >= 50, tags)
check('Courier and truck tags (1C37: the vehicle itself, else “Land transport”)', tags.get('Courier') == 2 and sum(n for k, n in tags.items() if k == 'Land transport' or re.search(r'\d(T|ft)\b|low loader|crane|trailer', k)) >= 4, tags)

# 7. workbook import of other files reports instead of failing
other = conv.convert_bytes(open('quotation_source_evidence/PB0932_original.xlsx', 'rb').read(), 'PB0932_original.xlsx')
check('non-comparison sheet is reported, not fatal', any('error' in r for r in other['report']) and other['sheetCount'] == 1)
check('other workbook gets its own key', other['documents'][0]['meta']['sourceImportKey'].startswith('XLSX:PB0932_original.xlsx:'))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quotation_lcl2026_import as imp
    import quotation_workbook_import as wbi
    st = imp.status()
    r1 = imp.run()
    r2 = imp.run()
    check('import creates the missing ones, then nothing', r2['ok'] and not r2['created'] and imp.status()['missing'] == 0, (st, len(r1.get('created', []))))
    with board._connect() as c:
        admin = c.execute("SELECT id, username, display_name, role FROM bm_users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()
    user = {'id': admin[0], 'username': admin[1], 'displayName': admin[2], 'role': admin[3]}
    pv = wbi.preview(raw, 'LCL_Sea_Freight_Year_2026.xlsx', user)
    check('workbook preview: all exist', pv['counts'].get('exists') == 59, pv['counts'])
    try:
        wbi.commit(pv['token'], [s['sheet'] for s in pv['sheets']], user)
        res = wbi.commit(pv['token'], ['x'], user)
        check('token is single use', False, res)
    except ValueError:
        check('token is single use', True)
    try:
        wbi.commit('nope', ['a'], user); check('bad token rejected', False)
    except ValueError:
        check('bad token rejected', True)

print(f'\nV157A PYTHON TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
