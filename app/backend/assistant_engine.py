"""Grounded local natural-language query engine for BoilerMech logistics data.
Local-first evidence and conservative recommendation engine. Optional model narration is handled separately and is opt-in.
"""
import re
import math
from collections import defaultdict, Counter
from datetime import datetime

STAGES = {
 '01':'Factory / Packing','02':'Inland Delivery','03':'Temporary Store',
 '04':'Port A / Export','05':'Sea / Freight','06':'Port B / Import',
 '07':'Destination Delivery','08':'Site Operations'}
STAGE_KEYWORDS = {
 '01':['factory','packing','crating','工厂','包装'],
 '02':['inland delivery','origin delivery','trucking origin','内陆运输','起运运输','陆运','内陆配送','内陆送货','卡车运输','卡车配送'],
 '03':['temporary store','temporary storage','warehouse origin','fumigation','仓储','仓库','熏蒸','临时仓'],
 '04':['port a','origin port','export port','出口港','起运港','港口a'],
 '05':['sea freight','ocean','barge','海运','海上','船运','海运费'],
 '06':['port b','destination port','import port','目的港','进口港','港口b'],
 '07':['final delivery','destination delivery','port to site','送到工地','最后运输','目的地运输'],
 '08':['site operations','on-site','site unloading','工地作业','现场卸货']}
FEE_KEYWORDS = {
 'b/l':['bl fee','bl fees','b/l','bill of lading','bill of laden','bill of landing','提单'],
 'telex release':['telex release','telex','电放'],
 'thc':['thc','terminal handling','码头操作'],
 'fumigation':['fumigation','熏蒸'],
 'ocean freight':['ocean freight','sea freight','ocean freight charges','海运费'],
 'forwarding':['forwarding','货代','报关代理'],
 'crane':['crane','lifting','吊机','吊装'],
 'stuffing':['stuffing','装柜'],
 'unstuffing':['unstuffing','拆柜','卸柜'],
 'haulage':['haulage','low loader','lowbed','trucking','拖车','陆运'],
 'customs':['customs','clearance','报关','清关'],
 'sst':['sst','sales tax','service tax','税额'],
 'storage':['storage','warehouse','仓租','仓储费'],
 'insurance':['insurance','保险'],
 'fuel surcharge':['fuel surcharge','baf','bunker','燃油附加'],
 'documentation':['documentation','document fee','文件费'],
 'edi':['edi','electronic data interchange','electronic declaration','电子数据交换'],
 'vgm':['vgm','verified gross mass'],
 'declaration':['declaration','customs declaration'],
 'examination':['examination','inspection fee','customs exam'],
 'depot gate':['depot gate','gate charge','gate fee'],
 'wharfage':['wharfage'],
 'detention':['detention'],
 'demurrage':['demurrage'],
 'seal':['seal fee','seal charge'],
 'permit':['permit fee','permit charge'],
 'handling':['handling fee','handling charge'],
 'transport':['transport charges','transportation charges','transport fee'],
}
CURRENCY_FIELDS = {'net':'netRM','sst':'sstRM','gross':'grossRM'}
DATE_FIELDS = {'invoice':'invoiceDate','service':'serviceDate','delivery':'deliveryDate','arrival':'arrivalDate','quotation':'quoteDate'}

def clean(v): return str(v or '').strip()
def val(v):
    if v is None or v == '': return None
    try:
        x=float(v)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError,OverflowError): return None

def money(v):
    n=val(v)
    return 'RM{:,.2f}'.format(n) if n is not None else 'Not available'
def fmt_date(s):
    if not s: return 'Not recorded'
    s=clean(s)
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',s):return s[8:10]+'/'+s[5:7]+'/'+s[:4]
    return s

def unique_map(rows, attr):
    d=defaultdict(list)
    for r in rows: d[clean(r.get(attr)).lower()].append(r)
    return d

