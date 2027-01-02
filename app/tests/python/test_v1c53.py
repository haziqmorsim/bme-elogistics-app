"""1C53 tests: key words read on any invoice (route, payment term, project, container type), the service codes with the
whole invoice in view, the scan as a whole (a term or a project taken from the same upload, marked), the review made
hard to miss (stamp, tags, printed sign-off) and the cloud host's usage (daily keep-alive, gzip kept in memory).
Synthetic data only (made-up companies, places, numbers); nothing here writes to a database."""
import gzip
import json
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


import invoice_scanner as S   # noqa: E402
import scan_keywords as K     # noqa: E402
import fee_codes as F         # noqa: E402
import invoice_memory as M    # noqa: E402
import service_classifier as SC   # noqa: E402
import hosted_transfer as H   # noqa: E402

# ------------------------------------------------------------------ places: what is left after the label
for raw, want in [("' +: PORT KLANG, MALAYSIA", 'PORT KLANG, MALAYSIA'),
                  ('SIBU, SARAWAK HBLKO xxqqrr', 'SIBU, SARAWAK'),
                  ('EXAMPLETOWN HeL NO ABC0012345', 'EXAMPLETOWN'),
                  ('LAHAD DATU, SABAH ew 3', 'LAHAD DATU, SABAH'),
                  ('PUERTO EJEMPLO: HBLNO', 'PUERTO EJEMPLO'),
                  ('+: PORT KLANG €TD : 28-SEP-26', 'PORT KLANG'),
                  ('“KOBE', 'KOBE'), ('JAKARTA/', 'JAKARTA'),
                  ('09-May-2026', ''), ('Contents :', ''), ('12/05/2026', '')]:
    check('clean place: %r' % raw, S.clean_place(raw) == want, S.clean_place(raw))

lines = ['EXAMPLE FORWARDING SDN BHD', 'P.O.LIP.0.D 1 PORT KLANG, MALAYSIA/ JAKARTA, ETD POL - ETA POD: 01/01',
         'FINAL DESTINATION : JAKARTA OBLNO +: ABCD1234567']
r = S.route_fields(lines)
check('POL/POD printed together (as scanned)', r['origin'].startswith('PORT KLANG') and r['dest'].startswith('JAKARTA'), r)
r = S.route_fields(['P.O.LOADING PORT KELANG', 'P.O.DISCHARGE PORT KELANG OBLNO', 'FINAL DESTINATION EXAMPLE BAY HBL NO XX123'])
check('FINAL DESTINATION wins over the port of discharge', r['dest'] == 'EXAMPLE BAY', r)
r = S.route_fields(['Origin: Destination > Contents :', 'PORT KLANG, MALAYSIA ‘SANDAKAN, SABAH EXAMPLE PARTS'])
check('table layout: labels on one line, places on the next', (r['origin'], r['dest']) == ('PORT KLANG, MALAYSIA', 'SANDAKAN, SABAH'), r)
r = S.route_fields(['Voyage Survey.', 'Place of Survey : Example Jetty, Port Klang, Malaysia.'])
check('place of survey as the destination when no route is printed', 'Port Klang' in r['dest'] or 'PORT KLANG' in r['dest'], r)
check('detect_shipping_context uses the route reader', S.detect_shipping_context(['POL/POD : PORT KLANG, MALAYSIA / JAKARTA M3/WT : 1'])['dest'] == 'JAKARTA')

for text, want in [('20FT SUBANG JAYA TO EXAMPLE CITY', ('SUBANG JAYA', 'EXAMPLE CITY')),
                   (', SUBANG JAYA TO EXAMPLE TOWN, JOHOR . TOTAL SERVICE TAX: MYR 1.00', ('SUBANG JAYA', 'EXAMPLE TOWN, JOHOR')),
                   ('TRANSPORT FOR 3 TON TRUCK FROM EXAMPLECO , SUBANG JAYA TO EXAMPLE TOWN, JOHOR .', ('EXAMPLECO , SUBANG JAYA', 'EXAMPLE TOWN, JOHOR')),
                   ('Subang TO Exampleville Date : 01/01/2026 1 RM 100.00', ('Subang', 'Exampleville')),
                   ('BEING ALL IN CHARGES EX. PORT KLANG TO EXAMPLE JETTY', ('PORT KLANG', 'EXAMPLE JETTY')),
                   ('PREMIUM SUBJECT TO SERVICE TAX', None), ('ALL IN DOOR TO DOOR CHARGES', None),
                   ('CRANE HIRE 25TONS TO LOAD CARGO ONTO LOWBED', None)]:
    check('route in a fee / remark: %r' % text, S.route_from_text(text) == want, S.route_from_text(text))
