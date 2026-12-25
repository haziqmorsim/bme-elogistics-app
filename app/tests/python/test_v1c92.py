"""1C92 — the system checked for what goes wrong, not only for what goes right: broken requests get a plain answer (400)
instead of an unexpected error, error texts never show the server's folders, a dropped database connection is said as
such (503), two people saving at the same moment never get the same number or overwrite each other (work orders, trips,
lorry quotes), PostgreSQL's own words in the queries (the land summary), a supplier's "=…" text never becomes an Excel
formula, and a job fee line without prices yet. Synthetic data only; the database part runs only on the test database."""
import inspect
import io
import json
import os
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0
CJK = re.compile('[\u3000-\u9fff\uac00-\ud7af]')


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


for f in ('backend/quotation_board.py', 'backend/trip_requests.py', 'backend/workorders.py', 'backend/lorry_quotes.py',
          'backend/quotation_portal.py', 'backend/db_backend.py', 'backend/land_analysis.py', 'web/lorry_quotes.js', 'web/packing_page.js',
          'tests/javascript/test_v1c92_exports.js'):
    check('English only: ' + f, not CJK.search(read(f)))

srv = read('server.py')

# ── a request that is not one JSON object gets a plain 400 (it was an unexpected-error 500 deep inside many routes) ──
m = re.search(r'\n(_JSON_OBJECT_MAX=.*?\n)(def _bm_json_object_first\(self\):.*?)\ndef _bm_run\(', srv, re.S)
check('the server checks the request body before any route', m and re.search(r'def _bm_run\(self,fn,a,k\):\s*try:\s*if _bm_json_object_first\(self\):return None\s*return fn\(self', srv), m and m.group(0)[:200])
ns = {'json': json, 'io': io}
exec(m.group(1) + m.group(2), ns)


class Headers(dict):
    def get(self, k, d=None):
        return dict.get(self, k, d)


class FakeRequest:
    def __init__(self, body, ctype='application/json', command='POST', extra=None):
        raw = body if isinstance(body, bytes) else body.encode('utf-8')
        self.command = command
        self.headers = Headers({'Content-Type': ctype, 'Content-Length': str(len(raw))}, **(extra or {}))
        self.rfile = io.BytesIO(raw)
        self.sent = None

    def respond(self, status, payload):
        self.sent = (status, payload)


def first(body, **kw):
    r = FakeRequest(body, **kw)
    stopped = ns['_bm_json_object_first'](r)
    return r, stopped


r, stopped = first('[1,2,3]')
check('a list instead of the details: 400, "send the details as one JSON object", nothing changed',
      stopped and r.sent and r.sent[0] == 400 and 'one JSON object' in r.sent[1]['error'] and 'nothing was changed' in r.sent[1]['error'], r.sent)
for bad in ('{"a":', 'null', '"text"', '12', 'NaN-ish', '\xff\xfe'.encode('latin-1').decode('latin-1')):
    r, stopped = first(bad)
    check('broken or bare body %r: a plain 400' % bad[:10], stopped and r.sent and r.sent[0] == 400, r.sent)
r, stopped = first(b'\xff\xfe\x00')
check('bytes that are not text: a plain 400', stopped and r.sent[0] == 400 and 'not valid JSON' in r.sent[1]['error'], r.sent)
r, stopped = first('{"name":"Example Co","n":3}')
check('one JSON object goes on to the route, which still reads the whole body', not stopped and r.sent is None and json.loads(r.rfile.read()) == {'name': 'Example Co', 'n': 3})
r, stopped = first('[1,2]', ctype='application/octet-stream')
check('a file upload (not JSON) is never read here', not stopped and r.rfile.read() == b'[1,2]')
r, stopped = first('[1,2]', extra={'X-Original-Filename': 'list.json'})
check('… nor a .json file being uploaded', not stopped and r.rfile.read() == b'[1,2]')
r, stopped = first('[1,2]', command='GET')
check('… nor a GET', not stopped and r.sent is None)
r = FakeRequest('{}')
r.headers['Content-Length'] = '0'
check('an empty body is left to the route (most say what is missing)', not ns['_bm_json_object_first'](r) and r.sent is None)
check('no route takes a list as its whole body (every reader asks for an object)',
      not re.search(r"isinstance\((?:req|data|body|doc|values|change)\s*,\s*list\)", srv))

