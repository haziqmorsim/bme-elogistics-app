"""1D21 · The whole system used like a person uses it: "what if …" on every page. The parts of the server: who changed what in the fee
ledger, one supplier under one name, an invoice that is in Journey already, the Excel files that come in and go out, the words of the
messages. Synthetic data only."""
import io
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
        print('FAIL', name, '<-', str(info)[:600])


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


# ── the fee ledger: a change belongs to the person who made it ──────────────────────────────────────────────
import job_numbers as jn          # noqa: E402
import p1_controls as p1          # noqa: E402

led = {'overrides': {'512': {'quotationNumber': 'Q-261203', 'project': 'Q-12', 'invoiceRef': 'J2612-03', 'description': 'J-12 pipe', 'netRM': 10}},
       'history': [{'action': 'X', 'before': {'quotationNumber': 'Q-12'}}]}
shown = jn.tree(led)
check('a job number is shown as J… and goes back into the records as it was kept',
      shown['overrides']['512']['quotationNumber'] == 'J2612-03' and jn.kept(shown) == led, jn.kept(shown))
check('… a supplier\'s own number that looks like one stays', jn.kept({'invoiceRef': 'J-12', 'quotationNumber': 'PO-7'}) == {'invoiceRef': 'J-12', 'quotationNumber': 'PO-7'})
old = {'id': 512, 'code': '02B', 'description': 'Lorry 10T', 'netRM': 650, 'quotationNumber': 'Q-261203', 'updatedBy': 'Sam Example', 'updatedAt': '2026-12-01', 'notes': []}
page = {'id': 512, 'stage': '02', 'service': 'Inland delivery', 'code': '02B', 'description': 'Lorry 10T', 'netRM': 650, 'quotationNumber': 'J2612-03', 'supplierFull': None}
check('a record that a page only sent back is not a change', p1.same_fee(old, page) and p1.audit_changes({'overrides': {'512': old}}, {'overrides': {'512': page}}) == [])
ev = p1.audit_changes({'overrides': {'512': old, '513': dict(old, id=513)}}, {'overrides': {'512': dict(page, netRM=700), '513': dict(page, id=513)}}, actor={'displayName': 'Mira Example', 'id': 2})
check('… and a changed amount is one, of that fee alone', [(e['recordId'], e['changeType'], e['actor']) for e in ev] == [('512', 'EDIT', 'Mira Example')], ev)
check('… a fee that is new or taken away too', [e['changeType'] for e in p1.audit_changes({'overrides': {'1': old}}, {'overrides': {'2': page}, 'archived': {'1': old}})] == ['DELETE', 'CREATE', 'CREATE'])
first = p1.audit_changes({'overrides': {}}, {'overrides': {'900': dict(page, id=900, netRM=700)}}, was={'900': dict(old, id=900)})
check('the first change of a fee of the first ledger or an Excel import is a change, with what it was — not "Created / Imported"',
      [(e['changeType'], e['before']['netRM'], e['after']['netRM']) for e in first] == [('EDIT', 650, 700)], first)
check('… a fee typed in by hand is a new one', [e['changeType'] for e in p1.audit_changes({'overrides': {}}, {'overrides': {'900': page}}, was={'901': old})] == ['CREATE'])
check('… and bringing an archived one back stays that', [e['changeType'] for e in p1.audit_changes({'archived': {'900': old}}, {'overrides': {'900': page}}, was={'900': old})] == ['CREATE', 'DELETE'])
srv = read('server.py')
check('… the person who changes it is not written down as its maker', "str(record_id) not in was else 'Legacy record (not recorded)'" in srv and 'actor=actor,was=was)' in srv)
view = srv[srv.index("url in ('/api/quotation-board/export-excel'"):]
check('an account that may only look gets the Excel of a job, earlier jobs and two packing lists side by side (nothing is saved)',
      all(u in view[:320] for u in ('/api/quotation-trips/similar', '/packing-list/compare', '/packing-list/insight', "level='view'")))
check('the server keeps the stamps of a record nobody touched, and one event is one event',
      'if same_fee(prior,item):' in srv and 'data=job_numbers.kept(json.loads(body.decode(' in srv and 'key=json.dumps(job_numbers.kept(event)' in srv)

# ── one supplier, one name ───────────────────────────────────────────────────────────────────────────────────
import supplier_names as sn       # noqa: E402

