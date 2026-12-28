"""1D30 · a price asked of a supplier with a link: what can be asked, what the supplier may send, what it sees, and how it becomes a
quotation. Its own small database (SQLite); synthetic data only."""
import os
import sqlite3
import sys
import tempfile
import types
import datetime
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


def refused(name, fn, words=''):
    try:
        r = fn()
        check(name, False, r)
    except (ValueError, KeyError, pr.LinkClosed) as e:
        check(name, words.lower() in str(e).lower(), e)


import audit_actor  # noqa: E402
import price_requests as pr  # noqa: E402
import quote_records as qr  # noqa: E402

FILE, LOG = os.path.join(tempfile.mkdtemp(), 'v1d30.sqlite'), []
pr.db = qr.db = types.SimpleNamespace(connect=lambda *a, **k: sqlite3.connect(FILE, isolation_level=None))    # a database of its own, a file
audit_actor.log_event = lambda c, kind, rid, what, actor, **k: LOG.append((kind, what, actor['id']))
ME = {'id': 1, 'displayName': 'Alex Example', 'username': 'alex', 'role': 'manager', 'email': 'alex@example.com'}
day = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
FEES = [{'name': 'Ocean freight', 'per': 'CONT'}, {'name': 'B/L fee', 'per': 'BL'}, {'name': 'Customs clearance', 'per': 'SET'}]
ASK = {'origin': 'Boilermech, Subang', 'destination': 'Jakarta', 'direction': 'Export', 'project': 'secret-1', 'load': {'mode': 'FCL', 'size': '40HC', 'n': '2', 'kg': '12,000'}, 'fees': FEES,
       'suppliers': ['Comet Example', 'Orion Example', 'Comet Example'], 'batch': 'one'}

# asking
refused('no route', lambda: pr.create({**ASK, 'origin': ''}, ME), 'From and To')
refused('the same place twice', lambda: pr.create({**ASK, 'destination': 'boilermech, subang'}, ME), 'same place')
refused('LCL without its size', lambda: pr.create({**ASK, 'load': {'mode': 'LCL'}}, ME), 'CBM')
refused('no fee', lambda: pr.create({**ASK, 'fees': []}, ME), 'fee')
refused('a last day that is over', lambda: pr.create({**ASK, 'replyBy': day(-1)}, ME), 'over')
A = pr.create(ASK, ME)
check('one link for each supplier, named once', [x['supplier'] for x in A] == ['Comet Example', 'Orion Example'] and A[0]['token'] != A[1]['token'] and len(A[0]['token']) >= 40, A)
check('numbers of the month, one after the other', A[0]['no'][:2] == 'PR' and int(A[1]['no'][-2:]) == int(A[0]['no'][-2:]) + 1)
check('the form sent twice makes the links once', [x['id'] for x in pr.create(ASK, ME)] == [x['id'] for x in A] and len(pr.listing()) == 2)
x, tok = A[0], A[0]['token']

# what the supplier sees
seen = pr.public(tok)
check('nothing of ours in it', 'secret' not in str(seen).lower() and 'Orion' not in str(seen) and 'token' not in seen and 'stage' not in str(seen).lower(), seen)
check('the shipment in words', seen['load'] == '2 x 40ft HC containers, 12,000 kg' and seen['fees'][0]['qty'] == 2 and seen['fees'][1]['qty'] == 1, seen)
check('it is marked as opened', bool(pr.get(x['id']).get('openedAt')))
pr.public(A[1]['token'], look=True)
check('one of ours looking does not count', not pr.get(A[1]['id']).get('openedAt'))
refused('a wrong link', lambda: pr.public('A' * 43))

# what it sends
OK = {'company': 'Comet Example', 'contact': 'Alex', 'phone': '012', 'validUntil': day(60), 'sstPercent': 6,
      'lines': [{'id': 'f1', 'price': '520', 'currency': 'USD'}, {'id': 'f2', 'cond': 'incl'}, {'id': 'f3', 'price': '1,150.50', 'sst': True}, {'name': 'Seal fee', 'per': 'CONT', 'price': 25}, {'name': '', 'price': ''}]}
