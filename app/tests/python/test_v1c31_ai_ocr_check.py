"""1C31: Claude double-checks invoices whose OCR lines do not add up; quotation template summaries persist (egress).
Synthetic data only."""
import json, os, sys, types
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend')]
os.environ.pop('BM_AI_OCR_CHECK', None)
import ai_agent, ai_ocr_check  # noqa: E402

passed = failed = 0
def check(name, ok, detail=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, detail)

from PIL import Image
PIC = Image.new('RGB', (2400, 3400), 'white')
sent = []
def fake_send(reading):
    def _send(body, deadline):
        sent.append(body)
        return {'content': [{'type': 'thinking', 'thinking': ''}, {'type': 'text', 'text': 'Here: ' + json.dumps(reading)}]}
    return _send

def doc(fees, validated=False):
    return {'invoiceRef': 'IV/2699/901', 'pages': [1], 'tableCheck': {'validated': validated, 'reader': 'generic'},
            'fees': [dict({'description': d, 'netRM': a, 'sstRM': None, 'code': '02G', 'warnings': [], 'rawText': d}) for d, a in fees]}

TEXT = 'SAMPLE FORWARDING SDN BHD\n1 HAULAGE CHARGES 1 UNIT 450.00 450.00\n2 DOCUMENTATION FEE 1 SET 80.00 80.00\n3 PORT CHARGES 1 UNIT 120.50 120.50\nSUB TOTAL 650.50\nSST 8% 52.04\nTOTAL 702.54'
GOOD = {'invoiceNumber': 'IV/2699/901', 'currency': 'MYR', 'subtotal': 650.50, 'tax': 52.04, 'total': 702.54,
        'lines': [{'description': 'HAULAGE CHARGES', 'quantity': 1, 'unitPrice': 450, 'amount': 450.00},
                  {'description': 'DOCUMENTATION FEE', 'quantity': 1, 'unitPrice': 80, 'amount': 80.00},
                  {'description': 'PORT CHARGES', 'quantity': 1, 'unitPrice': 120.5, 'amount': 120.50}]}

# adopted: OCR lost a figure (420.00 instead of 450.00) and missed a row
d = doc([('HAULAGE CHARGES', 420.00), ('PORT CHARGES', 120.50)])
ai_agent._send = fake_send(GOOD)
out = ai_ocr_check.check_invoice(d, [PIC], TEXT)
check('adopted when the lines add up to a printed sub-total', out == 'adopted', out)
check('three lines now', [f['netRM'] for f in d['fees']] == [450.0, 80.0, 120.5], d['fees'])
check('a line that already matched is kept as it was', d['fees'][2]['rawText'] == 'PORT CHARGES' and not d['fees'][2]['warnings'])
check('changed lines are marked', all(f.get('readBy') == 'AI double-check' and f['warnings'] for f in d['fees'][:2]))
check('new lines keep the fee keys', all('code' in f and 'sstRM' in f for f in d['fees']))
check('table check validated by the AI', d['tableCheck']['validated'] and d['tableCheck']['reader'] == 'AI double-check' and d['tableCheck']['total'] == 650.5)
check('warning says check against the PDF', any('AI double-check' in w and 'PDF' in w for w in d['ocrWarnings']))
body = sent[-1]
check('picture sent as PNG, downscaled', body['messages'][0]['content'][0]['source']['media_type'] == 'image/png' and 'temperature' not in body)
img = Image.open(__import__('io').BytesIO(__import__('base64').b64decode(body['messages'][0]['content'][0]['source']['data'])))
check('longest side at most 1700 px', max(img.size) <= 1700, img.size)

# not printed: the AI sub-total is not on the page → nothing changes
d = doc([('HAULAGE CHARGES', 420.00), ('PORT CHARGES', 120.50)])
bad = json.loads(json.dumps(GOOD)); bad['lines'][0]['amount'] = 460.0; bad['subtotal'] = 660.50
ai_agent._send = fake_send(bad)
out = ai_ocr_check.check_invoice(d, [PIC], TEXT)
check('sub-total not printed: not adopted', out == 'noted' and [f['netRM'] for f in d['fees']] == [420.0, 120.5], (out, d['fees']))
check('…a note is left', any('could not prove' in w for w in d['ocrWarnings']))

