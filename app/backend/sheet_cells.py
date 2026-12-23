"""BoilerMech 1D07 · an Excel sheet as a person sees it.

A workbook keeps more, and less, than what is on the screen: the currency of a price is often only in its number format
("USD 780.00" is the number 780), a supplier's own costs stand in a hidden column or sheet, 6% is 0.06, and a file written by a
program may hold a formula without its result. The readers behind this get each cell as it is shown:

  xlsx_rows(blob)            [(sheet, rows)] of the visible sheets, rows and columns
  shown(value, fmt)          780.0 with '[$USD] #,##0.00' -> "USD 780.00" · 0.06 with '0%' -> "6%" · 3.0 with '0" days"' -> "3 days"
  worked_out(sheets, …)      the result of a simple formula that was saved without one (+ - * / SUM ROUND MAX MIN PRODUCT)

Pure functions; synthetic examples only."""
import datetime
import io
import re
import zipfile

MAX_ROWS, MAX_COLS, MAX_SHEETS = 400, 40, 12
_CUR = {'RM': 'RM', 'MYR': 'MYR', 'USD': 'USD', 'US$': 'USD', '$': 'USD', 'SGD': 'SGD', 'S$': 'SGD', 'EUR': 'EUR', '€': 'EUR', 'CNY': 'CNY', 'RMB': 'CNY', '¥': 'CNY', 'IDR': 'IDR', 'THB': 'THB', 'GBP': 'GBP', '£': 'GBP', 'JPY': 'JPY'}


def _words(fmt):
    """(what a number format prints before the figure, after it, its decimals or None)."""
    f = str(fmt or '').split(';')[0]
    f = re.sub(r'\[\$([^\]-]*)(?:-[^\]]*)?\]', lambda m: '"%s"' % m.group(1), f)          # [$USD-409] prints USD
    f = re.sub(r'\[[^\]]*\]|_.|\*.', '', f)                                               # colours, conditions, padding
    parts, i = [], 0
    while i < len(f):
        if f[i] == '"':
            j = f.find('"', i + 1)
            j = len(f) if j < 0 else j
            parts.append(('w', f[i + 1:j]))
            i = j + 1
        elif f[i] == '\\' and i + 1 < len(f):
            parts.append(('w', f[i + 1]))
            i += 2
        else:
            parts.append(('n' if f[i] in '0#?,.%' else 'w', f[i]))
            i += 1
    at = [k for k, (a, _) in enumerate(parts) if a == 'n']
    if not at:
        return '', '', None
    figure = ''.join(t for _, t in parts[at[0]:at[-1] + 1])
    m = re.search(r'\.([0#?]+)', figure)
    return ''.join(t for a, t in parts[:at[0]] if a == 'w').strip(), ''.join(t for a, t in parts[at[-1] + 1:] if a == 'w').strip(), len(m.group(1)) if m else (0 if re.search(r'[0#]', figure) else None)


