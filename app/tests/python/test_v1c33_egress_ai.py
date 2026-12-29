"""1C33: less Supabase egress (snapshots, session memory, no full reads per new process, page-sized scan downloads)
and the AI reading of supplier quotations. Synthetic data only; database writes only in the TEST database."""
import json, os, sys, time
os.environ['BM_AI_ANSWER_CACHE'] = 'off'   # 1C85 (5): made-up AI answers are never kept between test runs
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
passed = failed = 0
def check(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, detail)

import snapshots
# ── snapshots.cached: fingerprint first, then memory, then compressed copy, else the real read ──
class Conn:
    def __init__(self): self.version = 'v1'; self.snap = {}; self.log = []
    def execute(self, sql, params=()):
        self.log.append(sql)
        class R:
            def __init__(s, rows): s.rows = rows
            def fetchone(s): return s.rows[0] if s.rows else None
            def fetchall(s): return s.rows
        if sql.startswith('VERSION'): return R([(self.version,)])
        if sql.startswith('SELECT version, data FROM bm_snapshots'): return R([self.snap[params[0]]] if params[0] in self.snap else [])
        return R([])
conn = Conn(); builds = []
snapshots.enabled = lambda: True
snapshots._ensure_table = lambda: True
stored = []
snapshots._store = lambda key, version, value: (stored.append((key, version)), conn.snap.__setitem__(key, (version, snapshots._pack(value))))
import threading
class T:                                   # run the store at once in the test
    def __init__(self, target, args, **k): self.t, self.a = target, args
    def start(self): self.t(*self.a)
snapshots.threading = type('m', (), {'Thread': T, 'Lock': threading.Lock})
def build(c): builds.append(1); return {'rows': [1, 2, 3], 'text': 'x' * 2000}
v = snapshots.cached(conn, 'k', 'VERSION', (), build)
check('first read builds and stores a compressed copy', v['rows'] == [1, 2, 3] and builds == [1] and stored == [('k', 'v1')])
check('compressed copy is much smaller', len(conn.snap['k'][1]) < 400, len(conn.snap['k'][1]))
v = snapshots.cached(conn, 'k', 'VERSION', (), build)
check('same fingerprint: from memory, no read', builds == [1])
snapshots._MEM.clear()                      # a new server process
v = snapshots.cached(conn, 'k', 'VERSION', (), build)
check('new process: the compressed copy, no full read', builds == [1] and v['rows'] == [1, 2, 3])
conn.version = 'v2'
v = snapshots.cached(conn, 'k', 'VERSION', (), build)
check('changed data: read again', builds == [1, 1] and stored[-1] == ('k', 'v2'))
conn.version = ''
snapshots.cached(conn, 'k', 'VERSION', (), build)
check('no fingerprint: always the real read', builds == [1, 1, 1])

srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('ledger reads go through the snapshot', srv.count("__import__('snapshots').app_state_row(conn)") >= 4 and "SELECT payload FROM app_state WHERE id=1').fetchone()" in srv)  # the write path keeps its own read
check('no Excel register read at start-up on the cloud host', "if os.environ.get('BM_HOSTED')!='1':_threading.Thread(target=_excel_land_rows" in srv)
fl = (ROOT / 'backend' / 'fee_list_live_refresh.py').read_text(encoding='utf-8')
check('fee list: fingerprint kept in the database, a new process does not rebuild', 'last_success=_stored_digest(cx)' in fl and '_store_digest(cx,digest)' in fl)
for f in ('land_analysis.py', 'quotation_board.py', 'quotation_templates.py', 'payload_cache.py'):
    check('snapshot used in ' + f, 'snapshots.' in (ROOT / 'backend' / f).read_text(encoding='utf-8'))

check('invoice scan: known projects and the fee ledger through snapshots', "snapshots.cached(conn,'known_projects'" in srv and "snapshots.cached(conn,'baseline_fees'" in srv)
check('Excel cache script built in one read, not page by page', 'rows=land.records_for_assistant(root)' in (ROOT / 'backend' / 'unified_excel.py').read_text(encoding='utf-8'))
check('a SQLite connection reads directly', 'isinstance(conn, sqlite3.Connection)' in (ROOT / 'backend' / 'snapshots.py').read_text(encoding='utf-8'))

wn = (ROOT / 'backend' / 'workflow_notify.py').read_text(encoding='utf-8')
check('bell: unchanged notifications answer with a few bytes', "return {'same': True, 'v': fp}" in wn and "?v='+encodeURIComponent(data.v)" in (ROOT / 'web' / 'bm_notify.js').read_text(encoding='utf-8'))

# ── session memory ──
import access_control as ac
calls = []
class SC:
    row_factory = None
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def execute(s, q, p=()):
        calls.append(q)
        class R:
            def fetchone(_):
                return {'id': 7, 'username': 'u', 'display_name': 'U', 'email': 'u@example.test', 'role': 'user', 'permissions': '{}',
                        'active': 1, 'expires_at': time.time() + 600, 'csrf_hash': 'h', 'department': '', 'job_title': '',
                        'created_at': '', 'updated_at': '', 'email_verified': 1} if 'bm_sessions' in q else None
        return R()
