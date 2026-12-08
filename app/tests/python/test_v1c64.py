"""1C64: one lorry, several jobs — two projects on one lorry, or a lorry that unloads at more than one place — in
Request, Quotation, Work Orders and Deliveries (the driver's page too), the cost shared between the jobs by weight,
volume, weight × distance or the % typed; the price change against earlier invoices in the Quotation. Synthetic data only; the
database part runs only on the test database."""
import json
import os
import re
import subprocess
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
        print('FAIL', name, '<-', str(info)[:400])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


import trip_jobs as tj   # noqa: E402

# ── the sharing rules ────────────────────────────────────────────────────────────────────────────────────────────────
stops = tj.clean_stops([{'id': 'dropone001', 'name': 'EXAMPLE TOWN', 'km': 120}, {'name': ''}])
check('drops: an empty row is not kept, the km stays', len(stops) == 1 and stops[0]['km'] == 120)
jobs = tj.clean_jobs([{'id': 'jobaaaa001', 'project': 'PB1234', 'weightKg': '6,000', 'drop': 'dropone001'},
                      {'id': 'jobbbbb002', 'project': 'PB5678', 'weightKg': 2000},
                      {'project': '', 'wo': '', 'doNo': '', 'cargo': ''},
                      {'id': 'jobccccc03', 'project': 'PB9999', 'drop': 'gone'}], stops)
check('jobs: an empty row is not kept; a drop that is not on the trip becomes the last drop',
      [j['project'] for j in jobs] == ['PB1234', 'PB5678', 'PB9999'] and jobs[0]['weightKg'] == 6000 and jobs[2]['drop'] == '')
two = jobs[:2]
s = tj.shares(two, stops, 'auto', 260)
check('auto, different drops: by weight × distance (6 t × 120 km against 2 t × 260 km)', s['basis'] == 'tkm' and s['shares'] == {'jobaaaa001': 58.1, 'jobbbbb002': 41.9}, s)
same = [dict(j, drop='') for j in two]
check('auto, one drop: by weight', tj.shares(same, stops, 'auto', 260)['shares'] == {'jobaaaa001': 75.0, 'jobbbbb002': 25.0})
check('auto, one drop, no weights: by m³, then equally',
      tj.shares([dict(j, weightKg=None, cbm=c) for j, c in zip(same, (10, 30))], stops)['shares'] == {'jobaaaa001': 25.0, 'jobbbbb002': 75.0}
      and tj.shares([dict(j, weightKg=None) for j in same], stops)['basis'] == 'equal')
check('auto, different drops, no weights: by distance', tj.shares([dict(j, weightKg=None) for j in two], stops, 'auto', 260)['basis'] == 'km')
check('a chosen basis without its figures falls back (and says why)', tj.shares(two, stops, 'cbm', 260)['basis'] == 'tkm' and 'missing' in tj.shares(two, stops, 'cbm', 260)['why'])
m = tj.shares([dict(two[0], share=70), dict(two[1], share=20)], stops, 'manual')
check('by the % typed: 70 + 20 is not 100 → not ok', m['basis'] == 'manual' and m['ok'] is False)
check('… 70 + 30 is', tj.shares([dict(two[0], share=70), dict(two[1], share=30)], stops, 'manual')['ok'])
three = [{'id': 'a%09d' % i, 'project': 'P%d' % i} for i in range(3)]
check('equal thirds add up to 100.0 (the rounding to the biggest)', sum(tj.shares(three, [], 'equal')['shares'].values()) == 100.0)
check('one job carries the whole cost', tj.shares(jobs[:1], stops)['shares'] == {'jobaaaa001': 100.0})
sp = tj.split_amount(1000.01, {'a': 60.0, 'b': 40.0})
check('an amount shared to the cent, adding up', sp == {'a': 600.01, 'b': 400.0}, sp)
sp = tj.split_amount(None, {'a': 60.0, 'b': 40.0}, [{'id': 'a', 'drop': ''}, {'id': 'b', 'drop': 'dropone001'}],
                     [{'amount': 900, 'drop': None}, {'amount': 150, 'drop': 'dropone001'}])
