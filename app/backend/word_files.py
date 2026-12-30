"""1D43 · a quotation written in Word (.docx) and attached to an e-mail: its words, the rows of its tables with their cells apart by tabs.

lines(blob) -> [str]. The file is only opened as the zip of XML it is: nothing in it runs. Crossed out, deleted and hidden words are left out."""
import html
import io
import re
import xml.etree.ElementTree as ET
import zipfile

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
MAX_XML = 30 * 1024 * 1024


def _on(el):
    return el is not None and str(el.get(W + 'val') or 'true').lower() not in ('0', 'false', 'none', 'off')


def _words(p):
    out = []
    for r in p.iter(W + 'r'):
        pr = r.find(W + 'rPr')
        if pr is not None and any(_on(pr.find(W + k)) for k in ('strike', 'dstrike', 'vanish')):
            continue
        for x in r:
            if x.tag == W + 't':
                out.append(html.escape(x.text or ''))
            elif x.tag == W + 'tab':
                out.append('\xa0' * 4)
            elif x.tag in (W + 'br', W + 'cr'):
                out.append('<br>')
    return ''.join(out)


def _table(t):
    rows, tall = [], {}                                  # tall: {column: the cell that goes on downwards}
    for tr in t.findall(W + 'tr'):
        cells, col = [], 0
        for tc in tr.findall(W + 'tc'):
            pr = tc.find(W + 'tcPr')
            span = pr.find(W + 'gridSpan') if pr is not None else None
            wide = int(span.get(W + 'val') or 1) if span is not None and str(span.get(W + 'val') or '').isdigit() else 1
            down = pr.find(W + 'vMerge') if pr is not None else None
            if down is not None and down.get(W + 'val') != 'restart' and col in tall:
                tall[col]['high'] += 1
            else:
                cell = {'html': _block(tc), 'wide': wide, 'high': 1}
                cells.append(cell)
                if down is not None:
                    tall[col] = cell
                else:
                    tall.pop(col, None)
            col += wide
        rows.append(cells)
    return '<table>' + ''.join('<tr>' + ''.join('<td colspan="%d" rowspan="%d">%s</td>' % (c['wide'], c['high'], c['html']) for c in r) + '</tr>' for r in rows) + '</table>'


def _block(el):
    out = []
    for x in el:
        if x.tag == W + 'p':
            num = x.find(W + 'pPr/' + W + 'numPr') is not None
            t = _words(x)
            out.append('<p>%s%s</p>' % ('- ' if num and t.strip() else '', t if t.strip() else '&nbsp;'))      # (1D45: an empty line keeps its place)
        elif x.tag == W + 'tbl':
            out.append(_table(x))
        elif x.tag in (W + 'sdt', W + 'sdtContent', W + 'ins', W + 'smartTag', W + 'customXml'):
            out.append(_block(x))
    return ''.join(out)


def lines(blob):
    import mail_html
    parts = []
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        order = sorted(n for n in names if re.fullmatch(r'word/header\d*\.xml', n)) + ['word/document.xml'] + sorted(n for n in names if re.fullmatch(r'word/footer\d*\.xml', n))
        for n in order:
            if n not in names or z.getinfo(n).file_size > MAX_XML:
                continue
            raw = z.read(n)
            if b'<!DOCTYPE' in raw[:2000] or b'<!ENTITY' in raw[:4000]:
                continue
            root = ET.fromstring(raw)
            parts.append(_block(root.find(W + 'body') if n == 'word/document.xml' and root.find(W + 'body') is not None else root))
    out = []
    for ln in mail_html.clean(mail_html.read(''.join(parts))[0]).split('\n'):
        if ln.strip() and ln not in out[-1:]:
            out.append(ln)
    return out


def pages(blob):
    """The same as one page of lines with cells, for the readers of quotations."""
    got = []
    for i, ln in enumerate(lines(blob)):
        cells = [(j, c.strip()) for j, c in enumerate(ln.split('\t'))]
        got.append({'y': (i + 1) * 14.0, 'cells': [{'t': c, 'x0': j * 120.0, 'x1': j * 120.0 + 110} for j, c in cells if c]})
    return {'pages': [{'page': 1, 'ocr': False, 'width': 1200.0, 'lines': got, 'noText': not got}], 'pageCount': 1, 'truncated': False}
