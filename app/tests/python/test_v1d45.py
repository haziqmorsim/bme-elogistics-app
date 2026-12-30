"""1D45 · hauliers' price lists of lorries; the same place, trip and fee decide what an earlier price is compared with; the page and the server agree. Made-up names only."""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
os.environ.pop('ANTHROPIC_API_KEY', None)
import cost_history as H  # noqa: E402
import place_same as P  # noqa: E402
import project_no  # noqa: E402
import quotation_price_history as Q  # noqa: E402
import quote_loads as L  # noqa: E402
import quote_lorry  # noqa: E402
import same_price as S  # noqa: E402
import trip_requests as T  # noqa: E402

try:
    import pymupdf
except ImportError:
    pymupdf = None
NODE = shutil.which('node')


def node(script):
    r = subprocess.run(['node', '-e', script], capture_output=True, text=True, cwd=ROOT / 'web', timeout=120)
    if r.returncode:
        raise AssertionError(r.stderr[-900:])
    return json.loads(r.stdout)


# ── the papers ──────────────────────────────────────────────────────────────────────────────────────────────
def paper(rows, top=230, head=True):
    """A typed page: rows of [(x, text), …], one line under the other (None: a small gap)."""
    doc = pymupdf.open()
    page = doc.new_page()
    if head:
        for y, x, t in ((60, 60, 'ORION LAVISH TRADING (NS0012345-A)'), (74, 60, 'No 12, Jalan Contoh 3, 40000 Shah Alam'), (120, 60, 'To : BOILERMECH SDN BHD'), (134, 60, 'Attn : Mr Alex'),
                        (120, 380, 'Ref : OLT26-M027'), (134, 380, 'Date : 13/12/2026'), (148, 380, 'Term : 30 days'), (180, 260, 'QUOTATION')):
            page.insert_text((x, y), t, fontsize=10)
    y = top
    for r in rows:
        if r is None:
            y += 12
            continue
        for x, t in r:
            page.insert_text((x, y), t, fontsize=10)
        y += 13
    return doc.tobytes()


def read(rows, **k):
    import quote_text_read
    return quote_text_read.read(paper(rows, **k), 'quotation.pdf')['record']


def read_scan(rows, **k):
    """The same page as if its words came from a scan (what Tesseract would give when it reads exactly these words)."""
    import quote_text_read
    import supplier_document_import
    b = paper(rows, **k)
    doc = supplier_document_import.extract(b, 'quotation.pdf', store=False, with_pages=True, ai=False)
    for p in doc['pages']:
        p['ocr'] = True
    return quote_text_read.read(b, 'quotation.pdf', doc=doc)['record']


def prices(rec):
    """[(from, to, lorry, price)], each price with its own trip"""
    out = []
    for l in rec['lines']:
        if l.get('rate') and not l.get('cond'):
            a = L.away_of(l)
            out.append(((a or {}).get('from') or rec['origin'], (a or {}).get('to') or rec['destination'], L.vehicle_of({**l, 'type': a['name']} if a else l), l['rate']))
    return out


