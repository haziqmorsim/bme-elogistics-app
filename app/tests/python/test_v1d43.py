"""1D43 · scanning: e-mails (tables, crossed out prices, pasted pictures, threads, files inside, two quotations in one) and PDFs (descriptions
over several lines, merged cells, e-mails printed to PDF). Synthetic data, offline, nothing is stored, the AI is never asked."""
import io
import os
import re
import struct
import sys
import zipfile
from email.message import EmailMessage

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
sys.path[:0] = [os.path.join(ROOT, 'backend'), ROOT]
for k in list(os.environ):
    if 'ANTHROPIC' in k or k.startswith('BM_AI') or 'DATABASE_URL' in k:
        os.environ.pop(k)
import ai_quote_read as A
import eml_files
import mail_html
import mail_parts
import ole_files
import quote_documents
import quote_text_read as Q

passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:500])


SIGN = '<p>Best regards,</p><p>Alex Example</p><p>Nova Example Freight Sdn. Bhd.</p><p>RM 1203, 12/F, Block A, Jalan Contoh, 41200 Klang</p><p>Tel: 03-3000 1234 ext 105</p>'
FROM = 'Alex Example <alex@novaexamplefreight.example.com>'
US = 'Lily <lily@boilermech.example>'


def table(rows):
    return '<table border="1">' + ''.join('<tr>' + ''.join('<td><p>%s</p></td>' % c for c in r) + '</tr>' for r in rows) + '</table>'


def head(who, sent, subject, names=('From', 'Sent', 'To', 'Subject')):
    return '<div><p><b>%s:</b> %s<br><b>%s:</b> %s<br><b>%s:</b> x@example.com<br><b>%s:</b> %s</p></div>' % (names[0], who.replace('<', '&lt;'), names[1], sent, names[2], names[3], subject)


def mail(html, files=(), sender=FROM, subject='RE: RFQ sea freight Port Klang to Kuching', plain=''):
    e = EmailMessage()
    e['From'], e['To'], e['Subject'], e['Date'] = sender, US, subject, 'Tue, 15 Dec 2026 10:20:00 +0800'
    e.set_content(plain or re.sub('\t', '\n\n', ole_files._html_to_text(html)))
    if html:
        e.add_alternative('<html><body>' + html + '</body></html>', subtype='html')
    for name, kind, data, cid in files:
        a, b = kind.split('/')
        e.add_attachment(data, maintype=a, subtype=b, filename=name, **({'cid': '<%s>' % cid} if cid else {}))
    return e.as_bytes()


def got(blob, name='q.eml', **kw):
    r = A.read_saving(blob, name, **kw)
    return r, [(l['type'], l['rate'], l['uom'], l.get('currency') or 'MYR') for l in r['record']['lines'] if l.get('rate')]


def has(lines, *want):
    left = list(lines)
    for name, rate, unit in want:
        x = next((l for l in left if abs(l[1] - rate) < .006 and name.lower() in l[0].lower() and l[2] == unit), None)
        if not x:
            return False
        left.remove(x)
    return not left


def picture(w, h, words=()):
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (w, h), 'white')
    d = ImageDraw.Draw(im)
    for i, t in enumerate(words):
        d.text((20, 20 + 30 * i), t, fill='black')
    b = io.BytesIO()
    im.save(b, 'PNG')
    return b.getvalue()


# ── the page of an e-mail as a person sees it ──
T = lambda h: mail_html.read(h)[0]      # noqa: E731
check('a cell with two paragraphs stays one cell, an empty one keeps its place', T('<table><tr><td><p>One</p><p>two</p></td><td></td><td>5.00</td></tr></table>') == 'One two\t\t5.00')
check('a unit beside three rows is said for each, a figure is not', T('<table><tr><td rowspan=2>per container<td>THC<td>450.00<td rowspan=2>1,000.00<tr><td>Seal<td>50.00</table>') == 'per container\tTHC\t450.00\t1,000.00\nper container\tSeal\t50.00',
      T('<table><tr><td rowspan=2>per container<td>THC<td>450.00<td rowspan=2>1,000.00<tr><td>Seal<td>50.00</table>'))
