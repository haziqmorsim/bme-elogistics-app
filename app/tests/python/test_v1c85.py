"""1C85 — Quote records in the forwarders' format (the route and shipment, the cargo quoted, fees under their headings, each
a rate per W/M, CBM, B/L, set, trip … with a minimum, SST, if incurred / at cost / to be advised, or an alternative) and
what a quotation comes to; many quotations kept tidy; a quotation of a supplier that already has one on the route is
reviewed rate by rate (up / down / new / left out) and replaces it only with a reason — the managers and the COO are
e-mailed; the same for Lorry Quotes; "Quote Data" in the menu; Start a job takes whole quotations of the route; Analysis
compares fumigation and insurance on their own. Synthetic data only."""
import json
import os
os.environ['BM_AI_ANSWER_CACHE'] = 'off'   # 1C85 (5): made-up AI answers are never kept between test runs
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:700]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


qr, qrcss, calc, diffjs, lq, lqcss, lp, wb, wbh, ja, jacss, lv, rv, nav, pb, idx, srv, wn, notify = (read('web/quote_records.js'), read('web/quote_records.css'), read('web/quote_record_calc.js'),
    read('web/quote_diff.js'), read('web/lorry_quotes.js'), read('web/lorry_quotes.css'), read('web/job_lorry_pick.js'), read('web/quotation_workbench.js'), read('web/quotation_workbench.html'),
    read('web/job_analysis.js'), read('web/job_analysis.css'), read('web/lorry_view.js'), read('web/request_view.js'), read('web/left_nav.js'), read('web/bm_phone_bar.js'), read('web/index.html'),
    read('server.py'), read('backend/workflow_notify.py'), read('web/bm_notify.js'))

# ── files, English only, loaded afresh ─────────────────────────────────────────────────────────────────────
for f in ('web/quote_records.js', 'web/quote_records.css', 'web/quote_record_calc.js', 'web/quote_diff.js', 'web/lorry_quotes.js', 'web/lorry_quotes.css', 'web/job_lorry_pick.js',
          'web/quotation_workbench.js', 'web/job_analysis.js', 'web/job_analysis.css', 'web/lorry_view.js', 'web/request_view.js', 'web/left_nav.js', 'web/bm_phone_bar.js',
          'backend/quote_records.py', 'backend/quote_changes.py', 'backend/lorry_quotes.py', 'backend/workflow_notify.py', 'backend/ai_quote_read.py'):
    check('English only: ' + f, not re.search('[㐀-鿿]', read(f)))
check('the job page loads the calculator before the route quotes, and the new files', 'src="quote_record_calc.js?v=1C85"></script><script src="job_lorry_pick.js?v=1C85"' in wbh
      and all(re.search(re.escape(f) + r'\?v=1C8[5-9]', wbh) for f in ('quotation_workbench.js', 'job_analysis.js', 'job_analysis.css', 'quotation_templates.css')))
check('Quote records loads the diff and the calculator before itself', "...(window.BMQuoteDiff?[]:['quote_diff.js']),...(window.BMQuoteCalc?[]:['quote_record_calc.js']),...(window.BMQuoteData?[]:['quote_data_tools.js']),'quote_records.js'" in rv)
check('the hub loads the new menu', all(re.search(re.escape(f) + r'\?v=1C8[5-9]', idx) for f in ('left_nav.js', 'bm_phone_bar.js', 'lorry_view.js', 'request_view.js', 'bm_notify.js')))

# ── "Quote Data" in the menu, Quote records first ──────────────────────────────────────────────────────────
check('the menu says Quote Data', "btn.textContent='Quote Data'" in lv and "labels={lorry:'Quote Data'," in nav and 'Quote Data' in pb)
check('its tabs: Quote records | Lorry Quotes (Quote records first, on both pages)',
      lv.index('data-lq-tab="records"') < lv.index('data-lq-tab="lorry" aria-selected') and rv.index('data-rq="records" aria-selected="true">Quote records') < rv.index('data-rq="lorry"'))
check('it opens on the tab used last — Quote records the first time', "return t==='lorry'||t==='fixed'?t:'records'}" in lv
      and "if(b.dataset.view==='lorry'){e.preventDefault();e.stopImmediatePropagation();open();}" in lv and "localStorage.setItem('bm.qd.tab','records')" in rv)

# ── Quote records: the forwarders' format ──────────────────────────────────────────────────────────────────
check('the form: scan first, then supplier, route and shipment, the quotation, the cargo and their total, the fees under headings',
      all(k in qr for k in ('Supplier name <em>*</em>', 'From <em>*</em>', 'To <em>*</em>', "sel('mode', MODES", "sel('direction', ", 'name="term"', 'name="pol"', 'name="pod"', 'name="consignee"',
                            'name="cargo.cbm"', 'name="cargo.kg"', 'name="qt.total"', 'data-secname', 'data-qa="addsec"', 'function feesHtml(f)')))
