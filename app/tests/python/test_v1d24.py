"""1D24 · Local jobs with their term and CBM; the invoice's fees against the quotation's fees; one unit under its spellings; a part bill.
Synthetic names and prices only."""
import io
import os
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


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


import fee_map      # noqa: E402
import invoice_verification as V      # noqa: E402
import openpyxl      # noqa: E402
import quotation_excel_export as xl      # noqa: E402
import quotation_own_export as own      # noqa: E402

# ── a Local job: term and CBM like Export and Import ──
html, wb = read('web/quotation_workbench.html'), read('web/quotation_workbench.js')
hidden = [x.split('data-meta="')[1].split('"')[0] for x in html.split('<label')[1:] if 'data-for-dir="Other"' in x.split('>')[0]]
check('only the site is left out of a Local job', hidden == ['site'], hidden)
check('asked when the job starts', wb.count('id="qtBTerm"') == 1 and wb.count('id="qtBCbm"') == 1 and "':'<label>Term<input id=\"qtBTerm\"" not in wb)


def job(direction):
    return {'quotationNumber': 'J2612-01', 'meta': {'direction': direction, 'project': 'ZZ-24', 'customer': 'Example Oil Mill', 'pickupCompany': 'Example Fabricator',
            'origin': 'Johor Bahru', 'destination': 'Penang', 'deliveryDate': '2026-12-30', 'term': 'Door to door', 'cbm': '18.5', 'weight': '12000', 'trips': '2',
            'lorry': '20T 40ft', 'date': '2026-12-28', 'cargo': 'Steel'},
            'suppliers': [{'id': 'a', 'name': 'Haulier One', 'tax': '6', 'taxBasis': 'net'}, {'id': 'b', 'name': 'Haulier Two'}],
            'sections': [{'id': 's', 'name': 'Lorry', 'rows': [{'id': 'r', 'name': 'Transportation 20T 40ft', 'bids': {
                'a': {'rate': '1850', 'qty': '2', 'uom': 'TRIP', 'fx': '1'}, 'b': {'rate': '1900', 'qty': '2', 'uom': 'TRIP', 'fx': '1'}}}]}]}


def sheet(d, **k):
    b = xl.make_excel(d)
    return openpyxl.load_workbook(io.BytesIO(b if isinstance(b, bytes) else b.getvalue()), **k).active


ws = sheet(job('Local'))
cells = {str(ws.cell(r, c).value): ws.cell(r, c + (1 if c == 1 else 2)).value for r in range(3, 11) for c in (1, 6)}
check('the Excel of a Local job has both', cells.get('Term') == 'Door to door' and cells.get('CBM / m³') == 18.5 and cells.get('Lorry') == '20T 40ft'
      and cells.get('Delivery date') == '30/12/2026', cells)
check('its table starts one row lower, nothing is written over', ws['A11'].value == 'FEE DESCRIPTION' and ws.freeze_panes == 'F13' and ws['A14'].value == 'Transportation 20T 40ft', ws['A14'].value)
m = own.read(sheet(job('Local'), data_only=True), ws, 'a.xlsx')[0]['meta']
check('… and comes back whole', m['direction'] == 'Local' and m['term'] == 'Door to door' and m['cbm'] == '18.5' and m['deliveryDate'] == '2026-12-30', m)
ws = sheet(job('Export'))
check('Export as before', ws['A10'].value == 'FEE DESCRIPTION' and ws.freeze_panes == 'F12' and ws['A8'].value == 'Term')

