"""1D45 (asked) · an earlier price stands beside a fee only when it is that fee, on that route and that way round, for that lorry or container, in that unit.

The chart over time (Job Analysis, History Graph, Request) compared too freely: "Shanghai, China" and "Ningbo, China" were one route, a price per day stood
beside one per trip, "Additional pick up point, 40ft lorry" was the 40ft lorry itself, a THC of a 20 ft box beside one of a 40 ft box, an invoice nobody had
approved beside the paid ones, and one quotation used in two jobs was two prices.

  Ask(...)            the fee of the job: what is looked for
  why_not(ask, e)     '' when a history entry (cost_history.normalise_sources) is that price, else what differs:
                        'fee' another fee, or one with more in it   'route' another route   'way' the other way round
                        'size' another lorry, container or weight, or its size is not written   'unit' another unit
                        'open' an invoice nobody has approved yet   'trip' a row of the transport register that is not one lorry's trip   'date' no date
  once(rows)          one price kept in several places counts once (a quotation used in two jobs, a job that was copied, one paper saved twice)
  trip_extra(text)    what a haulier charges beside the trip: 'stop', 'wait', 'cancel' …, '' for the trip itself (web/quotation_workbench.js has the same words)
"""
import functools
import re

import cost_history
import fee_map
import quote_loads
import price_scope

# what is charged beside the trip — the same words in web/quotation_workbench.js (tripExtra), tests/python/test_v1d45.py compares them
_EXTRAS = (
    ('stop', r"\b(?:ADD(?:ITIONAL|'?L)?|EXTRA|MULTIPLE|MULTI|2ND|SECOND|3RD|THIRD|SUBSEQUENT|NEXT|EACH|EVERY)\b[^,;]{0,30}\b(?:PICK|DROP|POINTS?|STOPS?|PLACES?|LOCATIONS?|DELIVER\w*|COLLECT\w*|SITES?)\b"
             r"|\b(?:PICK\s*-?\s*UP|DROP(?:\s*-?\s*OFF)?|LOADING|UNLOADING|DELIVERY)\s+POINTS?\b|\bDROP\s+(?:CHARGES?|FEES?)\b|\bPICK\s*-?\s*UP\s*/\s*DROP"),
    ('wait', r'\b(?:WAITING|STAND\s*-?\s*BY|OVER\s*-?\s*NIGHT|DETENTION|DEMURRAGE|IDLE)\b'),
    ('cancel', r'\bCANCEL\w*|\bABORT\w*|\bDEAD\s*-?\s*FREIGHT\b|\bFUTILE\b'),
    ('permit', r'\b(?:PERMITS?|ESCORTS?|POLICE|PILOT\s+CAR|ROAD\s+CLOSURE)\b'),
    ('toll', r'\bTOLLS?\b'),
    ('time', r'\b(?:MID\s*-?\s*NIGHT|NIGHT\s+(?:DELIVERY|CHARGES?|SURCHARGE|SHIFT)|SUNDAYS?|PUBLIC\s+HOLIDAYS?|OVER\s*-?\s*TIME|AFTER\s+(?:OFFICE\s+)?HOURS)\b'),
    ('fuel', r'\b(?:FUEL|DIESEL|BUNKER)\b'),
    ('labour', r'\b(?:MAN\s*-?\s*POWER|LABOU?R(?:ERS?)?|HELPERS?|ATTENDANTS?|RIGGERS?|(?:UN)?LOADING\s+(?:CHARGES?|FEES?|AND|&))\b|^\W*(?:LOADING|UNLOADING)\b'),
    ('lash', r'\b(?:LASHING|CANVAS|TARPAULIN|SHRINK\s*-?\s*WRAP\w*)\b'),
    ('back', r'\b(?:RETURN|ROUND|BACK\s*-?\s*HAUL|EMPTY)\s+(?:TRIP|WAY|LOAD|RUN)\b|\bTWO\s*-?\s*WAYS?\b|\b2\s*-?\s*WAYS?\b'),
    ('tail', r'\bTAIL\s*-?\s*(?:GATE|LIFT)\b'),
    ('more', r"^\W*(?:ADD(?:ITIONAL|'?L)?|EXTRA)\b"),
)
_EXTRAS = tuple((k, re.compile(p)) for k, p in _EXTRAS)
_TRIP_UNIT = {'TRIP', 'TRIPS', 'TRUCK', 'LORRY', 'VEHICLE', 'LOAD', 'UNIT', 'UNITS', 'UN', 'EA', 'EACH', 'NO', 'NOS', 'PCS', 'PC', 'SET', 'LOT', 'LS', 'LUMPSUM', 'JOB', 'SHIPMENT', 'SHIP', 'SHP', 'SHPT', 'PERTRIP', 'DO', 'POINT', 'POINTS'}
_PICKED = re.compile(r'^(?:Pick up|Drop off): (from|to) (.{2,160}?) \([^()]+\)$', re.I)
SAME = 0.8                                     # cost_history.place_score: the same town or the same company, not only the same state
WHY = {'fee': 'another fee, or one with more in it', 'route': 'another route', 'way': 'the other way round', 'size': 'another lorry, container or weight', 'unit': 'another unit',
       'open': 'an invoice not approved yet', 'trip': 'a register row that does not name one lorry', 'date': 'no date'}


