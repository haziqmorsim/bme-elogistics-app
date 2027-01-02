"""V1B: faster scans and saves, no second quotation picker, packing list planning and AI review,
Fee Data List refresh import fixed. Offline (no database writes)."""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
P = F = 0


def check(name, cond, info=''):
    global P, F
    if cond:
        P += 1
    else:
        F += 1
        print('FAIL', name, info)


def read(f):
    return open(f, encoding='utf-8').read()


# ── Fee Data List background refresh: no missing module
sys.path.insert(0, 'SUPABASE_MIGRATION')
try:
    import BUILD_FEE_DATA_LIST as fdl
    check('fee data list builder imports (no supabase_migrate)', hasattr(fdl, 'read_sources') and hasattr(fdl.migration, 'table_names'))
except Exception as exc:
    check('fee data list builder imports (no supabase_migrate)', False, exc)

# ── invoice ↔ quotation matching: same answers, remembered
import invoice_verification as iv
pairs = [('B/L FEE', 'Bill of Lading'), ('THC', 'Terminal handling charges'), ('LSS', 'Low sulphur surcharge'),
         ('Transport 20T', 'Transport 40FT'), ('EDI', 'Electronic manifest (EDI)'), ('CMC', 'Ocean Freight')]
first = [iv.match_score(a, b) for a, b in pairs]
check('match scores stable when remembered', first == [iv.match_score(a, b) for a, b in pairs], first)
check('equipment spec still a list', iv.equipment_spec("2 x 40'HC") == [(40, 'HC')], iv.equipment_spec("2 x 40'HC"))
lines = [{'description': f'Fee {i} THC', 'netRM': 100 + i, 'quantity': 1, 'uom': 'UNIT'} for i in range(20)]
rows = [{'id': f'r{i}', 'description': f'Terminal handling {i}', 'total': 100 + i, 'qty': 1, 'uom': 'UNIT'} for i in range(40)]
t = time.time()
for _ in range(30):
    iv.proposed_matches(lines, rows)
check('matching 30 × (20 fees × 40 quote rows) under 3 s', time.time() - t < 3, round(time.time() - t, 2))

# ── OCR: passes remembered by picture, scan pages prefetched, batch workers do not oversubscribe
sc = read('backend/invoice_scanner.py')
check('OCR memory + parallel prefetch', '_install_ocr_cache()' in sc and '_prefetch_scanned_page(page)' in sc and "_prefetch_alternate_pass(page,parsed)" in sc)
check('batch OCR workers: no prefetch, one thread each', "BM_OCR_PREFETCH='0'" in read('backend/v46_batch_ocr.py'))
qp = read('backend/quote_pages.py')
check('quote pages: scanned pages read side by side, weak reads read twice', 'ThreadPoolExecutor' in qp and '_mean_conf' in qp and '_image_data' in qp)

# ── database: CREATE … IF NOT EXISTS sent once per server
db = read('backend/db_backend.py')
check('idempotent DDL remembered after commit', '_DDL_DONE' in db and '_IDEMPOTENT_DDL' in db and 'self._ddl=[]' in db)

# ── front end
ivjs = read('web/invoice_verification.js')
check('no second quotation picker after a scan', 'Choose a quotation to compare' not in ivjs and 'vxUseSelection' not in ivjs and 'vxQuotePicker' not in ivjs and ivjs.count("E('quoteFindList').innerHTML") == 1)   # 1D85: one place to choose the job, before the scan
check('choosing the supplier on the left opens the comparison', "E('supplier').addEventListener('change'" in ivjs)
check('saving a fee does not wait for the list reload', 'render();await loadRecords();' not in ivjs)
for page in ('web/index.html', 'web/quotation_workbench.html', 'web/invoice_verification.html'):
    check('fast sorting loaded first: ' + page, re.search(r'<head>(?:\s*<script src="bm_big_upload\.js\?v=\w+"></script>)?<script src="bm_fast_compare\.js\?v=\w+"></script>', read(page)) is not None)
check('3D: no back-and-forth resizing', 'this.dprMax=this.dpr' in read('web/bm3d.js'))
check('intro film waits for the workspace to load', 'bm-boot-ready' in read('web/bm_intro.js') and 'whenFree' in read('web/bm_intro.js'))
srv = read('server.py')
# V1C·13: scripts and styles are revalidated on every load (304 when unchanged) — an old copy can no longer outlive an update
check('versioned files revalidated by the browser (not the file the server rebuilds)', "'private, no-cache'" in srv and "endswith('excel_unified_records.js')" in srv)
check('Packing List inside the Workspace group (menu order)', '.viewtab[data-view="packing"]{order:18!important}' in read('web/left_nav.css'))

# ── packing list: findings, container fit, components
import packing_insight as pi
import packing_list
HERE = os.path.join('tests', 'fixtures')
xa = open(os.path.join(HERE, 'v165a_packing_a.xls'), 'rb').read()
xb = open(os.path.join(HERE, 'v165a_packing_b.xlsx'), 'rb').read()
r = packing_list.analyze([('a.xls', xa), ('b.xlsx', xb)])
I = r['insight']['BMWT 0002']
kinds = [f['kind'] for f in I['findings']]
check('AI review: summary first, sheet errors, new scope, repack', kinds[0] in ('summary', 'sheet') and {'summary', 'sheet', 'scope', 'save'} <= set(kinds), kinds)
check('AI review: numbers from the lists', any('+59 m³' in f['title'] for f in I['findings']), [f['title'] for f in I['findings']])
check('container fit', pi.container_fit({'L': 5, 'W': 2, 'H': 2}) == '20GP' and pi.container_fit({'L': 11, 'W': 2.2, 'H': 2.4}) == '40HC'
      and pi.container_fit({'L': 11, 'W': 3, 'H': 2}) == 'FLAT RACK' and pi.container_fit({'L': 13, 'W': 2, 'H': 2}) == 'BREAKBULK'
      and pi.container_fit({'L': 11, 'W': 2.3, 'H': 2.9}) == 'OPEN TOP' and pi.container_fit({'L': 2.2, 'W': 5.5, 'H': 2}) == '20GP')
check('container fit summary covers every package', sum(f['packages'] for f in I['fit']) == r['lists'][1]['totals']['packages'], I['fit'])
check('components for planning', abs(sum(c['cbm'] for c in I['components']) - r['lists'][1]['totals']['cbm']) < 0.01 and I['components'][0]['cbm'] >= I['components'][-1]['cbm'])
check('actions carry the component key', all('key' in a for a in I['actions']))
check('insulation is not called “mostly air — dismantle”', pi.is_insulation('ROCKWOOL 80KG/M') and pi.is_insulation('PROROX PS 960-SA') and not pi.is_insulation('STEAM DRUM'))
js = read('web/packing_page.js')
check('plan tab: targets m³ / packages / tonnes, suggest, export', all(k in js for k in ('data-goal="target"', 'data-goal="pkgs"', 'data-goal="tonnes"', 'function suggestPlan', "kind==='plan'")))
check('long tables open with “Show all”, no inner scroll bars', 'data-showall="pk"' in js and 'max-height:640px' not in read('web/packing_page.css'))
print(f'V1B TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
