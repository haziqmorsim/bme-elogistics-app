"""V1C: OCR that works without Tesseract (Windows OCR fallback, no numpy), Journey with actual invoices only
(quotation fee records archived out of the database), deeper packing-list analysis (shipments per sheet,
pick-up point / DO / lorry columns, like-for-like boiler model, supplier scope, the same item at different
sizes), the obsidian design layer and the cinematic 3D. Offline: the packing workbooks are generated here
(no customer document is embedded) and the database part runs on a throw-away SQLite file."""
import io
import json
import os
import re
import sqlite3
import sys
import tempfile
import types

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


# ── OCR: one engine, Windows OCR fallback, no numpy ─────────────────────────────────────────────
import ocr_engine as oe
st = oe.status(refresh=True)
check('ocr status names an engine', st.get('engine') in ('tesseract', 'windows', 'none'), st)
check('ocr message is plain text', isinstance(oe.message(), str) and len(oe.message()) > 10, oe.message())
words = [(300, 12, 60, 14, 'RM'), (10, 10, 80, 16, 'Ocean'), (100, 11, 70, 15, 'freight'), (10, 40, 50, 15, 'THC'), (300, 41, 60, 14, '450.00')]
rows = oe.rows_from_words(words)
check('words grouped into printed rows', [[w[4] for w in r] for r in rows] == [['Ocean', 'freight', 'RM'], ['THC', '450.00']], rows)
check('no words, no rows', oe.rows_from_words([]) == [])
check('fallback only when Windows OCR answers', (oe.install_fallback() is False) if st['engine'] != 'windows' else True)
ps = getattr(oe, '_PS', '')
check('Windows OCR script uses Windows.Media.Ocr', 'Windows.Media.Ocr.OcrEngine' in ps and 'TryCreateFromLanguage' in ps)
qp_src = read('backend/quote_pages.py')
check('picture clean-up needs no numpy', 'import numpy' not in qp_src and 'np.' not in qp_src)
import quote_pages as qp
try:
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (900, 300), 'white')
    d = ImageDraw.Draw(img)
    for y in (40, 120, 200):
        d.rectangle((40, y, 860, y + 2), fill='black')
        d.text((60, y + 20), 'THC 450.00  B/L 150.00', fill='black')
    out = qp._prep_picture(img)
    out = out[0] if isinstance(out, tuple) else out
    check('picture prepared with Pillow only', hasattr(out, 'size') and out.size[0] >= 900, getattr(out, 'size', out))
except Exception as exc:
    check('picture prepared with Pillow only', False, exc)
# white text on a dark band (e-mail table header) is turned round; a logo or QR code is left alone; nothing else changes
try:
    from PIL import ImageChops
    pic = Image.new('L', (1600, 900), 255)
    dp = ImageDraw.Draw(pic)
    dp.rectangle((0, 100, 1600, 170), fill=50)                # header band across the table
    dp.text((40, 120), 'Item   Price   Unit', fill=255)
    dp.rectangle((40, 400, 300, 660), fill=20)                # a logo-sized dark square
    dp.text((40, 300), 'THC 450.00', fill=0)
    out = qp._light_on_dark(pic)
    band, logo, text = (out.getpixel((800, 105)), out.getpixel((170, 530)), out.getpixel((800, 300)))
    check('dark header band made light, logo kept, page untouched', band > 200 and logo < 60 and text == 255, (band, logo, text))
    plain = Image.new('L', (1600, 900), 255)
    ImageDraw.Draw(plain).rectangle((40, 400, 300, 660), fill=20)
    check('picture without a band is returned unchanged', ImageChops.difference(plain, qp._light_on_dark(plain)).getbbox() is None)
except Exception as exc:
    check('dark header band made light, logo kept, page untouched', False, exc)