check('a fee: rate per unit, minimum, currency and exchange rate, SST, charged always / if incurred / at cost / to be advised, alternative, note',
      all(k in qr for k in ('data-lf="uom"', 'data-lf="min"', 'data-lf="currency"', 'data-lf="fx"', 'data-lf="sst"', 'data-lf="cond"', 'data-lf="alt"', 'data-lf="note"', "['tba', 'To be advised']")))
check('a live check of the fees against the supplier\'s own total', 'function checkHtml(f)' in qr and 'the same as their total' in qr and "host.querySelector('#qrCheck')" in qr)
check('scanning: AI reads the whole quotation; without AI, the fee lines of the text (no addresses, phones or totals)',
      ("fetch('/api/quote-records/read'" in qr or "post('/api/quote-records/read')" in qr) and 'const NOISE=' in qr.replace(' = ', '=') and 'BMQuoteAligner.parseText(latest)' in qr
      and "rm=re.fullmatch" in srv and "url=='/api/quote-records/read'" in srv.replace(' ', ''))
check('the record: shipment facts, the fees under headings with what each comes to, another cargo, the check, the terms',
      'function feesTable(x, cargo)' in qr and 'data-qcalc="cbm"' in qr and 'The supplier’s own total' in qr and 'qr-terms' in qr and "fact('Ports', ports)" in qr)
calc = open(os.path.join(ROOT, 'web', 'quote_record_calc.js'), encoding='utf-8').read()
check('other suppliers of the route compared for the same cargo, by kind of fee (one list, shared with Start a job), lowest marked',
      'function compareHtml(x)' in qr and 'calc.BUCKETS' in qr and 'const BUCKETS' not in qr and 'const BUCKETS =' in calc and 'bucketOf' in calc
      and "'Freight & surcharges'" in calc and "'Customs & documents'" in calc and '<em>lowest</em>' in qr)

# ── many quotations kept tidy ─────────────────────────────────────────────────────────────────────────────
# 1C85: a route opens into a table of all its quotations; open or fold every route
check('routes fold; an open route lists its quotations in a table; open or fold every route', 'data-qfold=' in qr and 'class="qr-rtable"' in qr and "a === 'openall'" in qr and 'MAX_IN_ROUTE' not in qr)
check('an order: valid first, cheapest, newest, supplier; a mode filter', 'data-qsort' in qr and "cheap: (a, b)" in qr and 'data-qmode' in qr and '(!S.mode || x.mode === S.mode)' in qr)
check('the timeline: a window (6 months, 1 year, 2 years, all), one line per route, folded by itself past 16 quotations',
      "['6m', '6 months']" in qr and 'data-qgfold=' in qr and 'qr-g-stack' in qr and 'S.list.length > 16' in qr and "localStorage.setItem('bm.qr.grange'" in qr)
check('the 1C84 timeline is kept; the tiles are a Status filter', 'function ganttHtml(list)' in qr and 'qr-g-bar st-${k}' in qr and '--qr-now:${now}%' in qr and 'data-qstatus' in qr)
check('a phone: the form never wider than the screen', '.qr-app .qr-fees,.qr-app .qr-fsec,.qr-app .qr-fee{grid-template-columns:minmax(0,1fr)}' in qrcss
      and '@media (max-width:900px){.qr-app .qr-body{grid-template-columns:minmax(0,1fr)}' in qrcss)

# ── a conflict: replace with a reason, rate by rate ────────────────────────────────────────────────────────
check('the same supplier on the same route: shown while filling in, asked on saving', 'function conflictsOf(f)' in qr and 'class="qr-conflict"' in qr
      and "if (!f.id && asNew !== true) { const c = conflictsOf(f); if (c.length) { repOpen(f, c); return; } }" in qr)
check('the review: each fee beside the one it replaces (up, down, unchanged, new, left out), the whole quotation before and after, the reason required',
      'Overwrite ${esc(x.recordNo)} with the new quotation?' in qr and 'D.diff(x.lines, g.lines)' in qr and 'D.chips(sum)' in qr and 'qr-mtot' in qr
      and 'Why is it replaced?' in qr and 'data-rep="go"' in qr and 'data-rep="keep"' in qr and '/replace`' in qr)
check('the managers and the COO are told, and the toast says who', 'The managers and the COO get an e-mail' in qr and 'e-mailed' in qr and "'told':self._tell_replaced('quote'" in srv.replace(' ', '').replace('"', "'") or "return self.respond(200,{'record':" in srv)
check('a scan on the record opens the full form with its supplier and route, then the review', 'function scanReplace(' in qr and 'replaceOf: x.id' in qr and "'Replace ' + esc(f.replaceNo" in qr)
check('the history shows what each replacement changed', 'qr-hist-tot' in qr and 'h.changeSummary' in qr and 'qr-hist-ch' in qr)
check('Lorry Quotes: a new or renewed quotation of a haulier that has one — replace it (rate by rate, a reason) or keep both',
      'function lqConflicts(d,exceptId)' in lq and "call('/'+R.x.id+'/replace'" in lq and 'data-lq-rwhy' in lq and 'Keep both' in lq and 'function lqHistHtml(q)' in lq
      and "rq=re.fullmatch(r'/api/quotation-lorry-quotes/([a-fA-F0-9-]{36})/replace',url)" in srv)
