"""1C60: folding in the menu and the narrow rail, the phone bar, Search (Ctrl K), list actions on Deliveries,
the "not as ordered" check when the size is not written yet, the quotation list in pages of 40, and phone fixes.
Static checks and pure functions only — synthetic values (PB1234, DO-EX-0001, WXY 1234)."""
import os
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


idx = read('web/index.html')
nav = read('web/left_nav.js')
navcss = read('web/bm_nav_1c50.css')

# ── menu folding ───────────────────────────────────────────────────────────────────────────────────────────────
check('a folded group keeps only the page in use (no longer opens itself again)',
      "off=tab.classList.contains('bm-access-denied')||(!here&&(!groupPrefs[g.id]||(foldOn()&&sub&&!subPrefs[sub])))" in nav
      and 'if(group&&!groupPrefs[group]){groupPrefs[group]=true' not in nav)
check('Procurement / Shipping fold on a computer in the open menu and the rail', 'const foldOn=()=>window.innerWidth>820;' in nav
      and "h.hidden=!all.length||!groupPrefs.workspace||!foldOn()" in nav)
check('rail: a group tile folds / unfolds its pages (1C63: right there, no menu)', "h.addEventListener('click',()=>setSub(k,!subPrefs[k]))" in nav and 'openFly' not in nav)
check('rail: no menu beside the rail any more (1C63: the tile folds right there; Enter works as a button)', 'flyOutside' not in nav and 'bm-fly-pin' not in nav)
check('rail tiles styled (1C63: folded = dashed, no page count)', '.bm-nav-sub-head[aria-expanded="false"]:not([hidden]){border-style:dashed!important' in navcss and 'data-count' not in navcss)
check('menu fonts set explicitly (no invalid "font: … inherit" shorthand)', not re.search(r'font:\s*\d[^;]*\binherit\s*[;}]', navcss.split('1C59d')[-1] + read('web/bm_find.css') + read('web/bm_phone_bar.css')))
check('fresh menu files', re.search(r'left_nav\.js\?v=1C(6|7|8)\d', idx) and re.search(r'bm_nav_1c50\.css\?v=1C6\d', idx))

# ── phone bar ──────────────────────────────────────────────────────────────────────────────────────────────────
pb, pbc = read('web/bm_phone_bar.js'), read('web/bm_phone_bar.css')
check('phone bar loaded', re.search(r'bm_phone_bar\.js\?v=1C(6|7|8)\d', idx) and re.search(r'bm_phone_bar\.css\?v=1C6\d', idx))
check('four tabs: Journey, Procurement, Shipping, More', all("label:'%s'" % x in pb for x in ('Journey', 'Procurement', 'Shipping', 'More')))
check('families match the computer menu', ("views:['quotation','verification','request']" in pb and "views:['workorder','packing','delivery','lorry']" in pb
      and "navTree={quote:['quotation','verification','request'],wo:['workorder','packing','delivery','lorry']}" in nav)
      or ("views:['quotation','verification','lorry']" in pb and "views:['workorder','packing','delivery']" in pb and "navTree={quote:['quotation','verification','lorry','request'],wo:['workorder','packing','delivery']}" in nav))   # 1C84
check('rows click the menu tab (same door as the menu; denied pages not listed)', "const usable=t=>" in pb and "bm-access-denied" in pb and 't.click()' in pb)
check('More holds profile, user management and log out', all(x in pb for x in ('bm-profile-link', 'bm-admin-link', 'bm-logout')))
check('sheet: dialog, Esc, focus kept inside, pull down to close', all(x in pb for x in ("aria-modal", "e.key==='Escape'", "e.key==='Tab'", 'function dragToClose')))
check('phone only: the old scrolling bar hidden at phone width', '@media (max-width:760px)' in pbc and 'body.bm-phone-bar #bmSideMenu#bmSideMenu{display:none!important}' in pbc)
check('no plain black shades', 'rgba(0,0,0' not in pbc)

# ── Search (Ctrl K) ────────────────────────────────────────────────────────────────────────────────────────────
fj, fc = read('web/bm_find.js'), read('web/bm_find.css')
check('search loaded', re.search(r'bm_find\.js\?v=1C(6\d|[7-9]\d)', idx) and re.search(r'bm_find\.css\?v=1C(6\d|[7-9]\d)', idx))   # 1C69 / 1C71: newer stamps
check('Ctrl K / ⌘ K and "/" open it', "(e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&String(e.key).toLowerCase()==='k'" in fj and "e.key==='/'" in fj)
check('"/" does not fire while typing or over another dialog', 'typing(e.target)' in fj and 'modalOpen()' in fj)
check('searches quotations, work orders, deliveries and requests', all(u in fj for u in ("'/api/quotation-board'", "'/api/quotation-workorders'", "'/api/deliveries'", "'/api/quotation-trips'")))
check('only pages the account may open are searched', "SOURCES.filter(s=>can(tabFor(s.k)))" in fj)
check('records open through the page itself', all(x in fj for x in ('lib.open(id)', 'BMWorkOrderView.go({openWo:id})', 'BMDeliveryView.go({id})', 'BMRequestView.openRequest(id)')))
check('the pages provide those doors', 'open:id=>openById(id)' in read('web/quotation_workbench.js') and 'if(msg&&msg.id){' in read('web/deliveries.js')
      and 'openRequest' in read('web/request_view.js') and 'openWo' in read('web/workorder_view.js'))
