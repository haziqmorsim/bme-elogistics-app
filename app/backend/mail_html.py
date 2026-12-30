"""1D43 · the words of an e-mail written in HTML, as a person sees them.

Until 1D42 the tags were taken out with a few patterns: a table inside a table, columns lined up with spaces, one unit standing over
several rows and an old price crossed out all came out wrong. Now the page is walked through:

    text(html)  -> its lines. A row of a table is one line, its cells apart by tabs; an empty cell keeps its place; a cell over several
                   columns or rows too. A table that only lays the page out (a letterhead, a signature) is no table. Crossed out and hidden
                   words are left out. Where a picture stands: PIC % its content id.
    clean(text) -> the same without the places of the pictures
"""
import re
from html.parser import HTMLParser

import cell_lines

PIC = '\ue000%s\ue001'
PRE = '\ue002'                 # at the head of a line whose spaces were typed to line things up
PIC_RX = re.compile('\ue000([^\ue001]*)\ue001')
_VOID = {'br', 'img', 'hr', 'meta', 'link', 'input', 'col', 'area', 'base', 'wbr', 'source', 'o:p/'}
_BLOCK = {'p', 'div', 'li', 'ul', 'ol', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'pre', 'center', 'address', 'section', 'article', 'header', 'footer', 'dl', 'dt', 'dd', 'form', 'body', 'caption', 'figure'}
_AWAY = {'script', 'style', 'head', 'title', 'template', 'noscript', 'xml', 'select', 'button'}
_STRUCK = {'s', 'strike', 'del'}
_HIDDEN = re.compile(r'display\s*:\s*none|visibility\s*:\s*hidden|mso-hide\s*:\s*all|font-size\s*:\s*0(?:px|pt)?\s*(?:;|$)', re.I)
_LINED = re.compile(r'text-decoration(?:-line)?\s*:[^;]*line-through', re.I)
_MONEY = re.compile(r'(?:RM|MYR|USD|US\$|SGD|EUR|IDR|RP|\$)\s*\d|\d[\d,]*\.\d{2}\b|\d,\d{3}\b', re.I)
MAX_SPAN = 14
MAX_TAGS = 400000


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.boxes = [[[]]]           # the page, and each open cell: a list of lines, a line a list of pieces
        self.tables = []              # open tables: {'rows': [[cell …]], 'row': None or [], 'cell': None or {}}
        self.stack = []               # open tags: (name, away, struck, pre)
        self.away = self.struck = self.pre = 0
        self.count = 0
        self.lists = []
        self.cut = False              # words were left out because they are crossed out

    # ── lines ──
    def _line(self):
        if self.boxes[-1][-1]:
            self.boxes[-1].append([])

    def _add(self, t):
        self.boxes[-1][-1].append(t)

    def handle_data(self, data):
        if self.away or not data:
            return
        if self.struck:
            self.cut = self.cut or bool(data.strip())
            return
        if self.tables and self.tables[-1]['cell'] is None:
            if not data.strip():
                return                                    # the line breaks between the tags of a table
        if self.pre:
            for k, part in enumerate(data.replace('\r\n', '\n').replace('\r', '\n').split('\n')):
                if k:
                    self.boxes[-1].append([])
                self._add(PRE + part.expandtabs(8) if not self.boxes[-1][-1] else part.expandtabs(8))
            return
        t = re.sub(r'[ \t\r\n\f]+', ' ', data)
        if t == ' ' and (not self.boxes[-1][-1] or self.boxes[-1][-1][-1][-1:] in ' \xa0'):
            return
        self._add(t)

    # ── tags ──
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID:
            self.handle_endtag(tag)

    def handle_starttag(self, tag, attrs):
        self.count += 1
        if self.count > MAX_TAGS:
            raise ValueError('This e-mail is too large to read')
        a = {k: (v or '') for k, v in attrs}
        style = a.get('style', '')
        if tag == 'br':
            if not self.away and not self.struck:
                self.boxes[-1].append([])
            return
        if tag == 'img':
            src = a.get('src', '')
            if not self.away and not self.struck and re.match(r'(?i)cid:', src):
                self._add(' ' + PIC % re.sub(r'(?i)^cid:', '', src).strip()[:200] + ' ')
            return
        if tag in ('hr',):
            self._line()
            return
        if tag in _VOID:
            return
        if tag in ('tr', 'td', 'th', 'table', 'li', 'p'):
            self._shut(tag)
        hid = tag in _AWAY or bool(_HIDDEN.search(style))
        lined = tag in _STRUCK or bool(_LINED.search(style))
        pre = tag == 'pre' or bool(re.search(r'white-space\s*:\s*pre(?!-line)', style, re.I)) and tag in ('div', 'p', 'pre')
        self.stack.append((tag, hid, lined, pre))
        self.away += hid
        self.struck += lined
        self.pre += pre
        if tag == 'table':
            self._line()
            self.tables.append({'rows': [], 'row': None, 'cell': None, 'at': len(self.boxes)})
        elif tag == 'tr' and self.tables:
            self.tables[-1]['row'] = []
        elif tag in ('td', 'th') and self.tables:
            t = self.tables[-1]
            if t['row'] is None:
                t['row'] = []
            span = lambda k: max(1, min(MAX_SPAN if k == 'colspan' else 200, int(re.match(r'\d+', a.get(k, '') or '1').group(0)) if re.match(r'\d+', a.get(k, '') or '1') else 1))      # noqa: E731
            t['cell'] = {'wide': span('colspan'), 'high': span('rowspan'), 'tables': 0, 'skip': bool(hid)}
            self.boxes.append([[]])
        elif tag in _BLOCK:
            self._line()
            if tag in ('ul', 'ol'):
                self.lists.append(0 if tag == 'ol' else None)
            elif tag == 'li' and not self.away and not self.struck:
                if self.lists and self.lists[-1] is not None:
                    self.lists[-1] += 1
                    self._add('%d. ' % self.lists[-1])
                else:
                    self._add('- ')

    def _shut(self, tag):
        """What the mail program did not close: a cell before the next cell, a row before the next row — in the table that is open."""
        ends = {'td': ('td', 'th'), 'th': ('td', 'th'), 'tr': ('td', 'th', 'tr'), 'li': ('li',), 'p': ('p',), 'table': ('p',)}[tag]
        while True:
            k = next((k for k in range(len(self.stack) - 1, -1, -1) if self.stack[k][0] in ends or self.stack[k][0] == 'table' or tag in ('li', 'p', 'table') and self.stack[k][0] in ('ul', 'ol', 'td', 'th', 'div')), None)
            if k is None or self.stack[k][0] not in ends:
                return
            self.handle_endtag(self.stack[k][0])

    def handle_endtag(self, tag):
        if tag == 'br':
            self.boxes[-1].append([])
            return
        if tag == 'p' and not any(s[0] == 'p' for s in self.stack):
            self._line()
            return
        # only down to the table that is open: a stray </div> in a cell does not close what stands around the table
        low = max((k for k, s in enumerate(self.stack) if s[0] == 'table'), default=-1)
        at = next((k for k in range(len(self.stack) - 1, max(low, 0) - 1 if tag == 'table' else low, -1) if self.stack[k][0] == tag), None)
        if at is None:
            return
        if tag in ('b', 'i', 'u', 'span', 'font', 'a', 'em', 'strong') and any(s[0] in ('td', 'th', 'tr', 'p', 'div', 'li') for s in self.stack[at + 1:]):
            t = self.stack.pop(at)                          # <b><p>…</b></p>: only this one
            self.away -= t[1]
            self.struck -= t[2]
            self.pre -= t[3]
            return
        while len(self.stack) > at:
            name, hid, lined, pre = self.stack.pop()
            self._closed(name)
            self.away -= hid
            self.struck -= lined
            self.pre -= pre

    def _closed(self, tag):
        if tag in ('td', 'th') and self.tables and self.tables[-1]['cell'] is not None:
            t = self.tables[-1]
            c = t['cell']
            box = self.boxes.pop()
            lines = _lines(box)
            c['lines'] = [] if c.pop('skip') else lines
            c['all'] = [re.sub(r'\s+', ' ', ''.join(p).replace('\xa0', ' ').replace(PRE, '')).strip() for p in box] if c['lines'] else []      # 1D45: with its empty lines
            t['row'].append(c)
            t['cell'] = None
        elif tag == 'tr' and self.tables and self.tables[-1]['row'] is not None:
            t = self.tables[-1]
            t['rows'].append(t['row'])
            t['row'] = None
        elif tag == 'table' and self.tables:
            t = self.tables.pop()
            if t['row']:
                t['rows'].append(t['row'])
            out, real = _table(t['rows'])
            self._line()
            for ln in out:
                self.boxes[-1][-1].append(ln)
                self.boxes[-1].append([])
            if self.tables and self.tables[-1]['cell'] is not None and real:
                self.tables[-1]['cell']['tables'] += 1
        elif tag in _BLOCK:
            self._line()
            if tag in ('ul', 'ol') and self.lists:
                self.lists.pop()

    def lines(self):
        while self.stack:
            self.handle_endtag(self.stack[-1][0])
        return _lines(self.boxes[0])