# ── the same fee under two names ──
PAIRS = '''Ocean freight 40HC|OCEAN FREIGHT 3 X 40'HC
Haulage 40HC Subang to Port Klang|CONTAINER HAULAGE 40'
Haulage 20ft|HAULAGE CHARGES 20'
W'hse handling charges|WAREHOUSE HANDLING FEE
Administrative fee|ADMIN CHARGES
Air freight|A/F CHARGES
Lift on / lift off|LIFT ON/OFF CHARGES
Storage charges (if incur)|STORAGE
Customs clearance|IMPORT CUSTOMS CLEARANCE
Permit fee|PERMIT APPLICATION
Attendance fee|ATTENDANCE TO CUSTOMS EXAMINATION
Security surcharge|SSC
AWB fee|AIRWAY BILL FEE
Unloading at site|DISCHARGING CHARGES
Extra drop|ADDITIONAL DROP POINT
Waiting time|DETENTION OF LORRY
Barge charter|BARGE HIRE
Mobilisation of crane|CRANE MOBILIZATION
AMS fee|ADVANCE MANIFEST SURCHARGE (AMS)
Certificate of origin|C.O. CERTIFICATE OF ORIGIN FEE
ISPS|PORT SECURITY CHARGE
Transportation — 10T 24ft|10 TON LORRY JOHOR BAHRU - PENANG
Transportation — 20T 40ft|40' TRAILER 20 TON JOHOR BAHRU TO PENANG
Lorry 20T 40ft Subang to Penang|TRAILER 20 TON'''.split('\n')
low = [(p, V.match_score(*p.split('|'))) for p in PAIRS if V.match_score(*p.split('|')) < .7]
check('two names of one fee pair', not low, low)
APART = '''Loading at jetty|DISCHARGING CHARGES
Haulage 20ft|HAULAGE 40'
Transportation — 10T 24ft|LORRY 20 TON
Storage charges|WAREHOUSE HANDLING
Mobilisation of crane|CRANE DEMOBILIZATION
B/L fee|D/O FEE
LSS|LSF
Container detention|DETENTION OF LORRY
Handling charges|ADMIN FEE'''.split('\n')
high = [(p, V.match_score(*p.split('|'))) for p in APART if V.match_score(*p.split('|')) >= .7]
check('two fees never pair', not high, high)
check('20 tonnes is no 20 ft container', not fee_map.classify('20 TON TRAILER').containers and fee_map.classify("20' trailer").containers == {'20'})

# ── lorries and containers, units ──
E = V.equipment_conflict
check('what only one side says is no contradiction', not E('Trailer 20T', '20T 40ft') and not E("Haulage 40'", 'Haulage 40HC') and not E('20GP', '20ft') and not E('', '20GP'))
check('another size, another kind', E("Haulage 20'", '40HC') and E('10T', '20T 40ft') and E('40GP', '40HC') and E('20GP', '20GPDG') and E('Transport 20T', 'Transport 40FT'))
U = V.compatible_uom
check('one unit under its spellings', all(U(a, b, 3, 3, 9, 9) for a, b in (('CTR', 'CONTAINER'), ('KGS', 'KG'), ('SHPT', 'Shipment'), ('HRS', 'HOUR'), ('M³', 'CBM'), ('JOB', 'SHIPMENT'), ('TRIPS', 'TRIP'))))
check('two units stay two units', not U('CBM', 'TRIP', 3, 3, 9, 9) and not U('KG', 'CONTAINER', 1, 1, 9, 9) and not U('CTR', 'BL', 1, 1, 5, 9) and U('SET', 'BL', 1, 1, 5, 9))


# ── a whole invoice against its quotation, the prices changed ──
def pairs(quoted, billed):
    doc = {'meta': {}, 'sections': [{'name': '', 'rows': [{'id': str(i), 'name': n, 'bids': {'s': {'rate': str(r), 'qty': str(q), 'uom': u}}} for i, (n, u, q, r) in enumerate(quoted)]}]}
    return V.preview({'fees': [{'description': n, 'uom': u, 'quantity': q, 'unitPrice': r, 'netRM': round(q * r, 2)} for n, u, q, r in billed]}, doc, 's')


Q = [('Ocean freight 40HC', 'CONTAINER', 3, 4200), ('Haulage 40HC Subang to Port Klang', 'CONTAINER', 3, 950), ('THC origin', 'CONTAINER', 3, 585), ('B/L fee', 'BL', 1, 180),
     ('Seal fee', 'CONTAINER', 3, 35), ('LSS', 'CONTAINER', 3, 180), ('LSF', 'CONTAINER', 3, 90), ('Forwarding fee', 'SHIPMENT', 1, 250)]
