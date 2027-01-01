"""1D80 · One invoice for several jobs. A haulier sends one invoice for his trips of a month, and every trip is another job; an invoice could be
checked against one job only, so the other trips were "not in the quotation" and went into Journey under the wrong project.

    suggest(invoice)       the job of each fee, as far as its row and the jobs say so. Nothing is written
    create(data, actor)    one check for each job, with the fees of that job: all of them, or none
    undo(group, actor)     takes the checks back while all of them are still with the person who prepares them

Each check is an ordinary one from then on (reasons, proof, approval, Journey): it knows that it is a part ('split'), what the whole invoice is, and
which fees had no job. The amounts of the parts always add up to the invoice."""
import re
import uuid

import db_backend as db
import invoice_verification as iv
import place_same

MAX_PARTS = 40
SHOWN = 80                                    # jobs offered for a fee
_TO = re.compile(r'\b(?:to|ke)\s+([^\d(/,;]{3,60})', re.I)
_TYPED = re.compile(r'\b(?:trip|lorry|transport(?:ation)?|trailer|low\s*(?:loader|bed)|haulage|delivery|truck)\b', re.I)


# ── which job is each fee for? ────────────────────────────────────────────────────────────────
def _fee(f):
    """what a row says: its words, the project numbers on it, from where to where, the size of the lorry, the amount"""
    row = ' '.join(str(f.get(k) or '') for k in ('rawText', 'description', 'deliveryOrderRefs', 'vehicleRegistration'))
    route = ((f.get('aiInterpretation') or {}) if isinstance(f.get('aiInterpretation'), dict) else {}).get('route') or {}
    desc = str(f.get('description') or '')
    to = str(f.get('dest') or route.get('destination') or '') or (_TO.search(desc).group(1).strip() if _TO.search(desc) else '')
    return {'row': row, 'desc': desc, 'keys': set(iv._project_keys([row])), 'words': {iv._key(w) for w in re.split(r'[\s,;:/()\[\]#]+', row)},
            'from': str(f.get('origin') or route.get('origin') or ''), 'to': to, 'size': set(iv.equipment_spec(' '.join([row, str(f.get('tonnage') or ''), str(f.get('lengthFt') or ''), str(f.get('container') or '')]))),
            'net': iv.numeric(f.get('netRM')), 'qty': iv.numeric(f.get('quantity')) or 1}


def _place(a, b):
    return place_same.place(a, b)[0] if a and b else None


def _fit(fee, job, q):
    """how well a fee fits one quoted fee of a job: (score, what speaks for it)"""
    s, why = 0.0, []
    there = [n for n in (_place(fee['to'], job['dest']), _place(fee['to'], q.get('description'))) if n is not None]
    if there:
        n = max(there)
        s += {3: .5, 2: .25, 1: .1}.get(n, -.35)
        if n >= 2:
            why.append(fee['to'])
    if fee['from'] and job['origin'] and _place(fee['from'], job['origin']) == 0 and not _place(fee['from'], q.get('description')):
        s -= .2
    size = set(iv.equipment_spec(' '.join(str(q.get(k) or '') for k in ('description', 'tonnage', 'container', 'lengthFt'))))
    if fee['size'] and size:
        units = {u for _, u in fee['size']} & {u for _, u in size}
        if fee['size'] & size:
            s += .2
            why.append(' '.join('%g%s' % x for x in sorted(fee['size'] & size)))
        elif units:
            s -= .25
    total, rate, net = q.get('total'), q.get('rate'), fee['net']
    want = [v for v in (total, rate * fee['qty'] if rate is not None else None) if v]
    if net and want:
        near = min(want, key=lambda v: abs(v - net))
        if abs(near - net) <= .02:
            s += .35
            why.append('the agreed price')
        elif abs(near - net) <= .15 * near:
            s += .12
        elif net > 2 * near or near > 2 * net:
            s -= .15
    if iv.match_score(fee['desc'], q.get('description')) >= .6 or _TYPED.search(str(q.get('description') or '')) and (fee['to'] or fee['size']):
        s += .1
    return s, why


def jobs_of(invoice, docs):
    """the jobs this supplier can send an invoice for: [{key, …, rows}], and the project numbers of every job"""
    name, out, known = iv.clean(invoice.get('supplier'), 160), [], set()
    for doc in docs:
        known |= set(doc.get('projects') or ())
        for sup in doc.get('suppliers') or []:
            if doc.get('finalized') and doc.get('winner') and doc['winner'] != sup['id'] and not sup.get('service'):
                continue
            if not iv.supplier_name_matches(name, sup.get('name')):
                continue
            out.append({'like': iv._supplier_name_score(name, '', sup.get('name')), 'key': '%s|%s' % (doc.get('id'), sup['id']), 'quotationId': doc.get('id'), 'supplierId': sup['id'], 'supplierName': sup.get('name') or '', 'quotationNumber': doc.get('quotationNumber') or '',
                        'project': doc.get('project') or '', 'projects': set(doc.get('projects') or ()), 'origin': doc.get('origin') or '', 'dest': doc.get('dest') or '', 'approved': bool(doc.get('finalized')),
                        'updatedAt': str(doc.get('updatedAt') or ''), 'also': sup.get('also'), 'rows': sup.get('rows') or []})
    if any(j['like'] >= .99 for j in out):                          # jobs under exactly this name: a name that is only like it is another company
        out = [j for j in out if j['like'] >= .99]
    return out, known


