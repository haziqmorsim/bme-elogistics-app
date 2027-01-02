"""1C52 tests (the meeting points): quote records (supplier name, From → To, the scanned quotation's rates); requests
with the number of trips and of each vehicle that compare the suppliers' quote records; two approval layers and a
Review right set per account — one review is enough and everyone sees who reviewed (name, role, date).
1C53: the master list of projects and routes is gone again (not needed) — From and To are typed or picked from the
place suggestions, and a request finds the quote records of the same route by name or by map point.
Synthetic data only; the database parts run against the TEST database only."""
import json
import os
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
WEB = ROOT / 'web'

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(name):
    return (WEB / name).read_text(encoding='utf-8')


def raises(fn, exc=Exception, text=''):
    try:
        fn()
    except exc as e:   # noqa: PERF203
        return text in str(e)
    return False


# ── the Review right ───────────────────────────────────────────────────────────────────
import access_control as ac   # noqa: E402

check('Review is a right in User Management', 'review' in ac.MODULES)
check('users and managers do not have it until it is given', ac.ROLE_DEFAULTS['user']['review'] == 'none' and ac.ROLE_DEFAULTS['manager']['review'] == 'none')
check('COO and administrator have it', ac.ROLE_DEFAULTS['coo']['review'] == 'edit' and ac.ROLE_DEFAULTS['admin']['review'] == 'edit')
check('can_review: administrator always', ac.can_review({'role': 'admin', 'permissions': {'review': 'none'}}))
check('can_review: COO by default, not when taken away', ac.can_review({'role': 'coo', 'permissions': {}})
      and not ac.can_review({'role': 'coo', 'permissions': {'review': 'none'}}))
check('can_review: a user or manager only when given', not ac.can_review({'role': 'user', 'permissions': {}})
      and ac.can_review({'role': 'user', 'permissions': {'review': 'edit'}}) and ac.can_review({'role': 'manager', 'permissions': {'review': 'edit'}}))
check('can_review: nothing for nobody', not ac.can_review(None) and not ac.can_review('coo'))
check('a saved permission set keeps the Review right', ac.check_permissions({'review': 'edit'})['review'] == 'edit'
      and ac.check_permissions({})['review'] == 'none')


class Row(dict):
    def keys(self):
        return super().keys()


coo_row = Row(id=7, username='coo@example.test', email='coo@example.test', display_name='Example COO', role='coo', permissions=json.dumps({'quotation': 'edit'}), active=1)
check('a COO account saved before 1C52 has the Review right', ac.safe_user(coo_row)['permissions'].get('review') == 'edit')
coo_off = Row(coo_row, permissions=json.dumps({'review': 'none'}))
check('… unless an administrator took it away', ac.safe_user(coo_off)['permissions'].get('review') == 'none')

# ── reviews: one step, several reviewers can each add one, everybody sees them ─────────────
import record_review as rr   # noqa: E402

coo = {'id': 9203, 'role': 'coo', 'displayName': 'Example COO', 'permissions': {}}
rev_user = {'id': 9201, 'role': 'user', 'displayName': 'Example Reviewer', 'permissions': {'review': 'edit'}}
plain_user = {'id': 9202, 'role': 'user', 'displayName': 'Example User', 'permissions': {}}
rec = {'cooReview': {'by': 'Old COO', 'at': '2026-01-02T03:04:05+00:00', 'note': 'ok'}}
check('older single COO reviews are shown', [r['by'] for r in rr.reviews_of(rec)] == ['Old COO'] and rr.reviews_of(rec)[0]['role'] == 'COO')
check('without the right: refused with the way to get it', raises(lambda: rr.add({}, plain_user), PermissionError, 'User Management'))
r1 = {}
e = rr.add(r1, coo, 'Looks fine', 'Manager Approved')
check('a review keeps who, as what, when and the note', e['by'] == 'Example COO' and e['role'] == 'COO' and e['userId'] == 9203 and e['at'] and e['note'] == 'Looks fine')
check('the same person reviews once', raises(lambda: rr.add(r1, coo), rr.AlreadyReviewed, 'already reviewed'))
rr.add(r1, rev_user)
check('another reviewer may add his review', [x['by'] for x in rr.reviews_of(r1)] == ['Example COO', 'Example Reviewer'])
check('lists get who / role / when only', set(rr.summary(r1)[0]) == {'by', 'role', 'at'})
check('messages name the reviewer', rr.label(e) == 'Example COO (COO)')