# ── error texts never show the server's folders or an OS error number; the details stay in the server log ─────────
m = re.search(r'\n_SERVER_DETAIL=(re\.compile\(.*?\))\n', srv)
check('the server knows what a server detail looks like', m, '')
detail = eval(m.group(1), {'re': re})
for t in ("[Errno 2] No such file or directory: '/var/task/app/.land_import_staging/pending.json'",
          'cannot open /home/example/app/data/x.json', "C:\\Users\\Example\\BoilerMech\\app\\data", '/tmp/abc/pending.xlsx',
          'File "/usr/lib/python3.12/json/decoder.py"', 'site-packages/openpyxl/reader'):
    check('server detail hidden: ' + t[:40], detail.search(t))
for t in ('Work order not found', 'Dates must be YYYY-MM-DD', 'Someone else saved this work order a moment ago — open it again',
          'Upload the signed copy as a PDF, JPG or PNG', 'Number of trips must be between 1 and 999', 'Route EXAMPLE SITE / EXAMPLE PORT',
          'Use 1/2 or 3/4 for part loads', 'The file is not a valid Excel workbook'):
    check('an ordinary message is kept as it is: ' + t[:40], not detail.search(t))
check('respond() swaps such a text (status 400 and up) for plain words and logs the original',
      re.search(r"if status>=400 and isinstance\(payload,dict\) and isinstance\(payload\.get\('error'\),str\) and _SERVER_DETAIL\.search\(payload\['error'\]\):", srv)
      and "print('[error text replaced]'" in srv and 'The server could not open a file it needs for this step.' in srv)
check('a dropped database connection or a time-out is a 503 "did not answer" (not "nothing was saved": it may have been)',
      re.search(r"busy=isinstance\(exc,\(db\.OperationalError,ConnectionError,TimeoutError\)\)", srv)
      and "503 if busy else 500" in srv and 'The database did not answer, so this was not confirmed' in srv)
check('the land import says in plain words when its uploaded file is gone (preview, column change, import)',
      srv.count("'No land file is waiting to be imported any more — upload it again to see the preview.'") == 3)

# ── PostgreSQL: a column label that is one of its own words needs AS (the land summary failed on the server) ─────
PG_NO_BARE = set('array as char character create day except fetch filter for from grant group having hour intersect into isnull '
                 'limit minute month notnull offset on order over overlaps precision returning second to union varying where '
                 'window with within without year'.split())
bare = []
for f in sorted((APP / 'backend').glob('*.py')) + [APP / 'server.py']:
    s = f.read_text(encoding='utf-8')
    for q in re.finditer(r'(?is)select\s.+?\sfrom\s', s):
        for lm in re.finditer(r'(\)|\b[a-z_][a-z0-9_.]*)\s+([a-z_]+)\s*(?=,|\s+from\b)', q.group(0), re.I):
            if lm.group(2).lower() in PG_NO_BARE and lm.group(1).lower() not in ('as', 'select', 'distinct'):
                bare.append('%s:%d %s' % (f.name, s[:q.start() + lm.start()].count('\n') + 1, lm.group(0)))
check('no query labels a column with a word PostgreSQL keeps for itself (month, year, day, order, …) without AS', not bare, bare)
la = read('backend/land_analysis.py')
check('the land summary labels its month column with AS', 'SUBSTR(delivery_date,1,7) AS month' in la and ') month,' not in la)

# ── two people at the same moment: one writer at a time for numbers and the someone-saved-first checks ───────────
import workorders as wos   # noqa: E402
import trip_requests as trq   # noqa: E402
import lorry_quotes as lqm   # noqa: E402
import quotation_board as qbm   # noqa: E402


