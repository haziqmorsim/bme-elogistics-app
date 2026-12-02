"""V1A: why a packing list has this many packages and this much m³ — and what to do about it.

Inputs are packing lists already read by packing_list.py ({'label', 'packages': [...]}, each package with
key / desc / cat / n / kgEach / kg / L / W / H / cbmEach / cbm). Nothing here reads files or the database.

· choose_benchmark   the saved shipment to explain against (similar weight, smallest m³ per tonne)
· bridge             splits the m³ and package-count difference to that benchmark into exact parts:
                       scope (components only on one list), packed bigger / smaller (same number of packages),
                       split / combined (same component in more or fewer packages)
· standards          for every component seen on two or more lists: the smallest packing size already used
· actions            ranked, concrete repacking steps with the m³ (and RM) they save
"""
import statistics

AIR = 150.0   # kg per m³ — below this a package is mostly air
import re as _re
INSULATION = _re.compile(r'\b(ROCK\s*WOOL|STONE\s*WOOL|MINERAL\s*WOOL|GLASS\s*WOOL|WOOL|PROROX|CERAMIC\s*FIB(RE|ER)|BLANKET|INSULATION)\b', _re.I)


def is_insulation(desc):
    """Insulation is light by nature (its rated density is printed, e.g. 80 KG/M³): little air to remove."""
    return bool(INSULATION.search(desc or ''))


def _key(p):
    import packing_list
    k = packing_list.item_key(p.get('desc') or '')
    return k or ('#' + str(p.get('id') or '?'))


def groups(pk):
    out = {}
    for p in pk:
        g = out.setdefault(_key(p), {'key': _key(p), 'desc': p.get('desc') or '', 'cat': p.get('cat') or 'Other',
                                     'n': 0, 'kg': 0.0, 'cbm': 0.0, 'pk': []})
        g['n'] += int(p.get('n') or 1)
        g['kg'] += float(p.get('kg') or 0)
        g['cbm'] += float(p.get('cbm') or 0)
        g['pk'].append(p)
    return out


def _words(k):
    return {w for w in str(k).split() if len(w) >= 2}


def match(key, g, other):
    """The same component on another list (identical key, else same category, similar wording and weight)."""
    if key in other:
        return other[key]
    if key.startswith('#'):
        return None
    a = _words(key)
    best, score = None, 0.0
    for k2, x in other.items():
        if k2.startswith('#') or x['cat'] != g['cat'] or not x['kg'] or not 0.5 <= x['kg'] / max(g['kg'], 1) <= 2:
            continue
        b = _words(k2)
        if not a or not b:
            continue
        s = len(a & b) / len(a | b)
        if s > score:
            best, score = x, s
    return best if score >= 0.6 else None


def totals(pk):
    kg = sum(float(p.get('kg') or 0) for p in pk)
    cbm = sum(float(p.get('cbm') or 0) for p in pk)
    return {'packages': sum(int(p.get('n') or 1) for p in pk), 'kg': round(kg, 1), 'cbm': round(cbm, 3),
            'm3PerTonne': round(cbm / (kg / 1000), 3) if kg else None}


def dims(p):
    return f"{p['L']:g} × {p['W']:g} × {p['H']:g} m"


def model_of(x):
    import packing_list
    info = x.get('info') or {}
    return info.get('model') or (packing_list.model_key(info['capacity']) if info.get('capacity') else '')


def class_of(x):
    import packing_list
    return packing_list.model_class(model_of(x)) if model_of(x) else ''


def _row_id(p):
    return (str(p.get('id') or '').upper(), round(float(p.get('L') or 0), 2), round(float(p.get('W') or 0), 2), round(float(p.get('H') or 0), 2),
            round(float(p.get('kgEach') or 0)))


def same_shipment(current, other):
    """Is `other` an earlier copy of this very shipment (saved under another name)? True when nearly every package row
    of the smaller list is in the other one: same number, same size, same weight. Two boilers never share that."""
    a = {_row_id(p) for p in current.get('packages') or []}
    b = {_row_id(p) for p in other.get('packages') or []}
    if len(a) < 3 or len(b) < 3:
        return False
    return len(a & b) >= 0.9 * min(len(a), len(b))


def copies(current, history):
    return [h['label'] for h in history if h.get('packages') and h.get('label') != current.get('label') and same_shipment(current, h)]


def choose_benchmark(current, history, label=None):
    """The list to explain against: the one asked for; else the same boiler model (newest first is not known, so
    the one closest in weight); else the same steam class (e.g. 35 t/h); else similar weight with the least m³/t."""
    refs = [h for h in history if h.get('packages') and h.get('label') != current.get('label')]
    if not refs:
        return None
    if label:
        for h in refs:
            if h['label'] == label:
                return h
    t = totals(current['packages'])
    # a list is never explained against an earlier copy of itself (the same shipment saved under another name)
    refs = [h for h in refs if not same_shipment(current, h)]
    # a part-shipment (a few packages) is not compared with a whole boiler
    refs = [h for h in refs if t['kg'] and 0.5 <= (totals(h['packages'])['kg'] or 1) / t['kg'] <= 2.0]
    if not refs:
        return None
    w = lambda h: abs(totals(h['packages'])['kg'] - t['kg'])
    m, c = model_of(current), class_of(current)
    same = [h for h in refs if m and model_of(h) == m]
    if same:
        return min(same, key=w)
    cls = [h for h in refs if c and class_of(h) == c]
    if cls:
        tok = lambda x: set(model_of(x).split())
        jac = lambda h: len(tok(h) & tok(current)) / max(1, len(tok(h) | tok(current)))
        return max(cls, key=lambda h: (round(jac(h), 3), -w(h)))

    def ratio(h):
        x = totals(h['packages'])
        return x['m3PerTonne'] if x['m3PerTonne'] else 9e9
    near = [h for h in refs if t['kg'] and 0.6 <= totals(h['packages'])['kg'] / t['kg'] <= 1.6]
    return min(near or refs, key=ratio)


def vendors(pk):
    out = {}
    for p in pk:
        v = out.setdefault(p.get('pickup') or '—', {'n': 0, 'cbm': 0.0, 'kg': 0.0})
        v['n'] += int(p.get('n') or 1)
        v['cbm'] += float(p.get('cbm') or 0)
        v['kg'] += float(p.get('kg') or 0)
    return out


