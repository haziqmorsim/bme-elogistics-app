"""1C99: Ask AI answered by the system itself when Claude is used up, off or out of reach. Synthetic records only; nothing leaves this machine."""
import base64, datetime, html, io, json, os, re, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
os.environ['BOILERMECH_DATABASE_URL'] = 'postgresql://u:p@sandbox.supabase.co/postgres'
os.environ['BM_TEST_SQLITE'] = os.path.join(tempfile.mkdtemp(), 'v1c99.sqlite')
os.environ.update(BM_EGRESS_METER='0')
for k in ('ANTHROPIC_API_KEY', 'BM_ANTHROPIC_API_KEY', 'GEMINI_API_KEY', 'BM_AI_API_URL', 'BM_AI_DISABLED', 'BM_HOSTED'):
    os.environ.pop(k, None)
passed = failed = 0
def check(name, ok, info=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, '<-', str(info)[:500])
import ai_agent, ai_files, ai_tools, assistant_costs, assistant_guide as guide, assistant_local as L, assistant_plus, cost_history

NOW = L.today()
iso = lambda d: d.isoformat()
last_month = (NOW.replace(day=1) - datetime.timedelta(days=3))
def job(i, no, project, status, bids, hist=(), dest='Kuching', **more):
    sups = [{'id': 's%d' % k, 'name': n} for k, n in enumerate(bids)]
    rows = [{'name': fee, 'bids': {'s%d' % k: {'rate': str(v[j]), 'qty': '1', 'uom': 'SET'} for k, v in enumerate(bids.values()) if v[j] is not None}} for j, fee in enumerate(('Documentation', 'THC'))]
    return {'id': 'job%d' % i, 'quotationNumber': no, 'meta': {'project': project, 'origin': 'Port Klang', 'destination': dest, 'weight': '1200', 'cbm': '4.5', 'date': iso(NOW - datetime.timedelta(days=40 - i))},
            'suppliers': sups, 'sections': [{'name': 'Fees', 'rows': rows}], 'managementDecision': {'status': status}, 'status': status, 'decisionHistory': list(hist),
            'createdAt': iso(NOW - datetime.timedelta(days=40 - i)) + 'T02:00:00+00:00', 'updatedAt': iso(NOW - datetime.timedelta(days=40 - i)) + 'T02:00:00+00:00', **more}
AT = iso(NOW) + 'T01:00:00+00:00'
JOBS = [job(1, 'Q-1', 'PB1234', 'Finalized', {'Example Haulage': [50, 400], 'Sample Freight': [60, 450]}, [{'action': 'to_manager', 'at': AT, 'by': 'Ann'}, {'action': 'finalize', 'at': AT, 'by': 'Ben Tan'}], selectedSupplierId='s0'),
        job(2, 'Q-2', 'PB1235', 'Manager Review', {'Example Haulage': [55, 420]}, [{'action': 'to_manager', 'at': AT, 'by': 'Ann'}]),
        job(3, 'Q-3', 'PB1236', 'Preparing', {'Example Haulage': [55, None], 'Sample Freight': [70, 500]}, [{'action': 'to_manager', 'at': AT, 'by': 'Ann'}, {'action': 'to_preparing', 'at': AT, 'by': 'Ben Tan', 'reason': 'Ask for the lashing rate'}], dest='Surabaya'),
        job(4, 'Q-261201', 'PB1237', 'Manager Approved', {'Sample Freight': [70, 500]}, [{'action': 'to_coo', 'at': AT, 'by': 'Ben Tan'}])]
def fee(i, desc, net, sup='EXA', full='Example Haulage Sdn Bhd', project='PB1234', d=None, origin='Port Klang', dest='Kuching', uom='SET', container='', code='04A', service='Export documents'):
    return {'id': i, 'description': desc, 'supplier': sup, 'supplierFull': full, 'projectNo': project, 'shipment': project, 'invoiceDate': iso(d or last_month), 'origin': origin, 'dest': dest, 'uom': uom, 'quantity': 1,
            'netRM': net, 'sstRM': None if net is None else round(net * .06, 2), 'grossRM': None if net is None else round(net * 1.06, 2), 'basis': 'ACTUAL', 'container': container, 'code': code, 'stage': code[:2], 'service': service, 'invoiceRef': 'INV%d' % i}
