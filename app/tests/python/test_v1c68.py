"""1C68: lump sums broken down (what an ALL IN price covers, split to compare fee by fee) and the work order made when
the quotation is approved. Synthetic data only; the database part runs only on the test database."""
import os
import sys
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:400])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


qi = read('web/quote_inclusions.js')
q = read('web/quotation_workbench.js')
srv = read('server.py')
check('one tool for inclusive prices (no second lump-sum tool)', 'lump-parse' not in srv and 'function openLump' not in q and not (APP / 'backend' / 'lump_sum.py').exists())
check('a covered line shows its share of the inclusive price (≈ from the other suppliers, or the supplier\'s own figure)',
      'function splitOf(bundle,sid,splits,cover)' in qi and "x.className='qi-est'" in qi and 'function plainOthers(row,sid)' in qi)
check('a lump-sum-like price asks "What\'s in it?" (fee text or LS unit)', "a.textContent=ask?'What\\'s in it?'" in qi and 'LS_UOM' in qi)
check('editor: paste what the supplier wrote, its own figure per line, ask it for the breakdown',
      'id="qiPaste"' in qi and "q==='read'" in qi and 'data-own=' in qi and 'bb.splits=sp' in qi and 'function askBreakdown(r,sid)' in qi)
check('like for like: each inclusive price against the same lines of every other supplier', 'function compareHtml()' in qi and 'not like for like' in qi and "host.id='qiCompare'" in qi)
check('a typed name also covers the fee line of that name', 'low.has(String(r.name' in qi)
check('print / export say "Incl. in <fee>"', 'function inclName(b)' in q and "Incl. in '+esc(inclName(b))" in q and "'Incl. in '+inclName(b)" in q)
check('the request for rates asks for the breakdown of an all-in price', 'If you quote an all-in or lump-sum price, please list the charges it includes' in q)
check('approval makes the work order; taking the approval back removes the untouched draft',
      "result['workOrder']=workorders.ensure_from_quotation(" in srv and "workorders.drop_auto_drafts(m.group(1),user)" in srv
      and "wo=workorders.ensure_from_quotation(q,user)" in srv)
check('the work order page says it was made when the quotation was approved (not printed on it)', "w.autoFromApproval&&w.status==='Draft'" in read('web/workorders.js'))
check('quotation: "Create work order" opens the one that exists', "cb.textContent=live?`Open work order ${live.woNo}`" in q or ":live?`Open work order ${live.woNo}`:'Create work order'" in q)
check('fresh files', re.search(r'quote_inclusions\.js\?v=1C(6[89]|[7-9]\d)', read('web/quotation_workbench.html')) and re.search(r"const V='1C(6[89]|[7-9]\d)'", read('web/workorder_view.js')))   # 1C69: newer stamps

if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    import quotation_board as qb
    import workorders as wos
    mgr = {'id': 1, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'mgr@example.test'}
    usr = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    d = {'version': 59, 'meta': {'project': 'PB1234', 'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE TOWN', 'destination': 'EXAMPLE SITE'},
         'suppliers': [{'id': 's1', 'name': 'Example Haulage'}, {'id': 's2', 'name': 'Sample Freight'}],
         'sections': [{'id': 'x', 'name': 'Charges', 'rows': [
             {'id': 'r1', 'name': 'ALL IN (lump sum)', 'bids': {'s1': {'rate': '2000', 'qty': '1', 'uom': 'LS', 'fx': '1', 'includes': ['THC'], 'splits': {'r2': '250'}},
                                                            's2': {'rate': '', 'qty': '', 'uom': '', 'fx': '1', 'notApplicable': True}}},
             {'id': 'r2', 'name': 'THC', 'bids': {'s1': {'rate': '', 'qty': '', 'uom': '', 'fx': '1', 'notApplicable': True, 'includedIn': 'r1'},
                                                 's2': {'rate': '300', 'qty': '1', 'uom': 'CNTR', 'fx': '1'}}},
             {'id': 'r3', 'name': 'Transport', 'bids': {'s1': {'rate': '1500', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}, 's2': {'rate': '1600', 'qty': '1', 'uom': 'TRIP', 'fx': '1'}}}]}]}
    q1 = qb.save_doc(d, actor=usr)
    back = qb.get_doc(q1['id'])
    b = back['sections'][0]['rows'][0]['bids']['s1']
    check('saved: what the price includes, its own figures and the covered line', b.get('includes') == ['THC'] and b.get('splits') == {'r2': '250'}
          and back['sections'][0]['rows'][1]['bids']['s1'].get('includedIn') == 'r1', b)
    lines, left = wos.quote_supplier_lines(back, 's1')
    check('work order lines: the inclusive price says what it covers; the covered line says "included in <fee>" (not an id)',
          any('Including THC' in l['description'] for l in lines) and {'name': 'THC', 'why': 'included in ALL IN (lump sum)'} in left, (lines, left))
    qb.decision_action(q1['id'], 'finalize', supplier_id='s1', actor=mgr)
    r = wos.ensure_from_quotation(qb.get_doc(q1['id']), mgr)
    made = r.get('made') or {}
    check('approved → its work order is made (Draft, the approved supplier)', made.get('woNo') and made.get('status') == 'Draft', r)
    wo = wos.get(made['id']) if made.get('id') else {}
    check('… with the lump sum and the other lines of the approved supplier, marked as made by the approval',
          wo.get('autoFromApproval') is True and 'automatic' not in (wo.get('notes') or '').lower() and (wo.get('source') or {}).get('supplierId') == 's1' and wo.get('header', {}).get('supplier') == 'Example Haulage'
          and sorted(round(float(l['amount']), 2) for l in wo.get('lines') or []) == [1500.0, 2000.0], wo.get('lines'))
    again = wos.ensure_from_quotation(qb.get_doc(q1['id']), mgr)
    check('approved again (or the invoice approved): no second work order', (again.get('existing') or {}).get('id') == made.get('id'), again)
    gone = wos.drop_auto_drafts(q1['id'], mgr)
    check('approval taken back: the untouched automatic draft goes with it', gone == [made.get('woNo')] and not [o for o in wos.list_orders() if o.get('id') == made.get('id')], gone)
    r2 = wos.ensure_from_quotation(qb.get_doc(q1['id']), mgr)
    w2 = wos.get(r2['made']['id'])
    wos.save(dict(w2, header=dict(w2['header'], yourReference='REF-EX-1')), usr)
    check('a draft a person has saved is no longer "made by the approval" — it stays', 'autoFromApproval' not in wos.get(w2['id']) and wos.drop_auto_drafts(q1['id'], mgr) == [])

print('V1C68 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
