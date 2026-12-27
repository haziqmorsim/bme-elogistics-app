"""1D13 · The budget of a job, what is left of it, and moving what is left to another job.

    budget    = what was given to the job + what other jobs gave it − what it gave away
    used      = the approved supplier's quote, incl. SST; once the approved invoices of the job come to more, the invoices
    expected  = the lowest complete quote while nothing is approved yet (shown, never taken off)
    left      = budget − used

One table, bm_job_budget_log: every line is one act ("set" or "move") with who, when and why — nothing in it is changed or
deleted, so the budget of a job can always be explained. It is kept apart from the job itself (quotation_documents): an
approved job is locked, its budget is not, and a job being typed in is not disturbed. Amounts are whole sen.

    listing()                             {job id: figures} of every job with a budget (the list of jobs)
    one(job)                              the figures of a job and its history
    set_budget(job, amount, note, actor)  what is given to the job (the moves stay)
    move(source, target, amount, note, actor)
"""
import datetime
import json
import re
import threading
import uuid
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import audit_actor
import db_backend as db

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
UUID = re.compile(r'[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}')
MOST = 100_000_000_000                # sen: RM 1,000,000,000.00
_ready = set()
_lock = threading.Lock()


class BudgetError(ValueError):
    pass


def _conn():
    c = db.connect(DB, timeout=15)
    if str(DB) not in _ready:
        with _lock:
            c.execute('CREATE TABLE IF NOT EXISTS bm_job_budget_log (id TEXT PRIMARY KEY, kind TEXT NOT NULL, job TEXT NOT NULL, '
                      'to_job TEXT NOT NULL DEFAULT \'\', sen BIGINT NOT NULL, note TEXT NOT NULL DEFAULT \'\', job_name TEXT NOT NULL DEFAULT \'\', '
                      'to_name TEXT NOT NULL DEFAULT \'\', by_id BIGINT, by_name TEXT NOT NULL DEFAULT \'\', at TEXT NOT NULL)')
            c.execute('CREATE INDEX IF NOT EXISTS idx_bm_job_budget_job ON bm_job_budget_log(job)')
            c.execute('CREATE INDEX IF NOT EXISTS idx_bm_job_budget_to ON bm_job_budget_log(to_job)')
            c.commit()
            _ready.add(str(DB))
    return c


def _job(v, what='job'):
    s = str(v or '').strip().lower()
    if not UUID.fullmatch(s):
        raise BudgetError('Choose the %s' % what)
    return s