def parse_query(q, records):
    query=clean(q)
    low=query.casefold()
    compact=re.sub(r'[^a-z0-9\u4e00-\u9fff]','',low)
    all_stage=[]
    for s,variants in STAGE_KEYWORDS.items():
        if any(x in low for x in variants): all_stage.append(s)
    # Recognize stage as a standalone number (01..08), without swallowing 'S01'.
    for match in re.finditer(r'(?<![a-z0-9-])(?:stage\s*)?((?:0[1-8]|[1-8]))(?![a-z0-9-]|\s*[*x×])',low):
        # Hyphenated project IDs (e.g. AMM5594-3) must never become a stage filter.
        all_stage.append(match.group(1).zfill(2))
    all_stage=list(dict.fromkeys(all_stage))
    shipment_set=sorted({clean(r.get('shipment')) for r in records if clean(r.get('shipment'))},key=len,reverse=True)
    project_alias={clean(r.get('legacyShipment')):clean(r.get('shipment')) for r in records if clean(r.get('legacyShipment')) and clean(r.get('shipment'))}
    shipment=[]
    for s in shipment_set:
        pattern=r'(?<![a-z0-9])'+re.escape(s.casefold())+r'(?![a-z0-9])'
        if re.search(pattern,low):shipment.append(s)
    for legacy,project in project_alias.items():
        if re.search(r'(?<![a-z0-9])'+re.escape(legacy.casefold())+r'(?![a-z0-9])',low):
            shipment.append(project)
    shipment=list(dict.fromkeys(shipment))
    # V37A: A complex project ID can contain a shorter project ID (e.g.
    # PB0923(B) vs PB0923, MP0815 (...)). Exact longer ID must win.
    shipment=[s for s in shipment if not any(other != s and other.casefold().startswith(s.casefold()) for other in shipment)]
    # V130A: a bare project number (MP0815) means the whole project, including the
    # supplier / container sub-shipments recorded as MP0815-CNC, MP0815(12*40'HC) ...
    expanded=[]
    for sid in shipment:
        expanded.append(sid)
        if re.fullmatch(r'[A-Z]{2}\d{3,4}[A-Z]?',sid,re.I):
            expanded+= [x for x in shipment_set if x!=sid and re.match(re.escape(sid)+r'(?![A-Za-z0-9])',x,re.I)]
    shipment=list(dict.fromkeys(expanded))
    # An ID can exist as both a project and an invoice reference (e.g. PB0942).
    # An explicit 'invoice <ID>' question must not ALSO require project=<ID>.
    invoice_labeled_ids=re.findall(r'\b(?:invoice(?:\s+(?:no|number|ref|reference))?|inv(?:\s+no)?)\s*[:#-]?\s*([a-z0-9][a-z0-9/_-]{3,})',low)
    if invoice_labeled_ids:
        matched_invoice_refs={clean(r.get('invoiceRef')).casefold() for r in records}
        shipment=[x for x in shipment if x.casefold() not in invoice_labeled_ids or x.casefold() not in matched_invoice_refs]
    suppliers=[]
    supplier_terms=set()
    for r in records:
        for k in ('supplier','supplierFull'):
            t=clean(r.get(k))
            if len(t)>=2: supplier_terms.add(t)
    for s in sorted(supplier_terms,key=len,reverse=True):
        if re.search(r'(?<![a-z0-9])'+re.escape(s.casefold())+r'(?![a-z0-9])',low):
            suppliers.append(s)
    suppliers=list(dict.fromkeys(suppliers))
    fee=[]
    for token,variants in FEE_KEYWORDS.items():
        if token=='b/l':
            if re.search(r'(?<![a-z0-9])(?:b\s*/\s*l|bl|bill\s+of\s+(?:lad(?:ing|en)|landing))(?![a-z0-9])|提单',low):fee.append(token)
        elif token=='forwarding':
            if re.search(r'\bforwarding\b|货代|报关代理',low):fee.append(token)
        elif token in FEE_QUERY_PATTERNS:
            if re.search(FEE_QUERY_PATTERNS[token],low,re.I):fee.append(token)
        elif any(x in low for x in variants):fee.append(token)
    if ('sst' in fee) and re.search(r'\bsst\s*(?:amount|total|cost|rm|for|of)\b|\b(?:total|amount|gross|tax)\s+sst\b',low) and 'fee' not in low: fee.remove('sst')
    codes=[v for v in re.findall(r'(?<![a-z0-9])((?:0[1-9]|[1-9][0-9])[a-z]{1,2})\b',low) if not re.fullmatch(r'\d+(?:t|ft|hc|gp|fr|dg)',v)]
    spec_tokens=[re.sub(r'\s+','',v.upper()) for v in re.findall(r'(?<![a-z0-9])\d+(?:\.\d+)?\s*(?:FT|HC|GP|FR|T)(?![a-z0-9])',low,re.I)]
    containers=[]
    known_containers={clean(r.get('container')) for r in records if clean(r.get('container'))}
    for c in sorted(known_containers,key=len,reverse=True):
        if re.search(r'(?<![a-z0-9])'+re.escape(c.lower())+r'(?![a-z0-9])',low):containers.append(c)
    locations=[]
    city_words=['sibu','penang','tawau','bintulu','miri','surabaya','abidjan','buenaventura','guayaquil','krabi','dumai','port klang','kuching','lahad datu','kobe','johor','subang','sabah','rantau','puerto cortes']
    for city in city_words:
        if city in low: locations.append(city)
    exact_invoice=[]
    invrefs={clean(r.get('invoiceRef')) for r in records if clean(r.get('invoiceRef'))}
    for s in invrefs:
        if len(s)>3 and s.casefold() in low:exact_invoice.append(s)
    # Explicit invoice-related questions must not accidentally intersect invoice and project identifiers.
    if exact_invoice and 'invoice' in low and 'project' not in low:
        shipment=[x for x in shipment if x not in exact_invoice]
    basis='ACTUAL' if any(w in low for w in ('actual','invoice only','已发生','实际费用','实际成本','实际发票')) else 'QUOTED' if any(w in low for w in ('quotation','quote','quoted','报价','估价')) else None
    if 'actual vs' in low or 'actual and quote' in low or 'actual versus' in low or '实际与报价' in low: basis=None
    metric='gross' if any(w in low for w in ('gross','含税','总含税')) else 'sst' if 'sst' in low and not any(w in low for w in ('net','gross')) else 'net'
    if re.search(r'\b(?:missing|without|no|undated|unknown)\b.{0,35}\b(?:invoice\s+)?dates?\b|\b(?:invoice\s+)?dates?\b.{0,35}\b(?:missing|unavailable|unknown)\b|缺少发票日期|发票日期缺失|没有发票日期',low):
        intent='missing_date'
        # An invoice-date investigation refers to ACTUAL fees by default; quote dates are different evidence.
        if basis is None:basis='ACTUAL'
    elif any(w in low for w in ('missing amount','missing cost','missing net','missing gross','missing sst','missing fee','no amount','金额缺失','没有金额','没金额','缺少金额')): intent='missing'
    elif any(w in low for w in ('all stages','eight stages','8 stages','八个stage','八个阶段','全部阶段','所有阶段','所有stage')):intent='stage_overview'
    elif any(w in low for w in ('数量','几条','多少条','count','how many','records','笔数')): intent='count'
    elif re.search(r'\b(?:highest|top|most expensive)\b',low) and re.search(r'\bsuppliers?\b',low) and not re.search(r'\bcompare\b',low):intent='rank'
    elif any(w in low for w in ('compare','comparison','cheapest','lowest price','best price','对比','比较','哪家','哪个供应商','cheaper','便宜','recommend supplier','choose supplier','which vendor','which supplier','采购建议','供应商建议','选哪家','建议供应商')):intent='compare'
    elif any(w in low for w in ('why','reason','drivers','what causes','explain','为什么','为何','原因','为什么贵','成本高','贵在哪里','cost driver')):intent='driver_explain'
    elif any(w in low for w in ('trend','monthly','month','月份','趋势','每月','price increase','price change','涨价','降价','增加','上涨','下降','变贵','increase','decrease','higher cost','why did the cost')):intent='trend'
    elif re.search(r'\b(?:top|highest|most expensive)\b|最贵|最高|最大|排名',low):intent='rank'
    elif any(w in low for w in ('date','日期','几号','什么时候','哪天','开票时间')):intent='date'
    elif any(w in low for w in ('invoice','evidence','pdf','source','发票','来源','证据','单据')) and not any(w in low for w in ('how much','多少钱','费用','金额','cost')):intent='evidence'
    elif any(w in low for w in ('breakdown','distribution','拆解','分布','各阶段','每个stage','各个stage')):intent='breakdown'
    elif any(w in low for w in ('average','mean','平均')):intent='average_fee'
    elif any(w in low for w in ('per unit','unit price','unit cost','单价')):intent='unit_price'
    elif any(w in low for w in ('total','how much','cost','price','amount','net','费用','价格','金额','总共','合计','多少','rm')):intent='total'
    else:intent='lookup'
    if any(k in low for k in ('delivery date','delivered on','送达日期','交货日期')): date_field='deliveryDate'
    elif any(k in low for k in ('arrival date','arrived on','抵达日期','到港日期')): date_field='arrivalDate'
    elif any(k in low for k in ('service date','service performed','服务日期','作业日期')): date_field='serviceDate'
    elif any(k in low for k in ('quote date','quotation date','报价日期')): date_field='quoteDate'
    else: date_field='invoiceDate'
    requested_month=None
    month_names=['january','february','march','april','may','june','july','august','september','october','november','december']
    for i,mn in enumerate(month_names,1):
        if re.search(r'\b'+mn+r'\b',low): requested_month=i; break
    yr_match=re.search(r'\b(20\d{2})\b',low)
    requested_year=int(yr_match.group(1)) if yr_match else None
    # Route endpoints: a route must satisfy BOTH endpoint conditions. 'Subang to Surabaya' is not an OR lookup.
    route_origin=route_destination=None
    route_match=re.search(r'\bfrom\s+([a-z][a-z \,.-]{1,50}?)\s+to\s+([a-z][a-z \,.-]{1,50}?)(?:\s+(?:in|during|for|by|with|actual|quoted|fee|cost|price|invoice|supplier|stage)\b|[?.!]|$)', low)
    if not route_match:
        route_match=re.search(r'\b([a-z][a-z \,.-]{1,40}?)\s*(?:→|->)\s*([a-z][a-z \,.-]{1,40}?)(?:\s+(?:in|during|for|by|with|actual|quoted|fee|cost|price|invoice|supplier|stage)\b|[?.!]|$)',low)
    if route_match:
        route_origin=route_match.group(1).strip(' ,.-')
        route_destination=route_match.group(2).strip(' ,.-')
    # Direct endpoint filters are safer than matching cities anywhere in a route.
    origin_match=re.search(r'\borigin\s*(?:is|=|:)\s*([a-z][a-z \,.-]{1,40}?)(?:\s+(?:and|destination|for|with|in|of)\b|[?.!]|$)',low)
    dest_match=re.search(r'\bdestination\s*(?:is|=|:)\s*([a-z][a-z \,.-]{1,40}?)(?:\s+(?:and|origin|for|with|in|of)\b|[?.!]|$)',low)
    if origin_match: route_origin=origin_match.group(1).strip(' ,.-')
    if dest_match: route_destination=dest_match.group(1).strip(' ,.-')
    # Common 'from <city> to <city>' wording can be followed by broad trailing words.
    location_pairs=[]
    for c in locations:
        if c in low: location_pairs.append(c)
    if not route_origin and not route_destination and len(location_pairs)>=2 and re.search(r'\b(?:from|to|route|lane)\b|→|->',low):
        ordered=sorted(location_pairs,key=lambda c:low.find(c))
        route_origin,route_destination=ordered[0],ordered[1]
    # When a route contains two unfamiliar place names, never fall back to all
    # hauling records. Treat them as required origin/destination constraints.
    if not route_origin and not route_destination:
        unknown_route=re.search(r'\b(?:show|list|find)\s+([a-z]{3,28})\s+to\s+([a-z]{3,28})\b',low)
        if unknown_route and not any(x in (unknown_route.group(1),unknown_route.group(2)) for x in ('fees','charges','cost','supplier','invoice')):
            route_origin,route_destination=unknown_route.group(1),unknown_route.group(2)
    # A broad Chinese inland-delivery question refers to the stage, not just
    # fee descriptions containing the literal words 陆运.
    if '02' in all_stage and ('陆运' in low or '内陆运输' in low) and any(x in low for x in ('为什么','原因','为何','成本高','贵','解释')):
        fee=[x for x in fee if x!='haulage']
    if intent=='driver_explain' and '05' in all_stage and fee==['ocean freight']:
        fee=[]  # Sea / Freight stage question, not only lines named OCEAN FREIGHT
    if strict_fee_requested(query) == 'bill_of_lading':
        fee = ['b/l']
    return dict(specTokens=spec_tokens,routeOrigin=route_origin,routeDestination=route_destination,requestedMonth=requested_month,requestedYear=requested_year,dateField=date_field,query=query,low=low,stage=all_stage,shipment=shipment,suppliers=suppliers,fee=fee,codes=[s.upper() for s in codes],invoices=exact_invoice,containers=containers,locations=locations,basis=basis,metric=metric,intent=intent)

QUERY_ENGINE_VERSION = 'verified-data-query-2026-11-18-v37a'

_BOL_RE = re.compile(r'(?<![a-z0-9])(?:b\s*/\s*l|bl|bill\s+of\s+(?:lad(?:ing|en)|landing))(?![a-z0-9])|提单', re.I)
_TELEX_RE = re.compile(r'\btelex(?:\s+release)?\b|\btele-?release\b|电放', re.I)
_OTHER_DOCUMENT_RE = re.compile(r'\b(?:edi|smk|vgm|customs|certificate|documentation|manifest)\b', re.I)

def is_forwarding_fee(description):
    """Only a separately labeled forwarding charge, never a bundled quote with forwarding included."""
    label=re.sub(r'\s+', ' ', clean(description)).strip().casefold().lstrip('* ')
    direct=bool(re.match(r'^(?:forwarding|freight forwarding|货代|报关代理)(?:\b|\s)',label))
    bundle=bool(re.search(r'\b(?:inclusive of|includes?|bundled|lumpsum|all[ -]in|rates? include)\b',label))
    return direct and not bundle and not re.search(r'\s\+\s(?:customs|transport|haulage|ocean|documentation)',label)

def classify_document_fee(description):
    """Classify charge *line* descriptions, not broad 04A service names.

    Never infer the fee from `service`/`code`/`stage`: all 04A items share
    a documentation category, including separate telex and B/L fees.
    """
    label = re.sub(r'\s+', ' ', clean(description)).strip().casefold()
    bol = bool(_BOL_RE.search(label))
    # 'SERVICE FEE PER BL' is billed per B/L but is not a separately billed B/L issuance fee.
    if bol and re.search(r'^service\s+fees?\s+per\b',label):return 'other'
    if bol and re.search(r'\b(?:inclusive of|includes?|lumpsum|all[ -]in)\b',label):return 'mixed'
    if bol and re.search(r'\bforwarding\b',label):return 'mixed'
    telex = bool(_TELEX_RE.search(label))
    other = bool(_OTHER_DOCUMENT_RE.search(label))
    # 'B/L TELEX' denotes telex release, not separately billed B/L.
    if telex and (bol or other):
        return 'telex' if not other else 'mixed'
    if telex:
        return 'telex'
    if bol and other:
        return 'mixed'
    if bol:
        return 'bill_of_lading'
    return 'other'

