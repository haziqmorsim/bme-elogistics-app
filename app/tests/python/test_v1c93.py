"""1C93 — two people on the same trip or quote record: a save made from a copy someone else changed meanwhile is refused
(who and when are said; the page keeps what was typed and asks: their version, or mine over it), a re-save of exactly
what is stored goes through (the answer to the first save was lost), a record deleted meanwhile is not made again
under a new number, and what the system changes by itself (the road distance, a job linked, a review, withdrawn) never
counts as "someone else changed it". Synthetic data only; the database part runs only on the test database."""
import json
import os
import re
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
P = F = 0
CJK = re.compile('[\u3000-\u9fff\uac00-\ud7af]')


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:500])


def read(p):
    return (APP / p).read_text(encoding='utf-8')


for f in ('backend/quote_records.py', 'backend/trip_requests.py', 'web/quote_records.js', 'web/trip_requests.js', 'web/quote_records.css',
          'web/trip_requests.css'):
    check('English only: ' + f, not CJK.search(read(f)))

import quote_records as qrm   # noqa: E402
import trip_requests as trq   # noqa: E402

# ── the revision a page read ─────────────────────────────────────────────────────────────────────────────────────
for mod in (qrm, trq):
    check(mod.__name__ + ': a revision never read is 0; anything not a whole number never matches',
          mod._rev(None) == 0 and mod._rev('') == 0 and mod._rev(3) == 3 and mod._rev('3') == 3 and mod._rev('x') == -1 and mod._rev(True) == -1)
check('quote records: what a person edits counts (rates, validity, route, cargo …), not withdrawn / reviews / history',
      {'lines', 'validUntil', 'supplier', 'origin', 'cargo', 'sstPercent', 'notes'} <= set(qrm.CONTENT_KEYS)
      and not {'withdrawn', 'reviews', 'history', 'edits', 'rev', 'updatedBy'} & set(qrm.CONTENT_KEYS))
check('trips: what a person edits counts (route, vehicles, validity, jobs …), not the road distance worked out, a job linked or a review',
      {'customer', 'origin', 'destination', 'lorries', 'trips', 'validUntil', 'jobs'} <= set(trq.CONTENT_KEYS)
      and not {'route', 'distanceKm', 'quotationId', 'status', 'reviews', 'rev'} & set(trq.CONTENT_KEYS)
      and trq._content({'stops': [{'id': 'abcdef12', 'name': 'EXAMPLE DROP', 'geo': None, 'km': 12.5}]})['stops'] == [{'id': 'abcdef12', 'name': 'EXAMPLE DROP', 'geo': None}])

# ── the server answers 409 with who / when / the stored revision ──────────────────────────────────────────────────
srv = read('server.py')
check('the server answers a stale quote record or trip save with 409 and the stored revision, who and when',
      "except quote_records.Conflict as exc:return self.respond(409,{'error':str(exc),'conflict':exc.info})" in srv
      and "except trip_requests.Conflict as exc:return self.respond(409,{'error':str(exc),'conflict':exc.info})" in srv)

# ── the pages: the revision is sent, a conflict keeps what was typed and asks ───────────────────────────────────────
qj, tj = read('web/quote_records.js'), read('web/trip_requests.js')
check('Quote records: the save says which revision the form was opened on', 'if (f.id) { out.id = f.id; out.rev = f.rev || 0; } return out; };' in qj)
check('Quote records: a conflict or a record deleted meanwhile is shown in the form (nothing typed is lost) with the choices',
      "if (e.status === 409 && e.data && e.data.conflict && S.form) { S.stale = { ...e.data.conflict }; render();" in qj
      and "if (e.status === 404 && S.form && S.form.id) { S.stale = { gone: true }; render();" in qj
      and all(x in qj for x in ('data-qa="stalemine">Save mine over theirs', 'data-qa="staletheirs">Use their version (drop mine)', 'data-qa="gonenew">Save it as a new quote record')))
check('Quote records: "mine over theirs" saves against the revision now stored; "theirs" reads the list again and shows it',
      "if (a === 'stalemine' && S.form && S.stale && !S.stale.gone) { readForm(); S.form.rev = S.stale.rev; S.stale = null; return save(true); }" in qj
      and "await refresh(true); const r = S.list.find(q => q.id === id); if (r) showSaved(r); else closeForm(); toast('Their version is shown" in qj)
check('Trips: the save and the quiet distance save say which revision they were made from',
      "rev:S.trip?(S.trip.rev||0):undefined,lorries,stops" in tj and "id:t.id,rev:t.rev||0,date:t.date" in tj)
