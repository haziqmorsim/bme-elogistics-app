"""1C64b · What a price depends on, so that a quoted rate is compared only with invoices of the same thing.

  scope(fee)        where the price is set:
                      LANE       the whole way — ocean / air freight and the lane surcharges (EBS, BAF, LSS, GRI, PSS …):
                                 the same loading port and the same destination
                      ORIGIN     at the loading port, for the shipment — THC, seal, telex release, B/L, SMK, EDI, VGM,
                                 documentation, depot gate …: the same port area and the same kind of trade (inside Malaysia,
                                 or export), whatever the destination
                      DEST       at the discharge port ("THC destination", "D/O fee"): the same destination
                      TRANSPORT  land transport — the exact two places (the History check's rule, unchanged)
  port_area(text)   the port a place ships through: Boilermech Subang, Shah Alam, Klang, Kuala Lumpur, Rawang and
                    Westport / Northport all ship through Port Klang
  country(text)     'Malaysia', another country, or '' when the place is not known
  unit(uom, fee, container)
                    the unit the rate is per: CONTAINER, SHIPMENT (per B/L, set, job), CBM, KG, MT, TRIP …; "UNIT", "UN", "EA"
                    mean one container for a container charge and one shipment for a document charge
  container(text)   20GP / 40GP / 40HC / 20FR / 40FR / 40OT …; "20", "20FT" is a 20 ft general box; "FR" alone has no size
"""
import functools
import json
import re
from pathlib import Path

from cost_history import place_keys, strict_uom

LANE_TYPES = {'OCEAN_FREIGHT', 'AIR_FREIGHT', 'EMERGENCY_SURCHARGE', 'LOW_SULPHUR', 'LOW_SULPHUR_FUEL', 'LOW_SULPHUR_ANY', 'BAF', 'FAF', 'CAF', 'GRI', 'PEAK_SEASON',
              'WAR_RISK', 'CONGESTION', 'IMBALANCE', 'RATE_RESTORATION', 'FREIGHT_RATE_SURCHARGE', 'COST_RECOVERY',
              'SABAH_SURCHARGE', 'INSURANCE', 'OOG', 'DG_SURCHARGE', 'CARGO_TRACKING_NOTE', 'OVERLENGTH', 'OVERWEIGHT', 'ALL_IN', 'FOB_PACKAGE', 'CANAL', 'EMISSION'}
DEST_ONLY = {'DELIVERY_ORDER', 'IMPORT_DUTY'}
CONTAINER_TYPES = {'THC', 'THC_RATE_INCREASE', 'SEAL', 'VGM', 'DEPOT_GATE', 'LIFT_ON_OFF', 'STUFFING', 'CONTAINER_MAINTENANCE',
                   'CONTAINER_CLEANING', 'ISPS', 'OCEAN_FREIGHT', 'EMERGENCY_SURCHARGE', 'LOW_SULPHUR', 'LOW_SULPHUR_FUEL', 'LOW_SULPHUR_ANY', 'BAF', 'FAF', 'CAF',
                   'GRI', 'PEAK_SEASON', 'WAR_RISK', 'CONGESTION', 'IMBALANCE', 'RATE_RESTORATION', 'FREIGHT_RATE_SURCHARGE',
                   'COST_RECOVERY', 'OOG', 'DG_SURCHARGE', 'OVERLENGTH', 'OVERWEIGHT', 'HAULAGE_RECOVERY', 'CHANNEL_MAINTENANCE',
                   'DETENTION', 'DEMURRAGE', 'STORAGE', 'LASHING', 'DG_SURVEY', 'DG_SUBMISSION', 'CANAL', 'EMISSION'}
SHIPMENT_TYPES = {'BILL_OF_LADING', 'AIR_WAYBILL', 'TELEX', 'SMK', 'EDI', 'DOCUMENTATION', 'FORWARDING', 'AGENCY', 'CUSTOMS_DECLARATION',
                  'CUSTOMS_CLEARANCE', 'CUSTOMS_EXAMINATION', 'MANIFEST', 'DELIVERY_ORDER', 'EFC', 'GATE_PASS', 'PERMIT',
                  'INSURANCE', 'SURVEY', 'FUMIGATION', 'LOCAL_CHARGES', 'PORT_CHARGES', 'DISBURSEMENT', 'AGENCY_RECOVERY',
                  'ADDITIONAL_JOB', 'FREE_ZONE', 'JETTY', 'OOG_INSPECTION', 'ALL_IN', 'FOB_PACKAGE', 'CARGO_TRACKING_NOTE',
                  # 1D62: papers and filings are once for the shipment too, whatever word the supplier gives for the unit
                  'CERTIFICATE_OF_ORIGIN', 'CERTIFICATE_OF_CONFORMITY', 'AMS', 'ENS', 'ISF', 'COURIER', 'PHYTOSANITARY', 'ISPM', 'HANDLING', 'ADMIN'}
