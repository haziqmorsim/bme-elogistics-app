"""1C85 · What changed when a supplier's new quotation replaces the old one — rate by rate.

Used by Quote records (one supplier, one route, rates per vehicle or service) and Lorry Quotes (a haulier's rate card:
vehicle, from → to, rate per trip / day …). The same vehicle is found under another spelling ("20T 40ft flatbed lorry"
is the "20T 40ft" of before, as trip_requests.lorry reads it); a rate is compared only with a rate of the same unit.

    totals(old_rec, new_rec, cargo) → [{load, was, now}]           what each load came to and comes to now (1D22)
    diff(old_lines, new_lines, ...) → [{type, unit, route, old, new, diff, pct, dir}]   dir: up · down · same · new · gone
    summary(changes)               → {up, down, same, new, gone, avgPct, text}
    lines_text(changes)            → ["20T 40ft: RM 1,800.00 → RM 1,950.00 (+8.3 %)", …] for e-mails and the bell
"""
import re

MAX = 80


def _norm(v):
    return re.sub(r'[^A-Z0-9]', '', str(v or '').upper())


def size(text):
    """A lorry's size only (20T 40ft) — "20T 40ft flatbed" is the "20T 40ft" of before."""
    try:
        import trip_requests
        v = trip_requests.lorry(str(text or ''))
        if v.get('known') and v.get('sized'):
            return f"S:{v.get('tonnes') or 0:g}|{v.get('feet') or 0:g}|{'LL' if v.get('lowLoader') else ''}"
    except Exception:   # noqa: BLE001
        pass
    return ''


def key(text):
    """The vehicle or service as one key: a known lorry by its label (20T 40ft), anything else by its letters."""
    t = str(text or '').strip()
    try:
        import trip_requests
        v = trip_requests.lorry(t)
        if v.get('known') and v.get('sized'):
            return 'V:' + _norm(v.get('label'))
    except Exception:   # noqa: BLE001 — plain text still compares
        pass
    return 'T:' + _norm(t)


# the kind of fee (as quote_aligner.js FAMILIES, the common ones): "Option 1: transportation - normal lorry" and
# "Transportation charges - normal lorry (delivery to door only)" are the same delivery fee
FAMILIES = [('LSF', r'\b(lsf|low\s*sul(ph|f)ur\s+fuel\w*)\b'), ('LSS', r'\b(lss|low\s*sul(ph|f)ur)\b'), ('BUNKER', r'\b(baf|faf|bunker|ebs|fuel\s+surcharge)\b'),
            ('RR', r'\b(rr|rate\s+restoration)\b'), ('CMC', r'\b(cmc|container\s+maintenance)\b'), ('CHANNEL', r'\bchannel\s+maintenance'),
            ('RECOVERY', r'\bcost\s+recovery'), ('BL', r'(\bb\s*/\s*l\b|\bbl\b|bill\s+of\s+lading)'), ('DO', r'(\bd\s*/\s*o\b|delivery\s+order)'),
            ('THC', r'\b(thc|terminal\s+handling)\b'), ('EDI', r'\bedi\b'), ('FUMIGATION', r'fumigat'), ('INSURANCE', r'insurance'),
            ('CUSTOMS', r'\b(customs?|declaration|clearance|forwarding)\b'), ('DOCS', r'\b(doc|docs|documentation|smk)\b'),
            ('FREIGHT', r'(\bo\s*/\s*f\b|\b(ocean|sea)\s+freight\b|^\s*freight\b)'),
            ('TRANSPORT', r'\b(transport\w*|haulage|trucking|delivery|lorry|truck)\b')]


def family(text):
    t = ' ' + str(text or '').lower() + ' '
    return next((k for k, rx in FAMILIES if re.search(rx, t)), '')


def _num(v):
    try:
        x = float(str(v).replace(',', ''))
    except (TypeError, ValueError):
        return None
    return x if x > 0 else None


def _rate(v):
    """A fee's rate — a discount's is below zero (1C87)."""
    try:
        return float(str(v).replace(',', ''))
    except (TypeError, ValueError):
        return None


