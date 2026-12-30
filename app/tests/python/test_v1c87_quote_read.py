"""1C87 · Quote records — every kind of supplier quotation read accurately: the server's own reading of the text (no AI),
the AI reading's new fields, and the checks against the supplier's own total. Fees a quotation states without a line of
their own are read too: included / free, prices that include other fees, charges in the notes and terms, what is not
included, percentages, quantities ("2 x 40HC"), a price column per container size, options, discounts and lump sums.
Synthetic names, places and numbers only."""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
import ai_quote_read as A  # noqa: E402
import quote_changes as QC  # noqa: E402
import quote_records as Q  # noqa: E402
import quote_text_read as T  # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:700])


def doc(*rows, ocr=False, body=''):
    """rows: (y, [(text, x0, x1), …]) on one page"""
    return {'body': body, 'pages': [{'page': 1, 'ocr': ocr, 'lines': [{'y': y, 'cells': [{'t': t, 'x0': a, 'x1': b} for t, a, b in cells]} for y, cells in rows]}]}


def rec_of(d):
    return A.reconcile(A.record_from(T.reading(d)))


def line(rec, word):
    return next((l for l in rec['lines'] if l['type'].lower() == word.lower()), None) or next((l for l in rec['lines'] if word.lower() in l['type'].lower()), None)


# ── 1 · a forwarder's table under headings, totals before SST / SST / total, SST on the local charges only ──
d1 = doc((50, [('EXAMPLE FORWARDING SDN BHD', 50, 260), ('QUOTATION', 500, 548)]), (60, [('No: QT-EX-0001', 490, 548)]),
         (68, [('No. 1, Jalan Contoh, Example Town', 50, 240), ('Date: 02/12/2026', 490, 548)]),
         (95, [('LCL Export — Door to Door: Example Site → Example Plant (via Example Port A / Example Port B)', 50, 450)]),
         (105, [('Cargo: 3 packages, 2,150 kg, 4.20 CBM. Project: PB1234.', 50, 280)]),
         (130, [('A. Origin charges — Example Port A', 50, 210)]),
         (150, [('No', 55, 66), ('Description', 85, 132), ('Rate (RM)', 325, 365), ('Unit', 398, 414), ('Remarks', 484, 521)]),
         (165, [('1', 70, 75), ('Terminal handling charges (THC)', 85, 220), ('38.00', 325, 351), ('per W/M', 398, 430), ('min 1 W/M', 484, 525)]),
         (181, [('2', 70, 75), ('Bill of lading fee', 85, 150), ('85.00', 325, 351), ('per B/L', 398, 425)]),
         (200, [('B. Ocean freight', 50, 121)]),
         (220, [('No', 55, 66), ('Description', 85, 132), ('Rate (RM)', 325, 365), ('Unit', 398, 414), ('Remarks', 484, 521)]),
         (236, [('3', 70, 75), ('Ocean freight Example Port A to Example Port B', 85, 268), ('95.00', 325, 351), ('per W/M', 398, 430)]),
         (255, [('C. Charges if applicable (not included in the total)', 50, 269)]),
         (275, [('No', 55, 66), ('Description', 85, 132), ('Rate (RM)', 325, 365), ('Unit', 398, 414), ('Remarks', 484, 521)]),
         (290, [('4', 70, 80), ('Storage after 5 free days', 85, 185), ('5.00', 325, 342), ('per W/M per day', 398, 460), ('if incurred', 484, 520)]),
         (320, [('Total before SST', 280, 345), ('643.60', 509, 542)]),
         (335, [('SST 8% (on local charges A only — freight not taxable)', 280, 470), ('19.57', 516, 542)]),
         (350, [('TOTAL (RM)', 280, 330), ('663.17', 509, 542)]),
         (370, [('Validity: rates valid until 31 December 2026. Payment: 30 days.', 50, 290)]))
r1 = rec_of(d1)
check('1 · supplier, quotation no., date, validity, payment, project', (r1['supplier'], r1['quoteRef'], r1['quoteDate'], r1['validUntil'], r1.get('payment'), r1.get('project'))
      == ('Example Forwarding Sdn Bhd', 'QT-EX-0001', '2026-12-02', '2026-12-31', '30 days', 'PB1234'), r1)
check('1 · mode, direction, term, route and ports', (r1['mode'], r1['direction'], r1.get('term'), r1['origin'], r1['destination'], r1.get('pol'), r1.get('pod'))
      == ('LCL', 'Export', 'Door to door', 'Example Site', 'Example Plant', 'Example Port A', 'Example Port B'), r1)
check('1 · the cargo quoted', r1['cargo'] == {'pkgs': '3 packages', 'kg': 2150.0, 'cbm': 4.2}, r1['cargo'])
check('1 · fees under their headings, the row number left out', [(l['section'], l['type']) for l in r1['lines'][:3]] ==
      [('Origin charges — Example Port A', 'Terminal handling charges (THC)'), ('Origin charges — Example Port A', 'Bill of lading fee'), ('Ocean freight', 'Ocean freight Example Port A to Example Port B')],
      [(l.get('section'), l['type']) for l in r1['lines']])
check('1 · per W/M, per B/L; "min 1 W/M" is the rate once', line(r1, 'THC')['uom'] == 'W/M' and line(r1, 'THC')['min'] == 38.0 and line(r1, 'lading')['uom'] == 'BL', line(r1, 'THC'))
check('1 · a heading "if applicable": its fees only if incurred', line(r1, 'storage')['cond'] == 'if', line(r1, 'storage'))
check('1 · SST on local charges A only', line(r1, 'THC').get('sst') and line(r1, 'lading').get('sst') and not line(r1, 'ocean').get('sst'), r1['lines'])
check('1 · the printed totals, and the fees add up to them', r1['quotedTotal'] == {'before': 643.6, 'sst': 19.57, 'total': 663.17} and r1['check']['ok'], (r1['quotedTotal'], r1['check']))

# ── 2 · an all-in rate with what it includes; what is not included; "Total: … not subject to SST"; validity in days ──
d2 = doc((50, [('SAMPLE LOGISTICS SDN BHD', 50, 236), ('Ref: SL/Q/0002', 496, 548)]), (60, [('Date: 05/12/2026', 490, 548)]),
         (100, [("We quote our door-to-door rate for 1 x 40'HC from Example Port A (CY) to Example Plant:", 50, 504)]),
         (120, [('No', 55, 66), ('Description', 75, 123), ('Rate (RM)', 180, 218), ('Unit', 227, 243), ('Remarks', 280, 317)]),
         (140, [('1', 61, 66), ('Door-to-door all-in rate', 75, 162), ('4,850.00', 183, 217), ('per', 227, 239), ('inclusive of ocean freight, THC at both ends, B/L fee,', 280, 516)]),
         (149, [("(1 x 40'HC)", 75, 119), ('container', 227, 262), ('D/O fee and haulage to site', 280, 481)]),
         (165, [('2', 61, 66), ('Lift on / lift off at site', 75, 152), ('350.00', 180, 206), ('per container', 227, 280), ('if required', 290, 330)]),
         (190, [('Total: RM 4,850.00 (international freight — not subject to SST)', 50, 289)]),
         (203, [('Excluding: import duty & taxes, inspection fees, port storage and demurrage.', 50, 345)]),
         (215, [('Validity: 30 days from the date of this quotation.', 50, 230)]))
r2 = rec_of(d2)
allin = line(r2, 'all-in')
check('2 · the all-in rate: per container (unit on the next line), its inclusions', allin['uom'] == 'CONT' and allin.get('incl') == ['Ocean freight', 'THC at both ends', 'B/L fee', 'D/O fee', 'Haulage to site'], allin)
check('2 · what is not included', r2.get('excludes') == ['Import duty & taxes', 'Inspection fees', 'Port storage', 'Demurrage'], r2.get('excludes'))
check('2 · no SST; validity 30 days from the quotation date', r2['sstPercent'] == 0 and r2['validUntil'] == '2027-01-04' and r2['check']['ok'], (r2['sstPercent'], r2['validUntil'], r2['check']))
check('2 · route from "from … (CY) to …"', (r2['origin'], r2['destination'], r2['mode']) == ('Example Port A', 'Example Plant', 'FCL'), (r2['origin'], r2['destination'], r2['mode']))

# ── 3 · a haulier's letter: rates as text, included words, waiting time after free hours, escort at cost ──
d3 = doc((50, [('EXAMPLE HAULAGE ENTERPRISE', 50, 262), ('Date: 08/12/2026', 490, 548)]), (58, [('Our ref: EH-0003', 490, 548)]),
         (100, [('RE: TRANSPORT FROM EXAMPLE SITE TO EXAMPLE PORT A', 50, 306)]),
         (125, [('• 10-wheeler lorry (20 tonnes): RM 1,850.00 per trip', 54, 250)]), (134, [('• 40ft flatbed trailer: RM 2,650.00 per trip', 54, 209)]),
         (150, [('Our rates include toll and diesel. Waiting time: the first 3 hours are free, thereafter RM 80.00 per hour. Police escort, if required, will', 50, 547)]),
         (159, [('be charged at cost.', 50, 122)]), (172, [('The above rates are valid until 15/01/2027. Payment term: 30 days.', 50, 306)]))