rec = [('H2E', 'HAULIER TWO EXAMPLE SDN BHD')] * 3 + [('Forwarder One', 'Forwarder One Example (M) Sdn Bhd'), ('', ''), (None, None)]
check('an invoice brings the name the records use for that company', sn.as_recorded('Haulier Two Example', rec) == 'H2E' and sn.as_recorded('Haulier Two Example Sdn. Bhd.', rec) == 'H2E')
check('… by the name printed on the invoice when a short one was typed', sn.as_recorded('HTE', rec, 'Haulier Two Example Sdn Bhd') == 'H2E')
check('… never one that only looks alike', sn.as_recorded('Haulier Three Example', rec) == 'Haulier Three Example' and sn.as_recorded('Haulier Two', rec) == 'Haulier Two')
check('… a name that is used stays, an unknown one too', sn.as_recorded('Forwarder One', rec) == 'Forwarder One' and sn.as_recorded('New Co', []) == 'New Co' and sn.as_recorded('', rec) == '')

import assistant_costs as ac      # noqa: E402

book = [{'supplier': s, 'supplierFull': f} for s, f in (('Haulier 07 Example', ''), ('Haulier 39 Example', ''), ('H2E', 'Haulier Two Example Sdn Bhd'), ('Meridian', 'Meridian Example Logistics'))]
who = lambda q: sorted(s for s, _ in ac._suppliers(q, None, book))    # noqa: E731
check('Ollie: a supplier named in full is that one', who('how much did we pay Haulier 07 Example?') == ['Haulier 07 Example'], who('how much did we pay Haulier 07 Example?'))
check('… two of them, one by its first word', who('compare Haulier 39 Example and meridian') == ['Haulier 39 Example', 'Meridian'], who('compare Haulier 39 Example and meridian'))
check('… only "haulier" is all of them', len(who('how much did we pay haulier')) == 3, who('how much did we pay haulier'))

import datetime                   # noqa: E402

import assistant_local as al      # noqa: E402

_today, al.today = al.today, lambda: datetime.date(2027, 1, 2)
days = lambda q: (lambda s: s and (s[0].isoformat(), s[1].isoformat()))(al._end_span(q))   # noqa: E731
check('Ollie: "which quotations end …" means the days to come: a month without a year is the next one',
      [days(q) for q in ('end this month', 'end in february', 'expire in december', 'ending in march 2028', 'end next month', 'in the next 60 days', 'end last month', 'end soon')]
      == [('2027-01-01', '2027-01-31'), ('2027-02-01', '2027-02-28'), ('2027-12-01', '2027-12-31'), ('2028-03-01', '2028-03-31'), ('2027-02-01', '2027-02-28'), ('2027-01-02', '2027-03-03'), ('2026-12-01', '2026-12-31'), None],
      [days(q) for q in ('end this month', 'end in february', 'expire in december')])
al.today = lambda: datetime.date(2026, 12, 27)
check('… also over the end of the year', days('end next month') == ('2027-01-01', '2027-01-31') and days('end in january') == ('2027-01-01', '2027-01-31') and days('end this month') == ('2026-12-01', '2026-12-31'))
al.today = _today
check('… "expire" is not corrected to "expired"', al.tidy('Which quotations expire soon?') == 'which quotations expire soon?')
check('… a question about jobs or invoices is not one of these', al._q_ending(None, 'which jobs have rates ending', {}, []) is None and al._q_ending(None, 'when does the contract end', {}, []) is None)

import route_side as rs           # noqa: E402

check('a town in capitals or in short is written like the others', [rs.proper(x) for x in ('JOHOR BAHRU', 'johor bahru', 'JB', 'PENANG', 'Port Klang')] == ['Johor Bahru', 'Johor Bahru', 'Johor Bahru', 'Penang', 'Port Klang'],
      [rs.proper(x) for x in ('JOHOR BAHRU', 'johor bahru', 'JB', 'PENANG', 'Port Klang')])
check('… a company and an address stay as they are', rs.proper('EXAMPLE MILL SDN BHD') == 'EXAMPLE MILL SDN BHD' and rs.proper('Lot 7, Jalan Example') == 'Lot 7, Jalan Example' and rs.proper('') == '')

# ── an invoice whose fees are in Journey already ─────────────────────────────────────────────────────────────
import invoice_verification as iv  # noqa: E402


class Conn:
    """just enough of a database: the fees of the first ledger and the Excel rows with this invoice number"""
    def __init__(self, base=(), land=()):
        self.base, self.land, self.rows = base, land, []

    def execute(self, sql, params=()):
        self.rows = list(self.base) if 'baseline_fees' in sql else [('x',)] if 'to_regclass' in sql else [(r,) for r in self.land] if 'land_records' in sql else []
        return self

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


import json                       # noqa: E402

