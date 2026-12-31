"""1D66 (asked): the plan of a packing list saved for everybody, and "Undo save". Synthetic only."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
import packing_advice as A  # noqa: E402

PLAN = {'groups': [{'type': 'c40h', 'keys': ['0:0:P-1', '1:0:P-2'], 'on': [-1, 0]}, {'type': 'c20', 'keys': ['2:0:P-3']}], 'on': ['c20', 'c40', 'c40h'], 'view': 'after', 'without': ['P-9'],
        'rules': {'P-1': 'alone', 'P-2': 'bad'}, 'handling': [{'id': 'P-3', 'rule': 'top', 'why': 'soft'}, {'id': 'P-4', 'rule': 'x'}], 'sum': {'types': "1 × 20' GP + 1 × 40' HC", 'least': 1, 'left': 0, 'packages': 3, 'kg': 1200, 'cbm': 14.2}}


class Clean(unittest.TestCase):
    def test_only_what_a_plan_is(self):
        p = A.clean({**PLAN, 'more': 'x' * 9, 'sum': {**PLAN['sum'], 'kg': float('nan')}})
        self.assertEqual((len(p['groups']), p['groups'][0]['on'], p['view'], p['without'], p['rules']), (2, [-1, 0], 'after', ['P-9'], {'P-1': 'alone'}))
        self.assertEqual(([h['id'] for h in p['handling']], p['sum']['n'], p['sum']['kg']), (['P-3'], 2, None))
        self.assertNotIn('more', p)

    def test_refused(self):
        for bad in (None, [], {}, {'groups': []}, {'groups': [{'type': 'c40', 'keys': []}]}, {'groups': [{'type': 'c40', 'keys': ['a']}, {'type': 'c40', 'keys': ['a']}]}):
            with self.assertRaises(A.AdviceError):
                A.clean(bad)
        with self.assertRaises(A.AdviceError):
            A.put('not-an-id', 'container', PLAN)
        with self.assertRaises(A.AdviceError):
            A.put('00000000-0000-0000-0000-000000000000', 'train', PLAN)


def local_database():
    import socket
    from urllib.parse import urlsplit
    try:
        return socket.gethostbyname(urlsplit(os.environ.get('BOILERMECH_DATABASE_URL', '')).hostname or 'none.invalid').startswith('127.')
    except OSError:
        return False


@unittest.skipUnless(local_database(), 'only on a database of this computer')
class Saved(unittest.TestCase):
    def setUp(self):
        import packing_history
        self.h, self.who = packing_history, {'id': 1, 'name': 'Alex', 'displayName': 'Alex', 'role': 'manager'}
        self.id = packing_history.save({'label': 'T66 test list', 'packages': [{'id': 'P-1', 'desc': 'Steel parts', 'L': 2, 'W': 1, 'H': 1, 'kgEach': 400, 'n': 1, 'ptype': 'CRATE'}]}, self.who)['id']

    def tearDown(self):
        try:
            self.h.delete(self.id, self.who)
        except KeyError:
            pass

    def test_everybody_sees_it_until_it_is_undone(self):
        self.assertEqual(A.of(self.id), {})
        s = A.put(self.id, 'container', PLAN, self.who)
        self.assertTrue(s['savedAt'] and s['savedBy'])
        A.put(self.id, 'lorry', {'groups': [{'type': 'r24', 'keys': ['0:0:P-1']}]}, self.who)
        got = A.of(self.id)
        self.assertEqual((sorted(got), got['container']['groups'], got['container']['savedBy']), (['container', 'lorry'], PLAN['groups'], s['savedBy']))
        self.assertEqual(A.summaries()[self.id]['container'], "1 × 20' GP + 1 × 40' HC")
        A.put(self.id, 'container', {'groups': [{'type': 'c40', 'keys': ['0:0:P-1']}]}, self.who)                   # saved again: the new one only
        self.assertEqual(len(A.of(self.id)['container']['groups']), 1)
        self.assertEqual((A.drop(self.id, 'container', self.who), A.drop(self.id, 'container', self.who)), ({'removed': True}, {'removed': False}))
        self.assertEqual(sorted(A.of(self.id)), ['lorry'])
        self.h.delete(self.id, self.who)                                                                             # the list goes: its plans go with it
        self.assertEqual(A.of(self.id), {})
        with self.assertRaises(KeyError):
            A.put(self.id, 'container', PLAN, self.who)


class Wired(unittest.TestCase):
    def test_server(self):
        s = (ROOT / 'server.py').read_text(encoding='utf-8')
        part = s[s.index("if url=='/api/quotation-board/packing-list/advice':"):][:900]
        self.assertIn('packing_advice.drop(', part)
        self.assertIn('packing_advice.put(', part)
        self.assertNotIn("packing-list/advice' and method=='POST':level='view'", s)                                 # saving needs edit access


if __name__ == '__main__':
    unittest.main()
