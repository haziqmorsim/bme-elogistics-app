"""1D32 · What a fee is: the browser and the server give one answer; a price added up by kind; a job is not compared with itself; the trip a
fee names. The whole-page checks of "Map supplier quote" are in tests/javascript/test_v1d32_fee_mapping.js."""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'backend'))
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


def read(f):
    return open(os.path.join(ROOT, f), encoding='utf-8').read()


import fee_map        # noqa: E402
import fee_sections   # noqa: E402
import quote_kinds    # noqa: E402
import whole_parts    # noqa: E402
import fee_km         # noqa: E402

# ---- the browser's copy of the map is the server's map, and answers the same
JS = r"""
const W=process.argv[1]+'/web/';require(W+'fee_names.js');const T=require(W+'fee_types.js');require(W+'quote_record_calc.js');
const C=require(process.argv[1]+'/tests/javascript/fee_mapping_cases.js'),names=[...new Set([...C.flatMap(s=>[...s.rows,...s.lines.map(l=>l[0])]),...T.TYPES.map(t=>t[1])])];
const src=require('fs').readFileSync(W+'fee_types.js','utf8'),set=k=>JSON.parse(src.match(new RegExp('\\b'+k+'=new Set\\((\\[[^\\]]*\\])\\)'))[1]);
const cut=globalThis.BMQuoteCalc||{};
console.log(JSON.stringify({types:T.TYPES,secondary:set('SECONDARY'),noise:set('NOISE'),sub:set('SUB'),names,answers:names.map(n=>{const c=T.classify(n);return [c.types,c.side||'',c.dg]})}));
"""
got = json.loads(subprocess.run(['node', '-e', JS, ROOT], capture_output=True, text=True, timeout=60).stdout)
check('the kinds of fee are the same list', got['types'] == [list(t) for t in fee_map.TYPES], [a for a, b in zip(got['types'], fee_map.TYPES) if a != list(b)][:3])
check('… and the words they are told apart by', got['secondary'] == sorted(fee_map._SECONDARY) and got['noise'] == sorted(fee_map._NOISE) and got['sub'] == sorted(fee_map._SUB))
diff = []
for n, (types, side, dg) in zip(got['names'], got['answers']):
    c = fee_map.classify(n)
    if types != list(c.types):
        diff.append((n, types, list(c.types)))
check('%d names: browser and server say the same fee' % len(got['names']), len(got['names']) > 150 and not diff, diff[:5])
check('every kind of fee has its section', all(k in read('backend/fee_sections.py') for k in ('CANAL', 'EMISSION', 'AMS', 'ENS', 'ISF', 'PHYTOSANITARY', 'CERTIFICATE_OF_ORIGIN', 'EXTRA_DROP', 'SHUNTING', 'COURIER')))
check('Master List fee names go with the page', "'names'" in read('server.py') and 'BMFeeTypes.setNames' in read('web/quotation_workbench.js'))

# ---- a job that takes a whole quotation, read from a file: the price of a kind is still its fees
bid = {'rate': '1420', 'qty': '1', 'uom': 'LOT', 'quote': {'src': 'file', 'per': 'LOT', 'parts': [{'d': 'THC', 'a': 1370, 'r': 1370, 'q': 1, 'u': 'CONT'}, {'d': 'Seal fee', 'a': 50, 'r': 50, 'q': 1, 'u': 'SHPT'}]}}
check('a price added up from a file gives its fees back', [p['description'] for p in whole_parts.of(bid)] == ['THC', 'Seal fee'], whole_parts.of(bid))
check('… not after it was changed by hand', whole_parts.of({**bid, 'rate': '1500'}) == [])

# ---- Analysis: a job's own prices are not its history
tr = read('backend/trip_requests.py')
check('a job is not compared with its own prices', tr.count('job_numbers.same(') >= 2, tr.count('job_numbers.same('))
wb = read('web/quotation_workbench.js')
check('Analysis reads a rate as the worksheet does', "readRate:v=>{const e=qxEvaluate(v,'rate')" in wb and 'const JA_FX=new Map()' in wb)

# ---- the review page: no number twice, no name twice
iv = read('web/invoice_verification.js')
check('the steps are numbered once', not re.search(r"['>]\d · (?:Prepared|Approved|Manager)", iv), re.findall(r"['>]\d · \w+", iv)[:5])
check('the quoted name is said only when it differs', 'sameName(r.quoteName,r.name)' in iv)

print('%d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
