"""1C23 OCR fixes found on real invoices (tested here with synthetic rows only):
· CLS quantity with thousands ("1,037.110UNIT") — quantity 1037.11, unit price 397.00 from amount ÷ quantity;
· a grand total whose first digits are lost ("002.74" for 2,002.74) is rebuilt only when the tax lines prove it."""
import invoice_scanner as s
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


L = ['No Description Qty Price/Unit',
     '1 DOOR TO DOOR CHARGES = 2,048.250UNIT ai 266,272.50 266,272.50 0.00 266,272.50',
     '2 B/L FEE 1.000 UNIT 250.00 ~ 250.00 250.00 15.00 265.00 SV',
     '3 B/L TELEX 1.000UNIT at J 150.00 150.00 9.00 159.00 SV a']
rows = s.extract_cls_table(L, 1, '')
check('three CLS rows', len(rows) == 3, rows)
r = rows[0]
check('thousands quantity read', r['quantity'] == 2048.25, r['quantity'])
check('amount kept', r['netRM'] == 266272.5)
check('unit price from amount ÷ quantity', s.reconcile_unit_price(r).get('unitPrice') == 130.0, r.get('unitPrice'))
check('no "=" left on the description', not r['description'].endswith('='), r['description'])
check('ordinary rows unchanged', rows[1]['quantity'] == 1.0 and rows[1]['netRM'] == 250.0 and rows[2]['netRM'] == 150.0)

fees = [{'netRM': 1000.0, 'sstRM': None}, {'netRM': 300.0, 'sstRM': 18.0}, {'netRM': 50.0, 'sstRM': 3.0}, {'netRM': 100.0, 'sstRM': None}]
# NET 1450, taxed 6 % on 300 + 50 + 100 → SST 27.00 → gross 1,477.00 read as "477.00"
doc = {'fees': [dict(f) for f in fees], 'tableCheck': {'validated': True},
       'summary': {'netRM': 1450.0, 'grossRM': 477.0, 'evidence': {'grossRM': 'Grand Total (MYR) 477.00'}}}
out = s.align_summary(doc)['summary']
check('cut grand total rebuilt', out.get('grossRM') == 1477.0 and out.get('sstRM') == 27.0, out)
check('warning says it was rebuilt', any('rebuilt' in w for w in doc.get('ocrWarnings') or []), doc.get('ocrWarnings'))
doc = {'fees': [dict(f) for f in fees], 'tableCheck': {'validated': True},
       'summary': {'netRM': 1450.0, 'grossRM': 499.0, 'evidence': {'grossRM': 'Grand Total (MYR) 499.00'}}}
out = s.align_summary(doc)['summary']
check('a total the tax lines do not prove is dropped, not guessed', out.get('grossRM') is None and out.get('sstRM') is None, out)
doc = {'fees': [{'netRM': 1450.0, 'sstRM': None}], 'tableCheck': {'validated': True},
       'summary': {'netRM': 1450.0, 'grossRM': 477.0, 'evidence': {'grossRM': 'Grand Total 477.00'}}}
out = s.align_summary(doc)['summary']
check('no tax lines → nothing rebuilt', out.get('grossRM') is None, out)
doc = {'fees': [dict(f) for f in fees], 'tableCheck': {'validated': True},
       'summary': {'netRM': 1450.0, 'grossRM': 1477.0, 'evidence': {'grossRM': 'Grand Total 1,477.00'}}}
out = s.align_summary(doc)['summary']
check('a clean total is used as before', out.get('grossRM') == 1477.0 and out.get('sstRM') == 27.0 and not doc.get('ocrWarnings'), out)

# ── rows with "amount / rate / tax / incl. tax / SST-SV" (synthetic, one-digit misreadings like a 1-bit scan) ──
def row(raw, net=None, qty=1.0):
    f = {'rawText': raw, 'netRM': net, 'quantity': qty, 'description': raw[:20], 'warnings': []}
    s.tax_tail_fix(f); s.reconcile_unit_price(f); return f
