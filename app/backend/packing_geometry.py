"""V1C·5: how big is each item on a packing list — only what the sheet (or a standard) actually says.

A packing list gives the OUTER size of every package but almost never the size of the items inside. Some items do
carry a size in their description, and some have a standard size by name:

    tube / pipe      2'' BOILER TUBE (outside dia. 50.8 mm) · PIPE SCH40 1-1/2" X 6M (NPS 1½ = 48.3 mm, 6 m)
    steel section    V/WUX-01 = 400X200I = 6453 (I-beam 400 × 200, 6.453 m) · 75X75X6L · CHANNEL MS 100 X 50 X 4 X 6M
    plate / sheet    PLATE MS 4.5MM X 1524 X 3048 · EXPANDED METAL - 4' X 8'
    brick / tile     SK34 FIREBRICKS (SIZE: 230MM X 114MM X 75MM)
    pipe insulation  SIZE: 1" (34.0) X 25MMT (bore 34 mm, wall 25 mm) · R/W PIPE 33.7 X 25 X 1200
    chimney shell    Ø1800 CHIMNEY PLATE 9 THK X 6FEET (rolled, hollow)
    bag / tin / pail REFCAST 1500M X 25KGS · PAINT … @ 5 LITER/TIN · CHEMICAL … @ 25KG/PAIL

    standard parts   BOLT & NUT M12 X 35 · ELBOW SGP 1-1/2" · FLANGE #300 SORF 4" · cable by the metre  (packing_hardware.py)

Every result says where the size comes from:  src = 'desc' (typed in the description), 'nominal' (standard size for
that name), 'lib' (a size somebody entered and saved), 'est' (estimated from the package it travels in).
Anything else is 'unknown' — it is never drawn at a made-up size as if it were real.

All lengths are metres.  Shapes:  tube {d, l}  ·  box {a, b, c}  ·  beam {h, b, l, sec}  ·  shell {d, l, t}  ·
bulk {v}  (small parts packed loose: a volume per piece, no position of their own)  ·  unknown
"""
import math
import re

IN = 0.0254
FT = 0.3048
# nominal pipe size (inches) -> outside diameter (mm), ASME B36.10
NPS = {0.125: 10.3, 0.25: 13.7, 0.375: 17.1, 0.5: 21.3, 0.75: 26.7, 1: 33.4, 1.25: 42.2, 1.5: 48.3, 2: 60.3, 2.5: 73.0, 3: 88.9, 3.5: 101.6,
       4: 114.3, 5: 141.3, 6: 168.3, 8: 219.1, 10: 273.1, 12: 323.9, 14: 355.6, 16: 406.4, 18: 457.0, 20: 508.0, 24: 610.0}
_FRAC = {'½': .5, '¼': .25, '¾': .75, '⅛': .125, '⅜': .375, '⅝': .625, '⅞': .875}
_INCH = r'(?:\'\'|"|”|″|\bINCH(?:ES)?\b|\bIN\b)'
_NUMI = r'(\d+\s*[-\s]\s*\d+\s*/\s*\d+|\d+\s*/\s*\d+|\d+(?:\.\d+)?\s*[½¼¾⅛⅜⅝⅞]?|[½¼¾⅛⅜⅝⅞])'
# bulk density (kg/m³) for bagged goods, to size a bag from its weight
_BAG_DENSITY = [(r'CEMENT|GROUT', 1450), (r'MORTAR', 1700), (r'REFCAST|REFCASE|ECOKAST|CASTABLE|MIDCRETE', 2000)]
# standard sizes by name when the description gives none (mm) — the sizes Boilermech lists print on newer sheets
_STD_BLOCK = [(r'FIRE\s*BRICK', (230, 114, 75)), (r'RED\s+BRICK', (215, 100, 65)), (r'REFRACTORY\s+TILE', (400, 300, 75)), (r'INSULATION\s+TILE', (300, 300, 65))]


def inches(text):
    """'1-1/2' / '1 1/2' / '1½' / '1.5' / '3/4' -> 1.5 / 0.75 (None when it is not a size)."""
    t = str(text or '').strip()
    if not t:
        return None
    for k, v in _FRAC.items():
        if k in t:
            head = t.replace(k, '').strip()
            try:
                return (float(head) if head else 0.0) + v
            except ValueError:
                return None
    m = re.fullmatch(r'(\d+)\s*[-\s]\s*(\d+)\s*/\s*(\d+)', t)
    if m and int(m.group(3)):
        return int(m.group(1)) + int(m.group(2)) / int(m.group(3))
    m = re.fullmatch(r'(\d+)\s*/\s*(\d+)', t)
    if m and int(m.group(2)):
        return int(m.group(1)) / int(m.group(2))
    try:
        return float(t)
    except ValueError:
        return None


