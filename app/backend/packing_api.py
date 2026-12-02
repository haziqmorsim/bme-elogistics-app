"""V1C·5: glue between the packing-list readers and the things people saved (sizes, standards, plans).

Every database read here is best-effort: a packing list can always be read and explained even when the shared
database is slow or away — it then simply comes without saved sizes / standards / plans (and says so).
"""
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
        try:
            rec = packing_store.get('plan', packing_store.plan_key(x['label']))
            x['plan'] = rec['value'] if rec else None
            x['planBy'] = (rec or {}).get('by', '')
            x['planAt'] = (rec or {}).get('at', '')
        except Exception:
            x['plan'] = None
    out['savedSizes'] = len(lib)
    return out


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
    out = {'v': 1, 'moves': [], 'nest': [], 'dims': {}, 'removed': [], 'ticks': [], 'added': [], 'note': ' '.join(str(plan.get('note') or '').split())[:400]}
    for m in (plan.get('nest') or [])[:400]:
        try:
            g, h = int(m.get('g')), int(m.get('h'))
        except (TypeError, ValueError, AttributeError):
            continue
        if g != h and g >= 0 and h >= 0 and not any(x['g'] == g for x in out['nest']):       # a case is inside one package only, never itself
            out['nest'].append({'g': g, 'h': h})
    for m in (plan.get('moves') or [])[:800]:
        if not isinstance(m, dict):
            continue
        try:
            a, it, b = int(m.get('from')), int(m.get('item')), int(m.get('to'))
            qty = None if m.get('qty') is None else round(float(m.get('qty')), 3)
        except (TypeError, ValueError):
            continue
        if a == b or min(a, it, b) < 0 or (qty is not None and not 0 < qty < 1e7):
            continue
        out['moves'].append({'from': a, 'item': it, 'to': b, 'qty': qty})
    for k, v in list((plan.get('dims') or {}).items())[:800]:
        try:
            d = [round(float(x), 3) for x in v][:3]
            if len(d) == 3 and all(0.02 <= x <= 40 for x in d):
                out['dims'][str(int(k))] = d
        except (TypeError, ValueError):
            continue
    for key in ('removed',):
        for v in (plan.get(key) or [])[:800]:
            try:
                out[key].append(int(v))
            except (TypeError, ValueError):
                continue
    out['ticks'] = [' '.join(str(t).split())[:80] for t in (plan.get('ticks') or [])[:200]]
    for a in (plan.get('added') or [])[:200]:
        if not isinstance(a, dict):
            continue
        try:
            g = packing_store.clean_size(a.get('g')) if a.get('g') else None
            out['added'].append({'to': int(a.get('to')), 'desc': ' '.join(str(a.get('desc') or '').split())[:120], 'qty': round(float(a.get('qty') or 1), 3),
                                 'uom': ' '.join(str(a.get('uom') or 'PCS').split())[:8], 'g': g})
        except (TypeError, ValueError, packing_store.StoreError):
            continue
    out['totals'] = {k: round(float(v), 3) for k, v in (plan.get('totals') or {}).items() if k in ('cbmBefore', 'cbmAfter', 'pkgBefore', 'pkgAfter') and isinstance(v, (int, float))}
    return out
