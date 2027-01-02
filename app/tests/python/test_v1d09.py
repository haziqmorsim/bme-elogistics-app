"""1D09 · Packing list: the load plan safe and tight (tests/javascript/test_v1d09_packing.js), fragile goods kept from heavy ones."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


r = subprocess.run(['node', os.path.join(ROOT, 'tests/javascript/test_v1d09_packing.js')], capture_output=True, text=True, timeout=110)
check('the load plan', r.returncode == 0, r.stdout[-600:] + r.stderr[-300:])
js = r"""
global.window=global;window.BMPackFit=require(process.argv[1]+'/web/packing_fit.js');
global.document={addEventListener(){},querySelector(){return null}};global.localStorage={getItem(){return null},setItem(){}};
require(process.argv[1]+'/web/packing_combine.js');const T=window.BMPackCombine._test;
const pk=(id,desc,kg)=>({id,n:1,L:1.2,W:1,H:1,kg,ptype:'CRATE',sec:'EXAMPLE VALVES',cat:'VALVES',pickup:'EXAMPLE PACKER',items:[{desc,qty:10,uom:'PCS'}]});
const P=T.prep({packages:[pk('G-1','STEEL GATE VALVE 6',900),pk('G-2','SIGHT GLASS 12',60),pk('G-3','STEEL GLOBE VALVE 4',300)]},null);
console.log(JSON.stringify([T.mix(P[1],P[0]),T.mix(P[2],P[0])]));
"""
r = subprocess.run(['node', '-e', js, ROOT], capture_output=True, text=True, timeout=60)
check('Combine keeps glass out of a crate of steel, and still puts steel with steel', r.stdout.strip() == '["fragile goods are not put in with heavy ones",""]', r.stdout + r.stderr[-400:])
page = open(os.path.join(ROOT, 'web/packing_loadplan.js'), encoding='utf-8').read()
check('the page keeps a plan with which package stands on which', 'R.lorries.map(l=>P.groupOf(l))' in page and "bm.lp.deep11." in page)
check('the longer search uses the new planner', 'packing_lorry.js?v=1D66' in page)
for f_ in ('web/packing_lorry.js', 'web/packing_loadplan.js', 'web/packing_fit.js', 'tests/javascript/test_v1d09_packing.js'):
    check(f_ + ' is in English', not re.search('[\u4e00-\u9fff]', open(os.path.join(ROOT, f_), encoding='utf-8').read()))
print('1D09: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
