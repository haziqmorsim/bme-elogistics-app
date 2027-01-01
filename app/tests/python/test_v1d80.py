"""1D80 · One invoice for several jobs: a haulier's trips of a month. Every fee goes to its own job, one check for each job, and the parts are the
whole invoice; the delivery order that stands in the same PDF is the proof of the trip. Synthetic data only."""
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
        print('FAIL', name, '<-', str(info)[:700])


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


import invoice_parts as ip                # noqa: E402
import invoice_verification as v          # noqa: E402

Z = 'Zeta Transport Example'


def job(n, project, dest, lorry, rate, qty=1, **o):
    return {'id': 'd%d' % n, 'quotationNumber': 'Q-2701%02d' % n, 'project': project, 'projects': [project], 'origin': 'Boilermech, Subang', 'dest': dest, 'finalized': True, 'winner': 's%d' % n, 'updatedAt': '2027-01-%02d' % n,
            'suppliers': [{'id': 's%d' % n, 'name': Z, 'rows': [{'id': 'r%d' % n, 'description': 'Transportation \u2014 ' + lorry, 'rate': float(rate), 'qty': float(qty), 'total': float(rate * qty), 'uom': 'TRIP'}]},
                          {'id': 'x%d' % n, 'name': 'Omega Haulage Works', 'rows': []}], **o}


JOBS = [job(11, 'PB0983', 'Penang', '40ft trailer', 2050), job(12, 'PB0985', 'Kuantan, Pahang', '10T lorry', 1130), job(13, 'PB0986', 'Ipoh, Perak', '5T lorry', 1100), job(14, 'PB0987', 'Melaka', '3T lorry', 700, 2), job(15, 'PB0988', 'Ipoh, Perak', '40ft trailer', 1380)]
row = lambda n, day, do, lorry, to, rm, pj='': {'description': 'Subang to ' + to, 'rawText': '%d %02d/01/2027 DO %s VAA 100%d (%s) %sSubang to %s %s' % (n, day, do, n, lorry, pj + ' ' if pj else '', to, format(rm, ',.2f')), 'netRM': rm, 'quantity': 1, 'uom': 'UNIT', 'page': 1}          # noqa: E731
TRIPS = [row(1, 5, 7001, '40FT', 'Penang', 2050), row(2, 6, 7002, '10T', 'Kuantan', 1130), row(3, 7, 7003, '5T', 'Ipoh', 1100), row(4, 8, 7004, '3T', 'Melaka', 700), row(5, 9, 7005, '3T', 'Melaka', 700), row(6, 11, 7006, '40FT', 'Ipoh', 1450)]
inv = lambda fees, **o: {'supplier': Z.upper(), 'invoiceRef': 'ZTE-3301', 'fees': fees, 'summary': {'netRM': sum(f['netRM'] for f in fees), 'sstRM': round(sum(f['netRM'] for f in fees) * .06, 2), 'grossRM': round(sum(f['netRM'] for f in fees) * 1.06, 2)}, **o}          # noqa: E731
ask = lambda fees, jobs=JOBS, billed=None, links=None: ip.suggest(inv(fees), jobs, billed or {}, links or (lambda i: {}))          # noqa: E731
got = lambda s: [f['job'].split('|')[0] if f['sure'] else '' for f in s['fees']]          # noqa: E731

s = ask(TRIPS)
check('every trip finds its job by the place, the lorry and the price', s['several'] and got(s) == ['d11', 'd12', 'd13', 'd14', 'd14', 'd15'], (s['several'], s['fees']))
check('… two trips to one town: the size of the lorry tells them apart, also at another price', s['fees'][5]['why'] == 'Ipoh, 40FT' and s['fees'][2]['why'] == 'Ipoh, 5T, the agreed price', s['fees'])
twin = JOBS + [job(16, 'PB0989', 'Penang', '40ft trailer', 2050)]
t = ask(TRIPS, twin)
check('two jobs that fit as well: nobody guesses, both stand first in the list', got(t)[0] == '' and t['fees'][0]['order'][:2] == ['d11|s11', 'd16|s16'] or t['fees'][0]['order'][:2] == ['d16|s16', 'd11|s11'], t['fees'][0])
check('… the project number on the line decides', got(ask([row(1, 5, 7001, '40FT', 'Penang', 2050, 'PB0989')] + TRIPS[1:], twin))[0] == 'd16')
check('… and the work order or the D/O on the line', got(ask(TRIPS, twin, links=lambda i: {('d16', 's16'): 'x'} if any('7001' in f['description'] for f in i['fees']) else {}))[0] == 'd16')
b = ask(TRIPS, JOBS, {('d14', 's14', 'r14'): 1})
check('a job takes no more trips than it has', sorted(got(b)[3:5]) == ['', 'd14'], got(b))
check('another project on the line: never the job that only looks like it', got(ask([row(1, 5, 7001, '40FT', 'Penang', 2050, 'PB0988')] + TRIPS[1:]))[0] == 'd15')
check('one job for all of them: nothing changes', not ask(TRIPS[3:5])['several'])
sea = [{'description': 'Ocean freight 40HC', 'netRM': 4900, 'quantity': 2}, {'description': 'THC', 'netRM': 1600, 'quantity': 2}]
check('the invoice of a shipment is no such thing', not ask(sea)['several'] and not ask(sea[:1])['jobs'])
lost = [dict(JOBS[0], winner='x11'), JOBS[1], JOBS[2]]
check('a job that was approved with somebody else is not offered', 'd11' not in [j['quotationId'] for j in ask(TRIPS, lost)['jobs']])
near = JOBS + [dict(job(17, 'PB0990', 'Penang', '40ft trailer', 2050), suppliers=[{'id': 's17', 'name': 'Beta Transport Example', 'rows': []}], winner='s17')]
check('nor the jobs of a company with a name that is only like it', 'd17' not in [j['quotationId'] for j in ask(TRIPS, near)['jobs']])