check('an extra drop fee goes to the jobs unloaded there only', sp == {'a': 540.0, 'b': 510.0}, sp)
fj = tj.clean_jobs([{'id': 'jobfffff001', 'project': 'PB1234', 'lengthFt': 20, 'pieces': '3', 'dims': '6.0 × 2.4 × 2.8', 'customer': 'EXAMPLE CO'},
                    {'id': 'jobfffff002', 'project': 'PB5678', 'lengthFt': 20 + 40 - 40 + 20}, {'dims': ''}])
check('jobs keep the deck length (ft), pieces, biggest piece and customer; a row with only those is a job',
      fj[0]['lengthFt'] == 20 and fj[0]['pieces'] == 3 and fj[0]['customer'] == 'EXAMPLE CO' and len(fj) == 2)
check('auto, one drop, no weights or m³: by deck length (ft)', tj.shares(fj, [])['basis'] == 'ft' and tj.shares(fj, [])['shares'] == {'jobfffff001': 33.3, 'jobfffff002': 66.7})
check('a job\'s size in one line (t, ft, m³, pieces, biggest piece)', tj.size({'weightKg': 4500, 'lengthFt': 20, 'cbm': 18, 'pieces': 3, 'dims': '6.0 × 2.4 × 2.8'})
      == '4.5 t · 20 ft deck · 18 m³ · 3 pcs · biggest 6.0 × 2.4 × 2.8 m')
check('projects of the jobs, first one first, no repeats', tj.projects([{'project': 'PB2'}, {'project': 'PB1'}, {'project': 'PB2'}]) == ['PB2', 'PB1'])

# ── the page has the same rules (bm_jobs.js) ─────────────────────────────────────────────────────────────────────────
import random   # noqa: E402
random.seed(64)
cases = []
for _ in range(600):
    st = [{'id': 's%09d' % i, 'name': 'S', 'km': random.choice([None, 25, 50, round(random.uniform(5, 400), 1)])} for i in range(random.randint(0, 3))]
    js = [{'id': 'j%09d' % i, 'weightKg': random.choice([None, 0, 1, 3, round(random.uniform(100, 20000))]), 'cbm': random.choice([None, 1, 3, round(random.uniform(1, 60), 1)]),
           'lengthFt': random.choice([None, 0, 10, 20, round(random.uniform(4, 45), 1)]), 'pieces': random.choice([None, 1, 3, 12]),
           'dims': random.choice(['', '6.0 × 2.4 × 2.8', '3 x 2 x 2 m']),
           'drop': random.choice([''] + [x['id'] for x in st]), 'share': random.choice([None, 25, round(random.uniform(0, 100), 1)])} for i in range(random.randint(1, 7))]
    b, tk = random.choice(tj.BASES), random.choice([None, 100, round(random.uniform(10, 800), 1)])
    cases.append({'jobs': js, 'stops': st, 'basis': b, 'tk': tk, 'py': tj.shares(js, st, b, tk), 'size': [tj.size(j) for j in js]})
node = """const C=JSON.parse(require('fs').readFileSync(0,'utf8'));global.window=global;require(process.argv[1]);let bad=0;
for(const c of C){const r=BMJobs.shares(c.jobs,c.stops,c.basis,c.tk),p=c.py;
 if(!(r.basis===p.basis&&r.ok===p.ok&&Object.keys(p.shares).every(k=>Math.abs(p.shares[k]-r.shares[k])<1e-9)))bad++;
 c.jobs.forEach((j,i)=>{if(BMJobs.size(j)!==c.size[i]){bad++;if(bad<4)console.error(JSON.stringify([BMJobs.size(j),c.size[i]]))}})}
const a=BMJobs.splitAmount(1000.01,{a:60,b:40});console.log(JSON.stringify({bad,a}))"""
try:
    out = subprocess.run(['node', '-e', node, str(APP / 'web' / 'bm_jobs.js')], input=json.dumps(cases), capture_output=True, text=True, timeout=60)
    res = json.loads(out.stdout.strip().splitlines()[-1])
    check('the page shares (and writes each job\'s size) exactly as the server (600 random trips)', res['bad'] == 0 and res['a'] == {'a': 600.01, 'b': 400}, res)
