"""1D62 (asked) · every fee is told for what it is, wherever it is written: a job, Quote Data, an invoice, the history.

  names      short forms, spellings and Malay that suppliers use (the browser and the server give the same answer)
  matching   an invoice's fee beside the job's fee: never another fee, also with a container size behind the name
  scanning   the invoice layouts that lost charges: amounts in "Taxable | Non-Taxable", a quantity and a price for each size
  project    "PB 958" on an invoice is the job of PB0958"""
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
import fee_map  # noqa: E402
import invoice_layout as L  # noqa: E402
import invoice_scanner as S  # noqa: E402
import invoice_verification as V  # noqa: E402
import page_cells as P  # noqa: E402
import quote_kinds  # noqa: E402
import same_price  # noqa: E402

NAMES = {
    'THC': "T H C|TERMINAL HNDLG|Caj pengendalian terminal", 'AIR_FREIGHT': 'A/FREIGHT', 'OCEAN_FREIGHT': 'Tambang kapal',
    'DELIVERY_ORDER': 'D/Order fee|EDO fee|EDO|Arahan penghantaran (D/O)|Delivery Order Processing Fee', 'VGM': 'Weight certificate|VGM Cert', 'EDI': 'uCustoms submission fee|EDI K2|DNEX',
    'SMK': 'SMK Dagang Net|SMK Fee K8', 'CUSTOMS_CLEARANCE': 'Customs Clr|Pelepasan kastam|Customs Handling Fee|CUSTOM HANDLING (MIN)|Import clearance fee K1|Customs agent fee',
    'CUSTOMS_DECLARATION': 'K1A & EFT Charges|K2 form', 'CUSTOMS_EXAMINATION': 'Customs Physical Inspection|Customs Check|Kastam pemeriksaan', 'FORWARDING': 'Fwding chgs|FORWARDING AGENCY FEE',
    'LCL_HANDLING': 'Consolidation fee|Co-load charges', 'TRANSPORT': "Trkg|Trptn|Trans. Charges|Treler 40 kaki|Lori 10 tan|Truk|Deliver to site|Transport ex Port Klang warehouse to Kulim",
    'FUMIGATION': 'Fumi charges|Fumigate wooden pallets', 'INSURANCE': 'Marine cargo policy', 'DETENTION': 'Det. charges', 'DEMURRAGE': 'DEM charges', 'STORAGE': 'Sewa gudang', 'WAITING': 'Masa menunggu',
    'STUFFING': 'Stripping of container|Unstuffing charges at warehouse 40FT HC', 'LOADING_UNLOADING': 'Man power|Punggah', 'CRANE': 'Sewa kren|Supply 20 ton crane and rigger to load OOG cargo onto FR',
    'LASHING': 'Strapping', 'LOW_SULPHUR_FUEL': 'VLSFO surcharge', 'FAF': 'Fuel surcharges 12%|Surcaj bahan api', 'CAF': 'Currency adj factor', 'IMBALANCE': 'EIC', 'CONTAINER_CLEANING': 'Cuci kontena|Dirty container charge',
    'CERTIFICATE_OF_ORIGIN': 'Sijil tempasal|Form D application', 'CERTIFICATE_OF_CONFORMITY': 'COC', 'PERMIT': 'SIRIM COA|ePermit', 'ESCORT': 'Polis pengiring', 'TOLL': 'Tol', 'COURIER': 'Pos laju',
    'VAT': 'Cukai perkhidmatan', 'OOG': 'ODC surcharge', 'OVERWEIGHT': 'Heavy lift', 'OVERLENGTH': 'Lengthy cargo surcharge', 'DG_SURCHARGE': 'IMDG surcharge|Dangerous cargo surcharge', 'DG_SUBMISSION': 'Dangerous goods declaration',
    'RATE_RESTORATION': "R.R.|RRS|RR 20'", 'CHANNEL_MAINTENANCE': 'CMR|Dredging recovery', 'CARGO_TRACKING_NOTE': 'BESC|CTN fee', 'ALL_IN': '1.1 Inclusive Fee|All inclusive charges|LIMPSUM', 'GATE_PASS': 'Port pass',
    'CANAL': 'SCS', 'WAR_RISK': 'War Risk Premium', 'BILL_OF_LADING': 'Bill Of Lading Processing Fee', 'EXTRA_DROP': 'Extra delivery point', 'REMOTE_AREA': 'Out of area surcharge', 'AIRPORT': 'Airport tax', 'JETTY': 'Jeti',
}
ALL = [(k, n) for k, s in NAMES.items() for n in s.split('|')]