check('ruling / tick read as letters is dropped', "d['width'][i] > 1.3 * max(1, d['height'][i]) * max(1, len(t))" in qp_src)
check('stray quote marks stripped from fee names', 'stray quote marks that OCR reads' in read('web/quote_doc_parser.js'))
inv = read('backend/invoice_scanner.py')
check('scanner explains the missing OCR engine', 'ocr_engine.message()' in inv and 'Tesseract executable not found' not in inv)
check('weak scanned pages read again at 300 dpi with deskew', all(k in inv for k in ('def _read_weak(', 'def _deskew(', 'def _rescue_read(')))
import supplier_document_import as sdi_
_pb = io.BytesIO()
Image.new('RGB', (1200, 800), 'white').save(_pb, 'PNG')
check('a photo of an invoice becomes a one-page PDF for the scanned-page reader', sdi_._picture_pdf(_pb.getvalue()).startswith(b'%PDF'))
check('invoice scans accept photos and keep the evidence name', "sdi._picture_pdf(body)" in read('server.py') and "scan_result['sourceFile']=original_name" in read('server.py')
      and 'result.sourceFile||file.name' in read('web/invoice_verification.js') and 'scan?.sourceFile' in read('web/invoice_workbench.js'))
import invoice_scanner as _isc
_r = _isc.extract_cls_table(['No Description Qty', '2 B/L FEE 1.000UNIT 250.00 250.00 250.00 15.00 265.00 SV'], 1, '')
check('CLS quantity with the unit stuck to it ("1.000UNIT")', _r and _r[0]['quantity'] == 1.0 and _r[0]['netRM'] == 250.0, _r)
srv = read('server.py')
check('ocr status endpoint open to every signed-in role', "'/api/ocr/status'" in srv)
bat = open('START_HERE_WINDOWS.bat', 'rb').read()
check('Windows starter has CRLF line ends', b'\r\n' in bat and bat.count(b'\n') == bat.count(b'\r\n'))
check('Windows starter installs missing packages', b'requirements.txt' in bat and b'TESSERACT_CMD' in bat)
qw = read('web/quotation_workbench.js')
check('e-mail / picture errors explain OCR', 'ocr.message' in qw or "ocr&&d.ocr.message" in qw or 'd.ocr' in qw)

# ── Journey: actual invoices only ─────────────────────────────────────────────────────────────────
import actual_only as ao
check('is_quote', ao.is_quote({'basis': 'QUOTED'}) and ao.is_quote({'source_basis': 'quoted'}) and not ao.is_quote({'basis': 'ACTUAL'}))
check('actual_only filter', [r['id'] for r in ao.actual_only([{'id': 1, 'basis': 'ACTUAL'}, {'id': 2, 'basis': 'QUOTED'}])] == [1])
tmp = tempfile.mkdtemp()
dbp = os.path.join(tmp, 'v1c.sqlite')
c = sqlite3.connect(dbp)
c.executescript('''CREATE TABLE baseline_fees(id INTEGER PRIMARY KEY, shipment TEXT, supplier TEXT, stage TEXT, code TEXT, basis TEXT, invoice_ref TEXT,
  invoice_date TEXT, net_rm REAL, sst_rm REAL, gross_rm REAL, payload TEXT);
CREATE TABLE app_state(id INTEGER PRIMARY KEY, payload TEXT, saved_at TEXT);
CREATE TABLE state_backups(id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT, saved_at TEXT);
CREATE TABLE land_records(id INTEGER PRIMARY KEY, payload TEXT, active INTEGER);''')
for i, b in enumerate(['ACTUAL', 'ACTUAL', 'QUOTED', 'ACTUAL', 'QUOTED'], 1):
    c.execute('INSERT INTO baseline_fees(id,shipment,basis,net_rm,payload) VALUES (?,?,?,?,?)', (i, 'PB9001', b, 100.0 * i, json.dumps({'id': i, 'basis': b, 'netRM': 100.0 * i})))