except FileNotFoundError:
    check('Node.js present for the page check (skipped)', True)

# ── the pages ────────────────────────────────────────────────────────────────────────────────────────────────────────
bj, dj, tr, qw, wo, dv = (read('web/' + f) for f in ('bm_jobs.js', 'deliveries.js', 'trip_requests.js', 'quotation_workbench.js', 'workorders.js', 'driver.js'))
check('one editor for jobs and drops, used by Request, Quotation, Work Orders and Deliveries',
      all(x in bj for x in ('function editor(', 'function stopsEditor(', 'async function routeThrough(')) and 'BMJobs.editor' not in bj
      and all('J.editor(' in x for x in (dj, tr, wo)) and 'J.editor(jb' in qw)
check('the road goes through the drops, leg by leg (each drop knows its km from the start)', 'BMJobs.routeThrough(P,d.fromGeo' in dj and 'BMJobs.routeThrough(P(),a,S.form.stops' in tr)
check('Deliveries: times and a signed DO / POD for every drop on the way (office and driver)', 'function timeline(d)' in dj and 'data-now-stop' in dj and "stopKey=id=>'sp_'" in dj
      and "'stop:'+x.id+':'+kind" in dv)
check('Deliveries list and report show the jobs and their share', "class=\"dl-mini jobs\"" in dj and 'Jobs on this lorry · shared' in dj)
check('Quotation: every supplier\'s total shared between the jobs', 'function qxSplitHtml(gross)' in qw and 'qxSplitHtml(v.gross)' in qw)
check('Quotation: Price change vs earlier invoices replaces "Ask for a better price" (strict history only, no other quotation as a basis)',
      'function qxPriceChange()' in qw and "'/api/quotation-history/batch'" in qw and 'Another quotation for the same scope' not in qw
      and 'fee-check' not in qw and 'Dear ${a.sp.name' in qw and 'PRICE CHANGE VS EARLIER INVOICES' in qw)
check('Quotation: the jobs editor asks tonnes, deck length, pieces, biggest piece and customer',
      all(x in bj for x in ("fld('weightT','Weight (t)'", "fld('lengthFt','Deck length (ft)'", "fld('pieces','Pieces'", "fld('dims','Biggest piece", "fld('customer','Customer / consignee'")))
check('Quotation dark: the jobs / drops panel uses a brighter teal', 'html:not([data-theme="light"]) .qx-jobs-panel .bmj-add' in read('web/quotation_workbench.css'))
check('Work Orders: the jobs print with their share of the amount before SST', 'JOBS ON THIS LORRY — the amount before SST shared' in wo)
check('the loaders bring bm_jobs', "bm_jobs.js" in read('web/delivery_view.js') and "bm_jobs.js" in read('web/request_view.js')
      and "bm_jobs.js" in read('web/workorder_view.js') and 'bm_jobs.js?v=1C64' in read('web/quotation_workbench.html'))
iv, ivj = read('backend/invoice_verification.py'), read('web/invoice_verification.js')
check('AI Verification: an invoice of a shared lorry shows each job\'s part of the NET; Journey keeps the invoice whole, the shares go with each fee',
      "'sharedTrip':shared_trip" in iv and "extra['sharedTrip']=" in iv and 'function vxSharedTrip(rec)' in ivj and 'vxSharedTrip(rec)+vxSavedShipmentDetails(rec)' in ivj)
