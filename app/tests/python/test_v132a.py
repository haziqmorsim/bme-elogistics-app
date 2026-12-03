"""V132A Python regression tests (no database needed).

Run on the BoilerMech PC:   python RUN_ALL_TESTS.py
Covers: price-history fuzzy fee matching, locks, billing-unit classes, statistics,
and the User → Manager → COO overview metrics.
"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HERE); os.chdir(HERE)
failures = []; passed = 0
def check(name, cond, detail=''):
    global passed
    if cond: passed += 1
    else: failures.append(name); print('FAIL', name, '<-', str(detail)[:300])

import cost_history as ch
import invoice_verification as verify

# ── fee names match by meaning, not by exact words ──
S = ch.fee_similarity
check('B/L = BL fee', S('B/L', 'BL FEE') >= .8, S('B/L', 'BL FEE'))
check('B/L fee = Bill of Lading', S('B/L fee', 'Bill of Lading') >= .8, S('B/L fee', 'Bill of Lading'))
check('THC 40HC = terminal handling', S('THC 40HC', 'Terminal Handling Charges') >= .8)
check('B/L fee != BL TELEX', S('BL fee', 'BL TELEX') == 0)
check('B/L fee != B/L amendment', S('BL fee', 'B/L amendment') == 0)
check('Excel import reconciles PB0931', all(t['reconciled'] for t in __import__('quotation_excel_import').parse(open('quotation_source_evidence/PB0931_original.xlsx','rb').read())['totals']))
import quotation_excel_import as qxi
_x = qxi.parse(open('quotation_source_evidence/PB0942_original.xlsx','rb').read())
check('Excel import PB0942 totals = printed', [round(t['computed'], 2) for t in _x['totals'] if t['computed']] == [1197894.5, 1174784.82], _x['totals'])
check('Excel import keeps every fee row', _x['rowCount'] >= 70 and not any('Proposed' in r['bids'][0]['rate'] for sc in _x['sections'] for r in sc['rows']))
check('B/L != THC', S('B/L fee', 'THC') == 0)
check('Transport != Forwarding', S('Transport', 'Forwarding charges') == 0)
check('equipment words ignored in fee', ch.fee_words('Transport 20T lorry') == ch.fee_words('Transport lorry'), ch.fee_words('Transport 20T lorry'))
check('exact: low loader needs low loader', not ch.fee_exact('Low loader transport', 'Transport'))
check('uom classes', ch.uom_class('40HC') == 'CONTAINER' and ch.uom_class('TRIP') == 'TRIP' and ch.uom_class('CBM') == 'VOLUME' and ch.uom_class('UNIT') == '')
strong, weak, states = ch.place_keys('Westport, Pelabuhan Klang')
check('Westport is Port Klang', 'PORT KLANG' in strong, strong)
check('Boilermech is Subang', 'SUBANG' in ch.place_keys('Boilermech Sdn Bhd')[0])
check('place score Klang vs Port Klang partial', 0 < ch.place_score('Klang', 'Port Klang') < 1)
check('equipment set', {'20T'} <= ch.equipment_set('lorry 20 ton') or {'20T'} <= ch.equipment_set('20T lorry'), ch.equipment_set('20T lorry'))

# ── search with locks, unlock counts and statistics ──
J = [
  {'id': 1, 'basis': 'ACTUAL', 'description': 'B/L FEE', 'supplier': 'CNC', 'origin': 'Boilermech, Subang', 'dest': 'Port Klang', 'netRM': 230, 'quantity': 1, 'uom': 'SET', 'invoiceDate': '2026-03-01', 'container': '20T'},
  {'id': 2, 'basis': 'ACTUAL', 'description': 'Bill of Lading', 'supplier': 'CNC', 'origin': 'Subang', 'dest': 'Westport', 'netRM': 250, 'quantity': 1, 'uom': 'SET', 'invoiceDate': '2026-06-01', 'container': '20T'},
  {'id': 3, 'basis': 'ACTUAL', 'description': 'BL FEE', 'supplier': 'QEL', 'origin': 'Subang', 'dest': 'Penang', 'netRM': 300, 'quantity': 1, 'uom': 'SET', 'invoiceDate': '2026-07-01', 'container': '20T'},
  {'id': 4, 'basis': 'ACTUAL', 'description': 'THC', 'supplier': 'CNC', 'origin': 'Subang', 'dest': 'Port Klang', 'netRM': 700, 'quantity': 1, 'uom': '20GP', 'invoiceDate': '2026-07-01', 'container': '20T'},
]
entries = ch.normalise_sources(journey=J)
# V137+: aggregate statistics are only computed over verified records — mark these fixtures as verified.
for _e in entries: _e['trusted'] = True
r = ch.search(entries, fee='BL fee', origin='Subang', destination='Port Klang', equipment='20T', locks=('route', 'equipment', 'uom'), current='260', today='2026-11-24')
check('B/L Subang→Port Klang 20T finds 2', r['count'] == 2, r.get('count'))
# V137+: the two matches come from different route labels (Port Klang vs Westport), so no median is asserted.
check('mixed-route matches withhold median', r['stats'].get('n', 0) == 0 and r['comparison'] is None, r['stats'])
check('route unlock adds Penang', r['unlock'].get('route', 0) == 1, r['unlock'])
J2 = [dict(J[0], id=11, netRM=230), dict(J[0], id=12, netRM=250, invoiceDate='2026-06-01')]
e2 = ch.normalise_sources(journey=J2)
for _e in e2: _e['trusted'] = True
rs = ch.search(e2, fee='BL fee', origin='Subang', destination='Port Klang', equipment='20T', locks=('route', 'equipment', 'uom'), current='260', today='2026-11-24')
check('same-context verified matches give median 240', abs(rs['stats'].get('median', 0) - 240) < .01, rs['stats'])
check('comparison above max', rs['comparison'] and rs['comparison']['aboveMax'] and rs['comparison']['vsMedianPct'] > 0, rs['comparison'])
check('abovePct present', rs['comparison'] and 'abovePct' in rs['comparison'])
check('THC excluded from B/L', all('THC' not in x['fee'].upper() for x in r['results']))
r2 = ch.search(entries, fee='BL fee', origin='Port Klang', destination='Subang', locks=('route',), reverse=True, today='2026-11-24')
check('reverse direction matches', r2['count'] == 2, r2.get('count'))
r3 = ch.search(entries, fee='', today='2026-11-24')
check('empty fee is an error', 'error' in r3)
r4 = ch.search(entries, fee='BL', locks=('period',), months=3, today='2026-11-24')
check('period lock keeps last 3 months only', r4['count'] == 0 and r4['unlock'].get('period', 0) >= 1, (r4['count'], r4['unlock']))

# ── review metrics + overview (User → Manager → COO) ──
rec = {'id': 'r1', 'quotationNumber': 'Q-7', 'invoiceRef': 'INV-1', 'supplier': 'CNC', 'workflowStage': 'MANAGER_REVIEW', 'createdAt': '2026-11-01T00:00:00Z', 'invoiceDate': '2026-10-30',
       'lines': [{'id': 'a', 'description': 'B/L FEE', 'netRM': 300, 'status': 'Variance', 'quoteRowId': 'q1', 'explanation': 'Supplier revised rate in Oct', 'reasonCategory': 'RATE_REVISED'},
                 {'id': 'b', 'description': 'SEAL', 'netRM': 50, 'status': 'Unmatched'}],
       'quoteLines': [{'id': 'q1', 'total': 250}], 'workflowHistory': [{'action': 'USER_COMPLETE', 'by': 'Ali', 'at': '2026-11-02T00:00:00Z'}]}
try:
    m = verify.review_metrics(rec)
    check('metrics stage', m['stage'] == 'MANAGER_REVIEW')
    check('metrics invoice net', abs(m['invoiceNet'] - 350) < .01, m['invoiceNet'])
except Exception as exc:
    check('review_metrics runs', False, exc)
check('role queues (1C36: the manager approves, the COO only reviews)', verify.ROLE_QUEUE_STAGES['coo'] == () and 'COO_REVIEW' in verify.ROLE_QUEUE_STAGES['manager'] and 'RETURNED_USER' in verify.ROLE_QUEUE_STAGES['user'])

# ── OCR recovery: NET proven by the row's own numbers (never guessed) ──
import invoice_scanner as scan
R = scan.recover_net_from_sst
f = R({'description': 'INLAND CHARGES', 'netRM': None, 'rawText': 'INLAND CHARGES MYR 4 TRIP 950.00 950.00 57.00'})
check('SST proves NET 950', f['netRM'] == 950 and f['quantity'] == 1, f)
f = R({'description': 'CMC CHARGES', 'netRM': None, 'rawText': 'CMC CHARGES MYR = 1.21. WM 100 1.21 0.07'})
check('unit 100 read as 1.00 when exact', f['netRM'] == 1.21 and abs(f['quantity'] - 1.21) < 1e-9, f)
f = R({'description': 'THC', 'netRM': None, 'rawText': 'THC CHARGES 1.00000 MYR6O.00 60.00 63.60'})
check('glyph O->0 and gross 6%', f['netRM'] == 60 and f['sstRM'] == 3.6, f)
f = R({'description': 'BL', 'netRM': None, 'rawText': 'BLEEES 1.0000 MYR230.00 230.00 242.80'})
check('inconsistent tax is not guessed', f['netRM'] is None, f)
f = R({'description': 'Subang to Nilai Date : 18/09/2026 1 RM', 'netRM': None, 'rawText': '4 Subang to Nilai Date : 18/09/2026 1 RM 700,00 RM 700.00'})
check('qty RM unit RM total row', f['netRM'] == 700 and f['quantity'] == 1 and f['description'].endswith('2026'), f)
f = R({'description': 'X', 'netRM': None, 'rawText': 'DESTINATION LOCAL CHARGES 1.00000 usp750,00 3,187.50 3187.50'})
check('USD row without FX is left for the reviewer', f['netRM'] is None, f)
P = scan.polish_ocr_fee_label
check('polish dash-glued tail', P('DISBURSEMENT (POB) : LOCAL CHARGES - —_1.000UNIT 583.00 583.00') == 'DISBURSEMENT (POB) : LOCAL CHARGES', P('DISBURSEMENT (POB) : LOCAL CHARGES - —_1.000UNIT 583.00 583.00'))
check('polish 5-decimal qty tail', P('HANDLING 1.00000') == 'HANDLING', P('HANDLING 1.00000'))

D = scan.detect_equipment
check('equipment 1x20HC', D('THC 1x20HC').get('containers') == ['1 x 20HC'], D('THC 1x20HC'))
check('equipment 2 X 40\'HC', D("2 X 40'HC OCEAN FREIGHT").get('containers') == ['2 x 40HC'])
check('equipment 20GP x 3', D('20GP x 3').get('containers') == ['3 x 20GP'])
check('equipment tonnage', D('TRANSPORTATION CHARGES BY 10 TON LORRY').get('tonnage') == ['10T'])
check('equipment cargo line', D('1 X 20FT GP, 22 X 40FT HQ, 3 X 40FT FR').get('text') == '1 x 20GP · 22 x 40HC · 3 x 40FR', D('1 X 20FT GP, 22 X 40FT HQ, 3 X 40FT FR'))
check('no equipment on plain fee', D('DOCUMENTATION FEE') == {})
check('verification reads 1x20HC', (20, 'HC') in verify.equipment_spec('1x20HC'))

# ── Ask AI price-history questions ──
Q = ch.parse_question
q = Q('B/L fee price history Subang to Port Klang 20T')
check('ask: english', q == {'fee': 'B/L fee', 'origin': 'Subang', 'destination': 'Port Klang', 'equipment': '20T'}, q)
q = Q('以往 Subang 到 Port Klang 20T 的 BL fee 价格是多少')
check('ask: chinese', q and q['fee'] == 'BL fee' and q['destination'] == 'Port Klang', q)
q = Q('harga lepas transport Port Klang ke Kuantan 10T')
check('ask: malay', q and q['fee'] == 'transport' and q['destination'] == 'Kuantan', q)
check('ask: ordinary question untouched', Q('Total cost for MP0815') is None)
a = ch.answer_question('B/L fee price history Subang to Port Klang 20T', entries, today='2026-11-24')
check('ask: mixed routes -> no median asserted', a['intent'] == 'price_history' and a['recordCount'] == 2 and 'No median' in a['answer'], a.get('answer'))
a = ch.answer_question('B/L fee price history Subang to Port Klang 20T', e2, today='2026-11-24')
check('ask: verified same-route -> median', a['intent'] == 'price_history' and 'Median RM 240.00' in a['answer'], a.get('answer'))

print(f'\nV132A PYTHON TESTS: {passed} passed, {len(failures)} failed')
sys.exit(1 if failures else 0)
