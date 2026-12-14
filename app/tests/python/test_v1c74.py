"""1C74 — Per km said in ringgit: is each quote a fair price for this trip? The fair price (the typical rate per km of
the trips of about this distance x this trip's km) with its usual range, each supplier's quote against it with a verdict
(Good price / Fair / High), its last quote and last invoice at this trip's km, what it usually charges against the
market, and the rate per km by distance. Synthetic data only."""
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
qhtml, idx = read('web/quotation_workbench.html'), read('web/index.html')

# ── the fair price ───────────────────────────────────────────────────────────────────────────────────────────────
check('the fair price for this trip: the typical rate per km of the trips of about this distance x this trip\'s km',
      'function fairOf(B){' in ja and 'const fair=B.typ*jk;' in ja)
check('… its usual range: the middle half of the trips (q1..q3 x km), the fair price always inside it; fewer than 3 trips: +/- 5 %',
      'const ranged=B.n>=3&&B.q3>B.q1;' in ja and 'lo:ranged?Math.min(B.q1*jk,fair):fair*.95,hi:ranged?Math.max(B.q3*jk,fair):fair*1.05' in ja)
check('… a verdict on a price: Good price below the usual range, Fair in it, High above it, and the ringgit and % off the fair price',
      'function verdict(v,F){' in ja and "const k=v<F.lo-0.005?'good':v>F.hi+0.005?'high':'fair';" in ja
      and "word:{good:'Good price',fair:'Fair',high:'High'}[k],d,pct" in ja)

# ── three figures ────────────────────────────────────────────────────────────────────────────────────────────────
check('three figures: the fair price for this trip, the best quote with its verdict, RM / km by distance',
      "k:'Fair price for this trip'" in ja and "k:'Best quote'" in ja and "k:'RM / km by distance'" in ja
      and "under':'over'} the fair price" in ja)
check('… the fair price says its usual range, the trips it is from and where the market is going',
      'usual ${short(F.lo)}–${short(F.hi)} · ' in ja and 'trip${B.n===1?\'\':\'s\'} of ~${fmtKm(j.km)} km' in ja
      and '· market <em class="${offCls(T.pct)}"' in ja)
check('… RM / km by distance: the market median of each distance band, this trip\'s band lit (short trips cost more a km)',
      'const KM_BANDS=[[0,25,' in ja and 'function distBands(M){' in ja and 'median(ps.map(p=>p.perKm))' in ja
      and 'function bandsSvg(bands,jk)' in ja and '.ja-mini rect.on{' in jacss)
check('… the figures need no chart: the old gap bars, % axis and sparkline are gone',
      'ja-bar' not in ja and '◂ Cheaper' not in ja and 'function spark(' not in ja and '.ja-spark' not in jacss and "k:'Rate trend'" not in ja)

# ── the rows ─────────────────────────────────────────────────────────────────────────────────────────────────────
check('a row per supplier, the best first, on one ringgit scale for this trip: the usual range, the fair price (dashed)',
      'function plotBench(W,H)' in ja and '<text class="ja-unit" x="8" y="${pt+ih+15}">RM / trip</text>' in ja
      and 'Fair price ${short(F.fair)}' in ja and 'class="ja-zero"' in ja)
check('… ◆ its quote, a line from the fair price to it, its last quote and last invoice of this distance at this trip\'s km',
      'class="ja-pt now bnow"' in ja and 'class="ja-stem ${vCls(V)}"' in ja and 'const x=X(p.perKm*jk);' in ja)
check('… the verdict on the right, with the ringgit off the fair price; a price per LCL says "per LCL — not a trip"',
      'class="ja-vchip ${V.k}"' in ja and 'class="ja-vword ${V.k}"' in ja and 'rmDiff(V.d)' in ja
      and "${r.other?`per ${esc(String(r.other.uom).slice(0,6))}`:'No price'}" in ja and "${r.other?'not a trip':'in this job'}" in ja)
check('… the words in the chart only when no mark is on the row (never over a mark)',
      "if(!r.lq&&!r.li)g+=`<text class=\"ja-bs\"" in ja)
check('… a supplier\'s usual rate: the median per km of its trips of this distance',
      'usual:mine.length?median(mine.map(p=>p.perKm)):null' in ja)
check('… this job\'s card says the fair price and the verdict', "rows.push(['Fair price',`RM ${MONEY(h.fair)}" in ja
      and "rows.push(['Verdict',`<span class=\"ja-verdict ${h.verdict.k}\">" in ja and 'fair:F.fair,verdict:V,' in ja)

# ── the table ────────────────────────────────────────────────────────────────────────────────────────────────────
check('the table: this job, against the fair price, usually vs market, last quote, last invoice (a click shows it on the chart)',
      'function verdictTable(M,B){' in ja and '<th scope="col">Against fair price</th>' in ja and '>Usually vs market</th>' in ja
      and 'data-ja-pick="km"' in ja and "(v==='km'&&B?verdictTable(M,B):kmStatsHtml(M,v,B))" in ja)
check('… whether this quote is higher or lower than the supplier usually charges', "` · now ${nowPct-u>0?'higher':'lower'}`" in ja)
check('… fits the panel at 1366 (tight cells), scrolls sideways on a phone with the supplier kept in view',
      '.ja-right .ja-stats.ja-vt th,.ja-right .ja-stats.ja-vt td{padding:5px 8px}' in jacss
      and '.ja-stats.ja-vt tbody th,.ja-stats.ja-vt thead th:first-child{position:sticky;left:0;' in jacss)
check('… the caption says which trips the fair price is from', 'fair price${B.n>=3?\' and usual range (the middle half)\':\'\'} from' in ja)

# ── English only, fresh files ────────────────────────────────────────────────────────────────────────────────────
check('Analysis is in English (no CJK)', not re.search(r'[㐀-鿿豈-﫿]', ja + jacss))
check('the changed files load fresh (1C74 or later)', re.search(r'job_analysis\.js\?v=1C(7[4-9]|[89]\d)', qhtml) and re.search(r'job_analysis\.css\?v=1C(7[4-9]|[89]\d)', qhtml)
      and re.search(r'quotation_workbench\.html\?v=1C(7[4-9]|[89]\d)', idx))
check('the header of job_analysis.js names 1C74 and says what Per km shows', re.match(r'/\* BoilerMech 1C(7[4-9]|[89]\d)', ja) and 'Per km    — (1C74' in ja)

print('%d checks passed' % passed)