r3 = rec_of(d3)
check('3 · the two lorries per trip', [(l['type'], l['rate'], l['uom']) for l in r3['lines'][:2]] == [('10-wheeler lorry (20 tonnes)', 1850.0, 'TRIP'), ('40ft flatbed trailer', 2650.0, 'TRIP')], r3['lines'])
check('3 · toll and diesel: included', [l['type'] for l in r3['lines'] if l.get('cond') == 'incl'] == ['Toll', 'Diesel'], r3['lines'])
w = line(r3, 'waiting')
check('3 · waiting time: per hour, only if incurred, from the terms', w and (w['rate'], w['uom'], w.get('cond'), w.get('from')) == (80.0, 'HOUR', 'if', 'terms'), w)
check('3 · police escort (a sentence wrapped onto the next line): at cost', (line(r3, 'escort') or {}).get('cond') == 'cost', r3['lines'])
check('3 · a lorry quotation: land, domestic; route from the letter', (r3['mode'], r3['direction'], r3['origin'], r3['destination']) == ('Land', 'Domestic', 'Example Site', 'Example Port A'), r3)

# ── 4 · FCL in US dollars: quantities, a percentage, the exchange rate, at cost; SST on the local charges ──
d4 = doc((50, [('SAMPLE FREIGHT LINES SDN BHD', 50, 264), ('QUOTATION No: SFL-IMP-0004', 440, 548)]), (60, [('Date: 10/12/2026', 490, 548)]),
         (90, [('FCL import, 2 x 40HC, Sample Origin Port → Example Port A. Term: FOB Sample Origin Port.', 50, 407)]),
         (110, [('Origin charges (USD)', 50, 144)]),
         (130, [('Description', 54, 101), ('Rate', 214, 233), ('Unit', 311, 328), ('Qty', 414, 428), ('Amount', 455, 488)]),
         (146, [('Origin THC', 54, 97), ('USD 180.00', 214, 261), ('per container', 311, 361), ('x 2', 414, 425), ('USD 360.00', 455, 502)]),
         (184, [('Ocean freight (USD)', 50, 138)]),
         (204, [('Description', 54, 101), ('Rate', 296, 314), ('Unit', 370, 386), ('Qty', 450, 464), ('Amount', 478, 510)]),
         (220, [('Ocean freight Sample Origin Port to Example Port A', 54, 252), ('USD 1,450.00', 296, 350), ('per 40HC', 370, 407), ('x 2', 450, 461), ('USD 2,900.00', 478, 532)]),
         (235, [('BAF (bunker adjustment factor)', 54, 174), ('12%', 296, 313), ('of ocean freight', 370, 429), ('USD 348.00', 478, 525)]),
         (258, [('Destination charges (MYR)', 50, 168)]),
         (277, [('Description', 54, 101), ('Rate', 238, 256), ('Unit', 321, 338), ('Qty', 418, 432), ('Amount', 457, 489)]),
         (293, [('Terminal handling charges', 54, 155), ('RM 650.00', 238, 280), ('per container', 321, 372), ('x 2', 418, 430), ('RM 1,300.00', 457, 506)]),
         (324, [('Port charges (storage, etc.)', 54, 159), ('at cost', 238, 263)]),
         (360, [('Cargo insurance: 0.35% of the invoice value (optional, not included).', 50, 310)]),
         (373, [('Exchange rate used: USD 1.00 = RM 4.40. USD charges RM 15,875.20 + local charges RM 1,300.00 + SST 8% on the local', 50, 523)]),
         (382, [('charges RM 104.00', 50, 124)]),
         (395, [('GRAND TOTAL: RM 17,279.20', 50, 170)]))
r4 = rec_of(d4)
check('4 · per-container fees for two, in US dollars at 4.40', (line(r4, 'origin thc')['qty'], line(r4, 'origin thc')['currency'], line(r4, 'origin thc')['fx']) == (2.0, 'USD', 4.4), line(r4, 'origin thc'))
baf = line(r4, 'BAF')
check('4 · BAF 12% of the ocean freight', (baf['rate'], baf['uom'], baf.get('pctOf')) == (12.0, '%', 'freight'), baf)
check('4 · port charges at cost; insurance a percentage of the value, only if wanted', line(r4, 'port charges')['cond'] == 'cost' and (line(r4, 'insurance').get('pctOf'), line(r4, 'insurance').get('cond')) == ('value', 'if'), r4['lines'])
check('4 · import (said before the tables, not "Export" of a fee name), the term', (r4['direction'], r4.get('term')) == ('Import', 'FOB Sample Origin Port'), (r4['direction'], r4.get('term')))
check('4 · SST printed in the sum line; the total adds up', r4['quotedTotal'].get('sst') == 104.0 and r4['check']['ok'], (r4['quotedTotal'], r4['check']))

# ── 5 · a customs agent, bilingual; items with SST; at cost, as per receipt, TBA; "a + SST = total" ──
d5 = doc((50, [('SAMPLE CUSTOMS AGENCY', 50, 227), ('SEBUT HARGA / QUOTATION', 445, 548)]), (60, [('No: SCA-Q-0005', 499, 548)]),
         (68, [('Pejabat Contoh, Example Port A', 50, 156), ('Tarikh / Date: 12/12/2026', 464, 548)]),
         (112, [('Bil / No', 54, 84), ('Perkara / Item', 110, 167), ('Caj / Charge', 417, 468)]),
         (128, [('1', 96, 101), ('Customs clearance — import declaration (Borang K1)', 110, 315), ('RM 250.00 / set', 417, 478)]),
         (144, [('2', 96, 101), ('Permit application — permit fee', 110, 287), ('At cost', 417, 444)]),
         (160, [('3', 96, 101), ('Handling charges', 110, 178), ('RM 150.00 / shipment', 417, 502)]),
         (176, [('4', 96, 101), ('Port charges & storage', 110, 199), ('As per official receipt', 417, 497)]),
         (192, [('5', 96, 101), ('Import duty & sales tax', 110, 198), ('To be advised (TBA)', 417, 495)]),
         (210, [('SST 8% dikenakan atas caj perkhidmatan (service charges: items 1, 3).', 50, 351)]),
         (225, [('Jumlah anggaran / Estimated total (excluding charges at cost): RM 400.00 + SST 8% RM 32.00 = RM', 50, 530)]),
         (234, [('432.00', 50, 75)]), (248, [('Sah sehingga / Valid until: 31/01/2027.', 50, 196)]))
r5 = rec_of(d5)
check('5 · bilingual columns: the charge column with its unit', [(l['rate'], l['uom'], l.get('cond', '')) for l in r5['lines']] ==
      [(250.0, 'SET', ''), (None, 'SET', 'cost'), (150.0, 'SHPT', ''), (None, 'SHPT', 'cost'), (None, 'SHPT', 'tba')], r5['lines'])
check('5 · SST on items 1 and 3 only', [bool(l.get('sst')) for l in r5['lines']] == [True, False, True, False, False], r5['lines'])
check('5 · "RM 400.00 + SST 8% RM 32.00 = RM 432.00" (wrapped)', r5['quotedTotal'] == {'before': 400.0, 'sst': 32.0, 'total': 432.0} and r5['check']['ok'], r5['quotedTotal'])
check('5 · Malay validity', r5['validUntil'] == '2027-01-31', r5['validUntil'])

# ── 6 · options; a total for option A ──
d6 = doc((50, [('EXAMPLE HAULAGE ENTERPRISE', 50, 262), ('Quotation EH-Q-0006', 475, 548)]), (60, [('12/12/2026', 510, 548)]),
         (90, [('Delivery Example Site → Example Plant, 1 trip.', 50, 229)]),
         (110, [('Description', 126, 173), ('Rate (RM)', 370, 411), ('Unit', 453, 470)]),
         (126, [('Option A', 54, 87), ('Normal lorry (3 ton)', 126, 200), ('380.00', 370, 397), ('per trip', 453, 480)]),
         (142, [('Option B', 54, 88), ('Tailgate lorry (3 ton)', 126, 202), ('480.00', 370, 397), ('per trip', 453, 480)]),
         (158, [('Manpower for unloading (2 workers)', 126, 264), ('150.00', 370, 397), ('per shipment', 453, 503)]),
         (177, [('Total (based on Option A): RM 530.00', 50, 201)]), (190, [('Validity: 14 days.', 50, 113)]))
r6 = rec_of(d6)
check('6 · option B is the alternative; the option kept in the note', not line(r6, 'normal').get('alt') and line(r6, 'tailgate').get('alt') and line(r6, 'tailgate')['note'] == 'Option B', r6['lines'])
check('6 · the total adds up; validity 14 days', r6['check']['ok'] and r6['validUntil'] == '2026-12-26', (r6['check'], r6['validUntil']))

