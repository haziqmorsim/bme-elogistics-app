"""1C59: Deliveries (the lorry that came, its times and photos), the 3D load planner, the "high fence" vehicle kind,
the delivery proof in AI Verification, and the approval e-mails of Quotation and AI Verification.
Synthetic data only (placeholder numbers such as PB1234 and DO-EX-0001, made-up plates and pictures).
"""
import io
import json
import os
import re
import sys
import uuid
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
DBTEST = os.environ.get('BM_V157A_DB_TESTS') == '1'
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


src, srv, view, page, nav = read('backend/deliveries.py'), read('server.py'), read('web/delivery_view.js'), read('web/deliveries.js'), read('web/left_nav.js')
studio, l3d, iv = read('web/lorry_studio.js'), read('web/lorry_3d.js'), read('web/invoice_verification.js')

# ── the page and its routes ──────────────────────────────────────────────────────────────────────────────────────
check('Deliveries in the navigation, with a right of its own (1C95)', "'delivery'" in nav and "delivery:'delivery'" in nav and "delivery:'Deliveries'" in nav)
check('the loader is on the main page and lazy-loads the page', re.search(r'delivery_view\.js\?v=1C(59|[6-9]\d)', read('web/index.html')) and ("deliveries.js?v='+V" in view or "'deliveries.js'+Q('deliveries.js')" in view))   # 1C87: or by its content
check('the other workspace pages hide the delivery page', all("'deliveryView'" in read('web/' + f) for f in ('request_view.js', 'workorder_view.js', 'packing_view.js')))
check('routes: list, one, find, photo, packing lists', all(x in srv for x in ("'/api/deliveries/find'", "/api/deliveries/packing-lists", "/photo/([a-f0-9]{12})", "deliveries.add_photo(")))
check('AI Verification may read a delivery only to find the proof', "return ('delivery','verification') if read and (url=='/api/deliveries/find' or '/photo/' in url) else ('delivery',)" in read('backend/access_control.py'))
check('photos are made small in the phone and wait there without signal', "toBlob(ok,'image/jpeg',.72)" in page and "indexedDB.open('bm-deliveries'" in page and "addEventListener('online'" in page)
_add = src[src.index('def add_photo'):src.index('def _local')]
check('photos are kept like the other evidence (R2 when set up), never in the record itself', 'cloud_store.save_blob' in src and '_store(c, blob)' in _add and 'base64' not in _add)
check('no identity-card number is asked for', not re.search(r'\b(ic|nric|identity)\b.*input', page, re.I) and 'No identity-card numbers' in page)
check('location only when Now is pressed (1C63, asked for): one place asks for it (1C63b: tried again the ordinary way)', len(re.findall(r'getCurrentPosition', page)) == 2 and 'function whereNow()' in page and 'getCurrentPosition' not in studio and 'const where=await whereNow()' in page)
check('the delivery proof can be attached in AI Verification from the log', 'data-proof-find' in iv and "/api/deliveries/find?text=" in iv and "docType:step==='pod'?'POD':'TRIP_RECORD'" in iv)
check('the 3D planner loads with the app\'s own renderer, no outside library', "'bm3d.js'" in page and re.search(r'lorry_3d\.js\?v=1C\d+', page) and 'cdn' not in (l3d + studio).lower())
check('the larger map opens on the main page when the card is inside a frame', "window.top!==window" in read('web/bm_places.js') and 'window.BMPlaces={big,' in read('web/bm_places.js'))
check('photos carry a printed time, delivery and step', "async function shrink(file,stamp)" in page and "toLocaleString('en-GB'" in page)
check('Work Order and Request open their delivery', 'data-wo-delivery' in read('web/workorders.js') and ('data-trip-delivery' in read('web/trip_requests.js') or 'data-opendl' in read('web/trip_requests.js')) and '[data-wo-delivery],[data-trip-delivery]' in view)
check('the larger map fetches the drawn route again when only the figures were kept', 'drawable(r)' in read('web/bm_places.js') and 'route(a,b).then(full' in read('web/bm_places.js'))
check('more vehicle types: curtain sider, refrigerated truck, tipper, van, extendable trailer', all(t in src for t in ("'Curtain sider'", "'Refrigerated truck'", "'Tipper'", "'Van'", "'Extendable trailer'")))
check('Deliveries sits under Work Orders in the menu (its own place, its own colour)', 'viewtab[data-view="delivery"]{order:19!important}' in read('web/left_nav.css') and 'data-view="delivery"]{--nav:' in read('web/bm_nav_1c50.css') and 'viewtab[data-view="delivery"]::after{content:"Deliveries"}' in read('web/bm_mobile.css'))
check('one delivery: progress, then tabs (Photos · Trip & vehicle · Times · Load · Notes)', 'function stepper(d)' in page and "['photos','Photos'" in page and "['details','Trip & vehicle'" in page and "['times','Times'" in page and "['load','Load'" in page and "['notes','Notes'" in page)
check('every on-screen word of the new pages is English', not re.search(r'[一-鿿]', page + studio + l3d + view))