@unittest.skipUnless(pymupdf, 'pymupdf is not here')
class Papers(unittest.TestCase):
    def test_sizes_over_two_lines(self):
        r = read([[(60, 'TRANSPORTATION : KULIM, KEDAH (PB0958)')], None, [(60, 'No.'), (110, 'Type of lorry'), (300, 'Unit'), (400, 'Rate (RM)')],
                  None, [(60, 'a)'), (110, '40 ft, below'), (300, 'TRIP'), (400, '1,450.00')], [(110, '22T')], None, [(60, 'b)'), (110, '24 ft, below'), (300, 'TRIP'), (400, '1,350.00')], [(110, '10T')],
                  None, [(60, 'c)'), (110, '11 ft, below'), (300, 'TRIP'), (400, '750.00')], [(110, '1T')], None, None, [(60, 'Additional pick up point(s)')], [(110, '40ft'), (400, '200.00')], [(110, '10T'), (400, '100.00')], None,
                  [(60, 'The price given above does not include tax. Each rate will be subject to a 6% tax (SST).')], [(60, 'Transportation charges are excluding handling charge and storage. *Additional services will be provided as agreed.')]])
        self.assertEqual([x[2:] for x in prices(r)], [('40ft', 1450.0), ('10T', 1350.0), ('1T', 750.0)])
        self.assertEqual((r['destination'], r['project'], r['mode'], r['sstPercent'], r['supplier']), ('Kulim, Kedah', 'PB0958', 'Land', 6.0, 'Orion Lavish Trading'))
        self.assertEqual([(l['rate'], l['cond']) for l in r['lines'] if l.get('cond')], [(200.0, 'if'), (100.0, 'if')])
        self.assertEqual(r['excludes'], ['Handling charge', 'Storage'])

    def test_every_row_its_own_trip(self):
        head = [(60, 'NO'), (90, 'FROM'), (210, 'TO'), (330, 'TYPE OF LORRY'), (430, 'UOM'), (480, 'RATE')]
        r = read([head, None, [(60, '1'), (90, 'Boilermech, Subang'), (210, 'Kulim, Kedah'), (330, '10T, 24ft'), (430, 'TRIP'), (480, 'RM 1,250.00')],
                  None, [(60, '2'), (90, 'Boilermech, Subang'), (210, 'Taiping, Perak'), (330, '10T, 24ft'), (430, 'TRIP'), (480, 'RM 890.00')],
                  None, [(60, '3'), (90, 'Rawang, Selangor'), (210, 'Taiping, Perak'), (330, '40ft, 20T'), (430, 'TRIP'), (480, 'RM 1,150.00')], None, None, [(60, 'The price does not include tax. Subject to SST 6%.')]])
        self.assertEqual(prices(r), [('Boilermech, Subang', 'Kulim, Kedah', '10T', 1250.0), ('Boilermech, Subang', 'Taiping, Perak', '10T', 890.0), ('Rawang, Selangor', 'Taiping, Perak', '40ft', 1150.0)])
        self.assertEqual([bool(l.get('alt')) for l in r['lines'] if not l.get('cond')], [False, True, True])

    def test_a_column_with_the_route(self):
        r = read([[(60, 'NO'), (90, 'ROUTE'), (330, 'LORRY'), (480, 'RATE (RM)')], None, [(60, '1'), (90, 'Subang - Kulim'), (330, '10T'), (480, '1,250.00')], None, [(60, '2'), (90, 'Subang - Taiping'), (330, '10T'), (480, '890.00')],
                  None, [(60, '3'), (90, 'Rawang - Kulim'), (330, '10T'), (480, '1,180.00')]])
        self.assertEqual(prices(r), [('Subang', 'Kulim', '10T', 1250.0), ('Subang', 'Taiping', '10T', 890.0), ('Rawang', 'Kulim', '10T', 1180.0)])

    def test_a_sentence_for_every_trip(self):
        r = read([[(60, 'Item'), (90, 'DESCRIPTION'), (480, 'AMOUNT')], None, [(60, '1'), (90, 'Transport from Klang to Example Mill, Kulim by 10T lorry'), (480, 'RM 1,250.00')],
                  None, [(60, '2'), (90, 'Transport from Klang to Example Glove Sdn Bhd, Segamat by 40'), (480, 'RM 1,870.00')], [(90, 'ft, 20T lorry')]])
        self.assertEqual([x[1:] for x in prices(r)], [('Kulim', '10T', 1250.0), ('Segamat', '40ft', 1870.0)])

    def test_a_table_with_the_lorries_on_top(self):
        r = read([[(60, 'LORRY RATES FROM RAWANG')], None, [(60, 'DESTINATION'), (260, '3 TON'), (350, '10 TON'), (440, '40FT TRAILER')], None, [(60, 'Ipoh'), (260, '450.00'), (350, '700.00'), (440, '980.00')],
                  None, [(60, 'Kulim'), (260, '780.00'), (350, '1,150.00'), (440, '1,480.00')]])
        self.assertEqual(r['origin'], 'Rawang')
        self.assertEqual([x[1:] for x in prices(r)], [('Ipoh', '3T', 450.0), ('Ipoh', '10T', 700.0), ('Ipoh', '40ft', 980.0), ('Kulim', '3T', 780.0), ('Kulim', '10T', 1150.0), ('Kulim', '40ft', 1480.0)])

    def test_more_ways_to_write_a_list(self):
        title = [[(60, 'TRANSPORT RATES FROM RAWANG')], None]
        four = [('Kulim', '10T', 1150.0), ('Ipoh', '10T', 850.0), ('Kulim', '40ft', 1450.0), ('Ipoh', '40ft', 1150.0)]
        say = lambda r: sorted((d.split(',')[0], c, v) for _, d, c, v in prices(r))      # noqa: E731
        for name, rows in {
            'the lorry over its places': [[(60, 'DESTINATION'), (400, 'RATE (RM)')], None, [(60, '10 TON LORRY')], [(60, 'Kulim, Kedah'), (400, '1,150.00')], [(60, 'Ipoh, Perak'), (400, '850.00')], None,
                                          [(60, '40FT TRAILER')], [(60, 'Kulim, Kedah'), (400, '1,450.00')], [(60, 'Ipoh, Perak'), (400, '1,150.00')]],
            'said with a colon': [[(60, 'Lorry size : 10 ton')], [(60, 'Kulim, Kedah'), (400, 'RM 1,150.00')], [(60, 'Ipoh, Perak'), (400, 'RM 850.00')], None, [(60, 'Lorry size : 40ft trailer')], [(60, 'Kulim, Kedah'), (400, 'RM 1,450.00')], [(60, 'Ipoh, Perak'), (400, 'RM 1,150.00')]],
            'the places on top': [[(60, 'LORRY'), (200, 'KULIM'), (300, 'IPOH')], None, [(60, '10 TON'), (200, '1,150.00'), (300, '850.00')], [(60, '40FT TRAILER'), (200, '1,450.00'), (300, '1,150.00')]],
            'two lorries in a row': [[(60, 'DESTINATION'), (250, 'LORRY'), (400, 'RATE (RM)')], None, [(60, 'Kulim, Kedah'), (250, '10T / 40ft'), (400, '1,150.00 / 1,450.00')], [(60, 'Ipoh, Perak'), (250, '10T / 40ft'), (400, '850.00 / 1,150.00')]],
            'how far it is': [[(60, 'NO'), (90, 'DESTINATION'), (220, 'KM'), (300, '10 TON'), (400, '40FT')], None, [(60, '1'), (90, 'Kulim, Kedah'), (220, '350'), (300, '1,150.00'), (400, '1,450.00')],
                              [(60, '2'), (90, 'Ipoh, Perak'), (220, '205'), (300, '850.00'), (400, '1,150.00')]]}.items():
            r = read(title + rows)
            self.assertEqual((say(r), r['origin'], r['mode'], r.get('unread') or []), (sorted(four), 'Rawang', 'Land', []), name)
        r = read([[(60, 'Transport from Subang to Example Mill, Kulim, Kedah')], None, [(60, 'Lorry : 10 ton, 24 ft')], [(60, 'Price : RM 1,150.00 per trip')]])
        self.assertEqual([(l['type'], l['rate']) for l in r['lines']], [('Lorry 10 ton, 24 ft', 1150.0)])

    def scan(self, *lines):
        """Rows as a scan gives them, each at its own height: (y, (x, text), …)"""
        from quote_text_read import Row
        rows = [Row([{'t': t, 'x0': x, 'x1': x + 5.2 * len(t)} for x, t in cells], page=1, y=y, ocr=True) for y, *cells in lines]
        return quote_lorry.better({'mode': 'Land', 'lines': [], 'supplier': 'Orion Lavish Trading'}, {}, rows)

    def test_as_a_scan_gives_them(self):
        say = lambda r: [(l['description'], l['rate']) for l in r['lines']]      # noqa: E731
        # the headings at three heights, the spaces lost, a price to come
        r = self.scan((225, (469, 'RATE')), (231, (224, 'DESCRIPTION')), (239, (472, '(RM)')), (256, (81, 'Transport from Shah Alam to Example Mill, Taiping, Perak by 20T,'), (456, 'RM')), (270, (82, '40ft lorry'), (457, '1,265.00')),
                      (288, (81, 'Transport from Rawang to Example Mill, Kulim, Kedah by3ton'), (456, 'Tobe')), (301, (82, 'lorry'), (456, 'advised')),
                      (319, (81, 'Transport from Shah Alam to Example Mill, Kulim, Kedahby3'), (457, 'RM')), (333, (82, 'ton lorry'), (458, '1,100.00')),
                      (351, (81, 'Transport from Subang to Example Mill, Kulim, Kedah by 10'), (457, 'RM')), (365, (82, 'ton lorry'), (458, '1,655.00')))
        self.assertEqual((r['origin'], r['destination']), ('Shah Alam', 'Taiping, Perak'))
        self.assertEqual(say(r), [('20T, 40ft lorry', 1265.0), ('Lorry 3ton from Rawang to Kulim, Kedah', None), ('3 ton lorry to Kulim, Kedah', 1100.0), ('10 ton lorry from Subang to Kulim, Kedah', 1655.0)])
        # two headings in one cell; the lorries without a heading, one of them at the right of its column
        r = self.scan((230, (84, 'No. Loading'), (190, 'Unloading'), (300, 'UOM'), (460, 'RATE (RM)')), (260, (84, '1'), (110, 'KLANG'), (190, 'KULIM, KEDAH'), (300, 'TRIP'), (370, '20ft'), (460, '1,150.00')),
                      (290, (84, '2'), (110, 'KLANG'), (190, 'IPOH, PERAK'), (300, 'TRIP'), (370, '40 ft, 20T'), (460, '1,245.00')), (320, (84, '3'), (110, 'RAWANG'), (190, 'IPOH, PERAK'), (300, 'TRIP'), (398, '10T'), (460, '850.00')))
        self.assertEqual((r['origin'], r['destination'], say(r)), ('Klang', 'Kulim, Kedah', [('Lorry 20ft', 1150.0), ('Lorry 40 ft, 20T to Ipoh, Perak', 1245.0), ('Lorry 10T from Rawang to Ipoh, Perak', 850.0)]))
        # a row whose price is lost names no trip but its own
        r = self.scan((240, (84, 'NO'), (220, 'Journey'), (395, 'LORRY'), (470, 'Price')), (270, (84, '1'), (110, 'SUBANG JAYA —- EXAMPLE MILL, KULIM, KEDAH'), (395, '40FT TRAILER'), (470, '1,965.00')), (296, (110, 'SUBANG JAYA — EXAMPLE MILL, SEGAMAT, JOHOR'), (395, '10 ton'), (470, 'RM')))
        self.assertEqual((r['destination'], say(r)), ('Kulim, Kedah', [('40ft trailer', 1965.0), ('Lorry 10 ton to Segamat, Johor', None)]))
        # no lorry of 46 ft, and one price with sen among the others: said
        r = self.scan((240, (84, 'DESTINATION'), (300, 'LORRY'), (470, 'RATE (RM)')), (270, (84, 'KULIM, KEDAH'), (300, '20T, 46ft'), (470, '1,965.00')), (300, (84, 'IPOH, PERAK'), (300, '10T'), (470, '233.80')), (330, (84, 'MUAR, JOHOR'), (300, '10T'), (470, '980.00')))
        self.assertEqual([bool(l.get('_nosize')) for l in r['lines']], [True, True, False])
        self.assertEqual([quote_lorry._mend(t) for t in ('20T, 40)', '5T, 17', '10T')], ['20T, 40ft', '5T, 17ft', '10T'])

    def test_a_price_in_no_fee_is_said(self):
        from quote_text_read import Row
        rows = [Row([{'t': t, 'x0': x, 'x1': x + 5 * len(t)} for x, t in cells], y=y) for y, *cells in ((200, (84, 'DESTINATION'), (300, 'LORRY'), (380, 'KM'), (470, 'RATE (RM)')), (230, (84, 'Kulim'), (300, '10T'), (380, '350.00'), (470, '1,150.00')), (260, (84, 'Ipoh'), (300, '3T'), (380, '205.00'), (470, '480.00')),
                                                                                           (290, (380, 'SST 6%'), (470, '97.80')), (320, (380, 'TOTAL'), (470, '1,727.80')))]
        out = {'mode': 'Land', 'lines': [{'rate': 1150.0, 'qty': None, 'amount': None}], 'quotedTotal': {}}
        self.assertEqual([u['amount'] for u in quote_lorry._left(out, rows)], ['RM 480.00'])
        self.assertEqual(quote_lorry._left({**out, 'lines': out['lines'] + [{'rate': 480.0}]}, rows), [])
        self.assertEqual(quote_lorry._left({**out, 'mode': 'LCL'}, rows), [], 'another kind of quotation')

    def test_the_trip_said_once_for_all_its_lorries(self):
        r = read([[(60, 'Bil'), (90, 'Butiran'), (380, 'Jenis Lori'), (480, 'Harga (RM)')], None, [(60, '1'), (90, 'Penghantaran dari Shah Alam ke Taiping, Perak'), (380, 'Lori 3 tan'), (480, '280.00')], None, [(60, '2'), (380, 'Trailer 45 kaki'), (480, '490.00')]])
        self.assertEqual((prices(r), r.get('unsure')), ([('Shah Alam', 'Taiping, Perak', '3T', 280.0), ('Shah Alam', 'Taiping, Perak', '45ft', 490.0)], None))

    def test_cells_that_touch(self):
        """three cells read as one; the prices of a row in one cell"""
        r = read([[(80, 'Origin'), (170, 'Destination'), (310, 'LORRY SIZE'), (400, 'UOM'), (450, 'RATE (RM)')], None, [(80, 'SHAH ALAM'), (170, 'LUMUT, PERAK'), (310, '40 ft, below 22T'), (400, 'per trip'), (450, 'RM2,615.00')],
                  None, [(80, 'SHAH ALAM    NIBONG TEBAL, PENANG     40FT TRAILER'), (400, 'per trip'), (450, 'RM2,105.00')]])
        self.assertEqual(prices(r), [('Shah Alam', 'Lumut, Perak', '40ft', 2615.0), ('Shah Alam', 'Nibong Tebal, Penang', '40ft', 2105.0)])
        self.assertEqual([quote_lorry._half_a_name(p) for p in ('TEBAL, Penang', 'Nibong Tebal, Penang', 'Kulim', 'Subang', 'Site', '')], [True, False, False, False, False, False])
        r = read([[(60, 'LORRY RATES FROM RAWANG')], None, [(150, 'Area'), (300, '10T'), (350, '5T'), (400, '1 ton'), (450, '40FT')], None, [(80, 'Example Mill, Nibong Tebal'), (300, '1,800.00 1,440.00 990.00 2,520.00')], None, [(80, 'Kulim'), (300, '1,200.00'), (350, '960.00'), (400, '660.00'), (450, '1,680.00')]])
        self.assertEqual([x[1:] for x in prices(r)], [('Nibong Tebal', c, v) for c, v in (('10T', 1800.0), ('5T', 1440.0), ('1T', 990.0), ('40ft', 2520.0))] + [('Kulim', c, v) for c, v in (('10T', 1200.0), ('5T', 960.0), ('1T', 660.0), ('40ft', 1680.0))])

    def test_the_low_loader_is_called_one(self):
        """1D47: a price beside "Lorry", and a paper that says low loader: in the description, over the table, by another spelling"""
        head = [[(60, 'No.'), (160, 'Description'), (300, 'Type of'), (370, 'Qty.'), (410, 'Unit'), (450, 'Unit Rate'), (520, 'Total (RM)')], [(300, 'Lorry'), (450, '(RM)')], None]
        form = lambda size, desc='Transportation Charges': [*head, [(60, '1'), (75, desc)], [(75, 'From : Boilermech Sdn Bhd')], [(75, 'To : Kilang Sawit Example')], None,
                                                            [(60, 'a)'), (300, size), (370, '1'), (410, 'Trip'), (450, '3,300.00'), (520, '3,300.00')], None, [(75, 'Remark:')], [(75, 'Validity : 30 days')]]
        for rows in (form('Low loader'), form('LOWBED'), form('Lorry', 'Low loader transportation'), form('', 'Transportation Charges - Low Loader'), [[(60, 'RE : QUOTATION FOR LOW LOADER')], None, *form('')], form('L/Loader'), form('Lo-loader')):
            for r in (read(rows), read_scan(rows)):
                self.assertEqual([(L.vehicle_of(l), l['rate']) for l in r['lines']], [('low loader', 3300.0)], rows)
                self.assertFalse(re.search('From|Kilang', r['lines'][0]['type']), r['lines'][0]['type'])
        r = read([[(60, 'Low loader: not included')], None, *form('Lorry')])
        self.assertEqual([L.vehicle_of(l) for l in r['lines']], [''])

    def test_two_lorries_together_are_not_one(self):
        r = read([[(60, 'Transport from Subang to Example Mill, Kulim, Kedah')], None, [(60, 'Option 1'), (140, '40ft trailer'), (400, 'RM 2,300.00')], [(60, 'Option 2'), (140, '2 x 10 ton lorry'), (400, 'RM 2,600.00')]])
        self.assertEqual([(l['type'], l['rate'], L.vehicle_of(l)) for l in r['lines']], [('40ft trailer', 2300.0, '40ft'), ('2 x 10 ton lorry', 2600.0, '2 x 10T')])
        r = read([[(60, 'Transport from Subang to Example Mill, Kulim, Kedah')], None, [(60, '2 x 10 ton lorry'), (400, 'RM 1,300.00 each')], [(60, '3 units 40ft trailer'), (400, 'RM 6,900.00')]])
        self.assertEqual([(l['type'], l['rate'], l.get('qty'), L.vehicle_of(l)) for l in r['lines']], [('10 ton lorry', 1300.0, 2.0, '10T'), ('3 x 40ft trailer', 6900.0, None, '3 x 40ft')])
        want = {'2 x 10 ton lorry': '2 x 10T', '2 x low loader 35T, 40ft': '2 x 40ft low loader', '2 x lorry 40ft to Ipoh': '2 x 40ft', 'No. 2 10T lorry': '10T', 'Lorry 10T x 2 trips': '10T', 'Lorry 24ft x 8ft': '24ft'}
        self.assertEqual({t: L.vehicle_of({'type': t, 'uom': 'TRIP'}) for t in want}, want)
        self.assertEqual((L.name('LORRY 2 x 10T'), L.order('LORRY 10T') < L.order('LORRY 2 x 10T') < L.order('LORRY 11T')), ('Lorry 2 x 10T', True))
        if NODE:
            got = node('const C=require("./quote_record_calc.js");console.log(JSON.stringify(%s.map(t=>[C.vehicleOf({type:t,uom:"TRIP"},"LORRY"),C.loadName("LORRY "+C.vehicleOf({type:t,uom:"TRIP"},"LORRY"))])))' % json.dumps(list(want)))
            self.assertEqual(got, [[v, L.name('LORRY ' + v)] for v in want.values()])

    def test_a_lorry_without_a_price_is_no_price_for_it(self):
        line = lambda t, v, c=None: {'type': t, 'uom': 'TRIP', 'rate': v, 'cond': c}      # noqa: E731
        self.assertEqual(L.loads({'mode': 'Land', 'lines': [line('Lorry 10T', 700), line('Lorry 5T', None, 'tba'), line('Lorry 3T', ''), line('Lorry 40ft', '1,960.00')]}), ['LORRY 10T', 'LORRY 40ft'])
        self.assertEqual(L.loads({'mode': 'Land', 'lines': [line('Lorry 5T', None, 'tba')]}), ['LORRY'])

    def test_an_open_price_under_a_lorry_on_top(self):
        def table(a, b, way=read):
            return way([[(60, 'LORRY RATES FROM RAWANG')], None, [(60, 'DESTINATION'), (260, '3 TON'), (350, '10 TON'), (440, '40FT TRAILER')], None, [(60, 'Ipoh'), (260, a), (350, '700.00'), (440, '980.00')],
                        None, [(60, 'Kulim'), (260, '780.00'), (350, b), (440, '1,480.00')], None, [(60, 'Muar'), (260, '510.00'), (350, '950.00'), (440, '1,280.00')]])
        opened = lambda r: [(l['type'], l['cond']) for l in r['lines'] if not l.get('rate')]      # noqa: E731
        want = [('Ipoh', '10T', 700.0), ('Ipoh', '40ft', 980.0), ('Kulim', '3T', 780.0), ('Kulim', '40ft', 1480.0), ('Muar', '3T', 510.0), ('Muar', '10T', 950.0), ('Muar', '40ft', 1280.0)]
        r = table('450.00', 'TBA')
        self.assertEqual(([x[1:] for x in prices(r)], opened(r)), ([('Ipoh', '3T', 450.0)] + want, [('Lorry 10 ton to Kulim', 'tba')]))
        r = table('-', '-')
        self.assertEqual(([x[1:] for x in prices(r)], opened(r)), (want, []))
        r = table('4S0.O0', '1,150.00', read_scan)                              # a scan lost a price: said, and its rubbish is no part of the place
        self.assertEqual((r['destination'], opened(r), [u['amount'] for u in r['unsure']]), ('Ipoh', [('Lorry 3 ton', 'tba')], ['no price']))

    def test_places_in_two_lines_beside_their_prices(self):
        """a cell of two lines, its prices half a line lower and higher: each line belongs to the prices it stands by"""
        import quote_text_read
        doc = pymupdf.open()
        page = doc.new_page()
        for y, x, t in ((60, 60, 'ORION LAVISH TRADING (NS0012345-A)'), (120, 60, 'To : BOILERMECH SDN BHD'), (120, 380, 'Ref : OLT26-M028'), (134, 380, 'Date : 13/12/2026'), (170, 60, 'LORRY RATES FROM RAWANG, SELANGOR'),
                        (200, 80, 'DESTINATION'), (200, 260, '3 TON'), (200, 350, '10 TON'), (200, 440, '40FT TRAILER'),
                        (222, 60, 'EXAMPLE GLOVE SDN BHD,'), (228, 260, '450.00'), (228, 350, '700.00'), (228, 440, '980.00'), (235, 60, 'IPOH, PERAK'),
                        (256, 60, 'EXAMPLE MILL, GUA MUSANG,'), (262, 260, '780.00'), (262, 350, '1,150.00'), (262, 440, '1,480.00'), (269, 60, 'KELANTAN'),
                        (292, 60, 'KULIM, KEDAH'), (292, 260, '620.00'), (292, 350, '950.00'), (292, 440, '1,250.00'), (330, 60, 'Thank you.')):
            page.insert_text((x, y), t, fontsize=10)
        r = quote_text_read.read(doc.tobytes(), 'quotation.pdf')['record']
        self.assertEqual([(x[1].split(',')[0], x[2], x[3]) for x in prices(r)], [('Ipoh', '3T', 450.0), ('Ipoh', '10T', 700.0), ('Ipoh', '40ft', 980.0), ('Gua Musang', '3T', 780.0), ('Gua Musang', '10T', 1150.0), ('Gua Musang', '40ft', 1480.0),
                                                                                ('Kulim', '3T', 620.0), ('Kulim', '10T', 950.0), ('Kulim', '40ft', 1250.0)])

    def test_a_row_whose_price_is_open(self):
        """"To be advised", "-", nothing: its lorry and its place are not given to the price of the next row"""
        for no in (True, False):
            for open_ in ('To be advised', '-', 'TBA', 'On request', ''):
                row = lambda n, a, b, c, v: [(60, n)] * no + [(90, a), (210, b), (330, c)] + ([(480, v)] if v else [])      # noqa: E731, B023
                r = read([[(60, 'NO')] * no + [(90, 'FROM'), (210, 'TO'), (330, 'TYPE OF LORRY'), (480, 'RATE (RM)')], None, row('1', 'Subang', 'Kulim, Kedah', '10T', '1,250.00'), None, row('2', 'Subang', 'Taiping, Perak', '40ft', open_),
                          None, row('3', 'Rawang', 'Ipoh, Perak', '3T', '650.00'), None, row('4', 'Subang', 'Muar, Johor', '10T', '980.00')])
                self.assertEqual(prices(r), [('Subang', 'Kulim, Kedah', '10T', 1250.0), ('Rawang', 'Ipoh, Perak', '3T', 650.0), ('Subang', 'Muar, Johor', '10T', 980.0)], (no, open_))

    def test_no_row_is_left_out_in_silence(self):
        """a lorry or a price that cannot be read stays on the form with its mark; it takes nothing from the row above it"""
        def table(*cells, end=()):
            out = [[(60, 'TRANSPORTATION : KULIM, KEDAH (PB0958)')], None, [(60, 'No.'), (110, 'Type of lorry'), (300, 'Unit'), (400, 'Rate (RM)')], None]
            for i, (size, v) in enumerate(cells):
                out += [[(60, 'abcdefgh'[i] + ')')] + ([(110, size)] if size else []) + [(300, 'TRIP')] + ([(400, v)] if v else []), None]
            return out + list(end)
        say = lambda r: [(l['type'], l.get('rate'), l.get('cond') or '') for l in r['lines']]      # noqa: E731
        marks = lambda r: [(u['amount'], u['text']) for u in r.get('unsure') or []]      # noqa: E731
        good = [('3T, 14ft', '810.00'), ('10T, 24ft', '1,130.00'), ('40ft', '1,460.00')]
        fees = [('Lorry 3T, 14ft', 810.0, ''), ('Lorry 10T, 24ft', 1130.0, ''), ('Lorry 40ft', 1460.0, '')]
        r = read_scan(table(good[0], ('S7,I/k', '920.00'), *good[1:]))
        self.assertEqual((say(r), marks(r)), ([fees[0], ('Lorry', 920.0, ''), *fees[1:]], [('920.00', 'Lorry')]))
        self.assertEqual([bool(l.get('alt')) for l in r['lines']], [False, True, True, True])
        for lost in ('9Z0.O0', ''):
            r = read_scan(table(good[0], ('5T, 17ft', lost), *good[1:]))
            self.assertEqual((say(r), marks(r)), ([fees[0], ('Lorry 5T, 17ft', None, 'tba'), *fees[1:]], [('no price', 'Lorry 5T, 17ft')]), lost)
        r = read_scan(table(good[0], ('5T, 17ft', '20.00'), *good[1:]))
        self.assertEqual(marks(r), [('20.00', 'Lorry 5T, 17ft')])
        r = read(table(good[0], ('5T, 17ft', 'To be advised'), *good[1:]))
        self.assertEqual((say(r), marks(r)), ([fees[0], ('Lorry 5T, 17ft', None, 'tba'), *fees[1:]], []))
        r = read(table(good[0], ('5T, 17ft', ''), *good[1:]))
        self.assertEqual(say(r), fees)
        r = read(table(good[0], ('Weekend delivery', '200.00'), *good[1:]))
        self.assertEqual(say(r), [*fees, ('Weekend delivery', 200.0, 'if')])
        for way in (read, read_scan):                                         # the sum of the prices is no price
            r = way(table(*good, end=([(400, '3,400.00')],)))
            self.assertEqual((say(r), marks(r)), (fees, []))

    def test_a_row_without_a_price_is_a_row(self):
        """no numbers, two lines in a cell: its lines stand together, apart from the other rows"""
        head = [(60, 'DESCRIPTION'), (480, 'RATE (RM)')]
        r = read([head, None, [(60, 'Transport from Rawang to Example Mill, Taiping by 3')], [(60, 'ton lorry')],
                  None, [(60, 'Transport from Rawang to Example Mill, Taiping by'), (480, 'RM')], [(60, '20T, 40ft lorry'), (480, '1,450.00')],
                  None, [(60, 'Transport from Rawang to Example Mill, Kulim by 3'), (480, 'RM')], [(60, 'ton lorry'), (480, '800.00')],
                  None, [(60, 'Transport from Rawang to Example Mill, Ipoh by 10'), (480, 'To be')], [(60, 'ton lorry'), (480, 'advised')], None, None, [(60, 'Additional pick up point : RM 100.00 per point')]])
        self.assertEqual(prices(r), [('Rawang', 'Taiping', '40ft', 1450.0), ('Rawang', 'Kulim', '3T', 800.0)])
        self.assertEqual([(l['type'], l['cond']) for l in r['lines'] if not l.get('rate')], [('10 ton lorry to Ipoh', 'tba')])
        self.assertEqual((r.get('unread') or [], r['supplier']), ([], 'Orion Lavish Trading'))

    def test_a_row_without_a_price_does_not_name_the_trip(self):
        r = read([[(130, 'Route'), (330, 'LORRY'), (480, 'RATE (RM)')], None, [(60, 'NILAI - MUAR, JOHOR'), (330, '3 ton'), (480, '-')], None, [(60, 'SUBANG - KUANTAN, PAHANG'), (330, '20T, 40ft'), (480, '2,520.00')],
                  None, [(60, 'SUBANG - KUANTAN, PAHANG'), (330, '10 ton'), (480, '805.00')]])
        self.assertEqual((r['origin'], r['destination']), ('Subang', 'Kuantan, Pahang'))
        self.assertEqual([x[2:] for x in prices(r)], [('40ft', 2520.0), ('10T', 805.0)])

    def test_prices_at_the_left_under_headings_in_the_middle(self):
        r = read([[(60, 'LORRY RATES FROM RAWANG')], None, [(150, 'Area'), (310, '40ft'), (442, '1 ton')], None, [(84, 'TAIPING'), (248, '1,120.00'), (398, '440.00')], None, [(84, 'KULIM'), (248, '1,260.00'), (398, '500.00')]])
        self.assertEqual([x[1:] for x in prices(r)], [('Taiping', '40ft', 1120.0), ('Taiping', '1T', 440.0), ('Kulim', '40ft', 1260.0), ('Kulim', '1T', 500.0)])

    def test_who_quotes(self):
        from quote_text_read import Row
        def head(*lines, foot=()):
            rows, y = [], 60
            for t in [*lines, 'To : BOILERMECH SDN BHD', 'LORRY  10T  Kulim  1,250.00', 'Thank you.', *foot]:
                y += t[0] if isinstance(t, tuple) else 14
                rows.append(Row([{'t': x, 'x0': 60 + 300 * i, 'x1': 60 + 300 * i + 5 * len(x)} for i, x in enumerate((t[1] if isinstance(t, tuple) else t).split(' | '))], y=y))
            return quote_lorry.letterhead(rows)
        home = 'No 12, Jalan Contoh 3, 40000 Shah Alam'
        for said, lines, foot in (
                ('Orion Lavish Trading', ['ORION LAVISH TRADING (201901001234)', home], ()),
                ('88 Example Movers', ['88 Example Movers', '(Co. Reg. No. : 202001012345 (1365432-X))', home], ()),
                ('Orion & Sons', ['ORION & SONS | ' + home, 'Tel : 03-1234 5678'], ()),
                ('Beta Lorry Transport Sdn Bhd', ['BETA LORRY TRANSPORT SDN | ' + home, (18, 'BHD')], ()),
                ('Example Heavy Haulage & Crane Services', ['Example Heavy Haulage & Crane | ' + home, (20, 'Services | Tel : 03-1234 5678')], ()),
                ('Example Lorry Rental', [home, 'Tel : 03-1234 5678'], ('Yours faithfully,', 'For and on behalf of', 'Example Lorry Rental', 'Alex')),
                ('Omega Global Ventures', [home], ('Yours faithfully,', 'For OMEGA GLOBAL VENTURES', 'Alex')),
                ('Syarikat Pengangkutan Alex', [home], ('Yours faithfully,', 'SYARIKAT PENGANGKUTAN ALEX')),
                ('', [home, 'Tel : 03-1234 5678'], ('Yours faithfully,', 'Alex Orion')),                       # a person or a company: not guessed
                ('', ['LORRY TRANSPORT RATES', home], ('Yours faithfully,', 'For Boilermech Sdn Bhd'))):
            self.assertEqual(head(*lines, foot=foot), said, lines)

    def test_a_customer_in_the_list_does_not_quote(self):
        r = read([[(60, home)] for home in ('No 12, Jalan Contoh 3, 40000 Shah Alam', 'Tel : 03-1234 5678')] + [None, [(60, 'To : BOILERMECH SDN BHD')], [(60, 'LORRY RATES FROM RAWANG')], None, [(60, 'DESTINATION'), (330, 'LORRY'), (480, 'RATE (RM)')],
                 None, [(60, 'Example Glove Sdn Bhd, Kulim'), (330, '10T'), (480, '1,250.00')], None, [(60, 'Example Mill Sdn Bhd, Taiping'), (330, '10T'), (480, '890.00')], None, [(60, 'Thank you.')], [(60, 'Alex')]], top=60, head=False)
        self.assertEqual((r.get('supplier') or '', [x[1:] for x in prices(r)]), ('', [('Kulim', '10T', 1250.0), ('Taiping', '10T', 890.0)]))

    def test_a_crane_among_the_lorries(self):
        r = read([[(60, 'NO'), (90, 'DESCRIPTION'), (380, 'UNIT'), (480, 'RATE (RM)')], None, [(60, '1'), (90, 'Lorry 10 ton'), (380, 'trip'), (480, '1,150.00')], None, [(60, '2'), (90, 'Mobile crane 25 ton'), (380, 'day'), (480, '1,800.00')],
                  None, [(60, '3'), (90, 'Trailer 40ft'), (380, 'trip'), (480, '1,450.00')], None, [(60, '4'), (90, 'Forklift 3 ton'), (380, 'day'), (480, '450.00')]])
        self.assertEqual(sorted((l['type'], l['rate'], l['uom']) for l in r['lines']), [('Forklift 3 ton', 450.0, 'DAY'), ('Lorry 10 ton', 1150.0, 'TRIP'), ('Mobile crane 25 ton', 1800.0, 'DAY'), ('Trailer 40ft', 1450.0, 'TRIP')])

    def test_a_lorry_by_the_day(self):
        r = read([[(60, 'NO'), (90, 'TYPE OF LORRY'), (420, 'RATE PER DAY (RM)')], None, [(60, '1'), (90, 'Lorry 10 ton'), (430, '650.00')], None, [(60, '2'), (90, 'Lorry 3 ton'), (430, '380.00')]])
        self.assertEqual([(l['type'], l['rate'], l['uom']) for l in r['lines']], [('Lorry 10 ton', 650.0, 'DAY'), ('Lorry 3 ton', 380.0, 'DAY')])

    def test_the_first_line_of_a_row_is_no_heading(self):
        say = lambda r: [(l['description'], l['rate']) for l in r['lines']]      # noqa: E731
        r = self.scan((241, (85, 'NO'), (137, 'Loading'), (263, 'Unloading'), (372, 'Capacity'), (427, 'UOM'), (477, 'RATE')),
                      (263, (211, 'Alex Palm Oil Mill, Kulim,'), (423, 'per'), (465, 'RM')), (277, (107, 'Subang Jaya'), (212, 'Kedah'), (373, '1 ton'), (422, 'trip'), (465, '990.00')),
                      (299, (212, 'Example Estate, Kerteh,'), (423, 'per'), (465, 'RM')), (313, (107, 'Nilai'), (211, 'Terengganu'), (373, '1 ton'), (422, 'trip'), (464, '880.00')))
        self.assertEqual((say(r), r['origin'], r['destination']), ([('Lorry 1 ton', 990.0), ('Lorry 1 ton from Nilai to Kerteh, Terengganu', 880.0)], 'Subang Jaya', 'Kulim, Kedah'))
        # two places and the goods that touch, 5T misread before its 17 ft, the same place in every row
        head = (243, (90, 'Origin'), (140, 'Destination'), (200, 'DESCRIPTION'), (336, 'LORRY SIZE'), (419, 'UOM'), (466, 'Price'))
        r = self.scan(head, (260, (80, 'PORT KLANG GUA MUSANG Cargo'), (335, '1 ton'), (412, 'TRIP'), (446, 'RM 445.00')), (279, (81, 'PORT KLANG'), (140, 'DUNGUN'), (200, 'Cargo'), (334, '20T, 40ft'), (412, 'TRIP'), (446, 'RM 2,100.00')),
                      (297, (80, 'PORT KLANG'), (140, 'DUNGUN'), (200, 'Cargo'), (335, 'Si, 17ft'), (412, 'TRIP'), (446, 'RM 1,250.00')))
        self.assertEqual((say(r), r['origin'], r['destination']), ([('Cargo lorry 1 ton', 445.0), ('Cargo lorry 20T, 40ft to Dungun', 2100.0), ('Cargo lorry 5T, 17ft to Dungun', 1250.0)], 'Port Klang', 'Gua Musang'))

    def test_one_price_left_on_a_scan(self):
        # the other row lost its price: it is shown, and its place is not the trip's
        r = self.scan((252, (94, 'PICK UP'), (160, 'DELIVERY'), (248, 'DESCRIPTION'), (352, 'Capacity'), (418, 'UOM'), (474, 'Price')),
                      (296, (84, 'Subang'), (143, 'Example Mill,'), (341, '40FT')), (305, (143, 'Segamat'), (247, 'Cargo'), (416, 'TRIP'), (457, 'RM 2,100.00')), (310, (84, 'Jaya'), (341, 'TRAILER')),
                      (333, (84, 'Subang'), (143, 'Example Estate,')), (340, (247, 'Cargo'), (341, '20T, 40ft'), (416, 'TRIP')), (347, (83, 'Jaya'), (143, 'Bentong')), (375, (78, 'Additional pick up point : RM 100.00 per point')))
        self.assertEqual([(l['description'], l['rate'], l['cond']) for l in r['lines']],
                         [('40ft trailer', 2100.0, ''), ('Lorry 20T, 40ft to Bentong', None, 'tba'), ('Additional pick up point', 100.0, 'if')])
        self.assertEqual((r['origin'], r['destination']), ('Subang Jaya', 'Segamat'))
        # "0% 20T" for 40 ft, 20T: something of the lorry was not understood; a price that was crossed out is no "-"
        head = (250, (86, 'NO'), (195, 'ROUTE'), (335, 'Type of lorry'), (438, 'RATE (RM)'))
        r = self.scan(head, (269, (83, '1'), (114, 'PORT KLANG to TAIPING'), (324, '0% 20T'), (426, '1,265.00')), (288, (83, '2'), (114, 'PRAI to SEGAMAT'), (324, '20T, 40ft'), (426, 'PRAD 209 SS'), (494, '-')),
                      (307, (83, '3'), (114, 'SHAH ALAM to SEGAMAT'), (325, '10 ton'), (426, 'On request')), (327, (83, '4'), (114, 'SUBANG JAYA to SEGAMAT'), (325, '10 ton'), (426, '-')), (346, (83, '5'), (114, 'PRAI to NIBONG TEBAL'), (325, '3 ton'), (426, '890.00')))
        self.assertEqual([(l['description'], l['rate'], bool(l.get('_nosize')), bool(l.get('_garbled'))) for l in r['lines']],
                         [('Lorry 20T', 1265.0, True, False), ('Lorry 20T, 40ft from Prai to Segamat', None, False, True), ('Lorry 10 ton from Shah Alam to Segamat', None, False, False), ('Lorry 3 ton from Prai to Nibong Tebal', 890.0, False, False)])

    def test_what_a_pen_leaves_in_the_cells(self):
        say = lambda r: [(l['description'], l['rate'], bool(l.get('_nosize'))) for l in r['lines'] if not l.get('cond')]      # noqa: E731
        self.assertEqual([quote_lorry._coin(t) for t in ('RMT, 260.00', 'l,260.00', 'RM 1,260.00', 'RM260.00', 'Total, 260.00')], ['RM1,260.00', '1,260.00', 'RM 1,260.00', 'RM260.00', 'Total, 260.00'])
        head = (250, (86, 'NO'), (150, 'From'), (240, 'To'), (335, 'Type of lorry'), (440, 'RATE (RM)'))
        row = lambda y, n, to, size, price: (y, (83, n), (150, 'Klang'), (240, to), (335, size), (440, price))      # noqa: E731
        r = self.scan(head, row(269, '1', 'Kulim, Kedah', '10T, 24ft', '1,150.00 v'), row(288, '2', 'Ipoh, Perak', '40F l TRAILER', 'RMT, 260.00'), row(307, '3', 'Taiping, Perak', '5T, 17ft', 'i -(RM1 RM1,685.00'))
        self.assertEqual(say(r), [('Lorry 10T, 24ft', 1150.0, False), ('40ft trailer to Ipoh, Perak', 1260.0, False), ('Lorry 5T, 17ft to Taiping, Perak', 1685.0, True)])
        # "22T" where the others say "40 ft, below 22T"; a place nobody knows among others that are known
        r = self.scan(head, row(269, '1', 'Kulim, Kedah', '40 ft, below 22T', '1,450.00'), row(288, '2', 'Ipoh, Perak', '22T', '1,260.00'), row(307, '3', 'Gua Mugang', '3 ton', '685.00'), row(326, '4', 'Muar, Johor', '1 ton', '440.00'))
        self.assertEqual([x[2] for x in say(r)], [False, True, True, False])
        # a row whose price and lorry are both lost is a row all the same: its place is not the one above it
        head = (250, (180, 'ROUTE'), (335, 'Type of lorry'), (440, 'RATE (RM)'))
        r = self.scan(head, (269, (83, 'Subang to Kerteh, Terengganu'), (325, '40 ft, below 22T'), (434, '1,500.00')), (287, (83, 'Subang to Kemaman, Terengganu'), (325, '55-77')),
                      (305, (83, 'Subang to Segamat, Johor'), (325, '20 ft'), (433, '770.00')), (323, (83, 'Subang to Muar, Johor'), (325, '1 ton'), (433, '725.00')))
        self.assertEqual([(l['description'], l['rate']) for l in r['lines']], [('Lorry 40 ft, below 22T', 1500.0), ('Lorry to Kemaman, Terengganu', None), ('Lorry 20 ft to Segamat, Johor', 770.0), ('Lorry 1 ton to Muar, Johor', 725.0)])
        self.assertEqual(r['destination'], 'Kerteh, Terengganu')

    def test_a_list_in_a_workbook(self):
        import io

        import openpyxl
        import quote_text_read
        for title in (['NO', 'FROM', 'TO', 'LORRY SIZE', 'UOM', 'RATE (RM)'], ['NO', 'Origin', 'Destination', 'Type of lorry', 'Unit', 'Price']):
            wb = openpyxl.Workbook()
            ws = wb.active
            for row in (['ORION LAVISH TRADING'], ['Ref : OLT26-M027'], ['Date : 13/12/2026'], [], title, [1, 'Boilermech, Subang', 'Gua Musang, Kelantan', '20 ft', 'TRIP', 1150], [2, 'Boilermech, Subang', 'Taiping, Perak', '10T, 24ft', 'TRIP', 'By quotation'],
                        [3, 'Boilermech, Subang', 'Lumut, Perak', '40 ft, 20T', 'TRIP', 2245], [None, 'Klang', 'Lumut, Perak', '3 ton', 'TRIP', 650.5], [], ['Additional pick up point : RM 100.00 per point']):
                ws.append(row)
            b = io.BytesIO()
            wb.save(b)
            r = quote_text_read.read(b.getvalue(), 'rates.xlsx')['record']
            self.assertEqual(sorted(x[1:] for x in prices(r)), [('Gua Musang, Kelantan', '20ft', 1150.0), ('Lumut, Perak', '3T', 650.5), ('Lumut, Perak', '40ft', 2245.0)])
            self.assertEqual([(l['cond'], l['rate']) for l in r['lines'] if l.get('cond')], [('tba', None), ('if', 100.0)] if title[0] == 'NO' and r['lines'][1].get('cond') == 'tba' else [(l['cond'], l['rate']) for l in r['lines'] if l.get('cond')])

    def test_the_boxes_of_a_table_are_still_read(self):
        """mail_html._table is used by page_grid.py too, whose cells know only their lines"""
        import mail_html
        cell = lambda *t: {'lines': list(t), 'wide': 1, 'high': 1, 'tables': 0}      # noqa: E731
        out, _ = mail_html._table([[cell('Ocean freight', 'base rate'), cell('2'), cell('5,783.29')], [cell('THC'), cell('2'), cell('477.07')]])
        self.assertEqual(out, ['Ocean freight base rate\t2\t5,783.29', 'THC\t2\t477.07'])

    def test_proven_only_when_each_lorry_has_one_price_a_trip(self):
        rec = {'mode': 'Land', 'supplier': 'Orion', 'origin': 'Subang', 'destination': 'Kulim', 'quoteDate': '2026-12-01', 'lines': [{'type': 'Lorry 10T', 'uom': 'TRIP', 'rate': 1200.0}, {'type': 'Lorry 10T to Ipoh', 'uom': 'TRIP', 'rate': 800.0, 'alt': True}]}
        self.assertTrue(quote_lorry.sure(rec, '10T 1,200.00\n10T Ipoh 800.00'))
        self.assertFalse(quote_lorry.sure(rec, '10T 1,200.00\n10T Ipoh 800.00\nwaiting 90.00'), 'a price in no fee')
        rec['lines'].append({'type': 'Lorry 10T to Ipoh', 'uom': 'TRIP', 'rate': 900.0, 'alt': True})
        self.assertFalse(quote_lorry.sure(rec, '1,200.00 800.00 900.00'), 'two prices for one lorry on one trip')


