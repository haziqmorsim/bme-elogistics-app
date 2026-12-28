"""1C54 tests: less on the screen (no module numbers, no ticking clock, one place for supplier rates), lists read once
while nothing changed (Supabase egress), the supplier code Journey already uses for a scanned invoice.
Synthetic data only; nothing here writes to a database."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
WEB = ROOT / 'web'

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(name):
    return (WEB / name).read_text(encoding='utf-8')


# ------------------------------------------------------------------ less on the screen
nav = read('left_nav.js')
groups = nav.split('const menuGroups=[')[1].split('];')[0]
check('menu: no module numbers', 'NAV_NUM' not in nav and 'dataset.num' not in nav)
check('menu: the Excel import sits in Data & Analysis (1C55)', "items:['insights','table','invoice','land']" in groups and "items:['manage','master']" in groups)
css = read('bm_nav_1c50.css')
check('Supplier Quotes is not a menu entry any more (opened from Quote records)', '.viewtab[data-view="supplier"]{display:none!important}' in css)
qr = read('quote_records.js')
check('1D30: a supplier is asked with a link, on a tab of its own', 'data-qa="askroute"' in qr and 'data-qasklink' in qr and 'data-lq-tab="asked"' in (ROOT / 'web' / 'lorry_view.js').read_text(encoding='utf-8'))
check('… only for accounts that may open them', "canEdit() && window.BMLorryView && BMLorryView.asked" in qr)
fut = read('bm_v139_future.js')
check('page heading: the page name only, no ticking clock', "eb.textContent=m[1]" in fut and 'setInterval' not in fut.split('/* V139B')[0] and 'bmq-clock' not in fut.split('/* V139B')[0].replace("x.closest('.workspace-hint')", ''))
check('no module numeral in the heading / top bar chip', "const n='';" in read('bm_v164_design.js') and 'NUM[' not in read('bm_v164_design.js'))
check('top bar: no "OPERATIONS WORKSPACE" label, no "Explore · Filter · Inspect"', 'OPERATIONS WORKSPACE' not in read('index.html') and 'Explore · Filter · Inspect' not in read('index.html'))
check('Jobs and AI Verification heads: the name only', '<span class="bm-mhead-eb">Jobs</span>' in read('quotation_workbench.html')
      and '<span class="bm-mhead-eb">AI Verification</span>' in read('invoice_verification.html'))
check('Request and Work Orders: one heading (their own)', re.search(r'body:is\(\[data-bm-view="request"\],\[data-bm-view="workorder"\][^)]*\) \.workspace-heading\{display:none!important\}', css))   # 1C59: + Deliveries
check('phone bar: icons only for My Profile / Log out', '#bm-account-controls .bm-account-label{display:none!important}' in read('bm_mobile.css'))
idx = read('index.html')
check('changed files load fresh (1C54)', all(re.search(re.escape(f) + r'\?v=1C(5[4-9]|[6-9]\d)', idx) for f in ('left_nav.js', 'bm_nav_1c50.css', 'bm_mobile.css', 'bm_v139_future.js', 'bm_v164_design.js', 'request_view.js'))
      and re.search(r"const V='1C(5[4-9]|[6-9]\d)'", read('request_view.js')))

# ------------------------------------------------------------------ lists read once while nothing changed
import payload_cache as PC   # noqa: E402
import snapshots              # noqa: E402


class _PGConnection:
    """Answers the three queries payload_cache makes, from a small in-memory table; counts what was asked."""

    def __init__(self, rows):
        self.rows = rows          # {id: (updated_at, payload)}
        self.asked = []
        self._result = []

    def execute(self, sql, params=()):
        self.asked.append(sql)
        import hashlib
        if 'string_agg' in sql:
            text = ','.join('%s@%s#%d' % (i, u, len(p)) for i, (u, p) in sorted(self.rows.items()))
            self._result = [(hashlib.md5(text.encode()).hexdigest() + ':%d' % len(self.rows),)]
        elif 'LENGTH(payload),payload' in sql:
            want = [str(x) for x in params]
            self._result = [(i, u, len(p), p) for i, (u, p) in self.rows.items() if i in want]
        else:
            self._result = [(i, u, len(p)) for i, (u, p) in sorted(self.rows.items(), key=lambda kv: kv[1][0], reverse=True)]
        return self

    def fetchone(self):
        return self._result[0] if self._result else None

    def fetchall(self):
        return list(self._result)


real = snapshots.enabled
snapshots.enabled = lambda: True
try:
    conn = _PGConnection({'a': ('2026-01-01T00:00:01', '{"n":1}'), 'b': ('2026-01-02T00:00:01', '{"n":2}')})
    first = PC.payloads(conn, 'bm_invoice_verifications', order='updated_at DESC')
    n1 = len(conn.asked)
    second = PC.payloads(conn, 'bm_invoice_verifications', order='updated_at DESC')
    check('a list read again while nothing changed: one fingerprint, nothing else', second == first and len(conn.asked) - n1 == 1, conn.asked[n1:])
    conn.rows['b'] = ('2026-01-03T00:00:01', '{"n":22}')
    third = PC.payloads(conn, 'bm_invoice_verifications', order='updated_at DESC')
    check('a changed row is read again', '{"n":22}' in third and len(third) == 2, third)
    conn.rows.pop('a')
    fourth = PC.payloads(conn, 'bm_invoice_verifications', order='updated_at DESC')
    check('a removed row is gone', fourth == ['{"n":22}'], fourth)
finally:
    snapshots.enabled = real
try:
    PC.payloads(_PGConnection({}), 'bm_users')
    check('only the two payload tables', False)
except ValueError:
    check('only the two payload tables', True)
tq = (ROOT / 'backend' / 'quotation_templates.py').read_text(encoding='utf-8')
check('quotation templates: the same index while no quotation changed', "_INDEX['fp'] == fp" in tq and "payload_cache._fingerprint(conn, 'quotation_documents'" in tq)

# ------------------------------------------------------------------ the supplier code Journey already uses
import scan_keywords as K   # noqa: E402
check('scanner name → the code Journey uses', K.ledger_code('CARELINK', 'Example', ['CLC', 'CLS']) == 'CLC' and K.ledger_code('FM GLOBAL', '', ['FM']) == 'FM')
check('a code Journey already uses is kept', K.ledger_code('CLS', 'Example Co', ['CLS', 'CLC']) == 'CLS')
check('nothing known (new database): the scanner code', K.ledger_code('CARELINK', '', []) == 'CARELINK')
check('never a guess from initials', K.ledger_code('EXAMPLE', 'CHINA LINE SHIPPING SDN BHD', ['CLS']) == 'EXAMPLE')
scan = {'invoices': [{'supplierShort': 'CARELINK', 'supplier': 'Example', 'fees': []}]}
K.apply(scan, ['CLC'])
check('applied to a scan, with a note', scan['invoices'][0]['supplierShort'] == 'CLC' and any('already used in Journey' in w for w in scan['invoices'][0]['ocrWarnings']))
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
check('the scan gets the ledger\'s supplier codes (kept as a snapshot)', 'scan_keywords.apply(scan_result,known_suppliers())' in srv and "snapshots.cached(conn,'known_suppliers'" in srv)

print(f'test_v1c54: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