FEES = [fee(1, 'Documentation fee', 50), fee(2, 'THC 40HC', 900, container='40HC', uom='CNTR', code='04B', service='Terminal charges'), fee(3, 'THC 40HC', 1000, sup='SAM', full='Sample Freight Sdn Bhd', project='PB1235', container='40HC', uom='CNTR', code='04B', service='Terminal charges'),
        fee(4, 'Ocean freight', 5000, sup='SAM', full='Sample Freight Sdn Bhd', project='PB1235', uom='CBM', dest='Surabaya', code='05A', service='Ocean freight'), fee(5, 'Lashing', None, project='PB1236'),
        fee(6, 'Haulage 40HC', 700, d=NOW, container='40HC', uom='TRIP', code='02D', service='Haulage')]
def entry(r, basis='ACTUAL', rate=None, sup=None, uom=None, ref=''):
    f = r['description']
    return {'source': 'journey' if basis == 'ACTUAL' else 'quotation', 'basis': basis, 'date': r['invoiceDate'], 'supplier': sup or r['supplierFull'], 'supplierShort': '' if sup else r['supplier'], 'fee': f, 'feeText': f, 'origin': r['origin'], 'dest': r['dest'],
            'equipment': cost_history.equipment_set(r['container']), 'qty': 1, 'uom': uom or r['uom'], 'net': r['netRM'], 'ref': ref or r['invoiceRef'], 'project': r['projectNo'], 'unitRate': rate if rate is not None else r['netRM']}
HIST = [entry(r) for r in FEES] + [entry(FEES[1], 'QUOTED', 850, 'Third Lines Sdn Bhd', ref='Q-9'), entry(FEES[1], 'QUOTED', 990, 'Sample Freight Sdn Bhd', ref='Q-9')] + [entry(FEES[0], 'QUOTED', v, ref='Q-9') for v in (40, 45, 50)]
REVIEWS = [{'id': 'r1', 'supplier': 'Example Haulage Sdn Bhd', 'invoiceRef': 'IV-77', 'invoiceDate': iso(NOW), 'project': 'PB1234', 'quotationNumber': 'Q-1', 'workflowStage': 'RETURNED_USER', 'createdAt': AT,
            'lines': [{'description': 'THC', 'netRM': 480, 'flags': ['PRICE'], 'approvedFlags': [], 'reason': ''}], 'workflowHistory': [{'action': 'RETURN_USER', 'to': 'RETURNED_USER', 'at': AT, 'by': 'Ben Tan', 'reason': 'Attach the trip record'}]},
           {'id': 'r2', 'supplier': 'Sample Freight Sdn Bhd', 'invoiceRef': 'SF-10', 'invoiceDate': iso(last_month), 'project': 'PB1235', 'workflowStage': 'COO_REVIEW', 'createdAt': iso(last_month) + 'T00:00:00+00:00', 'lines': [{'description': 'THC', 'netRM': 1000, 'flags': []}]}]
WOS = [{'id': 'w1', 'woNo': 'WO26-0001', 'status': 'Issued', 'supplier': 'Example Haulage Sdn Bhd', 'projects': ['PB1234'], 'poDate': iso(NOW), 'subtotal': 450, 'sst': 27, 'total': 477, 'currency': 'MYR', 'source': {'number': 'Q-1'}},
       {'id': 'w2', 'woNo': 'WO26-0002', 'status': 'Issued', 'supplier': 'Sample Freight Sdn Bhd', 'projects': ['PB1235'], 'poDate': iso(last_month), 'subtotal': 500, 'sst': 30, 'total': 530, 'currency': 'MYR', 'signed': True}, {'id': 'w3', 'woNo': 'WO26-0003', 'status': 'Draft', 'supplier': 'Sample Freight Sdn Bhd', 'projects': [], 'poDate': iso(last_month), 'total': 100, 'currency': 'MYR'}]
