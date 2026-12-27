"""V165A: read Boilermech packing lists (.xls / .xlsx) and explain the shipping volume.

Why the same boiler can be 900 m³ on one packing list and 1,100 m³ on another: the volume is the sum of the
OUTER packing dimensions (L × W × H) of every package — it does not follow the weight. It changes with what is
in the shipment (scope), how each component is packed (frame / crate size, how many items per crate, bundle
counts) and with mistakes in the sheet (a volume that is not L × W × H, a total row that is not the sum).

This module reads every package row (package no., description, weight, L / W / H in metres, volume, how many
identical packages "L-55 TO L-65 (11 CRATES)"), checks the arithmetic, and compares several lists component by
component so the difference can be traced to the packages that cause it. Nothing is saved.
"""
import io
import re
import statistics

MAX_BYTES = 25 * 1024 * 1024
PKG_ID = re.compile(r'^\s*([A-Z]{1,3})\s*-\s*(\d{1,4})([A-Z]?)\b', re.I)
RANGE = re.compile(r'^\s*([A-Z]{1,3})\s*-\s*(\d{1,4})[A-Z]?\s*(?:TO|-|~|–)\s*(?:([A-Z]{1,3})\s*-\s*)?(\d{1,4})', re.I)
COUNT = re.compile(r'\(\s*(\d{1,4})\s*(CASES?|CRATES?|PALLETS?|PACKAGES?|PKGS?|BUNDLES?|SKIDS?|BOXES|UNITS?|PCS)\s*\)', re.I)

CATEGORIES = [
    ('Steam drum', r'STEAM\s+DRUM'), ('Water drum', r'WATER\s+DRUM|MUD\s+DRUM'),
    ('Boiler tubes', r'BOILER\s+TUBE|DIA\.?\s+TUBE|TUBE\s+NO'),
    ('Headers', r'HEADER'), ('Economizer', r'ECONOMI[SZ]ER'), ('Superheater', r'SUPER\s*HEATER'),
    ('Refractory / insulation', r'BRICK|REFRACT|TILE|MORTAR|REFCAST|CASTABLE|INSULATION|CERAMIC|FIBRE|FIBER|ROCKWOOL|CEMENT|MIDCRETE'),
    ('Furnace / grate', r'GRATE|FURNACE|FIRE\s*BAR|FIRE\s+DOOR|STOKER'),
    ('Fans / blowers', r'\bFANS?\b|BLOWER|IMPELLER'),
    ('Ash conveyors', r'CONVEYOR|AUGER|TROUGH'),
    ('Duct / chimney / transition', r'DUCT|CHIMNEY|DAMPER|TRANSITION|HOPPER|CYCLONE|MULTICLONE'),
    ('Platforms / walkways / steel', r'WALKWAY|PLATFORM|LADDER|STAIR|HANDRAIL|STRUCTURE|COLUMN|BEAM|\d{2,3}\s*X\s*\d{2,3}\s*[ICH]\b|TMX|WUY|WUX|FWUY'),
    ('Piping / valves', r'PIP(E|ING)|VALVE|FLANGE|FITTING'),
    ('Panels / electrical', r'PANEL|CABLE|ELECTRIC|MOTOR|INSTRUMENT'),
    ('Plates / casing', r'PLATE|CASING|SHEET'),
]


def _txt(v):
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        v = int(v)                                         # a DO number typed as a number is "24384", not "24384.0"
    return re.sub(r'\s+', ' ', str(v if v is not None else '')).strip()


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    t = str(v).strip().replace(',', '')
    try:
        return float(t)
    except ValueError:
        m = re.fullmatch(r'X\s*(\d+(?:\.\d+)?)', t, re.I)
        return None if not m else None


def category(desc):
    d = desc.upper()
    for name, rx in CATEGORIES:
        if re.search(rx, d):
            return name
    return 'Other'


# The same Boilermech component is written differently from list to list ("SK 34 FIREBRICKS 3\" (T)",
# "SK34 FIREBRICK (3\" THK)"; "ID FAN VIBRAN 73 SISW CL4", "ID FAN MODEL : 730 SWSI"). Known components get one name.
CANON = [
    (r'STEAM\s+DRUM', 'STEAM DRUM'), (r'WATER\s+DRUM|MUD\s+DRUM', 'WATER DRUM'), (r'\bTOP\s+HEADER|\bHEADERS?\b', 'HEADERS'),
    (r'2\s*("|\'\'|IN(CH)?)\s*DIA\.?\s+TUBE', '2" BOILER TUBES'), (r'3\s*("|\'\'|IN(CH)?)\s*DIA\.?\s+TUBE', '3" BOILER TUBES'),
    (r'\bID\s+FAN\b|INDUCED\s+DRAFT\s+FAN', 'ID FAN'), (r'\bFD\s+FAN\b|FORCED?\s+DRAFT\s+FAN', 'FD FAN'), (r'\bFF\s+FAN\b', 'FF FAN'),
    (r'\bSA\s+FAN\b|SECONDARY\s+AIR\s+FAN', 'SECONDARY AIR FAN'), (r'SCAVENGE\s+FAN', 'SCAVENGE FAN'),
    (r'FIRE\s*BRICK', 'FIREBRICK'), (r'RED\s+BRICK', 'RED BRICK'), (r'REFRACTORY\s+TILE', 'REFRACTORY TILE'), (r'INSULATION\s+TILE', 'INSULATION TILE'),
    (r'MORTAR', 'MORTAR'), (r'(REFCAST|ECOKAST)\s*(MIDCRETE)|MIDCRETE', 'CASTABLE MIDCRETE'), (r'REFCAST\s*1400|ECOKAST\s*14\b', 'CASTABLE 1400'),
    (r'REFCAST\s*1500|ECOKAST\s*15\b', 'CASTABLE 1500'), (r'ROCKWOOL|STONEWOOL|ISOWOOL|PROROX|CERAMIC\s+FIB', 'INSULATION WOOL'),
    (r'CEMENT|GROUT', 'CEMENT / GROUT'), (r'VIBRATING\s+GRATE|\bVG\s+STRUCTURE', 'VIBRATING GRATE'),
    (r'SUBMERGED\s+ASH\s+CONVEYOR\s+HEAD', 'SUBMERGED ASH CONVEYOR HEAD'), (r'SUBMERGED\s+ASH\s+CONVEYOR', 'SUBMERGED ASH CONVEYOR TROUGH'),
    (r'MAIN\s+ASH\s+CONVEYOR\s+HEAD', 'MAIN ASH CONVEYOR HEAD'), (r'MAIN\s+ASH\s+CONVEYOR', 'MAIN ASH CONVEYOR TROUGH'),
    (r'ASH\s+CONVEYOR\s+BELOW\s+ASH\s+HOPPER', 'ASH CONVEYOR BELOW ASH HOPPER'), (r'ASH\s+CONVEYOR\s+BELOW\s+DUST', 'ASH CONVEYOR BELOW DUST COLLECTOR'),
    (r'AUGER\s+CONVEYOR', 'AUGER CONVEYOR'), (r"ASH\s+HOPPER\s+'?A'?", "ASH HOPPER A"), (r"ASH\s+HOPPER\s+'?B'?", "ASH HOPPER B"),
    (r'BOILER\s+CONTROL\s+PANEL', 'BOILER CONTROL PANEL'), (r'GAS\s+DUCT\s+DAMPER', 'GAS DUCT DAMPER'), (r'FORCE\s+DRAFT\s+DUCT\s+ON', 'FD DUCT DAMPER'),
    (r'FORCE\s+DRAFT\s+DUCT\s+ADAPTOR', 'FD DUCT ADAPTOR'), (r'FORCE\s+DRAFT\s+DUCT', 'FD DUCT (3-WAY)'), (r'SECONDARY\s+AIR\s+AND\s+FUEL', 'SECONDARY AIR & FUEL FEEDER DUCT'),
    (r'SECONDARY\s+AIR\s+DUCT', 'SECONDARY AIR DUCT'), (r'CHIMNEY\s+PLATE', 'CHIMNEY PLATES'), (r'MS\s+CHIMNEY|SS\s+CHIMNEY', 'CHIMNEY'),
    (r'CHIMNEY\s+BASE\s+RING', 'CHIMNEY BASE RING'), (r'FIRE\s+DOOR', 'FIRE DOOR'), (r'GRATE\s+ASH\s+DISCHARGE', 'GRATE ASH DISCHARGE CHUTE'),
    (r'WALKWAY\s+T-?5', 'WALKWAY T-5'), (r'UPPER\s+FRONT\s+PLATE', 'UPPER FRONT PLATE'), (r'DC\d.*SHORT\s+PIPE|DOWN\s*COMER', 'DOWNCOMER PIPES'),
    (r'SAFETY\s+V(A)?LV', 'SAFETY VALVE'), (r'AIR\s+COMPRESSOR', 'AIR COMPRESSOR'), (r'AIR\s+DRYER', 'AIR DRYER'),
    (r'DUST\s+COLLECTOR\s+CONE', 'DUST COLLECTOR CONES'), (r'CONVEYOR\s+CHAIN', 'CONVEYOR CHAIN'), (r'GEAR\s+MOTOR', 'GEAR MOTOR'),
    (r'(STUCCO|STUCKO|SYUCCO)|ALUMINIUM\s+SHEET', 'ALUMINIUM CLADDING'),
]


def item_key(desc):
    """Same component on different lists: one name for known components, otherwise the description without
    serial / boiler numbers, sizes in brackets, quantities and plural endings."""
    d = (desc or '').upper()
    for rx, name in CANON:
        if re.search(rx, d):
            return name
    m = re.match(r'^\s*((?:[A-Z]{1,3}/)?[A-Z]{1,4}-\d{1,3}[A-Z]?)\s*=', d)   # steel member codes: "V/WUX-01 = 400X200I = 6453"
    if m:
        return m.group(1)
    d = re.sub(r'\bS/?NO\.?\s*\S+|\bBMWT\s*\d+\w*|\bPB\s*\d+\w*|\bNO\.\s*\d+\b', ' ', d)
    d = re.sub(r'\(.*?\)|\bC/W\b|[^A-Z ]', ' ', d)
    d = ' '.join(w[:-1] if len(w) > 3 and w.endswith('S') and not w.endswith('SS') else w for w in d.split())
    return re.sub(r'\s+', ' ', d).strip()[:60]


_CANON_NAMES = None


def part_key(desc):
    """The same PART on two lists — finer than item_key: numbers stay ("PLATFORM LEVEL 1" is not "PLATFORM LEVEL 3",
    "PANEL 2" is not "PANEL 5"), while serial / boiler numbers and bracketed codes still go. Bulk families that pack
    alike (tubes, bricks, insulation, headers …) keep their family name, so any bundle of them compares."""
    global _CANON_NAMES
    if _CANON_NAMES is None:
        _CANON_NAMES = {n for _, n in CANON}
    k = item_key(desc)
    if k in _CANON_NAMES:
        return k
    d = (desc or '').upper()
    d = re.sub(r'\bS/?NO\.?\s*\S+|\bBMWT\s*\d+\w*|\bPB\s*\d+\w*', ' ', d)
    d = re.sub(r'\(.*?\)|\bC/W\b|[^A-Z0-9 ]', ' ', d)
    d = ' '.join(w[:-1] if len(w) > 3 and w.endswith('S') and not w.endswith('SS') else w for w in d.split())
    return re.sub(r'\s+', ' ', d).strip()[:80]