# ── 7 · charges hidden in the terms; a numbered terms list; "Rates exclude …" ──
d7 = doc((50, [('SAMPLE SHIPPING LINES SDN BHD', 50, 269), ('Quotation: SSL-EXP-0007', 468, 548)]), (60, [('Date: 13/12/2026', 490, 548)]),
         (90, [('FCL export 1 x 20GP, Example Port A → Example Port C.', 50, 268)]),
         (110, [('No', 54, 66), ('Description', 104, 151), ('Rate (RM)', 295, 335), ('Unit', 412, 429)]),
         (126, [('1', 89, 94), ('Ocean freight', 104, 155), ('3,200.00', 368, 402), ('per 20GP', 412, 449)]),
         (142, [('2', 89, 94), ('Origin THC', 104, 147), ('420.00', 295, 322), ('per container', 412, 462)]),
         (190, [('Total: RM 3,620.00 (SST not applicable)', 50, 204)]), (205, [('Validity: until 15/01/2027.', 50, 144)]),
         (224, [('Terms & conditions', 50, 136)]),
         (237, [('1. Free storage of 3 days at the destination port; thereafter RM 45.00 per container per day.', 53, 401)]),
         (246, [('2. Container detention: 7 days free; thereafter RM 60.00 per container per day.', 53, 352)]),
         (255, [('3. An overweight surcharge of RM 300.00 per container applies to cargo above 21 tonnes.', 53, 396)]),
         (264, [('4. Re-delivery will be charged at RM 250.00 per trip.', 53, 252)]),
         (273, [('5. Rates exclude customs duties and inspection charges.', 53, 270)]))
r7 = rec_of(d7)
terms = [(l['type'], l['rate'], l['uom'], l.get('cond'), l.get('from')) for l in r7['lines'] if l.get('from') == 'terms']
check('7 · four charges found in the terms: if incurred, per container / per trip', terms == [('Free storage of 3 days at the destination port', 45.0, 'CONT', 'if', 'terms'),
      ('Container detention', 60.0, 'CONT', 'if', 'terms'), ('Overweight surcharge', 300.0, 'CONT', 'if', 'terms'), ('Re-delivery', 250.0, 'TRIP', 'if', 'terms')], terms)
check('7 · not counted in the total; excludes read', r7['check']['ok'] and r7.get('excludes') == ['Customs duties', 'Inspection charges'], (r7['check'], r7.get('excludes')))
check('7 · the terms kept as text', 'Re-delivery' in r7.get('terms', ''), r7.get('terms'))

# ── 8 · Malay prose: sehala, sejam, termasuk ──
d8 = doc((50, [('CONTOH PENGANGKUTAN', 50, 215), ('SEBUT HARGA', 494, 548)]), (60, [('Rujukan: CP-0008', 486, 548)]), (68, [('Tarikh: 14/12/2026', 486, 548)]),
         (119, [('1. Caj pengangkutan lori 10 tan dari Tapak Contoh ke Pelabuhan Contoh: RM 1,200.00 sehala (per trip)', 53, 447)]),
         (128, [('2. Upah memunggah (2 orang pekerja): RM 200.00', 53, 248)]), (137, [('3. Tol: termasuk dalam harga', 53, 164)]),
         (146, [('4. Caj menunggu selepas 2 jam: RM 50.00 sejam', 53, 242)]), (159, [('Jumlah: RM 1,400.00', 50, 134)]),
         (172, [('Sebut harga ini sah sehingga 28 Februari 2027.', 50, 231)]))
r8 = rec_of(d8)
check('8 · sehala is per trip, sejam per hour; waiting after 2 hours only if incurred; toll included', [(l['rate'], l['uom'], l.get('cond', '')) for l in r8['lines']] ==
      [(1200.0, 'TRIP', ''), (200.0, 'SHPT', ''), (None, 'SHPT', 'incl'), (50.0, 'HOUR', 'if')], r8['lines'])
check('8 · Malay header fields and date', (r8['quoteRef'], r8['quoteDate'], r8['validUntil'], r8['check']['ok']) == ('CP-0008', '2026-12-14', '2027-02-28', True), (r8['quoteRef'], r8['quoteDate'], r8['validUntil'], r8['check']))

# ── 9 · a price column for each container size; the size shipped is charged ──
d9 = doc((50, [('SAMPLE GLOBAL LINES SDN BHD', 50, 250), ('Ref: SGL-0009', 490, 548)]), (60, [('Date: 10/12/2026', 490, 548)]),
         (90, [('FCL import, 1 x 40HC, Example Port F to Example Port A.', 50, 300)]),
         (110, [('Charges', 54, 90), ("20'GP (RM)", 300, 345), ("40'HC (RM)", 420, 465)]),
         (126, [('Ocean freight', 54, 110), ('2,200.00', 300, 340), ('3,100.00', 420, 460)]),
         (142, [('Terminal handling charges', 54, 160), ('380.00', 300, 330), ('560.00', 420, 450)]),
         (170, [('Total for 1 x 40HC: RM 3,660.00 (no SST on these charges).', 50, 300)]))
r9 = rec_of(d9)
check('9 · one fee per size: the 40HC charged, the 20GP the alternative', [(l['type'], l['rate'], bool(l.get('alt'))) for l in r9['lines']] ==
      [('Ocean freight (20GP)', 2200.0, True), ('Ocean freight (40HC)', 3100.0, False), ('Terminal handling charges (20GP)', 380.0, True), ('Terminal handling charges (40HC)', 560.0, False)], r9['lines'])
check('9 · adds up', r9['check']['ok'], r9['check'])

# ── 10 · qty / unit price / amount; S/N, Service Description, Total Price; a discount; "@ … x … =" ──
d10 = doc((50, [('SAMPLE HAULAGE & CRANE SDN BHD', 50, 300), ('Quotation No: SHC-0010', 440, 548)]), (60, [('Date: 16/12/2026', 490, 548)]),
          (110, [('S/N', 54, 66), ('Service Description', 90, 170), ('UOM', 250, 270), ('Qty', 300, 315), ('Unit Price', 350, 395), ('Total Price', 450, 495)]),
          (126, [('1', 58, 62), ('Low loader 40ft', 90, 160), ('trip', 250, 265), ('2', 305, 310), ('2,300.00', 355, 395), ('4,600.00', 455, 495)]),
          (142, [('2', 58, 62), ('Mobile crane 50T at site', 90, 190), ('day', 250, 265), ('1', 305, 310), ('3,500.00', 355, 395), ('3,500.00', 455, 495)]),
          (158, [('3', 58, 62), ('Special discount', 90, 160), ('lot', 250, 265), ('1', 305, 310), ('-600.00', 355, 395), ('-600.00', 455, 495)]),
          (180, [('Total Price: RM 7,500.00 (SST not applicable)', 50, 250)]))
r10 = rec_of(d10)
check('10 · quantity and unit price; the discount a minus rate', [(l['type'], l['rate'], l['uom'], l.get('qty')) for l in r10['lines']] ==
      [('Low loader 40ft', 2300.0, 'TRIP', 2.0), ('Mobile crane 50T at site', 3500.0, 'DAY', None), ('Special discount', -600.0, 'LOT', None)], r10['lines'])
check('10 · adds up with the discount', r10['check']['ok'], r10['check'])
d11 = doc((50, [('EXAMPLE PRIME HAULAGE', 50, 230), ('Quotation No: EPH-0011', 440, 548)]), (60, [('Date: 11/12/2026', 490, 548)]),
          (100, [('1) Prime mover with 40ft low loader @ RM 1,600.00 x 2 trips = RM 3,200.00', 50, 400)]),
          (110, [('2) Escort car @ RM 300.00 x 2 = RM 600.00', 50, 250)]), (120, [('3) Lifting permit (JPJ) - at cost', 50, 200)]),
          (135, [('Total: RM 3,800.00', 50, 150)]))
r11 = rec_of(d11)
check('11 · "@ rate x qty = amount" lines and "- at cost"', [(l['type'], l['rate'], l.get('qty'), l.get('cond', '')) for l in r11['lines']] ==
      [('Prime mover with 40ft low loader', 1600.0, 2.0, ''), ('Escort car', 300.0, 2.0, ''), ('Lifting permit (JPJ)', None, None, 'cost')] and r11['check']['ok'], r11['lines'])

# ── 12 · a lump sum; a scan (OCR) with the halves of rows apart and OCR numbers; an e-mail body ──
d12 = doc((50, [('EXAMPLE PROJECT LOGISTICS', 50, 230), ('Our Ref: EPL/LS/0012', 440, 548)]), (60, [('Date: 17 December 2026', 440, 548)]),
          (100, [('We are pleased to offer a lump sum price for the complete job: RM 28,500.00 excluding SST.', 50, 500)]),
          (110, [('SST 8%: RM 2,280.00. Total payable: RM 30,780.00', 50, 300)]), (125, [('Validity: until 28/02/2027.', 50, 200)]))