check('the diff knows a fee under its heading, and a rate on one side only', "const sec = x => norm(x.section)" in diffjs and "'other'" in diffjs)
check('the bell opens the quote record or the lorry quote', "kind 'quote'" in notify or ("'quote'" in notify and 'openQuoteRecord' in notify) and '#open=(verification|quotation|quote)' in notify)
check('the e-mail subject: which quotation, which supplier, from where to where', "f\"{what} {label} replaced\"" in wn and "str(info.get('route') or '')" in wn and "('Total', info['total'])" in wn)

# ── Start a job: whole quotations of the route ─────────────────────────────────────────────────────────────
check('Start a job lists the whole quotations of the route, for this job\'s cargo, the lowest marked', 'function wholeHtml()' in lp and 'data-lqp-whole' in lp and 'For this job' in lp
      and 'function jobCargo()' in lp)
check('ticked: all their fees into the job — the same fee of each supplier on one row, the quote kept with each rate', 'function wholeChosen()' in lp and "src:'qr'" in lp
      and "kind:'quote'" in lp and 'the minimum charge applies' in lp)
check('… fees only if incurred, at cost, to be advised and alternatives are not brought in', "if(l.cond||l.alt||!(l.rate>0))return;" in lp)
check('… a fee a supplier does not charge is N/A; its SST comes with it', 'notApplicable:true' in wb and 'sp.sstAmount=String(' in wb and "t.kind==='quote'?{qty:t.dqty" in wb)
check('… the scenario\'s own fee given by a whole quotation is unticked', 'function qsIsQuoteFee(f,kinds,fams)' in wb and 'fams.has(fa)' in wb)

# ── Analysis ──────────────────────────────────────────────────────────────────────────────────────────────
check('Analysis: Job sections | Fumigation & insurance — other suppliers compared there, not in the forwarders\' columns',
      'data-ja-group' in ja and 'function svcView(svc)' in ja and 'Fumigation &amp; insurance' in ja or 'Fumigation & insurance' in ja)
check('the grand total is the last line and does not cover what is above it', 'html body .ja .ja-table tfoot tr.ja-grand>*{position:static;' in jacss)
check('the services table keeps the place of the cursor when it is drawn again', 'let svcDrawn=' in wb and 'n.focus();try{n.setSelectionRange(k.s,k.e)}' in wb)

# ── the server side, on the TEST database ─────────────────────────────────────────────────────────────────
import quote_changes as QC  # noqa: E402
old = [{'section': 'Origin', 'type': 'BL fee', 'rate': 50, 'uom': 'BL'}, {'section': 'Destination', 'type': 'BL fee', 'rate': 80, 'uom': 'BL'},
       {'type': 'Storage', 'rate': None, 'uom': 'DAY', 'cond': 'if'}, {'type': 'Forwarding fee', 'rate': 120, 'uom': 'SET'}]
new = [{'section': 'Destination', 'type': 'BL fee', 'rate': 90, 'uom': 'BL'}, {'section': 'Origin', 'type': 'BL fee', 'rate': 50, 'uom': 'BL'},
       {'type': 'Storage', 'rate': 12, 'uom': 'DAY'}, {'type': 'Ocean freight', 'rate': 95, 'uom': 'W/M'}]
ch = QC.diff(old, new)
by = {(c['type'], c['section']): c for c in ch}
check('the same fee under the same heading is compared', by[('BL fee', 'Destination')]['dir'] == 'up' and by[('BL fee', 'Destination')]['old'] == 80 and by[('BL fee', 'Origin')]['dir'] == 'same', ch)
check('a rate on one side only is "other", a new fee "new", one left out "gone"', by[('Storage', '')]['dir'] == 'other' and by[('Ocean freight', '')]['dir'] == 'new'
      and by[('Forwarding fee', '')]['dir'] == 'gone', ch)
s = QC.summary(ch)
check('the summary in words', s['up'] == 1 and s['same'] == 1 and s['new'] == 1 and s['gone'] == 1 and s['other'] == 1 and '1 up' in s['text'] and 'changed terms' in s['text'], s)
lt = QC.lines_text(ch)
check('the e-mail lines name the heading only when it is not the fee itself', any('BL fee [Destination] / bl: RM 80.00 → RM 90.00' in x for x in lt) and any('Storage / day: no rate' in x for x in lt), lt)
rec = {'sstPercent': 6, 'cargo': {'cbm': 3.2, 'kg': 1500}, 'lines': [
    {'type': 'Ocean freight', 'rate': 95, 'uom': 'W/M', 'min': 95}, {'type': 'BL fee', 'rate': 50, 'uom': 'BL', 'sst': True},
    {'type': 'Delivery', 'rate': 450, 'uom': 'TRIP', 'sst': True}, {'type': 'Tailgate', 'rate': 650, 'uom': 'TRIP', 'sst': True, 'alt': True},
    {'type': 'Storage', 'rate': None, 'uom': 'DAY', 'cond': 'if'}, {'type': 'Freight USD', 'rate': 10, 'uom': 'W/M', 'currency': 'USD', 'fx': 4.3}]}