def locked_first(fn):
    src = inspect.getsource(fn)
    i = src.find("c.execute('BEGIN IMMEDIATE')")
    w = src.find('with _conn() as c:')
    return i > 0 and w > 0 and i > w and not re.search(r'c\.execute\((?!.BEGIN)', src[w:i])


for name, fn in (('a work order saved', wos.save), ('Issue / Revise / Cancel / signed copy', wos._transition), ('a work order deleted', wos.delete),
                 ('the work order made at an approval', wos._ensure_one), ('a trip saved', trq.save), ('a lorry quote added', lqm.create),
                 ('a lorry quote changed', lqm.update), ('a lorry quote replaced', lqm.replace)):
    check(name + ': the write lock is taken before anything is read', locked_first(fn))
db_src = read('backend/db_backend.py')
check('PostgreSQL: two servers making the same new table at once — the second simply finds it (no unexpected error)',
      re.search(r'_DDL_RACE=\(psycopg\.errors\.UniqueViolation,psycopg\.errors\.DuplicateTable,psycopg\.errors\.DuplicateObject\)', db_src)
      and "SAVEPOINT bm_ddl" in db_src and "ROLLBACK TO SAVEPOINT bm_ddl" in db_src and "RELEASE SAVEPOINT bm_ddl" in db_src)

# ── numbers that are not numbers: 'Infinity' is refused or kept in range, never an unexpected error ───────────────
try:
    trq._trips('Infinity')
    tr = 'accepted'
except ValueError as e:
    tr = str(e)
check('trips: "Infinity" is "a whole number" message, not an unexpected error', 'whole number' in tr, tr)
lor = trq._lorries([{'type': '3T lorry', 'qty': 'Infinity'}, {'type': '10T lorry', 'qty': '1e999'}, {'type': '5T lorry', 'qty': '-4'}])
check('lorries: a count that is not a number is 1, and every count stays 1–99', [x['qty'] for x in lor] == [1, 1, 1], lor)
check('a work order\u2019s printed revision: "Infinity" counts as 0', "except (TypeError, ValueError, OverflowError):   # 1C92: also 'Infinity'" in inspect.getsource(wos.save))

# ── a work order's amounts: the server works them out exactly as the page does (they differed by a cent in ~2 %) ────
import random   # noqa: E402
import shutil   # noqa: E402
import subprocess   # noqa: E402
check('the server rounds a work order to the cent as the page does (Math.round), not Python\u2019s round()',
      wos._cents(6.5 * 33.33) == 216.65 and wos._cents(4.5 * 0.25) == 1.13 and wos._cents(1.5 * 6.75) == 10.13 and wos._cents(-1.125) == -1.12
      and wos._cents(float('nan')) == 0.0 and wos._cents(None) == 0.0)
