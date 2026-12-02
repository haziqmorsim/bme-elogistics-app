"""V1C·5: the room standard hardware takes — bolts, washers, pipe fittings, flanges, cable.

A packing list never prints the size of a bolt or an elbow, but their names carry a standard size ("M12 X 35",
"ELBOW SGP 1-1/2\"", "FLANGE #300 SORF 4\""), and the standards fix the rest. This module turns such a name into the
room ONE piece takes when it is packed loose with its kind:

    bulk  {'k': 'bulk', 'v': m³ per piece, 'what': 'bolts & nuts'}     small parts that travel loose in a bag or a box —
                                                                       they have a volume, not a position
    tube  {'k': 'tube', 'd', 'l', 'stand': True}                       flanges: discs that are stacked flat
    beam  {'k': 'beam', 'sec': 'C', 'h', 'b', 'l': None}               cable tray (its length comes from the package)

Every result is marked src='nominal' — "from the standard size in the name". Anything whose name does not carry a
standard size (a fabricated plate, a motor, a valve) stays unknown: it is never given a made-up size.

Sizes used (all approximate envelopes, metres):
    bolt + nut      square prism 1.6 d × 1.6 d × (length + 1.6 d), × 0.85 for the way loose bolts nest
    flange          outside diameter and thickness from ASME B16.5 class 150 / 300 (PN16 taken as class 150 + 8 %)
    elbow (LR 90°)  centre-to-end 1.5 × nominal size;  tee and reducer lengths from ASME B16.9
    cable           overall diameter ≈ 2.2 √(cores × mm²) + sheath, laid in a coil
"""
import math
import re

IN = 0.0254
NPS = {0.125: 10.3, 0.25: 13.7, 0.375: 17.1, 0.5: 21.3, 0.75: 26.7, 1: 33.4, 1.25: 42.2, 1.5: 48.3, 2: 60.3, 2.5: 73.0, 3: 88.9, 3.5: 101.6,
       4: 114.3, 5: 141.3, 6: 168.3, 8: 219.1, 10: 273.1, 12: 323.9, 14: 355.6, 16: 406.4, 18: 457.0, 20: 508.0, 24: 610.0}
# ASME B16.5 flanges: nominal size (in) -> (outside diameter, thickness) in mm
FLANGE_150 = {0.5: (89, 11.2), 0.75: (98, 12.7), 1: (108, 14.2), 1.25: (117, 15.7), 1.5: (127, 17.5), 2: (152, 19.1), 2.5: (178, 22.4), 3: (190, 23.9),
              3.5: (216, 23.9), 4: (229, 23.9), 5: (254, 23.9), 6: (279, 25.4), 8: (343, 28.4), 10: (406, 30.2), 12: (483, 31.8), 14: (533, 35.1),
              16: (597, 36.6), 18: (635, 39.6), 20: (698, 42.9), 24: (813, 47.8)}
FLANGE_300 = {0.5: (95, 14.2), 0.75: (117, 15.7), 1: (124, 17.5), 1.25: (133, 19.1), 1.5: (156, 20.6), 2: (165, 22.4), 2.5: (190, 25.4), 3: (210, 28.4),
              3.5: (229, 30.2), 4: (254, 31.8), 5: (279, 35.1), 6: (318, 36.6), 8: (381, 41.1), 10: (444, 47.8), 12: (521, 50.8), 14: (584, 53.8),
              16: (648, 57.2), 18: (711, 60.5), 20: (775, 63.5), 24: (914, 69.9)}