def vendor_bridge(current, ref):
    """Difference by pick-up point (who packed it). A supplier on only one list is scope, not packing."""
    a, b = vendors(current['packages']), vendors(ref['packages'])
    rows = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k, {'n': 0, 'cbm': 0.0, 'kg': 0.0}), b.get(k, {'n': 0, 'cbm': 0.0, 'kg': 0.0})
        rows.append({'vendor': k, 'now': {kk: round(v, 2) for kk, v in x.items()}, 'ref': {kk: round(v, 2) for kk, v in y.items()},
                     'dCbm': round(x['cbm'] - y['cbm'], 2), 'dN': x['n'] - y['n'], 'dKg': round(x['kg'] - y['kg'], 1),
                     'only': 'now' if not y['n'] else 'ref' if not x['n'] else '',
                     # V1C·7: what the figure is made of — every package of this supplier on both lists, so it can be checked
                     'parts': _vendor_parts(current['packages'], ref['packages'], k)})
    rows.sort(key=lambda r: -abs(r['dCbm']))
    return rows


def _vendor_parts(cur, ref, vendor):
    """The packages one pick-up point packed, component by component, on both lists (sums = the supplier's row)."""
    def side(pk):
        out = {}
        for p in pk:
            if (p.get('pickup') or '—') != vendor:
                continue
            g = out.setdefault(_key(p), {'item': (p.get('desc') or '')[:70], 'n': 0, 'cbm': 0.0, 'kg': 0.0, 'pk': []})
            g['n'] += int(p.get('n') or 1)
            g['cbm'] += float(p.get('cbm') or 0)
            g['kg'] += float(p.get('kg') or 0)
            g['pk'].append({'id': p.get('id'), 'n': int(p.get('n') or 1), 'dims': dims(p) if p.get('L') else '', 'cbm': round(float(p.get('cbm') or 0), 2)})
        return out
    a, b = side(cur), side(ref)
    rows = []
    for k in set(a) | set(b):
        x, y = a.get(k), b.get(k)
        pack = lambda g: None if g is None else {'n': g['n'], 'cbm': round(g['cbm'], 2), 'kg': round(g['kg'], 1), 'packages': g['pk'][:30], 'more': max(0, len(g['pk']) - 30)}
        rows.append({'item': (x or y)['item'], 'now': pack(x), 'ref': pack(y), 'dCbm': round((x['cbm'] if x else 0) - (y['cbm'] if y else 0), 2)})
    rows.sort(key=lambda r: (-abs(r['dCbm']), r['item']))
    return rows


def bridge(current, ref):
    """Exact split of (current − ref) in m³ and packages."""
    cg, rg = groups(current['packages']), groups(ref['packages'])
    used = set()
    rows = []
    added_keys = set()
    for k, g in cg.items():
        r = match(k, g, rg)
        if r is not None and r['key'] in used:
            r = None
        if r is None:
            added_keys.add(k)
            rows.append({'kind': 'added', 'item': g['desc'], 'cat': g['cat'], 'dCbm': g['cbm'], 'dN': g['n'],
                         'now': _side(g), 'ref': None})
            continue
        used.add(r['key'])
        d_cbm, d_n = g['cbm'] - r['cbm'], g['n'] - r['n']
        if d_n:
            kind = 'split' if d_n > 0 else 'combined'
        elif abs(d_cbm) < 0.005:
            kind = 'same'
        else:
            kind = 'bigger' if d_cbm > 0 else 'smaller'
        rows.append({'kind': kind, 'item': g['desc'], 'cat': g['cat'], 'dCbm': d_cbm, 'dN': d_n, 'now': _side(g), 'ref': _side(r)})
    for k, r in rg.items():
        if r['key'] not in used:
            rows.append({'kind': 'removed', 'item': r['desc'], 'cat': r['cat'], 'dCbm': -r['cbm'], 'dN': -r['n'], 'now': None, 'ref': _side(r)})
    parts = {}
    for row in rows:
        p = parts.setdefault(row['kind'], {'dCbm': 0.0, 'dN': 0, 'items': 0})
        p['dCbm'] += row['dCbm']
        p['dN'] += row['dN']
        p['items'] += 1
    for p in parts.values():
        p['dCbm'] = round(p['dCbm'], 2)
    # per supplier: how much of its volume is scope only one list has, and how much is components both lists have
    # (a supplier on one list only can still pack components the other list had from someone else)
    removed_keys = {r2['key'] for r2 in rg.values() if r2['key'] not in used}
    split = {}
    for side, gs, scope_keys in (('now', cg, added_keys), ('ref', rg, removed_keys)):
        for k, g in gs.items():
            for p in g['pk']:
                v = split.setdefault(p.get('pickup') or '—', {'now': {'scope': 0.0, 'common': 0.0}, 'ref': {'scope': 0.0, 'common': 0.0}})
                v[side]['scope' if k in scope_keys else 'common'] += float(p.get('cbm') or 0)
    tc, tr = totals(current['packages']), totals(ref['packages'])
    cats = {}
    for row in rows:
        c = cats.setdefault(row['cat'], {'dCbm': 0.0, 'dN': 0, 'now': 0.0, 'ref': 0.0})
        c['dCbm'] += row['dCbm']
        c['dN'] += row['dN']
        c['now'] += (row['now'] or {}).get('cbm', 0)
        c['ref'] += (row['ref'] or {}).get('cbm', 0)
    rows = [dict(r, dCbm=round(r['dCbm'], 2)) for r in rows if r['kind'] != 'same']
    rows.sort(key=lambda r: -abs(r['dCbm']))
    return {'ref': ref['label'], 'refTotals': tr, 'totals': tc,
            'dCbm': round(tc['cbm'] - tr['cbm'], 2), 'dN': tc['packages'] - tr['packages'], 'dKg': round(tc['kg'] - tr['kg'], 1),
            'parts': parts,
            'vendorSplit': {v: {s2: {k2: round(x, 2) for k2, x in d.items()} for s2, d in sides.items()} for v, sides in split.items()},
            'byCategory': sorted(({'cat': k, 'dCbm': round(v['dCbm'], 2), 'dN': v['dN'], 'now': round(v['now'], 2), 'ref': round(v['ref'], 2)}
                                  for k, v in cats.items() if abs(v['dCbm']) >= 0.05 or v['dN']), key=lambda c: -abs(c['dCbm'])),
            'rows': rows[:120]}


