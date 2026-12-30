"""1C36: Request · Trips (vehicle types, similar trips, price history per supplier, supplier quotations used once) and
the two-level approval (1 Prepared By → 2 Approved By the manager; the COO only marks it reviewed). Synthetic data only;
the database parts run against the TEST database only."""
import os, sys, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
passed = failed = 0
def check(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, detail)

import trip_requests as T
import cost_history

# ── vehicle types (same rules as web/bm_lorry.js) ──
for text, kind, label in [('20T 40ft', 'lorry', '20T 40ft'), ('40 ft, below 22T', 'lorry', '22T 40ft'), ('50T mobile crane', 'crane', '50T crane'),
                          ('40HC container', 'container', '40HC container'), ('35T low loader 3-axle', 'lowloader', '35T low loader 3-axle'),
                          ("Prime mover + 40' trailer", 'primemover', '40ft prime mover'), ('10-wheeler', 'lorry', '10-wheeler'), ('5T forklift', 'forklift', '5T forklift')]:
    p = T.lorry(text)
    check('parse ' + text, p['kind'] == kind and p['label'] == label and p['known'], p)
fit = lambda w, o: T.lorry_fits(T.lorry(w), T.lorry(o))[0]
check('bigger lorry fits, smaller not', fit('20T 40ft', '22T 40ft') > 80 and fit('20T 40ft', '10T 40ft') == 0)
check('a crane is not a lorry', fit('20T 40ft', '50T crane') == 0 and fit('50T crane', '50 ton crane') == 100)
check('container length', fit('40ft container', '20ft container') == 0 and fit('40ft container', "40' container") == 100)
check('quotation number on the quote', T.quote_ref('Ref No : EX26-Q001  Date : 01/12/2026') == 'EX26-Q001' and T.quote_ref('Date: 01/12/2026') == '')
check('weak numbers are not used as keys', T.strong_ref('Q1') == '' and T.strong_ref('EX26-Q001') == 'EX26Q001')
try:
    T._lorries([])
    check('a trip needs a vehicle', False)
except ValueError:
    check('a trip needs a vehicle', True)
check('free text vehicle allowed', T._lorries([{'type': 'Example brand open truck', 'qty': 2}])[0]['qty'] == 2)

# ── price history: same route, the same way round (1D45: the trip back is another trip), same vehicle type, per supplier ──
def q(n, date, orig, dest, rows):
    return {'id': 'q' + n, 'quotationNumber': 'Q-T' + n, 'meta': {'date': date, 'origin': orig, 'destination': dest, 'project': 'PX'},
            'suppliers': [{'id': 'a', 'name': 'Alpha Example Haulage'}, {'id': 'b', 'name': 'BETA EXAMPLE SDN BHD'}],
            'sections': [{'rows': [{'id': 'r%d' % i, 'name': nm, 'bids': {'a': {'rate': str(ra), 'qty': '1', 'uom': u, 'fx': '1'},
                                                                          'b': {'rate': str(rb), 'qty': '1', 'uom': u, 'fx': '1'}}}
                                   for i, (nm, ra, rb, u) in enumerate(rows)]}]}
docs = [q('1', '2026-01-05', 'Example Yard', 'Example Port', [('Transportation — 20T 40ft', 1000, 990, 'TRIP'), ('Crane hire — 50T crane', 2000, 2100, 'DAY')]),
        q('2', '2026-06-05', 'Example Port', 'Example Yard', [('Transportation — 20T 40ft', 1100, 1050, 'TRIP'), ('Transportation — 22T 40ft', 1150, 1120, 'TRIP')]),
        q('3', '2026-07-05', 'Example Yard', 'Other Town', [('Transportation — 20T 40ft', 500, 480, 'TRIP')]),
        q('6', '2026-08-05', 'Example Yard', 'Example Port', [('Transportation — 20T 40ft', 1200, 1180, 'TRIP')])]
