"""V139B: turn a supplier's own quotation document (PDF or Excel) into an editable draft.

Read-only suggestion engine — nothing is saved here except the original file (kept as evidence).
The reviewer checks every line against the original document before the draft becomes a
PENDING_REVIEW supplier submission, and the existing dual-signature approval still applies.
"""
import csv, datetime, hashlib, io, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / 'supplier_quote_sources'
MAX_BYTES = 25 * 1024 * 1024
MAX_LINES = 120
STAGES = {'01', '02', '03', '04', '05', '06', '07', '08'}

_DESC = re.compile(r'\b(desc|description|item|items|particular|particulars|charge|charges|fee|fees|service|services|details?)\b', re.I)
_QTY = re.compile(r'^\s*(qty|quantity|q\'?ty|no\.? of|units?)\s*$|\bqty\b|\bquantity\b', re.I)
_UOM = re.compile(r'^\s*(uom|unit|units|per|basis|unit of measure)\s*$|\buom\b', re.I)
_RATE = re.compile(r'unit\s*(price|rate|cost)|\brate\b|price|cost\s*per|per\s*unit', re.I)
_TOTAL = re.compile(r'\b(amount|total|sub\s*total|line\s*total|net|charges\s*\(?(rm|myr))\b', re.I)
_CONT = re.compile(r'\b(container|equipment|size|type)\b', re.I)
_SKIP = re.compile(r'^\s*(sub\s*total|grand\s*total|total|sst|tax|gst|service\s*tax|nett?\s*total|amount\s*due|remarks?|note|terms?|validity|valid|prepared|approved|signature)\b', re.I)


def _txt(v):
    if v is None:
        return ''
    if isinstance(v, float):
        return ('%.6f' % v).rstrip('0').rstrip('.')
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.strftime('%Y-%m-%d')
    return ' '.join(str(v).split())