def is_bill_of_lading_fee(description):
    return classify_document_fee(description) == 'bill_of_lading'

# V32: match fee-line meaning, never service-code labels, broad notes, or substrings in company names.
# Charge families must remain separate unless the user explicitly asks for multiple families.
FEE_FAMILY_PATTERNS = {
 'edi': r'(?<![a-z0-9])edi(?![a-z0-9])|electronic\s+data\s+interchange|electronic\s+declaration',
 'vgm': r'(?<![a-z0-9])vgm(?![a-z0-9])|verified\s+gross\s+mass',
 'declaration': r'\bdeclaration(?:\s+fees?|\s+charges?)?\b',
 'examination': r'\b(?:examination|inspection)(?:\s+fees?|\s+charges?)?\b',
 'depot gate': r'\b(?:depot\s+gate|gate\s+charges?|gate\s+fees?)\b',
 'wharfage': r'\bwharfage\b',
 'detention': r'\bdetention\b',
 'demurrage': r'\bdemurrage\b',
 'seal': r'\bseal\s+(?:fees?|charges?)\b',
 'permit': r'\bpermit\s+(?:fees?|charges?)\b',
 'handling': r'\bhandling(?:\s+fees?|\s+charges?)?\b',
 'transport': r'\b(?:transport(?:ation)?\s+(?:charges?|fees?)|trucking\s+fees?)\b',
 'documentation': r'\b(?:documentation\s+(?:fees?|charges?)|document\s+(?:fees?|charges?))\b',
 'thc': r'(?<![a-z0-9])thc(?![a-z0-9])|terminal\s+handling',
 'fumigation':r'\bfumigation\b',
 'ocean freight':r'\b(?:ocean|sea|marine)\s+freight\b',
 'crane':r'\b(?:crane|lifting)\b',
 'stuffing':r'(?<!un)\bstuffing\b',
 'unstuffing':r'\bunstuffing\b',
 'haulage':r'\b(?:haulage|low[ -]?loader|lowbed|trucking)\b',
 'customs':r'\b(?:customs\s+(?:clearance|processing|handling)|custom\s+clearance)\b',
 'sst':r'(?<![a-z0-9])sst(?![a-z0-9])|\bservice\s+tax\b',
 'storage':r'\b(?:storage|warehouse\s+(?:fees?|charges?|rental))\b',
 'insurance':r'\binsurance\b',
 'fuel surcharge':r'\b(?:fuel\s+surcharge|bunker\s+adjustment|baf)\b',
}

FEE_QUERY_PATTERNS = {
 'edi':r'(?<![a-z0-9])edi(?![a-z0-9])|electronic data interchange',
 'vgm':r'(?<![a-z0-9])vgm(?![a-z0-9])|verified gross mass',
 'declaration':r'\bdeclaration\b', 'examination':r'\b(?:examination|inspection)\b',
 'depot gate':r'\b(?:depot gate|gate charges?|gate fees?)\b',
 'wharfage':r'\bwharfage\b', 'detention':r'\bdetention\b','demurrage':r'\bdemurrage\b',
 'seal':r'\bseal\b','permit':r'\bpermit\b','handling':r'\bhandling\b',
 'transport':r'\b(?:transport|transportation)\b','documentation':r'\b(?:documentation|document fees?)\b',
 'thc':r'(?<![a-z0-9])thc(?![a-z0-9])|terminal handling',
 'fumigation':r'\bfumigation\b','ocean freight':r'\b(?:sea|ocean|marine)\s+freight\b',
 'crane':r'\b(?:crane|lifting)\b','stuffing':r'\bstuffing\b','unstuffing':r'\bunstuffing\b',
 'haulage':r'\b(?:haulage|low loader|lowbed|trucking)\b','customs':r'\b(?:customs|custom clearance)\b',
 'sst':r'(?<![a-z0-9])sst(?![a-z0-9])|service tax',
 'storage':r'\b(?:storage|warehouse fees?|warehouse rental)\b','insurance':r'\binsurance\b',
 'fuel surcharge':r'\b(?:fuel surcharge|bunker adjustment|baf)\b',
}
def fee_is_bundled(description):
    label=clean(description).casefold()
    # (?<![a-z]) instead of \b: OCR / Excel text like "1.1Inclusive of ..." has no word boundary.
    return bool(re.search(r'(?<![a-z])(?:inclusive of|includes?|bundled|lump[ -]?sum|all[ -]in|rates? include|included in)\b',label))

def fee_label_matches(description, kind):
    label=clean(description).casefold()
    if kind=='b/l':return is_bill_of_lading_fee(label)
    if kind=='telex release':return classify_document_fee(label)=='telex'
    if kind=='forwarding':return is_forwarding_fee(label)
    pattern=FEE_FAMILY_PATTERNS.get(kind)
    if pattern is None or fee_is_bundled(label):return False
    return bool(re.search(pattern,label,re.I))

def strict_fee_requested(question):
    """Conservative query contract for requests explicitly naming B/L charges.

    Querying *both* B/L and Telex deliberately stays in multi-fee mode;
    B/L alone must never return telex or documentation bundles.
    """
    low = clean(question).casefold()
    if not _BOL_RE.search(low):
        return None
    if _TELEX_RE.search(low) or re.search(r'\b(?:all document(?:ation)?|all 04a|all export)\b',low):
        return None
    return 'bill_of_lading'

def select(records, p):
    selected=[]
    for r in records:
        if p['stage'] and clean(r.get('stage')) not in p['stage']:continue
        if p['shipment'] and clean(r.get('shipment')) not in p['shipment']:continue
        if p['invoices'] and clean(r.get('invoiceRef')) not in p['invoices']:continue
        if p['codes'] and clean(r.get('code')).upper() not in p['codes']:continue
        if p.get('specTokens'):
            anchors=r.get('anchors') if isinstance(r.get('anchors'),dict) else {}
            excel_source=r.get('excelSource') if isinstance(r.get('excelSource'),dict) else {}
            tokens=' | '.join(clean(v).upper() for v in (
                r.get('container'),r.get('equipmentDisplay'),
                anchors.get('vehicleRatedTonnage'), anchors.get('vehicleLengthFt'),
                excel_source.get('tonnage'),excel_source.get('vehicle_specs'),
                excel_source.get('length_ft'),excel_source.get('equipment')))
            compact_specs=re.sub(r'\s+','',tokens)
            if not all(re.search(r'(?<![A-Z0-9])'+re.escape(token)+r'(?![A-Z0-9])',compact_specs) for token in p['specTokens']):continue
        if p['containers'] and clean(r.get('container')) not in p['containers']:continue
        if p.get('routeOrigin') or p.get('routeDestination'):
            if p.get('routeOrigin') and p['routeOrigin'] not in clean(r.get('origin') or r.get('sourceFrom')).casefold():continue
            if p.get('routeDestination') and p['routeDestination'] not in clean(r.get('dest') or r.get('sourceTo')).casefold():continue
        elif p['locations']:
            # A non-directional location query matches any mentioned place; two locations require both.
            route=(' '.join(clean(r.get(k)) for k in ('origin','dest','sourceFrom','sourceTo'))).casefold()
            if not all(city in route for city in p['locations']):continue
        if p['basis'] and clean(r.get('basis'))!=p['basis']:continue
        if p.get('requestedMonth') or p.get('requestedYear'):
            ds=clean(r.get('invoiceDate') if r.get('basis')=='ACTUAL' else r.get('quoteDate'))
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',ds): continue
            if p.get('requestedYear') and int(ds[:4])!=p['requestedYear']:continue
            if p.get('requestedMonth') and int(ds[5:7])!=p['requestedMonth']:continue
        if p['suppliers'] and not any(x.casefold() in (clean(r.get('supplier'))+' '+clean(r.get('supplierFull'))).casefold() for x in p['suppliers']):continue
        if p['fee']:
            # Match the actual charge description, not a broad category such as
            # "Export documents / B/L / EDI", which can contain unrelated fees.
            detail=clean(r.get('description') or r.get('displayDescription')).casefold()
            matching=[fee_label_matches(detail,token) for token in p['fee']]
            if not any(matching):continue
        if p['intent']=='missing_date':
            date=clean(r.get('invoiceDate'))
            if re.fullmatch(r'20\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])',date):continue
            if re.search(r'\b(?:priced|monetary|with\s+(?:net|amount|price))\b',p['low']) and val(r.get('netRM')) is None:continue
        if p['intent']=='missing' and val(r.get(CURRENCY_FIELDS[p['metric']])) is not None:continue
        selected.append(r)
    return selected

def summarise(rows,metric):
    key=CURRENCY_FIELDS.get(metric,'netRM')
    # Tax-only aggregate lines remain traceable but must not inflate operational costs.
    operational=[r for r in rows if not(r.get('excludeOperationalCost') or r.get('statutoryNotOperational'))]
    num=[val(r.get(key)) for r in operational]
    known=[x for x in num if x is not None]
    return {'lines':len(rows),'operationalLines':len(operational),'excludedNonOperational':len(rows)-len(operational),'priced':len(known),'missing':len(operational)-len(known),'amount':round(sum(known),2) if known else None,'amountDisplay':money(sum(known)) if known else 'Not available'}