check('fees one under another in one cell are rows', T('<table><tr><td>Freight<br>THC</td><td>RM 900.00<br>RM 450.00</td></tr></table>') == 'Freight\tRM 900.00\nTHC\tRM 450.00')
check('a table that lays the page out is no table', T('<table><tr><td><table><tr><td>THC</td><td>450.00</td></tr></table></td></tr></table>') == 'THC\t450.00')
check('crossed out and hidden words are left out', T('<p>RM <s>1,500.00</s> 1,350.00<span style="display:none">9</span><span style="text-decoration:line-through">8</span></p>') == 'RM 1,350.00', T('<p>RM <s>1,500.00</s> 1,350.00</p>'))
check('columns lined up with spaces are kept', T('<pre>THC      450.00   per container</pre>') == 'THC      450.00   per container')
check('an item with its own number is not numbered twice', T('<ol><li>a. Insurance</li><li>Rate</li></ol>') == 'a. Insurance\n2. Rate', T('<ol><li>a. Insurance</li><li>Rate</li></ol>'))
check('the place of a pasted picture is kept', mail_html.PIC_RX.findall(T('<p>See<img src="cid:a@b"></p>')) == ['a@b'] and mail_html.clean(T('<p>See<img src="cid:a@b"></p>')) == 'See')

# ── quotations written in e-mails ──
FEES = table([['Description', 'Unit', 'Rate (RM)'], ['Ocean freight', '20ft', '1,480.00'], ['THC', '20ft', '450.00'], ['B/L fee', 'BL', '150.00']])
WANT = [('Ocean', 1480, 'CONT'), ('THC', 450, 'CONT'), ('B/L', 150, 'BL')]
r, L = got(mail('<p>Dear Lily,</p>' + FEES + SIGN))
check('a table; the room number of the address (RM 1203) is no price', has(L, *WANT) and 'nova' in r['record']['supplier'].lower(), L)
r, L = got(mail('<p>Ocean freight : <s>RM 1,500.00</s> <b>RM 1,350.00</b> per 20ft</p><p>THC : RM 450.00 per 20ft</p>' + SIGN))
check('the old price crossed out is not read', has(L, ('Ocean', 1350, 'CONT'), ('THC', 450, 'CONT')), L)
r, L = got(mail('<p>FYI, see below.</p><p>Lily</p><p>T: +603-8000 9137 (ext 136)</p>' + head(FROM, 'Friday, 11 December 2026 9:05 AM', 'RFQ') + '<p>Dear Lily,</p>' + FEES + '<p>Valid until 31/12/2026</p>' + SIGN, sender=US, subject='FW: RFQ'))
check('forwarded: the quotation under "see below", its own date and supplier', has(L, *WANT) and r['record']['quoteDate'] == '2026-12-11' and r['record']['validUntil'] == '2026-12-31', (L, r['record']['quoteDate']))
r, L = got(mail('<p>FYI</p>' + head(FROM, '2026\u5e7412\u670811\u65e5 9:05', 'RFQ', ('\u53d1\u4ef6\u4eba', '\u53d1\u9001\u65f6\u95f4', '\u6536\u4ef6\u4eba', '\u4e3b\u9898')) + FEES + SIGN + head(US, '2026\u5e7412\u670810\u65e5 9:05', 'RFQ', ('\u53d1\u4ef6\u4eba', '\u53d1\u9001\u65f6\u95f4', '\u6536\u4ef6\u4eba', '\u4e3b\u9898')) + '<p>Budget RM 9,999.00</p>', sender=US, subject='FW: RFQ'))
check('the heads of a Chinese mail program are heads too: our budget is no fee', has(L, *WANT), L)
r, L = got(mail('<p>Dear Lily,</p><p>We can extend the validity until 31 January 2027. Rates remain the same.</p>' + SIGN + head(FROM, 'Monday, 9 November 2026 9:12 AM', 'RE: RFQ') + FEES + '<p>Validity: 30 November 2026</p>' + SIGN))
check('a validity extended in the newer message counts', has(L, *WANT) and r['record']['validUntil'] == '2027-01-31', (L, r['record']['validUntil']))
r, L = got(mail('<p>Hi</p><p><b>LCL</b></p><p>Ocean freight RM 120.00/CBM</p><p>B/L RM 150.00/set</p><p><b>FCL 20GP</b></p><p>Ocean freight RM 1,250.00/container</p><p>B/L RM 150.00/set</p>' + SIGN))
check('"LCL" and "FCL 20GP" over their fees: each fee says which, none is lost', has(L, ('Ocean freight (LCL)', 120, 'CBM'), ('B/L (LCL)', 150, 'SET'), ('Ocean freight (20GP)', 1250, 'CONT'), ('B/L (20GP)', 150, 'SET')), L)
r, L = got(mail(table([['Route', 'Ocean freight', 'THC', 'B/L fee', 'Haulage'], ['Port Klang - Kuching', 'RM 1,250.00', 'RM 450.00', 'RM 180.00', 'RM 900.00']]) + SIGN))
check('fees side by side over one line of prices', sorted(x[1] for x in L) == [180, 450, 900, 1250] and any('Haulage' in x[0] for x in L), L)
r, L = got(mail('', plain='Dear Lily,\n\nOcean freight          RM 1,250.00   per container\nTHC                    RM   450.00   per container\n\nBest regards,\nAlex Example\nNova Example Freight Sdn. Bhd.\n'))
check('a plain message lined up with spaces', has(L, ('Ocean', 1250, 'CONT'), ('THC', 450, 'CONT')), L)