PACK = [{'id': 'p1', 'label': 'PB1234 drum and tubes', 'savedAt': AT, 'totals': {'packages': 12, 'kg': 8400, 'cbm': 42.5}, 'packages': [{'id': 'C1', 'desc': 'Steam drum', 'kg': 5000, 'cbm': 9, 'L': 6, 'W': 1.2, 'H': 1.25}, {'id': 'C2', 'desc': 'Valves', 'kg': 200, 'cbm': 1}]}, {'id': 'p2', 'label': 'PB1235 spares', 'savedAt': iso(last_month) + 'T00:00:00', 'totals': {'packages': 3, 'kg': 300, 'cbm': 2}}]
DELS = [{'id': 'd1', 'no': 'DL-0001', 'status': 'On the way', 'date': iso(NOW), 'from': 'Port Klang', 'to': 'Kuching', 'plate': 'ABC1234', 'checklist': {'done': 1, 'total': 3, 'missing': ['Loaded lorry', 'Signed delivery order']}, 'chargeableHours': 2.5, 'mismatch': None},
        {'id': 'd2', 'no': 'DL-0002', 'status': 'Delivered', 'date': iso(last_month), 'from': 'Port Klang', 'to': 'Ipoh', 'plate': 'XYZ9', 'checklist': {'done': 3, 'total': 3, 'missing': []}, 'chargeableHours': 0, 'mismatch': 'smaller lorry'}]
class Ctx:
    def __init__(self, no=()): self.no = set(no)
    def can(self, m): return m not in self.no
    def quotations(self): return JOBS
    def reviews(self): return REVIEWS
    def packing_lists(self, with_packages=False): return PACK
    def work_orders(self): return WOS
    def work_order(self, i): return {'header': {}, 'lines': [{'description': 'Haulage', 'qty': 1, 'uom': 'TRIP', 'unitPrice': 450, 'amount': 450}]}
    def trips(self): return [{'id': 't1', 'tripNo': 'T-0011', 'status': 'Quoted', 'customer': 'EXAMPLE CO', 'origin': 'Port Klang', 'destination': 'Ipoh', 'distanceKm': 210, 'lorries': []}]
    def deliveries(self): return DELS
    def fee_records(self): return FEES
    def history_entries(self): return HIST
    def stage_guide(self): return {'01': {'tagline': 'Packed for the road'}}
    def classic(self, q): return {}
ctx = Ctx()
def ask(q, page=None, history=None, c=ctx):
    r = L.answer(c, assistant_plus.to_english(q), page, history) or {}
    return r, str(r.get('answer') or '')
def says(name, q, *words, no=(), **kw):
    r, a = ask(q, **kw)
    check(name, all(w in a for w in words) and not any(w in a for w in no) and r.get('sure') is not False, (q, r.get('intent'), a))
    return r, a

