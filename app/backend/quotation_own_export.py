"""1D21 · the comparison this app wrote itself (Jobs → Export Excel) read back, so a job can go out to Excel, be filled in or
changed there, and come back as a job. The readers for suppliers' and older workbooks took its subtotal and total lines for
fees: the totals came out doubled.

Layout: quotation_excel_export.make_excel — the shipment details above, then per supplier Cost per UOM · QTY · UOM · Ex Rate ·
Total Charges, a line with the subtotal under every section, the seven total lines, and the fumigation / insurance list.
Every supplier's total is worked out again from the lines and compared with the total Excel shows.
"""
import hashlib
import json
import re

import lcl2026_convert as conv

SERVICES = ('Fumigation', 'Insurance', 'Lorry transport', 'Other service')
_TOTALS = {'SUBTOTAL (MYR)': 'sub', 'DISCOUNT (MYR)': 'discount', 'NET (MYR)': 'net', 'SST BASE (MYR)': 'base',
           'SST (%)': 'percent', 'SST AMOUNT (MYR)': 'sst', 'GRAND TOTAL (MYR)': 'grand'}
_LEFT = {'project no./po no.': 'project', 'customer': 'customer', 'shipper': 'customer', 'deliver to': 'customer', 'site': 'site',
         'pick up from': 'pickupCompany', 'stops on the way': 'via', 'origin': 'origin', 'destination': 'destination', 'term': 'term',
         'delivery date': 'deliveryDate', 'requested by': 'requestedBy'}
_RIGHT = {'job no.': 'jobNo', 'date': 'date', 'cbm / m³': 'cbm', 'lorry': 'lorry', 'weight / kg': 'weight', 'cargo': 'cargo',
          'no. of trips': 'trips', 'prices valid': 'valid'}


def _t(v):
    """a cell as text, without the ' that keeps "=…" or "-…" from being a formula"""
    s = conv.txt(v).strip()
    return s[1:] if s[:1] == "'" and s[1:].lstrip()[:1] in ('=', '+', '-', '@') else s


def _day(v):
    s = _t(v)
    return conv.iso_date(v) or (s[:10] if re.fullmatch(r'\d{4}-\d{2}-\d{2}.*', s) else '')


def is_own(ws):
    head = re.sub(r'\s+', ' ', _t(ws.cell(1, 1).value)).upper()
    return head.startswith('BOILERMECH') and 'SUPPLIER COST COMPARISON' in head and any(
        _t(ws.cell(r, 1).value).upper() == 'FEE DESCRIPTION' for r in range(8, 16))


