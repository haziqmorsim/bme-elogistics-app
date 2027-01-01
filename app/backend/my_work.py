"""BoilerMech 1D34 · what waits for the person who is signed in, from the records themselves (the notices keep the last 30 only: a job sent
three weeks ago and never approved was not in them any more). Read when the Approvals panel is opened, nothing is stored.

    build(user, allowed) -> [{'key', 'n', 'rows': [{'id', 'no', 'text', 'days'}]}]   the most urgent first, rows: the oldest first
    invoices_of(records) -> {job id: {'n', 'state', 'net'}}                            'checking' · 'approved' · 'journey'
"""
import datetime
import re

import job_numbers

LATE_INVOICE = 14        # days after the approval
ENDS_IN = 7
ROWS = 4


def _day(v):
    try:
        d = datetime.datetime.fromisoformat(str(v or '').replace('Z', '+00:00'))
    except ValueError:
        return None
    if d.tzinfo:
        d = d.astimezone(datetime.timezone(datetime.timedelta(hours=8)))
    return d.date()


def _ago(v, today):
    d = _day(v)
    return max(0, (today - d).days) if d else None


def _firm(v):
    return re.sub(r'[^A-Z0-9]|SDN|BHD', '', str(v or '').upper())


def invoices_of(records):
    """The invoices of each job in short: one still being checked says so, else approved, else all of them in Journey."""
    out = {}
    for r in records or []:
        k = r.get('quoteId')
        if not k or str(r.get('supplierId') or '').startswith('svc:'):      # 1D79: the fumigation's invoice: the supplier's own is still to come
            continue
        x = out.setdefault(k, {'n': 0, 'open': 0, 'posted': 0, 'net': 0.0})
        x['n'] += 1
        x['net'] = round(x['net'] + (r.get('net') or 0), 2)
        x['open'] += r.get('workflowStage') != 'COO_APPROVED'
        x['posted'] += bool(r.get('posted'))
    return {k: {'n': x['n'], 'net': x['net'], 'state': 'checking' if x['open'] else 'journey' if x['posted'] == x['n'] else 'approved'} for k, x in out.items()}


def _group(key, rows):
    rows = sorted(rows, key=lambda r: -(r.get('days') if r.get('days') is not None else -1))
    return {'key': key, 'n': len(rows), 'rows': rows[:ROWS]}


def build(user, allowed, sources, today=None):
    """sources: {'jobs', 'orders', 'prices', 'quotes', 'invoices'} — functions, called only for a page this person may use; one that fails
    leaves its line out."""
    today = today or job_numbers.today()
    uid, out = str(user.get('id') or ''), []

    def get(name):
        try:
            return sources[name]() or []
        except Exception:  # noqa: BLE001 — a page that cannot be read is no reason to show nothing at all
            return None

    jobs = get('jobs') if allowed('quotation', 'view') else None
    if jobs is not None:
        row = lambda x, at: {'id': x['id'], 'no': job_numbers.text(x.get('quotationNumber') or ''), 'text': x.get('project') or x.get('customer') or '', 'days': _ago(at, today)}   # noqa: E731
        if user.get('approver'):
            out.append(_group('approve', [row(x, x.get('statusAt') or x.get('updatedAt')) for x in jobs if x.get('status') in ('Manager Review', 'COO Review')]))
        out.append(_group('back', [row(x, x.get('statusAt') or x.get('updatedAt')) for x in jobs if x.get('returned') and str(x.get('createdById') or '') == uid]))
    if allowed('quotedata', 'edit'):
        out.append(_group('prices', [{'id': x['id'], 'no': x.get('no') or '', 'text': x.get('supplier') or (x.get('answer') or {}).get('company') or '', 'days': _ago((x.get('answer') or {}).get('at') or x.get('updatedAt'), today)}
                                     for x in get('prices') or [] if x.get('status') == 'answered']))
    if allowed('workorder', 'edit'):
        orders = get('orders') or []
        row = lambda o, at: {'id': o['id'], 'no': o.get('woNo') or '', 'text': o.get('supplier') or '', 'days': _ago(at, today)}   # noqa: E731
        out.append(_group('issue', [row(o, o.get('createdAt')) for o in orders if o.get('status') == 'Draft' and o.get('source')]))
        out.append(_group('sign', [row(o, o.get('issuedAt')) for o in orders if o.get('status') == 'Issued' and not o.get('signed')]))
    if allowed('quotedata', 'edit'):
        quotes = [x for x in get('quotes') or [] if x.get('state') == 'Valid']
        lane = lambda x: (_firm(x.get('supplier')), str(x.get('origin') or '').lower(), str(x.get('destination') or '').lower(), x.get('mode') or '')   # noqa: E731
        last = {}
        for x in quotes:
            last[lane(x)] = max(last.get(lane(x), ''), str(x.get('validUntil') or '9999'))
        ends = []
        for x in quotes:
            u = _day(x.get('validUntil'))
            if u and not x.get('future') and 0 <= (u - today).days <= ENDS_IN and last[lane(x)] <= str(x.get('validUntil')):      # no newer one of the same supplier
                ends.append({'id': x['id'], 'no': x.get('supplier') or '', 'text': '%s → %s' % (x.get('origin') or '', x.get('destination') or ''), 'days': -(u - today).days})
        out.append(_group('ending', ends))
    if jobs is not None and allowed('verification', 'view'):
        invs = get('invoices')
        if invs is not None:
            have = {r.get('quoteId') for r in invs}
            row = lambda x: {'id': x['id'], 'no': job_numbers.text(x.get('quotationNumber') or ''), 'text': x.get('project') or '', 'days': _ago(x.get('approvedAt'), today)}   # noqa: E731
            out.append(_group('noinvoice', [r for x in jobs if x.get('status') == 'Finalized' and x['id'] not in have for r in [row(x)] if (r['days'] or 0) >= LATE_INVOICE]))
    return [g for g in out if g['n']]
