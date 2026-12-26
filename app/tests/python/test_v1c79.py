"""1C79 — Packing List › Combine: half-full packages of a draft that can go together ("put G-21 into G-04"), counted against
the same goods on the same list, checked for packer, goods and weight, written into the packing plan; Claude checks the
steps and adds ideas (packing_combine_ai.py, only packages of the list, never dangerous goods mixed). Job Analysis: the
three figures above the Over time chart are gone. Lorry Quotes: "Ask for new rates" on a quotation that is ending.
Synthetic data only."""
import json
import os
os.environ['BM_AI_ANSWER_CACHE'] = 'off'   # 1C85 (5): made-up AI answers are never kept between test runs
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
passed = 0


def check(name, ok, info=''):
    global passed
    if not ok:
        raise AssertionError('FAIL %s %s' % (name, str(info)[:500]))
    passed += 1


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


cb, cbcss, page, board, view = read('web/packing_combine.js'), read('web/packing_combine.css'), read('web/packing_page.js'), read('web/packing_board.js'), read('web/packing_view.js')
ja, lq, lqcss, srv = read('web/job_analysis.js'), read('web/lorry_quotes.js'), read('web/lorry_quotes.css'), read('server.py')

# ── the page and where it is ───────────────────────────────────────────────
check('a Combine page of the open list, with the number of steps on its tab (1C80: the list has its own pages)',
      "LIST=['draft','analysis','photos','combine','load','pack']" in page
      and 'data-tab="combine"' in page and 'id="pkCombChip"' in page and 'function combineChip()' in page)
check('… also in the page opened on its own', re.search(r'packing_combine\.js\?v=1C(79|[89]\d)', read('web/quotation_packing_list.html')) and re.search(r'packing_combine\.css\?v=1C(79|[89]\d)', read('web/quotation_packing_list.html')))
check('… its files load with the page (new version token)', "'packing_combine.js'," in view and re.search(r"packing_combine\.css(?:\?v=|'\+Q\('packing_combine\.css',')1C(79|[89]\d)", view)
      and re.search(r"const V='1C(79|[89]\d)';", view) and re.search(r'packing_view\.js\?v=1C(79|[89]\d)', read('web/index.html')))
check('3D packing lists the same steps ("Half-full — go together"), applies them as item lines moved, and a card says where it can go',
      "type:'combine'" in board and 'function combineInto(h,guests)' in board and "combine:'Half-full — go together'" in board
      and '→ can go into ${esc(base(c.host).id)}' in board and '← ${esc(c.guests.map(g=>base(g).id).join(\', \'))} can go into it' in board)
check('… the Combine page and 3D packing share one plan (planOf / replan; a saved plan is kept on the list)',
      'function planOf(list)' in board and 'function replan(list)' in board and 'S.src.plan=changed()?value:null;' in board
      and "const B=ctx.board&&ctx.board();try{if(B&&B.replan)B.replan(x)}catch(e){}" in cb)
check('Analysis counts the steps among what can be gained', "kind:'combine'" in page and "combine:['Half-full packages','k-review']" in page)
check('English only in the new files', not re.search('[一-鿿]', cb + cbcss + read('backend/packing_combine_ai.py')))

# ── the arithmetic, on a synthetic draft ───────────────────────────────────
def P(id, n, ptype, sec, desc, kg, L, W, H, pickup, items, cat='Other'):
    return {'id': id, 'n': n, 'ptype': ptype, 'sec': sec, 'desc': desc, 'cat': cat, 'kgEach': kg, 'L': L, 'W': W, 'H': H, 'pickup': pickup,
            'items': [{'desc': d, 'qty': q, 'uom': u} for d, q, u in items]}


