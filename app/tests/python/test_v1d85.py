"""1D85 (asked): an invoice is approved by the manager, then by the COO (the last step; he may send it back with the reason), then it goes
to Journey; the person says which job and which supplier the invoice is for, the paper is held against that; the fees of the paper are
matched with the fees of the job: one row for each container, the same fee by another name offered, never two fees because they cost the same.
Synthetic data only, no database."""
import contextlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
import fee_names as FN                                 # noqa: E402
import invoice_pick as IP                              # noqa: E402
import invoice_scanner as SC                           # noqa: E402
import invoice_verification as V                       # noqa: E402
import workflow_notify as WN                           # noqa: E402

ok = bad = 0


def check(name, good, info=''):
    global ok, bad
    if good:
        ok += 1
    else:
        bad += 1
        print('FAIL', name, '<-', str(info)[:600])


def says(fn, *a):
    try:
        fn(*a)
    except Exception as e:  # noqa: BLE001
        return f'{type(e).__name__}: {e}'
    return ''


# ── the way of an invoice: user → manager → COO → Journey ─────────────────────────────────────────────
SAM, MAX, CLARA, ALEX = ({'id': n, 'username': n, 'displayName': d, 'role': r, 'permissions': {}} for n, d, r in
                         (('sam', 'Sam Staff', 'user'), ('mira', 'Max Manager', 'manager'), ('clara', 'Clara Chief', 'coo'), ('alex', 'Alex Example', 'admin')))
STORE = {}


class Conn:
    def execute(self, sql, args=()):
        if sql.startswith('UPDATE bm_invoice_verifications'):
            STORE[args[2]] = args[0]
        self.row = (STORE[args[0]],) if sql.startswith('SELECT payload') and args and args[0] in STORE else None
        return self

    def fetchone(self):
        return self.row

    def fetchall(self):
        return []

    def commit(self):
        pass


@contextlib.contextmanager
def conn(*a, **k):
    yield Conn()


QUOTE = {'sections': [{'name': 'Origin', 'rows': [{'id': '1', 'name': 'THC', 'bids': {'s1': {'rate': '800', 'qty': 2, 'uom': 'CONT'}}}, {'id': '2', 'name': 'B/L fee', 'bids': {'s1': {'rate': '180', 'qty': 1, 'uom': 'BL'}}}]}], 'suppliers': [{'id': 's1', 'name': 'Beta Shipping Example'}]}
V.db = type('DB', (), {'connect': staticmethod(conn)})
V._table = lambda c: None
V._quote = lambda c, q: QUOTE
V._billed_before = lambda c, rec, options: ([], {})
V.audit_actor.log_event = lambda *a, **k: None
opts = {q['id']: q for q in V.quote_rows(QUOTE, 's1')}
check('the trial job has its two fees', len(opts) == 2 and sorted(q['total'] for q in opts.values()) == [180, 1600], opts)
thc, bl = (next(q for q in opts.values() if q['total'] == t) for t in (1600, 180))


def fresh(stage='USER_REVIEW', done=False, **more):
    lines = [{'id': 'a', 'description': 'THC', 'quantity': 2, 'uom': 'CONT', 'netRM': 1600.0, 'quoteRowId': thc['id'], 'status': 'Pending', 'flags': []},
             {'id': 'b', 'description': 'BL FEE', 'quantity': 1, 'uom': 'SET', 'netRM': 180.0, 'quoteRowId': bl['id'], 'status': 'Pending', 'flags': []}]
    if done:
        for x in lines:
            x.update(status='VerifiedQuotation', approvedQuoteFingerprint=V.quote_fingerprint(opts[x['quoteRowId']]), confirmedBy='Max Manager', confirmedAt='2027-01-04')
    rec = {'id': 'r', 'quoteId': 'q', 'supplierId': 's1', 'invoiceRef': 'INV-1', 'lines': lines, 'workflowStage': stage, 'summary': {'netRM': 1780.0}, **more}
    STORE['r'] = json.dumps(rec)
    return rec


