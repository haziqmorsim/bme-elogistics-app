"""1C72 — the manager's / the COO's fee-by-fee ticks are optional (said so, never needed to approve), and the Analysis
reads better: Per km (a row per supplier on one RM / km scale against the typical rate for this distance, the market on
top), By distance (the earlier trips by the km driven), one line above each chart that says what it shows, and a quote per
LCL never set against trip prices. Static checks; the browser checks run against the test server."""
import inspect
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


ja, jacss, qwb, jobs_css = read('web/job_analysis.js'), read('web/job_analysis.css'), read('web/quotation_workbench.js'), read('web/jobs_1c69.css')
qhtml, idx = read('web/quotation_workbench.html'), read('web/index.html')

# ── the ticks are optional ───────────────────────────────────────────────────────────────────────────────────────────
check('Analysis: nothing ticked says "Ticks optional" — no "0 / 14" waiting to be filled; ticked: "M 3 of 14 · optional"',
      "<span class=\"opt\">Ticks optional</span>" in ja and "${n[as]} of ${n.total}</span>`).join('')+'<span class=\"opt\">optional</span>'" in ja
      and 'Approving the job never needs a tick.' in ja and '.ja-tkn.none>span.opt{' in jacss)
check('… a tick button says it is optional', "`Optional — tick when you have checked this fee (${WHO[as]})`" in ja)
check('the approval panel: an optional line when nothing is ticked, "(optional)" with the counts', 'Optional — the manager and the COO can tick the fees they have checked. Approving does not need them.' in qwb
      and 'Ticked fee by fee <small>optional</small>' in qwb and '/ ${c.total}' not in qwb.split('function qxFeeCheckSummary')[1][:1500]
      and 'html body #approvalPanel .qx-feechecks.none{' in jobs_css)
import quotation_board
src = inspect.getsource(quotation_board.decision_action)
check('approving a job never looks at the ticks (the server)', 'feeChecks' not in src and 'fee_check' not in src)

# ── three views ──────────────────────────────────────────────────────────────────────────────────────────────────────
check('Over time · Per km · By distance (remembered); Per km and By distance only for lorry and transport fees',
      'data-ja-view="km"' in ja and 'data-ja-view="dist"' in ja and ">Per km</button>" in ja and ">By distance</button>" in ja
      and "const view=()=>(S.view==='km'||S.view==='dist')&&kmFits(S.row)?S.view:'time';" in ja
      and "for(const [plot,fn] of [['time',plotTime],['km',plotBench],['dist',plotKm]])" in ja)

# ── Per km ─────────────────────────────────────────────────────────────────────────────────────────────────────────
check('Per km: the trips of about this distance — this route, and within ±30 % of the km (±50 % when fewer than 3)',
      'function benchOf(M){' in ja and 'for(const f of [.3,.5]){const b=base.filter(p=>p.same||Math.abs(p.km-jk)<=jk*f);' in ja)
check('… the market row (the middle half, the lowest–highest, the median) and the typical rate through every row',
      "class=\"ja-mk-box\"" in ja and "class=\"ja-mk-med\"" in ja and 'Typical ${MONEY(B.typ)} / km' in ja and '.ja-svg .ja-mk-box' in jacss)
check('… a row per supplier: its earlier trips (○ quote, ● invoice), ◆ this job standing out, this job\'s gap to the typical on the right',
      'function benchRows(M,B)' in ja and "class=\"ja-pt now bnow\"" in ja and '.ja-svg .ja-pt.bnow{' in jacss and "vs typical`}</text>" in ja)
check('… trips at the same rate side by side, every mark clickable and reached with the keys row by row',
      'const lanes=[0,-6,6,-11,11]' in ja and 'hits.push({key:hitKey(k,p),k,row:i,' in ja and '(hits[a].row??0)-(hits[b].row??0)' in ja)
check('… the typical rate is the market\'s: every supplier\'s trips of these dates, whichever chips are off',
      'const base=raw.filter(p=>keepKind(p)&&(!cut||p.date>=cut));' in ja and 'const fit=fitLine(base,job&&job.km);' in ja)
check('… the table and the trips list keep to the trips it compares; its picks open the point on the view shown',
      "const pool=v==='km'&&B?M.pts.filter(p=>B.inBand(p)):M.pts;" in ja and 'data-ja-pick="${plot}"' in ja and 'function kmTableView(M,B)' in ja)
check('… a legend for the market bar and the typical line; the caption says which trips were compared',
      'Middle half of the trips' in ja and '>Typical rate</span>' in ja and 'compared with trips of ${fmtKm(B.lo)}' in ja)
check('… a quote per LCL / CBM / tonne is not a trip: "per LCL", no ◆, not the lowest, no gap to the typical',
      'const TRIP_UOM=' in ja and 'notTrip:!!u&&!TRIP_UOM.test(u)' in ja and 'not a trip price' in ja and 'const now=M.now.filter(n=>n.perKm>0&&!n.notTrip);' in ja)
check('… it fits a 1366 × 768 screen (a row 40 px), By distance a little lower', 'style="height:${Math.round(n*40+52)}px"' in ja
      and '.ja-right.km .ja-plot[data-plot="dist"]{min-height:clamp(200px,31vh,390px)}' in jacss and '.ja-plot.bench[data-plot]{flex:none;min-height:0;max-height:none}' in jacss)

# ── one line above each chart ──────────────────────────────────────────────────────────────────────────────────────
check('one line says what the chart shows: the lowest of this job against the median (over time) / the typical (per km)',
      'function timeHead(mine,other)' in ja and 'function kmHead(M,B)' in ja and 'Lowest for this job: ' in ja and '.ja-insight{' in jacss)
check('over time: a quote in another unit is said to be (2,950 / LCL), is not "lowest", and "vs last" is against the same unit',
      "${e.s.nowUom&&unit&&e.s.nowUom!==unit?' / '+esc(e.s.nowUom):''}" in ja and 's.nowUom===unit' in ja
      and 'const other=s.nowUom&&unit&&s.nowUom!==unit,same=p=>!s.nowUom||!p.uom||p.uom===s.nowUom;' in ja)

# ── a narrow card ──────────────────────────────────────────────────────────────────────────────────────────────────
check('on a narrow card the view switch goes under the title (the title was one word a line)',
      '@media (max-width:700px){.ja-right .ja-card-head{flex-direction:column;align-items:stretch}.ja-right .ja-card-head h3{flex:none}' in jacss)
check('no Chinese on the page', not re.search(r'[㐀-鿿]', ja))
check('the changed files load fresh (1C72)', all(x in qhtml for x in ('job_analysis.js?v=1C72', 'job_analysis.css?v=1C72', 'quotation_workbench.js?v=1C72', 'jobs_1c69.css?v=1C72'))
      and 'quotation_workbench.html?v=1C72' in idx)

print('%d checks passed' % passed)
