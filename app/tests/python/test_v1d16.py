"""1D16 · Quote Data › Fixed Prices. The rules are checked without a database; saving, changing and deleting only against a
test database (BOILERMECH_DATABASE_URL naming "sandbox"). Synthetic suppliers only."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def refused(fn, *a):
    try:
        fn(*a)
    except (ValueError, KeyError) as exc:
        return str(exc)
    return ''


import access_control            # noqa: E402
import fixed_prices as X         # noqa: E402

for t, u in (('40ft container', '40FT'), ("per 40'", '40FT'), ('40', '40FT'), ('20 foot', '20FT'), ('40FT', '40FT'), ('per case', 'CASE'), ('Cases', 'CASE'),
             ('container', 'CONT'), ('m3', 'CBM'), ('tonne', 'TON'), ('Shipment', 'SHIPMENT'), ('certificate', 'CERTIFICATE'), ('400', '400'), ('', '')):
    check('unit %r' % t, X.unit_of(t) == u, X.unit_of(t))
G = {'kind': 'Fumigation', 'name': 'Fumigation, 40ft container', 'supplier': 'Example Fumigation', 'rate': 'RM 1,300.50', 'unit': '40ft container'}
check('a price is read', X.clean_price(G)['rate'] == 1300.5 and X.clean_price(G)['unit'] == '40FT')
for k, v, w in (('supplier', '', 'supplier'), ('rate', '', 'price'), ('rate', 'abc', 'not a price'), ('rate', '0', 'not a price'), ('rate', '-3', 'not a price'), ('rate', 'nan', 'not a price'), ('unit', '', 'per what'), ('validUntil', '2026-02-31', 'not a date')):
    check('refused %s=%r' % (k, v), w in refused(X.clean_price, {**G, k: v}), refused(X.clean_price, {**G, k: v}))
check('an unnamed fumigation is Fumigation', X.clean_price({**G, 'name': ''})['name'] == 'Fumigation')
check('another service needs its name', 'what is charged' in refused(X.clean_price, {**G, 'kind': 'Other service', 'name': ''}))
check('unknown kind', X.clean_price({**G, 'kind': 'x'})['kind'] == 'Other service')
check('who may', access_control.modules_for('/api/quotation-fixed-prices', 'GET') == ('quotedata', 'quotation') and access_control.modules_for('/api/quotation-fixed-prices', 'POST') == ('quotedata',))
import workorders as W           # noqa: E402
SV = [{'kind': 'Fumigation', 'supplier': 'A', 'rate': '300', 'qty': '1'}, {'kind': 'Fumigation', 'supplier': 'B', 'rate': '200', 'qty': '1'},
      {'kind': 'Other service', 'name': 'Cargo survey', 'supplier': 'A', 'rate': '500', 'qty': '1'}, {'kind': 'Other service', 'name': 'Courier', 'supplier': 'C', 'rate': '50', 'qty': '1'},
      {'kind': 'Other service', 'name': 'cargo  survey', 'supplier': 'D', 'rate': '600', 'qty': '1'}]
check('two different services both count, the same one once', sorted(x['rate'] for x in W._svc_counted({'services': SV})) == ['200', '50', '500'], W._svc_counted({'services': SV}))
check('a forwarder fee needs its name', 'what is charged' in refused(X.clean_price, {**G, 'kind': 'Forwarder fee', 'name': ''}))
han = re.compile(r'[\u3000-\u9fff]')
for p in ('web/fixed_prices.js', 'web/fixed_prices.css', 'web/fixed_price_calc.js', 'web/job_fixed_prices.js', 'backend/fixed_prices.py'):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        check('English only ' + p, not han.search(f.read()))

if 'sandbox' in os.environ.get('BOILERMECH_DATABASE_URL', ''):
    A = {'id': 1, 'display_name': 'Alex'}
    made = []
    for x in X.list_prices():
        if x['supplier'].startswith('Test 1D16'):
            X.delete(x['id'], A)
    try:
        g = {**G, 'supplier': 'Test 1D16 Fumigation'}
        a = X.create(g, A); made.append(a['id'])
        check('kept', a['rate'] == 1300.5 and a['updatedBy'] == 'Alex' and not a['expired'], a)
        check('the same price twice', 'already has a price' in refused(X.create, {**g, 'supplier': 'TEST 1D16  fumigation', 'unit': "40'"}, A))
        b = X.create({**g, 'unit': 'case', 'rate': '8', 'validUntil': '2020-01-31'}, A); made.append(b['id'])
        check('ended', b['expired'])
        c = X.update(a['id'], {**g, 'rate': 320, 'stamp': a['updatedAt']}, A)
        check('changed', c['rate'] == 320 and c['createdAt'] == a['createdAt'])
        check('changed meanwhile', 'a moment ago' in refused(X.update, a['id'], {**g, 'rate': 1, 'stamp': a['updatedAt']}, A) and X.get(a['id'])['rate'] == 320)
        check('not into a twin', 'already has' in refused(X.update, b['id'], {**g, 'rate': 5}, A))
        check('listed', [x['id'] for x in X.list_prices() if x['id'] in made].__len__() == 2)
        X.delete(b['id'], A); made.remove(b['id'])
        check('gone', 'not in the list' in refused(X.get, b['id']) and 'not in the list' in refused(X.get, 'zz'))
        with X._conn() as conn:
            n = conn.execute("SELECT COUNT(*) FROM bm_change_audit WHERE entity_type='fixed_price' AND entity_id=?", (b['id'],)).fetchone()[0]
        check('in the audit log', n == 2, n)
    finally:
        for i in made:
            X.delete(i, A)
else:
    print('(no test database: rules only)')
print('v1d16: %d of %d passed' % (P, P + F))
sys.exit(1 if F else 0)
