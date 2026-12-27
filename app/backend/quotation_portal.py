"""Supplier quote intake and dual-signature approval. Isolated from historical costs."""
import json, db_backend as db, re, io, zipfile, html, datetime, threading
from pathlib import Path
from xml.sax.saxutils import escape
ROOT=Path(__file__).resolve().parent.parent
DB=ROOT/'postgresql_connection'
LOCK=threading.RLock()
STAGES={'01':'Factory / Packing','02':'Inland Delivery','03':'Temporary Store','04':'Port A / Export','05':'Sea / Freight','06':'Port B / Import','07':'Final Delivery','08':'Site Operations'}
MAX_LINES=120

def initialize():
 with db.connect(DB,timeout=20) as c:
  c.execute('CREATE TABLE IF NOT EXISTS supplier_submissions (id INTEGER PRIMARY KEY AUTOINCREMENT, supplier TEXT NOT NULL, project TEXT NOT NULL, reference TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL, supplier_confirmed_at TEXT NOT NULL, reviewer TEXT DEFAULT \'\', manager TEXT DEFAULT \'\', approved_at TEXT DEFAULT \'\', imported_ids TEXT DEFAULT \'[]\', created_at TEXT NOT NULL)')
  c.execute('CREATE INDEX IF NOT EXISTS idx_supplier_project ON supplier_submissions(project,status)')

def clean(v,limit=160):return ' '.join(str(v or '').split())[:limit]
def num(v):
 try: n=float(v)
 except (ValueError,TypeError):raise ValueError('Invalid amount or quantity')
 if not 0<=n<=1_000_000_000 or not n==n:raise ValueError('Amount outside supported range')
 return round(n,4)

SHIPMENT_NUMERIC={'shipmentDistanceKm','shipmentWeightKg','shipmentVolumeM3','shipmentLengthM','shipmentWidthM','shipmentHeightM','shipmentContainerCount','shipmentTripCount','shipmentLorryTon','shipmentLorryFt'}
FEE_NUMERIC={'distanceKm','weightKg','chargeableWeightKg','lengthM','widthM','heightM','volumeM3','containerCount','tripCount','storageDays','handlingHours','palletCount','packageCount','axleCount','chargeableDistanceKm','grossWeightKg','tareWeightKg'}
FEE_TEXT={'transportMode','vehicleType','rateBasis','anchorEvidence','anchorNotes','distanceBasis','loadPoint','unloadPoint','cargoType','pricingScope','measurementBasis'}
def parse_anchors(raw,numeric,text):
 if raw is None:return {}
 if not isinstance(raw,dict):raise ValueError('Anchor measurements must be a JSON object')
 out={}
 for k in numeric:
  if k in raw and raw[k] not in ('',None):out[k]=num(raw[k])
 for k in text:
  if k in raw and raw[k] not in ('',None):out[k]=clean(raw[k],250)
 return out

def _source_document(raw):
 if not raw:return None
 if not isinstance(raw,dict):raise ValueError('Invalid source document')
 sha=clean(raw.get('sha256'),64);ext=clean(raw.get('ext'),6).lower()
 from supplier_document_import import SOURCE_EXT  # V1C: pictures, Outlook e-mails and old .xls are kept as the original too
 if not re.fullmatch(r'[0-9a-f]{64}',sha) or ext not in SOURCE_EXT:raise ValueError('Invalid source document')
 return {'name':clean(raw.get('name'),160),'sha256':sha,'ext':ext,'size':int(raw.get('size') or 0)}