# ── the parts are the whole ────────────────────────────────────────────────────────────
one = lambda fees, parts, left=(), **o: {'invoice': inv(fees), 'parts': [{'quoteId': 'd%d' % n, 'supplierId': 's%d' % n, 'fees': list(f)} for n, f in parts], 'leftOut': list(left), 'verifiedSourceFeeCount': len(fees), **o}          # noqa: E731
p = ip.plan(one(TRIPS, [(11, [0]), (12, [1]), (13, [2]), (14, [3, 4]), (15, [5])]))
check('each part has its own amount and its own tax', [(x['net'], x['sst']) for x in p['parts']] == [(2050, 123.0), (1130, 67.8), (1100, 66.0), (1400, 84.0), (1450, 87.0)] and round(sum(x['sst'] for x in p['parts']), 2) == p['sst'] == 427.8, [(x['net'], x['sst']) for x in p['parts']])
odd = [dict(TRIPS[0], netRM=333.33), dict(TRIPS[1], netRM=333.33), dict(TRIPS[2], netRM=333.34)]
q = one(odd, [(11, [0]), (12, [1]), (13, [2])])
q['invoice']['summary'] = {'netRM': 1000, 'sstRM': 77.77}
check('a tax that nobody can work out again is shared by the amounts, to the sen', round(sum(x['sst'] for x in ip.plan(q)['parts']), 2) == 77.77, [x['sst'] for x in ip.plan(q)['parts']])
q['invoice']['summary'] = {'netRM': 1000}
check('no tax on the paper: none is made up', [x['sst'] for x in ip.plan(q)['parts']] == [None] * 3)
l = ip.plan(one(TRIPS, [(11, [0]), (12, [1])], [2, 3, 4, 5]))
check('fees without a job are left out, and the rest stays what it is', l['left'] == [2, 3, 4, 5] and [x['net'] for x in l['parts']] == [2050, 1130] and l['net'] == 7130)


def refused(d, words):
    try:
        ip.plan(d)
    except ValueError as exc:
        return words in str(exc)
    return False


bad = one(TRIPS, [(11, [0, 1, 2]), (12, [3, 4, 5])])
bad['invoice']['summary']['netRM'] = 7000
check('the fees have to add up to the invoice first', refused(bad, 'add up to RM 7,130.00, the invoice says RM 7,000.00'))
check('… with the amount corrected while reading, they do', ip.plan({**bad, 'corrected': {'0': 1920}})['parts'][0]['net'] == 4150)
check('every fee once: none forgotten, none twice', refused(one(TRIPS, [(11, [0, 1]), (12, [3, 4, 5])]), 'Every fee needs one job') and refused(one(TRIPS, [(11, [0, 1, 2]), (12, [2, 3, 4, 5])]), 'Every fee needs one job') and refused(one(TRIPS, [(11, [0, 1, 2]), (12, [3, 4, True])]), 'Every fee needs one job'))
check('the same job twice, or one job alone, is no sharing', refused(one(TRIPS, [(11, [0, 1, 2]), (11, [3, 4, 5])]), 'same job is there twice') and refused(one(TRIPS, [(11, [0, 1, 2, 3, 4, 5])]), 'at least two jobs'))
gone = one([dict(TRIPS[0], netRM=None), TRIPS[1]], [(11, [0]), (12, [1])]) if False else {'invoice': {'fees': [dict(TRIPS[0], netRM=None), TRIPS[1]], 'summary': {}}, 'parts': [{'quoteId': 'd11', 'supplierId': 's11', 'fees': [0]}, {'quoteId': 'd12', 'supplierId': 's12', 'fees': [1]}], 'verifiedSourceFeeCount': 2}
check('a fee without an amount is corrected first', refused(gone, 'Fee 1 has no amount yet'))

