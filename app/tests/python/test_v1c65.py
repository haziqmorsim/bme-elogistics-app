"""1C65: quotation and request — reviews only through the Review action, a deleted quotation no longer hangs on its
request, the request → quotation → work order → delivery chain, approval auto-fill, totals in the list, safe autosave.
Synthetic data only; the database part runs only on the test database."""
import os
import sys
import json
import uuid
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


qwb = read('web/quotation_workbench.js')
srv = read('server.py')

# ── static: what the pages and the server say ───────────────────────────────────────────────────────────────────
check('a duplicate made in the editor is not reviewed (the review fields are not copied)',
      "for(const k of ['reviews','cooReview','cooReviewed','cooReviewedAt','cooReviewedBy','cooReviewedRole','totals'])delete copy[k];" in qwb)
check('deleting a quotation tells its request (server)', 'trip_requests.quotation_deleted(' in srv)


def doc(project='PB1234', trip=''):
    sid1, sid2 = str(uuid.uuid4()), str(uuid.uuid4())
    return {'id': str(uuid.uuid4()), 'version': 59, 'meta': {'project': project, 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN',
                                                              'destination': 'EXAMPLE SITE', 'tripId': trip},
            'suppliers': [{'id': sid1, 'name': 'Example Haulage'}, {'id': sid2, 'name': 'Sample Freight'}],
            'sections': [{'id': 's', 'name': 'Transport', 'rows': [{'id': 'r1', 'name': 'Transport 10T 24ft',
                                                                    'bids': {sid1: {'rate': '1000', 'qty': '1', 'uom': 'TRIP', 'fx': '1'},
                                                                             sid2: {'rate': '1200', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}}}]}]}


trq = read('web/trip_requests.js')
check('the manager can approve in the page (the old two-level gate no longer disables "Approve · Finalize & Lock")',
      "manager:['sendManager','finalizeQuotation','returnPrepare'" in qwb and "coo:['draftCooEmail']" in qwb
      and "id==='finalizeQuotation'?(/Manager Review|COO Review|Manager Approved/.test(stage)" in qwb)
check('approval: the lowest supplier that priced every fee is chosen for the manager; names filled in from the account',
      'function qxRecommended()' in qwb and "doc.meta.managerName=nm" in qwb and "doc.meta.preparedBy=nm" in qwb and 'id="finalSupplierWhy"' in read('web/quotation_workbench.html'))
check('safe autosave: kept on this computer, tried again, merged or asked on a conflict, offered back when reopened',
      'function svFailed(e,at)' in qwb and 'function svConflict(at)' in qwb and "const svKey=id=>'bm-qdraft-'+id;" in qwb and 'function svOffer(d)' in qwb
      and "x.status=r.status;throw x" in qwb and "window.addEventListener('online'" in qwb)
check('the list: price column (chosen / lowest complete), from which request, validity', 'function libPrice(x)' in qwb and 'function libChips(x,info)' in qwb
      and '<th scope="col" class="quotation-price-heading">Price</th>' in read('web/quotation_workbench.html') and 'doc.totals=qxTotalsSummary()' in qwb)
check('ask the suppliers for their rates: one e-mail per supplier written from the quotation', 'function qxRfqText(s)' in qwb and 'id="qxRfqBtn"' in qwb)
check('CBM / weight from a saved packing list; W/M lines follow the freight tons', 'function qxPackingPick(btn)' in qwb and "'/api/quotation-board/packing-list/totals'" in qwb
      and "'/api/quotation-board/packing-list/totals'" in srv and 'function qxQtyFollow(b)' in qwb)
check('a supplier quotation\'s printed validity becomes the quotation\'s', 'function qaValidUntil(text,base)' in qwb and 'taken from the supplier’s quotation' in qwb)
check('a project that already has a quotation is pointed out when a new one is started', "el.id='qtBDupe'" in qwb and 'data-qt-open' in qwb)
check('Request: where each request has got to (quotation → work order → delivery), with its buttons', 'function chainHtml(t)' in trq and "api('/api/quotation-trips/chains')" in trq
      and '[data-makewo],[data-opendl]' in trq and "'/api/quotation-trips/chains'" in srv)
