"""Read-only comparison candidates; never changes historical ledger or current quotes."""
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

def query(rows, *, fee, origin, destination, supplier='', uom='', tonnage='', length_ft='', container='', limit=25):
    """Candidates split into strict and review, with no falsely asserted historical price equivalence.

    V1C·20: the fee is matched through the fee map (fee_map.py) — every name a fee goes by — and the route written in the
    fee name ("Transport BSB to Soon Hoe Packing") is the route compared, before the shipment's origin / destination."""
    from cost_history import strict_uom, supplier_history_matches
    import fee_map, fee_names
    if not norm(fee):return {'comparable':[], 'review':[], 'note':'Choose a fee first'}
    want=fee_map.classify(fee)
    route_o=want.origin or origin;route_d=want.destination or destination
    route_complete=bool(norm(route_o) and norm(route_d))
    # the equipment written in the fee name counts as asked for ("Transportation 10 ton lorry", "THC 40'HC")
    if not tonnage:tonnage=next((v for v in want.vehicle if v.endswith('T') and v[0].isdigit()),'')
    if not length_ft:length_ft=next((v for v in want.vehicle if v.endswith('FT')),'')
    if not container and len(want.containers)==1:container=next(iter(want.containers))
    out=[];seen=set();other_route=0
    for row in rows:
        if not isinstance(row,dict) or row.get('_archived') or row.get('basis')!='ACTUAL':continue
        currency=norm(row.get('currency') or row.get('currencyCode') or 'MYR')
        if currency not in ('MYR','RM'):continue
        # Never include rows identified as OCR candidates that were not reviewed.
        if str(row.get('amountQuality') or '').upper() in ('OCR_UNVERIFIED','UNVERIFIED','MISSING','ESTIMATED'):continue
        if str(row.get('auditStatus') or '').upper() in ('REJECTED','PENDING','OCR_REVIEW_REQUIRED'):continue
        description=str(row.get('description') or row.get('displayDescription') or '')
        got=row_fee(row)
        relation=fee_map.same_fee(want,got) if want.types and got.types else ('same' if name_match(fee,description) else '')
        if not relation:continue
        route_matches=route_complete and fee_map.place_match(route_o,row.get('origin'),row.get('sourceFrom'),got.origin) \
            and fee_map.place_match(route_d,row.get('dest'),row.get('sourceTo'),got.destination)
        row_from=next((str(v) for v in (row.get('origin'),row.get('sourceFrom'),got.origin) if v),'')
        row_to=next((str(v) for v in (row.get('dest'),row.get('sourceTo'),got.destination) if v),'')
        if route_complete and not route_matches and (
                (row_to and not fee_map.place_match(route_d,row.get('dest'),row.get('sourceTo'),got.destination)) or
                (row_from and not fee_map.place_match(route_o,row.get('origin'),row.get('sourceFrom'),got.origin))):
            other_route+=1   # 1C26: another lane (e.g. to Surabaya when Kuching was asked) — not shown at all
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
        def eq(a,b):return a.replace(' ','').replace('FT','').replace('T','')==b.replace(' ','').replace('FT','').replace('T','') if a and b else a==b
        same_equipment=(not requested_t or eq(observed_t,requested_t)) and (not requested_ft or eq(observed_ft,requested_ft)) and (not requested_container or observed_container==requested_container)
        # Never call a transport rate equivalent without an explicit vehicle specification.
        fee_std=norm(fee_names.standard(fee))        # V1C·9: "O/F", "Sea Frt", "Tranportation" count like the full names
        transport_sensitive=want.primary=='TRANSPORT' or any(x in fee_std for x in ('TRANSPORT','TRUCK','HAULAGE','LOW LOADER','LORRY'))
        ocean_sensitive=want.primary=='OCEAN_FREIGHT' or any(x in fee_std for x in ('OCEAN FREIGHT','SEA FREIGHT','BARGE FREIGHT'))
        has_required_spec=(not transport_sensitive or bool(requested_t or requested_ft or requested_container)) and (not ocean_sensitive or bool(requested_container or required in ('CBM','M3','RT')))
        # A legacy source with no independent audit marker is a candidate, not certified history.
        audit_state=str(row.get('auditStatus') or '').upper()
        evidence_trusted=bool(row.get('verificationId') or row.get('verifiedAt') or 'FEE_LEVEL_VERIFIED' in audit_state or 'LINE_VERIFIED' in audit_state)
        if str(row.get('status') or '').upper() in ('CHECK SOURCE','REVIEW REQUIRED','UNVERIFIED'):evidence_trusted=False
        comparable=relation=='same' and route_matches and same_uom and same_equipment and has_required_spec and evidence_trusted
        source=str(row.get('sourceDocument') or row.get('source') or 'Source not specified')
        # Deduplicate identical invoice charges regardless of ingestion channel,
        # without collapsing distinct service descriptions within one invoice.
        ident=(norm(row.get('invoiceRef')),norm(vendor),norm(description),date,round(value,2),qty,unit)
        if ident in seen:continue
        seen.add(ident)
        why=('Matching route, fee, UOM and available equipment' if comparable else
             'Related fee (a bundle or an extra detail), not the same charge; reference only' if relation!='same' else
             'Route not recorded on this invoice line; reference only' if not route_matches else
             'Fee lacks fee-level verification, or UOM / equipment differs; not a certified unit rate')
        out.append({'id':str(row.get('id') or ''),'invoice':str(row.get('invoiceRef') or 'Not stated'),'date':date,
                    'supplier':vendor,'fee':description,'mappedAs':got.label,'net':round(value,2),'quantity':qty,'uom':str(row.get('uom') or ''),
                    'unitRate':round(value/qty,2) if comparable else None,'source':source,'year':date[:4],
                    'auditEvidence':audit_state or ('Verification record' if evidence_trusted else 'Not independently verified'),
                    'comparable':comparable,'routeMatches':bool(route_matches),'reason':why,
                    'origin':row_from,'destination':row_to,'container':observed_container,'tonnage':observed_t,'lengthFt':observed_ft,
                    'project':str(row.get('projectNo') or row.get('shipment') or ''),'evidenceTrusted':evidence_trusted,
                    # V1C·20: same fee and same route, but not certified (Excel register, other UOM / equipment): a guide only
                    'sameFeeSameRoute':bool(relation=='same' and route_matches and same_equipment),
                    'indicativeRate':round(value/guide_qty,2) if relation=='same' and route_matches and same_equipment and guide_qty and guide_qty>0 else None,
                    'indicativeUom':'TRIP' if excel_trip else str(row.get('uom') or '')})
    out.sort(key=lambda x:x['date'],reverse=True)
    out.sort(key=lambda x:not x['routeMatches'])
    comparable=[x for x in out if x['comparable']][:limit]
    review=[x for x in out if not x['comparable']][:limit]
    note=('No certified same-route ACTUAL rate available; reference records below are not directly comparable.' if not comparable else
          'Comparable rates require fee-level verification, exact route, same fee, UOM and equipment; other records are shown separately for review.')
    if not route_complete:note='Fill Origin and Destination (or write the route in the fee name, e.g. “Transport BSB to Soon Hoe Packing”) to compare rates. '+note
    if other_route:note+=' %d record(s) of this fee on other routes are not shown.'%other_route
    return {'comparable':comparable,'review':review,'matchingCount':len(out),'otherRouteCount':other_route,
            'feeType':want.label or 'Not recognised — matched by spelling','route':{'origin':route_o,'destination':route_d,'fromFeeName':bool(want.origin or want.destination)},
            'criteria':{'fee':fee,'feeType':want.label,'origin':route_o,'destination':route_d,'supplier':supplier or 'Any supplier','uom':uom,'tonnage':tonnage,'lengthFt':length_ft,'container':container,'currency':'MYR'},
            'note':note}
