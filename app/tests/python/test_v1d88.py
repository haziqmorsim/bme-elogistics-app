"""1D88: the page for deliveries is gone. The accounts that were saved with a right for it still sign in, its old notices are not listed, and a work order says
Draft · To sign · Signed · Cancelled. The records that were kept stay in the database; nothing reads or changes them. Synthetic data only."""
import datetime
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
import access_control as A                             # noqa: E402
import workorders as WO                                # noqa: E402

ok = bad = 0


def check(name, good, info=''):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '<-', str(info)[:400])


def user(perms, role='user'):
    return A.safe_user({'id': 1, 'username': 'sam@example.test', 'email': '', 'display_name': 'Sam', 'role': role, 'permissions': json.dumps(perms), 'active': 1})


# ── the accounts ────────────────────────────────────────────────────────────────────────────────────────────
old = {'quotation': 'edit', 'quotedata': 'edit', 'workorder': 'view', 'packing': 'none', 'delivery': 'edit', 'verification': 'edit', 'journey': 'view'}
check('an account saved before with a right for deliveries is taken as it is', A.check_permissions(dict(old)).get('workorder') == 'view' and 'delivery' not in A.check_permissions(dict(old)), A.check_permissions(dict(old)))
check('… it signs in with its other rights', user(old)['permissions'].get('quotation') == 'edit' and 'delivery' not in user(old)['permissions'], user(old))
for role in ('user', 'manager', 'coo', 'admin'):
    check('… also as ' + role, 'delivery' not in user(dict(old, users='edit') if role == 'coo' else old, role)['permissions'])
try:
    A.check_permissions({'quotation': 'edit', 'holiday': 'edit'})
    check('a right that never was is still refused', False)
except A.AccessError:
    check('a right that never was is still refused', True)
check('no role has a level for it, no page belongs to it', all('delivery' not in v for v in A.ROLE_DEFAULTS.values()) and 'delivery' not in A.MODULES and not A.modules_for('/api/deliveries', 'GET'), A.modules_for('/api/deliveries', 'GET'))

# ── nothing is left that loads it ───────────────────────────────────────────────────────────────────────────
gone = ('deliveries.js', 'deliveries.css', 'delivery_view.js', 'driver.html', 'driver.js', 'driver.css', 'lorry_studio.js', 'lorry_studio.css')
check('its files are gone', not [f for f in gone if (ROOT / 'web' / f).exists()] and not (ROOT / 'backend' / 'deliveries.py').exists())
texts = {p: p.read_text(encoding='utf-8', errors='ignore') for p in [ROOT / 'server.py', *(ROOT / 'web').glob('*.js'), *(ROOT / 'web').glob('*.html'), *(ROOT / 'web').glob('*.css'), *(ROOT / 'backend').glob('*.py'), *(ROOT.parent / 'vm').glob('*.py')]}
names = re.compile('|'.join(re.escape(f) for f in gone) + r'|BMDeliver|/api/deliveries|import deliveries|data-view="delivery"|#delivery\b|/driver/')
check('no page, no script and no route names them', not [p.name for p, t in texts.items() if names.search(t)], [(p.name, names.search(t).group(0)) for p, t in texts.items() if names.search(t)])
check('the helper does not send anybody to the page', not [p.name for p, t in texts.items() if re.search(r'\*\*Deliveries', t)])
check('the 3D drawing of the load plan stays (Packing List uses it)', (ROOT / 'web' / 'lorry_3d.js').exists() and 'lorry_3d.js' in texts[ROOT / 'web' / 'packing_view.js'] + ''.join(t for p, t in texts.items() if p.name.startswith('packing_')))

# ── where a work order stands ───────────────────────────────────────────────────────────────────────────────
orders = [{'id': 'a', 'woNo': 'WO27-0001', 'status': 'Draft', 'createdAt': '2027-01-01T01:00:00+00:00'}, {'id': 'b', 'woNo': 'WO27-0002', 'status': 'Issued', 'issuedAt': '2026-12-30T01:00:00+00:00'},
          {'id': 'c', 'woNo': 'WO27-0003', 'status': 'Issued', 'issuedAt': '2026-12-20T01:00:00+00:00', 'signed': True, 'signedAt': '2026-12-22T01:00:00+00:00'}, {'id': 'd', 'woNo': 'WO27-0004', 'status': 'Cancelled'}]
P = WO.progress(orders, [], [], today=datetime.date(2027, 1, 3))
check('Draft · To sign · Signed · Cancelled', {k: v['stage'] for k, v in P.items()} == {'a': 'Draft', 'b': 'To sign', 'c': 'Signed', 'd': 'Cancelled'}, P)
check('… a signed one waits for nothing', P['c'].get('days') is None and P['b']['days'] == 4, P)
check('… nothing of a lorry is told', not any('deliver' in k.lower() for v in P.values() for k in v), P)

# ── the bell ────────────────────────────────────────────────────────────────────────────────────────────────
n = texts[ROOT / 'backend' / 'workflow_notify.py']
check('the old notices of deliveries are neither listed nor counted', n.count("kind<>'delivery'") == 3 and 'def delivery_event' not in n)

# ── AI Verification: "Undo" puts back what was there, not another choice ─────────────────────────────────────
import invoice_verification as V                       # noqa: E402

cc = {'id': 'cc', 'description': 'Customs clearance'}
ln = {'id': '1', 'description': 'Forwarding charges', 'quoteRowId': '', 'matchBasis': 'none', 'matchConfidence': 0}
was = dict(ln)
V.put_beside(ln, 'cc', cc, 'Sam Staff')
check('a fee moved by hand says who did it', ln['quoteRowId'] == 'cc' and ln['matchBasis'] == 'manual' and ln['matchedBy'] == 'Sam Staff', ln)
check('… "Undo": as the system had it, with its question again', V.put_beside(ln, '', None, 'Sam Staff', True) is True and ln == was, ln)
V.put_beside(ln, 'cc', cc, 'Sam Staff')
V.put_beside(ln, '', None, 'Sam Staff')
check('… taken away by hand it is a choice, and stays one', ln['matchBasis'] == 'manual' and ln['quoteRowId'] == '', ln)
check('… "Undo" of that: beside the fee again, his own choice', V.put_beside(ln, 'cc', cc, 'Sam Staff', True) is True and ln['quoteRowId'] == 'cc' and ln['matchedBy'] == 'Sam Staff' and 'movedFrom' not in ln, ln)
check('… an "Undo" that fits nothing is an ordinary move', V.put_beside(ln, '', None, 'Sam Staff', True) is False and ln['matchBasis'] == 'manual', ln)

print('1D88: %d passed, %d failed' % (ok, bad))
sys.exit(1 if bad else 0)