# lines do not add up to its own sub-total
d = doc([('HAULAGE CHARGES', 420.00)])
bad = json.loads(json.dumps(GOOD)); bad['lines'][1]['amount'] = 81.0
ai_agent._send = fake_send(bad)
check('lines not adding up: not adopted', ai_ocr_check.check_invoice(d, [PIC], TEXT) == 'noted' and len(d['fees']) == 1)

# agrees: nothing changes
d = doc([('HAULAGE CHARGES', 450.00), ('DOCUMENTATION FEE', 80.00), ('PORT CHARGES', 120.50)])
before = json.dumps(d['fees'])
ai_agent._send = fake_send(GOOD)
check('same amounts: left alone', ai_ocr_check.check_invoice(d, [PIC], TEXT) == 'agrees' and json.dumps(d['fees']) == before)

# printed with a thousands separator
T2 = 'ROW 1 1,250.00\nROW 2 400.00\nSUB TOTAL 1,650.00'
r2 = {'currency': 'MYR', 'subtotal': 1650, 'lines': [{'description': 'A', 'amount': 1250}, {'description': 'B', 'amount': 400}]}
d = doc([('A', 1200.00)])
ai_agent._send = fake_send(r2)
check('1,650.00 counts as printed', ai_ocr_check.check_invoice(d, [PIC], T2) == 'adopted')

# other currency / garbage answers are skipped
d = doc([('A', 1.0)])
ai_agent._send = fake_send(dict(GOOD, currency='USD'))
check('foreign currency skipped', ai_ocr_check.check_invoice(d, [PIC], TEXT) == 'skipped')
ai_agent._send = lambda body, deadline: {'content': [{'type': 'text', 'text': 'sorry, cannot read'}]}
check('no JSON: skipped', ai_ocr_check.check_invoice(d, [PIC], TEXT) == 'skipped' and d['fees'][0]['netRM'] == 1.0)

# check(): only invoices that did not add up, only with Claude, can be turned off
calls = []
import invoice_memory
invoice_memory.page_pictures = lambda blob, pages, dpi=200: (calls.append(list(pages)) or {p: PIC for p in pages})
ai_agent._send = fake_send(GOOD)
scan = {'invoices': [doc([('X', 1.0)], validated=True), doc([('HAULAGE CHARGES', 420.0)])], '_pageTexts': {1: TEXT, 2: TEXT}}
scan['invoices'][0]['pages'] = [2]
saved = (ai_agent.provider, ai_agent.configured)
ai_agent.provider = lambda: 'claude'; ai_agent.configured = lambda: True
stages = []
n = ai_ocr_check.check(scan, b'%PDF', stages.append)
check('1C33: every invoice is checked; lines that already add up are kept', n == 1 and calls == [[1, 2]] and scan['invoices'][0]['fees'][0]['netRM'] == 1.0
      and any('kept' in w for w in scan['invoices'][0].get('ocrWarnings', [])), (n, calls, scan['invoices'][0].get('ocrWarnings')))
check('progress shows the AI double-check', stages == ['AI double-check'])
calls.clear()
ai_agent.provider = lambda: 'gemini'
check('not with Gemini (free tier data is not sent)', ai_ocr_check.check({'invoices': [doc([('A', 1.0)])]}, b'', None) == 0 and not calls)
ai_agent.provider = lambda: 'claude'
os.environ['BM_AI_OCR_CHECK'] = '0'
check('BM_AI_OCR_CHECK=0 turns it off', ai_ocr_check.check({'invoices': [doc([('A', 1.0)])]}, b'', None) == 0 and not calls)
os.environ.pop('BM_AI_OCR_CHECK')
def boom(body, deadline): raise ai_agent.AIUnavailable('busy', 529)
ai_agent._send = boom
s3 = {'invoices': [doc([('A', 1.0)])], '_pageTexts': {1: TEXT}}
check('a failing service never breaks the scan', ai_ocr_check.check(s3, b'', None) == 0 and any('not available' in w for w in s3['invoices'][0]['ocrWarnings']))
ai_agent.provider, ai_agent.configured = saved

src = (ROOT / 'server.py').read_text(encoding='utf-8')
i, j, k = src.find('invoice_qty_price.fix(scan_result)'), src.find('ai_ocr_check.check(scan_result'), src.find('service_classifier.fill(scan_result')
check('server: after qty×price, before service codes', 0 < i < j < k)
check('server: page texts are not sent to the browser', "scan_result.pop('_pageTexts',None)" in src)