# ── jobs ──
says('jobs waiting for approval', 'how many jobs are waiting for approval', '**1 job**', 'J-2', 'PB1235', no=('J-3 ',))
says('typing mistakes are read', 'quotaion waitng for aproval', 'J-2')
says('the latest job', 'show me the latest job', 'J2612-01', 'PB1237')
says('a job by its number: offers side by side, the lowest complete one', 'status of J-1', 'PB1234', 'Approved & locked', 'Example Haulage', 'RM 450.00', 'RM 60.00 below', 'Ben Tan', '[quote:job1]')
says('a job by its monthly number, and without the zero', 'job J2612-01', 'PB1237'); says('job 2 is J-2', 'job 2', 'PB1235')
says('a job that is not there', 'show J-99', 'no job **J-99**')
says('sent back: by whom and why', 'which jobs were sent back', 'J-3', 'Ask for the lashing rate')
says('a supplier with missing lines is not called the cheapest', 'cheapest quotation for PB1236', 'Sample Freight', no=('Lowest complete offer',))
says('who approved', 'who approved the last quotation', 'Approved by **Ben Tan**')
says('a place name', 'quotations for surabaya', 'J-3')
says('"this job" is the one on the page', 'what is the status of this job', 'PB1235', page={'view': 'quotation', 'facts': {'openQuotation': {'ref': 'quote:job2'}}})
says('"it" is the record of the last answer', 'who approved it', 'Ben Tan', history=[{'question': 'status of J-1', 'answer': '**Job J-1** [quote:job1]'}])
says('"this job" with nothing open: says what to do', 'which supplier is cheapest here', 'Open the job')
says('the fees of the open job against earlier prices', 'is this rate normal compared with history', 'Documentation', 'Middle price', page={'facts': {'openQuotation': {'ref': 'quote:job1'}}})
# ── invoices ──
says('open invoices', 'which invoices are not reviewed yet', 'IV-77', 'SF-10')
says('why an invoice came back', 'why is my invoice rejected', 'IV-77', 'Attach the trip record', 'Ben Tan')
says('invoices with the manager', 'how many invoices are waiting', '**1 invoice**', 'SF-10', no=('IV-77',))
# ── work orders ──
says('not signed yet', 'work orders not signed yet', 'WO26-0001', no=('WO26-0002', 'WO26-0003'))
says('drafts', 'which work orders are still drafts', 'WO26-0003', no=('WO26-0001',))
says('one work order', 'WO26-0001', 'RM 477.00', 'Haulage', 'job J-1', '[wo:w1]')
says('issued this month', 'how much did we issue this month', 'WO26-0001', 'RM 477.00')
# ── packing lists, deliveries, requests ──
says('packing lists', 'what packing lists do we have', '**2 packing lists**', '42.50', 'PB1235 spares')
says('one packing list: totals and the heaviest', 'total weight of the packing list', '8,400 kg', '42.50 CBM', 'Steam drum', '600 × 120 × 125')
says('a packing list by project', 'show the packing list of PB1235', 'PB1235 spares', '300 kg')
says('deliveries this week', 'how many deliveries this week', 'DL-0001', no=('DL-0002',)) if last_month < NOW - datetime.timedelta(days=NOW.weekday()) else None
says('photos missing', 'which deliveries are still missing photos', 'DL-0001', 'Signed delivery order', no=('DL-0002',))
says('not as ordered', 'which lorries were not as ordered', 'DL-0002', no=('DL-0001',))
says('a transport request', 'T-0011', 'EXAMPLE CO', '210 km')
r, a = ask('what is waiting for approval'); check('approvals: jobs and invoices together', 'J-2' in a and 'SF-10' in a, a)
tool = ai_tools.get_packing_list(ctx, {'id_or_label': 'p1'})
check('Claude gets the size of every package too (kept in metres), and older copies in cm', tool['packages'][0]['LxWxH_cm'] == '600x120x125' and tool['heaviest'][0]['no'] == 'C1', tool['packages'])
# ── costs ──
says('a project', 'total cost of PB1234', 'RM 1,650.00', 'RM 99.00', 'J-1' if False else 'Also in the system')
says('a month', 'how much did we spend last month', 'RM 6,950.00', '1 line without an amount')
says('a supplier', 'how much did we pay sample freight', 'RM 6,000.00')
says('a fee price keeps invoiced and quoted apart', 'price of THC 40HC', '950.00 (900.00 – 1,000.00)', '920.00 (850.00 – 990.00)', '2 / 2', 'per container')
says('cheapest supplier in one unit', 'which supplier is cheapest for THC 40HC', 'By supplier', 'Third Lines')
says('is this price normal', 'is RM 2000 normal for THC 40HC', 'above everything recorded')
says('a place that no record has is said', 'haulage 40HC to atlantis', 'no place called')
says('ranking', 'which project cost the most', 'PB1235', 'RM 6,000.00')
says('a project nobody has', 'cost of PB9999', 'not in the records')
says('a period without invoices', 'cost in january 2020', 'No invoiced fee')
says('the trend', 'monthly cost trend', iso(last_month)[:7])
# ── sums, units, boxes, words ──
for q, w in (('12.5 * 340 + 8%', '4,590'), ('8% of 1,250', '100.00'), ('add 8% sst to rm 1250', '1,350'), ('convert 25 tonnes to kg', '25,000 kg'), ('120 x 80 x 100 cm x 5', '4.8 CBM'), ('2.3 tonnes and 5 cbm chargeable', '5 W/M'),
             ('100 / 0', 'divides by zero'), ('25 tonnes to cbm', 'cannot be turned'), ('what is the size of a 40ft container', '12.03'), ('how many pallets fit in a 40HC', '21 pallets'), ('will a 3 x 2.2 x 2.65 m crate fit in a 40hc', 'too high for the door'),
             ('what does THC mean', 'Terminal Handling'), ('difference between CIF and FOB', 'Insurance'), ('incoterms', 'EXW'), ('what is a K2 form', 'exported'), ('what does each review stage mean', 'Sent back'), ('explain the journey stages', 'Packed for the road')):
    says('answered: ' + q, q, w)