# ── a scan: the cells that were not read right, looked at once more ─────────────────────────────────────────────
class Looks(unittest.TestCase):
    def test_two_looks_have_to_agree(self):
        import lorry_look as K
        size = lambda t: next((s[0] for s in [K._size(t)] if s and s[1] <= 1), None)      # noqa: E731
        said = lambda first, more=(): lambda again=False: [[t] for t in (more if again else first)]      # noqa: E731
        self.assertEqual(K._asked(said(['ST. 17ft', '5T, 17ft', 'ol, U7it']), size, [['ST, i7if']])[0][:2], (5.0, 17.0))
        self.assertIsNone(K._asked(said(['ol 17ft', '51 17f', 'x']), size, [['o1, 17ft']]), 'something is printed there that no look has read')
        self.assertIsNone(K._asked(said(['10T', '16T', '18T']), size))
        self.assertEqual(K._asked(said(['Jooh, Perak', 'Ipoh, Perak', 'Jpoh'], ['Ipoh, Perak', 'Tpoh']), K._place)[0], 'Ipoh')
        money = lambda t: t[0] if re.fullmatch(r'[\d,]+\.\d\d', t[0]) else None      # noqa: E731
        self.assertEqual(K._asked(said(['1,745.00', '1,745.00', '3,775.05']), money, sure=2)[0], '1,745.00')
        self.assertIsNone(K._asked(said(['1,745.00', '1,746.00', '1,145.00'], ['1,745.00', '1,146.00']), money, sure=2.5), 'a price that is not sure is none')

    def test_the_number_the_looks_are_nearest_to(self):
        import page_ocr
        self.assertEqual(page_ocr._middle(['OLT26-lM027', 'OLT26-M027', 'OLT26-m027', 'OLT26-M027', 'OLT26-lM027', 'OLT26-Mo027']), 'OLT26-M027')
        for seen in (['QT-1234', 'QT-1284'], ['QT-1234', 'QT-1234', 'PB0958'], []):
            self.assertEqual(page_ocr._middle(seen), '', seen)
        self.assertEqual(page_ocr._REF.search('Ref No : OLT26-M027').group(0), 'OLT26-M027')
        self.assertEqual([quote_lorry._mend(t) for t in ('57,1 7ft', '5T, 1 7 ft', '10T,2 4ft', '40ft', '1 7ft')], ['5T,17ft', '5T, 17 ft', '10T,24ft', '40ft', '1 7ft'])

    @unittest.skipUnless(pymupdf, 'pymupdf is not here')
    def test_a_page_with_cells_misread(self):
        import time

        import invoice_scanner
        import lorry_look
        if not invoice_scanner._tesseract_binary_ready():
            self.skipTest('no Tesseract here')
        from PIL import Image
        doc = pymupdf.open(stream=paper([[(60, 'NO'), (90, 'FROM'), (210, 'TO'), (330, 'TYPE OF LORRY'), (440, 'UOM'), (490, 'RATE (RM)')], None,
                                         [(60, '1'), (90, 'Port Klang'), (210, 'Kulim, Kedah'), (330, '10T, 24ft'), (440, 'TRIP'), (490, '1,250.00')], None,
                                         [(60, '2'), (90, 'Port Klang'), (210, 'Taiping, Perak'), (330, '5T, 17ft'), (440, 'TRIP'), (490, '890.00')], None,
                                         [(60, '3'), (90, 'Rawang'), (210, 'Ipoh, Perak'), (330, '40 ft, 20T'), (440, 'TRIP'), (490, '1,150.00')]]), filetype='pdf')
        page = doc[0]
        pix = page.get_pixmap(dpi=260, alpha=False)
        pic = Image.frombytes('RGB', (pix.width, pix.height), pix.samples).convert('L')
        words = [(w[0], w[1], w[2], w[3], w[4], 90.0) for w in page.get_text('words')]
        y = {t: next(w[1] for w in words if w[4] == t) for t in ('1,250.00', '890.00', '1,150.00')}
        swap = {('5T,', y['890.00']): 'ol,', ('Taiping,', y['890.00']): 'Taibing,', ('Rawang', y['1,150.00']): 'LEG', ('1,150.00', y['1,150.00']): '4 T,15'}
        bad = [w[:4] + (next((v for (t, at), v in swap.items() if w[4] == t and abs(w[1] - at) < 4), w[4]), w[5]) for w in words]
        self.assertEqual(sum(a != b for a, b in zip(words, bad)), 4)
        now, _ = lorry_look.again(bad, [], lambda: (pic, pic), float(page.rect.width), 0.0, time.time() + 30)
        text = ' '.join(w[4] for w in now)
        for t in ('5T, 17ft', 'Taiping, Perak', 'Rawang', '1,150.00', '40 ft, 20T'):
            self.assertIn(re.sub(r'\s', '', t), re.sub(r'\s', '', text))
        self.assertNotIn('LEG', text)
        # a price under a stamp: its row is still a row, and its lorry and place are no part of the ones above and below
        from PIL import ImageDraw
        from quote_pages import lines_from_words
        from quote_text_read import Row
        for lost in ('890.00', '1,250.00'):
            spot, dark = next(w for w in words if w[4] == lost), pic.copy()
            k, d = pic.width / float(page.rect.width), ImageDraw.Draw(dark)
            for i in range(14):
                d.line([(spot[0] + 3 * i) * k, (spot[1] + (i % 3)) * k, (spot[0] + 3 * ((7 * i) % 14)) * k, (spot[3] - (i % 4)) * k], fill=20, width=5)
            left = [w for w in words if w is not spot]
            now, _ = lorry_look.again(left, [], lambda: (dark, dark), float(page.rect.width), 0.0, time.time() + 30)      # noqa: B023
            got = quote_lorry.read([Row(x['cells'], page=1, y=x['y'], ocr=True) for x in lines_from_words([w[:5] for w in now])])
            every = [('Port Klang', 'Kulim, Kedah', '10T', 1250.0, '1,250.00'), ('Port Klang', 'Taiping, Perak', '5T', 890.0, '890.00'), ('Rawang', 'Ipoh, Perak', '40ft', 1150.0, '1,150.00')]
            self.assertEqual([(l['from'], l['to'], l['key'], l['v']) for l in got['lines']], [e[:4] for e in every if e[4] != lost])
            self.assertEqual([(o['from'], o['to'], o['asked']) for o in got['open']], [e[:2] + (False,) for e in every if e[4] == lost])
        self.assertEqual(lorry_look.again([w for w in bad if w[4] not in ('LORRY', 'OF') and 'ft' not in w[4] and 'T' not in w[4]], [], lambda: 1 / 0, 595.0, 0.0, 0)[1], [], 'no list of lorries: nothing is looked at')


    def table(self, more=lambda page: None):
        """Three lorries in a table, as a picture in colour with what a pen or a stamp leaves on it: (the picture, the words that are printed)."""
        from PIL import Image
        doc = pymupdf.open(stream=paper([[(60, 'NO'), (90, 'FROM'), (210, 'TO'), (330, 'TYPE OF LORRY'), (440, 'UOM'), (490, 'RATE (RM)')], None,
                                         [(60, '1'), (90, 'Port Klang'), (210, 'Kulim, Kedah'), (330, '10T, 24ft'), (440, 'TRIP'), (490, '1,250.00')], None,
                                         [(60, '2'), (90, 'Port Klang'), (210, 'Taiping, Perak'), (330, '5T, 17ft'), (440, 'TRIP'), (490, '890.00')], None,
                                         [(60, '3'), (90, 'Rawang'), (210, 'Ipoh, Perak'), (330, '40 ft, 20T'), (440, 'TRIP'), (490, '1,150.00')], None, None, [(60, 'Yours faithfully,')]]), filetype='pdf')
        words = [(w[0], w[1], w[2], w[3], w[4], 90.0) for w in doc[0].get_text('words')]
        more(doc[0])
        pix = doc[0].get_pixmap(dpi=200, alpha=False)
        return Image.frombytes('RGB', (pix.width, pix.height), pix.samples), words

    @unittest.skipUnless(pymupdf, 'pymupdf is not here')
    def test_a_stamp_and_a_pen_are_taken_out_by_their_colour(self):
        import page_image
        import page_ocr
        blue, red = (.17, .24, .62), (.78, .3, .33)
        plain, words = self.table()
        self.assertFalse(page_ocr.coloured(plain))
        y = {w[4]: (w[1] + w[3]) / 2 for w in words}
        alone, _ = self.table(lambda p: p.insert_text((60, 40), 'ORION LAVISH TRADING - lorries for every load', fontsize=11, color=blue))
        self.assertIsNone(page_ocr._over_print(alone), 'a line printed in blue is no stroke of a pen')
        strike = lambda p: p.draw_line((486, y['890.00'] + 1.5), (528, y['890.00'] - 1), color=blue, width=1.2, overlay=False)      # noqa: E731
        ring = lambda p: p.draw_oval(pymupdf.Rect(484, y['1,250.00'] - 9, 538, y['1,250.00'] + 9), color=blue, width=1.2)      # noqa: E731
        stamp = lambda p: [p.draw_rect(pymupdf.Rect(300, y['890.00'] - 12, 400, y['890.00'] + 22), color=red, width=1.6, overlay=False), p.insert_text((306, y['890.00'] + 8), 'RECEIVED', fontsize=17, color=red, overlay=False)]      # noqa: E731
        grey = plain.convert('L')
        for name, put, box in (('a line', strike, (480, y['890.00'] - 8, 535, y['890.00'] + 8)), ('a ring', ring, (478, y['1,250.00'] - 11, 545, y['1,250.00'] + 11)), ('a stamp', stamp, (295, y['890.00'] - 14, 405, y['890.00'] + 24))):
            pic, _ = self.table(put)
            self.assertTrue(page_ocr.coloured(pic), name)
            k = pic.width / 595.0
            dark = lambda im: sum(im.crop(tuple(int(v * k) for v in box)).histogram()[:130])      # noqa: E731, B023
            left, before, was = dark(page_ocr.inkless(pic)), dark(pic.convert('L')), dark(grey)
            self.assertLess(abs(left - was), .22 * was, name + ' is gone, the print under it is not')
            self.assertGreater(before, 1.2 * was, name)
        # a photo in uneven light keeps the colour of such a mark, a page without one is grey as before
        from PIL import Image, ImageChops
        shade = Image.linear_gradient('L').resize(plain.size).point(lambda v: 110 + int(v * .55))
        dim = lambda im: Image.merge('RGB', [ImageChops.multiply(c, shade) for c in im.split()])      # noqa: E731
        self.assertEqual((page_image.even(dim(plain))[0].mode, page_image.even(dim(self.table(stamp)[0]))[0].mode), ('L', 'RGB'))
        # … and a price that was crossed out is to be checked, a ring round one is not
        marks = lambda put: [u[0] for u in page_ocr._crossed_out(self.table(put)[0], words, [], 595.0, 0.0)]      # noqa: E731
        self.assertEqual((marks(strike), marks(ring), marks(lambda p: None)), (['890.00'], [], []))
        stripe = lambda p: p.draw_rect(pymupdf.Rect(480, y['890.00'] - 8, 535, y['890.00'] + 8), color=None, fill=(1, .95, .3), overlay=False)      # noqa: E731
        self.assertEqual(marks(stripe), [], 'a marker crosses nothing out')
        # the same on a grey scan: a line through a figure, whatever its colour; an underline is none, and no figure has one of its own
        black = lambda a, b: self.table(lambda p: p.draw_line((486, y['890.00'] + a), (528, y['890.00'] + b), color=(.1, .1, .1), width=1))[0].convert('L')      # noqa: E731
        lined = lambda im: [w[4] for w in page_ocr._lined(im, words, 595.0, 0.0)]      # noqa: E731
        self.assertEqual([lined(black(a, b)) for a, b in ((0, 0), (2, -2), (-1.5, 1), (7, 7), (-7, -7))], [['890.00']] * 3 + [[]] * 2)
        many = pymupdf.open()
        page = many.new_page()
        for i, t in enumerate(['4,444.44', '7,777.77', '888.88', 'RM8,888.00', '1,111.11', '2,350.00', '100,000.00', '5T, 17ft', '40ft', '3-3-3', '2026-12-13']):
            page.insert_text((60 + 150 * (i % 3), 80 + 24 * i), t, fontsize=9 + i % 4)
        pix = page.get_pixmap(dpi=200, alpha=False)
        clean = Image.frombytes('RGB', (pix.width, pix.height), pix.samples).convert('L')
        self.assertEqual(page_ocr._lined(clean, [(w[0], w[1] + .17 * (w[3] - w[1]), w[2], w[3] - .2 * (w[3] - w[1]), w[4], 90.0) for w in page.get_text('words')], 595.0, 0.0), [])

    @unittest.skipUnless(pymupdf, 'pymupdf is not here')
    def test_a_figure_a_pen_went_over_is_no_price(self):
        import time

        import invoice_scanner
        import lorry_look
        if not invoice_scanner._tesseract_binary_ready():
            self.skipTest('no Tesseract here')
        from PIL import ImageDraw
        pic, words = self.table()
        pic, k = pic.convert('L'), pic.width / 595.0
        spot = next(w for w in words if w[4] == '890.00')
        d = ImageDraw.Draw(pic)
        for i in range(22):
            d.line([(spot[0] + 2 * i) * k, (spot[1] + (i % 3)) * k, (spot[0] + 2 * ((7 * i) % 22)) * k, (spot[3] - (i % 4)) * k], fill=20, width=3)
        for seen in ('55500', '690.00', 'TSSRHQD'):                            # what a scan makes of it
            now, doubts = lorry_look.again([w if w is not spot else spot[:2] + (spot[0] + 44, spot[3], seen, 31.0) for w in words], [], lambda: (pic, pic), 595.0, 0.0, time.time() + 30)      # noqa: B023
            self.assertFalse([w for w in now if w[4] == seen], seen)
            self.assertEqual([w[4] for w in now if re.search(r'\.00$', w[4])], ['1,250.00', '1,150.00'])


