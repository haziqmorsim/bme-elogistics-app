"""1D19 · Quote Data in Excel — what the page shows, laid out to read, sort and print.

The page (Quote records, Lorry Quotes, Price Requests) sends its own tables, so the workbook has the figures that are on the
screen; this file only lays them out: the BoilerMech Energy logo beside the title, plain headings (no coloured bands),
lines round every cell, numbers as numbers, dates as dates, the heading row repeated on every printed page. Nothing is
stored and nothing is read from the database.

make(data) → the .xlsx bytes. data = {sheets: [{name, title, sub, note, wide, columns: [{t, w, k}], rows: [[…] | {c, s}]}]}
  k  how a column is written: text · money · num · date · pct
  s  a row's look: head (a heading inside the table) · sub (a sum) · total
  a cell may be {v, low} — the lowest of its row, written bold with a line under it"""
import datetime
import re
from copy import copy
from io import BytesIO
from math import isfinite

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.page import PageMargins

INK, MUTED, LINE, HEAD, GOOD = '1F2A44', '5B6780', 'B9C2D0', 'F3F5F9', '0F6B46'
MAX_SHEETS, MAX_COLS, MAX_ROWS, MAX_CELL = 6, 60, 8000, 1000
KINDS = ('text', 'money', 'num', 'date', 'pct')
FORMAT = {'money': '#,##0.00', 'num': '#,##0.####', 'date': 'd mmm yyyy', 'pct': '0.##" %"'}
_BAD_NAME = re.compile(r'[\[\]:*?/\\]')
_CTRL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')


def _text(v, n=MAX_CELL):
    """Text without the control characters a workbook cannot hold."""
    return _CTRL.sub('', str('' if v is None else v))[:n].strip()


def _put(cell, v):
    """Text is written as text — one that begins like a formula too (Excel keeps it as text when it is edited)."""
    cell.value = v if v != '' else None
    if isinstance(v, str) and v:
        cell.data_type = 's'
        if v[0] in '=+-@':
            cell.quotePrefix = True


def _number(v):
    if v is None or v == '' or isinstance(v, bool):
        return None
    try:
        n = float(str(v).replace(',', ''))
    except (TypeError, ValueError):
        return None
    return n if isfinite(n) else None


def _date(v):
    try:
        return datetime.date.fromisoformat(str(v or '')[:10])
    except ValueError:
        return None


def _value(v, kind):
    if kind in ('money', 'num', 'pct'):
        n = _number(v)
        return (n, True) if n is not None else (_text(v), False)
    if kind == 'date':
        d = _date(v)
        return (d, True) if d else (_text(v), False)
    return _text(v), False


def _sheet_name(name, used):
    base = (re.sub(r'\s+', ' ', _BAD_NAME.sub(' ', _text(name, 60))).strip("' ") or 'Sheet')[:31]
    out, i = base, 2
    while out.lower() in used:
        tail = f' {i}'
        out, i = base[:31 - len(tail)] + tail, i + 1
    used.add(out.lower())
    return out