check('no sum is seen in a date or a job number', not (ask('12/11/2026')[0].get('intent') == 'sum' or ask('J2612-01')[0].get('intent') == 'sum'))
check('a sum never runs code', all(ask(q)[0].get('intent') != 'sum' for q in ('__import__("os")', '9**9**9**9', 'print(1)')) or '9**9' not in ask('9**9**9**9')[1])
t0 = time.time(); ask('9*9**12**12'); check('a huge power does not hang the server', time.time() - t0 < 2)
# ── how to ──
for q, k in (('how do I create a new job', 'job_create'), ('how do i add a supplier to a quotation', 'job_supplier'), ('how do I import a packing list', 'packing_import'), ('how to combine packages', 'packing_combine'), ('how do I scan an invoice', 'invoice_scan'),
             ('how do I send the work order to the supplier', 'wo_send'), ('how do I make a work order from a job', 'job_work_order'), ('i forgot my password', 'password_forgot'), ('how to add a new user', 'user_add'), ('who can approve a job', 'job_approve'),
             ('why is the job locked', 'job_edit_locked'), ('what do i do after it is signed', 'wo_signed'), ('how do I send a job to the manager', 'job_send'), ('can i delete a job', 'job_delete')):
    check('how to: ' + q, ask(q)[0].get('intent') == 'howto:' + k, ask(q)[0].get('intent'))
# every button name in the guide is on a page of the app — a renamed button makes this fail
web = ' '.join(html.unescape(p.read_text(encoding='utf-8', errors='replace')) for p in (ROOT / 'web').glob('*') if p.suffix in ('.js', '.html'))
flat = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', web)); both = web + flat
missing = []
for key, _, _, _, steps in guide.HOWTO:
    for name in re.findall(r'\*\*(.+?)\*\*', ' '.join(steps)):
        for part in re.split(r'\s*→\s*', name):
            if part.strip() and part.strip() not in both:
                missing.append((key, part))
check('every button the guide names is on a page', not missing, missing)
# ── other languages ──
says('Chinese: this month', '\u8fd9\u4e2a\u6708\u82b1\u4e86\u591a\u5c11\u94b1', 'RM 700.00')
check('Chinese: how to create a job', ask('\u600e\u4e48\u65b0\u589e\u4e00\u4e2ajob')[0].get('intent') == 'howto:job_create')
says('Chinese: not approved yet', '\u6709\u54ea\u4e9b\u62a5\u4ef7\u8fd8\u6ca1\u6279\u51c6', 'J-2')
says('Chinese: a term', 'THC\u662f\u4ec0\u4e48\u610f\u601d', 'Terminal Handling')
says('Malay', 'berapa kos PB1234', 'RM 1,650.00')
check('the answers are in English', not re.search(r'[\u4e00-\u9fff]', ' '.join(ask(q)[1] for q in ('\u8fd9\u4e2a\u6708\u82b1\u4e86\u591a\u5c11\u94b1', 'THC\u662f\u4ec0\u4e48\u610f\u601d'))))
# ── rights ──
shut = Ctx(('quotation', 'verification', 'workorder', 'packing', 'delivery', 'journey', 'quotedata'))
leaks = [q for q in ('show me the latest job', 'J-1', 'which invoices are open', 'why is my invoice rejected', 'WO26-0001', 'list work orders', 'what packing lists do we have', 'deliveries this week', 'T-0011', 'total cost of PB1234', 'price of THC 40HC', 'which project cost the most', 'what is waiting for approval', 'jobs')
         if re.search(r'PB12|RM \d|Ben Tan|DL-0|Example Haulage|WO26-0001\*\* ', ask(q, c=shut)[1])]
check('an account without a page\'s right gets nothing of it', not leaks, leaks)
nf = L.nothing_found(shut, 'PB1234 drum', {}); check('… also when nothing else matches', 'PB1234 drum and tubes' not in nf['answer'], nf['answer'])
# ── nothing found ──
nf = L.nothing_found(ctx, 'steam drum tubes PB1234', {}); check('named things are looked for everywhere', '[packing:p1]' in nf['answer'], nf['answer'])
nf = L.nothing_found(ctx, 'asdfgh qwerty', {}); check('not understood is said plainly, with what can be asked', 'found nothing' in nf['answer'] and nf['sure'] is False and 'Live web' not in nf['answer'] and nf['followups'], nf)
nf = L.nothing_found(ctx, 'what is the freight market like now', {}); check('outside the records: said so', 'outside your own records' in nf['answer'])
class Broken(Ctx):
    def quotations(self): raise RuntimeError('database is locked')
    def reviews(self): raise RuntimeError('x')
