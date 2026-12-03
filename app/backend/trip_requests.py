"""1C36 · Request (trips): the engineer asks for transport — customer, from, to, validity date and the lorries
(e.g. 20T 40ft × 1, 10T 24ft × 1). The trip is kept in a small table (bm_trip_requests) so similar earlier trips and
quotations can be found and reused, a quotation can be created from it with the suppliers' lorry rates filled in, and
the price history of the same route and lorry can be drawn per supplier.

Also the register of supplier quotations already used (bm_supplier_quote_registry): a supplier's quotation (same file,
or same supplier + same quotation number) is used for one quotation only — scanning it again shows where it was used.
"""
import datetime
import hashlib
import json
import re
import uuid

import audit_actor
import db_backend as db
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TRIPS = '''CREATE TABLE IF NOT EXISTS bm_trip_requests (id TEXT PRIMARY KEY, payload TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL)'''
REGISTRY = '''CREATE TABLE IF NOT EXISTS bm_supplier_quote_registry (key TEXT PRIMARY KEY, kind TEXT NOT NULL,
    quotation_id TEXT NOT NULL DEFAULT '', supplier TEXT NOT NULL DEFAULT '', quote_ref TEXT NOT NULL DEFAULT '',
    trip_id TEXT NOT NULL DEFAULT '', used_by TEXT NOT NULL DEFAULT '', used_at TEXT NOT NULL)'''
MAX_LORRIES = 12


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _clean(v, n=200):
    return re.sub(r'\s+', ' ', str(v or '')).strip()[:n]


def _date(v):
    v = _clean(v, 10)
    if v and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', v):
        raise ValueError('Dates must be YYYY-MM-DD')
    return v


# ── vehicle types (mirrors web/bm_lorry.js) ──────────────────────────────────────────────────────────────────────
_FT = re.compile(r"(\d{1,2}(?:\.\d)?)\s*(?:-\s*)?(?:ft\b|feet\b|foot\b|fts\b|'(?!\s*s\b)|’|′)", re.I)
_MTR = re.compile(r'(?<![\d.])(\d{1,2}(?:\.\d)?)\s*(?:m|meter|metre|meters|metres)\b(?!\s*(?:3|³))', re.I)
_T = re.compile(r'(?<![\w.])(\d{1,3}(?:\.\d)?)\s*(?:-\s*)?(?:t|ton|tons|tonne|tonnes|tonner|mt)(?![a-z])', re.I)
_CONT = re.compile(r"(?<![\d.])(20|40|45)\s*(?:['’′]|ft\b|feet\b)?\s*-?\s*(gp|dc|dv|hc|hq|rf|reefer|ot|open\s*top|fr|flat\s*rack|iso\s*tank|tank|container|ctnr|cntr|box)\b", re.I)
_KINDS = [
    ('hiab', r'\b(hiab|lorry\s*(?:with\s*)?crane|crane\s*lorry|boom\s*truck|truck\s*(?:mounted\s*)?crane|self[\s-]*loader)\b', 'lorry crane (HIAB)'),
    ('crane', r'\b(mobile\s*crane|crawler\s*crane|rough\s*terrain\s*crane|all\s*terrain\s*crane|tower\s*crane|crane)\b', 'crane'),
    ('forklift', r'\bfork\s*-?\s*lift(?:er)?\b|\bforklift\b', 'forklift'),
    ('lowloader', r'\blow\s*-?\s*(?:loader|bed|boy)\b|\blowbed\b|\blowloader\b|\bLL\b|\bmulti[\s-]*axle\b|\bmodular\s*trailer\b', 'low loader'),
    ('container', r'\bcontainers?\b|\bctnrs?\b|\bcntrs?\b|\bskeletal\b|\bskele\b', 'container'),
    ('boxvan', r'\bbox\s*-?\s*van\b|\bpanel\s*van\b|\bclosed\s*(?:van|lorry|truck|body)\b', 'box van'),
    ('curtain', r'\bcurtain\s*-?\s*sider?\b', 'curtain sider'),
    ('tipper', r'\btipper\b|\bdump\s*truck\b', 'tipper'),
    ('reefer', r'\breefer\b|\brefrigerated\b|\bchiller\s*(?:lorry|truck)\b', 'refrigerated'),
    ('primemover', r'\bprime\s*-?\s*mover\b|\btractor\s*head\b|\bhaulier\b', 'prime mover'),
    ('flatbed', r'\bflat\s*-?\s*bed\b|\bflatbed\b|\bflat\s*deck\b|\bopen\s*(?:trailer|deck)\b', 'flatbed'),
    ('trailer', r'\b(?:semi[\s-]*)?trailer\b|\bextendable\b', 'trailer'),
    ('van', r'\bvan\b', 'van'),
    ('lorry', r'\blorr(?:y|ies)\b|\btrucks?\b|\btonner\b|\bwheeler\b|\bcargo\s*truck\b|\bopen\s*lorry\b', 'lorry'),
]
_KINDS = [(k, re.compile(p, re.I), lab) for k, p, lab in _KINDS]
KIND_LABEL = {k: lab for k, _, lab in _KINDS}
_ROAD = {'lorry', 'flatbed', 'trailer', 'primemover', ''}
_CODES = {'gp': 'GP', 'dc': 'GP', 'dv': 'GP', 'box': 'GP', 'container': '', 'ctnr': '', 'cntr': '', 'hc': 'HC', 'hq': 'HC', 'rf': 'RF',
          'reefer': 'RF', 'ot': 'OT', 'opentop': 'OT', 'fr': 'FR', 'flatrack': 'FR', 'isotank': 'TANK', 'tank': 'TANK'}
