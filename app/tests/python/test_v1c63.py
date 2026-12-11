"""1C63: the photo / document list of a delivery by stage, changed per delivery (delete, add, rename, move, needed or
not) or made the standard list by a manager; files of any kind on any item; who added each file, wrote each time,
created and last changed each delivery. Synthetic data only; the database part runs only on the test database."""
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


import deliveries as dl   # noqa: E402

# ── the list ───────────────────────────────────────────────────────────────────────────────────────────────────
st = dl.DEFAULT_STEPS
check('built-in list by stage: Documents at Planned, the old items where they belong', st[0]['key'] == 'docs' and st[0]['stage'] == 'Planned'
      and {x['key']: x['stage'] for x in st}['pod'] == 'Delivered' and {x['key']: x['stage'] for x in st}['front'] == 'Loaded')
check('old deliveries keep their keys (photos stay where they are)', {x['key'] for x in st} >= dl.STEP_KEYS)
check('without a list of its own a delivery uses the built-in one', dl.steps_of({}) is dl.DEFAULT_STEPS)
check('the photo count follows the list', dl.checklist({'photos': []})['total'] == 8
      and dl.checklist({'steps': [{'key': 'c_x1', 'label': 'Cargo', 'required': True, 'stage': 'Loaded'}], 'photos': [{'step': 'c_x1'}]}) == {'done': 1, 'total': 1, 'missing': []})
for bad, why in (([], 'empty'), ([{'key': 'A B', 'label': 'x'}], 'bad key'), ([{'key': 'a', 'label': ''}], 'no name'),
                 ([{'key': 'a', 'label': 'x'}, {'key': 'a', 'label': 'y'}], 'same key twice'), ([{'key': 'k%d' % i, 'label': 'x'} for i in range(41)], 'too many')):
    try:
        dl._clean_steps(bad)
        check('refused: ' + why, False)
    except ValueError:
        check('refused: ' + why, True)
c = dl._clean_steps([{'key': 'c_ab', 'label': '  Cargo on the lorry ', 'stage': 'Somewhere', 'required': 1, 'x': 'y'}])
check('an item is cleaned (unknown stage → Any time, extra fields dropped)', c == [{'key': 'c_ab', 'label': 'Cargo on the lorry', 'hint': '', 'required': True, 'stage': 'Any time'}], c)
n = dl._normalise({'steps': [{'key': 'arrival', 'label': 'Lorry', 'stage': 'At factory', 'required': True}]},
                  {'photos': [{'id': '1', 'step': 'pod'}, {'id': '2', 'step': 'arrival'}], 'stepNotes': {'pod': {'text': 'Signed'}}})
check('nothing is lost: files of a deleted item move to Other (added back), with where they came from',
      [p['step'] for p in n['photos']] == ['other', 'arrival'] and n['photos'][0]['fromStep'] == 'pod' and n['steps'][-1]['key'] == 'other', n['photos'])
check('… and its note too', n['stepNotes'].get('other', {}).get('text') == 'Signed DO / POD: Signed', n['stepNotes'])
check('back to the standard list with null', 'steps' not in dl._normalise({'steps': None}, {'steps': [{'key': 'a', 'label': 'A', 'stage': 'Planned'}]}))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    d = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'times': {'arrived': '2026-12-01T08:00'}}, usr)
    check('who wrote each time is kept', d['timesBy']['arrived']['by'] == 'User QA', d.get('timesBy'))
    own = [{'key': 'arrival', 'label': 'Lorry', 'required': True, 'stage': 'At factory'}, {'key': 'c_cargo', 'label': 'Cargo on the lorry', 'required': True, 'stage': 'Loaded'}]
    d2 = dl.save({'id': d['id'], 'updatedAt': d['updatedAt'], 'steps': own}, mgr)
    check('a list of its own, saved', [x['key'] for x in d2['steps']] == ['arrival', 'c_cargo'] and d2['checklist']['total'] == 2 if 'checklist' in d2 else [x['key'] for x in d2['steps']] == ['arrival', 'c_cargo'])
    check('history: photo list changed', d2['history'][-1]['what'] == 'Photo list changed', d2['history'][-1])
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (400, 200), 'white').save(buf, 'PDF')
    r = dl.add_photo(d['id'], buf.getvalue(), 'c_cargo', 'cargo.pdf', '', '', usr)
    check('a PDF on your own item; who added it kept', r['photo']['type'] == 'application/pdf' and r['photo']['by'] == 'User QA')
    try:
        dl.add_photo(d['id'], buf.getvalue(), 'pod', 'x.pdf', '', '', usr)
        check('a file for an item no longer on the list is refused', False)
    except ValueError:
        check('a file for an item no longer on the list is refused', True)
    s = [x for x in dl.list_deliveries() if x['id'] == d['id']][0]
    check('the list says who created and who changed it last', s['createdBy'] == 'User QA' and s['updatedBy'] == 'User QA' and s['createdAt'] and s['lastChange'] == 'Photo added', s)
    try:
        dl.set_team_steps(own, usr)
        check('only a manager or an admin sets the standard list', False)
    except PermissionError:
        check('only a manager or an admin sets the standard list', True)
    check('a manager sets the standard list', dl.set_team_steps(own, mgr) == dl._clean_steps(own))
    n2 = dl.save({'from': 'EXAMPLE TOWN'}, usr)
    check('new deliveries start with the standard list', [x['key'] for x in n2['steps']] == ['arrival', 'c_cargo'])
    check('the page is told the standard list', dl.options()['teamSteps'] == dl._clean_steps(own) and dl.options()['steps'] == dl._clean_steps(own))
    check('back to the built-in list', dl.set_team_steps(None, mgr) is None and dl.options()['steps'] == dl.DEFAULT_STEPS)
    for x in (d, n2):
        try:
            dl.delete(x['id'], mgr)
        except Exception:   # noqa: BLE001 — one has a file: it stays (Cancelled rule)
            pass

