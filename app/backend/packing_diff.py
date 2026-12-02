"""V1C·5: why two packing lists differ — category by category, package by package, in a few plain words.

    explain(current, reference) ->
        headline   one sentence: how much bigger / smaller, and the two or three categories that make the difference
        reasons    the biggest causes, one short line each (largest first) — what an engineer would say out loud
        rows       every category in the order of the sheet: m³ / packages on both lists, the difference, why,
                   and inside it every component with its packages on both sides (so a number can be traced to a crate)
        missing    package numbers on the current list that have no size yet, with the size the reference shipped

Rules (nothing is estimated — every figure is a sum of package rows):
    · a component is the same on both lists when its name is the same once boiler numbers are removed; tube bundles
      are compared by tube family (BB, FR, FF, IS, BS, BR, FS …) because the lists group the same tubes differently;
    · NEW = only on the current list, GONE = only on the reference, MORE / FEWER = same component in a different
      number of packages, BIGGER / SMALLER = same number of packages with different outer sizes;
    · MISSING = the component is on the current sheet but its package has no weight and size yet. That is neither scope
      nor packing: it is kept apart ("pending") so the split stays honest — scope + packing + pending = the difference.
    · V1C·6 — MORE OF IT / LESS OF IT: the same goods in a different AMOUNT (9.8 t of wool against 4.2 t) is a matter of
      what is shipped, not of how it is packed. For goods whose volume follows their amount (bales, bricks, bags, pipes,
      tubes: a few lines, many pieces) and an amount that really differs (a count by more than 2 %, a weight by more than 5 %), the difference of
      that component is split: amount = (now ÷ before − 1) × the m³ of the reference; the rest is packing. A fan or a drum is
      never split this way — it does not grow with its weight. Amount counts with scope: scope + packing + pending =
      the difference, as before.
"""
import re

import packing_list
import packing_sections

TUBE_REF = re.compile(r"TUBE\s+REF\.?\s*([A-Z]{1,3})\b", re.I)
KIND_WORD = {'new': 'new', 'gone': 'not shipped', 'more': 'more packages', 'fewer': 'fewer packages', 'bigger': 'packed bigger',
             'smaller': 'packed smaller', 'same': 'same', 'missing': 'no size yet', 'moreOf': 'more of it shipped', 'lessOf': 'less of it shipped',
             'inside': 'packed inside another package', 'own': 'a package of its own'}


def _f(v):
    return float(v or 0)


def _dims(p):
    return f"{p['L']:g} × {p['W']:g} × {p['H']:g}"


def _tube_families(p):
    """{family: tubes} for a tube bundle ('BB': 72); empty when the package holds no tube rows."""
    fam = {}
    for it in p.get('items') or []:
        m = TUBE_REF.search(str(it.get('desc') or ''))
        if m and it.get('qty'):
            fam[m.group(1).upper()] = fam.get(m.group(1).upper(), 0.0) + float(it['qty'])
    return fam


_UOM = {'PC': 'PCS', 'PCS': 'PCS', 'PCE': 'PCS', 'PIECE': 'PCS', 'PIECES': 'PCS', 'NO': 'NOS', 'NOS': 'NOS', 'EA': 'NOS', 'EACH': 'NOS',
        'LGH': 'LGTHS', 'LGHS': 'LGTHS', 'LGTH': 'LGTHS', 'LGTHS': 'LGTHS', 'LENGTH': 'LGTHS', 'LENGTHS': 'LGTHS', 'LTH': 'LGTHS', 'LTHS': 'LGTHS',
        'SET': 'SETS', 'SETS': 'SETS', 'UNIT': 'UNITS', 'UNITS': 'UNITS', 'BAG': 'BAGS', 'BAGS': 'BAGS', 'ROLL': 'ROLLS', 'ROLLS': 'ROLLS',
        'PAIL': 'PAILS', 'PAILS': 'PAILS', 'DRUM': 'DRUMS', 'DRUMS': 'DRUMS', 'BOX': 'BOXES', 'BOXES': 'BOXES', 'BUNDLE': 'BUNDLES', 'BUNDLES': 'BUNDLES',
        'SHEET': 'SHEETS', 'SHEETS': 'SHEETS', 'SHT': 'SHEETS', 'SHTS': 'SHEETS', 'M': 'M', 'MTR': 'M', 'METER': 'M', 'METERS': 'M', 'METRE': 'M', 'METRES': 'M',
        'KG': 'KG', 'KGS': 'KG', 'LOT': 'LOTS', 'LOTS': 'LOTS', 'PAIR': 'PAIRS', 'PAIRS': 'PAIRS', 'TIN': 'TINS', 'TINS': 'TINS', 'CAN': 'CANS', 'CANS': 'CANS'}


