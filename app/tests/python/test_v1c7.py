"""V1C·7 (round 7): what must stay true.

  · a packing list saved by an EARLIER version (package rows only — no item lines, no section, no kind of package)
    opens on every page: the rows are brought to today's shape, the 3D page draws the packages, and nothing is
    "proven" on a list whose contents are not known;
  · a list is never explained against an earlier copy of itself, and a list uploaded now stands in for its saved copy;
  · two lists known in different detail are compared at the detail both have (never "new" on one side and
    "not shipped" on the other only because one of them has no item lines);
  · "+N more" in the difference check opens, the Analysis page is one key card plus folds.

Synthetic data only — no customer or supplier document is used here.
"""
import copy
import json
import os
import re
import sqlite3
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import packing_api as api            # noqa: E402
import packing_diff as pd            # noqa: E402
import packing_history as ph         # noqa: E402
import packing_insight as pi         # noqa: E402
import packing_list as pl            # noqa: E402
import packing_methods as pm         # noqa: E402
import packing_sections as ps        # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, info)


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
        return fh.read()


def pkg(pid, desc, L, W, H, kg, items=None, n=1, sec='', ptype='CASE', pickup='YARD A', cat='Other'):
    return {'id': pid, 'n': n, 'desc': desc, 'cat': cat, 'key': pl.item_key(desc), 'kgEach': kg / n, 'kg': kg, 'L': L, 'W': W, 'H': H, 'cbmEach': L * W * H,
            'cbm': L * W * H * n, 'sheet': 'PACKING LIST', 'items': [{'desc': d, 'qty': q, 'uom': u} for d, q, u in (items or [])], 'pickup': pickup, 'sec': sec,
            'secRaw': sec, 'ptype': ptype}


OLD = ('id', 'n', 'desc', 'cat', 'key', 'kgEach', 'kg', 'L', 'W', 'H', 'cbmEach', 'cbm', 'sheet')     # what V165B saved for a package


def old(rows):
    """The rows the way an early version stored them (and the way the database still returns them)."""
    return json.loads(json.dumps([{k: p[k] for k in OLD} for p in rows]))


