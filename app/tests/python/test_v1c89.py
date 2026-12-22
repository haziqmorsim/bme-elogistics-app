# 1C89 — a search in parts (each comma one more thing to look for) in every list; Map supplier quote reading Quote records
# and Lorry Quotes; a haulier's lorry kept beside the forwarders' comparison ("Lorry transport"), saved, totalled and
# exported; the load plan's least number of lorries, loading order and the AI's changes made the most of; the opening
# film's digital twin and the blueprint in the page headers. Synthetic data only; no network.
import os, re, sys, io

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
sys.path.insert(0, ROOT)
passed = failed = 0


def check(name, cond, info=''):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


# ── a lorry beside the comparison: the server takes it, with where its rate came from ─────────────────────────────────
import quotation_board as QB
base = {'version': 59, 'meta': {'project': 'PB1234', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE ISLE PORT'},
        'suppliers': [{'id': 's1', 'name': 'Sample Forwarding'}, {'id': 's2', 'name': 'Example Consolidators'}],
        'sections': [{'name': 'LCL freight', 'rows': [{'fee': 'Ocean freight', 'bids': {'s1': {'rate': '48'}, 's2': {'rate': '52'}}}]}]}
leg = [{'kind': 'Lorry transport', 'name': 'Transportation — 3T lorry', 'supplier': 'Example Haulage Two', 'rate': '520', 'qty': '2', 'uom': 'TRIP',
        'src': 'lq', 'srcId': 'LQ-1', 'srcRef': 'EH2-55', 'note': 'From Lorry Quotes'},
       {'kind': 'Lorry transport', 'name': 'Transportation — 3T lorry', 'supplier': 'Sample Trucking', 'rate': '495', 'qty': '2', 'uom': 'TRIP', 'src': 'lq', 'srcId': 'LQ-2'},
       {'kind': 'Fumigation', 'name': 'Fumigation', 'supplier': 'Example Pest Control', 'rate': '150', 'qty': '1', 'uom': 'LOT'}]
validate = getattr(QB, 'validate', None)
src_qb = read('backend/quotation_board.py')
check('the services check names the lorry transport', 'Up to 20 lines beside the comparison (lorry transport, fumigation, insurance)' in src_qb
      and "raise ValueError('Invalid line beside the comparison')" in src_qb)
if validate:
    try:
        out = validate(dict(base, services=leg))
        ok = True
    except Exception as e:
        out, ok = None, str(e)
    check('a lorry beside the comparison is saved with its source (Lorry Quotes, the quote, its reference)', ok is True, ok)
    try:
        validate(dict(base, services=[dict(leg[0], src={'nested': 1})]))
        check('a nested value in a line beside the comparison is refused', False)
    except ValueError as e:
        check('a nested value in a line beside the comparison is refused', 'beside the comparison' in str(e), e)
    try:
        validate(dict(base, services=[dict(leg[0], name='x' * 201)]))
        check('a line beside the comparison too long is refused', False)
    except ValueError as e:
        check('a line beside the comparison too long is refused', 'too long' in str(e), e)

# ── the Excel export names what is beside the comparison ─────────────────────────────────────────────────────────────
import quotation_excel_export as QX
src_x = read('backend/quotation_excel_export.py')
check('the export says LORRY TRANSPORT, FUMIGATION & INSURANCE or each alone', "'LORRY TRANSPORT, FUMIGATION & INSURANCE' if lorry and fi else 'LORRY TRANSPORT' if lorry else 'FUMIGATION & INSURANCE'" in src_x)
try:
    import openpyxl
    doc = dict(base, services=leg[:2])
    data = QX.make_excel(doc)
    raw = data if isinstance(data, (bytes, bytearray)) else (data.getvalue() if hasattr(data, 'getvalue') else None)
    if raw is None and isinstance(data, tuple):
        raw = next((x for x in data if isinstance(x, (bytes, bytearray))), None)
    if raw:
        wb = openpyxl.load_workbook(io.BytesIO(raw))
        cells = [str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value is not None]
        check('… with only hauliers beside it: LORRY TRANSPORT', any('GRAND TOTAL INCL. LORRY TRANSPORT (MYR)' == v for v in cells) and not any('FUMIGATION' in v for v in cells), [v for v in cells if 'TOTAL' in v][:6])
        check('… the lower of the two hauliers is counted, the other shown "(not counted)"', any('Example Haulage Two (not counted)' == v for v in cells) and 'Sample Trucking' in cells, [v for v in cells if 'Example' in v or 'Sample' in v][:8])
except ImportError:
    pass

# ── the load plan: the AI is told the planner completes a lorry it means to empty ──────────────────────────────────
import packing_load_ai as LA
check('the AI is told the planner keeps the moves that hold and empties the lorry itself', 'the planner keeps the moves that hold' in LA.PROMPT and 'propose only what makes it cheaper' in LA.PROMPT)
lp = read('web/packing_loadplan.js')
check('the deeper search runs with the AI check, and on its own when the AI does not answer', '{ms:7500,deep:true}' in lp and 'the planner searched three times as long on its own instead' in lp)
check('the AI\'s changes that hold are kept (salvage) and the lorry it meant to empty is emptied', 'P.salvage(m.B.bx,m.F,base,ch)' in lp and 'emptied by the planner onto the others' in lp)
check('the load order on screen and on the printed sheet', 'Load in this order' in lp and '<th class="st">Step</th>' in lp and 'Stands on' in lp)
pl = read('web/packing_lorry.js')
check('the least number of lorries also by the deck length the wide packages need', 'byLength' in pl and 'const leastOf=' in pl and 'function loadOrder(l)' in pl and 'function salvage(' in pl)

# ── search in parts ────────────────────────────────────────────────────────────────────────────────────────────────
ss = read('web/bm_smart_search.js')
check('the search parts on commas and keeps a thousands comma in its number', 'function segments(' in ss and r"(\d),(?=\d{3}(?!\d))" in ss)
check('sizes: 10 tonner = 10T, 40\' HC = 40HC, 110T is not 10T', 'tonn?ers?' in ss and "hc|hq|high\\s*cube" in ss and 'SIZE_RX' in ss)

# ── the opening film and the page headers ─────────────────────────────────────────────────────────────────────────────
e3, dio, intro = read('web/bm3d.js'), read('web/bm3d_opening.js'), read('web/bm_intro.js')   # 1C90: the opening film is bm3d_opening.js
check('the engine: a scan, the blueprint ahead of it, a ring of light', 'uniform vec4 uScan,uScanP' in e3 and 'float holo(' in e3 and 'uPingP' in e3)
check('the scan is off in every other 3D view (only the film sets it)', e3.count('this.scan') >= 3 and 'eng.scan=' in dio and 'eng.scan' not in read('web/journey_flow3d.js'))
check('the film (1C90): a scan line sweeps the scene into its blueprint, then all of it is blueprint; still moments with reduced motion', 'eng.scan=sc<=0||solid?null:' in dio and 'r:sc>=1?-1:' in dio and 'if(reduce){s.T=s.Tt=CH[0].key}' in intro)
cob = read('web/bm_cobalt.css')
check('the page headers carry the blueprint grid (both themes)', '--c-twin:rgba(29,79,184,.085)' in cob and '--c-twin:rgba(122,162,255,.1)' in cob and '.qr-hero2' in cob)
check('the packing header lost its orange edge', '#packingView .pk-app>.pk-top2{border-color:var(--c-line)!important}' in cob)
for f in ('web/bm3d_opening.js', 'web/bm_intro.js', 'web/packing_loadplan.js', 'web/packing_lorry.js', 'web/job_lorry_pick.js', 'backend/quotation_board.py', 'backend/packing_load_ai.py'):
    check(f + ': English only', not re.search(r'[\u3400-\u9fff]', read(f)))
print('test_v1c89.py: %d checks passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