r12 = rec_of(d12)
check('12 · a lump sum: one fee, with SST', [(l['type'], l['rate'], l['uom'], bool(l.get('sst'))) for l in r12['lines']] == [('Lump sum price for the complete job', 28500.0, 'LOT', True)] and r12['check']['ok'],
      (r12['lines'], r12['quotedTotal'], r12['check']))
d13 = doc((30, [('EXAMPLE CONTAINER SERVICES', 25, 204)]), (73, [('“RM', 386, 402), ('Unt', 466, 480)]), (80, [('No', 30, 40), ('Description', 66, 107)]),
          (88, [('1.10000', 429, 457), ('per tp', 466, 489)]), (93, [('1', 55, 57), ('Haulage Example Site to Example Port A', 67, 222)]),
          (102, [('790 00', 392, 414), ('per container', 466, 509)]), (107, [('2', 52, 58), ('Terminal handling charge', 67, 150)]),
          (160, [('Subtotal', 329, 355), ('1 890 00', 533, 564)]), (176, [('SST 8%', 329, 355), ('151.20', 540, 562)]), (186, [('Total', 328, 345), ('2,041.20', 533, 566)]), ocr=True)
r13 = rec_of(d13)
check('13 · a skewed scan: prices back on their rows, "1.10000" is 1,100.00 and "790 00" 790.00', [(l['type'], l['rate'], l['uom']) for l in r13['lines']] ==
      [('Haulage Example Site to Example Port A', 1100.0, 'TRIP'), ('Terminal handling charge', 790.0, 'CONT')] and r13['check']['ok'], (r13['lines'], r13['check']))
d14 = doc(body='Hi,\n\nOur rates for your LCL shipment:\nSea freight (LCL): RM 120.00 per cbm (min 2 cbm)\nTHC: RM 15.00 per cbm\nDocumentation fee: RM 50.00 per set\n'
               'All charges are subject to 8% SST except sea freight. Rates valid till 15 Jan 2027.\n\nFrom: Example Person\nSent: Monday\nOld quote: RM 999.00 per cbm')
d14['pages'] = []
r14 = rec_of(d14)
check('14 · an e-mail: the latest message only; the SST sentence is not a fee', [(l['type'], l['rate'], l['uom']) for l in r14['lines']] ==
      [('Sea freight (LCL)', 120.0, 'CBM'), ('THC', 15.0, 'CBM'), ('Documentation fee', 50.0, 'SET')] and r14['validUntil'] == '2027-01-15', (r14['lines'], r14['validUntil']))
check('14 · SST on everything but the freight', [bool(l.get('sst')) for l in r14['lines']] == [False, True, True], r14['lines'])

# ── 15 · a letter of numbered fees: options under one fee, a total for each option, "as per request", W/M by
#         "whichever is higher", "subject to SST" on every fee, the supplier's name in the footer ──
d15 = doc((40, [('AD HOC QUOTATION', 232, 330)]), (52, [('DATE', 70, 92), (': 18 NOVEMBER 2026', 141, 230), ('REF NO. : SE', 319, 370)]),
          (60, [('ATT', 70, 86), (': MS EXAMPLE', 141, 200)]), (68, [('COMPANY', 70, 112), (': EXAMPLE BUYER SDN BHD', 141, 260)]),
          (76, [('RE', 70, 82), (': LCL EX EXAMPLE PORT A TO EXAMPLE PORT B', 141, 330)]), (84, [('TERM', 70, 92), (': DOOR TO DOOR', 141, 210)]),
          (100, [('Cargo Details: 1 case / 402 kgs / 0.37 cbm', 65, 250)]),
          (110, [('OCEAN FREIGHT + LOCAL CHARGES AT EXAMPLE PORT B (DOOR TO DOOR)', 65, 360)]),
          (120, [('1.', 83, 90), ('Ocean Freight', 101, 160), (': MYR 370.00 per cbm', 281, 370)]),
          (128, [('2.', 83, 90), ('LSS', 101, 118), (': MYR 52.00 per cbm', 281, 365)]),
          (136, [('**Valid from 1st to 30th Nov', 101, 220)]),
          (144, [('3.', 83, 90), ('BL Fee', 101, 130), (': MYR 50.00 per BL', 281, 360)]),
          (152, [('4.', 83, 90), ('Delivery Charges', 101, 175)]),
          (160, [('a.', 101, 108), ('Normal Truck', 119, 175), (': MYR 400.00 per trip', 281, 370)]),
          (168, [('b.', 101, 108), ('Tailgate Truck', 119, 180), (': MYR 600.00 per trip', 281, 370)]),
          (176, [('5.', 83, 90), ('Others', 101, 130), (': As per request', 281, 350)]),
          (184, [('Total : Normal truck – MYR 872.00 + SST 6% = MYR 924.32', 101, 400)]),
          (192, [('Tailgate truck – MYR 1072.00 + SST 6% = MYR 1,136.32', 128, 400)]),
          (205, [('TERMS AND CONDITIONS', 70, 180)]),
          (213, [('a)', 70, 78), ('Above rate subject to SST 6%', 85, 220)]),
          (221, [('b)', 70, 78), ('LCL Ocean freight is charged based on either cubic meter or metric ton whichever is higher.', 85, 500)]),
          (229, [('c)', 70, 78), ('All quoted rates exclude cargo insurance; you shall name Example Freight Sdn Bhd, its agents, as co-assured.', 85, 520)]),
          (300, [('EXAMPLE FREIGHT SDN BHD (123456-X)', 229, 380)]), (308, [('NO 1, JALAN CONTOH, 40000 EXAMPLE TOWN | TEL: +603.0000.0000', 87, 480)]))
r15 = rec_of(d15)
check('15 · the supplier from the footer, as the letter writes it; the validity from the quotation\'s year; the route',
      (r15['supplier'], r15['quoteDate'], r15['validUntil'], r15['origin'], r15['destination']) == ('Example Freight Sdn Bhd', '2026-11-18', '2026-11-30', 'Example Port A', 'Example Port B'),
      (r15['supplier'], r15['quoteDate'], r15['validUntil'], r15['origin'], r15['destination']))
check('15 · options under one fee are named with it; the later total names the alternative; "as per request" is to be advised',
      [(l['type'], l['rate'], l['uom'], bool(l.get('alt')), l.get('cond') or '') for l in r15['lines']] ==
      [('Ocean Freight', 370.0, 'W/M', False, ''), ('LSS', 52.0, 'W/M', False, ''), ('BL Fee', 50.0, 'BL', False, ''),
       ('Delivery Charges - Normal Truck', 400.0, 'TRIP', False, ''), ('Delivery Charges - Tailgate Truck', 600.0, 'TRIP', True, ''), ('Others', None, 'SHPT', False, 'tba')],
      [(l['type'], l['rate'], l['uom'], l.get('alt'), l.get('cond')) for l in r15['lines']])
check('15 · adds up to their first total: a minimum of one W/M, SST on every fee', r15['check']['ok'] and r15['check']['mine'] == 924.32
      and 'a minimum of one unit' in r15['check']['fixed'] and 'SST on every fee' in r15['check']['fixed'], r15['check'])

