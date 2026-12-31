"""1C95: module permissions follow the menu (Quote Data, Work Orders, Packing List, Deliveries on their own); Search finds quote
records, invoice reviews and packing lists; the packing AI asks smarter and looks a second time; the film goes on to the site;
the Journey stage keeps its names clear. Synthetic data only."""
import json, os, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend')]
read = lambda p: (ROOT / p).read_text(encoding='utf-8')
passed = failed = 0
def check(name, ok, info=''):
    global passed, failed
    if ok: passed += 1
    else: failed += 1; print('FAIL', name, '<-', str(info)[:400])

# ---- rights
import access_control as A
def user(perms, role='user'):
    return A.safe_user({'id': 1, 'username': 'a@example.test', 'email': '', 'display_name': 'A', 'role': role, 'permissions': json.dumps(perms), 'active': 1})
def may(u, method, url, level=None):
    return A.allowed_any(u, A.modules_for(url, method), level or ('view' if method == 'GET' else 'edit'))
WO, QR, LQ, PK, DL, TR = '/api/quotation-workorders', '/api/quote-records', '/api/quotation-lorry-quotes', '/api/quotation-board/packing-list/history', '/api/deliveries', '/api/quotation-trips'
for lv in ('none', 'view', 'edit'):
    old = user({'quotation': lv})
    check('an account saved before keeps the level of Jobs (%s)' % lv, all(old['permissions'][k] == lv for k in A.FROM_JOBS), old['permissions'])
    for url in (WO, QR, LQ, PK, DL, TR):
        check('… and opens exactly what it did (%s %s)' % (lv, url), may(old, 'GET', url) == (lv != 'none') and may(old, 'POST', url) == (lv == 'edit'))
d = user({'quotation': 'none', 'delivery': 'edit'})
check('only Deliveries: saves deliveries, reads the work order to pick, changes nothing else', may(d, 'POST', DL) and may(d, 'GET', WO) and not may(d, 'POST', WO) and not may(d, 'GET', QR) and not may(d, 'GET', PK))
j = user({'quotation': 'edit', 'quotedata': 'none', 'workorder': 'view', 'packing': 'none', 'delivery': 'none'})
check('Jobs without the others: reads the rates it compares and its work orders, cannot change them', may(j, 'GET', QR) and may(j, 'GET', LQ) and may(j, 'GET', WO) and not may(j, 'POST', QR) and not may(j, 'POST', WO) and not may(j, 'POST', LQ))
check('… and no packing lists or deliveries', not may(j, 'GET', PK) and not may(j, 'GET', DL) and not may(j, 'POST', PK))
check('AI Verification still finds the proof of delivery', may(user({'quotation': 'none', 'verification': 'view'}), 'GET', '/api/deliveries/find') and not may(user({'quotation': 'none', 'verification': 'view'}), 'GET', DL))
check('administrators open everything', all(may(user({}, 'admin'), m, u) for m in ('GET', 'POST') for u in (WO, QR, LQ, PK, DL, TR)))
check('every role has a level for every page by default', all(set(A.MODULES) <= set(v) for v in A.ROLE_DEFAULTS.values()))
check('levels not given for the four pages stay open to follow Jobs', not set(A.FROM_JOBS) & set(A.check_permissions({'quotation': 'view'})) and A.check_permissions({'quotation': 'view', 'packing': 'edit'})['packing'] == 'edit')
try:
    A.check_permissions({'nothing': 'edit'}); check('an unknown page is refused', False)
except A.AccessError:
    check('an unknown page is refused', True)
