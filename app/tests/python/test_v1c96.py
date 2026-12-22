"""1C96: the company logo in the side menu and larger on every page; clearer approval cards; User Management shows 20 accounts a
page with the last sign-in; an e-mail goes only to the people it is for. Synthetic data only."""
import os, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
read = lambda p: (ROOT / p).read_text(encoding='utf-8')
passed = failed = 0
def check(name, ok, info=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, '<-', str(info)[:400])

# ---- logo
nav, cob, con = read('web/left_nav.js'), read('web/bm_cobalt.css'), read('web/account_console.css')
check('the side menu shows the company logo, not two letters', re.search(r'bm-brand-mark[^>]*><img src="/boilermech_energy_logo\.png"', nav) and '>BM</' not in nav)
check('the top bar logo has a height of its own, so it is never cut off', re.search(r'\.mark img\.boiler-logo\{[^}]*height:50px!important[^}]*object-fit:contain', cob))
check('… and a smaller one on a phone', 'img.boiler-logo{height:38px!important}' in cob)
check('the console pages and the sign-in pages show it larger', 'width: 92px' in con and re.search(r'width:92px', read('web/bm_auth_v136.css')))

# ---- approval cards
wb, js = read('web/quotation_workbench.html'), read('web/quotation_workbench.js')
panel = wb[wb.index('id="approvalPanel"'):wb.index('id="finalStatus"')]
for i in ('apChipPrep', 'apChipAppr', 'apChipRev', 'apPrepHint', 'sendManager', 'draftManagerEmail', 'returnPrepare', 'cooReviewState'):
    check('the approval panel has #%s once' % i, panel.count('id="%s"' % i) == 1)
check('each card keeps who may see it', [m for m in re.findall(r'data-approval-role="(\w+)"', panel)] == ['user', 'manager', 'review'])
check('each card says where its step stands', "'Waiting for approval'" in js and "'Being prepared'" in js and "'Waiting for review'" in js)
check('the note on the first card follows the stage', 'It is with the manager.' in js and 'Approved and locked.' in js)
check('two cards stand side by side', 'bm-single-role{grid-template-columns:repeat(auto-fit' in cob)
check('no Chinese in the panel', not re.search(r'[\u4e00-\u9fff]', panel))

# ---- Journey: no amount floating over the columns (the stage card already has it)
fl = read('web/journey_flow3d.js')
check('no floating amount on the Journey stage', 'barcap' not in fl + read('web/journey_flow3d.css') + cob and 'sta.cap' not in fl)
check('the stage cards keep their amounts', 'class="a" title="Actual invoices"' in fl)

# ---- after an update every script and style of a page comes in the same edition (its address follows its content)
if os.environ.get('BM_TEST_SQLITE'):
    import server
    REF = re.compile(r'(?:src|href)="/?([\w.-]+\.(?:js|css))(\?[^"]*)?"')
    for page in sorted((ROOT / 'web').glob('*.html')):
        out = server.hash_asset_refs(page.read_text(encoding='utf-8'), ROOT / 'web')
        left = [a + b for a, b in REF.findall(out) if a not in server._ASSET_NO_HASH and (ROOT / 'web' / a).is_file() and not re.search(r'v=(?:[\w-]+\.)*h[0-9a-f]{8}$', b)]
        check('every file of %s is named by its content' % page.name, not left, left)

# ---- team accounts
adm, html = read('web/admin_accounts.js'), read('web/admin.html')
check('20 accounts a page', re.search(r'PAGE_SIZE\s*=\s*20\b', adm) and 'id="accountPager"' in html)
check('a Last sign in column, in Malaysia time', 'Last sign in' in html and 'Asia/Kuala_Lumpur' in adm and 'lastSignIn' in adm)
check('no Chinese on the page', not re.search(r'[\u4e00-\u9fff]', adm + html))

# ---- e-mail
ed = read('backend/email_delivery.py')
check('the sender mailbox is not added to an e-mail', 'to_list.append(own)' not in ed)

# ---- last sign-in, for real (test database only)
if os.environ.get('BM_V157A_DB_TESTS') == '1' and os.environ.get('BM_TEST_SQLITE'):
    import access_control as A
    DB = str(ROOT / 'data' / 'x.db')
    A.initialize(DB)
    name = 'example-signin-%d@example.test' % int(time.time())
    A.create_user(DB, name, 'Example Person', 'Example#Pass12345', email=name)
    find = lambda: next(u for u in A.list_users(DB) if u['username'] == name)
    check('an account that never signed in says so', find()['lastSignIn'] is None, find())
    try: A.authenticate(DB, name, 'Wrong#Pass12345')
    except A.AccessError: pass
    check('a wrong password is not a sign-in', find()['lastSignIn'] is None)
    t = int(time.time()); A.authenticate(DB, name, 'Example#Pass12345')
    check('a sign-in is recorded', t <= (find()['lastSignIn'] or 0) <= time.time() + 1, find()['lastSignIn'])
    with A.open_db(DB) as c:   # what an existing database looks like the first time this version starts
        c.execute('UPDATE bm_users SET last_sign_in=NULL WHERE username=?', (name,)); A._upgrade_schema(c)
    check('a sign-in from before is taken over from the open session', abs((find()['lastSignIn'] or 0) - t) <= 2, find()['lastSignIn'])
    with A.open_db(DB) as c:
        c.execute('DELETE FROM bm_sessions WHERE user_id=?', (find()['id'],)); c.execute('DELETE FROM bm_users WHERE username=?', (name,))
print(f'{passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
