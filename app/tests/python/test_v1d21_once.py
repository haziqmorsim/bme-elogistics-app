"""1D21 · the connection drops just when somebody presses Save: the server has the record, its answer is lost, Save is pressed again. One record, not
two; a change goes on instead of "somebody else changed it"; money is moved once. Synthetic data only; the database part runs only on the test
database (BM_V157A_DB_TESTS=1)."""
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


import once        # noqa: E402

A = {'id': 2, 'displayName': 'Sam Example', 'username': 'sam@example.test', 'role': 'user', '_tab': str(uuid.uuid4())}
A2 = dict(A, _tab=str(uuid.uuid4()))                                    # the same person in another window
B = {'id': 3, 'displayName': 'Mira Example', 'username': 'mira@example.test', 'role': 'manager', '_tab': str(uuid.uuid4())}
key = str(uuid.uuid4())
check('the number of a new form', once.new_id({'newId': key.upper()}) == key and not any(once.new_id(x) for x in ({}, None, [], {'newId': 'x'}, {'newId': key + '0'}, {'newId': "' OR 1=1"})))
r = once.stamp({'updatedAt': 't1'}, A)
check('a record knows the page that saved it last', once.mine(r, A) and not once.mine(r, A2) and not once.mine(r, B) and not once.mine(r, {}) and not once.mine(r, None))
check('… and no more once something was written after it', not once.mine(dict(r, updatedAt='t2'), A) and once.mine(r, A, 't1') and not once.mine(r, A, 't2'))
check('… the number itself is not kept with the record', A['_tab'] not in str(r) and not once.stamp({'updatedAt': 't1', 'savedTab': 'old'}, {}).get('savedTab'))
ses, srv = read('web/bm_session.js'), read('server.py')
check('every save carries the number of the page', "h.set('X-BM-Tab',S.tab)" in ses and "['_tab']=str(self.headers.get('X-BM-Tab') or '')[:60]" in srv)
check('… it is not sent back to the browser as part of the account', "{k:v for k,v in user.items() if not k.startswith('_')}" in srv)
check('a hosting page instead of an answer is said in words', 'The server did not answer in time.' in ses and 'Nothing on this page is lost' in ses)
for f, w in (('workorders.js', 'newId:w.id?undefined:w.newId'), ('deliveries.js', 'newId:d.id?undefined:d.newId'), ('quote_records.js', 'newId: f.newId'), ('lorry_quotes.js', 'newId:E.newId'),
             ('fixed_prices.js', 'p.newId=e.ids[p.unit]=e.ids[p.unit]||BMSession.id()'), ('trip_requests.js', 'newId:S.trip?undefined:'), ('job_budget.js', 'newId:mode.key||undefined')):
    check('a new form has a number of its own: ' + f, w in read('web/' + f))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    import deliveries as dl
    import fixed_prices as fp
    import job_budget as jb
    import lorry_quotes as lq
    import quote_records as qr
    import quotation_board as qb
    import quotation_portal as qp
    import trip_requests as tr
    import workorders as wo

    def refused(fn, *a, **k):
        try:
            return ('done', fn(*a, **k))
        except Exception as e:  # noqa: BLE001 — every refusal is a sentence
            return str(e)
    n = uuid.uuid4().hex[:6].upper()

    def twice(name, save, new, edit, count, content):
        """the same new form twice, then with a change, then after somebody else changed the record"""
        k = str(uuid.uuid4())
        a = save(dict(new, newId=k), A)
        b = save(dict(new, newId=k), A)
        check(name + ': the same new form twice is one', a['id'] == b['id'] == k and count() == 1, [a['id'], b['id'], count()])
        c = save(dict(edit(new), newId=k), A)
        check(name + ': … a word changed before the second Save is kept', c['id'] == k and content(c) and count() == 1, c)
        other = refused(save, dict(new, newId=k), A2)
        check(name + ': … not from another page or by somebody else', isinstance(other, str) and isinstance(refused(save, dict(new, newId=k), B), str) and count() == 1, other)
        return c

    # work order
    base = {'header': {'supplier': 'Once Haulage ' + n, 'poDate': '2026-12-27', 'currency': 'MYR'}, 'lines': [{'description': 'LORRY', 'qty': 1, 'unitPrice': 100, 'uom': 'TRIP'}],
            'woNo': wo.next_number(), 'autoNumber': True}
    mine = lambda: sum(1 for x in wo.list_orders() if x.get('supplier') == base['header']['supplier'])   # noqa: E731
    w = twice('work order', wo.save, base, lambda d: dict(d, headNote='CALL BEFORE LOADING'), mine, lambda x: x.get('headNote') == 'CALL BEFORE LOADING')
    check('work order: it keeps its number', w['woNo'] == base['woNo'] and not w.get('renumberedFrom'), w['woNo'])
    old = w['updatedAt']
    w2 = wo.save(dict(base, id=w['id'], updatedAt=old, notes='first'), A)
    w3 = refused(wo.save, dict(base, id=w['id'], updatedAt=old, notes='second'), A)
    check('work order: a change whose answer was lost goes on', w3[0] == 'done' and w3[1]['notes'] == 'second', w3)
    wo.save(dict(base, id=w['id'], updatedAt=w3[1]['updatedAt'], notes='by Mira'), B)
    late = refused(wo.save, dict(base, id=w['id'], updatedAt=w3[1]['updatedAt'], notes='third'), A)
    check('work order: … somebody else\'s change is not written over, also in the same second', 'Someone else saved' in str(late), late)
    wo.delete(w['id'], B) if hasattr(wo, 'delete') else None

    # delivery
    base = {'date': '2026-12-27', 'from': 'Once Factory ' + n, 'to': 'Example Mill'}
    mine = lambda: sum(1 for x in dl.list_deliveries() if x.get('from') == base['from'])   # noqa: E731
    d = twice('delivery', dl.save, base, lambda x: dict(x, cargo='Two crates'), mine, lambda x: x.get('cargo') == 'Two crates')
    stamp = d['updatedAt']
    dl.save({'id': d['id'], 'updatedAt': stamp, 'cargo': 'Three crates'}, A)
    again = refused(dl.save, {'id': d['id'], 'updatedAt': stamp, 'cargo': 'Four crates'}, A)
    check('delivery: a change whose answer was lost goes on', again[0] == 'done' and again[1]['cargo'] == 'Four crates', again)
    now = again[1]['updatedAt']
    dl._change(d['id'], {'id': 9, 'displayName': 'Dan Driver'}, lambda dd, at, who: dd.update(times=dict(dd.get('times') or {}, arrived='2026-12-27T10:05')), 'Time from the driver')
    check('delivery: … a time the driver sent in between is not wiped', 'Someone else changed' in str(refused(dl.save, {'id': d['id'], 'updatedAt': now, 'times': {'arrived': ''}}, A)))
    dl.delete(d['id'], B) if hasattr(dl, 'delete') else None

    # Quote Data
    base = {'supplier': 'Once Lorries ' + n, 'validUntil': '2027-06-30', 'lines': [{'vehicle': '10T', 'rate': 500, 'per': 'Trip'}]}
    mine = lambda: sum(1 for x in lq.list_quotes() if x['supplier'] == base['supplier'])   # noqa: E731
    q = twice('lorry quote', lq.create, base, lambda x: dict(x, ref='R-2'), mine, lambda x: x['ref'] == 'R-2')
    new = dict(base, ref='R-3', validUntil='2027-12-31', lines=[{'vehicle': '10T', 'rate': 550, 'per': 'Trip'}])
    one, two = lq.replace(q['id'], new, 'new rates', A), lq.replace(q['id'], new, 'new rates', A)
    check('lorry quote: the same replacement twice is in the history once, and told once', len(two['history']) == 1 and two.get('again') is True and not one.get('again'), two.get('history'))
    check('lorry quote: … another one is another one', len(lq.replace(q['id'], dict(new, ref='R-4'), 'new rates', A)['history']) == 2)
    lq.delete(q['id'], B)
    base = {'kind': 'Fumigation', 'name': 'Once fumigation ' + n, 'supplier': 'Once Services ' + n, 'rate': '300', 'unit': '40ft container'}
    mine = lambda: sum(1 for x in fp.list_prices() if x['name'] == base['name'])   # noqa: E731
    x = twice('fixed price', fp.create, base, lambda v: dict(v, rate='320'), mine, lambda v: v['rate'] == 320)
    check('fixed price: another form for the same price is still refused', 'already has a price' in str(refused(fp.create, dict(base, newId=str(uuid.uuid4())), A)))
    fp.delete(x['id'], B)
    base = {'supplier': 'Once Forwarding ' + n, 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'validUntil': '2027-06-30', 'sstPercent': 8,
            'lines': [{'section': 'Freight', 'type': 'Ocean freight', 'rate': 48, 'uom': 'W/M'}]}
    mine = lambda: sum(1 for v in qr.listing() if v['supplier'] == base['supplier'])   # noqa: E731
    v = twice('quotation record', qr.save, base, lambda d: dict(d, quoteRef='OF-2'), mine, lambda d: d['quoteRef'] == 'OF-2')
    new = dict(base, quoteRef='OF-3', lines=[{'section': 'Freight', 'type': 'Ocean freight', 'rate': 52, 'uom': 'W/M'}])
    one, two = qr.replace(v['id'], new, 'new rates', A), qr.replace(v['id'], new, 'new rates', A)
    check('quotation record: the same replacement twice is in the history once, and told once', len(two['history']) == 1 and two.get('again') is True and not one.get('again'), len(two['history']))
    qr.delete(v['id'], B)
    base = {'customer': 'Once Customer ' + n, 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'lorries': [{'type': '10T', 'qty': 1}]}
    mine = lambda: sum(1 for v in tr.list_trips(1000) if v['customer'] == base['customer'])   # noqa: E731
    t = twice('request', tr.save, base, lambda d: dict(d, notes='Fragile'), mine, lambda d: d.get('notes') == 'Fragile')
    tr.delete(t['id'], B) if hasattr(tr, 'delete') else None

    # money goes from one job to another once
    ids = []
    for i in (1, 2):
        doc = {'version': 59, 'meta': {'project': 'ONCE-%s-%d' % (n, i)}, 'suppliers': [{'id': 'a', 'name': 'A'}, {'id': 'b', 'name': 'B'}], 'sections': []}
        made = refused(qb.save_doc, dict(doc, id=str(uuid.uuid4())), A)
        ids.append(made[1]['id'] if made[0] == 'done' else made)
    if all(re.fullmatch(r'[0-9a-f-]{36}', str(i)) for i in ids):
        jb.set_budget(ids[0], '1000', '', A)
        check('budget: the same amount saved twice is no "somebody else changed it"', refused(jb.set_budget, ids[0], '1000', '', A, 0)[0] == 'done')
        k = str(uuid.uuid4())
        one, two = jb.move(ids[0], ids[1], '300', '', A, k), jb.move(ids[0], ids[1], '300', '', A, k)
        check('budget: the same transfer twice moves the money once', float(one['from']['left']) == float(two['from']['left']) == 700 and float(two['to']['budget']) == 300, two)
        check('budget: … a second transfer is a second one', float(jb.move(ids[0], ids[1], '300', '', A, str(uuid.uuid4()))['from']['left']) == 400)
        for i in ids:
            refused(qb.delete_doc, i, B)
    else:
        check('two jobs for the budget', False, ids)

