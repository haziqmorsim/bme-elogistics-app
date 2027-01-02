"""1D31 · Fixed Prices are gone; one press is one step; two people on the same invoice or job; the line is down."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'backend'))
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(f):
    return open(os.path.join(ROOT, f), encoding='utf-8').read()


srv = read('server.py')
web = os.path.join(ROOT, 'web')
left = [f for f in os.listdir(web) if re.search(r'fixed_price', f)]
check('no Fixed Prices file is left', not left and not os.path.exists(os.path.join(ROOT, 'backend', 'fixed_prices.py')), left)
loads = [f for f in os.listdir(web) if f.endswith(('.js', '.html')) and re.search(r'fixed_price|quotation-fixed-prices', read('web/' + f))]
check('… and no page asks for one', not loads and 'quotation-fixed-prices' not in srv and 'fixed_prices' not in srv, loads)

wb = read('web/quotation_workbench.js')
check('a second press while a step is on its way does nothing', 'if(WF_BUSY)return;WF_BUSY=true;try{return await workflowStep(action)}finally{WF_BUSY=false}' in wb)
check('the server tells nobody twice', "if result.get('again'):return self.respond(200,{**result,'notified':{}})" in srv)
check('what was typed last is kept when the page is refreshed at once', 'if(dirty){clearTimeout(SV.keep);svDraftKeep();e.preventDefault()' in wb)
check('the address follows the job on the page (after Duplicate)', 'function openEditor(d){addressOf(d);' in wb)

import invoice_verification as iv   # noqa: E402
check('an invoice that moved on meanwhile says so in words', issubclass(iv.Moved, ValueError) and iv.MOVED_ON['COO_APPROVED'] == 'This invoice is already approved.'
      and set(iv.MOVED_ON) == {'USER_REVIEW', 'RETURNED_USER', 'MANAGER_REVIEW', 'RETURNED_MANAGER', 'COO_REVIEW', 'WITH_COO', 'COO_APPROVED'})
js = read('web/invoice_verification.js')
check('… and the page is shown as it stands now', "except verification.Moved as exc:return self.respond(409,{'error':str(exc),'moved':True})" in srv
      and srv.index('except verification.Moved') < srv.index('except (ValueError,TypeError,json.JSONDecodeError)', srv.index('except verification.Moved')) and 'if(e.moved&&state.record?.id)await openReview(state.record.id)' in js)
check('no line: words, not "Failed to fetch"', 'No connection to the server. Nothing on this page is lost' in read('web/bm_session.js') and read('web/bm_session.js').count('.catch(down)') == 2)

print(f'V1D31: {P} passed, {F} failed')
sys.exit(1 if F else 0)