e = QC.estimate(rec)
check('what a quotation comes to: W/M the bigger of CBM and tonnes, the minimum, SST on the fees marked, alternatives and if-incurred left out, USD at its rate',
      e == {'fees': round(95 * 3.2 + 50 + 450 + 10 * 3.2 * 4.3, 2), 'sst': round(500 * 0.06, 2), 'total': round(95 * 3.2 + 50 + 450 + 10 * 3.2 * 4.3 + 30, 2)}, e)
check('… a small cargo pays the minimum', QC.estimate({'lines': [{'type': 'Ocean freight', 'rate': 95, 'uom': 'W/M', 'min': 190}]}, {'cbm': 0.5, 'kg': 100})['total'] == 190)
check('… W/M takes the weight when it is heavier', QC.estimate({'lines': [{'type': 'F', 'rate': 100, 'uom': 'W/M'}]}, {'cbm': 1, 'kg': 2500})['total'] == 250)

import ai_quote_read as AR  # noqa: E402
r = AR.record_from({'supplier': 'Example Freight Sdn Bhd', 'quotationNo': 'EF-1', 'date': '2026-12-10', 'mode': 'LCL', 'origin': 'Example Site', 'destination': 'Example Port',
                    'cargo': {'kg': 1500, 'cbm': 3.2}, 'sstPercent': 6, 'quotedTotal': {'total': 961.2},
                    'lines': [{'section': 'Ocean freight', 'description': 'Ocean freight', 'rate': 95, 'unit': 'per m3', 'min': 95, 'currency': 'MYR', 'sst': False},
                              {'description': 'Storage', 'rate': None, 'unit': 'DAY'}, {'description': 'USD fee', 'rate': 10, 'unit': 'W/M', 'currency': 'USD', 'exRate': 4.3}]})
check('an AI reading becomes a quote record draft (a fee with no price is "to be advised")', r['supplier'] == 'Example Freight Sdn Bhd' and r['quoteRef'] == 'EF-1' and r['mode'] == 'LCL'
      and r['lines'][1]['cond'] == 'tba' and r['lines'][2].get('fx') == 4.3 and r['lines'][0]['section'] == 'Ocean freight', r)

# ── numbers by the month: J2612-01, Q2612-01 ───────────────────────────────────────────────────────────
import datetime  # noqa: E402
import job_numbers as JN  # noqa: E402
d17 = datetime.date(2026, 12, 17)
check('a new job: the year and month and a count, kept as digits an earlier copy still reads', JN.next_stored({261201, 261202, 12}, d17) == 'Q-261203'
      and JN.next_stored(set(), datetime.date(2027, 1, 2)) == 'Q-270101' and JN.next_stored({261201}, datetime.date(2026, 12, 31)) == 'Q-261202'
      and JN.next_stored(set(range(261201, 261300)), d17) == 'Q-2612100')
check('… shown as J2612-01; the older numbers as they were', JN.display('Q-261201') == 'J2612-01' and JN.display('Q-2612100') == 'J2612-100'
      and JN.display('Q-12') == 'J-12' and JN.display('Q-123456') == 'J-123456' and JN.display('Q-1234') == 'J-1234' and JN.display('Q-26121701') == 'J261217-01')
check('… typed either way it is the same job', JN.stored('J2612-01') == JN.stored('j 2612 - 01') == JN.stored('2612-01') == 'Q-261201' and JN.same('J2612-01', 'Q-261201')
      and JN.stored('J-12') == 'Q-12' and JN.stored('J261217-01') == 'Q-26121701')
check('… in the sentences the app writes, and in its answers', JN.text('Job Q-261201 approved, see Q-12') == 'Job J2612-01 approved, see J-12'
      and JN.tree({'quotationNumber': 'Q-261203', 'label': 'Job Q-261203 · selected'}) == {'quotationNumber': 'J2612-03', 'label': 'Job J2612-03 · selected'})