def uom_key(u):
    """One spelling per unit of measure: LGH / LGHS / LGTH / LGTHS are all lengths, NO / NOS the same count."""
    t = re.sub(r'[^A-Z0-9]', '', str(u or '').upper())
    return _UOM.get(t, t)


def _item_name(desc):
    """The name an item line is matched by across two lists: its description without spacing and punctuation noise."""
    t = str(desc or '').upper()
    t = re.sub(r'\(\s*\d+\s*(?:OF|/)\s*\d+\s*\)', ' ', t)                                   # (1 OF 2)
    t = re.sub(r'\(\s*\d+\s*(?:UNITS?|PCS?|SETS?|NOS?|PKGS?|CRATES?|CASES?|BUNDLES?)\s*\)', ' ', t)     # (2 UNIT)
    t = re.sub(r'\bS/?NO\s*[:.]?\s*[A-Z0-9 -]+$', ' ', t)                                    # a serial number
    t = re.sub(r'\s*[-–]\s*\d{1,2}\s*$', ' ', t)                                           # SIKA-1, SIKA-2: one item in several crates
    t = re.sub(r'[^A-Z0-9]+', ' ', t)
    return ' '.join(w for w in t.split() if w != 'X')


def _loose_name(desc):
    """A second, looser name for lines the first one did not pair: notes in brackets dropped, plurals made singular
    ("INSULATION TILES (SIZE: 300MM X 300MM X 65MM)" and "INSULATION TILE (144PCS/CRATE)" are the same thing)."""
    t = re.sub(r'\([^)]*\)?', ' ', str(desc or '').upper())
    t = re.sub(r'[^A-Z0-9]+', ' ', t)
    t = re.sub(r'\b([A-Z]{1,3}) (\d{1,4})\b', r'\1\2', t)                                   # SK 34 = SK34
    return ' '.join((w[:-1] if len(w) > 3 and w.endswith('S') and not w.endswith('SS') else w) for w in t.split() if w != 'X')


def _lines(p, family=None):
    """(name, quantity, unit, description) of the item lines of one package that carry a quantity. For a tube family
    only the tubes of that family."""
    out = []
    for it in p.get('items') or []:
        q = it.get('qty')
        if not isinstance(q, (int, float)) or not q > 0:
            continue
        d = str(it.get('desc') or '')
        if family is not None:
            m = TUBE_REF.search(d)
            if not m or m.group(1).upper() != family:
                continue
        out.append((_item_name(d), float(q), uom_key(it.get('uom')), d.strip()[:70]))
    return out


def _lead(p, family=None):
    """The item lines that count the package's OWN goods: the line named like the package itself ("MS CHIMNEY C/W" in a
    chimney that also carries bolts and paint), every line when all lines are the same item (a pallet of bricks), the
    tubes of the family for a tube bundle. A mixed case without such a line has no quantity of its own."""
    ls = _lines(p, family)
    if family is not None or not ls:
        return ls
    names = {l[0] for l in ls}
    if len(names) == 1:
        return ls
    key = packing_list.part_key(p.get('desc') or '')
    own = [l for l in ls if key and packing_list.part_key(l[3]) == key]       # every wool line of a wool package
    if not own:
        main, loose = _item_name(p.get('desc')), _loose_name(p.get('desc'))
        own = [l for l in ls if l[0] == main] or [l for l in ls if _loose_name(l[3]) == loose]
    return own


def quantities(g):
    """What a component holds, counted:
         units  [{'uom', 'qty'}] biggest first — of the component's OWN goods (see _lead), never the sum of whatever else
                is packed with it
         items  {(name, uom): [qty, description]} — every item line, for the line-by-line comparison"""
    units, items = {}, {}
    for name, q, u, d in (g or {}).get('lines') or []:
        e = items.setdefault((name, u), [0.0, d])
        e[0] += q
    for name, q, u, d in (g or {}).get('lead') or []:
        units[u] = units.get(u, 0.0) + q
    return {'units': [{'uom': u, 'qty': round(q, 3)} for u, q in sorted(units.items(), key=lambda kv: -kv[1])], 'items': items}