def boiler(tag, tube_len, brick_h, extra=()):
    """A small synthetic shipment: a drum, a tube bundle with two tube families, bricks, a fan."""
    rows = [
        pkg(tag + '-1', 'STEAM DRUM C/W INTERNALS', 6.7, 1.9, 2.1, 11000, [('STEAM DRUM', 1, 'UNIT'), ('DRUM INTERNALS', 1, 'SET')], sec='STEAM DRUM', ptype='PACKAGE'),
        pkg(tag + '-2', '3" DIA TUBE NO. BMWT 0001', tube_len, 1.5, 0.6, 5200, [('3" TUBE REF. BB 4500MM', 60, 'PCS'), ('3" TUBE REF. FF 4500MM', 40, 'PCS')], sec='3" DIA TUBE', ptype='BUNDLE'),
        pkg(tag + '-3', 'COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 1.2, 1.15, brick_h, 1800, [('COMMON RED BRICKS 215 X 100 X 65', 650, 'PCS')], sec='REFRACTORY'),
        pkg(tag + '-4', 'ID FAN MODEL 730 SWSI', 2.4, 2.1, 2.3, 2600, [('ID FAN', 1, 'UNIT')], sec='FANS', ptype='PACKAGE'),
    ]
    return {'label': 'PB' + tag, 'packages': rows + list(extra), 'info': {'capacity': '35T'}, 'unmeasured': []}


# ── 1. rows saved by earlier versions are brought to today's shape ───────────────────────────────────────
A = boiler('7', 4.8, 1.2)
B = boiler('8', 5.4, 1.5)
rows = ph.upgrade(old(A['packages']))
check('an old row gets an item list, text fields and no "per"', all(isinstance(p['items'], list) and p['items'] == [] and p['per'] is None
                                                                     and all(isinstance(p[k], str) for k in ('sec', 'secRaw', 'ptype', 'pickup', 'doNo', 'lorry')) for p in rows), rows[0])
check('sizes and weights are kept as numbers', rows[0]['L'] == 6.7 and rows[0]['kg'] == 11000 and rows[0]['n'] == 1 and abs(rows[0]['cbm'] - A['packages'][0]['cbm']) < 1e-9)
mid = old(A['packages'])
for p, q in zip(mid, A['packages']):
    p['items'] = [{'desc': i['desc'], 'qty': i['qty'], 'uom': i['uom']} for i in q['items']]            # the first V1C: items, nothing else
mid[1]['items'].append('not a row')
rows2 = ph.upgrade(mid)
check('item lines saved by a later version are kept, junk is dropped', len(rows2[1]['items']) == 2 and rows2[1]['items'][0]['qty'] == 60 and rows2[0]['sec'] == '')
check('junk rows are dropped, missing numbers become 0', ph.upgrade([None, 'x', {'id': 'Z-1'}]) == [dict(ph.upgrade([{'id': 'Z-1'}])[0])] and ph.upgrade([{'id': 'Z-1'}])[0]['L'] == 0.0)

# ── 2. a saved list without item lines opens: the same result shape as any other list ────────────────────
tmp = tempfile.mkdtemp()
dbp = os.path.join(tmp, 'v1c7.sqlite')
real_db = ph.db
ph.db = types.SimpleNamespace(connect=lambda p, timeout=30: sqlite3.connect(dbp))
ph._ready = False
try:
    cx = ph._connect()
    for lab, x in (('PB7', A), ('PB8', B)):
        pk = old(x['packages'])
        cx.execute('INSERT INTO bm_packing_list_history(id,label,file,info,totals,packages,saved_at,saved_by) VALUES(?,?,?,?,?,?,?,?)',
                   ('0' * 35 + lab[-1], lab, lab + '.xlsx', json.dumps({'capacity': '35T'}), json.dumps({'packages': len(pk), 'cbm': round(sum(p['cbm'] for p in pk), 3), 'kg': sum(p['kg'] for p in pk)}),
                    json.dumps(pk), '2026-01-0%s' % lab[-1], 'early version'))
    cx.commit()
    saved = ph.list_saved(with_packages=True)
    check('saved lists say they carry no item lines', [h['itemLines'] for h in saved] == [0, 0] and all(p['items'] == [] and p['sec'] for h in saved for p in h['packages']), [h['itemLines'] for h in saved])
    cur = next(h for h in saved if h['label'] == 'PB8')
    res = pl.analyze_saved(cur, saved)
    x = res['lists'][0]
    check('opened: flagged as saved without item lines, sections worked out from the descriptions', x['noItems'] is True and x['fromHistory'] and len(x['sections']) >= 3, [s['sec'] for s in x['sections']])
    api_db, api.packing_store.db = api.packing_store.db, ph.db
    api.packing_store._ready = False
    try:
        out = api.decorate(res, saved, {})
    finally:
        api.packing_store.db = api_db
        api.packing_store._ready = False
    y = out['lists'][0]
    check('every package reaches the 3D page with an item list, a fill record and a like-key', all(isinstance(p['items'], list) and 'fill' in p and p['lk'] for p in y['packages']), y['packages'][0])
    ins = res['insight']['PB8']
    check('the insight says so, and proposes nothing', ins['bare'] is True and ins['bareRefs'] == ['PB7'] and not [a for a in ins['actions'] if a.get('proven')], [a for a in ins['actions'] if a.get('proven')][:2])
    check('the difference is read from the package rows', ins['diff']['rowsOnly'] is True and abs(ins['diff']['scope'] + ins['diff']['packing'] + ins['diff']['pending'] - ins['diff']['dCbm']) < 0.06, ins['diff']['dCbm'])
    # the Excel file is uploaded again and saved: the fuller list replaces the copy of the same name …
    ph.save({'label': 'PB7', 'file': 'PB7.xlsx', 'info': {'capacity': '35T'}, 'packages': copy.deepcopy(A['packages'])})
    # … and a list that an early version saved under another name is recognised as an earlier copy
    ph.save({'label': 'PB8 · 1st shipment', 'file': 'PB8.xlsx', 'info': {'capacity': '35T'}, 'packages': copy.deepcopy(B['packages'])})
    lib = {h['label']: h for h in ph.list_saved()}
    check('the library: full lists, and the old copy marked as replaced', lib['PB7']['itemLines'] > 0 and lib['PB8']['itemLines'] == 0 and lib['PB8'].get('copyOf') == ['PB8 · 1st shipment']
          and 'copyOf' not in lib['PB7'] and '_rows' not in lib['PB8'], {k: (v['itemLines'], v.get('copyOf')) for k, v in lib.items()})
finally:
    ph.db = real_db
    ph._ready = False

# ── 3. nothing is proven without contents ────────────────────────────────────────────────────────────────
full_cur, full_ref = boiler('8', 5.4, 1.5), boiler('7', 4.8, 1.2)
def bare_list(x):
    pk = ph.upgrade(old(x['packages']))
    ps.tag(pk)
    return {'label': x['label'], 'packages': pk, 'info': x['info']}


plan_full = pl.reduction_plan(full_cur, [full_ref], {})
steps = [s['id'] for a in plan_full['actions'] for s in a['steps']]
check('with item lines: the bricks packed lower before are a proven step', '8-3' in steps and plan_full['bare'] is False and plan_full['bareRefs'] == [], (steps, plan_full['proven']))
for name, c, r in (('bare list', bare_list(full_cur), full_ref), ('bare benchmark', full_cur, bare_list(full_ref)), ('both bare', bare_list(full_cur), bare_list(full_ref))):
    plan = pl.reduction_plan(c, [r], {})
    check(f'{name}: no step is called proven', plan['actions'] == [] and plan['proven'] == 0, plan['actions'][:1])
single = boiler('9', 5.4, 1.5)
single['packages'][3]['items'] = []                                   # one package without lines on a list that has lines: one single thing
ref9 = boiler('7', 4.8, 1.2)
ref9['packages'][3].update({'L': 2.2, 'cbmEach': 2.2 * 2.1 * 2.3, 'cbm': 2.2 * 2.1 * 2.3})
ref9['packages'][3]['items'] = []
plan9 = pl.reduction_plan(single, [ref9], {})
check('a single package without lines on a fully read list still compares by weight', '9-4' in [s['id'] for a in plan9['actions'] for s in a['steps']], plan9['actions'])

# ── 4. a list is never explained against an earlier copy of itself ───────────────────────────────────────
copy8 = {'label': 'PB8 (old)', 'packages': ph.upgrade(old(B['packages'])), 'info': {'capacity': '35T'}}
ps.tag(copy8['packages'])
check('same rows under another name = the same shipment', pi.same_shipment(full_cur, copy8) and not pi.same_shipment(full_cur, full_ref) and pi.copies(full_cur, [copy8, full_ref]) == ['PB8 (old)'])
check('too few rows never count as a copy', not pi.same_shipment({'packages': B['packages'][:2]}, {'packages': B['packages'][:2]}))
check('the benchmark is the other boiler, not the copy', pi.choose_benchmark(full_cur, [copy8, full_ref])['label'] == 'PB7')
check('…unless the copy is asked for by name', pi.choose_benchmark(full_cur, [copy8, full_ref], 'PB8 (old)')['label'] == 'PB8 (old)')
check('only a copy in the library: no benchmark at all', pi.choose_benchmark(full_cur, [copy8]) is None)
I4 = pi.insight(full_cur, [copy8, full_ref], pl.reduction_plan(full_cur, [copy8, full_ref], {}))
check('the insight names the copy and compares with the other boiler', I4['copies'] == ['PB8 (old)'] and I4['diff']['ref']['label'] == 'PB7' and I4['bare'] is False and I4['bareRefs'] == ['PB8 (old)'])
M = pm.for_list(full_cur, [copy8, full_ref], {})
check('"packed before" never shows the copy', M and all(e['list'] == 'PB7' for k in M for e in M[k]['lists']), {k: [e['list'] for e in v['lists']] for k, v in M.items()})

# ── 5. lists known in different detail are compared at the detail both have ──────────────────────────────
D_full = pd.explain(copy.deepcopy(full_cur), copy.deepcopy(full_ref))
D_mix = pd.explain(copy.deepcopy(full_cur), bare_list(full_ref))
D_mix2 = pd.explain(bare_list(full_cur), copy.deepcopy(full_ref))
D_bare = pd.explain(bare_list(full_cur), bare_list(full_ref))
kinds = lambda D: sorted({p['kind'] for r in D['rows'] for p in r['parts']})
check('full against full: tube families, nothing new or gone', D_full['rowsOnly'] is False and not {'new', 'gone'} & set(kinds(D_full))
      and any(p['key'].startswith('TUBE ') for r in D_full['rows'] for p in r['parts']), kinds(D_full))
for name, D in (('full against bare', D_mix), ('bare against full', D_mix2), ('bare against bare', D_bare)):
    check(f'{name}: read from the rows, the same component on both sides', D['rowsOnly'] is True and not {'new', 'gone'} & set(kinds(D)) and abs(D['dCbm'] - D_full['dCbm']) < 0.01, (kinds(D), D['dCbm']))
check('the three row-only readings agree', abs(D_mix['packing'] - D_bare['packing']) < 0.01 and abs(D_mix2['scope'] - D_bare['scope']) < 0.01)
check('the lists themselves are left as they were', full_cur['packages'][1]['items'] and full_cur['packages'][1]['secRaw'] == '3" DIA TUBE')

# ── 6. a list uploaded now stands in for its saved copy of the same name ─────────────────────────────────
up_cur, up_ref = copy.deepcopy(full_cur), copy.deepcopy(full_ref)
for x in (up_cur, up_ref):
    x.update({'issues': [], 'totals': {}, 'file': x['label'] + '.xlsx'})
hist = [dict(bare_list(full_ref), totals={})]                          # the benchmark is in the library, saved without item lines
res6 = pl._finish([up_cur, up_ref], [], hist)
ins6 = res6['insight']['PB8']
check('the fresh read is the benchmark, not its saved copy', ins6['diff']['rowsOnly'] is False and ins6['bareRefs'] == [] and ins6['refs'] == ['PB7'], (ins6['bareRefs'], ins6['refs']))
check('…so the proven step is found', any(a.get('proven') for a in ins6['actions']) and res6['plans']['PB8']['bareRefs'] == [])
srv = read('server.py')
check('the insight route does the same for lists uploaded together', "others=[h for h in others if h['label']!=e['label']]+[e]" in srv)
check('decorate: the lists read now come first', api.decorate.__doc__ and "[u for u in uploaded if u['label'] != x['label']] + [h for h in hist" in read('backend/packing_api.py'))

# ── 7. "+N more": the packages of a component are all sent, the page opens them ──────────────────────────
many = {'label': 'PBM', 'packages': [pkg('M-%d' % i, 'INSULATION WOOL 100KG/M3', 1.2, 1.0, 1.0, 100, [('ROCKWOOL', 10, 'ROLLS')], sec='INSULATION & CLADDING') for i in range(1, 31)], 'info': {}}
few = {'label': 'PBF', 'packages': [pkg('F-%d' % i, 'INSULATION WOOL 100KG/M3', 1.2, 1.0, 1.0, 100, [('ROCKWOOL', 10, 'ROLLS')], sec='INSULATION & CLADDING') for i in range(1, 4)], 'info': {}}
side = pd.explain(many, few)['rows'][0]['parts'][0]['cur']
check('all 30 packages of a component reach the page', len(side['packages']) == 30 and side['more'] == 0, (len(side['packages']), side['more']))
page, css, board, fit = read('web/packing_page.js'), read('web/packing_page.css'), read('web/packing_board.js'), read('web/packing_fit.js')
check('the page: "+N more" is a button that opens and closes', 'data-dxmore=' in page and 'dxMore.has(k)?dxMore.delete(k):dxMore.add(k)' in page and 'Show fewer' in page and '<li class="more">' not in page)
check('…styled as a link in both themes', '.pk-app .pk-keymore,.pk-app .pk-dxmore,.pk-app .pk-dxid{color:var(--accent)}' in css)

# ── 8. the Analysis page: one key card, the rest folds ───────────────────────────────────────────────────
a0, a1 = page.index('function analysisHtml('), page.index('function keyHtml(')
body = page[a0:a1]
check('the page is the summary card plus titled parts', '${keyHtml(x,I,RD)}' in body and body.count("['") >= 6 and 'data-foldall' in body and 'function sect(no,id,title,sum,body,flag)' in page)
for fid in ('read', 'chart', 'dx', 'sup', 'fit', 'pkgs'):   # 1C81: no 'opt'
    check(f'part "{fid}"', f"['{fid}'," in body)
check('parts remember whether they are open', "store.get('folds2'," in page and "root.addEventListener('toggle'" in page and "folds.has(id)?' open':''" in page)
k0, k1 = page.index('function keyHtml('), page.index('/* 2 · Reading check')
key = page[k0:k1]
check('the summary card: verdict and four tiles, nothing else', all(s in key for s in ('pk-keyv', "tile('What is shipped'", "tile('How it is packed'", "tile('Proven repacks'"))
      and 'pk-keypts' not in key and 'pk-keydo' not in key and 'pk-umrow' not in key)
check('one benchmark select, in the key card', page.count('id="pkRef"') == 1 and 'id="pkRef"' in key)
check('lists without item lines are explained where they are opened', 'saved without its item lines' in key and 'the same packages as ${esc(x.label)}' in key and 'itemLines===0' in page)
check('the long "big and light" list shows three first', 'light.slice(0,3)' in page and 'data-light' in page)
check('fold styles', all(s in css for s in ('.pk-fold>summary', '.pk-foldb', '.pk-keygrid', '.pk-keycats', '.pk-kpis4')))

# ── 9. the 3D page never goes blank ──────────────────────────────────────────────────────────────────────
check('the board gives every package an item list before it draws', 'if(!Array.isArray(p.items))p.items=[]' in board and 'const bare=!(x.packages||[]).some(p=>p.items.length)' in board)
check('one part that fails does not blank the others', "function part(name,fn,sel)" in board and "part('totals',bar,'.pkb-bar')" in board and 'failed:true' in board)
check('a package without known contents is not called empty', "label:'contents not saved'" in board and "label:'no items listed'" in board and "label:'empty'" not in board)
check('the engine: nothing known inside = no fill, no room, not reliable', 'const nothing=!res.blocks.length;' in fit and 'res.complete&&!nothing&&!equip' in fit and 'res.complete&&!nothing&&!res.snug' in fit)
check('the engine refuses to put things into a package it knows nothing about', 'so the room in it is not known' in fit and 'does not say whether it is a case' in fit)

# ── 10. quotation: a section's name and its buttons stay together ────────────────────────────────────────
q = read('web/quotation_workbench.css')
check('the title group is the sticky unit', re.search(r'\.sheet-section-row \.sheet-section-title\{position:sticky;left:8px;z-index:8;width:max-content', q) is not None
      and re.search(r'\.sheet-section-row \.sheet-section-title strong\{position:static;left:auto\}', q) is not None)

# ── 11. quantities: "300 units before, 256 now" ───────────────────────────────────────────────────────────
qa = {'label': 'PBQ1', 'packages': [pkg('Q-1', 'COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 1.2, 1.15, 1.5, 1800, [('COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 256, 'PCS')], sec='REFRACTORY'),
                                    pkg('Q-2', '3" DIA TUBE NO. BMWT 0001', 4.8, 1.5, 0.6, 5200, [('3" BOILER TUBE REF. BB (1 OF 2)', 30, 'LGHS'), ('3" BOILER TUBE REF. BB (2 OF 2)', 30, 'LGTHS')], sec='3" DIA TUBE', ptype='BUNDLE'),
                                    pkg('Q-3', 'INSULATION TILES', 1.2, 1.1, 1.1, 900, [('INSULATION TILES (SIZE: 300MM X 300MM X 65MM)', 150, 'PCS'), ('FIRE CLAY', 4, 'BAGS')], sec='REFRACTORY')], 'info': {}}