def shown(v, fmt='', dollar=True):
    """The value of a cell as its number format shows it: a text when the format says a currency, a unit or per cent; else the number."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return v
    fmt = str(fmt or '')
    if fmt in ('', 'General', '@'):
        return round(v, 6) if isinstance(v, float) else v
    plain = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', '', fmt.split(';')[0])
    if '%' in plain:
        return '%g%%' % round(v * 100, 4)
    if re.search(r'[ymdhs]', plain, re.I):
        return v
    before, after, dec = _words(fmt)
    if dec is not None:
        v = round(v + (1e-9 if v > 0 else -1e-9 if v < 0 else 0), max(dec, 0)) if dec <= 4 and not (dec == 0 and v != int(v)) else round(v, 6)
    cur = _CUR.get(before.upper().strip(' .:')) or _CUR.get(after.upper().strip(' .:'))
    if cur and (dollar or '$' not in (before.strip(' .:'), after.strip(' .:'))):
        unit = after if re.match(r'(?:/|per\b)\s*[A-Za-z]', after) else ''
        return ('%s %s %s' % (cur, format(v, ',.2f'), unit)).strip()
    if cur:
        return format(v, ',.2f')                                        # "$" of a default format in a quotation in ringgit: the heading says the currency
    if re.search(r'[A-Za-z]{2}', after) and len(after) <= 24 or re.match(r'/\s*[A-Za-z]', after):
        return ('%s %s %s' % (before, format(v, ',.2f') if v != int(v) or dec else format(int(v), ','), after)).strip()
    if re.search(r'[A-Za-z]{2}', before) and len(before) <= 24:
        return '%s %s' % (before, format(v, ',.2f') if v != int(v) or dec else format(int(v), ','))
    return format(v, (',' if ',' in plain else '') + '.%df' % dec) if dec in (2, 3, 4) else v


# ── formulas saved without their result ──────────────────────────────────────────────────────────────────────────────
_TOKEN = re.compile(r"\s*(?:(?P<num>\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)|(?P<ref>(?:(?:'[^']+'|[A-Za-z_][\w.]*)!)?\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?)(?![\w(])|(?P<fn>[A-Z]+)\(|(?P<op>[-+*/(),%^]))")


def _col(s):
    n = 0
    for ch in s:
        n = n * 26 + ord(ch) - 64
    return n


class _Sum:
    """One formula: a small calculator over the workbook's own cells."""

    def __init__(self, text, sheet, get):
        self.toks, self.i, self.sheet, self.get = [], 0, sheet, get
        t, at = text.lstrip('='), 0
        while at < len(t.rstrip()):
            m = _TOKEN.match(t, at)
            if not m:
                raise ValueError(t[at:])
            self.toks.append((m.lastgroup, m.group(m.lastgroup)))
            at = m.end()

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self):
        self.i += 1
        return self.toks[self.i - 1]

    def cells(self, ref):
        sheet, _, cell = ref.rpartition('!')
        sheet = sheet.strip("'") or self.sheet
        a, _, b = cell.replace('$', '').partition(':')
        pos = [re.match(r'([A-Z]+)(\d+)', x).groups() for x in (a, b or a)]
        (c1, r1), (c2, r2) = [(_col(c), int(r)) for c, r in pos]
        if (r2 - r1 + 1) * (c2 - c1 + 1) > 5000:
            raise ValueError(ref)
        return [self.get(sheet, r, c) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]

    def total(self):
        v = self.term()
        while self.peek() in (('op', '+'), ('op', '-')):
            v = v + self.term() if self.take()[1] == '+' else v - self.term()
        return v

    def term(self):
        v = self.unary()
        while self.peek() in (('op', '*'), ('op', '/')):
            v = v * self.unary() if self.take()[1] == '*' else v / self.unary()
        return v

    def unary(self):
        if self.peek() == ('op', '-'):
            self.take()
            return -self.unary()
        if self.peek() == ('op', '+'):
            self.take()
            return self.unary()
        v = self.atom()
        while self.peek() == ('op', '%'):
            self.take()
            v /= 100
        return v

    def args(self):
        out = []
        while self.peek() != ('op', ')'):
            k, t = self.peek()
            if k == 'ref' and ':' in t:
                self.take()
                out += [x for x in self.cells(t) if isinstance(x, (int, float))]
            else:
                out.append(self.total())
            if self.peek() == ('op', ','):
                self.take()
            elif self.peek() != ('op', ')'):
                raise ValueError('args')
        self.take()
        return out

    def atom(self):
        k, t = self.take()
        if k == 'num':
            return float(t)
        if k == 'ref':
            v = self.cells(t)[0]
            if v is None or v == '':
                return 0.0
            if not isinstance(v, (int, float)):
                raise ValueError(t)
            return v
        if k == 'fn':
            a = self.args()
            if t == 'SUM':
                return sum(a)
            if t == 'PRODUCT':
                p = 1.0
                for x in a:
                    p *= x
                return p
            if t in ('ROUND', 'ROUNDUP', 'ROUNDDOWN'):
                return round(a[0] + 1e-9, int(a[1]) if len(a) > 1 else 0)
            if t in ('MAX', 'MIN') and a:
                return max(a) if t == 'MAX' else min(a)
            if t == 'ABS':
                return abs(a[0])
        if (k, t) == ('op', '('):
            v = self.total()
            if self.take() != ('op', ')'):
                raise ValueError(')')
            return v
        raise ValueError(str(t))


def worked_out(text, sheet, value_of, formula_of, depth=0):
    """The result of '=D12*E12' or '=SUM(F12:F18)', or None when it is not that simple. value_of / formula_of(sheet, row, col)."""
    if depth > 12:
        return None

    def get(sh, r, c):
        v = value_of(sh, r, c)
        if v is None:
            f = formula_of(sh, r, c)
            if f:
                v = worked_out(f, sh, value_of, formula_of, depth + 1)
                if v is None:
                    raise ValueError(f)
        return v
    try:
        one = _Sum(text, sheet, get)
        v = one.total()
        return round(v, 6) if one.i == len(one.toks) else None
    except (ValueError, IndexError, ZeroDivisionError, AttributeError, TypeError, RecursionError):
        return None


def ringgit(values):
    return any(isinstance(v, str) and re.search(r'\b(?:RM|MYR)\b|ringgit', v, re.I) for v in values)


# ── the sheets ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _hidden_columns(ws):
    out = set()
    for d in ws.column_dimensions.values():
        if d.hidden and d.min:
            out |= set(range(d.min, min(d.max or d.min, MAX_COLS + 60) + 1))
    return out