# ── high fence lorry (Python and the browser read it the same way) ───────────────────────────────────────────────
import trip_requests as tr   # noqa: E402
hf = tr.lorry('High fence lorry 10T 24ft')
check('"high fence" is its own kind', hf['kind'] == 'highfence' and hf['tonnes'] == 10 and hf['feet'] == 24, hf)
check('Malay: "lorry pagar tinggi 10 tan"', tr.lorry('lorry pagar tinggi 10 tan 24ft')['kind'] == 'highfence' and tr.lorry('lorry pagar tinggi 10 tan')['tonnes'] == 10)
check('an open lorry does not serve a high fence request', tr.lorry_fits(hf, tr.lorry('open lorry 10T 24ft'))[0] == 0)
check('a high fence lorry serves a high fence request', tr.lorry_fits(hf, tr.lorry('high fence lorry 10T 24ft'))[0] >= 90)
check('a high fence lorry can do an open lorry job', tr.lorry_fits(tr.lorry('lorry 10T 24ft'), hf)[0] >= 90)
check('the browser copy knows it too', "['highfence'," in read('web/bm_lorry.js') and "if(a==='highfence')return null" in read('web/bm_lorry.js'))

# ── the record: waiting, the vehicle check, the checklist ────────────────────────────────────────────────────────
import deliveries as dl   # noqa: E402
check('a plain lorry order is served by a curtain sider or a box van; high fence still needs high fence', tr.lorry_fits(tr.lorry('10T 24ft lorry'), tr.lorry('curtain sider 10T 24ft'))[0] >= 90 and tr.lorry_fits(tr.lorry('10T 24ft lorry'), tr.lorry('box van 10T 24ft'))[0] >= 90 and tr.lorry_fits(hf, tr.lorry('curtain sider 10T 24ft'))[0] == 0 and "(b==='curtain'||b==='boxvan'))return 5" in read('web/bm_lorry.js'))
check('the route of a delivery: places, km and driving time kept (no drawn line)', dl._route({'km': 742.6, 'lorryMin': 690, 'line': [[1, 2]], 'legs': [{'mode': 'road', 'km': 1, 'line': [[1, 2]]}]}) == {'km': 742.6, 'lorryMin': 690.0, 'estimated': False, 'noRoad': False, 'source': '', 'legs': [{'mode': 'road', 'km': 1.0}]} and dl._geo({'name': 'Example Town', 'lat': 3.1, 'lon': 101.5})['lat'] == 3.1 and dl._geo({'lat': 'x'}) is None)
check('the menu: Procurement › Quotation, AI Verification, Request · Shipping › Work Orders, Packing List, Deliveries', ("navTree={quote:['quotation','verification','request'],wo:['workorder','packing','delivery','lorry']}" in nav or "navTree={quote:['quotation','verification','lorry','request'],wo:['workorder','packing','delivery']}" in nav) and "subNames={quote:'Procurement',wo:'Shipping'}" in nav and '.bm-nav-sub-head' in read('web/bm_nav_1c50.css') and 'treeOn()' in nav)
check('typed packages can be changed, copied and removed one by one', all(x in studio for x in ("act==='edit'", "act==='dup'", "act==='del'", "act==='cancel-edit'")))
d = {'times': {'arrived': '2026-01-05T08:00', 'departed': '2026-01-05T12:30', 'siteArrived': '2026-01-05T15:00', 'delivered': '2026-01-05T16:00'}, 'freeHours': 3}
w = dl.waiting(d)
check('hours at the factory and the site, and what is over the free hours', w['factoryHours'] == 4.5 and w['factoryOver'] == 1.5 and w['siteOver'] == 0 and w['chargeableHours'] == 1.5, w)
check('a time before the arrival is not counted', dl.waiting({'times': {'arrived': '2026-01-05T10:00', 'departed': '2026-01-05T09:00'}})['factoryHours'] is None)
check('ordered high fence, open lorry came', 'Ordered' in dl.vehicle_check({'ordered': 'High fence lorry 10T 24ft', 'vehicle': {'type': 'Open lorry', 'feet': 24, 'tonnes': 10}}))
check('the same vehicle passes', dl.vehicle_check({'ordered': 'High fence lorry 10T 24ft', 'vehicle': {'type': 'High fence lorry', 'feet': 24, 'tonnes': 10}}) == '')
check('a smaller lorry is flagged', dl.vehicle_check({'ordered': '10T 24ft lorry', 'vehicle': {'type': 'Open lorry', 'feet': 24, 'tonnes': 5}}) != '')
check('nothing to compare, nothing flagged', dl.vehicle_check({'ordered': '', 'vehicle': {'type': 'Open lorry'}}) == '')
ck = dl.checklist({'photos': [{'step': 'arrival'}, {'step': 'pod'}]})
check('checklist counts the required photos', ck['done'] == 2 and ck['total'] == 8 and 'Package marks / labels' in ck['missing'], ck)
check('status follows the times', dl._status_from({'times': {'arrived': 'x', 'loaded': 'y'}}) == 'Loaded' and dl._status_from({'times': {}}) == 'Planned')
for bad in ({'vehicle': {'phone': 'call me'}}, {'times': {'arrived': 'yesterday'}}, {'status': 'Lost'}, {'vehicle': {'tonnes': 'ten'}}):
    try:
        dl._normalise(bad)
        check('rejects ' + json.dumps(bad), False)
    except ValueError:
        check('rejects ' + json.dumps(bad), True)
