"""V163A tests: faster Duplicate / save, standard scenarios, slimmer library, presets.

Offline part always runs. The database part creates and deletes test quotations, so it only
runs against a TEST database:  set BM_V157A_DB_TESTS=1  (never on the live Supabase).
"""
import copy, json, os, re, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


import quotation_board as board
import quotation_templates as qt

src = open('backend/quotation_board.py', encoding='utf-8').read()
body = src[src.index('def _assign_missing_numbers'):src.index('QUOTATION_NUMBER_PATTERN')]
check('numbering reads Q-numbers, not every payload', "SELECT id,payload FROM quotation_documents ORDER BY" not in body
      and "payload::jsonb->>'quotationNumber'" in body)
check('get_doc can skip the stored Excel cells', "(payload::jsonb - 'excelSource')::text" in src)
check('save keeps stored Excel cells when the editor omits them', "doc['excelSource']=old['excelSource']" in src)
check('library list ships only project / destination / customer of meta', "'meta', q.p->'meta'," not in src)
server = open('server.py', encoding='utf-8').read()
check('duplicate endpoint', '/duplicate' in server and 'duplicate_doc' in server)
check('save permission uses status only', 'quotation_board.get_status(' in server)
check('scenario endpoint', '/api/quotation-board/scenarios' in server)
js = open('web/quotation_workbench.js', encoding='utf-8').read()
check('library Duplicate uses the server copy and shows progress', "/duplicate',{method:'POST'}" in js and 'Duplicating…' in js)
check('grand total rows under the table', 'xl-foot' in js and 'function updateGrandTotals' in js)
check('scenario starter', 'function qsQty' in js and "api('/scenarios')" in js)

# presets ignore numbers typed in the UOM column
d = {'sections': [{'id': 's', 'name': 'Fees', 'rows': [{'name': 'A', 'bids': {'x': {'uom': '0.08'}, 'y': {'uom': 'CBM'}}}]}]}
values = board._preset_values(d)
check('preset values read', any(v == 'CBM' for v in values.values()))
check('numbers typed as UOM are not kept as UOM presets', "re.fullmatch(r'[\\d.,%\\s]+', value)" in src)

# scenario rules
rules = {k: rule for k, _, _, rule in qt.SCENARIOS}
check('FCL rule', rules['fcl']({'40HC'}) and not rules['fcl']({'LCL'}))
check('DG rule', rules['dg']({'20GP DG'}) and not rules['dg']({'20GP'}))
check('OOG rule', rules['oog']({'40FR'}) and rules['oog']({'40OT'}))
check('LCL rule', rules['lcl']({'LCL'}))
sk = qt._skeleton([{'name': 'Ocean', 'rows': [{'name': 'Ocean Freight\nfrom PKL', 'bids': {'a': {'rate': '10', 'qty': '2', 'uom': '40HC'}, 'b': {'uom': '0.5'}}}]}], {'a', 'b'})
check('skeleton keeps first line, UOM, QTY', sk and sk[0]['name'] == 'Ocean Freight' and sk[0]['uom'] == '40HC' and sk[0]['qty'] == '2' and sk[0]['quoted'] == 1, sk)

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    with board._connect() as c:
        admin = c.execute("SELECT id, username, display_name, role FROM bm_users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()
    user = {'id': admin[0], 'username': admin[1], 'displayName': admin[2], 'role': admin[3]}
    docs = board.list_docs()
    base = next(x for x in docs if x['suppliers'] >= 2)
    full = board.get_doc(base['id'])
    lean = board.get_doc(base['id'], include_source=False)
    check('lean copy has no Excel cells', 'excelSource' not in lean)
    check('lean copy keeps fees', json.dumps(lean['sections']) == json.dumps(full['sections']))
    check('status helper', board.get_status(base['id']) == board.current_status(full))
    r = board.duplicate_doc(base['id'], actor=user)
    dup = board.get_doc(r['id'])
    check('duplicate gets a new Q-number', re.fullmatch(r'Q-\d+', r['quotationNumber']) and r['quotationNumber'] != full['quotationNumber'])
    check('duplicate is Preparing and named Copy', dup['managementDecision']['status'] == 'Preparing' and dup['meta']['project'].endswith(' - Copy'))
    check('duplicate keeps fees and suppliers', json.dumps(dup['sections']) == json.dumps(full['sections']) and [s['name'] for s in dup['suppliers']] == [s['name'] for s in full['suppliers']])
    check('duplicate drops source key / Excel cells', 'excelSource' not in dup and 'sourceImportKey' not in dup['meta'])
    if 'excelSource' in full:
        lean['meta']['customer'] = 'V163A test'
        board.save_doc(lean, actor=user)
        check('saving the lean copy keeps the Excel cells', 'excelSource' in board.get_doc(base['id']))
    one = next(iter(board.list_docs()))
    check('list summary keys', {'project', 'destination', 'customer', 'quotationNumber', 'status'} <= set(one))
    sc = qt.scenario_index()['scenarios']
    check('scenarios learned from saved quotations', sc and all(s['sections'] and (s['count'] >= 1 or s['key'] == 'local') for s in sc), [s['key'] for s in sc])
    board.delete_doc(r['id'], actor=user)

print(f'\nV163A PYTHON TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