# ── the page ───────────────────────────────────────────────────────────────────────────────────────────────────
dj, dc = read('web/deliveries.js'), read('web/deliveries.css')
check('the files by stage, the stage it is in marked', 'const STAGE_NAMES=' in dj and "st===curStage?' now'" in dj)
check('every item takes photos or a PDF (PNG, JPG, HEIC… or PDF — any proof)', 'accept="image/*,application/pdf,.pdf,.png,.jpg,.jpeg,.webp,.heic,.heif" multiple' in dj and 'capture="environment"' in dj and "canPdf" not in dj)
check('who added each file, wrote each time, created and changed the delivery', 'class="dl-by"' in dj and 'function whoTime' in dj and 'function whoLine' in dj and 'class="dl-who"' in dj)
check('a stage in the progress opens its files (mouse and keyboard)', 'data-stage-go=' in dj and 'function goStage' in dj and "(e.key==='Enter'||e.key===' ')){e.preventDefault();goStage" in dj)
check('customise: delete (asks when it has files), add, rename, what to take, stage, needed, move', all(x in dj for x in (
      'data-le-del=', 'data-le-add=', 'data-le-f="label"', 'data-le-f="hint"', 'data-le-f="stage"', 'data-le-f="required"', 'data-le-up=', 'data-le-down='))
      and 'will move to “Other”' in dj)
check('the list is saved with the rest of the form (nothing typed is lost)', "const before=d.steps;d.steps=L;" in dj and 'if(d.steps&&d.steps.length)body.steps=d.steps;' in dj)
check('a manager can make it the standard list; anyone can load the standard list', "'/api/deliveries/steps'" in dj and 'canStandard()' in dj and 'data-act="list-reset"' in dj)
check('leaving with the list open asks', "title:'Leave without saving the list?'" in dj)
check('new deliveries: the address shows the new one', "history.replaceState(null,'','#delivery/'+state.cur.id)" in dj)
check('the list download says who', "['Created by','createdBy']" in dj and "['Last change by','updatedBy']" in dj)
check('phone: the list editing fits (16 px fields, Save at hand)', '.dl-le-fields input{font-size:16px}' in dc and '.dl-le-foot{bottom:calc(var(--bm-tabbar-h' in dc)
check('the standard list endpoint (managers / admins; 403 otherwise)', "url=='/api/deliveries/steps'" in read('server.py') and 'except PermissionError as exc:return self.respond(403' in read('server.py'))
check('fresh files', bool(re.search(r"const V='1C(6[3-9]|[7-9]\d)'", read('web/delivery_view.js'))) and bool(re.search(r'delivery_view\.js\?v=1C(6[3-9]|[7-9]\d)', read('web/index.html'))))   # 1C66: or later
check('no invalid font shorthand', not re.search(r'font:[^;{}]*\binherit\s*[;}]', dc.split('1C63')[-1].replace('font:inherit', '')))
nav, navcss, idx = read('web/left_nav.js'), read('web/bm_nav_1c50.css'), read('web/index.html')
check('rail: WORKSPACE / DATA / TOOLS headings fold and unfold right there (a small heading button when open)', 'pointer-events:auto!important;cursor:pointer;opacity:.72' in navcss
      and '.bm-nav-group-head[aria-expanded="true"]:first-child:not([hidden]){visibility:visible!important' in navcss and "' — click to fold':' — click to show its pages'" in nav)
