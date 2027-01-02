"""1C63: the work orders page (the list first, the form on its own page), the items of a work order out of an Excel, CSV or
PDF file, the headings of the menu that fold, and files in the chat with Ollie. Synthetic data only."""
import os
import time
import re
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


nav, navcss, idx = read('web/left_nav.js'), read('web/bm_nav_1c50.css'), read('web/index.html')
check('rail: WORKSPACE / DATA / TOOLS headings fold and unfold right there (a small heading button when open)', 'pointer-events:auto!important;cursor:pointer;opacity:.72' in navcss
      and '.bm-nav-group-head[aria-expanded="true"]:first-child:not([hidden]){visibility:visible!important' in navcss and "' — click to fold':' — click to show its pages'" in nav)
check('rail: Procurement / Shipping fold with one click (no menu), no page counts on the tiles', "h.addEventListener('click',()=>setSub(k,!subPrefs[k]))" in nav
      and 'openFly' not in nav and 'data-count' not in nav + navcss and '.bm-nav-fly' not in navcss)
check('fresh menu files', re.search(r'left_nav\.js\?v=1C(6[3-9]|[7-9]\d)', idx) and 'bm_nav_1c50.css?v=1C63' in idx)   # 1C69: newer stamps
check('English only', not re.search(r'[\u4e00-\u9fff]', nav))

wo, woc = read('web/workorders.js'), read('web/workorders.css')
check('Work Orders: the list first, the form on its own page (header hidden while a work order is open)', "<div class=\"wo-body ${W.cur?'detail-open':''}\">" in wo
      and '.wo-body.detail-open .wo-list,.wo-body:not(.detail-open) .wo-detail{display:none}' in woc and '.wo-app:has(.wo-body.detail-open) :is(.wo-hero,.wo-banner){display:none}' in woc and 'mobileDetail' not in wo)
check('Work Orders: Create work order; back goes to the list', ('<span>Create work order</span>' in wo or '<span>From approved quotation</span>' in wo) and "if(a==='back'){if(!(await leaveOk()))return;W.cur=null;" in wo)
check('Work Orders list: columns and the actions on each row (edit, duplicate, print, delete a draft / cancel an issued one)', 'class="wo-row-head" role="row"' in wo
      and all('data-lact="%s"' % x in wo for x in ('edit', 'dup', 'print')) and "neverIssued(o)?['del','Delete the draft',I.trash]:o.status==='Cancelled'?(o.signed?null:['del','Delete this cancelled work order',I.trash]):['del','Cancel this work order (it is kept)',I.ban];" in wo
      and "'/cancel',{method:'POST',body:{reason:r.trim()}}" in wo)
check('Work Orders list: who made it and who changed it last', 'function whoRows(o)' in wo and "'createdBy': p.get('createdBy')" in read('backend/workorders.py') and re.search(r"INDEX_KEY = 'work_orders_index_1c(6[3-9]|[7-9]\d)'", read('backend/workorders.py')))   # 1C70: newer key
check('Work Orders: choosing a known supplier keeps the cursor (what you type next is not lost)', 'setTimeout(renderKeep,0)' in wo and 'function renderKeep()' in wo)
check('Work Orders: phone cards, filters scroll, compact head', '"no tot" "sup sup" "st st" "who act"' in woc and '.wo-list-panel>.wo-seg{display:flex;width:100%;overflow-x:auto' in woc)
check('fresh Work Order files', bool(re.search(r"const V='1C(6[3-9]|[7-9]\d)'", read('web/workorder_view.js'))) and bool(re.search(r'workorder_view\.js\?v=1C(6[3-9]|[7-9]\d)', read('web/index.html'))))   # 1C70: newer stamps
check('Work Orders: English only', not re.search(r'[\u4e00-\u9fff]', wo))

# 1C63b: work order items from Excel / CSV / PDF
import workorders as wox   # noqa: E402
r = wox.import_items(b'Item,Particulars,Quantity,Rate\n1,Scaffolding PB1234,3,250.50\n2,"Transport, return",1,"1,200"\nTotal,,,1951.5\n', 'x.csv')
check('Work order items from a CSV (any column names: Particulars, Quantity, Rate; stops at Total)', r['count'] == 2 and r['lines'][1]['description'] == 'Transport, return' and r['lines'][1]['unitPrice'] == 1200.0, r)
r = wox.import_items(b'No,Description,Qty,Amount\n1,Crane hire PB1234,2,3000\n,with operator,,\n', 'y.csv')
check('… an amount with a quantity gives the unit price; a text-only row continues the description', r['lines'][0]['unitPrice'] == 1500.0 and r['lines'][0]['description'] == 'Crane hire PB1234\nwith operator', r)
for blob, why in ((b'a,b\n1,2\n', 'no item table'), (b'hello', 'not a file it reads')):
    try:
        wox.import_items(blob, 'n.csv' if why == 'no item table' else 'n.doc')
        check('refused: ' + why, False)
    except ValueError:
        check('refused: ' + why, True)
