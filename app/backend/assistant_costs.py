"""1C99 · Questions about money, answered by the system itself: a project, a period, a supplier, a fee and its price.

Reads the question into project / supplier / period / fee / route / equipment (only names that are in the records), then
adds up the ACTUAL fee lines or lays out the past prices by billing unit. NET is before SST. Quoted prices are never
added up and always shown apart from invoiced ones. A question it cannot place returns None (the older engine tries)."""
import re
import statistics

import ai_tools
import fee_map
import job_numbers
from ai_tools import _date, _norm, _num
from assistant_local import NO_ACCESS, _out, _span, cell, day, plural, rm, table

_GENERIC = set('sdn bhd pte ltd m logistics logistic freight services service trading group marketing management express line specialists specialist packing solid the and co company transport malaysia international global'.split())
_MONEY = re.compile(r'\b(cost|costs|costing|spend|spent|spending|paid|pay|pays|payment|price|prices|priced|rate|rates|how much|total|expensive|expense|expenses|fee|fees|charge|charges|charged|amount|amounts|rm|cheap|cheapest|cheaper|lowest|'
                    r'average|avg|usual|normal|normally|trend|breakdown|history|invoiced|bill|billed|quoted)\b')
_PRICE = re.compile(r'\b(price|prices|rate|rates|normal|normally|usual|usually|average|avg|history|before|last time|previous(?:ly)?|past|cheap|cheapest|cheaper|lowest|expensive|reasonable|fair|too high|high|quoted|how much (?:is|are|does|do|was|for)|market)\b')
_RANK = re.compile(r'\b(which|what|top|highest|biggest|largest|most|list|rank|ranking|by)\b.{0,30}\b(projects?|suppliers?|vendors?|hauliers?|fees?|routes?|stages?|shipments?)\b')
_TOP = re.compile(r'\b(most|top|highest|biggest|largest|rank\w*|expensive|by (?:spend|cost|amount|supplier|project|fee|route|stage))\b')
_TREND = re.compile(r'\b(trend|monthly|month by month|per month|by month|each month|every month|over time)\b')


def _way(origin, dest):
    return ' '.join(x for x in ('from ' + origin.title() if origin else '', 'to ' + dest.title() if dest else '') if x)


def _base(r):
    """The project number without what a shipment adds to it."""
    name = ai_tools._project_of(r)
    m = re.match(r'[A-Z]{2}\d{3,5}[A-Z]?(?![A-Z0-9])', name.upper())
    return m.group(0) if m else name


def _records(ctx):
    return [r for r in ctx.fee_records() if not r.get('_archived') and str(r.get('basis') or 'ACTUAL').upper() != 'QUOTED']


_ID = re.compile(r'(?<![\w/-])((?:[a-z]{2})\s?-?\s?\d{3,5}[a-z]?)\b')   # 1D21: not the end of a longer number (INV-EX-004)


def _project(t, records, ctx):
    """(the project as recorded, all matching names) · ('', [asked]) when a number is asked for that nobody has."""
    known = {}
    for r in records:
        for k in ('projectNo', 'shipment'):
            m = re.match(r'([A-Z]{2}\d{3,5}[A-Z]?)', str(r.get(k) or '').upper().replace(' ', ''))
            if m:
                known.setdefault(m.group(1), 0)
                known[m.group(1)] += 1
    asked = [re.sub(r'[\s-]', '', x).upper() for x in _ID.findall(t) if not re.match(r'(?:wo|dl|iv|to|in|of|is|at|on|or|rm|no|hc|gp)\s?-?\s?\d', x)]
    for a in asked:
        if a in known:
            return a, [a]
        near = [k for k in known if k.startswith(a) or a.startswith(k)]
        if near:
            return min(near, key=len), near
    return ('', asked) if asked else (None, [])


