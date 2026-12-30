"""1D22 · Quote Data by load: LCL, a 20ft, a 40ft and a 40HC on one route each have their own price — read from the supplier's paper,
compared size by size, the same in the browser and on the server. The fixed prices of a supplier for several sizes: typed together,
read from a price list with a column for each size. Synthetic data only."""
import json
import os
import re
import sys
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
import ai_quote_read as A  # noqa: E402
import quote_changes as QC  # noqa: E402
import quote_loads as QL  # noqa: E402
import quote_records as QR  # noqa: E402
import quote_text_read as T  # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:900])


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


# ── the loads of a quotation: the browser gives the same (tests/javascript/test_v1d22.js reads the same file) ──
for c in json.loads(read('tests/fixtures/quote_loads.json')):
    r = c['rec']
    got = {k: QC.estimate(QL.for_load(r, k), r.get('cargo') or {})['total'] for k in QL.loads(r)}
    check('loads: ' + c['name'], list(got) == list(c['loads']) and all(abs(got[k] - c['loads'][k]) < .005 for k in got), [got, c['loads']])
check('the names of the loads are those of the page', all("['%s', '%s']" % (k, v) in read('web/quote_record_calc.js') for k, v in QL.NAMES.items()), QL.NAMES)
check('a size in words', [QL.boxes(t) for t in ('THC 20/40GP', "40'GP/HC", '40 footer', 'FAF 20ft', '45 HQ', '40 pallets', 'RM 20.50')] == [['20FT', '40GP'], ['40GP', '40HC'], ['40'], ['20FT'], ['45HC'], [], []], QL.boxes('THC 20/40GP'))
check('the server takes the load of a fee as the page does, and only those', QR._lines([{'type': 'Freight', 'rate': 1, 'uom': 'CONT', 'load': '40HC'}, {'type': 'B/L', 'rate': 1, 'uom': 'BL', 'load': 'ALL'}, {'type': 'x', 'rate': 1, 'load': '<b>'}])[0].get('load') == '40HC'
      and [l.get('load') for l in QR._lines([{'type': 'B/L', 'rate': 1, 'uom': 'BL', 'load': 'ALL'}, {'type': 'x', 'rate': 1, 'load': '<b>'}])] == ['ALL', None], QR._lines([{'type': 'B/L', 'rate': 1, 'uom': 'BL', 'load': 'ALL'}]))


# ── a supplier's paper with a price for each size ──
def doc(*rows):
    return {'body': '', 'pages': [{'page': 1, 'ocr': False, 'lines': [{'y': y, 'cells': [{'t': t, 'x0': a, 'x1': b} for t, a, b in cells]} for y, cells in rows]}]}


def rec_of(*rows):
    return A.reconcile(A.record_from(T.reading(doc(*rows))))


HEAD = [(50, [('SAMPLE GLOBAL LINES SDN BHD', 50, 250), ('Ref: SGL-0010', 490, 548)]), (60, [('Date: 10/12/2026', 490, 548)])]
END = (230, [('Validity: until 31/01/2027.', 50, 200)])
r = rec_of(*HEAD, (90, [('Sea freight export, Example Port A to Example Port B. Prices in RM.', 50, 360)]),
           (110, [('Charges', 54, 90), ('LCL / CBM', 220, 265), ("20'GP", 300, 330), ("40'GP", 380, 410), ("40'HC", 460, 490)]),
           (126, [('Ocean freight', 54, 110), ('95.00', 235, 262), ('1,850.00', 295, 332), ('3,300.00', 375, 412), ('3,450.00', 455, 492)]),
           (142, [('Terminal handling charges', 54, 160), ('38.00', 235, 262), ('545.00', 300, 332), ('815.00', 380, 412), ('815.00', 460, 492)]),
           (158, [('B/L fee', 54, 90), ('180.00', 232, 262), ('180.00', 300, 332), ('180.00', 380, 412), ('180.00', 460, 492)]), END)
