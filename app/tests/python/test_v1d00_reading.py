"""1D00 · Quotations written in sentences and invoices in layouts not seen before. Made-up quotations and invoices only
(tests/fixtures/quotes_in_words.json, invoices_unfamiliar.json: synthetic names, places and numbers).
Quotations: every fee named in a sentence, a chat message or a list is a fee with its price, unit and currency; a price for
the whole job is ONE lump sum with what it covers and leaves out; two lorry or container sizes are alternatives; a price
that landed in no fee is reported (unread). Invoices: number, date, supplier, fees and totals. A scan's sentence with one
wide space is one sentence. The page says all of it: the lump-sum banner, "See details", the Analysis button."""
import base64
import json
import os
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP / 'backend'), str(APP)]
os.environ.setdefault('BM_SERVERLESS', '1')
for k in ('ANTHROPIC_API_KEY',):
    os.environ.pop(k, None)
P = F = 0


def check(name, ok, info=''):
    global P, F
    if ok:
        P += 1
    else:
        F += 1
        print('FAIL', name, '<-', str(info)[:700])


import ai_quote_read as A  # noqa: E402
import quote_text_read as Q  # noqa: E402

FX = APP / 'tests' / 'fixtures'
read = lambda p: (APP / p).read_text(encoding='utf-8')


def line(l):
    return dict(name=l.get('type') or l.get('description') or '', rate=l.get('rate'), unit=l.get('uom') or l.get('unit') or '', cond=l.get('cond') or '',
                alt=bool(l.get('alt')), qty=l.get('qty'), min=l.get('min'), cur=l.get('currency') or 'MYR', incl=l.get('incl') or l.get('includes') or [], note=l.get('note') or '')


def judge(case, rec):
    """What is wrong with a reading ([] = every fee right: name, price, unit, currency, condition, alternative, what it covers)."""
    L, bad, used = [line(l) for l in rec.get('lines') or []], [], set()
    for e in case.get('fees', []):
        rx = re.sub(r'\btan\b', 't[ao]n', e['rx'])                              # (1D45: "Lori 3 tan" is kept as "Lorry 3 ton", so that a job finds it)
        same = [i for i, l in enumerate(L) if i not in used and re.search(rx, l['name'] + ' ' + ' '.join(l['incl']) + ' ' + l['note'], re.I) and (l['rate'] or None) == e['rate']]
        same.sort(key=lambda i: not re.search(rx, L[i]['name'], re.I))
        if not same:
            bad.append(f"missing {e['rx']}={e['rate']}")
            continue
        used.add(same[0])
        l = L[same[0]]
        bad += [f"{l['name']!r}: {k} {l[k]!r}, not {e[k]!r}" for k in ('unit', 'qty', 'min') if e.get(k) and l[k] != e[k]]
        if e['cond'] is not None and l['cond'] != e['cond']:
            bad.append(f"{l['name']!r}: cond {l['cond']!r}, not {e['cond']!r}")
        if e.get('alt', False) is not None and l['alt'] != bool(e.get('alt')):
            bad.append(f"{l['name']!r}: alternative {l['alt']}")
        if l['cur'] != e.get('cur', 'MYR'):
            bad.append(f"{l['name']!r}: {l['cur']}")
        bad += [f"{l['name']!r} does not cover {x}: {l['incl']}" for x in e.get('incl', []) if not any(re.search(r'\b(?:' + x + ')', n, re.I) for n in l['incl'])]
    bad += [f"extra {l['name']!r} {l['rate']}" for i, l in enumerate(L) if i not in used and (l['rate'] or l['cond'] != 'incl')]
    if bool(case.get('lump')) != bool(rec.get('lump')):
        bad.append(f"lump {rec.get('lump')}")
    bad += [f"{x} is not among what is left out: {rec.get('excludes')}" for x in case.get('excl', []) if not any(re.search(x, n, re.I) for n in rec.get('excludes') or [])]
    t = rec.get('quotedTotal') or {}
    if case.get('total') and case['total'] not in (t.get('total'), t.get('before')):
        bad.append(f'total {t}')
    return bad


