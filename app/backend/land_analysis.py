"""Land to land worksheet import with source-row audit and safe incremental updates.
No external spreadsheet dependencies: only XLSX workbook XML is read, never macro execution.
"""
import os, re, io, json, csv, zipfile, hashlib, db_backend as db, datetime, collections, threading
import xml.etree.ElementTree as ET
from pathlib import Path

NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
MAX_BYTES=24*1024*1024
DATASET='Land-to-Land Workbook'  # canonical dataset across renamed uploads
TARGET={'Analysis':('sheet1.xml',7),'Analysis (DAILY UPDATE )':('sheet4.xml',4)}
COLS={
 'Analysis':{'request_no':'B','requestor':'C','supplier':'D','origin_company':'E','origin':'F','destination_company':'G','destination':'H','distance_km':'I','lorry_type':'J','tonnage':'K','length_ft':'L','project_no':'M','delivery_date':'N','quote_rm':'O','invoice_rm':'P','variance_rm':'Q','sst_rm':'R','total_rm':'S','invoice_date':'T','invoice_no':'U','payment_date':'V','do_no':'W','lorry_no':'X','remarks':'Y'},
 'Analysis (DAILY UPDATE )':{'requestor':'A','project_no':'B','request_date':'C','origin_company':'D','origin':'E','destination_company':'F','destination':'G','supplier':'I','distance_km':'J','lorry_type':'K','vehicle_specs':'L','delivery_date':'M','quote_rm':'O','invoice_rm':'P','variance_rm':'Q','sst_rm':'R','total_rm':'S','invoice_date':'V','invoice_no':'W','do_no':'X','lorry_no':'Y','date_updated':'Z','payment_date':'AA'}
}
NUMERIC=('distance_km','quote_rm','invoice_rm','variance_rm','sst_rm','total_rm')
DATES=('request_date','delivery_date','invoice_date','payment_date','date_updated')
LOCK=threading.RLock()

def _cell_rows(z,filename,shared):
    with z.open('xl/worksheets/'+filename) as f:
        for _,el in ET.iterparse(f,events=('end',)):
            if el.tag != NS+'row':continue
            cells={}
            for c in el.findall(NS+'c'):
                match=re.match(r'[A-Z]+',c.attrib.get('r',''))
                if not match:continue
                v=c.find(NS+'v'); inline=c.find(NS+'is'); val=v.text if v is not None else None
                if c.get('t')=='s' and val is not None:
                    ix=int(val);val=shared[ix] if 0<=ix<len(shared) else None
                elif c.get('t')=='inlineStr' and inline is not None:
                    val=''.join(t.text or '' for t in inline.iter(NS+'t'))
                if val is not None:cells[match.group()]=str(val).strip()
            yield int(el.attrib.get('r',0)),cells
            el.clear()

def _strings(z):
    if 'xl/sharedStrings.xml' not in z.namelist():return []
    strings=[]
    with z.open('xl/sharedStrings.xml') as f:
        for _,el in ET.iterparse(f,events=('end',)):
            if el.tag==NS+'si':
                strings.append(''.join(t.text or '' for t in el.iter(NS+'t')))
                el.clear()
    return strings

def _num(v):
    if v is None:return None
    s=str(v).strip().replace(',','').replace('RM','').strip()
    if not s or s in ('??','-','N/A'):return None
    try:return float(s.replace('(','-').replace(')',''))
    except ValueError:return None

def _date(v):
    if not v:return None
    v=str(v).strip(); num=_num(v)
    if num is not None and 1<num<90000:
        try:return (datetime.datetime(1899,12,30)+datetime.timedelta(days=num)).date().isoformat()
        except (OverflowError,ValueError):pass
    for fmt in ('%Y-%m-%d','%d/%m/%Y','%d-%m-%Y','%d.%m.%Y'):
        try:return datetime.datetime.strptime(v[:10],fmt).date().isoformat()
        except ValueError:pass
    return v

# 'ADD PICKUP POINT' and similar operational remarks are not project identifiers.
# Do not impose a narrow pattern: genuine source references may be MP0740T,
# PROD, or multiple PB projects on one line. Reject only verified non-ID remarks.
NON_PROJECT_RE=re.compile(r'^(?:ADD\s+PICKUP\s+POINT|ADD\s+DROP\s*OFF\s+POINT|\s*(?:N/?A|UNKNOWN|NOT\s+(?:SUPPLIED|RECORDED)|PROJECT\s*(?:NO|NUMBER)|GRAND\s+TOTAL|TOTAL|RETURN)\s*)$',re.I)
def normalize_project_number(v):
    text=str(v or '').strip()
    return text if text and not NON_PROJECT_RE.fullmatch(text) else None

def _ton_ft(ton,ft,spec):
    text=' '.join(str(x or '') for x in (ton,ft,spec)).upper()
    mt=re.search(r'(?<!\w)(\d+(?:\.\d+)?)\s*T(?:ON|ONNE|ONS)?\b',text)
    mf=re.search(r'(\d+(?:\.\d+)?)\s*(?:FT|FEET|FOOT)\b',text)
    if re.search(r'\d+(?:\.\d+)?\s*[-–]\s*\d+(?:\.\d+)?\s*(?:FT|FEET|FOOT)',text):mf=None
    return float(mt.group(1)) if mt else None, float(mf.group(1)) if mf else None

