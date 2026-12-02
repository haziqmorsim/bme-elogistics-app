"""1C23: Ask AI — period, cost per km, project ranking, invoice count, cheapest supplier, Chinese answers (synthetic data)."""
import datetime, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import assistant_plus as ap   # noqa: E402
P = F = 0


def check(n, ok, i=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', n, '<-', str(i)[:300])


T = datetime.date(2026, 12, 1)
p = ap.period('上个月总共花了多少运费？', T)
check('上个月 = Nov 2026', p and p[0] == datetime.date(2026, 11, 1) and p[1] == datetime.date(2026, 11, 30) and p[3] == '2026年11月' and '上个月' not in p[4], p)
check('last month / this year / Nov 2026 / 2026-10 / 10月', ap.period('total last month', T)[2] == 'Nov 2026' and ap.period('cost this year', T)[2] == '2026'
      and ap.period('THC in Nov 2026', T)[2] == 'Nov 2026' and ap.period('THC 2026-10', T)[2] == 'Oct 2026' and ap.period('10月 Sibu', T)[3] == '2026年10月')
check('no period → None', ap.period('THC to Sibu', T) is None)


def r(i, **k):
    base = {'id': i, 'basis': 'ACTUAL', 'netRM': 100.0, 'invoiceDate': '2026-11-05', 'supplier': 'Alpha Haulage Sdn Bhd', 'shipment': 'ST0001', 'code': '07A',
            'description': 'Transport 40ft trailer', 'origin': 'CATHAY ENGINEERING SDN BHD · KLANG', 'dest': 'BACRE GEBENG SDN BHD · PAHANG', 'invoiceRef': 'INV-1',
            'quantity': 1, 'uom': 'TRIP'}
    base.update(k)
    return base


recs = [r(1, netRM=1758.0), r(2, netRM=2051.0, invoiceDate='2026-10-02', invoiceRef='INV-2', supplier='Beta Logistics Sdn Bhd'),
        r(3, netRM=80.0, description='Toll charges', invoiceRef='INV-2'),
        r(4, netRM=50.0, code='05B', description='Bill of Lading fee', uom='SET', shipment='PB0002', invoiceRef='INV-3', origin='PORT KLANG', dest='Sibu'),
        r(5, netRM=35.0, code='05B', description='B/L fee', uom='SET', shipment='PB0003', invoiceRef='INV-4', supplier='Beta Logistics Sdn Bhd', origin='PORT KLANG', dest='Sibu'),
        r(6, netRM=9000.0, code='05A', description='Ocean freight', uom='CBM', quantity=10, shipment='PB0002(A)', invoiceRef='INV-3', origin='PORT KLANG', dest='Sibu')]
a = ap.answer('Cathay Klang 到 BACRE Gebeng 每公里多少钱', recs)
check('cost per km: Google km of the route, toll line left out, answered in Chinese', a and '293' in a['title'] and len(a['plusTable']['rows']) == 2 and '每公里' in a['answer'] and a['language'] == 'zh', a)
check('… RM per km of the latest trip', a and '6.00' in a['plusTable']['rows'][0][-1], a and a['plusTable']['rows'])
b = ap.answer('哪个项目最贵？', recs)
check('project ranking sums every line of a project (PB0002 + PB0002(A))', b and b['plusTable']['rows'][0][1] == 'PB0002' and b['plusTable']['rows'][0][2] == '9,050.00', b and b['plusTable']['rows'][:2])
c = ap.answer('How many invoices from Alpha Haulage?', recs)
check('invoice count = distinct invoice numbers, not fee lines', c and c['answer'].startswith('Alpha Haulage Sdn Bhd: 3 invoice(s)'), c and c['answer'])
d = ap.answer('Which supplier is the cheapest for B/L fee?', recs)
check('cheapest supplier compares the same billing unit', d and d['plusTable']['rows'][0][1] == 'Beta Logistics Sdn Bhd' and 'SET' in d['answer'], d and d['answer'])
check('other questions go to the general engine', ap.answer('Show THC to Sibu', recs) is None)
z = ap.zh_lead('Sibu 的 THC 多少钱', {'recordCount': 4, 'actual': {'amount': 18045.0}, 'answer': 'Matched 4 fee lines.'})
check('Chinese question: Chinese sentence first', z['answer'].startswith('共找到 4 笔费用，实际 NET 合计 RM 18,045.00。'))
srv = open(os.path.join(ROOT, 'server.py'), encoding='utf-8').read()
check('server: direct answers first, period filter before the general engine', 'assistant_plus.answer(resolved_question,pool)' in srv and 'assistant_plus.in_period(full,per)' in srv)
print(f'V1C23 ASK AI TESTS: {P} passed, {F} failed')
sys.exit(1 if F else 0)
