"""1C76 — Job › Analysis in one view: nothing scrolls (not the page, not a card); the details of a clicked price in a card
of their own under the chart (they covered the chart); two suppliers at the same price both drawn; a livelier chart
(a band a month, a soft area under each line, the median as a tag on the axis). Synthetic data only."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:400]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


ja, css = read('web/job_analysis.js'), read('web/job_analysis.css')
qhtml, idx = read('web/quotation_workbench.html'), read('web/index.html')

# ── one view ─────────────────────────────────────────────────────────────────────────────────────────────────────
check('three cards: the supplier table, the chart, the Details under it',
      '<section class="ja-left" aria-label="Unit economics"></section><section class="ja-right" aria-label="The fee you picked"></section><section class="ja-detail" aria-label="Details"></section>' in ja)
check('a window of 1100 px or more: the page does not scroll, the cards fill it (the table as wide as it is, up to half)',
      "html body .ja{display:flex;flex-direction:column;overflow:hidden}" in css and 'grid-template-columns:fit-content(50%) minmax(560px,1fr)' in css
      and 'grid-template-areas:"left chart" "left detail"' in css and 'grid-template-rows:minmax(270px,1fr) auto' in css)
check('… the table never slides sideways: wider or taller than its card it goes one line a fee, wider still smaller; more fees than the card holds scroll up and down in the table only',
      'function fitLayout(){' in ja and "if(wide()||tall())host.classList.add('c1');if(wide())host.classList.add('c2');if(tall())host.classList.add('over')" in ja
      and 'html body .ja .ja-left.over .ja-scroll{overflow-y:auto;overflow-x:hidden}' in css
      and 'html body .ja .ja-left.c1 .ja-table .ja-c.price small{display:none}' in css
      and 'html body .ja .ja-plot[data-plot],html body .ja .ja-right>.ja-plot.ja-wait{flex:1 1 auto;min-height:140px' in css)
check('… the section rows scroll with their fees (they stayed on top, over the fee under them)', 'html body .ja .ja-table .ja-sec th,html body .ja .ja-table .ja-sec td{position:static}' in css)
check('… the unit sum a tight table hides is in the price\'s tooltip', 'title="${sub}${low?\' · the lowest\':\'\'}"' in ja)
check('… a price clicked: its details stand in for the three figures (the chart keeps its room); the caption makes room too',
      'function selMode(on){' in ja and 'html body .ja .ja-body.sel .ja-right .ja-kpis{display:none}' in css
      and 'html body .ja .ja-body.sel .ja-detail .ja-cap{display:none}' in css)
check('… short windows (≤ 860 / 760 px tall) tighten the chips, the figures and the tables', '@media (min-width:1101px) and (max-height:860px){' in css
      and '@media (min-width:1101px) and (max-height:760px){' in css)
check('below 1100 px (a phone): one card under the other, the page scrolls', "@media (max-width:1100px){\n html body .ja{overflow-y:auto;display:block}" in css)
check('Per km\'s rows share the room too (the row height follows the chart)', 'html body .ja .ja-plot.bench[data-plot]{flex:1 1 auto;min-height:120px;height:auto!important;max-height:340px}' in css)

# ── the details ──────────────────────────────────────────────────────────────────────────────────────────────────
check('the details in the Details card, a strip: who / when / where to open it on top, the price and how it compares beside each other',
      "const popHost=()=>document.querySelector('#jaPage .ja-detail .ja-dslot');" in ja and '<span class="ja-pop-acts">${acts}<button type="button" class="ja-pop-x"' in ja
      and '<div class="ja-pop-main">${fig}' in ja and '.ja-pop-cmp{flex:1 1 0;' in css)
check('… over time: this job against it, the median before, its own price before (this job\'s quote: the median, its last quote and last invoice)',
      "cmpCell('This job vs this',h.nowV,h.v,'')" in ja and "cmpCell('vs median before',h.v,h.med,'')" in ja and "cmpCell(`vs its ${h.prevInv?'invoice':'quote'} before`,h.v,h.prevV" in ja
      and "cmpCell('vs its last quote',h.v,h.lastQ&&h.lastQ.v" in ja)
check('… Per km and By distance: per km against this job and against the typical rate for its distance',
      "cmpCell('This job vs this (per km)',h.nowPerKm,h.perKm,'')" in ja and "cmpCell('vs typical (per km)',h.perKm,h.typ,'')" in ja
      and 'typ:M.fit&&p.km>0?M.fit.at(p.km)/p.km:null' in ja and "cmpCell('vs the fair price',h.v,h.fair,'')" in ja)
check('the chart gets the room: slim figures, the hint in the Details heading, a floor for the chart card (≥ 200 px chart; 150 on a short window)',
      'html body .ja .ja-body{grid-template-rows:minmax(400px,1fr) auto}' in css and 'html body .ja .ja-body.sel{grid-template-rows:minmax(330px,1fr) auto}' in css
      and "const DHINT='';" in ja and '<b>click a point or a price</b>' in ja)
check('… a hint until a price is clicked; Esc closes the details first; the keys stay on the chart when it is drawn again',
      'const DHINT=' in ja and "if(popOf()){closePop(document.querySelector('#jaPage .ja-plot[data-plot]'));return}" in ja
      and "if(had)box.querySelector('svg')?.focus({preventScroll:true})" in ja)
check('… every supplier\'s table is in the Details card, under the details', "const [top,bottom]=v!=='time'?kmBody(row,v):timeBody();" in ja and '<div class="ja-dslot">${DHINT}</div>${bottom}' in ja)

# ── the chart ────────────────────────────────────────────────────────────────────────────────────────────────────
check('two suppliers at the same price on the same day: set a few px apart (one hid the other) — lines, points and diamonds',
      'const D=7,DN=9,lane=new Map(),seat=(x,y,i,dd)=>' in ja and 'const at=q=>q.y+q.off();' in ja and 'const ny=nowY!=null?nowY+nowOff():null;' in ja)
check('… (1C79) the figures that named a tie for the lowest are gone — the legend names each supplier', 'function timeTiles(' not in ja)
check('a band every other month, a soft area under each line (fainter when there are several; the pointed one in full)',
      'class="ja-mband"' in ja and "class=\"ja-area${list.length>1?' many':''}\"" in ja and '.ja-svg .ja-area.many{opacity:.38}' in css and '.ja-svg.focus .ja-area.hl{opacity:1}' in css)
check('the median before: a dashed line, its tag on the axis like a price tag (the tick under it gives way), in the legend',
      'class="ja-med"' in ja and '<g class="ja-medtag"><title>The median of the earlier prices shown' in ja and 'Math.abs(+y-4-ym)<11?\'\':m' in ja
      and 'Median before</span>' in ja and '.ja-svg .ja-medtag rect{fill:var(--ja-muted)}' in css)
check('no text runs into the next cell: every cell holds its own text (names wrap, the "units differ" note under the name)',
      'html body .ja .ja-table td,html body .ja .ja-table th{overflow:hidden}' in css and 'html body .ja .ja-table .ja-warn{display:block;' in css
      and 'html body .ja .ja-table tbody th{white-space:normal;overflow-wrap:anywhere}' in css and 'html body .ja .ja-table tbody th{min-width:200px}' in css)
check('… a figure tile puts its figure first (a narrow tile cuts the name at the end, not the figure)',
      'function timeTiles(' not in ja)   # 1C79: those figures are gone
check('the period in months ("this year" was too close to "12 months"): the Jobs dashboard 1 · 3 · 6 · 12 months · All, Analysis 3M · 6M · 12M · 24M · All',
      "[['1','1 month'],['3','3 months'],['6','6 months'],['12','12 months'],['all','All']]" in read('web/job_dashboard.js') and "['3','3M','The last 3 months']" in ja
      and "{months:+st.range||12}" in read('web/job_dashboard.js') and 'This year' not in read('web/job_dashboard.js'))
import subprocess  # noqa: E402
out = subprocess.run(['node', '-e', r"""const J=require(process.argv[1]);
const R=[{date:'2026-12-10',status:'Preparing',origin:'A',destination:'B'},{date:'2026-11-20',status:'Finalized',value:100,origin:'A',destination:'B',supplier:'X'},
 {date:'2026-06-10',status:'Manager Approved',value:50,origin:'C',destination:'D',supplier:'Y'},{date:'',status:'Preparing'}];
