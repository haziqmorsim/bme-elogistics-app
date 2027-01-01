"""1C69 · Arrange a job's fees into sections ("subparts").

A supplier's quote comes as one long list without sections. Every fee name is read the same way the rest of the system
reads it (fee_map, the names people mapped in Master List, and — only for names nothing recognises — Claude, when it is set
up, through fee_aliases.auto_classify, which remembers its answers), and the fee's type decides its section:
Insurance → "Insurance", B/L fee → "B/L / Documents", THC → "THC / Port / Terminal" …

arrange(names) -> {'map': {name: {'section', 'type', 'label', 'how'}}, 'order': [section names], 'ai': n}
Nothing is saved here; the worksheet shows the result first and the user applies it (and can undo it).
"""
import re

import fee_map

# (section, fee types) in the order a shipment happens; a type not listed goes to "Other charges"
SECTIONS = (
    ('All-in / Package', ('ALL_IN', 'FOB_PACKAGE')),
    ('Transport / Haulage', ('TRANSPORT', 'TOLL', 'EXTRA_DROP', 'SHUNTING', 'ESCORT', 'PERMIT', 'REMOTE_AREA', 'ADDITIONAL_JOB',
                             'REDELIVERY', 'RETURN_TRIP', 'EMPTY_RETURN')),
    ('Customs / Forwarding', ('CUSTOMS_CLEARANCE', 'CUSTOMS_DECLARATION', 'CUSTOMS_EXAMINATION', 'SMK', 'EDI', 'FORWARDING', 'AGENCY',
                              'DISBURSEMENT', 'DG_SUBMISSION', 'FREE_ZONE', 'BOND', 'BANK_CHARGE')),
    ('THC / Port / Terminal', ('THC', 'LOCAL_CONTAINER_HANDLING', 'LCL_HANDLING', 'PORT_CHARGES', 'LOCAL_CHARGES', 'HANDLING', 'WAREHOUSE_HANDLING', 'LIFT_ON_OFF',
                               'DEPOT_GATE', 'GATE_PASS', 'JETTY', 'CONTAINER_MAINTENANCE', 'CHANNEL_MAINTENANCE', 'CONTAINER_CLEANING',
                               'SEAL', 'VGM', 'AIRPORT', 'BREAKBULK', 'EIR', 'EXTRA_MOVE', 'CONTAINER_DAMAGE', 'CONTAINER_DEPOSIT', 'REEFER', 'TALLY')),
    ('B/L / Documents', ('BILL_OF_LADING', 'AIR_WAYBILL', 'DELIVERY_ORDER', 'TELEX', 'MANIFEST', 'AMS', 'ENS', 'ISF', 'CERTIFICATE_OF_ORIGIN', 'COURIER', 'DOCUMENTATION', 'CARGO_TRACKING_NOTE', 'CERTIFICATE_OF_CONFORMITY', 'EFC')),
    ('Ocean / Air Freight', ('OCEAN_FREIGHT', 'AIR_FREIGHT')),
    ('Freight Surcharges', ('BAF', 'TAF', 'FAF', 'CAF', 'GRI', 'PEAK_SEASON', 'WAR_RISK', 'CONGESTION', 'ISPS', 'IMBALANCE',
                            'SABAH_SURCHARGE', 'COST_RECOVERY', 'LOW_SULPHUR_FUEL', 'LOW_SULPHUR', 'LOW_SULPHUR_ANY', 'EMERGENCY_SURCHARGE',
                            'FREIGHT_RATE_SURCHARGE', 'RATE_RESTORATION', 'HAULAGE_RECOVERY', 'AGENCY_RECOVERY', 'THC_RATE_INCREASE',
                            'CANAL', 'EMISSION', 'OVERLENGTH', 'OVERWEIGHT', 'OOG', 'DG_SURCHARGE')),
    ('Crane / Lifting / Labour', ('CRANE', 'FORKLIFT', 'LASHING', 'LOADING_UNLOADING', 'STUFFING', 'PACKING', 'MOBILISATION', 'LABELLING', 'SUPERVISION', 'RIGGING')),
    ('Insurance', ('INSURANCE',)),
    ('Fumigation / Survey', ('FUMIGATION', 'ISPM', 'PHYTOSANITARY', 'SURVEY', 'OOG_INSPECTION', 'DG_SURVEY', 'INSPECTION')),
    ('Storage / Waiting / Demurrage', ('STORAGE', 'DEMURRAGE', 'DETENTION', 'WAITING', 'CANCELLATION', 'OVERTIME', 'FREE_TIME', 'NO_SHOW')),
    ('Duties & Taxes', ('IMPORT_DUTY', 'VAT')),
)
OTHER = 'Other charges'
_BY_TYPE = {t: name for name, types in SECTIONS for t in types}
ORDER = [name for name, _ in SECTIONS] + [OTHER]