_STOP = {'the', 'and', 'of', 'a', 'for', 'to', 'from', 'with', 'per', 'trip', 'rate', 'rm', 'myr', 'price', 'charge', 'charges', 'transport',
         'transportation', 'delivery', 'haulage', 'one', 'way', 'below', 'under', 'up', 'max', 'min', 'sdn', 'bhd'}


def _g(n):
    return ('%g' % n) if n is not None else ''


def lorry(text):
    """Any way a vehicle is written ('20T 40ft', '40 ft, below 22T', '50T mobile crane', '40HC container', '10-wheeler'
    …) → {'kind', 'feet', 'tonnes', 'container', 'wheels', 'axles', 'label', 'known', 'sized', 'words'}."""
    s = str(text or '')
    kind = next((k for k, rx, _ in _KINDS if rx.search(s)), '')
    container = ''
    c = _CONT.search(s)
    if c:
        container = c.group(1) + _CODES.get(re.sub(r'\s+', '', c.group(2).lower()), '')
        if not kind or kind in _ROAD or kind == 'reefer':
            kind = 'container'
    f = _FT.search(s)
    m = None if f else _MTR.search(s)
    t = _T.search(s)
    feet = float(f.group(1)) if f else (float(round(float(m.group(1)) * 3.2808)) if m else None)
    if feet is None and container:
        feet = float(container[:2])
    tonnes = float(t.group(1)) if t else None
    if tonnes is not None and not 0 < tonnes <= 1500:
        tonnes = None
    w = re.search(r'(\d{1,2})\s*-?\s*wheel(?:er|s)?\b', s, re.I)
    a = re.search(r'(\d)\s*-?\s*(?:axle|axles|line)\b', s, re.I)
    wheels = float(w.group(1)) if w else None
    axles = float(a.group(1)) if a else None
    if not kind and (tonnes is not None or feet is not None or wheels is not None):
        kind = 'lorry'
    parts = [(_g(tonnes) + 'T') if tonnes is not None else '',
             (container + ('ft' if len(container) == 2 else '') + ' container') if container else ((_g(feet) + 'ft') if feet is not None else ''),
             ('extendable trailer' if kind == 'trailer' and re.search(r'extendable', s, re.I) else KIND_LABEL[kind]) if kind and kind not in ('lorry', 'container') else '',
             ('%d-wheeler' % wheels) if wheels else '', ('%d-axle' % axles) if axles else '']
    known = (feet is not None or tonnes is not None or bool(container) or wheels is not None or (bool(kind) and kind != 'lorry')
             or (kind == 'lorry' and bool(re.search(r'\b(lorry|truck|tonner)\b', s, re.I))))
    words = [x for x in re.sub(r'[^a-z0-9 ]+', ' ', s.lower()).split() if len(x) > 1 and x not in _STOP and not re.fullmatch(r'\d+(t|ft|m)?', x)]
    label = ' '.join(x for x in parts if x) or (KIND_LABEL.get(kind, '') if known else _clean(s, 60))
    return {'kind': kind, 'feet': feet, 'tonnes': tonnes, 'container': container, 'wheels': wheels, 'axles': axles,
            'lowLoader': kind == 'lowloader', 'label': label, 'known': known, 'words': words,
            'sized': feet is not None or tonnes is not None or bool(container) or wheels is not None}


