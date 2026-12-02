"""V130A Python regression tests (no database needed).

Run on the BoilerMech PC:   python RUN_ALL_TESTS.py
Real-PDF OCR checks run only when PyMuPDF + Tesseract are installed; otherwise they are skipped.
"""
import json, os, sys, shutil
from decimal import Decimal
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HERE)
os.chdir(HERE)
failures = []; passed = 0
def check(name, cond, detail=''):
    global passed
    if cond: passed += 1
    else: failures.append(name); print('FAIL', name, '←', str(detail)[:300])

import invoice_scanner as scan
import invoice_verification as verify
import assistant_engine as ai
import quotation_board as qb
import p1_controls

# ── OCR description clean-up (never invents a fee) ──
P = scan.polish_ocr_fee_label
for raw, expected in [('DOCUMENTATION a', 'DOCUMENTATION'), ('HANDLING CHARGES _~', 'HANDLING CHARGES'), ('FORWARDING CHARGES of', 'FORWARDING CHARGES'),
                      ('BLFEE 1.0000 UN MYR 1.0000 230,00 “ 230.00 13.80 243,80 SV-6 230.00', 'B/L FEE'), ('BILFEE', 'B/L FEE'),
                      ('0G SURCHARGE (.0000UN MYR1.0000 750.00 “ 750.00 45.00 795.00 sv-6 750', 'OOG SURCHARGE'),
                      ('TRANSPORTATION CHARGES BY TRAILER ‘1.0000 0/7', 'TRANSPORTATION CHARGES BY TRAILER'),
                      ('SMK FEE 1 ser MYR 36.00', 'SMK FEE'), ('TRANSPORTATION CHARGES - 10 TON LORRY', 'TRANSPORTATION CHARGES - 10 TON LORRY'),
                      ('Survey Fee', 'Survey Fee'), ("Ocean Freight 20'GP", "Ocean Freight 20'GP"), ('BEING ALLIN DOOR TO DOOR', 'BEING ALL IN DOOR TO DOOR')]:
    check(f'polish {raw[:30]!r}', P(raw) == expected, P(raw))

# ── NET corroborated only when the row's own numbers agree ──
f = scan.corroborate_row_amounts({'rawText': '3. BLFEE 1.0000 UN MYR 1.0000 230,00 “ 230.00 13.80 243,80 SV-6 230.00', 'netRM': None, 'warnings': []})
check('corroborate comma-decimal row', f['netRM'] == 230.0 and f['unitPrice'] == 230.0, f)
f = scan.corroborate_row_amounts({'rawText': '1 OCEAN FREIGHT -40FLAT RACK 1.0000UN USD 4.1595 2,300.00 9,566.85', 'netRM': None, 'warnings': []})
check('corroborate USD x rate', f['netRM'] == 9566.85 and f.get('currency') == 'USD', f)
f = scan.corroborate_row_amounts({'rawText': 'X FEE 1.0000 UN MYR 1.0000 230.00 999.00', 'netRM': None, 'warnings': []})
check('no NET without agreement', f['netRM'] is None, f)
f = scan.corroborate_row_amounts({'rawText': '*TRANSPORTATION CHARGES BY TRAILER 12.0000 RM 650.000 1.000000 7,800.00 SV 6% 468.00 8,268.00', 'netRM': 7800.0, 'quantity': 1, 'warnings': []})
check('CNC quantity x unit price recovered', f['quantity'] == 12.0 and f['unitPrice'] == 650.0, f)
f = scan.corroborate_row_amounts({'rawText': '1 BEING ALLIN DOOR TO DOOR CHARGES 1,037.110UNIT 397.00, 411,732.67 411,732.67 0.00 411,732.67', 'description': 'BEING ALL IN DOOR TO DOOR CHARGES 1', 'netRM': 411732.67, 'quantity': 37.11, 'warnings': []})
check('thousands-separator quantity 1,037.11', f['quantity'] == 1037.11 and f['description'].endswith('CHARGES'), f)

# ── Continuation lines: route + D/O numbers ──
lines = ['*TRANSPORTATION CHARGES BY TRAILER 1.0000 RM 1,000.000 1.000000 1,000.00 SV 6% 60.00 1,060.00', 'EX VIBRAN TO SOON HOE', '(D/O NO : 23165)', '*TRANSPORTATION CHARGES BY 10TON 1.0000 RM 800.00', 'LORRY EX VIBRAN TO SOON HOE a ZA', '(DIO NO : 23165)']
fees = [{'rawText': lines[0], 'description': 'TRANSPORTATION CHARGES BY TRAILER'}, {'rawText': lines[3], 'description': 'TRANSPORTATION CHARGES BY 10TON'}]
scan.enrich_fee_continuations(lines, fees)
check('route from continuation', fees[0].get('routeText') == 'VIBRAN → SOON HOE' and fees[1].get('routeText') == 'VIBRAN → SOON HOE', fees)
check('D/O numbers (D/O and DIO)', fees[0].get('deliveryOrderRefs') == '23165' and fees[1].get('deliveryOrderRefs') == '23165', fees)
check('vehicle word appended', fees[1]['description'].endswith('LORRY'), fees[1])

# ── Supplier name found lower on the page; buyer never chosen ──
name, short, ev = scan.detect_supplier(['INVOICE', 'BOILERMECH SDN BHD', 'LOT 875 JALAN SUBANG'] + ['x'] * 25 + ['Q EXPRESS LINE SDN BHD', 'SST NO: B16'])
check('issuer found in page body', name == 'Q EXPRESS LINE SDN BHD', (name, ev))

