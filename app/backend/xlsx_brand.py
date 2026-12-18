"""1C87 · the BoilerMech Energy logo on every Excel file the app makes (job comparison, supplier quotation and its
approval, supplier comparison, supplier draft).

add_logo(xlsx_bytes, {sheet_no: (col, row, height_px)}) puts the logo picture on those sheets at that cell (0-based
column and row of its top-left corner), floating over the cells like an inserted picture, and returns the new file.
A sheet that already has pictures or charts is left as it is. The file is otherwise unchanged."""
import io
import re
import zipfile
from pathlib import Path

LOGO_FILE = Path(__file__).resolve().parent.parent / 'web' / 'boilermech_energy_logo.png'
EMU = 9525          # one pixel in Excel's units


def _tile(data):
    """the logo on a white rounded tile — for a dark title band, where the logo's navy lettering would not show"""
    from PIL import Image, ImageDraw
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    k = 4
    pw, ph = round(im.width * .16), round(im.height * .14)
    W, H = im.width + 2 * pw, im.height + 2 * ph
    big = Image.new('RGBA', (W * k, H * k), (255, 255, 255, 0))
    ImageDraw.Draw(big).rounded_rectangle((0, 0, W * k - 1, H * k - 1), radius=round(min(W, H) * .16 * k), fill=(255, 255, 255, 255))
    out = big.resize((W, H), Image.LANCZOS)
    out.alpha_composite(im, (pw, ph))
    b = io.BytesIO()
    out.save(b, 'PNG', optimize=True)
    return b.getvalue()


def _logo(tile=False):
    data = LOGO_FILE.read_bytes()
    if tile:
        data = _tile(data)
    try:
        from PIL import Image
        w, h = Image.open(io.BytesIO(data)).size
    except Exception:  # noqa: BLE001
        w, h = 176, 127
    return data, w, h


def _drawing(col, row, w_px, h_px, dx=4, dy=3, media='bm_logo.png', absolute=None):
    # absolute=(x, y) in pixels from the sheet's top-left corner: for a title band of merged cells, where a picture
    # anchored to a cell inside the merge is hidden by some spreadsheet programs
    if absolute:
        head = '<xdr:absoluteAnchor><xdr:pos x="%d" y="%d"/><xdr:ext cx="%d" cy="%d"/>' % (absolute[0] * EMU, absolute[1] * EMU, w_px * EMU, h_px * EMU)
        tail = '</xdr:absoluteAnchor>'
    else:
        head = ('<xdr:oneCellAnchor><xdr:from><xdr:col>%d</xdr:col><xdr:colOff>%d</xdr:colOff><xdr:row>%d</xdr:row>'
                '<xdr:rowOff>%d</xdr:rowOff></xdr:from><xdr:ext cx="%d" cy="%d"/>' % (col, dx * EMU, row, dy * EMU, w_px * EMU, h_px * EMU))
        tail = '</xdr:oneCellAnchor>'
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '%s'
            '<xdr:pic><xdr:nvPicPr><xdr:cNvPr id="2" name="BoilerMech Energy logo" descr="BoilerMech Energy"/>'
            '<xdr:cNvPicPr><a:picLocks noChangeAspect="1"/></xdr:cNvPicPr></xdr:nvPicPr>'
            '<xdr:blipFill><a:blip r:embed="rId1"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill>'
            '<xdr:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr>'
            '</xdr:pic><xdr:clientData/>%s</xdr:wsDr>'
            % (head, w_px * EMU, h_px * EMU, tail))


# where <drawing> goes in a worksheet: after these elements, before the rest (the order Excel requires)
_AFTER = ('sheetData', 'sheetCalcPr', 'sheetProtection', 'protectedRanges', 'scenarios', 'autoFilter', 'sortState',
          'dataConsolidate', 'customSheetViews', 'mergeCells', 'phoneticPr', 'conditionalFormatting', 'dataValidations',
          'hyperlinks', 'printOptions', 'pageMargins', 'pageSetup', 'headerFooter', 'rowBreaks', 'colBreaks',
          'customProperties', 'cellWatches', 'ignoredErrors', 'smartTags')


