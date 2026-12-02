"""V156A regression tests: past-quotation template index (equipment tags, supplier grouping)."""
import json, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '←', info)


import quotation_templates as qt

cases = {
    "Ocean Freight 20'GPDG": {'20GP DG'}, "THC 40'HCDG": {'40HC DG'}, '20DG': {'20GP DG'}, '1 x 40\' HC': {'40HC'},
    '40HQ': {'40HC'}, '20GP': {'20GP'}, '40FR': {'40FR'}, '40OT': {'40OT'}, '45HC': {'45HC'}, "20' GP DG": {'20GP DG'},
    'Conventional vessel / barge': {'Conventional vessel / barge'}, 'BREAK BULK cargo': {'Conventional vessel / barge'},
    'Tongkang to Kuching': {'Conventional vessel / barge'}, 'LCL 12 CBM': {'LCL'}, 'Low loader to site': {'Low loader'},
    '10T 20FT lorry': set(), '20ft': set(), 'PER 40HC': {'40HC'}, 'REF4020GP': set(),
}
for text, want in cases.items():
    got = qt.equipment_tags(text)
    check('tags ' + text, got == want, got)

for name, key in [('CNC', 'CNC'), ('CNC Freight Services Sdn Bhd', 'CNC'), ('FM GLOBAL LOGISTICS (M) SDN BHD', 'FM'),
                  ('cls', 'CLS'), ('Q Express Line', 'QEXPRESS'), ('UNIMAJU', 'UNIMAJU')]:
    check('supplier key ' + name, qt.supplier_key(name) == key, qt.supplier_key(name))
check('acronym CLS', qt.supplier_acronym('COMPLETE LOGISTIC SPECIALISTS SDN BHD') == 'CLS')
check('acronym QEL', qt.supplier_acronym('Q EXPRESS LINE SDN BHD') == 'QEL')

# summaries of the real source quotations
src = json.load(open('data/quotation_source_payloads.json'))
by = {x['project']: qt.summarize('id-' + x['project'], '2026-11-25', x['document']) for x in src['documents']}
check('MP0815 plan equipment', by['MP0815']['planEquipment'] == ['20GP', '20GP DG', '40HC', '40HC DG'], by['MP0815']['planEquipment'])
check('PB0942 plan equipment', set(by['PB0942']['planEquipment']) >= {'20GP', '20GP DG', '40HC', '40FR'}, by['PB0942']['planEquipment'])
check('PB0931 conventional', 'Conventional vessel / barge' in by['PB0931']['equipment'])
check('PB0932 suppliers', [s['key'] for s in by['PB0932']['suppliers']] == ['CNC', 'CLS', 'QEL', 'UNIMAJU'])
check('MP0815 fee count', by['MP0815']['feeCount'] == 70, by['MP0815']['feeCount'])
check('preview is short', all(len(x) <= 60 for x in by['PB0942']['feePreview']))

print(f'\nV156A PYTHON TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
