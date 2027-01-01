"""1D79 · The invoice of whoever does a service beside the comparison (fumigation, insurance, a lorry), and all the invoices of a job together.

A job keeps such a service with its own supplier and price, and makes a work order for it; its invoice could not be checked: that supplier was
not known to AI Verification. And two invoices that each look fine can ask for more than was agreed for the whole job. Synthetic data only."""
import copy
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


import invoice_verification as v          # noqa: E402
import my_work                            # noqa: E402
import workorders                         # noqa: E402

bid = lambda r, q, u: {'rate': r, 'qty': q, 'uom': u}          # noqa: E731
JOB = {'id': '11111111-1111-4111-8111-111111111111', 'quotationNumber': 'Q-270101', 'meta': {'project': 'PB0981', 'origin': 'Boilermech, Subang', 'destination': 'Jakarta, Indonesia'},
       'suppliers': [{'id': 'a', 'name': 'Beta Shipping Example Sdn Bhd'}, {'id': 'b', 'name': 'Kappa Forwarding Example Sdn Bhd'}],
       'selectedSupplierId': 'a', 'managementDecision': {'status': 'Finalized'},
       'sections': [{'id': 's', 'name': 'From the quotations', 'rows': [
           {'id': 'r1', 'name': 'Ocean freight 40HC', 'bids': {'a': bid('2550', '2', 'CONT'), 'b': bid('2600', '2', 'CONT')}},
           {'id': 'r2', 'name': 'Customs clearance', 'bids': {'a': bid('350', '1', 'SET'), 'b': bid('350', '1', 'SET')}}]}],
       'services': [{'id': 'x1', 'kind': 'Fumigation', 'name': 'Fumigation of wooden crates', 'supplier': 'Omega Fumigation Example', 'rate': '450', 'qty': '2', 'uom': 'CONT'},
                    {'id': 'x2', 'kind': 'Insurance', 'name': 'Insurance', 'supplier': 'beta shipping example  sdn bhd', 'rate': '1,250', 'qty': '', 'uom': 'SET'},
                    {'id': 'x3', 'kind': 'Other service', 'name': 'Marine survey', 'supplier': 'Kappa Forwarding Example Sdn Bhd', 'rate': '600', 'qty': '1', 'uom': 'LOT'},
                    {'id': 'x4', 'kind': 'Other service', 'name': 'Courier', 'supplier': '', 'rate': '60', 'qty': '1', 'uom': 'LOT'}]}
was = copy.deepcopy(JOB)
d = v.with_services(JOB)
sup = {x['id']: x for x in d['suppliers']}
OM, KA = 'svc:OMEGAFUMIGATIONEXAMPLE', 'svc:KAPPAFORWARDINGEXAMPLESDNBHD'
fees = lambda s, doc=d: [(q['description'], q['qty'], q['rate'], q['total']) for q in v.quote_rows(doc, s)]          # noqa: E731
check('who does the fumigation can send an invoice: he stands among the suppliers, with what he does', sup.get(OM, {}).get('service') and sup[OM]['name'] == 'Omega Fumigation Example' and sup[OM]['what'] == 'Fumigation', sup)
check('… under the number of his work order', OM in [g['id'] for g in workorders.service_suppliers(JOB)])
check('… with the price agreed for it, and nothing else', fees(OM) == [('Fumigation of wooden crates', 2.0, 450.0, 900.0)], fees(OM))
check('the chosen supplier who does a service too has it among his fees', fees('a') == [('Ocean freight 40HC', 2.0, 2550.0, 5100.0), ('Customs clearance', 1.0, 350.0, 350.0), ('Insurance', 1.0, 1250.0, 1250.0)], fees('a'))
check('… and his work order for it is known as his', sup['a'].get('also') == 'svc:BETASHIPPINGEXAMPLESDNBHD', sup['a'])
check('a supplier who was not chosen but does a service is there for the service alone', fees(KA) == [('Marine survey', 1.0, 600.0, 600.0)] and len(fees('b')) == 2, (fees(KA), fees('b')))
check('a service without a supplier adds nobody', len(d['suppliers']) == 4, d['suppliers'])
check('the job itself is not changed', JOB == was)
check('a job without such a service is left as it is', v.with_services({'suppliers': [], 'sections': []}) == {'suppliers': [], 'sections': []} and v.with_services(None) is None)
many = dict(JOB, services=JOB['services'] + [{'id': 'x5', 'kind': 'Fumigation', 'name': 'Fumigation', 'supplier': 'Sigma Pest Example', 'rate': '900', 'qty': '1', 'uom': 'LOT'}])
check('two quotations for the same service: the one that counts (the lower, or the one picked)', OM in [x['id'] for x in v.with_services(many)['suppliers']] and 'svc:SIGMAPESTEXAMPLE' not in [x['id'] for x in v.with_services(many)['suppliers']])
open_job = dict(JOB, managementDecision={'status': 'Preparing'})
check('before the approval a supplier of the comparison has his service among his fees', fees('b', v.with_services(open_job))[-1][0] == 'Marine survey' and KA not in [x['id'] for x in v.with_services(open_job)['suppliers']])

check('an approved job takes the invoices of the chosen supplier and of the services', not v._won_by_other(d, 'a') and not v._won_by_other(d, OM) and not v._won_by_other(d, KA))
check('… and not of a supplier who was not chosen', v._won_by_other(d, 'b'))
check('what was agreed with each of them, before SST', (v.agreed_net(d, 'a'), v.agreed_net(d, OM), v.agreed_net(d, KA)) == (6700.0, 900.0, 600.0), (v.agreed_net(d, 'a'), v.agreed_net(d, OM), v.agreed_net(d, KA)))
saved = dict(JOB, totals={'suppliers': [{'id': 'a', 'name': 'Beta', 'net': 5400.0, 'gross': 5500.0}]})
check('… with the discount of the worksheet, and not known when a price is missing', v.agreed_net(v.with_services(saved), 'a') == 6650.0
      and v.agreed_net(v.with_services(dict(JOB, services=[dict(JOB['services'][0], rate='')])), OM) is None, v.agreed_net(v.with_services(saved), 'a'))