check('English only', not re.search(r'[一-鿿]', bj + read('backend/trip_jobs.py')))

# ── Price change vs earlier invoices: the History check's strict rule, every line at once ─────────────────────────
import quotation_price_history as qph   # noqa: E402
import trip_requests as trq   # noqa: E402
def _row(i, sup, date, net, ft='40FT', verified=True):
    r = {'id': 'qa-pc-%d' % i, 'basis': 'ACTUAL', 'description': 'Transportation 20T 40ft trailer', 'supplier': sup, 'invoiceDate': date,
         'invoiceRef': 'INV-EX-%04d' % i, 'netRM': net, 'quantity': 1, 'uom': 'TRIP', 'origin': 'EXAMPLE TOWN', 'dest': 'EXAMPLE SITE',
         'tonnage': '20T', 'lengthFt': ft, 'currency': 'MYR', 'projectNo': 'PB1234'}
    if verified:
        r.update(verificationId='v%d' % i, auditStatus='FEE_LEVEL_VERIFIED')
    return r
ledger = [_row(1, 'Example Haulage', '2026-03-02', 3600), _row(2, 'Example Haulage', '2026-07-10', 3800), _row(3, 'Sample Freight', '2026-05-01', 4500),
          _row(4, 'Example Haulage', '2026-08-01', 2100, ft='20FT'), _row(5, 'Example Haulage', '2026-09-01', 1000, verified=False)]
bt = qph.batch(ledger, origin='EXAMPLE TOWN', destination='EXAMPLE SITE', lines=[
    {'key': 'r1', 'fee': 'Transport 20T 40ft trailer', 'suppliers': [{'id': 's1', 'name': 'Example Haulage', 'uom': 'TRIP'}, {'id': 's2', 'name': 'Sample Freight', 'uom': 'trip'},
                                                                    {'id': 's3', 'name': 'New Co', 'uom': 'TRIP'}, {'id': 's4', 'name': 'Example Haulage', 'uom': 'LOT'}, {'id': 's5', 'name': 'Sample Freight', 'uom': ''}]},
    {'key': '', 'fee': 'x'}, {'key': 'r2', 'fee': ''}])
L1 = bt['lines'].get('r1', {}).get('suppliers', {})
check('price change: the supplier\'s own verified invoices, newest first (the 20 ft lorry and the unverified one left out)',
      [x['invoice'] for x in L1.get('s1', {}).get('own', [])] == ['INV-EX-0002', 'INV-EX-0001'] and L1['s1']['own'][0]['unitRate'] == 3800, L1.get('s1'))
check('price change: the unit is compared as the same unit (trip = TRIP)', [x['invoice'] for x in L1.get('s2', {}).get('own', [])] == ['INV-EX-0003'])
check('price change: a supplier with no invoice of its own gets the latest of any supplier, and is told so',
      not L1['s3']['own'] and L1['s3']['any'][0]['invoice'] == 'INV-EX-0002' and 'not invoiced' in L1['s3']['why'], L1.get('s3'))
check('price change: another unit, or no unit, is never compared', not L1['s4']['own'] and not L1['s4']['any'] and not L1['s5']['any'] and 'unit' in L1['s5']['why'])
check('price change: lines without a key or a fee are skipped', list(bt['lines']) == ['r1'])
srv = read('server.py')
check('price change: one read-only call for every line (at most 40), anyone who may view quotations; the old fee-check is gone',
      "url=='/api/quotation-history/batch'" in srv and "access.allowed(user,'quotation','view')" in srv.split("url=='/api/quotation-history/batch'")[1][:400]
      and 'fee-check' not in srv and 'def fee_check' not in read('backend/trip_requests.py'))

