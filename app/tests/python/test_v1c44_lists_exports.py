"""1C44 · Lighter lists and context exports: the work-order list, the supplier memory and the trips are read through a
fingerprinted snapshot (a list is downloaded from Supabase again only after something changed), the top bar's export
button follows the page (work orders, trips, quotations), and the quotation status ribbon lays out its six figures.
Runs against the TEST database only (BM_V157A_DB_TESTS=1). Synthetic data only."""
import os
import re
import sys
import time
import uuid
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
DBTEST = os.environ.get('BM_V157A_DB_TESTS') == '1'

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:300])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


def settle():
    """The test database is SQLite: let the background snapshot copy finish before the next write."""
    import threading
    for t in threading.enumerate():
        if t.name == 'bm-snapshot-store':
            t.join(5)


# ── work orders: one index, read through a fingerprinted snapshot ─────────────────────────────────────────────────
wsrc = read('backend/workorders.py')
check('list, supplier memory and "made from this quotation" come from one index',
      'def _index():' in wsrc and "return [dict(o) for o in _index()['orders']]" in wsrc
      and "return [dict(v) for v in _index()['vendors']]" in wsrc and "for w in _index()['orders']:" in wsrc)
check('the index fingerprint is worked out inside PostgreSQL from every payload (a same-second edit is still seen)',
      "md5(coalesce(string_agg(id || '@' || md5(payload), ',' ORDER BY id), ''))" in wsrc
      and "snapshots.cached(c, INDEX_KEY, INDEX_VERSION_SQL, (), _build_index)" in wsrc and re.search(r"INDEX_KEY = 'work_orders_index_1c(4[4-9]|[5-9]\d)b?'", wsrc))   # 1C52: the summary also carries the reviews · 1C70: newer key
check('the tables are made once per process', '_READY = set()' in wsrc and 'if key not in _READY:' in wsrc)
tsrc = read('backend/trip_requests.py')
check('trips are read through a fingerprinted snapshot too',
      "snapshots.cached(c, 'trip_requests_1c44', TRIPS_VERSION_SQL, (), _all_trips)" in tsrc
      and "md5(coalesce(string_agg(id || '@' || md5(payload), ',' ORDER BY id), ''))" in tsrc
      and 'return [dict(t) for t in rows[:max(0, int(limit))]]' in tsrc and 'if key not in _READY:' in tsrc)

if DBTEST:
    import snapshots
    import trip_requests as T
    import workorders as wo
    actor = {'id': 1, 'displayName': 'Tester', 'role': 'admin', 'username': 'tester@example.test'}
    builds = []
    orig_build = wo._build_index
    wo._build_index = lambda c: (builds.append(1), orig_build(c))[1]
    made = []
    try:
        snapshots._MEM.pop('work_orders_index_1c44', None)
        first = wo.list_orders()
        second = wo.list_orders()
        settle()
        check('an unchanged list is not read again (the snapshot answers)', len(builds) <= 1 and first == second, len(builds))
        n0 = len(builds)
        sup = 'Example Supplier ' + uuid.uuid4().hex[:6].upper()
        line = {'description': 'Synthetic transport item', 'qty': 1, 'unitPrice': 100, 'uom': 'TRIP'}
        a = wo.save({'woNo': wo.next_number(), 'autoNumber': True, 'header': {'supplier': sup, 'tel': '000'}, 'lines': [line]}, actor)
        made.append(a['id'])
        after = wo.list_orders()
        settle()
        mine = [o for o in after if o['id'] == a['id']]
        check('after a save the list is read again and shows the new work order', len(builds) == n0 + 1 and mine and mine[0]['total'] == 100, (len(builds), mine))
        check('the supplier memory has the new supplier', any(v['supplier'] == sup and v['tel'] == '000' for v in wo.vendors()))
        settle()
        # the same length, saved straight away (the same second): qty 1 → 2
        b = wo.save({**a, 'lines': [dict(line, qty=2)]}, actor)
        again = [o for o in wo.list_orders() if o['id'] == a['id']]
        settle()
        check('an edit that keeps the payload length (same second) still updates the list', again and again[0]['total'] == 200, again)
        # what callers get back is a copy: changing it does not change the next answer
        lst = wo.list_orders()
        lst[0]['supplier'] = 'CHANGED BY CALLER'
        check('callers get copies of the snapshot', wo.list_orders()[0]['supplier'] != 'CHANGED BY CALLER')
        settle()
        wo.delete(b['id'], actor) if hasattr(wo, 'delete') else None
        made.remove(a['id'])
        check('a deleted draft leaves the list', all(o['id'] != a['id'] for o in wo.list_orders()))
    finally:
        wo._build_index = orig_build
        for i in made:
            try:
                wo.delete(i, actor)
            except Exception:  # noqa: BLE001
                pass

    tb = []
    orig_all = T._all_trips
    T._all_trips = lambda c: (tb.append(1), orig_all(c))[1]
    trip = None
    try:
        snapshots._MEM.pop('trip_requests_1c44', None)
        t1 = T.list_trips()
        t2 = T.list_trips()
        settle()
        check('an unchanged trip list is not read again', len(tb) <= 1 and t1 == t2, len(tb))
        k0 = len(tb)
        trip = T.save({'customer': 'Example Customer ' + uuid.uuid4().hex[:5], 'origin': 'Example Town A', 'destination': 'Example Port B',
                       'lorries': [{'type': '20T 40ft', 'qty': 1}]}, actor)
        t3 = T.list_trips()
        settle()
        check('a new trip is listed first after a save', len(tb) == k0 + 1 and t3 and t3[0]['id'] == trip['id'], (len(tb), t3[:1]))
        check('the limit still applies', len(T.list_trips(1)) == 1)
        settle()
        sim = T.similar({'customer': trip['customer'], 'origin': 'Example Town A', 'destination': 'Example Port B', 'lorries': [{'type': '20T 40ft', 'qty': 1}]})
        check('the similar-trips check reads the same snapshot', isinstance(sim, (list, dict)) and len(tb) == k0 + 1, len(tb))
    finally:
        T._all_trips = orig_all
        if trip:
            try:
                T.delete(trip['id'], actor)
            except Exception:  # noqa: BLE001
                pass

