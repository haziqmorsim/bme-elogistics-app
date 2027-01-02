"""1D87: the fees the manager approves with one click are counted by the same rule that approves them; two unlike names that were put together by hand are left to him.
Synthetic data only, no database."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
os.environ.setdefault('BOILERMECH_DATABASE_URL', 'postgresql://u:p@sandbox.supabase.co/postgres')
import invoice_verification as V                       # noqa: E402

ok = bad = 0


def check(name, good, info=''):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '<-', str(info)[:400])


def quote(i, d, q, u, rate):
    return {'id': i, 'description': d, 'qty': q, 'uom': u, 'rate': rate, 'total': q * rate, 'section': 'S', 'includes': []}


def line(d, q, u, net, to, how='name', **k):
    return {'id': d, 'description': d, 'quantity': q, 'uom': u, 'netRM': net, 'quoteRowId': to, 'matchBasis': how, 'matchConfidence': 1, 'flags': [], **k}


Q = {x['id']: x for x in (quote('cc', 'Customs clearance', 1, 'SET', 350.0), quote('bl', 'B/L fee', 1, 'BL', 180.0))}


def agrees(x, billed=None):
    return V.fee_agrees(x, Q.get(x['quoteRowId']), billed or {}, [x])


check('the same fee at the same price goes with the others', agrees(line('Customs clearance', 1, 'SET', 350.0, 'cc')) == 'yes', agrees(line('Customs clearance', 1, 'SET', 350.0, 'cc')))
check('… two unlike names put together by hand: he looks at it', agrees(line('Forwarding charges', 1, 'SET', 350.0, 'cc', 'manual')) == 'hand', agrees(line('Forwarding charges', 1, 'SET', 350.0, 'cc', 'manual')))
check('… by hand, but the same name', agrees(line('Customs clearance fee', 1, 'SET', 350.0, 'cc', 'manual')) == 'yes', agrees(line('Customs clearance fee', 1, 'SET', 350.0, 'cc', 'manual')))
check('another price is never among them', agrees(line('Customs clearance', 1, 'SET', 380.0, 'cc')) == '' and agrees(line('Forwarding charges', 1, 'SET', 380.0, 'cc', 'manual')) == '')
check('… nor a fee that is not in the job', agrees(line('Port storage charge', 1, 'LOT', 350.0, '')) == '')
check('… nor one that another invoice charged already', agrees(line('B/L fee', 1, 'BL', 180.0, 'bl'), {'bl': {'over': True}}) == '')
src = (ROOT / 'backend' / 'invoice_verification.py').read_text(encoding='utf-8')
body = src[src.index('def confirm_clean_matches('):]
body = body[:body.index('\ndef ', 10)]
check('the button and the count ask the same function', "fee_agrees(" in body and "!='yes'" in body and "line['agrees']=how" in src)
print(f'1D87: {ok} passed, {bad} failed')
sys.exit(1 if bad else 0)
