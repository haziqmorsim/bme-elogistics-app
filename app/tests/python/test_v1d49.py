"""BoilerMech 1D49 · the quotations of an old project for a new project number too"""
import json
import sys
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(APP / 'backend'))
import quote_records as R  # noqa: E402

ME = {'id': 1, 'username': 'alex', 'role': 'user'}


class AlsoFor(unittest.TestCase):
    def setUp(self):
        self.db = {'a': {'id': 'a', 'project': 'PB0958', 'rev': 3}, 'b': {'id': 'b', 'project': 'PB0958 & PB0960'}}
        self.log = []
        self.kept = R.get, R._update

        def update(i, actor, fn, action):
            rec = json.loads(json.dumps(self.db[i]))
            fn(rec)
            self.db[i] = rec
            self.log.append(action)
            return rec
        R.get, R._update = self.db.get, update

    def tearDown(self):
        R.get, R._update = self.kept

    def test_taken_off(self):
        self.db['a']['alsoFor'] = ['PB0999', 'PB1000']                                              # given before 1D65; now a copy is made (test_v1d65)
        self.assertEqual(R.share(['a'], 'pb0999', False, ME)[0]['alsoFor'], ['PB1000'])
        self.assertNotIn('alsoFor', R.share(['a'], 'PB1000', False, ME)[0])
        self.assertEqual(self.log, ['NOT_FOR', 'NOT_FOR'])

    def test_refused(self):
        for ids, no in (([], 'PB0999'), (['a'], ''), (['a'], 'mill'), ('a', 'PB0999')):
            with self.assertRaises(ValueError):
                R.share(ids, no, True, ME)
        with self.assertRaises(KeyError):
            R.share(['a', 'zz'], 'PB0999', True, ME)
        self.assertEqual(self.log, [])                                                          # one is not there: none is changed

    def test_server_asks_for_edit_access(self):
        src = (APP / 'server.py').read_text(encoding='utf-8')
        part = src[src.index("if url=='/api/quote-records/also'"):][:420]
        self.assertIn("access.allowed(user,'quotedata','edit')", part)


if __name__ == '__main__':
    unittest.main()
