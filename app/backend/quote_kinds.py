"""BoilerMech 1C87 · the kind of a supplier's fee, for the server's own reading of a quotation — the same rules as
BMQuoteCalc.bucketOf (web/quote_record_calc.js) and the fee families of quote_aligner.js.

    kind(line, rec=None) -> 'freight' | 'port' | 'docs' | 'haul' | 'other'
    family(text)         -> the fee family ('OCEAN_FREIGHT', 'THC', 'CUSTOMS' …) or ''

freight · freight & surcharges; port · port & handling; docs · customs & documents; haul · delivery & haulage;
other · fumigation, insurance, cancellation and the rest. tests/python/test_v1c87_kinds.py checks that the browser and
the server give every fee the same kind."""
import re

import fee_names

_F = re.I | re.A
KINDS = ('freight', 'port', 'docs', 'haul', 'other')
LABELS = {'freight': 'Freight & surcharges', 'port': 'Port & handling', 'docs': 'Customs & documents', 'haul': 'Delivery & haulage', 'other': 'Other fees'}

# as quote_aligner.js FAMILIES — most specific first
FAMILIES = [(k, re.compile(p, _F)) for k, p in (
    ('TAX', r'\b(sst|gst|vat|service\s+tax|sales\s+tax|tax)\b'),
    ('THC_INCREASE', r'\b(thc|terminal\s+handling)\b.*\b(increase|rise|adjust)'),
    ('LSF', r'\b(lsf|low\s*sul(ph|f)ur\s+fuel\w*|imo\s*2020)\b'),
    ('LSS', r'\b(lss|low\s*sul(ph|f)ur(\s+(surcharge|charges?|fee))?)\b'),
    ('ECRS', r'\b(ecrs|emission\s+control|eca\s+surcharge)\b'),
    ('BUNKER', r'\b(baf|faf|buc|bunker|ebs|fuel\s+adjust\w*|fuel\s+surcharge|fsc)\b'),
    ('RATE_RESTORATION', r'\b(rr|rate\s+restoration)\b'),
    ('CHANNEL', r'\b(channel\s+maintenance(\s+(recovery|charges?|fee|surcharge))?|cmr)\b'),
    ('RECOVERY', r'\b(cost\s+recovery|maintenance\s+recovery|recovery\s+(surcharge|charges?)|emergency\s+cost)\b'),
    ('ADJUSTMENT', r'\b(caf|taf|currency\s+adjust\w*|transport\s+adjust\w*|adjustment\s+factor)\b'),
    ('WAR_CONGESTION', r'\b(war\s+risk|wrs|congestion|piracy|security\s+surcharge|isps|international\s+ship\s+and\s+port)\b'),
    ('PEAK_GRI', r'\b(gri|general\s+rate\s+increase|pss|peak\s+season)\b'),
    ('CMC', r'\b(cmc|container\s+maintenance)\b'),
    ('CLEANING', r'\b(container|cntr|depot|box)\s+(clean\w*|wash\w*)|\b(cleaning|washing)\s+(fee|charges?)\b'),
    ('BILL_OF_LADING', r'(\bb\s*/\s*l\b|\bbl\b|\bbill\s+of\s+lading\b|\bof\s+lading\b|\bbol\b|\btelex\b|\bseaway\b|\bobl\b|\bsurrender\b)'),
    ('DELIVERY_ORDER', r'(\bd\s*/\s*o\b|\bdelivery\s+order\b|\bdo\s+(fee|charge)|\backnowledge?ment\s+of\s+do\b)'),
    ('THC', r'\b(o?thc|dthc|terminal\s+handling|terminal\s+charges?|thd)\b'),
    ('EDI', r'\b(edi|e-?manifest|dagang\s*net|ams|ens|afr|isf|manifest)\b'),
    ('SEAL', r'\bseals?\b'),
    ('VGM', r'\b(vgm|solas|verified\s+gross\s+mass|weighing|weighbridge)\b'),
    ('CUSTOMS', r'\b(customs?|k1|k2|k8|k9|declaration|clearance|forwarding|fwd|brokerage)\b'),
    ('DOCUMENTATION', r'\b(doc|docs|document|documents|documentation|smk|certificate\s+of\s+origin|coo\s+fee)\b'),
    ('GATE_DEPOT', r'\b(gate|depot|lift\s*on|lift\s*off|lolo|empty\s+return|empty\s+pick\s*up)\b'),
    ('CFS_LCL', r'\b(cfs|lcl\s+(handling|charges?|fee)|consolidation|devanning|deconsol\w*)\b'),
    ('STUFFING', r'\b(stuffing|unstuffing|stuff|loading\s+labou?r|lashing|securing|dunnage|choking|packing|crating|shoring)\b'),
    ('CRANE', r'\b(crane|forklift|rigging|riggers?|lifting|heavy\s+lift|hiab)\b'),
    ('STORAGE', r'\b(storage|warehous\w*|demurrage|(?<!truck\s)(?<!lorry\s)(?<!trailer\s)(?<!vehicle\s)detention|(?<!truck\s)(?<!lorry\s)(?<!trailer\s)(?<!crane\s)(?<!forklift\s)(?<!vehicle\s)(?<!loader\s)rental)\b'),
    ('FUMIGATION', r'\b(fumigat\w*|ispm|phyto\w*)\b'),
    ('INSURANCE', r'\binsurance\b'),
    ('PERMIT_ESCORT', r'\b(permit|escort|police|route\s+survey|over\s*-?\s*(dimension|width|length|size|height)|oog|odc|jpj)\b'),
    ('TOLL', r'\btolls?\b'),
    ('WAITING', r'\b(waiting|standby|stand-by|overnight|truck\s+detention)\b'),
    ('PORT_CHARGES', r'\b(port\s+(charges?|dues)|wharfage|berthing|pilotage|harbou?r\s+dues|jetty\s+(fee|charges?))\b'),
    ('AIR_FREIGHT', r'\bair\s+freight\b'),
    ('OCEAN_FREIGHT', r'(\bo\s*/\s*f\b|\b(ocean|sea|coastal|barge|basic|marine|vessel|shipping|main|international|domestic)\s+freight\b'
                      r'|(?<!\broad\s)(?<!\bland\s)(?<!\binland\s)(?<!\brail\s)\bfreight\b)'),
    ('HAULAGE', r'\b((road|land|inland|rail)\s+freight|cartage|haulage|trucking|transport\w*|tran?sportation|tranport\w*|lorry|lorries|prime\s+mover'
                r'|trailer|low\s*-?\s*loader|flatbed|delivery|pick\s*-?\s*up|collection|drayage|inland|trucks?|side\s*-?\s*loaders?|tippers?|low(?:er)?\s*-?\s*(?:bed(?:d?er)?|boy)s?|lower\s*loader|lo\s*-\s*(?:bed|loader)s?|l\s*/\s*loaders?|self\s*-?\s*loaders?|tilt\s*-?\s*(?:tray|bed)s?|curtain\s*-?\s*sid(?:e|er|ed)s?|(?:step|drop)\s*-?\s*deck|multi\s*-?\s*axles?|vans?)\b'),
    ('SURVEY_INSPECTION', r'\b(survey(or)?|inspection|tally(ing)?|examination|pre-?shipment)\b'),
    ('COURIER', r'\b(courier|postage|dhl|fedex|ups\s+(fee|charge))\b'),
    ('HANDLING_ADMIN', r'\b(handling|admin\w*|agency|service\s+(fee|charge)|coordination|processing)\b'),
)]
_LEAD_HAUL = re.compile(r'^\s*(pick\s*-?\s*up|trucking|haulage|transport(ation)?|lorry|prime\s+mover|delivery(?!\s+order))\b', _F)
_HAUL_FUEL = re.compile(r'^\s*(haulage|transport\w*|trucking|lorry|inland)\b.*\b(fuel|surcharge)\b', _F)
_TO_FROM = re.compile(r'\b(to|from|ex)\b', _F)