B, R, I = 'EXAMPLE WORKS', 'EXAMPLE REFRACTORY', 'EXAMPLE INSULATION'
pk = [
    P('B-1', 1, 'PACKAGE', 'STEAM DRUM', 'STEAM DRUM', 10900, 6.9, 2.1, 2.1, B, [('STEAM DRUM 1500MM ID', 1, 'UNIT')]),
    P('R-1 TO R-4', 4, 'CRATE', 'REFRACTORY', 'FIREBRICKS', 1450, 1.30, 1.30, 1.20, R, [('SK 34 FIREBRICKS 230X114X76', 1344, 'PCS')]),
    P('R-5', 1, 'CRATE', 'REFRACTORY', 'FIREBRICKS', 520, 1.30, 1.30, 1.20, R, [('SK 34 FIREBRICKS 230X114X76', 120, 'PCS')]),
    P('R-6 TO R-7', 2, 'CRATE', 'REFRACTORY', 'CASTABLE', 1610, 1.30, 1.30, 1.20, R, [('ECOKAST 14 CASTABLE 25KG BAG', 120, 'BAGS')]),
    P('R-8', 1, 'CRATE', 'REFRACTORY', 'CASTABLE', 490, 1.30, 1.30, 1.20, R, [('ECOKAST 14 CASTABLE 25KG BAG', 18, 'BAGS')]),
    P('R-9', 1, 'CRATE', 'REFRACTORY', 'MORTAR & CASTABLE', 430, 1.30, 1.30, 1.20, R, [('SK 34 MORTAR 25KG BAG', 6, 'BAGS'), ('ECOKAST 14 CASTABLE 25KG BAG', 10, 'BAGS')]),
    P('I-1 TO I-4', 4, 'CRATE', 'INSULATION', 'ROCKWOOL SLABS', 290, 2.16, 1.32, 1.95, I, [('ROCKWOOL SLAB 100KG/M3 50MM', 84, 'PCS')]),
    P('I-5', 1, 'CRATE', 'INSULATION', 'ROCKWOOL SLABS', 105, 2.16, 1.32, 1.95, I, [('ROCKWOOL SLAB 100KG/M3 50MM', 6, 'PCS'), ('CERAMIC FIBRE ROPE 25MM', 4, 'ROLLS')]),
    P('I-6', 1, 'CRATE', 'INSULATION', 'ROCKWOOL SLABS', 110, 2.16, 1.32, 1.95, I, [('ROCKWOOL SLAB 100KG/M3 50MM', 8, 'PCS')]),
    P('G-01', 1, 'CASE', 'AIR COMPRESSOR & DRYER', 'AIR COMPRESSOR', 500, 2.13, 1.03, 1.46, B, [('AIR COMPRESSOR 15HP', 1, 'UNIT')]),
    P('G-02', 1, 'CASE', 'AIR COMPRESSOR & DRYER', 'AIR DRYER', 108, 0.67, 0.49, 1.17, B, [('AIR DRYER 10HP', 1, 'UNIT')]),
    P('G-03', 1, 'CASE', 'FITTINGS & BOLTS', 'FITTINGS', 880, 1.44, 1.18, 0.79, B, [('ELBOW SCH40 LR 1"', 40, 'PCS'), ('BOLT & NUT M12 X 50', 800, 'PCS')]),
    P('G-04', 1, 'CASE', 'FITTINGS & BOLTS', 'BOLTS & NUTS', 330, 1.44, 1.18, 0.79, B, [('BOLT & NUT M16 X 60', 300, 'PCS'), ('WASHER M16', 300, 'PCS')]),
    P('G-05', 1, 'CASE', 'PAINT', 'PAINT', 60, 0.90, 0.88, 1.33, B, [('HEAT RESISTANT PAINT 20L', 2, 'PAILS')]),
    P('G-06', 1, 'CASE', 'CHEMICALS', 'WATER TREATMENT CHEMICALS', 396, 1.49, 0.77, 1.21, B, [('BOILER WATER CHEMICAL 25KG', 14, 'DRUMS')]),
    P('G-07 TO G-09', 3, 'CASE', 'CEMENT & GROUT', 'GROUT', 1466, 1.33, 1.25, 1.57, B, [('GROUT 215 25KG BAG', 150, 'BAGS')]),
    P('G-10', 1, 'CASE', 'CEMENT & GROUT', 'GROUT', 900, 1.33, 1.25, 1.57, B, [('GROUT 215 25KG BAG', 30, 'BAGS')]),
    P('G-11', 1, 'CASE', 'CEMENT & GROUT', 'GROUT', 450, 1.33, 1.25, 0.99, B, [('GROUT 215 25KG BAG', 15, 'BAGS')]),
    P('G-21', 1, 'CASE', 'FITTINGS & BOLTS', 'GASKETS', 60, 0.80, 0.60, 0.50, B, [('SPIRAL WOUND GASKET 2"', 20, 'PCS'), ('GASKET SHEET 1.5MM', 2, 'ROLLS')]),
    P('G-22', 1, 'CASE', 'FITTINGS & BOLTS', 'GASKETS', 40, 0.60, 0.50, 0.40, 'OTHER PACKER', [('GASKET SHEET 3MM', 2, 'ROLLS')]),
]
node = r"""
global.window={};global.localStorage={getItem(){return null},setItem(){}};
require(process.argv[1]+'/web/packing_combine.js');const C=window.BMPackCombine;
const L=JSON.parse(process.argv[2]);const r=C._test.engine(L,null);
const plan={moves:[0,1].map(k=>({from:L.packages.findIndex(p=>p.id==='G-11'),item:k,to:L.packages.findIndex(p=>p.id==='G-10'),qty:null})).slice(0,1)};
const r2=C._test.engine(L,plan);
console.log(JSON.stringify({steps:r.steps.map(s=>({g:s.guestIds,h:s.hostId,before:Math.round(s.before*100),after:Math.round(s.after*100),how:s.how,kg:Math.round(s.kgAfter),ref:s.kgRef&&s.kgRef.id})),
  alone:r.alone.map(a=>[a.q.id,a.why]),unknown:r.unknown.map(a=>[a.q.id,a.why]),
  applied:r2.applied.map(a=>[a.guestIds,a.hostId]),steps2:r2.steps.map(s=>s.hostId),
  keys:['SK 34 FIREBRICKS 230X114X76','BOLT & NUT M16 X 60','ROCKWOOL SLAB 100KG/M3 50MM','GROUT 215 (25KG) BAG'].map(C._test.ikey),
  find:C.find(L,null).map(s=>s.title),
  haz:C._test.prep({packages:['GAS DUCT FLANGE','P GAUGE OIL 2"','YELLOW GREASE 2KG/TIN','PAINTED STEEL PLATE','LPG GAS CYLINDER','HYDRAULIC OIL 20L','HEAT RESISTANT PAINT'].map((d,i)=>({id:'H-'+i,n:1,ptype:'CASE',L:1,W:1,H:1,kgEach:10,items:[{desc:d,qty:1,uom:'PCS'}]}))},null).map(q=>q.haz)}));
"""
try:
    out = subprocess.run(['node', '-e', node, ROOT, json.dumps({'label': 'PB2345 draft', 'packages': pk})], capture_output=True, text=True, timeout=60)
    got = json.loads(out.stdout.strip().split('\n')[-1])
except Exception as e:  # noqa: BLE001
    got = None
    if os.environ.get('BM_NEED_NODE') == '1':
        raise
