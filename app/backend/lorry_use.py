"""1D25 · Lorry Quotes: how many of a haulier's lorries the jobs use.

A line of a lorry quotation says how many lorries of that kind the haulier can give ("Lorries" 5). A job whose rate was
taken from that line uses some of them. Nothing is written into the quotation: what is used is worked out from the jobs
each time the page is read, so a job that is changed, given to another supplier or deleted gives its lorries back by
itself.

    used      jobs approved, with the haulier they were given to
    planned   jobs still being compared: they may take the lorries, or another haulier
    back      a job gives its lorries back after its delivery date, or once the haulier's invoice for it is approved
"""
import datetime
import json
import math
import re

import db_backend as db
import payload_cache
import quotation_board

APPROVED = ('Manager Approved', 'COO Review', 'Finalized')
MAX_JOBS = 12          # the jobs named on one line
_WORDS = re.compile(r'[^A-Z0-9]+')


def _num(v):
    try:
        x = float(re.sub(r'[^\d.]', '', str(v if v is not None else '')) or 0)
    except ValueError:
        return 0
    return x if math.isfinite(x) and x > 0 else 0


def _key(v):
    return _WORDS.sub(' ', str(v or '').upper()).strip()


def lorries_of(qty, uom, trips, days, said=None):
    """How many lorries a quantity is: 6 trips of a job of 3 trips are 2 lorries. A quantity that is not a multiple of the
    trips keeps the number the rate was taken for."""
    u, q = str(uom or '').strip().upper(), _num(qty)
    said = int(_num(said)) or 1
    if u in ('TRIP', 'TRIPS', 'PER TRIP') or u in ('DAY', 'DAYS', 'PER DAY'):
        base = max(1, _num(trips) if u.find('TRIP') >= 0 else _num(days))
        n = q / base
        return int(n) if n >= 1 and n == int(n) and n <= 999 else said
    if u in ('LORRY', 'LORRIES', 'UNIT', 'LOT') and q == int(q) and 1 <= q <= 999:
        return int(q)
    return said


def _of_doc(doc):
    """The lorries of one job that were taken from Lorry Quotes."""
    import job_numbers
    import workorders
    meta = doc.get('meta') if isinstance(doc.get('meta'), dict) else {}
    approved = quotation_board.current_status(doc) in APPROVED
    sel = str(doc.get('selectedSupplierId') or '')
    sups = [s for s in doc.get('suppliers') or [] if isinstance(s, dict) and s.get('id')]
    if approved and not sel and len([s for s in sups if str(s.get('name') or '').strip()]) != 1:
        sups = []                                      # approved, but not said for whom: not counted
    trips, days = meta.get('trips'), meta.get('days')
    found = {}

    def add(sid, quote, line, vehicle, route, n):
        k = (sid, quote, line, _key(vehicle), _key(route))
        found[k] = found.get(k, 0) + n

    for s in sups:
        if sel and s['id'] != sel:
            continue
        for sec in doc.get('sections') or []:
            for row in (sec.get('rows') if isinstance(sec, dict) else None) or []:
                b = ((row.get('bids') if isinstance(row, dict) else None) or {}).get(s['id'])
                q = b.get('quote') if isinstance(b, dict) else None
                if not isinstance(q, dict) or q.get('src') != 'lq' or b.get('notApplicable') or not _num(b.get('rate')):
                    continue
                add(str(s['id']), str(q.get('id') or ''), str(q.get('lineId') or ''), q.get('vehicle'), q.get('route'),
                    lorries_of(b.get('qty'), b.get('uom'), trips, days, q.get('lorries')))
    # the hauliers beside the comparison ("Lorry transport"): the one that counts once approved, each of them before
    svc = workorders._svc_counted(doc) if approved else [x for x in doc.get('services') or [] if isinstance(x, dict)]
    for x in svc:
        if x.get('src') == 'lq' and _num(x.get('rate')):
            add(workorders._svc_key(x.get('supplier')), str(x.get('srcId') or ''), str(x.get('srcLine') or ''), x.get('srcVehicle') or x.get('name'), '',
                lorries_of(x.get('qty'), x.get('uom'), trips, days, x.get('lorries')))
    no = doc.get('quotationNumber') or ''
    base = {'job': str(doc.get('id') or ''), 'no': job_numbers.display(no) or no, 'project': str(meta.get('project') or '')[:80],
            'end': str(meta.get('deliveryDate') or '')[:10], 'state': 'used' if approved else 'planned'}
    return [dict(base, sup=k[0], quote=k[1], line=k[2], vehicle=k[3], route=k[4], n=n) for k, n in found.items() if k[1]]