def read(wsv, wsf, file_name):
    """(quotation document, report) of one exported sheet, or None when the sheet is not one of ours."""
    if not is_own(wsv):
        return None
    h, starts = conv.find_header(wsv)
    title = wsv.title
    val = lambda r, c: wsv.cell(r, c).value
    typed = lambda r, c: not str(wsf.cell(r, c).value or '').startswith('=')
    wide = {g.min_row: g.max_col for g in wsv.merged_cells.ranges if g.min_col == 1}
    # ── the shipment details
    meta, seen = {}, {}
    for r in range(3, h - 1):
        for col, names, at in ((1, _LEFT, 2), (6, _RIGHT, 8)):
            lab = _t(val(r, col)).lower()
            key = names.get(lab)
            if key and val(r, at) not in (None, ''):
                seen[lab] = True
                meta[key] = _day(val(r, at)) or _t(val(r, at)) if key in ('date', 'deliveryDate') else _t(val(r, at))
            elif key:
                seen[lab] = True
    if meta.get('via'):   # 1D55: "Pick up: Example Works, Kapar; Drop off: …"
        meta['via'] = [{'kind': 'drop' if a.lower().startswith('drop') else 'pick', 'place': b.strip()[:160]} for a, b in re.findall(r'(Pick up|Drop off):\s*([^;]+)', meta['via'], re.I)][:8]
    m = re.fullmatch(r'(?:(\S+)\s+[–-]\s+(\S+)|until\s+(\S+)|from\s+(\S+))', meta.pop('valid', '') or '')
    if m:
        meta['validFrom'], meta['validUntil'] = _day(m.group(1) or m.group(4)), _day(m.group(2) or m.group(3))
    job_no = meta.pop('jobNo', '')
    direction = 'Import' if 'shipper' in seen else 'Local' if 'deliver to' in seen else 'Export'
    n = len(starts)
    names = [_t(val(h - 1, s)) for s in starts]
    # ── the fees, section by section, then the total lines and the list of other suppliers
    sections, tot, services, stage = [], [dict() for _ in starts], [], 'fees'
    for r in range(h + 1, wsv.max_row + 1):
        label = _t(val(r, 1))
        cells = [[val(r, s + k) for k in range(5)] for s in starts]
        some = any(x not in (None, '') for c in cells for x in c)
        if not label and not some:
            continue
        up = re.sub(r'\s+', ' ', label).upper()
        if up in _TOTALS:
            stage = 'totals'
            for i, s in enumerate(starts):
                tot[i][_TOTALS[up]] = (conv.num(val(r, s + 4)), typed(r, s + 4))
            continue
        if up.endswith('NOT IN THE COMPARISON'):
            stage = 'services'
            continue
        if stage == 'totals':
            continue                       # "Fumigation & insurance · other suppliers", "Grand total incl. …"
        if stage == 'services':
            parts = [p.strip() for p in label.split(' · ', 1)]
            kind = parts[0] if parts[0] in SERVICES else 'Other service'
            name = parts[1] if len(parts) > 1 and parts[0] in SERVICES else label
            who = _t(val(r, 6))
            q = re.match(r'^\s*(\d+(?:[.,]\d+)?)?\s*(.*)$', _t(val(r, 9)))
            rate = val(r, 8)
            services.append({'kind': kind, 'name': name[:200], 'supplier': re.sub(r'\s*\(not counted\)$', '', who).replace('—', '').strip()[:200],
                             'rate': conv.fmt(conv.num(rate)) if conv.num(rate) is not None else _t(rate)[:200],
                             'qty': (q.group(1) or '1').replace(',', ''), 'uom': q.group(2).strip()[:40], 'note': '',
                             '_out': who.endswith('(not counted)')})
            continue
        if re.search(r'•\s*subtotal$', label, re.I):
            continue
        if wide.get(r, 0) > 5 or not some and r not in wide and not sections:
            sections.append({'name': label[:100], 'rows': []})
            continue
        if not sections:
            sections.append({'name': 'Other charges', 'rows': []})
        lines = [x.strip() for x in label.split('\n')]
        first = next((k for k, x in enumerate(lines) if re.search(r'(^|\s)includes: ', x + ' ', re.I)), len(lines))
        sections[-1]['rows'].append({'at': r, 'name': '\n'.join(lines[:first]).strip()[:300] or '(Fee without a name)', 'cells': cells})
    if not any(s['rows'] for s in sections):
        raise ValueError('This BoilerMech comparison has no fee lines')
    # ── the same content read twice is one import; a file changed in Excel is a new one
    # (what Excel works out itself is left out: the file is the same file before and after Excel saved it)
    plain = lambda v: conv.fmt(conv.num(v)) if conv.num(v) is not None else _t(v)
    body = json.dumps([meta, names, [[s['name'], [[x['name'], [[plain(v) for v in c[:4]] for c in x['cells']]] for x in s['rows']]] for s in sections],
                       [{k: plain(v) for k, (v, own) in t.items() if own} for t in tot], services], ensure_ascii=False, default=str)
    mark = hashlib.sha1(body.encode('utf-8')).hexdigest()[:12]
    sid = lambda *p: conv.stable_id(file_name, title, mark, *p)
    suppliers, recon = [], []
    row_id = {x['name'].split('\n')[0]: sid('row', x['at']) for s in sections for x in s['rows']}
    out = []
    subs = [0.0] * n
    show_fx = False
    for k, s in enumerate(sections):
        rows = []
        for x in s['rows']:
            bids = {}
            for i, (rate, qty, uom, fx, _total) in enumerate(x['cells']):
                rv, q, f, u = conv.num(rate), conv.num(qty), conv.num(fx), _t(uom)
                raw = _t(rate)
                inc = re.match(r'^Incl\. in (.+)$', raw)
                if inc:
                    bids[sid('supplier', i)] = {'rate': '', 'qty': '', 'uom': '', 'fx': '1', 'notApplicable': True, 'includedIn': row_id.get(inc.group(1).strip(), '')}
                    continue
                foreign = conv.CUR.match(raw) if rv is None else None
                money = rv if rv is not None else float(foreign.group(2).replace(',', '')) if foreign else None
                if f and f not in (0.0, 1.0):
                    show_fx = True
                if money is not None and q and q > 0 and u and money >= 0 and (rv is not None or f and f > 1):
                    subs[i] += money * q * (f if f and f > 0 else 1.0)
                bids[sid('supplier', i)] = {'rate': conv.fmt(rv) if rv is not None else raw[:48], 'qty': conv.fmt(q) if q is not None else '',
                                            'uom': u[:40], 'fx': conv.fmt(f) if f and f > 0 else '1'}
            head, *more = x['name'].split('\n')
            rows.append({'id': sid('row', x['at']), 'name': x['name'], 'description': x['name'][:2000], 'explanation': '\n'.join(more)[:2000], 'tonnage': '',
                         'lengthFt': '', 'container': '', 'measurement': '', 'evidence': f'{file_name} · sheet “{title}” · row {x["at"]}',
                         'extraDetails': {'excelRow': x['at']}, 'images': [], 'bids': bids})
        if rows:
            out.append({'id': sid('section', k), 'name': s['name'] or 'Other charges', 'rows': rows})
    for i, name in enumerate(names):
        t = tot[i]
        got = lambda key: t.get(key, (None, True))
        discount, pct = got('discount')[0] or 0.0, got('percent')[0] or 0.0
        base, base_typed = got('base')
        sst, sst_typed = got('sst')
        net = max(0.0, subs[i] - discount)
        if not base_typed or base is None:
            base = net
        sp = {'id': sid('supplier', i), 'name': name, 'discount': conv.fmt(round(discount, 2)) if discount else '0', 'equipmentPlan': []}
        if sst_typed and sst is not None:                 # an amount typed for it
            sp.update(tax='0', sstAmount=conv.fmt(sst))
        elif pct and not base_typed:                      # a percentage of the total: worked out by the job as before
            sst = conv.money(base * pct / 100)
            sp.update(tax=conv.fmt(pct), taxBasis='net', sstAmount='')
        else:
            sst = conv.money(base * pct / 100)
            sp.update(tax='0', sstAmount=conv.fmt(sst))
        if base_typed and got('base')[0] is not None:
            sp['sstCalcBase'] = conv.fmt(round(base, 2))
        if pct:
            sp['sstPercent'] = conv.fmt(pct)
        suppliers.append(sp)
        gross, target = conv.money(net + sst), got('grand')[0]
        target = None if target is None else conv.money(target)
        recon.append({'supplier': name or f'Supplier {i + 1}', 'fees': conv.money(subs[i]), 'discount': conv.money(discount), 'sst': conv.money(sst),
                      'quotationTotal': gross, 'excelTotal': target, 'difference': None if target is None else conv.money(gross - target),
                      'match': target is None or abs(gross - target) < 0.011})
    if any(x['_out'] for x in services):                  # the one counted among two suppliers of the same service
        for x in services:
            if not x['_out'] and any(y['_out'] and y['kind'] == x['kind'] for y in services):
                x['pick'] = True
    for k, x in enumerate(services):
        x.pop('_out')
        x['id'] = sid('service', k)
    notes = [f'Imported from {file_name} · sheet “{title}”' + (f' — the Excel of job {job_no}.' if job_no else '.')]
    bad = [x for x in recon if not x['match']]
    if bad:
        notes.append('Check: ' + '; '.join(f'{x["supplier"]} line items add up to {x["quotationTotal"]:,.2f} but the Excel total shows {x["excelTotal"]:,.2f}' for x in bad))
    cells = {}
    for row in wsv.iter_rows():
        for c in row:
            f = wsf.cell(c.row, c.column).value
            if c.value not in (None, '') or isinstance(f, str) and f.startswith('='):
                cells[c.coordinate] = {'v': c.value if isinstance(c.value, (int, float, str)) or c.value is None else conv.txt(c.value),
                                       **({'f': f} if isinstance(f, str) and f.startswith('=') else {})}
    full = {k: '' for k in ('project', 'customer', 'origin', 'destination', 'term', 'requestedBy', 'date', 'cbm', 'weight', 'cargo', 'preparedBy',
                            'managerName', 'managerEmail', 'cooEmail')}
    full.update({k: v[:300] for k, v in meta.items() if v})
    for k in ('cbm', 'weight'):
        full[k] = conv.fmt(conv.num(full[k])) if conv.num(full[k]) is not None else ''
    full.update(direction=direction, notes='\n'.join(notes), showFx=show_fx, lineRounding='excel', sourceImportKey=f'XLSX:{file_name}:{title}:{mark}',
                **({'enteredProjectText': {'cargo': True}} if full.get('cargo') else {}))
    doc = {'id': sid('quotation'), 'version': 59, 'status': 'Preparing', 'managementDecision': {'status': 'Preparing'}, 'meta': full,
           'excelSource': {'file': file_name, 'sheet': title, 'headerRow': h, 'cells': cells, 'reconciliation': recon, 'reader': 'own'},
           'approvals': {}, 'suppliers': suppliers, 'sections': out, **({'services': services} if services else {})}
    return doc, {'sheet': title, 'project': full['project'], 'suppliers': names, 'fees': sum(len(s['rows']) for s in out), 'reconciliation': recon, 'leftovers': []}