def validate(form):
 if not isinstance(form,dict) or form.get('schema')!='boilermech-supplier-quotation-v1':raise ValueError('Unsupported quotation file format')
 intake='document' if form.get('intake')=='document' else 'form'
 source=_source_document(form.get('sourceDocument'))
 if intake=='document' and not source:raise ValueError('Attach the supplier quotation document')
 if intake=='document':
  # The supplier's own signed PDF / Excel is the confirmation; the reviewer checked it line by line.
  if not form.get('reviewerCheckedDocument'):raise ValueError('Confirm you checked every line against the supplier document')
  form=dict(form,supplierSignatory=clean(form.get('supplierSignatory')) or 'Supplier document (uploaded)',supplierConfirmation=True)
 supplier=clean(form.get('supplier'));project=clean(form.get('project'));ref=clean(form.get('quotationRef')); signer=clean(form.get('supplierSignatory'))
 if not all((supplier,project,ref,signer)):raise ValueError('Supplier, project, quote reference, and supplier representative required')
 if not form.get('supplierConfirmation'):raise ValueError('Supplier must confirm the quotation before submission')
 d=clean(form.get('quotationDate'),20)
 try:datetime.date.fromisoformat(d)
 except:raise ValueError('Quotation date must be valid YYYY-MM-DD')
 rows=form.get('lines');
 if not isinstance(rows,list) or not 1<=len(rows)<=MAX_LINES:raise ValueError('Provide 1–120 fee lines')
 normalized=[]
 for i,r in enumerate(rows,1):
  if not isinstance(r,dict):raise ValueError(f'Invalid fee line {i}')
  desc=clean(r.get('description'),300);unit=clean(r.get('uom'),35);stage=clean(r.get('stage'),2);qty=num(r.get('quantity'));rate=num(r.get('unitPrice'))
  if not desc or not unit or stage not in STAGES or qty<=0:raise ValueError(f'Line {i}: fee, valid stage, quantity > 0 and UOM required')
  if abs(qty*rate-float(r.get('total',qty*rate)))>0.025:raise ValueError(f'Line {i}: total does not match quantity × unit price')
  normalized.append({'description':desc,'stage':stage,'container':clean(r.get('container'),60),'quantity':qty,'uom':unit,'unitPrice':round(rate,2),'total':round(qty*rate,2),'remarks':clean(r.get('remarks'),300),'code':clean(r.get('code'),8),'anchors':parse_anchors(r.get('anchors'),FEE_NUMERIC,FEE_TEXT)})
 # Preserve custom fields as supplier-supplied information, not audited fee amounts.
 extras=form.get('customFields',[])
 if not isinstance(extras,list) or len(extras)>35:raise ValueError('Maximum 35 custom field responses')
 custom=[];used=set()
 for field in extras:
  if not isinstance(field,dict):raise ValueError('Invalid custom field response')
  fid=clean(field.get('id'),60)
  if not re.fullmatch(r'extra_[a-z0-9_]{3,45}',fid) or fid in used:raise ValueError('Invalid or duplicate custom field identifier')
  used.add(fid);kind=clean(field.get('type'),20)
  if kind not in ('text','textarea','number','date','select'):raise ValueError('Invalid custom field type')
  value=clean(field.get('value'),2000)
  if kind=='number' and value:
   try:float(value)
   except ValueError:raise ValueError('Custom number is invalid')
  if kind=='date' and value:
   try:datetime.date.fromisoformat(value)
   except ValueError:raise ValueError('Custom date is invalid')
  custom.append({'id':fid,'label':clean(field.get('label'),100),'type':kind,'section':clean(field.get('section'),24),'value':value})
 signature=form.get('supplierSignaturePng')
 if signature is not None:
  if not isinstance(signature,str) or len(signature)>250_000 or not re.fullmatch(r'data:image/png;base64,[A-Za-z0-9+/=]+',signature):raise ValueError('Invalid signature drawing')
  import base64
  try:
   decoded=base64.b64decode(signature.partition(',')[2],validate=True)
   if len(decoded)>180_000 or not decoded.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError('Invalid PNG')
  except (ValueError,base64.binascii.Error):raise ValueError('Invalid signature image encoding')
 return {'schema':'boilermech-supplier-quotation-v1','supplier':supplier,'project':project,'quotationRef':ref,'quotationDate':d,'validUntil':clean(form.get('validUntil'),20),'origin':clean(form.get('origin')),'destination':clean(form.get('destination')),'currency':'MYR','terms':clean(form.get('terms'),1000),'supplierSignatory':signer,'supplierTitle':clean(form.get('supplierTitle')),'supplierConfirmation':True,'supplierConfirmedDate':clean(form.get('supplierConfirmedDate'),20),'physicalSupplierSigned':False,'supplierSignaturePng':signature,'signatureMethod':'drawn-unverified' if signature else 'paper-pending','customFields':custom,'intake':intake,'sourceDocument':source,'shipmentAnchors':parse_anchors(form.get('shipmentAnchors'),SHIPMENT_NUMERIC,{'shipmentDistanceBasis','shipmentAnchorEvidence'}),'lines':normalized}

