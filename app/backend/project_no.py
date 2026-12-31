"""1D44 (asked) · one project number, however it is typed: pb0958, PB 0958, PB-0958 and PB0958 are one project, in Quote Data and in the jobs.
web/project_no.js has the same rules (tests/python/test_v1d44.py compares them)."""
import re

_ONE = re.compile(r'([A-Z]{1,5})[\s._-]*(\d{2,}[A-Z]?)')
_TAIL = re.compile(r'\d+[A-Z]?')
# 1D45: words beside the number do not make another project: "P-2601 Example Mill", "Project No. PB0958 (boiler 2)", "Example Mill PB0958"
_LEAD = re.compile(r'(?:(?:PROJECT|PROJ|PJ|JOB|REF|ORDER)?\s*(?:NUMBER|NUM|NO)?\s*[.:#]*\s*)([A-Z]{1,5})[\s._-]*(\d{3,}[A-Z]?)(?=$|[^A-Z0-9/-]|-(?!\d))')
_INNER = re.compile(r'(?:^|[^A-Z0-9/-])(?:([A-Z]{1,5})-?|(PB|MP|PO)\s)(\d{4,}[A-Z]?)(?=$|[^A-Z0-9/-]|-(?!\d))')
_LONG = re.compile(r'(\d{6,})(?=[^A-Z0-9/-])')
_NOT = {'NO', 'NUM', 'JOB', 'REF', 'REV', 'LOT', 'UNIT', 'TEL', 'HP', 'KG', 'CBM', 'RM'}
_CUT = re.compile(r'\s*[,&;+\n]\s*|(?<=\d)\s+AND\s+(?=[A-Z0-9])|(?<=\d[A-Z])\s+AND\s+(?=[A-Z0-9])')


def _up(v):
    v = re.sub(r'[\u2010-\u2015]', '-', str('' if v is None else v).upper())
    v = re.sub(r'\bP\s?[./]\s?O\b\.?(?=[\s:#\d])', 'PO', re.sub(r'\s*-\s*COPY\s*\d*$', '', v))
    v = re.sub(r'\bPO\s*(?:NUMBER|NUM|NO)\b\s*[.:#]*\s*(?=[A-Z0-9])', 'PO ', v)
    return re.sub(r'\b(PB|ST|MP|HD)[\s._-]*O(?=\d{3}(?!\d))', r'\g<1>0', re.sub(r'\bP\.\s?B\.?(?=\s*\d)', 'PB', v)).strip()


def _pieces(v):
    out, head, wide = [], '', 0
    for raw in _CUT.split(_up(v)):
        bits = [x.strip() for x in raw.split('/')]
        two = len(bits) > 1 and _ONE.fullmatch(bits[0]) and all(_ONE.fullmatch(b) or _TAIL.fullmatch(b) and len(b) <= 4 for b in bits[1:])
        for p in bits if two else [raw.strip()]:                           # "PB0923/24" is two; "PO/2026/0123" is one
            if not p:
                continue
            m = _ONE.fullmatch(p)
            if m:
                head, wide = m.group(1), len(m.group(2))
                out.append(m.group(1) + m.group(2))
                continue
            last = _ONE.fullmatch(out[-1]) if out else None
            if _TAIL.fullmatch(p) and last and len(p) <= wide:             # "PB0923 & 0924"
                out.append(head + last.group(2)[:len(last.group(2)) - len(p)] + p)
                continue
            out.append(re.sub(r'\s+', ' ', p))
    return out


def _code(p):
    """what one piece is compared by"""
    if _ONE.fullmatch(p):
        return re.sub(r'\s+', '', p)
    m = _LEAD.match(p)
    if m and m.group(1) not in _NOT:
        return m.group(1) + m.group(2)
    m = _INNER.search(p)
    if m and m.group(1) not in _NOT:
        return (m.group(1) or m.group(2)) + m.group(3)
    m = _LONG.match(p)
    return m.group(1) if m else re.sub(r'\s+', '', p)


def _four(p):
    return re.sub(r'^(PB|ST)(\d{3})$', r'\g<1>0\2', p)          # 1D52: "PB958" is PB0958, their numbers have four figures


def keys(v):
    return [p for p in dict.fromkeys(_four(_code(p)) for p in _pieces(v)) if len(p) >= 2]


def key(v):
    k = keys(v)
    return '&'.join(sorted(k)) if k else re.sub(r'\s+', '', _up(v))


def _bare(p):
    m = _LEAD.match(p)
    return _four(m.group(1) + m.group(2) if m and m.end() == len(p) and m.group(1) not in _NOT else p)


def shown(v):
    return ' & '.join(_bare(p) for p in _pieces(v))


def same(a, b):
    k = [p for p in keys(a) if len(p) >= 3]
    bare = lambda x, y: bool(re.fullmatch(r'\d{4,}', x)) and re.sub(r'^[A-Z]+', '', y) == x      # "0958" on a paper is PB0958
    return bool(k) and any(p == q or bare(p, q) or bare(q, p) for p in keys(b) for q in k)


def used():
    """The project numbers of the quotations and the jobs: [{'k', 'no', 'quotes', 'valid', 'jobs', 'route'}], the one used last first."""
    import datetime
    import json
    import db_backend as db
    import quote_records
    today, out = datetime.date.today().isoformat(), {}

    def add(no, what, when, route, valid=False):
        for p in _pieces(no):
            k = _code(p)
            if len(k) < 3 or not re.search(r'\d', k):
                continue
            x = out.setdefault(k, {'k': k, 'no': k if re.fullmatch(r'[A-Z]{1,5}\d{3,}[A-Z]?', k) else p, 'quotes': 0, 'valid': 0, 'jobs': 0, 'route': '', 'quoteRoute': '', '_at': '', '_q': ''})
            x[what] += 1
            x['valid'] += bool(valid)
            if str(when or '') >= x['_at'] or not x['route']:
                x['route'] = route or x['route']
            x['_at'] = max(x['_at'], str(when or ''))
            if what == 'quotes' and route and (str(when or '') >= x['_q'] or not x['quoteRoute']):      # 1D63: the way its newest quotation goes, not its last job
                x['quoteRoute'], x['_q'] = route, str(when or '')
    with quote_records._conn() as c:
        rows = c.execute("SELECT payload::jsonb->>'project', payload::jsonb->>'origin', payload::jsonb->>'destination', payload::jsonb->>'validUntil', payload::jsonb->>'withdrawn', updated_at, payload::jsonb->>'alsoFor' "
                         "FROM bm_quote_records").fetchall()
    for no, a, b, until, gone, when, also in rows:
        if str(gone or '').lower() == 'true':
            continue
        try:
            more = [x for x in json.loads(also or '[]') if isinstance(x, str)]        # 1D49: the other project numbers it is for
        except ValueError:
            more = []
        for n in ([no] if no else []) + more:
            add(n, 'quotes', when, '%s to %s' % (a, b) if a and b else '', not until or until >= today)
    try:
        with db.connect() as c:
            rows = c.execute("SELECT payload::jsonb->'meta'->>'project', payload::jsonb->'meta'->>'origin', payload::jsonb->'meta'->>'destination', updated_at FROM quotation_documents").fetchall()
    except Exception:  # noqa: BLE001 — no job yet
        rows = []
    for no, a, b, when in rows:
        if no:
            add(no, 'jobs', when, '%s to %s' % (a, b) if a and b else '')
    got = sorted(out.values(), key=lambda x: x['_at'], reverse=True)
    for x in got:
        x.pop('_at')
        x.pop('_q')
    return got[:2000]