check('two places with their state', S.place_pairs('PENANG, MALAYSIA KUCHING, SARAWAK EXAMPLE PARTS') == ['PENANG, MALAYSIA', 'KUCHING, SARAWAK'])

# ------------------------------------------------------------------ payment terms
for text, want in [('Invoice No : X1\nTERMS 30 DAYS', '30 DAYS'), ('Tenns : 30 DAYS', '30 DAYS'),
                   ('TERMS ~ CASH', 'CASH'), ('Terms + 30 days', '30 days'), ('CREDIT TERM : 60 DAYS', '60 DAYS'),
                   ('TERMS : $0 DAYS', '30 DAYS'), ('TERMS : SODAYS', '30 DAYS'), ("TERMS so desl", '30 DAYS'),
                   ('Document Date Terms! Due Date +\nEXAMPLE ROAD 01-Jan-2026 C.0,D. 01-Jan-2026', 'C.O.D.'),
                   ('All transactions follow our Standard Trading Terms and Conditions', '')]:
    got = S.extract_invoice_terms(text)['invoiceTerms']
    check('terms: %r' % text[:40], got == want, got)
check('usual terms', S.usual_term('30 DAYS') and S.usual_term('C.O.D.') and not S.usual_term('80 DAYS') and not S.usual_term(''))

# ------------------------------------------------------------------ project number printed in the header
ctx = S.detect_shipping_context(['NOTIFY PARTY PROJECT NO JL2601-001/LE0101-001', 'SOMETHING', 'PB1234', 'DATE 01/01/2026'])
check('a project number alone on its line beats the forwarder\'s job file', ctx['shipment'] == 'PB1234' and ctx.get('supplierJobRef') == 'JL2601-001/LE0101-001', ctx)
ctx = S.detect_shipping_context(["Job : FCL Fumigation - MPO111T/ MPO222T/ MP0333", 'Cont no. : ABCU1234567'])
check('several projects on the job line: the first one', ctx['shipment'] == 'MP0111T', ctx)
ctx = S.detect_shipping_context(['PROJECT NO : P099-1234', 'Remark PB1234 extra certificate'])
check('a project number already read is kept', ctx['shipment'] == 'P099-1234', ctx)
check("forwarder's job no. is not matched to a project by its year-month digits",
      M.labelled_projects(['NOTIFY PARTY PROJECT NO JL2601-077/.£0101-1001'], ['DO2601', 'MP0123']) == [])
check('a known project by its digits still works', M.labelled_projects(['PROJECT NO 20123'], ['TO0123', 'MP0456']) == ['TO0123'])

# ------------------------------------------------------------------ container types, numbers, places
def doc(fees, **kw):
    d = {'fees': [{'description': x[0], 'code': x[1], 'netRM': 10.0} if isinstance(x, tuple) else {'description': x, 'code': '', 'netRM': 10.0} for x in fees]}
    d.update(kw)
    return d