def section_for(fee_type):
    return _BY_TYPE.get(str(fee_type or '').upper(), OTHER)


# 1C73: a line that names several fees it includes ("Inclusive of forwarding fee, custom documentation, examination and
# haulage", "ALL IN charges inclusive of freight, clearance, trucking") is a package, whatever fee it names first
_PACKAGE = re.compile(r'(?<![A-Z])INCLUSIVE\s+(?:OF|FROM)\b|\bINCLUDING\b|\bINCL\.?\s+(?:OF\s+)?[A-Z]|\bLU?[MI]PS?\s*-?\s*SUM\b.*\bINCLU', re.I)


def _package(name, types):
    kinds = {section_for(t) for t in types if t not in ('ALL_IN', 'FOB_PACKAGE')}
    return ('ALL_IN' in types and len(kinds) >= 1) or (bool(_PACKAGE.search(str(name))) and len(kinds) >= 2)


def _type_of(name, mapped):
    """The fee's type: a person's / Claude's mapping first, then the built-in rules. A transport line that also names a
    surcharge ("Transportation subject to 26% FAF surcharge") is the transport (the surcharge is part of its price).
    A package (several fees it includes, 1C73) is "All-in / Package" — unless a person mapped the name."""
    m = mapped.get(name) or {}
    t = m.get('type') or ''
    f = fee_map.classify(name)
    types = list(f.types or ())
    if m.get('how') != 'custom' and _package(name, types):
        return 'ALL_IN', m.get('how') or 'rule'
    if 'TRANSPORT' in types and t in ('FAF', 'BAF', 'TAF', '') and not str(name).strip().upper().startswith(('FAF', 'BAF', 'FUEL')):
        t = 'TRANSPORT'
    if not t or t == 'OTHER':
        t = f.primary or t or 'OTHER'
    return t, m.get('how') or ('rule' if f.types else 'other')


def arrange(names, use_ai=True):
    names = [str(n or '').split('\n')[0].strip()[:200] for n in (names or [])]
    names = [n for n in dict.fromkeys(names) if n][:400]
    ai = 0
    mapped = {}
    try:
        import fee_aliases
        if use_ai:
            try:
                ai = fee_aliases.auto_classify(names) or 0      # only names nothing recognises; remembered for next time
            except Exception:   # noqa: BLE001 — Claude busy / not set up: the rules still decide
                ai = 0
        mapped = fee_aliases.mapping(names)
    except Exception:   # noqa: BLE001 — the alias table cannot be read: the built-in rules alone
        mapped = {}
    out = {}
    for n in names:
        t, how = _type_of(n, mapped)
        out[n] = {'section': section_for(t), 'type': t, 'label': fee_map.LABEL.get(t, 'Other / service charges'), 'how': how}
    return {'map': out, 'order': ORDER, 'ai': ai}


def kinds(names):
    """1C73 · the section of each name for reading (the Analysis "By kind", the job's quick add) — the rules and the names
    people / Claude mapped, never a new Claude call: {name: {'section', 'type', 'label', 'how'}}"""
    names = [str(n or '').split('\n')[0].strip()[:200] for n in (names or [])]
    names = [n for n in dict.fromkeys(names) if n]
    out = {}
    for i in range(0, len(names), 400):              # arrange() reads 400 names at a time
        out.update(arrange(names[i:i + 400], use_ai=False)['map'])
    return out