E = cost_history.normalise_sources(quotations=docs)
h = T.history(E, 'Example Yard', 'Example Port', '20T 40ft')
alpha = next((s for s in h['suppliers'] if s['supplier'].startswith('Alpha')), None)
check('history per supplier, the same way round, oldest first', alpha and [p['rate'] for p in alpha['points']] == [1000, 1200], h)
check('1D45: the trip back is not in it, and is said to be left out', all(p['rate'] not in (1100, 1050) for s in h['suppliers'] for p in s['points']) and h['left'].get('way') and any(r['why'] == 'way' and r['rate'] == 1100 for r in h['leftRows']), h['left'])
check('another route is not in the history', all(p['rate'] not in (500, 480) for s in h['suppliers'] for p in s['points']))
check('a different size is not in the history', all(p['rate'] not in (1150, 1120) for s in h['suppliers'] for p in s['points']))
check('close sizes only when asked', any(p['rate'] == 1150 and not p['sameType'] for s in T.history(E, 'Example Port', 'Example Yard', '20T 40ft', 4)['suppliers'] for p in s['points']))
check('a crane has its own history', [p['rate'] for s in T.history(E, 'Example Yard', 'Example Port', '50T crane')['suppliers'] for p in s['points']] in ([2000, 2100], [2100, 2000]))
check('the quotation being compared is left out', all(p['ref'] != 'Q-T6' for s in T.history(E, 'Example Yard', 'Example Port', '20T 40ft', 0, 'Q-T6')['suppliers'] for p in s['points']))
check('latest / min / max / median', alpha and alpha['latest']['rate'] == 1200 and alpha['min'] == 1000 and alpha['max'] == 1200 and alpha['median'] == 1100)

# ── 1C38: history of any fee line (no vehicle needed), per supplier ──
sea = [q('4', '2026-02-01', 'Example Port', 'Other Port', [('THC 20GP', 650, 700, 'CNTR'), ('Ocean freight 20GP', 1200, 1250, 'CNTR')]),
       q('5', '2026-08-01', 'Example Port', 'Other Port', [('THC 20GP', 680, 690, 'CNTR'), ('Bill of lading fee', 150, 160, 'BL')])]
E2 = cost_history.normalise_sources(quotations=sea)
fh = T.fee_history(E2, 'THC 20GP', 'Example Port', 'Other Port', '20GP', 'CNTR')
fa = next((s for s in fh['suppliers'] if s['supplier'].startswith('Alpha')), None)
check('fee history without a vehicle', fa and [p['rate'] for p in fa['points']] == [650, 680], fh)
check('fee history keeps other fees out', all(p['rate'] not in (1200, 1250, 150, 160) for s in fh['suppliers'] for p in s['points']))
check('fee history leaves this quotation out', all(p['ref'] != 'Q-T5' for s in T.fee_history(E2, 'THC 20GP', 'Example Port', 'Other Port', '20GP', 'CNTR', 'Q-T5')['suppliers'] for p in s['points']))
try:
    T.fee_history(E2, '')
    check('fee history needs a fee', False)
except ValueError:
    check('fee history needs a fee', True)

# ── 1C38: a supplier quotation used before is found by its content (another file, a photo, before the register) ──
import invoice_verification as iv
_index = iv.quotation_index
iv.quotation_index = lambda: [{'id': 'qa', 'quotationNumber': 'Q-EX1', 'project': 'PX',
                               'suppliers': [{'name': 'Alpha Example Haulage', 'rows': [{'description': 'Transportation — 20T 40ft', 'rate': 1000.0},
                                                                                       {'description': 'Crane hire — 50T crane', 'rate': 2000.0},
                                                                                       {'description': 'Permit', 'rate': 80.0}]},
                                             {'name': 'Beta Example Sdn Bhd', 'rows': [{'description': 'Transportation — 20T 40ft', 'rate': 990.0}]}]}]
try:
    lines = [{'description': 'Lorry 22T 40ft', 'rate': '1,000.00'}, {'description': '50 ton mobile crane', 'rate': 2000}, {'description': 'Permit', 'rate': 80}]
    r = T.check_content('ALPHA EXAMPLE HAULAGE SDN BHD', lines)
    check('the same quotation again is blocked', r['block'] and r['block'][0]['quotationNumber'] == 'Q-EX1' and r['block'][0]['matched'] == 3, r)
    check('the same quotation itself is not blocked', T.check_content('Alpha Example Haulage', lines, 'qa') == {'block': [], 'warn': []})
    r = T.check_content('Gamma Example Transport', [{'description': 'Transportation 20T 40ft', 'rate': 1000}, {'description': 'Toll', 'rate': 55}])
    check('another supplier with one equal rate is not blocked', not r['block'] and not r['warn'], r)
    r = T.check_content('Alpha Example Haulage', [{'description': 'Transportation 20T 40ft', 'rate': 1000}, {'description': 'Escort', 'rate': 300}])
    check('half the lines equal is a warning', not r['block'] and r['warn'], r)
    r = T.check_content('Alpha Example Haulage', [{'description': 'Transportation 20T 40ft', 'rate': 1100}, {'description': 'Crane hire 50T', 'rate': 2200}])
    check('new rates are a new quotation', r == {'block': [], 'warn': []}, r)