def _validated_sheet_paths(z):
    """Resolve the *named* worksheets and verify the expected header meanings.

    A different XLSX template must fail closed rather than be parsed using coincidental
    column letters or worksheet positions. Future templates need an explicit mapper.
    """
    try:
        book=ET.fromstring(z.read('xl/workbook.xml'))
        rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    except KeyError as e:
        raise ValueError('Invalid Excel workbook relationships') from e
    relationships={e.get('Id'):e.get('Target','') for e in rels}
    named={}
    for el in book.iter():
        if el.tag != NS+'sheet':continue
        r_id=el.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        target=relationships.get(r_id,'')
        if not target:continue
        # OPC relationship targets are relative to xl/workbook.xml.
        filename=target.lstrip('/') if target.startswith('/') else 'xl/'+target
        if not filename.startswith('xl/worksheets/') or '..' in filename:continue
        named[el.get('name','').strip()]=filename.removeprefix('xl/worksheets/')
    if not all(name in named for name in TARGET):
        raise ValueError('Unsupported workbook template. The named Analysis and Analysis (DAILY UPDATE ) worksheets are required; other Excel layouts need a reviewed column mapping.')
    expected={
      'Analysis':('J','LORRY TYPE','K','LORRY TONNAGE','U','INVOICES NO'),
      'Analysis (DAILY UPDATE )':('B','PROJECT (PB / MP)','I','SUPPLIER','L','LORRY TONNAGE / LENGTH'),
    }
    shared=_strings(z)
    for name in TARGET:
        headers={}
        max_header=4 if name=='Analysis' else 3
        for row,cells in _cell_rows(z,named[name],shared):
            if row>max_header:break
            headers.update({f'{row}:{col}':str(v).strip().upper() for col,v in cells.items()})
        if name=='Analysis':
            row_a=4
            checks=[('4:J','LORRY TYPE'),('4:K','LORRY TONNAGE'),('4:U','INVOICES NO'),('3:M','PROJECT (PB / MP)')]
        else:
            checks=[('3:B','PROJECT (PB / MP)'),('3:I','SUPPLIER'),('3:L','LORRY TONNAGE / LENGTH'),('3:W','INV NO')]
        if not all(headers.get(cell,'')==value for cell,value in checks):
            raise ValueError(f'Unsupported column layout in {name}. Excel headers no longer match the verified mapping; no rows were imported.')
    return named

def extract(blob,filename,mapping=None):
    if len(blob)>MAX_BYTES:raise ValueError('Excel workbook must be 24 MB or smaller')
    if not zipfile.is_zipfile(io.BytesIO(blob)):raise ValueError('This is not an Excel workbook (.xlsx).')
    out={};warnings=[]
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names=set(z.namelist())
        try:
            paths=_validated_sheet_paths(z) if mapping is None else None
        except ValueError:
            paths=None
        if paths is None:
            import generic_excel
            specs=mapping
            if specs is None:   # 1D21: the sheets whose columns are recognised are read; a cover or notes sheet no longer stops the workbook
                specs=generic_excel.detect(blob)
                if any(v.get('ready') for v in specs.values()):
                    specs={k:(v if v.get('ready') else dict(v,mapping={})) for k,v in specs.items()}
            data,warnings=generic_excel.parse(blob,specs,_ton_ft,_num,_date)
            return data,warnings
        shared=_strings(z)
        for sheet,(_xml_name,start) in TARGET.items():
            xml_name=paths[sheet]
            used=[];seen=collections.Counter();blank=0
            for row,cells in _cell_rows(z,xml_name,shared):
                if row<start:continue
                mp=COLS[sheet]; values={k:cells.get(c,'') for k,c in mp.items()}
                meaningful=any(values.get(k) for k in ('project_no','invoice_no','do_no')) and any(values.get(k) for k in ('supplier','origin_company','destination_company','quote_rm','invoice_rm'))
                if not meaningful:
                    if any(cells.values()):blank+=1
                    continue
                if str(values.get('project_no','')).upper() in ('TOTAL','GRAND TOTAL','PROJECT (PB / MP)'):continue
                normalized=dict(values)
                raw_project=values.get('project_no') or ''
                valid_project=normalize_project_number(raw_project)
                if raw_project and not valid_project:
                    normalized['source_project_raw']=raw_project  # evidence retained; project is NOT guessed.
                    normalized['project_no']=None
                    warnings.append(f'{sheet} row {row}: project number is not a valid identifier; needs review ({raw_project[:60]})')
                for k in NUMERIC:normalized[k]=_num(values.get(k))
                for k in DATES:normalized[k]=_date(values.get(k))
                ton,ft=_ton_ft(values.get('tonnage'),values.get('length_ft'),values.get('vehicle_specs'))
                normalized['tonnage_t']=ton;normalized['length_ft_numeric']=ft
                # Avoid joining or deduplicating distinct delivery records by invoice number alone.
                # Stable composite plus ordinal preserves repeated DO lines (and future updates by source row).
                identity=[values.get(k,'').strip().upper() for k in ('project_no','invoice_no','do_no','lorry_no','supplier','delivery_date','origin','destination')]
                if not any(identity[:4]):identity+=['ROW:'+str(row)]
                key_base='\x1f'.join(identity); seen[key_base]+=1
                key=hashlib.sha256((sheet+'\0'+key_base+'\0'+str(seen[key_base])).encode()).hexdigest()
                normalized['source_row']=row;normalized['source_sheet']=sheet
                normalized['source_cells']=cells
                normalized['row_key']=key
                used.append(normalized)
            out[sheet]=used
            if blank:warnings.append(f'{sheet}: {blank} non-record/formatted rows skipped')
    return out,warnings