check('… the month is Malaysia\'s, also on a server that runs in UTC', JN.MY_TZ.utcoffset(None) == datetime.timedelta(hours=8))
import quotation_board as QB  # noqa: E402
check('a job number typed as J2612-05 is kept as Q-261205; J-1234 still works', QB.normalize_requested_number('J2612-05') == 'Q-261205' and QB.normalize_requested_number('J-1234') == 'Q-1234')
check('the job page accepts and shows it', "/^J(\\d{4}|\\d{6})-\\d{2,3}$/.test(v)" in wb and 'placeholder="Auto · e.g. J2612-01"' in wbh and 'const jnum=' in ja)
import quote_records as QRN  # noqa: E402
check('a new quote record: Q2612-01, the next Q2612-02, the next month 01 again', QRN.next_number([{'recordNo': 'QR-0007'}], d17) == 'Q2612-01'
      and QRN.next_number([{'recordNo': 'Q2612-01'}, {'recordNo': 'Q2612-02'}], d17) == 'Q2612-03'
      and QRN.next_number([{'recordNo': 'Q2612-01'}], datetime.date(2027, 1, 1)) == 'Q2701-01')
check('Q2612-01 is a quote record, not a job; J2612-01 is the job', JN.stored('Q2612-01') == '' and JN.stored('J2612-01') == 'Q-261201')

# ── second round: no reviews, delete, validity counted, the reading checked, renumbering ─────────────────────
qr = read('web/quote_records.js')
check('quote records are not reviewed any more (no block, no badge, no "Not reviewed" in Start a job)', 'BMReview.block(x' not in qr and 'BMReview.badge(x)' not in qr
      and "const revTag=s=>'';" in read('web/job_lorry_pick.js') and 'data-lqp-review=' not in read('web/job_lorry_pick.js'))
check('a quote record can be deleted for good, asked on the page', 'data-qa="delask"' in qr and 'Delete ${esc(x.recordNo)} for good?' in qr and '/delete`' in qr
      and "dm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/delete',url)" in srv)
check('the timeline: a short bar has its words beside it; no end date is a short dashed stub', "narrow ? ' narrow' : ''" in qr and 's + 21' in qr
      and 'html body .qr-app .qr-g-bar.narrow i{position:absolute;left:100%' in read('web/quote_records.css'))
check('the reader shows what adds up and what it corrected', 'qr-aicheck' in qr and 'Corrected while reading' in qr and 'Valid until counted' in qr)
AR2 = AR
v = AR2.validity({'quoteDate': '2026-11-05', 'validityNote': 'Valid for 90 days'})
check('a period written becomes the end date (90 days, 2 weeks, end of the month); nothing written stays open; a booking notice is not a validity',
      v['validFrom'] == '2026-11-05' and v['validUntil'] == '2027-02-03'
      and AR2.validity({'quoteDate': '2026-11-05', 'validityNote': '2 weeks'})['validUntil'] == '2026-11-19'
      and AR2.validity({'quoteDate': '2026-11-05', 'validityNote': 'End of the month of the quotation date'})['validUntil'] == '2026-11-30'
      and 'validUntil' not in AR2.validity({'quoteDate': '2026-11-05', 'validityNote': 'not stated'})
      and 'validUntil' not in AR2.validity({'quoteDate': '2026-11-05', 'validityNote': 'Booking 3 days before ETA'}), v)
base = {'sstPercent': 6, 'cargo': {'cbm': 0.37, 'kg': 402}, 'quotedTotal': {'before': 872, 'sst': 52.32, 'total': 924.32}, 'lines': [
    {'type': 'Ocean freight', 'rate': 370, 'uom': 'CBM', 'sst': True}, {'type': 'LSS', 'rate': 52, 'uom': 'CBM', 'sst': True},
    {'type': 'BL fee', 'rate': 50, 'uom': 'BL', 'sst': True}, {'type': 'Delivery - normal truck', 'rate': 400, 'uom': 'TRIP', 'sst': True},
    {'type': 'Delivery - tailgate truck', 'rate': 600, 'uom': 'TRIP', 'sst': True, 'alt': True}]}
r1 = AR2.reconcile(base)
check('a minimum of one unit that was not read is found from their total', r1['check']['ok'] and 'a minimum of one unit' in r1['check']['fixed'] and r1['lines'][0]['min'] == 370, r1['check'])
r2 = AR2.reconcile({'sstPercent': 6, 'cargo': {'cbm': 1}, 'quotedTotal': {'total': 2979}, 'lines': [{'type': 'Freight', 'rate': 479, 'uom': 'CBM', 'sst': True}, {'type': 'Delivery', 'rate': 2500, 'uom': 'TRIP', 'sst': True}]})
check('SST read where the total has none', r2['check']['ok'] and r2['check']['fixed'] == ['no SST on these fees'], r2['check'])
r3 = AR2.reconcile({'sstPercent': 6, 'cargo': {'cbm': 2.03, 'kg': 229.8}, 'quotedTotal': {'total': 270 + 109.62 + 22.78}, 'lines': [
    {'type': 'Transportation charges', 'rate': 270, 'uom': 'TON', 'sst': True, '_amount': 270, '_tax': 16.2},
    {'type': 'Terminal handling charges', 'rate': 54, 'uom': 'W/M', '_amount': 109.62, '_tax': 6.58}]})
