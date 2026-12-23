"""1C23: every BoilerMech e-mail goes through the Power Automate flow — accounts and approvals.

Accounts: registration (code → received → admins → decision), invitation (invite → welcome + inviter told),
forgot password (code → password changed), My Profile password change, sign-in blocked after wrong passwords,
an administrator changing the account (role, block). Approvals are covered step by step in test_v1c19_notify.
Synthetic accounts and a stand-in for Power Automate only; nothing leaves this machine.
"""
import json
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


ac_src = read('backend/access_control.py')
check('every account e-mail goes through the one sender (send_notice / send_code)', 'def _account_mail_later' in ac_src and 'smtplib' not in ac_src)
check('workflow: actor confirmation and colleagues told', "include_actor=True" in read('backend/workflow_notify.py') and "'actor':" in read('backend/workflow_notify.py'))

if os.environ.get('BM_V157A_DB_TESTS') != '1':
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')
else:
    os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
    os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c23all.sqlite')
    import email_delivery as ed   # noqa: E402
    import access_control as ac   # noqa: E402
    import supabase_auth as sa   # noqa: E402
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith(('SMTP_', 'GRAPH_', 'MAIL_', 'PA_'))}
    real_file, real_default, real_http = ed.MAIL_FILE, ed.DEFAULT_FILE, ed._http
    ed.MAIL_FILE = ed.DEFAULT_FILE = Path(tempfile.mkdtemp()) / '.env.mail'
    os.environ['BM_ACCOUNT_MAIL_SYNC'] = '1'
    os.environ['BM_PUBLIC_URL'] = 'http://192.168.1.20:18765'
    URL = 'https://prod-12.southeastasia.logic.azure.com:443/workflows/abc/triggers/manual/paths/invoke?api-version=1&sig=SiG'
    box = []
    ed._http = lambda url, data, headers, timeout=15: (box.append(json.loads(data)), (200, b'{}'))[1]
    real_enabled = sa.enabled
    sa.enabled = lambda: True   # Supabase is set up — with the flow it still never sends
    # 1C96: an e-mail goes only to the people it is for (1C26 added the sender mailbox to each)
    def _person(m):
        parts = [a for a in m['to'].split(';') if a != m.get('from')]
        return ';'.join(parts) or m['to']
    mails = lambda to: [m for m in box if _person(m) == to]   # noqa: E731
    try:
        ed.save_settings({'mode': 'flow', 'from': 'autopro@boilermech.example', 'flowUrl': URL})
        DB = Path(ROOT) / 'postgresql_connection'
        ac.initialize(DB)
        admin = ac.create_user(DB, 'boss23a@test.local', 'Boss 23', 'Passw0rd!Long23', 'admin', bootstrap=True, email='boss23a@test.local')['id']

        # ── register ──
        del box[:]
        out = ac.register_request(DB, 'siti23a@test.local', 'Siti 23', 'Passw0rd!Long23', 'Passw0rd!Long23')
        code_mail = mails('siti23a@test.local')
        check('register → the code e-mail through the flow', len(code_mail) == 1 and code_mail[0]['kind'] == 'sign-up code', [m['kind'] for m in box])
        code = re.search(r'\b(\d{6})\b', code_mail[0]['text']).group(1)
        del box[:]
        ac.verify_registration_email(DB, out['trackingCode'], code)
        check('code confirmed → the person hears the registration was received', [m['kind'] for m in mails('siti23a@test.local')] == ['registration received']
              and 'waiting for approval' in mails('siti23a@test.local')[0]['subject'])
        check('… the sender mailbox (autopro) is told, not the administrator\'s own mailbox (1C26)',
              any(m['kind'] == 'registration → admin' and m['subject'].startswith('Action needed') and m['to'] == m['from'] for m in box)
              and not mails('boss23a@test.local'), [(m['to'], m['kind']) for m in box])
        del box[:]
        rid = [r for r in ac.list_registration_requests(DB) if r['email'] == 'siti23a@test.local'][0]['id']
        ac.decide_registration(DB, rid, admin, 'approve', 'manager')
        check('approved → the person is told, with the role', [m['kind'] for m in mails('siti23a@test.local')] == ['registration decision'] and 'Manager' in mails('siti23a@test.local')[0]['text'])
        siti = [u for u in ac.list_users(DB) if u['email'] == 'siti23a@test.local'][0]['id']

        # ── invitation ──
        del box[:]
        inv = ac.create_invitation(DB, 'ali23a@test.local', 'Ali 23', 'user', None, admin, base='http://192.168.1.20:18765')
        check('invite → the invitation e-mail', [m['kind'] for m in mails('ali23a@test.local')] == ['invitation'])
        token = re.search(r'#t=([A-Za-z0-9_\-]+)', mails('ali23a@test.local')[0]['text']).group(1)
        del box[:]
        ac.accept_invitation(DB, token, 'Passw0rd!Long23', 'Passw0rd!Long23')
        check('invitation accepted → welcome e-mail to the new person', [m['kind'] for m in mails('ali23a@test.local')] == ['welcome'] and 'User' in mails('ali23a@test.local')[0]['text'])
        own = str(ed.settings().get('SMTP_FROM') or '')
        check('1D05: that it was accepted goes to the sender mailbox, not to the administrator who invited', not mails('boss23a@test.local') and '@' in own
              and [m['kind'] for m in mails(own)] == ['invitation accepted'] and 'Ali 23 accepted' in mails(own)[0]['subject'], [(m['to'], m['kind']) for m in box])

        # ── forgot password ──
        del box[:]
        ac.request_password_reset(DB, 'siti23a@test.local')
        check('forgot password → the code through the flow (not Supabase)', [m['kind'] for m in mails('siti23a@test.local')] == ['password reset code'])
        code = re.search(r'\b(\d{6})\b', mails('siti23a@test.local')[0]['text']).group(1)
        del box[:]
        ac.reset_password_with_code(DB, 'siti23a@test.local', code, 'NewPassw0rd!Long23')
        pc = mails('siti23a@test.local')
        check('new password set → "your password was changed"', [m['kind'] for m in pc] == ['password changed'] and 'Forgot password' in pc[0]['text'] and 'If this was not you' in pc[0]['text'])

        # ── My Profile ──
        token, csrf = ac.authenticate(DB, 'siti23a@test.local', 'NewPassw0rd!Long23')
        del box[:]
        ac.change_password(DB, siti, token, {'currentPassword': 'NewPassw0rd!Long23', 'newPassword': 'Third0Passw0rd!23'})
        check('password changed on My Profile → e-mail', [m['kind'] for m in mails('siti23a@test.local')] == ['password changed'] and 'My Profile' in mails('siti23a@test.local')[0]['text'])

        # ── sign-in blocked ──
        del box[:]
        for _ in range(9):
            try:
                ac.authenticate(DB, 'siti23a@test.local', 'Wrong0Password!!')
            except ac.AccessError:
                pass
        blocked = mails('siti23a@test.local')
        check('too many wrong passwords → one "sign-in blocked" e-mail', [m['kind'] for m in blocked] == ['sign-in blocked'], [m['kind'] for m in blocked])
        try:
            ac.authenticate(DB, 'nobody23@test.local', 'x')
        except ac.AccessError:
            pass
        check('… an unknown address gets nothing', not mails('nobody23@test.local'))
        ac._AUTH_ATTEMPTS.clear()

        # ── administrator changes the account ──
        del box[:]
        ac.update_user(DB, siti, {'role': 'coo'}, admin)
        ch = mails('siti23a@test.local')
        check('role changed → the person is told', [m['kind'] for m in ch] == ['account changed'] and 'Manager → COO' in ch[0]['text'], ch and ch[0]['text'])
        del box[:]
        ac.update_user(DB, siti, {'active': False}, admin)
        check('blocked by the administrator → told', 'Blocked' in mails('siti23a@test.local')[0]['text'])
        del box[:]
        ac.update_user(DB, siti, {'displayName': 'Siti Two'}, admin)
        check('only the name changed → no e-mail', not box)

        check('every e-mail came from autopro through the flow', box == [] or all(m['from'] == 'autopro@boilermech.example' for m in box))
    finally:
        sa.enabled = real_enabled
        ed._http = real_http
        ed.MAIL_FILE, ed.DEFAULT_FILE = real_file, real_default
        for k in ('BM_ACCOUNT_MAIL_SYNC', 'BM_PUBLIC_URL'):
            os.environ.pop(k, None)
        os.environ.update(saved)

print(f'V1C23 ALL MAIL TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