def diff(old, new, type_k='type', rate_k='rate', unit_k='uom', route=None):
    """Each new rate beside the old rate of the same vehicle (same unit; with `route` a function giving the line's
    route, the same route too); then what the old quotation had that the new one leaves out."""
    old = [x for x in (old or []) if isinstance(x, dict)][:MAX]
    new = [x for x in (new or []) if isinstance(x, dict)][:MAX]
    unit = lambda x: _norm(x.get(unit_k) or 'TRIP')
    rk = (lambda x: _norm(route(x))) if route else (lambda x: '')
    sec = lambda x: _norm(x.get('section'))   # 1C85: a forwarder's fee under its heading (a B/L fee at origin and at destination)
    import quote_loads
    fits = quote_loads.same_size if type_k == 'type' else (lambda a, b: True)       # 1D22: a 40HC's freight is not compared with a 20ft's, nor a 10-tonne lorry with a 40ft trailer
    used, out, pair = set(), [], {}
    for same_sec in (True, False):         # the same words first — under the same heading, then anywhere
        for ni, n in enumerate(new):
            if ni in pair:
                continue
            k, u, r = key(n.get(type_k)), unit(n), rk(n)
            j = next((i for i, o in enumerate(old) if i not in used and key(o.get(type_k)) == k and unit(o) == u and rk(o) == r
                      and (not same_sec or sec(o) == sec(n)) and fits(n, o)), None)
            if j is not None:
                used.add(j)
                pair[ni] = j
    for ni, n in enumerate(new):           # then a lorry of the same size under another name
        z = size(n.get(type_k))
        if ni in pair or not z:
            continue
        j = next((i for i, o in enumerate(old) if i not in used and size(o.get(type_k)) == z and unit(o) == unit(n) and rk(o) == rk(n)), None)
        if j is not None:
            used.add(j)
            pair[ni] = j
    for ni, n in enumerate(new):           # then the same kind of fee in the same unit
        f = family(n.get(type_k))
        if ni in pair or not f:
            continue
        j = next((i for i, o in enumerate(old) if i not in used and family(o.get(type_k)) == f and unit(o) == unit(n) and rk(o) == rk(n) and sec(o) == sec(n) and fits(n, o)), None)
        if j is None:
            j = next((i for i, o in enumerate(old) if i not in used and family(o.get(type_k)) == f and unit(o) == unit(n) and rk(o) == rk(n) and fits(n, o)), None)
        if j is not None:
            used.add(j)
            pair[ni] = j
    # 1D27: a price in another currency says which, and is only compared with one in the same (USD 100 is not "cheaper" than RM 440)
    cu = (lambda x: str(x.get('currency') or 'MYR').upper()) if type_k == 'type' else (lambda x: 'MYR')
    tag = lambda k, x: {} if cu(x) == 'MYR' else {k: cu(x)}
    for ni, n in enumerate(new):
        j = pair.get(ni)
        nv = _num(n.get(rate_k))
        if j is None:
            out.append({'type': str(n.get(type_k) or ''), 'unit': str(n.get(unit_k) or 'TRIP'), 'route': route(n) if route else '',
                        'section': str(n.get('section') or ''), 'old': None, 'new': nv, 'diff': None, 'pct': None, 'dir': 'new', **tag('newCur', n)})
            continue
        ov = _num(old[j].get(rate_k))
        d = round(nv - ov, 2) if nv is not None and ov is not None and cu(old[j]) == cu(n) else None
        pct = round(d / ov * 100, 1) if d is not None and ov else None
        out.append({'type': str(n.get(type_k) or ''), 'unit': str(n.get(unit_k) or 'TRIP'), 'route': route(n) if route else '',
                    'section': str(n.get('section') or ''), 'old': ov, 'new': nv, 'diff': d, 'pct': pct, **tag('oldCur', old[j]), **tag('newCur', n),
                    # no rate on one side (to be advised, at cost …): not up or down — "other"
                    'dir': ('same' if nv is None and ov is None else 'other') if d is None
                    else 'same' if abs(d) < 0.005 else 'up' if d > 0 else 'down'})
    for i, o in enumerate(old):
        if i not in used:
            out.append({'type': str(o.get(type_k) or ''), 'unit': str(o.get(unit_k) or 'TRIP'), 'route': route(o) if route else '',
                        'section': str(o.get('section') or ''), 'old': _num(o.get(rate_k)), 'new': None, 'diff': None, 'pct': None, 'dir': 'gone', **tag('oldCur', o)})
    return out


