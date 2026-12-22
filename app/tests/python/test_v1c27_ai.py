"""1C27 Ask AI on Claude — the read-only tools and the question loop, with synthetic data only (no network, no key)."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
import ai_tools  # noqa: E402
import ai_agent  # noqa: E402

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:400])


FEES = [
    {'id': 1, 'projectNo': 'TP1001T', 'shipment': 'TP1001T', 'supplier': 'ALPHA', 'supplierFull': 'Alpha Shipping Sdn Bhd', 'description': 'OCEAN FREIGHT 40HC',
     'quantity': 2, 'uom': 'CNTR', 'netRM': 4000.0, 'sstRM': 0.0, 'grossRM': 4000.0, 'origin': 'Port Klang', 'dest': 'Bintulu', 'container': '40HC',
     'invoiceDate': '2026-09-10', 'invoiceRef': 'INV-A1', 'code': '05A', 'stage': '05', 'service': 'Ocean freight', 'basis': 'ACTUAL'},
    {'id': 2, 'projectNo': 'TP1001T', 'shipment': 'TP1001T', 'supplier': 'ALPHA', 'supplierFull': 'Alpha Shipping Sdn Bhd', 'description': 'B/L FEE',
     'quantity': 1, 'uom': 'BL', 'netRM': 150.0, 'sstRM': 9.0, 'grossRM': 159.0, 'origin': 'Port Klang', 'dest': 'Bintulu', 'container': '',
     'invoiceDate': '2026-09-10', 'invoiceRef': 'INV-A1', 'code': '04A', 'stage': '04', 'service': 'Export documents', 'basis': 'ACTUAL'},
    {'id': 3, 'projectNo': 'TP2002T', 'shipment': 'TP2002T', 'supplier': 'BETA', 'supplierFull': 'Beta Haulage Sdn Bhd', 'description': 'TRANSPORT 20T SUBANG - WESTPORT',
     'quantity': 1, 'uom': 'TRIP', 'netRM': 900.0, 'sstRM': 54.0, 'grossRM': 954.0, 'origin': 'Boilermech, Subang', 'dest': 'Westport', 'container': '',
     'invoiceDate': '2026-10-02', 'invoiceRef': 'BH-77', 'code': '02D', 'stage': '02', 'service': 'Factory to port', 'basis': 'ACTUAL'},
    {'id': 4, 'projectNo': 'TP2002T', 'shipment': 'TP2002T', 'supplier': 'BETA', 'description': 'BILL OF LADING', 'quantity': 1, 'uom': 'BL', 'netRM': 120.0,
     'sstRM': 7.2, 'grossRM': 127.2, 'origin': 'Port Klang', 'dest': 'Bintulu', 'invoiceDate': '2026-10-05', 'invoiceRef': 'BH-78', 'code': '04A', 'stage': '04',
     'service': 'Export documents', 'basis': 'ACTUAL', '_archived': True},
]
QUOTES = [{
    'id': '11111111-1111-4111-8111-111111111111', 'quotationNumber': 'Q-7', 'status': 'Preparing', 'managementDecision': {'status': 'Manager Review'},
    'meta': {'project': 'TP1001T Bintulu', 'origin': 'Boilermech, Subang', 'destination': 'Bintulu', 'date': '2026-09-01'},
    'suppliers': [{'id': 'a', 'name': 'Alpha Shipping', 'equipmentPlan': [{'qty': '2', 'type': '40HC'}], 'discount': '0', 'sstAmount': '0'},
                  {'id': 'b', 'name': 'Beta Lines', 'equipmentPlan': [{'qty': '2', 'type': '40HC'}], 'discount': '50', 'sstAmount': '10'},
                  {'id': 'c', 'name': 'Gamma Freight', 'equipmentPlan': [], 'discount': '0', 'sstAmount': '0'}],
    'sections': [{'name': 'Freight', 'rows': [
        {'name': 'Ocean freight', 'bids': {'a': {'rate': '2000', 'qty': '2', 'uom': '40HC', 'fx': '1'}, 'b': {'rate': '1900', 'qty': '2', 'uom': '40HC', 'fx': '1'},
                                           'c': {'rate': 'USD 450', 'qty': '2', 'uom': '40HC', 'fx': '1'}}},
        {'name': 'B/L fee', 'bids': {'a': {'rate': '150', 'qty': '1', 'uom': 'BL'}, 'b': {'notApplicable': True, 'includedIn': 'freight'}, 'c': {'rate': '100', 'qty': '1', 'uom': 'BL'}}}]}]}]
REVIEWS = [{'id': '22222222-2222-4222-8222-222222222222', 'supplier': 'ALPHA SHIPPING SDN BHD', 'invoiceRef': 'INV-A1', 'invoiceDate': '2026-09-10', 'project': 'TP1001T',
            'origin': 'Port Klang', 'dest': 'Bintulu', 'workflowStage': 'MANAGER_REVIEW', 'quotationNumber': 'Q-7',
            'lines': [{'description': 'OCEAN FREIGHT', 'quantity': 2, 'uom': 'CNTR', 'unitPrice': 2000, 'netRM': 4000, 'flags': ['RATE_ABOVE_QUOTE'], 'approvedFlags': [],
                       'reason': 'Peak season surcharge'},
                      {'description': 'B/L FEE', 'quantity': 1, 'uom': 'BL', 'unitPrice': 150, 'netRM': 150, 'flags': [], 'approvedFlags': []}]}]
PACKING = [{'id': 'pk1', 'label': 'TP1001T · 1st shipment', 'file': 'TP1001T.xlsx', 'savedAt': '2026-08-30', 'model': '10T boiler',
            'totals': {'packages': 3, 'kg': 15500, 'cbm': 62.5}, 'byCategory': {'Pressure parts': {'packages': 1, 'kg': 12000, 'cbm': 40}},
            'vendors': [], 'info': {'customer': 'Synthetic Mill'}, 'find': 'steam drum | valve',
            'packages': [{'id': 'P1', 'desc': 'STEAM DRUM', 'cat': 'Pressure parts', 'n': 1, 'kg': 12000, 'cbm': 40, 'l': 800, 'w': 250, 'h': 200},
                         {'id': 'P2', 'desc': 'VALVE CRATE', 'cat': 'Valves', 'n': 2, 'kg': 1750, 'cbm': 11.25, 'items': [{'desc': 'Safety valve'}]}]}]


class Ctx:
    def __init__(self, allowed=('journey', 'quotation', 'verification', 'packing', 'quotedata', 'workorder')):
        self.allowed = set(allowed)

    def can(self, module):
        return module in self.allowed

    def fee_records(self):
        return [dict(r) for r in FEES]

    def history_entries(self):
        import cost_history
        return cost_history.normalise_sources([r for r in FEES if not r.get('_archived')], QUOTES, [])

    def quotations(self):
        return json.loads(json.dumps(QUOTES))

    def reviews(self):
        return json.loads(json.dumps(REVIEWS))

    def packing_lists(self, with_packages=False):
        out = json.loads(json.dumps(PACKING))
        if not with_packages:
            for p in out:
                p.pop('packages', None)
        return out

    def classic(self, q):
        return {'title': 'Local', 'answer': 'local answer for ' + q, 'recordCount': 1, 'sources': [{'id': 1, 'description': 'OCEAN FREIGHT 40HC', 'netRM': 4000}]}

    def stage_guide(self):
        return {'05': {'tagline': 'Sea freight', 'summary': 'The vessel carries the cargo.'}}


ctx = Ctx()
run = lambda name, args, c=ctx: json.loads(ai_tools.run(c, name, args))

# ── search_fees
r = run('search_fees', {'project': 'TP1001T'})
check('fees by project', r['count'] == 2 and r['totalNetRM'] == 4150.0 and r['totalSstRM'] == 9.0, r)
check('fee rows carry references', {x['ref'] for x in r['rows']} == {'fee:1', 'fee:2'}, r['rows'])
check('unit price = net / qty', next(x for x in r['rows'] if x['ref'] == 'fee:1')['unitPriceRM'] == 2000.0)
r = run('search_fees', {'fee': 'Bill of Lading'})
check('fee meaning: B/L = Bill of Lading, archived left out', [x['ref'] for x in r['rows']] == ['fee:2'], r)
r = run('search_fees', {'fee': 'B/L', 'include_archived': True})
check('archived on request', {x['ref'] for x in r['rows']} == {'fee:2', 'fee:4'}, r)
r = run('search_fees', {'date_from': '2026-10', 'date_to': '2026-10'})
check('month period', [x['ref'] for x in r['rows']] == ['fee:3'], r)
r = run('search_fees', {'supplier': 'Beta Haulage'})
check('supplier by full name', r['count'] == 1 and r['rows'][0]['supplier'] == 'BETA', r)
r = run('search_fees', {'query': 'transport westport'})
check('free words', r['count'] == 1, r)
r = run('search_fees', {'sort': 'amount_desc', 'limit': 1})
check('sort and limit; totals cover all', r['shown'] == 1 and r['rows'][0]['ref'] == 'fee:1' and r['count'] == 3, r)
check('no access → refused', 'error' in run('search_fees', {}, Ctx(allowed=())))

# ── price history
r = run('price_history', {'fee': 'B/L fee', 'origin': 'Port Klang', 'destination': 'Bintulu'})
check('price history finds the B/L fee', r.get('count', 0) >= 1 and any(x.get('unitRate') in (150.0, 150) for x in r['rows']), r)
check('price history needs a fee', 'error' in run('price_history', {}))

# ── projects
r = run('project_summary', {'project': 'tp1001t'})
check('project total', r['totalNetRM'] == 4150.0 and r['feeLines'] == 2, r)
check('project invoices grouped', len(r['invoices']) == 1 and r['invoices'][0]['lines'] == 2, r.get('invoices'))
check('project brings its quotation, review and packing list', r['quotations'][0]['quotationNumber'] == 'J-7' and   # 1C75: the model reads job numbers as J-<n>
       r['invoiceReviews'][0]['invoiceRef'] == 'INV-A1'
      and r['packingLists'][0]['ref'] == 'packing:pk1', r)
r = run('list_projects', {'sort': 'cost_desc'})
check('projects by cost', [p['project'] for p in r['projects']] == ['TP1001T', 'TP2002T'], r)

# ── quotations
r = run('search_quotations', {'destination': 'Bintulu'})
q = r['quotations'][0]
tot = {s['supplier']: s for s in q['suppliers']}
check('supplier totals', tot['Alpha Shipping']['totalRM'] == 4150.0 and tot['Beta Lines']['totalRM'] == 3760.0, tot)
check('USD without exchange rate is not priced', tot['Gamma Freight']['missingLines'] == 1 and tot['Gamma Freight']['pricedLines'] == 1, tot)
check('lowest complete offer ignores incomplete ones', q['lowestCompleteSupplier'] == 'Beta Lines', q)
check('status from the management decision', q['status'] == 'Manager Review', q)
r = run('get_quotation', {'id_or_number': 'Q-7'})
check('quotation by number with fee rows (1C75: shown as J-7)', r['quotationNumber'] == 'J-7' and len(r['fees']) == 2 and r['fees'][1]['bids'][1].get('notApplicable'), r)
check('unknown quotation', 'error' in run('get_quotation', {'id_or_number': 'Q-999'}))

# ── invoice reviews
r = run('search_invoice_reviews', {'supplier': 'Alpha'})
check('review found with open issues', r['count'] == 1 and r['reviews'][0]['linesNeedingAttention'] == 1, r)
r = run('get_invoice_review', {'id_or_invoice_ref': 'INV-A1'})
check('review lines with reason', r['lines'][0]['openFlags'] == ['RATE_ABOVE_QUOTE'] and r['lines'][0]['reason'] == 'Peak season surcharge', r)
check('no verification access → refused', 'error' in run('search_invoice_reviews', {}, Ctx(allowed=('journey',))))

# ── packing lists
r = run('search_packing_lists', {'query': 'steam drum'})
check('packing list found by an item', r['count'] == 1 and r['packingLists'][0]['totals']['kg'] == 15500, r)
r = run('get_packing_list', {'id_or_label': 'pk1'})
check('packing list packages and dimensions', r['packageCount'] == 2 and r['packages'][0]['LxWxH_cm'] == '800x250x200' and r['heaviest'][0]['desc'] == 'STEAM DRUM', r)

# ── stages, maths, classic engine
r = run('journey_stages', {'stage': '05'})
check('stage codes and guide', any(x['code'] == '05A' for x in r['feeCodes']) and r['guide'][0]['stage'] == '05', r)
r = run('calculate', {'expressions': ['4000+150', '(4150-3760)/3760*100', 'sum([1,2,3.5])', '1,234.50*2', "__import__('os').system('x')", '9**99']})
res = [x.get('result', x.get('error')) for x in r['results']]
check('exact sums', res[0] == 4150 and abs(res[1] - 10.372340) < 1e-5 and res[2] == 6.5 and res[3] == 2469.0, res)
check('no code runs', 'only numbers' in str(res[4]) and 'too large' in str(res[5]), res)
r = run('classic_analysis', {'question': 'stage breakdown'})
check('built-in engine as a tool', r['answer'].startswith('local answer') and r['evidence'][0]['ref'] == 'fee:1', r)
check('unknown tool', 'error' in run('nope', {}))
big = ai_tools.run(type('C', (), {'can': lambda s, m: True, 'fee_records': lambda s: [dict(FEES[0], id=i, description='OCEAN FREIGHT ' + 'X' * 100) for i in range(500)]})(),
                   'search_fees', {'limit': 60})
check('big results are cut to a readable size', len(big) <= 24000 and json.loads(big)['count'] == 500, len(big))
check('every tool has a schema', all(t['input_schema']['type'] == 'object' for t in ai_tools.schemas()) and len(ai_tools.schemas()) == len(ai_tools.TOOLS))

# ── the question loop (scripted stand-in for the AI service)
os.environ['ANTHROPIC_API_KEY'] = 'test-key'
os.environ.pop('BM_AI_DISABLED', None)
calls = []


def scripted(*answers):
    seq = list(answers)

    def post(body, timeout):
        calls.append(json.loads(json.dumps(body)))   # as sent (the loop may change the dict afterwards)
        a = seq.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    return post


final = {'stop_reason': 'end_turn', 'usage': {'input_tokens': 10, 'output_tokens': 5},
         'content': [{'type': 'text', 'text': 'TP1001T cost **RM 4,150.00** [fee:1] [fee:999]\n\nFOLLOWUPS: Which invoice? | Compare to quote | Price history'}]}
tool_turn = {'stop_reason': 'tool_use', 'usage': {'input_tokens': 10, 'output_tokens': 5},
             'content': [{'type': 'tool_use', 'id': 't1', 'name': 'project_summary', 'input': {'project': 'TP1001T'}},
                         {'type': 'tool_use', 'id': 't2', 'name': 'calculate', 'input': {'expressions': ['4000+150']}}]}
ai_agent._post = scripted(tool_turn, final)
prog = []
out = ai_agent.ask(ctx, 'TP1001T 总共多少钱？', [{'question': 'earlier', 'answer': 'reply'}], 'NET only', {'displayName': 'Tester', 'role': 'user'}, progress=prog.append)
check('answer text without the follow-up line', out['answer'].startswith('TP1001T cost') and 'FOLLOWUPS' not in out['answer'], out)
check('follow-ups', out['followups'] == ['Which invoice?', 'Compare to quote', 'Price history'], out['followups'])
check('only references a tool gave are kept', list(out['refs']) == ['fee:1'] and 'OCEAN FREIGHT' in out['refs']['fee:1'], out['refs'])
check('steps recorded', [s['tool'] for s in out['steps']] == ['project_summary', 'calculate'], out['steps'])
check('progress told', 'Reading the project' in prog, prog)
first, second = calls[0], calls[1]
check('history, preferences and person in the request', first['messages'][0]['content'] == 'earlier' and 'NET only' in first['system'][0]['text'] and 'Tester' in first['system'][0]['text'])
check('tool results sent back with their ids', second['messages'][-1]['content'][0]['tool_use_id'] == 't1' and json.loads(second['messages'][-1]['content'][1]['content'])['results'][0]['result'] == 4150)
check('web search offered by default', any(t.get('name') == 'web_search' for t in first['tools']))
# current models (Claude Sonnet 5.5 and later) refuse sampling settings and forced tool use with a 400
check('no sampling settings sent', not any(k in c for c in calls for k in ('temperature', 'top_p', 'top_k')), [sorted(c) for c in calls])
check('no forced tool use', all((c.get('tool_choice') or {'type': 'auto'})['type'] in ('auto', 'none') for c in calls))
check('room for thinking and the answer; a lookup thinks briefly', first['max_tokens'] >= 8000 and first.get('output_config') == {'effort': 'low'}, (first['max_tokens'], first.get('output_config')))

# the model's thinking blocks go back unchanged in the tool loop
calls.clear()
think = {'type': 'thinking', 'thinking': '', 'signature': 'sig-abc'}
ai_agent._post = scripted({'stop_reason': 'tool_use', 'content': [think] + tool_turn['content']}, final)
out = ai_agent.ask(ctx, 'TP1001T?')
check('thinking blocks returned unchanged', calls[1]['messages'][-2]['role'] == 'assistant' and calls[1]['messages'][-2]['content'][0] == think and out['answer'].startswith('TP1001T'), calls[1]['messages'][-2]['content'][:1])

# a model or account that does not take a setting: sent again without it
calls.clear()
ai_agent._post = scripted(ai_agent.AIUnavailable('The AI service rejected the request: output_config.effort: Extra inputs are not permitted', 400), final)
out = ai_agent.ask(ctx, 'x')
check('a refused effort setting is dropped and the question answered', 'output_config' in calls[0] and 'output_config' not in calls[1] and out['answer'].startswith('TP1001T'), [sorted(c) for c in calls])
calls.clear()
ai_agent._post = scripted(ai_agent.AIUnavailable('The AI service rejected the request: messages: something else is wrong', 400))
try:
    ai_agent.ask(ctx, 'x')
    check('another 400 is reported, not retried forever', False)
except ai_agent.AIUnavailable:
    check('another 400 is reported, not retried forever', len(calls) == 1, len(calls))
ai_agent._post = scripted({'stop_reason': 'refusal', 'content': []})
try:
    ai_agent.ask(ctx, 'x')
    check('a refusal falls back to the local engine', False)
except ai_agent.AIUnavailable:
    check('a refusal falls back to the local engine', True)
os.environ['BM_AI_EFFORT'] = 'high'
check('effort can be changed', ai_agent.effort() == 'high')
os.environ['BM_AI_EFFORT'] = 'nonsense'
check('a wrong effort value falls back to medium', ai_agent.effort() == 'medium')
os.environ.pop('BM_AI_EFFORT', None)

calls.clear()
ai_agent._post = scripted({'stop_reason': 'pause_turn', 'content': [{'type': 'server_tool_use', 'id': 's1', 'name': 'web_search', 'input': {'query': 'LSS surcharge meaning'}}]},
                          {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': 'LSS is a low-sulphur surcharge.', 'citations': [{'url': 'https://example.org/lss', 'title': 'LSS'}]}]})
out = ai_agent.ask(ctx, 'What is LSS?')
check('a paused web search continues', out['answer'] == 'LSS is a low-sulphur surcharge.' and out['webSources'][0]['url'] == 'https://example.org/lss' and out['steps'][0]['tool'] == 'web_search', out)

calls.clear()
ai_agent._WEB_OFF['off'] = False
ai_agent._post = scripted(ai_agent.AIUnavailable('The AI service rejected the request: web_search is not enabled for this organization', 400),
                          {'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': 'ok'}]})
out = ai_agent.ask(ctx, 'hello')
check('an account without web search still answers', out['answer'] == 'ok' and not any(t.get('name') == 'web_search' for t in calls[-1]['tools']), calls[-1].get('tools', [])[-1:])
ai_agent._WEB_OFF['off'] = False

calls.clear()
ai_agent._post = scripted(*([tool_turn] * ai_agent.MAX_STEPS + [final]))
out = ai_agent.ask(ctx, 'loop')
check('after the last step the model must answer', calls[-1].get('tool_choice') == {'type': 'none'} and out['answer'].startswith('TP1001T'), [c.get('tool_choice') for c in calls][-2:])

ai_agent._post = scripted(ai_agent.AIUnavailable('The AI key was refused (401). Check ANTHROPIC_API_KEY.'))
try:
    ai_agent.ask(ctx, 'x')
    check('a refused key is reported', False)
except ai_agent.AIUnavailable as exc:
    check('a refused key is reported', '401' in str(exc))
ai_agent._post = scripted({'stop_reason': 'end_turn', 'content': []})
try:
    ai_agent.ask(ctx, 'x')
    check('an empty answer is reported', False)
except ai_agent.AIUnavailable:
    check('an empty answer is reported', True)

os.environ.pop('ANTHROPIC_API_KEY', None)
check('no key → not configured (local engine answers)', not ai_agent.configured() or bool(ai_agent._file_value('ANTHROPIC_API_KEY')))
st = ai_agent.status()
check('status never shows the key', 'test-key' not in json.dumps(st) and set(st) == {'claude', 'claudeModel', 'claudeFastModel', 'provider', 'aiProvider'}, st)
src = (ROOT / 'server.py').read_text(encoding='utf-8')
check('server: Claude first, local engine as the fallback', 'ai_agent.ask(ctx,question' in src and "ai_notice" in src and '_AIContext' in src)


# 1C29: the free option — Gemini's OpenAI-compatible endpoint, same tools
os.environ['GEMINI_API_KEY'] = 'g-test-key'
check('Gemini key alone → Gemini, free model', ai_agent.provider() == 'gemini' and ai_agent.model() == 'gemini-3.8-flash' and ai_agent.status()['aiProvider'] == 'gemini' and 'g-test-key' not in json.dumps(ai_agent.status()))
gcalls = []
def gscript(*answers):
    seq = list(answers)
    def post(body, timeout):
        gcalls.append(json.loads(json.dumps(body)))
        a = seq.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    return post
tc = {'choices': [{'message': {'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'c1', 'type': 'function', 'function': {'name': 'calculate', 'arguments': '{"expression": "100+200"}'}, 'extra_content': {'google': {'thought_signature': 'sig'}}}]}}]}
fin = {'choices': [{'message': {'role': 'assistant', 'content': 'Total RM 300.00.\nFOLLOWUPS: Which supplier? | Last year? | Per container?'}}], 'usage': {'prompt_tokens': 10, 'completion_tokens': 5}}
ai_agent._post_gemini = gscript(tc, fin)
out = ai_agent.ask(ctx, 'sum?')
check('Gemini: tool loop, answer, follow-ups', out['answer'] == 'Total RM 300.00.' and len(out['followups']) == 3 and out['steps'][0]['tool'] == 'calculate' and 'Gemini' in out['engine'], out)
check('Gemini: thinks briefly (fast) and answers in English', gcalls[0].get('reasoning_effort') == 'low' and 'Always reply in English' in gcalls[0]['messages'][0]['content'])
check('Gemini: tools in function format, signature returned unchanged', gcalls[0]['tools'][0]['type'] == 'function' and gcalls[1]['messages'][-2]['tool_calls'][0]['extra_content'] == {'google': {'thought_signature': 'sig'}} and gcalls[1]['messages'][-1]['role'] == 'tool')
gcalls.clear()
ai_agent._post_gemini = gscript(ai_agent.AIUnavailable('quota', 429), fin)
out = ai_agent.ask(ctx, 'sum?')
check('Gemini: quota used up on one model → the next free model', gcalls[0]['model'] == 'gemini-3.8-flash' and gcalls[1]['model'] == 'gemini-3.6-flash' and out['model'] == 'gemini-3.6-flash')
check('routing: lookups are quick', all(ai_agent.depth(q) == 'quick' for q in ('MP0776T how many cost', 'THC 40HC Port Klang price last year', 'list projects in October')))
check('routing: packing / how-to / compare think it through', all(ai_agent.depth(q) == 'deep' for q in ('How should we pack a 12 m boiler drum?', 'Will 3 crates of 2.4 x 2.2 x 2.5 m fit in a 40HC?', 'Compare the two quotations', 'Explain LSS', 'Draft an e-mail to the haulier')))
gcalls.clear()
ai_agent._post_gemini = gscript(ai_agent.AIUnavailable('busy', 503), fin)
out = ai_agent.ask(ctx, 'How should we pack the spare parts?')
check('Gemini: a busy model → the next free model at once; packing question thinks more', gcalls[1]['model'] == 'gemini-3.6-flash' and gcalls[0]['reasoning_effort'] == 'medium' and out['answer'].startswith('Total'), [c['model'] for c in gcalls])
os.environ['ANTHROPIC_API_KEY'] = 'test-key'
check('both keys → Claude unless BM_AI_PROVIDER=gemini', ai_agent.provider() == 'claude')
ai_agent._post = scripted(ai_agent.AIUnavailable('The AI service rejected the request: Your credit balance is too low', 400))
ai_agent._post_gemini = gscript(fin)
out = ai_agent.ask(ctx, 'sum?')
check('Claude out of credit + Gemini key → Gemini answers, with a note', 'Gemini' in out['engine'] and 'credit balance' in out.get('aiNotice', ''), out.get('aiNotice'))
os.environ['BM_AI_PROVIDER'] = 'gemini'
check('BM_AI_PROVIDER=gemini', ai_agent.provider() == 'gemini')
for k in ('BM_AI_PROVIDER', 'GEMINI_API_KEY', 'ANTHROPIC_API_KEY'):
    os.environ.pop(k, None)
print(f'V1C27 ASK AI TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