finally:
    iv.quotation_index = _index

src = (ROOT / 'server.py').read_text(encoding='utf-8')
check('extract says where a supplier quotation was used', "out['usedBefore']=trip_requests.check_used(" in src)
# 1C52: the review route comes first (the Review right is enough for it), every other trip route needs Quotation edit
# 1D21: only looking for similar trips (it changes nothing) needs no more than view access
check('trip routes behind Quotation (or, 1C95, Quote Data) edit access', "if url.startswith('/api/quotation-trips'):" in src and "access.allowed_any(user,('quotation','quotedata'),'view' if url=='/api/quotation-trips/similar' else 'edit')" in src.split("if url.startswith('/api/quotation-trips'):")[1][:1800])
check('PDF scans take turns (PyMuPDF is not thread-safe)', '_PDF_TURN=_pdf_turn.TURN' in src and 'with _PDF_TURN:' in src)
cs = (ROOT / 'backend' / 'cloud_store.py').read_text(encoding='utf-8')
# 1C43: the hosted start now downloads only the small data files and the workbook list — the big workbook and the
# quotation import payloads are fetched when used
check('cloud server: no whole-bucket download, upload-only background pass', 'upload_only = hosted() and only is None' in cs
      and "rel == 'excel_source_library/versions/manifest.json'" in cs and 'rel not in LAZY_DATA' in cs)
# 1C52: reviewing is the Review right (User Management) — the COO has it unless taken away, others when given
check('COO only reviews', "'coo_review':('user','manager','coo','admin')}" in src and "if action in ('to_coo','to_preparing','finalize'):" in src   # 1C91: approving is the Approve right
      and 'if action==\'coo_review\' and not access.can_review(user)' in src)
wb = (ROOT / 'web' / 'quotation_workbench.js').read_text(encoding='utf-8')
check('a quotation from a trip has 2 to 6 suppliers', 'while(sups.length<(ok.length?2:3))' in (ROOT / 'web' / 'trip_requests.js').read_text(encoding='utf-8'))
check('workbench refuses a used supplier quotation', 'Duplicate quotation — this supplier quotation' in wb and "'X-Quotation-Id':doc?.id||''" in wb)
js = (ROOT / 'web' / 'trip_requests.js').read_text(encoding='utf-8')
check('1C37: earlier vehicles, customers and places come back as suggestions', 'Recently used' in js and 'trCustomers' in js and 'tripPlaces' in js and 'data-place="origin"' in js)
check('1C37: one delegated set of listeners (no double clicks after a re-render)', 'function bind()' in js and js.count('host.addEventListener(') >= 5)
check('1C37: Request sits inside WORKSPACE, under Quotation', '.viewtab[data-view="request"]{order:14!important}' in (ROOT / 'web' / 'left_nav.css').read_text(encoding='utf-8'))
qt = (ROOT / 'backend' / 'quotation_templates.py').read_text(encoding='utf-8')
check('1C37: the quotation library shows the vehicle itself, not “Lorry / truck”', "tags.add('Land transport')" in qt and 'vehicles.add(v' in qt)
check('everything in English', not any('一' <= ch <= '鿿' for f in ('trip_requests.js', 'quotation_workbench.js', 'bm_history_chart.js', 'bm_lorry.js')
                                         for ch in (ROOT / 'web' / f).read_text(encoding='utf-8')))

if os.environ.get('BM_V157A_DB_TESTS') != '1':
    print(f'V1C36 TRIPS / WORKFLOW TESTS: {passed} passed, {failed} failed (TEST database not enabled for the rest)')
    sys.exit(1 if failed else 0)

import quotation_board, invoice_verification as iv, db_backend as db
user = {'id': 9101, 'role': 'user', 'username': 'user@example.test', 'displayName': 'Test User'}
manager = {'id': 9102, 'role': 'manager', 'username': 'manager@example.test', 'displayName': 'Test Manager'}
coo = {'id': 9103, 'role': 'coo', 'username': 'coo@example.test', 'displayName': 'Test COO'}

