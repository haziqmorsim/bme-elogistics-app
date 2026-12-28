"""V156A · Reuse past quotations as templates.

Builds a light index of saved quotations so a user can find a previous quotation
with the same equipment (40HC, 20GP DG, conventional vessel / barge …) and the same
suppliers, then start a new quotation from its fee structure.  Read-only: nothing
here changes a stored quotation.  Summaries are cached per (id, updated_at) so the
remote database only ships payloads that changed since the last call.
"""
import json, re, threading
from collections import Counter

import quotation_board

_CACHE = {}
_LOCK = threading.Lock()

# ── equipment / transport mode tags ─────────────────────────────────────────
_CONTAINER = re.compile(
    r"(?<![\dA-Z])(20|40|45)\s*(?:'|’|FT\.?|FOOT|FEET)?\s*(?:'|’)?\s*"
    r"(GP|DV|DC|HC|HQ|OT|FR|RF|RH|TK|DG)\s*(?:[-/ ]?\s*(DG|HAZ|IMO))?(?![A-Z])", re.I)
_TYPE = {'GP': 'GP', 'DV': 'GP', 'DC': 'GP', 'HC': 'HC', 'HQ': 'HC', 'OT': 'OT', 'FR': 'FR',
         'RF': 'RF', 'RH': 'RF', 'TK': 'TK'}
_MODES = [
    ('Conventional vessel / barge', re.compile(r'\b(CONVENTIONAL|BREAK\s*-?\s*BULK|BARGE|LANDING\s+CRAFT|TONGKANG)\b', re.I)),
    ('LCL', re.compile(r'\bLCL\b', re.I)),
    ('Low loader', re.compile(r'\b(LOW\s*-?\s*(LOADER|BED)|LOWBED|LOWLOADER)\b', re.I)),
    ('Air freight', re.compile(r'\b(AIR\s*FREIGHT|AIRFREIGHT|AWB)\b', re.I)),
    ('Courier', re.compile(r'\bCOURIER\b', re.I)),
]
_LORRY = re.compile(r'\b(LORRY|TRUCK|PRIME\s*MOVER|\d{1,2}\s*T\s+\d{2}\s*FT)\b', re.I)


def equipment_tags(text):
    """Normalised container / mode tags found in free text: {'40HC', '20GP DG', 'LCL', ...}."""
    text = str(text or '')
    tags = set()
    for size, kind, dg in _CONTAINER.findall(text):
        kind = kind.upper()
        if kind == 'DG':
            tags.add(f'{size}GP DG')
        else:
            tags.add(f'{size}{_TYPE[kind]}' + (' DG' if dg else ''))
    for tag, rx in _MODES:
        if rx.search(text):
            tags.add(tag)
    return tags


def tag_sort_key(tag):
    m = re.match(r'(\d+)([A-Z]+)( DG)?$', tag)
    if m:
        return (0, int(m.group(1)), ['GP', 'HC', 'OT', 'FR', 'RF', 'TK'].index(m.group(2)) if m.group(2) in ('GP', 'HC', 'OT', 'FR', 'RF', 'TK') else 9, bool(m.group(3)), tag)
    return (1, 0, 0, False, tag)


# ── supplier names ──────────────────────────────────────────────────────────
_SUFFIX = re.compile(r'\b(SDN\.?\s*BHD\.?|BHD|S/?B|PTE\.?|LTD\.?|LIMITED|CO\.?|COMPANY|CORP(ORATION)?|INC\.?|\(M\)|MALAYSIA|GROUP|ENTERPRISES?)\b', re.I)


def _words(name):
    return re.findall(r'[A-Z0-9&]+', _SUFFIX.sub(' ', str(name or '').upper()))


def supplier_acronym(name):
    w = [x for x in _words(name) if x not in ('&', 'AND', 'OF', 'THE')]
    return ''.join(x[0] for x in w) if len(w) >= 2 else ''