check('rail: Procurement / Shipping fold with one click (no menu), no page counts on the tiles', "h.addEventListener('click',()=>setSub(k,!subPrefs[k]))" in nav
      and 'openFly' not in nav and 'data-count' not in nav + navcss and '.bm-nav-fly' not in navcss)
check('fresh menu files', re.search(r'left_nav\.js\?v=1C(6[3-9]|[7-9]\d)', idx) and 'bm_nav_1c50.css?v=1C63' in idx)   # 1C69: newer stamps
check('English only', not re.search(r'[\u4e00-\u9fff]', dj + nav))

wo, woc = read('web/workorders.js'), read('web/workorders.css')
check('Work Orders: the list first, the form on its own page (header hidden while a work order is open)', "<div class=\"wo-body ${W.cur?'detail-open':''}\">" in wo
      and '.wo-body.detail-open .wo-list,.wo-body:not(.detail-open) .wo-detail{display:none}' in woc and '.wo-app:has(.wo-body.detail-open) :is(.wo-hero,.wo-banner){display:none}' in woc and 'mobileDetail' not in wo)
check('Work Orders: Create work order; back goes to the list', ('<span>Create work order</span>' in wo or '<span>From approved quotation</span>' in wo) and "if(a==='back'){if(!(await leaveOk()))return;W.cur=null;" in wo)
check('Work Orders list: columns and the actions on each row (edit, duplicate, print, delete a draft / cancel an issued one)', 'class="wo-row-head" role="row"' in wo
      and all('data-lact="%s"' % x in wo for x in ('edit', 'dup', 'print')) and "neverIssued(o)?['del','Delete the draft',I.trash]:o.status!=='Cancelled'?['del','Cancel this work order (it is kept)',I.ban]:null" in wo
      and "'/cancel',{method:'POST',body:{reason:r.trim()}}" in wo)
check('Work Orders list: who made it and who changed it last', 'function whoRows(o)' in wo and "'createdBy': p.get('createdBy')" in read('backend/workorders.py') and re.search(r"INDEX_KEY = 'work_orders_index_1c(6[3-9]|[7-9]\d)'", read('backend/workorders.py')))   # 1C70: newer key
check('Work Orders: choosing a known supplier keeps the cursor (what you type next is not lost)', 'setTimeout(renderKeep,0)' in wo and 'function renderKeep()' in wo)
check('Work Orders: phone cards, filters scroll, compact head', '"no tot" "sup sup" "st st" "who act"' in woc and '.wo-list-panel>.wo-seg{display:flex;width:100%;overflow-x:auto' in woc)
check('fresh Work Order files', bool(re.search(r"const V='1C(6[3-9]|[7-9]\d)'", read('web/workorder_view.js'))) and bool(re.search(r'workorder_view\.js\?v=1C(6[3-9]|[7-9]\d)', read('web/index.html'))))   # 1C70: newer stamps
check('Work Orders: English only', not re.search(r'[\u4e00-\u9fff]', wo))

# 1C63b: Now keeps where it was pressed; the list has a Last change column; work order items from Excel / CSV / PDF
check('Now: the place is cleaned (lat / lon / accuracy) or a note', dl._time_loc({'lat': '3.1', 'lon': 101.7, 'acc': 12.4}) == {'how': 'now', 'loc': {'lat': 3.1, 'lon': 101.7, 'acc': 12}}
      and dl._time_loc({'lat': 95, 'lon': 1, 'note': 'Location not shared'}) == {'how': 'now', 'locNote': 'Location not shared'} and dl._time_loc({'lat': 'x'}) is None and dl._time_loc(None) is None)
check('Now: the page asks where (with a time limit) and shows it by the time, with a map link', 'function whereNow()' in dj and 'enableHighAccuracy:true,timeout:7000' in dj
      and 'https://www.google.com/maps?q=' in dj and 'body.timesLoc=tl' in dj and "b.how==='now'?'Now · '" in dj)