def _same_kind(a, b):
    if a == b:
        return 0
    if a in _ROAD and b in _ROAD:
        return (3 if b == 'primemover' else 0) if a in ('lorry', '') else 5
    if {a, b} == {'boxvan', 'van'}:
        return 5
    if {a, b} == {'container', 'primemover'}:
        return 10
    return None


def lorry_fits(want, offer):
    """(score 0–100, why): the same kind of vehicle, the same length, carries / lifts at least what was asked."""
    why = []
    if not want.get('known'):
        a, b = set(want.get('words') or []), set(offer.get('words') or [])
        sc = round(len(a & b) / len(a) * 70) if a else 0
        return (sc, 'matched by its words') if sc >= 40 else (0, '')
    k = _same_kind(want.get('kind') or '', offer.get('kind') or '')
    if k is None:
        return 0, 'a ' + KIND_LABEL.get(offer.get('kind') or '', 'different vehicle')
    score = 50 - k
    wf, wt, of, ot = want.get('feet'), want.get('tonnes'), offer.get('feet'), offer.get('tonnes')
    if wf is not None:
        if of is None:
            score -= 20
            why.append('length not printed')
        elif abs(of - wf) <= (1 if max(wf, of) >= 30 else 0.5):
            score += 30
        else:
            return 0, 'different length (%gft)' % of
    wc, oc = want.get('container') or '', offer.get('container') or ''
    if wc and oc and wc != oc:
        if wc[:2] != oc[:2]:
            return 0, 'a %sft container' % oc
        score -= 8 if len(wc) > 2 and len(oc) > 2 else 2
    if wt is not None:
        if ot is None:
            score -= 20
            why.append('tonnes not printed')
        elif ot + 0.01 < wt:
            return 0, 'carries less (%gT)' % ot
        else:
            score += 20 - min(15, (ot - wt) * (0.5 if wt >= 40 else 1.5))
            if ot > wt:
                why.append('bigger (%gT)' % ot)
    elif want.get('kind') and want.get('kind') == offer.get('kind') and not want.get('sized'):
        score += 30
    for dim in ('wheels', 'axles'):
        w, o = want.get(dim), offer.get(dim)
        if w is not None:
            if o is None:
                score -= 8
            elif o < w:
                return 0, '%d-%s' % (o, dim[:-1])
            elif o > w:
                score -= 5
    top = 50 + (30 if wf is not None else 0) + (20 if wt is not None else (30 if want.get('kind') and not want.get('sized') else 0))
    score = round(min(100, score / top * 100))
    return (0 if score < 40 else score), ', '.join(why)


def _lorries(items):
    out = []
    for x in (items or [])[:MAX_LORRIES]:
        if not isinstance(x, dict):
            continue
        typ = _clean(x.get('type'), 80)
        if not typ:
            continue
        spec = lorry(typ)
        try:
            qty = int(float(x.get('qty') or 1))
        except (TypeError, ValueError):
            qty = 1
        out.append({'type': spec['label'] if spec['known'] else typ, 'kind': spec['kind'], 'feet': spec['feet'], 'tonnes': spec['tonnes'],
                    'container': spec['container'], 'wheels': spec['wheels'], 'axles': spec['axles'], 'lowLoader': spec['lowLoader'],
                    'known': spec['known'], 'qty': max(1, min(qty, 99)), 'note': _clean(x.get('note'), 160)})
    if not out:
        raise ValueError('Add at least one vehicle, e.g. "20T 40ft", "40ft container" or "50T crane"')
    return out


# ── trips ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _conn():
    c = db.connect(DB, timeout=15)
    c.execute(TRIPS)
    c.execute(REGISTRY)
    return c


