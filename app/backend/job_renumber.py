"""1C85 · One-time renumbering by the month: every job numbered another way (J-12 kept as Q-12, or by the day as the first
copy of 1C85 did, J261217-01 kept as Q-26121701) becomes J<YYMM>-<nn> (kept as Q-<YYMM><nn>), and every quote record
(QR-0007, Q261217-03) becomes Q<YYMM>-<nn>.

  · The month is the job's own date (the date on the job — an imported job keeps the date of its quotation), else the day
    it was made; for a quote record, the day it was added (as a new one is numbered). Within a month, in date order, then
    in the order they were made.
  · A number already of the new kind is never changed; the new numbers never take one in use.
  · What carries a job number elsewhere is changed with it: invoice checks, work orders, transport requests, the jobs
    started from another job (basedOn), the rates a job took from a quote record (QR-…). The audit log and the
    notifications already sent keep the words they had.
  · The old numbers are kept with the job ("formerNumbers") so a search for J-12 or J261217-01 still finds it.
  · It runs once (bm_app_settings 'numbers_by_month_1C85'); a server of an earlier version on the same database still reads
    the new numbers (digits after Q-), so it never renumbers them.
run() → {'jobs': {old: new}, 'quotes': {old: new}} (empty when done before). Never raises into the server start."""
import datetime
import json
import re

import db_backend as db
import job_numbers

FLAG = 'numbers_by_month_1C85'
_JOB_KEYS = frozenset(('quotationNumber', 'quotationNumberReleased', 'jobNumber', 'jobNo'))
_JOB_PARENTS = frozenset(('job', 'quotation', 'source', 'basedOn', 'quote', 'jobs_of', 'revisions'))
_WO_NOTE = re.compile(r'(as quoted in |Based on job |\(as quoted in )Q-(\d{1,15})\b')
_DMY = re.compile(r'(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})')


def _day(v):
    """A date written on a job (2026-11-05, 05/11/2026) or a stored time (UTC) → the Malaysian day, or None."""
    s = str(v or '').strip()
    if not s:
        return None
    try:
        if 'T' in s or len(s) > 10:
            t = datetime.datetime.fromisoformat(s.replace('Z', '+00:00').replace(' ', 'T', 1))
            if t.tzinfo is None:
                t = t.replace(tzinfo=datetime.timezone.utc)
            return t.astimezone(job_numbers.MY_TZ).date()
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', s):
            return datetime.date.fromisoformat(s)
        m = _DMY.fullmatch(s)
        if m:
            return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None
    return None


def _ok_day(d):
    return d is not None and 2020 <= d.year <= 2099


def _dated_job(n):
    """numbered by the month already (Q-261201 = J2612-01)"""
    m = re.fullmatch(r'Q-(\d{6,7})', str(n or ''))
    return bool(m and job_numbers.monthly(m.group(1)))


def _dated_quote(n):
    return bool(re.fullmatch(r'Q\d{4}-\d{2,3}', str(n or '')))


def _order_no(n):
    """the old number as a sort key (Q-9 before Q-10; a day number by its digits)"""
    m = re.fullmatch(r'Q-(\d{1,15})', str(n or ''))
    return int(m.group(1)) if m else 0


def plan_jobs(rows):
    """rows: [(id, created_at, payload dict)] → {id: (old, new)} for the jobs not numbered by the month yet."""
    used = {int(p['quotationNumber'][2:]) for _, _, p in rows if _dated_job(p.get('quotationNumber'))}
    order = []
    for i, created, p in rows:
        if _dated_job(p.get('quotationNumber')):
            continue
        d = _day((p.get('meta') or {}).get('date'))
        if not _ok_day(d):
            d = _day(created)
        if not _ok_day(d):
            d = job_numbers.today()
        order.append((d, str(created or ''), _order_no(p.get('quotationNumber')), str(p.get('quotationNumber') or ''), i))
    out = {}
    for d, _, _, old, i in sorted(order):
        new = job_numbers.next_stored(used, d)
        used.add(int(new[2:]))
        out[i] = (old, new)
    return out


def plan_quotes(rows):
    """rows: [(id, created_at, payload dict)] → {id: (old, new)} for the quote records numbered the old way."""
    used = {p.get('recordNo') for _, _, p in rows if _dated_quote(p.get('recordNo'))}
    order = []
    for i, created, p in rows:
        if _dated_quote(p.get('recordNo')):
            continue
        d = _day(created) or _day(p.get('createdAt'))   # the day it was added, as a new record is numbered
        if not _ok_day(d):
            d = job_numbers.today()
        order.append((d, str(created or ''), str(p.get('recordNo') or ''), i))
    out = {}
    for d, _, old, i in sorted(order):
        pre = 'Q' + d.strftime('%y%m') + '-'
        seq = next(k for k in range(1, 100000) if pre + '%02d' % k not in used)
        new = pre + '%02d' % seq
        used.add(new)
        out[i] = (old, new)
    return out


