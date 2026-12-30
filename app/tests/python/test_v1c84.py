"""1C84 — the customer and the site apart; Start a job shows every quote of the route (lorry, barge, containers …) to
review, use and pick suppliers from; Analysis reads top to bottom (each section's total under its fees, the grand total
last); Quote records redone with a validity timeline; Lorry Quotes (with its Quote records tab) in the place of Request.
Synthetic data only."""
import os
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


wbh, wb, lp, ja, jacss, qr, qrcss, rv, lv, nav, pb, idx, tcss = (read('web/quotation_workbench.html'), read('web/quotation_workbench.js'), read('web/job_lorry_pick.js'),
    read('web/job_analysis.js'), read('web/job_analysis.css'), read('web/quote_records.js'), read('web/quote_records.css'), read('web/request_view.js'),
    read('web/lorry_view.js'), read('web/left_nav.js'), read('web/bm_phone_bar.js'), read('web/index.html'), read('web/quotation_templates.css'))

# ── files picked up afresh, English only ─────────────────────────────────────────────────────────────────────
check('the job page loads the new files', all(re.search(re.escape(f) + r'\?v=1C8[4-9]', wbh) for f in ('job_lorry_pick.js', 'quotation_workbench.js', 'job_analysis.js', 'job_analysis.css', 'quotation_templates.css')))
check('the hub loads the new menu and pages', all(re.search(re.escape(f) + r'\?v=1C8[4-9]', idx) for f in ('request_view.js', 'lorry_view.js', 'left_nav.js', 'left_nav.css', 'bm_phone_bar.js'))
      and re.search(r"const V='1C8[4-9]'", rv) and re.search(r"const V='1C8[4-9]'", lv))
for f in ('web/job_lorry_pick.js', 'web/quote_records.js', 'web/quote_records.css', 'web/job_analysis.js', 'web/job_analysis.css', 'web/request_view.js', 'web/lorry_view.js',
          'web/left_nav.js', 'web/left_nav.css', 'web/bm_phone_bar.js', 'web/quotation_workbench.html', 'backend/quotation_excel_export.py', 'backend/quotation_board.py'):
    check('English only: ' + f, not re.search('[㐀-鿿]', read(f)))

# ── 1 · the customer and the site apart ──────────────────────────────────────────────────────────────────────
check('the job: Customer and Site, two fields', '<span id="partyLabel">Customer</span><input data-meta="customer"' in wbh and 'Site<input data-meta="site"' in wbh and 'Customer / Site' not in wbh)
check('Start a job and a reused job ask both', 'id="qtBCustomer"' in wb and 'id="qtBSite"' in wb and 'id="qtSite"' in wb and "d.meta.site=($('#qtBSite')?.value||'').trim()" in wb
      and "site:String(opt.meta.site||'').trim()" in wb and "for(const k of ['direction','project','customer','site','origin','destination','term'" in wb)
check('printed and listed apart', "field(partyWord(jobDir(meta)),meta.customer)+(meta.site?field('Site',meta.site):'')" in wb and "const head=['Job No.','Type','Project No./PO No.','Customer / Shipper','Site'," in wb and 'Customer / Site' not in wb)
import quotation_excel_export as X  # noqa: E402
from io import BytesIO  # noqa: E402
from openpyxl import load_workbook  # noqa: E402
doc = {'version': 59, 'quotationNumber': 'Q-9', 'meta': {'project': 'PB1234', 'customer': 'EXAMPLE CO', 'site': 'Example Mill', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'requestedBy': 'User QA'},
       'suppliers': [{'id': 's1', 'name': 'Example Haulage'}, {'id': 's2', 'name': 'Sample Freight'}], 'sections': []}
ws = load_workbook(BytesIO(X.make_excel(doc))).active
check('Excel: Customer and Site on rows of their own', ws.cell(4, 1).value == 'Customer' and ws.cell(4, 2).value == 'EXAMPLE CO' and ws.cell(5, 1).value == 'Site' and ws.cell(5, 2).value == 'Example Mill'
      and ws.cell(6, 1).value == 'Origin' and ws.cell(9, 1).value == 'Requested by' and ws.cell(9, 2).value == 'User QA', [ws.cell(r, 1).value for r in range(3, 10)])
import quotation_templates as QT  # noqa: E402
check('the job list knows the site', QT.summarize('x', '', dict(doc, sections=[]))['site'] == 'Example Mill'
      and "'site', q.p->'meta'->>'site'," in read('backend/quotation_board.py') and "'site':meta.get('site') or ''" in read('backend/quotation_board.py'))
check('an Excel job sheet: a Site row is read', "'site': 'site'" in read('backend/quotation_excel_import.py'))