f = row('5 GATE CHARGES 7 10% UNT MYR 4.0000 $40.00 6.00 26,40 566.40 SST-SV', 566.4)
check('incl. tax misread (466.40 → 566.40): NET from tax', f['netRM'] == 440.0 and f['sstRM'] == 26.4, f)
f = row('6 VGM CHARGES* 4 04 UN MYR 25.59% 1.0000 225,00 6.00 13.50 288.50 SST-SV', 288.5)
check('incl. tax misread, NET right: NET kept', f['netRM'] == 225.0, f)
f = row('1 FORWARDING GHARGES ON 1077 UNIT MYR 120007" 1.00007 7,200.00 600 72.00 1,272.00 SST-SV', 1200.0)
check('tick after the quantity ("1077" = 10✓) → quantity 10 × 120.00', f['quantity'] == 10 and f['unitPrice'] == 120.0, f)
f = row('8 FORWARDING CHARGES* ON 12 / UNIT MYR 150.00 1.0000 1,000.00 6.00 106.00 1,808.00 SST-sv', 1808.0)
check('all three cells one digit off: quantity × price decides (12 × 150 = 1,800)', f['netRM'] == 1800.0 and f['quantity'] == 12, f)
f = row("14 HAULAGE CHARGES ON 40'HC 12 unr MYR 650.09 ~ 1.0000 7,600.00 6.0 450.00 —-8,268,00 SST-SV", 8268.0)
check('incl. tax taken as NET is corrected (12 × 650 = 7,800)', f['netRM'] == 7800.0, f)
f = row('13 VGM CHARGES ON 40H 12 unr MYR 35.50 1.0000 426,00 @,00 25.56 451.58 SST-SV', 426.0)
check('a correct NET is never moved by a misread incl. tax', f['netRM'] == 426.0 and f['quantity'] == 12, f)
f = row('1 OCEANFREIGHT (LOCAL) 725.2480 Nar MYR 175.00 1.0000 21,918.40 0.00 0.00 21,916.40 SST-NA', 21918.4)
check('0 % tax, two different amounts and nothing to tell: keep what was read', f['netRM'] == 21918.4, f)
f = row('1 OCEAN FREIGHT (LOCAL) ON 1 UNIT MYR 2,185.00 1.0060 2,165.00 0.00 0.00 2,185.00 SST-NA', 2185.0)
check('0 % tax: the amount printed twice wins', f['netRM'] == 2185.0, f)
f = row('2 B/L FEE 1.000 UNIT 250.00 250.00 6.00 15.00 265.00 SST-SV', 250.0)
check('a clean row is unchanged', f['netRM'] == 250.0 and f['quantity'] == 1.0 and not f['warnings'], f)
f = row('3 SOMETHING 1 UNIT 99.00 1.0000 120.00 6.00 77.00 999.00 SST-SV', 120.0)
check('nothing agrees → nothing changed', f['netRM'] == 120.0, f)
check('SST summary box is not a fee', s.drop_tax_summary_rows([{'description': 'SSTSV8.00', 'rawText': 'SSTSV8.00 % 10,051.95. 603.08'}, {'description': 'B/L FEE'}]) == [{'description': 'B/L FEE'}])