B = [("OCEAN FREIGHT 3 X 40'HC", 'CTR', 3, 4350), ("CONTAINER HAULAGE - 40'", 'CTR', 3, 990), ('T.H.C.', 'UNIT', 3, 600), ('BILL OF LADING FEE', 'SET', 1, 190),
     ('HIGH SECURITY SEAL', 'PCS', 3, 40), ('LOW SULPHUR SURCHARGE', 'CTR', 3, 200), ('LOW SULPHUR FUEL', 'CTR', 3, 95), ('FORWARDING CHARGES', 'JOB', 1, 260), ('STORAGE CHARGES', 'UNIT', 1, 75)]
got = [x['quoteRowId'] for x in pairs(Q, B)]
check('every quoted fee is found, the extra one stays alone', got == ['0', '1', '2', '3', '4', '5', '6', '7', ''], got)
part = pairs([('Ocean freight 20GP', 'CONTAINER', 10, 2100), ('Haulage 20ft', 'CONTAINER', 10, 700)], [("SEA FREIGHT 20'GP", 'CTR', 3, 2100), ("HAULAGE CHARGES 20'", 'CTR', 3, 700)])
check('3 of 10 containers: the fee is found, the quantity is said, not the unit', [x['quoteRowId'] for x in part] == ['0', '1'] and
      all('QUANTITY_MISMATCH' in x['flags'] and 'UOM_MISMATCH' not in x['flags'] and 'EQUIPMENT_MISMATCH' not in x['flags'] for x in part), [x['flags'] for x in part])
line = lambda d, w: {'description': d, 'netRM': 100, 'quantity': 1, 'uom': 'UNIT', 'ocrWarnings': [w]}
quoted = lambda d, inc=None: {'id': 'q', 'description': d, 'total': 100, 'qty': 1, 'uom': 'UNIT'}
seen = lambda a, w, b: 'OCR_REVIEW_REQUIRED' in V.evaluate_fee(line(a, w), quoted(b))
check('a fee found in the quotation by its name is not called unreadable for having no Journey code', not seen('AIRWAY BILL FEE', 'Unrecognized fee description', 'AWB fee') and
      not seen('MOBILE CRANE 50 TON', 'Confirm crane location and stage', 'Crane 50T'))
