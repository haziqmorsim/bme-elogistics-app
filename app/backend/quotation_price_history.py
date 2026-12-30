"""Read-only comparison candidates; never changes historical ledger or current quotes."""
import functools
import re, math, statistics
from logistics_semantics import fee_family, equipment

def norm(v):
    s=str(v or '').upper().replace('BOILERMERCH','BOILERMECH')
    s=re.sub(r'\b(SDN|BHD|SDN BHD|MALAYSIA|COMPANY|LIMITED)\b',' ',s)
    if re.search(r'\bCOMPLETE LOGISTIC SPECIALISTS\b',s):return 'CLS'
    return ' '.join(re.findall(r'[A-Z0-9]+',s))

def location(v):
    s=norm(v)
    if 'BOILERMECH' in s and 'SUBANG' in s:return 'BOILERMECH SUBANG'
    return s

def num(v):
    try:
        x=float(v)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError):return None

def fee_identity(v):
    from invoice_verification import canonical_fee
    return canonical_fee(v)

def name_match(a,b):
    """V1C·20: the fee map decides when both names are known fees (many names, one fee); otherwise the spelling."""
    import fee_map
    fa,fb=fee_map.classify(a),fee_map.classify(b)
    if fa.types and fb.types:return fee_map.same_fee(fa,fb)=='same'
    a,b=fee_identity(a),fee_identity(b)
    return bool(a and a==b)

_TRANSPORT_ROW=re.compile(r'TRANSPORT|DELIVERY|HAULAGE|LORRY|TRUCK',re.I)

def row_fee(row):
    """The fee of a history row: its description, or — for an Excel land-transport row without a fee word — its service."""
    import fee_map
    description=str(row.get('description') or row.get('displayDescription') or '')
    f=fee_map.classify(description)
    if not f.types and (str(row.get('code') or '').startswith('02') or _TRANSPORT_ROW.search(str(row.get('service') or ''))):
        f=fee_map.Fee(('TRANSPORT',),*f[1:])
    return f

def exact_route(a,b):
    a=location(a);b=location(b)
    return bool(a and b and (a==b))

def _measured(entry, row, saved):
    """1C40: the km and tonnes of a history row (backend/fee_km.py — the same rules as the fee details and Insights)."""
    import fee_km
    m = fee_km.measures(row, saved)
    entry.update({k: m.get(k) for k in ('km', 'kmTotal', 'trips', 'kmScope', 'kmLabel', 'kmBilled', 'lorryT', 'lorryLabel',
                                        'cargoT', 'cargoScope', 'perKm', 'perLorryT', 'perTkm', 'perCargoT')})
    return entry


def _trip_identity(row, vendor, date, value):
    """1C40: one charge recorded twice — in the journey ledger and in the Excel transport register, worded differently
    ("Cargo / 20T/40FT / 40.0FT" and "Cargo / 20T / 40FT") — is one line: same invoice, supplier, date, amount, the same
    two places and the same delivery orders."""
    import fee_km
    text=' '.join(str(row.get(k) or '') for k in ('description','displayDescription'))
    dos=tuple(sorted(set(re.findall(r'[A-Z]*\d{3,}[A-Z0-9/-]*',' '.join(re.findall(r'\bDO\b[\s#:.]*([A-Z0-9/ ,&-]+)',text.upper()))))))
    o=fee_km.canon(row.get('origin') or row.get('sourceFrom')) or norm(row.get('origin') or row.get('sourceFrom'))
    d=fee_km.canon(row.get('dest') or row.get('sourceTo')) or norm(row.get('dest') or row.get('sourceTo'))
    return (norm(row.get('invoiceRef')),norm(vendor),date,round(value,2),o,d,dos)


def _mirror(seen, ident, row):
    """True when this line is the other source's copy of a line already kept: a trip is in the invoice ledger and in the
    Excel transport register. Lines of one source are never merged with each other (two trips can look alike)."""
    cls='x' if row.get('isExcelSource') or str(row.get('sourceType') or '').upper()=='EXCEL' else 'l'
    mine,other=seen.get((ident,cls),0),seen.get((ident,'l' if cls=='x' else 'x'),0)
    seen[(ident,cls)]=mine+1
    return other>mine


def _tonnes(text, bare=False):
    """Tonnes written in a size ("20T/40FT", "10 TON"); bare=True also takes a plain number (the size asked for)."""
    m=re.search(r'(?<![\w.])(\d{1,3}(?:\.\d+)?)\s*(?:-\s*)?(?:T|TON|TONS|TONNE|TONNES|TONNER|MT)(?![A-Z])',str(text or ''),re.I)
    if m:return float(m.group(1))
    return float(str(text).strip()) if bare and re.fullmatch(r'\d{1,3}(?:\.\d+)?',str(text or '').strip()) else None


def _feet(text, bare=False):
    m=re.search(r'(?<![\w.])(\d{1,2}(?:\.\d+)?)\s*(?:-\s*)?(?:FT|FEET|FOOT|\'|’)',str(text or ''),re.I)
    if m:return float(m.group(1))
    return float(str(text).strip()) if bare and re.fullmatch(r'\d{1,2}(?:\.\d+)?',str(text or '').strip()) else None