def suggest(invoice, docs=None, billed=None, links=None):
    """{several, jobs, fees}: several = the rows say by themselves that there is more than one job. Only a proposal: a person looks at every fee."""
    fees = [f for f in (invoice.get('fees') or [])[:iv.MAX_LINES] if isinstance(f, dict)]
    none = {'several': False, 'jobs': [], 'fees': []}
    if len(fees) < 2:
        return none
    jobs, known = jobs_of(invoice, iv.quotation_index() if docs is None else docs)
    if len(jobs) < 2:
        return none
    import job_numbers
    billed = _billed({j['quotationId'] for j in jobs}) if billed is None else billed
    said = [_fee(f) for f in fees]
    for j in jobs:
        j['own'] = {iv._key(j['quotationNumber']), iv._key(job_numbers.display(j['quotationNumber']))} - {''}
        j['room'] = {q['id']: max(1, round(q.get('qty') or 1)) - billed.get((j['quotationId'], j['supplierId'], q['id']), 0) for q in j['rows']}
    printed = {k for f in said for k in f['keys'] & known}
    links = links or iv.work_links
    linked = bool(links({'fees': [{'description': f['row']} for f in said]}))          # asked row by row only when there is something to find
    marks = []
    for i, f in enumerate(said):
        mine = f['keys'] & known
        link = links({'fees': [{'description': f['row']}]}) if linked else {}
        for j in jobs:
            s, why, mark = 0.0, [], False
            if mine:
                if not mine & j['projects']:
                    continue
                s, mark = 1.0, True
                why.append('%s is on this line' % sorted(mine & j['projects'])[0])
            if any(len(k) >= 5 and k in f['words'] for k in j['own']):
                s, mark = s + 1.0, True
                why.append('the job number is on this line')
            if link.get((j['quotationId'], j['supplierId'])) or j.get('also') and link.get((j['quotationId'], j['also'])):
                s, mark = s + .9, True
                why.append('its work order or D/O is on this line')
            best = max((_fit(f, j, q) + (q['id'],) for q in j['rows']), key=lambda x: x[0], default=(0.0, [], ''))
            marks.append((s + best[0] - (0 if j['approved'] else .1), i, j, best[2], why + best[1], mark))
    marks.sort(key=lambda m: -m[0])
    rank = {i: [m for m in marks if m[1] == i] for i in range(len(said))}
    got = {}
    for s, i, j, row, why, mark in marks:                              # the clearest first; a job takes no more trips than it has
        if i in got or s < .5:
            continue
        if row and j['room'].get(row, 1) <= 0 and not mark:
            continue
        other = max((m[0] for m in rank[i] if m[2]['key'] != j['key'] and not (m[3] and m[2]['room'].get(m[3], 1) <= 0)), default=0.0)
        got[i] = {'job': j['key'], 'sure': mark or s >= .8 and s - other >= .15, 'why': ', '.join(dict.fromkeys(why))}
        if row:
            j['room'][row] = j['room'].get(row, 1) - round(said[i]['qty'])
    used = {g['job'] for g in got.values()}
    several = len(printed) > 1 and len(used) > 1 or len({g['job'] for g in got.values() if g['sure']}) > 1
    order = {j['key']: n for n, j in enumerate(sorted(jobs, key=lambda j: (j['key'] not in used, not j['approved'], [-ord(c) for c in j['updatedAt'][:19]])))}
    shown = sorted(jobs, key=lambda j: order[j['key']])[:SHOWN]
    keep = {j['key'] for j in shown}
    return {'several': several, 'trips': sum(bool(f['to']) for f in said),
            'jobs': [{k: j[k] for k in ('key', 'quotationId', 'supplierId', 'supplierName', 'quotationNumber', 'project', 'dest', 'approved')} for j in shown],
            'fees': [{**got.get(i, {'job': '', 'sure': False, 'why': ''}), 'order': [k for k in dict.fromkeys(m[2]['key'] for m in rank[i] if m[0] > .2) if k in keep][:6]} for i in range(len(said))]}


