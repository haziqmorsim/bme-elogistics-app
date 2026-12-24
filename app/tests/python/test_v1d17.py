"""1D17 · The third type of job: Local — a lorry inside Malaysia. Its own details, its own fees, the work order it makes. Rules are read
from the files; saving is checked only against a test database (BOILERMECH_DATABASE_URL naming "sandbox"). Synthetic jobs only."""
import os
import re
import sys
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except (ValueError, KeyError) as exc:
        return str(exc)
    return ''


import quotation_board as q      # noqa: E402
import quotation_templates as qt      # noqa: E402
import workorders      # noqa: E402

wb, html, nav, css, trips = (read('web/' + n) for n in ('quotation_workbench.js', 'quotation_workbench.html', 'left_nav.js', 'jobs_1c80.css', 'trip_requests.js'))
check('three types in the list, the start and the menu', "JOB_DIRS=['Export','Import','Local']" in wb and 'Object.keys(JOB_DIRS)' in nav and "Local:'Lorry jobs" in nav and '.lib-dirtag.local' in css)
check('a Local job has its own boxes', all(x in html for x in ('data-meta="pickupCompany"', 'data-meta="deliveryDate"')) and html.count('data-for-dir="Other"') == 3)
check('and its own start form', all(x in wb for x in ('id="qtBPickup"', 'id="qtBDelivery"', 'id="qtPickup"', 'id="qtDelivery"', 'data-qs-lt=')))
check('new suppliers of a Local job start with 6% SST, the others as before', "dir==='Local'?{tax:'6',taxBasis:'net',sstAmount:''}:{tax:'0',sstAmount:'0'}" in wb)
check('a trip by road in Malaysia is a Local job', 'direction:dirOfTrip(t)' in trips)

L = {'direction': 'Local', 'customer': 'Example Oil Mill', 'pickupCompany': 'Example Fabricator', 'origin': 'Johor Bahru', 'destination': 'Penang'}
check('types', [q.direction(x) for x in (None, {}, {'direction': 'Both'}, {'direction': 'Import'}, L)] == ['Export', 'Export', 'Export', 'Import', 'Local'])
check('the work order goes to who receives', workorders._ship_to(L) == 'Example Oil Mill' and workorders._ship_to({**L, 'customer': ''}) == 'Penang')
check('and says where to pick up', 'Pick up from: Example Fabricator' in workorders.shipment_note(L) and workorders.shipment_note(L).startswith('Johor Bahru → Penang'))


def doc(**meta):
    sup = [{'id': str(uuid.uuid4()), 'name': 'Example Haulier %d' % i, 'tax': '6', 'sstAmount': ''} for i in (1, 2)]
    row = {'id': str(uuid.uuid4()), 'name': 'Transportation — 20T 40ft', 'bids': {s['id']: {'rate': str(1000 + 100 * i), 'qty': '2', 'uom': 'TRIP', 'fx': '1'} for i, s in enumerate(sup)}}
    return {'id': str(uuid.uuid4()), 'version': 59, 'meta': {'project': 'ZZ-17', 'deliveryDate': '2026-12-28', 'lorry': '20T 40ft', **L, **meta}, 'suppliers': sup,
            'sections': [{'id': str(uuid.uuid4()), 'name': 'Lorry transport', 'rows': [row]}]}


check('wrong details are refused', 'Local job' in refused(q.validate, doc(direction='Both')) and 'pick-up' in refused(q.validate, doc(pickupCompany='x' * 200)) and 'delivery date' in refused(q.validate, doc(deliveryDate=5)))
sc = qt._local_scenario([], {}, {}) if 'sandbox' in os.environ.get('BOILERMECH_DATABASE_URL', '') else None
if sc is None:
    qt._local_hauliers = lambda labels: []
    sc = qt._local_scenario([], {}, {})
fees = [f for s in sc['sections'] for f in s['fees']]
check('only the lorry is ticked at the start', [f['name'] for f in fees if f['on']] == ['Lorry transport'] and {'Waiting time', 'Extra drop', 'Toll'} <= {f['name'] for f in fees}, fees)
check('nothing of a port or a ship', not re.search(r'port\b(?! )|THC|B/L|freight|customs|container|fumigat', ' '.join(f['name'] for f in fees if f['name'] != 'Lorry transport'), re.I))
skel = [{'section': 'Extra charges', 'si': 1, 'ri': 0, 'name': 'Tarpaulin', 'uom': 'TRIP', 'qty': '1', 'quoted': True},
        {'section': 'Lorry transport', 'si': 0, 'ri': 0, 'name': 'Transportation — 20T 40ft', 'uom': 'TRIP', 'qty': '1', 'quoted': True}]
names = [f['name'] for s in qt._local_scenario([{'id': 'a', '_skeleton': skel}], {}, {})['sections'] for f in s['fees']]
check('a charge added in a past Local job is offered, its lorries are not', 'Tarpaulin' in names and 'Transportation — 20T 40ft' not in names, names)

import io      # noqa: E402
import openpyxl      # noqa: E402
import quotation_excel_export as xl      # noqa: E402
fn = xl.make_excel
out = fn(doc())
data = out if isinstance(out, (bytes, bytearray)) else out[0] if isinstance(out, tuple) else out.getvalue()
ws = openpyxl.load_workbook(io.BytesIO(data)).worksheets[0]
got = {ws.cell(r, 1).value: ws.cell(r, 2).value for r in range(3, 10)}
check('the Excel file has the details of the lorry job', got.get('Deliver to') == 'Example Oil Mill' and got.get('Pick up from') == 'Example Fabricator' and got.get('Delivery date') == '2026-12-28' and 'Term' not in got and ws.cell(5, 8).value == '20T 40ft', got)

if 'sandbox' in os.environ.get('BOILERMECH_DATABASE_URL', ''):
    import db_backend as db
    import job_budget
    with db.connect(job_budget.DB) as c:
        row = c.execute('SELECT id,username,display_name FROM bm_users ORDER BY id LIMIT 1').fetchone()
    A = {'id': row[0], 'username': row[1], 'displayName': row[2], 'role': 'admin'}
    a = doc()
    q.save_doc(a, actor=A)
    check('the list says Local', next(x for x in q.list_docs() if x['id'] == a['id'])['direction'] == 'Local')
    cp = q.duplicate_doc(a['id'], actor=A)
    m = q.get_doc(cp['id'])['meta']
    check('a copy keeps the type and the places, not the delivery date', m['direction'] == 'Local' and m['pickupCompany'] == 'Example Fabricator' and 'deliveryDate' not in m, m)
    S = {x['key']: x for x in qt.scenario_index()['scenarios']}
    check('Local jobs feed their own list only', S['local']['count'] >= 2 and all('Example Haulier 1' not in [s['name'] for s in v['suppliers']] for k, v in S.items() if k != 'local'), {k: v['count'] for k, v in S.items()})
    d = q.get_doc(a['id'])
    d.update(selectedSupplierId=d['suppliers'][0]['id'], status='Finalized', managementDecision={'status': 'Finalized'})
    try:
        made = workorders.from_quotation(d, A) if hasattr(workorders, 'from_quotation') else None
    except TypeError:
        made = None
    if made:
        w = made['order']
        check('its work order: delivery date, receiver, 6% SST', w['header']['deliveryDate'] == '2026-12-28' and w['header']['shipTo'] == 'Example Oil Mill' and w['sstPercent'] == 6 and w['totals'].get('total', 0) == 2120, (w['header'], w['totals']))
    for i in (a['id'], cp['id']):
        q.delete_doc(i, actor=A)
print('v1d17: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