# ── 16 · an e-mail requote: its own table and totals (not the older quote below it), a packing-list picture with no
#         prices, the minimum and the remarks inside the fee names, the sender's company from the signature ──
d16 = {'kind': 'email', 'fromEmail': 'person@examplelogistic.com', 'senderCompany': 'EXAMPLELOGISTIC', 'pages': [], 'body': (
    'Dear Ms Example,\nPlease find below requote with removed crane lorry charges.\n'
    'QTA DATE: 19TH NOVEMBER 2026 // 23RD NOV 2026 (REQUOTE)\nCUSTOMER: Example Buyer Sdn. Bhd.\n'
    'POL/POD:\tEXAMPLE SITE DOOR - EXAMPLE PORT B (EXAMPLE PLANT (LCL)\nSHIPMENT TYPE: DOOR TO DOOR (LCL)\n'
    'NO\tITEM\tPER M3\tEST CHARGES BASED ON MIN 1M3\n'
    '1\tOcean freight (@ Min 1 M3) - EXAMPLE PORT B\tRM 270/M3/TON\tRM270.00\n'
    '2\tEmergency Bunker Surcharge (VALIDITY: UNTIL END NOVEMBER, SUBJECT TO CHANGE MONTHLY)\tRM 47/M3/TON\tRM47.00\n'
    '3\tBL FEE\tRM80/BL\tRM80.00\n'
    '4\tTRANSPORTATION CHARGES - NORMAL LORRY (DELIVERY TILL DOOR ONLY, EXCLUDE UNLOADING)\tRM 900/TRIP\tRM900.00\n'
    'TOTAL CHARGES (before SST)\tRM1,297.00\nTOTAL SST 6% (APPLY ON ITEM 3&4 ONLY)\tRM58.80\nTOTAL CHARGES (after SST)\tRM1,355.80\n'
    'Regards,\nEXAMPLE PERSON Manager\tExample Logistic Services Sdn Bhd (199700000000) (A Member of Example Holdings Berhad) No 1, Jalan Contoh\n'
    'From: Example Buyer <buyer@example.com>\nSent: 23/11/2026 09:54 AM\nSubject: Re: quotation\nKindly re-quote.\n'
    'From: EXAMPLE PERSON\n1\tOcean freight\tRM 270/M3/TON\tRM270.00\n5\tOPTION 2: LORRY CRANE\tRM1800/TRP\tRM1,800.00\nTOTAL CHARGES (after SST)\tRM2,309.80\n'),
    'sources': [{'name': 'image001.png', 'pages': [{'page': 1, 'ocr': True, 'lines': [
        {'y': 10, 'cells': [{'t': 'NO', 'x0': 10, 'x1': 30}, {'t': 'DESCRIPTION', 'x0': 60, 'x1': 160}, {'t': 'QTY', 'x0': 300, 'x1': 330}, {'t': 'WEIGHT', 'x0': 400, 'x1': 450}]},
        {'y': 22, 'cells': [{'t': '1', 'x0': 10, 'x1': 16}, {'t': 'PLATE 4FT X 4FT', 'x0': 60, 'x1': 160}, {'t': '6', 'x0': 300, 'x1': 306}, {'t': 'PCS', 'x0': 340, 'x1': 360}, {'t': '402', 'x0': 400, 'x1': 420}]},
        {'y': 34, 'cells': [{'t': 'SHIPPING MARK', 'x0': 10, 'x1': 120}]}, {'y': 46, 'cells': [{'t': 'EXAMPLE PLANT SDN BHD', 'x0': 10, 'x1': 200}]}]}]}]}
r16 = rec_of(d16)
check('16 · the requote\'s fees only — no packing-list rows, no option from the older quote; the minimum and the remarks out of the names',
      [(l['type'], l['rate'], l['uom'], l.get('min')) for l in r16['lines']] ==
      [('Ocean freight - EXAMPLE PORT B', 270.0, 'W/M', 270.0), ('Emergency Bunker Surcharge', 47.0, 'W/M', None), ('BL FEE', 80.0, 'BL', None),
       ('TRANSPORTATION CHARGES - NORMAL LORRY', 900.0, 'TRIP', None)] and 'UNTIL END NOVEMBER' in (line(r16, 'bunker').get('note') or ''),
      [(l['type'], l['rate'], l['uom'], l.get('min'), l.get('note')) for l in r16['lines']])
check('16 · adds up to the requote\'s total; the requote\'s date; valid to the end of that month; the sender\'s company; the route',
      (r16['check']['ok'], r16['check']['theirs'], r16['quoteDate'], r16['validUntil'], r16['supplier'], r16['origin'], r16['destination']) ==
      (True, 1355.8, '2026-11-23', '2026-11-30', 'Example Logistic Services Sdn Bhd', 'Example Site', 'Example Port B'),
      (r16['check'], r16['quoteDate'], r16['validUntil'], r16['supplier'], r16['origin'], r16['destination']))

# ── 17 · a picture of a table: a "Minimum Unit" column, headings between its rows, a ruled line read as "]", a note under
#         a heading, a percentage of an amount paid for the cargo, the delivery address under "Transportation to:" ──
d17 = doc((40, [('EXAMPLE CARGO SERVICES SDN BHD', 30, 250)]), (60, [('chargeable CBM', 30, 110), ('0.82', 200, 220)]), (70, [('Round up CBM', 30, 100), ('1', 200, 205)]),
          (80, [('Item', 30, 50), ('Price', 200, 225), ('Minimum Unit', 260, 330), ('Remark', 360, 400), ('Sub-Amount', 440, 500)]),
          (90, [('Door to Port (MYR)', 30, 120)]),
          (100, [('Example Port A to Example Port B', 30, 190), ('305.00', 200, 230), ('305.00 per cbm', 260, 330), ('305.00', 440, 470)]),
          (110, [('above items subject to 6% GST', 30, 180)]), (120, [('Subtotal (MYR)', 360, 430), ('305.00', 440, 470)]),
          (130, [('Destination Charges (MYR)', 30, 160), (']', 300, 304)]),
          (140, [('Bill Of Lading', 30, 100), ('50.00', 200, 225), ('50.00 SET', 260, 310), ('50.00', 440, 465)]),
          (150, [('Solas Charges', 30, 100), ('2.00', 200, 220), ('2.00 M3/MT', 260, 320), ('2.00', 440, 460)]),
          (160, [('Fumigation Fees', 30, 110), ('40.00', 200, 225), ('200.00 M3/MT', 260, 330), ('If Wooden Packing', 360, 440)]),
          (170, [('Marine Insurance', 30, 110), ('per shipment', 200, 260), ('At cost', 270, 310), ('-', 440, 444)]),
          (180, [('Duty/Tax - Outlay (if any)', 30, 160), ('3% administration fee', 200, 300), ('-', 440, 444)]),
          (190, [('Transportation to:', 30, 120)]), (200, [('Example Plant Sdn Bhd,', 30, 140)]),
          (210, [('Lot 1, Block 2 Example Road,', 30, 180), ('2,500.00 per trip', 200, 290), ('2,500.00', 440, 485)]),
          (220, [('Example District,', 30, 110)]), (230, [('98000 Example Town.', 30, 130)]),
          (240, [('Subtotal (MYR)', 360, 430), ('2,552.00', 440, 485)]), (250, [('Total', 360, 390), ('2,857.00', 440, 485)]))
r17 = rec_of(d17)
check('17 · the minimum column: "50.00 SET" is the minimum, not 50 sets; the minimum of a W/M fee is kept',
      [(l['type'], l['rate'], l['uom'], l.get('min'), l.get('cond') or '') for l in r17['lines'][:4]] ==
      [('Example Port A to Example Port B', 305.0, 'CBM', 305.0, ''), ('Bill Of Lading', 50.0, 'SET', None, ''), ('Solas Charges', 2.0, 'W/M', 2.0, ''),
       ('Fumigation Fees', 40.0, 'W/M', 200.0, 'if')], [(l['type'], l['rate'], l['uom'], l.get('min'), l.get('cond')) for l in r17['lines']])
check('17 · the headings inside the table keep its columns; the note under a heading is not a fee\'s name',
      [l.get('section') for l in r17['lines']] == ['Door to Port'] + ['Destination Charges'] * 6 and not any('above' in l['type'].lower() for l in r17['lines']),
      [(l.get('section'), l['type']) for l in r17['lines']])
tr = line(r17, 'transportation')
check('17 · "Transportation to:" — the fee is the transport, the address its note', tr and tr['type'] == 'Transportation' and tr['rate'] == 2500.0 and tr['uom'] == 'TRIP'
      and tr['note'].startswith('To: Example Plant Sdn Bhd, Lot 1, Block 2 Example Road') and '98000 Example Town' in tr['note'], tr)
du = line(r17, 'outlay')
check('17 · "3% administration fee" on the duty / tax paid is of that amount, if any; insurance at cost',
      du and (du['rate'], du['uom'], du.get('pctOf'), du.get('cond')) == (3.0, '%', 'value', 'if') and line(r17, 'insurance').get('cond') == 'cost', (du, line(r17, 'insurance')))
check('17 · the cargo from "chargeable CBM"; adds up; the supplier at the top', r17['cargo'].get('cbm') == 0.82 and r17['check']['ok'] and r17['check']['mine'] == 2857.0
      and r17['supplier'] == 'Example Cargo Services Sdn Bhd', (r17['cargo'], r17['check'], r17['supplier']))

