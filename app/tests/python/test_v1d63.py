"""1D63 · the project number on a quotation, wherever the supplier writes it, and nothing that only looks like one"""
import sys
from pathlib import Path
A = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(A / 'backend'), str(A)]
import project_no
import quote_project as Q

n = bad = 0


def check(what, ok, info=''):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print('FAIL', what, repr(info)[:200])


for line, want in [('Project : PB0958', 'PB0958'), ('PROJECT NO : PB-0958', 'PB0958'), ('Project Code: pb0958', 'PB0958'), ('Project : Example Mill (PB0958)', 'PB0958'), ('Project : Example Mill, Kulim - PB 0958', 'PB0958'), ('Proj. No : ST0099', 'ST0099'),
                   ('Your Ref : PB0958', 'PB0958'), ('Customer Ref : ST-0099', 'ST0099'), ('RE: QUOTATION FOR SHIPMENT TO SURABAYA (PB0958)', 'PB0958'), ('PO No : PO26-0099', 'PO26-0099'), ('P/O No. PO26-0099', 'PO26-0099'), ('PO No : 26-0099', 'PO26-0099'), ('Project No : MT 0099', 'MT0099'), ('Project : MT0099', 'MT0099'), ('Projek : PB0958', 'PB0958'),
                   ('Project : PBO958', 'PB0958'), ('Project No : BM2601', 'BM2601'), ('Project : PB0958 & PB0959', 'PB0958 & PB0959'), ('Project : PB0958/0959', 'PB0958 & PB0959'), ('Project | : PB0958', 'PB0958'), ('Cargo for PB0958, 5000 kg', 'PB0958')]:
    got = Q.find([line])
    check(line, project_no.key(got) == project_no.key(want), got)
for line in ['Our Ref : QT-26120', 'Tel : 03-5161 2233', 'Account No : PB 123456', 'Vessel : MP 1234 STAR', 'SST No : B16-1809-32000123', 'waiting ST 100 per hour', 'weight MP 1234 kg', 'P.O. Box 12345 Kuala Lumpur', 'Project site : Kulim', 'Project No.: 12 months', 'Rate ST 1500.00', 'PO No : 4500012345', 'Project : PT 1234 Kulim', 'Project : Lot 5678 Jalan Example', 'Project : Example Mill, 09000 Kulim', 'Project address : 12345 Kulim', 'rate per MT 1200', 'Project : PLO 456']:
    check('no number: ' + line, Q.find([line]) == '', Q.find([line]))
for v, want in [('LOT 1234, JALAN EXAMPLE', ''), ('KILANG SAWIT KULIM', ''), ('PT 1234 MUKIM KULIM', ''), ('42000 KULIM, KEDAH', ''), ('4500012345', ''), ('PB 0958', 'PB0958'), ('ST0099 / EXAMPLE MILL', 'ST0099'), ('MP0099T', 'MP0099T'), ('MT 0099', 'MT0099'), ('PO26-0099', 'PO26-0099'), ('PB0958 & PB0959', 'PB0958 & PB0959'), ('', ''), (None, '')]:
    check('1D64 the field holds a number, never an address: %s' % v, Q.clean(v) == want, Q.clean(v))
check('the subject and the name of the file', Q.find([], 'RE: RFQ PB0958 door to door') == 'PB0958' and Q.find([], '', ['nova_PB-0958_rev1.pdf']) == 'PB0958' and Q.find([], '', ['PB0958&PB0959.pdf']) == 'PB0958 & PB0959')
check('what stands beside "Project" is surer than the name of the file', Q.find(['Project : PB0958'], '', ['PB0940.pdf']) == 'PB0958')
check('two different numbers in the text: left to the person', Q.find(['cargo of PB0958', 'as for PB0940 before']) == '')

import io
import quote_text_read as R
try:
    from reportlab.pdfgen import canvas
except ImportError:
    canvas = None
if canvas:
    def pdf(head):
        b = io.BytesIO(); c = canvas.Canvas(b, pagesize=(595, 842)); y = 800                          # noqa: E702
        for x, s in [(40, 'NOVA FREIGHT EXAMPLE SDN BHD'), (250, 'QUOTATION'), (40, 'To: Boilermech Sdn Bhd'), (40, head), (40, 'Port of Loading : Port Klang'), (40, 'Port of Discharge : Surabaya, Indonesia')]:
            c.drawString(x, y, s); y -= 18                                                            # noqa: E702
        for r in [('Description', 'Rate (RM)', 'Amount (RM)'), ('Ocean Freight 40HC', '4,200.00', '4,200.00'), ('B/L Fee', '150.00', '150.00'), ('', 'Total', '4,350.00')]:
            for x, s in zip((40, 330, 460), r):
                c.drawString(x, y, s)
            y -= 16
        c.save()
        return b.getvalue()
    for head, name, want in [('Customer Ref : PB 0958', 'a.pdf', 'PB0958'), ('Attn: Ms Alex', 'quote PB0958.pdf', 'PB0958'), ('Attn: Ms Alex', 'quote.pdf', '')]:
        rec = R.read(pdf(head), name)['record']
        check('a quotation read: %s, %s' % (head, name), (rec.get('project') or '') == want and [l['rate'] for l in rec['lines']] == [4200, 150], (rec.get('project'), rec['lines']))
src = (A / 'backend/project_no.py').read_text(encoding='utf-8')
check('the list of the numbers says where the newest quotation goes', "'quoteRoute'" in src and "x.pop('_q')" in src)
check('no Chinese in the new file', not any('\u4e00' <= ch <= '\u9fff' for ch in (A / 'backend/quote_project.py').read_text(encoding='utf-8')))
print('%d passed, %d failed' % (n - bad, bad))
sys.exit(1 if bad else 0)