node = shutil.which('node')
if node:
    wjs = read('web/workorders.js')
    funcs = [re.search(r'^const num=v=>.*$', wjs, re.M).group(0), re.search(r'^function lineAmount\(l\)\{.*$', wjs, re.M).group(0),
             re.search(r'^function totals\(wo\)\{[\s\S]*?total:Math\.round\(\(sub\+sst\)\*100\)/100\}\}', wjs, re.M).group(0)]
    rnd = random.Random(92)
    wo_cases = []
    for _ in range(1500):
        lines = []
        for _ in range(rnd.randint(1, 8)):
            q = round(rnd.choice([rnd.uniform(0, 60), rnd.randint(1, 40) / 2, rnd.randint(1, 999) / 10]), rnd.choice([0, 1, 2, 3]))
            pr = round(rnd.uniform(-50, 4000), rnd.choice([2, 3, 4]))
            lines.append({'description': 'Line', 'qty': q, 'unitPrice': pr})
        mode = rnd.choice(['percent', 'amount', 'none'])
        wo_cases.append({'lines': lines, 'sstMode': mode, 'sstPercent': rnd.choice([6, 8, 10]), 'sstAmount': round(rnd.uniform(0, 500), rnd.choice([2, 3]))})
    tmp = Path(os.environ.get('TMPDIR', '/tmp')) / ('bm_wo_cases_%d.json' % os.getpid())
    tmp.write_text(json.dumps(wo_cases), encoding='utf-8')
    js = '\n'.join(funcs) + "\nconst C=JSON.parse(require('fs').readFileSync(process.argv[1],'utf8'));console.log(JSON.stringify(C.map(w=>totals(w))))"
    res = subprocess.run([node, '-e', js, str(tmp)], capture_output=True, text=True, timeout=120)
    tmp.unlink()
    page = json.loads(res.stdout) if res.returncode == 0 else []
    differ = []
    for w, t in zip(wo_cases, page):
        for l in w['lines']:
            l['amount'] = wos._cents(l['qty'] * l['unitPrice'])
        s_ = wos.totals(w)
        if (s_['subtotal'], s_['sst'], s_['total']) != (t['subtotal'], t['sst'], t['total']):
            differ.append((s_, t))
    check('1500 work orders (half cents, SST %% or amount, discounts): the server\u2019s subtotal, SST and total are the page\u2019s',
          len(page) == 1500 and not differ, (res.stderr[:300], differ[:3]))
else:
    print('Node.js not installed — the page-versus-server total check is skipped')