@functools.lru_cache(maxsize=60000)
def trip_extra(text):
    t = re.sub(r'\s+', ' ', str(text or '').upper().replace('’', "'")).strip()
    return next((k for k, rx in _EXTRAS if rx.search(t)), '')


@functools.lru_cache(maxsize=60000)
def _classify(text):
    return fee_map.classify(text)


# what is charged beside a trip is told apart only among a haulier's charges: "Bunker adjustment factor" is the BAF, "Fuel surcharge" the FSC, "Demurrage" the "Demmurage"
_HAULIER = {'', 'TRANSPORT', 'CRANE', 'FORKLIFT', 'WAITING', 'EXTRA_DROP', 'TOLL', 'ESCORT', 'PERMIT', 'LOADING_UNLOADING', 'LASHING', 'SHUNTING', 'ADDITIONAL_JOB', 'CANCELLATION', 'OTHER'}


def _beside(name):
    return trip_extra(name) if _classify(name).primary in _HAULIER else ''


def one_ride(a, b):
    """False when one of the two is charged beside a trip ("Extra pick up point") and the other is the trip, or another such charge"""
    x, y = _classify(a).primary, _classify(b).primary
    return x == y and x in _TOLD or _beside(a) == _beside(b)


@functools.lru_cache(maxsize=60000)
def _lorry(text):
    import trip_requests
    return trip_requests.lorry(text)


@functools.lru_cache(maxsize=60000)
def _words(text):
    return frozenset(cost_history.fee_words(text))


_UNIT_WORD = re.compile(r"\d|CON|CNTR|CTNR|BOX|TEU|FEU|TRIP|TRUCK|LORR|VEH|LOAD|UNIT|\bUNS?\b|\bEA|\bNOS?\b|PCS?\b|PIECE|SETS?\b|LOT|LUMP|\bL\.?S\b|JOB|SHI?P|BILL|B\s*/?\s*L|HBL|MBL|BOL|AWB|DOC|DECL|ENTRY|CONSIGN|D\s*/?\s*O\b|POINT|DROP|CBM|M3|M\u00b3|W\s*/?\s*M|\bRT\b|FRT|REVENUE|KG|KILO|TON|\bMT\b|DAY|HOUR|\bHRS?\b|WEEK|\bWKS?\b|MONTH|NIGHT|SHIFT|PALLET|\bPLTS?\b|PKG|PACK|CARTON|CTNS?\b|CASE|CRATE|DRUM|ROLL|PERSON|\bPAX\b|\bMAN|WORKER|HEAD|SQ|FEET|\bFT\b|KM|LIT|METER|METRE|PERMIT|CERT|SEAL|PAGE|COPY|ITEM|TIME|EACH|PER\b|%|GP|HC|HQ|FR\b|OT\b")


