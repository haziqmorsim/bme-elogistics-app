"""Generic, review-first workbook parser. Never guesses a price from unrelated numeric columns.
Column mapping is per sheet and can be explicitly overridden before import.
"""
from io import BytesIO
from datetime import date,datetime
from collections import Counter
import re, hashlib
from openpyxl import load_workbook

ALIASES={
 'project_no':['project number','project no','project no.','project (pb / mp)','project ref','project','job number','job no','project code','project id','job ref'],
 'invoice_no':['invoice number','invoice no','invoice no.','inv no','inv. no.','invoice ref','invoice #','invoice','tax invoice number','tax invoice no','bill no'],
 'supplier':['supplier name','supplier','vendor name','vendor','company name','forwarder'],
 'origin':['pickup location','pick up','origin','from location','from','pol','loading port'],
 'destination':['delivery location','destination','to location','to','pod','discharge port'],
 'origin_company':['pickup company','origin company','shipper'],
 'destination_company':['delivery company','destination company','consignee'],
 'do_no':['delivery order number','delivery order no','do number','do no','d/o no','delivery order'],
 'lorry_type':['lorry type','vehicle type','transport type','truck type','lorry'],
 'tonnage_t':['lorry tonnage','vehicle tonnage','tonnage','lorry ton'],
 'length_ft_numeric':['length ft','lorry length','vehicle length','length'],
 'lorry_no':['lorry no','truck no','vehicle no','vehicle registration'],
 'invoice_date':['invoice date','date of invoice','inv date'],
 'delivery_date':['delivery date','delivery on','date delivered'],
 'quote_rm':['quotation amount','quote amount','quoted amount','quoted price','quoted rm'],
 'invoice_rm':['invoice net','net amount','net price','invoice amount','amount (rm)','net (rm)','net total','total net','net charge'],
 'sst_rm':['sst amount','sst (rm)','sst rm','tax amount'],
 'total_rm':['gross total','grand total','total inc sst','total including tax','total (rm)'],
 'distance_km':['distance km','distance (km)','mileage km','km'],
 'fee_description':['fee description','charge description','description of charges','fee type','service description','description','charges','service','particulars','charge particulars'],
 'quantity':['quantity','qty','qty.','units','no of units','no. of trips'],
 'uom':['unit of measure','billing uom','uom','unit'],
 'unit_price':['unit price','rate per unit','unit rate','rate (rm)','unit cost'],
 'equipment':['container type','container size','equipment','container','size','equipment type','vehicle / container'],
 'basis':['record basis','price basis','actual / quote','basis','actual or quoted','source type','record type','type'],
}
NUMBER_FIELDS={'tonnage_t','length_ft_numeric','invoice_rm','quote_rm','sst_rm','total_rm','distance_km','quantity','unit_price'}
DATE_FIELDS={'invoice_date','delivery_date'}
CORE={'project_no','invoice_no','supplier','fee_description','invoice_rm','quote_rm','origin','destination','do_no'}

def norm(v):return re.sub(r'[^a-z0-9]+',' ',str(v or '').lower()).strip()

def clean(v):
 if isinstance(v,(datetime,date)):return v.date().isoformat() if isinstance(v,datetime) else v.isoformat()
 if v is None:return ''
 return str(v).strip()

def detect(blob):
 wb=load_workbook(BytesIO(blob),read_only=True,data_only=True,keep_links=False)
 try:
  specs={}
  for ws in wb.worksheets:
   if ws.sheet_state!='visible':continue
   candidate=None
   for ridx,row in enumerate(ws.iter_rows(min_row=1,max_row=min(ws.max_row or 1,30),values_only=True),1):
    headers={str(i+1):clean(v)[:120] for i,v in enumerate(row) if clean(v)}
    matches=auto_map(headers)
    score=sum(3 if k in CORE else 1 for k in matches)
    if candidate is None or score>candidate[0]:candidate=(score,ridx,headers,matches)
   if candidate:
    score,ridx,headers,matches=candidate
    specs[ws.title]={'header_row':ridx,'headers':headers,'mapping':matches,'confidence':score,'ready':bool(set(matches)&CORE) and bool(set(matches)&{'invoice_rm','quote_rm','fee_description','invoice_no','do_no'})}
  return specs
 finally:wb.close()