check('Trips: a conflict or a trip deleted meanwhile is shown in the form with the choices; opening another trip clears it',
      "if(e.status===409&&e.data&&e.data.conflict){S.conflict=e.data.conflict;" in tj and "else if(e.status===404&&S.trip){S.gone=true;" in tj
      and all(x in tj for x in ('data-act="conflictmine">Save mine over theirs', 'data-act="conflicttheirs">Use their version (drop mine)', 'data-act="gonenew">Save it as a new trip'))
      and "S.editing=false;S.conflict=null;S.gone=false;S.step=t.quotationId?2:3;" in tj)
check('Quote records: Edit starts from the record as stored now (the list may be old) and says when it changed meanwhile',
      "S.stale = null; const was = x.rev || 0; await refresh();" in qj and "toast(`Shows the latest version — ${esc(y.revBy || 'someone else')} changed it" in qj
      and "if (!y) { back(); toast('This quote record was deleted by someone else', 'bad'); return; }" in qj)
check('Trips: the form starts from the trip as stored now when nothing was typed yet (what was typed is compared, not the road line)',
      'const typedOf=f=>JSON.stringify([f.customer,f.project,f.origin,f.destination' in tj
      and 'if(into&&!S.conflict&&!S.gone&&typedOf(S.form)===typedOf(formOf(S.trip)))' in tj)
check('both notes are styled for light and dark (no plain black)', '.qr-app .qr-changed{' in read('web/quote_records.css')
      and 'body .tr-app .tr-conflict{background:#3b2f14' in read('web/trip_requests.css')
      and 'rgba(0,0,0' not in read('web/quote_records.css')[-1200:] + read('web/trip_requests.css')[-1200:])

