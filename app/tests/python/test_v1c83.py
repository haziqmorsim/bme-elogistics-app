"""1C83 — Jobs: the number of trips; "What are you quoting?" takes a lorry typed in and shows the lorry quotes of the
route (Quote records and Lorry Quotes, valid and not), the suppliers to compare chosen there, by trip or by day, each
rate keeping the quote it came from; fumigation & insurance (other suppliers) kept beside the comparison and added in
the grand total; grid lines and a grand total in Analysis; Quote records: a new quotation scanned on the record replaces
it after "Overwrite?" with a reason, the old rates kept in its history; the load AI proposes moves that the planner
checks; the Combine AI may put several packages into one. Synthetic data only (the quote records on the sqlite test
database)."""
import json
import os
os.environ['BM_AI_ANSWER_CACHE'] = 'off'   # 1C85 (5): made-up AI answers are never kept between test runs
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:600]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


wbh, wb, lp, ja, jacss, qr, qrcss, rv, srv, tcss = (read('web/quotation_workbench.html'), read('web/quotation_workbench.js'), read('web/job_lorry_pick.js'),
                                                    read('web/job_analysis.js'), read('web/job_analysis.css'), read('web/quote_records.js'), read('web/quote_records.css'),
                                                    read('web/request_view.js'), read('server.py'), read('web/quotation_templates.css'))

# ── the files are loaded fresh ─────────────────────────────────────────────────────────────────────────────
check('the job page loads the lorry quotes picker and the new stamps', all(re.search(re.escape(f) + r'\?v=1C8[3-9]', wbh) for f in ('job_lorry_pick.js', 'quotation_workbench.js', 'job_analysis.js', 'job_analysis.css', 'quotation_templates.css')))   # 1C84: or later
check('Request loads its files fresh (quote records)', re.search(r"const V='1C8[3-9]'", rv) and re.search(r'request_view\.js\?v=1C8[3-9]', read('web/index.html')))
for f in ('web/job_lorry_pick.js', 'web/quote_records.js', 'web/job_analysis.js', 'web/quotation_templates.css', 'web/quote_records.css', 'web/job_analysis.css',
          'backend/quote_records.py', 'backend/packing_load_ai.py', 'backend/packing_combine_ai.py', 'backend/quotation_excel_export.py'):
    check('English only: ' + f, not re.search('[㐀-鿿]', read(f)))

# ── 1 · the number of trips ────────────────────────────────────────────────────────────────────────────────
check('the job has a "No. of trips" field (header), Start a job asks it, a reused job too',
      'data-meta="trips"' in wbh and 'id="qtBTrips"' in wb and 'id="qtTrips"' in wb and 'd.meta.trips=String(Math.min(t,999))' in wb)
check('the per-trip fees follow the trips (× the lorries of the line)', 'function qxTripsFollow(before)' in wb and 'b.quote&&b.quote.lorries>0?n*b.quote.lorries' in wb)

# ── 2 · the lorry typed, the quotes of the route ───────────────────────────────────────────────────────────
check('a lorry typed in brings the quotes of the route (1C87: one line per lorry type, with how many)', 'id="qsLorryRows"' in wb and 'LP.setText(QS.lorry||qsItemText())' in wb and 'id="qsLq"' in wb)
check('the quotes come from both places they are kept', "get('/api/quotation-lorry-quotes')" in lp and "get('/api/quote-records')" in lp)
check('valid and expired / not yet valid listed apart, by trip or by day, this route or any',
      'Valid quotes' in lp and 'Expired or not valid yet' in lp and 'data-lqp-basis="Trip"' in lp and 'data-lqp-basis="Day"' in lp and 'data-lqp-any' in lp)
check('the suppliers ticked are the suppliers of the job; each rate keeps the quote it came from',
      'onSuppliers' in wb and 'quote:c.quote' in wb and ("name:'Lorry transport'" in wb or "t.section||'Lorry transport'" in wb))   # 1C84: one section per kind
check('the worksheet marks a rate taken from a quote and opens it', 'function qxQuoteMarks()' in wb and 'openQuoteRecord(moved?moved.id:q.id)' in wb and 'BMLorryView.go({id:q.id})' in wb
      and 'openQuoteRecord' in rv)

# ── 4 / 5 · suppliers and fees typed; fumigation & insurance apart ───────────────────────────────────────
check('suppliers typed (Enter, comma, a pasted list), fees typed with their unit', 'id="qsSupAdd"' in wb and 'qsSplit' in wb and 'id="qsFeeName"' in wb and 'id="qsFeeUom"' in wb)
check('fumigation and insurance are not supplier fees: kept beside the comparison (doc.services)',
      'const QX_SVC=/fumigat|insuran/i' in wb and 'd.services=svcFees.map' in wb and 'function qxServicesRender()' in wb and 'data-svc-move' in wb)
