"""1C26: Historical Price Check — only the same lane is listed (Boilermech → Kuching Port never shows a Surabaya
invoice); a line with no route recorded stays as a reference; every row has a Details button. Synthetic data only."""
import os, re, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
import quotation_price_history as qh   # noqa: E402

base = {'basis': 'ACTUAL', 'quantity': 1, 'uom': 'W/M', 'invoiceDate': '2026-11-23', 'auditStatus': 'LINE_VERIFIED', 'supplier': 'FM GLOBAL',
        'description': 'THC RATE', 'netRM': 8.0}
rows = [
    dict(base, id=1, invoiceRef='K1', origin='Boilermech Sdn Bhd', dest='Kuching Port'),
    dict(base, id=2, invoiceRef='S1', origin='Port Klang', dest='Surabaya'),
    dict(base, id=3, invoiceRef='S2', origin='Boilermech Sdn Bhd', dest='Surabaya', invoiceDate='2026-05-13'),
    dict(base, id=4, invoiceRef='N1', origin='', dest=''),
]
d = qh.query(rows, fee='THC', origin='Boilermech Sdn Bhd', destination='Kuching Port', supplier='FM GLOBAL', uom='W/M')
seen = {x['invoice'] for x in d['comparable'] + d['review']}
check('same lane (to Kuching) is listed', 'K1' in seen, seen)
check('other lanes (to Surabaya) are not listed', 'S1' not in seen and 'S2' not in seen, seen)
# 1C64d: every fee is compared on the same route only — the Surabaya lines are another route
check('… and counted in the note', d.get('otherRouteCount', 0) == 2 and 'on other routes are not rates for this route' in d['note'], (d.get('otherRouteCount'), d.get('otherTradeCount'), d['note']))
n1 = next((x for x in d['review'] if x['invoice'] == 'N1'), None)
check('a line with no route recorded stays as a reference', n1 is not None and 'Route not recorded' in n1['reason'], n1)
k1 = next(x for x in d['comparable'] + d['review'] if x['invoice'] == 'K1')
check('rows carry the route for the Details panel', k1['origin'] == 'Boilermech Sdn Bhd' and k1['destination'] == 'Kuching Port', k1)
d2 = qh.query(rows, fee='THC', origin='', destination='', supplier='FM GLOBAL', uom='W/M')
check('without a route nothing is hidden', d2.get('otherRouteCount') == 0 and len(d2['comparable'] + d2['review']) == 4, d2.get('otherRouteCount'))

js = open(os.path.join(ROOT, 'web', 'quotation_workbench.js'), encoding='utf-8').read()
check('history table: "Details" column, no "Source / match assessment"', '<th>Details</th>' in js and 'Source / match assessment' not in js)
check('every row has a Details button with source, route and assessment',
      'class="history-details" data-fee-record=' in js and '<summary>Details</summary>' in js and "kv('Source document'" in js and "kv('Route'" in js and "kv('Assessment'" in js)
check('the page loads the new workbench', re.search(r'quotation_workbench\.js\?v=1C(2[6-9]|[3-9]\d)', open(os.path.join(ROOT, 'web', 'quotation_workbench.html'), encoding='utf-8').read()))
print(f'V1C26 HISTORY ROUTE TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