def _raw(uom):
    return re.sub(r'[^A-Z0-9]', '', str(uom or '').upper())


def trip_unit(uom, box='', qty=None, blank_ok=False):
    """TRIP, CONTAINER, DAY, HOUR, MT, KG … for a lorry's price: one unit, set or lot of transport is one trip; one 40 ft container is one trip too"""
    raw = _raw(uom)
    if not raw:
        return 'TRIP' if blank_ok or qty == 1 else ''
    if raw in _TRIP_UNIT:
        return 'TRIP'
    if price_scope.container(uom) or cost_history.uom_class(uom) == 'CONTAINER':
        return 'TRIP' if str(box or price_scope.container(uom))[:2] in ('40', '45') else 'CONTAINER'
    return cost_history.strict_uom(uom) or raw


class Ask:
    """What the job's fee is. lorry: the vehicle as the page writes it ("20T 40ft"), '' for any other fee."""

    def __init__(self, fee, origin='', dest='', equipment='', uom='', lorry='', any_route=False, size='', band=0):
        self.name = str(fee or lorry or '')
        self.lorry = _lorry(lorry) if str(lorry or '').strip() else None
        self.fee = _classify(self.name)
        self.extra = trip_extra(self.name) if self.lorry else _beside(self.name)
        self.transport = bool(self.lorry) or self.fee.primary == 'TRANSPORT' or bool(self.extra)
        o, d = _named(str(fee or '')) if self.transport else ('', '')                 # "Haulage Subang to Port Klang" in a job by sea: the lorry's own trip
        self.origin, self.dest = o or str(origin or '').strip(), d or str(dest or '').strip()
        self.any_route = bool(any_route) or not (self.origin and self.dest)
        self.size, self.args = str(size or '').strip(), (fee, origin, dest, equipment, uom, lorry, any_route)
        self.box = price_scope.asked_box(equipment, uom, self.name)
        self.equipment, self.band = str(equipment or ''), band
        self.uom = str(uom or '')
        if _raw(self.uom) and not _UNIT_WORD.search(self.uom.upper()):
            self.uom = ''                                      # 1D48: a place or a stray word typed as the unit says no unit
        self.unit = '' if not self.uom else trip_unit(uom, (self.lorry or {}).get('container') or self.box) if self.transport else price_scope.unit(uom, self.fee, self.box)

        if self.size and self.needs_size():
            self.of_size(self.size)
        else:
            self.size = ''

    def whole(self):
        """the same question without the size chosen"""
        return Ask(*self.args)

    def needs_size(self):
        """a charge per container, or a lorry, whose size the job does not say: 'box', 'lorry' or ''"""
        if self.lorry or self.extra:
            return ''
        if self.transport:
            return '' if _lorry('%s %s' % (self.name, self.equipment))['sized'] else 'lorry'
        return 'box' if self.unit == 'CONTAINER' and not self.box[:2].isdigit() and not set(self.fee.types) & {'SEAL', 'VGM'} else ''

    def of_size(self, size):
        """for one of the sizes there are"""
        if self.transport:
            self.equipment = size
        self.box = size


def box_of(e):
    """the container a history entry is for: '40HC', '20GP' … '' when it does not say"""
    boxes = sorted({price_scope.container(x) for x in (e.get('equipment') or ()) if re.fullmatch(r"(?:20|40|45)(?:'|FT)?(?:GP|HC|DC|DV|FR|OT|RF)?(?:DG)?", str(x).upper())} - {''})
    return boxes[0] if len(boxes) == 1 else price_scope.asked_box(e.get('uom') or '', e.get('feeText') or '')


def lorry_of(e):
    return _lorry('%s %s' % (e.get('fee') or '', cost_history.equipment_label(e.get('equipment') or ()).replace('·', ' ')))