TUBE_REF = re.compile(r"TUBE\s+REF\.?\s*([A-Z]{1,3})[\s-]*(\d{0,2}[A-Z]?)(?![A-Z0-9])", re.I)


def tube_refs(p):
    """Tube drawing references in a bundle: ["BB-9", "BB-14"] / ["FF-A"] / ["FS"]. Empty when it is not a tube bundle."""
    out = []
    for it in p.get('items') or []:
        m = TUBE_REF.search(str(it.get('desc') or ''))
        if m:
            fam, suf = m.group(1).upper(), m.group(2).upper()
            out.append(fam + ('-' + suf if suf else ''))
    return out


def like_key(p):
    """The same thing packed on another list, for a size-for-size comparison — finer than part_key where one family name
    hides different shapes. Tube bundles: boiler-bank tubes (BB-…) are alike whatever the reference numbers in the bundle;
    wall / roof / floor tubes are only compared with a bundle of exactly the same references (FR-1A is not FR-1B)."""
    k = part_key(p.get('desc') or '')
    refs = tube_refs(p)
    if not refs:
        return k
    fams = {r.split('-')[0] for r in refs}
    if fams == {'BB'}:
        return k + ' · BB'
    return k + ' · ' + '+'.join(sorted(set(refs)))


def _sheets_from_file(blob, name):
    low = (name or '').lower()
    if low.endswith('.xls') or blob[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        import ole_files
        return [(n, rows) for n, visible, rows in ole_files.read_xls(blob) if visible and rows]
    if low.endswith(('.xlsx', '.xlsm')) or blob.startswith(b'PK'):
        import warnings
        import openpyxl
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            wb = openpyxl.load_workbook(io.BytesIO(blob), data_only=True, read_only=True)
        out = []
        for ws in wb.worksheets:
            if getattr(ws, 'sheet_state', 'visible') != 'visible':
                continue
            rows = [list(r) for r in ws.iter_rows(values_only=True, max_row=6000)]
            out.append((ws.title, rows))
        return out
    if low.endswith('.pdf') or blob[:5] == b'%PDF-':
        import packing_pdf                                  # V1C·5: a PDF saved from Excel, rebuilt into the same rows
        return packing_pdf.sheets(blob, name)              # V1C·9: a scanned PDF goes on to packing_scan from there
    import packing_scan
    if packing_scan.is_image(name, blob):                   # V1C·9: a photo or a scan saved as a picture
        return packing_scan.sheets(blob, name)
    raise ValueError('Upload the packing list as Excel (.xls or .xlsx), as a PDF, or as a scan (PDF, JPG, PNG, TIFF)')


MAX_SCAN_BYTES = 40 * 1024 * 1024      # a scanned PDF is pictures: bigger than the Excel file it was printed from
HEADER_ROWS = 40          # the table heading is looked for this far down (a logo or an address block can stand above it)


def _layout(rows):
    """Column positions from the header block.

    V1C·8: the heading may stand anywhere in the first 40 rows, and the column names are read ONLY from the heading
    block itself (the DESCRIPTION row, up to three rows around it, never past the first package row) — a goods
    description such as "VOLUME DAMPER" can therefore never be taken for the volume column."""
    L = {'desc': None, 'kg': None, 'l': None, 'cbm': None, 'kgTotal': None, 'uom': None, 'qty': None, 'hdr': 0}
    top = rows[:HEADER_ROWS]
    up = [[_txt(v).upper() for v in r] for r in top]
    lwh = lambda c: next((j for j in range(len(c) - 2) if c[j] == 'L' and c[j + 1] == 'W' and c[j + 2] == 'H'), None)
    anchor = next((i for i, c in enumerate(up) if any(re.match(r'^DESCRIPTIONS?\b', t) for t in c)), None)
    if anchor is None:
        anchor = next((i for i, c in enumerate(up) if lwh(c) is not None), None)
    if anchor is None:
        return None
    lo, hi = max(0, anchor - 3), min(len(top), anchor + 4)
    for i in range(anchor + 1, hi):
        if up[i] and _is_pkg_id(up[i][0]):
            hi = i                                    # the first package row ends the heading
            break
    for i in range(lo, hi):
        cells = up[i]
        for j, t in enumerate(cells):
            if L['desc'] is None and re.match(r'^DESCRIPTIONS?\b', t):
                L['desc'] = j
                L['hdr'] = max(L['hdr'], i)
            if L['kg'] is None and 'WEIGHT' in t and 'TOTAL' not in t:
                L['kg'] = j
                L['hdr'] = max(L['hdr'], i)
            if re.search(r'TOTAL\s*(VOLUME|\(\s*M\s*[³3]|M\s*[³3]|CBM)|^VOLUME|^CBM$|^M3$', t):
                L['cbm'] = j
            if re.search(r'^TOTAL\s*WEIGHT', t):
                L['kgTotal'] = j
            if t == 'TOTAL' and i + 1 < hi and j < len(up[i + 1]) and 'WEIGHT' in up[i + 1][j]:
                L['kgTotal'] = j
            if t == 'UOM':
                L['uom'] = j
            if t == 'QTY' and L['qty'] is None:
                L['qty'] = j
        j = lwh(cells)
        if j is not None:
            L['l'] = j
            L['hdr'] = max(L['hdr'], i)
    if L['kg'] is None or L['l'] is None:
        return None
    # 1D21: NET and GROSS weight side by side ("NET WEIGHT" | "GROSS WEIGHT", or WEIGHT over NET | GROSS): what a lorry or a
    # container carries is the gross weight — the first weight column (net) was taken without a word
    for i in range(lo, hi):
        for j, t in enumerate(up[i]):
            if re.match(r'^(GROSS\b|G\.?\s?W\b)', t) and 'TOTAL' not in t and j != L['kg'] and abs(j - L['kg']) <= 3 \
                    and not L['l'] <= j <= L['l'] + 2 and any(_num(r[j]) for r in rows[L['hdr'] + 1:] if j < len(r)):
                L['kg'] = j
                return {**L, 'desc': 3 if L['desc'] is None else L['desc']}
    if L['desc'] is None:
        L['desc'] = 3
    return L


def why_not(name, rows):
    """Why a sheet could not be read as a packing list — said in words the person who made the sheet can act on."""
    rows = [list(r) + [None] * 40 for r in rows]
    if not any(any(_txt(v) for v in r) for r in rows[:HEADER_ROWS]):
        return None                                   # an empty sheet is not worth a sentence
    L = _layout(rows)
    if not L:
        return (f'sheet “{name}”: no table heading found in its first {HEADER_ROWS} rows — it needs the column names '
                'DESCRIPTION, a WEIGHT column and L / W / H side by side')
    ids = sum(1 for r in rows[L['hdr'] + 1:] if _is_pkg_id(_txt(r[0])))
    if not ids:
        return (f'sheet “{name}”: the heading is on row {L["hdr"] + 1}, but no package numbers were found under it — they must stand in '
                'the first column and look like G-1, L-12 or GG-3 (letters, a dash, a number)')
    return (f'sheet “{name}”: {ids} package numbers were found, but none of them has a weight and L / W / H typed on its row '
            '(numbers, in the WEIGHT and L / W / H columns)')


def _header_info(rows, limit=12):
    """What stands above the table: end user, serial no., date, capacity / model. `limit` = how many rows to look at
    (the rows down to the table heading — never the package rows, where a description could look like a project no.)."""
    info = {}
    for r in rows[:limit]:
        for v in r:
            t = _txt(v)
            m = re.match(r'END\s*USER\s*:?\s*(.+)', t, re.I)
            if m and len(m.group(1).strip(' :')) >= 2:
                info['endUser'] = m.group(1).strip()[:80]
            m = re.match(r'SERIAL\s*NO\.?\s*:?\s*(.+)', t, re.I)
            if m and len(m.group(1).strip(' :')) >= 2:
                info['serial'] = m.group(1).strip()[:40]
            m = re.match(r'DATE\s*:?\s*(\d.+)', t, re.I)
            if m:
                info['date'] = m.group(1).strip()[:20]
            m = re.match(r'(PACKING\s+LIST.*)', t, re.I)
            if m:
                info['title'] = m.group(1).strip()[:60]
            m = re.search(r'\b(PB|ST|MP)\s?-?(\d{4}[A-Z]?)\b', t)
            if m and 'project' not in info:
                info['project'] = m.group(1) + m.group(2)
            m = re.search(r'CAPACITY\s*:?\s*(.+)', t, re.I)
            if m:
                info['capacity'] = m.group(1).strip()[:30]
            m = re.match(r'MODEL\s*:\s*(.+)', t, re.I)  # "MODEL : 3535SAT VG" in one cell
            if m and 'capacity' not in info and re.search(r'TON|\bMT\b|SAT|\bSH\b|T/H|TPH|^\s*\d{4}', m.group(1), re.I):
                info['capacity'] = m.group(1).strip()[:30]
    if 'capacity' not in info:
        # V1C: newer sheets print "MODEL" with the model on the row below (e.g. 3535SAT VG)
        for i, r in enumerate(rows[:limit]):
            for j, v in enumerate(r):
                if re.fullmatch(r'MODEL\s*:?', _txt(v), re.I) and i + 1 < len(rows) and j < len(rows[i + 1]) and _txt(rows[i + 1][j]):
                    info['capacity'] = _txt(rows[i + 1][j])[:30]
    if info.get('capacity'):
        info['model'] = model_key(info['capacity'])
    return info


def model_key(capacity):
    """Boiler model for like-for-like comparison: '35 MTON VG' and '35 MTON' -> '35T', '3535SAT VG' -> '35T 35BAR SAT VG'."""
    c = re.sub(r'\s+', ' ', str(capacity or '').upper()).strip()
    m = re.match(r'^(\d{2})(\d{2})\s*(SAT|SH|SUP)\b(.*)$', c)
    if m:
        return f'{int(m.group(1))}T {int(m.group(2))}BAR {m.group(3)}{(" " + m.group(4).strip()) if m.group(4).strip() else ""}'
    m = re.match(r'^(\d+(?:\.\d+)?)\s*(?:M\s*TON|MT|TON|T/H|TPH)\b(.*)$', c)
    if m:
        return f'{m.group(1)}T{(" " + m.group(2).strip()) if m.group(2).strip() else ""}'
    return c


def model_class(capacity):
    """Steam output class only (35 t/h, 45 t/h…): boilers of one class are the closest references."""
    m = re.match(r'^\s*(\d+(?:\.\d+)?)T', model_key(capacity))
    return m.group(1) + 'T' if m else ''


def _extra_cols(rows, L):
    """V1C: logistics columns printed next to the volume (pick-up point, packing date, DO number / date, lorry type)."""
    out = {}
    top = rows[:L['hdr'] + 4]
    width = max(len(r) for r in top) if top else 0
    for j in range(width):
        t = ' '.join(_txt(r[j]).upper() for r in top if j < len(r) and _txt(r[j]))
        if not t or j <= (L['cbm'] if L['cbm'] is not None else L['l'] + 2):
            continue
        if 'PICK' in t and 'pickup' not in out:
            out['pickup'] = j
        elif 'LORRY' in t or 'TRUCK' in t:
            out.setdefault('lorry', j)
        elif re.search(r'\bDO\b', t) and 'DATE' in t:
            out.setdefault('doDate', j)
        elif re.search(r'\bDO\b', t):
            out.setdefault('doNo', j)
        elif 'PACKING' in t and 'DATE' in t:
            out.setdefault('packDate', j)
    # packing confirmation notes without a header ("OK-15/2/23", "UPDATED-23/10/2026")
    if 'packDate' not in out and L['cbm'] is not None:
        for j in range(L['cbm'] + 1, min(L['cbm'] + 8, width)):
            if j in out.values():
                continue
            vals = [_txt(r[j]) for r in rows[L['hdr'] + 1:] if j < len(r) and _txt(r[j])]
            if len(vals) >= 5 and sum(bool(re.match(r'(?i)^\s*(ok|updated?|done|packed)\b', v)) for v in vals) >= len(vals) * .6:
                out['packDate'] = j
                break
    # pick-up point printed above the table (no column header) — the first text column after TOTAL VOLUME
    if 'pickup' not in out and L['cbm'] is not None:
        for j in range(L['cbm'] + 1, min(L['cbm'] + 3, width)):
            vals = [_txt(r[j]) for r in rows[L['hdr'] + 1:] if j < len(r) and _txt(r[j])]
            if len(vals) >= 5 and sum(bool(re.fullmatch(r'[A-Z][A-Z &.-]{2,}', v)) for v in vals) >= len(vals) * .8:
                out['pickup'] = j
                break
    return out


def _cell_date(v, typed=False):
    """typed=True: a note column where people type "1/12/2025" (day/month) — Excel may have turned it into
    a real date read month-first (12 Jan), so the day and month are swapped back."""
    if v is None or v == '':
        return ''
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 30000 <= v <= 80000:
        import datetime as _dt                             # an Excel date that reached us as its serial number
        v = _dt.datetime(1899, 12, 30) + _dt.timedelta(days=float(v))
    if hasattr(v, 'strftime'):
        if typed and v.day <= 12:
            return f'{v.year:04d}-{v.day:02d}-{v.month:02d}'
        return v.strftime('%Y-%m-%d')
    t = _txt(v)
    m = re.match(r'\s*(\d{4})-(\d{1,2})-(\d{1,2})', t)  # ISO text first: "2026-11-01" is never day 26
    if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31:
        return f'{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
    m = re.search(r'(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})', t)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = y + 2000 if y < 100 else y
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f'{y:04d}-{mo:02d}-{d:02d}'
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', t)
    return m.group(0) if m else ''


def _note(v):
    """A packing note as typed; an Excel date that arrived as its serial number is shown as the date it is."""
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 30000 <= v <= 80000:
        d = _cell_date(v, True)
        if d:
            return f'{int(d[8:10])}/{int(d[5:7])}/{d[:4]}'
    return _txt(v)


COUNT_NOTE = re.compile(r'^\(\s*(\d{1,4})\s*(CASES?|CRATES?|PALLETS?|PACKAGES?|PKGS?|BUNDLES?|SKIDS?|BOXES|BOX|UNITS?|PCS|DRUMS?|ROLLS?|COILS?)\s*\)$', re.I)
PER_NOTE = re.compile(r'\(\s*(\d{1,5})\s*(PCS|BAGS?|BALES?|ROLLS?|TINS?|PAILS?|SETS?|NOS|LGTHS?|LGHS?|COILS?|KGS?)\s*(?:/|PER)\s*(CRATE|CASE|PALLET|PACKAGE|PKG|BUNDLE|BOX|SKID)\s*\)', re.I)
_SUB_HEAD = re.compile(r'^\s*(SIZE|REF|DIA|THK)\b', re.I)
_SUB_UNITS = re.compile(r'\b(MM[LT]?|CM|MTR|M|THK|DIA|SIZE|NOS|PCS|KGS?|X|L|T|FT|FEET|INCH)\b')


def _is_sub(d):
    """A size-only row under a product name: 'SIZE: 1" (34.0) X 25MMT', '819MM', '34 X 25 X 1200' — not "2'' BOILER TUBE REF BB-9"."""
    if _SUB_HEAD.match(d or ''):
        return True
    t = (d or '').upper().strip()
    return bool(re.match(r'^\d', t)) and not re.search(r'[A-Z]{3,}', _SUB_UNITS.sub(' ', t))


def _is_caption(text, next_desc):
    """'CABLE LUGS' over 'CABLE LUG 1.5MM (M5)': a caption for the rows below, not the end of the item above."""
    a = re.sub(r'\(.*?\)', ' ', (text or '').upper()).split()
    b = (next_desc or '').upper().split()
    if not a or not b:
        return False
    stem = lambda w: w[:-1] if len(w) > 3 and w.endswith('S') else w
    n = min(len(a), len(b), 2)
    return all(stem(a[i]) == stem(b[i]) for i in range(n))
PTYPES = {'CASE': 'CASE', 'CASES': 'CASE', 'CRATE': 'CRATE', 'CRATES': 'CRATE', 'PALLET': 'PALLET', 'PALLETS': 'PALLET', 'PACKAGE': 'PACKAGE',
          'PACKAGES': 'PACKAGE', 'PKG': 'PACKAGE', 'PKGS': 'PACKAGE', 'BUNDLE': 'BUNDLE', 'BUNDLES': 'BUNDLE', 'SKID': 'SKID', 'SKIDS': 'SKID',
          'BOX': 'BOX', 'BOXES': 'BOX', 'UNIT': 'UNIT', 'UNITS': 'UNIT', 'PCS': 'PIECE', 'DRUM': 'DRUM', 'DRUMS': 'DRUM', 'ROLL': 'ROLL', 'ROLLS': 'ROLL',
          'COIL': 'COIL', 'COILS': 'COIL'}
MAX_ITEMS = 160
DASHES = ('-', '--', '—', '–', '_', 'N/A', 'NA')


def _is_pkg_id(t):
    return bool(PKG_ID.match(t)) and not re.match(r'^(PO|NO)\s*-?\s*\d{5,}', t, re.I)


def _block_starts(rows, L):
    """Rows where a package starts. "G-97 TO" / "G-109" on the next line is ONE block (a range of identical crates)."""
    starts, prev, prev_row = [], '', -9
    for i, r in enumerate(rows):
        if i <= L['hdr']:
            continue
        t0 = _txt(r[0])
        if not _is_pkg_id(t0):
            continue
        if prev.upper().rstrip().endswith('TO') and i - prev_row <= 2:
            prev, prev_row = t0, i
            continue
        starts.append(i)
        prev, prev_row = t0, i
    return starts


def _block_end(rows, L, start, nxt):
    """The last package runs to the totals row / the shipping mark, not to the end of the sheet."""
    if nxt is not None:
        return nxt
    for k in range(start + 1, min(len(rows), start + 400)):
        r = rows[k]
        d = _txt(r[L['desc']]).upper()
        if re.match(r'^(SHIPPING\s+MARK|GRAND\s+TOTAL|TOTAL\b)', d) or re.match(r'^(GRAND\s+)?TOTAL\b', _txt(r[0]).upper()):
            return k
        if not _txt(r[0]) and not d and _num(r[L['kg']]) and L['cbm'] is not None and _num(r[L['cbm']]):
            return k                                   # the totals row: weight and volume, nothing else
    return min(len(rows), start + 400)


def _qty_cell(v, desc=''):
    """The quantity cell. '1/1' beside 'PIPE DRAFT … (SHORT/ LONG)' is one of each: 2."""
    q = _num(v)
    if q is None:
        m = re.fullmatch(r'\s*(\d{1,4})\s*[/+&]\s*(\d{1,4})\s*', _txt(v))
        if m and re.search(r'\([^)]*[/&+][^)]*\)', desc or ''):
            return float(int(m.group(1)) + int(m.group(2)))
    return q


def _block_items(rows, L, s, e, lead_title=''):
    """Everything typed inside one package block.

    -> (items, info): items = [{no, code, desc, more, qty, uom}], info = {ptype, count, per, head, tail}
       head  the id row carries only a heading ('2" DIA TUBE NO. BMWT0777'), the items start on the next row
       tail  a heading typed after the last item, above the NEXT package ('2" DIA TUBE NO. BMWT 0911', 'BOILER CASING')
       per   quantity per package when the sheet says it ("(336PCS/CRATE)")
    Continuation lines ("MAGTECH TEMPERATURE SENSOR C/W …" under an item) are joined to the item above; a product name
    over SIZE rows ("PROROX PS 960-SA (120KG/M³)" over 'SIZE: 1" (34.0) X 25MMT') becomes part of each of those items."""
    qc, dc = L['qty'], L['desc']
    items, info = [], {'ptype': '', 'count': None, 'per': None, 'head': '', 'tail': ''}
    title, last_desc_row = lead_title, None
    desc_rows = [k for k in range(s, e) if _txt(rows[k][dc])]
    for k in range(s, e):
        r = rows[k]
        c0 = _txt(r[0])
        m = COUNT_NOTE.match(c0)
        if m and not info['ptype']:
            info['ptype'], info['count'] = PTYPES.get(m.group(2).upper(), m.group(2).upper()), int(m.group(1))
        d = _txt(r[dc])
        if not d:
            continue
        mp = PER_NOTE.search(d)
        if mp and info['per'] is None:
            info['per'] = {'qty': int(mp.group(1)), 'uom': mp.group(2).upper()[:6], 'pack': PTYPES.get(mp.group(3).upper(), mp.group(3).upper())}
        q = _qty_cell(r[qc], d) if qc is not None else None
        u = _txt(r[qc + 1]).upper()[:8] if qc is not None else ''
        if u == 'X':                       # "X 13" under a range: the multiplier, not a unit
            u, q = '', None
        if q is None and u in DASHES:
            # V1C·8: "-" typed as quantity and unit = this line has none of its own; it continues the item above
            # ("AUTOBLOWDOWN VALVE - 1/2"" / "3PC BODY C/W ACTUATOR C/W 5/2WAY" / "SOLENOID VALVE")
            if items and k != s:
                items[-1]['more'].append(d)
                last_desc_row = k
                continue
            u = ''
        if q is None and not u:
            if re.fullmatch(r'\(.*\)', d) and (PER_NOTE.search(d) or re.match(r'^\(\s*\d+\s*(PCS|BAGS?|COILS?|BALES?|ROLLS?)', d, re.I)):
                if items and last_desc_row is not None and k - last_desc_row <= 2:
                    items[-1]['more'].append(d)        # "(3COILS X 100KGS) (1COIL X 50KGS)" belongs to the item above
                last_desc_row = k
                continue
            nxt = next((kk for kk in desc_rows if kk > k), None)
            if nxt is not None:
                nr = rows[nxt]
                n_item = (_num(nr[qc]) is not None or bool(_txt(nr[qc + 1]))) if qc is not None else False
                if n_item and _is_sub(_txt(nr[dc])):
                    title = d                           # product name over the SIZE rows that follow
                    last_desc_row = k
                    continue
                if n_item and k != s and _is_caption(d, _txt(nr[dc])):
                    last_desc_row = k                   # "CABLE LUGS" over the cable-lug rows
                    continue
            if k == s:
                info['head'] = d                        # heading typed in the package row itself
                last_desc_row = k
                continue
            if nxt is None and (last_desc_row is None or k - last_desc_row >= 2) and not c0:
                info['tail'] = d                        # heading for the next package
                continue
            if items and last_desc_row is not None and k - last_desc_row <= 1:
                items[-1]['more'].append(d)
            last_desc_row = k
            continue
        desc = d
        if title and _is_sub(d):
            desc = f'{title} — {d}'
        elif title:
            title = ''
        no = _num(r[1]) if dc > 1 else None
        code = _txt(r[2]) if dc > 2 else ''
        if len(items) < MAX_ITEMS:
            items.append({'no': int(no) if no is not None and 0 < no < 1000 and float(no).is_integer() else None,
                          'code': '' if code in ('-', '—') else code[:24], 'desc': desc[:120], 'more': [], 'qty': q, 'uom': u})
        last_desc_row = k
    for it in items:
        it['more'] = ' '.join(it['more'])[:200]
    return items, info



def read_sheet(name, rows, printed=False):
    """printed=True: the rows come from a PDF, where every number is shown rounded (27.44 for 27.4365), so the checks
    against the total row allow for that rounding."""
    rows = [list(r) + [None] * 40 for r in rows]
    L = _layout(rows)
    if not L:
        return None
    pk, cur, cur_row, title, grand, issues = [], None, 0, '', None, []
    title_row = -99
    X = _extra_cols(rows, L)
    for i, r in enumerate(rows):
        if i <= L['hdr']:
            continue
        first = _txt(r[0])
        d = _txt(r[L['desc']])
        if PKG_ID.match(first) and not re.match(r'^(PO|NO)\s*-?\s*\d{5,}', first, re.I):
            # "G-111 TO" / "G-113" on the next row is one package range, not a new package
            if not (cur and cur.upper().rstrip().endswith('TO') and i - cur_row <= 2 and not any(p['row'] == cur_row for p in pk)):
                cur, cur_row = first, i
        if d and re.search(r'DIA\.?\s+TUBE|TUBE\s+NO', d, re.I) and _num(r[L['kg']]) is None:
            title = d
        elif d and _num(r[L['kg']]) is None and not first and _num(r[1]) is None and not re.match(r'^(SIZE|REF|DIA|THK)\b', d, re.I) and len(d) > 4:
            title, title_row = d, i  # a heading line ("ASC SW(SL) STONEWOOL X 100KG/M³") over the SIZE rows
        kg = _num(r[L['kg']])
        l, w, h = (_num(r[L['l']]), _num(r[L['l'] + 1]), _num(r[L['l'] + 2]))
        if kg and l and w and h and cur and i - cur_row <= 3 and not any(p['row'] == cur_row for p in pk):
            # how many identical packages: "L-55 TO L-65", "(11 CRATES)", "X 11"
            parts = [_txt(rows[cur_row][0])]
            for k in range(cur_row + 1, min(i + 4, len(rows))):
                t0 = _txt(rows[k][0])
                if PKG_ID.match(t0) and not parts[-1].upper().rstrip().endswith('TO'):
                    break  # the next package starts here
                parts.append(t0)
            group = ' '.join(parts)
            pid = f'{cur} {parts[1]}' if cur.upper().rstrip().endswith('TO') and len(parts) > 1 and PKG_ID.match(parts[1]) else cur
            n, how = 1, ''
            m = RANGE.match(group)
            if m and int(m.group(4)) >= int(m.group(2)):
                n, how = int(m.group(4)) - int(m.group(2)) + 1, 'range'
            mc = COUNT.search(group)
            if mc:
                if how and int(mc.group(1)) != n:
                    issues.append({'row': cur_row + 1, 'pkg': pid, 'kind': 'count', 'text': f'{pid}: package range says {n}, “{mc.group(0)}” says {mc.group(1)}'})
                n = int(mc.group(1))
            unit_l = 'm'
            dims = [l, w, h]
            if max(dims) > 30:  # cm or mm typed in a metre column
                div = 1000 if max(dims) > 3000 else 100
                dims = [x / div for x in dims]
                unit_l = 'mm' if div == 1000 else 'cm'
                issues.append({'row': i + 1, 'pkg': pid, 'kind': 'unit', 'text': f'{pid}: dimensions look like {unit_l} ({l} × {w} × {h}) — read as metres ÷ {div}'})
            unit = dims[0] * dims[1] * dims[2]
            cbm_col = _num(r[L['cbm']]) if L['cbm'] is not None else None
            kg_total_col = _num(r[L['kgTotal']]) if L['kgTotal'] is not None else None
            desc = d if not re.search(r"BOILER\s+TUBE\s+REF", d, re.I) else (title or d)
            if _is_sub(d) and title and i - title_row <= 6:
                desc = f'{title} — {d}'
            qty_v = _num(r[L['qty']]) if L['qty'] is not None else None
            uom_v = _txt(r[L['qty'] + 1]).upper() if L['qty'] is not None else ''
            if (not desc or desc.startswith('(')) and cur_row != i and _txt(rows[cur_row][L['desc']]) and not _txt(rows[cur_row][L['desc']]).startswith('('):
                desc = _txt(rows[cur_row][L['desc']])  # "(650PCS/CASE)" under the item: the item row names it
            if not desc:
                desc = title or _txt(rows[cur_row][L['desc']])
            calc = unit * n
            if cbm_col is not None and abs(cbm_col - calc) > max(0.02, calc * 0.01):
                issues.append({'row': i + 1, 'pkg': pid, 'kind': 'volume', 'text': f'{pid}: volume column {cbm_col:.3f} m³ but L × W × H × {n} = {calc:.3f} m³'})
            if kg_total_col is not None and abs(kg_total_col - kg * n) > 1:
                issues.append({'row': i + 1, 'pkg': pid, 'kind': 'weight', 'delta': kg * n - kg_total_col,
                               'cell': '' if printed else _col(L['kgTotal']) + str(i + 1), 'fix': f'{kg * n:,.0f}',
                               'text': f'{pid}: the TOTAL WEIGHT cell says {kg_total_col:,.0f} kg, but {kg:,.0f} kg × {n} package{"s" if n != 1 else ""} = {kg * n:,.0f} kg. '
                                       f'Counted here: {kg * n:,.0f} kg'})
            pk.append({'row': cur_row, 'line': i + 1, 'id': pid, 'n': n, 'desc': desc[:90], 'cat': category(desc + ' ' + (title if 'TUBE' in d.upper() else '')),
                       'key': item_key(desc), 'kgEach': kg, 'kg': kg * n, 'L': round(dims[0], 3), 'W': round(dims[1], 3), 'H': round(dims[2], 3),
                       'cbmEach': round(unit, 4), 'cbm': round(calc, 4), 'cbmSheet': cbm_col,
                       'contents': {'qty': qty_v, 'uom': uom_v[:10]} if qty_v and re.match(r'^(PCS|BAGS?|BALES?|LGTHS|LGHS|ROLLS?|COILS?|PAILS?|SETS?|NOS|UNITS?|BOXES)$', uom_v) else None,
                       'pickup': _txt(r[X['pickup']])[:30].upper() if 'pickup' in X else '',
                       'packDate': _cell_date(r[X['packDate']], True) if 'packDate' in X else '',
                       'packNote': _note(r[X['packDate']])[:30] if 'packDate' in X else '',
                       'doNo': _txt(r[X['doNo']])[:20] if 'doNo' in X else '',
                       'doDate': _cell_date(r[X['doDate']]) if 'doDate' in X else '',
                       'lorry': _txt(r[X['lorry']])[:30].upper() if 'lorry' in X else '',
                       'code': _txt(rows[cur_row][2])[:20] if L['desc'] > 2 else ''})
        # grand total row near the end: weight and volume, no package number
        if not first and kg and not d and L['cbm'] is not None and _num(r[L['cbm']]) and i > len(rows) - 25:
            grand = {'kg': kg, 'cbm': _num(r[L['cbm']]), 'row': i + 1}
    if not pk:
        return None
    # V1C·5: one block per package id (also the ones without a size), items read strictly inside their own block
    starts = _block_starts(rows, L)
    by_row = {p['row']: p for p in pk}
    unmeasured, lead = [], ''
    for bi, st in enumerate(starts):
        en = _block_end(rows, L, st, starts[bi + 1] if bi + 1 < len(starts) else None)
        first_d = next((_txt(rows[k][L['desc']]) for k in range(st, en) if _txt(rows[k][L['desc']]) and (_num(rows[k][L['qty']]) is not None or _txt(rows[k][L['qty'] + 1]))), '') if L['qty'] is not None else ''
        product = lead if lead and _is_sub(first_d) else ''
        items, binfo = _block_items(rows, L, st, en, product)
        heading = '' if product else lead
        if binfo['head'] and re.search(r'DIA\.?\s+TUBE|TUBE\s+NO', binfo['head'], re.I):
            heading = heading or binfo['head']
        lead = binfo['tail']
        p = by_row.get(st)
        if p is None:
            # a package number with no weight / size: listed, never counted, and its items never slide into the package above
            pid = _txt(rows[st][0])
            desc0 = binfo['head'] or (items[0]['desc'] if items else '')
            if not items and not desc0:
                continue
            unmeasured.append({'row': st, 'line': st + 1, 'id': pid, 'desc': desc0[:90], 'ptype': binfo['ptype'], 'secRaw': heading[:80], 'items': items,
                               'pickup': _txt(rows[st][X['pickup']])[:30].upper() if 'pickup' in X else ''})
            issues.append({'row': st + 1, 'pkg': pid, 'kind': 'nosize', 'text': f'{pid}: no weight / size on the sheet — not in the volume yet ({desc0[:60]})'})
            continue
        p['items'] = items
        p['ptype'] = binfo['ptype']
        p['secRaw'] = heading[:80]
        per = binfo['per'] if len(items) == 1 else None      # "(336PCS/CRATE)" describes the crate only when one item fills it
        if per is None and p['n'] > 1 and len(items) == 1 and items[0]['qty'] and items[0]['uom']:
            each = items[0]['qty'] / p['n']
            if abs(each - round(each)) < 1e-6:
                per = {'qty': int(round(each)), 'uom': items[0]['uom'][:6], 'pack': binfo['ptype'] or 'PACKAGE'}
        p['per'] = per
        if binfo['count'] and binfo['count'] != p['n'] and not any(i.get('kind') == 'count' and i.get('pkg') == p['id'] for i in issues):
            issues.append({'row': st + 1, 'pkg': p['id'], 'kind': 'count', 'text': f'{p["id"]}: “({binfo["count"]} {binfo["ptype"]})” but the row counts {p["n"]}'})
        for k in range(st + 1, en):
            code = _txt(rows[k][2]) if L['desc'] > 2 else ''
            if not p.get('doNo') and re.fullmatch(r'[A-Z]?\d{4,6}', code) and not _txt(rows[k][L['desc']]):
                p['doNo'] = code
    for p in pk:
        p.setdefault('items', [])
        p.setdefault('ptype', '')
        p.setdefault('secRaw', '')
        p.setdefault('per', None)
    import packing_sections
    packing_sections.tag(pk)
    for u in unmeasured:
        u['sec'] = packing_sections.section_of(u['desc'], u.get('secRaw') or '', u['items'])
    # numbering: package numbers that are not on the sheet at all
    seen, pref = set(), {}
    for st in starts:
        t0 = _txt(rows[st][0])
        grp = t0
        for k in range(st + 1, min(st + 3, len(rows))):
            tk = _txt(rows[k][0])
            if t0.upper().rstrip().endswith('TO') and _is_pkg_id(tk):
                grp = t0 + ' ' + tk
                break
        m = RANGE.match(grp)
        m1 = PKG_ID.match(t0)
        if m and int(m.group(4)) >= int(m.group(2)) and int(m.group(4)) - int(m.group(2)) < 500:
            for v in range(int(m.group(2)), int(m.group(4)) + 1):
                seen.add((m.group(1).upper(), v))
        elif m1:
            seen.add((m1.group(1).upper(), int(m1.group(2))))
    for a_, v in seen:
        pref.setdefault(a_, []).append(v)
    for a_, vs in pref.items():
        if len(vs) < 5:
            continue
        gaps = [v for v in range(min(vs), max(vs) + 1) if (a_, v) not in seen]
        if gaps and len(gaps) <= 12:
            issues.append({'row': 0, 'pkg': '', 'kind': 'gap', 'text': f'Package numbers not on the sheet: {", ".join(f"{a_}-{v}" for v in gaps[:12])}'})
    s_kg = sum(p['kg'] for p in pk)
    s_cbm = sum(p['cbm'] for p in pk)
    s_sheet = sum((p['cbmSheet'] if p['cbmSheet'] is not None else p['cbm']) for p in pk)
    if grand:
        if abs(grand['kg'] - s_kg) > (max(1, 0.5 * len(pk)) if printed else 1):
            # a wrong total is usually one wrong cell above it: say so when the row errors explain the difference exactly
            rows_off = [x for x in issues if x.get('kind') == 'weight' and x.get('delta')]
            why = ''
            if rows_off and abs(sum(x['delta'] for x in rows_off) - (s_kg - grand['kg'])) <= 1:
                why = f' — exactly the TOTAL WEIGHT cell of {", ".join(x["pkg"] for x in rows_off[:4])} above; correct it on the sheet and the total is right'
            issues.append({'row': grand['row'], 'pkg': '', 'kind': 'total', 'explained': bool(why),
                           'cell': '' if printed else _col(L['kg']) + str(grand['row']),
                           'text': f'The total row says {grand["kg"]:,.0f} kg, the package rows add up to {s_kg:,.0f} kg (difference {s_kg - grand["kg"]:+,.0f} kg){why}'})
        if abs(grand['cbm'] - s_sheet) > (max(0.05, 0.005 * len(pk)) if printed else 0.05):
            issues.append({'row': grand['row'], 'pkg': '', 'kind': 'total', 'text': f'Total row says {grand["cbm"]:,.2f} m³ but the volume column adds up to {s_sheet:,.2f} m³'})
    ids = {}
    for p in pk:
        ids.setdefault(p['id'].upper(), []).append(p['line'])
    for k, v in ids.items():
        if len(v) > 1:
            issues.append({'row': v[1], 'pkg': k, 'kind': 'duplicate', 'text': f'Package {k} appears {len(v)} times (rows {", ".join(map(str, v))})'})
    rt = sum(max(p['cbm'], p['kg'] / 1000) for p in pk)
    reading = _reading(rows, L, X, pk, unmeasured, starts, grand, issues, pref, seen, printed, s_kg, s_sheet)
    return {'sheet': name, 'packages': pk, 'unmeasured': unmeasured, 'issues': issues, 'grand': grand, 'layout': {k: v for k, v in L.items()}, 'reading': reading,
            'totals': {'packages': sum(p['n'] for p in pk), 'lines': len(pk), 'kg': round(s_kg, 1), 'cbm': round(s_cbm, 3), 'cbmSheet': round(s_sheet, 3),
                       'freightTons': round(rt, 2), 'density': round(s_kg / s_cbm, 1) if s_cbm else None}}


def _col(j):
    """0 -> A, 12 -> M, 26 -> AA: the column letter Excel shows."""
    out, j = '', int(j)
    while j >= 0:
        out = chr(65 + j % 26) + out
        j = j // 26 - 1
    return out


def _reading(rows, L, X, pk, unmeasured, starts, grand, issues, pref, seen, printed, s_kg, s_sheet):
    """V1C·8: the proof that the sheet was read completely — counted a second time, independently of the reader.

    The reader walks the sheet package by package. This walks it ROW by row and asks, for every row that has anything
    typed in it: did it become a package, an item line, a heading or the total row? Then it lays the two counts side by
    side. Nothing is repaired here; a difference is reported as a difference.

      rows      every row with a weight and a size became a package (none skipped)
      numbers   package numbers run without a gap (G-1 … G-226)
      items     every row with a quantity became an item line of its package
      arith     L × W × H × packages = the volume column, on every row
      volume    the packages add up to the total row
      weight    the same for the weight

    'reading' checks (rows, items) say whether the reader missed anything; 'sheet' checks (numbers, arith, volume,
    weight) say whether the sheet agrees with itself."""
    first = L['hdr'] + 1
    last = (grand['row'] - 1) if grand else _block_end(rows, L, starts[-1], None) if starts else len(rows)
    last = min(last, len(rows))
    width = max(L['l'] + 3, (L['cbm'] or 0) + 1, (L['kgTotal'] or 0) + 1, L['desc'] + 1, 6)
    typed = [i for i in range(first, last) if any(_txt(c) for c in rows[i][:width + 8])]
    pk_lines = {p['line'] - 1 for p in pk}
    skipped, partial = [], []
    for i in range(first, last):
        r = rows[i]
        vals = [_num(r[L['kg']]), _num(r[L['l']]), _num(r[L['l'] + 1]), _num(r[L['l'] + 2])]
        have = sum(1 for v in vals if v)
        if have == 4 and i not in pk_lines:
            skipped.append({'row': i + 1, 'text': (_txt(r[0]) + ' ' + _txt(r[L['desc']])).strip()[:70]})
        elif 0 < have < 4 and (vals[1] or vals[2] or vals[3]):
            partial.append({'row': i + 1, 'text': (_txt(r[0]) + ' ' + _txt(r[L['desc']])).strip()[:70],
                            'has': ' · '.join(n for n, v in zip(('weight', 'L', 'W', 'H'), vals) if v)})
    # item lines, counted row by row: a description with a quantity or a unit beside it, inside a package
    qty_rows, no_qty, cont = 0, [], 0
    if L['qty'] is not None and starts:
        for i in range(starts[0], last):
            r = rows[i]
            d, u = _txt(r[L['desc']]), _txt(r[L['qty'] + 1]).upper()
            q = _qty_cell(r[L['qty']], d)
            if d and q is None and u in DASHES:
                cont += 1                                  # a line that continues the item above (no quantity of its own)
                continue
            if not d or u == 'X' or (q is None and not u):
                continue
            qty_rows += 1
            if q is None:
                no_qty.append({'row': i + 1, 'text': d[:60], 'uom': u[:8], 'typed': _txt(r[L['qty']])[:12]})
    items_read = sum(len(p.get('items') or []) for p in pk) + sum(len(u.get('items') or []) for u in unmeasured)
    capped = sum(1 for p in pk if len(p.get('items') or []) >= MAX_ITEMS)
    numbers = []
    for a_, vs in sorted(pref.items(), key=lambda kv: -len(kv[1])):
        if len(vs) < 2:
            continue
        gaps = [v for v in range(min(vs), max(vs) + 1) if (a_, v) not in seen]
        numbers.append({'prefix': a_, 'from': min(vs), 'to': max(vs), 'found': len(set(vs)), 'missing': [f'{a_}-{v}' for v in gaps[:20]], 'gaps': len(gaps)})
    bad_arith = [i for i in issues if i.get('kind') == 'volume']
    bad_weight = [i for i in issues if i.get('kind') == 'weight']
    n_pk = sum(p['n'] for p in pk)
    checks = []

    def add(key, kind, ok, text, note=''):
        checks.append({'key': key, 'kind': kind, 'ok': bool(ok), 'text': text, 'note': note})

    add('rows', 'reading', not skipped,
        f'{len(typed):,} rows are typed on the sheet. Every row with a weight and a size became a package: {len(pk):,} rows → {n_pk:,} packages'
        if not skipped else f'{len(skipped)} row{"s" if len(skipped) != 1 else ""} with a weight and a size did not become a package',
        '' if not skipped else 'rows ' + ', '.join(str(x['row']) for x in skipped[:12]))
    if L['qty'] is not None:
        add('items', 'reading', items_read == qty_rows,
            f'{qty_rows:,} rows carry a quantity — {items_read:,} item lines read' + ('' if items_read == qty_rows else f' ({abs(qty_rows - items_read)} apart)'),
            (f'{capped} package{"s" if capped != 1 else ""} with more than {MAX_ITEMS} lines: only the first {MAX_ITEMS} are kept. ' if capped and items_read < qty_rows else '')
            + (f'{len(no_qty)} quantity cell{"s are" if len(no_qty) != 1 else " is"} not a number ('
               + ', '.join(f'row {x["row"]}: “{x["typed"] or "blank"}”' for x in no_qty[:3]) + ('…' if len(no_qty) > 3 else '') + ') — listed without a quantity. ' if no_qty else '')
            + (f'{cont} more line{"s" if cont != 1 else ""} with “-” as quantity continue the item above them.' if cont else ''))
    else:
        add('items', 'reading', True, 'This sheet has no quantity column, so there are no item quantities to read')
    if numbers:
        gaps = sum(n['gaps'] for n in numbers)
        runs = ', '.join(f'{n["prefix"]}-{n["from"]} … {n["prefix"]}-{n["to"]}' for n in numbers[:3])
        add('numbers', 'sheet', not gaps, f'Package numbers {runs}: ' + ('none missing' if not gaps else f'{gaps} not on the sheet'),
            ', '.join(m for n in numbers for m in n['missing'][:12])[:160] if gaps else
            (f'{len(unmeasured)} of them without weight / size' if unmeasured else ''))
    if L['cbm'] is not None:
        add('arith', 'sheet', not bad_arith, f'L × W × H × packages = the volume column on {len(pk) - len(bad_arith):,} of {len(pk):,} rows',
            ', '.join(i['pkg'] for i in bad_arith[:8]))
    if grand:
        dv = s_sheet - grand['cbm']
        okv = abs(dv) <= (max(0.05, 0.005 * len(pk)) if printed else 0.05)
        add('volume', 'sheet', okv, f'Volume: the packages add up to {s_sheet:,.2f} m³' + (' = the total row of the sheet' if okv else f'; the total row says {grand["cbm"]:,.2f} m³ ({dv:+,.2f})'))
        dk = s_kg - grand['kg']
        okk = abs(dk) <= (max(1, 0.5 * len(pk)) if printed else 1)
        explained = bool(bad_weight) and abs(sum(i.get('delta') or 0 for i in bad_weight) - dk) <= 1
        add('weight', 'sheet', okk, f'Weight: the packages add up to {s_kg:,.0f} kg' + (' = the total row of the sheet' if okk else f'; the total row says {grand["kg"]:,.0f} kg ({dk:+,.0f} kg)'),
            '' if okk else ('the difference is exactly the wrong TOTAL WEIGHT cell of ' + ', '.join(i['pkg'] for i in bad_weight[:4]) + ' — a typing slip on the sheet, not a reading problem'
                            if explained else 'the sheet does not say where the difference comes from'))
    else:
        add('volume', 'sheet', True, 'No total row on this sheet to check the sums against', 'every package row was still checked on its own')
    cols = [n for n, k in (('description', 'desc'), ('quantity', 'qty'), ('weight', 'kg'), ('L / W / H', 'l'), ('volume', 'cbm'), ('total weight', 'kgTotal')) if L.get(k) is not None]
    cols += [n for n, k in (('pick-up point', 'pickup'), ('packing date', 'packDate'), ('D/O no.', 'doNo'), ('lorry', 'lorry')) if k in X]
    absent = [n for n, k in (('quantity', 'qty'), ('volume', 'cbm'), ('total weight', 'kgTotal')) if L.get(k) is None]
    absent += [n for n, k in (('pick-up point', 'pickup'),) if k not in X]
    read_ok = all(c['ok'] for c in checks if c['kind'] == 'reading')
    return {'rows': len(typed), 'firstRow': first + 1, 'lastRow': last, 'lines': len(pk), 'packages': n_pk, 'unmeasured': len(unmeasured),
            'qtyRows': qty_rows, 'items': items_read, 'continued': cont, 'noQty': no_qty[:12], 'noQtyCount': len(no_qty), 'skipped': skipped[:12], 'partial': partial[:12],
            'numbers': numbers[:6], 'columns': cols, 'absent': absent, 'checks': checks, 'readOk': read_ok,
            'sheetOk': all(c['ok'] for c in checks if c['kind'] == 'sheet'), 'source': 'pdf' if printed else 'excel'}


def _check_pdf(r):
    """A PDF is rebuilt from word positions, so it is accepted only when it proves itself:
         · every package's own arithmetic holds (volume column = L × W × H × packages), and
         · the packages add up to the total row printed on it — or, when no total row is printed, every package has its
           volume printed and no package number is missing in the sequence.
    Anything else is refused: a wrong volume must never come out of a PDF quietly.
    -> {'verified': True, 'how': 'total' | 'rows', 'packages', 'cbm'}; raises ValueError otherwise."""
    pk = r['packages']
    n_pk = sum(p['n'] for p in pk)
    bad = [i for i in r['issues'] if i.get('kind') in ('volume', 'unit', 'count', 'duplicate')]
    if pk and len(bad) > max(2, 0.03 * len(pk)):
        raise ValueError(f'This PDF could not be read reliably: {len(bad)} of its {len(pk)} package rows do not agree with themselves '
                         '(volume ≠ L × W × H, or the package count). Upload the Excel file instead.')
    total = sum(p['cbm'] for p in pk)
    g = r.get('grand') or {}
    if g.get('cbm'):
        if abs(g['cbm'] - total) > max(0.05, 0.0005 * total):
            raise ValueError(f'This PDF could not be read reliably: its packages add up to {total:,.2f} m³ but the total row printed on it says '
                             f'{g["cbm"]:,.2f} m³. Upload the Excel file instead.')
        return {'verified': True, 'how': 'total', 'packages': n_pk, 'cbm': g['cbm']}
    with_col = [p for p in pk if p.get('cbmSheet') is not None]
    gap = any(i.get('kind') == 'gap' for i in r['issues'])
    if pk and len(with_col) == len(pk) and not gap and not bad:
        return {'verified': True, 'how': 'rows', 'packages': n_pk, 'cbm': round(total, 2)}
    raise ValueError('This PDF could not be checked: it prints no total row and not every package has a volume to check against, so a misread '
                     'number could not be noticed. Upload the Excel file instead.')


def read_file(blob, name):
    if not blob:
        raise ValueError('Empty file')
    is_pdf = (name or '').lower().endswith('.pdf') or blob[:5] == b'%PDF-'
    if len(blob) > (MAX_SCAN_BYTES if is_pdf or not blob.startswith((b'PK', b'\xd0\xcf')) else MAX_BYTES):
        raise ValueError('File must be under 25 MB (a scan: under 40 MB)')
    sheets, found, scanned = [], _sheets_from_file(blob, name), False
    for sname, rows in found:
        if getattr(rows, 'meta', None) is not None:
            # V1C·9: read from a scan. Every value was read more than once; the sheet's own arithmetic is the proof, and
            # what it could not prove is in r['scan']['review'] with the line of the scan — never a silent guess.
            import packing_scan
            scanned = True
            r = packing_scan.settle(sname, rows)
        else:
            r = read_sheet(sname, rows, printed=is_pdf)
        if r:
            r['info'] = _header_info(rows, max(12, r['layout']['hdr'] + 1))
            if is_pdf and not r.get('scan'):
                r['info']['pdf'] = _check_pdf(r)
            sheets.append(r)
    if not sheets:
        why = [w for w in (why_not(sname, rows) for sname, rows in found) if w] if not is_pdf or scanned else []
        raise ValueError(('The scan was read, but no packing list table came out of it (it needs the columns for weight and L / W / H)' if scanned
                          else 'No packing list table found (needs columns for weight and L / W / H)') + (' — ' + '; '.join(why[:3]) if why else ''))
    return {'file': name, 'sheets': sheets}


def _by_cat(pk):
    out = {}
    for p in pk:
        c = out.setdefault(p['cat'], {'packages': 0, 'kg': 0.0, 'cbm': 0.0})
        c['packages'] += p['n']
        c['kg'] += p['kg']
        c['cbm'] += p['cbm']
    return out


def compare(lists):
    """lists: [{'label', 'packages': [...]}] → category table, same-item comparison, explanation."""
    labels = [x['label'] for x in lists]
    cats = {}
    for x in lists:
        for c, v in _by_cat(x['packages']).items():
            cats.setdefault(c, {})[x['label']] = {k: round(val, 2) for k, val in v.items()}
    cat_rows = sorted(cats.items(), key=lambda kv: -max(v['cbm'] for v in kv[1].values()))
    # the same component on several lists
    items = {}
    for x in lists:
        for p in x['packages']:
            if p['n'] != 1 or not p['key']:
                continue
            items.setdefault(p['key'], {}).setdefault(x['label'], []).append(p)
    same = []
    for key, per in items.items():
        if len(per) < 2:
            continue
        first = next(iter(per.values()))[0]
        rec = {'item': first['desc'][:70], 'key': key, 'cat': first['cat'], 'lists': {}}
        for lab, ps in per.items():
            rec['lists'][lab] = {'count': len(ps), 'kg': round(sum(p['kg'] for p in ps), 1), 'cbm': round(sum(p['cbm'] for p in ps), 3),
                                 'dims': [f"{p['L']:g} × {p['W']:g} × {p['H']:g}" for p in ps][:4], 'ids': [p['id'] for p in ps][:6]}
        kgs = [v['kg'] / v['count'] for v in rec['lists'].values()]
        cbms = [v['cbm'] / v['count'] for v in rec['lists'].values()]
        if max(cbms) <= 0:
            continue
        rec['kgSpread'] = round((max(kgs) - min(kgs)) / max(max(kgs), 1) * 100, 1)
        rec['cbmSpread'] = round((max(cbms) - min(cbms)) / max(cbms) * 100, 1)
        rec['bestCbm'] = round(min(cbms), 3)
        rec['flag'] = rec['cbmSpread'] >= 15 and rec['kgSpread'] <= 20
        same.append(rec)
    same.sort(key=lambda r: (-r['flag'], -(r['cbmSpread'] * max(v['cbm'] for v in r['lists'].values()))))
    # explanation: biggest vs smallest volume, split into "same items packed bigger" and "different scope"
    tot = {x['label']: sum(p['cbm'] for p in x['packages']) for x in lists}
    explain = None
    if len(lists) >= 2:
        hi = max(tot, key=tot.get)
        lo = min(tot, key=tot.get)
        diff = tot[hi] - tot[lo]
        packed = 0.0
        for r in same:
            if hi in r['lists'] and lo in r['lists']:
                packed += r['lists'][hi]['cbm'] - r['lists'][lo]['cbm']
        cat_diff = sorted(((c, round(v.get(hi, {}).get('cbm', 0) - v.get(lo, {}).get('cbm', 0), 1)) for c, v in cats.items()), key=lambda t: -abs(t[1]))
        explain = {'high': hi, 'low': lo, 'difference': round(diff, 1), 'samePackedDifferently': round(packed, 1),
                   'rest': round(diff - packed, 1), 'byCategory': [c for c in cat_diff if abs(c[1]) >= 1][:8]}
    # standard packing: the smallest packing seen for each repeated component
    saving = {}
    for x in lists:
        s = 0.0
        for r in same:
            v = r['lists'].get(x['label'])
            if v:
                s += max(0.0, v['cbm'] - r['bestCbm'] * v['count'])
        saving[x['label']] = round(s, 1)
    return {'labels': labels, 'categories': [{'cat': c, 'lists': v} for c, v in cat_rows], 'sameItems': same[:60],
            'explain': explain, 'saving': saving}


def low_density(pk, limit=12):
    rows = [p for p in pk if p['cbm'] > 0]
    rows.sort(key=lambda p: (p['kg'] / p['cbm']) if p['cbm'] else 9e9)
    out = [p for p in rows if p['kg'] / p['cbm'] < 150]
    out.sort(key=lambda p: -p['cbm'])
    return [{'id': p['id'], 'desc': p['desc'], 'n': p['n'], 'kg': p['kg'], 'cbm': p['cbm'], 'density': round(p['kg'] / p['cbm']), 'dims': f"{p['L']:g} × {p['W']:g} × {p['H']:g}"} for p in out[:limit]]


def _group(pk):
    """Packages of one list grouped by component key (several crates of the same component count together)."""
    out = {}
    for p in pk:
        k = item_key(p.get('desc') or '') or p.get('key')
        if not k:
            continue
        g = out.setdefault(k, {'kg': 0.0, 'cbm': 0.0, 'n': 0, 'pk': []})
        g['kg'] += p['kg']
        g['cbm'] += p['cbm']
        g['n'] += p['n']
        g['pk'].append(p)
    return out


def _dims(ps):
    return [f"{p['L']:g} × {p['W']:g} × {p['H']:g}" + (f" ×{p['n']}" if p['n'] > 1 else '') for p in ps][:4]


def contents(p):
    """What is in ONE package, line by line: {part name: quantity}. A range of identical crates shares its quantities."""
    out, n = {}, max(1, p.get('n') or 1)
    for it in p.get('items') or []:
        k = part_key(it.get('desc') or '')
        if not k:
            continue
        q = it.get('qty')
        out[k] = out.get(k, 0.0) + ((float(q) / n) if isinstance(q, (int, float)) and q > 0 else 1.0)
    return out


def covers(ref, cur):
    """Did the earlier package hold what this one holds? Share of this package's lines that the earlier one also had,
    with at least 90 % of the quantity. None when this package has no item lines to compare."""
    a, b = contents(cur), contents(ref)
    if not a:
        return None
    hit = sum(1 for k, q in a.items() if b.get(k, 0.0) >= 0.9 * q)
    return hit / len(a)


def fits_known(p, box):
    """Every item of the package whose size is typed on the sheet still goes into a box of this size (L, W, H)?
    Only what the sheet states is checked — a 6.4 m beam does not go into a 6.1 m crate; unknown sizes say nothing."""
    import packing_geometry
    big = sorted([float(x) for x in box], reverse=True)
    for it in p.get('items') or []:
        g = packing_geometry.infer(it.get('desc'), it.get('uom'), it.get('qty'), it.get('more'))
        k = g.get('k')
        if k in ('tube', 'shell'):
            d = sorted([g.get('l') or 0, g.get('d') or 0, g.get('d') or 0], reverse=True)
        elif k == 'beam':
            d = sorted([g.get('l') or 0, g.get('h') or 0, g.get('b') or 0], reverse=True)
        elif k == 'box':
            d = sorted([g.get('a') or 0, g.get('b') or 0, g.get('c') or 0], reverse=True)
        else:
            continue
        if any(x > y + 0.02 for x, y in zip(d, big)):
            return False
    return True


def _divisible(g):
    """Goods that pack in proportion to their weight — bricks, tiles, bags, bales: a few lines, many pieces. Only for
    these does "the same weight took fewer m³ before" say something; a fan or a drum does not shrink with its weight."""
    for p in g['pk']:
        items = p.get('items') or []
        if not items or len(items) > 3:
            return False
        if max((it.get('qty') or 0) for it in items) / max(1, p.get('n') or 1) < 20:
            return False
    return True


def reduction_plan(current, history, standards=None):
    """How far can this packing list come down, judged only by what was already achieved on earlier shipments.

    current: {'label', 'packages'}; history: [{'label', 'packages', 'date'?}] (earlier saved lists).
    For every component also found on an earlier list:
      · package by package: the same part, at least the same weight and the same contents, in a smaller size
        on an earlier shipment ("resize");
      · bricks, tiles, bags and bales only: m³ per tonne for the whole component, so a different number of
        pieces per crate is still comparable ("regroup").
    Components never seen before are listed separately (scope difference), never counted as savings.
    """
    import packing_insight
    # an earlier copy of this very shipment (saved under another name) is not "an earlier shipment"
    hist = [h for h in history if h.get('packages') and h.get('label') != current.get('label') and not packing_insight.same_shipment(current, h)]
    # a list saved by an early version has no item lines at all: what its packages hold is not known, so nothing on it
    # (and nothing against it) can be called the same contents
    cur_bare = not any(p.get('items') for p in current['packages'])
    bare = {h['label']: not any(p.get('items') for p in h['packages']) for h in hist}
    cur_groups = _group(current['packages'])
    hist_groups = [(h, _group(h['packages'])) for h in hist]
    actions, matched_cbm, new_items = [], 0.0, []
    def similar(key, g, hg):
        """Same component worded a little differently ("PLATFORM F1A & F1B" / "PLATFORM F1A & F1B, VF1, WF1")."""
        if key in hg:
            return hg[key]
        a = {w for w in key.split() if len(w) >= 2}
        best, score = None, 0.0
        for k2, x in hg.items():
            if x['pk'][0]['cat'] != g['pk'][0]['cat'] or not x['kg'] or not 0.5 <= x['kg'] / max(g['kg'], 1) <= 2:
                continue
            b = {w for w in k2.split() if len(w) >= 2}
            if not a or not b:
                continue
            s = len(a & b) / len(a | b)
            if s > score:
                best, score = x, s
        return best if score >= 0.6 else None

    std = standards or {}
    for key, g in cur_groups.items():
        seen = [(h, x) for h, hg in hist_groups for x in [similar(key, g, hg)] if x]
        pinned = (std.get(key) or {}).get('list')
        if pinned and any(h['label'] == pinned for h, x in seen):
            seen = [(h, x) for h, x in seen if h['label'] == pinned]     # V1C·5: the packing chosen as the standard is the reference
        if not seen:
            new_items.append({'item': g['pk'][0]['desc'][:80], 'cat': g['pk'][0]['cat'], 'n': g['n'], 'kg': round(g['kg'], 1), 'cbm': round(g['cbm'], 2),
                              'density': round(g['kg'] / g['cbm']) if g['cbm'] else None, 'dims': _dims(g['pk']), 'ids': [p['id'] for p in g['pk']][:6]})
            continue
        matched_cbm += g['cbm']
        best = None
        # V1C·6 — "proven" means proven. Package by package, the smaller size of an earlier shipment counts only when
        #   · it is the same part (like_key), and the earlier package carried at least as much: its weight is not under
        #     97 % of this one (a lighter package may simply have held less);
        #   · it held what this one holds: at least 85 % of the item lines, each with at least 90 % of the quantity
        #     (headers alone are not headers plus two steel drums);
        #   · every item whose size is typed on the sheet still goes into that size;
        #   · it is worth doing: at least 0.3 m³ and 5 % of the package (a few centimetres of measuring are not a step).
        saving, steps = 0.0, []
        for p in g['pk']:
            pk_ = like_key(p)
            cands = []
            for h, x in seen:
                for q in x['pk']:
                    if like_key(q) != pk_ or not q.get('kgEach') or not p.get('kgEach'):
                        continue
                    if not 0.97 * p['kgEach'] <= q['kgEach'] <= 1.5 * p['kgEach']:
                        continue
                    share = covers(q, p)
                    if share is None:
                        # no lines to compare. On a list read with its item lines, a package without any is one single
                        # thing and its weight must match; on a list saved without item lines nothing is proven
                        if cur_bare or bare.get(h['label']) or abs(q['kgEach'] - p['kgEach']) > 0.03 * p['kgEach']:
                            continue
                    elif share < 0.85:
                        continue
                    if not fits_known(p, (q['L'], q['W'], q['H'])):
                        continue
                    cands.append((h, q))
            if not cands:
                continue
            h, q = min(cands, key=lambda t: t[1]['cbmEach'])
            cut = (p['cbmEach'] - q['cbmEach']) * p['n']
            if cut >= 0.3 and cut >= 0.05 * p['cbm']:              # a few centimetres of measuring are not a step
                saving += cut
                steps.append({'id': p['id'], 'from': _dims([p])[0], 'to': f"{q['L']:g} × {q['W']:g} × {q['H']:g}", 'list': h['label'], 'pkg': q['id'], 'save': round(cut, 2),
                              'kg': round(p['kgEach'], 1), 'refKg': round(q['kgEach'], 1)})
        if steps:
            ref = max({s['list'] for s in steps}, key=lambda lab: sum(s['save'] for s in steps if s['list'] == lab))
            hx = next(x for h, x in seen if h['label'] == ref)
            best = {'kind': 'resize', 'saving': saving, 'ref': ref, 'refGroup': hx, 'steps': steps}
        if best is None and _divisible(g):
            # bricks, tiles, bags, bales: the whole component by m³ per tonne — a different number of pieces per crate
            # still compares. Only against a shipment of nearly the same weight (±15 %), itself made of such goods.
            comparable = [(h, x) for h, x in seen if x['kg'] and 0.87 <= x['kg'] / max(g['kg'], 1) <= 1.15 and _divisible(x)]
            if comparable and g['kg']:
                h, x = min(comparable, key=lambda t: t[1]['cbm'] / t[1]['kg'])
                target = x['cbm'] / x['kg'] * g['kg']
                cut = g['cbm'] - target
                if cut > 0.3 and cut > 0.05 * g['cbm']:
                    best = {'kind': 'regroup', 'saving': cut, 'ref': h['label'], 'refGroup': x, 'steps': []}
        if best:
            x = best['refGroup']
            save = min(best['saving'], 0.6 * g['cbm'])
            actions.append({'key': key, 'item': g['pk'][0]['desc'][:80], 'cat': g['pk'][0]['cat'], 'kind': best['kind'], 'saving': round(save, 2),
                            'sec': g['pk'][0].get('sec') or '', 'pinned': bool(pinned and best['ref'] == pinned),
                            'now': {'n': g['n'], 'kg': round(g['kg'], 1), 'cbm': round(g['cbm'], 2), 'dims': _dims(g['pk']), 'ids': [p['id'] for p in g['pk']][:6]},
                            'ref': {'label': best['ref'], 'n': x['n'], 'kg': round(x['kg'], 1), 'cbm': round(x['cbm'], 2), 'dims': _dims(x['pk']), 'ids': [p['id'] for p in x['pk']][:6]},
                            'steps': best['steps'][:12]})
    no_key = [p for p in current['packages'] if not (item_key(p.get('desc') or '') or p.get('key'))]
    actions.sort(key=lambda a: -a['saving'])
    new_items.sort(key=lambda a: -a['cbm'])
    total = sum(p['cbm'] for p in current['packages'])
    proven = sum(a['saving'] for a in actions)
    # same weight, earlier density: what the whole list would be at the best m³ per tonne already shipped
    kg = sum(p['kg'] for p in current['packages'])
    best_ratio = min(((sum(p['cbm'] for p in h['packages']) / sum(p['kg'] for p in h['packages']), h['label'])
                      for h in hist if sum(p['kg'] for p in h['packages'])), default=None)
    return {'label': current.get('label'), 'history': [h['label'] for h in hist], 'cbm': round(total, 2), 'kg': round(kg, 1),
            'matchedCbm': round(matched_cbm, 2), 'newCbm': round(sum(i['cbm'] for i in new_items) + sum(p['cbm'] for p in no_key), 2),
            'proven': round(proven, 2), 'after': round(total - proven, 2), 'actions': actions[:80], 'newItems': new_items[:60],
            'bare': cur_bare, 'bareRefs': [lab for lab, v in bare.items() if v],
            'bestDensity': None if not best_ratio else {'label': best_ratio[1], 'm3PerTonne': round(best_ratio[0] * 1000, 3),
                                                         'cbmAtThatDensity': round(best_ratio[0] * kg, 1)}}


def analyze_saved(saved, history, ref_label=None, standards=None):
    """A saved list opened again: same result shape as analyze(), planned against the other saved lists."""
    pk = saved['packages']
    import packing_sections
    if any(not p.get('sec') for p in pk):
        packing_sections.tag(pk)
    x = {'label': saved['label'], 'file': saved.get('file') or '', 'info': saved.get('info') or {}, 'totals': saved.get('totals') or {},
         'unmeasured': saved.get('unmeasured') or (saved.get('info') or {}).get('unmeasured') or [], 'sections': packing_sections.sections(pk),
         'sheets': [], 'issues': [], 'lowDensity': low_density(pk), 'byCategory': _by_cat(pk), 'packages': pk, 'packageCount': len(pk), 'fromHistory': True,
         # a list saved by an early version has the package rows only: say so instead of drawing the packages as empty
         'noItems': not any(p.get('items') for p in pk), 'summary': summary(pk)}
    others = [h for h in history if h['label'] != saved['label']]
    plans = {x['label']: reduction_plan(x, others, standards)} if others else {}
    pool = [{'label': x['label'], 'packages': pk}] + [{'label': h['label'], 'packages': h['packages']} for h in others[:6]]
    cmp = compare(pool) if len(pool) >= 2 else None
    if cmp:
        cmp['saved'] = [h['label'] for h in others[:6]]
        cmp['savedTotals'] = {h['label']: h.get('totals') or {} for h in others[:6]}
    import packing_insight
    ins = {x['label']: packing_insight.insight(x, others, plans.get(x['label']), [], ref_label)}
    return {'lists': [x], 'errors': [], 'compare': cmp, 'plans': plans, 'insight': ins, 'saved': [h['label'] for h in others]}


def analyze(files, history=None, ref_label=None, standards=None):
    """files: [(name, blob)] → every list read, checked and compared (and planned against saved history)."""
    lists, errors = [], []
    for name, blob in files[:10]:
        try:
            r = read_file(blob, name)
        except Exception as exc:
            import file_words
            errors.append({'file': name, 'error': file_words.of(exc) or file_words.of_text(str(exc)) or str(exc)[:420]})
            continue
        for sh, suffix in _shipments(r['sheets']):
            _add_list(lists, name, sh, suffix)
    return _finish(lists, errors, history, ref_label, standards)


def _shipment_no(x):
    t = ' '.join([x.get('sheet') or '', (x.get('info') or {}).get('title', '')]).upper()
    m = re.search(r'\b(\d)\s*(ST|ND|RD|TH)\s*SHIP', t) or re.search(r'SHIPMENT\s*(\d)', t)
    return int(m.group(1)) if m else None


def _shipments(sheets):
    """V1C: sheets that are separate shipments ("1ST SHIPMENT", "2ND SHIPMENT") become separate packing lists."""
    nums = [_shipment_no(x) for x in sheets]
    if len(sheets) > 1 and all(n is not None for n in nums) and len(set(nums)) == len(nums):
        return [([x], f" · {n}{'st' if n == 1 else 'nd' if n == 2 else 'rd' if n == 3 else 'th'} shipment") for x, n in zip(sheets, nums)]
    if len(sheets) > 1 and all(x.get('scan') for x in sheets):
        # V1C·9: one scan with several tables, each closed by its own total row: each is a packing list of its own
        return [([x], f' · table {i + 1}') for i, x in enumerate(sheets)]
    return [(sheets, '')]


def summary(pk):
    """Who packed what (pick-up point), deliveries (DO) and lorries — for the list as a whole."""
    vend = {}
    for p in pk:
        v = vend.setdefault(p.get('pickup') or '—', {'vendor': p.get('pickup') or '—', 'packages': 0, 'cbm': 0.0, 'kg': 0.0, 'lines': 0})
        v['packages'] += p['n']
        v['cbm'] += p['cbm']
        v['kg'] += p['kg']
        v['lines'] += 1
    vendors = sorted(({**v, 'cbm': round(v['cbm'], 2), 'kg': round(v['kg'], 1)} for v in vend.values()), key=lambda v: -v['cbm'])
    dos = sorted({p['doNo'] for p in pk if p.get('doNo')})
    lorries = {}
    for p in pk:
        if p.get('lorry'):
            lorries[p['lorry']] = lorries.get(p['lorry'], 0) + 1
    dates = sorted(d for d in {p.get('packDate') for p in pk} if d)
    if len(dates) >= 3:
        # a mistyped year ("ok-12/1/2025" in a January-2026 list) must not stretch the packing period
        import datetime as _dt
        med = _dt.date.fromisoformat(dates[len(dates) // 2])
        dates = [d for d in dates if abs((_dt.date.fromisoformat(d) - med).days) <= 180] or dates
    return {'vendors': vendors, 'deliveries': len(dos), 'lorries': lorries,
            'packedFrom': dates[0] if dates else '', 'packedTo': dates[-1] if dates else '',
            'small': sum(p['n'] for p in pk if p['cbmEach'] < 1.0)}


def _add_list(lists, name, sh, suffix=''):
        info = {}
        for x in sh:
            for k, v in (x.get('info') or {}).items():
                info.setdefault(k, v)
        checks = [(x.get('info') or {}).get('pdf') for x in sh if (x.get('info') or {}).get('pdf')]
        if checks:
            # one sentence for the whole PDF: what was read and how it was checked
            n_pk, cbm = sum(c['packages'] for c in checks), sum(c['cbm'] for c in checks)
            by_total = all(c['how'] == 'total' for c in checks)
            info['pdf'] = {'verified': True, 'packages': n_pk, 'cbm': round(cbm, 2),
                           'note': (f'Read from PDF and checked: {n_pk} packages add up to the total{"s" if len(checks) > 1 else ""} printed on it ({cbm:,.2f} m³).' if by_total
                                    else f'Read from PDF and checked: on every one of the {n_pk} packages the printed volume equals L × W × H.')
                                   + ' A PDF shows rounded numbers and cuts long descriptions at the cell border — the Excel file keeps them in full.'}
        label = (info.get('serial') or info.get('project') or re.sub(r'\.(xlsx?|xlsm|pdf|png|jpe?g|tiff?|bmp|webp|gif)$', '', name, flags=re.I)) + suffix
        base, k = label, 2
        while any(x['label'] == label for x in lists):
            label = f'{base} ({k})'
            k += 1
        pk = []
        for x in sh:
            for p in x['packages']:
                p['sheet'] = x['sheet']
                pk.append(p)
        tot = {'packages': sum(x['totals']['packages'] for x in sh), 'lines': len(pk), 'kg': round(sum(p['kg'] for p in pk), 1),
               'cbm': round(sum(p['cbm'] for p in pk), 3), 'freightTons': round(sum(max(p['cbm'], p['kg'] / 1000) for p in pk), 2)}
        tot['density'] = round(tot['kg'] / tot['cbm'], 1) if tot['cbm'] else None
        import packing_sections
        scan = _scan_of(sh)
        if scan:
            info['scan'] = {'pages': scan['pages'], 'engine': scan['engine'], 'open': len(scan['review'])}
        um = [dict(u, sheet=x['sheet']) for x in sh for u in (x.get('unmeasured') or [])]
        lists.append({'label': label, 'file': name, 'info': info, 'totals': tot, 'unmeasured': um, 'sections': packing_sections.sections(pk),
                      'sheets': [{'sheet': x['sheet'], 'title': (x.get('info') or {}).get('title', ''), 'totals': x['totals'], 'grand': x['grand']} for x in sh],
                      'issues': [dict(i, sheet=x['sheet']) for x in sh for i in x['issues']],
                      'reading': [dict(x['reading'], sheet=x['sheet']) for x in sh if x.get('reading')],
                      'lowDensity': low_density(pk), 'byCategory': _by_cat(pk), 'packages': pk, 'summary': summary(pk)})
        if scan:
            lists[-1]['scan'] = scan


def _scan_of(sh):
    """How a scanned list was read, over all its tables: the counts added up, the values to look at with their package
    numbered within the whole list."""
    parts = [(x.get('scan'), len(x['packages'])) for x in sh]
    if not any(sc for sc, _ in parts):
        return None
    first = next(sc for sc, _ in parts if sc)
    out = {k: first[k] for k in ('engine', 'pages', 'seconds', 'skipped', 'turned')}
    out.update({k: 0 for k in ('numbers', 'proved', 'agreed', 'voted', 'repaired', 'doubt', 'weightsByTotal')}, fixes=[], review=[])
    totals, off = [], 0
    for sc, n in parts:
        if sc:
            for k in ('numbers', 'proved', 'agreed', 'voted', 'repaired', 'doubt', 'weightsByTotal'):
                out[k] += sc[k]
            out['fixes'] += sc['fixes']
            totals.append(sc['totalOk'])
            for e in sc['review']:
                out['review'].append(dict(e, pkg=e['pkg'] + off if e['pkg'] is not None else None))
        off += n
    out['totalOk'] = False if False in totals else (True if True in totals else None)
    out['review'] = [e for e in out['review'] if e['kind'] != 'page'] + [e for i, e in enumerate(out['review']) if e['kind'] == 'page'
                                                                         and e['text'] not in [f['text'] for f in out['review'][:i]]]
    return out


def _finish(lists, errors, history, ref_label=None, standards=None):
    if not lists and errors:
        raise ValueError(errors[0]['error'])
    history = [h for h in (history or []) if h.get('packages')]
    plans = {}
    # a list uploaded now stands in for its saved copy (same name): the fresh read is the newer and the fuller one
    up = {x['label'] for x in lists}
    kept = [h for h in history if h['label'] not in up]
    for x in lists:
        # V1A: planned against the saved lists and the other lists uploaded together
        others = kept + [{'label': y['label'], 'packages': y['packages'], 'info': y['info']} for y in lists if y is not x]
        if others:
            plans[x['label']] = reduction_plan(x, others, standards)
    # compare the uploaded lists with the saved ones (newest 6 saved lists that are not re-uploaded now)
    extra = [{'label': h['label'], 'packages': h['packages']} for h in kept][:6]
    pool = [{'label': x['label'], 'packages': x['packages']} for x in lists] + extra
    cmp = compare(pool) if len(pool) >= 2 else None
    if len(lists) >= 2:
        import packing_insight as _pi
        cmp = cmp or {}
        cmp['deep'] = _pi.deep_compare([{'label': x['label'], 'packages': x['packages'], 'info': x['info']} for x in lists])
    if cmp:
        cmp['saved'] = [h['label'] for h in extra]
        cmp['savedTotals'] = {h['label']: next((y.get('totals') for y in history if y['label'] == h['label']), {}) for h in extra}
    import packing_insight
    ins = {}
    for x in lists:
        x['packageCount'] = len(x['packages'])
        others = kept + [{'label': y['label'], 'packages': y['packages'], 'info': y['info']} for y in lists if y is not x]
        ins[x['label']] = packing_insight.insight(x, others, plans.get(x['label']), x['issues'], ref_label)
    return {'lists': lists, 'errors': errors, 'compare': cmp, 'plans': plans, 'insight': ins, 'saved': [h['label'] for h in history]}
