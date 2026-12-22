"""1C27: the tools Ask AI uses to look into the company's own records.

Every tool is read-only, works on the same data the screens show and returns a short, plain JSON summary the AI can
read (never a whole database dump). Each record carries a reference ("fee:123", "quote:<id>", "review:<id>",
"packing:<id>") so the answer can point to the exact evidence and the page can open it.

The data comes in through a context object built by server.py (so this module never imports the web server):
    ctx.fee_records()      ACTUAL fee lines (Journey ledger + imports + Excel land rows)
    ctx.history_entries()  all price-history sources (cost_history.normalise_sources)
    ctx.quotations()       full quotation documents
    ctx.reviews()          AI-verification (invoice review) documents
    ctx.packing_lists()    saved packing lists (summaries)
    ctx.can(module)        whether the signed-in person may see that module
"""
import ast
import datetime
import json
import math
import operator
import re
from collections import OrderedDict

import job_numbers

MAX_ROWS = 60


def _s(v, n=160):
    return re.sub(r'\s+', ' ', str(v if v is not None else '')).strip()[:n]


def _norm(v):
    return re.sub(r'[^a-z0-9]+', ' ', str(v or '').lower()).strip()


def _key(v):
    return re.sub(r'[^A-Z0-9]', '', str(v or '').upper())


def _num(v):
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _r2(v):
    v = _num(v)
    return None if v is None else round(v, 2)


def _date(v):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', str(v or ''))
    return m.group(0) if m else ''


def _in_range(d, date_from, date_to):
    if not (date_from or date_to):
        return True
    if not d:
        return False
    return (not date_from or d >= date_from) and (not date_to or d <= date_to)


def _clip_date(v):
    v = str(v or '').strip()
    if not v:
        return ''
    if re.fullmatch(r'\d{4}-\d{2}', v):
        return v + '-01'
    if re.fullmatch(r'\d{4}', v):
        return v + '-01-01'
    return _date(v)


def _end_date(v):
    v = str(v or '').strip()
    if re.fullmatch(r'\d{4}-\d{2}', v):
        y, m = int(v[:4]), int(v[5:7])
        nxt = datetime.date(y + (m == 12), m % 12 + 1, 1)
        return (nxt - datetime.timedelta(days=1)).isoformat()
    if re.fullmatch(r'\d{4}', v):
        return v + '-12-31'
    return _date(v)


def _words_match(words, hay):
    return all(w in hay for w in words)


def _fee_hit(want, text):
    if not want:
        return True
    try:
        import cost_history
        return cost_history.fee_similarity(want, text) >= .62
    except Exception:
        return _words_match(_norm(want).split(), _norm(text))


def _place_hit(want, value):
    if not want:
        return True
    try:
        import cost_history
        return cost_history.place_score(want, value) >= .75
    except Exception:
        return _norm(want) in _norm(value)


def _supplier_hit(want, *names):
    if not want:
        return True
    words = [w for w in _norm(want).split() if w not in ('sdn', 'bhd', 'pte', 'ltd', 'm')]
    for n in names:
        if not n:
            continue
        have = _norm(n).split()
        if words and all(any(h.startswith(w) for h in have) for w in words):
            return True
        try:
            import cost_history
            if cost_history.supplier_name_matches(want, n):
                return True
        except Exception:
            pass
    return False


def _project_of(r):
    return _s(r.get('projectNo') or r.get('shipment') or '', 40)


def _project_hit(want, *values):
    if not want:
        return True
    k = _key(want)
    return bool(k) and any(k and k in _key(v) for v in values if v)


# ── fee lines (ACTUAL) ──────────────────────────────────────────────────────────────────────────────
def _fee_row(r):
    q = _num(r.get('quantity'))
    net = _r2(r.get('netRM'))
    unit = round(net / q, 2) if net is not None and q else None
    return OrderedDict([
        ('ref', 'fee:%s' % r.get('id')), ('date', _date(r.get('invoiceDate'))), ('project', _project_of(r)),
        ('supplier', _s(r.get('supplier'), 40)), ('supplierFull', _s(r.get('supplierFull'), 80)),
        ('fee', _s(r.get('displayDescription') or r.get('description'), 120)), ('qty', q), ('uom', _s(r.get('uom'), 12)),
        ('unitPriceRM', unit), ('netRM', net), ('sstRM', _r2(r.get('sstRM'))), ('grossRM', _r2(r.get('grossRM'))),
        ('origin', _s(r.get('origin'), 60)), ('destination', _s(r.get('dest'), 60)), ('container', _s(r.get('container'), 20)),
        ('weightKg', _num(r.get('weightKg'))), ('invoiceRef', _s(r.get('invoiceRef'), 40)),
        ('stage', _s(r.get('code') or r.get('stage'), 6)), ('service', _s(r.get('service'), 60)), ('archived', bool(r.get('_archived')))])


def _fee_matches(records, a):
    query = _norm(a.get('query'))
    words = [w for w in query.split() if len(w) > 1]
    date_from, date_to = _clip_date(a.get('date_from')), _end_date(a.get('date_to'))
    out = []
    for r in records:
        if r.get('_archived') and not a.get('include_archived'):
            continue
        d = _date(r.get('invoiceDate'))
        if not _in_range(d, date_from, date_to):
            continue
        if not _project_hit(a.get('project'), r.get('projectNo'), r.get('shipment'), r.get('legacyShipment')):
            continue
        if not _supplier_hit(a.get('supplier'), r.get('supplier'), r.get('supplierFull')):
            continue
        desc = r.get('displayDescription') or r.get('description') or ''
        if a.get('fee') and not _fee_hit(a.get('fee'), desc):
            continue
        if not _place_hit(a.get('origin'), r.get('origin')):
            continue
        if not _place_hit(a.get('destination'), r.get('dest')):
            continue
        if a.get('container') and _key(a.get('container')) not in _key(r.get('container')) + _key(r.get('equipmentDisplay')) + _key(desc):
            continue
        if a.get('invoice_ref') and _key(a.get('invoice_ref')) not in _key(r.get('invoiceRef')):
            continue
        if a.get('stage') and not (str(r.get('code') or '').upper().startswith(str(a['stage']).upper()) or str(r.get('stage') or '') == str(a['stage'])
                                   or _norm(a['stage']) in _norm(r.get('service'))):
            continue
        if words:
            hay = _norm(' '.join(str(r.get(k) or '') for k in ('description', 'displayDescription', 'supplier', 'supplierFull', 'projectNo',
                                                               'shipment', 'origin', 'dest', 'invoiceRef', 'service', 'container', 'code')))
            if not _words_match(words, hay):
                continue
        out.append(r)
    return out