_ROAD_WORD = re.compile(r'LORR|TRUCK\b|TRUCKS\b|TRAILER|TONN?ER|LOADER\b|LOW\s*-?\s*(?:BED|BOY)|LOWER\s*BED|LO\s*-\s*BED|FLAT|MOVER|HIAB|CRANE|WHEEL|CURTAIN|TIPPER|TILT|(?:STEP|DROP)\s*-?\s*DECK|AXLE|TANKER|\bVANS?\b|\d\s*T\b', re.I)


def _as_box(v, text):
    """1D51: "Haulage 20ft" names no lorry: it is the haulage of a 20ft container, the "Haulage 20GP" of another paper."""
    if v['container'] or v['tonnes'] is not None or v['feet'] not in (20, 40, 45) or _ROAD_WORD.search(str(text or '')):
        return v
    return {**v, 'container': '%g' % v['feet'], 'kind': 'container'}


def _same_lorry(want, have, band=0):
    import trip_requests as T
    kind = want['kind']
    if not want['known']:
        return T.lorry_fits(want, have)[0] >= 40
    if not have['known'] or T._same_kind(kind, have['kind']) is None or (kind in ('crane', 'forklift')) != (have['kind'] in ('crane', 'forklift')) and kind != 'hiab':
        return False
    # the length and the tonnes, where both write them; one of the two must be written by both. A 40 ft lorry is one class: "40 ft, below 22T", "20T 40ft", "40ft"
    wf, hf, wt, ht = want['feet'], have['feet'], want['tonnes'], have['tonnes']
    if wf is not None and hf is not None and abs(hf - wf) > (1 if max(wf, hf) >= 30 else 4):
        return False
    # 1D47: the class of the lorry, whatever each haulier writes; a low loader, a crane and a container go by what is written
    if not band and kind in ('', 'lorry', 'trailer', 'flatbed') and have['kind'] in ('', 'lorry', 'trailer', 'flatbed') and not want['container'] and not have['container']:
        a, b = T.lorry_class(wf, wt), T.lorry_class(hf, ht)
        if a and a == b:
            return True
        if a and b and (wt is None or ht is None) and wf and hf and T.lorry_class(wf, None) != T.lorry_class(hf, None):                # 1D51: a 20 ft lorry is not the 10T one of 24 ft
            return False
    if wt is not None and ht is not None and not wt <= ht <= wt + band and not (wf and hf and wf >= 40 and abs(ht - wt) <= 5):
        return False
    if (wf is not None or wt is not None) and not (wf is not None and hf is not None or wt is not None and ht is not None):
        return False
    if want['container'] and have['container'] and (want['container'][:2] != have['container'][:2] or len(want['container']) > 2 and len(have['container']) > 2 and want['container'] != have['container']):
        return False
    if not want['sized'] and have['kind'] != kind:
        return False
    if want['wheels'] is not None and have['wheels'] is not None and have['wheels'] != want['wheels']:
        return False
    return want['kind'] == have['kind'] or want['kind'] in T._ROAD and have['kind'] in T._ROAD


# a job that takes whole quotations has a row for each kind of fee: such a sum is never the price of one fee (web/kind_history.js compares it with the same sum)
KIND_ROWS = {'FREIGHT & SURCHARGES', 'PORT & HANDLING', 'CUSTOMS & DOCUMENTS', 'DELIVERY & HAULAGE', 'OTHER FEES'}


def kind_row(text):
    t = re.sub(r'\s+', ' ', str(text or '').upper().replace(' AND ', ' & ')).strip()
    return t if t in KIND_ROWS or t.split(', ')[0] in KIND_ROWS and ', ' in t else ''          # 1D51: also "Delivery & haulage, Low loader"