orig = ac.db.connect
ac.db.connect = lambda *a, **k: SC()
try:
    ac.forget_sessions()
    u1 = ac.session_user('x', 'tok'); u2 = ac.session_user('x', 'tok')
    check('a session is looked up once per 30 s', len([c for c in calls if 'bm_sessions' in c]) == 1 and u1 and u2 and u1 == u2, calls)
    with ac.open_db('x') as c:
        c.execute('UPDATE bm_users SET permissions=? WHERE id=?', ('{}', 7))
    ac.session_user('x', 'tok')
    check('an account change clears the memory', len([c for c in calls if 'bm_sessions' in c and c.startswith('SELECT')]) == 2, calls)
finally:
    ac.db.connect = orig

# ── scan pages: one page per request, not the whole PDF ──
sp = (ROOT / 'backend' / 'scan_parts.py').read_text(encoding='utf-8')
check('scan: each page kept as its own small PDF', 'bm_scan_source_pages' in sp and 'def _single_pages' in sp and 'out.new_page(width=rect.width, height=rect.height)' in sp)
check('scan: a page request reads only its page', "SELECT data FROM bm_scan_source_pages WHERE ref=? AND page=?" in sp)

# ── AI reading of a supplier quotation (Claude mocked) ──
import ai_agent, ai_quote_read
ai_agent.provider = lambda: 'claude'; ai_agent.configured = lambda: True
sent = []
reading = {'supplier': 'Sample Forwarding', 'currency': 'MYR', 'subtotal': 350, 'tax': 21, 'total': 371,
           'lines': [{'description': 'Agency fee', 'quantity': 1, 'uom': 'SHPT', 'unitPrice': 150, 'amount': 150, 'taxPercent': 6},
                     {'description': 'Trucking', 'quantity': '1', 'unitPrice': '200.00', 'amount': '200.00'}, {'description': ''}]}
ai_agent._send = lambda body, deadline: (sent.append(body), {'content': [{'type': 'text', 'text': 'Here it is: ' + json.dumps(reading)}]})[1]
def _tiny_pdf():
    import pymupdf
    d = pymupdf.open()
    d.new_page().insert_text((50, 80), 'Synthetic quotation of an example company: Agency fee RM 100.00 per shipment', fontsize=14)
    return d.tobytes()


pdf = _tiny_pdf()
out = ai_quote_read.read(pdf, 'q.pdf')['reading']
check('PDF goes to Claude as a document', sent[-1]['messages'][0]['content'][0]['type'] == 'document' and 'temperature' not in sent[-1])
check('lines read and cleaned', [l['description'] for l in out['lines']] == ['Agency fee', 'Trucking'] and out['lines'][1]['unitPrice'] == 200.0 and out['total'] == 371)
png = b'\x89PNG\r\n\x1a\n' + b'0' * 100
try:
    from PIL import Image; import io
    b = io.BytesIO(); Image.new('RGB', (3000, 1000), 'white').save(b, 'PNG'); png = b.getvalue()
except Exception:
    pass
ai_quote_read.read(png, 'q.png')
img = sent[-1]['messages'][0]['content'][0]
check('picture goes as an image (made smaller when large)', img['type'] == 'image' and img['source']['media_type'] in ('image/jpeg', 'image/png'))
ai_agent._send = lambda body, deadline: {'content': [{'type': 'text', 'text': 'no idea'}]}
try:
    ai_quote_read.read(pdf, 'q.pdf'); check('no JSON → clear error', False)
except ValueError:
    check('no JSON → clear error', True)
os.environ['BM_AI_QUOTE_READ'] = '0'
check('BM_AI_QUOTE_READ=0 turns it off', not ai_quote_read.enabled())
os.environ.pop('BM_AI_QUOTE_READ')
ai_agent.provider = lambda: 'gemini'
check('not with the free Gemini (files are not sent to Google)', not ai_quote_read.enabled())
check('server route', "url=='/api/quotation-board/supplier-quote/ai-read'" in srv and 'ai_quote_read.read(' in srv)
wb = (ROOT / 'web' / 'quotation_workbench.js').read_text(encoding='utf-8')
check('workbench: the AI is asked only when the reading does not add up', "if(docRes&&!(docRes.lines.some(l=>l.use)&&qaGrandOk(docRes))){const ai=srv&&srv.asked?null:await qaAiRead(" in wb)
check('workbench: used only when its total is printed in the file', '(qaPrinted(text,r.total)||qaPrinted(text,r.subtotal))' in wb)
# 1C49: the Ask AI page (which could start a quotation from files) is replaced by the Ollie chat; the quotation page keeps it
check('quotation page: files → new quotation', 'window.bmQuotationFromFiles=async function' in wb and not (ROOT / 'web' / 'ai_widget.js').exists())

# ── invoice AI double-check: all at once, with a time limit ──
oc = (ROOT / 'backend' / 'ai_ocr_check.py').read_text(encoding='utf-8')
check('invoice AI checks run together with a time limit', 'ThreadPoolExecutor' in oc and 'TIME_LIMIT' in oc and 'copy.deepcopy(d)' in oc)
print(f'V1C33 EGRESS AND AI TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