def _group(rows, key, value='netRM', top=12):
    agg = {}
    for r in rows:
        k = key(r) or '(not recorded)'
        g = agg.setdefault(k, {'lines': 0, 'netRM': 0.0})
        g['lines'] += 1
        g['netRM'] += _num(r.get(value)) or 0
    items = sorted(agg.items(), key=lambda kv: -kv[1]['netRM'])
    return [{'name': k, 'lines': v['lines'], 'netRM': round(v['netRM'], 2)} for k, v in items[:top]] + (
        [{'name': '(%d more)' % (len(items) - top), 'lines': sum(v['lines'] for _, v in items[top:]),
          'netRM': round(sum(v['netRM'] for _, v in items[top:]), 2)}] if len(items) > top else [])


def _by_month(rows, top=24):
    """1C51: NET by invoice month, oldest first (the latest 24 months), for questions about a period or a trend."""
    agg = {}
    for r in rows:
        d = _date(r.get('invoiceDate'))
        k = d[:7] if d else '(no date)'
        g = agg.setdefault(k, {'lines': 0, 'netRM': 0.0})
        g['lines'] += 1
        g['netRM'] += _num(r.get('netRM')) or 0
    keys = sorted(k for k in agg if k != '(no date)')[-top:] + (['(no date)'] if '(no date)' in agg else [])
    return [{'month': k, 'lines': agg[k]['lines'], 'netRM': round(agg[k]['netRM'], 2)} for k in keys]


def search_fees(ctx, a):
    if not ctx.can('journey'):
        return {'error': 'This account cannot see Journey fee records.'}
    rows = _fee_matches(ctx.fee_records(), a)
    sort = a.get('sort') or 'date_desc'
    if sort == 'amount_desc':
        rows.sort(key=lambda r: -(_num(r.get('netRM')) or 0))
    elif sort == 'date_asc':
        rows.sort(key=lambda r: _date(r.get('invoiceDate')) or '9999')
    else:
        rows.sort(key=lambda r: _date(r.get('invoiceDate')), reverse=True)
    limit = max(1, min(MAX_ROWS, int(a.get('limit') or 25)))
    dates = sorted(_date(r.get('invoiceDate')) for r in rows if _date(r.get('invoiceDate')))
    tot = lambda k: round(sum(_num(r.get(k)) or 0 for r in rows), 2)
    return {'count': len(rows), 'totalNetRM': tot('netRM'), 'totalSstRM': tot('sstRM'), 'totalGrossRM': tot('grossRM'),
            'linesWithoutAmount': sum(1 for r in rows if _num(r.get('netRM')) is None),
            'dateRange': [dates[0], dates[-1]] if dates else [], 'bySupplier': _group(rows, lambda r: r.get('supplier')),
            'byStage': _group(rows, lambda r: (_s(r.get('code') or r.get('stage'), 6) + ' ' + _s(r.get('service'), 40)).strip()),
            'byProject': _group(rows, _project_of, top=10), 'byMonth': _by_month(rows), 'shown': min(limit, len(rows)),
            'rows': [_fee_row(r) for r in rows[:limit]],
            'note': 'ACTUAL invoiced amounts in RM. NET excludes SST. Unit price = NET ÷ quantity.'}


def price_history(ctx, a):
    if not ctx.can('journey'):
        return {'error': 'This account cannot see the price history.'}
    import cost_history
    fee = _s(a.get('fee'), 120)
    if not fee:
        return {'error': 'Give the fee name, e.g. "THC 40HC", "B/L fee", "Transport 20T".'}
    locks = [x for x in ('route', 'equipment', 'uom', 'supplier', 'period') if a.get('lock_' + x, x in ('route', 'equipment', 'uom'))]
    if a.get('supplier'):
        locks.append('supplier')
    try:
        months = int(a.get('months') or 0)
    except (TypeError, ValueError):
        months = 0
    if months:
        locks.append('period')
    sources = tuple(x for x in (a.get('sources') or ['journey', 'land', 'quotation', 'review']) if x in ('journey', 'land', 'quotation', 'review'))
    res = cost_history.search(ctx.history_entries(), fee=fee, origin=_s(a.get('origin'), 80), destination=_s(a.get('destination'), 80),
                              equipment=_s(a.get('equipment'), 60), supplier=_s(a.get('supplier'), 80), uom=_s(a.get('uom'), 20),
                              locks=tuple(sorted(set(locks))), months=months, sources=sources or ('journey', 'land', 'quotation', 'review'),
                              reverse=bool(a.get('either_direction')), limit=40)
    if res.get('error'):
        return res
    rows = []
    for r in res.get('results') or []:
        rows.append(OrderedDict([('date', r.get('date')), ('basis', r.get('basis')), ('source', r.get('source')), ('supplier', _s(r.get('supplier'), 50)),
                                 ('fee', _s(r.get('fee'), 90)), ('unitRate', r.get('unitRate')), ('uom', r.get('uom')), ('qty', r.get('qty')),
                                 ('netRM', _r2(r.get('net'))), ('origin', _s(r.get('origin'), 50)), ('destination', _s(r.get('dest'), 50)),
                                 ('equipment', r.get('equipment')), ('project', _s(r.get('project'), 30)), ('ref', _s(r.get('ref'), 40)),
                                 ('label', _s(r.get('label'), 60))]))
    st = res.get('stats') or {}
    return {'criteria': res.get('criteria'), 'count': res.get('count'), 'stats': {k: st.get(k) for k in ('n', 'median', 'p25', 'p75', 'min', 'max', 'latest', 'mean') if k in st},
            'byBasis': {k: {kk: v.get(kk) for kk in ('n', 'median', 'min', 'max')} for k, v in (res.get('byBasis') or {}).items()},
            'billingUnits': res.get('uoms'), 'sources': res.get('sources'),
            'widerSearchWouldAdd': res.get('unlock'), 'rows': rows[:int(a.get('limit') or 25)],
            'note': res.get('note', '') + ' ACTUAL = invoiced, QUOTED = supplier quotation. A median is only given when all records share one route, equipment and billing unit.'}