# 1D18 · these two tables were first made with a plain "id INTEGER PRIMARY KEY": SQLite numbered new rows by itself, PostgreSQL
# does not, so the first new row of an Excel import was refused ("null value in column id"). New tables are made right (below);
# a table that is already there gets its automatic number once. Its rows stay exactly as they are.
NUMBERED_TABLES=('land_records','land_import_history')

def ensure_numbers(root):
    """A new row of these tables gets the next free number by itself → the tables where that had to be set. Never stops its
    caller: what could not be set (the table is busy) is tried again by the next Excel import."""
    if db.is_mssql():return []   # made with one (vm/backend/db/migrations)
    done=[]
    try:
        # a connection of its own: _connect() below holds a lock on the table, which two servers starting together would wait for
        with db.connect(str(Path(root)/'postgresql_connection'),timeout=30) as con:
            con.execute("SET LOCAL lock_timeout = '5s'")
            con.execute('SELECT pg_advisory_xact_lock(749210118)')   # one server after the other
            for table,numbered in con.execute("""SELECT c.relname,(a.attidentity<>'' OR a.atthasdef) FROM pg_catalog.pg_attribute a
                    JOIN pg_catalog.pg_class c ON c.oid=a.attrelid JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
                    WHERE n.nspname=current_schema() AND c.relkind='r' AND c.relname IN (?,?) AND a.attname='id' ORDER BY c.relname DESC""",NUMBERED_TABLES).fetchall():
                highest=f'SELECT COALESCE(MAX(id),0) FROM {table}'
                if not numbered:
                    con.execute(f'LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE')
                    first=int(con.execute(highest).fetchone()[0])+1
                    con.execute(f'ALTER TABLE {table} ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (START WITH {first})')
                    done.append(table);continue
                # numbered already: it must go on after the highest number (rows copied in with their own numbers do not move it)
                counter=con.execute('SELECT pg_get_serial_sequence(?,?)',(table,'id')).fetchone()[0]
                if counter:
                    top=int(con.execute(highest).fetchone()[0])
                    if int(con.execute(f'SELECT last_value+CASE WHEN is_called THEN 1 ELSE 0 END FROM {counter}').fetchone()[0])<=top:
                        con.execute('SELECT setval(?::regclass,?)',(counter,top));done.append(table)
    except Exception as exc:
        print('[Excel import] Automatic row numbers not set yet:',type(exc).__name__,str(exc)[:160],flush=True)
        return []
    if done:print('[Excel import] Automatic row numbers set:',', '.join(done),flush=True)
    return done

def _connect(root):
    con=db.connect(str(Path(root)/'postgresql_connection'),timeout=30)
    con.row_factory=db.Row
    con.executescript('''CREATE TABLE IF NOT EXISTS land_records (
       id INTEGER PRIMARY KEY AUTOINCREMENT, sheet TEXT NOT NULL, row_key TEXT NOT NULL,
       source_file TEXT NOT NULL, source_row INTEGER NOT NULL,
       project_no TEXT, invoice_no TEXT, do_no TEXT, supplier TEXT,
       origin TEXT, destination TEXT, origin_company TEXT, destination_company TEXT,
       lorry_type TEXT, tonnage_t REAL, length_ft REAL, distance_km REAL,
       lorry_no TEXT, delivery_date TEXT, invoice_date TEXT,
       quote_rm REAL, invoice_rm REAL, variance_rm REAL, sst_rm REAL, total_rm REAL,
       payload TEXT NOT NULL, import_time TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
       UNIQUE(sheet,source_file,row_key));
       CREATE INDEX IF NOT EXISTS land_sheet_idx ON land_records(sheet);
       CREATE INDEX IF NOT EXISTS land_project_idx ON land_records(project_no);
       CREATE INDEX IF NOT EXISTS land_invoice_idx ON land_records(invoice_no);
       CREATE INDEX IF NOT EXISTS land_supplier_idx ON land_records(supplier);
       CREATE TABLE IF NOT EXISTS land_import_history (id INTEGER PRIMARY KEY AUTOINCREMENT, source_file TEXT, file_sha TEXT, imported_at TEXT, inserted INTEGER, updated INTEGER, unchanged INTEGER, sheet_counts TEXT);
       CREATE TABLE IF NOT EXISTS land_service_classifications (sheet TEXT NOT NULL, row_key TEXT NOT NULL, service_code TEXT NOT NULL, confirmed_at TEXT NOT NULL, PRIMARY KEY(sheet,row_key));''')
    names={x[1] for x in con.execute('PRAGMA table_info(land_records)')}
    if 'active' not in names:con.execute('ALTER TABLE land_records ADD COLUMN active INTEGER NOT NULL DEFAULT 1')
    return con

