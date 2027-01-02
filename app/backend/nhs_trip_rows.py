"""Parse NHS trucking invoices as individual trips with continuation evidence."""
import json
import re
from decimal import Decimal
from pathlib import Path

TABLE = re.compile(r'\bDescription\b.*\bQty\b.*\bUnit\s+price\b.*\bAmount\b', re.I)
ROW_LIKE = re.compile(r'^(?:\d{1,3}|S)[.)]?\s+.*\bDate\b', re.I)
ROW = re.compile(r'^(?P<seq>\d{1,3}|S)[.)]?\s+(?P<route>.+?)\s+Date\s*[:>;.]?\s*(?P<date>\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4})\b(?P<tail>.*)$', re.I)
DO = re.compile(r'^B?D[O0]\s*(?:N[O0e]?)?[\s~;:=>—-]*(?P<ref>.+)', re.I)
LORRY = re.compile(r'^Lor+r?y\s*(?:N[Oo0])?\s*[:;>]?\s*(?P<plate>[A-Z0-9 ]+?)\s*(?:\(\s*(?P<size>[0-9A-Z ]+)[)}]|$)', re.I)
MONEY = re.compile(r'(\d{1,3}(?:,\d{3})+|\d+)\.\d{2}(?!\d)')
EQUIPMENT = re.compile(r'(\d{1,2})(FT|T)\b', re.I)
# 1C86: a charge printed under a trip without its own number ("Additional charge 1 RM 100.00 RM 100.00",
# then "Pick Up point (Subang)") is a fee of its own — it was dropped, so the rows never added up to the subtotal
EXTRA = re.compile(r'^(?P<label>(?:additional|extra|add\.?|waiting|pick\s*-?\s*up|overnight|toll|standby|detention|loading|unloading)\s+(?:charges?|fees?))\b(?P<tail>.*)$', re.I)
RETURN = re.compile(r'\s*\(\s*return\s*\)\s*$', re.I)


def _money(text):
    text = re.sub(r'(?<=\d),(\d{2})(?![\d,.])', r'.\1', text)          # 1D81: "450,00" on a small scan is 450.00
    return [Decimal(match.group().replace(',', '')) for match in MONEY.finditer(text)]


