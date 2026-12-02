"""V1C·5: packing-list categories — the sections a Boilermech packing list is written in.

A packing list is typed in a fixed order: steam drum, water drum, the 2" tube bundles, the 3" tube bundles, pressure
pipes and headers, the grate, loose equipment (pumps, paint, panel, cables …), fans, ash handling, ducts, casing,
structure, platforms, gas duct, chimney, refractory, insulation, dust collector. Newer sheets print some of the
section names as a heading row ('2" DIA TUBE NO. BMWT 0911', 'BOILER CASING', 'BOILER STRUCTURE'); older sheets do
not. This module gives every package ONE section, the same way on every list, so that

    · one list can be read section by section, package by package, in the order of the sheet, and
    · two lists can be laid side by side on the same rows ('2" DIA TUBE' against '2" DIA TUBE').

The name on the sheet (with the boiler number) is kept as `secRaw`; the name without the number is `sec`.
Nothing here guesses a size or a weight — it only names the group a package belongs to.
"""
import re

# (name, pattern) in MATCH order — the first pattern found in the package's main description wins.
RULES = [
    ('STEAM DRUM', r'STEAM\s+DRUM'),
    ('WATER DRUM', r'WATER\s+DRUM|MUD\s+DRUM'),
    ('2" DIA TUBE', r'(?<![\d/.-])2\s*(?:"|\'\'|”|″|IN(?:CH)?\b)\s*(?:DIA\.?\s+)?(?:BOILER\s+)?TUBE'),
    ('3" DIA TUBE', r'(?<![\d/.-])3\s*(?:"|\'\'|”|″|IN(?:CH)?\b)\s*(?:DIA\.?\s+)?(?:BOILER\s+)?TUBE'),
    ('OTHER BOILER TUBES', r'BOILER\s+TUBE|DIA\.?\s+TUBE\s+NO|SUPERHEATER|ECONOMI[SZ]ER'),
    ('DOWNCOMER & SUPPLY PIPES', r'DOWN\s*COMER|SHORT\s+PIPE|HEADER\s+SUPPLY|STEAM\s+SUPPLY|\bRISER\b|CIRCULATING\s+PIPE'),
    ('HEADERS', r'\bHEADERS?\b'),
    ('VIBRATING GRATE', r'VIBRATING\s+GRATE|\bVG\s+STRUCTURE|STOKER|GRATE\s+BAR|FIRE\s*BARS?\b'),
    ('FIRE DOOR & FEEDER', r'FIRE\s+DOOR|FEEDER\s+CHUTE'),
    # big equipment and steelwork before the small parts that are often packed with it ("AUGER CONVEYOR C/W SPROCKET")
    ('DUST COLLECTOR', r'DUST\s+COLLECTOR|DUCT\s+COLLECTOR|MULTI\s*CYCLONE|MULTICLONE|TRANSITION|\b\d(?:ST|ND|RD)\s+STAGE|SCAVENGE\s+(?:PANEL|HOPPER)|SCAVANGE|'
                       r'PLATFORM\s+LEVEL\s+\d|STAIRCASE\s+\d|^SUPPORT\s+\d|\(GF\s?\d|CAST\s+IRON\s+(?:CONE|VANE)|SCREW\s+CONVEYOR'),
    ('CONVEYOR CHAIN', r'CONVEYOR\s+CHAIN'),
    ('ASH CONVEYORS', r'ASH\s+CONVEYOR|AUGER\s+CONVEYOR|CONVEYOR.*TROUGH'),
    ('ASH HOPPERS & CHUTES', r'ASH\s+HOPPER|UNDERGRATE\s+HOPPER|DISCHARGE\s+CHUTE'),
    ('FANS', r'\b(?:ID|FD|SA|FF|SCAVENGE)\s+FAN\b|\bFANS?\s+(?:MODEL|VIBRAN)|\bBLOWER\b'),
    ('AIR & FUEL DUCTS', r'SECONDARY\s+AIR|FORCE\s+DRAFT\s+DUCT|FUEL\s+FEEDER\s+DUCT'),
    ('GAS DUCT', r'GAS\s+DUCT'),
    ('CHIMNEY', r'CHIMNEY'),
    ('BOILER CASING', r'BOILER\s+CASING|FRONT\s+PLATE|^(?:[CD]?V/?W?P|RP|TP|LTP|BRP|FP)-\d|^[CD]?V/WP-'),
    ('PLATFORMS & WALKWAYS', r'PLATFORM|WALKWAY|LADDER|STAIRCASE|HANDRAIL'),
    ('BOILER STRUCTURE', r'=\s*\d+\s*X\s*\d+\s*[ICHL]\b|^(?:[A-Z]{1,3}/)?[A-Z]{1,5}[XY]-\d'),
    ('CEMENT & GROUT', r'CEMENT\s+215|GROUT'),
    ('REFRACTORY', r'BRICK|REFRACTORY|INSULATION\s+TILE|MORTAR|REFCAST|REFCASE|ECOKAST|CASTABLE|MIDCRETE|CEMENT'),
    ('INSULATION & CLADDING', r'ROCKWOOL|STONEWOOL|ISOWOOL|PROROX|CERAMIC\s+FIB|BLANKET|LAGGING|STUCCO|STUCKO|SYUCCO|ALUMINIUM|ALU\.|R/W\s+PIPE'),
    ('CAST IRON PARTS', r'CAST\s+IRON|AIR\s+LOCK'),
    ('PUMPS', r'\bPUMPS?\b'),
    ('AIR COMPRESSOR & DRYER', r'AIR\s+COMPRESSOR|AIR\s+DRYER'),
    # V1C·8: paint and boiler-water chemicals are two different kinds of goods (and two different suppliers)
    ('PAINT', r'\bPAINTS?\b|THINNER|\bPRIMER\b|\bLACQUER\b'),
    ('CHEMICALS', r'CHEMICAL'),
    ('CONTROL PANEL', r'CONTROL\s+PANEL'),
    ('CABLES & ELECTRICAL', r'CABLE|CCTV|TRUNKING|CONDUIT|LIGHTING'),
    ('MOTORS & DRIVES', r'GEAR\s+MOTOR|SPROCKET|GEAR\s*BOX'),
    ('BLOWDOWN TANK', r'BLOWDOWN\s+(?:TANK|BASE)'),
    ('PLATES & EXPANDED METAL', r'^PLATE\b|PLATE\s+MS\b|EXPANDED\s+METAL|CHEQUERED'),
    ('PIPES', r'^PIPE\b|\bPIPE\s+(?:SCH|"B"|BLACK)|\bGI\s+PIPE'),
    ('FITTINGS, BOLTS & NUTS', r'\bELBOW|BOLT\s*&|\bBOLTS?\b|FITTING|GASKET'),
    ('VALVES & MOUNTINGS', r'VALVE|\bVLV\b|WATER\s+COLUMN|SOOT\s*BLOWER|SONIC\s+HORN|DECANTER|TUBE\s+SUPPORT'),
]