# ── which pictures and files belong to it ──
logo, old = picture(200, 70), picture(900, 700, ['Old price 1,700.00'])
thread = '<p>Dear Lily,</p>' + FEES + SIGN + '<img src="cid:logo@1">' + head(FROM, 'Monday, 9 November 2026 9:12 AM', 'RE: RFQ') + '<p>Dear Lily,</p><p>THC RM 500.00 per 20ft</p><img src="cid:old@1">'
m = eml_files.read(mail(thread, [('image001.png', 'image/png', logo, 'logo@1'), ('image002.png', 'image/png', old, 'old@1')]), 'q.eml')
v = mail_parts.view(m)
check('the logo and the picture of the older message are left out', v['files'] == [] and v['told'] and sorted(v['left']) == ['image001.png', 'image002.png'], v)
r, L = got(mail(thread, [('image001.png', 'image/png', logo, 'logo@1'), ('image002.png', 'image/png', old, 'old@1')]))
check('so nothing of it goes to the AI, and only the new prices are read', r['readBy'] == 'text' and has(L, *WANT) and not any(b['type'] == 'image' for b in A._blocks_for(mail(thread, [('i.png', 'image/png', old, 'old@1')]), 'q.eml')), L)
new = mail('<p>Dear Lily, please see the new rates:</p><img src="cid:new@1">' + SIGN + '<img src="cid:logo@1">' + head(FROM, 'Monday, 9 November 2026 9:12 AM', 'RE: RFQ') + FEES, [('image001.png', 'image/png', logo, 'logo@1'), ('image003.png', 'image/png', old, 'new@1')])
v = mail_parts.view(eml_files.read(new, 'q.eml'))
check('prices pasted as a picture over an older quotation: the picture is the quotation', [a['name'] for a in v['files']] == ['image003.png'] and v['at'] == 0, v)
B = A._blocks_for(new, 'q.eml')
check('the AI sees the picture where it was pasted, the older message after it and called old', [b['type'] for b in B][:3] == ['text', 'image', 'text'] and 'Older messages' in B[-1]['text'] and '1,480.00' in B[-1]['text'] and '1,480.00' not in B[0]['text'], [b.get('text', '')[:60] for b in B])

import pymupdf as fitz


def pdf(lines, size=10, rules=(), pw=''):
    d = fitz.open()
    p = d.new_page()
    for x, y, t in lines:
        p.insert_text((x, y), t, fontsize=size)
    for a, b, c, e in rules:
        p.draw_line((a, b), (c, e), width=.7)
    return d.tobytes(**({'encryption': fitz.PDF_ENCRYPT_AES_256, 'user_pw': pw, 'owner_pw': pw} if pw else {}))


