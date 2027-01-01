"""1D75: whole shipments were put through the system (quotations, job, approval, work order, invoice, approval) and every number was compared
with the papers. What came out of it: the haulage of several containers "per trip" was counted once, a table without headings with the price in
USD and the amount in RM was read wrongly, the weighing of a container carried no SST, a work order of this morning was "1 day" old. Synthetic papers only."""
import datetime
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
import invoice_verification as IV  # noqa: E402
import quote_changes as C  # noqa: E402
import quote_rows as R  # noqa: E402
import quote_text_read as Q  # noqa: E402
import workorders as W  # noqa: E402

ok = bad = 0


def check(name, good, got=None):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '' if got is None else repr(got)[:400])


PAPER = '''BETA SHIPPING EXAMPLE SDN BHD
QUOTATION
Quotation No: QT-7001        Date: 02/01/2027
To: Boilermech Sdn Bhd
Project: PB0981
From: Subang   To: Jakarta, Indonesia
Cargo: 3 x 20GP
Valid until: 28/02/2027

Description                     Unit          Rate (RM)
Ocean freight 20GP              per container   2,100.00
Haulage 20GP Subang to Port Klang  per trip       855.00
Documentation fee               per set          150.00
VGM weighing                    per container     60.00
'''


def read(extra=''):
    r = Q.read_text(PAPER + extra)
    r = r.get('record') or r
    return r, {l['type']: l for l in r.get('lines') or []}


# 1 · a haulage per trip, three containers
HAUL = 'Haulage 20GP Subang to Port Klang'
r, L = read()
check('four fees', len(L) == 4, list(L))
check('three containers: the haulage per trip is three trips', L.get(HAUL, {}).get('qty') == 3, L.get(HAUL))
check('… the paper of the whole set stays one', not L.get('Documentation fee', {}).get('qty'), L.get('Documentation fee'))
r, L = read('\nTotal  RM 9,195.00\n')
check('a printed total that counts three trips', L.get(HAUL, {}).get('qty') == 3, L.get(HAUL))
r, L = read('\nTotal  RM 7,485.00\n')
check('a printed total that counts one trip decides, too', not L.get(HAUL, {}).get('qty'), L.get(HAUL))
check('what is the road of a container, and what is a lorry of its own',
      [R.box_haul(n) for n in ('Haulage 20GP', 'Container transport', 'Container delivery', 'Trucking by 3T lorry', 'Lorry 10T', 'Ocean freight')] == [True, True, True, False, False, False])
check('… the same when prices are compared', (C._qty({'type': 'Haulage 20GP', 'uom': 'TRIP'}, {'conts': 3}), C._qty({'type': 'Trucking by 3T lorry', 'uom': 'TRIP'}, {'conts': 3}),
                                              C._qty({'type': 'Haulage 20GP', 'uom': 'TRIP'}, {'trips': 4, 'conts': 3})) == (3, 1, 4))

# 2 · a table without headings: the price in USD, the amount in RM
k = Q._reckoned(['O/F 20GP', '3', 'CTR', 'USD 985.00', '11,609.31'])
check('3 containers at USD 985.00 make RM 11,609.31', k and k['rate'] == 985 and k['qty'] == 3 and k['currency'] == 'USD' and abs(k['exRate'] - 3.9287) < 1e-4, k)
check('… an amount no exchange rate explains is not taken', Q._reckoned(['O/F 20GP', '3', 'CTR', 'USD 985.00', '985.00']) is None)
k = Q._reckoned(['THC', '575.00', 'CTR', 'x 2', '1,150.00'])
check('… in RM as before', k and k['rate'] == 575 and k['qty'] == 2, k)

# 3 · SST on the local charges: the weighing is one of them, the sea is not
r, L = read('\nSST 6% on all local charges\n')
check('SST 6%', r.get('sstPercent') == 6, r.get('sstPercent'))
check('… on the weighing, the haulage and the papers, not on the sea', all(L[n].get('sst') for n in ('VGM weighing', HAUL, 'Documentation fee')) and not L['Ocean freight 20GP'].get('sst'), {n: x.get('sst') for n, x in L.items()})

# 4 · a kept time is UTC: made this morning at 1:30 here is today
today = datetime.date(2027, 1, 2)
check('made today is not "1 day" old', (W._since('2027-01-01T17:30:00Z', today), W._since('2027-01-01T15:30:00Z', today), W._since('', today)) == (0, 1, None))

# 5 · the list of the invoice checks carries what the Excel needs
m = IV.review_metrics({'id': 'x', 'lines': [], 'sourceSummary': {'netRM': 300, 'sstRM': 6, 'grossRM': 306}, 'workflowStage': 'COO_APPROVED', 'cooApprovedAt': '2027-01-02T02:00:00Z'})
check('SST, the total and the day it was approved', m.get('sst') == 6 and m.get('gross') == 306 and str(m.get('approvedAt') or '').startswith('2027-01-02'), {k: m.get(k) for k in ('sst', 'gross', 'approvedAt')})

# 6 · the box that asks is on every page that needs it, and no new file carries anything but English
web = APP / 'web'
for f in ('quotation_workbench.html', 'invoice_verification.html', 'workorder_view.js', 'request_view.js'):
    check('bm_ask.js is loaded by ' + f, 'bm_ask.js' in (web / f).read_text(encoding='utf-8'))
for f in ('bm_ask.js', 'invoice_sheet.js'):
    t = (web / f).read_text(encoding='utf-8')
    check('English only: ' + f, not any('\u3400' <= c <= '\u9fff' for c in t))
print(f'1D75 python: {ok} passed, {bad} failed')
sys.exit(1 if bad else 0)