qb = {'label': 'PBQ0', 'packages': [pkg('R-1', 'COMMON RED BRICKS (SIZE: 215MM X 100MM X 65MM)', 1.2, 1.15, 1.5, 2100, [('COMMON RED BRICK (650PCS/CRATE)', 300, 'PCS')], sec='REFRACTORY'),
                                    pkg('R-2', '3" DIA TUBE NO. BMWT 0002', 4.8, 1.5, 0.6, 5200, [('3" BOILER TUBE REF. BB', 60, 'LGTH')], sec='3" DIA TUBE', ptype='BUNDLE'),
                                    pkg('R-3', 'INSULATION TILES', 1.2, 1.1, 1.1, 900, [('INSULATION TILE (144PCS/CRATE)', 144, 'PCS'), ('FIRE CLAY', 4, 'BAGS')], sec='REFRACTORY')], 'info': {}}
DQ = pd.explain(qa, qb)
byl = {p['label']: p for r in DQ['rows'] for p in r['parts']}
brick = next(p for k, p in byl.items() if 'BRICK' in k.upper())
check('the quantity of a component is compared: 300 before, 256 now', brick['qty'] == {'uom': 'PCS', 'ref': 300.0, 'cur': 256.0, 'd': -44.0}, brick['qty'])
check('…and the item line behind it is paired although it is worded differently', brick['lines'] == [{'item': brick['lines'][0]['item'], 'uom': 'PCS', 'ref': 300.0, 'cur': 256.0, 'd': -44.0}], brick['lines'])
tube = next(p for k, p in byl.items() if 'tubes BB' in k)
check('LGHS / LGTHS / LGTH are one unit; "(1 OF 2)" lines add up', tube['qty'] == {'uom': 'LGTHS', 'ref': 60.0, 'cur': 60.0, 'd': 0.0} and tube['lines'] == [], (tube['qty'], tube['lines']))
tile = next(p for k, p in byl.items() if 'TILE' in k.upper())
check('several units: the headline counts the component\'s own goods (tiles), not the bags packed with them', tile['qty']['uom'] == 'PCS' and tile['qty']['d'] == 6 and [l['d'] for l in tile['lines']] == [6.0]
      and tile['cur']['units'] == [{'uom': 'PCS', 'qty': 150.0}], (tile['qty'], tile['lines'], tile['cur']['units']))