# ASME B16.9 butt-weld fittings: nominal size (in) -> centre-to-end of a tee, end-to-end of a reducer (mm)
TEE_C = {0.5: 25, 0.75: 29, 1: 38, 1.25: 48, 1.5: 57, 2: 64, 2.5: 76, 3: 86, 3.5: 95, 4: 105, 5: 124, 6: 143, 8: 178, 10: 216, 12: 254}
REDUCER_H = {0.75: 38, 1: 51, 1.25: 51, 1.5: 64, 2: 76, 2.5: 89, 3: 89, 3.5: 102, 4: 102, 5: 127, 6: 140, 8: 152, 10: 178, 12: 203}
_FRAC = {'½': .5, '¼': .25, '¾': .75, '⅛': .125, '⅜': .375, '⅝': .625, '⅞': .875}
_NUMI = r'(\d+\s*[-\s]\s*\d+\s*/\s*\d+|\d+\s*/\s*\d+|\d+(?:\.\d+)?\s*[½¼¾⅛⅜⅝⅞]?|[½¼¾⅛⅜⅝⅞])'
_INCH = r'(?:\'\'|"|”|″)'
# words that are a rating or a schedule, never a size
_NOISE = re.compile(r'#\s*\d+|\bSCH\.?\s*\d+S?\b|\bPN\s*\d+\b|\bJIS\s*\d+K?\b|\bCLASS\s*\d+\b|\b\d+\s*PCS?\b|\b\d+\s*SETS?\b|\(\s*\d+[^)]*\)')


def _inch(text):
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


def _near(table, inch):
    """Value for the nearest standard size at or above `inch` (None outside the table)."""
    if inch is None:
        return None
    for k in sorted(table):
        if k >= inch - 0.01:
            return table[k]
    return None


def _od(inch):
    v = _near(NPS, inch)
    return v / 1000.0 if v else None


def _sizes(text):
    """Every size-like number in the name, in inches as written (ratings and counts removed)."""
    t = _NOISE.sub(' ', text)
    out = []
    for m in re.finditer(_NUMI, t):
        v = _inch(m.group(1))
        if v is not None and 0.1 <= v <= 30:
            out.append(v)
    return out


def _bulk(v, what):
    return {'k': 'bulk', 'v': round(max(v, 1e-7), 8), 'src': 'nominal', 'what': what}


def _bolt(d, length, k=1.0):
    return (1.6 * d) ** 2 * (length + 1.6 * d) * 0.85 * k


