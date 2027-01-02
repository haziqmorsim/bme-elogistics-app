"""Quotation-to-invoice reconciliation with User → Manager → COO approval.

OCR proposes matches. COO finalization records the invoice decision. A separate
confirmed posting action writes reviewed invoice fees to Journey.
"""
import payload_cache
import contextlib, datetime, difflib, functools, hashlib, json, math, re, uuid, base64, binascii
from pathlib import Path
import db_backend as db
import audit_actor
import job_numbers
import route_side
import whole_parts
from invoice_scanner import suggest_code
from invoice_api import amount, clean, CODE_PATTERN, iso_date
import quotation_board
from logistics_semantics import understand, fee_family

DB=Path(__file__).resolve().parent.parent/'postgresql_connection'
ROOT=Path(__file__).resolve().parent.parent
MAX_LINES=100
MAX_SUPPORT_BYTES=8*1024*1024
SUPPORT_TYPES={"DO":"Delivery Order", "GATE_PASS":"Gate Pass", "TRIP_RECORD":"Trip Record", "POD":"Proof of Delivery", "REVISED_QUOTE":"Revised Quotation", "OTHER":"Other Supporting Document"}

import fee_names
class Moved(ValueError):
    """1D31 · somebody else (or another tab) already took this step"""
MOVED_ON={'USER_REVIEW':'This invoice is still being checked by the user.','RETURNED_USER':'This invoice was already sent back to the user.','MANAGER_REVIEW':'This invoice is already with the manager.',
          'RETURNED_MANAGER':'This invoice is already with the manager.','COO_REVIEW':'This invoice was already sent to the manager for approval.','WITH_COO':'The manager approved this invoice already: it is with the COO now.','COO_APPROVED':'This invoice is already approved.'}
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def packed(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
def normalized(v):return ' '.join(re.findall(r'[A-Z0-9]+',str(v or '').upper()))
def tokens(v):return set(normalized(v).split())

# Narrow, source-verified legal-name aliases. Unknown suppliers still need a reason.
SUPPLIER_LEGAL_ALIASES={
    'CLS': {'COMPLETE LOGISTIC SPECIALISTS SDN BHD','COMPLETE LOGISTIC SPECIALISTS'},
}
# 1C66: company names are compared as company names, not with the fee-word rules ("Sample Freight" and "CNC Freight
# Services" are two companies; "FM GLOBAL" is "FM GLOBAL LOGISTICS (M) SDN BHD"; "S4MPLE FRE1GHT" is OCR for "SAMPLE FREIGHT")
_CO_LEGAL={'SDN','BHD','BERHAD','PTE','LTD','LIMITED','CO','COMPANY','CORP','CORPORATION','INC','LLC','PLC','M','MSIA','MALAYSIA','TBK','PT'}
_CO_TRADE={'SERVICES','SERVICE','SVCS','LOGISTIC','LOGISTICS','FREIGHT','FORWARDING','FORWARDER','FORWARDERS','TRANSPORT','TRANSPORTATION',
           'SHIPPING','HAULAGE','HAULIER','AGENCY','AGENCIES','ENTERPRISE','ENTERPRISES','TRADING','AND','THE','OF','INTERNATIONAL','INTL','SOLUTIONS','GROUP'}
_OCR_FIX=str.maketrans({'4':'A','1':'I','0':'O','5':'S','8':'B','3':'E','7':'T','6':'G','|':'I'})
def _co_tokens(v):
    out=[]
    for t in normalized(str(v or '').replace('&',' AND ')).split():
        if re.search(r'[A-Z]',t) and re.search(r'\d',t) and sum(ch.isdigit() for ch in t)*2<len(t):t=t.translate(_OCR_FIX)   # S4MPLE → SAMPLE
        out.append(t)
    return out
def _company_parts(v):
    toks=[t for t in _co_tokens(v) if t not in _CO_LEGAL]
    return toks,[t for t in toks if t not in _CO_TRADE]
def supplier_name_matches(ocr_name,quote_name):
    a,b=normalized(ocr_name),normalized(quote_name)
    if not a or not b:return False
    if a==b or a in SUPPLIER_LEGAL_ALIASES.get(b,set()) or b in SUPPLIER_LEGAL_ALIASES.get(a,set()):return True
    (fa,da),(fb,db_)=_company_parts(ocr_name),_company_parts(quote_name)
    if not fa or not fb:return False
    if ' '.join(fa)==' '.join(fb):return True
    # a short name that is the initials of the other ("CLS" = Complete Logistic Specialists)
    for short,full in ((fa,fb),(fb,fa)):
        if len(short)==1 and 2<=len(short[0])<=5 and len(full)>=2 and ''.join(t[0] for t in full)==short[0]:return True
    if not da or not db_:   # nothing but trade words ("Freight Services"): the whole name must agree
        return difflib.SequenceMatcher(None,' '.join(fa),' '.join(fb)).ratio()>=.92
    sa,sb=set(da),set(db_)
    small,big=(sa,sb) if len(sa)<=len(sb) else (sb,sa)
    if small<=big and len(''.join(small))>=3:return True          # "VANGUARD" ⊂ "VANGUARD LOGISTICS SERVICES"
    shared=sa&sb
    if shared and max(len(t) for t in shared)>=3 and len(shared)/len(sa|sb)>=.5:return True
    return difflib.SequenceMatcher(None,' '.join(da),' '.join(db_)).ratio()>=.86     # one or two letters misread
def supplier_name_similarity(ocr_name,quote_name):
    """0..1, for ranking only: how alike the distinctive words of two company names are (0 when none is shared)."""
    (fa,da),(fb,db_)=_company_parts(ocr_name),_company_parts(quote_name)
    if not da or not db_:return 0.0
    return round(difflib.SequenceMatcher(None,' '.join(da),' '.join(db_)).ratio(),3)

# Fee aliases, not price approvals. Preserve distinct charge families.
FEE_STOPWORDS={'FEE','FEES','CHARGE','CHARGES','CHARGER','CHARGERS','COST','COSTS','SERVICE','SERVICES','THE','OF','FOR','AND','PER','UNIT','BY','RM','MYR'}
FEE_ALIASES=(
    (r'\b(?:LORRY|TRUCK|TRAILER)\s+DETENTION\b|\bDETENTION\s+(?:OF\s+)?(?:THE\s+)?(?:LORRY|TRUCK|TRAILER)\b',' WAITING '),   # 1D24
    # V1C·9: the same charge under its other names (full name ↔ abbreviation). Spelling variants ("O.F.", "T.H.C.",
    # "Sea Frt", "Terminal Handing") are already in one form here: fee_names.standard() runs first.
    (r"\bAIR\s+FREIGHT\b", " AIR_FREIGHT "),
    (r"\b(?:ROAD|LAND)\s+FREIGHT\b|\bCARTAGE\b|\bDRAYAGE\b", " TRANSPORT "),
    (r"\bINLAND\s+FREIGHT\b", " INLAND_TRANSPORT "),
    (r"\b(?:EMERGENCY\s+BUNKER(?:\s+SURCHARGE)?|EBS)\b", " EBS "),
    (r"\b(?:GENERAL\s+RATE\s+INCREASE|GRI)\b", " GRI "),
    (r"\b(?:PEAK\s+SEASON(?:\s+SURCHARGE)?|PSS)\b", " PSS "),
    (r"\b(?:WAR\s+RISK(?:\s+SURCHARGE)?|WRS)\b", " WAR_RISK "),
    (r"\b(?:PORT\s+)?CONGESTION(?:\s+SURCHARGE)?\b", " CONGESTION "),
    (r"\b(?:ISPS|INTERNATIONAL\s+SHIP\s+AND\s+PORT(?:\s+FACILITY)?\s+SECURITY|PORT\s+(?:FACILITY\s+)?SECURITY|SECURITY\s+SURCHARGE)\b", " ISPS "),
    (r"\b(?:CURRENCY\s+ADJUSTMENT(?:\s+FACTOR)?|CAF)\b", " CAF "),
    (r"\b(?:CONTAINER|EQUIPMENT)\s+IMBALANCE(?:\s+(?:CHARGES?|SURCHARGE))?\b|\bCIC\b|\bEIS\b", " CIC "),
    (r"\bDAGANG\s*NET\b", " EDI "),
    (r"\bSEAWAY\s+BILL\b", " BILL_LADING "),
    (r"\bTERMINAL\s+CHARG(?:ES?|ERS?)\b", " TERMINAL_HANDLING "),
    (r"\bCUSTOMS?\s+(?:FORMALIT(?:Y|IES)|BROKERAGE)\b", " CUSTOMS_CLEARANCE "),
    (r"\b(?:CMC|CONTAINER\s+MAINTENANCE(?:\s+CHARG(?:ES?|ERS?))?)\b", " CONTAINER_MAINTENANCE "),
    (r"\b(?:LOW\s+SUL(?:PH|F)UR(?:\s+SURCHARGE)?|LSF|LSS)\b", " LSF "),
    (r"\b(?:RATE\s+RESTORATION(?:\s*\(RR\))?|RR)\b", " RATE_RESTORATION "),
    (r"\bFREIGHT\s+RATE\s+SURCHARGE\b", " FREIGHT_RATE_SURCHARGE "),
    (r"\bINLAND\s+(?:CHARG(?:ES?|ERS?)|HAULAGE|TRANSPORT(?:ATION)?)\b", " INLAND_TRANSPORT "),
    (r"\b(?:THC|TERMINAL\s+HANDLING(?:\s+CHARGES?)?)\s+RATE\s+INCREASE\b", " THC_RATE_INCREASE "),
    (r'\bB\s*[/.-]?\s*L\b|\bBILL\s+OF\s+LADING\b|\bBOL\b',' BILL_LADING '),
    (r'\b(?:D\s*/\s*O|DELIVERY\s+ORDER)\b',' DELIVERY_ORDER '),
    (r'\b(?:L\s*/\s*O|LIFT[ -]+ON)\b',' LIFT_ON '),
    (r'\b(?:L\s*/\s*F|LIFT[ -]+OFF)\b',' LIFT_OFF '),
    (r'\b(?:BUNKER\s+ADJUSTMENT\s+FACTOR|BAF|BUC|BUNKER(?:\s+(?:SURCHARGE|CHARG(?:ES?|ERS?)|RECOVERY))?)\b',' BAF '),
    (r'\b(?:FUEL\s+ADJUSTMENT\s+FACTOR|FAF|FSC|FUEL\s+SURCHARGE)\b',' FAF '),
    (r'\bTHC\b|\bTERMINAL\s+HANDLING\b',' TERMINAL_HANDLING '),
    (r'\bFWDG\b|\bFORWARDING\b|\bFORWARD\b',' FORWARDING '),
    (r'\bDOCS?\b|\bDOCUMENTATION\b|\bDOCUMENTS?\b',' DOCUMENT '),
    (r'\bCUSTOM\s+CLEARANCE\b|\bCUSTOMS\s+CLEARANCE\b',' CUSTOMS_CLEARANCE '),
    (r'\bLOW\s*-?\s*LOADERS?\b|\bLOW\s*-?\s*BED\b',' TRANSPORT LOW_LOADER '),
    (r'\bPRIME\s+MOVER\b',' TRANSPORT PRIME_MOVER '),
    (r'\bTRAILERS?\b',' TRANSPORT TRAILER '),
    (r'\bLORR(?:Y|IES)\b|\bTRUCKS?\b',' TRANSPORT VEH_LORRY '),
    (r'\bTRANSPORTATION\b|\bTRUCKING\b|\bHAULAGE\b|\bLORRY\b|\bTRUCK\b',' TRANSPORT '),
    (r'\b(?:BASIC\s+)?(?:OCEAN|SEA|INTERNATIONAL|DOMESTIC|COASTAL|BARGE|VESSEL|SHIPPING|MAIN|MARINE)\s+FREIGHT\b|\bO\s*/\s*F\b|\bBASIC\s+FREIGHT\b',' OCEAN_FREIGHT '),
    # "Freight" / "Freight charges" with nothing else said is the sea freight of the shipment (air, road and inland freight
    # were named above; "freight rate surcharge" is its own charge; "freight collect / prepaid" is a payment term)
    (r'\bFREIGHT\b(?!\s+(?:COLLECT|PREPAID|FORWARD))',' OCEAN_FREIGHT '),
    (r'\bLOCAL\s+CHARG(?:ES?|ERS?)\b',' LOCAL_CHARGES '),
    (r'\bLOW\s+SULPHUR\b|\bLSS\b',' LSF '),
    (r'\bOUT\s+OF\s+GAUGE\b',' OOG '),
    (r'\b(?:ALL[ -]+IN|INCLUSIVE(?:\s+OF)?|INCLUDED|BUNDLED)\b',' BUNDLED '),
    (r'\bSEAL\b',' SEAL '),
    (r'\bDEPOT\s+GATE\b|\bGATE\s+(?:IN|OUT)\b',' DEPOT_GATE '),
    (r'\bDETENTION\b',' DETENTION '),
    (r'\bDEMURRAGE\b',' DEMURRAGE '),
    (r'\bWAREHOUSE\s+HANDLING\b',' WAREHOUSE_HANDLING '),
    (r'\bWAITING\b|\bSTANDBY\b',' WAITING '),
    (r'\bSTORAGE\b|\bWAREHOUS(?:E|ING)\b',' STORAGE '),
    (r'\bDECLARATION\b|\bK[128]\b|\bCUSTOMS?\s+(?:FORM|DECLARATION)\b',' CUSTOMS_DECLARATION '),
    (r'\bTELEX(?:\s+RELEASE)?\b|\bSURRENDER\b',' TELEX '),
    (r'\bE\s*[/.-]?\s*F\s*[/.-]?\s*C\b',' EFC '),
    (r'\bV\s*[/.-]?\s*G\s*[/.-]?\s*M\b|\bVERIFIED\s+GROSS\s+MASS\b',' VGM '),
)
_FEE_ALIASES_RX=[(re.compile(p),r) for p,r in FEE_ALIASES]
_OWN_SURCHARGE=re.compile(r'\b(LSF|RATE_RESTORATION|BAF|FAF|EBS|GRI|PSS|WAR_RISK|CONGESTION|ISPS|CAF|CIC)\s+SURCHARGES?\b')
def canonical_fee(value):
    return _canonical_fee(str(value or ''))

@functools.lru_cache(maxsize=20000)
def _canonical_fee(value):
    text=fee_names.standard(value)
    # 40'HC / 40 HC / 40HQ / 40FLAT RACK -> one token so equipment spelling never splits words.
    text=re.sub(r"(?<![A-Z0-9])(\d{2})\s*['’`]?\s*(?:FLAT\s*RACK)",r' \1FR ',text)
    text=re.sub(r"(?<![A-Z0-9])(\d{2})\s*['’`]?\s*(HC|HQ|GP|DC|DV|FR|OT|RF)(?:\s*(DG))?(?![A-Z])",lambda m:' '+m.group(1)+m.group(2).replace('HQ','HC').replace('DC','GP').replace('DV','GP')+(m.group(3) or '')+' ',text)
    text=re.sub(r'(\d+)\s*(?:TONS?|TONNES?|TONNERS?)\b',r'\1T',text)
    for pattern,replacement in _FEE_ALIASES_RX:text=pattern.sub(replacement,text)
    # "LSS surcharge", "Rate restoration surcharge": the word repeats what the name already says
    text=_OWN_SURCHARGE.sub(r'\1 ',text)
    words=[w for w in re.findall(r'[A-Z0-9_]+',text) if w not in FEE_STOPWORDS]
    # KEY IN is a data-entry activity within a VGM fee, not a separate quote family.
    if 'VGM' in words and ('KEY' in words and 'IN' in words):words=[w for w in words if w not in ('KEY','IN')]
    return ' '.join(dict.fromkeys(words))

def _fee_family(value):
    return _fee_family_c(str(value or ''))

@functools.lru_cache(maxsize=20000)
def _fee_family_c(value):
    words=set(canonical_fee(value).split())
    if 'VGM' in words:return 'VGM'
    if 'BILL_LADING' in words:return 'BILL_OF_LADING'
    if 'TERMINAL_HANDLING' in words:return 'TERMINAL_HANDLING'
    if 'FUMIGATION' in words:return 'FUMIGATION'
    if 'INSURANCE' in words:return 'INSURANCE'
    if 'CRANE' in words:return 'CRANE'
    if 'EFC' in words:return 'EFC'
    if 'FORWARDING' in words:return 'FORWARDING'
    if 'DOCUMENT' in words:return 'DOCUMENTATION'
    if 'OCEAN_FREIGHT' in words:return 'OCEAN_FREIGHT'
    for fam in ('CONTAINER_MAINTENANCE','RATE_RESTORATION','FREIGHT_RATE_SURCHARGE','THC_RATE_INCREASE','INLAND_TRANSPORT','LSF','OOG','SEAL','DEPOT_GATE','DETENTION','DEMURRAGE','WAITING','CUSTOMS_DECLARATION','EDI','BAF','FAF','SURVEY','DELIVERY_ORDER','LIFT_ON','LIFT_OFF'):
        if fam in words:return fam
    if 'LOCAL_CHARGES' in words:return 'LOCAL_CHARGES'
    if 'TRANSPORT' in words or 'LORRY' in words:return 'TRANSPORT'
    if 'STORAGE' in words:return 'STORAGE'
    return ''

def match_score(a,b):
    return _match_score(str(a or ''),str(b or ''))

_OFTEN_ONE=({'CUSTOMS_CLEARANCE','CUSTOMS_DECLARATION','FORWARDING'},{'HANDLING','AGENCY','ADMIN'},{'AGENCY','FORWARDING'},{'DOCUMENTATION','BILL_OF_LADING'},{'EDI','MANIFEST'},{'FUMIGATION','ISPM'},{'DEPOT_GATE','GATE_PASS'},{'INSPECTION','SURVEY'},{'INSPECTION','CUSTOMS_EXAMINATION'},{'RIGGING','LOADING_UNLOADING'})      # as SOFT of web/fee_types.js
_BARE_LORRY=re.compile(r'(?:(?:TRANSPORT(?:ATION)?|HAULAGE|DELIVERY)\s+(?:BY\s+)?)?(?:LORRY|LORRIES|TRUCKS?|PRIME\s+MOVERS?)(?:\s+(?:HIRE|RENTAL|TRANSPORT(?:ATION)?|SERVICES?))?(?:\s+(?:CHARGES?|FEES?|COSTS?))?')
_TRAILER,_LORRY=re.compile(r'\bTRAILERS?\b',re.I),re.compile(r'\bLORR(?:Y|IES)\b|\bTRUCKS?\b',re.I)
@functools.lru_cache(maxsize=60000)
def _match_score(a,b):
    # 1C85 (5): one map of fee names for the whole system (fee_map — the same as the price history, the quote aligner
    # and Master List › Fee name mapping). What it knows decides first: two different fees never pair ("Surrender B/L"
    # is the telex fee, not the B/L fee; "Haulage recovery" is a surcharge, not the haulage; LSS and LSF are two
    # charges); two names of one fee always can ("Billing of landing fee" = "BL fee", "Delivery charges" = "Haulage",
    # "Overlength" = "Over length surcharge"); a separately billed part of a fee ("B/L amendment") is only a candidate.
    one=lorry_score(a,b)
    # 1D62: "Lorry charges", "Prime mover": a lorry of which nothing more is said may be the quoted one. Offered, a person decides
    if not one and any(_BARE_LORRY.fullmatch(fee_names.standard(x).strip()) for x in (a,b)) and not all(_BARE_LORRY.fullmatch(fee_names.standard(x).strip()) for x in (a,b)):
        import fee_map as FM
        if FM.classify(a).types==FM.classify(b).types==('TRANSPORT',) and not FM.same_fee(a,b):return .6
    if one is not None:
        if not one:return 0
        if not re.search(r'\b(?:TO|FROM|KE|DARI)\b|\u2192|->|[A-Z]{3}\s+-\s+[A-Z]{3}',a+' | '+b,re.I) and canonical_fee(a)!=canonical_fee(b):return one
    import fee_map
    try:
        ma,mb=fee_map.classify(a),fee_map.classify(b)
        verdict=fee_map.same_fee(ma,mb) if ma.types and mb.types and not fee_map.unlike(ma,mb) else None
    except Exception:   # noqa: BLE001 — the fee words below still decide
        ma=mb=verdict=None
    # 1D24: a 20-ton trailer and a 20-ton lorry of the same tonnage are the same vehicle under two names
    for x,y in ((a,b),(b,a)):
        if _TRAILER.search(str(x)) and not _TRAILER.search(str(y)) and _LORRY.search(str(y)) and not _LORRY.search(str(x)) \
                and (_sizes(str(x))[0] and _sizes(str(x))[0]==_sizes(str(y))[0]
                     or not _sizes(str(x))[0] and not _sizes(str(y))[0] and _sizes(str(x))[1] and _sizes(str(x))[1]==_sizes(str(y))[1]):   # 1D32: or, no tonnage written, of the same length
            return match_score(_TRAILER.sub('LORRY',str(x)),y)
    base=_word_score(a,b)
    if ma and mb and fee_map.unlike(ma,mb) and any({ma.primary,mb.primary}<=g for g in _OFTEN_ONE) and not _hard_conflict(a,b):return max(base,.55)      # 1D72: "Inspection fee" of a quoted "Survey fee": offered
    # 1D32: "K2 declaration" of a quoted "Customs clearance": most suppliers mean the same work. Offered, never paired by itself unless the amount says so
    if verdict=='' and {ma.primary,mb.primary}=={'CUSTOMS_CLEARANCE','CUSTOMS_DECLARATION'} and len(ma.types)==len(mb.types)==1 \
            and not ({ma.side,mb.side}=={'ORIGIN','DESTINATION'}) and not _hard_conflict(a,b):
        return .6
    # 1D52: names suppliers use for one work ("Forwarding fee" billed, "Customs clearance" quoted): offered in the same way
    if verdict=='' and len(ma.types)==len(mb.types)==1 and ma.dg==mb.dg and any({ma.primary,mb.primary}<=g for g in _OFTEN_ONE) \
            and not ({ma.side,mb.side}=={'ORIGIN','DESTINATION'}) and not _hard_conflict(a,b):
        return .55
    # 1D62: "Lift on" of a price for both lifts, a night of a waiting price by the hour: offered, a person decides
    if verdict and ma.primary==mb.primary=='LIFT_ON_OFF' and len({'LIFT_ON','LIFT_OFF'}&set(canonical_fee(a).split()))+len({'LIFT_ON','LIFT_OFF'}&set(canonical_fee(b).split()))==3:return .6
    if verdict and ma.primary==mb.primary=='WAITING' and ('OVERNIGHT' in fee_names.standard(a))!=('OVERNIGHT' in fee_names.standard(b)):return .6
    kind=ma.primary if verdict=='same' and len(ma.types)==len(mb.types)==1 else ''
    if verdict=='' or (verdict=='same' and base==0 and _hard_conflict(a,b,kind)):
        return 0
    wa,wb=set(canonical_fee(a).split()),set(canonical_fee(b).split())
    for one,other in (('LIFT_ON','LIFT_OFF'),('LIFT_OFF','LIFT_ON')):
        if one in wa and other not in wa and other in wb and one not in wb:
            return 0               # lift on and lift off are two charges ("Lift on/off" may be either)
    # 1D24: "Loading" and "Unloading" are two charges
    la,lb=[(bool(re.search(r'(?<!UN)\bLOADING\b',re.sub(r'\bUNLOADING\b|\bLOADING\s+(?:PORT|POINT|INTO)\b',' ',fee_names.standard(x)))),'UNLOADING' in fee_names.standard(x)) for x in (a,b)]
    if (la==(True,False) and lb==(False,True)) or (la==(False,True) and lb==(True,False)):return 0
    if verdict=='related' and ma.primary==mb.primary=='IMPORT_DUTY' and set(ma.types)==set(mb.types):
        verdict='same'             # "Import duty" and "Duty": the word IMPORT is not another side of the charge
    sa,sb=fee_names.standard(a),fee_names.standard(b)
    ua,ub=bool(re.search(r'\bUNSTUFF|\bDEVANN',sa)),bool(re.search(r'\bUNSTUFF|\bDEVANN',sb))
    fa_,fb_=bool(re.search(r'(?<!UN)STUFF|(?<!DE)VANNING',sa)),bool(re.search(r'(?<!UN)STUFF|(?<!DE)VANNING',sb))
    if (fa_ and not ua and ub and not fb_) or (fb_ and not ub and ua and not fa_):
        return 0                   # stuffing and unstuffing are two charges
    if verdict=='same':
        ca,cb=canonical_fee(a),canonical_fee(b)
        if ca==cb:return max(base,1.0)
        # only a name that is about the fee: a long text that merely holds the fee's word ("To supply labour and
        # material to fabricate …") keeps the score of its words
        if len(set(ma.words)-set(mb.words))>3 or len(set(mb.words)-set(ma.words))>3:return base
        near=difflib.SequenceMatcher(None,sa,sb).ratio()
        return round(max(base,.8+.15*near),3)
    if verdict=='related' and set(ma.types)==set(mb.types) and ma.dg==mb.dg and not _hard_conflict(a,b) \
            and not (set(ma.words)^set(mb.words))&fee_map._SUB-{'APPLICATION','CERTIFICATE','CERTIFICATES'}:
        return max(base,.78)       # 1D24: only one of them says import / export, or "application": proposed when no other fee fits as well
    if verdict=='related' and base==0 and (set(ma.types)<set(mb.types) or set(mb.types)<set(ma.types)) and not _hard_conflict(a,b):
        base=.6                    # "D/O fee" of a quoted "D/O + EDI fee": shown to choose, paired by itself when the amount is the same
    if verdict=='related':
        if (set(ma.words)&fee_map._SUB)!=(set(mb.words)&fee_map._SUB):
            return min(base,.65)   # "B/L amendment" against "B/L fee": shown, never paired by itself
        if not (set(ma.types)<=set(mb.types) or set(mb.types)<=set(ma.types)):
            return min(base,.65)   # two bundles that only share a part ("Lashing survey" / "cleaning + depot survey")
    return base

_SURCHARGE_KINDS={'OOG','OVERWEIGHT','OVERLENGTH','HAULAGE_RECOVERY','COST_RECOVERY','AGENCY_RECOVERY','EMERGENCY_SURCHARGE','LOW_SULPHUR',
                  'LOW_SULPHUR_FUEL','LOW_SULPHUR_ANY','BAF','FAF','CAF','TAF','GRI','PEAK_SEASON','WAR_RISK','CONGESTION','ISPS',
                  'IMBALANCE','SABAH_SURCHARGE','REMOTE_AREA','FREIGHT_RATE_SURCHARGE','RATE_RESTORATION','DG_SURCHARGE',
                  'THC_RATE_INCREASE','CONTAINER_MAINTENANCE','CHANNEL_MAINTENANCE','EMISSION','CANAL'}
def _hard_conflict(a,b,kind=''):
    """What makes two names of one kind of fee two charges all the same: another container or vehicle, the other side
    (origin / destination, import / export, FCL / LCL), DG, overtime, an all-in price, an increase, waiting or detention.
    kind: the one kind of fee both are (1D62): "Idling charges" of a quoted "Waiting time" is no conflict of words."""
    ca,cb=canonical_fee(a),canonical_fee(b)
    wa,wb=set(ca.split()),set(cb.split())
    for pair in ({'ORIGIN','DESTINATION'},{'IMPORT','EXPORT'},{'FCL','LCL'}):
        if wa & pair and wb & pair and wa & pair != wb & pair:return True
    if (wa ^ wb) & ({'DG','OVERTIME','BUNDLED','BASE','INCREASE','DETENTION','DEMURRAGE','WAITING','LIFT_ON','LIFT_OFF'}
                    -({'WAITING','DETENTION','DEMURRAGE'} if kind=='WAITING' else {'DG'} if kind.startswith('DG_') else {'OVERTIME'} if kind=='OVERTIME' else set())):return True
    if 'SURCHARGE' in wa ^ wb:
        # "THC surcharge" is not the THC; "OOG surcharge" is the OOG charge (a surcharge by its nature)
        import fee_map
        if fee_map.classify(a).primary not in _SURCHARGE_KINDS:return True
    if equipment_conflict(a,b):return True
    vehicles={'TRAILER','LOW_LOADER','PRIME_MOVER','VEH_LORRY'}
    va,vb=wa&vehicles,wb&vehicles
    return bool(va and vb and not va&vb)

def _word_score(a,b):
    ca,cb=canonical_fee(a),canonical_fee(b)
    if not ca or not cb:return 0
    fa,fb=_fee_family(a),_fee_family(b)
    # Generic documentation is NOT automatically a B/L fee; forwarding is NOT customs.
    synonym=bool(fa and fb and fa!=fb and {fa,fb} in _SYNONYM_FAMILIES)
    if fa and fb and fa!=fb and not synonym:return 0
    qualifiers={'ORIGIN','DESTINATION','IMPORT','EXPORT','SURCHARGE','BASE','INCREASE','DG','FCL','LCL',
                'LIFT_ON','LIFT_OFF','DETENTION','DEMURRAGE','WAITING','OVERTIME','BUNDLED'}
    wa,wb=set(ca.split()),set(cb.split())
    for pair in ({'ORIGIN','DESTINATION'},{'IMPORT','EXPORT'},{'FCL','LCL'}):
        if wa & pair and wb & pair and wa & pair != wb & pair:return 0
    if (wa ^ wb) & (qualifiers - {'ORIGIN','DESTINATION','IMPORT','EXPORT','FCL','LCL'}):return 0
    if fa and not fb or fb and not fa:
        # V130A: a combined quote line ("Bill of Lading/SMK/Telex") may legitimately cover a
        # separately invoiced item ("SMK FEE"). Allowed only when every word of the
        # family-less side appears in the other side; preview still requires a unique best match.
        wa_,wb_=set(ca.split()),set(cb.split())
        small,big=(wa_,wb_) if not fa else (wb_,wa_)
        return .88 if small and small<=big else 0
    if equipment_conflict(a,b):return 0
    if ca==cb:return 1.0
    # V136B: the same service family written differently ("DOMESTIC FREIGHT - LCL" vs "Sea freight
    # Port Klang - Tawau", "INLAND CHARGES" vs "Haulage", "1 TON LORRY" vs "1 tonner Northport→Subang").
    # Route / place words do not lower the score; a different vehicle does.
    if fa and (fa==fb or synonym):
        vehicles={'TRAILER','LOW_LOADER','PRIME_MOVER','VEH_LORRY'}
        va,vb=set(ca.split())&vehicles,set(cb.split())&vehicles
        if not (va and vb and not va&vb):
            wa_,wb_=set(ca.split()),set(cb.split())
            return max(.8,round(.75*len(wa_&wb_)/max(len(wa_|wb_),1)+.25*difflib.SequenceMatcher(None,ca,cb).ratio(),3))
    wa,wb=set(ca.split()),set(cb.split())
    # A short invoice label can identify a longer quote label within the same
    # specific fee family (B/L vs Bill of Lading/SMK/Telex). A unique quotation
    # candidate is still required by preview/rematch, so this is not an approval.
    if fa and fa==fb and (wa <= wb or wb <= wa):return .94
    overlap=len(wa&wb)/max(len(wa|wb),1)
    if not wa&wb:
        # Handle small supplier typos such as FORWARDING CHARGERS vs CHARGES;
        # do NOT guess unrelated fee families solely from edit distance.
        similarity=difflib.SequenceMatcher(None,ca,cb).ratio()
        return round(.86*similarity,3) if similarity>=.91 and (not fa or fa==fb) else 0
    return round(.75*overlap+.25*difflib.SequenceMatcher(None,ca,cb).ratio(),3)

def contextual_match_score(a,b):
    ca,cb=canonical_fee(a),canonical_fee(b)
    for x,y in ((ca,cb),(cb,ca)):
        if x=='DOMESTIC FREIGHT LCL' and 'OCEAN_FREIGHT' in y.split() and not set(y.split()) & {'SURCHARGE','DG','FCL','BUNDLED'}:
            return .92
        if x=='INLAND_TRANSPORT' and (y.startswith('INLAND_TRANSPORT ') or y.startswith('TRANSPORT TO ')):
            return .92
    return match_score(a,b)

def _low_sulphur_other(a,b):
    import fee_map
    return {fee_map.classify(a).primary,fee_map.classify(b).primary}=={'LOW_SULPHUR_ANY','LOW_SULPHUR_FUEL'}

@functools.lru_cache(maxsize=20000)
def _one_fee(a,b):
    try:
        import fee_map
        x,y=fee_map.classify(a),fee_map.classify(b)
        return len(x.types)==1 and x.types==y.types and x.dg==y.dg and fee_map.same_fee(x,y)=='same'
    except Exception:return False

def ranked_matches(line, candidates):
    out=[]
    description=line.get('description')
    actual=numeric(line.get('netRM'))
    qty=numeric(line.get('quantity'))
    a=_equipment_text(line)
    for q in candidates:
        total=q.get('total')
        if not q.get('id') or total is None or q.get('group'):continue
        if equipment_conflict(a,_equipment_text(q)):continue
        target=q.get('matchDescription') or q.get('description')
        if line.get('tripDetails'):
            route = understand(target, '')['route']
            if any(normalized(route[q_field]) != normalized(line.get(i_field)) for q_field,i_field
                   in (('origin','origin'),('destination','dest')) if route[q_field] and line.get(i_field)):
                continue
        base=match_score(description,target)
        if base>.74 and _low_sulphur_other(description,target):base=.74     # 1D24: with an LSS and an LSF quoted, "Low sulphur surcharge" is the LSS
        context=contextual_match_score(description,target)
        equal=actual is not None and actual>0 and money_equal(actual,total)
        same_qty=qty is not None and q.get('qty') is not None and abs(qty-q['qty'])<.0001
        compatible=unit_fits(line,q)
        known_units=all(unit_of(u) not in ('','UNIT','EA','EACH','PCS','PIECE') for u in (line.get('uom'),q.get('uom')))
        score=base
        # V136B: a reworded label (same family, different words) needs a compatible billing unit.
        # 1D85: unless the fee map knows both names as one fee ("Detention charges" by the set, "Container detention" by the day): paired when
        # no fee with the right unit is there, and the unit is shown as different
        if known_units and not compatible and canonical_fee(description)!=canonical_fee(target):score=max(.70,score-.12) if score>=.78 and _one_fee(description,target) else min(score,.65)
        if equal and same_qty and compatible:
            if known_units and context>base:score=context
            elif base>=.56 and (base>=.70 or known_units):score=base+.16
        if score>0:out.append((score,q))
    return sorted(out,key=lambda x:(-x[0],x[1]['id']))


_SYNONYM_FAMILIES=[{'TRANSPORT','INLAND_TRANSPORT'}]
def money_equal(a,b):
    return abs(a-b)<=.020000001


_MEASURED={'DAY','HOUR','NIGHT','KG','CBM','MT','W M','WM','RT'}
def _rows_of_one_fee(lines,candidates,proposals):
    """1D85: one row for each container, bill or day of one quoted fee ("THC" twice for a job with two containers, with the number of the box
    or without): they are that fee together, as long as it has units left. The same row printed once too often stays out of the job."""
    worth=lambda i:(numeric(lines[i].get('quantity')) or 0,numeric(lines[i].get('netRM')) or 0)   # noqa: E731
    rest=[i for i in range(len(lines)) if i not in proposals and min(worth(i))>0]
    room={q['id']:q['qty'] for q in candidates if q.get('id') and q.get('total') is not None and (numeric(q.get('qty')) or 0)>0 and not q.get('includes')} if rest else {}
    for q in candidates:
        if q.get('id') in room and unit_of(q.get('uom')) in _MEASURED:room[q['id']]=float('inf')       # days, kilos: how many it became is known when it is over
    for i,(_,q) in proposals.items():
        if q['id'] in room:room[q['id']]-=q['qty'] if not worth(i)[0] or money_equal(worth(i)[1],q['total']) else worth(i)[0]
    groups,out={},{}
    for i in rest:
        hits=[x for x in ranked_matches(lines[i],candidates) if x[0]>=.70 and room.get(x[1]['id'],0)>.0001]
        if hits and (len(hits)==1 or hits[0][0]-hits[1][0]>=.099999) and (room[hits[0][1]['id']]<1e9 or unit_of(lines[i].get('uom'))==unit_of(hits[0][1].get('uom'))):
            groups.setdefault(hits[0][1]['id'],[]).append((i,hits[0]))
    for qid,rows in groups.items():
        q,left=rows[0][1][1],room[qid]
        if left>1e9:        # the whole price a second time is the same row again, not more days
            seen={worth(j) for j,(_,p) in proposals.items() if p['id']==qid}
            rows=[r for r in rows if not (money_equal(worth(r[0])[1],q['total']) and (worth(r[0]) in seen or seen.add(worth(r[0]))))]
        whole=len(rows)>1 and left>=q['qty']-.0001 and money_equal(sum(worth(i)[1] for i,_ in rows),q['total'])
        if sum(worth(i)[0] for i,_ in rows)>left+.0001 and not whole:
            if len({worth(i) for i,_ in rows})>1:continue       # which of them is too much: a person decides
            rows=rows[:int((left+.0001)//worth(rows[0][0])[0])]
        out.update(rows)
    return out

def proposed_matches(lines, candidates):
    """Reserve confident one-to-one matches across the whole invoice."""
    candidates=[q for q in candidates if not q.get('group')]
    pending=list(enumerate(lines))
    available=list(candidates)
    proposals={}
    while pending and available:
        ranks={i:ranked_matches(line,available) for i,line in pending}
        owners={}
        for i,ranking in ranks.items():
            for score,q in ranking:
                if score>=.70:owners.setdefault(q['id'],[]).append((score,i))
        assigned=set()
        for i,ranking in ranks.items():
            if not ranking:continue
            score,q=ranking[0]
            if score<.70 or (len(ranking)>1 and score-ranking[1][0]<.099999):continue
            competitors=sorted(owners[q['id']],reverse=True)
            if competitors[0][1]!=i or (len(competitors)>1 and score-competitors[1][0]<.099999):continue
            proposals[i]=(score,q)
            assigned.add(q['id'])
        if not assigned:break
        pending=[(i,line) for i,line in pending if i not in proposals]
        available=[q for q in available if q['id'] not in assigned]
    # V136B: the same fee printed several times (one row per trip / container). Rows with the
    # identical amount pair up first; a single row left on each side then pairs as a price variance.
    taken={q['id'] for _,q in proposals.values()}
    groups={}
    for i,line in enumerate(lines):
        if i in proposals:continue
        groups.setdefault(canonical_fee(line.get('description')),[]).append(i)
    for key,members in groups.items():
        if not key:continue
        rest=[q for q in candidates if q.get('id') and q['id'] not in taken and q.get('total') is not None
              and match_score(lines[members[0]].get('description'),q.get('matchDescription') or q.get('description'))>=.9]
        if not rest or len(members)+len(rest)<3 or len(members)>len(rest):continue    # more invoice rows than quoted rows: a human decides which is extra
        for i in list(members):
            actual=numeric(lines[i].get('netRM'))
            hit=next((q for q in rest if actual is not None and money_equal(actual,q['total'])),None)
            if hit:
                proposals[i]=(match_score(lines[i].get('description'),hit.get('description')),hit)
                taken.add(hit['id']);rest.remove(hit);members.remove(i)
        if len(members)==1 and len(rest)==1:
            proposals[members[0]]=(match_score(lines[members[0]].get('description'),rest[0].get('description')),rest[0]);taken.add(rest[0]['id'])
    proposals.update(_rows_of_one_fee(lines,candidates,proposals))
    # V136B: the supplier wrote the fee differently but charged exactly the quoted amount
    # ("DOMESTIC FREIGHT - LCL" = "Ocean Freight PKLG → POD", "CMC" = "Container Maintenance").
    # Allowed only when the amount is unique on BOTH sides and nothing contradicts it.
    pending=[(i,line) for i,line in enumerate(lines) if i not in proposals]
    taken={q['id'] for _,q in proposals.values()}
    available=[q for q in candidates if q.get('id') and q['id'] not in taken and q.get('total') is not None]
    by_amount={}
    for i,line in pending:
        actual=numeric(line.get('netRM'))
        if actual is None or actual<=0:continue
        hits=[q for q in available if money_equal(actual,q['total']) and amount_match_allowed(line,q)]
        if len(hits)==1:by_amount.setdefault(hits[0]['id'],[]).append((i,hits[0],actual))
    for qid,owners in by_amount.items():
        if len(owners)!=1:continue
        i,q,actual=owners[0]
        if sum(1 for _,l in pending if numeric(l.get('netRM')) is not None and money_equal(numeric(l.get('netRM')),actual))!=1:continue
        proposals[i]=(max(.72,min(.89,match_score(lines[i].get('description'),q.get('matchDescription') or q.get('description')))),q)
        lines[i]['_amountMatch']=True
    # 1D81: a haulier writes only the way, one row for each trip ("Subang to Melaka", twice): they are the lorry of the job that has their
    # rate, as long as it has trips left
    lorries=[q for q in candidates if q.get('id') and q.get('qty') and q.get('total') is not None and _transport_fee(q.get('description')) and not _BESIDE_THE_TRIP.search(str(q.get('description') or ''))]
    if lorries:
        gone={}
        for i,(_,q) in proposals.items():gone[q['id']]=gone.get(q['id'],0)+(numeric(lines[i].get('quantity')) or 0)
        for i,line in enumerate(lines):
            n,net=numeric(line.get('quantity')),numeric(line.get('netRM'))
            if i in proposals or not n or not net or net<0 or not _way_only(line):continue
            hits=[q for q in lorries if _same_rate(line,q) and gone.get(q['id'],0)+n<=q['qty']+.0001
                  and not equipment_conflict(_equipment_text(line),_equipment_text(q))]
            if len(hits)==1:
                proposals[i]=(.8,hits[0]);gone[hits[0]['id']]=gone.get(hits[0]['id'],0)+n
                lines[i]['_amountMatch']=True
    # V164E: an invoice fee the quotation covers inside an inclusive price ("FOB charges incl. THC, B/L")
    # links to that price. Several invoice fees may share it; they are then reviewed as one combined amount.
    bundles=[q for q in candidates if q.get('id') and q.get('includes')]
    if bundles:
        for i,line in enumerate(lines):
            if i in proposals:continue
            hits=sorted(((included_hit(line,q),q) for q in bundles),key=lambda x:-x[0])
            if not hits or hits[0][0]<.8:continue
            if len(hits)>1 and hits[1][0]>=hits[0][0]-.05:continue    # two inclusive prices claim it: a person decides
            proposals[i]=(round(min(.88,hits[0][0]),3),hits[0][1])
            line['_includedMatch']=True
    return proposals


# Fee families that are the same service under a different name.
# Different family names that are the same service. Everything else (B/L vs documentation,
# forwarding vs customs, BAF vs FAF ...) stays distinct even when the amounts are equal.
_AMOUNT_COMPATIBLE=[{'TRANSPORT','INLAND_TRANSPORT'}]
_SIZE_WORDS=re.compile(r"\b\d+\s*[X\u00d7*]\s*(?=\d)|\b\d{1,3}(?:\.\d+)?\s*['\u2019]?\s*(?:FT|FEET|FOOTER|TONNES?|TONS?|T|MT|HC|HQ|GP|DC|DV|FR|OT|RF|RH)?\b",re.I)
def _same_in_another_size(a,b):
    """ocean freight of a 40HC and of a 20GP, a crane of 50 and of 30 tons: one thing, another size"""
    if not equipment_conflict(_equipment_text(a),_equipment_text(b)):return False
    x,y=(re.sub(r'\s+',' ',_SIZE_WORDS.sub(' ',str(v or ''))).strip() for v in (a.get('description'),b.get('matchDescription') or b.get('description')))
    return bool(x and y) and match_score(x,y)>=.9

def _sulphur_pair(a,b):
    """LSS and LSF are two charges, but some suppliers write one for the other"""
    try:
        import fee_map
        return {fee_map.classify(a.get('description')).primary,fee_map.classify(b.get('matchDescription') or b.get('description')).primary}=={'LOW_SULPHUR','LOW_SULPHUR_FUEL'}
    except Exception:return False

def maybe_same(lines,candidates):
    """1D85: a fee of the invoice that is beside no fee of the job, and the one fee of the job it may be: another name suppliers use for the same
    work ("Export declaration", quoted as "Customs clearance"), or the same thing in another size. Nothing is paired: the person is asked.
    Only when one is left on both sides. {position of the line: the quoted fee}"""
    used={x.get('quoteRowId') for x in lines if x.get('quoteRowId')}
    free=[q for q in candidates if q.get('id') and q.get('total') is not None and not q.get('group') and q['id'] not in used and str(q['id']).split('~')[0] not in used]
    left=[i for i,x in enumerate(lines) if not x.get('quoteRowId') and (numeric(x.get('netRM')) or 0)>0]
    near={i:[q for q in free if _same_in_another_size(lines[i],q) or _sulphur_pair(lines[i],q) or any(sc>=.55 for sc,_ in ranked_matches(lines[i],[q]))] for i in left}
    return {i:n[0] for i,n in near.items() if len(n)==1 and sum(1 for o in near.values() if any(q is n[0] for q in o))==1}

# names so wide that the same amount may well be the same fee ("Local charges", "Service fee")
_WIDE_FEES={'OTHER','LOCAL_CHARGES','FOB_PACKAGE','PORT_CHARGES'}
@functools.lru_cache(maxsize=20000)
def _two_known_fees(a,b):
    """1D85: two names that each say another fee ("Container detention", "Agency fee") are not one fee because they cost the same"""
    try:
        import fee_map
        x,y=fee_map.classify(a),fee_map.classify(b)
    except Exception:return False
    return bool(x.types and y.types and not (set(x.types)|set(y.types))&_WIDE_FEES and not set(x.types)&set(y.types)
                and not any({x.primary,y.primary}<=g for g in _OFTEN_ONE) and not match_score(a,b))

def amount_match_allowed(line,q):
    """No hard contradiction between an invoice fee and a quoted fee with the identical amount."""
    a=line.get('description') or '';b=q.get('matchDescription') or q.get('description') or ''
    fa,fb=_fee_family(a),_fee_family(b)
    if fa and fb and fa!=fb and not any(fa in g and fb in g for g in _AMOUNT_COMPATIBLE):return False
    if _two_known_fees(a,b):return False
    if equipment_conflict(_equipment_text(line),_equipment_text(q)):return False
    wa,wb=set(canonical_fee(a).split()),set(canonical_fee(b).split())
    for pair in ({'ORIGIN','DESTINATION'},{'IMPORT','EXPORT'},{'FCL','LCL'},{'LIFT_ON','LIFT_OFF'},{'DETENTION','DEMURRAGE'}):
        if wa & pair and wb & pair and wa & pair != wb & pair:return False
    qty,qq=numeric(line.get('quantity')),q.get('qty')
    if not compatible_uom(line.get('uom'),q.get('uom'),qty,qq,numeric(line.get('netRM')),q.get('total')):return False
    return True


_NOT_THE_LORRY=re.compile(r'\b(?:EXTRA|ADDITIONAL|WAITING|OVER\s*-?NIGHT|DETENTION|DEMURRAGE|TOLL|RETURN|SURCHARGE|EMPTY|FUEL|PERMIT|ESCORT|(?:UN)?LOADING|LABOU?R|DROP|PICK|STAND\s*-?BY|CANCEL\w*|CONTAINERS?|HIRE|RENTAL|HAULAGE|FREIGHT|FORK\s*-?LIFT)\b|(?:20|40|45)\s*[\'\u2019]?\s*(?:GP|HC|HQ|DC|DV|OT|FR|RF)\b',re.I)

@functools.lru_cache(maxsize=20000)
def _lorry(text):
    """1D53 (asked): the lorry a fee is, when the lorry is all it names: (feet, tonnes, its kind, how many), its body; None for any other fee."""
    import quote_loads
    if _NOT_THE_LORRY.search(text) or not quote_loads.vehicle_of({'type':text,'uom':'TRIP'}):return None
    # 1D62: "TAF 20'", "Manpower 20'" are no lorries of 20 ft: they paired with each other, and with "V.G.M. 20'"
    import fee_map
    if set(fee_map.classify(text).types)-{'TRANSPORT','CRANE'}:return None
    return quote_loads.facts_of(text),quote_loads.soft_of(text)

def lorry_score(a,b):
    """Two fees that are a lorry each: 0 when they are two lorries ("Tipper 10T", "Lorry 10T"), high when it is one lorry in other words ("40 ft lorry, below 22T", "Lorry 20T
    40ft"; "Low boy 45ft", "Low loader 45ft"); None when one of them is another fee."""
    import quote_loads
    x,y=_lorry(str(a or '')),_lorry(str(b or ''))
    if not x or not y:return None
    f,g=x[0],y[0]
    if not quote_loads.one_lorry(f,g) or not f[2] and not (f[0] and g[0] or f[1] and g[1]):return 0     # only tonnes against only feet: nothing on the invoice says it
    return .98 if x[1]==y[1] else .86 if not x[1] or not y[1] else .8

def equipment_spec(value):
    """Distinguish rated tonnage, foot length and container equipment; never conflate T and FT."""
    return list(_equipment_spec(str(value or '')))

@functools.lru_cache(maxsize=20000)
def _sizes(value):
    """1D24: (rated tonnes, foot lengths, container kinds) a fee names. 20' and 20ft and the 20 of 20GP are one length."""
    text=re.sub(r'(\d)\s*[X×*]\s*(?=\d)',r'\1 X ',str(value or '').upper())
    spec=_equipment_spec(text)
    feet={n for n,u in spec if u!='T'}|{int(n) for n in re.findall(r"(?<![A-Z0-9.])(20|40|45)\s*['’`]",text)}
    return ({n for n,u in spec if u=='T'},feet,{u for n,u in spec if u not in ('T','FT')})

def equipment_conflict(a,b):
    """Two texts name another lorry or container. What only one of them says is no contradiction: "20 ton trailer" is the
    quoted "20T 40ft"; "Haulage 40'" may be the quoted 40HC — but 20' is never 40', 10T never 20T, a 40GP never a 40HC."""
    same=lorry_score(a,b)
    if same is not None:return not same
    a,b=_sizes(str(a or '')),_sizes(str(b or ''))
    both=[(x,y) for x,y in zip(a,b) if x and y]
    return any(x!=y for x,y in both) or not both and any(a) and any(b)     # "20T" against "40ft": nothing says they are the same

def _equipment_text(x):return ' '.join(str(x.get(k) or '') for k in ('description','tonnage','container','lengthFt'))

@functools.lru_cache(maxsize=20000)
def _equipment_spec(value):
    text=re.sub(r'(\d)\s*[X×*]\s*(?=\d)',r'\1 X ',str(value or '').upper())
    found=[]
    for size,unit in re.findall(r"(?<![A-Z0-9])(\d{1,3})\s*(FT|FEET|TONNES?|TONS?|T)(?![A-Z])",text):
        found.append((int(size),'FT' if unit in ('FT','FEET') else 'T'))
    found += [(int(n),'HC'+dg) for n,dg in re.findall(r"(?<![A-Z0-9])(\d{2})\s*['’]?\s*H[CQ]\s*(DG)?\b",text)]
    found += [(int(n),'GP'+dg) for n,dg in re.findall(r"(?<![A-Z0-9])(\d{2})\s*['’]?\s*(?:GP|DC|DV)\s*(DG)?\b",text)]
    found += [(int(n),'FR') for n in re.findall(r"(?<![A-Z0-9])(\d{2})\s*['’]?\s*(?:FR|FLAT\s*RACK)\b",text)]
    found += [(int(n),'OT') for n in re.findall(r"(?<![A-Z0-9])(\d{2})\s*['’]?\s*(?:OT|OPEN\s*TOP)\b",text)]
    found += [(int(n),'RF') for n in re.findall(r"(?<![A-Z0-9])(\d{2})\s*['’]?\s*(?:RF|REEFER)\b",text)]
    return tuple(sorted(set(found)))

def numeric(x):
    try:
        y=float(x)
        return y if math.isfinite(y) else None
    except (TypeError,ValueError):return None

def _documented_quote_identity(quotation, supplier_id, row):
    """Evidence-specific label clarification, never a price override.

    PB0818 supplied comparison PDF p1: THC 8.00; FM Global original quote p2:
    THC Rate Increase 8.00. Outside these exact source conditions, do not
    equate base THC with an increase. The existing quote name remains visible.
    """
    meta=quotation.get('meta') or {}
    vendor=next((v.get('name') for v in quotation.get('suppliers') or [] if v.get('id')==supplier_id),'')
    if normalized(meta.get('project'))!='PB0818' or not normalized(vendor).startswith('FM GLOBAL'):return row
    if not re.search(r'LAHAD DATU|GAMALUX',normalized(meta.get('destination'))):return row
    if str(meta.get('date') or '') not in ('2026-10-30','30/10/2026','30.10.2026'):return row
    if canonical_fee(row['description'])=='TERMINAL_HANDLING' and row['rate']==8 and row['qty']==1 and row['total']==8 and normalized(row['uom']) in ('CBM','M3','WM','W M'):
        row['matchDescription']='THC Rate Increase'
        row['matchEvidence']='PB0818-Comparision Cost.pdf, p1 (THC) and p2 (FM Global original quote: THC Rate Increase)'
    return row

def _clean_includes(value):
    """V164E: charges a supplier's price covers ("FOB charges incl. THC, B/L, EDI"). Names only."""
    if not isinstance(value,list):return []
    out=[]
    for x in value[:30]:
        t=' '.join(str(x or '').split())[:60]
        if t and t.upper() not in {o.upper() for o in out}:out.append(t)
    return out

def included_hit(line,q):
    """Best score of an invoice fee against the charges an inclusive quoted price covers."""
    best=0.0
    for item in (q or {}).get('includes') or []:
        sc=match_score(line.get('description'),item)
        if sc>best:best=sc
    return best

def bundle_combined_ok(line,quoted,peers):
    """All invoice fees linked to one inclusive quoted price add up to that price."""
    if not quoted or not quoted.get('includes') or quoted.get('total') is None or not peers:return False
    group=[p for p in peers if p.get('quoteRowId') and p.get('quoteRowId')==line.get('quoteRowId')]
    if not group or not any(p.get('id')==line.get('id') for p in group):return False
    vals=[numeric(p.get('netRM')) for p in group]
    if any(v is None for v in vals):return False
    return money_equal(round(sum(vals),2),quoted['total'])

def with_services(doc):
    """1D79 · the job as its invoices see it. Who does the fumigation, the insurance or the lorry beside the comparison (doc['services'])
    sends an invoice of his own: he stands among the suppliers with the prices agreed for it, under the number of his work order
    ('svc:…'). A supplier of the comparison who does it too has it among his own fees — in an approved job only the chosen one.
    Nothing of the job itself is changed: this is a copy to read from."""
    if not isinstance(doc,dict) or not isinstance(doc.get('services'),list) or not doc['services']:return doc
    try:
        import workorders
        groups={}
        for x in workorders._svc_counted(doc):
            name=clean(x.get('supplier'),160)
            if name:groups.setdefault(workorders._svc_key(name),[name,[]])[1].append(x)
    except Exception:return doc
    sups=[x for x in doc.get('suppliers') or [] if isinstance(x,dict)]
    won=doc.get('selectedSupplierId') if quotation_board.current_status(doc)=='Finalized' else None
    more,rows,also=[],[],{}
    for key,(name,lines) in groups.items():
        same=next((x for x in sups if clean(x.get('name'),160) and workorders._svc_key(x.get('name'))==key and (not won or x.get('id')==won)),None)
        sid=same['id'] if same else key
        kinds=list(dict.fromkeys('' if (k:=clean(x.get('kind'),60) or 'Other service')=='Other service' else k for x in lines))
        if same:also[sid]=key
        else:more.append({'id':key,'name':name,'service':True,'what':', '.join(k for k in kinds if k) or 'Other service'})
        for n,x in enumerate(lines,1):
            kind,own=clean(x.get('kind'),60),clean(x.get('name'),300)
            what=own if own and (kind in ('','Other service') or kind.lower() in own.lower()) else ' — '.join(v for v in (kind,own) if v) or 'Service'
            qty=x.get('qty') if str(x.get('qty') if x.get('qty') is not None else '').strip() else '1'
            rows.append({'id':'svc:'+(clean(x.get('id'),60) or f'{key[4:]}-{n}'),'name':what,
                         'bids':{**{o['id']:{'notApplicable':True} for o in sups if o.get('id')},**{k:{'notApplicable':True} for k in groups},
                                 sid:{'rate':x.get('rate'),'qty':str(qty).replace(',',''),'uom':x.get('uom') or ''}}})
    if not rows:return doc
    return {**doc,'suppliers':[{**x,'also':also[x['id']]} if x.get('id') in also else x for x in sups]+more,
            'sections':list(doc.get('sections') or [])+[{'id':'svc','name':'Other services','rows':rows}]}

def _won_by_other(quotation,supplier_id):
    """An approved job takes the invoices of the chosen supplier, and of who does a service beside the comparison (1D79)."""
    won=quotation.get('selectedSupplierId')
    return bool(quotation_board.current_status(quotation)=='Finalized' and won and won!=supplier_id
                and not any(x.get('id')==supplier_id and x.get('service') for x in quotation.get('suppliers') or []))

def agreed_net(quotation,supplier_id):
    """1D79: what was agreed with a supplier for the whole job, before SST (the services he does beside the comparison too). None = not known."""
    import quotation_templates
    beside=[q['total'] for q in quote_rows({**quotation,'sections':[x for x in quotation.get('sections') or [] if x.get('id')=='svc']},supplier_id)]
    if any(v is None for v in beside):return None
    if any(x.get('id')==supplier_id and x.get('service') for x in quotation.get('suppliers') or []):return round(sum(beside),2) if beside else None
    own=next((x for x in quotation_templates.doc_totals({**quotation,'sections':[x for x in quotation.get('sections') or [] if x.get('id')!='svc']})['suppliers'] if x.get('id')==supplier_id),None)
    net=numeric((own or {}).get('net'))
    return round(net+sum(beside),2) if net else None

def quote_rows(quotation,supplier_id):
    out=[]
    for section in quotation.get('sections',[]):
        for row in section.get('rows',[]):
            b=(row.get('bids') or {}).get(supplier_id) or {}
            if b.get('notApplicable') or not b and str(supplier_id).startswith('svc:'):continue   # 1D79: the fumigation is asked for its own fees only
            try:
                rate,currency=quotation_board._parse_quote_rate(b.get('rate'))
            except (ValueError,TypeError):
                rate,currency=None,'MYR'
            qty,fx=numeric(b.get('qty')),numeric(b.get('fx') or 1)
            if currency!='MYR' and (fx is None or fx<=1):rate=None
            total=round(rate*qty*fx,2) if rate is not None and qty is not None and fx is not None and rate>=0 and qty>0 and fx>0 else None
            # 1D30: one price for a kind of fee, added up from a whole quotation: the invoice is compared with the fees in it. The sum
            # itself stays for the checks that were matched to it before ('group').
            parts=whole_parts.of(b)
            for n,p in enumerate(parts,1):
                out.append(_documented_quote_identity(quotation,supplier_id,{'id':f"{row.get('id') or ''}~{n}",'description':p['description'],'section':row.get('name') or section.get('name') or '',
                            'tonnage':'','container':'','lengthFt':'','uom':p['uom'],'rate':p['rate'],'qty':p['qty'] if p['uom'] else None,'total':p['amount'],'source':b.get('sourceRef') or '','includes':[]}))
            out.append(_documented_quote_identity(quotation,supplier_id,{'id':str(row.get('id') or ''),'description':row.get('description') or row.get('name') or '',
                        'section':section.get('name') or '', 'tonnage':row.get('tonnage') or '',
                        'container':row.get('container') or '', 'lengthFt':row.get('lengthFt') or '',
                        'uom':b.get('uom') or '', 'rate':rate,'qty':qty,'total':total,
                        'source':b.get('sourceRef') or '','includes':_clean_includes(b.get('includes')) or _clean_includes(whole_parts.names(b)),**({'group':True} if parts else {})}))      # 1D72: a sum that was changed by hand still covers its fees
    return out

# 1D24: one unit under its different spellings ("CTR" / "Container", "KGS" / "KG", "SHPT" / "Job")
_UNITS={'CONTAINER':'CONTAINERS CONT CONTR CTR CTRS CNTR CNTRS PER CONTAINER','KG':'KGS KILO KILOS PER KG','HOUR':'HOURS HR HRS PER HOUR','DAY':'DAYS PER DAY',
        'SHIPMENT':'SHIPMENTS SHP SHPT SHPMT JOB JOBS PER SHIPMENT','BL':'B L BLS B LS BILL PER BL PER B L AWB HAWB MAWB AWBS PER AWB','TRIP':'TRIPS PER TRIP','SET':'SETS PER SET','LOT':'LOTS',
        'MT':'TON TONS TONNE TONNES','CBM':'M3 PER CBM','NIGHT':'NIGHTS','UNIT':'UNITS PER UNIT','PCS':'PC PIECES NOS NO','W M':'WM','RT':'R T'}
_UNIT_OF={w:k for k,v in _UNITS.items() for w in ([k]+re.findall(r'PER (?:B L|[A-Z]+)|B LS|B L|R T|[A-Z0-9]+',v))}
def unit_of(value):
    u=normalized(str(value or '').replace('³','3'))
    return _UNIT_OF.get(u,u)

_COUNTED={'CONTAINER','TRIP','SET','LOT','SHIPMENT','BL','DOC','DOCUMENT'}
def unit_fits(line,q):
    """1D85: compatible_uom for a fee whose name says what it is: one container is one trip whatever its price is, and as many at the same
    price in another word for what is counted ("2 SET" of "2 CONT") is no other unit: nobody has to explain it"""
    u,w,n,m,net,total=line.get('uom'),q.get('uom'),numeric(line.get('quantity')),numeric(q.get('qty')),numeric(line.get('netRM')),numeric(q.get('total'))
    if compatible_uom(u,w,n,m,net,total) or one_price(u,n,m,net,total):return True
    a,b=unit_of(u),unit_of(w)
    if {a,b}=={'CONTAINER','TRIP'} and n and m and n<=m:return True
    return {a,b}<=_COUNTED and bool(n) and n==m and net is not None and total is not None and money_equal(net,total)

def one_price(uom,qty,quoted_qty,net,total):
    """1D85: one amount for all that was quoted ("1 LOT", RM 70.00, quoted as 2 containers of RM 35.00)"""
    net,total=numeric(net),numeric(total)
    return unit_of(uom) in ('SET','LOT','SHIPMENT') and numeric(qty)==1 and (numeric(quoted_qty) or 0)>1 and net is not None and total is not None and net>0 and money_equal(net,total)

def compatible_uom(invoice_uom,quote_uom,invoice_qty,quote_qty,actual,quoted_total):
    """Distinguish proven unit conflicts from generic OCR units.

    OCR often emits UNIT when the printed unit was not read. UNIT cannot prove
    that CBM/TRIP/SET is wrong. Amount and qty are compared independently.
    This does not certify that the invoice unit was correctly captured.
    """
    a,b=unit_of(invoice_uom),unit_of(quote_uom)
    if not a or not b or a==b:return True
    if {a,b} <= {'SHIPMENT','SET','BL','LOT','DOC','DOCUMENT'} and numeric(invoice_qty)==numeric(quote_qty)==1:return True   # once for the job
    if {a,b} <= {'W M','WM','CBM','M3','RT'} and numeric(invoice_qty)==numeric(quote_qty) and numeric(invoice_qty) is not None:return True
    if {a,b} <= {'SHP','SHIPMENT','TRIP','SET','BL','B L'} and numeric(invoice_qty)==numeric(quote_qty)==1 and numeric(actual)==numeric(quoted_total):return True
    if {a,b}=={'CONTAINER','TRIP'} and numeric(invoice_qty) and numeric(invoice_qty)==numeric(quote_qty) and actual is not None and quoted_total is not None and money_equal(actual,quoted_total):return True   # 1D24: one container a trip
    generic={'UNIT','EACH','EA','PCS','PIECE'}
    one_off=generic|{'SET','LOT'}
    if a in generic:
        # Treat default, non-specific OCR units as unknown rather than claiming
        # a substantive unit discrepancy. Dedicated quantity checks remain.
        return True
    if a in one_off and b in one_off:
        return numeric(invoice_qty)==1 and numeric(quote_qty)==1
    return False

def _ocr_human_corrected(line):
    """True only when a person changed the fee name. Automatic OCR clean-up (print artefacts,
    'BLFEE' -> 'B/L FEE', '10TON' -> '10 TON') is not a correction and needs no reason."""
    orig=line.get('originalOcrDescription')
    if not orig:return False
    cur=canonical_fee(line.get('description'))
    if cur==canonical_fee(orig):return False
    auto=line.get('autoCleanedDescription')
    if auto is None:
        try:
            from invoice_scanner import polish_ocr_fee_label as _polish
            auto=_polish(orig)
        except Exception:
            auto=''
    if auto and cur==canonical_fee(auto):return False
    return not set(cur.split())<=set(canonical_fee(orig).split())

def ocr_exception_warnings(line, quoted):
    """Keep source review notes, but do not confuse classification with a billing exception."""
    stage_only={'Confirm origin vs destination terminal before finalizing THC', 'Confirm origin vs destination delivery stage',
                # 1D24: where the service was, asked for its Journey code: no doubt about what is printed
                'Confirm crane location and stage', 'Confirm whether the survey was at origin or destination', 'Verify whether declaration belongs to export or import'}
    # 1D24: "Unrecognized fee description" says that the fee has no Journey code of its own. Found in the quotation by its name, it is known.
    if quoted and (line.get('matchBasis')=='manual' or any(sc>=.70 for sc,_ in ranked_matches(line,[quoted]))):stage_only=stage_only|{'Unrecognized fee description'}
    return [w for w in line.get('ocrWarnings') or [] if str(w).strip() not in stage_only]

def evaluate_fee(line,quoted,peers=None):
    flags=[]
    combined=bundle_combined_ok(line,quoted,peers)
    actual=numeric(line.get('netRM'))
    if actual is None:flags.append('MISSING_NET')
    if actual==0:flags.append('ZERO_NET_REVIEW')
    if not quoted:flags.append('UNMATCHED_FEE')
    else:
        if quoted['total'] is None: flags.append('MISSING_QUOTED_AMOUNT')
        elif actual is not None and not money_equal(quoted['total'],actual) and not combined:flags.append('PRICE_VARIANCE')
        if not combined and not unit_fits(line,quoted):flags.append('UOM_MISMATCH')
        if not combined and numeric(line.get('quantity')) and quoted['qty'] and abs(float(line['quantity'])-quoted['qty'])>0.0001 \
                and not one_price(line.get('uom'),line.get('quantity'),quoted['qty'],actual,quoted['total']):flags.append('QUANTITY_MISMATCH')
        if equipment_conflict(_equipment_text(line),_equipment_text(quoted)):flags.append('EQUIPMENT_MISMATCH')
        for field in ('tonnage','container','lengthFt'):
            if line.get(field) and quoted.get(field) and normalized(line[field])!=normalized(quoted[field]):flags.append('EQUIPMENT_MISMATCH')
    if _trip_line(line,quoted) and not line.get('serviceEvidence') and not any(d.get('docType') in ('DO','GATE_PASS','TRIP_RECORD','POD') for d in line.get('supportDocuments') or []):
        flags.append('SERVICE_EVIDENCE_REQUIRED')
    if not line.get('routeVerified'):flags.append('ROUTE_REQUIRES_CONFIRMATION')
    if equipment_spec(line.get('description')) and not line.get('equipmentVerified'):flags.append('EQUIPMENT_REQUIRES_CONFIRMATION')
    if ocr_exception_warnings(line,quoted):flags.append('OCR_REVIEW_REQUIRED')
    if _ocr_human_corrected(line):
        flags.append('OCR_DESCRIPTION_CORRECTED')
    # 1D24: a fee a person chose (choose_match) is not "AI is not sure"
    if quoted and line.get('matchBasis')!='manual' and not any(sc>=.70 for sc,_ in ranked_matches(line,[quoted])) and not (quoted.get('includes') and included_hit(line,quoted)>=.8):
        same_money=actual is not None and quoted.get('total') is not None and money_equal(actual,quoted['total'])
        if not (line.get('matchBasis')=='amount' and (same_money and amount_match_allowed(line,quoted) or _way_only(line) and _same_rate(line,quoted))):
            flags.append('LOW_CONFIDENCE_QUOTE_MATCH')
    if not line.get('classificationVerified'):flags.append('CLASSIFICATION_REQUIRES_CONFIRMATION')
    return list(dict.fromkeys(flags))

def preview(invoice,quotation,supplier_id):
    candidates=quote_rows(quotation,supplier_id)
    output=[]
    entries=[dict(e,description=clean(e.get('description'),900)) for e in invoice.get('fees') or [] if isinstance(e,dict)]
    proposals=proposed_matches(entries,candidates)
    for i,entry in enumerate(entries):
        description=entry['description']
        ranking=ranked_matches(entry,candidates)
        score,proposed=proposals.get(i,(0,None))
        code,_,_=suggest_code(description,entry.get('rawText') or '')
        code=entry.get('code') if CODE_PATTERN.fullmatch(str(entry.get('code') or '')) else code
        semantic=understand(description,entry.get('rawText') or '')
        trip = entry.get('tripDetails') is True
        detected=equipment_spec(description)
        inferred_t=next((str(n)+'T' for n,u in detected if u=='T'),'')
        inferred_ft=next((str(n)+'FT' for n,u in detected if u=='FT'),'')
        inferred_hc=next((str(n)+'HC' for n,u in detected if u=='HC'),'')
        route_guess=semantic['route']
        printed_route=[x.strip() for x in str(entry.get('routeText') or '').split('→')] if '→' in str(entry.get('routeText') or '') else ['','']
        # Shipment-level OCR measurements are context, not the quantity of this charge.
        measurements=invoice.get('shipmentMeasurements') if isinstance(invoice.get('shipmentMeasurements'),dict) else {}
        shipment_weight=measurements.get('shipmentWeightKg')
        shipment_m3=measurements.get('shipmentVolumeM3')
        line={'id':str(uuid.uuid4()),'page':entry.get('page') or 1,'lineNumber':entry.get('lineNumber') or i+1,
              'description':description,'aiInterpretation':semantic,'originalOcrDescription':clean(entry.get('originalOcrDescription') or description,900),'autoCleanedDescription':clean(entry.get('autoCleanedDescription'),900) if entry.get('autoCleanedDescription') else None,'originalOcrNetRM':entry.get('netRM'),'originalOcrQuantity':entry.get('quantity') or 1,'originalOcrUom':entry.get('uom') or 'UNIT','ocrCorrections':[],'ocrCorrectionReason':'','classificationVerified':False,'amountVerified':False,'netRM':entry.get('netRM'),'quantity':entry.get('quantity') or 1,
              'uom':entry.get('uom') or 'UNIT','code':code or '', 'codeWhy':clean(entry.get('reason'),160) if entry.get('code') and entry.get('code')==code else '', 'tonnage':entry.get('tonnage') or inferred_t,
              'container':entry.get('container') or inferred_hc, 'lengthFt':entry.get('lengthFt') or inferred_ft,
              'equipmentVerified':False,
              'equipmentDetected':clean((entry.get('equipmentDetected') or {}).get('text') if isinstance(entry.get('equipmentDetected'),dict) else '',120),
              'quoteRowId':proposed['id'] if proposed else '', 'matchConfidence':round(min(score,1),3),'matchSource':'AI' if proposed else '',
              'matchBasis':'included' if proposed and entry.get('_includedMatch') else ('amount' if proposed and entry.get('_amountMatch') else ('name' if proposed else '')),
              'alternatives':[{'id':q['id'],'description':q['description'],'score':min(s,1)} for s,q in ranking[:3]],
              'unitPrice':numeric(entry.get('unitPrice')),'currency':clean(entry.get('currency'),8),'exRate':numeric(entry.get('exRate')),
              'routeText':clean(entry.get('routeText'),200),'deliveryOrderRefs':clean(entry.get('deliveryOrderRefs'),160),
              'originalOcrText':clean(entry.get('rawText'),1200), 'tripDetails':trip,
              'vehicleRegistration':clean(entry.get('vehicleRegistration'),80), 'vehicleMarker':clean(entry.get('vehicleMarker'),80),
              'serviceDate':_invoice_header_date(entry.get('serviceDate'), 'Trip service date') if trip else '',
              'ocrWarnings':entry.get('warnings') or [],'amountReviewSuggestion':entry.get('amountReviewSuggestion'),'reason':'','serviceEvidence':'','evidenceVerified':False,'supportDocuments':[],
              'origin':route_side.proper(clean(entry.get('origin') or printed_route[0] or ('' if trip else invoice.get('origin') or route_guess['origin'] or quotation.get('meta',{}).get('origin')),200)),
              'dest':route_side.proper(clean(entry.get('dest') or printed_route[1] or ('' if trip else invoice.get('dest') or route_guess['destination'] or quotation.get('meta',{}).get('destination')),200)),
              'routeVerified':False,
              'shipmentWeightKg':shipment_weight,'shipmentVolumeM3':shipment_m3,
              'shipmentMeasurementEvidence':measurements.get('measurementEvidence') or [],
              'shipmentMeasurementsVerified':False,
              'status':'Pending','postedId':None}
        if isinstance(entry.get('doPage'),int) and not isinstance(entry.get('doPage'),bool) and 0<entry['doPage']<=300:line['doPage']=entry['doPage']   # 1D81: its delivery order is a page of the same PDF
        line['_q']=proposed
        # Invoice header routes and quotation meta are contextual suggestions, never fee-level proof.
        line['aiInterpretation']['routeSource']='Printed fee line' if (route_guess['origin'] and route_guess['destination']) or line.get('routeText') else 'Contextual header or quotation fallback; reviewer must verify' 
        output.append(line)
    for line in output:
        q=line.pop('_q',None)
        line['flags']=evaluate_fee(line,q,output)
        if len(line['aiInterpretation']['equipment']['tonnage'])>1 or len(line['aiInterpretation']['equipment']['lengthFt'])>1 or len(line['aiInterpretation']['equipment']['containers'])>1:
            line['flags']=list(dict.fromkeys(line['flags']+['MULTIPLE_EQUIPMENT_REVIEW']))
    return output

def _table(conn):
    conn.execute('CREATE TABLE IF NOT EXISTS bm_invoice_verifications (id TEXT PRIMARY KEY, quote_id TEXT NOT NULL, invoice_ref TEXT NOT NULL, supplier_id TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_bm_verify_quote ON bm_invoice_verifications(quote_id)')
    conn.execute('''CREATE TABLE IF NOT EXISTS bm_verification_support (id TEXT PRIMARY KEY, verification_id TEXT NOT NULL, fee_line_id TEXT NOT NULL, doc_type TEXT NOT NULL, filename TEXT NOT NULL, sha256 TEXT NOT NULL, size_bytes BIGINT NOT NULL, uploaded_at TEXT NOT NULL, uploaded_by TEXT NOT NULL)''')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_bm_support_line ON bm_verification_support(verification_id, fee_line_id)')
    conn.execute('''CREATE TABLE IF NOT EXISTS bm_private_evidence_blobs (sha256 TEXT PRIMARY KEY, data BYTEA NOT NULL, size_bytes BIGINT NOT NULL, created_at TEXT NOT NULL)''')

def _supplier_name_score(ocr_name, short, quote_name):
    """0..1 similarity of the printed issuer and a quotation supplier column."""
    if not quote_name:return 0.0
    qn=normalized(quote_name);qt=set(qn.split())
    if short and normalized(short) and (normalized(short)==qn or set(normalized(short).split())<=qt):return 1.0
    if supplier_name_matches(ocr_name,quote_name):return 1.0 if normalized(ocr_name)==qn else max(.8,supplier_name_similarity(ocr_name,quote_name))
    return min(.6,supplier_name_similarity(ocr_name,quote_name)*.6)

_PROJECT=re.compile(r'(?:[A-Z]{1,5}\d{3,}[A-Z]?|\d{6,})')
def _project_keys(values):
    """1D62: the project numbers of some texts, each in one form: "PB 958", "pb-0958" and "PB0958 (boiler 2)" are one, "PB0958 & PB0960" are two."""
    import project_no
    return sorted({k for v in values if v for k in project_no.keys(v) if _PROJECT.fullmatch(k)})

def quotation_index():
    """Every quotation as a compact entry: number, project and each supplier's quoted rows (description, rate, qty, total).
    1C35: kept as a compressed snapshot, rebuilt only when a quotation changes (Supabase egress). 1C37: also used to find
    a supplier quotation that was already put into another quotation."""
    # 1C35: a compact index (number, project, each supplier's quoted rows) instead of every full quotation document —
    # kept as a compressed snapshot, rebuilt only when a quotation changes (Supabase egress on every scanned invoice)
    import snapshots
    def build(conn):
        index=[]
        for t in payload_cache.payloads(conn,'quotation_documents'):
            doc=with_services(json.loads(t));meta=doc.get('meta') or {}
            index.append({'id':doc.get('id'),'quotationNumber':doc.get('quotationNumber') or '','updatedAt':doc.get('updatedAt') or '',
                'label':' '.join(str(x or '') for x in (doc.get('quotationNumber'),meta.get('projectNo'),meta.get('project'),doc.get('project'),meta.get('title'))),
                'project':meta.get('project') or doc.get('project') or meta.get('projectNo') or '',
                'projects':_project_keys([meta.get('projectNo'),meta.get('project'),doc.get('project')]+[j.get(k) for j in meta.get('jobs') or [] if isinstance(j,dict) for k in ('project','projectNo')]),   # 1D62
                'finalized':quotation_board.current_status(doc)=='Finalized','winner':doc.get('selectedSupplierId') or '',   # 1C66
                'origin':clean(meta.get('origin'),160),'dest':clean(meta.get('destination'),160),   # 1D80: which trip of an invoice is for this job
                'suppliers':[{'id':sup['id'],'name':sup.get('name') or '',**{k:sup[k] for k in ('service','also','what') if sup.get(k)},
                              'rows':[q for q in quote_rows(doc,sup['id']) if q.get('total') is not None and not q.get('group')]}
                             for sup in doc.get('suppliers') or [] if isinstance(sup,dict) and sup.get('id')]})
        return index
    with db.connect(DB,timeout=15) as conn:
        return snapshots.cached(conn,'quotation_suggest_index_1d85',
            "SELECT md5(coalesce(string_agg(id || '@' || updated_at || '#' || length(payload), ',' ORDER BY id),'')) FROM quotation_documents",(),build)

def suggest_quotations(invoice):
    """V136A: AI picks the quotation + supplier column for a freshly scanned invoice.

    Evidence only: printed issuer vs supplier column, project number, and how many invoice fees
    find a confident one-to-one quoted fee (meaning AND amount, the shared matching rules).
    Returns ranked candidates; the reviewer still confirms. Nothing is written."""
    if not isinstance(invoice,dict):raise ValueError('Invalid request')
    name=clean(invoice.get('supplier'),160);short=clean(invoice.get('supplierShort'),40)
    projects={normalized(p) for p in (invoice.get('projectCandidates') or []) if normalized(p)}
    numbers=set(_project_keys(invoice.get('projectCandidates') or []))
    lines=[]
    for f in (invoice.get('fees') or [])[:80]:
        if not isinstance(f,dict):continue
        lines.append({'description':clean(f.get('description'),300),'netRM':numeric(f.get('netRM')),'quantity':numeric(f.get('quantity')),
                      'uom':clean(f.get('uom'),30),'tonnage':clean(f.get('tonnage'),30),'container':clean(f.get('container'),60),'lengthFt':clean(f.get('lengthFt'),30),
                      'tripDetails':f.get('tripDetails') is True,'origin':clean(f.get('origin'),200),'dest':clean(f.get('dest'),200)})
    docs=quotation_index()
    # 1D21: our own job number printed on the invoice ("Our Ref: J2612-01") says which job it is, whatever the fees are called
    import job_numbers
    printed_words={_key(w) for t in list(invoice.get('printedRefs') or [])[:20]+[invoice.get('invoiceRef')] for w in re.split(r'[\s,;:/()\[\]#]+',str(t or ''))}
    linked=work_links(invoice)                 # 1C66: work orders and deliveries printed on the invoice → (quotation, supplier)
    picked=invoice.get('chosen') if isinstance(invoice.get('chosen'),dict) else {}   # 1D85: what the person chose: held against the paper
    out=[];chosen=None
    for doc in docs:
        label=doc['label']
        # 1D62: the numbers as numbers ("PB 958" is PB0958; "PB095" is no part of PB0958); words only when the invoice prints no number
        theirs=set(doc.get('projects') or ())
        project_hit=bool(numbers&theirs) or bool(projects and not (numbers and theirs) and any(p in normalized(label).split() or len(p)>=5 and p in normalized(label) for p in projects))
        project_other=bool(numbers and theirs and not project_hit)
        own={_key(doc.get('quotationNumber')),_key(job_numbers.display(doc.get('quotationNumber') or ''))}
        job_hit=any(len(k)>=5 and k in printed_words for k in own)
        for sup in doc['suppliers']:
            # 1C66: a finalized quotation can only be checked against the supplier that was approved on it
            if doc.get('finalized') and doc.get('winner') and doc['winner']!=sup['id'] and not sup.get('service'):continue
            ns=_supplier_name_score(name,short,sup.get('name'))
            rows=sup['rows']
            fee_hits=len(proposed_matches(lines,rows)) if lines and rows else 0
            amount_hits=sum(1 for l in lines if l['netRM'] and any(money_equal(l['netRM'],q['total']) for q in rows))
            cover=fee_hits/len(lines) if lines else 0
            score=.45*ns+.35*cover+.12*(1 if project_hit else 0)+.08*(amount_hits/len(lines) if lines else 0)
            link=linked.get((doc.get('id'),sup['id'])) or linked.get((doc.get('id'),sup.get('also')))
            approved=bool(doc.get('finalized') and (doc.get('winner')==sup['id'] or sup.get('service')))
            if link:score+=.4
            if job_hit:score+=.4
            if project_other and not link and not job_hit:score-=.12
            if approved:score+=.08
            mine=bool(picked) and picked.get('quoteId')==doc.get('id') and picked.get('supplierId')==sup['id']
            if not mine and ns<.5 and fee_hits<2 and not link and not job_hit and not (project_hit and fee_hits):continue
            reasons=[]
            if link:reasons.append(link)
            if job_hit:reasons.append('Job %s is printed on the invoice'%(job_numbers.display(doc.get('quotationNumber') or '') or 'number'))
            if approved:reasons.append('This supplier was approved on this quotation')
            if ns>=.8:reasons.append('Supplier name matches the printed issuer')
            elif ns>=.5:reasons.append('Supplier name is similar to the printed issuer')
            if project_hit:reasons.append('Project number on the invoice matches this quotation')
            elif project_other:reasons.append('Another project: the invoice says %s, this job is %s'%(', '.join(sorted(numbers)[:2]),', '.join(sorted(theirs)[:2])))
            if lines:reasons.append(f'{fee_hits} of {len(lines)} fees match a quoted fee')
            if amount_hits:reasons.append(f'{amount_hits} amount(s) equal a quoted total')
            out.append({'quotationId':doc.get('id'),'quotationNumber':doc.get('quotationNumber') or '','project':doc.get('project') or '',
                        'supplierId':sup['id'],'supplierName':sup.get('name') or '','score':round(score,3),'feeMatches':fee_hits,'feeCount':len(lines),
                        'nameScore':round(ns,2),'projectMatch':project_hit,'projectOther':project_other,'reasons':reasons,'updatedAt':doc.get('updatedAt') or '',
                        'workLink':bool(link),'approved':approved,'jobPrinted':job_hit})
            if mine:chosen=dict(out[-1],nameOk=bool(name) and supplier_name_matches(name,sup.get('name')))
    out.sort(key=lambda c:(-c['score'],-c['feeMatches'],str(c['updatedAt'])),reverse=False)
    top=out[0] if out else None
    confident=bool(top and top['score']>=.55 and (top['nameScore']>=.5 or top['workLink'] or top['jobPrinted'] and top['approved']) and (len(out)==1 or top['score']-out[1]['score']>=.12))
    dup=[]
    try:   # under the printed name, and under the supplier it was matched to (a misread name is still the same supplier)
        names=[n for n in (name,short,chosen['supplierName'] if chosen else top['supplierName'] if confident else '') if n]
        for n in names or ['']:
            dup+=[d for d in duplicates(invoice.get('invoiceRef'),n) if d['id'] not in {x['id'] for x in dup}]
    except Exception:dup=[]
    share=None
    if len(lines)>1:
        try:   # 1D80: a haulier's invoice for the trips of several jobs
            import invoice_parts
            share=invoice_parts.suggest(invoice,docs)
        except Exception as exc:print('Invoice parts:',type(exc).__name__,str(exc)[:160],flush=True)
    other=None
    if chosen:
        import invoice_pick
        other=invoice_pick.weigh(out,chosen)
        if other:other={**other['c'],'why':other['why']}
    return {'candidates':out[:6],'confident':confident and not (share and share['several']),'duplicates':dup,**({'share':share} if share and share['jobs'] else {}),
            **({'chosen':chosen,'other':other} if chosen else {})}

_WO_RX=re.compile(r'\bWO\s*-?\s*\d{2}\s*-\s*\d{3,6}\b',re.I)
def _key(v):return re.sub(r'[^A-Z0-9]','',str(v or '').upper())

def work_links(invoice):
    """1C66: the work orders (our PO numbers) and deliveries (DO, lorry plate, DL number) named on the invoice, each
    traced to the quotation and supplier the work order was made from: {(quotationId, supplierId): reason}.
    Read only. A DO or plate only counts when it is on a fee row or a printed reference line, not anywhere on the page."""
    texts=[str(x or '') for x in (invoice.get('printedRefs') or [])[:20]]
    texts.append(str(invoice.get('invoiceRef') or ''))
    for f in (invoice.get('fees') or [])[:80]:
        if isinstance(f,dict):texts+= [str(f.get('description') or ''),str(f.get('deliveryOrderRefs') or '')]
    blob=' '.join(texts)[:20000]
    lines_c=[_key(t) for t in texts if t]           # each reference line without spaces: "ABC 1234" → ABC1234
    words={_key(w) for w in re.split(r'[\s,;:/·()\[\]#]+',blob.upper())}
    words={w for w in words if len(w)>=4}
    wos={_key(m.group(0)) for m in _WO_RX.finditer(blob)}
    if not words and not wos:return {}
    out={}
    try:
        import workorders
        orders=workorders.list_orders()
    except Exception:
        return {}
    by_no={}
    for o in orders:
        src=o.get('source') or {}
        if src.get('kind')=='quotation' and src.get('id') and o.get('status')!='Cancelled':by_no[_key(o.get('woNo'))]=(src['id'],src.get('supplierId') or '',o.get('woNo'))
    for k,(qid,sid,no) in by_no.items():
        if k and (k in wos or k in words) and sid:out.setdefault((qid,sid),'Work order %s (our PO, made from this quotation for this supplier) is printed on the invoice'%no)
    try:
        import deliveries
        rows=deliveries.ref_index()      # 1C67: kept in the server until a delivery changes
    except Exception:
        rows=[]
    for r in rows:
        wo=by_no.get(_key(r.get('woNo')))
        if not wo:continue
        def seen(v):
            k=_key(v)
            if len(k)<4:return False
            if k in words:return True
            # spaced out on the invoice ("ABC 1234", "DO 7788 1"): only a mix of letters and digits, long enough not to be a number
            return len(k)>=6 and re.search(r'[A-Z]',k) and re.search(r'\d',k) and any(k in l for l in lines_c)
        hit=[('DO',x) for x in r.get('doNos') or [] if seen(x)]
        if seen(r.get('plate')):hit.append(('lorry',r.get('plate')))
        if _key(r.get('no')) and _key(r.get('no')) in words:hit.append(('delivery',r.get('no')))
        if hit:
            what,val=hit[0]
            out.setdefault((wo[0],wo[1]),'%s %s on the invoice is delivery %s of work order %s, made from this quotation'%(what,val,r.get('no') or '',wo[2]))
    return out

def duplicates(invoice_ref,supplier_name,exclude=None):
    """1C66: the same invoice number from the same supplier already being checked (under any quotation) — paid twice otherwise."""
    ref=_key(invoice_ref)
    if len(ref)<3:return []
    out=[]
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        rows=[(t,) for t in payload_cache.payloads(conn,'bm_invoice_verifications',order='created_at DESC',limit=2000)]
    for (raw,) in rows:
        r=json.loads(raw)
        if r.get('id')==exclude or _key(r.get('invoiceRef'))!=ref:continue
        names=[r.get('supplier'),r.get('supplierOCRName')]
        if supplier_name and not any(n and (supplier_name_matches(supplier_name,n) or normalized(n)==normalized(supplier_name)) for n in names):continue
        out.append({'id':r.get('id'),'invoiceRef':r.get('invoiceRef'),'quotationNumber':r.get('quotationNumber') or '','supplier':r.get('supplier') or '',
                    'stage':_stage(r),'createdAt':r.get('createdAt') or '','createdBy':r.get('createdBy') or '',
                    'quoteId':r.get('quoteId') or '','supplierId':r.get('supplierId') or ''})
    return out[:5]

def _quote(conn,quote_id):
    row=conn.execute('SELECT payload FROM quotation_documents WHERE id=?',(quote_id,)).fetchone()
    if not row:raise KeyError('Quotation not found')
    return with_services(json.loads(row[0]))

def _validate_identity(data):
    if not isinstance(data,dict):raise ValueError('Invalid request')
    ref=clean(data.get('invoiceRef'),100)
    if not ref:raise ValueError('Invoice number required')
    return ref

def _invoice_header_date(value, label):
    value = clean(value, 20)
    if not value:
        return ''
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        year, month, day = value.split('-')
        value = f'{day}/{month}/{year}'
    try:
        return iso_date(value)
    except ValueError as exc:
        raise ValueError(f'{label} must be a valid date in DD/MM/YYYY format') from exc


def create(data,actor,part=None):
    """part (1D80): {'id', 'split', 'dry'} — one of the checks of an invoice that is for several jobs (invoice_parts.py); dry = only try it"""
    if not _preparer(actor):
        raise PermissionError('User role required to submit a new scanned invoice')
    ref=_validate_identity(data)
    quote_id=str(data.get('quoteId') or '');supplier_id=str(data.get('supplierId') or '')
    if not isinstance(data.get('invoice'),dict):raise ValueError('Reviewed OCR invoice is required')
    invoice=data['invoice']
    if str(invoice.get('documentType') or '').upper() in ('MULTI_SUPPLIER_COMPARISON','CREDIT_NOTE','PROFORMA'):
        raise ValueError('Comparison / Credit Note / Proforma cannot enter standard ACTUAL verification')
    fees=invoice.get('fees')
    if not isinstance(fees,list) or not 1<=len(fees)<=MAX_LINES:raise ValueError('Invoice must contain 1–100 fee lines')
    if ref.casefold()!=clean(invoice.get('invoiceRef'),100).casefold():raise ValueError('Invoice number differs from scanned document')
    if data.get('currencyConfirmedRM') is not True:
        raise ValueError('Verify invoice NET amounts are in MYR; document any foreign-currency conversion before approval')
    source_count=data.get('verifiedSourceFeeCount')
    if (data.get('sourcePagesReviewed') is not True or isinstance(source_count,bool) or
        not isinstance(source_count,(int,float)) or not math.isfinite(source_count) or
        not float(source_count).is_integer() or int(source_count)!=len(fees)):
        raise ValueError('Review all PDF pages and confirm the exact billable fee count')
    if any(not isinstance(x,dict) or not isinstance(x.get('page'),int) or not 1<=x['page']<=300 for x in fees):
        raise ValueError('OCR fee page provenance must be available for every fee line')
    # Selecting a PDF page is not proof that the entire invoice was reviewed.
    # Require a separate, auditable attestation for page-scoped scans.
    source_pages=clean(data.get('sourcePageSelection'),90)
    if source_pages:
        if not re.fullmatch(r'\d+(?:\s*-\s*\d+)?(?:\s*,\s*\d+(?:\s*-\s*\d+)?)*', source_pages):
            raise ValueError('Invalid source page selection')
        if data.get('selectedInvoiceComplete') is not True:
            raise ValueError('Selected pages must contain the complete invoice before verification')
    evidence_id=data.get('pdfDocumentId')
    if not isinstance(evidence_id,int) or evidence_id<1:raise ValueError('Original PDF must be saved in Evidence Library first')
    from invoice_pdf_library import document
    evidence_name,evidence_path=document(ROOT,evidence_id)
    if normalized(evidence_name)!=normalized(data.get('sourceFile')):
        raise ValueError('Original evidence filename does not match the uploaded invoice PDF')
    with db.connect(DB,timeout=15) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        quotation=_quote(conn,quote_id)
        supplier=next((s for s in quotation.get('suppliers',[]) if s.get('id')==supplier_id),None)
        if not supplier:raise ValueError('Choose the supplier from the selected quotation')
        # A finalized quotation identifies the authorized winning supplier.
        # Comparing a different supplier is fine in a draft, but cannot be
        # mistaken for an approved purchasing commitment.
        winning=quotation.get('selectedSupplierId')
        if _won_by_other(quotation,supplier_id):
            won=next((str(s.get('name') or '') for s in quotation.get('suppliers') or [] if s.get('id')==winning),'another supplier')
            raise ValueError('This job was approved with %s, not with %s. Choose %s as the supplier — or, if the job really went to %s, have the job returned and approved again with that supplier first.'
                             %(won,supplier.get('name') or 'this supplier',won,supplier.get('name') or 'this supplier'))
        if normalized(invoice.get('supplier')) and not supplier_name_matches(invoice.get('supplier'),supplier.get('name')) and len(str(data.get('supplierMismatchReason') or '').strip())<10:
            raise ValueError('OCR supplier differs from quotation supplier. Explain the mismatch.')
        existing=conn.execute('SELECT id FROM bm_invoice_verifications WHERE lower(invoice_ref)=lower(?) AND quote_id=? AND supplier_id=?',(ref,quote_id,supplier_id)).fetchone()
        if existing:raise ValueError('Invoice already in verification for this quotation and supplier')
    # 1C66: the same invoice number of the same supplier under another quotation is stopped (it would be paid twice),
    # unless the person says it is a different invoice that happens to have the same number
    if data.get('duplicateOk') is not True:
        dup=duplicates(ref,supplier.get('name'))
        if dup:
            d=dup[0]
            raise ValueError('Invoice %s of %s is already being checked under %s (%s, added by %s). Open that review, or tick "This is a different invoice with the same number".'
                             %(d['invoiceRef'],d['supplier'] or supplier.get('name'),__import__('job_numbers').display(d['quotationNumber']) or 'another job',_STAGE_WORD.get(d['stage'],d['stage']),d['createdBy'] or 'someone'))
    with db.connect(DB,timeout=15) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        existing=conn.execute('SELECT id FROM bm_invoice_verifications WHERE lower(invoice_ref)=lower(?) AND quote_id=? AND supplier_id=?',(ref,quote_id,supplier_id)).fetchone()
        if existing:raise ValueError('Invoice already in verification for this quotation and supplier')
        now=utc();rid=part['id'] if part else str(uuid.uuid4());lines=preview(invoice,quotation,supplier_id)
        header_dates = {
            field: _invoice_header_date(invoice.get(field), label)
            for field, label in (('invoiceDate', 'Invoice date'), ('serviceDate', 'Service date'),
                                 ('deliveryDate', 'Delivery date'), ('arrivalDate', 'Arrival date'))
        }
        quote_meta = quotation.get('meta') or {}
        quotation_project = clean(quote_meta.get('projectNo') or quote_meta.get('project'), 120)
        shared_trip = None                 # 1C64: a quotation for several jobs on one lorry — how this invoice is shared
        if len(quote_meta.get('jobs') or []) > 1:
            try:
                import trip_jobs
                st_ = trip_jobs.clean_stops(quote_meta.get('stops'))
                shared_trip = trip_jobs.summary(trip_jobs.clean_jobs(quote_meta.get('jobs'), st_), st_, trip_jobs.clean_split(quote_meta.get('split')),
                                                quote_meta.get('tripKm') or (quote_meta.get('route') or {}).get('km'))
            except (ValueError, TypeError):
                shared_trip = None
        project = clean(invoice['shipment'], 120) if 'shipment' in invoice else quotation_project
        default_container = clean(invoice.get('defaultContainer'), 80)
        if default_container and invoice.get('defaultContainerVerified') is not True:
            raise ValueError('Verify the default container against the original invoice or leave it blank')
        measurements = invoice.get('shipmentMeasurements')
        measurements = dict(measurements) if isinstance(measurements, dict) else {}
        raw_packages = measurements.get('shipmentPackageCount')
        if raw_packages not in (None, ''):
            package_count = numeric(raw_packages)
            if (isinstance(raw_packages, bool) or package_count is None or not 1 <= package_count <= 999999999
                    or not float(package_count).is_integer()):
                raise ValueError('Shipment packages / cases must be a positive whole number')
            measurements['shipmentPackageCount'] = int(package_count)
        payload={'id':rid,'quoteId':quote_id,'quotationNumber':quotation.get('quotationNumber'),
                 'supplierId':supplier_id,'supplier':supplier.get('name'),'invoiceRef':ref,**header_dates,
                 'invoiceTerms':clean(invoice.get('invoiceTerms'),80),
                 'project':project,'quotationProject':quotation_project,'sharedTrip':shared_trip,
                 'defaultContainer':default_container,'defaultContainerVerified':bool(default_container),
                 'origin':clean(quotation.get('meta',{}).get('origin'),200),'dest':clean(quotation.get('meta',{}).get('destination'),200),
                 'pdfDocumentId':evidence_id,'sourceFile':clean(data.get('sourceFile'),180),
                 'sourcePageCount':_pdf_pages(str(evidence_path)),'sourcePageSelection':source_pages,'selectedInvoiceComplete':bool(data.get('selectedInvoiceComplete')),
                 'supplierMismatchReason':clean(data.get('supplierMismatchReason'),500),
                 'supplierOCRName':clean(invoice.get('supplier'),200),'supplierAliasVerified':supplier_name_matches(invoice.get('supplier'),supplier.get('name')),
                 'shipmentMeasurements':measurements,
                 'shipmentRouteCandidate':{'origin':clean(invoice.get('origin'),200),'destination':clean(invoice.get('dest'),200), 'source':'OCR document header; fee route may differ'},
                 'lines':lines,
                 'workflowStage':'USER_REVIEW','workflowVersion':4,'workflowHistory':[],
                 'quoteFeeOptions':quote_rows(quotation,supplier_id),
                 'sourceSummary':invoice.get('summary') if isinstance(invoice.get('summary'),dict) else {},
                 'createdAt':now,'createdBy':audit_actor.actor_name(actor),'createdByUserId':(actor or {}).get('id'),'events':[{'action':'CREATED','at':now,'by':audit_actor.actor_name(actor)}]}
        write_parts(conn,payload,payload['quoteFeeOptions'])
        if part:
            if part.get('dry'):return payload
            payload['split']=part['split'];payload['events'][0]['part']='%d of %d'%(part['split']['nth'],part['split']['of'])
        conn.execute('INSERT INTO bm_invoice_verifications(id,quote_id,invoice_ref,supplier_id,payload,created_at,updated_at) VALUES(?,?,?,?,?,?,?)',(rid,quote_id,ref,supplier_id,packed(payload),now,now))
        audit_actor.log_event(conn,'invoice_verification',rid,'CREATE',actor,after={'invoiceRef':ref,'lineCount':len(lines)})
        conn.commit()
    return attach_orders(rid,actor) or payload

def attach_orders(rid,actor):
    """1D81: the delivery order of a trip stands behind the invoice in the same PDF, its number was found there (invoice_pages.match_orders): that
    page is attached by itself. Nobody has looked at it yet: the person opens it and says whether it is the one of this trip."""
    rec=get_record(rid);options={q['id']:q for q in rec.get('quoteFeeOptions') or []}
    todo=[x for x in rec.get('lines') or [] if x.get('doPage') and not x.get('supportDocuments') and _trip_line(x,options.get(x.get('quoteRowId')))]
    done=[]
    for x in todo:
        try:add_invoice_page(rid,x['id'],{'docType':'DO','invoicePage':x['doPage']},actor);done.append(x['id'])
        except Exception as exc:print('Delivery order page not attached:',type(exc).__name__,str(exc)[:120],flush=True)
    if not done:return None
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        rec=json.loads(conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=? FOR UPDATE',(rid,)).fetchone()[0])
        for x in rec['lines']:
            if x['id'] not in done:continue
            kept=[f for f in x.get('flags') or [] if f=='MULTIPLE_EQUIPMENT_REVIEW']
            x['flags']=list(dict.fromkeys(evaluate_fee(x,options.get(x.get('quoteRowId')),rec['lines'])+kept))
        write_parts(conn,rec,rec.get('quoteFeeOptions'))
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),utc(),rid))
        conn.commit()
    return rec

# 1D85 (asked) · the way of an invoice check: the user checks it -> the manager approves it -> the COO approves it, the last step -> Journey.
#   USER_REVIEW, RETURNED_USER   with the user (scanned, or sent back to him)
#   COO_REVIEW                   with the MANAGER (an old name, kept: saved records have it); MANAGER_REVIEW, RETURNED_MANAGER are older still
#   WITH_COO                     the manager approved it, the COO has not yet
#   COO_APPROVED                 approved, its fees can go into Journey. Before 1D85 the manager's approval was the last one: those checks stay approved
# Who approved when: cooApprovedBy/At = the manager (an old name too), finalApprovedBy/At = the COO.
_STAGE_WORD={'USER_REVIEW':'being prepared','MANAGER_REVIEW':'with the manager','COO_REVIEW':'with the manager','WITH_COO':'with the COO','COO_APPROVED':'approved',
             'RETURNED_USER':'returned to the user','RETURNED_MANAGER':'returned to the manager'}
APPROVER_ROLES=('manager','admin')   # 1C36: who decides fees and approves an invoice review (was the COO)
WORKFLOW_STAGES=('USER_REVIEW','MANAGER_REVIEW','COO_REVIEW','WITH_COO','COO_APPROVED','RETURNED_USER','RETURNED_MANAGER')

def _stage(rec):
    return rec.get('workflowStage') or 'USER_REVIEW'

def _can_review(actor):
    import access_control
    return access_control.can_review(actor)

def _reviewer_queue(actor):
    """1C52: approved invoices that nobody reviewed yet wait for the accounts with the Review right (the COO by default).
    One review is enough — once someone reviewed it, it leaves every reviewer's queue. An administrator stands in for
    approvals; reviewing is not in his queue (he can still review an invoice he opens)."""
    return _can_review(actor) and (actor or {}).get('role')!='admin'

def _review_summary(rec):
    import record_review
    return record_review.summary(rec)

def _workflow_actor(actor):
    """The account's part in the review steps. 1C91: the approving step ('manager') belongs to the Approve right —
    Manager accounts unless an administrator took it away, or anyone an administrator gave it to; a manager without
    it prepares, as a user does. Administrators and the COO keep their own parts."""
    a=actor or {}
    role=a.get('role','')
    if role in ('admin','coo') and not (role=='coo' and _can_approve(a)):return role
    if _can_approve(a):return 'manager'
    return 'user' if role=='manager' else role


def _can_approve(actor):
    import access_control
    return access_control.can_approve(actor)


def _final_approver(actor):
    """1D85: the last approval is the COO's (the account's role); an administrator can stand in for him."""
    return (actor or {}).get('role') in ('coo','admin')


def _old_approval(rec):
    """approved by the manager alone, before the COO became the last step (1D85): the COO may still mark such a check as reviewed"""
    return _stage(rec)=='COO_APPROVED' and not rec.get('finalApprovedAt')


def _preparer(actor):
    """1C91: who prepares reviews (scans, explains fees): user and administrator accounts — also when a user was given
    the Approve right — and a manager without the Approve right."""
    return (actor or {}).get('role') in ('user','admin') or _workflow_actor(actor) in ('user','admin')

# V130A: structured reason types chosen by the User in the evidence drawer.
REASON_CATEGORIES=('RATE_REVISED','EXTRA_QUANTITY','EQUIPMENT_CHANGED','ADDITIONAL_SERVICE',
                   'WAITING_DETENTION','TAX_INCLUDED','OCR_ERROR','AWAITING_SUPPLIER','OTHER')

def explain_fee(rid,line_id,data,actor):
    """Simple User explanation without editing verified amount, UOM, route or OCR."""
    if not _preparer(actor):
        raise PermissionError('Only User may explain a fee during the initial review')
    reason=str((data or {}).get('reason') or '').strip()
    if not 10<=len(reason)<=1500:
        raise ValueError('Please enter a specific issue, explanation, or pending evidence request')
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=? FOR UPDATE',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0])
        if _stage(rec) not in ('USER_REVIEW','RETURNED_USER'):
            raise PermissionError('Submitted reviews are locked. Manager must return it for changes')
        line=next((item for item in rec.get('lines',[]) if item.get('id')==line_id),None)
        if not line:raise KeyError('Fee line not found')
        if line.get('status') in ('Confirmed','VerifiedQuotation'):
            raise ValueError('Already approved fee is immutable')
        old=line.get('reason') or ''
        line['reason']=reason;line.pop('reasonAuto',None)
        line['evidencePending']=bool((data or {}).get('evidencePending',False))
        # Older explain forms send no category: keep what the User picked before.
        category=str((data or {}).get('reasonCategory') if 'reasonCategory' in (data or {}) else line.get('reasonCategory') or '').strip().upper()
        if category and category not in REASON_CATEGORIES:
            raise ValueError('Unknown reason category')
        line['reasonCategory']=category
        now=utc();actorname=audit_actor.actor_name(actor)
        rec.setdefault('events',[]).append({'action':'USER_EXPLANATION','lineId':line_id,
             'at':now,'by':actorname,'before':old,'reason':reason,'reasonCategory':category,'evidencePending':line['evidencePending']})
        rec['events']=rec['events'][-400:]
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'USER_EXPLANATION',actor,
             detail={'lineId':line_id,'evidencePending':line['evidencePending'],'reason':reason,'reasonCategory':category})
        conn.commit()
    return rec