def _side(g):
    return {'n': g['n'], 'kg': round(g['kg'], 1), 'cbm': round(g['cbm'], 3), 'ids': [p.get('id') for p in g['pk']][:8],
            'dims': [dims(p) + (f" ×{p['n']}" if (p.get('n') or 1) > 1 else '') for p in g['pk']][:4]}


def standards(lists):
    """Smallest and typical packing per component across all lists (two or more observations)."""
    obs = {}
    for x in lists:
        for k, g in groups(x['packages']).items():
            if k.startswith('#'):
                continue
            for p in g['pk']:
                obs.setdefault(k, []).append({'list': x['label'], 'id': p.get('id'), 'desc': p.get('desc'), 'cat': p.get('cat'), 'n': p.get('n') or 1,
                                              'kgEach': float(p.get('kgEach') or 0), 'cbmEach': float(p.get('cbmEach') or 0), 'dims': dims(p),
                                              'pickup': p.get('pickup') or ''})
    out = []
    for k, o in obs.items():
        lists_seen = {x['list'] for x in o}
        if len(lists_seen) < 2:
            continue
        per_list = {}
        for x in o:
            pl = per_list.setdefault(x['list'], {'cbm': 0.0, 'kg': 0.0, 'n': 0})
            pl['cbm'] += x['cbmEach'] * x['n']
            pl['kg'] += x['kgEach'] * x['n']
            pl['n'] += x['n']
        best = min(o, key=lambda x: x['cbmEach'] / max(x['kgEach'], 1))
        med_cbm = statistics.median(v['cbm'] for v in per_list.values())
        best_list = min(per_list.items(), key=lambda kv: kv[1]['cbm'] / max(kv[1]['kg'], 1))
        who = {}
        for x in o:
            if x['pickup']:
                who[x['pickup']] = who.get(x['pickup'], 0) + x['cbmEach'] * x['n']
        out.append({'key': k, 'item': o[0]['desc'], 'cat': o[0]['cat'], 'lists': len(lists_seen),
                    'vendor': max(who, key=who.get) if who else '',
                    'best': {'list': best['list'], 'id': best['id'], 'dims': best['dims'], 'kg': best['kgEach'], 'cbm': round(best['cbmEach'], 3)},
                    'bestList': {'list': best_list[0], 'n': best_list[1]['n'], 'cbm': round(best_list[1]['cbm'], 2), 'kg': round(best_list[1]['kg'], 1)},
                    'medianCbm': round(med_cbm, 2),
                    'range': [round(min(v['cbm'] for v in per_list.values()), 2), round(max(v['cbm'] for v in per_list.values()), 2)],
                    'packages': sorted({v['n'] for v in per_list.values()})})
    out.sort(key=lambda s: -(s['range'][1] - s['range'][0]))
    return out


_DENSITY = _re.compile(r'(\d{2,3})\s*KGS?\s*/\s*M\s*[³3]', _re.I)


def stated_density(p):
    """kg per m³ printed in the description of solid wool slabs ("STONEWOOL X 100KG/M³") — None for anything else
    (pipe sections are hollow: their density says nothing about the crate)."""
    text = ' '.join([str(p.get('desc') or '')] + [str(it.get('desc') or '') for it in (p.get('items') or [])[:4]]).upper()
    if not _re.search(r'WOOL|SLAB|BLANKET', text) or _re.search(r'PIPE\s+SECTION|\bPS\s*\d|PROROX\s+PS', text):
        return None
    m = _DENSITY.search(text)
    if not m:
        return None
    v = float(m.group(1))
    return v if 30 <= v <= 250 else None


def actions(current, history, plan=None, issues=None):
    """Concrete, ranked steps. A saving is shown only where an earlier shipment already did it with the same contents
    (proven); big light packages are listed without a figure."""
    out = []
    by_id = {p.get('id'): p for p in current.get('packages') or []}
    def vendor_of(item):
        vs = {}
        for p in current.get('packages') or []:
            if p.get('desc') == item and p.get('pickup'):
                vs[p['pickup']] = vs.get(p['pickup'], 0) + (p.get('cbm') or 0)
        return max(vs, key=vs.get) if vs else ''
    for a in (plan or {}).get('actions', []):
        if a['kind'] == 'resize' and a.get('steps'):
            for s in a['steps']:
                out.append({'type': 'resize', 'proven': True, 'save': s['save'], 'dN': 0, 'item': a['item'], 'cat': a['cat'],
                            'what': f"Repack {s['id']} in {s['to']} m (now {s['from']})",
                            'why': f"{s['list']} {s['pkg']} held the same contents in {s['to']} m" + (f" ({s['refKg']:,.0f} kg there, {s['kg']:,.0f} kg here)" if s.get('kg') and s.get('refKg') else ''),
                            'pkg': s['id'], 'from': s['from'], 'to': s['to'], 'refList': s['list'], 'refPkg': s['pkg'],
                            'pkgCbm': round(float((by_id.get(s['id']) or {}).get('cbm') or 0), 2),
                            'vendor': (by_id.get(s['id']) or {}).get('pickup') or vendor_of(a['item'])})
        else:
            ref = a['ref']
            now = a['now']
            if a['kind'] == 'regroup':
                what = f"Pack as {ref['n']} package{'s' if ref['n'] != 1 else ''} like {ref['label']} (now {now['n']})"
            else:
                what = f"Pack like {ref['label']}: {ref['cbm']:g} m³ for {ref['kg'] / 1000:.1f} t (now {now['cbm']:g} m³ for {now['kg'] / 1000:.1f} t)"
            out.append({'type': a['kind'], 'proven': True, 'save': a['saving'], 'dN': ref['n'] - now['n'] if a['kind'] == 'regroup' else 0,
                        'item': a['item'], 'cat': a['cat'], 'what': what, 'why': f"{ref['label']}: {', '.join(ref['dims'][:2])}",
                        'to': ', '.join(d.replace(' m', '') for d in ref['dims'][:2]), 'from': ', '.join(d.replace(' m', '') for d in (now.get('dims') or [])[:2]),
                        'refList': ref['label'], 'refN': ref['n'], 'nowN': now['n'], 'vendor': vendor_of(a['item'])})
    # Big, light packages that nothing earlier compares with. V1C·6: they are LISTED, with what is known about them —
    # never an invented saving and never general advice ("dismantle", "nest", "pack denser"). A fan does not get
    # smaller because an earlier, heavier fan was denser; wool cannot be packed denser than the wool itself.
    import packing_list
    proven_items = {a['item'] for a in out}
    for p in current['packages']:
        if not p.get('cbm') or p.get('desc') in proven_items:
            continue
        d = p['kg'] / p['cbm']
        if d >= AIR or p['cbm'] < 3:
            continue
        note, why = '', 'nothing earlier proves a smaller size for this part'
        dens = stated_density(p)
        if dens:
            solid = p['kg'] / dens
            share = solid / p['cbm']
            if share >= 0.85:
                note = f" — full: {solid:,.1f} m³ of wool at {dens:g} kg/m³ in {p['cbm']:,.1f} m³"
                why = 'the volume follows the quantity ordered — it cannot be packed denser than the wool itself'
            else:
                note = f" — {solid:,.1f} m³ of wool at {dens:g} kg/m³ in {p['cbm']:,.1f} m³ ({share * 100:.0f}% full)"
                why = 'the rest is crate and air: ask for fuller crates'
        out.append({'type': 'review', 'proven': False, 'save': 0, 'dN': 0, 'item': p.get('desc'), 'cat': p.get('cat'), 'cbm': round(p['cbm'], 1),
                    'what': f"{p.get('id')}: {p['cbm']:.1f} m³ for {p['kg']:,.0f} kg ({d:.0f} kg/m³)" + note, 'why': why, 'pkg': p.get('id'),
                    'from': f"{p['L']:g} × {p['W']:g} × {p['H']:g}" if p.get('L') and p.get('W') and p.get('H') else '', 'vendor': p.get('pickup') or ''})
    for i in issues or []:
        out.append({'type': 'sheet', 'proven': True, 'save': 0, 'dN': 0, 'item': i.get('pkg') or 'Sheet', 'cat': '',
                    'what': 'Correct the sheet: ' + i['text'], 'why': f"row {i.get('row')}"})
    out.sort(key=lambda a: ({'sheet': 2, 'review': 1}.get(a['type'], 0), -a['save'], -a.get('cbm', 0)))
    for i, a in enumerate(out):
        a['id'] = i
        a['key'] = packing_list.item_key(a.get('item') or '') if a['type'] != 'sheet' else ''
        a['save'] = round(a['save'], 2)
    return out