check('the review stamp no longer lists its lead reviewer again under "also reviewed by"', 'const r = l.find(isCoo) || l[0];' in read('web/bm_review.js'))

import quotation_templates as qtpl
d0 = doc()
t0 = qtpl.doc_totals(d0)
check('the list\'s totals without the worksheet: Example Haulage RM 1,000, Sample Freight RM 1,200, both complete', [x['gross'] for x in t0['suppliers']] == [1000.0, 1200.0]
      and all(x['complete'] for x in t0['suppliers']) and t0['by'] == 'server', t0)
d1 = doc()
d1['suppliers'][0].update(discount='100', tax='6')
d1['sections'][0]['rows'].append({'id': 'r2', 'name': 'Crane', 'bids': {d1['suppliers'][0]['id']: {'rate': 'USD 100', 'qty': '1', 'uom': 'JOB', 'fx': '4.5'},
                                                                      d1['suppliers'][1]['id']: {'rate': '', 'qty': '1', 'uom': 'JOB', 'notApplicable': True}}})
t1 = qtpl.doc_totals(d1)['suppliers']
check('… with discount, SST % on the quoted charges, a USD line with its exchange rate and a "not applicable" line', t1[0]['gross'] == round(1450 - 100 + 1450 * 0.06, 2)
      and t1[0]['complete'] and t1[1]['gross'] == 1200.0 and t1[1]['na'] == 1 and t1[1]['complete'], t1)
d2 = doc()
d2['totals'] = {'suppliers': [{'id': 'x', 'name': 'From the worksheet', 'gross': 5, 'complete': True}]}
check('… the worksheet\'s own totals are used when saved with the quotation', qtpl.doc_totals(d2)['by'] == 'worksheet')

import trip_requests as trq_
ch = trq_.chains([{'id': 't1', 'quotationId': 'q1'}, {'id': 't2'}, {'id': 't3', 'quotationId': 'gone'}],
                 [{'id': 'q1', 'quotationNumber': 'Q-1', 'status': 'Finalized', 'tripId': 't1', 'selectedSupplierId': 's2'},
                  {'id': 'q1b', 'quotationNumber': 'Q-2', 'status': 'Preparing', 'tripId': 't1'}],
                 [{'id': 'q1', 'totals': {'suppliers': [{'id': 's1', 'name': 'A', 'gross': 900, 'complete': True}, {'id': 's2', 'name': 'B', 'gross': 950, 'complete': True}]}}],
                 [{'id': 'w1', 'woNo': 'WO26-0001', 'status': 'Issued', 'source': {'id': 'q1'}, 'signed': True, 'total': 950}],
                 [{'id': 'd1', 'no': 'DL-1', 'status': 'Delivered', 'woNo': 'WO26-0001', 'pod': True}])
check('the chain: approved with B (RM 950), its revision Q-2, work order WO26-0001, delivered', ch['t1']['stage'] == 'Delivered' and ch['t1']['quotation']['chosen'] == {'name': 'B', 'gross': 950}
      and [r['number'] for r in ch['t1']['revisions']] == ['Q-2'] and ch['t1']['workOrders'][0]['woNo'] == 'WO26-0001' and ch['t1']['deliveries'][0]['pod'], ch['t1'])
check('… a request without a quotation is "Requested"; one whose quotation is gone says so', ch['t2']['stage'] == 'Requested' and ch['t3']['missing'] and ch['t3']['quotation'] is None)


