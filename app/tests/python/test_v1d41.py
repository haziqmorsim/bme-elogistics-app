"""1D41 · an e-mail quotation with one all-in price is read right (the price printed beside the amount does not give it, the SST is on a part
of the price, a fee in rupiah, toll at cost, a year slipped, a long packing list attached); fees hidden for now; the project number is needed;
the supplier's document is kept; the currencies are the same everywhere. Synthetic data only, no call leaves this computer."""
import email.message
import json
import os
import re
import sqlite3
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'backend')]
os.environ['BM_AI_ANSWER_CACHE'] = tempfile.mkdtemp()
os.environ['ANTHROPIC_API_KEY'] = 'test-local'
for k in ('BM_AI_MODEL', 'BM_AI_DISABLED', 'BM_AI_QUOTE_READ', 'BOILERMECH_DATABASE_URL', 'BM_AI_API_URL'):
    os.environ.pop(k, None)
from pathlib import Path                  # noqa: E402
import pymupdf                            # noqa: E402
import ai_agent                           # noqa: E402
import ai_quote_read as A                 # noqa: E402
import audit_actor                        # noqa: E402
import price_requests                     # noqa: E402
import quote_changes as QC                # noqa: E402
import quote_documents as D               # noqa: E402
import quote_records as R                 # noqa: E402
import quote_text_read as Q               # noqa: E402
import supplier_document_import as S      # noqa: E402

P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:600])


def raises(kind, fn):
    try:
        fn()
    except kind as e:
        return str(e)
    return ''


CALLS = []
ai_agent._post = lambda *a, **k: CALLS.append(1) or 1 / 0


# ── the e-mail ──
def packing():
    d = pymupdf.open()
    for n in range(6):
        p = d.new_page()
        p.insert_text((50, 60), f'DRAFT PACKING LIST page {n + 1}', fontsize=12)
        for i in range(30):
            p.insert_text((50, 90 + i * 20), f'Item {n * 30 + i + 1}   Steel frame   2 pcs   {120 + i} kg   {1 + i / 10:.2f} m3', fontsize=9)
    return d.tobytes()


def mail():
    row = lambda *c: '<tr>' + ''.join(f'<td>{x}</td>' for x in c) + '</tr>'
    body = '<html><body><p>Dear Pak Alex,</p><p>Please to quote for shipment by vessel as per revised packing list attached, Ex BSB to</p><p>Example Mill Kalimantan Timur</p><p>Ref : EXF/BM/0011/1226</p><table>' + row('Quantity of Packages', 'Total G/weight (Kgs)', 'Total Volume (M3)', 'Mode of Transport', 'Departure Place', 'Destination Place') \
        + row('120pkgs', '210,400kgs', '512.40m3', 'By Sea', 'Port Klang', 'Tanjung Example Port, Indonesia') + '</table><table>' \
        + row('SERVICE DESCRIPTION', 'UNIT RATE/PER REVENUE TON (RT)', 'TOTAL PRICE') + row('1. Port Klang local handling Charges Full charter shpt', '', '') \
        + row('1.1Inclusive of Forwarding fee, Custom Documentation fee, Internal Haulage, Jetty dues, Ocean Freight Charges, Supply crane', 'Lumsum unit Price For 512.4m3 @Myr610.00/per RT', 'Myr415,044.00') \
        + row('Subject to Sales &amp; Service Tax (SST) rate of 6% on applicable services', '6% on total FOB cost @RM35/per RT', 'Myr 1,076.04') \
        + row('2.2 Import custom clearance at Tanjung Example Port, Indonesia (Optional)', 'RP25 Juta per B/L', '') + row('Total', '', 'Myr416,120.00') \
        + row('3.Marine Insurance / Inland transit insurance', 'Own arrangement', '') + row('4.For DDU delivery any toll gate fee incur will be charge back to client as per receipt.', '', '') \
        + '</table><p>Term &amp; Condition:</p><p>1. PAYMENT CONDITIONS: 30 days upon invoice date.</p><p>validity End Jan 2026.</p><p>Example Freight Services Sdn. Bhd.</p></body></html>'
    m = email.message.EmailMessage()
    m['From'], m['To'], m['Subject'], m['Date'] = 'Alex <alex@examplefreight.example>', 'team@example.com', 'RE: RFQ PB0911 Example Mill', 'Mon, 14 Dec 2026 10:00:00 +0800'
    m.set_content('see the table')
    m.add_alternative(body, subtype='html')
    m.add_attachment(packing(), maintype='application', subtype='pdf', filename='DRAFT PACKING LIST PB0911.pdf')
    return m.as_bytes()