# ── maps: never a lorry across continents ──────────────────────────────────────────────────────────────────────
import places   # noqa: E402
pl = read('backend/places.py')
check('maps: places on one continent but far apart go by sea (road to the port, the shipping lane, road from the port)',
      'FAR_KM = 1500' in pl and 'far = line > FAR_KM' in pl and 'and not far:' in pl and "trip['overseas'] = True" in pl and "key = 'route4:" in pl and 'ENGINE = 4' in pl)
bp = read('web/bm_places.js')
check('maps: a stored lorry route between far places is worked out again; offline, far places show no lorry estimate',
      "((!r.mode||r.mode==='road')&&Number(r.straightKm)>FAR_KM)" in bp and 'if(line>OFFLINE_KM)return {km:null,noRoad:true,offline:true' in bp
      and 'r.noRoad&&r.offline' in bp)
check('Deliveries: no lorry arrival time for a trip that goes by sea', "(r.mode&&r.mode!=='road'))return null;" in read('web/deliveries.js'))
if os.environ.get('BM_ROUTE_LIVE') == '1':
    ab = places.route((3.048, 101.581), (5.30, -4.02))
    check('Subang → Abidjan: by sea via Port Klang, never a lorry', ab.get('mode') in ('sea', 'road+sea') and any(l['mode'] == 'sea' for l in ab.get('legs') or []), ab.get('mode'))