def _qty_diff(g, r):
    """Quantities of one component on both lists.
         qty    the headline: the unit both lists count the most in — {'uom', 'ref', 'cur', 'd'}
         lines  the item lines whose quantity differs (or that are on one list only), biggest change first"""
    a, b = quantities(g), quantities(r)
    head = None
    if a['units'] and b['units']:
        mine = {u['uom']: u['qty'] for u in a['units']}
        for u in b['units']:                                   # the benchmark's biggest unit that this list counts too
            if u['uom'] in mine and u['uom']:
                head = {'uom': u['uom'], 'ref': u['qty'], 'cur': mine[u['uom']], 'd': round(mine[u['uom']] - u['qty'], 3)}
                break
    elif a['units'] or b['units']:
        u = (a['units'] or b['units'])[0]
        head = {'uom': u['uom'], 'ref': u['qty'] if b['units'] else None, 'cur': u['qty'] if a['units'] else None, 'd': None}
    lines = []
    if g is not None and r is not None and a['items'] and b['items']:
        pairs, only_cur, only_ref = [], {}, {}
        for key in set(a['items']) | set(b['items']):
            x, y = a['items'].get(key), b['items'].get(key)
            if x and y:
                pairs.append((key[1], x[1], y[0], x[0]))
            elif x:
                e = only_cur.setdefault((_loose_name(x[1]), key[1]), [0.0, x[1]])
                e[0] += x[0]
            else:
                e = only_ref.setdefault((_loose_name(y[1]), key[1]), [0.0, y[1]])
                e[0] += y[0]
        for key in set(only_cur) | set(only_ref):              # the looser name pairs what wording kept apart
            x, y = only_cur.get(key), only_ref.get(key)
            pairs.append((key[1], (x or y)[1], y[0] if y else None, x[0] if x else None))
        for uom, name, ref, cur in pairs:
            if cur is not None and ref is not None and abs(cur - ref) < 1e-6:
                continue
            lines.append({'item': name, 'uom': uom, 'ref': None if ref is None else round(ref, 3), 'cur': None if cur is None else round(cur, 3),
                          'd': round((cur or 0) - (ref or 0), 3)})
        lines.sort(key=lambda l: (-(abs(l['d']) / max(l['ref'] or 0, l['cur'] or 0, 1e-9)), -abs(l['d']), l['item']))
    return head, lines


def _item_index(packages):
    """{item name: [package]} for every item line of a list — to find goods that travel inside another package."""
    idx = {}
    for p in packages:
        seen = set()
        for name, q, u, d in _lines(p):
            for k in {name, _loose_name(d)}:
                if k and (k, id(p)) not in seen:
                    seen.add((k, id(p)))
                    idx.setdefault(k, []).append(p)
    return idx


def _host(group, idx):
    """The package of the OTHER list that holds the goods of this component as item lines, or None.
    Chemicals that have a case of their own on one shipment and travel inside the chimney on the next are the same
    goods — not 'not shipped'. Said only when one package holds at least half of the component's item lines, and at
    least two of them (one is enough when the component is a single, clearly named item)."""
    names = {}
    for name, q, u, d in (group or {}).get('lines') or []:
        names.setdefault(name, _loose_name(d))
    if not names:
        return None
    hits = {}
    for name, loose in names.items():
        for p in {id(p): p for k in (name, loose) for p in idx.get(k, [])}.values():
            e = hits.setdefault(id(p), [p, 0])
            e[1] += 1
    # goods can only travel inside a package that is at least about as big as their own packaging was
    hits = {k: e for k, e in hits.items() if _f(e[0].get('cbm')) >= 0.8 * _f((group or {}).get('cbm'))}
    if not hits:
        return None
    p, n = max(hits.values(), key=lambda e: (e[1], -_f(e[0].get('cbm'))))
    if n * 2 < len(names):
        return None
    if n < 2 and not (len(names) == 1 and len(next(iter(names))) >= 10):
        return None
    return {'pkg': str(p.get('id') or ''), 'desc': str(p.get('desc') or '')[:50], 'sec': p.get('sec') or '', 'items': n, 'of': len(names)}