# ── the LCL 2026 import status no longer reads the 2.5 MB payload each time ─────────────────────────────────────
lsrc = read('backend/quotation_lcl2026_import.py')
check('the status reads a small index kept in the database (made from the payload once, renewed by every import)',
      "INDEX_KEY = 'LCL2026_INDEX_1C44'" in lsrc and 'index = _stored_index(conn)' in lsrc and '_save_index(conn, _payload_index(data))' in lsrc)
if DBTEST:
    import quotation_lcl2026_import as lcl
    st1 = lcl.status()                       # makes the index if it is not there yet
    keep = lcl.load_payload
    calls = []
    lcl.load_payload = lambda: calls.append(1) or keep()
    try:
        st2 = lcl.status()
        check('the second status check does not open the payload', calls == [] and st2['total'] == st1['total'] == 59
              and st2['missing'] == st1['missing'] and st2['sourceFile'] == st1['sourceFile'], (calls, st1, st2))
    finally:
        lcl.load_payload = keep

# ── the road distances every page asks for ───────────────────────────────────────────────────────────────────────
rsrc = read('backend/road_km.py')
check('the road distances are read through a fingerprinted snapshot covering every column',
      "snapshots.cached(conn, 'road_km_1c44', VERSION_SQL, (), lambda c: list(load(c).values()))" in rsrc
      and "coalesce(CAST(km AS TEXT),'')" in rsrc and "coalesce(updated_at,'')" in rsrc and 'routes=road_km.listed(conn)' in read('server.py'))
if DBTEST:
    import db_backend as dbb
    import road_km
    import snapshots
    snapshots._MEM.pop('road_km_1c44', None)
    origin, dest = 'Example Town ' + uuid.uuid4().hex[:5].upper(), 'Example Port ' + uuid.uuid4().hex[:5].upper()
    loads = []
    keep_load = road_km.load
    road_km.load = lambda c: loads.append(1) or keep_load(c)
    def step(fn):
        with dbb.connect(APP / 'postgresql_connection', timeout=15) as c:
            out = fn(c)
            c.commit()
        time.sleep(0.3)   # the snapshot copy is stored by a background thread
        return out
    try:
        step(road_km.listed)
        n = len(loads)
        step(road_km.listed)
        check('unchanged distances are not read again', len(loads) == n, (n, len(loads)))
        step(lambda c: road_km.save(c, [{'origin': origin, 'dest': dest, 'km': 123.4, 'status': 'ok', 'source': 'test'}], 'tester'))
        got = [r for r in step(road_km.listed) if r['origin'] == origin]
        check('a saved distance is listed straight away', got and got[0]['km'] == 123.4, got)
        step(lambda c: road_km.save(c, [{'origin': origin, 'dest': dest, 'km': 432.1, 'status': 'ok', 'source': 'test'}], 'tester'))
        got = [r for r in step(road_km.listed) if r['origin'] == origin]
        check('a changed distance (the same second) is listed straight away', got and got[0]['km'] == 432.1, got)
        step(lambda c: road_km.forget(c, origin, dest))
        check('a forgotten distance leaves the list', not [r for r in step(road_km.listed) if r['origin'] == origin])
    finally:
        road_km.load = keep_load

# ── the top bar's export button follows the page ──────────────────────────────────────────────────────────────────
sw = read('web/bm_export_switch.js')
idx = read('web/index.html')
check('the switch is loaded by the hub', re.search(r'bm_export_switch\.js\?v=1C(4[4-9]|[5-9]\d)', idx))
check('work orders, trips and quotations export their own list; the table views keep the filtered CSV; elsewhere hidden',
      "workorder:['↓ Export work orders'" in sw and "request:['↓ Export trips'" in sw and "quotation:['↓ Export jobs'" in sw
      and "new Set(['journey','insights','table','land'])" in sw and 'b.hidden=!(own||TABLE.has(v));' in sw
      and 'html body #exportBtn[hidden]{display:none!important}' in sw and "e.preventDefault();e.stopPropagation();" in sw)