def source_item(r):
    return {'id':r.get('id'),'shipment':r.get('shipment'), 'supplier':r.get('supplier'),
      'description':r.get('displayDescription') or r.get('description'),'stage':r.get('stage'),
      'feeType':'bill_of_lading' if is_bill_of_lading_fee(clean(r.get('description') or r.get('displayDescription'))) else None,
      'stageName':STAGES.get(clean(r.get('stage')),clean(r.get('stage'))),'code':r.get('code'),
      'basis':r.get('basis'),'netRM':val(r.get('netRM')),'sstRM':val(r.get('sstRM')),
      'grossRM':val(r.get('grossRM')),'invoiceRef':r.get('invoiceRef'),
      'invoiceDate':fmt_date(r.get('invoiceDate')),'serviceDate':fmt_date(r.get('serviceDate')),
      'deliveryDate':fmt_date(r.get('deliveryDate')),'arrivalDate':fmt_date(r.get('arrivalDate')),
      'quoteDate':fmt_date(r.get('quoteDate')),'sourceDocument':r.get('sourceDocument'),
      'sourcePages':r.get('sourcePages'),'auditStatus':r.get('auditStatus'),
      'bundled':bool(r.get('bundledPrimaryAttribution')),
      'excluded':bool(r.get('excludeOperationalCost') or r.get('statutoryNotOperational'))}



def _comparison_key(row):
    """Comparable fee identity. A shipment/equipment context is not a billing UOM."""
    def norm(value):
        return re.sub(r'\s+', ' ', clean(value).casefold()).strip()
    equip=clean(row.get('equipmentDisplay') or row.get('equipmentContext') or row.get('container'))
    status=clean(row.get('equipmentEvidence')).upper()
    # Context inferred across mixed containers is not strong enough to rank vendors.
    if 'MIXED' in status or 'NOT VERIFIED' in equip.upper() or 'MULTIPLE' in equip.upper():equip=''
    fee=norm(row.get('displayDescription') or row.get('description'))
    # Compare the fee itself, not broad stage names that cover unrelated work.
    fee=re.sub(r'[^a-z0-9]+',' ',fee).strip()
    unit=norm(row.get('uom'))
    return (norm(row.get('shipment')),norm(row.get('origin')),norm(row.get('dest')),norm(equip),fee,unit)

def _decision_support(rows, p, stats):
    """Conservative, auditable recommendations without invented prices or vendor rankings.
    A rule-based decision layer, not a general-purpose LLM.
    """
    intent=p['intent']
    quoted=[r for r in rows if clean(r.get('basis'))=='QUOTED']
    actual=[r for r in rows if clean(r.get('basis'))=='ACTUAL']
    recommendation=''
    why=[]
    next_steps=[]
    confidence='Needs validation'
    comparison=[]
    if not rows:
        return {'headline':'No supported decision yet','recommendation':'No matching evidence was found. Refine the project, fee or supplier before comparing prices.', 'confidence':'Insufficient evidence','why':[], 'nextSteps':['Choose one shipment or route and one fee type.','Check whether the source invoices exist in the database.'],'comparisons':[]}
    if intent=='compare':
        bins=defaultdict(lambda: defaultdict(list))
        for r in quoted:
            if r.get('excludeOperationalCost') or r.get('statutoryNotOperational'):continue
            key=_comparison_key(r)
            qty=val(r.get('quantity')); net=val(r.get('netRM'))
            if not all(key) or qty is None or qty<=0 or net is None:continue
            vendor=clean(r.get('supplierFull') or r.get('supplier'))
            if vendor:bins[key][vendor].append(r)
        candidates=[]
        for key,vendors in bins.items():
            if len(vendors)<2:continue
            # Prevent duplicate lines from multiple quote variants for one supplier being summed.
            if any(len({clean(x.get('invoiceRef')) for x in vs})>1 for vs in vendors.values()):continue
            entries=[]
            for vendor,items in vendors.items():
                q=sum(val(x.get('quantity')) for x in items)
                net=sum(val(x.get('netRM')) for x in items)
                if q>0:entries.append({'supplier':vendor,'perUnit':round(net/q,2),'quantity':q,'total':round(net,2),'evidenceIds':[x.get('id') for x in items]})
            if len(entries)<2:continue
            entries.sort(key=lambda x:x['perUnit'])
            diff=entries[-1]['perUnit']-entries[0]['perUnit']
            candidates.append((diff,key,entries))
        if candidates:
            candidates.sort(key=lambda x:x[0],reverse=True)
            diff,key,entries=candidates[0]
            comparison=entries[:8]
            recommendation=f"For the comparable quoted fee '{key[4]}', {entries[0]['supplier']} has the lowest recorded unit rate ({money(entries[0]['perUnit'])} per {key[5].upper()})."
            why=[f"Project {key[0]}; origin → destination: {key[1]} → {key[2]}; equipment: {key[3]}; same fee and billing unit.",f"Observed unit-rate gap: {money(diff)} versus {entries[-1]['supplier']} in this matched group."]
            if len({round(x['quantity'],6) for x in entries})>1:
                why.append('Quantities differ; bulk discounts and minimum charges can affect the final vendor choice.')
            confidence='Conditional comparison'
            next_steps=['Verify identical inclusions, exclusions, validity and delivery terms from the original quotations.','Compare full landed cost for the SAME requested quantity before seeking management approval.','Keep these QUOTED figures separate from ACTUAL invoices.']
        else:
            recommendation='Do not select a cheapest supplier from these results yet. No sufficiently comparable fee-level quotations from two suppliers were found.'
            why=['A reliable unit comparison needs matching route, equipment, charge description and billing UOM, with positive quantity and NET price.']
            confidence='Insufficient comparable quotes'
            next_steps=['Filter to one origin → destination lane and a specific fee.', 'Confirm equipment size, Quantity and UOM for each vendor.', 'Request equivalent scope quotations if fewer than two matching suppliers remain.']
    elif intent=='trend':
        dated=defaultdict(list)
        for r in actual:
            d=clean(r.get('invoiceDate')); net=val(r.get('netRM'))
            if re.fullmatch(r'20\d{2}-\d{2}-\d{2}',d) and net is not None and not (r.get('excludeOperationalCost') or r.get('statutoryNotOperational')):dated[d[:7]].append(r)
        months=sorted(dated)
        if len(months)>1:
            first,last=months[0],months[-1]
            a=sum(val(x.get('netRM')) for x in dated[first]); b=sum(val(x.get('netRM')) for x in dated[last]); delta=b-a
            recommendation=f"Recorded ACTUAL NET moved from {money(a)} ({first}) to {money(b)} ({last}), a change of {money(abs(delta))} {'up' if delta>0 else 'down' if delta<0 else 'with no net change'}."
            why=['These are month totals for matching records, not proof that the unit price changed.','Shipment count, container mix, route and volume may differ between months.']
            confidence='Directional only'
            next_steps=['Filter to the same route, fee and equipment type to compare pricing.', 'Compare documented fee quantity and NET per unit for each month.', 'Investigate changes in volume before challenging a supplier rate.']
        else:
            recommendation='There is not enough dated ACTUAL history to infer a month-to-month trend.'
            next_steps=['Use a wider date range with at least two months.','Ensure the invoice dates, route and fee quantities are recorded.']
            confidence='Insufficient history'
    elif intent in ('total','breakdown','stage_overview','rank','lookup','evidence','count','missing','date'):
        if len({clean(r.get('shipment')) for r in rows})>1:
            recommendation='Use this result to locate costs, not to approve a supplier: it covers multiple projects or shipments.'
            why=['Mixed project totals are not a like-for-like rate benchmark.']
            next_steps=['Select one project or lane before making a purchasing decision.','Inspect the highest relevant fee lines and verify their invoice references.']
        elif actual:
            recommendation=f"The selected ACTUAL operational NET is {stats['ACTUAL']['amountDisplay']}. Use the fee lines below to identify the main cost drivers; do not treat this as a supplier quote."
            next_steps=['Check any unusually large line against its original invoice.','Compare a matching fee against a same-lane quotation before negotiating.']
        else:
            recommendation='Only quotation evidence is available for this selection. Review the scope and choose a comparable scenario before approval.'
            next_steps=['Confirm rate basis, validity and exclusions.','Obtain supplier confirmation and management approval before adding the selected quote.']
        confidence='Evidence-based summary'
    else:
        recommendation='Narrow the search to a specific supplier, fee or shipment to get a decision-grade comparison.'
        next_steps=['Specify the target route and fee type.']
    missing=sum(1 for r in rows if val(r.get('netRM')) is None)
    if missing:
        why.append(f'{missing} matched fee lines have no usable NET amount; they were not counted as RM0.')
    if any('REVIEW' in clean(r.get('auditStatus')).upper() or 'NOT_DIRECTLY_VERIFIED' in clean(r.get('auditStatus')).upper() for r in rows):
        next_steps.append('Check original PDF evidence for fee lines flagged as not independently verified.')
    return {'headline':'Decision support','recommendation':recommendation,'confidence':confidence,'why':why[:3],'nextSteps':list(dict.fromkeys(next_steps))[:4], 'comparisons':comparison}