@functools.lru_cache(maxsize=20000)
def _same_ride(asked, had):
    """1D45: what is charged beside a trip (another stop, waiting, a permit …) is not the price of the trip, and a low loader or a crane is not a lorry"""
    import same_price
    import trip_requests
    if same_price.trip_extra(asked) != same_price.trip_extra(had):
        return False
    a, b = trip_requests.lorry(asked), trip_requests.lorry(had)
    x, y = ('lorry' if v['kind'] == 'container' else v['kind'] for v in (a, b))                      # the haulage of a 40 ft container: a 40 ft trailer drives it
    return not (a['known'] and b['known'] and x and y) or trip_requests._same_kind(x, y) is not None


def _other_route_entry(row, got, fee, tonnage, length_ft, container, supplier, saved, seen):
    """A fee line of the same fee on another lane, for the per-km comparison: ACTUAL, positive, dated, the same lorry
    size / container when one was asked for, with its km."""
    from cost_history import supplier_history_matches
    value=num(row.get('netRM'))
    date=str(row.get('invoiceDate') or '')
    if value is None or value<=0 or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date):return None
    if str(row.get('amountQuality') or '').upper() in ('OCR_UNVERIFIED','UNVERIFIED','MISSING','ESTIMATED'):return None
    vendor=str(row.get('supplier') or '')
    if supplier and not supplier_history_matches(supplier, vendor, row.get('supplierFull')):return None
    anchors=row.get('anchors') or {}
    raw_t=str(anchors.get('vehicleRatedTonnage') or row.get('tonnage') or next((v for v in got.vehicle if v.endswith('T') and v[0].isdigit()),''))
    raw_ft=str(anchors.get('vehicleLengthFt') or row.get('lengthFt') or next((v for v in got.vehicle if v.endswith('FT')),'') or raw_t)
    observed_t,observed_ft=norm(raw_t),norm(raw_ft)
    observed_container=norm(row.get('container') or anchors.get('container') or (next(iter(got.containers)) if len(got.containers)==1 else ''))
    # the same lorry size / length when one was asked for (numbers compared: "20T/40FT" = 20 t, "40.0FT" = 40 ft);
    # a lorry's "40" read from the fee name is its length, not a container
    if got.primary=='TRANSPORT' and re.fullmatch(r'\d{2}',norm(container) or ''):
        length_ft=length_ft or container+'FT';container=''
    if _tonnes(tonnage,True) is not None and _tonnes(raw_t)!=_tonnes(tonnage,True):return None
    if _feet(length_ft,True) is not None and _feet(raw_ft)!=_feet(length_ft,True):return None
    if norm(container) and observed_container!=norm(container):return None
    description=str(row.get('description') or row.get('displayDescription') or '')
    if _mirror(seen,_trip_identity(row,vendor,date,value),row):return None
    entry={'id':str(row.get('id') or ''),'invoice':str(row.get('invoiceRef') or 'Not stated'),'date':date,'supplier':vendor,'fee':description,
           'kind':'quote' if row.get('_quote') else 'invoice',   # 1C69: the by-km chart marks quotes and invoices apart
           'mappedAs':got.label,'net':round(value,2),'quantity':num(row.get('quantity')),'uom':str(row.get('uom') or ''),
           'origin':next((str(v) for v in (row.get('origin'),row.get('sourceFrom'),got.origin) if v),''),
           'destination':next((str(v) for v in (row.get('dest'),row.get('sourceTo'),got.destination) if v),''),
           'container':observed_container,'tonnage':observed_t,'lengthFt':observed_ft,'source':str(row.get('sourceDocument') or row.get('source') or ''),
           'project':str(row.get('projectNo') or row.get('shipment') or ''),'otherRoute':True}
    return _measured(entry,row,saved)


_BOX_WORDS = re.compile(r"(?<![A-Z0-9])(?:20|40|45)\s*(?:'|FT|FEET)?\s*(?:GP|HC|HQ|DC|DV|FR|OT|RF)?(?![A-Z0-9])|\b(?:FLAT\s*RACK|OPEN\s*TOP|HIGH\s*CUBE|FR|OT|HC|HQ)\b", re.I)


def _no_box(text):
    """1C64c: a fee name without its container size or kind — to tell "the same fee for another box"."""
    return _BOX_WORDS.sub(' ', str(text or ''))


