"""Source-linked Excel records injected into the existing 8-stage ledger.
Rows preserve workbook evidence. Excel amounts are separately sourced, not consolidated spend.
"""
import json, hashlib, re, os, tempfile
from pathlib import Path
import land_analysis as land
import fee_codes

LIBRARY_NAME='Logistic Land to Land Analysis.xlsx'
# 1C40: the generated file says how it was made; an older one (a trip on two sheets counted twice) is made again
GENERATION='1C40 one row per trip'


_TAG={'tag':'','at':0.0}
_CODE=[]


def _code_hash():
    """The rules that turn a register row into a fee (this file and land_analysis.py): a new version of either makes
    a new file even when the register is the same."""
    if not _CODE:
        h=hashlib.sha1()
        for f in (Path(__file__),Path(land.__file__)):
            try:h.update(f.read_bytes())
            except OSError:pass
        _CODE.append(h.hexdigest()[:12])
    return _CODE[0]


def current_tag(root,max_age=20.0):
    """1C42 · A short tag of what web/excel_unified_records.js must contain now: the database's own fingerprints of the
    register and its classifications (a few bytes from Supabase) and the rules. The same on every server process, so
    a browser that already has the file is answered "not modified" by any of them — without building the 2 MB file
    or reading the register. '' when the database cannot tell (then the file is served as it is)."""
    import time as _t
    now=_t.time()
    if _TAG['tag'] and now-_TAG['at']<max_age:return _TAG['tag']
    try:
        import db_backend as db
        con=db.connect(str(Path(root)/'postgresql_connection'))
        try:
            v1=con.execute(land.ACTIVE_VERSION_SQL).fetchone()[0]
            try:v2=con.execute(land.CLASS_VERSION_SQL).fetchone()[0]
            except Exception:
                try:con.rollback()
                except Exception:pass
                v2=''
        finally:
            try:con.close()
            except Exception:pass
    except Exception:
        return ''
    if not v1:return ''
    tag=hashlib.sha1(('%s|%s|%s|%s'%(GENERATION,_code_hash(),v1,v2)).encode()).hexdigest()[:24]
    _TAG.update(tag=tag,at=now)
    return tag


def file_tag(path):
    """The tag written in the first line of the file by make_js ('' for a file without one)."""
    try:
        with open(path,encoding='utf-8') as f:
            m=re.search(r'tag:([0-9a-f]{24})',f.read(300))
        return m.group(1) if m else ''
    except OSError:
        return ''


def is_current(path):
    """Was web/excel_unified_records.js made by this version of the rules?"""
    try:
        with open(path,encoding='utf-8') as f:
            return GENERATION in f.read(400)
    except OSError:
        return False

def classify(r):
    if r.get('fee_description'):return land.suggest_service(r) if not re.fullmatch(r'\d{2}[A-Z]{1,2}',str(r.get('service_code') or '')) else str(r['service_code'])
    if re.fullmatch(r'\d{2}[A-Z]{1,2}', str(r.get('service_code') or '')):
        return str(r['service_code'])
    origin=' '.join(str(r.get(k) or '') for k in ('origin','origin_company')).upper()
    dest=' '.join(str(r.get(k) or '') for k in ('destination','destination_company')).upper()
    if re.search(r'PORT|JETTY|TERMINAL',dest): return '02D'
    if re.search(r'PORT|JETTY|TERMINAL',origin): return '07A'
    if re.search(r'WAREHOUSE|SUBCONTRACTOR|SUPPLIER|DEPOT',dest): return '02A'
    return '02B'

def record_id(sheet, row_key):
    """The record id of a register row: deterministic across uploads, never the same for two sheets."""
    return 10_000_000 + int(hashlib.sha256((str(sheet)+':'+str(row_key)).encode()).hexdigest()[:11],16)