# a place in the Klang Valley ships through Port Klang
_KLANG = {'PORT KLANG', 'SUBANG', 'SHAH ALAM', 'KLANG', 'KUALA LUMPUR', 'RAWANG'}
_MY_STRONG = _KLANG | {'PASIR GUDANG', 'TANJUNG PELEPAS', 'PENANG', 'KUANTAN', 'BINTULU', 'SIBU', 'TAWAU', 'LAHAD DATU',
                       'SANDAKAN', 'KOTA KINABALU', 'KUCHING', 'MIRI', 'KLIA'}
_FOREIGN_STRONG = {'SURABAYA': 'Indonesia', 'JAKARTA': 'Indonesia', 'ABIDJAN': 'Ivory Coast', 'SINGAPORE': 'Singapore',
                   'SHANGHAI': 'China'}
_MY_STATES = {'SELANGOR', 'JOHOR', 'PAHANG', 'PERAK', 'KEDAH', 'KELANTAN', 'TERENGGANU', 'MELAKA', 'MALACCA', 'SABAH',
              'SARAWAK', 'PERLIS', 'PUTRAJAYA', 'LABUAN', 'MALAYSIA', 'NEGERI SEMBILAN'}
APP = Path(__file__).resolve().parent.parent


def scope(fee):
    """LANE, ORIGIN, DEST or TRANSPORT for a fee_map.Fee."""
    types = set(fee.types or ())
    if fee.primary == 'TRANSPORT':
        return 'TRANSPORT'
    if fee.side == 'DESTINATION' or (types and types <= DEST_ONLY):
        return 'DEST'
    if types & LANE_TYPES:
        return 'LANE'
    return 'ORIGIN'


def scope_label(sc):
    # 1C64d: compared on the same route for every fee (the same "from" and the same "to")
    return {'LANE': 'compared on the same route (from → to)', 'ORIGIN': 'compared on the same route (from → to)',
            'DEST': 'compared on the same route (from → to)', 'TRANSPORT': 'compared for these two places'}.get(sc, '')


@functools.lru_cache(maxsize=1)
def _gazetteer():
    """{UPPER NAME: country} of the towns and ports the app knows (web/bm_places_data.js, data/ports.json)."""
    out = {}
    try:
        text = (APP / 'web' / 'bm_places_data.js').read_text(encoding='utf-8')
        states = json.loads(re.search(r'states:(\[[^\]]*\])', text).group(1))
        local = int(re.search(r'local:(\d+)', text).group(1))
        for name, st, aliases in re.findall(r'\["((?:[^"\\]|\\.)*)",-?[\d.]+,-?[\d.]+,"[a-z]+\d*",(\d+)(?:,\[((?:"[^"]*",?)*)\])?', text):
            country = 'Malaysia' if int(st) < local else states[int(st)] if int(st) < len(states) else ''
            for n in [name] + re.findall(r'"([^"]+)"', aliases or ''):
                key = re.sub(r'[^A-Z0-9 ]', ' ', n.upper()).strip()
                key = re.sub(r'\s+', ' ', key)
                if len(key) >= 4:
                    out.setdefault(key, country)
        for st in states:
            out.setdefault(st.upper(), 'Malaysia' if states.index(st) < local else st)
    except Exception:  # noqa: BLE001 — without the list only the built-in names are known
        pass
    try:
        for p in json.load(open(APP / 'data' / 'ports.json', encoding='utf-8'))['ports']:
            for n in [p.get('name') or ''] + list(p.get('aliases') or []):
                key = re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9 ]', ' ', n.upper())).strip()
                if len(key) >= 4:
                    out[key] = p.get('country') or ''
    except Exception:  # noqa: BLE001
        pass
    return out


@functools.lru_cache(maxsize=20000)
def country(text):
    """'Malaysia', another country, or '' — from the place names the app knows."""
    raw = str(text or '')
    if not raw.strip():
        return ''
    strong, _, states = place_keys(raw)
    up0 = ' ' + re.sub(r'[^A-Z0-9 ]', ' ', raw.upper()) + ' '
    # 1C64c: a country written out wins ("Boilermech … Indonesia"), and "PT …" is an Indonesian company
    # (PT. Boilermech is not Boilermech Subang)
    for word, ctry in (('INDONESIA', 'Indonesia'), ('SINGAPORE', 'Singapore'), ('THAILAND', 'Thailand'), ('VIETNAM', 'Vietnam'),
                       ('PHILIPPINES', 'Philippines'), ('BRUNEI', 'Brunei'), ('CHINA', 'China'), ('INDIA', 'India')):
        if re.search(r'\b%s\b' % word, up0):
            return ctry
    if re.search(r'^\s*PT\b|\bPT\s+[A-Z]', up0):
        return 'Indonesia'
    if strong & _MY_STRONG:
        return 'Malaysia'
    for k, c in _FOREIGN_STRONG.items():
        if k in strong:
            return c
    up = ' ' + re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9 ]', ' ', raw.upper())) + ' '
    if re.search(r'\b(?:%s)\b' % '|'.join(_MY_STATES), up) or re.search(r'\bBOILER\s*ME?R?CH\b', up) and not re.search(r'\bPT\b', up):
        return 'Malaysia'
    gaz = _gazetteer()
    words = up.split()
    best = ''
    for n in (4, 3, 2, 1):                         # the longest name first: "Port of Abidjan" before "Port"
        for i in range(len(words) - n + 1):
            key = ' '.join(words[i:i + n])
            if key in gaz and gaz[key]:
                return gaz[key]
    return best