if got is not None:
    S = {(tuple(s['g']), s['h']): s for s in got['steps']}
    check('the goods of an item line, for counting: its first three words', got['keys'] == ['SK 34 FIREBRICKS', 'BOLT NUT M16', 'ROCKWOOL SLAB 100KG/M3', 'GROUT 215 BAG'], got['keys'])
    check('four steps on the draft', len(got['steps']) == 4, got['steps'])
    s = S.get((('R-8',), 'R-5'))
    check('counted: R-5 holds 120 of the 336 bricks a crate of R-1 TO R-4 holds (36 %), R-8 18 of 60 bags (30 %) → 66 %, 1,010 kg ≤ 1,610 kg',
          s and s['before'] == 36 and s['after'] == 66 and s['how'] == 'counted' and s['kg'] == 1010 and s['ref'] == 'R-6 TO R-7', s)
    s = S.get((('G-11',), 'G-10'))
    check('… a lower case into a taller one: 15 bags count against what the taller case holds (50) → 60 % + 30 % = 90 %',
          s and s['before'] == 60 and s['after'] == 90 and s['how'] == 'counted', s)
    s = S.get((('G-21',), 'G-04'))
    check('a small case into a half-full one of the same goods and packer: G-21 into G-04 (estimate: by weight against G-03, at most its own case)',
          s and s['before'] == 38 and s['after'] == 55 and s['how'] == 'estimate' and s['kg'] == 390 and s['ref'] == 'G-03', s)
    s = S.get((('I-6',), 'I-5'))
    check('… the rest of the insulation into one crate (estimated: a line without a size reference)', s and s['after'] == 74 and s['how'] == 'estimate', s)
    al = dict(got['alone'])
    check('left as it is, and why: R-9 would make R-5 more than 85 % full', 'R-9' in al and 'more than 85%' in al['R-9'], got['alone'])
    un = dict(got['unknown'])
    check('a machine crated on its own is never filled; paint and chemicals stay apart; another packer never shares',
          un.get('G-01') == 'one machine crated on its own' and not any('G-05' in s['g'] or s['h'] in ('G-05', 'G-06') for s in got['steps'])
          and not any('G-22' in s['g'] or s['h'] == 'G-22' for s in got['steps']), (got['unknown'], got['steps']))
    check('a step in the plan (every line of G-11 moved into G-10) is "in the plan", not offered again',
          got['applied'] == [[['G-11'], 'G-10']] and 'G-10' not in got['steps2'], (got['applied'], got['steps2']))
    check('dangerous goods by their words: a gas cylinder, a named oil, paint — not a gas duct, an oil gauge, grease or painted steel',
          got['haz'] == [False, False, False, False, True, True, True], got['haz'])
    check('… the same steps for 3D packing and Analysis, in plain words', 'G-21 → into G-04' in got['find'] and len(got['find']) == 4, got['find'])

check('a step says why with numbers: how full and from which package, the weight against the same size, same packer and goods',
      ', the same size, holds ${qt(p.c.cap)}' in cb and ', the same size, carries ${n0(s.kgRef.kg)} kg' in cb and 'same packer (${esc(h.p.pickup||\'—\')})' in cb)
check('limits: 95 % when counted, 90 % when counted against another size, 85 % when estimated; weight ≤ the same size × 1.05',
      "const LIM={counted:.95,scaled:.9,estimate:.85};" in cb and 'kgAfter<=kr.kg*1.05' in cb)
check('dangerous goods: paint, chemicals, gases in cylinders, fuels, named oils, batteries — not a gas duct, an oil gauge or grease',
      all(w in cb for w in ('PAINT(?!ED)', 'GAS\\s+(CYLINDER|BOTTLE|TANK)', '(FUEL|THERMAL|HYDRAULIC|LUBE|ENGINE)\\s+OIL', 'BATTER(Y|IES)')) and '|GREASE|' not in cb)
check('"Add to plan" moves every item line of the guest into the host; "Take out of the plan"; "Not this one" remembered',
      "plan.moves.push({from:g,item:k,to:host,qty:null})" in cb and 'data-pkc-undo' in cb and "localStorage.setItem(lsKey(ctx.list.label)" in cb)

# ── the AI check ───────────────────────────────────────────────────────────
import packing_combine_ai as A  # noqa: E402
c = A.clean({'label': 'PB2345 draft', 'packages': [{'id': 'G-04', 'dims': [1.44, 1.18, 0.79], 'kg': 330, 'items': ['300 PCS BOLT']},
                                                  {'id': 'G-21', 'dims': [0.8, 0.6, 0.5], 'kg': 60}, {'id': 'G-01'}, {'id': 'G-02'}],
             'steps': [{'guest': 'G-21', 'host': 'G-04', 'fill': '38% + 18% = 55%'}, {'guest': 'X-1', 'host': 'G-04'}]})
check('AI: the steps sent are only between packages of the list', [s['step'] for s in c['steps']] == ['G-21>G-04'], c['steps'])
txt = A._text(c)
check('… the prompt lists the packages and the steps', 'G-04 | ? | ? | ? | 1.44 x 1.18 x 0.79 | 330' in txt and 'G-21>G-04 | 38% + 18% = 55%' in txt and 'PACKING-COMBINE-REVIEW' in A.PROMPT)
ans = json.dumps({'summary': 'Do G-21 first.', 'review': [{'step': 'G-21>G-04', 'verdict': 'check', 'why': 'Confirm the lid closes.'}, {'step': 'G-02>G-01', 'verdict': 'do', 'why': 'x'}],
                  'ideas': [{'guest': 'G-02', 'host': 'G-01', 'why': 'A dryer fits beside a compressor.', 'check': 'floor'}, {'guest': 'Z-9', 'host': 'G-01', 'why': 'x'},
                            {'guest': 'G-21', 'host': 'G-04', 'why': 'repeat'}, {'guest': 'G-01', 'host': 'G-01', 'why': 'self'}]})
r = A.parse('Here you are: ' + ans, c)
check('… the answer: a verdict for a step that was sent, ideas only between packages of the list (never a step again, never itself)',
      r['review'] == [{'step': 'G-21>G-04', 'verdict': 'check', 'why': 'Confirm the lid closes.'}] and [(i['guest'], i['host']) for i in r['ideas']] == [('G-02', 'G-01')], r)
for bad in ('no json here', '{"review": [}'):
    try:
        A.parse(bad, c)
        check('… a broken answer is refused', False)
    except A.CombineError:
        check('… a broken answer is refused', True)
check('… the page also drops ideas mixing dangerous goods or packers, whatever the AI says',
      "!/dangerous|packed by/.test(mix(g,d.h))" in cb)   # 1C83: every one of several packages put into one