go = lambda action, who, reason='': V.transition_review('r', action, {'reason': reason}, who)      # noqa: E731
fresh()
check('the user sends it to the manager', go('user_complete', SAM)['workflowStage'] == 'COO_REVIEW')
check('… the COO cannot approve before the manager', 'sent to the manager' in says(go, 'coo_approve', CLARA), says(go, 'coo_approve', CLARA))
check('… the manager only when each fee has his decision', 'Review all fee decisions' in says(go, 'coo_finalize', MAX), says(go, 'coo_finalize', MAX))
fresh('COO_REVIEW', True)
check('… and never the user', says(go, 'coo_finalize', SAM).startswith('PermissionError'))
rec = go('coo_finalize', MAX)
check('the manager approves: it is with the COO, not finished', rec['workflowStage'] == 'WITH_COO' and rec['cooApprovedBy'] == 'Max Manager' and not rec.get('finalApprovedAt'), rec)
check('the last approval: not the user, not the manager', all('COO' in says(go, 'coo_approve', w) for w in (SAM, MAX)))
rec = go('coo_approve', CLARA)
check('the COO approves: finished, with his name', rec['workflowStage'] == 'COO_APPROVED' and rec['finalApprovedBy'] == 'Clara Chief' and rec['finalApprovedRole'] == 'COO' and rec['cooApprovedBy'] == 'Max Manager', rec)
check('an administrator can stand in for him', (fresh('WITH_COO', True) and go('coo_approve', ALEX))['finalApprovedRole'] == 'Administrator')
fresh('WITH_COO', True)
check('sent back by the COO: a reason is needed', 'return reason' in says(go, 'return_coo', CLARA, 'no'), says(go, 'return_coo', CLARA, 'no'))
check('… and only he (or an administrator) sends it back from there as the COO', says(go, 'return_coo', MAX, 'the THC is not right').startswith('PermissionError'))
rec = go('return_coo', CLARA, 'The THC is not the agreed price.')
check('… it is with the user again, every fee open, nobody\u2019s approval left', rec['workflowStage'] == 'RETURNED_USER' and all(x['status'] == 'Pending' and not x.get('confirmedBy') for x in rec['lines'])
      and not rec.get('cooApprovedBy') and rec['workflowHistory'][-1]['reason'].startswith('The THC'), rec)
check('… what was decided is kept', rec['lines'][0]['reviewDecisionHistory'][0]['confirmedBy'] == 'Max Manager')
check('… and it comes the same way again', go('user_complete', SAM)['workflowStage'] == 'COO_REVIEW')
fresh('WITH_COO', True)
check('the manager may take it back while the COO has not decided', go('return_manager', MAX, 'I saw a wrong quantity.')['workflowStage'] == 'RETURNED_USER')
fresh('COO_APPROVED', True, finalApprovedAt='2027-01-05', lines=None)
rec = fresh('COO_APPROVED', True, finalApprovedAt='2027-01-05', journeyPosting={'x': 1})
check('in Journey already: it cannot be sent back', 'ledger' in says(go, 'return_coo', CLARA, 'The THC is not the agreed price.'))
# ── who sees it waiting ──
check('waiting for the manager / the COO', 'COO_REVIEW' in V._queue_stages(MAX) and 'WITH_COO' not in V._queue_stages(MAX) and V._queue_stages(CLARA)[-1] == 'WITH_COO' and 'WITH_COO' in V._queue_stages(ALEX), [V._queue_stages(x) for x in (SAM, MAX, CLARA, ALEX)])
check('… and never the user', 'WITH_COO' not in V._queue_stages(SAM) and 'COO_REVIEW' not in V._queue_stages(SAM))
# ── approved before the COO was the last step ──
check('approved by the manager alone before: stays approved, the COO may mark it as reviewed', V._old_approval({'workflowStage': 'COO_APPROVED'}) and not V._old_approval({'workflowStage': 'COO_APPROVED', 'finalApprovedAt': 'x'}) and not V._old_approval({'workflowStage': 'WITH_COO'}))
fresh('WITH_COO', True)
check('… a new one needs no extra mark, it needs his approval', 'The COO approves' in says(V.coo_review, 'r', CLARA), says(V.coo_review, 'r', CLARA))
# ── what each of them is told ──
P = lambda stage, prev=None: WN.plan('verification', stage, prev)      # noqa: E731
check('with the COO: he must act, the manager and who prepared it know', P('WITH_COO')[0] == ('coo',) and P('WITH_COO')[2] is True and P('WITH_COO')[3] == 'waiting for your approval', P('WITH_COO'))
check('approved: nobody has to act, and it says that the fees can go into Journey', P('COO_APPROVED')[0] == () and 'Journey' in P('COO_APPROVED')[5]['*'])
back = P('RETURNED_USER', 'WITH_COO')
check('sent back from the COO: the user acts, the manager knows who did it', back[0] == () and back[2] is True and '{role}' in back[5]['creator'] and 'manager' in back[1], back)
check('the texts say no old word', not any(w in json.dumps([P(s) for s in ('COO_REVIEW', 'WITH_COO', 'COO_APPROVED')]) for w in ('press Review', 'locked')))

