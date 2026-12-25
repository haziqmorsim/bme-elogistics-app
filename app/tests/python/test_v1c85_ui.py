"""1C85 (4): the sign-in film starts bright and smooth, the totals stand out, Quote Data at a glance, the load plan without
sentences, the jobs in a steady order. Text checks only."""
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
        print('FAIL', name, '<-', str(info)[:300])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


intro, icss, b3, idx = read('web/bm_intro.js'), read('web/bm_intro.css'), read('web/bm3d.js'), read('web/index.html')
check('the film takes the theme\'s own background from the first moment (not a dark screen until the 3D scripts arrive)', "el.classList.toggle('dusk',isDark())" in intro and '#bmIntro.dusk{--op-bg:#0a1222' in icss)   # 1C90
check('the loading screen is bright when the film follows, light in light mode — no black screen', "d.classList.add('bm-boot-film')" in idx and 'html.bm-boot-film' in idx and "d.classList.remove('bm-boot-film','bm-boot-light')" in idx)
check('the 3D scripts are fetched from the start', all(f'<link rel="preload" as="script" href="{n}?v=' in idx for n in ('bm3d.js', 'bm3d_world.js', 'bm3d_cine.js', 'bm3d_opening.js')))   # 1C90: the opening film
check('the picture fades in only once it has been drawn', "eng.onFrame(()=>{if(++drawn===4)requestAnimationFrame(show)})" in intro and 'setTimeout(show,2500)' in intro)
check('no glass blur over the moving picture; the workspace under the film is not painted', 'backdrop-filter' not in icss and 'html.bm-intro-cover body>*:not(#bmIntro){visibility:hidden!important}' in icss
      and "document.documentElement.classList.remove('bm-intro-cover')" in intro)
check('the labels read the size of their layer once a frame (no layout per label)', 'const LW=this.labelLayer&&this.labels.length?this.labelLayer.clientWidth:0' in b3 and 'vw=LW,vh=LH;' in b3)
check('sign-in: no blur over the moving 3D', 'html.bml3d-on .card,html.bml3d-on .auth .card{backdrop-filter:none!important' in read('web/bm_auth_v164.css'))
ja, jacss = read('web/job_analysis.js'), read('web/job_analysis.css')
check('Analysis: the totals stand out (a band for each section, a strong grand total)', '<span class="ja-amt"><i>RM</i>' in ja and 'tr.ja-grand>th.ja-gt b{display:block;font-size:20px' in jacss and 'small class="ja-miss"' not in ja)
qr = read('web/quote_records.js')
check('Quote Data: what a quotation comes to, at a glance — no sentence comparing it with the lowest (asked)', 'function heroHtml(x, cargo)' in qr and 'more than the lowest' not in qr and 'qr-hpos' not in qr and 'id="qrHero"' in qr)
qrcss, lq, lqcss = read('web/quote_records.css'), read('web/lorry_quotes.js'), read('web/lorry_quotes.css')
# Quote Data laid out like Jobs: the button on top, the timeline, search and filters, the routes; a quotation on a page of its own
i_new, i_tools, i_gantt, i_routes = qr.find('data-qa="new"'), qr.find('`${tools}${list.length || S.list.length ?'), qr.find('compareBoardHtml(boardList)'), qr.find('}${routesBlock}`')
check('Quote records: New quote record on top, then search & filters (1C87: moved up, asked), then the comparison, then the routes', min(i_new, i_gantt, i_tools, i_routes) > 0 and i_tools < i_gantt < i_routes
      and 'qr-hero2' in qr and 'qr-search2' in qr and "placeholder=\"A supplier, QR no., fee, project" in qr)
check('Quote records: a route opens into its suppliers\u2019 quotations; a row opens the quotation', 'function routeHtml(g, open)' in qr and 'function rowHtml(x, g)' in qr and 'data-qopen=' in qr and 'aria-expanded="${open}"' in qr)
check('Quote records: the quotation on a page of its own — back to the list, Edit, Replace, Withdraw, Delete', 'function pageHtml(inner, kind)' in qr and '← Quote records' in qr and 'data-qa="edit"' in qr
      and 'data-qa="delask"' in qr and "a === 'tolist'" in qr)
check('Quote records: the list keeps its place — back to the list scrolls to the quotation opened', 'S.last' in qr and 'tr.was' in qr or ('S.last' in qr and '.was' in qrcss))
check('Quote records: the quotation facts (no., date, file, added) at the top, not under the fees; the SST with the fees (1D19)', all(k in qr[qr.find('<dl class="qr-facts qr-ship">'):][:1600] for k in ("fact('Supplier quotation no.'", "fact('Quotation date'", "fact('Scanned file'", "fact('Added'")))
check('Quote records: a route table on a phone becomes cards', '.qr-rtable' in qrcss and '@media (max-width:' in qrcss and 'qr-rtable tr' in qrcss)
check('Lorry Quotes: the timeline on top, then search & filters, then the routes; a quotation on its own page', 'function listPage()' in lq and 'function quotePage(q)' in lq and 'function pageBar()' in lq
      and 'lq-search2' in lq and 'data-lq-open' in lq and 'data-lq-tolist' in lq)
check('Lorry Quotes: compare, plan and insights are pages of their own, opened from the search bar', 'data-lq-page="compare"' in lq and 'data-lq-page="plan"' in lq and 'data-lq-page="insights"' in lq)
check('Lorry Quotes: the same lorries from the other suppliers, on the quotation page', 'The same lorries from the other suppliers' in lq)
check('Quote Data colours: dark not too dark, light not too bright', '--qr-surf' in qrcss and '#eef2f6' in qrcss and '#243047' in lqcss)
lp = read('web/packing_loadplan.js')
check('load plan: no sentences, short marks only', 'pkl-say' not in lp and 'lp-chips2' in lp and '✓ The least possible' in lp)
wb = read('web/quotation_workbench.js')
check('jobs: the same update time is ordered by job number (a steady list)', "updated:(a,b)=>String(b.updatedAt||'').localeCompare(String(a.updatedAt||''))||num(b)-num(a)" in wb)
for f in ('web/bm_intro.js', 'web/bm3d.js', 'web/quote_records.js', 'web/lorry_quotes.js', 'web/packing_loadplan.js', 'web/workorders.js'):
    check(f + ': English only', not re.search(r'[\u3400-\u9fff]', read(f)))
print('V1C85 UI TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