def query(rows, *, fee, origin, destination, supplier='', uom='', tonnage='', length_ft='', container='', limit=25, saved=None, any_route=False):
    """Candidates split into strict and review, with no falsely asserted historical price equivalence.

    V1C·20: the fee is matched through the fee map (fee_map.py) — every name a fee goes by — and the route written in the
    fee name ("Transport BSB to Soon Hoe Packing") is the route compared, before the shipment's origin / destination."""
    from cost_history import strict_uom, supplier_history_matches
    import fee_map, fee_names
    if not norm(fee):return {'comparable':[], 'review':[], 'note':'Choose a fee first'}
    want=fee_map.classify(fee)
    route_o=want.origin or origin;route_d=want.destination or destination
    route_complete=bool(norm(route_o) and norm(route_d))
    # 1C64b: where the price is set decides which places must agree (price_scope.py): the whole lane for freight,
    # the loading port (and inside Malaysia or export) for port and document charges, the two places for transport
    import price_scope
    sc=price_scope.scope(want)
    trade_q=price_scope.domestic(route_d) if sc=='ORIGIN' else price_scope.domestic(route_o) if sc=='DEST' else None
    def _o_match(*vals):return price_scope.area_match(route_o,*vals) if sc!='TRANSPORT' else fee_map.place_match(route_o,*vals)
    def _d_match(*vals):return price_scope.area_match(route_d,*vals) if sc!='TRANSPORT' else fee_map.place_match(route_d,*vals)
    # the equipment written in the fee name counts as asked for ("Transportation 10 ton lorry", "THC 40'HC")
    if not tonnage:tonnage=next((v for v in want.vehicle if v.endswith('T') and v[0].isdigit()),'')
    if not length_ft:length_ft=next((v for v in want.vehicle if v.endswith('FT')),'')
    if not container and len(want.containers)==1:container=next(iter(want.containers))
    out=[];seen=set();other_route=0;other_trade=0;others=[];seen_other={};mirrors={};other_by={};other_rows=[]
    want_nobox=fee_map.classify(_no_box(fee))
    for row in rows:
        # 1C64c: a supplier's earlier quotation (basis QUOTED, from the price-change check only) counts as what it quoted
        if not isinstance(row,dict) or row.get('_archived') or row.get('basis') not in ('ACTUAL','QUOTED') or (row.get('basis')=='QUOTED' and not row.get('_quote')):continue
        currency=norm(row.get('currency') or row.get('currencyCode') or 'MYR')
        if currency not in ('MYR','RM'):continue
        # Never include rows identified as OCR candidates that were not reviewed.
        if str(row.get('amountQuality') or '').upper() in ('OCR_UNVERIFIED','UNVERIFIED','MISSING','ESTIMATED'):continue
        if str(row.get('auditStatus') or '').upper() in ('REJECTED','PENDING','OCR_REVIEW_REQUIRED'):continue
        description=str(row.get('description') or row.get('displayDescription') or '')
        got=row_fee(row)
        relation=fee_map.same_fee(want,got) if want.types and got.types else ('same' if name_match(fee,description) else '')
        if (not relation and sc!='TRANSPORT' and want.types and set(want.types)==set(got.types) and want.containers and got.containers
                and fee_map.same_fee(want_nobox,fee_map.classify(_no_box(description)))=='same'):
            relation='same'   # 1C64c: the same fee for another box — on record as "another container size", never compared
        if not relation or sc=='TRANSPORT' and not _same_ride(fee,description):continue
        row_from=next((str(v) for v in (row.get('origin'),row.get('sourceFrom'),got.origin) if v),'')
        row_to=next((str(v) for v in (row.get('dest'),row.get('sourceTo'),got.destination) if v),'')
        o_ok=_o_match(row.get('origin'),row.get('sourceFrom'),got.origin)
        d_ok=_d_match(row.get('dest'),row.get('sourceTo'),got.destination)
        trade_ok=True
        if sc!='TRANSPORT' and trade_q is not None and price_scope.domestic(row_to) is not None:
            trade_ok=price_scope.domestic(row_to)==trade_q
        # 1C64d: every fee is compared on the SAME route only — the same "from" and the same "to" (two places in the same
        # town / port area count as one: Kuching Port = Kuching, Boilermech Subang = Port Klang). A port or document charge
        # for a shipment to Sibu is not compared with one to Kuching.
        same_route=route_complete and o_ok and d_ok
        # 1C67: "Any route" — the same supplier's same fee (same unit and box) on every route; each record says its route
        route_matches=True if any_route else same_route
        if any_route:trade_ok=True
        wrong_way=bool((row_to and not d_ok) or (row_from and not o_ok))
        if not any_route and route_complete and not route_matches and wrong_way:
            other_route+=1   # 1C26: another lane (e.g. to Surabaya when Kuching was asked) — not a rate for this route
            if relation=='same':
                k=(str(row.get('supplier') or ''),'route');other_by[k]=other_by.get(k,0)+1
                if len(other_rows)<600:   # 1C64d: listed apart in Details ("on other routes — never compared")
                    q_=num(row.get('quantity'));v_=num(row.get('netRM'))
                    other_rows.append({'id':str(row.get('id') or ''),'invoice':str(row.get('invoiceRef') or 'Not stated'),'date':str(row.get('invoiceDate') or ''),
                                       'kind':'quote' if row.get('_quote') else 'invoice','quoteStatus':str(row.get('quoteStatus') or ''),'supplier':str(row.get('supplier') or ''),
                                       'fee':description,'origin':row_from,'destination':row_to,'net':round(v_,2) if v_ else None,'quantity':q_,'uom':str(row.get('uom') or ''),
                                       'unitRate':round(v_/q_,2) if v_ and q_ else None,'container':str(row.get('container') or ''),'miss':'route',
                                       'evidenceTrusted':bool(row.get('verificationId') or 'FEE_LEVEL_VERIFIED' in str(row.get('auditStatus') or '').upper() or row.get('_quote'))})
            # 1C40: the same fee on another lane still says what it costs per km (and per tonne of lorry)
            if relation=='same' and len(others)<400:
                o=_other_route_entry(row,got,fee,tonnage,length_ft,container,supplier,saved,seen_other)
                if o:others.append(o)
            continue
        vendor=str(row.get('supplier') or '')
        if supplier and not supplier_history_matches(supplier, vendor, row.get('supplierFull')):continue
        value=num(row.get('netRM'))
        if value is None or value<=0:continue # credits are not comparable positive rates
        date=str(row.get('invoiceDate') or '')
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date):continue
        qty=num(row.get('quantity'))
        unit=norm(row.get('uom'))
        excel_trip=qty is None and not unit and got.primary=='TRANSPORT' and str(row.get('code') or '').startswith('02')
        guide_qty=1.0 if excel_trip else qty          # an Excel transport-register row is one trip
        required=norm(uom)
        anchors=row.get('anchors') or {}
        observed_t=norm(anchors.get('vehicleRatedTonnage') or row.get('tonnage') or next((v for v in got.vehicle if v.endswith('T') and v[0].isdigit()),''))
        observed_ft=norm(anchors.get('vehicleLengthFt') or row.get('lengthFt') or next((v for v in got.vehicle if v.endswith('FT')),'')
                         or (next((c for c in got.containers if c.isdigit()),'') if got.primary=='TRANSPORT' else ''))   # "20T/40FT" lorry
        observed_container=norm(row.get('container') or anchors.get('container') or (next(iter(got.containers)) if len(got.containers)==1 else ''))
        requested_t=norm(tonnage);requested_ft=norm(length_ft);requested_container=norm(container)
        same_uom=bool(strict_uom(uom) and strict_uom(row.get('uom'))==strict_uom(uom) and qty and qty>0)
        unit_q=unit_r=''
        if sc!='TRANSPORT':
            # 1C64b: "UN" on a THC line is one container, "SET" on a B/L line is one shipment (price_scope.unit)
            unit_q=price_scope.unit(uom,want,container);unit_r=price_scope.unit(row.get('uom'),got,row.get('container') or anchors.get('container'))
            same_uom=bool(unit_q and unit_q==unit_r and qty and qty>0)
        # 1C40: sizes compared as numbers — "20T/40FT" is a 20 t lorry with a 40 ft deck, "40.0FT" is 40 ft; a lorry's
        # "40" read from the fee name ("container haulage 40ft") is its length, not a container type
        req_ft=length_ft
        if want.primary=='TRANSPORT' and re.fullmatch(r'\d{2}',requested_container or ''):
            req_ft=req_ft or requested_container+'FT';requested_container=''
        raw_t=str(anchors.get('vehicleRatedTonnage') or row.get('tonnage') or next((v for v in got.vehicle if v.endswith('T') and v[0].isdigit()),''))
        raw_ft=str(anchors.get('vehicleLengthFt') or row.get('lengthFt') or next((v for v in got.vehicle if v.endswith('FT')),'')
                   or (raw_t if _feet(raw_t) is not None else '') or (next((c for c in got.containers if c.isdigit()),'')+'FT' if got.primary=='TRANSPORT' and any(c.isdigit() for c in got.containers) else ''))
        want_t,want_ft=_tonnes(tonnage,True),_feet(req_ft,True)
        same_equipment=(want_t is None or _tonnes(raw_t)==want_t) and (want_ft is None or _feet(raw_ft)==want_ft) and (not requested_container or observed_container==requested_container)
        size_missing=False;ob_box=''
        if sc!='TRANSPORT':
            # 1C64b: boxes compared as boxes — "40" is a 40 ft general box, "40'FR" a 40 ft flat rack; a seal or VGM is the
            # same for any box; a box charge with no size on the quotation cannot be told
            rq_box=price_scope.asked_box(container,uom)
            ob_box=price_scope.container(observed_container) or price_scope.container(row.get('uom'))
            if set(want.types)&{'SEAL','VGM'} or unit_q!='CONTAINER':
                same_equipment=not rq_box or not ob_box or price_scope.boxes_agree(rq_box,ob_box)
            else:
                size_missing=not (rq_box[:2].isdigit() if rq_box else False)
                same_equipment=not size_missing and price_scope.boxes_agree(rq_box,ob_box)
        # Never call a transport rate equivalent without an explicit vehicle specification.
        fee_std=norm(fee_names.standard(fee))        # V1C·9: "O/F", "Sea Frt", "Tranportation" count like the full names
        transport_sensitive=want.primary=='TRANSPORT' or any(x in fee_std for x in ('TRANSPORT','TRUCK','HAULAGE','LOW LOADER','LORRY'))
        ocean_sensitive=want.primary=='OCEAN_FREIGHT' or any(x in fee_std for x in ('OCEAN FREIGHT','SEA FREIGHT','BARGE FREIGHT'))
        has_required_spec=(not transport_sensitive or bool(requested_t or requested_ft or requested_container)) and (not ocean_sensitive or bool(requested_container or required in ('CBM','M3','RT')))
        if sc!='TRANSPORT' and ocean_sensitive:has_required_spec=unit_q=='CBM' or not size_missing
        # A legacy source with no independent audit marker is a candidate, not certified history.
        audit_state=str(row.get('auditStatus') or '').upper()
        evidence_trusted=bool(row.get('verificationId') or row.get('verifiedAt') or 'FEE_LEVEL_VERIFIED' in audit_state or 'LINE_VERIFIED' in audit_state or row.get('_quote'))
        if str(row.get('status') or '').upper() in ('CHECK SOURCE','REVIEW REQUIRED','UNVERIFIED'):evidence_trusted=False
        comparable=relation=='same' and route_matches and same_uom and same_equipment and has_required_spec and evidence_trusted
        source=str(row.get('sourceDocument') or row.get('source') or 'Source not specified')
        # Deduplicate identical invoice charges regardless of ingestion channel,
        # without collapsing distinct service descriptions within one invoice.
        ident=(norm(row.get('invoiceRef')),norm(vendor),norm(description),date,round(value,2),qty,unit)
        if ident in seen:continue
        if got.primary=='TRANSPORT' and _mirror(mirrors,_trip_identity(row,vendor,date,value)+(qty,unit),row):continue
        seen.add(ident)
        # 1C64b: the first thing that keeps a record from being a like-for-like rate, as a code for the summary
        miss=('' if comparable else 'related' if relation!='same' else 'route' if not route_matches else 'trade' if not trade_ok else
              'size' if size_missing else ('nobox' if sc!='TRANSPORT' and not ob_box else 'equipment') if not same_equipment else 'unit' if not same_uom else 'spec' if not has_required_spec else
              'unverified' if not evidence_trusted else 'other')
        why=('Matching route, fee, UOM and available equipment' if comparable else
             'Related fee (a bundle or an extra detail), not the same charge; reference only' if relation!='same' else
             'Route not recorded on this invoice line; reference only' if not route_matches else
             'Fee lacks fee-level verification, or UOM / equipment differs; not a certified unit rate')
        out.append(_measured({'id':str(row.get('id') or ''),'invoice':str(row.get('invoiceRef') or 'Not stated'),'date':date,'kind':'quote' if row.get('_quote') else 'invoice',
                    'quoteStatus':str(row.get('quoteStatus') or ''),'related':relation!='same',
                    'supplier':vendor,'fee':description,'mappedAs':got.label,'net':round(value,2),'quantity':qty,'uom':str(row.get('uom') or ''),
                    'unitRate':round(value/qty,2) if comparable else None,'source':source,'year':date[:4],
                    'auditEvidence':audit_state or ('Verification record' if evidence_trusted else 'Not independently verified'),
                    'comparable':comparable,'routeMatches':bool(route_matches),'sameRoute':bool(same_route),'reason':why,'miss':miss,
                    'unitKey':unit_r,'guideRate':round(value/qty,2) if miss=='unverified' and qty else None,
                    'origin':row_from,'destination':row_to,'container':observed_container,'tonnage':observed_t,'lengthFt':observed_ft,
                    'project':str(row.get('projectNo') or row.get('shipment') or ''),'evidenceTrusted':evidence_trusted,
                    # V1C·20: same fee and same route, but not certified (Excel register, other UOM / equipment): a guide only
                    'sameFeeSameRoute':bool(relation=='same' and route_matches and same_equipment),
                    'indicativeRate':round(value/guide_qty,2) if relation=='same' and route_matches and same_equipment and guide_qty and guide_qty>0 else None,
                    'indicativeUom':'TRIP' if excel_trip else str(row.get('uom') or '')},row,saved))
    out.sort(key=lambda x:x['date'],reverse=True)
    out.sort(key=lambda x:not x['routeMatches'])
    comparable=[x for x in out if x['comparable']][:limit]
    review=[x for x in out if not x['comparable']][:limit]
    note=('No certified same-route ACTUAL rate available; reference records below are not directly comparable.' if not comparable else
          'Comparable rates require fee-level verification, exact route, same fee, UOM and equipment; other records are shown separately for review.')
    if any_route:note='Any route: the same fee on every route, the route of each record shown — a longer or other lane can cost more. '+note
    elif not route_complete:note='Fill Origin and Destination (or write the route in the fee name, e.g. “Transport BSB to Soon Hoe Packing”) to compare rates. '+note
    others=[o for o in others if o.get('perKm')]
    others.sort(key=lambda x:x['date'],reverse=True)
    if other_trade:note+=' %d record(s) of this fee at the same port were for %s shipments, not rates for this one.'%(
        other_trade,'export' if trade_q else 'domestic' if trade_q is False else 'other')
    if other_route:note+=' %d record(s) of this fee on other routes are not rates for this route%s.'%(
        other_route,' — %d of them are compared per km below'%min(len(others),60) if others else '')
    # 1C40: the km of the quotation's own route by the same rules as the history lines (route survey), for a quotation
    # whose Origin / Destination were typed rather than picked on the map
    import fee_km
    rk=fee_km.route(route_o,route_d,saved) if route_complete else {}
    route_km={'km':rk.get('km'),'mode':rk.get('mode'),'label':rk.get('label') or rk.get('reason') or '',
              'legs':[{'mode':l.get('mode'),'km':l.get('km'),'from':fee_km.place(l.get('from')).split(',')[0],'to':fee_km.place(l.get('to')).split(',')[0]}
                      for l in (rk.get('legs') or [])]} if rk else None
    own=fee_km.name_leg(fee)   # 1D32: "Haulage Subang to Port Klang" on a job by sea: the lorry drives the trip the fee names
    if own:
        route_km={**(route_km or {'km':None,'mode':None,'label':'','legs':[]}),'own':{'km':own.get('km'),'from':fee_km.place(own.get('from')).split(',')[0],'to':fee_km.place(own.get('to')).split(',')[0]}}
    return {'anyRoute':bool(any_route),'comparable':comparable,'review':review,'matchingCount':len(out),'otherRouteCount':other_route,'otherTradeCount':other_trade,'otherBy':[[v,c,n] for (v,c),n in other_by.items()],'otherRows':other_rows,'otherRoutes':others[:60],'routeKm':route_km,
            'scope':sc,'scopeLabel':price_scope.scope_label(sc),'unitAsked':price_scope.unit(uom,want,container) if sc!='TRANSPORT' else strict_uom(uom),
            'boxAsked':price_scope.asked_box(container,uom) if sc!='TRANSPORT' else container,'dg':bool(want.dg),
            'port':price_scope.port_area(route_o) if sc in ('ORIGIN','LANE') else price_scope.port_area(route_d) if sc=='DEST' else '',
            'trade':('' if trade_q is None else 'domestic' if trade_q else 'export') if sc=='ORIGIN' else '',
            'feeType':want.label or 'Not recognised — matched by spelling','route':{'origin':route_o,'destination':route_d,'fromFeeName':bool(want.origin or want.destination)},
            'criteria':{'fee':fee,'feeType':want.label,'origin':route_o,'destination':route_d,'supplier':supplier or 'Any supplier','uom':uom,'tonnage':tonnage,'lengthFt':length_ft,'container':container,'currency':'MYR'},
            'note':note}