send = lambda **k: pr.answer(tok, {**OK, **k})
refused('a fee without a price', lambda: send(lines=OK['lines'][:2]), 'Customs clearance')
refused('letters as a price', lambda: send(lines=[{'id': 'f1', 'price': 'abc'}]), 'not a number')
refused('nan', lambda: send(lines=[{'id': 'f1', 'price': 'nan'}]), 'cannot be right')
refused('a price below zero', lambda: send(lines=[{'id': 'f1', 'price': '-5'}]), 'cannot be right')
refused('nothing at all', lambda: send(lines=[]), 'prices')
refused('no company', lambda: send(company=' '), 'company')
refused('no phone and no e-mail', lambda: send(phone=''), 'phone')
refused('valid until yesterday', lambda: send(validUntil=day(-1)), 'over')
refused('an extra fee without a name', lambda: send(lines=OK['lines'][:3] + [{'price': '9'}]), 'extra fee')
got, rec = send()
check('recorded, to approve', pr.get(x['id'])['status'] == 'answered' and rec['first'] and got['canEdit'] and got['answer']['lines'][3]['name'] == 'Seal fee', got)
check('the same thing sent again is no news', send()[1]['again'] and not pr.get(x['id']).get('earlier'))
check('the total, by currency, for two containers', pr.total(rec['answer'], rec['load']) == {'USD': (1040.0, 0.0), 'MYR': (1200.5, 69.03)}, pr.total(rec['answer'], rec['load']))
refused('a file that is a program', lambda: pr.add_file(tok, b'MZ\x90\x00abc', 'price.pdf'), 'PDF')

# deciding
refused('send back needs words', lambda: pr.send_back(x['id'], ' ', ME), 'what the supplier')
pr.send_back(x['id'], 'Please add haulage', ME)
check('the supplier reads why', pr.public(tok)['note'] == 'Please add haulage')
old_at = pr.get(x['id'])['answer']['at']
send(notes='haulage is in the freight')
now = pr.get(x['id'])
check('the change is recorded and what it was is kept', now['status'] == 'answered' and len(now['earlier']) == 1 and not now.get('note'), now)
refused('dollars need a rate', lambda: pr.approve(x['id'], ME), '1 USD')
refused('prices changed while looking', lambda: pr.approve(x['id'], ME, {'USD': '4.5'}, '', '2000-01-01T00:00:00+00:00'), 'changed its prices')
done = pr.approve(x['id'], ME, {'USD': '4.5'}, '', now['answer']['at'])
q = qr.get(done['recordId'])
L = {l['type']: l for l in q['lines']}
check('approved: a quotation in Quote records', done['status'] == 'approved' and q['supplier'] == 'Comet Example' and q['mode'] == 'FCL' and q['project'] == 'SECRET-1' and q['validUntil'] == day(60), q)
check('its fees as typed: per container, for two, in dollars', L['Ocean freight']['rate'] == 520 and L['Ocean freight']['fx'] == 4.5 and L['Ocean freight']['qty'] == 2 and L['Ocean freight']['load'] == '40HC', L)
check('included and SST', L['B/L fee']['cond'] == 'incl' and L['Customs clearance']['sst'] and not L['Seal fee'].get('sst') and q['sstPercent'] == 6, L)
check('pressed twice: one quotation', pr.approve(x['id'], ME)['recordId'] == q['id'] and len(qr.listing()) == 1)
refused('decided: the supplier changes nothing', lambda: send(notes='x'), 'decided')
check('deleting the request leaves the quotation', pr.remove(x['id'], ME) and qr.get(q['id'])['id'] == q['id'])

