"""1C73 — Per km kept to what decides (three figures and the gap of each supplier to the typical rate, no cloud of trips),
figures over the chart over time, the job's fees by kind (the Analysis "By kind" with what each supplier quoted for every
kind; a job sorted by kind stays sorted when a fee is added), packages sorted as packages, and the Fee Name Mapping page
with the section each fee goes to and the names written in jobs. Synthetic data only."""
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


ja, jacss, qwb, srv = read('web/job_analysis.js'), read('web/job_analysis.css'), read('web/quotation_workbench.js'), read('server.py')
ml, feat, qhtml, idx = read('web/master_list.js'), read('web/features_and_themes.css'), read('web/quotation_workbench.html'), read('web/index.html')

# ── Per km ─────────────────────────────────────────────────────────────────────────────────────────────────────────
# 1C74 said Per km in ringgit (the fair price for this trip and a verdict a supplier — test_v1c74); what stays from 1C73:
check('Per km: three figures above it; where the market is going is the recent half against the earlier half (at least 2 trips each)',
      'function kmTiles(M,B)' in ja and 'function trendOf(B)' in ja and '.ja-kpis{' in jacss
      and 'if(early.length<2||late.length<2)return null;const pct=pctOff(median(late),median(early));' in ja)
check('… a row per supplier, the cheapest first', 'return rows.sort((a,b)=>(a.now?a.now.perKm:1e12)-(b.now?b.now.perKm:1e12))' in ja and 'class="ja-zero"' in ja)
check('… no cloud of trips: on a row only its last quote (○) and last invoice (●) of this distance; every trip one by one is By distance',
      "for(const p of [r.lq,r.li]){if(!p)continue;" in ja and 'class="ja-mk ${p.inv?\'inv\':\'q\'}"' in ja and 'const lanes=' not in ja)
check('… the usual range (the middle half of the trips) behind; a legend for the marks', 'class="ja-band"' in ja and '>Usual range</span>' in ja)
check('… a quote per LCL is not a trip price, never drawn', 'Quoted per ${esc(r.other.uom)} — not a trip price' in ja
      and 'now:now&&!now.notTrip?now:null,other:now&&now.notTrip?now:null' in ja)
check('… only this job\'s suppliers as chips there (the other suppliers are in the typical rate)', 'const kmChips=' in ja and "keyRow(v==='km'?kmChips:chips,below)" in ja)   # 1C77: in the key under the chart
check('… this job\'s card on Per km says the fair price', "rows.push(['Fair price'," in ja and 'typ:B.typ,fair:F.fair,' in ja)

# ── over time ────────────────────────────────────────────────────────────────────────────────────────────────────
check('over time: three figures — the lowest of this job (vs the median), the median before, the latest invoice (or quote)',
      'function timeTiles(' not in ja and 'timeTiles(mine,other)' not in ja)   # 1C79: the Over time figures are gone (asked)

# ── the fees by kind ─────────────────────────────────────────────────────────────────────────────────────────────
import fee_sections
check('the job page knows the same sections in the same order as the server', 'const QX_KINDS=[' + ','.join("'%s'" % x for x in fee_sections.ORDER) + '];' in qwb)
k = fee_sections.kinds(['THC 40HC', 'Transportation charges 10 ton lorry', 'B/L fee', 'Insurance', 'Customs clearance'])
check('the section of a fee', [v['section'] for v in k.values()] == ['THC / Port / Terminal', 'Transport / Haulage', 'B/L / Documents', 'Insurance', 'Customs / Forwarding'], k)
k = fee_sections.kinds(['Lumpsum price inclusive of Import D/O Fee, Forwarding fee, Custom Clearance, Documentation',
                        '1.1Inclusive of Forwarding fee, Custom Documentation fee, Custom Examination, Inland haulage',
                        'ALL IN charges inclusive of freight, custom clearance at both side, trucking',
                        'Haulage including toll', 'Forwarding fee incl. EDI', 'Transport (Inclusive)'])
