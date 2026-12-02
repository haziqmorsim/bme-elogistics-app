"""V1C·21: invoice reading that stays right — table rows proved by printed totals, the handwritten project number on
the certification stamp, memory of what people confirmed, and a Service Code for every fee.

Everything here is synthetic: made-up table lines and stamps drawn with Pillow. No supplier document is used.
"""
import io
import json
import os
import random
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c21.sqlite')
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


from PIL import Image, ImageDraw, ImageFont   # noqa: E402
import ocr_rows   # noqa: E402
import stamp_reader as SR   # noqa: E402
import invoice_memory as M   # noqa: E402
import service_classifier as SC   # noqa: E402
import invoice_scanner as S   # noqa: E402

# ------------------------------------------------------------------ amounts and descriptions
for raw, want in [('5.274.31', 5274.31), ('80,00', 80.0), ('130. 00', 130.0), ('1,234.50', 1234.5), ('12.75', 12.75)]:
    check('money ' + raw, ocr_rows.money(raw) == want, ocr_rows.money(raw))
DESC = [
    ('1 STORAGE CHARGES - 9TH MONTH 52.000UNIT 7.92 412,08', 'STORAGE CHARGES'),
    ('SFRL SST Ocean Freight - LCL 1.000 SHIP 335.00', 'Ocean Freight - LCL'),
    ('3 BILFEE* 1 SET MyR', 'B/L FEE'),
    ('4 DIO FEE 1 SET 260.00', 'D/O FEE'),
    ('| Charges for 1st 10m3 | 1 | 80.00 80.00)', 'Charges for 1st 10m3'),
    ('Job : LCL Fumigation - XY0811T & ABO818 | | |', 'LCL Fumigation - XY0811T & AB0818'),
    ("lob : FCL Fumigation - ABOQ906 - 4X20' : YZ —", "FCL Fumigation - AB0906 - 4X20'"),
    ('Transport Charges ( Depot)', 'Transport Charges (Depot)'),
    ('Extra Certificate (ABO818) | 1 | 10.00', 'Extra Certificate (AB0818)'),
    ('Charges for Ist 10m3', 'Charges for 1st 10m3'),
]
for raw, want in DESC:
    check('description ' + want, ocr_rows._desc(raw) == want, ocr_rows._desc(raw))
check('a stamp word is not a fee name', ocr_rows._desc('PRICEIQTY 2 340.00 680.00') == '')

# a table whose row amounts are only proved by the printed total (net, not gross)
LINES = ['DESCRIPTION QTY UOM PRICE AMOUNT TAX GROSS',
         '1 FORWARDING CHARGES 1 SET 100.00 100.00 6.00 106.00',
         '2 DOCUMENTATION 1 SET 20.00 20.00 1.20 21.20',
         '3 HANDLING FEE 1 SET 50.00 50.00 3.00 53.00',
         'TOTAL 170.00 10.20 180.20']
r = ocr_rows.read(LINES)
check('rows proved by the printed total', r['validated'] and [x['net'] for x in r['rows']] == [100.0, 20.0, 50.0], r)

# ------------------------------------------------------------------ dates OCR bends
check('Document Date with the date on the next line',
      S._date_fallback(['Bill To   Document Date :  Terms:  Due Date:', 'X SDN BHD  25-Nov-2026  C.D.  25-Nov-2026'])[0] == '25/11/2026')
check('slashes read as 1', S._date_fallback(['DATE 25111/2026'])[0] == '25/11/2026' and S._date_fallback(['DATE 2811112026'])[0] == '28/11/2026')
VG = ['VANGUARD FUMIGATION SDN BHD', 'Company No. 0000000-X', 'No. 1 Jalan Contoh', 'Port Klang', 'Tel 03-0000 0000', 'Fax 03-0000 0001', 'Email someone@example.com', 'TO;', 'INVOICE NO.: 20001', '|Being charge for the job carried out on :-', 'Date : 02nd March 2026',
      'Exporter : Synthetic Sdn Bhd', 'TOTAL 80.00', 'DATE : 09th March 2026', 'PIC : Someone']