# ── the job and the supplier are chosen, the paper is held against them ────────────────────────────────
C = lambda q, s, **k: {'quotationId': q, 'supplierId': s, 'nameScore': 1, 'workLink': False, 'jobPrinted': False, 'projectMatch': False, 'projectOther': False, 'feeMatches': 0, 'feeCount': 6, **k}      # noqa: E731
mine = C('q1', 's1', projectOther=True, feeMatches=5)
W = lambda found, chosen: (IP.weigh(found, chosen) or {}).get('why')      # noqa: E731
check('nothing chosen, or the paper agrees: nothing is said', W([C('q1', 's1')], None) is None and W([C('q1', 's1')], C('q1', 's1')) is None)
check('the number of another work order / job / project on the paper', [W([C('q2', 's1', **{k: True})], mine) for k in ('workLink', 'jobPrinted', 'projectMatch')] == ['work', 'job', 'project'])
check('… not when the chosen job is printed as well', W([C('q2', 's1', jobPrinted=True)], C('q1', 's1', jobPrinted=True)) is None)
check('the other supplier of the same job', W([C('q1', 's2', nameScore=.95)], C('q1', 's1', nameScore=.1)) == 'supplier' and W([C('q1', 's2', nameScore=.95)], C('q1', 's1', nameScore=.9)) is None)
check('the fees are those of another job', W([C('q2', 's1', feeMatches=6)], C('q1', 's1', feeMatches=1)) == 'fees' and W([C('q2', 's1', feeMatches=6)], C('q1', 's1', feeMatches=5)) is None)
check('another firm with such a project is no reason', W([C('q2', 's9', nameScore=.2, projectMatch=True)], mine) is None)

# ── the fees of the paper and the fees of the job ─────────────────────────────────────────────────────
q = lambda i, d, n, r, u='CONT', **k: dict(id=i, description=d, qty=n, rate=r, uom=u, total=n * r, section='S', includes=[], **k)      # noqa: E731
ln = lambda d, n, net, u='CONT', **k: dict(description=d, quantity=n, uom=u, netRM=net, **k)      # noqa: E731


def pairs(Q, L):
    P = V.proposed_matches(L, Q)
    return ''.join(P[i][1]['id'] if i in P else '-' for i in range(len(L)))


J = [q('a', 'Terminal handling charge (THC)', 2, 800), q('b', 'Ocean freight 40HC', 2, 2550), q('c', 'B/L fee', 1, 180, 'BL'), q('d', 'Haulage to Port Klang', 2, 820, 'TRIP')]
check('one row for each container', pairs(J, [ln('THC', 1, 800), ln('THC', 1, 800), ln('OCEAN FREIGHT', 1, 2550), ln('OCEAN FREIGHT', 1, 2550), ln('B/L FEE', 1, 180, 'SET')]) == 'aabbc')
check('… with the number of the box behind the name, one of them dearer, a container for a trip',
      pairs(J, [ln('THC - ABCU1234567', 1, 800), ln('THC (ABCU 765432-1)', 1, 850), ln('HAULAGE ABCU1234567', 1, 820), ln('HAULAGE ABCU7654321', 1, 820)]) == 'aadd')
