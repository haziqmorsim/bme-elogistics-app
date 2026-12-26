"""1C87 · AI reading costs less and Tesseract only reads when Claude cannot (synthetic pages only — EXAMPLE CO, PB1234,
Example places): a page that says it is not an invoice is not read again by the dearer model; the AI usage log keeps
token counts only; a scanned supplier quotation is read by Claude first, Tesseract only when Claude is not used."""
import json
import os
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
import invoice_scanner as S  # noqa: E402
import ai_page_reader as A  # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


# ── 1 · a page that is not an invoice is not read again by Sonnet ────────────────────────────────────────────────
class FakeAPR:
    LAST = type('L', (), {'why': ''})()

    def __init__(self):
        self.calls = []

    def model(self, tier=1):
        return 'claude-haiku-5-5' if tier == 1 else 'claude-sonnet-5-5'

    def transcribe(self, png, tier=1):
        self.calls.append(tier)
        return 'SECOND'
    sure = staticmethod(A.sure)
    rank = staticmethod(A.rank)
    _TOTAL_LINE = A._TOTAL_LINE


QUOTE = 'EXAMPLE CO SDN BHD\nQUOTATION\nRef No : EX-001\nHaulage Example Town to Example Port   1   RM 1,2?0.00\nLoading   1   RM 300.00\nToll   1   RM 80.00\nTOTAL   RM 1,630.00'
DO = 'EXAMPLE CO\nDELIVERY ORDER\nNO : A 90001\nProject : PB1234\n1 Example cargo   3 UNIT   1,?00.00\n2 Example parts   1 UNIT   200.00\n3 Example frame   1 UNIT   350.00'
INV = 'EXAMPLE CO SDN BHD\nTAX INVOICE\nInvoice No : EX-0016\nHaulage   1,2?0.00\nTOTAL 1,250.00'
real_parse, real_tc = S.parse_page, S.table_check
try:
    S.table_check = lambda p, t, img=None, n=1, more=None: p.__setitem__('tableCheck', {'validated': False})
    S.parse_page = lambda n, t, m='': {'invoiceRef': '', 'fees': [{'netRM': None, 'description': 'Haulage'}]}
    for name, text in (('quotation', QUOTE), ('delivery order', DO)):
        apr = FakeAPR()
        check(name + ' page reads as invoice-like (would have gone to Sonnet before)', A.sure({'fees': [{'netRM': None}]}, text) != [])
        out, _t, tier, why = S._ai_settle(None, 2, {'invoiceRef': '', 'fees': [{'netRM': None}]}, text, 'png', apr)
        check('a ' + name + ' page is not read again by Sonnet', apr.calls == [] and tier == 1 and why == [] and
              'not read again' in out['ocrWarnings'][-1], (apr.calls, out.get('ocrWarnings')))
    apr = FakeAPR()
    S._ai_settle(None, 2, {'invoiceRef': '', 'fees': [{'netRM': None}]}, QUOTE, 'png', apr, True)
    check('a quotation page that is kept (supplier quotation import) is still read again when unsure', apr.calls == [2], apr.calls)
    apr = FakeAPR()
    S._ai_settle(None, 1, {'invoiceRef': '', 'fees': [{'netRM': None}]}, INV, 'png', apr)
    check('an unsure invoice page is still read again by Sonnet', apr.calls == [2], apr.calls)
    apr = FakeAPR()
    S._ai_settle(None, 1, {'invoiceRef': '', 'fees': [{'netRM': None}]}, 'TAX INVOICE / DELIVERY ORDER\nNo : EX-0017\nHaulage 1,2?0.00', 'png', apr)
    check('a page titled invoice and delivery order counts as an invoice (read again)', apr.calls == [2], apr.calls)
finally:
    S.parse_page, S.table_check = real_parse, real_tc