def project_summary(ctx, a):
    project = _s(a.get('project'), 40)
    if not project:
        return {'error': 'Give a project number, e.g. MP0776T.'}
    out = {'project': project}
    if ctx.can('journey'):
        rows = [r for r in ctx.fee_records() if not r.get('_archived') and _project_hit(project, r.get('projectNo'), r.get('shipment'), r.get('legacyShipment'))]
        names = sorted({_project_of(r) for r in rows})
        dates = sorted(_date(r.get('invoiceDate')) for r in rows if _date(r.get('invoiceDate')))
        invoices = {}
        for r in rows:
            k = (_s(r.get('invoiceRef'), 40) or '(no invoice ref)', _s(r.get('supplier'), 40))
            g = invoices.setdefault(k, {'invoiceRef': k[0], 'supplier': k[1], 'date': _date(r.get('invoiceDate')), 'lines': 0, 'netRM': 0.0, 'sstRM': 0.0})
            g['lines'] += 1
            g['netRM'] += _num(r.get('netRM')) or 0
            g['sstRM'] += _num(r.get('sstRM')) or 0
        routes = {}
        for r in rows:
            k = (_s(r.get('origin'), 50), _s(r.get('dest'), 50))
            routes[k] = routes.get(k, 0) + 1
        out.update({
            'matchedProjects': names[:10], 'feeLines': len(rows),
            'totalNetRM': round(sum(_num(r.get('netRM')) or 0 for r in rows), 2), 'totalSstRM': round(sum(_num(r.get('sstRM')) or 0 for r in rows), 2),
            'totalGrossRM': round(sum(_num(r.get('grossRM')) or 0 for r in rows), 2), 'dateRange': [dates[0], dates[-1]] if dates else [],
            'routes': [{'origin': k[0], 'destination': k[1], 'lines': v} for k, v in sorted(routes.items(), key=lambda kv: -kv[1])[:6]],
            'containers': sorted({_s(r.get('container'), 20) for r in rows if r.get('container')})[:10],
            'weightKg': max([_num(r.get('weightKg')) or 0 for r in rows] or [0]) or None,
            'byStage': _group(rows, lambda r: (_s(r.get('code') or r.get('stage'), 6) + ' ' + _s(r.get('service'), 40)).strip(), top=15),
            'bySupplier': _group(rows, lambda r: r.get('supplier'), top=12),
            'invoices': sorted(({**v, 'netRM': round(v['netRM'], 2), 'sstRM': round(v['sstRM'], 2)} for v in invoices.values()), key=lambda x: x['date'] or '')[:40],
            'biggestLines': [_fee_row(r) for r in sorted(rows, key=lambda r: -(_num(r.get('netRM')) or 0))[:8]]})
    if ctx.can('quotation'):
        qs = []
        for d in ctx.quotations():
            meta = d.get('meta') or {}
            if _project_hit(project, meta.get('project'), d.get('quotationNumber')):
                qs.append(_quote_brief(d))
        out['quotations'] = qs[:10]
        pls = []
        for p in ctx.packing_lists():
            if _project_hit(project, p.get('label'), p.get('file'), json.dumps(p.get('info') or {})):
                pls.append(_packing_brief(p))
        out['packingLists'] = pls[:10]
    if ctx.can('verification'):
        out['invoiceReviews'] = [_review_brief(d) for d in ctx.reviews() if _project_hit(project, d.get('project'), d.get('quotationProject'))][:15]
    return out


def list_projects(ctx, a):
    if not ctx.can('journey'):
        return {'error': 'This account cannot see Journey fee records.'}
    rows = _fee_matches(ctx.fee_records(), {k: a.get(k) for k in ('query', 'supplier', 'origin', 'destination', 'date_from', 'date_to')})
    agg = {}
    for r in rows:
        p = _project_of(r) or '(no project)'
        g = agg.setdefault(p, {'project': p, 'lines': 0, 'netRM': 0.0, 'suppliers': set(), 'routes': set(), 'first': '', 'last': ''})
        g['lines'] += 1
        g['netRM'] += _num(r.get('netRM')) or 0
        g['suppliers'].add(_s(r.get('supplier'), 30))
        g['routes'].add(_s(r.get('origin'), 30) + ' → ' + _s(r.get('dest'), 30))
        d = _date(r.get('invoiceDate'))
        if d:
            g['first'] = min(g['first'] or d, d)
            g['last'] = max(g['last'], d)
    sort = a.get('sort') or 'last_desc'
    items = list(agg.values())
    items.sort(key=(lambda g: -g['netRM']) if sort == 'cost_desc' else (lambda g: g['last'] or ''), reverse=sort != 'cost_desc')
    limit = max(1, min(80, int(a.get('limit') or 30)))
    return {'count': len(items), 'projects': [{'project': g['project'], 'lines': g['lines'], 'netRM': round(g['netRM'], 2),
                                              'suppliers': sorted(x for x in g['suppliers'] if x)[:6], 'routes': sorted(g['routes'])[:3],
                                              'firstInvoice': g['first'], 'lastInvoice': g['last']} for g in items[:limit]]}


# ── quotations ────────────────────────────────────────────────────────────────────────────────────
def _rate(raw):
    m = re.search(r'(-?\d[\d,]*(?:\.\d+)?)', str(raw or ''))
    if not m:
        return None, ''
    cur = 'USD' if re.search(r'usd|us\$|\$', str(raw), re.I) else 'SGD' if re.search(r'sgd|s\$', str(raw), re.I) else 'MYR'
    try:
        return float(m.group(1).replace(',', '')), cur
    except ValueError:
        return None, cur


def _bid_amount(b):
    if not isinstance(b, dict) or b.get('notApplicable'):
        return None
    v, cur = _rate(b.get('rate'))
    q, fx = _num(b.get('qty')), _num(b.get('fx') or 1)
    if v is None or q is None or q <= 0 or not fx or fx <= 0 or not str(b.get('uom') or '').strip():
        return None
    if cur != 'MYR' and not fx > 1:
        return None
    return v * q * fx


def _supplier_totals(d):
    out = []
    for s in d.get('suppliers') or []:
        sub, priced, missing, na = 0.0, 0, 0, 0
        for sec in d.get('sections') or []:
            for r in sec.get('rows') or []:
                b = (r.get('bids') or {}).get(s.get('id'))
                if isinstance(b, dict) and b.get('notApplicable'):
                    na += 1
                    continue
                v = _bid_amount(b)
                if v is None:
                    missing += 1
                else:
                    sub += v
                    priced += 1
        disc = _num(s.get('discount')) or 0
        sst = _num(s.get('sstAmount'))
        if sst is None:
            sst = (sub - disc) * (_num(s.get('tax')) or 0) / 100
        plan = ', '.join('%s x %s' % (e.get('qty'), e.get('type')) for e in (s.get('equipmentPlan') or []) if e.get('qty') and e.get('type'))
        quoted = ', '.join('%s x %s' % (e.get('qty'), e.get('type')) for e in (s.get('quotedEquipmentPlan') or []) if e.get('qty') and e.get('type'))
        out.append({'supplier': _s(s.get('name'), 60) or '(unnamed)', 'id': s.get('id'), 'pricedLines': priced, 'missingLines': missing, 'notApplicable': na,
                    'subtotalRM': round(sub, 2), 'discountRM': round(disc, 2), 'sstRM': round(sst or 0, 2), 'totalRM': round(max(0, sub - disc) + (sst or 0), 2),
                    'equipmentPlan': plan, **({'quotedEquipmentPlan': quoted} if quoted else {})})
    return out


def _quote_status(d):
    return _s((d.get('managementDecision') or {}).get('status') or d.get('status') or 'Preparing', 30)