def domestic(text):
    """True inside Malaysia, False abroad, None when the place is not known."""
    c = country(text)
    return None if not c else c == 'Malaysia'


def port_area(text):
    """The port a place ships through, for charges set at a port ('' when not known)."""
    strong, _, _ = place_keys(text)
    if strong & _KLANG:
        return 'PORT KLANG'
    return next(iter(sorted(strong)), '')


def area_match(query, *values):
    """The same place, or two places that ship through the same port (Boilermech Subang and Port Klang)."""
    import fee_map
    if fee_map.place_match(query, *values):
        return True
    qa = port_area(query)
    return bool(qa) and any(v and port_area(v) == qa for v in values)


def container(text):
    """'20GP', '40HC', '40FR', 'FR' (no size), '' — a 20 or 40 written alone is a general-purpose box."""
    s = re.sub(r'\s+', '', str(text or '').upper().replace('’', "'").replace('′', "'"))
    s = s.replace('FLATRACK', 'FR').replace('OPENTOP', 'OT').replace('HIGHCUBE', 'HC').replace('HQ', 'HC')
    m = re.search(r"(20|40|45)(?:'|FT|FEET)?(GP|HC|DC|DV|FR|OT|RF)?", s)
    if m:
        kind = {'DC': 'GP', 'DV': 'GP', None: 'GP', '': 'GP'}.get(m.group(2), m.group(2))
        return m.group(1) + kind
    m = re.search(r'(?<![A-Z])(FR|OT|HC|RF)(?![A-Z])', s)
    return m.group(1) if m else ''


_GENERIC = {'', 'UNIT', 'UNITS', 'UN', 'EA', 'EACH', 'PCS', 'PC', 'NO', 'NOS', 'LOT', 'LS', 'LUMPSUM'}
_PER_SHIPMENT = {'SHIPMENT', 'SHIP', 'SHP', 'SHPT', 'BOL', 'HBL', 'MBL', 'AWB', 'BL', 'SET', 'JOB', 'CONSIGNMENT', 'DOC', 'DOCUMENT', 'DECLARATION', 'ENTRY', 'K1', 'K2', 'K8'}


def unit(uom, fee, box=''):
    """The unit a rate is per (see the module note); '' when it cannot be told."""
    raw = re.sub(r'[^A-Z0-9/]', '', str(uom or '').upper().replace('³', '3'))
    if container(uom) and re.fullmatch(r"(?:20|40|45)(?:FT)?(?:GP|HC|HQ|DC|DV|FR|OT|RF)?(?:DG)?|FR|OT", raw):
        return 'CONTAINER'
    if raw in ('CONTAINER', 'CONTAINERS', 'CONT', 'CONTS', 'CONTR', 'CNTR', 'CNTRS', 'BOX', 'TEU', 'FEU', 'PERCONTAINER', 'PERCNTR', 'PERCONT', 'CTNR'):      # 1D45: Quote Data writes CONT
        return 'CONTAINER'
    types = set(fee.types or ())
    if raw in _GENERIC:
        if raw in ('LOT', 'LS', 'LUMPSUM'):
            return 'SHIPMENT' if types & SHIPMENT_TYPES else 'LOT'
        if types & CONTAINER_TYPES and (box or fee.containers or not types & SHIPMENT_TYPES):
            return 'CONTAINER'
        if types & SHIPMENT_TYPES:
            return 'SHIPMENT'
        return ''
    s = strict_uom(uom)
    if s in _PER_SHIPMENT or raw in _PER_SHIPMENT or raw in ('PERBL', 'PERSET', 'PERJOB', 'PERSHIPMENT'):
        return 'SHIPMENT'
    if s in ('CBM', 'RT', 'W/M', 'FRT'):
        return 'CBM'
    return s


def unit_label(u):
    return {'CONTAINER': 'per container', 'SHIPMENT': 'per shipment (B/L, set, job)', 'CBM': 'per CBM / RT', 'KG': 'per kg',
            'MT': 'per tonne', 'TRIP': 'per trip', 'LOT': 'per lot'}.get(u, ('per ' + u.lower()) if u else 'unit not known')


def asked_box(*texts):
    """The box asked for, from the fee line and its unit: a size wins over a kind alone ("FR" + "40'FR" → 40FR)."""
    boxes = [container(t) for t in texts if container(t)]
    sized = [b for b in boxes if b[:2].isdigit()]
    if sized:
        kinds = {b for b in boxes if not b[:2].isdigit()}
        fit = [b for b in sized if not kinds or b[2:] in kinds]
        return (fit or sized)[0]
    return boxes[0] if boxes else ''


def boxes_agree(want, got):
    """Strict: the same size and kind ('40' = '40GP'); a kind without a size never counts as the same box."""
    w, g = container(want), container(got)
    return bool(w and g and w == g and w[:2].isdigit())