check('… another fee of the same amount, or a doubt about the amount, still is', seen('LOLO CHARGES', 'Unrecognized fee description', 'Depot charges') and seen('AWB FEE', 'Amount does not reconcile', 'AWB fee'))
check('one container a trip at the same total', U('CONTAINER', 'TRIP', 2, 2, 1560, 1560) and not U('CONTAINER', 'TRIP', 2, 2, 1600, 1560) and not U('CONTAINER', 'TRIP', 2, 1, 1560, 1560))
# ── a person chooses the fee of the job ──
hand = dict(line('LOLO CHARGES', 'Unrecognized fee description'), quoteRowId='q', matchBasis='manual')
fl = V.evaluate_fee(hand, quoted('Depot charges'))
check('chosen by a person: not "AI is not sure", nor unreadable', 'LOW_CONFIDENCE_QUOTE_MATCH' not in fl and 'OCR_REVIEW_REQUIRED' not in fl and 'UNMATCHED_FEE' not in fl, fl)
check('… a price that differs is still said', 'PRICE_VARIANCE' in V.evaluate_fee(dict(hand, netRM=120), quoted('Depot charges')))
if 'sandbox' in os.environ.get('BOILERMECH_DATABASE_URL', ''):
    import json
    import uuid
    import db_backend as db
    import quotation_board as qb
    with db.connect(V.DB) as c:
        row = c.execute('SELECT id,username,display_name FROM bm_users ORDER BY id LIMIT 1').fetchone()
    A = {'id': row[0], 'username': row[1], 'displayName': row[2], 'role': 'admin'}
    d = {**job('Export'), 'id': str(uuid.uuid4()), 'version': 59}
    d.pop('quotationNumber')
    d['suppliers'] = [dict(x, id=str(uuid.uuid4()), tax='0', sstAmount='0', discount='0') for x in d['suppliers']]
    sid = d['suppliers'][0]['id']
    ids = [str(uuid.uuid4()) for _ in range(3)]
    d['sections'][0]['rows'] = [{'id': i, 'name': n, 'bids': {x['id']: {'rate': r, 'qty': '1', 'uom': 'SET', 'fx': '1'} for x in d['suppliers']}} for i, n, r in zip(ids, ('B/L fee', 'Depot charges', 'Seal fee'), ('180', '95', '35'))]
    qb.save_doc(d, actor=A)
    lines = V.preview({'fees': [{'description': 'BL FEE', 'uom': 'SET', 'quantity': 1, 'netRM': 180.0}, {'description': 'LOLO CHARGES', 'uom': 'UNIT', 'quantity': 1, 'netRM': 110.0}]}, d, sid)
    rid = str(uuid.uuid4())
    rec = {'id': rid, 'quoteId': d['id'], 'supplierId': sid, 'supplier': 'Haulier One', 'invoiceRef': 'INV-T24', 'lines': lines, 'workflowStage': 'USER_REVIEW', 'events': [], 'quoteFeeOptions': V.quote_rows(d, sid)}

    def put(**k):
        with db.connect(V.DB) as c:
            V._table(c)
            c.execute('DELETE FROM bm_invoice_verifications WHERE id=?', (rid,))
            c.execute('INSERT INTO bm_invoice_verifications(id,quote_id,invoice_ref,supplier_id,payload,created_at,updated_at) VALUES(?,?,?,?,?,?,?)', (rid, d['id'], 'INV-T24', sid, json.dumps({**rec, **k}), V.utc(), V.utc()))
            c.commit()

    def says(*a):
        try:
            return V.choose_match(*a) and ''
        except (ValueError, PermissionError, KeyError) as exc:
            return type(exc).__name__ + ' ' + str(exc)
    put()
    check('nothing is guessed for the fee under another name', lines[0]['quoteRowId'] == ids[0] and lines[1]['quoteRowId'] == '', [x['quoteRowId'] for x in lines])
    got = V.choose_match(rid, lines[1]['id'], {'quoteRowId': ids[1]}, A)
    x = got['lines'][1]
    check('chosen: kept with the name, the price difference worked out, the rest as it was', x['quoteRowId'] == ids[1] and x['matchedBy'] and 'PRICE_VARIANCE' in x['flags'] and 'UNMATCHED_FEE' not in x['flags'] and got['lines'][0] == lines[0], x['flags'])
    check('… and in the history', got['events'][-1]['action'] == 'FEE_MATCHED' and got['events'][-1]['after'] == 'Depot charges' and got['events'][-1]['by'], got['events'])
    V.choose_match(rid, lines[1]['id'], {'quoteRowId': ids[1]}, A)
    check('the same choice twice is one line of history', len(V.get_record(rid)['events']) == 1)
    again = V.rematch_review(rid, A)['record']
    check('"match again" keeps it', again['lines'][1]['quoteRowId'] == ids[1] and again['lines'][1]['matchBasis'] == 'manual')
    V.choose_match(rid, lines[0]['id'], {'quoteRowId': ''}, A)
    again = V.rematch_review(rid, A)['record']
    check('"not in the quotation" is a choice too', again['lines'][0]['quoteRowId'] == '' and 'UNMATCHED_FEE' in again['lines'][0]['flags'], again['lines'][0]['flags'])
    check('a fee of another job, no fee, no line', all(says(rid, lines[0]['id'], b, A) for b in ({'quoteRowId': str(uuid.uuid4())}, {}, None)) and says(rid, str(uuid.uuid4()), {'quoteRowId': ''}, A).startswith('KeyError'))
    put(workflowStage='COO_REVIEW')
    check('with the manager it is locked', says(rid, lines[1]['id'], {'quoteRowId': ids[1]}, A).startswith('PermissionError'))
    put()
    check('who only looks cannot', says(rid, lines[1]['id'], {'quoteRowId': ids[1]}, {**A, 'role': 'coo'}).startswith('PermissionError'), says(rid, lines[1]['id'], {'quoteRowId': ids[1]}, {**A, 'role': 'coo'}))
    with db.connect(V.DB) as c:
        c.execute('DELETE FROM bm_invoice_verifications WHERE id=?', (rid,))
        c.commit()
    qb.delete_doc(d['id'], actor=A)
print('v1d24: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