tot = lambda r: {k: QC.estimate(QL.for_load(r, k), {'cbm': 1})['total'] for k in QL.loads(r)}   # noqa: E731
check('a table with a column for LCL and for each container: a price for each', tot(r) == {'LCL': 313.0, '20FT': 2575.0, '40FT': 4295.0, '40HC': 4445.0}, [tot(r), [(l['type'], l['rate'], l['uom']) for l in r['lines']]])
r = rec_of(*HEAD, (90, [('FCL export, Example Port A to Example Port B.', 50, 300)]), (110, [('No', 54, 66), ('Description', 104, 151), ('Rate (RM)', 295, 335), ('Unit', 412, 429)]),
           (126, [('1', 54, 60), ('Ocean freight', 104, 155), ('1,850.00', 295, 335), ("per 20'", 412, 449)]), (142, [('2', 54, 60), ('Ocean freight', 104, 155), ('3,300.00', 295, 335), ("per 40'", 412, 449)]),
           (158, [('3', 54, 60), ('Ocean freight', 104, 155), ('3,450.00', 295, 335), ("per 40'HC", 412, 449)]), (174, [('4', 54, 60), ('THC', 104, 130), ('545.00', 295, 335), ("per 20'", 412, 449)]),
           (190, [('5', 54, 60), ('THC', 104, 130), ('815.00', 295, 335), ("per 40'/40'HC", 412, 470)]), (206, [('6', 54, 60), ('B/L fee', 104, 130), ('180.00', 295, 335), ('per set', 412, 449)]), END)
check('the size in the unit of each row', tot(r) == {'20FT': 2575.0, '40FT': 4295.0, '40HC': 4445.0}, [tot(r), [(l['type'], l['rate'], l['uom']) for l in r['lines']]])
r = rec_of(*HEAD, (90, [('FCL export 1 x 40HC, Example Port A to Example Port B.', 50, 300)]), (110, [('No', 54, 66), ('Description', 104, 151), ('Rate (RM)', 295, 335), ('Unit', 412, 429)]),
           (126, [('1', 54, 60), ('Ocean freight', 104, 155), ('3,450.00', 295, 335), ('per container', 412, 460)]), (142, [('2', 54, 60), ('B/L fee', 104, 130), ('180.00', 295, 335), ('per set', 412, 449)]), END)
check('one size said for the whole paper', tot(r) == {'40HC': 3630.0}, [tot(r), r.get('cargo')])
# where from and where to, as forwarders write it: a town with its country, our own place, both ports on one line
FEES = [(210, [('Charges', 54, 90), ("20'GP", 300, 330), ("40'HC", 460, 490)]), (226, [('Ocean freight', 54, 110), ('1,850.00', 295, 332), ('3,450.00', 455, 492)]), (242, [('B/L fee', 54, 90), ('180.00', 300, 332), ('180.00', 460, 492)])]
route = lambda *rows: (lambda r: (r.get('origin'), r.get('destination')))(T.reading(doc(*HEAD, (165, [('Import, sea freight', 50, 140)]), *[(180 + 14 * i, c) for i, c in enumerate(rows)], *FEES)))   # noqa: E731
HOME = ('Shanghai, China', 'Boilermech, Subang')
seen = {'labels': route([('Origin: Shanghai, China', 50, 170)], [('Destination: Boilermech, Subang', 50, 220)]), 'one line': route([('Origin: Shanghai, China', 50, 170), ('Destination: Boilermech, Subang', 300, 460)]),
        'the colon apart': route([('Origin', 50, 80), (': Shanghai, China', 120, 220)], [('Destination', 50, 100), (': Boilermech, Subang', 120, 240)]), 'from and to': route([('From: Shanghai, China', 50, 170)], [('To: Boilermech, Subang', 50, 220)]),
        'a sentence': route([('From Shanghai, China to Boilermech, Subang', 50, 300)]), 'the route alone': route([('Import, Shanghai, China to Boilermech, Subang', 50, 300)])}
check('a town with its country, and our own place, are read whole', all(v == HOME for v in seen.values()), seen)
check('both ports on one line: each ends where the next begins', route([('POL: Shanghai', 50, 120), ('POD: Port Klang', 300, 400)]) == ('Shanghai', 'Port Klang'), route([('POL: Shanghai', 50, 120), ('POD: Port Klang', 300, 400)]))
check('"To: Boilermech …" alone is who the paper is for, not where it goes', route([('To: Boilermech Example Sdn Bhd', 50, 220)]) in ((None, None), ('', '')) and route([('To: Boilermech', 50, 220)]) in ((None, None), ('', '')), route([('To: Boilermech', 50, 220)]))
check('Claude is asked to write the size with the fee', re.search(r'20GP|40HC', read('backend/ai_quote_read.py')) is not None)

