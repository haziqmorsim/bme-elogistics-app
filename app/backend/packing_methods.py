"""V1C·5: how every component was packed before — the record a packer can refer back to, and the chosen standard.

    records(lists)      every like-for-like component (packing_list.like_key) with the way each saved list packed it:
                        how many packages, case / crate / bundle, outer size, weight, pieces per package
    components(lists)   the same rolled up per component (packing_list.item_key) for the Standards table: m³, packages and
                        m³ per tonne on every list, the tightest one, and the list pinned as the standard (if any)

A standard is a decision, not a calculation: somebody picks the list whose packing of a component should be repeated
("pack the 3\" tubes like BMWT 0896"). It is stored with packing_store (kind 'standard', key = component name) and the
repack plan then measures the current list against that list instead of the tightest one ever seen.
"""
import packing_list
import packing_sections

_CANON = {name for _, name in packing_list.CANON}


def _name(key, desc):
    """A component that has a canonical name (STEAM DRUM, 2\" tubes BB ...) is shown under it, not under the wording of one sheet."""
    return key.title() if key in _CANON else (desc or '')[:70]


def _pkg(p):
    return {'id': p.get('id'), 'n': int(p.get('n') or 1), 'ptype': p.get('ptype') or '', 'L': p.get('L'), 'W': p.get('W'), 'H': p.get('H'),
            'dims': f"{p['L']:g} × {p['W']:g} × {p['H']:g}", 'cbmEach': round(float(p.get('cbmEach') or 0), 3), 'kgEach': round(float(p.get('kgEach') or 0), 1),
            'per': p.get('per') or None, 'pickup': p.get('pickup') or '',
            'items': [{'desc': i.get('desc'), 'qty': i.get('qty'), 'uom': i.get('uom')} for i in (p.get('items') or [])[:4]],
            'moreItems': max(0, len(p.get('items') or []) - 4)}


def records(lists):
    out = {}
    for x in lists:
        for p in x.get('packages') or []:
            if not p.get('L') or not p.get('desc'):
                continue
            k = packing_list.like_key(p)
            if not k:
                continue
            r = out.setdefault(k, {'key': k, 'comp': packing_list.item_key(p.get('desc') or ''), 'label': (p.get('desc') or '')[:70], 'sec': p.get('sec') or '', 'lists': {}})
            e = r['lists'].setdefault(x['label'], {'list': x['label'], 'n': 0, 'cbm': 0.0, 'kg': 0.0, 'packages': []})
            e['n'] += int(p.get('n') or 1)
            e['cbm'] += float(p.get('cbm') or 0)
            e['kg'] += float(p.get('kg') or 0)
            if len(e['packages']) < 8:
                e['packages'].append(_pkg(p))
    for r in out.values():
        rows = []
        for e in r['lists'].values():
            e['cbm'] = round(e['cbm'], 2)
            e['kg'] = round(e['kg'], 1)
            e['m3PerTonne'] = round(e['cbm'] / (e['kg'] / 1000), 2) if e['kg'] else None
            rows.append(e)
        r['lists'] = rows
    return out


def for_list(current, history, pinned=None):
    """What the 3D view needs for one list: for each of its packages' like_key, how the OTHER lists packed the same thing."""
    cur_label = current.get('label')
    import packing_insight
    # "packed before" means on another shipment — not on an earlier copy of this same one
    rec = records([h for h in history if h.get('label') != cur_label and h.get('packages') and not packing_insight.same_shipment(current, h)])
    keys = {}
    for p in current.get('packages') or []:
        k = packing_list.like_key(p)
        if k in rec and k not in keys:
            r = rec[k]
            keys[k] = {'comp': r['comp'], 'lists': r['lists'], 'standard': ((pinned or {}).get(r['comp']) or {}).get('list') or ''}
    return keys


def components(lists, pinned=None):
    """One row per component seen on two or more lists."""
    comp = {}
    for x in lists:
        for p in x.get('packages') or []:
            k = packing_list.item_key(p.get('desc') or '')
            if not k or not p.get('L'):
                continue
            c = comp.setdefault(k, {'key': k, 'item': _name(k, p.get('desc')), 'sec': p.get('sec') or '', 'cat': p.get('cat') or '', 'lists': {}})
            e = c['lists'].setdefault(x['label'], {'list': x['label'], 'n': 0, 'cbm': 0.0, 'kg': 0.0, 'dims': [], 'ids': [], 'ptype': ''})
            e['n'] += int(p.get('n') or 1)
            e['cbm'] += float(p.get('cbm') or 0)
            e['kg'] += float(p.get('kg') or 0)
            e['ptype'] = e['ptype'] or (p.get('ptype') or '')
            if len(e['dims']) < 3:
                e['dims'].append(f"{p['L']:g} × {p['W']:g} × {p['H']:g}" + (f" ×{p['n']}" if (p.get('n') or 1) > 1 else ''))
                e['ids'].append(p.get('id'))
    out = []
    for c in comp.values():
        if len(c['lists']) < 2:
            continue
        rows = []
        for e in c['lists'].values():
            e['cbm'] = round(e['cbm'], 2)
            e['kg'] = round(e['kg'], 1)
            e['m3PerTonne'] = round(e['cbm'] / (e['kg'] / 1000), 2) if e['kg'] else None
            rows.append(e)
        tight = min(rows, key=lambda e: e['m3PerTonne'] if e['m3PerTonne'] is not None else 9e9)
        pin = ((pinned or {}).get(c['key']) or {}).get('list') or ''
        if pin and not any(e['list'] == pin for e in rows):
            pin = ''
        spread = max(e['cbm'] for e in rows) - min(e['cbm'] for e in rows)
        out.append({'key': c['key'], 'item': c['item'], 'sec': c['sec'], 'cat': c['cat'], 'lists': rows, 'tightest': tight['list'], 'standard': pin,
                    'spread': round(spread, 2)})
    # the order of the packing list sheet, category by category; inside a category the biggest spread first
    out.sort(key=lambda c: (packing_sections.order_key(c['sec'] or 'OTHER'), -c['spread'], c['item']))
    return out