def quote(ref, fees, total=True):
    out = [(50, 50, 'NOVA EXAMPLE FREIGHT SDN BHD'), (50, 70, 'QUOTATION'), (50, 90, 'Quotation No: ' + ref), (50, 105, 'Date: 10/12/2026'), (50, 120, 'Valid until: 31/12/2026'), (50, 135, 'POL: Port Klang'), (50, 150, 'POD: Kuching, Sarawak'),
           (50, 180, 'Description'), (300, 180, 'Unit'), (380, 180, 'Qty'), (440, 180, 'Rate (RM)'), (510, 180, 'Amount')]
    y = 200
    for n, u, q, x in fees:
        out += [(50, y, n), (300, y, u), (380, y, str(q)), (440, y, format(x, ',.2f')), (510, y, format(x * q, ',.2f'))]
        y += 16
    return pdf(out + ([(50, y + 6, 'Total'), (510, y + 6, format(sum(q * x for _n, _u, q, x in fees), ',.2f'))] if total else []))


ONE = quote('NX-2612-01', [('Ocean freight', 'Container', 2, 1480), ('THC', 'Container', 2, 450), ('B/L fee', 'B/L', 1, 150)])
TWO = quote('NX-2612-02', [('Trucking to site', 'Trip', 1, 2300), ('Crane at site', 'Day', 1, 1800)])
TERMS = pdf([(50, 60 + 18 * i, t) for i, t in enumerate(['STANDARD TRADING CONDITIONS', '1. Our liability does not exceed RM 5,000.00 per shipment.', '2. Payment within 30 days, interest 1.5% per month.'] * 6)])
P = 'application/pdf'
r, L = got(mail('<p>Please see our quotation attached.</p>' + SIGN, [('Terms.pdf', P, TERMS, ''), ('Quote.pdf', P, ONE, '')]))
check('conditions attached before the quotation do not hide its route and dates', has(L, ('Ocean', 1480, 'CONT'), ('THC', 450, 'CONT'), ('B/L', 150, 'BL')) and r['settled'] and r['record']['origin'] == 'Port Klang' and r['record']['quoteDate'] == '2026-12-10', (L, r['record']['origin']))
check('… and the page can say what was read', r['mail']['from'] == ['Terms.pdf', 'Quote.pdf'] or r['mail']['from'] == ['Quote.pdf'], r['mail'])
r, L = got(mail('<p>In short:</p><p>Ocean freight : RM 1,480.00</p><p>THC : RM 450.00</p><p>B/L fee : RM 150.00</p>' + SIGN, [('Quote.pdf', P, ONE, '')]))
check('the same prices in the message and in its file are one quotation', len(L) == 3 and r['settled'], L)
z = io.BytesIO()
with zipfile.ZipFile(z, 'w') as q:
    q.writestr('docs/Quote.pdf', ONE)
r, L = got(mail('<p>Attached.</p>' + SIGN, [('Quote.zip', 'application/zip', z.getvalue(), '')]))
check('a quotation inside a .zip', len(L) == 3 and r['settled'], L)
r, L = got(mail('<p>Pls see.</p>', [('Quote.eml', 'application/octet-stream', mail('<p>Attached.</p>' + SIGN, [('Quote.pdf', P, ONE, '')]), '')], sender=US))
check('an e-mail attached to an e-mail, with the file in it', len(L) == 3 and r['settled'], L)
import docx
d = docx.Document()
d.add_paragraph('Quotation No: NX-2612-09')
t = d.add_table(rows=0, cols=3)
for row in (['Description', 'Unit', 'Rate (RM)'], ['Ocean freight', 'Container', '1,480.00'], ['B/L fee', 'B/L', '150.00']):
    for c, x in zip(t.add_row().cells, row):
        c.text = x
b = io.BytesIO()
d.save(b)
r, L = got(mail('<p>Attached.</p>' + SIGN, [('Quote.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', b.getvalue(), '')]))
check('a Word file in an e-mail', has(L, ('Ocean', 1480, 'CONT'), ('B/L', 150, 'BL')) and r['record']['quoteRef'] == 'NX-2612-09', L)

both = mail('<p>Two quotations attached.</p>' + SIGN, [('Sea.pdf', P, ONE, ''), ('Site.pdf', P, TWO, '')])
r, L = got(both, split=True)
check('two quotations in one e-mail are told apart, not read into one', [x['name'] for x in r['mail']['several']] == ['Sea.pdf', 'Site.pdf'] and L == [], r['mail'])
check('… and each can be asked for as the file it is', mail_parts.part(eml_files.read(both, 'q.eml'), 1) == (TWO, 'Site.pdf'))
try:
    A.read_saving(mail('<p>Attached.</p>' + SIGN, [('Secret.pdf', P, pdf([(50, 50, 'x')], pw='abc'), '')]), 'q.eml')
    check('a file with a password in the e-mail is said', False)