blob = mail()
got = A.read_saving(blob, 'quote.eml')
rec = got['record']
main = [l for l in rec['lines'] if not l.get('cond')]
check("the system proves it: the AI is not asked for the fees", got.get("settled") and got.get("readBy") == "text" and len(CALLS) <= 1, (got.get("settled"), got.get("readBy"), len(CALLS)))   # one short question for the route may be asked
CALLS.clear()
check('one all-in price, as the supplier writes it', len(main) == 1 and main[0]['rate'] == 610 and main[0]['uom'] == 'W/M', main)
check('its volume and weight stay as printed', rec['cargo'].get('cbm') == 512.4 and rec['cargo'].get('kg') == 210400, rec['cargo'])
check('what the price covers goes along', {'Forwarding fee', 'Ocean Freight Charges', 'Supply crane'} <= set(main[0].get('incl') or []), main[0].get('incl'))
e = QC.estimate(rec, rec['cargo'])
check('worked out here: 610 x 512.4, not the amount on the paper', abs(e['fees'] - 312564.00) < .006, e)
check('SST on RM 35 of each RT, as its words say', abs(e['sst'] - 1076.04) < .006 and abs(e['total'] - 313640.04) < .006 and rec['sstPercent'] == 6, e)
check('the check says ours, theirs and the difference', rec['check']['ok'] and rec['check']['mine'] == 313640.04 and rec['check']['theirs'] == 416120.0 and rec['check']['diff'] == -102479.96, rec['check'])
say = ' '.join(x['say'] for x in rec['slips'])
check('what is wrong on the paper is said', 'RM 610.00 x 512.4 W/M is RM 312,564.00. The quotation writes RM 415,044.00.' in say and rec['slips'][0]['paper'] == 415044.0, rec['slips'])
again = A.reconcile(rec)
check('checked once more it is the same', again['check'] == rec['check'] and again['slips'] == rec['slips'] and again['lines'][0]['rate'] == 610, (again['check'], again.get('slips')))


def paper(lines, total, sst=None, pct=None, cargo=None):
    return A.reconcile({'lines': [{'uom': 'SET', 'currency': 'MYR', **l} for l in lines], 'quotedTotal': {'total': total, **({'sst': sst} if sst else {})}, 'sstPercent': pct, 'cargo': cargo or {}})


r = paper([{'type': 'Ocean freight', 'rate': 38.0, 'uom': 'CBM', '_amount': 971.63}, {'type': 'B/L fee', 'rate': 180.0, '_amount': 180.0}], 1151.63, cargo={'cbm': 25.43})
check('one CBM fee multiplied a little wrong: the cargo stays, the fee is 38 x 25.43', r['cargo']['cbm'] == 25.43 and r['lines'][0]['rate'] == 38 and r['check']['mine'] == 1146.34 and r['slips'][0]['right'] == 966.34, (r['cargo'], r['check'], r.get('slips')))
r = paper([{'type': 'CFS charge', 'rate': 38.0, 'uom': 'CBM', '_amount': 76.0}, {'type': 'B/L fee', 'rate': 180.0, '_amount': 180.0}], 256.0, cargo={'cbm': 1.4})
check('charged for a round 2 CBM: that is their price, no mistake', r['check']['ok'] and r['check']['mine'] == 256 and not r.get('slips'), (r['check'], r.get('slips')))
r = paper([{'type': 'Customs clearance', 'rate': 150.0, '_qty': 3, 'qty': 3, '_amount': 480.0}, {'type': 'B/L fee', 'rate': 180.0, '_amount': 180.0}], 660.0)
check('3 sets of RM 150 are RM 450', r['check']['mine'] == 630 and r['slips'][0]['right'] == 450 and r['lines'][0]['qty'] == 3, (r['lines'], r['check'], r.get('slips')))
r = paper([{'type': 'B/L fee', 'rate': 180.0, '_amount': 180.0}, {'type': 'Seal fee', 'rate': 20.0, '_amount': 20.0}], 300.0)
check('the fees are as printed and add up to something else: a doubt, not proven', not r['check']['ok'] and r['check'].get('added') and r['check']['mine'] == 200, r['check'])
r = paper([{'type': 'B/L fee', 'rate': 180.0, '_amount': 180.0, 'sst': True}, {'type': 'Seal fee', 'rate': 20.0, '_amount': 20.0}], 210.8, sst=10.8, pct=6)
check('a paper that is right stays as it is', r['check']['ok'] and abs(r['check']['diff']) < .01 and not r.get('slips'), (r['check'], r.get('slips')))
idr = [l for l in rec['lines'] if l.get('currency') == 'IDR']
check('RP25 Juta is IDR 25,000,000, only if incurred', len(idr) == 1 and idr[0]['rate'] == 25_000_000 and idr[0]['cond'] == 'if', idr)
check('the toll is at cost', any('toll' in l['type'].lower() and l['cond'] == 'cost' for l in rec['lines']), rec['lines'])
check('"End Jan 2026" of a quotation of December 2026 is 2027', rec['validUntil'] == '2027-01-31', rec['validUntil'])
check('the project number, the ports, the term of payment', rec['project'] == 'PB0911' and rec['pol'] == 'Port Klang' and 'Tanjung Example' in rec['pod'] and rec['payment'].startswith('30 days'), {k: rec.get(k) for k in ('project', 'pol', 'pod', 'payment')})
check('what to ask the supplier: the year', len(rec.get('ask') or []) == 1 and '2027' in rec['ask'][0], rec.get('ask'))
check('an RP price in words', Q.rupiah('RP25 Juta per B/L') == 'IDR 25,000,000 per B/L' and Q.rupiah('RP1.5 Miliar') == 'IDR 1,500,000,000' and Q.rupiah('RM 40') == 'RM 40', [Q.rupiah('RP25 Juta per B/L'), Q.rupiah('RP1.5 Miliar')])
check('a packing list without a price is not sent to the AI', A._no_offer(packing(), 'Total Myr416,120.00 Myr415,044.00 unit price') is True, '')