c.execute('INSERT INTO app_state VALUES (1,?,?)', (json.dumps({'overrides': {'a': {'basis': 'QUOTED'}, 'b': {'basis': 'ACTUAL'}}, 'archived': {}}), 'x'))
c.execute('INSERT INTO land_records VALUES (1,?,1)', (json.dumps({'source_basis': 'QUOTED'}),))
c.execute('INSERT INTO land_records VALUES (2,?,1)', (json.dumps({'source_basis': 'ACTUAL'}),))
c.commit()
c.close()
real_db = ao.db
ao.db = types.SimpleNamespace(connect=lambda p, timeout=30: sqlite3.connect(p))
try:
    s1 = ao.run(dbp)
    s2 = ao.run(dbp)
    c = sqlite3.connect(dbp)
    left = [r[0] for r in c.execute('SELECT basis FROM baseline_fees')]
    arch = c.execute('SELECT COUNT(*) FROM bm_removed_quote_fees').fetchone()[0]
    state = json.loads(c.execute('SELECT payload FROM app_state').fetchone()[0])
    land = dict(c.execute('SELECT id, active FROM land_records').fetchall())
    backups = c.execute('SELECT COUNT(*) FROM state_backups').fetchone()[0]
    c.close()
    check('quotation fees moved out of the Journey', s1 == {'baseline': 2, 'state': 1, 'land': 1} and left.count('QUOTED') == 0 and len(left) == 3, (s1, left))
    check('every removed record archived', arch == 4, arch)
    check('quotation overrides out, actual kept', 'a' not in state['overrides'] and 'b' in state['overrides'] and backups == 1, state)
    check('quoted Excel rows set inactive', land == {1: 0, 2: 1}, land)
    check('migration runs once', s2 == {'already': True}, s2)
    r = ao.restore(dbp)
    c = sqlite3.connect(dbp)
    check('restore puts them back', r['baseline'] == 2 and c.execute('SELECT COUNT(*) FROM baseline_fees').fetchone()[0] == 5, r)
    c.close()
except Exception as exc:
    check('actual-only migration', False, repr(exc))
finally:
    ao.db = real_db
recs = json.load(open('data/Audited_Fee_Data.json', encoding='utf-8'))
check('bundled fee data has no quotations', recs and not any(str(r.get('basis')).upper() == 'QUOTED' for r in recs), len(recs))
idx = read('web/index.html')
check('hub has no quotation fee records', '"basis":"QUOTED"' not in idx and '"basis": "QUOTED"' not in idx)
check('hub has no Quoted basis choices', not re.search(r'<option[^>]*value="QUOTED"', idx))
check('server seeds actual only and runs the migration', 'actual_only.run(' in srv)
jf = read('web/journey_flow3d.js')
check('Journey: no Actual / Quoted / Both switch', 'Price to show' not in jf and "data-mode=\"quoted\"" not in jf)
check('Journey: stage drawer shows actual only', '<span>Quoted</span>' not in jf)
im = read('web/insights_map3d.js')
check('Insights map: no Source switch', 'data-k="basis"><button' not in im and '>Quoted</button>' not in im)
check('quotation approval stays out of the Journey', 'Journey shows actual invoices only' in read('backend/quotation_portal.py'))

# ── Packing lists: generated workbooks (no customer file) ─────────────────────────────────────────
import openpyxl
import packing_list as pl
import packing_insight as pi