except ValueError as e:
    check('a file with a password in the e-mail is said', 'Secret.pdf' in str(e) and 'password' in str(e), e)

# ── an Outlook e-mail (.msg) with an e-mail attached, and HTML kept in RTF ──
src = open(os.path.join(ROOT, 'tests/python/test_v165a.py'), encoding='utf-8').read()
exec(src[src.index('def cfb('):src.index('quote_csv =')])      # noqa: S102 — the small compound-file writer of that test
inner = '__attach_version1.0_#00000000', '__substg1.0_3701000D'
MSG = cfb([(('__properties_version1.0',), b'\0' * 32), (('__substg1.0_0037001F',), u16('FW: Quotation')), (('__substg1.0_0C1A001F',), u16('Lily')), (('__substg1.0_1000001F',), u16('See attached.')),      # noqa: F821
           (('__attach_version1.0_#00000000',), None), (inner, None), (inner + ('__properties_version1.0',), b'\0' * 24 + struct.pack('<IIQ', 0x00390040, 6, 134053000000000000)),
           (inner + ('__substg1.0_0037001F',), u16('Quotation')), (inner + ('__substg1.0_5D01001F',), u16('alex@novaexamplefreight.example.com')), (inner + ('__substg1.0_0C1A001F',), u16('Alex Example')),      # noqa: F821
           (inner + ('__substg1.0_10130102',), ('<html><body>' + FEES + SIGN + '</body></html>').encode())])
r, L = got(MSG, 'fw.msg')
check('an Outlook e-mail attached to an Outlook e-mail', has(L, *WANT) and r['record']['quoteDate'][:4] == '2025', (L, r['record']['quoteDate']))
walk = ole_files._rtf_walk(r'{\rtf1\ansi\fromhtml1 {\*\htmltag64 <p>}The{\*\htmltag4 \par }\htmlrtf  \htmlrtf0 {\*\htmltag84 <b>}Example Group{\*\htmltag92 </b>}{\*\htmltag72 </p>}}')
check('a line break in the page\'s own source is a space', ole_files._html_to_text(walk[0]) == 'The Example Group', walk)
check('a price crossed out in RTF', ole_files._rtf_walk(r'{\rtf1 RM {\strike 500 }450\par}')[0].strip() == 'RM 450')

# ── PDFs ──
W = ['Ocean freight from port of loading to', 'port of discharge, base rate, subject to', 'space']


def tall(where, boxes=False):
    """A table whose first description is three lines long, the price beside line `where` of it."""
    top = [(50, 60, 'NOVA EXAMPLE FREIGHT SDN BHD'), (50, 80, 'QUOTATION'), (50, 100, 'POL: Port Klang'), (50, 115, 'POD: Kuching, Sarawak'),
           (54, 150, 'Description'), (304, 150, 'Unit'), (384, 150, 'Qty'), (424, 150, 'Rate (RM)'), (494, 150, 'Amount (RM)')]
    y, out, edges = 172, [], [138, 157]
    for names, u, q, x in ((W, 'Container', 2, 1480.0), (['Haulage of laden container from', 'our yard to Port Klang (round trip)'], 'Trip', 2, 900.0), (['B/L fee'], 'B/L', 1, 150.0), (['Seal fee'], 'Container', 2, 35.0)):
        at = y + 12.5 * min(where, len(names) - 1)
        out += [(54, y + 12.5 * i, n) for i, n in enumerate(names)] + [(304, at, u), (384, at, str(q)), (424, at, format(x, ',.2f')), (494, at, format(x * q, ',.2f'))]
        y += 12.5 * (len(names) - 1) + 19
        edges.append(y - 13)
    out += [(54, y, 'Total'), (494, y, '4,980.00')]
    edges.append(y + 6)
    rules = [(50, e, 560, e) for e in edges] + [(x, 138, x, edges[-1]) for x in (50, 300, 380, 420, 490, 560)] if boxes else []
    return pdf(top + out, rules=rules)


