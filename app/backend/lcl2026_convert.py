"""V157A · Convert 'LCL_Sea_Freight_Year_2026.xlsx' (one supplier comparison per sheet) into
BoilerMech quotation documents (version 59), one quotation per sheet.

Nothing is guessed silently:
  * every fee row keeps its Excel row reference (row.evidence, bid.sourceRef) and the printed total;
  * rate x qty x ex-rate is checked against the printed Excel total for every supplier cell;
  * every supplier's quotation total (fees - discount + SST) is reconciled with the sheet's
    "Total ... Charges (MYR)" / "Total In MYR" figure;
  * every non-empty cell of the sheet is kept in excelSource.cells (value + formula), so the
    quotation in the database still holds the complete original sheet;
  * cells that are not part of the fee table (side notes, alternative quotes, scratch figures)
    are listed in the quotation notes.
Run:  python lcl2026_convert.py <xlsx> <out.json>
"""
import datetime, hashlib, json, re, sys, uuid
import openpyxl
from openpyxl.utils import get_column_letter as L

SOURCE_FILE = 'LCL_Sea_Freight_Year_2026.xlsx'
NS = uuid.UUID('6c7b5f0e-2a7a-4d77-9b66-6c0d1e2f2026')


def norm(v):
    return re.sub(r'[^a-z]', '', str(v or '').lower())


def txt(v):
    if v is None:
        return ''
    if isinstance(v, float):
        return ('%.6f' % v).rstrip('0').rstrip('.')
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.strftime('%d.%m.%Y')
    return str(v).replace('\r', '')


def num(v):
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


def fmt(v):
    if v is None:
        return ''
    r = round(float(v), 6)
    return str(int(r)) if r == int(r) else ('%.6f' % r).rstrip('0').rstrip('.')


def money(v):
    return round(float(v) + 1e-9, 2)


def iso_date(v):
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.strftime('%Y-%m-%d')
    m = re.match(r'^\s*(\d{1,2})[./-](\d{1,2})[./-](\d{4})\s*$', str(v or ''))
    return f'{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}' if m else ''


def stable_id(*parts):
    return str(uuid.uuid5(NS, '|'.join(str(p) for p in parts)))


class Sheet:
    def __init__(self, wsv, wsf):
        self.v, self.f, self.title = wsv, wsf, wsv.title
        self.used = set()          # coordinates represented in the quotation structure

    def val(self, r, c):
        return self.v.cell(r, c).value

    def form(self, r, c):
        x = self.f.cell(r, c).value
        return x if isinstance(x, str) and x.startswith('=') else None

    def use(self, r, c):
        self.used.add(f'{L(c)}{r}')


def find_header(ws):
    for r in range(1, min(ws.max_row, 60) + 1):
        cols = [c for c in range(1, ws.max_column + 1) if norm(ws.cell(r, c).value).startswith('costperuom')]
        if cols:
            return r, cols
    raise ValueError('no "Cost per UOM" header')


SECTION_HEAD = re.compile(r'^\s*(land\s+to\s+land.*|port\s+to\s+port.*|lcl\s+charges?|lcl\s+chargers?|local\s+(lcl\s+)?chargers?|pol\s+local\s+chargers?|pod\s+local\s+chargers?|port\s+chargers?)\s*$', re.I)
CUR = re.compile(r'^\s*(USD|US\$|US|RM|MYR|SGD|EUR)\s*([0-9][0-9,]*(?:\.\d+)?)\s*$', re.I)
REF = re.compile(r'^([A-Z]{1,3})(\d+)$')


def close(a, b, tol=0.011):
    return a is not None and b is not None and abs(a - b) <= tol


def product_terms(formula):
    """'=10*E19*G19' -> ['10', 'E19', 'G19'];  None when the formula is not a plain product."""
    body = formula[1:].replace(' ', '').replace('$', '')
    if not re.fullmatch(r'[A-Z0-9.%]+(\*[A-Z0-9.%]+)*', body):
        return None
    return body.split('*')


def section_kind(label):
    return label