def node(code):
    pre = "global.window=globalThis;for(const f of ['bm_places_data.js','fee_names.js','fee_types.js','quote_record_calc.js','quote_aligner.js'])require(%s+'/'+f);" % json.dumps(str(ROOT / 'web'))
    return json.loads(subprocess.run(['node', '-e', pre + 'console.log(JSON.stringify(%s))' % code], capture_output=True, text=True, check=True).stdout)


def scan(text):
    return L.read(P.from_text(text))


class Names(unittest.TestCase):
    def test_every_name_is_its_fee(self):
        self.assertEqual([(n, k, fee_map.classify(n).types) for k, n in ALL if fee_map.classify(n).primary != k], [])

    def test_browser_and_server_say_the_same(self):
        names = [n for _, n in ALL] + ['Lump sum transportation, low loader to port, stuffing, lashing survey for 40FT FR', 'Fumigation wooden chocking', 'THC 40HC Container No: ABCU1234567 / Seal 889001']
        self.assertEqual(node('%s.map(n=>BMFeeTypes.classify(n).types)' % json.dumps(names)), [list(fee_map.classify(n).types) for n in names])
        self.assertEqual(node("%s.map(n=>BMQuoteCalc.bucketOf({type:n,uom:'SET'},{mode:'Sea'}))" % json.dumps(names)), [quote_kinds.kind({'type': n, 'uom': 'SET'}, {'mode': 'Sea'}) for n in names])

    def test_what_the_work_is_for_is_no_fee(self):
        self.assertEqual(fee_map.classify('Crane hire to load laden OOG onto lowbed').types, ('CRANE',))
        self.assertEqual(fee_map.classify('Supply lowbed to carry the laden OOG back to CY').types, ('TRANSPORT',))
        self.assertEqual(fee_map.classify('Admin fee ETA 12/08/2026').types, ('ADMIN',))
        self.assertEqual(fee_map.classify('D/O fee Container No: ABCU1234567 / Seal 889001').types, ('DELIVERY_ORDER',))
        self.assertEqual(set(fee_map.classify('Lump sum transportation, stuffing, lashing for 40FT FR').types) >= {'TRANSPORT', 'STUFFING', 'LASHING'}, True)

    def test_the_route_behind_a_fee_is_no_fee(self):
        # a jetty, a warehouse or a CFS before "to" is where it starts; what is included comes after the fee itself
        want = {'Ocean freight (local), Port Klang Private Jetty to Example Jetty': ['OCEAN_FREIGHT'], 'Transportation charges - double axle, Orion warehouse to Boilermech Subang': ['TRANSPORT'],
                'Transportation charges - CFS warehouse to Boilermech (normal lorry)': ['TRANSPORT'], 'Ocean freight (overseas), incl. local charges at POL (customs clearance & transport)': ['OCEAN_FREIGHT', 'LOCAL_CHARGES'],
                'Last-minute or same-day cancellation charges': ['CANCELLATION'], 'Custom jetty charges': ['JETTY'], 'Warehouse storage': ['STORAGE']}
        self.assertEqual({n: list(fee_map.classify(n).types) for n in want}, want)
        self.assertEqual(node('%s.map(n=>BMFeeTypes.classify(n).types)' % json.dumps(list(want))), list(want.values()))
        self.assertEqual((fee_map.classify(list(want)[0]).origin, fee_map.classify(list(want)[0]).destination), ('PORT KLANG PRIVATE JETTY', 'EXAMPLE JETTY'))
        self.assertGreaterEqual(node('BMFeeTypes.rank("Ocean freight","Ocean freight (local), Port Klang Private Jetty to Example Jetty")'), 70)

    def test_two_charges_stay_two(self):
        for a, b in (('Suez canal surcharge', 'Panama canal fee'), ('LSS', 'LSF'), ('Lift on', 'Lift off'), ('Stuffing', 'Unstuffing'), ('DG surcharge', 'DG declaration'), ('Demurrage', 'Detention')):
            self.assertEqual(fee_map.same_fee(a, b), '', (a, b))
            self.assertEqual(node('BMFeeTypes.sameFee(%s,%s)' % (json.dumps(a), json.dumps(b))), '', (a, b))
            self.assertEqual(V.match_score(a, b), 0, (a, b))
        self.assertEqual(fee_map.same_fee('BSC application', 'Service fee per BSC'), 'related')


