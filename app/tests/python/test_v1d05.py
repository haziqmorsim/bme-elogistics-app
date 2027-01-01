"""1D05 · An approved and locked job can be sent back by an approver (a fourth supplier came in cheaper); who gets the e-mail at
each step: sent → the user and the approvers, sent back → the user and that manager; approved, reviewed, or an approval
taken back → the user, that manager and the COO. Synthetic accounts and a stand-in for the mail server only."""
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(f):
    return open(os.path.join(ROOT, f), encoding='utf-8').read()


import quotation_board as board   # noqa: E402

srv, wb, html = read('server.py'), read('web/quotation_workbench.js'), read('web/quotation_workbench.html')
check('the server keeps a job whose invoice is approved', "if action=='to_preparing' and before=='Finalized':" in srv and "r.get('workflowStage')=='COO_APPROVED'" in srv)
check('the page offers it to an approver only', "reopen=stage==='Finalized'&&amApprover()" in wb and "id==='returnPrepare'&&stage.includes('Finalized')?(approver||role==='admin')" in wb)
check('… and hides it from everybody else', '.qx-final:not(.qx-reopen) #returnPrepare' in read('web/quotation_workbench.css') and '.qx-final:not(.qx-reopen) #approvalPanel .ap-back' in read('web/bm_cobalt.css'))
check('the text no longer says that a copy is the only way', 'Duplicate it to revise' not in html and 'Something has to change? Say what, and it goes back to be corrected.' in html)

h = [{'action': 'to_manager', 'by': 'Old', 'byId': 1}, {'action': 'finalize', 'by': 'Boss A', 'byId': 2}, {'action': 'to_preparing', 'by': 'Boss A', 'byId': 2},
     {'action': 'to_manager', 'by': 'New', 'byId': 3}, {'action': 'finalize', 'by': 'Boss B', 'byId': 4}]