adm, nav = read('web/admin_accounts.js'), read('web/left_nav.js')
keys = re.findall(r"^    (\w+): \['", adm, re.M)
check('the permissions screen lists every right of the server, once', sorted(keys) == sorted(A.MODULES), set(keys) ^ set(A.MODULES))
labels = dict(re.findall(r"(\w+):'([^']+)'", re.search(r"const labels=\{([^}]*)\}", nav).group(1)))
names = dict(re.findall(r"^    (\w+): \['([^']+)'", adm, re.M))
tabs = dict(re.findall(r"(\w+):'(\w+)'", re.search(r'const permissionModules=\{([^}]*)\}', nav).group(1)))
check('with the names of the menu', all(names[m] == labels[v] for v, m in tabs.items() if v not in ('request', 'assistant')), [(labels[v], names[m]) for v, m in tabs.items() if names[m] != labels[v]])
check('every menu page has a right that exists', set(tabs.values()) <= set(A.MODULES))
for f, k in (('web/workorders.js', 'workorder'), ('web/quote_records.js', 'quotedata'), ('web/lorry_quotes.js', 'quotedata'), ('web/packing_draft.js', 'packing'), ('web/packing_photos.js', 'packing')):
    check(f + ' shows its edit buttons by its own right', re.search(r'const canEdit ?=.*' + k, read(f)))

# ---- the packing AI
import tempfile
os.environ['BM_AI_ANSWER_CACHE'] = tempfile.mkdtemp(prefix='bm95_')
os.environ['ANTHROPIC_API_KEY'] = 'test-not-a-key'; os.environ['BM_AI_MODEL'] = 'claude-sonnet-5-6'; os.environ.pop('BM_AI_PACK_EFFORT', None)
import ai_agent, packing_ai, packing_combine_ai as C, packing_load_ai as L
sent, script = [], []
def fake(body, deadline, quick=False):
    sent.append(dict(body, quick=quick)); a = script.pop(0)
    if isinstance(a, Exception): raise a
    return {'content': [{'type': 'thinking', 'thinking': 'x'}, {'type': 'text', 'text': a if isinstance(a, str) else json.dumps(a)}]}
ai_agent._send = fake
eff = lambda: [b['output_config']['effort'] for b in sent]
def run(fn, body, *answers):
    del sent[:]; script[:] = answers
    return fn(body)
n = [0]
def pack(steps=2):
    n[0] += 1
    return {'label': 'EXAMPLE LIST %d' % n[0], 'packages': [{'id': 'G-%d' % i, 'type': 'CRATE', 'dims': [2, 1, 1], 'kg': 100} for i in range(1, 5)], 'steps': [{'guest': 'G-2', 'host': 'G-1'}, {'guest': 'G-4', 'host': 'G-3'}][:steps]}
R = lambda *s: [{'step': x, 'verdict': 'do', 'why': 'fits'} for x in s]
r = run(C.review, pack(), {'summary': 'ok', 'review': R('G-2>G-1', 'G-4>G-3'), 'ideas': []})
check('packing check: Sonnet 5.6, thought through, room for its thinking', sent[0]['model'] == 'claude-sonnet-5-6' and eff() == ['medium'] and sent[0]['max_tokens'] == 16000 and r['model'] == 'claude-sonnet-5-6', eff())
r = run(C.review, pack(), {'summary': 'ok', 'review': R('G-2>G-1'), 'ideas': []}, {'summary': '', 'review': R('G-4>G-3'), 'ideas': [{'guests': ['G-1'], 'host': 'G-3'}]})
check('a step left out is asked for on its own — every step has an answer, no idea sneaks in', len(r['review']) == 2 and len(sent) == 2 and 'G-2>G-1 |' not in sent[1]['messages'][0]['content'][0]['text'] and not r['ideas'], r)
r = run(C.review, pack(), ai_agent.AIUnavailable('Could not reach (ReadTimeout).'), {'summary': 'ok', 'review': R('G-2>G-1', 'G-4>G-3')})
check('too slow: asked once more with less thinking (not the same way three times)', eff() == ['medium', 'low'] and all(b['quick'] for b in sent) and len(r['review']) == 2, eff())
r = run(C.review, pack(), '{"summary": "cut o', {'summary': 'ok', 'review': R('G-2>G-1', 'G-4>G-3')})
check('an answer cut off is asked for again, shorter', eff() == ['medium', 'low'] and r['summary'] == 'ok')
r = run(C.review, pack(), 'Here {is} it: {"summary":"ok","review":[{"step":"G-2>G-1","verdict":"do","why":"a"},{"step":"G-4>G-3","verdict":"skip","why":"b"}]} — as {asked}.')
check('words and braces round the answer do no harm', len(r['review']) == 2 and len(sent) == 1)
try:
    run(C.review, pack(), ai_agent.AIUnavailable('key refused', 401)); check('a refused key is not tried twice', False)