def save(data, actor):
    if not isinstance(data, dict):
        raise ValueError('Invalid trip')
    customer = _clean(data.get('customer'), 160)
    origin = _clean(data.get('origin'), 200)
    dest = _clean(data.get('destination'), 200)
    if not customer or not origin or not dest:
        raise ValueError('Customer, From and To are required')
    trip_id = _clean(data.get('id'), 40) or str(uuid.uuid4())
    if not re.fullmatch(r'[0-9a-fA-F-]{36}', trip_id):
        raise ValueError('Invalid trip id')
    now = _now()
    who = audit_actor.actor_name(actor)
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_trip_requests WHERE id=?', (trip_id,)).fetchone()
        old = json.loads(row[0]) if row else {}
        number = old.get('tripNo')
        if not number:
            top = 0                                          # the highest number given so far (a deleted trip's number is not reused)
            for (p,) in c.execute('SELECT payload FROM bm_trip_requests').fetchall():
                m = re.fullmatch(r'T-(\d+)', str(json.loads(p).get('tripNo') or ''))
                top = max(top, int(m.group(1)) if m else 0)
            number = 'T-%04d' % (top + 1)
        trip = dict(old)
        trip.update({'id': trip_id, 'tripNo': number, 'customer': customer, 'origin': origin, 'destination': dest,
                     'project': _clean(data.get('project'), 60), 'validUntil': _date(data.get('validUntil')),
                     'date': _date(data.get('date')) or old.get('date') or now[:10],
                     'lorries': _lorries(data.get('lorries')), 'notes': _clean(data.get('notes'), 1000),
                     'requestedBy': _clean(data.get('requestedBy'), 80) or old.get('requestedBy') or who,
                     'updatedAt': now, 'updatedBy': who})
        trip.setdefault('createdAt', now)
        trip.setdefault('createdBy', who)
        trip.setdefault('createdByUserId', (actor or {}).get('id'))
        trip.setdefault('status', 'New')
        if row:
            c.execute('UPDATE bm_trip_requests SET payload=?,updated_at=? WHERE id=?', (json.dumps(trip, ensure_ascii=False), now, trip_id))
        else:
            c.execute('INSERT INTO bm_trip_requests(id,payload,created_at,updated_at) VALUES(?,?,?,?)',
                      (trip_id, json.dumps(trip, ensure_ascii=False), now, now))
        c.commit()
    return trip


def link_quotation(trip_id, quotation_id, quotation_number, how, actor):
    now = _now()
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_trip_requests WHERE id=?', (trip_id,)).fetchone()
        if not row:
            raise KeyError('Trip not found')
        trip = json.loads(row[0])
        trip['quotationId'] = _clean(quotation_id, 40)
        trip['quotationNumber'] = _clean(quotation_number, 20)
        trip['status'] = 'Reused quotation' if how == 'reuse' else 'Quotation created'
        trip['updatedAt'] = now
        trip['updatedBy'] = audit_actor.actor_name(actor)
        c.execute('UPDATE bm_trip_requests SET payload=?,updated_at=? WHERE id=?', (json.dumps(trip, ensure_ascii=False), now, trip_id))
        c.commit()
    return trip


def list_trips(limit=300):
    with _conn() as c:
        rows = c.execute('SELECT payload FROM bm_trip_requests ORDER BY updated_at DESC LIMIT ?', (int(limit),)).fetchall()
    return [json.loads(r[0]) for r in rows]


def delete(trip_id, actor):
    with _conn() as c:
        row = c.execute('SELECT payload FROM bm_trip_requests WHERE id=?', (trip_id,)).fetchone()
        if not row:
            raise KeyError('Trip not found')
        trip = json.loads(row[0])
        # 1C37: the person who made it, a manager or an administrator deletes a trip; its quotation stays as it is
        role = (actor or {}).get('role')
        mine = trip.get('createdByUserId') == (actor or {}).get('id') or not trip.get('createdByUserId')
        if not mine and role not in ('manager', 'admin', 'coo'):
            raise PermissionError('Only the person who requested this trip, a manager or an administrator can delete it')
        c.execute('DELETE FROM bm_trip_requests WHERE id=?', (trip_id,))
        c.commit()
    return {'ok': True}


# ── similar earlier trips and quotations ─────────────────────────────────────────────────────────────────────────
def _words(s):
    return {w for w in re.findall(r'[a-z0-9]+', str(s or '').lower()) if w not in ('sdn', 'bhd', 'the', 'and', 'of', 'm', 'plt', 'enterprise', 'co')}


def _same_place(a, b):
    import cost_history
    if not str(a or '').strip() or not str(b or '').strip():
        return 0.0
    return cost_history.place_score(str(a), str(b))