check('… a route that reads (view access), says when Claude is not set up', "if url=='/api/quotation-board/packing-list/combine-ai' and method=='POST':level='view'" in srv
      and "return self.respond(200,{'on':bool(packing_combine_ai.enabled())})" in srv and "'off':True" in srv)

# ── Job Analysis, Lorry Quotes ─────────────────────────────────────────────
check('Analysis: the three figures above the Over time chart are gone (asked); Per km keeps its own',
      'function timeTiles(' not in ja and 'Lowest for this job' not in ja and 'function kmTiles(M,B)' in ja)
check('Lorry Quotes: "Ask for new rates" on a quotation ending or ended and not yet renewed — WhatsApp, e-mail or copy',
      'const askable=q=>' in lq and 'function renewedBy(q)' in lq and 'data-lq-send="wa"' in lq and 'data-lq-send="mail"' in lq and 'data-lq-send="copy"' in lq
      and 'window.BMQuoteData.send(d.lqSend,ta.value' in lq)   # 1D20: the words as they were changed are sent, not the first ones
check('… "Ending in 14 days", "Ask for new rates" and "Expired" show those quotations', "UI.states(states,S.show,'data-lq-show')" in lq and "['ask','Ask for new rates'" in lq)
check('no Chinese in the lorry and analysis files', not re.search('[一-鿿]', lq + lqcss + ja))

# ── the job: approval, ticks, lock, lump sums ──────────────────────────────
qbsrc, qwsrc = read('backend/quotation_board.py'), read('web/quotation_workbench.js')
check('approving no longer asks for every fee of the chosen supplier — one priced line is enough',
      'Selected supplier has missing Rate, QTY, UOM or valid FX' not in qbsrc and 'The chosen supplier has no priced fee line' in qbsrc)
check('the "Price change vs earlier invoices & quotations" table is gone; the earlier prices are still read for the dashboard',
      'PRICE CHANGE VS EARLIER' not in qwsrc and 'function pcDrawer(' not in qwsrc and 'function ngMail(' not in qwsrc and 'function pcLoad(force)' in qwsrc
      and "if(old)old.remove();" in qwsrc)
check('fee ticks: only one\'s own — the manager M, the COO C; an admin or a user only sees both columns (ticked or not)',
      "FEE_CHECK_ROLES={'manager':('manager',),'coo':('coo',)}" in qbsrc   # 1C91: the manager's column goes with the Approve right
      and "const canTick=as=>{if(as==='manager'){try{if(api.approver)return role()!=='admin'&&!!api.approver()}catch(_){}}return role()===as};" in ja
      and "const tickCols=()=>['manager','coo'];" in ja and 'ja-tmark ${as} none' in ja)
check('an approved job: Analysis opens (to read) but cannot edit a price — the button and the setter both refuse',
      "const jaEditable=()=>!!doc&&!isFinalLocked()&&!doc.finalizedAt&&doc.managementDecision?.status!=='Manager Approved'" in qwsrc
      and 'canEdit:()=>jaEditable(),' in qwsrc and 'setBid:(rid,sid,key,value)=>{if(!jaEditable())return false;' in qwsrc and "el.id==='jaOpenBtn'||el.closest('#jaPage')" in qwsrc)
check('the printout: under a lump sum, what it covers (its own list and the fees "included in" it)',
      'function inclOf(r,sid)' in qwsrc and 'tr class="bm-print-inc"' in qwsrc and 'tr.bm-print-inc td{' in read('web/quotation_workbench.css'))

import quotation_board as QB  # noqa: E402
L_ = {'id': 'L', 'name': 'Local charges (lump sum)', 'bids': {'s1': {'rate': '1500', 'qty': '1', 'uom': 'SET', 'fx': '1', 'includes': ['THC', 'EDI']}, 's2': {'rate': '400', 'qty': '1', 'uom': 'SET'}}}
doc = {'suppliers': [{'id': 's1', 'name': 'Example Haulage'}, {'id': 's2', 'name': 'Sample Freight'}], 'meta': {},
       'sections': [{'id': 'x', 'name': 'Charges', 'rows': [L_,
                    {'id': 'S', 'name': 'Seal fee', 'bids': {'s1': {'notApplicable': True, 'includedIn': 'L'}, 's2': {'rate': '30', 'qty': '1', 'uom': 'SET'}}},
                    {'id': 'T', 'name': 'THC charges\nper box', 'bids': {'s1': {'notApplicable': True, 'includedIn': 'L'}}},
                    {'id': 'E', 'name': 'Telex release', 'bids': {'s1': {'notApplicable': True, 'includedIn': 'L'}}}]}]}
check('what a lump sum covers: its own list, then the fees marked "included in" it, each once',
      QB.covers(doc, 's1') == {'L': ['THC', 'EDI', 'Seal fee', 'Telex release']} and QB.covers(doc, 's2') == {}, QB.covers(doc, 's1'))
import workorders as WO  # noqa: E402
lines, left = WO.quote_supplier_lines(doc, 's1')
check('… the work order says it under the lump sum line', len(lines) == 1 and lines[0]['description'] == 'Local charges (lump sum)\nIncluding THC, EDI, Seal fee, Telex release'
      and [x['why'] for x in left] == ['included in Local charges (lump sum)'] * 3, (lines, left))
try:
    import io as _io
    from openpyxl import load_workbook
    import quotation_excel_export as QX
    wb = load_workbook(_io.BytesIO(QX.make_excel(dict(doc, quotationNumber='Q-1'))))
    vals = [str(c.value) for row in wb.active.iter_rows() for c in row if c.value is not None]
    check('… and the Excel file: "Example Haulage includes: …" under the fee, "Incl. in …" for the covered fees',
          any('Example Haulage includes: THC, EDI, Seal fee, Telex release' in v for v in vals) and vals.count('Incl. in Local charges (lump sum)') == 3, [v for v in vals if 'nclud' in v or 'Incl' in v][:6])