for where in (0, 1, 2):
    for boxes in (False, True):
        r, L = got(tall(where, boxes), 'q.pdf')
        check('a description of three lines, its price beside line %d%s: the whole name' % (where + 1, ', in boxes' if boxes else ''),
              r['settled'] and len(L) == 4 and L[0][0].startswith('Ocean freight from port of loading') and L[0][1:3] == (1480, 'CONT') and L[1][0].startswith('Haulage of laden'), L)
u = pdf([(50, 60, 'QUOTATION'), (150, 90, 'Description'), (54, 90, 'Basis'), (350, 90, 'Rate (RM)'), (440, 90, 'Qty'), (490, 90, 'Amount (RM)'), (150, 112, 'Ocean freight'), (350, 112, '1,480.00'), (440, 112, '1'), (490, 112, '1,480.00'),
          (54, 122, 'per container'), (150, 132, 'Seal fee'), (350, 132, '35.00'), (440, 132, '1'), (490, 132, '35.00'), (54, 152, 'per B/L'), (150, 152, 'B/L fee'), (350, 152, '150.00'), (440, 152, '1'), (490, 152, '150.00'), (54, 172, 'Total'), (490, 172, '1,665.00')],
         rules=[(50, y, 560, y) for y in (78, 98, 138, 158, 178)] + [(140, 118, 560, 118)] + [(x, 78, x, 178) for x in (50, 140, 340, 430, 480, 560)])
r, L = got(u, 'q.pdf')
check('a unit in one box beside two rows is the unit of both', has(L, ('Ocean', 1480, 'CONT'), ('Seal', 35, 'CONT'), ('B/L', 150, 'BL')), L)
s = pdf([(50, 60, 'QUOTATION'), (50, 90, 'Ocean freight : RM 1,500.00'), (200, 90, 'RM 1,350.00 per container'), (50, 110, 'THC : RM 450.00 per container')], rules=[(50 + fitz.get_text_length('Ocean freight : ', fontsize=10), 87, 50 + fitz.get_text_length('Ocean freight : RM 1,500.00', fontsize=10), 87)])
r, L = got(s, 'q.pdf')
check('a price crossed out in a PDF is no price', 1500 not in [x[1] for x in L] and 1350 in [x[1] for x in L] and '1,500.00' not in str(A._blocks_for(s, 'q.pdf')[1:]), L)
printed = pdf([(50, y, t) for y, t in zip(range(50, 700, 15), ['Lily', 'From: Lily <lily@boilermech.example>', 'Sent: Wednesday, 16 December 2026 9:00 AM', 'To: Example', 'Subject: FW: RFQ', 'FYI, see below.', 'T: +603-8000 9137 (ext 136)',
                                                                      'From: ' + FROM, 'Sent: Tuesday, 15 December 2026 10:20 AM', 'To: Lily', 'Subject: RFQ sea freight Port Klang to Kuching', 'Dear Lily,'])]
              + [(x, y, t) for y, row in zip(range(235, 400, 15), (['Description', 'Unit', 'Rate'], ['Ocean freight', '20ft', '1,480.00'], ['THC', '20ft', '450.00'])) for x, t in zip((50, 250, 350), row)]
              + [(50, 295, 'Thanks and regards,'), (50, 310, 'Alex Example'), (50, 325, 'https://outlook.example.com/mail/1  1/1')])
r, L = got(printed, 'mail.pdf')
check('an e-mail printed to PDF: the quotation in it, the day it was sent, the route of its subject', has(L, ('Ocean', 1480, 'CONT'), ('THC', 450, 'CONT')) and r['record']['quoteDate'] == '2026-12-15' and r['record']['origin'] == 'Port Klang' and r['record']['destination'] == 'Kuching',
      (L, {k: r['record'].get(k) for k in ('quoteDate', 'origin', 'destination', 'supplier')}))
d = fitz.open(stream=tall(0), filetype='pdf')
d.new_page().insert_text((50, 60), 'Alex Example')
check('a last page with only a name on it is no scan', not any(x['type'] == 'image' for x in A._blocks_for(d.tobytes(), 'q.pdf')) and got(d.tobytes(), 'q.pdf')[0]['settled'])

# ── the page of the kept file ──
page = quote_documents.answer(new, '.eml', 'q.eml', '/f/1')[0].decode()
check('"View document" of an e-mail shows the pictures in their places, not the logo', '<img src="/f/1?part=1"' in page and 'part=0' not in page and '\ue000' not in page, page[-900:])

print('1D43: %d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
