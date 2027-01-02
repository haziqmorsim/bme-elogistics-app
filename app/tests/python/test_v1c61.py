"""1C61: Request Duplicate, quotation list Sort and Ctrl S, and a tidier phone.
Static checks only — synthetic values."""
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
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


idx = read('web/index.html')

tj, tc = read('web/trip_requests.js'), read('web/trip_requests.css')
check('Request: Duplicate a trip (same customer, route, vehicles; new validity and number)', 'data-act="dup"' in tj
      and "S.form=Object.assign(blankTrip(),formOf(src),{id:'',validFrom:'',validUntil:''})" in tj)   # 1C69: validity is a range
check('Request phone: compact head, folded while a trip is open, no cut step strip', '.tr-app:has(.tr-body.detail-open) .tr-hero{display:none}' in tc and '.tr-flow{display:none!important}' in tc)
check('Quote records phone: no empty box under the list (1D20: a quotation is a page of its own, the list has no box beside it)', 'qr-blank' not in read('web/quote_records.js') and "NAV.open({ p: 'rec'" in read('web/quote_records.js'))
check('pasted #request / #workorder links work in an open page', "location.hash==='#request'" in read('web/request_view.js') and "addEventListener('hashchange'" in read('web/request_view.js')
      and "addEventListener('hashchange'" in read('web/workorder_view.js'))

# ── Quotation ──────────────────────────────────────────────────────────────────────────────────────────────────
qj, qc = read('web/quotation_workbench.js'), read('web/quotation_templates.css')
check('Quotation list: Sort (updated, Q-number, project, customer), remembered', "const LIB_SORTS=" in qj and 'bm_q_sort' in qj and 'function librarySorted' in qj)
check('Quotation: Ctrl S saves the open quotation (inside the page scope)', "document.getElementById('saveQuotation')" in qj
      and qj.index('1C61: Ctrl S') > qj.index('window.BMQuotationLibrary='))
check('Quotation phone: counts in three columns, Status and Sort side by side', '#quoteKpis.bm-ribbon{grid-template-columns:repeat(3,minmax(0,1fr))!important}' in qc
      and '#quoteLibrary .library-tools{grid-template-columns:1fr 1fr!important}' in qc)
check('fresh quotation files', bool(re.search(r'quotation_workbench\.js\?v=1C(6[4-9]|[7-9]\d)', read('web/quotation_workbench.html'))) and bool(re.search(r'quotation_templates\.css\?v=1C(6[1-9]|[7-9]\d)', read('web/quotation_workbench.html'))))   # 1C70: newer stamps

# ── phone tidy across pages ───────────────────────────────────────────────────────────────────────────────────
pb, pbc = read('web/bm_phone_bar.js'), read('web/bm_phone_bar.css')
check('round buttons step aside while scrolling down or typing (phone only)', 'function floaters()' in pb and 'bpb-float-hide' in pbc and 'if(!MQ.matches)return' in pb)
check('page descriptions fold away on a phone; Packing counts in three columns', 'html body .bmq-desc{display:none!important}' in pbc and '#pkRibbon.pk-ribbon{grid-template-columns:repeat(3' in pbc)
check('the cost-figures note is not on Request or Work Orders', 'body:is(.bm-request-active,.bm-workorder-active) details.bm-scope-details{display:none!important}' in read('web/bm_nav_1c50.css'))

for f in ('web/trip_requests.js', 'web/bm_phone_bar.js'):
    check('English only: ' + f, not re.search(r'[一-鿿]', read(f)))

print('V1C61 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