def nps_od(inch):
    """Outside diameter (m) of a pipe by nominal size; None when the size is not a standard one."""
    if inch is None:
        return None
    for k, v in NPS.items():
        if abs(k - inch) < 0.01:
            return v / 1000.0
    return None


def _r(x, n=4):
    return round(float(x), n)


def _mm3(a, b, c):
    """Three numbers typed in mm (or cm / m when they are small) -> metres."""
    v = [float(a), float(b), float(c)]
    return [x / 1000.0 for x in v]


def _tube(d, l, src, **extra):
    out = {'k': 'tube', 'd': _r(d), 'l': _r(l) if l else None, 'src': src}
    out.update(extra)
    return out


def _box(a, b, c, src, **extra):
    dims = sorted([float(a), float(b), float(c)], reverse=True)
    out = {'k': 'box', 'a': _r(dims[0]), 'b': _r(dims[1]), 'c': _r(dims[2]), 'src': src}
    out.update(extra)
    return out


def infer(desc, uom='', qty=None, more=''):
    """Shape and size of ONE piece of this item, from its description alone. {'k': 'unknown'} when it does not say."""
    d = re.sub(r'\s+', ' ', str(desc or '').upper()).strip()
    full = (d + ' ' + str(more or '').upper()).strip()
    u = str(uom or '').upper()
    if not d:
        return {'k': 'unknown'}

    # ── pipe insulation sections: bore × wall thickness × length ───────────────────────────────
    m = re.search(r'R/W\s+PIPE\s+(\d+(?:\.\d+)?)\s*X\s*(\d+(?:\.\d+)?)\s*X\s*(\d{3,4})', d)
    if m:
        return _tube((float(m.group(1)) + 2 * float(m.group(2))) / 1000, float(m.group(3)) / 1000, 'desc', what='pipe insulation')
    m = re.search(r'SIZE\s*:?\s*' + _NUMI + r'\s*' + _INCH + r'?\s*\(\s*(\d+(?:\.\d+)?)\s*\)\s*X\s*(\d+(?:\.\d+)?)\s*MM\s*T', d)
    if m:
        return _tube((float(m.group(2)) + 2 * float(m.group(3))) / 1000, 1.0, 'desc', what='pipe insulation', lsrc='nominal')
    m = re.search(r'(?:PIPE\s+SECTIONAL|PROROX|ROCKWOOL\s+PIPE).*SIZE\s*:?\s*(\d+(?:\.\d+)?)\s*[X*]\s*(\d+(?:\.\d+)?)\s*[X*]\s*(\d{3,4})', d)
    if m:
        return _tube((float(m.group(1)) + 2 * float(m.group(2))) / 1000, float(m.group(3)) / 1000, 'desc', what='pipe insulation')

    # ── bricks, tiles, slabs, pads: three sizes in mm ─────────────────────────────────────────
    m = re.search(r'SIZE\s*:?\s*(\d+(?:\.\d+)?)\s*MM?\s*[X*]\s*(\d+(?:\.\d+)?)\s*MM?\s*[X*]\s*(\d+(?:\.\d+)?)\s*MM', full) or \
        re.search(r'SIZE\s*:?\s*(\d+(?:\.\d+)?)\s*[X*]\s*(\d+(?:\.\d+)?)\s*[X*]\s*(\d+(?:\.\d+)?)\s*MM', full)
    if m:
        a, b, c = _mm3(m.group(1), m.group(2), m.group(3))
        if re.search(r'BALE', u) or re.search(r'WOOL|SLAB', full):
            # insulation slabs are 1200 × 600; "50MM X 60MM X 1200MM" on the sheet is thickness × 600 × 1200.
            dims = sorted([a, b, c], reverse=True)
            if dims[1] < 0.2 and dims[0] >= 1.0:
                dims[1] = 0.6
            return {'k': 'box', 'a': _r(dims[0]), 'b': _r(dims[1]), 'c': _r(dims[2]), 'src': 'desc', 'what': 'insulation slab',
                    'bale': bool(re.search(r'BALE', u))}
        return _box(a, b, c, 'desc', **({'what': 'block'} if re.search(r'BRICK|TILE|BLOCK|REFRACTOR', full) else {}))
    m = re.search(r'\(\s*(\d{2,4})\s*X\s*(\d{2,4})\s*X\s*(\d{1,4})\s*\)?', d) or re.search(r'(?<![\d.])(\d{2,4})\s*X\s*(\d{2,4})\s*X\s*(\d{1,3})\s*MM\b', d)
    if m and not re.search(r'=\s*\d', d):
        return _box(*_mm3(m.group(1), m.group(2), m.group(3)), 'desc')
    # small plates cut from flat bar: "9T X 75 X 200 FLAT BAR", "LOOSE PAD LP1 = 18THK 300X70"
    m = re.search(r'(?<![\d.])(\d{1,2})\s*T\s*X\s*(\d{2,4})\s*X\s*(\d{2,4})\b', d) or re.search(r'=\s*(\d{1,2})\s*THK\s*(\d{2,4})\s*X\s*(\d{2,4})\b', d)
    if m:
        return _box(*_mm3(m.group(2), m.group(3), m.group(1)), 'desc', what='plate')
    # trunking: width × height in mm, length in feet
    m = re.search(r'(\d{2,4})\s*X\s*(\d{2,4})\s*X\s*(\d{1,2})\s*(?:FT\b|FEET|\')', d)
    if m and 'TRUNKING' in d:
        return _box(int(m.group(3)) * FT, int(m.group(1)) / 1000, int(m.group(2)) / 1000, 'desc', what='trunking')

    # ── chimney: rolled plate, hollow ─────────────────────────────────────────────────────────
    m = re.search(r'[ØO]\s*(\d{3,4})\s+CHIMNEY\s+PLATE\s+(\d+(?:\.\d+)?)\s*THK\s*X\s*(\d+(?:\.\d+)?)\s*(FEET|FT|M\b|MM)', d)
    if m:
        ln = float(m.group(3)) * (FT if m.group(4) in ('FEET', 'FT') else 1.0 if m.group(4) == 'M' else 0.001)
        return {'k': 'shell', 'd': _r(float(m.group(1)) / 1000), 'l': _r(ln), 't': _r(float(m.group(2)) / 1000), 'src': 'desc'}

    # ── steel sections ────────────────────────────────────────────────────────────────────────
    m = re.search(r'=\s*(\d{2,4})\s*X\s*(\d{2,4})\s*([ICH])\b\s*-?\s*=?\s*(\d{3,5})?', d)
    if m:
        return {'k': 'beam', 'sec': {'I': 'I', 'H': 'I', 'C': 'C'}[m.group(3)], 'h': _r(int(m.group(1)) / 1000), 'b': _r(int(m.group(2)) / 1000),
                'l': _r(int(m.group(4)) / 1000) if m.group(4) else None, 'src': 'desc'}
    m = re.search(r'(\d{2,3})\s*X\s*(\d{2,3})\s*X\s*(\d{1,2})\s*(?:L\b|ANGLE)\s*(?:.*?=\s*(\d{3,5}))?', d) or \
        re.search(r'ANGLE\s+\w+\s+(\d{2,3})\s*X\s*(\d{2,3})\s*X\s*(\d{1,2})\s*X\s*()(\d+(?:\.\d+)?)\s*M\b', d)
    if m:
        ln = None
        if m.lastindex and m.lastindex >= 5 and m.group(5):
            ln = float(m.group(5))
        elif m.group(4):
            ln = int(m.group(4)) / 1000
        mm = re.search(r'X\s*(\d{3,5})\s*MM\b', d)
        if ln is None and mm:
            ln = int(mm.group(1)) / 1000
        return {'k': 'beam', 'sec': 'L', 'h': _r(int(m.group(1)) / 1000), 'b': _r(int(m.group(2)) / 1000), 'l': _r(ln) if ln else None, 'src': 'desc'}
    # "200X80C = 849", "100X50C X 1414MM", "FF1:100X50CX 1188" — section, then its length in mm
    m = re.search(r'(?<![\d.])(\d{2,4})\s*X\s*(\d{2,3})\s*([ICH])\s*[X=:]\s*(\d{3,5})(?!\d)', d)
    if m:
        return {'k': 'beam', 'sec': {'I': 'I', 'H': 'I', 'C': 'C'}[m.group(3)], 'h': _r(int(m.group(1)) / 1000), 'b': _r(int(m.group(2)) / 1000),
                'l': _r(int(m.group(4)) / 1000), 'src': 'desc'}
    m = re.search(r'(?<![\d.])(\d{2,3})\s*X\s*(\d{2,3})\s*ANGLE\s*:\s*(\d{2,5})\b', d)
    if m:
        return {'k': 'beam', 'sec': 'L', 'h': _r(int(m.group(1)) / 1000), 'b': _r(int(m.group(2)) / 1000), 'l': _r(int(m.group(3)) / 1000), 'src': 'desc'}
    m = re.search(r'CHANNEL\s+\w+\s+(\d{2,3})\s*X\s*(\d{2,3})\s*X\s*\d+(?:\.\d+)?\s*X\s*(\d+(?:\.\d+)?)\s*M\b', d)
    if m:
        return {'k': 'beam', 'sec': 'C', 'h': _r(int(m.group(1)) / 1000), 'b': _r(int(m.group(2)) / 1000), 'l': _r(float(m.group(3))), 'src': 'desc'}
    m = re.search(r'FLAT\s+BAR\s+\w+\s+(\d{2,3})\s*X\s*(\d{1,2})\s*X\s*(\d+(?:\.\d+)?)\s*M\b', d)
    if m:
        return _box(float(m.group(3)), int(m.group(1)) / 1000, int(m.group(2)) / 1000, 'desc')

    # ── plates and sheets ─────────────────────────────────────────────────────────────────────
    m = re.search(r'PLATE\s+\w*\s*(\d+(?:\.\d+)?)\s*MM\s*X\s*(\d{3,4})\s*X\s*(\d{3,5})', d)
    if m:
        return _box(int(m.group(3)) / 1000, int(m.group(2)) / 1000, float(m.group(1)) / 1000, 'desc', what='plate')
    m = re.search(r'(\d+(?:\.\d+)?)\s*MM\s*X?\s*(\d)\s*\'\s*X\s*(\d)\s*\'', d)
    if m:
        return _box(int(m.group(3)) * FT, int(m.group(2)) * FT, float(m.group(1)) / 1000, 'desc', what='plate')
    m = re.search(r'EXPANDED\s+METAL.*?(\d)\s*\'\s*X\s*(\d)\s*\'?', d)
    if m:
        return _box(int(m.group(2)) * FT, int(m.group(1)) * FT, 0.006, 'desc', what='expanded metal', tsrc='nominal')   # sheets nest: about 6 mm each in a stack

    # ── tubes and pipes ───────────────────────────────────────────────────────────────────────
    m = re.search(r'(?<![\d/.])' + _NUMI + r'\s*' + _INCH + r'\s*(?:DIA\.?\s+)?(?:BOILER\s+)?TUBE', d)
    if m and inches(m.group(1)):
        return _tube(inches(m.group(1)) * IN, None, 'nominal', what='boiler tube', bent=bool(re.search(r'\bREF\b', d)))
    m = re.search(r'PIPE\s+(?:SCH\s*\d+|"?[AB]"?\s+GI|BLACK\s+[AB]|GI|MS|SS)?\s*' + _NUMI + r'\s*' + _INCH + r'\s*X\s*(\d+(?:\.\d+)?)\s*M\b', d)
    if m and nps_od(inches(m.group(1))):
        return _tube(nps_od(inches(m.group(1))), float(m.group(2)), 'desc', what='pipe')
    m = re.search(r'[ØO]\s*' + _NUMI + r'\s*' + _INCH + r'\s*PIPE.*?(?:=\s*(\d{3,5}))?$', d)
    if m and nps_od(inches(m.group(1))):
        return _tube(nps_od(inches(m.group(1))), int(m.group(2)) / 1000 if m.group(2) else None, 'desc' if m.group(2) else 'nominal', what='pipe')
    m = re.search(r'(?<![\d/.])' + _NUMI + r'\s*' + _INCH + r'\s*(?:NB\s+)?(?:SHORT\s+|LONG\s+)?(?:FEEDWATER\s+)?(?:PIPE|PIPING)', d) or \
        re.search(r'(?:PIPE|PIPING)[^0-9]{0,24}?' + _NUMI + r'\s*' + _INCH, d)
    if m and nps_od(inches(m.group(1))) and re.search(r'LG?T?HS?\b|SEC|PCS|NOS?', u or 'PCS'):
        return _tube(nps_od(inches(m.group(1))), None, 'nominal', what='pipe')

    # ── standard blocks by name ───────────────────────────────────────────────────────────────
    if re.search(r'PCS|NOS?', u) or not u:
        for rx, (a, b, c) in _STD_BLOCK:
            if re.search(rx, d):
                return _box(a / 1000, b / 1000, c / 1000, 'nominal', what='block')

    # ── bags (size from the weight), tins, pails ──────────────────────────────────────────────
    if re.search(r'^BAGS?$', u):
        m = re.search(r'X\s*(\d{2,3})\s*KGS?\b', full) or re.search(r'(\d{2,3})\s*KGS?\s*/\s*BAG', full)
        kg = float(m.group(1)) if m else 25.0
        dens = next((v for rx, v in _BAG_DENSITY if re.search(rx, d)), 1600)
        vol = kg / dens
        a, b = (0.70, 0.45) if kg >= 40 else (0.60, 0.40)
        return {'k': 'box', 'a': a, 'b': b, 'c': _r(max(0.05, vol / (a * b))), 'src': 'est', 'what': f'{kg:g} kg bag', 'kg': kg, 'soft': True}
    if re.search(r'^TINS?$', u):
        m = re.search(r'(\d+(?:\.\d+)?)\s*LIT(?:ER|RE)S?\s*/\s*TIN', full)
        lit = float(m.group(1)) if m else 5.0
        dia = 0.18 if lit <= 5 else 0.30
        return {'k': 'tube', 'd': dia, 'l': _r(lit / 1000 / (math.pi * dia * dia / 4)), 'src': 'est', 'what': f'{lit:g} L tin', 'stand': True}
    m = re.search(r'@\s*(\d+)\s*KG\s*/\s*PAIL', full)
    if m:
        return {'k': 'tube', 'd': 0.30, 'l': 0.38, 'src': 'est', 'what': f'{m.group(1)} kg pail', 'stand': True, 'perKg': float(m.group(1))}
    # ── instrument tube: outside diameter (inch) × wall × length (m) ──────────────────────────
    m = re.search(r'TUBE\s+SEAMLESS\s+\w+\s+' + _NUMI + r'\s*X\s*\d+(?:\.\d+)?\s*X\s*(\d+(?:\.\d+)?)\s*M?$', d)
    if m and inches(m.group(1)) and inches(m.group(1)) <= 4 and float(m.group(2)) <= 12:
        return _tube(inches(m.group(1)) * IN, float(m.group(2)), 'desc', what='tube')
    # ── aluminium cladding sold by weight: coils, about half as dense as the solid metal ──────
    if re.search(r'^KGS?$', u) and re.search(r'ALUMINIUM|\bALU\b|ALU\.|S[TY]UC[CK]O', d) and re.search(r'SHEET|EMBOSSED|COIL|CLADDING', d):
        return {'k': 'bulk', 'v': round(1 / 2700 * 1.9, 8), 'src': 'est', 'what': 'aluminium coil (by weight)'}
    # ── insulation slabs named by their thickness only: the standard slab is 1200 × 600 ────────
    m = re.search(r'(?<![\d/.])' + _NUMI + r'\s*' + _INCH + r'\s*ROCKWOOL\s+SLAB', d)
    if m and inches(m.group(1)) and inches(m.group(1)) <= 6:
        return {'k': 'box', 'a': 1.2, 'b': 0.6, 'c': _r(inches(m.group(1)) * IN), 'src': 'nominal', 'what': 'insulation slab', 'bale': bool(re.search(r'BALE', u))}
    # ── standard hardware: bolts, washers, pipe fittings, flanges, cable ──────────────────────
    import packing_hardware
    return packing_hardware.estimate(desc, uom, qty, more) or {'k': 'unknown'}