# ── the bell and e-mails: reviewers are asked once the manager approved; everyone hears who reviewed ───
import workflow_notify as wn   # noqa: E402

check('1D85: the manager approved the invoice → the COO is asked, he has the last approval', wn.ROUTES['verification']['WITH_COO'][0] == ('coo',) and wn.PLAN[('verification', 'WITH_COO', '*')][0] == ('coo',))
check('… and then nobody is asked to review it any more', wn.PLAN[('verification', 'COO_APPROVED', '*')][0] == ())
check('reviewed invoice → manager and the reviewers are told', wn.ROUTES['verification']['COO_REVIEWED'][0] == ('manager', 'reviewer'))
check('quotation: the same', wn.ROUTES['quotation']['Finalized'][0] == ('reviewer',) and wn.ROUTES['quotation']['COO Reviewed'][0] == ('manager', 'reviewer'))
check('the manager still approves (two layers)', wn.ROUTES['verification']['COO_REVIEW'][0] == ('manager',) and wn.ROUTES['quotation']['Manager Review'][0] == ('manager',))
perm = lambda role, p: {'role': role, 'permissions': json.dumps(p)}   # noqa: E731
check('who is a reviewer', wn._is(perm('coo', {}), 'reviewer') and wn._is(perm('user', {'review': 'edit'}), 'reviewer')
      and not wn._is(perm('user', {}), 'reviewer') and not wn._is(perm('admin', {'review': 'edit'}), 'reviewer'))
todo = {'kind': 'quotation', 'stage': 'Finalized', 'body': 'To do: Please open it and press Review.'}
check('a review to-do is open for a reviewer, not for others', wn.todo_state(todo, 'user', reviewer=True) == 'open'
      and wn.todo_state(todo, 'user', reviewer=False) == 'rules' and wn.todo_state(todo, 'coo') == 'open')

# ── the queue: approved and not reviewed yet — one review is enough ─────────────────────────
import invoice_verification as iv   # noqa: E402


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


recs = [{'workflowStage': 'COO_APPROVED'}, {'workflowStage': 'COO_APPROVED', 'reviews': [{'by': 'Someone', 'role': 'COO', 'at': '2026-12-01T00:00:00+00:00'}]},
        {'workflowStage': 'COO_REVIEW'}]
saved = (iv.db.connect, iv._table, iv.payload_cache.payloads)
iv.db.connect = lambda *a, **k: _Conn()
iv._table = lambda c: None
iv.payload_cache.payloads = lambda *a, **k: [json.dumps(r) for r in recs]
try:
    n = lambda a: iv.awaiting_count(a)['awaitingMe']   # noqa: E731
    counts = {'reviewer user': n(rev_user), 'plain user': n(plain_user), 'coo': n(coo), 'manager': n({'role': 'manager', 'permissions': {}}),
              'admin': n({'role': 'admin', 'permissions': {}})}
finally:
    iv.db.connect, iv._table, iv.payload_cache.payloads = saved
check('a user with the Review right waits for the one approved, unreviewed invoice', counts['reviewer user'] == 1, counts)
check('… a user without it does not', counts['plain user'] == 0, counts)
check('… the COO the same as any reviewer', counts['coo'] == 1, counts)
check('… the manager approves the one with him', counts['manager'] == 1, counts)

# ── the server: routes, gates and the Review right ─────────────────────────────────────────
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('quote records sit behind the Quote Data right (1C95; Jobs may read them)', "elif access.modules_for(url,method):" in srv and "url.startswith('/api/quote-records'):return ('quotedata','quotation') if read else ('quotedata',)" in (ROOT / 'backend' / 'access_control.py').read_text(encoding='utf-8'))
check('1C53: no master list routes any more', '/api/master-data' not in srv and not (ROOT / 'backend' / 'master_data.py').exists())
check('reviewing needs the Review right, not edit access', 'access.can_review(user) and (re.fullmatch(' in srv and 'quote-records)/[a-fA-F0-9-]{36}/review' in srv)
check('the quotation review is refused without the right', "if action=='coo_review' and not access.can_review(user):" in srv and 'record_review.NO_RIGHT' in srv)