# ── 2 · the AI usage log: token counts only, only when switched on ───────────────────────────────────────────────
import ai_usage  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    log = os.path.join(d, 'u.jsonl')
    os.environ.pop('BM_AI_USAGE_LOG', None)
    ai_usage.note('claude-haiku-5-5', {'input_tokens': 10, 'output_tokens': 5})
    check('usage log: nothing written when not switched on', not os.path.exists(log))
    os.environ['BM_AI_USAGE_LOG'] = log
    ai_usage.note('claude-haiku-5-5', {'input_tokens': 1200, 'output_tokens': 300, 'cache_read_input_tokens': 7}, 'page_read_tier1')
    ai_usage.note('claude-sonnet-5-5', None)
    rows = [json.loads(x) for x in open(log, encoding='utf-8')]
    os.environ.pop('BM_AI_USAGE_LOG', None)
    check('usage log: one line per call with model, purpose and token counts only',
          len(rows) == 1 and rows[0]['input'] == 1200 and rows[0]['output'] == 300 and rows[0]['cacheRead'] == 7 and
          rows[0]['purpose'] == 'page_read_tier1' and set(rows[0]) == {'at', 'purpose', 'model', 'input', 'cacheRead', 'cacheWrite', 'output'}, rows)
src = (APP / 'backend' / 'ai_page_reader.py').read_text(encoding='utf-8') + (APP / 'backend' / 'ai_agent.py').read_text(encoding='utf-8')
check('usage log: hooked into both ways Claude is asked', src.count('ai_usage.note(') == 2)

# ── 3 · a scanned supplier quotation: Claude reads it first, Tesseract only when Claude is not used ──────────────────
import io  # noqa: E402
import quote_pages as QP  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

PAGE_TEXT = """EXAMPLE HAULAGE SDN BHD
QUOTATION
Ref No : EH-Q001      Date : 01/12/2026
Description   Qty   Unit   Rate (RM)   Amount (RM)
Lorry 20T Example Town to Example Port   1   Trip   1,450.00   1,450.00
Loading charge\t1\tLot\t300.00\t300.00
Total   1,750.00"""
lines = QP.text_lines(PAGE_TEXT)
check('transcript → lines: one line per printed line, columns 3+ spaces or a tab apart',
      len(lines) == 7 and [c['t'] for c in lines[4]['cells']] == ['Lorry 20T Example Town to Example Port', '1', 'Trip', '1,450.00', '1,450.00']
      and [c['t'] for c in lines[5]['cells']] == ['Loading charge', '1', 'Lot', '300.00', '300.00'], [[c['t'] for c in l['cells']] for l in lines])
check('transcript → lines: the column number is the position (as a pasted text / an Excel sheet)',
      [c['x0'] for c in lines[4]['cells']] == [0, 10, 20, 30, 40] and lines[0]['cells'][0]['t'] == 'EXAMPLE HAULAGE SDN BHD')

img = Image.new('L', (620, 300), 255)
dr = ImageDraw.Draw(img)
for i, l in enumerate(PAGE_TEXT.replace('\t', '   ').splitlines()):
    dr.text((20, 20 + i * 30), l, fill=0)
pdf_buf, png_buf = io.BytesIO(), io.BytesIO()
img.convert('RGB').save(pdf_buf, 'PDF')      # a scan: a picture, no text layer
img.save(png_buf, 'PNG')


class FakeReader:
    LAST = type('L', (), {'why': ''})()

    def __init__(self, answer):
        self.answer = answer
        self.asked = 0

    def prepare(self, page):
        return 'png'

    def transcribe(self, png, tier=1):
        self.asked += 1
        if self.answer is None:
            self.LAST.why = "this month's 1000 Claude pages are used"
        return self.answer

    def model(self, tier=1):
        return 'claude-haiku-5-5'


tess = []
real_reader, real_words, real_img_words = QP._ai_reader, QP._ocr_words, QP._ocr_image_words
try:
    QP._ocr_words = lambda page, img=None: tess.append('pdf') or []
    QP._ocr_image_words = lambda im: (tess.append('img') or [], None)
    fake = FakeReader(PAGE_TEXT)
    QP._ai_reader = lambda: fake
    out = QP.pdf_pages(pdf_buf.getvalue())
    pg = out['pages'][0]
    check('scanned PDF page: read by Claude, Tesseract not used', fake.asked == 1 and tess == [] and pg.get('aiRead') and pg['ocr']
          and pg['aiModel'] == 'claude-haiku-5-5' and len(pg['lines']) == 7 and not pg['noText'], (fake.asked, tess, pg))
    out = QP.image_pages(png_buf.getvalue(), 'quote photo.png')
    pg = out['pages'][0]
    check('photo of a quotation: read by Claude, Tesseract not used', tess == [] and pg.get('aiRead') and len(pg['lines']) == 7, (tess, pg))
    fake = FakeReader(None)
    QP._ai_reader = lambda: fake
    out = QP.pdf_pages(pdf_buf.getvalue())
    pg = out['pages'][0]
    check('Claude gives no reading (pages used up / busy): Tesseract reads that page and the reason is kept',
          tess == ['pdf'] and not pg.get('aiRead') and 'pages are used' in pg.get('aiWhy', ''), (tess, pg))
    del tess[:]
    QP.image_pages(png_buf.getvalue(), 'x.png')
    check('photo, Claude gives no reading: Tesseract reads it', tess == ['img'], tess)
    del tess[:]
    QP._ai_reader = lambda: None
    QP.pdf_pages(pdf_buf.getvalue())
    check('Claude not set up: Tesseract reads the scan as before', tess == ['pdf'], tess)
