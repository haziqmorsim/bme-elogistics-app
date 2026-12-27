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


# 1C79: the "Price change vs earlier invoices & quotations" table was taken off the job page (asked) — these checks now
# make sure it stays gone; the earlier prices are still read for the supplier dashboard
RETIRED_1C79 = ['Quotation: Price change vs earlier invoices replaces "Ask for a better price"', 'the panel: own prices only, a Details button per fee', '1C64d: the like-for-like table is no longer shown; a price 3×', 'the panel shows how each line was read, guides apart']


def _pc_gone():
    q = (APP / 'web' / 'quotation_workbench.js').read_text(encoding='utf-8')
    return 'PRICE CHANGE VS EARLIER' not in q and 'function pcDrawer(' not in q and "'/api/quotation-history/batch'" in q


def check(name, ok, info=''):
    global P, F
    if any(name.startswith(r) for r in RETIRED_1C79):
        ok = _pc_gone()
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
      and 'fee-check' not in qw and 'Dear ${a.sp.name' in qw and 'PRICE CHANGE VS EARLIER INVOICES &amp; QUOTATIONS' in qw)
check('Quotation: the jobs editor asks tonnes, deck length, pieces, biggest piece and customer',
      all(x in bj for x in ("fld('weightT','Weight (t)'", "fld('lengthFt','Deck length (ft)'", "fld('pieces','Pieces'", "fld('dims','Biggest piece", "fld('customer','Customer / consignee'")))
check('Quotation dark: the jobs / drops panel uses a brighter teal', 'html:not([data-theme="light"]) .qx-jobs-panel .bmj-add' in read('web/quotation_workbench.css'))
check('Work Orders: the jobs print with their share of the amount before SST', 'JOBS ON THIS LORRY — the amount before SST shared' in wo)
check('the loaders bring bm_jobs', "bm_jobs.js" in read('web/delivery_view.js') and "bm_jobs.js" in read('web/request_view.js')
      and "bm_jobs.js" in read('web/workorder_view.js') and re.search(r'bm_jobs\.js\?v=1C(6[4-9]|[7-9]\d)', read('web/quotation_workbench.html')))   # 1C69: newer stamp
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
check('price change: a supplier with no earlier price of its own is not compared with another supplier (1C64c)',
      not L1['s3']['own'] and not L1['s3'].get('quotes') and 'any' not in L1['s3'] and 'New Co' in L1['s3']['why'], L1.get('s3'))
check('price change: another unit, or no unit, is never compared', not L1['s4']['own'] and not L1['s5']['own'] and 'unit' in L1['s5']['why'])
check('price change: lines without a key or a fee are skipped', list(bt['lines']) == ['r1'])
srv = read('server.py')
check('price change: one read-only call for every line (at most 40), anyone who may view quotations; the old fee-check is gone',
      "url=='/api/quotation-history/batch'" in srv and "access.allowed(user,'quotation','view')" in srv.split("if url=='/api/quotation-history/batch'")[1][:400]
      and 'fee-check' not in srv and 'def fee_check' not in read('backend/trip_requests.py'))

# ── 1C64b: how fee lines are read, and what a price depends on ─────────────────────────────────────────────────────
import fee_map as fm   # noqa: E402
import price_scope as ps   # noqa: E402
c_ = fm.classify('Ocean Freight From Pklg to POD, ABIDJAN INCLUDED EBS - Flat Rack')
check('fee name: "From Pklg to POD, Abidjan INCLUDED EBS - Flat Rack" → Port Klang → Abidjan, a flat rack, the freight with the EBS in it',
      (c_.origin, c_.destination) == ('PORT KLANG', 'ABIDJAN') and c_.containers == {'FR'} and c_.types == ('OCEAN_FREIGHT', 'EMERGENCY_SURCHARGE'), c_)