# Container sizes (inside length / width, and the door opening for width / height), metres.
CONTAINERS = (('20GP', 5.89, 2.33, 2.28), ('40GP', 12.0, 2.33, 2.28), ('40HC', 12.0, 2.33, 2.56))


def container_fit(p):
    """The smallest standard container a package goes into (it may be turned on the floor, never tipped)."""
    L, W, H = float(p.get('L') or 0), float(p.get('W') or 0), float(p.get('H') or 0)
    long_, short = max(L, W), min(L, W)
    for name, cl, cw, ch in CONTAINERS:
        if long_ <= cl and short <= cw and H <= ch:
            return name
    if long_ <= 12.0 and short <= 2.35:
        return 'OPEN TOP'          # only too tall
    if long_ <= 12.0:
        return 'FLAT RACK'         # too wide (and maybe tall) but fits the length
    return 'BREAKBULK'             # longer than a 40ft container


def fit_summary(pk):
    out = {}
    for p in pk:
        k = container_fit(p)
        o = out.setdefault(k, {'kind': k, 'packages': 0, 'cbm': 0.0, 'kg': 0.0, 'ids': []})
        o['packages'] += int(p.get('n') or 1)
        o['cbm'] += float(p.get('cbm') or 0)
        o['kg'] += float(p.get('kg') or 0)
        if len(o['ids']) < 12:
            o['ids'].append(p.get('id'))
    order = ['20GP', '40GP', '40HC', 'OPEN TOP', 'FLAT RACK', 'BREAKBULK']
    return [dict(out[k], cbm=round(out[k]['cbm'], 1), kg=round(out[k]['kg'], 1)) for k in order if k in out]


def components(pk):
    """Every component on the list (for planning what goes on this shipment)."""
    rows = []
    for k, g in groups(pk).items():
        rows.append({'key': k, 'item': g['desc'], 'cat': g['cat'], 'n': g['n'], 'kg': round(g['kg'], 1), 'cbm': round(g['cbm'], 3),
                     'ids': [p.get('id') for p in g['pk']][:10]})
    rows.sort(key=lambda r: -r['cbm'])
    return rows