def _billed(quote_ids):
    """how many invoice fees were checked against each quoted fee already: {(job, supplier, fee): n}"""
    import json
    import payload_cache
    out = {}
    with db.connect(iv.DB, timeout=15) as conn:
        iv._table(conn)
        rows = [json.loads(t) for t in payload_cache.payloads(conn, 'bm_invoice_verifications', order='created_at DESC', limit=3000)]
    for r in rows:
        if r.get('quoteId') in quote_ids:
            for x in r.get('lines') or []:
                if isinstance(x, dict) and x.get('quoteRowId'):
                    k = (r['quoteId'], r.get('supplierId'), x['quoteRowId'])
                    out[k] = out.get(k, 0) + max(1, round(iv.numeric(x.get('quantity')) or 1))
    return out


# ── one check for each job ─────────────────────────────────────────────────────────────────
def _money(shares, whole):
    """the sen that rounding leaves go to the largest part: the parts are the whole"""
    out = [round(x, 2) for x in shares]
    gap = round(whole - sum(out), 2)
    if gap and out:
        n = max(range(len(out)), key=lambda i: abs(out[i]))
        out[n] = round(out[n] + gap, 2)
    return out


def plan(data):
    """The parts of an invoice with their amounts, after everything that can be wrong was looked at. Nothing is written."""
    invoice = data.get('invoice')
    if not isinstance(invoice, dict) or not isinstance(invoice.get('fees'), list):
        raise ValueError('Reviewed OCR invoice is required')
    fees, parts, left = invoice['fees'], data.get('parts'), data.get('leftOut') or []
    if not 1 <= len(fees) <= iv.MAX_LINES:
        raise ValueError('Invoice must contain 1–100 fee lines')
    if not isinstance(parts, list) or not isinstance(left, list) or any(not isinstance(p, dict) or not isinstance(p.get('fees'), list) or not p['fees'] for p in parts):
        raise ValueError('Choose the job of every fee')
    if not 1 <= len(parts) <= MAX_PARTS or len(parts) == 1 and not left:
        raise ValueError('Choose at least two jobs to share an invoice (up to %d)' % MAX_PARTS)
    idx = [i for p in parts for i in p['fees']] + left
    if any(isinstance(i, bool) or not isinstance(i, int) for i in idx) or sorted(idx) != list(range(len(fees))):
        raise ValueError('Every fee needs one job, or has to be left out')
    keys = [(str(p.get('quoteId') or ''), str(p.get('supplierId') or '')) for p in parts]
    if len(set(keys)) < len(keys):
        raise ValueError('The same job is there twice')
    count = data.get('verifiedSourceFeeCount')
    if isinstance(count, bool) or count != len(fees):
        raise ValueError('Review all PDF pages and confirm the exact billable fee count')
    fixed = data.get('corrected') if isinstance(data.get('corrected'), dict) else {}
    net = [iv.numeric(fixed.get(str(i))) if str(i) in fixed else iv.numeric(f.get('netRM')) if isinstance(f, dict) else None for i, f in enumerate(fees)]
    if None in net:
        raise ValueError('Fee %d has no amount yet. Correct it first, then share the invoice' % (net.index(None) + 1))
    S = invoice.get('summary') if isinstance(invoice.get('summary'), dict) else {}
    whole, printed, sst = round(sum(net), 2), iv.numeric(S.get('netRM')), iv.numeric(S.get('sstRM'))
    if printed is not None and abs(printed - whole) > .03:
        raise ValueError('The fees add up to RM %s, the invoice says RM %s before SST. Correct the amounts first, then share the invoice' % (format(whole, ',.2f'), format(printed, ',.2f')))
    tax = iv.line_sst_allocation({'sourceSummary': {'sstRM': sst}, 'lines': [{'id': str(i), 'netRM': v, 'description': fees[i].get('description')} for i, v in enumerate(net)]}) if sst else {}
    groups = [p['fees'] for p in parts] + ([left] if left else [])
    sums = [round(sum(net[i] for i in g), 2) for g in groups]
    if sst:                                                       # the tax of each fee where it can be told, else by the amount
        taxes = _money([sum(tax[str(i)] for i in g) for g in groups] if tax else [sst * v / whole if whole else 0 for v in sums], sst)
    else:
        taxes = [0.0 if sst == 0 else None for _ in groups]
    return {'fees': fees, 'parts': [{'quoteId': k[0], 'supplierId': k[1], 'fees': p['fees'], 'net': n, 'sst': t} for p, k, n, t in zip(parts, keys, sums, taxes)], 'left': left, 'net': whole, 'sst': sst,
            'gross': iv.numeric(S.get('grossRM')), 'summary': S, 'amounts': net}