# the same supplier and route again: the prices of the quotation that is there
y = pr.create({**ASK, 'suppliers': ['Comet Example'], 'batch': 'two'}, ME)[0]
pr.answer(y['token'], {**OK, 'lines': [{'id': 'f1', 'price': '2,000'}, {'id': 'f2', 'cond': 'na'}, {'id': 'f3', 'price': '100'}], 'sstPercent': 0})
same = pr.same_before(pr.get(y['id']))
check('the quotation of this route is found', [s['id'] for s in same] == [q['id']], same)
r = pr.approve(y['id'], ME, None, q['id'])
q2 = qr.get(q['id'])
check('replaced: the old prices are in its history', r['replaced'] and len(qr.listing()) == 1 and len(q2['history']) == 1 and q2['lines'][0]['rate'] == 2000 and 'B/L fee' not in [l['type'] for l in q2['lines']], q2)

check('every step is in the audit log', {'CREATE', 'ANSWER', 'SEND_BACK', 'APPROVE', 'DELETE'} <= {w for k, w, _ in LOG if k == 'price_request'}, LOG)

# stopped, ended, more time
z = A[1]
pr.stop(z['id'], ME)
check('a stopped link shows nothing', pr.public(z['token'])['closed'] == 'stopped' and 'fees' not in pr.public(z['token']))
refused('and takes nothing', lambda: pr.answer(z['token'], OK), 'stopped')
pr.reopen(z['id'], ME, day(3))
check('opened again', not pr.public(z['token'])['closed'])
check('after its last day it is closed', pr.ended({'replyBy': day(3)}, day(4)) and not pr.ended({'replyBy': day(3)}, day(3)))

v = pr.record_of({'no': 'PR1', 'origin': 'A', 'destination': 'B', 'load': {'mode': 'Land', 'vehicle': '10T', 'n': 3}, 'answer': {'lines': [{'name': 'Lorry', 'per': 'TRIP', 'price': 1200, 'currency': 'MYR'}, {'name': 'Waiting time', 'per': 'HOUR', 'price': 60, 'currency': 'MYR'}]}})
check('a lorry says its size, three trips', [(l['type'], l.get('qty')) for l in v['lines']] == [('Lorry 10T', 3), ('Waiting time', None)], v['lines'])

# how much a price counts for
check('quantities', [pr.quantity(p, {'mode': 'LCL', 'cbm': 3.0, 'kg': 4500.0}) for p in ('W/M', 'CBM', 'KG', 'TON', 'BL', 'CONT')] == [4.5, 3.0, 4500.0, 4.5, 1.0, 1.0]
      and pr.quantity('TRIP', {'mode': 'Land', 'n': 3}) == 3)
for m in pr.MODES:
    for d in ('', 'Export', 'Import', 'Domestic'):
        L = pr.usual_fees(m, d)
        check(f'usual fees {m} {d}', any(f['on'] for f in L) and all(f['per'] in pr.PER for f in L) and len({f['name'] for f in L}) == len(L))