def to_fee(r):
    code=classify(r)
    sheet=str(r['source_sheet']); row=int(r['source_row'])
    # Source row key is deterministic across uploads; avoid mixing same row number from different sheets.
    ident=record_id(sheet,r['row_key'])
    supplier=str(r.get('supplier') or 'Not supplied')
    tonne=r.get('tonnage') or r.get('vehicle_specs') or (str(r.get('tonnage_t'))+'T' if r.get('tonnage_t') is not None else '')
    ft=r.get('length_ft') or (str(r.get('length_ft_numeric'))+'FT' if r.get('length_ft_numeric') is not None else '')
    spec=' / '.join(str(x) for x in (r.get('lorry_type'),tonne,ft) if x)
    # Preserve the specific pickup/delivery company alongside the city/state.
    # Never collapse a destination company to merely JOHOR / PAHANG.
    def endpoint(company, locality):
        company=str(company or '').strip(); locality=str(locality or '').strip()
        if company and locality and company.casefold()!=locality.casefold():
            return company+' · '+locality
        return company or locality or 'Not supplied'
    o=endpoint(r.get('origin_company'),r.get('origin'))
    d=endpoint(r.get('destination_company'),r.get('destination'))
    fee_mode=bool(str(r.get('fee_description') or '').strip())
    details=str(r.get('fee_description')).strip() if fee_mode else f'{o} to {d} · {spec or "Land transport"} · DO {r.get("do_no") or "not supplied"}'
    amount=r.get('invoice_rm'); gross=r.get('total_rm')
    if fee_mode and amount is None and r.get('quote_rm') is not None:amount=r.get('quote_rm')
    actual_basis=str(r.get('source_basis') or 'UNVERIFIED') if fee_mode else 'ACTUAL'
    if actual_basis not in ('ACTUAL','QUOTED','UNVERIFIED'):actual_basis='UNVERIFIED'
    fee_qty=r.get('quantity') if fee_mode else None
    fee_uom=str(r.get('uom') or '') if fee_mode else ''
    fee_equipment=str(r.get('equipment') or '') if fee_mode else ''
    raw_project=str(r.get('project_no') or '').strip()
    valid_project=land.normalize_project_number(raw_project)
    source_fields=dict(r)
    if raw_project and not valid_project:source_fields['source_project_raw']=raw_project
    project_label=valid_project or 'Not recorded'
    return {
       'id':ident,'stage':code[:2],'code':code,'service':(fee_codes.NAMES.get(code) or 'Fee from Excel') if fee_mode else 'Inland transport / delivery',   # 1D21: its service by name
       'projectNo':project_label, 'shipment':project_label,
       'legacyShipment':valid_project or '', 'invoiceRef':r.get('invoice_no') or '',
       'supplier':supplier,'supplierFull':supplier,'origin':o,'dest':d,'container':str((fee_equipment if fee_mode else ft or r.get('lorry_type')) or ''),
       'equipmentDisplay':(fee_equipment if fee_mode else spec or 'Truck / lorry'), 'equipmentEvidence':'EXCEL_SOURCE',
       'weightKg':None,'basis':actual_basis,'description':details,'displayDescription':details,
       'netRM':amount if isinstance(amount,(float,int)) else None,
       'sstRM':r.get('sst_rm'),'grossRM':gross if isinstance(gross,(float,int)) else None,
       'status':'SOURCE-LINKED','auditStatus':'EXCEL FEE CLASSIFICATION · REVIEW REQUIRED' if fee_mode else 'SOURCE-DERIVED SERVICE',
       'source':f'Workbook / {sheet} / Row {row}','sourceDocument':r.get('source_workbook_name') or LIBRARY_NAME, 'sourceWorkbookSha':r.get('source_workbook_sha'),
       'sourcePages':f'{sheet} · Row {row}', 'sourceFrom':o,'sourceTo':d, 'originalStage':'Excel fee detail register' if fee_mode else 'Excel transport register', 'auditNote':('Fee line extracted from mapped Excel columns; service classification is a suggestion and scope requires human verification.' if fee_mode else 'ACTUAL source invoice amount from Excel transport register. Source-row overlap with PDF / other worksheets must be reconciled before using as deduplicated spend.')+(
           ' 1C40: the same trip (delivery order, invoice, amount, delivery date) is also on '+', '.join('%s row %s'%(x.get('sheet'),x.get('row')) for x in r.get('also_in') or [])+' — counted once.' if r.get('also_in') else ''),
       'invoiceDate':r.get('invoice_date'),'deliveryDate':r.get('delivery_date'),
       'serviceDate':r.get('delivery_date'),'notes':[], 'dateProvenance':'Invoice date taken from Excel invoice_date column, delivery date from delivery_date column; never inferred from one another',
       'quantity':fee_qty,'uom':fee_uom,
       'sourceType':'EXCEL','isExcelSource':True,'excludeOperationalCost':actual_basis=='UNVERIFIED',
       # 1C40: the ids its copies on another sheet had — an edit or archive made on a copy still applies to this trip
       **({'aliasIds':[record_id(x.get('sheet'),x.get('row_key')) for x in r.get('also_in') or [] if x.get('row_key')]} if r.get('also_in') else {}),
       'excelSource':source_fields,
       'anchors': {'vehicleType':r.get('lorry_type') or '', 'vehicleRatedTonnage':str(tonne or ''), 'vehicleLengthFt':str(ft or ''), 'rateBasis':('Mapped Excel billing basis: '+str(fee_qty)+' '+fee_uom if fee_mode and fee_qty is not None else 'Billing quantity/UOM not independently verified' if fee_mode else 'Invoice NET for source transport record; billed quantity/UOM not stated'), 'distanceKm':r.get('distance_km'), 'anchorEvidence':f'{sheet} · Row {row}', 'measurementBasis':'Vehicle specification (not cargo loading): '+str(spec or 'not provided'), 'loadPoint':o, 'unloadPoint':d, 'transportMode':'Road / lorry' if (not fee_mode and r.get('lorry_type')) else ''},
    }

def make_js(root,tag=None):
    root=Path(root)
    if tag is None:tag=current_tag(root,0)
    # 1C33: the whole register in one go through the compressed snapshot (same rows, same order). Page by page it read
    # every classification again for each 500 rows — on each new cloud server process (Supabase egress).
    rows=land.records_for_assistant(root)
    fees=[to_fee(r) for r in rows if str(r.get('source_basis') or '').upper()!='QUOTED']  # V1C: actual fees only
    keys=[x['id'] for x in fees]
    if len(keys)!=len(set(keys)):raise ValueError('Unstable Excel record ID collision')
    payload=json.dumps(fees,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    path=root/'web'/'excel_unified_records.js'
    # Atomic update: frontend never receives a partially-written 3 MB JS file.
    fd,tmp=tempfile.mkstemp(prefix='.bm_excel_',suffix='.js',dir=str(root/'web'))
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as output:
            output.write('/* Generated from PostgreSQL fee ledger. Source-linked records: '+str(len(fees))+' · '+GENERATION+(' · tag:'+tag if tag else '')+' */\nwindow.BM_UNIFIED_EXCEL='+payload+';\n')
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return {'excel':len(fees),'file':str(path),'unique_ids':len(set(keys)),'tag':tag}

if __name__=='__main__':print(make_js(Path(__file__).resolve().parent.parent))
