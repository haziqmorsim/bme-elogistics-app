"""1C59: the "high fence" vehicle kind and the approval e-mails of Quotation and AI Verification.
Synthetic data only (placeholder numbers such as PB1234 and DO-EX-0001, made-up plates and pictures).
"""
import io
import json
import os
import re
import sys
import uuid
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
DBTEST = os.environ.get('BM_V157A_DB_TESTS') == '1'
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



# ── the page and its routes ──────────────────────────────────────────────────────────────────────────────────────
check('the larger map opens on the main page when the card is inside a frame', "window.top!==window" in read('web/bm_places.js') and 'window.BMPlaces={big,' in read('web/bm_places.js'))
check('the larger map fetches the drawn route again when only the figures were kept', 'drawable(r)' in read('web/bm_places.js') and 'route(a,b).then(full' in read('web/bm_places.js'))

# ── high fence lorry (Python and the browser read it the same way) ───────────────────────────────────────────────
import trip_requests as tr   # noqa: E402
hf = tr.lorry('High fence lorry 10T 24ft')
check('"high fence" is its own kind', hf['kind'] == 'highfence' and hf['tonnes'] == 10 and hf['feet'] == 24, hf)
check('Malay: "lorry pagar tinggi 10 tan"', tr.lorry('lorry pagar tinggi 10 tan 24ft')['kind'] == 'highfence' and tr.lorry('lorry pagar tinggi 10 tan')['tonnes'] == 10)
check('an open lorry does not serve a high fence request', tr.lorry_fits(hf, tr.lorry('open lorry 10T 24ft'))[0] == 0)
check('a high fence lorry serves a high fence request', tr.lorry_fits(hf, tr.lorry('high fence lorry 10T 24ft'))[0] >= 90)
check('a high fence lorry can do an open lorry job', tr.lorry_fits(tr.lorry('lorry 10T 24ft'), hf)[0] >= 90)
check('the browser copy knows it too', "['highfence'," in read('web/bm_lorry.js') and "if(a==='highfence')return null" in read('web/bm_lorry.js'))

check('a plain lorry order is served by a curtain sider or a box van; high fence still needs high fence', tr.lorry_fits(tr.lorry('10T 24ft lorry'), tr.lorry('curtain sider 10T 24ft'))[0] >= 90 and tr.lorry_fits(tr.lorry('10T 24ft lorry'), tr.lorry('box van 10T 24ft'))[0] >= 90 and tr.lorry_fits(hf, tr.lorry('curtain sider 10T 24ft'))[0] == 0 and "(b==='curtain'||b==='boxvan'))return 5" in read('web/bm_lorry.js'))

if not DBTEST:
    print('SKIP database checks (set BM_V157A_DB_TESTS=1 with a TEST database)')
else:
    # ── approval e-mails: the person who sends, the manager and the COO hear about each step ─────────────────────
    import sqlite3
    import workflow_notify as wn
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute('CREATE TABLE bm_users(id INTEGER PRIMARY KEY, username TEXT, display_name TEXT, email TEXT, role TEXT, permissions TEXT, active INTEGER)')
    for pid, n, role, perm in ((1, 'Uma', 'user', '{"verification":"edit","quotation":"edit"}'), (2, 'Max', 'manager', '{"verification":"edit","quotation":"edit"}'),
                               (3, 'Cora', 'coo', '{}'), (4, 'Ada', 'admin', '{}')):
        conn.execute('INSERT INTO bm_users VALUES(?,?,?,?,?,?,1)', (pid, n.lower(), n, n.lower() + '@example.test', role, perm))
    U, M, C, A = 1, 2, 3, 4

    def told(kind, stage, actor_id, prev=None):
        return {p['id'] for p in wn.recipients(conn, kind, stage, U, actor_id, prev, include_actor=True) if p['email'] and not p['why'].startswith('admin')}
    for kind, send, approve, review in (('verification', 'MANAGER_REVIEW', 'COO_APPROVED', 'COO_REVIEWED'), ('quotation', 'Manager Review', 'Finalized', 'COO Reviewed')):
        check(kind + ': sent to the manager → the user and the manager', told(kind, send, U) == {U, M}, told(kind, send, U))
        check(kind + ': the manager approves → user, manager and COO', told(kind, approve, M, send) == {U, M, C}, told(kind, approve, M, send))
        check(kind + ': the COO reviews → user, manager and COO', told(kind, review, C, approve) == {U, M, C}, told(kind, review, C, approve))
    check('administrators get no approval e-mail', A not in told('quotation', 'Finalized', M, 'Manager Review'))

# 1C59c · Start a quotation: tidy equipment filters, live counts, new quotations appear at once
qwb = read('web/quotation_workbench.js'); qcss = read('web/quotation_templates.css')
check('equipment grouped: containers grid, lorries, lifting, other', all(x in qwb for x in ('function qtEqHtml', '>Containers<', 'Lorries &amp; trailers', 'Cranes &amp; lifting', 'Sea · air · other', 'qt-box-row')))
check('long lists fold with "+ n more"', 'data-qt-more' in qwb and 'QT_OPEN' in qwb)
check('counts follow the other filters; empty choices dimmed', 'function qtFacetCounts' in qwb and "classList.toggle('zero'" in qwb and '.qt-chip.zero' in qcss)
check('picked filters shown on top with Clear all', 'qt-pill' in qwb and 'data-qt-clear="all"' in qwb)
check('filters keep their scroll and the search keeps focus', "const keep=$('#qtBody .qt-filters')?.scrollTop" in qwb and 'f.scrollTop=keep' in qwb)
check('a save or delete makes the cached list stale', 'QT.prefetched=null;LIB_INFO_AT=0' in qwb)
check('opening always checks with the server (made a minute ago appears)', 'qtSig(had)===qtSig(index)' in qwb)
check('cards show 8 equipment tags at most (+n)', 'qt-tag-more' in qwb and 'eqAll.slice(0,8)' in qwb)
check('phone: filters fold behind one button', 'data-qt-ftoggle' in qwb and '.qt-filters:not(.open) .qt-group' in qcss)
check('new files loaded', re.search(r'quotation_workbench\.js\?v=1C(59|[6-9]\d)', read('web/quotation_workbench.html')) and re.search(r'quotation_templates\.css\?v=1C(59|[6-9]\d)', read('web/quotation_workbench.html')))

print('V1C59 TESTS: %d passed, %d failed' % (P, F))
sys.exit(1 if F else 0)