fee = lambda **k: {'invoiceRef': 'INV-EX-004', 'supplier': 'Haulier Two Example', 'netRM': 1500, 'basis': 'ACTUAL', **k}   # noqa: E731
inv = {'invoiceRef': 'inv ex 004', 'supplier': 'Haulier Two Example Sdn Bhd', 'lines': []}
same = iv._same_invoice(Conn(), inv, {'overrides': {'523': fee(), '524': fee(netRM=85.5), '9': fee(invoiceRef='INV-EX-005'), '10': fee(supplier='Forwarder One Example')}})
check('the fees of the invoice are found, whatever way its number is written', [k for k, _ in same] == ['523', '524'], same)
check('… and said in one line', iv._same_invoice_text({'invoiceRef': 'INV-EX-004'}, same) == 'INV-EX-004 is already in Journey: 2 fees, RM 1,585.50.', iv._same_invoice_text({'invoiceRef': 'INV-EX-004'}, same))
check('a fee deleted in Manage Fees does not keep the invoice out', iv._same_invoice(Conn(), inv, {'overrides': {}, 'archived': {'523': fee()}}) == [])
check('… nor one of the first ledger that was deleted', iv._same_invoice(Conn(base=[(77, json.dumps(fee()))]), inv, {'overrides': {}, 'archived': {'77': fee()}}) == [])
check('… one of the first ledger that is there does', [k for k, _ in iv._same_invoice(Conn(base=[(77, json.dumps(fee()))]), inv, {'overrides': {}})] == ['77'])
xl = iv._same_invoice(Conn(land=[json.dumps({'invoice_no': 'INV-EX-004', 'supplier': 'Haulier Two Example', 'invoice_rm': 1300})]), inv, {'overrides': {}})
check('… and so does an Excel import', iv._same_invoice_text(inv, xl) == 'inv ex 004 is already in the Excel import: 1 fee, RM 1,300.00.', xl)
src = read('backend/invoice_verification.py')
check('it is said while the invoice is being checked, not after the approval', "rec['inJourney']=_in_journey(conn,rec)" in src and iv._in_journey(None, {'journeyPosting': {'at': 'x'}}) is None and iv._in_journey(None, {'lines': [{'postedId': 5}]}) is None)
check('places are written like the others when the invoice comes in', src.count('route_side.proper(clean(') >= 3)

# the same quoted fee on another invoice of the job
import datetime                   # noqa: E402


class Two(Conn):
    def execute(self, sql, params=()):
        self.rows = [(json.dumps({'id': 'a', 'invoiceRef': 'INV-1', 'workflowStage': 'COO_APPROVED', 'lines': [{'quoteRowId': 'q1', 'netRM': 3000, 'supportDocuments': [{'sha256': 'pod'}]}]}),)]
        return self


others, billed = iv._billed_before(Two(), {'id': 'b', 'quoteId': 'j', 'supplierId': 's', 'lines': [{'id': 'l1', 'quoteRowId': 'q1', 'netRM': 1500, 'supportDocuments': [{'sha256': 'pod'}]}]}, [{'id': 'q1', 'total': 3000}])
check('another invoice of the job that charges the same quoted fee: together more than quoted', billed['q1']['over'] and billed['q1']['before'] == 3000 and billed['q1']['now'] == 1500 and others[0]['invoiceRef'] == 'INV-1', billed)
check('… the same DO / POD on both is said', billed.get('proof:l1') == ['INV-1'], billed)

# ── Excel files ──────────────────────────────────────────────────────────────────────────────────────────────
import generic_excel as gx        # noqa: E402
import unified_excel as ux        # noqa: E402
import land_analysis as la        # noqa: E402

try:
    import openpyxl
except ImportError:
    openpyxl = None
if openpyxl:
    def book_of(*sheets):
        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        for name, rows in sheets:
            ws = wb.create_sheet(name)
            for r in rows:
                ws.append(r)
        b = io.BytesIO()
        wb.save(b)
        return b.getvalue()
    HEAD = ['Project No', 'Invoice No', 'Supplier', 'Fee Description', 'Quantity', 'UOM', 'Unit Price', 'Amount (RM)', 'Invoice Date', 'From', 'To']
    blob = book_of(('Fees', [HEAD, ['PL3001', 'INV-XL-1', 'Haulier Two Example', 'Lorry 10T to site', 2, 'TRIP', 650, 1300, datetime.datetime(2026, 11, 3), 'Factory', 'Penang']]), ('Notes', [['just a note']]))
    got = la.analyze(blob, 'fees.xlsx') if hasattr(la, 'analyze') else None
    specs = gx.detect(blob)
    ready = {k: (v if v.get('ready') else dict(v, mapping={})) for k, v in specs.items()}
    used = gx.validate(ready)
    check('a workbook with a sheet of notes is read without mapping that sheet', list(used) == ['Fees'], list(used))
    try:
        gx.validate({k: dict(v, mapping={}) for k, v in specs.items()})
        check('… no sheet chosen is said', False)
    except ValueError as e:
        check('… no sheet chosen is said', 'at least one worksheet' in str(e), e)
