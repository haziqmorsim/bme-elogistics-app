"""1D64 · a project number deleted from Quote Data; the names of the services beside the comparison"""
import sys
from pathlib import Path
A = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(A / 'backend'), str(A)]
import quote_records as Q

n = bad = 0


def check(what, ok, info=''):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print('FAIL', what, repr(info)[:300])


R = [{'id': 'a', 'recordNo': 'Q-1', 'supplier': 'Vega', 'project': 'PB0958'}, {'id': 'b', 'recordNo': 'Q-2', 'supplier': 'Alpha', 'project': 'PB0958', 'alsoFor': ['PB0959']},
     {'id': 'c', 'recordNo': 'Q-3', 'supplier': 'Kappa', 'project': 'PB0940', 'alsoFor': ['PB0958', 'PB0941']}, {'id': 'd', 'recordNo': 'Q-4', 'supplier': 'Beta', 'project': 'PB0940'},
     {'id': 'e', 'recordNo': 'Q-5', 'supplier': 'Nova', 'project': 'PB0958 & PB0960'}, {'id': 'f', 'recordNo': 'Q-6', 'supplier': 'Orion', 'project': 'ST0099'}]
USED = {'d': [{'job': 'J-1', 'project': 'PB0958'}, {'job': 'J-2', 'project': 'PB0940'}], 'f': [{'job': 'J-3', 'project': 'ST0099'}]}
db = {r['id']: dict(r) for r in R}
Q.listing = lambda: [dict(r) for r in db.values()]


def _update(i, actor, go, action):
    go(db[i])
    return db[i]


Q._update = _update
Q.delete = lambda i, actor: db.pop(i)
p = Q.project_plan('pb 0958', USED)
check('only its own quotation is deleted', [x['id'] for x in p['delete']] == ['a'], p)
check('those of another project stay, with that number', [(x['id'], x['for']) for x in p['keep']] == [('b', ['PB0959']), ('c', ['PB0940', 'PB0941']), ('d', ['PB0940']), ('e', ['PB0960'])], p['keep'])
boss = {'role': 'manager', 'name': 'Alex'}
try:
    Q.delete_project('PB0958', [], boss, USED)
    check('not what the person was shown: asked again', False)
except Q.Conflict:
    check('not what the person was shown: asked again', True)
try:
    Q.delete_project('PB0958', ['a'], {'role': 'staff'}, USED)
    check('a quotation is deleted by a manager only', False)
except PermissionError:
    check('a quotation is deleted by a manager only', len(db) == 6)
got = Q.delete_project('PB0958', ['a'], boss, USED)
check('done as it was said', got == {'project': 'PB0958', 'deleted': 1, 'kept': 4} and 'a' not in db, got)
check('the number is off every quotation', [(k, v['project'], v.get('alsoFor')) for k, v in db.items()] == [('b', 'PB0959', None), ('c', 'PB0940', ['PB0941']), ('d', 'PB0940', None), ('e', 'PB0960', None), ('f', 'ST0099', None)], db)
check('a job that took a price does not bring the number back', db['d']['notForJobs'] == ['J-1'])
off = {k: [u if u['job'] not in (db[k].get('notForJobs') or []) else {**u, 'project': ''} for u in v] for k, v in USED.items() if k in db}
check('the project is gone', not [x for x in (lambda q: q['delete'] + q['keep'])(Q.project_plan('PB0958', off))])
try:
    Q.project_plan('  ')
    check('no number: nothing', False)
except ValueError:
    check('no number: nothing', True)
W = lambda f: (A / 'web' / f).read_text(encoding='utf-8')                      # noqa: E731
check('the list and the page of a project have a Delete, and it asks first', W('quote_records.js').count('data-qpjdel=') >= 2 and "ask: true" in W('quote_records.js') and 'will be deleted' in W('quote_records.js'))
check('what is beside the comparison is called "Other services"', "'Other services'" in W('quotation_workbench.js') and "'Other services'" in W('job_analysis.js') and 'Fumigation & insurance\'' not in W('job_analysis.js') and "'OTHER SERVICES'" in (A / 'backend/quotation_excel_export.py').read_text(encoding='utf-8'))
check('the card of the job no longer asks to check the scope', 'check the scope' not in W('job_glance.js'))
print('%d passed, %d failed' % (n - bad, bad))
sys.exit(1 if bad else 0)
