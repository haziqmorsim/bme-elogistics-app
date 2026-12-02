"""Evidence-first logistics label and equipment interpretation.

No automatic approval or publication: these are review suggestions with provenance.
Tokens T (vehicle tonnage), FT (length), HC/GP/FR/DG (container) are distinct.
"""
import re

FAMILIES=(
 ('CONTAINER_MAINTENANCE',r'\b(?:CMC|CONTAINER\s+MAINTENANCE)\b'),
 ('THC_RATE_INCREASE',r'\b(?:THC|TERMINAL\s+HANDLING(?:\s+CHARGES?)?)\s+RATE\s+INCREASE\b'),
 ('LSF',r'\b(?:LSF|LSS|LOW\s+SUL(?:PH|F)UR)\b'),
 ('RATE_RESTORATION',r'\b(?:RR|RATE\s+RESTORATION)\b'),
 ('FREIGHT_RATE_SURCHARGE',r'\bFREIGHT\s+RATE\s+SURCHARGE\b'),
 ('INLAND_TRANSPORT',r'\bINLAND\s+(?:CHARGES?|TRANSPORT(?:ATION)?|HAULAGE)\b'),
 ('BILL_OF_LADING',r'\b(?:B\s*[/.-]\s*L|BILL\s+OF\s+LADING|BOL|SEAWAY\s+BILL)\b'),
 ('TERMINAL_HANDLING',r'\b(?:THC|TERMINAL\s+HANDLING(?:\s+(?:FEE|CHARGES?))?|TERMINAL\s+CHARGES?)\b'),
 ('DOCUMENTATION',r'\b(?:EDI|SMK|DOCUMENTATION|DOC(?:UMENT)?\s+FEE|TELEX\s+RELEASE)\b'),
 ('HAULAGE',r'\b(?:HAULAGE|TRUCKING|LORRY|TRANSPORT(?:ATION)?|LOW\s+LOADER)\b'),
 ('STORAGE',r'\b(?:WAREHOUS(?:E|ING)|STORAGE|DETENTION|DEMURRAGE)\b'),
 ('FUMIGATION',r'\bFUMIGAT(?:ION|E|ING)\b'),
 ('OCEAN_FREIGHT',r'\b(?:(?:OCEAN|SEA|COASTAL|BARGE|VESSEL|SHIPPING|MAIN|MARINE|BASIC|INTERNATIONAL|DOMESTIC)\s+FREIGHT|O\s*/\s*F)\b'),
 ('CUSTOMS',r'\b(?:CUSTOMS?|FORWARDING|DECLARATION|EXAMINATION)\b'),
)

def fee_family(description):
    import fee_names
    text=fee_names.standard(description)   # V1C·9: "O.F.", "T.H.C.", "Sea Frt" … in their standard spelling first
    hits=[key for key,pat in FAMILIES if re.search(pat,text,re.I)]
    # B/L or THC explicitly wins over generic DOCUMENT / FORWARDING words.
    if 'BILL_OF_LADING' in hits:return 'BILL_OF_LADING'
    if 'THC_RATE_INCREASE' in hits:return 'THC_RATE_INCREASE'
    if 'INLAND_TRANSPORT' in hits:return 'INLAND_TRANSPORT'
    if 'TERMINAL_HANDLING' in hits:return 'TERMINAL_HANDLING'
    return hits[0] if len(hits)==1 else 'AMBIGUOUS' if len(hits)>1 else ''

def equipment(text):
    text=str(text or '').upper()
    found={'tonnage':[],'lengthFt':[],'containers':[]}
    for match in re.finditer(r'(?<![A-Z0-9])(\d{1,3})(?:\s*)(TONNES?|TONS?|T|FEET|FT)(?![A-Z])',text):
        key='tonnage' if match.group(2).startswith(('T','TON')) else 'lengthFt'
        value=f'{int(match.group(1))}{"T" if key=="tonnage" else "FT"}'
        if value not in found[key]:found[key].append(value)
    for match in re.finditer(r'(?<![A-Z0-9])(20|40|45)\s*(HC|GP|FR|RF|DG)(?![A-Z])',text):
        val=match.group(1)+match.group(2)
        if val not in found['containers']:found['containers'].append(val)
    # 40HC is a container category and must not automatically imply 40FT length.
    return found

def route(text):
    """Only recover an explicitly printed fee-level leg, never a project guess."""
    raw=' '.join(str(text or '').split())
    # A charge label can precede the FROM keyword; do not include it as origin.
    a=re.search(r'\bFROM\s+([A-Za-z][A-Za-z0-9 .()/-]{1,65}?)\s+(?:TO|→|->)\s+([A-Za-z][A-Za-z0-9 .()/-]{2,65}?)(?=\s*\||\s*[,;]|$)',raw,re.I)
    if not a:
        # A route-only fee line such as "Subang to Port Klang | Haulage".
        head=re.split(r'\s*\|',raw,maxsplit=1)[0].strip()
        if re.search(r'\b(?:HAULAGE|TRANSPORT|TRUCK|LORRY|FREIGHT|CHARGE|FEE|THC|B/L)\b',head,re.I):
            return {'origin':'','destination':'','source':'','reviewRequired':True}
        a=re.fullmatch(r'([A-Za-z][A-Za-z0-9 .()/-]{1,65}?)\s+(?:TO|→|->)\s+([A-Za-z][A-Za-z0-9 .()/-]{2,65})',head,re.I)
    if not a:return {'origin':'','destination':'','source':'','reviewRequired':True}
    origin=a.group(1).strip(' -/');dest=a.group(2).strip(' -/')
    if not origin or not dest or origin.upper()==dest.upper():
        return {'origin':'','destination':'','source':'','reviewRequired':True}
    return {'origin':origin,'destination':dest,'source':'Fee description route wording','reviewRequired':True}

def understand(description, context=''):
    text=str(description or '')
    specs=equipment(text)
    rt=route(text)
    return {'feeFamily':fee_family(text), 'equipment':specs, 'route':rt,
            'suggestionOnly':True, 'needsHumanConfirmation':True,
            'warnings':(['Multiple vehicle tonnages detected'] if len(specs['tonnage'])>1 else [])+
                       (['Multiple equipment lengths detected'] if len(specs['lengthFt'])>1 else [])+
                       (['Multiple container types detected'] if len(specs['containers'])>1 else [])}
