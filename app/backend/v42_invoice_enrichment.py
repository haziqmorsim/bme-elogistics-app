"""V42A: apply explicit Book1 page-to-project mappings to source fee records.
Multiple project refs are ASSOCIATIONS, not individual allocated costs.
"""
import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
MAPPING_FILE=ROOT/'data'/'V42A_18NOV_USER_PROJECT_MAPPING.json'

def mapping():
 return json.loads(MAPPING_FILE.read_text(encoding='utf-8'))

def project_refs(page):
 return list(mapping()['pageProjectNumbers'].get(str(int(page)),[]))

def normalized(text):
 return re.sub(r'[^A-Z0-9]','',str(text or '').upper())

def enrich_record(record,page):
 """Enrich only fingerprint-matching source lines using Book1 and printed PDF header.

 Invoice header facts are WHOLE SHIPMENT context, not fee-level measurements.
 Previously imported source records are repaired idempotently on every startup.
 """
 refs=project_refs(page)
 record['projectCandidates']=refs
 record['projectMappingSource']='Book1.xlsx / page '+str(page)
 record['projectAllocationMethod']='SINGLE_PROJECT' if len(refs)==1 else ('MULTI_PROJECT_UNALLOCATED' if refs else 'NO_PROJECT_REFERENCE')
 record['projectAllocationVerified']=len(refs)==1 and bool(re.fullmatch(r'[A-Z]{2}\d{3,6}[A-Z]?',refs[0]))
 if refs and any(not re.fullmatch(r'[A-Z]{2}\d{3,6}[A-Z]?',r) for r in refs):
  record['projectMappingReview']='Book1 contains an abbreviated/numeric or nonstandard reference; preserve literal value but verify before assigning project cost.'
 if len(refs)==1 and record['projectAllocationVerified']:
  # Restore old typo ST0764 only on verified page 15 source record.
  legacy_typo=page==15 and normalized(record.get('projectNo'))=='ST0764'
  if legacy_typo or not record.get('projectNo') or normalized(record.get('projectNo'))==normalized(record.get('shipment','')):
   record['projectNo']=refs[0]
   record['shipment']=refs[0]
  if page==15:
   record['projectNo']='ST7064';record['shipment']='ST7064'
   record['projectNoEvidence']='18 Nov PDF p15 handwritten Project No + user confirmation; corrects Book1 ST0764 transcription'
 else:
  if not record.get('projectNo'):
   record['projectNo']=''
   record['shipment']='SOURCE INVOICE '+str(record.get('invoiceRef',''))
 if len(refs)>1:
  record['sharedProjectCostUnallocated']=True
  record['projectAllocationNote']='This fee is shared by '+', '.join(refs)+'; do not multiply NET by project count.'
 else:
  record.pop('sharedProjectCostUnallocated',None)
  record.pop('projectAllocationNote',None)
 facts=source_header(page)
 if facts:
  record['invoiceHeaderEvidence']='Shipping Invoice Dated 18th Nov.pdf / page '+str(page)
  summary=invoice_header_summary(record.get('invoiceRef'))
  if summary:record['invoiceFinancialSummary']=summary
  record['sourceHeaderData']=dict(facts)
  for key in ('origin','dest'):
   if facts.get(key):record[key]=facts[key]
  record['sourceFrom']=record.get('origin','')
  record['sourceTo']=record.get('dest','')
  if facts.get('weightKg') is not None:record['weightKg']=facts['weightKg']
  if facts.get('equipment'):
   record['container']=facts['equipment']
   record['sourceContainerOriginal']=facts['equipment']
   record['equipmentDisplay']=facts['equipment']
   record['equipmentEvidence']='SAME_INVOICE_CONTEXT'
  anchors=record.get('shipmentAnchors') or {}
  for source,dest in [('weightKg','shipmentWeightKg'),('volumeM3','shipmentVolumeM3'),('packageCount','shipmentPackageCount')]:
   if facts.get(source) is not None:anchors[dest]=facts[source]
  if anchors:
   anchors['shipmentAnchorEvidence']=record['invoiceHeaderEvidence']+' / printed invoice header'
   anchors['measurementScope']='WHOLE_INVOICE_SHIPMENT_NOT_PER_FEE'
   record['shipmentAnchors']=anchors
  if facts.get('serviceDate') and not record.get('serviceDate'):record['serviceDate']=_date_iso(facts['serviceDate'])
  if facts.get('sourcePrintedProject'):record['originalPrintedProjectReference']=facts['sourcePrintedProject']
  if page==21:
   record['projectSourceConflict']='Book1 maps PB0932; printed CLS invoice header shows 0508. Do not silently change Book1 mapping.'
  if page==22:
   record['projectSourceConflict']='Book1 page 22 blank; PDF header shows PB0932. Printed reference retained pending confirmation.'
  # Invoice-wide route does not replace a clearly stated origin/destination on a fee line.
  desc=str(record.get('description') or '')
  if str(record.get('supplier','')).upper()=='CNC':
   m=re.search(r'(?:TRAILER|LORRY).*?:\s*(.+?)\s+TO\s+(.+)$',desc,re.I)
   if m:
    record['origin']=m.group(1).strip()+', Malaysia'
    record['dest']=m.group(2).strip()+', Malaysia'
    record['sourceFrom']=record['origin'];record['sourceTo']=record['dest']
  if page==19 and 'TRANSPORTATION' in desc.upper() and 'BOILERMECH' in desc.upper():
   record['origin']='Boilermech, Subang, Malaysia';record['dest']='Port Klang Warehouse, Malaysia'
   record['sourceFrom']=record['origin'];record['sourceTo']=record['dest']
 return record