check('Deliveries list: a Last change column', '<span role="columnheader">Last change</span>' in dj and '<span class="c-who" role="cell">' in dj and '"who who"' in dc)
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

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    m_ = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager'}
    u_ = {'id': 2, 'displayName': 'User QA', 'role': 'user'}
    try:
        dl.set_number_prefix('QA-DL', u_)
        check('numbering: only a manager or an admin changes it', False)
    except PermissionError:
        check('numbering: only a manager or an admin changes it', True)
    r_ = dl.set_number_prefix('qa-dl', m_)
    a_ = dl.save({'from': 'EXAMPLE TOWN'}, u_); b_ = dl.save({'from': 'EXAMPLE TOWN'}, u_)
    check('numbering: your prefix, the number after the dash runs on', r_['prefix'] == 'QA-DL' and a_['no'] == r_['nextNumber'] and int(b_['no'].split('-')[-1]) == int(a_['no'].split('-')[-1]) + 1, (r_, a_['no'], b_['no']))
    check('numbering: back to DL{YY}{MM}', dl.set_number_prefix(None, m_)['prefix'] == 'DL{YY}{MM}' and re.fullmatch(r'DL\d{4}-\d{3}', dl.options()['nextNumber']))
    for x_ in (a_, b_):
        dl.delete(x_['id'], m_)
for bad_ in ('', 'A B?', 'X-', 'TOO-LONG-PREFIX-FOR-NUMBERS'):
    try:
        dl.clean_prefix(bad_)
        check('numbering refused: ' + bad_, False)
    except ValueError:
        check('numbering refused: ' + bad_, True)
check('numbering: {YY} {MM} {YYYY} kept', dl.clean_prefix('bm{yyyy}-{mm}') == 'BM{YYYY}-{MM}')
check('numbering: a dialog with a preview; the new delivery says its number', 'function numberDialog()' in dj and "post('/api/deliveries/numbering'" in dj and 'Number when saved:' in dj
      and "url=='/api/deliveries/numbering'" in read('server.py'))
check('report: BoilerMech logo, route, blocks, timeline (who / where), signatures, no browser header', 'boilermech_energy_logo.png' in dj and '@page{size:A4;margin:0}' in dj and 'class="tl"' in dj and '<b>Received at site</b>' in dj)
check('colour: Deliveries, Work Orders and Request have their own colours (light and dark)', '1C63 · colour: Deliveries' in dc and '1C63 · colour: Work Orders' in woc and '1C63 · colour: Request' in read('web/trip_requests.css')
      and bool(re.search(r"const V='1C(6[3-9]|[7-9]\d)'", read('web/request_view.js'))) and bool(re.search(r'request_view\.js\?v=1C(6[3-9]|[7-9]\d)', read('web/index.html'))))   # 1C70: newer stamps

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
check('Deliveries list: the actions always stay on screen (columns step aside as it narrows)', 'container-name:dllist' in dc and '@container dllist (max-width:780px)' in dc)
check('Now without a location: tried again the ordinary way, or the place is picked', 'enableHighAccuracy:false,timeout:11000' in dj and 'function placeDialog(k)' in dj and "e['locBy'], e['locAt'] = who, now" in read('backend/deliveries.py'))
check('the numbers at the top as one strip (labels fit)', '1C63b · the numbers at the top as one tidy strip' in woc and '1C63b · the numbers at the top as one tidy strip' in read('web/trip_requests.css'))