check('the grand total: every supplier total + fumigation & insurance (worksheet, cards, print, Analysis)',
      "['grand2','Grand total (MYR)']" in wb and 'Grand total RM' in wb and "sum('Grand total'," in wb and 'tr class="ja-grand"' in ja)

import quotation_board as qb  # noqa: E402
base = {'version': 59, 'meta': {'project': 'PB1234'}, 'suppliers': [{'id': 's1'}, {'id': 's2'}], 'sections': []}
check('server: services are kept', qb.validate(dict(base, services=[{'id': 'v', 'kind': 'Fumigation', 'name': 'Fumigation', 'supplier': 'Example Pest', 'rate': '350', 'qty': '1', 'uom': 'LOT'}]))['services'][0]['rate'] == '350')
for bad, why in ((dict(base, services=[{}] * 21), 'more than 20'), (dict(base, services=['x']), 'not a line'), (dict(base, services=[{'name': 'x' * 300}]), 'too long'),
                 (dict(base, services=[{'name': {'a': 1}}]), 'a nested value')):
    try:
        qb.validate(bad)
        check('server refuses services: ' + why, False)
    except ValueError:
        check('server refuses services: ' + why, True)

import quotation_excel_export as X  # noqa: E402
from io import BytesIO  # noqa: E402
from openpyxl import load_workbook  # noqa: E402
doc = {'version': 59, 'quotationNumber': 'Q-9', 'meta': {'project': 'PB1234', 'trips': '3'},
       'suppliers': [{'id': 's1', 'name': 'Example Haulage', 'discount': '0'}, {'id': 's2', 'name': 'EXAMPLE CO', 'discount': '0'}],
       'sections': [{'id': 'x', 'name': 'Lorry transport', 'rows': [{'id': 'r1', 'name': 'Transportation — 20T 40ft', 'bids': {'s1': {'rate': '1200', 'qty': '3', 'uom': 'TRIP', 'fx': '1'}, 's2': {'rate': '1100', 'qty': '3', 'uom': 'TRIP', 'fx': '1'}}}]}],
       'services': [{'kind': 'Fumigation', 'name': 'Fumigation of crates', 'supplier': 'Example Pest', 'rate': '350', 'qty': '1', 'uom': 'LOT'},
                    {'kind': 'Insurance', 'name': 'Cargo insurance', 'supplier': 'Example Insurer', 'rate': '420.50', 'qty': '1', 'uom': 'SET'}]}
ws = load_workbook(BytesIO(X.make_excel(doc))).active
cells = {(c.row, c.column): c.value for r in ws.iter_rows() for c in r if c.value is not None}
labels = {v: k for k, v in cells.items() if isinstance(v, str)}
gt, svc, tot = labels.get('GRAND TOTAL (MYR)'), labels.get('FUMIGATION & INSURANCE (MYR) · OTHER SUPPLIERS'), labels.get('GRAND TOTAL INCL. FUMIGATION & INSURANCE (MYR)')
check('Excel: the trips, the services listed, and the grand total incl. them for every supplier', cells.get((8, 6)) == 'No. of trips' and cells.get((8, 8)) == 3 and gt and svc and tot
      and cells.get((tot[0], 10)) == '=J%d+J%d' % (gt[0], svc[0]) and cells.get((tot[0], 16)) == '=P%d+P%d' % (gt[0], svc[0]) and 420.5 in cells.values() and 350 in cells.values(), cells)
check('Excel without services: as before (no extra rows)', 'FUMIGATION & INSURANCE (MYR) · OTHER SUPPLIERS' not in [c.value for r in load_workbook(BytesIO(X.make_excel(dict(doc, services=[])))).active.iter_rows() for c in r])

# ── Analysis: lines everywhere, the grand total at the top ──────────────────────────────────────────────────
check('Analysis: every cell has its lines (rows and columns)', 'html body .ja .ja-table th,html body .ja .ja-table td{border-right:1px solid var(--ja-line2);border-bottom:1px solid var(--ja-line2)}' in jacss)
check('Analysis: the grand total row stays in view while scrolling (1C84: at the bottom)', ('top:var(--ja-h1,33px)' in jacss or 'tfoot tr.ja-grand>*{position:sticky;bottom:0' in jacss) and 'function stickyTops()' in ja)

