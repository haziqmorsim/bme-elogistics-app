"""1C23: Historical Price Check and price hints stay quick on a remote database.
· land_analysis.records() read the classification of every row with 1–2 queries per row (1,005 rows ≈ 2,000 round
  trips — minutes on Supabase). Now one query; the result must stay exactly the same.
· the Excel land register for History is read in two queries, kept in memory, warmed at start-up, refreshed in the
  background, and read again after an import / classification change.
· the price-hint sources are reloaded only when a small signature query shows a change.
Database checks run only with BM_V157A_DB_TESTS=1 (TEST database). Synthetic data only."""
import os, re, json, time, subprocess
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


def read(f):
    return open(f, encoding='utf-8').read()


land_src, srv, wb = read('backend/land_analysis.py'), read('server.py'), read('web/quotation_workbench.js')
rec = land_src.split('def records(root,sheet=None')[1].split('\ndef ')[0]
check('records(): no query per row', 'WHERE sheet=? AND row_key=?' not in rec and 'FROM land_service_classifications' in rec)
check('History reads the register in two queries', 'land.records_for_assistant(ROOT)' in srv.split('def _load_excel_land')[1].split('\ndef ')[0])
check('History never waits for a refresh', 'excel_land_changed()' in srv.split('def _excel_land_rows')[1].split('\ndef ')[0])
check('register warmed at start-up (PC)', "_threading.Thread(target=_excel_land_rows,name='bm-excel-land-warm',daemon=True).start()" in srv)
check('read again after a classification change and an import', srv.count('excel_land_changed()') >= 4)
check('price-hint sources reloaded only on change', 'sig=_cost_history_signature()' in srv and 'def _cost_history_signature' in srv)
check('Journey posting clears the signature too', "_COST_HISTORY_CACHE['at']=0;_COST_HISTORY_CACHE['sig']=None" in srv)
check('browser: 60 s limit, elapsed seconds, no double click', 'setTimeout(()=>ctl.abort(),60000)' in wb and 'checkHistoricalPrice.busy' in wb and "Math.round((Date.now()-started)/1000)+' s'" in wb)
check('History can be used on a locked (finalized / waiting) quotation', "el.disabled=locked&&!el.closest('#historyPricePanel')" in wb)
check('browser: clear message when the database does not answer', 'did not answer within 60 s' in wb)
r = subprocess.run(['node', '--check', 'web/quotation_workbench.js'], capture_output=True, text=True)
check('quotation_workbench.js parses', r.returncode == 0, r.stderr)

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import psycopg
    import land_analysis as land
    root = os.getcwd()
    con = land._connect(root)
    try:
        before = con.execute('SELECT COUNT(*) FROM land_records WHERE active=1').fetchone()[0]
    finally:
        con.close()
    if before < 3:
        print('SKIP land checks (fewer than 3 land rows in the TEST database)')
    else:
        count = {'n': 0}
        orig = psycopg.Cursor.execute

        def counting(self, q, args=()):
            count['n'] += 1
            return orig(self, q, args)
        psycopg.Cursor.execute = counting
        try:
            t = time.time()
            paged = []
            for off in range(0, before + 500, 500):
                b = land.records(root, '', '', 500, off)
                paged += b['records']
                if off + len(b['records']) >= b['total']:
                    break
            n_paged = count['n']
            count['n'] = 0
            full = land.records_for_assistant(root)
            n_full = count['n']
        finally:
            psycopg.Cursor.execute = orig
        pages = (before + 499) // 500
        check('paged read: a few queries per page, not per row', n_paged <= pages * 15, (n_paged, before))
        check('full read: a few queries', n_full <= 6, n_full)
        key = lambda r: (r.get('source_sheet'), r.get('row_key'))
        # the assistant's read keeps one row per lorry trip (land.one_row_per_trip); the paged list keeps every Excel row
        a = {key(r): (r.get('service_code'), r.get('classification_status'), r.get('project_no')) for r in land.one_row_per_trip([dict(r) for r in paged])}
        b = {key(r): (r.get('service_code'), r.get('classification_status'), r.get('project_no')) for r in full}
        check('paged and full reads give the same rows and classifications', a == b and len(paged) == before, (len(a), len(b), len(paged), before))
    import server
    s1 = server._cost_history_signature()
    check('signature readable', s1 and '?' not in s1.split(';')[0], s1)
    check('signature stable without changes', server._cost_history_signature() == s1)
    import quotation_board as board
    d = {'id': '00000000-0000-4000-8000-00000000c023', 'version': 59, 'status': 'Preparing', 'managementDecision': {'status': 'Preparing'},
         'meta': {'project': 'V1C23-SIG'}, 'suppliers': [{'id': 'a', 'name': 'Synth A'}, {'id': 'b', 'name': 'Synth B'}], 'sections': [{'id': 's', 'name': 'Freight', 'rows': [{'id': 'r', 'name': 'THC', 'bids': {}}]}]}
    try:
        board.save_doc(d, actor={'id': 990021, 'role': 'user', 'name': 'User'})
        check('a saved quotation changes the signature', server._cost_history_signature() != s1)
    finally:
        try:
            board.delete_doc(d['id'], actor={'id': 990022, 'role': 'admin', 'name': 'Admin'})
        except Exception as e:
            print('cleanup', e)
    rows = server._excel_land_rows()
    check('register rows in memory', isinstance(rows, list) and server._EXCEL_LAND['loaded'])
    t = time.time()
    server._excel_land_rows()
    check('second History read is instant', time.time() - t < 0.05)
    server._EXCEL_LAND['at'] = 0
    t = time.time()
    again = server._excel_land_rows()
    check('a stale register is served at once and refreshed in the background', time.time() - t < 0.05 and again is rows)
    for _ in range(100):
        if not server._EXCEL_LAND['busy']:
            break
        time.sleep(0.05)
    check('background refresh finished', not server._EXCEL_LAND['busy'] and server._EXCEL_LAND['at'] > 0)
else:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')

print(f'V1C23 HISTORY SPEED TESTS: {passed} passed, {failed} failed')
# 1C50: a failed check fails the run (it used to print and exit 0)
raise SystemExit(1 if failed else 0)