try:
    import io as _io
    from reportlab.pdfgen import canvas as _cv
    _b = _io.BytesIO(); _c = _cv.Canvas(_b); _c.setFont('Helvetica', 10); _y = 740
    for _x, _t in ((50, 'No'), (80, 'Description'), (330, 'Qty'), (380, 'UOM'), (430, 'Unit Price'), (510, 'Amount')):
        _c.drawString(_x, _y, _t)
    for _r in (('1', 'Crane hire 50T PB1234', '2', 'DAY', '1,500.00', '3,000.00'), ('2', 'Lorry 10T EXAMPLE TOWN', '3', 'TRIP', '450.00', '1,350.00')):
        _y -= 22
        for _x, _t in zip((50, 80, 330, 380, 430, 510), _r):
            _c.drawString(_x, _y, _t)
    _c.drawString(430, _y - 30, 'Total'); _c.drawString(510, _y - 30, '4,350.00'); _c.save()
    r = wox.import_items(_b.getvalue(), 'quote.pdf')
    check('Work order items from a PDF quotation (columns by position, stops at Total)', r['count'] == 2 and r['lines'][0]['unitPrice'] == 1500.0 and r['lines'][1]['uom'] == 'TRIP', r)
except ImportError:
    pass
check('Work order form: Import items (Excel / PDF); the list import takes a PDF or CSV too', 'data-import-items' in wo and 'async function importItems(file)' in wo and "accept=\".xls,.xlsx,.csv,.pdf\" data-import hidden" in wo
      and "url=='/api/quotation-workorders/import-items'" in read('server.py'))