def choose_match(rid,line_id,data,actor):
    """1D24 · a person says which fee of the job an invoice fee is ('' = it is not in the quotation).

    Nothing else of the fee changes. The choice is kept by "Match again", is written in the history with the name, and the
    differences (price, quantity, unit, equipment) are worked out anew for every invoice fee of the two quoted fees."""
    chosen=data.get('quoteRowId') if isinstance(data,dict) else None
    if not isinstance(chosen,str) or len(chosen)>120:raise ValueError('Choose a fee of the job, or "Not in the quotation"')
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=? FOR UPDATE',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0]);stage=_stage(rec)
        if stage in ('USER_REVIEW','RETURNED_USER'):
            if not _preparer(actor) and _workflow_actor(actor) not in ('manager','admin'):raise PermissionError('Only the person who prepares the invoice can choose the fee')
        elif stage in ('MANAGER_REVIEW','RETURNED_MANAGER'):
            if _workflow_actor(actor) not in ('manager','admin'):raise PermissionError('Manager review is read-only to User')
        else:raise PermissionError('This invoice is with the manager or approved: return it to the user first, then correct it')
        line=next((x for x in rec.get('lines',[]) if x.get('id')==line_id),None)
        if not line:raise KeyError('Fee line not found')
        if line.get('status') in ('Confirmed','VerifiedQuotation'):raise ValueError('Already approved fee is immutable')
        options=quote_rows(_quote(conn,rec['quoteId']),rec['supplierId']);by_id={q['id']:q for q in options}
        if chosen and chosen not in by_id:raise ValueError('This fee is not in the quotation of the supplier any more. Open the invoice again.')
        before=line.get('quoteRowId') or ''
        if chosen!=before or line.get('matchBasis')!='manual':
            who,now=audit_actor.actor_name(actor),utc()
            name=lambda i:(by_id.get(i) or {}).get('description') or ''
            line.update(quoteRowId=chosen,matchSource='Manual',matchBasis='manual',matchedBy=who,
                        matchConfidence=round(min(match_score(line.get('description'),by_id[chosen].get('matchDescription') or by_id[chosen].get('description')),1),3) if chosen else 0)
            rec['quoteFeeOptions']=options
            for x in rec['lines']:
                if x.get('status') in ('Confirmed','VerifiedQuotation'):continue
                if x is line or (x.get('quoteRowId') and x['quoteRowId'] in (before,chosen)):
                    kept=[f for f in x.get('flags') or [] if f in ('MULTIPLE_EQUIPMENT_REVIEW','PRINTED_INVOICE_NET_MISMATCH')]
                    x['flags']=list(dict.fromkeys(evaluate_fee(x,by_id.get(x.get('quoteRowId')),rec['lines'])+kept))
            write_parts(conn,rec,options)
            rec.setdefault('events',[]).append({'action':'FEE_MATCHED','lineId':line_id,'at':now,'by':who,'before':name(before),'after':name(chosen)})
            rec['events']=rec['events'][-400:]
            conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),now,rid))
            audit_actor.log_event(conn,'invoice_verification',rid,'FEE_MATCHED',actor,detail={'lineId':line_id,'before':name(before),'after':name(chosen)})
        conn.commit()
    return rec