# ── the page and the server say the same ─────────────────────────────────────────────────────────────────────
PLACES = ['Kulim', 'Kulim, Kedah', 'KULIM HI-TECH PARK', 'Example Glove Sdn Bhd, 09000 Kulim', 'Taiping, Perak', 'Port Klang', 'Klang', 'Boilermech, Subang', 'Subang Jaya', 'Shanghai, China', 'Ningbo, China', 'Busan, South Korea', 'Durban, South Africa',
          'Penang', 'Butterworth, Penang', 'Prai', 'Melaka', 'Malacca', 'Kota Kinabalu, Sabah', 'Balikpapan, Indonesia', 'Samarinda, Indonesia', 'Dumai', 'Damai', 'PT Example Lestari, Kalimantan Timur', 'Example Mill, Segamat', 'Example Mill, Kluang', 'Johor Bahru',
          'JB', 'Kuala Lumpur', 'KL', 'Kuantan, Pahang', 'Kuching Port', 'Kuching, Sarawak', 'Jakarta', 'Surabaya, Indonesia', '', 'Site', 'Alex Palm Oil Mill', 'Alex Palm Oil Mill, Gua Musang', 'Teluk Intan', 'Tlk Intan', 'Batu Pahat', 'Batu Gajah']
FEES = ['Additional pick up point, 40ft lorry', 'Lorry 40 ft, below 22T', 'Waiting time', 'Drop charges', 'Lorry 10T, return trip', 'Overnight', 'Transportation 10T', 'Permit for low loader', 'Loading and unloading', 'Empty run', 'Extra', 'Toll', 'Fuel surcharge', 'Tail gate',
        '40ft trailer to site', 'Cancellation', 'Escort car', 'Labour', 'Sunday surcharge', 'Lashing', 'Haulage Subang to Port Klang', '2nd drop', 'Two way trip', 'Drop trailer', 'Delivery to factory', 'Dead freight', "Add'l stop"]