check('combobox with listbox, arrows, Enter, Esc', all(x in fj for x in ('role="combobox"', 'role="listbox"', 'aria-activedescendant', "'ArrowDown'", "e.key==='Enter'")))
check('matches highlighted safely (escaped first)', 'function mark(' in fj and 'let h=esc(text)' in fj)
check('recent records remembered (8)', 'bm_find_recent_v1' in fj and 'slice(0,8)' in fj)
check('a save makes the copies stale', "/\\/api\\/(quotation-board|quotation-workorders|deliveries|quotation-trips|quote-records|quotation-lorry-quotes|invoice-verification)/" in fj)
check('Ctrl K also works with the focus inside Quotation / AI Verification', all('window.parent.BMFind' in read(f) for f in ('web/quotation_workbench.js', 'web/invoice_verification.js'))
      and re.search(r'invoice_verification\.js\?v=1C[6-9]\d', read('web/invoice_verification.html')))
check('phone: full screen', '.bmf-box{width:100%;max-height:none;height:100%' in fc)
check('the box is not outlined by the page-wide focus ring', 'html:not(#f1):not(#f2):not(#f3) body .bmf-wrap .bmf-in input' in fc)

# ── Deliveries list ────────────────────────────────────────────────────────────────────────────────────────────
dj, dc = read('web/deliveries.js'), read('web/deliveries.css')
check('Actions column next to Status: edit, duplicate, delete', '<span role="columnheader" class="c-act-h">Actions</span>' in dj
      and all('data-row="%s"' % x in dj for x in ('edit', 'dup', 'del')))
check('rows are rows (not one big button) with a keyboard way in', 'class="dl-row dl-card" role="row"' in dj and 'class="dl-open"' in dj)
check('in-app confirm instead of the browser pop-up', 'function ask(' in dj and 'window.confirm' not in dj)
check('with photos: cancelled, never deleted', "status:'Cancelled'" in dj and 'proof is never thrown away' in dj)
check('duplicate copies route, vehicle type and links — not the plate, times or photos', 'function duplicate(' in dj
      and "b.vehicle={type:v.type||''" in dj and 'plate' not in dj.split('function duplicate(')[1].split('function downloadCsv')[0])
check('sort (remembered) and CSV of the list', 'bm_dl_sort' in dj and 'function downloadCsv' in dj and "'\\ufeff'" in dj and "v=\"'\"+v" in dj)
check('the top-bar export works on Deliveries', "delivery:['↓ Export deliveries'" in read('web/bm_export_switch.js') and 'exportCsv(){' in dj)
check('the editor has the same delete / cancel', "Cancel this delivery" in dj and "This delivery is cancelled" in dj)
check('phone card: actions at the top right', 'grid-template-areas:"no act" "route route" "veh veh" "ph st"' in dc)
check('long names end with … instead of being cut', '.dl-row .c-veh small,.dl-row .c-ref small{display:block}' in dc and '.dl-ell{' in dc)
check('fresh delivery files', re.search(r"const V='1C[6-9]\d'", read('web/delivery_view.js')) and re.search(r'delivery_view\.js\?v=1C[6-9]\d', idx))   # 1C71: newer stamps

import deliveries as dl   # noqa: E402
vc = dl.vehicle_check
check('right kind, size not written yet → not "not as ordered"', vc({'ordered': 'Lorry 5T', 'vehicle': {'type': 'Box van'}}) == '')
check('curtain sider for a plain lorry, size not written → fine', vc({'ordered': 'Lorry 10T 24ft', 'vehicle': {'type': 'Curtain sider'}}) == '')
check('smaller than ordered → flagged', vc({'ordered': 'Lorry 10T', 'vehicle': {'type': 'Box van', 'tonnes': '5'}}).startswith('Ordered: Lorry 10T'))
check('different length → flagged', vc({'ordered': 'Lorry 10T 24ft', 'vehicle': {'type': 'Open lorry', 'feet': '20', 'tonnes': '10'}}) != '')
check('wrong kind (high fence ordered) → flagged even without a size', vc({'ordered': 'High fence lorry 10T', 'vehicle': {'type': 'Box van'}}) != '')
check('nothing recorded yet → nothing to say', vc({'ordered': 'Lorry 10T', 'vehicle': {}}) == '')

# ── Quotation list in pages ───────────────────────────────────────────────────────────────────────────────────
qj = read('web/quotation_workbench.js')
check('quotation list shows 40, then more on request', 'let LIB_LIMIT=40' in qj and 'all.slice(0,LIB_LIMIT)' in qj and 'data-more="all"' in qj)
check('a new search or status starts at 40 again', "if(key!==LIB_KEY){LIB_KEY=key;LIB_LIMIT=40}" in qj)
check('the export still takes every match', 'function exportLibraryCsv(){const rows=libraryResults();' in qj)

# ── Work Orders on a phone ────────────────────────────────────────────────────────────────────────────────────
check('work-order buttons never push past the card on a phone', '.wo-hero-btns{grid-template-columns:repeat(2,minmax(0,1fr))!important' in read('web/workorders.css')
      and re.search(r"const V='1C[6-9]\d'", read('web/workorder_view.js')))   # 1C70: newer stamps

# ── English only ──────────────────────────────────────────────────────────────────────────────────────────────
for f in ('web/bm_phone_bar.js', 'web/bm_find.js', 'web/deliveries.js', 'web/left_nav.js'):
    check('English only: ' + f, not re.search(r'[一-鿿]', read(f)))

print('V1C60 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
