"""1C51 tests: shared search and filters (lanes never shown on other pages, quick filters stay on the page, the
"Filters on" bar), Ollie's look-ups for suppliers and periods, invoice dates read with look-alike digits, the rescue
read only on a turned scan, striped registers. Synthetic data only."""
import datetime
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


# ── shared search and filters ───────────────────────────────────────────────────────────────────────────────────
idx = read('index.html')
check('lanes only on the Journey page', "const onJourney=typeof ACTIVE_VIEW!=='string'||ACTIVE_VIEW==='journey'" in idx
      and "$('timelineShell').classList.toggle('hide',!onJourney||filtered.length===0)" in idx
      and "$('emptyAll').classList.toggle('hide',!onJourney||filtered.length>0)" in idx)
check('quick filters keep the Data table or Insights', "chooseView(['journey','table','insights'].includes(ACTIVE_VIEW)?ACTIVE_VIEW:'journey')" in idx)
check('filters bar loaded', bool(re.search(r'bm_filters_1c51\.js\?v=1C(51|[5-9]\d)', idx)))   # 1C70: newer stamp
fb = read('bm_filters_1c51.js')
check('filters bar sits under the search box', ".workspace>section.main>.searchbar" in fb and 'anchor.after(bar)' in fb)
check('filters bar only on the pages that share the filters', "new Set(['journey', 'table', 'insights'])" in fb)
for key in ("'search'", "'shipment'", "'invoice'", "'cost'", "'origin'", "'destination'", "'service'", "'fee'", "'status'",
            "'qty'", "'uom'", "'weight'", "'date'", "'stages'", "'supplierOptions'", "'containerOptions'", "'bmSizeOptions'", "'bmTonOptions'"):
    check('filters bar knows ' + key, key in fb)
check('a chip clears its own filter and tells the page', "dispatchEvent(new Event('input'" in fb and "dispatchEvent(new Event('change'" in fb)
check('clear all uses the page reset', "($('resetBtn') || $('resetTop'))?.click()" in fb)
check('the bar repaints after every render', 'render = function () { const out = before.apply(this, arguments); queue(); return out; }' in fb)
check('the bar counts the records left', 'RECORDS.filter(r => matches(r)).length' in fb and 'fee records' in fb)
check('chip text is escaped', 'esc(x.label)' in fb and 'esc(x.value)' in fb)
css = read('bm_nav_1c50.css')
check('shared search hidden on Manage Fees and Master list',
      re.search(r'body:is\(\[data-bm-view="manage"\],\[data-bm-view="master"\]\) \.workspace>section\.main>:is\(\.search-context,\.presetrow,\.searchbar,#bmActiveFilters(?:,\.controlbar)?\)\{display:none!important\}', css))   # 1C53: + .controlbar
check('filters bar styles, light and dark', '#bmActiveFilters .baf-chip{' in css and 'html[data-theme="dark"] body #bmActiveFilters .baf-chip' in css)
check('registers striped and highlighted', 'tr:nth-child(even) > td{background:color-mix(in srgb,var(--bm-mod,#0d9488) 3.5%' in css and 'tr:hover > td{background:' in css)

# ── Ollie: suppliers and periods ───────────────────────────────────────────────────────────────────────────────────
import ai_agent  # noqa: E402
import ai_tools  # noqa: E402

T = datetime.date(2026, 12, 5)
P = lambda q: ai_agent.period(q, T)
check('period: a month', P('How much did we pay in October?') == ('2026-10-01', '2026-10-31', 'October 2026'), P('in October'))
check('period: a month not yet this year is last year', P('fees in December')[0] == '2026-12-01' and ai_agent.period('fees in December', datetime.date(2026, 3, 1))[0] == '2025-12-01')
check('period: month and year', P('Oct 2025 charges')[:2] == ('2025-10-01', '2025-10-31'))
check('period: ISO month', P('2026-09 invoices')[:2] == ('2026-09-01', '2026-09-30'))
check('period: last month', P('what did we spend last month')[:2] == ('2026-11-01', '2026-11-30'))
check('period: this month to date', P('costs this month')[:2] == ('2026-12-01', '2026-12-05'))
check('period: this year to date', P('total this year')[:2] == ('2026-01-01', '2026-12-05'))
check('period: last year', P('spend last year')[:2] == ('2025-01-01', '2025-12-31'))
check('period: a quarter', P('fees in Q3')[:2] == ('2026-07-01', '2026-09-30') and P('Q4 2025 total')[:2] == ('2025-10-01', '2025-12-31'))
check('period: this quarter to date', P('this quarter total')[:2] == ('2026-10-01', '2026-12-05'))
check('period: a range of months', P('from August to October 2026')[:2] == ('2026-08-01', '2026-10-31'))
check('period: a year', P('in 2025 how much')[:2] == ('2025-01-01', '2025-12-31'))
check('period: "may" as a word is not May', P('May I see the THC fees?') is None)
check('period: May as a month', P('fees in May')[:2] == ('2026-05-01', '2026-05-31'))
check('period: none', P('Explain the THC fee') is None)


