"""1D44 (asked) · one project number, however it is typed: pb0958, PB 0958, PB-0958 and PB0958 are one project, in Quote Data and in the jobs.
web/project_no.js has the same rules (tests/python/test_v1d44.py compares them)."""
import re

_ONE = re.compile(r'([A-Z]{1,5})[\s._-]*(\d{2,}[A-Z]?)')
_TAIL = re.compile(r'\d+[A-Z]?')
_CUT = re.compile(r'\s*[,&;+\n]\s*|(?<=\d)\s+AND\s+(?=[A-Z0-9])|(?<=\d[A-Z])\s+AND\s+(?=[A-Z0-9])')


def _up(v):
    v = re.sub(r'[\u2010-\u2015]', '-', str('' if v is None else v).upper())
    return re.sub(r'\s*-\s*COPY\s*\d*$', '', v).strip()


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


def keys(v):
    return [p for p in dict.fromkeys(re.sub(r'\s+', '', p) for p in _pieces(v)) if len(p) >= 2]


def key(v):
    k = keys(v)
    return '&'.join(sorted(k)) if k else re.sub(r'\s+', '', _up(v))


def shown(v):
    return ' & '.join(_pieces(v))


def same(a, b):
    k = [p for p in keys(a) if len(p) >= 3]
    return bool(k) and any(p in k for p in keys(b))


def used():
    """The project numbers of the quotations and the jobs: [{'k', 'no', 'quotes', 'valid', 'jobs', 'route'}], the one used last first."""
    import datetime
    import db_backend as db
    import quote_records
    today, out = datetime.date.today().isoformat(), {}

    def add(no, what, when, route, valid=False):
        for p in _pieces(no):
            k = re.sub(r'\s+', '', p)
            if len(k) < 3 or not re.search(r'\d', k):
                continue
            x = out.setdefault(k, {'k': k, 'no': p, 'quotes': 0, 'valid': 0, 'jobs': 0, 'route': '', '_at': ''})
            x[what] += 1
            x['valid'] += bool(valid)
            if str(when or '') >= x['_at'] or not x['route']:
                x['route'] = route or x['route']
            x['_at'] = max(x['_at'], str(when or ''))
    with quote_records._conn() as c:
        rows = c.execute("SELECT payload::jsonb->>'project', payload::jsonb->>'origin', payload::jsonb->>'destination', payload::jsonb->>'validUntil', payload::jsonb->>'withdrawn', updated_at "
                         "FROM bm_quote_records").fetchall()
    for no, a, b, until, gone, when in rows:
        if no and str(gone or '').lower() != 'true':
            add(no, 'quotes', when, '%s to %s' % (a, b) if a and b else '', not until or until >= today)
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
    return got[:2000]
