"""V1C·15 (round 15): the saved-shipments search can find a list by what is inside it.

  · every saved list in the library carries `find`: the package descriptions, categories, package numbers, suppliers and
    item lines as plain words, each once, capped in length — so typing "drum" or "firebrick" finds the shipment.

Synthetic data only — a temporary SQLite file, no customer or supplier document and no live database.
"""
import os
import sqlite3
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import packing_history as ph         # noqa: E402
import packing_store as pst          # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, info)


def pkg(pid, desc, items, pickup='YARD A', n=1):
    return {'id': pid, 'n': n, 'desc': desc, 'cat': 'Other', 'kgEach': 100.0, 'kg': 100.0 * n, 'L': 1.0, 'W': 1.0, 'H': 1.0, 'cbmEach': 1.0, 'cbm': 1.0 * n,
            'sheet': 'PACKING LIST', 'pickup': pickup, 'items': [{'desc': d, 'qty': q, 'uom': u} for d, q, u in items]}


tmp = tempfile.mkdtemp()
dbp = os.path.join(tmp, 'v1c15.sqlite')
real = (ph.db, pst.db)
ph.db = pst.db = types.SimpleNamespace(connect=lambda p, timeout=30: sqlite3.connect(dbp))
ph._ready = pst._ready = False
try:
    ph.save({'label': 'TEST 01 · 1st shipment', 'file': 't.xlsx', 'info': {'endUser': 'MILL T'},
             'packages': [pkg('T-1', 'TEST VESSEL SHELL', [('Test vessel shell', 1, 'UNIT')], 'MAKER ONE'),
                          pkg('T-2', 'LOOSE PARTS', [('Test firebrick 230 x 114', 500, 'PCS'), ('Test gasket ring', 12, 'PCS'), ('test FIREBRICK 230 x 114', 20, 'PCS')], 'MAKER TWO')]})
    big = [pkg(f'B-{k}', f'TEST PART NUMBER {k}', [(f'Test item line {k} with a fairly long description', k, 'PCS')]) for k in range(400)]
    ph.save({'label': 'TEST 02', 'file': 'b.xlsx', 'info': {}, 'packages': big})
    lib = {h['label']: h for h in ph.list_saved()}
    t = lib.get('TEST 01 · 1st shipment') or {}
    f = t.get('find') or ''
    check('a saved list carries its words for the search', bool(f), sorted(t))
    check('… the package descriptions, numbers and suppliers', all(w in f for w in ('TEST VESSEL SHELL', 'LOOSE PARTS', 'T-2', 'MAKER TWO')), f)
    check('… and the item lines inside the packages', 'Test gasket ring' in f and 'Test firebrick 230 x 114' in f, f)
    check('each word once (case does not make a second copy)', f.upper().count('FIREBRICK 230 X 114') == 1, f)
    b = lib.get('TEST 02') or {}
    check('a long list is capped, so the library stays light', 0 < len(b.get('find') or '') <= 6000, len(b.get('find') or ''))
    check('the library list still does not send every package row', '_rows' not in t and 'packages' not in t, sorted(t))
finally:
    ph.db, pst.db = real
    ph._ready = pst._ready = False

print(f'V1C15 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
