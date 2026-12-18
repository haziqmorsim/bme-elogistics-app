"""Invoice-only backend services. OCR suggestions are NOT certified charges.
Imports are written in a single PostgreSQL transaction after independent server validation.
"""
import json, re, db_backend as db, datetime, hashlib, difflib, math
from pathlib import Path
from invoice_scanner import scan_pdf, parse_page
def _map(name):
    # 1C59: a program folder without its data folder (a new folder instead of the old one) still starts
    f=Path(__file__).resolve().parent.parent/'data'/name
    try:return json.loads(f.read_text(encoding='utf-8'))
    except (OSError,ValueError):return {}
PROJECT_MAP=_map('project_number_mapping.json')

DATE_PATTERN = re.compile(r'^\d{2}/\d{2}/\d{4}$')
CODE_PATTERN = re.compile(r'^(?:0[1-9]|[1-9][0-9])[A-Z]{1,2}$')

def iso_date(text):
    val=str(text or '').strip()
    if not val: return ''
    if not DATE_PATTERN.fullmatch(val): raise ValueError(f'Invalid date {val!r}, expected DD/MM/YYYY')
    try: dt=datetime.datetime.strptime(val,'%d/%m/%Y')
    except ValueError: raise ValueError(f'Impossible date {val!r}') from None
    if not 2000 <= dt.year <= 2050: raise ValueError('Date outside supported range 2000–2050')
    return dt.strftime('%Y-%m-%d')

def clean(value,maxlength=250):
    return ' '.join(str(value or '').split())[:maxlength]

def amount(value):
    if value is None or isinstance(value,bool) or value=='': raise ValueError('Every imported fee needs a verified NET RM amount')
    try: out=float(value)
    except (ValueError,TypeError): raise ValueError('Invalid fee NET amount') from None
    if not math.isfinite(out) or not 0 <= out <= 1_000_000_000: raise ValueError('Amount must be a finite value between RM0 and RM1 billion')
    return round(out+1e-10,2)

def scan_text(payload):
    text=payload.get('text','')
    if not isinstance(text,str) or not text.strip() or len(text)>250_000: raise ValueError('Valid invoice text is required (maximum 250000 characters)')
    page=parse_page(1,text,'Pasted text')
    if not page['fees']:
        # Pasted descriptions may not have the sequential row-number format of OCR table rows.
        from invoice_scanner import suggest_code
        for n,line in enumerate(text.splitlines(),1):
            raw=line.strip()
            if not raw or re.search(r'^(?:SUBTOTAL|GRAND TOTAL|TOTAL|SST|TAX|INVOICE|DATE)\b',raw,re.I): continue
            m=re.search(r'\bRM\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})|[0-9]+\.[0-9]{2})\b',raw,re.I)
            if not m:continue
            desc=raw[:m.start()].strip(' :-\t')
            if len(desc)<3: continue
            code,reason,warnings=suggest_code(desc,raw)
            page['fees'].append({'lineNumber':n,'description':desc,'rawText':raw,'page':1,'code':code,'stage':code[:2] if code else '', 'service':'','netRM':float(m.group(1).replace(',','')),'sstRM':None,'grossRM':None,'serviceDate':'','warnings':warnings,'reason':reason,'confidence':'review','confirmed':False})
    doc={k:page.get(k) for k in ('supplier','supplierShort','supplierEvidence','invoiceRef','invoiceRefEvidence','invoiceDate','serviceDate','deliveryDate','arrivalDate','dateEvidence','summary','shipmentMeasurements','invoiceTerms','invoiceTermType','invoiceTermEvidence','documentType')}
    from invoice_scanner import extract_invoice_terms
    doc.update(extract_invoice_terms(text))
    doc.update({'pages':[1],'fees':page['fees'],'warnings':['Pasted text was not checked against a PDF image. Verify all fields.'],'reviewStatus':'REQUIRES HUMAN REVIEW'})
    from invoice_scanner import invoice_quality
    invoice_quality(doc)
    return {'pageCount':1,'pagesScanned':[1],'invoices':[doc],'pageErrors':[], 'notice':'Review every field. No data imported.'}

