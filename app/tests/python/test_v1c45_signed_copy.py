"""1C45 · The signed copy of a work order: an issued work order is printed, signed, and a scan or photo of it is kept
with it (PDF, JPG or PNG up to 15 MB). It stays with the revision it signs; a revision starts without one.
Runs against the TEST database only (BM_V157A_DB_TESTS=1). Synthetic data only."""
import hashlib
import os
import re
import sys
import uuid
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
DBTEST = os.environ.get('BM_V157A_DB_TESTS') == '1'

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


def settle():
    """The test database is SQLite: let the background snapshot copy finish before the next write."""
    import threading
    for t in threading.enumerate():
        if t.name == 'bm-snapshot-store':
            t.join(5)


src = read('backend/workorders.py')
srv = read('server.py')
check('PDF, JPG or PNG recognised from the file itself, up to 15 MB', "SIGNED_MAX = 15 * 1024 * 1024" in src and "def _sniff(blob):" in src
      and "head.startswith(b'%PDF-')" in src and "head.startswith(b'\\xff\\xd8\\xff')" in src)
check('kept like invoice evidence (bucket, else database), found by SHA-256', 'cloud_store.save_blob(c, digest, blob)' in src
      and 'cloud_store.load_blob(c, meta[\'sha\'])' in src)
check('the server streams it inline with its own type and never caches it',
      "sg=re.fullmatch(r'/api/quotation-workorders/([a-fA-F0-9-]{36})/signed-copy',url)" in srv
      and "self.send_header('Content-Disposition','inline; filename=\"%s\"'%fname)" in srv
      and "self.send_header('Cache-Control','private, no-store')" in srv)
check('uploading needs Quotation Edit (the work-order POST gate) and is size-checked before reading',
      "sc=re.fullmatch(r'/api/quotation-workorders/([a-fA-F0-9-]{36})/signed-copy',url)" in srv
      and "if not 0<n<=workorders.SIGNED_MAX:return self.respond(413" in srv)
check('the summary says whether a signed copy is kept, and the snapshot key follows the summary shape',
      "'signed': bool(p.get('signedCopy'))" in src and re.search(r"INDEX_KEY = 'work_orders_index_1c(4[5-9]|[5-9]\d)b?'", src))   # 1C52: + reviews · 1C70: newer key

if DBTEST:
    import workorders as wo
    actor = {'id': 1, 'displayName': 'Tester', 'role': 'admin', 'username': 'tester@example.test'}
    pdf = b'%PDF-1.4\n' + b'% synthetic signed copy ' + uuid.uuid4().hex.encode() + b'\n' * 40 + b'%%EOF\n'
    png = b'\x89PNG\r\n\x1a\n' + os.urandom(400)
    made = None
    try:
        line = {'description': 'Synthetic transport item', 'qty': 1, 'unitPrice': 250, 'uom': 'TRIP'}
        settle()
        made = wo.save({'woNo': wo.next_number(), 'autoNumber': True, 'header': {'supplier': 'Example Supplier S'}, 'lines': [line]}, actor)
        try:
            wo.attach_signed(made['id'], pdf, 'signed.pdf', actor)
            check('a draft cannot have a signed copy', False)
        except wo.Conflict:
            check('a draft cannot have a signed copy', True)
        wo.issue(made['id'], actor)
        for bad, why in ((b'hello world, this is text' * 10, 'text'), (b'%PDF', 'too small'), (b'GIF89a' + b'0' * 300, 'gif')):
            try:
                wo.attach_signed(made['id'], bad, 'x.pdf', actor)
                check('refused: %s' % why, False)
            except ValueError:
                check('refused: %s' % why, True)
        o = wo.attach_signed(made['id'], pdf, '../Signed WO.pdf', actor)
        sc = o.get('signedCopy') or {}
        check('the signed copy is recorded (type from the file, safe name, who, revision)',
              sc.get('type') == 'application/pdf' and sc.get('sha') == hashlib.sha256(pdf).hexdigest() and '/' not in sc.get('name', '/')
              and sc.get('by') == 'Tester' and sc.get('revision') == 0, sc)
        meta, blob = wo.signed_copy(made['id'])
        check('it comes back byte for byte', blob == pdf and meta['woNo'] == o['woNo'])
        check('the list shows it is signed', any(x['id'] == made['id'] and x['signed'] for x in wo.list_orders()))
        settle()
        o2 = wo.attach_signed(made['id'], png, 'photo.png', actor)
        check('replacing keeps the earlier one in the record', o2['signedCopy']['type'] == 'image/png' and len(o2.get('signedEarlier') or []) == 1
              and o2['signedEarlier'][0]['sha'] == sc['sha'])
        check('the history says when it was attached', any(h.get('action') == 'Signed copy attached' for h in o2.get('history') or []))
        r = wo.revise(made['id'], 'Add one more trip', actor)
        check('a revision starts without a signed copy; the issued revision keeps its own',
              not r.get('signedCopy') and (r.get('revisions') or [{}])[-1].get('signedCopy', {}).get('type') == 'image/png', r.get('revisions'))
        meta0, blob0 = wo.signed_copy(made['id'], revision=0)
        check('the signed copy of the earlier revision can still be opened', blob0 == png)
        try:
            wo.signed_copy(made['id'])
            check('no signed copy for the new draft yet', False)
        except KeyError:
            check('no signed copy for the new draft yet', True)
        check('the list no longer shows the draft as signed', any(x['id'] == made['id'] and not x['signed'] for x in wo.list_orders()))
        settle()
    finally:
        if made:
            try:
                wo.cancel(made['id'], 'Synthetic test work order', actor)
            except Exception:  # noqa: BLE001
                pass

wj = read('web/workorders.js')
check('the page: upload / replace for an issued work order, view it, open earlier revisions\' copies, signed shown in the list',
      'function signedHtml(w){' in wj and 'async function uploadSigned(file){' in wj and "if(el.matches('[data-signed]'))" in wj
      and 'accept=".pdf,image/*" data-signed' in wj and "signedUrl(w,r.revision||0)" in wj and ("['Signed copy',!!o.signed,false]" in wj or 'wo-signchip' in wj))   # 1C70: a dot of the row's progress
check('the register export says whether the signed copy is kept', "'Signed copy'" in wj and "o.signed?'Yes':''" in wj)
check('fresh files for Work Orders and AI Verification', re.search(r"const V='1C(4[5-9]|[5-9]\d)'", read('web/workorder_view.js'))
      and re.search(r'invoice_verification\.js\?v=1C(4[5-9]|[5-9]\d)', read('web/invoice_verification.html')))
log = read('../docs/CHANGELOG_zh.txt')
check('the changelog explains 1C45', '第 45 版（1C45）' in log and log.index('第 45 版') < log.index('第 44 版'))

print('V1C45 SIGNED COPY TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