def _answer_core(question, records, selected_ids=None):
    # Normalize common conversational phrasings without changing fee evidence.
    original_question=question
    question=re.sub(r'\bfee\s+lines\b','fees',question,flags=re.I)
    if re.fullmatch(r'\s*list\s+all\s+fees\s*[?.!]?\s*',question,re.I):question='Show all fees'
    if re.match(r'^\s*what\s+are\s+.+\s+fees\s*[?.!]?\s*$',question,re.I):
        question=re.sub(r'^\s*what\s+are\s+','Show ',question,flags=re.I)
    p=parse_query(question,records)
    p['query']=original_question
    active=[r for r in records if not r.get('_archived')]
    if selected_ids is not None:
        ids={str(x) for x in selected_ids}
        active=[r for r in active if str(r.get('id')) in ids]
    rows=select(active,p)
    # Specific but unrecognized fee names must not silently fall back to every
    # charge in a recognized stage.  Only an explicitly broad stage request
    # (e.g. 'List all Port A fees') is allowed to return the whole stage.
    if p['intent']=='lookup' and p['stage'] and not p['fee'] and re.search(r'\bfees?\b|收费|费用',p['low']):
        remainder=p['low']
        for phrase in ('port a','port b','origin port','destination port','export port','import port',
                       'all','show','list','find','give','me','the','every','fees','fee','charges',
                       'charge','costs','cost','of','for','in','on','at','from','stage','records','record','actual','quoted'):
            remainder=re.sub(r'(?<![a-z0-9])'+re.escape(phrase)+r'(?![a-z0-9])',' ',remainder)
        remainder=re.sub(r'\b0?[1-9]\b|\b10\b|[^a-z\u4e00-\u9fff]+',' ',remainder).strip()
        # Unknown descriptors are not evidence of a match.
        if remainder:
            rows=[]
    # A vague cost/count question about unrelated subjects must not produce
    # a convincing looking sum of all company fee lines.
    if p['intent'] not in ('trend','stage_overview','compare','driver_explain','rank','breakdown','missing_date') and not any((p.get('stage'),p.get('shipment'),p.get('suppliers'),p.get('fee'),
                p.get('codes'),p.get('invoices'),p.get('containers'),
                p.get('locations'),p.get('routeOrigin'),p.get('routeDestination'),
                p.get('specTokens'),p.get('requestedMonth'),p.get('requestedYear'))):
        generic=re.compile(r'\b(?:total|sum|all|overall|monthly|company|our|logistics|fees?|charges?|costs?|spend|spending|records?|invoices?|actual|quoted|quotation|suppliers?|stages?|data|amounts?|net|gross|price|how|much|many|what|which|who|is|are|has|there|of|the|in|a|an|to|for|show|list|give|me|please|does|did|with|average|mean|top|highest|lowest|most|by|per|on|every|across|from|and|their|do|we|have|missing|without|source|evidence|project|numbers?|alternatives?|cheapest|were|2026|2025)\b', re.I)
        remaining=re.sub(r'[^a-z ]',' ',generic.sub(' ',p['low'])).strip()
        if p['metric']=='sst':remaining=re.sub(r'\bsst\b','',remaining).strip()
        if remaining:
            rows=[]
    # Unrecognized queries must not silently return the entire database.
    has_explicit_filter=any(p[k] for k in ('stage','shipment','suppliers','fee','codes','invoices','containers','locations','routeOrigin','routeDestination','specTokens'))
    broad_intents=('missing','missing_date','stage_overview','count','compare','trend','rank','date','breakdown','total','evidence','unit_price','average_fee','driver_explain')
    if not has_explicit_filter and p['intent']=='lookup' and not (p.get('requestedMonth') or p.get('requestedYear')):
        q=p['low']
        # Match genuinely mentioned fee / route terms if present; otherwise refuse rather than pretend all fees match.
        words=[w for w in re.findall(r'[a-z]{4,}',q) if w not in {'show','find','what','about','please','have','from','with','fees','fee','charges','charge','cost','give','list','much','many','data','your','would','could','tell','there','does','information','details','explain','quoted','quotation','actual','source','sources'}]
        if words:
            rows=[r for r in rows if all(w in ' '.join(clean(r.get(k)) for k in ('description','displayDescription','service','shipment','supplier','origin','dest','invoiceRef')).lower() for w in words)]
        elif q not in ('all fees','show all fees','all records','show all records','fees','help') and not p['basis']:
            rows=[]
    if re.search(r'\b(?:missing|without|no)\s+project\s*(?:number|no)?s?\b|缺少项目编号|没有项目编号', p['low']):
        rows=[r for r in rows if not clean(r.get('shipment') or r.get('projectNo')) or clean(r.get('shipment') or r.get('projectNo')).casefold() in ('unknown','not supplied','unspecified project','not recorded')]
    all_bases={'ACTUAL': [r for r in rows if r.get('basis')=='ACTUAL'], 'QUOTED':[r for r in rows if r.get('basis')=='QUOTED']}
    metric=p['metric']
    stats={k:summarise(v,metric) for k,v in all_bases.items()}
    total=summarise(rows,metric)
    warnings=[]
    if any(r.get('sourceType') == 'EXCEL' or r.get('excelSource') for r in rows):
        warnings.append('Excel Analysis / Daily Update may contain overlapping transport entries. Source-row sums are not certified deduplicated company expenses.')
    quotes={clean(r.get('shipment')) for r in all_bases['QUOTED']}
    if len(quotes)>1: warnings.append('Multiple quotation scenarios are included. Competing quotations must not be added together as one shipment cost.')
    if any(r.get('bundledPrimaryAttribution') for r in rows):warnings.append('Some charges are bundled or lump-sum allocations. They are grouped under a main stage for display only and should not be treated as pure stage cost.')
    if any(r.get('excludeOperationalCost') or r.get('statutoryNotOperational') for r in rows):warnings.append('Some tax or non-operational items are present in the source records. Operational cost analysis flags them separately and does not treat them as pure service cost.')
    if total['missing']:warnings.append(f"There are currently {total['missing']} records without a usable {metric.upper()} amount. Missing values are not treated as RM0.")
    if selected_ids is not None:warnings.append('This answer is limited by the current website filters. Reset filters if you want to search all records.')
    if rows and any('NOT_DIRECTLY_VERIFIED' in clean(r.get('auditStatus')) or 'REVIEW' in clean(r.get('auditStatus')) for r in rows):warnings.append('Some lines are not independently verified at fee-line level. Check original invoice or comparison file before making a financial decision.')
    def group(key, subset, max_items=12):
        if key=='stage' and len({r.get('basis') for r in subset})>1:
            return ([dict(item,name=basis+' · '+item['name']) for basis in ('ACTUAL','QUOTED') for item in group('stage',[r for r in subset if r.get('basis')==basis],max_items=8)])[:max_items]
        buckets=defaultdict(list)
        for r in subset:buckets[clean(r.get(key)) or 'Not recorded'].append(r)
        out=[]
        for name,part in buckets.items():
            item={'name':name, **summarise(part,metric)}
            if key=='stage':item['name']=name+' · '+STAGES.get(name,name)
            out.append(item)
        out.sort(key=lambda x:(x['amount'] is None,-(x['amount'] or 0),-x['lines']))
        return out[:max_items]
    title='Logistics Journey · AI Search'
    chart=[]
    overview=[]
    if not rows:
        narrative='No matching record or supported query interpretation was found in the local logistics database. No amounts have been estimated. Try a shipment ID (e.g. MP0776T), a stage (e.g. Port A) or a specific fee name (e.g. B/L fee). For external information select Live web mode.' 
    elif p['intent']=='driver_explain':
        title='Cost Driver Analysis · Source Evidence'
        actual=all_bases['ACTUAL']
        priced=[r for r in actual if val(r.get('netRM')) is not None and not(r.get('excludeOperationalCost') or r.get('statutoryNotOperational'))]
        charge_totals=defaultdict(lambda: [0.0,0])
        supplier_totals=defaultdict(lambda: [0.0,0])
        route_totals=defaultdict(lambda: [0.0,0])
        for r in priced:
            label=clean(r.get('service')) or clean(r.get('code')) or clean(r.get('description')) or 'Unclassified charge'
            charge_totals[label][0]+=val(r.get('netRM'));charge_totals[label][1]+=1
            supplier=clean(r.get('supplier')) or 'Supplier not recorded'
            supplier_totals[supplier][0]+=val(r.get('netRM'));supplier_totals[supplier][1]+=1
            origin=clean(r.get('origin'));dest=clean(r.get('dest'))
            if origin and dest:route_totals[origin+' → '+dest][0]+=val(r.get('netRM'));route_totals[origin+' → '+dest][1]+=1
        best=lambda d:sorted(d.items(),key=lambda x:x[1][0],reverse=True)[:6]
        chart=[{'name':name,'lines':qty,'amount':round(amount,2),'amountDisplay':money(amount)} for name,(amount,qty) in best(charge_totals)]
        amount=sum(val(r.get('netRM')) for r in priced)
        topcharges=best(charge_totals); topsuppliers=best(supplier_totals);toproutes=best(route_totals)
        narrative=(f'Observed {len(actual)} ACTUAL fee source records in this scope; {len(priced)} have usable operational NET amounts, totaling {money(amount)}. '
          + ('Highest contributing service group: '+topcharges[0][0]+' '+money(topcharges[0][1][0])+'. ' if topcharges else '')
          + ('Largest recorded supplier total: '+topsuppliers[0][0]+' '+money(topsuppliers[0][1][0])+'. ' if topsuppliers else '')
          + ('Largest lane in this selection: '+toproutes[0][0]+' '+money(toproutes[0][1][0])+'. ' if toproutes else '')
          + 'These describe which recorded charges contribute to the total, NOT why a supplier rate is intrinsically high. To establish the cause, compare the same origin → destination, load/tonnage, equipment length, fee scope and billing UOM across dates and suppliers.')
        warnings.append('A high aggregate may reflect more shipments, different routes, higher quantities or duplicated Excel sources; recorded totals alone do not establish a rate increase.')
    elif p['intent']=='date':
        title='Date and source document lookup'
        dates=defaultdict(int)
        for r in rows:
            date=clean(r.get(p['dateField']))
            if date:dates[date]+=1
        chart=[{'name':fmt_date(k),'lines':n,'amount':n,'amountDisplay':str(n)+' fee lines'} for k,n in sorted(dates.items())[:18]]
        narrative=f"Found {len(rows)} related fee records. Date field: {p['dateField']}. Of these, {sum(1 for r in rows if r.get(p['dateField']))} have a recorded value. Each chart bar is a record count, NOT a currency amount. Missing dates remain unknown, never inferred from another date field."
    elif p['intent']=='average_fee':
        title='Average Recorded Fee Amount'
        chart=[]
        for basis in ('ACTUAL','QUOTED'):
            subset=[r for r in rows if r.get('basis')==basis and val(r.get('netRM')) is not None and not (r.get('excludeOperationalCost') or r.get('statutoryNotOperational'))]
            if subset:
                avg=sum(val(r.get('netRM')) for r in subset)/len(subset)
                chart.append({'name':basis,'lines':len(subset),'amount':round(avg,2),'amountDisplay':money(avg)+' per fee line'})
        narrative='Average recorded NET per priced fee line (not a billing-unit rate): '+('; '.join(x['name']+' '+x['amountDisplay'] for x in chart) if chart else 'not available')+'. This can mix different fee types and sizes; it must NOT be used to compare supplier rates.'
    elif p['intent']=='unit_price':
        title='Unit Price / Average Analysis'
        # A per-unit price is meaningful only for a consistent billed UOM.
        from collections import Counter
        valid=[r for r in rows if val(r.get('netRM')) is not None and val(r.get('quantity')) is not None and val(r.get('quantity'))>0 and clean(r.get('uom')) and not(r.get('excludeOperationalCost') or r.get('statutoryNotOperational'))]
        by_uom=defaultdict(list)
        for r in valid:
            # Group only genuinely comparable fee lines; a shared UOM is not
            # enough to justify blending trucking, B/L and forwarding rates.
            identity=_comparison_key(r)
            by_uom[(clean(r.get('basis')),clean(r.get('uom')).upper(),*identity)].append(r)
        chart=[]
        for (basis,unit,*identity),part in sorted(by_uom.items()):
            amount=sum(val(r.get('netRM')) for r in part); qty=sum(val(r.get('quantity')) for r in part)
            chart.append({'name':basis+' · '+(identity[4] or 'Unspecified charge')+' · '+unit,'lines':len(part),'amount':round(amount/qty,2), 'amountDisplay':money(amount/qty)+' per '+unit})
        if not chart:
            narrative='No supported unit price can be calculated from these records. NET, positive quantity, and a documented billing UOM are required.'
        elif len(chart)>1:
            narrative=f'{len(chart)} separate pricing groups were found. The per-unit calculations are grouped by project, lane, supplier, equipment, fee description, and UOM. There is no single meaningful unit rate for this mixed selection; narrow your question to one fee and supplier.'
        else:
            narrative=f"Recorded weighted unit rate: {chart[0]['amountDisplay']} across {chart[0]['lines']} matched lines. This is total NET divided by total billing quantity, not the arithmetic mean of fee-line rates. Compare only identical service scope and route."
    elif p['intent']=='stage_overview':
        title='All 8 Logistics Journey Stages'
        chart=[{'name':stage+' · '+STAGES[stage], 'lines':sum(r.get('stage')==stage for r in rows),'amount':sum(r.get('stage')==stage for r in rows),'amountDisplay':str(sum(r.get('stage')==stage for r in rows))+' fee lines'} for stage in STAGES]
        narrative='The complete journey includes 01 Factory / Packing, 02 Inland Delivery, 03 Temporary Store, 04 Port A / Export, 05 Sea / Freight, 06 Port B / Import, 07 Destination Delivery, and 08 Site Operations. The cost distribution below comes from the current matched data and does not mean every stage happened in every shipment.'
    elif p['intent']=='missing_date':
        title='Missing Invoice Date Investigation'
        chart=group('stage',rows)
        narrative=(f'{len(rows)} matching ACTUAL fee lines have no usable invoice date. '
                   'These entries remain in monetary totals when NET exists, but cannot be placed on an invoice-month chart. '
                   'Do not infer invoice date from service date or delivery date; verify the original source document.')
    elif p['intent']=='missing':
        title='Missing Amount Investigation'
        chart=group('stage',rows)
        narrative=f"Found {len(rows)} fee lines without a usable {metric.upper()} amount. Missing amounts are not zero and must be checked against source documents before making a cost decision."
    elif p['intent']=='count':
        title='Fee count lookup'
        chart=group('stage',rows)
        narrative=f"There are {len(rows)} matching fee records: {stats['ACTUAL']['lines']} Actual and {stats['QUOTED']['lines']} Quotation lines."
    elif p['intent']=='compare':
        title='Stage / Supplier Cost Comparison'
        buckets=defaultdict(list)
        for r in rows:
            buckets[f"{r.get('basis','')} · {r.get('shipment','')} · {r.get('supplier','')}"].append(r)
        chart=sorted([{'name':key, **summarise(part,metric)} for key,part in buckets.items()],key=lambda x: -(x['amount'] or 0))[:16]
        narrative=f"Found {len(rows)} fees under the current conditions. Results below are grouped independently by Actual/Quotation, Shipment, and Supplier. Different routes, sizes, or scopes cannot be judged as cheaper on a like-for-like basis without careful comparison."
    elif p['intent']=='trend':
        title='Monthly Cost Trend'
        buckets=defaultdict(list)
        for r in rows:
            d=clean(r.get('invoiceDate') if r.get('basis')=='ACTUAL' else r.get('quoteDate'))
            if re.fullmatch(r'20\d{2}-(?:0[1-9]|1[0-2])-[0-3]\d', d):buckets[d[:7]].append(r)
        chart=[{'name':k+' · '+basis,**summarise([r for r in v if r.get('basis')==basis],metric)} for k,v in sorted(buckets.items()) for basis in ('ACTUAL','QUOTED') if any(r.get('basis')==basis for r in v)]
        dated_actual=[(month,sum(val(r.get('netRM')) or 0 for r in dated_rows if r.get('basis')=='ACTUAL' and not (r.get('excludeOperationalCost') or r.get('statutoryNotOperational')))) for month,dated_rows in sorted(buckets.items())]
        dated_actual=[(month,total) for month,total in dated_actual if any(r.get('basis')=='ACTUAL' for r in buckets[month])]
        narrative=(f"{len(dated_actual)} dated Actual months and {len(chart)} source/month combinations in this selection. "
                   'Undated fees are excluded from the monthly chart, not the overall total. Actual and Quoted are calculated separately. ')
        if dated_actual:
            peak=max(dated_actual,key=lambda x:x[1])
            narrative+=f"Highest recorded Actual month: {peak[0]} with {money(peak[1])} NET. "
            if len(dated_actual)>1:
                prior,last=dated_actual[-2:]
                delta=last[1]-prior[1]
                narrative+=f"Latest {prior[0]} → {last[0]} change in recorded Actual NET: {'+' if delta>=0 else '-'}{money(abs(delta))}. "
        narrative+='These are recorded source totals, not proof of a supplier rate change or deduplicated financial spend.' 
    elif p['intent']=='rank' and re.search(r'\bsuppliers?\b|供应商',p['low']):
        title='Highest Recorded Supplier Cost'
        chart=group('supplier',all_bases['ACTUAL'] if p['basis']!='QUOTED' else all_bases['QUOTED'],max_items=20)
        narrative='Supplier ranking by total recorded NET amount in the selected scope, not by comparable unit price. Shipment mix and invoice duplication can change this ranking. Compare like-for-like routes and quantities before choosing a supplier.'
    elif p['intent']=='rank':
        title='Highest Cost Fee Lines'
        sorted_rows=sorted([r for r in rows if not(r.get('excludeOperationalCost') or r.get('statutoryNotOperational'))],key=lambda r:val(r.get(CURRENCY_FIELDS[metric])) if val(r.get(CURRENCY_FIELDS[metric])) is not None else float('-inf'),reverse=True)
        chart=[{'name':clean(r.get('shipment'))+' · '+clean(r.get('description'))[:48],'amount':val(r.get(CURRENCY_FIELDS[metric])),'amountDisplay':money(val(r.get(CURRENCY_FIELDS[metric]))),'id':r.get('id')} for r in sorted_rows[:10]]
        narrative=f"This shows the top individual fee lines ranked by {metric.upper()} RM. These are single fee-line amounts, not the full shipment cost."
    elif p['intent']=='evidence':
        title='Invoice & Evidence Lookup'
        chart=group('sourceDocument',rows)
        narrative=f"Found {len(rows)} fee lines matching the evidence-related keywords. Open a record below to see Invoice Ref, source page, and audit status. Matching an invoice total does not guarantee every fee line has been independently certified."
    elif p['intent']=='breakdown':
        title='Stage Cost Breakdown'
        chart=[]
        for basis in ('ACTUAL','QUOTED'):
            for part in group('stage',all_bases[basis], max_items=8):
                part['name']=basis+' · '+part['name']
                chart.append(part)
        narrative=f"Found {len(rows)} fees distributed across the eight stages. Actual and Quotation are calculated separately, and bundled costs are not duplicated across multiple stages."
    elif p['intent']=='total':
        title='Cost Summary'
        chart=group('stage',rows)
        narrative=f"Matched {len(rows)} fee lines. Actual {metric.upper()}: {stats['ACTUAL']['amountDisplay']} ({stats['ACTUAL']['priced']} of {stats['ACTUAL']['lines']} lines have amounts). Quotation {metric.upper()} covers {stats['QUOTED']['lines']} lines and must be reviewed by scenario."
    else:
        title='Fee / Service Lookup'
        chart=group('stage',rows)
        narrative=f"Found {len(rows)} matching records across {len({r.get('stage') for r in rows})} stages. Open a fee to inspect amount, dates, original invoice reference, and source page."
    # Prioritize meaningful evidence, with missing values still visible, and source pages.
    matches=rows
    if p['intent']=='rank':matches=sorted([r for r in rows if not(r.get('excludeOperationalCost') or r.get('statutoryNotOperational'))],key=lambda r:val(r.get(CURRENCY_FIELDS[metric])) if val(r.get(CURRENCY_FIELDS[metric])) is not None else float('-inf'),reverse=True)
    else:matches=sorted(rows,key=lambda r:(r.get('basis')!='ACTUAL',r.get('shipment',''),r.get('stage','')))
    show_all=bool(re.search(r'\b(?:list|show|display)\s+all\b|全部|所有|列出全部',p['low']))
    if len(matches)>35 and not show_all and strict_fee_requested(p['query']) is None: warnings.append('The panel below shows at most 35 representative records, while all totals are still calculated from the full matched set.')
    if len({clean(r.get('shipment')) for r in rows})>1:
        warnings.append('Multiple shipments or routes are included. Cross-project totals are only statistics for the current filter scope, not the full cost of a single project.')
    if p['basis'] is None and stats['ACTUAL']['lines'] and stats['QUOTED']['lines']:
        warnings.insert(0,'Actual and Quotation are different record types and should not be added together as one real cost.')
    if rows and p['intent'] in ('total','breakdown','compare','trend','rank'):
        narrative+=' Amount basis: '+metric.upper()+' RM. The Actual amount is '+stats['ACTUAL']['amountDisplay']+' across '+str(stats['ACTUAL']['priced'])+' priced Actual lines.'
        if stats['QUOTED']['lines']:
            narrative+=' The '+str(stats['QUOTED']['lines'])+' quotation fee lines are alternatives, not additional expenses.'
    if p['intent']=='date' and not any(r.get(p['dateField']) for r in rows):
        warnings.insert(0,'No populated dates were found for the requested date type. Do not substitute invoice dates for service, delivery, or arrival dates.')
    if p['intent']=='compare' and len({r.get('shipment') for r in rows})>1:
        warnings.insert(0,'This is NOT a like-for-like supplier ranking. Select a single route/shipment and comparable equipment size and scope before deciding which vendor is cheaper.')
    scenarios=group('shipment',all_bases['QUOTED'],max_items=40) if all_bases['QUOTED'] else []
    evidence_stats={'invoiceRefs':len({clean(r.get('invoiceRef')) for r in rows if clean(r.get('invoiceRef'))}), 'sourceDocuments':len({clean(r.get('sourceDocument')) for r in rows if clean(r.get('sourceDocument'))}), 'withInvoiceDate':sum(bool(r.get('invoiceDate')) for r in rows), 'withServiceDate':sum(bool(r.get('serviceDate')) for r in rows), 'withDeliveryDate':sum(bool(r.get('deliveryDate')) for r in rows), 'withArrivalDate':sum(bool(r.get('arrivalDate')) for r in rows)}
    findings=[]
    if rows:
        findings.append(f"Matched {len(rows)} fee lines across {len({clean(r.get('shipment')) for r in rows})} shipments and {len({clean(r.get('stage')) for r in rows})} stages.")
    if stats['ACTUAL']['lines']:
        findings.append(f"Actual operational {metric.upper()} value: {stats['ACTUAL']['amountDisplay']}; amount coverage {stats['ACTUAL']['priced']} / {stats['ACTUAL']['operationalLines']} operational lines.")
    if stats['QUOTED']['lines']:
        findings.append(f"Quotation options: {len({clean(r.get('shipment')) for r in all_bases['QUOTED']})} distinct shipment / supplier scenarios, covering {stats['QUOTED']['lines']} quoted lines. Never sum competing options.")
    if p['intent']=='date':
        populated=sum(bool(r.get(p['dateField'])) for r in rows)
        findings.append(f"The requested {p['dateField']} field is populated for {populated} / {len(rows)} matched lines. Other date fields are not substitutes.")
    if p['intent']=='compare':
        findings.append('Supplier prices require matching route, cargo dimensions, service scope, dates, and tax basis before ranking.')
    if any('NOT_DIRECTLY_VERIFIED' in clean(r.get('auditStatus')) for r in rows):
        findings.append('Some quoted fee lines still lack independent source-line verification; open the evidence records for confirmation.')
    # Answer comparisons with an auditable table, even when no like-for-like vendor quotations exist.
    # Stage totals are descriptives, not interchangeable supplier price quotes.
    comparison_table=[]
    comparison_dimension=None
    if p['intent']=='compare':
        if len(p['stage'])>=2 or any(w in p['low'] for w in ('port a and port b','port a vs port b','stage comparison','compare stages','阶段比较','港口a和港口b')):
            comparison_dimension='stage'
            for code in sorted({clean(r.get('stage')) for r in rows if clean(r.get('stage'))} | set(p['stage'])):
                group_rows=[r for r in rows if clean(r.get('stage'))==code]
                for basis in ('ACTUAL','QUOTED'):
                    subset=[r for r in group_rows if r.get('basis')==basis]
                    if not subset: continue
                    summary=summarise(subset,metric)
                    comparison_table.append({'name':code+' · '+STAGES.get(code,code),'basis':basis,'count':len(subset),
                                             'priced':summary['priced'],'missing':summary['missing'],
                                             'total':summary['amount'],'totalDisplay':summary['amountDisplay'],
                                             'comparable':basis=='ACTUAL'})
            narrative=('Stage totals below use the matched fee records. ACTUAL amounts are reported separately by stage. '
                       'QUOTED rows represent potentially competing scenarios and must not be summed across vendors. '
                       'Stage costs have different service scopes; comparing totals is not a vendor unit-rate comparison.')
        else:
            comparison_dimension='supplier'
            for supplier in sorted({clean(r.get('supplier')) or 'Not recorded' for r in rows}):
                for basis in ('ACTUAL','QUOTED'):
                    subset=[r for r in rows if (clean(r.get('supplier')) or 'Not recorded')==supplier and r.get('basis')==basis]
                    if not subset: continue
                    summary=summarise(subset,metric)
                    comparison_table.append({'name':supplier,'basis':basis,'count':len(subset),
                                             'priced':summary['priced'],'missing':summary['missing'],
                                             'total':summary['amount'],'totalDisplay':summary['amountDisplay'],
                                             'comparable':False})
            narrative=('Supplier records are listed side-by-side below, with ACTUAL and QUOTED separated. '
                       'These are recorded fee totals, NOT a cheapest-vendor ranking. '
                       'For rate comparisons, narrow to the same route, equipment, fee type, quantity unit, and quotation scope.')
    decision=_decision_support(rows,p,stats)
    if p['intent']=='trend':
        from ai_variance import drivers
        decomposition=drivers(rows)
        decision['driverAnalysis']=decomposition
        if decomposition.get('status')=='COMPARABLE_SUBSET':
            delta=decomposition['deltaRM']; rate=decomposition['rateEffectRM']; qty=decomposition['quantityEffectRM'];mix=decomposition['unmatchedMixEffectRM']
            decision['why']=(['Like-for-like ACTUAL comparison for '+str(decomposition['matchedGroups'])+' matching route/fee/supplier groups:',
              'Unit-rate effect RM '+f'{rate:,.2f}'+', quantity effect RM '+f'{qty:,.2f}'+', unmatched route/vendor/fee mix RM '+f'{mix:,.2f}'+'.',
              'A higher total is not proof of a supplier rate increase.']+decision.get('why',[]))[:3]
            decision['recommendation']=(f"ACTUAL NET changed by RM {delta:,.2f} from {decomposition['fromMonth']} to {decomposition['toMonth']}. "
              f"For {decomposition['matchedGroups']} comparable fee groups: rate effect RM {rate:,.2f}, volume effect RM {qty:,.2f}. "
              'Unmatched mix remains separate; investigate before renegotiating.')
            decision['confidence']='Conditional: comparable subset only'
        else:
            decision['nextSteps']=['Collect the same route, equipment, fee, supplier, UOM and quantity in at least two months.']+decision.get('nextSteps',[])[:3]
    # Make the complete database count distinct from the evidence preview count.
    diagnostics={'matchedRows':len(rows),'evidenceShown':len(matches if (strict_fee_requested(p['query']) or show_all) else matches[:35]),'requestedMonth':p.get('requestedMonth'),'requestedYear':p.get('requestedYear'),'routeOrigin':p.get('routeOrigin'),'routeDestination':p.get('routeDestination'),'recordScope':'selected ids' if selected_ids is not None else 'all active records','missingRequestedMetric':total['missing']}
    return {'diagnostics':diagnostics,'decision':decision,'title':title,'answer':narrative,'intent':p['intent'],'query':p['query'],
        'filters':{k:p[k] for k in ('dateField','stage','shipment','suppliers','fee','codes','invoices','basis','metric','containers','locations')},
        'queryEngineVersion':QUERY_ENGINE_VERSION,'comparisonTable':comparison_table,'comparisonDimension':comparison_dimension,
        'strictFeeType':strict_fee_requested(p['query']),
        'recordCount':len(rows),'keyFindings':findings,'actual':stats['ACTUAL'],'quotation':stats['QUOTED'],'quotationScenarios':scenarios,'evidenceCoverage':evidence_stats,
        'chart':chart,'sources':[source_item(r) for r in (matches if (strict_fee_requested(p['query']) or show_all) else matches[:35])],'warnings':warnings,
        'suggestions':['Show the stage breakdown for MP0776T actual costs','List all Port A B/L fees','Compare supplier quotations','Show the monthly actual cost trend','Show fumigation fees','Which fees have missing amounts?'],
        'mode':'local','engine':'BoilerMech local logistics evidence engine'}