COUNTED = ('TRIP', 'CONT', 'UNIT', 'SET', 'BL', 'SHPT', 'DAY', 'HOUR', 'LOT', 'TXN')   # units counted in pieces


def _qty(line, cargo, own=False):
    u = str(line.get('uom') or 'TRIP').upper()
    if own and u != '%' and ((_num(line.get('qty')) or 0) > 0 or u in COUNTED):      # 1C87: the quotation itself — as many as it priced ("2 x 40HC"), else one; 1D25: a quantity on a fee per CBM or kg too
        return _num(line.get('qty')) if (_num(line.get('qty')) or 0) > 0 else 1
    cbm, kg = cargo.get('cbm'), cargo.get('kg')
    if u == 'CBM':
        return cbm if cbm else 1
    if u == 'W/M':
        w = max(cbm or 0, (kg or 0) / 1000)
        return round(w, 3) if w > 0 else 1
    if u == 'KG':
        return kg if kg else 1
    if u == 'TON':
        return int(kg / 10 + .5) / 100 if kg else 1          # (1D33: half up, as the browser does)
    if u == 'TRIP':
        import quote_rows      # 1D75: the haulage of several containers, per trip: a trip for each of them
        return max(_num(cargo.get('trips')) or 1, (_num(cargo.get('conts')) or 1) if quote_rows.box_haul(line.get('type')) else 1)
    if u == 'CONT':
        return _num(cargo.get('conts')) or 1
    if u == '%':
        return None
    return 1


def bases(rec, cargo=None, own=True):
    """1C87 · what a percentage can be of: the freight fees counted and all the fees counted (percentages left out)."""
    import quote_kinds
    rec = rec or {}
    c = cargo if cargo is not None else (rec.get('cargo') or {})
    cg = {'cbm': _num(c.get('cbm')), 'kg': _num(c.get('kg')), 'trips': _num(c.get('trips')), 'conts': _num(c.get('conts'))}
    rec = for_cargo(rec, cg)
    out = {'freight': 0.0, 'all': 0.0}
    for l in rec.get('lines') or []:
        if not isinstance(l, dict) or l.get('cond') or l.get('alt') or str(l.get('uom') or '').upper() == '%':
            continue
        r, q = _rate(l.get('rate')), _qty(l, cg, own)
        fx = 1 if (l.get('currency') or 'MYR') == 'MYR' else _num(l.get('fx'))
        if r is None or r == 0 or q is None or fx is None:
            continue
        a = round(r * q * fx, 2) if r < 0 else round(max(r * q * fx, (_num(l.get('min')) or 0) * fx), 2)
        out['all'] += a
        if quote_kinds.kind(l, rec) == 'freight':
            out['freight'] += a
    return {k: round(v, 2) for k, v in out.items()}


# 1D33 · a price for each weight ("Air Freight — -45kg", "— +45kg", "— +100kg"): the one the cargo falls in is charged (as quote_record_calc.js forCargo)
_STEP = re.compile(r'\s*(?:[—–:(]|\s-\s|\s(?=[-+<>≥≤]))\s*(?:(-|<|≤|below|under|less\s+than|up\s*to)|(\+|>|≥|above|over|more\s+than|from|min\.?))?\s*(\d[\d,]*(?:\.\d+)?)\s*(kgs?|k|cbm|m3|tonnes?|tons?|mt)?\s*'
                   r'(?:(?:-|–|to)\s*(\d[\d,]*(?:\.\d+)?)\s*)?(kgs?|k|cbm|m3|tonnes?|tons?|mt)?\s*(?:\+|&\s*above|and\s+above|up)?\s*\)?\s*$', re.I)