check("12X40' & 1X20' → 40FT", K.main_type(doc(["FCL Fumigation - PB1234 - 12X40' & 1X20'"])) == '40FT')
check("40'HC as scanned (40'1HO, 40HG)", K.main_type(doc(["HAULAGE CHARGES ON 40'1HO", 'DEPOTGATECHARGESON40HG'])) == '40HC')
check('flat rack', K.main_type(doc(['OCEAN FREIGHT -40FLAT RACK', 'THC-40FLAT RACK'])) == '40FR')
check("20'GP", K.main_type(doc(["HAULAGE CHARGES ON 20'GP"])) == '20GP')
check('LCL / FCL when no size is printed', K.main_type(doc(['Ocean Freight - LCL'])) == 'LCL' and K.main_type(doc(['Ocean Freight - FCL'])) == 'FCL')
check('ISO check digit', K.check_digit_ok('CSQU3054383') and not K.check_digit_ok('CSQU3054384'))
check('container numbers: letters for digits only with a fitting check digit', K.container_numbers(['CSQU3O54383 CSQU3054384X']) == ['CSQU3054383'], K.container_numbers(['CSQU3O54383']))
check('same containers on two invoices (one digit apart counts)', K.shared({'ABCU1234567', 'ABCU7654321'}, {'ABCU1234568', 'ABCU7654321'}) == 2)
check('known place misread by one letter', K.fix_place('MIRT, SARAWAK, MALAYSIA') == 'MIRI, SARAWAK, MALAYSIA')
check('two-word places and names without their state are left alone', K.fix_place('LAHAD DATU, SABAH') == 'LAHAD DATU, SABAH'
      and K.fix_place('KOBE') == 'KOBE' and K.fix_place('MIRT') == 'MIRT')
check('in Malaysia (town, state) / abroad', K.in_malaysia('NILAI') and K.in_malaysia('MIRI, SARAWAK') and not K.in_malaysia('JAKARTA') and not K.in_malaysia('KOBE'))

# ------------------------------------------------------------------ the scan as a whole
scan = {'invoices': [
    {'invoiceRef': 'EX-1', 'supplierShort': 'EXAMPLE CO', 'invoiceTerms': '30 DAYS', 'shipment': 'PB1234',
     'fees': [{'description': 'FUMIGATION CSQU3054383, ABCU1234567', 'code': '03C', 'netRM': 1.0}]},
    {'invoiceRef': 'EX-2', 'supplierShort': 'EXAMPLE CO', 'invoiceTerms': '', 'shipment': '',
     'printedRefs': ['CONTAINER CSQU3054383-40HC, ABCU1234567-40HC'], 'fees': [{'description': 'OCEAN FREIGHT', 'code': '05A', 'netRM': 1.0}]},
    {'invoiceRef': 'EX-3', 'supplierShort': 'ROAD CO', 'invoiceTerms': '', 'origin': '', 'dest': '',
     'fees': [{'description': 'Land transport · Subang → Nilai', 'code': '02B', 'netRM': 1.0},
              {'description': 'Land transport · Subang → Rawang', 'code': '02B', 'netRM': 1.0},
              {'description': 'Land transport · Subang → Nilai', 'code': '02B', 'netRM': 1.0}]}]}
K.apply(scan)
a, b, c = scan['invoices']
check('a term not readable: the supplier\'s other invoices of the upload, marked', b['invoiceTerms'] == '30 DAYS' and b.get('invoiceTermInferred') and any('check the PDF' in w for w in b.get('warnings', [])), b)
check('project from the same containers on another invoice of the upload, marked', b['shipment'] == 'PB1234' and 'same containers' in b.get('projectSource', ''), b)
check('container type on the invoice', b.get('containerType') == '40HC' and b['container'].startswith('40HC'), b.get('container'))
check('trucking bill: the most common trip end is the destination, TRUCK', c['dest'] == 'NILAI' and 'TRUCK' in c.get('container', ''), c)
check('a single invoice of a supplier gets no term from elsewhere', not c.get('invoiceTerms'))

# ------------------------------------------------------------------ service codes with the whole invoice in view
d = doc([('OCEAN FREIGHT', '05A'), ('TERMINAL HANDLING CHARGES', '04B'), ('EDIFSE', '02G'), ('DOCUMENTATION FEE', '04A'),
         ('5 OEPOTGATECHARGESON4GHC', '02G'), ('HAULAGE CHARGES ON 20GP', '02G'), ('TRANSPORTATION CHARGES ON 2', '02G'),
         ('TERMINAL HANDLING CHARGES', '04B'), ('DOCUMENTATION FEE', '04A'), ('HAULAGE CHARGES ON', '02G'), ('FORWARDING CHARGES', '04C')],
        origin='PORT KLANG', dest='SIBU, SARAWAK', _ctx=['ESTINATION CHARGES: 7 ?'])