def _insert_drawing(xml, rid):
    """the sheet with <drawing r:id=…/> in its place — None when it has one already (the sheet may use a prefix: x:…)"""
    root = re.search(r'<(\w+:)?worksheet\b[^>]*>', xml)
    if not root:
        return None
    px = root.group(1) or ''
    if re.search(r'<(\w+:)?drawing\b', xml):
        return None
    if 'xmlns:r=' not in root.group(0):
        tag = root.group(0)
        xml = xml.replace(tag, tag[:-1].rstrip('/') + ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">', 1)
    end = -1
    for t in _AFTER:
        for m in re.finditer(r'</(?:\w+:)?%s>|<(?:\w+:)?%s\b[^>]*/>' % (t, t), xml):
            end = max(end, m.end())
    if end < 0:
        end = xml.rindex('</%sworksheet>' % px)
    return xml[:end] + '<%sdrawing r:id="%s"/>' % (px, rid) + xml[end:]


def add_logo(blob, where):
    """where: {sheet number (1 = first sheet): (column, row, height in pixels[, {'tile': True, 'dx': px, 'dy': px, 'at': (x, y)}])}
    tile: the logo on a white tile (for a dark title band); dx / dy: from the corner of that cell; at: a place on the sheet
    in pixels instead of a cell (over a band of merged cells)"""
    try:
        plain = _logo()
        tiled = _logo(True) if any(len(v) > 3 and (v[3] or {}).get('tile') for v in where.values()) else None
    except OSError:
        return blob
    src = zipfile.ZipFile(io.BytesIO(blob))
    names = src.namelist()
    files = {n: src.read(n) for n in names}
    wb_xml = files.get('xl/workbook.xml', b'').decode('utf-8-sig')
    rels = files.get('xl/_rels/workbook.xml.rels', b'').decode('utf-8-sig')
    # sheet number → its part, in the order of the workbook
    rid_target = {m.group(1): m.group(2) for m in re.finditer(r'<Relationship[^>]*Id="([^"]+)"[^>]*Target="([^"]+)"', rels)}
    rid_target.update({m.group(2): m.group(1) for m in re.finditer(r'<Relationship[^>]*Target="([^"]+)"[^>]*Id="([^"]+)"', rels)})
    order = [rid_target.get(m.group(1)) for m in re.finditer(r'<(?:\w+:)?sheet\s[^>]*?\b\w+:id="([^"]+)"', wb_xml)]
    parts = ['xl/' + t.lstrip('/').replace('xl/', '', 1) if t else None for t in order]
    ct = files['[Content_Types].xml'].decode('utf-8-sig')
    added = 0
    n_draw = 1 + sum(1 for n in names if re.fullmatch(r'xl/drawings/drawing\d+\.xml', n))
    media = set()
    for sheet_no, spec in sorted(where.items()):
        col, row, h_px = spec[:3]
        opt = (spec[3] if len(spec) > 3 else None) or {}
        logo, lw, lh = tiled if opt.get('tile') else plain
        mname = 'bm_logo_tile.png' if opt.get('tile') else 'bm_logo.png'
        mdata = logo
        if not (1 <= sheet_no <= len(parts)) or not parts[sheet_no - 1] or parts[sheet_no - 1] not in files:
            continue
        part = parts[sheet_no - 1]
        rel_name = part.rsplit('/', 1)[0] + '/_rels/' + part.rsplit('/', 1)[1] + '.rels'
        srels = files.get(rel_name, b'').decode('utf-8-sig') or ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                                                             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>')
        rid = 'rIdBmLogo'
        xml = _insert_drawing(files[part].decode('utf-8-sig'), rid)
        if xml is None:
            continue
        w_px = max(1, round(h_px * lw / lh))
        dname = 'xl/drawings/drawing%d.xml' % n_draw
        files[dname] = _drawing(int(col), int(row), w_px, int(h_px), int(opt.get('dx', 4)), int(opt.get('dy', 3)), absolute=opt.get('at')).encode()
        files['xl/drawings/_rels/drawing%d.xml.rels' % n_draw] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/%s"/>'
            '</Relationships>' % mname).encode()
        media.add((mname, mdata))
        srels = srels.replace('</Relationships>', '<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" '
                              'Target="../drawings/drawing%d.xml"/></Relationships>' % (rid, n_draw))
        files[rel_name] = srels.encode()
        files[part] = xml.encode()
        ct = ct.replace('</Types>', '<Override PartName="/%s" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/></Types>' % dname)
        n_draw += 1
        added += 1
    if not added:
        return blob
    for mname, mdata in media:
        files['xl/media/' + mname] = mdata
    if not re.search(r'<Default[^>]*Extension="png"', ct, re.I):
        ct = ct.replace('</Types>', '<Default Extension="png" ContentType="image/png"/></Types>')
    files['[Content_Types].xml'] = ct.encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in names:
            z.writestr(n, files[n])
        for n in files:
            if n not in names:
                z.writestr(n, files[n])
    return out.getvalue()