def preview(blob,filename,mapping=None):
    """Return exactly the mappings that import_file will use for review, not OCR guesses.

    The preview is deliberately comprehensive: every candidate row is sent to the
    browser for searchable, paginated verification, not merely the first five rows.
    """
    data,warnings=extract(blob,filename,mapping=mapping)
    fields=('source_row','project_no','invoice_no','do_no','supplier','origin_company',
            'origin','destination_company','destination','lorry_type','tonnage_t',
            'length_ft_numeric','lorry_no','delivery_date','invoice_date','quote_rm',
            'invoice_rm','sst_rm','total_rm','distance_km','fee_description','quantity','uom','unit_price','equipment','source_basis')
    sheets={}
    for name,records in data.items():
        suppliers=sorted(set(str(r.get('supplier') or '').strip() for r in records if r.get('supplier')))
        projects=sorted(set(str(r.get('project_no') or '').strip() for r in records if r.get('project_no')))
        invoice_refs=sorted(set(str(r.get('invoice_no') or '').strip() for r in records if r.get('invoice_no')))
        missing_amount=sum(r.get('invoice_rm') is None for r in records)
        missing_invoice_date=sum(not r.get('invoice_date') for r in records)
        sheet_records=[{key:r.get(key) for key in fields} for r in records]
        sheets[name]={
            'rows':len(records), 'sample':sheet_records[:5], 'records':sheet_records,
            'summary':{'supplier_count':len(suppliers),'project_count':len(projects),
                       'invoice_count':len(invoice_refs),'missing_amount':missing_amount,
                       'missing_invoice_date':missing_invoice_date,
                       'suppliers':suppliers[:30], 'projects':projects[:20],
                       'invoice_examples':invoice_refs[:12]}}
    if mapping is None:
        try:
            with zipfile.ZipFile(io.BytesIO(blob)) as z:_validated_sheet_paths(z)
            mapping_mode='verified-transport'; specs=None
        except ValueError:
            import generic_excel
            mapping_mode='review-required';specs=generic_excel.detect(blob)
    else: mapping_mode='review-required';specs=mapping
    return {'ok':True,'filename':filename,'sha256':hashlib.sha256(blob).hexdigest(),
            'sheets':sheets,'warnings':warnings,'mapping_mode':mapping_mode,'mapping_specs':specs,
            'validation':'Workbook-specific mapping. All extracted transport rows appear in review. Verify source and each sheet before confirming; skipped non-record rows are reported.'}

# Only explicit, audited fields may be corrected. Original workbook bytes remain untouched.
CORRECTABLE_FIELDS = frozenset(('project_no','invoice_no','do_no','supplier','origin','destination',
  'origin_company','destination_company','lorry_type','lorry_no','delivery_date','invoice_date',
  'quote_rm','invoice_rm','sst_rm','total_rm','distance_km','tonnage_t','length_ft_numeric','fee_description','quantity','uom','unit_price','equipment','source_basis'))
CORRECTABLE_NUMBERS = frozenset(('quote_rm','invoice_rm','sst_rm','total_rm','distance_km','tonnage_t','length_ft_numeric','quantity','unit_price'))
CORRECTABLE_DATES = frozenset(('delivery_date','invoice_date'))

def normalize_correction(sheet,row,field,value,allowed_sheets=None):
    if sheet not in (allowed_sheets or TARGET) or field not in CORRECTABLE_FIELDS:
        raise ValueError('Unsupported worksheet or corrected field')
    if not isinstance(row,int) or not (1<=row<=1000000):raise ValueError('Invalid source row')
    if value is not None and not isinstance(value,(str,int,float)):raise ValueError('Invalid correction value')
    value=str(value).strip() if value is not None else ''
    if len(value)>250:raise ValueError('Correction too long')
    if field in CORRECTABLE_NUMBERS:
        if not value:return None
        v=_num(value)
        if v is None or not (-1e12<v<1e12):raise ValueError('Invalid numeric value for '+field)
        if field in ('distance_km','tonnage_t','length_ft_numeric') and v<0:raise ValueError('Negative equipment/distance measurement')
        return v
    if field in CORRECTABLE_DATES:
        if not value:return None
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):raise ValueError('Use YYYY-MM-DD date')
        try:datetime.date.fromisoformat(value)
        except ValueError as e:raise ValueError('Invalid date') from e
        return value
    if field=='project_no' and value and not normalize_project_number(value):raise ValueError('Project Number must be a project identifier, not a remark')
    if field=='source_basis' and value and value not in ('ACTUAL','QUOTED','UNVERIFIED'):raise ValueError('Use ACTUAL, QUOTED or UNVERIFIED')
    return value or None

