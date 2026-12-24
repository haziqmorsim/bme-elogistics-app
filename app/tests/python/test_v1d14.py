"""1D14 · Jobs in two (Export / Import), the items typed offered again, quotes found by a few letters. The rules are read from the
files; saving is checked only against a test database (BOILERMECH_DATABASE_URL naming "sandbox"). Synthetic jobs only."""
import os
import re
import subprocess
import sys
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except (ValueError, KeyError) as exc:
        return str(exc)
    return ''


import quotation_board as q      # noqa: E402
import workorders      # noqa: E402

wb, html, pick, lqp, nav = read('web/quotation_workbench.js'), read('web/quotation_workbench.html'), read('web/bm_pick.js'), read('web/job_lorry_pick.js'), read('web/left_nav.js')
check('the suggestions', subprocess.run(['node', os.path.join(ROOT, 'tests/javascript/test_v1d14_pick.js')], capture_output=True).returncode == 0)
check('English only', not re.search(r'[\u3400-\u9fff]', pick))
check('nothing floats or follows', not re.search(r'position:\s*(?:fixed|sticky)|backdrop-filter|rgba\(0,\s*0,\s*0', pick))
check('loaded before the workbench', 0 < html.index('bm_pick.js') < html.index('quotation_workbench.js?'))
check('Project No./PO No. everywhere it is asked', html.count('Project No./PO No.') == 1 and wb.count('<label>Project No./PO No.<input') == 2 and "'Project No./PO No.'" in read('backend/quotation_excel_export.py'))
check('Export and Import: list, start, job page, menu', 'id="libDir"' in html and "dirPick('qs',QS.dir)" in wb and "dirPick('qt'," in wb and 'id="jobDirPick"' in html and 'bm-nav-dir' in nav)
check('the two fold under Jobs, and it is remembered', 'bm-nav-dirfold' in nav and 'bm_nav_jobs_open' in nav)
check('an Import asks for the shipper', "dir==='Import'?'Shipper':'Customer'" in wb and 'id="partyLabel"' in html)
check('Find a quote', 'id="lqpFind"' in lqp and 'data-lqp-clear' in lqp)
check('unused tables are gone from the code', 'bm_cpu_stats' not in read('backend/cloud_store.py'))
check('a work order of an Import goes to the destination, not to the shipper',
      workorders._ship_to({'direction': 'Import', 'customer': 'Example Machinery', 'destination': 'Example Works'}) == 'Example Works'
      and workorders._ship_to({'customer': 'Example Mill', 'destination': 'Example Port'}) == 'Example Mill')


def doc(**meta):
    sup = [{'id': str(uuid.uuid4()), 'name': 'Example %d' % i} for i in (1, 2)]
    return {'id': str(uuid.uuid4()), 'version': 59, 'meta': {'project': 'ZZ-14', **meta}, 'suppliers': sup, 'sections': []}


check('a wrong type is refused', 'Export or an Import' in refused(q.validate, doc(direction='Both')) and 'items' in refused(q.validate, doc(items=['x' * 101])))
check('what was typed is a choice of its own', q._preset_values(doc(items=['Trailer', 'Skeletal frame']))[('items', 1)] == 'Skeletal frame')
if 'sandbox' in os.environ.get('BOILERMECH_DATABASE_URL', ''):
    import db_backend as db
    import job_budget
    with db.connect(job_budget.DB) as c:
        row = c.execute('SELECT id,username,display_name FROM bm_users ORDER BY id LIMIT 1').fetchone()
    A = {'id': row[0], 'username': row[1], 'displayName': row[2], 'role': 'admin'}
    a, b = doc(direction='Import', customer='Example Machinery', items=['ZZ frame 14']), doc()
    r = q.save_doc(a, actor=A)
    q.save_doc(b, actor=A)
    check('offered again the next time', 'ZZ frame 14' in r['presets']['items'] and 'ZZ frame 14' in q.user_presets(A['id'])['items'], r['presets'].get('items'))
    L = {x['id']: x for x in q.list_docs()}
    check('the list says which', L[a['id']]['direction'] == 'Import' and L[b['id']]['direction'] == 'Export')
    cp = q.duplicate_doc(a['id'], actor=A)
    check('a copy keeps it', q.get_doc(cp['id'])['meta']['direction'] == 'Import')
    for i in (a['id'], b['id'], cp['id']):
        q.delete_doc(i, actor=A)
print('v1d14: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