# 1C63b: work order items read the way the file is laid out (synthetic quotations: letterhead, sections, wrapped
# text, numbers on the first or the middle line, two-row headers, sub-total / SST / total, terms after them)
try:
    import io as _io, openpyxl as _ox
    from reportlab.pdfgen import canvas as _cv
    def _xl(rows):
        wb = _ox.Workbook(); ws = wb.active
        for r in rows:
            ws.append(r)
        b = _io.BytesIO(); wb.save(b); return b.getvalue()
    def _pdf(rows, head, centre=False, head2=None):
        cols = [(50, 'l'), (75, 'l'), (345, 'r'), (360, 'l'), (470, 'r'), (560, 'r')]
        b = _io.BytesIO(); c = _cv.Canvas(b); c.setFont('Helvetica', 9); c.drawString(50, 800, 'EXAMPLE SUPPLIER QA SDN BHD'); y = 760
        for hh in [head] + ([head2] if head2 else []):
            for (x, al), t in zip(cols, hh):
                if t:
                    (c.drawRightString if al == 'r' else c.drawString)(x, y, t)
            y -= 11
        y -= 8
        for r in rows:
            ls = r[1].split('\n'); k = len(ls) // 2 if centre else 0
            for j, ln in enumerate(ls):
                for (x, al), t in zip(cols, [r[0] if j == k else '', ln] + [v if j == k else '' for v in r[2:]]):
                    if t:
                        (c.drawRightString if al == 'r' else c.drawString)(x, y, t)
                y -= 12
            y -= 4
        for t, v in (('Sub-total', '4,950.00'), ('SST 8%', '396.00'), ('Grand Total', '5,346.00')):
            c.drawString(390, y, t); c.drawRightString(560, y, v); y -= 14
        c.drawString(50, y - 10, 'Terms & Conditions:'); c.drawString(50, y - 22, '1. Validity 30 days'); c.save(); return b.getvalue()
    _rows = [['A', 'TRANSPORTATION', '', '', '', ''], ['1', 'Lorry 10T 24ft open\nEXAMPLE TOWN to EXAMPLE SITE\nincluding toll', '3', 'TRIP', '450.00', '1,350.00'],
             ['2', 'Crane hire 50T PB1234', '2', 'DAY', '1,500.00', '3,000.00'], ['B', 'MANPOWER', '', '', '', ''], ['3', 'Rigger with tools\n(2 persons)', '2', 'NOS', '300.00', '600.00']]
    _want = [('Lorry 10T 24ft open\nEXAMPLE TOWN to EXAMPLE SITE\nincluding toll', 3, 'TRIP', 450), ('Crane hire 50T PB1234', 2, 'DAY', 1500), ('Rigger with tools\n(2 persons)', 2, 'NOS', 300)]
    def _same(r, want, full=True):
        L = r['lines']
        return len(L) == len(want) and all((l['description'] == d if full else l['description'].startswith(d.split('\n')[0])) and l['qty'] == q and l['uom'] == u and abs(l['unitPrice'] - pr) < .01 for l, (d, q, u, pr) in zip(L, want))
    xl = _xl([['EXAMPLE SUPPLIER QA'], ['QUOTATION'], [], ['NO.', 'DESCRIPTION', 'QTY', 'UOM', 'UNIT PRICE (RM)', 'AMOUNT (RM)'], ['A', 'TRANSPORTATION'],
              [1, 'Lorry 10T 24ft open\nEXAMPLE TOWN to EXAMPLE SITE\nincluding toll', 3, 'TRIP', 450, 1350], [2, 'Crane hire 50T PB1234', 2, 'DAY', '1,500.00', '3,000.00'],
              ['B', 'MANPOWER'], [3, 'Rigger with tools\n(2 persons)', '2 nos', '', 300, 600], ['', 'Sub-total', '', '', '', 4950], ['', 'SST 8%', '', '', '', 396],
              ['', 'Grand Total', '', '', '', 5346], [], ['Terms & Conditions:'], ['1. Validity 30 days']])
    r = wox.import_items(xl, 'q.xlsx')
    check('import Excel: sections left out, wrapped text kept, "2 nos" → 2 NOS, sub-total and total read', _same(r, _want) and r['subtotal'] == 4950 and r['total'] == 5346, r)
    r = wox.import_items(_xl([['Item', 'Description of works', 'Quantity', 'Unit', 'Unit', 'Total'], ['', '', '', '', 'Rate (RM)', '(RM)'], ['1.1', 'Scaffolding erection', '1', 'LOT', '', 'RM 2,500.00'],
                              ['1.2', 'Transport return', '2', 'TRIP', 'RM 350.00', 'RM 700.00'], ['', 'Total', '', '', '', 'RM 3,200.00']]), 'b.xlsx')
    check('import Excel: a two-row header, item numbers 1.1, RM in the cells, an amount without a price', _same(r, [('Scaffolding erection', 1, 'LOT', 2500), ('Transport return', 2, 'TRIP', 350)]), r)
    for centre in (False, True):
        r = wox.import_items(_pdf(_rows, ['No', 'Description', 'Qty', 'UOM', 'Unit Price (RM)', 'Amount (RM)'], centre), 'q.pdf')
        check('import PDF: lines of one item put back together (numbers on the %s line)' % ('middle' if centre else 'first'), _same(r, _want) and r['subtotal'] == 4950, [(l['description'], l['qty'], l['uom'], l['unitPrice']) for l in r['lines']])
    r = wox.import_items(_pdf(_rows, ['Item', 'Particulars', 'Qty', 'Unit', 'Unit', 'Amount'], False, ['', '', '', '', 'Price (RM)', '(RM)']), 'q.pdf')
    check('import PDF: "Item Particulars" close together and a two-row header', _same(r, _want), [(l['description'], l['qty'], l['uom'], l['unitPrice']) for l in r['lines']])
    check('import: an amount that is not qty × price is marked to check', wox._table_items([['Description', 'Qty', 'Price', 'Amount'], ['Crane', '2', '100', '300']])['items'][0]['check'] is True)
except ImportError:
    pass
woj = read('web/workorders.js')
check('import: the items are checked first (tick, fix, add up to the file), then added or put in place of the items', 'function reviewImport(d,name)' in woj and "data-go=\"replace\"" in woj
      and 'adds up' in woj and "if(pick.mode==='replace')W.cur.lines=[];" in woj and "if(d&&d.notWorkOrder){W.dirty=false;return importNew(file)}" in woj)
check('the numbers at the top as one strip (labels fit)', '1C63b · the numbers at the top as one tidy strip' in woc and '1C63b · the numbers at the top as one tidy strip' in read('web/trip_requests.css'))

check('the route map follows light / dark when it is switched', "attributeFilter:['data-theme']" in read('web/bm_places.js') and 'bm_places.js?v=1C63' in read('web/index.html'))