def _name_score(a, b):
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / max(1, min(len(wa), len(wb)))


def _lorry_overlap(want, have):
    """Share of the requested lorries that the other trip / quotation also had (same feet, enough tonnes)."""
    if not want:
        return 0.0
    hit = 0
    for w in want:
        w = lorry(w.get('type'))
        for h in have:
            if lorry_fits(w, lorry(h.get('type')))[0] >= 70:
                hit += 1
                break
    return hit / len(want)


def _route(o1, d1, o2, d2):
    """How well two routes agree, in either direction (Subang → Pasir Gudang = Pasir Gudang → Subang)."""
    same = min(_same_place(o1, o2), _same_place(d1, d2))
    back = min(_same_place(o1, d2), _same_place(d1, o2))
    return max(same, back)


def similar(data):
    """Earlier trips and quotations with the same customer / route / lorries (best first)."""
    want = _lorries(data.get('lorries')) if data.get('lorries') else []
    customer, origin, dest = data.get('customer'), data.get('origin'), data.get('destination')
    own = _clean(data.get('id'), 40)
    found = []
    for t in list_trips(500):
        if t.get('id') == own:
            continue
        route = _route(origin, dest, t.get('origin'), t.get('destination'))
        cust = _name_score(customer, t.get('customer'))
        lor = _lorry_overlap(want, t.get('lorries') or [])
        if route < 0.75 and cust < 0.8:
            continue
        score = route * 50 + cust * 25 + lor * 25
        found.append({'kind': 'trip', 'id': t['id'], 'number': t.get('tripNo'), 'customer': t.get('customer'),
                      'origin': t.get('origin'), 'destination': t.get('destination'), 'validUntil': t.get('validUntil'),
                      'lorries': [l['type'] + (' × %d' % l['qty'] if l.get('qty', 1) > 1 else '') for l in t.get('lorries') or []],
                      'quotationId': t.get('quotationId') or '', 'quotationNumber': t.get('quotationNumber') or '',
                      'date': t.get('date'), 'score': round(score), 'sameRoute': route >= 0.75, 'sameLorries': bool(want) and lor >= 0.99})
    import quotation_board
    linked = {f['quotationId'] for f in found if f.get('quotationId')}
    for q in quotation_board.list_docs():
        if q['id'] in linked:
            continue                                         # already shown with its trip
        if q.get('origin'):
            route = _route(origin, dest, q.get('origin'), q.get('destination'))
        else:
            route = max(_same_place(dest, q.get('destination')), _same_place(origin, q.get('destination'))) * 0.9
        cust = _name_score(customer, q.get('customer'))
        if route < 0.75 and cust < 0.8:
            continue
        found.append({'kind': 'quotation', 'id': q['id'], 'number': q.get('quotationNumber'), 'customer': q.get('customer'),
                      'origin': q.get('origin') or '', 'destination': q.get('destination'), 'project': q.get('project'),
                      'status': q.get('status'), 'date': str(q.get('updatedAt') or '')[:10], 'score': round(route * 60 + cust * 40),
                      'sameRoute': route >= 0.75, 'cooReviewed': q.get('cooReviewed')})
    found.sort(key=lambda x: str(x.get('date') or ''), reverse=True)      # newest first …
    found.sort(key=lambda x: -x['score'])                                   # … within the same score
    return {'matches': found[:12], 'lorries': want}