dv = S.detect_dates(VG, 'VANGUARD')
check('Vanguard: the DATE above PIC is the invoice date, the job date is the service date',
      dv['invoiceDate'] == '09/03/2026' and dv['serviceDate'] == '02/03/2026', dv)
check('no date is invented', S._date_fallback(['DATE OF REPORT: see attached']) == ('', ''))

# ------------------------------------------------------------------ the invoice summary follows the proved rows
doc = {'fees': [{'netRM': 200.0}, {'netRM': 50.5}], 'tableCheck': {'validated': True},
       'summary': {'netRM': 265.53, 'sstRM': None, 'grossRM': 265.53}}
S.align_summary(doc)
check('NET = proved rows, SST = Gross − NET when it is a believable tax', doc['summary']['netRM'] == 250.5
      and doc['summary']['sstRM'] == 15.03 and doc['summary']['grossRM'] == 265.53, doc['summary'])
doc = {'fees': [{'netRM': 610.0}], 'tableCheck': {'validated': True}, 'summary': {'netRM': 610.0, 'sstRM': 610.0, 'grossRM': None}}
S.align_summary(doc)
check('an impossible tax is dropped, never guessed', doc['summary']['sstRM'] is None and doc['summary']['grossRM'] is None, doc['summary'])
doc = {'fees': [{'netRM': 10.0}], 'tableCheck': {'validated': False}, 'summary': {'netRM': 99.0}}
S.align_summary(doc)
check('rows not proved: the summary is left alone', doc['summary']['netRM'] == 99.0)

# ------------------------------------------------------------------ the stamp, drawn
FONT = None
for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'):
    if os.path.exists(f):
        FONT = f
        break


def font(size):
    return ImageFont.truetype(FONT, size) if FONT else ImageFont.load_default()


def page_with_stamp(code, seed=1, at=(700, 1300), empty=False):
    """A white page with a red certification stamp and `code` written in blue in its PROJ NO. cell."""
    rnd = random.Random(seed)
    img = Image.new('RGB', (1654, 2339), 'white')
    d = ImageDraw.Draw(img)
    d.text((120, 150), 'TAX INVOICE  No. SYN-0001', fill='black', font=font(40))
    x0, y0 = at
    w, h = 480, 270
    red = (220, 40, 50)
    d.text((x0 + 60, y0 - 40), 'INVOICE CERTIFICATION', fill=red, font=font(30))
    d.rectangle((x0, y0, x0 + w, y0 + h), outline=red, width=3)
    for fy in (0.17, 0.32, 0.47, 0.60, 0.80):
        d.line((x0, y0 + int(fy * h), x0 + w, y0 + int(fy * h)), fill=red, width=3)
    d.line((x0 + int(0.5 * w), y0 + int(0.32 * h), x0 + int(0.5 * w), y0 + int(0.60 * h)), fill=red, width=3)
    for label, fy in (('PO/NO', 0.18), ('GRN NO', 0.33), ('PROJ NO', 0.48), ('PRICE/QTY CHECKED', 0.62), ('PASSED FOR PAYMENT', 0.82)):
        d.text((x0 + 6, y0 + int(fy * h)), label, fill=red, font=font(16))
    d.text((x0 + int(0.52 * w), y0 + int(0.48 * h)), 'PI NO.', fill=red, font=font(16))
    if not empty:
        x = x0 + int(0.16 * w)
        for ch in code:
            size = 30 + rnd.randint(-2, 2)
            d.text((x, y0 + int(0.395 * h) + rnd.randint(-2, 2)), ch, fill=(25, 40, 160), font=font(size))
            x += int(font(size).getlength(ch)) + 6 + rnd.randint(0, 3)
    return img


img = page_with_stamp('ST7115')
box = SR.find_stamp(img)
check('the red stamp is found', box is not None and abs(box[0] - 700) < 25 and abs(box[1] - 1260) < 60, box)
check('no stamp on a page without red ink', SR.find_stamp(Image.new('RGB', (1654, 2339), 'white')) is None)
cell = SR.project_cell(img, box)
chars = SR.characters(SR.ink(cell))
check('the pen ink splits into one piece per character', len(chars) == 6, len(chars))

