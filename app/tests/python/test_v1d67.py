"""1D67 · the day a quotation ends is not the day it was written, however the top of the paper is laid out; "View" on a quotation that is there
already says what is different, fee by fee. Synthetic papers only."""
import os
import random
import sys

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
import quote_documents as QD      # noqa: E402
import quote_text_read as T      # noqa: E402

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:500])


HEAD = 'ALPHA FORWARDING EXAMPLE SDN BHD\nQUOTATION\nQuotation No: AF-1\n%s\nFrom: Port Klang\nTo: Surabaya\nOcean Freight 40HC   RM 3,200.00 per CONT\nDocumentation   RM 150.00 per SET\n'
for line, end in (('Date: 28/12/2026     Valid until: 31/01/2027', '2027-01-31'), ('Valid until: 31/01/2027   Date: 28/12/2026', '2027-01-31'),
                  ('Date: 28/12/2026 Validity: 30 days', '2027-01-27'), ('Date: 28/12/2026 Validity: thirty (30) days', '2027-01-27'),
                  ('Date: 28/12/2026\nValidity: 30 days from 1/1/2027', '2027-01-31'), ('Date: 28/12/2026 Validity: 14 days until 11/1/2027', '2027-01-11'),
                  ('Date: 28/12/2026 | Expiry date: 31/01/2027', '2027-01-31'), ('Quotation date 28/12/2026 Terms 30 days Valid till 31.01.2027', '2027-01-31'),
                  ('Validity: 31 Jan 2027     Payment: 30 days\nDate: 28/12/2026', '2027-01-31'), ('Date: 28/12/2026\nValid from 1/1/2027 to 31/01/2027', '2027-01-31')):
    r = T.read_text(HEAD % line)['record']
    check(line.replace('\n', ' // '), (r.get('quoteDate'), r.get('validUntil')) == ('2026-12-28', end), (r.get('quoteDate'), r.get('validUntil')))

# the same facts in any order, one, two or three on a line
random.seed(67)
import pymupdf      # noqa: E402
bad = []
for i in range(40):
    how = random.randrange(4)
    day = lambda y, m, d, k=how: ['%02d/%02d/%d' % (d, m, y), '%d %s %d' % (d, {1: 'Jan', 12: 'Dec'}[m], y), '%02d-%s-%d' % (d, {1: 'Jan', 12: 'Dec'}[m], y), '%02d.%02d.%d' % (d, m, y)][k]      # noqa: E731
    pj = random.choice(['PB0958', 'MP0099T', 'ST0099', 'PO26-0099'])
    F = [random.choice(['Quotation No: ', 'Our Ref: ', 'Ref No: ']) + 'QT-26-0417', random.choice(['Date: ', 'Quotation Date : ']) + day(2026, 12, 28),
         random.choice(['Valid until: ', 'Validity: ', 'Valid till : ', 'Expiry Date: ']) + day(2027, 1, 31), random.choice(['Project: ', 'Project No: ', 'Project Ref : ']) + pj,
         random.choice(['Attn: Mr Alex', 'Payment: 30 days', 'Currency: MYR'])]
    random.shuffle(F)
    d, y, one = pymupdf.open(), 50, random.random() < .4
    p = d.new_page()
    rows = [['ALPHA FORWARDING EXAMPLE SDN BHD'], ['QUOTATION']]
    while F:
        n = random.choice([1, 2, 2, 3])
        rows.append(F[:n])
        F = F[n:]
    for r in rows + [['From: Port Klang'], ['To: Surabaya, Indonesia'], []]:
        for x, t in ([(50, '     '.join(r))] if one else zip((50, 200, 350), r)):
            p.insert_text((x, y), t, fontsize=9)
        y += 14
    for r in [('Description', 'Qty', 'Unit', 'Rate (RM)', 'Amount (RM)'), ("Ocean Freight 40'HC", '2', 'CTR', '3,200.00', '6,400.00'), ('Documentation Fee', '1', 'SET', '150.00', '150.00'), ('Total', '', '', '', '6,550.00')]:
        for x, t in zip((50, 280, 330, 390, 470), r):
            p.insert_text((x, y), t, fontsize=9)
        y += 15
    r = T.read(d.tobytes(), 'a.pdf')['record']
    got = (r.get('quoteRef'), r.get('quoteDate'), r.get('validUntil'), r.get('project'))
    if got != ('QT-26-0417', '2026-12-28', '2027-01-31', pj):
        bad.append((got, rows[2:]))
check('the number, the two days and the project of 40 papers in any order', not bad, bad[:3])