# ───────── V130A conversational layer ─────────
# Wraps the evidence engine. Never invents amounts: every number still comes from
# _answer_core over the same records. Adds help, glossary, unknown-ID and
# "why is the result empty" explanations so users are not left with a dead end.
GLOSSARY={
 'thc':('THC · Terminal Handling Charge','Port terminal fee for moving a container between ship and yard. Charged per container (20GP / 40HC); origin THC and destination THC are different fees.'),
 'b/l':('B/L · Bill of Lading','Shipping line document fee for issuing the bill of lading (title / receipt for the cargo). Usually per set; telex release and SMK are separate items.'),
 'edi':('EDI fee','Electronic data interchange fee for submitting shipping / customs data electronically. Usually a small fixed fee per shipment.'),
 'smk':('SMK fee','Sistem Maklumat Kastam – Royal Malaysian Customs electronic declaration submission fee, usually per declaration.'),
 'vgm':('VGM · Verified Gross Mass','SOLAS requirement to declare the verified weight of a packed container; suppliers may charge a VGM / key-in fee.'),
 'lsf':('LSF · Low Sulphur Fuel surcharge','Fuel surcharge passed on by the shipping line for low-sulphur bunker fuel; changes with fuel prices.'),
 'faf':('FAF · Fuel Adjustment Factor','Fuel-related surcharge that can change between quotation and invoice dates.'),
 'oog':('OOG · Out of Gauge','Surcharge for cargo exceeding standard container dimensions (often flat rack / open top).'),
 'efc':('EFC · Equipment / Emergency Fuel Charge','Carrier surcharge; meaning varies by carrier – check the supplier\'s definition on the invoice.'),
 'demurrage':('Demurrage','Charge for keeping a container inside the port/terminal beyond the free days.'),
 'detention':('Detention','Charge for keeping the carrier\'s container outside the port beyond the free days.'),
 'd/o':('D/O · Delivery Order','Document authorising cargo release / delivery. A D/O number on a transport invoice is evidence the trip happened.'),
 'pod':('POD','Port of Discharge (route) – or Proof of Delivery (document). Check the context on the invoice.'),
 'sst':('SST · Sales and Service Tax','Malaysian service tax (6% or 8%) added on top of NET. Compare NET to NET; never compare Gross to a NET quotation.'),
 'fcl':('FCL · Full Container Load','Whole container booked for one shipper; priced per container.'),
 'lcl':('LCL · Less than Container Load','Shared container; priced per W/M (revenue ton: the larger of CBM or tonnes).'),
 'w/m':('W/M · Weight or Measurement','Billing unit for LCL: the greater of weight (tonnes) or volume (CBM).'),
 'telex':('Telex release','Fee to release cargo without the original paper B/L.'),
}
_GLOSSARY_ALIASES={'terminal handling':'thc','bill of lading':'b/l','bl':'b/l','bol':'b/l','delivery order':'d/o','do':'d/o','verified gross mass':'vgm','low sulphur':'lsf','out of gauge':'oog','service tax':'sst','telex release':'telex','wm':'w/m'}
_ID_RE=re.compile(r'(?<![A-Z0-9])((?:MP|PB|PO|P0)\s?\d{3,4}[A-Z]?)(?![A-Z0-9])',re.I)