def _quote_brief(d):
    meta = d.get('meta') or {}
    tots = _supplier_totals(d)
    complete = [t for t in tots if t['pricedLines'] and not t['missingLines']]
    low = min(complete, key=lambda t: t['totalRM']) if len(complete) > 1 else None
    sel = next((t['supplier'] for t in tots if t['id'] and t['id'] == d.get('selectedSupplierId')), '')
    return {'ref': 'quote:%s' % d.get('id'), 'quotationNumber': d.get('quotationNumber'), 'project': _s(meta.get('project'), 60), 'customer': _s(meta.get('customer'), 60),
            'origin': _s(meta.get('origin'), 60), 'destination': _s(meta.get('destination'), 60), 'term': _s(meta.get('term'), 30),
            'status': _quote_status(d), 'date': _s(meta.get('date') or d.get('createdAt'), 25), 'updatedAt': _s(d.get('updatedAt'), 25),
            'suppliers': [{k: t[k] for k in ('supplier', 'totalRM', 'pricedLines', 'missingLines', 'equipmentPlan')} for t in tots],
            'lowestCompleteSupplier': low['supplier'] if low else '', 'selectedSupplier': sel,
            'sameQuantityComparison': bool((meta.get('sameQty') or {}).get('plan'))}


def search_quotations(ctx, a):
    if not ctx.can('quotation'):
        return {'error': 'This account cannot see quotations.'}
    words = [w for w in _norm(a.get('query')).split() if len(w) > 1]
    status = _norm(a.get('status'))
    date_from, date_to = _clip_date(a.get('date_from')), _end_date(a.get('date_to'))
    hits = []
    for d in ctx.quotations():
        meta = d.get('meta') or {}
        if not _project_hit(a.get('project'), meta.get('project')):
            continue
        if a.get('destination') and not _place_hit(a.get('destination'), meta.get('destination')):
            continue
        if a.get('origin') and not _place_hit(a.get('origin'), meta.get('origin')):
            continue
        if status and status not in _norm(_quote_status(d)):
            continue
        if a.get('supplier') and not any(_supplier_hit(a['supplier'], s.get('name')) for s in d.get('suppliers') or []):
            continue
        day = _date(meta.get('date')) or _date(d.get('createdAt'))
        if not _in_range(day, date_from, date_to):
            continue
        if words:
            hay = _norm(' '.join([json.dumps(meta, ensure_ascii=False), str(d.get('quotationNumber') or '')] + [str(s.get('name') or '') for s in d.get('suppliers') or []]
                                 + [str(r.get('name') or '') for sec in d.get('sections') or [] for r in sec.get('rows') or []]))
            if not _words_match(words, hay):
                continue
        hits.append(d)
    hits.sort(key=lambda d: str(d.get('updatedAt') or d.get('createdAt') or ''), reverse=True)
    limit = max(1, min(30, int(a.get('limit') or 10)))
    return {'count': len(hits), 'quotations': [_quote_brief(d) for d in hits[:limit]]}


def get_quotation(ctx, a):
    if not ctx.can('quotation'):
        return {'error': 'This account cannot see quotations.'}
    want = _s(a.get('id_or_number'), 80)
    k = _key(job_numbers.stored(want) or want)   # 1C75: J-12 (or the old Q-12) is the job kept as Q-12
    doc = None
    for d in ctx.quotations():
        if str(d.get('id')) == want.replace('quote:', '') or (k and (_key(d.get('quotationNumber')) == k or any(_key(x) == k for x in d.get('formerNumbers') or []))):   # 1C85: J-12 before
            doc = d
            break
    if doc is None:
        return {'error': 'No quotation %s.' % want}
    meta = doc.get('meta') or {}
    sups = doc.get('suppliers') or []
    rows = []
    for sec in doc.get('sections') or []:
        for r in sec.get('rows') or []:
            cells = []
            for s in sups:
                b = (r.get('bids') or {}).get(s.get('id')) or {}
                if b.get('notApplicable'):
                    cells.append({'supplier': _s(s.get('name'), 40), 'notApplicable': True, 'note': _s(b.get('includedIn') or '', 40)})
                    continue
                amt = _bid_amount(b)
                cells.append({'supplier': _s(s.get('name'), 40), 'rate': _s(b.get('rate'), 20), 'qty': _s(b.get('qty'), 10), 'uom': _s(b.get('uom'), 12),
                              **({'fx': _s(b.get('fx'), 8)} if str(b.get('fx') or '1') not in ('1', '') else {}),
                              'amountRM': round(amt, 2) if amt is not None else None,
                              **({'quotedQty': _s(b.get('quotedQty'), 10)} if b.get('quotedQty') is not None else {}),
                              **({'quotedUom': _s(b.get('quotedUom'), 12)} if b.get('quotedUom') is not None else {})})
            rows.append({'section': _s(sec.get('name'), 50), 'fee': _s(r.get('name'), 80), 'bids': cells})
    hist = [{'at': _s(h.get('at'), 25), 'by': _s(h.get('by') or h.get('actor'), 40), 'status': _s(h.get('status') or h.get('action'), 30),
             'note': _s(h.get('note') or h.get('comment'), 120)} for h in (doc.get('decisionHistory') or [])[-6:]]
    return {**_quote_brief(doc), 'meta': {k: _s(meta.get(k), 80) for k in ('project', 'customer', 'site', 'origin', 'destination', 'term', 'cbm', 'weight', 'cargo', 'requestedBy', 'preparedBy', 'notes') if meta.get(k)},
            'supplierTotals': _supplier_totals(doc), 'fees': rows[:80], 'decisionHistory': hist}


# ── invoice reviews (AI verification) ──────────────────────────────────────────────────────────────
def _review_brief(d):
    lines = d.get('lines') or []
    net = sum(_num(l.get('netRM')) or 0 for l in lines)
    flagged = [l for l in lines if l.get('flags') and set(l.get('flags') or []) - set(l.get('approvedFlags') or [])]
    return {'ref': 'review:%s' % d.get('id'), 'supplier': _s(d.get('supplier'), 60), 'invoiceRef': _s(d.get('invoiceRef'), 40), 'invoiceDate': _s(d.get('invoiceDate'), 12),
            'project': _s(d.get('project'), 40), 'route': (_s(d.get('origin'), 40) + ' → ' + _s(d.get('dest'), 40)).strip(' →'),
            'quotationNumber': _s(d.get('quotationNumber'), 30), 'stage': _s(d.get('workflowStage'), 30), 'lines': len(lines), 'netRM': round(net, 2),
            'linesNeedingAttention': len(flagged)}


