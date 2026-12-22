"""1D01 · The work order a supplier gets says only what is for the supplier: the office's own remarks (which job, who approved
it, what is left out) stay on the page and are not printed; no "Please state our PO No. …", no "DRAFT — not issued" at the foot;
the terms are printed on their own, not as lines of the item table; the lines above the items say the shipment. And a scanned
packing list whose QTY heading was not read keeps its quantities. Synthetic names, places and numbers only."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
os.environ.setdefault('BM_SERVERLESS', '1')
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:700])


import job_numbers  # noqa: E402
import packing_scan  # noqa: E402
import workorders as W  # noqa: E402
js = (APP / 'web/workorders.js').read_text(encoding='utf-8')

old = {'headNote': 'Example Port → Example Site · as quoted in J2609-06\nREVISION 1 : ADD PAYMENT TERM',
       'notes': 'Based on job J2609-06 (approved by Example Person on 2026-12-18).\nNot in this work order: THC — not applicable; VGM — not applicable\nPAYMENT MILESTONE :\n100% after delivery',
       'lines': [{'description': 'Lorry 10 ton', 'amount': 900}, {'description': 'Less discount (as quoted in J2609-06)', 'amount': -50}],
       'revisions': [{'notes': 'Based on job J2609-06.', 'headNote': 'A → B · as quoted in the job'}]}
new = W.tidy(old)
check('an order made before: the office\'s remarks leave the notes and are kept apart', new['notes'] == 'PAYMENT MILESTONE :\n100% after delivery'
      and new['jobNote'].startswith('Based on job J2609-06') and 'THC — not applicable' in new['jobNote'], new)
check('… our job number leaves the lines and the note above them; what a person typed stays', new['headNote'] == 'Example Port → Example Site\nREVISION 1 : ADD PAYMENT TERM'
      and [l['description'] for l in new['lines']] == ['Lorry 10 ton', 'Less discount'], new)
check('… also in the copies issued before', new['revisions'][0]['notes'] == '' and new['revisions'][0]['headNote'] == 'A → B', new['revisions'])
check('… the stored order itself is not changed by reading it, and a second reading changes nothing', 'Based on job' in old['notes'] and W.tidy(new) == new)
check('a note a person wrote is left alone', W.tidy({'notes': 'Work is based on job card 5', 'headNote': 'Rates as quoted in your e-mail'}) == {'notes': 'Work is based on job card 5', 'headNote': 'Rates as quoted in your e-mail'})
check('above the items: the route, the cargo with its size, the term — only what the job says',
      W.shipment_note({'origin': 'Example Port', 'destination': 'Example Site', 'cargo': 'Steam drum, 1 case', 'cbm': '12.50', 'weight': '4,200', 'term': 'CIF'})
      == 'Example Port → Example Site\nCargo: Steam drum, 1 case · 12.5 CBM · 4,200 KG\nTerm: CIF'
      and W.shipment_note({'origin': 'A', 'destination': 'B', 'cbm': '', 'weight': 'n/a'}) == 'A → B' and W.shipment_note(None) == '',
      W.shipment_note({'origin': 'Example Port', 'destination': 'Example Site', 'cargo': 'Steam drum, 1 case', 'cbm': '12.50', 'weight': '4,200', 'term': 'CIF'}))
check('the list still reads the route from the first line', W._route_of({'headNote': 'Example Port → Example Site\nCargo: X · 2 CBM'}) == {'origin': 'Example Port', 'destination': 'Example Site'})
check('"Please state our PO No. …" (also one saved with an imported Excel) is gone; another note is kept',
      W._STATE_OUR_NO.search('Please state our PO No., WO No. & Project No. in your DO & Invoice') and not W._STATE_OUR_NO.search('Deliver before noon') and 'Please state our PO' not in js)
check('the job number in the office note is shown the new way too', job_numbers.tree({'source': {'kind': 'quotation', 'number': 'Q-5'}, 'jobNote': 'Based on job Q-5.'})['jobNote'] == 'Based on job J-5.')
check('the page keeps the office note, says it is not printed and saves it', 'for the office, not printed' in js and "jobNote:w.jobNote||''" in js)
pr = js[js.index('function printBlocks(w){'):js.index('function printPreview(w){')]
check('the print: no "DRAFT — not issued", no office note; a cancelled or replaced copy still says so', 'not issued' not in pr and 'jobNote' not in pr and 'CANCELLED' in pr and 'SUPERSEDED' in pr)

node = shutil.which('node')
if node:
    fn = js[js.index('function termClauses(text){'):js.index('const termsHtml=')]
    terms = 'BM T&C :-\n1. The Contractor shall :-\n   a. Be careful with the\n      loading/unloading of the part/\n      whole on a back-\n      to-back basis.\n   b. Follow OSHA\n      1994 and the site rules;\n2.The Contractor pays\n   its own fines.\n\nFree text of a person.\nSecond sentence.'
    out = subprocess.run([node, '-e', fn + f'console.log(JSON.stringify(termClauses({json.dumps(terms)})))'], capture_output=True, text=True, encoding='utf-8')
    got = json.loads(out.stdout or '[]')
    check('the terms: the pieces of a clause are one paragraph again, numbers and letters kept, not a word changed',
          [(c['no'], c['t'], c['lv']) for c in got] == [('1.', 'The Contractor shall :-', 1), ('a.', 'Be careful with the loading/unloading of the part/whole on a back-to-back basis.', 2),
                                                       ('b.', 'Follow OSHA 1994 and the site rules;', 2), ('2.', 'The Contractor pays its own fines.', 1), ('', 'Free text of a person.', 0), ('', 'Second sentence.', 0)], out.stdout + out.stderr)

# ── 1D02: a logistics work order, not a purchase order ────────────────────────────────────────────────────────────
svc_wo = {'status': 'Draft', 'source': {'kind': 'quotation', 'number': 'J2609-06', 'supplierId': 'svc:SAMPLE FUMIGATION'},
          'lines': [{'description': 'Fumigation — Fumigation\nWas in the comparison: Sample Fumigation RM 120.00, Other Co RM 125.00', 'itemCode': '227777', 'qty': 1, 'unitPrice': 120, 'amount': 120},
                    {'description': 'Lorry — 10 ton\nloading by forklift', 'itemCode': 'LG-1'}],
          'notes': "Based on job J2609-06 (approved by Example Person on 2026-12-18) — the fumigation for this job, quoted by Sample Fumigation (a work order of its own, apart from the forwarder's).",
          'terms': 'stated under this PO and\nterminate this\n   PO; the T & C stated in this PO shall prevail. PO Box 5'}
z = W.tidy(svc_wo)
check('what the other suppliers quoted never reaches a supplier: it moves to the office note', z['lines'][0]['description'] == 'Fumigation' and 'Other Co RM 125.00' in z['jobNote']
      and 'Other Co' not in json.dumps([z['lines'], z['notes'], z.get('headNote')]) and z['notes'] == '', z)
check('… a line keeps the words a person typed; the purchasing item code goes, another code stays', z['lines'][1]['description'] == 'Lorry — 10 ton\nloading by forklift' and [l['itemCode'] for l in z['lines']] == ['', 'LG-1'], z['lines'])
check('… a draft saved since then, or an issued order, keeps its code', W.tidy({**svc_wo, 'logistics': True})['lines'][0]['itemCode'] == '227777' and W.tidy({**svc_wo, 'status': 'Issued'})['lines'][0]['itemCode'] == '227777')
check('the terms say "this Work Order", an address stays', z['terms'] == 'stated under this Work Order and\nterminate this\n   Work Order; the T & C stated in this Work Order shall prevail. PO Box 5', z['terms'])
check('reading it twice changes nothing more', W.tidy(z) == z)
job = {'id': 'j', 'quotationNumber': 'J2609-06', 'suppliers': [], 'services': [
    {'kind': 'Fumigation', 'name': 'Fumigation', 'supplier': 'Sample Fumigation', 'rate': '120', 'qty': '1', 'uom': 'lot', 'note': 'Was in the comparison: Sample Fumigation RM 120.00, Other Co RM 125.00'},
    {'kind': 'Insurance', 'name': 'Marine cover', 'supplier': 'Sample Fumigation', 'rate': '100', 'qty': '1', 'uom': 'set', 'note': 'All risks'}]}
g = W.service_suppliers(job)
check('a new one from a job: the service once by name, a person\'s note kept, no other prices', g and [l['description'] for l in g[0]['lines']] == ['Fumigation', 'Insurance — Marine cover\nAll risks'], g)
ck = W.job_check({'header': {'currency': 'MYR'}, 'source': {'supplierId': g[0]['id']}, 'lines': [{'description': 'Fumigation', 'qty': 1, 'uom': 'LOT', 'unitPrice': 120, 'amount': 120}, {'description': 'Insurance — Marine cover', 'qty': 1, 'uom': 'SET', 'unitPrice': 90, 'amount': 90}]}, job)
check('the work order of a service supplier is checked against that service (not "no longer in the job")', 'note' not in ck and ck['diff'] == -10 and [x['what'] for x in ck['lines']] == ['changed'], ck)
check('the form and the print: WO No., WO Date, Job No. — no PO, no PR / MR', all(x in js for x in ("['WO No.',w.woNo,'big']", "['WO Date',", "['Job No.',", "'WO Date',{type:'date'}")) and not re.search(r"PO No\.|PO Date|PR ?/ ?MR", js))
check('20 work orders a page; a filter or a search starts at the first page', 'const PAGE=20;' in js and 't.slice((W.page-1)*PAGE,W.page*PAGE)' in js and 'W.pageSig=sig;W.page=1' in js)
check('a cancelled work order can be deleted, one with a signed copy cannot', "if wo.get('status') == 'Cancelled':" in Path(W.__file__).read_text(encoding='utf-8') and 'Delete this cancelled work order' in js)
if node:
    fn = js[js.index('function printCols(w){'):js.index('function printBlocks(w){')]
    out = subprocess.run([node, '-e', fn + "const c=printCols({lines:[{description:'A'}]}),d=printCols({lines:[{description:'A',itemCode:'X',taxCode:'S'}]});console.log(JSON.stringify([c.map(x=>x[0]),c.reduce((a,x)=>a+x[1],0),d.map(x=>x[0]),d.reduce((a,x)=>a+x[1],0)]))"], capture_output=True, text=True, encoding='utf-8')
    got = json.loads(out.stdout or '[[],0,[],0]')
    check('item code, tax code and task no. are printed only when a line has one; the columns fill the page', got[0] == ['no', 'description', 'projectNo', 'uom', 'qty', 'unitPrice', 'amount'] and got[1] == 273 and got[3] == 273 and 'itemCode' in got[2] and 'taxCode' in got[2] and 'taskNo' not in got[2], out.stdout + out.stderr)

# ── a scanned packing list whose QTY heading was not read ─────────────────────────────────────────────────────────
cols = [{2: 'K-1', 3: 'K-2'}, {2: '1', 3: '1'}, {2: 'EXAMPLE DRUM', 3: 'EXAMPLE PLATE'}, {2: 'al', 3: 'S'}, {2: 'PCS', 3: 'SET'}, {2: '100', 3: '200'}]
roles = packing_scan._fill_roles(['pkg', 'no', 'desc', None, 'uom', 'kg'], cols, [(0, 1)] * 4, 1)
check('the one column between the description and the unit is the quantity, even when its figures read badly as words', roles[3] == 'qty', roles)
print(f'v1D01 work order: {P} passed, {F} failed')
sys.exit(1 if F else 0)
