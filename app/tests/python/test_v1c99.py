"""1C99: Claude used up while scanning · files that cannot be opened · a record deleted while someone has it open. A temporary database,
synthetic data only; nothing leaves this machine."""
import io, json, os, re, sys, tempfile, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
os.environ['BOILERMECH_DATABASE_URL'] = 'postgresql://u:p@sandbox.supabase.co/postgres'
_TMP = tempfile.mkdtemp()
os.environ['BM_TEST_SQLITE'] = os.path.join(_TMP, 'v1c99b.sqlite')
os.environ.update(BM_EGRESS_METER='0', ANTHROPIC_API_KEY='k1', TMPDIR=_TMP)
tempfile.tempdir = _TMP
for k in ('BM_ANTHROPIC_API_KEY', 'BM_AI_API_URL', 'BM_AI_DISABLED', 'BM_HOSTED', 'BM_AI_PAGE_READ', 'BM_AI_OCR_PAGES_MONTH'):
    os.environ.pop(k, None)
passed = failed = 0
def check(name, ok, info=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, '<-', str(info)[:400])
import requests, ai_agent, ai_page_reader as pr, file_words
import db_backend as db

# ── scanning while Claude is used up ──
hits = []
class Resp:
    headers = {}
    def __init__(s, c, m): s.status_code, s.m, s.text = c, m, m
    def json(s): return {'error': {'message': s.m}} if s.status_code != 200 else {'content': [{'type': 'text', 'text': 'TAX INVOICE\nInvoice No: EX-1\nTotal RM 100.00 for the haulage'}]}
answer = [(400, 'Your credit balance is too low to access the Anthropic API.')]
requests.post = lambda *a, **k: hits.append(1) or Resp(*answer[0])
png = lambda i: 'cGFnZQ%d' % i
got = [pr.transcribe(png(i)) for i in range(6)]
check('six pages, one refusal: the other pages go straight to the system\'s own reading', got == [None] * 6 and len(hits) == 1, (got, len(hits)))
check('the refused pages do not count against the month', pr.used_this_month() == 0, pr.used_this_month())
check('a page is not even drawn for Claude while it is away', pr.prepare(None) is None)
check('Ask AI knows it too (it does not ask again)', ai_agent.paused() is not None)
os.environ['ANTHROPIC_API_KEY'] = 'k2'; answer[0] = (200, '')
try: os.remove(pr._pause_file())
except OSError: pass
check('with credit again a page is read and counted', 'EX-1' in (pr.transcribe(png(9)) or '') and pr.used_this_month() == 1, (pr.LAST.why, pr.used_this_month()))
answer[0] = (529, 'Overloaded'); pr.WAIT_LIMIT, w = 0, pr.WAIT_LIMIT
check('a busy service: not counted either', pr.transcribe(png(10)) is None and pr.used_this_month() == 1, pr.used_this_month()); pr.WAIT_LIMIT = w

# ── files that cannot be opened ──
import zipfile
def err(fn):
    try: fn()
    except Exception as e: return e
import openpyxl, supplier_document_import as sdi, packing_list
check('a renamed file, a locked workbook: said in plain words', file_words.of(err(lambda: openpyxl.load_workbook(io.BytesIO(b'hello')))) == file_words.EXCEL and file_words.of_text('This PDF could not be opened: Failed to open stream') == file_words.PDF)
check('a cut photo', file_words.of(err(lambda: sdi.extract(b'\xff\xd8\xff\xe0 no', 'photo.jpg'))) == file_words.PICTURE, err(lambda: sdi.extract(b'\xff\xd8\xff\xe0 no', 'photo.jpg')))
check('an error that is not about the file stays as it is', file_words.of(ValueError('Choose the job first')) == '' and file_words.of(KeyError('id')) == '' and file_words.of_text('No packing list table found') == '')
check('packing lists: the same words', 'damaged' in str(err(lambda: packing_list.analyze([('list.xlsx', b'hello')]))))
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('every answer of the server goes through it', 'file_words.of_text(payload' in srv and 'file_words.of(exc)' in srv and 'file_words.EMPTY' in srv)
check('no page tells a user to start a program or edit a file', not re.search(r"Start server\.py|Update server\.py|put ANTHROPIC_API_KEY|Check the server window", ' '.join((ROOT / 'web' / f).read_text(encoding='utf-8') for f in ('quotation_workbench.js', 'land_dashboard.js', 'packing_combine.js', 'invoice_pdf_library.js', 'supplier_form.html')) + srv))

