"""V165A tests: Outlook .msg and Excel .xls reading (no extra packages), supplier e-mails with the quote in the
body / an attachment / a picture, and the packing-list check (why the m³ differ). Offline, nothing is saved."""
import io, json, os, re, struct, subprocess, sys
passed = failed = 0


def check(name, ok, info=''):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print('FAIL', name, '<-', str(info)[:300])


def read(f):
    return open(f, encoding='utf-8').read()


import ole_files
import packing_list
import supplier_document_import as sdi

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fixtures')


# ── a tiny compound-file writer, only to build test e-mails (.msg) ──
def cfb(entries):
    """entries: [(path tuple, bytes or None for a storage)] → OLE2 bytes (all streams in normal sectors)."""
    SS, END, FREE, FATSECT = 512, 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFD
    nodes = [{'name': 'Root Entry', 'type': 5, 'kids': [], 'data': b''}]
    index = {(): 0}
    for path, data in entries:
        parent = index[path[:-1]]
        nodes.append({'name': path[-1], 'type': 2 if data is not None else 1, 'kids': [], 'data': data or b''})
        index[path] = len(nodes) - 1
        nodes[parent]['kids'].append(len(nodes) - 1)
    sectors, fat = [], []
    for n in nodes:
        if n['type'] != 2 or not n['data']:
            n['start'] = END
            continue
        n['start'] = len(sectors)
        d = n['data']
        chunks = [d[i:i + SS].ljust(SS, b'\0') for i in range(0, len(d), SS)]
        for k, c in enumerate(chunks):
            sectors.append(c)
            fat.append(len(sectors) if k < len(chunks) - 1 else END)
    dirs = bytearray()
    for n in nodes:
        e = bytearray(128)
        nm = n['name'].encode('utf-16-le') + b'\0\0'
        e[:len(nm)] = nm
        struct.pack_into('<H', e, 64, len(nm))
        e[66] = n['type']
        e[67] = 1
        struct.pack_into('<III', e, 68, FREE, FREE, FREE)
        struct.pack_into('<I', e, 116, n['start'])
        struct.pack_into('<I', e, 120, len(n['data']))
        dirs += e
    for n in nodes:  # children as a chain of right siblings
        kids = n['kids']
        if kids:
            i = nodes.index(n)
            struct.pack_into('<I', dirs, i * 128 + 76, kids[0])
            for a, b in zip(kids, kids[1:]):
                struct.pack_into('<I', dirs, a * 128 + 72, b)
    dirs = bytes(dirs).ljust(((len(dirs) + SS - 1) // SS) * SS, b'\0')
    dir_start = len(sectors)
    nd = len(dirs) // SS
    for k in range(nd):
        sectors.append(dirs[k * SS:(k + 1) * SS])
        fat.append(len(sectors) if k < nd - 1 else END)
    nfat = 1
    while (len(sectors) + nfat) > nfat * (SS // 4):
        nfat += 1
    fat_start = len(sectors)
    fat += [FATSECT] * nfat
    fat += [FREE] * (nfat * (SS // 4) - len(fat))
    fb = struct.pack('<%dI' % len(fat), *fat)
    for k in range(nfat):
        sectors.append(fb[k * SS:(k + 1) * SS])
    h = bytearray(512)
    h[:8] = ole_files.MAGIC
    struct.pack_into('<HHHHH', h, 24, 0x3E, 3, 0xFFFE, 9, 6)
    struct.pack_into('<I', h, 44, nfat)
    struct.pack_into('<I', h, 48, dir_start)
    struct.pack_into('<I', h, 56, 0)          # cutoff 0: every stream in normal sectors
    struct.pack_into('<II', h, 60, END, 0)
    struct.pack_into('<II', h, 68, END, 0)
    difat = [fat_start + k for k in range(nfat)] + [FREE] * (109 - nfat)
    struct.pack_into('<109I', h, 76, *difat)
    return bytes(h) + b''.join(sectors)


def u16(s):
    return s.encode('utf-16-le')


quote_csv = 'Description,Unit,Rate\nOcean freight Port Klang - Miri,CBM,MYR 305.00\nBill of lading,BL,MYR 50.00\nLow sulphur surcharge,CBM,MYR 49.00\n'.encode()
logo = b'\x89PNG\r\n\x1a\n' + b'\0' * 40
msg = cfb([(('__properties_version1.0',), b'\0' * 32),
           (('__substg1.0_0037001F',), u16('RE: RFQ ST7034 sea freight from door BSB to door Sunrise Mill Miri')),
           (('__substg1.0_0C1A001F',), u16('Aina Binti Ali')),
           (('__substg1.0_5D01001F',), u16('aina@oceanicforwarding.com')),
           (('__substg1.0_1000001F',), u16('Hi Mei Ling,\nPlease find attached our rates.\nRegards,\nAina\nOceanic Forwarding\n')),
           (('__attach_version1.0_#00000000',), None),
           (('__attach_version1.0_#00000000', '__substg1.0_3707001F'), u16('rates.csv')),
           (('__attach_version1.0_#00000000', '__substg1.0_37010102'), quote_csv),
           (('__attach_version1.0_#00000001',), None),
           (('__attach_version1.0_#00000001', '__substg1.0_3707001F'), u16('image001.png')),
           (('__attach_version1.0_#00000001', '__substg1.0_37010102'), logo)])

m = ole_files.read_msg(msg)
check('msg subject / sender / body', m['subject'].startswith('RE: RFQ ST7034') and m['from'] == 'Aina Binti Ali' and 'attached our rates' in m['body'], m)
check('msg attachments', [a['name'] for a in m['attachments']] == ['rates.csv', 'image001.png'] and m['attachments'][0]['data'] == quote_csv, m['attachments'])
try:
    ole_files.read_msg(b'not an e-mail' * 50)
    check('non-OLE rejected', False)
except ole_files.OleError:
    check('non-OLE rejected', True)

r = sdi.extract(msg, 'RE RFQ.msg', store=False, with_pages=True)
check('e-mail upload → sources', r['kind'] == 'email' and len(r['sources']) == 1 and r['sources'][0]['name'] == 'rates.csv', r.get('sources'))
check('e-mail: logo picture skipped', not any(s['name'] == 'image001.png' for s in r['sources']))
check('e-mail: supplier name from the sender', r['senderCompany'] == 'Oceanic Forwarding', r['senderCompany'])
check('e-mail: subject and body kept for the reader', 'ST7034' in r['subject'] and 'attached' in r['body'])
check('sender domain fallback', sdi._sender_company('no name here', 'x@harbourlink.com.my') == 'HARBOURLINK' and sdi._sender_company('', 'a@gmail.com') == '')

# ── .xls (Excel 97-2003) reader and the packing-list check
xa = open(os.path.join(HERE, 'v165a_packing_a.xls'), 'rb').read()
sh = ole_files.read_xls(xa)
check('xls sheets', sh and sh[0][0] == 'LIST' and sh[0][1], [(a, b) for a, b, _ in sh])
rows = sh[0][2]
check('xls text cells', rows[0][0] == 'BOILERMECH SDN. BHD' and str(rows[6][0]) == 'T-1', rows[:7])
check('xls numbers', rows[6][6] == 11000 and abs(rows[6][7] - 6.7) < 1e-9, rows[6])
r = sdi.extract(xa, 'quote.xls', store=False, with_pages=True)
check('xls upload is read (no more “Save As .xlsx”)', r['kind'] == 'excel' and r['pages'][0]['lines'], r.get('kind'))

xb = open(os.path.join(HERE, 'v165a_packing_b.xlsx'), 'rb').read()
A = packing_list.read_file(xa, 'a.xls')['sheets'][0]
check('packing list: packages and counts', A['totals']['packages'] == 5 and A['totals']['lines'] == 3, A['totals'])
check('packing list: “T-3 TO T-5 (3 CRATES)” = 3 crates', [p['n'] for p in A['packages']] == [1, 1, 3], [p['n'] for p in A['packages']])
check('packing list: weight × count', A['totals']['kg'] == 20800, A['totals'])
check('packing list: volume = L × W × H', abs(A['totals']['cbm'] - (6.7 * 1.8 * 2.1 + 6.4 * 1.3 * 1.4 + 1.15 * 1.1 * 1.1 * 3)) < 0.01, A['totals'])
check('packing list: clean sheet has no problems', A['issues'] == [], A['issues'])
check('packing list: header details', A['info'] if 'info' in A else True)
res = packing_list.analyze([('a.xls', xa), ('b.xlsx', xb)])
B = res['lists'][1]
kinds = sorted({i['kind'] for i in B['issues']})
check('packing list: sheet mistakes found', kinds == ['total', 'volume', 'weight'], B['issues'])
check('packing list: wrong total row explained', any('+2,800 kg' in i['text'] for i in B['issues']), B['issues'])
E = res['compare']['explain']
check('compare: bigger list and difference', E['high'] == 'BMWT 0002' and E['low'] == 'BMWT 0001' and abs(E['difference'] - 59.1) < 0.2, E)
check('compare: same drum packed bigger', abs(E['samePackedDifferently'] - 9.6) < 0.2 and res['compare']['sameItems'][0]['flag'], res['compare']['sameItems'][:1])
check('compare: extra scope by component group', E['byCategory'][0][0] == 'Duct / chimney / transition', E['byCategory'])
check('compare: standard packing saving', res['compare']['saving']['BMWT 0002'] > 9, res['compare']['saving'])
check('low-density packages listed', any(p['desc'].startswith('MAIN TRANSITION') for p in B['lowDensity']), B['lowDensity'])
try:
    packing_list.read_file(b'PK\x03\x04garbage', 'x.xlsx')
    check('bad file rejected', False)
except Exception:
    check('bad file rejected', True)

# ── pictures: OCR of a quote screenshot (only where Tesseract is installed)
try:
    import invoice_scanner
    have_ocr = invoice_scanner._tesseract_binary_ready()
except Exception:
    have_ocr = False
if have_ocr:
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGB', (1400, 360), 'white')
    dr = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype('DejaVuSans.ttf', 30)
    except Exception:
        font = ImageFont.load_default()
    dr.rectangle([0, 0, 1400, 60], fill=(24, 58, 80))
    dr.text((20, 12), 'Item            Price        Unit', fill='white', font=font)
    for k, (a, b, c) in enumerate([('Bill of Lading', '50.00', 'SET'), ('Low Sulphur Surcharge', '49.00', 'CBM'), ('Total (MYR)', '99.00', '')]):
        dr.text((20, 90 + k * 70), a, fill='black', font=font)
        dr.text((640, 90 + k * 70), b, fill='black', font=font)
        dr.text((900, 90 + k * 70), c, fill='black', font=font)
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    r = sdi.extract(buf.getvalue(), 'screenshot.png', store=False, with_pages=True)
    txt = ' '.join(c['t'] for l in r['pages'][0]['lines'] for c in l['cells'])
    check('picture read by OCR', r['kind'] == 'image' and 'Lading' in txt and '49.00' in txt, txt)
    check('dark header text is read too', 'Price' in txt, txt)
    # V1C: Supplier Quotes (draft intake) reads a picture of the quotation and an e-mail with it attached
    q = Image.new('RGB', (1654, 900), 'white')
    dq = ImageDraw.Draw(q)
    try:
        f26, f30 = ImageFont.truetype('DejaVuSans.ttf', 26), ImageFont.truetype('DejaVuSans-Bold.ttf', 30)
    except Exception:
        f26 = f30 = ImageFont.load_default()
    dq.text((60, 50), 'SAMPLE FORWARDING SDN BHD', fill='black', font=f30)
    dq.text((60, 100), 'QUOTATION  No: QT-7781   Date: 12/11/2026', fill='black', font=f26)
    dq.text((60, 220), 'No  Description', fill='black', font=f26)
    for x, h in ((820, 'Qty'), (940, 'UOM'), (1100, 'Unit Price'), (1380, 'Amount')):
        dq.text((x, 220), h, fill='black', font=f26)
    for k, (a, qn, u, r_, t_) in enumerate([('Ocean Freight', '2.000', 'CBM', '305.00', '610.00'), ('Terminal Handling Charges', '2.000', 'CBM', '49.00', '98.00'),
                                             ('Documentation Fee', '1.000', 'SET', '35.00', '35.00')]):
        y = 280 + k * 60
        dq.text((60, y), f'{k + 1}   {a}', fill='black', font=f26)
        for x, v in ((820, qn), (940, u), (1100, r_), (1380, t_)):
            dq.text((x, y), v, fill='black', font=f26)
    qb = io.BytesIO()
    q.save(qb, 'PNG')
    qpng = qb.getvalue()
    rp = sdi.extract(qpng, 'quote.png', store=False)
    lines = rp['drafts'][0]['lines'] if rp.get('drafts') else []
    priced = sorted(round(l['total'] or 0, 2) for l in lines if l.get('unitPrice') is not None)
    check('Supplier Quotes: picture of a quotation -> draft lines', rp['kind'] == 'image' and priced == [35.0, 98.0, 610.0]
          and 'SAMPLE FORWARDING' in rp['drafts'][0]['supplier'], (rp.get('kind'), priced, rp.get('drafts', [{}])[0].get('supplier')))
    check('Supplier Quotes: picture drafts say they were read with OCR', any('OCR' in w for w in rp['drafts'][0]['warnings']))
    side = q.rotate(90, expand=True)          # a phone photo stored sideways; EXIF says "turn 90° clockwise"
    ex = side.getexif()
    ex[0x0112] = 6
    sb = io.BytesIO()
    side.save(sb, 'JPEG', exif=ex.tobytes(), quality=92)
    rs = sdi.extract(sb.getvalue(), 'phone.jpg', store=False)
    # a terms-and-conditions page (numbered clauses, no invoice number, no amount) is not a second invoice
    tc = Image.new('RGB', q.size, 'white')
    dt_ = ImageDraw.Draw(tc)
    for k, line in enumerate(['TERMS AND CONDITIONS', '1. All business is transacted subject to standard trading conditions.',
                              '2. Claims must be notified in writing within 7 days.', '3. Interest is charged on overdue accounts.']):
        dt_.text((60, 120 + k * 60), line, fill='black', font=f26)
    pb2 = io.BytesIO()
    q.save(pb2, 'PDF', resolution=200, save_all=True, append_images=[tc])
    import invoice_scanner
    sc2 = invoice_scanner.scan_pdf(pb2.getvalue(), '', True, keep_other=True)   # 1C86: page 1 is titled QUOTATION — kept only when a quotation is read
    sc3 = invoice_scanner.scan_pdf(pb2.getvalue(), '', True)
    check('1C86: in Invoice Intelligence a page titled QUOTATION is left out, not an invoice', not sc3['invoices'] and any(o['kind'] == 'QUOTATION' for o in sc3.get('otherPages') or []), sc3.get('otherPages'))
    check('a terms page is folded into the invoice before it, with a note', len(sc2['invoices']) == 1
          and any('Page 2 has no invoice number' in w for w in sc2['invoices'][0].get('warnings', [])), [(i.get('pages'), len(i['fees'])) for i in sc2['invoices']])
    check('phone photo turned the way the camera held it (EXIF)', sorted(round(l['total'] or 0, 2) for l in rs['drafts'][0]['lines'] if l.get('unitPrice') is not None) == [35.0, 98.0, 610.0])
    try:
        sdi.extract(logo[:8] + b'\0' * 10 if False else (lambda b: (Image.new('RGB', (120, 60), 'white').save(b, 'PNG'), b.getvalue())[1])(io.BytesIO()), 'icon.png', store=False)
        check('Supplier Quotes: an icon is not a quotation', False)
    except ValueError as exc:
        check('Supplier Quotes: an icon is not a quotation', 'too small' in str(exc), exc)
    em = cfb([(('__properties_version1.0',), b'\0' * 32), (('__substg1.0_0037001F',), u16('RE: rates')), (('__substg1.0_0C1A001F',), u16('Sales')),
              (('__substg1.0_5D01001F',), u16('sales@sampleforwarding.com')), (('__substg1.0_1000001F',), u16('Hi, please see the attached quotation.')),
              (('__attach_version1.0_#00000000',), None), (('__attach_version1.0_#00000000', '__substg1.0_3707001F'), u16('quotation.png')),
              (('__attach_version1.0_#00000000', '__substg1.0_37010102'), qpng),
              (('__attach_version1.0_#00000001',), None), (('__attach_version1.0_#00000001', '__substg1.0_3707001F'), u16('image001.png')),
              (('__attach_version1.0_#00000001', '__substg1.0_37010102'), logo)])
    re_ = sdi.extract(em, 'RE rates.msg', store=False)
    check('Supplier Quotes: Outlook e-mail -> a draft per attached quotation (logo skipped)', re_['kind'] == 'email' and len(re_['drafts']) == 1
          and any('quotation.png' in w for w in re_['drafts'][0]['warnings']), (re_.get('kind'), len(re_.get('drafts', []))))
    src = sdi.store_source(qpng, 'quote.png')
    check('the original picture is kept as .png and can be opened again', src['ext'] == '.png' and sdi.source_path(src['sha256'], '.png').exists())
    import quotation_portal
    check('a submission may point at a picture / e-mail original', quotation_portal._source_document(src)['ext'] == '.png')
    try:  # leave no test file behind in the app folder
        sdi.source_path(src['sha256'], '.png').unlink()
        sdi.SOURCE_DIR.rmdir()
    except OSError:
        pass
else:
    print('SKIP picture OCR checks (Tesseract not installed)')

# ── wiring
srv = read('server.py')
check('packing list endpoint', "'/api/quotation-board/packing-list/analyze'" in srv and 'packing_list.analyze(files' in srv)
html = read('web/quotation_workbench.html')
check('packing list moved to the left navigation (not in the quotation editor)', 'packing_list.js' not in html and 'packing_list.css' not in html and os.path.exists('web/quotation_packing_list.html'))
wb = read('web/quotation_workbench.js')
check('e-mail sources in the aligner', 'function qaUseMail' in wb and "d.kind==='email'" in wb and '#qaMailSrc' in wb)
check('fills from the quote', 'function qaFillPlan' in wb and 'sup.equipmentPlan=P.equip.items' in wb and 'sup.sstAmount=String(P.sst.amount)' in wb)
check('undo restores project details', 'meta:JSON.stringify(doc.meta)' in wb and 'if(last.meta)' in wb)
css = read('web/quote_aligner.css')
check('row kind “Check” no longer turns a table row into a flex box', 'label.qa-check{display:flex' in css and '\n.qa-check{' not in css)
check('file picker accepts e-mail, xls and pictures', '.msg' in wb and '.xls,' in wb and '.png' in wb)

print(f'V165A TESTS: {passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