# ── 18 · an invoice-style quotation: the quotation no. (not the street no.), the trade term, a unit word wrapped onto the
#         next line, "Include …" under a fee, 0.00 at cost and 0.00 free, "(B) Incidental charges: (only when applicable)" ──
d18 = doc((40, [('SAMPLE FORWARDERS SDN BHD', 30, 200)]), (52, [('No. 12-3, Jalan Contoh', 30, 160), ('Quotation No.:', 336, 396), ('SF-0018', 402, 450)]),
          (60, [('Example Town', 30, 100), ('Date:', 336, 360), ('06/12/2026', 402, 450)]), (70, [('INCO Term:', 300, 350), ('DAP', 360, 380)]),
          (100, [('(A) Shipping Charges', 20, 120)]),
          (110, [('No', 25, 35), ('Description', 42, 100), ('Qty', 212, 230), ('UOM', 249, 270), ('Curr', 282, 300), ('Rate', 324, 345), ('Amount', 392, 425)]),
          (120, [('1 .', 22, 30), ('OCEAN FREIGHT (OVERSEAS)', 38, 160), ('2.0300', 209, 235), ('RT', 253, 263), ('MYR', 281, 300), ('100.00', 324, 350), ('203.00', 392, 420)]),
          (130, [('Include Local charges at POL such as custom clearance & transportation', 48, 330)]),
          (140, [('2 .', 22, 30), ('AGENCY FEE', 38, 90), ('1', 219, 223), ('SHIPME', 243, 275), ('MYR', 281, 300), ('130.00', 324, 350), ('130.00', 392, 420)]),
          (148, [('NT', 253, 263)]),
          (156, [('3 .', 22, 30), ('DISBURSEMENT - DUTY', 38, 130), ('1', 219, 223), ('MYR', 281, 300), ('0.00', 333, 350), ('0.00', 392, 410)]),
          (164, [('As per custom receipt', 48, 140)]),
          (172, [('4 .', 22, 30), ('DOCUMENT HANDLING', 38, 130), ('1', 219, 223), ('SET', 251, 268), ('MYR', 281, 300), ('0.00', 333, 350), ('0.00', 392, 410)]),
          (190, [('Total (MYR)', 300, 350), ('333.00', 392, 420)]),
          (210, [('(B) Incidental Charges: (Only Incur when Applicable)', 20, 260)]),
          (220, [('Description', 33, 90), ('Remarks', 216, 260), ('Curr', 362, 380), ('Amt', 402, 420), ('Unit', 436, 456)]),
          (230, [('1 Attendance to Examination', 26, 150), ('If applicable', 216, 270), ('MYR', 361, 380), ('100.00', 398, 425), ('per shipment', 436, 490)]),
          (240, [('Marine Insurance (Cargo Value +10%) x 0.3% OR', 33, 230)]),
          (245, [('2', 26, 30), ('If applicable', 216, 270), ('MYR', 361, 380), ('tba', 404, 420), ('per shipment', 436, 490)]),
          (250, [('MIN MYR 150.00/shipment', 33, 140)]),
          (260, [('3 Endorsement', 26, 100), ('as per receipt', 216, 280), ('MYR', 361, 380), ('10.00', 400, 425), ('per set', 436, 470)]),
          (280, [('Validity : End of the month of the quotation date.', 42, 280)]))
r18 = rec_of(d18)
check('18 · the quotation no., not the street no.; the date; the trade term; valid to the end of the month',
      (r18['quoteRef'], r18['quoteDate'], r18['term'], r18['validUntil']) == ('SF-0018', '2026-12-06', 'DAP', '2026-12-31'), (r18['quoteRef'], r18['quoteDate'], r18['term'], r18['validUntil']))
of, ag = line(r18, 'ocean freight'), line(r18, 'agency')
check('18 · "Include …" under the freight is what it includes; "SHIPME" / "NT" is the unit wrapped, not a note',
      of and of['uom'] == 'W/M' and of.get('incl') and 'Local charges at POL' in of['incl'][0] and ag and not ag.get('note') and ag['uom'] == 'SHPT', (of, ag))
check('18 · 0.00 "as per custom receipt" is at cost; 0.00 with nothing said is free', (line(r18, 'disbursement').get('rate'), line(r18, 'disbursement').get('cond'),
      line(r18, 'document handling').get('rate'), line(r18, 'document handling').get('cond')) == (None, 'cost', None, 'incl'), r18['lines'])
mi, en = line(r18, 'marine'), line(r18, 'endorsement')
check('18 · the incidental heading: each charge only if it applies; insurance 0.3% of the value, at least RM 150',
      mi and (mi['type'], mi['rate'], mi['uom'], mi.get('pctOf'), mi.get('min'), mi.get('cond')) == ('Marine Insurance', 0.3, '%', 'value', 150.0, 'if')
      and en and en.get('cond') == 'if' and line(r18, 'attendance').get('cond') == 'if' and en.get('section', '').startswith('Incidental Charges'), (mi, en))
check('18 · adds up to the total', r18['check']['ok'] and r18['check']['theirs'] == 333.0, r18['check'])

# ── 19 · the supplier's total to the cent: "SST on every fee but the freight" before a near match ──
raw19 = {'supplier': 'X', 'sstPercent': 6, 'cargo': {'cbm': 1}, 'quotedTotal': {'total': 1931.48}, 'lines': [
    {'description': 'Ocean freight', 'rate': 280, 'unit': 'W/M'}, {'description': 'Inland charges', 'rate': 1500, 'unit': 'SHPT', 'sst': True},
    {'description': 'THC rate increase', 'rate': 8, 'unit': 'W/M'}, {'description': 'Bill of lading', 'rate': 50, 'unit': 'BL', 'sst': True}]}
r19 = A.reconcile(A.record_from(raw19))
check('19 · RM 0.48 apart is an SST flag read wrong: the reading that adds up to the cent is kept', r19['check']['ok'] and r19['check']['diff'] == 0
      and [bool(l.get('sst')) for l in r19['lines']] == [False, True, True, True] and 'SST on every fee but the freight' in r19['check']['fixed'], r19['check'])

# ── 20 · names as names; a company named after "to door" is where the goods go; containers and trailers ──
check('20 · a name in capitals written as a name, codes kept', (T.name_case('EXAMPLE HAULAGE SDN BHD'), T.name_case('ABC GROUP SDN BHD'), T.name_case('CFS WAREHOUSE'),
      T.name_case('Example Co')) == ('Example Haulage Sdn Bhd', 'ABC Group Sdn Bhd', 'CFS Warehouse', 'Example Co'))
check('20 · a company in a sentence; not the one the goods go to', T._co_name('you shall name Example Freight Sdn Bhd, its agents') == 'Example Freight Sdn Bhd'
      and T._co_name('charges from door ABC to door Example Plant Sdn Bhd Example Town') == '')
check('20 · a container hauled is per container; a 40ft trailer per trip', (T._unit_from_desc("CONTAINER HAULAGE CHARGES TO EXAMPLE PORT -40'"),
      T._unit_from_desc('40ft flatbed trailer'), T._unit_from_desc('Lorry for the container to site')) == ('CONT', 'TRIP', 'TRIP'))

# ── 21 · a letter whose total names the fees it is for; a charge only in the remarks; "upon request" under an optional
#         heading; a route followed by "as follows" / "via"; a file with no price at all ──
d21 = doc((50, [('CONTOH LORI DAN KREN ENTERPRISE', 50, 280), ('Rujukan: CLK/SH/0021', 440, 548)]), (60, [('Tarikh: 17/12/2026', 470, 548)]),
          (90, [('Kami ingin mengemukakan sebut harga bagi kerja pengangkutan dari Kilang Contoh ke Tapak Contoh seperti berikut:', 50, 540)]),
          (105, [('1. Lori 3 tan: RM 450.00 sehala', 50, 220)]), (115, [('2. Lori 10 tan: RM 1,200.00 sehala', 50, 230)]),
          (125, [('3. Kren 25 tan: RM 1,800.00 sehari (minimum 4 jam)', 50, 300)]), (135, [('4. Caj menunggu: RM 50.00 sejam selepas 2 jam pertama', 50, 320)]),
          (150, [('Tol dan minyak termasuk dalam harga di atas.', 50, 260)]), (165, [('Jumlah (lori 10 tan + kren 25 tan): RM 3,000.00', 50, 300)]),
          (180, [('Remarks: escort charges will be billed separately at cost. Rates exclude permits and unloading.', 50, 520)]),
          (195, [('Sebut harga ini sah sehingga 31 Januari 2027.', 50, 280)]))
r21 = rec_of(d21)
check('21 · the total names its fees: the other lorry is an alternative; adds up', [(l['type'], bool(l.get('alt'))) for l in r21['lines'][:4]] ==
      [('Lorry 3 ton', True), ('Lorry 10 ton', False), ('Kren 25 tan', False), ('Caj menunggu', False)]      # (1D45: a lorry in the words the jobs use)
      and r21['check']['ok'] and r21['check']['mine'] == 3000.0,
      ([(l['type'], l.get('alt')) for l in r21['lines']], r21['check']))
es = line(r21, 'escort')
check('21 · "Remarks: escort charges … at cost" is a charge from the terms; what the rates exclude', es and es.get('cond') == 'cost' and es.get('from') == 'terms'
      and r21.get('excludes') == ['Permits', 'Unloading'], (es, r21.get('excludes')))
check('21 · the route stops before "seperti berikut"; names written as names', (r21['origin'], r21['destination'], r21['supplier']) ==
      ('Kilang Contoh', 'Tapak Contoh', 'Contoh Lori dan Kren Enterprise'), (r21['origin'], r21['destination'], r21['supplier']))