# ── the database part ────────────────────────────────────────────────────────────────────────────────────────────
if os.environ.get('BM_V157A_DB_TESTS') == '1':
    os.environ['BM_SERVERLESS'] = '1'
    ann = {'id': 2, 'displayName': 'User QA', 'role': 'user', 'username': 'user@example.test'}
    ben = {'id': 3, 'displayName': 'Planner QA', 'role': 'user', 'username': 'planner@example.test'}
    mgr = {'id': 4, 'displayName': 'Manager QA', 'role': 'manager', 'username': 'manager@example.test'}
    base = {'supplier': 'Example Revision Forwarding', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'mode': 'LCL', 'quoteRef': 'ERF-1',
            'quoteDate': '2026-12-01', 'validFrom': '2026-12-01', 'validUntil': '2027-03-01', 'sstPercent': 8, 'cargo': {'cbm': 6.5, 'kg': 2400},
            'lines': [{'section': 'Freight', 'type': 'Ocean freight', 'rate': 48, 'uom': 'W/M'}, {'section': 'Local charges', 'type': 'B/L fee', 'rate': 150, 'uom': 'BL', 'sst': True}]}
    rec = qrm.save(dict(base), ann)
    check('a new quote record starts at revision 1 (who and when kept)', rec.get('rev') == 1 and rec.get('revBy') == 'User QA' and rec.get('revAt'))
    a_copy, b_copy = json.loads(json.dumps(rec)), json.loads(json.dumps(rec))
    b = qrm.save(dict(base, id=rec['id'], rev=b_copy['rev'], quoteRef='ERF-2'), ben)
    check('a change by the second person: revision 2', b.get('rev') == 2 and b.get('revBy') == 'Planner QA')
    try:
        qrm.save(dict(base, id=rec['id'], rev=a_copy['rev'], lines=[dict(base['lines'][0], rate=50), base['lines'][1]]), ann)
        res = 'saved'
    except qrm.Conflict as e:
        res = (str(e), e.info)
    check('the first person saving from the old copy is refused — who changed it, when, and the revision now stored',
          isinstance(res, tuple) and 'Someone else changed this quote record' in res[0] and res[1]['rev'] == 2 and res[1]['by'] == 'Planner QA' and res[1]['at'], res)
    check('… and nothing of theirs was overwritten', qrm.get(rec['id'])['quoteRef'] == 'ERF-2' and qrm.get(rec['id'])['lines'][0]['rate'] == 48)
    mine = qrm.save(dict(base, id=rec['id'], rev=res[1]['rev'] if isinstance(res, tuple) else 2, lines=[dict(base['lines'][0], rate=50), base['lines'][1]]), ann)
    check('"Save mine over theirs" (against the revision now stored) saves — and their figures stay in the record\u2019s edits',
          mine.get('rev') == 3 and mine['lines'][0]['rate'] == 50 and any((e.get('lines') or [{}])[0].get('rate') == 48 for e in mine.get('edits') or []), mine.get('edits'))
    same = qrm.save(dict(base, id=rec['id'], rev=2, lines=[dict(base['lines'][0], rate=50), base['lines'][1]]), ann)   # mine went in whole (ERF-1, 50)
    check('a re-save of exactly what is stored (its answer was lost) goes through, no new revision', same.get('rev') == 3)
    old_page = qrm.save(dict(base, id=rec['id'], quoteRef='ERF-3', lines=[dict(base['lines'][0], rate=50), base['lines'][1]]), ann)
    check('a page from before this version (no revision sent) still saves', old_page.get('rev') == 4 and old_page['quoteRef'] == 'ERF-3')
    qrm.withdraw(rec['id'], mgr)
    qrm.withdraw(rec['id'], mgr, back=True)
    try:
        qrm.review(rec['id'], 'checked', mgr)
    except Exception:   # noqa: BLE001
        pass
    check('withdrawn, restored or reviewed by someone else is not "changed" (no new revision)', qrm.get(rec['id']).get('rev') == 4)
    ok_after = qrm.save(dict(base, id=rec['id'], rev=4, quoteRef='ERF-4', lines=[dict(base['lines'][0], rate=50), base['lines'][1]]), ann)
    check('… so a form opened before that still saves', ok_after.get('rev') == 5)
    rep = qrm.replace(rec['id'], dict(base, quoteRef='ERF-NEW', lines=[dict(base['lines'][0], rate=55)]), 'new rates from the supplier', mgr)
    try:
        qrm.save(dict(base, id=rec['id'], rev=5, quoteRef='ERF-5', lines=[dict(base['lines'][0], rate=50)]), ann)
        res = 'saved'
    except qrm.Conflict as e:
        res = e.info
    check('a new quotation replacing the rates is a new revision: a form open on the old rates is told', rep.get('rev') == 6 and isinstance(res, dict) and res.get('rev') == 6, res)
    qrm.delete(rec['id'], mgr)
    try:
        qrm.save(dict(base, id=rec['id'], rev=6, quoteRef='ERF-6'), ann)
        res = 'saved'
    except KeyError as e:
        res = str(e)
    check('a quote record deleted meanwhile is not made again (404: the page offers "save it as a new quote record")', 'deleted by someone else' in res, res)

    # trips
    trip0 = {'customer': 'EXAMPLE CO', 'origin': 'EXAMPLE SITE', 'destination': 'EXAMPLE PORT', 'lorries': [{'type': '3T lorry', 'qty': 1}], 'trips': 1,
             'stops': [{'id': 'drop00001', 'name': 'EXAMPLE DROP', 'geo': None, 'km': None}]}
    t = trq.save(dict(trip0), ann)
    check('a new trip starts at revision 1', t.get('rev') == 1)
    tb = trq.save(dict(trip0, id=t['id'], rev=1, notes='Crane needed at the site'), ben)
    try:
        trq.save(dict(trip0, id=t['id'], rev=1, trips=2), ann)
        res = 'saved'
    except trq.Conflict as e:
        res = e.info
    check('trip: a save from the old copy is refused with who / when / the stored revision', tb.get('rev') == 2 and isinstance(res, dict) and res['rev'] == 2 and res['by'] == 'Planner QA', res)
    tm = trq.save(dict(trip0, id=t['id'], rev=2, trips=2, notes='Crane needed at the site'), ann)
    check('trip: "Save mine over theirs" against the stored revision saves', tm.get('rev') == 3 and tm['trips'] == 2)
    stops_km = [dict(trip0['stops'][0], km=12.5)]
    tr = trq.save(dict(trip0, id=t['id'], rev=1, trips=2, notes='Crane needed at the site', stops=stops_km,
                       route={'km': 40.2, 'straightKm': 31.0, 'carMin': 45, 'lorryMin': 60}), ann)
    check('trip: the road distance saved quietly from an older copy changes nothing a person typed — no conflict, no new revision',
          tr.get('rev') == 3 and (tr.get('stops') or [{}])[0].get('km') == 12.5)
    trq.link_quotation(t['id'], '00000000-0000-4000-8000-000000000001', 'J2612-99', 'reuse', mgr)
    try:
        trq.review(t['id'], '', mgr)
    except Exception:   # noqa: BLE001
        pass
    t_after = trq.save(dict(trip0, id=t['id'], rev=3, trips=3, notes='Crane needed at the site'), ann)
    check('trip: a job linked or a review by someone else is not "changed" — the form opened before still saves',
          t_after.get('rev') == 4 and t_after.get('quotationNumber') and t_after['trips'] == 3)
    trq.delete(t['id'], mgr)
    try:
        trq.save(dict(trip0, id=t['id'], rev=4, notes='x'), ann)
        res = 'saved'
    except KeyError as e:
        res = str(e)
    check('trip: deleted meanwhile is not made again under a new number (404: "save it as a new trip")', 'deleted by someone else' in res, res)
    check('… and no trip with that id came back', not any(x.get('id') == t['id'] for x in trq.list_trips(1000)))


print('test_v1c93: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
