"""1D35 · a quotation costs as little AI credit as its file allows: read by the system when it can prove it, by the quick model next, by the
dear one last. No call leaves this computer: the AI's answers are written here. Synthetic data only."""
import io
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
os.environ['BM_AI_ANSWER_CACHE'] = tempfile.mkdtemp()
os.environ['ANTHROPIC_API_KEY'] = 'test-local'
for k in ('BM_AI_MODEL', 'BM_AI_FAST_MODEL', 'BM_AI_QUOTE_FIRST', 'BM_AI_DISABLED', 'BM_AI_QUOTE_READ', 'BOILERMECH_DATABASE_URL', 'BM_AI_API_URL'):
    os.environ.pop(k, None)
import ai_agent            # noqa: E402
import ai_quote_read as A  # noqa: E402
import ai_usage            # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:700])


def pdf(rows, scan=False, head=True, n=[0]):
    import pymupdf
    n[0] += 1
    d = pymupdf.open()
    p = d.new_page()
    y = 60
    top = ['ALPHA FORWARDING EXAMPLE SDN BHD', 'QUOTATION', 'Quotation No: QT-26-%04d' % n[0], 'Date: 01/12/2026', 'Valid until: 31/12/2026'] + (['From: Port Klang', 'To: Surabaya, Indonesia'] if head else [])
    for t in top:
        p.insert_text((50, y), t, fontsize=11)
        y += 18
    y += 10
    for r in rows:
        for x, t in zip((50, 300, 360, 430), r):
            p.insert_text((x, y), t, fontsize=11)
        y += 20
    if not scan:
        return d.tobytes()
    pix = p.get_pixmap(dpi=200)
    s = pymupdf.open()
    q = s.new_page(width=p.rect.width, height=p.rect.height)
    q.insert_image(q.rect, stream=pix.tobytes('png'))
    return s.tobytes()


ROWS = [('Description', 'Unit', 'Rate (RM)', 'Amount (RM)'), ('Ocean Freight', 'BL', '1,250.00', '1,250.00'), ('Documentation Fee', 'BL', '150.00', '150.00'), ('Forwarding Fee', 'SET', '220.00', '220.00')]
TOTAL = [('Total', '', '', '1,620.00')]


def answer(freight=1250, total=1620):
    return {'supplier': 'Alpha Forwarding Example Sdn Bhd', 'quotationNo': 'QT-26', 'date': '2026-12-01', 'validUntil': '2026-12-31', 'mode': 'LCL', 'direction': 'Export', 'currency': 'MYR',
            'origin': 'Port Klang', 'destination': 'Surabaya, Indonesia', 'cargo': {}, 'quotedTotal': {'before': None, 'sst': None, 'total': total},
            'lines': [{'description': d, 'rate': r, 'unit': u, 'qty': 1, 'amount': r, 'currency': 'MYR'} for d, r, u in (('Ocean Freight', freight, 'BL'), ('Documentation Fee', 150, 'BL'), ('Forwarding Fee', 220, 'SET'))]}


CALLS = []


def ai(**by):
    """by model: the answers it gives, one after another (the last one stays)."""
    CALLS.clear()

    def post(body, timeout, quick=False):
        who = 'haiku' if 'haiku' in body['model'] else 'sonnet'
        CALLS.append((who, timeout))
        a = by[who]
        a = a[min(sum(1 for c in CALLS if c[0] == who), len(a)) - 1] if isinstance(a, list) else a
        if isinstance(a, Exception):
            raise a
        use = {'input_tokens': 10000, 'output_tokens': 3000}
        ai_usage.note(body['model'], use)
        return {'stop_reason': 'end_turn', 'usage': use, 'content': [{'type': 'text', 'text': json.dumps(a)}]}
    ai_agent._post = post


who = lambda: [c[0] for c in CALLS]      # noqa: E731
right, wrong = answer(), answer(1260)

ai(haiku=right, sonnet=right)
g = A.read_saving(pdf(ROWS + TOTAL), 'a.pdf')
check('typed, adds up to its total: no AI at all', who() == [] and g['settled'] and g['readBy'] == 'text' and g['cost'] == {'calls': 0, 'usd': 0.0}, (who(), g.get('settled'), g['record'].get('check'), g['record'].get('origin')))
check('… and every fee is there', sorted(l['rate'] for l in g['record']['lines']) == [150, 220, 1250], g['record']['lines'])

g = A.read_saving(pdf(ROWS + TOTAL, head=False), 'b.pdf')
check('only the route is missing: the quick model says it, the fees stay the system\'s', who() == ['haiku'] and g['record']['origin'] and g['readBy'] == 'text' and g['settled'], (who(), g['record'].get('origin')))