def family(text):
    """The fee family of a fee name (quote_aligner.js family): the name in its standard spelling first."""
    s = ' ' + fee_names.standard(text) + ' '
    if _LEAD_HAUL.search(s) and _TO_FROM.search(s):
        return 'HAULAGE'
    if _HAUL_FUEL.search(s):   # 1D32: the lorry's fuel, not the ship's bunker
        return 'HAULAGE'
    return next((k for k, rx in FAMILIES if rx.search(s)), '') or _OF_TYPE.get(_type_of(text), '')


# 1D62: a name no family knows, by the kind of fee it is (as OF_TYPE of quote_aligner.js and TYPE_KIND of quote_record_calc.js): "HAWB" is a paper, "FCZ" a port's charge
_OF_TYPE = {t: f for f, types in {
    'OCEAN_FREIGHT': 'OCEAN_FREIGHT', 'AIR_FREIGHT': 'AIR_FREIGHT', 'THC': 'THC', 'BILL_OF_LADING': 'BILL_OF_LADING TELEX', 'DELIVERY_ORDER': 'DELIVERY_ORDER', 'DOCUMENTATION': 'DOCUMENTATION SMK', 'SEAL': 'SEAL',
    'VGM': 'VGM', 'EDI': 'EDI AMS ENS ISF MANIFEST', 'CUSTOMS': 'CUSTOMS_CLEARANCE CUSTOMS_DECLARATION CUSTOMS_EXAMINATION FORWARDING', 'HANDLING_ADMIN': 'AGENCY HANDLING ADMIN', 'CFS_LCL': 'LCL_HANDLING',
    'PORT_CHARGES': 'PORT_CHARGES JETTY', 'HAULAGE': 'TRANSPORT', 'FUMIGATION': 'FUMIGATION ISPM PHYTOSANITARY', 'INSURANCE': 'INSURANCE', 'GATE_DEPOT': 'LIFT_ON_OFF DEPOT_GATE GATE_PASS',
    'STORAGE': 'STORAGE DETENTION DEMURRAGE', 'WAITING': 'WAITING', 'STUFFING': 'STUFFING LASHING PACKING', 'CRANE': 'CRANE FORKLIFT', 'BUNKER': 'BAF FAF EMERGENCY_SURCHARGE', 'RATE_RESTORATION': 'RATE_RESTORATION',
    'CHANNEL': 'CHANNEL_MAINTENANCE', 'WAR_CONGESTION': 'CONGESTION WAR_RISK ISPS', 'PEAK_GRI': 'GRI PEAK_SEASON', 'ADJUSTMENT': 'CAF TAF', 'RECOVERY': 'COST_RECOVERY', 'CMC': 'CONTAINER_MAINTENANCE',
    'CLEANING': 'CONTAINER_CLEANING', 'PERMIT_ESCORT': 'PERMIT ESCORT', 'TOLL': 'TOLL', 'TAX': 'VAT', 'COURIER': 'COURIER', 'SURVEY_INSPECTION': 'SURVEY'}.items() for t in types.split()}