def supplier_key(name):
    """Short, stable key so 'CNC', 'CNC Freight Services Sdn Bhd' and 'cnc' group together."""
    s = _SUFFIX.sub(' ', str(name or '').upper())
    words = re.findall(r'[A-Z0-9&]+', s)
    if not words:
        return ''
    return words[0] if len(words[0]) >= 2 or len(words) == 1 else words[0] + words[1]


def _plan_text(plan):
    out = []
    for item in plan or []:
        if not isinstance(item, dict):
            continue
        t = str(item.get('type', '')).strip()
        q = str(item.get('qty', '')).strip()
        if t:
            out.append(f'{q}×{t}' if q else t)
    return ', '.join(out)


SUMMARY_VERSION = '1c65'   # (1C83: services joined the skeleton — no rebuild needed: only jobs saved since have them) · bump when summarize() changes, so the stored summaries are made again (1C69's validFrom needs no rebuild: a job gets it when it is saved)


_RATE = re.compile(r'^(?:(RM|MYR|US|USD|SGD|EUR)\s*)?(\d+(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s*(?:/|per)\s*[A-Za-z][A-Za-z0-9 -]{0,20})?$', re.I)


def _num(v):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and f not in (float('inf'), float('-inf')) else None


def _r2(x):
    import decimal
    return float(decimal.Decimal(repr(x)).quantize(decimal.Decimal('0.01'), rounding=decimal.ROUND_HALF_UP))


def _line(b, exact=False):
    """The worksheet's price() — rate × qty × FX, or None when the line is not complete (mirrors quotation_workbench.js)."""
    if not isinstance(b, dict) or b.get('notApplicable'):
        return None
    m = _RATE.match(str(b.get('rate') if b.get('rate') is not None else '').strip())
    qty, fx = _num(b.get('qty')), _num(b.get('fx') if str(b.get('fx') or '').strip() else '1')
    if not m or qty is None or fx is None or qty <= 0 or fx <= 0 or not str(b.get('uom') or '').strip():
        return None
    value = float(m.group(2).replace(',', ''))
    cur = 'USD' if (m.group(1) or '').upper() in ('US', 'USD') else (m.group(1) or 'MYR').upper()
    if cur not in ('MYR', 'RM') and not fx > 1:
        return None
    return value * qty * fx if exact else _r2(value * qty * fx)


def doc_totals(doc):
    """1C65: each supplier's NET / SST / GROSS like the worksheet's tot(); the worksheet's own figures (doc['totals'],
    saved with the quotation since 1C65) are used when they are there."""
    saved = doc.get('totals') if isinstance(doc.get('totals'), dict) else None
    if saved and isinstance(saved.get('suppliers'), list):
        return {'suppliers': [{k: x.get(k) for k in ('id', 'name', 'gross', 'net', 'priced', 'na', 'total', 'complete')}
                              for x in saved['suppliers'] if isinstance(x, dict)][:6], 'by': 'worksheet'}
    exact = (doc.get('meta') or {}).get('lineRounding') == 'excel'
    sections = [s for s in (doc.get('sections') or []) if isinstance(s, dict)]
    rows = [r for s in sections for r in (s.get('rows') or []) if isinstance(r, dict)]
    out = []
    for i, s in enumerate([s for s in (doc.get('suppliers') or []) if isinstance(s, dict)][:6]):
        sid = s.get('id')
        sub = 0.0
        priced = na = missing = 0
        for r in rows:
            b = (r.get('bids') or {}).get(sid)
            if isinstance(b, dict) and b.get('notApplicable'):
                na += 1
                continue
            p = _line(b, exact)
            if p is None:
                missing += 1
            else:
                sub += p
                priced += 1
        if not exact:
            sub = _r2(sub)
        disc, tax = _num(s.get('discount')) or 0, _num(s.get('tax')) or 0
        net_exact = max(0.0, sub - disc)
        net = _r2(net_exact)
        basis = str(s.get('taxBasis') or 'subtotal')
        valid = True
        if basis.startswith('section:'):
            sec = next((x for x in sections if x.get('id') == basis[8:]), None)
            amounts = [_line((r.get('bids') or {}).get(sid), exact) for r in (sec or {}).get('rows') or [] if not ((r.get('bids') or {}).get(sid) or {}).get('notApplicable')]
            base = _r2(sum(a for a in amounts if a is not None)) if sec else 0
            valid = bool(sec) and all(a is not None for a in amounts)
        else:
            base = net if basis == 'net' else _r2(sub)
        manual = s.get('sstAmount') is not None and str(s.get('sstAmount')).strip() != ''
        sst_exact = max(0.0, _num(s.get('sstAmount')) or 0) if manual else base * tax / 100
        gross = _r2(net_exact + sst_exact) if exact else _r2(net + _r2(sst_exact))
        out.append({'id': sid, 'name': str(s.get('name') or '').strip() or 'Supplier %d' % (i + 1), 'gross': gross, 'net': net,
                    'priced': priced, 'na': na, 'total': len(rows), 'complete': missing == 0 and priced > 0 and (manual or valid)})
    return {'suppliers': out, 'by': 'server'}