def _suppliers(t, ctx, records):
    """Supplier names of the records that the question names: [(short, full)]."""
    names = {}
    for r in records:
        s = str(r.get('supplier') or '').strip()
        if s:
            names.setdefault(s, set()).update(x for x in (s, str(r.get('supplierFull') or '').strip()) if x)
    words = ' ' + _norm(t) + ' '
    plain = lambda n: [x for x in _norm(n).split() if x not in ('sdn', 'bhd', 'pte', 'ltd', 'm')]
    # 1D21: a supplier named in full is that one; "Haulier 07 Example" gave four suppliers, all that begin with "Haulier"
    rest = words
    for full in sorted({' '.join(plain(n)) for a in names.values() for n in a} - {''}, key=len, reverse=True):
        if ' %s ' % full in words:
            rest = rest.replace(' %s ' % full, '  ')
    out = []
    for short, alls in names.items():
        hit = 0
        for n in alls:
            w = plain(n)
            if not w:
                continue
            full = ' '.join(w)
            first = w[0]
            if ' %s ' % full in words:
                hit = max(hit, 100 + len(full))
            elif len(first) >= 2 and first not in _GENERIC and ' %s ' % first in rest and (len(first) >= 3 or n == short):
                hit = max(hit, len(first))
        if hit:
            out.append((hit, short, max(alls, key=len)))
    out.sort(reverse=True)
    return [(s, f) for _, s, f in out[:4]]


_CUT = r'(?=\s+(?:for|in|on|by|with|using|this|last|per|before|cost|price|rate|history|during|since|and|is|was|normal|usually|please|pls)\b|\s+\d|[?.,!]|$)'


# a state or a country stands for its ports and towns
_REGION = {'SABAH': ('KOTA KINABALU', 'SANDAKAN', 'TAWAU', 'LAHAD DATU', 'KUNAK', 'SEMPORNA', 'KUDAT', 'KENINGAU'), 'SARAWAK': ('KUCHING', 'SIBU', 'BINTULU', 'MIRI', 'LIMBANG', 'SAMALAJU', 'MUKAH'),
           'INDONESIA': ('JAKARTA', 'SURABAYA', 'BELAWAN', 'MEDAN', 'DUMAI', 'PONTIANAK', 'BALIKPAPAN', 'BATAM', 'SAMARINDA', 'PALEMBANG', 'SEMARANG', 'BANJARMASIN', 'MAKASSAR', 'PEKANBARU', 'PT')}


def place_hit(want, value):
    import cost_history
    if not want:
        return True
    if cost_history.place_score(want, value or '') >= .75:
        return True
    towns = _REGION.get(want.strip().upper())
    return bool(towns) and bool(re.search(r'\b(?:%s)\b' % '|'.join(towns), str(value or '').upper()))


def _places(ctx, records):
    seen = {str(r.get(k) or '') for r in records for k in ('origin', 'dest')}
    seen |= {str(e.get(k) or '') for e in ctx.history_entries() for k in ('origin', 'dest')}
    return [x for x in seen if x]


def _known_place(name, places):
    name = re.sub(r'^(?:the|our|port of)\s+', '', name.strip())
    if len(name) < 3 or re.fullmatch(r'(?:site|date|supplier|project|the|port|customer|month|year|factory|job|quotation|invoice)s?', name):
        return ''
    import cost_history
    s, w, st = cost_history.place_keys(name)
    if not (s or w or st):
        return ''
    return name if any(place_hit(name, v) for v in places) else ''


_NOT_PLACE = set('transport transportation lorry trailer truck haulage delivery freight charge charges cost price rate rates fee fees site port factory warehouse yard door store total customer supplier shipment container cargo'.split())
_SHORT = {'jb': 'johor bahru', 'kl': 'kuala lumpur', 'kk': 'kota kinabalu', 'pj': 'petaling jaya'}


