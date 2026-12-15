"""V1C·5: glue between the packing-list readers and the things people saved (sizes, standards, plans).

Every database read here is best-effort: a packing list can always be read and explained even when the shared
database is slow or away — it then simply comes without saved sizes / standards / plans (and says so).
"""
import hashlib
import json
import math
import re
import packing_geometry
import packing_methods
import packing_store


def pinned():
    """{component key: {'list': label}} — the packing chosen as the standard for a component."""
    try:
        return {k: v for k, v in packing_store.get_all('standard').items() if isinstance(v, dict) and v.get('list')}
    except Exception:
        return {}


def sizes():
    try:
        return packing_store.get_all('size')
    except Exception:
        return {}


def decorate(out, history=None, pins=None):
    """Add to every list of an analyze() result what the 3D packing view works with:
         items[].g      shape and size of one piece (from the description, a standard, or a saved size)
         items[].each   pieces per package
         fill           per package: m³ of items with a known size, items without one
         methods        how the other lists packed the same thing (like for like)
         plan           the packing plan saved for this list, if any"""
    lib = sizes()
    hist = [h for h in (history or []) if h.get('packages')]
    uploaded = [{'label': x['label'], 'packages': x['packages']} for x in out.get('lists') or []]
    for x in out.get('lists') or []:
        packing_geometry.describe(x['packages'], lib)
        packing_geometry.describe(x.get('unmeasured') or [], lib)
        import packing_list
        for p in x['packages']:
            p['fill'] = packing_geometry.package_fill(p)
            p['lk'] = packing_list.like_key(p)
        # the lists read now come first: a list uploaded again stands in for its saved copy of the same name
        others = [u for u in uploaded if u['label'] != x['label']] + [h for h in hist if h['label'] != x['label']]
        seen, uniq = set(), []
        for h in others:
            if h['label'] not in seen:
                seen.add(h['label'])
                uniq.append(h)
        x['methods'] = packing_methods.for_list(x, uniq, pins)
        for p in x['packages']:
            p['sig'] = pkg_sig(p)
        try:
            rec = packing_store.get('plan', packing_store.plan_key(x['label']))
            x['plan'], x['planNote'] = follow_plan(rec['value'] if rec else None, x['packages'])
            x['planBy'] = (rec or {}).get('by', '')
            x['planAt'] = (rec or {}).get('at', '')
        except Exception:
            x['plan'] = None
    out['savedSizes'] = len(lib)
    return out


def pkg_sig(p):
    """1C79: a fingerprint of one package as drawn on the sheet — its no., count, size, weight and item lines. A plan keeps the
    fingerprints of the packages it was made for, so that a new draft saved under the same name is recognised package by package."""
    def n(v):
        try:
            f = float(v)
        except (TypeError, ValueError, OverflowError):
            return None
        return round(f, 3) if math.isfinite(f) else None
    its = [[' '.join(str(i.get('code') or '').split())[:40], ' '.join(str(i.get('desc') or '').split())[:200], n(i.get('qty')), ' '.join(str(i.get('uom') or '').split())[:12]]
           for i in (p.get('items') if isinstance(p.get('items'), list) else []) if isinstance(i, dict)]
    raw = json.dumps([' '.join(str(p.get('id') or '').split())[:80], n(p.get('n')), n(p.get('L')), n(p.get('W')), n(p.get('H')), n(p.get('kgEach')), its],
                     ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]


def follow_plan(plan, packages):
    """1C79: a packing list stays a draft — it is uploaded again and again under the same name, packages added, moved, changed.
    A plan points at packages by their place on the list; here every step follows its packages to their new place, and a
    step whose package was changed (size, count or item lines) or is no longer on the list is left out — never put on the
    wrong package. Returns (plan, note); note is None when the list is the one the plan was made for."""
    if not isinstance(plan, dict) or not isinstance(plan.get('ref'), list):
        return plan, None
    ref = [(str(e[0]), str(e[1])) for e in plan['ref'] if isinstance(e, (list, tuple)) and len(e) == 2]
    now = [(' '.join(str(p.get('id') or '').split())[:80], p.get('sig') or pkg_sig(p)) for p in packages]
    if [g for _, g in ref] == [g for _, g in now]:
        return plan, None
    co, cn = {}, {}
    for _, g in ref:
        co[g] = co.get(g, 0) + 1
    for _, g in now:
        cn[g] = cn.get(g, 0) + 1
    where = {g: i for i, (_, g) in enumerate(now) if cn[g] == 1}
    m = {i: where[g] for i, (_, g) in enumerate(ref) if co[g] == 1 and g in where}   # old place -> new place, only when sure

    def mi(v):
        try:
            return m.get(int(v))
        except (TypeError, ValueError, OverflowError):
            return None
    lost, kept, dropped = set(), set(), set()                          # steps, not item lines: G-21 into G-04 is one step

    def miss(*olds):
        for o in olds:
            try:
                o = int(o)
            except (TypeError, ValueError, OverflowError):
                continue
            if o not in m and 0 <= o < len(ref):
                lost.add(ref[o][0] or '#%d' % (o + 1))
    out = dict(plan)
    moves = []
    for mv in plan.get('moves') or []:
        a, b = mi(mv.get('from')), mi(mv.get('to'))
        if a is None or b is None:
            dropped.add(('m', str(mv.get('from')), str(mv.get('to'))))
            miss(mv.get('from'), mv.get('to'))
            continue
        kept.add(('m', a, b))
        moves.append({**mv, 'from': a, 'to': b})
    nest = []
    for nv in plan.get('nest') or []:
        g, h = mi(nv.get('g')), mi(nv.get('h'))
        if g is None or h is None:
            dropped.add(('n', str(nv.get('g'))))
            miss(nv.get('g'), nv.get('h'))
            continue
        kept.add(('n', g))
        nest.append({'g': g, 'h': h})
    dims = {}
    for k, v in (plan.get('dims') or {}).items():
        i = mi(k)
        if i is None:
            dropped.add(('d', str(k)))
            miss(k)
            continue
        kept.add(('d', i))
        dims[str(i)] = v
    removed = []
    for v in plan.get('removed') or []:
        i = mi(v)
        if i is None:
            dropped.add(('r', str(v)))
            miss(v)
            continue
        kept.add(('r', i))
        removed.append(i)
    added = []
    for a in plan.get('added') or []:
        i = mi(a.get('to'))
        if i is None:
            dropped.add(('a', str(a.get('to'))))
            miss(a.get('to'))
            continue
        kept.add(('a', i))
        added.append({**a, 'to': i})
    out.update(moves=moves, nest=nest, dims=dims, removed=removed, added=added, ref=[list(e) for e in now])
    out.pop('totals', None)                                            # worked out again on the list as it is now
    if not (kept or dropped or out.get('ticks')):
        return None, None
    note = {'kept': len(kept), 'dropped': len(dropped), 'changed': sorted(lost)[:12], 'more': max(0, len(lost) - 12),
            'moved': any(m[i] != i for i in m), 'added': max(0, len(now) - len(m)), 'gone': max(0, len(ref) - len(m))}
    return out, note