_TYPE_KIND = {t: k for k, types in {
    'freight': 'IMBALANCE CANAL EMISSION EMERGENCY_SURCHARGE DG_SURCHARGE FREIGHT_RATE_SURCHARGE SABAH_SURCHARGE ALL_IN', 'port': 'AIRPORT FOB_PACKAGE LOCAL_CHARGES LOCAL_CONTAINER_HANDLING BREAKBULK WAREHOUSE_HANDLING FREE_ZONE',
    'docs': 'AIR_WAYBILL CERTIFICATE_OF_ORIGIN CERTIFICATE_OF_CONFORMITY IMPORT_DUTY DG_SUBMISSION CARGO_TRACKING_NOTE', 'haul': 'EXTRA_DROP SHUNTING LOADING_UNLOADING REMOTE_AREA'}.items() for t in types.split()}


def _type_of(text):
    try:
        import fee_map
        return fee_map.classify(text).primary
    except Exception:   # noqa: BLE001
        return ''


_FAM = {'freight': re.compile(r'^(OCEAN_FREIGHT|AIR_FREIGHT|BUNKER|LSF|LSS|RATE_RESTORATION|CMC|CHANNEL|RECOVERY|THC_INCREASE|ECRS|ADJUSTMENT|WAR_CONGESTION|PEAK_GRI|VGM)$'),
        'port': re.compile(r'^(THC|CLEANING|CFS_LCL|HANDLING_ADMIN|GATE_DEPOT|STUFFING|PORT_CHARGES|STORAGE|SEAL)$'),
        'docs': re.compile(r'^(CUSTOMS|DOCUMENTATION|BILL_OF_LADING|DELIVERY_ORDER|PERMIT_ESCORT|SURVEY_INSPECTION|TAX|EDI|COURIER)$'),
        'haul': re.compile(r'^(HAULAGE|CRANE|TOLL|WAITING)$')}
# words of each kind beyond the fee families — English and Malay, as quotations write them
W_OTHER = re.compile(r'fumigat|insurance|insurans|ispm|phyto|cancel|batal|penalt|bank\s+charge|admin\s+for\s+payment|discount|rebate|potongan|diskaun', _F)
W_ALLIN = re.compile(r'\ball[\s-]*in\b|door[\s-]*to[\s-]*(door|port)|port[\s-]*to[\s-]*door|\bd2d\b|\bdtd\b|\bddp\b|\bdap\b\s+rate|total\s+package'
                     r'|lump\s*sum\s+(rate|price)\s+for\s+(the\s+)?shipment', _F)
