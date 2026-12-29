"""1D35 / 1D36 · a quotation costs as little AI credit as its file allows: read by the system when it can prove it, else by the strong model
at once — never by a weaker one first. No call leaves this computer: the AI's answers are written here. Synthetic data only."""
import io
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
os.environ['BM_AI_ANSWER_CACHE'] = tempfile.mkdtemp()
os.environ['ANTHROPIC_API_KEY'] = 'test-local'
for k in ('BM_AI_MODEL', 'BM_AI_FAST_MODEL', 'BM_AI_DISABLED', 'BM_AI_QUOTE_READ', 'BOILERMECH_DATABASE_URL', 'BM_AI_API_URL'):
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


CALLS, SIZE = [], []


def ai(**by):
    """by model: the answers it gives, one after another (the last one stays)."""
    CALLS.clear()

    def post(body, timeout, quick=False):
        who = 'haiku' if 'haiku' in body['model'] else 'sonnet'
        CALLS.append((who, timeout))
        SIZE.append(body['max_tokens'])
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

ai(sonnet=right)
g = A.read_saving(pdf(ROWS + TOTAL), 'a.pdf')
check('typed, adds up to its total: no AI at all', who() == [] and g['settled'] and g['readBy'] == 'text' and g['cost'] == {'calls': 0, 'usd': 0.0}, (who(), g.get('settled'), g['record'].get('check'), g['record'].get('origin')))
check('… and every fee is there', sorted(l['rate'] for l in g['record']['lines']) == [150, 220, 1250], g['record']['lines'])

ai(sonnet=right)
g = A.read_saving(pdf(ROWS + TOTAL, head=False), 'b.pdf')
check('only the route is missing: that alone is asked, with a short answer; the fees stay the system\'s', who() == ['sonnet'] and SIZE[-1] == 3000 and g['record']['origin'] and g['readBy'] == 'text' and g['settled'], (who(), SIZE, g['record'].get('origin')))

ai(sonnet=right)
g = A.read_saving(pdf(ROWS + TOTAL + [('Storage after 3 free days RM 45.00 per day', '', '', '')]), 'b2.pdf')
check('a charge in the terms: in a fee, or the file is read by the strong model', any(l['rate'] == 45 for l in g['record']['lines']) or who()[:1] == ['sonnet'], (who(), g['record']['lines']))

ai(sonnet=answer(total=None))
g = A.read_saving(pdf(ROWS), 'c.pdf')
check('typed, no total printed: the strong model, once', who() == ['sonnet'] and [l['rate'] for l in g['record']['lines']] == [1250, 150, 220], (who(), g['record']['lines']))
check('… and what it came to is told', g['cost'] == {'calls': 1, 'usd': .05}, g['cost'])

ai(sonnet=[answer(1290, None), answer(total=None)])
g = A.read_saving(pdf(ROWS), 'd.pdf')
check('a price that is printed nowhere is looked at again', who() == ['sonnet', 'sonnet'] and 1250 in [l['rate'] for l in g['record']['lines']] and 1290 not in [l['rate'] for l in g['record']['lines']], (who(), [l['rate'] for l in g['record']['lines']]))

ai(sonnet=right)
S = pdf(ROWS + TOTAL, scan=True)
g = A.read_saving(S, 'e.pdf')
check('a scan: the strong model at once, once', who() == ['sonnet'] and g['settled'], (who(), g.get('settled'), g['record'].get('check')))
check('… waited for long enough (an answer nobody waits for is paid as well)', CALLS[-1][1] > 90, CALLS)
g = A.read_saving(S, 'e.pdf')
check('the same scan again: nothing is asked, nothing is paid', who() == ['sonnet'] and g['settled'] and g['cost']['calls'] == 0, (who(), g['cost']))

ai(sonnet=wrong)
g = A.read_saving(pdf(ROWS + TOTAL, scan=True), 'g.pdf')
check('never to the total: two calls at most, and it says so', len(who()) <= 2 and not g['settled'], (who(), g.get('settled')))

ai(sonnet=ai_agent.AIUnavailable('busy', 529))
g = A.read_saving(pdf(ROWS), 'h.pdf')
check('the AI does not answer: the system\'s own reading, not called proven', g['readBy'] == 'text' and not g['settled'] and len(g['record']['lines']) == 3, g.get('settled'))

DO = {'lines': [{'type': 'Freight', 'rate': 100, 'uom': 'BL'}], 'quotedTotal': {'total': 106}, 'check': {'ok': True, 'theirs': 106, 'diff': 0}}
check('the total of another option and a date are no forgotten fee', A.settled(DO, {'text': 'Freight RM 100.00\nTailgate truck RM 1,072.00 + SST 6% = RM 1,136.32\nPrepared by AX RM 21.09.26'}), A._forgotten('Tailgate truck RM 1,072.00 + SST 6% = RM 1,136.32', DO))
THREE = {**DO, 'lines': [{'type': 'THC', 'rate': 100, 'uom': 'SHPT', 'qty': 3}]}
check('a quantity with no unit printed is left to the strong model', not A.settled(THREE) and A.settled(DO))
check('a price in the terms is one', not A.settled(DO, {'text': 'Freight RM 100.00\nStorage RM 45.00 per day after three days'}))

os.environ['BM_AI_DISABLED'] = '1'
ai(sonnet=right)
g = A.read_saving(pdf(ROWS), 'l.pdf')
check('no AI at all: the system\'s own reading', who() == [] and len(g['record']['lines']) == 3, who())
os.environ.pop('BM_AI_DISABLED')

U = {'input_tokens': 10000, 'output_tokens': 3000}
check('prices', abs(ai_usage.cost('claude-sonnet-5-6', U) - .05) < 1e-9 and abs(ai_usage.cost('claude-haiku-5-5', U) - .0025) < 1e-9 and ai_usage.cost('another', U) is None)
check('a very long question to the quick model costs five times more', abs(ai_usage.cost('claude-haiku-5-5', {'input_tokens': 200000}) - .1) < 1e-9)
print(f'{P} passed, {F} failed')
sys.exit(1 if F else 0)