# ── 6 · Quote records: replace with a new quotation, a reason, the history ───────────────────────────────────
check('the record: "Replace with a new quotation" scans the file and asks "Overwrite?" with a reason',
      'data-qreplace' in qr and 'Overwrite ${esc(x.recordNo)} with the new quotation?' in qr and 'Why is it replaced?' in qr and 'data-rep="go"' in qr and 'function historyHtml(x)' in qr)
check('server: POST /api/quote-records/<id>/replace (edit access)', "rm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/replace',url)" in srv and 'quote_records.replace(rm.group(1)' in srv)
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quote_records as Q
    usr = {'id': 3, 'displayName': 'User QA', 'role': 'user', 'username': 'user@boilermech.test'}
    rec = Q.save({'supplier': 'Example Haulage', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'quoteRef': 'EH-1', 'validFrom': '2026-01-01', 'validUntil': '2026-02-01',
                  'lines': [{'type': '20T 40ft', 'rate': 1800, 'uom': 'TRIP'}]}, usr)
    Q.withdraw(rec['id'], usr)
    for bad, why in (({'lines': [{'type': '20T 40ft', 'rate': 1900}]}, ''), ({'lines': []}, 'new rates from 1 Jan'), ({'lines': [{'type': '20T', 'rate': 1}], 'supplier': 'Sample Freight'}, 'new rates from 1 Jan')):
        try:
            Q.replace(rec['id'], bad, why, usr)
            check('replace refused: ' + (why or 'no reason'), False)
        except ValueError as e:
            check('replace refused with a reason: ' + (why or 'no reason') + ' — ' + str(e), True)
    new = Q.replace(rec['id'], {'quoteRef': 'EH-2', 'validFrom': '2027-01-01', 'validUntil': '2027-06-30', 'lines': [{'type': '20T 40ft', 'rate': 1950, 'uom': 'TRIP'}],
                                'source': {'sha': 'abc', 'name': 'example_new.xlsx'}, 'supplier': 'EXAMPLE HAULAGE SDN BHD'}, 'New rates from 1 Jan 2027', usr)
    check('replaced: same number, the new rates, usable again', new['recordNo'] == rec['recordNo'] and new['lines'][0]['rate'] == 1950 and new['state'] == 'Valid' and new['quoteRef'] == 'EH-2'
          and new['source']['name'] == 'example_new.xlsx', new)
    check('… the old rates, validity, reference and the reason in its history', len(new['history']) == 1 and new['history'][0]['lines'][0]['rate'] == 1800 and new['history'][0]['quoteRef'] == 'EH-1'
          and new['history'][0]['reason'] == 'New rates from 1 Jan 2027' and new['history'][0]['wasState'] == 'Withdrawn' and new['history'][0]['replacedBy'], new['history'])
    again = Q.replace(rec['id'], {'lines': [{'type': '20T 40ft', 'rate': 2000, 'uom': 'TRIP'}]}, 'Second revision', usr)
    check('… newest first', [h['reason'] for h in again['history']] == ['Second revision', 'New rates from 1 Jan 2027'] and 'source' not in again)
    try:
        Q.replace('00000000-0000-0000-0000-000000000000', {'lines': [{'type': '20T', 'rate': 5}]}, 'some reason', usr)
        check('a record that is not there', False)
    except KeyError:
        check('a record that is not there', True)

# ── the packing AI: moves the planner checks, several packages into one ──────────────────────────────────────
import packing_load_ai as la  # noqa: E402
body = {'label': 'PB1234', 'packages': [{'id': 'G-01', 'n': 1, 'type': 'CASE', 'dims': [2, 1, 1.4], 'kg': 500, 'rule': 'top'}, {'id': 'R-1 TO R-4', 'n': 4, 'type': 'CRATE', 'dims': [1.3, 1.3, 1.2], 'kg': 1450, 'rule': 'stack'}],
        'lorries': [{'no': 1, 'type': '40ft trailer', 'kg': 5800, 'payMax': 24100, 'packages': ['R-1 TO R-4'], 'free': '3.10 m of deck and 18.3 t free', 'stacked': 'R-1 TO R-4 on R-1 TO R-4'},
                    {'no': 2, 'type': '10-wheel lorry 24ft', 'kg': 500, 'payMax': 9000, 'packages': ['G-01']}], 'left': [], 'bound': '1', 'fleet': '40ft trailer: …; 5-ton lorry 14ft: …',
        'types': [{'id': 't40', 'name': '40ft trailer'}, {'id': 'r24', 'name': '10-wheel lorry 24ft'}, {'id': 'r14', 'name': '5-ton lorry 14ft'}], 'rated': True, 'cost': 2400}