# ── trips ──
t1 = T.save({'customer': 'Example Customer Sdn Bhd', 'origin': 'Example Yard', 'destination': 'Example Port', 'validUntil': '2026-12-31',
             'lorries': [{'type': '20T 40ft', 'qty': 1}, {'type': '50 ton mobile crane', 'qty': 1}]}, user)
check('trip numbered and kept', t1['tripNo'].startswith('T-') and t1['lorries'][1]['type'] == '50T crane' and t1['status'] == 'New', t1)
t2 = T.save({'customer': 'Example Customer', 'origin': 'Example Port', 'destination': 'Example Yard', 'lorries': [{'type': '20T 40ft'}]}, user)
check('numbers go up', int(t2['tripNo'][2:]) == int(t1['tripNo'][2:]) + 1)
sim = T.similar(t2)
check('the same route the other way round is found', any(m['kind'] == 'trip' and m['id'] == t1['id'] and m['sameRoute'] for m in sim['matches']), sim)
try:
    T.save({'customer': '', 'origin': 'a', 'destination': 'b', 'lorries': [{'type': '20T 40ft'}]}, user)
    check('customer required', False)
except ValueError:
    check('customer required', True)

# ── quotation workflow: 1 Prepared By → 2 Approved By (manager) → COO reviewed ──
qid = str(uuid.uuid4())
sid = str(uuid.uuid4())
doc = {'id': qid, 'version': 59, 'status': 'Preparing', 'managementDecision': {'status': 'Preparing'},
       'meta': {'project': 'PXTEST1C36', 'customer': 'Example Customer', 'origin': 'Example Yard', 'destination': 'Example Port', 'tripId': t1['id'],
                'validUntil': '2026-12-31', 'lorry': '20T 40ft'},
       'approvals': {}, 'suppliers': [{'id': sid, 'name': 'Alpha Example Haulage', 'tax': '0', 'discount': '0', 'sstAmount': '0'}, {'id': str(uuid.uuid4()), 'name': '', 'tax': '0', 'discount': '0', 'sstAmount': '0'}],
       'sections': [{'id': str(uuid.uuid4()), 'name': 'Transport', 'rows': [{'id': str(uuid.uuid4()), 'name': 'Transportation — 20T 40ft',
                     'bids': {sid: {'rate': '1000', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}}}]}]}
import threading, time
for th in threading.enumerate():          # the test database is SQLite: let the library snapshot finish writing first
    if th.name == 'bm-snapshot-store':
        th.join(10)
time.sleep(0.3)
saved = quotation_board.save_doc(doc, actor=user)
try:
    # the supplier quotation is taken for this quotation; another quotation cannot take it
    T.register('a' * 64, 'Alpha Example Haulage', 'EX26-Q001', qid, t1['id'], user)
    check('same quotation may use it again', T.check_used('a' * 64, '', 'EX26-Q001', qid) == [])
    used = T.check_used('a' * 64, '', '', str(uuid.uuid4()))
    check('same file refused elsewhere', used and used[0]['quotationId'] == qid and used[0]['match'] == 'same file', used)
    used = T.check_used('', '', 'ex26 q001', str(uuid.uuid4()))
    check('same quotation number refused elsewhere', used and used[0]['quotationNumber'] == saved.get('quotationNumber'), used)
    try:
        T.register('', 'Other', 'EX26-Q001', str(uuid.uuid4()), '', user)
        check('register refuses a used quotation', False)
    except PermissionError as e:
        check('register refuses a used quotation', 'cannot be used again' in str(e), e)
    T.link_quotation(t1['id'], qid, saved.get('quotationNumber'), 'create', user)
    check('trip points to its quotation', next(x for x in T.list_trips() if x['id'] == t1['id'])['quotationId'] == qid)
    try:
        quotation_board.decision_action(qid, 'coo_review', actor=coo)
        check('COO cannot review while it is being prepared', False)
    except quotation_board.QuotationConflict:
        check('COO cannot review while it is being prepared', True)
    quotation_board.decision_action(qid, 'to_manager', actor=user)
    r = quotation_board.decision_action(qid, 'coo_review', reason='Seen early', actor=coo)
    check('1C38 · COO reviews as soon as it is sent to the manager', r['quotation']['status'] == 'Manager Review' and r['quotation']['cooReview']['at'], r.get('status'))
    r = quotation_board.decision_action(qid, 'to_preparing', reason='Please check the crane rate again', actor=manager)
    check('returned to the user: the COO reviews the next version again', r['status'] == 'Preparing' and 'cooReview' not in r['quotation'])
    quotation_board.decision_action(qid, 'to_manager', actor=user)
    r = quotation_board.decision_action(qid, 'finalize', supplier_id=sid, actor=manager)
    check('2 · Approved By the manager finalizes and locks', r['status'] == 'Finalized')
    try:
        quotation_board.decision_action(qid, 'coo_review', actor=manager)
        check('only the COO reviews', False)
    except PermissionError:
        check('only the COO reviews', True)
    r = quotation_board.decision_action(qid, 'coo_review', reason='Looks fine', actor=coo)
    check('COO Reviewed', r['status'] == 'COO Reviewed' and r['quotation']['cooReview']['by'])
    lib = next(x for x in quotation_board.list_docs() if x['id'] == qid)
    check('library shows COO reviewed and the trip', lib['cooReviewed'] and lib['tripId'] == t1['id'] and lib['origin'] == 'Example Yard', lib)
    try:
        quotation_board.decision_action(qid, 'coo_review', actor=coo)
        check('reviewed once', False)
    except quotation_board.QuotationConflict:
        check('reviewed once', True)