def search_invoice_reviews(ctx, a):
    if not ctx.can('verification'):
        return {'error': 'This account cannot see AI Verification.'}
    words = [w for w in _norm(a.get('query')).split() if len(w) > 1]
    date_from, date_to = _clip_date(a.get('date_from')), _end_date(a.get('date_to'))
    hits = []
    for d in ctx.reviews():
        if not _project_hit(a.get('project'), d.get('project'), d.get('quotationProject')):
            continue
        if a.get('supplier') and not _supplier_hit(a['supplier'], d.get('supplier')):
            continue
        if a.get('invoice_ref') and _key(a['invoice_ref']) not in _key(d.get('invoiceRef')):
            continue
        if a.get('stage') and _norm(a['stage']) not in _norm(d.get('workflowStage')):
            continue
        if not _in_range(_date(d.get('invoiceDate')), date_from, date_to):
            continue
        if words and not _words_match(words, _norm(' '.join(str(d.get(k) or '') for k in ('supplier', 'invoiceRef', 'project', 'quotationNumber', 'origin', 'dest', 'workflowStage'))
                                                        + ' ' + ' '.join(str(l.get('description') or '') for l in d.get('lines') or []))):
            continue
        hits.append(d)
    hits.sort(key=lambda d: str(d.get('invoiceDate') or d.get('createdAt') or ''), reverse=True)
    return {'count': len(hits), 'reviews': [_review_brief(d) for d in hits[:max(1, min(30, int(a.get('limit') or 10)))]]}


def get_invoice_review(ctx, a):
    if not ctx.can('verification'):
        return {'error': 'This account cannot see AI Verification.'}
    want = _s(a.get('id_or_invoice_ref'), 80).replace('review:', '')
    k = _key(want)
    doc = next((d for d in ctx.reviews() if str(d.get('id')) == want or (k and _key(d.get('invoiceRef')) == k)), None)
    if doc is None:
        return {'error': 'No invoice review %s.' % want}
    lines = []
    for l in doc.get('lines') or []:
        open_flags = sorted(set(l.get('flags') or []) - set(l.get('approvedFlags') or []))
        lines.append({k2: v for k2, v in (('fee', _s(l.get('description'), 90)), ('qty', _num(l.get('quantity'))), ('uom', _s(l.get('uom'), 12)),
                                            ('unitPrice', _num(l.get('unitPrice'))), ('netRM', _r2(l.get('netRM'))), ('stage', _s(l.get('code'), 6)),
                                            ('status', _s(l.get('status'), 30)), ('reconciliation', _s(l.get('reconciliationStatus'), 40)),
                                            ('openFlags', open_flags), ('reason', _s(l.get('reason'), 140))) if v not in ('', None, [])})
    events = [{'at': _s(e.get('at'), 25), 'action': _s(e.get('action'), 30), 'by': _s(e.get('by'), 40)} for e in (doc.get('events') or [])[-6:]]
    return {**_review_brief(doc), 'invoiceTerms': _s(doc.get('invoiceTerms'), 40), 'lines': lines[:80], 'events': events,
            'measurements': {k: v for k, v in (doc.get('shipmentMeasurements') or {}).items() if k in ('shipmentWeightKg', 'shipmentVolumeM3', 'measurementStatus')}}


# ── packing lists ─────────────────────────────────────────────────────────────────────────────────
def _packing_brief(p):
    t = p.get('totals') or {}
    return {'ref': 'packing:%s' % p.get('id'), 'label': _s(p.get('label'), 80), 'file': _s(p.get('file'), 80), 'savedAt': _s(p.get('savedAt'), 25),
            'model': _s(p.get('model'), 40), 'totals': {k: t.get(k) for k in ('packages', 'kg', 'cbm', 'grossKg', 'netKg', 'volume', 'lines') if k in t},
            'byCategory': p.get('byCategory') or {}, 'vendors': (p.get('vendors') or [])[:6], **({'replacedBy': p['copyOf']} if p.get('copyOf') else {})}


def search_packing_lists(ctx, a):
    if not ctx.can('packing'):
        return {'error': 'This account cannot see packing lists.'}
    words = [w for w in _norm(a.get('query')).split() if len(w) > 1]
    hits = [p for p in ctx.packing_lists() if not words or _words_match(words, _norm(' '.join([str(p.get('label') or ''), str(p.get('file') or ''),
                                                                                                  json.dumps(p.get('info') or {}, ensure_ascii=False), str(p.get('find') or '')])))]
    return {'count': len(hits), 'packingLists': [_packing_brief(p) for p in hits[:max(1, min(20, int(a.get('limit') or 8)))]]}


def get_packing_list(ctx, a):
    if not ctx.can('packing'):
        return {'error': 'This account cannot see packing lists.'}
    want = _s(a.get('id_or_label'), 100).replace('packing:', '')
    lists = ctx.packing_lists(with_packages=True)
    p = next((x for x in lists if str(x.get('id')) == want), None) or next((x for x in lists if _norm(want) and _norm(want) in _norm(x.get('label'))), None)
    if p is None:
        return {'error': 'No saved packing list %s.' % want}
    def size(r):
        """1C99: sizes are kept in metres (L, W, H); older copies had centimetres (l, w, h). The AI never saw a size before."""
        v = [_num(r.get(k)) for k in 'LWH']
        if all(v):
            return 'x'.join(str(int(round(x * 100))) for x in v)
        v = [_num(r.get(k)) for k in 'lwh']
        return 'x'.join(str(int(round(x))) for x in v) if all(v) else ''
    pk = []
    for r in p.get('packages') or []:
        pk.append({k: v for k, v in (('no', _s(r.get('id'), 20)), ('desc', _s(r.get('desc'), 80)), ('category', _s(r.get('cat'), 30)), ('section', _s(r.get('sec'), 30)),
                                     ('count', r.get('n')), ('kgEach', r.get('kgEach') if r.get('kgEach') != r.get('kg') else ''), ('kg', r.get('kg')), ('cbm', r.get('cbm')), ('LxWxH_cm', size(r)),
                                     ('pickupFrom', _s(r.get('pickup'), 40)), ('items', [_s(i.get('desc'), 50) for i in (r.get('items') or [])[:4]]))
                   if v not in ('', None, [])})
    limit = max(1, min(120, int(a.get('max_packages') or 60)))
    heavy = sorted(pk, key=lambda r: -(_num(r.get('kgEach')) or _num(r.get('kg')) or 0))[:5]
    return {**_packing_brief(p), 'packageCount': len(pk), 'packages': pk[:limit], 'heaviest': heavy,
            'unmeasured': (p.get('unmeasured') or [])[:20], 'info': {k: _s(v, 80) for k, v in (p.get('info') or {}).items() if isinstance(v, (str, int, float))}}


# ── journey stages (the shipment process) ───────────────────────────────────────────────────────────
_STAGES_CACHE = {}


def journey_stages(ctx, a):
    """Stage codes used on fee lines and, when available, the guide text of each stage."""
    out = {}
    if ctx.can('journey'):
        for r in ctx.fee_records():
            code = _s(r.get('code'), 6)
            if code and code not in out:
                out[code] = {'code': code, 'stage': _s(r.get('stage'), 4), 'service': _s(r.get('service'), 80)}
    guide = ctx.stage_guide() if hasattr(ctx, 'stage_guide') else {}
    want = _s(a.get('stage'), 6)
    stages = [{'stage': k, **v} for k, v in sorted(guide.items()) if not want or k == want[:2]]
    return {'feeCodes': sorted(out.values(), key=lambda x: x['code'])[:80], 'guide': stages[:20]}


