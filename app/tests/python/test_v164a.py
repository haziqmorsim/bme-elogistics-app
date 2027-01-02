"""V164A tests: Journey stage guide API, quotation fee-wording memory, supplier-quote preview,
design / 3D asset wiring.

Offline part always runs. The database part writes and deletes test rows, so it only runs
against a TEST database:  set BM_V157A_DB_TESTS=1  (never on the live Supabase).
"""
import json, os, re, shutil, subprocess, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


def read(f):
    return open(f, encoding='utf-8').read()


import journey_guide as jg
import quotation_fee_alias as fa
import supplier_document_import as sdi

# ── journey guide validation
ok = jg.clean({'scene': 'train', 'tagline': ' Rail  leg ', 'activities': ['Book wagons', '', 'Load'], 'sources': [{'t': 'KTMB', 'u': 'https://www.ktmb.com.my'}], 'junk': 1})
check('guide clean keeps known keys only', set(ok) == {'scene', 'tagline', 'activities', 'sources'}, ok)
check('guide clean trims text and drops empty list items', ok['tagline'] == 'Rail leg' and ok['activities'] == ['Book wagons', 'Load'], ok)
for bad, why in [({'scene': 'rocket'}, 'unknown scene'), ({'sources': [{'t': 'x', 'u': 'javascript:alert(1)'}]}, 'script link'),
                 ({'activities': 'not a list'}, 'list type'), ({}, 'empty'), ('text', 'not an object')]:
    try:
        jg.clean(bad)
        check('guide rejects ' + why, False)
    except jg.GuideError:
        check('guide rejects ' + why, True)
long = jg.clean({'summary': 'x' * 5000, 'activities': ['y' * 900] * 40})
check('guide caps lengths', len(long['summary']) == 1200 and len(long['activities']) == jg.MAX_ITEMS and len(long['activities'][0]) == jg.MAX_ITEM)
for code in ('1', '123', 'ab', '../01'):
    try:
        jg.save(code, {'tagline': 'x'})
        check('guide save rejects code ' + code, False)
    except jg.GuideError:
        check('guide save rejects code ' + code, True)

# ── fee wording memory: normalisation (must equal BMQuoteAligner.norm in quote_aligner.js)
samples = ["B/L Fee", "THC 40'HC", "  Ocean   Freight (O/F) ", "Doc. fee – RM", "LSS/LSF surcharge", "Bill_of_Lading", "Telex release 电放"]
check('norm basics', fa.norm("B/L Fee") == 'b/l fee' and fa.norm("THC 40'HC") == 'thc 40hc' and fa.norm('Bill_of_Lading') == 'bill of lading')
node = shutil.which('node')
if node:
    js = "const vm=require('vm'),fs=require('fs');const w={},ctx={window:w};vm.createContext(ctx);vm.runInContext(fs.readFileSync('web/quote_aligner.js','utf8'),ctx);" \
         "process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map(w.BMQuoteAligner.norm)))"
    out = subprocess.run([node, '-e', js, json.dumps(samples)], capture_output=True, text=True, encoding='utf-8')
    try:
        js_norm = json.loads(out.stdout)
    except ValueError:
        js_norm = out.stderr
    check('Python and JavaScript normalise wording the same way', js_norm == [fa.norm(s) for s in samples], (js_norm, [fa.norm(s) for s in samples]))
pairs = fa._clean_pairs([{'phrase': 'Doc fee', 'target': 'Bill of Lading/SMK/Telex', 'supplier': 'CNC'},
                         {'phrase': 'doc  FEE', 'target': 'bill of lading/smk/telex'},   # duplicate after normalising
                         {'phrase': 'THC', 'target': 'thc'},                             # same wording: nothing to learn
                         {'phrase': 'x', 'target': 'Seal'}, 'junk'])
check('alias pairs cleaned and de-duplicated', [p[:2] for p in pairs] == [('doc fee', 'bill of lading/smk/telex')], pairs)
try:
    fa._clean_pairs([{'phrase': 'a%d' % i, 'target': 'b'} for i in range(fa.MAX_PAIRS + 1)])
    check('alias pair limit', False)
except fa.AliasError:
    check('alias pair limit', True)
check('alias learn with nothing valid saves nothing', fa.learn([{'phrase': 'THC', 'target': 'THC'}]) == {'learned': 0})

# ── supplier quote preview does not keep the file
before = set(os.listdir(sdi.SOURCE_DIR)) if sdi.SOURCE_DIR.exists() else set()
csv = 'Description,Qty,UOM,Rate,Amount\nOcean freight,2,20GP,350,700\nTHC,2,20GP,450,900\nTotal,,,,1600\n'.encode()
res = sdi.extract(csv, 'quote.csv', store=False)
after = set(os.listdir(sdi.SOURCE_DIR)) if sdi.SOURCE_DIR.exists() else set()
check('preview reads the lines', res['drafts'] and [l['description'] for l in res['drafts'][0]['lines']] == ['Ocean freight', 'THC'], res)
check('preview keeps no copy of the file', before == after and 'sha256' not in res['source'], res['source'])
check('supplier submission path still stores evidence', 'store=True' in read('backend/supplier_document_import.py') and "sdi.extract(self.rfile.read(length),name))" in read('server.py'))

