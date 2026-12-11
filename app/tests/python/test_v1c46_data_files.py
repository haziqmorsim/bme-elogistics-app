"""1C46 · Data files on the cloud server: the public repository holds only placeholders of the company data files, so a
file the cloud server does not download at start is fetched when used *if its fingerprint is not the bucket's* (not
merely "if it is missing"). The audited fee ledger is read at start only when the bucket holds a version not imported
yet. The source-quotation check keeps its audited totals as a fingerprint, not as figures in the (public) code.
Synthetic data only; the database tests run against the TEST database (BM_V157A_DB_TESTS=1)."""
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
DBTEST = os.environ.get('BM_V157A_DB_TESTS') == '1'

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print('FAIL', name, str(detail)[:300])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


import cloud_store as cs  # noqa: E402

check('the page records and the audited ledger are not downloaded at start any more',
      'data/bm_company_data.js' in cs.LAZY_DATA and 'data/Audited_Fee_Data.json' in cs.LAZY_DATA
      and all(x in cs.DATA_FILES for x in cs.LAZY_DATA))

# ── ensure_data: placeholder → the bucket's copy, once per instance ───────────────────────────────────────────────
tmp = Path(tempfile.mkdtemp(prefix='bm1c46_'))
keep = (cs.enabled, cs.hosted, cs.bucket_sha, cs.get, set(cs._FRESH))
try:
    (tmp / 'data').mkdir()
    target = tmp / 'data' / 'bm_company_data.js'
    real = b'/* synthetic company data */ window.BM_X = 1;\n' * 50
    target.write_bytes(b'/* placeholder */\n')
    gets = []
    cs.enabled = lambda: True
    cs.hosted = lambda: True
    cs.bucket_sha = lambda rel, root=None: hashlib.sha256(real).hexdigest() if rel == 'data/bm_company_data.js' else ''
    cs.get = lambda key: gets.append(key) or real
    cs._FRESH.clear()
    ok1 = cs.ensure_data(target, tmp)
    check('cloud server: the placeholder is replaced by the bucket\'s copy', ok1 and target.read_bytes() == real and gets == ['files/data/bm_company_data.js'], gets)
    cs.ensure_data(target, tmp)
    check('… only once per instance', len(gets) == 1, gets)
    cs._FRESH.clear()
    cs.ensure_data(target, tmp)
    check('a copy that already is the bucket\'s is not downloaded again', len(gets) == 1, gets)
    # a damaged copy in the bucket is never written over the file
    target.write_bytes(b'/* placeholder */\n')
    cs._FRESH.clear()
    cs.get = lambda key: gets.append(key) or b'damaged'
    cs.ensure_data(target, tmp)
    check('a damaged bucket copy is refused', target.read_bytes() == b'/* placeholder */\n')
    # on a PC the local file is the original
    cs.hosted = lambda: False
    cs._FRESH.clear()
    n = len(gets)
    cs.bucket_sha = lambda rel, root=None: (_ for _ in ()).throw(AssertionError('no bucket lookup on a PC'))
    check('a PC uses its own file as it is', cs.ensure_data(target, tmp) and len(gets) == n)
finally:
    cs.enabled, cs.hosted, cs.bucket_sha, cs.get = keep[:4]
    cs._FRESH.clear()
    cs._FRESH.update(keep[4])
    shutil.rmtree(tmp, ignore_errors=True)

# every reader of the two files asks for them first
for path, needle in (('backend/invoice_verification.py', "cloud_store.ensure_data(ROOT/'data'/'Audited_Fee_Data.json',ROOT)"),
                     ('backend/nhs_trip_rows.py', "cloud_store.ensure_data(root / 'data' / 'Audited_Fee_Data.json', root)"),
                     ('backend/source_coverage_v86.py', "cloud_store.ensure_data(root/'data'/'bm_company_data.js',root)"),
                     ('server.py', "try:import cloud_store;cloud_store.ensure_data(path,ROOT)"),
                     ('server.py', "try:import cloud_store;cloud_store.ensure_data(ROOT/'data'/'Audited_Fee_Data.json',ROOT)   # 1C46"),
                     ('backend/quotation_lcl2026_import.py', 'cloud_store.ensure_data(SOURCE, ROOT)'),
                     ('backend/quotation_reference_import.py', 'cloud_store.ensure_data(SOURCE,SOURCE.parent.parent)')):
    check('%s asks for its data file first' % path, needle in read(path))

# ── the audited ledger at start ──────────────────────────────────────────────────────────────────────────────────
srv = read('server.py')
check('start: the ledger is read only when the bucket\'s version is not recorded as imported (cloud server)',
      'def _baseline_needed():' in srv and "sha=cloud_store.bucket_sha('data/Audited_Fee_Data.json',ROOT)" in srv
      and "('baseline-file:'+sha[:24],)" in srv and 'read_ledger=_baseline_needed()' in srv)