# ── the invoice of the fumigation finds its job ──────────────────────────────────────────────────────────
line = {'description': 'Fumigation of wooden crates, 40HC', 'netRM': 900, 'quantity': 2, 'uom': 'CONT'}
got = v.preview({'fees': [dict(line, page=1)]}, d, OM)
check('its fee is compared with the agreed fumigation', len(got) == 1 and got[0]['quoteRowId'] == 'svc:x1', got)
index = [{'id': d['id'], 'quotationNumber': d['quotationNumber'], 'updatedAt': '', 'label': 'Q-270101 PB0981', 'project': 'PB0981', 'projects': ['PB0981'], 'finalized': True, 'winner': 'a',
          'suppliers': [{'id': x['id'], 'name': x['name'], **{k: x[k] for k in ('service', 'also') if x.get(k)}, 'rows': [q for q in v.quote_rows(d, x['id']) if q.get('total') is not None]} for x in d['suppliers']]}]
keep = (v.quotation_index, v.work_links, v.duplicates)
v.quotation_index, v.duplicates = (lambda: index), (lambda *a, **k: [])
v.work_links = lambda i: {}
s = v.suggest_quotations({'supplier': 'Omega Fumigation Example', 'invoiceRef': 'OFE-118', 'projectCandidates': ['PB0981'], 'fees': [line]})
check('the job and the supplier are found on the invoice', s['confident'] and s['candidates'][0]['supplierId'] == OM and s['candidates'][0]['approved'], s['candidates'][:2])
b = v.suggest_quotations({'supplier': 'Kappa Forwarding Example Sdn Bhd', 'invoiceRef': 'KF-9', 'projectCandidates': ['PB0981'], 'fees': [{'description': 'Ocean freight 40HC', 'netRM': 5200, 'quantity': 2, 'uom': 'CONT'}]})
check('… and never a supplier who was not chosen, for the freight', all(c['supplierId'] != 'b' for c in b['candidates']), b['candidates'])
v.work_links = lambda i: {(d['id'], 'svc:BETASHIPPINGEXAMPLESDNBHD'): 'Work order WO27-0002 is printed on the invoice'}
w = v.suggest_quotations({'supplier': 'Beta Shipping Example', 'invoiceRef': 'B-7', 'projectCandidates': [], 'fees': [{'description': 'Insurance', 'netRM': 1250, 'quantity': 1}]})
check('the number of the work order for the service leads to the same supplier', w['candidates'][0]['supplierId'] == 'a' and w['candidates'][0]['workLink'], w['candidates'][:1])
v.quotation_index, v.work_links, v.duplicates = keep

# ── all the invoices of a job ────────────────────────────────────────────────────────────────
R = lambda s, n: {'supplierId': s, 'net': n}          # noqa: E731
t = v._together(d, [R('a', 4600.0), R('a', 4070.0), R(OM, 900.0), R('b', 10.0)])
check('each supplier of the job: what came, against what was agreed', [(x['supplierId'], x['n'], x['invoiced'], x['agreed'], x['more']) for x in t] == [('a', 2, 8670.0, 6700.0, 1970.0), (OM, 1, 900.0, 900.0, 0.0)], t)
check('… nothing is said before the job is approved', v._together(v.with_services(open_job), [R('a', 1.0)]) == [])
inv = my_work.invoices_of([{'quoteId': 'q', 'supplierId': OM, 'workflowStage': 'COO_APPROVED', 'net': 900, 'posted': True}])
check('the invoice of the fumigation is not "the invoice" of the job: the supplier\'s own is still to come', inv == {}, inv)
src, srv = read('backend/invoice_verification.py'), read('server.py')
check('… and it does not say who won the job', "startswith('svc:'):return None" in srv and "if not str(r.get('supplierId') or '').startswith('svc:')]" in src)
check('the list of who can send an invoice is asked from the server', "(summary|suppliers)'" in srv and 'def suppliers_for_invoice' in src)
trip = read('backend/trip_requests.py')
check('reading a quotation again does not stumble over the services', "startswith('svc:')]" in trip)
import assistant_guide as g               # noqa: E402
import assistant_plus as ap               # noqa: E402
title = lambda q: (g.howto(ap.to_english(q), 'verification') or {}).get('title')          # noqa: E731
check('the owl knows it: several invoices for one job, billed twice, the fumigation\'s invoice',
      all(title(q) == 'Several invoices for one job' for q in ('how do I check two invoices for one job?', 'was this invoice billed twice', 'how to check the fumigation invoice')), [title(q) for q in ('how do I check two invoices for one job?', 'was this invoice billed twice', 'how to check the fumigation invoice')])
check('… scanning several at once is still scanning', title('how do I scan several invoices at once?') == title('how do I scan an invoice') == "Check a supplier's invoice")
check('… and where the fumigation goes in a job', title('how to add fumigation') == 'Fumigation, insurance and other services in a job' and title('how do I put insurance into the job') == title('how to add fumigation'), title('how to add fumigation'))
for p in ('tests/python/test_v1d79.py', 'web/invoice_sheet.js', 'web/bm_notify.js'):
    check('English only: ' + p, not re.search('[\u4e00-\u9fff]', read(p)))
print(f'1D79: {P} passed, {F} failed')
sys.exit(1 if F else 0)