def make(data):
    if not isinstance(data, dict) or not isinstance(data.get('sheets'), list) or not data['sheets']:
        raise ValueError('Nothing to export')
    sheets = [s for s in data['sheets'][:MAX_SHEETS] if isinstance(s, dict) and isinstance(s.get('columns'), list) and s['columns']]
    if not sheets:
        raise ValueError('Nothing to export')
    if sum(len(s.get('rows') or []) for s in sheets) > MAX_ROWS:
        raise ValueError(f'At most {MAX_ROWS:,} rows in one file — filter the list first')
    wb = Workbook()
    wb.remove(wb.active)
    used, logos = set(), {}
    thin, mid = Side(style='thin', color=LINE), Side(style='medium', color=INK)
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date()
    looks = {}                           # 1D22: the look of a cell is made once for each kind of cell (thousands of fees took ten seconds)
    for no, s in enumerate(sheets, 1):
        cols = [c if isinstance(c, dict) else {'t': c} for c in s['columns'][:MAX_COLS]]
        kinds = [c.get('k') if c.get('k') in KINDS else 'text' for c in cols]
        n = len(cols)
        ws = wb.create_sheet(_sheet_name(s.get('name') or 'Quote Data', used))
        ws.sheet_view.showGridLines = False
        for i, c in enumerate(cols, 1):
            try:
                w = float(c.get('w') or 16)
            except (TypeError, ValueError):
                w = 16
            ws.column_dimensions[get_column_letter(i)].width = max(6, min(70, w))
        # the title over the logo's height, then what it is
        ws.row_dimensions[1].height = 44
        logos[no] = (0, 0, 52)
        t = ws.cell(1, 2 if n > 1 else 1)
        _put(t, _text(s.get('title') or s.get('name') or 'Quote Data', 160))
        t.font = Font(name='Arial', size=15, bold=True, color=INK)
        t.alignment = Alignment(vertical='center')
        sub = ws.cell(2, 1)
        _put(sub, _text(s.get('sub'), 400))
        sub.font = Font(name='Arial', size=9.5, color=MUTED)
        when = ws.cell(3, 1, f'BoilerMech Logistics, {today.day} {today:%b %Y}')
        when.font = Font(name='Arial', size=9, color=MUTED)
        top = 5
        for i, c in enumerate(cols, 1):
            h = ws.cell(top, i)
            _put(h, _text(c.get('t'), 160))
            h.font = Font(name='Arial', size=9.5, bold=True, color=INK)
            h.fill = PatternFill(fill_type=None)
            h.border = Border(left=thin, right=thin, top=thin, bottom=mid)
            h.alignment = Alignment(horizontal='right' if kinds[i - 1] in ('money', 'num', 'pct') else 'left', vertical='center', wrap_text=True, indent=1)
        ws.row_dimensions[top].height = 15 * max(1, max(str(c.get('t') or '').count('\n') + 1 for c in cols)) + 7
        r = top
        for row in s.get('rows') or []:
            look = str(row.get('s') or '') if isinstance(row, dict) else ''
            cells = row.get('c') if isinstance(row, dict) else row
            if not isinstance(cells, list):
                continue
            r += 1
            bold = look in ('head', 'sub', 'total')
            for i in range(1, n + 1):
                raw = cells[i - 1] if i <= len(cells) else ''
                low = isinstance(raw, dict) and bool(raw.get('low'))
                kind = raw.get('k') if isinstance(raw, dict) and raw.get('k') in KINDS else kinds[i - 1]
                v, real = _value(raw.get('v') if isinstance(raw, dict) else raw, kind)
                c = ws.cell(r, i)
                right = kinds[i - 1] in ('money', 'num', 'pct') or real and kind != 'date'
                key = (FORMAT[kind] if real else '', bold or low, low, look == 'total', right)
                if key in looks:
                    c._style = copy(looks[key])
                else:
                    if real:
                        c.number_format = FORMAT[kind]
                    c.font = Font(name='Arial', size=10, bold=bold or low, color=GOOD if low else INK)
                    c.border = Border(left=thin, right=thin, top=mid if look == 'total' else thin, bottom=thin)
                    c.alignment = Alignment(horizontal='right' if right else 'left', vertical='center', wrap_text=True, indent=1)
                    looks[key] = copy(c._style)
                _put(c, v)
            if look == 'head' and n > 1:
                ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=n)
        note = _text(s.get('note'), 600)
        if note:
            c = ws.cell(r + 2, 1)
            _put(c, note)
            c.font = Font(name='Arial', size=9, color=MUTED)
            c.alignment = Alignment(vertical='top', wrap_text=True)
            if n > 1:
                ws.merge_cells(start_row=r + 2, start_column=1, end_row=r + 2, end_column=n)
            wide = sum(ws.column_dimensions[get_column_letter(i)].width for i in range(1, n + 1))
            ws.row_dimensions[r + 2].height = 13 * max(1, -(-len(note) // max(20, int(wide * 1.05))))
        ws.freeze_panes = ws.cell(top + 1, 1)
        if s.get('filter') and r > top:
            ws.auto_filter.ref = f'A{top}:{get_column_letter(n)}{r}'
        ws.print_title_rows = f'{top}:{top}'
        ws.print_area = f'A1:{get_column_letter(n)}{r + (2 if note else 0)}'
        ws.page_setup.orientation = 'landscape' if s.get('wide') or n > 6 else 'portrait'
        ws.page_setup.paperSize = 9
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_margins = PageMargins(left=.4, right=.4, top=.5, bottom=.65, header=.3, footer=.3)
        ws.oddFooter.right.text, ws.oddFooter.right.size = 'Page &P of &N', 8
    out = BytesIO()
    wb.save(out)
    import xlsx_brand
    return xlsx_brand.add_logo(out.getvalue(), logos)


def file_name(name):
    """A file name Windows and a browser both keep: letters, digits, spaces, - and _."""
    s = re.sub(r'[^A-Za-z0-9 _-]+', ' ', str(name or 'Quote Data'))
    return (re.sub(r'\s+', ' ', s).strip()[:80] or 'Quote Data') + '.xlsx'
