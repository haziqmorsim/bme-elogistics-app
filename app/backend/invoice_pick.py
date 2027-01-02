"""BoilerMech 1D85 (asked) · AI Verification, "Scan invoice": the person says which job the invoice is for and which supplier of it sent the
invoice, then the paper comes. The system takes no job by itself: what it reads on the paper is held against what was chosen.

    jobs()                  the jobs to choose from: who may send an invoice for each, its work orders, the invoices it has already
    weigh(found, chosen)    does the paper speak for another job, or for another supplier of this job? {'c': that one, 'why': ...} or None
                            why: 'work' (our work order is printed), 'job' (our job number), 'project' (another project number), 'fees' (the fees
                            are those of the other job), 'supplier' (the same job, but the name on the paper is the other supplier's)
"""
import job_numbers


def jobs():
    """Light and read only: names and numbers, no prices."""
    import invoice_verification as iv
    import quotation_board
    index = {d.get('id'): d for d in iv.quotation_index()}
    have, orders = {}, {}
    for r in iv.invoices_brief():
        have.setdefault(r.get('quoteId'), []).append({'ref': r.get('invoiceRef') or '', 'supplierId': r.get('supplierId') or '', 'stage': r.get('workflowStage') or '', 'id': r.get('id')})
    try:
        import workorders
        for o in workorders.list_orders():
            src = o.get('source') or {}
            if src.get('kind') == 'quotation' and src.get('id') and o.get('status') != 'Cancelled':
                orders.setdefault(src['id'], []).append(str(o.get('woNo') or ''))
    except Exception:  # noqa: BLE001 — without the work orders the jobs are found by their other numbers
        pass
    out = []
    for d in quotation_board.list_docs():
        x = index.get(d['id']) or {}
        won = x.get('winner') if x.get('finalized') else ''
        sups = []
        for s in x.get('suppliers') or []:
            if won and s['id'] != won and not s.get('service'):      # an approved job takes the invoices of its supplier, and of who does a service beside it
                continue
            if not str(s.get('name') or '').strip():
                continue
            sups.append({'id': s['id'], 'name': s['name'], 'role': 'chosen' if s['id'] == won else 'service' if s.get('service') else '', **({'what': s['what']} if s.get('what') else {})})
        inv = have.get(d['id']) or []
        out.append({'id': d['id'], 'quotationNumber': job_numbers.display(d.get('quotationNumber') or ''), 'formerNumbers': [job_numbers.display(n) for n in d.get('formerNumbers') or []],
                    'project': d.get('project') or '', 'customer': d.get('customer') or '', 'origin': d.get('origin') or '', 'destination': d.get('destination') or '',
                    'direction': d.get('direction') or '', 'status': d.get('status') or '', 'approvedAt': d.get('approvedAt') or '', 'updatedAt': d.get('updatedAt') or '',
                    'suppliers': sups, 'workOrders': [n for n in orders.get(d['id']) or [] if n], 'invoices': inv,
                    # the supplier of the approved job has not sent his invoice yet
                    'waiting': bool(won) and not any(r['supplierId'] == won for r in inv)})
    return out


def weigh(found, chosen):
    """found: the candidates of invoice_verification.suggest_quotations, the best first; chosen: the same figures of what the person chose."""
    if not chosen:
        return None
    n = chosen.get('feeCount') or 0
    for c in found or []:
        same_job = c['quotationId'] == chosen['quotationId']
        if same_job and c['supplierId'] == chosen['supplierId']:
            continue
        if same_job:
            if c['nameScore'] >= .8 and chosen['nameScore'] < .5:
                return {'c': c, 'why': 'supplier'}
            continue
        if c['nameScore'] < .5 and not c['workLink']:
            continue
        if c['workLink'] and not chosen['workLink']:
            return {'c': c, 'why': 'work'}
        if c['jobPrinted'] and not chosen['jobPrinted']:
            return {'c': c, 'why': 'job'}
        if c['projectMatch'] and chosen['projectOther']:
            return {'c': c, 'why': 'project'}
        if n and not chosen['workLink'] and not chosen['jobPrinted'] and c['projectMatch'] == chosen['projectMatch'] and not c['projectOther'] \
                and c['feeMatches'] >= max(2, .6 * n) and c['feeMatches'] >= chosen['feeMatches'] + 2 and chosen['feeMatches'] <= .34 * n:
            return {'c': c, 'why': 'fees'}
    return None
