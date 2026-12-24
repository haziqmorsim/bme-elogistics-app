"""1D13 · the budget of a job, what is left of it, and moving it to another job. The rules are checked without a database;
the rest runs only against a test database (BOILERMECH_DATABASE_URL naming "sandbox"). Synthetic jobs only."""
import os
import re
import sys
import threading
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


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except (ValueError, KeyError) as exc:
        return str(exc) or type(exc).__name__
    return ''


import job_budget as B      # noqa: E402


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


# amounts
for t, n in (('50,000.00', 5000000), ('RM 12500.5', 1250050), ('0.005', 1), (120000, 12000000), ('0', 0)):
    check('amount %r' % t, B.sen(t) == n, B.sen(t))
for t in ('', 'abc', '-5', 'nan', 'inf', '99999999999999', None, '1.2.3'):
    check('not an amount %r' % t, refused(B.sen, t))
# the sums
L = [{'kind': 'set', 'job': 'a', 'to': '', 'sen': 100}, {'kind': 'move', 'job': 'a', 'to': 'b', 'sen': 30}, {'kind': 'set', 'job': 'a', 'to': '', 'sen': 120}, {'kind': 'move', 'job': 'b', 'to': 'a', 'sen': 5}]
check('given, in, out', B.balance(L, 'a') == (120, 5, 30, True) and B.balance(L, 'b') == (0, 30, 5, True) and B.balance(L, 'c') == (0, 0, 0, False))
f = B.figures(L, 'a', {'quote': 60, 'invoiced': 70, 'invoices': 1})
check('invoices that come to more are what is used', f['used'] == .7 and f['usedBy'] == 'invoices' and f['left'] == .25, f)
check('an invoice of a part leaves the quote standing', B.figures(L, 'a', {'quote': 60, 'invoiced': 10})['used'] == .6)
R_ = {'lines': [{'netRM': 1000.5}, {'netRM': 200}, {'netRM': None}], 'sourceSummary': {'netRM': 1200.5, 'sstRM': 72.03, 'grossRM': 1272.53}}
check('an invoice incl. SST', B._billed(R_) == 127253, B._billed(R_))
check('dollars on the page are not added to ringgit', B._billed({**R_, 'sourceSummary': {'netRM': 290, 'sstRM': 17.4}}) == 120050)
# the page
js, wb, html, srv = read('web/job_budget.js'), read('web/quotation_workbench.js'), read('web/quotation_workbench.html'), read('server.py')
check('English only', not re.search(r'[\u3400-\u9fff]', js + read('backend/job_budget.py')))
check('nothing floats or follows', not re.search(r'position:\s*(?:fixed|sticky)|backdrop-filter|rgba\(0,\s*0,\s*0', js))
check('on the job page and in the list', 'id="qxBudget"' in html and 'job_budget.js' in html and 'BUDGET.open(doc)' in wb and 'BUDGET.chip(x)' in wb)
check('needs Jobs edit access', "/budget(/move)?',url)" in srv and srv.count("not change their budget") == 1)