class Matching(unittest.TestCase):
    def pair(self, inv, job, prices=None):
        rows = [{'id': 'r%d' % i, 'name': n, 'bids': {'s': {'rate': str((prices or {}).get(n, 100 + 10 * i)), 'qty': '1', 'uom': 'SET', 'fx': '1'}}} for i, n in enumerate(job)]
        out = V.preview({'fees': [{'description': n, 'netRM': 777 + i, 'quantity': 1, 'uom': 'SET'} for i, n in enumerate(inv)]}, {'meta': {}, 'sections': [{'name': 'x', 'rows': rows}]}, 's')
        return [next((r['name'] for r in rows if r['id'] == p['quoteRowId']), '') for p in out]

    def test_a_size_behind_the_name_makes_no_lorry(self):
        # "TAF 20'", "Manpower 20'" and "VGM 20'" were three lorries of 20 ft to each other
        job = ["VGM 20'", "Manpower 20'", "TAF 20'", "Rate restoration 20'", "ISPS fee 20'"]
        self.assertEqual(self.pair(["RR 20'", "Labour charge 20'", "V.G.M. 20'", "I.S.P.S 20'", "Transport adjustment factor 20'"], job), ["Rate restoration 20'", "Manpower 20'", "VGM 20'", "ISPS fee 20'", "TAF 20'"])
        self.assertEqual(V.match_score("Manpower 20'", "V.G.M. 20'"), 0)
        self.assertEqual(node("BMQuoteCalc.lorryOf(\"TAF 20'\")"), '')
        self.assertEqual(node('BMQuoteCalc.lorryOf("20T 40ft")'), '40ft')

    def test_other_words_for_the_same_fee(self):
        for a, b in (('ETS', 'Emission surcharge'), ('Idling charges', 'Waiting fee per hour'), ('Lift on off', 'LoLo charges'), ('IMO surcharge', 'Dangerous goods surcharge'), ('LPK approval', 'DG declaration'),
                     ('Dagang Net', 'EDI processing fee'), ('SCS', 'Suez canal surcharge'), ('Sewa kren', 'Crane rental'), ('Fumigate wooden pallets', 'Fumigation fee')):
            self.assertGreaterEqual(V.match_score(a, b), .8, (a, b))

    def test_offered_but_never_taken_by_itself(self):
        for a, b in (('Lift on', 'LOLO'), ('Overnight', 'Waiting hour'), ('Lorry charges', '40ft trailer')):
            self.assertTrue(.5 <= V.match_score(a, b) < .7, (a, b, V.match_score(a, b)))
        self.assertEqual(self.pair(['Lift on'], ['LOLO', 'THC']), [''])

    def test_the_history_finds_the_same_fee(self):
        e = lambda fee: dict(fee=fee, feeText=fee, unitRate=100.0, uom='SET', qty=1, origin='Port Klang', dest='Kuching', date='2026-05-01', source='quotation', ref='J2605-01', equipment=[], supplier='A', id=fee)
        why = lambda job, old: same_price.why_not(same_price.Ask(job, 'Port Klang', 'Kuching', '', 'SET'), e(old))
        for a, b in (('Bill of lading', 'B/L processing fee'), ('Form D application', 'C/O fee'), ('Customs clearance', 'Customs handling fee'), ('EDI', 'DNEX EDI fee')):
            self.assertEqual(why(a, b), '', (a, b))
        for a, b in (('THC', 'Terminal security charge'), ('Suez canal surcharge', 'Panama canal fee'), ('B/L fee', 'B/L amendment')):
            self.assertNotEqual(why(a, b), '', (a, b))