ld = dl._load({'listId': 'L1', 'doNo': 'DO-EX-0001', 'packages': [{'id': 'Crate', 'L': 1.2, 'W': 1, 'H': 1, 'kgEach': 500, 'n': 3}, {'id': 'no size'}],
               'vehicle': {'type': 'Box van', 'tonnes': 3}, 'summary': {'label': '3T 14ft box van', 'count': 3, 'total': 3, 'kg': 1500, 'spacePct': 40}})
check('the load plan kept with the delivery: typed packages with a size only', len(ld['packages']) == 1 and ld['packages'][0]['n'] == 3 and ld['doNo'] == 'DO-EX-0001', ld)

if not DBTEST:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')
else:
    from PIL import Image
    actor = {'id': 1, 'displayName': 'Tester', 'role': 'admin', 'username': 'tester@example.test'}
    a = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'ordered': 'High fence lorry 10T 24ft', 'links': {'projectNo': 'PB1234', 'doNo': 'DO-EX-0001'},
                 'vehicle': {'type': 'Open lorry', 'feet': 24, 'tonnes': 10, 'plate': 'wxy  1234', 'phone': '012-345 6789'}}, actor)
    check('a new delivery gets its number', re.fullmatch(r'DL\d{4}-\d{3}', a['no']) and a['status'] == 'Planned', a.get('no'))
    check('the plate is written in capitals', a['vehicle']['plate'] == 'WXY 1234')
    check('the vehicle check is on the record', 'Ordered' in a['mismatch'])
    b = dl.save({'from': 'X'}, actor)
    check('numbers follow on', int(b['no'][-3:]) == int(a['no'][-3:]) + 1, (a['no'], b['no']))
    try:
        dl.save({'id': a['id'], 'updatedAt': '2000-01-01T00:00:00+00:00', 'notes': 'late'}, actor)
        check('a stale save is refused', False)
    except dl.Conflict:
        check('a stale save is refused', True)
    buf = io.BytesIO()
    Image.new('RGB', (1600, 1000), (150, 160, 175)).save(buf, 'JPEG', quality=80)
    jpg = buf.getvalue()
    r = dl.add_photo(a['id'], jpg, 'arrival', 'lorry.jpg', '2026-01-05T00:05:00Z', '', actor)
    check('a photo is kept with a thumbnail', r['photo']['thumb'] and r['photo']['w'] == 1600, r['photo'])
    check('the photo\'s time fills the arrival (Malaysia time)', r['delivery']['times']['arrived'] == '2026-01-05T08:05', r['delivery']['times'])
    check('status follows', r['delivery']['status'] == 'At factory')
    again = dl.add_photo(a['id'], jpg, 'arrival', 'lorry.jpg', '', '', actor)
    check('the same photo twice is kept once', len(again['delivery']['photos']) == 1)
    meta, kind, blob = dl.photo_bytes(a['id'], r['photo']['id'], thumb=True)
    check('the thumbnail is a small JPEG', kind == 'image/jpeg' and len(blob) < 40000 and blob[:3] == b'\xff\xd8\xff', len(blob))
    _, kind2, full = dl.photo_bytes(a['id'], r['photo']['id'])
    check('the photo comes back as it was sent', full == jpg and kind2 == 'image/jpeg')
    pdf = b'%PDF-1.4\n1 0 obj<<>>endobj\n' + b' ' * 400 + b'\n%%EOF\n'
    # 1C63: any item takes a photo or a PDF (the user's request); it is taken away again so the counts below stay
    rp = dl.add_photo(a['id'], pdf, 'front', 'x.pdf', '', '', actor)
    check('a PDF on any item (1C63)', rp['photo']['type'] == 'application/pdf' and rp['photo']['step'] == 'front')
    rm = dl.remove_photo(a['id'], rp['photo']['id'], actor)
    rm['removedPhotos'] = []
    try:
        dl.add_photo(a['id'], b'not a picture' * 40, 'pod', 'x.txt', '', '', actor)
        check('other files refused', False)
    except ValueError:
        check('other files refused', True)
    buf2 = io.BytesIO()
    Image.new('RGB', (800, 1200), (250, 250, 250)).save(buf2, 'PNG')
    pod = dl.add_photo(a['id'], buf2.getvalue(), 'pod', 'pod.png', '2026-01-05T08:00:00Z', '', actor)
    check('the signed POD is the delivery time', pod['delivery']['times']['delivered'] == '2026-01-05T16:00' and pod['delivery']['status'] == 'Delivered', pod['delivery']['times'])
    found = dl.find_for_refs('Transportation charges D/O DO-EX-0001 trip')
    check('AI Verification finds the delivery by its DO number', any(x['id'] == a['id'] and any(p['step'] == 'pod' for p in x['podPhotos']) for x in found), found)
    check('and by the lorry plate', any(x['id'] == a['id'] for x in dl.find_for_refs('lorry WXY1234')))
    check('short words find nothing', dl.find_for_refs('DO 1') == [])
    try:
        dl.delete(a['id'], actor)
        check('a delivery with photos is not deleted', False)
    except dl.Conflict:
        check('a delivery with photos is not deleted', True)
    removed = dl.remove_photo(a['id'], r['photo']['id'], actor)
    check('a removed photo stays in the history', len(removed['photos']) == 1 and any(x['id'] == r['photo']['id'] for x in removed['removedPhotos']))
    check('an empty delivery can be deleted', dl.delete(b['id'], actor)['ok'])
    s = dl.save({'id': a['id'], 'updatedAt': removed['updatedAt'], 'load': {'listId': '', 'doNo': 'DO-EX-0001', 'packages': [{'id': 'Crate', 'L': 1.2, 'W': 1, 'H': 1, 'n': 2}],
                 'summary': {'label': '10T 24ft open lorry', 'count': 2, 'total': 2, 'kg': 0, 'spacePct': 10}}}, actor)
    check('the load plan is kept with the delivery', s['load']['summary']['count'] == 2 and s['load']['packages'][0]['n'] == 2, s.get('load'))
    lst = dl.list_deliveries()
    check('the list shows the delivery with its photos and POD', any(x['id'] == a['id'] and x['pod'] and x['photos'] == 1 for x in lst))
    try:
        res = dl.ai_read(a['id'], pod['photo']['id'], actor, auto=True)
        check('the automatic AI read is skipped quietly without a key', res.get('skipped') or res.get('read') is not None)
    except Exception as exc:   # noqa: BLE001
        check('the automatic AI read is skipped quietly without a key', False, exc)

    # ── approval e-mails: the person who sends, the manager and the COO hear about each step ─────────────────────
    import sqlite3
    import workflow_notify as wn
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute('CREATE TABLE bm_users(id INTEGER PRIMARY KEY, username TEXT, display_name TEXT, email TEXT, role TEXT, permissions TEXT, active INTEGER)')
    for pid, n, role, perm in ((1, 'Uma', 'user', '{"verification":"edit","quotation":"edit"}'), (2, 'Max', 'manager', '{"verification":"edit","quotation":"edit"}'),
                               (3, 'Cora', 'coo', '{}'), (4, 'Ada', 'admin', '{}')):
        conn.execute('INSERT INTO bm_users VALUES(?,?,?,?,?,?,1)', (pid, n.lower(), n, n.lower() + '@example.test', role, perm))
    U, M, C, A = 1, 2, 3, 4

    def told(kind, stage, actor_id, prev=None):
        return {p['id'] for p in wn.recipients(conn, kind, stage, U, actor_id, prev, include_actor=True) if p['email'] and not p['why'].startswith('admin')}
    for kind, send, approve, review in (('verification', 'MANAGER_REVIEW', 'COO_APPROVED', 'COO_REVIEWED'), ('quotation', 'Manager Review', 'Finalized', 'COO Reviewed')):
        check(kind + ': sent to the manager → the user and the manager', told(kind, send, U) == {U, M}, told(kind, send, U))
        check(kind + ': the manager approves → user, manager and COO', told(kind, approve, M, send) == {U, M, C}, told(kind, approve, M, send))
        check(kind + ': the COO reviews → user, manager and COO', told(kind, review, C, approve) == {U, M, C}, told(kind, review, C, approve))
    check('administrators get no approval e-mail', A not in told('quotation', 'Finalized', M, 'Manager Review'))