# DISPLAY order — the order of the sheet. Anything not listed goes before OTHER, in the order it was first seen.
ORDER = ['STEAM DRUM', 'WATER DRUM', '2" DIA TUBE', '3" DIA TUBE', 'OTHER BOILER TUBES', 'DOWNCOMER & SUPPLY PIPES', 'HEADERS',
         'VIBRATING GRATE', 'FIRE DOOR & FEEDER', 'CAST IRON PARTS', 'PUMPS', 'PAINT', 'CHEMICALS', 'MOTORS & DRIVES', 'CONVEYOR CHAIN',
         'CONTROL PANEL', 'CABLES & ELECTRICAL', 'AIR COMPRESSOR & DRYER', 'CEMENT & GROUT', 'PLATES & EXPANDED METAL', 'PIPES',
         'FITTINGS, BOLTS & NUTS', 'VALVES & MOUNTINGS', 'BLOWDOWN TANK', 'FANS', 'ASH HOPPERS & CHUTES', 'ASH CONVEYORS',
         'AIR & FUEL DUCTS', 'BOILER CASING', 'BOILER STRUCTURE', 'PLATFORMS & WALKWAYS', 'GAS DUCT', 'CHIMNEY', 'REFRACTORY',
         'INSULATION & CLADDING', 'DUST COLLECTOR', 'OTHER']
_RX = [(n, re.compile(p, re.I)) for n, p in RULES]
_POS = {n: i for i, n in enumerate(ORDER)}


def clean_heading(text):
    """'2" DIA TUBE NO. BMWT 0911' -> '2" DIA TUBE' (the boiler number changes from list to list)."""
    t = re.sub(r'\s+', ' ', str(text or '').upper()).strip()
    t = re.sub(r'\bS/?NO\.?\s*(?:BMWT|PB|ST|MP)?\s*\d+\w*|\bNO\.?\s*(?:BMWT|PB)\s*\d*\w*|\b(?:BMWT|PB)\s*\d+\w*', ' ', t)
    return re.sub(r'\s+', ' ', t).strip(' .:-')


# section names of earlier versions -> today's (a list saved with the old name is sorted anew from its description)
RENAMED = {'PAINT & CHEMICALS'}


def section_of(desc, heading='', items=None, override=None):
    """One section for a package: the heading on the sheet first, then the main description, then what is inside."""
    if override and override not in RENAMED:
        return override
    for text in (heading, desc):
        t = str(text or '').upper()
        if not t.strip():
            continue
        for name, rx in _RX:
            if rx.search(t):
                return name
    h = clean_heading(heading)
    if h and len(h) >= 4 and not re.search(r'\d{3,}', h):
        return h[:40]                      # a heading this module has no rule for is still the sheet's own section
    for it in (items or [])[:6]:
        t = str((it or {}).get('desc') or '').upper()
        for name, rx in _RX:
            if rx.search(t):
                return name
    return 'OTHER'


def order_key(name):
    return (_POS.get(name, len(ORDER) - 1.5), name)


def tag(packages, overrides=None):
    """Write `sec` on every package (in place) and return the sections in sheet order."""
    ov = overrides or {}
    for p in packages:
        p['sec'] = section_of(p.get('desc'), p.get('secRaw') or '', p.get('items'), ov.get(p.get('key') or ''))
    return sections(packages)


def sections(packages):
    """[{sec, raw, packages, lines, cbm, kg, ids:[...] }] in sheet order; packages keep their own order."""
    out = {}
    for i, p in enumerate(packages):
        if not p.get('sec') or p['sec'] in RENAMED:
            p['sec'] = section_of(p.get('desc'), p.get('secRaw') or '', p.get('items'))
        name = p['sec']
        s = out.setdefault(name, {'sec': name, 'raw': '', 'packages': 0, 'lines': 0, 'cbm': 0.0, 'kg': 0.0, 'idx': []})
        s['packages'] += p.get('n') or 1
        s['lines'] += 1
        s['cbm'] += p.get('cbm') or 0
        s['kg'] += p.get('kg') or 0
        s['idx'].append(i)
        if p.get('secRaw') and not s['raw']:
            s['raw'] = p['secRaw'][:60]
    rows = sorted(out.values(), key=lambda s: order_key(s['sec']))
    for s in rows:
        s['cbm'] = round(s['cbm'], 3)
        s['kg'] = round(s['kg'], 1)
    return rows