# ── arithmetic ────────────────────────────────────────────────────────────────────────────────────
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv}
_FUNCS = {'round': round, 'min': min, 'max': max, 'abs': abs, 'sum': lambda *x: sum(x[0] if len(x) == 1 and isinstance(x[0], (list, tuple)) else x),
          'ceil': math.ceil, 'floor': math.floor, 'sqrt': math.sqrt}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        if isinstance(node.op, ast.Pow) and abs(_eval(node.right)) > 12:
            raise ValueError('power too large')
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval(e) for e in node.elts]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS and not node.keywords:
        return _FUNCS[node.func.id](*[_eval(x) for x in node.args])
    raise ValueError('only numbers, + - * / ** %, brackets and round/min/max/abs/sum/ceil/floor/sqrt are allowed')


def calculate(ctx, a):
    exprs = a.get('expressions') or ([a.get('expression')] if a.get('expression') else [])
    out = []
    for e in exprs[:20]:
        text = re.sub(r'(?<=\d),(?=\d{3}(?!\d))', '', str(e or ''))   # 1,234.50 → 1234.50; list commas stay
        try:
            v = _eval(ast.parse(text[:400], mode='eval'))
            out.append({'expression': str(e)[:400], 'result': round(v, 6) if isinstance(v, float) else v})
        except Exception as exc:
            out.append({'expression': str(e)[:400], 'error': str(exc)[:120]})
    return {'results': out}


def classic_answer(ctx, a):
    """The built-in analysis engine (cost per km, rankings, monthly trends, stage breakdowns) for one question."""
    if not ctx.can('journey'):
        return {'error': 'This account cannot see Journey fee records.'}
    res = ctx.classic(str(a.get('question') or '')[:500])
    keep = {k: res.get(k) for k in ('title', 'answer', 'recordCount', 'keyFindings', 'plusTable', 'comparisonTable', 'warnings', 'filters') if res.get(k)}
    if res.get('sources'):
        keep['evidence'] = [{'ref': 'fee:%s' % s.get('id'), 'fee': _s(s.get('description'), 80), 'project': _s(s.get('shipment'), 30), 'supplier': _s(s.get('supplier'), 30),
                             'netRM': _r2(s.get('netRM')), 'date': _s(s.get('invoiceDate'), 12), 'invoiceRef': _s(s.get('invoiceRef'), 30)} for s in res['sources'][:15]]
    if res.get('priceHistory'):
        ph = res['priceHistory']
        keep['priceHistory'] = {'stats': ph.get('stats'), 'rows': (ph.get('results') or [])[:15]}
    return json.loads(json.dumps(keep, default=str))


# ── work orders and transport requests (1C50) ─────────────────────────────────────────────────────
def _wo_brief(o):
    return {'ref': 'wo:%s' % o.get('id'), 'woNo': _s(o.get('woNo'), 30), 'revision': o.get('revision') or 0, 'status': _s(o.get('status'), 20),
            'supplier': _s(o.get('supplier'), 80), 'vendorNo': _s(o.get('vendorNo'), 30), 'poDate': _s(o.get('poDate'), 12),
            'requestor': _s(o.get('requestor'), 40), 'projects': [_s(x, 20) for x in (o.get('projects') or [])][:8], 'items': o.get('items'),
            'subtotal': _r2(o.get('subtotal')), 'sst': _r2(o.get('sst')), 'total': _r2(o.get('total')), 'currency': _s(o.get('currency') or 'MYR', 6),
            'firstItem': _s(o.get('firstLine'), 90), 'issuedAt': _s(o.get('issuedAt'), 25), 'signedCopy': bool(o.get('signed')),
            **({'fromQuotation': _s((o.get('source') or {}).get('number'), 20)} if (o.get('source') or {}).get('number') else {})}


def search_work_orders(ctx, a):
    if not ctx.can('workorder'):
        return {'error': 'This account cannot see Work Orders.'}
    words = [w for w in _norm(a.get('query')).split() if len(w) > 1]
    date_from, date_to = _clip_date(a.get('date_from')), _end_date(a.get('date_to'))
    hits = []
    for o in ctx.work_orders():
        if a.get('status') and _norm(a['status']) not in _norm(o.get('status')):
            continue
        if a.get('supplier') and not _supplier_hit(a['supplier'], o.get('supplier')):
            continue
        if a.get('project') and not _project_hit(a['project'], *(o.get('projects') or [])):
            continue
        if not _in_range(_date(o.get('poDate')), date_from, date_to):
            continue
        if words and not _words_match(words, _norm(' '.join(str(o.get(k) or '') for k in ('woNo', 'supplier', 'vendorNo', 'requestor', 'firstLine', 'status'))
                                                        + ' ' + ' '.join(o.get('projects') or []) + ' ' + str((o.get('source') or {}).get('number') or ''))):
            continue
        hits.append(o)
    hits.sort(key=lambda o: str(o.get('poDate') or o.get('updatedAt') or ''), reverse=True)
    issued = [o for o in hits if str(o.get('status')) == 'Issued']
    return {'count': len(hits), 'issuedCount': len(issued), 'issuedTotalRM': round(sum(_num(o.get('total')) or 0 for o in issued if str(o.get('currency') or 'MYR') == 'MYR'), 2),
            'workOrders': [_wo_brief(o) for o in hits[:max(1, min(30, int(a.get('limit') or 12)))]]}


def get_work_order(ctx, a):
    if not ctx.can('workorder'):
        return {'error': 'This account cannot see Work Orders.'}
    want = _s(a.get('id_or_number'), 60).replace('wo:', '')
    k = _key(want)
    brief = next((o for o in ctx.work_orders() if str(o.get('id')) == want or (k and _key(o.get('woNo')) == k)), None)
    if brief is None:
        return {'error': 'No work order %s.' % want}
    doc = ctx.work_order(brief.get('id')) or {}
    h = doc.get('header') or {}
    lines = [{k2: v for k2, v in (('project', _s(l.get('projectNo'), 20)), ('description', _s(l.get('description'), 160)), ('qty', _num(l.get('qty'))),
                                  ('uom', _s(l.get('uom'), 12)), ('unitPrice', _num(l.get('unitPrice'))), ('amount', _r2(l.get('amount')))) if v not in ('', None)}
             for l in (doc.get('lines') or [])[:40]]
    return {**_wo_brief(brief), 'attn': _s(h.get('attn'), 60), 'paymentTerms': _s(h.get('paymentTerms'), 40), 'deliveryDate': _s(h.get('deliveryDate'), 40),
            'sstMode': _s(doc.get('sstMode'), 10), 'lines': lines, 'notes': _s(doc.get('notes'), 400),
            'revisions': [{'revision': r.get('revision'), 'reason': _s(r.get('reason'), 120), 'at': _s(r.get('at'), 25)} for r in (doc.get('revisions') or [])[-4:]]}