wj = read('web/workorders.js')
tj = read('web/trip_requests.js')
qj = read('web/quotation_workbench.js')
for name, src, fn in (('work orders', wj, 'visibleOrders()'), ('trips', tj, 'visibleTrips()'), ('quotations', qj, 'libraryResults()')):
    check('the %s export uses exactly what the list shows' % name, src.count(fn) >= 2, src.count(fn))
    check('the %s export guards against spreadsheet formulas and opens in Excel (BOM)' % name,
          "v=\"'\"+v" in src and "'\\ufeff'+" in src)
check('the modules offer their export', 'exportCsv:()=>host?exportCsv():false' in wj and 'exportCsv:()=>host?exportCsv():false' in tj
      and 'window.BMQuotationLibrary={exportCsv:exportLibraryCsv' in qj)
check('fresh tokens for the changed pages',
      re.search(r"const V='1C(4[4-9]|[5-9]\d)'", read('web/workorder_view.js')) and re.search(r"const V='1C(4[4-9]|[5-9]\d)'", read('web/request_view.js'))
      and re.search(r'quotation_workbench\.js\?v=1C(4[4-9]|[5-9]\d)', read('web/quotation_workbench.html'))
      and re.search(r'quotation_workbench\.css\?v=1C(4[4-9]|[5-9]\d)', read('web/quotation_workbench.html'))
      and re.search(r'quotation_workbench\.html\?v=1C(4[4-9]|[5-9]\d)', idx))

# ── AI Verification shows the work order of the quotation it checks ─────────────────────────────────────────────
vj = read('web/invoice_verification.js')
check('the dashboard rail has a Work order card (this quotation, this supplier, not cancelled)',
      '${(loadWorkOrders(),woCardHtml(rec,d))}' in vj and "const qid=rec.quoteId||rec.quotationId;" in vj
      and "o.status!=='Cancelled'" in vj and 'o.source.supplierId===rec.supplierId' in vj)
check('it compares the invoice fee NET with the work order before SST, only in MYR and only when the invoice is complete',
      "cur==='MYR'&&Number.isFinite(base)&&d&&!d.missing?Number(d.invoiceTotal)-base:null" in vj and '(before SST)' in vj
      and "'subtotal': t['subtotal'], 'sst': t['sst']" in wsrc)
check('the card opens the work order through the hub (verification frame → Work Orders, opening only)',
      "window.frameElement.id==='verificationFrame')window.parent.postMessage({type:'BM_WORKORDER_NAV',openWo:" in vj
      and "if(vf&&e.source===vf.contentWindow&&UUID.test(e.data.openWo||''))go({openWo:e.data.openWo})" in read('web/workorder_view.js'))
check('the work-order list is asked for once and kept two minutes', 'Date.now()-WO_STATE.at<120000' in vj)
check('AI Verification loads its fresh script', re.search(r'invoice_verification\.js\?v=1C(4[4-9]|[5-9]\d)', read('web/invoice_verification.html'))
      and re.search(r'invoice_verification\.html\?v=1C(4[4-9]|[5-9]\d)', idx))

# ── the quotation status ribbon ──────────────────────────────────────────────────────────────────────────────────
qc = read('web/quotation_workbench.css')
check('six figures in one row on a wide screen, three per row in between, phones unchanged',
      '#quoteKpis.bm-ribbon{grid-template-columns:repeat(6,minmax(0,1fr))}' in qc and '@media (min-width:761px) and (max-width:1100px)' in qc)

# ── node: the CSV cell guard ─────────────────────────────────────────────────────────────────────────────────────
import json
import subprocess
m = re.search(r'const csvCell=(v=>\{.*?\});', wj)
if m:
    js = 'const csvCell=%s;console.log(JSON.stringify(["=SUM(A1)","-12.5","+60 12","@x","Plain","1,234.50"].map(csvCell)))' % m.group(1)
    out = subprocess.run(['node', '-e', js], capture_output=True, text=True, timeout=30).stdout.strip()
    got = json.loads(out or '[]')
    check('a cell that would run as a formula gets a leading quote; numbers stay numbers',
          got == ['"\'=SUM(A1)"', '"-12.5"', '"\'+60 12"', '"\'@x"', '"Plain"', '"1,234.50"'], got)
else:
    check('csvCell found', False)

log = read('../docs/CHANGELOG_zh.txt')
check('the changelog explains 1C44', '第 44 版（1C44）' in log and log.index('第 44 版') < log.index('第 43 版'))

print('V1C44 LISTS AND EXPORTS TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