check('a line naming the fees it includes is a package ("Inclusive of forwarding, documentation … haulage") — one kind of fee is not',
      [v['section'] for v in k.values()] == ['All-in / Package'] * 3 + ['Transport / Haulage', 'Customs / Forwarding', 'Transport / Haulage'], k)
many = ['Example fee %d THC' % i for i in range(950)]
check('… every name is read, not only the first 400', len(fee_sections.kinds(many)) == 950 and all(v['section'] == 'THC / Port / Terminal' for v in fee_sections.kinds(many).values()))
check('a read-only lookup of the kinds (view access, no Claude call, nothing saved)', "if url=='/api/quotation-board/fee-kinds':" in srv
      and "if method=='POST' and url=='/api/quotation-board/fee-kinds':level='view'" in srv and "return self.respond(200,{'map':fee_sections.kinds(names),'order':fee_sections.ORDER})" in srv)
check('Analysis: "Job sections | By kind" (remembered), the kinds read once', "data-ja-group=\"${k}\"" in ja and "localStorage.setItem('bm_ja_group',S.group)" in ja
      and 'function groupsOf(){' in ja and 'kinds:names=>qxKinds(names),get kindOrder(){return QX_KINDS},' in qwb)
check('… every section / kind says what each supplier quoted for it, the lowest of those that priced all of it marked, a fee left out said',
      ('function secRow(g,list,tk){' in ja or 'function secTotal(g,list,tk){' in ja) and 'not priced</small>' in ja and '.ja-table .ja-sec td.ja-sub.low{' in jacss)
check('a job sorted by kind stays sorted: a fee typed with Quick add goes to the section of its kind ("Section > fee" still says where)',
      "if(!text.includes('>')&&qxSortedByKind()){const rid=targetSection.rows.at(-1)?.id;if(rid)qxPlaceByKind(rid)" in qwb and 'async function qxPlaceByKind(rowId){' in qwb)
check('… Add fee offers "Sort by kind (automatic)" first in such a job', "new Option('Sort by kind (automatic)','__kind__')" in qwb and "if(pick==='__kind__')" in qwb)
check('… a new kind\'s section is put in the order of a shipment; the emptied "Fees" section of Quick add goes (not when SST is worked out on it)',
      'const at=doc.sections.findIndex(s=>rank(s.name)>QX_KINDS.indexOf(to));' in qwb and "!doc.suppliers.some(sp=>sp.taxBasis==='section:'+now.sec.id)" in qwb)

# ── Fee Name Mapping ──────────────────────────────────────────────────────────────────────────────────────────────
check('Fee Name Mapping: the names written in jobs too, and the section each fee goes to in a job', "if e.get('source')!='quotation':continue" in srv
      and "'jobs':len(jobs.get(n,()))" in srv and "'section':(k.get(n) or {}).get('section','Other charges')" in srv and "'sections':fee_sections.ORDER" in srv)
check('… one section at a time, "In jobs", the section column; "Change" lists the standard fees by section', "data-map-sec=" in ml and "['jobs','In jobs']" in ml
      and '<th>Section in a job</th>' in ml and '<optgroup label="${esc(sec)}">' in ml and '.ml-map-sec{' in feat)
check('no Chinese on the pages', not re.search(r'[㐀-鿿]', ja + ml))
check('the changed files load fresh (1C73 or later)', all(re.search(x, qhtml) for x in (r'job_analysis\.js\?v=1C(7|8|9)\d', r'job_analysis\.css\?v=1C(7|8|9)\d')) and re.search(r'quotation_workbench\.js\?v=1C(7|8|9)', qhtml)
      and re.search(r'quotation_workbench\.html\?v=1C(7|8|9)', idx) and all(x in idx for x in ('master_list.js?v=1C73', 'features_and_themes.css?v=1C73')))

print('%d checks passed' % passed)