def import_file(root,blob,filename,corrections=None,mapping=None):
    data,warnings=extract(blob,filename,mapping=mapping)
    applied=[]
    by_position={(sheet,int(r['source_row'])):r for sheet,records in data.items() for r in records}
    for item in (corrections or []):
        if not isinstance(item,dict):raise ValueError('Invalid correction')
        sheet=item.get('sheet');row=item.get('row');field=item.get('field')
        updated=normalize_correction(sheet,row,field,item.get('value'),allowed_sheets=data)
        target=by_position.get((sheet,row))
        if target is None:raise ValueError('Corrected row is not mapped by this template')
        original=target.get(field)
        if original!=updated:
            target[field]=updated
            applied.append((sheet,row,field,json.dumps(original,ensure_ascii=False),json.dumps(updated,ensure_ascii=False)))
    file_sha=hashlib.sha256(blob).hexdigest()
    original_name='Logistic Land to Land Analysis.xlsx'
    dataset=DATASET if filename==original_name else 'Workbook: '+Path(filename).name
    for records in data.values():
        for rec in records:
            rec['source_workbook_name']=filename
            rec['source_workbook_sha']=file_sha
            if dataset!=DATASET:rec['row_key']=hashlib.sha256((dataset+'\0'+rec['row_key']).encode()).hexdigest()
    now=datetime.datetime.now(datetime.timezone.utc).isoformat(); inserted=updated=unchanged=0
    with LOCK:
        ensure_numbers(root)   # 1D18: normally done when the server started
        con=_connect(root)
        try:
            with con:
                for sheet,records in data.items():
                    for r in records:
                        fields=('sheet','row_key','source_file','source_row','project_no','invoice_no','do_no','supplier','origin','destination','origin_company','destination_company','lorry_type','tonnage_t','length_ft','distance_km','lorry_no','delivery_date','invoice_date','quote_rm','invoice_rm','variance_rm','sst_rm','total_rm','payload','import_time','active')
                        vals=(sheet,r['row_key'],dataset,r['source_row'],r.get('project_no'),r.get('invoice_no'),r.get('do_no'),r.get('supplier'),r.get('origin'),r.get('destination'),r.get('origin_company'),r.get('destination_company'),r.get('lorry_type'),r.get('tonnage_t'),r.get('length_ft_numeric'),r.get('distance_km'),r.get('lorry_no'),r.get('delivery_date'),r.get('invoice_date'),r.get('quote_rm'),r.get('invoice_rm'),r.get('variance_rm'),r.get('sst_rm'),r.get('total_rm'),json.dumps(r,ensure_ascii=False,separators=(',',':')),now,1)
                        old=con.execute('SELECT payload,active FROM land_records WHERE sheet=? AND source_file=? AND row_key=?',(sheet,dataset,r['row_key'])).fetchone()
                        if old and old['payload']==vals[-3] and old['active']==1:unchanged+=1;continue
                        cols=','.join(fields); marks=','.join('?' for _ in fields)
                        updates=','.join(f'{f}=excluded.{f}' for f in fields if f not in ('sheet','row_key','source_file'))
                        con.execute(f'INSERT INTO land_records ({cols}) VALUES ({marks}) ON CONFLICT(sheet,source_file,row_key) DO UPDATE SET {updates}',vals)
                        if old:updated+=1
                        else:inserted+=1
                # Records removed from a newer workbook are archived, never counted as active.
                for sheet,records in data.items():
                    valid={r['row_key'] for r in records}
                    for old_row in con.execute('SELECT row_key FROM land_records WHERE sheet=? AND source_file=? AND active=1',(sheet,dataset)).fetchall():
                        if old_row['row_key'] not in valid:
                            con.execute('UPDATE land_records SET active=0 WHERE sheet=? AND source_file=? AND row_key=?',(sheet,dataset,old_row['row_key']))
                con.execute('''CREATE TABLE IF NOT EXISTS land_import_corrections (
                  id INTEGER PRIMARY KEY, source_file TEXT NOT NULL, file_sha TEXT NOT NULL,
                  sheet TEXT NOT NULL, source_row INTEGER NOT NULL, field TEXT NOT NULL,
                  original_value TEXT, corrected_value TEXT, changed_at TEXT NOT NULL)''')
                # 1D18: this log has a plain id too — the import numbers its rows itself, after the highest one there
                last=int(con.execute('SELECT COALESCE(MAX(id),0) FROM land_import_corrections').fetchone()[0]) if applied else 0
                for n,(sh,rn,field,original,corrected) in enumerate(applied,last+1):
                    con.execute('INSERT INTO land_import_corrections(id,source_file,file_sha,sheet,source_row,field,original_value,corrected_value,changed_at) VALUES (?,?,?,?,?,?,?,?,?)',
                        (n,filename,file_sha,sh,rn,field,original,corrected,now))
                con.execute('INSERT INTO land_import_history(source_file,file_sha,imported_at,inserted,updated,unchanged,sheet_counts) VALUES (?,?,?,?,?,?,?)',(filename,hashlib.sha256(blob).hexdigest(),now,inserted,updated,unchanged,json.dumps({k:len(v) for k,v in data.items()})))
            preserve_workbook(root,blob,filename)
            return {'ok':True,'inserted':inserted,'updated':updated,'unchanged':unchanged,'sheet_counts':{k:len(v) for k,v in data.items()},'warnings':warnings,'corrections_applied':len(applied)}
        finally:con.close()

