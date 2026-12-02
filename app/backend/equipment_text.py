"""V157B: read equipment written as text, e.g. "6 X 20FT GP, 1 x 20ft DG, 22 X 40FT HQ".

Excel comparison sheets usually write the equipment in one cell ("2 x 20GP") instead of a
QTY column plus a type column. parse_plan() turns such text into the quotation's supplier
equipment plan: [{'qty': '6', 'type': '20GP'}, {'qty': '1', 'type': '20GP DG'}, ...].
"""
import re

_KIND = {'GP': 'GP', 'DV': 'GP', 'DC': 'GP', 'HC': 'HC', 'HQ': 'HC', 'OT': 'OT', 'FR': 'FR', 'RF': 'RF', 'RH': 'RF', 'TK': 'TK'}
_CONT = re.compile(r"(?<![\dA-Z])(20|40|45)\s*(?:'|’|FT\.?|FEET|FOOT)?\s*(?:'|’)?\s*"
                   r"(GP|DV|DC|HC|HQ|OT|FR|RF|RH|TK|DG)?\s*(?:[-/ ]?\s*(DG|HAZ|IMO))?(?![A-Z])", re.I)
_ITEM = re.compile(r'(\d{1,5})\s*(?:[xX×*]|NOS?\.?\s*(?:OF)?|UNITS?\s+OF)\s*([^,;+&\n]+)')
_WORDS = [(re.compile(r'\bFLAT\s*RACK\b', re.I), 'FR'), (re.compile(r'\bOPEN\s*TOP\b', re.I), 'OT'),
          (re.compile(r'\bHIGH\s*CUBE\b', re.I), 'HC')]


def normalize_type(text):
    """'20FT GP' -> '20GP', '40ft HQ' -> '40HC', '20ft DG' -> '20GP DG', '40FT FR' -> '40FR'.
    Anything that is not a container is returned tidied but unchanged ('LOW LOADER', 'LCL')."""
    raw = re.sub(r'\s+', ' ', str(text or '')).strip(' ,.;')
    t = raw.upper()
    for rx, k in _WORDS:
        t = rx.sub(k, t)
    m = _CONT.search(t)
    if m and (m.group(2) or re.search(r"\d\s*(FT|'|’|FEET|FOOT)", t[m.start():m.end()] + ' ', re.I) or re.fullmatch(r'(20|40|45)\s*(FT)?', t)):
        size, kind, dg = m.group(1), (m.group(2) or '').upper(), m.group(3)
        rest = (t[:m.start()] + ' ' + t[m.end():]).strip(' ,.;-')
        if not kind:   # "FR 40FT" (flat rack written first) or plain "40FT" (type not stated: keep it so)
            w = re.search(r'\b(GP|HC|HQ|OT|FR|RF|TK)\b', rest)
            if w:
                kind = w.group(1); rest = (rest[:w.start()] + rest[w.end():]).strip(' ,.;-')
        if not kind:
            out = f'{size}FT' + (' DG' if dg or re.search(r'\bDG\b', rest) else '')
        elif kind == 'DG':
            out = f'{size}GP DG'
        else:
            out = f'{size}{_KIND[kind]}' + (' DG' if dg or re.search(r'\bDG\b', rest) else '')
        rest = re.sub(r'\b(DG|CONTAINERS?|CONTR|CNTRS?|UNITS?)\b', '', rest).strip(' ,.;-')
        return (out + (' ' + rest if rest else ''))[:90]
    return raw[:90]


def parse_plan(text):
    """All "N x TYPE" items in a text. Text without a count gives []."""
    plan = []
    for qty, what in _ITEM.findall(str(text or '')):
        what = what.strip(' ,.;')
        if not what or int(qty) < 1:
            continue
        typ = normalize_type(what)
        hit = next((p for p in plan if p['type'] == typ), None)
        if hit:
            hit['qty'] = str(int(hit['qty']) + int(qty))
        else:
            plan.append({'qty': str(int(qty)), 'type': typ})
    return plan


def _cell_text(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def supplier_plans(ws, header_row, ranges, modes=None):
    """Equipment plan per supplier block from the sheet header (rows above the table).

    A supplier with only a mode (LCL, conventional vessel) gets 1 x MODE (shared quantity).

    ranges: [(first_col, last_col), ...] one per supplier block.
    modes:  optional mode text per supplier ('LCL', 'Via Conventional Vessel / barge').
    "N x TYPE" text inside a supplier's columns belongs to that supplier; text left of the
    first supplier (the shared "Quantity:" line) applies to suppliers without their own.
    A supplier with no container count gets its mode with the shared quantity: 1 x LCL (case)."""
    own = [[] for _ in ranges]
    shared, qty_parts, qty_row, qty_col = [], [], None, 0
    first = ranges[0][0] if ranges else 1
    for r in range(1, max(1, header_row)):
        label = ''
        for c in range(1, (ws.max_column or 1) + 1):
            t = _cell_text(ws.cell(r, c).value)
            if not t:
                continue
            if re.match(r'^\s*quantity\b', t, re.I):
                label = 'quantity'
                continue
            plan = parse_plan(t)
            k = next((i for i, (a, b) in enumerate(ranges) if a <= c <= b), None)
            if label == 'quantity' and not plan and qty_row in (None, r) and not re.fullmatch(r'[:=\s]*', t) and not re.fullmatch(r'\d{1,2}[./-]\d{1,2}[./-]\d{2,4}', t) and (not qty_parts or c - qty_col <= 2):
                qty_col = c
                qty_row = r
                qty_parts.append(t)
            if not plan:
                continue
            target = own[k] if k is not None and c >= first else shared
            for p in plan:
                hit = next((x for x in target if x['type'] == p['type']), None)
                if hit:
                    hit['qty'] = str(int(hit['qty']) + int(p['qty']))
                else:
                    target.append(dict(p))
    out = []
    for i, plan in enumerate(own):
        if plan:
            out.append(plan)
        elif shared:
            out.append([dict(p) for p in shared])
        else:
            mode = re.sub(r'^\s*via\s+', '', _cell_text((modes or [None] * len(ranges))[i] if modes else ''), flags=re.I).strip()
            qty_text = re.sub(r'\s+', ' ', ' '.join(qty_parts)).strip(' :')
            if not mode:
                m = re.match(r'^(\d{1,5})\s+([A-Za-z][\w ./-]*)$', qty_text)   # "15 packages" -> 15 x packages
                out.append([{'qty': m.group(1), 'type': m.group(2)[:90]}] if m else [])
                continue
            out.append([{'qty': '1', 'type': (f'{mode} ({qty_text})' if qty_text else mode)[:90]}])
    return out