def _billed_before(conn, rec, options):
    """1D21: the other invoice checks of the same job and supplier, and which quoted fees they charge already.

    Every invoice was compared with the quotation alone: the same trips billed a second time under another invoice number
    looked like a clean match. Returns (other invoices, {quoted fee id: {rows, before, now, quoted, over}}); `over` = this
    invoice and the earlier ones together ask for more than was quoted."""
    others,fees,proofs=[],{},{}
    rows=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE quote_id=? AND supplier_id=? AND id<>? ORDER BY created_at LIMIT 60',
                      (str(rec.get('quoteId') or ''),str(rec.get('supplierId') or ''),str(rec.get('id') or ''))).fetchall()
    for (raw,) in rows:
        r=json.loads(raw)
        lines=[x for x in r.get('lines') or [] if isinstance(x,dict)]
        head={'id':r.get('id'),'invoiceRef':r.get('invoiceRef') or '','stage':_stage(r)}
        others.append({**head,'invoiceDate':r.get('invoiceDate') or '','net':round(sum((numeric(x.get('netRM')) or 0) for x in lines),2)})
        for x in lines:
            for f in x.get('supportDocuments') or []:
                if f.get('sha256'):proofs.setdefault(f['sha256'],set()).add(head['invoiceRef'])
            net=numeric(x.get('netRM'))
            if not x.get('quoteRowId') or not net:continue
            one=fees.setdefault(x['quoteRowId'],{}).setdefault(r.get('id'),{**head,'netRM':0.0})
            one['netRM']=round(one['netRM']+net,2)
    billed={}
    totals={q['id']:numeric(q.get('total')) for q in options or []}
    for fee,by in fees.items():
        now=round(sum((numeric(x.get('netRM')) or 0) for x in rec.get('lines') or [] if x.get('quoteRowId')==fee),2)
        before=round(sum(x['netRM'] for x in by.values()),2)
        quoted=totals.get(fee)
        billed[fee]={'rows':list(by.values()),'before':before,'now':now,'quoted':quoted,
                     'over':bool(now>0 and before>0 and quoted is not None and before+now>quoted+0.02)}
    # the same DO / POD file as proof of two invoices: said to the person who decides, it can be right (a separate waiting bill)
    for x in rec.get('lines') or []:
        same=sorted({ref for f in x.get('supportDocuments') or [] for ref in proofs.get(f.get('sha256'),())})
        if same:billed.setdefault('proof:'+str(x.get('id')),same)
    return others,billed