def _date_iso(text):
 try:
  d,m,y=str(text).split('/');return f'{y}-{m}-{d}'
 except (ValueError,TypeError):return text


def invoice_header_summary(invoice_ref):
 import csv
 def key(s):return normalized(s)
 with (ROOT/'data'/'V39A_18NOV_INVOICE_HEADERS.csv').open(encoding='utf-8-sig',newline='') as fp:
  for row in csv.DictReader(fp):
   if key(row.get('invoiceRef'))==key(invoice_ref):
    return {'documentType':row.get('documentType',''),'invoiceNetRM':row.get('printedNetRM'),
            'invoiceSstRM':row.get('printedSstRM'),'invoiceGrossRM':row.get('printedGrossRM'),
            'invoiceFeeLineCount':row.get('recognizedFeeRows'),'invoiceSourcePages':row.get('sourcePages')}
 return {}


def source_header(page):
 data=json.loads((ROOT/'data'/'V45A_18NOV_INVOICE_HEADER_EVIDENCE.json').read_text(encoding='utf8'))
 return data['pages'].get(str(int(page)),{})

def classify(description,supplier,old_code):
 s=str(description or '').upper()
 # SURVEY at Port Klang: marine tug/tow suitability, not generic export compliance.
 # Taxonomy has no precise marine survey code. Keep stage 04, mark review explicitly.
 if 'SURVEY' in s and str(supplier).upper()=='LINKS':
  return '04J', 'Marine tug / towage suitability survey at origin Port Klang (Port A), dedicated marine survey code'
 if any(t in s for t in ('TRAILER','10-TON LORRY','TRANSPORTATION CHARGES','TRANSPORT CHARGES')):
  return '02G','Origin inland transport / trucking, not ocean freight'
 if 'STORAGE' in s:return '03A','Storage / temporary store'
 if 'FUMIGAT' in s:return '03C','Fumigation / treatment'
 if 'INSURANCE' in s or 'PREMIUM' in s:return '05C','Marine insurance / premium'
 if 'ALL IN DOOR TO DOOR' in s:return '07E','Bundled door-to-door charge; not separate included services'
 return old_code,''