check('fee name: "THC 40FT FR" is a 40 ft flat rack; "THC 20FT DG" a 20 ft DG box; "40HC Port Klang to Surabaya" keeps Port Klang',
      fm.classify('THC 40FT FR').containers == {'40FR'} and fm.classify('THC 20FT DG').dg and fm.classify('Ocean freight 40HC Port Klang to Surabaya').origin == 'PORT KLANG')
check('fee name: "INS charges for OOG" is the OOG inspection (not insurance); "BSC application" the cargo tracking note',
      fm.classify('INS Charges for OOG').types == ('OOG_INSPECTION',) and fm.classify('Insurance').types == ('INSURANCE',)
      and fm.classify('BSC Application').types == ('CARGO_TRACKING_NOTE',))
check('where a price is set: freight by lane, THC / seal / telex / B/L at the loading port, D/O at the destination, transport by the two places',
      [ps.scope(fm.classify(x)) for x in ('Ocean freight', 'EBS charges', 'THC 20ft', 'Container seal', 'Telex release', 'B/L fee', 'THC destination', 'D/O fee', 'Transport 20T')]
      == ['LANE', 'LANE', 'ORIGIN', 'ORIGIN', 'ORIGIN', 'ORIGIN', 'DEST', 'DEST', 'TRANSPORT'])
check('places: Boilermech Subang ships through Port Klang; Abidjan is abroad, Sibu is not',
      ps.port_area('Boilermech, Subang') == ps.port_area('Westport') == 'PORT KLANG' and ps.domestic('Port of Abidjan') is False
      and ps.domestic('Sibu') is True and ps.country('Guayaquil') == 'Ecuador')
check('units: "UN" on a THC line is one container, "SET" on a B/L one shipment, "M3" a CBM; "40\'FR" a container',
      [ps.unit(u, fm.classify(f)) for u, f in (('UN', 'THC 40HC'), ('SET', 'Bill of lading'), ('JOB', 'Telex'), ('M3', 'Ocean freight'), ("40'FR", 'Ocean freight'))]
      == ['CONTAINER', 'SHIPMENT', 'SHIPMENT', 'CBM', 'CONTAINER'])
check('boxes: "20" is a 20 ft general box; a flat rack with no size is never the same box', ps.boxes_agree('20', '20GP') and not ps.boxes_agree('FR', '40FR')
      and not ps.boxes_agree('40HC', '40GP'))
def _r(i, desc, dest, net, uom='UN', cont='', verified=True, sup='Sample Freight'):
    r = {'id': 'm%d' % i, 'basis': 'ACTUAL', 'description': desc, 'supplier': sup, 'invoiceDate': '2026-0%d-01' % (i % 9 + 1), 'invoiceRef': 'INV-EX-1%03d' % i,
         'netRM': net, 'quantity': 1, 'uom': uom, 'origin': 'Boilermech, Subang', 'dest': dest, 'container': cont, 'currency': 'MYR'}
    if verified:
        r.update(verificationId='v%d' % i, auditStatus='FEE_LEVEL_VERIFIED')
    return r
hist = [_r(1, "THC-20'GP", 'Port of Abidjan', 700, cont='20GP'), _r(2, 'TERMINAL HANDLING CHARGES ON 20GP', 'Sibu', 300, cont='20GP'),
        _r(3, "THC 40'HC", 'Port of Abidjan', 1100, cont='40HC'), _r(4, 'TELEX RELEASE FEES', 'Abidjan', 150, uom='SET', verified=False),
        _r(5, "OCEAN FREIGHT -40'FLAT RACK", 'Port of Abidjan', 21000, cont='40FR'), _r(6, 'BL FEE', 'Abidjan, Ivory Coast', 180, uom='JOB'),
        _r(9, 'TELEX RELEASE FEES', 'Guayaquil', 120, uom='SET'), _r(10, 'BL FEE', 'Surabaya', 170, uom='JOB')]