def findings(current, history, result):
    """Plain-language findings, biggest first — the things worth a second look on this list.
    Every number comes from the lists themselves; nothing is estimated beyond what the lists show."""
    out = []
    t = result['totals']
    B = result.get('bridge')
    acts = result.get('actions') or []
    lists = [h for h in history if h.get('packages') and h.get('label') != current.get('label')]
    if B:
        P = B['parts']
        scope = (P.get('added') or {}).get('dCbm', 0) + (P.get('removed') or {}).get('dCbm', 0)
        pack = sum((P.get(k) or {}).get('dCbm', 0) for k in ('bigger', 'smaller', 'split', 'combined'))
        wait = ''
        D = result.get('diff')
        if D:                                               # the same split as the AI difference check
            scope, pack = D['scope'], D['packing']
            if abs(D.get('pending') or 0) >= 0.05:
                ids = ', '.join(str(m['id']) for m in (D.get('missing') or [])[:3])
                wait = f"; {ids} not measured yet {D['pending']:+,.0f} m³"
        lead = 'what is shipped' if abs(scope) >= abs(pack) else 'how it is packed'
        out.append({'level': 'high' if abs(B['dCbm']) >= 50 else 'info', 'kind': 'summary',
                    'title': f"{B['dCbm']:+,.0f} m³ and {B['dN']:+d} packages against {B['ref']} — mostly {lead}",
                    'detail': f"What is shipped (parts added / not shipped, more or less of the same goods) {scope:+,.0f} m³; packing of the same goods in the same amount {pack:+,.0f} m³{wait}. Weight {B['dKg'] / 1000:+,.1f} t."})
        added = [r for r in B['rows'] if r['kind'] == 'added']
        if added:
            big = added[0]
            dens = big['now']['kg'] / big['now']['cbm'] if big['now']['cbm'] else 0
            out.append({'level': 'high' if big['dCbm'] >= 30 else 'medium', 'kind': 'scope',
                        'title': f"{big['item']}: {big['dCbm']:,.0f} m³ in {big['dN']} package{'s' if big['dN'] != 1 else ''} that {B['ref']} did not have",
                        'detail': f"{dens:,.0f} kg per m³." + (' Insulation: the volume follows the quantity ordered.' if is_insulation(big['item']) else ' New on this shipment: there is no earlier packing size to compare with.'),
                        'items': [big['item']]})
        if D:
            # the same goods in a different amount, and the same goods packed looser — two different things
            parts = [(r['sec'], p) for r in D.get('rows') or [] for p in r.get('parts') or [] if p['kind'] not in ('new', 'gone', 'missing')]
            more = max((x for x in parts if (x[1].get('amount') or 0) >= 5), key=lambda x: x[1]['amount'], default=None)
            if more:
                p = more[1]
                out.append({'level': 'medium', 'kind': 'amount', 'title': f"{p['label']}: more of it is shipped — {p['amount']:+,.1f} m³",
                            'detail': p['why'][0].upper() + p['why'][1:] + '.', 'items': [p['label']]})
            loose = max((x for x in parts if (x[1].get('pack') or 0) >= 3), key=lambda x: x[1]['pack'], default=None)
            if loose:
                p = loose[1]
                out.append({'level': 'medium', 'kind': 'packing', 'title': f"{p['label']} takes more room than on {B['ref']}: {p['pack']:+,.1f} m³ for the same amount",
                            'detail': p['why'][0].upper() + p['why'][1:] + '.', 'items': [p['label']]})
        else:
            for kind, word in (('split', 'is now in more packages'), ('bigger', 'is packed bigger')):
                rows = sorted((r for r in B['rows'] if r['kind'] == kind and r['dCbm'] > 0), key=lambda r: -r['dCbm'])[:1]
                for r in rows:
                    if r['dCbm'] < 3:
                        continue
                    out.append({'level': 'medium', 'kind': 'packing',
                                'title': f"{r['item']} {word}: {r['dCbm']:+,.1f} m³" + (f", {r['dN']:+d} packages" if r['dN'] else ''),
                                'detail': f"Now {r['now']['n']} pkg / {r['now']['cbm']:,.1f} m³ for {r['now']['kg'] / 1000:,.1f} t; {B['ref']}: {r['ref']['n']} pkg / {r['ref']['cbm']:,.1f} m³ for {r['ref']['kg'] / 1000:,.1f} t.",
                                'items': [r['item']]})
    proven = [a for a in acts if a.get('proven') and a.get('save', 0) > 0]
    if proven:
        cut = sum(a['save'] for a in proven)
        top = max(proven, key=lambda a: a['save'])
        out.append({'level': 'high' if cut >= 30 else 'medium', 'kind': 'save',
                    'title': f"{cut:,.0f} m³ can come off by packing like earlier shipments ({len(proven)} step{'s' if len(proven) != 1 else ''})",
                    'detail': f"Biggest: {top['what']} (−{top['save']:,.1f} m³). See Solutions."})
    air = [a for a in acts if a.get('type') == 'review']
    if air:
        m3 = sum(a.get('cbm') or 0 for a in air)
        out.append({'level': 'medium' if m3 >= 30 else 'info', 'kind': 'air',
                    'title': f"{len(air)} big light package{'s' if len(air) != 1 else ''}: {m3:,.0f} m³ under {AIR:.0f} kg per m³",
                    'detail': 'No earlier shipment packed these parts smaller, so no saving is claimed for them. They are listed under Solutions.'})
    fit = result.get('fit') or []
    odd = [f for f in fit if f['kind'] in ('OPEN TOP', 'FLAT RACK', 'BREAKBULK')]
    if odd:
        n = sum(f['packages'] for f in odd)
        m3 = sum(f['cbm'] for f in odd)
        out.append({'level': 'info', 'kind': 'fit',
                    'title': f"{n} package{'s do' if n != 1 else ' does'} not fit a closed container ({m3:,.0f} m³)",
                    'detail': '; '.join(f"{f['kind'].title()}: {f['packages']} ({', '.join(str(i) for i in f['ids'][:5])}{'…' if len(f['ids']) > 5 else ''})" for f in odd) + '. Plan flat rack / open top / breakbulk space for these.'})
    iss = [a for a in acts if a.get('type') == 'sheet']
    if iss:
        out.append({'level': 'high', 'kind': 'sheet', 'title': f"{len(iss)} error{'s' if len(iss) != 1 else ''} on the packing list sheet",
                    'detail': iss[0]['what'].replace('Correct the sheet: ', '') + ('' if len(iss) == 1 else f' (and {len(iss) - 1} more)')})
    rank = {'high': 0, 'medium': 1, 'info': 2}
    out.sort(key=lambda f: (rank[f['level']], 0 if f['kind'] == 'summary' else 1))
    return out[:8]


def insight(current, history, plan=None, issues=None, ref_label=None):
    ref = choose_benchmark(current, history, ref_label)
    result = {'totals': totals(current['packages']), 'refs': [h['label'] for h in history if h.get('label') != current.get('label') and h.get('packages')]}
    if ref:
        result['bridge'] = bridge(current, ref)
        result['bridge']['vendors'] = vendor_bridge(current, ref)
        result['bridge']['model'] = model_of(ref)
        result['bridge']['sameModel'] = bool(model_of(current) and model_of(ref) == model_of(current))
        result['bridge']['sameClass'] = bool(class_of(current) and class_of(ref) == class_of(current))
    result['model'] = model_of(current)
    # earlier copies of this same shipment in the library, and saved lists that carry no item lines (early versions)
    result['copies'] = copies(current, history)
    result['bare'] = not any(p.get('items') for p in current['packages'])
    result['bareRefs'] = [h['label'] for h in history if h.get('label') != current.get('label') and h.get('packages') and not any(p.get('items') for p in h['packages'])]
    result['refModels'] = {h['label']: model_of(h) for h in history if h.get('label') != current.get('label') and h.get('packages')}
    result['actions'] = actions(current, [h for h in history if h.get('label') != current.get('label')], plan, issues)
    result['standards'] = standards([current] + [h for h in history if h.get('label') != current.get('label') and h.get('packages')])[:80]
    result['fit'] = fit_summary(current['packages'])
    result['components'] = components(current['packages'])[:200]
    if ref:
        # V1C·5: the difference read category by category, in the order of the sheet. It is the ONE split every card
        # uses (AI difference check, AI review, For management): scope + packing + not measured yet = the difference.
        import packing_diff
        result['diff'] = packing_diff.explain(current, ref)
    result['findings'] = findings(current, history, result)
    if ref:
        result['summary'] = _align(management_summary(current, ref, result), result['diff'])
    return result