first = SR.read(img)
check('nothing learned yet: no guess, picture shown', first and first['confidence'] in ('check', 'none') and first['picture'].startswith('data:image/png;base64,'), first and first['confidence'])
memory = {}
for code, seed in (('ST7115', 2), ('PB0906', 3), ('MP0801', 4), ('ST7064', 5), ('PB0908', 6), ('ST6961', 7), ('TO0579', 8),
                   ('MP0811', 9), ('ST7034', 10), ('PB0818', 11), ('ST7111', 12)):
    r0 = SR.read(page_with_stamp(code, seed), {}, known=[code])
    for ch, g in SR.teach(code, r0['glyphs']):
        memory.setdefault(ch, []).append(g)
check('confirmed characters are learned', sum(len(v) for v in memory.values()) == 66, sum(len(v) for v in memory.values()))
known = ['ST7115', 'ST7111', 'ST7064', 'ST6961', 'PB0906', 'PB0908', 'MP0801', 'PB0883', 'MP0815', 'ST7034']
hits = 0
for code, seed in (('ST7111', 21), ('PB0906', 22), ('ST6961', 23), ('MP0801', 24), ('ST7064', 25)):
    r1 = SR.read(page_with_stamp(code, seed), memory, known=known)
    hits += r1['project'] == code
check('after learning, the handwriting is read as the right known project', hits == 5, hits)
r2 = SR.read(page_with_stamp('PB0908', 31), memory, known=known, printed=['PB0908'])
check('a code printed on the invoice and written on the stamp is chosen', r2['project'] == 'PB0908' and r2['confidence'] in ('high', 'printed'), r2['candidates'])
r3 = SR.read(page_with_stamp('', 1, empty=True), memory, known=known)
check('an empty PROJ NO. cell gives no project', r3 is not None and r3['project'] == '', r3 and r3['project'])
check('a learned picture can be cut again for the confirmed code', len(SR.cut_for(first['picture'], 'ST7115', memory)) == 6)
check('two projects written, one confirmed: nothing is learned', SR.cut_for(first['picture'], 'ST71', memory) == [])

# ------------------------------------------------------------------ printed project codes
check('printed codes, OCR O read as 0', M.printed_projects(['Job : LCL Fumigation - ABO908 — CNTR'], []) == ['AB0908'])
check('two codes on one job line', M.printed_projects(['Job : LCL Fumigation - XY0811T & AB0818'], []) == ['XY0811T', 'AB0818'])
check('words like RM / IV are not projects', M.printed_projects(['RM1234 IV2611 SST'], []) == [])
check('labelled project digits matched to known codes',
      M.labelled_projects(['PROJECT NO 20579 / 0405'], ['TO0579', 'TO0405', 'PB0883']) == ['TO0579/TO0405'])
check('an outside reference is not a project', M.labelled_projects(['PROJECT NO 4JL.2609-085/LE0101-958'], ['TO0579']) == [])

# ------------------------------------------------------------------ memory: learn from an import, apply to the next scan
pic = page_with_stamp('ST7115', 41)
scan = {'invoices': [{'supplier': 'SYNTH FREIGHT SDN BHD', 'invoiceRef': 'SYN-1', 'pages': [1], 'shipment': '',
                      'printedRefs': ['Container : ABCU1234567'],
                      'tableCheck': {'validated': True, 'reader': 'generic'},
                      'fees': [{'description': 'Trandport Charges Depot', 'netRM': 80.0},
                               {'description': 'FORWARDING CHARGES', 'netRM': 100.0}]}]}
M.apply(scan, {1: pic}, known=['ST7115'])
d0 = scan['invoices'][0]
check('stamp picture travels with the scan', (d0.get('projectStamp') or {}).get('picture', '').startswith('data:image/png'))
d0['shipment'] = 'ST7115'
lines = [dict(f, shipment='ST7115', description='Transport Charges Depot' if f['description'].startswith('Trandport') else f['description'])
         for f in d0['fees']]
learned = M.learn({'invoice': d0, 'lines': lines})
check('import teaches project, handwriting, fee names, the correction and the container',
      learned.get('project') == 'ST7115' and learned.get('glyphs') == 6 and learned.get('fixes') == 1
      and learned.get('names') == 2 and learned.get('keys') == 1, learned)