def _same_invoice(conn, rec, state):
    """The fees of this supplier invoice that are in Journey, or came in with an Excel import, as [(record number, fee)].

    1D21: a fee deleted in Manage Fees is not counted any more — it kept the invoice out for good, and no search found it."""
    key=normalized(rec.get('invoiceRef')).replace(' ','')
    if not key:return []
    over,gone=state.get('overrides') or {},state.get('archived') or {}
    same="regexp_replace(upper(coalesce({},'')), '[^A-Z0-9]', '', 'g')=?"
    rows=[(str(i),json.loads(raw)) for i,raw in conn.execute('SELECT id,payload FROM baseline_fees WHERE '+same.format('invoice_ref'),(key,)).fetchall() if str(i) not in over]
    rows+=[(str(k),x) for k,x in over.items()]
    if conn.execute("SELECT to_regclass('land_records')").fetchone()[0]:
        for (raw,) in conn.execute('SELECT payload FROM land_records WHERE active=1 AND '+same.format('invoice_no'),(key,)).fetchall():
            old=json.loads(raw)
            rows.append(('excel:'+str(len(rows)),{'invoiceRef':old.get('invoice_no') or rec['invoiceRef'],'supplier':old.get('supplier'),
                                                  'description':old.get('fee_description'),'netRM':old.get('invoice_rm')}))
    parts={str(p.get('id')) for p in (rec.get('split') or {}).get('parts') or []}      # 1D80: the other jobs of the same invoice are no second time
    return [(k,x) for k,x in rows if k not in gone and isinstance(x,dict) and x.get('basis') not in ('QUOTED','UNVERIFIED') and not (parts and str(x.get('verificationId') or '') in parts) and
            normalized(x.get('invoiceRef')).replace(' ','')==key and (not x.get('supplier') or supplier_name_matches(x['supplier'],rec.get('supplier')))]