# ── quotations in words ──────────────────────────────────────────────────────────────────────────────────────────
cases = json.loads((FX / 'quotes_in_words.json').read_text(encoding='utf-8'))
check('165 made-up quotations', len(cases) == 165, len(cases))
for c in cases:
    try:
        bad = judge(c, A.reconcile(A.record_from(Q.reading({'body': c['text'], 'pages': []}))))
    except Exception as e:  # noqa: BLE001
        bad = [repr(e)]
    check('quotation ' + c['id'], not bad, bad)

# the same words from a scanner: a space a little wider than the others does not cut the sentence in two; a real column stays one


def scanned(rows):
    lines = []
    for i, cells in enumerate(rows):
        x, out = 53.0, []
        for t, gap in cells:
            out.append({'t': t, 'x0': x, 'x1': x + len(t) * 4.5})
            x += len(t) * 4.5 + gap
        lines.append({'y': 50 + i * 13, 'cells': out})
    return Q.reading({'pages': [{'ocr': True, 'lines': lines}]})


r = scanned([[('EXAMPLE LOGISTICS SDN BHD', 0)], [('We are agreeable to your request and hereby confirm a', 7), ('flat rate of RM 1,275.00 per shipment', 0)],
             [('covering THC, documentation, EDI, forwarding and trucking within Example Valley.', 0)]])
check('a scanned sentence with a wide space is read as one', len(r['lines']) == 1 and r['lines'][0]['rate'] == 1275 and r.get('lump') and len(r['lines'][0]['includes']) == 5, r)
r = scanned([[('Refer to subject, kindly find freight rate: Example Port C - USD 25/cbm, Example Port D', 7), ('-', 0)], [('USD 32/cbm. Local charges RM 380 per set of B/L.', 0)]])
check('… a dash at the end of the line goes on with the next', [(l['rate'], l['unit']) for l in r['lines']] == [(25, 'CBM'), (32, 'CBM'), (380, 'BL')] and 'Port C' in r['lines'][0]['description'], r['lines'])
r = scanned([[('EXAMPLE LOGISTICS SDN BHD', 0)], [('Rigging works for 1 lot boiler parts', 40), ('RM 32,000.00', 0)], [('The above price is inclusive of:', 0)], [('1. 1 unit 100 ton mobile crane (3 days)', 0)],
             [('2. 8 riggers', 0)], [('3. Safety officer', 0)], [('Exclusion:', 0)], [('1. Ground preparation', 0)]])
check('one price with a list of what it covers under it is a lump sum', r.get('lump') and r['lines'][0]['unit'] == 'LOT' and len(r['lines'][0]['includes']) == 3 and r['excludes'] == ['Ground preparation'], r)
r = scanned([[('Description', 160), ('Rate', 60), ('Unit', 0)], [('Customs clearance', 133), ('280.00', 50), ('set', 0)], [('Haulage to site', 142), ('950.00', 50), ('trip', 0)]])
check('… a table stays a table', [(l['rate'], l['unit']) for l in r['lines']] == [(280, 'SET'), (950, 'TRIP')], r['lines'])

# nothing is lost quietly
rec = A.reconcile(A.record_from({'supplier': 'Example Logistics', 'lines': [{'description': 'Transport', 'rate': 900, 'unit': 'TRIP', 'currency': 'MYR'}]}))
left = Q.left_over('Transport RM 900.00 per trip.\nEscort car RM 350.00 per trip.', rec)
check('a price that is in no fee is reported, a price that is in one is not', '350' in str(left) and '900' not in str([x.get('rate') if isinstance(x, dict) else x for x in left] if left else ''), left)
check('the words for Claude say what to do with sentences, a lump sum and what is not a fee', all(w in A.PROMPT_RECORD.lower() for w in ('sentence', 'lump')) and all(w in A.PROMPT.lower() for w in ('sentence', 'lump')))
check('… and the version changed, so an old reading is not taken for a new one', re.match(r'1D(?:0[0-9]|[1-9])', A.READ_VERSION))