def summarize(doc_id, updated_at, doc):
    meta = doc.get('meta') or {}
    suppliers = [s for s in (doc.get('suppliers') or []) if isinstance(s, dict)]
    sections = [s for s in (doc.get('sections') or []) if isinstance(s, dict)]
    rows = [r for s in sections for r in (s.get('rows') or []) if isinstance(r, dict)]
    text_parts = [meta.get('cargo', ''), meta.get('notes', ''), meta.get('term', '')]
    for s in suppliers:
        text_parts.append(_plan_text(s.get('equipmentPlan')))
    lorry = False
    for r in rows:
        text_parts += [r.get('name', ''), r.get('container', '')]
        if r.get('tonnage') or r.get('lengthFt'):
            lorry = True
        for b in (r.get('bids') or {}).values():
            if isinstance(b, dict):
                text_parts.append(b.get('uom', ''))
    blob = '\n'.join(str(x or '') for x in text_parts)
    tags = equipment_tags(blob)
    if re.search(r'\bMode:\s*(Truck|Lorry)', str(meta.get('cargo') or ''), re.I):
        lorry = True
    # 1C37: the vehicles themselves ("20T 40ft", "50T crane", "35T low loader"), not a generic "Lorry / truck"
    vehicles = set()
    try:
        import trip_requests
        parts = re.split(r'[·,;/]|\band\b', str(meta.get('lorry') or ''))
        parts += [' '.join(str(r.get(k) or '') for k in ('tonnage', 'lengthFt', 'container')) for r in rows if r.get('tonnage') or r.get('lengthFt')]
        # the fee rows and the suppliers' equipment plans say it too ("Transportation 20T 40ft", "1 x 35T low loader")
        parts += [str(r.get('name') or '') for r in rows if re.search(r'transport|lorry|truck|trailer|haulage|crane|low\s*loader|prime\s*mover|forklift', str(r.get('name') or ''), re.I)]
        parts += [_plan_text(s.get('equipmentPlan')) for s in suppliers]
        for part in parts:
            v = trip_requests.lorry(re.sub(r'[×x]\s*\d+\s*$', '', part.strip()))
            if v['known'] and v['sized'] and v['kind'] != 'container':
                vehicles.add(v['label'])
    except Exception:
        vehicles = set()
    if vehicles:
        tags.update(vehicles)
    elif lorry or any(_LORRY.search(_plan_text(s.get('equipmentPlan'))) for s in suppliers):
        tags.add('Land transport')          # 1C37: the size is not written anywhere yet (was “Lorry / truck”)
    supplier_ids = {s.get('id') for s in suppliers}
    priced = sum(1 for r in rows for sid, b in (r.get('bids') or {}).items()
                 if sid in supplier_ids and isinstance(b, dict) and str(b.get('rate', '')).strip())
    return {
        '_v': SUMMARY_VERSION,
        'id': doc_id, 'updatedAt': updated_at,
        'quotationNumber': doc.get('quotationNumber', ''),
        'status': quotation_board.current_status(doc),
        'project': meta.get('project', ''), 'customer': meta.get('customer', ''), 'site': meta.get('site', ''),
        'direction': quotation_board.direction(meta), 'items': [x for x in meta.get('items') or [] if isinstance(x, str)][:30],   # 1D14
        'origin': meta.get('origin', ''), 'destination': meta.get('destination', ''),
        'term': meta.get('term', ''), 'date': meta.get('date', ''),
        'suppliers': [{'name': s.get('name', ''), 'key': supplier_key(s.get('name')), 'plan': _plan_text(s.get('equipmentPlan'))} for s in suppliers],
        'equipment': sorted(tags, key=tag_sort_key),
        'planEquipment': sorted(set().union(*[equipment_tags(_plan_text(x.get('equipmentPlan'))) for x in suppliers]) if suppliers else set(), key=tag_sort_key),
        'sections': [{'name': s.get('name', ''), 'fees': len(s.get('rows') or [])} for s in sections],
        'feeCount': len(rows), 'pricedBids': priced,
        'feePreview': [str(r.get('name', '')).split('\n')[0][:60] for r in rows[:10]],
        'basedOn': (meta.get('basedOn') or {}).get('quotationNumber', '') if isinstance(meta.get('basedOn'), dict) else '',
        # 1C65: each supplier's total for the list (as worked out by the worksheet when it was last saved)
        'totals': doc_totals(doc), 'selectedSupplierId': doc.get('selectedSupplierId') or '', 'tripId': meta.get('tripId') or '',
        'validUntil': meta.get('validUntil') or '', 'validFrom': meta.get('validFrom') or '',   # 1C69: a range
        'tripNo': str(meta.get('tripNo') or (re.search(r'From trip (T-\d+)', str(meta.get('notes') or '')) or [None, ''])[1] or ''),
        # Fee skeleton for the standard-scenario starter (removed before the template list is sent).
        '_skeleton': _skeleton(sections, supplier_ids) + _services_skeleton(doc, len(sections)),
    }