finally:
    with db.connect(quotation_board.DB, timeout=10) as c:
        c.execute('DELETE FROM quotation_documents WHERE id=?', (qid,))
        c.execute("DELETE FROM bm_supplier_quote_registry WHERE quotation_id=?", (qid,))
        c.commit()
check('a deleted quotation frees its supplier quotation', T.check_used('a' * 64, '', 'EX26-Q001', '') == [])
for t in (t1, t2):
    T.delete(t['id'], {'role': 'admin', 'id': 1, 'username': 'admin'})

# ── AI Verification: the manager approves, the COO only reviews ──
rid = str(uuid.uuid4())
with db.connect(iv.DB, timeout=10) as c:
    iv._table(c)
    now = iv.utc()
    c.execute('INSERT INTO bm_invoice_verifications(id,quote_id,invoice_ref,supplier_id,payload,created_at,updated_at) VALUES(?,?,?,?,?,?,?)',
              (rid, str(uuid.uuid4()), 'TEST-1C36', 'sup', iv.packed({'id': rid, 'workflowStage': 'COO_APPROVED', 'lines': [{'description': 'Example fee'}]}), now, now))
    c.commit()
try:
    try:
        iv.transition_review(rid, 'coo_finalize', {}, coo)
        check('the COO does not approve', False)
    except PermissionError:
        check('the COO does not approve', True)
    try:
        iv.coo_review(rid, manager)
        check('only the COO marks reviewed', False)
    except PermissionError:
        check('only the COO marks reviewed', True)
    rec = iv.coo_review(rid, coo, 'Seen')
    check('COO reviewed an approved invoice', rec.get('cooReviewedAt') and rec.get('cooReviewedBy'))
    with db.connect(iv.DB, timeout=10) as c:
        c.execute('UPDATE bm_invoice_verifications SET payload=? WHERE id=?', (iv.packed({'id': rid, 'workflowStage': 'COO_REVIEW', 'lines': [{'description': 'Example fee'}]}), rid))
        c.commit()
    rec = iv.coo_review(rid, coo, 'Seen early')
    check('1C38 · COO reviews an invoice while it waits for the manager', rec.get('cooReviewedAt') and rec.get('workflowStage') == 'COO_REVIEW')
    with db.connect(iv.DB, timeout=10) as c:
        c.execute('UPDATE bm_invoice_verifications SET payload=? WHERE id=?', (iv.packed({'id': rid, 'workflowStage': 'USER_REVIEW', 'lines': [{'description': 'Example fee'}]}), rid))
        c.commit()
    try:
        iv.coo_review(rid, coo)
        check('not while the user is still checking it', False)
    except ValueError:
        check('not while the user is still checking it', True)
    check('approval roles are manager and admin', iv.APPROVER_ROLES == ('manager', 'admin') and iv.ROLE_QUEUE_STAGES.get('coo') == ())
finally:
    with db.connect(iv.DB, timeout=10) as c:
        c.execute('DELETE FROM bm_invoice_verifications WHERE id=?', (rid,))
        c.commit()
print(f'V1C36 TRIPS / WORKFLOW TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
