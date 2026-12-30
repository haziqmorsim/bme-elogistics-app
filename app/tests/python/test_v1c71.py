"""1C71 — the Analysis charts (one fee for ONE unit over time, Quotes · Invoices · Both, every point clickable with its
details and where to open it, each supplier's last quote / last invoice in RM per km), the search that reads whole
sentences (every list, Journey, Manage fees, and Ctrl K across the lists with "Show all …" and the fee records), and the
fixes found checking the whole system (the Analysis on a narrow screen, the job's fields on a phone, the quick-add bar,
the job list scrolling sideways, "+ incl." covering the total). Synthetic data only."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:400]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


ja, jacss = read('web/job_analysis.js'), read('web/job_analysis.css')
ss, jsrch, find = read('web/bm_smart_search.js'), read('web/bm_journey_search.js'), read('web/bm_find.js')
qwb, jobs_css, idx, qhtml = read('web/quotation_workbench.js'), read('web/jobs_1c69.css'), read('web/index.html'), read('web/quotation_workbench.html')

# ── Analysis · over time: one fee, every price for ONE unit ───────────────────────────────────────────────────────
check('over time is for one unit — "Compare at" × 3 is the table\'s only (no line adds up several trips)',
      ("if(row)list.forEach((s,i)=>{const c=cell(row,s);if(c.kind==='price'){out[i].now=c.unit;" in ja or "const c=nowOf(a,s);if(c){out[i].now=c.unit;" in ja) and 'p.v*=mult' not in ja and 'x.now*=mult' not in ja
      and "RM per ${uom?esc(uom):'unit'} · over time`" in ja)
check('the unit is written on the axis (RM / TRIP), from the left edge', '<text class="ja-unit" x="2" y="${pt-14}">${esc(perWord(unit))}</text>' in ja and "'RM / '+(u||'unit')" in ja and '.ja-svg .ja-unit{' in jacss)
check('Quotes · Invoices · Both (remembered); the line runs through the quotes, an invoice is a dot',
      'data-ja-kind="${k}"' in ja and "localStorage.setItem('bm_ja_kind',S.kind)" in ja and "const onLine=pts.filter(q=>q.p.inv===lineInv)" in ja   # 1C76
      and "const showQ=()=>S.kind!=='inv',showI=()=>S.kind!=='quote';" in ja)
check('the period: 3M · 6M · 12M · 24M · All (1C76); ◆ This job sits with the supplier chips',
      "[['3','3M','The last 3 months'],['6','6M','The last 6 months'],['12','12M','The last 12 months'],['24','24M','The last 24 months'],['all','All','Every date']]" in ja
      and 'class="ja-nowchip" data-ja-now' in ja and "b.hasAttribute('data-ja-now')" in ja)
check("today's quotes named at the end with their price, spread apart rather than left out",
      '<tspan class="v">${short(e.s.now)}' in ja and 'for(let i=1;i<E.length;i++)if(E[i].y-E[i-1].y<14)E[i].y=E[i-1].y+14;' in ja)

# ── Analysis · every point clickable ─────────────────────────────────────────────────────────────────────────────
check('a click on a point: its details (price, as billed, route, project, equipment, where from, this job against it — 1C76: in the Details card)',
      'function popHtml(h,plot)' in ja and "<span>${h.inv?'Billed':'Quoted'} ${fmtQty(h.qty)}" in ja and "cmpCell('This job vs this',h.nowV,h.v,'')" in ja and '.ja-pop{position:absolute' in jacss)
check('… and where to open it, in a new tab: the job, the invoice check, the invoice in Journey',
      "out.push({href:'index.html#open=quotation:'+m[1]" in ja and "out.push({href:'index.html#open=verification:'+m[1]" in ja
      and "href:'index.html?journeyInvoice='+encodeURIComponent(h.ref)" in ja and 'target="_blank" rel="noopener"' in ja)
check('keyboard: the arrows go from point to point, Enter opens the card, Esc closes it first',
      "['ArrowRight','ArrowLeft','ArrowUp','ArrowDown','Home','End'].includes(k)" in ja and "if((k==='Enter'||k===' ')&&cur>=0)" in ja
      and "const box=plotOfPop(el.querySelector('.ja-pop'));if(box&&closePop(box))" in ja)
check('pointing at a supplier (a point, its chip, its row) brings it in front; a point keeps its ring when picked',
      'function focusK(k)' in ja and '.ja-svg.focus [data-k]:not(.hl){opacity:.16}' in jacss and '.ja-svg .ja-selring.on{opacity:.9}' in jacss
      and "el.addEventListener('pointerover',e=>{" in ja)
check('a picked point stays picked when the chart is drawn again (a resize, the prices read again)',
      "if(S.sel&&S.sel.plot===plot){const h=hits.find(x=>x.key===S.sel.key);if(h)openPop(box,plot,h,true);else closePop(box)}" in ja)

# ── Analysis · by km: the last quote and the last invoice ──────────────────────────────────────────────────────────
check('by km: each supplier now, at its last quote and its last invoice — RM / km, with the date and the km',
      "<th scope=\"col\">Last quote · RM / km</th><th scope=\"col\">Last invoice · RM / km</th>" in ja
      and "const lq=mine.filter(p=>!p.inv).pop(),li=mine.filter(p=>p.inv).pop();" in ja and '${fmtDate(p.date)} · ${fmtKm(p.km)} km' in ja)
check("the km card stays short: the distance's route under the details; an invoice from the invoice check names its job",
      '<p class="ja-pop-note">${esc(h.kmLabel)}</p>' in ja and '.ja-pop .ja-pop-note{' in jacss and "?'Job':'Project'" in ja
      and "let from=h.label||(km?h.source:'');" in ja and 'Chosen in ${h.ref}' in ja)
check('1C76: the details have a card of their own under the chart (they covered the chart) — the chart keeps a ring on the point',
      "const popHost=()=>document.querySelector('#jaPage .ja-detail .ja-dslot');" in ja and '<section class="ja-detail" aria-label="Details">' in ja
      and "html body .ja .ja-detail .ja-pop{position:static;" in jacss)
check('on a narrow window each card keeps its full height (the chart ran out of its card)', '.ja-body{grid-auto-rows:max-content;align-content:start}' in jacss)
check('… a click on one shows that trip on the chart (the same key in the table and the chart)',
      'data-ja-pick="${plot}" data-key="${esc(hitKey(k,p))}"' in ja and 'function pickPoint(plot,key)' in ja and 'const hitKey=(k,p)=>' in ja)
check("a lorry's size written the way people do (10T · 20ft, a container of the same length not twice)", 'function sizeOf(x){' in ja)
check('the Analysis on a narrow window or a phone: one card above the other (a later rule had undone it)',
      '@media (min-width:861px){.ja-body{grid-template-columns:minmax(0,46fr) minmax(0,54fr)}}' in jacss
      and '\n.ja-body{grid-template-columns:minmax(0,46fr) minmax(0,54fr)}' not in jacss)

# ── the history points say where they came from (the card opens it) ───────────────────────────────────────────────
import cost_history
import trip_requests as T
U1, U2 = '11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222'


def q(uid, n, date, rows):
    return {'id': uid, 'quotationNumber': 'Q-X' + n, 'meta': {'date': date, 'origin': 'Example Yard', 'destination': 'Example Port', 'project': 'PB1234'},
            'suppliers': [{'id': 'a', 'name': 'Example Haulage'}],
            'sections': [{'rows': [{'id': 'r%d' % i, 'name': nm, 'bids': {'a': {'rate': str(ra), 'qty': str(qt), 'uom': u, 'fx': '1'}}}
                                   for i, (nm, ra, qt, u) in enumerate(rows)]}]}


E = cost_history.normalise_sources(quotations=[q(U1, '1', '2026-01-05', [('Transportation — 20T 40ft', 1000, 2, 'TRIP'), ('THC 20GP', 650, 1, 'CNTR')]),
                                               q(U2, '2', '2026-06-05', [('Transportation — 20T 40ft', 1100, 1, 'TRIP'), ('THC 20GP', 700, 1, 'CNTR')])])
res = cost_history.search(E, fee='THC 20GP', origin='Example Yard', destination='Example Port', locks=('route',))
check('the cost history search returns each result\'s id (Q<job>:<row>:<supplier>)', any(str(r.get('id', '')).startswith('Q' + U1 + ':') for r in res['results']), res['results'][:2])
h = T.history(E, 'Example Yard', 'Example Port', '20T 40ft')
pts = [p for s in h['suppliers'] for p in s['points']]
check('vehicle history points: id, quantity and amount as billed, where from', pts and all(p['id'].startswith('Q') and 'qty' in p and 'net' in p and 'label' in p for p in pts)
      and any(p['qty'] == 2 and abs(p['net'] - 2000) < 0.01 for p in pts), pts)
fh = T.fee_history(E, 'THC 20GP', 'Example Yard', 'Example Port', '20GP', 'CNTR')
fpts = [p for s in fh['suppliers'] for p in s['points']]
check('fee history points too', fpts and all(p['id'].startswith('Q') and p['label'].startswith('Job Q-X') for p in fpts), fpts)   # 1C75: 'Job …'

# ── by km: an invoice checked in AI Verification (not posted to Journey yet) counts, as it does over time ────────────
import quotation_price_history as QPH
RV = 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa'


def review(rid, stage, line_status, ref, date, net, posted=None):
    return {'id': rid, 'workflowStage': stage, 'supplier': 'Example Haulage', 'invoiceRef': ref, 'invoiceDate': date, 'origin': 'Example Yard', 'dest': 'Example Port',
            'quotationNumber': 'Q-X1', 'lines': [{'id': 'l1', 'description': "20' Open Truck", 'netRM': net, 'quantity': 1, 'uom': 'TRIP', 'status': line_status,
                                                 'amountVerified': True, 'routeVerified': True, 'postedId': posted}]}


E3 = cost_history.normalise_sources(reviews=[review(RV, 'COO_APPROVED', 'VerifiedQuotation', 'INV-EX-5100', '2026-04-03', 4520),
                                             review('bbbbbbbb-2222-4222-8222-bbbbbbbbbbbb', 'MANAGER_REVIEW', 'Pending', 'INV-EX-5101', '2026-05-03', 4610),
                                             review('cccccccc-3333-4333-8333-cccccccccccc', 'COO_APPROVED', 'VerifiedQuotation', 'INV-EX-5102', '2026-06-03', 4700, posted='fee-1')])
rr = QPH.review_rows(E3)
check('review rows: a line not posted yet (a posted one is in the ledger already, never twice)',
      [r['invoiceRef'] for r in rr] == ['INV-EX-5100', 'INV-EX-5101'] and all(r['id'].startswith('R') and r['basis'] == 'ACTUAL' for r in rr), rr)
check('… an approved line is verified evidence, one still being checked is a guide only',
      rr[0]['verificationId'] == RV and rr[0]['sourceDocument'] == 'Invoice check (approved)' and rr[1]['verificationId'] == ''
      and rr[1]['sourceDocument'].startswith('Invoice check (not approved yet)'), rr)
ans = QPH.query(rr, fee="20' Open Truck", origin='Example Yard', destination='Example Port', uom='TRIP', length_ft='20FT')
got = {x['invoice']: x for x in ans['comparable'] + ans['review']}
check('… the price history reads them: the approved one compared, the other a guide; the card can open the check',
      got['INV-EX-5100']['comparable'] and got['INV-EX-5100']['id'].startswith('R' + RV) and got['INV-EX-5101']['miss'] == 'unverified'
      and got['INV-EX-5100']['kind'] == 'invoice', ans)
srv = read('server.py')
check('only the Analysis asks for them (reviews=1), and for more trips (limit, at most 150) — the invoice check and the one-line check as before',
      "if val('reviews')=='1':" in srv and 'limit=max(5,min(int(val(\'limit\') or 25),150))' in srv and ",reviews:'1',limit:'120'})}" in ja
      and "reviews" not in read('web/invoice_verification.js').split('/api/quotation-history?')[1][:300])

# ── the search reads whole sentences ─────────────────────────────────────────────────────────────────────────────
check('the words around what is looked for (English, Malay) and the phrases (can you, show me, I want to see, may I …)',
      "const FILLER_RX=" in ss and "'show find search get give list see view display open want" in ss and 'saya aku kami kita anda' in ss)
check('the same thing written another way: 20\' = 20ft = 20 foot, 10 ton = 10T, 40 HQ = 40HC; one ↔ many; lorry = truck',
      'function normSizes(s){' in ss and "const SAME=[['lorry','lorries','truck','trucks','lori']" in ss and 'function wordForms(w){' in ss)
check('the name of the list is a filler word on that list, and says where to look in Ctrl K', 'const KINDS={quotation:' in ss and "const own=opt&&opt.own||'quotation';" in ss)
check('a word no record has is left out — and said so (Left out: …); only unknown words: nothing found, not everything',
      'function relax(P,recs){' in ss and '// only unknown words (with at most the name of a list): nothing found' in ss and 'Left out: <b>' in ss)
check('a little Chinese (从 … 到 …, 上个月, 3月, 工单) — read, never shown', 'const ZH=[' in ss and 'if(/[\\u3400-\\u9fff]/.test(t))for(const [rx,to] of ZH)' in ss)
check('"waiting for invoice" stays a status (not the invoices list)', "' waitingforinvoice '" in ss and 'waitingforinvoice)\\b/i' in ss)
check('"last week" and "yesterday" are dates', "label:'Last week'" in ss and "label:'Yesterday'" in ss)
for page, src, own in (('Work orders', read('web/workorders.js'), "{own:'workorder'}"), ('Deliveries', read('web/deliveries.js'), "{own:'delivery'}"),
                       ('Request', read('web/trip_requests.js'), "{own:'request'}"), ('Quote records', read('web/quote_records.js'), "{ own: 'quote' }")):
    check(page + ': its list says which list it is (its name is a filler word there)', own in src)
check('Jobs: an unknown word is left out and said so; a sentence finds the jobs',
      "if(!out.length&&S.relax){const R=S.relax(q,items.map(libRecord));" in qwb and "Left out: <b>${esc(q.ignored.join(', '))}</b>" in qwb
      and "own:'quotation'" in qwb and '.lib-u-ign{' in jobs_css)
check('Journey and Manage fees: a sentence too; a misspelt word among others left out (its own chip with its ×)',
      "own:'fees'" in jsrch and 'if(plain&&!left)P=null;' in jsrch and "part.kind === 'ignored' ? 'Left out'" in read('web/bm_filters_1c51.js'))

check('Malay dates and lists (bulan lepas, minggu ini, bulan Mac, arahan kerja, penghantaran, invois); "deliver" and "kerja" are words around',
      'const MS=[' in ss and 'for(const [rx,to] of MS)t=t.replace(rx,to);' in ss and "'deliver ship send '" in ss and "'kerja rekod maklumat butiran'" in ss)
check('"waiting for approval", "pending the COO approval", "to approve": all of it the status',
      "(?:(?:waiting|awaiting|pending|needs?)\\s+(?:for\\s+)?|for\\s+)(?:(?:the\\s+)?(?:manager|coo)(?:'s)?\\s+)?approvals?" in ss)
check('"from Sample Freight" alone, no place of that name: a supplier (words), not a route; "to sibu blahblah": the route and a word',
      "if(!r.bare&&opt.places&&opt.places.length&&!(f&&t)){const side=f||t,w=side.split(' ');let best=0;" in ss)
check('a month inside a name ("MEI HUA TRANSPORT"): read again as a word when the dates find nothing (lists, Ctrl K, Journey)',
      "if(P.period&&P.period.word&&P.opt&&H.some(h=>hasWord(h,P.period.word))){const Q=parse(P.raw,{...P.opt,bareMonth:false});return relax(Q,recs)||Q}" in ss
      and "if(!R.some(r=>fits(r,P,rest))&&R.some(r=>has(r,P.period.word)))" in jsrch)
check('a work order\'s stage is searchable: "unsigned", "on the road", "to issue", "delivered" (the list and Ctrl K)',
      "const STAGE_WORDS={Draft:'to issue draft not issued','To sign':'to sign unsigned not signed'" in read('web/workorders.js')
      and "x.status==='Issued'&&!x.signed?'to sign unsigned not signed'" in find)

# ── Ctrl K: one search for the whole workspace ───────────────────────────────────────────────────────────────────
check('Ctrl K reads the query the way the lists do: which list, route, dates, status, words; the line says what it understood',
      'function understood(q){' in find and "SS.parse(q,{today:todayIso(),own:'all',places:[...places]})" in find and '<div class="bmf-understood" role="status">' in find
      and "ignoreStatus:s.k!=='quotation'" in find)
check('… "Show all N in <list>" opens the list itself with the same search', 'function openList(k,q){' in find and 'title:`Show all ${h.length} in ${s.label}`' in find
      and 'list:async q=>{if(!$(\'#quoteEditor\').hidden)await saveThenLeave();' in qwb)
check('… the fee records (Journey) counted, one line opens them with the same search', 'function feeCount(q){' in find and 'function openFees(q){' in find)
check('… English only on the page (the Chinese is read in the search reader, not written)', not re.search(r'[一-鿿]', find))

# ── the system check: the job page ────────────────────────────────────────────────────────────────────────────────
check('the quick-add bar takes one row each on a narrow window (Quick add fee was off the screen)',
      '@media (max-width:900px){#quoteEditor .worksheet-command-bar{grid-template-columns:minmax(0,1fr)!important}' in jobs_css)
check("the job's header fields keep to the card on a phone", '@media (max-width:700px){#quoteEditor .project-fields{grid-template-columns:minmax(0,1fr)!important}' in jobs_css)
check('the job list does not scroll sideways (its icon buttons hold their hidden labels)',
      'html body #quoteLibrary .quotation-row-actions .qa-icon{position:relative}' in jobs_css and 'html body #quoteLibrary .library-list-scroller{position:relative}' in jobs_css)
check('"+ incl." is a small round + in the corner — it covered the first digits of the total',
      "html body #quoteEditor .quote-grid td.amount .qi-add:not(.hint)::before{content:'+'" in jobs_css)

# ── fresh files ───────────────────────────────────────────────────────────────────────────────────────────────────
check('the changed files load fresh (1C71 or later)', all(re.search(re.escape(x) + r'\?v=1C(7[1-9]|[89]\d)', qhtml) for x in ('job_analysis.js', 'job_analysis.css', 'quotation_workbench.js', 'jobs_1c69.css', 'bm_smart_search.js'))
      and all(re.search(re.escape(x) + r'\?v=1C(7[1-9]|[89]\d)', idx) for x in ('bm_smart_search.js', 'bm_journey_search.js', 'bm_filters_1c51.js', 'bm_find.js', 'bm_find.css')) and re.search(r'quotation_workbench\.html\?v=1C(7[1-9]|[89]\d)', idx)
      and all(re.search(r"const V='1C(7[1-9]|[89]\d)'", read('web/' + f)) for f in ('workorder_view.js', 'request_view.js', 'delivery_view.js')))

print('%d checks passed' % passed)