def clean_plan(plan):
    """A plan from the 3D view: bounded, plain data only.
         moves    [{from: pkgIdx, item: itemIdx, to: pkgIdx, qty}]      item lines moved to another package
         nest     [{g: pkgIdx, h: pkgIdx}]                             a whole case g put inside package h
         dims     {pkgIdx: [L, W, H]}    packages resized
         removed  [pkgIdx]                packages emptied and dropped
         ticks    [suggestion id]         advice counted in the plan
         note     free text"""
    if plan is None:
        return None
    if not isinstance(plan, dict):
        raise packing_store.StoreError('Plan missing')
    L = lambda k: plan.get(k) if isinstance(plan.get(k), list) else []     # 1C79: a field of the wrong kind is read as empty
    out = {'v': 1, 'moves': [], 'nest': [], 'dims': {}, 'removed': [], 'ticks': [], 'added': [], 'note': ' '.join(str(plan.get('note') or '').split())[:400]}
    for m in L('nest')[:400]:
        try:
            g, h = int(m.get('g')), int(m.get('h'))
        except (TypeError, ValueError, AttributeError, OverflowError):
            continue
        if g != h and g >= 0 and h >= 0 and not any(x['g'] == g for x in out['nest']):       # a case is inside one package only, never itself
            out['nest'].append({'g': g, 'h': h})
    for m in L('moves')[:800]:
        if not isinstance(m, dict):
            continue
        try:
            a, it, b = int(m.get('from')), int(m.get('item')), int(m.get('to'))
            qty = None if m.get('qty') is None else round(float(m.get('qty')), 3)
        except (TypeError, ValueError, OverflowError):
            continue
        if a == b or min(a, it, b) < 0 or (qty is not None and not 0 < qty < 1e7):
            continue
        out['moves'].append({'from': a, 'item': it, 'to': b, 'qty': qty})
    for k, v in list((plan.get('dims') if isinstance(plan.get('dims'), dict) else {}).items())[:800]:
        try:
            d = [round(float(x), 3) for x in v][:3]
            if len(d) == 3 and all(0.02 <= x <= 40 for x in d):
                out['dims'][str(int(k))] = d
        except (TypeError, ValueError, OverflowError):
            continue
    for key in ('removed',):
        for v in L(key)[:800]:
            try:
                out[key].append(int(v))
            except (TypeError, ValueError, OverflowError):
                continue
    out['ticks'] = [' '.join(str(t).split())[:80] for t in L('ticks')[:200]]
    for a in L('added')[:200]:
        if not isinstance(a, dict):
            continue
        try:
            g = packing_store.clean_size(a.get('g')) if a.get('g') else None
            q = round(float(a.get('qty') or 1), 3)
            if not 0 < q < 1e7:                                                # NaN, infinity, nothing or less: not an item
                continue
            out['added'].append({'to': int(a.get('to')), 'desc': ' '.join(str(a.get('desc') or '').split())[:120], 'qty': q,
                                 'uom': ' '.join(str(a.get('uom') or 'PCS').split())[:8], 'g': g})
        except (TypeError, ValueError, OverflowError, packing_store.StoreError):
            continue
    ref = plan.get('ref')
    if isinstance(ref, list) and 0 < len(ref) <= 3000 and all(isinstance(e, list) and len(e) == 2 and isinstance(e[0], str) and isinstance(e[1], str)
                                                             and re.fullmatch(r'[0-9a-f]{12}', e[1]) for e in ref):
        out['ref'] = [[e[0][:80], e[1]] for e in ref]                  # the packages the plan was made for (id, fingerprint)
    out['totals'] = {k: round(float(v), 3) for k, v in (plan.get('totals') if isinstance(plan.get('totals'), dict) else {}).items() if k in ('cbmBefore', 'cbmAfter', 'pkgBefore', 'pkgAfter') and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)}
    return out
