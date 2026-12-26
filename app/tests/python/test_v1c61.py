"""1C61: Deliveries made complete (share, directions, driver contact, photo viewer, time checks, trip in hours,
links, leaving guard, Ctrl S, date filter), Request Duplicate, quotation list Sort and Ctrl S, and a tidier phone.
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
dj, dc, dv = read('web/deliveries.js'), read('web/deliveries.css'), read('web/delivery_view.js')

# ── Deliveries: one delivery ───────────────────────────────────────────────────────────────────────────────────
check('head: Share, ⋯ menu (report, duplicate, directions, copy link), Save', all(x in dj for x in (
      'data-act="share"', 'data-act="menu"', 'data-act="print"', 'data-act="dup"', 'data-act="maps"', 'data-act="copylink"')))
check('menu: keyboard (arrows, Esc), closes outside, skips hidden items', 'function menuKey' in dj and 'menuOff' in dj and 'const menuItems=m=>' in dj)
check('share: native share on a phone, else copied, else shown to copy', 'navigator.share' in dj and 'navigator.clipboard.writeText' in dj and 'function showText' in dj)
check('summary carries route, km and time, vehicle, driver, refs, times, ETA, photos and the link', all(x in dj for x in (
      "'Vehicle: '", "'Driver: '", "'Times: '", "'Expected at site: '", 'Photos: ', 'deepLink(d.id)')))
check('directions open Google Maps with the two places (positions when picked)', "https://www.google.com/maps/dir/?api=1&origin=" in dj and "g.lat+','+g.lon" in dj and 'id="dlMaps"' in dj)
check('driver: Call and WhatsApp, Malaysian numbers made international', "'tel:+'+n" in dj and "'https://wa.me/'+n" in dj and "d='6'+d" in dj)
check('photo viewer: arrows, Esc, swipe, strip, the original', all(x in dj for x in ('function viewer(', "e.key==='ArrowLeft'", "e.key==='Escape'", 'pointerup', 'dl-v-strip', 'Open the original')))
check('a click on a photo opens the viewer (Ctrl / ⌘ click still opens a tab)', "closest('[data-photo]')" in dj and '!e.ctrlKey&&!e.metaKey' in dj)
check('times: out of order or in the future pointed out', 'function paintTimeChecks' in dj and 'is before' in dj and 'is in the future' in dj)
check('the trip in hours: factory, road (against the plan), site, total', all(x in dj for x in ("'At the factory'", "'On the road'", "'At the site'", 'planned ~', 'Arrived → delivered')))
check('leaving a new unsaved delivery asks (create / discard / keep editing)', 'async function leaveEditor' in dj and "title:'Create this delivery?'" in dj and "alt:'Discard'" in dj)
check('Ctrl S saves; closing the tab with changes asks', "String(e.key).toLowerCase()==='s'" in dj and "addEventListener('beforeunload'" in dj)
check('each delivery has a link (#delivery/<id>), also when pasted into an open page', "'#delivery/'+id" in dj and ("addEventListener('hashchange',fromHash)" in dv or "addEventListener('hashchange',()=>fromHash())" in dv)
      and "/^#delivery\\/([a-f0-9-]{36})$/i" in dv and 'bm-boot-ready' in dv)
check('list: date filter (remembered)', "const WHENS=" in dj and 'bm_dl_when' in dj and 'inWhen(x)' in dj)
check('hours rounded for reading (139.52 → 140)', 'const hh=h=>' in dj and '${hh(x.chargeableHours)} h' in dj)
check('fresh delivery files', re.search(r"const V='1C(6[1-9]|[7-9]\d)[a-z]?'", dv) and re.search(r'delivery_view\.js\?v=1C(6[1-9]|[7-9]\d)[a-z]?', idx))   # 1C71: newer stamps

# ── Deliveries: phone ──────────────────────────────────────────────────────────────────────────────────────────
check('phone: five tabs share the width (icon over a short name)', '.dl-tabs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr))' in dc and 'dl-tab-s' in dj)
check('phone: progress names in two lines, not cut', '.dl-stepper b{font-size:10.5px;line-height:1.15;white-space:normal' in dc)
check('phone: banners one line, a tap shows the rest', '.dl-banner span{display:none}.dl-banner.open span{display:block' in dc and 'data-banner' in dj)
check('phone: Share moves into the ⋯ menu, the number keeps its room', '.dl-share{display:none!important}' in dc and 'dl-only-sm' in dj)
check('phone: the date under the number on a card', '.dl-row .c-no{flex-direction:column!important' in dc)

# ── Request ────────────────────────────────────────────────────────────────────────────────────────────────────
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
check('the cost-figures note is not on Deliveries, Request or Work Orders', 'body:is(.bm-delivery-active,.bm-request-active,.bm-workorder-active) details.bm-scope-details{display:none!important}' in read('web/bm_nav_1c50.css'))
check('no plain black shades in the new styles', 'rgba(0,0,0' not in dc.split('1C61')[-1] + pbc)

for f in ('web/deliveries.js', 'web/trip_requests.js', 'web/bm_phone_bar.js'):
    check('English only: ' + f, not re.search(r'[一-鿿]', read(f)))

print('V1C61 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
