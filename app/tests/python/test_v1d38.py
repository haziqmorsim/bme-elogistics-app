"""1D38 · nobody waits long for a scan: how long an answer may take, two readers that agree need no third, a heading written once.
No call leaves this computer: the AI's answers are written here. Synthetic data only."""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend'), os.path.dirname(os.path.abspath(__file__))]
os.environ['BM_AI_ANSWER_CACHE'] = tempfile.mkdtemp()
os.environ['ANTHROPIC_API_KEY'] = 'test-local'
for k in ('BM_AI_MODEL', 'BM_AI_DISABLED', 'BM_AI_QUOTE_READ', 'BOILERMECH_DATABASE_URL', 'BM_AI_API_URL'):
    os.environ.pop(k, None)
import ai_agent             # noqa: E402
import ai_page_reader as P_  # noqa: E402
import ai_quote_read as A   # noqa: E402
import quote_pages          # noqa: E402
import quote_text_read as Q  # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:700])


IMG = {'type': 'image'}
TXT = lambda n: {'type': 'text', 'text': 'x' * n}      # noqa: E731
check('one page: a minute at most', A._patience([IMG, TXT(100), {'type': 'text', 'text': A.PROMPT_RECORD}]) == 60)
check('three pages: longer, ten: never beyond the limit', A._patience([IMG] * 3) == 90 and A._patience([IMG] * 10) == A.ASK_LIMIT)
check('an invoice page is not waited for longer than before', P_.TIME_LIMIT <= 45 and P_.TIME_LIMIT_2 <= 70)

r = {'supplier': 'Alpha Example', 'lines': [{'section': 'Origin charges', 'description': 'THC', 'rate': 430, 'unit': 'CONT'}, {'description': 'Seal Fee', 'rate': 35, 'unit': 'CONT'},
                                            {'section': 'Destination charges', 'description': 'D/O Fee', 'rate': 220, 'unit': 'BL'}, {'section': '-', 'description': 'Insurance', 'rate': 90, 'unit': 'LOT'},
                                            {'description': 'Permit', 'rate': 50, 'unit': 'SET'}]}
got = [l.get('section', '') for l in A.record_from(r, True)['lines']]
check('a heading written once stands over the fees after it, until the next', got == ['Origin charges', 'Origin charges', 'Destination charges', '', ''], got)
check('… and other readers write it on every fee, as before', [l.get('section', '') for l in A.record_from(r)['lines']] == ['Origin charges', '', 'Destination charges', '-', ''])


def scan(rows):
    import pymupdf
    d = pymupdf.open()
    p = d.new_page()
    y = 60
    for t in ['ALPHA FORWARDING EXAMPLE SDN BHD', 'QUOTATION', 'Quotation No: QT-26-0001', 'Date: 01/12/2026', 'From: Port Klang', 'To: Surabaya, Indonesia', '']:
        p.insert_text((50, y), t, fontsize=11)
        y += 18
    for r in rows:
        for x, t in zip((50, 300, 380), r):
            p.insert_text((x, y), t, fontsize=11)
        y += 20
    s = pymupdf.open()
    q = s.new_page(width=p.rect.width, height=p.rect.height)
    q.insert_image(q.rect, stream=p.get_pixmap(dpi=200).tobytes('png'))
    return s.tobytes()


ROWS = [('Description', 'Unit', 'Rate (RM)'), ('Ocean Freight', 'BL', '1,250.00'), ('Documentation Fee', 'BL', '150.00'), ('Forwarding Fee', 'SET', '220.00')]
HEAD = 'ALPHA FORWARDING EXAMPLE SDN BHD\nQUOTATION\nQuotation No: QT-26-0001\nDate: 01/12/2026\nFrom: Port Klang\nTo: Surabaya, Indonesia\n'
copy_ = lambda freight: HEAD + '\n'.join('      '.join((a, b, freight if a == 'Ocean Freight' else c)) for a, b, c in ROWS)      # noqa: E731
CALLS = []


def reader(page_text):
    class Apr:
        LAST = P_.LAST
        prepare = staticmethod(lambda page: 'png')
        model = staticmethod(lambda t=1: 'claude-haiku-5-5' if t == 1 else 'claude-sonnet-5-6')
        transcribe = staticmethod(lambda png, tier=1: CALLS.append('page%d' % tier) or page_text)
    quote_pages._ai_reader = lambda: Apr


def strong(body, timeout, quick=False):
    CALLS.append('strong')
    a = {'supplier': 'Alpha Forwarding Example Sdn Bhd', 'origin': 'Port Klang', 'destination': 'Surabaya', 'lines': [{'description': d, 'rate': r_, 'unit': u} for d, u, r_ in (('Ocean Freight', 'BL', 1250), ('Documentation Fee', 'BL', 150), ('Forwarding Fee', 'SET', 220))]}
    return {'stop_reason': 'end_turn', 'usage': {}, 'content': [{'type': 'text', 'text': json.dumps(a)}]}


ai_agent._post = strong
S = scan(ROWS)
reader(copy_('1,250.00'))
g = Q.best(S, 'a.pdf')
check('no total printed, both readers see the same prices: the strong model is not asked', CALLS == ['page1'] and g.get('twice') and [l['rate'] for l in g['record']['lines']] == [1250, 150, 220], (CALLS, g['record']['lines']))
CALLS.clear()
reader(copy_('1,280.00'))


g = Q.best(S, 'b.pdf')
check('they differ: the strong model decides', CALLS[0] == 'page1' and 'strong' in CALLS and [l['rate'] for l in g['record']['lines']] == [1250, 150, 220], (CALLS, g['record']['lines']))
check('… and with Tesseract on its side nothing is left to doubt', not g['record'].get('unsure') and g['readBy'] == 'ai', g['record'].get('unsure'))
print(f'{P} passed, {F} failed')
sys.exit(1 if F else 0)