check('a printed line amount and tax: "1 TON" was the lorry (per trip), the tax printed means SST', r3['lines'][0]['uom'] == 'TRIP' and r3['lines'][1]['sst'] is True and r3['check']['ok'], r3)
r4 = AR2.reconcile({'sstPercent': 6, 'cargo': {'cbm': 2, 'kg': 634}, 'quotedTotal': {'total': 171.72}, 'lines': [{'type': 'LCL charges', 'rate': 54, 'uom': 'W/M', 'sst': True, '_amount': 162}]})
check('their total for another quantity (3 W/M) is read from the printed amount', r4['check']['ok'] and r4['cargo']['cbm'] == 3 and 'their total is for 3 W/M' in r4['check']['fixed'], r4)
r5 = AR2.reconcile({'sstPercent': 6, 'cargo': {}, 'quotedTotal': {'total': 999}, 'lines': [{'type': 'Freight', 'rate': 100, 'uom': 'SHPT'}]})
check('when nothing explains the difference, it says so (and the AI reads it once more)', not r5['check']['ok'] and 'printed total' in r5['check']['why'] and 'PROMPT_RECHECK' in read('backend/ai_quote_read.py'))
check('an e-mail\'s sent date is given to the reader', "'sent': _sent(ole)" in read('backend/ole_files.py') and "Sent: %s" in read('backend/ai_quote_read.py'))
import job_renumber as RN  # noqa: E402
jp = RN.plan_jobs([('a', '2026-12-02T01:00:00+00:00', {'quotationNumber': 'Q-14', 'meta': {'date': '2026-01-09'}}),
                   ('b', '2026-12-02T01:00:01+00:00', {'quotationNumber': 'Q-15', 'meta': {'date': '09/01/2026'}}),
                   ('c', '2026-12-17T03:00:00+00:00', {'quotationNumber': 'Q-261201', 'meta': {}}),
                   ('d', '2026-12-16T17:30:00+00:00', {'quotationNumber': 'Q-80', 'meta': {}}),
                   ('e', '2026-12-17T02:00:00+00:00', {'quotationNumber': 'Q-26121701', 'meta': {}})])
check('renumbering: by the job\'s date (or the Malaysian day it was made), in order, never a number in use — a number by the day too',
      jp == {'a': ('Q-14', 'Q-260101'), 'b': ('Q-15', 'Q-260102'), 'd': ('Q-80', 'Q-261202'), 'e': ('Q-26121701', 'Q-261203')}, jp)
qp = RN.plan_quotes([('x', '2026-12-17T02:00:00+00:00', {'recordNo': 'QR-0007'}), ('y', '2026-12-17T02:00:01+00:00', {'recordNo': 'Q261217-02'}), ('z', '', {'recordNo': 'Q2612-01'})])
check('… quote records by the month they were added (those numbered by the day too)', qp == {'x': ('QR-0007', 'Q2612-02'), 'y': ('Q261217-02', 'Q2612-03')}, qp)
doc = {'quotationNumber': 'Q-14', 'meta': {'basedOn': {'quotationNumber': 'Q-15'}}, 'sections': [{'rows': [{'bids': {'s': {'quote': {'src': 'qr', 'ref': 'QR-0007'}}}}]}],
       'source': {'kind': 'quotation', 'number': 'Q-15'}, 'headNote': 'Based on job Q-15 as agreed', 'notes': 'Customer Q-15 note'}
RN._walk(doc, {'Q-14': 'Q-260101', 'Q-15': 'Q-260102'}, {'QR-0007': 'Q2612-02'})
check('… what carries the numbers elsewhere is changed with them, free text is left', doc['quotationNumber'] == 'Q-260101' and doc['meta']['basedOn']['quotationNumber'] == 'Q-260102'
      and doc['source']['number'] == 'Q-260102' and doc['sections'][0]['rows'][0]['bids']['s']['quote']['ref'] == 'Q2612-02'
      and doc['headNote'] == 'Based on job Q-260102 as agreed' and doc['notes'] == 'Customer Q-15 note', doc)
