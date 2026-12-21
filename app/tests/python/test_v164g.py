"""V164G tests: a manager can create / prepare a quotation and send it straight to the COO;
a normal user still cannot skip the manager. Messages inside the hub show where the user is looking.
Database checks run only with BM_V157A_DB_TESTS=1 (TEST database only)."""
import os, re, sys, uuid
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


srv = read('server.py')
# 1C91: the rule goes with the Approve right (managers hold it unless an administrator took it away)
check('manager may save a quotation in Preparing and Manager Review',
      "may=('Preparing','Manager Review') if access.can_approve(user) else ('Preparing',)" in srv)
check('user still only in Preparing (the COO is not limited here)',
      "else ('Preparing',)" in srv and "if user['role'] not in ('admin','coo'):" in srv)
wb = read('web/quotation_workbench.js')
check('Send to COO enabled for a manager on a Preparing quotation',   # 1C91: for every approver (managers by default, administrators)
      "(stage.includes('Preparing')&&approver)" in wb and "if(u.role==='admin')return true" in wb and "p.approve==null?u.role==='manager'" in wb)
check('messages are placed in the visible part of the hub', 'const toastPlace=' in wb and 'toastPlace(t)' in wb)
check('cache version bumped', re.search(r'quotation_workbench\.html\?v=(16[4-9][G-Z]|16[5-9][A-Z]|[1-9][A-Z]\w*)\b', read('web/index.html')) and re.search(r'quotation_workbench\.js\?v=(16[5-9][A-Z]|164G|[1-9][A-Z]\w*)\b', read('web/quotation_workbench.html')))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quotation_board as board
    manager = {'id': 990001, 'role': 'manager', 'name': 'Manager', 'email': 'manager@boilermech.test'}
    user = {'id': 990002, 'role': 'user', 'name': 'User', 'email': 'user@boilermech.test'}
    made = []

    def new_doc(project):
        d = {'id': str(uuid.uuid4()), 'version': 59, 'status': 'Preparing', 'managementDecision': {'status': 'Preparing'},
             'meta': {'project': project}, 'suppliers': [{'id': 'a', 'name': 'A'}, {'id': 'b', 'name': 'B'}],
             'sections': [{'id': 's', 'name': 'Freight', 'rows': [{'id': 'r', 'name': 'THC', 'bids': {'a': {'rate': '10', 'qty': '1', 'uom': 'LOT', 'fx': '1'}}}]}]}
        board.save_doc(d, actor=manager)
        made.append(d['id'])
        return d['id']

    try:
        a = new_doc('V164G-MGR')
        r = board.decision_action(a, 'to_coo', actor=manager)
        # 1C23: the manager's approval now waits for the invoice instead of going to COO Review
        check('manager approves a Preparing quotation straight away', r['status'] == 'Manager Approved', r.get('status'))
        h = r['quotation']['decisionHistory'][-1]
        check('history says the manager prepared and approved it', h['from'] == 'Preparing' and 'approved by the manager' in h['reason'], h)
        b = new_doc('V164G-USER')
        try:
            board.decision_action(b, 'to_coo', actor=user)
            check('user cannot skip the manager', False)
        except board.QuotationConflict:
            check('user cannot skip the manager', True)
        r = board.decision_action(b, 'to_manager', actor=user)
        r = board.decision_action(b, 'to_coo', actor=manager)
        check('normal path still works', r['status'] == 'Manager Approved')
    finally:
        for i in made:
            try:
                board.delete_doc(i, actor={'id': 990003, 'role': 'admin', 'name': 'Admin'})
            except Exception as e:
                print('cleanup', i, e)
else:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')

print(f'V164G TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