LINES = ['Lorry 10T to Ipoh', 'Lorry 40 ft, below 22T to Kulim', 'Lorry 10T from Rawang to Ipoh, Perak', 'Lorry 10T, return trip', 'Lorry 5T to Kulim, return trip', '40ft trailer to site', 'Lorry 3 ton from Port Klang', 'Lorry 10T to Site', 'Delivery to Port', 'Lorry up to 10T',
         'Low loader 35T, 40ft to Kota Kinabalu', 'Ocean freight to Jakarta', 'Haulage Subang to Port Klang', 'Lorry 1 ton to Example Mill, Muar', 'Transport from Klang to Kulim by 10T lorry',
         'Transportation charges from Port Klang to Kulim, Kedah by 40FT TRAILER', 'Transport from Subang to site by 10T lorry', 'Delivery to Taiping using a 10T lorry', 'Transport of steel from Klang to Kulim by 10T', 'Haulage from Port Klang to Subang by prime mover',
         'Transport to Example Mill, Segamat by 5T, 17ft']


def said(text):
    """A message read: [(from, to, lorry, price, unit)] of its lorries, every one with its own trip, and the record."""
    import ai_quote_read
    import quote_text_read
    r = ai_quote_read.reconcile(ai_quote_read.record_from(quote_text_read.reading({'body': text, 'pages': []})))
    out = []
    for l in r['lines']:
        if l.get('rate') and not l.get('cond'):
            a = L.away_of(l) if r['mode'] == 'Land' else None
            out.append((a['from'] if a and a['from'] else r['origin'], a['to'] if a and a['to'] else r['destination'], L.vehicle_of(dict(l, type=a['name']) if a else l), l['rate'], l['uom']))
    return out, r


