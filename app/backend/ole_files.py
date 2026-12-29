"""V165A: read Outlook .msg e-mails and old Excel .xls workbooks without extra packages.

Both are "Compound File Binary" (OLE2) containers. This module has a small, strict reader for the
container, an Outlook message reader (subject, sender, date, body text, attachments) and a BIFF8
(.xls, Excel 97-2003) cell reader good enough for packing lists and supplier quotations
(text, numbers, formula results, merged layout ignored).
Nothing here writes files or runs content from the document.
"""
import datetime
import re
import struct

MAGIC = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
FREESECT, ENDOFCHAIN = 0xFFFFFFFF, 0xFFFFFFFE
MAX_STREAM = 60 * 1024 * 1024


class OleError(ValueError):
    pass


class Ole:
    def __init__(self, blob):
        if len(blob) < 512 or blob[:8] != MAGIC:
            raise OleError('Not an Outlook .msg / Excel .xls file')
        self.b = blob
        h = blob[:512]
        self.ss = 1 << struct.unpack_from('<H', h, 30)[0]
        self.mss = 1 << struct.unpack_from('<H', h, 32)[0]
        if self.ss not in (512, 4096):
            raise OleError('Unsupported file layout')
        nfat = struct.unpack_from('<I', h, 44)[0]
        self.dir_start = struct.unpack_from('<I', h, 48)[0]
        self.cutoff = struct.unpack_from('<I', h, 56)[0]
        minifat_start, nminifat = struct.unpack_from('<II', h, 60)
        difat_start, ndifat = struct.unpack_from('<II', h, 68)
        difat = list(struct.unpack_from('<109I', h, 76))
        s, guard = difat_start, 0
        while s not in (FREESECT, ENDOFCHAIN) and guard < ndifat + 1 and guard < 10000:
            d = self._sector(s)
            n = self.ss // 4
            vals = struct.unpack_from('<%dI' % n, d)
            difat += vals[:-1]
            s = vals[-1]
            guard += 1
        fat = []
        for sec in difat[:nfat]:
            if sec in (FREESECT, ENDOFCHAIN):
                continue
            fat += struct.unpack_from('<%dI' % (self.ss // 4), self._sector(sec))
        self.fat = fat
        self.minifat = []
        if nminifat and minifat_start not in (FREESECT, ENDOFCHAIN):
            raw = self._chain(minifat_start, self.fat)
            self.minifat = list(struct.unpack_from('<%dI' % (len(raw) // 4), raw))
        self.entries = []
        raw = self._chain(self.dir_start, self.fat)
        for i in range(len(raw) // 128):
            e = raw[i * 128:(i + 1) * 128]
            nlen = struct.unpack_from('<H', e, 64)[0]
            name = e[:max(0, nlen - 2)].decode('utf-16-le', 'replace')
            typ = e[66]
            left, right, child = struct.unpack_from('<III', e, 68)
            start = struct.unpack_from('<I', e, 116)[0]
            size = struct.unpack_from('<Q', e, 120)[0] if self.ss == 4096 else struct.unpack_from('<I', e, 120)[0]
            self.entries.append({'name': name, 'type': typ, 'left': left, 'right': right, 'child': child, 'start': start, 'size': size})
        if not self.entries or self.entries[0]['type'] != 5:
            raise OleError('Damaged file (no root entry)')
        root = self.entries[0]
        self.ministream = self._chain(root['start'], self.fat, root['size']) if root['size'] else b''

    def _sector(self, i):
        off = (i + 1) * self.ss
        if off >= len(self.b):
            raise OleError('Damaged file (sector out of range)')
        # 1C37: Excel often writes the last sector short (the file ends before a full 512 bytes) — pad it
        return self.b[off:off + self.ss].ljust(self.ss, b'\0')

    def _chain(self, start, fat, size=None):
        out, s, seen = bytearray(), start, set()
        while s not in (FREESECT, ENDOFCHAIN):
            if s in seen or s >= len(fat) or len(out) > MAX_STREAM:
                raise OleError('Damaged file (bad sector chain)')
            seen.add(s)
            out += self._sector(s)
            s = fat[s]
        return bytes(out if size is None else out[:size])

    def _mini(self, start, size):
        out, s, seen = bytearray(), start, set()
        while s not in (FREESECT, ENDOFCHAIN) and len(out) < size:
            if s in seen or s >= len(self.minifat):
                raise OleError('Damaged file (bad mini chain)')
            seen.add(s)
            out += self.ministream[s * self.mss:(s + 1) * self.mss]
            s = self.minifat[s]
        return bytes(out[:size])

    def read(self, entry):
        if entry['size'] < self.cutoff:
            return self._mini(entry['start'], entry['size'])
        return self._chain(entry['start'], self.fat, entry['size'])

    def children(self, idx):
        """Direct children of a storage (walks the red-black tree)."""
        out, stack, seen = [], [self.entries[idx]['child']], set()
        while stack:
            i = stack.pop()
            if i == FREESECT or i in seen or i >= len(self.entries):
                continue
            seen.add(i)
            e = self.entries[i]
            out.append(i)
            stack += [e['left'], e['right']]
        return out

    def find(self, idx, name):
        for i in self.children(idx):
            if self.entries[i]['name'].lower() == name.lower():
                return i
        return None


# ───────────────────────── Outlook .msg ─────────────────────────
def _prop(ole, idx, tag):
    """String / binary property __substg1.0_<tag><type> under storage idx."""
    for typ in ('001F', '001E', '0102'):
        i = ole.find(idx, '__substg1.0_' + tag + typ)
        if i is None:
            continue
        raw = ole.read(ole.entries[i])
        if typ == '001F':
            return raw.decode('utf-16-le', 'replace').rstrip('\x00')
        if typ == '001E':
            return raw.decode('cp1252', 'replace').rstrip('\x00')
        return raw
    return None


def _html_to_text(html, marked=False):
    """1D43: the page read as it is seen (mail_html); marked: with the places of its pictures."""
    import mail_html
    try:
        text = mail_html.read(html)[0]
        return text if marked else mail_html.clean(text)
    except Exception:  # noqa: BLE001 — a page nobody can follow: its words, as before
        return _tags_out(html)


def _tags_out(html):
    html = re.sub(r'(?is)<(script|style|head)[^>]*>.*?</\1>', ' ', html)
    # V1C22: a table cell keeps its paragraphs on one line (Outlook writes <td><p>…</p><p>…</p></td>), so a table
    # row comes out as one line with its cells separated by tabs
    html = re.sub(r'(?is)(<t[dh]\b[^>]*>)(.*?)(</t[dh]>)',
                  lambda m: m.group(1) + re.sub(r'(?i)<br\s*/?>|</p>|</div>|</li>', ' ', m.group(2)) + m.group(3), html)
    html = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>', '\n', html)
    html = re.sub(r'(?i)</td>|</th>', '\t', html)
    html = re.sub(r'<[^>]+>', ' ', html)
    import html as h
    t = h.unescape(html).replace('\xa0', ' ')
    t = re.sub(r'[ \t]*\t[ \t]*', '\t', t)
    t = re.sub(r'[ ]{2,}', ' ', t)
    t = '\n'.join(l.strip(' \t') for l in t.split('\n'))
    return re.sub(r'\n\s*\n+', '\n', t).strip()


_RTF_PREBUF = (b'{\\rtf1\\ansi\\mac\\deff0\\deftab720{\\fonttbl;}{\\f0\\fnil \\froman \\fswiss \\fmodern \\fscript '
               b'\\fdecor MS Sans SerifSymbolArialTimes New RomanCourier{\\colortbl\\red0\\green0\\blue0\r\n\\par '
               b'\\pard\\plain\\f0\\fs20\\b\\i\\u\\tab\\tx')


def rtf_decompress(data):
    """PR_RTF_COMPRESSED (MS-OXRTFCP): 'LZFu' compressed or 'MELA' stored RTF -> bytes."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 16:
        return b''
    comp_size, raw_size, kind = struct.unpack('<III', data[:12])
    body = data[16:]
    if kind == 0x414c454d:                       # 'MELA': not compressed
        return bytes(body[:raw_size])
    if kind != 0x75465a4c:                       # 'LZFu'
        return b''
    dic = bytearray(4096)
    dic[:len(_RTF_PREBUF)] = _RTF_PREBUF
    w = len(_RTF_PREBUF)
    out = bytearray()
    i, n = 0, len(body)
    while i < n:
        flags = body[i]
        i += 1
        for bit in range(8):
            if i >= n:
                break
            if flags & (1 << bit):
                if i + 1 >= n:
                    return bytes(out)
                word = (body[i] << 8) | body[i + 1]
                i += 2
                off, length = word >> 4, (word & 0xF) + 2
                if off == w:
                    return bytes(out)
                for k in range(length):
                    c = dic[(off + k) % 4096]
                    out.append(c)
                    dic[w] = c
                    w = (w + 1) % 4096
            else:
                c = body[i]
                i += 1
                out.append(c)
                dic[w] = c
                w = (w + 1) % 4096
            if len(out) > 20_000_000:
                return bytes(out)
    return bytes(out)


def _rtf_walk(rtf):
    """Text of an RTF document. For an e-mail written in HTML (\\fromhtml1) the HTML inside the RTF is rebuilt
    (MS-OXRTFEX: {\\*\\htmltag …} groups are HTML, \\htmlrtf … \\htmlrtf0 is RTF-only and skipped), so a table
    keeps its rows and cells. Otherwise \\cell is a tab and \\row / \\par a new line."""
    text = rtf.decode('latin-1') if isinstance(rtf, (bytes, bytearray)) else str(rtf)
    from_html = '\\fromhtml' in text[:400]
    out, i, n = [], 0, len(text)
    stack, skip_rtf = [], False
    dest_skip = 0                         # depth of an ignorable destination ({\\*\\…}, fonttbl, colortbl …)
    depth = 0
    html_tag_depth = None
    uc_skip = struck = 0
    while i < n:
        ch = text[i]
        if ch == '{':
            depth += 1
            stack.append((skip_rtf, html_tag_depth))
            i += 1
            m = re.match(r'\\\*\\htmltag\d*\s?', text[i:])
            if m and from_html:
                html_tag_depth = depth
                i += m.end()
                continue
            m = re.match(r'\\\*|\\(?:fonttbl|colortbl|stylesheet|info|pict|object|themedata|colorschememapping|latentstyles|datastore|xmlnstbl|listtable|listoverridetable|rsidtbl|generator|mmathPr)\b', text[i:])
            if m and not dest_skip:
                dest_skip = depth
            continue
        if ch == '}':
            if dest_skip == depth:
                dest_skip = 0
            skip_rtf, html_tag_depth = stack.pop() if stack else (False, None)
            depth -= 1
            if struck > depth:
                struck = 0
            i += 1
            continue
        if ch == '\\':
            m = re.match(r"\\(?:([a-zA-Z]+)(-?\d+)? ?|'([0-9a-fA-F]{2})|(.))", text[i:], re.S)
            if not m:
                i += 1
                continue
            i += m.end()
            word, arg, hexc, sym = m.group(1), m.group(2), m.group(3), m.group(4)
            in_tag = html_tag_depth is not None
            if dest_skip and not in_tag:
                continue
            if word == 'htmlrtf':
                skip_rtf = arg != '0'
                continue
            if skip_rtf and not in_tag:
                continue
            emit = None
            if hexc:
                if uc_skip:
                    uc_skip -= 1
                    continue
                emit = bytes([int(hexc, 16)]).decode('cp1252', 'replace')
            elif sym:
                emit = {'~': '\xa0', '-': '', '_': '-', '\n': '', '\r': ''}.get(sym, sym)
            elif word in ('par', 'line', 'row') and not in_tag:
                emit = '\n'
            elif word in ('par', 'line'):                                  # 1D43: a line break of the page's own source: "The" / "<b>Example Group"
                emit = '\n'
            elif word == 'cell' and not in_tag:
                emit = '\t'
            elif word == 'tab':
                emit = '\t'
            elif word in ('strike', 'striked') and not from_html:          # 1D43: an old price crossed out
                struck = depth if arg != '0' else 0
            elif word == 'plain' and struck:
                struck = 0
            elif word == 'u' and arg is not None:
                v = int(arg)
                emit = chr(v + 65536 if v < 0 else v)
                uc_skip = 1
            if emit is not None and (not struck or emit in '\n\t'):
                out.append(emit)
            continue
        if ch in '\r\n':
            i += 1
            continue
        if (dest_skip and html_tag_depth is None) or (skip_rtf and html_tag_depth is None):
            i += 1
            continue
        if uc_skip:
            uc_skip -= 1
            i += 1
            continue
        if not struck:
            out.append(ch)
        i += 1
    return ''.join(out), from_html


def _rtf_to_text(rtf, marked=False):
    """Readable text from PR_RTF_COMPRESSED: tables keep one row per line, cells separated by tabs."""
    raw = rtf_decompress(rtf)
    if not raw:
        return ''
    try:
        text, from_html = _rtf_walk(raw)
    except Exception:
        return ''
    if from_html:
        return _html_to_text(text, marked)
    text = '\n'.join(l.strip(' \t') for l in text.replace('\xa0', ' ').split('\n'))
    return re.sub(r'\n\s*\n+', '\n', text).strip()


def _sent(ole, at=0):
    """1C85 · when the e-mail was sent (PR_CLIENT_SUBMIT_TIME, else delivered): 'YYYY-MM-DD HH:MM' in Malaysian time, or ''."""
    import datetime
    i = ole.find(at, '__properties_version1.0')
    if i is None:
        return ''
    raw = ole.read(ole.entries[i])
    for want in (0x00390040, 0x0E060040):
        for off in range(24 if at else 32, len(raw) - 15, 16):
            if int.from_bytes(raw[off:off + 4], 'little') == want:
                ft = int.from_bytes(raw[off + 8:off + 16], 'little')
                if ft:
                    try:
                        t = datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=ft // 10) + datetime.timedelta(hours=8)
                    except OverflowError:
                        continue
                    return t.strftime('%Y-%m-%d %H:%M')
    return ''


def _from_html(raw):
    """The HTML of a message in the letters it was written in."""
    if not isinstance(raw, bytes):
        return raw
    said = re.search(rb'(?i)charset\s*=\s*["\']?([\w-]+)', raw[:4000])
    for enc in ('utf-8', said.group(1).decode('ascii', 'replace') if said else 'cp1252', 'cp1252'):
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode('latin-1')


def read_msg(blob):
    ole = Ole(blob)
    if ole.find(0, '__properties_version1.0') is None:
        raise OleError('This is not an Outlook e-mail (.msg)')
    return _message(ole, 0)


def _message(ole, at, deep=0):
    """The message in the storage `at`: 0 the file itself, else an e-mail attached to it (1D43: its words and files were lost)."""
    body = _prop(ole, at, '1000') or ''
    if isinstance(body, bytes):
        body = body.decode('utf-8', 'replace')
    html = _from_html(_prop(ole, at, '1013'))
    marked = _html_to_text(html, True) if isinstance(html, str) and html.strip() else ''
    if not marked:
        # V1C22: most Outlook mails carry no HTML part, only compressed RTF (which holds the HTML). Its tables keep
        # their rows; the plain body puts every table cell on a line of its own, which no reader can put back together.
        try:
            marked = _rtf_to_text(_prop(ole, at, '1009'), True)
        except Exception:
            marked = ''
    import eml_files
    atts, inner = [], []
    for i in ole.children(at):
        e = ole.entries[i]
        if e['type'] != 1 or not e['name'].startswith('__attach_version1.0_'):
            continue
        within = ole.find(i, '__substg1.0_3701000D')
        if within is not None:
            if deep < 3 and ole.find(within, '__properties_version1.0') is not None:
                try:
                    inner.append(_message(ole, within, deep + 1))
                except Exception:  # noqa: BLE001 — the message round it stands
                    pass
            continue
        name = _prop(ole, i, '3707') or _prop(ole, i, '3704') or _prop(ole, i, '3001') or 'attachment'
        data = _prop(ole, i, '3701')
        if isinstance(data, bytes) and data:
            cid = _prop(ole, i, '3712')
            atts.append({'name': str(name).strip()[:160], 'data': data, 'size': len(data), 'cid': cid.strip() if isinstance(cid, str) else ''})
    text = lambda tag: str(_prop(ole, at, tag) or '')      # noqa: E731
    return eml_files.whole({
        'subject': text('0037').strip(),
        'from': (text('0C1A') or text('0042')).strip(),
        'fromEmail': (text('5D01') or text('0C1F')).strip(),
        'to': text('0E04').strip(),
        'sent': _sent(ole, at),
        'attachments': atts,
    }, body, marked, inner)


# ───────────────────────── Excel 97-2003 .xls (BIFF8) ─────────────────────────
def _rk(v):
    d = (v & 0xFFFFFFFC)
    if v & 2:
        x = float(struct.unpack('<i', struct.pack('<I', d))[0] >> 2)
    else:
        x = struct.unpack('<d', b'\x00\x00\x00\x00' + struct.pack('<I', d))[0]
    return x / 100 if v & 1 else x


class _Reader:
    """Reads BIFF strings that may continue across CONTINUE records."""
    def __init__(self, parts):
        self.parts, self.p, self.o = parts, 0, 0

    def _need(self):
        while self.p < len(self.parts) and self.o >= len(self.parts[self.p]):
            self.p += 1
            self.o = 0

    def u8(self):
        self._need()
        v = self.parts[self.p][self.o]
        self.o += 1
        return v

    def u16(self):
        return self.u8() | (self.u8() << 8)

    def u32(self):
        return self.u16() | (self.u16() << 16)

    def skip(self, n):
        for _ in range(n):
            self.u8()

    def string(self):
        n = self.u16()
        flags = self.u8()
        rich = self.u16() if flags & 8 else 0
        ext = self.u32() if flags & 4 else 0
        wide = flags & 1
        out, remaining = [], n
        while remaining > 0:
            part = self.parts[self.p]
            if self.o >= len(part):  # characters continue in the next CONTINUE record, which starts with a flag byte
                self.p += 1
                self.o = 0
                part = self.parts[self.p]
                wide = part[0] & 1
                self.o = 1
            if wide:
                k = min(remaining, (len(part) - self.o) // 2)
                out.append(part[self.o:self.o + 2 * k].decode('utf-16-le', 'replace'))
                self.o += 2 * k
            else:
                k = min(remaining, len(part) - self.o)
                out.append(part[self.o:self.o + k].decode('latin-1'))
                self.o += k
            if k == 0:
                self.o = len(part)
            remaining -= k
        self.skip(rich * 4 + ext)
        return ''.join(out)


def _records(data):
    i = 0
    while i + 4 <= len(data):
        rt, ln = struct.unpack_from('<HH', data, i)
        yield rt, data[i + 4:i + 4 + ln]
        i += 4 + ln


def _short_str(d, off, lenbytes=2):
    n = struct.unpack_from('<H', d, off)[0] if lenbytes == 2 else d[off]
    off += lenbytes
    flags = d[off]
    off += 1
    if flags & 1:
        return d[off:off + 2 * n].decode('utf-16-le', 'replace')
    return d[off:off + n].decode('latin-1')


_BUILTIN = {9: '0%', 10: '0.00%', 2: '0.00', 4: '#,##0.00', 14: 'dd/mm/yyyy', 15: 'd-mmm-yy', 16: 'd-mmm', 17: 'mmm-yy', 22: 'dd/mm/yyyy h:mm'}


def read_xls(blob, max_rows=5000, max_cols=80, formats=False):
    """[(sheet name, visible, rows)] with rows as lists of str / float / None. formats (1D07): as the sheet shows it — the
    currency and the unit of a number format, dates, per cent, no hidden rows and columns (sheet_cells.shown)."""
    ole = Ole(blob)
    wi = ole.find(0, 'Workbook')
    if wi is None:
        wi = ole.find(0, 'Book')
    if wi is None:
        raise OleError('This is not an Excel workbook (.xls)')
    data = ole.read(ole.entries[wi])
    recs = list(_records(data))
    sst, sheets, fmts, xfs = [], [], dict(_BUILTIN), []
    for k, (rt, d) in enumerate(recs):
        if formats and rt == 0x041E and len(d) > 4:     # FORMAT
            try:
                fmts[struct.unpack_from('<H', d, 0)[0]] = _short_str(d, 2)
            except (struct.error, IndexError, UnicodeDecodeError):
                pass
        elif formats and rt == 0x00E0 and len(d) >= 4:  # XF: the number format of a cell style
            xfs.append(struct.unpack_from('<H', d, 2)[0])
        if rt == 0x0085:  # BOUNDSHEET
            pos = struct.unpack_from('<I', d, 0)[0]
            hidden, kind = d[4], d[5]
            if kind == 0:
                sheets.append((pos, _short_str(d, 6, 1), hidden == 0))
        elif rt == 0x00FC:  # SST
            parts = [d[8:]]
            j = k + 1
            while j < len(recs) and recs[j][0] == 0x003C:
                parts.append(recs[j][1])
                j += 1
            r = _Reader(parts)
            total = struct.unpack_from('<I', d, 4)[0]
            try:
                for _ in range(total):
                    sst.append(r.string())
            except IndexError:
                pass
    out = []
    for pos, name, visible in sheets:
        cells, styles, no_row, no_col = {}, {}, set(), set()
        i = pos
        last_formula = None
        while i + 4 <= len(data):
            rt, ln = struct.unpack_from('<HH', data, i)
            d = data[i + 4:i + 4 + ln]
            i += 4 + ln
            if rt == 0x000A and i > pos + 4:  # EOF of this sheet
                break
            try:
                if formats and rt in (0x0203, 0x027E, 0x0006):
                    r, c, x = struct.unpack_from('<HHH', d)
                    styles[(r, c)] = x
                elif formats and rt == 0x00BD:
                    r, c = struct.unpack_from('<HH', d)
                    for k2 in range((len(d) - 6) // 6):
                        styles[(r, c + k2)] = struct.unpack_from('<H', d, 4 + k2 * 6)[0]
                elif formats and rt == 0x0208 and struct.unpack_from('<H', d, 12)[0] & 0x20:  # ROW, hidden
                    no_row.add(struct.unpack_from('<H', d, 0)[0])
                elif formats and rt == 0x007D and struct.unpack_from('<H', d, 8)[0] & 1:      # COLINFO, hidden
                    a, b = struct.unpack_from('<HH', d)
                    no_col |= set(range(a, min(b, a + 300) + 1))
                if rt == 0x00FD:  # LABELSST
                    r, c, _, idx = struct.unpack_from('<HHHI', d)
                    cells[(r, c)] = sst[idx] if idx < len(sst) else ''
                elif rt == 0x0203:  # NUMBER
                    r, c, _ = struct.unpack_from('<HHH', d)
                    cells[(r, c)] = struct.unpack_from('<d', d, 6)[0]
                elif rt == 0x027E:  # RK
                    r, c, _, v = struct.unpack_from('<HHHI', d)
                    cells[(r, c)] = _rk(v)
                elif rt == 0x00BD:  # MULRK
                    r, c = struct.unpack_from('<HH', d)
                    n = (len(d) - 6) // 6
                    for k2 in range(n):
                        cells[(r, c + k2)] = _rk(struct.unpack_from('<I', d, 4 + k2 * 6 + 2)[0])
                elif rt == 0x0204:  # LABEL
                    r, c, _ = struct.unpack_from('<HHH', d)
                    cells[(r, c)] = _short_str(d, 6)
                elif rt == 0x0006:  # FORMULA (cached result)
                    r, c, _ = struct.unpack_from('<HHH', d)
                    raw = d[6:14]
                    if raw[6:8] == b'\xff\xff':
                        if raw[0] == 0:
                            last_formula = (r, c)
                        elif raw[0] == 1:
                            cells[(r, c)] = bool(raw[2])
                    else:
                        cells[(r, c)] = struct.unpack('<d', raw)[0]
                elif rt == 0x0207 and last_formula:  # STRING (result of the formula above)
                    cells[last_formula] = _short_str(d, 0)
                    last_formula = None
            except struct.error:
                continue
        if formats:
            cells = {k: v for k, v in cells.items() if k[0] not in no_row and k[1] not in no_col}
            import sheet_cells
            dollar = not sheet_cells.ringgit(cells.values())
            for k, v in cells.items():
                f = fmts.get(xfs[styles[k]]) if styles.get(k) is not None and styles[k] < len(xfs) else None
                if f and isinstance(v, float):
                    plain = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', '', f.split(';')[0])
                    cells[k] = sheet_cells.excel_day(v) if re.search(r'[dy]', plain, re.I) and 30000 < v < 80000 else sheet_cells.shown(v, f, dollar)
            drop = sorted(no_row)
            cells = {(r - sum(1 for x in drop if x < r), c): v for (r, c), v in cells.items()} if drop else cells
        if cells:
            nr = min(max(r for r, _ in cells) + 1, max_rows)
            nc = min(max(c for _, c in cells) + 1, max_cols)
            rows = [[None] * nc for _ in range(nr)]
            for (r, c), v in cells.items():
                if r < nr and c < nc:
                    rows[r][c] = v
        else:
            rows = []
        out.append((name, visible, rows))
    return out