check('units are spelled one way', pd.uom_key('Lghs') == pd.uom_key('LGTH') == 'LGTHS' and pd.uom_key('no.') == 'NOS' and pd.uom_key('pc') == 'PCS' and pd.uom_key('') == '')
check('the page shows it', 'function dxQty(' in page and "Quantity <small>" in page and 'item line${' in page and "'Delta quantity'" in page and 'function contentsTxt(' in page)

# ── 12. a package without weight / size is completed by hand ─────────────────────────────────────────────
raw = {'label': 'PBX', 'file': 'x.xlsx', 'info': {'capacity': '35T'}, 'packages': copy.deepcopy(A['packages']),
       'unmeasured': [{'id': '7-25', 'desc': 'VG STRUCTURE / VIBRATING GRATE', 'sec': 'VIBRATING GRATE', 'secRaw': 'VIBRATING GRATE', 'ptype': 'PACKAGE', 'pickup': 'YARD A',
                       'items': [{'desc': 'MOTOR 5.5HP', 'qty': 1, 'uom': 'UNIT'}]}]}
rec = ph.clean_list(raw)
done = ph.measure(rec, {'7-25': {'L': 6.9, 'W': 3.55, 'H': 2.7, 'kg': 16500}})
g25 = next(p for p in done['packages'] if p['id'] == '7-25')
check('the package joins the list with its figures, marked as typed in', g25['entered'] is True and abs(g25['cbm'] - 6.9 * 3.55 * 2.7) < 1e-3 and g25['kg'] == 16500 and g25['items'][0]['desc'] == 'MOTOR 5.5HP'
      and done['unmeasured'] == [] and 'unmeasured' not in done['info'], (g25, done['info']))