def _break(text):
    """air freight is priced by weight: "+100kg" and "100 kg and above" are '+100', "below 45kg" is '-45' ('' when none is written)"""
    t = str(text or '').upper()
    m = re.search(r'([+<>-]|\bUNDER|\bBELOW|\bABOVE|\bOVER|\bMIN(?:IMUM)?)?\s*(\d{2,4})\s*KGS?\b\s*(\+|&?\s*(?:AND\s+)?(?:ABOVE|UP|BELOW))?', t)
    if not m:
        return ''
    low = (m.group(1) or '') in ('-', '<', 'UNDER', 'BELOW') or 'BELOW' in (m.group(3) or '')
    return ('-' if low else '+') + m.group(2)


def _extra_of(e, text):
    # a row of the register is written as its route and its delivery orders: only its kind of lorry says that it was a pick up
    return trip_extra('%s %s' % (e.get('lorryType') or '', text)) if e.get('source') == 'land' else trip_extra(e.get('fee') or text) if _classify(e.get('fee') or text).primary in _HAULIER else ''


# a fee whose kind already says what it is: "Off-loading" is the unloading, "Idling" the waiting, "Chocking" the lashing
_TOLD = {'LOADING_UNLOADING', 'WAITING', 'LASHING', 'PERMIT', 'ESCORT', 'EXTRA_DROP', 'SHUNTING', 'CANCELLATION'}
_CLEARING = {'CUSTOMS_CLEARANCE', 'CUSTOMS_DECLARATION', 'PERMIT'}


def _no_side(f):
    return fee_map.Fee(f.types, '', *f[2:])


def _into_malaysia(ask):
    return not ask.any_route and price_scope.domestic(ask.dest) is True and price_scope.domestic(ask.origin) is False


def _fee(ask, e):
    """'same', 'related' or ''"""
    text = e.get('feeText') or e.get('fee') or ''
    if kind_row(ask.name) or kind_row(text):
        return 'same' if kind_row(ask.name) == kind_row(text) else ''
    got = _classify(text)
    if ask.lorry:
        types = set(got.types)
        want = {'crane': {'CRANE'}, 'forklift': {'FORKLIFT'}}.get(ask.lorry['kind'], {'TRANSPORT', 'CRANE'} if ask.lorry['kind'] == 'hiab' else {'TRANSPORT'})
        if not types & want:
            return ''
        return 'related' if types - want or _extra_of(e, text) != ask.extra else 'same'
    if ask.fee.types and got.types:
        rel = fee_map.same_fee(ask.fee, got)
        # 1D53: "HIAB 10T", "Lorry 10T with crane" and "Lorry crane 10T" are one lorry
        if rel != 'same' and set(ask.fee.types) | set(got.types) <= {'CRANE', 'TRANSPORT'} and quote_loads.hard_of(ask.name) == 'crane' == quote_loads.hard_of(text) and quote_loads.vehicle_of({'type': ask.name}) and quote_loads.vehicle_of({'type': text}):
            rel = 'same'
        # 1D48: on the way into Malaysia "Customs clearance" is the import's, as "Import customs clearance" says
        if rel == 'related' and set(ask.fee.types) == set(got.types) and set(got.types) <= _CLEARING and {ask.fee.side, got.side} == {'', 'DESTINATION'} and _into_malaysia(ask):
            rel = fee_map.same_fee(_no_side(ask.fee), _no_side(got))
    else:
        a, b = _words(ask.name), _words(text)
        rel = 'same' if a and a == b else ''
    if rel == 'same' and got.primary not in _TOLD and _extra_of(e, text) != ask.extra:
        return 'related'
    return rel


@functools.lru_cache(maxsize=60000)
def _named(text):
    """the trip a lorry's fee names itself: ('SUBANG', 'PORT KLANG') of "Haulage Subang to Port Klang", ('', 'Ipoh') of "Lorry 10T to Ipoh"."""
    import quote_loads
    m = _PICKED.match(str(text or '').strip())                 # 1D60: "Pick up: from Alpha Works, Kapar (Low loader 45ft)", a lorry of another route in a Local job
    if m:
        return (m.group(2), '') if m.group(1).lower() == 'from' else ('', m.group(2))
    got = _classify(text)
    if got.origin and got.destination and quote_loads._NOWHERE.match(got.origin.upper()) and quote_loads._NOWHERE.match(got.destination.upper()):
        return '', ''                                          # "Door to door delivery", "Factory to port": no place at all
    if got.origin and got.destination and not re.search(r'\d|\b(?:FT|FEET|TONS?|BELOW|UNDER|UP)\b', got.origin):
        return got.origin, got.destination
    a = quote_loads.away_of({'type': text, 'rate': 1})
    return (a['from'], a['to']) if a else ('', '')


