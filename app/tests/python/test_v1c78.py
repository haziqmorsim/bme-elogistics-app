"""1C78 — Lorry Quotes: read a supplier's quotation file (Excel, PDF, a scan) into the form, how many lorries of each kind
they can give, no "What stands out" list, its place in the menu under Shipping; Packing List › Photos as the packing list
itself (a row a package: its number, what is inside, its size and weight, its photos); the packing page's section bar no
longer follows the page; no "From packing list" button in a job; Analysis: the time axis starts where the prices start.
Synthetic data only."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:400]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


lq, lqcss, lv = read('web/lorry_quotes.js'), read('web/lorry_quotes.css'), read('web/lorry_view.js')
nav = read('web/left_nav.css')
pp, ppcss = read('web/packing_photos.js'), read('web/packing_photos.css')
wb, wbcss, qhtml, idx = read('web/quotation_workbench.js'), read('web/quotation_workbench.css'), read('web/quotation_workbench.html'), read('web/index.html')
ja, jacss = read('web/job_analysis.js'), read('web/job_analysis.css')

# ── menu, removed things ───────────────────────────────────────────────────
check('Lorry Quotes sits with Shipping in the menu (an order of its own), not on top',
      '#bmSideMenu .viewtabs > .viewtab[data-view="lorry"]{order:1' in nav and re.search(r'left_nav\.css\?v=1C(7|8)\d', idx))   # 1C84: in the place of Request
check('no "What stands out" list on Insights', 'What stands out' not in lq and 'insightNotes' not in lq)
check('no "From packing list" button beside CBM in a job', "b.id='qxPlBtn'" not in wb and 'id="qxPlBtn"' not in wb)
check('the packing page\'s "On this page" bar and its tabs stay in place (not sticky)',
      'html body .pk-app .pk-secnav{position:static!important;top:auto!important}' in ppcss and 'html body .pk-app .pk-tabs{position:static!important;top:auto!important}' in ppcss)

# ── the view loads (a comment must never swallow code: 1C78 caught "let i" glued to a comment) ─────────────
check('Lorry view: the file loader counts its files on a line of its own', re.search(r'\n\s*let i=0;\n\s*const next=', lv), lv[:200])
for line in lv.split('\n'):
    m = re.search(r'//[^\n]*$', line)
    if m and re.search(r'(let|const|var)\s+\w+\s*=', m.group(0)) and 'http' not in m.group(0):
        check('… no code hidden after a // comment', False, line)
check('… and the reader of quotations is loaded with it', ("window.BMQuoteDoc?[]:['quote_doc_parser.js?v=1C33']" in lv or "window.BMQuoteDoc?[]:['quote_doc_parser.js'+Q('quote_doc_parser.js','1C33')]" in lv) and re.search(r"const V='1C(7[89]|[89]\d)'", lv))

# ── Lorry Quotes: how many lorries, import ─────────────────────────────────
check('a line keeps how many lorries they have (form column "Lorries", compare, quotation, CSV)',
      'data-f="units"' in lq and 'placeholder="Lorries"' in lq and "UI.count(l.units,'lorry','lorries')" in lq and lq.count('unitsHtml(') >= 4 and "'Lorries'" in lq)
check('… planning more lorries than they have says so', '`they have ${f}`' in lq and '${f} left of ${p.x.l.units}' in lq)
check('Import: a button on the page, in the form and when nothing is there yet; a file dropped on the page',
      lq.count('data-lq-import') >= 3 and 'lq-dropping' in lq and 'Import a quotation (Excel, PDF, scan)' in lq)
check('… read on the server (the same reader as supplier quotes), AI when the text is not clear',
      "'/api/quotation-board/supplier-quote/extract'" in lq and "'/api/quotation-board/supplier-quote/ai-read'" in lq)
check('… it fills what is empty and never overwrites what was typed; the file\'s date replaces today\'s default',
      "if(!String(D[k]||'').trim()&&got[k])" in lq and 'today was only the default' in lq)
check('… says where it came from and asks to check each line', 'Read from ${esc(E.fromFile.name)}' in lq and 'Check each line' in lq)
check('the phone form: one card a lorry, the x beside its name', '.lq-lrow{grid-template-columns:repeat(2,minmax(0,1fr)) 30px}' in lqcss and '.lq-lrow [data-f=vehicle]{grid-column:1/3}' in lqcss)   # 1D28: From and To stand on top

# the reader itself, on synthetic quotation text
node = r"""
global.window={addEventListener(){}};global.document={addEventListener(){},querySelector(){return null}};global.localStorage={getItem(){return null}};
require(process.argv[1]+'/web/bm_lorry.js');require(process.argv[1]+'/web/lorry_quotes.js');
const t=`EXAMPLE TRANSPORT SDN BHD
QUOTATION
Quotation No: ET-Q-2026-077
Date: 10/12/2026
From EXAMPLE SITE to EXAMPLE PORT
Vehicle Rate (RM) Unit Units available
10 ton lorry 1,180.00 per trip 3 units
20T 40ft 1,820.00 per trip 2 units
Lorry crane 10T 1,350.00 per day
CNC 920.00 per trip
Validity: 60 days
Toll and permits charged at cost
Waiting time RM 60 per hour after 2 hours
Payment 30 days credit
Tel: +60 3-1111 2222`;
const t2=`SAMPLE FREIGHT SDN. BHD.
Our Ref: SF/QT/1209
Date : 3 December 2026
1) 10 Tonner Lorry - RM 1,200.00/trip
3) 40ft Trailer (Flatbed) - RM 2,100.00/trip
4) Low loader - RM 3,800.00 / trip
Route: Example Site to Example Port
Quotation valid until 31 March 2027
Remarks: Toll included. Waiting charges RM 80/hour after 3 hours. Payment term 60 days.`;
const t3=`No | Description | Qty | Unit Price (RM) | Amount
1 | Lorry 10T (EXAMPLE TOWN - EXAMPLE PORT) | 2 | 1,100.00 | 2,200.00
2 | Lorry crane 5T | 1 | 900.00 / day | 900.00
Valid for 30 days from 01/12/2026`;
const j=r=>({s:r.supplier,ref:r.ref,qd:r.quoteDate,vu:r.validUntil,ph:r.phone,terms:r.terms,lines:r.lines.map(l=>[l.vehicle,l.rate,l.per,l.units,l.from,l.to])});
const Q=window.BMLorryQuotes._test.readQuotation;
console.log(JSON.stringify({...j(Q(t,{})),b:j(Q(t2,{})),c:j(Q(t3,{}))}));
"""
try:
    out = subprocess.run(['node', '-e', node, ROOT], capture_output=True, text=True, timeout=60)
    import json
    got = json.loads(out.stdout.strip().split('\n')[-1])
except Exception as e:  # noqa: BLE001
    got = {'error': str(e), 'stderr': getattr(out, 'stderr', '')[-400:] if 'out' in dir() else ''}
if 'error' not in got or os.environ.get('BM_NEED_NODE') == '1':
    check('reading a quotation: the supplier, its number, the date, valid 60 days from it, the phone',
          got.get('s') == 'EXAMPLE TRANSPORT SDN BHD' and got.get('ref') == 'ET-Q-2026-077' and got.get('qd') == '2026-12-10'
          and got.get('vu') == '2027-02-08' and '1111' in str(got.get('ph')), got)
    L = got.get('lines') or []
    check('… four lorries with their rates, per trip / per day, how many they have, the route',
          len(L) == 4 and L[0][1] == '1180' and L[0][2] == 'Trip' and str(L[0][3]) == '3' and str(L[1][3]) == '2'
          and L[2][2] == 'Day' and str(L[3][3]) == '' and L[0][4] == 'EXAMPLE SITE' and L[0][5] == 'EXAMPLE PORT', L)
    check('… the terms: toll at cost, RM 60 an hour after 2 hours, 30 days', got.get('terms', {}).get('toll') == 'At cost'
          and str(got['terms'].get('waitRate')) == '60' and str(got['terms'].get('waitFree')) == '2' and str(got['terms'].get('payDays')) == '30', got.get('terms'))

    B, C = got.get('b') or {}, got.get('c') or {}
    check('another layout ("1) 10 Tonner Lorry - RM 1,200.00/trip", "Route: … to …", "valid until 31 March 2027"): each lorry once, the route on each',
          [l[0] for l in B.get('lines', [])] == ['10T lorry', '40ft flatbed', 'Low loader'] and B.get('vu') == '2027-03-31' and B.get('ref') == 'SF/QT/1209' and B.get('terms', {}).get('toll') == 'Included'
          and all(l[4] == 'Example Site' and l[5] == 'Example Port' for l in B['lines']) and B['lines'][2][0] == 'Low loader', B)
    check('a table ("Lorry 10T (EXAMPLE TOWN - EXAMPLE PORT)", "900.00 / day", "valid for 30 days from 01/12/2026"): the route on the line, per day, 30 days from that date, no table line as the supplier',
          len(C.get('lines', [])) == 2 and C['lines'][0][4:] == ['EXAMPLE TOWN', 'EXAMPLE PORT'] and C['lines'][1][2] == 'Day'
          and C.get('vu') == '2026-12-31' and C.get('s') == '', C)

import lorry_quotes as LQ  # noqa: E402
c = LQ.clean_quote({'supplier': 'Example Transport', 'validUntil': '2027-02-08', 'source': {'name': 'quote.xlsx', 'ai': False},
                    'lines': [{'vehicle': '10T lorry', 'rate': 1180, 'units': '3'}, {'vehicle': 'CNC', 'rate': 920, 'units': ''}]})
check('backend: how many lorries kept as a number (or not said), the file it was read from kept',
      c['lines'][0]['units'] == 3 and c['lines'][1]['units'] is None and c['source'] == {'name': 'quote.xlsx', 'ai': False}, c)
for bad, word in (('3x', 'not a number'), ('1000', '')):
    try:
        LQ.clean_quote({'supplier': 'Example Transport', 'validUntil': '2027-02-08', 'lines': [{'vehicle': '10T', 'rate': 1, 'units': bad}]})
        check('… "%s" lorries refused' % bad, False)
    except LQ.QuoteError as e:
        check('… "%s" lorries refused' % bad, word in str(e), e)

# ── Packing List › Photos: the list itself ─────────────────────────────────
check('Photos: a row a package, in the order of the sheet, grouped by its section',
      'function pkgRow(x,edit)' in pp and 'class="pkp-table${saved' in pp and 'pkp-sec' in pp and '.pkp-row' in ppcss)
check('… each row: the package number, what is inside (its lines), size · weight · pickup · DO, its photos and Add photos',
      'pkp-r-no' in pp and 'pkp-r-what' in pp and 'pkp-r-meta' in pp and 'pkp-r-ph' in pp and 'data-pkp-more' in pp)
check('… how many are photographed, said on top with a bar; a filter for those without a photo',
      'photographed · ${total} photo' in pp and '`No photo ${all.length-withP}`' in pp and 'pkp-meter' in ppcss)   # 1C80: shorter words
check('… containers and lorries folded away below the list', 'class="pkp-boxes"' in pp and 'Containers, lorries and the shipment' in pp)

check('… many photos at once: each goes to the package in its file name ("G-01.jpg", "G01 (2).jpeg"); the ones without a number are said',
      'function pkgOfName(name,list)' in pp and 'data-pkp-bulk' in pp and 'Add photos by package no.' in pp and 'not matched' in pp and '.pkp-bulk{' in ppcss)
node2 = r"""
global.window={addEventListener(){}};global.document={addEventListener(){},querySelector(){return null},createElement(){return {}}};global.localStorage={getItem(){return null}};
require(process.argv[1]+'/web/packing_photos.js');const f=window.BMPackingPhotos._test.pkgOfName;
const L=['G-01','G-02','G-10','C-1','C-1A','SP 3','#7'].map(k=>({key:k}));
console.log(JSON.stringify(['G-01.jpg','g01 (2).JPEG','PB1234_G-1_door.jpg','G-10.jpg','G-100.jpg','C-1A.png','c-1 front.jpg','sp3.jpg','IMG_2041.jpg','G-02-seal.webp'].map(n=>(f(n,L)||{}).key||'')));
"""
try:
    out2 = subprocess.run(['node', '-e', node2, ROOT], capture_output=True, text=True, timeout=60)
    import json
    names = json.loads(out2.stdout.strip().split('\n')[-1])
except Exception as e:  # noqa: BLE001
    names = None
if names is not None or os.environ.get('BM_NEED_NODE') == '1':
    check('… the names: G-01, G-01, G-01, G-10, none (G-100 is not on the list), C-1A, C-1, SP 3, none, G-02',
          names == ['G-01', 'G-01', 'G-01', 'G-10', '', 'C-1A', 'C-1', 'SP 3', '', 'G-02'], names)

# ── Analysis ───────────────────────────────────────────────────────────────
check('Analysis: the time axis starts where the prices start (no long empty months), at least two months shown',
      'first-Math.max(10,(dayNo(today)-first)*.06)' in ja and 'if(dayNo(today)-x0<60)x0=dayNo(today)-60;' in ja)
check('… the details table is compact and its dates sit beside the price',
      'html body .ja .ja-detail .ja-stats .ja-pick{display:inline-flex!important;flex-direction:row!important;flex-wrap:wrap' in jacss and '@media (min-width:1600px)' in jacss)

# ── Jobs editor ────────────────────────────────────────────────────────────
check('Jobs editor: empty UOM boxes no longer say "UOM" in every cell; the SST note once',
      'input[data-key="uom"]:not([data-source-hint])::placeholder{color:transparent!important}' in wbcss
      and '#supplierTotals .total-card:not(:first-child) .tax-basis-audit{display:none!important}' in wbcss)
check('a job\'s "Lorry rates for this route" opens Lorry Quotes › Plan a trip with its origin and destination (only where the menu has Lorry Quotes)',
      'id="qxLorryRates" hidden' in qhtml and "h.BMLorryView.go({plan:{from:v('origin'),to:v('destination'),date:v('date'),t:kg>0?" in wb
      and "if(msg.plan){S.plan.from=" in lq and 'a job dated in the past: plan for today' in lq)
check('new files are fetched (versions)', re.search(r'quotation_workbench\.css\?v=1C(7[89]|[89]\d)', qhtml) and re.search(r'quotation_workbench\.js\?v=1C(7[89]|[89]\d)', qhtml)
      and re.search(r'packing_view\.js\?v=1C(7[89]|[89]\d)', idx) and re.search(r'lorry_view\.js\?v=1C(7[89]|[89]\d)', idx))   # 1C79 or later

# English only in the new pages
for p in ('web/lorry_quotes.js', 'web/lorry_quotes.css', 'web/lorry_view.js', 'web/packing_photos.js', 'web/packing_photos.css'):
    check('no Chinese in %s' % p, not re.search('[一-鿿]', read(p)))

print('%d checks passed' % passed)