d22 = doc((50, [('EXAMPLE OCEAN CONSOL SDN BHD', 50, 280), ('Quotation No: EOC-0022', 440, 548)]), (60, [('Date: 15/12/2026', 470, 548)]),
          (90, [('LCL export, 3.4 cbm / 1,200 kg, Example Factory to Example Port H via Example Port A.', 50, 500)]),
          (110, [('Charges', 54, 90), ('Rate (RM)', 244, 290), ('Per', 334, 350), ('Remarks', 465, 510)]),
          (125, [('Ocean freight', 54, 120), ('85.00', 302, 330), ('W/M', 334, 360)]),
          (145, [('Optional services (not in the total)', 48, 230)]),
          (160, [('Charges', 54, 90), ('Rate (RM)', 163, 210), ('Per', 267, 285), ('Remarks', 426, 470)]),
          (175, [('Palletising', 54, 110), ('45.00', 236, 262), ('pallet', 267, 295), ('upon request', 426, 490)]),
          (200, [('Total', 328, 350), ('289.00', 508, 540)]))
r22 = rec_of(d22)
pa = line(r22, 'palletising')
check('22 · "upon request" beside a price under "Optional services": charged only if asked for; the route stops before "via"',
      pa and pa.get('cond') == 'if' and pa['rate'] == 45.0 and (r22['origin'], r22['destination']) == ('Example Factory', 'Example Port H') and r22['check']['ok'],
      (pa, r22['origin'], r22['destination'], r22['check']))
d23 = doc((50, [('PACKING LIST', 50, 150)]), (70, [('NO', 50, 70), ('DESCRIPTION', 90, 200), ('QTY', 300, 330), ('WEIGHT (KG)', 400, 470)]),
          (85, [('1', 50, 56), ('PLATE 4FT X 4FT', 90, 200), ('6', 300, 306), ('402.00', 400, 440)]), (100, [('2', 50, 56), ('BOLT M20 X 100', 90, 200), ('40', 300, 312), ('35.50', 400, 440)]),
          (120, [('TOTAL', 300, 340), ('437.50', 400, 440)]))
check('23 · a file with no price at all (a packing list) gives no fees', T.reading(d23)['lines'] == [], T.reading(d23)['lines'])

# ── 24 · charges only in the terms: one every shipment pays (counted — their total may leave it out), costs for the
#         customer's account or "as per … tariff", "are not included", free storage then a price, a percentage with a minimum ──
d24 = doc((50, [('EXAMPLE HAULAGE SDN BHD', 50, 260)]), (60, [('Date: 18/12/2026', 470, 548)]),
          (90, [('Haulage Example Port A to Example Site: RM 1,200.00 per trip', 50, 400)]), (100, [('Total: RM 1,200.00', 50, 200)]),
          (110, [('Terms and conditions:', 50, 200)]),
          (125, [('1. Free storage for 3 days; thereafter RM 5.00 per cbm per day.', 50, 420)]),
          (137, [("2. Bank charges are for consignee's account.", 50, 300)]),
          (149, [('3. Demurrage and detention as per shipping line tariff.', 50, 340)]),
          (161, [('4. Duties and taxes are not included.', 50, 260)]),
          (173, [('5. Kindly note that a handling fee of RM 25.00 per shipment applies to all import shipments.', 50, 520)]),
          (185, [('6. Insurance can be arranged at 0.15% of invoice value + 10%, minimum RM 50.00.', 50, 480)]))
r24 = rec_of(d24)
hf = line(r24, 'handling fee')
check('24 · a fee every shipment pays, written only in the terms, is counted; their total leaves it out — the check says so',
      hf and hf['rate'] == 25.0 and not hf.get('cond') and hf.get('from') == 'terms' and r24['check']['ok'] and r24['check'].get('terms') == 25.0, (hf, r24['check']))
check('24 · the other charges in the terms', [(l['type'], l.get('cond'), l.get('uom')) for l in r24['lines'][1:] if l is not hf] ==
      [('Storage after 3 free days', 'if', 'CBM'), ('Bank charges', 'cost', 'SHPT'), ('Demurrage and detention', 'cost', 'SHPT'), ('Insurance', 'if', '%')]
      and line(r24, 'insurance').get('pctOf') == 'value' and line(r24, 'insurance').get('min') == 50.0 and 'per day' in line(r24, 'storage').get('note', ''),
      [(l['type'], l.get('cond'), l.get('uom'), l.get('note')) for l in r24['lines']])
check('24 · "Duties and taxes are not included" is not included, not "included"', r24.get('excludes') == ['Duties', 'Taxes'] and not line(r24, 'duties'), (r24.get('excludes'), r24['lines']))

# ── 25 · an e-mail whose quotation writes its route "From: … / To: …": the thread is cut at the real message header only ──
check('25 · "From: Example Port A" in the quotation is not the start of an older message',
      T._latest_message('Dear Sir,\nOur rates:\nFrom: Example Port A\nTo: Example Site\nHaulage: RM 1,200.00 per trip\nRegards\n'
                        'From: Example Buyer <buyer@example.com>\nSent: Monday\nOld: RM 999.00').endswith('Haulage: RM 1,200.00 per trip\nRegards')
      and T._latest_message('Hi\nRates below\nFrom: Example Person\nSent: Monday\nOld') == 'Hi\nRates below')

# ── the record's new fields are kept when saved ──
ls = Q._lines([{'type': 'Ocean freight', 'rate': 1450, 'uom': 'CONT', 'qty': 2, 'kind': 'freight'}, {'type': 'BAF', 'rate': 12, 'uom': '%', 'pctOf': 'all'},
               {'type': 'Documentation', 'cond': 'incl'}, {'type': 'All-in rate', 'rate': 900, 'uom': 'TRIP', 'incl': 'THC, D/O; haulage'},
               {'type': 'Storage', 'rate': 45, 'uom': 'DAY', 'cond': 'if', 'from': 'terms'}, {'type': 'Special discount', 'rate': -200, 'uom': 'LOT'}])
check('saved: kind, qty, % of what, included, includes, from the terms, a discount', [ls[0].get('kind'), ls[0].get('qty'), ls[1].get('pctOf'), ls[2].get('cond'), ls[3].get('incl'), ls[4].get('from'), ls[5]['rate']]
      == ['freight', 2.0, 'all', 'incl', ['THC', 'D/O', 'haulage'], 'terms', -200.0], ls)
try:
    Q._lines([{'type': 'Ocean freight', 'rate': -100, 'uom': 'CONT'}])
    check('a minus rate only for a discount', False)
except ValueError as e:
    check('a minus rate only for a discount', 'discount' in str(e).lower(), e)
check('saved: what is not included', Q._shipment({'excludes': 'Duties and taxes, insurance\nstorage'}).get('excludes') == ['Duties and taxes', 'insurance', 'storage'])
check('the not-included list is a shipment field (kept on replace)', 'excludes' in Q.SHIPMENT_KEYS)

# ── the AI reading: the new fields, and the checks with them ──
raw = {'supplier': 'Sample Lines', 'quotedTotal': {'total': 17615.2}, 'lines': [
    {'description': 'Origin THC', 'rate': 180, 'unit': 'CONT', 'currency': 'USD', 'exRate': 4.4, 'amount': 360},
    {'description': 'Ocean freight', 'rate': 1450, 'unit': 'CONT', 'currency': 'USD', 'exRate': 4.4, 'qty': 2},
    {'description': 'BAF', 'rate': 12, 'unit': '%', 'amount': 1531.2},
    {'description': 'Export documentation', 'rate': 50, 'unit': 'BL', 'currency': 'USD', 'exRate': 4.4},
    {'description': 'Terminal handling', 'rate': 650, 'unit': 'CONT', 'amount': 1300},
    {'description': 'D/O', 'rate': 220, 'unit': 'BL'},
    {'description': 'Documentation', 'cond': 'incl'},
    {'description': 'Service charge', 'rate': 80, 'unit': 'SET', 'kind': 'haul', 'section': 'Trucking', 'cond': 'if'},
    {'description': 'Charge X', 'rate': 10, 'unit': 'SET', 'kind': 'haul', 'cond': 'if'},
    {'description': 'Storage after 3 free days', 'rate': 45, 'unit': 'DAY', 'cond': 'if', 'fromTerms': True},
    {'description': 'All-in rate', 'rate': 900, 'unit': 'TRIP', 'includes': ['THC', 'D/O'], 'cond': 'if'}],
    'excludes': ['Duties and taxes']}
ra = A.reconcile(A.record_from(raw))
check('AI: an amount in US dollars for two → qty 2 (USD 360 for 2 x USD 180)', line(ra, 'origin thc').get('qty') == 2, line(ra, 'origin thc'))
check('AI: the qty given is kept; the printed amount for two → qty 2', line(ra, 'ocean').get('qty') == 2 and line(ra, 'terminal').get('qty') == 2)
check('AI: the reader\'s own kind only where the name does not tell', 'kind' not in line(ra, 'service charge') and line(ra, 'charge x').get('kind') == 'haul', ra['lines'])
check('AI: included, from the terms, includes, excludes', line(ra, 'documentation').get('cond') == 'incl' and line(ra, 'storage').get('from') == 'terms'
      and line(ra, 'all-in').get('incl') == ['THC', 'D/O'] and ra.get('excludes') == ['Duties and taxes'], ra)