except ImportError:
    pass

# ── 09:29 / 09:48 asks: approval without every fee, no price-change table, lump sums printed with what they cover,
#    a locked job cannot be priced, M and C ticks each only by their own role ─────────────────────────────────────────
qb_src, qw = read('backend/quotation_board.py'), read('web/quotation_workbench.js')
check('approving no longer needs every fee priced by the chosen supplier — one priced line is enough',
      'Selected supplier has missing Rate, QTY, UOM or valid FX' not in qb_src and 'The chosen supplier has no priced fee line' in qb_src)
check('the "Price change vs earlier invoices & quotations" table is gone (its data still feeds the supplier dashboard)',
      'PRICE CHANGE VS EARLIER' not in qw and 'function pcDrawer(' not in qw and 'function ngMail(' not in qw and 'function pcLoad(' in qw
      and "const old=$('#qxPriceChange');if(old)old.remove();" in qw)
import quotation_board as qb  # noqa: E402
doc = {'id': 'x', 'suppliers': [{'id': 's1', 'name': 'Example Shipping'}, {'id': 's2', 'name': 'Sample Freight'}],
       'sections': [{'name': 'Local charges', 'rows': [
           {'id': 'r1', 'name': 'FOB charges', 'bids': {'s1': {'rate': '1000', 'qty': '1', 'uom': 'SET', 'fx': '1', 'includes': ['THC', 'B/L fee']},
                                                       's2': {'rate': '1100', 'qty': '1', 'uom': 'SET', 'fx': '1'}}},
           {'id': 'r2', 'name': 'THC', 'bids': {'s1': {'notApplicable': True, 'includedIn': 'r1'}, 's2': {'rate': '300', 'qty': '1', 'uom': 'CTR', 'fx': '1'}}},
           {'id': 'r3', 'name': 'Seal fee\nper container', 'bids': {'s1': {'notApplicable': True, 'includedIn': 'r1'}, 's2': {'rate': '30', 'qty': '1', 'uom': 'CTR', 'fx': '1'}}},
           {'id': 'r4', 'name': 'Haulage', 'bids': {'s1': {'rate': '900', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}}}]}]}
cv = qb.covers(doc, 's1')
check('a lump sum covers what is written on it and every fee marked "included in" it — each once',
      cv == {'r1': ['THC', 'B/L fee', 'Seal fee']} and qb.covers(doc, 's2') == {}, cv)
import workorders  # noqa: E402
lines, left = workorders.quote_supplier_lines(doc, 's1')
check('… the work order prints it under the lump sum, the covered fees as "included in"',
      lines[0]['description'] == 'FOB charges\nIncluding THC, B/L fee, Seal fee' and {x['name']: x['why'] for x in left}.get('Seal fee per container') == 'included in FOB charges', (lines, left))
try:
    import io
    import openpyxl
    import quotation_excel_export as qx
    out = qx.make_excel(doc)
    blob = out if isinstance(out, (bytes, bytearray)) else out.getvalue() if hasattr(out, 'getvalue') else out[0]
    ws = openpyxl.load_workbook(io.BytesIO(blob)).active
    cells = [str(c.value) for row in ws.iter_rows() for c in row if c.value is not None]
    check('… the Excel file too: "Example Shipping includes: THC, B/L fee, Seal fee", and "Incl. in FOB charges" in the covered fees',
          any('Example Shipping includes: THC, B/L fee, Seal fee' in c for c in cells) and cells.count('Incl. in FOB charges') == 2, [c for c in cells if 'ncl' in c])
except ImportError:
    pass
check('… and the printed comparison: an "Includes" line under the lump sum, supplier by supplier, the covered fee "Incl. in …"',
      'function inclOf(r,sid)' in qw and "html+='<tr class=\"bm-print-inc\"><td></td><td class=\"bm-print-desc\"><i>Includes</i></td>'" in qw and "Incl. in '+esc(inclName(b))" in qw)
check('a locked (approved) job: no "Edit prices" in Analysis (a "Locked" chip says why), the worksheet inputs off, the server refuses a save',
      "const jaEditable=()=>!!doc&&!isFinalLocked()&&!doc.finalizedAt&&doc.managementDecision?.status!=='Manager Approved'" in qw
      and "locked:()=>!!doc&&(isFinalLocked()||!!doc.finalizedAt||doc.managementDecision?.status==='Manager Approved')," in qw
      and "setBid:(rid,sid,key,value)=>{if(!jaEditable())return false;" in qw and 'ja-lockchip' in ja and "el.disabled=locked&&!el.closest('#historyPricePanel,#jaPage')" in qw
      and "Finalized quotation is locked. Duplicate for a new revision." in qb_src)
check('M and C ticks: both always shown to everyone; the manager ticks only M, the COO only C, nobody else (an admin neither) — the server checks it too',
      "const canTick=as=>{if(as==='manager'){try{if(api.approver)return role()!=='admin'&&!!api.approver()}catch(_){}}return role()===as};" in ja and "const tickCols=()=>['manager','coo'];" in ja and 'ja-tmark ${as} none' in ja   # 1C91: M is the approver's
      and qb.FEE_CHECK_ROLES == {'manager': ('manager',), 'coo': ('coo',)})

# ── containers: how the draft loads, now and after the steps (packing_load.js) ──
load = read('web/packing_load.js')
check('the container estimate loads with Combine, in the app and in the page opened on its own',
      "'packing_load.js','packing_combine.js'" in view and re.search(r'packing_load\.js\?v=1C(79|[89]\d)', read('web/quotation_packing_list.html'))
      and read('web/quotation_packing_list.html').index('packing_load.js') < read('web/quotation_packing_list.html').index('packing_combine.js'))