def volume(g):
    """Envelope volume (m³) of one piece — the box it occupies when stacked (a tube takes d × d × l)."""
    if not g or g.get('k') in (None, 'unknown'):
        return None
    k = g['k']
    if k == 'tube':
        return g['d'] * g['d'] * g['l'] if g.get('l') else None
    if k == 'shell':
        return g['d'] * g['d'] * g['l'] if g.get('l') else None
    if k == 'box':
        return g['a'] * g['b'] * g['c']
    if k == 'beam':
        return g['h'] * g['b'] * g['l'] if g.get('l') else None
    if k == 'bulk':
        return g.get('v') or None
    return None


def count(item, n_packages=1):
    """How many pieces of this item are in ONE package (a range of n identical crates shares the quantity)."""
    q = item.get('qty')
    if q is None:
        return None
    g = item.get('g') or {}
    if g.get('perKg'):
        q = q / g['perKg']
    q = q / max(1, n_packages or 1)
    return q


_FLAT_RING = re.compile(r'PLATFORM|BASE\s*RING|LADDER|HANDRAIL|BRACKET')
_SINGLE_UOM = re.compile(r'^(UNITS?|NOS?|SETS?|LOT|PCS?|PC|LGH[ST]?|LGTHS?|LENGTHS?|LTH)$')   # one length of a conveyor is one unit too
_ROUND = re.compile(r'\bDRUM\b|CHIMNEY|\bTANK\b|SILENCER')
# categories where a package is one piece of equipment with its accessories (a drum with its manhole covers, a fan with
# its motor). In every other category a long list of lines is a mixed case: its first line is just the first item.
_UNIT_SECTIONS = {'STEAM DRUM', 'WATER DRUM', 'FANS', 'CONTROL PANEL', 'BLOWDOWN TANK', 'VIBRATING GRATE', 'CHIMNEY', 'AIR COMPRESSOR & DRYER'}