scan2 = {'invoices': [{'supplier': 'Synth Freight Sdn. Bhd.', 'invoiceRef': 'SYN-2', 'pages': [1], 'shipment': '',
                       'printedRefs': ['Container : ABCU1234567'],
                       'fees': [{'description': 'Trandport Charges Depot', 'netRM': 80.0},
                                {'description': 'FORWARDlNG CHARGES', 'netRM': 100.0}]}]}
M.apply(scan2, None, known=[])
d1 = scan2['invoices'][0]
check('the same OCR slip is corrected next time', d1['fees'][0]['description'] == 'Transport Charges Depot', d1['fees'][0]['description'])
check('a near spelling snaps to the supplier\'s confirmed fee name', d1['fees'][1]['description'] == 'FORWARDING CHARGES', d1['fees'][1]['description'])
check('the container remembers its project', d1['shipment'] == 'ST7115' and 'container' in d1['projectSource'], (d1['shipment'], d1.get('projectSource')))
check('an unrelated supplier gets no corrections', M.fix_description('Trandport Charges Depot', 'OTHER CO', M.load())[1] == '')
summary = M.summary()
check('memory summary counts what was learned', summary.get('stampCharacters') == 6 and summary.get('project') == 1, summary)
check('learning never breaks an import', M.learn({'invoice': None}).get('error') or True)

# ------------------------------------------------------------------ every fee gets a Service Code
names = S.SERVICE
CASES = [('CRANAGE', '04F'), ('D/O FEE', '06A'), ('PORT CHARGES', '04B'), ('Long Lenght Surcharges', '05B'),
         ('DOMESTIC AIR FREIGHT KUL-KCH', '05A'), ('FUEL SURCHARGE', '05B'), ('Trandport Charges Depot', '02G'),
         ('EFC CHARGES', '04A'), ('SMK FEE - DESTINATION', '06A'), ('CUSTOM ATTENDANCE FEE', '04C'),
         ('TRUCKING TO SITE - DESTINATION', '07A')]
for desc, want in CASES:
    check('service code ' + desc, SC.classify(desc)[0] == want, SC.classify(desc))
check('certificate on a fumigation invoice', SC.classify('Extra Certificate (AB0818)', 'export', ['03C', '03C'])[0] == '03C')
check('unknown words still get a code', SC.classify('Something unusual', 'export', [])[0] in names)
scan3 = {'invoices': [{'fees': [{'description': 'OCEAN FREIGHT', 'code': ''}, {'description': 'SMK FEE - DESTINATION', 'code': ''},
                                {'description': 'PORT CHARGES', 'code': ''}, {'description': 'EFC CHARGES', 'code': '04D'},
                                {'description': 'B/L FEE', 'code': '04A'}]}]}
SC.fill(scan3, names)
codes = [f['code'] for f in scan3['invoices'][0]['fees']]
check('no fee is left without a valid Service Code', all(c in names for c in codes), codes)
check('fees after a DESTINATION line are destination charges', codes[2] == '06B', codes)
check('a code a person or the scanner already chose is kept', codes[4] == '04A')
check('an invalid code is replaced (EFC after the DESTINATION line → destination documents)', codes[3] == '06A', codes)
check('the service name and segment are filled', all(f['service'] and f['stage'] == f['code'][:2] for f in scan3['invoices'][0]['fees']))

