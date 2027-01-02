"""1C26: a scan read page by page (cloud host) gives the same answer as one whole-PDF request; quotation pictures
get their extra readings only when the normal reading does not add up. Synthetic data only."""
import io, json, os, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
import scan_parts, v46_batch_ocr   # noqa: E402

# a 3-page PDF made here (synthetic); the page OCR itself is replaced by a stand-in that returns one invoice per page
from PIL import Image   # noqa: E402
imgs = [Image.new('RGB', (200, 280), 'white') for _ in range(3)]
buf = io.BytesIO(); imgs[0].save(buf, format='PDF', save_all=True, append_images=imgs[1:]); pdf = buf.getvalue()

def fake_page(temp_name, index, light=False, ai=False):
    ref = 'INV-%d' % (1 if index < 2 else 2)          # pages 1-2 = one invoice, page 3 = another
    return {'scanAudit': {'successfulPages': 1, 'failedPages': 0, 'feeCandidates': 1, 'unverifiedAmounts': 0},
            'invoices': [{'supplier': 'ACME', 'supplierShort': 'ACME', 'invoiceRef': ref, 'invoiceDate': '01/10/2026', 'pages': [index + 1],
                          'fees': [{'description': 'Fee %d' % (index + 1), 'netRM': 100.0 * (index + 1), 'quantity': 1, 'unitPrice': 100.0 * (index + 1)}],
                          'summary': {}}], 'pageErrors': []}
v46_batch_ocr.run_page = fake_page

src0 = scan_parts.source(pdf, 'synthetic.pdf', '')
check('source: no pages given: every page is looked at first (1D81, test_v1d81.py)', src0['pages'] == [] and src0['look'] == [1, 2, 3] and src0['pageCount'] == 3, src0)
src = scan_parts.source(pdf, 'synthetic.pdf', '1-3')
check('source: every page listed', src['pages'] == [1, 2, 3] and src['pageCount'] == 3, src)
src2 = scan_parts.source(pdf, 'synthetic.pdf', '2-3')
check('source: selected pages only', src2['pages'] == [2, 3], src2)
try:
    scan_parts.finish(src['ref']); check('finish before the pages are read is refused', False)
except ValueError as e:
    check('finish before the pages are read is refused', 'not read yet' in str(e), e)
for p in (3, 1, 2):          # any order, as the parallel requests finish
    scan_parts.page(src['ref'], p)
paged, blob, name, looks = scan_parts.finish(src['ref'])
whole = v46_batch_ocr.scan_batch(pdf, [0, 1, 2])
key = lambda r: [(i['invoiceRef'], i['pages'], [f['netRM'] for f in i['fees']]) for i in r['invoices']]
check('page by page = whole PDF (same invoices, pages and fees)', key(paged) == key(whole) and key(paged) == [('INV-1', [1, 2], [100.0, 200.0]), ('INV-2', [3], [300.0])], (key(paged), key(whole)))
check('the source and name come back for the evidence copy', blob == pdf and name == 'synthetic.pdf' and looks is None)
try:
    scan_parts.page(src['ref'], 9); check('a page outside the scan is refused', False)
except ValueError:
    check('a page outside the scan is refused', True)
scan_parts.drop(src['ref'])
try:
    scan_parts.page(src['ref'], 1); check('after finishing the source is gone', False)
except KeyError:
    check('after finishing the source is gone', True)
for bad in ('../x', '', 'short'):
    try:
        scan_parts.page(bad, 1); check('bad reference refused ' + repr(bad), False)
    except (ValueError, KeyError):
        check('bad reference refused ' + repr(bad), True)
one = scan_parts.source(pdf, 'synthetic.pdf', '2'); scan_parts.page(one['ref'], 2)
r1, _, _, _ = scan_parts.finish(one['ref'])
check('one page: exactly the one-page result', key(r1) == [('INV-1', [2], [200.0])], key(r1))

# 1C30: the PDF is fetched from the database at most once per server instance (Supabase egress)
two = scan_parts.source(pdf, 'synthetic.pdf', '')
seen = []
_orig_db = scan_parts._db
class _Spy:
    def __init__(self, c): self.c = c
    def __enter__(self): self.x = self.c.__enter__(); return self
    def __exit__(self, *a): return self.c.__exit__(*a)
    def execute(self, sql, *a): seen.append(sql); return self.x.execute(sql, *a)