def _step(l):
    if not isinstance(l, dict) or l.get('cond') or str(l.get('uom') or '').upper() not in ('KG', 'CBM', 'TON', 'W/M') or not (_rate(l.get('rate')) or 0) > 0:
        return None
    t = str(l.get('type') or '')
    m = _STEP.search(t)
    if not m or not (m.group(4) or m.group(6)) or not t[:m.start()].strip():
        return None
    u = (m.group(4) or m.group(6)).lower()
    by = 1 if u.startswith('k') else 0 if re.match('cbm|m3', u) else 1000
    v, w = float(m.group(3).replace(',', '')), float(m.group(5).replace(',', '')) if m.group(5) else None
    return {'key': (str(l.get('section') or '').strip().lower(), t[:m.start()].strip().lower(), not by), 'vol': not by, 'l': l,
            'lo': (0 if m.group(1) else v) * (by or 1), 'hi': (v if m.group(1) else w if w is not None else float('inf')) * (by or 1),
            'over': bool(re.match('>|above|over|more', m.group(2) or '', re.I))}


def for_cargo(rec, cargo):
    lines, groups = (rec or {}).get('lines') or [], {}
    for i, l in enumerate(lines):
        s = _step(l)
        if s:
            groups.setdefault(s['key'], []).append(dict(s, i=i))
    put = {}
    for g in groups.values():
        w = _num((cargo or {}).get('cbm' if g[0]['vol'] else 'kg'))
        if len(g) < 2 or not w or sum(1 for x in g if not x['l'].get('alt')) != 1 or any((_num(x['l'].get('qty')) or 0) > 0 for x in g):
            continue
        by = sorted(g, key=lambda x: x['lo'])
        fits = [x for x in by if (x['lo'] < w or x['lo'] == w and not (x['over'] and any(y['hi'] == w for y in by)))
                and (w < x['hi'] or w == x['hi'] and not any(y['lo'] == w and not y['over'] for y in by))]
        on = fits[-1] if fits else by[0] if w < by[0]['lo'] else [x for x in by if x['lo'] <= w][-1]
        if on['l'].get('alt'):
            put.update({x['i']: x is on for x in g})
    if not put:
        return rec
    return dict(rec, lines=[dict(l, alt=not put[i]) if i in put else l for i, l in enumerate(lines)])


def sst_rate(rec):
    """1D41 · the SST of the fees marked, in per cent of them. A supplier may charge it on a part of the price only ("6 % on the FOB cost at
    RM 35 per RT" of a rate of RM 810): sstShare is that part, so that another quantity and another load are right as well."""
    share = _num((rec or {}).get('sstShare'))
    return (_num((rec or {}).get('sstPercent')) or 0) * (share if share and 0 < share < 1 else 1)


def estimate(rec, cargo=None, own=True):
    """1C85 · what a quotation comes to for a cargo (as quote_record_calc.js): rate × units × exchange rate, at least the
    minimum; fees only if incurred / at cost / to be advised / included and alternatives are not counted; SST on the
    fees marked. 1C87: own — the quotation's own quantities ("2 x 40HC") count; a percentage ("BAF 12% of the ocean
    freight") is of the freight fees counted, or of all of them."""
    import quote_kinds
    rec = rec or {}
    c = cargo if cargo is not None else (rec.get('cargo') or {})
    cargo = {'cbm': _num(c.get('cbm')), 'kg': _num(c.get('kg')), 'trips': _num(c.get('trips')), 'conts': _num(c.get('conts'))}
    rec = for_cargo(rec, cargo)
    pct = sst_rate(rec)
    rows = []
    for l in rec.get('lines') or []:
        if not isinstance(l, dict) or l.get('cond') or l.get('alt'):
            continue
        r, q = _rate(l.get('rate')), _qty(l, cargo, own)
        if r is None or r == 0:
            continue
        if str(l.get('uom') or '').upper() == '%':
            rows.append([l, None])
            continue
        if q is None:
            continue
        fx = 1 if (l.get('currency') or 'MYR') == 'MYR' else _num(l.get('fx'))
        if fx is None:
            continue
        rows.append([l, round(r * q * fx, 2) if r < 0 else round(max(r * q * fx, (_num(l.get('min')) or 0) * fx), 2)])   # a discount: no minimum
    for row in rows:
        l = row[0]
        if row[1] is not None:
            continue
        on = l.get('pctOf') if l.get('pctOf') in ('all', 'value') else 'freight'
        if on == 'value':
            continue
        base = sum(a for x, a in rows if a is not None and x is not l and str(x.get('uom') or '').upper() != '%'
                   and (on == 'all' or quote_kinds.kind(x, rec) == 'freight'))
        if base > 0:
            row[1] = round(_rate(l.get('rate')) / 100 * base, 2)   # 1C93: a minus percentage (a discount) — _num() gave None and the reading stopped
    fees = sst = 0.0
    for l, a in rows:
        if a is None:
            continue
        fees += a
        if l.get('sst'):
            sst += a * pct / 100
    return {'fees': round(fees, 2), 'sst': round(sst, 2), 'total': round(fees + sst, 2)}


