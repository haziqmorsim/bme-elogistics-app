"""1D20 · Quote Data with many quotations: the country or the state of a place, sent with the lists so that hundreds of routes stand
under their headings; one look for the three tabs; the browser's Back button inside them. Synthetic data only."""
import os
import re
import sys
import time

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


import route_side as rs      # noqa: E402

# ── the country, and in Malaysia the state, of a place as people write it ────────────────────────────────────
for want, texts in {
    ('China', ''): ('Shanghai', 'SHANGHAI, CHINA', 'Port of Ningbo', 'Shenzhen, P.R. China'),
    ('Japan', ''): ('Yokohama', 'Osaka, Japan'),
    ('Thailand', ''): ('Bangkok', 'Hat Yai, Songkhla, Thailand', 'Laem Chabang, Thailand'),
    ('Indonesia', ''): ('Jakarta', 'Surabaya, Indonesia', 'PT Boilermech Indonesia'),
    ('Singapore', ''): ('Singapore', 'Jurong, Singapore'),
    ('Malaysia', 'Penang'): ('Penang', 'Port of Penang', 'Butterworth, Penang', 'Pulau Pinang'),
    ('Malaysia', 'Johor'): ('Johor Bahru', 'JB', 'Pasir Gudang, Johor', '81100 Johor Bahru'),
    ('Malaysia', 'Selangor'): ('Boilermech, Subang', 'Port Klang', 'Pt. Klang', 'Shah Alam, Selangor'),
    ('Malaysia', 'Sarawak'): ('Kuching', 'Kuching, Sarawak'),
    ('Malaysia', 'Sabah'): ('Kota Kinabalu', 'KK'),
    ('Malaysia', 'Kuala Lumpur'): ('KL', 'Kuala Lumpur'),
}.items():
    bad = [(t, rs.where(t)) for t in texts if rs.where(t) != want]
    check(f'{want[1] or want[0]}: {len(texts)} ways of writing a place there', not bad, bad)
check('a place that is not known is left empty, never guessed', all(rs.where(t) == ('', '') for t in ('', None, 'TOWN A', 'Example Site')), [rs.where(t) for t in ('TOWN A', 'Example Site')])
got = rs.places(['Shanghai', 'Shanghai', ' Penang ', 'TOWN A', '', None, 'Kuching'])
check('the places of a list, each once, as they are written; a state only for Malaysia', got == {'Shanghai': ['China'], 'Penang': ['Malaysia', 'Penang'], 'Kuching': ['Malaysia', 'Sarawak']}, got)
t0 = time.time()
many = rs.places([f'{n} Example Road, {c}' for n in range(400) for c in ('Penang', 'Shanghai, China', 'Kuching, Sarawak')])
check('1,200 places in a moment', len(many) == 1200 and time.time() - t0 < 3, (len(many), round(time.time() - t0, 2)))
check('which side of the sea a place is on is what it was', [rs.side(x) for x in ('Penang', 'Kuching', 'Kota Kinabalu', 'Shanghai')] == ['mainland', 'borneo', 'borneo', ''], [rs.side(x) for x in ('Penang', 'Kuching', 'Kota Kinabalu', 'Shanghai')])

# ── the lists carry them ─────────────────────────────────────────────────────────────────────────────────────
srv = read('server.py')
check('the quote records and the lorry quotes are sent with their places', "'records':rows,'places':route_side.places(" in srv and "'places':route_side.places(v for q in kept" in srv)

# ── one look for the three tabs ──────────────────────────────────────────────────────────────────────────────
ui, css = read('web/quote_data_ui.js'), read('web/quote_data_ui.css')
rec, lorry, fixed = read('web/quote_records.js'), read('web/lorry_quotes.js'), read('web/fixed_prices.js')
rview, lview = read('web/request_view.js'), read('web/lorry_view.js')
check('the shared parts load before each of the three pages', all(x in rview for x in ("'quote_data_ui.css'", "'quote_data_ui.js'")) and lview.count("'quote_data_ui.js'") >= 2 and lview.count("'quote_data_ui.css'") == 2)
for name, src in (('Quote records', rec), ('Lorry Quotes', lorry), ('Fixed Prices', fixed)):
    check(f'{name}: the ways of looking at the list, the states, the order and the pages are the shared ones', all(k in src for k in ('UI.views(', 'UI.states(', 'UI.field(', 'UI.pageOf(', 'UI.pager(', 'UI.fit(')), [k for k in ('UI.views(', 'UI.states(', 'UI.field(', 'UI.pageOf(', 'UI.pager(', 'UI.fit(') if k not in src])
check('a route, a supplier and a quotation are pages the browser knows: Back and F5', all("UI.pages('" + k in s and 'NAV.open(' in s and 'NAV.now()' in s for k, s in (('records', rec), ('lorry', lorry))))
check('… also from one tab to the other', 'if (m.tab) m.tab();' in ui and 'tab: () =>' in rec and 'tab:()=>' in lorry)
check('the tab clicked again goes back to the list', 'window.BMQuoteRecords.home()' in rview and 'window.BMLorryQuotes.home()' in lview)
check('the message that asks for new rates is sent as it was changed on the page', "window.BMQuoteData.send(d.lqSend,ta.value" in lorry and 'window.BMQuoteData.send(d.qasksend, b.value' in rec)
check('a price is deleted from its form, asked once more', 'Delete this price for good?' in fixed)
check('what is not used any more is gone from the style sheets', not re.search(r'\.qr-(gantt|kpis|route2|hero2)\b', read('web/quote_records.css')) and not re.search(r'\.lq-(kpis|route2|offers|chart)\b', read('web/lorry_quotes.css')))
check('a laptop: the heading on one line and the names of the fields inside them, so that the list is seen at once', '@media (min-width:900px) and (max-height:820px){' in css)
check('the price chart is drawn as wide as its place after each render', 'UI.plots(host)' in rec and 'UI.plots(S.host)' in lorry)
check('no local name in a request handler hides the module of the supplier form', "'submissions':quotes.all_submissions()" in srv and not re.search(r'^ {20}quotes=', srv, re.M))
teal = re.findall(r'#(?:0d9488|14b8a6|2dd4bf|0891b2|06b6d4|22d3ee|0ea5e9|38bdf8|0284c7|7dd3fc|67e8f9|5eead4)\b', css + read('web/fixed_prices.css') + ui, re.I)
check('no teal, cyan or sky blue', not teal, teal)
print(f'test_v1d20: {P} passed, {F} failed')
sys.exit(1 if F else 0)
