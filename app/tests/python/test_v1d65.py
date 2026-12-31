"""1D65 (asked): "Use for another project" makes a copy for that project, on its own from then on; a deleted quotation goes away for good after two days, or at once.
Synthetic only."""
import datetime
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
import quote_same  # noqa: E402


def local_database():
    import socket
    from urllib.parse import urlsplit
    try:
        return socket.gethostbyname(urlsplit(os.environ.get('BOILERMECH_DATABASE_URL', '')).hostname or 'none.invalid').startswith('127.')
    except OSError:
        return False


class Same(unittest.TestCase):
    def test_a_copy_is_not_saved_twice(self):
        a = {'id': 'a', 'supplier': 'Orion Lavish Trading', 'quoteRef': 'T65-1', 'quoteDate': '2026-12-01', 'origin': 'Subang', 'destination': 'Kulim', 'lines': [{'type': 'Lorry 10T', 'rate': 900}]}
        self.assertEqual(quote_same.of({**a, 'id': 'b'}, a), 'same')
        self.assertEqual(quote_same.of({**a, 'id': 'b', 'copyOf': 'a'}, a), '')
        self.assertEqual(quote_same.of({**a, 'id': 'b', 'copyOf': 'a'}, {**a, 'id': 'c', 'copyOf': 'a'}), '')


@unittest.skipUnless(local_database(), 'only on a database of this computer')
class Copies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import quote_records
        cls.q, cls.who = quote_records, {'id': 1, 'name': 'Alex', 'displayName': 'Alex', 'role': 'manager'}

    def setUp(self):
        self.clear()

    def tearDown(self):
        self.clear()

    def of(self, no):
        return [r for r in self.q.listing() if r.get('project') == no]

    def clear(self):
        for r in self.q.listing():
            if str(r.get('project')).startswith('PB65'):
                self.q.delete(r['id'], self.who)

    def save(self, supplier='Test65 Haulage', **k):
        return self.q.save({'supplier': supplier, 'mode': 'Land', 'project': 'PB6501', 'origin': 'Boilermech, Subang', 'destination': 'Kulim, Kedah', 'quoteRef': 'T65', 'validUntil': '2027-03-17',
                            'lines': [{'type': 'Lorry 10T', 'rate': 900, 'uom': 'TRIP'}], **k}, self.who)

    def test_a_copy_of_its_own(self):
        a = self.save()
        b, = self.q.share([a['id']], 'PB6502', True, self.who)
        self.assertNotEqual(b['id'], a['id'])
        self.assertNotEqual(b['recordNo'], a['recordNo'])
        self.assertEqual((b['project'], b['copyOf'], b['copiedFrom']), ('PB6502', a['id'], {'recordNo': a['recordNo'], 'project': 'PB6501'}))
        for k in ('supplier', 'lines', 'validUntil', 'quoteRef', 'origin', 'destination'):
            self.assertEqual(b[k], a[k], k)
        self.assertEqual({k: v for k, v in self.q.get(a['id']).items()}, a)                        # the first one is as it was
        with self.assertRaises(ValueError):
            self.q.share([a['id']], 'PB6502', True, self.who)                                      # there already
        with self.assertRaises(ValueError):
            self.q.share([b['id']], 'PB6501', True, self.who)                                      # nor back again
        c, = self.q.share([b['id']], 'PB6503', True, self.who)
        self.assertEqual(c['copyOf'], a['id'])
        # changed in one: the other keeps its price
        self.q.save({**b, 'lines': [{'type': 'Lorry 10T', 'rate': 850, 'uom': 'TRIP'}]}, self.who)
        self.assertEqual((self.q.get(a['id'])['lines'][0]['rate'], self.q.get(b['id'])['lines'][0]['rate'], self.q.get(b['id'])['copyOf']), (900, 850, a['id']))

    def test_deleting_one_project_leaves_the_other(self):
        a, x = self.save(), self.save('Sample65 Lorry')
        got = self.q.share([a['id'], x['id']], 'PB6502', True, self.who)
        self.assertEqual(len(got), 2)
        plan = self.q.project_plan('PB6502')
        self.assertEqual((sorted(r['id'] for r in plan['delete']), plan['keep']), (sorted(r['id'] for r in got), []))
        self.q.delete_project('PB6502', [r['id'] for r in got], self.who)
        self.assertEqual((len(self.of('PB6501')), len(self.of('PB6502'))), (2, 0))
        self.assertEqual(len(self.q.share([a['id']], 'PB6502', True, self.who)), 1)                # and it can be given again
        self.q.delete_project('PB6501', [a['id'], x['id']], self.who)
        self.assertEqual((len(self.of('PB6501')), len(self.of('PB6502'))), (0, 1))

    def test_one_that_served_two_numbers_before(self):
        a = self.save(project='PB6501 & PB6502')
        r = self.q.delete_for(a['id'], 'PB6502', self.who)
        self.assertEqual(r['project'], 'PB6501')
        with self.assertRaises(ValueError):
            self.q.delete_for(a['id'], 'PB6501', self.who)
        with self.assertRaises(PermissionError):
            self.q.delete_for(a['id'], 'PB6501', {'role': 'user'})

    def test_gone_after_two_days_or_at_once(self):
        a, b, c = self.save(), self.save('Sample65 Lorry'), self.save('Example65 Cargo')
        for r in (a, b, c):
            self.q.delete(r['id'], self.who)
        mine = lambda: {x['id']: x for x in self.q.deleted() if x['id'] in (a['id'], b['id'], c['id'])}      # noqa: E731
        self.assertEqual(len(mine()), 3)
        left = datetime.datetime.fromisoformat(mine()[a['id']]['until']) - datetime.datetime.now(datetime.timezone.utc)
        self.assertTrue(datetime.timedelta(hours=47) < left <= datetime.timedelta(days=2), left)
        with self.assertRaises(PermissionError):
            self.q.purge([a['id']], {'role': 'user'})
        self.assertEqual(self.q.purge([a['id'], 'zz'], self.who), {'purged': [a['id']]})
        self.assertEqual(set(mine()), {b['id'], c['id']})
        with self.assertRaises(KeyError):
            self.q.undelete(a['id'], self.who)
        old = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=2, minutes=5)).isoformat()
        with self.q._conn() as con:
            con.execute("UPDATE bm_change_audit SET event_at=? WHERE entity_type='quote_record' AND action='DELETE' AND entity_id=?", (old, b['id']))
            con.commit()
        self.assertEqual(set(mine()), {c['id']})
        with self.assertRaises(KeyError):
            self.q.undelete(b['id'], self.who)
        self.assertEqual(self.q.undelete(c['id'], self.who)['project'], 'PB6501')
        self.q.delete(c['id'], self.who)                                                             # deleted once more: two days again
        self.assertEqual(set(mine()), {c['id']})


class Page(unittest.TestCase):
    def test_words(self):
        q, l, s = ((ROOT / p).read_text(encoding='utf-8') for p in ('web/quote_records.js', 'web/local_quotes.js', 'server.py'))
        self.assertIn('gets its own copy', q)
        self.assertIn("['valid', 'soon', 'ended', 'all'].includes(k)", l)
        self.assertNotIn('60 days, under', q)
        part = s[s.index("if url=='/api/quote-records/purge'"):][:300]
        self.assertIn("access.allowed(user,'quotedata','edit')", part)
        self.assertTrue(json)


if __name__ == '__main__':
    unittest.main()
