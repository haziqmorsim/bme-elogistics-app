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

read = lambda p: open(os.path.join(ROOT, p), encoding='utf-8').read()      # noqa: E731
js = read('web/quote_records.js')
check('View compares with the quotation on the form', 'peekDiff(x, peekWith(x))' in js and 'What is different' in js)
check('for another project it can be saved at once', 'Save it for ${o.now} too' in js)
check('a price in a workbook is not broken', '<td class="w">2,200.00</td>' in QD._rows([['Sigma Lorry Example', '2,200.00']]))
check('the coverage of the sources is told by a new process too', 'make_js(root)' in read('backend/source_coverage_v86.py'))
print('test_v1d67: %d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