W_HAUL = re.compile(r'transport|haulage|lorry|lorries|truck|trailer|flatbed|low\s*-?(bed|loader)|prime\s+mover|deliver|pick[\s-]*up|collection|cartage'
                    r'|tipper|wheeler|\b\d{1,2}\s*-?\s*(t|ton|tonne)s?\b.*\b(lorry|truck)|crane|forklift|rigg|lifting|hiab|mobili[sz]|demobili[sz]'
                    r'|manpower|man\s*power|labou?r|worker|unload|offload|loading|escort\s+vehicle|waiting|standby|toll|overnight|pengangkutan|\blori\b'
                    r'|\btrak\b|treler|hantar|penghantaran|memunggah|punggah|\bmuat\b|pekerja|buruh|menunggu|\btol\b|kren'
                    r'|low(?:er)?\s*-?\s*(?:bed|boy|loader)|\blo\s*-\s*(?:bed|loader)|\bl\s*/\s*loader|\bvans?\b|(?:step|drop)\s*-?\s*deck|self\s*-?\s*loader|side\s*-?\s*(?:loader|lifter)|tilt\s*-?\s*(?:tray|bed)|car\s*carrier|curtain\s*-?\s*sid|multi\s*-?\s*axle|\btanker\s*\d|flat\s*-?\s*bed|\bplatform\s*(?:lorr|truck|trailer|\d)|^\s*platform\b|\d\s*(?:t|ft|ton)\s*platform', _F)
W_DOCS = re.compile(r'custom|kastam|declar|pengisytiharan|borang|document|dokumen|permit|lesen|licen[cs]e|\bk[1-9]\b|smk|forwarding|agency|ejen|miti'
                    r'|micci|sirim|endorse|cpc|certificate|sijil|\bcoo\b|form\s+[a-z]\b|\bb\s*/\s*l\b|bill\s+of\s+lading|way\s*bill|\bawb\b|\bd\s*/\s*o\b'
                    r'|delivery\s+order|\bedi\b|manifest|telex|courier|duty|duti|cukai|\btax\b|\bc\s*/\s*o\b|\bhs\s+code\b|late\s+(doc\w*\s+)?submission', _F)
W_PORT = re.compile(r'terminal|\bthc\b|handling|pengendalian|depot|gate|cfs|warehouse|gudang|storage|simpanan|stuff|port\s+(charge|due)|pelabuhan'
                    r'|wharf|berth|attendance|removal|lift\s*(on|off)|lolo|seal|demurrage|detention|plug|reefer|scanning|\bweigh(ing|bridge)?\b|pallet|handover|\beir\b', _F)
# 1D32: what belongs to the lorry although its name says fuel, detention, permit or survey
_ROAD_FEE = re.compile(r'^\s*(haulage|transport\w*|trucking|lorry|inland)\b.*\b(fuel|surcharge)\b|\b(trailer|lorry|truck|prime\s+mover)\s+detention\b|\b(extra|additional)\s+drops?\b|\blast[\s-]*mile\b|\bcross[\s-]*dock|\bshunt|\btransfer\s+to\s+(the\s+)?yard\b|\bescort\b|\bjpj\b|\broad\s+permit\b|\broute\s+survey\b|\bsurvey\s+of\s+route\b', _F)
W_FREIGHT = re.compile(r'freight|tambang|\bbaf\b|\bcaf\b|\blss\b|\blsf\b|bunker|fuel|surcharge|\bgri\b|peak\s+season|\bpss\b|vessel|shipping\s+line'
                       r'|sea\s+transport|ocean|air\s+cargo|imbalance|\bcic\b|security\s+fee|\bets\b|emission|\bcanal\b', _F)