# 1C63: the driver link — one delivery's photos and times, no account, nothing else; stopped by the office or by itself
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import io as _io2, json as _json
    from PIL import Image as _Im
    m_ = {'id': 3, 'displayName': 'Manager QA', 'role': 'manager'}
    d_ = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'cargo': 'SECRET CARGO QA', 'notes': 'INTERNAL QA', 'links': {'doNo': 'DO-EX-0001', 'projectNo': 'PB1234'},
                  'vehicle': {'plate': 'WXY 1234', 'driver': 'Driver QA', 'phone': '012-000 0000', 'haulier': 'HAULIER QA'}, 'times': {'departed': '2026-12-08T11:00'}}, m_)
    r_ = dl.driver_link_make(d_['id'], m_, 'Driver QA', 7, True)
    tok = r_['token']
    DEV = 'q' * 43
    check('driver link: a long random key; only its fingerprint is kept', len(tok) >= 40 and tok not in _json.dumps(dl.get(d_['id'])) and r_['link']['active'])
    # 1C63: name and phone number first (the number the office has for the driver)
    check('sign in: the link keeps the driver\'s phone to check', r_['link']['signIn'] is True and r_['link']['checkPhone'] == '012-000 0000')
    try:
        dl.driver_view(tok, DEV); check('sign in: nothing opens before the name and phone number', False)
    except dl.LinkNeedsSignIn:
        check('sign in: nothing opens before the name and phone number', True)
    for nm_, ph_x, why_ in (('', '012-000 0000', 'no name'), ('Kobe', '12', 'no number'), ('Kobe', '012-999 9999', 'a wrong number')):
        try:
            dl.driver_sign_in(tok, nm_, ph_x, DEV); check('sign in refused: ' + why_, False)
        except ValueError:
            check('sign in refused: ' + why_, True)
    v_ = dl.driver_sign_in(tok, 'Kobe', '+60 12-000 0000', DEV, 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Safari/604')
    check('sign in: the right number (written any way: +60 12…, 012-…) opens it', v_['no'] == d_['no'])
    check('sign in: the office sees the name the driver typed and the phone', (dl.get_public(d_['id'])['driverLink'].get('phone') or {}).get('name', '').startswith('Kobe · iPhone'))
    check('sign in: once — the same phone opens it again without typing', dl.driver_view(tok, DEV)['no'] == d_['no'])
    try:
        dl.driver_sign_in(tok, 'Someone', '012-000 0000', 'z' * 43); check('sign in: another phone, even with the right number, is refused', False)
    except dl.LinkOtherPhone:
        check('sign in: another phone, even with the right number, is refused', True)
    v_ = dl.driver_view(tok, DEV)
    check('driver link: the driver sees only the number, date, route, plate, photo list and times',
          set(v_) == {'no', 'date', 'status', 'from', 'to', 'plate', 'expiresAt', 'autoStop', 'driver', 'steps', 'photos', 'times', 'timesBy', 'checklist', 'preview', 'stamp', 'phone', 'stops', 'notes'} and v_['phone'] is None
          and not any(x in _json.dumps(v_) for x in ('DO-EX-0001', 'PB1234', 'SECRET CARGO', 'INTERNAL QA', 'HAULIER QA', '012-000', 'Manager QA')))
    b_ = _io2.BytesIO(); _Im.new('RGB', (300, 200), 'red').save(b_, 'JPEG')
    ph_ = dl.driver_photo(tok, b_.getvalue(), 'arrival', 'a.jpg', '', device=DEV)['photo']
    check('driver link: a photo from the phone, marked as the driver\'s', ph_['mine'] and any(p['id'] == ph_['id'] and p['by'] == 'Driver Driver QA' for p in dl.get(d_['id'])['photos']))
    try:
        dl.driver_time(tok, 'departed', '2026-12-08T12:00', None, device=DEV)
        check('driver link: a time the office wrote is not changed', False)
    except PermissionError:
        check('driver link: a time the office wrote is not changed', True)
    v_ = dl.driver_time(tok, 'siteArrived', '2026-12-08T14:20', {'lat': 3.1, 'lon': 101.6, 'acc': 9}, device=DEV)
    check('driver link: Now with the place', v_['times']['siteArrived'] == '2026-12-08T14:20' and v_['timesBy']['siteArrived'] == {'mine': True, 'how': 'now', 'place': True})
    o_ = dl.add_photo(d_['id'], b_.getvalue()[:-2] + b'\xff\xd9', 'front', 'f.jpg', '', '', m_)['photo']
    try:
        dl.driver_remove(tok, o_['id'], DEV)
        check('driver link: the office\'s photos cannot be removed from it', False)
    except PermissionError:
        check('driver link: the office\'s photos cannot be removed from it', True)
    check('driver link: the driver removes only their own', dl.driver_remove(tok, ph_['id'], DEV) == {'ok': True})
    import workflow_notify as _wn
    import db_backend as _db
    _c = _db.connect(_wn.DB)
    try:
        _ns = _c.execute("SELECT title FROM bm_notifications WHERE kind='delivery' AND ref_id=?", (d_['id'],)).fetchall()
    except Exception:  # noqa: BLE001 — no users table in this test database
        _ns = None
    _c.close()
    check('driver link: the office is told (bell / e-mail)', _ns is None or any('arrived at the site' in n[0] for n in _ns), _ns)
    r2_ = dl.driver_link_make(d_['id'], m_, '', 1, True)
    for k_, why in ((tok, 'a new link stops the old one'), (r2_['token'] if dl.driver_link_stop(d_['id'], m_) else '', 'Stop the link'), ('A' * 43, 'a made-up key')):
        try:
            dl.driver_view(k_)
            check('driver link stopped: ' + why, False)
        except dl.LinkStopped:
            check('driver link stopped: ' + why, True)
    r3_ = dl.driver_link_make(d_['id'], m_, '', 7, True)
    dd_ = dl.get(d_['id'])
    dl.save({'id': d_['id'], 'updatedAt': dd_['updatedAt'], 'times': dict(dd_['times'], delivered='2026-12-01T08:00')}, m_)
    try:
        dl.driver_view(r3_['token'])
        check('driver link stopped: two hours after Delivered', False)
    except dl.LinkStopped:
        check('driver link stopped: two hours after Delivered', True)
srv = read('server.py')
check('driver link: its own page and API, answered before the sign-in gate, nothing else open', "if self._driver('GET',url):return" in srv and "if self._driver('POST',url):return" in srv
      and "re.fullmatch(r'/driver/([A-Za-z0-9_-]{30,64})/?',url)" in srv and "'X-Robots-Tag','noindex, nofollow'" in srv and "'Referrer-Policy','no-referrer'" in srv)
check('driver link: the key never goes into the server log', "msg=re.sub(r'(/(?:api/)?driver/)[A-Za-z0-9_-]{20,}',r'\\1•••',msg)" in srv)
check('driver page: photos made small on the phone, sent when there is signal, Now with the place', all(x in read('web/driver.js') for x in ('function shrink(file)', "addEventListener('online'", 'function whereNow()', "credentials:'same-origin'")))
check('office: Driver link in the head, Share a summary in the menu, a dialog to make / send / stop it', 'function driverLinkDialog(made)' in dj and "data-act=\"driverlink\"" in dj and "'/driver-link/stop'" in dj and 'Share a summary' in dj)
check('office: Save under the Trip & vehicle, Times and Notes tabs', "{details:'Save details',times:'Save the times',notes:'Save the notes'}" in dj)
check('the bell knows deliveries (what a driver sent)', "kind==='delivery'" in read('web/bm_notify.js') and 'def delivery_event(' in read('backend/workflow_notify.py'))

bud = read('web/bm_buddy.js')
check('Ollie knows Deliveries (name, help, questions, what is on the screen) and follows the page until the chat starts',
      "delivery:'Deliveries'" in bud and "delivery:'deliveryView'" in bud and "deliveryOne:['Summarise this delivery'" in bud and "v==='delivery'?window.BMDeliveries" in bud
      and 'function follow(c)' in bud and 'context:()=>app?context():null' in dj and 'openDelivery:{' in dj and re.search(r'bm_buddy\.js\?v=1C(6[3-9]|[7-9]\d)', read('web/index.html')))

check('driver link: checked before it is sent (the address opens it — right version, same records), else blocked', 'function linkProbe(url)' in dj and "'/probe.css'" in srv
      and 'def driver_probe(tok):' in read('backend/deliveries.py') and "data-dr=\"here\"" in dj and "$('#dlDrWarn',m).innerHTML" in dj)
check('a colleague\'s link (#delivery/…) survives the sign-in and waits for the page rights', '^#(delivery|workorder)(\\/[a-f0-9-]{36})?$' in read('web/login.html')
      and 'function fromHash(tries=0)' in read('web/delivery_view.js') and "addEventListener('hashchange',()=>fromHash())" in read('web/delivery_view.js'))
check('the head and the Save bar stay in their place', '.dl-head{position:relative!important;top:auto!important}' in dc and '.dl-savebar{position:relative!important' in dc)

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    m_ = {'id': 3, 'displayName': 'Manager QA', 'role': 'manager'}
    d_ = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE'}, m_)
    mk_ = dl.driver_link_make(d_['id'], m_, 'Driver QA', 30, True, '012-345 6789')
    tk = mk_['token']
    A_, B_, ua_ = 'a' * 43, 'b' * 43, 'Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile'
    check('longer links: 30 days (also 60 / 90)', mk_['link']['days'] == 30 and dl.LINK_DAYS[-3:] == (30, 60, 90))
    check('the phone typed in the dialog is kept for the driver', dl.get(d_['id'])['vehicle'].get('phone') == '012-345 6789')
    check('one phone: the office preview does not take the link', dl.driver_view(tk, preview=True)['preview'] is True)
    check('one phone: the first phone that signs in keeps it', dl.driver_sign_in(tk, 'Driver QA', '0123456789', A_, ua_)['no'] == d_['no'])
    for dev_, why_ in ((B_, 'another phone'), ('', 'no cookie')):
        try:
            dl.driver_view(tk, dev_, ua_)
            check('one phone: refused — ' + why_, False)
        except dl.LinkOtherPhone:
            check('one phone: refused — ' + why_, True)
    check('one phone: the office sees which phone', (dl.get_public(d_['id'])['driverLink'].get('phone') or {}).get('name') == 'Driver QA · Android phone · Chrome')
    dl.driver_link_release(d_['id'], m_)
    try:
        dl.driver_view(tk, B_, ua_); check('"let another phone open it": the new phone signs in first', False)
    except dl.LinkNeedsSignIn:
        check('"let another phone open it": the new phone signs in first', True)
    check('one phone: "let another phone open it"', dl.driver_sign_in(tk, 'Driver QA', '012 345 6789', B_, ua_)['no'] == d_['no'])
    try:
        dl.driver_view(tk, A_, ua_)
        check('one phone: … and the old phone no longer can', False)
    except dl.LinkOtherPhone:
        check('one phone: … and the old phone no longer can', True)
    check('the list marks a delivery with a driver link on', any(x['id'] == d_['id'] and x['driverLink'] for x in dl.list_deliveries()))
    # live: a tiny check tells the office page (and the driver's page) that something changed
    pv_ = dl.driver_view(tk, preview=True)
    check('preview: says who the link is for and which phone has it', pv_['driver'] == 'Driver QA' and (pv_['phone'] or {}).get('name') == 'Driver QA · Android phone · Chrome', pv_.get('phone'))
    # five wrong numbers: wait 15 minutes
    d9_ = dl.save({'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'vehicle': {'phone': '012-111 2222'}}, m_)
    t9_ = dl.driver_link_make(d9_['id'], m_, 'Driver QA', 7, True)['token']
    for i_ in range(4):
        try:
            dl.driver_sign_in(t9_, 'Xy', '012-000 000' + str(i_), 'w' * 43)
        except ValueError:
            pass
    try:
        dl.driver_sign_in(t9_, 'Xy', '012-000 0009', 'w' * 43); ok9_ = False
    except dl.LinkSignInLocked:
        ok9_ = True
    try:
        dl.driver_sign_in(t9_, 'Driver QA', '012-111 2222', 'w' * 43); ok9b_ = False
    except dl.LinkSignInLocked:
        ok9b_ = True
    check('sign in: after 5 wrong numbers it waits (even the right number)', ok9_ and ok9b_)
    try:
        dl.driver_link_make(d9_['id'], m_, 'Driver QA', 7, True, 'abc'); check('a phone that is not a number is refused', False)
    except ValueError:
        check('a phone that is not a number is refused', True)
    check('the driver page itself is not told about phones', dl.driver_view(tk, B_, ua_)['phone'] is None)
    s1_, l1_ = dl.stamp(d_['id'])['stamp'], dl.stamp()['stamp']
    check('live: the stamp is the delivery\'s last change', s1_ == dl.get(d_['id'])['updatedAt'])
    def _uses():
        with dl._conn() as c:
            return c.execute('SELECT last_used_at FROM bm_delivery_links WHERE delivery_id=?', (d_['id'],)).fetchone()[0]
    u0_ = _uses(); time.sleep(1.1)
    dl.driver_view(tk, B_, ua_, touch=False)
    check('live: the driver page checking every few seconds is not counted as a use', _uses() == u0_)
    time.sleep(1.1)
    dl.driver_time(tk, 'arrived', '2026-12-08T09:15', {'lat': 3.1, 'lon': 101.7, 'acc': 10}, '', B_, ua_)
    s2_, l2_ = dl.stamp(d_['id'])['stamp'], dl.stamp()['stamp']
    check('live: a time from the driver changes the stamp (office page refreshes)', s2_ != s1_ and l2_ != l1_, (s1_, s2_))
    check('live: the driver page sees the new stamp', dl.driver_view(tk, B_, ua_, touch=False)['stamp'] == s2_)
    try:
        dl.stamp('00000000-0000-0000-0000-000000000000'); check('live: unknown delivery → not found', False)
    except KeyError:
        check('live: unknown delivery → not found', True)
    # the office, with the page open before the driver's time, still saves (its page took the new version)
    cur_ = dl.get(d_['id'])
    sv_ = dl.save({'id': d_['id'], 'updatedAt': cur_['updatedAt'], 'from': 'EXAMPLE TOWN', 'to': 'EXAMPLE SITE', 'cargo': 'Example cargo',
                   'times': dict(cur_.get('times') or {})}, m_)
    check('live: the office save after a live refresh keeps the driver\'s time', sv_['times'].get('arrived') == '2026-12-08T09:15' and sv_['cargo'] == 'Example cargo')
check('one phone: a cookie of its own (HttpOnly), the preview for signed-in staff sends nothing', "'bm_drv=%s; Path=/; Max-Age=%d; HttpOnly; SameSite=Lax%s'" in srv
      and "if preview and method=='POST':return self.respond(403" in srv and 'function otherPhone(j)' in read('web/driver.js') and "credentials:'same-origin'" in read('web/driver.js'))
dj_, dv_, srv_ = read('web/deliveries.js'), read('web/driver.js'), read('server.py')
check('live: the office page checks every few seconds and refreshes by itself, keeping what is being typed', 'function liveTick(' in dj_ and 'function applyLive(' in dj_
      and "'/api/deliveries/stamp?id='" in dj_ and 'setInterval(()=>liveTick(),LIVE_MS)' in dj_ and "if(el===document.activeElement||el.value!==(base[id]||'')" in dj_)
check('live: the list glows the row that changed', "classList.add('dl-live-new')" in dj_ and '.dl-row.dl-live-new' in read('web/deliveries.css'))
check('live: the stamp endpoint (list and one delivery)', "url=='/api/deliveries/stamp'" in srv_ and "'stamp':st" in srv_)
check('driver: photos waiting are kept on the phone, network errors are not failed tries, a time with no signal waits', "indexedDB.open('bm-driver',1)" in dv_
      and 'const net=e instanceof TypeError' in dv_ and 'async function sendTimes()' in dv_ and "localStorage.setItem(TKEY" in dv_)
check('driver: the page refreshes what the office changed (not counted as a use)', "api('?live=1')" in dv_ and 'touch=not live' in srv_)
check('sign in: the driver page asks name and phone, the server answers 401 / 429', 'function signIn()' in dv_ and "API+'/sign-in'" in dv_
      and "rest=='/sign-in'" in srv_ and "'signIn':True" in srv_ and "'locked':True" in srv_)
check('the office dialog asks the driver\'s phone and offers 30 / 60 / 90 days', 'id="dlDrPhone"' in dj_ and "[30,'30 days'],[60,'60 days'],[90,'90 days']" in dj_ and "n===30?' selected'" in dj_)
check('the copied link always asks name and phone (also signed in); only …?preview=1 previews', "preview=staff() and (parse_qs(urlsplit(self.path).query).get('preview') or [''])[0]=='1'" in srv_
      and "const PV=/[?&]preview=1\\b/.test(location.search)" in dv_ and "+'preview=1'" in dj_)
check('dark mode: filled buttons are deep (Work Orders indigo, Requests blue, Deliveries / driver teal) with white text',
      'linear-gradient(135deg,#4f46e5,#6d3fd6)' in read('web/workorders.css') and 'linear-gradient(135deg,#2459d6,#0b74b0)' in read('web/trip_requests.css')
      and 'linear-gradient(135deg,#0b7a67,#0a6679)' in read('web/deliveries.css') and 'linear-gradient(135deg,#0b7a67,#0a6679);color:#fff' in read('web/driver.css'))
check('proof: PNG / JPG / HEIC / PDF accepted on both pages; other photo kinds become a JPG on the phone', "accept=\"image/*,application/pdf,.pdf,.png" in dv_
      and 'const must=!/^image\\/(jpeg|png|webp)$/.test(file.type)' in dv_ and "new File([file],file.name||'file.pdf',{type:'application/pdf'})" in dj_)
check('preview banner names the driver and the phone', "This link is for ${esc(D.driver||'the driver')}" in dv_)
check('fresh files b=12', 'driver.js?v=1C63&amp;b=12' in read('web/driver.html') and ("B='&b=12'" in read('web/delivery_view.js') or bool(re.search(r"const V='1C(6[6-9]|[7-9]\d)',B=''", read('web/delivery_view.js')))))   # 1C66: a new version token instead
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
check('Ollie files → Gemini: the photo as a picture, the PDF and sheet as text', [x['type'] for x in _af.gemini_parts(_ok)].count('image_url') >= 1)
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
      "4700*1024 if url=='/api/assistant'" in _sv and 'ai_files.clean(req.get' in _sv and "if files:   # the built-in engine cannot read files" in _sv)
check('Ollie chat: English only', not re.search(r'[\u4e00-\u9fff]', _bj + read('backend/ai_files.py')))

print('V1C63 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