def book(serial='PB9001', model='3535SAT VG', drum=(6.7, 1.8, 2.1), vendor_c=True, two=True):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    sheets = [('1ST SHIPMENT', 1), ('2ND SHIPMENT', 2)] if two else [('PACKING LIST', 1)]
    for name, k in sheets:
        ws = wb.create_sheet(name)
        for r in (['PACKING LIST' + (' - ' + name if two else '')], ['END USER : TEST MILL SDN BHD'], ['SERIAL NO : ' + serial], ['MODEL : ' + model], ['DATE : 1/12/2026'],
                  ['PACKAGE NO', 'QTY', 'DESCRIPTION', 'UOM', 'L', 'W', 'H', 'WEIGHT (KG)', 'TOTAL VOLUME (M3)', 'PICK-UP POINT', 'PACKING DATE', 'DO NO', 'DO DATE', 'LORRY TYPE']):
            ws.append(r)
        if k == 1:
            L, W, H = drum
            rows = [['A-1', 1, 'STEAM DRUM', 'UNIT', L, W, H, 11000, round(L * W * H, 2), 'VENDOR A', '2026-11-01', 'DO-1', '2026-11-03', 'LOW LOADER'],
                    ['A-2', 1, 'WATER DRUM', 'UNIT', 6.0, 1.4, 1.6, 7000, 13.44, 'VENDOR A', '2026-11-01', 'DO-1', '2026-11-03', 'LOW LOADER'],
                    ['A-3 TO A-4', 2, 'PLATFORM F1', 'UNIT', 6.0, 1.2, 1.0, 1500, 14.4, 'VENDOR B', '2026-11-02', 'DO-2', '2026-11-04', '40FT FLAT BED']]
            if vendor_c:
                rows.append(['A-5', 1, 'DUST COLLECTOR TRANSITION', 'UNIT', 5.0, 3.0, 3.0, 2500, 45.0, 'VENDOR C', '2026-11-05', 'DO-3', '2026-11-06', '40FT FLAT BED'])
        else:
            rows = [['B-1', 1, 'BOLTS AND NUTS', 'LOT', 1.0, 1.0, 0.8, 400, 0.8, 'VENDOR B', '2026-11-10', 'DO-4', '2026-11-11', '1 TON LORRY']]
        for r in rows:
            ws.append(r)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


check('model keys', pl.model_key('35 MTON') == '35T' and pl.model_key('35 MTON VG') == '35T VG' and pl.model_key('3535SAT VG') == '35T 35BAR SAT VG', pl.model_key('3535SAT VG'))
check('model class', pl.model_class('3535SAT VG') == '35T' and pl.model_class('35 MTON') == '35T')
check('ISO text dates are not read day-first', pl._cell_date('2026-11-01') == '2026-11-01' and pl._cell_date('15/2/23') == '2023-02-15')
r = pl.analyze([('PL_A.xlsx', book())])
labels = [x['label'] for x in r['lists']]
check('one sheet per shipment becomes its own list', labels == ['PB9001 · 1st shipment', 'PB9001 · 2nd shipment'], labels)
a = r['lists'][0]
check('model read from "MODEL : …"', a['info'].get('model') == '35T 35BAR SAT VG', a['info'])
pk = {p['desc']: p for p in a['packages']}
check('pick-up point, DO, lorry and packing date per package', pk['STEAM DRUM'].get('pickup') == 'VENDOR A' and pk['STEAM DRUM'].get('doNo') == 'DO-1'
      and pk['PLATFORM F1'].get('lorry') == '40FT FLAT BED' and pk['STEAM DRUM'].get('packDate') == '2026-11-01', pk['STEAM DRUM'])