def sen(v):
    """"12,500.50" / "RM 12500.5" → 1250050, or BudgetError."""
    t = re.sub(r'(?i)^\s*(?:rm|myr)|[,\s]', '', str('' if v is None else v))
    try:
        d = Decimal(t)
    except InvalidOperation:
        raise BudgetError('Type an amount in RM, e.g. 50,000.00') from None
    if not d.is_finite():
        raise BudgetError('Type an amount in RM, e.g. 50,000.00')
    n = int((d * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if n < 0:
        raise BudgetError('An amount cannot be negative')
    if n > MOST:
        raise BudgetError('That amount is too large — check the figure')
    return n


rm = lambda n: round(n / 100, 2)                              # noqa: E731
said = lambda n: 'RM ' + format(n / 100, ',.2f')              # noqa: E731


def _note(v):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:300]


def _log(c, job=None):
    sql = 'SELECT id,kind,job,to_job,sen,note,job_name,to_name,by_name,at FROM bm_job_budget_log'
    rows = c.execute(sql + (' WHERE job=? OR to_job=?' if job else '') + ' ORDER BY at,id', (job, job) if job else ()).fetchall()
    return [dict(zip(('id', 'kind', 'job', 'to', 'sen', 'note', 'jobName', 'toName', 'by', 'at'), [x if i != 4 else int(x) for i, x in enumerate(r)])) for r in rows]


def balance(log, job):
    """(given, moved in, moved out, is there a budget at all) in sen."""
    given = came = went = 0
    for x in log:
        if x['kind'] == 'set' and x['job'] == job:
            given = x['sen']
        elif x['kind'] == 'move' and x['to'] == job:
            came += x['sen']
        elif x['kind'] == 'move' and x['job'] == job:
            went += x['sen']
    return given, came, went, bool(given or came or went)


def _label(number, project):
    import job_numbers
    return ' · '.join(x for x in (job_numbers.display(number or ''), str(project or '').strip()) if x)[:160] or 'Job'


def _jobs(c, ids):
    """{id: {name, status, used, usedBy, expected, expectedBy}} for these jobs (their amounts only, not the whole documents)."""
    import quotation_board
    import quotation_templates
    out = {}
    ids = [i for i in dict.fromkeys(ids) if i]
    for at in range(0, len(ids), 200):
        part = ids[at:at + 200]
        marks = ','.join('?' * len(part))
        for jid, body in c.execute("SELECT id, jsonb_build_object('n', p->>'quotationNumber', 'project', p->'meta'->>'project', 'customer', p->'meta'->>'customer', "
                                   "'destination', p->'meta'->>'destination', 'totals', p->'totals', 'selectedSupplierId', p->>'selectedSupplierId', "
                                   "'managementDecision', p->'managementDecision', 'finalizedAt', p->>'finalizedAt')::text "
                                   "FROM (SELECT id, payload::jsonb AS p FROM quotation_documents WHERE id IN (%s)) q" % marks, tuple(part)).fetchall():
            d = json.loads(body)
            if not isinstance((d.get('totals') or {}).get('suppliers'), list):       # saved before 1C65: worked out from the lines
                row = c.execute('SELECT payload FROM quotation_documents WHERE id=?', (jid,)).fetchone()
                d['totals'] = quotation_templates.doc_totals(json.loads(row[0])) if row else {}
            sup = [s for s in (d.get('totals') or {}).get('suppliers') or [] if isinstance(s, dict)]
            state = quotation_board.current_status(d)
            chosen = next((s for s in sup if s.get('id') == d.get('selectedSupplierId')), None) if d.get('selectedSupplierId') else None
            whole = sorted((s for s in sup if s.get('complete') and (s.get('gross') or 0) > 0), key=lambda s: s['gross'])
            beside = float((d.get('totals') or {}).get('services') or 0)            # lorry, fumigation, insurance beside the comparison
            cents = lambda s: int(round((float(s.get('gross') or 0) + beside) * 100))      # noqa: E731
            out[jid] = {'name': _label(d.get('n'), d.get('project')), 'project': d.get('project') or '', 'customer': d.get('customer') or '', 'destination': d.get('destination') or '',
                        'status': state, 'quote': cents(chosen) if chosen else 0, 'supplier': (chosen or {}).get('name') or '',
                        'expected': cents(whole[0]) if whole and not chosen else 0, 'expectedBy': whole[0].get('name') or '' if whole and not chosen else '', 'invoiced': 0, 'invoices': 0}
    for jid, body in _invoices(c, list(out)):
        rec = json.loads(body)
        if rec.get('workflowStage') != 'COO_APPROVED' or jid not in out:
            continue
        out[jid]['invoiced'] += _billed(rec)
        out[jid]['invoices'] += 1
    return out


def _billed(rec):
    """An approved invoice in sen, incl. SST: its fees (checked in RM); the printed SST only when the printed net is the same
    money — a page that shows US dollars has its SST in dollars too."""
    from invoice_verification import numeric
    net = sum(numeric(x.get('netRM')) or 0 for x in rec.get('lines') or [] if isinstance(x, dict))
    s = rec.get('sourceSummary') or {}
    printed, sst = numeric(s.get('netRM')), numeric(s.get('sstRM'))
    return int(round((net + (sst if sst and sst > 0 and printed is not None and abs(printed - net) <= 1 else 0)) * 100))


def _invoices(c, ids):
    if not ids or not c.execute("SELECT to_regclass('bm_invoice_verifications')").fetchone()[0]:
        return []
    import payload_cache
    out = []
    have = {r[0] for r in c.execute('SELECT DISTINCT quote_id FROM bm_invoice_verifications').fetchall()}
    for jid in ids:
        if jid in have:
            out += [(jid, t) for t in payload_cache.payloads(c, 'bm_invoice_verifications', 'quote_id=?', (jid,), 'updated_at DESC,id')]
    return out


def figures(log, job, info):
    given, came, went, have = balance(log, job)
    info = info or {}
    used = max(info.get('quote') or 0, info.get('invoiced') or 0)
    budget = given + came - went
    return {'job': job, 'has': have, 'name': info.get('name') or '', 'status': info.get('status') or '', 'given': rm(given), 'in': rm(came), 'out': rm(went), 'budget': rm(budget),
            'used': rm(used), 'usedBy': 'invoices' if (info.get('invoiced') or 0) > (info.get('quote') or 0) else 'quote' if used else '', 'supplier': info.get('supplier') or '',
            'quote': rm(info.get('quote') or 0), 'invoiced': rm(info.get('invoiced') or 0), 'invoices': info.get('invoices') or 0,
            'expected': rm(info.get('expected') or 0), 'expectedBy': info.get('expectedBy') or '', 'left': rm(budget - used)}


def listing():
    with _conn() as c:
        log = _log(c)
        ids = list(dict.fromkeys([x['job'] for x in log] + [x['to'] for x in log if x['to']]))
        info = _jobs(c, ids)
    return {i: figures(log, i, info[i]) for i in ids if i in info}


def one(job):
    with _conn() as c:
        return _one(c, _job(job))


def _one(c, job):
    info = _jobs(c, [job]).get(job)
    if info is None:
        raise KeyError('Job not found')
    log = _log(c, job)
    return {**figures(log, job, info), 'log': [{**{k: x[k] for k in ('id', 'kind', 'job', 'to', 'note', 'jobName', 'toName', 'by', 'at')}, 'amount': rm(x['sen'])}
                                               for x in reversed(log)][:200]}


def _add(c, kind, job, to, n, note, names, actor, key=''):
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')
    c.execute('INSERT INTO bm_job_budget_log(id,kind,job,to_job,sen,note,job_name,to_name,by_id,by_name,at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
              (key or str(uuid.uuid4()), kind, job, to, n, note, names[0], names[1], (actor or {}).get('id'), audit_actor.actor_name(actor), now))


def set_budget(job, amount, note='', actor=None, was=None):
    """was: the amount the person saw — refused when somebody else changed it meanwhile."""
    job, n, note = _job(job), sen(amount), _note(note)
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')
        info = _jobs(c, [job]).get(job)
        if info is None:
            raise KeyError('Job not found')
        log = _log(c, job)
        given, came, went, have = balance(log, job)
        if any(x['kind'] == 'set' and x['job'] == job for x in log) and n == given:
            return _one(c, job)   # 1D21: it is this amount already (also when the answer of the first Save was lost)
        if was is not None and sen(was) != given:
            raise BudgetError('Somebody else changed this budget meanwhile (now %s) — look at it again' % said(given))
        if n + came - went < 0:
            raise BudgetError('%s of this budget was transferred to other jobs already — it cannot be less than %s' % (said(went), said(went - came)))
        _add(c, 'set', job, '', n, note, (info['name'], ''), actor)
        audit_actor.log_event(c, 'quotation', job, 'BUDGET_SET', actor, before={'budget': rm(given)} if have else None, after={'budget': rm(n)}, detail={'job': info['name'], 'note': note})
        return _one(c, job)


def give_back(c, job, name, actor=None):
    """The job is being deleted (same transaction): what other jobs gave it and it still has goes back to them."""
    if not c.execute("SELECT to_regclass('bm_job_budget_log')").fetchone()[0]:
        return []
    log = _log(c, job)
    given, came, went, have = balance(log, job)
    net = {}
    for x in log:
        if x['kind'] == 'move':
            other, n = (x['job'], x['sen']) if x['to'] == job else (x['to'], -x['sen'])
            net[other] = net.get(other, 0) + n
    room, out = given + came - went, []
    alive = _jobs(c, [o for o, n in net.items() if n > 0])
    for other, n in net.items():
        n = min(n, room)
        if n > 0 and other in alive:
            _add(c, 'move', job, other, n, 'Given back — the job was deleted', (name, alive[other]['name']), actor)
            audit_actor.log_event(c, 'quotation', other, 'BUDGET_MOVED_IN', actor, detail={'amount': rm(n), 'from': name, 'to': alive[other]['name'], 'note': 'the job was deleted'})
            room -= n
            out.append({'job': other, 'name': alive[other]['name'], 'amount': rm(n)})
    return out


def move(source, target, amount, note='', actor=None, key=''):
    """key: the number the page gave this transfer — sent again (its answer was lost), the money is not moved a second time."""
    source, target = _job(source), _job(target, 'job to transfer it to')
    n, note = sen(amount), _note(note)
    if source == target:
        raise BudgetError('Choose another job — this is the same one')
    if n <= 0:
        raise BudgetError('Type the amount to transfer')
    with _conn() as c:
        c.execute('BEGIN IMMEDIATE')                          # one money move at a time: two people cannot give the same ringgit away twice
        info = _jobs(c, [source, target])
        if source not in info or target not in info:
            raise KeyError('Job not found')
        if key and c.execute("SELECT 1 FROM bm_job_budget_log WHERE id=? AND kind='move' AND job=? AND to_job=?", (key, source, target)).fetchone():
            return {'from': _one(c, source), 'to': {k: v for k, v in _one(c, target).items() if k != 'log'}}
        f = figures(_log(c, source), source, info[source])
        if not f['has']:
            raise BudgetError('This job has no budget yet')
        left = int(round(f['left'] * 100))
        if n > left:
            raise BudgetError('Only %s is left on this job' % said(max(0, left)) if left > 0 else 'Nothing is left on this job to transfer')
        _add(c, 'move', source, target, n, note, (info[source]['name'], info[target]['name']), actor, key)
        for who, what in ((source, 'BUDGET_MOVED_OUT'), (target, 'BUDGET_MOVED_IN')):
            audit_actor.log_event(c, 'quotation', who, what, actor, detail={'amount': rm(n), 'from': info[source]['name'], 'to': info[target]['name'], 'note': note})
        return {'from': _one(c, source), 'to': {k: v for k, v in _one(c, target).items() if k != 'log'}}