try: ask('show me the latest job', c=Broken()); L.nothing_found(Broken(), 'PB1234', {}); check('a table that cannot be read never breaks the chat', True)
except Exception as e: check('a table that cannot be read never breaks the chat', False, e)
says('an e-mail draft', 'draft an e-mail asking a supplier to re-quote', 'Subject', 'revised rate', '[your name]')
# ── Claude used up: asked once, then left alone for a while ──
import requests
os.environ['ANTHROPIC_API_KEY'] = 'k1'
hits = []
class Resp:
    def __init__(s, c, m): s.status_code, s.m, s.text = c, m, m
    def json(s): return {'error': {'message': s.m}} if s.status_code != 200 else {'content': [{'type': 'text', 'text': 'ok'}]}
now = {'r': (400, 'Your credit balance is too low to access the Anthropic API.')}
real_post, real_sleep = requests.post, time.sleep
requests.post = lambda *a, **k: hits.append(1) or Resp(*now['r']); time.sleep = lambda s: None
def call():
    try: ai_agent._post({'model': 'm'}, 5); return ''
    except ai_agent.AIUnavailable as e: return str(e)
a, b = call(), call()
check('used up: one request, then none until the pause is over', len(hits) == 1 and 'used up' in a and a == b, (len(hits), a, b))
check('the person reads one plain line', ai_agent.plain_notice(ai_agent.AIUnavailable(a)).startswith('Claude is used up for now') and 'credit balance' not in ai_agent.plain_notice(ai_agent.AIUnavailable(a)))
os.environ['ANTHROPIC_API_KEY'] = 'k2'; now['r'] = (200, ''); check('another key is tried at once', call() == '' and len(hits) == 2)
os.environ['ANTHROPIC_API_KEY'] = 'k1'; ai_agent._PAUSE['until'] = time.time() - 1; check('after the pause it is asked again (a top-up works by itself)', call() == '' and len(hits) == 3)
now['r'] = (401, 'invalid x-api-key'); call(); n = len(hits); call(); check('a refused key: the same', len(hits) == n)
ai_agent._PAUSE['until'] = 0; now['r'] = (403, 'your account has no access to model x'); call(); n = len(hits); call(); check('a model that is not open does not stop the others', len(hits) == n + 1)
ai_agent._PAUSE['until'] = 0; now['r'] = (400, 'messages: text is too long'); call(); n = len(hits); call(); check('a request that is refused for itself does not stop the others', len(hits) == n + 1)
ai_agent._PAUSE['until'] = 0; now['r'] = (529, 'Overloaded'); call(); n = len(hits); call(); check('busy for a moment: asked again', len(hits) == n + 3)
requests.post, time.sleep = real_post, real_sleep; ai_agent._PAUSE['until'] = 0; os.environ.pop('ANTHROPIC_API_KEY')
# ── files without Claude ──
files = ai_files.clean([{'name': 'offer.csv', 'data': base64.b64encode(b'Fee,Amount\nTHC,900.00\nDocumentation charges,50.00\nGrand Total,950.00\n').decode()}])
r = ai_files.system_answer(files); check('a sheet: what is written in it, its total, and where to read it completely', 'Documentation charges' in r['answer'] and '950.00' in r['answer'] and 'AI Verification' in r['answer'], r['answer'])
r = ai_files.system_answer([{'name': 'photo.jpg', 'kind': 'image', 'data': b'x', 'mime': 'image/jpeg'}, {'name': 'bad.pdf', 'kind': 'pdf', 'data': b'not a pdf'}]); check('a photo or a broken file is said to be unreadable, no error', r['answer'].count('no written text') == 2, r['answer'])
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('the server answers by itself and never sends a question to a public search unless asked', '_system_answer(ctx,resolved_question,page' in srv and "if scope=='web':" in srv and 'needs_web_research' not in srv)
for f in ('assistant_local.py', 'assistant_costs.py', 'assistant_guide.py'):
    check(f + ' is in English', not re.search(r'[\u4e00-\u9fff]', (ROOT / 'backend' / f).read_text(encoding='utf-8')))
print('V1C99 SYSTEM ANSWERS: %d passed, %d failed' % (passed, failed)); sys.exit(1 if failed else 0)