FOUR = [('Subang', 'Kulim', '10T', 1150, 'TRIP'), ('Subang', 'Kulim', '40ft', 1450, 'TRIP'), ('Subang', 'Taiping', '10T', 980, 'TRIP'), ('Subang', 'Taiping', '40ft', 1250, 'TRIP')]


class Messages(unittest.TestCase):
    """Prices in the words of an e-mail or a phone: each stands beside its own place and lorry."""

    def test_who_sends_a_message_without_regards(self):
        price = 'Subang to Kulim 10T RM 1,150\nSubang to Taiping 10T RM 980\n'
        for want, end in (('Orion Lavish Trading', 'Robin\nOrion Lavish Trading'), ('Orion Lavish Trading', 'robin\norion lavish trading'), ('Beta Lorry Transport', 'Sam Tan\nBeta Lorry Transport\nNo 12, Jalan Contoh 3, 40000 Shah Alam\nTel: 03-1234 5678'),
                          ('Quick 2 Go Logistic Sdn Bhd', 'Thanks\nRobin\nQuick 2 Go Logistic Sdn Bhd'), ('', 'Robin'), ('', 'Please confirm our transport charges')):
            t = 'Hi Alex,\n\n' + price + '\n' + end
            r = said(t.lower() if end.islower() else t)[1]
            self.assertEqual(r.get('supplier') or '', want, end)

    def test_one_list_in_many_ways(self):
        for t in ('Dear Alex,\nOur rate as below:\nSubang to Kulim\n10T - RM 1,150\n40ft - RM 1,450\nSubang to Taiping\n10T - RM 980\n40ft - RM 1,250\nExclude toll and SST.\nRegards,\nJamie\nOrion Lavish Trading',
                  'Pick up from Subang\nKulim - 10T RM1150 / 40ft RM1450\nTaiping - 10T RM980 / 40ft RM1250',
                  'Subang to Kulim 10T/40ft: RM1150/RM1450\nSubang to Taiping 10T/40ft: RM980/RM1250',
                  'From Subang\nKulim RM1150 (10T), RM1450 (40ft)\nTaiping RM980 (10T), RM1250 (40ft)',
                  '- RM 1,150 for 10T, Subang to Kulim\n- RM 1,450 for 40ft, Subang to Kulim\n- RM 980 for 10T, Subang to Taiping\n- RM 1,250 for 40ft, Subang to Taiping',
                  '10T Subang-Kulim 1150\n40ft Subang-Kulim 1450\n10T Subang-Taiping 980\n40ft Subang-Taiping 1250',
                  'subang -> kulim : 10t = 1150.00 ; 40ft = 1450.00\nsubang -> taiping : 10t = 980.00 ; 40ft = 1250.00',
                  '| Route | 10T | 40ft |\n|---|---|---|\n| Subang - Kulim | 1,150 | 1,450 |\n| Subang - Taiping | 980 | 1,250 |'):
            got, r = said(t)
            self.assertEqual(sorted(got), sorted(FOUR), t)
            self.assertEqual((r['mode'], r['destination']), ('Land', 'Kulim'), t)

    def test_a_charge_under_a_long_line_is_its_own(self):
        got, r = said('- rm 1,150.00 - 10t, subang to alex palm oil mill, kulim, kedah\n- rm 1,450.00 - 40ft, subang to alex palm oil mill, kulim, kedah\n- rm 980.00 - 10t, subang to example estate and workshop, taiping, perak\n'
                      'waiting time rm 50 per hour after 4 hours\novernight charges rm 250')
        self.assertEqual([(g[1].split(',')[-2].strip().title(), g[2], g[3]) for g in got], [('Kulim', '10T', 1150), ('Kulim', '40ft', 1450), ('Taiping', '10T', 980)])
        self.assertEqual(sorted((l['rate'], l['uom']) for l in r['lines'] if l.get('cond')), [(50, 'HOUR'), (250, 'DAY')])

    def test_by_the_lorry_first(self):
        got, _ = said('For 40ft trailer Subang to Kulim RM 1,450, Subang to Taiping RM 1,250. 10 ton: Kulim RM 1,150, Taiping RM 980. Not include toll.')
        self.assertEqual(sorted(got), sorted(FOUR))
        got, _ = said('Harga lori 10 tan dari Subang ke Kulim RM1,150, ke Taiping RM980')
        self.assertEqual(got, [FOUR[0], FOUR[2]])
        got, _ = said('10T Subang \u53bb Kulim RM1,150, \u53bb Taiping RM980')
        self.assertEqual(got, [FOUR[0], FOUR[2]])

    def test_a_place_nobody_knows(self):
        got, _ = said('Subang to Example Palm Oil Mill\n10T RM1,150\nSubang to Orion Glove Factory\n10T RM980')
        self.assertEqual([(g[1], g[3]) for g in got], [('Example Palm Oil Mill', 1150), ('Orion Glove Factory', 980)])

    def test_what_is_no_price_of_a_trip(self):
        got, r = said('Kulim 10T old rate RM1,100 new rate RM1,150\nTaiping 10T RM980\nFrom Subang\nWaiting time RM 50 per hour after 4 hours\nAdditional drop RM 100')
        self.assertEqual(got, [FOUR[0], FOUR[2]])
        self.assertEqual(sorted((l['rate'], l['uom']) for l in r['lines'] if l.get('cond')), [(50, 'HOUR'), (100, 'UNIT')])
        got, r = said('Subang to Kulim 10T RM1,150 x 2 trips = RM2,300\nSubang to Taiping 10T RM980 + 6% SST = RM1,038.80')
        self.assertEqual((got, r['lines'][0]['qty']), ([FOUR[0], FOUR[2]], 2))

    def test_both_lorries_of_a_total_are_paid(self):
        got, r = said('Subang to Kulim 10T RM1,150\nSubang to Taiping 40ft RM1,250\nTotal RM2,400')
        self.assertEqual((got, r['check']['ok'], [bool(l.get('alt')) for l in r['lines']]), ([FOUR[0], FOUR[3]], True, [False, False]))

    def test_not_understood_is_not_guessed(self):
        """two stops, two lorries for one price: no price is put beside a place that is not its own"""
        got, _ = said('10T Subang to Kulim then Taiping (2 drops) RM1,300\n10T Subang to Kulim only RM1,150')
        self.assertFalse([g for g in got if g[3] == 1300 and g[1] == 'Kulim' and g[0] == 'Subang'])
        import quote_chat
        import quote_text_read as R
        for t in ('Subang to Kulim 10T RM1,150\nSubang to Kulim 10T RM1,300', '10T Subang to Kulim\n10T Subang to Taiping\nRM1,150'):
            self.assertIsNone(quote_chat.read(R.rows_of({'body': t, 'pages': []}, plain=True)), t)

    def test_no_price_is_lost(self):
        """what the general reader has and the list of lorries has not: its words stand"""
        rates = lambda t: sorted(l['rate'] for l in said(t)[1]['lines'] if l.get('rate'))      # noqa: E731
        self.assertEqual(rates('Ok can. 5 ton lorry RM 750 one way. If go and return same day RM 1,050.'), [750, 1050])
        self.assertEqual(rates('Rental of forklift 5 ton with operator: RM 650/day, min 2 days. Transportation of forklift RM 300 per way.'), [300, 650])
        r = said('The rate is RM 85.00 per metric ton with minimum tonnage of 25 MT per trip.')[1]['lines'][0]
        self.assertEqual((r['rate'], r['uom']), (85, 'TON'))                    # carried by weight: no lorry of 25 ton

    def test_the_sea_stays_the_sea(self):
        _, r = said("Port Klang to Jakarta\n20'GP USD 350\n40'HC USD 550\nTHC RM 520/20', RM 780/40'")
        self.assertEqual((r['mode'], [l['uom'] for l in r['lines']]), ('FCL', ['CONT'] * 4))
        _, r = said("Haulage 20' Port Klang to Subang RM 850, 40' RM 950")
        self.assertEqual((r['mode'], [l['uom'] for l in r['lines']]), ('FCL', ['CONT'] * 2))