def _route(t, places):
    """(from, to, asked words that no record has)"""
    # 1D21: "from jb to penang" was read as one place called "jb to penang"; "jb to penang" without "from" had no start
    t = re.sub(r'\b(%s)\b' % '|'.join(_SHORT), lambda m: _SHORT[m.group(1)], t)
    m = re.search(r'\bfrom\s+([a-z][a-z .\'-]{2,30}?)\s+(?:to|->|→)\s+([a-z][a-z .\'-]{2,30}?)' + _CUT, t) or re.search(r'\b([a-z][a-z.\'-]{3,20}(?: [a-z.\'-]{3,20})?)\s*(?:→|->|-to-)\s*([a-z][a-z .\'-]{2,30}?)' + _CUT, t)
    if m:
        a, b = _known_place(m.group(1), places), _known_place(m.group(2), places)
        return a, b, [x for x, y in ((m.group(1), a), (m.group(2), b)) if not y]
    miss = []
    to = re.search(r'\bto\s+(?:the\s+)?([a-z][a-z .\'-]{2,24}?)' + _CUT, t)
    frm = re.search(r'\bfrom\s+(?:the\s+)?([a-z][a-z .\'-]{2,24}?)' + _CUT, t)
    a = _known_place(frm.group(1), places) if frm else ''
    b = _known_place(to.group(1), places) if to else ''
    if b and not a and not frm:
        before = re.findall(r"[a-z][a-z.'-]+", t[:to.start()])
        for n in (3, 2, 1):
            x = ' '.join(before[-n:])
            if len(before) >= n and len(x) > 3 and x not in _NOT_PLACE and any(re.search(r'(?<![a-z])%s(?![a-z])' % re.escape(x), v.lower()) for v in places) and _known_place(x, places):
                a = x
                break
    if to and not b and not re.search(r'\bto\s+(?:be|do|pay|send|get|check|know|date|a|an|compare|use|see|find|the (?:supplier|manager|site|port))\b', t):
        miss.append(to.group(1))
    return a, b, miss


def _fee(t):
    """The fee the question is about: (types, name). The words of the question itself are taken away first."""
    q = re.sub(r'\b(sst|gst|tax|total|cost|price|deliver(?:y|ed) (?:order )?date)\b', ' ', t)
    types = [x for x in fee_map.classify(q).types if x not in ('VAT', 'TAX')]
    return types, (fee_map.LABEL.get(types[0], types[0].replace('_', ' ').capitalize()) if types else '')


def _is(r, types):
    return bool(set(fee_map.classify(r.get('displayDescription') or r.get('description') or '').types) & set(types))


def _filter(records, project=None, supplier=None, period=None, types=(), origin='', dest='', equipment=()):
    import cost_history
    out = []
    for r in records:
        if project and not ai_tools._project_hit(project, r.get('projectNo'), r.get('shipment'), r.get('legacyShipment')):
            continue
        if supplier and str(r.get('supplier') or '') != supplier:
            continue
        if period and not ai_tools._in_range(_date(r.get('invoiceDate')), period[0], period[1]):
            continue
        if types and not _is(r, types):
            # land-transport lines are described by their route, the service says what they are
            if not ('TRANSPORT' in types and str(r.get('code') or '')[:3] in ('02B', '02D', '07D')):
                continue
        if not place_hit(origin, r.get('origin')):
            continue
        if not place_hit(dest, r.get('dest')):
            continue
        if equipment and not (set(equipment) <= (cost_history.equipment_set(r.get('container')) | cost_history.equipment_set(r.get('equipmentDisplay')) | cost_history.equipment_set(r.get('description')))):
            continue
        out.append(r)
    return out


def _sum(rows):
    return round(sum(_num(r.get('netRM')) or 0 for r in rows), 2), round(sum(_num(r.get('sstRM')) or 0 for r in rows), 2)


def _groups(rows, key, top=6):
    return [g for g in ai_tools._group(rows, key, top=top)]


def _group_table(rows, key, name, top=6):
    total = _sum(rows)[0] or 1
    g = _groups(rows, key, top)
    return table([name, '>Lines', '>NET', '>Share'], [[cell(x['name'], 48), x['lines'], rm(x['netRM']), '%d%%' % round(100 * x['netRM'] / total)] for x in g])


def _stage(r):
    return ' '.join(x for x in (str(r.get('code') or ''), str(r.get('service') or '')) if x)


def _supplier(r):
    return str(r.get('supplier') or '') or 'Not recorded'


def _dates(rows):
    d = sorted(_date(r.get('invoiceDate')) for r in rows if _date(r.get('invoiceDate')))
    return '' if not d else day(d[0]) if d[0] == d[-1] else '%s – %s' % (day(d[0]), day(d[-1]))


def _brief(rows, n=5):
    big = sorted(rows, key=lambda r: -(_num(r.get('netRM')) or 0))[:n]
    b = [ai_tools._fee_row(r) for r in big]
    return b, table(['Fee', 'Supplier', 'Project', 'Date', '>NET'], [[cell(x['fee'], 52), cell(x['supplier'], 20), cell(x['project'], 18), day(x['date']), rm(x['netRM'])] for x in b]) + '\n\n' + ' '.join('[%s]' % x['ref'] for x in b)