# ── server wiring
server = read('server.py')
check('stage guide writes limited to manager / COO / admin', jg.EDIT_ROLES == ('admin', 'manager', 'coo') and server.count('journey_guide.EDIT_ROLES') == 2)
check('journey guide routes', "url=='/api/journey-guide'" in server and r"/api/journey-guide/(\d{2})" in server and 'journey_guide.reset(' in server)
check('fee alias routes', "'/api/quotation-board/fee-aliases'" in server and "'/api/quotation-board/fee-aliases/forget'" in server and 'quotation_fee_alias.list_aliases()' in server)
check('supplier quote preview route', "/api/quotation-board/supplier-quote/extract" in server and 'store=False' in server)
check('new routes fall under the quotation permission', "url.startswith('/api/quotation-')" in server and "module='quotation'" in server)
allow = re.search(r"if url in \('/login\.html'.*?\):", server).group(0)
check('sign-in page assets are public (static only)', all(x in allow for x in ("'/bm3d.js'", "'/bm3d_world.js'", "'/bm_login3d.js'", "'/bm_auth_v164.css'")) and '.json' not in allow)

# ── page wiring and cache versions
index = read('web/index.html')
check('hub uses the Atlas design layer', 'data-bm-skin="atlas"' in index and re.search(r'bm_v164_design\.css\?v=(164A|[1-9][A-Z])', index) and re.search(r'bm_v164_design\.js\?v=(164A|[1-9][A-Z])', index))
check('hub loads the 3D modules', all(re.search(re.escape(f) + r'\?v=(164[A-Z]|[1-9][A-Z]\w*)\b', index) for f in ('bm3d.js', 'bm3d_world.js', 'journey_flow3d.js', 'journey_guide_data.js', 'bm_geo.js', 'insights_map3d.js', 'bm_intro.js')))
check('design layer is loaded after the older layers', index.index('bm_v164_design.css') > index.index('bm_v139_future.css'))
for page in ('web/quotation_workbench.html', 'web/invoice_verification.html', 'web/profile.html', 'web/admin.html'):
    src = read(page)
    links = re.findall(r'<link rel="stylesheet" href="([^"]+)"', src)
    mine = [i for i, h in enumerate(links) if re.search(r'bm_v164_pages\.css\?v=(164[A-Z]|[1-9][A-Z]\w*)', h)]
    later = [h for h in links[mine[0] + 1:] if 'quote_aligner.css' not in h and 'bm_v164c_verify.css' not in h and 'quote_inclusions.css' not in h and 'packing_list.css' not in h and 'bm_v1c_pages.css' not in h and 'bm_mobile_frame.css' not in h and 'bm_places.css' not in h and 'bm_jobs.css' not in h
             and 'job_analysis.css' not in h and 'jobs_1c69.css' not in h and 'jobs_1c80.css' not in h and 'bm_phone_fit.css' not in h and 'bm_cobalt' not in h and 'bm_sendback' not in h and 'invoice_pick.css' not in h and 'fee_match_board.css' not in h and 'invoice_review.css' not in h]   # 1D72: a box of its own, its colours from bm_cobalt.css     # 1C88: the Cobalt design layer comes last   # 1C87: the phone layer (stronger rules, any order) if mine else ['missing']   # 1C69: the Jobs layer comes last on purpose
    check(page + ' loads the pages layer after its own styles', mine and not later, links)
check('quotation page uses the new workbench version', re.search(r'quotation_workbench\.js\?v=(16[4-9][A-Z]|[1-9][A-Z])', read('web/quotation_workbench.html')))
check('Journey lanes, data table and filters still in the hub', all(x in index for x in ('id="timelineShell"', 'id="tableResults"', 'id="filterPanel"', 'const validMoney=')))

# ── database part (TEST database only)
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    import db_backend as db
    with db.connect(jg.DB, timeout=15) as c:
        row = c.execute("SELECT id, username, display_name, role FROM bm_users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()
    admin = {'id': row[0], 'username': row[1], 'displayName': row[2], 'role': row[3]}
    saved = jg.save('07', {'tagline': 'V164A test tagline', 'activities': ['One', 'Two']}, actor=admin)
    check('guide saved with author', saved['tagline'] == 'V164A test tagline' and saved['updatedBy'])
    check('guide listed', jg.list_overrides().get('07', {}).get('tagline') == 'V164A test tagline')
    jg.save('07', {'tagline': 'V164A second'}, actor=admin)
    check('guide save replaces the override', jg.list_overrides()['07'].get('tagline') == 'V164A second' and 'activities' not in jg.list_overrides()['07'])
    jg.reset('07', actor=admin)
    check('guide reset removes the override', '07' not in jg.list_overrides())
    with db.connect(jg.DB, timeout=15) as c:
        n = c.execute("SELECT count(*) FROM bm_change_audit WHERE entity_type='journey-guide' AND entity_id='07'").fetchone()[0]
    check('guide changes are audited', n >= 3, n)
    p = [{'phrase': 'V164A test doc fee', 'target': 'V164A Bill of Lading', 'supplier': 'TEST'}]
    check('alias learned', fa.learn(p, actor=admin) == {'learned': 1})
    fa.learn(p, actor=admin)
    got = [a for a in fa.list_aliases() if a['phrase'] == 'v164a test doc fee']
    check('alias listed once with a use count', len(got) == 1 and got[0]['uses'] == 2 and got[0]['target'] == 'v164a bill of lading', got)
    fa.forget('V164A test doc fee', 'V164A Bill of Lading', actor=admin)
    check('alias forgotten', not [a for a in fa.list_aliases() if a['phrase'] == 'v164a test doc fee'])

print(f'\nV164A PYTHON TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