# ── the records ──
FILE = os.path.join(tempfile.mkdtemp(), 'v1d41.sqlite')
R.db = types.SimpleNamespace(connect=lambda *a, **k: sqlite3.connect(FILE, isolation_level=None))    # a database of its own, a file
audit_actor.log_event = lambda *a, **k: None
D._ready.clear()
S.SOURCE_DIR = Path(tempfile.mkdtemp())
ME = {'id': 1, 'displayName': 'Alex Example', 'username': 'alex', 'role': 'manager'}
base = {'supplier': 'Example Freight Sdn Bhd', 'origin': 'Port Klang', 'destination': 'Tanjung Example', 'project': 'PB0911', 'sstPercent': 6, 'cargo': {'cbm': 10}, 'lines': [
    {'type': 'Ocean freight', 'rate': 100, 'uom': 'CBM', 'sst': False}, {'type': 'B/L fee', 'rate': 180, 'uom': 'BL', 'sst': True}, {'type': 'Insurance', 'rate': 95.5, 'uom': 'SHPT', 'sst': False}]}
check('a quotation needs its project number', 'project number' in raises(ValueError, lambda: R.save({**base, 'project': '  '}, ME)), '')
x = R.save(base, ME)
total = lambda r: QC.estimate(r, {'cbm': 10})['total']
check('all fees count', abs(total(x) - (1000 + 180 * 1.06 + 95.5)) < .01, total(x))
h = R.hide(x['id'], [1], True, x['rev'], ME)
check('a hidden fee is kept and not counted', [l['type'] for l in h['lines']] == ['Ocean freight', 'Insurance'] and h['hiddenLines'][0]['type'] == 'B/L fee' and h['hiddenLines'][0]['at'] == 1 and abs(total(h) - 1095.5) < .01, h['lines'])
check('someone with an older page is told', raises(R.Conflict, lambda: R.hide(x['id'], [0], True, x['rev'], ME)) != '', '')
h2 = R.hide(x['id'], [0], True, h['rev'], ME)
check('the last fee stays', 'One fee has to stay' in raises(ValueError, lambda: R.hide(x['id'], [2], True, h2['rev'], ME)), '')
s = R.hide(x['id'], 'all', False, h2['rev'], ME)
check('shown again, each in its place', [l['type'] for l in s['lines']] == ['Ocean freight', 'B/L fee', 'Insurance'] and not s.get('hiddenLines') and abs(total(s) - total(x)) < .001, s['lines'])
h = R.hide(x['id'], [1], True, s['rev'], ME)
ed = R.save({**base, 'id': x['id'], 'rev': h['rev'], 'notes': 'x', 'reason': 'note', 'lines': h['lines'], 'hiddenLines': h['hiddenLines']}, ME)
check('an edit keeps what is hidden', ed['hiddenLines'][0]['type'] == 'B/L fee', ed.get('hiddenLines'))
part = R.save({**base, 'supplier': 'Part Example', 'sstShare': 0.25, 'sstNote': 'on the FOB part', 'slips': rec['slips'] + ['x', {'say': ''}]}, ME)
check('what the paper had wrong is kept with it', [x['say'] for x in part['slips']] == [x['say'] for x in rec['slips']], part.get('slips'))
check('SST on a part of the price is kept', part['sstShare'] == .25 and abs(QC.estimate(part, {'cbm': 10})['sst'] - 180 * .06 * .25) < .01, part.get('sstShare'))
big = R.save({**base, 'supplier': 'Rupiah Example', 'lines': [{'type': 'Customs', 'rate': 40_000_000, 'uom': 'BL', 'currency': 'IDR', 'fx': 1 / 3700}]}, ME)
check('rupiah: large prices and a small rate, not rounded away', abs(QC.estimate(big, {})['total'] - 40_000_000 / 3700) < .01, big['lines'])
old = R.save({**base, 'supplier': 'Old Example', 'project': ''}, ME, need_project=False)
check('an older one without a number gets it in the list', R.set_project(old['id'], ' pb0912 ', old.get('rev'), ME)['project'].upper() == 'PB0912' and 'project number' in raises(ValueError, lambda: R.set_project(old['id'], '', None, ME)), '')