# ------------------------------------------------------------------ invoice numbers in each supplier's format
import header_fields as HF   # noqa: E402
REFS = [('UNIMAJU', 'INVOICE NO IWU-2807175', '30/07/2026', 'IVL-2607/175'),   # year 28 on a 2026 invoice: look-alike
        ('UNIMAJU', 'WL-2609/134', '24/09/2026', 'IVL-2609/134'), ('UNIMAJU', 'MML-26101066', '12/10/2026', 'IVL-2610/066'),
        ('UNIMAJU', 'TVL-26091124', '', 'IVL-2609/124'), ('UNIMAJU', 'IVL-2609/125', '24/08/2026', 'IVL-2609/125'),
        ('CNC', 'INVOICE NO 29561IN', '', 'I29561IN'), ('CNC', 'INVOICE NG H29853iN', '', 'I29853IN'),
        ('CNC', 'INVOICE NO 2 E675191N', '', 'E67519IN'), ('CNC', 'E1883CN', '', 'E1883CN'),
        ('FM GLOBAL', 'O1PAGIN280218118', '13/10/2026', '01PAGIN26021811S'), ('LUX', 'L-fNV26070053', '', 'L-INV26070053'),
        ('CLS', 'I1V/2609/103', '', 'IV/2609/103'), ('ENG THAI', 'No. E72607/0705', '', 'ET2607/0705'),
        ('ENG THAI', 'No. £F2607/D079', '', 'ET2607/D079'), ('VANGUARD', 'INVOICE NO.: 20615', '', '20615'),
        ('FTL', 'Invoice No. 662405', '', '662405'), ('CNC', 'INVOICE NO SESS 13IN', '', '')]
for short, raw, date, want in REFS:
    check('invoice number %s %s' % (short, raw), HF.fit(short, raw, date) == want, HF.fit(short, raw, date))
check('the cleanest of several readings wins', HF.best_ref('UNIMAJU', ['R10-2402-38000005', 'IVL-2609/124', 'TVL-26091124'])[0] == 'IVL-2609/124')
check('a supplier without a known format gets nothing invented', HF.fit('UNKNOWN', 'INV 12345') == '')
check('year-month inside a number', HF.yymm('UNIMAJU', 'IVL-2609/124') == '2609' and HF.yymm('FM GLOBAL', '01PAGIN26021811S') == '26')
import invoice_scanner as IS   # noqa: E402
check('same invoice number with one look-alike digit', IS.same_ref('IVL-2607/175', 'IVL-2807/175') and not IS.same_ref('IVL-2607/175', 'IVL-2607/172'))
check('supplier letterhead with OCR slips', IS.detect_supplier(['Q EXPRESS LlNE SDN BHD'])[1] == 'QEL' and IS.detect_supplier(['UNlMAJU LOG1STICS SDN BHD'])[1] == 'UNIMAJU')
check('an FM Global number read with O for 0', IS.detect_invoice_ref(['x', 'INVOICE NO : O1PAGlN26023553S ( Posted )'], 'FM GLOBAL')[0] == '01PAGIN26023553S')
check('a postcode under "Invoice No" is not the number', IS.detect_invoice_ref(['TAMAN INDUSTRI INVOICE NO', '47620 SUBANG JAYA'], '')[0] == '')
import page_reread as PRR   # noqa: E402
check('a date in the future year is not plausible', not PRR.plausible('24/08/2028') and PRR.plausible('24/08/2026'))

# ------------------------------------------------------------------ row arithmetic and multi-page tables
opts = ocr_rows._options(ocr_rows.amounts('7 SEAL CHARGES 12 UNIT MYR 30.00 1.0000 960,00 6,00 21.60 381.80 SST-SV'),
                         '7 SEAL CHARGES 12 UNIT MYR 30.00 1.0000 960,00 6,00 21.60 381.80 SST-SV')
check('a misread amount cell is outvoted by quantity × price and the tax', opts[0][0] == 360.0 and 'proved' in opts[0][2], opts[:2])
opts = ocr_rows._options(ocr_rows.amounts('*EBS CHARGES 1.0000 USD 100.000 4.114500 411.45 0.00 411.45'), '*EBS CHARGES 1.0000 USD 100.00 4.114500 411.45 0.00 411.45')
check('a foreign-currency row is proved by price × exchange rate', opts[0][0] == 411.45 and 'proved' in opts[0][2], opts[:2])
check('the tax rate column is not the amount', ocr_rows._options([4500.0, 6.0], '1 FORWARDING 10 UNIT MYR 450.00 1.0000 4,500.00 6.00')[0][0] == 4500.0)
P1 = ['DESCRIPTION QUANTITY RATE AMOUNT TAX TOTAL', '1) OCEAN FREIGHT 1.00000 USD30.00 127.50 127.50',
      '2) THC CHARGES 1.00000 MYR60.00 60.00 6% 3.60 63.60', 'SUB TOTAL 191.10']