def records(root,sheet=None,q='',limit=100,offset=0):
    con=_connect(root)
    try:
        sql='FROM land_records WHERE active=1';args=[]
        if sheet:sql+=' AND sheet=?';args.append(sheet)
        if q:
            sql+=' AND (project_no LIKE ? OR invoice_no LIKE ? OR supplier LIKE ? OR do_no LIKE ? OR origin LIKE ? OR destination LIKE ? OR lorry_no LIKE ?)'
            args.extend(['%'+q[:120]+'%']*7)
        count=con.execute('SELECT COUNT(*) '+sql,args).fetchone()[0]
        # PostgreSQL does not promise a consistent order among equal source_row values.
        # Both Excel sheets reuse row numbers: OFFSET paging with a non-unique sort
        # may repeat a fee on adjacent pages and silently miss another fee.
        # Sort on a full stable unique key; do NOT change persistent fee IDs.
        rows=con.execute('SELECT payload '+sql+
            ' ORDER BY source_row ASC, sheet ASC, source_file ASC, row_key ASC, id ASC LIMIT ? OFFSET ?',
            args+[min(max(int(limit),1),500),max(int(offset),0)]).fetchall()
        payloads=[json.loads(x['payload']) for x in rows]
        for r in payloads:
            raw_project=str(r.get('project_no') or '').strip()
            if raw_project and not normalize_project_number(raw_project):
                r['source_project_raw']=raw_project
                r['project_no']=None
        # 1C23: one query for all classifications — one query per row took minutes on a remote database
        known={}
        if payloads:
            for row in con.execute('SELECT sheet,row_key,service_code,confirmed_at FROM land_service_classifications').fetchall():
                known[(row[0],row[1])]=(row[2],row[3])
        for r in payloads:
            result=known.get((r['source_sheet'],r['row_key']))
            r['service_code']=result[0] if result else suggest_service(r)
            r['classification_status']='AUTO-CLASSIFIED' if result and str(result[1]).startswith('AUTO:') else ('CONFIRMED' if result else 'SUGGESTED')
        return {'ok':True,'total':count,'records':payloads}
    finally:con.close()

def summary(root,sheet=None):
    con=_connect(root)
    try:
        where='WHERE sheet=? AND active=1' if sheet else 'WHERE active=1';args=[sheet] if sheet else []
        # 1C92: every label with AS — PostgreSQL refused the bare label "month" (the summary failed on the server)
        totals=con.execute(f'''SELECT COUNT(*) AS cnt, SUM(CASE WHEN quote_rm IS NOT NULL THEN quote_rm ELSE 0 END) AS quote,
          SUM(CASE WHEN invoice_rm IS NOT NULL THEN invoice_rm ELSE 0 END) AS invoice,
          SUM(CASE WHEN total_rm IS NOT NULL THEN total_rm ELSE 0 END) AS total,
          COUNT(DISTINCT project_no) AS projects,COUNT(DISTINCT supplier) AS suppliers,
          SUM(CASE WHEN invoice_no IS NULL OR trim(invoice_no)='' THEN 1 ELSE 0 END) AS missing_invoice,
          SUM(CASE WHEN distance_km IS NULL THEN 1 ELSE 0 END) AS missing_distance
          FROM land_records {where}''',args).fetchone()
        by_supplier=[dict(x) for x in con.execute(f'''SELECT supplier, COUNT(*) AS count,SUM(invoice_rm) AS invoice,SUM(quote_rm) AS quote FROM land_records {where} GROUP BY supplier ORDER BY COUNT(*) DESC LIMIT 20''',args)]
        by_route=[dict(x) for x in con.execute(f'''SELECT origin,destination,COUNT(*) AS count,SUM(invoice_rm) AS invoice FROM land_records {where} GROUP BY origin,destination ORDER BY COUNT(*) DESC LIMIT 25''',args)]
        by_vehicle=[dict(x) for x in con.execute(f'''SELECT lorry_type,tonnage_t,length_ft,COUNT(*) AS count,SUM(invoice_rm) AS invoice FROM land_records {where} GROUP BY lorry_type,tonnage_t,length_ft ORDER BY COUNT(*) DESC LIMIT 20''',args)]
        by_month=[dict(x) for x in con.execute(f'''SELECT SUBSTR(delivery_date,1,7) AS month,COUNT(*) AS count,SUM(invoice_rm) AS invoice,SUM(quote_rm) AS quote FROM land_records {where} AND delivery_date IS NOT NULL GROUP BY SUBSTR(delivery_date,1,7) ORDER BY month''',args)] if where else [dict(x) for x in con.execute('''SELECT SUBSTR(delivery_date,1,7) AS month,COUNT(*) AS count,SUM(invoice_rm) AS invoice,SUM(quote_rm) AS quote FROM land_records WHERE active=1 AND delivery_date IS NOT NULL GROUP BY SUBSTR(delivery_date,1,7) ORDER BY month''')]
        sheet_counts=[dict(x) for x in con.execute('SELECT sheet,COUNT(*) AS count FROM land_records WHERE active=1 GROUP BY sheet')]
        history=[dict(x) for x in con.execute('SELECT source_file,imported_at,inserted,updated,unchanged FROM land_import_history ORDER BY id DESC LIMIT 5')]
        return {'ok':True,'totals':dict(totals),'suppliers':by_supplier,'routes':by_route,'vehicles':by_vehicle,'months':by_month,'sheets':sheet_counts,'history':history,'note':'Analysis and Daily Update remain separate; never sum together as unique spend.'}
    finally:con.close()