check('the totals follow', abs(done['totals']['cbm'] - rec['totals']['cbm'] - 6.9 * 3.55 * 2.7) < 0.01 and done['totals']['packages'] == rec['totals']['packages'] + 1)
check('saving keeps the mark', ph.clean_list(done)['packages'][[p['id'] for p in done['packages']].index('7-25')].get('entered') is True and 'entered' not in ph.clean_list(done)['packages'][0])
bad = 0
for v in ({'7-25': {'L': 6900, 'W': 3.55, 'H': 2.7, 'kg': 16500}}, {'7-25': {'L': 6.9, 'W': 3.55, 'H': 2.7}}, {'NOPE': {'L': 1, 'W': 1, 'H': 1, 'kg': 1}}, {}, None):
    try:
        ph.measure(rec, v)
    except ph.HistoryError:
        bad += 1
check('millimetres, a missing weight and unknown packages are refused', bad == 5, bad)
check('server: the completed list is read again as a whole', "url=='/api/quotation-board/packing-list/complete'" in srv and 'packing_history.measure(' in srv)
check('the page: a form per package, the benchmark\'s size on one click', all(k in page for k in ('data-umform=', 'data-umlike=', 'async function completeSize(', "api('/complete'")) and "addEventListener('submit'" in page)
miss = pd.explain({'label': 'N', 'packages': copy.deepcopy(A['packages'][:3]), 'unmeasured': [{'id': 'N-9', 'desc': 'ID FAN MODEL 730 SWSI', 'sec': 'FANS'}]}, copy.deepcopy(full_ref))['missing']
check('the benchmark\'s size is offered as a start', miss and miss[0]['likeSize'] == {'L': 2.4, 'W': 2.1, 'H': 2.3, 'kg': 2600}, miss)