# 1C59c · Start a quotation: tidy equipment filters, live counts, new quotations appear at once
qwb = read('web/quotation_workbench.js'); qcss = read('web/quotation_templates.css')
check('equipment grouped: containers grid, lorries, lifting, other', all(x in qwb for x in ('function qtEqHtml', '>Containers<', 'Lorries &amp; trailers', 'Cranes &amp; lifting', 'Sea · air · other', 'qt-box-row')))
check('long lists fold with "+ n more"', 'data-qt-more' in qwb and 'QT_OPEN' in qwb)
check('counts follow the other filters; empty choices dimmed', 'function qtFacetCounts' in qwb and "classList.toggle('zero'" in qwb and '.qt-chip.zero' in qcss)
check('picked filters shown on top with Clear all', 'qt-pill' in qwb and 'data-qt-clear="all"' in qwb)
check('filters keep their scroll and the search keeps focus', "const keep=$('#qtBody .qt-filters')?.scrollTop" in qwb and 'f.scrollTop=keep' in qwb)
check('a save or delete makes the cached list stale', 'QT.prefetched=null;LIB_INFO_AT=0' in qwb)
check('opening always checks with the server (made a minute ago appears)', 'qtSig(had)===qtSig(index)' in qwb)
check('cards show 8 equipment tags at most (+n)', 'qt-tag-more' in qwb and 'eqAll.slice(0,8)' in qwb)
check('phone: filters fold behind one button', 'data-qt-ftoggle' in qwb and '.qt-filters:not(.open) .qt-group' in qcss)
check('new files loaded', re.search(r'quotation_workbench\.js\?v=1C(59|[6-9]\d)', read('web/quotation_workbench.html')) and re.search(r'quotation_templates\.css\?v=1C(59|[6-9]\d)', read('web/quotation_workbench.html')))

print('V1C59 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