def _services_skeleton(doc, si):
    """1C83: fumigation and insurance kept beside the comparison (doc['services']) are still fees of the job — a standard
    scenario learns them too (they come back in Start a job, in the "other suppliers" group)."""
    out = []
    for ri, x in enumerate([x for x in (doc.get('services') or []) if isinstance(x, dict)][:20]):
        name = str(x.get('name') or x.get('kind') or '').split('\n')[0].strip()
        if name:
            out.append({'section': 'Fumigation / Insurance', 'name': name[:160], 'uom': str(x.get('uom') or '').strip()[:30],
                        'qty': str(x.get('qty') or '').strip()[:20], 'quoted': 1 if str(x.get('rate') or '').strip() else 0, 'si': si, 'ri': ri})
    return out


def _skeleton(sections, supplier_ids):
    out = []
    for si, sec in enumerate(sections):
        for ri, r in enumerate(sec.get('rows') or []):
            if not isinstance(r, dict):
                continue
            name = str(r.get('name') or '').split('\n')[0].strip()
            if not name or name.startswith('(Fee without a description'):
                continue
            uoms, qtys, quoted = [], [], 0
            for sid, b in (r.get('bids') or {}).items():
                if sid not in supplier_ids or not isinstance(b, dict):
                    continue
                if str(b.get('rate', '')).strip():
                    quoted += 1
                u = str(b.get('uom') or b.get('uomPlaceholder') or '').strip()
                if u and not re.fullmatch(r'[\d.,%\s]+', u):
                    uoms.append(u)
                q = str(b.get('qty') or '').strip()
                if q:
                    qtys.append(q)
            out.append({'section': str(sec.get('name') or 'Fees').strip()[:100], 'name': name[:160],
                        'uom': Counter(uoms).most_common(1)[0][0] if uoms else '',
                        'qty': Counter(qtys).most_common(1)[0][0] if qtys else '',
                        'quoted': quoted, 'si': si, 'ri': ri})
    return out