finally:
    QP._ai_reader, QP._ocr_words, QP._ocr_image_words = real_reader, real_words, real_img_words
os.environ['BM_QUOTE_AI_PAGES'] = '0'
check('BM_QUOTE_AI_PAGES=0 switches Claude reading of quotation scans off', QP._ai_reader() is None)
os.environ.pop('BM_QUOTE_AI_PAGES', None)

# ── 4 · the BoilerMech Energy logo on every printed sheet / PDF, and large enough to read top left ─────────────────
W = APP / 'web'
brand = (W / 'bm_brand.js').read_text(encoding='utf-8')
check('logo script: the logo itself (a data URL) — there the moment a sheet is printed', "var LOGO='data:image/png;base64,iVBOR" in brand and 'window.BM_LOGO=LOGO' in brand)
check('logo script: any page printed gets the logo at the top unless the sheet has its own',
      "addEventListener('beforeprint',add)" in brand and "querySelector('[data-bm-own-logo]')" in brand and '@media print{#bmPrintBrand{display:flex' in brand)
for page in ('index.html', 'quotation_workbench.html', 'quotation_packing_list.html', 'invoice_verification.html', 'supplier_form.html', 'admin.html', 'profile.html'):
    check('logo script loaded on ' + page, 'src="bm_brand.js?v=1C87"' in (W / page).read_text(encoding='utf-8'))
for f, why in (('quotation_workbench.js', 'supplier comparison'), ('packing_combine.js', 'packing steps'), ('packing_loadplan.js', 'load sheet'),
               ('packing_page.js', 'packing volume report'), ('deliveries.js', 'delivery report'), ('workorders.js', 'work order')):
    t = (W / f).read_text(encoding='utf-8')
    check('printed ' + why + ' carries the logo', 'data-bm-own-logo' in t and 'window.BM_LOGO' in t)
css = (W / 'bm_v136_design.css').read_text(encoding='utf-8')
check('top left: the whole logo in a wide tile (was 36 px wide)', 'header.topbar .logo .mark{width:74px!important;height:50px!important' in css and 'object-fit:contain' in css)
check('top left: the logo file (sharp, no white margin), not a small copy', 'class="boiler-logo" alt="BoilerMech Energy" src="/boilermech_energy_logo.png"' in (W / 'index.html').read_text(encoding='utf-8'))
check('home screen tile shows the whole logo too (larger since 1C96)', '#bmIntro .bmi-brand .tile{width:100px;height:68px' in (W / 'bm_intro.css').read_text(encoding='utf-8'))

# ── 5 · every Excel file carries the logo, and printed documents have no coloured bands ───────────────────────────
import io as _io, zipfile as _zf, re as _re  # noqa: E402
import xlsx_brand  # noqa: E402
import quotation_excel_export as QX  # noqa: E402
import quotation_portal as QP2  # noqa: E402


def _xl(blob):
    z = _zf.ZipFile(_io.BytesIO(blob))
    styles = z.read('xl/styles.xml').decode('utf-8-sig')
    dark = [c for c in _re.findall(r'fgColor rgb="FF([0-9A-F]{6})"', styles) if c not in ('FFFFFF',)]
    return z.namelist(), dark


job = {'quotationNumber': 'J2612-1', 'meta': {'project': 'PB1234', 'customer': 'EXAMPLE CO'},
       'suppliers': [{'id': 'a', 'name': 'Example Haulage'}, {'id': 'b', 'name': 'Sample Freight'}],
       'sections': [{'id': 's', 'name': 'Lorry transport', 'rows': [{'id': 'r', 'name': 'Lorry 20T', 'bids': {'a': {'rate': '1450', 'qty': '1', 'uom': 'TRIP'}}}]}]}