# 1D68: label and value in four columns; the label of the next line is not a port
d = pymupdf.open()
p = d.new_page()
for i, r in enumerate([('ALPHA FORWARDING EXAMPLE SDN BHD',), ('QUOTATION',), ('Ref No', 'QT-26-0417', 'Date', '28 Dec 2026'), ('Origin:', 'Boilermech, Subang', 'Destination:', 'Jakarta, Indonesia'), ('Equipment:', '2 x 40HC', 'Project No:', 'PB0958')]):
    for x, t in zip((50, 130, 320, 400), r):
        p.insert_text((x, 50 + 16 * i), t, fontsize=9)
for i, r in enumerate([('Description', 'Qty', 'Unit', 'Rate (RM)', 'Amount (RM)'), ('Ocean Freight 40HC', '2', 'CTR', '3,200.00', '6,400.00'), ('Documentation Fee', '1', 'SET', '150.00', '150.00'), ('Total', '', '', '', '6,550.00')]):
    for x, t in zip((50, 280, 330, 390, 470), r):
        p.insert_text((x, 150 + 15 * i), t, fontsize=9)
r = T.read(d.tobytes(), 'a.pdf')['record']
check('the label of the next line is not a port', not r.get('pol') and not r.get('pod') and (r['origin'], r['destination'], r['project'], r['quoteRef']) == ('Boilermech, Subang', 'Jakarta, Indonesia', 'PB0958', 'QT-26-0417'),
      [r.get(k) for k in ('pol', 'pod', 'origin', 'destination', 'project', 'quoteRef')])

# the route of an invoice on one line
import invoice_scanner as IS      # noqa: E402
for line, want in (('Origin: Boilermech, Subang   Destination: Jakarta, Indonesia', ('Boilermech, Subang', 'Jakarta, Indonesia')), ('POL: PORT KLANG POD: KUCHING, SARAWAK', ('PORT KLANG', 'KUCHING, SARAWAK')),
                   ('From: Subang To: Penang', ('Subang', 'Penang')), ('Origin: Subang Equipment: 2 x 40HC', ('Subang', '')), ('DESTINATION: JAKARTA, INDONESIA   ORIGIN: BOILERMECH, SUBANG', ('BOILERMECH, SUBANG', 'JAKARTA, INDONESIA'))):
    o = IS.detect_shipping_context(['BETA SHIPPING EXAMPLE SDN BHD', 'TAX INVOICE', line, 'Terms: 30 days'])
    check('invoice: ' + line, (o['origin'], o['dest']) == want, (o['origin'], o['dest']))

# 1D68: "valid until 15 Jan" has no year on it: the first such day after the date of the paper
for dated, said, want in (('28 Dec 2026', 'Valid until: 15 Jan', '2027-01-15'), ('30/12/2026', 'Valid till 31/1', '2027-01-31'), ('28 Dec 2026', 'Validity: Jan 2027', '2027-01-31'),
                          ('28 Dec 2026', 'Rates valid from 1st to 31st Jan', '2027-01-31'), ('5 Nov 2026', 'valid from 1st to 30th Nov', '2026-11-30'), ('10 Jun 2026', 'Sah sehingga 30 Jun', '2026-06-30'),
                          ('28 Dec 2026', 'Validity: until 15 Nov', ''), ('28 Dec 2026', 'Validity: 7 days', '2027-01-04'), ('28 Dec 2026', 'Valid until 15 January 2027', '2027-01-15')):
    r = T.read_text('Vega Forwarding Example Sdn Bhd\nQUOTATION\nQuotation No: VF-88\nDate: %s\n%s\nFrom: Boilermech, Subang To: Jakarta, Indonesia\n'
                    'Ocean freight 40HC 2 CONT 2,000.00 4,000.00\nTotal RM 4,000.00\n' % (dated, said))['record']
    check('validity: %s on %s' % (said, dated), (r.get('validUntil') or '') == want, r.get('validUntil'))

read = lambda p: open(os.path.join(ROOT, p), encoding='utf-8').read()      # noqa: E731
js = read('web/quote_records.js')
check('View compares with the quotation on the form', 'peekDiff(x, peekWith(x))' in js and 'What is different' in js)
check('for another project it can be saved at once', 'Save it for ${o.now} too' in js)
check('a price in a workbook is not broken', '<td class="w">2,200.00</td>' in QD._rows([['Sigma Lorry Example', '2,200.00']]))
check('the coverage of the sources is told by a new process too', 'make_js(root)' in read('backend/source_coverage_v86.py'))
print('test_v1d67: %d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)