def _trip_brief(t):
    rt = t.get('route') or {}
    return {'ref': 'trip:%s' % t.get('id'), 'tripNo': _s(t.get('tripNo'), 12), 'status': _s(t.get('status'), 20), 'customer': _s(t.get('customer'), 80),
            'from': _s(t.get('origin'), 80), 'to': _s(t.get('destination'), 80), 'project': _s(t.get('project'), 30), 'date': _s(t.get('date'), 12),
            'validUntil': _s(t.get('validUntil'), 12), 'roadKm': _r2(t.get('distanceKm') if t.get('distanceKm') is not None else rt.get('km')),
            'lorries': [_s(' '.join(str(x.get(k) or '') for k in ('qty', 'type', 'note')), 60) for x in (t.get('lorries') or [])][:6],
            'quotationNumber': _s(t.get('quotationNumber'), 20), 'requestedBy': _s(t.get('requestedBy'), 40)}


def search_trip_requests(ctx, a):
    if not ctx.can('quotedata'):
        return {'error': 'This account cannot see transport requests.'}
    words = [w for w in _norm(a.get('query')).split() if len(w) > 1]
    hits = []
    for t in ctx.trips():
        if a.get('status') and _norm(a['status']) not in _norm(t.get('status')):
            continue
        if words and not _words_match(words, _norm(' '.join(str(t.get(k) or '') for k in ('tripNo', 'customer', 'origin', 'destination', 'project', 'notes', 'quotationNumber', 'requestedBy'))
                                                        + ' ' + json.dumps(t.get('lorries') or [], ensure_ascii=False))):
            continue
        hits.append(t)
    return {'count': len(hits), 'requests': [_trip_brief(t) for t in hits[:max(1, min(30, int(a.get('limit') or 12)))]]}


def get_trip_request(ctx, a):
    if not ctx.can('quotedata'):
        return {'error': 'This account cannot see transport requests.'}
    want = _s(a.get('id_or_number'), 60).replace('trip:', '')
    k = _key(want)
    t = next((x for x in ctx.trips() if str(x.get('id')) == want or (k and _key(x.get('tripNo')) == k)), None)
    if t is None:
        return {'error': 'No transport request %s.' % want}
    offers = []
    for q in (t.get('supplierQuotes') or t.get('offers') or [])[:12]:
        if isinstance(q, dict):
            offers.append({k2: v for k2, v in (('supplier', _s(q.get('supplier'), 60)), ('line', _s(q.get('text') or q.get('description'), 120)),
                                                ('rateRM', _num(q.get('rate'))), ('extra', _s(q.get('extra'), 80))) if v not in ('', None)})
    return {**_trip_brief(t), 'notes': _s(t.get('notes'), 400), 'supplierOffers': offers}