scan_parts._db = lambda: _Spy(_orig_db())
b1 = scan_parts._load(two['ref'])[0]
check('instance copy: no PDF download for a page', b1 == pdf and not any(q.startswith('SELECT data') for q in seen), seen)
scan_parts._cache_file(two['ref']).unlink()
seen.clear(); b2 = scan_parts._load(two['ref'])[0]; seen2 = list(seen); seen.clear(); scan_parts._load(two['ref'])
check('another instance downloads once, then keeps it', b2 == pdf and sum(q.startswith('SELECT data') for q in seen2) == 1 and not any(q.startswith('SELECT data') for q in seen), (seen2, seen))
scan_parts._db = _orig_db
scan_parts.drop(two['ref'])
check('dropped scan: instance copy removed', not scan_parts._cache_file(two['ref']).exists())
# 1D81: a month of papers in one PDF: its room in the database is given back when nobody else is scanning
size = lambda: [scan_parts._db().execute("SELECT pg_total_relation_size('bm_scan_sources')+pg_total_relation_size('bm_scan_source_pages')").fetchone()[0]][0]
with scan_parts._db() as c:
    c.execute('DELETE FROM bm_scan_sources'); c.execute('DELETE FROM bm_scan_source_pages')
noise = os.urandom(3000000); big = scan_parts.keep_blob(b'%PDF' + noise, 'big.pdf'); other = scan_parts.keep_blob(b'%PDF' + noise, 'other.pdf'); full = size()
scan_parts.drop(big); still = scan_parts.take_blob(other)
check('… another scan is waiting: nothing of it is touched', full > 6000000 and still == b'%PDF' + noise, full)
scan_parts.drop(other); check('… the last one is done: the space is free again', size() < 200000, size())

# quotation pictures: extra readings later on the cloud host
import quote_pages   # noqa: E402
os.environ['BM_HOSTED'] = '1'
quote_pages._ocr_image_words = lambda img: ([(10, 10, 40, 10, 'RM100.00'), (10, 30, 40, 10, 'RM200.00'), (10, 50, 40, 10, 'RM300.00')], None)
calls = []
quote_pages._alternate_readings = lambda img, *page_width: calls.append(1) or [{'label': 'larger', 'lines': []}]
pic = io.BytesIO(); Image.new('RGB', (120, 80), 'white').save(pic, format='PNG')
pg = quote_pages.image_pages(pic.getvalue())['pages'][0]
check('cloud: no extra readings at first, a reference instead', 'alternates' not in pg and pg.get('alternatesLater') and not calls, pg.keys())
alts = quote_pages.alternates_for(pg['alternatesLater'])
check('… made when asked', alts == [{'label': 'larger', 'lines': []}] and len(calls) == 1)
os.environ.pop('BM_HOSTED')
pg2 = quote_pages.image_pages(pic.getvalue())['pages'][0]
check('PC: extra readings straight away (as before)', pg2.get('alternates') == [{'label': 'larger', 'lines': []}] and 'alternatesLater' not in pg2)

srv = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
js = open(os.path.join(ROOT, 'web', 'bm_big_upload.js'), encoding='utf-8').read()
wb = open(os.path.join(ROOT, 'web', 'quotation_workbench.js'), encoding='utf-8').read()
check('server: page-by-page routes under the invoice / verification permissions', "/api/(?:invoice|invoice-verification)/scan-parts/(source|look|choose|pages|page|state|finish)" in srv)   # 1C57: + pages; 1D81: + look, choose
check('page: several pages at the same time, progress answered locally', 'pagedScan' in js and "path === '/api/scan/progress'" in js and 'lane()' in js)
check('quotation: extra readings only when the normal reading does not add up', 'async function qaFillAlternates' in wb and 'qaGrandOk(res)' in wb and 'await qaFillAlternates(d' in wb)
check('price history: Details opens the fee source detail', 'BMOpenFeeRecord' in wb and 'BMOpenFeeRecord' in open(os.path.join(ROOT, 'web', 'index.html'), encoding='utf-8').read())
print(f'V1C26 SCAN PARTS TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