# ── Allianz "NOTA DEBIT": premium accepted when 8% tax reconciles ──
lines = ['NOTA DEBIT', 'Item No, Description Total Amount (RM)', 'Additional Premium', '6,332.01', 'Premium Payable Excluding Service Tax 6,332.01', 'Service Tax Payable 506.56']
fee = scan.extract_allianz_premium(lines, 1, '')
check('Allianz NOTA DEBIT premium', fee and fee[0]['netRM'] == 6332.01 and fee[0].get('sstRM') == 506.56, fee)

# ── AI fee matching ──
M = verify.match_score
for inv, good, bad in [('OCEAN FREIGHT 40HC', "Ocean Freight 40'HC", "Ocean Freight 40'HCDG"), ("OCEAN FREIGHT 40'HC DG", "Ocean Freight 40'HCDG", "Ocean Freight 40'HC"),
                       ('THC 40HC', "THC 40'HC", "THC 20'GP"), ('LOW LOADER', 'Low loader transport', 'Transport Double Axle'),
                       ('TRANSPORTATION CHARGES - 10 TON LORRY', 'Transport 10 ton lorry', 'Transport 20 ton lorry'), ('SMK FEE', 'Bill of Lading/SMK/Telex', 'EDI'),
                       ('FORWARDING CHARGES', 'Forwarding Chargers', 'Documentation Fee'), ('B/L FEE', 'Bill of Lading', 'Documentation Fee')]:
    check(f'match {inv}', M(inv, good) >= .85 and M(inv, good) > M(inv, bad), (M(inv, good), M(inv, bad)))
check('THC 40 flat rack never matches 40HC', M('THC-40FLAT RACK', "THC 40'HC") == 0)
check('equipment spec GP-DG / FR (V137+ keeps dangerous-goods distinct)', verify.equipment_spec("Ocean Freight 20'GPDG") == [(20, 'GPDG')] and verify.equipment_spec('THC-40FLAT RACK') == [(40, 'FR')])
check('reason categories', 'RATE_REVISED' in verify.REASON_CATEGORIES and len(verify.REASON_CATEGORIES) == 9)

# ── Q-number: any digit length ──
N = qb.normalize_requested_number
check('Q-number formats', N('1000000') == 'Q-1000000' and N('q7') == 'Q-7' and N(' Q-123 456 ') == 'Q-123456' and N('') == '')
for bad in ('Q-', 'Q-0', 'ABC', 'Q-1234567890123456'):
    try: N(bad); check('reject ' + bad, False)
    except ValueError: check('reject ' + bad, True)

# ── Reconciliation with no lines must not crash (V129A: int has no quantize) ──
try:
    r = p1_controls.reconcile({'invoice': {'netRM': 100}, 'lines': []}); check('reconcile empty lines', isinstance(r, dict))
except Exception as e: check('reconcile empty lines', False, e)

# ── Ask AI ──
recs = json.load(open('data/Audited_Fee_Data.json', encoding='utf8'))
check('bundled "1.1Inclusive of" detected', ai.fee_is_bundled('1.1Inclusive of Forwarding fee, Custom Documentation fee'))
a = ai.answer('hello', recs); check('Ask AI greeting gives help', a['intent'] == 'help' and 'MP0815' in a['answer'])
a = ai.answer('Berapa kos forwarding untuk MP0811T?', recs); check('unknown project not widened', a['recordCount'] == 0 and 'MP0811T' in a['answer'], a['answer'])
a = ai.answer('what is THC', recs); check('glossary THC', 'Terminal Handling' in a['title'] and a['recordCount'] > 0)
a = ai.answer('Total cost for MP0815', recs); check('project includes sub-shipments', a['recordCount'] > 30 and any('sub-shipments' in w for w in a['warnings']), a['recordCount'])
a = ai.answer('average documentation fee', recs); check('bundled quotes excluded from average', a['quotation']['lines'] <= 5, a['quotation'])
a = ai.answer('How much did we pay CLS in October 2026?', recs); check('empty result explains why', 'CLS has' in a['answer'], a['answer'])

# ── Real invoices (optional: needs PyMuPDF + Tesseract on this PC) ──
try:
    import pymupdf  # noqa: F401
    ready = scan._tesseract_binary_ready()
except Exception: ready = False
if ready:
    blob = open('invoice_pdf_storage/ac971d53af886fc134dff8ad49e979d71fdcc6a916d4e6f1680bc83965f9c76c.pdf', 'rb').read()
    inv = scan.scan_pdf(blob, '1')['invoices'][0]
    by = {f['description']: f for f in inv['fees']}
    check('real CLS invoice: 9 fees', len(inv['fees']) == 9, list(by))
    check('real CLS invoice: B/L 140, lorry 500', by.get('B/L FEE', {}).get('netRM') == 140.0 and by.get('TRANSPORTATION CHARGES - 10 TON LORRY', {}).get('netRM') == 500.0, by)
    b18 = open('invoice_sources_pending_review/Shipping Invoice Dated 18th Nov.pdf', 'rb').read()
    p10 = scan.scan_pdf(b18, '10')['invoices'][0]['fees']
    check('18 Nov p10: D/O numbers read', sum(1 for f in p10 if f.get('deliveryOrderRefs')) >= 4, [f.get('deliveryOrderRefs') for f in p10])
    p1 = scan.scan_pdf(b18, '1')['invoices'][0]['fees']
    check('18 Nov p1: Allianz premium', p1 and p1[0]['netRM'] == 6332.01, p1)
else:
    print('SKIP real-PDF OCR checks (PyMuPDF / Tesseract not available here)')

print(f'\nV130A PYTHON TESTS: {passed} passed, {len(failures)} failed')
sys.exit(1 if failures else 0)