# ── quotation template summaries kept in a table (fresh instance reads summaries, not payloads) ──
import quotation_templates, quotation_board, snapshots
snapshots._ensure_table = lambda: False   # no snapshot table in this fake database
snapshots._READY['off'] = False
snapshots.enabled = lambda: True
class FakeConn:
    def __init__(self, docs, summaries): self.docs, self.summaries, self.log = docs, summaries, []
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def rollback(self): pass
    def execute(self, sql, params=()):
        self.log.append(sql)
        class R:
            def __init__(s, rows): s.rows = rows
            def fetchall(s): return s.rows
            def fetchone(s): return s.rows[0] if s.rows else None
        if sql.startswith('SELECT id, updated_at FROM quotation_documents'):
            return R([(i, d[0]) for i, d in self.docs.items()])
        if sql.startswith('SELECT md5(') and 'bm_quote_template_summaries' in sql:
            return R([(json.dumps(sorted(self.summaries.items())),)])
        if sql.startswith('SELECT') and 'FROM bm_quote_template_summaries' in sql:
            return R([(i, *v) for i, v in self.summaries.items()])
        if 'FROM quotation_documents WHERE id = ANY' in sql:
            return R([(i, self.docs[i][0], json.dumps(self.docs[i][1])) for i in params[0]])
        if sql.startswith('INSERT INTO bm_quote_template_summaries'):
            self.summaries[params[0]] = (params[1], params[2]); return R([])
        if sql.startswith('DELETE FROM bm_quote_template_summaries'):
            for i in list(self.summaries):
                if i not in params[0]: self.summaries.pop(i)
            return R([])
        return R([])
def qdoc(n):
    return {'title': 'Sample quotation %d 40HC' % n, 'sections': [{'name': 'Freight', 'rows': [{'description': 'Ocean freight', 'supplier': 'SAMPLE LINE', 'amount': 100 + n}]}]}
docs = {'q%d' % n: ('2026-12-0%d' % n, qdoc(n)) for n in range(1, 4)}
summ = {'gone': ('x', '{}')}
conn = FakeConn(docs, summ)
quotation_board._connect = lambda: conn
quotation_templates._CACHE.clear()
first = quotation_templates.template_index()
check('first instance: payloads read once and summaries stored', sum('FROM quotation_documents WHERE id = ANY' in q for q in conn.log) == 1 and set(summ) == {'q1', 'q2', 'q3'}, (conn.log, list(summ)))
quotation_templates._CACHE.clear(); conn.log.clear()          # a fresh server instance
second = quotation_templates.template_index()
check('fresh instance: no payload read at all', not any('FROM quotation_documents WHERE id = ANY' in q for q in conn.log), conn.log)
check('…same result', json.dumps(first, sort_keys=True, default=str) == json.dumps(second, sort_keys=True, default=str))
docs['q2'] = ('2026-12-09', qdoc(22)); quotation_templates._CACHE.clear(); conn.log.clear()
quotation_templates.template_index()
check('a changed quotation is read again (only that one)', any('FROM quotation_documents WHERE id = ANY' in q for q in conn.log) and summ['q2'][0] == '2026-12-09')

# 1C33: invoice number / date from the AI only when printed and the OCR value is not
d = doc([('HAULAGE CHARGES', 450.00), ('DOCUMENTATION FEE', 80.00), ('PORT CHARGES', 120.50)], validated=True)
d['invoiceRef'] = 'IV/2699/9O1'; d['invoiceDate'] = ''
ai_agent._send = fake_send(dict(GOOD, invoiceNumber='IV/2699/901', invoiceDate='15/11/2026'))
ai_ocr_check.check_invoice(d, [PIC], 'INVOICE NO IV/2699/901 DATE 15/11/2026\n' + TEXT)
check('misread number replaced by the printed one', d['invoiceRef'] == 'IV/2699/901', d['invoiceRef'])
check('empty date filled when printed', d['invoiceDate'] == '15/11/2026', d['invoiceDate'])
d = doc([('A', 1.0)], validated=True); d['invoiceRef'] = 'IV/2699/902'; d['invoiceDate'] = '01/11/2026'
ai_agent._send = fake_send(dict(GOOD, invoiceNumber='IV/2699/903', invoiceDate='02/11/2026'))
ai_ocr_check.check_invoice(d, [PIC], 'INVOICE IV/2699/902 DATE 01/11/2026 ' + TEXT)
check('a printed OCR value is never replaced', d['invoiceRef'] == 'IV/2699/902' and d['invoiceDate'] == '01/11/2026')
print(f'V1C31 AI OCR CHECK TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
