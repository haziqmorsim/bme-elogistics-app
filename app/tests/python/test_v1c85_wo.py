"""1C85: a work order is for one supplier only — the forwarder chosen and each fumigation / insurance supplier of a job get
work orders of their own. Synthetic data only; the database part runs only on the test database."""
import os
import sys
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
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


import workorders as wos  # noqa: E402

job = {'id': '00000000-0000-4000-8000-000000000085', 'quotationNumber': 'Q-261205', 'meta': {'project': 'PB1234', 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT'},
       'suppliers': [{'id': 'a', 'name': 'Example Freight'}, {'id': 'b', 'name': 'Sample Shipping'}],
       'selectedSupplierId': 'a',
       'sections': [{'id': 's', 'name': 'Charges', 'rows': [{'id': 'r1', 'name': 'Ocean freight', 'bids': {'a': {'rate': '100', 'qty': '3', 'uom': 'W/M'}, 'b': {'rate': '90', 'qty': '3', 'uom': 'W/M'}}}]}],
       'services': [{'kind': 'Fumigation', 'name': 'Fumigation of wooden cases', 'supplier': 'Example Pest Control', 'rate': '180', 'qty': '1', 'uom': 'SET'},
                    {'kind': 'Fumigation', 'name': 'Fumigation', 'supplier': 'Sample Fumigators', 'rate': '220', 'qty': '1', 'uom': 'SET'},
                    {'kind': 'Insurance', 'name': 'Marine cargo insurance', 'supplier': 'Example Insurance', 'rate': '350', 'qty': '1', 'uom': 'LOT', 'note': '0.35 % of the cargo value'}]}
counted = wos._svc_counted(job)
check('fumigation quoted by two suppliers: the cheaper one counts (as on the job page); insurance by one', sorted(x['supplier'] for x in counted) == ['Example Insurance', 'Example Pest Control'], counted)
job2 = dict(job, services=[dict(x, pick=True) if x['supplier'] == 'Sample Fumigators' else x for x in job['services']])
check('… the one picked counts when one was picked', 'Sample Fumigators' in [x['supplier'] for x in wos._svc_counted(job2)])
sv = wos.service_suppliers(job)
check('each service supplier on its own, with only its own lines', [(g['name'], len(g['lines']), g['total']) for g in sv] == [('Example Pest Control', 1, 180.0), ('Example Insurance', 1, 350.0)], sv)
check('a USD rate without an exchange rate is listed as left out, not guessed', wos.service_suppliers(dict(job, services=[dict(job['services'][2], rate='USD 80')]))[0]['left'], wos.service_suppliers(dict(job, services=[dict(job['services'][2], rate='USD 80')])))
src = read('backend/workorders.py')
check('a work order is never for two suppliers: one each for the forwarder and every service supplier',
      "for sp in job_suppliers(doc):" in src and "'supplierId': key, 'service': True" in src and "return {'chooseSupplier': work, 'number': number}" in src)
wj = read('web/workorders.js')
check('the work order page lists the job\'s suppliers, each made or opened on its own', 'function jobSuppliersDialog(id,number,list)' in wj and 'if(d.chooseSupplier){jobSuppliersDialog(' in wj)
qj = read('web/quotation_workbench.js')
check('the job page: one work order per supplier, said', "Work orders — one per supplier" in qj and "one for each supplier" in qj)

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    import quotation_board as qb
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    d = {k: v for k, v in job.items() if k not in ('id', 'quotationNumber', 'selectedSupplierId')}
    d['version'] = 59
    q1 = qb.save_doc(d, actor=usr)
    qb.decision_action(q1['id'], 'finalize', supplier_id='a', actor=mgr)
    r = wos.ensure_from_quotation(qb.get_doc(q1['id']), mgr)
    made = r.get('all') or []
    check('approved: three work orders, one for each supplier (the forwarder, fumigation, insurance)', sorted(m.get('supplier') for m in made) == ['Example Freight', 'Example Insurance', 'Example Pest Control'], r)
    orders = [wos.get(m['id']) for m in made]
    by = {o['header']['supplier']: o for o in orders}
    check('… each with only its own lines', [l['description'].split('\n')[0] for l in by['Example Freight']['lines']] == ['Ocean freight']
          and [l['amount'] for l in by['Example Pest Control']['lines']] == [180.0] and by['Example Insurance']['lines'][0]['description'].startswith('Insurance — Marine cargo insurance'), [o['lines'] for o in orders])
    check('… each knows its supplier in the job', sorted((o['source'] or {}).get('supplierId') for o in orders) == ['a', 'svc:EXAMPLEINSURANCE', 'svc:EXAMPLEPESTCONTROL'], [o['source'] for o in orders])
    check('… numbered one after another', len({o['woNo'] for o in orders}) == 3)
    again = wos.ensure_from_quotation(qb.get_doc(q1['id']), mgr)
    check('approved again: nothing made twice', not again.get('made') and again.get('existing'), again)
    ch = wos.from_quotation(qb.get_doc(q1['id']), mgr, '')
    check('"Create work order" on the job: the list of its suppliers with their work orders', len(ch.get('chooseSupplier') or []) == 3 and all(x['workOrders'] for x in ch['chooseSupplier']), ch)
    gone = wos.drop_auto_drafts(q1['id'], mgr)
    check('approval taken back: the untouched drafts of every supplier go', len(gone) == 3, gone)

print('V1C85 WORK ORDER TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
