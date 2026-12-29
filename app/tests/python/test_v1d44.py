"""1D44 · the same quotation scanned a second time: said, not saved twice; the page (quote_same.js) and the server (quote_same.py) agree."""
import json
import os
import random
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
import quote_same  # noqa: E402

SHA = 'a' * 64


def rec(i, **k):
    fees = k.pop('fees', [('Sea freight', 350.0, 'CBM'), ('Pick up', 420.0, 'TRIP'), ('Delivery', 380.0, 'TRIP'), ('Permit', 55.5, 'SET')])
    return {'id': i, 'recordNo': 'Q-%s' % i, 'supplier': 'Kestrel Freight Sdn Bhd', 'origin': 'Port Klang', 'destination': 'Kuching', 'quoteDate': '2026-11-05', 'validUntil': '2026-11-30',
            'lines': [{'type': t, 'rate': r, 'uom': u, 'currency': 'MYR'} for t, r, u in fees], 'createdAt': '2026-12-01T0%s:00' % i, **k}


CASES = [
    # the one asked for: no number, the route in other words, another copy of the file
    (rec(1), rec(2, origin='Port Klang (door)', destination='Kuching, Sarawak', supplier='KESTREL FREIGHT'), 'same'),
    (rec(1, source={'sha': SHA}), rec(2, files=[{'sha': SHA}], supplier='Read otherwise'), 'file'),
    (rec(1, source={'sha': SHA}), rec(2, source={'sha': SHA}, destination='Bandar Kinabalu', fees=[('Freight', 900.0, 'TRIP')]), ''),      # two in one paper
    (rec(1, quoteRef='KF/26-11'), rec(2, quoteRef='KF 26 11', quoteDate=''), 'same'),
    (rec(1, quoteRef='KF2611'), rec(2, quoteRef='KF2611', quoteDate='2026-12-10'), 'again'),
    (rec(1, quoteRef='KF2611'), rec(2, quoteRef='KF2611', fees=[('Sea freight', 410.0, 'CBM')]), 'number'),
    (rec(1), rec(2, quoteDate='2026-12-10', validUntil='2026-12-31'), 'again'),
    (rec(1), rec(2, supplier='Harbour Line'), ''),
    (rec(1, quoteRef='KF2611'), rec(2, quoteRef='KF2612'), 'like'),
    (rec(1), rec(2, destination='Tawau'), 'like'),
    (rec(1, fees=[('Lorry', 1800.0, 'TRIP')]), rec(2, fees=[('Lorry', 1800.0, 'TRIP')], destination='Tawau'), ''),
    (rec(1, fees=[('Lorry', 1800.0, 'TRIP')]), rec(2, fees=[('Lorry', 1850.0, 'TRIP')]), ''),
    (rec(1), rec(2, fees=[('Sea freight', 350.0, 'CBM'), ('Pick up', 420.0, 'TRIP'), ('Delivery', 380.0, 'TRIP')]), 'same'),        # one line not read
    # typed in before with one line, scanned now with every fee: the total and the day say it
    (rec(1, fees=[('Door to door', 1205.5, 'LOT')], quotedTotal={'total': 1205.5}), rec(2, quotedTotal={'total': 1205.5}), 'same'),
    (rec(1, fees=[('Door to door', 1205.5, 'LOT')], quotedTotal={'total': 1205.5}), rec(2, quotedTotal={'total': 1300.0}), ''),
    (rec(1, apart=['2']), {**rec(2), 'id': '2'}, ''),
    (rec(1), rec(2, supplier=''), ''),
    (rec(1, fees=[('All in', 1800.0, 'LOT')]), rec(2, fees=[('All in', 1800.0, 'LOT')], origin='Port Klang (door)', destination='Kuching port, Sarawak'), 'same'),
    (rec(1, fees=[('All in', 1800.0, 'LOT')]), rec(2, fees=[('All in', 1800.0, 'LOT')], destination='Limbang, Sarawak'), ''),
    (rec(1, destination='Kuching, Sarawak'), rec(2, destination='Limbang, Sarawak'), 'like'),
]