F.refine_doc(d)
codes = [f['code'] for f in d['fees']]
check('origin part: THC 04B, EDI as scanned 04A, depot gate as scanned 04D, haulage 02D',
      codes[1:7] == ['04B', '04A', '04A', '04D', '02D', '02D'], codes)
check('the heading (scanned "ESTINATION CHARGES") + a charge printed again: destination 06B / 06A / 07D / 06C',
      codes[7:] == ['06B', '06A', '07D', '06C'], codes)
check('every change keeps the first code and says why', all(f.get('codeBefore') is not None and f.get('reason', '').startswith('set from the whole invoice') for f in d['fees'] if f.get('codeRefined')))
d = doc([('DOCUMENTATION', '04A'), ('EX AMINATION', '04A'), ('TERMINAL HANDLING CHARGE', '04B'), ('MRPORT FEE L', '04A'),
         ('FOZ FEE', '04A'), ('DISBURSEMENT FEE DOCUME TATION', '04C')], origin='SHANGHAI', dest='KUALA LUMPUR INTERNATIONAL AIRPORT')
F.refine_doc(d)
check('import: destination codes (documents 06A, examination 06C, THC 06B, airport 06G)',
      [f['code'] for f in d['fees']] == ['06A', '06C', '06B', '06G', '06G', '06A'], [f['code'] for f in d['fees']])
d = doc([('TRANSPORTATION CHARGES BY TRAILER EX EXAMPLECO TO EXAMPLESITE', '02G'),
         ('TRANSPORTATION CHARGES BY TRAILER EX EXAMPLECO TO EXAMPLESITE (D/O NO : A12345)', '02G'), ('FUEL SURCHARGE', '05B')],
        origin='SUBANG JAYA', dest='NILAI')
F.refine_doc(d)
check('road job: trips 02B (a D/O number is not an arrival charge), fuel surcharge 02H',
      [f['code'] for f in d['fees']] == ['02B', '02B', '02H'], [f['code'] for f in d['fees']])
d = doc([('LASHING SURVEY', '01A'), ('15 LEMBAGAPELABUHAN KLANG', '04A'), ('DG SURCHARGE', '04E'), ('SEAL CHARGES', '04A'),
         ('CMC CHARGES', '05B'), ('BEING ALL IN DOOR TO DOOR CHARGES', '04A'), ('OOG SURCHARGE', '04A'), ('iss', '05A')],
        origin='PORT KLANG', dest='JAKARTA')
F.refine_doc(d)
check('survey 04E, port authority on a DG shipment 04E, seal / CMC 04D, door-to-door package 05D, OOG / LSS 05B',
      [f['code'] for f in d['fees']] == ['04E', '04E', '04E', '04D', '04D', '05D', '05B', '05B'], [f['code'] for f in d['fees']])
d = doc([('TRANSPORTATION CHARGES', '02G')], origin='PORT KLANG', dest='EXAMPLE BAY', _ctx=['From Example Rawang te Example warehouse'])
F.refine_doc(d)
check('between warehouses (printed route) 02F', d['fees'][0]['code'] == '02F', d['fees'])
d = doc([('THC', '04B')], origin='PORT KLANG', dest='JAKARTA')
d['fees'][0]['confirmed'] = True
d['fees'][0]['code'] = '06B'
F.refine_doc(d)
check('a code a person confirmed is never changed', d['fees'][0]['code'] == '06B')
check('directions', F.direction({'origin': 'PORT KLANG', 'dest': 'JAKARTA', 'fees': []}) == 'export'
      and F.direction({'origin': 'KOBE', 'dest': 'PORT KLANG', 'fees': []}) == 'import'
      and F.direction({'origin': 'PORT KLANG', 'dest': 'MIRI', 'fees': [{'description': 'OCEAN FREIGHT'}]}) == 'domestic'
      and F.direction({'origin': 'SUBANG JAYA', 'dest': 'NILAI', 'fees': [{'description': 'TRANSPORT'}]}) == 'road')