def _ends(ask, e):
    o, d = _named(e.get('feeText') or e.get('fee') or '') if ask.transport else ('', '')
    return o or e.get('origin') or '', d or e.get('dest') or ''


@functools.lru_cache(maxsize=200000)
def _one_place(a, b, port):
    """port: a charge of a port or a freight — Boilermech Subang ships through Port Klang, Butterworth is Penang's port"""
    if not a or not b:
        return False
    if cost_history.place_score(a, b) >= SAME:
        return True
    return bool(port and price_scope.port_area(a) and price_scope.port_area(a) == price_scope.port_area(b))


def _unit(ask, e):
    """what the price of an entry is for one of: TRIP, CONTAINER, CBM …"""
    if ask.lorry or ask.transport:
        have = lorry_of(e)
        return trip_unit(e.get('uom'), have['container'] or (box_of(e) if ask.lorry else ''), e.get('qty'), e.get('source') == 'land')
    return price_scope.unit(e.get('uom'), _classify(e.get('feeText') or ''), box_of(e))


def _other(ask, e, rel):
    """what differs besides the route, '' when nothing"""
    if rel != 'same':
        return 'fee'
    if ask.lorry:
        have = lorry_of(e)
        if not _same_lorry(ask.lorry, have, ask.band):
            return 'size'
    elif ask.transport:
        want, have = _as_box(_lorry('%s %s' % (ask.name, ask.equipment)), ask.name), _as_box(lorry_of(e), e.get('feeText') or e.get('fee'))
        if want['container'] and have['container'] and not want['tonnes'] and not have['tonnes']:
            want, have = {**want, 'kind': 'container'}, {**have, 'kind': 'container'}
        if want['sized'] and (not have['sized'] or not _same_lorry({**want, 'kind': want['kind'] or have['kind']}, have)):
            return 'size'
    else:
        box = box_of(e)
        if 'AIR_FREIGHT' in ask.fee.types and _break(ask.name) != _break(e.get('fee')):
            return 'size'
        unit = _unit(ask, e)
        free = bool(set(ask.fee.types) & {'SEAL', 'VGM'}) or unit != 'CONTAINER'                      # a seal costs the same for any box
        if ask.box and not (ask.unit and unit and ask.unit != unit) and (box and not price_scope.boxes_agree(ask.box, box) or not box and not free):
            return 'size'
    if ask.unit and _unit(ask, e) != ask.unit:
        return 'unit'
    if e.get('source') == 'review' and not e.get('trusted') or e.get('excludedForLastPrice'):
        return 'open'
    if e.get('source') == 'land' and e.get('lorries') != 1:
        return 'trip'
    return '' if e.get('date') else 'date'


def why_not(ask, e):
    """'' when the entry is the price looked for, None when it is not that fee at all (or differs in more than the route)"""
    rel = _fee(ask, e)
    if not rel:
        return None
    if ask.any_route:
        return _other(ask, e, rel)
    o, d = _ends(ask, e)
    port = not ask.transport
    if _one_place(ask.origin, o, port) and _one_place(ask.dest, d, port):
        return _other(ask, e, rel)
    if rel != 'same' or _other(ask, e, rel):
        return None
    return 'way' if _one_place(ask.origin, d, port) and _one_place(ask.dest, o, port) else 'route'


def _who(e):
    k = cost_history._supplier_text(e.get('supplier') or '')
    return cost_history._SUPPLIER_CODES.get(k, k) or str(e.get('supplier') or '').strip().upper()