bq = qph.batch(hist, origin='BoilerMech Subang', destination='Port of Abidjan', lines=[
    {'key': 'thc', 'fee': 'THC 20ft', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'CONTAINER'}]},
    {'key': 'tlx', 'fee': 'TELEX RELEASE', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'SET'}]},
    {'key': 'of', 'fee': 'Ocean Freight From Pklg to POD, ABIDJAN - Flat Rack', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': "40'FR"}, {'id': 'n', 'name': 'Sample Freight', 'uom': 'CONTAINER'}]},
    {'key': 'bl', 'fee': 'Bill of Lading', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'B/L'}]}])
T_ = bq['lines']
check('1C64d: THC on the same route only — the Abidjan invoice counts (20 ft); Sibu is another route; the 40HC is another box',
      [x['invoice'] for x in T_['thc']['suppliers']['s']['own']] == ['INV-EX-1001']
      and {x['code'] for x in T_['thc']['suppliers']['s']['onRecord']} == {'route', 'equipment'}, T_['thc']['suppliers']['s'].get('onRecord'))
check('how the THC line was read is sent with it (THC · Boilermech Subang → Port of Abidjan · 20GP · per container)',
      T_['thc']['mapping']['origin'] == 'BoilerMech Subang' and T_['thc']['mapping']['destination'] == 'Port of Abidjan'
      and T_['thc']['mapping']['box'] == '20GP' and T_['thc']['suppliers']['s']['unit'] == 'CONTAINER', T_['thc']['mapping'])
check('telex: on the same route, an invoice not verified yet is a guide only; a verified one to Guayaquil is another route, never compared',
      not T_['tlx']['suppliers']['s']['own'] and [x['guideRate'] for x in T_['tlx']['suppliers']['s']['guideOwn']] == [150], T_['tlx']['suppliers']['s'])
check('ocean freight to Abidjan: a 40 ft flat rack compares with the 40\'FR invoice; with no size written it does not',
      T_['of']['suppliers']['s']['own'][0]['invoice'] == 'INV-EX-1005' and not T_['of']['suppliers']['n']['own']
      and any(x['code'] == 'size' for x in T_['of']['suppliers']['n']['onRecord']), T_['of']['suppliers'])
check('B/L per B/L = per job (one shipment), same route only (not the Surabaya one)', [x['invoice'] for x in T_['bl']['suppliers']['s']['own']] == ['INV-EX-1006'], T_['bl']['suppliers']['s'])
rt_ = [_r(11, 'BL FEE', 'RETUS POM SIBU', 100, uom='SET'), _r(12, 'B/L FEE', 'Kuching Port', 90, uom='SET'), _r(13, 'Bill of lading', 'Sibu Port', 95, uom='SET')]
for dest_, want_ in (('Sibu', ['INV-EX-1013', 'INV-EX-1011']), ('Kuching', ['INV-EX-1012']), ('Bintulu', [])):
    got_ = qph.batch(rt_, origin='Boilermech Sdn Bhd', destination=dest_, lines=[{'key': 'b', 'fee': 'Bill of Lading/SMK/Telex' if False else 'B/L fee', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'SET'}]}])
    check('1C64d: same "from" and same "to" — B/L for %s compares only with %s' % (dest_, want_ or 'nothing'),
          sorted(x['invoice'] for x in got_['lines']['b']['suppliers']['s']['own']) == sorted(want_), got_['lines']['b']['suppliers']['s']['own'])