_DENSITY = re.compile(r'(\d{2,3})\s*KGS?\s*/\s*M\s*[³3]')


def _floor_count(L, W, a, b):
    """How many a × b rectangles lie on an L × W floor: plain rows, or two blocks turned against each other."""
    best = 0
    for (x, y) in ((L, W), (W, L)):
        for k in range(0, int(x // a) + 1):
            best = max(best, k * int(y // b) + int((x - k * a) // b) * int(y // a))
    return best


def contextualize(p):
    """Sizes that only make sense inside their package (all marked 'est'):
       · a tube / section whose length is not typed is as long as the package allows;
       · a bale of insulation slabs is a stack of slabs about 0.4 m high;
       · ONE unit crated on its own is as big as its crate (a drum, a fan, a panel) — it is drawn to the crate, never smaller.
         "On its own" = the only line, or one of at most three lines, or a package of a single-equipment category.
         The first line of a mixed case (a safety valve on top of 80 lines of valves) is NOT the unit."""
    L, W, H = p.get('L') or 0, p.get('W') or 0, p.get('H') or 0
    items = p.get('items') or []
    for it in items:
        g = it.get('g') or {}
        if g.get('k') in ('tube', 'beam') and not g.get('l') and L:
            g['l'] = round(max(0.1, L - 0.05), 3)
            g['lsrc'] = 'est'
    # a bale of insulation slabs: the slab size is typed, how many slabs make a bale is not. When the description states
    # the density of the wool ("100KG/M³"), the weight of the package says how much wool there is, and so how high a
    # bale is. Otherwise a bale is about 0.4 m high. Either way the bales on the sheet cannot be bigger than their crate.
    bales = [it for it in items if (it.get('g') or {}).get('k') == 'box' and it['g'].get('bale') and it['g'].get('c')]
    if bales:
        n_all = sum((it.get('qty') or 0) for it in bales) / max(1, p.get('n') or 1)
        foot = bales[0]['g']['a'] * bales[0]['g']['b']
        high, how = 0.4, ''
        text = ' '.join(str(it.get('desc') or '') + ' ' + str(it.get('more') or '') for it in bales).upper() + ' ' + str(p.get('desc') or '').upper()
        m = _DENSITY.search(text)
        kg = (p.get('kg') or 0) / max(1, p.get('n') or 1)
        if m and 30 <= float(m.group(1)) <= 250 and kg and n_all and len(bales) == len(items):
            high, how = max(0.05, min(0.6, kg / float(m.group(1)) / (n_all * foot))), ' (from the weight)'
        if L and W and H and n_all:
            high = min(high, 0.98 * L * W * H / (n_all * foot))
        for it in bales:
            g = it['g']
            slabs = max(1, int(high / g['c'] + 0.3))
            g['slab'] = g['c']
            g['c'] = round(slabs * g['c'], 4)
            g['what'] = f'bale of {slabs} slabs' + how
            g['hsrc'] = 'est'
    if items and L and W and H:
        first = items[0]
        g = first.get('g') or {}
        q = first.get('qty')
        n = p.get('n') or 1
        alone = len(items) <= 3 or (p.get('sec') or '') in _UNIT_SECTIONS
        if alone and g.get('k') == 'unknown' and q and abs(q / n - 1) < 1e-9 and _SINGLE_UOM.match(str(first.get('uom') or '').upper() or 'UNIT'):
            d = str(first.get('desc') or '').upper()
            # a platform or base ring round a chimney ships flat: it is drawn in its crate, never as a cylinder along it
            if _ROUND.search(d) and not _FLAT_RING.search(d):
                dia = round(min(W, H) * 0.96, 3)
                first['g'] = {'k': 'shell' if 'CHIMNEY' in d else 'tube', 'd': dia, 'l': round(L * 0.97, 3), 't': 0.008, 'src': 'est', 'what': 'as crated', 'main': True}
            else:
                first['g'] = {'k': 'box', 'a': round(L * 0.96, 3), 'b': round(W * 0.94, 3), 'c': round(H * 0.94, 3), 'src': 'est', 'what': 'as crated', 'main': True, 'keep': True}
    return p


def describe(packages, library=None):
    """Write `g` (shape of one piece), `gk` (the name a saved size is filed under) and `each` (pieces per package) on every
    item of every package, in place. `library` = {size key: saved shape}."""
    lib = library or {}
    for p in packages:
        for it in p.get('items') or []:
            key = size_key(it)
            it['gk'] = key
            if key in lib and isinstance(lib[key], dict) and lib[key].get('k'):
                it['g'] = dict(lib[key], src='lib')
            else:
                it['g'] = infer(it.get('desc'), it.get('uom'), it.get('qty'), it.get('more'))
        contextualize(p)
        for it in p.get('items') or []:
            c = count(it, p.get('n') or 1)
            it['each'] = None if c is None else round(c, 3)
    return packages


def package_fill(p):
    """What the sizes say about one package.
       known      m³ taken by the items whose size is known (rolled chimney plates of one diameter nest: counted once)
       fill       known ÷ package volume, only when EVERY item has a size (otherwise None — the rest is not guessed)
       tight      steel sections interlock, so their boxes can add up to more than the package: shown as full, not as an error"""
    vol = (p.get('L') or 0) * (p.get('W') or 0) * (p.get('H') or 0)
    known, unknown, lines, shells, sections = 0.0, 0, 0, {}, 0.0
    for it in p.get('items') or []:
        lines += 1
        g = it.get('g') or {}
        v = volume(g)
        c = it.get('each')
        if v is None or c is None:
            unknown += 1
            continue
        if g.get('k') == 'shell':
            key = (g.get('d'), g.get('l'))
            shells[key] = max(shells.get(key, 0.0), v)
            continue
        if g.get('k') == 'beam':
            sections += v * c
        known += v * c
    known += sum(shells.values())
    ratio = known / vol if vol else None
    tight = bool(ratio and ratio > 0.9 and sections > 0.5 * known)
    return {'cbm': round(vol, 4), 'known': round(min(known, vol) if tight else known, 4), 'unknownLines': unknown, 'lines': lines, 'tight': tight,
            'fill': (round(min(1.0, ratio), 4) if ratio is not None and not unknown else None),
            'fillKnown': round(min(1.0, ratio), 4) if ratio is not None else None, 'over': bool(ratio and ratio > 1.02 and not tight)}


def size_key(item):
    """The name a saved size is filed under: the item code when it is a real stock code, otherwise the description
    without quantities in brackets."""
    code = str(item.get('code') or '').upper().strip()
    if re.fullmatch(r'\d[A-Z0-9]{6,12}', code):
        return 'C:' + code + ':' + re.sub(r'[^A-Z0-9]+', ' ', str(item.get('desc') or '').upper()).strip()[:60]
    d = re.sub(r'\(\s*\d+\s*(PCS|BAGS?|BALES?)\s*/\s*\w+\s*\)', ' ', str(item.get('desc') or '').upper())
    d = re.sub(r'\b(?:BMWT|PB)\s*\d+\w*', ' ', d)
    return 'D:' + re.sub(r'[^A-Z0-9."\'/½¼¾]+', ' ', d).strip()[:80]