def _keys(e):
    """what makes two quoted prices one: the same supplier, price, fee, route and day — or the same quotation number"""
    if e.get('source') not in ('quotation', 'record'):
        return []
    text = e.get('feeText') or e.get('fee') or ''
    ref = re.sub(r'[^A-Z0-9]', '', str(e.get('quoteRef') or '').upper())
    same = (_who(e), round(e['unitRate'], 2), _words(text) or text, (cost_history._last_route(e.get('origin')), cost_history._last_route(e.get('dest'))))
    return [('day', *same, e.get('date'), _raw(e.get('uom')))] + ([('ref', *same, ref)] if len(ref) >= 4 else [])


def once(rows):
    """One price kept in several places counts once. A quotation of Quote Data stands for the jobs that took it at its own price ('usedIn': their numbers);
    a job that was copied, or a paper saved twice, is the first one."""
    out, papers, seen = [], {}, {}
    for e in rows:
        if e.get('source') == 'record':
            papers.setdefault((e.get('quoteId'), round(e['unitRate'], 2)), []).append(e)
    for e in sorted(rows, key=lambda e: (e.get('source') != 'record', str(e.get('date') or ''), str(e.get('ref') or ''))):
        if e.get('source') == 'quotation' and e.get('quoteId'):
            own = papers.get((e['quoteId'], round(e['unitRate'], 2)))
            if own:
                for p in own[:1]:
                    p.setdefault('usedIn', [])
                    if e.get('ref') and e['ref'] not in p['usedIn']:
                        p['usedIn'].append(e['ref'])
                continue
        keys = _keys(e)
        if keys:
            hit = next((seen[k] for k in keys if k in seen), None)
            if hit is not None and hit.get('id') != e.get('id') and not (hit.get('source') == e.get('source') == 'quotation' and hit.get('ref') == e.get('ref')):
                continue
            for k in keys:
                seen.setdefault(k, e)
        out.append(e)
    return out


def asks_for(ask, names):
    """1D52 (asked): the same question in the words of the job's own suppliers: the row "Customs clearance" holds the "Forwarding fee" of one of them, so an earlier
    "Forwarding fee" is an earlier price of that row. Names that say the same as the row's are left out."""
    out, had = [], {_words(ask.name) or ask.name}
    fee, origin, dest, equipment, uom, lorry, any_route = ask.args
    for n in list(names or ())[:12]:
        n = str(n or '').strip()[:200]
        k = _words(n) or n
        if not n or k in had or kind_row(n):
            continue
        had.add(k)
        a = Ask(n, origin, dest, '' if lorry else equipment, uom, n if lorry else '', any_route, ask.size, ask.band)
        if bool(a.lorry) == bool(ask.lorry) and (ask.lorry or a.transport == ask.transport):
            out.append(a)
    return out


def _agrees(ask, alt, e):
    """a price found by another supplier's words is never one of another lorry or container than the row is for"""
    if ask.lorry or ask.transport:
        import quote_loads as QL
        mine, have = QL.facts_of('%s %s' % (ask.name, (ask.lorry or {}).get('label') or ask.equipment)), QL.facts_of(e.get('feeText') or e.get('fee') or '')
        return not (mine[0] or mine[1]) or not (have[0] or have[1]) or QL.one_lorry(mine, have)
    box = box_of(e)
    return not (ask.box and box) or bool(price_scope.boxes_agree(ask.box, box))


