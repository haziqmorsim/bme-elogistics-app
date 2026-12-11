"""1C56 tests: the Supabase / Vercel use that jumped (the weekly database copy started again by every new cloud server,
Ask AI reading every quotation and review in full, saved packing lists read whole each time, the Excel register's
address), Work Orders that save typing (the supplier's earlier items, codes repeated, rows pasted from Excel, a tidy
item row and card), and a light menu in light mode. Synthetic data only; nothing here writes to a real database."""
import datetime
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
WEB = ROOT / 'web'

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(name):
    return (WEB / name).read_text(encoding='utf-8')


srv = (ROOT / 'server.py').read_text(encoding='utf-8')
cs_src = (ROOT / 'backend' / 'cloud_store.py').read_text(encoding='utf-8')

# ------------------------------------------------------------------ the weekly database copy
loop = cs_src.split('def start_background(')[1].split('def hydrate_now(')[0]
check('cloud server: no weekly copy from every new server process', 'if not hosted():' in loop and 'weekly_backup(root)' in loop and 'backup_database(root)' not in loop)
check('cloud server: the daily scheduled call makes it', "cloud_store.weekly_backup(ROOT)" in srv.split("url=='/api/keepalive'")[1].split("url=='/api/health'")[0])
wb = cs_src.split('def weekly_backup(')[1].split('\ndef ')[0]
check('one try a day, by one server', 'not backup_due(root) or not claim_backup(root)' in wb)
for t in ('state_backups', 'bm_scan_sources', 'bm_scan_source_pages', 'bm_snapshots', 'bm_ocr_cache', 'bm_egress_stats', 'bm_upload_parts'):
    check(f'weekly copy leaves out {t}', f"'{t}'" in cs_src.split('BACKUP_SKIP_MORE = (')[1].split(')')[0])
check('weekly copy leaves out every table with a file column', "data_type='bytea'" in cs_src and 'r[0] not in files' in cs_src)

import cloud_store as cs  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    db = Path(d) / 'c.sqlite'

    class _C:
        def __init__(self):
            self.c = sqlite3.connect(db)

        def execute(self, q, a=()):
            return self.c.execute(q, a)

        def commit(self):
            self.c.commit()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.c.close()
    real = cs._db
    cs._db = lambda root: _C()
    try:
        first = cs.claim_backup(d, '2026-12-07')
        again = cs.claim_backup(d, '2026-12-07')
        nextday = cs.claim_backup(d, '2026-12-08')
        check('claim: the first server gets the day, the others do not', first and not again and nextday, (first, again, nextday))
        with _C() as c:
            for t in ('state_backups', 'quotation_documents', 'bm_snapshots', 'bm_scan_sources'):
                c.execute(f'CREATE TABLE IF NOT EXISTS {t} (id TEXT)')
            c.commit()
            names = cs._tables(c)
        check('tables copied: the data, not the copies / caches / files', 'quotation_documents' in names and not {'state_backups', 'bm_snapshots', 'bm_scan_sources', 'bm_backup_claims'} & set(names), names)
    finally:
        cs._db = real

# ------------------------------------------------------------------ Ask AI and packing lists
ai = srv.split('class _AIContext')[1].split('def quotations(self)')[0]
check('Ask AI: quotations and reviews through payload_cache (only changed rows read again)', 'payload_cache.payloads(conn,table)' in ai and "SELECT payload FROM '+table" not in ai)
ph = (ROOT / 'backend' / 'packing_history.py').read_text(encoding='utf-8')
check('saved packing lists through a compressed snapshot', "snapshots.cached(cx, 'packing_lists_1c56', _ROWS_VERSION" in ph and 'rows = _saved_rows(cx)' in ph)
bud = read('bm_buddy.js')
check('the chat no longer asks the server where the answer is (each ask started a second billed server copy)', "/api/scan/progress?job=" not in bud and "const steps=['Looking through the records'" in bud)
sw = read('sw.js')
check('service worker: reads go to the server one at a time (one warm server copy, not one per request)', 'const LANE_MAX = 1;' in sw and "e.respondWith(viaLane(() => fetch(req)));" in sw
      and 'viaLane(() => fetch(req), true)' in sw and "if (req.method !== 'GET') return;" in sw)
check('service worker: a slow read stops holding the others after 20 s', 'setTimeout(release, 20000)' in sw)
check('polling only while someone is working (2 min)', 'Date.now()-lastUse<2*60000' in read('bm_notify.js') and 'Date.now()-used>2*60000' in read('quotation_workbench.js'))
check('the Excel register keeps one address (its own ETag), not a per-server hash', "_ASSET_NO_HASH=frozenset(('excel_unified_records.js','bm_company_data.js'))" in srv and 'if m.group(3) in _ASSET_NO_HASH:return m.group(0)' in srv)
src = srv.split('_ASSET_HASHES={}')[1].split('_SW_BUILD=')[0]
ns = {'re': re, 'Path': Path, 'hashlib': __import__('hashlib')}
exec('_ASSET_HASHES={}' + src, ns)
with tempfile.TemporaryDirectory() as d:
    Path(d, 'excel_unified_records.js').write_text('x')
    Path(d, 'a.js').write_text('y')
    o = ns['hash_asset_refs']('<script src="excel_unified_records.js?v=1C17"></script><script src="a.js?v=1"></script>', d)
    check('… the register\'s address unchanged, other files hashed', 'excel_unified_records.js?v=1C17"' in o and re.search(r'a\.js\?v=1\.h[0-9a-f]{8}"', o), o)