def _align(S, D):
    """The management summary takes its split from the difference check, so both say the same numbers:
    new parts − parts not shipped + more / less of the same goods (amount) + packing + no size yet = the difference."""
    new, gone, miss, amt = [], [], [], []
    for r in D.get('rows') or []:
        for p in r.get('parts') or []:
            if p['kind'] == 'new':
                new.append(p)
            elif p['kind'] == 'gone':
                gone.append(p)
            elif p['kind'] == 'missing':
                miss.append(p)
            elif abs(p.get('amount') or 0) >= 0.05:
                amt.append(p)
    top = lambda ps: [{'item': p['label'], 'cbm': round(abs(p['dCbm']), 1), 'n': abs(round(p.get('dN') or 0))} for p in sorted(ps, key=lambda p: -abs(p['dCbm']))[:4]]
    added = round(sum(p['dCbm'] for p in new), 1)
    removed = round(-sum(p['dCbm'] for p in gone), 1)
    pending = round(-sum(p['dCbm'] for p in miss), 1)
    amount = round(sum(p['amount'] for r in D.get('rows') or [] for p in r.get('parts') or [] if p['kind'] not in ('new', 'gone', 'missing')), 1)
    now_c = round(S['now']['cbm'] - added - amount, 1)
    ref_c = round(S['refTotals']['cbm'] - removed - pending, 1)
    S['likeForLike'] = {'now': now_c, 'ref': ref_c, 'diff': round(now_c - ref_c, 1), 'pct': round((now_c - ref_c) / ref_c * 100, 1) if ref_c else 0}
    S['added'] = {'cbm': added, 'n': round(sum(p.get('dN') or 0 for p in new)), 'items': len(new), 'top': top(new)}
    S['removed'] = {'cbm': removed, 'n': round(-sum(p.get('dN') or 0 for p in gone)), 'items': len(gone), 'top': top(gone)}
    S['amount'] = {'cbm': amount, 'items': len(amt),
                   'top': [{'item': p['label'], 'cbm': round(p['amount'], 1), 'how': p['why'].split(':')[0] if p['kind'] in ('moreOf', 'lessOf') else ''}
                           for p in sorted(amt, key=lambda p: -abs(p['amount']))[:4]]}
    S['pending'] = {'cbm': pending, 'ids': [m['id'] for m in D.get('missing') or []], 'expected': D.get('expected')}
    return S


def management_summary(current, ref, result):
    """V1C — the answer for management: how much of the difference is the SAME items packed differently (like for
    like), how much is different scope (items only on one list, by supplier), and what proven repacks can still take
    off. Every number is a sum of package rows; nothing is estimated."""
    B = result['bridge']
    P = B.get('parts') or {}
    t, r = B['totals'], B['refTotals']
    added, removed = P.get('added') or {}, P.get('removed') or {}
    now_common = round(t['cbm'] - (added.get('dCbm') or 0), 1)
    ref_common = round(r['cbm'] + (removed.get('dCbm') or 0), 1)
    rows = B.get('rows') or []
    top = lambda kind, n=4: [{'item': x['item'], 'cbm': round(abs(x['dCbm']), 1), 'n': abs(x.get('dN') or 0)} for x in rows if x['kind'] == kind][:n]
    V = B.get('vendors') or []
    VS = B.get('vendorSplit') or {}
    only_now = [{'vendor': v['vendor'], 'cbm': round(v['now']['cbm'], 1), 'n': v['now']['n'],
                 'scope': round(((VS.get(v['vendor']) or {}).get('now') or {}).get('scope', 0), 1),
                 'common': round(((VS.get(v['vendor']) or {}).get('now') or {}).get('common', 0), 1)} for v in V if v['only'] == 'now' and v['vendor'] != '—']
    only_ref = [{'vendor': v['vendor'], 'cbm': round(v['ref']['cbm'], 1), 'n': v['ref']['n'],
                 'scope': round(((VS.get(v['vendor']) or {}).get('ref') or {}).get('scope', 0), 1),
                 'common': round(((VS.get(v['vendor']) or {}).get('ref') or {}).get('common', 0), 1)} for v in V if v['only'] == 'ref' and v['vendor'] != '—']
    proven = [a for a in result.get('actions') or [] if a.get('proven') and a.get('save', 0) > 0]
    cut = round(sum(a['save'] for a in proven), 1)
    by_vendor = {}
    for a in proven:
        v = a.get('vendor') or '—'
        x = by_vendor.setdefault(v, {'vendor': v, 'save': 0.0, 'steps': 0})
        x['save'] += a['save']
        x['steps'] += 1
    return {'ref': B['ref'], 'sameModel': B.get('sameModel'), 'now': t, 'refTotals': r,
            'likeForLike': {'now': now_common, 'ref': ref_common, 'diff': round(now_common - ref_common, 1),
                            'pct': round((now_common - ref_common) / ref_common * 100, 1) if ref_common else 0},
            'added': {'cbm': round(added.get('dCbm') or 0, 1), 'n': added.get('dN') or 0, 'items': added.get('items') or 0, 'top': top('added')},
            'removed': {'cbm': round(-(removed.get('dCbm') or 0), 1), 'n': -(removed.get('dN') or 0), 'items': removed.get('items') or 0, 'top': top('removed')},
            'onlyNow': only_now, 'onlyRef': only_ref,
            'repack': {'cbm': cut, 'steps': len(proven), 'after': round(t['cbm'] - cut, 1),
                       'byVendor': sorted(({**x, 'save': round(x['save'], 1)} for x in by_vendor.values()), key=lambda x: -x['save'])}}


# ── V1C: several packing lists side by side ─────────────────────────────────────────────────────────────────────
def _dims_of(p):
    return {'id': p.get('id'), 'L': p.get('L'), 'W': p.get('W'), 'H': p.get('H'), 'n': int(p.get('n') or 1),
            'cbm': round(float(p.get('cbm') or 0), 3), 'cbmEach': round(float(p.get('cbmEach') or 0), 3),
            'kg': round(float(p.get('kg') or 0), 1), 'kgEach': round(float(p.get('kgEach') or 0), 1),
            'pickup': p.get('pickup') or '', 'items': [i.get('desc') for i in (p.get('items') or [])][:8]}