# ── 2 / 3 · the quotes of the route, for every kind of job ────────────────────────────────────────────────────
check('the quotes show once the route is typed', 'function qsQuotesOn()' in wb and "for(const id of ['qtBOrigin','qtBDestination','qtBTrips','qtBCbm','qtBWeight','qtBCustomer','qtBSite'])" in wb)
check('the item asked follows the scenario (a barge is not a lorry type)', "vessel:{label:'Vessel / barge'" in wb and "container:{label:'Containers'" in wb and "lcl:{label:'Cargo (LCL)'" in wb
      and "air:{label:'Air cargo'" in wb and 'data-kind="${esc(qsKind()||\'any\')}"' in wb)
check('a container job compares the equipment of step 4 when nothing is typed', "qsKind()==='container'?String(QS.eq||'').trim()" in wb)
# 1C85: quote records are not reviewed any more — review a supplier's quote, use a rate, open it
check('review a supplier\'s quote, use a rate, open it', 'data-lqp-open' in lp and 'data-lqp-use' in lp and 'data-lqp-openq' in lp
      and 'async function qsPost(url,body)' in wb)
check('the job gets one section per kind', "const SECTION={lorry:'Lorry transport',vessel:'Vessel / barge',container:'Freight'" in lp and "t.section||'Lorry transport'" in wb
      and 'd.meta.vessel=' in wb)
check('the scenario\'s own fee for what the quotes give is unticked (barge, freight …), never port or customs charges',
      'function qsIsQuoteFee(f,kinds' in wb and 'const QS_NOT_FREIGHT=' in wb)

# ── 4 · Analysis top to bottom ────────────────────────────────────────────────────────────────────────────────
check('Analysis: a section\'s total under its fees', 'function secTotal(g,list,tk)' in ja and 'body+=secTotal(sec,list,tk)' in ja and "S.mode==='quoted'?'Total':'Total as quoted'" in ja)
check('Analysis: the grand total is the last line (fees, discount, SST, fumigation & insurance above it)', '<tfoot>${foot}</tfoot>' in ja and "footRow('ja-foot-adj','Discount'" in ja
      and "footRow('ja-foot-adj','SST'" in ja and '+grandRow;' in ja and '</tr>${grandRow}</thead>' not in ja)
# 1C85: kept in view it covered the lines above it — it is the last line and scrolls with the table
check('Analysis: the grand total is the last line and does not cover the lines above it', 'html body .ja .ja-table tfoot tr.ja-grand>*{position:static;' in jacss and 'html body .ja .ja-table tfoot tr>*{position:static}' in jacss)

# ── 5 · Quote records redone ─────────────────────────────────────────────────────────────────────────────────
# 1C85: the tiles became a Status filter beside the search (each with its count)
check('a status filter: all, valid, ending in 30 days, expired, withdrawn', "UI.field('Status', 'data-qfs', states.map" in qr and "['Soon', `Ending in ${SOON} days`" in qr and "f === 'Soon' ? isSoon(x)" in qr and '[k, w, count(k), tone, t]' in qr)
# 1D20: the validity stands beside the comparison, on the page of the route
check('the validity of the quotations compared: a bar each, today a line', 'class="qr-cx-dates"' in qr and 'today marked' in qr)
check('records by route: each route with a line for every cargo, its lowest of today and until when', 'function byRoute(list)' in qr and 'function routesHtml(list)' in qr and 'function loadLine(r, g, o)' in qr and 'const figures = ' in qr)
check('the record: days left, its rates against the other suppliers of the route', 'function validityHtml(x)' in qr and 'function compareHtml(x)' in qr and 'Other suppliers on this route' in qr)
check('no record yet: what a quote record is and how to add one', 'function onboardHtml()' in qr and 'No quote records yet' in qr)
check('a phone: a card a row, nothing wider than the screen', '.ql[data-w="s"]' in read('web/quote_data_ui.css') and '.qr-app .qr-fees,.qr-app .qr-fsec,.qr-app .qr-fee{grid-template-columns:minmax(0,1fr)}' in qrcss)

# ── Lorry Quotes in the place of Request ───────────────────────────────────────────────────────────────────────
check('the menu: Procurement › Jobs, AI Verification, Lorry Quotes · Shipping › Work Orders, Packing List, Deliveries',
      "navTree={quote:['quotation','verification','lorry','request'],wo:['workorder','packing','delivery']}" in nav and "views:['quotation','verification','lorry']" in pb
      and "views:['workorder','packing','delivery']" in pb and '#bmSideMenu .viewtabs > .viewtab[data-view="lorry"]{order:14!important}' in read('web/left_nav.css'))
check('Request leaves the menu; its page is the Quote records tab', "btn.style.setProperty('display','none','important')" in rv and 'data-rq="compare"' in rv and 'data-lq-tab="records"' in lv
      and 'window.BMRequestView.records()' in lv and 'function records()' in rv)
check('old links still work (a record from a job, a request from a link)', 'function openQuoteRecord(id)' in rv and 'function openRequest(id)' in rv)
check('Lorry Quotes has a colour in the menu (the page in use was invisible in the light theme)', '.viewtab[data-view="lorry"]{--nav:#4579e6}' in read('web/left_nav.css'))

print('test_v1c84.py: %d checks passed' % passed)