def _slim(x):
    return {k: x.get(k) for k in ('invoice', 'date', 'supplier', 'fee', 'unitRate', 'uom', 'quantity', 'net', 'origin', 'destination',
                                  'project', 'source', 'auditEvidence', 'tonnage', 'lengthFt', 'container', 'guideRate', 'mappedAs',
                                  'kind', 'quoteStatus', 'miss', 'evidenceTrusted', 'sameRoute')}


MISS_LABEL = {'unverified': 'not verified at fee level yet', 'route': 'another route', 'trade': 'another kind of trade (domestic vs export)',
              'size': 'container size not on this line', 'equipment': 'another container / lorry size',
              'nobox': 'no container size on the invoice line', 'unit': 'another unit',
              'spec': 'no container or CBM written', 'related': 'a bundle or a related fee, not the same charge', 'other': 'other'}


def _on_record(q, mine=None):
    """What is on record for a line that has nothing to compare with: how many invoices of this fee, and why each is not
    like-for-like — so a missing comparison can be told from a wrong mapping. 1C64c: with mine (a supplier test), only
    that supplier's own records are counted — the check never leans on another supplier."""
    rows = q.get('review') or []
    if mine:
        rows = [x for x in rows if mine(x.get('supplier'))]
    counts = {}
    for x in rows:
        counts[x.get('miss') or 'other'] = counts.get(x.get('miss') or 'other', 0) + 1
    if mine:
        for v, c, n in q.get('otherBy') or ():
            if mine(v):
                counts[c] = counts.get(c, 0) + n
    else:
        if q.get('otherRouteCount'):
            counts['route'] = counts.get('route', 0) + q['otherRouteCount']
        if q.get('otherTradeCount'):
            counts['trade'] = counts.get('trade', 0) + q['otherTradeCount']
    order = ['unverified', 'size', 'unit', 'equipment', 'nobox', 'trade', 'route', 'spec', 'related', 'other']
    return [{'code': k, 'count': counts[k], 'label': MISS_LABEL[k]} for k in order if counts.get(k)]


