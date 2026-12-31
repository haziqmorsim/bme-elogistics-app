"""1D55 (asked): a new quotation replaces only the prices ticked of the older one, a replaced price or a deleted quotation can be put back; the stops on the way and the supplier
chosen of a Local job. Synthetic only."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
import quote_kinds as K  # noqa: E402
import quote_loads as QL  # noqa: E402
import quotation_board as QB  # noqa: E402
import workorders as WO  # noqa: E402


def line(t, rate, **k):
    return {'type': t, 'rate': rate, 'uom': 'TRIP', **k}


class Kinds(unittest.TestCase):
    def test_platform(self):
        for t in ('Platform trailer', 'Platform 30T,45ft', 'Flat bed 40ft'):
            self.assertIn('platform', QL.vehicle_of(line(t, 1)), t)
        self.assertNotIn('platform', QL.vehicle_of(line('Low loader 30T 45ft', 1)))
        self.assertTrue(K)


class Job(unittest.TestCase):
    def doc(self, **m):
        return {'version': 59, 'meta': {'direction': 'Local', **m}, 'suppliers': [{'id': 'a', 'name': 'Orion'}, {'id': 'b', 'name': 'Nova'}], 'sections': []}

    def test_stops(self):
        d = QB.validate(self.doc(via=[{'kind': 'pick', 'place': 'Alpha Works, Kapar', 'x': 1}, {'kind': 'drop', 'place': ''}]))
        self.assertEqual(d['meta']['via'], [{'kind': 'pick', 'place': 'Alpha Works, Kapar'}, {'kind': 'drop', 'place': ''}])
        own = QB.validate(self.doc(via=[{'kind': 'pick', 'place': 'A', 'own': True}, {'kind': 'pick', 'place': 'B', 'own': 'x'}]))      # 1D59: a route with a lorry of its own
        self.assertEqual(own['meta']['via'], [{'kind': 'pick', 'place': 'A', 'own': True}, {'kind': 'pick', 'place': 'B'}])
        for bad in ('x', [1], [{'kind': 'z', 'place': 'A'}], [{'kind': 'pick', 'place': 'A' * 200}], [{'kind': 'pick', 'place': 'A'}] * 9):
            with self.assertRaises(ValueError):
                QB.validate(self.doc(via=bad))
        with self.assertRaises(ValueError):
            QB.validate(self.doc(pickedSupplierId=5))
        note = WO.shipment_note({'direction': 'Local', 'origin': 'Boilermech, Subang', 'destination': 'Kulim', 'via': d['meta']['via'] + [{'kind': 'drop', 'place': 'Example Mill 2'}]})
        self.assertEqual(note.split('\n'), ['Boilermech, Subang → Kulim', 'Also pick up at: Alpha Works, Kapar', 'Also drop off at: Example Mill 2'])
        self.assertNotIn('Also', WO.shipment_note({'direction': 'Local', 'origin': 'A', 'destination': 'B', 'via': own['meta']['via'][:1]}))
        self.assertNotIn('Also', WO.shipment_note({'direction': 'Export', 'origin': 'A', 'destination': 'B', 'via': d['meta']['via']}))

    def test_excel(self):
        import io
        import openpyxl
        import quotation_excel_export as X
        import quotation_own_export as OWN
        d = self.doc(project='PB0958', origin='Boilermech, Subang', destination='Kulim', customer='Example Mill', via=[{'kind': 'pick', 'place': 'Alpha Works, Kapar'}, {'kind': 'drop', 'place': 'Example Mill 2'}])
        d['sections'] = [{'id': 's', 'name': 'Lorry transport', 'rows': [{'id': 'r', 'name': 'Platform 30T 45ft', 'bids': {'a': {'rate': '3000', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}}}]}]
        make = X.make_excel
        blob = make(d)
        blob = blob if isinstance(blob, bytes) else blob[0] if isinstance(blob, tuple) else blob.getvalue()
        a, b = openpyxl.load_workbook(io.BytesIO(blob), data_only=True), openpyxl.load_workbook(io.BytesIO(blob))
        got = OWN.read(a.worksheets[0], b.worksheets[0], 'x.xlsx')[0]
        self.assertEqual(got['meta'].get('via'), d['meta']['via'])
        self.assertEqual([r['name'] for s in got['sections'] for r in s['rows']], ['Platform 30T 45ft'])


class Kept(unittest.TestCase):
    """What the server does with it, on the database of the tests."""
    @classmethod
    def setUpClass(cls):
        import socket
        from urllib.parse import urlsplit
        try:
            here = socket.gethostbyname(urlsplit(os.environ.get('BOILERMECH_DATABASE_URL', '')).hostname or 'none.invalid')
        except OSError:
            here = ''
        if not here.startswith('127.'):
            raise unittest.SkipTest('only on a database of this computer')
        import quote_records
        cls.q = quote_records
        cls.who = {'id': 1, 'username': 'alex', 'name': 'Alex', 'role': 'admin', 'permissions': {'quotedata': 'edit'}}
        cls.made = []

    @classmethod
    def tearDownClass(cls):
        for i in cls.made:
            try:
                cls.q.delete(i, cls.who)
            except KeyError:
                pass

    def save(self, *lines, **k):
        x = self.q.save({'supplier': 'Test55 Haulage', 'mode': 'Land', 'project': 'PB5555', 'origin': 'Boilermech, Subang', 'destination': 'Kulim, Kedah', 'lines': list(lines), **k}, self.who, swapped=self.told)
        self.made.append(x['id'])
        return x

    def setUp(self):
        self.told = []

    OLD = (line('10T lorry', 1400), line('Low loader 30T 45ft', 3300, alt=True), line('Platform 30T 45ft', 3000, alt=True), line('Escort', 700, cond='if'))

    def test_only_what_is_ticked(self):
        a = self.save(*self.OLD, quoteRef='T-1')
        b = self.save(line('Low loader 30T,45ft', 3150), supersede=[{'id': a['id'], 'rev': a['rev'], 'at': [1]}])
        x = self.q.get(a['id'])
        self.assertEqual([l['type'] for l in x['lines']], ['10T lorry', 'Platform 30T 45ft', 'Escort'])
        g = x['replacedLines'][0]
        self.assertEqual((g['type'], g['rate'], g['now'], g['byNo'], x['state']), ('Low loader 30T 45ft', 3300, 3150, b['recordNo'], 'Valid'))
        self.assertEqual([(o['recordNo'], [(c['type'], c['old'], c['new'], c['dir']) for c in o['history'][0]['changes']]) for o in self.told], [(a['recordNo'], [('Low loader 30T 45ft', 3300, 3150, 'down')])])
        with self.assertRaises(self.q.Conflict):                    # the page was older than what is stored: nothing is saved
            self.save(line('10T lorry', 1300), supersede=[{'id': a['id'], 'rev': a['rev'], 'at': [0]}])
        self.assertEqual(len([r for r in self.q.listing() if r['supplier'] == 'Test55 Haulage' and r['lines'][0]['rate'] == 1300]), 0)
        y = self.q.put_back(a['id'], 0, x['rev'], self.who)
        self.assertEqual([(l['type'], l['rate']) for l in y['lines']], [(l['type'], l['rate']) for l in a['lines']])
        self.assertNotIn('replacedLines', y)
        with self.assertRaises(self.q.Conflict):
            self.q.put_back(a['id'], 0, x['rev'], self.who)

    def test_nothing_left_is_out_of_use(self):
        a = self.save(*self.OLD, quoteRef='T-2')
        b = self.save(line('10T lorry', 1200), supersede=[{'id': a['id'], 'rev': a['rev'], 'at': [0, 1, 2]}])
        x = self.q.get(a['id'])
        self.assertEqual((x['state'], x['replacedByNo'], len(x['lines'])), ('Withdrawn', b['recordNo'], 4))
        self.assertEqual(self.q.withdraw(a['id'], self.who, back=True)['state'], 'Valid')

    def test_deleted_and_put_back(self):
        a = self.save(*self.OLD, quoteRef='T-3', validUntil='2027-03-17')
        self.q.delete(a['id'], self.who)
        L = [x for x in self.q.deleted() if x['id'] == a['id']]
        self.assertEqual((len(L), L[0]['recordNo'], len(L[0]['lines'])), (1, a['recordNo'], 4))
        x = self.q.undelete(a['id'], self.who)
        for k in ('recordNo', 'supplier', 'lines', 'validUntil', 'project', 'quoteRef', 'createdAt'):
            self.assertEqual(x[k], a[k], k)
        self.assertEqual([r for r in self.q.deleted() if r['id'] == a['id']], [])
        self.assertEqual(self.q.undelete(a['id'], self.who)['recordNo'], a['recordNo'])      # clicked twice
        self.assertEqual(len([r for r in self.q.listing() if r['id'] == a['id']]), 1)
        with self.assertRaises(KeyError):
            self.q.undelete('00000000-0000-0000-0000-000000000000', self.who)

    def test_a_fee_is_deleted_and_put_back(self):
        a = self.save(*self.OLD, quoteRef='T-6', quotedTotal={'total': 8400})
        a = self.q.hide(a['id'], [0], True, a['rev'], self.who)                 # one is hidden: the places count it
        x = self.q.drop_fees(a['id'], [1], a['rev'], self.who)
        self.assertEqual(([l['type'] for l in x['lines']], [l['type'] for l in x['hiddenLines']], x['hiddenLines'][0]['at']), (['Platform 30T 45ft', 'Escort'], ['10T lorry'], 0))
        self.assertEqual((x['replacedLines'][0]['type'], x['replacedLines'][0]['deleted'], x['replacedLines'][0]['who'], 'quotedTotal' in x), ('Low loader 30T 45ft', True, 'alex', False))
        with self.assertRaises(ValueError):
            self.q.drop_fees(a['id'], [1], x['rev'], self.who)                  # the last price of the quotation
        with self.assertRaises(self.q.Conflict):
            self.q.drop_fees(a['id'], [2], a['rev'], self.who)
        for bad in ([], [9], [-1], ['1'], [True]):
            with self.assertRaises(ValueError):
                self.q.drop_fees(a['id'], bad, x['rev'], self.who)
        y = self.q.put_back(a['id'], 0, x['rev'], self.who)
        y = self.q.hide(a['id'], 'all', False, y['rev'], self.who)
        self.assertEqual([l['type'] for l in y['lines']], [l['type'] for l in self.OLD])
        self.assertEqual((y['quotedTotal'], 'quotedWas' in y, 'replacedLines' in y), ({'total': 8400}, False, False))

    def test_a_hidden_fee_does_not_move_what_is_replaced(self):
        a = self.save(*self.OLD, quoteRef='T-7')
        a = self.q.hide(a['id'], [0], True, a['rev'], self.who)
        self.save(line('Low loader 30T,45ft', 3150), supersede=[{'id': a['id'], 'rev': a['rev'], 'at': [0]}])       # the first one the page shows
        x = self.q.get(a['id'])
        self.assertEqual((x['replacedLines'][0]['type'], [l['type'] for l in x['lines']], x['hiddenLines'][0]['at']), ('Low loader 30T 45ft', ['Platform 30T 45ft', 'Escort'], 0))

    def test_a_whole_new_quotation_starts_clean(self):
        a = self.save(*self.OLD, quoteRef='T-8')
        x = self.q.drop_fees(a['id'], [1], a['rev'], self.who)
        y = self.q.replace(a['id'], {'supplier': 'Test55 Haulage', 'lines': [line('10T lorry', 1350)], 'quoteRef': 'T-9'}, 'new prices', self.who)
        self.assertNotIn('replacedLines', y)
        self.assertEqual(y['history'][0]['replacedLines'][0]['type'], 'Low loader 30T 45ft')
        self.assertTrue(x)

    def test_its_number_was_taken_meanwhile(self):
        a = self.save(*self.OLD, quoteRef='T-4')
        self.q.delete(a['id'], self.who)
        b = self.save(line('10T lorry', 990), quoteRef='T-5')
        x = self.q.undelete(a['id'], self.who)
        self.assertNotEqual(x['recordNo'], b['recordNo'])


if __name__ == '__main__':
    unittest.main()