# ── 13. the sheet check says what is wrong, and where ────────────────────────────────────────────────────
import io                                                                       # noqa: E402
import openpyxl                                                                 # noqa: E402
wb = openpyxl.Workbook()
ws = wb.active
ws.title = 'PB7300'
for row in (['PACKING LIST'], ['SERIAL NO : PB7300'], ['NO. OF PACKAGES', 'NO', 'ITEMS CODE', 'DESCRIPTIONS', 'QTY', 'UOM', 'GROSS WEIGHT (KG)', 'L', 'W', 'H', 'TOTAL (M3)', 'PICK-UP POINT', 'TOTAL WEIGHT'],
            ['S-1', 1, 'X', 'STEAM DRUM', 1, 'UNIT', 11000, 6.7, 1.9, 2.1, round(6.7 * 1.9 * 2.1, 3), 'YARD A', 11000],
            ['S-2 TO', 1, 'X', 'COMMON RED BRICKS', 1950, 'PCS', 1940, 1.18, 1.16, 1.51, round(1.18 * 1.16 * 1.51 * 3, 3), 'YARD B', 1940],
            ['S-4', None, None, '(650PCS/CASE)', None, 'X', 3],
            ['(3 CASES)', None, None, None, None, None, 5820],
            ['S-5', 1, 'X', 'ID FAN', 1, 'UNIT', 2600, 2.4, 2.1, 2.3, round(2.4 * 2.1 * 2.3, 3), 'YARD A', 2600],
            [None, None, None, None, None, None, 15540, None, None, None, round(6.7 * 1.9 * 2.1 + 1.18 * 1.16 * 1.51 * 3 + 2.4 * 2.1 * 2.3, 3), None, 15540]):
    ws.append(row)