# a name given a value inside do_GET / do_POST becomes local to the WHOLE handler: a module name used that way breaks
# every other route that uses the module (1C52 found `quotes` — the supplier portal — shadowed in do_GET)
import symtable   # noqa: E402
_st = symtable.symtable(srv, 'server.py', 'exec')
_glob = {n.get_name() for n in _st.get_symbols() if n.is_imported() or n.is_assigned()}
_known = {'exc', 'row', 'answer', 'cloud_store', 'quotation_lcl2026_import', 'Path', 'fee_list_live_refresh', 'unified_excel'}   # used only after their own import
_clash = {}
for _h in next(c for c in _st.get_children() if c.get_name() == 'Handler').get_children():
    if _h.get_name() in ('do_GET', 'do_POST', 'do_DELETE'):
        _clash[_h.get_name()] = sorted(n.get_name() for n in _h.get_symbols() if n.is_local() and not n.is_parameter() and n.get_name() in _glob and n.get_name() not in _known)
check('no request handler shadows a module name', not any(_clash.values()), _clash)

# ── the pages ──────────────────────────────────────────────────────────────────────────────
idx = read('index.html')
check('the review helper loads fresh; the master list panel is gone', bool(re.search(r'bm_review\.js\?v=1C(?:5|6)\d', idx)) and 'master_data_ui' not in idx
      and not (WEB / 'master_data_ui.js').exists() and not (WEB / 'master_data_ui.css').exists())
check('the journey toolbar is not on the Master List page', '#bmActiveFilters,.controlbar){display:none!important}' in read('bm_nav_1c50.css') and bool(re.search(r'bm_nav_1c50\.css\?v=1C(5[3-9]|6\d)', idx)))
rv = read('request_view.js')
check('Request has Requests | Quote records, and the hidden one is really hidden', 'data-rq="records"' in rv and '#trApp[hidden]' in rv and '#qrApp[hidden]' in rv)
qr = read('quote_records.js')
check('a quote record: 1 supplier name, 2 From and To, 3 scan', all(x in qr for x in ('Supplier name <em>*</em>', 'From <em>*</em>', 'To <em>*</em>', 'data-qfile', 'qr-stepno')))
check('From / To from the place suggestions, projects already used offered', 'P.attach(input' in qr and 'data-qplace="origin"' in qr and 'qrProjects' in qr and 'api(\'/api/master-data' not in qr)
check('the scan fills the quotation no., date and validity', 'isoDate(meta.date)' in qr and 'validTo(meta.validity' in qr and '.meta ||' in qr)
check('one click, one review', 'S.reviewing' in qr)
tr = read('trip_requests.js')
check('a request types From / To again (place suggestions) and offers the projects already used', 'data-routepick' not in tr and 'masterRoutes' not in tr
      and 'list="trProjects"' in tr and "/api/master-data" not in tr)
check('a request has the number of trips (− n + stepper)', 'name="trips"' in tr and 'data-trips="1"' in tr and 'd.trips!==undefined' in tr)
check('the quotation it creates multiplies by the trips', '(l.qty||1)*(t.trips||1)' in tr)
check('the comparison of quote records is on the supplier-rates step', 'qrCompareHtml(t)' in tr and '/api/quote-records/compare?tripId=' in tr)
check('who reviewed a request shows under its title on every step', "BMReview.strip(t,{id:t.id})" in tr)
rvj = read('bm_review.js')
check('one review is enough: another reviewer only adds his own', '✓ Add my review' in rvj and 'strip,' in rvj)
adm = read('admin_accounts.js')
check('User Management has the Review right as Yes / No', "review: ['Review records'" in adm and "['edit', 'Yes — can mark as reviewed']" in adm)
qwh = read('quotation_workbench.html')
check('the quotation approval card: Review for anyone with the right', 'data-approval-role="review"' in qwh and bool(re.search(r'bm_review\.js\?v=1C(?:5|6)\d', qwh)))
check('the invoice review page loads the review helper', bool(re.search(r'bm_review\.js\?v=1C(?:5|6)\d', read('invoice_verification.html'))))