check('a third box of two quoted: two are it, the third is not in the job', pairs(J, [ln('THC', 1, 800)] * 3) == 'aa-')
check('the same row twice: one is the fee, the other one too many', pairs([q('a', 'THC', 1, 800)], [ln('THC', 1, 800)] * 2) == 'a-')
check('… at two other prices: a person decides', pairs([q('a', 'THC', 1, 800)], [ln('THC', 1, 820), ln('THC', 1, 790)]) == '--')
check('two forms that are together the quoted price', pairs([q('a', 'Customs clearance', 1, 700, 'SHIPMENT')], [ln('CUSTOMS CLEARANCE', 1, 350, 'SET')] * 2) == 'aa')
check('days on two rows, more than were quoted: all of them are that fee', pairs([q('a', 'Port storage', 5, 100, 'DAY')], [ln('STORAGE 1-3 JAN', 3, 300, 'DAY'), ln('STORAGE 4-6 JAN', 3, 300, 'DAY')]) == 'aa')
check('… the whole price a second time is not more days', pairs([q('a', 'Port storage', 5, 100, 'DAY')], [ln('STORAGE', 5, 500, 'DAY')] * 2) == 'a-')
check('two sizes stay two', pairs([q('a', 'Haulage 20GP', 1, 600, 'TRIP'), q('b', 'Haulage 40HC', 2, 820, 'TRIP')], [ln('HAULAGE 20GP', 1, 600), ln('HAULAGE 40HC', 1, 820), ln('HAULAGE 40HC', 1, 820)]) == 'abb')
check('the same amount is not the same fee', pairs([q('a', 'Agency fee', 1, 150, 'SET'), q('b', 'B/L fee', 1, 220, 'SET')], [ln('CONTAINER DETENTION', 1, 150, 'SET'), ln('TELEX RELEASE', 1, 220, 'SET')]) == '--')
check('… but a name that says nothing may be it', pairs([q('a', 'Agency fee', 1, 150, 'SET')], [ln('SERVICE FEE', 1, 150, 'SET')]) == 'a' and pairs([q('a', 'Agency fee', 1, 250, 'SET')], [ln('FORWARDING FEE', 1, 250, 'SET')]) == 'a')
check('the same fee by another unit is beside it, and the unit is said', pairs([q('a', 'Container detention', 3, 330, 'DAY')], [ln('DETENTION CHARGES', 3, 900, 'SET')]) == 'a'
      and 'UOM_MISMATCH' in V.evaluate_fee(ln('DETENTION CHARGES', 3, 900, 'SET'), q('a', 'Container detention', 3, 330, 'DAY')))
check('the EDI of a K2 is the EDI', pairs([q('a', 'EDI fee', 1, 40, 'SET'), q('b', 'K2 declaration', 1, 350, 'SET')], [ln('EDI FEE - K2', 1, 45, 'SET'), ln('K2 DECLARATION', 1, 350, 'SET')]) == 'ab')
check('the number of a box is no part of a fee\u2019s name', FN.standard('HAULAGE ABCU1234567 / ABCU7654321') == 'HAULAGE' and FN.standard('ABCU1234567 THC') == 'THC' and FN.standard('ABCU1234567') == 'ABCU1234567' and FN.standard('SEAL NO 1234567') == 'SEAL NO 1234567')


# ── the one fee it may be: the person is asked ──
def maybe(Q, L):
    P = V.proposed_matches(L, Q)
    for i, x in enumerate(L):
        x['quoteRowId'] = P[i][1]['id'] if i in P else ''
    return {L[i]['description']: m['id'] for i, m in V.maybe_same(L, Q).items()}


