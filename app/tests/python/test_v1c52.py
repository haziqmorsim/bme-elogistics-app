"""1C52 tests (the meeting points): a master list of projects and From → To routes that only a system administrator
adds to; quote records (supplier name, a route from the master list, the scanned quotation's rates); requests with
the number of trips and of each vehicle that compare the suppliers' quote records; two approval layers and a Review
right set per account — one review is enough and everyone sees who reviewed (name, role, date).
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

check('approved invoice → the reviewers are asked', wn.ROUTES['verification']['COO_APPROVED'][0] == ('reviewer',))
check('reviewed invoice → manager and the reviewers are told', wn.ROUTES['verification']['COO_REVIEWED'][0] == ('manager', 'reviewer'))
check('quotation: the same', wn.ROUTES['quotation']['Finalized'][0] == ('reviewer',) and wn.ROUTES['quotation']['COO Reviewed'][0] == ('manager', 'reviewer'))
check('the manager still approves (two layers)', wn.ROUTES['verification']['COO_REVIEW'][0] == ('manager',) and wn.ROUTES['quotation']['Manager Review'][0] == ('manager',))
perm = lambda role, p: {'role': role, 'permissions': json.dumps(p)}   # noqa: E731
check('who is a reviewer', wn._is(perm('coo', {}), 'reviewer') and wn._is(perm('user', {'review': 'edit'}), 'reviewer')
      and not wn._is(perm('user', {}), 'reviewer') and not wn._is(perm('admin', {'review': 'edit'}), 'reviewer'))
todo = {'kind': 'verification', 'stage': 'COO_APPROVED', 'body': 'To do: Please open it and press Review.'}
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
check('master list and quote records sit behind Quotation access', "elif url.startswith('/api/master-data') or url.startswith('/api/quote-records'):module='quotation'" in srv)
check('reviewing needs the Review right, not edit access', 'access.can_review(user) and (re.fullmatch(' in srv and 'quote-records)/[a-fA-F0-9-]{36}/review' in srv)
check('the quotation review is refused without the right', "if action=='coo_review' and not access.can_review(user):" in srv and 'record_review.NO_RIGHT' in srv)
m = srv.index("if url=='/api/master-data':")
check('the master list GET reads the signed-in account (GET handlers have no `user`)', 'u=self._current_user()' in srv[m:m + 400]
      and "user['role']" not in srv[m:m + 900])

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
check('Master List panel and review helper load fresh', 'master_data_ui.js?v=1C52' in idx and 'master_data_ui.css?v=1C52' in idx and 'bm_review.js?v=1C52' in idx)
md = read('master_data_ui.js')
check('only administrators get the add / change buttons', 'S.canEdit ?' in md and 'data-mdl="add-route"' in md and "S.canEdit = !!d.canEdit" in md)
check('the route dialog uses the place suggestions (road distance for requests) inside the modal', 'BMPlaces.attach(inp' in md and 'd.append(box)' in md
      and 'document.body.append(adopted)' in md and 'distanceKm' in md)
check('the import list can be filtered; "select all" ticks what is shown', 'data-imp-q' in md and 'Select all shown' in md)
mcss = read('master_data_ui.css')
check('the journey toolbar is not on the Master List page', 'body:is([data-bm-view="manage"],[data-bm-view="master"]) .workspace>section.main>.controlbar{display:none!important}' in mcss)
rv = read('request_view.js')
check('Request has Requests | Quote records, and the hidden one is really hidden', 'data-rq="records"' in rv and '#trApp[hidden]' in rv and '#qrApp[hidden]' in rv)
qr = read('quote_records.js')
check('a quote record: 1 supplier name, 2 route, 3 scan', all(x in qr for x in ('Supplier name <em>*</em>', 'From → To <em>*</em>', 'data-qfile', 'qr-stepno')))
check('the scan fills the quotation no., date and validity', 'isoDate(meta.date)' in qr and 'validTo(meta.validity' in qr and '.meta ||' in qr)
check('one click, one review', 'S.reviewing' in qr)
tr = read('trip_requests.js')
check('a request picks its route and project from the master list', 'data-routepick' in tr and 'masterProjects()' in tr)
check('a request has the number of trips (− n + stepper)', 'name="trips"' in tr and 'data-trips="1"' in tr and 'd.trips!==undefined' in tr)
check('the quotation it creates multiplies by the trips', '(l.qty||1)*(t.trips||1)' in tr)
check('the comparison of quote records is on the supplier-rates step', 'qrCompareHtml(t)' in tr and '/api/quote-records/compare?tripId=' in tr)
check('who reviewed a request shows under its title on every step', "BMReview.strip(t,{id:t.id})" in tr)
rvj = read('bm_review.js')
check('one review is enough: another reviewer only adds his own', '✓ Add my review' in rvj and 'strip,' in rvj)
adm = read('admin_accounts.js')
check('User Management has the Review right as Yes / No', "review: 'Review records" in adm and "['edit', 'Yes — can mark as reviewed']" in adm)
qwh = read('quotation_workbench.html')
check('the quotation approval card: Review for anyone with the right', 'data-approval-role="review"' in qwh and 'bm_review.js?v=1C52' in qwh)
check('the invoice review page loads the review helper', 'bm_review.js?v=1C52' in read('invoice_verification.html'))

# ── the database part ─────────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import master_data as MD   # noqa: E402
    import quote_records as QR   # noqa: E402
    import trip_requests as T   # noqa: E402
    import db_backend as db   # noqa: E402

    admin = {'id': 9200, 'role': 'admin', 'displayName': 'Example Admin', 'permissions': {}}
    user = dict(plain_user)
    tag = uuid.uuid4().hex[:6].upper()
    made = {'master': [], 'records': [], 'trips': []}
    try:
        # master list
        check('only an administrator adds to the master list', raises(lambda: MD.save('route', {'from': 'A', 'to': 'B'}, user), PermissionError, 'system administrator'))
        rt = MD.save('route', {'from': f'ZQX Depot {tag}', 'to': f'ZQX Wharf {tag}', 'notes': '',
                               'fromGeo': {'lat': 1.5, 'lon': 103.9, 'name': f'ZQX Depot {tag}', 'area': 'Example State', 'kind': 'port'},
                               'toGeo': {'lat': 3.0, 'lon': 101.4, 'name': f'ZQX Wharf {tag}'}, 'distanceKm': 350.25}, admin)
        made['master'].append(rt['id'])
        check('a route keeps its map points and road distance', rt['fromGeo']['area'] == 'Example State' and rt['distanceKm'] == 350.2 and rt['active'] is not False)
        pj = MD.save('project', {'projectNo': f'zq{tag}t', 'name': 'Example project', 'customer': 'Example Customer'}, admin)
        made['master'].append(pj['id'])
        check('project numbers are kept in capitals', pj['projectNo'] == f'ZQ{tag}T')
        check('the same route twice is refused, named as stored', raises(lambda: MD.save('route', {'from': f'zqx depot {tag}', 'to': f' ZQX  wharf {tag}'}, admin),
                                                                       MD.Conflict, f'ZQX Depot {tag} → ZQX Wharf {tag} is already'))
        check('From and To cannot be the same place', raises(lambda: MD.save('route', {'from': 'Same', 'to': 'same'}, admin), ValueError, 'same place'))
        check('a route is found whatever the case', (MD.route_for(f'zqx depot {tag}', f'ZQX WHARF {tag}') or {}).get('id') == rt['id'])
        check('a project is known whatever the case', MD.project_known(f'zq{tag}T'))
        MD.set_active(rt['id'], False, admin)
        check('an archived route is no longer offered', not any(x['id'] == rt['id'] for x in MD.listing()['routes'])
              and any(x['id'] == rt['id'] for x in MD.listing(include_archived=True)['routes']))
        check('… and adding it again says to restore it', raises(lambda: MD.save('route', {'from': f'ZQX Depot {tag}', 'to': f'ZQX Wharf {tag}'}, admin), MD.Conflict, 'restore it instead'))
        MD.set_active(rt['id'], True, admin)
        imp = MD.import_items([{'kind': 'route', 'from': f'ZQX Yard {tag}', 'to': f'ZQX Wharf {tag}', 'uses': 3},
                               {'kind': 'route', 'from': f'ZQX Depot {tag}', 'to': f'ZQX Wharf {tag}', 'uses': 1}], admin)
        check('import adds the new ones and leaves out what is there', imp['added'] == 1 and len(imp['skipped']) == 1, imp)
        made['master'] += [x['id'] for x in MD.listing()['routes'] if x['from'] == f'ZQX Yard {tag}']

        # requests: route and project from the master list, number of trips
        check('a request cannot write a new route when the master list has routes',
              raises(lambda: T.save({'customer': 'Example Customer', 'origin': f'Nowhere {tag}', 'destination': f'Elsewhere {tag}', 'lorries': [{'type': '20T 40ft'}]}, user),
                     ValueError, 'only a system administrator can add a new route'))
        t1 = T.save({'customer': 'Example Customer', 'routeId': rt['id'], 'origin': 'ignored', 'destination': 'ignored', 'trips': 3, 'project': f'ZQ{tag}T',
                     'lorries': [{'type': '20T 40ft', 'qty': 2}, {'type': '10T 24ft', 'qty': 1}]}, user)
        made['trips'].append(t1['id'])
        check('the master route fills From and To (and its map points)', t1['origin'] == f'ZQX Depot {tag}' and t1['destination'] == f'ZQX Wharf {tag}'
              and t1['routeId'] == rt['id'] and (t1.get('originGeo') or {}).get('lat') == 1.5, t1)
        check('the number of trips is kept', t1['trips'] == 3)
        t3 = T.save({'customer': 'Example Customer', 'routeId': rt['id'], 'project': f'zq{tag.lower()}t', 'lorries': [{'type': '20T 40ft'}]}, user)
        made['trips'].append(t3['id'])
        check('the project is written as in the master list', t3['project'] == f'ZQ{tag}T', t3.get('project'))
        t2 = T.save({'customer': 'Example Customer', 'origin': f'zqx depot {tag}', 'destination': f'zqx wharf {tag}', 'trips': '', 'lorries': [{'type': '20T 40ft'}]}, user)
        made['trips'].append(t2['id'])
        check('the same route typed differently is the master route', t2['routeId'] == rt['id'] and t2['origin'] == f'ZQX Depot {tag}')
        check('no number of trips is one trip', t2['trips'] == 1)
        check('trips are a whole number 1 – 999', T._trips('12') == 12 and all(raises(lambda v=v: T._trips(v), ValueError, 'trips') for v in ('0', '1000', 'abc')))
        check('a project not in the master list is refused',
              raises(lambda: T.save({'customer': 'Example Customer', 'routeId': rt['id'], 'project': f'NOPE{tag}', 'lorries': [{'type': '20T 40ft'}]}, user),
                     ValueError, 'only a system administrator can add a new project'))

        # quote records
        check('a quote record needs the supplier', raises(lambda: QR.save({'routeId': rt['id'], 'lines': [{'type': '20T 40ft', 'rate': 100}]}, user), ValueError))
        check('a quote record needs a route from the master list',
              raises(lambda: QR.save({'supplier': 'ACME Example', 'origin': f'Nowhere {tag}', 'destination': 'X', 'lines': [{'type': '20T 40ft', 'rate': 100}]}, user), ValueError))
        check('SST is 0 – 30 %', raises(lambda: QR.save({'supplier': 'ACME Example', 'routeId': rt['id'], 'sstPercent': 45, 'lines': [{'type': '20T 40ft', 'rate': 1}]}, user), ValueError, 'SST'))
        a = QR.save({'supplier': 'ACME Example', 'routeId': rt['id'], 'quoteRef': 'EX-Q1', 'validUntil': '2099-12-31', 'sstPercent': 6,
                     'lines': [{'type': '20T 40ft', 'rate': '1,000.00'}, {'type': '10T 24ft', 'rate': 600}], 'source': {'name': 'example.pdf', 'sha': 'a' * 64}}, user)
        b = QR.save({'supplier': 'ZQX Example Haulage', 'routeId': rt['id'], 'validUntil': '2099-12-31', 'lines': [{'type': '22T 40ft', 'rate': 1050}, {'type': '10T 24ft', 'rate': 640}]}, user)
        c = QR.save({'supplier': 'GO Example', 'routeId': rt['id'], 'lines': [{'type': '20T 40ft', 'rate': 900}]}, user)
        made['records'] += [a['id'], b['id'], c['id']]
        check('quote records are numbered and valid', re.fullmatch(r'QR-\d{4}', a['recordNo']) and a['state'] == 'Valid' and a['origin'] == f'ZQX Depot {tag}')
        check('rates with thousands separators are read', a['lines'][0]['rate'] == 1000.0 and a['lines'][0]['uom'] == 'TRIP')
        cmp = QR.compare(t1)
        by = {s['supplier']: s for s in cmp['suppliers']}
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
        changed = QR.save({**{k: a[k] for k in ('supplier', 'routeId', 'quoteRef', 'validUntil', 'sstPercent', 'source')}, 'id': a['id'],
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
        with db.connect(MD.DB, timeout=20) as cx:
            for i in made['records']:
                cx.execute('DELETE FROM bm_quote_records WHERE id=?', (i,))
            for i in made['master']:
                cx.execute('DELETE FROM bm_master_data WHERE id=?', (i,))
            cx.commit()

print(f'1C52: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