# ------------------------------------------------------------------ work orders
import workorders  # noqa: E402
v = {'items': [], 'orders': []}
w1 = {'id': 'a', 'woNo': 'WO26-0002', 'lines': [{'description': 'Example frame\nas per drawing', 'uom': 'SET', 'qty': 2, 'unitPrice': 1500, 'itemCode': '900001'},
                                              {'description': 'Example platform', 'uom': 'LOT', 'qty': 1, 'unitPrice': 4200}]}
w2 = {'id': 'b', 'woNo': 'WO26-0001', 'lines': [{'description': 'example   FRAME\nas per drawing', 'uom': 'SET', 'qty': 1, 'unitPrice': 1400},
                                              {'description': 'Example crane', 'uom': 'DAY', 'qty': 1, 'unitPrice': 800}]}
workorders._remember_items(v, w1)
workorders._remember_items(v, w2)
check('supplier memory: one item per description, newest price first', [i['description'].split('\n')[0] for i in v['items']] == ['Example frame', 'Example platform', 'Example crane'] and v['items'][0]['unitPrice'] == 1500, v['items'])
check('supplier memory: the newest work orders with their number of items', v['orders'] == [{'id': 'a', 'woNo': 'WO26-0002', 'n': 2}, {'id': 'b', 'woNo': 'WO26-0001', 'n': 2}], v['orders'])
check('index rebuilt for the new shape', "INDEX_KEY = 'work_orders_index_1c" in (ROOT / 'backend' / 'workorders.py').read_text(encoding='utf-8'))
wo = read('workorders.js')
check('new item repeats the codes of the one above', 'function newLine(prev)' in wo and 'w.lines.push(newLine(w.lines[w.lines.length-1]))' in wo)
check('earlier items: one click adds one, a link adds all of the last work order', 'data-mitem=' in wo and 'data-act="lastitems"' in wo and "a==='lastitems'" in wo)
check('earlier items: this work order\'s own items are not offered', 'const mine=x=>x.woNo&&x.woNo===w.woNo&&!w.isNew' in wo)
check('paste from Excel: rows become items; ordinary text pastes as usual', "host.addEventListener('paste'" in wo and 'if(!rows)return;' in wo)
js = wo.split('const NUM_CELL=')[1].split('\nfunction lineHtml(')[0]
out = subprocess.run(['node', '-e', '''const UOMS=['SET','LOT','UNIT','NOS','PCS','JOB','LS','M','M2','M3','KG','TON','TRIP','DAY','HOUR','MONTH'];
const num=v=>{const x=Number(String(v).replace(/,/g,''));return isFinite(x)?x:null};const NUM_CELL=''' + js + '''
console.log(JSON.stringify([pasteRows('Lorry 10 ton EXAMPLE TOWN\\tTRIP\\t2\\t1,200.00\\t2,400.00\\nCrane\\tDAY\\t1\\t800\\t800'),
 pasteRows('just one line of text'), pasteRows('No.\\tDescription\\tQty\\n1\\tExample job\\t3'),pasteRows('Example job\\t250')]))'''], capture_output=True, text=True)
try:
    r = json.loads(out.stdout)
except ValueError:
    r = None
check('paste: description, UOM, qty and price read; the amount checked', r and r[0] == [{'description': 'Lorry 10 ton EXAMPLE TOWN', 'uom': 'TRIP', 'qty': 2, 'unitPrice': 1200},
                                                                                   {'description': 'Crane', 'uom': 'DAY', 'qty': 1, 'unitPrice': 800}], out.stdout + out.stderr)
check('paste: plain text is left alone', r and r[1] is None, r)
check('paste: a header row is skipped', r and len(r[2]) == 1 and r[2][0]['description'] == 'Example job', r)
check('paste: one number is the price', r and r[3] == [{'description': 'Example job', 'uom': '', 'qty': 1, 'unitPrice': 250}], r)
wcss = read('workorders.css')
check('item row: two even rows of fields, nothing under the move / remove buttons', '.wo-item-fields{grid-template-columns:repeat(4,minmax(0,1fr))!important}' in wcss and '.wo-item{grid-template-columns:34px minmax(0,1fr) 30px}' in wcss)
check('card: tags stacked on the right, same height', '.wo-card-tags{display:flex;flex-direction:column;align-items:flex-end' in wcss and 'class="wo-card-tags"' in wo)
check('changed work-order files load fresh', re.search(r"const V='1C(5[6-9]|[6-9]\d)'", read('workorder_view.js')) is not None)   # 1C70: newer stamps

# ------------------------------------------------------------------ light menu
nav = read('bm_nav_1c50.css')
light = nav.split('1C56 · light mode: a light menu')[1] if '1C56 · light mode: a light menu' in nav else ''
check('light mode: a white menu with dark text', 'background:linear-gradient(180deg,#ffffff' in light and '--sb-ink:#1e293b' in light and '.bm-menu-title b{color:#0f172a}' in light)
check('light mode: deeper page colours, the open page a solid tile', '.viewtab[data-view="workorder"]{--nav:#4f46e5}' in light and '.viewtab.active .bm-nav-ico{color:#fff!important;background:var(--nav)!important' in light)
check('light mode: the folded menu too', 'html[data-theme="light"] body.bm-nav-minimized' in light)
check('group caption: the rule starts after the words', '.bm-group-caption{flex:none!important' in nav)

print(f'test_v1c56: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
