"""1C43 · Hardening: problems seen in browsers, security headers, a smaller database (one audit event per editing
burst, old read notices tidied), no big downloads at every cloud start, a free number when two people save a new work
order at once. Runs against the TEST database only (BM_V157A_DB_TESTS=1). Synthetic data only."""
import json
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
WEB = APP / 'web'

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:300])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


srv = read('server.py')

# ── security headers on every answer ────────────────────────────────────────────────────────────────────────────
check('every answer: nosniff, same-origin framing, same-origin referrer (once each)',
      "self.send_header('X-Frame-Options','SAMEORIGIN')" in srv and "self.send_header('Referrer-Policy','same-origin')" in srv
      and "if b'\\r\\nx-content-type-options:' not in sent" in srv)

# ── problems seen in browsers ───────────────────────────────────────────────────────────────────────────────────
rep = read('web/bm_error_report.js')
check('the browser reports its own script errors, at most 5 per page, each once', "fetch('/api/client-errors'" in rep and 'sent>=5' in rep and 'seen.has(key)' in rep
      and 'function own(src)' in rep and 'unhandledrejection' in rep)
check('… on every signed-in page, first in the page', all('bm_error_report.js?v=1C' in read('web/' + p) for p in ('index.html', 'quotation_workbench.html', 'invoice_verification.html', 'admin.html', 'profile.html')))
check('reporting needs only view access; the list and clearing are for administrators',
      "if url=='/api/client-errors' and method=='POST':level='view'" in srv and "if url=='/api/admin/client-errors':" in srv
      and "if user.get('role')!='admin':return self.respond(403,{'error':'Only an administrator can clear this'})" in srv)
check('User Management shows them', 'id="problemsPanel"' in read('web/admin.html') and 'function loadProblems' in read('web/admin_usage.js'))

DBTEST = os.environ.get('BM_V157A_DB_TESTS') == '1'
if DBTEST:
    import client_errors as ce
    ce.clear()
    u = {'role': 'user', 'id': 7}
    a = ce.record({'message': 'TypeError: x is undefined (customer 12345678, someone@example.com)', 'source': 'https://host.example/web/a.js', 'line': 12,
                   'col': 3, 'page': 'https://host.example/index.html?x=1', 'view': 'quotation', 'stack': 'at f (https://host.example/a.js:12:3)', 'build': '1C43'}, u)
    b = ce.record({'message': 'TypeError: x is undefined (customer 12345678, someone@example.com)', 'source': 'https://host.example/web/a.js', 'line': 12,
                   'page': '/index.html', 'view': 'quotation'}, u)
    lst = ce.recent()
    check('the same error on the same day is counted, not stored again', a['id'] == b['id'] and len(lst) == 1 and lst[0]['count'] == 2, lst)
    check('… with the page, the place, the role — no host, no e-mail address, no long numbers', lst[0]['page'] == '/index.html' and lst[0]['source'] == '/web/a.js'
          and lst[0]['role'] == 'user' and '<e-mail>' in lst[0]['message'] and '12345678' not in lst[0]['message'], lst[0])
    try:
        ce.record({'message': ''}, u)
        check('an empty report is refused', False)
    except ValueError:
        check('an empty report is refused', True)
    ce.clear()
    check('cleared', ce.recent() == [])

# ── one audit event per editing burst ────────────────────────────────────────────────────────────────────────────
import audit_actor  # noqa: E402
au = read('backend/audit_actor.py')
check('quotation autosaves and work-order saves are one event per burst', 'coalesce_minutes=10)   # 1C43' in read('backend/quotation_board.py')
      and 'coalesce_minutes=10 if row else 0' in read('backend/workorders.py') and 'def log_event(conn,entity_type,entity_id,action,actor,before=None,after=None,detail=None,coalesce_minutes=0)' in au)