VALUE_BASED = {'IMPORT_DUTY', 'VAT', 'INSURANCE', 'DISBURSEMENT', 'CARGO_VALUE'}


def quote_rows(entries, exclude_doc='', records=False):
    """1C64c: the suppliers' earlier quotations (cost_history entries of basis QUOTED) as ledger rows for query(): one
    row per fee line and supplier, at the quoted unit rate, dated by the quotation. The quotation being checked is left out.
    1D45 records: the quotations of Quote Data too (the Analysis by km, as over time has them) — not those this job took, and one a job took at its price once."""
    import price_scope
    out = []
    mine = ('Q' + str(exclude_doc) + ':') if exclude_doc else None
    # an EARLIER quotation only: dated before this one, or the same day with a lower number (Q-73 before Q-74)
    cur = next((e for e in entries or () if mine and str(e.get('id') or '').startswith(mine)), None)
    cur_date = str((cur or {}).get('date') or '')
    num = lambda r: int(m.group(1)) if (m := re.search(r'(\d+)\s*$', str(r or ''))) else None
    cur_no = num((cur or {}).get('ref'))
    if records:
        import same_price
        priced = [e for e in entries or () if e.get('source') in ('quotation', 'record') and isinstance(e.get('unitRate'), (int, float)) and e['unitRate'] > 0]
        job = [e for e in priced if mine and str(e.get('id') or '').startswith(mine)]
        own, keys = {e['quoteId'] for e in job if e.get('quoteId')}, {k for e in job for k in same_price._keys(e)}
        days = {str(e.get('date') or '') for e in job}
        entries = same_price.once([dict(e) for e in priced if e not in job and e.get('quoteId') not in own
                                   and not ((str(e.get('date') or '') in days or e.get('quoteRef')) and any(k in keys for k in same_price._keys(e)))])
    for e in entries or ():
        if e.get('basis') != 'QUOTED' or e.get('source') != 'quotation' and not (records and e.get('source') == 'record'):
            continue
        if mine and str(e.get('id') or '').startswith(mine):
            continue
        d = str(e.get('date') or '')
        if cur_date and (d > cur_date or d == cur_date and (cur_no is None or num(e.get('ref')) is None or num(e.get('ref')) >= cur_no)):
            continue
        rate = e.get('unitRate')
        if not isinstance(rate, (int, float)) or rate <= 0 or not e.get('date'):
            continue
        boxes = sorted({price_scope.container(x) for x in (e.get('equipment') or ())
                        if re.fullmatch(r"(?:20|40|45)(?:'|FT)?(?:GP|HC|DC|DV|FR|OT|RF)?", str(x).upper())} - {''})   # "20FT" alone is a 20GP
        out.append({'id': e.get('id'), 'basis': 'QUOTED', '_quote': True, 'description': e.get('fee') or '', 'supplier': e.get('supplier') or '',
                    'invoiceDate': e.get('date'), 'invoiceRef': e.get('ref') or 'Quotation', 'netRM': rate, 'quantity': 1, 'uom': e.get('uom') or '',
                    'origin': e.get('origin') or '', 'dest': e.get('dest') or '', 'container': boxes[0] if len(boxes) == 1 else '',
                    'currency': 'MYR', 'projectNo': e.get('project') or '', 'quoteStatus': e.get('status') or '', 'sourceDocument': e.get('label') or ''})
    return out