@unittest.skipUnless(NODE, 'node is not here')
class Same(unittest.TestCase):
    def test_places(self):
        rnd = random.Random(45)
        pairs = [(a, b) for a in PLACES for b in rnd.sample(PLACES, 14)]
        got = node('global.window=globalThis;eval(require("fs").readFileSync("bm_places_data.js","utf8"));const F=require("./quote_find.js");console.log(JSON.stringify(%s.map(([a,b])=>[F.place(a,b),F.one(a,b)])))' % json.dumps(pairs))
        for (a, b), (n, one) in zip(pairs, got):
            self.assertEqual((P.place(a, b)[0], bool(P.one_town(a, b))), (n, bool(one)), (a, b))

    def test_project_numbers(self):
        W = ['PB0958', 'pb 0958', 'PB-0958', 'PB0958-1', 'PB0923-24', 'PB0923/24', 'Project No. PB0958 (boiler 2)', 'Example Mill PB0958', 'P.O. 12345', 'PO NO: 12345', 'P-2601 Example Mill', '', '-', 'PB0958 & PB0959', 'MP0815']
        got = node('const P=require("./project_no.js");console.log(JSON.stringify(%s.map(v=>P.keys(v))))' % json.dumps(W))
        self.assertEqual([list(project_no.keys(w)) for w in W], got)

    def test_what_is_charged_beside_a_trip(self):
        js = (ROOT / 'web' / 'quotation_workbench.js').read_text(encoding='utf-8')
        code = js[js.index('const TRIP_EXTRAS='):js.index('window.BMTripExtra')]
        self.assertEqual([S.trip_extra(t) for t in FEES], node(code + 'console.log(JSON.stringify(%s.map(tripExtra)))' % json.dumps(FEES)))
        self.assertEqual([S.trip_extra(t) for t in ('Lorry 40 ft, below 22T', '40ft trailer to site', 'Transportation 10T')], ['', '', ''])

    def test_the_other_places_of_a_list(self):
        got = node('const C=require("./quote_record_calc.js");console.log(JSON.stringify(%s.map(t=>C.awayOf({type:t,rate:5}))))' % json.dumps(LINES))
        self.assertEqual([L.away_of({'type': t, 'rate': 5}) for t in LINES], got)
        self.assertEqual(L.away_of({'type': 'Lorry 10T to Ipoh', 'rate': 5, 'cond': 'if'}), None)
        self.assertEqual(L.away_of({'type': 'Transport from Klang to Kulim, Kedah by 10T lorry', 'rate': 5}), {'to': 'Kulim, Kedah', 'from': 'Klang', 'name': '10T lorry'})