if DBTEST:
    import db_backend as db
    DBP = APP / 'postgresql_connection'
    eid = 'test-' + uuid.uuid4().hex[:10]
    who, other = {'id': 1, 'displayName': 'Tester'}, {'id': 2, 'displayName': 'Other'}
    with db.connect(DBP) as c:
        audit_actor._ensure(c)
        audit_actor.log_event(c, 'quotation', eid, 'EDIT', who, before={'v': 1}, after={'v': 2}, coalesce_minutes=10)
        audit_actor.log_event(c, 'quotation', eid, 'EDIT', who, before={'v': 2}, after={'v': 3}, coalesce_minutes=10)
        audit_actor.log_event(c, 'quotation', eid, 'EDIT', who, before={'v': 3}, after={'v': 4}, coalesce_minutes=10)
        c.commit()
    ev = audit_actor.list_events(DBP, entity_type='quotation', entity_id=eid)
    check('three autosaves in a minute → one event, the first “before” and the last “after”', len(ev) == 1 and ev[0]['before'] == {'v': 1} and ev[0]['after'] == {'v': 4}, ev)
    with db.connect(DBP) as c:
        audit_actor.log_event(c, 'quotation', eid, 'EDIT', other, before={'v': 4}, after={'v': 5}, coalesce_minutes=10)
        audit_actor.log_event(c, 'quotation', eid, 'SUBMIT', who, before={'v': 5}, after={'v': 5}, coalesce_minutes=10)
        c.commit()
    ev = audit_actor.list_events(DBP, entity_type='quotation', entity_id=eid)
    check('another person, or another action, is its own event', len(ev) == 3, [e['action'] for e in ev])
    old = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    with db.connect(DBP) as c:
        c.execute('UPDATE bm_change_audit SET event_at=? WHERE entity_type=? AND entity_id=?', (old, 'quotation', eid))
        audit_actor.log_event(c, 'quotation', eid, 'SUBMIT', who, before={'v': 5}, after={'v': 6}, coalesce_minutes=10)
        c.commit()
    check('half an hour later it is a new event', len(audit_actor.list_events(DBP, entity_type='quotation', entity_id=eid)) == 4)
    with db.connect(DBP) as c:
        audit_actor.log_event(c, 'quotation', eid, 'EDIT', who, before={'v': 6}, after={'v': 7})
        audit_actor.log_event(c, 'quotation', eid, 'EDIT', who, before={'v': 7}, after={'v': 8})
        c.commit()
    check('without coalescing every write is kept (fees, approvals)', len(audit_actor.list_events(DBP, entity_type='quotation', entity_id=eid)) == 6)

wn = read('backend/workflow_notify.py')
check('notices read more than half a year ago are tidied when marking as read', 'timedelta(days=183)' in wn and 'read_at IS NOT NULL AND created_at<?' in wn)

# ── no big downloads at every cloud start ────────────────────────────────────────────────────────────────────────
cs = read('backend/cloud_store.py')
check('a cloud server downloads only the small data files and the workbook list at start',
      "LAZY_DATA = ('data/quotation_lcl2026_payloads.json', 'data/quotation_source_payloads.json'," in cs   # 1C46: and two more
      and "only=lambda rel: (rel in DATA_FILES and rel not in LAZY_DATA) or rel == 'excel_source_library/versions/manifest.json'" in cs)
import quotation_lcl2026_import as lcl  # noqa: E402
calls = []
_keep = (lcl._fetch_source, lcl.run, lcl.update_equipment_plans)
lcl._fetch_source = lambda: calls.append('fetch') or True
lcl.run = lambda automatic=False: calls.append('run') or {}
lcl.update_equipment_plans = lambda: calls.append('equip') or []


class _Conn:
    def __init__(self, keys):
        self.keys = keys

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=()):
        class R:
            def __init__(s, rows):
                s.rows = rows

            def fetchone(s):
                return s.rows[0] if s.rows else None

            def fetchall(s):
                return s.rows
        if 'to_regclass' in sql:
            return R([('bm_data_imports',)])
        return R([(k,) for k in self.keys])


_bc = lcl.board._connect
try:
    lcl.board._connect = lambda: _Conn([lcl.MARKER, lcl.EQUIP_MARKER])
    lcl.auto_import_on_start()
    check('imported once already → the 2.5 MB payload is not even fetched', calls == [], calls)
    lcl.board._connect = lambda: _Conn([lcl.MARKER])
    lcl.auto_import_on_start()
    check('… only when an import is still missing', calls == ['fetch', 'equip'], calls)
finally:
    lcl.board._connect = _bc
    lcl._fetch_source, lcl.run, lcl.update_equipment_plans = _keep
check('the reference import fetches its payload when used', 'cloud_store.ensure_data(SOURCE' in read('backend/quotation_reference_import.py'))   # 1C46