const m=o=>J.model(R,{...o,today:'2026-12-14'});const a=m({months:1}),c=m({months:3}),s=m({months:6}),y=m({months:12}),all=m({all:true});
console.log(JSON.stringify([a.weeks,a.months.length,a.total,a.value,c.weeks,c.months.length,s.weeks,s.months.length,s.total,y.months.length,y.total,all.total,a.stand.map(x=>x.n).join(','),a.routes.length,a.months[0].long]))""",
                      os.path.join(ROOT, 'web', 'job_dashboard.js')], capture_output=True, text=True, timeout=60)
check('… 1 and 3 months a column a week (the column searches that week), 6 and 12 a month; every box counts the period — where the jobs stand counts every job',
      out.stdout.strip() == '[true,6,2,100,true,14,false,6,2,12,3,4,"2,0,1,1,0,0",1,"from 2026-11-14 to 2026-11-15"]', out.stdout + out.stderr)
jd = read('web/job_dashboard.js')
check('the Jobs overview writes no money (no "RM …" in the line, the table view or the tooltips); no "N jobs" under the search box',
      'RM ${money' not in jd and 'Approved RM' not in jd.split("data-jd-chart=\"value\"")[0] and 'id="libraryCount" hidden' in read('web/quotation_workbench.html'))
check('Analysis shows a job as J-74 (stored Q-74) in Details and on "Open J-74", over time and per km alike',
      ("const jref=r=>String(r||'').trim().replace(/^Q-(\\d+)$/i,'J-$1');" in ja or "const jref=r=>String(r||'').trim().replace(/^Q-(\\d+)$/i,(_,d)=>jnum(d));" in ja) and "ref:jref(p.ref)" in ja and "?jref(x.invoice):''" in ja)
check('the key under the chart: the suppliers\' chips, then the marks (1C77: the chips moved down from the filters)', 'keyRow(chips,S.data&&!S.err&&!S.table&&vis.length?legendHtml([],false,true)' in ja)

# ── fresh files, English ─────────────────────────────────────────────────────────────────────────────────────────
check('the changed files load fresh (1C76 or later)', re.search(r'job_analysis\.js\?v=1C(7[6-9]|[89]\d)\b', qhtml) and re.search(r'job_analysis\.css\?v=1C(7[6-9]|[89]\d)\b', qhtml) and re.search(r'quotation_workbench\.html\?v=1C(7[6-9]|[89]\d)\b', idx) and re.search(r'job_dashboard\.js\?v=1C(7[6-9]|[89]\d)\b', qhtml))
check('English only', not re.search(r'[㐀-鿿豈-﫿]', ja + css))
check('the header names 1C76 or later', re.match(r'/\* BoilerMech 1C(7[6-9]|[89]\d)', ja))
print('%d checks passed' % passed)