def _num(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if v == v else None
    s = str(v).strip().replace(',', '')
    s = re.sub(r'^(RM|MYR|USD|SGD)\s*', '', s, flags=re.I)
    m = re.fullmatch(r'-?\d+(?:\.\d+)?', s)
    return float(s) if m else None


def _iso(value):
    s = _txt(value)
    if not s:
        return ''
    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%d %b %Y', '%d %B %Y', '%d-%b-%Y', '%d-%b-%y', '%d/%m/%y'):
        try:
            d = datetime.datetime.strptime(s[:20].strip(), fmt).date()
            if 2000 <= d.year <= 2050:
                return d.isoformat()
        except ValueError:
            continue
    return ''


def _stage(description, context=''):
    try:
        from invoice_scanner import suggest_code
        code, _reason, _warn = suggest_code(description, context)
    except Exception:
        code = ''
    stage = (code or '')[:2]
    return (stage if stage in STAGES else ''), (code or '')


def _line(desc, qty, uom, rate, total, container='', evidence='', fx=1.0):
    desc = _txt(desc)[:300]
    q = _num(qty)
    r = _num(rate)
    t = _num(total)
    warnings = []
    if q is None or q <= 0:
        if t == 0:
            t = None  # a blank quantity with a 0.00 printed total means "rate only"
        q = round(t / r, 4) if (r and t) else 1.0
        warnings.append('Quantity not stated in the document — check it' if not _txt(qty) else 'Quantity unclear in the document')
    if r is None and t is not None:
        r = t / q if q else t
    if t is None and r is not None:
        t = r * q
    fx = fx or 1.0
    if r is not None:
        r = round(r * fx, 4)
    if t is not None:
        t = round(t * fx, 2)
    if r is not None and t is not None and abs(r * q - t) > 0.05:
        warnings.append('Printed total RM %.2f differs from quantity × rate; using quantity × rate' % t)
        t = round(r * q, 2)
    if r is None:
        warnings.append('Amount not found — enter it from the original document')
    stage, code = _stage(desc, evidence or desc)
    if not stage:
        warnings.append('Choose the operational stage')
    return {'description': desc, 'stage': stage, 'code': code, 'container': _txt(container)[:60],
            'quantity': q, 'uom': (_txt(uom) or 'UNIT')[:35], 'unitPrice': round(r, 2) if r is not None else None,
            'total': round(t, 2) if t is not None else None, 'remarks': '', 'evidence': _txt(evidence)[:240],
            'warnings': warnings}


def _draft(supplier='', project='', ref='', date='', origin='', dest='', lines=(), warnings=(), terms=''):
    lines = [l for l in lines if l['description']][:MAX_LINES]
    return {'supplier': _txt(supplier)[:160], 'project': _txt(project)[:160], 'quotationRef': _txt(ref)[:160],
            'quotationDate': _iso(date), 'origin': _txt(origin)[:160], 'destination': _txt(dest)[:160],
            'terms': _txt(terms)[:1000], 'lines': lines, 'warnings': list(warnings),
            'pricedLines': sum(1 for l in lines if l['unitPrice'] is not None),
            'totalNet': round(sum(l['total'] or 0 for l in lines), 2)}


# ── Excel ──────────────────────────────────────────────────────────────
def _meta_from_rows(rows):
    meta = {}
    pats = {'ref': r'(quot(?:ation|e)?\s*(?:no|ref|number|#)|ref(?:erence)?\s*(?:no)?)',
            'date': r'(quot(?:ation|e)?\s*date|^date)', 'project': r'(project|job)\s*(?:no|number|ref)?',
            'origin': r'(origin|from|pol|port of loading|pickup|collection)', 'dest': r'(destination|to|pod|port of discharge|delivery)',
            'supplier': r'(supplier|vendor|company|from\s*company)', 'valid': r'valid'}
    for row in rows[:40]:
        cells = [_txt(c) for c in row]
        for i, c in enumerate(cells):
            if not c:
                continue
            for key, p in pats.items():
                if key in meta:
                    continue
                m = re.match(r'^\s*' + p + r'\s*[:\-]?\s*(.*)$', c, re.I)
                if not m:
                    continue
                val = m.groups()[-1].strip()
                if not val:
                    val = next((x for x in cells[i + 1:] if x), '')
                if val and len(val) < 120:
                    meta[key] = val
    if 'supplier' not in meta:
        for row in rows[:12]:
            for c in row:
                c = _txt(c)
                if re.search(r'\b(SDN\.?\s*BHD|BHD|PTE\.?\s*LTD|LTD|LIMITED|LOGISTICS?|FREIGHT|SHIPPING|FORWARDING|TRANSPORT|ENTERPRISE|TRADING)\b', c, re.I) and len(c) < 90 and not re.search(r'boilermech', c, re.I):
                    meta['supplier'] = c
                    break
            if 'supplier' in meta:
                break
    return meta


def _parse_generic(rows, sheet_name=''):
    header_i, cols = None, {}
    for i, row in enumerate(rows[:60]):
        cells = [_txt(c) for c in row]
        found = {}
        for j, c in enumerate(cells):
            if not c or len(c) > 60:
                continue
            if 'desc' not in found and _DESC.search(c):
                found['desc'] = j
            elif 'qty' not in found and _QTY.search(c):
                found['qty'] = j
            elif 'uom' not in found and _UOM.search(c):
                found['uom'] = j
            elif 'rate' not in found and _RATE.search(c):
                found['rate'] = j
            elif 'total' not in found and _TOTAL.search(c):
                found['total'] = j
            elif 'cont' not in found and _CONT.search(c):
                found['cont'] = j
        if 'desc' in found and ('rate' in found or 'total' in found):
            header_i, cols = i, found
            break
    if header_i is None:
        return None
    lines, blank = [], 0
    for offset, row in enumerate(rows[header_i + 1:], header_i + 2):
        cells = list(row) + [None] * 12
        desc = _txt(cells[cols['desc']])
        rate = cells[cols['rate']] if 'rate' in cols else None
        total = cells[cols['total']] if 'total' in cols else None
        if not desc:
            blank += 1
            if blank >= 6 and lines:
                break
            continue
        blank = 0
        if _SKIP.match(desc):
            if re.match(r'^\s*(grand\s*total|total|nett?\s*total|amount\s*due)', desc, re.I) and lines:
                break
            continue
        if _num(rate) is None and _num(total) is None:
            continue
        lines.append(_line(desc, cells[cols['qty']] if 'qty' in cols else 1, cells[cols['uom']] if 'uom' in cols else '',
                           rate, total, cells[cols['cont']] if 'cont' in cols else '',
                           'Sheet %s row %d' % (sheet_name, offset) if sheet_name else ''))
    return lines


def _rows_from_xlsx(blob, formats=False):
    import sheet_cells
    return sheet_cells.xlsx_rows(blob, formats)


def _excel_pages(blob, ai=True):
    """1D07: the sheets of a workbook as a person sees them; a price list pasted on an empty sheet as a picture is read as a picture."""
    import quote_pages
    import sheet_cells
    doc = quote_pages.sheet_pages(_rows_from_xlsx(blob, True))
    figures = sum(1 for p in doc['pages'] for l in p['lines'] for c in l['cells'] if re.search(r'\d[.,]\d{2}\b', c['t']))
    if figures < 2:
        for n, data in sheet_cells.pictures(blob)[:3]:
            try:
                got = _pages_for(data, n, ai) if _is_image(data, n.lower()) else None
            except Exception:  # noqa: BLE001 — a picture that cannot be read leaves the sheet as it is
                got = None
            if got and any(re.search(r'\d[.,]\d{2}\b', c['t']) for p in got['pages'] for l in p['lines'] for c in l['cells']):
                for p in got['pages']:
                    doc['pages'].append(dict(p, page=len(doc['pages']) + 1))
                doc['pageCount'] = len(doc['pages'])
    return doc


def extract_excel(blob, name=''):
    if name.lower().endswith('.csv'):
        text = blob.decode('utf-8-sig', errors='replace')
        sheets = [('CSV', [r for r in csv.reader(io.StringIO(text))][:400])]
    else:
        if not blob.startswith(b'PK'):
            raise ValueError('Please upload an .xlsx Excel file (older .xls files: open in Excel and “Save As” .xlsx).')
        # The BoilerMech comparison layout (several suppliers side by side) first.
        try:
            import quotation_excel_import as qx
            comp = qx.parse(blob)
        except Exception:
            comp = None
        if comp and comp.get('suppliers'):
            meta = comp.get('meta') or {}
            drafts = []
            for si, sup in enumerate(comp['suppliers']):
                lines = []
                for sec in comp.get('sections', []):
                    for row in sec.get('rows', []):
                        bid = (row.get('bids') or [])[si] if si < len(row.get('bids') or []) else {}
                        if _num(bid.get('rate')) is None and not _num(bid.get('printedTotal')):
                            continue
                        name = _txt(row.get('name')) or _txt(row.get('description'))
                        lines.append(_line(name, bid.get('qty') or 1, bid.get('uom'), bid.get('rate'), bid.get('printedTotal'),
                                           '', 'Sheet %s row %s' % (comp.get('sheet', ''), row.get('sheetRow', '')), _num(bid.get('fx')) or 1.0))
                if lines:
                    drafts.append(_draft(sup, meta.get('project', ''), '', '', meta.get('origin', ''), meta.get('destination', ''), lines,
                                         ['Comparison workbook: one draft per supplier column. Enter each supplier’s own quotation reference and date.']))
            if drafts:
                return {'kind': 'excel-comparison', 'drafts': drafts}
        sheets = _rows_from_xlsx(blob)
    for sheet_name, rows in sheets:
        lines = _parse_generic(rows, sheet_name)
        if lines:
            meta = _meta_from_rows(rows)
            return {'kind': 'excel', 'drafts': [_draft(meta.get('supplier', ''), meta.get('project', ''), meta.get('ref', ''), meta.get('date', ''),
                                                      meta.get('origin', ''), meta.get('dest', ''), lines,
                                                      ['Read from sheet “%s”. Check every line against the original file.' % sheet_name])]}
    raise ValueError('No fee table found. The sheet needs a description column and a rate or amount column.')


# ── PDF ────────────────────────────────────────────────────────────────
_NUM = r'([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)'


def _from_raw(raw):
    """Best effort: 'DESC  rate  qty  UOM  total' as printed on most supplier quotations."""
    m = re.search(_NUM + r'\s+' + r'([0-9]+(?:\.[0-9]+)?)\s+([A-Z\'"/0-9 ]{1,14}?)\s+' + _NUM + r'(?:\s|$)', raw or '', re.I)
    if not m:
        return None
    rate, qty, uom, total = _num(m.group(1)), _num(m.group(2)), m.group(3).strip(), _num(m.group(4))
    if rate is None or qty is None or total is None or abs(rate * qty - total) > 0.05:
        return None
    return rate, qty, uom, total


def extract_pdf(blob, name=''):
    if not blob.startswith(b'%PDF'):
        raise ValueError('Not a PDF file')
    from invoice_scanner import scan_pdf
    scan = scan_pdf(blob, '', True, keep_other=True)   # 1C86: a quotation's own pages are what is read here
    drafts = []
    for inv in scan.get('invoices', [])[:6]:
        lines = []
        for f in inv.get('fees', []):
            qty, uom, rate, total = f.get('quantity') or 1, f.get('uom') or '', f.get('unitPrice'), f.get('netRM')
            if rate is None and total is None:
                parsed = _from_raw(f.get('rawText', ''))
                if parsed:
                    rate, qty, uom, total = parsed
            elif rate is None and total is not None:
                rate = total / (qty or 1)
            line = _line(f.get('description', ''), qty, uom, rate, total, inv.get('container', '') or '', 'PDF page %s · %s' % (f.get('page', '?'), _txt(f.get('rawText', ''))[:160]))
            if f.get('stage') in STAGES and not line['stage']:
                line['stage'] = f['stage']
                line['warnings'] = [w for w in line['warnings'] if 'stage' not in w]
            line['code'] = f.get('code') or line['code']
            lines.append(line)
        if lines:
            drafts.append(_draft(inv.get('supplier', ''), (inv.get('projectCandidates') or [''])[0] if isinstance((inv.get('projectCandidates') or [''])[0], str) else '',
                                 inv.get('invoiceRef', ''), inv.get('invoiceDate', ''), inv.get('origin', ''), inv.get('dest', ''), lines,
                                 ['OCR suggestion only. Check every amount against the original PDF.'] + list(inv.get('warnings', [])[:3]),
                                 inv.get('invoiceTerms', '')))
    if not drafts:
        raise ValueError('No fee lines were found in this PDF. Try the Excel version of the quotation, or add the lines manually.')
    return {'kind': 'pdf', 'pageCount': scan.get('pageCount'), 'drafts': drafts}


def _picture_pdf(blob):
    """A picture of a quotation as a one-page PDF at about A4 width, so it goes through the scanned-page reader
    (300 dpi grey read, deskew, the 300 dpi second read for weak pages) exactly like a scanned PDF."""
    from PIL import Image
    im = Image.open(io.BytesIO(blob))
    try:
        im.seek(0)
    except Exception:
        pass
    if im.width < 400 or im.height < 200:
        raise ValueError('This picture is too small to hold a rate table (logos and icons are skipped).')
    try:  # phone photos: turn the picture the way the camera held it (EXIF orientation)
        from PIL import ImageOps
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    im = im.convert('RGB')
    out = io.BytesIO()
    im.save(out, 'PDF', resolution=max(72.0, im.width / 8.27))
    return out.getvalue()


def extract_picture(blob, name=''):
    """V1C: Supplier Quotes — a photo / screenshot of the quotation becomes an editable draft (OCR)."""
    try:
        res = extract_pdf(_picture_pdf(blob), name)
    except ValueError as exc:
        if 'No fee lines' in str(exc):
            raise ValueError('No fee lines were found in this picture. Check that the rates are readable (not blurred or cut off), '
                             'or upload the PDF / Excel version of the quotation.')
        raise
    for d in res['drafts']:
        d['warnings'] = ['Read from a picture with OCR — check every amount against the picture.'] + [w for w in d.get('warnings', []) if 'PDF' not in w][:3]
    return {**res, 'kind': 'image'}


def extract_xls(blob, name=''):
    """V1C: an old Excel .xls quotation — read without Excel, like an .xlsx sheet."""
    import ole_files
    for sheet_name, visible, rows in ole_files.read_xls(blob):
        if not visible or not rows:
            continue
        lines = _parse_generic(rows, sheet_name)
        if lines:
            meta = _meta_from_rows(rows)
            return {'kind': 'excel', 'drafts': [_draft(meta.get('supplier', ''), meta.get('project', ''), meta.get('ref', ''), meta.get('date', ''),
                                                      meta.get('origin', ''), meta.get('dest', ''), lines,
                                                      ['Read from sheet “%s”. Check every line against the original file.' % sheet_name])]}
    raise ValueError('No fee table found. The sheet needs a description column and a rate or amount column.')


def _drafts_for(blob, name):
    """One attachment of a supplier e-mail → drafts, or None when it is not a quotation document."""
    low = (name or '').lower()
    if blob.startswith(b'%PDF'):
        return extract_pdf(blob, name)
    if low.endswith(('.xlsx', '.xlsm', '.csv')) or (blob.startswith(b'PK') and not low.endswith(('.docx', '.pptx', '.zip'))):
        return extract_excel(blob, name)
    if low.endswith('.xls') or (blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' and not low.endswith('.msg')):
        return extract_xls(blob, name)
    if _is_image(blob, low):
        from PIL import Image
        try:
            w, h = Image.open(io.BytesIO(blob)).size
        except Exception:
            return None
        if w < 400 or h < 200:      # logos, icons, signature banners
            return None
        return extract_picture(blob, name)
    return None


def extract_email_drafts(blob, name=''):
    """V1C: Supplier Quotes — an Outlook e-mail: every attached PDF / Excel / picture of the quotation becomes a
    draft (two attachments read at a time); the sender's company fills an empty supplier name."""
    import eml_files
    msg = eml_files.read(blob, name)
    atts = msg['attachments'][:12]

    def one(att):
        try:
            return att, _drafts_for(att['data'], att['name']), None
        except Exception as exc:
            return att, None, exc
    if len(atts) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            done = list(pool.map(one, atts))
    else:
        done = [one(a) for a in atts]
    company = _sender_company(msg['body'], msg['fromEmail'])
    drafts, skipped = [], []
    for att, res, exc in done:
        if exc is not None:
            skipped.append('%s: %s' % (att['name'], str(exc)[:120]))
            continue
        for d in (res or {}).get('drafts', []):
            if not d.get('supplier') and company:
                d['supplier'] = company
            d['warnings'] = ['From the e-mail attachment “%s”.' % att['name']] + list(d.get('warnings', []))[:4]
            drafts.append(d)
    if not drafts:
        why = (' Could not read: ' + '; '.join(skipped[:3]) + '.') if skipped else ''
        raise ValueError('No fee lines were found in the attachments of this e-mail (PDF, Excel or a picture of the quotation).' + why +
                         ' If the rates are written in the e-mail text, use Quotation › Import supplier quote and paste the text.')
    return {'kind': 'email', 'subject': msg['subject'][:300], 'from': msg['from'][:120], 'drafts': drafts[:6]}


# what a reviewer can open again: the supplier's own file, as it was uploaded (V1C: pictures, e-mails, old Excel too)
SOURCE_EXT = ('.pdf', '.xlsx', '.xlsm', '.csv', '.xls', '.msg', '.eml', '.png', '.jpg', '.gif', '.bmp', '.tif', '.tiff', '.webp')
SOURCE_TYPES = {'.pdf': 'application/pdf', '.csv': 'text/csv', '.xls': 'application/vnd.ms-excel', '.msg': 'application/vnd.ms-outlook', '.eml': 'message/rfc822',
                '.png': 'image/png', '.jpg': 'image/jpeg', '.gif': 'image/gif', '.bmp': 'image/bmp', '.tif': 'image/tiff',
                '.tiff': 'image/tiff', '.webp': 'image/webp'}


def store_source(blob, name):
    sha = hashlib.sha256(blob).hexdigest()
    ext = Path(name or '').suffix.lower()
    if ext == '.jpeg':
        ext = '.jpg'
    if ext not in SOURCE_EXT:
        ext = ('.pdf' if blob.startswith(b'%PDF') else '.png' if blob[:8] == b'\x89PNG\r\n\x1a\n' else '.jpg' if blob[:3] == b'\xff\xd8\xff'
               else '.msg' if blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' else '.xlsx')
    SOURCE_DIR.mkdir(exist_ok=True)
    path = SOURCE_DIR / (sha + ext)
    if not path.exists():
        path.write_bytes(blob)
    try:
        import cloud_store
        cloud_store.push_later(path, ROOT)
    except Exception:  # noqa: BLE001 — the file is saved here; the 10-minute sync sends it
        pass
    return {'name': _txt(Path(name or ('quotation' + ext)).name)[:160], 'sha256': sha, 'ext': ext, 'size': len(blob)}


def source_path(sha, ext):
    if not re.fullmatch(r'[0-9a-f]{64}', sha or '') or ext not in SOURCE_EXT:
        raise ValueError('Invalid source document')
    p = SOURCE_DIR / (sha + ext)
    if not p.exists():
        try:
            import cloud_store
            cloud_store.ensure_local(p, ROOT)
        except Exception:  # noqa: BLE001
            pass
    if not p.exists():
        raise ValueError('Source document not found')
    return p


IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tif', '.tiff', '.webp')


WORD = 'A Word file cannot be read here. Open it in Word, choose Save as, PDF, and upload the PDF.'
KINDS = 'Upload the supplier quotation as a PDF, Excel (.xlsx / .xls / .csv), an e-mail (.msg / .eml) or a picture of it.'


def is_tiff(blob):
    return blob[:4] in (b'II*\x00', b'MM\x00*')


def tiff_pdf(blob):
    """1D39 · a scan or a fax kept as TIFF, every page of it, as a PDF (only its first page was read, and Claude cannot open a TIFF)."""
    from PIL import Image
    out, im = [], Image.open(io.BytesIO(blob))
    for k in range(min(getattr(im, 'n_frames', 1), 30)):
        im.seek(k)
        out.append(im.convert('RGB'))
    b = io.BytesIO()
    dpi = im.info.get('dpi', (0, 0))[0]
    out[0].save(b, 'PDF', resolution=float(dpi) if 60 <= float(dpi or 0) <= 1200 else 200.0, save_all=True, append_images=out[1:], quality=92)
    return b.getvalue()


def refuse(blob, name=''):
    """1D39 · why this file cannot be read, in words the user can act on; '' when it can be tried. Asked before a file goes to the AI: one with a
    password, a damaged one and an empty page went there first, and cost time and credit for nothing."""
    import eml_files
    low = (name or '').lower()
    if low.endswith(('.docx', '.doc', '.rtf', '.odt')):
        return WORD
    shut = _cannot_open(blob, low)
    if shut:
        return shut
    if blob.startswith(b'%PDF'):
        try:
            import pymupdf as fitz
            with fitz.open(stream=blob, filetype='pdf') as pdf:
                if not any(p.get_text('text').strip() or p.get_images() or p.get_drawings() for p in list(pdf)[:30]):
                    if pdf.is_repaired:
                        return 'This PDF is damaged: perhaps it was not downloaded to the end. Download it again, or ask the supplier to send it again.'
                    return 'This PDF is empty: there is nothing on its page%s. Choose the right file, or ask the supplier to send it again.' % ('' if len(pdf) == 1 else 's')
        except Exception:  # noqa: BLE001 — tried as it is
            pass
        return ''
    if low.endswith('.pdf'):
        return 'This is not a PDF file, although its name says so. Ask the supplier to send it again.'
    known = low.endswith(('.xlsx', '.xlsm', '.xls', '.csv', '.txt')) or blob.startswith(b'PK') or blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' or _is_image(blob, low) or is_tiff(blob) or blob[:4] == b'RIFF'
    return '' if known or eml_files.is_mail(blob, name) else KINDS


def _is_image(blob, low):
    return low.endswith(IMAGE_EXT) or blob[:8] == b'\x89PNG\r\n\x1a\n' or blob[:3] == b'\xff\xd8\xff' or blob[:6] in (b'GIF87a', b'GIF89a')


def _pages_for(blob, name, ai=True):
    """One attached / uploaded document → {'kind', 'pages', ...} for the reviewer's reader, or None. ai=False: scanned pages are
    read by Tesseract, whatever is set up (1D03: the second reader of a scan Claude reads)."""
    import quote_pages
    low = (name or '').lower()
    if blob.startswith(b'%PDF'):
        return {'kind': 'pdf', **quote_pages.pdf_pages(blob, ai=ai)}
    if low.endswith(('.xlsx', '.xlsm')) or (blob.startswith(b'PK') and not low.endswith(('.docx', '.pptx', '.zip'))):
        return {'kind': 'excel', **_excel_pages(blob, ai)}
    if low.endswith('.docx') and blob.startswith(b'PK'):           # 1D43: a Word file in an e-mail
        import word_files
        return {'kind': 'word', **word_files.pages(blob)}
    if low.endswith('.csv'):
        rows = [r for r in csv.reader(io.StringIO(blob.decode('utf-8-sig', errors='replace')))][:400]
        return {'kind': 'excel', **quote_pages.sheet_pages([('CSV', rows)])}
    if low.endswith('.xls') or (blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' and not low.endswith('.msg')):
        import ole_files
        sheets = [(n, rows) for n, visible, rows in ole_files.read_xls(blob, formats=True) if visible and rows]
        return {'kind': 'excel', **quote_pages.sheet_pages(sheets)}
    if _is_image(blob, low):
        from PIL import Image
        try:
            im = Image.open(io.BytesIO(blob))
            w, h = im.size
        except Exception:
            return None
        if w < 400 or h < 200:      # logos, icons, signature banners
            return None
        return {'kind': 'image', **quote_pages.image_pages(blob, name, ai=ai)}
    return None


def _sender_company(body, email):
    """“CJ Century” for shafiqah.s@cjcentury.com when the name is written in the e-mail; else the domain."""
    dom = (email or '').split('@')[-1].lower()
    if dom.startswith(('boilermech', 'bmgreentech')) or not dom:
        # 1D06: forwarded by a colleague: the company that wrote the message in it
        dom = next((m.group(1).lower() for m in re.finditer(r'(?im)^[\s>|*]*(?:from|dari)\s*\*?\s*:[^\n]*?@([\w-]+(?:\.[\w-]+)+)', body or '') if not m.group(1).lower().startswith(('boilermech', 'bmgreentech'))), '')
    root = dom.split('.')[0] if dom else ''
    if not root or root in ('gmail', 'yahoo', 'hotmail', 'outlook', 'live', 'icloud'):
        return ''
    for m in re.finditer(r"\b([A-Z][A-Za-z&]*(?:\s+[A-Z][A-Za-z&]*){0,3})", body or ''):
        words = m.group(1).split()
        for i in range(len(words)):
            for j in range(i + 1, len(words) + 1):
                cand = ' '.join(words[i:j])
                if re.sub(r'[^a-z]', '', cand.lower()) == root:
                    return cand
    return root.upper()


def _worth_reading(att, told):
    """1D06: a picture in an e-mail that can hold a quotation — not the logo, the social icons or the banner of a signature (each
    took seconds to read). told: the message itself has its prices, so only a picture as large as a document is looked at."""
    data, name = att.get('data') or b'', str(att.get('name') or '').lower()
    if not _is_image(data, name):
        return True
    try:
        from PIL import Image
        w, h = Image.open(io.BytesIO(data)).size
    except Exception:  # noqa: BLE001 — not a picture after all: the readers say so
        return True
    if min(w, h) < 120 or w * h < 60000:
        return False
    return not told or w >= 600 and h >= 300 and not (w > 4 * h)


def extract_email(blob, ai=True, name=''):
    """An e-mail (.msg, 1D06: .eml): the body text plus every attached PDF / Excel / picture, each as its own source."""
    import eml_files
    import mail_parts
    msg = eml_files.read(blob, name)
    see = mail_parts.view(msg)
    atts = see['files'][:12]           # 1D43: without the logos and the pictures of the messages under it

    def one(att):
        try:
            return att, _pages_for(att['data'], att['name'], ai), None
        except Exception as exc:  # one unreadable attachment must not stop the others
            return att, None, exc
    # V1C: attachments are read side by side, two at a time (each picture / scanned page is its own OCR process);
    # the order of the sources stays the order of the e-mail
    if len(atts) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            done = list(pool.map(one, atts))
    else:
        done = [one(a) for a in atts]
    sources = []
    for att, doc, exc in done:
        if exc is not None:
            sources.append({'name': att['name'], 'kind': 'error', 'error': str(exc)[:200], 'pages': []})
            continue
        if doc and any(p['lines'] for p in doc['pages']):
            sources.append({'name': att['name'], **doc})
    import quote_text_read
    sources = quote_text_read.quotation_first(sources)
    return {'kind': 'email', 'subject': msg['subject'][:300], 'from': msg['from'][:120], 'fromEmail': msg['fromEmail'][:160],
            'senderCompany': _sender_company(msg['body'], msg['fromEmail']), 'body': msg['body'][:60000], 'sources': sources,
            'sent': str(msg.get('sent') or '')[:16], 'at': see['at'], 'pages': [], 'drafts': []}


def _no_text_tip():
    """1C99: a scan or photo with nothing readable — what helps depends on whether pictures can be read here at all."""
    try:
        import ocr_engine
        if ocr_engine.status().get('engine') == 'none':
            return ' Pictures and scans need Tesseract OCR installed.'
    except Exception:  # noqa: BLE001
        pass
    return ' Is it blurred, very small or sideways? Take the photo again, straight and in good light, or use the supplier\'s own PDF.'


def _cannot_open(blob, low):
    """1D07: a file with a password, or a broken one, says so in words the user can act on; '' when it opens."""
    kind = 'PDF' if blob.startswith(b'%PDF') else 'Excel'
    if kind == 'Excel' and not low.endswith(('.xlsx', '.xlsm', '.xls')):
        return ''
    locked = 'This %s file has a password. Open it, save a copy without the password, and upload that.' % kind
    broken = 'This %s file is damaged and cannot be opened. Ask the supplier to send it again, or save it again and upload that.' % kind
    if kind == 'PDF':
        try:
            import pymupdf as fitz
            with fitz.open(stream=blob, filetype='pdf') as pdf:
                return locked if pdf.needs_pass else '' if len(pdf) else broken
        except Exception:  # noqa: BLE001 — whatever the library says, it does not open
            return broken
    if blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        return locked if 'EncryptedPackage'.encode('utf-16-le') in blob else ''
    if blob.startswith(b'PK'):
        import zipfile
        try:
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                return '' if any(n.startswith('xl/') for n in z.namelist()) else ('' if not low.endswith(('.xlsx', '.xlsm')) else broken)
        except zipfile.BadZipFile:
            return broken
    return ''


def extract(blob, name='', store=True, with_pages=False, ai=True):
    if blob and not store and not ai and with_pages and len(blob) <= MAX_BYTES:
        # 1D44: asked for again and again while one file is read (a workbook was opened six times)
        import just_read
        import quote_pages
        return just_read.again('extract', blob, (str(name or ''), bool(getattr(quote_pages.ONCE, 'on', False))), lambda: _extract(blob, name, store, with_pages, ai))
    return _extract(blob, name, store, with_pages, ai)


def _extract(blob, name='', store=True, with_pages=False, ai=True):
    if not blob:
        raise ValueError('Empty file')
    if len(blob) > MAX_BYTES:
        raise ValueError('File must be under 25 MB')
    low = (name or '').lower()
    if low.endswith(('.docx', '.doc')):
        raise ValueError(WORD)
    shut = _cannot_open(blob, low)
    if shut or blob.startswith(b'%PDF') and refuse(blob, name):
        raise ValueError(shut or refuse(blob, name))
    import eml_files
    whole = (blob, name)
    if with_pages and is_tiff(blob):
        try:
            from PIL import Image
            if getattr(Image.open(io.BytesIO(blob)), 'n_frames', 1) > 1:
                blob, low = tiff_pdf(blob), 'pages.pdf'
        except Exception:  # noqa: BLE001 — read as one picture
            pass
    if with_pages and (blob.startswith(b'%PDF') or low.endswith('.pdf')):
        # V164F: the quotation workbench reads the whole document layout itself (quote_doc_parser.js)
        if not blob.startswith(b'%PDF'):
            raise ValueError('Not a PDF file')
        import quote_pages
        doc = quote_pages.pdf_pages(blob, ai=ai)
        if not any(p['lines'] for p in doc['pages']):
            raise ValueError('No text could be read from this PDF.' + _no_text_tip() + ' Or paste the quote text instead.')
        result = {'kind': 'pdf', **doc, 'drafts': []}
    elif blob.startswith(b'%PDF') or low.endswith('.pdf'):
        result = extract_pdf(blob, name)
    elif low.endswith(('.xlsx', '.xlsm', '.csv')) or blob.startswith(b'PK'):
        try:
            result = extract_excel(blob, name)
        except ValueError:
            if not with_pages:
                raise
            result = {'kind': 'excel', 'drafts': []}
        if with_pages and result.get('kind') != 'excel-comparison':
            import quote_pages
            if name.lower().endswith('.csv'):
                sheets = [('CSV', [r for r in csv.reader(io.StringIO(blob.decode('utf-8-sig', errors='replace')))][:400])]
                result.update(quote_pages.sheet_pages(sheets))
            else:
                result.update(_excel_pages(blob, ai))
    elif with_pages and eml_files.is_mail(blob, name):
        # V165A: an Outlook e-mail from the supplier (body text, attached PDF / Excel, pictures of the quote)
        result = extract_email(blob, ai, name)
    elif with_pages and (low.endswith('.xls') or _is_image(blob, low)):
        doc = _pages_for(blob, name, ai)
        if not doc or not any(p['lines'] for p in doc['pages']):
            raise ValueError('No text could be read from this file.' + _no_text_tip() if _is_image(blob, low) else 'No text could be read from this file')
        result = {**doc, 'drafts': []}
    elif eml_files.is_mail(blob, name):
        result = extract_email_drafts(blob, name)          # V1C: Supplier Quotes reads e-mails too
    elif low.endswith('.xls') or blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        result = extract_xls(blob, name)             # V1C: old Excel without “Save As”
    elif _is_image(blob, low):
        result = extract_picture(blob, name)         # V1C: a photo / screenshot of the quotation
    else:
        raise ValueError(KINDS)
    blob, name = whole
    if store:
        result['source'] = store_source(blob, name)
    else:
        result['source'] = {'name': _txt(Path(name or 'quotation').name)[:160], 'size': len(blob)}
    result['notice'] = 'Suggestions only — nothing is saved until you create the submission. Check every line against the original document.'
    return result