# ── the document ──
f = D.add('record', x['id'], blob, 'quote.eml', ME)
f = D.add('record', x['id'], blob, 'quote.eml', ME)
check('its file is kept once', len(f) == 1 and f[0]['name'] == 'quote.eml' and f[0]['ext'] == '.eml', f)
check('the list says which quotation has one', [len(r['files']) for r in R.listing() if r['id'] == x['id']] == [1] and all('files' in r for r in R.listing()), '')
page, kind, _, inline = D.answer(blob, '.eml', 'quote.eml', '/f', part=None)
text = page.decode('utf8')
check('an e-mail is written out as a page, nothing in it runs', kind.startswith('text/html') and inline and '415,044.00' in text and '<script' not in text.lower() and 'part=' in text, text[:300])
evil = email.message.EmailMessage()
evil['From'], evil['Subject'] = 'a@example.com', '<script>alert(1)</script>'
evil.set_content('<img src=x onerror=alert(1)>')
bad = D.answer(evil.as_bytes(), '.eml', '<b>.eml', '/f')[0].decode('utf8')
check('… whatever is written in it', '<script>' not in bad and '<img src=x' not in bad and '<b>.eml' not in bad, bad[:400])
pdf = packing()
check('a PDF is shown as it is', D.answer(pdf, '.pdf', 'a.pdf', '/f')[:2] == (pdf, 'application/pdf'), '')
check('a Word file is refused', raises(ValueError, lambda: D.add('record', x['id'], b'PK\x03\x04 word/document.xml', 'a.docx', ME)) != '', '')
check('a quotation that is gone takes no file', raises(KeyError, lambda: D.add('record', '0' * 36, blob, 'q.eml', ME)) != '', '')
R.delete(x['id'], ME)
check('deleted: its files are forgotten', D.of('record', x['id']) == [], '')

# ── the currencies ──
web = lambda n: open(os.path.join(ROOT, 'web', n), encoding='utf8').read()
codes = re.findall(r"\['([A-Z]{3})','", web('bm_currency.js').split('const MANY')[0])
form = re.findall(r"'([A-Z]{3})'", re.search(r"const CUR=\[([^\]]+)\]", web('price_form.js')).group(1))
check('the same currencies on the server, in Quote Data and in the supplier’s form', set(codes) == set(price_requests.CURRENCIES) == set(form) and len(codes) == 22 and {'IDR', 'THB', 'VND', 'CNY'} <= set(codes), (len(codes), len(form)))
for n in ('bm_currency.js', 'quote_records.js', 'price_requests.js', 'job_lorry_pick.js', 'quote_record_calc.js'):
    check(n + ': English only', not re.search(r'[\u3400-\u9fff]', web(n)), '')
check('nothing was sent to the AI', not CALLS, len(CALLS))
print(f'{P} passed, {F} failed')
sys.exit(1 if F else 0)