TOOLS = [
    {'name': 'search_fees', 'fn': search_fees,
     'description': 'Search BoilerMech\'s ACTUAL invoiced logistics fee lines (the Journey ledger, invoices posted from AI Verification and the Excel land-transport records). '
                    'Use it for anything about what the company actually paid: by project, supplier, fee type, route, container, invoice number, stage or period. '
                    'Returns totals (NET, SST, GROSS in RM), groupings by supplier / stage / project and the matching lines with references like "fee:123".',
     'input_schema': {'type': 'object', 'properties': {
         'query': {'type': 'string', 'description': 'Free words that must all appear (fee words, supplier, project, place, invoice no.)'},
         'project': {'type': 'string', 'description': 'Project / shipment number, e.g. MP0776T, PB0911, ST7034'},
         'supplier': {'type': 'string'}, 'fee': {'type': 'string', 'description': 'Fee name; matched by meaning (B/L = Bill of Lading, THC = terminal handling)'},
         'origin': {'type': 'string'}, 'destination': {'type': 'string'}, 'container': {'type': 'string', 'description': 'e.g. 40HC, 20GP, 40FR'},
         'invoice_ref': {'type': 'string'}, 'stage': {'type': 'string', 'description': 'Stage code like 05 or 05A, or a service word'},
         'date_from': {'type': 'string', 'description': 'YYYY-MM-DD or YYYY-MM (invoice date)'}, 'date_to': {'type': 'string', 'description': 'YYYY-MM-DD or YYYY-MM'},
         'include_archived': {'type': 'boolean'}, 'sort': {'type': 'string', 'enum': ['date_desc', 'date_asc', 'amount_desc']},
         'limit': {'type': 'integer', 'description': 'Lines to return (max 60). Totals always cover all matches.'}}}},
    {'name': 'price_history', 'fn': price_history,
     'description': 'Historical unit prices of ONE fee (what we paid or were quoted before): median, usual range, lowest/highest, latest, and the records. '
                    'Sources: Journey ACTUAL fees, Excel land transport, past quotations (QUOTED) and invoice reviews. By default route, equipment and billing unit must match; '
                    'set lock_route / lock_equipment / lock_uom to false to widen. Use for "how much did we pay for X before", "is this price normal", "last price".',
     'input_schema': {'type': 'object', 'required': ['fee'], 'properties': {
         'fee': {'type': 'string', 'description': 'e.g. "THC 40HC", "B/L fee", "Transport 20T", "Ocean freight"'},
         'origin': {'type': 'string'}, 'destination': {'type': 'string'}, 'equipment': {'type': 'string', 'description': 'e.g. 40HC, 20T lorry'},
         'supplier': {'type': 'string'}, 'uom': {'type': 'string', 'description': 'billing unit, e.g. CBM, TRIP, BL, CNTR'},
         'months': {'type': 'integer', 'description': 'only the last N months'}, 'either_direction': {'type': 'boolean'},
         'lock_route': {'type': 'boolean'}, 'lock_equipment': {'type': 'boolean'}, 'lock_uom': {'type': 'boolean'},
         'sources': {'type': 'array', 'items': {'type': 'string', 'enum': ['journey', 'land', 'quotation', 'review']}},
         'limit': {'type': 'integer'}}}},
    {'name': 'project_summary', 'fn': project_summary,
     'description': 'Everything about one project / shipment: total actual cost, cost by stage and supplier, invoices, routes, containers, weight, the biggest fee lines, '
                    'and the related quotations, invoice reviews and packing lists.',
     'input_schema': {'type': 'object', 'required': ['project'], 'properties': {'project': {'type': 'string', 'description': 'e.g. MP0776T'}}}},
    {'name': 'list_projects', 'fn': list_projects,
     'description': 'List projects with their actual cost, suppliers, routes and invoice dates; filter by words, supplier, route or period; sort by latest or by cost.',
     'input_schema': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'supplier': {'type': 'string'}, 'origin': {'type': 'string'},
                                                       'destination': {'type': 'string'}, 'date_from': {'type': 'string'}, 'date_to': {'type': 'string'},
                                                       'sort': {'type': 'string', 'enum': ['last_desc', 'cost_desc']}, 'limit': {'type': 'integer'}}}},
    {'name': 'search_quotations', 'fn': search_quotations,
     'description': 'Find quotation comparisons (the Quotation workspace): by words, project, route, supplier, status (Preparing, Manager Review, COO Review, Approved, Finalized, Rejected) or date. '
                    'Returns each quotation with every supplier\'s total, the lowest complete offer and the selected supplier.',
     'input_schema': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'project': {'type': 'string'}, 'origin': {'type': 'string'}, 'destination': {'type': 'string'},
                                                       'supplier': {'type': 'string'}, 'status': {'type': 'string'}, 'date_from': {'type': 'string'}, 'date_to': {'type': 'string'},
                                                       'limit': {'type': 'integer'}}}},
    {'name': 'get_quotation', 'fn': get_quotation,
     'description': 'One quotation in full: shipment details, each supplier\'s total and equipment plan, every fee row with each supplier\'s rate × quantity, and the approval history.',
     'input_schema': {'type': 'object', 'required': ['id_or_number'], 'properties': {'id_or_number': {'type': 'string', 'description': 'quotation number (Q-12) or id / "quote:<id>"'}}}},
    {'name': 'search_invoice_reviews', 'fn': search_invoice_reviews,
     'description': 'Find supplier invoices checked in AI Verification: by words, project, supplier, invoice number, workflow stage or date. Shows lines needing attention.',
     'input_schema': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'project': {'type': 'string'}, 'supplier': {'type': 'string'}, 'invoice_ref': {'type': 'string'},
                                                       'stage': {'type': 'string'}, 'date_from': {'type': 'string'}, 'date_to': {'type': 'string'}, 'limit': {'type': 'integer'}}}},
    {'name': 'get_invoice_review', 'fn': get_invoice_review,
     'description': 'One invoice review in full: every line with quantity, unit price, amount, open issues and the reason given, plus the approval events.',
     'input_schema': {'type': 'object', 'required': ['id_or_invoice_ref'], 'properties': {'id_or_invoice_ref': {'type': 'string'}}}},
    {'name': 'search_packing_lists', 'fn': search_packing_lists,
     'description': 'Find saved packing lists (by project / PB number, boiler model, item such as "steam drum" or "valve", vendor). Returns packages, weight (kg) and volume (CBM) totals.',
     'input_schema': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'limit': {'type': 'integer'}}}},
    {'name': 'get_packing_list', 'fn': get_packing_list,
     'description': 'One saved packing list in detail: every package with dimensions (cm), weight, CBM, category and pick-up place; the heaviest packages.',
     'input_schema': {'type': 'object', 'required': ['id_or_label'], 'properties': {'id_or_label': {'type': 'string'}, 'max_packages': {'type': 'integer'}}}},
    {'name': 'search_work_orders', 'fn': search_work_orders,
     'description': 'Find subcontract work orders (the Work Orders page): by words, WO number, supplier, project, status (Draft, Issued, Cancelled) or PO date. '
                    'Returns each order\'s supplier, projects, totals (RM) and status, plus the count and value of issued orders.',
     'input_schema': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'supplier': {'type': 'string'}, 'project': {'type': 'string'},
                                                       'status': {'type': 'string', 'enum': ['Draft', 'Issued', 'Cancelled']}, 'date_from': {'type': 'string'},
                                                       'date_to': {'type': 'string'}, 'limit': {'type': 'integer'}}}},
    {'name': 'get_work_order', 'fn': get_work_order,
     'description': 'One work order in full: supplier, payment terms, every item with project, quantity, unit price and amount, totals, revisions and where it came from.',
     'input_schema': {'type': 'object', 'required': ['id_or_number'], 'properties': {'id_or_number': {'type': 'string', 'description': 'e.g. WO26-1422 or "wo:<id>"'}}}},
    {'name': 'search_trip_requests', 'fn': search_trip_requests,
     'description': 'Find transport requests (the Request page, numbered T-0001 …): by words (customer, place, lorry type, project), or status. '
                    'Returns route, road km, lorries asked for and the quotation made from it.',
     'input_schema': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'status': {'type': 'string'}, 'limit': {'type': 'integer'}}}},
    {'name': 'get_trip_request', 'fn': get_trip_request,
     'description': 'One transport request in full: customer, from / to, road km, lorries, validity, notes and the supplier offers read for it.',
     'input_schema': {'type': 'object', 'required': ['id_or_number'], 'properties': {'id_or_number': {'type': 'string', 'description': 'e.g. T-0011 or "trip:<id>"'}}}},
    {'name': 'journey_stages', 'fn': journey_stages,
     'description': 'The shipment journey stages (01 factory packing, 02 road haulage … delivery) with the fee codes used on fee lines and the guide text for each stage.',
     'input_schema': {'type': 'object', 'properties': {'stage': {'type': 'string', 'description': 'optional two-digit stage, e.g. 05'}}}},
    {'name': 'calculate', 'fn': calculate,
     'description': 'Exact arithmetic. Use it for every sum, difference, percentage, average or per-unit figure you show (never do sums in your head).',
     'input_schema': {'type': 'object', 'properties': {'expressions': {'type': 'array', 'items': {'type': 'string'}, 'description': 'e.g. ["(1250.50-980)/980*100", "sum([120,340.5,99])"]'}}}},
    {'name': 'classic_analysis', 'fn': classic_answer,
     'description': 'The built-in analysis engine for one question: cost per km, project rankings, monthly cost trends, stage breakdowns, cheapest supplier for a lane, invoice counts. '
                    'Useful as a second opinion or for these ready-made analyses.',
     'input_schema': {'type': 'object', 'required': ['question'], 'properties': {'question': {'type': 'string'}}}},
]
BY_NAME = {t['name']: t for t in TOOLS}


def schemas():
    return [{'name': t['name'], 'description': t['description'], 'input_schema': t['input_schema']} for t in TOOLS]


def run(ctx, name, args):
    tool = BY_NAME.get(name)
    if not tool:
        return json.dumps({'error': 'Unknown tool %s' % name})
    try:
        out = tool['fn'](ctx, args if isinstance(args, dict) else {})
    except Exception as exc:  # a tool failing must not end the conversation
        out = {'error': '%s failed: %s' % (name, str(exc)[:200])}
    out = job_numbers.tree(out)   # 1C75: the model reads (and says) job numbers as J-<n>
    text = json.dumps(out, ensure_ascii=False, default=str)
    if len(text) > 24000:     # keep each result readable for the model
        if isinstance(out, dict):
            for key in ('rows', 'fees', 'packages', 'lines', 'invoices', 'quotations', 'projects', 'reviews', 'packingLists', 'evidence'):
                while isinstance(out.get(key), list) and len(out[key]) > 5 and len(json.dumps(out, ensure_ascii=False, default=str)) > 24000:
                    out[key] = out[key][:max(5, len(out[key]) * 2 // 3)]
                    out['truncated'] = True
        text = json.dumps(out, ensure_ascii=False, default=str)[:24000]
    return text
