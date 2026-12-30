"""BoilerMech 1D48 · one fee under many names is one fee everywhere: the history of the Analysis, the worksheet's last price and the invoice check"""
import sys
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(APP / 'backend'))
import cost_history as H  # noqa: E402
import fee_map as M  # noqa: E402
import invoice_verification as V  # noqa: E402
import quotation_price_history as Q  # noqa: E402
import same_price as S  # noqa: E402

SAME = [('BAF', 'Bunker adjustment factor'), ('FAF', 'Fuel adjustment factor'), ('EBS', 'Emergency bunker surcharge'), ('Fuel surcharge', 'FSC'), ('EBS / Emergency Bunker Surcharge', 'EBS'),
        ('Demurrage', 'Demmurage'), ('Destination THC', 'Destination Terminal Handling Charges'), ('Origin Terminal Handling Charge', 'O-THC'), ('Courier', 'Courier of documents'),
        ('B/L fee', 'B/L doc fee'), ('Unloading', 'Off-loading'), ('Waiting time', 'Idling charges'), ('Lashing', 'Chocking'), ('O/F', 'Ocean freight'), ('Haulage', 'Trucking')]
OTHER = [('Loading', 'Unloading'), ('Stuffing', 'Unstuffing'), ('Lift on', 'Lift off'), ('LSS', 'LSF'), ('THC origin', 'THC destination'), ('BAF', 'FAF'), ('B/L fee', 'Telex release'),
         ('Haulage', 'Extra pick up point'), ('B/L fee', 'B/L amendment'), ('Haulage', 'Haulage recovery surcharge'), ('Import duty', 'Import permit')]


def entry(fee, uom='SET', origin='Boilermech, Subang', dest='Jakarta, Indonesia'):
    return dict(id=fee, source='journey', fee=fee, feeText=fee, origin=origin, dest=dest, uom=uom, qty=1, unitRate=100.0, net=100.0, supplier='Alpha Example', date='2026-11-02', equipment=[], trusted=True)


def why(a, b, **k):
    return S.why_not(S.Ask(a, k.get('origin', 'Boilermech, Subang'), k.get('dest', 'Jakarta, Indonesia'), '', k.get('uom', 'SET')), entry(b, **{x: k[x] for x in k if x != 'uom'}))


class Names(unittest.TestCase):
    def test_analysis(self):
        for a, b in SAME:
            self.assertEqual((why(a, b), why(b, a)), ('', ''), (a, b))
        for a, b in OTHER:
            self.assertNotEqual(why(a, b), '', (a, b))
            self.assertNotEqual(why(b, a), '', (b, a))

    def test_last_price_and_worksheet(self):
        for a, b in SAME:
            self.assertTrue(H._last_same_fee(a, b) and H._last_same_fee(b, a), (a, b))
            self.assertTrue(Q.name_match(a, b) and Q._same_ride(a, b), (a, b))
        for a, b in OTHER:
            self.assertFalse(H._last_same_fee(a, b), (a, b))

    def test_invoice_check(self):
        for a, b in SAME:
            if (a, b) not in (('Waiting time', 'Idling charges'), ('Lashing', 'Chocking')):
                self.assertGreaterEqual(V.match_score(a, b), .78, (a, b))

    def test_kinds(self):
        self.assertEqual(M.classify('Destination Terminal Handling Charges').types, ('THC',))
        self.assertEqual(M.classify('Destination charges').types, ('LOCAL_CHARGES',))
        self.assertEqual(M.classify('Lifting permit (JPJ)').types, ('PERMIT',))
        self.assertEqual(M.classify('AWB fuel surcharge').types, ('FAF',))
        self.assertEqual(set(M.classify('Bill of lading and documents').types), {'BILL_OF_LADING', 'DOCUMENTATION'})

    def test_import_clearance(self):
        way = dict(origin='Shanghai, China', dest='Boilermech, Subang')
        self.assertEqual(why('Customs clearance', 'Import customs clearance', **way), '')
        self.assertEqual(why('Customs clearance', 'Import customs clearance'), 'fee')         # an export: the other end
        self.assertEqual(why('THC', 'Destination THC', **way), 'fee')                         # the port of loading has one too

    def test_unit(self):
        self.assertEqual(S.Ask('Customs clearance', 'A', 'B', '', 'PORT KLANG').unit, '')
        self.assertEqual(S.Ask('Customs clearance', 'A', 'B', '', 'ABC').unit, '')
        for u in ('SET', 'BL', 'B/L', 'CONT', '40HC', 'CBM', 'W/M', 'TRIP', 'KG', 'LOT', 'SHPT', 'UNIT', 'DAY', 'PCS', 'PALLET'):
            self.assertNotEqual(S.Ask('Storage', 'A', 'B', '', u).uom, '', u)

    def test_no_place(self):
        self.assertEqual(S._named('Door to door delivery'), ('', ''))
        self.assertEqual(S._named('Haulage Subang to Port Klang')[1].upper(), 'PORT KLANG')

    def test_other_routes_only_when_asked(self):
        js = (APP / 'web/job_analysis.js').read_text(encoding='utf-8')
        self.assertIn('on other routes: <button', js)
        self.assertNotIn('S.auto', js)


class Delete(unittest.TestCase):
    def test_only_his_own_job(self):
        import quotation_board as B
        job = {'createdByUserId': 7, 'createdBy': 'Alex Example', 'status': 'Draft'}
        me = lambda i, role='user', name='': {'id': i, 'role': role, 'username': name}      # noqa: E731
        self.assertEqual(B.why_not_delete(job, me(7)), '')
        self.assertEqual(B.why_not_delete(job, me('7')), '')
        for role in ('user', 'manager', 'coo'):
            self.assertIn('Alex Example', B.why_not_delete(job, me(8, role)), role)
        self.assertEqual(B.why_not_delete(job, me(1, 'admin')), '')
        self.assertNotEqual(B.why_not_delete(job, None), '')
        old = {'createdBy': 'alex@example.com', 'status': 'Draft'}                             # before the account was kept with it
        self.assertEqual(B.why_not_delete(old, me(3, name='Alex@Example.com')), '')
        self.assertNotEqual(B.why_not_delete(old, {'id': 4, 'role': 'user', 'username': 'sam', 'displayName': 'alex@example.com'}), '')
        self.assertNotEqual(B.why_not_delete({'createdBy': 'Legacy record (not recorded)'}, me(3)), '')
        self.assertNotEqual(B.why_not_delete({}, me(3)), '')

    def test_approved(self):
        import quotation_board as B
        from unittest import mock
        with mock.patch.object(B, 'current_status', return_value='Finalized'):
            self.assertIn('approved', B.why_not_delete({'createdByUserId': 7}, {'id': 7, 'role': 'user'}))
            self.assertEqual(B.why_not_delete({'createdByUserId': 7}, {'id': 7, 'role': 'manager'}), '')

    def test_asked_by_the_server_too(self):
        src = (APP / 'server.py').read_text(encoding='utf-8')
        a = src.index('no=quotation_board.why_not_delete(before')
        self.assertLess(a, src.index('out=quotation_board.delete_doc('))


if __name__ == '__main__':
    unittest.main()