def parts(packages):
    """Components of one list inside each section: {sec: {key: {label, n, cbm, kg, qty, uom, pk:[package refs]}}}."""
    out = {}
    for p in packages:
        sec = p.get('sec') or packing_sections.section_of(p.get('desc'), p.get('secRaw') or '', p.get('items'))
        bucket = out.setdefault(sec, {})
        fam = _tube_families(p) if 'TUBE' in sec else {}
        if fam:
            total = sum(fam.values())
            for f, q in fam.items():
                share = q / total if total else 0
                g = bucket.setdefault('TUBE ' + f, {'key': 'TUBE ' + f, 'label': f'{sec.split(" DIA")[0]} tubes {f}', 'n': 0.0, 'cbm': 0.0, 'kg': 0.0, 'qty': 0.0,
                                                    'uom': 'lengths', 'pk': [], 'full': True})
                g['n'] += (p.get('n') or 1) * share
                g['cbm'] += _f(p.get('cbm')) * share
                g['kg'] += _f(p.get('kg')) * share
                g['qty'] += q
                g['pk'].append(p)
                g.setdefault('lines', []).extend(_lines(p, f))
                g.setdefault('lead', []).extend(_lead(p, f))
            continue
        key = packing_list.part_key(p.get('desc') or '') or ('#' + str(p.get('id')))
        g = bucket.setdefault(key, {'key': key, 'label': key if key in _canon() else (p.get('desc') or '')[:60], 'n': 0.0, 'cbm': 0.0, 'kg': 0.0, 'qty': 0.0, 'uom': '', 'pk': [],
                                    'full': True})
        g['n'] += p.get('n') or 1
        g['cbm'] += _f(p.get('cbm'))
        g['kg'] += _f(p.get('kg'))
        first = (p.get('items') or [{}])[0]
        if len(p.get('items') or []) == 1 and first.get('qty') and first.get('uom') and (not g['uom'] or g['uom'] == str(first['uom']).lower()):
            g['qty'] += float(first['qty'])
            g['uom'] = g['uom'] or str(first['uom']).lower()
        else:
            g['full'] = False                               # the count on this list is not the whole component: weigh it instead
        g['pk'].append(p)
        g.setdefault('lines', []).extend(_lines(p))
        g.setdefault('lead', []).extend(_lead(p))
    return out


_CANON = None


def _canon():
    global _CANON
    if _CANON is None:
        _CANON = {n for _, n in packing_list.CANON}
    return _CANON


def _words(k):
    return {w for w in re.split(r'[^A-Z0-9]+', str(k).upper()) if len(w) >= 2}


def _pair(cur, ref):
    """Match the components of one section across two lists: exact name, then similar wording."""
    pairs, used = [], set()
    for k, g in cur.items():
        r = ref.get(k)
        if r is None and not k.startswith('#'):
            a = _words(k)
            best, score = None, 0.0
            for k2, x in ref.items():
                if k2 in used or k2 in cur or k2.startswith('#'):
                    continue
                b = _words(k2)
                s = len(a & b) / len(a | b) if a and b else 0
                # a similar NAME is the same component only when it is also about the same size and weight
                if not (1 / 3 <= x['cbm'] / max(g['cbm'], 1e-9) <= 3 and 0.4 <= x['kg'] / max(g['kg'], 1e-9) <= 2.5):
                    continue
                if s > score:
                    best, score = k2, s
            if best is not None and score >= 0.6:
                r = ref[best]
        if r is not None and r['key'] not in used:
            used.add(r['key'])
            pairs.append((g, r))
        else:
            pairs.append((g, None))
    # V1C·8: what is left on both sides is paired by CONTENTS. A mixed case is named after its first item line, and that
    # line is not always the same one ("WATER COLUMN MS" on one list, "IS TUBE SUPPORT SS 304 …" on the other: the same
    # case). Paired only when at least two item lines — and at least half of the shorter list of lines — are the same,
    # and the two are about the same size and weight.
    cand = []
    for i, (g, r) in enumerate(pairs):
        if r is not None:
            continue
        A = _names(g)
        if len(A) < 2:
            continue
        for k2, x in ref.items():
            if k2 in used:
                continue
            B = _names(x)
            common = len(A & B)
            if common < 2 or common * 2 < min(len(A), len(B)):
                continue
            if not (1 / 3 <= x['cbm'] / max(g['cbm'], 1e-9) <= 3 and 0.4 <= x['kg'] / max(g['kg'], 1e-9) <= 2.5):
                continue
            cand.append((common / len(A | B), common, i, k2))
    for _, _, i, k2 in sorted(cand, reverse=True):
        if pairs[i][1] is None and k2 not in used:
            used.add(k2)
            pairs[i] = (pairs[i][0], ref[k2])
    for k, r in ref.items():
        if k not in used:
            pairs.append((None, r))
    return pairs