def submit(payload):
 doc=validate(payload);now=datetime.datetime.now(datetime.timezone.utc).isoformat()
 with LOCK,db.connect(DB,timeout=20) as c:
  exists=c.execute('SELECT id,payload,status FROM supplier_submissions WHERE supplier=? AND reference=?',(doc['supplier'],doc['quotationRef'])).fetchone()
  if exists and json.loads(exists[1] or '{}')==json.loads(json.dumps(doc)):return {'ok':True,'id':exists[0],'status':exists[2]}   # 1D21: the same quotation sent again (the answer of the first was lost)
  if exists:raise ValueError(f'Duplicate supplier quotation, existing submission #{exists[0]}')
  cur=c.execute('INSERT INTO supplier_submissions(supplier,project,reference,status,payload,supplier_confirmed_at,created_at) VALUES (?,?,?,?,?,?,?)',(doc['supplier'],doc['project'],doc['quotationRef'],'PENDING_REVIEW',json.dumps(doc,ensure_ascii=False),now,now))
  return {'ok':True,'id':cur.lastrowid,'status':'PENDING_REVIEW'}

def all_submissions():
 with db.connect(DB,timeout=20) as c: rows=c.execute('SELECT id,supplier,project,reference,status,payload,reviewer,manager,approved_at,imported_ids,created_at FROM supplier_submissions ORDER BY id DESC').fetchall()
 return [dict(id=r[0],supplier=r[1],project=r[2],reference=r[3],status=r[4],quotation=json.loads(r[5]),reviewer=r[6],manager=r[7],approvedAt=r[8],importedIds=json.loads(r[9]),createdAt=r[10]) for r in rows]

def get_quote(id,c):
 row=c.execute('SELECT id,status,payload,imported_ids FROM supplier_submissions WHERE id=?',(id,)).fetchone()
 if not row:raise ValueError('Submission not found')
 return row,json.loads(row[2])

def review(id,req):
 action=req.get('action');actor=clean(req.get('reviewer'));manager=clean(req.get('manager'));notes=clean(req.get('notes'),300)
 if action not in ('approve','reject'):raise ValueError('Invalid decision')
 if not actor or (action=='approve' and not manager):raise ValueError('Reviewer and approving manager required')
 if action=='approve' and not req.get('supplierPhysicalSigned'):raise ValueError('Confirm signed supplier document before approval')
 if action=='approve' and not req.get('managerApprovalConfirmed'):raise ValueError('Management approval confirmation required')
 with LOCK,db.connect(DB,timeout=20) as c:
  c.execute('BEGIN IMMEDIATE')
  row,doc=get_quote(id,c)
  if row[1]!='PENDING_REVIEW':raise ValueError('This submission has already been decided')
  if action=='reject':
   doc['reviewNotes']=notes;c.execute('UPDATE supplier_submissions SET status=?,reviewer=?,payload=? WHERE id=?',('REJECTED',actor,json.dumps(doc,ensure_ascii=False),id));c.commit();return {'ok':True,'status':'REJECTED'}
  # V1C: an approved supplier quotation stays in Supplier Quotes / Quotation. The Journey holds actual
  # (invoiced) fees only, so nothing is written into the Journey records any more.
  now=datetime.datetime.now(datetime.timezone.utc).isoformat();doc['physicalSupplierSigned']=True;doc['managerApprovalName']=manager;doc['reviewNotes']=notes
  c.execute('UPDATE supplier_submissions SET status=?,reviewer=?,manager=?,approved_at=?,imported_ids=?,payload=? WHERE id=?',('APPROVED',actor,manager,now,json.dumps([]),json.dumps(doc,ensure_ascii=False),id))
  c.commit();return {'ok':True,'status':'APPROVED','importedIds':[],'note':'Approved. The quotation is kept in Supplier Quotes; the Journey shows actual invoices only.'}

def letters(n):
 s='';n+=1
 while n:n,r=divmod(n-1,26);s=chr(65+r)+s
 return s

