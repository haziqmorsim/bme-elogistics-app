"""1C86 · Load 2 Go lorry invoices: one fee per trip, with its route, DO numbers, job, date, plate and weight.

The printed table:
    1   From Example Port to Example Site,(Drop offs: 1) Cargo   1   TRIP   1,700.00   1,700.00
        DO No: DO0000/001, XX-00001, Job: J-00001
        Date: 30-11-2026, Plate no: ABC1234
        Total weight: 20.00 ton
    2   Additional Charges                                       1   TRIP     150.00     150.00
        (Pickup Point: Example Town)
An "Additional Charges" row is a fee of its own; it belongs to the trip above it (same route, date and DOs).
The generic reader kept only the first line of each row and no route, so the trips went to the wrong journey stage."""
import re
from decimal import Decimal

HEADER = re.compile(r'\bITEM\s*NO\b.*\bDESCRIPTION\b.*\bAMOUNT\b|\bDESCRIPTION\b.*\bQTY\b.*\bU\.?\s*PRICE\b', re.I)
END = re.compile(r'\bINVOICE\s+CERTIFICATION\b|\bTOTAL\s+QUANTITY\b|\bSUB[\s-]*TOTAL\b|\bPlease\s+make\s+payment\b', re.I)
MONEY = r'\d{1,3}(?:,\d{3})*\.\d{2}'
ROW = re.compile(r'^(?P<seq>\d{1,2})\s+(?P<desc>.*?)\s+(?P<qty>\d+(?:\.\d+)?)\s+(?P<uom>TRIPS?|UNITS?|LOT|DAYS?|TONS?|NOS?|PCS)\s+'
                 r'(?P<price>' + MONEY + r')(?:\s+(?P<disc>' + MONEY + r'))?\s+(?P<amount>' + MONEY + r')\s*$', re.I)
ROUTE = re.compile(r'\bFrom\s+(?P<o>.+?)\s+to\s+(?P<d>.+?)\s*(?:,|\(|\bCargo\b|\bCurtain\w*|\bLow\s*loader\b|\bTrailer\b|\bLorry\b|$)', re.I)
DO = re.compile(r'^DO\s*No\s*[:.]?\s*(?P<v>.+?)\s*(?:,\s*Job\s*:|$)', re.I)
JOB = re.compile(r'\bJob\s*:\s*(?P<v>J-?\d{3,7})', re.I)
DATE = re.compile(r'\bDate\s*:\s*(?P<v>\d{1,2}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{4})', re.I)
PLATE = re.compile(r'\bPlate\s*no\s*[:.]?\s*(?P<v>[A-Z]{1,4}\s?\d{1,4}\s?[A-Z]?)\b', re.I)
WEIGHT = re.compile(r'\bTotal\s+weight\s*[:.]?\s*(?P<v>\d+(?:\.\d+)?)\s*(?:ton|t)\b', re.I)
PICKUP = re.compile(r'\(\s*(?:Pick\s*-?\s*up(?:\s+Point)?|Drop\s*-?\s*off(?:\s+Point)?)\s*[:\-]?\s*(?P<v>[^)]+)\)', re.I)
EXTRA = re.compile(r'^\s*(?:Additional|Extra|Waiting|Overnight|Toll|Standby|Detention|Loading|Unloading|Pick\s*-?\s*up)\b.*\b(?:Charges?|Fees?)\b', re.I)


def _d(text):
    return Decimal(str(text).replace(',', ''))


def is_load2go(lines):
    head = ' '.join(lines[:12]).upper()
    body = ' '.join(lines).lower()
    return bool(re.search(r'\bLOAD\s*2\s*GO\b', head) or 'load2go.com' in body or '1240516' in body)