def _unsaved_formulas(blob):
    """Has a sheet a formula whose result was not saved?"""
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for n in z.namelist():
                if n.startswith('xl/worksheets/') and n.endswith('.xml') and z.getinfo(n).file_size < 30_000_000:
                    x = z.read(n)
                    if b'<f' in x and re.search(rb'</f>\s*(?:<v\s*/>|<v>\s*</v>|</c>)', x):
                        return True
    except (zipfile.BadZipFile, KeyError, OSError):
        pass
    return False


def xlsx_rows(blob, formats=True):
    """[(sheet, rows)] of what the workbook shows. formats=False: plain numbers, for readers that calculate with them."""
    import openpyxl
    big = len(blob) > 6_000_000
    wb = openpyxl.load_workbook(io.BytesIO(blob), data_only=True, read_only=big)
    sheets = [ws for ws in wb.worksheets if ws.sheet_state == 'visible'] or list(wb.worksheets)
    raw = openpyxl.load_workbook(io.BytesIO(blob), data_only=False) if not big and _unsaved_formulas(blob) else None

    def value_of(sh, r, c):
        return wb[sh].cell(r, c).value

    def formula_of(sh, r, c):
        f = raw[sh].cell(r, c).value
        return f if isinstance(f, str) and f.startswith('=') else None
    out = []
    dollar = not ringgit([c for ws in sheets[:MAX_SHEETS] for r in ws.iter_rows(min_row=1, max_row=120, values_only=True) for c in r[:MAX_COLS]])
    for ws in sheets[:MAX_SHEETS]:
        gone = set() if big else _hidden_columns(ws)
        rows = []
        for r in ws.iter_rows(min_row=1, max_row=min(ws.max_row or MAX_ROWS, MAX_ROWS + 200)):
            if not r:
                rows.append([])
                continue
            n = next((c.row for c in r if getattr(c, 'row', None)), len(rows) + 1)
            if not big and n in ws.row_dimensions and ws.row_dimensions[n].hidden:
                continue
            line = []
            for c in r[:MAX_COLS + len(gone)]:
                col = getattr(c, 'column', None)
                if col in gone:
                    continue
                v = c.value
                if v is None and raw is not None and col:
                    f = formula_of(ws.title, c.row, col)
                    v = worked_out(f, ws.title, value_of, formula_of) if f else None
                line.append(shown(v, c.number_format, dollar) if formats and v is not None and col else v)
            rows.append(line)
            if len(rows) >= MAX_ROWS:
                break
        out.append((ws.title, rows))
    return out


def pictures(blob, most=6):
    """The pictures laid on the sheets of a workbook, largest first — a price list pasted as a picture."""
    out = []
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for n in z.namelist():
                if re.match(r'xl/media/.+\.(?:png|jpe?g|bmp|gif|tiff?)$', n, re.I) and 8_000 < z.getinfo(n).file_size < 25_000_000:
                    out.append((n.rsplit('/', 1)[-1], z.read(n)))
    except (zipfile.BadZipFile, KeyError, OSError):
        return []
    return sorted(out, key=lambda x: -len(x[1]))[:most]


_PRICE_HEAD = re.compile(r"\b(?:amount|amt|rate|rates|price|prices|total|rm|myr|usd|sgd|harga|jumlah|kadar|charges?|cost|caj|fee|min(?:imum)?)\b|^\W*\d{1,2}\s*-?\s*(?:t|tons?|tonnes?|tan|ft|feet|footer|'|wheeler)|^\W*(?:20|40|45)\s*'?\s*(?:gp|hc|hq|dc|ft)?\W*$", re.I)
_OTHER_HEAD = re.compile(r'\b(?:qty|quantity|kuantiti|no|days?|hours?|unit|uom|item|weight|cbm|kgs?|nos|pax|size|date)\b', re.I)


def as_prices(rows):
    """Whole numbers under a heading of prices as prices ("Amount (RM)" over 12230 → "12,230.00"): on a page they are printed so."""
    kind, out = {}, []
    for row in rows:
        words = [(i, v.strip()) for i, v in enumerate(row or []) if isinstance(v, str) and v.strip()]
        heads = [i for i, v in words if len(v) <= 34 and _PRICE_HEAD.search(v)]
        if len(words) >= 2 and heads and not any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in row):
            for i, v in words:
                if len(v) <= 34 and (_PRICE_HEAD.search(v) or _OTHER_HEAD.search(v)):
                    kind[i] = bool(_PRICE_HEAD.search(v)) and not re.match(r'\W*(?:qty|quantity|no\b|unit\W*$|uom)', v, re.I)
        out.append([format(v, ',.2f') if kind.get(i) and isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e9 else v for i, v in enumerate(row or [])])
    return out


def excel_day(v):
    """46371 -> 2026-12-15 (an old .xls keeps a date as a number of days)."""
    try:
        return (datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(v))).date()
    except (OverflowError, ValueError):
        return v