for raw, net, want in [('6 GM CHARGES* 10 UNIT MYR 35. so/ 1.0000 355.00 6.00 21.30 376.30 SST-SV', 355.0, (10, 35.5)),
                       ('8 CHANNEL MAINTENANCE FEE 1o WuNIT MYR 73.00" 1.0000 730.00 6.00 43.80 773.80 SST-SV', 730.0, (10, 73.0)),
                       ('4. SEAL CHARGES 10 / ont MYR 30.00 1.0000 300.00 6.00 18.00 318.00 SST-SV', 300.0, (10, 30.0)),
                       ('8 TERMINAL HANDLING CHARGES 10 Vonir MYR 794. oo/ 1.0000 7,940.00 6.00 476.40 8,416.40 SST-SV', 7940.0, (10, 794.0)),
                       ('7 TRANSPORTATION CHARGES. 1 V te MYR 776.00f 1.0000 776.00 6.00 46.56. 822.56 SST-SV', 776.0, (1, 776.0)),
                       ('1 CHANNEL MAINTENANCE FEE 2 / UNIT MYR 71.007 1.0000 142.00 6.00 8.52 150.52 SST-SV', 142.0, (2, 71.0))]:
    f = {'rawText': raw, 'netRM': net, 'quantity': None, 'warnings': []}; s.tax_tail_fix(f); s.reconcile_unit_price(f)
    check('quantity / price from a damaged row: ' + raw[:28], (f.get('quantity'), f.get('unitPrice')) == want and f['netRM'] == net, f)
# CNC-style rows: tax code and rate before the tax ("… 32.50 SV 6% 1.95 34.45"), rate digit often misread
for raw, old, want in [('*EDI 4 0006 RM 32.560 1.000008 3250 SV 8% 4,05 3445', 4.05, 32.5),
                       ('*MANIFEST FEE , tao RM 32.600 1. gagade 32.50 SV 6% 4,95 34.46', 34.46, 32.5),
                       ("'TERMINAL HANDLING CHARGE 1 6900 RM 82.000 +,.600GN0 _ 82.00 SV 5% 4.02 $6 92", 4.02, 82.0),
                       ('*CUSTOM HANDLING GIN} 1.0080 RM 80.000 7.000000 ~60.00 SV 6% 4.80 84 BG', 80.0, 80.0),
                       ('*BREAKBULK FEE 4.0000 hi 55.000 1.009000 50.00 SV B% 3,00 53.00', 50.0, 50.0)]:
    f = {'rawText': raw, 'netRM': old, 'warnings': []}; s.tax_tail_fix(f)
    check('CNC row: ' + raw[:24], f['netRM'] == want, f)
# decimal point read as a space ("395 40"), exchange-rate column misread, quantity lost its decimal point
check('cents split by a space are joined from the right', s._join_cents('600 46 80 826 80'.split()) == ['600', '46.80', '826.80'])
for raw, old, want in [('1. HAULAGE CHARGES 10 UNIT MYR 659 00% 1.0000 6.590 00 6.00 395 40 6.985 40 SST-SV', None, (6590.0, 10, 659.0)),
                       ('4 TERMINAL HANDLING CHARGES . 10 /unit MYR 774 000 10000 7,740 00 6.00 464 40 8,204 40 SST-SV', None, (7740.0, 10, 774.0)),
                       ('i 3 SMK FEE 4 ser MYR 30.00 4.0000 30,00 6.00 1,80 41,80 SST-SV', 30.0, (30.0, 1, 30.0))]:
    f = {'rawText': raw, 'netRM': old, 'quantity': None if old is None else 1.0, 'warnings': []}; s.tax_tail_fix(f); s.reconcile_unit_price(f)
    check('split cells: ' + raw[:26], (f['netRM'], f.get('quantity'), f.get('unitPrice')) == want, f)