def no_fx(rec):
    """1D27 · a price in another currency without what 1 of it is in RM: the quotation has no total (as quote_record_calc.js noFx)."""
    return any(isinstance(l, dict) and (l.get('currency') or 'MYR') != 'MYR' and _rate(l.get('rate')) and not _num(l.get('fx')) and not l.get('cond') and not l.get('alt')
               and str(l.get('uom') or '').upper() != '%' for l in (rec or {}).get('lines') or [])


def _total(rec, cargo):
    return None if no_fx(rec) else estimate(rec, cargo)['total']


def totals(old, new, cargo=None):
    """1D22 · what a quotation came to and what the new one comes to, for the same cargo: load by load (a 40HC with a 40HC).
    [{load, was, now}] — a load that only one of them has a price for has None on the other side; [] when neither has a total."""
    import quote_loads
    a, b = quote_loads.route_loads([old, new])
    out, same = [], {x: y for y, x in quote_loads.partners(old, new).items()}      # 1D52: "20ft 40T" then, "20ft" now
    for k in a + [x for x in b if x not in a and x not in same.values()]:
        t = [_total(quote_loads.for_load(r, q), cargo) if q in have else None for r, have, q in ((old, a, k), (new, b, same.get(k, k)))]
        if t[0] or t[1]:
            out.append({'load': k, 'was': t[0], 'now': t[1]})
    # neither says the same thing (a lorry then, a container now): the whole quotation, before and after
    if out and not any(x['was'] is not None and x['now'] is not None for x in out):
        return [{'load': '', 'was': _total(old, cargo), 'now': _total(new, cargo)}]
    return out


def summary(changes):
    c = {k: sum(1 for x in changes if x['dir'] == k) for k in ('up', 'down', 'same', 'new', 'gone', 'other')}
    pcts = [x['pct'] for x in changes if x['pct'] is not None]
    c['avgPct'] = round(sum(pcts) / len(pcts), 1) if pcts else None
    parts = [f"{c['up']} up" if c['up'] else '', f"{c['down']} down" if c['down'] else '', f"{c['same']} unchanged" if c['same'] else '',
             f"{c['new']} new" if c['new'] else '', f"{c['gone']} left out" if c['gone'] else '', f"{c['other']} changed terms" if c['other'] else '']
    c['text'] = ', '.join(p for p in parts if p) + (f" · average {'+' if c['avgPct'] > 0 else ''}{c['avgPct']} %" if c['avgPct'] else '')
    return c


def _rm(v, cur='RM'):
    return '—' if v is None else f'{cur} {v:,.2f}'


def lines_text(changes, cur='RM', limit=12):
    out = []
    for x in changes[:limit]:
        co, cn = x.get('oldCur') or cur, x.get('newCur') or cur
        sec = x.get('section') or ''
        name = x['type'] + (f" ({x['route']})" if x.get('route') else '') + (f" [{sec}]" if sec and _norm(sec) != _norm(x['type']) else '') + f" / {str(x['unit']).lower()}"
        if x['dir'] == 'new':
            out.append(f"{name}: new — {_rm(x['new'], cn)}")
        elif x['dir'] == 'gone':
            out.append(f"{name}: left out (was {_rm(x['old'], co)})")
        elif x['dir'] == 'other':
            out.append(f"{name}: {_rm(x['old'], co) if x['old'] is not None else 'no rate'} → {_rm(x['new'], cn) if x['new'] is not None else 'no rate'}")
        elif x['dir'] == 'same':
            out.append(f"{name}: {_rm(x['new'], cn) if x['new'] is not None else 'no fixed rate'} (unchanged)")
        else:
            out.append(f"{name}: {_rm(x['old'], co)} → {_rm(x['new'], cn)} ({'+' if (x['pct'] or 0) > 0 else ''}{x['pct']} %)")
    if len(changes) > limit:
        out.append(f'… and {len(changes) - limit} more')
    return out