def estimate(desc, uom='', qty=None, more=''):
    """The room one piece of a standard part takes, or None when the name is not a standard part with a size."""
    d = re.sub(r'\s+', ' ', str(desc or '').upper()).strip()
    d = re.sub(r'^I\.\s*', '', d)                     # "I. BOLT & NUT SS M10 X25" — the "I." marks an item packed inside another
    u = str(uom or '').upper()
    if not d:
        return None

    # ── U-bolts: sized by the pipe they hold ─────────────────────────────────────────────────
    if re.search(r'U[-\s]?BOLT|BOLT\s*&\s*NUT\s*-?\s*U\b', d):
        rod = pipe = None
        m = re.search(r'\bM\s*(\d{1,2})\s*X\s*' + _NUMI + r'\s*' + _INCH, d)
        if m:
            rod, pipe = int(m.group(1)) / 1000, _od(_inch(m.group(2)))
        m2 = re.search(_NUMI + r'\s*' + _INCH + r'?\s*X\s*I\s*/?\s*D\s*(\d{2,3})\s*MM', d)
        if m2 and rod is None:
            rod, pipe = (_inch(m2.group(1)) or 0.25) * IN, int(m2.group(2)) / 1000
        if rod is None:
            s = _sizes(d)
            pipe = _od(s[0]) if s else None
            rod = max(0.006, min(0.02, (pipe or 0) / 8)) if pipe else None
        if rod and pipe:
            return _bulk((pipe + 2 * rod) * (pipe + 3 * rod + 0.03) * (2.2 * rod), 'U-bolts')
        return None

    # ── bolts, screws, studs with their nut ──────────────────────────────────────────────────
    if re.search(r'\bBOLT|SCREW|\bSTUD\b|WALL\s+PLUG|ANCHOR\s+B\b', d) and not re.search(r'JACK\s+BOLT|EYE\s+BOLT|HANGER', d):
        k = 1.3 if 'ANCHOR' in d else 1.0
        m = re.search(r'\bM\s*(\d{1,2})\s*X\s*(\d{1,4})\s*(' + _INCH + r')?', d)
        if m:
            dia = int(m.group(1)) / 1000
            ln = float(m.group(2))
            ln = ln * IN if (m.group(3) and ln <= 24) else ln / 1000
            if 0.003 <= dia <= 0.064 and 0.005 <= ln <= 3:
                return _bulk(_bolt(dia, ln, k), 'bolts & nuts')
        m = re.search(_NUMI + r'\s*' + _INCH + r'?\s*X\s*' + _NUMI + r'\s*(' + _INCH + r')?', _NOISE.sub(' ', d))
        if m:
            dia, ln = _inch(m.group(1)), _inch(m.group(2))
            if dia and ln and dia <= 2.5:
                ln = ln / 1000 if ln >= 20 else ln * IN            # 5/8" X 250 is a length in mm, 5/8" X 4" in inches
                if 0.005 <= ln <= 3:
                    return _bulk(_bolt(dia * IN, ln, k), 'bolts & nuts')
        return None

    # ── nuts and washers ─────────────────────────────────────────────────────────────────────
    m = re.search(r'\bWASHER\b', d)
    if m and re.match(r'(FLAT|TAPER|SPRING|PLAIN|LOCK)\s+WASHER', d):
        mm = re.search(r'\bM\s*(\d{1,2})\b', d)
        s = _sizes(d)
        dia = int(mm.group(1)) / 1000 if mm else (s[0] * IN if s else None)
        if dia and dia <= 0.08:
            return _bulk((2.2 * dia) ** 2 * dia * (0.35 if 'TAPER' in d else 0.2), 'washers')
        return None
    if re.match(r'(HEX\s+)?NUT\b', d) or re.search(r'\bHEX\s+NUT\b', d):
        mm = re.search(r'\bM\s*(\d{1,2})\b', d)
        s = _sizes(d)
        dia = int(mm.group(1)) / 1000 if mm else (s[0] * IN if s else None)
        if dia and dia <= 0.08:
            return _bulk((1.75 * dia) ** 2 * 0.9 * dia * 1.1, 'nuts')
        return None

    # ── flanges: discs, stacked flat ─────────────────────────────────────────────────────────
    if re.match(r'(ORIFICE\s+)?FLANGE\b', d) and re.search(r'PN\s*\d|#\s*\d|JIS|ANSI|SORF|SOFF|WNRF|\bWN\b|BLIND|SLIP|ORIFICE|\bRF\b|\bFF\b', d):
        s = _sizes(d)
        if s:
            cls = FLANGE_300 if re.search(r'#\s*(300|400|600)\b', d) else FLANGE_150
            row = _near(cls, s[0])
            if row:
                od, th = row
                if re.search(r'PN\s*\d', d):
                    od *= 1.08
                if re.search(r'WN', d):
                    th *= 3.0                                      # weld neck: length through the hub
                if 'ORIFICE' in d:
                    th *= 1.6
                return {'k': 'tube', 'd': round(od / 1000, 4), 'l': round(th / 1000, 4), 'src': 'nominal', 'what': 'flange', 'stand': True}
        return None

    # ── pipe fittings ────────────────────────────────────────────────────────────────────────
    if re.match(r'ELBOW\b', d):
        s = _sizes(d)
        od = _od(s[0]) if s else None
        if od:
            a = 1.5 * s[0] * IN + od / 2
            return _bulk(a * a * od * 0.8, 'pipe fittings')
        return None
    if re.match(r'(EQUAL|RED\.?|REDUCING)\s+TEE\b', d):
        s = _sizes(d)
        od = _od(max(s)) if s else None
        c = _near(TEE_C, max(s)) if s else None
        if od and c:
            c /= 1000
            return _bulk(2 * c * (c + od / 2) * od, 'pipe fittings')
        return None
    if re.match(r'(CON|ECC|CONC|CONCENTRIC|ECCENTRIC)\.?\s+REDUCER\b', d):
        s = _sizes(d)
        od = _od(max(s)) if s else None
        h = _near(REDUCER_H, max(s)) if s else None
        if od and h:
            return _bulk(od * od * h / 1000, 'pipe fittings')
        return None
    m = re.match(r'(?:RED\.?\s+|REDUCING\s+|HEX\s+)?(BUSH|NIPPLE|SOCKET|PLUG|UNION|COUPLING|CAP)\b', d)
    if m:
        s = _sizes(d)
        od = _od(max(s)) if s else None
        if od:
            k = {'UNION': 1.6, 'PLUG': 0.5, 'BUSH': 0.5, 'CAP': 0.6}.get(m.group(1), 1.0)
            return _bulk((1.3 * od) ** 2 * (1.5 * od + 0.01) * k, 'pipe fittings')
        return None
    if re.match(r'TUBE\s+PLUGS?\b', d):
        s = _sizes(d)
        if s:
            return _bulk((s[0] * IN) ** 2 * 0.04, 'pipe fittings')
        return None
    if re.match(r'CONNECTOR\b', d):
        return _bulk(1.2e-5, 'small fittings')
    m = re.match(r'PIPE\s+THREADED\b', d)
    if m:
        mm = re.search(_NUMI + r'\s*' + _INCH + r'\s*X\s*(\d{2,5})\b', _NOISE.sub(' ', d))
        if mm and _od(_inch(mm.group(1))):
            ln = float(mm.group(2))
            return {'k': 'tube', 'd': round(_od(_inch(mm.group(1))), 4), 'l': round(ln / 1000 if ln >= 20 else ln, 4), 'src': 'desc', 'what': 'pipe'}
        return None

    # ── gaskets ──────────────────────────────────────────────────────────────────────────────
    if re.match(r'GASKET\b', d):
        m = re.search(r'(\d{2,4})\s*X\s*(\d{2,4})(?:\s*X\s*\d+(?:\.\d+)?)?\s*X\s*(\d+(?:\.\d+)?)\s*$', d)
        if m and not re.search(r'ROLL|SHT|SHEET|FT\b|\dM\b', d):
            return _bulk(int(m.group(1)) / 1000 * int(m.group(2)) / 1000 * max(float(m.group(3)), 3.0) / 1000, 'gaskets')
        if re.search(r'SPIRAL\s+WOUND', d):
            s = _sizes(d)
            od = _od(s[0]) if s else None
            if od:
                return _bulk((od + 0.05) ** 2 * 0.006, 'gaskets')
        return None

    # ── cable, cable tray, lugs, glands, ties ────────────────────────────────────────────────
    if 'CABLE' in d:
        if re.match(r'CABLE\s+TRAY\b', d):
            s = _sizes(d)
            if s and s[0] <= 24:
                return {'k': 'beam', 'sec': 'C', 'h': round(s[0] * IN, 4), 'b': 0.025 if s[0] <= 4 else 0.05, 'l': None, 'src': 'nominal', 'what': 'cable tray'}
            return None
        if re.match(r'CABLE\s+LUG\b', d):
            m = re.search(r'(\d+(?:\.\d+)?)\s*MM', d)
            a = float(m.group(1)) if m else 16.0
            return _bulk(5e-6 + a * 0.4e-6, 'cable fittings')
        if re.match(r'CABLE\s+GLAND\b', d):
            return _bulk(3e-5, 'cable fittings')
        if re.match(r'CABLE\s+TIE\b', d):
            return _bulk(2e-6, 'cable fittings')
        m = re.search(r'(\d+(?:\.\d+)?)\s*MM\s*X\s*(\d{1,2})\s*C\b', d)
        if m and re.search(r'^(METERS?|METRES?|MTRS?|M)$', u):
            area, cores = float(m.group(1)), int(m.group(2))
            od = (2.2 * math.sqrt(area * cores) + (8.0 if re.search(r'ARMOU?L?R?E?D|SWA', d) else 3.0)) / 1000
            return _bulk(od * od * 1.0 * 1.3, 'cable')                      # per metre, on a coil
        return None
    if re.match(r'ELECTRODE\b', d) and re.search(r'^KGS?$', u):
        return _bulk(0.0004, 'welding electrodes')                           # per kg: a 5 kg box is about 360 × 90 × 60 mm
    return None