def review_rows(entries):
    """1C71: invoices checked in AI Verification and not posted to Journey yet (cost_history entries of source review —
    a posted line is already in the ledger and is left out there) as ledger rows for query(), for the Analysis by km:
    its "Last invoice" is then the same invoice as over time's. An approved line counts as verified evidence; a line still
    being checked stays a guide only ("not verified at fee level yet")."""
    out = []
    for e in entries or ():
        if e.get('source') != 'review' or e.get('excludedForLastPrice'):
            continue
        net = e.get('net')
        if not isinstance(net, (int, float)) or net <= 0 or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(e.get('date') or '')):
            continue
        rid = str(e.get('id') or '')[1:].split(':')[0]
        approved = str(e.get('status') or '').upper() == 'COO_APPROVED' and str(e.get('label') or '') == 'Verified invoice'
        out.append({'id': e.get('id'), 'basis': 'ACTUAL', 'description': e.get('fee') or '', 'supplier': e.get('supplier') or '',
                    'invoiceDate': e.get('date'), 'invoiceRef': e.get('ref') or 'Not stated', 'netRM': net, 'quantity': e.get('qty'),
                    'uom': e.get('uom') or '', 'origin': e.get('origin') or '', 'dest': e.get('dest') or '', 'currency': 'MYR',
                    'projectNo': e.get('project') or '', 'verificationId': rid if approved else '',
                    'sourceDocument': 'Invoice check (approved)' if approved else 'Invoice check (not approved yet)'})
    return out