class Scanning(unittest.TestCase):
    HEAD = 'ORION EXAMPLE SDN BHD\nINVOICE\nInvoice No : IV-10017        Date : 02/03/2026\n\n'

    def test_amounts_in_two_columns(self):
        r = scan(self.HEAD + '''Charges            Qty   UOM   Unit Price   Taxable   Non-Taxable
THC 20GP           1     SET   300.00       300.00    -
Ocean freight      1     SET   900.00       -         900.00
Seal               1     SET   25.00        25.00     -

Total Taxable Amount      325.00
Total Non-Taxable Amount  900.00
SST 8%                    26.00
Total                     1,251.00''')
        self.assertTrue(r['proved'])
        self.assertEqual([(f['desc'], f['net']) for f in r['rows']], [('THC 20GP', 300.0), ('Ocean freight', 900.0), ('Seal', 25.0)])
        self.assertEqual((r['net'], r['tax'], r['gross']), (1225.0, 26.0, 1251.0))

    def test_a_price_for_each_size(self):
        r = scan(self.HEAD + '''Description       20' Qty   20' Rate   40' Qty   40' Rate   Total (RM)
THC               1         300.00     2         450.00     1,200.00
I.S.P.S           1         20.00      2         30.00      80.00
Haulage           -         -          2         900.00     1,800.00

Sub Total                   3,080.00
SST                         0.00
TOTAL (RM)                  3,080.00''')
        self.assertTrue(r['proved'])
        self.assertEqual([(f['desc'], f['qty'], f['rate'], f['net']) for f in r['rows']], [("THC 20'", 1, 300, 300), ("THC 40'", 2, 450, 900), ("I.S.P.S 20'", 1, 20, 20), ("I.S.P.S 40'", 2, 30, 60), ("Haulage 40'", 2, 900, 1800)])

    def test_the_first_charge_may_be_a_short_name(self):
        r = scan(self.HEAD + '''BEING CHARGES FOR                                  RM
- R.R.                                              478.68
- THC                                               177.14
- Wharfage                                          452.16

Sub Total                 1,107.98
TOTAL (RM)                1,107.98''')
        self.assertEqual([f['net'] for f in r['rows']], [478.68, 177.14, 452.16])

    def test_the_line_number_is_no_quantity_of_containers(self):
        fee = {'description': 'Container detention', 'rawText': '4   Container detention   3   USD   135.00   4.2000   1,701.00', 'quantity': 3.0, 'uom': 'UNIT', 'netRM': 1701.0, 'unitPrice': 135.0}
        S.corroborate_row_amounts(fee)
        self.assertEqual((fee['uom'], fee['quantity']), ('UNIT', 3.0))


class Projects(unittest.TestCase):
    def test_one_number_however_it_is_typed(self):
        self.assertEqual(V._project_keys(['PB 958', 'pb-0958', 'PB0958 (boiler 2)']), ['PB0958'])
        self.assertEqual(V._project_keys(['PB0958 & PB0960', 'boiler parts']), ['PB0958', 'PB0960'])

    def test_the_job_of_that_project_comes_first(self):
        rows = [{'id': 'a', 'description': 'THC', 'total': 300.0, 'qty': 1, 'uom': 'SET', 'includes': []}, {'id': 'b', 'description': 'B/L fee', 'total': 100.0, 'qty': 1, 'uom': 'SET', 'includes': []}]
        job = lambda i, no: {'id': i, 'quotationNumber': 'J2612-0' + i, 'label': 'J2612-0' + i + ' ' + no, 'project': no, 'projects': V._project_keys([no]), 'updatedAt': '', 'finalized': False, 'winner': '', 'suppliers': [{'id': 's', 'name': 'Orion Example Sdn Bhd', 'rows': rows}]}
        keep = V.quotation_index, V.work_links, V.duplicates
        V.quotation_index, V.work_links, V.duplicates = lambda: [job('1', 'PB0960'), job('2', 'PB0958')], lambda inv: {}, lambda *a, **k: []
        try:
            out = V.suggest_quotations({'supplier': 'Orion Example Sdn Bhd', 'projectCandidates': ['PB 958'], 'fees': [{'description': 'THC', 'netRM': 300, 'quantity': 1, 'uom': 'SET'}, {'description': 'Bill of lading', 'netRM': 100, 'quantity': 1, 'uom': 'SET'}]})
        finally:
            V.quotation_index, V.work_links, V.duplicates = keep
        self.assertTrue(out['confident'])
        self.assertEqual([(c['quotationId'], c['projectMatch'], c['projectOther']) for c in out['candidates']], [('2', True, False), ('1', False, True)])
        self.assertIn('Another project: the invoice says PB0958, this job is PB0960', out['candidates'][1]['reasons'])


if __name__ == '__main__':
    unittest.main(verbosity=1)