_VESSEL = re.compile(r'\b(barge|landing\s+craft|\blct\b|tug|vessel\s+charter|charter)\b', _F)
_LORRY_A = re.compile(r'^\s*\d{1,3}(\.\d)?\s*-?\s*(t|ton|tons|tonne|tonnes)\b', _F)
_LORRY_B = re.compile(r"\b\d{1,2}\s*-?\s*(ft|feet|')\s*(lorry|truck|trailer|flatbed)?\s*$", _F)
_LORRY_C = re.compile(r'\b\d{1,3}\s*-?\s*(t|ton|tonne)s?\b', _F)
_BOX = re.compile(r"^\s*(1\s*x\s*)?(20|40|45)\s*'?\s*(gp|dc|dv|hc|hq|fr|ot|rf|ft)?\s*'?\s*(container)?\s*$", _F)
_BARE_FEET = re.compile(r"^\s*(\d\s*x\s*)?\d{1,3}(\.\d)?\s*-?\s*(tonners?|footers?)\b|^\s*(1\s*x\s*)?(?!20|40|45)\d{2}\s*-?\s*(ft|feet|foot|['’])\s*($|(to|from|lorr(y|ies)|trucks?|trailers?)\b)", _F)
_PORT_W = re.compile(r'stevedor|tally|lashing', _F)
_OTHERS = re.compile(r'^\s*(any\s+)?(other|others|misc\w*|sundr\w*|lain-lain)\b|\bincidental\s+charges?\b', _F)
_AGENCY = re.compile(r'\bagency\s+(fee|charges?)\b|customs?\s+agent|ejen', _F)
_FREIGHT_W = re.compile(r'\b(ocean|sea|air|coastal|barge|marine)\s+freight\b|^\s*freight\b(?!\s+forward)', _F)
_ESCORT = re.compile(r'escort\s+(vehicle|car)|pilot\s+(vehicle|car)', _F)
_PERMIT = re.compile(r'\b(permit|lesen|licen[cs]e)\b', _F)


def kind(line, rec=None):
    """The kind of a fee: the kind it was read or set as; else by its name (the fee families, then the words above,
    English and Malay); a rate per CBM / W/M / ton from one place to another is the freight; else by its heading."""
    l = line or {}
    if l.get('kind') in KINDS:
        return l['kind']
    t = re.sub(r'\b([A-Za-z])\.([A-Za-z])\.(?:([A-Za-z])\.?)?', lambda m: m.group(1) + m.group(2) + (m.group(3) or ''), str(l.get('type') or ''))
    sec = str(l.get('section') or '').lower()
    u = str(l.get('uom') or '').upper()
    f = family(t)
    if W_OTHER.search(t):
        return 'other'
    # a vehicle or a vessel on its own ("20T 40ft", "Barge 300ft", "40HC")
    if _VESSEL.search(t) and not W_HAUL.search(t):
        return 'freight'
    if _LORRY_A.search(t) or (_LORRY_B.search(t) and _LORRY_C.search(t)):
        return 'haul'
    if _BOX.search(t):
        return 'haul' if (rec or {}).get('mode') == 'Land' else 'freight'
    if _BARE_FEET.match(t) and not re.search(r'hc|hq|\bgp\b|container', t, _F):      # 1D52: "24ft", "17 footer": no container has that length
        return 'haul'
    if _PORT_W.search(t):
        return 'port'
    if _OTHERS.search(t) and not f:
        return 'other'
    if _ROAD_FEE.search(t):
        return 'haul'
    if _AGENCY.search(t):
        return 'docs'
    if W_ALLIN.search(t) and f != 'HAULAGE':
        return 'freight'
    if _FREIGHT_W.search(t):
        return 'freight'
    if re.fullmatch(r'CBM|W/M|TON|KG', u) and re.search(r'\b(to|ex)\b', t, _F) and not W_HAUL.search(t) \
            and f not in ('THC', 'CFS_LCL', 'HANDLING_ADMIN', 'STORAGE'):
        return 'freight'
    if _ESCORT.search(t):
        return 'haul'
    if _PERMIT.search(t):
        return 'docs'
    ty = _type_of(t)
    if ty in ('OOG', 'OVERLENGTH', 'OVERWEIGHT'):
        return 'haul' if (rec or {}).get('mode') == 'Land' else 'freight'
    if ty == 'AGENCY':
        return 'docs'
    if ty == 'TOLL':
        return 'haul'
    for k in ('freight', 'port', 'docs', 'haul'):
        if _FAM[k].search(f):
            return k
    if ty in _TYPE_KIND:
        return _TYPE_KIND[ty]
    if W_HAUL.search(t):
        return 'haul'
    if W_DOCS.search(t):
        return 'docs'
    if W_PORT.search(t):
        return 'port'
    if W_FREIGHT.search(t):
        return 'freight'
    if re.search(r'freight|door to port|port to port|sea|ocean|vessel|shipping|air', sec):
        return 'freight'
    if re.search(r'deliver|haulage|transport|trucking|pengangkutan|site|lifting', sec):
        return 'haul'
    if re.search(r'custom|document|clearance|forwarding|kastam', sec):
        return 'docs'
    if re.search(r'terminal|handling|port|local charge|destination|origin', sec):
        return 'port'
    return 'other'