if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quotation_board as qb
    import trip_requests as tr
    import workorders as wos
    def all_trips():   # straight from the table (the list's snapshot cache is not what is tested here)
        with tr._conn() as c:
            return tr._all_trips(c)
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}

    # reviews belong to the Review action
    d = doc()
    d['reviews'] = [{'by': 'Forged COO', 'role': 'COO', 'at': '2026-01-01T00:00:00+00:00'}]
    d['cooReview'] = {'by': 'Forged COO', 'at': '2026-01-01'}
    saved = qb.save_doc(d, actor=usr)
    got = qb.get_doc(saved['id'])
    check('a new quotation cannot arrive reviewed (forged review fields dropped)', 'reviews' not in got and 'cooReview' not in got, {k: got.get(k) for k in ('reviews', 'cooReview')})
    qb.decision_action(saved['id'], 'to_manager', actor=usr)
    coo = {'id': 3, 'displayName': 'COO QA', 'role': 'coo', 'username': 'coo@example.test'}
    qb.coo_review(saved['id'], coo, 'ok')
    got = qb.get_doc(saved['id'])
    edit = dict(got)
    edit['reviews'] = []
    edit.pop('cooReview', None)
    edit['meta'] = dict(got['meta'], customer='EXAMPLE CO (edited)')
    qb.save_doc(edit, actor=usr)
    got2 = qb.get_doc(saved['id'])
    check('an editor\'s save keeps the reviews made through the Review action (cannot drop them)', len(got2.get('reviews') or []) == 1
          and got2['reviews'][0]['by'] == 'COO QA' and got2['meta']['customer'] == 'EXAMPLE CO (edited)', got2.get('reviews'))
    edit2 = dict(got2)
    edit2['reviews'] = got2['reviews'] + [{'by': 'Forged', 'role': 'COO', 'at': '2026-02-02T00:00:00+00:00'}]
    qb.save_doc(edit2, actor=usr)
    check('… nor add one', len(qb.get_doc(saved['id']).get('reviews') or []) == 1)
    dup = qb.duplicate_doc(saved['id'], actor=usr)
    check('a duplicate is not reviewed', not qb.get_doc(dup['id']).get('reviews') and not qb.get_doc(dup['id']).get('cooReview'))

    # a deleted quotation no longer hangs on its request
    trip = tr.save({'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE', 'validUntil': '2026-12-31',
                    'lorries': [{'type': '10T 24ft', 'qty': 1}]}, usr)
    q1 = qb.save_doc(doc(trip=trip['id']), actor=usr)
    tr.link_quotation(trip['id'], q1['id'], q1['quotationNumber'], 'create', usr)
    q2 = qb.save_doc(doc(trip=trip['id']), actor=usr)    # a revision made for the same request
    qb.delete_doc(q1['id'], actor=mgr)
    ch = tr.quotation_deleted(q1['id'], q1['quotationNumber'], mgr, [(q2['id'], q2['quotationNumber'])])
    t2 = next(t for t in all_trips() if t['id'] == trip['id'])
    check('deleted, with a revision for the same request: the request points to the revision', t2.get('quotationId') == q2['id']
          and t2.get('quotationNumber') == q2['quotationNumber'] and (t2.get('quotationLog') or [{}])[-1].get('what') == 'deleted', t2)
    qb.delete_doc(q2['id'], actor=mgr)
    tr.quotation_deleted(q2['id'], q2['quotationNumber'], mgr, [])
    t3 = next(t for t in all_trips() if t['id'] == trip['id'])
    check('deleted, nothing else for it: the request is open again', not t3.get('quotationId') and t3.get('status') == 'Open', t3)

    # a quotation with a live work order cannot be deleted
    q3 = qb.save_doc(doc(), actor=usr)
    try:
        wo = wos.save({'woNo': wos.next_number(), 'autoNumber': True, 'header': {'supplier': 'Example Haulage', 'poDate': '2026-12-09'}, 'lines': [{'description': 'Transport', 'qty': '1', 'unitPrice': '1000'}],
                       'source': {'kind': 'quotation', 'id': q3['id'], 'number': q3['quotationNumber']}}, mgr)
    except Exception as exc:  # noqa: BLE001
        wo = None
        print('work order not made:', exc)
    if wo:
        try:
            qb.delete_doc(q3['id'], actor=mgr)
            blocked = False
        except qb.QuotationConflict as exc:
            blocked = 'Work order' in str(exc)
        check('a quotation with a work order made from it cannot be deleted', blocked)

print('V1C65 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