def _same_invoice_text(rec, same):
    n,total=len(same),sum(numeric(x.get('netRM')) or 0 for _,x in same)
    where='in the Excel import' if all(k.startswith('excel:') for k,_ in same) else 'in Journey'
    return f"{rec.get('invoiceRef')} is already {where}: {n} fee{'' if n==1 else 's'}, RM {total:,.2f}."

def _in_journey(conn, rec):
    """1D21: said while the invoice is being checked. It came out at the very end — after the reasons, the proof and the approval."""
    if rec.get('journeyPosting') or any(isinstance(x,dict) and x.get('postedId') for x in rec.get('lines') or []):return None
    row=__import__('snapshots').app_state_row(conn)
    same=_same_invoice(conn,rec,json.loads(row[0]) if row else {})
    return {'text':_same_invoice_text(rec,same),'excel':all(k.startswith('excel:') for k,_ in same)} if same else None

def _same_rate(line,quoted):
    n,m=numeric(line.get('quantity')),numeric(quoted.get('qty'));net,total=numeric(line.get('netRM')),numeric(quoted.get('total'))
    return bool(n and m and net and total) and n>0 and m>0 and net>0 and abs(net/n-total/m)<=max(.02,total/m*.0005)

_DOUBT={'EQUIPMENT_MISMATCH','UOM_MISMATCH','OCR_REVIEW_REQUIRED','LOW_CONFIDENCE_QUOTE_MATCH'}
def _rows_are_whole(line,quoted,peers):
    """1D85: several rows of one fee whose amounts together are what was quoted (two forms of RM 350.00 of one clearance of RM 700.00)"""
    rows=[x for x in peers if x.get('quoteRowId')==line.get('quoteRowId')];nets=[numeric(x.get('netRM')) for x in rows]
    return len(rows) if len(rows)>1 and line in rows and not quoted.get('includes') and quoted.get('total') is not None and all(n is not None and n>0 for n in nets) and money_equal(sum(nets),quoted['total']) else 0

def _at_quoted_rate(line,quoted):
    """This row has the quoted rate for its quantity, and a quantity smaller than the quoted one."""
    return _same_rate(line,quoted) and numeric(line.get('quantity'))<numeric(quoted.get('qty')) and not set(line.get('flags') or []) & _DOUBT

def part_price(line,quoted,peers=()):
    """1D85: what was quoted for the quantity of this row: one container of two is held against the price of one container, whatever its
    price is now (it said RM 2,650 less than quoted for the one that was RM 100 cheaper). More rows than were quoted: what was quoted goes
    to the first ones. None: against the whole price, as it is when the quantity was not read for sure (the unit is another one, or the
    amount is nearer to the whole price)."""
    k=_part_of(line,quoted,peers)
    return None if k is None else k[1]

def _part_of(line,quoted,peers=()):
    """(the quoted quantity that is for this row, its price)"""
    if not quoted or quoted.get('includes'):return None
    n,m=numeric(line.get('quantity')),numeric(quoted.get('qty'));net,total=numeric(line.get('netRM')),numeric(quoted.get('total'))
    if _rows_are_whole(line,quoted,peers):return n,round(net,2)
    if not n or not m or not total or net is None or n<=0:return None
    rows=[x for x in peers if x.get('quoteRowId')==line.get('quoteRowId')] or [line]
    if sum(numeric(x.get('quantity')) or 0 for x in rows)>m+.0001:
        if len(rows)<2 or not any(x is line for x in rows) or any(unit_of(x.get('uom'))!=unit_of(quoted.get('uom')) or not numeric(x.get('quantity')) for x in rows):return None
        left=m
        for x in rows:
            k=min(numeric(x.get('quantity')),max(0,left));left-=k
            if x is line:return k,round(total/m*k,2)
    if not n<m:return None
    if _same_rate(line,quoted):return n,round(net,2)
    a,share=unit_of(line.get('uom')),round(total/m*n,2)
    return (n,share) if a==unit_of(quoted.get('uom')) and a not in ('','UNIT') and abs(net-share)<abs(net-total) and abs(net-total)>.02 else None

def part_says(line,quoted,billed=None,peers=()):
    """1D81: a part of the quantity at the quoted rate (one container of two, three trips of ten, two trips on two rows) is no difference
    to explain: what happened is plain, and the system writes it. '' when it is anything else, or when the rows and the other invoices
    together ask for more than was quoted."""
    if not quoted or quoted.get('includes'):return ''
    group=[x for x in peers if x is not line and x.get('quoteRowId')==line.get('quoteRowId')]
    k=_rows_are_whole(line,quoted,peers)
    if k and not (billed or {}).get(line.get('quoteRowId')) and not any(set(x.get('flags') or []) & _DOUBT for x in [line]+group) and not all(_at_quoted_rate(x,quoted) for x in [line]+group):
        return 'The %d rows together are what was quoted.'%k
    if not _at_quoted_rate(line,quoted):return ''
    if not all(_at_quoted_rate(x,quoted) for x in group):
        b=(billed or {}).get(line.get('quoteRowId')) or {};k=_part_of(line,quoted,peers)
        fits=k and k[0]>=numeric(line.get('quantity'))-.0001 and not b.get('over') and not b.get('before')
        return '%s of %s %s, at the quoted rate.'%('{:g}'.format(numeric(line.get('quantity'))),'{:g}'.format(numeric(quoted.get('qty'))),quoted.get('uom') or line.get('uom') or '') if fits else ''
    b=(billed or {}).get(line.get('quoteRowId')) or {};total=numeric(quoted.get('total'))
    here=round(sum(numeric(x.get('netRM')) for x in [line]+group),2)
    if b.get('over') or here+(b.get('before') or 0)>total+.02*(1+len(group)):
        k=_part_of(line,quoted,peers) if group and not b.get('over') and not b.get('before') else None      # one box too many: what was quoted goes to the first ones
        return '%s of %s %s, at the quoted rate.'%('{:g}'.format(numeric(line.get('quantity'))),'{:g}'.format(numeric(quoted.get('qty'))),quoted.get('uom') or line.get('uom') or '') if k and k[0]>=numeric(line.get('quantity'))-.0001 else ''
    f=lambda x:('%.3f'%x).rstrip('0').rstrip('.')
    part=('%s of %s %s'%(f(numeric(line.get('quantity'))),f(numeric(quoted.get('qty'))),quoted.get('uom') or line.get('uom') or '')).strip()
    refs=', '.join(dict.fromkeys(x.get('invoiceRef') for x in b.get('rows') or [] if x.get('invoiceRef')))
    whole=abs(here+(b.get('before') or 0)-total)<=.02*(1+len(group))
    if refs:return ('%s on this invoice, the rest was on %s. Together they are what was quoted.' if whole else '%s on this invoice, another part was on %s. The rest comes later.')%(part,refs)
    if group and whole:return '%s, at the quoted rate. The %d rows together are what was quoted.'%(part,len(group)+1)
    return '%s on this invoice, at the quoted rate. The rest comes on another invoice.'%part

def write_parts(conn,rec,options):
    """The words of part_says on every open fee that has no reason of a person (again after a fee was matched with another one)."""
    lines=rec.get('lines') or []
    open_=[x for x in lines if x.get('status') not in ('Confirmed','VerifiedQuotation') and (x.get('reasonAuto') or not str(x.get('reason') or '').strip())]
    if not open_:return
    try:billed=_billed_before(conn,rec,options)[1]
    except Exception:billed={}
    by={q['id']:q for q in options or []}
    for x in open_:
        said=part_says(x,by.get(x.get('quoteRowId')),billed,lines)
        if said:x.update(reason=said,reasonAuto=True,reasonCategory=x.get('reasonCategory') or '')
        elif x.pop('reasonAuto',None):x['reason']=''

def _user_exception_needed(line, quote):
    """An OCR placeholder UOM must not create a fake staffing task.

    Compare meaningful financial/equipment evidence, not spelling differences.
    Unknown/unsupported service remains a real issue requiring an explanation.
    """
    flags=set(line.get('flags') or [])
    total=numeric(quote.get('total')) if quote else None
    net=numeric(line.get('netRM'))
    if not quote or total is None or net is None:
        return True
    if abs(net-total)>0.02:return True
    if flags & {'EQUIPMENT_MISMATCH','UOM_MISMATCH','SERVICE_EVIDENCE_REQUIRED',
                'OCR_REVIEW_REQUIRED','LOW_CONFIDENCE_QUOTE_MATCH'}:
        return True
    if 'QUANTITY_MISMATCH' in flags and normalized(line.get('uom')) not in ('','UNIT','EACH','EA','PCS','PIECE'):
        return True
    return False

def transition_review(rid, action, data, actor):
    if action not in ('user_complete','manager_submit','return_user','return_manager','coo_finalize','coo_approve','return_coo','coo_review'):
        raise ValueError('Unknown review action')
    role=_workflow_actor(actor)
    if action=='coo_review':
        return coo_review(rid,actor,(data or {}).get('reason') or '')
    # 1D85 (asked): the manager approves (coo_finalize, an old name: he decides every fee) -> the COO approves, the last step
    # (coo_approve), or sends it back with the reason (return_coo). Sent back, by the manager or the COO, it is always with the user
    # again and comes the same way a second time.
    rules={
      'user_complete':(('USER_REVIEW','RETURNED_USER'),('user','manager','admin'),'COO_REVIEW'),
      'manager_submit':(('MANAGER_REVIEW','RETURNED_MANAGER'),('manager','admin'),'COO_REVIEW'),
      'return_user':(('MANAGER_REVIEW','RETURNED_MANAGER','COO_REVIEW'),('manager','admin'),'RETURNED_USER'),
      'return_manager':(('COO_REVIEW','WITH_COO','COO_APPROVED'),('manager','admin'),'RETURNED_USER'),
      'coo_finalize':(('COO_REVIEW',),APPROVER_ROLES,'WITH_COO'),
      'coo_approve':(('WITH_COO',),(),'COO_APPROVED'),
      'return_coo':(('WITH_COO','COO_APPROVED'),(),'RETURNED_USER')}
    stages, roles, next_stage=rules[action]
    if action in ('coo_approve','return_coo'):
        if not _final_approver(actor):raise PermissionError('The last approval is the COO\u2019s')
    elif role not in roles:raise PermissionError('Role not permitted for this review transition')
    reason=str((data or {}).get('reason') or '').strip()
    if action.startswith('return_') and len(reason)<10:
        raise ValueError('Provide a specific return reason (at least 10 characters)')
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=? FOR UPDATE',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0]);current=_stage(rec)
        if current not in stages:raise Moved(MOVED_ON.get(current,'This invoice has moved on meanwhile.')+' The page shows how it stands now.')
        lines=rec.get('lines') or []
        if not lines:raise ValueError('Invoice has no fee lines')
        if action in ('user_complete','manager_submit','coo_finalize','coo_approve'):
            source_check=invoice_net_reconciliation(rec)
            if source_check['status'] in ('MISMATCH','INCOMPLETE'):
                raise ValueError('Printed invoice NET differs from verified fee line totals; correct the scan first')
        if action=='user_complete':
            # AI clean matches need no repetitive checkboxes. Unresolved items
            # must have an honest explanation OR explicit evidence-pending note.
            missing=[]
            quote_doc=_quote(conn,rec['quoteId'])
            quote_options={q['id']:q for q in quote_rows(quote_doc,rec['supplierId'])}
            billed=_billed_before(conn,rec,quote_options.values())[1]
            for i,line in enumerate(lines,1):
                q=quote_options.get(line.get('quoteRowId'))
                said=len(str(line.get('reason') or '').strip())>=10 and not (line.get('reasonAuto') and 'SERVICE_EVIDENCE_REQUIRED' in (line.get('flags') or []))
                if (_user_exception_needed(line,q) or billed.get(line.get('quoteRowId'),{}).get('over')) and not said and line.get('status')!='Flagged':
                    missing.append(str(i)+' '+str(line.get('description') or 'Fee'))
            if missing:raise ValueError('Explain or mark evidence pending for: '+', '.join(missing[:8]))
        if action in ('coo_finalize','coo_approve'):
            quote=_quote(conn,rec['quoteId'])
            current_options={x['id']:x for x in quote_rows(quote,rec['supplierId'])}
            for line in lines:
                if line.get('status')=='VerifiedQuotation' and line.get('quoteRowId'):
                    actual=current_options.get(line['quoteRowId'])
                    if not actual or line.get('approvedQuoteFingerprint')!=quote_fingerprint(actual):
                        raise ValueError('Quotation changed after fee approval; reopen affected fee and review again')
            not_approved=[str(i)+' '+str(x.get('description') or 'Fee') for i,x in enumerate(lines,1)
                     if x.get('status')!='VerifiedQuotation']
            if not_approved:raise ValueError('Review all fee decisions before final approval: '+', '.join(not_approved[:8]))
        now=utc(); who=audit_actor.actor_name(actor)
        if current in ('WITH_COO','COO_APPROVED') and action in ('return_manager','return_coo'):
            if rec.get('journeyPosting') or any(x.get('postedId') for x in lines):
                raise ValueError('Posted invoices require a ledger correction before reopening')
            for line in lines:
                decision={k:line.pop(k,None) for k in ('confirmedAt','confirmedBy','reconciliationStatus',
                         'approvedFlags','approvedQuoteFingerprint','cooOverride')}
                line.setdefault('reviewDecisionHistory',[]).append({**decision,'reopenedAt':now,'reopenedBy':who,'reason':reason})
                line['status']='Pending'
                line['amountVerified']=False
            for k in ('cooApprovedAt','cooApprovedBy','approvedByRole','finalApprovedAt','finalApprovedBy','finalApprovedRole'):rec.pop(k,None)
        rec['workflowStage']=next_stage;rec['workflowVersion']=4
        entry={'action':action.upper(),'from':current,'to':next_stage,'at':now,'by':who,'byId':(actor or {}).get('id'),'reason':reason}
        rec.setdefault('workflowHistory',[]).append(entry)
        rec['workflowHistory']=rec['workflowHistory'][-100:]
        rec.setdefault('events',[]).append(entry)
        if action=='user_complete':rec['userReviewedAt']=now;rec['userReviewedBy']=who
        if action=='manager_submit':rec['managerReviewedAt']=now;rec['managerReviewedBy']=who
        if action=='coo_finalize':rec['cooApprovedAt']=now;rec['cooApprovedBy']=who;rec['approvedByRole']=role
        if action=='coo_approve':rec['finalApprovedAt']=now;rec['finalApprovedBy']=who;rec['finalApprovedRole']='COO' if (actor or {}).get('role')=='coo' else 'Administrator'
        if next_stage=='RETURNED_USER':rec.pop('cooReviewedAt',None);rec.pop('cooReviewedBy',None);rec.pop('cooReviewedRole',None);rec.pop('reviews',None)   # 1C52: the corrected version is reviewed again
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'WORKFLOW_'+action.upper(),actor,
                              detail={'from':current,'to':next_stage,'reason':reason})
        conn.commit()
    return rec

def coo_review(rid, actor, note=''):
    """1C52: anyone with the Review right (not only the COO) marks an invoice the manager approved as reviewed. Nothing else
    changes; several reviewers may each add their review. Since 1D85 only for the checks approved before the COO became the last step."""
    import record_review
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=? FOR UPDATE',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0])
        # 1D85: the COO approves the invoices himself now. The mark is left for those the manager approved alone, before that
        if not _old_approval(rec):raise ValueError('The COO approves this invoice after the manager: it needs no extra review')
        st=_stage(rec)
        try:entry=record_review.add(rec,actor,note,st)
        except record_review.AlreadyReviewed as exc:raise ValueError(str(exc))
        if not rec.get('cooReviewedAt'):   # older screens show the first review
            rec['cooReviewedAt']=entry['at'];rec['cooReviewedBy']=entry['by'];rec['cooReviewedRole']=entry['role']
        log={'action':'COO_REVIEW','from':st,'to':st,'at':entry['at'],'by':entry['by'],'role':entry['role'],'reason':entry['note']}
        rec.setdefault('workflowHistory',[]).append(log);rec['workflowHistory']=rec['workflowHistory'][-100:]
        rec.setdefault('events',[]).append(log)
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),entry['at'],rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'WORKFLOW_REVIEW',actor,detail={'stage':st,'role':entry['role']})
        conn.commit()
    return rec