check('every code the pass sets exists in the journey list', all(c in F.NAMES for c in ('02B', '02D', '02F', '02H', '03E', '04A', '04B', '04C', '04D', '04E', '04F', '04G', '05A', '05B', '05D', '06A', '06B', '06C', '06D', '06E', '06F', '06G', '07D', '07E', '01B')))
got = SC.classify('Qwz zzq', 'export', ['04A', '02G', '02G', '04A'])[0]
check('a fee with no known words: a tie goes to the code seen first (the same on every scan)', got == '04A', got)
check('destination heading never gives a code that does not exist (07F)', '07F' not in SC.TO_DEST.values() and SC.TO_DEST['02H'] == '07D')

# ------------------------------------------------------------------ wired into the scan, and nothing extra sent back
srv = (ROOT / 'server.py').read_text(encoding='utf-8')
body = srv[srv.index('def remember_scan'):srv.index('def unified_journey_records')]
check('the scan runs the whole-upload pass, then the codes', body.index('scan_keywords.apply') < body.index('fee_codes.refine') and body.index('service_classifier.fill') < body.index('scan_keywords.apply'))
check('the context lines are dropped before the answer', "d.pop('_ctx',None)" in body)
check('the batch merge carries the context lines', "doc['_ctx']" in (ROOT / 'backend' / 'v46_batch_ocr.py').read_text(encoding='utf-8'))

# ------------------------------------------------------------------ the cloud host: keep-alive and gzip memory
vj = json.loads((ROOT.parent / 'vercel.json').read_text(encoding='utf-8'))
check('daily keep-alive call (Hobby allows once a day)', any(c['path'] == '/api/keepalive' and re.fullmatch(r'\d+ \d+ \* \* \*', c['schedule']) for c in vj.get('crons', [])), vj)
check('the app copy of vercel.json has the same daily call', json.loads((ROOT / 'vercel.json').read_text(encoding='utf-8')).get('crons') == vj.get('crons'))
ka = srv[srv.index("if url=='/api/keepalive':"):srv.index("if url=='/api/health':")]
check('keep-alive: only the host\'s scheduled call (CRON_SECRET when set), one tiny write',
      'CRON_SECRET' in ka and 'compare_digest' in ka and "startswith('vercel-cron/')" in ka and 'bm_heartbeat' in ka and "'/api/keepalive'" in srv[srv.index('def _auth_gate'):srv.index('def _auth_gate') + 900])
blob = ('console.log("example");\n' * 4000).encode()
raw = b'HTTP/1.1 200 OK\r\nContent-Type: application/javascript\r\nContent-Length: %d\r\n\r\n' % len(blob) + blob
one, two = H.shrink(raw, 'gzip'), H.shrink(raw, 'gzip')
check('gzip kept in memory: same answer, unpacks to the file', one == two and gzip.decompress(one.partition(b'\r\n\r\n')[2]) == blob and len(H._MEMO) >= 1)
check('small answers are not kept', H.shrink(b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\n' + b'x' * 9000, 'gzip') and all(len(k) == 28 for k in H._MEMO))

# ------------------------------------------------------------------ the review: hard to miss
qh, qj, vh, vjs = read('quotation_workbench.html'), read('quotation_workbench.js'), read('invoice_verification.html'), read('invoice_verification.js')
check('quotation: the stamp next to the title', 'id="editorReviewSeal"' in qh and "R.seal(doc,{pending:approved" in qj)   # 1D87: once the manager approved it, as in the list
check('quotation list: amber "waiting" tag when it is due', 'BMReview.badge(x,{pending:notReviewed(x)})' in qj)
check('printed quotation: prepared / approved / reviewed', 'bm-print-signoff' in qj and '<b>Reviewed</b>' in qj and '#bmPrintComparison .bm-print-signoff{' in qj)
check('AI Verification: the stamp next to the invoice title (approval card)', '${vxReviewSeal(rec)}' in vjs and 'BMReview.seal(rec,' in vjs)
check('AI Verification: a button of the list shows the approved ones that nobody reviewed yet', "['toreview','Not reviewed yet'," in vjs and "state.ov.stage==='toreview'?vxNotReviewed(m)" in vjs)

print(f'test_v1c53: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