def _names(g):
    """The item lines of a component by their loose name (brackets and plurals dropped)."""
    return {n for n in (_loose_name(d) for _, _, _, d in (g or {}).get('lines') or []) if n}


def _side(g):
    if g is None:
        return None
    pk = g['pk']
    return {'cbm': round(g['cbm'], 2), 'n': round(g['n'], 2), 'kg': round(g['kg'], 1), 'qty': round(g['qty'], 2) if g['qty'] else None, 'uom': g['uom'],
            'units': quantities(g)['units'][:3],
            'packages': [{'id': p.get('id'), 'n': p.get('n') or 1, 'dims': _dims(p), 'cbm': round(_f(p.get('cbm')), 2), 'kg': round(_f(p.get('kg'))),
                          'ptype': p.get('ptype') or '', 'pickup': p.get('pickup') or ''} for p in pk[:80]],
            'more': max(0, len(pk) - 80)}


def _goods(g):
    """Goods whose volume follows their amount — bales, bricks, bags, pipes, tubes: few lines, many pieces."""
    for p in g['pk']:
        items = p.get('items') or []
        if not items or len(items) > 8:
            return False
        if sum((it.get('qty') or 0) for it in items if isinstance(it.get('qty'), (int, float))) / max(1, p.get('n') or 1) < 10:
            return False
    return True


def _amount(g, r):
    """m³ of a component's difference that comes from shipping more or less of the same goods.
    The amount is counted in pieces when both lists count the whole component in the same unit (42 lengths against 42
    is the same amount whatever the scale said); otherwise it is weighed."""
    if not (g and r) or not r['cbm'] or not (_goods(g) and _goods(r)):
        return 0.0
    if g.get('full') and r.get('full') and g['qty'] and r['qty'] and g['uom'] == r['uom']:
        ratio, band = g['qty'] / r['qty'], 0.02          # a count is exact
    elif g['kg'] and r['kg']:
        ratio, band = g['kg'] / r['kg'], 0.05            # a weight is not: 5 % either way is the same amount
    else:
        return 0.0
    if abs(ratio - 1) <= band:
        return 0.0
    if ratio > 5 or ratio < 0.2:
        return g['cbm'] - r['cbm']                       # hardly the same lot any more: all of it is amount
    return (ratio - 1) * r['cbm']


def _how_much(g, r):
    if g.get('full') and r.get('full') and g['qty'] and r['qty'] and g['uom'] == r['uom']:
        return f'{g["qty"]:g} {g["uom"]} against {r["qty"]:g}'
    return f'{g["kg"] / 1000:,.1f} t against {r["kg"] / 1000:,.1f} t'