check('… 20\' GP, 40\' GP and 40\' HC with their door and payload; the choice kept on this computer; "As it is" / "After the steps"',
      all(k in load for k in ("'20GP'", "'40GP'", "'40HC'", 'doorH', 'doorW', 'kg:')) and "'bm.combine.ct'" in cb and 'data-pkl-view="now"' in cb and 'data-pkl-view' in cb)
check('English only, here too', not re.search('[一-鿿]', load))
pkc = [  # the draft of the test data (1C79 seed): 34 packages, the tube bundles too

 P('B-1',1,'PACKAGE','STEAM DRUM','STEAM DRUM',10900,6.9,2.1,2.1,B,[('STEAM DRUM 1500MM ID',1,'UNIT')],'Steam drum'),
 P('B-2 TO B-7',6,'BUNDLE','BOILER TUBES','BOILER TUBES 2" DIA',2100,8.0,0.85,0.9,B,[('BOILER TUBE 2" DIA X 7.9M',360,'PCS')],'Boiler tubes'),
 P('R-1 TO R-4',4,'CRATE','REFRACTORY','FIREBRICKS',1450,1.30,1.30,1.20,R,[('SK 34 FIREBRICKS 230X114X76',1344,'PCS')],'Refractory / insulation'),
 P('R-5',1,'CRATE','REFRACTORY','FIREBRICKS',520,1.30,1.30,1.20,R,[('SK 34 FIREBRICKS 230X114X76',120,'PCS')],'Refractory / insulation'),
 P('R-6 TO R-7',2,'CRATE','REFRACTORY','CASTABLE',1610,1.30,1.30,1.20,R,[('ECOKAST 14 CASTABLE 25KG BAG',120,'BAGS')],'Refractory / insulation'),
 P('R-8',1,'CRATE','REFRACTORY','CASTABLE',490,1.30,1.30,1.20,R,[('ECOKAST 14 CASTABLE 25KG BAG',18,'BAGS')],'Refractory / insulation'),
 P('R-9',1,'CRATE','REFRACTORY','MORTAR & CASTABLE',430,1.30,1.30,1.20,R,[('SK 34 MORTAR 25KG BAG',6,'BAGS'),('ECOKAST 14 CASTABLE 25KG BAG',10,'BAGS')],'Refractory / insulation'),
 P('I-1 TO I-4',4,'CRATE','INSULATION','ROCKWOOL SLABS',290,2.16,1.32,1.95,I,[('ROCKWOOL SLAB 100KG/M3 50MM',84,'PCS')],'Refractory / insulation'),
 P('I-5',1,'CRATE','INSULATION','ROCKWOOL SLABS',105,2.16,1.32,1.95,I,[('ROCKWOOL SLAB 100KG/M3 50MM',6,'PCS'),('CERAMIC FIBRE ROPE 25MM',4,'ROLLS')],'Refractory / insulation'),
 P('I-6',1,'CRATE','INSULATION','ROCKWOOL SLABS',110,2.16,1.32,1.95,I,[('ROCKWOOL SLAB 100KG/M3 50MM',8,'PCS')],'Refractory / insulation'),
 P('G-01',1,'CASE','AIR COMPRESSOR & DRYER','AIR COMPRESSOR',500,2.13,1.03,1.46,B,[('AIR COMPRESSOR 15HP',1,'UNIT')],'Other'),
 P('G-02',1,'CASE','AIR COMPRESSOR & DRYER','AIR DRYER',108,0.67,0.49,1.17,B,[('AIR DRYER 10HP',1,'UNIT')],'Other'),
 P('G-03',1,'CASE','FITTINGS & BOLTS','FITTINGS',880,1.44,1.18,0.79,B,[('ELBOW SCH40 LR 1"',40,'PCS'),('TEE SCH40 1"',30,'PCS'),('BOLT & NUT M12 X 50',800,'PCS'),('FLANGE SORF 2" ANSI 150',24,'PCS')],'Other'),
 P('G-04',1,'CASE','FITTINGS & BOLTS','BOLTS & NUTS',330,1.44,1.18,0.79,B,[('BOLT & NUT M16 X 60',300,'PCS'),('WASHER M16',300,'PCS')],'Other'),
 P('G-05',1,'CASE','PAINT','PAINT',378,0.90,0.88,1.33,B,[('HEAT RESISTANT PAINT 20L',12,'PAILS')],'Other'),
 P('G-06',1,'CASE','CHEMICALS','WATER TREATMENT CHEMICALS',396,1.49,0.77,1.21,B,[('BOILER WATER CHEMICAL 25KG',14,'DRUMS')],'Other'),
 P('G-07 TO G-09',3,'CASE','CEMENT & GROUT','GROUT',1466,1.33,1.25,1.57,B,[('GROUT 215 25KG BAG',150,'BAGS')],'Other'),
 P('G-10',1,'CASE','CEMENT & GROUT','GROUT',900,1.33,1.25,1.57,B,[('GROUT 215 25KG BAG',30,'BAGS')],'Other'),
 P('G-11',1,'CASE','CEMENT & GROUT','GROUT',450,1.33,1.25,0.99,B,[('GROUT 215 25KG BAG',15,'BAGS')],'Other'),
 P('G-21',1,'CASE','FITTINGS & BOLTS','GASKETS',60,0.80,0.60,0.50,B,[('SPIRAL WOUND GASKET 2"',20,'PCS'),('GASKET SHEET 1.5MM',2,'ROLLS')],'Other'),
]