def convert_sheet(wsv, wsf, file_name=SOURCE_FILE, key_prefix=None):
    sh = Sheet(wsv, wsf)
    h, starts = find_header(wsv)
    title = wsv.title
    blocks = []
    for i, s in enumerate(starts):
        e = (starts[i + 1] - 1) if i + 1 < len(starts) else min(wsv.max_column, s + 5)
        cols = {'rate': s}
        for c in range(s + 1, e + 1):
            lab = norm(wsv.cell(h, c).value)
            if lab == 'qty':
                cols['qty'] = c
            elif lab == 'uom':
                cols['uom'] = c
            elif lab.startswith('exrate'):
                cols['fx'] = c
            elif lab.startswith('totalcharges'):
                cols['total'] = c
        cols['end'] = cols.get('total', e)
        name = txt(wsv.cell(h - 1, s).value).strip()
        mode = txt(wsv.cell(h - 2, s).value).strip()
        for c in range(s, cols['end'] + 1):
            for rr in (h - 2, h - 1, h, h + 1):
                if wsv.cell(rr, c).value not in (None, ''):
                    sh.use(rr, c)
        blocks.append({'name': name, 'mode': mode, 'cols': cols, 'id': stable_id(file_name, title, 'supplier', i)})
    first_col = starts[0]
    block_of = {c: k for k, b in enumerate(blocks) for c in range(b['cols']['rate'], b['cols']['end'] + 1)}

    # ── header / meta ────────────────────────────────────────────────────
    meta_vals = {}
    labels = {'from': 'origin', 'to': 'destination', 'term': 'term', 'quantity': 'quantity', 'weight': 'weight',
              'measurement': 'cbm', 'invoicevalue': 'invoiceValue', 'requestby': 'requestedBy'}
    side = []
    for r in range(1, h - 2):
        key = labels.get(norm(wsv.cell(r, 1).value))
        if key:
            sh.use(r, 1)
            if wsv.cell(r, 3).value not in (None, ''):
                sh.use(r, 3)
            parts = []
            for c in range(4, 9):
                v = wsv.cell(r, c).value
                if v not in (None, ''):
                    parts.append(v)
                    sh.use(r, c)
            meta_vals[key] = parts
        for c in range(1, wsv.max_column + 1):
            v = wsv.cell(r, c).value
            if v in (None, '') or f'{L(c)}{r}' in sh.used:
                continue
            side.append((r, c, v))
    project, date, dims, others = '', '', [], []
    for r, c, v in side:
        t = txt(v).strip()
        sh.use(r, c)
        if not t or t == '=':
            continue
        if not date and iso_date(v):
            date = iso_date(v)
        elif re.search(r'\d\s*M\s*[xX]', t):
            dims.append(t)
        elif not project and re.fullmatch(r'((ST|PB|MP)\d{3,5}T?\s*)+', t, re.I):
            project = t
        else:
            others.append(f'{L(c)}{r}: {t}')
    if not project:
        codes = re.findall(r'\b(?:ST|PB|MP)\d{3,5}T?\b', title, re.I)
        project = ' '.join(codes) if codes else title.strip()

    def mtxt(key):
        return ' '.join(txt(x).strip() for x in meta_vals.get(key, []) if txt(x).strip())

    wp, cp = meta_vals.get('weight', []), meta_vals.get('cbm', [])
    weight = fmt(num(wp[0])) if wp and num(wp[0]) is not None else ''
    cbm = fmt(num(cp[0])) if cp and num(cp[0]) is not None else ''
    weight_unit = ' '.join(txt(x) for x in wp[1:]).strip()
    cbm_unit = ' '.join(txt(x) for x in cp[1:] if txt(x).strip() != '=').strip()
    modes = []
    for b in blocks:
        if b['mode'] and b['mode'] not in modes:
            modes.append(b['mode'])
    cargo = []
    if mtxt('quantity'):
        cargo.append(mtxt('quantity'))
    if wp:
        cargo.append((weight or txt(wp[0])) + (' ' + (weight_unit or 'KG')))
    if cp:
        cargo.append((cbm or txt(cp[0])) + (' ' + (cbm_unit or 'CBM')))
    if dims:
        cargo.append('Dimensions: ' + '; '.join(dims))
    if modes:
        cargo.append('Mode: ' + ' / '.join(modes))

    # ── helpers for the table ────────────────────────────────────────────
    def row_label(r):
        out = []
        for c in range(1, first_col):
            t = txt(wsv.cell(r, c).value).strip()
            if t and t != ':':
                out.append((c, t))
        return out

    def label_of(r):
        return ' '.join(t for _, t in row_label(r)).strip()

    def is_allin(r, k):
        c = blocks[k]['cols']
        return any(norm(wsv.cell(r, cc).value) == 'allin' for cc in range(c['rate'], c['end'] + 1))

    total_rows = [r for r in range(h + 2, wsv.max_row + 1) if norm(label_of(r)).startswith('total')]
    last_total = max(total_rows) if total_rows else wsv.max_row

    lump_cells = {}      # (row, block) -> (value, coordinate of the amount)
    for r0 in range(h + 2, last_total + 1):
        for k0 in range(len(blocks)):
            if not is_allin(r0, k0):
                continue
            c0 = blocks[k0]['cols']
            f0 = sh.form(r0, c0['total'])
            v0 = num(wsv.cell(r0, c0['total']).value)
            if not f0 and v0 not in (None, 0.0):
                lump_cells[(r0, k0)] = (v0, (r0, c0['total']))
            elif f0 and REF.match(f0[1:].replace('$', '').strip()):
                m0 = REF.match(f0[1:].replace('$', '').strip())
                rr0, cc0 = int(m0.group(2)), openpyxl.utils.column_index_from_string(m0.group(1))
                if not sh.form(rr0, cc0) and num(wsv.cell(rr0, cc0).value) not in (None, 0.0):
                    lump_cells[(r0, k0)] = (num(wsv.cell(rr0, cc0).value), (rr0, cc0))
    lump_coords = {v[1] for v in lump_cells.values()}

    def bid_for(r, k):
        """One supplier's cells on one row -> ('none'|'text'|'shown'|'bid', payload)."""
        b = blocks[k]
        c = b['cols']
        raw_rate = wsv.cell(r, c['rate']).value
        qty_v = num(wsv.cell(r, c['qty']).value) if 'qty' in c else None
        uom = txt(wsv.cell(r, c['uom']).value).strip() if 'uom' in c else ''
        # V157B: "2 x 20GP" typed in the UOM cell with QTY left blank -> QTY 2, UOM 20GP.
        mu = re.match(r'^\s*(\d{1,5})\s*[xX×*]\s*(\S.*)$', uom)
        if mu and qty_v in (None, 0.0):
            import equipment_text
            qty_v, uom = float(mu.group(1)), equipment_text.normalize_type(mu.group(2))
        fx_v = num(wsv.cell(r, c['fx']).value) if 'fx' in c else None
        tot_v = num(wsv.cell(r, c['total']).value) if 'total' in c else None
        tot_f = sh.form(r, c['total']) if 'total' in c else None
        cur, rate_v = 'RM', None
        if isinstance(raw_rate, str):
            m = CUR.match(raw_rate)
            if m:
                cur = 'USD' if m.group(1).upper().startswith('US') else m.group(1).upper()
                rate_v = float(m.group(2).replace(',', ''))
            elif raw_rate.strip():
                return 'text', raw_rate.strip()
        else:
            rate_v = num(raw_rate)
        if tot_v is None or abs(tot_v) < 1e-9:
            if rate_v not in (None, 0.0):
                return 'shown', {'rate': rate_v, 'qty': qty_v, 'uom': uom, 'cur': cur}
            return 'none', None
        if rate_v is None and tot_f and product_terms(tot_f) is None:
            return 'subtotal', None       # =SUM(...) / =H31+H36 : a running total, not a fee
        ref = f'{title}!{L(c["rate"])}{r}:{L(c["total"])}{r}'
        cands = []
        # 1) the Excel formula itself
        if tot_f:
            terms = product_terms(tot_f)
            if terms:
                consts, rate_t, qty_t, fx_t, ok = [], None, None, None, True
                for t in terms:
                    m = REF.match(t)
                    if m:
                        col = openpyxl.utils.column_index_from_string(m.group(1))
                        row = int(m.group(2))
                        v = num(wsv.cell(row, col).value)
                        if row == r and col == c['rate']:
                            rate_t = rate_v if rate_v is not None else v
                        elif row == r and col == c.get('qty'):
                            qty_t = v
                        elif row == r and col == c.get('fx'):
                            fx_t = v
                        else:
                            ok = False
                    else:
                        consts.append(float(t[:-1]) / 100 if t.endswith('%') else float(t))
                if ok:
                    if rate_t is None and rate_v is not None and any(close(x, rate_v, 1e-9) for x in consts):
                        i = next(i for i, x in enumerate(consts) if close(x, rate_v, 1e-9))
                        rate_t = consts.pop(i)
                    if rate_t is None and consts:
                        rate_t = consts.pop(0)
                    for x in list(consts):
                        if fx_t is None and (cur != 'RM' or (fx_v is not None and close(x, fx_v, 1e-9))) and 1 < x < 10:
                            fx_t = x
                            consts.remove(x)
                    mult = 1.0
                    for x in consts:
                        mult *= x
                    q = (qty_t if qty_t is not None else 1.0) * mult
                    if rate_t is not None:
                        cands.append((rate_t, q, fx_t if fx_t else 1.0, 'formula'))
        # 2) the visible cells
        if rate_v is not None:
            fxx = fx_v if (cur != 'RM' and fx_v) else 1.0
            cands.append((rate_v, qty_v if qty_v not in (None, 0.0) else 1.0, fxx, 'cells'))
        for rate_x, q, fxx, how in cands:
            if close(rate_x * q * fxx, tot_v):
                note = []
                if how == 'formula' and qty_v not in (None,) and not close(q, qty_v, 1e-9):
                    note.append(f'Excel QTY cell shows {fmt(qty_v)}; its total formula {tot_f} uses {fmt(q)}')
                if qty_v in (None, 0.0) and how == 'cells':
                    note.append('QTY blank in Excel (taken as 1)')
                if fx_v not in (None, 0.0, 1.0) and close(fxx, 1.0, 1e-9):
                    note.append(f'Excel Ex Rate cell shows {fmt(fx_v)} (not used by the Excel total)')
                bid = {'rate': (f'{cur} {fmt(rate_x)}' if cur != 'RM' else fmt(rate_x)), 'qty': fmt(q), 'uom': uom or 'UNIT',
                       'fx': fmt(fxx), 'sourceRef': ref, 'sourceTotal': money(tot_v), 'calculatedTotal': money(rate_x * q * fxx)}
                if tot_f:
                    bid['excelFormula'] = tot_f
                if not uom:
                    note.append('UOM blank in Excel')
                if note:
                    bid['note'] = '; '.join(note)
                return 'bid', bid
        # 3) printed total cannot be rebuilt from rate x qty (typed total or a non-product formula)
        if rate_v is not None and not tot_f and cands:
            rate_x, q, fxx, _ = cands[-1]
            if abs(rate_x * q * fxx - tot_v) <= max(1.0, abs(tot_v) * 0.005):
                return 'bid', {'rate': (f'{cur} {fmt(rate_x)}' if cur != 'RM' else fmt(rate_x)), 'qty': fmt(q), 'uom': uom or 'UNIT',
                               'fx': fmt(fxx), 'sourceRef': ref, 'sourceTotal': money(tot_v), 'calculatedTotal': money(rate_x * q * fxx),
                               'note': f'Excel total {fmt(tot_v)} was typed in; rate × QTY = {money(rate_x * q * fxx):.2f}'}
        desc = []
        if rate_v is not None:
            desc.append(f'Excel shows {cur} {fmt(rate_v)}' + (f' × {fmt(qty_v)}' if qty_v is not None else '') + (f' {uom}' if uom else '')
                        + (f' (Ex Rate {fmt(fx_v)})' if fx_v else ''))
        desc.append(f'printed total RM {money(tot_v):,.2f}' + (f' from formula {tot_f}' if tot_f else ''))
        if rate_v is None and not tot_f:
            desc = []          # a plain amount typed in the total column (Fumigation 150, Insurance 300 …)
        return 'bid', {'rate': fmt(tot_v), 'qty': '1', 'uom': uom if (uom and rate_v is None) else 'LUMP SUM', 'fx': '1', 'sourceRef': ref,
                       'sourceTotal': money(tot_v), 'calculatedTotal': money(tot_v), 'lumpSum': True,
                       'excelFormula': tot_f or '', **({'note': '; '.join(desc)} if desc else {})}

    # ── walk the table ───────────────────────────────────────────────────
    sections, current, last_fee = [], None, None
    discounts = [0.0] * len(blocks)
    sst = [None] * len(blocks)
    excel_totals = [None] * len(blocks)
    total_labels, extra_notes = [], []
    supplier_remarks = {}
    row_kind_holder = ['other']
    stage = 'fees'
    POST, MAIN = 'Fumigation / Insurance / other', 'Freight & local charges'

    def new_section(name):
        nonlocal current
        current = {'id': stable_id(file_name, title, 'section', len(sections), name), 'name': name[:100], 'rows': []}
        sections.append(current)

    def new_fee(r, name, detail_lines=()):
        nonlocal last_fee
        if current is None:
            new_section(MAIN if stage == 'fees' else POST)
        lines = [x.strip() for x in str(name).split('\n')]
        nm = lines[0] or name
        details = [x for x in lines[1:] + list(detail_lines) if x]
        row = {'id': stable_id(file_name, title, 'row', r), 'name': nm[:300], 'description': '\n'.join([nm] + details)[:2000],
               'explanation': '\n'.join(details)[:2000], 'tonnage': '', 'lengthFt': '', 'container': '', 'measurement': '',
               'evidence': f'{file_name} · sheet “{title}” · row {r}', 'extraDetails': {'excelRow': r}, 'images': [], 'bids': {}}
        current['rows'].append(row)
        last_fee = row
        return row

    def add_detail(row, line):
        row['explanation'] = '\n'.join(x for x in [row['explanation'], line] if x)[:2000]
        row['description'] = (row['name'] + ('\n' + row['explanation'] if row['explanation'] else ''))[:2000]

    def use_block(r, k):
        c = blocks[k]['cols']
        for cc in range(c['rate'], c['end'] + 1):
            if wsv.cell(r, cc).value not in (None, ''):
                sh.use(r, cc)

    def remarks_to(r, row):
        # Text written inside a supplier's columns on this row ("(exclude unloading at site)") belongs to that supplier.
        for c0 in sorted(block_of):
            v = wsv.cell(r, c0).value
            if isinstance(v, str) and re.search(r'[A-Za-z0-9]', v) and f'{L(c0)}{r}' not in sh.used and norm(v) != 'allin' and not CUR.match(v):
                k = block_of[c0]
                if c0 in (blocks[k]['cols'].get('uom'),):
                    continue
                slot = row['bids'].setdefault(blocks[k]['id'], {})
                if v.strip() not in slot.get('remark', ''):
                    slot['remark'] = (slot.get('remark', '') + ' ' + v.strip()).strip()
                add_detail(row, f'{blocks[k]["name"]}: {v.strip()}')
                sh.use(r, c0)

    def keep_placeholders(r, row):
        # QTY / UOM typed for a supplier that left the rate empty: kept on the "not applicable" cell.
        for k, b in enumerate(blocks):
            if b['id'] in row['bids'] and row['bids'][b['id']].get('rate'):
                continue
            c = b['cols']
            q = num(wsv.cell(r, c['qty']).value) if 'qty' in c else None
            u = txt(wsv.cell(r, c['uom']).value).strip() if 'uom' in c else ''
            fxp = num(wsv.cell(r, c['fx']).value) if 'fx' in c else None
            if fxp not in (None, 0.0, 1.0) and not sh.form(r, c['fx']):
                row['bids'].setdefault(b['id'], {})['fxPlaceholder'] = fmt(fxp)
                sh.use(r, c['fx'])
            if u or q not in (None, 0.0):
                slot = row['bids'].setdefault(b['id'], {})
                if u:
                    slot['uomPlaceholder'] = u
                    sh.use(r, c['uom'])
                if q not in (None, 0.0):
                    slot['qtyPlaceholder'] = fmt(q)
                    sh.use(r, c['qty'])

    for r in range(h + 2, last_total + 1):
        lab = row_label(r)
        label = ' '.join(t for _, t in lab).strip()
        ln = norm(label)
        allin = [k for k in range(len(blocks)) if is_allin(r, k)]
        for k in allin:
            c = blocks[k]['cols']
            for cc in range(c['rate'], c['end'] + 1):
                if norm(wsv.cell(r, cc).value) == 'allin':
                    sh.use(r, cc)
            if wsv.cell(r, c['total']).value not in (None, ''):
                sh.use(r, c['total'])
            lump = lump_cells.get((r, k))
            if lump:
                v = lump[0]
                sh.use(*lump[1])
                lump_ref = f'{L(lump[1][1])}{lump[1][0]}'
                if current is None:
                    new_section(MAIN)
                target = sections[0]
                row = next((x for x in target['rows'] if x['name'] == 'ALL IN (lump sum)'), None)
                if row is None:
                    sv_cur, sv_last = current, last_fee
                    current = target
                    row = new_fee(r, 'ALL IN (lump sum)', ['Supplier quoted one all-in amount instead of the itemised lines.'])
                    current, last_fee = sv_cur, sv_last
                row['bids'][blocks[k]['id']] = {'rate': fmt(v), 'qty': '1', 'uom': 'ALL IN', 'fx': '1', 'lumpSum': True,
                                                'sourceRef': f'{title}!{lump_ref}', 'sourceTotal': money(v), 'calculatedTotal': money(v)}
        live = [k for k in range(len(blocks)) if k not in allin]
        if re.search(r'\bSST\b', label, re.I):
            stage = 'after-sst'
            for c0, _ in lab:
                sh.use(r, c0)
            for k in live:
                c = blocks[k]['cols']
                base = num(wsv.cell(r, c['rate']).value)
                amt = pct = None
                for rr in (r, r + 1):
                    if rr != r and label_of(rr):
                        break
                    if (rr, c['total']) in lump_coords:
                        continue
                    f = sh.form(rr, c['total'])
                    v = num(wsv.cell(rr, c['total']).value)
                    if f and re.search(r'%|\*\s*0?\.\d', f) and not f.upper().startswith('=SUM'):
                        amt = v
                        m = re.search(r'(\d+(?:\.\d+)?)\s*%', f)
                        m2 = re.search(r'\*\s*(0?\.\d+)', f)
                        pct = float(m.group(1)) if m else (round(float(m2.group(1)) * 100, 4) if m2 else None)
                        sh.use(rr, c['total'])
                        break
                    if rr == r and v is not None and not f:
                        amt = v
                        sh.use(rr, c['total'])
                        break
                if base is not None:
                    sh.use(r, c['rate'])
                if amt is not None or base not in (None, 0.0):
                    sst[k] = {'base': base, 'amount': amt or 0.0, 'percent': pct}
            continue
        if not ln.startswith('total') and label and r - 1 >= h and norm(label_of(r - 1)).startswith('total') and not any(
                wsv.cell(r, cc).value not in (None, '') for cc in block_of):
            for c0, _ in lab:
                sh.use(r, c0)
            if total_labels:
                total_labels[-1] = total_labels[-1] + ' ' + label
            continue
        if ln.startswith('total'):
            for c0, _ in lab:
                sh.use(r, c0)
            for k in range(len(blocks)):
                v = num(wsv.cell(r, blocks[k]['cols']['total']).value)
                if v is not None:
                    sh.use(r, blocks[k]['cols']['total'])
                    if r == last_total or excel_totals[k] is None:
                        excel_totals[k] = money(v)
            total_labels.append(label)
            if r != last_total:
                stage = 'after-sst'
            continue
        if ln.startswith('discount'):
            for c0, _ in lab:
                sh.use(r, c0)
            for k in live:
                kind, bd = bid_for(r, k)
                if kind == 'bid':
                    v = num(bd['rate'].split()[-1]) * (num(bd['qty']) or 1) * (num(bd['fx']) or 1)
                    discounts[k] += abs(v)
                    use_block(r, k)
            continue
        results = {k: bid_for(r, k) for k in live}
        prev_kind, row_kind = row_kind_holder[0], ('subtotal' if any(v[0] == 'subtotal' for v in results.values()) else 'other')
        row_kind_holder[0] = row_kind
        priced = {k: v for k, v in results.items() if v[0] == 'bid'}
        texts = {k: v for k, v in results.items() if v[0] == 'text'}
        shown = {k: v for k, v in results.items() if v[0] == 'shown'}
        if not label:
            if priced and stage == 'fees':
                row = new_fee(r, f'(Fee without a description · Excel row {r})')
                for k, (_, bd) in priced.items():
                    row['bids'][blocks[k]['id']] = bd
                    use_block(r, k)
            elif texts and last_fee is not None and not priced:
                for k, (_, t) in texts.items():
                    last_fee['bids'].setdefault(blocks[k]['id'], {}).setdefault('remark', t)
                    add_detail(last_fee, f'{blocks[k]["name"]}: {t}')
                    sh.use(r, blocks[k]['cols']['rate'])
            # remarks written in the total column ("(exclude unloading at site)")
            for c0 in range(first_col, wsv.max_column + 1):
                v = wsv.cell(r, c0).value
                if isinstance(v, str) and v.strip() and c0 in block_of and f'{L(c0)}{r}' not in sh.used and last_fee is not None and norm(v) != 'allin' \
                        and c0 != blocks[block_of[c0]]['cols'].get('uom') and not CUR.match(v):
                    k = block_of[c0]
                    if not re.search(r'[A-Za-z0-9]', v):
                        sh.use(r, c0)
                        continue
                    if stage != 'fees' or prev_kind == 'subtotal':
                        supplier_remarks.setdefault(blocks[k]['name'], []).append(v.strip())
                        sh.use(r, c0)
                        continue
                    target = last_fee
                    if re.search(r'unloading|site', v, re.I) and not re.search(r'transport|truck|delivery|lorry|trip', last_fee['name'], re.I):
                        hit = next((x for sec0 in reversed(sections) for x in reversed(sec0['rows'])
                                    if re.search(r'transport|truck|delivery|lorry', x['name'], re.I)), None)
                        if hit is None:
                            supplier_remarks.setdefault(blocks[k]['name'], []).append(v.strip())
                            sh.use(r, c0)
                            continue
                        target = hit
                    target['bids'].setdefault(blocks[k]['id'], {}).setdefault('remark', v.strip())
                    add_detail(target, f'{blocks[k]["name"]}: {v.strip()}')
                    sh.use(r, c0)
            continue
        for c0, _ in lab:
            sh.use(r, c0)
        if not priced and not texts and not shown:
            prev = last_fee['name'] if last_fee else ''
            cont = last_fee is not None and current is not None and current['rows'] and current['rows'][-1] is last_fee and (
                label.startswith(('(', '-', '•', '*', '–')) or label[:1].islower() or prev.rstrip().endswith(('-', ',', '&', '/'))
                or re.match(r'^(HS Code|subject|exclude|include|inclusive|excl\b|incl\b)', label, re.I)
                or (re.match(r'^(Transportation|Transport|Delivery|Pick\s*up)\s+(to|from)\b', prev, re.I) and label[:1].isupper() and len(label) <= 32
                    and re.search(r'[a-z]', label) and not re.search(r'charge|surcharge|fee|freight|clearance|handling|port\b|land|lcl|local|factor|recovery', label, re.I)))
            if cont:
                joins = (label[:1].islower() and len(label) <= 20 and re.fullmatch(r'[A-Za-z ]+', label)) or prev.rstrip().endswith(('-', ',')) or (re.match(r'^(Transportation|Transport|Delivery|Pick\s*up)\s+(to|from)\b', prev, re.I)
                                                       and not label.startswith(('(', '-', '•', '*', '–'))
                                                       and not re.match(r'^(HS Code|subject|exclude|include|inclusive)', label, re.I))
                if joins:
                    last_fee['name'] = (prev.rstrip() + ('' if prev.rstrip().endswith('-') else ' ') + label).strip()[:300]
                    remarks_to(r, last_fee)
                    last_fee['description'] = (last_fee['name'] + ('\n' + last_fee['explanation'] if last_fee['explanation'] else ''))[:2000]
                    last_fee['extraDetails'].setdefault('nameContinuesOnRows', []).append(r)
                else:
                    add_detail(last_fee, label)
                    last_fee['extraDetails'].setdefault('detailRows', []).append(r)
                    remarks_to(r, last_fee)
            elif stage == 'fees' and (SECTION_HEAD.match(label) or not any(wsv.cell(r, cc).value not in (None, '') for cc in block_of)):
                new_section(label)
                if last_fee is not None:
                    remarks_to(r, last_fee)
            elif stage == 'fees':
                row = new_fee(r, '\n'.join(t for _, t in lab), ['Not quoted by any supplier in the Excel sheet.'])
                keep_placeholders(r, row)
                remarks_to(r, row)
            else:
                if current is None or current['name'] != POST:
                    new_section(POST)
                new_fee(r, label, ['Not quoted in the Excel sheet.'])
            continue
        if stage != 'fees' and (current is None or current['name'] != POST):
            new_section(POST)
        row = new_fee(r, '\n'.join(t for _, t in lab))
        for k, (_, bd) in priced.items():
            row['bids'][blocks[k]['id']] = bd
            use_block(r, k)
            if bd.get('note'):
                add_detail(row, f'{blocks[k]["name"]}: {bd["note"]}')
        keep_placeholders(r, row)
        for k, (_, t) in texts.items():
            row['bids'].setdefault(blocks[k]['id'], {})['remark'] = t
            add_detail(row, f'{blocks[k]["name"]}: {t}')
            use_block(r, k)
        remarks_to(r, row)
        for k, (_, info) in shown.items():
            msg = f'{blocks[k]["name"]}: {info["cur"] + " " if info["cur"] != "RM" else ""}{fmt(info["rate"])}' + \
                  (f' × {fmt(info["qty"])}' if info['qty'] is not None else '') + (f' {info["uom"]}' if info['uom'] else '') + ' (shown in Excel, not added to its total)'
            row['bids'].setdefault(blocks[k]['id'], {})['shownOnly'] = {'rate': fmt(info['rate']), 'qty': fmt(info['qty']), 'uom': info['uom'], 'currency': info['cur']}
            add_detail(row, msg)
            use_block(r, k)
        for c0 in range(first_col, wsv.max_column + 1):
            v = wsv.cell(r, c0).value
            if c0 not in block_of and isinstance(v, str) and v.strip() and f'{L(c0)}{r}' not in sh.used:
                add_detail(row, v.strip())
                sh.use(r, c0)

    # Empty supplier cells on a fee line = not charged by that supplier in Excel.
    for sec in sections:
        for row in sec['rows']:
            for b in blocks:
                bd = row['bids'].get(b['id'])
                if bd is None or not bd.get('rate'):
                    keep = {k: v for k, v in (bd or {}).items() if k in ('remark', 'shownOnly', 'uomPlaceholder', 'qtyPlaceholder', 'fxPlaceholder')}
                    row['bids'][b['id']] = {'rate': '', 'qty': '', 'uom': '', 'fx': '1', 'notApplicable': True, **keep}

    # ── ALL IN suppliers: did Excel total the ALL IN amount instead of the itemised lines? ──
    lump_suppliers = {k for (_, k) in lump_cells}
    allin_note = {}
    for k in lump_suppliers:
        b = blocks[k]
        full = lump_only = 0.0
        for sec in sections:
            for row in sec['rows']:
                bd = row['bids'].get(b['id']) or {}
                if bd.get('notApplicable') or not bd.get('rate'):
                    continue
                v = num(str(bd['rate']).split()[-1]) * (num(bd['qty']) or 0) * (num(bd['fx']) or 1)
                full += v
                if sec['name'] == POST or row['name'] == 'ALL IN (lump sum)':
                    lump_only += v
        target = excel_totals[k]
        sst_amt = (sst[k] or {}).get('amount') or 0.0
        if target is not None and not close(money(full - discounts[k] + sst_amt), target, 0.02) and close(money(lump_only - discounts[k]), target, 0.02):
            for sec in sections:
                if sec['name'] == POST:
                    continue
                for row in sec['rows']:
                    bd = row['bids'].get(b['id'])
                    if not bd or bd.get('notApplicable') or row['name'] == 'ALL IN (lump sum)':
                        continue
                    row['bids'][b['id']] = {'rate': '', 'qty': '', 'uom': '', 'fx': '1', 'notApplicable': True,
                                            'shownOnly': {'rate': bd['rate'], 'qty': bd['qty'], 'uom': bd['uom'], 'fx': bd['fx']},
                                            'remark': 'Itemised in Excel; the supplier ALL IN amount is used instead'}
                    fx_txt = f' × ex rate {bd["fx"]}' if str(bd.get('fx') or '1') not in ('1', '') else ''
                    tot_txt = f' = RM {bd["sourceTotal"]:,.2f}' if isinstance(bd.get('sourceTotal'), (int, float)) else ''
                    add_detail(row, f'{b["name"]}: {bd["rate"]} × {bd["qty"]} {bd["uom"]}{fx_txt}{tot_txt} itemised in Excel (not totalled — ALL IN used)')
            if sst_amt:
                allin_note[k] = f'{b["name"]}: Excel SST {money(sst_amt):,.2f} on the itemised lines is not part of the ALL IN total'
                sst[k] = {'base': (sst[k] or {}).get('base'), 'amount': 0.0, 'percent': (sst[k] or {}).get('percent'), 'excelAmount': sst_amt}

    # ── reconcile with the Excel totals ─────────────────────────────────
    suppliers, recon = [], []
    import equipment_text
    # V157B: QTY + equipment per supplier ("2 x 20GP" in the header, or 1 x LCL (1 case)).
    plans = equipment_text.supplier_plans(wsv, h, [(b['cols']['rate'], b['cols']['end']) for b in blocks], [b['mode'] for b in blocks])
    for k, b in enumerate(blocks):
        sub = 0.0
        for sec in sections:
            for row in sec['rows']:
                bd = row['bids'][b['id']]
                if bd.get('notApplicable'):
                    continue
                rv = num(str(bd['rate']).split()[-1])
                sub += rv * (num(bd['qty']) or 0) * (num(bd['fx']) or 1)
        st = sst[k] or {}
        sst_amt = st.get('amount') or 0.0
        gross = money(max(0.0, sub - discounts[k]) + sst_amt)   # same as the app: full precision, rounded once
        target = excel_totals[k]
        recon.append({'supplier': b['name'], 'fees': money(sub), 'discount': money(discounts[k]), 'sst': money(sst_amt),
                      'quotationTotal': gross, 'excelTotal': target, 'difference': None if target is None else money(gross - target),
                      'match': target is None or abs(gross - target) < 0.005})
        sp = {'id': b['id'], 'name': b['name'], 'tax': '0', 'discount': fmt(round(discounts[k], 2)) if discounts[k] else '0',
              'sstAmount': fmt(sst_amt), 'equipmentPlan': plans[k]}
        if st.get('base') is not None:
            sp['sstCalcBase'] = fmt(round(st['base'], 2))
        if st.get('percent'):
            sp['sstPercent'] = fmt(st['percent'])
        suppliers.append(sp)

    # ── everything else on the sheet ─────────────────────────────────────
    all_cells, leftovers = {}, []
    sub_rows = set()
    for row_cells in wsv.iter_rows():
        for cell in row_cells:
            if cell.value in (None, ''):
                continue
            f = sh.form(cell.row, cell.column)
            all_cells[cell.coordinate] = {'v': cell.value if isinstance(cell.value, (int, float, str)) else txt(cell.value), **({'f': f} if f else {})}
            if cell.coordinate in sh.used or cell.row <= h + 1:
                continue
            v = cell.value
            if isinstance(v, str):
                if not v.strip() or v.strip() in ('`', ':', '='):
                    continue
            else:
                n = num(v)
                if n is None or abs(n) < 1e-9:
                    continue
                if cell.row <= last_total and cell.column in block_of:
                    k = block_of[cell.column]
                    c = blocks[k]['cols']
                    if f and re.match(r'^=\s*(SUM\(|[A-Z]{1,3}\d+\s*(\+|$))', f.replace('$', '')):
                        sub_rows.add(cell.row)
                        continue          # sub-totals: checked through the reconciliation
                    if cell.column in (c.get('qty'), c.get('fx')):
                        continue          # QTY / Ex Rate placeholders on lines the supplier did not price
            if isinstance(v, str) and cell.row <= last_total and cell.column in block_of and cell.column == blocks[block_of[cell.column]]['cols'].get('uom') and not label_of(cell.row):
                continue                  # UOM placeholder on an empty, unlabelled template row
            leftovers.append(f'{cell.coordinate}: {txt(v).strip()}' + (f' (formula {f})' if f else ''))
    notes = [f'Imported from {file_name} · sheet “{title}”.']
    if mtxt('invoiceValue'):
        notes.append('Invoice Value: ' + mtxt('invoiceValue'))
    if others:
        notes.append('Header notes: ' + '; '.join(others))
    if total_labels:
        notes.append('Excel total line: ' + ' / '.join(total_labels))
    notes.append('Excel totals (MYR): ' + '; '.join(f'{x["supplier"]} {x["excelTotal"]:,.2f}' for x in recon if x['excelTotal'] is not None))
    if allin_note:
        notes.append('ALL IN: ' + '; '.join(allin_note.values()))
    if supplier_remarks:
        notes.append('Remarks under the supplier totals: ' + '; '.join(f'{k}: {" ".join(dict.fromkeys(v))}' for k, v in supplier_remarks.items()))
    diffs = [x for x in recon if not x['match']]
    if diffs:
        notes.append('Check: ' + '; '.join(f'{x["supplier"]} line items add up to {x["quotationTotal"]:,.2f} but the Excel total shows {x["excelTotal"]:,.2f}' for x in diffs))
    footer = [x for x in leftovers if int(re.match(r'[A-Z]+(\d+)', x).group(1)) > last_total]
    inner = [x for x in leftovers if x not in footer]
    def by_row(items):
        rows = {}
        for x in items:
            m = re.match(r'([A-Z]+)(\d+): (.*)', x, re.S)
            rows.setdefault(int(m.group(2)), []).append(f'{m.group(1)}{m.group(2)} {m.group(3)}')
        return ' | '.join(f'row {r}: ' + ' · '.join(v) for r, v in rows.items())
    if footer:
        notes.append('Notes below the table (as written in Excel): ' + by_row(footer))
    if inner:
        notes.append('Other cells in the table (as written in Excel): ' + by_row(inner))
    empty = [s['name'] for s in sections if not s['rows']]
    if empty:
        notes.append('Section headings without fee lines: ' + '; '.join(empty))
    show_fx = any(str(bd.get('fx', '1')) not in ('1', '') for sec in sections for row in sec['rows'] for bd in row['bids'].values() if not bd.get('notApplicable'))
    doc = {
        'id': stable_id(file_name, title, 'quotation'), 'version': 59, 'status': 'Preparing', 'managementDecision': {'status': 'Preparing'},
        'meta': {'project': project, 'customer': '', 'origin': mtxt('origin'), 'destination': mtxt('destination'), 'term': mtxt('term'),
                 'requestedBy': mtxt('requestedBy'), 'date': date, 'cbm': cbm, 'weight': weight, 'cargo': ' · '.join(cargo),
                 'preparedBy': '', 'managerName': '', 'managerEmail': '', 'cooEmail': '', 'notes': '\n'.join(notes), 'showFx': show_fx,
                 'sourceImportKey': f'{key_prefix or source_key_prefix(file_name)}{title}', 'lineRounding': 'excel'},
        # Kept outside meta so the quotation library list stays light.
        'excelSource': {'file': file_name, 'sheet': title, 'headerRow': h, 'cells': all_cells, 'reconciliation': recon},
        'approvals': {}, 'suppliers': suppliers, 'sections': [s for s in sections if s['rows']],
    }
    return doc, {'sheet': title, 'project': project, 'suppliers': [b['name'] for b in blocks], 'fees': sum(len(s['rows']) for s in doc['sections']),
                 'reconciliation': recon, 'leftovers': leftovers}