# Land transport classification proposals are non-financial and independently reviewable.
LAND_SERVICE_CODES={'02A','02B','02C','02D','02E','02F','02G','07A','07D'}
def suggest_service(r):
    import fee_names
    fee=fee_names.standard(r.get('fee_description') or '')   # V1C·9: one spelling for every fee name
    if fee:
        mapping=[(r'\b(?:OCEAN|SEA|COASTAL|BARGE|VESSEL|BASIC)\s+FREIGHT\b','05A'),(r'\bINSURANCE\b','05C'),(r'\b(?:THC|TERMINAL HANDLING)\b','04B'),(r'\b(?:BILL OF LADING|B/L|DOCUMENTATION|DOCUMENT FEE|EDI)\b','04A'),(r'\b(?:FORWARDING|CUSTOMS CLEARANCE)\b','04C'),(r'\b(?:WAREHOUSE|WAREHOUSING|STORAGE)\b','03A'),(r'\bFUMIGATION\b','03C'),(r'\b(?:TRUCKING|HAULAGE|LORRY|TRANSPORTATION)\b','02B')]
        for pattern,code in mapping:
            if re.search(pattern,fee):return code
        # Unrecognized fee categories require a real review; an inferred service
        # is never evidence of its correct operating stage.
        return '02B'
    origin=str(r.get('origin_company') or r.get('origin') or '').upper()
    dest=str(r.get('destination_company') or r.get('destination') or '').upper()
    is_factory=lambda s: any(x in s for x in ('BOILERMECH','BOILERMERCH','FACTORY'))
    if is_factory(dest) and not is_factory(origin):return '02C'
    if is_factory(dest) and is_factory(origin):return '02E'
    if any(x in dest for x in ('PORT','JETTY','TERMINAL')):return '02D'
    if is_factory(origin) and any(x in dest for x in ('WAREHOUSE','SUPPLIER','SUBCON')):return '02A'
    return '02B'
def auto_classify_unassigned(root):
    """Auto-assign a source-derived service without overwriting manually classified rows.
    This is a service routing decision, not independent invoice verification.
    """
    con=_connect(root)
    try:
        entries=con.execute("""SELECT l.sheet,l.row_key,l.payload FROM land_records l
           LEFT JOIN land_service_classifications c ON c.sheet=l.sheet AND c.row_key=l.row_key
           WHERE l.active=1 AND c.row_key IS NULL""").fetchall()
        now=datetime.datetime.now(datetime.timezone.utc).isoformat()
        with con:
            for entry in entries:
                record=json.loads(entry['payload'])
                service=suggest_service(record)
                con.execute('INSERT OR IGNORE INTO land_service_classifications(sheet,row_key,service_code,confirmed_at) VALUES(?,?,?,?)',
                            (entry['sheet'],entry['row_key'],service,'AUTO:'+now))
        return len(entries)
    finally:con.close()

def classify(root,sheet,row_key,code):
    if sheet not in TARGET or code not in LAND_SERVICE_CODES or len(str(row_key))!=64:
        raise ValueError('Invalid sheet, source row or service code')
    with LOCK:
        con=_connect(root)
        try:
            with con:
                row=con.execute('SELECT 1 FROM land_records WHERE sheet=? AND row_key=? AND active=1',(sheet,row_key)).fetchone()
                if not row:raise ValueError('Excel source record not found')
                con.execute('INSERT INTO land_service_classifications(sheet,row_key,service_code,confirmed_at) VALUES(?,?,?,?) ON CONFLICT(sheet,row_key) DO UPDATE SET service_code=excluded.service_code,confirmed_at=excluded.confirmed_at',(sheet,row_key,code,datetime.datetime.now(datetime.timezone.utc).isoformat()))
            return {'ok':True,'sheet':sheet,'row_key':row_key,'service_code':code,'status':'CONFIRMED'}
        finally:con.close()


def preserve_workbook(root,blob,filename):
    """Retain exact uploaded source by SHA without altering the legacy workbook."""
    sha=hashlib.sha256(blob).hexdigest()
    folder=Path(root)/'excel_source_library'/'versions'
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/(sha+'.xlsx')
    if not path.exists():path.write_bytes(blob)
    try:
        import cloud_store;cloud_store.push_later(path,root,Path(str(filename)).name)
    except Exception:pass
    manifest=folder/'manifest.json'
    try:items=json.loads(manifest.read_text(encoding='utf-8'))
    except (OSError,ValueError):items=[]
    if not any(x.get('sha')==sha for x in items):
        clean=Path(str(filename)).name[:180].replace('"','').replace("'",'')
        items.append({'sha':sha,'filename':clean,'imported_at':datetime.datetime.now(datetime.timezone.utc).isoformat()})
        manifest.write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding='utf-8')
    return sha

def list_workbooks(root):
    folder=Path(root)/'excel_source_library'/'versions'
    try:entries=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):entries=[]
    try:
        import cloud_store;in_cloud=cloud_store.enabled() and cloud_store.hosted()   # 1C36: fetched when opened
    except Exception:in_cloud=False
    available=[x for x in entries if re.fullmatch(r'[0-9a-f]{64}',x.get('sha','')) and (in_cloud or (folder/(x['sha']+'.xlsx')).is_file())]
    return list(reversed(available))

def find_workbook(root,sha):
    if not re.fullmatch(r'[0-9a-f]{64}',sha):return None
    item=next((x for x in list_workbooks(root) if x['sha']==sha),None)
    if not item:return None
    path=Path(root)/'excel_source_library'/'versions'/(sha+'.xlsx')
    if not path.is_file():
        try:
            import cloud_store;cloud_store.ensure_local(path,root)
        except Exception:pass
    if not path.is_file():return None
    return {'path':path,'download_name':re.sub(r'[^A-Za-z0-9._-]','_',item['filename'])}