# ── a job / work order deleted while someone has it open ──
import quotation_board as qb, workorders
who = {'id': 1, 'displayName': 'Ben Tan', 'role': 'manager', 'permissions': {}}
with db.connect() as c:
    c.execute('CREATE TABLE IF NOT EXISTS bm_users (id INTEGER PRIMARY KEY, username TEXT)'); c.execute("INSERT INTO bm_users(id,username) VALUES(1,'ben') ON CONFLICT DO NOTHING")
import audit_actor
with db.connect() as c: audit_actor._ensure(c)
def job():
    s = str(uuid.uuid4())
    return {'id': str(uuid.uuid4()), 'version': 59, 'meta': {'project': 'PB1234', 'origin': 'A', 'destination': 'B'}, 'suppliers': [{'id': s, 'name': 'Example Haulage'}, {'id': str(uuid.uuid4()), 'name': 'Sample Freight'}],
            'sections': [{'id': str(uuid.uuid4()), 'name': 'Fees', 'rows': [{'id': str(uuid.uuid4()), 'name': 'Haulage', 'bids': {s: {'rate': '50', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}}}]}]}
try:
    d = job(); r = qb.save_doc(d, who); d['_dbRevision'] = r['updatedAt']; d2 = json.loads(json.dumps(d))
    qb.delete_doc(d['id'], who); e = err(lambda: qb.save_doc(d2, who))
    check('the open copy of a deleted job is not saved back silently', isinstance(e, qb.QuotationConflict) and 'was deleted by Ben Tan' in str(e), e)
    d3 = json.loads(json.dumps(d2)); d3['id'] = str(uuid.uuid4()); d3.pop('_dbRevision'); check('… kept as a new job it is', qb.save_doc(d3, who)['saved'])
except Exception as exc: check('deleted job', False, repr(exc))
wo_src = (ROOT / 'backend/workorders.py').read_text(encoding='utf-8'); check('the same for a work order', "gone[0] == 'DELETE'" in wo_src and 'press Duplicate' in wo_src)
js = (ROOT / 'web/quotation_workbench.js').read_text(encoding='utf-8')
check('the page asks: keep as a new job, or close (the copy is downloaded)', 'svDeleted' in js and 'Keep my copy as a new job' in js and "svBackupFile(doc,'my-copy')" in js)
import ai_quote_read
check('"Potr" on a quotation is "Port"', ai_quote_read.record_from({'origin': 'Potr Klang', 'destination': 'PROT KLANG', 'pol': 'Protea', 'lines': []})['origin'] == 'Port Klang')
r = ai_quote_read.record_from({'origin': 'X', 'destination': 'POTR KLANG', 'pol': 'Protea Town', 'lines': []}); check('… and only that word', r['destination'] == 'PORT KLANG' and r['pol'] == 'Protea Town', r)
import invoice_scanner, datetime
now = datetime.date.today()
check('a scanned year that cannot be right is pointed out', invoice_scanner._date_doubt(now.replace(day=1, year=now.year + 2).strftime('%d/%m/%Y')) == 'in the future' and invoice_scanner._date_doubt(now.replace(day=1, year=now.year - 6).strftime('%d/%m/%Y')) == 'more than two years ago'
      and invoice_scanner._date_doubt(now.strftime('%d/%m/%Y')) == '' and invoice_scanner._date_doubt('') == '' and 'vxDateDoubt' in (ROOT / 'web/invoice_verification.js').read_text(encoding='utf-8'))
print('V1C99: %d passed, %d failed' % (passed, failed)); sys.exit(1 if failed else 0)