# ── from then on each part is an ordinary check ──────────────────────────────────────────────────
check('the other parts are no second time of the same invoice in Journey', "not (parts and str(x.get('verificationId') or '') in parts)" in read('backend/invoice_verification.py'))
rec = {'id': '1', 'split': {'parts': [{'id': '1'}, {'id': '2'}, {'id': '3'}]}}
check('… they are known by their own number', ip.siblings(rec) == {'2', '3'} and ip.siblings({'id': '9'}) == set())
L = {'description': 'Subang to Penang', 'quantity': 1, 'netRM': 2050, 'uom': 'TRIP'}
Q = {'id': 'r', 'description': 'Transportation \u2014 40ft trailer', 'total': 2050, 'qty': 1, 'uom': 'TRIP', 'rate': 2050}
check('"Subang to Penang" is a lorry trip when the job says so: it needs its delivery order', v._trip_line(L, Q) and 'SERVICE_EVIDENCE_REQUIRED' in v.evaluate_fee(L, Q) and not v._trip_line(L, {'description': 'B/L fee'}))
check('… not because of a sum of several kinds of fees', not v._trip_line({'description': 'Gate charge'}, {'description': 'Delivery & haulage', 'group': True}))
srv, web = read('server.py'), read('web/invoice_verification.js')
check('the server takes the parts, and takes them back', "'/api/invoice-verification/parts','/api/invoice-verification/parts/undo')" in srv and 'invoice_parts.undo(' in srv)

# ── the delivery order in the same PDF ─────────────────────────────────────────────────────────
import fitz                              # noqa: E402
import invoice_pdf_library as lib        # noqa: E402
import tempfile                          # noqa: E402
from pathlib import Path                 # noqa: E402
from contextlib import contextmanager    # noqa: E402

tmp = Path(tempfile.mkdtemp()) / 'trips.pdf'
doc = fitz.open()
for k in ('TAX INVOICE ZTE-3301', 'DELIVERY ORDER DO 7001', 'DELIVERY ORDER DO 7002'):
    doc.new_page().insert_text((60, 80), k)
doc.save(str(tmp))
doc.close()
keep = (lib.document, v.add_support, v._support_line, v.db.connect, v._table)


@contextmanager
def nodb(*a, **k):
    yield None


sent = []
lib.document, v.add_support, v._support_line = (lambda *a: ('Zeta trips.pdf', tmp)), (lambda *a: sent.append(a) or {'ok': 1}), (lambda *a: ({'pdfDocumentId': 5}, {}))
v.db.connect, v._table = nodb, (lambda c: None)
check('how many pages the invoice has', v._pdf_pages(str(tmp)) == 3)
v.add_invoice_page('r', 'l', {'docType': 'DO', 'invoicePage': 2}, {})
import base64                            # noqa: E402
out = fitz.open(stream=base64.b64decode(sent[0][2]['contentBase64']), filetype='pdf')
check('that page alone becomes the proof', out.page_count == 1 and 'DO 7001' in out[0].get_text() and sent[0][2]['filename'] == 'Zeta trips page 2.pdf' and sent[0][2]['docType'] == 'DO', sent[0][2]['filename'])
v.add_invoice_page('r', 'l', {'docType': 'DO', 'invoicePage': 2}, {})
check('… the same page again is the same document', sent[0][2]['contentBase64'] == sent[1][2]['contentBase64'])


def says(n, words):
    try:
        v.add_invoice_page('r', 'l', {'docType': 'DO', 'invoicePage': n}, {})
    except ValueError as exc:
        return words in str(exc)
    return False


check('a page that is not there is said', says(9, 'has 3 pages') and says(0, 'number of the page') and says('2', 'number of the page'))
lib.document, v.add_support, v._support_line, v.db.connect, v._table = keep
import assistant_guide as g               # noqa: E402
import assistant_plus as ap               # noqa: E402
title = lambda q: (g.howto(ap.to_english(q), 'verification') or {}).get('title')          # noqa: E731
QS = ('how do I check an invoice for several jobs?', 'one invoice has many trips for different projects, how?', 'how to split an invoice', 'how do I check the haulier invoice')
check('the owl knows it', all(title(q) == 'One invoice for several jobs' for q in QS), [title(q) for q in QS])
check('… and still tells it from several invoices for one job', title('how do I check two invoices for one job?') == 'Several invoices for one job' and title('how do I scan an invoice') == "Check a supplier's invoice", [title('how do I check two invoices for one job?'), title('how do I scan an invoice')])
for p in ('tests/python/test_v1d80.py', 'backend/invoice_parts.py'):
    check('English only: ' + p, not re.search('[\u4e00-\u9fff]', read(p)))
print(f'1D80: {P} passed, {F} failed')
sys.exit(1 if F else 0)