def _missing(rows):
    n = sum(1 for r in rows if _num(r.get('netRM')) is None)
    return '\n\n%s without an amount %s not in the total.' % (plural(n, 'line'), 'is' if n == 1 else 'are') if n else ''


def _project_answer(ctx, name, rows, t):
    net, sst = _sum(rows)
    text = '**%s** cost **%s** NET (+ SST %s = %s) on %s from %s.' % (name, rm(net), rm(sst), rm(net + sst), plural(len(rows), 'invoiced fee line'), plural(len({_supplier(r) for r in rows}), 'supplier'))
    if _dates(rows):
        text += ' Invoices dated %s.' % _dates(rows)
    names = sorted({ai_tools._project_of(r) for r in rows})
    if len(names) > 1:
        text += '\n\nIt adds up these shipments: %s.' % ', '.join(cell(x, 30) for x in names[:8])
    text += '\n\n**Where the money went**\n\n' + _group_table(rows, _stage, 'Stage', 8)
    text += '\n\n**By supplier**\n\n' + _group_table(rows, _supplier, 'Supplier')
    objs, big = _brief(rows)
    text += '\n\n**The biggest fees**\n\n' + big + _missing(rows)
    more = _elsewhere(ctx, name)
    if more:
        text += '\n\n' + more[0]
        objs = objs + more[1]
    return _out('Project ' + name, text, objs, ['Jobs for %s' % name, 'Show the packing list of %s' % name if ctx.can('packing') else '', 'Which project cost the most?'], len(rows), 'cost')


def _elsewhere(ctx, project):
    """The jobs, checked invoices and packing lists of a project."""
    parts, objs = [], []
    for module, tool, args, key, one in (('quotation', 'search_quotations', {'project': project, 'limit': 4}, 'quotations', 'job'), ('verification', 'search_invoice_reviews', {'project': project, 'limit': 4}, 'reviews', 'checked invoice'),
                                         ('packing', 'search_packing_lists', {'query': project, 'limit': 3}, 'packingLists', 'packing list')):
        if not ctx.can(module):
            continue
        try:
            r = job_numbers.tree(ai_tools.BY_NAME[tool]['fn'](ctx, args))
        except Exception:  # noqa: BLE001
            continue
        if r.get('count'):
            parts.append('%s %s' % (plural(r['count'], one), ' '.join('[%s]' % x['ref'] for x in r[key])))
            objs += r[key]
    return ('Also in the system: ' + ' · '.join(parts), objs) if parts else None


# ── what a fee usually costs ─────────────────────────────────────────────────────────────────────
_UNIT = {'CONTAINER': 'per container', 'VOLUME': 'per CBM / W/M', 'WEIGHT': 'by weight', 'TRIP': 'per trip', 'TIME': 'per day / hour', 'LUMP': 'lump sum / set', '': 'unit not written'}


