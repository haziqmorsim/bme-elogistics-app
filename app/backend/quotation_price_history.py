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
           'mappedAs':got.label,'net':round(value,2),'quantity':num(row.get('quantity')),'uom':str(row.get('uom') or ''),
           'origin':next((str(v) for v in (row.get('origin'),row.get('sourceFrom'),got.origin) if v),''),
           'destination':next((str(v) for v in (row.get('dest'),row.get('sourceTo'),got.destination) if v),''),
           'container':observed_container,'tonnage':observed_t,'lengthFt':observed_ft,'source':str(row.get('sourceDocument') or row.get('source') or ''),
           'project':str(row.get('projectNo') or row.get('shipment') or ''),'otherRoute':True}
    return _measured(entry,row,saved)


def query(rows, *, fee, origin, destination, supplier='', uom='', tonnage='', length_ft='', container='', limit=25, saved=None):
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
    out=[];seen=set();other_route=0;others=[];seen_other={};mirrors={}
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
            other_route+=1   # 1C26: another lane (e.g. to Surabaya when Kuching was asked) — not a rate for this route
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
        if got.primary=='TRANSPORT' and _mirror(mirrors,_trip_identity(row,vendor,date,value)+(qty,unit),row):continue
        seen.add(ident)
        why=('Matching route, fee, UOM and available equipment' if comparable else
             'Related fee (a bundle or an extra detail), not the same charge; reference only' if relation!='same' else
             'Route not recorded on this invoice line; reference only' if not route_matches else
             'Fee lacks fee-level verification, or UOM / equipment differs; not a certified unit rate')
        out.append(_measured({'id':str(row.get('id') or ''),'invoice':str(row.get('invoiceRef') or 'Not stated'),'date':date,
                    'supplier':vendor,'fee':description,'mappedAs':got.label,'net':round(value,2),'quantity':qty,'uom':str(row.get('uom') or ''),
                    'unitRate':round(value/qty,2) if comparable else None,'source':source,'year':date[:4],
                    'auditEvidence':audit_state or ('Verification record' if evidence_trusted else 'Not independently verified'),
                    'comparable':comparable,'routeMatches':bool(route_matches),'reason':why,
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
    if not route_complete:note='Fill Origin and Destination (or write the route in the fee name, e.g. “Transport BSB to Soon Hoe Packing”) to compare rates. '+note
    others=[o for o in others if o.get('perKm')]
    others.sort(key=lambda x:x['date'],reverse=True)
    if other_route:note+=' %d record(s) of this fee on other routes are not rates for this route%s.'%(
        other_route,' — %d of them are compared per km below'%min(len(others),60) if others else '')
    # 1C40: the km of the quotation's own route by the same rules as the history lines (route survey), for a quotation
    # whose Origin / Destination were typed rather than picked on the map
    import fee_km
    rk=fee_km.route(route_o,route_d,saved) if route_complete else {}
    route_km={'km':rk.get('km'),'mode':rk.get('mode'),'label':rk.get('label') or rk.get('reason') or '',
              'legs':[{'mode':l.get('mode'),'km':l.get('km'),'from':fee_km.place(l.get('from')).split(',')[0],'to':fee_km.place(l.get('to')).split(',')[0]}
                      for l in (rk.get('legs') or [])]} if rk else None
    return {'comparable':comparable,'review':review,'matchingCount':len(out),'otherRouteCount':other_route,'otherRoutes':others[:60],'routeKm':route_km,
            'feeType':want.label or 'Not recognised — matched by spelling','route':{'origin':route_o,'destination':route_d,'fromFeeName':bool(want.origin or want.destination)},
            'criteria':{'fee':fee,'feeType':want.label,'origin':route_o,'destination':route_d,'supplier':supplier or 'Any supplier','uom':uom,'tonnage':tonnage,'lengthFt':length_ft,'container':container,'currency':'MYR'},
            'note':note}


def _slim(x):
    return {k: x.get(k) for k in ('invoice', 'date', 'supplier', 'fee', 'unitRate', 'uom', 'quantity', 'net', 'origin', 'destination',
                                  'project', 'source', 'auditEvidence', 'tonnage', 'lengthFt', 'container')}


def batch(rows, *, origin, destination, lines, saved=None, limit_lines=40):
    """1C64 · Price change vs earlier invoices, for every fee line of a quotation at once.

    lines: [{key, fee, tonnage, lengthFt, container, suppliers: [{id, name, uom, rate}]}]. For each line and supplier
    only the strict comparable ACTUAL invoices count (query(): same fee, same route, same unit, same equipment,
    fee-level verified) — the same rule as the History check. Per supplier: its own earlier invoices (the latest is
    the price it is compared with) and the latest of any supplier. Nothing is asserted without a reference."""
    from cost_history import strict_uom, supplier_history_matches
    out = {}
    for ln in (lines or [])[:limit_lines]:
        if not isinstance(ln, dict):
            continue
        key = str(ln.get('key') or '')[:80]
        fee = str(ln.get('fee') or '').strip()[:200]
        if not key or not fee:
            continue
        sups = [s for s in (ln.get('suppliers') or []) if isinstance(s, dict)][:12]
        by_uom = {}
        for s in sups:
            by_uom.setdefault(strict_uom(s.get('uom')), []).append(s)
        res = {'fee': fee, 'suppliers': {}}
        for u, group in by_uom.items():
            if not u:
                for s in group:
                    res['suppliers'][str(s.get('id') or '')] = {'uom': str(s.get('uom') or ''), 'own': [], 'any': [],
                                                                'why': 'No unit on this rate — rates are only compared per the same unit'}
                continue
            q = query(rows, fee=fee, origin=origin, destination=destination, supplier='', uom=u,
                      tonnage=str(ln.get('tonnage') or ''), length_ft=str(ln.get('lengthFt') or ''),
                      container=str(ln.get('container') or ''), limit=400, saved=saved)
            res.setdefault('feeType', q.get('feeType'))
            res.setdefault('route', q.get('route'))
            strict = q.get('comparable') or []
            for s in group:
                name = str(s.get('name') or '').strip()
                own = [x for x in strict if name and supplier_history_matches(name, x.get('supplier'))]
                why = '' if strict else ('Fill Origin and Destination to compare' if not (q.get('route') or {}).get('destination') or not (q.get('route') or {}).get('origin')
                                         else 'No verified invoice for this fee, route, unit and equipment')
                if strict and not own:
                    why = 'This supplier has not invoiced this fee on this route in this unit before'
                res['suppliers'][str(s.get('id') or '')] = {'uom': u, 'own': [_slim(x) for x in own[:6]], 'ownCount': len(own),
                                                            'any': [_slim(x) for x in strict[:3]], 'anyCount': len(strict), 'why': why}
        out[key] = res
    return {'lines': out, 'basis': 'Only fee-level verified ACTUAL invoices with the same fee, route, unit and equipment count '
                                   '(the same rule as the History check)'}