# ── the database part ────────────────────────────────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import deliveries as dl
    m_ = {'id': 3, 'displayName': 'Manager QA', 'role': 'manager'}
    d_ = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'links': {'projectNo': 'PB1234', 'doNo': 'DO-EX-0001'}, 'route': {'km': 260}}, m_)
    d_ = dl.save({'id': d_['id'], 'updatedAt': d_['updatedAt'], 'stops': [{'id': 'dropone001', 'name': 'EXAMPLE DROP', 'km': 120}], 'split': 'auto',
                  'jobs': [{'project': 'PB1234', 'doNo': 'DO-EX-0001', 'weightKg': 6000, 'drop': 'dropone001'}, {'project': 'PB5678', 'doNo': 'DO-EX-0002', 'weightKg': 2000}]}, m_)
    check('delivery: two jobs, both projects, the first job where one project is shown', d_['projects'] == ['PB1234', 'PB5678'] and d_['links']['projectNo'] == 'PB1234'
          and d_['jobSummary']['basis'] == 'tkm' and d_['jobSummary']['jobs'][0]['share'] == 58.1, d_.get('jobSummary'))
    check('delivery: a signed DO / POD to take at the drop (needed)', any(s['key'] == 'sp_dropone001' and s['required'] for s in dl.steps_of(d_)) and d_['checklist']['total'] == 9)
    check('delivery: the list says 2 jobs, 2 drops', next(x for x in dl.list_deliveries() if x['id'] == d_['id'])['jobs']['count'] == 2
          and next(x for x in dl.list_deliveries() if x['id'] == d_['id'])['drops'] == 2)
    check('delivery: the DO of the second job finds it (invoice checking)', any(x['id'] == d_['id'] for x in dl.find_for_refs('DO-EX-0002')))
    d2 = dl.save({'id': d_['id'], 'updatedAt': d_['updatedAt'], 'stopTimes': {'dropone001': {'arrived': '2026-12-08T10:00', 'delivered': '2026-12-08T11:30'}, 'nope00000': {'arrived': '2026-12-08T10:00'}}}, m_)
    check('delivery: the times at the drop, with who; an unknown drop is ignored', d2['stopTimes'] == {'dropone001': {'arrived': '2026-12-08T10:00', 'delivered': '2026-12-08T11:30'}}
          and d2['stopTimesBy']['dropone001']['delivered']['by'] == 'Manager QA')
    import io as _io
    from PIL import Image as _Im
    b_ = _io.BytesIO(); _Im.new('RGB', (300, 200), 'blue').save(b_, 'JPEG')
    d3 = dl.add_photo(d_['id'], b_.getvalue(), 'sp_dropone001', 'pod.jpg', '', '', m_)['delivery']
    d4 = dl.save({'id': d3['id'], 'updatedAt': d3['updatedAt'], 'stops': []}, m_)
    check('delivery: the drop taken off — its POD photo is kept (moved to Other), its job goes to the last drop, nothing is lost',
          any(p['step'] == 'other' and p.get('fromStep') == 'sp_dropone001' for p in d4['photos']) and all(j['drop'] == '' for j in d4['jobs']) and not d4['stopTimes'])
    d5 = dl.save({'id': d4['id'], 'updatedAt': d4['updatedAt'], 'jobs': [{'project': 'PB7777', 'wo': 'WO26-0009', 'doNo': 'DO-EX-0009', 'cargo': 'EXAMPLE CARGO'}]}, m_)
    check('delivery: back to one job — it becomes the delivery\'s own project / WO / DO / cargo', d5['jobs'] == [] and d5['links']['projectNo'] == 'PB7777'
          and d5['links']['woNo'] == 'WO26-0009' and d5['cargo'] == 'EXAMPLE CARGO' and 'projects' not in d5)
    # the driver
    d6 = dl.save({'id': d5['id'], 'updatedAt': d5['updatedAt'], 'stops': [{'id': 'droptwo002', 'name': 'EXAMPLE DROP TWO', 'km': 80}]}, m_)
    tok = dl.driver_link_make(d6['id'], m_, 'Driver QA', 30, True, '012-345 6789')['token']
    dev = 'k' * 43
    v_ = dl.driver_sign_in(tok, 'Driver QA', '0123456789', dev, 'Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile')
    check('driver: the drop on the way with its times, and its POD on the list', v_['stops'][0]['name'] == 'EXAMPLE DROP TWO' and any(s['key'] == 'sp_droptwo002' for s in v_['steps']))
    v2 = dl.driver_time(tok, 'stop:droptwo002:arrived', '2026-12-08T13:00', {'lat': 2.0, 'lon': 103.3, 'acc': 9}, '', dev, 'Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile')
    check('driver: Arrived at the drop is kept, marked as the driver\'s, with the place', v2['stops'][0]['times']['arrived'] == '2026-12-08T13:00'
          and v2['stops'][0]['by']['arrived'] == {'mine': True, 'place': True})
    try:
        dl.driver_time(tok, 'stop:notthere01:arrived', '2026-12-08T13:00', None, '', dev, '')
        check('driver: a drop that is not on the delivery is refused', False)
    except ValueError:
        check('driver: a drop that is not on the delivery is refused', True)
    check('driver: the office hears "arrived at drop 1 (…)"', dl._stop_word(dl.get(d6['id']), 'stop:droptwo002:arrived') == 'arrived at drop 1 (EXAMPLE DROP TWO)')
    # a request
    t_ = trq.save({'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE', 'project': 'PB1234', 'lorries': [{'type': '20T 40ft trailer', 'qty': 1}],
                   'stops': [{'id': 'dropone001', 'name': 'EXAMPLE DROP', 'km': 120}],
                   'jobs': [{'project': 'PB1234', 'weightKg': 6000, 'drop': 'dropone001'}, {'project': 'PB5678', 'weightKg': 2000}], 'split': 'auto'}, m_)
    check('request: the jobs and the drop are kept, the projects listed', len(t_['jobs']) == 2 and t_['stops'][0]['km'] == 120 and t_['projects'] == ['PB1234', 'PB5678'])
    t2 = trq.save(dict(t_, jobs=[{'project': 'PB1234'}]), m_)
    check('request: one job is no list', t2['jobs'] == [] and t2['projects'] == ['PB1234'])
    # a quotation and its work order
    import quotation_board as qb
    import workorders as wos
    qdoc = {'version': 59, 'meta': {'project': 'PB1234', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE',
                                    'stops': [{'id': 'dropone001', 'name': 'EXAMPLE DROP', 'km': 120}, {'name': ''}],
                                    'jobs': [{'project': 'PB1234', 'weightKg': 6000, 'drop': 'dropone001'}, {'project': 'PB5678', 'weightKg': 2000}, {'project': ''}], 'split': 'nonsense'},
            'suppliers': [{'id': 's1', 'name': 'EXAMPLE HAULAGE'}, {'id': 's2', 'name': 'SAMPLE FREIGHT'}], 'sections': [{'id': 'a', 'name': 'Main', 'rows': []}]}
    qb.validate(qdoc)
    check('quotation: jobs and drops cleaned on saving (empty rows out, an unknown way of sharing → auto)', len(qdoc['meta']['jobs']) == 2 and len(qdoc['meta']['stops']) == 1
          and qdoc['meta']['split'] == 'auto')
    _cs = qb.current_status
    qb.current_status = lambda d: 'Manager Approved'
    _ql = wos.quote_supplier_lines
    wos.quote_supplier_lines = lambda d, sid: ([{'description': 'Transport', 'myr': 4300.0, 'qty': 1, 'uom': 'TRIP', 'code': '', 'rate': 4300.0, 'currency': 'MYR', 'fx': 1}], [])
    try:
        fq = wos.from_quotation(dict(qdoc, id='00000000-0000-0000-0000-00000000abcd', quotationNumber='Q-99'), m_, 's1')
        check('work order from the quotation keeps the jobs and the drop', len(fq['order'].get('jobs') or []) == 2 and len(fq['order'].get('stops') or []) == 1)
    except Exception as exc:   # noqa: BLE001
        check('work order from the quotation keeps the jobs and the drop', False, exc)
    finally:
        qb.current_status = _cs
        wos.quote_supplier_lines = _ql

    # notes from the driver
    dn_ = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'notes': 'OFFICE ONLY QA', 'vehicle': {'driver': 'Driver QA', 'phone': '012-000 0000'}}, m_)
    tk_ = dl.driver_link_make(dn_['id'], m_, 'Driver QA', 7, True)['token']
    DV = 'n' * 43
    dl.driver_sign_in(tk_, 'Kobe', '+60 12-000 0000', DV)
    v1 = dl.driver_note(tk_, '  Road closed at EXAMPLE TOWN,\n\n\n\ntaking the long way  ', 'abc123def', '', DV)
    check('driver note: kept, tidied, shown to the driver', len(v1['notes']) == 1 and v1['notes'][0]['text'] == 'Road closed at EXAMPLE TOWN,\n\ntaking the long way')
    v2 = dl.driver_note(tk_, 'Road closed at EXAMPLE TOWN', 'abc123def', '', DV)
    check('driver note: sent again after no signal (same id) is kept once', len(v2['notes']) == 1)
    for bad_ in ('', '   ', 'x' * 1001):
        try:
            dl.driver_note(tk_, bad_, '', '', DV); check('driver note refused: %r' % bad_[:5], False)
        except ValueError:
            check('driver note refused: empty or too long (%d)' % len(bad_), True)
    off_ = dl.get(dn_['id'])
    check('the office has the note, with who and when; the driver does not see office notes',
          bool(off_) and off_['driverNotes'][0]['by'] and off_['driverNotes'][0]['at'] and 'OFFICE ONLY QA' not in json.dumps(v2))
    try:
        dl.driver_note_remove(tk_, 'ffffffffffff', DV); check('driver note: a note not from this link cannot be removed', False)
    except PermissionError:
        check('driver note: a note not from this link cannot be removed', True)
    v3 = dl.driver_note_remove(tk_, v2['notes'][0]['id'], DV)
    check('driver note: the driver can take a note back', v3['notes'] == [])
    srv_ = read('server.py')
    check('driver note routes on the link (no office sign-in), the office hears it', "rest=='/note'" in srv_ and "/note/([a-f0-9]{12})/delete" in srv_
          and "'note:' + n['id']" in read('backend/deliveries.py'))

print('V1C64 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