def extract(lines, page, date_parser, service):
    header = next((i for i, line in enumerate(lines) if TABLE.search(line)), None)
    if header is None:
        return []
    groups = []
    active = None
    extras = {}          # id(trip lines) -> [[charge line, note], ...]
    last_extra = None
    for raw_text in lines[header+1:]:
        text = raw_text.strip()
        if re.search(r'\b(?:sub\s*total|grand total)\b', text, re.I):
            break
        hit = ROW.match(text)
        if hit:
            active = [text]
            groups.append((hit, active))
            last_extra = None
        elif ROW_LIKE.match(text):
            active = None
            last_extra = None
        elif active is not None and (DO.match(text) or LORRY.match(text)):
            active.append(text)
            last_extra = None
        elif active is not None and EXTRA.match(text) and _money(text):
            last_extra = [text, '']
            extras.setdefault(id(active), []).append(last_extra)
        elif last_extra is not None and not last_extra[1] and text and not _money(text) and not TABLE.search(text):
            last_extra[1] = text            # "Pick Up point (Subang)"

    rows = []
    for index, (hit, raw) in enumerate(groups):
        seq = hit['seq'].upper()
        if seq == 'S':
            if index == 0 or index+1 == len(groups) or [groups[i][0]['seq'] for i in (index-1,index+1)] != ['4','6']:
                continue
            seq = '5'
        route = re.split(r'\s+to\s+|\s*→\s*', hit['route'], maxsplit=1, flags=re.I)
        origin, dest = map(str.strip, route) if len(route)==2 else ('','')
        back = bool(RETURN.search(dest) or RETURN.search(origin))     # "Example Site to Subang (Return)": the place is Subang
        origin, dest = RETURN.sub('', origin).strip(), RETURN.sub('', dest).strip()
        date = date_parser(hit['date'])
        tail = hit['tail'].strip()
        quantity = re.match(r'^([0-9]+(?:\.\d+)?)\b', tail)
        qty = Decimal(quantity[1]) if quantity else None
        prices = _money(tail[quantity.end():]) if quantity else []
        supported = qty and len(prices)==2 and abs(qty*prices[0] - prices[1]) <= Decimal('0.01')
        warnings = []
        if not supported:
            warnings.append('Check printed quantity, unit rate and amount for this trip; they could not be reconciled.')
        if not origin or not dest or not date:
            warnings.append('Check the printed route and service date for this trip.')
        order = plate = size = ''
        for detail in raw[1:]:
            if match := DO.match(detail):
                order = match['ref'].strip(' :=~—.,;').upper()
                if not re.fullmatch(r'[A-Z0-9]+(?:(?:[ /-]|,\s*)[A-Z0-9]+)*', order, re.I):   # 1C86: "A 00001, DO0000/001" is two DOs
                    warnings.append('DO number has unclear characters; confirm it on the original.')
                    order = ''
            elif match := LORRY.match(detail):
                plate = re.sub(r'\s+', '', match['plate']).upper()
                size = re.sub(r'\s+', '', match['size'] or '').upper()
        if not re.fullmatch(r'[A-Z]{1,3}\d{1,4}[A-Z]?', plate):
            if plate:
                warnings.append('Check vehicle registration against the original invoice.')
            lookalike = re.fullmatch(r'([A-Z]{3})([SO])(\d{1,3})', plate)
            plate = (lookalike[1] + {'S':'5','O':'0'}[lookalike[2]] + lookalike[3]) if lookalike else ''
        if not order or not plate:
            warnings.append('Review the printed DO No and lorry registration for this trip.')
        dimensions = {unit.upper(): n + unit.upper() for n, unit in EQUIPMENT.findall(size)}
        if size and not dimensions:
            warnings.append(f'Printed lorry marker “{size}” has no verified tonnage or length.')
        rows.append({
            'lineNumber': int(seq), 'page': page,
            'description': (f'Land transport · {origin} → {dest}' + (' (return)' if back else '')) if origin and dest else 'Land transport · ' + hit['route'],
            'returnTrip': back,
            'rawText': ' | '.join(raw), 'code': '02G', 'stage': '02', 'service': service,
            'quantity': float(qty) if qty else None, 'uom': 'TRIP',
            'unitPrice': float(prices[0]) if supported else None, 'currency': 'MYR',
            'netRM': float(prices[1]) if supported else None, 'sstRM': None, 'grossRM': None,
            'serviceDate': date, 'tripDetails': True, 'origin': origin, 'dest': dest,
            'routeText': f'{origin} → {dest}' if origin and dest else '',
            'deliveryOrderRefs': order, 'vehicleRegistration': plate, 'vehicleMarker': size,
            'lengthFt': dimensions.get('FT',''), 'tonnage': dimensions.get('T',''), 'container': '',
            'warnings': warnings, 'reason': 'Numbered transport trip and its DO / vehicle continuation rows',
            'confidence': 'review' if supported else 'requires_manual_amount', 'confirmed': False,
        })
        trip = rows[-1]
        for charge, note in extras.get(id(raw), []):
            m = EXTRA.match(charge)
            tail = m['tail'].strip()
            q = re.match(r'^([0-9]+(?:\.\d+)?)\b', tail)
            eq = Decimal(q[1]) if q else None
            money = _money(tail[q.end():]) if q else _money(tail)
            ok = eq is not None and len(money) == 2 and abs(eq * money[0] - money[1]) <= Decimal('0.01')
            label = m['label'].strip().capitalize()
            rows.append({
                'lineNumber': int(seq), 'subLine': True, 'tripExtra': True, 'page': page,
                'description': f'{label} · {note}' if note else label,
                'rawText': charge + (' | ' + note if note else ''), 'code': '02G', 'stage': '02', 'service': service,
                'quantity': float(eq) if eq is not None else None, 'uom': 'TRIP',
                'unitPrice': float(money[0]) if ok else None, 'currency': 'MYR',
                'netRM': float(money[1]) if ok else (float(money[-1]) if len(money) == 1 else None), 'sstRM': None, 'grossRM': None,
                'serviceDate': date, 'tripDetails': False, 'origin': origin, 'dest': dest,
                'routeText': trip['routeText'], 'deliveryOrderRefs': trip['deliveryOrderRefs'], 'vehicleRegistration': trip['vehicleRegistration'],
                'vehicleMarker': trip['vehicleMarker'], 'lengthFt': trip['lengthFt'], 'tonnage': trip['tonnage'], 'container': '',
                'warnings': [] if ok else ['Check printed quantity, unit rate and amount for this charge; they could not be reconciled.'],
                'reason': f'Charge printed under trip {seq} ({trip["routeText"] or hit["route"]})',
                'confidence': 'review' if ok else 'requires_manual_amount', 'confirmed': False,
            })
    return rows


def corroborate(primary, secondary):
    """Compare independent OCR reads only at the same numbered trip and date."""
    by_number = {row['lineNumber']: row for row in secondary if row.get('tripDetails')}
    for row in primary:
        if not row.get('tripDetails'):
            continue
        other = by_number.get(row['lineNumber'])
        if (not other or not other.get('tripDetails') or not row['serviceDate']
                or row['serviceDate'] != other['serviceDate'] or not row['routeText']
                or row['routeText'].casefold() != other['routeText'].casefold()):
            continue
        if row['netRM'] is None and other['netRM'] is not None and not row.get('_netConflict'):
            row.update({key: other[key] for key in ('netRM','quantity','unitPrice')})
            row['confidence'] = 'review'
            row['warnings'] = [w for w in row['warnings'] if not w.startswith('Check printed quantity')]
            row['warnings'].append('NET recovered on a second OCR pass; confirm the printed row.')
        for key, label in (('deliveryOrderRefs','DO number'), ('vehicleRegistration','lorry registration'),
                           ('tonnage','lorry tonnage'), ('lengthFt','lorry length')):
            if other[key] and not row[key]:
                row[key] = other[key]
                row['warnings'].append(f'Check {label} read on the second OCR pass.')
            elif other[key] and row[key]!=other[key]:
                row['warnings'].append(f'Check {label}: the OCR passes produced different values.')
        if other['netRM'] is not None and row['netRM'] is not None and row['netRM'] != other['netRM']:
            row['_netConflict'] = True
            row['netRM'] = row['unitPrice'] = None
            row['confidence'] = 'requires_manual_amount'
            row['warnings'].append('Review printed NET; the two OCR passes disagree.')