def _price_answer(ctx, t, types, name, supplier, origin, dest, equipment, miss):
    import cost_history
    entries = [e for e in ctx.history_entries() if e.get('unitRate') is not None]
    keep = []
    for e in entries:
        ty = set(fee_map.classify(e['feeText']).types)
        if not (ty & set(types)) and not ('TRANSPORT' in types and not ty and e.get('equipment') and cost_history.uom_class(e.get('uom')) == 'TRIP'):
            continue
        if supplier and not (supplier[0] == e.get('supplierShort') or cost_history.supplier_name_matches(supplier[1], e.get('supplier') or '')):
            continue
        keep.append(e)
    eq = {x for x in equipment}
    steps = [('route', origin or dest), ('equipment', eq)]
    dropped = []

    def fits(e, use):
        if 'route' in use and not (place_hit(origin, e['origin']) and place_hit(dest, e['dest'])):
            return False
        return not ('equipment' in use and eq and not eq <= set(e['equipment']))
    use = [k for k, on in steps if on]
    rows = [e for e in keep if fits(e, use)]
    while not rows and use:
        dropped.append(use.pop())
        rows = [e for e in keep if fits(e, use)]
    what = ' · '.join(x for x in (name, ' '.join(sorted(eq)) if eq and 'equipment' not in dropped else '', _way(origin, dest) if 'route' not in dropped else '', supplier[0] if supplier else '') if x)
    if not rows:
        if not keep and supplier:
            return _out('No past price', 'No recorded price of **%s** from %s. Ask without the supplier to see the others.' % (name, supplier[0]), followups=['%s price history' % name], intent='price')
        return None
    groups = {}
    split_eq = not eq and any(x in types for x in ('TRANSPORT', 'THC', 'OCEAN_FREIGHT', 'HAULAGE'))
    for e in rows:
        u = cost_history.uom_class(e.get('uom'))
        size = '/'.join(sorted(x for x in e['equipment'] if re.match(r'\d', x)))[:14] if split_eq else ''
        groups.setdefault((u, size), []).append(e)
    body = []
    order = sorted(groups.items(), key=lambda kv: (-sum(1 for e in kv[1] if e['basis'] == 'ACTUAL'), -len(kv[1])))
    for (u, size), es in order[:9]:
        act = [e['unitRate'] for e in es if e['basis'] == 'ACTUAL']
        quo = [e['unitRate'] for e in es if e['basis'] != 'ACTUAL']
        last = max(es, key=lambda e: (e.get('date') or '', e['basis'] == 'ACTUAL'))
        rng = lambda v: '—' if not v else num2(v[0]) if min(v) == max(v) else '%s (%s – %s)' % (num2(statistics.median(v)), num2(min(v)), num2(max(v)))
        body.append([_UNIT[u] + (' · ' + size if size else ''), rng(act), rng(quo), '%d / %d' % (len(act), len(quo)), '%s · %s%s' % (rm(last['unitRate']), cell(last.get('supplierShort') or last.get('supplier'), 18), ' · ' + day(last['date']) if day(last.get('date')) else '')])
    text = '**%s** — past prices per billing unit, middle price (lowest – highest):\n\n' % what
    text += table(['Unit', '>Invoiced (RM)', '>Quoted (RM)', '>Records', 'Latest'], body)
    if dropped:
        text += '\n\nNothing is recorded for %s, so this is %s.' % (' and '.join({'route': 'this fee ' + _way(origin, dest), 'equipment': ' / '.join(sorted(eq))}[x] for x in dropped), 'for every route' if 'route' in dropped else 'for every size')
    if miss:
        text += '\n\nThe records have no place called “%s”.' % cell(miss[0], 30)
    m = re.search(r'\brm\s*([\d,]+(?:\.\d+)?)|\b([\d,]{3,}(?:\.\d+)?)\b(?!\s*(?:kg|km|t\b|ton|cbm|gp|hc|ft))', t)
    if m and re.search(r'\b(normal|reasonable|fair|high|expensive|ok|okay|cheap|good|too)\b', t):
        v = float((m.group(1) or m.group(2)).replace(',', ''))
        notes = []
        for (u, size), es in order[:9]:
            pool = [e['unitRate'] for e in es]
            if len(pool) >= 3:
                lo, hi, mid = min(pool), max(pool), statistics.median(pool)
                notes.append('- %s: %s — %s' % (_UNIT[u] + (' · ' + size if size else ''), 'below everything recorded' if v < lo else 'above everything recorded' if v > hi else ('the middle price' if mid and abs(v - mid) / mid < .005 else '%d%% %s the middle price' % (round(abs(v - mid) / mid * 100) if mid else 0, 'above' if v >= mid else 'below')), 'from %d records' % len(pool)))
        if notes:
            text += '\n\n**%s against these prices** — look at the unit you were quoted in:\n\n' % rm(v) + '\n'.join(notes[:6])
    if re.search(r'\b(cheap\w*|lowest|which supplier|compare)\b', t) and not supplier:
        best = _by_supplier(order)
        if best:
            text += '\n\n**By supplier, %s**\n\n' % best[0] + best[1]
    text += '\n\nPrices are NET. Different routes, sizes and scopes are not the same service — compare like with like.'
    return _out('Price · ' + what, text, followups=['Which supplier is cheapest for %s?' % name, 'How much did we pay for %s this year?' % name], count=len(rows), intent='price')


def num2(v):
    return format(round(v, 2), ',.2f')


