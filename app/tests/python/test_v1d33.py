"""1D33 · Air tariffs (a price for each weight), the money said in a fee's name, fees paid only when they happen; the headings between the
fees of an invoice; codes for the new kinds of fee. Browser and server take the same price for a weight. Synthetic data only."""
import json
import os
import random
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
import ai_quote_read as A         # noqa: E402
import fee_map as FM              # noqa: E402
import invoice_layout as IL       # noqa: E402
import invoice_qty_price as IQ    # noqa: E402
import invoice_scanner as S       # noqa: E402
import invoice_verification as V  # noqa: E402
import quote_changes as QC        # noqa: E402
import quote_text_read as T       # noqa: E402
import service_classifier as SC   # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:900])


def table(*rows, y=120):
    """rows of (text, x0, x1): one line each"""
    lines = [{'y': yy, 'cells': [{'t': t, 'x0': a, 'x1': b} for t, a, b in cells]} for yy, cells in
             [(50, [('SAMPLE GLOBAL LINES SDN BHD', 50, 250), ('Ref: SGL-0033', 490, 548)]), (62, [('Date: 10/12/2026', 490, 548)]), *[(y + 14 * i, c) for i, c in enumerate(rows)]]]
    return A.reconcile(A.record_from(T.reading({'body': '', 'pages': [{'page': 1, 'ocr': False, 'lines': lines}]})))


L = lambda r: [(l.get('type'), l.get('rate'), l.get('uom'), l.get('currency'), l.get('min'), bool(l.get('alt')), l.get('cond') or '') for l in r['lines']]   # noqa: E731
cells = lambda first, vals: [(first, 40, 140)] + [(v, 180 + 55 * i, 215 + 55 * i) for i, v in enumerate(vals)]   # noqa: E731

# ---- an air tariff: every step of the weight, with the least that is charged
PRICES = ['350.00', '18.50', '16.20', '14.80', '13.90']
for head, first in ((['Min', '-45', '+45', '+100', '+300'], 'Air Freight'), (['M', 'N', '45', '100', '300'], 'Air Freight'), (['MIN', '<45KG', '>45KG', '>100KG', '>300KG'], 'Air Freight')):
    r = table(cells('Description', head), cells(first, PRICES), [('AWB Fee', 40, 90), ('60.00', 180, 215)])
    got = [x for x in L(r) if 'reight' in x[0]]
    check('an air tariff headed ' + ' | '.join(head), [x[0].split('— ')[1] for x in got] == ['-45kg', '+45kg', '+100kg', '+300kg'] and [x[1] for x in got] == [18.5, 16.2, 14.8, 13.9]
          and all(x[2] == 'KG' and x[4] == 350.0 for x in got) and [x[5] for x in got] == [False, True, True, True], L(r))
r = table(cells('Destination', ['M', 'N', '45', '100', '300']), cells('Hamburg', PRICES))
check('a tariff that names the place only', L(r) and L(r)[0][0] == 'Air freight to Hamburg — -45kg', L(r))

# ---- the money in the name; the unit; "all rates in RM" is said of every fee
r = table([('Charges', 40, 90), ('Rate', 300, 340), ('Unit', 380, 420)], [('Ocean freight (USD)', 40, 130), ('650.00', 300, 340), ('per container', 380, 440)],
          [('THC', 40, 60), ('685.00', 300, 340), ('per container', 380, 440)], [('All rates in RM per container unless stated', 40, 250)])
check('"Ocean freight (USD)" is in USD, the next fee in RM', [(x[0], x[1], x[3]) for x in L(r)] == [('Ocean freight', 650.0, 'USD'), ('THC', 685.0, 'MYR')], L(r))
r = table([('Charges', 40, 90), ('Unit', 280, 310), ('Rate (RM)', 380, 430)], [('Ocean freight', 40, 110), ('per container', 280, 340), ('2,900.00', 390, 430)], [('Demurrage day 6 - 10', 40, 140), ('per day', 280, 320), ('120.00', 390, 430)])
check('demurrage is paid only when it happens', [x[6] for x in L(r)] == ['', 'if'], L(r))

