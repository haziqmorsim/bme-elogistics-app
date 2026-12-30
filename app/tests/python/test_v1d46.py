"""1D46 · fee mapping: the names suppliers write, each to its own kind of fee — whatever stands beside it (a size, a place, a number, "incl. SST")"""
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '../../backend')]
import fee_map as m          # noqa: E402
import fee_names             # noqa: E402
import fee_sections          # noqa: E402

WORDS = json.load(open(os.path.join(HERE, '../fixtures/fee_words.json'), encoding='utf-8'))
BESIDE = ['%s 40HC', '%s (per container)', '%s at Port Klang', '%s per B/L', '%s *subject to SST', '%s @ RM 50.00', '1. %s', '(a) %s', '%s (if any)',
          '%s subject to 6%% SST', '%s incl. SST', '%s (excl. of SST)', '%s from Subang to Port Klang']


class FeeMapping(unittest.TestCase):
    def test_every_name_goes_to_its_fee(self):
        wrong = [(n, k, m.classify(n).types) for k, L in WORDS.items() for n in L if m.classify(n).types[:1] != (k,)]
        self.assertEqual(wrong, [])
        self.assertGreater(sum(map(len, WORDS.values())), 600)

    def test_what_stands_beside_it_does_not_matter(self):
        skip = {'ALL_IN', 'OTHER'}
        wrong = [(s % n, k, m.classify(s % n).types) for k, L in WORDS.items() if k not in skip for n in L for s in BESIDE if m.classify(s % n).types[:1] != (k,)]
        self.assertEqual(wrong, [])

    def test_the_tax_itself_stays_the_tax(self):
        for n in ('SST 6%', 'Service tax', 'SST', 'GST'):
            self.assertEqual(m.classify(n).primary, 'VAT', n)
        self.assertEqual(fee_names.standard('SST 6%'), 'SST 6%')

    def test_one_fee_under_two_names(self):
        for a, b in (('Freight forwarding fee', 'Forwarding agent fee'), ('Duty', 'Import duty'), ('Wharf charges', 'Port dues'), ('Sidelifter', 'Side loader'), ('Offloading', 'Unloading'),
                     ('Destuffing', 'Unstuffing'), ('Form D', 'C/O'), ('Phyto cert', 'Phytosanitary certificate'), ('Ocean freight incl. SST', 'O/F'), ('Express release', 'TLX release'), ('Fuel levy', 'FAF')):
            self.assertEqual(m.same_fee(a, b), 'same', (a, b))

    def test_two_fees_are_never_one(self):
        for a, b in (('Freight rate surcharge', 'Freight rate'), ('Lorry demurrage', 'Demurrage'), ('Heavy cargo surcharge', 'Ocean freight'), ('Customs clearing', 'Customs scanning'), ('Service tax', 'Service charge'),
                     ('Importer security filing', 'Security fee'), ('Port fees', 'Airport fee'), ('Diesel surcharge', 'Haulage'), ('Heat treatment', 'Fumigation'), ('Container weighing fee', 'Container cleaning')):
            self.assertNotEqual(m.same_fee(a, b), 'same', (a, b))

    def test_every_kind_has_its_place_in_the_analysis(self):
        self.assertEqual({t for t in m.LABEL if fee_sections.section_for(t) == fee_sections.OTHER}, {'CARGO_VALUE', 'ADMIN', 'OTHER'})

    def test_english_only(self):
        for f in ('backend/fee_map.py', 'backend/fee_names.py', 'web/fee_types.js', 'web/fee_names.js', 'web/local_quotes.js', 'web/kind_history.js'):
            self.assertIsNone(re.search('[\u4e00-\u9fff]', open(os.path.join(HERE, '../..', f), encoding='utf-8').read()), f)


if __name__ == '__main__':
    unittest.main()