def xmlstr(s):return escape(str(s if s is not None else ''))
def sheet_xml(rows,widths=None):
 lines=['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0" showGridLines="0"/></sheetViews>']
 if widths:lines.append('<cols>'+''.join(f'<col min="{i+1}" max="{i+1}" width="{w}" customWidth="1"/>' for i,w in enumerate(widths))+'</cols>')
 lines.append('<sheetData>')
 for i,row in enumerate(rows,1):
  lines.append(f'<row r="{i}" ht="{29 if i in (1,2) else 21}" customHeight="1">')
  for j,value in enumerate(row):
   if value is None:continue
   address=letters(j)+str(i)
   # 1C92: text is always text — a supplier's "=…" never becomes a formula (these sheets make none of their own)
   if isinstance(value,(int,float)) and not isinstance(value,bool):lines.append(f'<c r="{address}" s="{2 if i>4 else 1}"><v>{value}</v></c>')
   else:lines.append(f'<c r="{address}" t="inlineStr" s="{1 if i<=4 else 0}"><is><t>{xmlstr(value)}</t></is></c>')
  lines.append('</row>')
 lines.append('</sheetData><pageMargins left="0.3" right="0.3" top="0.5" bottom="0.5" header="0.2" footer="0.2"/><pageSetup orientation="landscape" paperSize="9" fitToWidth="1"/></worksheet>')
 return ''.join(lines)