def deep_compare(lists):
    """lists: [{'label', 'packages', 'info'}] (2–8). Who packed what, the same item at different sizes, and why the
    totals differ — for lists of the same boiler model first."""
    lists = [x for x in lists if x.get('packages')][:8]
    labels = [x['label'] for x in lists]
    out = {'labels': labels, 'overview': [], 'vendors': [], 'dims': [], 'findings': []}
    if len(lists) < 2:
        return out
    import packing_list
    for x in lists:
        t = totals(x['packages'])
        sm = packing_list.summary(x['packages'])
        info = x.get('info') or {}
        out['overview'].append({'label': x['label'], 'model': model_of(x), 'capacity': info.get('capacity', ''), 'endUser': info.get('endUser', ''),
                                'date': info.get('date', ''), 'packages': t['packages'], 'cbm': round(t['cbm'], 1), 'kg': t['kg'],
                                'm3PerTonne': t['m3PerTonne'], 'deliveries': sm['deliveries'], 'packedFrom': sm['packedFrom'],
                                'packedTo': sm['packedTo'], 'small': sm['small'], 'vendors': [v['vendor'] for v in sm['vendors']]})
    # who packed what
    V = {x['label']: vendors(x['packages']) for x in lists}
    names = sorted({k for v in V.values() for k in v}, key=lambda k: -max(V[l].get(k, {'cbm': 0})['cbm'] for l in labels))
    for k in names:
        row = {'vendor': k, 'lists': {l: ({kk: round(vv, 2) for kk, vv in V[l][k].items()} if k in V[l] else None) for l in labels}}
        row['onlyIn'] = [l for l in labels if V[l].get(k)] if sum(1 for l in labels if V[l].get(k)) < len(labels) else []
        out['vendors'].append(row)
    # the same item at different sizes
    G = {x['label']: groups(x['packages']) for x in lists}
    keys = []
    for l in labels:
        for k in G[l]:
            if not k.startswith('#') and k not in keys:
                keys.append(k)
    for k in keys:
        per = {}
        for l in labels:
            g = G[l].get(k)
            if g is None:
                probe = next((G[o][k] for o in labels if k in G[o]), None)
                g = match(k, probe, G[l]) if probe else None
            if g is None:
                continue
            pk = sorted(g['pk'], key=lambda p: float(p.get('cbmEach') or 0))
            typical = pk[len(pk) // 2]
            per[l] = {'n': g['n'], 'cbm': round(g['cbm'], 2), 'kg': round(g['kg'], 1), 'typical': _dims_of(typical),
                      'packages': [_dims_of(p) for p in g['pk'][:6]], 'item': g['desc']}
        if len(per) < 2:
            continue
        each = [v['cbm'] / max(1, v['n']) for v in per.values()]
        kg_each = [v['kg'] / max(1, v['n']) for v in per.values()]
        sizes = {(v['typical']['L'], v['typical']['W'], v['typical']['H']) for v in per.values()}
        similar_w = min(kg_each) > 0 and max(kg_each) / min(kg_each) <= 1.2
        canon = {name for _, name in packing_list.CANON}
        out['dims'].append({'key': k, 'item': k.title() if k in canon else next(iter(per.values()))['item'], 'cat': next((G[l][k]['cat'] for l in labels if k in G[l]), ''),
                            'lists': per, 'sameSize': len(sizes) == 1, 'similarWeight': similar_w,
                            'spreadEach': round(max(each) - min(each), 2), 'spread': round(max(v['cbm'] for v in per.values()) - min(v['cbm'] for v in per.values()), 2),
                            'best': min(per, key=lambda l: per[l]['cbm'] / max(per[l]['kg'], 1))})
    out['dims'].sort(key=lambda d: (not d['similarWeight'], -d['spreadEach']))
    out['dims'] = out['dims'][:120]
    # V1C·5: the same lists category by category, in the order of the packing list sheet
    import packing_sections
    S = {}
    for x in lists:
        pk = x['packages']
        if any(not p.get('sec') for p in pk):
            packing_sections.tag(pk)
        for p in pk:
            e = S.setdefault(p.get('sec') or 'OTHER', {}).setdefault(x['label'], {'cbm': 0.0, 'n': 0, 'kg': 0.0})
            e['cbm'] += float(p.get('cbm') or 0)
            e['n'] += int(p.get('n') or 1)
            e['kg'] += float(p.get('kg') or 0)
    out['sections'] = []
    for sec in sorted(S, key=packing_sections.order_key):
        row = {l: ({'cbm': round(v['cbm'], 2), 'n': v['n'], 'kg': round(v['kg'], 1)} if v else None) for l in labels for v in [S[sec].get(l)]}
        vals = [v['cbm'] if v else 0.0 for v in row.values()]
        out['sections'].append({'sec': sec, 'lists': row, 'spread': round(max(vals) - min(vals), 2), 'onAll': all(row.values())})
    out['findings'] = compare_findings(lists, out)
    return out


def compare_findings(lists, C):
    F = []
    ov = {o['label']: o for o in C['overview']}
    labels = C['labels']
    models = {}
    for o in C['overview']:
        models.setdefault(o['model'] or '—', []).append(o['label'])
    if len(models) > 1:
        F.append({'level': 'info', 'kind': 'models', 'title': 'Different boiler models in this comparison',
                  'detail': '; '.join(f"{m}: {', '.join(ls)}" for m, ls in models.items()) +
                            '. Lists of the same model are the fair comparison; other models differ in design, so part of the difference is the boiler itself.'})
    # same-model pairs first, else the first two lists
    pairs = []
    for m, ls in models.items():
        for i in range(len(ls) - 1):
            pairs.append((ls[i], ls[i + 1]))
    if not pairs:
        import packing_list as _pl
        cls = {}
        for o in C['overview']:
            cls.setdefault(_pl.model_class(o['model']) or '—', []).append(o['label'])
        for c, ls in cls.items():
            for i in range(len(ls) - 1):
                pairs.append((ls[i], ls[i + 1]))
    if not pairs:
        pairs = [(labels[0], labels[1])]
    by = {x['label']: x for x in lists}

    def comp(lab, vendor):
        cats = {}
        for p in by[lab]['packages']:
            if (p.get('pickup') or '—') == vendor:
                cats[p.get('cat') or 'Other'] = cats.get(p.get('cat') or 'Other', 0) + float(p.get('cbm') or 0)
        return sorted(cats.items(), key=lambda kv: -kv[1])
    for a, b in pairs[:3]:
        A, Bt = ov[a], ov[b]
        if min(A['kg'], Bt['kg']) < 0.5 * max(A['kg'], Bt['kg']):
            continue  # a part-shipment is not compared with a whole boiler
        big, small = (a, b) if A['cbm'] >= Bt['cbm'] else (b, a)
        vb = vendor_bridge(by[big], by[small])
        d_cbm = round(ov[big]['cbm'] - ov[small]['cbm'], 1)
        d_n = ov[big]['packages'] - ov[small]['packages']
        scope = [v for v in vb if v['only'] and abs(v['dCbm']) >= 5]
        parts, used = [], set()
        # a supplier replaced by another for the same kind of goods (e.g. fans VIBRAN -> WINDPOWER)
        for x in scope:
            if x['vendor'] in used or x['only'] != 'ref':
                continue
            cx = comp(small, x['vendor'])
            for y in scope:
                if y['vendor'] in used or y['only'] != 'now':
                    continue
                cy = comp(big, y['vendor'])
                if cx and cy and cx[0][0] == cy[0][0]:
                    used |= {x['vendor'], y['vendor']}
                    parts.append(f"{cx[0][0].lower()}: {x['vendor']} → {y['vendor']} ({y['now']['cbm'] - x['ref']['cbm']:+,.0f} m³, {y['now']['n'] - x['ref']['n']:+d} pkg)")
                    break
        # ... or work moved to a supplier that is on both lists (e.g. refractory ONTIME -> REFRACON)
        for x in scope:
            if x['vendor'] in used or x['only'] != 'ref':
                continue
            cx = comp(small, x['vendor'])
            for y in [v for v in vb if not v['only'] and v['dCbm'] > 0 and v['vendor'] not in used]:
                cy = comp(big, y['vendor'])
                if cx and cy and cx[0][0] == cy[0][0]:
                    used |= {x['vendor'], y['vendor']}
                    parts.append(f"{cx[0][0].lower()}: {x['vendor']} → {y['vendor']} (together {x['dCbm'] + y['dCbm']:+,.0f} m³, {x['dN'] + y['dN']:+d} pkg)")
                    break
        for v in scope:
            if v['vendor'] in used:
                continue
            lab = big if v['only'] == 'now' else small
            what = ', '.join(f"{c.lower()} {m:,.0f} m³" for c, m in comp(lab, v['vendor'])[:3])
            parts.append(f"{v['vendor']} only on {lab} ({v['dCbm']:+,.0f} m³, {v['dN']:+d} pkg: {what})")
        for v in [v for v in vb if not v['only'] and abs(v['dCbm']) >= 5 and v['vendor'] not in used][:3]:
            parts.append(f"{v['vendor']} {v['dCbm']:+,.0f} m³ ({v['dN']:+d} pkg)")
        same = ov[big]['model'] and ov[big]['model'] == ov[small]['model']
        F.append({'level': 'high', 'kind': 'pair', 'pair': [big, small],
                  'title': f"{big} is {d_cbm:+,.0f} m³ and {d_n:+d} packages against {small}" + (' — same model' if same else ''),
                  'detail': 'By who packed it: ' + ('; '.join(parts) if parts else 'the same suppliers, about the same volume') +
                            '. A supplier on only one list means different scope (a different supply), not looser packing.'})
    sz = [d for d in C['dims'] if d['similarWeight'] and not d['sameSize'] and d['spreadEach'] >= 2][:4]
    for d in sz:
        best = d['lists'][d['best']]['typical']
        lo = min(v['cbm'] / max(1, v['n']) for v in d['lists'].values())
        hi = max(v['cbm'] / max(1, v['n']) for v in d['lists'].values())
        F.append({'level': 'medium', 'kind': 'size',
                  'title': f"{d['item']}: {lo:,.1f}–{hi:,.1f} m³ per package for about the same weight",
                  'detail': f"Smallest crate {best['L']:g} × {best['W']:g} × {best['H']:g} m on {d['best']}. " +
                            '; '.join(f"{l}: {v['typical']['L']:g} × {v['typical']['W']:g} × {v['typical']['H']:g} m" for l, v in d['lists'].items()) +
                            '. Use the smallest crate as the standard for this item.'})
    smalls = [(o['label'], o['small']) for o in C['overview'] if o['small'] >= 6]
    if smalls:
        F.append({'level': 'info', 'kind': 'small', 'title': 'Many small separate packages',
                  'detail': '; '.join(f"{l}: {n} packages under 1 m³ each" for l, n in smalls) + ' — put small parts together in one crate or a container to cut the package count.'})
    return F


def supplier_scope(lists):
    """What each supplier (pick-up point) usually sends: packages and m³ per shipment, and what it is.
    Planning help: the volume of a shipment is mostly the sum of the suppliers in its scope."""
    rows = {}
    for x in lists:
        for p in x.get('packages') or []:
            v = p.get('pickup') or '—'
            r = rows.setdefault(v, {'vendor': v, 'lists': {}, 'cats': {}})
            l = r['lists'].setdefault(x['label'], {'n': 0, 'cbm': 0.0, 'kg': 0.0, 'model': model_of(x)})
            l['n'] += int(p.get('n') or 1)
            l['cbm'] += float(p.get('cbm') or 0)
            l['kg'] += float(p.get('kg') or 0)
            r['cats'][p.get('cat') or 'Other'] = r['cats'].get(p.get('cat') or 'Other', 0) + float(p.get('cbm') or 0)
    out = []
    for r in rows.values():
        L = list(r['lists'].values())
        cb = sorted(x['cbm'] for x in L)
        nn = sorted(x['n'] for x in L)
        out.append({'vendor': r['vendor'], 'shipments': len(L), 'of': len(lists),
                    'medianCbm': round(statistics.median(cb), 1), 'minCbm': round(cb[0], 1), 'maxCbm': round(cb[-1], 1),
                    'medianPackages': int(statistics.median(nn)), 'kgPerM3': round(sum(x['kg'] for x in L) / max(1e-6, sum(x['cbm'] for x in L))),
                    'what': [c for c, _ in sorted(r['cats'].items(), key=lambda kv: -kv[1])[:3]],
                    'lists': {k: {'n': v['n'], 'cbm': round(v['cbm'], 1)} for k, v in r['lists'].items()}})
    out.sort(key=lambda r: -r['medianCbm'])
    return out