# ── a job fee line without prices yet is a fee with no prices (the save stopped with an unexpected error) ──────────
doc = {'version': 59, 'meta': {'project': 'PB1234', 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT'},
       'suppliers': [{'id': 'a', 'name': 'Example Freight'}, {'id': 'b', 'name': 'Sample Shipping'}],
       'sections': [{'id': 's', 'name': 'Charges', 'rows': [{'id': 'r1', 'name': 'Ocean freight'},
                                                             {'id': 'r2', 'name': 'THC', 'bids': {'a': {'rate': '28', 'qty': '1', 'uom': 'W/M'}}}]}]}
try:
    qbm.validate(doc)
    vres = 'ok'
except Exception as e:   # noqa: BLE001
    vres = type(e).__name__ + ': ' + str(e)
check('a fee line without prices passes the check and gets empty prices', vres == 'ok' and doc['sections'][0]['rows'][0]['bids'] == {}, vres)
bad = json.loads(json.dumps(doc))
bad['sections'][0]['rows'][0]['bids'] = {'zz': {'rate': '1'}}
try:
    qbm.validate(bad)
    vres = 'ok'
except ValueError as e:
    vres = str(e)
check('… a price for a supplier who is not on the job is still refused', vres == 'Unknown supplier in fee', vres)

# ── a supplier's "=…" stays text in the Excel files made for suppliers (never a formula) ───────────────────────────
import quotation_portal as qp   # noqa: E402
xml = qp.sheet_xml([['Supplier', '=HYPERLINK("http://example.test","Open")'], ['Total', 12.5], ['@SUM(A1)', None]])
check('quotation sheets: "=…" text is written as text, with no formula in the sheet', '<f>' not in xml and '<t>=HYPERLINK("http://example.test","Open")</t>' in xml
      and xml.count('t="inlineStr"') == 4 and '<v>12.5</v>' in xml, xml[-600:])
try:
    from openpyxl import load_workbook
    blob = qp.draft_xlsx_bytes({'supplier': '=cmd|calc', 'project': 'PB1234', 'quotationRef': '=1+1', 'origin': 'EXAMPLE SITE',
                                'shipmentAnchors': {'=A1': '=B2', 'cbm': 6.5},
                                'lines': [{'stage': 'Freight', 'description': '=HYPERLINK("http://example.test")', 'quantity': 2, 'uom': 'W/M', 'unitPrice': 48}]})
    ws = load_workbook(io.BytesIO(blob)).active
    cells = [c for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith('=')]
    formulas = [c.coordinate + ' ' + c.value for c in cells if c.data_type == 'f']
    texts = [c.value for c in cells if c.data_type == 's']
    check('the supplier\u2019s Excel draft: a person\u2019s "=…" text stays text', {'=cmd|calc', '=1+1', '=A1', '=B2', '=HYPERLINK("http://example.test")'} <= set(texts), texts)
    check('… while its own totals are still formulas (quantity × price, the total)', formulas and all(re.search(r'^[A-Z]+\d+ =(IF\(OR\(D\d+=""|SUM\(G\d+:G\d+\))', f) for f in formulas), formulas)
except ImportError:
    print('openpyxl not installed — the Excel draft part is skipped')
lq = read('web/lorry_quotes.js')
check('Lorry Quotes: the rates go out as an Excel file, its text never a formula (1D19; a CSV before)', "T.excel('Lorry quotes '" in lq and 'cell.quotePrefix = True' in read('backend/quote_data_export.py'))
qrjs = read('web/quote_records.js')
check('Quote records: a rate shows its own decimals (RM 0.125), amounts stay to the cent',
      "maximumFractionDigits: 4 });" in qrjs and qrjs.count('rmRate(l.rate') == 3 and 'rmRate(l.min, lc)' in qrjs)
pk = read('web/packing_page.js')
check('Packing "by category" CSV: the component loop keeps its braces (its rows and item lines)',
      "for(const p of r.parts||[]){rows.push(['',p.label," in pk and "l.ref==null?'':l.ref,l.cur==null?'':l.cur,l.uom,l.d])}}" in pk)

# ── every text escaper in the pages has a replacement for each character it catches (an apostrophe, as in 40' HC,
#    showed as "undefined" in Insights and in the supplier's quotation form) ──────────────────────────────────────
import glob   # noqa: E402
esc_pat = re.compile(r"replace\(\s*/\[([^\]]+)\]/g\s*,\s*\(?\s*(\w+)\s*\)?\s*=>\s*\(?\s*\{([^{}]*)\}\s*\)?\s*\[\s*\2\s*\]")
n_esc, esc_bad = 0, []
for f in sorted(glob.glob(str(APP / 'web' / '*.js')) + glob.glob(str(APP / 'web' / '*.html'))):
    s_ = Path(f).read_text(encoding='utf-8', errors='replace')
    for m_ in esc_pat.finditer(s_):
        n_esc += 1
        keys = {next(x for x in k.groups() if x is not None).replace("\\'", "'").replace('\\"', '"')
                for k in re.finditer(r"""(?:'((?:\\.|[^'])*)'|"((?:\\.|[^"])*)")\s*:""", m_.group(3))}
        missing = [c for c in m_.group(1).replace('\\', '') if c not in keys]
        if missing:
            esc_bad.append('%s:%d %s' % (Path(f).name, s_[:m_.start()].count('\n') + 1, ''.join(missing)))
check('every text escaper in the pages replaces each character it catches (%d checked)' % n_esc, n_esc > 40 and not esc_bad, esc_bad)

# ── a link opens its page also on a slow start: the sign-in bootstrap no longer closes a page it does not list ─────
ab = read('web/auth_bootstrap.js')
check('the sign-in bootstrap judges only the pages it lists (a work order, delivery, request or AI Verification link stays open)',
      'if(active&&tabs[active.dataset.view]&&!access(user,tabs[active.dataset.view])){' in ab)
wv, rv, pv = read('web/workorder_view.js'), read('web/request_view.js'), read('web/packing_view.js')
check('a #workorder link waits for the hub to start and for the page rights (up to 20 s), then opens the work order',
      "if(openOne)afterBoot(()=>go({openWo:openOne[1]}));" in wv and "bm-boot-ready" in wv and 'if(tries<50)setTimeout(()=>whenReady(fn,tries+1),400)' in wv
      and 'setTimeout(()=>go({openWo:openOne[1]}),650)' not in wv)
check('… and so do the #request and #packing links', "if(location.hash==='#request')linkOnLoad(show);" in rv and "if(location.hash==='#packing')linkOnLoad(show);" in pv
      and all('bm-boot-ready' in x and 'e.isTrusted' in x for x in (rv, pv, wv)))

# ── the printed work order: long values wrap inside their column, a unit price shows its decimals ────────────────
wjs2 = read('web/workorders.js')
check('printed work order: the three header columns can shrink and long values wrap (they ran off the page)',
      '.wop-info{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr) minmax(0,1fr);' in wjs2
      and '.wop-kv span{white-space:pre-wrap;line-height:1.3;overflow-wrap:anywhere}' in wjs2 and '.wop-acc b{display:block;margin-bottom:1.5mm;overflow-wrap:anywhere}' in wjs2)
check('printed work order: the unit price shows its own decimals (0.333 × 1,000 = 333.00 reads right)',
      "const price=v=>v==null||!isFinite(v)?'':Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:4});" in wjs2
      and '<div class="r">${price(num(l.unitPrice))}</div>' in wjs2 and '<div class="r wop-amtv">' in wjs2)

# ── a second click while saving makes no second trip; a dropped connection is said in plain words ───────────────────
trjs = read('web/trip_requests.js')
check('trips: one save at a time (a second click while the road distance was worked out made a second trip)',
      'async function saveTrip(){if(tripSaving)return;tripSaving=true;try{await saveTrip0()}finally{tripSaving=false}}' in trjs
      and trjs.count('async function saveTrip0(){') == 1)
check('a dropped connection reads "No connection to the server" (not "Failed to fetch"), still a TypeError for the pages that resend',
      "const n=new TypeError('No connection to the server — check the internet connection, then try again.');n.cause=e;throw n" in ab
      and "e.name==='TypeError'&&url.origin===location.origin&&url.pathname.startsWith('/api/')" in ab)

# ── the database part ────────────────────────────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    # work orders: the same suggested number twice → the second gets the next free one; a save from an old copy is refused
    blank = lambda no: {'woNo': no, 'autoNumber': True, 'header': {'supplier': 'Example Haulage', 'currency': 'MYR'},   # noqa: E731
                        'lines': [{'description': 'Lorry 3T EXAMPLE SITE to EXAMPLE PORT', 'qty': 1, 'uom': 'Trip', 'unitPrice': 520, 'projectNo': 'PB1234'}]}
    w1 = wos.save(blank('WO99-0001'), usr)
    w2 = wos.save(blank('WO99-0001'), usr)
    check('two new work orders with the same suggested number: the second takes the next free number', w1['woNo'] == 'WO99-0001' and w2['woNo'] == 'WO99-0002'
          and w2.get('renumberedFrom') == 'WO99-0001', (w1['woNo'], w2['woNo']))
    w3 = wos.save(dict(blank('WO99-0003'), revision='Infinity'), usr)
    check('a work order with the revision "Infinity" is saved as revision 0', w3['revision'] == 0)
    stale = json.loads(json.dumps(w1))
    import time as _t   # noqa: E402
    _t.sleep(1.1)   # the stamp is the save time to the second
    wos.save(dict(w1, header=dict(w1['header'], yourReference='REF-A')), usr)
    try:
        wos.save(dict(stale, header=dict(stale['header'], yourReference='REF-B')), usr)
        res = 'saved'
    except wos.Conflict as e:
        res = str(e)
    check('a work order saved from an old copy is refused (someone else saved it first)', 'Someone else saved' in res, res)
    check('… and the first save is what is kept', wos.get(w1['id'])['header']['yourReference'] == 'REF-A')
    for w in (w1, w2, w3):
        wos.delete(w['id'], usr)
    check('the test work orders are deleted again (the lock is given back each time)', not any(o.get('id') in (w1['id'], w2['id'], w3['id']) for o in wos.list_orders()))
    # trips: numbers one after the other; 'Infinity' lorries are one lorry
    t1 = trq.save({'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'lorries': [{'type': '3T lorry', 'qty': 'Infinity'}]}, usr)
    t2 = trq.save({'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'lorries': [{'type': '5T lorry'}], 'trips': 2}, usr)
    n1, n2 = (int(re.sub(r'\D', '', t['tripNo'])) for t in (t1, t2))
    check('two trips: the next number each time; a lorry count of "Infinity" is one lorry', n2 == n1 + 1 and t1['lorries'][0]['qty'] == 1, (t1['tripNo'], t2['tripNo']))
    try:
        trq.save({'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'lorries': [{'type': '3T lorry'}], 'trips': 'Infinity'}, usr)
        res = 'saved'
    except ValueError as e:
        res = str(e)
    check('a trip count of "Infinity" is refused in plain words', 'whole number' in res, res)
    for t in (t1, t2):
        try:
            trq.delete(t['id'], usr)
        except Exception:   # noqa: BLE001
            pass
    # lorry quotes: added, changed, a change from an old copy refused, replaced — each under the lock
    mgr = {'id': 1, 'username': 'manager@example.test', 'display_name': 'Manager QA', 'role': 'manager'}
    lq_doc = {'supplier': 'Example Haulage', 'ref': 'EH-1', 'quoteDate': '2026-12-01', 'validUntil': '2027-02-01',
              'lines': [{'vehicle': '3 ton lorry', 'from': 'EXAMPLE SITE', 'to': 'EXAMPLE PORT', 'rate': 520, 'per': 'Trip'}]}
    q = lqm.create(lq_doc, mgr)
    stamp = q['updatedAt']
    _t.sleep(1.1)
    lqm.update(q['id'], dict(lq_doc, ref='EH-2', stamp=stamp), mgr)
    try:
        lqm.update(q['id'], dict(lq_doc, ref='EH-3', stamp=stamp), mgr)
        res = 'saved'
    except lqm.QuoteError as e:
        res = str(e)
    check('a lorry quote changed from an old copy is refused (someone changed it first)', 'Someone changed this quotation' in res, res)
    check('… and the first change is what is kept', lqm.get(q['id'])['ref'] == 'EH-2')
    r2 = lqm.replace(q['id'], dict(lq_doc, ref='EH-4', validUntil='2027-03-01'), 'new rates from the haulier', mgr)
    hist = lqm.get(q['id']).get('history') or [{}]
    check('a lorry quote replaced keeps what it said before in its history', r2.get('ref') == 'EH-4' and hist[0].get('ref') == 'EH-2'
          and hist[0].get('reason') == 'new rates from the haulier', hist[0])
    lqm.delete(q['id'], mgr)
    # quote records: a rate such as RM 0.125 per kg is kept as it is (it was cut to 0.12)
    import quote_records as qrm   # noqa: E402
    rec = qrm.save({'supplier': 'Example Air Express', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'mode': 'LCL', 'quoteRef': 'EAX-92',
                    'quoteDate': '2026-12-01', 'validFrom': '2026-12-01', 'validUntil': '2027-03-01', 'sstPercent': 8, 'cargo': {'cbm': 6.5, 'kg': 2400},
                    'lines': [{'section': 'Freight', 'type': 'Ocean freight', 'rate': 33.33, 'uom': 'W/M'},
                              {'section': 'Local charges', 'type': 'Fuel surcharge', 'rate': '0.125', 'uom': 'KG'}]}, usr)
    rates = [l.get('rate') for l in rec.get('lines') or []]
    check('a quote record keeps a rate of RM 0.125 (not 0.12) and RM 33.33 as it is', rates == [33.33, 0.125], rates)
    try:
        qrm.delete(rec['id'], usr) if hasattr(qrm, 'delete') else None
    except Exception:   # noqa: BLE001
        pass
    # the land summary on the database (PostgreSQL refused its bare "month" label)
    import land_analysis as land   # noqa: E402
    try:
        s = land.summary(APP, None)
        res = s.get('ok')
    except Exception as e:   # noqa: BLE001
        res = type(e).__name__ + ': ' + str(e)
    check('the land summary answers on the database', res is True, res)


print('test_v1c92: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