def _by_supplier(order):
    """The suppliers side by side in the unit that most of them use."""
    import cost_history
    best = None
    for (u, size), es in order:
        who = {}
        for e in es:
            name = e.get('supplierShort') or e.get('supplier') or 'Not recorded'
            same = next((k for k in who if k.split()[:1] == name.split()[:1] or cost_history.supplier_name_matches(k, name) or cost_history.supplier_name_matches(name, k)), name)
            who.setdefault(same, []).append(e['unitRate'])
        if len(who) > 1 and (best is None or len(who) > len(best[2])):
            best = (u, size, who)
    if not best:
        return None
    rows = sorted(best[2].items(), key=lambda kv: statistics.median(kv[1]))
    return _UNIT[best[0]] + (' · ' + best[1] if best[1] else ''), table(['Supplier', '>Records', '>Middle price', '>Lowest', '>Highest'],
                                                                        [[cell(k, 34), len(v), rm(statistics.median(v)), rm(min(v)), rm(max(v))] for k, v in rows[:10]])


def stands_out(ctx, t):
    records = _records(ctx)
    span = _span(t)
    rows = _filter(records, period=span)
    if not rows:
        return None
    net, sst = _sum(rows)
    months = [m for m in ai_tools._by_month(rows) if re.match(r'\d', m['month'])]
    top = lambda key: next((g for g in _groups(rows, key, 1) if not g['name'].startswith('(')), None)
    pct = lambda g: '%s — %s, %d%% of the total' % (cell(g['name'], 50), rm(g['netRM']), round(100 * g['netRM'] / (net or 1)))
    lines = ['- **%s** NET on %s, invoices dated %s' % (rm(net), plural(len(rows), 'fee line'), _dates(rows) or 'unknown')]
    for lab, key in (('Biggest project', _base), ('Biggest supplier', _supplier), ('Biggest kind of fee', _stage)):
        g = top(key)
        if g:
            lines.append('- %s: %s' % (lab, pct(g)))
    if len(months) > 1:
        hi = max(months, key=lambda m: m['netRM'])
        lines.append('- Highest month: %s — %s; an average month is %s' % (hi['month'], rm(hi['netRM']), rm(sum(m['netRM'] for m in months) / len(months))))
    objs, big = _brief(rows, 5)
    return _out('What stands out', '**What stands out%s**\n\n%s\n\n**The five biggest fees**\n\n%s%s' % (' · ' + span[2] if span else '', '\n'.join(lines), big, _missing(rows)), objs, ['Monthly cost trend', 'Which project cost the most?'], len(rows), 'cost')