# ---- the same price for a weight in the browser and on the server
R, C = random.Random(33), []
for i in range(240):
    b = [['-45kg', '+45kg', '+100kg', '+300kg', '+500kg'], ['1-45 kg', '46 - 100 kg', 'above 100 kg'], ['up to 100 kg', '100-299 kg', '300 kg & above'], ['below 1 CBM', '1-5 CBM', '> 5 CBM'], ['1 ton', '3 tons', '5 tons']][i % 5]
    u, k = 'CBM' if 'CBM' in b[0] else 'TON' if 'ton' in b[0] else 'KG', R.randrange(len(b))
    C.append([{'mode': 'Air', 'lines': [{'type': 'Air Freight — ' + x, 'rate': round(R.uniform(2, 40), 2), 'uom': u, 'min': R.choice([None, 350]), 'alt': j != k} for j, x in enumerate(b)] + [{'type': 'AWB', 'rate': 60, 'uom': 'BL'}]},
              {'kg': R.choice([None, 20, 45, 46, 99, 100, 299, 412.5, 3000, 9000]), 'cbm': R.choice([None, .5, 1, 3, 5, 6])}])
js = json.loads(subprocess.run(['node', '-e', "const C=require(process.argv[1]);const L=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(L.map(([r,c])=>C.estimate(r,c).total)))",
                                os.path.join(ROOT, 'web', 'quote_record_calc.js')], input=json.dumps(C), capture_output=True, text=True, timeout=60).stdout)
bad = [(c[1], a, QC.estimate(c[0], c[1], own=False)['total']) for c, a in zip(C, js) if abs(a - QC.estimate(c[0], c[1], own=False)['total']) > .011]
check('240 cargoes: one price', len(js) == 240 and not bad, bad[:3])

# ---- the invoice
check('a heading between the fees is no part of a fee', all(IL._SECTION.match(x) for x in ('A. ORIGIN CHARGES', 'B) OCEAN FREIGHT', 'C. DESTINATION CHARGES', 'II. LOCAL CHARGES')) and not IL._SECTION.match('A. Seal fee for 2 boxes'))
check('an air waybill is counted as a B/L is', V.compatible_uom('AWB', 'BL', 2, 2, 60, 60) and not V.compatible_uom('CNTR', 'BL', 2, 2, 60, 60) and FM.classify('AIRWAY BILL FEE').types == FM.classify('MAWB fee').types == ('AIR_WAYBILL',))
check('"K2 customs clearance" is the customs clearance', FM.classify('K2 customs clearance').types == FM.classify('Customs clearance (K1)').types == ('CUSTOMS_CLEARANCE',) and FM.classify('K2 declaration').types == ('CUSTOMS_DECLARATION',))
no = [k for k, _, _ in FM.TYPES if k not in SC.TYPE_CODE]
check('every ordinary kind of fee has a service code', not set(no) - {'CARGO_VALUE', 'ALL_IN', 'ADMIN', 'OTHER'}, no)
inv = {'invoices': [{'fees': [{'description': 'Ocean Freight 40GP', 'rawText': '3 Ocean Freight 40GP CTR 5,315.00 2 10,630.00', 'uom': 'CTR', 'quantity': 5315.0, 'unitPrice': 2.0, 'netRM': 10630.0},
                              *[{'description': 'Fee', 'rawText': '1 Fee SET 150.00 1 150.00', 'uom': 'SET', 'quantity': 1.0, 'unitPrice': 150.0, 'netRM': 150.0} for _ in range(4)],
                              *[{'description': 'THC', 'rawText': '5 THC CTR 215.00 2 430.00', 'uom': 'CTR', 'quantity': 2.0, 'unitPrice': 215.0, 'netRM': 430.0} for _ in range(4)]]}]}
IQ.fix(inv)
check('2 containers at RM 5,315.00, not 5,315 at RM 2', (inv['invoices'][0]['fees'][0]['quantity'], inv['invoices'][0]['fees'][0]['unitPrice']) == (2.0, 5315.0), inv['invoices'][0]['fees'][0])
check('a place keeps its bracket', [S.clean_place(x) for x in ('Kuala Lumpur (KUL)', '(PORT KLANG)', 'SHANGHAI (')] == ['Kuala Lumpur (KUL)', 'PORT KLANG', 'SHANGHAI'])

print('%d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