node2 = r"""
global.window={};global.localStorage={getItem(){return null},setItem(){}};
require(process.argv[1]+'/web/packing_load.js');require(process.argv[1]+'/web/packing_combine.js');
const L=window.BMPackLoad,C=window.BMPackCombine,X=JSON.parse(process.argv[2]);
const r=C._test.engine(X,null),without=new Set(r.steps.flatMap(s=>s.guests));
const n=t=>L.plan(L.boxesOf(X,null),t),a=L.plan(L.boxesOf(X,null,{without}),'40HC');
const big={label:'x',packages:[...X.packages,{id:'V-1',n:1,ptype:'PACKAGE',sec:'VESSEL',desc:'VESSEL',kgEach:30000,L:14,W:4,H:4,items:[{desc:'VESSEL',qty:1,uom:'UNIT'}]}]};
const v=L.plan(L.boxesOf(big,null),'40HC');
const hz=L.boxesOf(X,null).filter(b=>/PAINT|CHEMICAL/.test(b.sec));
const st=n('40HC').containers.flatMap(c=>c.stacks).filter(s=>s.boxes.length>1);
console.log(JSON.stringify({hc:n('40HC').containers.length,gp20:n('20GP').containers.length,after:a.containers.length,steps:r.steps.length,
  over:v.oversize.map(o=>[o.b.id,o.why]),hazBase:hz.map(b=>b.base),hazStacked:st.some(s=>s.boxes.some(b=>/PAINT|CHEMICAL/.test(b.sec))),
  heavyUp:st.some(s=>s.boxes.some((b,i)=>i>0&&b.kg>s.boxes[i-1].kg+1e-6)),high:Math.max(0,...st.map(s=>s.boxes.length)),
  kgOk:n('40HC').containers.every(c=>c.kg<=n('40HC').maxKg+1e-6),
  ids:['R-1 TO R-4','G-07 TO G-09','I-1 TO I-4 (4 CRATES)','B-1','X'].map(L._test.shortId)}));
"""
try:
    out2 = subprocess.run(['node', '-e', node2, ROOT, json.dumps({'label': 'PB2345 draft', 'packages': pkc})], capture_output=True, text=True, timeout=60)
    g2 = json.loads(out2.stdout.strip().split('\n')[-1])
except Exception:  # noqa: BLE001
    g2 = None
    if os.environ.get('BM_NEED_NODE') == '1':
        raise
if g2 is not None:
    check('the synthetic draft: 4 × 40\' HC as it is, 3 after the four steps; more 20\' GP',
          g2['hc'] == 4 and g2['after'] == 3 and g2['steps'] == 4 and g2['gp20'] > 4, g2)
    check('a package too big for any container is named, with why (flat rack, open top)', len(g2['over']) == 1 and g2['over'][0][0] == 'V-1', g2['over'])
    check('paint and chemicals: never under another package, never stacked; nothing heavier on top; at most 3 high; payload kept',
          g2['hazBase'] and not any(g2['hazBase']) and not g2['hazStacked'] and not g2['heavyUp'] and g2['high'] <= 3 and g2['kgOk'], g2)
    check('short names on the drawing: "R-1…4", "G-07…09", "I-1…4"', g2['ids'][:3] == ['R-1…4', 'G-07…09', 'I-1…4'] and g2['ids'][3:] == ['B-1', 'X'], g2['ids'])

# ── a draft saved again: the plan follows its packages ─────────────────────
import packing_api as PA
check('every package gets a fingerprint (no., count, size, weight, item lines); a plan keeps the ones it was made for',
      "p['sig'] = pkg_sig(p)" in read('backend/packing_api.py') and "x['plan'], x['planNote'] = follow_plan(" in read('backend/packing_api.py')
      and 'value.ref=S.pk.map(' in board and 'plan.ref=pk.map(' in cb)
v1 = [P('G-01', 1, 'CASE', 'F', 'F', 100, 1, 1, 1, B, [('BOLT', 10, 'PCS')]), P('G-02', 1, 'CASE', 'F', 'F', 100, 1, 1, 1, B, [('BOLT A', 5, 'PCS'), ('BOLT B', 5, 'PCS')]),
      P('G-03', 1, 'CASE', 'F', 'F', 100, 1.2, 1, 1, B, [('BOLT', 8, 'PCS')]), P('G-04', 1, 'CASE', 'F', 'F', 100, 1, 1, 1, B, [('BOLT', 3, 'PCS')])]
for q in v1:
    q['sig'] = PA.pkg_sig(q)
pl = PA.clean_plan({'moves': [{'from': 1, 'item': 0, 'to': 0}, {'from': 1, 'item': 1, 'to': 0}, {'from': 3, 'item': 0, 'to': 2, 'qty': 3}], 'nest': [{'g': 3, 'h': 0}],
                    'dims': {'2': [1, 1, 1]}, 'ref': [[q['id'], q['sig']] for q in v1]})
check('… the same list again: the plan as it is, no note', PA.follow_plan(pl, v1) == (pl, None) and len(pl['ref']) == 4)
v2 = [P('G-00', 1, 'CASE', 'F', 'F', 50, 1, 1, 1, B, [('NUT', 1, 'PCS')]), v1[2], v1[0], v1[1], P('G-04', 1, 'CASE', 'F', 'F', 100, 1, 1, 1, B, [('BOLT', 4, 'PCS')])]
for q in v2:
    q['sig'] = PA.pkg_sig(q)
f2, n2 = PA.follow_plan(pl, v2)
check('… a new draft (a package added first, the order changed, G-04 changed): G-02 into G-01 follows them to their new place, the steps on G-04 are left out — never put on the wrong package',
      f2['moves'] == [{'from': 3, 'item': 0, 'to': 2, 'qty': None}, {'from': 3, 'item': 1, 'to': 2, 'qty': None}] and f2['nest'] == [] and f2['dims'] == {'1': [1.0, 1.0, 1.0]}
      and n2['kept'] == 2 and n2['dropped'] == 2 and n2['changed'] == ['G-04'] and n2['moved'] and [e[1] for e in f2['ref']] == [q['sig'] for q in v2], (f2, n2))
check('… 3D packing and Combine say so, in words; saving the plan again makes it the plan of the new draft',
      'window.BMPlanNote=planNoteHtml' in board and 'pkb-follow' in board and "window.BMPlanNote(x.planNote,'combine')" in cb
      and 'x.planNote=null' in cb and 'S.src.planNote=null' in board and 'This list changed since its packing plan was saved.' in board)