def _part_row(g, r, lab='this list'):
    d_cbm = (g['cbm'] if g else 0) - (r['cbm'] if r else 0)
    d_n = (g['n'] if g else 0) - (r['n'] if r else 0)
    amount = _amount(g, r)
    pack = d_cbm - amount if (g and r) else 0.0
    if r is None:
        kind = 'new'
    elif g is None:
        kind = 'gone'
    elif abs(amount) >= 0.3 and abs(amount) >= abs(pack):
        kind = 'moreOf' if amount > 0 else 'lessOf'
    elif abs(d_n) >= 0.5:
        kind = 'more' if d_n > 0 else 'fewer'
    elif abs(d_cbm) < max(0.05, 0.01 * max(g['cbm'], r['cbm'])):
        kind = 'same'
    else:
        kind = 'bigger' if d_cbm > 0 else 'smaller'
    label = (g or r)['label']
    why = ''
    if kind == 'new':
        why = f'only on {lab}: {round(g["n"]):g} pkg, {g["cbm"]:.1f} m³'
    elif kind == 'gone':
        why = f'not on {lab} ({round(r["n"]):g} pkg, {r["cbm"]:.1f} m³ before)'
    elif kind in ('more', 'fewer'):
        why = f'{round(g["n"]):g} packages against {round(r["n"]):g}'
        if g['qty'] and r['qty'] and g['uom'] == r['uom'] and abs(g['qty'] - r['qty']) > 1e-6:
            why += f' · {g["qty"]:g} {g["uom"]} against {r["qty"]:g}'
    elif kind in ('bigger', 'smaller'):
        a, b = g['pk'][0], r['pk'][0]
        if len(g['pk']) == 1 and len(r['pk']) == 1:
            why = f'{_dims(a)} m against {_dims(b)} m'
        else:
            why = f'{g["cbm"] / max(g["n"], 1):.2f} m³ per package against {r["cbm"] / max(r["n"], 1):.2f}'
        if g['qty'] and r['qty'] and g['uom'] == r['uom'] and abs(g['qty'] - r['qty']) > 1e-6:
            why += f' · {g["qty"]:g} {g["uom"]} against {r["qty"]:g}'
    if kind in ('moreOf', 'lessOf'):
        why = _how_much(g, r) + f': {amount:+.1f} m³ at the earlier packing'
        if abs(pack) >= 0.3:
            why += f'; {pack:+.1f} m³ from the packing ({"less" if pack < 0 else "more"} room per tonne)'
    elif abs(amount) >= 0.3:
        why += f' · {amount:+.1f} m³ of it is the amount shipped ({_how_much(g, r)})'
    head, lines = _qty_diff(g, r)
    return {'key': (g or r)['key'], 'label': label, 'kind': kind, 'dCbm': round(d_cbm, 2), 'dN': round(d_n, 2), 'amount': round(amount, 2), 'pack': round(pack, 2),
            'why': why, 'cur': _side(g), 'ref': _side(r), 'qty': head, 'lines': lines[:40], 'moreLines': max(0, len(lines) - 40)}


def _sec_why(sec, rows, cur_cbm, ref_cbm, ref_label, unmeasured, lab='this list'):
    """One short sentence for a category."""
    um = [u for u in unmeasured if u.get('sec') == sec]
    moved_in = [r for r in rows if r['kind'] in ('inside', 'own')]
    if moved_in and len(moved_in) == len(rows) and (not ref_cbm or not cur_cbm):
        w = moved_in[0]['why']
        return w[0].upper() + w[1:] + '.'
    if not ref_cbm and cur_cbm:
        return f'Not on {ref_label} at all.'
    if not cur_cbm and ref_cbm:
        if um:
            return f'{", ".join(str(u["id"]) for u in um[:3])} {"has" if len(um) == 1 else "have"} no size on {lab} yet — {ref_cbm:.1f} m³ on {ref_label}.'
        return f'Not on {lab} ({ref_cbm:.1f} m³ on {ref_label}).'
    movers = [r for r in rows if r['kind'] != 'same' and abs(r['dCbm']) >= 0.3]
    movers.sort(key=lambda r: -abs(r['dCbm']))
    if not movers:
        return 'Packed the same.'
    bits = []
    for r in movers[:2]:
        name = r['label'][:34].rstrip()
        word = KIND_WORD[r['kind']]
        if r['kind'] == 'more' and r['dCbm'] < 0:
            word = 'more but smaller packages'
        elif r['kind'] == 'fewer' and r['dCbm'] > 0:
            word = 'fewer but bigger packages'
        bits.append(f'{name} {r["dCbm"]:+.1f} m³ ({word})')
    more = len(movers) - 2
    return '; '.join(bits) + (f'; +{more} more' if more > 0 else '') + '.'


def _bare(x):
    return not any(p.get('items') for p in (x.get('packages') or []))


def _plain(x):
    """The list the way an early version saved it: package rows only (no item lines, no section heading). Used on BOTH
    lists when one of them has no item lines, so the same thing gets the same name and the same category on both
    sides — never "new" on one list and "not shipped" on the other only because one of them is known in less detail."""
    pk = []
    for p in x.get('packages') or []:
        q = dict(p)
        q['items'], q['secRaw'] = [], ''
        q['sec'] = packing_sections.section_of(q.get('desc'), '', None)
        pk.append(q)
    return dict(x, packages=pk)