except ai_agent.AIUnavailable:
    check('a refused key is not tried twice', len(sent) == 1)
os.environ['BM_AI_PACK_EFFORT'] = 'low'; check('BM_AI_PACK_EFFORT fixes the effort', packing_ai.effort(5) == 'low'); os.environ.pop('BM_AI_PACK_EFFORT')
check('a very long list is answered fast', packing_ai.effort(200) == 'low' and packing_ai.effort(40) == 'medium')
def load(**k):
    n[0] += 1
    return dict({'label': 'EXAMPLE LOAD %d' % n[0], 'packages': [{'id': 'R-1', 'dims': [5, 2, 1], 'kg': 900}, {'id': 'R-2', 'dims': [4, 2, 1], 'kg': 800}],
                 'lorries': [{'no': 1, 'type': '20T 40ft', 'packages': ['R-1']}, {'no': 2, 'type': '10T 24ft', 'packages': ['R-2']}], 'types': [{'id': 'a', 'name': '20T 40ft'}, {'id': 'b', 'name': '10T 24ft'}]}, **k)
r = run(L.review, load(), {'summary': 'ok', 'moves': [{'package': 'R-2', 'to': 1}], 'retype': []})
check('load check: first look', r['moves'] == [{'package': 'R-2', 'to': 1}] and eff() == ['medium'] and 'SECOND LOOK' not in sent[0]['messages'][0]['content'][0]['text'])
r = run(L.review, load(tried=['proposed: R-2 -> lorry 1', 'result: does not hold — drive axle over', 7]), {'summary': 'ok', 'moves': [], 'retype': [{'lorry': 2, 'type': '20T 40ft'}]})
t = sent[0]['messages'][0]['content'][0]['text']
check('second look: told what the planner found', 'drive axle over' in t and 'SECOND LOOK' in t and eff() == ['low'] and r['retype'] == [{'lorry': 2, 'type': 'a'}], r)
lp = read('web/packing_loadplan.js')
check('the page sends what did not hold, and keeps the new changes only when the planner proves them better', 'const again=async S=>' in lp and 'tried}' in lp and 't2.ok&&t2.better&&' in lp and 'await again(S);' in lp and 'await deeper()' in lp)

# ---- search, routes, Journey
fj = read('web/bm_find.js')
check('Search finds quote records, invoice reviews and packing lists', all(x in fj for x in ("{k:'quote',tab:'lorry'", "{k:'verification',label:'Invoice reviews'", "{k:'packing',label:'Packing lists'")))
check('… and does not offer pages that left the menu', "t.dataset.view!=='request'" in fj and "id:'new-trip'" not in fj and "id:'new-record'" in fj)
qr = read('web/quote_records.js')
check('the list by route counts its suppliers and its routes everywhere', "UI.count(f.sups, 'supplier')" in qr and "UI.count(G.many(h), 'route')" in qr and 'All routes (' not in qr)
jf, cb = read('web/journey_flow3d.js'), read('web/bm_cobalt.css')
check('Journey: the view is chosen so that the names are clear of the headline, the controls and the strip', 'function clearView(H)' in jf and 'function railRows()' in jf and 'overflow-x:auto' not in cb.split('1C95')[-1])
check('the export button keeps only its arrow when the room is short', '#exportBtn{font-size:0!important' in cb.split('1C95')[-1])
for f in ('web/bm3d_opening.js', 'web/bm_intro.js', 'web/journey_flow3d.js', 'web/bm_find.js', 'web/admin_accounts.js', 'web/packing_loadplan.js', 'backend/packing_ai.py', 'backend/access_control.py'):
    check(f + ': English only', not re.search('[\u3000-\u9fff]', read(f)))
print('test_v1c95: %d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