# fingerprints of the register and its classifications, worked out inside PostgreSQL (a few bytes back) — the
# snapshot copies and the Excel register file the browser loads (1C42: its ETag) are kept by them
ACTIVE_VERSION_SQL="SELECT md5(coalesce(string_agg(md5(payload),'' ORDER BY source_row, sheet, source_file, row_key, id),'')) || ':' || count(*) FROM land_records WHERE active=1"
CLASS_VERSION_SQL="SELECT md5(coalesce(string_agg(sheet || '/' || row_key || '/' || coalesce(service_code,'') || '/' || coalesce(confirmed_at::text,''), ',' ORDER BY sheet, row_key),'')) FROM land_service_classifications"


def records_for_assistant(root):
    """Read a consistent Excel snapshot and its classification in two queries.

    The ordinary paged API performs 2 extra DB queries per Excel row; the
    assistant requires the full fee set, not 500-row pagination.
    """
    con=db.connect(str(Path(root)/'postgresql_connection'))
    try:
        con.row_factory=db.Row
        # 1C33: through the compressed snapshot (Supabase egress): only a fingerprint when nothing changed
        import snapshots
        payloads=snapshots.cached(con,'land_records_active',ACTIVE_VERSION_SQL,(),
            lambda c:[r[0] for r in c.execute('SELECT payload FROM land_records WHERE active=1 ORDER BY source_row, sheet, source_file, row_key, id').fetchall()])
        rows=[{'payload':t} for t in payloads]
        try:
            classifications=[dict(zip(('sheet','row_key','service_code','confirmed_at'),r)) for r in snapshots.cached(con,'land_classifications',
                CLASS_VERSION_SQL,(),
                lambda c:[list(x) for x in c.execute('SELECT sheet,row_key,service_code,confirmed_at FROM land_service_classifications').fetchall()])]
        except Exception as error:
            if getattr(error,'sqlstate',None)!='42P01':
                raise
            con.rollback()
            classifications=[]
        by_key={(x['sheet'],x['row_key']):(x['service_code'],x['confirmed_at']) for x in classifications}
        result=[]
        for row in rows:
            r=json.loads(row['payload'])
            raw_project=str(r.get('project_no') or '').strip()
            if raw_project and not normalize_project_number(raw_project):
                r['source_project_raw']=raw_project
                r['project_no']=None
            classification=by_key.get((r.get('source_sheet'),r.get('row_key')))
            r['service_code']=classification[0] if classification else suggest_service(r)
            r['classification_status']=('AUTO-CLASSIFIED' if str(classification[1] or '').startswith('AUTO:') else 'CONFIRMED') if classification else 'SUGGESTED'
            result.append(r)
        return one_row_per_trip(result)
    finally:
        con.close()


def _trip_key(r):
    """The identity of one lorry trip: its invoice, delivery order(s), amount and delivery date. None when the row does
    not carry all of them (it is then never merged)."""
    if str(r.get('fee_description') or '').strip():
        return None
    inv=re.sub(r'\s+','',str(r.get('invoice_no') or '')).upper()
    do=re.sub(r'\s+','',str(r.get('do_no') or '')).upper()
    if not inv or not do or do in ('-','NA','N/A','NOTSUPPLIED','NIL'):
        return None
    amount=r.get('invoice_rm') if r.get('invoice_rm') not in (None,'') else r.get('quote_rm')
    try:
        amount=round(float(amount),2)
    except (TypeError,ValueError):
        return None
    return (inv,do,amount,str(r.get('delivery_date') or ''))


_CLASS_RANK={'CONFIRMED':0,'AUTO-CLASSIFIED':1,'SUGGESTED':2}


def one_row_per_trip(rows):
    """1C40: the workbook keeps the same trips on two sheets — "Analysis" and "Analysis (DAILY UPDATE )": the same
    delivery order, invoice, amount and delivery date. Counted twice they doubled the transport NET in Journey, Insights
    and the history check. A trip found on more than one sheet is kept once: the sheet with the most rows of it (a trip
    entered twice on one sheet stays twice — it may be two charges), else the confirmed classification, else the daily
    update sheet. The copies left out are named on the row kept (also_in), so the source can still be checked."""
    groups={}
    for i,r in enumerate(rows):
        k=_trip_key(r)
        if k is not None:
            groups.setdefault(k,[]).append(i)
    drop=set()
    for k,idx in groups.items():
        sheets={}
        for i in idx:
            sheets.setdefault(str(rows[i].get('source_sheet') or ''),[]).append(i)
        if len(sheets)<2:
            continue
        def rank(item):
            sheet,members=item
            best=min(_CLASS_RANK.get(rows[i].get('classification_status'),3) for i in members)
            return (-len(members),best,0 if 'DAILY' in sheet.upper() else 1,sheet)
        keep_sheet,keep=sorted(sheets.items(),key=rank)[0]
        gone=[i for sheet,members in sheets.items() if sheet!=keep_sheet for i in members]
        drop.update(gone)
        for i in keep:
            rows[i]['also_in']=[{'sheet':rows[j].get('source_sheet'),'row':rows[j].get('source_row'),'row_key':rows[j].get('row_key')} for j in gone]
    return [r for i,r in enumerate(rows) if i not in drop]