def xlsx_bytes(submission_id):
 with db.connect(DB,timeout=20) as c:
  row,doc=get_quote(submission_id,c);metadata=c.execute('SELECT reviewer,manager,approved_at FROM supplier_submissions WHERE id=?',(submission_id,)).fetchone()
 totals=sum(l['total'] for l in doc['lines']);headers=['No.','Stage','Description','Container','Quantity','UOM','Unit Price (RM)','Total NET (RM)','Remarks','distanceKm','chargeableDistanceKm','weightKg','chargeableWeightKg','lengthM','widthM','heightM','volumeM3','tripCount','storageDays','handlingHours','rateBasis','anchorEvidence']
 quote=[['BOILERMECH | SUPPLIER QUOTATION & CONFIRMATION'],['Project',doc['project'],'Supplier',doc['supplier']],['Quotation Ref',doc['quotationRef'],'Quotation Date',doc['quotationDate'],'Valid Until',doc['validUntil']],['Origin',doc['origin'],'Destination',doc['destination']],headers]
 for i,line in enumerate(doc['lines'],1):quote.append([i,STAGES[line['stage']],line['description'],line['container'],line['quantity'],line['uom'],line['unitPrice'],line['total'],line['remarks']]+[line.get('anchors',{}).get(k,'') for k in ['distanceKm', 'chargeableDistanceKm', 'weightKg', 'chargeableWeightKg', 'lengthM', 'widthM', 'heightM', 'volumeM3', 'tripCount', 'storageDays', 'handlingHours', 'rateBasis', 'anchorEvidence']])
 quote.extend([['','','','','','','TOTAL NET (RM)',round(totals,2)],[],['Supplier quotation confirmed by (printed name)',doc['supplierSignatory']],['Supplier signature','____________________________','Date','________________'],['Supplier company stamp','____________________________'],['Terms',doc['terms']]])
 if doc.get('shipmentAnchors'):
  quote.extend([[],['SHIPMENT LEVEL ANCHORS']]);quote.extend([[k,v] for k,v in doc['shipmentAnchors'].items()])
 if doc.get('customFields'):
  quote.append([]);quote.append(['ADDITIONAL SUPPLIER INFORMATION'])
  for f in doc['customFields']:quote.append([f['label'],f['value']])
 approval=[['BOILERMECH | MANAGEMENT REVIEW & APPROVAL'],['Project',doc['project'],'Supplier',doc['supplier']],['Quotation Reference',doc['quotationRef'],'Status',row[1]],['Origin',doc['origin'],'Destination',doc['destination']],['Total NET (RM)',round(totals,2)],['Review notes',doc.get('reviewNotes','')],[],['Prepared By (name)',metadata[0] or '________________________','Signature','________________________','Date','________________'],['Checked By (name)','________________________','Signature','________________________','Date','________________'],['Approved By (name)',metadata[1] or '________________________','Signature','________________________','Date','________________'],['Approved at (system record)',metadata[2] or 'Pending'],['Important','Quotation approval is not an ACTUAL invoice. Paper signatures must be obtained and retained.']]
 if doc.get('customFields'):
  approval.extend([[],['Additional fields confirmed by supplier']])
  for f in doc['customFields']:approval.append([f['label'],f['value']])
 sheets=[('Supplier Quote',quote,[9,23,50,17,13,17,20,22,38]),('Approval & Signatures',approval,[30,33,16,32,16,24])]
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'+''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1,3))+'</Types>')
  z.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
  z.writestr('xl/workbook.xml','<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'+''.join(f'<sheet name="{xmlstr(name)}" sheetId="{i}" r:id="rId{i}"/>' for i,(name,_,_) in enumerate(sheets,1))+'</sheets></workbook>')
  z.writestr('xl/_rels/workbook.xml.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in (1,2))+'<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
  # 1C87: printed plain — dark lettering, a thin line under the heading rows, no coloured band
  z.writestr('xl/styles.xml','<?xml version="1.0" encoding="UTF-8"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="13"/><color rgb="FF15465B"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="3"><border><left/><right/><top/><bottom/><diagonal/></border><border><left/><right/><top/><bottom style="thin"><color rgb="FF9AABB6"/></bottom><diagonal/></border><border><left style="thin"><color rgb="FF9AABB6"/></left><right style="thin"><color rgb="FF9AABB6"/></right><top style="thin"><color rgb="FF9AABB6"/></top><bottom style="thin"><color rgb="FF9AABB6"/></bottom><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="2" xfId="0" applyBorder="1"/><xf numFmtId="0" fontId="1" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1"/><xf numFmtId="2" fontId="0" fillId="0" borderId="2" xfId="0" applyNumberFormat="1" applyBorder="1"/></cellXfs></styleSheet>')
  for i,(_,rows,width) in enumerate(sheets,1):z.writestr(f'xl/worksheets/sheet{i}.xml',sheet_xml(rows,width))
 import xlsx_brand   # 1C87: the BoilerMech Energy logo beside each title
 return xlsx_brand.add_logo(out.getvalue(),{1:(3,0,36),2:(2,0,36)})

def comparison_xlsx_bytes(project):
 quotes=[q for q in all_submissions() if q['project']==project and q['status']!='REJECTED']
 if not quotes:raise ValueError('No supplier quotations for selected project')
 rows=[['BOILERMECH | SUPPLIER COMPARISON'],['Project',project,'Supplier options',len(quotes)],['Only compare matching fee, equipment and UOM; totals may reflect different quantity.'],[],['Supplier','Quote ref','Status','Stage','Fee description','Equipment','Qty','UOM','Unit NET RM','Total NET RM','distanceKm','chargeableDistanceKm','weightKg','chargeableWeightKg','lengthM','widthM','heightM','volumeM3','tripCount','storageDays','handlingHours','rateBasis','anchorEvidence']]
 for q in quotes:
  for x in q['quotation']['lines']:rows.append([q['supplier'],q['reference'],q['status'],STAGES[x['stage']],x['description'],x['container'],x['quantity'],x['uom'],x['unitPrice'],x['total']]+[x.get('anchors',{}).get(k,'') for k in ['distanceKm', 'chargeableDistanceKm', 'weightKg', 'chargeableWeightKg', 'lengthM', 'widthM', 'heightM', 'volumeM3', 'tripCount', 'storageDays', 'handlingHours', 'rateBasis', 'anchorEvidence']])
 rows.append([]);rows.append(['SUPPLIER TOTALS'])
 for q in quotes:rows.append([q['supplier'],q['reference'],q['status'],'','','','','','Total',round(sum(x['total'] for x in q['quotation']['lines']),2)])
 approval=[['BOILERMECH | SUPPLIER SELECTION APPROVAL'],['Project',project],['Recommended supplier','________________________________'],['Quotation reference','________________________________'],['Decision rationale','________________________________'],[],['Prepared By','________________________','Signature','________________________','Date','__________'],['Checked By','________________________','Signature','________________________','Date','__________'],['Approved By','________________________','Signature','________________________','Date','__________'],['Important','Print and obtain actual signatures. Approval not equivalent to actual spend.']]
 src=xlsx_bytes(quotes[0]['id']);out=io.BytesIO()
 with zipfile.ZipFile(io.BytesIO(src)) as inp,zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as dest:
  for name in inp.namelist():
   data=inp.read(name)
   if name=='xl/worksheets/sheet1.xml':data=sheet_xml(rows,[28,22,18,24,47,18,11,11,19,19]).encode()
   elif name=='xl/worksheets/sheet2.xml':data=sheet_xml(approval,[38,40,17,33,17,20]).encode()
   elif name=='xl/workbook.xml':data=data.replace(b'Supplier Quote',b'Supplier Comparison').replace(b'Approval &amp; Signatures',b'Mgmt Approval')
   dest.writestr(name,data)
 return out.getvalue()


def draft_xlsx_bytes(doc):
    """Generate supplier-editable Excel from the currently filled draft without storing it.
    Requires a validated supplier quote object; spreadsheet is not an approved quote.
    """
    from io import BytesIO
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    if not isinstance(doc,dict) or len(doc.get('lines',[]))>120:raise ValueError('Invalid supplier quotation draft')
    wb=Workbook();ws=wb.active;ws.title='Supplier Quotation'
    ws.merge_cells('A1:H1');ws['A1']='BOILERMECH | SUPPLIER QUOTATION (DRAFT)';ws['A1'].font=Font(bold=True,color='15465B',size=16);ws.row_dimensions[1].height=30   # 1C87: no coloured band
    headers=[('Supplier',doc.get('supplier')),('Project Number',doc.get('project')),('Quotation Reference',doc.get('quotationRef')),('Quotation Date',doc.get('quotationDate')),('Valid Until',doc.get('validUntil')),('Origin',doc.get('origin')),('Destination',doc.get('destination')),('Supplier Representative',doc.get('supplierSignatory'))]
    def put(r,c,v):   # 1C92: a person's text that starts with "=" stays text (openpyxl would make it a formula)
        cell=ws.cell(r,c,v)
        if isinstance(v,str) and v.startswith('='):cell.data_type='s'
        return cell
    for i,(label,value) in enumerate(headers,3):ws.cell(i,1,label).font=Font(bold=True);put(i,2,str(value or ''))
    anchors=doc.get('shipmentAnchors') or {}
    row=13;ws.cell(row,1,'SHIPMENT ANCHORS');ws.cell(row,1).font=Font(bold=True)
    for k,v in anchors.items():row+=1;put(row,1,str(k));put(row,2,v if isinstance(v,(int,float)) else str(v))
    row+=3;columns=['Stage','Fee Description','Container / Equipment','Quantity','UOM','Unit Price (RM)','Total NET RM','Notes'];
    from openpyxl.styles import Border, Side
    for c,label in enumerate(columns,1):cell=ws.cell(row,c,label);cell.font=Font(bold=True,color='15465B');cell.border=Border(bottom=Side(style='medium',color='15465B'));cell.alignment=Alignment(wrap_text=True)
    fees=[x for x in (doc.get('lines') if isinstance(doc.get('lines'),list) else []) if isinstance(x,dict)]
    # Include editable blank fee lines; the supplier can fill or copy rows in Excel.
    # Formula-based totals update when Unit Price or Quantity changes.
    first_fee_row=row+1
    for fee in [*fees,*([{}]*max(10,15-len(fees)))]:
      row+=1
      vals=[fee.get('stage',''),fee.get('description',''),fee.get('container',''),fee.get('quantity',''),fee.get('uom',''),fee.get('unitPrice',''),f'=IF(OR(D{row}="",F{row}=""),"",ROUND(D{row}*F{row},2))','']
      for c,value in enumerate(vals,1):(ws.cell(row,c,value) if c==7 else put(row,c,value));ws.cell(row,c).border=Border(left=Side(style='thin',color='9AABB6'),right=Side(style='thin',color='9AABB6'),top=Side(style='thin',color='9AABB6'),bottom=Side(style='thin',color='9AABB6'))   # 1C87: printed with lines
      for c in (6,7):ws.cell(row,c).number_format='"RM" #,##0.00'
      for c in range(1,9):ws.cell(row,c).alignment=Alignment(wrap_text=True,vertical='top')
    last_fee_row=row
    row+=2;ws.cell(row,1,'TOTAL NET RM');ws.cell(row,7,f'=SUM(G{first_fee_row}:G{last_fee_row})');ws.cell(row,7).number_format='"RM" #,##0.00'
    row+=2;ws.cell(row,1,'Supplier Signature');row+=3;ws.cell(row,1,'Company Stamp');row+=3;ws.cell(row,1,'Management Approval');row+=2;ws.cell(row,1,'NOT APPROVED: requires signed quotation and management verification')
    for c,w in enumerate([26,43,25,16,15,20,22,30],1):ws.column_dimensions[get_column_letter(c)].width=w
    ws.freeze_panes=f'A{first_fee_row}';ws.sheet_view.showGridLines=False
    ws.row_dimensions[2].height=42   # 1C87: the BoilerMech Energy logo under the title
    output=BytesIO();wb.save(output)
    import xlsx_brand
    return xlsx_brand.add_logo(output.getvalue(),{1:(0,1,50)})