# ── invoices in layouts not seen before ──────────────────────────────────────────────────────────────────────────
import invoice_scanner as SC  # noqa: E402
try:
    import pymupdf
    real = hasattr(pymupdf, 'TOOLS')          # the program's own PDF reader (a stand-in gives the words in another order)
except ImportError:
    real = False
if not real:
    print('invoice layouts skipped: PyMuPDF is not installed')
key = lambda s: re.sub(r'[^A-Z0-9]', '', str(s or '').upper())
for c in json.loads((FX / 'invoices_unfamiliar.json').read_text(encoding='utf-8')) if real else ():
    bad = []
    try:
        inv = SC.scan_pdf(base64.b64decode(c['pdf']), '', True).get('invoices') or []
        i = inv[0] if inv else {}
        if len(inv) != 1 or key(i.get('invoiceRef')) != key(c['no']):
            bad.append(f"{len(inv)} invoices, number {i.get('invoiceRef')!r}")
        if str(i.get('invoiceDate') or '') not in (c['date'], '-'.join(reversed(c['date'].split('/')))):
            bad.append(f"date {i.get('invoiceDate')!r}")
        if c['supplier'] not in str(i.get('supplier') or '').upper():
            bad.append(f"supplier {i.get('supplier')!r}")
        fees = sorted(round(x.get('netRM') or 0, 2) for x in i.get('fees') or [])
        if fees != sorted(c['fees']):
            bad.append(f'fees {fees}')
        s = i.get('summary') or {}
        if s.get('grossRM') != c['total'] and s.get('netRM') not in (c['total'], c['net']):
            bad.append(f'totals {s}')
    except Exception as e:  # noqa: BLE001
        bad = [repr(e)]
    check('invoice ' + c['id'], not bad, bad)

# what real scans taught: nothing right is replaced, nothing is invented from the papers behind an invoice
import invoice_any as IA  # noqa: E402
make = lambda n, d, raw, net, sst, q, u, w: {'description': d, 'netRM': net, 'sstRM': sst, 'warnings': w}
page = ['EXAMPLE FREIGHT SDN BHD', 'TAX INVOICE', 'Invoice No : EF-100234', 'Date : 05/12/2026', 'Description Amount SST Total',
        'Air freight 2,340.80 140.45 2,481.25', 'Fuel surcharge 477.40 28.64 506.04', 'Total SST 169.09', 'Grand Total 2,987.29']
got = IA.improve({'invoiceRef': 'EF-100234', 'invoiceDate': '05/12/2026', 'supplier': 'X', 'summary': {'sstRM': 169.09, 'grossRM': 2987.29},
                  'fees': [{'description': 'AIR FREIGHT', 'netRM': 2340.8}, {'description': 'FUEL SURCHARGE', 'netRM': 477.4}]}, page, make, True)
check('lines that come to the total less its tax stay as they are (the tax column does not take their place)',
      [f['netRM'] for f in got['fees']] == [2340.8, 477.4] and got['summary']['netRM'] == 2818.2, got)
got = IA.improve({'invoiceRef': '', 'invoiceDate': '', 'supplier': 'EXAMPLE INSURANCE', 'summary': {}, 'fees': []},
                 ['EXAMPLE INSURANCE BERHAD', 'PREMIUM DEBIT NOTE', 'Debit Note No. : D18EX0000745', 'Issue Date 23/10/2026', 'Particulars Total Amount', 'Premium 6,332.01', 'Service Tax 506.56', 'Total Premium 6,838.57'], make, True)
check('the debit note behind a known supplier\'s invoice is not a second invoice', not got['fees'] and not got['invoiceRef'], got)
got = IA.improve({'invoiceRef': '', 'invoiceDate': '', 'supplier': '', 'summary': {}, 'fees': []},
                 ['DELIVERY ORDER', 'EXAMPLE HAULAGE SDN BHD', 'No : 55120', 'Date : 04/12/2026', 'Boiler parts 3 packages'], make)