check('AI: the fees add up with the percentage and the quantities', ra['check']['ok'], ra['check'])
raw2 = {'supplier': 'X', 'quotedTotal': {'total': 4392}, 'cargo': {'kg': 250}, 'lines': [{'description': 'Air freight', 'rate': 9.8, 'unit': 'KG', 'amount': 3136},
        {'description': 'Fuel', 'rate': 2.1, 'unit': 'KG', 'amount': 672}, {'description': 'Security', 'rate': 0.45, 'unit': 'KG', 'amount': 144},
        {'description': 'Terminal handling', 'rate': 0.25, 'unit': 'KG', 'amount': 80}, {'description': 'AWB', 'rate': 60, 'unit': 'SET'},
        {'description': 'Customs', 'rate': 120, 'unit': 'SET'}, {'description': 'Pick-up', 'rate': 180, 'unit': 'TRIP'}]}
rk = A.reconcile(A.record_from(raw2))
check('AI: the weight they charged (an air quotation\'s chargeable kg) from the printed amounts', rk['cargo'].get('kg') == 320 and rk['check']['ok'], (rk['cargo'], rk['check']))
raw3 = {'supplier': 'X', 'quotedTotal': {'total': 2024}, 'lines': [{'description': 'Ocean freight', 'rate': 1000, 'unit': 'CONT'}, {'description': 'Surcharge', 'rate': 10, 'unit': '%'},
        {'description': 'THC', 'rate': 400, 'unit': 'CONT'}, {'description': 'Haulage', 'rate': 440, 'unit': 'TRIP'}]}
check('AI: a percentage of all the fees, found by their total', line(A.reconcile(A.record_from(raw3)), 'surcharge').get('pctOf') == 'all')
raw4 = {'supplier': 'X', 'quotedTotal': {'before': 1400, 'sst': 40, 'total': 1440}, 'lines': [{'description': 'K1', 'rate': 200, 'unit': 'SET', 'sst': True},
        {'description': 'Agency fee', 'rate': 300, 'unit': 'SET', 'sst': True}, {'description': 'Haulage', 'rate': 900, 'unit': 'TRIP'}]}
r4b = A.reconcile(A.record_from(raw4))
check('AI: their SST printed without its rate → 8% of the fees marked', r4b['sstPercent'] == 8 and r4b['check']['ok'], (r4b['sstPercent'], r4b['check']))
raw5 = {'supplier': 'X', 'quotedTotal': {'total': 4600}, 'lines': [{'description': 'Haulage', 'rate': 1250, 'unit': 'CONT', 'qty': 2}, {'description': 'Declaration', 'rate': 180, 'unit': 'SET'},
        {'description': 'Ocean freight', 'rate': 2850, 'unit': 'CONT', 'qty': 2}, {'description': 'Bunker', 'rate': 320, 'unit': 'CONT', 'qty': 2}]}
check('AI: a total for one container each', A.reconcile(A.record_from(raw5))['check']['ok'])
for note, want in (('until the end of this month', '2026-12-31'), ('Tempoh sah: 30 hari', '2027-01-15'), ('sah 2 minggu', '2026-12-30'), ('hujung bulan', '2026-12-31')):
    v = A.validity({'quoteDate': '2026-12-16', 'validityNote': note})
    check(f'validity "{note}"', v.get('validUntil') == want, v)
check('the AI is told about quantities, kinds, included, terms charges, percentages, discounts and Malay',
      all(w in A.PROMPT_RECORD for w in ('"qty"', '"kind"', '"incl"', 'fromTerms', 'pctOf', 'excludes', 'minus rate', 'sebut harga', 'Minimum Unit',
                                         'packing list', 'one for each', 'printed price of 0.00')) and A.READ_VERSION != '1C87-2')

# ── the calculator on the server: the same as in the browser ──
recs = [{'sstPercent': 8, 'cargo': {'cbm': 2.5, 'kg': 1800}, 'lines': [{'type': 'Ocean freight', 'rate': 95, 'uom': 'W/M', 'min': 95}, {'type': 'THC', 'rate': 38, 'uom': 'W/M', 'sst': True},
         {'type': 'BAF', 'rate': 10, 'uom': '%'}, {'type': 'Delivery', 'rate': 450, 'uom': 'TRIP', 'qty': 2, 'sst': True}, {'type': 'Documentation', 'cond': 'incl'},
         {'type': 'Special discount', 'rate': -50, 'uom': 'LOT', 'sst': True}, {'type': 'Freight USD', 'rate': 100, 'uom': 'CONT', 'currency': 'USD', 'fx': 4.4, 'qty': 3}]},
        {'sstPercent': 6, 'cargo': {'kg': 320}, 'lines': [{'type': 'Air freight', 'rate': 9.8, 'uom': 'KG', 'min': 300}, {'type': 'Fuel surcharge', 'rate': 5, 'uom': '%', 'pctOf': 'all'},
         {'type': 'Pick-up', 'rate': 180, 'uom': 'TRIP', 'sst': True}, {'type': 'Insurance', 'rate': 0.3, 'uom': '%', 'pctOf': 'value'}]}]
py = [QC.estimate(r) for r in recs]
node = shutil.which('node')
if node:
    prog = ("const fs=require('fs'),vm=require('vm'),path=require('path');const W={};W.window=W;const c=vm.createContext(W);"
            "for(const f of ['fee_names.js','quote_aligner.js','quote_record_calc.js'])vm.runInContext(fs.readFileSync(path.join(process.argv[1],'web',f),'utf8'),c);"
            "const R=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(R.map(r=>{const e=W.BMQuoteCalc.estimate(r);return {fees:e.fees,sst:e.sst,total:e.total}})))")
    p = subprocess.run([node, '-e', prog, ROOT], input=json.dumps(recs), capture_output=True, text=True, encoding='utf-8')
    js = json.loads(p.stdout or '[]')
    check('server and browser come to the same (quantities, %, discount, included, US dollars)', js == py, (js, py))
check('the server calculator: 2 x delivery, 10% BAF of the freight (sea and US dollar freight), a discount', py[0]['fees'] == round(237.5 + 95 + 155.75 + 900 - 50 + 1320, 2), py[0])

# ── whole files through the server: a CSV quotation ──
csv = ('EXAMPLE LOGISTICS (M) SDN BHD,,,,,QUOTATION\nNo. 12 Jalan Contoh,,,,,No:,ELQ-0015\n,,,,,Date:,18/12/2026\n'
       'LCL export Example Site → Example Port B. Cargo: 6.5 CBM; 3,800 kg.\n,\nNo,Description,Qty,Unit,Rate (RM),Amount (RM),SST\n'
       '1,Ocean freight,6.5,W/M,88,572,N\n2,THC,6.5,W/M,35,227.5,Y\n3,B/L fee,1,B/L,85,85,Y\n4,Trucking to port (5 ton),1,trip,520,520,Y\n'
       ',,,,Subtotal,1404.5\n,,,,SST 8% (items marked Y),66.6\n,,,,TOTAL,1471.1\nValidity: until 31 Jan 2027\n'
       'Storage at destination after free time: RM 3.00 per W/M per day (if incurred)\n').encode()
out = T.read(csv, 'quotation.csv')
rc = out['record']
check('a CSV file: read, adds up, SST by its column, the terms charge', out['readBy'] == 'text' and len(out['sha']) == 64 and rc['check']['ok'] and rc['quoteRef'] == 'ELQ-0015'
      and [bool(l.get('sst')) for l in rc['lines'][:4]] == [False, True, True, True] and (line(rc, 'storage') or {}).get('cond') == 'if', (rc['lines'], rc['check'], rc.get('quoteRef')))

# ── the page uses the server's reading, and the form keeps the new fields ──
qr = open(os.path.join(ROOT, 'web', 'quote_records.js'), encoding='utf-8').read()
srv = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
check('the scan: the server reads it (1D35: itself, then with AI), then the text; the reading that adds up is used', "post('/api/quote-records/read-text')" in qr and "adds(ai.record)))" in qr
      and "crypto.subtle.digest('SHA-256'" in qr and "url=='/api/quote-records/read-text'" in srv.replace(' ', ''))
check('the form: kind, qty, % of, included, includes, from the terms, not included', all(w in qr for w in ('data-lf="kind"', 'data-lf="qty"', 'data-lf="pctOf"', "['incl', 'Included / free']",
      'data-lf="incl"', 'From the terms', 'name="excludes"')))
check('the record and the comparisons show Included and Not included', all(w in qr for w in ('qr-incl', 'qr-excl', 'Not included', 'inclCell(')))
print(f'{P} passed, {F} failed')
sys.exit(1 if F else 0)
