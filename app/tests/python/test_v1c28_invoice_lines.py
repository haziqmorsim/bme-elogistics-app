"""1C28 scanned invoices: quantity × unit price checked against the line amount, and the CLS invoice number under a
"RECEIVED" stamp — synthetic lines only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
import invoice_qty_price as m  # noqa: E402

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


CASES = [
    ('3 LCL SERVICE CHARGES 1.0L0UNIT 30.00 / 30.30 30.30 1.82 32.12 SV', 30.3, 0.0, None, (1.01, 30.0)),
    ('7 FORWARDING CHARGES 1. 000UNIT 120.00 120.00 = 120.00 7.20 127.20 SV', 120, 0.0, None, (1.0, 120.0)),
    ('7 HANDLING FEE 1, 000UNIT 18.00% 18.00V 18.00 108 19.08 SV', 18, 0.0, None, (1.0, 18.0)),
    ('4 FORWARDING CHARGES. 1L.OOOUNIT 180.00 180.00 180.00. 10.80 190.80 Sv', 180, 11.0, None, (1.0, 180.0)),
    ('8 TERMINAL HANDLING CHARGES a2 /untT Myr 441.00 1.0000 5,292.00 6.00. 317.52 5,609.52 SST-', 5292, 1.0, 5292, (12, 441.0)),
    ('5 SEAL CHARGES 12 Jon MYR 30,00 1.0000 360.00 6.00. 21.60 381.60 SST-SV', 360, 1.0, 360, (12, 30.0)),
    ('FREIGHT RATE SURCHARGE MYR 1.5 WIM 1.00 16.50 0.99', 16.5, None, None, (1.5, 11.0)),
    ('7. HANDLING CHARGES 1,000UNIT 50.00/ 50.00. 50.00 3.00 53.00SV', 50, 1000.0, 0.05, (1.0, 50.0)),
    ('6. VGMKEY IN CHARGES i0.978UNIT 6.00 65.87 65.87 3.95 69.82 SV', 65.87, 0.978, 67.35, (10.978, 6.0)),
    ('2 LCLSERVICECHARGES ~ + 2A477UNIT . 25.00/ 61.92 . 61.92 3.72 65.64SV', 61.92, 1.0, 61.92, (2.477, 25.0)),
    ('5 TRANSPORTATION CHARGES 415 / trie MYR 691 oof 1 0000 10.365 00 600 62190 10.98', 10365, None, None, (15, 691.0)),
    ('1. HAULAGE CHARGES 10 Von MYR 659 co 1.0000 6.590 00 600 395 40 6.985 40 SST-SV', 6590, None, None, (10, 659.0)),
    ('9 TRANSPORTATION CHARGES - 3 TON L.O00UNIT 500.00 500.00 / 500.00 . 30.00 530.00 SV', 500, 0.0, None, (1.0, 500.0)),
    ('HANDLING 1.117UNIT 18.00 20.11', 20.11, 1.0, 20.11, (1.117, 18.0)),
    ('WHARFAGE 2 CBM 4.00 8.00', 8, None, None, (2, 4.0)),
    ('TRANSPORT 3 TRIP 20FT 450.00 1,350.00', 1350, 1.0, 1350, (3, 450.0)),
    # left alone: already right, foreign currency, a lorry size that is not a quantity, two equal explanations
    ('2 B/L FEE 1.000UNIT 50.00 50.00 3.00 53.00 SV', 50, 1.0, 50.0, None),
    ('OCEAN FREIGHT USD 100.00 4.4500 445.00', 445, 1, 445, None),
    ('3 THC 2.000UNIT 450.00 900.00 54.00 954.00', 900, 2.0, 450.0, None),
    ('LCL SERVICE CHARGES 1.117UNIT 30.00 33.51 2.01 35.52', 33.51, 1.117, 30.0, None),
    ('THC MYR 2 UNIT 1.00 900.00 54.00', 900, 2, 450, None),
    ('B/L FEE MYR 1 SET 1.00 260.00 15.60', 260, 1, 260, None),
    ('TRANSPORT 10 TON LORRY 500.00 30.00 530.00', 500, 1.0, 500.0, None),
    ('TRANSPORTATION CHARGES - 10 TON LORRY 1.000UNIT 500.00 500.00 30.00 530.00 SV', 500, 1.0, 500.0, None),
    ('FAF 1.117UNIT 2.75 3.07 0.18 3.25', 3.07, 1.117, 2.75, None),
    # the SST rate (6.00) after the amount is never a unit price; a consistent line keeps its own printed price
    ('2. SEAL CHARGES 1 JV UNIT MYR 30.00 1.0000 30.00 6.00 1.80 31.80 SST-SV', 30, 1.0, 30.0, None),
    ('7 TRANSPORTATION CHARGES 1 V TRIP MYR 495.00/ 1.0000 495.00 6.00 29.70 524.70 SS', 495, 1.0, 495.0, None),
    ('CMC MYR 4. W/M 1.00, 1.00 0.06', 1.0, 1.0, 1.0, None),
    ('FREIGHT RATE SURCHARGE MYR 1.5 WIM 1.00 16.50 0.99', 16.5, 1.0, 16.5, None),
    # a tick mark read as a letter after a price ("2.75V", "35.00Y") is still the printed price; a quantity printed on
    # the line keeps a line that adds up, even when its printed price was misread ("350Y" for 3.50, "245" for 2.75)
    ('7 FAF 1.117UNIT 2.75V 3.07 / 3.07 0.18 3.25 SV', 3.07, 1.117, 2.75, None),
    ('1 LCL SERVICE CHARGES 1.361UNIT 35.00Y 47.63 47.63 2.86 50.49 SV', 47.63, 1.361, 35.0, None),
    ('DOMESTIC FREIGHT - LCL MYR 2.36 W/M 314.00Y 741.04 44:46', 741.04, 2.36, 314.0, None),
    ('THC RATE INCREASE MYR 2.36 W/M 7.00V 16.52 0.99', 16.52, 2.36, 7.0, None),
    ('5 FAF 2.214UNIT 350Y 7.75 7.75. 046° 821SV', 7.75, 2.214, 3.5, None),
    ('8 FAF 2.241UNIT 245 6.16 6.16 0.37 6.53 SV', 6.16, 2.241, 2.75, None),
    ('1 CHANNEL MAINTENANCE FEE 2 / UNIT MYR 71.007 1.0000 142.00 6.00 8.52 150.52 SST-SV', 142.0, 2.0, 71.0, None),
    ('5 | THC 11.863UNIT 16.50Y 195.74 V 195.74 11.74 207.48 SV', 195.74, 11.863, 16.5, None),
    ('8 | VGMKEY IN CHARGES 11.863UNIT 5.00Y 59,31 59.31 3.56. » 62.87 SV', 59.31, 11.863, 5.0, None),
    ('5 VGMKEY IN CHARGES 10.978UNIT 6.00Y . 65.87 65.87 2.58 . 45.64 SV', 65.87, 0.978, 67.35, (10.978, 6.0)),
    # the quantity printed with its decimal point lost ("125500 M3r" = 12.5500 m³; "073" = 0.73 m³)
    ('1 OCEAN FREIGHT (LOCAL) 125500 M3r MYR 180.00 4.0000 2,259.00 0.00 0.00 2,259.00 SSTNA', 2259.0, 125500.0, None, (12.55, 180.0)),
    ('Additional For 12.73m3 | 073 |. 9.00 Y 6,57)', 6.57, 1.0, 6.57, (0.73, 9.0)),
    # nothing proved: a small price divides any amount ("S12.00" is 612.00), a printed quantity that is not 1, a
    # 3-decimal quantity that contradicts the printed one, a container size is not a price, "$70.00" is 570.00
    ('*PORT CHARGES 1.0000 RM 61200 1 000080 S12.00 SV 6% 3672 648 72', 612.0, 1.0, 612.0, None),
    ('8 STUFFING FEE ON40:HC 606 UNIT MYR 55000 1.0000 5,500.00 600 33000 5,830,00 SST-SV', 5500.0, 606.0, None, None),
    ('1 STORAGE CHARGES - 9TH MONTH 52.610UNIT 6.90 327,12 327.12 1963 346.75 SV', 327.12, 52.61, 6.9, None),
    ("Forwarding chargers 40'HC 110.00 6 40'HC 660.00 130.00 12 40'HC 1,560.00 210.00 6 40'HC 1,260.00", 1500.0, 1.0, 1500.0, None),
    ('5 DEPOT GATE CHARGES 7 10% UNT MYR 4.0000 $70.00 6.00 34,20 604.20 SST-SV', 570.0, 1.0, 570.0, None),
    ("THC 20'GP 385.00 6 20'GP 2,310.00 20'GP - 275.00 6 20'GP 1,650.00", 2310.0, 1.0, 2310.0, (6.0, 385.0)),
]
for raw, net, q, p, want in CASES:
    fee = {'rawText': raw, 'netRM': net, 'quantity': q, 'unitPrice': p}
    changed = m.fix_fee(fee)
    got = (fee['quantity'], fee['unitPrice']) if changed else None
    check(raw[:40], got == want if want else not changed, (got, want))
    if changed:
        check('changed line says so: ' + raw[:30], any('re-read from the line' in w for w in fee.get('warnings') or []) and fee.get('netRM') == net)

# the unit price printed is the amount itself (price = sub-total = total) while 2 × 234.96 ≠ 469.91: the quantity is 1
fee = {'rawText': '1 © DISBURSEMENT (POB) : LOCAL CHARGES - 2.000UNIT ~ 469.91 469.91: 469.91 0.00 469.91', 'netRM': 469.91, 'quantity': 2.0, 'unitPrice': 234.96}
check('price printed = amount → quantity 1', m.fix_fee(fee) and (fee['quantity'], fee['unitPrice']) == (1.0, 469.91), fee)
fee = {'rawText': '2. LCL SERVICE CHARGES 8.155UNIT 203.87 203.87 0.00 203.87', 'netRM': 203.87, 'quantity': 8.155, 'unitPrice': 25.0}
check('a quantity that gives the amount exactly stays', not m.fix_fee(fee) and fee['quantity'] == 8.155)
# "1 × the amount" with the shipment's chargeable W/M printed on the line (the unit price itself lost)
fee = {'rawText': 'FREIGHT RATE SURCHARGE MYR 1.5 WIM 1.00 16.50 0.99', 'netRM': 16.5, 'quantity': 1.0, 'unitPrice': 16.5}
check('chargeable W/M on the line → quantity × price', m.fix_fee(fee, {1.5}) and (fee['quantity'], fee['unitPrice']) == (1.5, 11.0), fee)
fee = {'rawText': 'CMC MYR 4. W/M 1.00, 1.00 0.06', 'netRM': 1.0, 'quantity': 1.0, 'unitPrice': 1.0}
check('a W/M that is not the shipment measure changes nothing', not m.fix_fee(fee, {1.5}))
inv = {'shipmentMeasurements': {'shipmentVolumeM3': 2.36}, 'fees': [
    {'rawText': 'TERMINAL HANDLING CHARGES MYR 1.5 W/M 29.00 43.50 2.61', 'quantity': 1.5, 'unitPrice': 29.0, 'netRM': 43.5},
    {'rawText': 'DOMESTIC FREIGHT - LCL MYR 1.5. WM 186.00 279.00 16.74', 'quantity': 1.5, 'unitPrice': 186.0, 'netRM': 279.0},
    {'rawText': 'RATE RESTORATION MYR 2 UNIT 23.00 46.00', 'quantity': 2.0, 'unitPrice': 23.0, 'netRM': 46.0}]}
check('shipment measures: the header and a W/M two lines prove', m.measures_of(inv) == {2.36, 1.5}, m.measures_of(inv))

res = {'invoices': [{'fees': [{'rawText': CASES[0][0], 'netRM': 30.3, 'quantity': 0.0, 'unitPrice': None}, {'netRM': None, 'rawText': 'x'}, {'rawText': '', 'netRM': 5}]}]}
check('whole scan result', m.fix(res) == 1 and res['invoices'][0]['fees'][0]['quantity'] == 1.01)
check('nothing to do', m.fix({}) == 0 and m.fix({'invoices': [{'fees': []}]}) == 0)

sys.path.insert(0, '/home/claude/stubs')
try:
    import invoice_scanner as s
    for t, want in (('RE Cfakilivdite : 1y/2606/901', 'IV/2606/901'), ('Tax Invoice : IV/2606/901', 'IV/2606/901'), ('x lV/2608/902', 'IV/2608/902')):
        check('CLS number ' + t, s.detect_invoice_ref([t], 'CLS')[0] == want, s.detect_invoice_ref([t], 'CLS'))
    check('not for another supplier', s.detect_invoice_ref(['1y/2606/901'], 'FM')[0] != 'IV/2606/901')
    check('Unimaju number unchanged', s.detect_invoice_ref(['IVL-2602/903'], 'UNIMAJU')[0] == 'IVL-2602/903')
    src = (ROOT / 'backend' / 'invoice_scanner.py').read_text(encoding='utf-8')
    check("first read is straightened when clearly turned", "if abs(angle)>=0.6:image,skew=turned,angle" in src)
    # fee names: words OCR ran together, the quantity column read into the name, charge codes OCR bends
    for t, want in (('LCLSERVICE CHARGES', 'LCL SERVICE CHARGES'), ('LCLSERVICECHARGES', 'LCL SERVICE CHARGES'),
                    ('VGMKEY IN CHARGES i0.978UNIT', 'VGM KEY IN CHARGES'), ('FORWARDING CHARGE LOOOUNIT', 'FORWARDING CHARGE'),
                    ('HANDLINGCHARGES', 'HANDLING CHARGES'), ('PORTKLANG', 'PORT KLANG'), ('STORAGECHARGES', 'STORAGE CHARGES'),
                    ('CHANNEL MAINTENANCE FEE 2 / UNIT', 'CHANNEL MAINTENANCE FEE'), ('B/L FEE 1 SET', 'B/L FEE'),
                    ('DISBURSEMENT (POB).: LOCAL CHARGES - LOO', 'DISBURSEMENT (POB).: LOCAL CHARGES'),
                    ('RAF', 'FAF'), ('EOI FEE', 'EDI FEE'),
                    # never split or changed: real words and names
                    ('SURCHARGES', 'SURCHARGES'), ('WESTPORTS', 'WESTPORTS'), ('BOILERMECH,SUBANG', 'BOILERMECH,SUBANG'),
                    ('OVERTIME', 'OVERTIME'), ('UNSTUFFING', 'UNSTUFFING'), ('KEYIN', 'KEYIN'), ('RAFFLE', 'RAFFLE'),
                    ('TRANSPORTATION CHARGES - 10 TON LORRY', 'TRANSPORTATION CHARGES - 10 TON LORRY'), ('HAULAGE 20FT', 'HAULAGE 20FT'),
                    ('TRANSPORTATION CHARGES - 1 TON FROM PORT KLANG TO BOILERMECH,SUBANG', 'TRANSPORTATION CHARGES - 1 TON FROM PORT KLANG TO BOILERMECH,SUBANG')):
        check('fee name ' + t, s.polish_ocr_fee_label(t) == want, s.polish_ocr_fee_label(t))
except ImportError as exc:      # PyMuPDF missing: the scanner itself cannot load here
    print('scanner checks skipped:', exc)
# a totals row whose label a stamp smudged: proved by sub-total twice + tax at a real rate, below the charge rows
import ocr_rows  # noqa: E402
rows = ['1 VGM KEY IN CHARGES 2.477UNIT 6.00 14.86 14.86 0.89 15.75 SV', '2 TRANSPORTATION CHARGES 1.000UNIT 500.00 500.00 500.00 30.00 530.00 SV']
check('smudged totals row below the charges', 514.86 in ocr_rows.printed_totals(rows + ['SRO PHL GE . 514.86 514.86 30.89 545.75']), ocr_rows.printed_totals(rows + ['SRO PHL GE . 514.86 514.86 30.89 545.75']))
check('not above the charge rows', 514.86 not in ocr_rows.printed_totals(['514.86 514.86 30.89 545.75'] + rows))
check('not a trip row with real words', 350.0 not in ocr_rows.printed_totals(rows[:1] + ['PORT KLANG - SUBANG 350.00 350.00 21.00 371.00']))
check('not one charge row\'s own figures', 45.0 not in ocr_rows.printed_totals(rows + ['45.00 45.00 2.70 47.70']))
check('not without a real tax rate', 514.86 not in ocr_rows.printed_totals(rows + ['514.86 514.86 3.00 517.86']))
bent = ['7 TRANSPORTATION CHARGES - 10 TON LORRY 1.000UNIT —-_ 5500.00 500.00 500.00 30.00 530.00 SV', rows[0]]
check('one misread figure on a row does not hide the total', 514.86 in ocr_rows.printed_totals(bent + ['514.86 514.86 30.89 545.75']), ocr_rows.printed_totals(bent + ['514.86 514.86 30.89 545.75']))
notes = rows + ['SRO PHL GE . 514.86 514.86 30.89 545.75', '1. All cheques should be crossed and made payable to the company']
check('numbered notes under the table are not charge rows', 514.86 in ocr_rows.printed_totals(notes), ocr_rows.printed_totals(notes))
# a date printed whole on its line versus one pieced together from a bent reading
import page_reread  # noqa: E402
check('date printed whole', page_reread._printed_whole('11/02/2026', 'DATE 11/02/2026') and page_reread._printed_whole('12/12/2026', 'INVOICE DATE/TIME: 12-DEC-26'))
check('date pieced together', not page_reread._printed_whole('21/02/2026', 'DATE 21102/2026'))
from collections import Counter  # noqa: E402
got = page_reread.number_settles_date('UNIMAJU', 'IVL-2609/904', '24/03/2026', Counter({'24/03/2026': 1, '24/09/2026': 0.5}), Counter())
check('one reading against the number: the reading the number agrees with', got and got[0] == '24/09/2026', got)
# a row number read as a letter on a priced row
try:
    p = s.parse_page(1, 'UNIMAJU LOGISTICS SDN BHD\nINVOICE NO IVL-2602/905\n4. DOCUMENTATION FEES 1 SET MYR 35.00 1.0000 35.00 6.00 2.10 37.10 SST-SV\nS. BL FEE 1 SET MYR 260.00 1.0000 260.00 6.00 15.60 275.60 SST-SV\n', 'test')
    check('row 5 read as "S." is still a row', any('B/L' in str(f.get('description')) or 'BL FEE' in str(f.get('description')) for f in p.get('fees') or []), [f.get('description') for f in p.get('fees') or []])
except NameError:
    pass
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('every scan goes through the quantity check', 'invoice_qty_price.fix(scan_result)' in srv)
print(f'V1C28 INVOICE LINE TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