def rematch_review(rid, actor):
    """Refresh suggestions while retaining approved and manually selected matches."""
    if not _preparer(actor):
        raise PermissionError('Only User/Admin can refresh draft suggestions')
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=?',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0])
        if _stage(rec) not in ('USER_REVIEW','RETURNED_USER'):
            raise ValueError('Only an open User review may be re-matched')
        quote=_quote(conn,rec['quoteId'])
        choices=quote_rows(quote,rec['supplierId'])
        rec['quoteFeeOptions']=choices
        lines=rec['lines']
        eligible=[line for line in lines if line.get('status') not in ('Confirmed','VerifiedQuotation')]
        automatic=[line for line in eligible if (not line.get('quoteRowId') and line.get('matchSource')!='Manual') or line.get('matchSource')=='AI']
        automatic_ids={line['id'] for line in automatic}
        consumed={line['quoteRowId'] for line in lines if line.get('quoteRowId') and line['id'] not in automatic_ids}
        available=[q for q in choices if q['id'] not in consumed]
        proposals=proposed_matches(automatic,available)
        matched=0
        for i,line in enumerate(automatic):
            score,selected=proposals.get(i,(0,None))
            previous=line.get('quoteRowId')
            line['quoteRowId']=selected['id'] if selected else ''
            line['matchSource']='AI' if selected else ''
            inc=line.pop('_includedMatch',False)
            line['matchBasis']='included' if selected and inc else ('amount' if selected and line.pop('_amountMatch',False) else ('name' if selected else ''))
            line['matchConfidence']=min(score,1)
            line['alternatives']=[{'id':q['id'],'description':q['description'],'score':min(sc,1)} for sc,q in ranked_matches(line,available)[:3]]
            matched+=bool(selected and previous!=selected['id'])
        for line in lines:line.pop('_amountMatch',None);line.pop('_includedMatch',None)
        by_id={q['id']:q for q in choices}
        for line in eligible:
            line['flags']=evaluate_fee(line,by_id.get(line.get('quoteRowId')),lines)
        write_parts(conn,rec,choices)
        rechecked=len(eligible)-matched
        now=utc();rec.setdefault('events',[]).append({'action':'AI_REMATCH_SUGGESTIONS','at':now,'by':audit_actor.actor_name(actor),'matched':matched,'rechecked':rechecked})
        rec['events']=rec['events'][-400:]
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'AI_REMATCH_SUGGESTIONS',actor,detail={'matched':matched})
        conn.commit()
    return {'record':rec,'matched':matched,'rechecked':rechecked}

def fee_agrees(line,quote,billed,lines):
    """What the manager may approve together with the others: 'yes' = the same as quoted and nothing open. 'hand' = it would be, but two unlike names
    were put together by hand, so he looks at it himself. '' = something is open. 1D87: the page counts with the same answer"""
    if (billed.get(line.get('quoteRowId')) or {}).get('over'):return ''   # 1D21: billed on another invoice too — decided one by one
    if not quote or numeric(quote.get('total')) is None or numeric(line.get('netRM')) is None:return ''
    part=bool(line.get('reasonAuto') and part_says(line,quote,billed,lines))      # 1D81: one container of two, at the quoted rate
    if abs(quote['total']-numeric(line['netRM']))>.02 and not part:return ''
    if any(k in evaluate_fee(line,quote) and not (part and k in ('PRICE_VARIANCE','QUANTITY_MISMATCH')) for k in ('PRICE_VARIANCE','UNMATCHED_FEE','UOM_MISMATCH','QUANTITY_MISMATCH','EQUIPMENT_MISMATCH','MISSING_QUOTED_AMOUNT','LOW_CONFIDENCE_QUOTE_MATCH','SERVICE_EVIDENCE_REQUIRED','OCR_REVIEW_REQUIRED')):return ''
    return 'hand' if line.get('matchBasis')=='manual' and match_score(line.get('description'),quote.get('matchDescription') or quote.get('description'))<.7 else 'yes'   # 1D24

def confirm_clean_matches(rid, actor):
    """One explicit COO/Admin action for fee rows without substantive exceptions.

    Each individual decision still passes confirm_quote_fee and retains a per-line
    audit record; mismatched fees or transport evidence are never bulk-approved.
    """
    if _workflow_actor(actor) not in APPROVER_ROLES:   # 1C36: the manager decides (was the COO); 1C91: the Approve right
        raise PermissionError('Only the Manager or Admin can confirm quotation reconciliation')
    rec=get_record(rid)
    if _stage(rec)!='COO_REVIEW':
        raise ValueError('Fees can be approved once the user has submitted the invoice to the manager')
    quote_rows_by_id={q['id']:q for q in rec.get('quoteFeeOptions') or []}
    with db.connect(DB,timeout=20) as conn:
        _table(conn)
        billed=_billed_before(conn,rec,quote_rows_by_id.values())[1]
    eligible=[]
    for line in rec.get('lines') or []:
        if line.get('status') in ('VerifiedQuotation','Confirmed'):continue
        if fee_agrees(line,quote_rows_by_id.get(line.get('quoteRowId')),billed,rec.get('lines') or [])!='yes':continue
        eligible.append(line['id'])
    confirmed=0;skipped=[]
    for line_id in eligible:
        try:
            confirm_quote_fee(rid,line_id,{'acknowledge':True},actor)
            confirmed+=1
        except ValueError as exc:skipped.append({'lineId':line_id,'reason':str(exc)})
    return {'record':get_record(rid),'confirmed':confirmed,'skipped':skipped}

def find_existing_review(quote_id,supplier_id,invoice_ref):
    """Read-only duplicate lookup; never overwrites prior verification decisions."""
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE quote_id=? AND supplier_id=? AND lower(invoice_ref)=lower(?) ORDER BY updated_at DESC LIMIT 1',
                         (str(quote_id),str(supplier_id),str(invoice_ref))).fetchone()
    return json.loads(row[0]) if row else None

def records_for_quote(quote_id):
    """1C23: every AI Verification of one quotation (id, invoice no., supplier, stage) — the quotation is finalized when
    the COO has approved all of them. 1D79: not the invoices of a service beside the comparison: they do not say who won the job."""
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        rows=[(t,) for t in payload_cache.payloads(conn,'bm_invoice_verifications','quote_id=?',(str(quote_id),))]
    return [{'id':r.get('id'),'quoteId':r.get('quoteId'),'supplierId':r.get('supplierId'),'invoiceRef':r.get('invoiceRef'),'workflowStage':_stage(r)}
            for (raw,) in rows for r in [json.loads(raw)] if not str(r.get('supplierId') or '').startswith('svc:')]

def invoices_brief(limit=3000):
    """1C66: every invoice review in short (which quotation and supplier, invoice no., stage) — for the Request chain,
    the work order and the delivery."""
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        rows=[json.loads(t) for t in payload_cache.payloads(conn,'bm_invoice_verifications',order='created_at DESC',limit=limit)]
    return [{'id':r.get('id'),'quoteId':r.get('quoteId'),'supplierId':r.get('supplierId'),'invoiceRef':r.get('invoiceRef'),'supplier':r.get('supplier') or '',
             'quotationNumber':r.get('quotationNumber') or '','workflowStage':_stage(r),'createdAt':r.get('createdAt') or '',
             'posted':any(isinstance(l,dict) and l.get('postedId') for l in r.get('lines') or []),
             'invoiceDate':r.get('invoiceDate') or '','net':round(sum((numeric(l.get('netRM')) or 0) for l in r.get('lines') or [] if isinstance(l,dict)),2)} for r in rows]

def list_records():
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        rows=[(t,) for t in payload_cache.payloads(conn,'bm_invoice_verifications',order='created_at DESC',limit=200)]
    return [{'id':r['id'],'quoteId':r.get('quoteId'),'supplierId':r.get('supplierId'),'invoiceRef':r['invoiceRef'],'quotationNumber':r['quotationNumber'],'supplier':r['supplier'],
             'project':r['project'],'invoiceDate':r.get('invoiceDate') or '','createdAt':r.get('createdAt') or '','workflowStage':_stage(r),'lines':len(r['lines']),'confirmed':sum(x['status'] in ('Confirmed','VerifiedQuotation') for x in r['lines'])} for (raw,) in rows for r in [json.loads(raw)]]

def get_record(rid):
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=?',(rid,)).fetchone()
    if not row:raise KeyError('Verification not found')
    return json.loads(row[0])


def journey_codes():
    with db.connect(DB,timeout=15) as conn:
        allowed,_,_=_known_codes(conn)
        return allowed

def journey_suggestions(rid):
    """1D29: the service each fee of this invoice is suggested to go to, with the job and the fees filed before in view (read only)."""
    import journey_suggest
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=?',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0])
        allowed,state,_=_known_codes(conn)
        try:meta=(_quote(conn,rec.get('quoteId')) or {}).get('meta') or {}
        except (KeyError,ValueError):meta={}
        over,gone=state.get('overrides') or {},state.get('archived') or {}
        past=[json.loads(raw) for i,raw in conn.execute('SELECT id,payload FROM baseline_fees') if str(i) not in over and str(i) not in gone]
        past+=[x for k,x in over.items() if str(k) not in gone and isinstance(x,dict)]
    meta={'direction':quotation_board.direction(meta),'origin':meta.get('origin') or rec.get('origin') or '','destination':meta.get('destination') or rec.get('dest') or ''}
    past=[x for x in past if str(x.get('basis') or '').upper()!='QUOTED']
    return journey_suggest.suggest(rec,meta,past,allowed)

def _known_codes(conn):
    try:import cloud_store;cloud_store.ensure_data(ROOT/'data'/'Audited_Fee_Data.json',ROOT)   # 1C46: fetched when used on a cloud server
    except Exception:pass
    # 1D21: the standard list the page offers is always known — on a system without past fees every saved fee was refused
    allowed=dict(__import__('fee_codes').NAMES)
    allowed.update({x['code']:x.get('service','') for x in json.loads((ROOT/'data'/'Audited_Fee_Data.json').read_text(encoding='utf8')) if x.get('code')})
    row=__import__('snapshots').app_state_row(conn)
    state=json.loads(row[0]) if row else {'version':2,'overrides':{},'archived':{},'history':[]}
    tax=state.get('taxonomy') or {}
    for code,name in (tax.get('services') or {}).items():
        if CODE_PATTERN.fullmatch(code) and isinstance(name,str) and name.strip():allowed[code]=name
    return allowed,state,row

def _support_line(conn,rid,line_id):
    row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=?',(rid,)).fetchone()
    if not row:raise KeyError('Verification not found')
    rec=json.loads(row[0]);line=next((v for v in rec['lines'] if v['id']==line_id),None)
    if not line:raise KeyError('Fee line not found')
    return rec,line

def add_support(rid,line_id,data,actor):
    """Attach immutable scanned supporting bytes to a specific fee in shared PostgreSQL.

    Do not treat upload as proof of service: authorized reviewer must inspect it.
    """
    if not isinstance(data,dict):raise ValueError('Invalid supporting document')
    doc_type=str(data.get('docType') or '').upper()
    if doc_type not in SUPPORT_TYPES:raise ValueError('Choose a valid evidence type')
    filename=clean(data.get('filename'),120)
    if not filename or '/' in filename or '\\' in filename or filename.startswith('.'):
        raise ValueError('Invalid evidence filename')
    ext=Path(filename).suffix.lower()
    if ext not in ('.pdf','.png','.jpg','.jpeg'):raise ValueError('Upload PDF, PNG or JPEG evidence only')
    raw=data.get('contentBase64')
    if not isinstance(raw,str) or len(raw)>12*1024*1024:raise ValueError('Evidence exceeds upload limit')
    try:blob=base64.b64decode(raw,validate=True)
    except (ValueError,binascii.Error):raise ValueError('Invalid evidence encoding')
    if not 16<=len(blob)<=MAX_SUPPORT_BYTES:raise ValueError('Evidence must be under 8 MB')
    valid=blob.startswith(b'%PDF-') if ext=='.pdf' else (blob.startswith(b'\x89PNG\r\n\x1a\n') if ext=='.png' else blob.startswith(b'\xff\xd8\xff'))
    if not valid:raise ValueError('Evidence content does not match its file type')
    digest=hashlib.sha256(blob).hexdigest();now=utc();sid=str(uuid.uuid4())
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        rec,line=_support_line(conn,rid,line_id)
        role=_workflow_actor(actor);stage=_stage(rec)
        if stage in ('COO_REVIEW','WITH_COO','COO_APPROVED') or (stage in ('MANAGER_REVIEW','RETURNED_MANAGER') and role not in ('manager','admin')):
            raise PermissionError('Return this invoice to the responsible reviewer before adding evidence')
        if line['status']=='Confirmed':raise ValueError('Confirmed fee evidence cannot be changed')
        same=next((d for d in line.get('supportDocuments') or [] if d.get('sha256')==digest),None)
        if same:return {'record':rec,'evidenceId':same['id']}   # 1D21: the same document sent again (the answer of the first was lost, or chosen twice) is attached once
        if len(line.get('supportDocuments') or [])>=12:raise ValueError('Maximum 12 evidence documents per fee')
        import cloud_store;cloud_store.save_blob(conn,digest,blob,now)
        conn.execute('INSERT INTO bm_verification_support(id,verification_id,fee_line_id,doc_type,filename,sha256,size_bytes,uploaded_at,uploaded_by) VALUES(?,?,?,?,?,?,?,?,?)',
                     (sid,rid,line_id,doc_type,filename,digest,len(blob),now,audit_actor.actor_name(actor)))
        line.setdefault('supportDocuments',[]).append({'id':sid,'docType':doc_type,'filename':filename,'sha256':digest,'sizeBytes':len(blob),'uploadedAt':now})
        line['evidenceVerified']=False
        rec['events'].append({'action':'SUPPORT_ADDED','lineId':line_id,'evidenceId':sid,'at':now,'by':audit_actor.actor_name(actor)})
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'SUPPORT_ADDED',actor,detail={'lineId':line_id,'evidenceId':sid,'sha256':digest})
        conn.commit()
    return {'record':rec,'evidenceId':sid}

@functools.lru_cache(maxsize=400)
def _pdf_pages(path):
    """how many pages the invoice PDF has (the file is named by its content: it never changes); None = it cannot be told"""
    try:
        import fitz,pdf_turn
        with (contextlib.nullcontext() if pdf_turn.TURN.mine() else pdf_turn.TURN),fitz.open(path) as doc:return doc.page_count
    except Exception:return None

def add_invoice_page(rid,line_id,data,actor):
    """1D80: the delivery order often stands in the same PDF, behind the invoice. That page alone becomes the proof of the trip —
    it had to be printed or saved as a file of its own first."""
    page=data.get('invoicePage')
    if isinstance(page,bool) or not isinstance(page,int) or page<1:raise ValueError('Type the number of the page, e.g. 3')
    with db.connect(DB,timeout=15) as conn:
        _table(conn);rec,_=_support_line(conn,rid,line_id)
    if not isinstance(rec.get('pdfDocumentId'),int):raise ValueError('The PDF of this invoice is not kept here. Choose the file instead')
    import fitz,pdf_turn
    from invoice_pdf_library import document
    name,path=document(ROOT,rec['pdfDocumentId'])
    with (contextlib.nullcontext() if pdf_turn.TURN.mine() else pdf_turn.TURN),fitz.open(str(path)) as doc:
        if page>doc.page_count:raise ValueError('The PDF of this invoice has %d page%s'%(doc.page_count,'' if doc.page_count==1 else 's'))
        one=fitz.open();one.insert_pdf(doc,from_page=page-1,to_page=page-1)
        try:blob=one.tobytes(garbage=3,deflate=True,no_new_id=True)
        except TypeError:blob=one.tobytes(garbage=3,deflate=True)
        one.close()
    stem=re.sub(r'[^\w .()-]+',' ',Path(name).stem).strip(' .')[:80] or 'Invoice'
    return add_support(rid,line_id,{**data,'filename':'%s page %d.pdf'%(stem,page),'contentBase64':base64.b64encode(blob).decode('ascii')},actor)

def support_file(rid,line_id,support_id):
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        rec,line=_support_line(conn,rid,line_id)
        evidence=next((d for d in line.get('supportDocuments',[]) if d['id']==support_id),None)
        if not evidence:raise KeyError('Evidence not found')
        import cloud_store;blob=cloud_store.load_blob(conn,evidence['sha256'])
    if blob is None:raise ValueError('Supporting document is missing from shared storage')
    if hashlib.sha256(blob).hexdigest()!=evidence['sha256']:raise ValueError('Supporting evidence integrity check failed')
    return evidence['filename'],blob

def invoice_net_reconciliation(record, override=None):
    """Compare all extracted fee NET amounts to a printed invoice NET total.

    Only evaluates when the source states a numeric NET. Incomplete/ambiguous
    source totals are not silently declared verified.
    """
    printed=numeric((record.get('sourceSummary') or {}).get('netRM'))
    if printed is None:
        return {'status':'NO_PRINTED_NET', 'printedNet':None,'calculatedNet':None}
    amounts=[]
    for row in record.get('lines') or []:
        check=override if override and row.get('id')==override.get('id') else row
        value=numeric(check.get('netRM'))
        if value is None:
            return {'status':'INCOMPLETE', 'printedNet':printed,'calculatedNet':None}
        amounts.append(value)
    calculated=round(sum(amounts),2)
    return {'status':'MATCH' if abs(calculated-printed)<=0.03 else 'MISMATCH',
            'printedNet':printed,'calculatedNet':calculated,
            'difference':round(calculated-printed,2)}


def quote_fingerprint(quote_row):
    if quote_row is None:return None
    canonical={k:quote_row.get(k) for k in
        ('id','description','tonnage','container','lengthFt','uom','rate','qty','total')}
    return hashlib.sha256(packed(canonical).encode('utf-8')).hexdigest()


def reopen_quote_fee(rid, line_id, data, actor):
    """Reopen a quote-only decision, preserving the previous sign-off in audit."""
    if _workflow_actor(actor) not in APPROVER_ROLES:   # 1C36: the manager decides (was the COO); 1C91: the Approve right
        raise PermissionError('Only the Manager or Admin can reopen a confirmed reconciliation')
    reason=str((data or {}).get('reason') or '').strip()
    if not 10<=len(reason)<=1000:
        raise ValueError('Provide a reason for reopening (10–1000 characters)')
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        rec,line=_support_line(conn,rid,line_id)
        if _stage(rec)!='COO_REVIEW':
            raise ValueError('Fees can be reopened only while the invoice is with the manager')
        if line.get('status')!='VerifiedQuotation':
            raise ValueError('Only quotation-only reconciliations can be reopened')
        now=utc()
        line.setdefault('reviewDecisionHistory',[]).append({
            'status':line.get('reconciliationStatus'),
            'confirmedBy':line.get('confirmedBy'),
            'confirmedAt':line.get('confirmedAt'),
            'approvedQuoteFingerprint':line.get('approvedQuoteFingerprint'),
            'reopenedBy':audit_actor.actor_name(actor), 'reopenedAt':now, 'reason':reason})
        line['reviewDecisionHistory']=line['reviewDecisionHistory'][-25:]
        line['status']='Pending';line['reconciliationStatus']='';line['approvedQuoteFingerprint']=None
        line['confirmedBy']=None;line['confirmedAt']=None;line['amountVerified']=False
        line['reason']=reason
        rec.setdefault('events',[]).append({'action':'REOPEN_RECONCILIATION',
            'lineId':line_id,'reason':reason,'at':now,'by':audit_actor.actor_name(actor)})
        rec['events']=rec['events'][-400:]
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',
            (packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'REOPEN_RECONCILIATION',actor,
                              detail={'lineId':line_id,'reason':reason})
        conn.commit()
    return rec


_HARD_BLOCKERS=('Quotation fee no longer exists for this supplier','Verify invoice NET and positive quantity before confirmation','Correct or confirm fee description first','Invoice printed NET does not reconcile with all fee rows')
_TRIP_WORDS={'HAULAGE','TRANSPORT','TRANSPORTATION','TRUCK','LORRY','WAITING','UNSTUFFING'}

def _transport_fee(description):
    return bool(tokens(description) & _TRIP_WORDS) or _fee_family(description)=='INLAND_TRANSPORT'

_BESIDE_THE_TRIP=re.compile(r'\b(?:EXTRA|ADDITIONAL|WAITING|OVER\s*-?NIGHT|DETENTION|DEMURRAGE|TOLL|SURCHARGE|FUEL|PERMIT|ESCORT|(?:UN)?LOADING|(?:UN)?STUFFING|LABOU?R|DROP|PICK|STAND\s*-?BY|CANCEL\w*)\b',re.I)

def _way_only(line):
    """The fee is written as a way and nothing else: "Subang to Melaka"."""
    d=str(line.get('description') or '')
    if _BESIDE_THE_TRIP.search(d):return False
    if _transport_fee(d) or _fee_family(d):return line.get('tripDetails') is True
    route=understand(d,'')['route']
    return bool(route.get('origin') and route.get('destination')) or bool(re.fullmatch(r"\s*[A-Za-z][A-Za-z .,'()&/-]{1,40}\s+(?:to|ke)\s+[A-Za-z][A-Za-z .,'()&/-]{1,40}\s*",d,re.I))

def _trip_line(line,quoted=None):
    """1D80: a haulier writes only the way ("Subang to Penang", the D/O and the lorry beside it): no word says transport, and the fee could be
    approved without the delivery order. The fee of the job it is compared with says what it is."""
    return _transport_fee(line.get('description')) or line.get('tripDetails') is True or bool(quoted and not quoted.get('group') and _transport_fee(quoted.get('description')))


_REDUCTION=re.compile(r'\b(?:discount|disc|diskaun|rebate|rounding|round(?:ed)?\s+(?:off|down|adj\w*)|waive[dr]?|less|deduct\w*|credit|adjustment|pelarasan)\b',re.I)

def is_reduction(line):
    """1D69: a row that lowers the invoice (a discount, a rebate, rounding): a negative amount is right there."""
    net=numeric(line.get('netRM'))
    return net is not None and net<0 and bool(_REDUCTION.search(str(line.get('description') or '')))


def after_reductions(lines):
    """1D69: Journey keeps what each fee cost, never a negative fee: the discount is taken off the largest fees.
    [(line, net, what was taken off)] for the fees that go to Journey; None when the invoice comes to less than nothing."""
    less=round(-sum(numeric(x.get('netRM')) or 0 for x in lines if is_reduction(x)),2)
    keep=[[x,numeric(x.get('netRM')) or 0,0.0] for x in lines if not is_reduction(x)]
    for row in sorted(keep,key=lambda k:-k[1]):
        if less<=0:break
        part=round(min(less,max(0,row[1])),2)
        row[1]=round(row[1]-part,2);row[2]=part;less=round(less-part,2)
    return None if less>.005 or not keep else [tuple(k) for k in keep]


def _confirm_blockers(rec,line,options,summary=None,billed=None):
    """Every rule that stops a COO fee approval, in the order they are enforced.
    Shared by confirm_quote_fee (enforcement) and annotate_blockers (shown to reviewers early)."""
    out=[]
    selected=next((x for x in options if x['id']==line.get('quoteRowId')),None)
    if line.get('quoteRowId') and selected is None:
        out.append('Quotation fee no longer exists for this supplier')
    net=numeric(line.get('netRM'));qty=numeric(line.get('quantity'))
    if net is None or (net<0 and not is_reduction(line)) or qty is None or qty<=0:
        out.append('Verify invoice NET and positive quantity before confirmation')
    if not line.get('description') or not str(line['description']).strip():
        out.append('Correct or confirm fee description first')
    # Original OCR corrections must retain their reason.
    elif _ocr_human_corrected(line) and len(str(line.get('ocrCorrectionReason') or '').strip())<10:
        out.append('Explain OCR description correction')
    summary=summary or invoice_net_reconciliation(rec)
    if summary['status'] in ('MISMATCH','INCOMPLETE'):
        out.append('Invoice printed NET does not reconcile with all fee rows')
    flags=evaluate_fee(line,selected,rec.get('lines'))
    critical=[x for x in flags if x in ('UNMATCHED_FEE','PRICE_VARIANCE','UOM_MISMATCH','QUANTITY_MISMATCH',
        'EQUIPMENT_MISMATCH','MISSING_QUOTED_AMOUNT','LOW_CONFIDENCE_QUOTE_MATCH',
        'SERVICE_EVIDENCE_REQUIRED','OCR_REVIEW_REQUIRED')]
    reason=str(line.get('reason') or '').strip()
    if critical and len(reason)<10:
        out.append('Explain exceptions or flag the fee for more evidence')
    if (billed or {}).get(line.get('quoteRowId'),{}).get('over') and len(reason)<10:
        out.append('Explain why this fee is billed again')
    if _trip_line(line,selected):
        evidence=line.get('supportDocuments') or []
        if not any(x.get('docType') in ('DO','GATE_PASS','TRIP_RECORD','POD') for x in evidence):
            out.append('Transport charge requires an attached DO, Gate Pass, Trip Record or POD')
        elif not line.get('evidenceVerified'):
            out.append('Reviewer must inspect the uploaded transport evidence')
    if not line.get('quoteRowId') and len(reason)<10 and 'Explain exceptions or flag the fee for more evidence' not in out:
        out.append('Unquoted fee requires an explicit explanation')
    return out

def annotate_blockers(rec):
    """Adds line['approvalBlockers'] (response only, never stored) so User / Manager / COO
    see in advance exactly what would stop the COO approval of each fee."""
    if not isinstance(rec,dict) or not isinstance(rec.get('lines'),list):return rec
    try:
        with db.connect(DB,timeout=20) as conn:
            quote=_quote(conn,rec.get('quoteId'))
            options=quote_rows(quote,rec.get('supplierId'))
            rec['otherInvoices'],billed=_billed_before(conn,rec,options)
            try:rec['jobNet']=agreed_net(quote,rec.get('supplierId'))
            except Exception:rec['jobNet']=None
            if rec.get('split'):
                try:rec['splitNow']=__import__('invoice_parts').stages(conn,rec)
                except Exception:rec['splitNow']={}
            rec['serviceId']=next((x['also'] for x in quote.get('suppliers') or [] if x.get('id')==rec.get('supplierId') and x.get('also')),'')
            try:rec['inJourney']=_in_journey(conn,rec)
            except Exception:rec['inJourney']=None
        summary=invoice_net_reconciliation(rec)
    except Exception:
        return rec
    priced={q['id']:q for q in options}
    try:maybe=maybe_same(rec['lines'],options) if _stage(rec) in ('USER_REVIEW','RETURNED_USER') else {}
    except Exception:maybe={}
    for i,line in enumerate(rec['lines']):
        if not isinstance(line,dict):continue
        if i in maybe and line.get('matchBasis')!='manual':line['maybe']={'id':maybe[i]['id'],'description':maybe[i].get('description') or ''}
        else:line.pop('maybe',None)
        q=priced.get(line.get('quoteRowId'));part=_part_of(line,q,rec['lines'])
        if part is None:line.pop('quotedPart',None)
        else:
            f=lambda x:('%.3f'%x).rstrip('0').rstrip('.')   # noqa: E731
            n,share=part;whole=_rows_are_whole(line,q,rec['lines']);m=numeric(q.get('qty'))
            say='one of %d rows, together what was quoted'%whole if whole and not (n and m and n<m) else ('the %s %s quoted are on the other row%s'%(f(m),q.get('uom') or '','s' if sum(1 for x in rec['lines'] if x.get('quoteRowId')==q['id'])>2 else '')).replace('  ',' ') if not n else ('%s of %s %s'%(f(n),f(m),q.get('uom') or line.get('uom') or '')).strip()
            line['quotedPart']={'total':share,'say':say,'same':money_equal(share,line.get('netRM'))}
        if billed.get(line.get('quoteRowId')):line['billedBefore']=billed[line['quoteRowId']]
        if billed.get('proof:'+str(line.get('id'))):line['proofAlsoOn']=billed['proof:'+str(line.get('id'))]
        try:line['approvalBlockers']=[] if line.get('status') in ('Confirmed','VerifiedQuotation') else _confirm_blockers(rec,line,options,summary,billed)
        except Exception:line['approvalBlockers']=[]
        line.pop('agrees',None)
        try:how='' if line.get('status') in ('Confirmed','VerifiedQuotation') else fee_agrees(line,q,billed,rec['lines'])
        except Exception:how=''
        line['agrees']=how
    return rec