def collect(entries, ask, exclude_ref='', names=()):
    """(the entries that are that price, {why: how many are left out}, those left out for another reason than the route, {container size: how many} when the job
    does not say which)"""
    import job_numbers
    mine = {e.get('quoteId') for e in entries if exclude_ref and e.get('quoteId') and e.get('source') == 'quotation' and _is(e.get('ref'), exclude_ref, job_numbers)}
    own = {k for e in entries if exclude_ref and e.get('source') == 'quotation' and isinstance(e.get('unitRate'), (int, float)) and _is(e.get('ref'), exclude_ref, job_numbers) for k in _keys(e)}
    days = {k[5] for k in own if k[0] == 'day'}
    # a copy of this job (the same supplier, price, fee, route and day), or the quotation it was typed from, is this job's own price, not an earlier one
    copy = lambda e: bool(own) and (e.get('date') in days or bool(e.get('quoteRef'))) and any(k in own for k in _keys(e))
    live = [e for e in map(_trip, entries) if _live(e, exclude_ref, mine, job_numbers) and not copy(e)]
    sizes, by_size = {}, ask.needs_size() or ask.size and 'chosen'
    if by_size:
        whole = ask.whole()
        for e in live:
            if why_not(whole, e) == '':
                have = lorry_of(e) if ask.transport else None
                size = (have['label'] if have['sized'] else '') if ask.transport else box_of(e)
                if size:
                    sizes.setdefault(size, []).append(e)
        sizes = {k: len(once(cost_history._dedupe([dict(e) for e in v]))) for k, v in sizes.items()}
        if not ask.size and sizes:
            ask.of_size(max(sorted(sizes), key=lambda k: sizes[k]))
    by, more = {}, asks_for(ask, names)
    for e in live:
        why = why_not(ask, e)
        if why in (None, 'fee', 'size') and more and any(why_not(a, e) == '' and _agrees(ask, a, e) for a in more):
            why = ''
        if why is not None:
            by.setdefault(why, []).append(dict(e, why=why))
    if not ask.unit and by.get(''):
        # the job's price does not say its unit: one unit is shown, the one most of them have, never two in one line
        units = [_unit(ask, e) for e in by['']]
        ask.unit = max(sorted(set(units)), key=lambda u: (bool(u), units.count(u)))
        by['unit'] = by.get('unit', []) + [dict(e, why='unit') for e, u in zip(by[''], units) if u != ask.unit]
        by[''] = [e for e, u in zip(by[''], units) if u == ask.unit]
    clean = {why: once(cost_history._dedupe(rows)) for why, rows in by.items()}
    good = clean.pop('', [])
    # a job that took one of these quotations at its price says the same price once more, perhaps without its unit: it is no other price
    papers = {(e.get('quoteId'), round(e['unitRate'], 2)): e for e in good if e.get('source') == 'record'}
    for why, rows in clean.items():
        for e in [e for e in rows if e.get('source') == 'quotation' and (e.get('quoteId'), round(e['unitRate'], 2)) in papers]:
            used = papers[(e['quoteId'], round(e['unitRate'], 2))].setdefault('usedIn', [])
            if e.get('ref') and e['ref'] not in used:
                used.append(e['ref'])
            rows.remove(e)
    rest = [e for why, rows in clean.items() if why != 'route' for e in rows]
    return good, {why: len(clean[why]) for why in WHY if clean.get(why)}, sorted(rest, key=lambda e: str(e.get('date') or ''), reverse=True), sizes


def _trip(e):
    """a row of the Excel transport register: one trip, its amount the price of it, on the day it drove"""
    if e.get('source') != 'land' or e.get('unitRate') is not None or not isinstance(e.get('net'), (int, float)):
        return e
    d = str(e.get('tripDate') or '')
    return dict(e, unitRate=e['net'], qty=1.0, uom=e.get('uom') or 'TRIP', date=d if '2015' < d[:4] < '2100' else e.get('date') or '')


def _is(ref, number, job_numbers):
    return str(ref or '') == str(number) or job_numbers.same(ref, number)


def _live(e, exclude_ref, mine, job_numbers):
    if not isinstance(e.get('unitRate'), (int, float)) or e['unitRate'] <= 0:
        return False
    if e.get('source') in ('quotation', 'record') and e.get('quoteId') and e['quoteId'] in mine:
        return False                                                                   # the paper this job's own price comes from is not its history
    return not (exclude_ref and e.get('source') == 'quotation' and _is(e.get('ref'), exclude_ref, job_numbers))