def _lines(box):
    out = []
    for pieces in box:
        t = ''.join(pieces).replace('\xa0', ' ').replace('\u200b', '').replace('\ufeff', '').rstrip()
        if PRE in t:
            t = t.replace(PRE, '')
        elif '\t' not in t:
            t = re.sub(r'(?<! ) {2}(?! )', ' ', t).strip() if re.search(r'\S {3,}\S', t) else re.sub(r' {2,}', ' ', t).strip()
        t = re.sub(r'^(?:- |\d{1,3}\. )(?=(?:\(?(?:\d{1,2}|[a-z]|[ivx]{1,4})[.)]|[-\u2022\u00b7\u25aa*])\s)', '', t)      # the item's own number is in its words already
        if t.strip():
            out.append(t)
    return out


def _table(rows):
    """(lines, is it a real table) of a table: its rows with their cells apart by tabs — or, when it only lays the page out, what stands in it."""
    rows = [r for r in rows if r]
    if not rows:
        return [], False
    wide = max(sum(c['wide'] for c in r) for r in rows)
    out, over, real = [], {}, False              # over: {column: [rows left, words]} — a cell that stands over several rows
    for r in rows:
        full = [c for c in r if c['lines']]
        if any(c['tables'] or any('\t' in x for x in c['lines']) for c in r) or len(full) == 1 and not over and (len(r) == 1 or wide == 1 or len(full[0]['lines']) > 3):
            for c in r:                                   # a table in a cell, or one cell alone: its lines one after another
                out += c['lines']
            real = real or any(c['tables'] for c in r)
            over = {k: [n - 1, w] for k, (n, w) in over.items() if n > 1}
            continue
        # "Ocean freight / THC / B/L" in one cell and "RM 900 / RM 450 / RM 150" beside it: as many rows as lines
        tall = max((len(c['lines']) for c in full), default=0)
        same = [c for c in full if len(c['lines']) == tall]
        split = tall >= 2 and len(same) >= 2 and all(len(c['lines']) in (1, tall) for c in full) and any(all(_MONEY.search(x) for x in c['lines']) for c in same) \
            and any(not any(_MONEY.search(x) for x in c['lines']) for c in same)
        if not split and tall >= 2 and not over and len(full) >= 2:                    # 1D45: "Low loader / Cargo" beside five sizes and five prices: line by line, the empty ones too
            each = cell_lines.split([c['all'] for c in r]) if all('all' in c for c in r) else None      # (a table of a PDF, page_grid.py, has the lines of its cells alone)
            if each:
                for part in each:
                    cells = [w for c, x in zip(r, part) for w in [x] + [''] * (c['wide'] - 1)]
                    if any(cells):
                        out.append('\t'.join(cells).rstrip('\t'))
                real = True
                continue
        for k in range(tall if split else 1):
            cells, col, k_ = [], 0, 0
            queue = list(r)
            while queue or any(x >= col for x in over):
                if col in over and k == 0 or col in over and split:
                    cells.append(over[col][1])
                    col += 1
                    continue
                if not queue:
                    cells.append('')
                    col += 1
                    continue
                c = queue.pop(0)
                ln = c['lines']
                words = (ln[k] if len(ln) == tall else ln[0] if k == 0 and ln else '') if split else ' '.join(x.strip() for x in ln)
                cells.append(re.sub(r'\s+', ' ', words).strip())
                cells += [''] * (c['wide'] - 1)
                if k == 0 and c['high'] > 1:
                    # what stands beside several rows is said for each of them: a unit, a port, a fee — not a figure (one sum for all) nor a remark
                    say = cells[col] if cells[col] and not re.search(r'\d{3}|\d[.,]\d', cells[col]) and not re.fullmatch(r'\W*\d*\W*', cells[col]) and len(cells[col]) <= 60 else ''
                    for j in range(c['wide']):
                        c.setdefault('_over', []).append((col + j, c['high'], say if j == 0 else ''))
                col += c['wide']
                k_ += 1
                if col > 200:
                    break
            if any(cells):
                out.append('\t'.join(cells).rstrip('\t'))
                real = real or sum(1 for x in cells if x) > 1
        over = {k: [n - 1, w] for k, (n, w) in over.items() if n > 1}
        for c in r:
            for col, high, say in c.pop('_over', []):
                over[col] = [high - 1, say]
    return out, real


def read(html):
    """(the lines as one text with the places of its pictures, were words left out because they are crossed out?)"""
    html = str(html or '')
    html = re.sub(r'(?s)<!--.*?-->', ' ', html)
    html = re.sub(r'<!\[[^\]>]*\]>|<!\[endif\]-*>', '', html)
    p = _Reader()
    p.feed(html)
    p.close()
    return '\n'.join(p.lines()), p.cut


def clean(text):
    """The text without the places of the pictures."""
    out = []
    for ln in str(text or '').split('\n'):
        t = PIC_RX.sub(' ', ln)
        if t != ln:
            t = '\t'.join(re.sub(r' {2,}', ' ', x).strip() for x in t.split('\t')).rstrip()
            if not t.strip():
                continue
        out.append(t)
    return '\n'.join(out)