def batch(rows, *, origin, destination, lines, saved=None, limit_lines=40, any_route=False):
    """1C64 · Price change vs earlier invoices, for every fee line of a quotation at once.

    lines: [{key, fee, tonnage, lengthFt, container, suppliers: [{id, name, uom}]}]. For each line and supplier only the
    strict comparable ACTUAL invoices count (query(): same fee, the places its price depends on, same unit, same box,
    fee-level verified) — the same rule as the History check. Per supplier: its own earlier invoices (the latest is the
    price it is compared with) and the latest of any supplier.
    1C64b: each line also says how it was read (fee, where its price is set, unit, box) and, when nothing compares, what
    is on record and why it does not count; an invoice that passes everything but the fee-level check is a guide."""
    from cost_history import supplier_history_matches
    import fee_map
    out = {}
    for ln in (lines or [])[:limit_lines]:
        if not isinstance(ln, dict):
            continue
        key = str(ln.get('key') or '')[:80]
        fee = str(ln.get('fee') or '').strip()[:200]
        if not key or not fee:
            continue
        sups = [s for s in (ln.get('suppliers') or []) if isinstance(s, dict)][:12]
        res = {'fee': fee, 'suppliers': {}}
        cache = {}
        f0 = fee_map.classify(fee)
        if f0.types and set(f0.types) <= VALUE_BASED:
            # 1C64c: duty, tax and insurance follow the value of the goods, not a supplier's rate — never "higher / lower"
            res['mapping'] = {'feeType': f0.label, 'scope': '', 'scopeLabel': 'follows the value of the goods', 'recognised': True,
                              'valueBased': True, 'bundle': len(f0.types) > 1, 'box': '', 'dg': False, 'port': '', 'trade': ''}
            for s in sups:
                res['suppliers'][str(s.get('id') or '')] = {'uom': str(s.get('uom') or ''), 'unit': '', 'unitLabel': '', 'own': [], 'quotes': [],
                                                            'guideOwn': [], 'details': [], 'onRecord': [],
                                                            'why': 'Follows the value of the goods (duty, tax, insurance) — not a rate to compare'}
            out[key] = res
            continue
        for s in sups:
            uom = str(s.get('uom') or '').strip()
            if uom.upper() not in cache:
                cache[uom.upper()] = query(rows, fee=fee, origin=origin, destination=destination, supplier='', uom=uom,
                                           tonnage=str(ln.get('tonnage') or ''), length_ft=str(ln.get('lengthFt') or ''),
                                           container=str(ln.get('container') or ''), limit=400, saved=saved, any_route=any_route)
            q = cache[uom.upper()]
            if 'mapping' not in res:
                f = fee_map.classify(fee)
                res['mapping'] = {'feeType': q.get('feeType'), 'scope': q.get('scope'), 'scopeLabel': q.get('scopeLabel'),
                                  'port': q.get('port'), 'trade': q.get('trade'), 'box': q.get('boxAsked'), 'dg': q.get('dg'),
                                  'origin': (q.get('route') or {}).get('origin'), 'destination': (q.get('route') or {}).get('destination'),
                                  'fromFeeName': (q.get('route') or {}).get('fromFeeName'), 'bundle': len(f.types) > 1,
                                  'recognised': bool(f.types)}
                res['feeType'] = q.get('feeType')
                res['route'] = q.get('route')
            name = str(s.get('name') or '').strip()
            hit = {}
            def is_mine(v, name=name, hit=hit):
                v = str(v or '')
                if v not in hit:
                    hit[v] = bool(name) and bool(supplier_history_matches(name, v))
                return hit[v]
            mine = lambda xs: [x for x in xs if is_mine(x.get('supplier'))]
            strict = mine(q.get('comparable') or [])
            # 1C64c: a supplier is compared with ITS OWN earlier prices only — its verified invoices and its earlier
            # quotations for the same fee; an invoice of its own that is not verified yet is a guide. Never another supplier.
            own = [x for x in strict if x.get('kind') != 'quote']
            quotes = [x for x in strict if x.get('kind') == 'quote']
            guides = [x for x in mine(q.get('review') or []) if x.get('miss') == 'unverified' and x.get('guideRate') and x.get('kind') != 'quote']
            records = [x for x in mine((q.get('comparable') or []) + (q.get('review') or [])) if not x.get('related')]
            away = sorted(mine(q.get('otherRows') or []), key=lambda x: x.get('date') or '', reverse=True)[:10]
            records.sort(key=lambda x: x.get('date') or '', reverse=True)
            unit_asked = q.get('unitAsked') or ''
            if not unit_asked:
                why = 'The unit of this rate cannot be told — write it (per container, per B/L, per CBM …)'
            elif not any_route and (not q.get('scope') or not (q.get('route') or {}).get('origin') or not (q.get('route') or {}).get('destination')):
                why = 'Fill Origin and Destination to compare'
            elif not strict and not guides:
                why = (('No earlier invoice or quotation of %s for this fee' % name) if name else 'No earlier price of this supplier') + ('' if any_route else ' on this route')
            else:
                why = ''
            res['suppliers'][str(s.get('id') or '')] = {
                'uom': uom, 'unit': unit_asked, 'unitLabel': __import__('price_scope').unit_label(unit_asked),
                'own': [_slim(x) for x in own[:6]], 'ownCount': len(own), 'quotes': [_slim(x) for x in quotes[:6]], 'quoteCount': len(quotes),
                'guideOwn': [_slim(x) for x in guides[:3]], 'details': [_slim(x) for x in records[:30]] + away, 'detailsCount': len(records) + len(away),
                'onRecord': _on_record(q, is_mine), 'why': why}
        out[key] = res
    return {'lines': out, 'anyRoute': bool(any_route), 'basis': ('Any route: each supplier against its own earlier prices of the same fee on every route (the route of each is shown). ' if any_route else '') + 'Each supplier is compared with its own earlier prices only: its fee-level verified invoices and its '
                                   'earlier quotations of the same fee, with the places the price depends on, the same unit and the same '
                                   'box. Its invoices that are not verified yet are a guide only. Another supplier\'s price is never used.'}