# ── the way in ───────────────────────────────────────────────────────────────────────────────────
def answer(ctx, t):
    """t: the tidied question. None when it is not a money question this can place."""
    money = _MONEY.search(t)
    if re.search(r'\bper km\b|\bmissing amounts?\b|\bevidence\b|\binvoice date', t):
        return None                                      # the older engine has its own answers for these
    if not ctx.can('journey'):
        return _out('Costs', NO_ACCESS % 'Journey', intent='access') if money and not re.search(r'\bjobs?\b|\bquotations?\b|\bwork order', t) else None
    records = _records(ctx)
    if not records:
        return None
    project, asked = _project(t, records, ctx)
    sup = _suppliers(t, ctx, records)
    if project == '':
        more = _elsewhere(ctx, asked[0])
        if more:
            return _out(asked[0], 'No invoice is recorded for **%s** yet, so there is no cost to show.\n\n%s' % (asked[0], more[0]), more[1], ['Jobs for %s' % asked[0]], len(more[1]), 'cost')
        import difflib
        near = difflib.get_close_matches(asked[0], sorted({re.sub(r'[^A-Z0-9].*', '', ai_tools._project_of(r).upper()) for r in records}), n=3, cutoff=.7)
        return _out('Not found', '**%s** is not in the records.%s' % (cell(asked[0]), ' Did you mean %s?' % ', '.join(near) if near else ' Check the number, or ask for the latest jobs.'), followups=['Total cost of %s' % x for x in near], intent='cost')
    span = _span(t)
    said = t                                             # a supplier called "… Freight" does not make it a freight question
    for _, full in sup:
        w = [x for x in _norm(full).split() if x not in ('sdn', 'bhd', 'pte', 'ltd', 'm')]
        said = re.sub(r'\b%s\b' % re.escape(w[0]) + ''.join(r'(?:\W+%s\b)?' % re.escape(x) for x in w[1:]), ' ', said) if w else said
    types, fee = _fee(said)
    import cost_history
    eq = cost_history.equipment_set(t)
    rest = re.sub(r'\b(?:thc|b/l)\b', ' ', t)
    places = _places(ctx, records)
    if not types and re.search(r'\bper (?:container|cbm|trip|tonne|ton|kg)\b', t):
        return _out('Which fee?', 'Name the fee and I can show its price by unit — for example “ocean freight per CBM”, “THC 40HC” or “haulage per trip”.', followups=['THC 40HC price history', 'Haulage price history'], intent='price')
    if not types and money and re.search(r'\b(?:ship|shipping|shipped|by sea|sea|vessel)\b', t):
        types, fee = ['OCEAN_FREIGHT'], fee_map.LABEL['OCEAN_FREIGHT']
    origin, dest, miss = _route(rest, places)
    if not dest and not origin:
        # a place named without from / to
        for w in re.findall(r'[a-z][a-z\'-]{3,}(?: [a-z][a-z\'-]{3,})?', re.sub(r'\b(from|to|for|the|in|at|and|how|much|is|are|what|cost|price|rate|fee|fees|charge|charges|lorry|transport|freight|ocean|total|history|average|supplier|suppliers|normal|normally|usual|too|very|high|low|higher|lower|expensive|cheap|cheapest|lowest|highest|way|ship|shipping|send|reasonable|fair|okay|good|haulage|spend|spent|this|last|month|year|project|projects|most|which|all|list|show|tell|about|compare)\b', '  ', rest)):
            for p in [w] + w.split():
                if _known_place(p, places) and not any(p in _norm(f) for _, f in sup):
                    dest = p
                    break
            if dest:
                break
    topic = project or sup or types or dest or origin
    if re.search(r'\bmost\b.{0,20}\b(?:money|spent)\b.{0,24}\b(?:journey|stage|where)\b|\bwhere\b.{0,20}\bmost\b.{0,12}\b(?:money|spent|cost)\b', t):
        t += ' top stages'
    ranks = bool((_RANK.search(t) and _TOP.search(t)) or re.search(r'\btop \d+\b', t))
    if not (money or ranks or project or (types and (eq or dest)) or len(sup) > 1 or ((dest or sup) and len(t.split()) <= 4)):
        return None
    if miss and not (dest or origin or project or sup) and types:
        pass                                             # said in the price answer
    rows = _filter(records, project, sup[0][0] if len(sup) == 1 else None, span, types, origin, dest, eq if types else ())
    # which supplier / project / fee cost the most
    if ranks:
        what = re.search(r'\b(projects?|shipments?|suppliers?|vendors?|hauliers?|fees?|routes?|stages?)\b', t)
        k = (what.group(1).rstrip('s') if what else 'project')
        n = re.search(r'\b(?:top|first)\s+(\d{1,2})\b', t)
        key, title = {'project': (_base, 'Project'), 'shipment': (_base, 'Project'), 'supplier': (_supplier, 'Supplier'), 'vendor': (_supplier, 'Supplier'), 'haulier': (_supplier, 'Supplier'),
                      'fee': (lambda r: _stage(r), 'Kind of fee'), 'stage': (_stage, 'Stage'), 'route': (lambda r: '%s → %s' % (r.get('origin') or '?', r.get('dest') or '?'), 'Route')}[k]
        if not rows:
            return _out('Costs', 'No fee is recorded for that%s.' % (' in ' + span[2] if span else ''), intent='cost')
        net, _ = _sum(rows)
        note = '\n\nThis ranks what was spent, not who is cheap: a supplier with more shipments is higher.' if title == 'Supplier' else ''
        return _out('Ranking', '**%s by cost**%s — %s NET in all:\n\n%s%s' % (title, ' · ' + span[2] if span else '', rm(net), _group_table(rows, key, title, int(n.group(1)) if n else 10), note), followups=['Monthly cost trend', 'How much did we spend last month?'], count=len(rows), intent='cost')
    if _TREND.search(t):
        if not rows:
            return None
        months = ai_tools._by_month(rows, 13) if ai_tools._by_month.__code__.co_argcount > 1 else ai_tools._by_month(rows)
        lab = ' · '.join(x for x in (project or '', sup[0][0] if len(sup) == 1 else '', fee) if x)
        return _out('By month', '**Cost by invoice month%s**\n\n%s\n\nNET, by the date printed on the invoice.' % (' · ' + lab if lab else '', table(['Month', '>Lines', '>NET'], [[x['month'], x['lines'], rm(x['netRM'])] for x in months])),
                    followups=['Which project cost the most?', 'How much did we spend last month?'], count=len(rows), intent='cost')
    if len(sup) > 1 and not project:
        body = []
        for s, f in sup:
            rs = _filter(records, None, s, span, types, origin, dest)
            body.append([cell(f, 40), len(rs), len({_base(r) for r in rs}), rm(_sum(rs)[0]), _dates(rs) or '—'])
        text = '**%s**%s — what we paid each:\n\n%s' % (' and '.join(s for s, _ in sup), ' · ' + fee if fee else '', table(['Supplier', '>Fee lines', '>Projects', '>NET', 'Invoices'], body))
        if types:
            p = _price_answer(ctx, t + ' compare', types, fee, None, origin, dest, eq, miss)
            if p:
                text += '\n\n' + p['answer']
        else:
            text += '\n\nTotals depend on how much each one carried. To compare prices name a fee, for example “compare suppliers for THC 40HC”.'
        return _out('Suppliers', text, count=sum(b[1] for b in body), intent='cost', followups=['Which supplier is cheapest for haulage?'])
    # a price question: one fee, no project and no period
    if types and not project and (not span or _PRICE.search(t)) and not re.search(r'\b(total|spent|spend|altogether|sum)\b', t):
        out = _price_answer(ctx, t, types, fee, sup[0] if sup else None, origin, dest, eq, miss)
        if out:
            return out
    if project and not types and not sup and not dest and not span:
        return _project_answer(ctx, project, rows, t)
    if not (topic or span or re.search(r'\b(total|spend|spent|cost|costs)\b', t)):
        return None
    if not topic and not span and re.search(r'\b(what|which|how)\b.{0,12}\b(fee|fees|charge|charges)\b', t):
        return None
    label = ' · '.join(x for x in (project or '', sup[0][1] if sup else '', fee, ' '.join(sorted(eq)) if types and eq else '', _way(origin, dest), span[2] if span else '') if x)
    if not rows:
        have = _filter(records, project, sup[0][0] if len(sup) == 1 else None, None, types, origin, dest) if span or eq else []
        tip = ' Without the %s there are %s, dated %s.' % ('period' if span else 'size', plural(len(have), 'line'), _dates(have) or 'unknown') if have else ''
        if span and not have:
            last = max((_date(r.get('invoiceDate')) for r in records if _date(r.get('invoiceDate'))), default='')
            tip = ' The latest invoice in the records is dated %s.' % day(last) if last else ''
        if not topic and not span:
            return None
        return _out('No cost found', 'No invoiced fee is recorded for **%s**.%s%s' % (label or 'that', tip, ' The records have no place called “%s”.' % cell(miss[0], 30) if miss else ''), followups=['Monthly cost trend', 'Which project cost the most?'], intent='cost')
    net, sst = _sum(rows)
    text = '**%s** NET%s (+ SST %s = %s) on %s%s.' % (rm(net), ' — ' + label if label else ' in all records', rm(sst), rm(net + sst), plural(len(rows), 'invoiced fee line'), ', invoices dated ' + _dates(rows) if _dates(rows) else '')
    if not project and len({_base(r) for r in rows}) > 1:
        text += '\n\n**By project**\n\n' + _group_table(rows, _base, 'Project')
    if not sup and len({_supplier(r) for r in rows}) > 1:
        text += '\n\n**By supplier**\n\n' + _group_table(rows, _supplier, 'Supplier')
    if not types and len({_stage(r) for r in rows}) > 1:
        text += '\n\n**By kind of fee**\n\n' + _group_table(rows, _stage, 'Kind of fee')
    objs, big = _brief(rows)
    text += '\n\n**%s**\n\n' % ('The biggest fees' if len(rows) > 5 else 'The fees') + big + _missing(rows)
    return _out('Costs', text, objs, ['%s price history' % fee if fee else 'Monthly cost trend', 'Which project cost the most?'], len(rows), 'cost')