def _glossary_term(low):
    m=re.search(r'(?:what\s+is|what\'s|whats|define|meaning\s+of|explain|apa\s+itu|maksud)\s+(?:an?\s+|the\s+)?([a-z/ ]{2,24}?)(?:\s+(?:fee|charges?|surcharge))?\s*[?.!]*$',low)
    if not m:
        m=re.search(r'([a-z/]{2,20})\s*(?:是什么|是什么意思|什么意思)',low) or re.search(r'什么是\s*([a-z/]{2,20})',low)
    if not m:return None
    t=m.group(1).strip()
    t=_GLOSSARY_ALIASES.get(t,t)
    return t if t in GLOSSARY else None

def _known_ids(records):
    out=set()
    for r in records:
        for k in ('shipment','projectNo','legacyShipment'):
            for x in _ID_RE.findall(clean(r.get(k)).upper()):out.add(x.replace(' ',''))
    return out

def _empty_reason(question, records, result):
    """Explain which filter emptied the result, using counts from the same records."""
    f=result.get('filters') or {};d=result.get('diagnostics') or {}
    notes=[]
    active=[r for r in records if not r.get('_archived')]
    sup=f.get('suppliers') or []
    if sup:
        subset=[r for r in active if any(x.casefold() in (clean(r.get('supplier'))+' '+clean(r.get('supplierFull'))).casefold() for x in sup)]
        if subset:
            months=Counter((clean(r.get('invoiceDate'))[:7] or 'undated') for r in subset if r.get('basis')=='ACTUAL')
            month_txt=', '.join(f"{k} ({v})" for k,v in sorted(months.items()))
            notes.append(f"{', '.join(sup)} has {len(subset)} fee line(s) in the records. Dated ACTUAL months: {month_txt or 'none'}.")
        else:notes.append(f"No supplier matching {', '.join(sup)} is in the records.")
    if d.get('requestedMonth') or d.get('requestedYear'):
        notes.append('Only lines with a printed invoice date can be filtered by month; undated lines are excluded rather than guessed.')
    if d.get('routeDestination') or d.get('routeOrigin'):
        dests=Counter(clean(r.get('dest')) for r in active if clean(r.get('dest')))
        notes.append('Known destinations include: '+', '.join(k for k,_ in dests.most_common(8))+'.')
    return ' '.join(notes)