def _walk(obj, jobs, quotes, parent=''):
    """The job numbers and quote record numbers in a stored document, changed by key — never free text."""
    changed = False
    if isinstance(obj, dict):
        jobby = parent in _JOB_PARENTS or obj.get('kind') == 'quotation'
        for k, v in list(obj.items()):
            if isinstance(v, (dict, list)):
                changed = _walk(v, jobs, quotes, k) or changed
            elif isinstance(v, str):
                if (k in _JOB_KEYS or (jobby and k == 'number') or k == 'project') and v in jobs:
                    obj[k] = jobs[v]
                    changed = True
                elif k in ('headNote', 'notes', 'jobNote') and 'Q-' in v and jobs:   # a work order's "as quoted in Q-73"
                    nv = _WO_NOTE.sub(lambda m: m.group(1) + jobs.get('Q-' + m.group(2), 'Q-' + m.group(2)), v)
                    if nv != v:
                        obj[k] = nv
                        changed = True
                elif k == 'ref' and v in quotes and (obj.get('src') == 'qr' or parent == 'quote'):
                    obj[k] = quotes[v]
                    changed = True
    elif isinstance(obj, list):
        for v in obj:
            changed = _walk(v, jobs, quotes, parent) or changed
    return changed


TABLES = (('quotation_documents', 'payload'), ('bm_invoice_verifications', 'payload'), ('bm_work_orders', 'payload'),
          ('bm_trip_requests', 'payload'), ('bm_deliveries', 'payload'))


def run(database=None):
    import quotation_board
    database = database or quotation_board.DB
    try:
        with db.connect(database, timeout=30) as c:
            c.execute('CREATE TABLE IF NOT EXISTS bm_app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL)')
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM bm_app_settings WHERE key=?', (FLAG,)).fetchone():
                c.rollback()
                return {'jobs': {}, 'quotes': {}}
            try:
                rows = [(i, cr, json.loads(p)) for i, p, cr in c.execute('SELECT id, payload, created_at FROM quotation_documents').fetchall()]
            except Exception:   # noqa: BLE001 — no jobs table yet
                rows = []
            try:
                qrows = [(i, cr, json.loads(p)) for i, p, cr in c.execute('SELECT id, payload, created_at FROM bm_quote_records').fetchall()]
            except Exception:   # noqa: BLE001
                qrows = []
            jplan, qplan = plan_jobs(rows), plan_quotes(qrows)
            jobs = {old: new for old, new in jplan.values() if old}
            quotes = {old: new for old, new in qplan.values() if old}
            for i, _, p in rows:
                if i in jplan:
                    old, new = jplan[i]
                    p['quotationNumber'] = new
                    if old:
                        p['formerNumbers'] = [x for x in (p.get('formerNumbers') or []) if x != old] + [old]
            for table, col in TABLES:
                try:
                    data = rows if table == 'quotation_documents' else [(i, None, json.loads(p)) for i, p in c.execute(f'SELECT id, {col} FROM {table}').fetchall()]
                except Exception:   # noqa: BLE001 — a table this copy does not have
                    continue
                for i, _, p in data:
                    hit = _walk(p, jobs, quotes)
                    if hit or (table == 'quotation_documents' and i in jplan):
                        c.execute(f'UPDATE {table} SET {col}=? WHERE id=?', (json.dumps(p, ensure_ascii=False, separators=(',', ':')) if table == 'quotation_documents' else json.dumps(p, ensure_ascii=False), i))
            for i, _, p in qrows:
                if i in qplan:
                    old, new = qplan[i]
                    p['recordNo'] = new
                    if old:
                        p['formerNumbers'] = [x for x in (p.get('formerNumbers') or []) if x != old] + [old]
                    c.execute('UPDATE bm_quote_records SET payload=? WHERE id=?', (json.dumps(p, ensure_ascii=False), i))
            try:   # the job summaries are made again with the new numbers
                c.execute('DELETE FROM bm_quote_template_summaries')
            except Exception:   # noqa: BLE001
                pass
            now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
            c.execute('INSERT INTO bm_app_settings(key, value, updated_at) VALUES(?,?,?)',
                      (FLAG, json.dumps({'jobs': len(jobs), 'quotes': len(quotes), 'map': {'jobs': jobs, 'quotes': quotes}}), now))
            try:
                import audit_actor
                audit_actor.log_event(c, 'numbering', FLAG, 'RENUMBER', {'id': None, 'displayName': 'System (numbers by the month)', 'role': 'system'},
                                      detail={'jobs': len(jobs), 'quotes': len(quotes)})
            except Exception:   # noqa: BLE001 — the renumbering does not depend on the log
                pass
            c.commit()
            return {'jobs': jobs, 'quotes': quotes}
    except Exception as exc:   # noqa: BLE001
        print('[Startup] Numbers by the month skipped:', type(exc).__name__, str(exc)[:240], flush=True)
        return {'jobs': {}, 'quotes': {}}