class Same(unittest.TestCase):
    def test_what_is_the_same(self):
        for n, (a, b, want) in enumerate(CASES):
            self.assertEqual(quote_same.of(a, b), want, n)
            self.assertEqual(quote_same.of(b, a), want, 'the other way round %d' % n)

    @unittest.skipUnless(shutil.which('node'), 'node is not here')
    def test_the_page_says_the_same(self):
        rnd, pairs = random.Random(44), [(a, b) for a, b, _ in CASES]
        for _ in range(400):
            def one(i):
                fees = [(t, rnd.choice([350.0, 420.0, 55.5]), 'TRIP') for t in ('A', 'B', 'C', 'D')[:rnd.randint(0, 4)]]
                return rec(i, fees=fees, supplier=rnd.choice(['Kestrel Freight Sdn Bhd', 'KESTREL FREIGHT', 'Kestrel', 'Harbour Line']), quoteDate=rnd.choice(['', '2026-11-05', '2026-11-06']),
                           quoteRef=rnd.choice(['', 'KF-1', 'KF1', 'KF2611', 'KF 2611', 'X9921']), destination=rnd.choice(['Kuching', 'Kuching port, Sarawak', 'Limbang, Sarawak', 'Sarawak', '']), quotedTotal={'total': rnd.choice([0, 1205.5, 900])}, source={'sha': rnd.choice([SHA, 'b' * 64, ''])})
            pairs.append((one(1), one(2)))
        js = "const S=require(process.argv[1]);const P=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(P.map(p=>S.of(p[0],p[1]))))"
        out = subprocess.run(['node', '-e', js, str(ROOT / 'web' / 'quote_same.js')], input=json.dumps(pairs), capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(out.stdout), [quote_same.of(a, b) for a, b in pairs], out.stderr)

    def test_only_what_is_sure_stops_a_save(self):
        rows = [rec(3), rec(4, withdrawn=True), rec(5, quoteDate='2026-12-01', validUntil=''), rec(6, supplier='Harbour Line')]
        self.assertEqual([x['id'] for x in quote_same.among({**rec(9), 'id': ''}, rows)], [3])


NUMBERS = ['pb0958', 'PB 0958', 'PB-0958', 'PB0958 - Copy', 'PB0958 \u2013 copy 2', 'PB0923 & PB0924', 'PB0923/24', 'pb0923 and pb0924', 'PB0923, 0924', 'PO/2026/0123', 'po 4500123', 'MP25-01', 'PBO958',
           '4500-12', 'PB0958 rev 1', 'ST 0764a', '', '  ', 'PB0923A AND PB0924', 'pb0923;pb0923', '12', 'A 1', 'PB0923 / PB0999 / 77', 'Site and store', 'PB0923+1', 'PB0923-24']


class Projects(unittest.TestCase):
    def test_one_number_however_it_is_typed(self):
        import project_no as P
        for v in NUMBERS[:5]:
            self.assertEqual((P.key(v), P.shown(v)), ('PB0958', 'PB0958'), v)
        self.assertEqual(P.keys('PB0923/24'), ['PB0923', 'PB0924'])
        self.assertEqual(P.keys('PO/2026/0123'), ['PO/2026/0123'])
        self.assertFalse(P.same('PB0958', 'PB09581'))

    @unittest.skipUnless(shutil.which('node'), 'node is not here')
    def test_the_page_has_the_same_rules(self):
        import project_no as P
        js = "const P=require(process.argv[1]);const L=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(L.map(v=>[P.key(v),P.keys(v),P.shown(v)])))"
        out = subprocess.run(['node', '-e', js, str(ROOT / 'web' / 'project_no.js')], input=json.dumps(NUMBERS), capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(out.stdout), [[P.key(v), P.keys(v), P.shown(v)] for v in NUMBERS], out.stderr)