def _history_held(indexes, scan_lines, doc):
    """1C86: the scanned lines the reviewer left out because the trip is already in the Excel land register.
    Each one is looked up in the register again; a line that is not there makes the import fail."""
    if not indexes:
        return []
    if not isinstance(indexes, list) or len(indexes) > len(scan_lines):
        raise ValueError('Invalid list of lines held back as already in the history')
    import trip_history, land_analysis
    rows = land_analysis.records_for_assistant(Path(__file__).resolve().parent.parent)
    supplier = doc.get('supplierShort') or doc.get('supplier') or ''
    held, used = [], set()
    for k in indexes:
        if not isinstance(k, int) or k < 0 or k >= len(scan_lines) or not isinstance(scan_lines[k], dict):
            raise ValueError('Invalid line held back as already in the history')
        f = scan_lines[k]
        if f.get('tripExtra') and f.get('alreadyInHistory'):
            held.append(f)       # a charge of a held trip, counted in the same register row
            continue
        kind, row, _ = trip_history.match(f, supplier, doc.get('invoiceRef'), rows, used)
        if kind not in ('same', 'differs'):
            raise ValueError('Line %s was held back as already in the history, but the Excel land register has no such trip — import it or remove it.' % (f.get('lineNumber') or k + 1))
        used.add(row.get('row_key') or id(row))
        held.append(f)
    return held