def auto_map(headers):
 mapped={};used=set()
 for field,aliases in ALIASES.items():
  for alias in aliases:
   found=[col for col,label in headers.items() if norm(label)==norm(alias) and col not in used]
   if found:
    mapped[field]=found[0];used.add(found[0]);break
 return mapped

def validate(specs):
 """The sheets to read. 1D21: a sheet without any chosen column (a cover, notes, a price list) is left out — it had to be mapped
 as well, so a workbook with such a sheet could not be imported at all."""
 if not specs:raise ValueError('This workbook has no table with headings.')
 used={}
 for sheet,s in specs.items():
  h=s.get('headers') or {};m=s.get('mapping') or {}
  if not m:continue
  if not isinstance(m,dict) or any(c not in h for c in m.values()):raise ValueError('Invalid column mapping in '+sheet)
  if len(set(m.values()))!=len(m):raise ValueError('“'+sheet+'”: one Excel column is chosen for two fields.')
  if not (set(m)&CORE):raise ValueError('“'+sheet+'”: choose the column of the project, the invoice, the supplier or the fee (or set every field to “Not mapped” to leave this sheet out).')
  if not (set(m)&{'invoice_rm','quote_rm','fee_description','invoice_no','do_no'}):raise ValueError('“'+sheet+'”: choose the column of the amount, the fee, the invoice number or the DO number (or set every field to “Not mapped” to leave this sheet out).')
  used[sheet]=s
 if not used:raise ValueError('Choose the columns of at least one worksheet.')
 return used

def parse(blob,specs,ton_ft,num,dateparse):
 left=[k for k,v in specs.items() if not v.get('mapping')]
 specs=validate(specs)
 wb=load_workbook(BytesIO(blob),read_only=True,data_only=True,keep_links=False)
 try:
  result={};warnings=[f'“{k}” has no fee columns and is not read' for k in left]
  for sheet,s in specs.items():
   if sheet not in wb.sheetnames:raise ValueError('Missing worksheet: '+sheet)
   ws=wb[sheet];rows=[];hdr=int(s['header_row']);mapping=s['mapping']; count_skipped=0
   for ridx,values in enumerate(ws.iter_rows(min_row=hdr+1,values_only=True),hdr+1):
    if ridx>120000:raise ValueError('Worksheet exceeds safe row limit')
    raw={str(i+1):clean(v) for i,v in enumerate(values) if clean(v)}
    if not raw:continue
    rec={field:raw.get(col,'') for field,col in mapping.items()}
    if not any(rec.get(k) for k in mapping):count_skipped+=1;continue
    # Skip total/subtotal rows, not independent fee lines.
    if norm(rec.get('fee_description')) in ('grand total','total','subtotal') and not rec.get('invoice_no'):count_skipped+=1;continue
    for key in NUMBER_FIELDS:
     if key in rec:rec[key]=num(rec[key])
    for key in DATE_FIELDS:
     if key in rec:rec[key]=dateparse(rec[key])
    ton,ft=ton_ft(rec.get('tonnage_t'),rec.get('length_ft_numeric'),rec.get('equipment'))
    rec['tonnage_t']=ton or (rec.get('tonnage_t') if isinstance(rec.get('tonnage_t'),(int,float)) else None)
    rec['length_ft_numeric']=ft or (rec.get('length_ft_numeric') if isinstance(rec.get('length_ft_numeric'),(int,float)) else None)
    if rec.get('invoice_rm') is None and rec.get('quantity') and rec.get('unit_price'):
     # No inferred invoice amount: unit price x qty must be reviewed and is left uncalculated.
     pass
    rec['source_row']=ridx;rec['source_sheet']=sheet;rec['source_cells']=raw
    rec['row_key']=hashlib.sha256(f'{sheet}\0{ridx}'.encode()).hexdigest()
    basis=norm(rec.get('basis'))
    rec['source_basis']='QUOTED' if any(w in basis for w in ['quote','proforma','quotation']) or (rec.get('invoice_rm') is None and rec.get('quote_rm') is not None) else ('ACTUAL' if any(w in basis for w in ['actual','invoice']) or (not basis and rec.get('invoice_no')) else 'UNVERIFIED')   # 1D21: a row with an invoice number is an invoiced fee — a list without an "Actual / Quoted" column was left out of Insights and of every total
    rows.append(rec)
   if count_skipped:warnings.append(f'{sheet}: {count_skipped} row{"" if count_skipped==1 else "s"} without a fee (totals, notes) not read')
   result[sheet]=rows
  return result,warnings
 finally:wb.close()