# ── what an earlier price is ──────────────────────────────────────────────────────────────────────────────────
def paper1(i, fees, origin='Boilermech, Subang', dest='Kulim, Kedah', **k):
    return {'id': i, 'recordNo': 'Q2612-%s' % i, 'supplier': 'Orion Lavish Trading', 'origin': origin, 'destination': dest, 'quoteDate': '2026-11-05', 'mode': 'Land', 'quoteRef': 'OLT-%s' % i,
            'lines': [dict(zip(('type', 'uom', 'rate', 'currency'), (*f, 'MYR')[:4])) if isinstance(f, tuple) else f for f in fees], **k}


def job(no, name, rate, uom='TRIP', origin='Boilermech, Subang', dest='Kulim, Kedah', date='2026-10-01', supplier='Quick 2 Go Logistic', quote=None, more=()):
    row = lambda n, r, u, q=None: {'id': 'r%d' % n, 'name': r[0], 'bids': {'s1': {'rate': str(r[1]), 'qty': '1', 'uom': u, **({'quote': q} if q else {})}}}      # noqa: E731
    return {'id': 'doc-' + no, 'quotationNumber': no, 'meta': {'origin': origin, 'destination': dest, 'date': date}, 'suppliers': [{'id': 's1', 'name': supplier}],
            'sections': [{'name': 'Lorry', 'rows': [row(1, (name, rate), uom, quote), *(row(n + 2, m, m[2]) for n, m in enumerate(more))]}]}


def entries(jobs=(), papers=(), rows=()):
    return H.normalise_sources(list(rows), list(jobs), [], records=list(papers))


def rates(ans):
    return sorted((s['supplier'], p['rate']) for s in ans['suppliers'] for p in s['points'])


class Prices(unittest.TestCase):
    def test_the_same_route_the_same_way_round_the_same_lorry(self):
        E = entries([job('J2610-01', 'Lorry 40 ft, below 22T', 1400), job('J2610-02', '20T 40ft lorry', 1500, dest='Example Glove Sdn Bhd, 09000 Kulim', date='2026-10-05'),
                     job('J2610-03', '40ft trailer', 1300, origin='Kulim, Kedah', dest='Boilermech, Subang'), job('J2610-04', '40ft trailer', 990, dest='Ipoh, Perak'), job('J2610-05', 'Lorry 10T', 900),
                     job('J2610-06', 'Low loader 40ft', 3300), job('J2610-07', 'Additional pick up point, 40ft lorry', 200, 'UNIT'), job('J2610-08', '40ft trailer', 85, 'TON')])
        a = T.history(E, 'Boilermech, Subang', 'Kulim', '40ft lorry', 0, '', fee='Lorry 40ft', uom='TRIP')
        self.assertEqual([r for _, r in rates(a)], [1400.0, 1500.0])
        self.assertEqual({k: a['left'].get(k) for k in ('route', 'way', 'unit')}, {'route': 1, 'way': 1, 'unit': 1})
        self.assertTrue(all(p['fee'] and p['route'] for s in a['suppliers'] for p in s['points']))
        self.assertEqual([r for _, r in rates(T.fee_history(E, 'Additional pick up point, 40ft lorry', 'Subang', 'Kulim', '', 'UNIT'))], [200.0])

    def test_a_quotation_counts_once_and_names_the_jobs_that_took_it(self):
        R = [paper1('1', [('Lorry 10T', 'TRIP', 1200), ('Lorry 10T to Ipoh, Perak', 'TRIP', 800)])]
        E = entries([job('J2611-01', 'Lorry 10T', 1200, supplier='Orion Lavish Trading', date='2026-11-20', quote={'src': 'qr', 'id': '1', 'rate': 1200, 'per': 'TRIP'})], R)
        a = T.history(E, 'Subang', 'Kulim', '10T lorry', 0, '', fee='Lorry 10T', uom='TRIP')
        self.assertEqual(rates(a), [('Orion Lavish Trading', 1200.0)])
        self.assertEqual(a['suppliers'][0]['points'][0]['usedIn'], ['J2611-01'])
        self.assertEqual(rates(T.history(E, 'Subang', 'Ipoh', '10T lorry', 0, '', fee='Lorry 10T', uom='TRIP')), [('Orion Lavish Trading', 800.0)], 'the price for Ipoh is one for Ipoh')
        self.assertEqual(rates(T.history(E, 'Subang', 'Kulim', '10T lorry', 0, 'J2611-01', fee='Lorry 10T', uom='TRIP')), [], 'its own paper is not its history')

    def test_a_copy_of_the_job_is_no_earlier_price(self):
        E = entries([job('J2611-01', 'Lorry 10T', 1200), job('J2611-09', 'Lorry 10T', 1200), job('J2611-10', 'Lorry 10T', 1100, date='2026-09-01')])
        self.assertEqual(rates(T.history(E, 'Subang', 'Kulim', '10T lorry', 0, 'J2611-01', fee='Lorry 10T', uom='TRIP')), [('Quick 2 Go Logistic', 1100.0)])

    def test_the_only_container_of_a_quotation(self):
        self.assertEqual([H.only_box(x) for x in (['Ocean freight 40HC', 'THC', '40ft trailer to site'], ["Ocean 40'", 'THC 40HC'], ['Ocean 20GP', 'Ocean 40HC'], ['Lorry 20T 40ft'], ["Freight 20'"])], ['40HC', '40HC', '', '', '20GP'])
        sea = dict(origin='Port Klang', dest='Jakarta, Indonesia', mode='FCL')
        E = entries([], [paper1('1', [('Ocean freight 40HC', 'CONT', 3000), ('Terminal handling charge', 'CONT', 600)], **sea), paper1('2', [('Ocean freight 20GP', 'CONT', 1500), ('Ocean freight 40HC', 'CONT', 2900), ('Terminal handling charge', 'CONT', 420)], **sea)])
        a = T.fee_history(E, 'Terminal handling charge', 'Port Klang', 'Jakarta', '40HC', 'CONT')
        self.assertEqual([r for _, r in rates(a)], [600.0])
        self.assertEqual(a['left'].get('size'), 1, 'a price that does not say its size is not taken for one')

    def test_no_unit_no_mixture(self):
        E = entries([job('J2610-01', 'Customs clearance', 350, 'SET'), job('J2610-02', 'Customs clearance', 380, 'SHPT', date='2026-10-04'), job('J2610-03', 'Customs clearance', 2.5, 'CBM', date='2026-10-06')])
        a = T.fee_history(E, 'Customs clearance', 'Subang', 'Kulim', '', '')
        self.assertEqual([r for _, r in rates(a)], [350.0, 380.0])
        self.assertEqual(a['left'].get('unit'), 1)

    def test_a_foreign_price_without_its_rate_is_none(self):
        E = entries([], [paper1('1', [{'type': 'Lorry 10T', 'uom': 'TRIP', 'rate': 300, 'currency': 'USD'}, {'type': 'Lorry 3T', 'uom': 'TRIP', 'rate': 100, 'currency': 'USD', 'fx': 4.5}])])
        self.assertEqual([e['unitRate'] for e in E], [450.0])

    def test_per_km_takes_the_trips_only(self):
        self.assertFalse(Q._same_ride('40ft trailer', 'Additional pick up point, 40ft lorry'))
        self.assertFalse(Q._same_ride('40ft trailer', 'Low loader 40ft'))
        self.assertTrue(Q._same_ride('Lorry 10T', '10 ton lorry') and Q._same_ride('Container haulage 40ft container', '40ft trailer'))
        R = [paper1('1', [('Lorry 10T', 'TRIP', 1200)]), paper1('2', [('Lorry 10T', 'TRIP', 1300)], quoteDate='2026-11-08')]
        E = entries([job('J2611-01', 'Lorry 10T', 1200, supplier='Orion Lavish Trading', date='2026-11-20', quote={'src': 'qr', 'id': '1', 'rate': 1200, 'per': 'TRIP'})], R)
        self.assertEqual([r['netRM'] for r in Q.quote_rows(E, 'doc-J2611-01', records=True)], [1300.0])
        self.assertEqual(len(Q.quote_rows(E)), 1, 'the price check of a job is by its jobs, as before')


if __name__ == '__main__':
    unittest.main(verbosity=1)
