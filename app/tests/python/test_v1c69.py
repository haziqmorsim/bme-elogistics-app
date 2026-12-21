"""1C69: Jobs (the quotation page renamed), the small overview over the list, search by route and dates on every list,
validity from … to, "found earlier" in the job header, the Analysis page (unit economics, over time, by km, the manager's
and the COO's tick fee by fee), Arrange fees, the earlier price in the supplier dashboard, inclusive prices and the
pieces taken away. Synthetic data only; the database part runs only on the test database."""
import os
import sys
import re
import json
import uuid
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


qh, q = read('web/quotation_workbench.html'), read('web/quotation_workbench.js')
srv = read('server.py')

# ── Jobs: the name on the page, in the menu, in Search, in Export and on the pages that point to it ─────────────
check('the page is called Jobs (title, heading, create button, list, editor)',
      '<title>Jobs | BoilerMech Logistics</title>' in qh and '<span class="bm-mhead-eb">Jobs</span><h1>Jobs</h1>' in qh
      and '>+ Create Job</button>' in qh and '<span aria-hidden="true">←</span> All jobs</button>' in qh and 'JOB WORKSPACE / <span id="editorQuoteNumber">NEW JOB</span>' in qh
      and '<th scope="col">Job No.</th>' in qh and '>Save job</button>' in qh and '<h2>Job review & lock</h2>' in qh)
check('no "quotation" left for our own document on the page (a supplier\'s quotation keeps its name)',
      not re.search(r'>[^<]*\b(?:Create|Save|New|All) [Qq]uotations?\b', qh) and 'Untitled quotation' not in q and "'New Quotation'" not in q
      and 'id="qtTitle">Start a job</h2>' in q and 'Reuse a past quotation' not in q and 'Each supplier quotation can be used for one job only.' in q)
check('menu, top bar, phone bar, Search (Ctrl K) and Export say Jobs',
      "quotation:'Jobs'" in read('web/left_nav.js') and "quotation:'Jobs'" in read('web/bm_v136_motion.js') and "label:'Jobs'" in read('web/bm_find.js')
      and "title:'Create job'" in read('web/bm_find.js') and "['↓ Export jobs'" in read('web/bm_export_switch.js')
      and ('hint:\'Jobs, invoice checks and trip requests\'' in read('web/bm_phone_bar.js') or 'hint:\'Jobs, invoice checks and the suppliers’ rates\'' in read('web/bm_phone_bar.js')) and '<span class="bm-nav-text">Jobs</span>' in read('web/index.html'))
tr, wo = read('web/trip_requests.js'), read('web/workorders.js')
check('Request and Work orders point to jobs', "'Waiting for a job'" in tr and "stageName=s=>s==='Quotation'?'Job':s" in tr and '<span>Create job${' in tr
      and '>From approved job<' in wo and 'Not made from a job' in wo and 'aria-label="Search jobs"' in wo)

# ── the small overview instead of the six count boxes; the list stays ────────────────────────────────────────
check('the count boxes are gone, the small overview sits where they were, the list stays under it',
      'id="quoteKpis"' not in qh and qh.index('id="jobDash"') < qh.index('class="library-tools"') < qh.index('id="quotationList"')
      and 'function paintQuoteKpis(){}' in q and 'function renderJobDash(' in q)
jd = read('web/job_dashboard.js')
check('the overview: jobs per month, where the jobs stand (click filters), busiest routes (click searches) — one row',
      'data-jd-chart="months"' in jd and 'data-jd-chart="stand"' in jd and 'data-jd-chart="routes"' in jd and '<section class="jd-card" data-jd-chart="value">' not in jd
      and "class=\"jd-card narrow\"" in jd and "opt.onStatus(b.dataset.jdStatus)" in jd and 'opt.onSearch(`from ${r.from} to ${r.to}`)' in jd)

# ── search by route and dates on every list ─────────────────────────────────────────────────────────────────
for page, src, fn in (('Request', tr, 'BMSmartSearch.filter(t,S.q,tripRec'), ('Work orders', wo, 'BMSmartSearch.filter(t,W.q,woRec'),
                      ('Deliveries', read('web/deliveries.js'), 'BMSmartSearch.filter(base,state.filter,dlRec'),
                      ('Quote records', read('web/quote_records.js'), 'BMSmartSearch.filter(list, S.q, recOf')):   # 1C71: + which list it is
    check(page + ': the search reads "from A to B" and dates, and says what it understood', fn in src and 'BMSmartSearch.chips(' in src)