check('package range counted', pk['PLATFORM F1']['n'] == 2, pk['PLATFORM F1'])
S = a['summary']
check('summary: suppliers by m³', [v['vendor'] for v in S['vendors']] == ['VENDOR C', 'VENDOR A', 'VENDOR B'] and S['deliveries'] == 3, S)
check('summary: packing period', S['packedFrom'] == '2026-11-01' and S['packedTo'] == '2026-11-05', S)
# same boiler model is the benchmark; a part-shipment is never compared with a whole boiler
older = pl.analyze([('PL_B.xlsx', book('PB9000', drum=(6.9, 2.1, 2.2), vendor_c=False, two=False))])['lists'][0]
other = pl.analyze([('PL_C.xlsx', book('PB8000', model='45 MTON', two=False))])['lists'][0]
hist = [other, older]
ref = pi.choose_benchmark(a, hist)
check('benchmark: same boiler model first', ref and ref['label'] == older['label'], ref and ref['label'])
check('benchmark: part-shipment not compared with a whole boiler', pi.choose_benchmark(r['lists'][1], hist) is None)
vb = pi.vendor_bridge(a, older)
vc = [v for v in vb if v['vendor'] == 'VENDOR C']
check('supplier only on this list = scope', vc and vc[0]['only'] == 'now' and abs(vc[0]['dCbm'] - 45.0) < .01, vb)
ins = pi.insight(a, hist)
check('insight carries model and supplier bridge', ins.get('model') == '35T 35BAR SAT VG' and ins['bridge'].get('vendors') and ins['bridge'].get('sameModel'), (ins.get('model'), ins['bridge'].get('sameModel')))
D = pi.deep_compare([a, older])
drum = [d for d in D['dims'] if 'STEAM DRUM' in d['item'].upper()]
check('deep compare: same item at different sizes', drum and not drum[0]['sameSize'] and drum[0]['best'] == a['label'], drum and drum[0])
check('deep compare: supplier matrix', any(v['vendor'] == 'VENDOR C' and v.get('onlyIn') == [a['label']] for v in D['vendors']), D['vendors'])
check('deep compare: findings explain the scope', any('VENDOR C' in (f['title'] + f['detail']) for f in D['findings']), [f['title'] for f in D['findings']])
sc = {s['vendor']: s for s in pi.supplier_scope([a, older])}
check('supplier scope: shipments and typical m³', sc['VENDOR A']['shipments'] == 2 and sc['VENDOR C']['shipments'] == 1 and sc['VENDOR A']['medianCbm'] > 30, sc.get('VENDOR A'))
import packing_history as ph
cl = ph.clean_list(a)
check('saved copy keeps the logistics columns', cl['packages'][0].get('pickup') and 'model' in cl['info'], cl['packages'][0])
# for management: like for like, scope by supplier, proven repacks (still generated workbooks only)
ins = pi.insight(a, hist, pl.reduction_plan(a, hist))
M = ins.get('summary') or {}
L4 = M.get('likeForLike') or {}
check('management: like-for-like volume of the shared components', abs(L4.get('now', 0) - 53.2) < .05 and abs(L4.get('ref', 0) - 59.7) < .05 and L4.get('pct', 0) < 0, L4)
check('management: the split adds up exactly', abs((M['now']['cbm'] - M['refTotals']['cbm']) - (L4['diff'] + M['added']['cbm'] - M['removed']['cbm'])) < .15, M)
check('management: new scope and its supplier', M['added']['cbm'] == 45.0 and M['added']['top'][0]['item'] == 'DUST COLLECTOR TRANSITION'
      and M['onlyNow'] == [{'vendor': 'VENDOR C', 'cbm': 45.0, 'n': 1, 'scope': 45.0, 'common': 0.0}], (M['added'], M['onlyNow']))
check('management: supplier split per side', ins['bridge']['vendorSplit']['VENDOR C']['now']['scope'] == 45.0 and ins['bridge']['vendorSplit']['VENDOR A']['now']['common'] > 30, ins['bridge']['vendorSplit'])
ins2 = pi.insight(older, [a, other], pl.reduction_plan(older, [a, other]))
st = [x for x in ins2['actions'] if x['type'] == 'resize']
check('repack step names package, sizes, earlier package and supplier', st and st[0]['pkg'] == 'A-1' and st[0]['from'] == '6.9 × 2.1 × 2.2' and st[0]['to'] == '6.7 × 1.8 × 2.1'
      and st[0]['refPkg'] == 'A-1' and st[0]['vendor'] == 'VENDOR A' and abs(st[0]['pkgCbm'] - 31.88) < .01, st and st[0])