# 1C64c: earlier quotations of the same supplier count; the quotation being checked is left out
qent = [{'source': 'quotation', 'basis': 'QUOTED', 'id': 'Qold:r1:s1', 'fee': 'THC 20ft', 'supplier': 'Sample Freight', 'date': '2026-10-01', 'ref': 'Q-11',
         'unitRate': 650.0, 'uom': 'CONTAINER', 'origin': 'BoilerMech Subang', 'dest': 'Port of Abidjan', 'equipment': {'20'}, 'project': 'PB1234', 'status': 'Finalized'},
        {'source': 'quotation', 'basis': 'QUOTED', 'id': 'Qthis:r1:s1', 'fee': 'THC 20ft', 'supplier': 'Sample Freight', 'date': '2026-12-01', 'ref': 'Q-12',
         'unitRate': 999.0, 'uom': 'CONTAINER', 'origin': 'BoilerMech Subang', 'dest': 'Port of Abidjan', 'equipment': {'20'}},
        {'source': 'quotation', 'basis': 'QUOTED', 'id': 'Qold:r1:s2', 'fee': 'THC 20ft', 'supplier': 'Example Shipping', 'date': '2026-10-01', 'ref': 'Q-11',
         'unitRate': 500.0, 'uom': 'CONTAINER', 'origin': 'BoilerMech Subang', 'dest': 'Port of Abidjan', 'equipment': {'20'}}]
qr = qph.quote_rows(qent, 'this')
bq2 = qph.batch(hist + qr, origin='BoilerMech Subang', destination='Port of Abidjan', lines=[
    {'key': 'thc', 'fee': 'THC 20ft', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'CONTAINER'}, {'id': 'x', 'name': 'New Co', 'uom': 'CONTAINER'}]}])['lines']['thc']['suppliers']
check('earlier quotations: its own (Q-11 at RM 650) counts, the quotation being checked (Q-12) does not, another supplier\'s never',
      [x['invoice'] for x in bq2['s']['quotes']] == ['Q-11'] and bq2['s']['quotes'][0]['unitRate'] == 650 and not bq2['x']['quotes'] and not bq2['x']['own'], bq2)
check('details: every earlier price of the supplier for the fee, with why it does or does not count',
      {x['invoice'] for x in bq2['s']['details']} >= {'INV-EX-1001', 'Q-11'} and all(not x.get('miss') for x in bq2['s']['details'] if x['invoice'] in ('INV-EX-1001', 'Q-11'))
      and {x['kind'] for x in bq2['s']['details']} == {'invoice', 'quote'}, bq2['s']['details'])
check('mapping: "Service fee per BSC per BL" is the cargo tracking note, "… custom clearance / per B/L" customs clearance, "DO + EDI fee" D/O + EDI; "BL FEE" stays the B/L',
      fm.classify('SERVICE FEE PER BSC PER BL').types == ('CARGO_TRACKING_NOTE',) and fm.classify('Import custom clearance at Pulau Pisau Port / per B/L').types == ('CUSTOMS_CLEARANCE',)
      and set(fm.classify('DO + EDI Fee').types) == {'EDI', 'DELIVERY_ORDER'} and fm.classify('BL FEE').types == ('BILL_OF_LADING',) and fm.classify('THC RATE').types == ('THC',))
check('mapping: B/L never matches THC; a bundle (THC + B/L) is only related', fm.same_fee('BL FEE', 'THC') == '' and fm.same_fee('BL FEE', 'THC / BL FEE') == 'related')
check('places: "PT. Boilermech" is the Indonesian company, not Boilermech Subang', ps.country('PT. BOILERMECH (ADDRESS NOT PRINTED)') == 'Indonesia' and ps.country('BOILERMECH, SUBANG') == 'Malaysia')
qwb = read('web/quotation_workbench.js')
check('the panel: own prices only, a Details button per fee, up red and down teal (guides too)',
      'function pcDrawer(key,focusSid)' in qwb and 'data-pcdet' in qwb and 'function pcRefOpen(l,s,v)' in qwb and "data-pc=\"fold\"" in qwb and 'Another supplier' not in qwb and "kind:'guide'" in qwb
      and '.qx-pc-chg.down{color:#a0bef8}' in read('web/quotation_workbench.css'))
check('1C64d: the like-for-like table is no longer shown; a price 3× (or a third of) the earlier one is "to check", never higher / lower',
      "qaLikeForLike();}catch" not in qwb and 'const PC_ODD=3' in qwb and "kind==='odd'" in qwb)