# ── a new quotation against the one it replaces ──
fee = lambda t, r, u='CONT', **k: dict({'type': t, 'rate': r, 'uom': u}, **k)      # noqa: E731
old = {'mode': 'FCL', 'lines': [fee('Ocean freight (20GP)', 1000), fee('Ocean freight (40HC)', 2100), fee('THC (20GP)', 500), fee('THC (40HC)', 800)]}
new = {'mode': 'FCL', 'lines': [fee('Ocean freight (40HC)', 2300), fee('THC (40HC)', 800), fee('Ocean freight (40GP)', 2200)]}
d = {c['type']: c for c in QC.diff(old['lines'], new['lines']) if c['dir'] != 'gone'}
check('a 40HC is compared with the 40HC before it, never with a 20ft', d['Ocean freight (40HC)']['old'] == 2100 and d['Ocean freight (40HC)']['dir'] == 'up' and d['Ocean freight (40GP)']['dir'] == 'new', d)
check('what the whole paper comes to, size by size, before and after', QC.totals(old, new) == [{'load': '20FT', 'was': 1500.0, 'now': None}, {'load': '40HC', 'was': 2900.0, 'now': 3100.0}, {'load': '40FT', 'was': None, 'now': 2200.0}], QC.totals(old, new))
road = lambda *t: {'mode': 'Land', 'lines': [fee(n, v, 'TRIP') for n, v in t]}       # noqa: E731
check('lorry by lorry: a 10-tonne lorry is not compared with a 40ft trailer', QC.totals(road(('10T lorry', 1400), ('Toll', 50)), road(('10 ton lorry', 1500), ('40ft trailer', 2600))) == [{'load': 'LORRY 10T', 'was': 1450.0, 'now': 1500.0}, {'load': 'LORRY 40ft', 'was': None, 'now': 2600.0}],
      QC.totals(road(('10T lorry', 1400), ('Toll', 50)), road(('10 ton lorry', 1500), ('40ft trailer', 2600))))
check('… whose size is not written goes with the only size there is', QC.totals(road(('Transport by lorry', 1400)), road(('10 ton lorry', 1500))) == [{'load': 'LORRY 10T', 'was': 1400.0, 'now': 1500.0}] and QL.route_loads([road(('Lorry', 1)), road(('5T lorry', 1)), road(('10T lorry', 1))]) == [['LORRY'], ['LORRY 5T'], ['LORRY 10T']],
      QC.totals(road(('Transport by lorry', 1400)), road(('10 ton lorry', 1500))))
d = {c['type']: c for c in QC.diff(road(('Transport, 10 ton lorry', 1400), ('Toll', 50))['lines'], road(('Transport, 40ft trailer', 2600), ('Transport, 10T lorry', 1500))['lines'])}
check('… and rate by rate', d['Transport, 10T lorry']['old'] == 1400 and d['Transport, 40ft trailer']['dir'] == 'new' and d['Toll']['dir'] == 'gone', d)
check('the names of the lorries and the barges, as on the page', [QL.name(k) for k in ('LORRY', 'LORRY 10T', 'LORRY 40ft', 'LORRY 35T low loader', 'LORRY low loader', 'LORRY 10T crane', 'BARGE 300ft')] == ['Lorry', 'Lorry 10T 24ft', 'Trailer 20T 40ft', 'Low loader 35T', 'Low loader', 'Lorry crane 10T', 'Barge 300ft']
      and [QL.sized(k) for k in ('LORRY', 'LORRY 10T', '40HC', 'LCL', 'BARGE 300ft')] == [False, True, True, False, True], [QL.name(k) for k in ('LORRY 35T low loader', 'LORRY 10T crane')])
check('… a lorry then, a container now: the whole quotation', [t['load'] for t in QC.totals({'mode': 'Land', 'lines': [fee('10T lorry', 500, 'TRIP')]}, new)] == [''], QC.totals({'mode': 'Land', 'lines': [fee('10T lorry', 500, 'TRIP')]}, new))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    who = {'id': 2, 'displayName': 'Sam Example', 'role': 'user', '_tab': str(uuid.uuid4())}
    n = 'Loads Example ' + uuid.uuid4().hex[:6]
    # a quotation with sizes replaced by a new one: the totals size by size are kept with it
    base = {'supplier': n, 'origin': 'Example Port A', 'destination': 'Example Port B', 'mode': 'FCL', 'validUntil': '2027-06-30', 'lines': old['lines']}
    q = QR.save(base, who)
    q = QR.replace(q['id'], dict(base, lines=new['lines'], validUntil='2027-12-31'), 'new rates from January', who)
    t = (q.get('history') or [{}])[0].get('totals') or {}
    check('a replaced quotation keeps what each size came to', t.get('load') == '40HC' and (t.get('was'), t.get('now')) == (2900.0, 3100.0) and [x['load'] for x in t.get('loads') or []] == ['20FT', '40HC', '40FT'], t)
    QR.delete(q['id'], {'id': 1, 'displayName': 'Mira Example', 'role': 'manager'})

ours = [read(p) for p in ('backend/quote_loads.py',)]
check('no Chinese in the new files', not any(re.search('[\u3400-\u9fff]', s) for s in ours))
print('test_v1d22: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
