"""1D10 · Scanning takes less time, with the same checks: requests that only wait let others read their PDF, the head of an invoice is
read while Claude reads the page, a long scan is read four pages at a time without a pause, a quotation is read once. Synthetic only."""
import io
import json
import os
import re
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
os.environ['ANTHROPIC_API_KEY'] = 'sk-ant-test'
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


read = lambda f: open(os.path.join(ROOT, f), encoding='utf-8').read()

# ── the turn of the PDF library is given back while a request waits
import pdf_turn as T      # noqa: E402
order = []


def other():
    with T.TURN:
        order.append('other')


with T.TURN:
    t = threading.Thread(target=other)
    t.start()
    time.sleep(.1)
    check('one at a time', order == [])
    with T.away():
        t.join(2)
        check('while it waits, another has its turn', order == ['other'] and not T.TURN.mine())
        with T.away():
            pass
    check('and it has its own back', T.TURN.mine())
check('free at the end', not T.TURN.locked())
with T.away():
    check('without a turn nothing happens', not T.TURN.locked())

# ── a quotation is asked for once; looked at again, "same" is enough; the system's reading comes with it
import openpyxl      # noqa: E402
import ai_agent      # noqa: E402
import ai_answer_cache as AC      # noqa: E402
import ai_quote_read as A      # noqa: E402
ai_agent.configured = lambda: True
ai_agent.provider = lambda: 'claude'
AC.get = lambda *a, **k: None
AC.put = lambda *a, **k: None
wb = openpyxl.Workbook()
for r in [['EXAMPLE LOGISTICS SDN BHD'], ['QUOTATION'], [], ['Description', 'Unit', 'Rate (RM)'], ['Customs Clearance', 'per set', 250.0], ['Delivery Order Fee', 'per B/L', 180.0], ['Seal Fee', 'per container', 25.5]]:
    wb.active.append(r)
b = io.BytesIO()
wb.save(b)
LINES = [{'description': 'Customs Clearance', 'rate': 250, 'unit': 'SET'}, {'description': 'Delivery Order Fee', 'rate': 180, 'unit': 'BL'}, {'description': 'Seal Fee', 'rate': 25.5, 'unit': 'CONT'}]
asked = []


def answers(*a):
    asked.clear()

    def send(body, deadline=None, **k):
        asked.append(body)
        return {'content': [{'type': 'text', 'text': json.dumps(a[min(len(asked), len(a)) - 1])}], 'stop_reason': 'end_turn'}
    ai_agent._send = send
    return A.read_record(b.getvalue(), 'q.xlsx')


got = answers({'supplier': 'EXAMPLE LOGISTICS SDN BHD', 'lines': LINES})
rec = got['record']
check('a short answer, only the keys that say something, is a whole reading', len(asked) == 1 and [(l['type'], l['rate'], l['uom'], l['currency'], l['cond']) for l in rec['lines'] if 'cond' in l or l.setdefault('cond', '') == '']
      == [('Customs Clearance', 250.0, 'SET', 'MYR', ''), ('Delivery Order Fee', 180.0, 'BL', 'MYR', ''), ('Seal Fee', 25.5, 'CONT', 'MYR', '')], rec['lines'])
check('nothing proves it: the reading of the system comes with it', [l['rate'] for l in (got.get('text') or {}).get('record', {}).get('lines', [])] == [250.0, 180.0, 25.5], got.get('text'))
got = answers({'supplier': 'EXAMPLE LOGISTICS SDN BHD', 'lines': LINES + [{'description': 'Total', 'rate': 455.5, 'unit': 'LOT'}][:0], 'quotedTotal': {'total': 455.5}})
check('proved by its total: not needed', 'text' not in got, got.get('text'))
wrong = [dict(LINES[0], rate=260)] + LINES[1:]
got = answers({'lines': wrong}, {'same': True})
check('looked at again, "same" is an answer: the price stays marked', len(asked) == 2 and got['record']['lines'][0]['rate'] == 260 and (got['record'].get('unsure') or got['record'].get('unprinted')), (len(asked), got['record'].get('unsure')))
check('the words for the second look allow it', '{"same": true}' in A.PROMPT_RECHECK.format(why='x') and 'leave out every key' in A.PROMPT_RECORD)
check('the page takes the reading that came with it', '(ai && ai.text) || null' in read('web/quote_records.js'))
check('the workbench does not ask Claude twice for one file', 'srv&&srv.asked?null:await qaAiRead(' in read('web/quotation_workbench.js') and "mine['asked'] = True" in read('backend/quote_text_read.py'))

# ── the head of an invoice page is read while Claude reads the page
import ai_page_check as CK      # noqa: E402
import invoice_scanner as SC      # noqa: E402
import page_image      # noqa: E402
page_image.raster = lambda page: 'picture'


def slow(img):
    time.sleep(.4)
    return 'head of ' + img


CK.head = slow
t0 = time.time()
look = SC._ai_head(object())
began = time.time() - t0
time.sleep(.5)
t1 = time.time()
check('it begins at once and is ready when Claude is', began < .2 and look() == 'head of picture' and time.time() - t1 < .1, (began, time.time() - t1))
src = read('backend/invoice_scanner.py')
check('… and it is used for the check of the number', '_ai_look=_ai_head(page)\n       _ai_text=_apr.transcribe(_ai_png,1)' in src and '_ai_fields,_ai_tier1,_ai_look)' in src)

# ── a long scan on the cloud host
import ai_page_reader as APR      # noqa: E402
import scan_parts as SP      # noqa: E402
APR.enabled = lambda: True
check('twelve pages in a request, read as they come', SP.batch_size() == 12)
now, top, lock, done = [0], [0], threading.Lock(), []


def page(ref, n, ai=False):
    if not ai:
        done.append(n)
        return {'page': n, 'needsFull': False}
    with lock:
        now[0] += 1
        top[0] = max(top[0], now[0])
    time.sleep(.3 if n == 1 else .1)
    with lock:
        now[0] -= 1
    return {'page': n, 'needsFull': n > 5}


SP.page = page
t0 = time.time()
out = SP.pages('ref', list(range(1, 13)))
check('four at a time, no waiting for the slowest of four', top[0] == 4 and time.time() - t0 < .6, (top[0], time.time() - t0))
check('three pages at most are read again here; the rest are asked for one by one', len(done) == 3 and sum(r['needsFull'] for r in out) == 4, (done, out))
up = read('web/bm_big_upload.js')
check('… by the page, which also shows how many are read', "if (got.pages[k].needsFull) await one(got.pages[k].page)" in up and "base + 'state'" in up)
check('the server answers how many', "scan_parts.state(req.get('ref'))" in read('server.py') and 'choose|pages|page|state|finish' in read('server.py'))
for f_ in ('backend/pdf_turn.py', 'backend/ai_quote_read.py', 'backend/scan_parts.py', 'tests/python/test_v1d10.py'):
    check(f_ + ' is in English', not re.search('[\u4e00-\u9fff]', read(f_)))
print('1D10: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