buf = io.BytesIO()
wb.save(buf)
ISS = pl.analyze([('PB7300.xlsx', buf.getvalue())])['lists'][0]
texts = {i['kind']: i['text'] for i in ISS['issues']}
check('a wrong TOTAL WEIGHT cell is named, with the figure the list uses', 'weight' in texts and 'the TOTAL WEIGHT cell says 1,940 kg' in texts['weight'] and '× 3 packages = 5,820 kg' in texts['weight']
      and 'Counted here: 5,820 kg' in texts['weight'] and abs(ISS['totals']['kg'] - 19420) < 1, (texts, ISS['totals']))
check('…and the wrong grand total is traced to that cell', 'total' in texts and '(difference +3,880 kg)' in texts['total'] and 'exactly the TOTAL WEIGHT cell of S-2 TO S-4' in texts['total'], texts.get('total'))
check('the page keeps "no size" out of the error list and says the list is already corrected', "i.kind==='nosize'" in page and 'on the sheet itself' in page and 'already counts the corrected figure' in page)

# ── 14. the supplier figures can be checked ──────────────────────────────────────────────────────────────
vb = pi.vendor_bridge(full_cur, full_ref)
check('every supplier row carries its packages, and they add up to the row', all(abs(sum((p['now'] or {'cbm': 0})['cbm'] for p in v['parts']) - v['now']['cbm']) < 0.05
                                                                                and abs(sum((p['ref'] or {'cbm': 0})['cbm'] for p in v['parts']) - v['ref']['cbm']) < 0.05 for v in vb) and vb[0]['parts'][0]['now']['packages'][0]['id'], vb[0]['parts'][:1])