def _help_text():
    return ('I answer from your saved logistics records (ACTUAL invoices and QUOTED rates) and never estimate missing amounts. '
            'Try: "Total cost for MP0815", "B/L fee trend", "Compare suppliers for THC 40HC", "Which fees have missing amounts?", '
            '"Why is MP0776T expensive?", "What is VGM?". You can ask in English, 中文 or Bahasa Melayu.')

def answer(question, records, selected_ids=None):
    q=clean(question);low=q.casefold()
    # 1. Greetings / help → guidance instead of an empty search.
    if re.fullmatch(r'(?:hi+|hello+|hey|helo|hai|你好|您好|嗨|help|帮助|bantuan|tolong|what can you do\??|how (?:do|can) i use (?:this|you)\??)[!.? ]*',low):
        base=_answer_core('help',records,selected_ids)
        base.update({'title':'Ask AI · how to use','answer':_help_text(),'intent':'help','recordCount':0,'sources':[],'chart':[],'comparisonTable':[],'warnings':[],'keyFindings':[]})
        return base
    # 2. Supplier list.
    if re.fullmatch(r'(?:list|show|all|senarai|列出)?\s*(?:all\s+)?(?:suppliers?|vendors?|pembekal|供应商)(?:\s+list)?[?.! ]*',low):
        ids=None if selected_ids is None else {str(x) for x in selected_ids}
        active=[r for r in records if not r.get('_archived') and (ids is None or str(r.get('id')) in ids)]
        buckets=defaultdict(list)
        for r in active:buckets[clean(r.get('supplierFull')) or clean(r.get('supplier')) or 'Not recorded'].append(r)
        table=[]
        for name,rows in sorted(buckets.items(),key=lambda kv:-len(kv[1])):
            for basis in ('ACTUAL','QUOTED'):
                sub=[r for r in rows if r.get('basis')==basis]
                if sub:
                    sm=summarise(sub,'net');table.append({'name':name,'basis':basis,'count':len(sub),'priced':sm['priced'],'missing':sm['missing'],'total':sm['amount'],'totalDisplay':sm['amountDisplay'],'comparable':False})
        base=_answer_core('Show all fees',records,selected_ids)
        base.update({'title':f'Suppliers in records · {len(buckets)}','answer':f'{len(buckets)} suppliers appear in the records. ACTUAL and QUOTED totals are listed separately; quotation totals are alternatives, not spend.','intent':'supplier_list','comparisonTable':table,'comparisonDimension':'supplier'})
        return base
    # 3. Unknown project / shipment IDs must never silently widen the search.
    asked={x.upper().replace(' ','') for x in _ID_RE.findall(q)}
    if asked:
        known=_known_ids(records)
        missing=sorted(x for x in asked if not any(k==x or k.startswith(x) or x.startswith(k) for k in known))
        if missing:
            import difflib as _dl
            near=sorted({c for m in missing for c in _dl.get_close_matches(m,sorted(known),n=4,cutoff=.6)})
            base=_answer_core('help',records,selected_ids)
            base.update({'title':'Project not found in records','intent':'unknown_project','recordCount':0,'sources':[],'chart':[],'comparisonTable':[],'keyFindings':[],
                'answer':f"{', '.join(missing)} is not in the saved records, so no amount is shown (nothing was estimated)."+(f" Closest project numbers: {', '.join(near)}." if near else '')+" If this project is new, scan and confirm its invoices first.",
                'suggestions':[f'Total cost for {n}' for n in near[:3]] or base.get('suggestions',[])})
            return base
    # 4. Glossary: definition + the matching records.
    term=_glossary_term(low)
    result=_answer_core(question,records,selected_ids)
    if term:
        name,meaning=GLOSSARY[term]
        result['title']=name
        result['answer']=f"{name}: {meaning} "+(f"In your records: {result.get('recordCount')} matching fee line(s) below." if result.get('recordCount') else '')
        result.setdefault('keyFindings',[]).insert(0,meaning) if isinstance(result.get('keyFindings'),list) else None
        result['glossary']={'term':name,'meaning':meaning}
        return result
    ships=(result.get('filters') or {}).get('shipment') or []
    if len(ships)>1 and asked:
        result.setdefault('warnings',[]).insert(0,'Project total includes '+str(len(ships))+' recorded sub-shipments: '+', '.join(ships[:8])+('…' if len(ships)>8 else '')+'.')
    # 5. Empty result → say why, with counts, instead of a generic dead end.
    if not result.get('recordCount'):
        why=_empty_reason(question,records,result)
        if why:result['answer']=result.get('answer','')+' '+why
    return result