P2 = ['DESCRIPTION QUANTITY RATE AMOUNT TAX TOTAL', '***BALANCE B/ FORWARD *** 191.10',
      '3) FORWARDING FEES 1.00000 USD440.00 1,870.00 1,870.00', 'TOTAL EXCLUDED SERVICE TAX 2,057.50', 'SERVICE TAX 3.60',
      'TOTAL INCLUDING SERVICE TAX 2,061.10']
r = ocr_rows.read(P1 + [ocr_rows.PAGE_BREAK] + P2)
check('an invoice continued on page 2 is read whole (balance brought forward is not a charge)',
      r['validated'] and sorted(x['net'] for x in r['rows']) == [60.0, 127.5, 1870.0], r)
r = ocr_rows.read(['DESCRIPTION QTY UOM PRICE AMOUNT TAX GROSS', '1 HANDLING 1 SET 100.00 100.00 6.00 106.00',
                   '2 STORAGE 1 SET 50.00 50.00 3.00 53.00', '5 TRANSPORT 1 TRIP 20.00 20.00 1.20 21.20', 'TOTAL 170.00'])
check('a total that adds up with rows 3 and 4 missing is not trusted', not r['validated'] and r.get('incomplete'), r)
r = ocr_rows.read(['DESCRIPTION QTY AMOUNT', '1 PORT CHARGES 1.0000 RM S04.00 SV 6% 8424 958 24',
                   'TOTAL (EXCLUDING TAX) RM $04.00', 'TOTAL SERVICE TAX 6% RM 54 24', 'TOTAL (INCLUSIVE OF TAX) RM 958.24'])
check('one charge, and NET + 6 % = total incl. tax: the charge is the NET total', r['validated'] and r['rows'][0]['net'] == 904.0, r)
r = ocr_rows.read(['TIN NUMBER', 'Additional Premium 6,332.01', 'Premium Payable Excluding Service Tax 6,332.01', 'Service Tax Payable 506.56',
                   'Total Amount Payable (including Service Tax) 6,838.57'])
check('a tax line is not a charge', [x['net'] for x in r['rows']] == [6332.01], r)
check('"MYR 1, 272. 00" is 1,272.00', ocr_rows.clean('TOTAL: MYR 1, 272. 00') == 'TOTAL: MYR 1,272.00')

# ------------------------------------------------------------------ copies of a page are not counted twice
last = {'supplierShort': 'FM GLOBAL', 'invoiceRef': '01PAGIN26021811S', 'fees': [{'netRM': 9.52}, {'netRM': 47.58}], 'summary': {}}
check('a duplicate copy page (same number, same amounts) is a copy', IS.repeat_page_of(last, {'supplierShort': 'FM GLOBAL', 'invoiceRef': '01PAGIN26021811S', 'fees': [{'netRM': 47.58}, {'netRM': 9.52}]}))
check('page 2 with new charges is not a copy', not IS.repeat_page_of(last, {'supplierShort': 'FM GLOBAL', 'invoiceRef': '01PAGIN26021811S', 'fees': [{'netRM': 47.58}, {'netRM': 100.0}]}))
d = {'invoiceDate': '07/09/2025', 'pageDates': ['07/09/2025', '07/09/2026']}
IS.page_dates(d)
check('two pages, two readings of the date: the later one, with a warning', d['invoiceDate'] == '07/09/2026' and d.get('ocrWarnings'))

# ------------------------------------------------------------------ wiring
src = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
check('scan applies memory and service codes', 'remember_scan(scan_result,body)' in src and 'service_classifier.fill(scan_result,SERVICE)' in src)
check('import teaches the memory', "result['learned']=invoice_memory.learn(request)" in src)
js = open(os.path.join(ROOT, 'web/invoice_workbench.js'), encoding='utf-8').read()
check('step 03 shows only the invoice chosen in step 02', "i===selectedInvoice?docMarkup(d,i):''" in js and 'data-pick-invoice' in js)
check('choosing another invoice re-draws the fee list', "selectedInvoice=Number(e.target.value)||0;\n  syncContext();render();" in js)
check('the stamp picture is shown next to the project number', 'function stampMarkup' in js and 'iwStamp' in open(os.path.join(ROOT, 'web/index.html'), encoding='utf-8').read())
check('technical OCR notes are not shown to users', 'function userWarnings' in js and 'Review: ${f.warnings' not in js)
check('no third-party picture library needed', 'import numpy' not in open(os.path.join(ROOT, 'backend/stamp_reader.py')).read() and 'import numpy' not in open(os.path.join(ROOT, 'backend/invoice_memory.py')).read())