check('the same work by another name, or the same thing in another size, is offered', maybe([q('a', 'Customs clearance', 1, 350, 'SET'), q('b', 'Ocean freight 40HC', 2, 2550)], [ln('EXPORT DECLARATION', 1, 380, 'SET'), ln('SEA FREIGHT 20GP', 2, 3960)]) == {'EXPORT DECLARATION': 'a', 'SEA FREIGHT 20GP': 'b'})
check('… nothing for a fee that has no such one', maybe([q('a', 'Customs clearance', 1, 350, 'SET')], [ln('PORT STORAGE', 3, 360, 'DAY')]) == {})
check('… nothing when two could be it', maybe([q('a', 'Ocean freight 40HC', 1, 2550), q('b', 'Ocean freight 45HC', 1, 2700)], [ln('SEA FREIGHT 20GP', 1, 1900)]) == {})
check('… and a fee that is taken is not offered', maybe([q('a', 'LSS', 2, 130)], [ln('LSS', 2, 260), ln('LSF', 2, 300)]) == {} and maybe([q('a', 'LSS', 2, 130)], [ln('LSF', 2, 300)]) == {'LSF': 'a'})

# ── as many at the same price in another word for what is counted needs no reason ──
seal = q('a', 'Seal fee', 2, 35)
need = lambda u, n, net: V._user_exception_needed({**(x := dict(ln('SEAL FEE', n, net, u), quoteRowId='a', matchBasis='name')), 'flags': V.evaluate_fee(x, seal)}, seal)      # noqa: E731
check('"2 SET", "1 LOT" of "2 CONT" at the same total', not any(need(*a) for a in (('SET', 2, 70), ('LOT', 1, 70), ('SHIPMENT', 1, 70), ('PCS', 2, 70))))
check('… another price, or kilos, still does', need('SET', 2, 80) and need('KG', 2, 70) and need('SET', 1, 35))
check('a unit alone never makes two unknown names one fee', not V.compatible_uom('CNTR', 'BL', 2, 2, 60, 60))


# ── what was quoted for each row ──
def shares(Q, L):
    for x in L:
        x.update(quoteRowId=Q['id'], matchBasis='name')
        x['flags'] = V.evaluate_fee(x, Q)
    return [V.part_price(x, Q, L) for x in L], [V.part_says(x, Q, {}, L) for x in L]


T = q('a', 'THC', 2, 800)
p, s = shares(T, [ln('THC', 1, 800), ln('THC', 1, 850)])
check('two boxes, one dearer: only that one is the person\u2019s to explain', p == [800, 800] and s[0].startswith('1 of 2 CONT, at the quoted rate') and s[1] == '', (p, s))
p, s = shares(T, [ln('THC', 1, 800) for _ in range(3)])
check('three boxes: what was quoted goes to the first two', p == [800, 800, 0] and s[0] and s[1] and not s[2], (p, s))
p, s = shares(q('a', 'Customs clearance', 1, 700, 'SHIPMENT'), [ln('CUSTOMS CLEARANCE', 1, 350, 'SHIPMENT') for _ in range(2)])
check('two rows that are the whole price: no difference, and the system writes it', p == [350, 350] and s == ['The 2 rows together are what was quoted.'] * 2, (p, s))
p, s = shares(q('a', 'Port storage', 5, 100, 'DAY'), [ln('STORAGE', 3, 300, 'DAY'), ln('STORAGE', 3, 300, 'DAY')])
check('six days of five: the sixth is the difference', p == [300, 200] and s[0] and not s[1], (p, s))
check('one container of two that is cheaper is held against the price of one', V.part_price(ln('THC', 1, 700), T) == 800 and V.part_price(ln('THC', 2, 1500), T) is None)
check('a fee quoted as one price with others in it has no part', V.part_price(ln('THC', 1, 700), dict(T, includes=['B/L'])) is None)

# ── the same row twice on the paper ──
src = Path(SC.__file__).read_text(encoding='utf-8')
check('rows that read the same are a doubt only when the fees do not add up to the printed amount', "and not adds:flag('DUPLICATED_LINE_EVIDENCE'" in src)

print(f'1D85: {ok} passed, {bad} failed')
sys.exit(1 if bad else 0)