names, dark = _xl(QX.make_excel(job))
check('job Excel: the logo picture is in it', 'xl/media/bm_logo.png' in names and 'xl/drawings/drawing1.xml' in names, names)
check('job Excel: no coloured band (no dark fill)', not dark, dark)
names, dark = _xl(QP2.draft_xlsx_bytes({'supplier': 'Example Haulage', 'project': 'PB1234', 'lines': [{'description': 'Haulage', 'quantity': 1, 'unitPrice': 100}]}))
check('supplier draft Excel: logo, no coloured band', 'xl/media/bm_logo.png' in names and not dark, (names, dark))
src = (APP / 'backend' / 'quotation_portal.py').read_text(encoding='utf-8')
check('supplier quotation / comparison Excel: logo added, heading style without a fill', 'xlsx_brand.add_logo(out.getvalue()' in src and 'fgColor rgb="FF15465B"' not in src)
names, dark = _xl((W / 'BoilerMech_Blank_Supplier_Quotation.xlsx').read_bytes())
check('blank supplier template: logo on both sheets, no coloured bands', sum(1 for n in names if _re.fullmatch(r'xl/drawings/drawing\d+\.xml', n)) == 2 and not dark, (names, dark))
# add_logo on a plain workbook: a picture Excel and openpyxl read, nothing else changed
from openpyxl import Workbook, load_workbook  # noqa: E402
wb = Workbook(); wb.active['A1'] = 'EXAMPLE'; b = _io.BytesIO(); wb.save(b)
out = xlsx_brand.add_logo(b.getvalue(), {1: (2, 0, 40)})
wb2 = load_workbook(_io.BytesIO(out))
check('add_logo: one picture on the sheet, the cells as they were', len(wb2.active._images) == 1 and wb2.active['A1'].value == 'EXAMPLE')
check('add_logo: a sheet that already has a picture is left alone', xlsx_brand.add_logo(out, {1: (2, 0, 40)}) == out)
dl = (W / 'deliveries.js').read_text(encoding='utf-8'); pr = (W / 'packing_page.js').read_text(encoding='utf-8'); ls = (W / 'packing_loadplan.js').read_text(encoding='utf-8')
check('delivery report prints in black and white', '@media print{.pill{background:#fff!important' in dl)
check('packing volume report prints in greys', 'i.cur{background:#3a3a3a!important}' in pr)
check('load sheet prints without coloured blocks', "const col=()=>'#ffffff'" in ls and '.lp-st rect{fill:#fff!important' in ls)
check('printed comparison: no job bar above the logo', 'html:not(#j80):not(#j81):not(#j87) body #quoteEditor .editor-head{display:none!important}' in (W / 'quotation_workbench.css').read_text(encoding='utf-8'))

# ── 6 · printed tables have their lines; Quote records compare a route beside its validity ─────────────────────────
from openpyxl import load_workbook as _lw  # noqa: E402
_ws = _lw(_io.BytesIO(QX.make_excel(job))).active
_hdr = [c for c in _ws[12]][:5]
check('job Excel: the comparison cells are boxed (lines on every side)', all(_ws.cell(13, c).border.left.style == 'thin' and _ws.cell(13, c).border.bottom.style for c in (1, 6, 7, 10)),
      [(_ws.cell(13, c).border.left.style, _ws.cell(13, c).border.bottom.style) for c in (1, 6, 7, 10)])
check('job Excel: the gutter between two suppliers stays open', _ws.cell(13, 11).border.left.style is None)
_pz = _zf.ZipFile(_io.BytesIO(QP2.draft_xlsx_bytes({'supplier': 'Example Haulage', 'lines': [{'description': 'Haulage', 'quantity': 1, 'unitPrice': 100}]})))
check('supplier draft Excel: fee table boxed', 'thin' in _pz.read('xl/styles.xml').decode())
check('supplier quotation Excel: data cells boxed', '<xf numFmtId="0" fontId="0" fillId="0" borderId="2" xfId="0" applyBorder="1"/>' in src)
br = (W / 'bm_brand.js').read_text(encoding='utf-8')
check('every printed page: tables with lines', "tg.id='bmPrintTables'" in br and 'th,td{border:1px solid #9aabb6!important}' in br)
for f in ('packing_loadplan.js', 'packing_combine.js', 'packing_page.js'):
    check('printed sheet with table lines: ' + f, 'border:1px solid #9aabb6' in (W / f).read_text(encoding='utf-8'))
