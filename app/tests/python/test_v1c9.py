"""V1C·9 (round 9): what must stay true.

  · SCANNED PACKING LISTS — a scan (a PDF with no text in it, or a picture) is read by OCR, every number in two ways that
    fail in different places (plain and sharpened). Two readings that agree are taken; two that differ are never settled
    by a vote: the sheet's own sums decide (L × W × H × packages = volume, weight × packages = total weight, the rows =
    the total row), or the width of the ink does (a quantity), or the value goes on a short list for a person to look at,
    with the line of the scan beside it. Nothing is guessed silently.
  · the list can be corrected by hand: any package (number, size, weight, what is inside), a quantity, a package added or
    removed — and the list is worked out again.
  · FEE NAMES — "O/F", "O.F.", "OFR", "Sea Frt", "Seafreight" are ocean freight; "T.H.C.", "Terminal Handing Charges" are
    THC; "DO fee", "D.O." the delivery order: one spelling before anything decides what a fee is, the same rules in
    Python and in the browser.

Synthetic data only — no customer or supplier document is used here.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import fee_names                     # noqa: E402
import invoice_scanner               # noqa: E402
import invoice_verification as iv    # noqa: E402
import logistics_semantics as ls     # noqa: E402
import packing_history as ph         # noqa: E402
import packing_list as pl            # noqa: E402
import packing_scan as sc            # noqa: E402

P = F = 0


def check(name, ok, detail=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '—', str(detail)[:300])


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


# ── 1. fee names: one spelling ───────────────────────────────────────────────────────────────────────────────────────
S = fee_names.standard
for raw, want in (('O.F.', 'OCEAN FREIGHT'), ('O/F', 'OCEAN FREIGHT'), ('O/FRT', 'OCEAN FREIGHT'), ('OFR', 'OCEAN FREIGHT'), ('Sea Frt', 'SEA FREIGHT'),
                  ('SEAFREIGHT', 'SEA FREIGHT'), ('Sea-Freight', 'SEA FREIGHT'), ('Oceanfreight', 'OCEAN FREIGHT'), ('FRT', 'FREIGHT'),
                  ('T.H.C.', 'THC'), ('T/H/C', 'THC'), ('Terminal Handing Charges', 'TERMINAL HANDLING CHARGES'), ('Term. Hdlg Charge', 'TERMINAL HANDLING CHARGE'),
                  ('OTHC', 'ORIGIN THC'), ('DTHC', 'DESTINATION THC'), ('B.L. Fee', 'B/L FEE'), ('HBL Fee', 'HOUSE B/L FEE'), ('Sea Waybill Fee', 'SEAWAY BILL FEE'),
                  ('DO Fee', 'D/O FEE'), ('D.O. Fee', 'D/O FEE'), ('Docu Fee', 'DOCUMENTATION FEE'), ('FWDG', 'FORWARDING'), ('Tranportation', 'TRANSPORTATION'),
                  ('Cntr Maintenance Chg', 'CONTAINER MAINTENANCE CHARGES'), ('Lo/Lo', 'LIFT ON LIFT OFF'), ('V.G.M.', 'VGM'), ('L.S.S.', 'LSS'), ('Insurence', 'INSURANCE')):
    check(f'standard spelling: {raw}', S(raw) == want, S(raw))
for same in ('B/L', 'THC 40\'HC', 'DO NOT STACK', 'Ocean Freight', 'Documentation Fee', 'DOC FEE'):
    check(f'a name already in its standard spelling is left alone: {same}', S(same) == same.upper(), S(same))

SAME = [
    ['Ocean Freight', 'O/F', 'O.F.', 'OFR', 'O/FRT', 'Ocean Frt', 'Sea Freight', 'SEAFREIGHT', 'Sea-Freight', 'Sea Frt', 'Oceanfreight', 'Basic Ocean Freight', 'BOF',
     'Basic Freight', 'Freight Charges', 'Freight', 'FRT', 'Vessel Freight', 'Shipping Freight', 'Main Freight', 'Seafreight Charges'],
    ['THC', 'T.H.C.', 'T/H/C', 'THC Charges', 'Terminal Handling Charge', 'Terminal Handling Charges', 'Terminal Handling', 'Terminal Handling Fee',
     'Terminal Handing Charges', 'Terminal Handling Charge (THC)', 'Terminal Handlng Charge', 'Term. Handling Charge', 'Terminal Hdlg Charges', 'Terminal Charges'],
    ['OTHC', 'Origin THC', 'Origin Terminal Handling Charge', 'O-THC'],
    ['DTHC', 'Destination THC', 'Destination Terminal Handling Charges'],
    ['B/L', 'BL', 'B/L Fee', 'BL Fee', 'B.L. Fee', 'Bill of Lading', 'Bill Of Lading Fee', 'Bills of Lading', 'BOL', 'OBL Fee', 'B/L Charges', 'Bill of Lading (B/L)',
     'Seaway Bill', 'Sea Waybill Fee'],
    ['D/O', 'DO Fee', 'D/O Fee', 'D.O. Fee', 'Delivery Order', 'Delivery Order Fee', 'Delivery Order Charges', 'DO Charges', 'Delivery Order (D/O)'],
    ['Documentation', 'Documentation Fee', 'Documentation Charges', 'Doc Fee', 'Docs Fee', 'Document Fee', 'Document Charges', 'Doc. Fee', 'Docu Fee'],
    ['Forwarding', 'Forwarding Charges', 'Forwarding Fee', 'FWDG', 'FWD Charges'],
    ['Customs Clearance', 'Custom Clearance', 'Customs Clearance Fee', 'Customs Clearence', 'Custom Clearance Charges', 'Customs Formalities', 'Customs Brokerage'],
    ['Haulage', 'Haulage Charges', 'Trucking', 'Trucking Charges', 'Transportation', 'Transportation Charges', 'Tranportation', 'Transporation Charges', 'Cartage',
     'Drayage', 'Road Freight'],
    ['LSS', 'Low Sulphur Surcharge', 'Low Sulfur Surcharge', 'LSS Surcharge', 'Low Sulphur', 'L.S.S.'],
    ['BAF', 'Bunker Adjustment Factor', 'Bunker Surcharge', 'Bunker', 'Bunker Charge', 'BUC', 'Bunker Recovery', 'B.A.F.'],
    ['FAF', 'Fuel Adjustment Factor', 'Fuel Surcharge', 'FSC'],
    ['EBS', 'Emergency Bunker Surcharge'],
    ['VGM', 'VGM Fee', 'V.G.M.', 'Verified Gross Mass'],
    ['CMC', 'Container Maintenance Charge', 'Container Maintenance Charges', 'Container Maintenance', 'CMC Charges', 'Cntr Maintenance Charge', 'C.M.C.'],
    ['EDI', 'EDI Fee', 'EDI Charges', 'Dagang Net', 'E.D.I.'],
    ['RR', 'Rate Restoration', 'Rate Restoration (RR)', 'Rate Restoration Surcharge'],
    ['GRI', 'General Rate Increase'], ['PSS', 'Peak Season Surcharge', 'Peak Season'], ['War Risk Surcharge', 'WRS', 'War Risk'],
    ['Congestion Surcharge', 'Port Congestion Surcharge'], ['ISPS', 'ISPS Charge', 'Security Surcharge', 'International Ship and Port Security'],
    ['CAF', 'Currency Adjustment Factor', 'Currency Adjustment'], ['Lift On / Lift Off', 'LOLO', 'Lo/Lo Charges'], ['Depot Gate Charge', 'DGC'],
    ['Waiting Charges', 'Waiting Time', 'Standby Charges', 'Stand-by'], ['Seal', 'Seal Fee', 'Seal Charges'], ['Insurance', 'Insurence', 'Insurance Charges'],
    ['Demurrage', 'Demmurage', 'Demurage Charges'],
]
DIFFERENT = [('Ocean Freight', 'Air Freight'), ('Ocean Freight', 'THC'), ('THC', 'B/L'), ('B/L', 'D/O'), ('OTHC', 'DTHC'), ('Forwarding', 'Customs Clearance'),
             ('Demurrage', 'Detention'), ('LSS', 'BAF'), ('BAF', 'EBS'), ('Ocean Freight', 'Road Freight'), ('Telex Release', 'B/L'), ('Documentation', 'B/L'),
             ('GRI', 'PSS'), ('Seal', 'VGM'), ('Freight Rate Surcharge', 'Ocean Freight'), ('Storage', 'Demurrage'), ('THC', 'THC Rate Increase'),
             ('Ocean Freight', 'Inland Freight'), ('D/O', 'Documentation'), ('CMC', 'EDI'), ('Lift On', 'Lift Off'), ('Haulage', 'Ocean Freight'), ('BAF', 'FAF'),
             ('War Risk Surcharge', 'Congestion Surcharge'), ('CAF', 'BAF')]
low = [(a, b, iv.match_score(a, b)) for g in SAME for a in g for b in g if a < b and iv.match_score(a, b) < 0.8]
check(f'invoice against quotation: every name of a fee matches every other name of it ({sum(len(g) * (len(g) - 1) // 2 for g in SAME)} pairs)', not low, low[:4])
high = [(a, b, iv.match_score(a, b)) for a, b in DIFFERENT if iv.match_score(a, b) >= 0.5]
check('…and two different fees still do not match', not high, high)
check('fee family: the short forms land in the family of the full name',
      iv._fee_family('O.F.') == 'OCEAN_FREIGHT' and iv._fee_family('Sea Frt 40HC') == 'OCEAN_FREIGHT' and iv._fee_family('T.H.C.') == 'TERMINAL_HANDLING'
      and iv._fee_family('Terminal Handing Charges') == 'TERMINAL_HANDLING' and iv._fee_family('DO Fee') == 'DELIVERY_ORDER' and iv._fee_family('B.L. Fee') == 'BILL_OF_LADING')
check('“LSS surcharge” is LSS (the word repeats what the name says); “THC surcharge” is not plain THC',
      iv.canonical_fee('LSS Surcharge') == iv.canonical_fee('LSS') and iv.match_score('THC', 'THC Surcharge') == 0)
check('the journey stage is found for the short forms too',
      invoice_scanner.suggest_code('O/F 40HC')[0] == '05A' and invoice_scanner.suggest_code('SEAFREIGHT')[0] == '05A'
      and invoice_scanner.suggest_code('Terminal Handing Charges')[0] == invoice_scanner.suggest_code('THC')[0]
      and invoice_scanner.suggest_code('T.H.C.')[0] == invoice_scanner.suggest_code('Terminal Handling Charge')[0]
      and invoice_scanner.suggest_code('B.L. FEE')[0] == invoice_scanner.suggest_code('B/L FEE')[0])
check('logistics_semantics reads the standard spelling', ls.fee_family('O.F.') == 'OCEAN_FREIGHT' and ls.fee_family('T.H.C.') == 'TERMINAL_HANDLING'
      and ls.fee_family('Sea Frt') == 'OCEAN_FREIGHT' and ls.fee_family('Seaway Bill') == 'BILL_OF_LADING')
js = read('web/fee_names.js')
m = re.search(r'const RULES=(\[.*?\]);\n', js, re.S)
check('fee_names.js carries exactly the rules of fee_names.py', bool(m) and json.loads(m.group(1)) == fee_names.RULES)
check('the quotation page loads the fee names before the aligner', re.search(r'fee_names\.js\?v=\w+"></script><script src="quote_aligner\.js', read('web/quotation_workbench.html')) is not None)
node = shutil.which('node')
if node:
    code = ("require(%r);const F=globalThis.BMFeeNames;process.stdout.write(JSON.stringify(%s.map(t=>F.standard(t))))"
            % (os.path.join(ROOT, 'web/fee_names.js'), json.dumps([x for g in SAME for x in g])))
    out = subprocess.run([node, '-e', code], capture_output=True, text=True, timeout=60)
    check('Python and the browser spell every name the same way', out.returncode == 0 and json.loads(out.stdout or '[]') == [S(x) for g in SAME for x in g], out.stderr[:200])

# ── 2. scans: the pieces ─────────────────────────────────────────────────────────────────────────────────────────────
N = sc.number
check('numbers as they stand in a cell', N('12,000', 0) == (12000.0, '12000') and N('6.75')[0] == 6.75 and N('12,23')[0] == 12.23 and N('8,500.', 0)[0] == 8500
      and N('-4,300--', 0)[0] == 4300 and N('4.300', 0)[0] == 4300 and N('l2O', 0)[0] == 120 and N('')[0] is None and N('—')[0] is None)
FX = sc.fix_pkg_cell
check('package numbers: the hyphen read as "=", a letter read as a digit, the count note',
      FX('L=1', 'L') == 'L-1' and FX('L—7', 'L') == 'L-7' and FX('L.7', 'L') == 'L-7' and FX('1-3', 'L') == 'L-3' and FX('L-55 T0', 'L') == 'L-55 TO'
      and FX('(11 CRATE5)') == '(11 CRATES)' and FX('L-14A', 'L') == 'L-14A' and FX('(1 PACKAGE)') == '(1 PACKAGE)')
check('units of measure: the nearest known unit', sc.fix_uom('PC5') == 'PCS' and sc.fix_uom('SETS') == 'SETS' and sc.fix_uom('-') == '-')


def kind(l=None, w=None, h=None, cbm=None, kg=None, kt=None):
    return sc._row_kind({'l': l, 'w': w, 'h': h, 'cbm': cbm, 'kg': kg, 'kgTotal': kt}.get)


check('a package row proves itself: both sums', kind(6.75, 2.2, 2.35, 34.9, 12000, 12000)[:3] == ('ok', 1, ('l', 'w', 'h', 'cbm', 'kg', 'kgTotal')))
check('…eleven identical crates', kind(2.0, 1.0, 1.0, 22.0, 1438, 15818)[:2] == ('ok', 11))
check('a wrong size fails the volume sum only', kind(6.75, 2.2, 2.35, 44.9, 12000, 12000)[0] == 'bad' and kind(6.75, 2.2, 2.35, 44.9, 12000, 12000)[3] == ('volume',))
check('a wrong total weight fails the weight sum only', kind(6.75, 2.2, 2.35, 34.9, 12000, 72000)[3] == ('weight',))
check('the total row and the helper lines are not package rows', kind(cbm=915.5, kg=364812)[0] == 'total' and kind(kg=5904)[0] == 'other' and kind()[0] == 'blank')
check('a package row with one size missing is not accepted', kind(6.75, None, 2.35, 34.9, 12000)[0] == 'bad')
ways = sc._ways({'l': [6.75], 'w': [2.2], 'h': [2.35, 2.85], 'cbm': [34.9], 'kg': [12000, 72000], 'kgTotal': [12000]})
check('of several readings of a row, the one that adds up', len(ways) == 1 and ways[0]['h'] == 2.35 and ways[0]['kg'] == 12000, ways)
ways = sc._ways({'l': [2.0], 'w': [1.0], 'h': [1.0], 'cbm': [2.0], 'kg': [2950, 2550], 'kgTotal': [2950, 2550]})
check('a "5" or a "9" in the weight and in the total weight alike: both readings add up, so neither is taken as proved',
      sorted(w['kg'] for w in ways) == [2550, 2950])
check('one figure a single character off, found from the volume: "2.4" was "2.47"',
      sc._solve({'l': 4.9, 'w': 1.41, 'h': 2.4, 'cbm': 17.07, 'kg': 1000, 'kgTotal': 1000}) == ('h', 2.47))
check('…but never when the weight does not prove the number of packages, or when the figure is further off',
      sc._solve({'l': 4.9, 'w': 1.41, 'h': 2.4, 'cbm': 17.07, 'kg': 1000, 'kgTotal': None}) is None
      and sc._solve({'l': 4.9, 'w': 1.41, 'h': 9.9, 'cbm': 17.07, 'kg': 1000, 'kgTotal': 1000}) is None)
check('one character off', sc._near(2.4, 2.47) and sc._near(1.25, 7.25) and not sc._near(1.25, 1.52) and not sc._near(2.4, 24.7))
M = sc.DIGIT_W
check('the width of the ink: "17" is twice as wide as "7", "1" is narrow',
      sc._width_ok(1.2, 17, M) and not sc._width_ok(1.2, 7, M) and sc._width_ok(0.45, 1, M) and sc._width_ok(2.2, 353, M) and not sc._width_ok(2.2, 35, M))
check('…and it tells two readings apart', sc._candidates(sc._by_shape(['7', '17', '7'], 1.19, M), 'qty')[0][0] == 17
      and sc._candidates(sc._by_shape(['71', '1'], 0.44, M), 'qty')[0][0] == 1 and len(sc._candidates(sc._by_shape(['15', '18'], 1.3, M), 'qty')) == 2)
check('the widths are measured on the page itself', sc._widths([((1, 'same'), 0.5)] * 5 + [((4, 'same'), 0.8)] * 7 + [((24, 'same'), 1.7)] * 5) == (0.5, 0.8, 0.1 - 0.0 if False else sc._widths([((1, 'same'), 0.5)] * 5 + [((4, 'same'), 0.8)] * 7 + [((24, 'same'), 1.7)] * 5)[2])
      and abs(sc._widths([((1, 'same'), 0.5)] * 5 + [((4, 'same'), 0.8)] * 7 + [((24, 'same'), 1.7)] * 5)[2] - 0.1) < 1e-9 and sc._widths([]) == M)

# ── 3. scans: the list as a whole (pages given as already-read cells: no OCR engine needed here) ─────────────────────
from PIL import Image                # noqa: E402

ROLES = ['pkg', 'no', 'code', 'desc', 'qty', 'uom', 'kg', 'l', 'w', 'h', 'cbm', 'pickup', 'kgTotal', 'note']


def cell(v, y):
    """one cell as read_page hands it on: a plain value, or (value, state, readings) for a number in doubt"""
    box = (0, y, 40, y + 18)
    if isinstance(v, tuple):
        return {'v': v[0], 'state': v[1], 'reads': list(v[2]), 'ink': True, 'box': box, 't': v[2][0] if v[2] else ''}
    if isinstance(v, (int, float)):
        return {'v': v, 'state': 'same', 'reads': [str(v), str(v)], 'ink': True, 'box': box, 't': str(v)}
    return {'v': None, 'state': 'empty', 't': v, 'reads': [v] if v else [], 'ink': bool(v), 'box': box}


def page(lines, hdr=True):
    rows = [[cell(ln.get(r, ''), 100 + 30 * i) for r in ROLES] for i, ln in enumerate(lines)]
    blank = Image.new('L', (400, 100 + 30 * len(lines) + 60), 255)
    return {'rows': rows, 'roles': list(ROLES), 'hdr': hdr, 'bands': [(100 + 30 * i, 118 + 30 * i) for i in range(len(lines))], 'top': 80,
            'strips': [(i * 28, i * 28 + 24) for i in range(len(ROLES))], 'grey': blank, 'read': blank}


def pkg(pid, desc, kg, l, w, h, n=1, qty=1, **more):
    d = {'pkg': pid, 'no': 1, 'desc': desc, 'qty': qty, 'uom': 'PCS', 'kg': kg, 'l': l, 'w': w, 'h': h, 'cbm': round(l * w * h * n, 2), 'pickup': 'YARD', 'kgTotal': kg * n}
    d.update(more)
    return d


def scan(pages, name='scan.pdf'):
    """read_images with the page reader replaced by ready pages; then every table settled"""
    keep = sc._tess, sc._turned, sc._info_lines
    sc._tess = lambda: (None, 'tesseract')
    sc._turned = lambda img, tess, engine, pool, carry: img
    sc._info_lines = lambda *a, **k: [['PACKING LIST'], ['END USER: TEST MILL', 'SERIAL NO.: ST 4711'], ['CAPACITY: 35 MTON']]
    try:
        found = sc.read_images(pages, name, len(pages))
    finally:
        sc._tess, sc._turned, sc._info_lines = keep
    return [sc.settle('scan' if len(found) == 1 else f'scan {i + 1}', rows) for i, rows in enumerate(found)], found


BASE = [pkg('K-1', 'STEAM DRUM', 12000, 6.75, 2.2, 2.35), {'pkg': '(1 PACKAGE)', 'no': 2, 'desc': 'MANHOLE COVER', 'qty': 2, 'uom': 'SETS'},
        pkg('K-2', 'WATER DRUM', 8000, 6.43, 1.72, 2.1), {'pkg': '(1 PACKAGE)', 'no': 2, 'desc': 'BASE PLATE', 'qty': 4, 'uom': 'PCS'},
        pkg('K-3 TO', 'BOILER TUBE BANK', 1438, 2.0, 1.0, 1.0, n=3, qty=30), {'pkg': 'K-5', 'no': 2, 'desc': 'TUBE CLAMP', 'qty': 17, 'uom': 'PCS'}, {'pkg': '(3 CRATES)'},
        pkg('K-6', 'FIRE DOOR', 1700, 1.5, 1.2, 1.0), {'pkg': '(1 CASE)', 'no': 2, 'desc': 'DOOR FRAME', 'qty': 1, 'uom': 'SET'},
        pkg('K-7', 'CONTROL PANEL', 2500, 2.2, 1.0, 2.1), {'pkg': '(1 CASE)', 'no': 2, 'desc': 'COPPER TUBE', 'qty': 8, 'uom': 'ROLLS'}]
TOTAL = {'kg': 12000 + 8000 + 3 * 1438 + 1700 + 2500, 'cbm': round(34.9 + 23.23 + 6.0 + 1.8 + 4.62, 2)}


def lines(change=None, total=True):
    out = [dict(x) for x in BASE] + ([dict(TOTAL)] if total else [])
    for i, upd in (change or {}).items():
        out[i].update(upd)
    return out


(r,), found = scan([page(lines())])
pk = r['packages']
check('a clean scan: every package with its number, count, weight and size',
      [(p['id'], p['n'], p['kgEach'], p['L'], p['W'], p['H']) for p in pk] == [('K-1', 1, 12000, 6.75, 2.2, 2.35), ('K-2', 1, 8000, 6.43, 1.72, 2.1),
                                                                               ('K-3 TO K-5', 3, 1438, 2.0, 1.0, 1.0), ('K-6', 1, 1700, 1.5, 1.2, 1.0),
                                                                               ('K-7', 1, 2500, 2.2, 1.0, 2.1)], [(p['id'], p['n'], p['kgEach']) for p in pk])
check('…what is inside, with its quantities', [[(i['desc'], i['qty']) for i in p['items']] for p in pk][2] == [('BOILER TUBE BANK', 30.0), ('TUBE CLAMP', 17.0)])
s0 = r['scan']
check('…nothing to look at, the total row confirms, the reading is called a scan',
      s0['review'] == [] and s0['totalOk'] is True and r['reading']['source'] == 'scan' and s0['proved'] >= 30 and s0['engine'] == 'tesseract' and s0['pages'] == 1, s0)

# a size read wrongly by the first reading, right by the second: the volume decides
(r,), _ = scan([page(lines({0: {'h': (2.85, 'doubt', ['2.85', '2.35'])}}))])
check('two readings of a height: the one that gives the volume stands, and nothing is left to look at',
      r['packages'][0]['H'] == 2.35 and r['scan']['review'] == [] and r['scan']['repaired'] == 1, (r['packages'][0]['H'], r['scan']['review']))
# a digit lost in every reading: found from the volume, and said
(r,), _ = scan([page(lines({2: {'h': (2.7, 'same', ['2.70', '2.70'])}}))])   # 6.43 × 1.72 × 2.10 = 23.23, the 1 read as a 7 both times
check('a figure wrong in every reading and one character off is put right from the volume', r['packages'][1]['H'] == 2.1 and not r['scan']['review'], r['scan']['review'])
# a size nothing can prove
(r,), _ = scan([page(lines({0: {'h': (2.85, 'same', ['2.85', '2.85']), 'cbm': (44.9, 'same', ['44.9'])}}))])
rv = [x for x in r['scan']['review'] if x['kind'] == 'row']
check('a row that does not add up in any reading is listed with its package, never passed over',
      len(rv) == 1 and rv[0]['kind'] == 'row' and rv[0]['id'] == 'K-1' and rv[0]['pkg'] == 0 and 'K-1' in rv[0]['text'], rv)
# the boxed TOTAL WEIGHT cell misread: the total row at the foot proves the weights
(r,), _ = scan([page(lines({0: {'kgTotal': (72000, 'same', ['72,000', '72,000'])}}))])
check('a TOTAL WEIGHT cell that alone disagrees is set aside when the total row proves the weights',
      r['packages'][0]['kgEach'] == 12000 and r['scan']['review'] == [] and r['scan']['weightsByTotal'] == 1 and not [i for i in r['issues'] if i['kind'] == 'weight'], r['scan'])
(r,), _ = scan([page(lines({0: {'kgTotal': (72000, 'same', ['72,000', '72,000'])}}, total=False))])
check('…and is listed when the sheet has no total row to settle it', [x['kind'] for x in r['scan']['review']] == ['row'] and 'TOTAL WEIGHT' in r['scan']['review'][0]['text'])
# weight and total weight misread alike (5 → 9): both readings add up; the total row is the judge
amb = {7: {'kg': (1900, 'doubt', ['1,900', '1,700']), 'kgTotal': (1900, 'doubt', ['1,900', '1,700'])}}
(r,), _ = scan([page(lines(amb))])
check('weight and total weight misread alike: the reading that makes the packages add up to the total row is taken, and said',
      r['packages'][3]['kgEach'] == 1700 and r['scan']['review'] == [] and any('K-6' in f['text'] and '1,900' in f['text'] for f in r['scan']['fixes']), r['scan'])
amb2 = {7: {'kg': (1700, 'doubt', ['1,700', '1,900']), 'kgTotal': (1700, 'doubt', ['1,700', '1,900'])}, 'total': {'kg': TOTAL['kg'] + 200}}
(r,), _ = scan([page(lines({7: amb2[7], 11: amb2['total']}))])
check('…the total row decides even against the likelier-looking figure', r['packages'][3]['kgEach'] == 1900 and r['scan']['review'] == [], r['scan'])
(r,), _ = scan([page(lines(amb, total=False))])
check('…without a total row neither is taken as proved: the row is listed, both weights named',
      len(r['scan']['review']) == 1 and '1,700' in r['scan']['review'][0]['text'] and '1,900' in r['scan']['review'][0]['text'], r['scan']['review'])
# a quantity in doubt: nothing can prove it — listed with its package and its item line
(r,), _ = scan([page(lines({5: {'qty': (7, 'doubt', ['7', '17'])}}))])
rv = r['scan']['review']
check('a quantity read in two ways is listed with its package and item line, the readings named',
      len(rv) == 1 and rv[0]['kind'] == 'qty' and rv[0]['id'] == 'K-3 TO K-5' and rv[0]['pkg'] == 2 and rv[0]['item'] == 1 and rv[0]['value'] == 7 and rv[0]['reads'] == ['7', '17']
      and r['packages'][2]['items'][1]['qty'] == 7, rv)
(r,), _ = scan([page(lines({5: {'qty': (None, 'doubt', [])}}))])
check('ink in a quantity cell that no reading could make a number of is listed, not dropped',
      len(r['scan']['review']) == 1 and 'could not be read' in r['scan']['review'][0]['text'], r['scan']['review'])
# the count note misread: range and arithmetic agree
(r,), _ = scan([page(lines({6: {'pkg': '(8 CRATES)'}}))])
check('“(8 CRATES)” under K-3 TO K-5 with the volume and weight of three: the note is put right',
      r['packages'][2]['n'] == 3 and not [i for i in r['issues'] if i['kind'] in ('count', 'volume')] and any('3 CRATES' in f['text'] for f in r['scan']['fixes']), r['scan']['fixes'])
# a package number misread between its neighbours
(r,), _ = scan([page(lines({7: {'pkg': 'K-8'}}))])
check('“K-8” between K-5 and K-7 is K-6', [p['id'] for p in r['packages']][3] == 'K-6' and any('K-6' in f['text'] for f in r['scan']['fixes']), [p['id'] for p in r['packages']])
# a package whose number could not be read at all
(r,), _ = scan([page(lines({7: {'pkg': ''}}))])
check('a package whose number could not be read is still a package, and gets its number from its neighbours (K-5 … K-7)',
      [p['id'] for p in r['packages']] == ['K-1', 'K-2', 'K-3 TO K-5', 'K-6', 'K-7'] and r['scan']['totalOk'] is True and r['scan']['review'] == []
      and any('K-6: its number could not be read' in f['text'] for f in r['scan']['fixes']), ([p['id'] for p in r['packages']], r['scan']['review']))
(r,), _ = scan([page(lines({9: {'pkg': ''}}))])
rv = r['scan']['review']
check('…and where nothing tells its number, it is counted as “?1” and listed to be numbered by hand',
      [p['id'] for p in r['packages']][-1] == '?1' and r['scan']['totalOk'] is True and len(rv) == 1 and rv[0]['pkg'] == 4 and 'could not be read' in rv[0]['text'], rv)
# two tables in one scan
two, found = scan([page(lines()), page([dict(x, pkg=x.get('pkg', '').replace('K-', 'M-')) for x in lines()])])
check('a second table after a total row is a list of its own', len(two) == 2 and [p['id'] for p in two[1]['packages']][0] == 'M-1' and two[0]['scan']['totalOk'] and two[1]['scan']['totalOk'])
one, found = scan([page(lines(total=False)), page(lines(total=True), hdr=True)])
check('a heading repeated on the next page without a total row before it is the same table', len(one) == 1)
check('pictures and scanned PDFs are told from their first bytes or their name',
      sc.is_image('a.JPG') and sc.is_image('x', b'\xff\xd8\xff\xe0') and sc.is_image('x', b'\x89PNG\r\n\x1a\n') and not sc.is_image('a.xlsx', b'PK\x03\x04'))
sheets = [{'sheet': 'scan 1', 'scan': {'pages': 2}, 'info': {}}, {'sheet': 'scan 2', 'scan': {'pages': 2}, 'info': {}}]
check('several tables of one scan become several lists', [s for _, s in pl._shipments(sheets)] == [' · table 1', ' · table 2'])
merged = pl._scan_of([dict(two[0], packages=two[0]['packages']), dict(two[1], packages=two[1]['packages'])])
check('the scan report of a list adds its tables up', merged['numbers'] == two[0]['scan']['numbers'] + two[1]['scan']['numbers'] and merged['totalOk'] is True)
sc.follow('job-1')
sc._tell('scan.pdf', 3, 9)
check('a running read says which page it is on', sc.PROGRESS.get('job-1') == {'file': 'scan.pdf', 'page': 3, 'pages': 9})
sc.follow(None)

# ── 4. a scan read for real (needs an OCR engine on this machine; skipped where there is none) ───────────────────────
try:
    tess, engine = sc._tess()
except Exception:
    tess = None
if tess is not None:
    from PIL import ImageDraw, ImageFilter, ImageFont

    def draw(goods, total=True, blur=0.0, angle=0.0):
        """a packing list as a 300 dpi page: ruled columns, a heading, packages with their item lines, a total row"""
        W, H = 2480, 3508
        im = Image.new('L', (W, H), 255)
        d = ImageDraw.Draw(im)
        # the typeface of a sheet printed from Excel (Arial / Calibri); Liberation Sans has Arial's shapes and widths
        face = next((p for p in ('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', 'C:/Windows/Fonts/arial.ttf',
                                 '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf') if os.path.exists(p)), None)
        f, fb = (ImageFont.truetype(face, 34), ImageFont.truetype(face, 36)) if face else (ImageFont.load_default(34), ImageFont.load_default(36))
        xs = [100, 330, 390, 560, 1200, 1290, 1390, 1530, 1640, 1750, 1860, 1990, 2190, 2380]
        heads = ['NO. OF\nPACKAGES', 'NO', 'ITEMS\nCODE', 'DESCRIPTION', 'QTY', 'UOM', 'WEIGHT\n(KGS)', 'L', 'W', 'H', 'TOTAL\nVOLUME', 'PICK-UP\nPOINT', 'TOTAL\nWEIGHT']
        d.text((W // 2 - 300, 110), 'TEST BOILER WORKS SDN BHD', font=fb, fill=0)
        d.text((W // 2 - 150, 170), 'PACKING LIST', font=fb, fill=0)
        d.text((110, 250), 'END USER: TEST MILL', font=f, fill=0)
        d.text((900, 250), 'SERIAL NO.: ST 4711', font=f, fill=0)
        d.text((1700, 250), 'CAPACITY: 35 MTON', font=f, fill=0)
        top, y = 320, 440
        for i, h in enumerate(heads):
            d.multiline_text((xs[i] + 8, top + 14), h, font=f, fill=0, spacing=2)
        d.line((xs[0], y - 6, xs[-1], y - 6), fill=0, width=3)

        def put(i, text, yy, right=False):
            text = str(text)
            if right:
                d.text((xs[i + 1] - 14 - d.textlength(text, font=f), yy), text, font=f, fill=0)
            else:
                d.text((xs[i] + 10, yy), text, font=f, fill=0)
        n_rows = 0
        for g in goods:
            for j, ln in enumerate(g):
                for i, key in enumerate(('pkg', 'no', 'code', 'desc', 'qty', 'uom', 'kg', 'l', 'w', 'h', 'cbm', 'pickup', 'kgTotal')):
                    v = ln.get(key, '')
                    if v == '':
                        continue
                    if key in ('kg', 'kgTotal'):
                        v = f'{v:,}'
                    elif key in ('l', 'w', 'h', 'cbm'):
                        v = f'{v:.2f}'
                    put(i, v, y, right=key in ('qty', 'kg', 'l', 'w', 'h', 'cbm', 'kgTotal'))
                y += 46
                n_rows += 1
            y += 10
        if total:
            kg = sum(ln.get('kgTotal', 0) or 0 for g in goods for ln in g)
            cbm = sum(ln.get('cbm', 0) or 0 for g in goods for ln in g)
            d.line((xs[0], y, xs[-1], y), fill=0, width=3)
            y += 12
            put(6, f'{kg:,}', y, True)
            put(10, f'{cbm:.2f}', y, True)
            y += 50
        bottom = y + 10
        for x in xs:
            d.line((x, top, x, bottom), fill=0, width=3)
        d.line((xs[0], top, xs[-1], top), fill=0, width=3)
        d.line((xs[0], bottom, xs[-1], bottom), fill=0, width=3)
        if angle:
            im = im.rotate(angle, resample=Image.BICUBIC, fillcolor=255)
        if blur:
            im = im.filter(ImageFilter.GaussianBlur(blur))
        return im

    def goods(prefix='K'):
        spec = [('STEAM DRUM C/W FITTINGS', 12000, 6.75, 2.20, 2.35, 1, [('MANHOLE COVER', 2, 'SETS'), ('FEEDWATER PIPE', 17, 'PCS'), ('BAFFLE PLATE', 21, 'PCS')]),
                ('WATER DRUM', 8000, 6.43, 1.72, 2.10, 1, [('BASE PLATE', 4, 'PCS'), ('CLAMPING DOG', 14, 'PCS')]),
                ('BOILER TUBE BANK', 1438, 2.00, 1.00, 1.15, 3, [('TUBE CLAMP', 117, 'PCS'), ('U-BOLT', 71, 'PCS')]),
                ('FIRE DOOR C/W FRAME', 1700, 1.55, 1.25, 1.17, 1, [('DOOR FRAME', 1, 'SET'), ('HINGE PIN', 5, 'PCS')]),
                ('CONTROL PANEL', 2550, 2.47, 1.05, 2.15, 1, [('COPPER TUBE', 8, 'ROLLS'), ('CABLE GLAND', 75, 'PCS')]),
                ('ID FAN', 7100, 4.60, 3.50, 3.90, 1, [('MOTOR 175HP', 1, 'UNIT')])]
        out, n = [], 1
        for desc, kg, l, w, h, k, items in spec:
            head = {'pkg': f'{prefix}-{n}' + (' TO' if k > 1 else ''), 'no': 1, 'desc': desc, 'qty': 1, 'uom': 'UNIT', 'kg': kg, 'l': l, 'w': w, 'h': h,
                    'cbm': round(l * w * h * k, 2), 'pickup': 'YARD', 'kgTotal': kg * k}
            rows = [head] + [{'no': j + 2, 'desc': a, 'qty': q, 'uom': u} for j, (a, q, u) in enumerate(items)]
            if k > 1:
                rows[1]['pkg'] = f'{prefix}-{n + k - 1}'
                rows[2 if len(rows) > 2 else 1]['pkg'] = rows[2 if len(rows) > 2 else 1].get('pkg') or f'({k} CRATES)'
                if len(rows) > 2:
                    rows[2]['pkg'] = f'({k} CRATES)'
            else:
                rows[1]['pkg'] = '(1 CASE)'
            out.append(rows)
            n += k
        return out

    def as_pdf(images):
        buf = io.BytesIO()
        images[0].save(buf, 'PDF', resolution=300, save_all=True, append_images=images[1:])
        return buf.getvalue()

    G = goods()
    want = [(g[0]['pkg'].replace(' TO', ''), g[0]['kg'], g[0]['l'], g[0]['w'], g[0]['h']) for g in G]
    want_q = [[ln['qty'] for ln in g] for g in G]
    for label, kw in (('a clean scan', {}), ('a blurred, slightly turned photocopy', {'blur': 1.6, 'angle': 0.7})):
        try:
            res = pl.read_file(as_pdf([draw(G, **kw)]), 'synthetic scan.pdf')
        except Exception as exc:                          # the reader must not fall over on a page it can draw itself
            check(f'{label} is read', False, repr(exc))
            continue
        sh = res['sheets'][0]
        got = [(p['id'].split(' TO')[0], p['kgEach'], p['L'], p['W'], p['H']) for p in sh['packages']]
        got_q = [[i['qty'] for i in p['items']] for p in sh['packages']]
        open_ = [x for x in sh['scan']['review']]
        check(f'{label}: every package — number, weight, length, width, height', got == want, (got, want))
        check(f'{label}: three identical crates counted as three', [p['n'] for p in sh['packages']] == [1, 1, 3, 1, 1, 1], [p['n'] for p in sh['packages']])
        wrong_q = [(a, b) for a, b in zip(sum(want_q, []), sum(got_q, [])) if a != b]
        flagged = {(x['pkg'], x['item']) for x in open_ if x['kind'] == 'qty'}
        silent = [(pi, ii) for pi, (wq, gq) in enumerate(zip(want_q, got_q)) for ii, (a, b) in enumerate(zip(wq, gq)) if a != b and (pi, ii) not in flagged]
        check(f'{label}: no quantity is wrong without being on the list of things to look at', not silent and len(sum(got_q, [])) == len(sum(want_q, [])), (silent, wrong_q))
        check(f'{label}: the packages add up to the total row, and the heading above the table is read',
              sh['scan']['totalOk'] is True and sh['info'].get('serial', '').replace(' ', '') == 'ST4711', (sh['scan']['totalOk'], sh['info']))
        if not kw:
            check('a clean scan needs no one to look at anything', not open_ and not wrong_q, open_)
    png = io.BytesIO()
    draw(G).save(png, 'PNG')
    res = pl.read_file(png.getvalue(), 'page.png')
    check('a picture (PNG) is read like a scanned PDF', len(res['sheets'][0]['packages']) == 6 and res['sheets'][0].get('scan'))
    out = pl.analyze([('synthetic scan.pdf', as_pdf([draw(G)]))])
    x = out['lists'][0]
    check('the list of a scan carries how it was read', x.get('scan') and x['scan']['pages'] == 1 and x['info']['scan']['open'] == len(x['scan']['review'])
          and x['label'] == 'ST 4711' and x['reading'][0]['source'] == 'scan', (x['label'], x['info']))
    try:
        pl.read_file(as_pdf([Image.new('L', (1240, 1754), 255)]), 'blank.pdf')
        check('a scan without a table says so', False)
    except ValueError as exc:
        check('a scan without a table says so', 'No packing-list table' in str(exc), str(exc))
else:
    print('  (no OCR engine here — the end-to-end scan checks are skipped)')

# ── 5. a list corrected by hand ──────────────────────────────────────────────────────────────────────────────────────
def mk(pid, desc, kg, l, w, h, n=1, items=None):
    return {'id': pid, 'n': n, 'desc': desc, 'cat': pl.category(desc), 'key': pl.item_key(desc), 'kgEach': kg, 'L': l, 'W': w, 'H': h, 'pickup': 'YARD', 'sec': 'BOILER',
            'items': items or [{'no': 1, 'code': 'A1', 'desc': desc, 'more': 'note', 'qty': 1, 'uom': 'UNIT'}]}


rec = ph.clean_list({'label': 'ST 4711', 'file': 'scan.pdf', 'info': {'serial': 'ST 4711', 'scan': {'pages': 3, 'engine': 'tesseract', 'open': 2}},
                     'packages': [mk('K-1', 'STEAM DRUM', 12000, 6.75, 2.2, 2.35, items=[{'no': 1, 'code': 'A1', 'desc': 'STEAM DRUM', 'qty': 1, 'uom': 'UNIT'},
                                                                                           {'no': 2, 'code': 'B7', 'desc': 'TUBE CLAMP', 'more': 'galv.', 'qty': 7, 'uom': 'PCS'}]),
                                  mk('K-2', 'WATER DRUM', 8000, 6.43, 1.72, 2.1), mk('K-3', 'FIRE DOOR', 1700, 1.5, 1.2, 1.0)]})
check('a list read from a scan remembers it', rec['info']['scan'] == {'pages': 3, 'engine': 'tesseract', 'open': 2})
out = ph.correct(rec, [{'op': 'qty', 'at': 0, 'id': 'K-1', 'item': 1, 'qty': 17}])
check('a quantity corrected', out['packages'][0]['items'][1]['qty'] == 17 and out['packages'][0].get('edited') is True and 'edited' not in out['packages'][1]
      and out['packages'][0]['items'][1]['code'] == 'B7')
out = ph.correct(rec, [{'op': 'set', 'at': 1, 'id': 'K-2', 'fields': {'id': 'K-2', 'desc': 'WATER DRUM', 'n': 1, 'kgEach': 8500, 'L': 6.43, 'W': 1.72, 'H': 2.4, 'pickup': 'yard 2'}}])
p2 = out['packages'][1]
check('a package corrected: weight, height, volume and the totals follow',
      (p2['kgEach'], p2['H'], p2['pickup'], p2['edited']) == (8500, 2.4, 'YARD 2', True) and abs(p2['cbm'] - 6.43 * 1.72 * 2.4) < 1e-3
      and abs(out['totals']['kg'] - (12000 + 8500 + 1700)) < 1e-6 and abs(out['totals']['cbm'] - sum(p['cbm'] for p in out['packages'])) < 1e-3)
out = ph.correct(rec, [{'op': 'set', 'at': 0, 'id': 'K-1', 'fields': {}, 'items': [{'desc': 'TUBE CLAMP', 'qty': '9', 'uom': 'pcs', 'from': 1}, {'desc': 'NEW LINE', 'qty': '', 'uom': ''}]}])
its = out['packages'][0]['items']
check('item lines changed: a removed line is gone, a kept line keeps its code and note, a new line is added',
      [(i['desc'], i['qty'], i['uom'], i['code'], i['more']) for i in its] == [('TUBE CLAMP', 9.0, 'PCS', 'B7', 'galv.'), ('NEW LINE', None, '', '', '')], its)
out = ph.correct(rec, [{'op': 'add', 'after': 2, 'fields': {'id': 'K-4', 'desc': 'CHIMNEY SECTION', 'n': 2, 'kgEach': 900, 'L': 3, 'W': 1.5, 'H': 1.5}}])
p4 = out['packages'][3]
check('a missing package added: categorised, counted, marked', (p4['id'], p4['n'], p4['cat'], p4['edited']) == ('K-4', 2, pl.category('CHIMNEY SECTION'), True)
      and out['totals']['packages'] == 5 and p4['items'][0]['desc'] == 'CHIMNEY SECTION' and p4['sec'] == 'BOILER')
out = ph.correct(rec, [{'op': 'remove', 'at': 2, 'id': 'K-3'}])
check('a package removed', [p['id'] for p in out['packages']] == ['K-1', 'K-2'] and out['totals']['packages'] == 2)
out = ph.correct(rec, [{'op': 'remove', 'at': 2, 'id': 'K-3'}, {'op': 'set', 'at': 1, 'id': 'K-2', 'fields': {'id': 'K-2B'}}])
check('several changes at once, in order', [p['id'] for p in out['packages']] == ['K-1', 'K-2B'])
for name, edits in (('nothing to change', []), ('a package that is not there', [{'op': 'qty', 'at': 9, 'item': 0, 'qty': 1}]),
                    ('the list changed meanwhile', [{'op': 'remove', 'at': 0, 'id': 'K-9'}]), ('a size in millimetres', [{'op': 'set', 'at': 0, 'fields': {'L': 6750}}]),
                    ('half a package', [{'op': 'set', 'at': 0, 'fields': {'n': 1.5}}]), ('a quantity that is no number', [{'op': 'qty', 'at': 0, 'item': 0, 'qty': 'many'}]),
                    ('an item line that is not there', [{'op': 'qty', 'at': 0, 'item': 5, 'qty': 1}]), ('a number used twice', [{'op': 'add', 'after': 0, 'fields': {'id': 'k-2', 'desc': 'X', 'n': 1, 'kgEach': 1, 'L': 1, 'W': 1, 'H': 1}}]),
                    ('an unknown change', [{'op': 'rename', 'at': 0}]), ('no number', [{'op': 'set', 'at': 0, 'fields': {'id': ''}}])):
    try:
        ph.correct(rec, edits)
        check(f'refused: {name}', False)
    except ph.HistoryError:
        check(f'refused: {name}', True)
one = ph.clean_list({'label': 'ONE', 'packages': [mk('K-1', 'STEAM DRUM', 12000, 6.75, 2.2, 2.35)]})
try:
    ph.correct(one, [{'op': 'remove', 'at': 0, 'id': 'K-1'}])
    check('the last package cannot be removed', False)
except ph.HistoryError:
    check('the last package cannot be removed', True)

# ── 6. shipped state ─────────────────────────────────────────────────────────────────────────────────────────────────
srv, page_js, css = read('server.py'), read('web/packing_page.js'), read('web/packing_page.css')
check('the server takes corrections and says where a running scan is', "'/api/quotation-board/packing-list/correct'" in srv and "'/api/quotation-board/packing-list/progress'" in srv
      and 'packing_history.correct(' in srv and 'packing_scan.follow(job)' in srv)
check('the page takes scans', page_js.count('accept=".xls,.xlsx,.xlsm,.pdf,.png,.jpg,.jpeg,.tif,.tiff,.bmp,.webp"') == 3 and "api('/progress?job='" in page_js)
check('the page shows the scan check and corrects packages', all(k in page_js for k in ('function scanHtml', 'function pkgEditor', 'async function correct', 'data-pkgedit',
                                                                                       'data-pkgadd', 'data-scanqty', "op:'qty'", "op:'set'", "op:'add'", "op:'remove'")))
check('…and is styled for it, also on a phone', all(k in css for k in ('.pk-scanrow', '.pk-pkgform', '.pk-itrow', '.pk-scanhead')) and '@media (max-width:760px)' in css.split('.pk-scan{')[1])
check('scans do not need numpy or OpenCV', not re.search(r'^\s*import (numpy|cv2)|^\s*from (numpy|cv2)', read('backend/packing_scan.py'), re.M))
b3, cine, intro, jf = read('web/bm3d.js'), read('web/bm3d_cine.js'), read('web/bm_intro.js'), read('web/journey_flow3d.js')
check('3D: a cinematic final pass (FXAA, tilt-shift, lens fringe and ghosts, letterbox) drawn from a 24-bit-depth scene target',
      'SH.cine=' in b3 and 'vec3 fxaa(' in b3 and 'uLetter' in b3 and 'gl.DEPTH_STENCIL_ATTACHMENT' in b3 and 'this._cineOff=true' in b3 and '!this.opt.alpha' in b3)
check('3D: the film is framed 2.39 : 1 with a hand-held camera; the journey is photographed through a tilt-shift lens',
      'letter:.068' in intro and "a camera operator's hand" in cine and 'cine:{ca:' in cine and 'eng.theme.cine={tilt:' in jf)
check('3D files load fresh', all(re.search(re.escape(t) + r'\?v=1C(9|[1-9]\d)\b', read('web/index.html')) for t in ('bm3d.js', 'bm3d_cine.js', 'bm_intro.js', 'bm_intro.css', 'journey_flow3d.js'))
      and re.search(r'bm3d\.js\?v=1C(9|[1-9]\d)\b', read('web/login.html')))
readme = read('../docs/CHANGELOG_zh.txt')
check('README explains round 9', '1C9' in readme and '第 9 版' in readme and '扫描' in readme)
sp, view, idx, qh = read('web/quotation_packing_list.html'), read('web/packing_view.js'), read('web/index.html'), read('web/quotation_workbench.html')
tok = set(re.findall(r'packing_(?:page|fit|3d|board)\.(?:js|css)\?v=([0-9A-Za-z]+)', sp))
check('cache tokens are fresh', len(tok) == 1 and re.fullmatch(r'1C(9|1\d|2\d)', next(iter(tok))) and re.search(r"const V='1C(9|1\d|2\d)'", view) and re.search(r'quotation_workbench\.html\?v=1C(9|[1-9]\d)\b', idx) and re.search(r'bm_v1c_design\.css\?v=1C(9|[1-9]\d)\b', idx) is not None
      and re.search(r'fee_names\.js\?v=1C(9|1\d)', qh) and re.search(r'quote_aligner\.js\?v=1C(9|1\d|2\d)', qh), (tok, re.findall(r"const V='[^']+'", view)))

print(f'V1C9 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
