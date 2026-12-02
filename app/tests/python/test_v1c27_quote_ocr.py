"""1C27 quotation OCR: repairs of typical OCR slips and dot leaders — synthetic text and pictures only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
import quote_pages as q  # noqa: E402

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


def fix(*texts):
    return [l['cells'][0]['t'] for l in q.ocr_fix([{'y': i, 'cells': [{'t': t, 'x0': 0, 'x1': 9}]} for i, t in enumerate(texts)])]


got = fix('1) THC (Origin) : AM 18.00 / M3 x 4 = RM 72.00', 'Pick up at 10.00 AM', 'RM 30.00 / CBM « 4 = RM 120.00', '&) Wharfage - RM 3.00',
          'RM 7,00/ M3 x 4 = RM 28.00', 'RM 1,234.00', 'w™M', 'RM 55.00 / bi', 'ED! Charges', '‘Transportation to site')
check('RM read as AM before a price', got[0] == '1) THC (Origin) : RM 18.00 / M3 x 4 = RM 72.00', got[0])
check('a time keeps its AM', got[1] == 'Pick up at 10.00 AM', got[1])
check('multiplication sign', got[2] == 'RM 30.00 / CBM x 4 = RM 120.00', got[2])
check('list number 8', got[3].startswith('8) Wharfage'), got[3])
check('decimal comma', got[4] == 'RM 7.00/ M3 x 4 = RM 28.00' and got[5] == 'RM 1,234.00', got[4:6])
check('W/M and BL', got[6] == 'W/M' and got[7] == 'RM 55.00 / BL', got[6:8])
check('EDI and stray quote mark', got[8] == 'EDI Charges' and got[9] == 'Transportation to site', got[8:])
check('$ for 5 only without dollar prices', fix('$3.00', '$.00') == ['53.00', '5.00'] and fix('USD 10.00', '$120.00')[1] == '$120.00', (fix('$3.00', '$.00'), fix('USD 10.00', '$120.00')))
check('units on their own', fix('ser', 'ceM', 'C8M', 'Set', 'Fee', 'Sea') == ['SET', 'CBM', 'CBM', 'SET', 'Fee', 'Sea'], fix('ser', 'ceM', 'C8M', 'Set', 'Fee', 'Sea'))

sp = q.fee_spelling
pairs = {'Whartage': 'Wharfage', 'WHarEaGe': 'Wharfage', 'YGM Submission': 'VGM Submission', 'Seal FCC': 'Seal FEE', 'Handiing Charges': 'Handling Charges',
         'Termina1 Handling': 'Terminal Handling', 'Bill of Larling Fee': 'Bill of Lading Fee', 'Expon Declaration': 'Export Declaration', 'Whartfage': 'Wharfage',
         'Seal bee 30': 'Seal Fee 30', 'Documentation FO': 'Documentation Fee', 'Port Kiang': 'Port Klang', 'Fumigatlon': 'Fumigation'}
for a, b in pairs.items():
    check('spelling ' + a, sp(a) == b, sp(a))
for keep in ('Oil Mill', 'Miri', 'Sibu', 'Part A', 'K2', '20GP', '40HC', 'Q26389', 'ST7034', 'Westports', 'Charges', 'Lot fo 3', 'To Fe', 'Mini', 'Gate', 'Date', 'Thank you'):
    check('left alone ' + keep, sp(keep) == keep, sp(keep))

# dot leaders: a synthetic price list with leaders; the dots go, the words and prices stay
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 40) if Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf').exists() else ImageFont.load_default()
img = Image.new('L', (2400, 300), 255)
d = ImageDraw.Draw(img)
d.text((60, 40), 'Seal Fee', font=font, fill=0)
d.text((330, 40), '.' * 120, font=font, fill=90)
d.text((2000, 40), 'RM 25.00', font=font, fill=0)
d.text((60, 160), 'Total 1.50 kg, 2.5 m', font=font, fill=0)
out, n = q._erase_leaders(img)
dots = out.crop((400, 40, 1800, 100))
check('leader erased', n == 1 and min(dots.getdata()) > 200, (n, min(dots.getdata())))
check('words and decimal points kept', min(out.crop((60, 40, 300, 100)).getdata()) < 60 and min(out.crop((2000, 40, 2300, 100)).getdata()) < 60
      and list(out.crop((0, 150, 2400, 230)).getdata()) == list(img.crop((0, 150, 2400, 230)).getdata()))
blank = Image.new('L', (800, 200), 255)
check('nothing to erase', q._erase_leaders(blank)[1] == 0)
print(f'V1C27 QUOTE OCR TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