qr = (W / 'quote_records.js').read_text(encoding='utf-8')
check('Quote records: Compare quotations (redone, asked) — the analysis first, graph left, validity right, the compare list going down',
      'function compareBoardHtml(X)' in qr and 'compareBoardHtml(X)}' in qr and '${head}${sumHtml}${pager}<div class="qr-cx-top${side ? \' beside\' : \'\'}">${chart}${side ? `<div class="qr-cx-side">${valid}${table}</div>` : valid}</div>${side ? \'\' : table}' in qr
      and 'calc.estimate(y, cargo)' in qr and 'Valid until</th>' in qr and 'Total incl. SST' in qr)
check('Quote records: a route split into like-for-like comparisons (lorry sizes, containers, barge, LCL)',
      'function cxGroups(g)' in qr and 'function kindOf(x)' in qr and 'function eqKey(text)' in qr and "'data-qcxgrp'" in qr and 'By equipment' in qr)
qcss = (W / 'quote_records.css').read_text(encoding='utf-8')
check('Quote records: the compare list fits a phone screen (up and down only)', '@media (max-width:640px){\n  .qr-app .qr-cx-wrap{width:100%;overflow-x:visible}' in qcss
      and 'html body .qr-app table.qr-cx-t{width:100%!important;min-width:0!important;table-layout:fixed}' in qcss)
check('Quote records: the graph on the left is the price history — each supplier a step line, earlier (replaced) quotations as hollow dots, today marked',
      'function phSeries(cols, cargo, order)' in qr and 'function priceChartHtml(cols, cargo, order)' in qr and "(y.history || []).filter(h => h && typeof h === 'object' && Array.isArray(h.lines))" in qr
      and 'UI.prices(ser,' in qr and all(k in (W / 'quote_data_ui.js').read_text(encoding='utf-8') for k in ('class="dot${p.was ? \' was\' : \'\'}"', 'class="now"', "host.addEventListener('mouseover'")) and '.qr-ph-plot .dot.was circle:not(.hit)' in (W / 'quote_data_ui.css').read_text(encoding='utf-8'))   # 1D20: one chart for both tabs
check('Quote records: the figures before an edit are shown with the quotation', 'function editsHtml(x)' in qr and '${editsHtml(x)}' in qr)
qsrc = (APP / 'backend' / 'quote_records.py').read_text(encoding='utf-8')
check('nothing overwritten is lost: every earlier quotation kept (500), and an edit that changes the rates or the validity keeps the figures before it',
      'MAX_HISTORY = 500' in qsrc and "rec['edits'] = [snap]" in qsrc and "'editedAt': now" in qsrc)
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quote_records as Q7
    _u = {'id': 1, 'displayName': 'Admin QA', 'role': 'admin', 'username': 'admin@boilermech.test'}
    _d = {'supplier': 'Example Haulage 87', 'origin': 'EXAMPLE SITE 87', 'destination': 'EXAMPLE PORT 87', 'quoteRef': 'EH87-1', 'validFrom': '2026-01-01', 'validUntil': '2026-06-30',
          'lines': [{'type': 'Lorry 10T', 'rate': 900, 'uom': 'TRIP'}]}
    _r = Q7.save(_d, _u)
    _r2 = Q7.save({**_d, 'id': _r['id'], 'lines': [{'type': 'Lorry 10T', 'rate': 950, 'uom': 'TRIP'}]}, _u)
    check('an edit that changes a rate keeps the figures before it', len(_r2.get('edits') or []) == 1 and _r2['edits'][0]['lines'][0]['rate'] == 900 and _r2['edits'][0]['editedBy'], _r2.get('edits'))
    _r3 = Q7.save({**_d, 'id': _r['id'], 'lines': [{'type': 'Lorry 10T', 'rate': 950, 'uom': 'TRIP'}], 'notes': 'only a note'}, _u)
    check('an edit of a note only adds nothing', len(_r3.get('edits') or []) == 1, _r3.get('edits'))
    for _i in range(25):
        _r4 = Q7.replace(_r['id'], {**_d, 'quoteRef': 'EH87-%d' % (_i + 2), 'lines': [{'type': 'Lorry 10T', 'rate': 1000 + _i, 'uom': 'TRIP'}]}, 'New rates %d' % _i, _u)
    check('every earlier quotation is kept (25 replacements, none dropped)', len(_r4.get('history') or []) == 25 and _r4['history'][-1]['lines'][0]['rate'] == 950 and len(_r4.get('edits') or []) == 1,
          (len(_r4.get('history') or []), len(_r4.get('edits') or [])))