def extract(lines, page, date_parser, service):
    start = next((i for i, l in enumerate(lines) if HEADER.search(l)), None)
    if start is None:
        return []
    groups = []
    for raw in lines[start + 1:]:
        text = raw.strip()
        if not text:
            continue
        if END.search(text):
            break
        m = ROW.match(text)
        if m:
            groups.append([m, []])
        elif groups:
            groups[-1][1].append(text)
    rows, trip = [], None
    for m, more in groups:
        desc = re.sub(r'\s+', ' ', m['desc']).strip()
        cut = re.search(r'\s(DO\s*No\b.*)$', desc, re.I)          # the whole row printed on one line
        if cut:
            desc, more = desc[:cut.start()].strip(), [cut.group(1)] + list(more)
        cont = ' '.join(more)
        whole = desc + ' ' + cont
        qty, price, amount = _d(m['qty']), _d(m['price']), _d(m['amount'])
        disc = _d(m['disc']) if m['disc'] else Decimal('0')
        ok = abs(qty * price - disc - amount) <= Decimal('0.01')
        warnings = [] if ok else ['Check printed quantity, unit price and amount for this row; they could not be reconciled.']
        route = ROUTE.search(whole)
        if route and not EXTRA.search(desc):
            o = route['o'].strip(' ,')
            d = re.sub(r'\s*\(.*$', '', route['d']).strip(' ,')
            dos = next((m2 for l in more for m2 in [DO.match(l.strip())] if m2), None)   # the printed "DO No:" line, not a handwritten "+DO NO" note
            order = re.sub(r'\s+', ' ', dos['v']).strip(' ,.') if dos else ''
            job, day, plate, weight = JOB.search(cont), DATE.search(cont), PLATE.search(cont), WEIGHT.search(cont)
            date = date_parser(re.sub(r'\s', '', day['v'])) if day else ''
            back = bool(re.search(r'\bRETURN\b', order + ' ' + desc, re.I))
            if not date:
                warnings.append('Check the trip date on the PDF.')
            if not order:
                warnings.append('Check the DO number on the PDF.')
            label = re.sub(r'\(\s*Drop\s*-?\s*offs?\s*:?\s*\d*\s*\)', ' ', desc + ' ' + (more[0] if more and not DO.match(more[0].strip()) else ''), flags=re.I)
            label = re.sub(r'\+\s*DO\s*NO.*$', '', label, flags=re.I)
            tail = re.split(r'\bto\s+' + re.escape(route['d'].strip(' ,')) if route['d'].strip(' ,') else r'$^', label, maxsplit=1, flags=re.I)
            cargo = re.sub(r'\s+', ' ', tail[1] if len(tail) == 2 else '').strip(' ,')
            trip = {
                'lineNumber': int(m['seq']), 'page': page,
                'description': f'Land transport · {o} → {d}' + (f' · {cargo}' if cargo else ''),
                'rawText': ' | '.join([m.string.strip()] + more), 'code': '02G', 'stage': '02', 'service': service,
                'quantity': float(qty), 'uom': m['uom'].upper().rstrip('S') if m['uom'].upper() != 'PCS' else 'PCS',
                'unitPrice': float(price), 'currency': 'MYR', 'netRM': float(amount) if ok else None,
                'sstRM': None, 'grossRM': None, 'serviceDate': date, 'tripDetails': True, 'returnTrip': back,
                'origin': o, 'dest': d, 'routeText': f'{o} → {d}', 'deliveryOrderRefs': order,
                'jobRef': job['v'].upper() if job else '', 'vehicleRegistration': re.sub(r'\s+', '', plate['v']).upper() if plate else '',
                'vehicleMarker': '', 'lengthFt': '', 'tonnage': (weight['v'].rstrip('0').rstrip('.') + 'T') if weight else '', 'container': '',
                'warnings': warnings, 'reason': 'Load 2 Go trip row with its DO / job / date / plate lines',
                'confidence': 'review' if ok else 'requires_manual_amount', 'confirmed': False,
            }
            rows.append(trip)
            continue
        # an additional charge: of the trip above it
        pick = PICKUP.search(whole)
        name = re.sub(r'\s*\(.*$', '', desc).strip() or 'Additional charges'
        rows.append({
            'lineNumber': int(m['seq']), 'page': page,
            'description': name + (f' · pickup point {pick["v"].strip()}' if pick else '') + (f' (trip {trip["lineNumber"]}: {trip["routeText"]})' if trip else ''),
            'rawText': ' | '.join([m.string.strip()] + more), 'code': '02G', 'stage': '02', 'service': service,
            'quantity': float(qty), 'uom': m['uom'].upper().rstrip('S'), 'unitPrice': float(price), 'currency': 'MYR',
            'netRM': float(amount) if ok else None, 'sstRM': None, 'grossRM': None,
            'serviceDate': trip['serviceDate'] if trip else '', 'tripDetails': False, 'tripExtra': bool(trip),
            'origin': trip['origin'] if trip else '', 'dest': trip['dest'] if trip else '',
            'routeText': trip['routeText'] if trip else '', 'deliveryOrderRefs': trip['deliveryOrderRefs'] if trip else '',
            'jobRef': trip['jobRef'] if trip else '', 'vehicleRegistration': trip['vehicleRegistration'] if trip else '',
            'vehicleMarker': '', 'lengthFt': '', 'tonnage': '', 'container': '',
            'warnings': warnings + ([] if trip else ['A charge with no trip above it: check which trip it belongs to.']),
            'reason': 'Charge of the trip above it' if trip else 'Charge row', 'confidence': 'review' if ok else 'requires_manual_amount',
            'confirmed': False,
        })
    return rows


# ── the project of a trip from the delivery orders in the same PDF ──────────────────────────────────────────────────
_DO_NO = re.compile(r'\bNO\s*[:.]?\s*(?P<v>(?:[A-Z]\d?\s?)?\d{5})\b')
_PROJ = re.compile(r'\bProject(?:\s*No)?\s*[.:]?\s*(?P<v>(?:PB|MP|ST|PT|P|T)[O0]?\d{3,5}[A-Z]?)\b', re.I)