# ── price history per supplier for the route and the lorries ─────────────────────────────────────────────────────
def history(entries, origin, dest, lorry_text, band=0, exclude_ref=''):
    """Price history of one route (either direction) and one vehicle type, per supplier, oldest first.
    Same type = the same kind of vehicle, the same length and the same tonnes. band > 0 also takes the same kind and
    length with up to `band` tonnes more (each point keeps its own type)."""
    import cost_history
    want = lorry(lorry_text)
    try:
        band = max(0.0, min(float(band or 0), 20.0))
    except (TypeError, ValueError):
        band = 0.0
    kind = want['kind']
    fees = ['Crane hire'] if kind == 'crane' else ['Forklift hire'] if kind == 'forklift' else ['Crane hire', 'Transport'] if kind == 'hiab' else ['Transport']
    seen, rows = set(), []
    for fee in fees:
        res = cost_history.search(entries, fee=fee, origin=origin, destination=dest, locks=('route',), reverse=True, limit=5000)
        if res.get('error'):
            return {'error': res['error'], 'suppliers': []}
        for r in res.get('results') or []:
            k = (r.get('source'), r.get('ref'), r.get('date'), r.get('supplier'), r.get('unitRate'), r.get('fee'))
            if k not in seen:
                seen.add(k)
                rows.append(r)
    by, names = {}, {}
    for r in rows:
        if r.get('unitRate') is None or r['unitRate'] <= 0:
            continue
        if exclude_ref and r.get('source') == 'quotation' and str(r.get('ref') or '') == exclude_ref:
            continue                                         # the quotation being compared is not its own history
        have = lorry('%s %s' % (r.get('fee') or '', str(r.get('equipment') or '').replace('·', ' ')))
        crane_rec = have['kind'] in ('crane', 'forklift')
        if crane_rec != (kind in ('crane', 'forklift')) and kind != 'hiab':
            continue
        if want['known']:
            if not have['known'] or _same_kind(kind, have['kind']) is None:
                continue
            if want['feet'] is not None and (have['feet'] is None or abs(have['feet'] - want['feet']) > 1):
                continue
            if want['container'] and have['container'] and want['container'][:2] != have['container'][:2]:
                continue
            if want['tonnes'] is not None:
                if have['tonnes'] is None or not want['tonnes'] <= have['tonnes'] <= want['tonnes'] + band:
                    continue
            elif want['sized'] is False and have['kind'] != kind:
                continue
            if want['wheels'] is not None and have['wheels'] is not None and have['wheels'] != want['wheels']:
                continue
            same = ((want['tonnes'] is None or have['tonnes'] == want['tonnes']) and (want['kind'] == have['kind'] or (want['kind'] in _ROAD and have['kind'] in _ROAD))
                    and (not want['container'] or not have['container'] or want['container'] == have['container'] or len(want['container']) == 2))
        else:
            if lorry_fits(want, have)[0] < 40:
                continue
            same = True
        if not band and not same:
            continue
        name = _clean(r.get('supplier'), 80) or 'Supplier not recorded'
        key = cost_history._supplier_text(name)
        key = cost_history._SUPPLIER_CODES.get(key, key) or name          # "ABC Haulage" = "ABC HAULAGE SDN BHD"
        names.setdefault(key, []).append(name)
        by.setdefault(key, []).append({'date': r.get('date') or '', 'rate': r['unitRate'], 'uom': (r.get('uom') or '').upper(),
                                       'basis': r.get('basis') or '', 'source': r.get('source') or '', 'ref': r.get('ref') or '',
                                       'project': r.get('project') or '', 'equipment': have['label'] if have['known'] else (r.get('equipment') or ''),
                                       'sameType': same, 'fee': _clean(r.get('fee'), 120),
                                       'route': '%s → %s' % (r.get('origin') or '', r.get('dest') or '')})
    suppliers = []
    for key, pts in by.items():
        name = max(set(names[key]), key=lambda n: (names[key].count(n), len(n)))
        pts.sort(key=lambda p: (p['date'] or '9999', p['rate']))
        rates = sorted(p['rate'] for p in pts)
        mid = len(rates) // 2
        median = rates[mid] if len(rates) % 2 else round((rates[mid - 1] + rates[mid]) / 2, 2)
        dated = [p for p in pts if p['date']]
        suppliers.append({'supplier': name, 'points': pts, 'n': len(pts), 'latest': (dated or pts)[-1], 'min': rates[0], 'max': rates[-1],
                          'median': median, 'actual': sum(1 for p in pts if p['basis'] == 'ACTUAL'),
                          'quoted': sum(1 for p in pts if p['basis'] == 'QUOTED')})
    suppliers.sort(key=lambda x: (-x['n'], x['supplier'].lower()))
    return {'lorry': want['label'], 'band': band, 'origin': origin, 'destination': dest, 'suppliers': suppliers,
            'count': sum(x['n'] for x in suppliers),
            'note': 'Same route (either direction) and the same vehicle type only. Invoiced = ACTUAL, quoted = supplier quotation.'}


# ── supplier quotations already used ─────────────────────────────────────────────────────────────────────────────
def _norm(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())