def create(data, actor):
    if not iv._preparer(actor):
        raise PermissionError('User role required to submit a new scanned invoice')
    ref = iv._validate_identity(data)
    P = plan(data)
    invoice, group = data['invoice'], str(uuid.uuid4())
    if data.get('duplicateOk') is not True:
        dup = iv.duplicates(ref, invoice.get('supplier') or '')
        if dup:
            raise ValueError('Invoice %s is already being checked. Open that review, or tick "This is a different invoice with the same number".' % ref)
    import json
    docs = {}
    with db.connect(iv.DB, timeout=15) as conn:
        for p in P['parts']:
            if p['quoteId'] not in docs:
                docs[p['quoteId']] = iv._quote(conn, p['quoteId'])
    jobs = []
    for p in P['parts']:
        p['id'] = str(uuid.uuid4())
        d = docs[p['quoteId']]
        meta = d.get('meta') or {}
        jobs.append({'id': p['id'], 'quoteId': p['quoteId'], 'quotationNumber': d.get('quotationNumber') or '', 'project': iv.clean(meta.get('projectNo') or meta.get('project'), 120), 'net': p['net'], 'fees': len(p['fees'])})
    split = {'id': group, 'of': len(jobs), 'net': P['net'], 'sst': P['sst'], 'gross': P['gross'], 'fees': len(P['fees']), 'parts': jobs,
             'left': [{'description': iv.clean(P['fees'][i].get('description'), 300), 'netRM': P['amounts'][i]} for i in P['left']]}
    calls = []
    for n, p in enumerate(P['parts'], 1):
        # what the page says about the whole invoice (one project, one route, weights) says nothing about the part: that comes from its job
        sub = {k: json.loads(json.dumps(v)) for k, v in invoice.items() if k not in ('fees', 'summary', 'shipment', 'origin', 'dest', 'shipmentMeasurements', 'defaultContainer', 'defaultContainerVerified', 'projectCandidates')}
        sub['fees'] = [json.loads(json.dumps(P['fees'][i])) for i in p['fees']]
        sub['summary'] = {**{k: v for k, v in P['summary'].items() if k not in ('netRM', 'sstRM', 'grossRM', 'evidence')}, 'netRM': p['net'], 'sstRM': p['sst'], 'grossRM': round(p['net'] + p['sst'], 2) if p['sst'] is not None else None,
                          'evidence': {'netRM': 'The fees of this job; the whole invoice is RM %s before SST' % format(P['net'], ',.2f')}}
        body = {**{k: v for k, v in data.items() if k not in ('parts', 'leftOut', 'corrected', 'invoice')}, 'quoteId': p['quoteId'], 'supplierId': p['supplierId'], 'invoice': sub, 'verifiedSourceFeeCount': len(sub['fees']), 'duplicateOk': True}
        calls.append((body, {'id': p['id'], 'split': {**split, 'nth': n}}))
    for body, part in calls:                                       # all of them or none: each is tried before the first one is kept
        iv.create(body, actor, part={**part, 'dry': True})
    made = []
    try:
        for body, part in calls:
            made.append(iv.create(body, actor, part=part))
    except Exception:
        with db.connect(iv.DB, timeout=15) as conn:
            for r in made:
                conn.execute('DELETE FROM bm_invoice_verifications WHERE id=?', (r['id'],))
            conn.commit()
        raise
    return {'records': [iv.annotate_blockers(r) for r in made], 'group': group}


def undo(group, actor):
    """Shared wrongly: the checks go away together and the invoice is scanned again. Only while nobody else has seen one of them."""
    import json
    with db.connect(iv.DB, timeout=20) as conn:
        iv._table(conn)
        rows = [json.loads(t) for (t,) in conn.execute("SELECT payload FROM bm_invoice_verifications WHERE payload::jsonb->'split'->>'id'=?", (str(group),)).fetchall()]
    if not rows:
        raise KeyError('Verification not found')
    if any(iv._stage(r) != 'USER_REVIEW' or r.get('workflowHistory') for r in rows):
        raise ValueError('One of these checks was sent to the manager already. Ask for it to be sent back, or correct it there')
    for r in rows:
        iv.delete_review(r['id'], actor)
    return {'deleted': [r['id'] for r in rows], 'invoiceRef': rows[0].get('invoiceRef')}


def stages(conn, rec):
    """where the other checks of the same invoice are: {id: stage}, '' = it was deleted"""
    import json
    ids = [p.get('id') for p in (rec.get('split') or {}).get('parts') or [] if p.get('id') and p.get('id') != rec.get('id')]
    if not ids:
        return {}
    got = {i: iv._stage(json.loads(t)) for i, t in conn.execute('SELECT id,payload FROM bm_invoice_verifications WHERE id IN (%s)' % ','.join('?' * len(ids)), tuple(ids)).fetchall()}
    return {i: got.get(i, '') for i in ids}


def siblings(rec):
    return {str(p.get('id')) for p in (rec.get('split') or {}).get('parts') or [] if p.get('id') and p.get('id') != rec.get('id')}