# ── the database part ─────────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quote_records as QR   # noqa: E402
    import trip_requests as T   # noqa: E402
    import db_backend as db   # noqa: E402

    admin = {'id': 9200, 'role': 'admin', 'displayName': 'Example Admin', 'permissions': {}}
    user = dict(plain_user)
    tag = uuid.uuid4().hex[:6].upper()
    made = {'records': [], 'trips': []}
    FROM, TO = f'ZQX Depot {tag}', f'ZQX Wharf {tag}'
    G_FROM, G_TO = {'lat': 1.45, 'lon': 103.90, 'name': FROM, 'area': 'Example State'}, {'lat': 3.00, 'lon': 101.40, 'name': TO}
    try:
        # requests: free From / To again, number of trips
        t1 = T.save({'customer': 'Example Customer', 'origin': FROM, 'destination': TO, 'trips': 3, 'project': f'ZQ{tag}T',
                     'originGeo': G_FROM, 'destinationGeo': G_TO,
                     'lorries': [{'type': '20T 40ft', 'qty': 2}, {'type': '10T 24ft', 'qty': 1}]}, user)
        made['trips'].append(t1['id'])
        check('a request keeps the From / To it was given (no master list)', t1['origin'] == FROM and t1['destination'] == TO and 'routeId' not in t1, t1)
        check('the number of trips is kept', t1['trips'] == 3)
        t2 = T.save({'customer': 'Example Customer', 'origin': f'zqx depot {tag}', 'destination': f'zqx wharf {tag}', 'trips': '', 'lorries': [{'type': '20T 40ft'}]}, user)
        made['trips'].append(t2['id'])
        check('no number of trips is one trip', t2['trips'] == 1)
        check('trips are a whole number 1 – 999', T._trips('12') == 12 and all(raises(lambda v=v: T._trips(v), ValueError, 'trips') for v in ('0', '1000', 'abc')))
        check('a new project number is fine', T.save({**{k: t2[k] for k in ('customer', 'origin', 'destination')}, 'id': t2['id'], 'project': f'NEW{tag}', 'lorries': [{'type': '20T 40ft'}]}, user)['project'] == f'NEW{tag}')

        # quote records
        check('a quote record needs the supplier', raises(lambda: QR.save({'origin': FROM, 'destination': TO, 'lines': [{'type': '20T 40ft', 'rate': 100}]}, user), ValueError, 'supplier'))
        check('a quote record needs From and To', raises(lambda: QR.save({'supplier': 'ACME Example', 'origin': FROM, 'lines': [{'type': '20T 40ft', 'rate': 100}]}, user), ValueError, 'From and To'))
        check('From and To cannot be the same place', raises(lambda: QR.save({'supplier': 'ACME Example', 'origin': 'Same', 'destination': ' same ', 'lines': [{'type': '20T 40ft', 'rate': 1}]}, user), ValueError, 'same place'))
        check('SST is 0 – 30 %', raises(lambda: QR.save({'supplier': 'ACME Example', 'origin': FROM, 'destination': TO, 'sstPercent': 45, 'lines': [{'type': '20T 40ft', 'rate': 1}]}, user), ValueError, 'SST'))
        a = QR.save({'supplier': 'ACME Example', 'origin': FROM, 'destination': TO, 'originGeo': G_FROM, 'destinationGeo': G_TO, 'quoteRef': 'EX-Q1', 'validUntil': '2099-12-31', 'sstPercent': 6,
                     'lines': [{'type': '20T 40ft', 'rate': '1,000.00'}, {'type': '10T 24ft', 'rate': 600}], 'source': {'name': 'example.pdf', 'sha': 'a' * 64}}, user)
        # written differently, but picked from the suggestions a few hundred metres away: the same route
        b = QR.save({'supplier': 'ZQX Example Haulage', 'origin': f'ZQX Depot Gate 2 {tag}', 'destination': f'ZQX Wharf Berth 3 {tag}',
                     'originGeo': {'lat': 1.452, 'lon': 103.902, 'name': f'ZQX Depot Gate 2 {tag}'}, 'destinationGeo': {'lat': 3.003, 'lon': 101.401, 'name': f'ZQX Wharf Berth 3 {tag}'},
                     'validUntil': '2099-12-31', 'lines': [{'type': '22T 40ft', 'rate': 1050}, {'type': '10T 24ft', 'rate': 640}]}, user)
        c = QR.save({'supplier': 'GO Example', 'origin': f'zqx  depot {tag}', 'destination': f'ZQX-WHARF {tag}', 'lines': [{'type': '20T 40ft', 'rate': 900}]}, user)
        far = QR.save({'supplier': 'Example Far Away', 'origin': f'Elsewhere {tag}', 'destination': TO, 'originGeo': {'lat': 1.60, 'lon': 103.90, 'name': f'Elsewhere {tag}'},
                       'destinationGeo': G_TO, 'lines': [{'type': '20T 40ft', 'rate': 10}, {'type': '10T 24ft', 'rate': 10}]}, user)
        made['records'] += [a['id'], b['id'], c['id'], far['id']]
        check('quote records are numbered and valid', re.fullmatch(r'QR-\d{4}|QR?\d{4}(\d{2})?-\d{2,3}', a['recordNo']) and a['state'] == 'Valid' and a['origin'] == FROM and a['originGeo']['area'] == 'Example State')   # 1C85: Q2612-01 (by the month)
        check('rates with thousands separators are read', a['lines'][0]['rate'] == 1000.0 and a['lines'][0]['uom'] == 'TRIP')
        cmp = QR.compare(t1)
        by = {s['supplier']: s for s in cmp['suppliers']}
        check('the same route: same names in other capitals / spacing, or map points within a few km',
              {'ACME Example', 'ZQX Example Haulage', 'GO Example'} <= set(by), sorted(by))
        check('… not a place 17 km away', 'Example Far Away' not in by, sorted(by))
        check('the comparison is trips × number of each vehicle × rate', cmp['trips'] == 3 and by['ACME Example']['total'] == 3 * (2 * 1000 + 600)
              and by['ACME Example']['lines'][0]['qty'] == 6, by.get('ACME Example'))
        check('a bigger lorry of the same length fits', by['ZQX Example Haulage']['lines'][0]['quoted'] == '22T 40ft' and by['ZQX Example Haulage']['complete'])
        check('a supplier without a rate for a vehicle is incomplete', not by['GO Example']['complete'] and by['GO Example']['missing'] == ['10T 24ft'])
        check('the cheapest complete offer counts the SST', by['ACME Example']['totalWithSst'] == round(7800 * 1.06, 2)
              and cmp['cheapest'] == 'ZQX Example Haulage', [(s['supplier'], s['totalWithSst']) for s in cmp['suppliers']])
        QR.withdraw(b['id'], user)
        check('a withdrawn record is not compared', 'ZQX Example Haulage' not in {s['supplier'] for s in QR.compare(t1)['suppliers']})
        QR.withdraw(b['id'], user, back=True)
        check('… and back after a restore', 'ZQX Example Haulage' in {s['supplier'] for s in QR.compare(t1)['suppliers']})

        # reviews on records: the right, once per person, everybody sees them; a change asks for a new review
        check('reviewing a quote record needs the right', raises(lambda: QR.review(a['id'], '', user), PermissionError))
        QR.review(a['id'], 'ok', coo)
        check('the same reviewer cannot review twice', raises(lambda: QR.review(a['id'], '', coo), ValueError, 'already reviewed'))
        r2 = QR.review(a['id'], '', rev_user)
        check('two reviewers, both shown', [x['by'] for x in r2['reviews']] == ['Example COO', 'Example Reviewer'])
        changed = QR.save({**{k: a[k] for k in ('supplier', 'origin', 'destination', 'quoteRef', 'validUntil', 'sstPercent', 'source')}, 'id': a['id'],
                           'lines': [{'type': '20T 40ft', 'rate': 1100}, {'type': '10T 24ft', 'rate': 600}]}, user)
        check('a changed rate asks for a new review', not changed.get('reviews'))
        tr_rev = T.review(t1['id'], '', rev_user)
        check('a request is reviewed the same way', [x['by'] for x in tr_rev.get('reviews') or []] == ['Example Reviewer'])
        check('… once per person', raises(lambda: T.review(t1['id'], '', rev_user), Exception, 'already reviewed'))
        check('… and not without the right', raises(lambda: T.review(t1['id'], '', user), PermissionError))
    finally:
        for tid in made['trips']:
            try:
                T.delete(tid, admin)
            except Exception:   # noqa: BLE001
                pass
        with db.connect(QR.DB, timeout=20) as cx:
            for i in made['records']:
                cx.execute('DELETE FROM bm_quote_records WHERE id=?', (i,))
            cx.commit()

print(f'1C52: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
