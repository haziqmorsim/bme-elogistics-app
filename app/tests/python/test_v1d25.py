"""1D25 · the quantity of a fee per CBM or kg; the haulier's lorries the jobs use; an edit saved with its reason.
Synthetic names and prices only."""
import os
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
        print('FAIL', name, '<-', str(info)[:500])


import ai_quote_read as R      # noqa: E402
import assistant_guide as G      # noqa: E402
import lorry_quotes as LQ      # noqa: E402
import lorry_use as U      # noqa: E402
import quote_changes as QC      # noqa: E402
import quote_records as QR      # noqa: E402

# ── a quantity on every fee ──
L = QR._lines([{'type': 'Ocean freight', 'rate': 45, 'uom': 'CBM', 'qty': 6}, {'type': 'CFS', 'rate': 38, 'uom': 'W/M', 'qty': 1}, {'type': 'B/L', 'rate': 180, 'uom': 'BL', 'qty': 1}, {'type': 'BAF', 'rate': 12, 'uom': '%', 'qty': 3}, {'type': 'Air', 'rate': 9, 'uom': 'KG'}])
check('kept for a fee per CBM or W/M, also 1; not for a percentage; none typed, none kept', [x.get('qty') for x in L] == [6, 1, None, None, None], L)
own = {'own': True, 'cbm': 3.5, 'kg': 1200}
check('the quotation itself: the quantity typed, else the cargo', [QC._qty(x, own, True) for x in L[:3]] == [6, 1, 1] and QC._qty(L[4], own, True) == 1200, [QC._qty(x, own, True) for x in L])
check('for a job: its own cargo', QC._qty(L[0], {'cbm': 10}, False) == 10)
rec = R.reconcile({'mode': 'LCL', 'cargo': {'cbm': 1.4}, 'lines': [{'type': 'Ocean freight', 'rate': 45.0, 'uom': 'CBM', '_qty': 1.4, '_amount': 63.0}, {'type': 'CFS charges', 'rate': 38.0, 'uom': 'W/M', '_qty': 2.0, '_amount': 76.0}]})
rec = rec[0] if isinstance(rec, tuple) else rec
rec = rec or {}
got = [x.get('qty') for x in rec.get('lines') or []]
check('a scan keeps the quantity printed on a fee when it is not the cargo\'s', got == [None, 2.0], rec)

# ── how many lorries a quantity is ──
check('trips: 6 of a job of 3 trips are 2 lorries', [U.lorries_of(*a) for a in (('6', 'TRIP', '3', ''), ('3', 'TRIP', '3', ''), ('4', 'TRIP', '', ''), ('5', 'TRIP', '3', '', 2), ('6', 'DAY', '3', '2'), ('18.5', 'TON', '1', '', 2), ('', 'TRIP', '2', ''))] == [2, 1, 4, 2, 3, 2, 1])

A, B = 'a' * 8, 'b' * 8
ONE = {'id': 'q1', 'lines': [{'id': 'l1', 'vehicle': '10T lorry', 'from': 'Penang', 'to': 'Johor Bahru', 'units': 5}, {'id': 'l2', 'vehicle': '20T 40ft', 'from': 'Penang', 'to': 'Johor Bahru', 'units': None}]}


def job(no='Q-261201', state='', sel='', qty='6', line='l1', day='', **more):
    bid = {'rate': '1500', 'qty': qty, 'uom': 'TRIP', 'quote': {'src': 'lq', 'id': 'q1', 'lineId': line, 'vehicle': '10T lorry', 'route': 'Penang → Johor Bahru', 'lorries': 1}}
    return {'id': no, 'quotationNumber': no, 'meta': {'trips': '3', 'project': 'ZZ-25', 'deliveryDate': day}, 'managementDecision': {'status': state} if state else {}, 'selectedSupplierId': sel,
            'suppliers': [{'id': A, 'name': 'Haulier One'}, {'id': B, 'name': 'Haulier Two'}],
            'sections': [{'rows': [{'bids': {A: bid, B: {'rate': '1600', 'qty': '6', 'uom': 'TRIP'}}}]}], **more}


def use(*jobs, today='2026-12-28', done=()):
    return U.usage([ONE], [x for j in jobs for x in U._of_doc(j)], today, set(done)).get('q1', {})