R2 = (ins2.get('summary') or {}).get('repack') or {}
check('management: proven repacks by supplier', R2.get('steps') == 1 and R2.get('byVendor') == [{'vendor': 'VENDOR A', 'save': 6.5, 'steps': 1}] and abs(R2['after'] - (older['totals']['cbm'] - R2['cbm'])) < .1, R2)
check('standards say who usually packs each component', {s['item']: s['vendor'] for s in pi.standards([a, older])} == {'STEAM DRUM': 'VENDOR A', 'WATER DRUM': 'VENDOR A', 'PLATFORM F1': 'VENDOR B'})
check('no management card for a part-shipment', 'summary' not in pi.insight(r['lists'][1], hist))


def parts_book(serial, rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'PACKING LIST'
    for row in (['PACKING LIST'], ['SERIAL NO : ' + serial], ['MODEL : 3535SAT VG'], ['DATE : 1/12/2026'],
                ['PACKAGE NO', 'QTY', 'DESCRIPTION', 'UOM', 'L', 'W', 'H', 'WEIGHT (KG)', 'TOTAL VOLUME (M3)', 'PICK-UP POINT']):
        ws.append(row)
    for row in rows:
        ws.append(row)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


base = [['A-%d' % i, 1, 'PART %d' % i, 'UNIT', 2.0 + i * .1, 1.5, 1.2, 800 + i * 50, round((2.0 + i * .1) * 1.5 * 1.2, 3), 'VENDOR A' if i % 2 else 'VENDOR B'] for i in range(1, 41)]
twins = [('A.xlsx', parts_book('PB7001', base)), ('B.xlsx', parts_book('PB7002', [x[:] for x in base]))]
auto = pl.analyze(twins)['insight']['PB7002']
check('V1C·7: the same rows under another name are a copy of the same shipment, never its benchmark', auto.get('copies') == ['PB7001'] and 'summary' not in auto and 'diff' not in auto, (auto.get('copies'), sorted(auto)))
same = pl.analyze(twins, ref_label='PB7001')['insight']['PB7002']          # asked for by name: compared, and nothing to repack
check('identical lists: no "proven" repack (different parts are never compared crate to crate)', same['summary']['repack']['steps'] == 0, same['summary']['repack'])
big = [['C' + x[0][1:]] + x[1:] for x in base]            # another boiler: its own package numbers (the same numbers and sizes would be a copy)
big[0][4], big[0][8] = 3.5, round(3.5 * 1.5 * 1.2, 3)
one = pl.analyze([('A.xlsx', parts_book('PB7001', base)), ('C.xlsx', parts_book('PB7003', big))])['insight']['PB7003']
st1 = [(a['pkg'], a['from'], a['to']) for a in one['actions'] if a.get('proven') and a['save'] > 0]
check('one part packed bigger: exactly that repack', st1 == [('C-1', '3.5 × 1.5 × 1.2', '2.1 × 1.5 × 1.2')] and not one.get('copies'), (st1, one.get('copies')))
check('part keys keep numbers, bulk families keep their family', pl.part_key('PLATFORM LEVEL 1 (GF37-A)') == 'PLATFORM LEVEL 1' != pl.part_key('PLATFORM LEVEL 3 (GF39-C)')
      and pl.part_key('3" DIA TUBE NO. BMWT 0911') == pl.part_key('3" DIA TUBE NO. BMWT 0827T'))

# ── front end: design layer, packing page, Insights, cinematic 3D ─────────────────────────────────
links = re.findall(r'<link rel="stylesheet" href="([^"?]+)', idx)
check('V1C design layer loaded last in the hub', links and [l for l in links if l not in ('bm_mobile.css', 'bm_nav_1c50.css', 'bm_phone_bar.css', 'bm_find.css', 'bm_cobalt.css')][-1] == 'bm_v1c_design.css', links[-3:])   # 1C50: the side-menu layer comes after it too   # 1C32: the phone layer (phone width only) comes after it
for page in ('web/quotation_workbench.html', 'web/invoice_verification.html', 'web/profile.html', 'web/admin.html', 'web/supplier_form.html'):
    ls = re.findall(r'<link rel="stylesheet" href="([^"?]+)', read(page))
    check(page + ' loads the V1C pages layer last', ls and [l for l in ls if not l.endswith(('bm_mobile_frame.css', 'job_analysis.css', 'jobs_1c69.css', 'jobs_1c80.css', 'bm_phone_fit.css', 'bm_cobalt.css', 'bm_cobalt_vx.css'))][-1].endswith('bm_v1c_pages.css'), ls[-2:])   # 1C69: the Jobs layer after it
css = read('web/bm_v1c_design.css')
check('design layer outranks the Atlas layer', css.count('html[data-bm-skin]:not(#v1c):not(#v1c)') > 40)
check('design layer: light and dark tokens', 'html[data-bm-skin][data-theme="light"]:not(#v1c):not(#v1c){' in css and '--v-acc:' in css)
pj, pc = read('web/packing_page.js'), read('web/packing_page.css')
check('packing tabs incl. Compare', all(t in pj for t in ("data-tab=\"shipments\"", "data-tab=\"analysis\"", "data-tab=\"load\"", "data-tab=\"compare\"", "data-tab=\"standards\"")))
check('packing: supplier colours from the validated palette', '--s1:#257de0' in pc and 'var(--s${i+1})' in pj)
check('packing: crate sizes item by item', 'Crate sizes, item by item' in pj and 'pk-bestcell' in pj)
check('packing view version', re.search(r"const V='1C\w*'", read('web/packing_view.js')) is not None)
check('packing: printed report and supplier sheets', all(k in pj for k in ('function bossReport(', 'data-boss="print"', "kind==='suppliers'", "kind==='stdsuppliers'", 'Print report'))
      and '.pk-boss{' in pc and '@page{size:A4' in pj)
G = "/^[=+\\-@\\t\\r]/.test(v)&&!/^[-+]?(\\d[\\d,]*)?(\\.\\d+)?%?$/.test(v)?\"'\"+v:v"
for f in ('web/packing_page.js', 'web/master_list.js', 'web/unit_quantity.js', 'web/quotation_workbench.js', 'web/insights_map3d.js', 'web/index.html'):
    check(f + ': CSV cells can never start an Excel formula', G in read(f), f)
check('packing: report never counts new scope as a saving', 'New scope has no earlier size, so it is never counted.' in pj)
check('Insights: nearby destinations share one pillar', 'function clusterSites(' in im and 'clusterR()' in im)
check('Insights: details for every fee line', 'function feeDetail(' in im and 'data-fdet=' in im and 'Full source trace' in im)
e3 = read('web/bm3d.js')
check('engine: shadow map, grading, vignette and grain', all(k in e3 for k in ('SH.depth=', 'SH.post=', '_shadowPass(', 'ortho(', 'vec3 grade(')))
check('engine: legacy look unchanged unless a scene opts in', 'if(uPbr<0.5)' in e3 and 'G?(G.knee?2:1):0' in e3)   # 1C88: a scene may opt into the soft knee instead of the film curve
cine = read('web/bm3d_cine.js')
check('sign-in film: logistics (factory, convoy, port, sea, arrival, site)', 'BM3D.cine={logistics' in cine and all(k in cine for k in ("title:'Factory · Subang'", "title:'Inland haulage'", "title:'Port Klang'", "title:'Ocean freight'", "title:'Destination port'", "title:'Site installation'")))
check('film: no space scene left', 'orbital' not in cine and 'ring station' not in cine.lower())
check('film: cuts between sets fade', 'cuts' in cine and 'world.cuts' in read('web/bm_login3d.js'))
check('intro film uses the same logistics film', 'B.cine?B.cine.logistics' in read('web/bm_intro.js') and 'bm3d_cine.js?v=' in idx and 'overview' in cine)
check('3D quality follows the PC (GPU tier + frame time)', all(k in e3 for k in ('_tier()', '_govern(', 'bm3d_quality', 'WEBGL_debug_renderer_info')))
check('3D: shadows only on capable PCs', "Q>=2){try{this._shadowPass(opq,Q)" in e3 and 'Q>=1&&(this.theme.vignette' in e3)
for page in ('web/index.html', 'web/invoice_verification.html', 'web/quotation_workbench.html'):
    check(page + ' shows OCR readiness', 'bm_ocr_status.js?v=' in read(page))
check('OCR status line only where pictures are read', "#invoiceView .iw-drop" in read('web/bm_ocr_status.js'))
for page in ('web/login.html', 'web/register.html', 'web/forgot-password.html'):
    check(page + ' loads the cinematic film', '/bm3d_cine.js?v=' in read(page))
check('film script is public before sign-in', "'/bm3d_cine.js'" in srv)
check('Journey stage: dusk in the dark theme, a bright day in the light theme (V1C·16)', 'W.themes.cine' in jf and 'W.themes.cineDay' in jf and "dataset.theme==='light'" in jf)
check('world: cinematic theme', 'cine:{bg:' in read('web/bm3d_world.js'))

ac = read('backend/access_control.py')
check('startup: audited fee ledger written once per change (stamp), not every start', "stamp='baseline:'" in srv and 'base=None' in srv and 'bm_migrations' in srv)
check('startup: account schema upgrade runs once, no exclusive locks on every start', "ACCESS_SCHEMA_STAMP=" in ac and 'if not done:_upgrade_schema(c)' in ac)
check('startup: lock waits time out instead of hanging', srv.count("SET LOCAL lock_timeout = '10s'") == 2 and "SET LOCAL lock_timeout = '10s'" in ac and 'The database is busy with another BoilerMech window' in srv)
check('startup: second server window is told to close the old one', 'Another BoilerMech server is already running on port' in srv and 'create_connection((' in srv)
check('startup: progress timings printed', all(k in srv for k in ("[Startup] Connecting to Supabase", "[Startup] Database ready (", "[Startup] Ready in ")))

ocs = read('web/bm_ocr_status.js')
check('OCR line is silent when OCR works (only a problem is shown)', "if(!d||ok)return['ok','']" in ocs and 'Pictures &amp; scans: ready' not in ocs and "c.style.display=h?'':'none'" in ocs)
dcss = read('web/bm_v1c_design.css')
check('dark theme is midnight slate (round 9), not black', '--v-bg:#182133' in dcss and '#050608' not in dcss.split('html[data-bm-skin][data-theme="light"]')[0])
check('sidebar: solid panel, bright labels, one highlight', 'V1C·4 · sidebar legibility' in dcss and 'font-size:14.5px!important' in dcss)
check('Insights pillars are solid (no glow, no cap, no bloom)', 'const cap=null;' in im and 'noBloom:true});m.position' in im and "bloomK:1.3,opacity:light?.55:.9" not in im)
check('film: lofted vessel with ribbed boxes', all(k in cine for k in ('function hullLoft(', 'function shipParts(', 'corr:10.5', 'const mountShip=')))
check('film: mill site with crawler crane lowering the boiler', all(k in cine for k in ('const shed=', 'function oilPalm(', 'siteLoad.position=[St[0],ly,St[2]]', 'crude-oil tank farm')))
check('film: only the set being filmed is drawn', "const showSet=n=>" in cine and "if(i!==lastI)showSet(SETS[i])" in cine)
check('engine: ribbing, sun path and fog-free sprites are opt-in', all(k in e3 for k in ('uCorr', 'm.corr||0', 'm.glitter||0', 'm.noFog?1:0')))

print(f'V1C TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