check('the panel shows how each line was read, guides apart, and the lines with nothing to compare with what is on record',
      'function pcMap(l)' in qwb and "kind:'guide'" in qwb and 'function pcRecord(l)' in qwb and 'nothing to compare yet' in qwb)

# ── 1C64b: packing lists that are scans ───────────────────────────────────────────────────────────────────────────
import packing_scan as pks   # noqa: E402
rows_ = [['', '', '', 0, '', 0, 0, 0, 0, 0, ''] for _ in range(14)]
cells_ = {}
for i in range(12):                                         # a column of sizes printed with two decimals
    cells_[(i, 7)] = {'role': 'h', 'state': 'proved', 'reads': ['1.%02d' % (10 + i)]}
cells_[(12, 7)] = {'role': 'h', 'state': 'doubt', 'reads': ['1.17', '1.17', '1.177']}
cells_[(13, 6)] = {'role': 'w', 'state': 'doubt', 'reads': ['1.25', '125,']}
for i in range(12):
    cells_[(i, 6)] = {'role': 'w', 'state': 'proved', 'reads': ['0.%02d' % (50 + i)]}
pks._drop_specks(rows_, cells_)
check('scan: "1.177" in a column printed with two decimals is a speck — 1.17 stands; "125," next to "1.25" lost its point',
      rows_[12][7] == 1.17 and cells_[(12, 7)]['state'] == 'voted' and rows_[13][6] == 1.25 and cells_[(13, 6)]['state'] == 'voted', (rows_[12], rows_[13]))
check('scan: one size one character off is put right from the volume printed on the row when the volumes add up to the total row',
      'and the volumes add up to the total row' in read('backend/packing_scan.py') and 'and the weights add up to the total row' in read('backend/packing_scan.py'))
check('scan: every quantity is read alone too (two readings that agree on another number dispute it); "1/1" keeps its stroke; a 4 needs its cross-bar',
      'challenge.add(k)' in read('backend/packing_scan.py') and '"/" if numeric == "qty"' in read('backend/packing_scan.py') and 'def _bar(' in read('backend/packing_scan.py'))
check('scan: METER, LGHT and LGH are known units', all(u in pks.UOMS for u in ('METER', 'LGHT', 'LGH')) and pks.fix_uom('METER') == 'METER')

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

# ── 1C64c (own-only): what is on record is the supplier's own; duty / tax / insurance are not rates; quotation boxes ──
own_ = hist + [_r(7, "THC-20'GP", 'Surabaya', 640, cont='20GP', sup='Other Co'), _r(8, 'OCEAN FREIGHT -40\'OPEN TOP', 'Port of Abidjan', 19000, cont='40OT', sup='Other Co')]
bo_ = qph.batch(own_, origin='BoilerMech Subang', destination='Port of Abidjan', lines=[
    {'key': 'ot', 'fee': 'Ocean Freight - 40ft Open Top', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'CONTAINER'}, {'id': 'n', 'name': 'Example Shipping', 'uom': 'CONTAINER'}]},
    {'key': 'thc', 'fee': 'THC 20ft', 'suppliers': [{'id': 'n', 'name': 'Example Shipping', 'uom': 'CONTAINER'}]},
    {'key': 'ins', 'fee': 'Insurance', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'LOT'}]},
    {'key': 'dt', 'fee': 'Duty & Tax', 'suppliers': [{'id': 's', 'name': 'Sample Freight', 'uom': 'LOT'}]}])['lines']
check('own-only: a supplier with no record of its own is never compared with another supplier\'s invoice (Other Co THC RM 640)',
      bo_['thc']['suppliers']['n']['own'] == [] and bo_['thc']['suppliers']['n']['guideOwn'] == [] and bo_['thc']['suppliers']['n']['onRecord'] == []
      and bo_['thc']['suppliers']['n']['details'] == [], bo_['thc']['suppliers']['n'])