check('who sent and who approved this version', board.step_people(h) == {'approver': {'id': 4, 'name': 'Boss B'}, 'sender': {'id': 3, 'name': 'New'}}, board.step_people(h))
check('… the return just made: the version it ends', board.step_people(h + [{'action': 'to_preparing', 'by': 'Boss C'}])['approver']['id'] == 4)
check('… a new round starts without them', board.step_people(h[:3] + [{'action': 'to_manager', 'by': 'New', 'byId': 3}]) == {'sender': {'id': 3, 'name': 'New'}})
check('… an invoice review in the same way', board.step_people([{'action': 'USER_COMPLETE', 'by': 'U'}, {'action': 'COO_FINALIZE', 'by': 'M'}]) == {'approver': {'id': None, 'name': 'M'}, 'sender': {'id': None, 'name': 'U'}})
check('… nothing recorded', board.step_people(None) == {} and board.step_people(['x', {}]) == {})

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1d05.sqlite')
    import access_control as ac   # noqa: E402
    import email_delivery as ed   # noqa: E402
    import workflow_notify as wn   # noqa: E402
    real_file, real = ed.MAIL_FILE, ed._deliver
    ed.MAIL_FILE = Path(tempfile.mkdtemp()) / '.env.mail'
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith(('SMTP_', 'GRAPH_', 'MAIL_'))}
    DB, ids = wn.DB, {}
    ac.initialize(DB)
    __import__('audit_actor').initialize(DB)
    ids['adm'] = ac.create_user(DB, 'adm@test.local', 'Adm', 'Passw0rd!Long19', 'admin', bootstrap=True)['id']
    for n, r in (('usr', 'user'), ('usr2', 'user'), ('usr3', 'user'), ('man', 'manager'), ('man2', 'manager'), ('coo', 'coo'), ('coo2', 'coo')):
        ids[n] = ac.create_user(DB, n + '@test.local', n.title(), 'Passw0rd!Long19', r, permissions={'quotation': 'edit', 'verification': 'edit'} if r == 'user' else None, actor_id=ids['adm'])['id']
    who = lambda n: {'id': ids[n], 'role': re.sub(r'\d', '', {'usr': 'user', 'usr2': 'user', 'man': 'manager', 'man2': 'manager', 'adm': 'admin'}.get(n, 'coo')), 'displayName': n.title()}   # noqa: E731
    ed.save_settings({'host': 'smtp.gmail.com', 'port': '587', 'user': 'notify@example.test', 'password': 'abcdefghijklmnop', 'from': 'notify@example.test', 'link': 'http://192.168.1.20:18765'})
    sent = []
    ed._deliver = lambda msg: sent.append((re.sub(r'^.*<|>.*$|@.*$', '', str(msg['To'])), str(msg['Subject']), msg.get_body(('plain',)).get_content()))
    wn.SYNC = True
    os.environ['BM_ACCOUNT_MAIL_SYNC'] = '1'        # the account's own e-mail ("blocked") at once, not in the middle of the next step

    def go(kind, stage, by, frm, hist, creator='usr', **info):
        del sent[:]
        n = wn.notify(kind, 'r', stage, who(by), dict({'label': 'Q-1', 'from': frm}, **board.step_people(hist), **info), creator_id=ids[creator])
        return n, sorted(x[0] for x in sent)
    H = lambda *a: [{'action': x, 'by': y.title(), 'byId': ids[y]} for x, y in a]   # noqa: E731
    try:
        for kind, steps in (('quotation', ('Manager Review', 'Finalized', 'COO Reviewed', 'Preparing')), ('verification', ('COO_REVIEW', 'COO_APPROVED', 'COO_REVIEWED', 'RETURNED_USER'))):
            S, A, R, B = steps
            s, a = ('to_manager', 'finalize') if kind == 'quotation' else ('USER_COMPLETE', 'COO_FINALIZE')
            back = 'to_preparing' if kind == 'quotation' else 'RETURN_USER'
            n, m = go(kind, S, 'usr', '', H((s, 'usr')))
            check(kind + ': sent → the user and those who can approve', m == ['man', 'man2', 'usr'], m)
            n, m = go(kind, A, 'man', S, H((s, 'usr'), (a, 'man')))
            check(kind + ': approved → the user, that manager and the COO', m == ['coo', 'coo2', 'man', 'usr'], m)
            bell = {x['name']: x for x in n['recipients']}
            check(kind + ': … the COO is asked to review it; the other manager sees it in the bell', bell['Coo']['mustAct'] and bell['Coo']['emailStatus'] != 'in BoilerMech only' and bell['Man2']['emailStatus'] == 'in BoilerMech only', bell)
            n, m = go(kind, R, 'coo', A, H((s, 'usr'), (a, 'man')))
            check(kind + ': reviewed → the user, the manager who approved it, the COO', m == ['coo', 'coo2', 'man', 'usr'], m)
            n, m = go(kind, R, 'coo', A, H((s, 'usr'), (a, 'adm')))
            check(kind + ': approved by an administrator: he is that manager', m == ['adm', 'coo', 'coo2', 'usr'], m)
            n, m = go(kind, R, 'coo', S, H((s, 'usr')))
            check(kind + ': reviewed before the approval → those who can approve', m == ['coo', 'coo2', 'man', 'man2', 'usr'], m)
            n, m = go(kind, A, 'man', S, H((s, 'usr2'), (a, 'man')))
            check(kind + ': sent by a colleague of the one who made it → both', m == ['coo', 'coo2', 'man', 'usr', 'usr2'], m)
            n, m = go(kind, B, 'man2', S, H((s, 'usr'), (back, 'man2')))
            check(kind + ': sent back → the user and that manager', m == ['man2', 'usr'] and any(x[0] == 'usr' and x[1].startswith('Action needed') for x in sent), (m, sent))
            old = [{'action': s, 'by': 'Usr'}, {'action': a, 'by': 'Man'}]
            n, m = go(kind, R, 'coo', A, old)
            check(kind + ': an older record knows them by name', m == ['coo', 'coo2', 'man', 'usr'], m)
            n, m = go(kind, B, 'man', A, H((s, 'usr'), (a, 'man'), (back, 'man')))
            check(kind + ': approved, then sent back → the user, the manager and the COO', m == ['coo', 'coo2', 'man', 'usr'] and [x[0] for x in sent if x[1].startswith('Action needed')] == ['usr'], (m, sent))
        n, m = go('quotation', 'Preparing', 'man2', 'Finalized', H(('to_manager', 'usr'), ('finalize', 'man'), ('to_preparing', 'man2')), reason='A fourth supplier is cheaper', left='WO26-1 FIRST (Issued)')
        t = {x[0]: x for x in sent}
        check('an approved job sent back by another manager → the one who had approved it hears it too', m == ['coo', 'coo2', 'man', 'man2', 'usr'], m)
        check('… the user reads that he can edit it again, why, and the work order that is still there', 'approved job sent back to you' in t['usr'][1] and 'It can be edited again' in t['usr'][2]
              and 'A fourth supplier is cheaper' in t['usr'][2] and 'WO26-1 FIRST (Issued)' in t['usr'][2], t.get('usr'))
        check('… the COO who was asked to review reads that it was taken back', 'took the approval back' in t['coo'][2] and wn.list_for(ids['coo'])['items'][0]['stage'] == 'Preparing')
        ac.update_user(DB, ids['usr'], {'active': False}, ids['adm'])
        n, m = go('quotation', 'Finalized', 'man', 'Manager Review', H(('to_manager', 'usr2'), ('finalize', 'man')))
        check('a blocked account gets nothing', m == ['coo', 'coo2', 'man', 'usr2'], m)

        # ── the job itself ──
        doc = {'id': str(uuid.uuid4()), 'version': 59, 'status': 'Preparing', 'meta': {'project': 'V1D05', 'managerName': ''}, 'suppliers': [{'id': 'a', 'name': 'FIRST'}, {'id': 'b', 'name': 'SECOND'}],
               'sections': [{'id': 's', 'name': 'Land', 'rows': [{'id': 'r', 'name': 'Haulage', 'bids': {'a': {'rate': '500', 'qty': '1', 'uom': 'TRIP'}, 'b': {'rate': '600', 'qty': '1', 'uom': 'TRIP'}}}]}]}
        q = board.save_doc(doc, actor=who('usr'))
        qid = (q.get('quotation') or q).get('id') or doc['id']
        board.decision_action(qid, 'to_manager', actor=who('usr'))
        d = board.get_doc(qid)
        d['meta']['managerName'] = 'Man'
        board.save_doc(d, actor=who('man'))
        board.decision_action(qid, 'finalize', supplier_id='a', actor=who('man'))
        board.coo_review(qid, who('coo'))

        def refused(kind, *a, **k):
            try:
                board.decision_action(*a, **k)
                return False
            except kind:
                return True
        check('a locked job: the user cannot open it', refused(PermissionError, qid, 'to_preparing', reason='please open it again', actor=who('usr')))
        check('… without a reason nobody can', refused(ValueError, qid, 'to_preparing', reason='short', actor=who('man')))
        check('… nor is it approved or sent a second time', refused(board.QuotationConflict, qid, 'finalize', supplier_id='b', actor=who('man')) and refused(board.QuotationConflict, qid, 'to_manager', actor=who('usr')))
        q = board.decision_action(qid, 'to_preparing', reason='A fourth supplier is cheaper', actor=who('man2'))['quotation']
        twice = board.decision_action(qid, 'to_preparing', reason='A fourth supplier is cheaper', actor=who('man2'))   # 1D31
        check('a double click sends it back once', twice.get('again') and len(twice['quotation']['decisionHistory']) == len(q['decisionHistory']) and twice['updatedAt'] == board.get_doc(qid)['_dbRevision'], twice.get('again'))
        e = q['decisionHistory'][-1]
        check('the approver sends it back: open again, no winner, to be reviewed anew', board.get_status(qid) == 'Preparing' and not q.get('selectedSupplierId') and not q.get('finalizedAt') and not q.get('reviews') and not q.get('cooReview'), q)
        check('… the history keeps who, why, and which supplier it had', e['from'] == 'Finalized' and e['byId'] == ids['man2'] and e['releasedSupplier'] == 'FIRST' and 'cheaper' in e['reason'], e)
        check('… and the name of the approver is free for the next one', not (q.get('meta') or {}).get('managerName'))
        d = board.get_doc(qid)
        d['suppliers'].append({'id': 'd', 'name': 'FOURTH'})
        d['sections'][0]['rows'][0]['bids']['d'] = {'rate': '400', 'qty': '1', 'uom': 'TRIP'}
        board.save_doc(d, actor=who('usr'))
        board.decision_action(qid, 'to_manager', actor=who('usr'))
        q = board.decision_action(qid, 'finalize', supplier_id='d', actor=who('man'))['quotation']
        check('the fourth supplier is added and approved', board.get_status(qid) == 'Finalized' and q['selectedSupplierId'] == 'd')
    finally:
        os.environ.pop('BM_ACCOUNT_MAIL_SYNC', None)
        ed._deliver, ed.MAIL_FILE, wn.SYNC = real, real_file, False
        os.environ.update(saved)
else:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')

print('1D05: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