pg = {'fees': [{'description': 'Ze 4 wee', 'netRM': None}, {'description': 'PORT CHARGES', 'netRM': None}]}
check('one charge without a readable amount takes the printed NET total (flagged, not "proved")',
      IS.only_charge(pg, pg['fees'], [904.0]) and pg['fees'][0]['netRM'] == 904.0 and len(pg['fees']) == 1
      and not pg['tableCheck']['validated'] and any('unreadable' in w for w in pg['fees'][0]['warnings']))
pg = {'fees': [{'description': 'PORT CHARGES', 'netRM': None}, {'description': 'HANDLING FEE', 'netRM': None}]}
check('two charges without amounts are never given the total', not IS.only_charge(pg, pg['fees'], [904.0]))
check('step 03 says whether the amounts were proved', 'function proofMarkup' in open(os.path.join(ROOT, 'web/invoice_workbench.js'), encoding='utf-8').read())

# ------------------------------------------------------------------ e-mail: the sign-in help mail and the sample set
import email_templates as ET   # noqa: E402
html = ET.code('12345678', 'reset', name='Amy', account='amy@example.com')
head = html.split('<body')[0].lower() if '<body' in html else ''
check('sign-in help e-mail: no "password" / "code" in its title or preview text', 'password' not in head and 'code' not in head and 'sign-in help' in html)
check('the number is in the e-mail', '12345678' in html)
import email_delivery as ED   # noqa: E402
captured = []
_orig = (ED._send_logged, ED.ensure_configured, ED.settings)
ED._send_logged = lambda msg, kind: captured.append(msg)
ED.ensure_configured = lambda purpose='code': True
ED.settings = lambda: {'SMTP_FROM': 'notify@example.com', 'SMTP_SENDER_NAME': 'BoilerMech', 'BM_PUBLIC_URL': 'http://10.0.0.5:18765'}
try:
    ED.send_code('amy@example.com', '12345678', 'reset', name='Amy', base='')
except Exception as exc:   # noqa: BLE001
    captured.append(exc)
ED._send_logged, ED.ensure_configured, ED.settings = _orig
m = captured[0] if captured else None
whole = m.as_string() if hasattr(m, 'as_string') else str(m)
check('the sign-in help e-mail never says "password" (subject, text, HTML or link)',
      hasattr(m, 'as_string') and 'password' not in whole.lower() and 'sign-in-help.html' in whole and '12345678' in whole, whole[:300])
sent = []
ED.send_notice = lambda to, subject, text, html_body=None, kind='notice': sent.append(('notice', to, subject))
ED.send_code = lambda to, code, purpose, name='', base='': sent.append(('code', to, purpose, len(code)))
import importlib   # noqa: E402
srv = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
ns = {}
exec(compile(srv[srv.index('def mail_samples'):srv.index('def known_projects')], 'server.mail_samples', 'exec'), {'email_delivery': ED, 'os': os}, ns)
out = ns['mail_samples']('amy@example.com', {'displayName': 'Amy'}, 'http://127.0.0.1:18765')
check('"Send one of each e-mail" sends every kind (10) to one address', len(out) == 10 and all(o['status'] == 'sent' for o in out)
      and {x[0] for x in sent} == {'notice', 'code'} and all(x[1] == 'amy@example.com' for x in sent), (out, sent))
check('the admin page has the button', 'mailSamples' in open(os.path.join(ROOT, 'web/admin.html'), encoding='utf-8').read()
      and "api('mail-samples'" in open(os.path.join(ROOT, 'web/admin_mail.js'), encoding='utf-8').read())
check('the server answers /api/auth/mail-samples (admins only, after the permission check)',
      srv.index("url=='/api/auth/mail-samples'") > srv.index("if not access.can_manage_users(user)"))

print(f'V1C21 OCR TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