u = use(job(state='Finalized', sel=A))
check('an approved job uses them, with the job named', u['l1']['used'] == 2 and u['l1']['planned'] == 0 and u['l1']['jobs'][0]['project'] == 'ZZ-25' and u['l1']['jobs'][0]['n'] == 2, u)
check('given to another haulier: none', use(job(state='Finalized', sel=B)) == {})
check('still compared: planned, not used', use(job())['l1']['used'] == 0 and use(job())['l1']['planned'] == 2)
check('changed to one lorry: one', use(job(state='Finalized', sel=A, qty='3'))['l1']['used'] == 1)
check('two jobs add up', use(job(state='Finalized', sel=A), job('Q-261202', 'Manager Approved', A, '3'))['l1']['used'] == 3)
check('back after the delivery date, not on the day', use(job(state='Finalized', sel=A, day='2026-12-27')) == {} and use(job(state='Finalized', sel=A, day='2026-12-28'))['l1']['used'] == 2)
check('back once the invoice is approved', use(job(state='Finalized', sel=A), done=[('Q-261201', A)]) == {})
check('a line typed anew is found by its lorry', use(job(state='Finalized', sel=A, line='gone'))['l1']['used'] == 2)
check('approved without a supplier said: not counted', use(job(state='Finalized')) == {})
bad = job(state='Finalized', sel=A)
bad['sections'][0]['rows'][0]['bids'][A]['notApplicable'] = True
check('N/A or without a rate: not counted', use(bad) == {})
svc = [{'kind': 'Lorry transport', 'name': 'Transportation — 20T 40ft', 'supplier': 'Haulier One', 'rate': '2500', 'qty': '3', 'uom': 'TRIP', 'src': 'lq', 'srcId': 'q1', 'srcLine': 'l2'},
       {'kind': 'Lorry transport', 'name': 'Transportation — 20T 40ft', 'supplier': 'Haulier Two', 'rate': '2400', 'qty': '3', 'uom': 'TRIP'}]
check('beside the comparison: only the haulier that counts', 'l2' not in use(job(state='Finalized', sel=B, services=svc)) and use(job(state='Finalized', sel=B, services=[{**svc[0], 'pick': True}, svc[1]]))['l2']['used'] == 1)
check('an odd old job does not stop it', U._of_doc({'suppliers': None, 'sections': None}) == [] and U._of_doc({'meta': None, 'services': ['x'], 'sections': [None]}) == [])

check('Ollie knows', (G.howto('how many lorries are left') or {}).get('key') == 'lorries_left' and (G.howto('replace a supplier quotation') or {}).get('key') == 'quote_overwrite')

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import db_backend as db
    who = {'id': 1, 'username': 'alex', 'display_name': 'Alex Example', 'role': 'admin'}
    q = LQ.create({'supplier': 'Haulier One', 'ref': 'T25', 'validUntil': '2027-03-31', 'lines': [{'vehicle': '10T lorry', 'rate': '1500', 'units': '5'}]}, who)
    keep = [dict(x) for x in q['lines']]
    e = LQ.update(q['id'], {**q, 'stamp': q['updatedAt'], 'lines': [{**keep[0], 'rate': '1650', 'units': '4'}]}, who, 'Agreed by phone')
    h = e['edits'][0]
    check('an edit keeps the figures of before, who and why', h['reason'] == 'Agreed by phone' and h['editedBy'] == 'Alex Example' and h['lines'][0]['rate'] == 1500 and h['lines'][0]['units'] == 5 and h['changes'][0]['dir'] == 'up' and e['lines'][0]['id'] == keep[0]['id'], h)
    e = LQ.update(q['id'], {**e, 'stamp': e['updatedAt']}, who)
    check('nothing changed: nothing added', len(e['edits']) == 1)
    r = LQ.replace(q['id'], {**e, 'ref': 'T26', 'lines': [{**e['lines'][0], 'rate': '1700'}]}, 'New rates', who)
    check('a replacement keeps the edits, an edit after it that it was replaced', len(r['edits']) == 1 and LQ.update(q['id'], {**r, 'stamp': r['updatedAt'], 'notes': 'x'}, who, 'note')['replacedAt'] == r['replacedAt'])
    LQ.delete(q['id'], who)
    base = {'supplier': 'Alpha Example', 'origin': 'Port Example', 'destination': 'Town T25', 'mode': 'LCL', 'validUntil': '2027-03-31', 'lines': [{'type': 'Ocean freight', 'rate': 45, 'uom': 'CBM', 'qty': 6}]}
    a = QR.save(base, who)
    b = QR.save({**base, 'id': a['id'], 'rev': a['rev'], 'project': 'ZZ-25', 'reason': 'Project added'}, who)
    check('a quote record: the reason too, also when no rate changed', b['edits'][0]['reason'] == 'Project added' and b['lines'][0]['qty'] == 6 and 'reason' not in b, b.get('edits'))
    b = QR.save({**base, 'id': a['id'], 'rev': b['rev'], 'project': 'ZZ-25', 'reason': 'Again'}, who)
    check('nothing changed: nothing added', len(b['edits']) == 1)
    with db.connect(QR.DB) as c:
        c.execute('DELETE FROM bm_quote_records WHERE id=?', (a['id'],))
        c.commit()
    idx = U.index()
    check('the index reads every job', isinstance(idx['names'], list) and isinstance(idx['uses'], list))
print('v1d25: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