check('a delivery order gives no invoice number, date or supplier', not got['invoiceRef'] and not got['invoiceDate'] and not got['supplier'], got)
check('BoilerMech misread by a scan is still the buyer', all(IA.buyer_line(x) for x in ('BOLLERMECH SDN BHD', 'Boftermech Sdn Bhd', 'BOILERMECH')) and not IA.buyer_line('EXAMPLE BOILER WORKS SDN BHD'))
check('a bill of lading or policy number is not the invoice number', IA.number(['E-INVOICE', 'PORT KLANG OBL NO : KBEX-O050-0417', 'Policy No. : 18EX0000745']) == '', IA.number(['E-INVOICE', 'PORT KLANG OBL NO : KBEX-O050-0417', 'Policy No. : 18EX0000745']))
check('a misread year is no date, an arrival date is not the invoice date', not IA.likely('13/08/2076') and IA.date(['TAX INVOICE', 'ETA DEST. 26/11/2026']) == '')
t = IA.totals(['Sub Total : 947.00', 'SST (6.00%) 947.00 56.82', 'Grand Total (MYR) : 1,003.82'])
check('the tax is a small part of the total', t['net'] == 947 and t['sst'] == 56.82 and t['gross'] == 1003.82, t)
check('a charge\'s name without its code, quantity and the stamp on the paper', IA._name('ABCD SST | Ocean Freight - LCL 1.000 | SHIP') == 'Ocean Freight - LCL' and not IA._wordy('Reo! STOAG a a AP'),
      IA._name('ABCD SST | Ocean Freight - LCL 1.000 | SHIP'))

# ── the pages ────────────────────────────────────────────────────────────────────────────────────────────────────
wb, ja, iv, cob = read('web/quotation_workbench.js'), read('web/job_analysis.js'), read('web/invoice_workbench.js'), read('web/bm_cobalt.css')
check('Map supplier quote says when it is one price for the whole job, and which prices are in no fee', 'function qaLumpHtml(' in wb and 'qa-lump' in read('web/quote_aligner.css'))
check('the text of a quotation is read by the server', "'/api/quotation-board/supplier-quote/text-read'" in read('server.py') and 'supplier-quote/text-read' in wb)
check('Analysis: "See details" for a price of another job, of this job (back to the worksheet, at the fee) and of an invoice',
      'class="ja-see" href=' in ja and 'data-ja="go-fee"' in ja and "b.dataset.ja==='go-fee'" in ja and 'goFee:(rid,sid)=>focusFee(rid,sid)' in wb)
check('the Analysis button is filled, and white on it', '#worksheetPanel #jaOpenBtn{background:#6d4fe0!important;color:#fff!important' in cob)
check('Invoice Intelligence: no "Read by Claude …", "Existing invoice detected" or "Multi-trip invoice" box',
      "title='Existing invoice detected'" not in iv and 'Multi-trip invoice' not in iv and "if(/^\\s*Read by\\b(?! the table's)|every amount read|" in iv)
check('… an invoice already in the system is still refused', 'This invoice number is already recorded' in iv)
qr = read('web/quote_records.js')
check('a quotation still being read when its form is closed does not go into the next form',
      qr.count('if (S.form !== f) return') >= 3 and 'S.form.reading = msg' not in qr)
check('a unit is not the name of a charge', IA._row('6 DAY 48.00 288.00') is None and IA._row('Lorry standby 6 DAY 48.00 288.00')['desc'] == 'Lorry standby', IA._row('Lorry standby 6 DAY 48.00 288.00'))
for n in ('backend/quote_prose.py', 'backend/invoice_any.py'):
    check(n + ' is written in English', not re.search(r'[\u4e00-\u9fff]', read(n)))
print(f'v1D00 reading: {P} passed, {F} failed')
sys.exit(1 if F else 0)