def index():
    """{'names': every supplier named on a job, 'uses': the lorries the jobs took} — a compact copy, built again only when
    a job changes (the Lorry Quotes page read every job in full before, each time it was opened)."""
    import snapshots

    def build(conn):
        names, seen, uses = [], set(), []
        for text in payload_cache.payloads(conn, 'quotation_documents'):
            try:
                doc = json.loads(text or '{}')
            except ValueError:
                continue
            for x in doc.get('suppliers') or []:
                v = ' '.join(str(x.get('name') or '').split()) if isinstance(x, dict) else ''
                if 2 <= len(v) <= 60 and v.upper() not in seen:
                    seen.add(v.upper())
                    names.append(v)
            try:
                uses += _of_doc(doc)
            except Exception:   # noqa: BLE001 — one odd old job never stops the page
                continue
        return {'names': names[:400], 'uses': uses}
    with db.connect(quotation_board.DB, timeout=15) as conn:
        return snapshots.cached(conn, 'lorry_use_1d25',
            "SELECT md5(coalesce(string_agg(id || '@' || updated_at || '#' || length(payload), ',' ORDER BY id),'')) FROM quotation_documents", (), build)


def _invoiced():
    """(job, supplier) whose invoice was approved: the lorries have done that job."""
    try:
        with db.connect(quotation_board.DB, timeout=15) as conn:
            rows = conn.execute("SELECT DISTINCT quote_id, supplier_id FROM bm_invoice_verifications WHERE payload LIKE ? OR payload LIKE ?",
                                ('%"workflowStage":"COO_APPROVED"%', '%"workflowStage": "COO_APPROVED"%')).fetchall()
        return {(str(r[0]), str(r[1])) for r in rows}
    except Exception:   # noqa: BLE001 — no invoice was ever checked here
        return set()


def usage(quotes, uses, today=None, done=None):
    """{quotation id: {line id: {'used', 'planned', 'jobs': [{job, no, project, n, state, end}]}}}. The line is found by its id; a line
    typed anew since then by its lorry (and its route, when the lorry is on several)."""
    today = today or (datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat())
    done = _invoiced() if done is None and uses else done or set()
    at = {str(q.get('id')): q.get('lines') or [] for q in quotes}
    out = {}
    for u in uses:
        lines = at.get(u['quote'])
        if not lines or (u.get('end') and u['end'] < today) or (u['job'], u['sup']) in done:
            continue
        hit = next((l for l in lines if u['line'] and l.get('id') == u['line']), None)
        if not hit and u.get('vehicle'):
            same = [l for l in lines if _key(l.get('vehicle')) == u['vehicle']] or [l for l in lines if _key(l.get('vehicle')) and _key(l.get('vehicle')) in u['vehicle']]
            route = lambda l: _key('%s → %s' % (l.get('from') or '', l.get('to') or ''))
            hit = next((l for l in same if u.get('route') and route(l) == u['route']), None) or (same[0] if same else None)
        if not hit:
            continue
        x = out.setdefault(u['quote'], {}).setdefault(hit['id'], {'used': 0, 'planned': 0, 'jobs': []})
        x[u['state']] += u['n']
        x['jobs'].append({k: u[k] for k in ('job', 'no', 'project', 'n', 'state', 'end')})
    for lines in out.values():
        for x in lines.values():
            x['jobs'].sort(key=lambda j: (j['state'] != 'used', str(j['no'])))
            x['jobs'] = x['jobs'][:MAX_JOBS]
    return out