class Ctx:
    def __init__(self, journey=True):
        self.journey = journey

    def can(self, m):
        return self.journey or m != 'journey'

    def fee_records(self):
        rows = []
        for i, (sup, day, amt) in enumerate([('ACME', '2026-10-03', 100.0), ('ACME', '2026-11-04', 250.0), ('ZQX', '2026-10-05', 80.0),
                                             ('GO', '2026-10-06', 60.0), ('Example Haulage', '2026-09-07', 40.0)]):
            rows.append({'id': i + 1, 'supplier': sup, 'invoiceDate': day, 'netRM': amt, 'sstRM': None, 'grossRM': None,
                         'code': '02B', 'stage': '02', 'service': 'Inland', 'project': 'XP100%dT' % i, 'description': 'Transport'})
        return rows

    def quotations(self):
        return []


c = Ctx()
check('suppliers named', ai_agent.suppliers_named(c, 'How much did we pay Acme in October?') == ['ACME'])
check('short names only as printed', ai_agent.suppliers_named(c, 'can we go over the zqx invoices') == [])
check('several suppliers', set(ai_agent.suppliers_named(c, 'Compare GO and ZQX last month')) == {'GO', 'ZQX'})
check('longer names in any case', ai_agent.suppliers_named(c, 'what did example haulage charge') == ['Example Haulage'])
check('no fee access, no supplier look-up', ai_agent.suppliers_named(Ctx(journey=False), 'ACME in October') == [])
steps, refs = [], {}
blk = ai_agent.prefetch(c, 'How much did we pay ACME in October 2026?', steps, refs)
check('money question for a supplier and month is looked up first',
      steps and steps[0]['tool'] == 'search_fees' and steps[0]['input'] == {'limit': 10, 'date_from': '2026-10-01', 'date_to': '2026-10-31', 'supplier': 'ACME'}, steps)
data = json.loads(blk.split('\n', 2)[2].rsplit('\n</lookup>', 1)[0]) if blk else {}
check('the look-up has the total and the months', data.get('count') == 1 and data.get('totalNetRM') == 100.0 and data.get('byMonth') == [{'month': '2026-10', 'lines': 1, 'netRM': 100.0}], data)
steps = []
ai_agent.prefetch(c, 'Total fees last month', steps, {})
check('a period alone is looked up too', len(steps) == 1 and steps[0]['input'].get('date_from') and 'supplier' not in steps[0]['input'], steps)
steps = []
check('no money words, no look-up', ai_agent.prefetch(c, 'Who is ACME?', steps, {}) == '' and steps == [])
steps = []
ai_agent.prefetch(c, 'Is Q-12 cheaper than what ACME charged in October?', steps, {})
check('a named record still comes first', steps == [] or steps[0]['tool'] == 'get_quotation', steps)
r = json.loads(ai_tools.run(c, 'search_fees', {'supplier': 'ACME'}))
check('fee search totals by month, oldest first', r.get('byMonth') == [{'month': '2026-10', 'lines': 1, 'netRM': 100.0}, {'month': '2026-11', 'lines': 1, 'netRM': 250.0}], r.get('byMonth'))
check('Ollie told about periods and months', 'byMonth (NET per invoice month)' in ai_agent.SYSTEM and 'say which dates you used' in ai_agent.SYSTEM)
check('the system prompt still says the day in words', isinstance(ai_agent._today(), str) and re.match(r'[A-Z][a-z]+day \d{2} [A-Z][a-z]+ \d{4}$', ai_agent._today()))

# ── OCR: dates with look-alike digits, rescue read only on a turned scan ──────────────────────────────────────────
import invoice_scanner as sc  # noqa: E402

for raw, want in (('INVOICE DATE > L9/MAY/2026', '19/05/2026'), ('DATE : I1/O5/2O26', '11/05/2026'), ('|7/11/2026', '17/11/2026'),
                  ('3O/09/2026', '30/09/2026'), ('L9/JUL/2026', '19/07/2026'), ('28/09/2026', '28/09/2026'), ('12-JUL-26', '12/07/2026'),
                  ('19 May 2026', '19/05/2026')):
    check('date read: ' + raw, sc.ddmmyyyy(raw) == want, sc.ddmmyyyy(raw))
check('a date with no digit in the day is not guessed', sc.ddmmyyyy('IO/IO/2026') == '')
check('words are not turned into dates', sc.ddmmyyyy('Lot 875 Jalan Subang') == '')
src = (ROOT / 'backend' / 'invoice_scanner.py').read_text(encoding='utf-8')
check('rescue read only on a turned scan after the 300 dpi re-read',
      'def _rescue_read(page,i,method,parsed,only_if_turned=False):' in src and 'if only_if_turned and not angle:' in src
      and 'parsed=_rescue_read(page,i,method,parsed,only_if_turned=_hr is not None)' in src)

print(f'1C51: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