check('the pages load the search reader', all("bm_smart_search.js" in read('web/' + f) for f in ('request_view.js', 'workorder_view.js', 'delivery_view.js'))
      and bool(re.search(r'bm_smart_search\.js\?v=1C(69|[7-9]\d)', qh)))   # 1C70: newer stamp
import workorders as wos
check('a work order row carries its route (from its job, else the ship-to address)',
      wos._route_of({'headNote': 'Boilermech, Subang → SIBU · as quoted in Q-12'}) == {'origin': 'Boilermech, Subang', 'destination': 'SIBU'}
      and wos._route_of({'header': {'shipAddress': 'EXAMPLE SITE, Sibu'}}) == {'origin': '', 'destination': 'EXAMPLE SITE, Sibu'})

# ── validity from … to ───────────────────────────────────────────────────────────────────────────────────────
check('job, request and quote record: validity from … to', 'data-meta="validFrom"' in qh and 'data-meta="validUntil"' in qh
      and 'name="validFrom"' in tr and "'validFrom'" in read('backend/trip_requests.py') and "'validFrom'" in read('backend/quote_records.py')
      and "'validFrom': meta.get('validFrom') or ''" in read('backend/quotation_templates.py') and 'function qxValidityCheck(' in q)

# ── the start dialog: the project first, Origin before Destination; earlier jobs of the route offered ─────────
i1, i2 = q.find('qs-grid qs-project'), q.find('What are you quoting?')
check('new job: 1 Project (with Origin before Destination), then 2 What are you quoting?', 0 < i1 < i2 and q.find('id="qtBOrigin"', i1) < q.find('id="qtBDestination"', i1) < i2)
check('new job: earlier jobs of the same route are offered to reuse, keeping what was typed', 'Earlier jobs ${esc(o)} → ${esc(d)}' in q and 'QT.carry=' in q and 'if(QT.carry)' in q)
check('job header: "Found earlier" — jobs of the same project or route and valid quote records, to open, copy or map',
      'function qmPaint(' in q and 'data-qm-open' in q and 'data-qm-copy' in q and 'data-qm-rec' in q and "api('/../quote-records')" in q)

# ── taken away ───────────────────────────────────────────────────────────────────────────────────────────────
check('the small map, the supplier equipment plans, the History Graph, the Dashboard button and "No earlier price" are gone',
      "box.hidden=true;box.innerHTML='';if(box)return;" in q and '<div class="supplier-equipment-panel" hidden>' in qh
      and re.search(r'id="historyPricePanel"[^>]*hidden', qh) and "return;   // 1C69: no Dashboard button" in q
      and ("if(!fresh||!(up+down+same+odd)){host.hidden=true;host.innerHTML='';return}" in q or 'PRICE CHANGE VS EARLIER' not in q))   # 1C79: the table is gone
check('"Jobs on this lorry" is hidden (only a record that already has several jobs or drops still shows them)',
      "if(st.jobs.length<2&&!opt.offer){box.hidden=true;" in read('web/bm_jobs.js') and "jp.hidden=m.jobs.length<2&&!m.stops.length" in q)

# ── the Analysis page ────────────────────────────────────────────────────────────────────────────────────────
ja = read('web/job_analysis.js')
check('Analysis button in the worksheet opens the page (unit economics left, over time and by km right)',
      "id='jaOpenBtn'" in q or 'jaOpenBtn' in q and 'window.BMJobAnalysisInstall(' in q and '<section class="ja-km"' in ja and 'data-plot="time"' in ja and 'data-plot="km"' in ja)
check('Compare at: per 1 unit, a quantity, as quoted', 'data-ja-mode="unit"' in ja and 'data-ja-mode="qty"' in ja and 'data-ja-mode="quoted"' in ja)
# 1C70: by km is no longer stacked under the chart over time — one chart at a time, a switch Over time / By km (remembered)
check('by km can be put away (remembered) — the graph over time then shows as in the first version', "localStorage.setItem('bm_ja_view'" in ja and 'data-ja-view="km"' in ja)
check('by km: the same fee, the same lorry size, km by the same rules as the per-km history check',
      "'/api/quotation-history?'" in ja and 'function lorrySpec(' in ja and "x.miss||''" in ja and 'api.measure(S.row,s.id,known)' in ja
      and 'measure:(rid,sid,known)=>' in q and 'quoteMeasures({row:f.r,sec:f.sec},b,known)' in q)