def explain(current, ref):
    """current / ref: {'label', 'packages', 'unmeasured'?}. See the module text for the result."""
    rows_only = _bare(current) or _bare(ref)
    if _bare(current) != _bare(ref):
        current, ref = _plain(current), _plain(ref)
    cp, rp = current.get('packages') or [], ref.get('packages') or []
    for pk in (cp, rp):
        if any(not p.get('sec') for p in pk):
            packing_sections.tag(pk)
    cur_parts, ref_parts = parts(cp), parts(rp)
    cur_name = current.get('label') or 'this list'         # V1C·8: the lists are called by their names, never "this list"
    ref_name = ref.get('label') or 'the reference'
    cur_idx, ref_idx = (_item_index(cp), _item_index(rp)) if not rows_only else ({}, {})
    um = current.get('unmeasured') or (current.get('info') or {}).get('unmeasured') or []
    names = sorted(set(cur_parts) | set(ref_parts) | {u.get('sec') for u in um if u.get('sec')}, key=packing_sections.order_key)
    raw = {}
    for p in cp:
        if p.get('secRaw') and p.get('sec') not in raw:
            raw[p['sec']] = p['secRaw'][:60]
    rows = []
    um_keys = {}
    for u in um:
        um_keys.setdefault(packing_list.part_key(u.get('desc') or ''), []).append(str(u.get('id')))
    for sec in names:
        a, b = cur_parts.get(sec, {}), ref_parts.get(sec, {})
        paired = list(_pair(a, b))
        prs = [_part_row(g, r, cur_name) for g, r in paired]
        if not rows_only:
            # V1C·8: goods with a package of their own on one list that travel INSIDE another package on the other
            for row, (g, r) in zip(prs, paired):
                if row['kind'] == 'gone' and row['key'] not in um_keys:
                    h = _host(r, cur_idx)
                    if h:
                        row.update(kind='inside', amount=0.0, pack=row['dCbm'], inside=dict(h, list=cur_name),
                                   why=f'on {cur_name} the same goods are inside {h["pkg"]} ({h["desc"]}) — no package of their own')
                elif row['kind'] == 'new':
                    h = _host(g, ref_idx)
                    if h:
                        row.update(kind='own', amount=0.0, pack=row['dCbm'], inside=dict(h, list=ref_name),
                                   why=f'a package of its own on {cur_name}; on {ref_name} the same goods are inside {h["pkg"]} ({h["desc"]})')
        for r in prs:
            # on the reference, and on this sheet too — only without a size yet: not "not shipped"
            if r['kind'] == 'gone' and r['key'] in um_keys:
                ids = um_keys[r['key']]
                r['kind'] = 'missing'
                r['why'] = f'{", ".join(ids[:3])} {"is" if len(ids) == 1 else "are"} on this sheet without a size yet ({r["ref"]["cbm"]:.1f} m³ on {ref.get("label") or "the reference"})'
        prs.sort(key=lambda r: -abs(r['dCbm']))
        c_cbm, r_cbm = sum(g['cbm'] for g in a.values()), sum(g['cbm'] for g in b.values())
        c_n, r_n = sum(g['n'] for g in a.values()), sum(g['n'] for g in b.values())
        c_kg, r_kg = sum(g['kg'] for g in a.values()), sum(g['kg'] for g in b.values())
        scope = sum(r['dCbm'] for r in prs if r['kind'] in ('new', 'gone')) + sum(r['amount'] for r in prs if r['kind'] not in ('new', 'gone', 'missing'))
        pending = sum(r['dCbm'] for r in prs if r['kind'] == 'missing')
        packing = sum(r['pack'] for r in prs if r['kind'] not in ('new', 'gone', 'missing'))      # incl. the litres of "same": the split adds up exactly
        d = c_cbm - r_cbm
        moved = any(r['kind'] != 'same' and abs(r['dCbm']) >= 0.3 for r in prs) or round(c_n - r_n) != 0
        if abs(d) < 0.05 or not moved:
            kind = 'same'                                   # a few litres of rounding is not a difference
        elif pending and abs(pending) >= max(abs(scope), abs(packing)):
            kind = 'missing'
        else:
            kind = 'new' if not r_cbm else 'gone' if not c_cbm else 'scope' if abs(scope) >= abs(packing) else 'packing'
            if kind in ('new', 'gone') and prs and all(r['kind'] in ('inside', 'own') for r in prs):
                kind = 'packing'                            # the goods are on both lists: one of them packs them inside another package
        rows.append({'sec': sec, 'raw': raw.get(sec, ''), 'kind': kind,
                     'cur': {'cbm': round(c_cbm, 2), 'n': round(c_n), 'kg': round(c_kg, 1)}, 'ref': {'cbm': round(r_cbm, 2), 'n': round(r_n), 'kg': round(r_kg, 1)},
                     'dCbm': round(d, 2), 'dN': round(c_n - r_n), 'scope': round(scope, 2), 'packing': round(packing, 2), 'pending': round(pending, 2),
                     'why': _sec_why(sec, prs, c_cbm, r_cbm, ref.get('label') or 'the reference', um, cur_name), 'parts': prs[:40], 'moreParts': max(0, len(prs) - 40)})
    tc = sum(_f(p.get('cbm')) for p in cp)
    tr = sum(_f(p.get('cbm')) for p in rp)
    nc = sum(int(p.get('n') or 1) for p in cp)
    nr = sum(int(p.get('n') or 1) for p in rp)
    d = tc - tr
    # a category that only waits for its size is told once, as "no size yet" — never a second time as "not shipped"
    movers = sorted((r for r in rows if abs(r['dCbm']) >= 0.5 and r['kind'] not in ('same', 'missing')), key=lambda r: -abs(r['dCbm']))
    up = [r for r in movers if r['dCbm'] > 0][:3]
    down = [r for r in movers if r['dCbm'] < 0][:2]
    lab, rlab = current.get('label') or 'This list', ref.get('label') or 'the reference'
    if abs(d) < 0.5:
        head = f'{lab} and {rlab} ship almost the same volume ({tc:,.1f} m³ against {tr:,.1f} m³).'
    else:
        head = f'{lab} is {abs(d):,.1f} m³ {"bigger" if d > 0 else "smaller"} than {rlab} ({tc:,.1f} against {tr:,.1f} m³, {nc - nr:+d} packages).'
    reasons = []
    for r in up + down:
        reasons.append({'sec': r['sec'], 'dCbm': r['dCbm'], 'kind': r['kind'], 'text': f'{r["sec"]}: {r["dCbm"]:+.1f} m³ — {r["why"]}'})
    # packages with no size yet: what the reference shipped for the same thing
    missing = []
    ref_by_key = {}
    for p in rp:
        ref_by_key.setdefault(packing_list.part_key(p.get('desc') or ''), []).append(p)
    for u in um:
        k = packing_list.part_key(u.get('desc') or '')
        hit = ref_by_key.get(k) or []
        exp = sum(_f(p.get('cbm')) for p in hit)
        missing.append({'id': u.get('id'), 'desc': u.get('desc'), 'sec': u.get('sec'), 'expect': round(exp, 2) if hit else None,
                        'like': f'{hit[0].get("id")} · {_dims(hit[0])} m' if hit else '',
                        # the benchmark's package of the same component: offered as a starting point when the size is typed in
                        'likeSize': {'L': hit[0].get('L'), 'W': hit[0].get('W'), 'H': hit[0].get('H'), 'kg': round(_f(hit[0].get('kgEach')))} if len(hit) == 1 and (hit[0].get('n') or 1) == 1 else None})
    exp_total = sum(m['expect'] or 0 for m in missing)
    if missing:
        ids = ', '.join(str(m['id']) for m in missing[:4])
        txt = f'{ids} {"has" if len(missing) == 1 else "have"} no size on the sheet yet'
        if exp_total:
            txt += f' — about {exp_total:.0f} m³ more to come (as on {rlab}); expect about {tc + exp_total:,.0f} m³ in total'
        reasons.insert(0, {'sec': missing[0].get('sec'), 'dCbm': exp_total, 'kind': 'missing', 'text': txt + '.'})
    scope = sum(r['scope'] for r in rows)
    packing = sum(r['packing'] for r in rows)
    pending = sum(r['pending'] for r in rows)
    return {'cur': {'label': lab, 'cbm': round(tc, 2), 'n': nc}, 'ref': {'label': rlab, 'cbm': round(tr, 2), 'n': nr}, 'dCbm': round(d, 2), 'dN': nc - nr,
            'scope': round(scope, 2), 'packing': round(packing, 2), 'pending': round(pending, 2), 'headline': head, 'reasons': reasons[:7], 'rows': rows, 'missing': missing,
            'expected': round(tc + exp_total, 1) if exp_total else None,
            # one of the lists has no item lines: compared by package rows only, amounts cannot be told from packing
            'rowsOnly': rows_only}