class Quicker(unittest.TestCase):
    def test_side_by_side_gives_the_same_in_order(self):
        import side_by_side as B
        import threading
        import time

        def job(i):
            time.sleep(.01 * (5 - i))
            if i == 3:
                raise ValueError('no')
            return i, threading.current_thread().name
        got = B.run([lambda i=i: job(i) for i in range(5)])
        self.assertEqual([ok for ok, _ in got], [True, True, True, False, True])
        self.assertEqual([v[0] for ok, v in got if ok], [0, 1, 2, 4])
        self.assertEqual(B.run([]), [])
        with B.busy(99):
            self.assertFalse(B.free())
            self.assertEqual({v[1] for ok, v in B.run([lambda i=i: job(i) for i in range(3)])}, {threading.current_thread().name})
        self.assertEqual(B._FREE._value, B._spare())

    def test_a_bundle_of_scans_is_known_at_once(self):
        try:
            import io
            import pymupdf as fitz
            from PIL import Image
        except ImportError:
            self.skipTest('no PDF library')
        import quote_text_read as Q
        b = io.BytesIO()
        Image.new('L', (400, 560), 230).save(b, 'PNG')

        def pdf(typed):
            with fitz.open() as d:
                for i in range(4):
                    p = d.new_page()
                    p.insert_image(p.rect, stream=b.getvalue())
                    if typed and i == 1:
                        p.insert_text((60, 80), 'Ocean freight RM 900.00')
                return d.tobytes()
        self.assertTrue(Q._all_scan(pdf(False)))
        self.assertFalse(Q._all_scan(pdf(True)))
        self.assertFalse(Q._all_scan(b'no pdf'))
        self.assertIsNone(Q.exact_look(pdf(False), 'a.pdf'))

    def test_a_file_read_once_is_kept_with_its_document(self):
        import quote_text_read as Q
        doc = {'body': 'Quotation\nOcean freight\tRM 900.00 per container\nTHC\tRM 450.00 per container\nTotal\tRM 1,350.00', 'pages': []}
        a = Q.reading(doc)
        n, was = [], Q._read_now
        Q._read_now = lambda d: n.append(1) or was(d)
        try:
            b = Q.reading(doc)
            b['lines'].clear()
            self.assertEqual((Q.reading(doc), n), (a, []))
            Q.reading({**doc, 'body': doc['body'] + '\nSeal RM 30.00'})
            self.assertEqual(n, [1])
        finally:
            Q._read_now = was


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
        try:
            quote_records.listing()
        except Exception as exc:                                                    # no database here
            raise unittest.SkipTest(str(exc)[:80])
        cls.made = []

    @classmethod
    def tearDownClass(cls):
        for i in cls.made:
            try:
                cls.q.delete(i, cls.who)
            except KeyError:
                pass

    def body(self, **k):
        b = rec(1, supplier='Test44 Forwarding', project='PB4444', **k)
        for x in ('id', 'recordNo', 'createdAt'):
            b.pop(x)
        return b

    def test_asked_kept_apart_and_made_one(self):
        a = self.q.save(self.body(), self.who)
        self.made.append(a['id'])
        with self.assertRaises(self.q.SavedAlready) as e:
            self.q.save({**self.body(destination='Kuching, Sarawak'), 'askSame': True}, self.who)
        self.assertEqual([x['recordNo'] for x in e.exception.same], [a['recordNo']])
        b = self.q.save({**self.body(source={'sha': 'c' * 64, 'name': 'x.pdf'}, quoteRef='T44-1'), 'askSame': True, 'apart': [a['id']]}, self.who)
        self.made.append(b['id'])
        self.assertEqual(b['apart'], [a['id']])
        self.assertEqual(quote_same.of(self.q.get(a['id']), self.q.get(b['id'])), '')
        with self.assertRaises(PermissionError):
            self.q.merge(a['id'], b['id'], {'username': 'u', 'role': 'user'})
        one = self.q.merge(a['id'], b['id'], self.who)
        self.assertEqual((one['recordNo'], one['quoteRef'], one['source']['sha']), (a['recordNo'], 'T44-1', 'c' * 64))
        self.assertIsNone(self.q.get(b['id']))
        with self.assertRaises(KeyError):
            self.q.merge(a['id'], b['id'], self.who)

    def test_a_save_without_the_question_is_as_before(self):
        for _ in range(2):
            self.made.append(self.q.save(self.body(fees=[('Lorry', 990.0, 'TRIP')]), self.who)['id'])


if __name__ == '__main__':
    unittest.main()