def quote_ref(text):
    """The supplier's own quotation number printed on it ('Ref No : AB26-Q001', 'Quotation : QX26-01')."""
    t = str(text or '')
    for pat in (r'(?:ref(?:erence)?\s*no|quot(?:ation|e)\s*(?:no|number|ref)|our\s*ref|q(?:uote|tn)\s*#)\s*\.?\s*[:#.]?\s*([A-Z0-9][A-Z0-9/\-().]{3,30})',
                r'\bquotation\s*[:#]\s*([A-Z0-9][A-Z0-9/\-().]{3,30})'):
        m = re.search(pat, t, re.I)
        if m:
            ref = m.group(1).strip(' .()')
            if re.search(r'\d', ref) and not re.fullmatch(r'\d{1,2}[./-]\d{1,2}[./-]\d{2,4}', ref):
                return ref
    return ''


def strong_ref(ref):
    """A quotation number distinctive enough to stand for one document (letters and digits, 6+ characters)."""
    n = _norm(ref)
    return n if len(n) >= 6 and re.search(r'[A-Z]', n) and re.search(r'\d', n) else ''


def registry_keys(sha='', supplier='', ref=''):
    keys = []
    if sha and re.fullmatch(r'[0-9a-f]{64}', str(sha)):
        keys.append(('sha:' + sha, 'same file'))
    if strong_ref(ref):
        keys.append(('ref:' + strong_ref(ref), 'same quotation number'))
    return keys


def check_used(sha='', supplier='', ref='', quotation_id=''):
    """Where this supplier quotation was used before (not counting the quotation being edited)."""
    keys = registry_keys(sha, supplier, ref)
    if not keys:
        return []
    out = []
    import quotation_board
    with _conn() as c:
        for key, kind in keys:
            row = c.execute('SELECT quotation_id,supplier,quote_ref,trip_id,used_by,used_at FROM bm_supplier_quote_registry WHERE key=?', (key,)).fetchone()
            if not row or (quotation_id and row[0] == quotation_id):
                continue
            try:
                q = quotation_board.get_doc(row[0]) if row[0] else None
            except Exception:
                q = None
            if row[0] and q is None:
                continue                                   # that quotation was deleted: the supplier quote is free again
            out.append({'match': kind, 'quotationId': row[0], 'quotationNumber': (q or {}).get('quotationNumber') or '',
                        'project': ((q or {}).get('meta') or {}).get('project') or '', 'supplier': row[1], 'quoteRef': row[2],
                        'tripId': row[3], 'usedBy': row[4], 'usedAt': row[5]})
    return out


def register(sha, supplier, ref, quotation_id, trip_id, actor):
    used = check_used(sha, supplier, ref, quotation_id)
    if used:
        u = used[0]
        raise PermissionError('This supplier quotation%s was already used in %s%s on %s — it cannot be used again.' % (
            (' (' + u['quoteRef'] + ')') if u.get('quoteRef') else '', u.get('quotationNumber') or 'another quotation',
            (' · ' + u['project']) if u.get('project') else '', str(u.get('usedAt') or '')[:10]))
    now = _now()
    who = audit_actor.actor_name(actor)
    with _conn() as c:
        for key, kind in registry_keys(sha, supplier, ref):
            c.execute('INSERT INTO bm_supplier_quote_registry(key,kind,quotation_id,supplier,quote_ref,trip_id,used_by,used_at) '
                      'VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET quotation_id=excluded.quotation_id, supplier=excluded.supplier, '
                      'quote_ref=excluded.quote_ref, trip_id=excluded.trip_id, used_by=excluded.used_by, used_at=excluded.used_at',
                      (key, kind, _clean(quotation_id, 40), _clean(supplier, 120), _clean(ref, 40), _clean(trip_id, 40), who, now))
        c.commit()
    return {'ok': True}


def document_text(extracted):
    """All printed text of an extracted supplier document (PDF / Excel pages, e-mail body and attachments)."""
    out = [str(extracted.get('body') or '')]

    def add(pages):
        for p in pages or []:
            for ln in p.get('lines') or []:
                out.append(' '.join(str(c.get('t') or '') for c in ln.get('cells') or []))
    add(extracted.get('pages'))
    for src in extracted.get('sources') or []:
        add(src.get('pages'))
    return '\n'.join(x for x in out if x)


def file_sha(blob):
    return hashlib.sha256(blob or b'').hexdigest()