f = {'quantity': 15.0, 'unitPrice': 29.0, 'netRM': 43.5, 'warnings': []}; s.reconcile_unit_price(f)
check('quantity 1.5 read as 15: the printed price and the amount give 1.5', f['quantity'] == 1.5 and f['unitPrice'] == 29.0, f)
f = {'quantity': 2.0, 'unitPrice': 500.0, 'netRM': 1000.0, 'warnings': []}; s.reconcile_unit_price(f)
check('a consistent row is left alone', f['quantity'] == 2.0 and f['unitPrice'] == 500.0 and not f['warnings'], f)
for f, want in [({'rawText': 'RATE RESTORATION MYR 15° WIM 16.00 24.00 1.44', 'quantity': 1.0, 'unitPrice': 24.0, 'netRM': 24.0}, (1.5, 16.0)),
                ({'rawText': 'TERMINAL HANDLING CHARGES MYR 1.5° WIM 19.00 JV 28.50 1.71', 'quantity': 1.0, 'unitPrice': 28.5, 'netRM': 28.5}, (1.5, 19.0)),
                ({'rawText': 'BILL OF LADING MYR 1 SHP 65.00 65.00 3.90', 'quantity': 1.0, 'unitPrice': 65.0, 'netRM': 65.0}, (1.0, 65.0)),
                ({'rawText': '9 TRANSPORTATION CHARGES 2 TRIP MYR 520.99-" 1.0000 1,040.00 / 6.00 62.40 1,102.40 SST-SV', 'quantity': 2.0, 'unitPrice': 520.0, 'netRM': 1040.0}, (2.0, 520.0))]:
    s.tax_tail_fix(f); s.reconcile_unit_price(f)
    check('W/M quantity and price: ' + f['rawText'][:26], (f['quantity'], f['unitPrice']) == want, f)
check('a garbled TOTAL line read as a fee is dropped', len(s.drop_tax_summary_rows([{'description': 'A FEE', 'netRM': 100.0}, {'description': 'B CHARGES', 'netRM': 50.0}, {'description': 'PNEPY YS', 'netRM': 150.0}])) == 2)
check('a real fee equal to the others is kept', len(s.drop_tax_summary_rows([{'description': 'A FEE', 'netRM': 100.0}, {'description': 'B CHARGES', 'netRM': 50.0}, {'description': 'OCEAN FREIGHT', 'netRM': 150.0}])) == 3)
_d = {'fees': [{'netRM': 100.0}, {'netRM': 20.0}], 'tableCheck': {'validated': False, 'reader': 'vendor'},
      'summary': {'netRM': 120.0, 'sstRM': 7.2, 'grossRM': 127.2, 'evidence': {'grossRM': 'Printed payable matches NET + SST sum'}}}
s._footer_proves(_d)
check('footer NET + tax = printed payable proves the rows', _d['tableCheck']['validated'] is True, _d)
_d = {'fees': [{'netRM': 100.0}, {'netRM': 20.0}], 'tableCheck': {'validated': False}, 'summary': {'netRM': 120.0, 'sstRM': None, 'grossRM': None, 'evidence': {}}}
s._footer_proves(_d)
check('without a printed payable nothing is proved', _d['tableCheck']['validated'] is False)
mem = open('backend/invoice_memory.py', encoding='utf-8').read()
check("a forwarder's own job no. (JL2609-026/…) is not taken as the BoilerMech project", "doc['supplierJobRef'] = doc.get('shipment')" in mem and "(?!MP|PB|ST)[A-Z]{1,3}" in mem)
import re as _re
_rx = _re.compile(r'^(?!MP|PB|ST)[A-Z]{1,3}\d{4}-\d{2,4}(?:/|$)')
check('job-number pattern: JL2609-026/LE0101-023 yes, MP0815 / PB0932T / MP0815-02 kept',
      bool(_rx.match('JL2609-026/LE0101-023')) and not _rx.match('MP0815') and not _rx.match('PB0932T') and not _rx.match('MP0815-02'), '')
print(f'V1C23 OCR FIX TESTS: {passed} passed, {failed} failed')
_f = {'rawText': '1 DOOR TO DOOR CHARGES = 2,048.250UNIT ai 266,272.50 266,272.50 0.00 266,272.50', 'quantity': 1.0, 'unitPrice': 266272.5, 'netRM': 266272.5, 'warnings': []}
s.reconcile_unit_price(_f)
check('CLS row read by another reader: quantity 2,048.250 UNIT → 130.00 each', (_f['quantity'], _f['unitPrice']) == (2048.25, 130.0), _f)
print(f'V1C23 OCR FIX TESTS: {passed} passed, {failed} failed')