# ── two new work orders at once ──────────────────────────────────────────────────────────────────────────────────
if DBTEST:
    import workorders as wo
    actor = {'id': 1, 'displayName': 'Tester', 'role': 'admin'}
    no = wo.next_number()
    line = [{'description': 'Synthetic item', 'qty': 1, 'unitPrice': 10, 'uom': 'LOT'}]
    a = wo.save({'woNo': no, 'autoNumber': True, 'header': {'supplier': 'Example Supplier A'}, 'lines': line}, actor)
    b = wo.save({'woNo': no, 'autoNumber': True, 'header': {'supplier': 'Example Supplier B'}, 'lines': line}, actor)
    check('the second new work order with the same system number gets the next free one', a['woNo'] == no and b['woNo'] != no
          and b.get('renumberedFrom') == no and 'renumberedFrom' not in wo.get(b['id']), (a['woNo'], b['woNo']))
    try:
        wo.save({'woNo': no, 'header': {'supplier': 'Example Supplier C'}, 'lines': line}, actor)
        check('the suggested number typed again by hand (no autoNumber) is refused', False)
    except wo.Conflict:
        check('the suggested number typed again by hand (no autoNumber) is refused', True)
    try:
        wo.save({'woNo': 'WO-MANUAL-1', 'header': {'supplier': 'X'}, 'lines': line}, actor)
        wo.save({'woNo': 'WO-MANUAL-1', 'header': {'supplier': 'Y'}, 'lines': line}, actor)
        check('a number typed by hand that is taken is still refused', False)
    except wo.Conflict:
        check('a number typed by hand that is taken is still refused', True)
    for o in wo.list_orders():
        if (o.get('supplier') or '').startswith('Example Supplier') or o.get('woNo') == 'WO-MANUAL-1' or o.get('supplier') in ('X', 'Y'):
            try:
                wo.delete(o['id'], actor)
            except Exception:
                pass

# ── a page read once is not OCR'd again by another server process ─────────────────────────────────────────────────
sc = read('backend/invoice_scanner.py')
check('the OCR cache has a database level (looked up by the picture, written in the background, old pages forgotten)',
      'bm_ocr_cache' in sc and 'text = _ocr_db_get(key)' in sc and '_ocr_db_put(key, text)' in sc and 'timedelta(days=120)' in sc)
if DBTEST:
    import time
    import invoice_scanner as isc
    import pytesseract
    from PIL import Image
    if getattr(pytesseract.image_to_string, '_bm_cached', False):
        img = Image.new('L', (48, 24), 255)
        cfg = '--psm 6 -c bm_synthetic=' + uuid.uuid4().hex[:8]
        calls = []
        raw = isc._OCR_RAW
        isc._OCR_RAW = lambda image, lang=None, config='', nice=0, timeout=0: calls.append(1) or 'SYNTHETIC OCR TEXT'
        try:
            t1 = pytesseract.image_to_string(img, lang='eng', config=cfg)
            key = isc._ocr_key(img, 'eng', cfg)
            for _ in range(40):
                if isc._ocr_db_get(key) is not None:
                    break
                time.sleep(0.1)
            with isc._OCR_LOCK:
                isc._OCR_CACHE.clear()   # as if this were a new server process
            t2 = pytesseract.image_to_string(img, lang='eng', config=cfg)
            check('a new process gets the text from the database instead of reading the page again', t1 == t2 == 'SYNTHETIC OCR TEXT' and calls == [1], (t1, t2, calls))
        finally:
            isc._OCR_RAW = raw

wj = read('web/workorders.js')
check('the page says when the number is the one the system suggested (only then may the server move it on)',
      "autoNumber:!!(w.isNew&&w.autoNo&&w.woNo===w.autoNo)" in wj and "autoNo:W.nextNumber||''" in wj and "autoNo:o.woNo||''" in wj
      and re.search(r"const V='1C(4[3-9]|[5-9]\d)'", read('web/workorder_view.js')) and re.search(r'workorder_view\.js\?v=1C(4[3-9]|[5-9]\d)', read('web/index.html')))

tj = read('web/trip_requests.js')
check('a message shown just before the page is redrawn stays on screen (Work Orders and Requests)',
      "const tst=host.querySelector('.wo-toast')" in wj and 'if(tst)host.append(tst);' in wj
      and "const tst=host.querySelector('.tr-toast')" in tj and 'if(tst)host.append(tst);' in tj
      and re.search(r"const V='1C(4[3-9]|[5-9]\d)'", read('web/request_view.js')) and re.search(r'request_view\.js\?v=1C(4[3-9]|[5-9]\d)', read('web/index.html')))

log = read('../docs/CHANGELOG_zh.txt')
check('the changelog explains 1C43', '第 43 版（1C43）' in log and log.index('第 43 版') < log.index('第 42 版'))

print('V1C43 HARDENING TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