check('the tick fee by fee: M (manager) and C (COO), each only its own, saved at once, "changed since ticked"',
      ("const canTick=as=>{const r=role();return r==='admin'||r===as}" in ja or "const canTick=as=>role()===as;" in ja
       or "const canTick=as=>{if(as==='manager'){try{if(api.approver)return role()!=='admin'&&!!api.approver()}catch(_){}}return role()===as};" in ja) and 'function changedSince(' in ja and 'api.feeCheck(rowId,as,on)' in ja   # 1C91: the manager's column goes with the Approve right
      and "'/fee-tick'" in q and 'function qxFeeCheckSummary(' in q)
check('server: the tick endpoint checks the role; view access is enough at the gate',
      "re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})/fee-tick',url)" in srv and ("quotation_board.FEE_CHECK_ROLES[as_]" in srv or "quotation_board.may_tick(user,as_)" in srv)
      and "re.fullmatch(r'/api/quotation-board/[a-fA-F0-9-]{36}/fee-tick',url):level='view'" in srv)
check('other-route lines say quote or invoice', "'kind':'quote' if row.get('_quote') else 'invoice',   # 1C69" in read('backend/quotation_price_history.py'))

# ── Arrange fees ─────────────────────────────────────────────────────────────────────────────────────────────
import fee_sections
names = ["20' Open Truck", 'Transportation subject to 26% FAF surcharge', "M'sia custom clearance", 'B/L fee', 'Insurance', 'Fumigation', 'VAT',
         'THC', 'Fuel Surcharge', 'Forklift handling', 'Waiting time chargers', 'Seal fee']
arr = fee_sections.arrange(names, use_ai=False)
sec = {n: arr['map'][n]['section'] for n in names}
check('Arrange fees: every fee goes to the section of its kind', sec["20' Open Truck"] == 'Transport / Haulage' and sec['Transportation subject to 26% FAF surcharge'] == 'Transport / Haulage'
      and sec['B/L fee'] == 'B/L / Documents' and sec['Insurance'] == 'Insurance' and sec['Fumigation'] == 'Fumigation / Survey' and sec['VAT'] == 'Duties & Taxes'
      and sec['THC'] == 'THC / Port / Terminal' and sec["M'sia custom clearance"] == 'Customs / Forwarding' and sec['Fuel Surcharge'] == 'Freight Surcharges', sec)
check('Arrange fees: the sections come in a fixed order', list(arr['order']) == list(fee_sections.ORDER), arr['order'])
check('Arrange fees: one call from the worksheet, a preview first, Ctrl Z undoes it', "'/api/quotation-board/arrange-fees'" in srv and 'function qxArrangeDialog(' in q
      and "qxSnapshot('arrange fees',true)" in q)

# ── supplier dashboard: the earlier price; inclusive prices ─────────────────────────────────────────────────
qd = read('web/quote_dashboard.js')
check('supplier dashboard: each supplier\'s earlier price as a tick on its bar, "was RM …", "Over time" opens Analysis',
      'class:\'qd-tick\'' in qd and "'was '+money(h.was)" in qd and "'Over time'" in qd and 'hist:true,histState:' in q and 'open:id=>{try{JA.open(id)}' in q)
qi = read('web/quote_inclusions.js')
check('inclusive prices: only a real lump sum asks "What\'s in it?" (not VAT / insurance / fumigation at RM 0 with LOT)',
      "LS_UOM=/^\\s*(?:ls|l\\/s|lump\\s*sum|lumpsum|all[\\s-]*in)\\s*$/i" in qi and 'lot' not in qi.split('const LS_UOM=')[1].split(';')[0].lower()
      and 'insurance|fumigat' in qi and 'if(!(v>0))return false' in qi)
check('inclusive prices: a line the supplier marks "included" is counted inside its main price at once', 'function linkIncluded(c,sid)' in qi)