if 'sandbox' in os.environ.get('BOILERMECH_DATABASE_URL', ''):
    import db_backend as db
    import quotation_board as q
    with db.connect(B.DB) as c:
        row = c.execute('SELECT id,username,display_name FROM bm_users ORDER BY id LIMIT 1').fetchone()
    A = {'id': row[0], 'username': row[1], 'displayName': row[2], 'role': 'admin'}

    def job(project, *gross):
        sup = [{'id': str(uuid.uuid4()), 'name': 'Example Supplier %d' % i, 'tax': '0', 'discount': '0', 'sstAmount': '0'} for i in range(max(2, len(gross)))]
        d = {'id': str(uuid.uuid4()), 'version': 59, 'meta': {'project': project}, 'suppliers': sup, 'sections': [{'id': 's', 'name': 'Freight', 'rows': [
            {'id': str(uuid.uuid4()), 'name': 'Freight', 'bids': {s['id']: {'rate': str(g), 'qty': '1', 'uom': 'TRIP', 'fx': '1'} for s, g in zip(sup, gross)}}]}],
            'totals': {'services': 0, 'suppliers': [{'id': s['id'], 'name': s['name'], 'gross': g, 'net': g, 'priced': 1, 'na': 0, 'total': 1, 'complete': True} for s, g in zip(sup, gross)]}}
        q.save_doc(d, actor=A)
        return d
    a, b, c_ = job('ZZ-A', 70000, 74500), job('ZZ-B', 25000), job('ZZ-C')
    ia, ib, ic = a['id'], b['id'], c_['id']
    r = B.one(ia)
    check('no budget yet', not r['has'] and r['log'] == [] and r['expected'] == 70000 and ia not in B.listing(), r)
    check('nothing to move without a budget', 'no budget' in refused(B.move, ia, ib, 5, '', A))
    r = B.set_budget(ia, '120,000.00', 'from the  project manager', A, was=0)
    check('the budget is set', r['budget'] == 120000 and r['left'] == 120000 and r['used'] == 0 and r['log'][0]['note'] == 'from the project manager' and r['log'][0]['by'] == row[2], r)
    check('a budget changed meanwhile is not written over', 'meanwhile' in refused(B.set_budget, ia, 5, '', A, was=0))
    n = len(r['log'])
    check('the same amount again writes nothing', len(B.set_budget(ia, 120000, '', A)['log']) == n)
    q.decision_action(ia, 'to_manager', actor=A)
    q.decision_action(ia, 'finalize', supplier_id=a['suppliers'][0]['id'], actor=A)
    r = B.one(ia)
    check('approved: the quote is used, the rest is left', r['used'] == 70000 and r['left'] == 50000 and r['usedBy'] == 'quote' and r['supplier'] == 'Example Supplier 0', r)
    check('not more than what is left', 'Only RM 50,000.00' in refused(B.move, ia, ib, 50000.01, '', A))
    check('not to itself', 'same one' in refused(B.move, ia, ia, 1, '', A))
    check('not to a job that is not there', refused(B.move, ia, str(uuid.uuid4()), 1, '', A))
    check('not nothing', refused(B.move, ia, ib, 0, '', A) and refused(B.move, ia, 'x', 1, '', A))
    res = []
    T = [threading.Thread(target=lambda: res.append(refused(B.move, ia, ib, 30000, 'left over', A) or 'moved')) for _ in range(4)]
    [t.start() for t in T]
    [t.join() for t in T]
    check('moved once when four ask at the same moment', sorted(res)[-1] == 'moved' and res.count('moved') == 1, res)
    x, y = B.one(ia), B.one(ib)
    check('an approved job gives, the other gets', x['left'] == 20000 and x['out'] == 30000 and x['budget'] == 90000 and y['budget'] == 30000 and y['in'] == 30000 and y['given'] == 0 and y['has'], (x, y))
    check('both jobs say so', x['log'][0]['toName'].endswith('ZZ-B') and y['log'][0]['jobName'].endswith('ZZ-A') and y['log'][0]['note'] == 'left over', (x['log'][0], y['log'][0]))
    check('the budget cannot go under what was given away', 'transferred to other jobs' in refused(B.set_budget, ia, 29999, '', A) and B.set_budget(ia, 60000, '', A)['left'] == -40000)
    B.set_budget(ia, 120000, '', A)
    ls = B.listing()
    check('the list says the same', ls[ia]['left'] == 20000 and ls[ib]['budget'] == 30000 and ic not in ls, ls.get(ia))
    with db.connect(B.DB) as c:
        acts = [r[0] for r in c.execute("SELECT action FROM bm_change_audit WHERE entity_id=? AND action LIKE ? ORDER BY id", (ia, 'BUDGET%')).fetchall()]
    check('in the history of changes', acts[0] == 'BUDGET_SET' and 'BUDGET_MOVED_OUT' in acts, acts)
    # a job that got budget is deleted: what it still has goes back
    B.set_budget(ib, 1000, '', A)
    B.move(ib, ic, 5000, '', A)
    r = q.delete_doc(ib, actor=A)
    check('deleted: it goes back', r['budgetReturned'] and r['budgetReturned'][0]['amount'] == 26000 and B.one(ia)['left'] == 46000 and B.one(ic)['budget'] == 5000 and ib not in B.listing(), (r, B.one(ia)))
    cp = q.duplicate_doc(ia, actor=A)
    check('a copy starts without a budget', not B.one(cp['id'])['has'])
    # the approved invoice of the job comes to more than the quote; one still being checked does not count
    import json
    import invoice_verification as iv
    with db.connect(iv.DB) as c:
        iv._table(c)
        for k, (stage, net) in enumerate((('COO_APPROVED', 72000), ('USER_REVIEW', 5000))):
            c.execute('INSERT INTO bm_invoice_verifications(id,quote_id,invoice_ref,supplier_id,payload,created_at,updated_at) VALUES(?,?,?,?,?,?,?)',
                      (str(uuid.uuid4()), ia, 'EX-%d' % k, a['suppliers'][0]['id'], json.dumps({'workflowStage': stage, 'lines': [{'netRM': net}], 'sourceSummary': {}}), 'x', 'x'))
    r = B.one(ia)
    check('the invoice is what is used now', r['used'] == 72000 and r['usedBy'] == 'invoices' and r['invoices'] == 1 and r['left'] == 44000 and B.listing()[ia]['left'] == 44000, r)
    with db.connect(iv.DB) as c:
        c.execute('DELETE FROM bm_invoice_verifications WHERE quote_id=?', (ia,))
    # sent back: nothing is used any more
    q.decision_action(ia, 'to_preparing', reason='Prices to be checked again', actor=A)
    r = B.one(ia)
    check('sent back: nothing used, the lowest quote is expected', r['used'] == 0 and r['expected'] == 70000, r)
    for i in (ia, ic, cp['id']):
        q.delete_doc(i, actor=A)
    check('nothing left behind in the list', not {ia, ib, ic} & set(B.listing()))
print('v1d13: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