def _norm_do(v):
    return re.sub(r'[\s\-./]', '', str(v or '')).upper().replace('O', '0') if re.search(r'\d', str(v or '')) else ''


def _norm_project(v):
    v = str(v or '').upper().replace(' ', '')
    m = re.fullmatch(r'(PB|MP|ST|PT|P|T)[O0]?(\d{3,5}[A-Z]?)', v)
    if not m:
        return ''
    pre, num = m.groups()
    return pre + ('0' if pre in ('PB', 'MP') and len(num) == 3 else '') + num


def do_projects(page_texts, other_pages):
    """{normalised DO number: project} from the delivery orders (and loading checklists) printed in the upload."""
    kinds = {int(o['page']): o['kind'] for o in other_pages or [] if isinstance(o, dict) and o.get('page') is not None}
    found, noted = {}, {}     # printed delivery orders first; a handwritten note on a checklist only fills a gap
    for page, text in (page_texts or {}).items():
        try:
            page = int(page)
        except (TypeError, ValueError):
            continue
        kind = kinds.get(page, '')
        lines = [l.strip() for l in str(text or '').splitlines() if l.strip()]
        if kind == 'DELIVERY ORDER':
            head = lines[:30]
            number = next((m['v'] for l in head for m in [_DO_NO.search(l)] if m and not re.search(r'\b(?:TEL|FAX|PR|P/?O|REG|SST)\b', l, re.I)), '')
            project = next((m['v'] for l in head for m in [_PROJ.search(l)] if m), '')
            if number and _norm_project(project):
                found.setdefault(_norm_do(number), set()).add(_norm_project(project))
        elif kind == 'LORRY CHECKLIST':
            project = next((m['v'] for l in lines[:6] for m in [re.search(r'PROJECT\s+NO\.?\s*[:.]?\s*(?P<v>(?:PB|MP)[O0]?\d{3,4})\b', l, re.I)] if m), '')
            for l in lines:
                for ref in re.findall(r'\bDO\s*NO\s*[:.]?\s*([^|]+)', l, re.I):
                    for one in re.split(r'[,&]|\s{2,}', ref):
                        n = _norm_do(one)
                        if len(n) >= 5 and _norm_project(project):
                            noted.setdefault(n, set()).add(_norm_project(project))
    table = {k: next(iter(v)) for k, v in noted.items() if len(v) == 1}
    table.update({k: next(iter(v)) for k, v in found.items() if len(v) == 1})
    for k, v in found.items():
        if len(v) > 1:
            table.pop(k, None)
    return table


def link_projects(scan_result):
    """Trips with no project: the project printed on their own delivery order (in the same PDF). Never overrides one."""
    table = do_projects(scan_result.get('_pageTexts') or {}, scan_result.get('otherPages') or [])
    n = 0
    for doc in scan_result.get('invoices') or []:
        projects = set()
        trips = [f for f in doc.get('fees') or [] if f.get('tripDetails')]
        for f in doc.get('fees') or []:
            if f.get('shipment'):
                projects.add(f['shipment'])
                continue
            refs = [_norm_do(x) for x in re.split(r',|&|\s{2,}', str(f.get('deliveryOrderRefs') or ''))]
            hits = {table[r] for r in refs if r in table}
            if len(hits) == 1:
                f['shipment'] = hits.pop()
                f['projectSource'] = 'From its delivery order in the same PDF (DO %s)' % f.get('deliveryOrderRefs')
                f.setdefault('warnings', []).append('Project %s taken from the delivery order in this PDF — check it.' % f['shipment'])
                projects.add(f['shipment'])
                n += 1
        # the lorry coming back: the trip just before it went out to where this one starts, with the same lorry
        for i, f in enumerate(trips):
            if f.get('shipment') or i == 0:
                continue
            prev = trips[i - 1]
            same_lorry = f.get('vehicleRegistration') and f.get('vehicleRegistration') == prev.get('vehicleRegistration')
            if prev.get('shipment') and same_lorry and str(prev.get('dest') or '').strip().casefold() == str(f.get('origin') or '').strip().casefold():
                f['shipment'] = prev['shipment']
                f['projectSource'] = 'Same lorry coming back from the trip before it'
                f.setdefault('warnings', []).append('Project %s taken from the trip before it (same lorry, %s → %s) — check it.' % (prev['shipment'], prev.get('dest'), f.get('origin')))
                projects.add(f['shipment'])
                n += 1
                for x in doc.get('fees') or []:      # its own extra charges
                    if x.get('tripExtra') and not x.get('shipment') and x.get('routeText') == f.get('routeText'):
                        x['shipment'] = f['shipment']
        if len(projects) == 1 and not doc.get('shipment'):
            doc['shipment'] = next(iter(projects))
            doc['projectEvidence'] = 'Every trip\'s delivery order in this PDF is for this project'
    return n