check('the page: Details on every supplier, with a sum line', 'data-vdet=' in page and 'pk-vsum' in page and 'Sum of the ${P.length} component' in page)

# ── 15. just uploaded: save to the library, or take it off the page ──────────────────────────────────────
check('cards carry Save to library and Remove', all(k in page for k in ('data-saveidx=', 'data-updrop=', 'data-upclear', 'data-saveall', 'Save to library', 'function dropUploaded(')))
check('removing never touches the library', 'Saved shipments are untouched' in page and "api('/history/'" not in page[page.index('function dropUploaded('):page.index('async function completeSize(')])
check('the page tabs are never cut by the upload hint', 'body #packingView .pk-hero-actions small{display:none}' in read('web/bm_v1c_design.css') and 'title="Excel, PDF or a scan (PDF / JPG / PNG) · several at once · the file is not stored"' in page)

# ── 16. Insights: cost per km, tidy, with details for every fee line ──────────────────────────────────────
im, icss = read('web/insights_map3d.js'), read('web/insights_map3d.css')
check('every fee line of a route has its own Details', 'function unitLines(' in im and 'feeDetail(r0,7,' in im and 'data-fdet="${esc(k)}"' in im and "function feeDetail(r,cols,measure,measureName)" in im)
check('eight columns, the rate first, lowest – highest under it', '<th class="n">RM per ${esc(U.u)}</th><th class="n">${Unit}</th><th class="n">NET used</th><th class="n">Fee lines</th><th>Months</th>' in im)
check('the table fits a 1100 px panel; origin above destination', '.bmm-unit-table{min-width:760px' in icss and '.bmm-rt-route{display:grid' in icss)

# ── 17. Quotation: supplier dashboard ────────────────────────────────────────────────────────────────────
qh, qw = read('web/quotation_workbench.html'), read('web/quotation_workbench.js')
check('the dashboard loads before the workbench and has its own styles', 'quote_dashboard.js?v=' in qh and qh.index('quote_dashboard.js') < qh.index('quotation_workbench.js') and 'quote_dashboard.css?v=' in qh
      and os.path.exists(os.path.join(ROOT, 'web/quote_dashboard.css')))
check('it is drawn with the totals, under step 03, and has a button on the worksheet', 'function qdRender()' in qw and "window.BMQuoteDash.render(host" in qw and "id='qdJump'" in qw.replace('b.id=', "id=") and "$('#comparisonWarning')" in qw)
qd = read('web/quote_dashboard.js')
check('bar chart: no bar for a missing quote, legend, keyboard, table', all(k in qd for k in ("none:true", 'qd-hbar', "ev.key==='ArrowDown'", 'qd-table', 'qd-legend', 'function bars(', 'textContent')))
check('labels are never written as HTML', 'innerHTML' not in qd)

# ── 18. shipped state ────────────────────────────────────────────────────────────────────────────────────
readme = read('../docs/CHANGELOG_zh.txt')
check('README explains round 7', ('1C7' in readme or 'V1C·7' in readme) and '第 7 版' in readme)
sp, view = read('web/quotation_packing_list.html'), read('web/packing_view.js')
tok = set(re.findall(r'packing_(?:page|fit|3d|board)\.(?:js|css)\?v=([0-9A-Za-z]+)', sp))
check('the packing files carry one cache token, the one the workspace loads them with', len(tok) == 1 and f"const V='{next(iter(tok))}'" in view, (tok, re.findall(r"const V='[^']+'", view)))

print(f'V1C7 TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