check('start: the file version is recorded only once it is in the database, and never for an empty placeholder',
      "ledger_sha=hashlib.sha256(ledger_raw).hexdigest() if ledger_rows else ''" in srv
      and srv.count("('baseline-file:'+ledger_sha[:24],datetime.now(timezone.utc).isoformat(),'audited fee ledger file')") == 2
      and 'if ledger_sha and base is None:' in srv)

if DBTEST:
    import re
    import uuid
    import db_backend as dbb
    fn = re.search(r'\ndef _baseline_needed\(\):.*?\n    return True\n', srv, re.S).group(0)
    ns = {'db': dbb, 'DB': APP / 'postgresql_connection', 'ROOT': APP}
    exec(fn, ns)
    keep = (cs.enabled, cs.hosted, cs.bucket_sha, cs.ensure_data)
    fake = uuid.uuid4().hex + uuid.uuid4().hex
    fetched = []
    try:
        cs.enabled = lambda: True
        cs.hosted = lambda: True
        cs.bucket_sha = lambda rel, root=None: fake
        cs.ensure_data = lambda path, root=None: fetched.append(str(path)) or True
        check('start, cloud server, a ledger version not imported yet → fetched and read', ns['_baseline_needed']() is True and len(fetched) == 1, fetched)
        with dbb.connect(APP / 'postgresql_connection', timeout=15) as c:
            c.execute("INSERT INTO bm_migrations(id,done_at,detail) VALUES (?,?,?)", ('baseline-file:' + fake[:24], '2026-01-01T00:00:00+00:00', 'test'))
            c.commit()
        check('start, cloud server, the bucket\'s version already imported → nothing downloaded or read', ns['_baseline_needed']() is False and len(fetched) == 1, fetched)
        cs.hosted = lambda: False
        check('start on a PC → the file is read as before', ns['_baseline_needed']() is True and len(fetched) == 1)
    finally:
        cs.enabled, cs.hosted, cs.bucket_sha, cs.ensure_data = keep
        with dbb.connect(APP / 'postgresql_connection', timeout=15) as c:
            c.execute('DELETE FROM bm_migrations WHERE id=?', ('baseline-file:' + fake[:24],))
            c.commit()

# ── the source-quotation check without figures in the code ───────────────────────────────────────────────────────
qr = read('backend/quotation_reference_import.py')
check('no audited totals or supplier names in the code — a fingerprint instead',
      'EXPECTED_SHA=' in qr and 'EXPECTED_KEYS=frozenset(' in qr and 'PROJECTS_SHA=' in qr and 'EXPECTED={' not in qr
      and not any(c.isdigit() and '.' in w and len(w) > 7 for w in qr.replace('(', ' ').replace(',', ' ').split() for c in w[:1]))
if (APP / 'data' / 'quotation_source_payloads.json').stat().st_size > 10000:   # the real payload (PC / test box)
    import quotation_reference_import as qri
    docs = qri.load_sources()
    check('the real source quotations still reconcile', len(docs) == 4)
    raw = json.loads((APP / 'data' / 'quotation_source_payloads.json').read_text(encoding='utf-8'))
    bad = copy.deepcopy(raw)
    changed = False
    for item in bad['documents']:
        for sec in item['document']['sections']:
            for fee in sec['rows']:
                for bid in fee['bids'].values():
                    if not changed and str(bid.get('rate') or '').strip() not in ('', '0'):
                        bid['rate'] = str(float(bid['rate']) + 1)
                        changed = True
    keep_src = qri.SOURCE
    t2 = Path(tempfile.mkdtemp(prefix='bm1c46q_'))
    try:
        (t2 / 'data').mkdir()
        qri.SOURCE = t2 / 'data' / 'quotation_source_payloads.json'
        qri.SOURCE.write_text(json.dumps(bad), encoding='utf-8')
        try:
            qri.load_sources()
            check('a changed rate does not reconcile', False)
        except ValueError as exc:
            check('a changed rate does not reconcile (and the message names no figure)', changed and not any(ch.isdigit() for ch in str(exc)), str(exc))
    finally:
        qri.SOURCE = keep_src
        shutil.rmtree(t2, ignore_errors=True)

# ── Request shows a signed work order ────────────────────────────────────────────────────────────────────────────
check('Request: the trip\'s chain says when a work order is signed', ("(o.signed?', signed':'')" in read('web/trip_requests.js') or "o.signed?' · signed':''" in read('web/trip_requests.js')))   # 1C67: in the chain

log = read('../docs/CHANGELOG_zh.txt')
check('the changelog explains 1C46', '第 46 版（1C46）' in log and log.index('第 46 版') < log.index('第 45 版'))

print('V1C46 DATA FILE TESTS: %d passed, %d failed' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