ai(haiku=answer(total=None), sonnet=answer(total=None))
g = A.read_saving(pdf(ROWS), 'c.pdf')
check('typed, no total printed: the quick model, every price found in the text', who() == ['haiku'] and g['settled'], (who(), g.get('settled'), {k: g['record'].get(k) for k in ('unread', 'unsure', 'unprinted', 'check')}))
check('… for a fraction of a cent', g['cost']['calls'] == 1 and abs(g['cost']['usd'] - .0025) < 1e-6, g['cost'])

ai(haiku=answer(1290, None), sonnet=answer(total=None))
g = A.read_saving(pdf(ROWS), 'd.pdf')
check('a price that is printed nowhere: not taken from the quick model', who()[-1] == 'sonnet' and who().count('sonnet') == 1 and 1250 in [l['rate'] for l in g['record']['lines']], (who(), [l['rate'] for l in g['record']['lines']]))

ai(haiku=right, sonnet=right)
S = pdf(ROWS + TOTAL, scan=True)
g = A.read_saving(S, 'e.pdf')
check('a scan that adds up: the quick model alone', who() == ['haiku'] and g['settled'], (who(), g.get('settled'), g['record'].get('check')))
g = A.read_saving(S, 'e.pdf')
check('the same scan again: nothing is asked, nothing is paid', who() == ['haiku'] and g['settled'] and g['cost']['calls'] == 0, (who(), g['cost']))

ai(haiku=wrong, sonnet=right)
g = A.read_saving(pdf(ROWS + TOTAL, scan=True), 'f.pdf')
check('a scan the quick model reads wrong: the stronger one, once', who() == ['haiku', 'haiku', 'sonnet'] and g['settled'] and 1250 in [l['rate'] for l in g['record']['lines']], (who(), g.get('settled')))
check('… waited for long enough', CALLS[-1][1] > 90, CALLS)

ai(haiku=wrong, sonnet=wrong)
g = A.read_saving(pdf(ROWS + TOTAL, scan=True), 'g.pdf')
check('nobody gets it to the total: at most two dear calls, and it says so', who().count('sonnet') <= 2 and not g['settled'], (who(), g.get('settled')))

ai(haiku=ai_agent.AIUnavailable('busy', 529), sonnet=right)
g = A.read_saving(pdf(ROWS + TOTAL, scan=True), 'h.pdf')
check('the quick model does not answer: the other one', who() == ['haiku', 'sonnet'] and g['settled'], who())

os.environ['BM_AI_QUOTE_FIRST'] = '0'
ai(haiku=right, sonnet=right)
g = A.read_saving(pdf(ROWS + TOTAL, scan=True), 'i.pdf')
check('switched off: the stronger one at once, as before', who() == ['sonnet'], who())
os.environ.pop('BM_AI_QUOTE_FIRST')

lines = lambda f, total: {'supplier': 'A', 'currency': 'MYR', 'lines': [{'description': 'Freight', 'quantity': 1, 'unitPrice': f, 'amount': f}, {'description': 'Doc', 'quantity': 1, 'unitPrice': 150, 'amount': 150}], 'subtotal': total, 'total': total}      # noqa: E731
ai(haiku=lines(1250, 1400), sonnet=lines(1250, 1400))
A.read(pdf(ROWS, scan=True), 'j.pdf')
check('Map supplier quote: the quick model when it adds up', who() == ['haiku'], who())
ai(haiku=lines(1251, 1400), sonnet=lines(1250, 1400))
r = A.read(pdf(ROWS, scan=True), 'k.pdf')
check('… one ringgit out is not good enough', who() == ['haiku', 'sonnet'] and r['reading']['lines'][0]['amount'] == 1250, who())

os.environ['BM_AI_DISABLED'] = '1'
ai(haiku=right, sonnet=right)
g = A.read_saving(pdf(ROWS), 'l.pdf')
check('no AI at all: the system\'s own reading', who() == [] and len(g['record']['lines']) == 3, who())
os.environ.pop('BM_AI_DISABLED')

U = {'input_tokens': 10000, 'output_tokens': 3000}
check('prices', abs(ai_usage.cost('claude-sonnet-5-6', U) - .05) < 1e-9 and abs(ai_usage.cost('claude-haiku-5-5', U) - .0025) < 1e-9 and ai_usage.cost('another', U) is None)
check('a very long question to the quick model costs five times more', abs(ai_usage.cost('claude-haiku-5-5', {'input_tokens': 200000}) - .1) < 1e-9)
print(f'{P} passed, {F} failed')
sys.exit(1 if F else 0)