def source_key_prefix(file_name):
    """'LCL2026:' for the 2026 LCL workbook (V157A import); 'XLSX:<file>:' for any other workbook."""
    return 'LCL2026:' if file_name == SOURCE_FILE else f'XLSX:{file_name}:'


def convert_bytes(raw, file_name=SOURCE_FILE):
    """Every sheet -> one quotation. A sheet that does not follow the comparison layout is
    reported with its reason instead of stopping the whole workbook."""
    import io
    wbv = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
    wbf = openpyxl.load_workbook(io.BytesIO(raw))
    docs, report = [], []
    import quotation_own_export as own
    for wsv in wbv.worksheets:
        try:                                     # 1D21: the comparison this app exported itself
            mine = own.read(wsv, wbf[wsv.title], file_name)
        except Exception as exc:  # noqa: BLE001 - reported per sheet
            report.append({'sheet': wsv.title, 'error': str(exc)[:200] or type(exc).__name__})
            continue
        if mine:
            docs.append(mine[0])
            report.append(mine[1])
            continue
        try:
            d, rep = convert_sheet(wsv, wbf[wsv.title], file_name)
        except Exception as exc:  # noqa: BLE001 - reported per sheet
            d, rep = None, {'sheet': wsv.title, 'error': str(exc)[:200] or type(exc).__name__}
        # V157B: FCL-style sheets (SST row + unlabeled total, "2 x 20GP" equipment) are read by the
        # simple comparison reader when it matches more supplier totals with the Excel totals.
        alt = _simple_reader(wsv, file_name)
        def score(r):
            return sum(1 for x in (r or {}).get('reconciliation', []) if x.get('excelTotal') is not None and x.get('match'))
        if alt and (d is None or score(alt[1]) > score(rep)):
            d, rep = alt
        if d is None:
            report.append(rep)
            continue
        docs.append(d)
        report.append(rep)
    return {'schema': 'boilermech-lcl2026-quotations-v1', 'sourceFile': file_name, 'sha256': hashlib.sha256(raw).hexdigest(),
            'sheetCount': len(docs), 'documents': docs, 'report': report}


def _simple_reader(ws, file_name):
    try:
        import quotation_excel_import as qx
        h, starts = qx._find_header(ws)
        if not h:
            return None
        parsed = qx._parse_sheet(ws, h, starts)
        if not parsed['sections'] or len(parsed['suppliers']) < 2:
            return None
        return qx.to_document(parsed, file_name, ws, source_key_prefix(file_name))
    except Exception:  # noqa: BLE001
        return None


def convert(path, file_name=SOURCE_FILE):
    with open(path, 'rb') as fh:
        return convert_bytes(fh.read(), file_name)


if __name__ == '__main__':
    out = convert(sys.argv[1])
    with open(sys.argv[2], 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    ok = [r for r in out['report'] if 'error' not in r]
    bad = [r for r in ok if not all(x['match'] for x in r['reconciliation'])]
    print(f"{out['sheetCount']} sheets · {sum(r['fees'] for r in ok)} fee lines · {len(bad)} sheets with unreconciled totals"
          + ''.join(f"\n  skipped {r['sheet']}: {r['error']}" for r in out['report'] if 'error' in r))