SUMMARY_TABLE = 'CREATE TABLE IF NOT EXISTS bm_quote_template_summaries (id TEXT PRIMARY KEY, updated_at TEXT NOT NULL, summary TEXT NOT NULL)'


_INDEX = {'fp': None, 'text': None}     # 1C54: the last index built and the quotations' fingerprint it was built from


def template_index():
    """1C54: when no quotation changed since the last call, the same index comes back without reading the quotations'
    keys again (one short fingerprint instead)."""
    fp = None
    with quotation_board._connect() as conn:
        try:
            import payload_cache
            fp = payload_cache._fingerprint(conn, 'quotation_documents', '', ())
        except Exception:   # noqa: BLE001
            fp = None
    with _LOCK:
        if fp and _INDEX['fp'] == fp and _INDEX['text']:
            return json.loads(_INDEX['text'])
    value = _template_index()
    if fp:
        with _LOCK:
            _INDEX.update(fp=fp, text=json.dumps(value, ensure_ascii=False, separators=(',', ':')))
    return value


def _template_index():
    with quotation_board._connect() as conn:
        stamps = conn.execute('SELECT id, updated_at FROM quotation_documents').fetchall()
        live = {str(i): u for i, u in stamps}
        with _LOCK:
            stale = [i for i, u in live.items() if _CACHE.get(i, (None,))[0] != u]
            for gone in set(_CACHE) - set(live):
                _CACHE.pop(gone, None)
        refreshed = {}
        # 1C30: summaries are also kept in a small table, so a fresh server instance (Vercel starts them often) reads
        # those instead of every full quotation again (Supabase egress)
        if stale:
            try:
                conn.execute(SUMMARY_TABLE)
                # 1C33: all summaries as one compressed snapshot (a fresh process downloads ~1/8 of the text)
                import snapshots
                want = set(stale)
                every = snapshots.cached(conn, 'quote_template_summaries',
                    "SELECT md5(coalesce(string_agg(id || '@' || updated_at || '#' || length(summary), ',' ORDER BY id), '')) FROM bm_quote_template_summaries", (),
                    lambda c: [list(r) for r in c.execute('SELECT id, updated_at, summary FROM bm_quote_template_summaries').fetchall()])
                for doc_id, stamp, text in every:
                    if str(doc_id) in want and live.get(str(doc_id)) == stamp:
                        got = json.loads(text)
                        if got.get('_v') == SUMMARY_VERSION:          # 1C37: older summaries are made again once
                            refreshed[str(doc_id)] = (stamp, got)
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass
            stale = [i for i in stale if i not in refreshed]
        # Batch changed rows: one Supabase round trip, without original Excel cell data.
        if stale:
            rows = conn.execute(
                """SELECT id, updated_at, (payload::jsonb - 'excelSource')::text
                     FROM quotation_documents WHERE id = ANY(?)""", (stale,)).fetchall()
            fresh = []
            for doc_id, stamp, payload in rows:
                try:
                    refreshed[str(doc_id)] = (stamp, summarize(str(doc_id), stamp, json.loads(payload)))
                    fresh.append((str(doc_id), stamp, json.dumps(refreshed[str(doc_id)][1], ensure_ascii=False, separators=(',', ':'))))
                except (TypeError, ValueError, AttributeError):
                    continue
            try:
                conn.execute(SUMMARY_TABLE)
                for doc_id, stamp, text in fresh:
                    conn.execute('INSERT INTO bm_quote_template_summaries(id, updated_at, summary) VALUES(?,?,?) '
                                 'ON CONFLICT(id) DO UPDATE SET updated_at=excluded.updated_at, summary=excluded.summary',
                                 (doc_id, stamp, text))
                conn.execute('DELETE FROM bm_quote_template_summaries WHERE NOT (id = ANY(?))', (list(live),))
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass
    with _LOCK:
        for doc_id, summary in refreshed.items():
            current = _CACHE.get(doc_id)
            if current is None or summary[0] >= current[0]:
                _CACHE[doc_id] = summary
        items = [json.loads(json.dumps({k: v for k, v in _CACHE[doc_id][1].items() if k not in ('_skeleton', '_v')}))
                 for doc_id in live if doc_id in _CACHE]
    # "COMPLETE LOGISTIC SPECIALISTS SDN BHD" and "CLS" are the same supplier: when a long
    # name's initials equal a short name used elsewhere, group them under the short name.
    short = {s['key'] for x in items for s in x['suppliers'] if s['key'] and len(_words(s['name'])) == 1}
    for x in items:
        for s in x['suppliers']:
            ac = supplier_acronym(s['name'])
            joined = ''.join(_words(s['name']))        # "MEI SUN" is the same supplier as "MEISUN"
            if len(_words(s['name'])) > 1 and joined in short:
                s['key'] = joined
            elif len(ac) >= 2 and ac in short:
                s['key'] = ac
    # Newest quotation date first (imported Excel quotations share one save time).
    items.sort(key=lambda x: (str(x.get('date') or ''), str(x['updatedAt'])), reverse=True)
    eq = Counter(t for x in items for t in x['equipment'])
    sup_counts, sup_labels = Counter(), {}
    for x in items:
        for k in {s['key'] for s in x['suppliers'] if s['key']}:
            sup_counts[k] += 1
        for s in x['suppliers']:
            if s['key']:
                sup_labels.setdefault(s['key'], Counter())[s['name'].strip()] += 1
    suppliers = [{'key': k, 'label': sup_labels[k].most_common(1)[0][0] or k, 'count': c}
                 for k, c in sorted(sup_counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    equipment = [{'tag': t, 'count': c} for t, c in sorted(eq.items(), key=lambda kv: tag_sort_key(kv[0]))]
    return {'templates': items, 'equipment': equipment, 'suppliers': suppliers}


# ── V163A · standard scenarios: start a quotation with the usual fees of that kind of shipment ──
SCENARIOS = [
    ('fcl', 'FCL container', 'Full containers (20GP / 40GP / 40HC)',
     lambda t: any(re.fullmatch(r'\d+(GP|HC)', x) for x in t)),
    ('dg', 'DG container', 'Dangerous goods in containers',
     lambda t: any(x.endswith(' DG') for x in t)),
    ('oog', 'Flat rack / open top', 'Out-of-gauge cargo on FR / OT',
     lambda t: any(re.fullmatch(r'\d+(FR|OT)( DG)?', x) for x in t)),
    ('lcl', 'LCL sea freight', 'Shared container, charged per CBM',
     lambda t: 'LCL' in t),
    ('conv', 'Conventional vessel / barge', 'Break-bulk, barge or landing craft',
     lambda t: 'Conventional vessel / barge' in t),
    ('land', 'Lorry / low loader', 'Land transport only',
     lambda t: 'Lorry / truck' in t or 'Land transport' in t or 'Low loader' in t or any(re.search(r'\d(T|ft)\b|low loader|crane|trailer', x) for x in t)),
    ('air', 'Air freight', 'Air waybill shipments',
     lambda t: 'Air freight' in t),
    ('courier', 'Courier', 'Documents and small parcels',
     lambda t: 'Courier' in t),
]


# ── 1D17 · a Local job: one lorry trip inside Malaysia. Its fees are the lorry itself and what hauliers add to it — the past
#    jobs of the lorry scenario above are cross-border and container work, so this list is written, not learned ──
LOCAL_FEES = [
    ('Lorry transport', [('Lorry transport', 'TRIP', True)]),
    ('Extra charges', [('Waiting time', 'HOUR', False), ('Overnight charge', 'PER NIGHT', False), ('Extra drop', 'PER DROP', False),
                       ('Toll', 'TRIP', False), ('Permit & escort (oversize load)', 'TRIP', False),
                       ('Loading / unloading — crane or forklift', 'LOT', False), ('Weekend / public holiday charge', 'TRIP', False),
                       ('Cancelled trip', 'TRIP', False)]),
]


def _local_hauliers(sup_label):
    """The hauliers of the lorry register, the most trips first: [(key, name, trips)]."""
    try:
        with quotation_board._connect() as conn:
            rows = conn.execute("SELECT supplier, COUNT(*) FROM land_records WHERE active=1 AND supplier IS NOT NULL AND supplier<>'' "
                                'GROUP BY supplier').fetchall()
    except Exception:   # noqa: BLE001 — no register yet
        return []
    seen, names = Counter(), {}
    for name, n in rows:
        k = supplier_key(name)
        if k:
            seen[k] += int(n)
            if k not in names or int(n) > names[k][1]:
                names[k] = (str(name).strip(), int(n))
    return [(k, sup_label.get(k) or names[k][0], n) for k, n in seen.most_common(10)]


def _local_scenario(docs, keyed, sup_label):
    n = len(docs)
    known = {_norm_fee(f[0]) for _, fees in LOCAL_FEES for f in fees}
    seen, extra, sups, label = Counter(), {}, Counter(), dict(sup_label)
    for d in docs:
        for k in {x for x in (keyed.get(d['id']) or {}).values() if x}:
            sups[k] += 1
        for fk, f in {_norm_fee(f['name']): f for f in d.get('_skeleton') or []}.items():
            seen[fk] += 1 if f['quoted'] else 0      # 1D27: a line nobody ever priced is not usual: ticked by itself it kept every Local job "not fully priced"
            # the lorries themselves ("Transportation — 20T 40ft") are picked by type, not listed as fees
            if fk and fk not in known and f['quoted'] and not re.match(r'(lorry )?transport', _norm_fee(f['section'])):
                extra.setdefault(fk, {'name': f['name'], 'uom': f['uom'] or ''})
    for k, name, count in _local_hauliers(sup_label):
        sups[k] += count
        label.setdefault(k, name)
    share = lambda fk: round(seen[fk] / n * 100) if n >= 4 and seen[fk] else None   # noqa: E731 — a share of one or two jobs says nothing
    sections = [{'name': name, 'fees': [{'name': f, 'uom': u, 'qty': '', 'share': share(_norm_fee(f)),
                                         'on': on or (share(_norm_fee(f)) or 0) >= 45} for f, u, on in fees]} for name, fees in LOCAL_FEES]
    more = sorted(extra.items(), key=lambda kv: -seen[kv[0]])[:12]
    sections[-1]['fees'] += [{**f, 'qty': '', 'share': share(fk), 'on': (share(fk) or 0) >= 45} for fk, f in more]
    return {'key': 'local', 'label': 'Local lorry', 'hint': 'A lorry inside Malaysia', 'count': n, 'sections': sections,
            'suppliers': [{'key': k, 'name': label.get(k, k), 'count': c} for k, c in sups.most_common(10)], 'equipment': []}


def _norm_fee(name):
    return re.sub(r'[^a-z0-9]+', ' ', str(name).lower()).strip()


def scenario_index():
    """Usual sections and fees per scenario, learned from the saved quotations (read-only)."""
    index = template_index()            # refreshes the cache
    with _LOCK:
        cached = {k: v[1] for k, v in _CACHE.items()}
    sup_label = {x['key']: x['label'] for x in index['suppliers']}
    keyed = {x['id']: {s['name']: s['key'] for s in x['suppliers']} for x in index['templates']}
    out = []
    for key, label, hint, rule in SCENARIOS:
        docs = [d for d in cached.values() if d.get('direction') != 'Local' and rule(set(d.get('equipment') or []))]
        if not docs:
            continue
        n = len(docs)
        sec_seen, fee_seen = {}, {}
        sup_count = Counter()
        plan_count = Counter()
        for d in docs:
            names = keyed.get(d['id'], {})
            for k in {names.get(sp['name']) for sp in d.get('suppliers') or [] if names.get(sp['name'])}:
                sup_count[k] += 1
            for sp in d.get('suppliers') or []:
                for t in equipment_tags(sp.get('plan', '')):
                    plan_count[t] += 1
            seen_sec, seen_fee = set(), set()
            for f in d.get('_skeleton') or []:
                sk = _norm_fee(f['section'])
                if sk not in seen_sec:
                    seen_sec.add(sk)
                    e = sec_seen.setdefault(sk, {'name': Counter(), 'docs': 0, 'pos': []})
                    e['docs'] += 1
                    e['pos'].append(f['si'])
                sec_seen[sk]['name'][f['section']] += 1
                fk = _norm_fee(f['name'])
                if not fk or fk in seen_fee:
                    continue
                seen_fee.add(fk)
                e = fee_seen.setdefault(fk, {'name': Counter(), 'docs': 0, 'quoted': 0, 'uom': Counter(), 'qty': Counter(), 'sec': Counter(), 'pos': []})
                e['docs'] += 1
                e['quoted'] += 1 if f['quoted'] else 0
                e['name'][f['name']] += 1
                if f['uom']:
                    e['uom'][f['uom']] += 1
                if f['qty']:
                    e['qty'][f['qty']] += 1
                e['sec'][sk] += 1
                e['pos'].append(f['si'] * 1000 + f['ri'])
        keep = 0.3 if n >= 4 else 0.0
        # 1C38: a scenario whose quotations all differ (land transport: every vehicle its own fee line) still shows
        # its most used fees instead of nothing
        if n >= 4 and not any(e['docs'] / n >= keep and e['quoted'] for e in fee_seen.values()):
            top = sorted((e['docs'] for e in fee_seen.values() if e['quoted']), reverse=True)[:8]
            keep = (top[-1] / n) if top else keep
        fees = []
        for fk, e in fee_seen.items():
            share = e['docs'] / n
            if share < keep or (n >= 4 and e['quoted'] == 0):
                continue
            fees.append({'name': e['name'].most_common(1)[0][0], 'uom': e['uom'].most_common(1)[0][0] if e['uom'] else '',
                         'qty': e['qty'].most_common(1)[0][0] if e['qty'] else '', 'share': round(share * 100),
                         'section': e['sec'].most_common(1)[0][0], 'pos': sum(e['pos']) / len(e['pos'])})
        fees.sort(key=lambda f: (-f['share'], f['pos']))
        fees = fees[:60]
        sections = {}
        for f in sorted(fees, key=lambda f: f['pos']):
            sk = f.pop('section')
            f.pop('pos')
            sections.setdefault(sk, []).append(f)
        sec_list = sorted(sections.items(), key=lambda kv: sum(sec_seen[kv[0]]['pos']) / len(sec_seen[kv[0]]['pos']))
        out.append({'key': key, 'label': label, 'hint': hint, 'count': n,
                    'sections': [{'name': sec_seen[k]['name'].most_common(1)[0][0], 'fees': v} for k, v in sec_list],
                    'suppliers': [{'key': k, 'name': sup_label.get(k, k), 'count': c} for k, c in sup_count.most_common(10)],
                    'equipment': [t for t, _ in plan_count.most_common(6)]})
    out.append(_local_scenario([d for d in cached.values() if d.get('direction') == 'Local'], keyed, sup_label))   # 1D17
    return {'scenarios': out}