def confirm_quote_fee(rid, line_id, data, actor):
    """COO/Admin fee-level reconciliation decision. NEVER posts ACTUAL to Journey.

    The previously used confirm-and-post endpoint is disabled at the HTTP layer.
    Approval is stored only in bm_invoice_verifications with an audit event.
    """
    if _workflow_actor(actor) not in APPROVER_ROLES:   # 1C36: the manager decides (was the COO); 1C91: the Approve right
        raise PermissionError('Only the Manager or Admin can confirm reconciliation')
    if not isinstance(data,dict) or data.get('acknowledge') is not True:
        raise ValueError('Review PDF, amount, quotation comparison and exceptions before confirming')
    with db.connect(DB, timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        rec,line=_support_line(conn,rid,line_id)
        if _stage(rec)!='COO_REVIEW':
            raise ValueError('Fees can be approved once the user has submitted the invoice to the manager')
        if line.get('status') in ('Confirmed','VerifiedQuotation'):
            raise ValueError('Fee already confirmed; cannot approve twice')
        q=_quote(conn,rec['quoteId'])
        options=quote_rows(q,rec['supplierId'])
        selected=next((x for x in options if x['id']==line.get('quoteRowId')),None)
        billed=_billed_before(conn,rec,options)[1]
        blockers=_confirm_blockers(rec,line,options,None,billed)
        override_note=str(data.get('overrideNote') or '').strip()
        if blockers and data.get('override') is True:
            # V132D: the COO may accept the User's explanation / proof and approve anyway, with a written
            # note. Facts that make the approval meaningless (no amount, no description, quote deleted,
            # invoice rows not adding up to the printed NET) can never be overridden.
            hard=[b for b in blockers if b in _HARD_BLOCKERS]
            if hard:raise ValueError(hard[0])
            if len(override_note)<10:raise ValueError('Write why you approve despite the open point (at least 10 characters)')
            line['cooOverride']={'note':override_note[:500],'blockers':blockers,'at':utc(),'by':audit_actor.actor_name(actor)}
            if any('transport evidence' in b or 'Transport charge requires' in b for b in blockers):
                line['evidenceVerified']=True;line['evidenceVerifiedBy']=audit_actor.actor_name(actor)
            if not str(line.get('reason') or '').strip():line['reason']='Approver: '+override_note[:480]
            if any('OCR description' in b for b in blockers) and len(str(line.get('ocrCorrectionReason') or '').strip())<10:
                line['ocrCorrectionReason']='Approver accepted: '+override_note[:480]
            blockers=[]
        if blockers:
            raise ValueError(blockers[0])
        net=numeric(line.get('netRM'))
        flags=evaluate_fee(line,selected,rec.get('lines'))
        critical=[x for x in flags if x in ('UNMATCHED_FEE','PRICE_VARIANCE','UOM_MISMATCH','QUANTITY_MISMATCH',
            'EQUIPMENT_MISMATCH','MISSING_QUOTED_AMOUNT','LOW_CONFIDENCE_QUOTE_MATCH',
            'SERVICE_EVIDENCE_REQUIRED','OCR_REVIEW_REQUIRED')]
        again=billed.get(line.get('quoteRowId')) or {}
        if again.get('over'):   # 1D21: kept with the approval — which invoices charged this fee before
            line['billedAgain']={'on':[x['invoiceRef'] for x in again['rows']],'before':again['before'],'quoted':again['quoted']}
            critical=critical+['BILLED_BEFORE']
        now=utc()
        line['amountVerified']=True
        line['status']='VerifiedQuotation'
        # V130A: "variance" means a commercial difference only. OCR / match-confidence /
        # proof notes are approved "with notes" so the COO is not told a price differs when it does not.
        commercial={'UNMATCHED_FEE','PRICE_VARIANCE','UOM_MISMATCH','QUANTITY_MISMATCH','EQUIPMENT_MISMATCH','MISSING_QUOTED_AMOUNT'}
        line['reconciliationStatus']='CONFIRMED_WITH_VARIANCE' if set(critical)&commercial else 'CONFIRMED_WITH_NOTES' if critical else 'CONFIRMED_MATCHED'
        line['approvedFlags']=critical
        line['confirmedAt']=now
        line['confirmedBy']=audit_actor.actor_name(actor)
        line['postedId']=None
        line['journeyPosted']=False
        # Protect green quotation ticks from becoming stale if its rate, qty,
        # UOM, description or equipment is edited after reconciliation.
        line['approvedQuoteFingerprint']=quote_fingerprint(selected) if selected else None
        line['flags']=flags
        rec.setdefault('events',[]).append({'action':'CONFIRM_RECONCILIATION_ONLY','lineId':line_id,'cooOverride':line.get('cooOverride'),
            'quoteRowId':line.get('quoteRowId'), 'netRM':net,'flags':critical,'at':now,
            'by':audit_actor.actor_name(actor),'journeyPosted':False})
        rec['events']=rec['events'][-400:]
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',
                     (packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'CONFIRM_RECONCILIATION_ONLY',actor,
            detail={'lineId':line_id,'quoteRowId':line.get('quoteRowId'),'netRM':net,'journeyPosted':False})
        conn.commit()
    return rec


def quotation_reconciliation_summary(quote_id):
    """Supplier-specific fee checks for the Quotation worksheet; no ACTUAL changes."""
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        rows=[(t,) for t in payload_cache.payloads(conn,'bm_invoice_verifications','quote_id=?',(quote_id,),'updated_at DESC,id')]
        quote=_quote(conn,quote_id)
    result=[]
    reviews=[]
    # Read current quotation snapshot so an edited quoted amount cannot keep
    # displaying an outdated green confirmation tick.
    current_rows={}
    for supplier in quote.get('suppliers') or []:
        for q in quote_rows(quote,supplier.get('id')):
            current_rows[(supplier.get('id'),q['id'])]=quote_fingerprint(q)
    for (raw,) in rows:
        rec=json.loads(raw)
        reviews.append({'id':rec['id'],'supplierId':rec.get('supplierId'),'supplier':rec.get('supplier'),
                        'invoiceRef':rec.get('invoiceRef'),'stage':_stage(rec),'journeyPosting':rec.get('journeyPosting'),
                        'net':round(sum((numeric(x.get('netRM')) or 0) for x in rec.get('lines') or [] if isinstance(x,dict)),2)})
        for line in rec.get('lines',[]):
            if line.get('status') not in ('VerifiedQuotation','Flagged') and not line.get('quoteRowId'):continue
            status=line.get('status') or 'Pending'
            if status=='VerifiedQuotation' and line.get('quoteRowId'):
                key=(rec.get('supplierId'),line.get('quoteRowId'))
                saved=line.get('approvedQuoteFingerprint')
                # Legacy approvals without a snapshot cannot be certified as current.
                if not saved or saved!=current_rows.get(key):status='STALE_REVIEW'
            result.append({'quoteRowId':whole_parts.base(line.get('quoteRowId')), 'supplierId':rec.get('supplierId'),
                'status':status,'workflowStage':_stage(rec),'reconciliationStatus':line.get('reconciliationStatus') or '',
                'invoiceRef':rec.get('invoiceRef'), 'invoiceFee':line.get('description'),
                'netRM':line.get('netRM'),'reason':line.get('reason') or '',
                'confirmedAt':line.get('confirmedAt'),'reviewId':rec.get('id'),
                'reviewLineId':line.get('id')})
    return {'lines':result,'reviews':reviews,'together':_together(quote,reviews)}

def _together(quote,reviews):
    """1D79: what each supplier of an approved job sent invoices for, against what was agreed with him (before SST)."""
    if quotation_board.current_status(quote) not in ('Finalized','Manager Approved'):return []
    won,out=quote.get('selectedSupplierId'),[]
    for sup in quote.get('suppliers') or []:
        mine=[r for r in reviews if r.get('supplierId')==sup.get('id')]
        if not mine or not (sup.get('id')==won or sup.get('service')):continue
        agreed,net=agreed_net(quote,sup['id']),round(sum(r['net'] for r in mine),2)
        out.append({'supplierId':sup['id'],'supplier':sup.get('name') or '','n':len(mine),'invoiced':net,'agreed':agreed,
                    'more':None if agreed is None else round(net-agreed,2)})
    return out

def suppliers_for_invoice(quote_id):
    """1D79: who can send an invoice for a job: the suppliers compared, and who does a service beside the comparison."""
    with db.connect(DB,timeout=15) as conn:
        quote=_quote(conn,quote_id)
    return [{'id':x['id'],'name':x.get('name') or '',**({'service':True,'what':x.get('what') or ''} if x.get('service') else {})} for x in quote.get('suppliers') or [] if x.get('id')]

def flag_line(rid,line_id,data,actor):
    """COO/Admin can hold a bad OCR fee without requiring a plausible amount or route.

    Flagging NEVER posts ACTUAL and is safe even when OCR returned empty NET.
    """
    if _workflow_actor(actor) not in APPROVER_ROLES:   # 1C36: the manager decides (was the COO); 1C91: the Approve right
        raise PermissionError('Manager or Admin only')
    reason=str((data or {}).get('reason') or '').strip()
    if len(reason)<10 or len(reason)>1500:
        raise ValueError('Provide a concrete flag reason (10–1500 characters)')
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=?',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0]);line=next((x for x in rec.get('lines',[]) if x.get('id')==line_id),None)
        if _stage(rec)!='COO_REVIEW':raise ValueError('An explanation can be asked only while the invoice is with the manager')
        if not line:raise KeyError('Fee not found')
        if line.get('status') in ('Confirmed','VerifiedQuotation'):
            raise ValueError('Confirmed ACTUAL cannot be flagged; follow a reversal and re-review procedure')
        line['status']='Flagged';line['reason']=reason
        now=utc();rec.setdefault('events',[]).append({'action':'FLAG_FOR_REVIEW','lineId':line_id,'reason':reason,'at':now,'by':audit_actor.actor_name(actor)})
        rec['events']=rec['events'][-400:]
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'FLAG_FOR_REVIEW',actor,detail={'lineId':line_id,'reason':reason})
        conn.commit()
    return rec

def update_line(rid,line_id,data,actor):
    if not isinstance(data,dict):raise ValueError('Invalid line update')
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=?',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0]);line=next((v for v in rec['lines'] if v['id']==line_id),None)
        stage=_stage(rec);role=_workflow_actor(actor)
        if stage in ('COO_REVIEW','WITH_COO','COO_APPROVED'):
            raise PermissionError('This invoice is with the manager or approved: return it to the user first, then correct it')
        if stage in ('MANAGER_REVIEW','RETURNED_MANAGER') and role not in ('manager','admin'):
            raise PermissionError('Manager review is read-only to User')
        if not line:raise KeyError('Fee line not found')
        if line['status'] in ('Confirmed','VerifiedQuotation'):raise ValueError('Confirmed reconciliation is immutable. Open a new review revision.')
        quotation=_quote(conn,rec['quoteId']);qrows=quote_rows(quotation,rec['supplierId'])
        q=next((r for r in qrows if r['id']==data.get('quoteRowId',line.get('quoteRowId'))),None)
        fields=('description','netRM','quantity','uom','code','tonnage','container','lengthFt','quoteRowId','reason','ocrCorrectionReason','classificationVerified','amountVerified','serviceEvidence','origin','dest','routeVerified','equipmentVerified','evidenceVerified','shipmentWeightKg','shipmentVolumeM3','shipmentMeasurementsVerified')
        if line.get('tripDetails'):
            fields+=('deliveryOrderRefs','vehicleRegistration','vehicleMarker','serviceDate')
            data=dict(data)
            for key, limit in (('deliveryOrderRefs',160),('vehicleRegistration',80),('vehicleMarker',80)):
                if key in data:data[key]=clean(data[key],limit)
            if 'serviceDate' in data:
                data['serviceDate']=_invoice_header_date(data['serviceDate'],'Trip service date')
        route_fields=('origin','dest')
        equip_fields=('description','tonnage','container','lengthFt','quantity','uom')
        money_fields=('netRM','code','quoteRowId')
        measurement_fields=('shipmentWeightKg','shipmentVolumeM3')
        def changed(names):
            for k in names:
                if k not in data:continue
                before,after=line.get(k),data[k]
                if k in ('netRM','quantity'):
                    if numeric(before) is not None and numeric(after) is not None and abs(numeric(before)-numeric(after))<0.000001:
                        continue
                if str(before if before is not None else '').strip()!=str(after if after is not None else '').strip():
                    return True
            return False
        description_changed=changed(('description',))
        code_changed=changed(('code',))
        route_changed=changed(route_fields)
        equipment_changed=changed(equip_fields)
        money_changed=changed(money_fields)
        measurement_changed=changed(measurement_fields)
        was_said=str(line.get('reason') or '')
        trip_changed=line.get('tripDetails') and changed(('deliveryOrderRefs','vehicleRegistration','vehicleMarker','serviceDate'))
        if description_changed:
            old_match=line.get('quoteRowId') or ''
            candidate=data.get('quoteRowId',old_match) or ''
            # A corrected OCR label must NOT inherit the old B/L quotation match.
            # Reviewer may explicitly select a different quotation row, otherwise clear it.
            if candidate==old_match and old_match:
                data={**data,'quoteRowId':''}
                q=None
            # Re-classify from corrected text, but leave final sign-off to the reviewer.
            suggested,_,_=suggest_code(str(data.get('description') or ''),'')
            prior_code=str(line.get('code') or '')
            if str(data.get('code',prior_code) or '')==prior_code and suggested and CODE_PATTERN.fullmatch(str(suggested)):
                data={**data,'code':suggested}
            previous=line.get('description') or ''
            fresh=str(data.get('description') or '')
            reason=str(data.get('ocrCorrectionReason') or '').strip()
            if len(reason)<10:raise ValueError('Explain OCR description correction (at least 10 characters)')
            changes=line.setdefault('ocrCorrections',[])
            changes.append({'before':previous,'after':fresh,'reason':reason[:500],
                            'at':utc(),'by':audit_actor.actor_name(actor)})
            line['ocrCorrections']=changes[-30:]
        # Financial and quantity edits require an auditable reason. Never replace raw OCR evidence.
        ocr_numeric_changes=[]
        for key in ('netRM','quantity','uom'):
            if key not in data:continue
            before,after=line.get(key),data[key]
            if key in ('netRM','quantity') and numeric(before) is not None and numeric(after) is not None and abs(numeric(before)-numeric(after))<0.000001:continue
            if str(before if before is not None else '')!=str(after if after is not None else ''):
                ocr_numeric_changes.append({'field':key,'before':before,'after':after})
        if ocr_numeric_changes:
            correction_reason=str(data.get('ocrCorrectionReason') or '').strip()
            if len(correction_reason)<10:raise ValueError('Explain NET, QTY or UOM correction with reference to original PDF (at least 10 characters)')
            changes=line.setdefault('ocrCorrections',[])
            changes.extend({'field':c['field'],'before':c['before'],'after':c['after'],'reason':correction_reason[:500],'at':utc(),'by':audit_actor.actor_name(actor)} for c in ocr_numeric_changes)
            line['ocrCorrections']=changes[-60:]
        if 'quoteRowId' in data and (data['quoteRowId']!=line.get('quoteRowId') or not data['quoteRowId']):
            line['matchSource']='Manual' if not description_changed or data['quoteRowId'] else ''
            if line.get('matchBasis')=='manual':line['matchBasis']=''
        for k in fields:
            if k in data:line[k]=data[k]
        if measurement_changed:line['shipmentMeasurementsVerified']=False
        if route_changed:line['routeVerified']=False
        if equipment_changed:line['equipmentVerified']=False
        if route_changed or equipment_changed or money_changed or measurement_changed or trip_changed:
            line['evidenceVerified']=False
        if money_changed or description_changed:
            line['amountVerified']=False
        if description_changed or code_changed:
            line['classificationVerified']=False
        if len(str(line.get('description') or ''))<2:raise ValueError('Description required')
        if not all(isinstance(line.get(k),str) and 1<len(line[k].strip())<=200 for k in ('origin','dest')):
            raise ValueError('Fee-level Origin and Destination required')
        if not isinstance(line.get('routeVerified'),bool) or not isinstance(line.get('equipmentVerified'),bool):
            raise ValueError('Route/equipment verification must be true or false')
        if len(str(line.get('reason') or ''))>1500 or len(str(line.get('serviceEvidence') or ''))>1500 or len(str(line.get('ocrCorrectionReason') or ''))>500:raise ValueError('Explanation exceeds limit')
        if not isinstance(line.get('classificationVerified',False),bool):raise ValueError('Service code verification must be true or false')
        if not isinstance(line.get('amountVerified',False),bool):raise ValueError('Printed NET verification must be a boolean')
        for key,maximum in (('shipmentWeightKg',1000000000),('shipmentVolumeM3',100000000)):
            val=line.get(key)
            if val is None or str(val).strip()=='':
                line[key]=None
            else:
                parsed=numeric(val)
                if parsed is None or not math.isfinite(parsed) or not 0<parsed<=maximum:
                    raise ValueError('Invalid '+key+'; enter a positive shipment measurement or leave it blank')
                line[key]=parsed
        if not isinstance(line.get('shipmentMeasurementsVerified',False),bool):
            raise ValueError('Shipment measurement verification must be true or false')
        valid=amount(line.get('netRM'))
        qty=numeric(line.get('quantity'))
        if qty is None or qty<=0 or qty>100000:raise ValueError('Valid positive quantity required')
        line['quantity']=qty;line['netRM']=valid
        allowed,_,_=_known_codes(conn)
        code=str(line.get('code') or '').upper()
        if code not in allowed:raise ValueError('Choose a valid Journey service code')
        line['code']=code
        if line.get('quoteRowId') and not q:raise ValueError('Quotation fee does not exist for selected supplier')
        line['flags']=evaluate_fee(line,q,rec.get('lines'))
        reconcile=invoice_net_reconciliation(rec,line)
        if reconcile['status']=='MISMATCH':
            line['flags'].append('PRINTED_INVOICE_NET_MISMATCH')
        line['status']='Pending'
        if 'reason' in data and str(data.get('reason') or '').strip()!=was_said.strip():line.pop('reasonAuto',None)
        write_parts(conn,rec,rec.get('quoteFeeOptions'))
        now=utc()
        rec['events'].append({'action':'EDIT','lineId':line_id,'at':now,'by':audit_actor.actor_name(actor)})
        rec['events']=rec['events'][-400:]
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'EDIT',actor,detail={'lineId':line_id,'netRM':valid})
        conn.commit()
    return rec


def _journey_fee(rec, line, service, fee_id, actor, now):
    rid,line_id=rec['id'],line['id']
    code,valid,qty=line['code'],amount(line['netRM']),line['quantity']
    packages = (rec.get('shipmentMeasurements') or {}).get('shipmentPackageCount')
    container = rec.get('defaultContainer','') if rec.get('defaultContainerVerified') else ''
    # 1C23: same field set as an Invoice Intelligence import (project no., legacy shipment, road km,
    # import key, invoice reconciliation) so a fee added from AI Verification looks the same in Journey.
    recon=invoice_net_reconciliation(rec)
    road_km=line.get('roadKm')
    import_key=hashlib.sha256('|'.join([normalized(rec['invoiceRef']).replace(' ',''),str(line.get('page') or 1),str(line.get('lineNumber') or ''),
        clean(line['description'],900).casefold(),f"{valid or 0:.2f}",str(rec['project']).casefold()]).encode()).hexdigest()
    extra={'legacyShipment':rec.get('legacyShipment') or '','quoteDate':'','importKey':import_key,
           'invoiceReconciliation':{'approvedNetRM':recon.get('calculatedNet'),'printedNetRM':recon.get('printedNet'),
                                    'differenceRM':recon.get('difference'),'explicitMismatchAccepted':False}}
    if road_km:
        extra['roadKm']=road_km
    if line.get('suggestedCode') in __import__('fee_codes').NAMES:
        extra['suggestedCode']=line['suggestedCode']   # 1D29: another service chosen than the one suggested is learned from
    # 1C64: a fee of a lorry shared by several jobs keeps the shares (the fee itself stays whole, under its project)
    if (rec.get('sharedTrip') or {}).get('count',0)>1:
        extra['sharedTrip']={'basis':rec['sharedTrip'].get('basis'),'shares':[{'project':j.get('project') or '','wo':j.get('wo') or '','share':j.get('share')}
                                                                             for j in rec['sharedTrip'].get('jobs') or []]}
    fee={'id':fee_id,'basis':'ACTUAL','shipment':rec['project'],'projectNo':'MP0815' if str(rec['project']).startswith('MP0815-') else rec['project'],
            'supplier':rec['supplier'],'stage':code[:2],'code':code,'service':service,
            'description':clean(line['description'],900),'displayDescription':clean(line['description'],900),
            'invoiceRef':rec['invoiceRef'],'invoiceDate':rec.get('invoiceDate') or '',
            **{key:line.get(key) or ('' if line.get('tripDetails') else rec.get(key)) or '' for key in ('serviceDate','deliveryDate','arrivalDate')},
            **({key:line.get(key,'') for key in ('deliveryOrderRefs','vehicleRegistration','vehicleMarker')} if line.get('tripDetails') else {}),
            'shipmentPackageCount':packages,'defaultContainer':container,
            'netRM':valid,'sstRM':line.get('_sstRM'),'grossRM':round(valid+line['_sstRM'],2) if line.get('_sstRM') is not None and valid is not None else None,'quantity':qty,'uom':clean(line.get('uom') or 'UNIT',32),
            'origin':clean(line['origin'],200),'dest':clean(line['dest'],200),
            'routeText':clean(line['origin'],200)+' → '+clean(line['dest'],200),
            'routeEvidence':'FEE_LEVEL_VERIFIED_AT_JOURNEY_POSTING','equipmentEvidence':'HUMAN_VERIFIED_FROM_INVOICE','container':clean(line.get('container'),80),
            'tonnage':clean(line.get('tonnage'),80),
            'lengthFt':clean(line.get('lengthFt'),80),
            'shipmentWeightKg':line.get('shipmentWeightKg'),
            'shipmentVolumeM3':line.get('shipmentVolumeM3'),
            'weightKg':line.get('shipmentWeightKg'),'measurementM3':line.get('shipmentVolumeM3'),
            'measurementScope':'SHIPMENT_LEVEL_CONTEXT_NOT_FEE_QUANTITY',
            'shipmentMeasurementsVerified':bool(line.get('shipmentMeasurementsVerified')),
            'measurementEvidence':line.get('shipmentMeasurementEvidence') or [],
            'shipmentAnchors':{'shipmentWeightKg':line.get('shipmentWeightKg'),
                'shipmentVolumeM3':line.get('shipmentVolumeM3'),
                'shipmentPackageCount':packages,'defaultContainer':container,
                'shipmentAnchorEvidence':line.get('shipmentMeasurementEvidence') or [],
                'measurementScope':'WHOLE_INVOICE_SHIPMENT_NOT_PER_FEE',
                'measurementSource':'OCR_CANDIDATE_HUMAN_VERIFIED'},
            'anchors':{'weightKg':line.get('shipmentWeightKg'),
                'volumeM3':line.get('shipmentVolumeM3'),
                'vehicleRatedTonnage':clean(line.get('tonnage'),80),
                'vehicleLengthFt':clean(line.get('lengthFt'),80),
                'loadPoint':clean(line.get('origin'),200),
                'unloadPoint':clean(line.get('dest'),200),
                'anchorEvidence':'Original invoice and reviewer verification'},
            'source':'AI Invoice Verification · COO/Admin confirmed',
            'sourceDocument':rec['sourceFile'],'sourcePages':str(line.get('page') or ''),
            'supportDocuments':line.get('supportDocuments') or [],'evidenceVerified':line.get('evidenceVerified',False),
            'pdfDocumentId':rec['pdfDocumentId'],'quotationNumber':rec.get('quotationNumber'),
            'verificationId':rid,'verificationLineId':line_id,'quotationFeeId':line.get('quoteRowId'),
            'originalOcrDescription':line.get('originalOcrDescription'),'ocrCorrections':line.get('ocrCorrections',[]),'classificationVerified':True,'quoteApprovalBy':line.get('confirmedBy'),
            'cooOverride':line.get('cooOverride'),
            'amountQuality':'HUMAN_CONFIRMED_AGAINST_ORIGINAL_PDF','status':'VERIFIED','auditStatus':'COO_ADMIN_CONFIRMED',
            # V139A: same detail set as ledger / Excel fees (supplier name, terms, route as printed,
            # SST / gross, date provenance, equipment label, evidence note).
            'supplierFull':clean(rec.get('supplierOCRName') or rec.get('supplier'),200),
            'invoiceTerms':clean(rec.get('invoiceTerms'),80),'invoiceTermType':'Payment' if rec.get('invoiceTerms') else '',
            'invoiceTermEvidence':('Verified original PDF: '+str(rec.get('sourceFile') or '')+', page '+str(line.get('page') or 1)) if rec.get('invoiceTerms') else '',
            'sourceFrom':clean(line.get('origin') if line.get('tripDetails') else (rec.get('shipmentRouteCandidate') or {}).get('origin') or rec.get('origin'),200),
            'sourceTo':clean(line.get('dest') if line.get('tripDetails') else (rec.get('shipmentRouteCandidate') or {}).get('destination') or rec.get('dest'),200),
            'dateProvenance':'Supplier original PDF p.'+str(line.get('page') or 1)+' (printed invoice date) · AI Verification',
            'sourceDateEvidence':'Printed invoice date: '+str(rec.get('invoiceDate') or '')+
                (' · Printed trip date: '+line['serviceDate'] if line.get('tripDetails') and line.get('serviceDate') else ''),
            'rawDate':rec.get('invoiceDate') or '','originalStage':'PDF invoice page '+str(line.get('page') or 1),
            'equipmentDisplay':_equipment_display(line),'equipmentContext':_equipment_display(line),
            'unitPriceRM':round(valid/qty,4) if valid is not None and qty else None,
            'auditNote':'Original supplier PDF scanned by AI Verification; prepared by the user, every fee approved by the manager and reconciled to the printed invoice NET.',
            'originalSourceReference':'AI Verification '+str(rid)[:8]+' / line '+str(line.get('lineNumber') or ''),
            'notes':[str(line.get('reason') or ''),str(line.get('serviceEvidence') or '')],
            'createdAt':now,'createdBy':audit_actor.actor_name(actor),'createdByUserId':actor.get('id')}
    fee.update(extra)
    if line.get('tripDetails') or line.get('deliveryOrderRefs'):
        fee['routeText']=fee.get('routeText') or (clean(line['origin'],200)+' → '+clean(line['dest'],200))
    if road_km:
        fee['anchors']['distanceKm']=road_km
        fee['anchors']['distanceBasis']=clean(line.get('roadKmSource'),120) or 'Road km checked at Journey posting (AI Verification)'
        fee['anchors']['rateBasis']='Road distance of this fee (origin → destination)'
    return fee