# 1D31 · more suppliers, a change, a supplier that cannot quote, a minimum, days, a file only, what is kept already
B = pr.create({**ASK, 'suppliers': ['Kappa Example'], 'batch': 'three', 'load': {'mode': 'LCL', 'cbm': 3, 'kg': 900}, 'fees': [{'name': 'Ocean freight', 'per': 'W/M'}, {'name': 'D/O fee', 'per': 'BL'}]}, ME)
k0 = B[0]
refused('the same supplier twice for one shipment', lambda: pr.more(k0['id'], {'suppliers': ['KAPPA EXAMPLE SDN BHD']}, ME), 'already')
m = pr.more(k0['id'], {'suppliers': ['Lambda Example', 'Kappa Example']}, ME)
check('another supplier, the same shipment', len(m) == 1 and m[0]['batch'] == k0['batch'] and m[0]['load'] == k0['load'] and m[0]['token'] != k0['token'])
ch = pr.change(k0['id'], {**ASK, 'load': {'mode': 'LCL', 'cbm': 5}, 'fees': [{'name': 'Ocean freight', 'per': 'W/M'}, {'name': 'Lorry', 'per': 'TRIP'}]}, ME)
check('a change is on every link, the links stay', len(ch) == 2 and pr.public(k0['token'], look=True)['load'] == 'LCL, 5 CBM' and [f['name'] for f in pr.public(m[0]['token'], look=True)['fees']] == ['Ocean freight', 'Lorry'])
seen, _ = pr.decline(m[0]['token'], {'reason': 'Not our route'})
check('it cannot quote: said, and the link still works', seen['status'] == 'declined' and seen['canEdit'] and pr.get(m[0]['id'])['declineNote'] == 'Not our route')
LCL = {**OK, 'company': 'Kappa Example', 'sstPercent': 0, 'transitDays': '6', 'freeDays': '14', 'lines': [{'id': 'f1', 'price': '40', 'min': '300'}, {'id': 'f2', 'price': '500', 'min': '900'}]}
g, r = pr.answer(k0['token'], LCL)
check('a minimum counts, only for a price by size or weight', pr.total(r['answer'], r['load']) == {'MYR': (800.0, 0.0)} and 'min' not in r['answer']['lines'][1], r['answer'])
refused('changed after an answer', lambda: pr.change(k0['id'], ASK, ME), 'Copy')
rec = pr.record_of(pr.get(k0['id']))
check('the minimum, the days on the way and the free days are kept with the quotation', rec['lines'][0]['min'] == 300 and 'On the way: 6 days.' in rec['notes'] and 'Free at the port: 14 days.' in rec['notes'], rec)
refused('days that are no days', lambda: pr.answer(k0['token'], {**LCL, 'transitDays': '900'}), 'Days')
q3 = pr.approve(k0['id'], ME)
g, r = pr.answer(m[0]['token'], {**LCL, 'company': 'Lambda Example'})
check('it quotes after all', r['status'] == 'answered' and r['first'])
kn = pr.known(pr.get(m[0]['id']))
check('the lowest of Quote records for this very shipment', [(x['id'], x['total']) for x in kn][:1] == [(q3['recordId'], 800.0)], kn)
f1 = pr.create({**ASK, 'suppliers': ['Mu Example'], 'batch': 'four'}, ME)[0]
import supplier_document_import as sdi
sdi.store_source = lambda blob, name: {'name': name, 'sha256': 'a' * 64, 'ext': '.pdf', 'size': len(blob)}
pr.add_file(f1['token'], b'%PDF-1.4 x', 'our price.pdf')
pr.answer(f1['token'], {**OK, 'company': 'Mu Example', 'lines': []})
refused('only a file: nothing to approve yet', lambda: pr.approve(f1['id'], ME), 'file')
n0 = len(qr.listing())
check('… scanned by hand: done, no second quotation', pr.approve(f1['id'], ME, by_file=True)['status'] == 'approved' and len(qr.listing()) == n0)
con = pr.suppliers()['contacts']
check('a mobile for WhatsApp, no landline', (lambda o: (pr._contact(o, 'A', '03-5522 1234, 012-345 6789 a@b.co', '1'), pr._contact(o, 'B', '03-5522 1234', '1'), pr._contact(o, 'C', '+62 812 3456 7890', '1'), o)[-1])({}) == {'A': ('1', '60123456789', 'a@b.co'), 'C': ('1', '6281234567890', '')} and isinstance(con, dict))

# the page and the server
srv = (APP / 'server.py').read_text(encoding='utf-8')
form = ''.join((APP / 'web' / f).read_text(encoding='utf-8') for f in ('price_form.html', 'price_form.js', 'price_form.css'))
check('the link needs no account, and its key stays out of the log', "self._price_link('GET',url)" in srv and "self._price_link('POST',url)" in srv and '(?:driver|price)' in srv)
check('approving needs the Approve right', "what in ('send-back','reject','approve') and not decide" in srv)
check('the older supplier form is gone', not any((APP / 'web' / f).exists() for f in ('supplier_form.html', 'supplier_form_embedded.js', 'form_editor.js', 'supplier_workflow.js')))
check('the form has no stage and no Chinese', 'stage' not in form.lower() and not any('\u4e00' <= c <= '\u9fff' for c in form))
print(f'v1d30 price requests: {P} passed, {F} failed')
sys.exit(1 if F else 0)