check('an Excel fee has the name of its service', 'Mapped fee from Excel' not in read('backend/unified_excel.py') and "fee_codes.NAMES.get(code)" in read('backend/unified_excel.py'))
check('a row with an invoice number is an invoiced fee', "(not basis and rec.get('inv" in read('backend/generic_excel.py'))

if openpyxl:
    import quotation_excel_export as qx          # noqa: E402
    import quotation_own_export as own           # noqa: E402
    doc = {'quotationNumber': 'Q-261201', 'meta': {'project': 'PL3001', 'customer': 'Example Mill', 'origin': 'Port Klang', 'destination': 'Penang', 'date': '2026-12-27', 'validFrom': '2026-12-01', 'validUntil': '2027-01-31', 'weight': '12000'},
           'suppliers': [{'id': 's1', 'name': 'Haulier Two Example'}, {'id': 's2', 'name': 'Forwarder One Example'}],
           'sections': [{'id': 'a', 'name': 'Transport', 'rows': [
               {'id': 'r1', 'description': 'Lorry 20T 40ft', 'bids': {'s1': {'rate': '1500', 'qty': '2', 'uom': 'TRIP', 'currency': 'MYR'}, 's2': {'rate': 'TBA', 'qty': '2', 'uom': 'TRIP', 'currency': 'MYR'}}},
               {'id': 'r2', 'description': '=Toll', 'bids': {'s1': {'rate': '85.50', 'qty': '1', 'uom': 'LOT', 'currency': 'MYR'}, 's2': {'rate': '90', 'qty': '1', 'uom': 'LOT', 'currency': 'MYR'}}}]}]}
    raw = qx.make_excel(doc)
    raw = raw.getvalue() if hasattr(raw, 'getvalue') else raw
    wbv, wbf = openpyxl.load_workbook(io.BytesIO(raw)), openpyxl.load_workbook(io.BytesIO(raw))
    ws = wbf.worksheets[0]
    cells = [c.value for r in ws.iter_rows() for c in r if c.value not in (None, '')]
    check('the exported comparison: dates as people write them, how long the prices are valid', '27/12/2026' in cells and '01/12/2026 – 31/01/2027' in cells, [c for c in cells if '/' in str(c)][:8])
    check('… a fee that begins with "=" is no formula, an answer in words is written', "TBA" in cells and not any(str(c).startswith('=Toll') for c in cells), [c for c in cells if 'oll' in str(c)])
    check('… our own file is known when it comes back', own.is_own(wbv.worksheets[0]))
    back = own.read(wbv.worksheets[0], wbf.worksheets[0], 'x.xlsx')
    d = back[0] if back else {}
    d = d.get('quotation') or d
    names = [r.get('description') for s in d.get('sections') or [] for r in s.get('rows') or []]
    check('… its fees come back as they were, without the subtotal and total lines', names == ['Lorry 20T 40ft', '=Toll'], names)
    check('… and its shipment', (d.get('meta') or {}).get('project') == 'PL3001' and (d.get('meta') or {}).get('date') == '2026-12-27', d.get('meta'))

# ── a packing list with NET and GROSS weight side by side, a file that is no photo ───────────────────────────
import packing_photos as pp       # noqa: E402

for bad, what in ((b'just a text file ' * 40, 'a text file'), (b'', 'an empty file')):
    try:
        pp.add_photo('11111111-2222-4333-8444-555555555555', bad, None, 'a.txt', '', {'id': 1})
        check('%s is not taken as a photo' % what, False)
    except Exception as e:
        check('%s is said to be no photo, not to be too big' % what, 'This file is not a photo.' in str(e), repr(e))
check('… nor for a delivery', 'This file is not a photo or a PDF' in read('backend/deliveries.py') and "if isinstance(blob, (bytes, bytearray)) and len(blob) > MAX_FILE" in read('backend/deliveries.py'))

import deliveries as dl           # noqa: E402

check('the history of a delivery keeps the time and the one it replaced', dl._was('2026-12-27T14:00', '2026-12-27T14:30') == ' 27 Dec 2026, 14:30 (was 27 Dec 2026, 14:00)' and dl._was('', '2026-12-27T14:30') == ' 27 Dec 2026, 14:30', dl._was('2026-12-27T14:00', '2026-12-27T14:30'))