check('Request page files load as this version', "const V='1C87',B='';" in (W / 'request_view.js').read_text(encoding='utf-8'))

# ── 7 · Insights map: a route line goes to the column it is about; the chosen column's line stands out ──────────────
im = (W / 'insights_map3d.js').read_text(encoding='utf-8')
check('Insights: one route line per column, ending where the column stands', 'function buildRoutes(cl)' in im and 'buildRoutes(cl);' in im and 'const p=c.p;' in im)
check('Insights: the line of the column pointed at stays bright, the others fade', "m.userData={route:c.key}" in im and 'st.siteCol.get(f)' in im)
check('Insights: the world view takes in every place (no line runs off the screen)', 'the world view takes in every place' in im)

# ── 8 · a new deployment is seen at once: every screen's files by their content; the app copy checks for updates ──
_srv = (APP / 'server.py').read_text(encoding='utf-8')
_a, _b = _srv.index('_ASSET_HASHES={}'), _srv.index('_SW_BUILD=')
import re as _re, hashlib as _hl  # noqa: E402
_ns = {'re': _re, 'hashlib': _hl, 'Path': Path, 'json': json}
exec(_srv[_a:_b], _ns)
with tempfile.TemporaryDirectory() as _d:
    _w = Path(_d)
    (_w / 'request_view.js').write_text("const Q=f=>'';['quote_records.css','quote_records.js','bm_lorry.js?v=1C83']", encoding='utf-8')
    for _n, _t in (('quote_records.js', 'a'), ('quote_records.css', 'b'), ('bm_lorry.js', 'c')):
        (_w / _n).write_text(_t, encoding='utf-8')
    _h = _ns['hash_asset_refs']('<html><head></head><body><script src="request_view.js?v=1C87"></script></body></html>', _d)
    _m = json.loads(_re.search(r'window\.BM_AH=(\{.*?\});', _h).group(1))
    check('the page carries the content of every file its screens load (quote_records.js, its css, bm_lorry.js)',
          set(_m) == {'quote_records.js', 'quote_records.css', 'bm_lorry.js'} and _m['quote_records.js'] == _hl.md5(b'a').hexdigest()[:8], _m)
    check('the loader itself keeps its own hashed name', 'request_view.js?v=1C87.h' in _h)
    (_w / 'quote_records.js').write_text('changed', encoding='utf-8')
    _m2 = json.loads(_re.search(r'window\.BM_AH=(\{.*?\});', _ns['hash_asset_refs']('<head></head><script src="request_view.js"></script>', _d)).group(1))
    check('a changed file gets a new name at once (no old screen after an update)', _m2['quote_records.js'] != _m['quote_records.js'] and _m2['bm_lorry.js'] == _m['bm_lorry.js'])
    check('a page with no screen loader is left as it was', 'BM_AH' not in _ns['hash_asset_refs']('<head></head><script src="other.js"></script>', _d))
for _f in ('request_view.js', 'packing_view.js', 'delivery_view.js', 'workorder_view.js', 'lorry_view.js'):
    _t = (W / _f).read_text(encoding='utf-8')
    check('screen files loaded by their content: ' + _f, "window.BM_AH&&window.BM_AH[f]" in _t and _f in _srv[_srv.index('_DYN_LOADERS='):_srv.index('_DYN_NAMES=')]
          and not _re.search(r"'[\w.-]+\.(?:js|css)\?v='\+V", _t))
_sw = (W / 'sw.js').read_text(encoding='utf-8')
check('the app copy asks the server again (not the browser) for a file without its content in the name', "new Request(req, { cache: 'no-cache' })" in _sw)
_pwa = (W / 'bm_pwa.js').read_text(encoding='utf-8')
check('the app copy looks for an update on every page open, when the page comes back and every 30 minutes',
      'reg.update()' in _pwa and "visibilitychange" in _pwa and 'setInterval(check,30*60000)' in _pwa)