cl = la.clean(body)
txt = la._text(cl)
check('load AI: told the room left and what is stacked on every lorry, and the cost', '3.10 m of deck and 18.3 t free' in txt and 'R-1 TO R-4 on R-1 TO R-4' in txt and 'COST OF THE TRIPS: RM 2400' in txt
      and '"moves"' in la.PROMPT and '"retype"' in la.PROMPT, txt)
ans = json.dumps({'summary': 'x', 'handling': [], 'tips': [], 'moves': [{'package': 'G-01', 'to': 1}, {'package': 'G-01', 'to': 2}, {'package': 'R-1 TO R-4 (2/4)', 'to': 2}, {'package': 'X-9', 'to': 1},
                                                                       {'package': 'R-1 TO R-4', 'to': 1}, {'package': 'G-01', 'to': True}, {'package': 'G-01', 'to': 9}],
                  'retype': [{'lorry': 2, 'type': '5-ton lorry 14FT'}, {'lorry': 1, 'type': '40ft trailer'}, {'lorry': 3, 'type': '5-ton lorry 14ft'}, {'lorry': 2, 'type': 'nope'}]})
r = la.parse(ans, cl)
check('load AI: a move names a package of the list and a lorry of the plan it is not on; once per package', r['moves'] == [{'package': 'G-01', 'to': 1}, {'package': 'R-1 TO R-4', 'to': 2}], r['moves'])
check('load AI: a lorry put on a type of the list (by its name), never the type it has', r['retype'] == [{'lorry': 2, 'type': 'r14'}], r['retype'])
import packing_combine_ai as A  # noqa: E402
c = A.clean({'label': 'PB2345', 'packages': [{'id': 'G-04', 'dims': [1.44, 1.18, 0.79], 'kg': 330, 'items': ['300 PCS BOLT (16 × 60 × 16 mm)']},
                                             {'id': 'G-21', 'dims': [0.8, 0.6, 0.5], 'kg': 60}, {'id': 'G-22', 'dims': [0.5, 0.4, 0.3], 'kg': 20}, {'id': 'G-01'}, {'id': 'G-02'}],
             'steps': [{'guest': 'G-21', 'host': 'G-04', 'fill': '38% + 18% = 55%'}]})
check('combine AI: the item sizes reach the prompt', '(16 × 60 × 16 mm)' in A._text(c) and '"guests"' in A.PROMPT)
r = A.parse(json.dumps({'summary': 'x', 'review': [], 'ideas': [{'guests': ['G-22', 'G-02', 'X-1'], 'host': 'G-01', 'why': 'cartons', 'check': 'lid'},
                                                                 {'guest': 'G-01', 'host': 'G-04', 'why': 'a host into another'}, {'guests': ['G-02', 'G-21'], 'host': 'G-04', 'why': 'used and a step'}]}), c)
check('combine AI: several into one (only packages of the list); never a host into another, a guest twice, or a step again',
      [(i['guests'], i['host']) for i in r['ideas']] == [(['G-22', 'G-02'], 'G-01')] and r['ideas'][0]['guest'] == 'G-22', r['ideas'])
cb = read('web/packing_combine.js')
check('combine page: every one of several packages checked (fill, weight, item by item), then put in together',
      'fitCheck({h:d.h,parts:d.gs.map(q=>({q}))})' in cb and "applyIdea(t.guestIds.join(',')+'>'+t.hostId)" in cb and 'function aiSize(g)' in cb)

import quotation_templates as QT  # noqa: E402
sk = QT.summarize('x', '2026-12-16', dict(base, suppliers=[{'id': 's1', 'name': 'A'}, {'id': 's2', 'name': 'B'}], sections=[{'id': 'a', 'name': 'Charges', 'rows': [{'id': 'r', 'name': 'THC', 'bids': {'s1': {'rate': '10', 'qty': '1', 'uom': 'SET'}}}]}],
                                         services=[{'kind': 'Fumigation', 'name': 'Fumigation', 'rate': '350', 'qty': '1', 'uom': 'LOT'}]))['_skeleton']
check('standard scenarios still learn fumigation / insurance kept beside the comparison', any(f['section'] == 'Fumigation / Insurance' and f['name'] == 'Fumigation' and f['quoted'] for f in sk), sk)
check('vercel: no new deployment for a push of docs or tests only', '"ignoreCommand": "git diff --quiet HEAD^ HEAD -- .' in read('../vercel.json') and "':(exclude)docs'" in read('../vercel.json'))

print('test_v1c83.py:', passed, 'checks passed')