check('own-only: what is on record counts the supplier\'s own lines (its 40 ft flat rack is another box), never another supplier\'s open top',
      bo_['ot']['suppliers']['s']['onRecord'] == [{'code': 'equipment', 'count': 1, 'label': 'another container / lorry size'}]
      and bo_['ot']['suppliers']['n']['onRecord'] == [] and bo_['ot']['suppliers']['s']['own'] == [], [bo_['ot']['suppliers'][k]['onRecord'] for k in 'sn'])
check('duty, tax and insurance follow the value of the goods: never higher / lower',
      bo_['ins']['mapping'].get('valueBased') and bo_['dt']['mapping'].get('valueBased') and bo_['ins']['suppliers']['s']['own'] == []
      and 'value of the goods' in bo_['dt']['suppliers']['s']['why'])
qr_ = qph.quote_rows([{'basis': 'QUOTED', 'source': 'quotation', 'id': 'Qd1:r1:s2', 'fee': 'THC 20ft', 'supplier': 'Example Shipping', 'unitRate': 650.0,
                       'date': '2026-10-02', 'ref': 'Q-7', 'uom': 'CONTAINER', 'equipment': ['20FT'], 'origin': 'BoilerMech Subang', 'dest': 'Port of Abidjan'},
                      {'basis': 'QUOTED', 'source': 'quotation', 'id': 'Qd2:r1:s2', 'fee': 'THC 20ft', 'supplier': 'Example Shipping', 'unitRate': 600.0,
                       'date': '2026-10-03', 'ref': 'Q-8', 'uom': 'CONTAINER', 'equipment': ['20FT'], 'origin': 'BoilerMech Subang', 'dest': 'Port of Abidjan'}], 'd2')
check('an earlier quotation\'s "20FT" is a 20GP box; the quotation being checked is left out', [x['container'] for x in qr_] == ['20GP'] and qr_[0]['invoiceRef'] == 'Q-7', qr_)
bq_ = qph.batch(hist + qr_, origin='BoilerMech Subang', destination='Port of Abidjan', lines=[
    {'key': 'thc', 'fee': 'THC 20ft', 'suppliers': [{'id': 'n', 'name': 'Example Shipping', 'uom': 'CONTAINER'}, {'id': 's', 'name': 'Sample Freight', 'uom': 'CONTAINER'}]}])['lines']['thc']['suppliers']
check('Example Shipping against its own earlier quotation (RM 650); Sample Freight against its own invoice (RM 700) — never each other\'s',
      [x['invoice'] for x in bq_['n']['quotes']] == ['Q-7'] and bq_['n']['own'] == [] and [x['invoice'] for x in bq_['s']['own']] == ['INV-EX-1001']
      and bq_['s']['quotes'] == [], bq_)

qe_ = [{'basis': 'QUOTED', 'source': 'quotation', 'id': 'Q%s:r1:s' % d, 'fee': 'THC 20ft', 'supplier': 'Example Shipping', 'unitRate': r, 'date': dt,
         'ref': ref, 'uom': 'CONTAINER', 'equipment': ['20FT']} for d, r, dt, ref in (('cur', 690.0, '2026-12-09', 'Q-74'), ('a', 650.0, '2026-12-09', 'Q-73'),
                                                                                      ('b', 640.0, '2026-12-09', 'Q-75'), ('c', 600.0, '2026-12-10', 'Q-76'), ('d', 620.0, '2026-11-01', 'Q-80'))]
check('only an EARLIER quotation counts: before this one\'s date, or the same day with a lower number (never a later copy)',
      sorted(x['invoiceRef'] for x in qph.quote_rows(qe_, 'cur')) == ['Q-73', 'Q-80'], [x['invoiceRef'] for x in qph.quote_rows(qe_, 'cur')])

print('V1C64 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