check('… the old numbers are shown and searched', JN.tree({'formerNumbers': ['Q-14']}) == {'formerNumbers': ['J-14']} and '...(x.formerNumbers||[])' in wb
      and "'formerNumbers', q.p->'formerNumbers'" in read('backend/quotation_board.py') and 'job_renumber.run()' in srv)

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import quote_records as Q
    import lorry_quotes as LQ
    import workflow_notify as WN
    usr = {'id': 1, 'displayName': 'Admin QA', 'role': 'admin', 'username': 'admin@boilermech.test'}
    data = {'supplier': 'Example Forwarding 85', 'origin': 'EXAMPLE SITE 85', 'destination': 'EXAMPLE PORT 85', 'mode': 'LCL', 'direction': 'Export', 'term': 'Door to door', 'pol': 'Example Port',
            'cargo': {'pkgs': '1 case', 'kg': 1500, 'cbm': 3.2}, 'quotedTotal': {'before': 924, 'sst': 37.2, 'total': 961.2}, 'sstPercent': 6, 'quoteRef': 'EF85-1', 'validUntil': '2027-03-31',
            'lines': [{'section': 'Ocean freight', 'type': 'Ocean freight', 'rate': 95, 'uom': 'W/M', 'min': 95},
                      {'section': 'Origin', 'type': 'BL fee', 'rate': 50, 'uom': 'BL', 'sst': True},
                      {'section': 'Origin', 'type': 'Forwarding fee', 'rate': 120, 'uom': 'SET', 'sst': True},
                      {'section': 'Delivery', 'type': 'Delivery - normal truck', 'rate': 450, 'uom': 'TRIP', 'sst': True},
                      {'section': 'Delivery', 'type': 'Delivery - tailgate truck', 'rate': 650, 'uom': 'TRIP', 'sst': True, 'alt': True},
                      {'section': 'Incidental', 'type': 'Storage', 'rate': None, 'uom': 'DAY', 'cond': 'if'}]}
    rec = Q.save(data, usr)
    check('saved in the new format: shipment, cargo, their total, fees with section, unit, minimum, SST, condition, alternative',
          rec['mode'] == 'LCL' and rec['cargo']['cbm'] == 3.2 and rec['quotedTotal']['total'] == 961.2 and rec['lines'][0]['section'] == 'Ocean freight'
          and rec['lines'][0]['uom'] == 'W/M' and rec['lines'][0]['min'] == 95 and rec['lines'][4]['alt'] is True and rec['lines'][5]['cond'] == 'if' and rec['lines'][5]['rate'] in (None, 0), rec)
    check('… its fees come to the supplier\'s own total', QC.estimate(rec)['total'] == 961.2, QC.estimate(rec))
    try:
        Q.save({**data, 'quoteRef': 'X', 'lines': [{'type': 'Ocean freight', 'rate': None, 'uom': 'W/M'}]}, usr)
        check('a fee with no rate and no condition is refused', False)
    except ValueError:
        check('a fee with no rate and no condition is refused', True)
    new_lines = [dict(l) for l in data['lines'] if l['type'] != 'Forwarding fee']
    new_lines[0]['rate'] = 105
    new_lines[2]['rate'] = 420
    rep = Q.replace(rec['id'], {'quoteRef': 'EF85-2', 'validUntil': '2027-06-30', 'sstPercent': 6, 'cargo': {'kg': 1500, 'cbm': 3.2}, 'lines': new_lines, 'supplier': 'EXAMPLE FORWARDING 85 SDN BHD'},
                    'Requote: freight up from January, forwarding fee dropped', usr)
    h = rep['history'][0]
    check('replaced: the changes rate by rate kept with the history', h['changeSummary'].startswith('1 up, 1 down') and 'left out' in h['changeSummary']
          and any(c['dir'] == 'gone' and c['type'] == 'Forwarding fee' for c in h['changes']), h.get('changeSummary'))
    check('… and the whole quotation before and after for the same cargo', h['totals']['was'] == 961.2 and h['totals']['now'] == round(105 * 3.2 + 50 + 420 + 470 * 0.06, 2) and h['totals']['cbm'] == 3.2, h.get('totals'))
    rec2 = Q.get(rep['id'])
    info = {'label': rec2['recordNo'], 'route': 'EXAMPLE SITE 85 → EXAMPLE PORT 85', 'supplier': rec2['supplier'], 'reason': h['reason'], 'was': 'EF85-1', 'now': 'EF85-2',
            'changes': h['changes'], 'total': 'For 3.2 CBM · 1,500 kg: RM 961.20 → RM 834.20 (-13.2 %)', 'currency': 'RM'}
    told = WN.quote_replaced('quote', rec2['id'], info, usr)
    check('the managers and the COO are told (not the one who replaced it)', {t['role'] for t in told} >= {'manager', 'coo'} and all(t.get('name') != 'Admin QA' for t in told), told)
    import sqlite3
    con = sqlite3.connect(os.environ['BM_TEST_SQLITE'])
    row = con.execute("SELECT title, body FROM bm_notifications WHERE kind='quote' AND ref_id=? ORDER BY rowid DESC LIMIT 1", (rec2['id'],)).fetchone()
    con.close()
    check('the notice: which quotation, the supplier, from where to where, why, the total and each rate', row and rec2['recordNo'] in row[0] and 'EXAMPLE SITE 85 → EXAMPLE PORT 85' in row[0]
          and 'Why: Requote' in row[1] and 'Total: For 3.2 CBM' in row[1] and 'Ocean freight [Ocean freight]' not in row[1] and 'Forwarding fee [Origin] / set: left out' in row[1], row)
    q = LQ.create({'supplier': 'Example Haulage 85', 'validUntil': '2027-03-31', 'lines': [{'vehicle': '20T 40ft', 'rate': 1800, 'per': 'Trip'}]}, usr)
    q2 = LQ.replace(q['id'], {'supplier': 'EXAMPLE HAULAGE 85 SDN BHD', 'validUntil': '2027-06-30', 'lines': [{'vehicle': '20T 40ft flatbed', 'rate': 1950, 'per': 'Trip'}]}, 'New rates from 1 Jan 2027', usr)
    check('Lorry Quotes: replaced, the same lorry found under another spelling, +8.3 %', any(c['dir'] == 'up' and c['pct'] == 8.3 for c in q2['history'][0].get('changes') or []), [q2['history'][0].get('changes'), q2['history'][0].get('changeSummary')])
    try:
        LQ.replace(q['id'], {'supplier': 'Sample Movers', 'validUntil': '2027-06-30', 'lines': [{'vehicle': '10T', 'rate': 900, 'per': 'Trip'}]}, 'Other supplier', usr)
        check('another haulier\'s quotation cannot replace it', False)
    except Exception as ex:   # noqa: BLE001
        check('another haulier\'s quotation cannot replace it', 'save it as a new quotation' in str(ex), ex)
    # the import of supplier quotations kept as a file: once, idempotent, a requote replaces with its reason
    tmp = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8')
    json.dump({'records': [{**data, 'supplier': 'Example Import 85', 'quoteRef': 'EI-1',
                            'replaceWith': {'quoteRef': 'EI-2', 'reason': 'Requote of EI-1', 'lines': [dict(data['lines'][0], rate=99)]}},
                           {**data, 'supplier': 'Example Import 85', 'quoteRef': 'EI-3', 'replaceWith': True}]}, tmp)
    tmp.close()
    first = Q.import_file(tmp.name, usr)
    again = Q.import_file(tmp.name, usr)
    os.unlink(tmp.name)
    got = [x for x in Q.listing() if x['supplier'] == 'Example Import 85']
    got = sorted(got, key=lambda x: x['quoteRef'])
    check('an import file: once, a requote replaces with its reason, a second run adds nothing', len(got) == 2 and got[0]['quoteRef'] == 'EI-2' and got[0]['history'][0]['reason'] == 'Requote of EI-1'
          and not again, (first, again, [(x['quoteRef'], len(x.get('history') or [])) for x in got]))

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    gone = Q.save({**data, 'supplier': 'Example Delete 85', 'quoteRef': 'ED-1'}, usr)
    for role in ('user', 'staff', 'viewer', 'operator', ''):
        try:
            Q.delete(gone['id'], dict(usr, role=role, displayName='QA ' + (role or 'no role')))
            check('only a manager, the COO or an administrator can delete (%s refused)' % (role or 'no role'), False)
        except PermissionError:
            check('only a manager, the COO or an administrator can delete (%s refused)' % (role or 'no role'), any(x['id'] == gone['id'] for x in Q.listing()))
    for role in ('manager', 'coo'):
        keep = Q.save({**data, 'supplier': 'Example Delete 85 ' + role, 'quoteRef': 'ED-' + role}, usr)
        check('a %s can delete a quote record' % role, Q.delete(keep['id'], dict(usr, role=role))['deleted'])
    out = Q.delete(gone['id'], usr)
    check('deleted for good', out['deleted'] and not any(x['id'] == gone['id'] for x in Q.listing()))
    try:
        Q.delete(gone['id'], usr)
        check('a record that is not there cannot be deleted', False)
    except KeyError:
        check('a record that is not there cannot be deleted', True)
    v2 = Q.save({**data, 'supplier': 'Example Period 85', 'quoteRef': 'EP-1', 'quoteDate': '2026-11-05', 'validUntil': '', 'validityNote': 'Valid for 90 days'}, usr)
    check('saved with a period written: the end date is counted', v2['validUntil'] == '2027-02-03', v2.get('validUntil'))
    # the import at start-up: once per version of the file, after that only one small setting is read
    calls = []
    real = Q.import_file
    Q.import_file = lambda *a, **k: calls.append(1) or []
    try:
        Q.auto_import_on_start(); Q.auto_import_on_start(); Q.auto_import_on_start()
    finally:
        Q.import_file = real
    check('the supplier quotations are imported once — the next start-ups do not read them again', len(calls) <= 1, calls)
    srvtxt = read('server.py')
    check('the work done once runs before the server answers (never beside the first requests)', 'def _once():' in srvtxt and 'target=_once' not in srvtxt and '\n    _once()\n' in srvtxt)
    check('the server refuses a delete by anyone but a manager, the COO or an administrator',
          "not in ('admin','manager','coo'):return self.respond(403,{'error':'Only a manager, the COO or an administrator can delete a quote record'})" in srvtxt)
    # the renumbering on the TEST database: once
    import job_renumber as RN2
    first, second = RN2.run(), RN2.run()
    check('the renumbering runs once', second == {'jobs': {}, 'quotes': {}} and all(re.fullmatch(r'Q\d{4}-\d{2,3}', x['recordNo']) for x in Q.listing()), (len(first['jobs']), len(first['quotes'])))

print(f'test_v1c85.py: {passed} checks passed')