# ── the database part (test database only) ──────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    import quotation_board as qb
    import trip_requests as trq
    import quote_records as qr
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    coo = {'id': 4, 'displayName': 'COO QA', 'role': 'coo', 'username': 'coo@example.test'}
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    t = trq.save({'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE', 'validFrom': '2026-12-01', 'validUntil': '2026-12-31', 'lorries': [{'type': '10T lorry', 'qty': 1}]}, usr)
    check('a request keeps its validity from … to', t.get('validFrom') == '2026-12-01' and t.get('validUntil') == '2026-12-31', t)
    try:
        trq.save({'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE', 'validFrom': '2026-12-20', 'validUntil': '2026-12-01', 'lorries': [{'type': '10T lorry', 'qty': 1}]}, usr)
        bad = False
    except ValueError as exc:
        bad = 'after' in str(exc)
    check('a request whose "valid from" is after "valid until" is refused', bad)
    qr.save({'supplier': 'Example Haulage', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE', 'validFrom': '2027-01-01', 'validUntil': '2027-01-31',
             'lines': [{'type': '10T lorry', 'rate': 900, 'uom': 'TRIP'}]}, usr)
    try:
        qr.save({'supplier': 'Example Haulage', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE', 'validFrom': '2027-01-31', 'validUntil': '2027-01-01',
                 'lines': [{'type': '10T lorry', 'rate': 900, 'uom': 'TRIP'}]}, usr)
        bad = False
    except ValueError as exc:
        bad = 'after' in str(exc)
    check('a quote record whose "valid from" is after "valid until" is refused', bad)

    d = {'version': 59, 'meta': {'project': 'PB1234', 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE'},
         'suppliers': [{'id': 's1', 'name': 'Example Haulage'}, {'id': 's2', 'name': 'Sample Freight'}],
         'sections': [{'id': 'x', 'name': 'Charges', 'rows': [{'id': 'r1', 'name': '10T lorry', 'bids': {'s1': {'rate': '900', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}, 's2': {'rate': '850', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}}}]}]}
    job = qb.save_doc(d, actor=usr)
    before = qb.get_doc(job['id'])
    r = qb.fee_check(job['id'], 'r1', 'manager', True, actor=mgr)
    t1 = (r.get('feeChecks') or {}).get('r1', {}).get('manager') or {}
    check('the manager ticks a fee: who, when and what the fee was', t1.get('by') == 'Manager QA' and t1.get('snap', {}).get('s', {}).get('s1', {}).get('r') == '900'
          and t1['snap']['s']['s2'] == {'r': '850', 'q': '1', 'u': 'TRIP', 'x': '1'} and t1['snap']['n'] == '10T lorry', t1)
    after = qb.get_doc(job['id'])
    check('a tick does not move the job (an open editor keeps saving without a conflict)', after['_dbRevision'] == before['_dbRevision'] and after.get('feeChecks', {}).get('r1', {}).get('manager'))
    try:
        qb.fee_check(job['id'], 'r1', 'coo', True, actor=mgr)
        refused = False
    except PermissionError:
        refused = True
    check('the manager cannot tick as the COO', refused)
    qb.fee_check(job['id'], 'r1', 'coo', True, actor=coo)
    ed = qb.get_doc(job['id'])
    ed['feeChecks'] = {}
    ed['sections'][0]['rows'][0]['bids']['s1']['rate'] = '950'
    saved = qb.save_doc(ed, actor=usr)
    kept = qb.get_doc(job['id']).get('feeChecks', {}).get('r1', {})
    check("an editor's save can neither remove nor add a tick", set(kept) == {'manager', 'coo'} and kept['manager']['snap']['s']['s1']['r'] == '900', kept)
    dup = qb.duplicate_doc(job['id'], actor=usr)
    check('a duplicate starts without ticks', not qb.get_doc(dup['id']).get('feeChecks'))
    r = qb.fee_check(job['id'], 'r1', 'manager', False, actor=mgr)
    check('the manager takes the tick off', 'manager' not in (r['feeChecks'].get('r1') or {}) and 'coo' in r['feeChecks']['r1'], r)
    try:
        qb.fee_check(job['id'], 'nope', 'coo', True, actor=coo)
        unknown = False
    except ValueError:
        unknown = True
    check('a fee that is not saved in the job cannot be ticked', unknown)

print('V1C69 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