_NON_TAXABLE=re.compile(r'DISBURSE|REIMBURS|ON\s*BEHALF|DUTY|DUTIES|GOVERNMENT|PERMIT\s+FEE',re.I)
def line_sst_allocation(rec):
    """V139A: split the printed invoice SST over its fee lines ONLY when it is provable:
    the printed SST equals 6% / 8% / 10% of either every fee or every non-disbursement fee."""
    summary=rec.get('sourceSummary') or {}
    sst=numeric(summary.get('sstRM'))
    lines=[x for x in rec.get('lines') or [] if numeric(x.get('netRM')) is not None]
    if not lines:return {}
    if sst is None or sst==0:
        return {x['id']:0.0 for x in lines} if sst==0 else {}
    full=[x for x in lines if numeric(x['netRM'])>=0]      # 1D69: a discount taken off after the tax: the tax is on the charges alone
    for taxable in ([x for x in lines if not _NON_TAXABLE.search(str(x.get('description') or ''))],lines,full,[x for x in full if not _NON_TAXABLE.search(str(x.get('description') or ''))]):
        base=round(sum(numeric(x['netRM']) for x in taxable),2)
        for rate in (.06,.08,.10):
            if taxable and abs(round(base*rate,2)-sst)<=.02:
                out={x['id']:0.0 for x in lines}
                for x in taxable:out[x['id']]=round(numeric(x['netRM'])*rate,2)
                diff=round(sst-sum(out.values()),2)
                if diff:
                    big=max(taxable,key=lambda x:numeric(x['netRM']));out[big['id']]=round(out[big['id']]+diff,2)
                return out
    return {}

def _equipment_display(line):
    return ' · '.join(x for x in (clean(line.get('container'),80),clean(line.get('tonnage'),80),
                                   (clean(line.get('lengthFt'),80)+('' if 'FT' in str(line.get('lengthFt') or '').upper() else ' FT')) if line.get('lengthFt') else '') if x)

def can_post_to_journey(actor):
    role=(actor or {}).get('role','')   # 1C91: the account's own role — posting to Journey is not an approval step
    permissions=(actor or {}).get('permissions') or {}
    return role=='admin' or (role in ('manager','coo') and
        permissions.get('verification')=='edit' and permissions.get('journey')=='edit')


def post_to_journey(rid, data, actor):
    """Write the complete approved invoice and its posting receipt atomically."""
    if not can_post_to_journey(actor):
        raise PermissionError('Manager, COO or Admin with Verification and Journey Edit access required')
    if not isinstance(data,dict):
        raise ValueError('Invalid Journey posting request')
    if data.get('acknowledge') is not True or not isinstance(data.get('lines'),list):
        raise ValueError('Confirm the original invoice and review every Journey fee')
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE')
        _table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=? FOR UPDATE',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0])
        if rec.get('journeyPosting'):return rec
        if _stage(rec)!='COO_APPROVED':
            raise ValueError('The COO must approve the invoice before it goes to Journey' if _stage(rec)=='WITH_COO' else 'The manager and the COO must approve the invoice before it goes to Journey')
        lines=rec.get('lines') or []
        if not lines or any(x.get('status')!='VerifiedQuotation' or not x.get('amountVerified') for x in lines):
            raise ValueError('Every fee needs a current approval of its original invoice amount')
        if any(x.get('postedId') for x in lines):
            raise ValueError('Some fees were already posted. Reconcile the existing Journey records first.')
        if invoice_net_reconciliation(rec)['status'] in ('MISMATCH','INCOMPLETE'):
            raise ValueError('The approved fee totals must reconcile with the printed invoice NET')
        if not all(rec.get(k) for k in ('invoiceRef','invoiceDate','supplier','project','sourceFile','pdfDocumentId')):
            raise ValueError('Posting requires the supplier, project, invoice number/date and original PDF')
        evidence=conn.execute('SELECT original_name FROM invoice_pdf_library WHERE id=?',(rec['pdfDocumentId'],)).fetchone()
        if not evidence or normalized(evidence[0])!=normalized(rec['sourceFile']):
            raise ValueError('The original invoice PDF must be available in the Evidence Library')
        quote=_quote(conn,rec['quoteId'])
        if _won_by_other(quote,rec['supplierId']):
            raise ValueError('Invoice supplier differs from the winning supplier on the locked quotation')
        supplier=next((x for x in quote.get('suppliers') or [] if x['id']==rec['supplierId']),None)
        if not supplier or not supplier_name_matches(rec['supplier'],supplier.get('name')):
            raise ValueError('The supplier on the linked quotation has changed')
        options={q['id']:q for q in quote_rows(quote,rec['supplierId'])}
        if any(x.get('quoteRowId') and (not options.get(x['quoteRowId']) or
                x.get('approvedQuoteFingerprint')!=quote_fingerprint(options[x['quoteRowId']])) for x in lines):
            raise ValueError('A quoted fee changed after invoice approval. Review the quotation and invoice before posting.')
        posting=after_reductions(lines)
        if posting is None:
            raise ValueError('This document takes off more than it charges (a credit note?). It cannot go to Journey by itself: lower the fee of the first invoice instead')
        if any(net<0 for _,net,_ in posting):
            raise ValueError('A fee with a negative amount cannot go to Journey')
        taken={x['id']:less for x,_,less in posting if less}
        submitted=data['lines']
        if len(submitted) not in (len(lines),len(posting)) or any(not isinstance(x,dict) for x in submitted):
            raise ValueError('Confirm the Journey details for every fee')
        details={x.get('id'):x for x in submitted if isinstance(x.get('id'),str)}
        if set(details)-{x['id'] for x in lines} or {x['id'] for x,_,_ in posting}-set(details):
            raise ValueError('Journey details do not match the approved invoice fees')
        allowed,state,state_row=_known_codes(conn)
        if state.get('version')!=2 or not isinstance(state.get('overrides'),dict):
            raise ValueError('Invalid Journey fee state')
        same=_same_invoice(conn,rec,state)
        if same:
            raise ValueError(_same_invoice_text(rec,same)+' Adding it again would count the same invoice twice. '+
                             ('Search it in Excel Import Center.' if all(k.startswith('excel:') for k,_ in same) else
                              f"Search {rec['invoiceRef']} in Journey. If those fees are wrong, archive them in Manage Fees first, then add it here."))
        used=[i for (i,) in conn.execute('SELECT id FROM baseline_fees')]+[int(k) for k in {**state['overrides'],**(state.get('archived') or {})} if str(k).isdigit()]
        next_id=max([511]+used)+1
        now,who=utc(),audit_actor.actor_name(actor)
        ids=[]
        sst_split=line_sst_allocation(rec)
        # 1D21: the supplier under the name the fee records use for that company already
        recorded=conn.execute("SELECT supplier,payload::json->>'supplierFull' FROM baseline_fees").fetchall()+[
            (x.get('supplier'),x.get('supplierFull')) for x in state['overrides'].values() if isinstance(x,dict)]
        named=dict(rec,supplier=__import__('supplier_names').as_recorded(rec['supplier'],recorded),supplierOCRName=rec.get('supplierOCRName') or rec['supplier'])
        for line,net_after,_ in posting:
            row=details[line['id']]
            code=clean(row.get('code'),12).upper()
            origin,dest=(route_side.proper(clean(row.get(k),200)) for k in ('origin','dest'))
            if code not in allowed or min(len(origin),len(dest))<2:
                raise ValueError('Confirm Journey service code, origin and destination for '+line['description'])
            uom=clean(row.get('uom'),32)
            qty=numeric(line.get('quantity'))
            if not uom or qty is None or qty<=0:
                raise ValueError('Confirm the invoice billing unit and quantity for '+line['description'])
            fee_id=next_id+len(ids)
            reviewed=dict(line,netRM=net_after,code=code,origin=origin,dest=dest,uom=uom,quantity=qty,suggestedCode=clean(row.get('suggested'),12).upper())
            for field in ('tonnage','container','lengthFt'):
                reviewed[field]=clean(row.get(field),80)
            for field,maximum in (('shipmentWeightKg',1e9),('shipmentVolumeM3',1e8)):
                value=row.get(field)
                parsed=numeric(value)
                if value not in (None,'') and (parsed is None or not 0<parsed<=maximum):
                    raise ValueError('Enter a positive value or clear '+field)
                reviewed[field]=parsed
            km=row.get('distanceKm')
            if km not in (None,''):
                parsed=numeric(km)
                if parsed is None or not (math.isfinite(parsed) and 0<parsed<=6000):
                    raise ValueError('Road km must be between 0 and 6000 for '+line['description'])
                reviewed['roadKm']=round(parsed,1);reviewed['roadKmSource']=clean(row.get('distanceSource'),120)
            else:
                reviewed['roadKm']=None
            reviewed['shipmentMeasurementsVerified']=any(reviewed[k] is not None for k in ('shipmentWeightKg','shipmentVolumeM3'))
            reviewed['_sstRM']=sst_split.get(line['id'])
            if taken.get(line['id']) and reviewed['_sstRM'] is not None:      # the tax of the discount goes with it
                off=sum(sst_split.get(x['id']) or 0 for x in lines if is_reduction(x))
                reviewed['_sstRM']=round(reviewed['_sstRM']+off*taken[line['id']]/sum(taken.values()),2)
            state['overrides'][str(fee_id)]=_journey_fee(named,reviewed,allowed[code],fee_id,actor,now)
            if taken.get(line['id']):
                state['overrides'][str(fee_id)]['discountTakenRM']=taken[line['id']]
            line.update({'postedId':fee_id,'journeyPosted':True})
            ids.append(fee_id)
            state.setdefault('history',[]).append({'action':'VERIFICATION_APPROVED','recordId':str(fee_id),
                'at':now,'by':who,'verificationId':rid,'lineId':line['id']})
        state['history']=state['history'][-3000:]
        raw=packed(state)
        if len(raw.encode('utf-8'))>8*1024*1024:raise ValueError('Journey state is full')
        if state_row:conn.execute('INSERT INTO state_backups(payload,saved_at) VALUES(?,?)',(state_row[0],now))
        conn.execute('INSERT INTO app_state(id,payload,saved_at) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,saved_at=excluded.saved_at',(raw,now))
        conn.execute('DELETE FROM state_backups WHERE id NOT IN (SELECT id FROM state_backups ORDER BY id DESC LIMIT 25)')
        rec['journeyPosting']={'feeIds':ids,'netRM':round(sum(amount(net) for _,net,_ in posting),2),'at':now,'by':who}
        conn.execute('UPDATE bm_invoice_verifications SET payload=?,updated_at=? WHERE id=?',(packed(rec),now,rid))
        audit_actor.log_event(conn,'invoice_verification',rid,'POST_TO_JOURNEY',actor,detail=rec['journeyPosting'])
        conn.commit()
    try:
        import fee_list_live_refresh;fee_list_live_refresh.notify_change()   # 1C58: fee_data_list follows
    except Exception:
        pass
    return rec


# ───────────────────────── V132A · portfolio overview & role queues ─────────────────────────
# Read-only aggregation for the Invoice Verification dashboard. Figures are computed from the
# saved reviews exactly as the per-invoice dashboard does (complete quotation scopes only).
ROLE_QUEUE_STAGES={'user':('USER_REVIEW','RETURNED_USER'),'manager':('MANAGER_REVIEW','RETURNED_MANAGER','COO_REVIEW'),
                   'coo':('WITH_COO',),'admin':('USER_REVIEW','RETURNED_USER','MANAGER_REVIEW','RETURNED_MANAGER','COO_REVIEW','WITH_COO')}

def _queue_stages(actor):
    """the stages that wait for this account; a COO who also has the Approve right does the manager's part too"""
    stages=ROLE_QUEUE_STAGES.get(_workflow_actor(actor),())
    return stages+('WITH_COO',) if _final_approver(actor) and 'WITH_COO' not in stages else stages

def _parse_time(value):
    text=str(value or '').strip()
    if not text:return None
    try:
        moment=datetime.datetime.fromisoformat(text.replace('Z','+00:00'))
    except ValueError:
        try:moment=datetime.datetime.fromisoformat(text[:10])
        except ValueError:return None
    if moment.tzinfo is None:moment=moment.replace(tzinfo=datetime.timezone.utc)
    return moment

def _days_between(start,end=None):
    a=_parse_time(start);b=_parse_time(end) if end else datetime.datetime.now(datetime.timezone.utc)
    if not a or not b:return None
    return round(max(0.0,(b-a).total_seconds()/86400),1)

def review_metrics(rec):
    lines=[x for x in (rec.get('lines') or []) if isinstance(x,dict)]
    quotes={q.get('id'):q for q in (rec.get('quoteFeeOptions') or []) if isinstance(q,dict)}
    nets=[numeric(x.get('netRM')) for x in lines]
    invoice_net=round(sum(n for n in nets if n is not None),2)
    groups={}
    for line in lines:
        if line.get('quoteRowId') in quotes:groups.setdefault(line['quoteRowId'],[]).append(line)
    comparable_invoice=comparable_quote=over=under=0.0;over_items=[]
    for qid,group in groups.items():
        quoted=numeric(quotes[qid].get('total'));values=[numeric(x.get('netRM')) for x in group]
        if quoted is None or any(v is None for v in values):continue
        parts=[part_price(x,quotes[qid],lines) for x in group]      # 1D85: a part of the quantity against the price of that part
        if all(p is not None for p in parts):quoted=round(sum(parts),2)
        subtotal=round(sum(values),2);comparable_invoice+=subtotal;comparable_quote+=quoted
        diff=round(subtotal-quoted,2)
        label=str(quotes[qid].get('description') or group[0].get('description') or 'Fee')
        if diff>0.02:
            over+=diff;over_items.append({'fee':label[:120],'family':_fee_family(label) or _fee_family(group[0].get('description')) or 'OTHER','diff':diff})
        elif diff<-0.02:under+=-diff
    unmatched=[x for x in lines if x.get('quoteRowId') not in quotes]
    unmatched_rm=round(sum(numeric(x.get('netRM')) or 0 for x in unmatched),2)
    exceptions=[x for x in lines if _user_exception_needed(x,quotes.get(x.get('quoteRowId')))]
    unexplained=[x for x in exceptions if x.get('status') not in ('Flagged','VerifiedQuotation') and len(str(x.get('reason') or '').strip())<10]
    approved=sum(1 for x in lines if x.get('status')=='VerifiedQuotation')
    stage=_stage(rec);history=[h for h in (rec.get('workflowHistory') or []) if isinstance(h,dict)]
    done=(rec.get('finalApprovedAt') or rec.get('cooApprovedAt')) if stage=='COO_APPROVED' else None
    stage_since=(history[-1].get('at') if history else None) or rec.get('createdAt')
    last=history[-1] if history else None
    invoice_date=str(rec.get('invoiceDate') or '')
    month=invoice_date[:7] if re.fullmatch(r'\d{4}-\d{2}-\d{2}',invoice_date) else job_numbers.my_day(rec.get('createdAt'))[:7]
    reasons={}
    for x in lines:
        if x.get('reasonCategory'):reasons[x['reasonCategory']]=reasons.get(x['reasonCategory'],0)+1
    transport_open=sum(1 for x in lines if 'SERVICE_EVIDENCE_REQUIRED' in (x.get('flags') or []) and not x.get('evidenceVerified') and x.get('status')!='VerifiedQuotation')
    return {'id':rec.get('id'),'quotationNumber':rec.get('quotationNumber'),'invoiceRef':rec.get('invoiceRef'),'supplier':rec.get('supplier'),
            'project':rec.get('project'),'invoiceDate':invoice_date,'month':month,'stage':stage,'createdAt':rec.get('createdAt'),
            'createdBy':rec.get('createdBy'),'cooReviewed':bool(rec.get('cooReviewedAt')),'cooReviewedBy':rec.get('cooReviewedBy') or '','reviews':_review_summary(rec),'stageSince':stage_since,'waitingDays':None if stage=='COO_APPROVED' else _days_between(stage_since),
            'cycleDays':_days_between(rec.get('createdAt'),done) if done else None,
            'journeyPosted':bool(rec.get('journeyPosting') or any(x.get('postedId') for x in lines)),
            'lineCount':len(lines),'approvedCount':approved,'exceptionCount':len(exceptions),'unexplainedCount':len(unexplained),
            'evidencePendingCount':sum(1 for x in lines if x.get('evidencePending')),'tripProofOpen':transport_open,
            'invoiceNet':invoice_net,'comparableInvoiceNet':round(comparable_invoice,2),'comparableQuoteNet':round(comparable_quote,2),
            'overRM':round(over,2),'underRM':round(under,2),'netVarianceRM':round(over-under,2),'unmatchedRM':unmatched_rm,
            'unmatchedCount':len(unmatched),'overItems':sorted(over_items,key=lambda x:-x['diff'])[:5],'reasons':reasons,
            'returns':sum(1 for h in history if str(h.get('action','')).startswith('RETURN')),
            'lastAction':{'action':last.get('action'),'by':last.get('by'),'at':last.get('at'),'reason':last.get('reason')} if last else None,
            'userReviewedBy':rec.get('userReviewedBy'),'managerReviewedBy':rec.get('managerReviewedBy'),'cooApprovedBy':rec.get('cooApprovedBy'),'finalApprovedBy':rec.get('finalApprovedBy') or '',
            # 1D75: for the list in Excel: the tax and the total the paper prints, and the day of the approval
            'sst':numeric((rec.get('sourceSummary') or {}).get('sstRM')),'gross':numeric((rec.get('sourceSummary') or {}).get('grossRM')),'approvedAt':done}

def awaiting_count(actor):
    """1C42 · Only the number of reviews waiting for this person (the navigation badge and the bell) — the same rule as
    overview()'s queue, without working out every review's figures (that is the page's job)."""
    role=_workflow_actor(actor)
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        texts=payload_cache.payloads(conn,'bm_invoice_verifications',order='created_at DESC',limit=1000)
    stages=_queue_stages(actor)
    rev=_reviewer_queue(actor)
    n=0
    for t in texts:
        try:rec=json.loads(t)
        except (TypeError,ValueError):continue
        st=_stage(rec)
        if st in stages or (rev and _old_approval(rec) and not _review_summary(rec)):n+=1   # 1C52: reviewers, not only the COO
    return {'role':role,'awaitingMe':n}

def overview(actor):
    role=_workflow_actor(actor)
    with db.connect(DB,timeout=15) as conn:
        _table(conn)
        rows=[(t,) for t in payload_cache.payloads(conn,'bm_invoice_verifications',order='created_at DESC',limit=1000)]
    metrics=[review_metrics(json.loads(r[0])) for r in rows]
    queue_stages=_queue_stages(actor)
    rev=_reviewer_queue(actor)
    queue=sorted([m for m in metrics if m['stage'] in queue_stages or (rev and m['stage']=='COO_APPROVED' and not m['finalApprovedBy'] and not (m.get('reviews') or m.get('cooReviewed')))],key=lambda m:-(m['waitingDays'] or 0))   # 1C36/1C52: a reviewer's queue = approved, not reviewed yet (one review is enough)
    by_stage={s:{'count':0,'waitingDays':[]} for s in WORKFLOW_STAGES}
    suppliers={};months={};families={};reasons={}
    for m in metrics:
        bucket=by_stage.setdefault(m['stage'],{'count':0,'waitingDays':[]});bucket['count']+=1
        if m['waitingDays'] is not None:bucket['waitingDays'].append(m['waitingDays'])
        s=suppliers.setdefault(m['supplier'] or 'Not recorded',{'supplier':m['supplier'] or 'Not recorded','reviews':0,'invoiceNet':0.0,'overRM':0.0,'underRM':0.0,'unmatchedRM':0.0})
        s['reviews']+=1;s['invoiceNet']+=m['invoiceNet'];s['overRM']+=m['overRM'];s['underRM']+=m['underRM'];s['unmatchedRM']+=m['unmatchedRM']
        mo=months.setdefault(m['month'] or 'Undated',{'month':m['month'] or 'Undated','reviews':0,'invoiceNet':0.0,'overRM':0.0,'underRM':0.0,'unmatchedRM':0.0,'comparableQuote':0.0})
        mo['reviews']+=1;mo['invoiceNet']+=m['invoiceNet'];mo['overRM']+=m['overRM'];mo['underRM']+=m['underRM'];mo['unmatchedRM']+=m['unmatchedRM']
        mo['comparableQuote']+=m['comparableQuoteNet']
        for item in m['overItems']:
            f=families.setdefault(item['family'],{'family':item['family'],'overRM':0.0,'count':0});f['overRM']+=item['diff'];f['count']+=1
        for k,v in m['reasons'].items():reasons[k]=reasons.get(k,0)+v
    rounder=lambda d:{k:(round(v,2) if isinstance(v,float) else v) for k,v in d.items()}
    cycles=[m['cycleDays'] for m in metrics if m['cycleDays'] is not None]
    open_reviews=[m for m in metrics if m['stage']!='COO_APPROVED']
    return {'role':role,'user':(actor or {}).get('displayName') or (actor or {}).get('username') or '',
            'queueStages':list(queue_stages),'queue':queue[:50],'records':metrics,
            'totals':{'reviews':len(metrics),'open':len(open_reviews),'approved':sum(1 for m in metrics if m['stage']=='COO_APPROVED'),
                      'awaitingMe':len(queue),'returned':sum(1 for m in metrics if m['stage'].startswith('RETURNED')),
                      'invoiceNet':round(sum(m['invoiceNet'] for m in metrics),2),'overRM':round(sum(m['overRM'] for m in metrics),2),
                      'underRM':round(sum(m['underRM'] for m in metrics),2),'unmatchedRM':round(sum(m['unmatchedRM'] for m in metrics),2),
                      'unexplained':sum(m['unexplainedCount'] for m in open_reviews),'tripProofOpen':sum(m['tripProofOpen'] for m in open_reviews),
                      'avgCycleDays':round(sum(cycles)/len(cycles),1) if cycles else None,
                      'oldestWaitingDays':max([m['waitingDays'] or 0 for m in open_reviews],default=0)},
            'byStage':{k:{'count':v['count'],'avgWaitingDays':round(sum(v['waitingDays'])/len(v['waitingDays']),1) if v['waitingDays'] else None} for k,v in by_stage.items()},
            'bySupplier':sorted([rounder(v) for v in suppliers.values()],key=lambda x:-(x['overRM']+x['unmatchedRM'])),
            'byMonth':sorted([rounder(v) for v in months.values()],key=lambda x:x['month']),
            'byFamily':sorted([rounder(v) for v in families.values()],key=lambda x:-x['overRM']),
            'reasons':reasons}


def delete_review(rid, actor):
    """V132B: remove an invoice review (never touches Journey or the quotation document).
    Approved reviews: Admin only, and the COO while the last approval is still his. Open reviews: Admin / COO / Manager, or the
    User who created it while it is still with the User."""
    role=(actor or {}).get('role','')   # 1C91: the account's own role — deleting is not an approval step
    with db.connect(DB,timeout=20) as conn:
        conn.execute('BEGIN IMMEDIATE');_table(conn)
        row=conn.execute('SELECT payload FROM bm_invoice_verifications WHERE id=?',(rid,)).fetchone()
        if not row:raise KeyError('Verification not found')
        rec=json.loads(row[0]);stage=_stage(rec)
        if rec.get('journeyPosting') or any(x.get('postedId') for x in rec.get('lines') or []):
            raise ValueError('This review is linked to posted Journey fees and must be retained')
        if stage=='COO_APPROVED' and role!='admin':
            raise PermissionError('This invoice check is already approved: only an administrator can delete it')
        if stage=='WITH_COO' and role not in ('admin','coo'):
            raise PermissionError('The manager approved this invoice and it is with the COO now: send it back first')
        if role=='user':
            mine=rec.get('createdByUserId')==(actor or {}).get('id') or rec.get('createdBy')==audit_actor.actor_name(actor)
            if not mine or stage not in ('USER_REVIEW','RETURNED_USER'):
                raise PermissionError('A User can delete only their own review while it is still with the User')
        elif role not in ('admin','coo','manager'):
            raise PermissionError('Delete not allowed for this role')
        conn.execute('DELETE FROM bm_verification_support WHERE verification_id=?',(rid,))
        conn.execute('DELETE FROM bm_invoice_verifications WHERE id=?',(rid,))
        audit_actor.log_event(conn,'invoice_verification',rid,'DELETE',actor,
            before={'invoiceRef':rec.get('invoiceRef'),'quotationNumber':rec.get('quotationNumber'),'stage':stage,'lineCount':len(rec.get('lines') or [])})
        conn.commit()
    return {'deleted':rid,'invoiceRef':rec.get('invoiceRef')}