# ── 9 · nothing follows the mouse (asked: the light under the pointer, tilting cards and the moving hero made the screen swim) ──
_d164 = (W / 'bm_v164_design.js').read_text(encoding='utf-8')
_idx = (W / 'index.html').read_text(encoding='utf-8')
check('no light follows the mouse over the panels', 'pointermove' not in _d164 and "setProperty('--mx'" not in _d164
      and all('--a-spot:rgba' not in (W / f).read_text(encoding='utf-8') for f in ('bm_v164_design.css', 'bm_v1c_design.css')))
_tilt = _idx[_idx.index('<script id="bm-v132d-tilt">'):]
_tilt = _tilt[:_tilt.index('</script>')]
check('no tilting cards or moving hero', 'pointermove' not in _tilt and "setProperty('--rx'" not in _idx and '#timelineShell .fee-card.jx-card:hover::after{opacity:0}' in _idx)

# ── 10 · on a phone: only up and down, nothing pinned, nothing out of its box (asked) ──
_pf, _pfc = (W / 'bm_phone_fit.js').read_text(encoding='utf-8'), (W / 'bm_phone_fit.css').read_text(encoding='utf-8')
for _f in ('index.html', 'quotation_workbench.html', 'invoice_verification.html', 'quotation_packing_list.html', 'supplier_form.html', 'admin.html', 'profile.html'):
    _h = (W / _f).read_text(encoding='utf-8')
    check('phone layer on ' + _f, 'bm_phone_fit.js?v=' in _h and 'bm_phone_fit.css?v=' in _h and _h.index('bm_phone_fit.css') < _h.lower().index('</head>'))
check('a table wider than the phone becomes cards with each column name (headers with colspans put together)',
      'function names(t)' in _pf and "t.classList.add('bm-stack')" in _pf and "setAttribute('data-bm-label', l)" in _pf and "matchMedia('(max-width: 640px)')" in _pf
      and 'content:attr(data-bm-label)' in _pfc and 'table.bm-stack:not(#a):not(#b)>thead' in _pfc)
check('nothing pinned in a stacked table; rows of steps / tabs wrap; the Journey stages one under the other',
      'position:static!important' in _pfc and '.workflow-steps:not(#a){grid-template-columns:repeat(2,minmax(0,1fr))!important' in _pfc
      and '#lanes.timeline-grid{grid-template-columns:minmax(0,1fr)!important' in _pfc and '.bmf-rail:not(#a){display:none!important}' in _pfc)
_qw, _j80 = (W / 'quotation_workbench.js').read_text(encoding='utf-8'), (W / 'jobs_1c80.css').read_text(encoding='utf-8')
check('the job worksheet on a phone: one supplier at a time, Previous / Next supplier step through them',
      '(function phoneOne(){' in _qw and 'window.QXPhoneOne' in _qw and 'if(window.QXPhoneOne&&window.QXPhoneOne.on())return window.QXPhoneOne.step(step);' in _qw
      and ':not(.qx-s${N}){display:none!important}' in _qw and "tbody td.rate::before{content:'Cost / UOM'}" in _j80)
_qc = (W / 'quote_records.css').read_text(encoding='utf-8')
check('the compare list: a fee kind name wraps inside its cell', 'th.qr-cx-k{white-space:normal!important;overflow-wrap:anywhere' in _qc)
check('job grid: the small buttons under an amount wrap inside the cell', 'td.amount .qi-in{white-space:normal;max-width:100%;overflow-wrap:anywhere' in (W / 'jobs_1c69.css').read_text(encoding='utf-8'))

check('nothing stays put while the page scrolls, on a computer too: every pinning style answered by a later rule (cells plain, others move with the page)',
      'function unpin()' in _pf and "/sticky/.test(r.style.position || '')" in _pf and ':is(${s}):is(th,td,tr,thead,tbody,tfoot){position:static!important}' in _pf
      and "st.id = 'bmUnpin'" in _pf and 'document.head.appendChild(st)' in _pf)
check('the job sheet no longer says its fee column stays put', 'Fee descriptions stay visible' not in (W / 'quotation_workbench.html').read_text(encoding='utf-8'))

if __name__ == '__main__':
    print('test_v1c87: %d passed, %d failed' % (P, F))
    sys.exit(1 if F else 0)