check('… a plan made before (no fingerprints) is left as it is; a bad fingerprint list is not kept',
      PA.follow_plan({'moves': [{'from': 0, 'item': 0, 'to': 1}]}, v2) == ({'moves': [{'from': 0, 'item': 0, 'to': 1}]}, None)
      and 'ref' not in PA.clean_plan({'ref': [['G-01', 'nothex']]}) and 'ref' not in PA.clean_plan({'ref': 'x'}))

# ── odd input never breaks a page or a save ───────────────────────────────
odd = [None, 'x', 1e309, float('nan'), -1, [], {}, True, '<b>x</b>']
bad = []
for v in odd:
    for k in ('moves', 'nest', 'dims', 'removed', 'ticks', 'added', 'totals'):
        try:
            json.dumps(PA.clean_plan({k: v, 'added': [{'to': 0, 'qty': v}], 'totals': {'cbmAfter': v}}), allow_nan=False)
        except Exception as e:  # noqa: BLE001
            bad.append((k, repr(v), type(e).__name__))
check('a plan with odd values (infinity, NaN, a word for a number, a list for a number) is saved cleaned — never a crash, never a NaN the page cannot read', not bad, bad)
import lorry_quotes as LQ
try:
    LQ.clean_quote({'supplier': 'Example Haulage', 'validUntil': '2027-02-08', 'lines': [{'vehicle': '10T lorry', 'rate': 1200, 'units': '1e400'}]})
    ok = False
except LQ.QuoteError as e:
    ok = 'not a number' in str(e)
check('Lorry Quotes: "how many lorries" of 1e400 is refused with a reason (not a crash); the lines of a quotation must be a list', ok
      and LQ.clean_quote({'supplier': 'Example Haulage', 'validUntil': '2027-02-08', 'lines': [{'vehicle': '10T lorry', 'rate': 1200}]})['lines'][0]['rate'] == 1200)
check('… a rate "per tonne", "TONNE", "per trip", "trips" is read as its unit (it was taken as a trip)',
      [LQ._per(v) for v in ('Tonne', 'per Tonne ', 'MT', 'per trip', 'TRIPS', 'Day', 'xx', None, {})] == ['Ton', 'Ton', 'Ton', 'Trip', 'Trip', 'Day', 'Trip', 'Trip', 'Trip'])

# ── Lorry Quotes: the chart, and a rate far out of line ─────────────────────
check('Compare: a bar for every lorry, its lowest rate and up to how much the others ask, per trip or per tonne (kept on this computer); a bar opens its suppliers',
      'function lowestBars(r,keys)' in lq and "const CHART_KEY='bm.lq.chart';" in lq and "['tonne','Per tonne']" in lq and 'data-lq-von="${esc(x.k)}"' in lq)
check('… colours follow the supplier (A–Z), not the rank; a rate quoted per ton sits with the trip rates worked out per tonne',
      'function supColors(' in lq and "if(ton&&at('Ton'))L.push(" in lq and 'ton?(t?o.rate/t:null):o.rate' in lq)
check('a rate more than 5× (or under a fifth of) the other suppliers\' rates for the same lorry is marked "check": never the lowest, never the scale',
      "o.odd=m>0&&o.rate>m*5?'high':m>0&&o.rate<m/5?'low':null" in lq
      and 'const use=g.items.filter(x=>x.use&&!x.odd)' in lq and lq.count('Far from the other rates for this lorry: a typing slip?') >= 3)   # 1D20: said in the shared list, no tag of its own
check('… Plan a trip never calls such a rate the cheapest; it is listed after the others, marked Check',
      "x.odd=m>0&&(x.rate>m*5||x.rate<m/5)" in lq and '(!!a.odd-!!b.odd)' in lq and 'const fair=use.filter(r=>!r.odd),lo=fair[0]' in lq)

qr, qrcss = read('web/quote_records.js'), read('web/quote_records.css')
check('New quote record: "Valid from – to" has a row of its own (it ran past the form), SST beside the quotation date',
      '.qr-app .qr-grid>.qr-validity{grid-column:1/-1;min-width:0}' in qrcss and qr.index('name="sstPercent"') < qr.index('class="qr-f qr-validity"')
      and re.search(r"const V='1C(79|[89]\d)',B=''", read('web/request_view.js')))   # 1C83: or later

dj = read('web/deliveries.js')
check('Deliveries: under the DL no. the project no. (every project of a shared lorry), the date in its tooltip; "No project no." when there is none',
      '<small class="c-proj" title="Project ${esc(pj.join(\', \'))}' in dj and 'No project no.' in dj and "J?J.jobs.map(j=>j.project):[x.projectNo]" in dj
      and re.search(r"const V='1C(79|[89]\d)',B=''", read('web/delivery_view.js')) and re.search(r'delivery_view\.js\?v=1C(79|[89]\d)', read('web/index.html')))   # 1C83: or later

check('Combine: "Print for the packer" — one sheet: the steps in the plan and those to confirm, item line by item line, fill and weight after, boxes to tick, the containers',
      'data-pkc-print' in cb and 'function printSheet()' in cb and '&#9744; Done' in cb and '&#9744; Not possible — why:' in cb and "'to confirm'" in cb and 'Containers (estimate,' in cb)
check('Lorry Quotes › Compare: beside a rate, how it moved since the same supplier\'s earlier quotation of the same lorry ("▲10% since Jun")',
      'function prevOf(o)' in lq and "lq-prev ${ch>0?'up':'down'}" in lq and 'small.lq-prev.up' in read('web/quote_data_ui.css'))

check('Work Orders: "Loading…" (not "0 in BoilerMech" and zeros) until the list has come',
      "W.loaded?`${W.orders.length} in BoilerMech" in read('web/workorders.js') and "${W.loaded?n(k):'·'}" in read('web/workorders.js') and "const V='1C79'" in read('web/workorder_view.js'))

print('%d checks passed' % passed)