def score(parsed):
    rows = parsed['fees']
    priced = [row['netRM'] for row in rows if row['netRM'] is not None]
    sequence = [row['lineNumber'] for row in rows if not row.get('subLine')]
    subtotal = parsed.get('summary', {}).get('netRM')
    complete = (len(rows) == len(priced) and sequence == list(range(1,len(sequence)+1))
                and subtotal is not None and abs(sum(priced)-subtotal) < .011)
    return complete, len(priced), len(rows), parsed.get('summary', {}).get('sstRM') is not None


def summary(lines, base):
    for line in reversed(lines):
        if re.search(r'\bSST\s*\d{1,2}\s*%', line, re.I):
            values = _money(line)
            if values:
                base['sstRM'] = float(values[-1])
                base['evidence']['sstRM'] = line
                break
    if re.search(r'\bSUB\s*TOTAL', base['evidence'].get('grossRM',''), re.I):
        base['grossRM'] = None
        base['evidence'].pop('grossRM', None)
    return base


def crosscheck_audited_details(invoice):
    """Use only uniquely corroborated trip identifiers from a previously audited copy."""
    if invoice.get('supplierShort') != 'NHS' or not invoice.get('invoiceRef'):
        return
    trips = [fee for fee in invoice['fees'] if fee.get('tripDetails')]
    if not trips:
        return
    # Old audited rows retain DO and registration within their printed description.
    try:
        root = Path(__file__).resolve().parent.parent
        try:
            import cloud_store
            cloud_store.ensure_data(root / 'data' / 'Audited_Fee_Data.json', root)   # 1C46: fetched when used on a cloud server
        except Exception:  # noqa: BLE001
            pass
        ledger = json.loads((root / 'data' / 'Audited_Fee_Data.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return
    history = [record for record in ledger if record.get('supplier') == 'NHS'
               and record.get('basis') == 'ACTUAL'
               and str(record.get('invoiceRef') or '').casefold() == invoice['invoiceRef'].casefold()]
    for fee in trips:
        if not fee['serviceDate'] or fee['netRM'] is None:
            continue
        day,month,year = fee['serviceDate'].split('/')
        date = f'{year}-{month}-{day}'
        matched = []
        for record in history:
            if record.get('serviceDate') != date or record.get('netRM') != fee['netRM']:
                continue
            route, marker, details = str(record.get('description') or '').partition(' — ')
            order, separator, vehicle = details.partition(' / ')
            known = re.match(r'^([A-Z]{1,3}\d{1,4}[A-Z]?)\s+\(([A-Z0-9 ]+)\)', vehicle)
            if not marker or not separator or not known:
                continue
            same_destination = fee['dest'] and fee['dest'].casefold() == str(record.get('dest') or '').casefold()
            if same_destination or fee['vehicleRegistration'] == known[1]:
                matched.append((route, order, known[1], known[2], record))
        if len(matched) != 1:
            continue
        route, order, plate, size, record = matched[0]
        fee['deliveryOrderRefs'] = order
        fee['vehicleRegistration'] = plate
        if record.get('code') in ('02B','02G') and record.get('service'):
            fee.update(code=record['code'], service=record['service'])
        dim = EQUIPMENT.fullmatch(size)
        if dim and (not fee['vehicleMarker'] or not EQUIPMENT.fullmatch(fee['vehicleMarker'])):
            fee['vehicleMarker'] = size
            fee['lengthFt' if dim[2]=='FT' else 'tonnage'] = size
        printed_route = re.split(r'\s+to\s+',route,maxsplit=1,flags=re.I)
        if len(printed_route)==2 and printed_route[0].casefold()==fee['origin'].casefold():
            audited_dest = printed_route[1].strip()
            # Only correct a one-character OCR difference from the other printed copy.
            if (len(audited_dest)==len(fee['dest'])
                    and sum(a!=b for a,b in zip(audited_dest.casefold(),fee['dest'].casefold())) == 1):
                fee['dest'] = audited_dest
                fee['routeText'] = fee['origin']+' → '+audited_dest
                fee['description'] = 'Land transport · '+fee['routeText']
        fee['warnings'].append('DO and lorry candidates cross-checked with the prior audited copy for this trip. Verify the current PDF.')
