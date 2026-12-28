"""1D34 · what waits for the person signed in; the invoices of a job in short; a price in USD that never came into a job. Synthetic data only."""
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
import left_out as LO     # noqa: E402
import my_work as W       # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:900])


T = datetime.date(2026, 12, 28)
job = lambda i, st, **k: {'id': i, 'quotationNumber': 'J2612-' + i, 'project': 'P' + i, 'status': st, 'createdById': '7', 'statusAt': '2026-12-20T02:00:00Z', **k}   # noqa: E731
SRC = {
    'jobs': lambda: [job('1', 'Manager Review'), job('2', 'Preparing', returned=True), job('3', 'Preparing', returned=True, createdById='8'), job('4', 'Preparing'),
                     job('5', 'Finalized', approvedAt='2026-12-01T02:00:00Z'), job('6', 'Finalized', approvedAt='2026-12-01T02:00:00Z'), job('7', 'Finalized', approvedAt='2026-12-20T02:00:00Z')],
    'orders': lambda: [{'id': 'a', 'woNo': 'WO1', 'status': 'Draft', 'source': {'x': 1}, 'createdAt': '2026-12-27'}, {'id': 'b', 'woNo': 'WO2', 'status': 'Draft'},
                       {'id': 'c', 'woNo': 'WO3', 'status': 'Issued', 'issuedAt': '2026-12-01'}, {'id': 'd', 'woNo': 'WO4', 'status': 'Issued', 'signed': True}],
    'prices': lambda: [{'id': 'p', 'no': 'PR1', 'status': 'answered', 'supplier': 'Theta Example'}, {'id': 'q', 'no': 'PR2', 'status': 'waiting'}],
    'quotes': lambda: [{'id': 'x', 'supplier': 'Alpha Example Sdn Bhd', 'origin': 'A', 'destination': 'B', 'mode': 'LCL', 'state': 'Valid', 'validUntil': '2026-12-31'},
                       {'id': 'y', 'supplier': 'Beta Example', 'origin': 'A', 'destination': 'B', 'mode': 'LCL', 'state': 'Valid', 'validUntil': '2026-12-31'},
                       {'id': 'z', 'supplier': 'BETA EXAMPLE SDN BHD', 'origin': 'a', 'destination': 'b', 'mode': 'LCL', 'state': 'Valid', 'validUntil': '2027-03-31'},
                       {'id': 'w', 'supplier': 'Gamma Example', 'origin': 'A', 'destination': 'B', 'mode': 'LCL', 'state': 'Valid', 'validUntil': '2027-01-20'}],
    'invoices': lambda: [{'quoteId': '5', 'net': 10, 'workflowStage': 'USER_REVIEW'}],
}
N = lambda g: {x['key']: x['n'] for x in g if x['n']}   # noqa: E731
got = N(W.build({'id': 7, 'approver': True}, lambda *a: True, SRC, T))
check('a manager', got == {'approve': 1, 'back': 1, 'prices': 1, 'issue': 1, 'sign': 1, 'ending': 1, 'noinvoice': 1}, got)
got = N(W.build({'id': 7}, lambda *a: True, SRC, T))
check('who may not approve is not told to approve', 'approve' not in got and got.get('back') == 1, got)
got = N(W.build({'id': 9}, lambda p, l: False, SRC, T))
check('no right to a page: nothing of it', got == {}, got)
called = []
W.build({'id': 9}, lambda p, l: p == 'workorder', {k: (lambda k=k: called.append(k) or []) for k in SRC}, T)
check('a page that may not be seen is not even read', called == ['orders'], called)
bad = dict(SRC, orders=lambda: 1 / 0)
got = N(W.build({'id': 7, 'approver': True}, lambda *a: True, bad, T))
check('one page that fails leaves the others', got.get('approve') == 1 and 'sign' not in got, got)
check('nothing at all', N(W.build({'id': 7}, lambda *a: True, {k: (lambda: []) for k in SRC}, T)) == {})

I = W.invoices_of([{'quoteId': 'a', 'net': 100, 'workflowStage': 'COO_APPROVED', 'posted': True}, {'quoteId': 'a', 'net': 50.5, 'workflowStage': 'USER_REVIEW'},
                   {'quoteId': 'b', 'net': 10, 'workflowStage': 'COO_APPROVED', 'posted': True}, {'quoteId': 'c', 'net': 10, 'workflowStage': 'COO_APPROVED'}, {'net': 5}])
check('the invoices of a job', I == {'a': {'n': 2, 'net': 150.5, 'state': 'checking'}, 'b': {'n': 1, 'net': 10.0, 'state': 'journey'}, 'c': {'n': 1, 'net': 10.0, 'state': 'approved'}}, I)

REC = {'recordNo': 'Q1', 'mode': 'LCL', 'lines': [{'type': 'LCL Ocean Freight', 'rate': 45, 'uom': 'CBM', 'currency': 'USD'}, {'type': 'D/O Fee', 'rate': 220, 'uom': 'BL'},
                                                 {'type': 'Demurrage', 'rate': 30, 'uom': 'DAY', 'currency': 'USD', 'cond': 'if'}]}
DO = {'rate': '220', 'qty': '1', 'uom': 'LOT', 'fx': '1', 'quote': {'src': 'qr', 'id': 'r1', 'vehicle': 'D/O Fee'}}
doc = lambda *rows: {'suppliers': [{'id': 's', 'name': 'Alpha Example'}], 'sections': [{'rows': [{'name': n, 'bids': {'s': b}} for n, b in rows]}]}   # noqa: E731
f = lambda d, r=REC: [x['type'] for g in LO.find(d, lambda i: r) for x in g['fees']]   # noqa: E731
check('a USD price that never came in is told', f(doc(('D/O Fee', DO))) == ['LCL Ocean Freight'], f(doc(('D/O Fee', DO))))
check('typed by hand: not told', f(doc(('D/O Fee', DO), ('Sea freight', {'rate': '680.85', 'uom': 'LOT'}))) == [])
check('part of a kind of fee: not told', f(doc(('Freight & surcharges', {**DO, 'rate': '680', 'quote': {'src': 'qr', 'id': 'r1', 'parts': [{'d': 'LCL Ocean Freight'}]}}), ('D/O Fee', DO))) == [])
check('a quotation with its rate: not told', f(doc(('D/O Fee', DO)), {**REC, 'lines': [dict(REC['lines'][0], fx=4.45), REC['lines'][1]]}) == [])
check('a deleted quotation, an empty job', f(doc(('D/O Fee', DO)), None) == [] and LO.find({}, lambda i: REC) == [])

src = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
check('left-out is asked for before the job itself', 'left_out.find(' in src and src.find('/left-out') < src.find('quotation_board.get_doc(m.group(1),include_source', src.find('def do_GET')))
print(f'{P} passed, {F} failed')
sys.exit(1 if F else 0)
