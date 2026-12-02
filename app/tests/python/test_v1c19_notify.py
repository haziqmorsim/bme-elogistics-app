"""V1C·19: the approval e-mails of AI Verification and Quotation, step by step.

1C23: every step → the person who must act ("Action needed"), the person who pressed the button (a confirmation),
the person who made it (status) and the other managers. Same for Quotation.
Synthetic accounts and a temporary mail file only; nothing leaves this machine.
"""
import os
import re
import sys
import tempfile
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


import email_delivery as ed   # noqa: E402
import email_templates as et   # noqa: E402

srv = read('server.py')
check('server: the review step remembers where it came from', "before=verification.get_record(workflow_route.group(1))" in srv and "'from':before}" in srv)
check('server: the quotation step remembers where it came from', 'before=quotation_board.get_status(m.group(1))' in srv and "'from':before," in srv)

h = et.notice('Mr Tan', 'Quotation Q-1 — waiting for your approval', 'Quotation: Q-1\nProject: MP0815', 'http://h/index.html#open=quotation:x',
              todo='Please approve (finalize) or reject it.', act=True, button_text='Open to approve or reject')
check('the COO e-mail asks to approve or reject, with that button', 'Please approve (finalize) or reject it.' in h and 'Open to approve or reject' in h and 'Action needed' in h)
h2 = et.notice('Ali', 'Invoice review INV-1 — approved by the COO', 'Invoice review: INV-1', '', todo='The COO approved it. Nothing more is needed.')
check('an update e-mail is not marked as an action', 'Action needed' not in h2 and 'Approval update' in h2 and 'Nothing more is needed' in h2)
check('the old call still works', 'Open in BoilerMech' in et.notice('A', 'T — waiting for your check', 'X: 1', 'http://h/x'))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c19.sqlite')
    import access_control as ac   # noqa: E402
    import workflow_notify as wn   # noqa: E402
    real_file = ed.MAIL_FILE
    ed.MAIL_FILE = Path(tempfile.mkdtemp()) / '.env.mail'
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith(('SMTP_', 'GRAPH_', 'MAIL_'))}
    DB = wn.DB
    ac.initialize(DB)
    ids = {'admin': ac.create_user(DB, 'a19@test.local', 'Admin 19', 'Passw0rd!Long19', 'admin', bootstrap=True)['id']}
    for n, r in (('u19', 'user'), ('m19', 'manager'), ('c19', 'coo')):
        ids[r] = ac.create_user(DB, n + '@test.local', n.upper(), 'Passw0rd!Long19', r, actor_id=ids['admin'])['id']
    actor = lambda r: {'id': ids[r], 'role': r, 'displayName': r.upper() + '19'}   # noqa: E731
    ed.save_settings({'host': 'smtp.gmail.com', 'port': '587', 'user': 'notify@example.test', 'password': 'abcdefghijklmnop',
                      'from': 'notify@example.test', 'link': 'http://192.168.1.20:18765'})
    sent, real = [], ed._deliver
    ed._deliver = lambda msg: sent.append({'to': str(msg['To']), 'subject': str(msg['Subject']), 'from': str(msg['From']),
                                           'text': msg.get_body(('plain',)).get_content(), 'html': msg.get_body(('html',)).get_content()})
    wn.SYNC = True

    def step(kind, ref, stage, who, info, frm=None):
        del sent[:]
        info = dict(info, **({'from': frm} if frm else {}))
        n = wn.notify(kind, ref, stage, actor(who), info, creator_id=ids['user'], base_url='http://192.168.1.20:18765')
        return n, {re.sub(r'^.*<|>.*$', '', m['to']): m for m in sent}

    try:
        U, M, C, A = 'u19@test.local', 'm19@test.local', 'c19@test.local', 'a19@test.local'
        acts = lambda got: sorted(k for k, v in got.items() if v['subject'].startswith('Action needed'))   # noqa: E731
        infos = lambda got: sorted(k for k, v in got.items() if v['subject'].startswith('BoilerMech · '))   # noqa: E731
        base = {'label': 'INV-2619/001', 'supplier': 'Example Haulage', 'project': 'MP0815', 'amount': 'RM 4,820.00'}
        # ── AI Verification ──
        n, got = step('verification', 'rv-19', 'MANAGER_REVIEW', 'user', base, 'USER_REVIEW')
        check('V1 user done → the manager must check it', acts(got) == [M], list(got))
        check('… the user gets a confirmation (sent to the manager)', infos(got) == [U] and 'You completed it and sent it to the manager' in got[U]['text'], list(got))
        m = got.get(M, {})
        check('… subject marks it as an action, with the invoice', m.get('subject', '').startswith('Action needed · Invoice review INV-2619/001') and 'waiting for your check' in m.get('subject', ''), m.get('subject'))
        check('… tells the manager who completed it and what to do', 'USER19 completed it' in m.get('text', '') and 'send it to the COO or return it to the user' in m.get('html', ''))
        check('… button opens this review', 'Open and check it' in m.get('html', '') and 'http://192.168.1.20:18765/index.html#open=verification:rv-19' in m.get('html', ''))
        check('… sent from the notify address', 'notify@example.test' in m.get('from', ''))
        check('… the bell says the same', wn.list_for(ids['manager'])['items'][0]['body'].startswith('To do: USER19 completed it'))
        check('… the result lists the manager, not the user himself', [x['name'] for x in n['recipients']] == ['M19'] and n['you']['email'] == U)

        n, got = step('verification', 'rv-19', 'COO_REVIEW', 'manager', base, 'MANAGER_REVIEW')
        check('V2 manager done → the COO must approve, manager confirmation, user told', acts(got) == [C] and infos(got) == [M, U], list(got))
        c = got.get(C, {})
        check('… the COO is asked to approve or reject', 'Please approve or reject it.' in c.get('text', '') and 'Open to approve or reject' in c.get('html', ''), c.get('subject'))
        check('… with supplier, project and amount', all(x in c.get('html', '') for x in ('Example Haulage', 'MP0815', 'RM 4,820.00')))
        check('… the user hears it is now with the COO', 'now with the COO' in got[U]['subject'] and 'sent it to the COO for approval' in got[U]['text'])
        check('… the manager gets "you sent it to the COO"', 'You checked it and sent it to the COO' in got[M]['text'])

        n, got = step('verification', 'rv-19', 'RETURNED_MANAGER', 'coo', dict(base, reason='THC rate differs from quotation'), 'COO_REVIEW')
        check('V3 COO rejects → manager must act, user told, COO confirmation', acts(got) == [M] and infos(got) == [C, U], list(got))
        check('… the manager subject says rejected by the COO', 'rejected by the COO' in got[M]['subject'])
        check('… the user is only told', 'The manager will follow up' in got[U]['text'])
        check('… everyone sees the COO reason', all('THC rate differs from quotation' in x['text'] for x in got.values()))
        check('… the COO is told what he did', 'You rejected it and returned it to the manager' in got[C]['text'])

        n, got = step('verification', 'rv-19', 'RETURNED_USER', 'manager', dict(base, reason='Please attach the D/O'), 'RETURNED_MANAGER')
        check('V4 manager returns → the user must correct it, manager confirmation', acts(got) == [U] and infos(got) == [M]
              and 'correct it and send it to the manager again' in got[U]['text'], list(got))
        step('verification', 'rv-19', 'MANAGER_REVIEW', 'user', base, 'RETURNED_USER')
        step('verification', 'rv-19', 'COO_REVIEW', 'manager', base, 'MANAGER_REVIEW')
        n, got = step('verification', 'rv-19', 'COO_APPROVED', 'coo', base, 'COO_REVIEW')
        check('V5 COO approves → user and manager hear it, COO confirmation', acts(got) == [] and infos(got) == [C, M, U], list(got))
        check('… as an update (approved by the COO)', all('approved by the COO' in x['subject'] for x in got.values()))
        n, got = step('verification', 'rv-19', 'RETURNED_MANAGER', 'coo', dict(base, reason='Reopen: wrong container'), 'COO_APPROVED')
        check('V6 COO withdraws the approval → manager must act', acts(got) == [M] and 'approval withdrawn' in got[M]['subject'])

        # ── Quotation ──
        q = {'label': 'Q-2619', 'project': 'MP0815'}
        n, got = step('quotation', 'q-19', 'Manager Review', 'user', q, 'Preparing')
        check('Q1 user sends → manager reviews, user confirmation', acts(got) == [M] and infos(got) == [U] and 'send it to the COO or return it' in got[M]['text'], list(got))
        n, got = step('quotation', 'q-19', 'COO Review', 'manager', q, 'Manager Review')
        check('Q2 manager sends → COO approves, manager confirmation, preparer told', acts(got) == [C] and infos(got) == [M, U]
              and 'approve (finalize) or reject' in got[C]['text'] and 'index.html#open=quotation:q-19' in got[C]['html'], list(got))
        n, got = step('quotation', 'q-19', 'Preparing', 'coo', dict(q, reason='Add the trucking quote'), 'COO Review')
        check('Q3 COO rejects → the preparer must revise, manager told, COO confirmation', acts(got) == [U] and infos(got) == [C, M], list(got))
        check('… subject says rejected by the COO', all('rejected by the COO' in x['subject'] for x in got.values()))
        n, got = step('quotation', 'q-19', 'Preparing', 'manager', dict(q, reason='Missing the second supplier'), 'Manager Review')
        check('Q4 manager returns → the preparer revises, manager confirmation', acts(got) == [U] and infos(got) == [M] and 'returned to you by the manager' in got[U]['subject'], list(got))
        n, got = step('quotation', 'q-19', 'Finalized', 'coo', dict(q, supplier='Example Haulage'), 'COO Review')
        check('Q5 COO approves → preparer and manager hear it, COO confirmation', acts(got) == [] and infos(got) == [C, M, U]
              and all('approved and finalized' in x['subject'] for x in got.values()), list(got))
        n, got = step('quotation', 'q-20', 'COO Review', 'manager', q, 'Preparing')
        check('Q6 manager sends straight to the COO', acts(got) == [C] and infos(got) == [M, U], list(got))

        # no COO account yet: the admin gets the COO's task
        os.environ['BM_ACCOUNT_MAIL_SYNC'] = '1'
        ac.update_user(DB, ids['coo'], {'active': False}, ids['admin'])
        os.environ.pop('BM_ACCOUNT_MAIL_SYNC', None)
        n, got = step('verification', 'rv-20', 'COO_REVIEW', 'manager', base, 'MANAGER_REVIEW')
        check('no active COO → the administrator is not e-mailed (1C26: told in BoilerMech only)', A not in got and C not in got, list(got))
        bell = wn.list_for(ids['admin'])['items'][0]
        check('… but the administrator gets the COO task in BoilerMech', 'approve or reject' in bell['body'], bell)
        check('… and the summary says "in BoilerMech only"', any(r['emailStatus'] == 'in BoilerMech only' for r in n['recipients']), n['recipients'])
        check('the result lists who must act first', n['recipients'][0]['mustAct'] is True)
    finally:
        ed._deliver = real
        wn.SYNC = False
        ed.MAIL_FILE = real_file
        os.environ.update(saved)
else:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')

print(f'V1C19 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
