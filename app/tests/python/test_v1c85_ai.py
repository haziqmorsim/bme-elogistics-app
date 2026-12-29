"""1C85 (5): AI answers that checked out are kept, so the same quotation / packing check costs no credit twice; the models
stay as they are (Haiku reads invoice pages first, Sonnet reads quotations and checks packing lists). No AI service is
called: the answers are made up here. Synthetic data only."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


tmp = tempfile.mkdtemp(prefix='bm_ac_')
os.environ['BM_AI_ANSWER_CACHE'] = tmp
os.environ['ANTHROPIC_API_KEY'] = 'test-local'
for k in ('BM_AI_MODEL', 'BM_AI_PROVIDER', 'GEMINI_API_KEY', 'BM_AI_DISABLED', 'BM_AI_QUOTE_READ'):
    os.environ.pop(k, None)

import ai_answer_cache as AC  # noqa: E402

k1, k2 = AC.key('a', b'file'), AC.key('a', b'file2')
check('a key changes with what is asked', k1 != k2 and k1 == AC.key('a', b'file') and len(k1) == 48)
AC.put('quote', k1, {'x': 1})
check('a kept answer is read back', AC.get('quote', k1) == {'x': 1})
check('another kind or key: nothing', AC.get('pack_load', k1) is None and AC.get('quote', k2) is None)
p = os.path.join(tmp, 'quote', k1 + '.json')
os.utime(p, (time.time() - 61 * 86400, time.time() - 61 * 86400))
check('an answer older than its days is asked again', AC.get('quote', k1) is None)
os.environ['BM_AI_ANSWER_CACHE'] = 'off'
AC.put('quote', k2, {'y': 2})
check('BM_AI_ANSWER_CACHE=off keeps nothing', AC.get('quote', k2) is None)
os.environ['BM_AI_ANSWER_CACHE'] = tmp

import ai_agent  # noqa: E402
import ai_quote_read as AR  # noqa: E402

GOOD = {'supplier': 'Example Freight Sdn Bhd', 'quotationNo': 'EF-1', 'date': '2026-12-01', 'validUntil': '2026-12-31', 'mode': 'LCL',
        'direction': 'Domestic', 'origin': 'Example Site', 'destination': 'Example Port', 'cargo': {'pkgs': '1 case', 'kg': 500, 'cbm': 2},
        'sstPercent': 6, 'quotedTotal': {'before': 250, 'sst': 3, 'total': 253},
        'lines': [{'section': 'Ocean freight', 'description': 'Ocean freight', 'rate': 100, 'unit': 'W/M', 'min': 100, 'currency': 'MYR', 'sst': False, 'cond': '', 'alt': False},
                  {'section': 'Local charges', 'description': 'BL fee', 'rate': 50, 'unit': 'BL', 'currency': 'MYR', 'sst': True, 'cond': '', 'alt': False}]}
calls = []
reply = {'v': GOOD}


def fake_send(body, deadline):
    calls.append(body['model'])
    return {'content': [{'type': 'text', 'text': json.dumps(reply['v'])}], 'usage': {'input_tokens': 10, 'output_tokens': 10}}


ai_agent._send = fake_send
check('quotations are read by the main model (Sonnet by default)', ai_agent.model() == 'claude-sonnet-5-6')
def _tiny_pdf():
    import pymupdf
    d = pymupdf.open()
    d.new_page().insert_text((50, 80), 'Synthetic quotation of an example company: Agency fee RM 100.00 per shipment', fontsize=14)
    return d.tobytes()


blob = _tiny_pdf()
a = AR.read_record(blob, 'q.pdf')
check('the reading adds up to their total', a['record']['check']['ok'], a['record'].get('check'))
b = AR.read_record(blob, 'q.pdf')
check('the same file again: no second AI call, the same record', len(calls) == 1 and b.get('cached') and b['record'] == a['record'], (calls, b.get('cached')))
c = AR.read_record(blob + b' another', 'q.pdf')
check('another file is read by the AI', len(calls) == 2 and not c.get('cached'))
bad = json.loads(json.dumps(GOOD))
bad['quotedTotal'] = {'before': 900, 'sst': 3, 'total': 903}
reply['v'] = bad
n = len(calls)
AR.read_record(blob + b' bad', 'q.pdf')
AR.read_record(blob + b' bad', 'q.pdf')
check('a reading that does not add up is never kept (asked again)', len(calls) - n >= 4, len(calls) - n)

# the workbench reading: kept only when its lines add up to a printed total
reply['v'] = {'supplier': 'Example Freight', 'currency': 'MYR', 'lines': [{'description': 'Ocean freight', 'quantity': 2, 'unitPrice': 100, 'amount': 200},
              {'description': 'BL fee', 'quantity': 1, 'unitPrice': 50, 'amount': 50}, {'description': 'Storage', 'amount': None, 'optional': True}],
              'subtotal': 250, 'tax': 3, 'total': 253}
n = len(calls)
r1 = AR.read(blob + b' wb', 'q.pdf')
r2 = AR.read(blob + b' wb', 'q.pdf')
check('Map supplier quote: the same file again is not asked again', len(calls) - n == 1 and r2['reading'].get('cached') and r2['reading']['lines'] == r1['reading']['lines'])
reply['v'] = dict(reply['v'], subtotal=999, total=1002)
n = len(calls)
AR.read(blob + b' wb2', 'q.pdf')
AR.read(blob + b' wb2', 'q.pdf')
check('Map supplier quote: lines that do not add up are asked again', len(calls) - n == 2)

for f in ('backend/packing_load_ai.py', 'backend/packing_combine_ai.py'):
    s = read(f)
    check(f + ': the same check again answered from the kept answer', "kept = AC.get('pack_" in s and "cached=True" in s and "if str(out.get('summary') or '').strip():" in s)
pr = read('backend/ai_page_reader.py')
check('invoice pages: Haiku reads every page, Sonnet only a page Haiku is not sure of (unchanged)', "_setting('BM_AI_OCR_MODEL2', 'claude-sonnet-5-6')" in pr and "ai_agent.fast_model()" in pr)
check('the quick model is Haiku', "or 'claude-haiku-5-5'" in read('backend/ai_agent.py'))
check('nothing in Chinese', not any('\u3400' <= ch <= '\u9fff' for ch in read('backend/ai_answer_cache.py')))
# ── how a Haiku reading is known to be right: an invoice over several pages is proved with all its pages ──────────
import ai_page_reader as apr  # noqa: E402
os.environ['BM_AI_OCR_FORCE2'] = '1'
check('a page read again: the stronger model reads it', apr.model(1) == 'claude-sonnet-5-6' and apr.model(2) == '')
os.environ['BM_AI_OCR_MODEL2'] = 'off'
check('the stronger model switched off: the usual model', apr.model(1) == 'claude-haiku-5-5')
os.environ.pop('BM_AI_OCR_MODEL2'); os.environ.pop('BM_AI_OCR_FORCE2')
check('normally Haiku first, Sonnet second', apr.model(1) == 'claude-haiku-5-5' and apr.model(2) == 'claude-sonnet-5-6')
sc = read('backend/invoice_scanner.py')
check('a page without a printed total is not said to add up', "no total printed on this page — the rows are checked with the invoice\\'s other pages" in sc)
bo = read('backend/v46_batch_ocr.py')
check('the page worker brings its text lines back (an invoice over pages is proved together)', "BM_KEEP_TABLE_LINES='1'" in bo and "**({'BM_AI_OCR_FORCE2':'1'} if force2 else {})" in bo)

import invoice_scanner as IS  # noqa: E402
import v46_batch_ocr as B  # noqa: E402


def fake_check(d):      # stands in for the printed-total check: this made-up invoice's total is 300.00
    ok = abs(sum(f.get('netRM') or 0 for f in d.get('fees') or []) - 300) < 0.005 and bool(d.get('tableLines'))
    d['tableCheck'] = {'validated': ok, 'total': 300.0} if ok else {'validated': False}
    return d


IS.document_table_check = fake_check
apr.enabled = lambda: True
asked = []


def page_out(model, amounts, page, total=False):
    return {'invoices': [{'aiModel': model, 'tableLines': ['Example Freight invoice EF-1 page %d' % page] + (['TOTAL 300.00'] if total else []),
                          'fees': [{'page': page, 'lineNumber': i + 1, 'description': 'Fee %d' % (i + 1), 'netRM': a} for i, a in enumerate(amounts)]}]}


def fake_run(temp, index, light=False, ai=False, force2=False):
    asked.append((index + 1, force2))
    return page_out('claude-sonnet-5-5', {1: [120.0, 80.0], 2: [100.0]}[index + 1], index + 1, index == 1)


B.run_page = fake_run
first = [page_out('claude-haiku-5-5', [120.0, 60.0], 1), page_out('claude-haiku-5-5', [100.0], 2, True)]


def doc_of(results):
    return {'invoiceRef': 'EF-1', 'pages': [1, 2], 'fees': [f for r in results for f in r['invoices'][0]['fees']],
            'tableLines': [l for r in results for l in r['invoices'][0]['tableLines']], 'tableCheck': {'validated': False},
            'ocrWarnings': ['Read by Claude (claude-haiku-5-5) — check on the PDF: rows do not add up to the printed total']}


doc = doc_of(first)
B.prove_with_stronger_model(b'%PDF-1.4 synthetic', [0, 1], first, [doc])
check('the invoice that did not add up: its Haiku pages are read again by the stronger model', sorted(asked) == [(1, True), (2, True)], asked)
check('the reading that adds up to the printed total is used', doc['tableCheck'].get('validated') and abs(sum(f['netRM'] for f in doc['fees']) - 300) < 0.005, doc)
check('it says so, and the old note goes', any('read again by Claude (claude-sonnet-5-5)' in w for w in doc['ocrWarnings']) and not any(w.startswith('Read by Claude (') for w in doc['ocrWarnings']), doc['ocrWarnings'])
asked.clear()
B.run_page = lambda temp, index, light=False, ai=False, force2=False: (asked.append(index + 1) or page_out('claude-sonnet-5-5', [130.0, 60.0] if index == 0 else [100.0], index + 1, index == 1))
doc = doc_of(first)
before = [f['netRM'] for f in doc['fees']]
B.prove_with_stronger_model(b'%PDF-1.4 synthetic', [0, 1], first, [doc])
check('a second reading that does not add up either changes nothing', [f['netRM'] for f in doc['fees']] == before and not doc['tableCheck'].get('validated') and any('still does not add up' in w for w in doc['ocrWarnings']))
asked.clear()
proved = doc_of(first); proved['tableCheck'] = {'validated': True}
B.prove_with_stronger_model(b'%PDF-1.4 synthetic', [0, 1], first, [proved])
one = doc_of(first[:1]); one['pages'] = [1]
B.prove_with_stronger_model(b'%PDF-1.4 synthetic', [0], first[:1], [one])
check('an invoice that adds up, or of one page, is not read again (no cost)', asked == [], asked)
os.environ['BM_AI_CROSS_CHECK'] = '0'
B.prove_with_stronger_model(b'%PDF-1.4 synthetic', [0, 1], first, [doc_of(first)])
check('BM_AI_CROSS_CHECK=0 turns the second reading off', asked == [], asked)
os.environ.pop('BM_AI_CROSS_CHECK')
print('V1C85 AI TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