def validate_and_import(db_path, baseline_path, request):
    if not isinstance(request,dict): raise ValueError('Invalid import payload')
    doc=request.get('invoice');lines=request.get('lines');src=re.sub(r'\s*\(\d+\)(?=\.pdf$)','',clean(request.get('sourceFile'),180),flags=re.I)
    if not isinstance(doc,dict) or not isinstance(lines,list) or not 1<=len(lines)<=100: raise ValueError('Choose 1–100 reviewed fee lines')
    ref=clean(doc.get('invoiceRef'),100)
    supplier=clean(doc.get('supplier'),180)
    if not ref or not supplier: raise ValueError('Verified supplier and invoice number are required')
    # 1C26: the manual "count the fee rows" sign-off was removed (the scan proves the amounts against the printed
    # totals; every line is still confirmed one by one). An older page that still sends a count is checked as before.
    source_count=doc.get('verifiedSourceFeeCount')
    if source_count not in (None,'') and not isinstance(source_count,bool) and isinstance(source_count,(int,float)) \
            and float(source_count).is_integer() and int(source_count)!=len(doc.get('fees') or []):
        raise ValueError('Original PDF fee-row count does not match reviewed fee candidates; add every missing charge before importing')
    if str(doc.get('documentType') or '').upper() == 'MULTI_SUPPLIER_COMPARISON':
        raise ValueError('Multi-supplier quotation comparison cannot be imported as a single invoice. Use Quotation Workspace.')
    if str(doc.get('documentType') or '').upper() in ('CREDIT_NOTE','PROFORMA') or re.search(r'CN$',ref,re.I):
        raise ValueError('Credit Note / Proforma requires a separate approved workflow; normal ACTUAL fee import is blocked.')
    header_fields=('supplier','supplierShort','invoiceRef','invoiceDate','serviceDate','deliveryDate','arrivalDate','shipment','origin','dest','container','basis','shipmentWeightKg','shipmentVolumeM3','shipmentPackageCount','invoiceTerms','invoiceTermType')
    approved_header=doc.get('headerConfirmation')
    if doc.get('headerConfirmed') is not True or not isinstance(approved_header,dict):
        raise ValueError('Confirm Invoice Details before importing fee lines')
    if any(str(approved_header.get(k,'')).strip()!=str(doc.get(k) if doc.get(k) is not None else '').strip() for k in header_fields):
        raise ValueError('Invoice details changed after confirmation. Reconfirm the invoice header')

    term=clean(doc.get('invoiceTerms'),120)
    term_type=clean(doc.get('invoiceTermType'),20) or 'Unverified'
    if term_type not in ('Payment','Delivery','Other','Unverified'):
        raise ValueError('Invalid invoice term type')
    if term_type in ('Payment','Delivery','Other') and not term:
        raise ValueError('Enter the printed invoice term or select Unverified')
    if term and term_type=='Unverified':
        raise ValueError('Classify the invoice term as Payment, Delivery or Other before importing')
    # OCR candidates are suggestions until invoice header confirmation.
    # User-confirmed shipment measurements. Never interpret invoice total as per-line truck load.
    confirmed_measurements={}
    for k in ('shipmentWeightKg','shipmentVolumeM3','shipmentPackageCount'):
        raw=doc.get(k)
        if raw not in (None,''):
            try: value=float(raw)
            except (TypeError,ValueError):raise ValueError(f'{k} must be numeric')
            if not (math.isfinite(value) and 0<value<1e9):raise ValueError(f'{k} must be finite, positive and realistic')
            confirmed_measurements[k]=value
    measurement_source=clean(str(doc.get('shipmentMeasurements',{}).get('measurementEvidence',[])),400)
    if confirmed_measurements:
        confirmed_measurements['shipmentAnchorEvidence']='Invoice '+ref+' / '+src+' / PDF pages '+','.join(map(str,doc.get('pages') or []))+'; reviewed in Invoice Intelligence; '+measurement_source
        confirmed_measurements['measurementSource']='OCR_REVIEWED_AND_USER_CONFIRMED'
        confirmed_measurements['measurementScope']='WHOLE_INVOICE_SHIPMENT_NOT_INDIVIDUAL_FEE'
    if not src: src='Original PDF not stored by server'
    basis=doc.get('basis','ACTUAL')
    if basis not in ('ACTUAL','QUOTED'): raise ValueError('Record basis must be Actual or Quoted')
    dates={k:iso_date(doc.get(k)) for k in ['invoiceDate','serviceDate','deliveryDate','arrivalDate']}
    if not all(isinstance(line,dict) and line.get('confirmed') is True for line in lines): raise ValueError('Every imported line must be explicitly approved')
    allowed={x['code']:x['service'] for x in json.loads(Path(baseline_path).read_text(encoding='utf8')) if x.get('code')}
    import fee_codes   # 1C86: the lorry stages (02A supplier transfers, 02C return to the factory, 02E factory to factory) are valid codes too
    for k,v in fee_codes.LAND_NAMES.items():allowed.setdefault(k,v)
    # V1C22: every code in the Service Code list may be used, not only codes that already have a ledger record
    # (07A 'Arrival port → customer / site transport' was offered and suggested, then refused at import)
    try:
        from invoice_scanner import SERVICE as _service_list
        for _code, _name in _service_list.items():
            allowed.setdefault(_code, _name)
    except ImportError:
        pass
    # Accept only custom taxonomy values persisted in the app state, never arbitrary client codes.
    # V130A fix: "as db" shadowed the db_backend module and raised UnboundLocalError on every import.
    with db.connect(db_path,timeout=15) as state_conn:
        saved_row=__import__('snapshots').app_state_row(state_conn)
    saved_state=json.loads(saved_row[0]) if saved_row else {}
    tax=saved_state.get('taxonomy') if isinstance(saved_state,dict) else None
    tax=tax if isinstance(tax,dict) else {}
    custom_stages=tax.get('stages') if isinstance(tax.get('stages'),dict) else {}
    custom_services=tax.get('services') if isinstance(tax.get('services'),dict) else {}
    known_stages={code[:2] for code in allowed} | {k for k,v in custom_stages.items() if re.fullmatch(r'(?:0[1-9]|[1-9][0-9])',k) and isinstance(v,str) and v.strip()}
    for code,name in custom_services.items():
        if CODE_PATTERN.fullmatch(code) and code[:2] in known_stages and isinstance(name,str) and 1<=len(name.strip())<=120 and code not in allowed:
            allowed[code]=name.strip()
    if not allowed: raise ValueError('Missing baseline service-code reference')
    normalized=[]
    for j,line in enumerate(lines,1):
        desc=clean(line.get('description'),900)
        code=clean(line.get('code'),12).upper()
        if not desc or not CODE_PATTERN.fullmatch(code) or code not in allowed: raise ValueError(f'Fee {j}: enter valid description and Service Code')
        net=amount(line.get('netRM'))
        shipment=clean(line.get('shipment') or doc.get('shipment'),120)
        legacy_shipment=shipment if shipment in PROJECT_MAP else ''
        shipment=PROJECT_MAP.get(shipment,shipment)
        trip = line.get('tripDetails') is True
        origin=clean(line.get('origin') or ('' if trip else doc.get('origin')),200)
        dest=clean(line.get('dest') or ('' if trip else doc.get('dest')),200)
        if not shipment or not origin or not dest: raise ValueError(f'Fee {j}: Shipment, Origin and Destination are required')
        ld={k:iso_date(line.get(k) or ('' if trip else doc.get(k))) for k in ['serviceDate','deliveryDate','arrivalDate']}
        pg=line.get('page',1)
        if not isinstance(pg,int) or pg<1 or pg>300: raise ValueError(f'Fee {j}: invalid PDF page number')
        try: quantity=float(line.get('quantity') if line.get('quantity') not in (None,'') else 1)
        except (ValueError, TypeError): raise ValueError(f'Fee {j}: invalid quantity') from None
        if not (math.isfinite(quantity) and 0 < quantity <= 1000000):raise ValueError(f'Fee {j}: quantity must be finite and positive')
        # V1C22: road distance worked out (or typed) in Invoice Intelligence for this fee's origin -> destination
        road_km=None
        if line.get('distanceKm') not in (None,''):
            try:road_km=float(line.get('distanceKm'))
            except (TypeError,ValueError):raise ValueError(f'Fee {j}: road km must be a number') from None
            if not (math.isfinite(road_km) and 0<road_km<=6000):raise ValueError(f'Fee {j}: road km must be between 0 and 6000')
            road_km=round(road_km,1)
        normalized.append({'roadKm':road_km,'roadKmSource':clean(line.get('distanceSource'),120) if road_km else '','description':desc,'code':code,'net':net,'quantity':quantity,'uom':clean(line.get('uom') or 'UNIT',32),'shipment':shipment,'legacyShipment':legacy_shipment,'origin':origin,'dest':dest,'container':clean(line.get('container') or ('' if trip else doc.get('container')),80),'dates':ld,'page':pg,'lineNumber':int(line.get('lineNumber') or j),'rawText':clean(line.get('rawText'),950),'reason':clean(line.get('reason'),300),
                           'trip': {field:clean(line.get(field),80 if field!='deliveryOrderRefs' else 160)
                                    for field in ('tonnage','lengthFt','deliveryOrderRefs','vehicleRegistration','vehicleMarker')} if trip else {}})
    scan_lines=doc.get('fees',[])
    if not isinstance(scan_lines,list): raise ValueError('Invalid invoice review snapshot')
    # New invoice imports must not silently omit scanned fee candidates.
    # For an existing invoice, advanced missing-fee imports can intentionally be partial.
    # 1C86: lines held back because the trip is already in the Excel land register — checked again here, never trusted blind
    held=_history_held(request.get('historyHeld'),scan_lines,doc)
    if not request.get('allowExistingInvoice') and len(lines)+len(held)!=len(scan_lines):
        raise ValueError('Some detected invoice fee rows are not approved. Review or remove incorrect candidates before importing a new invoice.')
    printed=doc.get('summary',{}).get('netRM') if isinstance(doc.get('summary'),dict) else None
    complete=bool(scan_lines) and all(isinstance(x,dict) and x.get('netRM') not in (None,'') for x in scan_lines)
    if printed is not None and complete:
        line_total=round(sum(float(x['netRM']) for x in scan_lines),2)
        if abs(line_total-float(printed))>.03 and not request.get('acceptMismatch'):
            raise ValueError('Invoice line NET sum differs from printed NET. Check PDF or explicitly acknowledge discrepancy')
    # Reconcile the actual APPROVED lines, not merely the old OCR candidates.
    # An operator may correct OCR prices; the source snapshot then differs.
    approved_total=round(sum(r['net'] for r in normalized)+sum(float(x.get('netRM') or 0) for x in held),2)
    approved_discrepancy=(round(approved_total-float(printed),2) if printed is not None else None)
    if printed is not None and approved_discrepancy is not None and abs(approved_discrepancy)>.03 and request.get('acceptMismatch') is not True:
        raise ValueError(f'APPROVED fee NET RM{approved_total:.2f} differs from printed invoice NET RM{float(printed):.2f}; review the original PDF or explicitly acknowledge the mismatch.')
    if str(doc.get('documentType') or '').upper()=='MULTI_SUPPLIER_COMPARISON':
        raise ValueError('Comparison document cannot be saved as a single invoice')
    # Detect collisions within one approval payload (including common OCR line duplicates).
    seen=set()
    for rec in normalized:
        key=(rec['page'],rec['lineNumber'],rec['description'].casefold(),rec['net'],rec['shipment'])
        if key in seen: raise ValueError('Duplicate fee line found in selected approval payload')
        seen.add(key)
    with db.connect(db_path,timeout=20) as con:
        con.execute('BEGIN IMMEDIATE')
        state_row=__import__('snapshots').app_state_row(con)
        state=json.loads(state_row[0]) if state_row else {'version':2,'overrides':{},'archived':{},'history':[]}
        if state.get('version')!=2 or not isinstance(state.get('overrides'),dict): raise ValueError('Fee state format invalid')
        overrides=state['overrides'];archived=state.setdefault('archived',{})
        originals=[json.loads(r[0]) for r in con.execute('SELECT payload FROM baseline_fees')]
        existing=[overrides.get(str(x['id']),x) for x in originals]
        baseids={str(x['id']) for x in originals}
        existing += [v for k,v in overrides.items() if k not in baseids and isinstance(v,dict)]
        # Archived records still count as duplicates: soft deletes should not allow silent reimport.
        ref_norm=ref.casefold().replace(' ','')
        same_inv=[r for r in existing if clean(r.get('invoiceRef')).casefold().replace(' ','')==ref_norm]
        if same_inv and request.get('allowExistingInvoice') is not True:
            raise ValueError(f'Invoice {ref} is already present in {len(same_inv)} fee records. Import blocked. To add genuinely missing fees, enable the advanced option and check every charge.')
        for rec in normalized:
            for prev in same_inv:
                prior_desc=clean(prev.get('description') or prev.get('displayDescription')).casefold()
                same_desc = prior_desc == rec['description'].casefold()
                same_amount=abs(float(prev.get('netRM') or 0)-rec['net'])<.011
                same_context=clean(prev.get('shipment')).casefold()==rec['shipment'].casefold()
                close_description = difflib.SequenceMatcher(None,prior_desc,rec['description'].casefold()).ratio() >= 0.78
                if rec['trip'] and same_amount and rec['dates']['serviceDate'] == prev.get('serviceDate'):
                    previous_order = prev.get('deliveryOrderRefs')
                    if not previous_order and ' — ' in str(prev.get('description') or ''):
                        previous_order = prev['description'].partition(' — ')[2].split(' / ', 1)[0]
                    current_order = rec['trip'].get('deliveryOrderRefs')
                    same_order = current_order and previous_order and re.sub(r'\s+', '', current_order).casefold() == re.sub(r'\s+', '', str(previous_order)).casefold()
                    if same_order or (not (current_order and previous_order) and clean(prev.get('dest')).casefold() == rec['dest'].casefold()):
                        raise ValueError(f'This trip already exists in invoice {ref}: {rec["description"]} / RM{rec["net"]:.2f}')
                if (same_desc or close_description) and same_amount and same_context and clean(prev.get('code'))==rec['code']:
                    raise ValueError(f'Duplicate or near-duplicate fee already exists in invoice {ref}: {rec["description"]} / RM{rec["net"]:.2f}')
        at=datetime.datetime.now(datetime.timezone.utc).isoformat()
        ids=[int(str(r.get('id'))) for r in existing if str(r.get('id','')).isdigit()]
        next_id=max([511,*ids])+1
        records=[]
        for rec in normalized:
            pg=rec['page']
            rawkey='|'.join([ref_norm,str(pg),str(rec['lineNumber']),rec['description'].casefold(),f'{rec["net"]:.2f}',rec['shipment'].casefold()])
            import_key=hashlib.sha256(rawkey.encode()).hexdigest()
            if any(x.get('importKey')==import_key for x in existing): raise ValueError('This exact fee import key already exists in PostgreSQL')
            record={'id':next_id,'stage':rec['code'][:2],'code':rec['code'],'service':allowed[rec['code']], 'shipment':rec['shipment'],'projectNo':'MP0815' if rec['shipment'].startswith('MP0815-') else rec['shipment'],'legacyShipment':rec.get('legacyShipment',''),'supplier':clean(doc.get('supplierShort'),100) or supplier,'supplierFull':supplier,'origin':rec['origin'],'dest':rec['dest'],'container':rec['container'],'weightKg':None,'basis':basis,'description':rec['description'],'displayDescription':rec['description'],'source':f'Reviewed invoice / {src} / page {pg}','sourceFrom':rec['origin'],'sourceTo':rec['dest'],'originalStage':'Invoice Intelligence · Human verified','status':'CHECK SOURCE','notes':[rec['reason'],f'Original OCR: {rec["rawText"]}', 'NET amount manually verified; tax retained only at invoice level unless itemized'], 'netRM':rec['net'],'sstRM':None,'grossRM':None,'invoiceDate':dates['invoiceDate'], 'serviceDate':rec['dates']['serviceDate'], 'deliveryDate':rec['dates']['deliveryDate'], 'arrivalDate':rec['dates']['arrivalDate'], 'quoteDate':'', 'rawDate':'', 'uom':rec['uom'],'quantity':rec['quantity'],'unitPriceRM':round(rec['net']/rec['quantity'],4),'amountQuality':'OCR_HUMAN_APPROVED','importKey':import_key,'invoiceRef':ref,'dateProvenance':'User reviewed original invoice', 'sourceDocument':src,'sourcePages':str(pg),'invoiceTerms':term,'invoiceTermType':term_type,'invoiceTermEvidence':clean(doc.get('invoiceTermEvidence'),200),'shipmentAnchors':dict(confirmed_measurements),'invoiceReconciliation':{'approvedNetRM':approved_total,'printedNetRM':printed,'differenceRM':approved_discrepancy,'explicitMismatchAccepted':bool(request.get('acceptMismatch')) if approved_discrepancy is not None and abs(approved_discrepancy)>.03 else False},'auditStatus':'OCR_REVIEWED_TOTAL_MISMATCH' if approved_discrepancy is not None and abs(approved_discrepancy)>.03 else 'OCR_REVIEWED_NOT_INDEPENDENTLY_CERTIFIED','auditNote':f'Human-confirmed import. Printed invoice NET/SST/GROSS: {doc.get("summary")}. PDF binary not stored; keep the original file.'}
            if rec['trip']:
                record.update(rec['trip'])
                record['routeText'] = rec['origin'] + ' → ' + rec['dest']
            if rec.get('roadKm'):
                record['anchors']={'distanceKm':rec['roadKm'],'distanceBasis':rec.get('roadKmSource') or 'Road km from Invoice Intelligence',
                                   'rateBasis':'Road distance of this fee (origin → destination)'}
            overrides[str(next_id)]=record
            state['history'].append({'at':at,'action':'INVOICE_OCR_IMPORT','id':next_id,'after':record,'reason':f'User reviewed invoice {ref}, page {pg}'})
            records.append(record);next_id+=1
        state['history']=state['history'][-3000:]
        payload=json.dumps(state,ensure_ascii=False,separators=(',',':'))
        if len(payload.encode('utf8'))>8*1024*1024: raise ValueError('State limit exceeded; no fees were imported')
        if state_row:
            con.execute('INSERT INTO state_backups(payload,saved_at) VALUES (?,?)',(state_row[0],at))
        con.execute('INSERT INTO app_state (id,payload,saved_at) VALUES (1,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,saved_at=excluded.saved_at',(payload,at))
        con.execute('DELETE FROM state_backups WHERE id NOT IN (SELECT id FROM state_backups ORDER BY id DESC LIMIT 25)')
        con.commit()
    try:
        import fee_list_live_refresh;fee_list_live_refresh.notify_change()   # 1C58: fee_data_list follows
    except Exception:
        pass
    return {'ok':True,'imported':len(records),'ids':[r['id'] for r in records], 'invoiceRef':ref, 'notice':'Original baseline and other website pages were not modified.'}