# ── the workbook that waits for "Import": a place for each person, on the cloud also when another server answers ──
import pathlib                 # noqa: E402
import tempfile                # noqa: E402

import land_waiting as lp      # noqa: E402

os.environ.pop('BM_HOSTED', None)
one, two = pathlib.Path(tempfile.mkdtemp()), pathlib.Path(tempfile.mkdtemp())
m = lp.put(one, A, 'a.xlsx', b'PK-a')
lp.put(one, B, 'b.xlsx', b'PK-b')
check('two people read a workbook at the same time: each keeps the own one', lp.load(one, A) == (m, b'PK-a') and lp.load(one, B)[1] == b'PK-b')
lp.update(one, A, dict(m, corrections=[{'row': 3}]))
check('… with the cells corrected in it', lp.load(one, A)[0]['corrections'] == [{'row': 3}] and 'corrections' not in lp.load(one, B)[0])
lp.clear(one, A)
check('… gone after the import, the other one stays', lp.load(one, A) == (None, None) and lp.load(one, B)[1] == b'PK-b')
srv = read('server.py')
check('the four steps of the import use it', srv.count('land_waiting.load(ROOT,user)') == 3 and srv.count('land_waiting.put(ROOT,user,name,blob)') == 2 and "'pending.xlsx'" not in srv)
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_HOSTED'] = '1'
    big = os.urandom(3_100_000)
    m = lp.put(one, A, 'big.xlsx', big)
    check('cloud: another server has the file and what is known of it', lp.load(two, A) == (m, big), lp.load(two, A)[0])
    lp.update(two, A, dict(m, mapping={'Fees': 1}))
    check('cloud: … a change made there is known here', lp.load(one, A) == (dict(m, mapping={'Fees': 1}), big))
    check('cloud: nobody else has it', lp.load(two, B) == (None, None) and lp.load(one, B) == (None, None))
    import hosted_transfer as ht
    check('cloud: an upload cannot name it', not ht._REF.match(lp._ref(A)))
    lp.clear(two, A)
    check('cloud: gone after the import, everywhere', lp.load(one, A) == (None, None) and lp.load(two, A) == (None, None))
    os.environ.pop('BM_HOSTED', None)

print('test_v1d21_once.py: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