# ── the words of the messages ────────────────────────────────────────────────────────────────────────────────
import workflow_notify as wn      # noqa: E402

check('a notice says where an invoice or a job is, not its code', wn.STEP['verification']['COO_REVIEW'] == 'With the manager' and wn.STEP['verification']['COO_APPROVED'] == 'Approved' and wn.STEP['quotation']['Finalized'] == 'Approved and locked')
acc = read('backend/access_control.py')
check('an account that is switched off is said to be switched off, and how long to wait after wrong passwords', 'This account is switched off.' in acc and 'Try again in %d minute%s, or use “Forgot password?”.' in acc)
qb = read('backend/quotation_board.py')
check('a job is called a job', 'Quotation not found' not in qb and 'This job no longer exists — it may have been deleted' in qb and 'An invoice check in AI Verification belongs to this job' in qb)
check('a page that may not be opened is said in words with a way back', 'def _no_page(' in srv and 'You cannot open this page' in srv)
ch = read('backend/cost_history.py')
check('the note under the past prices is plain', 'Aggregate price and variance' not in ch and 'Check the route, the lorry and the unit before you compare.' in ch)

# ── Ollie ────────────────────────────────────────────────────────────────────────────────────────────────────
al = read('backend/assistant_local.py')
check('"what is waiting for me" and an invoice by its number are answered', '_FOR_ME' in al and '_named_invoice' in al and 'workflow_notify.list_for(' in al)
TOWNS = ['Johor Bahru', 'Penang', 'Port Klang']
check('"jb to penang" with or without "from" is a route', [ac._route(q, TOWNS)[:2] for q in ('lorry from jb to penang price', 'lorry jb to penang price')] == [('johor bahru', 'penang')] * 2,
      [ac._route(q, TOWNS) for q in ('lorry from jb to penang price', 'lorry jb to penang price')])

# ── the price typed in the box of the unit ──
import fixed_prices as fpx        # noqa: E402
import quote_records as qrx       # noqa: E402


def said(f):
    try:
        return f()
    except ValueError as e:
        return str(e)


price = lambda u: said(lambda: fpx.clean_price({'supplier': 'Example Co', 'name': 'Seal fee', 'rate': '5', 'unit': u})['unit'])   # noqa: E731
check('Fixed prices: "1,250.50" is no unit, "40" is a 40ft container, "%" stays', [price('40'), price('%'), price('trips')] == ['40FT', '%', 'TRIP'] and 'per what' in price('1,250.50'), [price(u) for u in ('40', '%', 'trips', '1,250.50')])
line = lambda u: said(lambda: qrx._lines([{'type': 'Handling', 'rate': 5, 'uom': u}])[0]['uom'])   # noqa: E731
check('Quote records: the same, and the fee is named', [line('trip'), line(''), line('W/M'), line('40HC')] == ['TRIP', 'TRIP', 'W/M', '40HC'] and line('1250').startswith('"Handling" is per what?'), line('1250'))

# ── before 8 in the morning it is still yesterday in UTC, where the cloud server runs ──
check('what is kept at 07:20 in Malaysia is of that day, a plain date stays',
      [jn.my_day(x) for x in ('2026-12-31T23:20:00+00:00', '2026-12-31T23:20:00.5Z', '2026-12-31 15:59:59', '2026-12-31', '', None)] == ['2027-01-01', '2027-01-01', '2026-12-31', '2026-12-31', '', ''])
check('… written the way the pages write it', jn.day_text('2026-12-31T23:20:00Z') == '01/01/2027' and jn.day_text('') == '')
left = [f + ': ' + m.group(0) for f in sorted(os.listdir(os.path.join(ROOT, 'backend'))) if f.endswith('.py') for m in re.finditer(r"now\[:10\]|_now\(\)\[:10\]|At'\)(?: or '')?\)\[:(?:7|10)\]", read('backend/' + f)) if 'my_day(' not in read('backend/' + f)[max(0, m.start() - 40):m.start()]]
check('no list takes the UTC day of a kept time', not left, left)

# ── nothing but the app's own code, in English ───────────────────────────────────────────────────────────────
for f in ('backend/supplier_names.py', 'backend/quotation_own_export.py', 'web/bm_back.js', 'web/bm_session.js'):
    t = read(f)
    check(f + ': no Chinese words, no address of a server', not re.search(r'[\u4e00-\u9fff]', t) and not re.search(r'\b\d{1,3}(?:\.\d{1,3}){3}\b', t))

print('test_v1d21.py: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
