"""V132D: read a supplier comparison workbook (the BoilerMech Excel layout) into worksheet rows.

Layout recognised (any sheet): a header row with one "Cost per UOM" column per supplier, followed by
QTY / UOM / [Ex Rate] / Total Charges (MYR); supplier names one or two rows above; fee names in the
columns left of the first supplier; an "SST" row and a totals row at the end. Nothing is guessed:
every fee row is checked (rate x qty x ex-rate = printed total) and every supplier total is reconciled
with the printed grand total. Read-only: the caller decides what to apply.
"""
import io, re

MAX_BYTES = 12 * 1024 * 1024
_STOP = re.compile(r'^\s*(free\s+storage|valid\s*:|proposed|approved|no\.?\s*$|payment)', re.I)


def _txt(v):
    if v is None:
        return ''
    if isinstance(v, float):
        return ('%.6f' % v).rstrip('0').rstrip('.')
    return str(v).replace('\r', '').strip()


def _num(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(',', '')
    s = re.sub(r'^(RM|MYR)\s*', '', s, flags=re.I)
    try:
        return float(s)
    except ValueError:
        return None


def _fmt(v):
    if v is None:
        return ''
    r = round(v, 4)
    return str(int(r)) if r == int(r) else ('%.4f' % r).rstrip('0').rstrip('.')


def _label(v):
    return re.sub(r'[^a-z]', '', _txt(v).casefold())


def _find_header(ws):
    for r in range(1, min(ws.max_row, 60) + 1):
        cols = [c for c in range(1, ws.max_column + 1) if _label(ws.cell(r, c).value).startswith('costperuom')]
        if cols:
            return r, cols
    return None, []


def _meta(ws, header_row):
    meta = {}
    keys = {'projectno': 'project', 'customer': 'customer', 'site': 'site', 'destinationfrom': 'origin', 'destinationto': 'destination',
            'term': 'term', 'estimatesmeasurement': 'cbm', 'estimatemeasurement': 'cbm', 'estimateweight': 'weight',
            'quantity': 'cargo', 'boilerno': 'boiler'}
    for r in range(1, header_row):
        for c in range(1, ws.max_column + 1):
            lab = _label(ws.cell(r, c).value)
            key = next((v for k, v in keys.items() if lab.startswith(k)), None)
            if not key or key in meta:
                continue
            vals = []
            for c2 in range(c + 1, min(ws.max_column, c + 6) + 1):
                v = ws.cell(r, c2).value
                if v in (None, ''):
                    continue
                if any(_label(v).startswith(k) for k in keys):
                    break
                vals.append(_txt(v))
                if key not in ('cargo',):
                    break
            if vals:
                meta[key] = ' '.join(vals)[:200]
    if 'cargo' in meta:   # quantity line may continue on the next row(s): "22 X 40FT HQ , 1 X 40FT OT ..."
        pass
    return meta


def parse(blob, sheet=None):
    try:
        import openpyxl
    except ImportError as exc:  # pragma: no cover
        raise ValueError('openpyxl is required to read Excel files') from exc
    if not blob or len(blob) > MAX_BYTES:
        raise ValueError('Excel file must be under 12 MB')
    try:
        wb = openpyxl.load_workbook(io.BytesIO(blob), data_only=True, read_only=False)
    except Exception as exc:
        raise ValueError('Not a readable .xlsx workbook: ' + str(exc)[:120]) from exc
    sheets = []
    for ws in wb.worksheets:
        h, starts = _find_header(ws)
        if h:
            sheets.append(_own(ws, blob) or _parse_sheet(ws, h, starts))
    if not sheets:
        raise ValueError('No comparison table found: the sheet needs a "Cost per UOM" header for each supplier')
    best = max(sheets, key=lambda s: sum(len(x['rows']) for x in s['sections']))
    if sheet:
        chosen = next((s for s in sheets if s['sheet'] == sheet), None)
        if chosen is None:
            raise ValueError(f'Sheet “{sheet}” has no comparison table')
        best = chosen
    # V157B: the per-sheet LCL-style reader (formulas, ALL IN, discount, SST rows, notes) is used
    # when it reconciles more supplier totals with the Excel totals than the simple reader.
    alt = None if best.get('reader') == 'own' else _from_converter(wb, blob, best['sheet'])
    if alt and _score(alt) > _score(best):
        best = alt
    best['otherSheets'] = [s['sheet'] for s in sheets if s['sheet'] != best['sheet']]
    # V157B: every comparison sheet in workbook order, so the user can pick one.
    best['sheetList'] = [{'name': s['sheet'], 'fees': sum(len(x['rows']) for x in s['sections']),
                          'suppliers': s['suppliers']} for s in sheets]
    return best


def _score(parsed):
    return sum(1 for t in parsed.get('totals') or [] if t.get('printed') is not None and t.get('reconciled'))


def _own(ws, blob):
    """1D21: a comparison this app exported itself (its subtotal and total lines are no fees)"""
    try:
        import openpyxl, quotation_own_export as own
        if not own.is_own(ws):
            return None
        d, _rep = own.read(ws, openpyxl.load_workbook(io.BytesIO(blob))[ws.title], 'editor-import.xlsx')
    except Exception:  # noqa: BLE001 - read like any other sheet
        return None
    return dict(_as_parsed(d, ws.title), reader='own')


def _from_converter(wbv, blob, name):
    try:
        import openpyxl, lcl2026_convert as conv
        wbf = openpyxl.load_workbook(io.BytesIO(blob))
        d, rep = conv.convert_sheet(wbv[name], wbf[name], 'editor-import.xlsx')
    except Exception:  # noqa: BLE001 - the simple reader result is kept
        return None
    return _as_parsed(d, name)


def _as_parsed(d, name):
    sups = d['suppliers']
    sections = []
    for sec in d['sections']:
        rows = []
        for r in sec['rows']:
            bids = []
            for sp in sups:
                b = r['bids'].get(sp['id']) or {}
                if b.get('notApplicable') or not str(b.get('rate', '')).strip():
                    bids.append({'rate': '', 'qty': '', 'uom': '', 'fx': '1', 'notApplicable': True})
                else:
                    bids.append({'rate': b['rate'], 'qty': b['qty'], 'uom': b['uom'], 'fx': b.get('fx') or '1'})
            m = re.search(r'!\D+(\d+)', r.get('evidence') or '')
            rows.append({'name': r['name'], 'description': r['name'], 'explanation': r.get('explanation', ''),
                         'evidence': r.get('evidence', ''), 'bids': bids, 'sheetRow': int(m.group(1)) if m else None})
        sections.append({'name': sec['name'], 'rows': rows})
    rec = {x['supplier']: x for x in d['excelSource']['reconciliation']}
    totals = [{'supplier': sp['name'], 'computed': rec[sp['name']]['quotationTotal'], 'sst': rec[sp['name']]['sst'],
               'printed': rec[sp['name']]['excelTotal'], 'reconciled': rec[sp['name']]['match']} for sp in sups]
    m = d['meta']
    return {'sheet': name, 'meta': {k: m[k] for k in ('project', 'origin', 'destination', 'term', 'requestedBy', 'date', 'cbm', 'weight') if m.get(k)},
            'suppliers': [sp['name'] for sp in sups], 'equipment': [sp.get('equipmentPlan') or [] for sp in sups],
            'discount': [sp.get('discount') or '0' for sp in sups], 'hasFx': bool(m.get('showFx')), 'lineRounding': 'excel',
            'sections': sections, 'sst': [{'percent': sp.get('sstPercent'), 'base': sp.get('sstCalcBase'), 'amount': sp.get('sstAmount')} for sp in sups],
            'totals': totals, 'rowChecks': [], 'rowCount': sum(len(x['rows']) for x in sections), 'reader': 'sheet'}


def _parse_sheet(ws, h, starts):
    last_col = ws.max_column
    end_markers = [c for c in range(starts[-1] + 1, last_col + 1) if _label(ws.cell(h, c).value) in ('variances', 'variance', 'remarks', 'remark')]
    block_end = (end_markers[0] - 1) if end_markers else last_col
    blocks = []
    for i, s in enumerate(starts):
        e = (starts[i + 1] - 1) if i + 1 < len(starts) else block_end
        cols = {'rate': s}
        for c in range(s + 1, e + 1):
            lab = _label(ws.cell(h, c).value)
            if lab == 'qty' or lab.startswith('quantity'):
                cols['qty'] = c
            elif lab == 'uom':
                cols['uom'] = c
            elif lab.startswith('exrate') or lab.startswith('exchangerate'):
                cols['fx'] = c
            elif lab.startswith('totalcharges') or lab.startswith('total'):
                cols['total'] = c
        name = ''
        for r in range(h - 1, max(0, h - 4), -1):
            for c in range(s, e + 1):
                v = _txt(ws.cell(r, c).value)
                if v and not v.lower().startswith(('via ', 'cost per')) and len(v) <= 60:
                    name = v
                    break
            if name:
                break
        mode = ''
        for r in range(h - 1, max(0, h - 4), -1):
            for c in range(s, e + 1):
                v = _txt(ws.cell(r, c).value)
                if re.match(r'^\s*(via\s|lcl\b|fcl\b|air\s*freight|courier|truck|lorry|conventional|barge)', v, re.I):
                    mode = mode or v
        blocks.append({'name': name or f'Supplier {i + 1}', 'cols': cols, 'range': (s, e), 'mode': mode})
    name_cols = list(range(1, starts[0]))
    sections, current = [], {'name': 'Fees', 'rows': []}
    sst = [None] * len(blocks)
    printed = [None] * len(blocks)
    checks = []
    r = h + 1
    while r <= ws.max_row:
        texts = [_txt(ws.cell(r, c).value) for c in name_cols]
        first = next((t for t in texts if t), '')
        row_texts = [_txt(ws.cell(r, c).value) for c in range(1, block_end + 1)]
        if _STOP.match(first or '') or any(_STOP.match(t) and len(t) < 30 for t in row_texts if t and not _num(t)):
            break
        if any(re.match(r'^\s*sst\b', t, re.I) for t in texts):
            # SST row (there can be several): the amount is in the Total column of each supplier.
            for k, b in enumerate(blocks):
                c = b['cols']
                amt = _num(ws.cell(r, c['total']).value) if c.get('total') else None
                nums = [_num(ws.cell(r, cc).value) for cc in range(c['rate'], (c.get('total') or c['rate']))]
                pct = next((v for v in nums if v is not None and 0 < v < 1), None)
                base = next((v for v in nums if v is not None and v >= 1), None)
                cur = sst[k] or {'percent': None, 'base': 0.0, 'amount': 0.0}
                cur['amount'] = round((cur['amount'] or 0) + (amt or 0), 2)
                cur['base'] = round((cur['base'] or 0) + (base or 0), 2)
                cur['percent'] = cur['percent'] or (round(pct * 100, 2) if pct else None)
                sst[k] = cur
            r += 1
            continue
        if not first:
            rates = [ws.cell(r, b['cols']['rate']).value for b in blocks]
            tots = [_num(ws.cell(r, b['cols']['total']).value) if b['cols'].get('total') else None for b in blocks]
            if all(v in (None, '') for v in rates) and any(v not in (None, 0.0) for v in tots):
                printed = tots          # unlabeled grand-total row
                r += 1
                continue
        bids, any_value = [], False
        for b in blocks:
            c = b['cols']
            raw_rate = ws.cell(r, c['rate']).value
            rate, qty = _num(raw_rate), _num(ws.cell(r, c['qty']).value) if c.get('qty') else None
            uom = _txt(ws.cell(r, c['uom']).value) if c.get('uom') else ''
            mu = re.match(r'^\s*(\d{1,5})\s*[xX×*]\s*(\S.*)$', uom)
            if mu and qty in (None, 0.0):      # V157B: "2 x 20GP" in UOM, QTY blank
                import equipment_text
                qty, uom = float(mu.group(1)), equipment_text.normalize_type(mu.group(2))
            fx = _num(ws.cell(r, c['fx']).value) if c.get('fx') else None
            total = _num(ws.cell(r, c['total']).value) if c.get('total') else None
            pct = _num(uom) if uom else None
            if pct is not None and 0 < pct < 1 and rate in (None, 0.0):
                uom = ''
            if rate not in (None, 0.0) and pct is not None and 0 < pct < 1:
                uom = f'{pct * 100:g}% of {rate:,.0f}'      # "0.5% of 2,200,000" (insurance / COC style)
                rate = rate * pct
            rate_txt = _fmt(rate) if rate not in (None, 0.0) else ('' if rate is not None or raw_rate in (None, '') else _txt(raw_rate)[:48])
            bid = {'rate': rate_txt, 'qty': _fmt(qty) if qty not in (None, 0.0) else '', 'uom': uom[:40] if (rate_txt or qty) else '',
                   'fx': _fmt(fx) if (fx and (rate_txt or qty)) else '1', 'printedTotal': total}
            if rate_txt or (total not in (None, 0.0)):
                any_value = True
            if rate not in (None, 0.0) and qty and total not in (None, 0.0):
                calc = round(rate * qty * (fx or 1), 2)
                if abs(calc - total) > 0.05:
                    checks.append({'row': r, 'supplier': b['name'], 'fee': first[:60], 'calculated': calc, 'printed': total})
            bids.append(bid)
        if not first and not any_value:
            r += 1
            continue
        block_cells = [ws.cell(r, cc).value for b in blocks for cc in b['cols'].values()]
        if first and not any_value and all(v in (None, '') for v in block_cells):
            if current['rows']:
                sections.append(current)
            current = {'name': first.split('\n')[0][:100], 'rows': []}
            r += 1
            continue
        extra = [t for t in texts if t and t != first]
        name, desc = first, ''
        if extra:
            short = [t for t in extra if len(t) <= 24]
            name = (first + ' ' + ' '.join(short)).strip() if short else first
            desc = ' · '.join(t for t in extra if len(t) > 24)
        current['rows'].append({'name': name[:300], 'description': desc[:600], 'bids': bids, 'sheetRow': r})
        r += 1
    if current['rows']:
        sections.append(current)
    # Reconcile each supplier: sum(rate x qty x fx) + SST against the printed total.
    totals = []
    for i, b in enumerate(blocks):
        s = 0.0
        for sec in sections:
            for row in sec['rows']:
                bd = row['bids'][i]
                rt, q = _num(bd['rate']), _num(bd['qty'])
                if rt is not None and q is not None:
                    s += rt * q * (_num(bd['fx']) or 1)
        tax = (sst[i] or {}).get('amount') or 0.0
        p = printed[i]
        totals.append({'supplier': b['name'], 'computed': round(s + tax, 2), 'sst': round(tax, 2), 'printed': p,
                       'reconciled': p is None or abs(round(s + tax, 2) - p) <= 0.05})
    import equipment_text
    # V157B: "6 X 20FT GP, 1 x 20ft DG" in the header -> each supplier's equipment plan (QTY + type).
    plans = equipment_text.supplier_plans(ws, h, [b['range'] for b in blocks], [b['mode'] for b in blocks])
    return {'sheet': ws.title, 'meta': _meta(ws, h), 'suppliers': [b['name'] for b in blocks], 'equipment': plans, 'hasFx': any('fx' in b['cols'] for b in blocks),
            'sections': sections, 'sst': sst, 'totals': totals, 'rowChecks': checks[:40],
            'rowCount': sum(len(s['rows']) for s in sections)}


def to_document(parsed, file_name, ws, key_prefix):
    """V157B: a quotation document (version 59) from the simple reader's result, for the
    whole-workbook import when this reader reconciles a sheet better (FCL layouts)."""
    import lcl2026_convert as conv
    sheet = parsed['sheet']
    sid = lambda *p: conv.stable_id(file_name, sheet, *p)
    sups = []
    for i, name in enumerate(parsed['suppliers'][:6]):
        t = (parsed.get('sst') or [None] * 6)[i] or {}
        sp = {'id': sid('supplier', i), 'name': name, 'tax': '0', 'discount': '0',
              'sstAmount': conv.fmt(t.get('amount') or 0), 'equipmentPlan': (parsed.get('equipment') or [[]] * 6)[i] or []}
        if t.get('base'):
            sp['sstCalcBase'] = conv.fmt(t['base'])
        if t.get('percent'):
            sp['sstPercent'] = conv.fmt(t['percent'])
        sups.append(sp)
    sections = []
    for k, sec in enumerate(parsed['sections']):
        rows = []
        for r in sec['rows']:
            bids = {}
            for i, sp in enumerate(sups):
                b = r['bids'][i] if i < len(r['bids']) else {}
                if str(b.get('rate') or '').strip() and str(b.get('qty') or '').strip():
                    bids[sp['id']] = {'rate': b['rate'], 'qty': b['qty'], 'uom': b.get('uom') or 'UNIT', 'fx': b.get('fx') or '1',
                                      **({'sourceTotal': b['printedTotal']} if b.get('printedTotal') is not None else {})}
                else:
                    bids[sp['id']] = {'rate': '', 'qty': '', 'uom': '', 'fx': '1', 'notApplicable': True,
                                      **({'remark': b['rate']} if b.get('rate') else {})}
            expl = r.get('description') if r.get('description') and r.get('description') != r['name'] else ''
            rows.append({'id': sid('row', r.get('sheetRow') or len(rows), k), 'name': r['name'][:300],
                         'description': (r['name'] + ('\n' + expl if expl else ''))[:2000], 'explanation': expl[:2000],
                         'tonnage': '', 'lengthFt': '', 'container': '', 'measurement': '',
                         'evidence': f'{file_name} · sheet “{sheet}” · row {r.get("sheetRow")}', 'extraDetails': {'excelRow': r.get('sheetRow')},
                         'images': [], 'bids': bids})
        sections.append({'id': sid('section', k, sec['name']), 'name': str(sec['name'])[:100], 'rows': rows})
    m = parsed.get('meta') or {}
    cells = {}
    for row in ws.iter_rows():
        for c in row:
            if c.value not in (None, ''):
                cells[c.coordinate] = {'v': c.value if isinstance(c.value, (int, float, str)) else conv.txt(c.value)}
    recon = [{'supplier': t['supplier'], 'fees': None, 'discount': 0.0, 'sst': t.get('sst'), 'quotationTotal': t['computed'],
              'excelTotal': t['printed'], 'difference': None if t['printed'] is None else round(t['computed'] - t['printed'], 2),
              'match': t['printed'] is None or bool(t['reconciled'])} for t in parsed['totals'][:6]]
    notes = [f'Imported from {file_name} · sheet “{sheet}”.']
    if any(t['printed'] is not None for t in parsed['totals']):
        notes.append('Excel totals (MYR): ' + '; '.join(f"{t['supplier']} {t['printed']:,.2f}" for t in parsed['totals'] if t['printed'] is not None))
    bad = [t for t in parsed['totals'] if t['printed'] is not None and not t['reconciled']]
    if bad:
        notes.append('Check: ' + '; '.join(f"{t['supplier']} line items add up to {t['computed']:,.2f} but the Excel total shows {t['printed']:,.2f}" for t in bad))
    doc = {'id': sid('quotation'), 'version': 59, 'status': 'Preparing', 'managementDecision': {'status': 'Preparing'},
           'meta': {'project': m.get('project', ''), 'customer': m.get('customer', ''), 'origin': m.get('origin', ''),
                    'destination': m.get('destination', ''), 'term': m.get('term', ''), 'requestedBy': '', 'date': '',
                    'cbm': m.get('cbm', ''), 'weight': m.get('weight', ''), 'cargo': m.get('cargo', ''), 'preparedBy': '',
                    'managerName': '', 'managerEmail': '', 'cooEmail': '', 'notes': '\n'.join(notes), 'showFx': bool(parsed.get('hasFx')),
                    'sourceImportKey': f'{key_prefix}{sheet}', 'lineRounding': 'excel'},
           'excelSource': {'file': file_name, 'sheet': sheet, 'cells': cells, 'reconciliation': recon, 'reader': 'simple'},
           'approvals': {}, 'suppliers': sups, 'sections': [s for s in sections if s['rows']]}
    rep = {'sheet': sheet, 'project': doc['meta']['project'], 'suppliers': [s['name'] for s in sups],
           'fees': sum(len(s['rows']) for s in doc['sections']), 'reconciliation': recon, 'leftovers': []}
    return doc, rep