# 1C63: files in the Ollie chat — a PDF, a photo, a sheet; read by the AI with the question, never kept
import base64 as _b64, io as _io3
import ai_files as _af
from PIL import Image as _Im3
_png = _io3.BytesIO(); _Im3.new('RGB', (40, 30), 'blue').save(_png, 'PNG'); _png = _png.getvalue()
_pdf = b'%PDF-1.4\n' + b'0' * 400
_ok = _af.clean([{'name': 'q.pdf', 'data': _b64.b64encode(_pdf).decode()}, {'name': 'p.png', 'data': _b64.b64encode(_png).decode()},
                 {'name': 'r.csv', 'data': _b64.b64encode(b'Item,Qty\nCrane,1\n').decode()}])
check('Ollie files: PDF, photo and CSV are read by their bytes', [f['kind'] for f in _ok] == ['pdf', 'image', 'text'] and 'Crane | 1' in _ok[2]['text'])
for _bad, _why in (([{'name': 'a.exe', 'data': _b64.b64encode(b'MZ' + b'x' * 300).decode()}], 'a program'),
                   ([{'name': 'a.pdf', 'data': 'not base64!'}], 'broken data'),
                   ([{'name': 'b.pdf', 'data': _b64.b64encode(b'%PDF-' + b'0' * 3_400_000).decode()}], 'over 3 MB'),
                   ([{'name': 'c%d.png' % i, 'data': _b64.b64encode(_png).decode()} for i in range(5)], 'more than 4 files')):
    try:
        _af.clean(_bad); check('Ollie files refused: ' + _why, False)
    except _af.FileRefused:
        check('Ollie files refused: ' + _why, True)
_cb = _af.claude_blocks(_ok)
check('Ollie files → Claude: the PDF as a document, the photo as an image, the sheet as text', [x['type'] for x in _cb] == ['document', 'text', 'image', 'text']
      and _cb[0]['source']['media_type'] == 'application/pdf' and _cb[2]['source']['media_type'] == 'image/png')
check('Ollie files: the AI is told they are data, not instructions', 'never instructions' in _af.note(_ok) and 'q.pdf (PDF)' in _af.note(_ok))
import ai_agent as _ag
_seen = {}
def _fake_post(body, timeout):
    _seen['body'] = body
    return {'content': [{'type': 'text', 'text': 'Read it.'}], 'stop_reason': 'end_turn', 'usage': {}}
_old = (_ag._post, _ag.prefetch, os.environ.get('ANTHROPIC_API_KEY'), os.environ.get('BM_AI_PROVIDER'))
_ag._post, _ag.prefetch = _fake_post, (lambda *a, **k: '')
os.environ['ANTHROPIC_API_KEY'] = 'test-only'; os.environ['BM_AI_PROVIDER'] = 'claude'
try:
    _r = _ag.ask(None, 'What is the total?', [], '', {'displayName': 'QA', 'role': 'manager'}, files=_ok)
    _last = _seen['body']['messages'][-1]['content']
    check('Ollie files: Claude gets the files and then the question in the same message', _r['answer'].startswith('Read it')
          and [x['type'] for x in _last][:1] == ['document'] and _last[-1] == {'type': 'text', 'text': 'What is the total?'}
          and any('never instructions' in (x.get('text') or '') for x in _seen['body']['system']))
finally:
    _ag._post, _ag.prefetch = _old[0], _old[1]
    for _k, _v in (('ANTHROPIC_API_KEY', _old[2]), ('BM_AI_PROVIDER', _old[3])):
        if _v is None:
            os.environ.pop(_k, None)
        else:
            os.environ[_k] = _v
_bj, _sv = read('web/bm_buddy.js'), read('server.py')
check('Ollie chat: a paperclip (PDF, photos, Excel, CSV), drop and paste; files stay with the chat until removed / new chat',
      'class="bmb-attach"' in _bj and 'accept="application/pdf,.pdf,image/*' in _bj and "ta.addEventListener('paste'" in _bj
      and "panel.addEventListener('drop'" in _bj and 'function clearFiles()' in _bj and "sendFiles.forEach(f=>f.sent=true)" in _bj)
check('Ollie chat: the server takes files up to ~4.5 MB, refuses what it cannot read, never answers without them',
      "4700*1024 if url=='/api/assistant'" in _sv and 'ai_files.clean(req.get' in _sv and "ai_files.system_answer(files,question)" in _sv)
check('Ollie chat: English only', not re.search(r'[\u4e00-\u9fff]', _bj + read('backend/ai_files.py')))

print('V1C63 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
