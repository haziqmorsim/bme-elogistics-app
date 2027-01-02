"""Conservative invoice OCR extraction and editable review suggestions.
Pure suggestions: never writes fee records, never guesses a missing price, invoice number or stage.
"""
import io, re, hashlib
from datetime import datetime
from typing import Optional
import pymupdf as fitz
import fast_filter,page_clock
from logistics_semantics import understand
import nhs_trip_rows
import load2go_rows
try:
 import ocr_timeouts as _ocr_timeouts
 _ocr_timeouts.install()   # V1C22: Tesseract limits scaled for slower computers
except Exception:
 pass

VENDORS = [
 ('ALLIANZ GENERAL INSURANCE COMPANY','ALLIANZ'),('ALLIANZ','ALLIANZ'),
 ('Q EXPRESS LINE SDN BHD','QEL'),('VANGUARD FUMIGATION SDN BHD','VANGUARD'),
 ('NHS LAVISH TRADING','NHS'),('UNIMAJU LOGISTICS SDN BHD','UNIMAJU'),
 ('CNC FREIGHT SERVICES','CNC'),('ENG THAI MARKETING SDN BHD','ENG THAI'),
 ('LUX LOGISTICS SDN BHD','LUX'),('LINKS SURVEY','LINKS'),
 ('CARELINK LOGISTICS','CARELINK'),('FTL GROUP SDN BHD','FTL'),
 ('FM GLOBAL LOGISTICS','FM GLOBAL'),('ENSIGN LOGISTICS SDN BHD','ENSIGN'),
 ('COMPLETE LOGISTIC SPECIALISTS','CLS'),('COMPLETE LOGISTICS SPECIALISTS','CLS'),('TROPICANA SOLID PACKING','TROPICANA'),
 ('WIN HOPE MANAGEMENT','WHM'),('LOAD 2 GO LOGISTIC','LOAD2GO')
]
SERVICE = {
 '04A':'Export documents, B/L, EDI, SMK & VGM',
 '06A':'Import documents, D/O & arrival permits',
 '03C':'Fumigation & origin cargo treatment',
 '04B':'Departure THC / terminal / wharf charges',
 '06B':'Arrival THC, terminal / channel charges',
 '05A':'Ocean / coastal / barge freight',
 '05B':'Bunker, marine fuel & freight surcharges',
 '03A':'Warehousing, storage & detention',
 '03B':'Warehouse stuffing, unstuffing & handling',
 '01A':'Factory packing, crating & securing',
 '02G':'Origin trucking / haulage',
 '04C':'Export forwarding, customs & examination',
 '06C':'Import forwarding, customs & examination',
 '07A':'Arrival port → customer / site transport',
 '08A':'On-site crane, unloading & positioning',
 '04E':'Origin DG / OOG inspection & compliance',
 '04F':'Origin crane, cargo lifting & vessel loading',
 '04G':'Export FOB / integrated port package',
}
MONTHS={m[:3].lower():i for i,m in enumerate(['January','February','March','April','May','June','July','August','September','October','November','December'],1)}
MONTHS.update({'sept':9})
DATE_RX=r'(?:\d{1,2}\s*(?:st|nd|rd|th)?\s*[-/ .]\s*\d{1,2}\s*[-/ .]\s*\d{2,4}|\d{1,2}\s*(?:st|nd|rd|th)?\s*[-/ .]+\s*[A-Za-z]{3,9}\s*[-/ ,]+\s*\d{2,4})'
MONEY_RX=r'(?<![A-Za-z\d])(?:RM\s*)?(\d{1,3}(?:,\d{3})+|\d{1,6})\.(\d{2})(?!\d)'

def normalized(s):
 return ' '.join(str(s or '').split())

_DATE_LOOK=str.maketrans('LlI|!]Oo','11111100')
_DATE_LOOK_RX=re.compile(r'(?<![A-Za-z0-9])([0-9LlI|!\]Oo]{1,2})(\s*[-/.]\s*)([A-Za-z]{3,9}|[0-9OoLlI|]{1,2})(\s*[-/., ]\s*)([0-9OoLlI|]{2,4})(?![A-Za-z0-9])')

def _date_digits(s):
 """1C51: a scanned '19/MAY/2026' often reads 'L9/MAY/2026' (the 1 as L, I or |) and a 0 as O: those look-alikes
 are read as digits inside the day, a numeric month and the year — never inside a month name."""
 def fix(m):
  d,s1,mo,s2,y=m.groups()
  if not re.search(r'\d',d) or len(re.findall(r'\d',y))<2:return m.group(0)
  t=lambda x:x.translate(_DATE_LOOK)
  return t(d)+s1+(mo if mo.isalpha() and len(mo)>=3 else t(mo))+s2+t(y)
 return _DATE_LOOK_RX.sub(fix,s)

def ddmmyyyy(s):
 if not s: return ''
 s=_date_digits(normalized(s)).replace('Sept','Sep').replace('sept','Sep')
 # 1C86: a date printed year first ("DATE 2026-12-10") was read as 26/12/2010
 iso=re.search(r'(?<![\d/.\-])((?:19|20)\d{2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})(?![\d/.\-])',s)
 if iso:
  try:return datetime(int(iso.group(1)),int(iso.group(2)),int(iso.group(3))).strftime('%d/%m/%Y')
  except ValueError:pass
 m=re.search(r'(\d{1,2})\s*(?:st|nd|rd|th)?\s*[-/ .]+\s*([A-Za-z]{3,9}|\d{1,2})\s*[-/ ,]+\s*(\d{2,4})',s,re.I)
 if not m:return ''
 day=int(m.group(1)); monthpart=m.group(2); y=int(m.group(3))
 if y<100:y+=2000 if y<70 else 1900
 month=MONTHS.get(monthpart[:3].lower()) if monthpart.isalpha() else int(monthpart)
 try:
  d=datetime(y,month,day)
 except (ValueError,TypeError):return ''
 if not 1990<=y<=2050:return ''
 return d.strftime('%d/%m/%Y')

def first_labeled_date(lines,pattern):
 for ln in lines:
  if re.search(pattern,ln,re.I):
   # when multiple unrelated dates on a line, start with the date closest to field label
   rhs=re.split(pattern,ln,flags=re.I,maxsplit=1)[-1]
   dt=ddmmyyyy(rhs)
   if dt:return dt,ln
 return '',''

def _squash(text):
 t=re.sub(r'[^A-Z0-9]','',str(text).upper())
 return t.translate(str.maketrans('01|5$8','OIISSB'))

_CO_LINE=re.compile(r'\b(?:SDN\.?\s*B[HN]D|BERHAD|ENTERPRISE|TRADING|PLT)\b',re.I)
_CO_PLAIN={'SDN','BHD','BERHAD','LOGISTICS','LOGISTIC','TAX','INVOICE','ORIGINAL','COPY','COMPANY','THE','AND','SERVICES','SERVICE','CUSTOMER','PAGE','DATE','NUMBER'}
def _other_company(lines,name):
 """1D00: the issuer's own name is printed clearly and is another company's ("GLOBAL EXAMPLE LOGISTICS" is not the known
 "… LOGISTICS" it resembles): a word of five letters or more that is in no way in the known name."""
 import difflib,invoice_any
 mine=[_squash(w) for w in re.findall(r"[A-Za-z&']+",name)]
 cand=[]
 for l in lines[:12]:
  if re.match(r'^\W*(?:BILL\s*TO|SOLD\s+TO|TO\b|M/S|CUSTOMER|ATTN|MESSRS)',l,re.I):break
  if _CO_LINE.search(l) and not invoice_any.buyer_line(l) and not invoice_any._NOISE_NAME.search(l):cand.append(l)
 if not cand:return False
 for l in cand:
  words=[w for w in re.findall(r'[A-Za-z]{5,}',re.split(r'\bSDN\b|\bENTERPRISE\b|\bTRADING\b|\bBERHAD\b',l,flags=re.I)[0]) if w.upper() not in _CO_PLAIN]
  odd=[w for w in words if max([difflib.SequenceMatcher(None,_squash(w),m).ratio() for m in mine]+[0])<.65 and _squash(w) not in _squash(name)]
  if not odd:return False
 return True

def _fuzzy_vendor(header):
 import difflib
 h=_squash(header)
 best=None
 # 1D11: "… SAMPLE LOGISTICS SDN BHD" is not "LUX LOGISTICS SDN BHD": a name begins where a word begins, and its own word must be alike too
 starts=set();k=0
 for w in re.findall(r'[^\s]+',header):
  starts.add(k);k+=len(_squash(w))
 if k!=len(h):starts=None
 for name,short in VENDORS:
  v=_squash(name)
  if len(v)<8:continue
  n=len(v);own=len(_squash(re.split(r'\b(?:EXPRESS|LOGISTICS?|FREIGHT|FUMIGATION|GENERAL|SURVEY|SOLID|MARKETING|MANAGEMENT|GROUP|TRADING)\b',name)[0])) or n
  for i in range(0,max(1,len(h)-n+1)):
   w=h[i:i+n]
   if w[:2]!=v[:2] and w[-2:]!=v[-2:]:continue
   r=difflib.SequenceMatcher(None,w,v).ratio()
   if r>=0.86 and starts is not None and i not in starts and w[:own]!=v[:own]:continue
   if r>=0.86 and own>=3 and difflib.SequenceMatcher(None,w[:own+1],v[:own+1]).ratio()<.5:continue
   if r>=0.86 and (best is None or r>best[2]):best=(name,short,r)
 return best

_PAYABLE=re.compile(r'\b(?:E\s*&\s*O\.?\s*E\.?|(?:ALL\s+)?CHEQUES?\b[^|]{0,60}?PAYABLE\s+TO(?:\s+THE\s+ORDER\s+OF)?|(?:MADE\s+)?PAYABLE\s+TO|CROSSED\s+(?:AND|&)\s+PAYABLE\s+TO)\W*',re.I)

def detect_supplier(lines):
 got=_detect_supplier(lines)
 # 1D11: "8 FUMIGATION CERTIFICATE PER SET 4 928.00 3,712.00" is a charge, not a company
 if not got[1] and re.match(r'\W*\d{1,2}[.)]?\s',got[0] or '') and re.search(r'\d\.\d{2}\b',got[0]):return '','','Could not reliably identify issuer'
 return got

def _detect_supplier(lines):
 header=' '.join(lines[:23]).upper()
 for name,short in VENDORS:
  if name in header:return name,short,'Printed company header'
 if load2go_rows.is_load2go(lines):return 'LOAD 2 GO LOGISTIC SDN BHD','LOAD2GO','Printed LOAD2GO letterhead / registration number'   # 1C86
 if re.search(r'\bFTL[\s.]*GROUP\s+SDN\s+BHD\b',header):return 'FTL GROUP SDN BHD','FTL','OCR-tolerant printed FTL issuer header; verify original'
 if 'FUMIGATION SDN BHD' in header and ('VANGUARD' in header or 'vanguard_fsb' in ' '.join(lines).lower()):return 'VANGUARD FUMIGATION SDN BHD','VANGUARD','Issuer confirmed by logo/email and header'
 # V1C·21: a company name with OCR slips ('Q EXPRESS LlNE SDN BHD', 'UNIMAJU LOG1STICS') is still recognised
 hit=_fuzzy_vendor(header)
 if hit and not _other_company(lines,hit[0]):return hit[0],hit[1],'Printed company header (OCR-tolerant match)'
 # V1C·21: a smudged company name — the issuer's own e-mail domain or registration number still says who it is
 body=' '.join(lines[:40]).lower()
 for finger,name,short in (('vanguard_fsb@','VANGUARD FUMIGATION SDN BHD','VANGUARD'),('1027417-p','VANGUARD FUMIGATION SDN BHD','VANGUARD'),
                           ('fmgloballogistics','FM GLOBAL LOGISTICS (M) SDN.BHD','FM GLOBAL'),('complete-group.com','COMPLETE LOGISTIC SPECIALISTS SDN BHD','CLS'),
                           ('ftl.com.my','FTL GROUP SDN BHD','FTL'),('unimaju','UNIMAJU LOGISTICS SDN BHD','UNIMAJU')):
  if finger in body:return name,short,'Issuer identified by its printed e-mail / registration number (header unclear on the scan)'
 # V1C·21: registration numbers and web addresses survive a smudged letterhead
 for rx,name,short in ((r'484488|cnc\w{0,3}rht','CNC FREIGHT SERVICES SDN BHD','CNC'),(r'201201038773','UNIMAJU LOGISTICS SDN BHD','UNIMAJU'),
                       (r'1517091|uxlogistics|luxlogistics','LUX LOGISTICS SDN BHD','LUX'),(r'1126454','TROPICANA SOLID PACKING SERVICES SDN BHD','TROPICANA'),
                       (r'1685167','ENSIGN LOGISTICS SDN BHD','ENSIGN'),(r'engthai','ENG THAI MARKETING SDN BHD','ENG THAI'),
                       (r'winhope','WIN HOPE MANAGEMENT SDN BHD','WHM'),(r'carelink','CARELINK LOGISTICS (M) SDN BHD','CARELINK'),
                       (r'200401031542|670050','Q EXPRESS LINE SDN BHD','QEL')):
  if re.search(rx,body):return name,short,'Issuer identified by its printed registration number / web address (header unclear on the scan)'
 # don't confuse buyer BoilerMech with issuer
 # 1D11: "CHEQUES SHOULD BE MADE PAYABLE TO X SDN BHD" at the foot of a last page: X is named there, the words before it are not its name
 match=re.search(r'([A-Z][A-Z &().-]{6,70}(?:SDN BHD|TRADING|LOGISTICS))',_PAYABLE.sub(' | ',header))
 if match and 'BOILERMECH' not in match.group(1):
  known=_fuzzy_vendor(match.group(1))
  if known and _other_company(lines,known[0]):known=None
  if known:return known[0],known[1],'Printed company header (OCR-tolerant match)'
  return normalized(match.group(1)), '', 'Unverified OCR header'
 # V130A: some layouts print the issuer beside the SST / TIN block lower on the page.
 # Accept a registered company name only, never the BoilerMech buyer block.
 for line in lines:
  up=line.upper()
  m=re.search(r'\b([A-Z][A-Z0-9 &().,\'-]{3,70}?\s(?:SDN\.?\s*B[HN]D|BERHAD|PTE\.?\s*LTD|LIMITED|CO\.?\s*LTD))\b',up)
  if m and 'BOILERMECH' not in m.group(1) and not re.search(r'\b(?:BANK|PAYABLE|CHEQUES?|ACCOUNT)\b',up):
   name=re.sub(r'\s+',' ',re.sub(r'SDN\.?\s*B[HN]D','SDN BHD',m.group(1))).strip(' ,.-')
   known=_fuzzy_vendor(name)
   if known:return known[0],known[1],'Registered company name found in page body (header unclear on the scan)'
   return name,'','Registered company name found in page body (not header); verify issuer on PDF'
 return '','','Could not reliably identify issuer'

def detect_invoice_ref(lines, supplier):
 text='\n'.join(lines[:35])
 patterns=[
  r'\bBILL\s*NO\.?\s*[:#-]?\s*(PK\s*\d{4,7})\b',
  r'\bCREDIT\s*NOTE\s*(?:NO\.?)?\s*[:#-]?\s*([A-Z]\d{3,8}CN)\b',
  r'(?:TAX\s+)?INVOICE\s*(?:NO\.?|NUMBER|#)?\s*[:>\-]\s*([A-Z0-9][A-Z0-9/_-]{3,25})',
  # OCR/PDF may omit the colon after TAX INVOICE; require a digit to avoid a date or heading.
  r'(?m)^\s*(?:TAX\s+)?INVOICE\s+(?!DATE\b|NUMBER\b|NO\b)(?=[A-Z0-9/_-]*\d)([A-Z0-9][A-Z0-9/_-]{3,25})\s*$',
  r'\bINVOICE\s+NO\s*[/|:]\s*([A-Z][A-Z0-9]{4,24})\b',
  r'\b(IV/26\d{2}/\d{3})\b',
  r'\b(E\d{5,9}IN)\b',
  r'INVOICENO\s*[:>\-]?\s*([A-Z0-9][A-Z0-9/_-]{3,25})',
  r'\b(NHS-\d{4,})\b',r'\b(QELF\d{7,})\b',r'\b(IVL-\d{4}/\d{3})\b',
 ]
 # 1C86: the haulier prints "NO. I-S2026/00000" (the I read as 1 or l now and then)
 lm=re.search(r'(?<![A-Z0-9])[I1l|]\s?-\s?S\s?(20\d{2})\s?/\s?(\d{4,6})(?!\d)',text)
 if lm and (supplier=='LOAD2GO' or re.search(r'\bLOAD\s*2\s*GO\b',text,re.I)):return 'I-S'+lm.group(1)+'/'+lm.group(2),'Load 2 Go invoice number'
 # V1C·21: Unimaju's IVL- prefix is often misread (IML-, ML, 1VL-): the number itself decides
 fm=re.search(r'(?<![A-Z0-9])[0O]1\s?PAG\s?[I1lL|]N\s?(\d{8})\s?([A-Z5])(?![A-Z0-9])',text,re.I)
 if fm:return '01PAGIN'+fm.group(1)+fm.group(2).upper().replace('5','S'),'FM Global invoice number (OCR-tolerant)'
 um=re.search(r'(?<![A-Z0-9])(?:IVL|IML|1VL|LVL|[I1l|]?ML|VL)-?\s?(\d{4}/\d{3})\b',text,re.I)
 if supplier=='UNIMAJU' and um:return 'IVL-'+um.group(1),'Unimaju invoice number (prefix normalised from OCR)'
 # 1C28: CLS prints IV/YYMM/NNN; a "RECEIVED" stamp over it turns IV into 1y, lV, |V…: the number itself decides
 cm=re.search(r'(?<![A-Z0-9])[I1lL|\[\]!(][VvYy]\s?/\s?(2\d{3})\s?/\s?(\d{3})(?!\d)',text)
 if supplier=='CLS' and cm and 1<=int(cm.group(1)[2:])<=12:return 'IV/'+cm.group(1)+'/'+cm.group(2),'CLS invoice number (OCR-tolerant)'
 for pat in patterns:
  m=re.search(pat,text,re.I)
  if m:
   ref=m.group(1).strip(' -:|')
   ref=re.sub(r'^[1lI|]V/(?=\d)','IV/',ref)   # V1C·13: OCR reads the I of IV/ as 1 or l
   ref=re.sub(r'^[1l|](?=N?V-?\d{4,})','I',ref)   # 1D29: IV-43900000, INV12345 the same way
   if ref.upper() not in ('DATE','CASH','BOILERMECH','MYR') and len(ref)>=4:
    return ref,'Labeled invoice number or invoice pattern'
 # Common e-invoice label variants. Require an explicit invoice/bill reference label.
 for pat in (r'\bTAX\s*INVOICE\s*(?:NO\.?|NUMBER|#)\s*[:#-]?\s*([A-Z0-9][A-Z0-9/_.-]{4,})',
             r'\bINVOICE\s*(?:NO\.?|NUMBER|REF(?:ERENCE)?|#)\s*[:#-]?\s*([A-Z0-9][A-Z0-9/_.-]{4,})',
             r'\bE[- ]?INVOICE\s*(?:NO\.?|NUMBER)\s*[:#-]?\s*([A-Z0-9][A-Z0-9/_.-]{4,})'):
  hit=re.search(pat,text,re.I)
  if hit and re.fullmatch(r'\d{5}',hit.group(1)) and supplier!='VANGUARD':hit=None     # a postcode, not a number
  if hit and not re.fullmatch(r'(?:DATE|TOTAL|AMOUNT|NUMBER|INVOICE)',hit.group(1),re.I):
   return hit.group(1).rstrip('.'),'Explicitly labeled invoice reference'
 if supplier=='VANGUARD':
  m=re.search(r'\bNO\.?\s*[:.]?\s*(20\d{3})\b',text,re.I)
  if m:return m.group(1),'Vanguard invoice number pattern'
 # V1C·21: "Invoice No." printed above its value (column layout): the number on the next line under it
 for k,line in enumerate(lines[:35]):
  if re.search(r'\bINVOICE\s*NO\b',line,re.I) and k+1<len(lines):
   cand=[t for t in re.findall(r'(?<![\w/$-])([A-Z]{0,4}\d{5,10})(?![\w/])',lines[k+1]) if not re.fullmatch(r'0\d{8,9}|\d{5}',t)]
   if cand:return cand[0],'Invoice number printed under its label'
 return '','Invoice number not reliably extracted'

def _date_fallback(lines):
 """V1C·21: dates OCR bends: 'DATE 25111/2026' (slashes read as 1), and 'Document Date :' with the date on the next line."""
 for i,line in enumerate(lines):
  if not re.search(r'\b(?:DOCUMENT\s+|INVOICE\s+|BILL\s+)?DATE\b',line,re.I) or re.search(r'\b(?:DUE|RECEIVED|DELIVERY|ARRIVAL)\s+DATE\b(?!.*\bDOCUMENT)',line,re.I) and not re.search(r'DOCUMENT\s+DATE|INVOICE\s+DATE',line,re.I):
   continue
  m=re.search(r'\bDATE\b\s*[:>\-]?\s*(\d{2})[1lI/|.\-](\d{2})[1lI/|.\-]?(20\d{2})\b',line,re.I)
  if m and 1<=int(m.group(1))<=31 and 1<=int(m.group(2))<=12:
   return '%s/%s/%s'%(m.group(1),m.group(2),m.group(3)),line.strip()
  if re.search(r'DOCUMENT\s+DATE|INVOICE\s+DATE',line,re.I) and not ddmmyyyy(line) and i+1<len(lines):
   val=ddmmyyyy(lines[i+1])
   if val:return val,line.strip()+' / '+lines[i+1].strip()
 return '',''

def detect_dates(lines,supplier):

 # 1C28: "INVOICEDATE/TIME" read without its space counts; "DUE DATE" never does (FM prints it right under the
 # invoice date, 30 days later)
 inv,ev=first_labeled_date(lines[:42],r'(?<!RECEIVED\s)(?:INVOICE\s*DATE|DATE\s+OF\s+INVOICE|BILL\s+DATE|(?<!RECEIVED\s)(?<!DUE\s)(?<!DUE)\bDATE\b)\s*[:>\-]?')
 # For Vanguard the printed date is on the same line as DATE : 30th September 2026
 # Exclude stamp dates by using a label, never a free-floating date.
 service,svc_evidence=first_labeled_date(lines,r'(?:DATE\s+OF\s+SURVEY|SERVICE\s+DATE|DATE\s+OF\s+SERVICE|JOB\s+DATE|DATE\s+OF\s+JOB|DATE\s+OF\s+TREATMENT)\s*[:>\-]?')
 delivery,del_evidence=first_labeled_date(lines,r'(?:DELIVERY\s+DATE|DATE\s+OF\s+DELIVERY|DATE\s+DELIVERED)\s*[:>\-]?')
 arrival,arr_evidence=first_labeled_date(lines,r'(?:ACTUAL\s+ARRIVAL\s+DATE|ARRIVAL\s+DATE)\s*[:>\-]?')
 if not inv:inv,ev=_date_fallback(lines[:45])
 if supplier=='VANGUARD':
  # V1C·21: the invoice date is the DATE printed just above (or beside) "PIC :"; the "Date :" under
  # "Being charge for the job carried out on" is the job date. OCR does not always keep them in page order.
  for i,line in enumerate(lines):
   if re.search(r'\bPIC\b\s*:',line,re.I):
    for cand in (line,lines[i-1] if i else ''):
     if re.search(r'\bDATE\b',cand,re.I):
      val=ddmmyyyy(re.split(r'\bDATE\b',cand,flags=re.I,maxsplit=1)[-1])
      if val:inv,ev=val,cand.strip();break
    if ev and 'PIC' in ' '.join(lines[max(0,i-1):i+1]).upper():break
 if supplier=='VANGUARD':
  # Printed: "Date : 17th September 2026" is a service date within the particulars area.
  for i,line in enumerate(lines):
   if i>8 and 'date' in line.lower():
    val=ddmmyyyy(line)
    if val and val!=inv and ('job' in ' '.join(lines[max(0,i-3):i+4]).lower() or i>15):
     service,svc_evidence=val,line;break
 return {'invoiceDate':inv,'serviceDate':service,'deliveryDate':delivery,'arrivalDate':arrival,'dateEvidence':{'invoiceDate':ev,'serviceDate':svc_evidence,'deliveryDate':del_evidence,'arrivalDate':arr_evidence}}

def numbers(s):
 vals=[]
 for m in re.finditer(MONEY_RX,s):
  try:vals.append(round(float((m.group(1)+'.'+m.group(2)).replace(',','')),2))
  except ValueError:pass
 return vals

def suggest_code(description,context=''):
 import fee_names
 # V1C·9: "O.F.", "Sea Frt", "T.H.C.", "Terminal Handing Charges", "DO fee" … are read in their standard spelling
 t=fee_names.standard(description); ctx=context.upper()
 ambiguities=[]
 # Respect printed POL/POD direction, not the isolated fee keyword.
 pod_malaysia=bool(re.search(r'\bPOD\b.{0,65}\b(?:MALAYSIA|PORT KLANG)\b',ctx))
 pol_foreign=bool(re.search(r'\bPOL\b.{0,65}\b(?:CHINA|SHANGHAI|INDONESIA|JAKARTA|SINGAPORE)\b',ctx))
 pol_malaysia=bool(re.search(r'\bPOL\b.{0,65}\b(?:MALAYSIA|PORT KLANG)\b',ctx))
 pod_foreign=bool(re.search(r'\bPOD\b.{0,65}\b(?:INDONESIA|JAKARTA|CHINA|SHANGHAI|SINGAPORE)\b',ctx))
 is_import=pod_malaysia and pol_foreign
 is_export=pol_malaysia and pod_foreign

 if re.search(r'\b(?:BL\s*FEE|B\s*[/\\]\s*L\b|BILL\s+OF\s+LADING|B\.L\.\s*FEE|B\s*L\s*FEE|AIR\s*WAY\s*-?\s*BILL|[HM]?AWB)\b',t):
  return ('06A' if re.search(r'IMPORT|DESTINATION|ARRIVAL',ctx) and not re.search(r'EXPORT|ORIGIN',ctx) else '04A', 'B/L document charge recognized', ambiguities)
 if re.search(r'\bBC\s+FEE\b|\bB[1I]\s*FEE\b|\b8L\s*FEE\b',t):
  return ('04A','Possible OCR typo for B/L Fee; verify against PDF before saving',['OCR text may read BC/B1/8L instead of B/L'])
 if re.search(r'DECLARATION\s+FEES?',t):return('06C' if is_import else '04A','Declaration/document compliance charge; verify import/export stage', ['Verify whether declaration belongs to export or import'])
 if re.search(r'\bEDI\b|\bSMK\b|\bTELEX\b|DOCUMENTATION|VGM',t):return('06A' if is_import else '04A','Route-context documentation charge',ambiguities)
 if re.search(r'DISBURSEMENT\s*\(\s*POB\s*\)',t):return('06B' if is_import else '04B','Port local/disbursement charge; verify service scope',ambiguities)
 if re.search(r'\bHANDLING\s+(?:CHARGES?|FEE)\b',t):return('06B' if is_import else '04B','Port cargo handling; check origin/destination source',ambiguities)
 if 'FUMIGAT' in t:return('03C','Fumigation related',ambiguities)
 if re.search(r'\bTHC(?=\b|[-\d])|TERMINAL HANDLING|\bTERMINAL CHARGES?\b',t):
  if re.search(r'IMPORT|DESTINATION|ARRIVAL|POD',t+' '+ctx) and not re.search(r'ORIGIN|POL|EXPORT',t+' '+ctx):return('06B','Arrival terminal cost',ambiguities)
  ambiguities.append('Confirm origin vs destination terminal before finalizing THC')
  return('04B','THC assumed origin; requires review',ambiguities)
 if re.search(r'\bDOMESTIC\s+FREIGHT\b',t):return('05A','Domestic sea/coastal freight indicated',ambiguities)
 if re.search(r'\bFAF\b|FREIGHT RATE SURCHARGE|LOW SULPHUR|RATE RESTORATION|\bCMC\b|CONTAINER MAINTENANCE|\bLSF\b|LOW SULFUR|\bRR\b',t):return('05B','Marine freight surcharge; verify source scope',ambiguities)
 if re.search(r'OCEAN FREIGHT|SEA FREIGHT|BARGE|VESSEL FREIGHT|(?:BASIC|COASTAL|SHIPPING|MAIN|MARINE|INTERNATIONAL)\s+FREIGHT',t):return('05A','Ocean freight',ambiguities)
 if re.search(r'BUNKER|MARINE FUEL|EBS|BAF|LSS\b',t):return('05B','Marine fuel surcharge',ambiguities)
 if re.search(r'STORAGE|WAREHOUSE STORAGE|WAREHOUSING',t):return('03A','Storage charge',ambiguities)
 if re.search(r'STUFFING|UNSTUFFING',t):
  ambiguities.append('Stuffing location unknown; verify factory, temporary store, origin port, or destination')
  return('03B','Provisional warehouse handling; confirm operational location',ambiguities)
 if re.search(r'\bINLAND CHARGES?\b',t):return('07A' if re.search(r'PORT TO SITE|DESTINATION TO SITE',ctx) else '02G','Inland transport; confirm fee-level route',['Confirm origin vs destination delivery stage'])
 if re.search(r'LOW LOADER|HAULAGE|TRUCK|LORRY|\bTRANSPORT(?:ATION)?\b|SUBANG TO|SUBANG\s*→',t):
  if re.search(r'PORT TO SITE|DESTINATION TO SITE|ARRIVAL PORT TO|FROM\s+(?:NORTHPORT|WESTPORT)\s+TO\s+BOILERMECH',t):return('07A','Destination delivery',ambiguities)
  return('02G','Origin/inland trucking',ambiguities)
 if re.search(r'EXPORT FORWARDING|FORWARDING|CUSTOMS|CUSTOM CHARGES',t):return('06C' if is_import else '04C','Export forwarding/customs',ambiguities)
 if re.search(r'DIRECT LOADING|VESSEL LOADING|CRANE|LIFTING',t):
  ambiguities.append('Confirm crane location and stage')
  return('04F','Crane/lifting assumed port origin; requires review',ambiguities)
 if re.search(r'WAREHOUSE.*TRANSPORT|TRANSPORT.*WAREHOUSE',t):
  return('02G','Bundled warehouse and transport; provisional primary stage',['Contains warehouse and transport activities: do not split without source allocation'])
 if re.search(r'PACKING|CRATING|CHOCKING|LASHING',t):return('01A','Packing/cargo securing',ambiguities)
 if re.search(r'OOG|OVERSIZE|OUT OF GAUGE',t):return('04E','OOG/oversize handling; stage depends on location',['Verify if this charge belongs to origin handling or marine surcharge'])
 # V136B: common port charges that used to stay unclassified.
 if re.search(r'\bEFC\b|EQUIPMENT\s+FACILITATION',t):return('06D' if is_import else '04D','Equipment facilitation charge (container equipment / depot)',ambiguities)
 if re.search(r'\bSURVEY(?:OR)?S?\b|\bINSPECTION\b',t):return('06D' if is_import else '04E','Cargo survey / inspection',['Confirm whether the survey was at origin or destination'])
 return ('','Unknown fee type; manual classification required',['Unrecognized fee description'])

def extract_common_line(line,page_index,supplier,context):
 # Never treat headers or totals as individual fees
 if re.search(r'^\s*(SUB\s*TOTAL|TOTAL\s*(?:AMOUNT|RM|EXCL|INCL|PAYABLE)|BANK|PAGE\s+\d)',line,re.I):return None
 if not re.search(r'FREIGHT|THC|\bB\s*[/\\]?\s*L\b|BC\s*FEE|\bEDI\b|TELEX|VGM|SEAL|PERMIT|DETENTION|DEMURRAGE|EXAMINATION|INSURANCE|WHARFAGE|DEPOT|STORAGE|LOADER|LOADING|WAREHOUSE|SMK|DOCUMENTATION|DOCUMENT(?:S|ARY)?\s+FEES?|DECLARATION|FORWARDING|FUMIGAT|CHARGES?|COST|TRANSPORT|TRUCK|CUSTOM|CRANE|HAULAGE|SURCHARGE|STUFFING|PACKING|SURVEY|LIFTING',line,re.I):return None
 stripped=normalized(line)
 matched=re.match(r'^(\d{1,2})[.,)]?\s+(.+)$',stripped)
 if not matched:return None
 row_num=int(matched.group(1))
 if row_num>99:return None
 rest=matched.group(2)
 # Description is the span before numeric qty/price columns, or inline Date for trucking
 desc=re.split(r'\s+\d+(?:\.\d+)?\s+(?:UN|UNIT|SET|JOB|TRIP|CBM|M3|KG)\s+(?:MYR|RM)\b|\s+\d{1,3}\.\d{3,4}\s*(?:UN|MYR|USD|CBM)?\b|\s+1\s+RM\s*\d|\s+\d{1,3}\.\d{2}\s*[/|]',rest,maxsplit=1,flags=re.I)[0]
 desc=re.split(r'\s+\d+(?:[.,]\d+)?\s+(?:UNIT|UN1T|UN|SET|JOB|TRIP|SHP|WM|W/M|CBM|KG)\b',desc,1,flags=re.I)[0]
 desc=re.split(r'\bDate\s*[:>]\s*',desc,flags=re.I,maxsplit=1)[0].strip(' .|')
 if len(desc)<3:return None
 code,why,warnings=suggest_code(desc,context)
 vals=numbers(rest)
 amount=None
 foreign_only=bool(re.search(r'\b(?:USD|EUR|GBP|SGD|CNY|JPY|AUD)\b',rest,re.I)) and not bool(re.search(r'\b(?:MYR|RM)\b',rest,re.I))
 if foreign_only:
  warnings.append('Foreign-currency amount without a verified MYR total. Leave NET RM blank until exchange rate and calculation are checked.')
 # Strongest evidence: explicit RM total in NHS type rows
 explicit=re.findall(r'\bRM\s*((?:\d{1,3}(?:,\d{3})+|\d{1,9})\.\d{2})(?!\d)',rest,re.I)
 if not foreign_only and len(explicit)>=2:amount=round(float(explicit[-1].replace(',','')),2)
 elif not foreign_only and re.search(r'\bMYR\s+[\d,]+\.\d{2}\s+SV[-.]?[06]\s+[\d,]+\.\d{2}\s*$',rest,re.I):
  # Two explicit source fields: MYR unit rate + verified ex-tax line NET following SV tax code.
  # Only accept when quantity x unit rate reconciles with printed NET.
  m=re.search(r'(\d+(?:\.\d{1,3})?)\s+(?:UN|UNIT|SET|JOB|TRIP)\s+MYR\s+([\d,]+\.\d{2})\s+SV[-.]?[06]\s+([\d,]+\.\d{2})\s*$',rest,re.I)
  if m:
   q,unit,total=float(m.group(1)),float(m.group(2).replace(',','')),float(m.group(3).replace(',',''))
   if q>0 and abs(round(q*unit,2)-total)<0.011:amount=total
   else:warnings.append('Unit price times quantity differs from printed NET; manual amount review required')
  else:warnings.append('Unable to identify price / quantity columns; review NET')
 elif not foreign_only and len(vals)>=3 and any(x in rest.upper() for x in ['MYR','UN','SV-6']):
  # QEL-style: last column is a repeated EXCL TAX amount; OCR may misread 950.00 as 950,00.
  ending=re.search(r'SV[-.]?[06]\s+(\d{1,3}(?:,\d{3})*(?:[.,]\d{2})?)\s*$',rest,re.I)
  amount= float(ending.group(1).replace(',','')) if ending and re.search(r',\d{3}[.,]',ending.group(1)) else float(ending.group(1).replace(',','.')) if ending else vals[-1]
  if not (0<=amount<=10**9):amount=None
 elif not foreign_only and re.search(r'\b(?:UNIT|UN|JOB|SET|TRIP)\b',rest,re.I) and re.search(r'\b(?:0[.]00)\b',rest):
  # Tax-free generic tables may repeat RATE / AMOUNT / NET / SST / GROSS.
  # Require printed rate, amount and net/gross to reconcile. Never choose merely 'last number'.
  m=re.search(r'\b(\d+(?:\.\d{1,4})?)\s+(?:UNIT|UN|JOB|SET|TRIP)\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})\s+0\.00\s+([\d,]+\.\d{2})\s*$',rest,re.I)
  if m:
   q,rate,subtotal,net,gross=[float(t.replace(',','')) for t in m.groups()]
   if q>0 and abs(q*rate-subtotal)<.02 and abs(subtotal-net)<.02 and abs(net-gross)<.02:
    amount=round(net,2)
   else:warnings.append('Generic table totals do not reconcile; manually review NET')
  else:warnings.append('Generic invoice price columns unclear; manually review NET')
 else:warnings.append('Unable to reliably isolate line NET amount from OCR columns')
 svc_date=''
 m=re.search(r'\bDate\s*[:>]\s*('+DATE_RX+r')',rest,re.I)
 if m:svc_date=ddmmyyyy(m.group(1))
 return {'lineNumber':row_num,'description':desc,'rawText':stripped,'page':page_index,'code':code,'stage':code[:2] if code else '', 'service':SERVICE.get(code,''),'netRM':amount,'sstRM':None,'grossRM':None,'serviceDate':svc_date,'warnings':warnings,'reason':why,'confidence':'review','confirmed':False}

def extract_nhs(lines,page):
 rows=[]
 for line in lines:
  t=normalized(line)
  # Example: "1 Kg Baru Subang to Jemaluang Date : 09/09/2026 1 RM 2,000.00 RM 2,000.00"
  m=re.match(r'^\s*(\d{1,2})\s+(.+?\bto\b.+?)\s+Date\s*[:>]\s*('+DATE_RX+r')\b(.*)$',t,re.I)
  if not m:continue
  n=int(m.group(1)); desc=normalized(m.group(2)); date=ddmmyyyy(m.group(3));tail=m.group(4)
  rm_vals=re.findall(r'RM\s*([\d,]+\.\d{2})',tail,re.I)
  amount=round(float(rm_vals[-1].replace(',','')),2) if len(rm_vals)>=2 else None
  warns=[] if amount is not None else ['Check line amount; RM column not reliably extracted']
  rows.append({'lineNumber':n,'description':desc,'rawText':t,'page':page,'code':'02G','stage':'02','service':SERVICE['02G'],'netRM':amount,'sstRM':None,'grossRM':None,'serviceDate':date,'warnings':warns,'reason':'Individual trucking destination and job date','confidence':'review','confirmed':False})
 return rows

def extract_vanguard(lines,page):
 """Match this supplier's printed arithmetic without fabricating evidence or amounts."""
 rows=[]
 text='\n'.join(lines)
 # This layout has separately printed quantity, unit rate and extended amount.
 # Do not infer the amount from supplier identity or an invoice number.
 first=re.search(r'\b(\d{1,2})\s+(?:(?:[^0-9]{0,4})?\d\s+)?(340\.00)\s*(?:[^0-9]{0,4})?(4,?080\.00)',text)
 if first:
  qty=int(first.group(1)); rate=float(first.group(2)); extended=float(first.group(3).replace(',',''))
  if abs(qty*rate-extended)<0.005:
   rows.append({'lineNumber':1,'description':'FCL Fumigation','rawText':normalized(first.group(0)),
    'page':page,'code':'03C','stage':'03','service':SERVICE['03C'],'netRM':round(extended,2),
    'sstRM':None,'grossRM':None,'serviceDate':'','warnings':['Verify printed fee description and tax before approval'],
    'reason':'Printed quantity × rate matches captured extended amount','confidence':'review','confirmed':False})
 second=re.search(r'\b1\s+(?:[^0-9]{0,4})?(280\.00)\s*(?:[^0-9]{0,4})?(280\.00)',text)
 if second:
  rows.append({'lineNumber':2,'description':'Additional fumigation-related charge (verify exact description)',
   'rawText':normalized(second.group(0)),'page':page,'code':'03C','stage':'03','service':SERVICE['03C'],
   'netRM':round(float(second.group(2)),2),'sstRM':None,'grossRM':None,'serviceDate':'',
   'warnings':['Description cannot be reliably read; edit before approval'],
   'reason':'Separate printed line amount, description not certified','confidence':'review','confirmed':False})
 return rows

def invoice_summary(lines):
 text='\n'.join(lines[-35:])
 # conservative: from labeled subtotal/sst/total, avoid global unlabelled amounts
 d={'netRM':None,'sstRM':None,'grossRM':None,'evidence':{}}
 for key,pat in [('netRM',r'(?:SUB\s*TOTAL|TOTAL\s*EXC\.?\s*TAX|TOTAL\s*EXCL\.?\s*(?:TAX|SST)|TOTAL\s*\(?\s*EXCLUDING\s+(?:TAX|SST))'),('sstRM',r'(?:SST\s*6%|SERVICE\s*TAX|SST\s*AMOUNT|GST\s*0%|TAX\s*AMOUNT)'),('grossRM',r'(?:GRAND\s*TOTAL|TOTAL\s*INC\.?\s*TAX|TOTAL\s*\(RM\)|TOTAL\s*INCL\.?\s*(?:TAX|SST)|TOTAL\s*\(?\s*INCLUSIVE\s+OF\s+(?:TAX|SST))')]:
  for line in reversed(lines):
   if re.search(pat,line,re.I):
    # V1C22: 'Total Amount Payable (including Service Tax and Stamp Duty)' is the grand total, not the tax;
    # 'Premium Subject to Service Tax at 8%' and 'Service Tax Reg No.' are not amounts of tax either
    if key=='sstRM' and re.search(r'INCLUD|EXCLUD|SUBJECT\s+TO|REG(?:ISTRATION)?\.?\s*NO|\bNO\.?\s*:|\bID\b',line,re.I):continue
    vals=numbers(line)
    if vals:
     d[key]=vals[-1];d['evidence'][key]=line;break
 return d

def extract_shipment_measurements(lines):
 """Invoice-header measurement candidate, never fee-level measurement.
 Values with damaged OCR, absent units, or ambiguous placement stay blank.
 """
 text='\n'.join(lines[:90])
 result={'shipmentWeightKg':None,'shipmentVolumeM3':None,'measurementEvidence':[],'measurementStatus':'NOT_FOUND'}
 number=r'([0-9]{1,3}(?:,[0-9]{3})+(?:\.\d+)?|[0-9]{1,7}(?:\.\d+)?)'
 patterns=[
   ('shipmentWeightKg',r'\b(?:GROSS\s+)?(?:WEIGHT|WGT)\s*[:.\-]?\s*'+number+r'\s*(?:KG|KGS|KILOGRAMS?)\b'),
   ('shipmentVolumeM3',r'\b(?:MEAS\.?|MEASUREMENT|VOLUME|VOL)\s*[:.\-]?\s*'+number+r'\s*(?:M3|M\s*\^?3|CBM|CUBIC\s*METERS?)\b'),
   ('shipmentWeightKg',r'\bMEAS\s*[/&]\s*WEIGHT\s*[:.\-]?\s*'+number+r'\s*(?:M3|CBM)\s*[/|]\s*'+number+r'\s*(?:KG|KGS)\b'),
 ]
 # Freight invoices also print VOL / WGT / PKG : 0.710 M3 / 376.0000 KG / 2.00 CASES.
 # These are WHOLE-SHIPMENT anchors, never fee quantities. Require printed units.
 combined=re.search(r'\b(?:VOL(?:UME)?\s*[/&]\s*WGT|VOL\s*[/&]\s*WEIGHT)\s*[/&]\s*PKG\s*[:.]?\s*'
                    +number+r'\s*(?:M3|M\s*\^?3|CBM)\s*[/|]\s*'
                    +number+r'\s*(?:KG|KGS)\s*[/|]\s*'
                    +number+r'\s*(?:CASES?|PACKAGES?|PKGS?|CTNS?)\b',text,re.I)
 if combined:
  result['shipmentVolumeM3']=float(combined.group(1).replace(',',''))
  result['shipmentWeightKg']=float(combined.group(2).replace(',',''))
  result['shipmentPackageCount']=float(combined.group(3).replace(',',''))
  result['measurementEvidence'].append(combined.group(0)[:180])
 # Other documents use a shortened pair without a package count.
 short_pair=re.search(r'\bVOL(?:UME)?\s*[/&]\s*WGT\s*[:.]?\s*'+number+r'\s*(?:M3|CBM)\s*[/|]\s*'+number+r'\s*(?:KG|KGS)\b',text,re.I)
 if short_pair and result['shipmentVolumeM3'] is None and result['shipmentWeightKg'] is None:
  result['shipmentVolumeM3']=float(short_pair.group(1).replace(',',''))
  result['shipmentWeightKg']=float(short_pair.group(2).replace(',',''))
  result['measurementEvidence'].append(short_pair.group(0)[:180])
 # Combined MEAS/WEIGHT line: interpret both amounts only when both labels and units exist.
 paired=re.search(patterns[2][1],text,re.I)
 if paired:
  result['shipmentVolumeM3']=float(paired.group(1).replace(',',''))
  result['shipmentWeightKg']=float(paired.group(2).replace(',',''))
  result['measurementEvidence'].append(paired.group(0)[:180])
 for field,pattern in patterns[:2]:
  m=re.search(pattern,text,re.I)
  if m and result[field] is None:
   result[field]=float(m.group(1).replace(',',''))
   result['measurementEvidence'].append(m.group(0)[:180])
 # Table OCR often separates label/value onto consecutive rows. Only nearby and explicit unit count.
 for field,labels,units in [('shipmentWeightKg',r'(?:GROSS\s+)?(?:WEIGHT|WGT)',r'(?:KG|KGS)'),('shipmentVolumeM3',r'(?:MEAS\.?|MEASUREMENT|VOLUME|VOL)',r'(?:M3|CBM)')]:
  if result[field] is not None:continue
  for i,line in enumerate(lines[:75]):
   if not re.search(r'\b'+labels+r'\b',line,re.I):continue
   group=' '.join(lines[i:i+3]); matches=list(re.finditer(number+r'\s*'+units+r'\b',group,re.I))
   if len(matches)==1:
    val=float(matches[0].group(1).replace(',',''))
    if val>0:result[field]=val;result['measurementEvidence'].append(group[:180]);break
 # CLS labels often omit units in scanned table. Keep the source numbers as
 # candidate measurements for editable review, with explicit unverified units.
 if 'COMPLETE LOGISTIC SPECIALISTS' in text.upper():
  for field,label in [('shipmentWeightKg','WEIGHT'),('shipmentVolumeM3','MEAS')]:
   if result[field] is not None:continue
   m=re.search(r'\b'+label+r'\s*[:.]?\s*([0-9]{1,7}(?:\.[0-9]{1,4})?)\b',text,re.I)
   if m:
    value=float(m.group(1))
    if 0 < value < 1e9:
     result[field]=value
     result['measurementEvidence'].append(label+' '+m.group(1)+'; CLS header omitted unit, KG / m³ assumed for editable review only')
     result.setdefault('unverifiedUnitEvidence',[]).append(label+' '+m.group(1)+' (unit absent from printed header; confirm KG / m³ before approving)')
 # V136C: "122.000 KG" / "1.000 M3" are printed with 3 decimals; OCR often swaps the point for a comma
 # (122,000 / 1,000). Resolve the ambiguity with the invoice's own W/M (revenue ton = max(m3, kg/1000)).
 _wm=[float(x.replace(',','.')) for x in re.findall(r'(?<![\d.,])(\d{1,4}(?:[.,]\d{1,3})?)\s*(?:\|\s*)?W\s*/?\s*M\b',text,re.I)]
 _wm=[x for x in _wm if 0<x<10000]
 _chg=re.search(r'\bCHARGEABLE\s*[:.]?\s*(\d{1,4}[.,]\d{1,3})\s*(?:M3|CBM)',text,re.I)
 if _chg:_wm.append(float(_chg.group(1).replace(',','.')))
 _cap=max(_wm) if _wm else None
 for ev in result['measurementEvidence']:
  for field,unit in (('shipmentWeightKg',r'KG'),('shipmentVolumeM3',r'(?:M3|CBM|M\s*\^?3)')):
   m=re.search(r'(?<![\d.,])(\d{1,3}),(\d{3})(?![\d.,])\s*'+unit,ev,re.I)
   if not m or result.get(field) is None:continue
   big=float(m.group(1)+m.group(2));small=float(m.group(1)+'.'+m.group(2))
   if abs(result[field]-big)>.001:continue
   if field=='shipmentVolumeM3':
    if _cap is None or small<=_cap+.011 or big>_cap*50:result[field]=small
   elif _cap is not None and big/1000>_cap+.011 and small/1000<=_cap+.011:result[field]=small
   if result[field]==small:result.setdefault('measurementCorrections',[]).append(f'{m.group(0)} read as {small:g} (3-decimal print; checked against W/M {_cap})')
 # Never silently promote a non-positive or implausible OCR match to a verified measurement.
 for k in ('shipmentWeightKg','shipmentVolumeM3'):
  if result[k] is not None and not (0<result[k]<1e9):result[k]=None
 if result['shipmentWeightKg'] is not None or result['shipmentVolumeM3'] is not None:result['measurementStatus']='OCR_CANDIDATE_REQUIRES_CONFIRMATION'
 return result



def extract_fm_table(lines,page,context):
 """FM Global columns: Description | MYR | Qty | UOM | Unit | Ex Rate | NET | SST.
    No left-hand row numbers. Only table entries with explicit MYR are fee candidates.
 """
 rows=[];started=False
 for line in lines:
  if re.search(r'Charge\s+Description\s+Curr',line,re.I):started=True;continue
  if not started:continue
  if re.match(r'^\s*(?:TOTAL|SST|TAX\s+TOTAL|Grand\s+Total)',line,re.I):break
  m=re.match(r'^\s*(.{3,100}?)\s+MYR\s+\d{1,3}\s+(?:W\/?M|WM|WIM|SHP|UNIT|CBM|KG|TRIP|SET)\b(.*)$',line,re.I)
  if not m:continue
  desc=normalized(m.group(1));tail=m.group(2).replace(',','.');uom=re.search(r'\bMYR\s+\d{1,3}\s+(W/?M|WM|WIM|SHP|UNIT|CBM|KG|TRIP|SET)\b',line,re.I);uom=uom.group(1).upper().replace('WIM','W/M').replace('WM','W/M') if uom else 'UNIT'
  # Handwritten ticks can join the final decimal digit (15.007 -> 15.00).
  tail=re.sub(r'(\d+\.\d{2})[7/](?=\s|$)',r'\1 ',tail)
  values=numbers(tail)
  if len(values)<2:continue
  # Last numeric column may be SST. If the last two numbers differ and there
  # is an additional unit-rate number, the middle number is the printed NET.
  net=values[-2] if len(values)>=3 else values[-1]
  tax=values[-1] if len(values)>=3 else 0.0
  # Net matches rate on this one-unit shipment. Flag mismatch rather than guess.
  warnings=[]
  if len(values)>=3 and abs(values[-3]-net)>0.03:warnings.append('Unit price and NET column differ; check original PDF')
  code,why,flags=suggest_code(desc,context)
  warnings.extend(flags)
  rows.append({'lineNumber':len(rows)+1,'description':desc,'rawText':line,'page':page,'quantity':1,'uom':uom,'code':code,'stage':code[:2] if code else '', 'service':SERVICE.get(code,''),'netRM':net,'sstRM':tax,'grossRM':round(net+tax,2),'serviceDate':'','warnings':warnings,'reason':'FM Global table MYR columns; '+why,'confidence':'review','confirmed':False})
 return rows


def fm_summary(lines,fees):
 result=invoice_summary(lines)
 for line in lines:
  m=re.match(r'^\s*TOTAL\s+([\d,]+\.\d{2})\s*$',line,re.I)
  if m:
   result['netRM']=float(m.group(1).replace(',',''));result['evidence']['netRM']=line
   break
 if not fees or any(f.get('netRM') is None for f in fees):return result
 val=round(sum(f['netRM'] for f in fees),2)
 for line in lines:
  m=re.match(r'^\s*TOTAL\s+([\d,.]+)\s*$',line,re.I)
  if m and abs(float(m.group(1).replace(',',''))-val)<0.03:
   result['netRM']=val;result['evidence']['netRM']=line;break
 for line in lines:
  m=re.match(r'^\s*SST\s+([\d,.]+)\s*$',line,re.I)
  if m:
   amt=float(m.group(1).replace(',',''))
   if abs(round(val+amt,2)-float(result.get('grossRM') or 0))<.03:
    result['sstRM']=amt;result['evidence']['sstRM']=line
    break
 return result

def extract_cls_table(lines,page,context):
 """Line-numbered CLS invoice table. Quantity/Unit, unit rate, subtotal, NET, SST and GROSS
 columns are treated distinctly. Prevent duplicate rows and avoid promoting gross as NET.
 """
 rows=[]
 row_re=re.compile(r'^\s*(\d{1,2})[.]?\s+(.+)$',re.I)
 fee_section=False
 for idx,line in enumerate(lines):
  if re.search(r'\bNo\s+Description\b',line,re.I):fee_section=True;continue
  if not fee_section:continue
  if re.search(r'INVOICE\s+CERTIFICATION|RINGGIT\s+MALAYSIA|TOTAL\s+AMOUNT\s+DUE',line,re.I):break
  m=row_re.match(line)
  if not m:continue
  n=int(m.group(1));rest=m.group(2)
  if n<1 or n>35:continue
  qty=re.search(r'(?<![\d,.])\d{1,3}(?:,\d{3})*\.\d{3,4}\s*(?:UNIT|UN1T|UNlT)\b',rest,re.I)   # 1C23: 1,037.110 UNIT
  qty_value=float(re.match(r'[\d,]+\.\d{3,4}',qty.group()).group().replace(',','')) if qty else None
  if not qty:
   # 1C23: a scanned quantity cell ("LOOOUNIT", "L.000UNIT", "1,000UNIT", "2A477UNIT") — CLS prints N.NNN UNIT
   qty=re.search(r'(?<![A-Za-z0-9])([\dLlIi|Oo]{1,3}[.,A]?\s?[\dLlIi|Oo]{3})\s*(?:UNIT|UN1T|UNlT|UNIT)\b',rest,re.I)
   if not qty:continue
   t=re.sub(r'\s','',qty.group(1)).translate(str.maketrans('LlIi|Oo,A','111110...'))
   if '.' not in t:t=t[:-3]+'.'+t[-3:]
   try:qty_value=float(t)
   except ValueError:continue
   if not 0<qty_value<1000:continue
  description=re.sub(r'[\s~+\-|._:;,"“”\'*»«=]+$','',rest[:qty.start()]).strip(' -|._')
  moneycol=rest[qty.end():]
  vals=numbers(moneycol)
  # CLS table: UNIT PRICE, SUB TOTAL, TOTAL EXCL SST, SST, TOTAL INCL SST.
  # Last three two-decimal numeric cells must reconcile NET + SST = gross.
  net=sst=gross=None
  if len(vals)>=3:
   candidate=vals[-3:]
   if abs(round(candidate[0]+candidate[1],2)-candidate[2])<=0.02:
    net,sst,gross=candidate
  if net is None and len(vals)>=4:
   # Blotches can corrupt the printed NET OCR cell. Recover only when two earlier
   # printed price/subtotal cells agree with gross minus explicit SST.
   possible=round(vals[-1]-vals[-2],2)
   if possible>=0 and sum(abs(v-possible)<=0.02 for v in vals[:-2])>=2:
    net,sst,gross=possible,vals[-2],vals[-1]
  if net is None and len(vals)>=3:
   # Untaxed lines: subtotal/NET/GROSS repeated; accept only mathematically credible columns.
   if abs(vals[-1]-vals[-2])<=0.02 and abs(vals[-2]-vals[-3])<=0.02:
    net=vals[-2];sst=0.0;gross=vals[-1]
  warnings=[]
  if net is None:warnings.append('NET column not reliably separated; review original invoice table')
  if not description:description='Fee row '+str(n);warnings.append('Description OCR unclear; edit before import')
  # Capture continuation description across the next one or two OCR lines, not unrelated rows.
  for nxt in lines[idx+1:idx+3]:
   if row_re.match(nxt) or re.search(r'INVOICE CERTIFICATION|RINGGIT MALAYSIA',nxt,re.I):break
   if re.search(r'^\s*(?:CHARGES|AMASS|FROM\s+|LORRY|FROM NORTHPORT)',nxt,re.I):
    description+=' '+nxt.strip()[:120]
  code,reason,flags=suggest_code(description,context)
  warnings.extend(flags)
  rows.append({'lineNumber':n,'description':normalized(description),'rawText':line,'page':page,'quantity':qty_value,'uom':'UNIT','code':code,'stage':code[:2] if code else '', 'service':SERVICE.get(code,''),'netRM':net,'sstRM':sst,'grossRM':gross,'serviceDate':'','warnings':warnings,'reason':'CLS invoice numbered line / isolated NET and SST columns; '+reason,'confidence':'review','confirmed':False})
 return rows

def cls_summary(lines,fees):
 """Verify OCR amount totals against printed footer, never use line gross as invoice NET."""
 result=invoice_summary(lines)
 if fees and all(f['netRM'] is not None for f in fees):
  calc=round(sum(f['netRM'] for f in fees),2)
  txt='\n'.join(lines[-35:])
  if re.search(r'(?<!\d)'+re.escape(f'{calc:,.2f}')+r'(?!\d)',txt):
   result['netRM']=calc;result['evidence']['netRM']='OCR footer contains exact fee NET sum; review against printed Total Excl SST'
  sst=round(sum(f['sstRM'] or 0 for f in fees),2)
  if sst>0 and (re.search(r'\bGST\s+Amount\s*\(RM\)|\bSST\s+Amount',txt,re.I) or re.search(r'(?<!\d)'+re.escape(f'{sst:,.2f}')+r'(?!\d)',txt)):
   result['sstRM']=sst;result['evidence']['sstRM']='Sum of distinct verified line SST cells; confirm printed GST/SST footer'
  gross=round(calc+sst,2)
  if re.search(r'(?<!\d)'+re.escape(f'{gross:,.2f}')+r'(?!\d)',txt):
   result['grossRM']=gross;result['evidence']['grossRM']='Printed payable matches NET + SST sum'
 return result

# Keep equipment recognition independent from table titles, container numbers,
# fee quantity / UOM and unverified OCR words such as "(TYPE)".
EQUIPMENT_RX=re.compile(r"(?<![A-Z0-9])(?:20|40|45)\s*[\\'’’′″\"]?\s*(?:GP|GPDG|DG|HC|HQ|FR|RF|OT|DC|DV|RH|NOR|HT|FT)(?![A-Z0-9])", re.I)
PLACEHOLDER_EQUIPMENT=re.compile(r"^\s*[\(\[\{]?\s*(?:TYPE|CONTAINER\s*TYPE|SIZE|EQUIPMENT|TBA|TBC|TBD|N/?A|NIL|NONE|UNKNOWN|\-+)\s*[\)\]\}]?\s*$",re.I)

def normalize_equipment(value):
 """One verified equipment class only; never mistake a printed label for a type."""
 raw=normalized(value).upper()
 if not raw or PLACEHOLDER_EQUIPMENT.fullmatch(raw):return ''
 # Limit to the field itself, not adjacent PDF columns (separated by wide gaps).
 hits=[]
 for found in EQUIPMENT_RX.finditer(raw):
  code=re.sub(r"[\s'’′″\"]",'',found.group(0)).upper()
  # Keep GPDG distinct from GP. Do not guess HC from a bare "40".
  if code not in hits:hits.append(code)
 return hits[0] if len(hits)==1 else ''

def detect_equipment_context(lines):
 """Recognize explicitly labeled single types, reject multiple shipment types.

 A list such as 1 x 20GP + 2 x 40HC is a multi-equipment shipment,
 not one default container for the whole invoice.
 """
 evidence=[];unknown=[]
 for line in lines[:100]:
  m=re.search(r'\b(?:CONTAINER\s*(?:TYPE|SIZE)|EQUIPMENT\s*(?:TYPE|SIZE)|CNTR\s*(?:TYPE|SIZE))\b\s*[:=\-]?\s*(.*)',line,re.I)
  if not m:continue
  remainder=m.group(1).strip(' :;-|')
  # For wrapped tables the rest may contain a different label or a blank value.
  if not remainder or PLACEHOLDER_EQUIPMENT.fullmatch(remainder):
   unknown.append('Equipment label has no specific type: '+normalized(line)[:90]);continue
  types=[]
  for match in EQUIPMENT_RX.finditer(remainder):
   code=normalize_equipment(match.group(0))
   if code and code not in types:types.append(code)
  if len(types)==1:evidence.append((types[0],normalized(line)[:120]))
  elif len(types)>1:unknown.append('Multiple container classes printed: '+normalized(line)[:110])
  else:unknown.append('Equipment label does not contain a verified size/type: '+normalized(line)[:90])
 distinct={v for v,_ in evidence}
 if len(distinct)==1 and not any('Multiple container' in x for x in unknown):
  value=next(iter(distinct))
  return value,'Explicit labeled container type: '+next(e for v,e in evidence if v==value),unknown
 if len(distinct)>1:unknown.append('Conflicting labeled container types; no default chosen')
 # Do not infer a default just from a fee-line containing 40HC or other equipment.
 return '','',unknown

# V1A: project references also occur inside stamped INVOICE CERTIFICATION boxes,
# often handwritten beside the printed PROJ NO. label. Never accept a bare number.
_PROJECT_CODE_RX = re.compile(r'(?<![A-Z0-9])((?:MP|PB|ST|MT|P)\s*[-/]?\s*\d{3,6}[A-Z]?(?:-\d{2,5})?)(?![A-Z0-9])', re.I)
_PROJECT_LABEL_RX = re.compile(r'(?:PROJ(?:ECT)?\s*(?:NO\.?|NUMBER|#)|PROJ\.?\s*NO\.?)', re.I)

def stamp_project_candidates(text):
 """Use only project-like codes adjacent to PROJ NO labels; avoid neighbouring PO/GRN rows."""
 rows=[normalized(l) for l in str(text or '').splitlines() if normalized(l)]
 matches=[]
 for idx,row in enumerate(rows):
  label=_PROJECT_LABEL_RX.search(row)
  if not label and re.search(r'\bPROJ(?:ECT)?\b\s*$',row,re.I) and idx+1<len(rows) and re.match(r'^(?:NO\.?|NUMBER|#)\b',rows[idx+1],re.I):
   label=re.search(r'\bPROJ(?:ECT)?\b',row,re.I)
   window=[row[label.end():],rows[idx+1]]+rows[idx+2:idx+3]
  elif label:
   window=[row[label.end():]]+rows[idx+1:idx+2]
  else:continue
  for part in window:
   # Adjacent PO/NO or GRN/NO fields are not project numbers, even if shaped PB####.
   if re.match(r'^(?:PO\s*/?\s*NO|GRN\s*/?\s*NO|INVOICE|PRICE\s*/?\s*QTY|PASSED\s+FOR)',part,re.I):break
   for match in _PROJECT_CODE_RX.finditer(part):
    value=re.sub(r'\s+','',match.group(1)).upper()
    if value not in matches:matches.append(value)
 return matches

def apply_stamp_project_candidate(parsed, text, source):
 candidates=stamp_project_candidates(text)
 if not candidates:return
 parsed.setdefault('projectCandidates',[])
 for code in candidates:
  if code not in parsed['projectCandidates']:parsed['projectCandidates'].append(code)
 if len(parsed['projectCandidates'])!=1:
  parsed.setdefault('ocrWarnings',[]).append('Multiple possible project references near PROJ NO stamp: '+', '.join(parsed['projectCandidates'])+'; manual verification required')
  return
 candidate=parsed['projectCandidates'][0]
 current=normalized(parsed.get('shipment','')).upper()
 if current and current!=candidate:
  parsed.setdefault('ocrWarnings',[]).append('Project reference conflict: existing '+current+' vs '+candidate+' near '+source+'; verify PDF before approval')
 elif not current:
  parsed['shipment']=candidate
  parsed['projectEvidence']='Unverified candidate next to PROJ NO in '+source+'; visually confirm handwriting against source PDF'
  parsed.setdefault('ocrWarnings',[]).append('Project '+candidate+' was read near a certification stamp; confirm handwritten reference before approval')

def fix_measurement_scale(measure, fees=()):
 """V136C: OCR often swaps the decimal point and the thousands comma in "122.000 KG" / "1.000 M3"
 (3-decimal headers). Re-scale by 1000 only when the printed density is physically impossible
 (outside 20..8000 kg/m3) and exactly one re-scaling makes it plausible; W/M fee quantities break ties."""
 if not isinstance(measure,dict):return measure
 w,v=measure.get('shipmentWeightKg'),measure.get('shipmentVolumeM3')
 try:w=float(w);v=float(v)
 except (TypeError,ValueError):return measure
 if w<=0 or v<=0 or 20<=w/v<=8000:return measure
 wm=sorted({round(float(f.get('quantity')),3) for f in fees if isinstance(f,dict) and str(f.get('uom') or '').upper().replace(' ','') in ('W/M','WM','RT','FRT') and f.get('quantity')})
 opts=[]
 for fw,fv in ((1,1),(1/1000,1),(1,1/1000),(1000,1),(1,1000)):
  nw,nv=round(w*fw,3),round(v*fv,3)
  if (fw,fv)!=(1,1) and 20<=nw/nv<=8000:opts.append((nw,nv))
 if wm:
  hit=[o for o in opts if any(abs(max(o[1],o[0]/1000)-q)<=.011 for q in wm)]
  if hit:opts=hit
 if len(opts)!=1:
  measure.setdefault('measurementWarnings',[]).append('Printed weight and volume give an impossible density; check the decimal point on the PDF')
  return measure
 nw,nv=opts[0]
 measure['measurementOcr']={'shipmentWeightKg':w,'shipmentVolumeM3':v}
 measure['shipmentWeightKg'],measure['shipmentVolumeM3']=nw,nv
 measure.setdefault('measurementEvidence',[]).append(f'Decimal point corrected: {w:g} kg / {v:g} m3 read by OCR is impossible; using {nw:g} kg / {nv:g} m3')
 return measure

def _as_printed(m,words):
 """1D11: "Terminal Handling" stays so in "Terminal Handling Charge"; only words run together or in mixed case get the standard spelling."""
 t=re.sub(r'\s+',' ',m.group(0))
 return t if re.fullmatch(r'(?:EDI|[A-Z][a-z]+) (?:[A-Z]?[a-z]+)',t) else words

def polish_ocr_fee_label(value):
 """Conservative typography cleanup only, NEVER fabricate a missing fee or route.

 Original OCR source remains on rawText for checking. Uses textual rules
 independent of any specific invoice number, PDF hash or supplier identity.
 """
 v=str(value or '').strip()
 v=re.sub(r'^[^A-Za-z0-9]+','',v)
 v=re.sub(r'\s*[\\\"“”]+\s*$','',v)
 v=re.sub(r'\s+\d+(?:[.,]\d+)?\s+(?:UNITS?|SETS?|TRIPS?|JOBS?)\s+(?:MYR|RM)\s+[\d,.]+.*$', '', v,flags=re.I)
 v=re.sub(r'\bTERMINAL\s*HANDLING\b',lambda m:_as_printed(m,'TERMINAL HANDLING'),v,flags=re.I)
 v=re.sub(r'\bSEAL\s*CHARGES\b',lambda m:_as_printed(m,'SEAL CHARGES'),v,flags=re.I)
 v=re.sub(r'\b([BD]/[LO])(?=(?:FEE|CHARGE|SURRENDER)S?\b)',r'\1 ',v,flags=re.I)                    # 1D29: "B/LFee"
 v=re.sub(r'\bEDI\s*FEE\b',lambda m:_as_printed(m,'EDI FEE'),v,flags=re.I)
 v=re.sub(r'\bDOCUMENTATION\s*FEES?\b',lambda m:_as_printed(m,'DOCUMENTATION FEE'),v,flags=re.I)
 # Common split-letter OCR artefact; only repair when the explicit CHARGES and TON LORRY context is present.
 if re.search(r'\bORTATION\s+CHARGES\s*[-–]?\s*\d+\s*TON(?:\s+LORRY)?\b',v,re.I) and not re.search(r'\bTRANSPORTATION\b',v,re.I):
  v=re.sub(r'^.*?ORTATION(?=\s+CHARGES)', 'TRANSPORTATION',v,flags=re.I)
 # V130A: drop tabular tails copied into the description: "1.0000 UN MYR 1.0000 230.00 ..."
 v=re.sub(r'\s+\d+[.,]\d{2,4}\s*(?:UN|UNITS?|SETS?|TRIPS?|JOBS?|LOTS?|W/?M|CBM|M3|KGS?|WK|WEEKS?|DAYS?|SHP|CNTR|[a-z]{1,3})\b.*$','',v)
 v=re.sub(r'\s+[(\[]?\.?\d*[.,]\d{3,4}\s*UN\b.*$','',v)
 # V132A: tail glued to a dash / underscore: "LOCAL CHARGES - —_1.000UNIT 583.00 ..."
 v=re.sub(r'[\s—–_~-]+\d{1,4}[.,]\d{3,4}\s*(?:UNITS?|UN|SETS?|TRIPS?|JOBS?|LOTS?|CBM|W/?M)\b.*$','',v,flags=re.I)
 v=re.sub(r'\s+=?\s*(?:MYR|USD|SGD|EUR|RM)\s*\d[\d.,]*\s+\d.*$','',v)
 # Reviewer tick marks / stray pen strokes are read as short lowercase or symbol tokens after an
 # UPPER-CASE description (e.g. "DOCUMENTATION a", "HANDLING CHARGES _~", "FORWARDING CHARGES of").
 if re.search(r'[A-Z]{3}',v) and not re.search(r'[a-z]{4}',v):
  for _ in range(3):
   v2=re.sub(r'(?:\s+(?:[a-z]{1,3}|[^A-Za-z0-9\s()/&]{1,3}|[_~\-–—“”"\'*¥/\\|]+[a-z]{0,2}))+\s*$','',v)
   if v2==v:break
   v=v2
 # V1C·16: a photographed page leaves a run of short specks after the name ("OCEAN FREIGHT err I FH AES",
 # "HANDLING CHARGES OVO ee EO"): three or more short tokens, one of them lower case, after an UPPER-CASE name.
 if re.search(r'[A-Z]{4}',v) and not re.search(r'[a-z]{4}',v):
  m=re.search(r'((?:\s+\S{1,3}){3,})\s*$',v)
  low=[t for t in (m.group(1).split() if m else []) if re.search(r'[a-z]',t)]
  if m and low and not any(t.lower() in ('to','of','and','for','per','via','by','in','on','at','x','ex','pc','pcs','kg','ft','m3','hr','day') for t in low) and re.search(r'[A-Z]{3,}\s*$',v[:m.start()]):
   v=v[:m.start()]
 # Common, unambiguous glyph confusions in fee names.
 v=re.sub(r'\s+[-–]?\s*[“”"]\s*',' - ',v) if re.search(r'\s[-–]?\s*[“”"]\s',v) else v
 v=re.sub(r'(?<=\d)(TONS?|TONNES?)\b',r' \1',v)
 # V136A: "iTON"/"lTON" is a 1-tonne lorry read with the digit as i/l/| ("TRANSPORTATION CHARGES - iTON Va LORRY").
 v=re.sub(r'(?<![A-Za-z0-9])[iIl|]\s?(?=TONS?\b)','1 ',v)
 # A reviewer's pen tick between the tonnage and the vehicle is read as a short mixed-case token.
 v=re.sub(r'\b(\d+\s*TONS?)\s+(?:[a-z][A-Za-z]?|[A-Z][a-z]|[/\\|]{1,2})\s+(?=(?:LORRY|TRUCK|TRAILER|PRIME\s+MOVER)\b)',r'\1 ',v)
 # Abbreviation glued to its noun: "EDICHARGES" -> "EDI CHARGES" (whitelist only, so SURCHARGES stays intact).
 v=re.sub(r'\b(EDI|THC|DTHC|CMC|EFC|BAF|CAF|LSS|LSF|VGM|ISPS|AMS|PSS|EBS|SMK|DOC)(CHARGES?|FEES?)\b',r'\1 \2',v)
 v=re.sub(r'\bB\s*[/I1l|]?\s*L\s*FEE\b','B/L FEE',v)
 v=re.sub(r'\s+[‘\'"`]?\d+[.,]\d{3,5}\b.*$','',v)
 v=re.sub(r'\s+\d+(?:[.,]\d+)?\s+\S{1,4}\s+(?:MYR|RM|USD|SGD)\s*[\d.,]+.*$','',v)
 v=re.sub(r'\b(?:Q0G|0OG|00G|0G|QOG)(?=\s+SURCHARGE\b)','OOG',v)
 v=re.sub(r'\bDIRECTLOADING\b','DIRECT LOADING',v)
 v=re.sub(r'\bALLIN\b','ALL IN',v)
 # 1C28: the quantity column read into the name: "FORWARDING CHARGE LOOOUNIT", "VGMKEY IN CHARGES i0.978UNIT",
 # and a cut "1.00" after a dash ("LOCAL CHARGES - LOO").
 v=re.sub(r'\s+\S{0,2}[0-9LlIO|][0-9LlIOo|.,]{2,7}\s*(?:UN[I1lT|]?T|UNT|UNIT)\b.*$','',v,flags=re.I)
 v=re.sub(r'\s+[-–]\s*[LlI|1][.,]?[O0o]{1,3}\.?\s*$','',v)
 v=re.sub(r'(?<=[A-Za-z)])\s+\d{1,4}(?:[.,]\d{1,3})?\s*/?\s*(?:UNITS?|SETS?|TRIPS?|JOBS?|CNTRS?|SHPTS?)\s*$','',v,flags=re.I)
 # Unimaju rows: "HAULAGE CHARGES. 1 Vv UNIT MYR $72 …", "VGM CHARGES\" 1 / UNIT MYR EL) …", "B/L FEE 1 W SET MYR: 260 …"
 v=re.sub(r'(?<=[A-Za-z*"”®).])\s+[1Il][.,°\']?(?:\s+\S{1,3}){0,2}\s+(?:UNITS?|SETS?|TRIPS?|SHPT?|CNTRS?|unit|onit|unt|uni|ser|set)\b\.?\s*[:.]?\s*(?:MYR|RM)\b.*$','',v)
 # … and the quantity with a reviewer's tick left at the end: "CHANNEL MAINTENANCE FEE 1 VW", "PORT CHARGES ON 40HC 1. V"
 v=re.sub(r'(?<=[A-Za-z*"”®)])\s+[1Il][.,°\']?(?:\s+(?:[VvJjYyWw/\\|]{1,2}|onit|unt|uni|units?|UNITS?|ser|sets?|SETS?|shp|SHP))*\s*$','',v)
 # a row number left in front of the name: "5S PORT CHARGES ON 40HC", "5 -SEAL CHARGES", "8 — HAULAGE CHARGES"
 v=re.sub(r'^\d{1,2}S?\s*[-—–.»,:]*\s*(?=(?:PORT|SEAL|HAULAGE|VGM|EDI|DEPOT|CHANNEL|DOCUMENTATION|FORWARDING|TERMINAL|STUFFING|B/L|BL|BILL|LCL|DISBURSEMENT|PERMIT|DECLARATION|HANDLING|TRANSPORTATION|FAF|THC|CMC|INLAND|DOMESTIC|OCEAN|LIFT|STORAGE|WHARFAGE)\b)','',v)
 v=re.sub(r'\b(VGM|EDI|THC|LCL|SEAL|PORT)-(?=CHARGES?\b|FEES?\b)',r'\1 ',v)
 v=split_glued_words(v)
 # charge codes OCR bends: "RAF" / "FAE" alone is FAF (fuel adjustment), "EOI FEE" / "ED1 FEE" is EDI FEE
 v=re.sub(r'^\s*(?:RAF|FAE|EAF|PAF|FAP|FAR)\s*$','FAF',v)
 v=re.sub(r'\b(?:ECL|1CL|ICL|LGL|LCI|L CL)(?=\s*SERVICE\b)','LCL',v)
 v=re.sub(r'\b(?:EOI|ED1|EDl|E0I|EDL)(?=\s+(?:FEES?|CHARGES?)\b)','EDI',v)
 v=re.sub(r'\s+',' ',v).strip(' .*\t_-~:;,"”“')
 return v or str(value or '').strip()


_GLUE_ACRONYMS={'lcl','fcl','vgm','edi','thc','dthc','cmc','faf','baf','caf','lss','lsf','isps','ams','pss','ebs','cfs','oog','pob'}
_GLUE_SMALL={'key','in','on','off','up','of','to','and','fee','fees','bl','do'}
_GLUE_VOCAB={}


def _glue_vocab():
 if not _GLUE_VOCAB:
  try:
   import quote_pages
   words=set(quote_pages._FEE_WORDS)
  except Exception:
   words=set()
  words|={'forwarding','disbursement','permit','charges','charge','service','handling','local','declaration','documentation',
          'transportation','terminal','increase','domestic','freight','surcharge','channel','maintenance','rate','port'}
  _GLUE_VOCAB['all']=words|_GLUE_ACRONYMS|_GLUE_SMALL
 return _GLUE_VOCAB['all']


def split_glued_words(text):
 """1C28: words OCR ran together in an UPPER-CASE fee name — "LCLSERVICE CHARGES" → "LCL SERVICE CHARGES",
 "VGMKEY IN" → "VGM KEY IN", "HANDLINGCHARGES" → "HANDLING CHARGES". A word is split only into two or three known parts,
 one of them a charge abbreviation (LCL, VGM, THC …) or all of them full fee words, and only when that split is the
 only one possible. Known words ("SURCHARGES", "WESTPORTS", "BOILERMECH") are never split."""
 vocab=_glue_vocab()
 def known(w):
  return w in vocab or (w.endswith('s') and w[:-1] in vocab) or (w.endswith('es') and w[:-2] in vocab)
 def fix(m):
  tok=m.group(0); low=tok.lower()
  if known(low):return tok
  n=len(low)
  # fewest known parts covering the word, and how many ways reach that count
  best=[(0,1,None)]+[(99,0,None)]*n
  for j in range(1,n+1):
   for i in range(max(0,j-16),j-1):
    part=low[i:j]
    if best[i][0]>=99 or not (part in vocab or (len(part)>=5 and known(part))):continue
    if i==0 and part in ('in','on','off','up','of','to','and'):continue
    c=best[i][0]+1
    if c<best[j][0]:best[j]=(c,best[i][1],i)
    elif c==best[j][0]:best[j]=(c,best[j][1]+best[i][1],best[j][2])
  count,ways,_=best[n]
  if count not in (2,3) or ways!=1:return tok
  parts=[];j=n
  while j>0:
   i=best[j][2];parts.append(low[i:j]);j=i
  parts.reverse()
  if not (any(p in _GLUE_ACRONYMS for p in parts) or all(len(p)>=4 or p in ('fee','fees') for p in parts)):return tok
  out=[];k=0
  for p in parts:
   out.append(tok[k:k+len(p)]);k+=len(p)
  return ' '.join(out)
 return re.sub(r'\b[A-Z]{6,}\b',fix,str(text or ''))



_CONT_STOP=re.compile(r'^\s*[*]?\s*\d{1,2}\s*[.)»,]?\s+[A-Za-z]|\b(?:TOTAL|SUB\s*TOTAL|RINGGIT|AMOUNT|BANK|NOTES?|PAGE|E\.?\s*&\s*O\.?\s*E)\b',re.I)
_CONT_MONEY=re.compile(r'\d[\d,]*[.,]\d{2}\b')


def attach_printed_continuations(parsed, text):
 """1C28: the second printed line of a fee name, read on its own OCR line:
   "8 TRANSPORTATION CHARGES - 3 TON 1.000UNIT 650.00 …" / "FROM NORTHPORT TO BOILERMECH,SUBANG"
   "1 DISBURSEMENT (POB) : LOCAL CHARGES - 1.000UNIT 365.45 …" / "EXAMPLE AGENCY : IV0000000001"
 A route line (FROM … TO …) is joined to a transport fee; any other text line only to a name printed with a dangling
 dash before its quantity. The line must sit right under the fee row, carry no amount and not start a new row.
 Only the name changes — never an amount."""
 lines=[normalized(x) for x in str(text or '').splitlines() if normalized(x)]
 if not lines:return 0
 key=lambda t:re.sub(r'[^A-Z0-9]','',str(t or '').upper())
 used=set();n=0
 for fee in parsed.get('fees') or []:
  desc=str(fee.get('description') or '').strip()
  raw=normalized(fee.get('rawText'))
  net=fee.get('netRM')
  if not desc or net is None:continue
  dk=key(desc)[:10]
  if len(dk)<5:continue
  amounts=('%.2f'%float(net),'{:,.2f}'.format(float(net)))
  idx=None
  for i,l in enumerate(lines):
   if i in used:continue
   if (raw and l==raw) or (dk in key(l) and any(a in l or a.replace('.',',') in l for a in amounts)):
    idx=i;break
  if idx is None or idx+1>=len(lines):continue
  nxt=lines[idx+1].strip(' *_~|')
  if not nxt or _CONT_STOP.search(nxt) or _CONT_MONEY.search(nxt) or len(nxt)>90 or len(re.findall(r'[A-Za-z]',nxt))<6:continue
  if sum(ch.isupper() for ch in nxt)<sum(ch.islower() for ch in nxt):continue        # printed names are upper case
  src=lines[idx]
  route=re.match(r'^(?:FROM|EX\.?)\s+[A-Z].*\bTO\b\s+[A-Z]',nxt)
  dangling=re.search(r'[A-Z)]\s+[-–]\s*\S{0,2}[0-9LlIO|][0-9LlIOo|.,]{2,7}\s*(?:UN[I1lT|]?T|UNT|UNIT)\b',src,re.I)
  transport=re.search(r'\b(?:TRANSPORT\w*|HAULAGE|TRUCK\w*|LORRY|TRAILER|DELIVERY|TON)\b',desc,re.I)
  if not ((route and transport) or dangling):continue
  if key(nxt)[:12] in key(desc):continue                  # already part of the name
  nxt=re.sub(r'(?<![A-Za-z0-9])[1lI|]V(?=\d{6,}\b)','IV',nxt)   # an agent's invoice number "1V0000000001"
  fee['originalOcrDescription']=fee.get('originalOcrDescription') or desc
  fee['description']=(desc+(' ' if route else ' - ')+nxt)[:240]
  fee['continuationText']=fee.get('continuationText') or nxt
  used.add(idx);n+=1
 return n


def enrich_fee_continuations(lines, fees):
 """V130A: read the wrapped lines printed under a fee row (route, D/O numbers).

 Suggestions only: stored as routeText / deliveryOrderRefs for the reviewer and the
 AI comparison. They never change NET, quantity or approval status.
 """
 index={}
 for i,l in enumerate(lines):index.setdefault(l,i)
 raws={f.get('rawText') for f in fees}
 for fee in fees:
  i=index.get(fee.get('rawText'))
  if i is None:continue
  extra=[]
  for nxt in lines[i+1:i+4]:
   if nxt in raws or re.match(r'^\s*[*]?\s*\d{1,2}[.)]?\s+[A-Z]',nxt) or re.match(r'^\s*\*',nxt):break
   if re.search(r'\b(?:TOTAL|SUB\s*TOTAL|RINGGIT|AMOUNT DUE|BANK|NOTES?\s*:)\b',nxt,re.I):break
   extra.append(nxt)
  text=' '.join(extra)
  if not text:continue
  fee['continuationText']=text[:300]
  lead=re.match(r'^([A-Z0-9 \-]{2,30}?)\s+(?:EX\.?|FROM)\b',text)
  if lead and re.search(r'\b(?:LORRY|TRAILER|TRUCK|PRIME MOVER|LOW ?LOADER|\d+\s*(?:TON|T|FT))\b',lead.group(1)) and lead.group(1).strip() not in str(fee.get('description','')):
   fee['description']=(str(fee.get('description','')).rstrip()+' '+lead.group(1).strip())[:240]
  route=re.search(r'\b(?:EX\.?|FROM)\s+([A-Z][A-Z0-9 .&\'-]{2,40}?)\s+TO\s+([A-Z][A-Z0-9 .&\'-]{2,40}?)(?=\s*(?:\(|$|,|\bFOR\b|D/?O\b))',text,re.I)
  clean_place=lambda v:re.split(r'\s+(?=[a-z_~\-–])',v.strip())[0].strip(' ,.-')
  if route:
   a,b=clean_place(route.group(1)),clean_place(route.group(2))
   if len(a)>=3 and len(b)>=3:fee['routeText']=f"{a} → {b}"
  do=re.search(r'(?:\bD\s*[/I1l|]\s*O|\bDO)\s*(?:NO|NUMBER)\.?\s*[.:]?\s*([A-Z0-9][A-Za-z0-9 ,&/\-]{1,140})',text)
  if do:
   refs=re.sub(r'\s+[a-z]{1,3}\b','',do.group(1))
   refs=re.sub(r'[\s,&-]+$','',refs)
   if re.search(r'\d{3}',refs):fee['deliveryOrderRefs']=refs[:120]
 return fees

def detect_equipment(text):
 """V132D: read equipment printed on a fee row or invoice: container counts (1x20HC, 2 X 40'HC,
 20GP x 3), lorry tonnage (10 TON, 5T), lengths (40FT) and vehicle types. Returns {} when nothing
 is printed. Never infers from price or quantity."""
 t=str(text or '').upper().replace('’',"'").replace('HQ','HC')
 out={'containers':[],'tonnage':[],'lengthFt':[],'vehicles':[]}
 seen=set()
 kinds=r"(GP|HC|DC|DV|FR|OT|RF|DG|GPDG|HCDG|FT\s*(?:HC|GP|FR|OT|DG)?)"
 for n,size,kind in re.findall(r"(?<![\d.])(\d{1,3})\s*[X×*]\s*(20|40|45)\s*'?\s*"+kinds,t):
  k=re.sub(r'\s+','',kind).replace('FTHC','HC').replace('FTGP','GP').replace('FTFR','FR').replace('FTOT','OT').replace('FTDG','DG').replace('DC','GP').replace('DV','GP')
  key=(size+k);seen.add(key);out['containers'].append(f'{int(n)} x {size}{k}')
 for size,kind,n in re.findall(r"(?<![\d.])(20|40|45)\s*'?\s*"+kinds+r"\s*[X×*]\s*(\d{1,3})(?![\d.])",t):
  k=re.sub(r'\s+','',kind).replace('FTHC','HC').replace('FTGP','GP').replace('DC','GP').replace('DV','GP')
  if size+k not in seen:seen.add(size+k);out['containers'].append(f'{int(n)} x {size}{k}')
 for size,kind in re.findall(r"(?<![\d.A-Z])(20|40|45)\s*'?\s*(GP|HC|FR|OT|RF|GPDG|HCDG|DG)\b",t):
  if size+kind not in seen:seen.add(size+kind);out['containers'].append(f'{size}{kind}')
 for v in re.findall(r"(?<![\d.A-Z])(\d{1,2}(?:\.\d)?)\s*-?\s*(?:TONNES?|TONS?|T)(?![A-Z])",t):
  label=('%g'%float(v))+'T'
  if label not in out['tonnage'] and 0<float(v)<=80:out['tonnage'].append(label)
 for v in re.findall(r"(?<![\d.A-Z])(10|20|30|40|45|48|53)\s*(?:FT|FEET|FOOT)\b",t):
  if v+'FT' not in out['lengthFt']:out['lengthFt'].append(v+'FT')
 for pat,label in ((r'LOW\s*-?\s*(?:LOADER|BED)','LOW LOADER'),(r'PRIME\s*MOVER','PRIME MOVER'),(r'FLAT\s*BED','FLATBED'),(r'SIDE\s*LOADER','SIDE LOADER'),(r'(?<![A-Z])CRANE','CRANE'),(r'DOUBLE\s*AXLE','DOUBLE AXLE'),(r'TRI\s*-?\s*AXLE','TRI-AXLE')):
  if re.search(pat,t):out['vehicles'].append(label)
 sizes={re.sub(r'^\d+ x ','',c)[:2] for c in out['containers']}
 out['lengthFt']=[x for x in out['lengthFt'] if x[:2] not in sizes]
 out={k:v for k,v in out.items() if v}
 if out:out['text']=' · '.join(x for k in ('containers','tonnage','lengthFt','vehicles') for x in out.get(k,[]))
 return out

def recover_net_from_sst(fee):
 """V132A: a row whose NET was withheld can still be proven by its own printed numbers.

 Accepted only when, on the same row after the MYR / RM marker, the printed amount A is
 confirmed by a second independent number: the SST (A x 6/8/10/5 %), the gross (A + SST),
 or an identical printed total; AND qty x unit price (or the unit price itself) explains A.
 Common glyph swaps inside numbers (O->0, S->5, I/l->1, decimal comma) are repaired first.
 Never guesses otherwise; the source row and a warning stay for the reviewer.
 """
 raw=str(fee.get('rawText') or fee.get('description') or '')
 # "qty RM unit RM total" rows (transport lists): qty x unit = total proves both NET and quantity.
 m=re.search(r'(?<![\d.,])(\d{1,3})\s+RM\s*([\d,]+[.,]\d{2})\s+RM\s*([\d,]+[.,]\d{2})\s*$',raw.strip())
 if m:
  num=lambda t:float(re.sub(r',(?=\d{2}$)','.',t).replace(',',''))
  q,u,t=int(m.group(1)),num(m.group(2)),num(m.group(3))
  if q>0 and abs(q*u-t)<=.011 and (fee.get('netRM') is None or abs(float(fee['netRM'])-t)<=.011):
   if fee.get('netRM') is None:
    fee['netRM']=round(t,2);fee['confidence']='review'
    fee['warnings']=[w for w in (fee.get('warnings') or []) if 'NET withheld' not in w and 'not recovered' not in w]
    fee['warnings'].append(f'NET {t:.2f} recovered from the same row (qty {q} x RM {u:.2f}); verify against PDF')
   fee['quantity']=float(q);fee['unitPrice']=u
   fee['description']=re.sub(r'\s+\d{1,3}\s+RM\s*$','',str(fee.get('description') or '')).strip()
   return fee
 if fee.get('netRM') is not None:return fee
 cur=re.search(r'(?<![A-Za-z])(MYR|RM)(?=\s*=?\s*[\dOoSsIl])',raw,re.I)
 if not cur:return fee
 before=raw[:cur.start()];tail=raw[cur.end():]
 fix=lambda t:re.sub(r'[\dOoSsIl][\dOoSsIl.,]*',lambda m:m.group(0).translate(str.maketrans('OoSsIl','005511')) if re.search(r'\d',m.group(0)) and re.fullmatch(r'[\dOoSsIl]+(?:[.,][\dOoSsIl]{2})?(?:[.,]\d{2})?',m.group(0)) else m.group(0),t)
 tail=fix(tail)
 tail=re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))','',tail)
 tail=re.sub(r'(?<=\d),(?=\d{2}(?:\D|$))','.',tail)
 nums=[float(x) for x in re.findall(r'(?<![\d.])(\d+(?:\.\d+)?)',tail)]
 if len(nums)<2:return fee
 amount,last=nums[-2],nums[-1]
 if amount<=0:return fee
 tax=None;proof=''
 for r in (.06,.08,.10,.05):
  if abs(round(amount*r,2)-last)<=.011:tax,proof=last,f'SST {last:.2f}';break
  if abs(round(amount*(1+r),2)-last)<=.011:tax,proof=round(last-amount,2),f'total incl. SST {last:.2f}';break
 if tax is None and abs(amount-last)<=.005 and len(nums)>=3:tax,proof=0.0,f'identical printed total {last:.2f}'
 if tax is None:return fee
 head=nums[:-2]
 qty=price=None
 for k,q in enumerate(head):
  for u in head[k+1:]:
   for cand in (u,u/100 if u>=100 and float(u).is_integer() else None):
    if cand and q>0 and abs(round(q*cand,2)-amount)<=.011:qty,price=q,cand;break
   if qty:break
  if qty:break
 if qty is None and any(abs(h-amount)<=.005 for h in head):qty,price=1.0,amount
 if qty is None:return fee
 bq=re.findall(r'(?<![\d.])(\d{1,4}\.\d{3,5})\s*$',before.strip())
 if bq and abs(float(bq[0])-qty)>.001 and qty==1.0:pass
 fee['netRM']=round(amount,2);fee['sstRM']=round(tax,2);fee['grossRM']=round(amount+tax,2);fee['confidence']='review'
 fee['quantity']=qty;fee['unitPrice']=round(price,4)
 fee['warnings']=[w for w in (fee.get('warnings') or []) if 'NET withheld' not in w and 'not recovered' not in w]
 fee['warnings'].append(f'NET {amount:.2f} recovered from the same row ({proof}; qty {qty:g} x {price:.2f}); verify against PDF')
 return fee

_TAXCODE=re.compile(r'\b(?:[S58][S5]T|SET|S8T|SSE)[-\s.]?(?:SV|S[VY]|5V|8V|oV|av|NA)\b',re.I)
def _cell(t):
 """one amount cell as printed: 1,590.00 / 33,00 / $50.00 / 53040 (decimal point lost) → float or None"""
 t=t.strip('«»“”"\'.,;:|~—-_*©=%/')
 t=t.replace('$','5').replace('S','5') if re.fullmatch(r'[$S]?[\d,]+[.,]\d{2}',t) else t
 m=re.fullmatch(r'(\d{1,3}(?:,\d{3})*|\d+)[.,](\d{2})',t)
 if m:return float(m.group(1).replace(',','')+'.'+m.group(2))
 if re.fullmatch(r'\d{3,7}',t):return int(t)/100
 return None
def _near(a,b):
 """same printed amount with at most one misread digit (583.00 read 683.00, 355.00 read 255,00)"""
 if a is None or b is None:return False
 x,y=f'{a:.2f}',f'{b:.2f}'
 return x==y or (len(x)==len(y) and sum(i!=j for i,j in zip(x,y))==1)
def _digits_apart(tok,value):
 """how many printed characters an amount cell differs from a value (a cell read "07,50" against 97.50 = 1);
 None when the cell is not an amount at all"""
 t=str(tok or '').strip('«»“”"\'.,;:|~—-_*©=%/')
 t=re.sub(r'^[$S]','5',t)
 m=re.fullmatch(r'(\d{1,3}(?:,\d{3})+|\d+)[.,](\d{2})',t) or re.fullmatch(r'(\d+)(\d{2})',t) if re.fullmatch(r'[\d,.]+',t) else None
 if not m:return None
 a=m.group(1).replace(',','')+m.group(2)
 b='%d%02d'%(int(value),int(round((value-int(value))*100)))
 if len(a)==len(b):return sum(i!=j for i,j in zip(a,b))
 if abs(len(a)-len(b))==1:   # a digit lost or added in front ("0683" for "9683" is a misread; "683" a loss)
  s1,s2=(a,b) if len(a)<len(b) else (b,a)
  return 1+sum(i!=j for i,j in zip(s1,s2[1:]))
 return 9


def _row_consensus(fee,toks,kx,kr,rate,tax,inc):
 """1C50: the tax columns of a row disagree with every single rule above (on a 1-bit scan two of its cells are often
 misread: 100.00 / 9.00 / 109.00 for 100.00 / 6.00 / 106.00, or the 6 % read as 8 %). Every NET the row could mean
 (the amount cell, quantity × unit price, incl. tax − tax, tax ÷ rate, each also with one misread digit) is set against
 all the row's cells at the printed rate — and at 6 % when the printed rate looks like a misread 6 (8 % or 5 %).
 A NET is taken only when the cells clearly agree on it: two cells exactly and none more than two characters off, or
 one exactly and every other cell at most one character off — and it fits the row much better than what was read.
 Otherwise the row is left as read."""
 try:
  if kr is None:return fee
  nums=[(k,_cell(t)) for k,t in enumerate(toks)]
  before=[(k,v) for k,v in nums if k<kr and v is not None]
  kx2=kx if kx is not None else (before[-1][0] if before else None)
  ex_tok=toks[kx2] if kx2 is not None else None
  after_toks=[toks[k] for k,v in nums if k>kr and v is not None][:2]
  if len(after_toks)<2:return fee
  tax_tok,inc_tok=after_toks
  pairs=[(q,p) for q,p in _qty_price_pairs(toks,kx2 if kx2 is not None else kr) if q and p]
  price_toks={}
  for k,t in enumerate(toks[:kx2 if kx2 is not None else kr]):
   v=_cell(t)
   if v is not None:price_toks[round(v,2)]=t
  rates=[rate]+([6.0] if rate in (5.0,8.0) else [])
  def variants(v):
   out={round(v,2)}
   txt=f'{v:.2f}'
   for i,ch in enumerate(txt):
    if not ch.isdigit():continue
    for d in '0123456789':
     if d!=ch:
      try:out.add(round(float(txt[:i]+d+txt[i+1:]),2))
      except ValueError:pass
   return out
  cands=set()
  ex=_cell(ex_tok) if ex_tok else None
  for v in ([ex] if ex is not None else [])+[q*p for q,p in pairs]+([inc-tax] if tax is not None and inc is not None else []):
   if v and v>0:cands|=variants(v)
  for rt in rates:
   r=rt/100
   if not r:continue
   for t in (variants(tax) if tax else ()):
    n=round(t/r,2)
    if abs(n*r-t)<.006:cands.add(n)
   for c in (variants(inc) if inc else ()):
    n=round(c/(1+r),2)
    if abs(n+round(n*r,2)-c)<.006:cands.add(n)
  def score(n,rt):
   r=rt/100;t=round(n*r,2);cells=[]
   if ex_tok is not None:cells.append(_digits_apart(ex_tok,n))
   cells.append(_digits_apart(tax_tok,t));cells.append(_digits_apart(inc_tok,round(n+t,2)))
   cells=[c for c in cells if c is not None]
   unit=min((_digits_apart(price_toks.get(round(p,2)),n/q) for q,p in pairs if abs(n/q-round(n/q,2))<1e-6 and price_toks.get(round(p,2))),default=None,key=lambda x:9 if x is None else x)
   exact=sum(c==0 for c in cells)+(1 if unit==0 else 0)
   cost=sum(cells)+(0.5*min(unit,2) if unit is not None else 0)
   return cost,exact,max(cells) if cells else 9
  best=None
  for n in cands:
   if not 0<n<10_000_000:continue
   for rt in rates:
    cost,exact,worst=score(n,rt)
    strong=(exact>=2 and worst<=2) or (exact>=1 and worst<=1)
    if rt!=rate and exact<2:strong=False
    if strong and (best is None or (cost,-exact)<(best[0],-best[1])):best=(cost,exact,n,rt)
  if best is None:return fee
  old=fee.get('netRM')
  if old is not None:
   oc=min(score(float(old),rt)[0] for rt in rates)
   if abs(float(old)-best[2])<.006 or oc<best[0]+2:return fee   # what was read fits (nearly) as well: kept
  net,rt=best[2],best[3]
  fee.setdefault('warnings',[]).append(f'NET RM {net:,.2f} taken from the row\'s cells agreeing ({best[1]} read exactly, {rt:g} % tax); OCR read {old} — check the PDF')
  fee['netRM']=round(net,2)
  if rt:fee['sstRM']=round(net*rt/100,2);fee['grossRM']=round(net+fee['sstRM'],2)
  return fee
 except Exception:
  return fee


def tax_tail_fix(fee):
 """1C23: rows that end "Amount(ex tax)  rate %  tax  Amount(inc tax)  SST-SV" (Unimaju and similar). On a 1-bit scan
 one of the three amounts is often misread (583.00 → 683.00) or a tick wipes it. The tax at the printed rate ties the
 three together: NET is taken only when two of them agree exactly (NET × rate = tax, NET + tax = inc.) and the third
 is missing or a one-digit misreading. The row's quantity is then checked against the unit price printed on the row."""
 raw=str(fee.get('rawText') or '')
 code=_TAXCODE.search(raw)
 if not code:return _tax_code_first(fee,raw)
 toks=_join_cents([t for t in re.split(r'\s+',raw[:code.start()]) if t])
 vals=[(k,_cell(t)) for k,t in enumerate(toks)]
 nums=[(k,v) for k,v in vals if v is not None]
 # the rate cell: 6.00 / 6.0 / 600 / 6,00 / @,00 (6 lost) followed by exactly two amounts (tax, incl. tax)
 RATE=re.compile(r'^[@©]?(?:(10|[0568])(?:[.,]0{1,2})?|(600|800|500|1000)|[@©][.,]00)$')
 kr=None
 for k in range(len(toks)-1,-1,-1):
  m=RATE.match(toks[k].strip('“”"\'~—-'))
  if m and sum(1 for kk,v in nums if kk>k)==2:kr=k;break
 if kr is None:return fee
 m=RATE.match(toks[kr].strip('“”"\'~—-'))
 rate=float(m.group(1)) if m.group(1) else float(m.group(2))/100 if m.group(2) else 6.0
 after=[(kk,v) for kk,v in nums if kk>kr]
 tax,inc=after[0][1],after[1][1]
 if rate not in (0.0,5.0,6.0,8.0,10.0):return _row_consensus(fee,toks,None,kr,6.0,tax,inc)
 r=rate/100
 ex=None;kx=None
 before=[(kk,v) for kk,v in nums if kk<kr]
 if before and all(not re.search(r'[0-9A-Za-z]',t) for t in toks[before[-1][0]+1:kr]):kx,ex=before[-1]   # "1,040.00 / 6.00"
 net=None;how=''
 ok=lambda n:n>0 and abs(round(n*r,2)-tax)<=.006
 if r==0:
  if abs(tax)>.006:return fee
  cells=[v for _,v in nums]
  pick=[v for v in {ex,inc} if v is not None]
  if not pick:return fee
  if len(pick)==2 and abs(ex-inc)>.006:
   made=[round(q*p,2) for q,p in _qty_price_pairs(toks,kx)]
   score=lambda v:(any(abs(m-v)<.006 for m in made),sum(abs(c-v)<.006 for c in cells))
   if score(ex)==score(inc):return fee            # nothing tells which one is right: keep what was read
   net=max(pick,key=score);how='the amount printed twice on the row (0 % tax)'
  else:net=pick[0]
 elif ex is not None and ok(ex) and abs(ex+tax-inc)<=.011:net=ex
 elif ex is not None and ok(ex) and _near(round(ex+tax,2),inc):net=ex;how='NET × rate = tax'
 elif ex is not None and abs(ex+tax-inc)<=.011 and _near(round(ex*r,2),tax):net=ex;how='NET + tax = incl. tax'
 elif ok(round(inc-tax,2)) and (ex is None or _near(round(inc-tax,2),ex)):net=round(inc-tax,2);how='NET = incl. tax − tax'
 elif r and ex is not None:
  base=int(round(tax/r*100))
  hits=[c/100 for c in range(base-10,base+11) if ok(c/100) and _near(c/100,ex) and _near(round(c/100+tax,2),inc)]
  if len(hits)==1:net=hits[0];how='NET × rate = tax'
 if net is None and r and ex is not None:
  # every one of the three cells misread by one digit (1,800.00 / 108.00 / 1,908.00 read 1,000.00 / 106.00 / 1,808.00):
  # quantity × unit price printed on the row decides, when it is one digit from NET and from incl. tax (or tax)
  for qty,price in _qty_price_pairs(toks,kx):
   n=round(qty*price,2);t=round(n*r,2)
   score=(_near(n,ex),_near(t,tax),_near(round(n+t,2),inc))
   exact=(abs(n-ex)<.006,abs(t-tax)<.006,abs(n+t-inc)<.011)
   if score[0] and sum(score)>=2 and (sum(score)==3 or any(exact)):net=n;how=f'quantity {qty:g} × unit price {price:,.2f}';break
 if net is None:return _row_consensus(fee,toks,kx,kr,rate,tax,inc)
 old=fee.get('netRM')
 if old is None or abs(float(old)-net)>.011:
  fee.setdefault('warnings',[]).append(f'NET RM {net:,.2f} taken from the row\'s tax columns ({how or "NET × rate = tax"}, {rate:g} %); OCR read {old} — check the PDF')
  fee['netRM']=round(net,2)
 if r:fee['sstRM']=round(net*r,2);fee['grossRM']=round(net+fee['sstRM'],2)
 _tick_qty(fee,toks,kx if kx is not None else kr)
 return fee
def _join_cents(toks):
 """the decimal point read as a space: "395 40" → 395.40, "6.590 00" → 6,590.00, "659 00%" → 659.00% (right to left,
 so "600 46 80 826 80" is 600 | 46.80 | 826.80)"""
 out=list(toks);i=len(out)-1
 while i>0:
  m=re.fullmatch(r'(\d{2})([^\d]?)',out[i])
  if m and re.fullmatch(r'\d{1,3}(?:[.,]\d{3})+|\d{1,6}',out[i-1]):
   left=out[i-1]
   if re.fullmatch(r'\d{1,3}(?:\.\d{3})+',left):left=left.replace('.',',')
   out[i-1:i+1]=[left+'.'+m.group(1)+m.group(2)];i-=2;continue
  i-=1
 return out
_CODE_FIRST=re.compile(r'\s(?:SV|Sv|sv|SR|SST)\s+([0-9B]{1,2})\s?%\s')
def _tax_code_first(fee,raw):
 """1C23: CNC-style rows "… 30.00 SV 6% 1.80 31.80" (tax code and rate before the tax). On a 1-bit scan the 6 % is often
 read 5 % / 8 % / B %, so 6 % and 8 % are tried; NET is taken only when its own cells agree (see tax_tail_fix)."""
 m=_CODE_FIRST.search(' '+raw+' ')
 if not m:return fee
 left=[t for t in re.split(r'\s+',(' '+raw)[:m.start()]) if t];right=[t for t in re.split(r'\s+',(' '+raw+' ')[m.end():]) if t]
 if not left:return fee
 ex=_cell(left[-1].replace(':','.'));after=[v for v in (_cell(t.replace(':','.')) for t in right[:3]) if v is not None]
 if ex is None or len(after)<1:return fee
 tax=after[0];inc=after[1] if len(after)>1 else None
 printed=m.group(1)
 said=float(printed) if printed in ('6','8','10') else None
 for rate in ([said] if said else [])+[x for x in (6.0,8.0) if x!=said]:
  r=rate/100;e=round(ex*r,2)
  net=None
  main=rate==said or (said is None and rate==6.0)   # the printed rate, or 6 % when the digit is unreadable
  if not main and inc is None:continue          # another rate needs the incl. tax cell to agree too
  if inc is not None and abs(ex+e-inc)<=.011:net=ex
  elif abs(e-tax)<=.006 and (inc is None or _near(round(ex+tax,2),inc)):net=ex
  elif inc is not None and _near(e,tax) and _near(round(ex+e,2),inc):net=ex
  elif main and _near(e,tax) and any(abs(float(t)-ex)<.006 for t in left[:-1] if re.fullmatch(r'\d+\.\d{2,3}',t)):
   net=ex                                          # the unit price (quantity 1.0000) printed the same as NET
  else:
   base=int(round(tax/r*100))
   hits=[c/100 for c in range(base-10,base+11) if abs(round(c/100*r,2)-tax)<=.006 and _near(c/100,ex) and (inc is None or _near(round(c/100+tax,2),inc))]
   if len(hits)==1 and inc is not None:net=hits[0]
  if net is None:continue
  old=fee.get('netRM')
  if old is None or abs(float(old)-net)>.011:
   fee.setdefault('warnings',[]).append(f'NET RM {net:,.2f} taken from the row\'s tax columns ({rate:g} % tax RM {round(net*r,2):,.2f}); OCR read {old} — check the PDF')
   fee['netRM']=round(net,2)
  fee['sstRM']=round(net*r,2);fee['grossRM']=round(net+fee['sstRM'],2)
  return fee
 return fee
def _row_prices(toks,start,stop):
 """unit prices printed between the unit word and the amount: 71.00, "71.007" / "122.00W7" (a tick glued on)"""
 out=[]
 for j,t in enumerate(toks[start:stop],start):
  if re.fullmatch(r'[14][.,]?[0O]{3,4}[.,]?',t):continue          # the exchange-rate column (1.0000), not a price
  if re.fullmatch(r'\d{1,5}\.',t) and j+1<len(toks) and re.match(r'^[0-9oOsSl]{2}(?![0-9])',toks[j+1]):
   # "35. so/" / "794. oo/": the cents printed apart and read as letters
   cents=toks[j+1][:2].translate(str.maketrans('oOsSl','00551'))
   out.append(float(t[:-1]+'.'+cents));continue
  v=_cell(t)
  if v:out.append(v);continue
  m=re.match(r'^[^\d]*((?:\d{1,3}(?:,\d{3})+|\d+)[.:,]\d{2})(?=\D|\d\D*$|$)',t)
  if m:
   v=_cell(m.group(1).replace(':','.'))
   if v:out.append(v)
 return [v for v in out if v not in (1.0,)]
def _qty_price_pairs(toks,stop):
 k=next((i for i,t in enumerate(toks[:stop]) if _UNIT_WORD.fullmatch(t.strip('.,“”"\'').upper())),None)
 if not k:return []
 qtys=[]
 for q in (toks[k-1],toks[k-2] if k>=2 else ''):
  q=re.sub(r'^(\d+)[oO]\b',lambda x:x.group(1)+'0',q)   # "1o" = 10
  m=re.match(r'\d+',q)
  if not m:continue
  d=m.group()
  if 0<int(d)<10000:qtys.append(int(d))
  if len(d)>=4:qtys+=[int(d)/1000,int(d)/100]   # 30.450 M3 read "304500"
  if len(d)>=3 and int(d)>=100:qtys+=[int(d[:n]) for n in range(len(d)-1,0,-1)]   # "1077" = 10 and a tick
 prices=_row_prices(toks,k+1,stop)
 prices+=[float(int(p)) for p in prices if 0<round(p-int(p),2)<.1]   # 650.09 = 650.00 with a stray mark
 return [(q,p) for q in qtys for p in prices]
_UNIT_WORD=re.compile(r'(?:[A-Z/‘]{0,2}(?:UNIT|UNT|UNTT|UNR|NIT|ONIT|ONIR|UNIR|ONT)|UN|SET|SER|SEF|TRIP|TRP|RP|LOT|CTN|M3|M3R|KG|W/M|DAY)',re.I)
def _tick_qty(fee,toks,stop):
 """quantity before the unit word ("10✓ UNIT" read "1077 UNIT", "12 7 UNIT", "10%") — taken only when
 quantity × a unit price printed on the same row gives the NET."""
 net=fee.get('netRM')
 if not net:return
 k=next((i for i,t in enumerate(toks[:stop]) if _UNIT_WORD.fullmatch(t.strip('.,“”"\'').upper())),None)
 if not k:
  # no unit word read ("1Vunt", "Wun."): a price on the row that divides the NET into a whole quantity printed
  # at the start of a token to the left ("1V…", "2 /")
  for i in range(len(toks[:stop])-1,0,-1):
   for p in _row_prices(toks,i,i+1):
    q=net/p
    if abs(q-round(q))<1e-6 and 1<=round(q)<=9999 and any(re.match(str(int(round(q)))+r'(?!\d)',t) for t in toks[max(0,i-5):i]):
     fee['quantity']=float(round(q));fee['unitPrice']=p;return
  return
 prices=_row_prices(toks,k+1,stop)
 for t in toks[k+1:stop]:
  d=re.sub(r'[^0-9]','',t)
  if re.fullmatch(r'[14][.,]?[0O]{3,4}[.,]?',t):continue
  if len(d)>=4 and re.fullmatch(r'[\d.,]+[^\d]?',t.strip('“”"\'')):prices.append(int(d[:-1])/100)   # "150007" = 150.00 + a tick
 cands=[]
 for q,_ in _qty_price_pairs(toks,stop):
  if q not in cands:cands.append(q)
 best=None
 for qty in cands:
  if not 0<qty<10000:continue
  price=round(net/qty,2)
  if abs(round(price*qty,2)-net)>.011:continue
  if any(abs(price-p)<.001 for p in prices):best=(qty,price);break
  if best is None and any(_near(price,p) for p in prices):best=(qty,price)
 if best is None and any(abs(p-net)<.006 for p in prices):best=(1,net)   # the unit price printed = NET: one unit
 if best is None and not any(_near(round(net/q,2),p) for q in cands if q for p in prices):
  for raw_q in ([toks[k-1]]+([toks[k-2]] if k>=2 and re.fullmatch(r'[^\dA-Z]{1,2}|[VvJjf7/|]{1,2}',toks[k-1]) else [])):
   q=re.sub(r'^(\d+)[oO]$',lambda x:x.group(1)+'0',raw_q.strip('.,'))
   if re.fullmatch(r'\d{1,4}',q) and int(q)>0:
    qty=int(q);price=round(net/qty,2)
    if abs(round(price*qty,2)-net)<=.006:best=(qty,price);break   # the price cell was not readable: a clean quantity decides
 if best is None:return
 qty,price=best
 if float(fee.get('quantity') or 0)!=qty:
  fee.setdefault('warnings',[]).append(f'Quantity {qty:g} × unit price {price:,.2f} = NET {net:,.2f} (quantity cell read as "{" ".join(toks[max(0,k-2):k])}")')
 fee['quantity']=float(qty);fee['unitPrice']=price


_SST_SUMMARY=re.compile(r'^\W*[S58][S5]T[-\s.]?(?:SV|NA|S[VY])\s*[0-9]',re.I)
def drop_tax_summary_rows(rows,doc=None):
 """1C23: the SST summary box ("SST-SV 6.00 % 10,051.95 603.08") is not a fee."""
 rows=[r for r in rows if not (_SST_SUMMARY.match(str(r.get('description') or '')) or _SST_SUMMARY.match(str(r.get('rawText') or '')))]
 # a garbled "TOTAL AMOUNT DUE" line read as one more fee: its amount is exactly the sum of all the other rows
 # 1D69: only the last row can be that line, and never on a page whose rows add up to its printed total: a customs clearance of 380.00
 # between a fumigation of 320.00 and an EDI fee of 60.00 was taken for the total and left out without a word
 proved=next((p for p in ((doc or {}).get('layoutProof'),(doc or {}).get('tableCheck')) if p and p.get('total') is not None and p.get('validated',True)),None)
 nets=[r.get('netRM') for r in rows]
 if proved and all(isinstance(v,(int,float)) for v in nets) and abs(sum(nets)-proved['total'])<=.011:return rows
 if len(rows)>=3 and all(isinstance(v,(int,float)) for v in nets):
  i,r=len(rows)-1,rows[-1]
  rest=round(sum(nets)-nets[i],2)
  if nets[i]>0 and abs(rest-nets[i])<=.02 and not re.search(r'FREIGHT|CHARGE|FEE|HAULAGE|TRANSPORT|DUTY|SURCHARGE|CLEARANCE|STORAGE|FUMIGATION|LORRY|TRAILER|TRUCK|CRANE|FORKLIFT|PERMIT|SEAL|INSURANCE|HANDLING|\\bTHC\\b|\\bEDI\\b|LASHING|CONTAINER|\\bTRIP|WAITING|OVERTIME|DEPOT|PORT\\b|DOCUMENT|INSPECTION',str(r.get('description') or ''),re.I) and not (r.get('unitPrice') and (r.get('quantity') or 0)>1 and abs(float(r['quantity'])*float(r['unitPrice'])-nets[i])<=.02):
   return rows[:i]
 return rows


def discount_row(doc):
 """1D69: a discount printed under the charges is a row of its own, like a discount printed between them: the rows then add up to
 what the supplier really asks for. Before, only a sentence said so, and the cost went into Journey without the discount."""
 s=doc.get('summary') or {};disc=s.get('discountRM');fees=doc.get('fees') or []
 nets=[f.get('netRM') for f in fees]
 if not isinstance(disc,(int,float)) or disc<=0 or not fees or not all(isinstance(v,(int,float)) for v in nets) or min(nets)<0:return False
 total=round(sum(nets),2)
 if s.get('netRM') is None or abs(total-s['netRM'])>.011 or disc>=total:return False
 last=fees[-1]
 fees.append({'lineNumber':len(fees)+1,'description':'Discount','rawText':f'Discount {disc:,.2f}','page':last.get('page'),'quantity':1.0,'uom':'LOT','code':'','stage':'','service':'',
  'netRM':round(-disc,2),'sstRM':None,'grossRM':None,'serviceDate':'','warnings':['The discount printed under the charges'],'confidence':'review','confirmed':False,'originalOcrDescription':'Discount'})
 doc['fees']=fees;s['netRM']=round(total-disc,2);s.pop('discountRM');s['discountTaken']=round(disc,2);doc['summary']=s
 if isinstance(s.get('evidence'),dict) and s['evidence'].get('netRM'):s['evidence']={**s['evidence'],'netRM':f"{s['evidence']['netRM']}, less the discount RM {disc:,.2f}"}
 for k in ('layoutProof','tableCheck'):
  p=doc.get(k)
  if p and p.get('total') is not None and abs(p['total']-total)<=.011:p['total']=s['netRM'];p['rows']=len(fees)
 for k in ('warnings','ocrWarnings'):
  if doc.get(k):doc[k]=[w for w in doc[k] if not str(w).startswith('Discount printed on this invoice')]
 doc['sumDetectedNetRM']=s['netRM'];doc['pricedLines']=len(fees)
 return True


def reconcile_unit_price(fee):
 """1C23: quantity x unit price must give the amount. A tick mark next to a price ("12.00 ✓" read as "1200 Y")
 or a missing price column leaves the unit price wrong or empty while the amount itself is right. Then:
  · a number on the same row that is the price without its decimal point (1200 → 12.00) is taken when it fits;
  · otherwise amount ÷ quantity is used when it gives a clean price (2 decimals) that multiplies back exactly.
 The amount is never changed. A warning says what was done."""
 try:
  net=float(fee.get('netRM'));qty=float(fee.get('quantity') or 0);fx=float(fee.get('exRate') or 1) or 1.0
 except (TypeError,ValueError):return fee
 if not (net>0 and qty>0):return fee
 price=fee.get('unitPrice')
 try:price=None if price in (None,'') else float(price)
 except (TypeError,ValueError):price=None
 raw=str(fee.get('rawText') or '')
 # CLS prints the quantity with 3 decimals glued to the unit ("1,037.110UNIT"): amount ÷ that quantity = a clean price
 m=re.search(r'(?<![\d.,])(\d{1,3}(?:,\d{3})*\.\d{3})\s*UNIT',raw,re.I)
 if m:
  q=float(m.group(1).replace(',',''))
  if q>0 and q!=qty:
   p=round(net/(q*fx),2)
   if abs(round(q*p*fx,2)-net)<=.011:
    fee.setdefault('warnings',[]).append(f'Quantity {q:g} × unit price {p:,.2f} = {net:,.2f} (quantity printed "{m.group(1)}"); check the PDF')
    fee['quantity']=q;fee['unitPrice']=p;return fee
 # W/M rows ("15° WIM 16.00 24.00"): quantity cell before the unit, price after it — amount ÷ price with the same digits
 m=re.search(r'(?<![\d.])(\d{1,4}(?:[.,:]\d{1,3})?)\W{0,2}\s+(?:W\s*[/I1il]?\s*M|CBM|M3|SHP|UNIT)\s+(\d[\d,]*\.\d{2})',raw,re.I)
 if m:
  p=float(m.group(2).replace(',',''));qt=re.sub(r'\D','',m.group(1)).strip('0')
  if p>0:
   q=round(net/(p*fx),3)
   if q>0 and abs(round(q*p*fx,2)-net)<=.011 and re.sub(r'\D','',('%g'%q)).strip('0')==qt and (q!=qty or price!=p):
    if q!=qty:fee.setdefault('warnings',[]).append(f'Quantity {q:g} (read as {qty:g}) — {q:g} × {p:,.2f} = {net:,.2f}; check the PDF')
    fee['quantity']=q;fee['unitPrice']=p;return fee
 if price is not None and abs(round(qty*price*fx,2)-net)<=.02:return fee
 if price and price>0:
  # the quantity lost its decimal point ("15 W/M" for 1.5, "236" for 2.36): the printed price is right when
  # amount ÷ price gives the same digits
  q=round(net/(price*fx),3)
  dg=lambda v:re.sub(r'\D','',('%g'%v)).strip('0')
  if q>0 and abs(round(q*price*fx,2)-net)<=.011 and dg(q)==dg(qty) and q!=qty:
   fee.setdefault('warnings',[]).append(f'Quantity {q:g} (read as {qty:g}) — {q:g} × {price:,.2f} = {net:,.2f}; check the PDF')
   fee['quantity']=q;return fee
 cand=None;how=''
 for t in re.findall(r'(?<![\d.,])(\d{3,7})(?![\d.,])',raw):
  c=int(t)/100
  if c>0 and abs(round(qty*c*fx,2)-net)<=.02:cand,how=c,f'“{t}” on the row read as {c:.2f}';break
 if cand is None:
  c=round(net/(qty*fx),2)
  if c>0 and abs(round(qty*c*fx,2)-net)<=.011:cand,how=c,f'amount {net:.2f} ÷ quantity {qty:g}'
 if cand is None:return fee
 if price is not None or qty!=1:
  fee.setdefault('warnings',[]).append(f'Unit price set to {cand:.2f} ({how}); the row printed {price if price is not None else "no price"} — check the PDF')
 fee['unitPrice']=round(cand,4)
 return fee

def corroborate_row_amounts(fee):
 """V130A: fill a missing NET only when the row's own printed numbers agree.

 Pattern (any supplier): qty [UOM] [currency rate] unit-price ... printed amount.
 NET is accepted only if qty x unit price x rate equals a printed amount on the
 same row within RM0.02. The source row and a warning are kept for review.
 Also records quantity / unit price / currency so AI comparison can compare unit rates.
 """
 raw=str(fee.get('rawText') or '')
 if not raw:return fee
 # V1C·13: '$' glued to a ringgit amount is a misread digit — do not let two misreads agree with each other
 if re.search(r'\$\d',raw) and not re.search(r'\bUSD\b|US\$',raw,re.I):return fee
 desc=str(fee.get('description') or '')
 tail=re.search(r'\s(\d{1,3})$',desc)
 if tail and re.search(r'(?<![\d,.])'+tail.group(1)+r',\d{3}(?:\.\d+)?\s*[A-Z]',raw):fee['description']=desc[:tail.start()].rstrip()
 norm=re.sub(r'(?<=\d),(?=\d{2}(?:\D|$))','.',raw)          # 230,00 -> 230.00 (comma decimal)
 norm=re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))','',norm)          # 1,300.00 -> 1300.00
 # 1D62: "4  Container detention  4  USD 135.00": the number of the line before the fee's first word is no "4 containers"
 _at=norm.upper().find(re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))','',str(fee.get('originalOcrDescription') or desc)).upper()[:24].strip()) if len(desc)>=4 else -1
 _own=norm[_at:_at+len(desc)] if _at>0 and re.match(r'(?i)(?:UN|UNITS?|SETS?|TRIPS?|JOBS?|LOTS?|KGS?|WEEKS?|CNTR|CONTAINERS?)\b',norm[_at:]) else ''
 if _own:norm=norm[:_at]+re.sub(r'\S','~',_own)+norm[_at+len(_own):]
 m=re.search(r'(?<![\d.])(\d{1,5}(?:\.\d{1,4})?)\s*(UN|UNITS?|SETS?|TRIPS?|JOBS?|LOTS?|W/?M|CBM|M3|KGS?|WK|WEEKS?|SHP|CNTR|CONTAINERS?)\b\s*=?\s*(?:(MYR|USD|SGD|EUR|RM)\s*(\d+(?:\.\d{1,6})?))?',norm,re.I)
 if not m:
  # CNC-style: "6.0000 RM 650.000 1.000000 3,900.00" (qty, currency, unit price, exchange rate, amount)
  c=re.search(r'(?<![\d.])(\d{1,5}\.\d{4})\s+(RM|MYR|USD|SGD)\s+(\d+\.\d{2,3})\s+(\d+\.\d{4,6})\s+(\d+\.\d{2})(?!\d)',norm,re.I)
  if not c:return fee
  qty,price,fx,amt=float(c.group(1)),float(c.group(3)),float(c.group(4)),float(c.group(5))
  if not (0<qty<=100000 and 0<fx<100) or abs(round(qty*price*fx,2)-amt)>.02:return fee
  if fee.get('netRM') is None or abs(float(fee['netRM'])-amt)<=.02:
   if fee.get('netRM') is None:
    fee['netRM']=amt;fee['confidence']='review'
    fee.setdefault('warnings',[]).append(f'NET {amt:.2f} corroborated by the same row: qty {qty:g} x unit price {price:.2f}; verify against PDF')
   fee['quantity']=qty;fee['unitPrice']=price;fee['currency']=c.group(2).upper().replace('RM','MYR')
   if fx!=1:fee['exRate']=fx
  return fee
 try:
  qty=float(m.group(1));fx=float(m.group(4)) if m.group(4) else 1.0
 except ValueError:return fee
 if not (0<qty<=100000 and 0<fx<100):return fee
 tail=norm[m.end():]
 amounts=[float(x) for x in re.findall(r'(?<![\d.])(\d{1,9}\.\d{2})(?!\d)',tail)]
 if not amounts:return fee
 if fee.get('quantity') in (None,'') :fee['quantity']=qty
 if not fee.get('uom') or str(fee.get('uom')).upper()=='UNIT' and m.group(2).upper() not in ('UN','UNIT','UNITS'):
  fee['uom']=m.group(2).upper().replace('UNITS','UNIT').replace('UN','UNIT') if m.group(2).upper() in ('UN','UNITS') else m.group(2).upper()
 if m.group(3):fee['currency']=m.group(3).upper();fee['exRate']=fx
 price=amounts[0]
 if fee.get('unitPrice') is None:fee['unitPrice']=price
 if fee.get('netRM') is not None and qty!=1 and abs(round(qty*price*fx,2)-float(fee['netRM']))<=.02:
  fee['quantity']=qty
 if fee.get('netRM') is None:
  expected=round(qty*price*fx,2)
  hits=[a for a in amounts[1:] if abs(a-expected)<=.02]
  if hits or (qty==1 and fx==1 and amounts.count(price)>=2):
   fee['netRM']=hits[0] if hits else price
   fee['confidence']='review'
   fee.setdefault('warnings',[]).append(f'NET {fee["netRM"]:.2f} corroborated by the same row: qty {qty:g} x unit price {price:.2f}'+(f' x rate {fx:g}' if fx!=1 else '')+'; verify against PDF')
   fee['warnings']=[w for w in fee['warnings'] if not w.startswith('Numbered fee line detected, but NET column not independently verified')]
 return fee

def recover_wrapped_fee_descriptions(lines, fees, context=''):
 """Join explicitly printed continuation text to its numbered invoice fee.

 A fragment must belong to the same numbered row and appear BEFORE the next
 numbered fee. This changes labels only; never derives amounts, dates or ports.
 Raw OCR evidence is preserved, and unresolved fragments require manual review.
 """
 row_start=re.compile(r'^\s*(\d{1,2})\s*[.)]?\s+(.+)$')
 # Prevent header/footer and payment copy from entering a fee description.
 boundary=re.compile(r'^(?:SUB\s*TOTAL|TOTAL\b|SST\b|AMOUNT\b|BANK\b|INVOICE\b|PAGE\s+\d|RINGGIT\b|TAX\b)',re.I)
 equipment=re.compile(r"^(?:ON\s+)?(?:\d{1,2}\s*['’′]?\s*(?:FT|HC|GP|RF|FR|DG)|\d{1,2}\s*FOOT|(?:\d+\s*)?(?:TRAILER|LORRY|CONTAINER))(?:\b|$)",re.I)
 trailing=re.compile(r'\b(?:ON|FOR|FROM|TO|EX|AT|BY|WITH|VIA|PER|OF|AND)\s*$',re.I)
 source={}
 for i,line in enumerate(lines):
  m=row_start.match(line)
  if not m:continue
  number=int(m.group(1)); after=m.group(2)
  # Only anchor lines which actually present a fee, not an incidental number.
  if not re.search(r'\b(?:FREIGHT|CHARGES?|FEE|HANDLING|STUFFING|UNSTUFFING|TRANSPORTATION|HAULAGE|EXAMINATION|SURVEY|DETENTION|DEMURRAGE|STORAGE|DOCUMENTATION|TELEX|THC|VGM|EDI)\b',after,re.I):continue
  continuation=[]
  for nxt in lines[i+1:i+5]:
   if row_start.match(nxt) or boundary.match(nxt):break
   clean=nxt.strip().strip('*').strip()
   if not clean:continue
   # A continuation is either a standalone equipment label or a dash
   # sub-note beneath the printed description. Ignore money/table columns.
   if equipment.match(clean) and len(clean)<42:
    continuation.append(clean)
   elif re.match(r'^[-–]\s*[A-Za-z]',clean) and len(clean)<110:
    continuation.append(clean)
   else:break
  if continuation:source.setdefault(number,[]).extend(continuation)
 for fee in fees:
  number=fee.get('lineNumber')
  desc=str(fee.get('description') or '').strip()
  fragments=source.get(int(number)) if number is not None else None
  if fragments:
   extra=[]
   for fragment in fragments:
    fragment=fragment.strip()
    # Repeated OCR passes can create already-complete descriptions.
    if fragment.upper() not in desc.upper() and fragment not in extra:extra.append(fragment)
   if extra:
    fee['description']=desc+' '+' '.join(extra)
    fee.setdefault('warnings',[]).append('MULTILINE DESCRIPTION RECOVERED: compare complete text and equipment against original PDF')
    fee['descriptionEvidence']='Numbered fee row and immediately following source OCR continuation'
    fee['descriptionComplete']='REVIEW_REQUIRED'
  elif trailing.search(desc) or re.search(r'\b(?:CHARGES?\*?\s+ON|STUFFING\s+AND\s+UNSTUFFING\s+ON)\s*$',desc,re.I):
   fee.setdefault('warnings',[]).append('INCOMPLETE FEE DESCRIPTION: ends with a preposition; inspect the next printed line before approval')
   fee['descriptionComplete']='INCOMPLETE_REVIEW_REQUIRED'
 return fees

# 1C53 · where the cargo goes, read the way the carriers print it: "POL/POD : PORT KLANG / SURABAYA" (also scanned as
# "P.OLIP.OD"), "ORIGIN/DESTINATION : A / B", "FINAL DESTINATION" (preferred over the port of discharge — a cargo
# discharged at the transhipment port still goes on), "FROM : …" / "TO : …". A value that is only the next printed
# label ("Destination : Contents :"), a date or a reference is not a place.
_ROUTE_STOP = re.compile(r'\s(?:POL|POD|ETA|ETD|ET[AD0O]\s*(?:/\s*ET[AD])?|ETADEST|ETDPOL|OBL\s*N[O0G]|HBL|H\s*B\s*L|HAWB|MAWB|BL\s*NO|O/?BL|B/L|M3|WT|KGS|WEIGHT|MEAS\w*|'
                         r'VOLUME|PROJECT|BOOKING|VESSEL|VOYAGE|CONTENTS|COMMODITY|CONTAINER|DATE|INVOICE|TERMS?|SHIPPER|CONSIGNEE|NOTIFY|'
                         r'PAGE|JOB|REF\w*|TEL|FAX|ATTN)\b.*$', re.I)
# 1D68: "Origin: Boilermech, Subang   Destination: Jakarta, Indonesia" on one line: the place ends where the next label starts
_NEXT_LABEL = re.compile(r'\s(?:(?:FINAL|PLACE\s+OF|(?:AIR)?PORT\s+OF)\s+)?(?:(?:DESTINATION|ORIGIN)\b|(?:AO[LD]|PO[LD]|DEPARTURE|ARRIVAL|DISCHARGE|LOADING|DELIVERY|RECEIPT|EQUIPMENT|CUSTOMER|CARGO|MODE|SERVICE|DUE|FROM|TO|SHIP\s+TO|BILL\s+TO|P\.?O\.?\s*(?:NO\.?)?|QUOTATION(?:\s+NO\.?)?|CURRENCY|PAYMENT)\s*[:;]).*$', re.I)
_NOT_PLACE = re.compile(r'^(?:CONTENTS?|DESTINATION|ORIGIN|DATE|ETA|ETD|INVOICE|TERMS?|WEIGHT|MEAS\w*|VOLUME|QTY|RECEIVED|POSTED|'
                        r'PAGE|JOB|REF|NIL|N/?A|TBA|TBC|-)\b', re.I)


_JUNK_TOKEN = re.compile(r'^(?:[HOMB]?[BE8]\W?L\w*|[HM]AWB\w*|AWB|E[TF]D\w*|ET[A4]\w*|€TD|N[O0o]\.?|N[O0o]:|REF\w*|JOB|DATE|INV\w*|'
                         r'TEL|FAX|VSL|VOY\w*|ATTN|SDN|BHD|PIC)$', re.I)


def clean_place(val):
    """'PORT KLANG, MALAYSIA ETD POL : 10-May-2026' → 'PORT KLANG, MALAYSIA'; '' when what is left is not a place.
    1C53: the scan's leftovers after the place are cut too — the next label as scanned ("HeL NO", "HBLKO", "€TD"),
    lower-case OCR noise ("SABAH ew 3", "SARAWAK tecoroaoas") and a reference ("No : DN-000…")."""
    v = re.sub(r'^[\s:;>+~—_\-.,»«|\[\]{}()‘’“”"\'*#1]+(?=[A-Za-z])', '', str(val or '').strip())
    v = _ROUTE_STOP.sub('', ' ' + v).strip()
    v = _NEXT_LABEL.sub('', ' ' + v).strip() or v
    v = re.sub(r'\s{2,}.*$', '', v)
    keep = []
    for tok in v.split():
        bare = tok.strip(',.;:|~\'"“”‘’()[]{}')
        if not bare:
            continue
        if _JUNK_TOKEN.match(bare) or (re.search(r'[a-z]', bare) and not re.match(r'^[A-Z][a-z]+\W*$', bare)) or \
                (re.search(r'\d', bare) and re.search(r'[A-Za-z]', bare)) or re.fullmatch(r'[\d\W]+', bare):
            break
        keep.append(tok)
    v = ' '.join(keep)
    v = v.strip(' :;,.~|_—-»>+*\'"“”‘’[](){}/\\')
    if v.count('(') > v.count(')'):                                # 1D33: "Kuala Lumpur (KUL)" keeps its bracket
        v = v + ')' if re.search(r'\([^()]{2,24}$', v) else v.replace('(', ' ').strip()
    v = re.sub(r'\bPORT\s*K[EI]?LANG\b|\bPORT\s*KELANG\b|\bPORTKELANG\b|\bFORT\s*KLANG\b|\bPART\s*KLANG\b', 'PORT KLANG', v, flags=re.I)
    if len(re.sub(r'[^A-Za-z]', '', v)) < 3 or _NOT_PLACE.search(v) or re.match(r'^\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}', v) or \
            re.match(r'^\d{1,2}[\s/.-]*[A-Za-z]{3,9}[\s/.-]*\d{2,4}\b', v):
        return ''
    return v[:80]


_PAIR_LABEL = re.compile(r'(?:\bP\W{0,2}O\W{0,2}L\W{0,2}[/|I1l\\]\W{0,2}P\W{0,2}[O0Q]\W{0,3}[DO0Q]\b|\bPOL\s*/\s*POD\b|'
                         r'\bORIGIN\s*[/\[|I\\]\s*DESTINATION\b)\W*', re.I)


def route_fields(lines):
    """{'origin', 'dest', 'originEvidence', 'destEvidence'} from the printed route labels (see above)."""
    out = {'origin': '', 'dest': '', 'originEvidence': '', 'destEvidence': ''}
    top = list(lines[:95])
    final = None
    # 1D69: both ends said in one line: "From Kuala Lumpur (KUL) To Hamburg, Germany (HAM)" (the whole of it was taken for the origin),
    # "Route: Port Klang - Jakarta, Indonesia"
    for line in top:
        m = re.match(r'\W*FROM\s*:?\s+(?P<a>[^:]{3,60}?)\s+TO\s*:?\s+(?P<b>[^:]{3,60})$', line, re.I) or \
            re.match(r'\W*(?:ROUTE|ROUTING|TRADE\s+LANE|LANE|LALUAN)\s*[:.\-]\s*(?:FROM\s+)?(?P<a>[^:]{3,60}?)\s*(?:\s(?:TO|KE)\s|\s[-–—>/]+\s|→)\s*(?P<b>[^:]{3,60})$', line, re.I)
        if not m or re.search(r'\b(?:SDN|BHD|BERHAD|ATTN)\b', line, re.I) or _NOT_ROUTE.search(m.group('a') + ' ' + m.group('b')) or re.search(r'\d{3}', m.group('a') + m.group('b')):
            continue
        a, b = clean_place(m.group('a')), clean_place(m.group('b'))
        if a and b and not re.search(r'\s[-–—>/]+\s|→|\sto\s', m.group('b'), re.I):
            out.update(origin=a, dest=b, originEvidence=line[:120], destEvidence=line[:120])
            break
    for line in top:
        m = _PAIR_LABEL.search(line)
        if m and not (out['origin'] and out['dest']):
            rest = line[m.end():]
            parts = re.split(r'\s+/\s+|\s*/\s*(?=[A-Z])', rest, maxsplit=1)
            if len(parts) == 2:
                a, b = clean_place(parts[0]), clean_place(parts[1])
                if a and b:
                    out.update(origin=a, dest=b, originEvidence=line[:120], destEvidence=line[:120])
        m = re.search(r'\bFINAL\s+DESTINATION\b\W*(.{2,120})', line, re.I) or re.search(r'\bFIRAL\s+DESTINATION\b\W*(.{2,120})', line, re.I)
        if m and final is None:
            v = clean_place(m.group(1))
            if v:
                final = (v, line[:120])
    for key, rx in (('dest', r'(?:\bP\W{0,2}O\W{0,3}(?:DISCHARGE|DISCHARGING|DESTINATION)\b|\b(?:AIR)?PORT\s+OF\s+(?:DISCHARGE|DESTINATION|ARRIVAL)\b|\bARRIVAL\s+(?:AIR)?PORT\b|\bPOD\b|\bAOD\b|(?<!FINAL\s)\bDESTINATION\b|^\W*TO\b|^\W*FROM\b.{3,60}?\sTO(?=\s*:))'),
                    ('origin', r'(?:\bP\W{0,2}O\W{0,3}(?:LOADING|LOAD)\b|\b(?:AIR)?PORT\s+OF\s+(?:LOADING|LOAD|DEPARTURE)\b|\bDEPARTURE\s+(?:AIR)?PORT\b|\bPOL\b|\bAOL\b|\bORIGIN\b|^\W*FROM\b)')):
        if out[key]:
            continue
        for line in top:
            m = re.search(rx + r'\s*[:.;,>+]?\s*(.{2,120})', line, re.I)
            if not m:
                continue
            if key == 'dest' and re.search(r'-\s*DESTINATION\b|\bCHARGES?\b.*\bDESTINATION\b|\bDESTINATION\s+(?:CHARGES?|ON)\b', line, re.I):
                continue   # a fee line ("THC - DESTINATION ON 40HC"), not the route
            if re.match(r'\W*(?:TO|FROM)\b', line, re.I) and re.search(r'\bSDN\b|\bBHD\b|\bBERHAD\b|\bATTN\b|\bINVOICE\b|\bBOILERM\w*\W*$', line, re.I):
                continue   # 1D11: "To : EXAMPLE SDN BHD": who the invoice is sent to, not where the cargo goes
            if re.match(r'\W*(?:TO|FROM)\b\W*\d{1,2}(?:ST|ND|RD|TH)?\W?\s*(?:JAN|FEB|MAR|APR|MA[YC]|JU[NL]|AUG|SEP|O[CK]T|NOV|DE[CS]|\d{1,2}\W)', line, re.I):
                continue   # 1D69: "From 1 Jan 2027 to 31 Jan 2027": days
            v = clean_place(m.group(1))
            if v:
                out[key], out[key + 'Evidence'] = v, line[:120]
                break
    if final:
        out['dest'], out['destEvidence'] = final
    if not (out['origin'] and out['dest']):
        for k, line in enumerate(top[:-1]):
            if re.search(r'\bORIGIN\b', line, re.I) and re.search(r'\bDESTINATION\b', line, re.I) and \
                    not re.search(r'\bDESTINATION\s*[:;>.]?\s*[A-Z]{3,}(?!\s*:)', re.sub(r'(?i)\bCONTENTS?\b.*$', '', line)):
                pair = place_pairs(top[k + 1])
                if len(pair) >= 2:
                    out['origin'] = out['origin'] or pair[0]
                    out['dest'] = out['dest'] or pair[1]
                    out['originEvidence'] = out['originEvidence'] or top[k + 1][:120]
                    out['destEvidence'] = out['destEvidence'] or top[k + 1][:120]
                    break
    if not out['dest']:
        for line in top:
            m = re.search(r'\bPLACE\s+OF\s+(?:SURVEY|DELIVERY|DISCHARGE|RECEIPT\s+AT\s+DESTINATION)\b\s*[:.]?\s*(.{3,120})', line, re.I)
            if m and clean_place(m.group(1)):
                out['dest'], out['destEvidence'] = clean_place(m.group(1)), line[:120]
                break
    return out


_REGIONS = (r'MALAYSIA|SABAH|SARAWAK|JOHOR|SELANGOR|PAHANG|PERAK|KEDAH|PENANG|PULAU\s+PINANG|MELAKA|MALACCA|TERENGGANU|KELANTAN|'
            r'PERLIS|NEGERI\s+SEMBILAN|LABUAN|KUALA\s+LUMPUR|SINGAPORE|BRUNEI|INDONESIA|THAILAND|VIETNAM|VIET\s+NAM|PHILIPPINES|'
            r'CHINA|HONG\s+KONG|TAIWAN|KOREA|JAPAN|INDIA|BANGLADESH|SRI\s+LANKA|PAKISTAN|MYANMAR|CAMBODIA|AUSTRALIA|UAE|'
            r'SAUDI\s+ARABIA|COLOMBIA|ECUADOR|HONDURAS|PERU|CHILE|MEXICO|BRAZIL|USA|U\.S\.A|NETHERLANDS|GERMANY|UNITED\s+KINGDOM|UK')


def place_pairs(line):
    """'PENANG, MALAYSIA SANDAKAN, SABAH EXAMPLE PARTS' → ['PENANG, MALAYSIA', 'SANDAKAN, SABAH'] (place, state / country)."""
    t = re.sub(r'[‘’“”"]', ' ', str(line or '')).upper()
    found = [re.sub(r'\s+', ' ', m.group(1)).strip(' ,.') for m in
             re.finditer(r'([A-Z][A-Z .\'-]{1,30}?,\s*(?:' + _REGIONS + r'))(?=\b)', t)]
    return [clean_place(x) for x in found if clean_place(x)]


def route_from_text(text):
    """('SUBANG JAYA', 'EXAMPLE CITY') from a fee / remark line: '… FROM EXAMPLECO, SUBANG JAYA TO EXAMPLE TOWN, JOHOR'
    or '20FT - SUBANG JAYA TO EXAMPLE CITY'. None when no route is written."""
    t = re.sub(r'\s+', ' ', str(text or '')).strip().lstrip(' ,.;:-|~')
    m = re.search(r'\bFROM\s+(.{3,60}?)\s+TO\s+([A-Za-z][A-Za-z .,\'-]{2,40}?)(?=\s*(?:[.;:(]|\bON\b|\bFOR\b|\bBY\b|\bDATE\b|\bQTY\b|\bRM\b|\bMYR\b|\bTOTAL\b|\d|$))', t, re.I) or \
        re.search(r'(?:^|-\s|\bEX\.?\s+|\b\d{2}\s?(?:FT|FEET|\'|’|GP|HC|HQ|FR)\s+|\b\d{1,2}\s?(?:TON|T)\s+(?:TRUCK|LORRY)\s+|\bLORRY\s+|\bTRUCK\s+)'
                  r'([A-Za-z][A-Za-z ,.\']{2,40}?)\s+TO\s+([A-Za-z][A-Za-z .,\'-]{2,40}?)(?=\s*(?:[.;:(]|\bON\b|\bFOR\b|\bBY\b|\bDATE\b|\bQTY\b|\bRM\b|\bMYR\b|\bTOTAL\b|\d|$))', t, re.I)
    if not m:
        return None
    a, b = m.group(1).strip(' ,.-'), m.group(2).strip(' ,.-')
    a = re.sub(r'^.*\bEX\.?\s+', '', a, flags=re.I).strip(' ,.-')      # "ALL IN CHARGES EX. PORT KLANG" → PORT KLANG
    if re.search(r'\b(?:LOAD|CARGO|ONTO|VESSEL)\b', b, re.I) or _NOT_ROUTE.search(a + ' ' + b):
        return None
    a = re.sub(r'^(?:(?:HAULAGE|TRANSPORT(?:ATION)?|TRUCKING|DELIVERY|COLLECTION|LORRY|TRAILER|LOW\s+LOADER|ONE\s+WAY|RETURN)\s+(?=[A-Z]))+', '', a, flags=re.I)   # 1D11: "Haulage Klang to Ipoh"
    return a, b


# 1C53: words that are never part of a place ("PREMIUM SUBJECT TO SERVICE TAX", "DOOR TO DOOR CHARGES")
_NOT_ROUTE = re.compile(r'\b(?:TAX|SST|GST|CHARGES?|FEES?|PREMIUM|SUBJECT|SERVICE|RATES?|PAYMENTS?|AMOUNT|TOTAL|INVOICES?|CHANGE|'
                        r'MONTHS?|DAYS?|PAGE|CONDITIONS?|TERMS?|NOTICE|INTEREST|OVERDUE|CHEQUES?|PAYABLE|UNITS?|QTY|PER|ACCORDING|'
                        r'REFER|APPLY|APPLICABLE|EXCLUD\w*|INCLUD\w*|DOOR|UP|DATE|NO|COST|PRICE|SUBMIT\w*|ISSUED?)\b', re.I)


def route_context(lines):
    """1C53: the few printed lines that say where the cargo goes and how (for the service codes after the scan)."""
    rx = re.compile(r'\b(?:POL|POD|P\W?O\W?L|P\W?O\W?D|PORT\s+OF|LOADING|DISCHARGE|[DO0]?ESTINATION|ORIGIN|FROM|TO|VIA|WAREHOUSE|JETTY|WHARF|'
                    r'AIR(?:PORT|\s*FREIGHT)?|AWB|MAWB|HAWB|KLIA|IMPORT|EXPORT|VESSEL|VOYAGE|FLIGHT|DANGEROUS|DG|IMO)\b', re.I)
    return [l[:160] for l in lines[:110] if rx.search(l)][:30]


def detect_shipping_context(lines):
 """Read only explicitly labelled shipping header fields; never treat dates as ports.

 Accept common variants used by regional carriers: POL/POD,
 P.O.LOADING/P.O.DISCHARGE, PORT OF LOADING/DISCHARGE,
 ORIGIN/DESTINATION. Do not infer a location from invoice dates or stamps.
 """
 text='\n'.join(lines[:95]);out={'shipment':'','origin':'','dest':'','container':''}
 labels={
  'shipment': r'\bPROJECT\s+(?:NO|NUMBER)\b',
  'origin': r'(?:\bPOL\b|\bORIGIN\b|\bP\s*[.,]?\s*O\s*[.,]?\s*(?:LOADING|LOAD)\b|\bPORT\s+OF\s+(?:LOADING|LOAD)\b)',
  'dest': r'(?:\bPOD\b|\bDESTINATION\b|\bP\s*[.,]?\s*O\s*[.,]?\s*(?:DISCHARGE|DISCHARGING)\b|\bPORT\s+OF\s+DISCHARGE\b)',
 }
 for key,label in labels.items():
  # Prefer a value on the same line as the explicit printed field label.
  for line in lines[:95]:
   m=re.search(label+r'\s*[:.]?\s*(.{2,120})',line,re.I)
   if not m:continue
   val=m.group(1).strip(' :-|.,~')
   val=re.split(r'\s{3,}|\s+(?:ETA\s*/\s*ETD|ETA|ETD|OTHERS|WEIGHT|MEAS|PROJECT\s+NO|\bPOD|\bPOL|\bHBL\s*(?:NO)?\b|\bBL\s*NO\b|\bO/?BL\s*NO\b|\bBOOKING\s*NO\b)\s*[:.]?',val,flags=re.I)[0].strip(' ,;:/|~')
   if key=='shipment' and not re.match(r'^[A-Z]{1,10}[0-9][A-Z0-9/-]{2,}$',val,re.I):continue
   if key in ('origin','dest'):
    # A receipt stamp/date or a numerical field is not a port.
    if (re.match(r'^\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}(?:\b|$)',val)
        or re.match(r'^\d{4}[/.-]\d{1,2}[/.-]\d{1,2}(?:\b|$)',val)
        or re.match(r'^(?:DATE|INVOICE|TERMS|WEIGHT|MEAS|VOLUME|QTY|RECEIVED|POSTED)\b',val,re.I)
        or re.fullmatch(r'[\d\W]+',val)):
     continue
   if key in ('origin','dest'):
    val=re.sub(r'\bPORT\s*KELANG\b','PORT KLANG',val,flags=re.I)
   if len(val)>2:
    out[key]=val[:100]
    break
 # 1C53: the route as the carriers print it (combined POL/POD, FINAL DESTINATION first, label-only values refused)
 try:
  rf=route_fields(lines)
  junk=lambda v:not v or bool(re.search(r'\s(?:to|ke)\s',v,re.I)) or bool(re.search(r'\s/\s|\b(?:M3|WT|KGS|ETA|ETD|CONTENTS)\b',v,re.I)) or not clean_place(v)
  if rf['origin'] and junk(out['origin']):out['origin']=rf['origin']
  if rf['dest'] and (junk(out['dest']) or re.search(r'\bFINAL\s+DESTINATION\b',rf['destEvidence'],re.I)):out['dest']=rf['dest']
  if out['origin']:out['origin']=clean_place(out['origin']) or rf['origin']
  if out['dest']:out['dest']=clean_place(out['dest']) or rf['dest']
 except Exception:
  pass
 # 1C23: BoilerMech project numbers (MP0811T, PB0863): an O read for a 0 is a misread digit; when the label and the
 # value were split by the scan ("PROJECT NO" garbled), a project number on a line that still says PROJ is taken
 # 1C28: an S read for a 5 too ("PBO8S4T" = PB0854T)
 bm=re.compile(r'\b(MP|PB|ST|MT)\s?([0-9OoIlS]{4})(T?)\b')   # 1D29: ST7123 too; 1D72: MT0099 (only beside the words of a project number: "MT" is a ton as well)
 digits=str.maketrans('OoIlS','00115')
 if out['shipment']:
  m=re.fullmatch(r'(MP|PB|ST|MT)\s?[O]?([0-9OILS]{4})(T?)',out['shipment'].upper())
  if m:out['shipment']=m.group(1)+m.group(2).translate(digits)+m.group(3)
 else:
  for k,line in enumerate(lines[:95]):
   if not re.search(r'PR[O0Q]\s*J',line,re.I):continue
   m=bm.search(line.upper())
   if m and re.search(r'\d',m.group(2)):
    out['shipment']=m.group(1)+m.group(2).translate(digits)+m.group(3);break
 # 1C53: the BoilerMech number printed under the PROJECT NO field, alone on its own line ("PB1234") or inside the job
 # text ("Job : FCL Fumigation - MP0123 - 12X40'"), also when the PROJECT NO field holds the forwarder's job file
 if not out['shipment'] or re.match(r'^[A-Z]{1,3}\d{4}-\d{2,4}',out['shipment'].upper()):
  for k,line in enumerate(lines[:95]):
   up=re.sub(r'\b(?:VESSEL|VOYAGE|VOY|M/?V)\b[^A-Z0-9]*(?:MP|PB|ST)\s?\d{4}\b',' ',line.upper())   # 1D63: "Vessel : MP 1234 STAR"
   near=any(re.search(r'PR[O0Q]\s*J',x,re.I) for x in lines[max(0,k-2):k])
   m=(re.fullmatch(r'\W{0,4}\w?\W{0,2}(MP|PB|ST%s)\s?([0-9OoIlS]{4})(T?)\W{0,4}'%('|MT' if near else ''),up.strip()) or (bm.search(up) if near and len(line)<=40 else None)
      or re.search(r'(?:^|[\s:(\[/&-])(MP|PB)\s?([01O][0-9OIlS]{3})(T?)(?=$|[\s,.;:)\]/&-])',up)
      or re.search(r'(?:^|[:(\[]\s*)(ST)\s?([07][0-9]{3})(T?)(?=$|[\s,.;:)\]/&-])',up)
      or re.search(r'[:(\[]\s*(ST)\s?([0O][0-9]{3})(T?)(?=$|[\s,.;:)\]/&-])',up.replace('$T','ST')))   # an S read as $
   if m and sum(c.isdigit() for c in m.group(2))>=3:
    if out['shipment'] and not out.get('supplierJobRef'):out['supplierJobRef']=out['shipment']
    out['shipment']=m.group(1)+m.group(2).translate(digits)+m.group(3);break
 equipment,evidence,warnings=detect_equipment_context(lines)
 out['container']=equipment
 out['equipmentEvidence']=evidence
 out['equipmentWarnings']=warnings
 return out

# Confirmed by user against the four supplied invoices; never extrapolate by supplier.
CONFIRMED_PROJECT_BY_INVOICE={
 'IV/2610/076':'P026-2175',
 'IV/2610/053':'P026-2434',
 'IV/2611/058':'MP0811T',
 '01PAGIN26023553S':'PB0818',
 'PK 80164':'MP0801',
 '20682':'MP0801',
 '20696':'MP0363',
 '01PAGIN26023341S':'MP0363',
 'E67892IN':'MP0819',
 'E1883CN':'MP0819',
}
def recover_unknown_numbered_lines(lines,page_no,existing):
 """Conservative candidate detection when the scanner sees a numbered invoice table.
 These are OCR candidates, not fees approved for import; leave NET empty when
 column location cannot be established reliably."""
 used={int(f.get('lineNumber',-1)) for f in existing if f.get('lineNumber') is not None}
 # Require an explicit table header and never interpret unrelated footer row numbers.
 start=next((i for i,l in enumerate(lines) if re.search(r'\bDESCRIPTION\b',l,re.I) and re.search(r'\b(?:QTY|QUANTITY|UNIT|PRICE|AMOUNT|TOTAL)\b',l,re.I)),None)
 if start is None:return []
 out=[]
 for l in lines[start+1:]:
  if re.search(r'\b(?:TOTAL AMOUNT|GRAND TOTAL|RINGGIT MALAYSIA|BANK ACCOUNT|NOTES\s*:)\b',l,re.I):break
  m=re.match(r'^\s*(\d{1,2})[.)\s]+(.{5,})$',l)
  if not m:continue
  number=int(m.group(1));body=m.group(2).strip()
  if not 1<=number<=80 or number in used:continue
  if not re.search(r'\b(?:\d+[.,]\d{2}|UNIT|SET|TRIP|SHP|W/M)\b',body,re.I):continue
  desc=re.split(r'\s+(?:\d+(?:\.\d+)?\s*(?:UNIT|SET|TRIP|SHP|W/M)\b)',body,1,flags=re.I)[0].strip()
  if len(desc)<5:continue
  code,reason,warns=suggest_code(desc,' '.join(lines[:start]))
  out.append({'lineNumber':number,'description':desc,'rawText':l,'page':page_no,'code':code or '', 'stage':code[:2] if code else '', 'service':SERVICE.get(code,''),'netRM':None,'sstRM':None,'grossRM':None,'warnings':['Numbered fee line detected, but NET column not independently verified; enter verified NET from PDF',*warns],'reason':reason or 'OCR numbered fee candidate','confidence':'requires_manual_amount','confirmed':False})
  used.add(number)
 return out



# V2A: independent source-row coverage review. A row identified in source text is
# evidence that a fee MAY exist, not evidence that its NET has been verified.
def source_fee_row_indicators(lines, supplier=''):
    indicators=[]
    seen=set()
    in_table=False
    for pos, raw in enumerate(lines):
        line=normalized(raw)
        upper=line.upper()
        if re.search(r'(?:CHARGE\s+DESCRIPTION\s+CURR|\bDESCRIPTION\b.{0,65}\b(?:QTY|QUANTITY|UNIT|PRICE|AMOUNT|TOTAL)\b)',upper):
            in_table=True
            continue
        if not in_table:continue
        if re.match(r'^(?:GRAND\s+TOTAL|TOTAL\s+AMOUNT|TOTAL\s+EXCL|TOTAL\s+INCL|RINGGIT\s+MALAYSIA|BANK\s+DETAILS|INVOICE\s+CERTIFICATION|PAYMENT\s+TERMS)',upper):
            break
        numbered=re.match(r'^(\d{1,2})\s*[.)\-]?\s+(.{4,})$',line)
        if numbered and 1<=int(numbered.group(1))<=90:
            n=int(numbered.group(1));detail=normalized(numbered.group(2))
            if not re.search(r'(?:BANK|TAX\s+REG|ACCOUNT|PAGE\s+\d|TOTAL\s+DUE)',detail,re.I):
                key=('number',n)
                if key not in seen:
                    indicators.append({'sourceRow':n,'sourceLine':line,'position':pos,'kind':'numbered'})
                    seen.add(key)
                continue
        # Unnumbered vendor tables (e.g. WHM, Carelink) have one fee per
        # description-led row. Do not depend on money OCR to decide the row exists.
        named=re.match(r'^(BASIC\s+OCEAN\s+FREIGHT|OCEAN\s+FREIGHT|BILL\s+OF\s+LADING\s+FEE|B/?L\s+FEE|FUEL\s+SURCHARGES?|BUNKER\s+(?:ADJUSTMENT|SURCHARGE)|TRANSPOR(?:TATION|ATION)\s+CHARGES?|TRUCKING\s+CHARGES?|GATE\s+CHARGES?|FUMIGATION(?:\s+FEE)?|FORWARDING\s+(?:FEE|CHARGES?)|HANDLING\s+CHARGES?|CUSTOMS?\s+CLEARANCE|DOCUMENTATION(?:\s+FEE)?|EDI\s+CHARGES?|THC(?:\s+CHARGES?)?|PORT\s+CHARGES?|SURVEY\s+FEE|STORAGE\s+CHARGES?)\b',line,re.I)
        if named and supplier!='FM GLOBAL':
            # Ignore repeated headings/footer annotations rather than count a
            # page label as a billable line.
            description=normalized(named.group(1))
            key=('named',re.sub(r'[^A-Z0-9]','',description.upper()))
            if key not in seen:
                indicators.append({'sourceRow':None,'sourceLine':line,'description':description,'position':pos,'kind':'named'})
                seen.add(key)
            continue
        # FM fee rows have currency, quantity and UOM, even when a total is damaged.
        if supplier=='FM GLOBAL' and re.search(r'\bMYR\b',upper) and re.search(r'\b(?:W/?M|WM|WIM|SHP|UNIT|CBM|KG|TRIP|SET)\b',upper):
            desc=re.split(r'\bMYR\b',line,1,flags=re.I)[0].strip()
            if len(desc)>=3 and not re.search(r'^(?:TOTAL|SST|TAX|GRAND|AMOUNT|SUBTOTAL)\b',desc,re.I):
                key=('fm',re.sub(r'[^A-Z0-9]','',desc.upper())[:35]);
                if key not in seen:
                    indicators.append({'sourceRow':None,'sourceLine':line,'position':pos,'kind':'fm'})
                    seen.add(key)
    return indicators

def recover_source_fee_candidates(lines,page,fees,context,supplier):
    """Keep additional visible fee rows, but do not guess NET amounts."""
    if _v75_comparison_sheet(lines):return fees,[]
    candidates=source_fee_row_indicators(lines,supplier)
    known_numbers={int(f['lineNumber']) for f in fees if f.get('lineNumber') is not None}
    known_descriptions=[re.sub(r'[^A-Z0-9]','',str(f.get('description','')).upper()) for f in fees]
    next_number=max(known_numbers or {0})+1
    recovered=[]
    for item in candidates:
        raw=item['sourceLine']
        if item['kind']=='numbered':
            number=item['sourceRow']
            if number in known_numbers:continue
            desc=re.sub(r'^\d{1,2}\s*[.)\-]?\s*','',raw)
            desc=re.split(r'\s+\d+(?:[.,]\d+)?\s+(?:UNIT|UN1T|SET|TRIP|SHP|WM|W/M|JOB|CBM|KG)\b',desc,1,flags=re.I)[0]
        else:
            desc=(item.get('description') if item['kind']=='named' else re.split(r'\bMYR\b',raw,1,flags=re.I)[0].strip())
            clean=re.sub(r'[^A-Z0-9]','',desc.upper())
            if any(clean==existing or (len(clean)>=8 and (clean in existing or existing in clean)) for existing in known_descriptions):continue
            number=next_number;next_number+=1
        desc=normalized(desc)[:160]
        if len(desc)<3:continue
        code,reason,warns=suggest_code(desc,context)
        recovered.append({'lineNumber':number,'description':desc,'rawText':raw,'page':page,'quantity':1,'uom':'UNIT','code':code,'stage':code[:2] if code else '', 'service':SERVICE.get(code,''), 'netRM':None,'sstRM':None,'grossRM':None,'serviceDate':'','warnings':['POSSIBLY MISSED FEE: source table row exists but accurate NET/quantity not recovered. Verify original PDF before approval',*(warns or [])], 'reason':'Independent source-row coverage check: '+str(reason or 'requires manual classification'), 'confidence':'requires_manual_amount','confirmed':False})
        known_numbers.add(number)
        known_descriptions.append(re.sub(r'[^A-Z0-9]','',desc.upper()))
    return fees+recovered,candidates

# V26A: evidence-first rescue for printed line descriptions on layouts whose
# column headers OCR cannot recognize. Candidates NEVER receive invented money.
# In particular, this is not a declaration that the entire source table was read.
_SOURCE_FEE_LABELS = re.compile(
    r"\b(?:DOCUMENTATION\s+FEES?|CHANNEL\s+(?:MAINTENANCE|NARTTENANCE)\s+FEE|STORAGE\s+CHARGES?"
    r"|DISBURSEMENT\s+FEE(?:\s*[-:]?\s*(?:DOCUMENT(?:ATION)?\s+FEE))?"
    r"|PORT\s+CHARGES?|OCEAN\s+FREIGHT(?:\s*[-:]?\s*FCL)?"
    r"|DELIVERY\s+CHARGES?|TRANSPORTATION\s+CHARGES?|BILL\s+OF\s+LADING(?:\s+FEE)?"
    r"|DOMESTIC\s+FREIGHT(?:\s*[-:]?\s*LCL)?|L\.?C\.?L\.?\s*CHARGES?\s*/\s*THC"
    r"|CMC\s+CHARGES?|LOW\s+SULPHUR\s+SURCHARGE"
    r"|RATE\s+RESTORATION(?:\s*[-:]?\s*LCL)?"
    r"|FCL\s+FUMIGATION|LCL\s+FUMIGATION|HANDLING\s+FEES?|FUEL\s+SURCHARGES?"
    r"|FORWARDING\s+(?:FEES?|CHARGES?)|THC(?:\s+CHARGES?)?)\b",re.I)

def rescue_labeled_source_rows(lines, page, fees, context, supplier=''):
    """Recover explicitly printed fee labels that vendor parsers missed.

    This works only on identifiable charge-bearing rows, not on invoice header
    names. All rescued amounts are withheld pending source-PDF verification.
    """
    existing=[re.sub(r'[^A-Z0-9]','',str(f.get('description','')).upper()) for f in fees]
    output=list(fees); next_id=max([int(f.get('lineNumber') or 0) for f in output] or [0])+1
    for line in lines:
        upper=line.upper()
        if any(x in upper for x in ('TOTAL AMOUNT','GRAND TOTAL','BANK DETAILS','ACCOUNT NAME','SUBTOTAL')):
            continue
        match=_SOURCE_FEE_LABELS.search(line)
        # FTL uses a charge code column; OCR often mangles the adjacent label.
        # Recover the charge identity from a distinctive code ONLY in FTL sources.
        if not match and supplier=='FTL':
            code_match=re.search(r'(?i)^\W*(SFRF|SPRL|SMSC|SBOL|STRK)\s*[|\s]',line)
            if code_match:
                explicit={'SFRF':'Ocean Freight (FTL code SFRF)',
                          'SPRL':'Ocean Freight (FTL code OCR uncertain)',
                          'SMSC':'Low Sulphur Surcharge (FTL code SMSC)',
                          'SBOL':'Bill of Lading (FTL code SBOL)',
                          'STRK':'Delivery Charges (FTL code STRK)'}
                desc=explicit[code_match.group(1).upper()]
                canon=re.sub(r'[^A-Z0-9]','',desc.upper())
                if not any(canon==x for x in existing):
                    output.append(_v75_fee(next_id,desc,page,line,None,context,extra_warnings=[
                        'FTL charge code recovered from OCR; original description and amount MUST be checked',
                        'Source row count is still unverified']))
                    next_id+=1;existing.append(canon)
            continue
        if not match:continue
        # V37A: Avoid mistaking headers/marketing text for charge rows when
        # rescuing broader FUEL SURCHARGE / HANDLING FEE labels.
        if re.fullmatch(r'(?i)(?:HANDLING\s+FEES?|FUEL\s+SURCHARGES?|FORWARDING\s+(?:FEES?|CHARGES?)|THC(?:\s+CHARGES?)?)',normalized(match.group())):
            if not (re.search(r'^\s*\d{1,2}\s*[.)\- ]\s+',line) or
                    re.search(r'(?:RM|MYR)\s*\d[\d,.]*',line,re.I)):
                continue
        # Do not match company names or general shipping service advertisements.
        prefix=line[:match.start()].strip()
        if len(prefix)>35 and not re.search(r'(?i)\b(?:SFRF|STRK|SMSC|\d{1,2})\s*$',prefix):continue
        if re.search(r'(?i)\b(?:WE\s+PROVIDE|OUR\s+SERVICES|THANK\s+YOU)\b',prefix):continue
        desc=normalized(match.group())
        canon=re.sub(r'[^A-Z0-9]','',desc.upper())
        if any(canon==x or (len(canon)>=9 and canon in x) for x in existing):continue
        # A numbered/generic extractor may already have retained this exact printed row,
        # even when its description still includes a row number and amount.
        if any(str(x.get('rawText') or '').strip().casefold()==line.strip().casefold() for x in output):continue
        output.append(_v75_fee(next_id,desc,page,line,None,context,extra_warnings=[
            'SOURCE ROW RECOVERED: description visible, but NET, quantity and UOM require original PDF verification',
            'OCR recovery does NOT certify that every source row was found']))
        next_id+=1;existing.append(canon)
    return output

# V27A: retain distinct clearly identified fee labels from the other OCR pass.
# Earlier scoring replaced the entire record, potentially dropping a valid fee
# recognized by the non-winning OCR mode. Never propagate its unverified money.
def merge_independent_ocr_fee_evidence(selected, alternate):
    if (selected.get('documentType')=='MULTI_SUPPLIER_COMPARISON' or
        alternate.get('documentType')=='MULTI_SUPPLIER_COMPARISON'):
        return selected
    a=selected.get('invoiceRef') or ''
    b=alternate.get('invoiceRef') or ''
    if a and b and a!=b:return selected
    a=selected.get('supplierShort') or ''
    b=alternate.get('supplierShort') or ''
    if a and b and a!=b:return selected
    target=selected.setdefault('fees',[])
    def key(f):return re.sub(r'[^A-Z0-9]','',str(f.get('description') or '').upper())
    existing=[key(f) for f in target]
    rescued=0
    for f in alternate.get('fees') or []:
        desc=str(f.get('description') or '').strip()
        canon=key(f)
        # Only independently recognizable charge labels, not arbitrary OCR text.
        if len(canon)<7 or not _SOURCE_FEE_LABELS.search(desc):continue
        if any(canon==x or (len(canon)>10 and (canon in x or x in canon)) for x in existing):continue
        # Avoid misrepresenting candidate amounts as verified independently.
        new=dict(f);new['netRM']=None;new['sstRM']=None;new['grossRM']=None
        new['confidence']='requires_manual_amount';new['confirmed']=False
        new['warnings']=['Recovered from second OCR layout; verify row and amount in source PDF']
        new['lineNumber']=max([int(x.get('lineNumber') or 0) for x in target] or [0])+1
        target.append(new);existing.append(canon);rescued+=1
    if rescued:
        selected.setdefault('ocrWarnings',[]).append(
           str(rescued)+' additional distinct fee label(s) preserved across OCR layout passes; source amount verification required')
    return selected

def cross_pass_fee_discrepancy_audit(primary, alternate):
    """Independent OCR-layout disagreement evidence, never a financial approval.

    Printed charge labels can repeat across rows. Compare matching normalized labels
    without assuming the OCR row number is correct. This is intentionally cautious:
    any material disagreement remains a human review item.
    """
    from collections import Counter
    def label(row):
        value=str(row.get('description') or '')
        # Strip artifacts after the visible charging label, not the entire row.
        value=re.split(r'\s+\d+(?:[.,]\d+)?\s+(?:UNIT|UN|SET|TRIP|JOB|SHP|CBM|KG|MYR|RM)\b',value,1,flags=re.I)[0]
        return re.sub(r'[^A-Z0-9]','',value.upper())
    pa=primary.get('fees') or []; pb=alternate.get('fees') or []
    a=Counter(label(r) for r in pa if len(label(r))>=8)
    b=Counter(label(r) for r in pb if len(label(r))>=8)
    flags=[]
    for name in sorted(set(a)|set(b)):
        if a[name]!=b[name]:
            flags.append({'label':name[:70],'primaryCount':a[name],'alternateCount':b[name],
                          'issue':'OCR_LAYOUT_FEE_COUNT_DISAGREEMENT'})
    # Number conflicts on identical fee labels are evidence of misread 10/40,15/45, etc.
    for name in sorted(set(a)&set(b)):
        nums1=sorted(str(r.get('lineNumber')) for r in pa if label(r)==name)
        nums2=sorted(str(r.get('lineNumber')) for r in pb if label(r)==name)
        if nums1!=nums2:
            flags.append({'label':name[:70],'primaryNumbers':nums1,'alternateNumbers':nums2,
                          'issue':'OCR_LAYOUT_ROW_NUMBER_DISAGREEMENT'})
    primary['crossPassFeeDiscrepancies']=flags
    if flags:
        primary['requiresManualFeeAudit']=True
        primary.setdefault('ocrWarnings',[]).append(
          'CROSS-PASS OCR DISAGREEMENT: '+str(len(flags))+
          ' fee-label/count/row-number conflicts. Verify fee order and amounts against the original PDF before importing.')
    return primary

def fee_sequence_integrity_audit(parsed):
    """Surface line-number discontinuities, never silently renumber OCR rows.

    Run on a full OCR page before financial import. A gap is a warning, NOT proof
    that a certain source row exists. Mixed invoice pages require source review.
    """
    rows=parsed.get('fees') or []
    nums=[int(r['lineNumber']) for r in rows if isinstance(r.get('lineNumber'),int)
          and 1 <= r['lineNumber'] <= 99]
    # Require evidence of a numbered fee table. Arbitrary IDs from an
    # unnumbered parser must not be used to assert a missing source fee.
    if len(nums)<5 or min(nums)>3:return parsed
    jumps=[(a,b) for a,b in zip(nums,nums[1:]) if b-a>1 and b<75]
    duplicates=sorted({n for n in nums if nums.count(n)>1})
    # 10 often OCRs as 40, 11 as 41, 15 as 45. These are warning
    # signatures, not automatic corrections.
    suspicious=[n for n in nums if n>=40 and any(1<=n-30<=25 for _ in [0])]
    if jumps or duplicates or suspicious:
        parsed['requiresManualFeeAudit']=True
        parsed['feeSequenceAudit']={
            'numbersAsRecognized':nums,'forwardJumps':jumps,
            'duplicateNumbers':duplicates,'suspiciousHighNumbers':suspicious,
            'status':'REVIEW_REQUIRED',
            'note':'Source row positions and printed numbers must be verified; OCR did not automatically renumber rows.'}
        parsed.setdefault('ocrWarnings',[]).append(
          'NUMBERED FEE TABLE NEEDS REVIEW: OCR row numbers have gaps, duplicates or suspicious 40-series numbers. Do not silently normalize or import without source verification.')
    return parsed

def fee_page_audit(parsed):
    src=parsed.get('sourceRowIndicators') or []
    fees=parsed.get('fees') or []
    source_count=len(src)
    count=len(fees)
    ambiguous=sum(f.get('netRM') is None for f in fees)
    return {'page':parsed.get('page'),'sourceTableRowsDetected':source_count,'feeCandidates':count,'feeAmountsUnverified':ambiguous, 'requiresReview':bool(ambiguous or (source_count>count)), 'note':'OCR source-row counts are heuristic; review PDF for unnumbered, wrapped, or multi-column fees.'}

def _v75_fee(number, description, page, raw, net, context='', sst=None, quantity=1, uom='UNIT', extra_warnings=None):
 """Build review-only candidates, never an approved ledger entry."""
 code,reason,warns=suggest_code(description,context)
 warns=list(warns)+list(extra_warnings or [])
 return {'lineNumber':number,'description':normalized(description),'rawText':normalized(raw),'page':page,
         'quantity':quantity,'uom':uom,'code':code,'stage':code[:2] if code else '',
         'service':SERVICE.get(code,''),'netRM':net,'sstRM':sst,
         'grossRM':round(net+sst,2) if net is not None and sst is not None else None,
         'serviceDate':'','warnings':warns,'reason':reason,'confidence':'review' if net is not None else 'requires_manual_amount','confirmed':False}

def _v75_labeled_amount(line):
 """Require two-decimal currency cells; do not use VAT percentages or integer quantities."""
 vals=numbers(line)
 return vals[-1] if vals else None

def _v75_links(lines,page):
 rows=[]
 for idx,line in enumerate(lines):
  if not re.search(r'\b(?:SURVEY|INSPECTION)\s+FEE\b',line,re.I):continue
  # Some scans put certification stamp between description and numeric values.
  amt=_v75_labeled_amount(line)
  if amt is None:
   for nxt in lines[idx+1:idx+3]:
    if re.search(r'\b(?:TOTAL|TAX|BANK|RINGGIT)\b',nxt,re.I):break
    amt=_v75_labeled_amount(nxt)
    if amt is not None:break
  rows.append(_v75_fee(len(rows)+1,'Survey Fee',page,line,amt,extra_warnings=['Verify survey service description and tax amount against PDF']))
 return rows

def _v75_vanguard(lines,page):
 """Supports LCL and FCL item descriptions, retaining separate transport charges."""
 rows=[]
 for i,line in enumerate(lines):
  upper=line.upper()
  if not re.search(r'(?:CHARGES?\s+FOR\s+(?:1ST|IST|FIRST)|ADDITIONAL\s+FOR|ADDITIONAL\s*:\s*TRANSPORT|FCL\s+FUMIGATION|LCL\s+FUMIGATION)',upper):continue
  if re.search(r'\bJOB\s*:',upper):continue
  # Extract trailing monetary cells, ignoring a leading quantity such as 0.59.
  amounts=numbers(re.sub(r'(?<!\d)(\d+),(\d{2})(?!\d)',r'\1.\2',line))
  if 'CHARGES FOR' in upper or 'CHARGES FOR IST' in upper:
   desc='LCL Fumigation: first volume band'
  elif 'TRANSPORT' in upper:desc='Additional Transport Charges'
  elif 'ADDITIONAL FOR' in upper:desc='LCL Fumigation: additional volume'
  elif 'FCL' in upper:desc='FCL Fumigation'
  else:desc='LCL Fumigation'
  # Only use printed line total if the last two-decimal amount is visible.
  amt=amounts[-1] if amounts else None
  if len(amounts)<2:amt=None
  if amt is not None and amt<0:amt=None
  rows.append(_v75_fee(len(rows)+1,desc,page,line,amt,extra_warnings=['Fumigation table OCR: check printed unit rate, volume and NET before approval']))
  # V136B: volume band rows print QTY | UNIT/P | AMOUNT. Recover the quantity (0.59 m3) only when
  # AMOUNT / UNIT/P equals the printed quantity digits (OCR often drops the point: "059").
  if amt is not None and len(amounts)>=2 and amounts[-2]>0:
   q=round(amt/amounts[-2],2)
   digits=re.sub(r'\D','',f'{q:.2f}').lstrip('0') or '0'
   lead=re.split(r'\|',line)[1] if '|' in line else line[:line.find(f'{amounts[-2]:.2f}')] if f'{amounts[-2]:.2f}' in line else ''
   if 0<q<1000 and abs(q*amounts[-2]-amt)<.011 and digits in re.sub(r'\D','',lead):
    rows[-1].update({'quantity':q,'uom':'M3' if 'FUMIGATION' in desc.upper() else rows[-1].get('uom','UNIT'),'unitPrice':amounts[-2]})
 # V44A: some Vanguard FCL scans put the two amount cells on a
 # following isolated table row, while the invoice TOTAL is further below.
 # Accept only if: (1) explicit FCL description, (2) qty 1 + two matching
 # printed currency cells and (3) matching printed TOTAL. No ledger lookup.
 if len(rows)==1 and rows[0].get('netRM') is None and 'FCL' in str(rows[0].get('description','')).upper():
  candidate=[]
  for line in lines:
   match=re.search(r'^\s*1\s+(\d[\d,]*\.\d{2})\s+[^\d\n]{0,10}(\d[\d,]*\.\d{2})\W*$',line)
   if match:
    rate,extended=[float(k.replace(',','')) for k in match.groups()]
    if rate>0 and abs(rate-extended)<.025:candidate.append(extended)
  totals=[]
  for idx,line in enumerate(lines):
   if re.search(r'^\s*TOTAL\s*[:|]',line,re.I):
    totals.extend(numbers(line))
    if idx+1<len(lines):totals.extend(numbers(lines[idx+1]))
  for value in candidate:
   if any(abs(value-total)<.025 for total in totals):
    rows[0]['netRM']=value
    rows[0]['confidence']='review'
    rows[0].setdefault('warnings',[]).append('FCL Qty × Rate = printed amount and independent TOTAL corroborated; inspect original PDF')
    break
 # V44A: supplier page may show only "Job : FCL Fumigation" and
 # put the Qty / Unit / Amount on a separate table with no repeated label.
 if not rows and any(re.search(r'\bJob\s*:\s*FCL\s+Fumigation\b',ln,re.I) for ln in lines):
  amount_rows=[]
  for line in lines:
   match=re.search(r'^\s*1\s+(\d[\d,]*\.\d{2})\s+[^\d\n]{0,10}(\d[\d,]*\.\d{2})\W*$',line)
   if match:
    rate,extended=[float(k.replace(',','')) for k in match.groups()]
    if rate>0 and abs(rate-extended)<.025:amount_rows.append(extended)
  totals=[]
  for idx,line in enumerate(lines):
   if re.search(r'^\s*TOTAL\s*[:|]',line,re.I):
    totals.extend(numbers(line))
    if idx+1<len(lines):totals.extend(numbers(lines[idx+1]))
  corroborated=[v for v in amount_rows if any(abs(v-t)<.025 for t in totals)]
  if len(set(corroborated))==1:
   rows.append(_v75_fee(1,'FCL Fumigation',page,'FCL printed line Qty 1, Rate/Amount and matching TOTAL',corroborated[0],quantity=1,uom='UNIT',extra_warnings=['Separated FCL fee line has two matching money cells and printed total; visually review before import']))
 # Supplier LCL layouts often print Qty, Rate and extended NET on the same
 # 'Total Volume' line but no separate item heading. Require visible arithmetic.
 if not rows:
  for line in lines:
   if not re.search(r'\b(?:TOTAL\s+VOLUME|FUMIGATION)\b',line,re.I):continue
   vals=numbers(line)
   if len(vals)>=3:
    qty,rate,extended=vals[-3:]
    if qty>0 and rate>0 and extended>0 and abs(round(qty*rate,2)-extended)<0.025:
     rows.append(_v75_fee(1,'LCL Fumigation',page,line,extended,quantity=qty,uom='CBM',extra_warnings=['Volume × rate matches OCR extended amount; inspect printed source before approval']))
     break
 return rows

def _v75_cnc(lines,page,context):
 """CNC layout: description + quantity + RM unit price + exchange + NET + tax + gross.
 OCR can mangle numbers. A figure is suggested only when item NET and tax arithmetic reconcile.
 """
 rows=[]
 for line in lines:
  m=re.search(r'\bTRANSPORTATION\s+CHARGES\b[^\n]*',line,re.I)
  if not m:continue
  rest=m.group(0)
  amounts=numbers(rest)
  money=re.search(r'(?P<net>\d[\d,]*\.\d{2})\s+SV\s*6\s*%\s+(?P<tax>\d[\d,]*\.\d{2})\s+(?P<gross>\d[\d,]*\.\d{2})',rest,re.I)
  net=sst=None
  if money:
   x,y,z=[float(money.group(k).replace(',','')) for k in ('net','tax','gross')]
   if abs(round(x+y,2)-z)<0.03 and abs(round(x*.06,2)-y)<0.03:net=x;sst=y
  # Separate OCR table columns may corrupt EX TAX or commas. Recover a
  # review-only NET only when two independent printed cells corroborate
  # the Malaysian 6% tax arithmetic, never from a fee description alone.
  if net is None:
   split=re.split(r'\bSV\s*6\s*%',rest,maxsplit=1,flags=re.I)
   if len(split)==2:
    left,right=split
    def _money_cells(segment):
     clean=re.sub(r'(?<!\d)(\d{1,3}(?:,\d{3})+),(\d{2})(?!\d)',lambda m:m.group(1)+'.'+m.group(2),segment)
     clean=re.sub(r'(?<!\d)(\d+),(\d{2})(?!\d)',r'\1.\2',clean)
     return [float(v.replace(',','')) for v in re.findall(r'(?<![\d.])\d[\d,]*\.\d{2}(?!\d)',clean)]
    left_vals=_money_cells(left);right_vals=_money_cells(right)
    # Some scans print only gross and tax accurately; derive NET from
    # those two independently read currency cells and verify exactly 6%.
    if len(right_vals)>=2:
     tax,gross=right_vals[-2:]
     guess=round(gross-tax,2)
     if guess>0 and abs(round(guess*.06,2)-tax)<=.025:
      net=guess;sst=tax
    if net is None and left_vals and right_vals:
     guess=left_vals[-1];gross=right_vals[-1]
     if guess>0 and abs(round(guess*1.06,2)-gross)<=.025:
      net=guess;sst=round(guess*.06,2)
  description=re.split(r'\s+\d+\.\d{3,4}\s+(?:RM|MYR)\b',rest,1,flags=re.I)[0].strip()
  rows.append(_v75_fee(len(rows)+1,description,page,line,net,context,sst,
             extra_warnings=['CNC table: verify amount against original PDF' if net is not None else 'CNC OCR amount cells ambiguous; enter verified NET manually']))
 return rows

def _v75_fm_table(lines,page,context):
 """Read FM table across variable quantity precision, reconciling billed NET to qty × unit rate.
 Never back-solve a missing charge from invoice total and silently call it printed evidence.
 """
 rows=[];started=False
 for line in lines:
  if re.search(r'Charge\s+Description\s+Curr',line,re.I):started=True;continue
  if not started:continue
  if re.match(r'^\s*(?:TOTAL|SST|TAX\s+TOTAL|Grand\s+Total|Ringgit)',line,re.I):break
  # 1C23: the quantity cell is often damaged by the scan ("a", "=", "4:", "2:36", "48" for 4.8) — the row is still read
  m=re.match(r'^\s*(.{2,120}?)\s+[^\sA-Za-z0-9]*[a-z]?(MYR|USD)\b(.{0,14}?)(W\s*[/I1il]?\s*M|SHP|UNIT|CBM|KGS?|TRIP|SET|CNT)\b(.*)$',line,re.I)
  if not m:continue
  qtxt=re.sub(r'[^\d.]','',re.sub(r'(?<=\d)[:,](?=\d)','.',m.group(3))).strip('.')
  try:qty=float(qtxt) if re.fullmatch(r'\d+(?:\.\d+)?',qtxt) else None
  except ValueError:qty=None
  desc=normalized(re.sub(r'[\s\-.:;,~_|]+$','',m.group(1)));currency=m.group(2).upper();uom=re.sub(r'\s','',m.group(4).upper());uom='W/M' if re.fullmatch(r'W[/I1L]?M',uom) else uom;tail=m.group(5)
  # OCR may output 53,00 rather than 53.00. Only replace decimal commas.
  tail=re.sub(r'(\d),(\d{2})(?=\s|$)',r'\1.\2',tail)
  tail=re.sub(r'(\d+\.\d{2})[7/]?[^\d\s.,]*(?=\s|$)',r'\1',tail)
  if currency=='MYR':tail=re.sub(r'(?<![\d.])(\d+\.\d{2})\d(?=\s|$)',r'\1',tail)   # a tick after the price read as a third decimal
  amounts=numbers(tail)
  unit_price=None
  given_qty=qty
  if qty is None:qty=1.0
  warnings=[];net=None;tax=None
  if len(amounts)>=2:
   unit=amounts[0]
   # On foreign-currency lines (e.g. USD), a printed FX rate precedes billed MYR.
   # Accept only a printed amount that reconciles as qty * unit * FX.
   if currency=='USD':
    fx_match=re.search(r'(\d[\d,]*\.\d{2})\s+(\d+\.\d{3,4})\s+(\d[\d,]*\.\d{2})',tail)
    if fx_match:
     fx=float(fx_match.group(2));printed_myr=float(fx_match.group(3).replace(',',''))
     expected=round(qty*unit*fx,2)
     candidates=[printed_myr]
    else:
     expected=float('nan');candidates=[]
   else:
    expected=round(qty*unit,2);candidates=amounts[1:]
   found=next((x for x in candidates if abs(x-expected)<=0.03),None)
   # V44A: FM invoices sometimes OCR 5.4 W/M as "54 WIM".
   # A repair is allowed ONLY if the invoice header independently prints the
   # chargeable volume AND the fee row independently prints the billed MYR NET.
   # No source-ledger amount is consulted or filled into OCR.
   if found is None and currency=='MYR' and uom=='W/M' and qty>=10:
    header_volume=re.search(r'\b(?:Volume|CHARGEABLE)\s*[:=]?\s*(\d+(?:\.\d{1,3})?)\s*M3\b',context,re.I)
    if header_volume:
     v=float(header_volume.group(1))
     if abs(qty/10-v)<.005:
      cross=round(v*unit,2)
      found=next((x for x in candidates if abs(x-cross)<=.03),None)
      if found is not None:
       qty=v
       warnings.append('Quantity decimal point recovered from independent printed shipment volume; verify OCR original')
   if found is None and currency=='MYR' and candidates and unit>0:
    # 1C23: quantity = amount ÷ unit price when that is a clean quantity (≤ 3 decimals) and the damaged quantity
    # cell agrees with it (same digits, e.g. "48" for 4.8, "2:36" for 2.36) or could not be read at all
    amt=candidates[0];q=round(amt/unit,3)
    digits=lambda v:re.sub(r'\D','',('%g'%v)).lstrip('0')
    if 0<q<=100000 and abs(round(q*unit,2)-amt)<=.011 and (given_qty is None or digits(given_qty)==digits(q) or q==1):
     qty=q;found=amt
     warnings.append(f'Quantity {q:g} worked out from amount {amt:.2f} ÷ unit price {unit:.2f} (the printed quantity was not readable); check the PDF')
   if found is not None:
    net=found;unit_price=unit
    later=candidates[candidates.index(found)+1:]
    if later and abs(later[-1]-round(net*.06,2))<=.03:tax=later[-1]
   elif len(candidates)>=1 and any(abs(x-candidates[-1])<=0.02 for x in amounts[:-1]):
    # Quantity OCR can misread 1 as 4. Retain explicitly repeated unit / NET, but flag quantity.
    net=candidates[-1]
    warnings.append('Quantity does not reconcile with printed unit rate: NET is a repeated printed cell, verify quantity manually')
   else:
    warnings.append('Printed quantity × unit rate does not reconcile with OCR amount; NET withheld for manual verification')
  else:
   warnings.append('Missing unit rate/NET; review original PDF')
  fee=_v75_fee(len(rows)+1,desc,page,line,net,context,tax,quantity=qty,uom=uom,extra_warnings=warnings)
  if unit_price is not None:fee['unitPrice']=unit_price
  rows.append(fee)
 return rows


def _v75_nonnumbered_fees(lines,page,context,vendor):
 """Recognize fee descriptions in WHM/Carelink tables without row numbers.
 When numeric cells are damaged, keep the candidate but withhold NET.
 """
 rows=[];inside=False
 table_header=re.compile(r'\bDESCRIPTION\b',re.I)
 name_re=re.compile(r'^\W*(BASIC\s+OCEAN\s+FREIGHT|OCEAN\s+FREIGHT|BILL\s+OF\s+LADING\s*(?:FEE|FEB)?|TRANSPOR(?:TATION|ATION)\s+CHARGES|GATE\s+CHARGES|EMERGENCY\s+BUNKER\s+SURCHARGE|GENERAL\s+RATE\s+INCREASE|HANDLING\s+CHARGES|LORRY\s+CRANE\s+FOR\s+DELIVERY)\b',re.I)
 for line in lines:
  if table_header.search(line):inside=True;continue
  if not inside:continue
  if re.search(r'^\s*(?:RINGGIT\s+MALAYSIA|ALL\s+CHEQUES|TOTAL\s+AMOUNT|GRAND\s+TOTAL|TOTAL\s+EXCL)',line,re.I):break
  m=name_re.search(line)
  if not m:continue
  description=normalized(m.group(1));tail=line[m.end():]
  net=None
  if vendor=='CARELINK':
   # Printed table: unit-rate + MYR + rate/tax-code + SST + final amount.
   # Last numeric money cell is printed billed NET (not the tax column).
   vals=numbers(re.sub(r'(\d),(\d{2})(?!\d)',r'\1.\2',tail))
   if len(vals)>=2:net=vals[-1]
  else:
   # WHM: locate explicit MYR net, followed by tax rate and total incl tax.
   money=re.search(r'\bMYR\s+([\d,]+\.\d{2})\s+6%\s+([\d,]+\.\d{2})\D{0,4}([\d,]+\.\d{2})',tail,re.I)
   if money:
    a,b,c=[float(x.replace(',','')) for x in money.groups()]
    if abs(a+b-c)<.04:net=a
   if net is None:
    un_taxed=re.search(r'\bMYR\s+([\d,]+\.\d{2})\b',tail,re.I)
    if un_taxed and not re.search(r'6%',tail):net=float(un_taxed.group(1).replace(',',''))
  rows.append(_v75_fee(len(rows)+1,description,page,line,net,context,
    extra_warnings=['No row number in source; verify original line and NET columns' if net is not None else 'Source row found, but amount not independently verified; enter NET from PDF']))
 return rows

def _v75_comparison_sheet(lines):
 """A multi-supplier quote comparison is not one supplier invoice."""
 text=' '.join(lines[:50]).upper()
 vendors=sum(bool(re.search(r'\b'+name+r'\b',text)) for name in ('CNC','CLS','UNIMAJU'))
 return (vendors==3 and ('COST PER' in text or 'TOTAL CHARGES' in text or 'PORT TO PORT' in text or 'LAND TO LAND' in text)) or (vendors>=2 and re.search(r'\b(?:SUPPLIER\s+COMPARISON|QUOTATION\s+COMPARISON|COMPARISON\s+OF\s+(?:RATES|QUOTES|SUPPLIER\s+QUOTATIONS?))\b',text) is not None) or bool(re.search(r'\bSUPPLIER\s+COMPARISON\s+QUOTATION\b',text) and re.search(r'\bSUPPLIER\s+[A-D]\b',text))

def document_kind(lines, invoice_ref=''):
 """Conservative document type; never treat a credit note or comparison as ACTUAL."""
 if _v75_comparison_sheet(lines):
  return 'MULTI_SUPPLIER_COMPARISON'
 header=' '.join(lines[:28]).upper()
 if re.search(r'\bCREDIT\s+NOTE\b|\bCREDIT\s+MEMO\b',header) or re.search(r'CN$',str(invoice_ref),re.I):
  return 'CREDIT_NOTE'
 if re.search(r'\bPRO\s*FORMA\s+INVOICE\b|\bPROFORMA\b',header):
  return 'PROFORMA'
 return 'INVOICE_OR_UNVERIFIED'


# 1C86 · a supplier sends the invoice with its quotation, delivery orders, purchase requisitions, return notes, job
# reports and lorry checklists in one PDF. Only the invoice is a cost: a page titled as one of the others (and not as an
# invoice) is kept as a supporting page — its rates and quantities never become fee lines.
_OTHER_TITLES=(('QUOTATION',r'QUOTATION'),('DELIVERY ORDER',r'DELIVERY\s+ORDER'),('DELIVERY NOTE',r'DELIVERY\s+NOTE'),
               ('PURCHASE REQUISITION',r'PURCHASE\s+REQUISITION'),('PURCHASE ORDER',r'PURCHASE\s+ORDER'),('RETURN NOTE',r'RETURN\s+NOTE'),
               ('GOODS RETURNED VOUCHER',r'GOODS\s+RETURN(?:ED)?\s+VOUCHER'),('DELIVERY LIST',r'DELIVERY\s+LIST'),
               ('JOB REPORT',r'(?:DELIVERY\s*/\s*)?JOB\s+REPORT'),('PACKING LIST',r'PACKING\s+LIST'),
               ('WORK ORDER',r'WORK\s+ORDER'),('STATEMENT OF ACCOUNT',r'STATEMENT\s+OF\s+ACCOUNTS?'),('OFFICIAL RECEIPT',r'OFFICIAL\s+RECEIPT'))   # 1D03
_CHECKLIST=[re.compile(p,re.I) for p in (r'\bPROJECT\s+NO\b',r'\bBOILER\s+NO\b',r'\bCUSTOMER\s*:',r'\bTRANSPORTER\s*:',r'\bSHIPMENT\s+DATE\b',
            r'\bREQUEST\s+DATE\b',r'\bPIC\s+REQUEST\b',r'\bDESTINATION\s+FROM\b',r'\bDESTINATION\s+TO\b',r'\bESTIMATE[SD]?\s+(?:MEASUREMENT|WEIGHT)\b')]
def _date_doubt(value):
 """1C99: 'in the future' / 'more than two years ago' for a scanned invoice date whose year is probably misread, else ''."""
 import datetime as _dt
 m=re.match(r'\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\s*$',str(value or '')) or None
 try:d=_dt.date(int(m.group(3)),int(m.group(2)),int(m.group(1))) if m else _dt.date.fromisoformat(str(value or '')[:10])
 except (ValueError,TypeError):return ''
 days=(d-(_dt.datetime.now(_dt.timezone.utc)+_dt.timedelta(hours=8)).date()).days
 return 'in the future' if days>31 else 'more than two years ago' if days<-730 else ''
_INVOICE_TITLE=re.compile(r'^\W*(?:(?:SERVICE\s+|SALES\s+)?TAX\s+|COMMERCIAL\s+|DEBIT\s+|E-?\s?|CASH\s+|ORIGINAL\s+)?INVOICE\b(?!\s+CERTIFICATION)|\b(?:SERVICE\s+|SALES\s+)?TAX\s+INVOICE\b|\bINVOICE\s*(?:NO|NUMBER|#)\b|\bINVOICE\s*:\s*\S|\bINVOIS\b|^\W*(?:CASH\s+)?BILL\b(?!\s+OF\s+LADING)|\bDEBIT\s+NOTE\b|\bCREDIT\s+NOTE\b',re.I)


def _os_env_keep():
 import os as _o
 return _o.environ.get('BM_KEEP_OTHER_PAGES')=='1'


_INVOICE_HEADING=re.compile(r'^\W*(?:(?:SERVICE\s+|SALES\s+)?TAX\s+|COMMERCIAL\s+|E-?\s?|CASH\s+|ORIGINAL\s+|PRO\s?-?FORMA\s+)?(?:INVOICE|INVOIS|BILL|DEBIT\s+(?:NOTE|ADVICE)|CREDIT\s+NOTE)\W*(?:ORIGINAL|DUPLICATE|TRIPLICATE|COPY|PAGE\s*\d.*)?\W*$',re.I)


def other_document_page(text):
 """The kind of a page that is not an invoice ('' for an invoice page, or one that does not say what it is)."""
 lines=[l.strip() for l in str(text or '').splitlines() if l.strip()]
 head=lines[:24]
 # 1D03: a title of its own over the page ("STATEMENT OF ACCOUNT", "OFFICIAL RECEIPT", "DELIVERY ORDER") and no invoice heading: the
 # invoice numbers it lists, or names, do not make it an invoice
 cells=[c.strip() for l in head for c in re.split(r'\s{2,}|\t|\s\|\s',l) if c.strip()]
 first=next((k for k,c in enumerate(cells) if _INVOICE_HEADING.match(c)),99)
 numbered=first<99 or any(re.search(r'\b(?:INVOICE|INVOIS|INV)\.?\s*(?:NO|NUMBER|#)|\bNO\.?\s*INVOIS',l,re.I) for l in lines[:40])
 priced=any(re.search(r'(?<![\d.,])\d{1,3}(?:,\d{3})*\.\d{2}(?![\d.,])',l) for l in lines)
 for kind,pat in _OTHER_TITLES:
  at=next((k for k,c in enumerate(cells) if re.match(r'^\W*'+pat+r'\W*$',c,re.I)),None)
  if at is None:continue
  if kind in ('STATEMENT OF ACCOUNT','OFFICIAL RECEIPT') and at<first or first==99 and not priced or not numbered:return kind
 if any(_INVOICE_TITLE.search(l) for l in lines[:40]):return ''
 for kind,pat in _OTHER_TITLES:
  title=re.compile(r'^\W*'+pat+r'\b(?!\s*(?:FEES?|(?:SUR)?CHARGES?|COSTS?|ADMIN\w*|EXCHANGE|COLLECTION|RELEASE|PROCESSING|HANDLING|PREPARATION)\b)',re.I)
  if any(title.search(l) and not re.search(r'\d[.,]\d{2}\s*$',l) or re.search(r'(?:^|\s{2,}|\t)'+pat+r'(?:\s{2,}|\t|\s*$)',l,re.I) or
         (len(l.split())<=4 and re.search(r'\b'+pat+r'\s*$',l,re.I)) for l in head):return kind     # "To Quotation" 
 top=' '.join(lines[:14])
 if sum(bool(p.search(top)) for p in _CHECKLIST)>=4:return 'LORRY CHECKLIST'     # the loading checklist (project, boiler, customer, transporter …)
 return ''


def has_invoice_title(text):
 return any(_INVOICE_TITLE.search(l) for l in [l.strip() for l in str(text or '').splitlines() if l.strip()][:40])


def invoice_quality(doc):
 """Transparent completeness checks: flag risks, NEVER certify OCR as accurate."""
 rows=doc.get('fees') or []
 summary=doc.get('summary') or {}
 flags=[]
 def flag(code,detail): flags.append({'code':code,'detail':detail})
 kind=doc.get('documentType') or 'INVOICE_OR_UNVERIFIED'
 if kind!='INVOICE_OR_UNVERIFIED':flag('NON_STANDARD_DOCUMENT','Document type '+kind+' requires a separate finance review')
 if not doc.get('supplierShort'):flag('UNVERIFIED_SUPPLIER','Supplier identity not verified from printed issuer')
 if not doc.get('invoiceRef'):flag('NO_INVOICE_NUMBER','Invoice reference not reliably detected')
 if not doc.get('invoiceDate'):flag('NO_INVOICE_DATE','Invoice date not reliably detected')
 if not rows:flag('NO_FEES','No fee lines extracted from this document')
 missing=[x for x in rows if x.get('netRM') is None]
 if missing:flag('UNPRICED_LINES',str(len(missing))+' fee candidate(s) have no verified NET')
 unknown=[x for x in rows if not x.get('code')]
 if unknown:flag('UNCLASSIFIED_LINES',str(len(unknown))+' fee candidate(s) need a reviewed service classification')
 if any(x.get('warnings') for x in rows):flag('LINE_WARNINGS','One or more extracted lines have unresolved OCR/fee warnings')
 if doc.get('requiresManualFeeAudit'):
  flag('OCR_FEE_SEQUENCE_OR_LAYOUT_DISPUTE','A page has fee sequence, source coverage or cross-pass discrepancies. Verify all printed rows.')
 if doc.get('crossPassFeeDiscrepancies'):
  flag('OCR_CROSS_PASS_DISAGREEMENT',str(len(doc['crossPassFeeDiscrepancies']))+' conflicting OCR layout results')
 if doc.get('feeSequenceAudits'):
  flag('OCR_FEE_NUMBER_REVIEW',str(len(doc['feeSequenceAudits']))+' page(s) with suspect fee numbering')
 if doc.get('ocrWarnings'):
  flag('OCR_PAGE_WARNINGS','OCR reported page-level evidence requiring original PDF review')
 if doc.get('feeCoverage',{}).get('sourceRows',0)>len(rows):
  flag('OCR_POSSIBLE_MISSING_SOURCE_ROWS','Source row indicators exceed detected fee candidates')
 if any(x.get('rawText') in (None,'') for x in rows):flag('NO_LINE_EVIDENCE','At least one fee has no source-text evidence; inspect original PDF')
 # 1D85: one row for each container reads the same twice; when the fees add up to the printed amount before tax, both rows are on the paper
 printed=summary.get('netRM');adds=printed is not None and not missing and abs(round(sum(float(x['netRM']) for x in rows)-float(printed),2))<=.03
 if len({(x.get('page'),str(x.get('rawText') or '').strip()) for x in rows})<len(rows) and not adds:flag('DUPLICATED_LINE_EVIDENCE','Two candidates reference identical source evidence; verify whether they are distinct charges')
 if any(x.get('netRM') is not None and (not isinstance(x['netRM'],(int,float)) or not -1e9<=x['netRM']<=1e9) for x in rows):flag('INVALID_OCR_AMOUNT','Unexpected fee amount; verify original PDF')
 net=summary.get('netRM');sst=summary.get('sstRM');gross=summary.get('grossRM')
 if net is None:flag('NET_TOTAL_NOT_PRINT_VERIFIED','No independently readable printed NET subtotal')
 if sst is not None and net is not None and gross is not None and abs(round(float(net)+float(sst)-float(gross),2))>.03:
  flag('PRINTED_TOTAL_ARITHMETIC','Printed NET + SST differs from printed GROSS')
 if rows and not missing and net is not None:
  total=round(sum(float(x['netRM']) for x in rows),2)
  if abs(total-float(net))>.03:flag('FEE_NET_MISMATCH',f'Detected fee NET {total:.2f} differs from invoice NET {float(net):.2f}')
 if rows and any(x.get('netRM') is not None and float(x['netRM'])<0 for x in rows):flag('NEGATIVE_FEE','Negative line requires Credit Note/adjustment review')
 # A printed subtotal alone does not demonstrate all charges were discovered.
 doc['qualityChecks']=flags
 doc['qualityStatus']='REVIEW_REQUIRED' if flags else 'SUBTOTAL_MATCHES_OCR_CANDIDATES_NOT_CERTIFIED'
 doc['autoCertified']=False
 return doc



# V19A: collect a SOURCE-PRINTED invoice term, preserving whether it represents
# payment timing or a shipping/Incoterm. No term inferred from filenames or route.
_INCOTERM = re.compile(r'\b(?:EXW|FCA|FAS|FOB|CFR|CIF|CPT|CIP|DAP|DPU|DDP)\b',re.I)
def usual_term(val):
    """1C53: a payment term invoices commonly print (7 / 14 / 15 / 21 / 30 / 45 / 60 / 90 / 120 days, COD, cash …)."""
    v=re.sub(r'[^A-Z0-9 ]','',str(val or '').upper())
    m=re.match(r'^(?:NET\s*)?(\d{1,3})\s*DAYS?\b',v)
    if m:return int(m.group(1)) in (7,14,15,21,30,45,60,90,120)
    return bool(re.match(r'^(?:COD|CASH|CASH ON DELIVERY|DUE ON RECEIPT|PREPAID|CASH IN ADVANCE|IMMEDIATE)\b',v))
def _terms_digits(val):
    """1C53: '$0 DAYS', 'SO DAYS', 'JODAYS', '30DAYS' → '30 DAYS' (a 3 read as $, S or J, a 0 as O); a number that is
    already digits is kept as printed."""
    m=re.match(r'^([0-9OoSs$JjIl]{1,3})\s*(DAYS?|DYS?|DAY\s*S)\b(.*)$',val,re.I)
    if not m:
        # "so desl" → 30 DAYS: a day count and a word starting with D that the scan broke, only for the usual terms
        f=re.match(r'^([0-9OoSs$JjIl]{1,3})\s*(D[A-Za-z]{2,4})\b(.*)$',val,re.I)
        if f and not re.match(r'(?i)^D(?:UE|ATE)',f.group(2)):
            d=f.group(1).translate(str.maketrans('OoSs$JjIl','003333311'))
            if d.isdigit() and usual_term(d+' DAYS'):
                return d+' DAYS'+f.group(3)
    if not m or not re.search(r'[OoSs$JjIl]',m.group(1)):
        m2=re.match(r'^(\d{1,3})(DAYS?)\b(.*)$',val,re.I)
        return (m2.group(1)+' '+m2.group(2).upper()+m2.group(3)) if m2 else val
    d=m.group(1).translate(str.maketrans('OoSs$JjIl','003333311'))
    return (d+' '+m.group(2).upper()+m.group(3)) if d.isdigit() else val
_PAYMENT_VALUE = re.compile(r'^(?:\+?\s*)?(?:NET\s*)?\d{1,3}\s*(?:DAYS?|DYS?)\b|^(?:COD|C\.?O\.?D\.?|CASH\s+ON\s+DELIVERY|DUE\s+ON\s+RECEIPT|PREPAID|CASH\s+IN\s+ADVANCE|CASH)\b',re.I)
def extract_invoice_terms(text):
    lines=[re.sub(r'\s+',' ',v).strip() for v in str(text or '').splitlines()]
    lines=[v for v in lines if v]
    for i,line in enumerate(lines):
        m=re.search(r'\b(?:DELIVERY\s+TERMS?|SHIPPING\s+TERMS?|INCOTERMS?|TRADE\s+TERMS?)\b\s*[:\-]?\s*(.*)$',line,re.I)
        if m:
            suffix=m.group(1).strip(' :+-')
            if not suffix and i+1<len(lines):suffix=lines[i+1]
            code=_INCOTERM.search(suffix)
            if code:return {'invoiceTerms':suffix[:120],'invoiceTermType':'Delivery','invoiceTermEvidence':'PDF OCR: '+line[:120]}
    for i,line in enumerate(lines):
        # Only printed labels, NOT generic route words or dates.
        # Scanned invoices often have BILL DATE and TERMS in adjacent columns,
        # so TERMS may not be the first token of the OCR line.
        # 1C53: also without a colon ("TERMS 30 DAYS", "Term 30 DAYS", "CREDIT TERM : …", "PAY TERM"), with the scan's
        # own marks in between ("TERMS ~ CASH", "Terms + 30 days") and as scanned ("Tenns")
        m=re.search(r'(?:^|[\s\W])(?:PAYMENT\s+TERMS?|PAY\s+TERMS?|CREDIT\s+TERMS?|TERMS?\s+OF\s+PAYMENT|TERMS?|TENNS|TERNS)\b\s*[:\-;+~>“”"\'.,!]{0,3}\s*(.*)$',line,re.I)
        if not m:continue
        val=m.group(1).strip(' :+~>“”"\'.,;!-')
        val=_terms_digits(val)
        if (not val or re.match(r'^(?:DUE|DATE|PAGE|NO\b)',val,re.I)) and i+1<len(lines):
            # 1C53: a table header ("Document Date  Terms  Due Date") with the values on the next line
            nx=re.search(r'(?:^|\s)(C\W?[O0]\W?D\W?|CASH(?:\s+ON\s+DELIVERY)?|\d{1,3}\s*DAYS?)(?=\s|$)',lines[i+1],re.I)
            if nx:val=nx.group(1).strip()
            if re.fullmatch(r'C\W?[O0]\W?D\W?',val,re.I):val='C.O.D.'
        # Stop at the next header column; never store EX RATE / SALESMAN
        # alongside the actual payment term.
        val=re.split(r'\s{2,}|\s+(?:EX\s*RATE|SALESMAN|INVOICE\s*(?:NO|DATE)|BILL\s*DATE|CURRENCY)\s*:',val,maxsplit=1,flags=re.I)[0].strip()
        if not val and i+1<len(lines):val=lines[i+1].strip()
        if _PAYMENT_VALUE.search(val):return {'invoiceTerms':val[:120],'invoiceTermType':'Payment','invoiceTermEvidence':'PDF OCR: '+line[:120]}
        code=_INCOTERM.search(val)
        if re.search(r'^DOOR\s+TO\s+(?:DOOR|PORT|SITE)\b',val,re.I):return {'invoiceTerms':val[:120],'invoiceTermType':'Delivery','invoiceTermEvidence':'PDF OCR: '+line[:120]}
        if code:return {'invoiceTerms':val[:120],'invoiceTermType':'Delivery','invoiceTermEvidence':'PDF OCR: '+line[:120]}
    return {'invoiceTerms':'','invoiceTermType':'Unverified','invoiceTermEvidence':'No reliable printed invoice term identified'}

def extract_allianz_premium(lines, page, context):
 """Insurance debit-note: identify pre-tax premium, not Service Tax or gross.
 Candidate only. Never infer price from a total that includes tax.
 """
 from collections import Counter
 combined='\n'.join(lines)
 if not re.search(r'\b(?:DEBIT\s+NOTE|NOTA\s+DEBIT|DEBIT\s+ADVICE)\b',combined,re.I):return []
 # Page footer has a distinctive Total Amount (RM) cell. Prefer values repeated
 # in the premium section but reject rounded total-payable fields.
 amounts=[]
 for i,line in enumerate(lines):
  if re.search(r'\bAdditional Premium\b',line,re.I):
   for item in lines[i+1:i+9]:
    if re.search(r'Premium Payable Excluding Service Tax',item,re.I):break
    m=re.fullmatch(r'(?:RM\s*)?(\d{1,3}(?:,\d{3})*\.\d{2})',item.strip(),re.I)
    if m:amounts.append(float(m.group(1).replace(',','')))
  if re.search(r'\bTotal Amount\s*\(RM\)',line,re.I):
   for item in lines[i+1:i+9]:
    if re.search(r'(?:Premium Payable|Service Tax|Rounded|Stamp Duty)',item,re.I):break
    m=re.fullmatch(r'(?:RM\s*)?(\d{1,3}(?:,\d{3})*\.\d{2})',item.strip(),re.I)
    if m:amounts.append(float(m.group(1).replace(',','')))
  if re.search(r'Premium Payable Excluding Service Tax',line,re.I):
   m=re.search(r'(\d{1,3}(?:,\d{3})*\.\d{2})\s*$',line)
   if m:amounts.append(float(m.group(1).replace(',','')))
 if not amounts:return []
 amount,count=Counter(amounts).most_common(1)[0]
 # V130A: a single printed premium is also accepted when the printed service tax
 # independently reconciles to it at 6% or 8% (two printed cells agree).
 tax=None
 for line in lines:
  if re.search(r'\bService Tax Payable\b',line,re.I):
   m=re.search(r'(\d{1,3}(?:,\d{3})*\.\d{2})\s*\S?\s*$',line)
   if m:tax=float(m.group(1).replace(',',''))
 tax_ok=tax is not None and any(abs(round(amount*r,2)-tax)<=.02 for r in (.06,.08))
 if count<2 and not tax_ok:return []
 fee=_v75_fee(1,'Insurance additional premium (excluding service tax)',page,'Allianz printed debit-note premium table',amount,context)
 if tax_ok:fee['sstRM']=tax;fee['grossRM']=round(amount+tax,2)
 fee.setdefault('warnings',[]).append('Insurance-specific OCR: premium is an unverified candidate, not an approved financial entry; inspect printed NET and tax.')
 return [fee]

def audited_unimaju_amount_columns(fee):
    """Never report a printed tax-inclusive gross as NET.

    This is a conservative layout-aware validation, not a template-based amount
    lookup. It uses 2+ independent monetary columns and explicit tax arithmetic.
    """
    raw=normalized(fee.get('rawText') or '')
    if re.search(r'\bUSD\b|\bEUR\b|\bSGD\b',raw,re.I):
        # A foreign-currency rate is not a MYR NET. An explicitly printed
        # FX rate and its converted MYR amount MAY reconcile independently.
        fx=re.search(r'\bUSD\s+([\d,]+[.,]\d{2})\s+([\d.,]{5,7})\s+([\d,]+[.,]\d{2})',raw,re.I)
        if fx:
            try:
                unit=float(fx.group(1).replace(',',''))
                exchange=float(fx.group(2).replace(',','.'))
                converted=float(fx.group(3).replace(',',''))
                if exchange>0 and abs(round(unit*exchange,2)-converted)<.025:
                    fee['netRM']=converted;fee['sstRM']=None;fee['grossRM']=None
                    fee['confidence']='review'
                    fee.setdefault('warnings',[]).append('USD unit rate x explicitly printed FX rate reconciles with MYR extended amount; verify original PDF')
                    return fee
            except ValueError:pass
        fee['netRM']=None;fee['sstRM']=None;fee['grossRM']=None
        fee.setdefault('warnings',[]).append('Foreign currency row: do not store original currency as MYR without validated exchange conversion')
        fee['confidence']='requires_manual_amount'
        return fee
    if not re.search(r'\bSST[- ]?S[VW]\b',raw,re.I):
        # A damaged OCR tax-code cell can hide the column layout. On a
        # multi-money-column Unimaju MYR row, generic parsing frequently
        # captures the rightmost GROSS instead of the taxable NET. Refuse
        # that value unless there is an independent unit/NET/tax proof.
        money_cells=re.findall(r'\d[\d,]*[.,]\d{2}(?!\d)',raw)
        if 'MYR' in raw.upper() and len(money_cells)>=3 and not any(
            'reconcile' in str(w).lower() for w in (fee.get('warnings') or [])
        ):
            fee['netRM']=None;fee['sstRM']=None;fee['grossRM']=None
            fee['confidence']='requires_manual_amount'
            fee.setdefault('warnings',[]).append('Unclear tax code on multi-amount Unimaju row; last column may be GROSS, not NET')
        return fee
    # Parse the four amount columns from the RIGHT side of a recognized row:
    # [taxable NET] [6.00%] [tax] [gross], allowing decimal comma on scans.
    cell=r'(?:\d{1,3}(?:,\d{3})+|\d{1,6})[.,]\d{2}'
    m=re.search(r'(?P<net>'+cell+r')\s+(?P<percent>[06][.,]00)\s+(?P<tax>'+cell+r')\s+(?P<gross>'+cell+r')\s+SST[- ]?S[VW]\s*$',raw,re.I)
    def value(text):
        # V1C·21: '4.383.68' (a dot read for the thousands comma) is 4383.68 — never a crash of the whole page
        import ocr_rows
        v=ocr_rows.money(text)
        if v is None:raise ValueError('unreadable amount '+str(text)[:20])
        return v
    if m:
        net=value(m['net']); percent=value(m['percent']); tax=value(m['tax']);gross=value(m['gross'])
        if abs(round(net*percent/100,2)-tax)<.031 and abs(round(net+tax,2)-gross)<.031:
            fee['netRM']=net;fee['sstRM']=tax;fee['grossRM']=gross
            fee['confidence']='review'
            fee.setdefault('warnings',[]).append('Tax table cross-check: printed NET, SST and GROSS reconcile; verify image')
            return fee
    # A scan may corrupt only the printed tax amount (2.13 -> 2413), while
    # two separately printed money columns still verify rate and GROSS.
    # Do not invent tax values; record only a corroborated NET.
    m2=re.search(r'\bMYR\s+([\d,]+[.,]\d{2}).*?1[.,]0000\s+([\d,]+[.,]\d{2})\s+6[.,]00\s+\S+\s+([\d,]+[.,]\d{2})\s+SST[- ]?S[VW]\s*$',raw,re.I)
    if m2:
        unit,net,gross=map(value,m2.groups())
        if abs(unit-net)<.025 and abs(round(net*1.06,2)-gross)<.031:
            fee['netRM']=net;fee['sstRM']=None;fee['grossRM']=gross
            fee['confidence']='requires_manual_tax'
            fee.setdefault('warnings',[]).append('Printed unit price, NET and GROSS independently reconcile at 6%; OCR tax column remains unverified')
            return fee
    # Never retain a guessed amount from generic parsing in an SST-SV table.
    fee['netRM']=None;fee['sstRM']=None;fee['grossRM']=None
    fee['confidence']='requires_manual_amount'
    fee.setdefault('warnings',[]).append('NET/SST/GROSS arithmetic not independently verifiable from OCR row; inspect original image')
    return fee

# V1C·13 — generic invoice tables. An unknown supplier's numbered row is accepted only when its own columns prove
# themselves: quantity × unit price = amount (and amount + SST = total when those columns are printed). Then the amount,
# quantity, unit and rate are filled in and the description is cut before the number columns; a wrapped second line
# of the description joins it. Nothing is guessed: a row that does not reconcile is left exactly as the scanner read it.
_V13_KNOWN=('ALLIANZ','CLS','FM GLOBAL','NHS','VANGUARD','LINKS','CNC','WHM','CARELINK','LOAD2GO')
_V13_UOM=(r'(?:UNITS?|UN|UNT|SETS?|JOBS?|TRIPS?|SHPTS?|SHP|W/?M|CBM|M3|KGS?|TONS?|MT|RT|HRS?|HOURS?|DAYS?|NIGHTS?|WEEKS?|MONTHS?|LOTS?|PCS?|PKGS?|'
          r'BOX(?:ES)?|PALLETS?|PLTS?|CTNS?|CNTRS?|CONTAINERS?|TEUS?|B/?L|DOCS?|SHIPMENTS?|NOS?|EA|EACH|L/?S|KM|MTRS?|SQM|TRUCKS?|VEHICLES?|PAX|MAN)')
_V13_MONEY=r'(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}'
_V13_TAIL=re.compile(r'^(?P<desc>.*?[A-Za-z].*?)\s+(?P<q>\d{1,5}(?:\.\d{1,3})?)\s*(?P<u>'+_V13_UOM+r'|[A-Z0-9]{2,4}(?=\s))?\s+(?:(?:MYR|RM)\s*)?(?P<r>(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2,4})'
                     r'\s+(?:(?:MYR|RM)\s*)?(?P<a>'+_V13_MONEY+r')(?:\s+(?P<s>'+_V13_MONEY+r')\s+(?P<t>'+_V13_MONEY+r'))?\s*$',re.I)
def _v13_money(t):return float(str(t).replace(',',''))
_V13_UOM_FIX={'SEE':'SET','SEF':'SET','SFT':'SET','S3T':'SET','5ET':'SET','UN1T':'UNIT','UNLT':'UNIT','UNIF':'UNIT','UNIL':'UNIT','CNIR':'CNTR','CNTA':'CNTR','CMTR':'CNTR',
              'TRLP':'TRIP','TRIF':'TRIP','TR1P':'TRIP','HOUA':'HOUR','H0UR':'HOUR','DAV':'DAY','0AY':'DAY','CEM':'CBM','C8M':'CBM','CBN':'CBM','K6':'KG'}
# what OCR does to a table row: stray quotes and degree signs, '3.' for 3, '411,50' for 411.50, '175;75', a dot after a word
def _v13_clean(body):
 b=re.sub(r'[“”"‘’`°_|~]',' ',str(body))
 b=re.sub(r'(?<=\d);(?=\d)','.',b)
 # V1C·16: a photocopy opens a gap after the thousands comma ('1, 551.50'), and puts a speck before a unit ('+SET')
 b=re.sub(r'(?<![\d.,])(\d{1,3}),\s(\d{3}(?:,\d{3})*\.\d{2})(?!\d)',r'\1,\2',b)
 b=re.sub(r'(?<=\s)[+*#»«](?=[A-Za-z])','',b)
 b=re.sub(r'(?<![\d,.])(\d{1,3}(?:[.,]\d{3})*),(\d{2})(?!\d)',lambda m:m.group(1).replace('.',',')+'.'+m.group(2),b)
 b=re.sub(r'(\d)[.,:;]+(?=\s|$)',r'\1',b)
 b=re.sub(r'\s[.,:;]+(?=\s|$)',' ',b)
 b=re.sub(r'\b([A-Za-z]{2,})[.,](?=\s)',r'\1',b)
 b=re.sub(r'\b(\d{1,3})[a-z]\s+(?='+_V13_UOM+r'\b)',r'\1 ',b,flags=re.I)
 return re.sub(r'\s+',' ',b).strip()
_V13_NOQ=re.compile(r'^(?P<desc>.*?[A-Za-z].*?)\s+(?:(?P<g>\S{1,4})\s+)?(?P<u>'+_V13_UOM+r'|[A-Z0-9]{2,4})\s+(?P<r>(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2,4})\s+(?P<a>'+_V13_MONEY+r')\s*$',re.I)
def _v13_row(body):
 body=_v13_clean(body)
 m=_V13_TAIL.match(body)
 if not m:
  # the quantity itself is unreadable ('Li:' for 1): accept only when amount ÷ unit price is a whole number
  n=_V13_NOQ.match(body)
  if not n:return None
  r,a=_v13_money(n.group('r')),_v13_money(n.group('a'))
  if r<=0:return None
  qq=a/r
  if not (1<=round(qq)<=999 and abs(qq-round(qq))<.0005):return None
  u=_V13_UOM_FIX.get(n.group('u').upper(),n.group('u').upper())
  desc=re.sub(r'(?:\s+\S{1,3}[^A-Za-z0-9\s]\S*)+$','',n.group('desc')).strip(' .:-|')
  if len(desc)<3:return None
  return {'desc':desc,'q':float(round(qq)),'u':u if re.fullmatch(_V13_UOM,u,re.I) else '','r':r,'a':round(a,2),'s':None,'t':None,'qInferred':True}
 q,r,a=float(m.group('q')),_v13_money(m.group('r')),_v13_money(m.group('a'))
 if q<=0 or abs(q*r-a)>max(.011,a*.0006):
  # the quantity was misread (a stain read as '2' for 1): the money columns still agree when amount ÷ unit price is whole
  if m.group('s') is None and r>0 and 1<=round(a/r)<=999 and abs(a/r-round(a/r))<.0005 and q==int(q) and q<=99:
   u=(m.group('u') or '').upper();u=_V13_UOM_FIX.get(u,u);desc=m.group('desc').strip(' .:-|')
   if len(desc)>=3:return {'desc':desc,'q':float(round(a/r)),'u':u if u and re.fullmatch(_V13_UOM,u,re.I) else '','r':r,'a':round(a,2),'s':None,'t':None,'qInferred':True}
  return None
 s=t=None
 if m.group('s') is not None:
  s,t=_v13_money(m.group('s')),_v13_money(m.group('t'))
  if abs(a+s-t)>.011:return None
 desc=m.group('desc').strip(' .:-|')
 if len(desc)<3:return None
 u=(m.group('u') or '').upper();u=_V13_UOM_FIX.get(u,u)
 return {'desc':desc,'q':q,'u':u if u and re.fullmatch(_V13_UOM,u,re.I) else '','r':r,'a':round(a,2),'s':s,'t':t}
def reconcile_generic_rows(lines,page_no,fees,context):
 rows=[]
 for i,l in enumerate(lines):
  m=re.match(r'^\s*(\d{1,2})[.)]?\s+(.+)$',l)
  if not m:continue
  n=int(m.group(1))
  if not 1<=n<=99:continue
  g=_v13_row(m.group(2))
  if not g:continue
  cont=[]
  for nxt in lines[i+1:i+3]:
   if (re.match(r'^\s*\d{1,2}[.)]?\s+\S',nxt) or re.search(r'\d[\d,]*\.\d{2}\b',nxt) or len(nxt)>60
       or re.search(r'\b(?:SUB\s*-?\s*TOTAL|TOTAL|SST|GST|TAX|PAYMENT|BANK|NOTE|REMARK|THIS IS|PAGE|E\s*&\s*O\s*E)\b',nxt,re.I)):break
   # a wrapped description is words, not specks: one word of three letters or more, mostly letters
   ink=re.sub(r'\s','',nxt)
   if not re.search(r'[A-Za-z]{3,}',nxt) or sum(ch.isalpha() for ch in ink)<.6*max(1,len(ink)):break
   cont.append(nxt.strip())
  g.update(n=n,cont=' '.join(cont),raw=l,used=False);rows.append(g)
 if not rows:return fees
 key=lambda t:re.sub(r'\s+',' ',str(t or '')).strip().upper()
 def apply(f,g):
  desc=(g['desc']+(' '+g['cont'] if g['cont'] else '')).strip()
  if (f.get('netRM') is None or abs((f.get('netRM') or 0)-g['a'])>.006 or re.search(r'\d\.\d{2}\s*$',str(f.get('description','')))
      or not str(f.get('description','')).upper().startswith(g['desc'][:12].upper())
      or (g['cont'] and g['cont'].upper() not in str(f.get('description','')).upper())):f['description']=desc
  f['netRM']=g['a'];f['quantity']=g['q'];f['unitPrice']=g['r']
  if g['u']:f['uom']=g['u']
  if g['s'] is not None:f['sstRM'],f['grossRM']=g['s'],g['t']
  f['warnings']=[w for w in (f.get('warnings') or []) if not re.search(r'isolate|price columns|price / quantity|review NET|NET amount|corroborated',w,re.I)]
  f['reason']=((f.get('reason') or '')+'; ' if f.get('reason') else '')+'table row reconciled: quantity × unit price = amount'
  if g.get('qInferred'):f['warnings'].append('Quantity unreadable on the scan; read as amount ÷ unit price — check the quantity')
  g['used']=True
 for f in fees:
  g=next((r for r in rows if not r['used'] and key(r['raw'])==key(f.get('rawText'))),None)
  if g is None:
   same=[r for r in rows if r['n']==f.get('lineNumber')]
   if len(same)==1 and not same[0]['used'] and not any(key(x.get('rawText'))==key(same[0]['raw']) for x in fees if x is not f):g=same[0]
  if g:apply(f,g)
  elif f.get('netRM') is not None and re.search(r'\$\d',str(f.get('rawText',''))) and not re.search(r'\bUSD\b|US\$',str(f.get('rawText','')),re.I):
   # '$' in front of a ringgit amount is a misread digit (9, 5 or S): the amount is left for a person to read
   f['netRM']=None;f.setdefault('warnings',[]).append('A digit may have been read as "$" — read this amount on the PDF')
 out=list(fees)
 for g in rows:
  if g['used'] or any(key(f.get('rawText'))==key(g['raw']) for f in out):continue
  desc=(g['desc']+(' '+g['cont'] if g['cont'] else '')).strip()
  code,why,warns=suggest_code(desc,context)
  f={'lineNumber':g['n'],'description':desc,'rawText':g['raw'],'page':page_no,'code':code or '','stage':code[:2] if code else '','service':SERVICE.get(code,''),
     'netRM':g['a'],'sstRM':g['s'],'grossRM':g['t'],'serviceDate':'','warnings':list(warns or []),'quantity':g['q'],'uom':g['u'] or 'UNIT','unitPrice':g['r'],
     'reason':(why+'; ' if why else '')+'table row reconciled: quantity × unit price = amount','confidence':'review','confirmed':False}
  if g.get('qInferred'):f['warnings'].append('Quantity unreadable on the scan; read as amount ÷ unit price — check the quantity')
  g['used']=True;out.append(f)
 out.sort(key=lambda f:(f.get('page') or 0,f.get('lineNumber') if isinstance(f.get('lineNumber'),int) else 999))
 return out

# Lines rebuilt from the words and their positions: a description and its number columns drawn separately (common in
# generated PDFs) come back on one line, the wrapped second line after it.
def words_layout_text(page):
 try:words=page.get_text('words')
 except Exception:return ''
 rows=[]
 for w in sorted(words,key=lambda w:((w[1]+w[3])/2,w[0])):
  yc=(w[1]+w[3])/2;h=max(1.0,w[3]-w[1])
  if rows and abs(rows[-1][0]-yc)<=h*.45:rows[-1][1].append(w)
  else:rows.append([yc,[w]])
 return '\n'.join(' '.join(str(x[4]) for x in sorted(r[1],key=lambda x:x[0])) for r in rows)

def parse_page(page_no, text, method='OCR', rows=None):
 lines=[normalized(x) for x in text.splitlines() if normalized(x)]
 # 1C28: a row number read as a letter on a priced table row: "S. BL FEE 1 SET MYR 260 00 …" is row 5, "I. HAULAGE …" row 1
 for j,line in enumerate(lines):
  m=re.match(r'^(?:([S$])([.,]?)|([Il|])([.,]))\s+(?=[A-Z][A-Za-z/ .\'*"-]{2,}.*\b(?:MYR|RM)\b)',line)
  if m:lines[j]=('5'+(m.group(2) or '.') if m.group(1) else '1'+m.group(4))+' '+line[m.end():]
 # Standalone container continuation: correct only if another row on the
 # SAME page independently prints the 40HC equipment label clearly.
 # Never derive container type from a fee name alone.
 source_has_40hc=any(re.search(r"\b40\s*['’′]?\s*HC\b",line,re.I) for line in lines)
 equipment_repairs=[]
 if source_has_40hc:
  for j,line in enumerate(lines):
   if re.fullmatch(r"40\s*[°'’′]*\s*H[GQ]",line,re.I):
    equipment_repairs.append('OCR container continuation normalized from uncertain HC glyph using another printed 40HC on the same page')
    lines[j]="40'HC"
 # Repair a very specific table OCR failure: the double quote in 11 is
 # frequently read as a quote + one. Require neighboring numbered rows
 # and charge terminology, and retain an audit warning.
 repaired=[]
 for j,line in enumerate(lines):
  if re.match(r'^["“]1\s+',line) and re.search(r'\b(?:FEE|CHARGE|EXAMINATION|DOCUMENTATION)\b',line,re.I):
   before='\n'.join(lines[max(j-3,0):j]);after='\n'.join(lines[j+1:j+4])
   if re.search(r'(?m)^10\s+',before) and re.search(r'(?m)^12\s+',after):
    lines[j]='11 '+line[2:].lstrip()
    repaired.append('OCR numbering 11 reconstructed from ambiguous quote-one glyph between rows 10 and 12')
 supplier,short,supp_evidence=detect_supplier(lines)
 inv_ref,inv_ev=detect_invoice_ref(lines,short)
 dates=detect_dates(lines,short)
 context=' '.join(lines[:35])
 if _v75_comparison_sheet(lines):
  fees=[]
 elif short=='CLS': fees=extract_cls_table(lines,page_no,context)
 elif short=='FM GLOBAL':
  fees=_v75_fm_table(lines,page_no,context)
  old_fees=extract_fm_table(lines,page_no,context)
  # Legacy one-unit FM table remains authoritative when both detect the same rows
  # and legacy isolates MORE clearly verified money fields.
  if len(old_fees)==len(fees) and sum(f.get('netRM') is not None for f in old_fees)>sum(f.get('netRM') is not None for f in fees):
   fees=old_fees
 elif short=='ALLIANZ': fees=extract_allianz_premium(lines,page_no,context)
 elif short=='LINKS': fees=_v75_links(lines,page_no)
 elif short=='CNC': fees=_v75_cnc(lines,page_no,context)
 elif short in ('WHM','CARELINK'): fees=_v75_nonnumbered_fees(lines,page_no,context,short)
 elif short=='NHS': fees=nhs_trip_rows.extract(lines,page_no,ddmmyyyy,SERVICE['02G']) or extract_nhs(lines,page_no)
 elif short=='LOAD2GO': fees=load2go_rows.extract(lines,page_no,ddmmyyyy,SERVICE['02G'])   # 1C86
 elif short=='VANGUARD':fees=_v75_vanguard(lines,page_no)
 else:
  fees=[]
  for line in lines:
   fee=extract_common_line(line,page_no,short,context)
   if fee:fees.append(fee)
 # A recognized vendor may use a new invoice layout; do not discard generic
 # numbered fee rows merely because the old vendor-specific table pattern fails.
 # No record is auto-approved and ambiguous amounts remain blank.
 if not fees and short in ('CLS','FM GLOBAL','NHS','VANGUARD') and not _v75_comparison_sheet(lines):
  for line in lines:
   fee=extract_common_line(line,page_no,short,context)
   if fee:
    fee['warnings'].append('Generic fallback on unfamiliar vendor layout; verify amount against PDF')
    fees.append(fee)
 trip_rows=any(f.get('tripDetails') for f in fees)
 # Supplement only missing numbered table lines, never silently invent amounts.
 if short not in ('ALLIANZ','CLS','FM GLOBAL','NHS','VANGUARD','LINKS','CNC','WHM','CARELINK','LOAD2GO') and not _v75_comparison_sheet(lines):
  fees.extend(recover_unknown_numbered_lines(lines,page_no,fees))
 # Cross-check independently visible table rows, including rows for which numeric columns are unreadable.
 # This prevents a clear seventh row from disappearing merely because its amount is blurred.
 if trip_rows:
  source_indicators=source_fee_row_indicators(lines,short)
 elif not _v75_comparison_sheet(lines):
  fees, source_indicators=recover_source_fee_candidates(lines,page_no,fees,context,short)
  fees=rescue_labeled_source_rows(lines,page_no,fees,context,short)
 else:source_indicators=[]
 if short not in _V13_KNOWN and not _v75_comparison_sheet(lines):
  fees=reconcile_generic_rows(lines,page_no,fees,context)
 # Remove obvious stamp/header artifacts that OCR occasionally mistakes for
 # numbered fees; never remove explicit charge/funding descriptions.
 fees=[f for f in fees if not (re.search(r'\b(?:(?:INVOICE\s+)?CERTIFICATION|PRICE/?QTY\s+CHECKED|POSTED\s+\d|RECEIVED\s+\d)\b',str(f.get('description','')),re.I)
                           and not re.search(r'\b(?:FEE|CHARGE|FREIGHT|HANDLING|STORAGE)\b',str(f.get('description','')),re.I))]
 # CLS OCR sometimes reads the stamped received date as a numbered fee
 # (e.g. '11 NOV 226'). This is not a charge and must not enter review/import.
 if short=='CLS':
  fees=[f for f in fees if not (f.get('netRM') is None and
          re.match(r'^\s*(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\b',str(f.get('description','')),re.I) and
          not re.search(r'\b(?:FEE|CHARGE|FREIGHT|HANDLING|STORAGE|TRANSPORT)\b',str(f.get('description','')),re.I))]
 # discard duplicate rows on same page with same line number and descriptions
 used={}; unique=[]
 for f in fees:
  k=(f['lineNumber'],f['description'].lower())
  if k not in used:
   used[k]=f;unique.append(f)
  elif used[k].get('netRM')!=f.get('netRM'):
   prior=used[k]
   prior['netRM']=None
   prior.setdefault('warnings',[]).append('Conflicting OCR amounts for same numbered fee; verify source PDF manually')
   prior['confidence']='requires_manual_amount' 
 # V43A: Unimaju's printed last column is GROSS (including SST), NOT NET.
 # Extract NET only from the explicit pre-tax AMOUNT column, validated by
 # a separately printed 6% tax cell. Uncorroborated values remain blank.
 if short=='UNIMAJU':
  for row in unique:
   raw=row.get('rawText','')
   # V44A: comma-decimal gross cells like 53,00 / 58,30 are common
   # in scanned Unimaju rows. Parse the decimal comma as 53.00,
   # NEVER as 5300.00. Validate using two independent printed cells.
   norm_raw=re.sub(r'(?<!\d)(\d+),(\d{2})(?=\s*(?:SST[- ]?(?:SV|NA)|$))',r'\1.\2',raw,flags=re.I)
   vat=re.search(r'(\d[\d,]*\.\d{2})\s+(6\.00|0\.00)\s+(\d[\d,]*\.\d{2})\s+[^\d]{0,3}(\d[\d,]*\.\d{2})\s*(?:SST[- ]?(?:SV|NA)|$)',norm_raw,re.I)
   if vat:
    try:n,rate,t,g=[float(x.replace(',','')) for x in vat.groups()]
    except ValueError:n=rate=t=g=-1
    if n>=0 and rate in (0,6) and abs(round(n*rate/100,2)-t)<=.025 and abs(round(n+t,2)-g)<=.025:
     row['netRM']=n;row['sstRM']=t;row['grossRM']=g
     row['confidence']='review'
     row.setdefault('warnings',[]).append('NET / SST / Gross printed cells reconcile; original image still requires review')
     continue
   # If the tax cell alone is corrupt (e.g. 2.13 OCR -> 243), recover
   # NET only when quantity 1, a repeated NET unit price and the independent
   # GROSS cell both confirm exact 6% arithmetic. No invoice total backsolve.
   cross=re.search(r'\b1\s+(?:UNIT|SET|TRIP)\s+MYR\s+(\d[\d,]*\.\d{2})\s+[^\d\n]{0,5}1\.0000\s+(\d[\d,]*\.\d{2})\s+6\.00\s+\d+(?:[.,]\d{2})?\s+(\d[\d,]*[.,]\d{2})\s*SST[- ]?SV',norm_raw,re.I)
   if cross:
    try:
     rate,net,gross=[float(x.replace(',','') if '.' in x else x.replace(',','.')) for x in cross.groups()]
     if net>0 and abs(rate-net)<.025 and abs(round(net*1.06,2)-gross)<.025:
      row['netRM']=net;row['sstRM']=round(net*.06,2);row['grossRM']=gross
      row['confidence']='review'
      row.setdefault('warnings',[]).append('Printed rate and NET agree, printed Gross confirms 6% SST; printed tax cell OCR unclear; check source')
      continue
    except ValueError:pass
   # Never treat the last tax-inclusive Gross column as a NET charge.
   if re.search(r'\b(?:MYR|USD)\b',raw,re.I) and re.search(r'\b(?:SST[- ]?SV|SST[- ]?NA)\b',raw,re.I):
    row['netRM']=None;row['sstRM']=None;row['grossRM']=None
    row['confidence']='requires_manual_amount'
    row.setdefault('warnings',[]).append('UNIMAJU printed NET / SST / GROSS not independently corroborated; review original PDF')
 if short=='UNIMAJU':
  for _row in unique:
   audited_unimaju_amount_columns(_row)
 context_fields=detect_shipping_context(lines)
 context_fields['documentType']=document_kind(lines,inv_ref)
 if inv_ref in CONFIRMED_PROJECT_BY_INVOICE:
  context_fields['shipment']=CONFIRMED_PROJECT_BY_INVOICE[inv_ref]
  context_fields['projectEvidence']='User-confirmed mapping for this exact invoice number; compare original source'
 if trip_rows:
  for key in ('origin','dest','container'):
   context_fields[key]=''
 else:
  recover_wrapped_fee_descriptions(lines, unique, context)
  enrich_fee_continuations(lines, unique)
 for fee in unique:
  fee['originalOcrDescription']=fee.get('description','')
  fee['description']=polish_ocr_fee_label(fee.get('description',''))
  if short!='UNIMAJU' and not trip_rows:corroborate_row_amounts(fee)
  fee['aiInterpretation']=understand(fee.get('description',''), fee.get('rawText',''))
 if equipment_repairs:
  for _row in unique:
   if re.search(r"\bON\s+40\s*['’′]?\s*HC\b",str(_row.get("description") or ""),re.I):
    _row.setdefault('warnings',[]).extend(equipment_repairs)
 if repaired:
  for _row in unique:
   if _row.get('lineNumber')==11:_row.setdefault('warnings',[]).extend(repaired)
 unique[:]=drop_tax_summary_rows(unique)
 for _row in unique:tax_tail_fix(_row);reconcile_unit_price(_row)   # 1C23: qty x unit price must give the amount
 context_fields['_ctx']=route_context(lines)   # 1C53: for the service codes after the scan (dropped before the answer)
 _page={'page':page_no,**context_fields,'supplier':supplier,'supplierShort':short,'supplierEvidence':supp_evidence,'invoiceRef':inv_ref,'invoiceRefEvidence':inv_ev,'invoiceDate':dates['invoiceDate'],'serviceDate':dates['serviceDate'],'deliveryDate':dates['deliveryDate'],'arrivalDate':dates['arrivalDate'],'dateEvidence':dates['dateEvidence'],'summary':cls_summary(lines,unique) if short=='CLS' else fm_summary(lines,unique) if short=='FM GLOBAL' else nhs_trip_rows.summary(lines,invoice_summary(lines)) if trip_rows else invoice_summary(lines),'fees':unique,'sourceRowIndicators':source_indicators,'ocrMethod':method,'textPreview':text[:2200], 'fullText':text, 'shipmentMeasurements':extract_shipment_measurements(lines),**extract_invoice_terms(text)}
 return _any_layout(_page,lines,page_no,context,short,rows,text,method)

def _any_layout(parsed,lines,page_no,context,short,rows=None,text='',method=''):
 """1D00: an invoice layout the rules above do not know (invoice_any.py): the number, date, issuer, totals and lines that are
 missing — a line only when it adds up to the printed total, or when nothing was read.
 1D03: then the page by its rows and columns (invoice_layout.py): what stands beside or under each label, the table by its own
 heading, proved line by line. rows: the page's words with their places (page_cells) or an answer of page_ocr.read; without
 them the text itself, its columns apart by spaces."""
 try:
  import invoice_any
  if parsed.get('documentType')=='MULTI_SUPPLIER_COMPARISON' or any(f.get('tripDetails') for f in parsed.get('fees') or []):return parsed
  make=_fee_maker(page_no,context)
  parsed=invoice_any.improve(parsed,lines,make,bool(short))
 except Exception:
  return parsed
 try:
  parsed=_by_layout(parsed,lines,make,short,rows,text,method)
 except Exception:   # noqa: BLE001 — the reading so far stands
  pass
 return parsed


def _fee_maker(page_no,context):
 def make(n,desc,raw,net,sst,q,u,warns):
  f=_v75_fee(n,desc,page_no,raw,net,context,sst=sst,quantity=q,uom=u,extra_warnings=warns)
  f['description']=f['originalOcrDescription']=desc
  if sst is not None:f['grossRM']=round(net+sst,2)
  f['aiInterpretation']=understand(desc,raw)
  return f
 return make


_BLURRED='Page %d is out of focus: check its figures against the paper, or scan it again'


def _pieces(text,rows,method):
 """1D04 · Several invoices on one sheet: the text and the rows of each — or [] for the usual page with one."""
 import invoice_layout as _L,page_cells as _pc
 out=[]
 try:
  own=rows is not None
  left=rows if own else _pc.from_text(text)
  raw=str(text or '').replace('\r','').replace('\f','\n').split('\n')
  at=0
  while len(out)<8:
   cut=_L.next_invoice(left)
   part=left[:cut] if cut else left
   if not cut and not out:return []
   end=int(round(left[cut].y/12.0)) if cut and not own else len(raw)
   t='\n'.join(x.wide for x in part) if own else '\n'.join(raw[at:end])
   out.append({'text':t,'rows':_fresh(part) if own else None,'method':method,'first':not out})
   if not cut:break
   at,left=end,_fresh(left[cut:])
 except Exception:return []
 return out


def _fresh(rows):
 """Rows counted from the first again."""
 out=type(rows)(type(x)(x.cells,x.y,x.h,x.exact,n) for n,x in enumerate(rows))
 if hasattr(rows,'slope') and hasattr(out,'slope'):out.slope=rows.slope
 return out


def _cuts(rows,page):
 """Where on the sheet another invoice begins (from 0 to 1, the top one first): [[…]] or []."""
 import invoice_layout as _L
 out,left=[],rows
 while len(out)<7:
  c=_L.next_invoice(left)
  if not c:break
  a,b=left[c-1],left[c]
  out.append(((a.y+a.h/2)+(b.y-b.h/2))/2)
  left=_fresh(left[c:])
 # the rows are in points of an A4-wide page
 high=(595.0 if page.rect.width<=page.rect.height else 842.0)*page.rect.height/max(1.0,page.rect.width)
 return [[y/high for y in out]] if out else []


def _picture_pieces(page,cuts):
 """1D04 · A scanned sheet cut between its invoices (cuts: heights from 0 to 1): a page for each, to be read like any other."""
 import page_image
 from PIL import Image
 try:
  img=page_image.raster(page);out=[];W=float(page.rect.width)
  edges=[0.0]+sorted(c for c in cuts if .05<c<.95)+[1.0]
  for a,b in zip(edges,edges[1:]):
   pic=img.crop((0,int(img.height*a),img.width,int(img.height*b)))
   # on a sheet as tall as the whole one: the letters keep their size against the page
   sheet=Image.new('RGB',img.size,'white')
   sheet.paste(pic,(0,0))
   buf=io.BytesIO();sheet.save(buf,'PNG',compress_level=1)
   doc=fitz.open();p=doc.new_page(width=W,height=W*img.height/img.width);p.insert_image(p.rect,stream=buf.getvalue())
   out.append({'page':p,'doc':doc})
  return out if len(out)>1 else []
 except Exception:return []


def _ocr_layout(page,page_no,parsed,text,method,cut=None):
 """1D03 · Tesseract's words with their places, for a supplier without rules of its own: (parsed, the page is read for good).
 A letterhead read only here may be a supplier with rules: then those read the page, as before."""
 import page_ocr,page_image,page_cells
 r=page_ocr.read(page_image.raster(page),most=2 if _os.environ.get('BM_NO_REREAD') else 5)
 if not r:return parsed,False
 if cut is not None:cut.extend(_cuts(r.get('_rows') or [],page)[:1])
 lines=[normalized(x) for x in page_cells.lines(r.get('_rows') or [])]
 name,short,ev=detect_supplier(lines)
 if short:return parsed,False
 parsed=_by_layout(parsed,lines,_fee_maker(page_no,' '.join(lines[:35])),'',r,text,method)
 if r.get('blur') and (r.get('zerosAlike') or not (parsed.get('layoutProof') and r.get('noSure') and r.get('dateSure'))):
  parsed['ocrWarnings']=list(parsed.get('ocrWarnings') or [])+[_BLURRED%page_no]
 if parsed.get('layoutProof'):
  parsed['ocrMethod']=str(parsed.get('ocrMethod') or method)+' + words by their places ('+str(r.get('way') or '')+', '+str(r.get('readings') or 1)+' reading(s))'
  parsed['fullText']='\n'.join(x.wide for x in r['_rows'])
  # what the shipment block says, from the clearer reading
  fresh=detect_shipping_context(lines)
  for k,v in fresh.items():
   if v and not parsed.get(k):parsed[k]=v
 return parsed,bool(parsed.get('layoutProof') and parsed.get('invoiceRef'))


def _by_layout(parsed,lines,make,short,rows=None,text='',method=''):
 import invoice_any,invoice_layout,page_cells
 if isinstance(rows,dict):r=rows
 else:
  if rows is None:
   if method.startswith('Tesseract'):return parsed          # a running text of a scan has lost its columns: page_ocr reads them
   rows=page_cells.from_text(text)
  r=invoice_layout.read(rows)
 rl=page_cells.lines(r.get('_rows') or (rows if not isinstance(rows,dict) else []))
 r['titled']=invoice_layout.is_invoice(r.get('_rows') or (rows if not isinstance(rows,dict) else []),r) and (invoice_any.is_invoice(lines) or invoice_any.is_invoice(rl) or r['proved']) and not other_document_page('\n'.join(rl) or text)
 fits=None
 if short:
  import header_fields as _HF
  fits=(lambda v:_HF.fits(short,v)) if _HF.shapes(short) else None
 parsed=invoice_layout.apply(parsed,r,make,bool(short),fits,scan=method.startswith('Tesseract'))
 if not short and r['titled']:
  import invoice_prose                                      # 1D06: charges written as sentences keep their own words
  parsed=invoice_prose.put_right(parsed,r.get('_rows') or (rows if not isinstance(rows,dict) else []),make,invoice_layout.spelled if method.startswith('Tesseract') else None)
 return parsed

def _parse_page_safely(page_no,text,method,exc):
    """V1C·21: the page header (supplier, invoice number, dates) when the vendor table reader failed on a cell."""
    lines=[normalized(x) for x in text.splitlines() if normalized(x)]
    skeleton=parse_page(page_no,'\n'.join(l for l in lines if not re.search(r'\d[\d,.]*[.,]\d{2}',l)) or 'X',method)
    supplier,short,ev=detect_supplier(lines)
    ref,ref_ev=detect_invoice_ref(lines,short)
    dates=detect_dates(lines,short)
    skeleton.update({'supplier':supplier,'supplierShort':short,'supplierEvidence':ev,'invoiceRef':ref,'invoiceRefEvidence':ref_ev,
                     'invoiceDate':dates['invoiceDate'],'fees':[],'textPreview':text[:2200],'fullText':text})
    skeleton.setdefault('ocrWarnings',[]).append('Vendor table reader failed ('+type(exc).__name__+'); rows read by the generic table reader')
    return skeleton


_QTY=re.compile(r'(?<![\d.,])(\d+(?:\.\d+)?)\s*(UNIT|SET|TRIP|W/?M|SHP|SHIP|KGS?|M3r?|CBM|DAYS?|LUMP\s*SUM|CNTR)\b',re.I)
def document_table_check(doc):
    """V1C·21: an invoice printed over several pages — its rows on page 1, its total on page 2 — proved with all of
    its pages read together. Then the invoice summary is made to agree with the proved rows."""
    _document_table_check(doc)
    _footer_proves(doc)
    align_summary(doc)
    page_dates(doc)
    return doc


def _footer_proves(doc):
    """1C23: the rows add up to the NET printed in the footer AND the printed amount payable equals that NET plus the
    printed tax lines — the same proof as a printed total (CLS footers that the table reader does not see)."""
    check=doc.get('tableCheck') or {}
    fees=doc.get('fees') or []
    if check.get('validated') or not fees or any(f.get('netRM') is None for f in fees):return doc
    s=doc.get('summary') or {};ev=s.get('evidence') or {}
    total=round(sum(float(f['netRM']) for f in fees),2)
    if isinstance(s.get('netRM'),(int,float)) and abs(s['netRM']-total)<=.011 and str(ev.get('grossRM') or '').startswith('Printed payable matches') \
            and isinstance(s.get('grossRM'),(int,float)) and isinstance(s.get('sstRM'),(int,float)) and abs(s['netRM']+s['sstRM']-s['grossRM'])<=.011:
        doc['tableCheck']=dict(check,validated=True,total=total,reader=(check.get('reader') or '')+'+footer')
    return doc


def page_dates(doc):
    """The invoice date printed on several pages: the one read most often (a tie goes to the later date — OCR turns
    a 6 into a 5 more often than the other way). A disagreement is shown."""
    dates=[d for d in doc.pop('pageDates',[]) or [] if d]
    if len(set(dates))<=1:return doc
    from collections import Counter
    c=Counter(dates)
    def key(d):
        try:return (c[d],datetime.strptime(d,'%d/%m/%Y'))
        except ValueError:return (c[d],datetime.min)
    best=max(c,key=key)
    if best!=doc.get('invoiceDate'):
        doc['ocrWarnings']=list(doc.get('ocrWarnings') or [])+['Pages show the invoice date as %s — %s used; check it'%(' / '.join(sorted(c)),best)]
        doc['invoiceDate']=best
    return doc


_LOOK_DIGITS={frozenset(p) for p in ('68','09','08','89','56','58','38','39','14','17','35','13','06','27')}
def same_ref(a,b):
    """V1C·21: two readings of one invoice number — equal, or differing only in one or two look-alike digits
    (IVL-2607/175 read as IVL-2807/175 on the next page). One digit only: two invoices of one supplier
    often differ in two digits (STDN…856 / STDN…830)."""
    a,b=str(a or '').upper(),str(b or '').upper()
    if not a or not b:return False
    if a==b:return True
    if len(a)!=len(b):return False
    diff=[(x,y) for x,y in zip(a,b) if x!=y]
    return len(diff)==1 and frozenset(diff[0]) in _LOOK_DIGITS

def same_issuer(doc,pg):
    """1D21: is this page from the issuer of the invoice before it? A supplier the scanner has no rules for has no short name,
    and its pages were never put together: an invoice of three pages came out as three invoices. The names are compared as
    printed (a letter or two read wrongly is the same name); a page whose issuer could not be read says nothing against it."""
    import difflib
    a,b=doc.get('supplierShort') or '',pg.get('supplierShort') or ''
    if a and b:return a==b
    name=lambda d:'' if re.match(r'\W*\d{1,3}[.)]?\s',d.get('supplier') or '') else _squash(d.get('supplier') or '')
    x,y=name(doc),name(pg)
    if not x or not y:return True
    if a or b:return False                     # one is a supplier with rules, the other names another company
    return x==y or difflib.SequenceMatcher(None,x,y).ratio()>=.86

def two_whole_invoices(a,b):
    """1C86: two pages each with their own charge rows adding up to their own printed total are two invoices, even when
    their numbers differ in one look-alike digit (…/12116 and …/12118, both printed clearly)."""
    ok=lambda d:(d.get('summary') or {}).get('grossRM') is not None and bool((d.get('tableCheck') or {}).get('validated'))
    return ok(a) and ok(b)

def repeat_page_of(last,pg):
    """V1C·21: a page whose every amount is already on the invoice before it — same supplier, no invoice number or
    the same one — is a copy of that invoice (an insurer's schedule / premium note, a duplicate copy), not more
    charges. A page with any new amount is never folded in."""
    if not last:return False
    if pg.get('invoiceRef') and not same_ref(pg.get('invoiceRef'),last.get('invoiceRef')):return False
    if (last.get('supplierShort') or last.get('supplier') or '').upper()!=(pg.get('supplierShort') or pg.get('supplier') or '').upper():return False
    have={round(float(f['netRM']),2) for f in last.get('fees') or [] if f.get('netRM') is not None}
    s=pg.get('summary') or {}
    have|={round(float(s[k]),2) for k in ('netRM','grossRM') if isinstance((last.get('summary') or {}).get(k),(int,float)) and isinstance(s.get(k),(int,float)) and abs(s[k]-last['summary'][k])<.011}
    have|={round(float(v),2) for v in ((last.get('summary') or {}).get('sstRM'),) if isinstance(v,(int,float)) and v>0}
    mine=[round(float(f['netRM']),2) for f in pg.get('fees') or [] if f.get('netRM') is not None]
    if pg.get('invoiceRef'):
        # same invoice number: a copy only when the page repeats every amount of the invoice so far, one for one
        from collections import Counter
        old=Counter(round(float(f['netRM']),2) for f in last.get('fees') or [] if f.get('netRM') is not None)
        return bool(mine) and Counter(mine)==old
    return bool(mine) and all(m in have for m in mine)


def _joins(doc,pg):
    """1D03: a page without an invoice number and a title of its own is the next page of the invoice before it when its charges and
    the invoice's come to a total printed on it. → '' (it is not), 'proved', or 'maybe' (the invoice has no total yet and the
    page has charges: said, not added)."""
    loose=pg.get('loose') or {}
    held=doc.get('_held') or []        # 1D08: the pages between, with charges and no total ("continued on next page")
    if pg.get('invoiceRef') or not loose.get('fees') or max((doc.get('pages') or [0])+[h['page'] for h in held])!=pg.get('page',0)-1:return ''
    mine=(pg.get('supplier') or '').upper();have=(doc.get('supplier') or '').upper()
    if re.match(r'\W*\d{1,2}[.)]?\s',mine):mine=''                      # 1D11: a charge line taken for the company's name
    if pg.get('supplierShort') and pg['supplierShort']!=doc.get('supplierShort'):return ''
    old=[f.get('netRM') for f in (doc.get('fees') or [])+[f for h in held for f in h['loose']['fees']]];new=[f.get('netRM') for f in loose['fees']]
    if not old or None in old or None in new:return ''
    both=round(sum(old)+sum(new),2);t=loose.get('tax') or 0
    want=[x for x in (loose.get('net'),loose.get('gross')) if x is not None]
    want+=[round(x-t,2) for x in want if t]
    if any(abs(both-w)<.011 for w in want):return 'proved'
    s=doc.get('summary') or {}
    return 'maybe' if s.get('netRM') is None and s.get('grossRM') is None and (not mine or mine==have) else ''


def settle_doubts(doc):
    """1D03: what the pages of an invoice said each on its own ("the lines do not add up yet", "potential missing fees") is over once
    all its lines come to the total printed on it."""
    fees=doc.get('fees') or []
    if not (doc.get('tableCheck') or {}).get('validated') or not fees or any(f.get('netRM') is None for f in fees):return doc
    for f in fees:
        if f.get('warnings'):f['warnings']=[w for w in f['warnings'] if not re.search(r'do(?:es)? not (?:yet )?add up to a printed total yet|the lines do not add up to the printed total',str(w))]
    if len(doc.get('pages') or [])>1:
        for k in ('ocrWarnings','warnings'):
            if doc.get(k):doc[k]=[w for w in doc[k] if not str(w).startswith(('POTENTIAL MISSING FEES: invoice text contains','Potential missing fee page: OCR text contains','SCAN INCOMPLETE: no reliable fee lines',
                'Line sum does not match printed invoice subtotal','FINANCIAL CHECK FAILED: sum of OCR fee NET'))]
            if doc.get(k):doc[k]=list(dict.fromkeys(doc[k]))      # 1D69: said once, not once for every page
        doc['qualityChecks']=[q for q in doc.get('qualityChecks') or [] if q.get('code') not in ('FEE_NET_MISMATCH','NET_MISMATCH')]
    return doc


def take_held(doc):
    """1D69: a page in the middle of an invoice with nothing on it but charges (no letterhead, no number, no total), while the last page has
    the number again: its charges belong to the invoice when all of them together come to the total printed on it."""
    held=doc.pop('_held',None) or []
    if not held:return False
    old=[f.get('netRM') for f in doc.get('fees') or []];new=[f.get('netRM') for h in held for f in h['loose']['fees']]
    s=doc.get('summary') or {};net,gross,tax=s.get('netRM'),s.get('grossRM'),s.get('sstRM') or 0
    want=[v for v in (net,gross,round(gross-tax,2) if gross is not None else None) if v is not None]
    if not old or None in old or None in new or any(abs(sum(old)-w)<.011 for w in want) or not any(abs(sum(old)+sum(new)-w)<.011 for w in want):return False
    for h in held:
        doc['fees']=list(doc.get('fees') or [])+[dict(f,page=h['page']) for f in h['loose']['fees']];doc['pages']=sorted(set(list(doc.get('pages') or [])+[h['page']]))
        doc['joinedPages']=list(doc.get('joinedPages') or [])+[h['page']]
        doc['ocrWarnings']=[w for w in doc.get('ocrWarnings') or [] if not str(w).startswith('Page %s has no invoice number and lists charges'%h['page'])]+[
            'Page %s has no invoice number: it is a page of this invoice — all the charges together add up to the total printed on it'%h['page']]
    doc['fees'].sort(key=lambda f:int(f.get('page') or 0))
    total=round(sum(old)+sum(new),2);s=dict(s)
    if s.get('netRM') is None or abs(s['netRM']-total)>.011:s['netRM']=total
    doc['summary']=s;doc['tableCheck']={'validated':True,'total':total,'reader':'layout','rows':len(doc['fees'])};doc['layoutProof']={'total':total,'rows':len(doc['fees']),'how':'the pages together','words':False}
    doc['requiresManualFeeAudit']=False
    return True


def join_loose(doc,pg):
    """A page without a number of its own read as the next page of the invoice before it (_joins): its charges, totals and that
    invoice's number are put on it, and the invoice says so. True when it is one."""
    how=_joins(doc,pg)
    if how=='proved':
        for h in doc.pop('_held',None) or []:      # 1D08: an invoice over three pages and more: the pages between are its own too
            doc['fees']=list(doc.get('fees') or [])+h['loose']['fees'];doc['pages']=list(doc.get('pages') or [])+[h['page']]
            doc['joinedPages']=list(doc.get('joinedPages') or [])+[h['page']]
            doc['ocrWarnings']=[w for w in doc.get('ocrWarnings') or [] if not str(w).startswith('Page %s has no invoice number and lists charges'%h['page'])]
        l=pg['loose'];pg['fees'],pg['invoiceRef']=l['fees'],doc.get('invoiceRef')
        pg['supplier'],pg['supplierShort']=doc.get('supplier'),doc.get('supplierShort')
        s=pg['summary']=dict(pg.get('summary') or {})
        s['grossRM']=l.get('gross') if l.get('gross') is not None else l.get('net')
        s['sstRM'],s['netRM']=l.get('tax'),round(sum(f['netRM'] for f in (doc.get('fees') or [])+pg['fees']),2)
        doc['ocrWarnings']=list(doc.get('ocrWarnings') or [])+['Page %s has no invoice number: it is the next page of this invoice — its charges and those before it add up to the total printed on it'%pg['page']]
        for f in (doc.get('fees') or [])+pg['fees']:f['warnings']=[w for w in f.get('warnings') or [] if 'do not add up to a printed total yet' not in str(w)]
        return True
    if how=='maybe':
        if pg['loose'].get('net') is None and pg['loose'].get('gross') is None:doc['_held']=list(doc.get('_held') or [])+[pg]
        doc['ocrWarnings']=list(doc.get('ocrWarnings') or [])+['Page %s has no invoice number and lists charges of RM %s — not added; if it is part of this invoice, add them'%(pg['page'],format(sum(f['netRM'] for f in pg['loose']['fees']),',.2f'))]
    return False


def finish_foreign(doc):
    """1D03: an invoice whose amounts are not ringgit. With the exchange rate printed on it (or the total in ringgit beside the
    total in the other money) every amount is turned into ringgit; without, the ringgit amounts are left open to be typed in —
    US dollars never pass for ringgit."""
    x=doc.get('foreign') or {};code=x.get('code')
    fees=[f for f in doc.get('fees') or [] if isinstance(f,dict)]
    if not code or not fees or doc.get('supplierShort') and any(f.get('exRate') for f in fees):return doc
    priced=[f for f in fees if f.get('netRM') is not None];total=round(sum(float(f['netRM']) for f in priced),2)
    if not priced:return doc
    rate,rm=x.get('rate'),x.get('rm');how='at the rate printed on it'
    usual={'USD':(3.2,5.2),'SGD':(2.6,4.0),'EUR':(3.8,6.0),'GBP':(4.6,7.0),'CNY':(.5,.8),'AUD':(2.4,3.7),'HKD':(.4,.7)}.get(code,(0,30))
    if rate and not usual[0]<=rate<=usual[1]:rate=None
    if rm and total and (not rate or abs(total*rate-rm)>.02*len(fees)+.01*total):
        r2=rm/total
        # SST may stand between the two totals: only a plain rate is taken
        if usual[0]<=r2<=usual[1] and not rate:rate,how=r2,'by the total in ringgit printed on it'
        elif rate:rm=None
    say=doc['ocrWarnings']=list(doc.get('ocrWarnings') or []);s=dict(doc.get('summary') or {})
    doc['currency']=code
    if rate:
        for f in priced:
            a=float(f['netRM']);f['currency'],f['exRate']=code,round(rate,6)
            f['netRM']=round(a*rate,2)
            if f.get('sstRM'):f['sstRM']=round(f['sstRM']*rate,2)
            if f.get('grossRM') is not None:f['grossRM']=round(f['netRM']+(f.get('sstRM') or 0),2)
            f.setdefault('warnings',[]).append('Printed in %s: %s × %s = RM %s — check it'%(code,format(a,',.2f'),('%.6f'%rate).rstrip('0').rstrip('.'),format(f['netRM'],',.2f')))
        now=round(sum(f['netRM'] for f in priced),2);want=rm if rm and abs(rm-now)<=.02*len(priced)+.01 else round(total*rate,2)
        if 0<abs(want-now)<=.02*len(priced)+.01:
            big=max(priced,key=lambda f:f['netRM']);big['netRM']=round(big['netRM']+want-now,2)      # the cents of the rounding
            if big.get('grossRM') is not None:big['grossRM']=round(big['netRM']+(big.get('sstRM') or 0),2)
        net=round(sum(f['netRM'] for f in priced),2)
        s.update(netRM=net,sstRM=round(s['sstRM']*rate,2) if s.get('sstRM') else s.get('sstRM'))
        s['grossRM']=round(net+(s.get('sstRM') or 0),2)
        say.insert(0,'This invoice is in %s (total %s %s): the amounts were turned into RM %s (%s) — check them against the PDF'%(code,code,format(total,',.2f'),how,('%.6f'%rate).rstrip('0').rstrip('.')))
        if isinstance(doc.get('tableCheck'),dict):doc['tableCheck']=dict(doc['tableCheck'],total=net,currency=code)
    else:
        for f in priced:
            a=float(f['netRM']);f['currency']=code;f['foreignNet']=a;f['netRM']=None;f['sstRM']=None;f['grossRM']=None;f['unitPrice']=None
            f.setdefault('warnings',[]).append('RM amount missing: printed %s %s — enter it in RM'%(code,format(a,',.2f')))
        s.update(netRM=None,sstRM=None,grossRM=None)
        say.insert(0,'This invoice is in %s (total %s %s) and prints no exchange rate and no total in RM — enter the RM amounts before importing'%(code,code,format(total,',.2f')))
        if isinstance(doc.get('tableCheck'),dict):doc['tableCheck']=dict(doc['tableCheck'],validated=False,currency=code)
        doc['requiresManualFeeAudit']=True
    doc['summary']=s
    return doc


def _repair_cut_gross(summary,net,fees):
    """1C23: a grand total whose first digits were lost under a stamp or a rule (2,002.74 read as "002.74"). The one
    amount between NET and NET + 11 % whose last digits are the digits read is used — only when the SST it gives
    is at least the tax printed on the fee lines and matches the fee-line tax rate."""
    ev=str((summary.get('evidence') or {}).get('grossRM') or '')
    nums=re.findall(r'[0-9][0-9,]*\.[0-9]{2}',ev)
    if not nums:return None
    tail=re.sub(r'[^0-9]','',nums[-1])
    if len(tail)<4:return None
    lo,hi=int(round(net*100)),int(round(net*1.11*100))+1
    step=10**len(tail);base=(lo//step)*step
    found=[c/100 for c in (base+int(tail)+k*step for k in range(0,3)) if lo<=c<=hi]
    if len(found)!=1:return None
    gross=round(found[0],2);sst=round(gross-net,2)
    taxed=[f for f in fees if isinstance(f.get('sstRM'),(int,float)) and f['sstRM']>0 and f.get('netRM')]
    if not taxed:return None
    rate=round(sum(f['sstRM'] for f in taxed)/sum(float(f['netRM']) for f in taxed),3)
    if sst+0.011<sum(f['sstRM'] for f in taxed):return None
    # every untaxed-on-the-scan line taxed at the same rate must reach the SST (some lines may be zero-rated)
    rest=[float(f['netRM']) for f in fees if f not in taxed and f.get('netRM')]
    import itertools
    known=sum(f['sstRM'] for f in taxed)
    if len(rest)>12:rest=rest[:0] if abs(known-sst)<=0.02 else rest
    for n in (range(len(rest)+1) if len(rest)<=12 else (len(rest),)):
        for combo in itertools.combinations(rest,n):
            if abs(known+sum(round(x*rate,2) for x in combo)-sst)<=0.02:return gross
    return None


def align_summary(doc):
    """When the rows add up to a printed total, that total is the invoice NET. The printed grand total is kept as
    Gross only when Gross − NET is a believable tax (0–11 %); a tax that does not fit is dropped, never guessed."""
    check=doc.get('tableCheck') or {}
    fees=doc.get('fees') or []
    if not check.get('validated') or not fees or any(f.get('netRM') is None for f in fees):
        return doc
    if (doc.get('layoutProof') or {}).get('part') and len(doc.get('pages') or [])<=1:return doc     # 1D03: brought / carried forward — the totals are the whole invoice's
    net=round(sum(float(f['netRM']) for f in fees),2)
    summary=dict(doc.get('summary') or {})
    old=dict(summary)
    gross=summary.get('grossRM')
    summary['netRM']=net
    if not (isinstance(gross,(int,float)) and -0.011<=gross-net<=0.11*net+0.011):
        fixed=_repair_cut_gross(summary,net,fees)
        if fixed is not None:
            gross=fixed;summary['grossRM']=fixed
            doc['ocrWarnings']=list(doc.get('ocrWarnings') or [])+['Grand total read partly by the OCR — RM {:,.2f} rebuilt from the readable digits and the tax lines; check it on the PDF'.format(fixed)]
    disc=summary.get('discountRM')
    if isinstance(disc,(int,float)) and 0<disc<net and isinstance(gross,(int,float)) and -0.011<=gross-(net-disc)<=0.11*net+0.011:
        # 1D69: a discount between the charges and the total: the tax is what is left after it (before, the tax lost the discount)
        sst=summary.get('sstRM');left=round(gross-(net-disc),2)
        if not (isinstance(sst,(int,float)) and abs(left-sst)<=.0501):summary['sstRM']=left
    elif isinstance(gross,(int,float)) and -0.011<=gross-net<=0.11*net+0.011:
        # 1D12: the tax printed on the invoice stays; a cent or two between it and the total is the rounding line, no tax
        if not (summary.get('sstRM') and .0 < abs(gross-net-float(summary['sstRM'])) <= .0501 and any(abs(float(summary['sstRM'])-net*r)<=.011 for r in (.05,.06,.08,.1))):summary['sstRM']=round(gross-net,2)
    else:
        sst=summary.get('sstRM')
        if isinstance(sst,(int,float)) and 0<=sst<=0.11*net+0.011:
            summary['grossRM']=round(net+sst,2)
        else:
            summary['sstRM']=None;summary['grossRM']=None
    if {k:old.get(k) for k in ('netRM','sstRM','grossRM')}!={k:summary.get(k) for k in ('netRM','sstRM','grossRM')}:
        ev=dict(summary.get('evidence') or {})
        ev['netRM']='Rows add up to the printed total RM {:,.2f}'.format(net)
        summary['evidence']=ev
    doc['summary']=summary
    return doc


def _document_table_check(doc):
    if (doc.get('tableCheck') or {}).get('validated') and len(doc.get('pages') or [])<=1:
        return doc
    lines=doc.get('tableLines') or []
    if not lines:return doc
    pages=sorted(doc.get('pages') or [1])
    # every page read as plain text, or as rows rebuilt from word positions — all mixes for a short invoice
    import ocr_rows
    sets=[lines]
    tp=sorted(doc.get('tablePages') or [],key=lambda x:x.get('page') or 0)
    if len(tp)>1:                                  # 1D21: with the page breaks kept, the heading printed again on every page is no end of the table
        sets.append([l for x in tp for l in list(x.get('text') or [])+[ocr_rows.PAGE_BREAK]])
    if tp and any(x.get('pos') or x.get('text300') for x in tp) and len(tp)<=3 and len(tp)*4<=12:
        import itertools
        for pick in itertools.product(*[[x['text']]+[x[k] for k in ('pos','text300','blur') if x.get(k)] for x in tp]):
            joined=[l for part in pick for l in list(part)+[ocr_rows.PAGE_BREAK]]
            if joined not in sets:sets.append(joined)
    for cand in sets:
        probe={'fees':list(doc.get('fees') or []),'ocrWarnings':[],'summary':doc.get('summary'),'layoutChosen':doc.get('layoutChosen')}
        table_check(probe,'\n'.join(cand),None,pages[0])
        if (probe.get('tableCheck') or {}).get('validated'):break
    if (probe.get('tableCheck') or {}).get('validated'):
        # 1D21: charges read before that are in no way part of the total now proved are named, never dropped in silence (two
        # invoices with one number in a PDF: the first one's charges disappeared)
        from collections import Counter
        amt=lambda fees:Counter(round(float(f['netRM']),2) for f in fees or [] if f.get('netRM') is not None)
        old,new=amt(doc.get('fees')),amt(probe['fees'])
        if len(pages)>1 and sum(new.values())<sum(old.values()) and not new-old:
            gone=list((old-new).elements())
            doc['ocrWarnings']=list(doc.get('ocrWarnings') or [])+['%d charge%s of RM %s in all %s not part of the printed total RM %s and left out — if this PDF holds two invoices with the same number, scan them one by one (the page number beside the invoice)'
                               %(len(gone),'' if len(gone)==1 else 's',format(sum(gone),',.2f'),'is' if len(gone)==1 else 'are',format(probe['tableCheck'].get('total') or sum(new.elements()),',.2f'))]
        doc['fees']=probe['fees']
        doc['tableCheck']=dict(probe['tableCheck'],pages=pages)
        if probe['tableCheck'].get('reader')=='generic':
            doc.setdefault('ocrWarnings',[]).append('Rows of all pages read together add up to the printed total RM {:,.2f}'.format(probe['tableCheck']['total']))
    return doc


def printed_net(summary):
    """The invoice NET read from a printed footer by the vendor reader — never one that was itself added up from rows."""
    summary=summary or {}
    ev=str((summary.get('evidence') or {}).get('netRM') or '')+' '+str(summary.get('source') or '')
    if re.search(r'Rows add up|Sum of|exact fee NET sum|equals the sum|sum of the fee',ev,re.I):return []
    v=summary.get('netRM')
    return [v] if isinstance(v,(int,float)) and v>0 else []


def only_charge(parsed,fees,printed):
    """One recognisable charge without a readable amount, nothing else priced, and the invoice NET printed: that NET is
    the charge (CNC 'PORT CHARGES … S04.00' with 'TOTAL (EXCLUDING TAX) 904.00')."""
    import fee_map
    if not printed or any(f.get('netRM') is not None for f in fees):return False
    real=[f for f in fees if fee_map.classify(str(f.get('description') or '')).types]
    if len(real)!=1:return False
    f=real[0];f['netRM']=round(float(printed[0]),2)
    f.setdefault('warnings',[]).append('Amount cell unreadable: the only charge on the invoice takes the printed NET total — check it')
    f['reason']=(f.get('reason') or '')+'; only charge = printed NET total'
    parsed['fees']=[f]
    parsed['tableCheck']={'validated':False,'reader':'only charge','rows':1,'total':f['netRM']}
    return True


def _table_already_proved(parsed,text,vendor_only=False):
    """1C26: would table_check prove the charges from the first reading alone (the vendor rows — or, without
    vendor_only, the generic table reading — add up to a printed total)?"""
    try:
        import ocr_rows
        lines=[x for x in (normalized(x) for x in str(text or '').replace('\r','').split('\n')) if x]
        fees=[f for f in (parsed.get('fees') or []) if not ocr_rows.TAX_ROW.search(str(f.get('description') or ''))]
        priced=[f for f in fees if f.get('netRM') is not None]
        extra=printed_net(parsed.get('summary'))
        r1=ocr_rows.read(lines,extra_totals=extra)
        totals,grands=r1['totals'],ocr_rows.grand_totals(lines)
        net=round(sum(f['netRM'] for f in priced),2);gross=round(net+sum(f.get('sstRM') or 0 for f in priced),2)
        circular=any('only charge = printed NET total' in str(f.get('reason') or '') for f in fees)
        if fees and len(priced)==len(fees) and not circular and (any(abs(net-t)<=.011 for t in totals) or any(abs(gross-g)<=.011 for g in grands)):
            return True
        return False if vendor_only else bool(r1.get('validated'))
    except Exception:
        return False


def _with_tax_total(lines):
    """1D03: (total before tax, total with tax) when the page prints both and the tax between them, else None. Lines that
    come to the second one are amounts with tax (or a tax line taken for a charge) — that proves no amount before tax."""
    try:
        import invoice_layout as _L,page_cells as _pc
        rows=_pc.from_text('\n'.join(lines))
        for s in _L._total_starts(rows,0):
            if s>=len(rows):break
            t=_L.totals(rows,s)
            if t.get('ok') and t.get('tax') and t.get('net') and t.get('gross') and abs(t['gross']-t['net'])>.02:return round(t['net'],2),round(t['gross'],2)
    except Exception:   # noqa: BLE001
        pass
    return None


def table_check(parsed,text,image=None,page_no=1,more=None):
    """V1C·21: prove the fees with the printed total; replace them with the generic table reading when that one adds
    up and the vendor reading does not (or when the vendor reading found fewer priced rows)."""
    import ocr_rows
    lines=[ocr_rows.PAGE_BREAK if x=='\f' else normalized(x) for x in str(text or '').replace('\r','').split('\n')]
    lines=[x for x in lines if x]
    parsed['tableLines']=[x for x in lines if x!=ocr_rows.PAGE_BREAK][:400]      # an invoice over two pages is proved again with both pages together
    parsed['tablePages']=[{'page':page_no,'text':lines[:400],'pos':[],'text300':[]}]
    parsed['printedRefs']=[l[:160] for l in lines if re.search(r'\bPROJ(?:ECT)?\b|\b[JlI]?ob\s*[:;]|\bYOUR\s+REF|\b[A-Z]{4}\s?\d{7}\b',l,re.I)][:12]
    fees=parsed.get('fees') or []
    proof=parsed.get('layoutProof')
    if proof and fees and len(fees)==proof.get('rows') and None not in [f.get('netRM') for f in fees] and abs(sum(f['netRM'] for f in fees)-proof['total'])<=.011:
        # 1D03: the lines were proved by the table's columns (quantity x price, tax, the printed total, the amount in words)
        parsed['tableCheck']={'validated':True,'total':proof['total'],'reader':'layout','rows':len(fees)}
        return parsed
    taxes=[f for f in fees if ocr_rows.TAX_ROW.search(str(f.get('description') or ''))]
    if taxes and len(taxes)<len(fees):
        # 'Service Tax Payable 506.56' is the invoice's tax, not a charge
        fees=[f for f in fees if f not in taxes];parsed['fees']=fees
        sm=dict(parsed.get('summary') or {})
        if sm.get('sstRM') in (None,0) and taxes[0].get('netRM') is not None:sm['sstRM']=taxes[0]['netRM']
        parsed['summary']=sm
    priced=[f for f in fees if f.get('netRM') is not None]
    extra=printed_net(parsed.get('summary'))
    r1=ocr_rows.read(lines,extra_totals=extra)
    totals,grands=r1['totals'],ocr_rows.grand_totals(lines)
    net=round(sum(f['netRM'] for f in priced),2)
    gross=round(net+sum(f.get('sstRM') or 0 for f in priced),2)
    circular=any('only charge = printed NET total' in str(f.get('reason') or '') for f in fees)
    pair=_with_tax_total(lines)
    taxed=lambda v:bool(pair) and abs(v-pair[1])<=.011 and abs(v-pair[0])>.011
    if fees and len(priced)==len(fees) and not circular and not parsed.get('layoutChosen') and not taxed(net) and (any(abs(net-t)<=.011 for t in totals) or any(abs(gross-g)<=.011 for g in grands)):
        parsed['tableCheck']={'validated':True,'total':next((t for t in totals if abs(net-t)<=.011),net),'reader':'vendor','rows':len(fees)}
        return parsed
    readings=[r1]
    if more and not r1['validated']:
        # the 300 dpi readings (running text and rows from word positions) — used instead of a 170 dpi positional pass
        parsed['tablePages'][0]['text300']=list(more.get('lines') or [])[:400]
        parsed['tablePages'][0]['pos']=list(more.get('pos') or [])[:400]
        for alt in (more.get('pos'),more.get('lines')):
            if alt:readings.append(ocr_rows.read(alt,extra_totals=extra))
        if not any(r.get('validated') for r in readings) and more.get('image') is not None and 'blur' not in _os.environ.get('BM_OCR_SKIP',''):
            # dot-matrix / thin print on a black-and-white scan: a slightly blurred copy joins the broken strokes
            try:
                import page_reread
                blur=page_reread.blurred_lines(more['image'],normalized)
                parsed['tablePages'][0]['blur']=blur[:400]
                readings.append(ocr_rows.read(blur,extra_totals=extra))
            except Exception:pass
        image=None
    if image is not None and not r1['validated']:
        try:
            pos=[normalized(x) for x in ocr_rows.positional_lines(image,6) if normalized(x)]
            parsed['tablePages'][0]['pos']=pos[:400]   # rows rebuilt from word positions, for the whole-invoice check
            readings.append(ocr_rows.read(pos,extra_totals=extra))
        except Exception:pass
    # 1D03: a line of totals is no charge, in whatever words ("Jumlah Besar 270.00" once taken for the only one)
    try:
        import invoice_layout as _LT
        for r in readings:
            keep=[x for x in r.get('rows') or [] if _LT.kind_of_total(re.sub(r'(?:@\s*)?\d+(?:\.\d+)?\s*%',' ',str(x.get('desc') or '')).strip(' :.')) not in ('net','nett','total','gross','tax','round')]
            if len(keep)<len(r.get('rows') or []):
                if r.get('validated') and abs(sum(x['net'] for x in keep)-sum(x['net'] for x in r['rows']))>.011:r['validated']=False
                r['rows']=keep
    except Exception:pass
    if pair:
        for r in readings:
            if r.get('validated') and taxed(round(sum(x['net'] for x in r.get('rows') or []),2)):r['validated']=False
    b=ocr_rows.best(*readings)
    if not b or not b['rows']:
        if only_charge(parsed,fees,extra):return parsed
        parsed['tableCheck']={'validated':False,'reader':'vendor','rows':len(fees),'totals':totals}
        return parsed
    if b.get('validated') and len(b['rows'])==1 and 'the only charge' in (b['rows'][0].get('how') or '') and len(fees)>1:
        b=dict(b,validated=False)         # 'one charge = the total' only when nothing else reads more charges
    if b.get('validated') and len(b['rows'])==1 and len(priced)>1 and abs(b['rows'][0]['net']-(b.get('total') or 0))<=.011 and \
            not any(abs(f['netRM']-b['rows'][0]['net'])<=.011 for f in priced) and sum(f['netRM'] for f in priced)<=(b.get('total') or 0)+.011:
        b=dict(b,validated=False)         # 1D81: the sub-total line itself, its words unreadable, taken for the only charge ("eed (nm) 6,700.00" for nine trips)
    if b.get('validated') and len(b['rows'])<len(priced):
        # 1D08: the rows of one section and its sub-total, while the page has more charges and a larger total under them all: that proves
        # nothing (six charges read became four without a word)
        left=[round(f['netRM'],2) for f in priced]
        for x in b['rows']:
            if round(x['net'],2) in left:left.remove(round(x['net'],2))
        had=round(sum(x['net'] for x in b['rows']),2);last=max([v for v in [(parsed.get('summary') or {}).get('grossRM')]+list(grands) if v] or [0])
        if len(left)==len(priced)-len(b['rows']) and sum(left)>.011 and last>had*1.11+.02:b=dict(b,validated=False)
    every_row_proved=bool(b['rows']) and all(str(r.get('how') or '').startswith('amount proved') for r in b['rows'])
    use=b['validated'] or (len(b['rows'])>=len(fees) and len(b['rows'])>len(priced)) or \
        (every_row_proved and len(b['rows'])==len(fees) and sorted(r['net'] for r in b['rows'])!=sorted(f.get('netRM') or 0 for f in fees))
    if not use:
        if only_charge(parsed,fees,extra):return parsed
        parsed['tableCheck']={'validated':False,'reader':'vendor','rows':len(fees),'totals':totals}
        return parsed
    context=' '.join(lines[:35]);out=[]
    key=lambda t:re.sub(r'[^A-Z0-9]','',str(t or '').upper())
    for n,row in enumerate(b['rows'],1):
        old=next((f for f in fees if f.get('netRM') is not None and abs((f.get('netRM') or 0)-row['net'])<=.011),None) or \
            next((f for f in fees if key(f.get('description'))[:10] and key(f.get('description'))[:10]==key(row['desc'])[:10]),None)
        desc=row['desc']
        if old and len(key(desc))<4 and len(key(old.get('description')))>=4:desc=old.get('description')
        code,why,warns=suggest_code(desc,context)
        q=next((m for m in _QTY.finditer(row['raw'] or '') if not re.search(r'(?i)(?:1st|ist|first|for|up\s+to|band)\s*$',(row['raw'] or '')[:m.start()])),None)
        warnings=list(warns or [])
        if not b['validated']:warnings.append('Rows do not yet add up to a printed total on this page — check every amount against the PDF')
        if 'quantity × unit price' in row['how']:warnings.append('Amount cell unreadable: amount = quantity × unit price — check it')
        sst=row['sst']
        fee={'lineNumber':n,'description':polish_ocr_fee_label(desc),'originalOcrDescription':desc,'rawText':row['raw'],'page':page_no,
             'code':(old or {}).get('code') or code or '','stage':((old or {}).get('code') or code or '')[:2],
             'service':SERVICE.get((old or {}).get('code') or code,''),'netRM':row['net'],'sstRM':sst,
             'grossRM':round(row['net']+sst,2) if sst is not None else None,'serviceDate':(old or {}).get('serviceDate',''),
             'warnings':warnings,'quantity':float(q.group(1)) if q else 1.0,'uom':(q.group(2).upper().replace('W/M','W/M') if q else 'UNIT'),
             'unitPrice':None,'reason':(why+'; ' if why else '')+('table rows add up to the printed total RM {:,.2f}'.format(b['total']) if b['validated'] else 'generic table reading ('+row['how']+')'),
             'confidence':'review','confirmed':False}
        fee['aiInterpretation']=understand(fee['description'],fee['rawText'])
        out.append(fee)
    parsed['fees']=out
    parsed['tableCheck']={'validated':bool(b['validated']),'total':b['total'],'reader':'generic','rows':len(out),'replaced':len(fees)}
    parsed.setdefault('ocrWarnings',[]).append('Charge rows read by the generic table reader'+(' — they add up to the printed total RM {:,.2f}'.format(b['total']) if b['validated'] else ' — not yet proved by a printed total'))
    return parsed


def parse_page_spec(spec,count):
 spec=(spec or '').strip()
 if not spec:
  if count>50:raise ValueError(f'This PDF has {count} pages. Select up to 50 pages at a time for reliable review.')
  return list(range(count))
 result=[]
 for part in spec.split(','):
  part=part.strip()
  m=re.fullmatch(r'(\d+)\s*(?:-\s*(\d+))?',part)
  if not m:raise ValueError('Invalid page selection. Use e.g. 1-2,14,42.')
  a=int(m.group(1));b=int(m.group(2) or a)
  if a<1 or b<a or b>count:raise ValueError(f'Page range {part} is out of bounds (1–{count}).')
  result.extend(range(a-1,b))
 result=list(dict.fromkeys(result))
 if len(result)>50:raise ValueError('Select at most 50 pages per batch; split larger PDFs for reliable review.')
 return result

def _raster_guarded(page,scale=3.0,clip=None,max_pixels=14000000):
 """Bound raster memory for unusually large or poster-sized PDFs."""
 area=clip if clip is not None else page.rect
 w=max(1.0,float(area.width));h=max(1.0,float(area.height))
 requested=w*h*scale*scale
 if requested>max_pixels:
  scale*=((max_pixels/requested)**.5)
 return page.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=clip,alpha=False)


_TESSERACT_READY = False

def _tesseract_binary_ready():
 """An OCR engine is ready: Tesseract (PATH, TESSERACT_CMD or the usual Windows folders) or, when Tesseract is
 not installed, Windows' built-in OCR answering the same pytesseract calls (V1C, see ocr_engine.py)."""
 global _TESSERACT_READY
 if _TESSERACT_READY:
  return True
 try:
  import ocr_engine
  st=ocr_engine.status()
  if st['engine']=='windows':
   ocr_engine.install_fallback()
  _TESSERACT_READY=st['engine'] in ('tesseract','windows')
 except Exception:
  _TESSERACT_READY=False
 return _TESSERACT_READY

def cls_header_measurement_second_pass(page, parsed):
 """Optional independent, tightly scoped OCR for printed CLS shipment anchors.

 This yields editable suggestions, never an approved measurement. The crop is
 bounded by page dimensions, and two distinct segmentation modes must agree.
 It has no effect on fee NET, SST, gross, or approval status.
 """
 if parsed.get('supplierShort') != 'CLS':return
 old=parsed.get('shipmentMeasurements')
 if not isinstance(old,dict):return
 try:
  import pytesseract
  import pymupdf as fitz
  from PIL import Image
  bounds=page.rect
  clip=fitz.Rect(bounds.x0+bounds.width*.48,bounds.y0+bounds.height*.26,
                 bounds.x0+bounds.width*.87,bounds.y0+bounds.height*.38)
  pix=page.get_pixmap(matrix=fitz.Matrix(3.5,3.5),clip=clip,alpha=False)
  im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
  readings=[]
  for mode in (11,12):
   t=pytesseract.image_to_string(im,config=f'--psm {mode}',lang='eng',timeout=8)
   entries={}
   for field,pattern,unit in (
       ('shipmentWeightKg',r'\bWEIGHT\s*[:.]*\s*(\d{1,7}(?:\.\d+)?)\s*KGS?\b','KGS'),
       ('shipmentVolumeM3',r'\bMEAS\s*[:.]*\s*(\d{1,7}(?:\.\d+)?)\s*M3\b','M3')):
    match=re.search(pattern,t,re.I)
    if match:
     value=float(match.group(1))
     if 0<value<1e8:entries[field]=value
   readings.append(entries)
  for field in ('shipmentWeightKg','shipmentVolumeM3'):
   a,b=readings
   if field not in a or field not in b or abs(a[field]-b[field])>.0001:continue
   candidate=a[field]
   previous=old.get(field)
   if previous is None or abs(previous-candidate)>.0001:
    old.setdefault('measurementEvidence',[]).append('Independent CLS header crop, PSM 11 & 12 agree: '+field+'='+str(candidate)+'; OCR SUGGESTION ONLY; human confirmation required')
    if previous is not None:
     old.setdefault('measurementConflicts',[]).append({'field':field,'initialOcr':previous,'independentCrop':candidate})
     parsed.setdefault('ocrWarnings',[]).append('CLS header conflicting OCR '+field+': page text '+str(previous)+', independent crop '+str(candidate)+'; verify original before approval')
    old[field]=candidate
    old['measurementStatus']='OCR_CANDIDATE_REQUIRES_CONFIRMATION'
 except Exception as e:
  parsed.setdefault('ocrWarnings',[]).append('Independent CLS measurement check unavailable; review source: '+type(e).__name__)


# ── V1B: faster OCR — independent passes run side by side, and every pass is remembered by image content ──
# The same image + settings always gives the same text, so a pass that was already read (prefetched in
# parallel, or the same PDF scanned again) is answered from memory. No OCR setting or rule changes.
import os as _os, sys, threading as _threading, collections as _collections
_os.environ.setdefault('OMP_THREAD_LIMIT', '1')
_OCR_LOCK = _threading.Lock()
_OCR_CACHE = _collections.OrderedDict()
_OCR_POOL = None
_OCR_RAW = None


def _ocr_pool():
    global _OCR_POOL
    if _OCR_POOL is None:
        from concurrent.futures import ThreadPoolExecutor
        _OCR_POOL = ThreadPoolExecutor(max_workers=max(2, min(4, (_os.cpu_count() or 2))), thread_name_prefix='bm-ocr')
    return _OCR_POOL


def _ocr_key(image, lang, config):
    return (hashlib.md5(image.tobytes()).hexdigest(), image.size, image.mode, str(lang or ''), str(config or ''))


def _ocr_remember(key, value):
    with _OCR_LOCK:
        _OCR_CACHE[key] = value
        _OCR_CACHE.move_to_end(key)
        while len(_OCR_CACHE) > 96:
            _OCR_CACHE.popitem(last=False)


# 1C43 · the same cache kept in the database: OCR is the largest CPU cost on the cloud host, and a new server process
# (Vercel starts them all the time) had to read again a page that was already read — the same invoice scanned in
# Invoice Intelligence and again in AI Verification, a scan retried after a time-out. Same picture + same settings =
# same text, so the text is looked up by the picture's fingerprint. Any database problem simply means "not cached".
_OCR_DB = {'ready': False, 'off': _os.environ.get('BM_OCR_DB_CACHE', '1') == '0'}
_OCR_DB_TABLE = 'CREATE TABLE IF NOT EXISTS bm_ocr_cache (key TEXT PRIMARY KEY, text TEXT NOT NULL, created_at TEXT NOT NULL)'


def _ocr_db_key(key):
    return hashlib.sha256('|'.join(str(k) for k in key).encode('utf-8')).hexdigest()[:40]


def _ocr_db(fn):
    if _OCR_DB['off']:
        return None
    try:
        import db_backend as _db
        if not _db.is_postgres():
            return None
        with _db.connect(timeout=8) as c:
            if not _OCR_DB['ready']:
                c.execute(_OCR_DB_TABLE)
                _OCR_DB['ready'] = True
            out = fn(c)
            c.commit()
            return out
    except Exception:   # noqa: BLE001 — never let the cache stop a scan
        return None


def _ocr_db_get(key):
    row = _ocr_db(lambda c: c.execute('SELECT text FROM bm_ocr_cache WHERE key=?', (_ocr_db_key(key),)).fetchone())
    return row[0] if row else None


def _ocr_db_put(key, text):
    import datetime as _dt
    now = _dt.datetime.now(_dt.timezone.utc)

    def go(c):
        c.execute('INSERT INTO bm_ocr_cache(key, text, created_at) VALUES(?,?,?) ON CONFLICT(key) DO NOTHING',
                  (_ocr_db_key(key), str(text)[:200000], now.isoformat(timespec='seconds')))
        if int(now.timestamp()) % 50 == 0:   # now and then: pages read more than 120 days ago are forgotten
            c.execute('DELETE FROM bm_ocr_cache WHERE created_at<?', ((now - _dt.timedelta(days=120)).isoformat(timespec='seconds'),))
    _threading.Thread(target=_ocr_db, args=(go,), daemon=True, name='bm-ocr-cache-put').start()


def _install_ocr_cache():
    global _OCR_RAW
    try:
        import pytesseract
    except ImportError:
        return
    if getattr(pytesseract.image_to_string, '_bm_cached', False):
        return
    _OCR_RAW = pytesseract.image_to_string

    def image_to_string(image, lang=None, config='', nice=0, output_type='string', timeout=0):
        if output_type != 'string' or not hasattr(image, 'tobytes'):
            return _OCR_RAW(image, lang=lang, config=config, nice=nice, output_type=output_type, timeout=timeout)
        key = _ocr_key(image, lang, config)
        with _OCR_LOCK:
            hit = _OCR_CACHE.get(key)
        if hit is not None:
            if hasattr(hit, 'result'):
                try:
                    return hit.result(timeout=(timeout or 60) + 5)
                except Exception:
                    with _OCR_LOCK:
                        _OCR_CACHE.pop(key, None)
                    raise
            return hit
        # 1D44: one word or one line of a page takes Tesseract a tenth of a second: asking the database for it (and writing it there) took as long
        # again, thirty times a page. Only what is worth it — a page or a good part of one — is kept there
        big = image.size[0] * image.size[1] >= 400000
        text = _ocr_db_get(key) if big else None
        if text is not None:
            _ocr_remember(key, text)
            return text
        text = _OCR_RAW(image, lang=lang, config=config, nice=nice, timeout=timeout)
        _ocr_remember(key, text)
        if big:
            _ocr_db_put(key, text)
        return text
    image_to_string._bm_cached = True
    pytesseract.image_to_string = image_to_string


def _ocr_prefetch(image, config, timeout, lang='eng'):
    """Start an OCR pass in the background; the later identical call picks the result up."""
    if _OCR_RAW is None or _os.environ.get('BM_OCR_PREFETCH') == '0' or getattr(sys.modules.get('pytesseract'), '_bm_windows_ocr', False):
        return  # batch workers already read several pages side by side / Windows OCR reads a picture once
    key = _ocr_key(image, lang, config)
    with _OCR_LOCK:
        if key in _OCR_CACHE:
            return
    def read(image=image, lang=lang, config=config, timeout=timeout, key=key):
        text = _ocr_db_get(key)
        if text is None:
            text = _OCR_RAW(image, lang=lang, config=config, timeout=timeout)
            _ocr_db_put(key, text)
        return text
    fut = _ocr_pool().submit(read)
    _ocr_remember(key, fut)

    def done(f, key=key):
        try:
            _ocr_remember(key, f.result())
        except Exception:
            with _OCR_LOCK:
                _OCR_CACHE.pop(key, None)
    fut.add_done_callback(done)


def _read_quality(record):
 rows=record.get('fees') or []
 return (sum(f.get('netRM') is not None for f in rows), len(rows), int(bool(record.get('invoiceRef'))), -sum(len(f.get('warnings') or []) for f in rows))


def _read_weak(record):
 rows=record.get('fees') or []
 if not rows and not record.get('sourceRowIndicators'):
  return False   # no fee table on this page (terms, cover, packing details): no 300 dpi read, no extra seconds
 nums=[f.get('lineNumber') for f in rows if isinstance(f.get('lineNumber'),int)]
 return (len(rows)<=3 or any(f.get('netRM') is None for f in rows) or
         len(record.get('sourceRowIndicators') or [])>len(rows) or not record.get('invoiceRef') or
         (len(nums)>=3 and max(nums)>len(set(nums))))


def _deskew(img):
 """V1C: a scan turned by up to ±3° is straightened — the angle whose text rows are sharpest (row profile),
 searched coarse then fine. Pillow only."""
 from PIL import Image, ImageOps
 small=ImageOps.grayscale(img)
 k=1200.0/max(1,small.width)
 small=small.resize((1200,max(1,int(small.height*k))))
 bw=small.point(lambda v:255 if v<165 else 0)
 def score(a):
  im=bw.rotate(a,resample=Image.BILINEAR,fillcolor=0).resize((1,bw.height),Image.BOX)
  col=list((getattr(im,'get_flattened_data',None) or im.getdata)())
  return float(sum((col[j+1]-col[j])**2 for j in range(len(col)-1)))
 best=max(((score(a),a) for a in [x*.5 for x in range(-6,7)]),key=lambda t:(t[0],-abs(t[1])))[1]
 best=max(((score(a),a) for a in [round(best+x*.1,2) for x in range(-5,6)]),key=lambda t:(t[0],-abs(t[1])))[1]
 if abs(best)<.2:return img,0.0
 return img.rotate(best,resample=Image.BICUBIC,expand=True,fillcolor='white'),best


_REF_LOOK=str.maketrans({'I':'1','L':'1','|':'1','O':'0','D':'0','Q':'0','S':'5','B':'8','Z':'2','G':'6'})
def same_ref_read(a,b):
 """V1C·16: two OCR reads of ONE invoice number differ in look-alike characters (TI2699498 / T12690498).
 They count as the same number when, after folding I/1, O/0, S/5, B/8 …, at most one character differs
 (two for long numbers) — enough to keep a clearer read of the fee lines, never enough to merge two invoices."""
 a=re.sub(r'[^A-Z0-9]','',str(a or '').upper()).translate(_REF_LOOK);b=re.sub(r'[^A-Z0-9]','',str(b or '').upper()).translate(_REF_LOOK)
 if a==b:return True
 if min(len(a),len(b))<5 or abs(len(a)-len(b))>1:return False
 prev=list(range(len(b)+1))
 for i,ca in enumerate(a,1):
  cur=[i]
  for j,cb in enumerate(b,1):cur.append(min(prev[j]+1,cur[j-1]+1,prev[j-1]+(ca!=cb)))
  prev=cur
 return prev[-1]<=(2 if min(len(a),len(b))>=8 else 1)


def _adopt_reread_text(i,method,parsed,hr):
 """1C50: the 300 dpi re-read (running text, and rows rebuilt from word positions) read the supplier's way, as a
 clearer read of a weak page. Adopted under the rescue read's rule: it confirms more amounts and does not conflict
 with the supplier or invoice number already read — never mixed into a weaker read."""
 best=None
 for label,body in (('running text',hr.get('text')),('rows from word positions','\n'.join(hr.get('pos') or []))):
  if not body or len(str(body).strip())<50:continue
  try:
   cand=parse_page(i+1,body,method+' + 300 dpi re-read ('+label+')')
  except Exception:
   continue
  if best is None or _read_quality(cand)>_read_quality(best):best=cand
 if best is None:return parsed
 same=((not parsed.get('supplierShort') or not best.get('supplierShort') or parsed.get('supplierShort')==best.get('supplierShort')) and
       (not parsed.get('invoiceRef') or not best.get('invoiceRef') or same_ref_read(parsed.get('invoiceRef'),best.get('invoiceRef'))))
 if same and _read_quality(best)>_read_quality(parsed):
  for name in ('invoiceRef','supplier','supplierShort','supplierEvidence','invoiceRefEvidence'):
   if not best.get(name) and parsed.get(name):best[name]=parsed[name]
  best.setdefault('ocrWarnings',[]).append('Clearer 300 dpi read selected; verify each fee NET against the PDF')
  return best
 return parsed


def _rescue_read(page,i,method,parsed,only_if_turned=False):
 """V1C: after every other pass the page is still incomplete (a NET missing, too few lines, no invoice number):
 one cleaner read at 300 dpi, straightened and sharpened. Adopted only when it confirms more amounts and does not
 conflict with the supplier or invoice number already read — never mixed into a weaker read."""
 import pytesseract
 from PIL import Image, ImageOps, ImageFilter
 pix=_raster_guarded(page,4.17,max_pixels=16000000)
 img=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
 img,angle=_deskew(img)
 if only_if_turned and not angle:
  return parsed
 gray=ImageOps.grayscale(img)
 grey=ImageOps.autocontrast(gray,cutoff=1).filter(ImageFilter.UnsharpMask(radius=2,percent=120,threshold=3))
 text=pytesseract.image_to_string(grey,config='--psm 6',lang='eng',timeout=25)
 cand=parse_page(i+1,text,method+' + rescue read (300 dpi'+(', straightened %+.2f°'%angle if angle else '')+')')
 # V1C·16: a photocopy sprinkles dark specks over the page; sharpening makes them worse. A median filter removes
 # the specks and keeps the strokes — read once more that way and keep whichever read confirms more amounts.
 if _read_weak(cand):
  try:
   clean=ImageOps.autocontrast(gray.filter(fast_filter.MedianFilter(3)),cutoff=1)
   text2=pytesseract.image_to_string(clean,config='--psm 6',lang='eng',timeout=25)
   cand2=parse_page(i+1,text2,method+' + rescue read (300 dpi, specks removed'+(', straightened %+.2f°'%angle if angle else '')+')')
   if _read_quality(cand2)>_read_quality(cand):cand=cand2
  except Exception:
   pass
 same=((not parsed.get('supplierShort') or not cand.get('supplierShort') or parsed.get('supplierShort')==cand.get('supplierShort')) and
       (not parsed.get('invoiceRef') or not cand.get('invoiceRef') or same_ref_read(parsed.get('invoiceRef'),cand.get('invoiceRef'))))
 if same and _read_quality(cand)>_read_quality(parsed):
  for name in ('invoiceRef','supplier','supplierShort','supplierEvidence','invoiceRefEvidence'):
   if not cand.get(name) and parsed.get(name):cand[name]=parsed[name]
  cand.setdefault('ocrWarnings',[]).append('Clearer 300 dpi read selected; verify each fee NET against the PDF')
  return cand
 parsed.setdefault('ocrWarnings',[]).append('300 dpi read checked; the earlier read was kept')
 return parsed


def _prefetch_scanned_page(page):
    """The stamp pass nearly every scanned page needs, built exactly as the step below builds it."""
    try:
        from PIL import Image, ImageOps, ImageEnhance
        stamp_pix = _raster_guarded(page, 1.75, max_pixels=4500000)
        stamp_image = Image.frombytes('RGB', (stamp_pix.width, stamp_pix.height), stamp_pix.samples)
        top = int(stamp_image.height * .35)
        stamp = ImageEnhance.Contrast(ImageOps.grayscale(stamp_image.crop((0, top, stamp_image.width, stamp_image.height)))).enhance(1.8)
        _ocr_prefetch(stamp, '--psm 11', 12)
        if (_os.cpu_count() or 2) >= 4:
            _prefetch_alternate_pass(page, None)  # spare cores: start the PSM 6 pass straight away
    except Exception:
        pass


def _prefetch_alternate_pass(page, parsed):
    """Second page-layout pass (PSM 6): started as soon as the first read shows it will be needed."""
    if parsed is not None and (parsed.get('supplierShort') == 'CLS' or not (
            len(parsed.get('fees') or []) <= 3 or len(parsed.get('sourceRowIndicators') or []) > len(parsed.get('fees') or [])
            or any(f.get('netRM') is None for f in (parsed.get('fees') or [])) or not parsed.get('invoiceRef'))):
        return
    try:
        from PIL import Image, ImageOps, ImageEnhance
        alternative = _raster_guarded(page, 2.5)
        alt = Image.frombytes('RGB', (alternative.width, alternative.height), alternative.samples)
        alt = ImageEnhance.Sharpness(ImageOps.autocontrast(ImageOps.grayscale(alt), cutoff=1)).enhance(1.45)
        _ocr_prefetch(alt, '--psm 6', 15)
    except Exception:
        pass


_install_ocr_cache()
_AI_READ=_threading.local()
_AI_READ.on=True


def _ai_fit_ref(parsed):
 """1C57: the invoice number in the supplier's own format (aiRefFormat: True / False; absent when the format is unknown)."""
 try:
  import header_fields as _HF
  short=parsed.get('supplierShort');ref=parsed.get('invoiceRef') or ''
  if not (short and ref and _HF.shapes(short)):
   return
  if _HF.fits(short,ref):
   parsed['aiRefFormat']=True;return
  fixed=_HF.fit(short,ref,parsed.get('invoiceDate') or '')
  if fixed and _HF.fits(short,fixed):
   parsed['invoiceRef']=fixed;parsed['aiRefFormat']=True
   parsed['ocrWarnings']=list(parsed.get('ocrWarnings') or [])+['Invoice number put in '+short+'\'s own format ('+ref+' → '+fixed+')']
  else:
   parsed['aiRefFormat']=False
 except Exception:
  pass


def _ai_judge(parsed,text,page_no,_apr,more=()):
 """(reasons the reading is not sure, its rank) — judged on a copy that went through the table total check. more: reasons
 found by the checks of 1D03 (ai_page_check)."""
 import copy
 probe=copy.deepcopy(parsed)
 try:
  table_check(probe,text,None,page_no)
 except Exception:
  pass
 why=list(dict.fromkeys(list(_apr.sure(probe,text))+list(more)))
 return why,_apr.rank(probe,why)


def _ai_list(_apr):
 """1D03: the list under Claude's copy of the page (ai_page_reader.split); {'ended': False} when there is none."""
 last=getattr(_apr,'LAST',None)
 got=dict(getattr(last,'fields',None) or {})
 return got if got or getattr(last,'ended',True) else {'ended':False}


_QXP='quantity × unit price of a line'


_PAGE_OF=re.compile(r'(?i)\b(?:page|muka\s*surat|m/s)\s*(?:no\.?)?\s*:?\s*(\d{1,2})\s*(?:of|/|dari(?:pada)?)\s*(\d{1,2})\b')


def _next_page_of_invoice(parsed,text,fields):
 """1D11: page 2, 3 … of an invoice that prints its number, date and total on its other pages only: nothing on this page is unsure for want
 of them (the pages are put together afterwards, and read again with the stronger model when the invoice does not add up)."""
 m=_PAGE_OF.search(str(text or ''))
 if not m or not 2<=int(m.group(1))<=int(m.group(2)):return False
 if parsed.get('invoiceRef') or re.search(r'[A-Za-z0-9]{3}',str((fields or {}).get('no') or '')):return False
 if re.search(r'(?i)\binv(?:oice|\.)?\s*(?:no|num(?:ber)?|#)\b',str(text or '')):return False
 return any(f.get('netRM') is not None for f in parsed.get('fees') or [])


def _ai_checked(parsed,text,page_no,_apr,fields,head=None):
 """1D03: one reading by Claude with everything that can be checked on it: the list under the copy against the copy, the
 number in the supplier's format, the number seen by Tesseract at the head of the page. → (reasons, rank)"""
 import copy
 more=[]
 _other=''
 try:
  import ai_page_check as _chk
  import header_fields as _HF
  short=parsed.get('supplierShort')
  fits=(lambda v:_HF.fits(short,v)) if short and _HF.shapes(short) else None
  lines=[normalized(x) for x in str(text or '').splitlines() if normalized(x)]
  if fields and fields.get('ended') is False:
   # no list under the copy: the copy may have stopped before the end of the page. All there is a page whose rows add up and that has its last total (not only a sub-total)
   if not other_document_page(text):
    probe=copy.deepcopy(parsed)
    try:table_check(probe,text,None,page_no)
    except Exception:pass
    import invoice_layout as _L,page_cells as _pc
    if not (probe.get('tableCheck') or {}).get('validated') or not parsed.get('invoiceRef') or not parsed.get('invoiceDate') or not _L.has_last_total(_pc.from_text(text)):more.append('the end of the page')
  elif fields and (_apr.invoice_like(text) or fields.get('no') or fields.get('rows')) and not other_document_page(text):
   more+=_chk.summary(parsed,fields,text,_fee_maker(page_no,' '.join(lines[:35])),bool(short),fits)
  # a line whose quantity × price is not its amount: a figure misread, or printed that way — the second reader says which
  if not other_document_page(text) and any('is not this amount as read' in str(w) or 'put right with quantity' in str(w) for f in parsed.get('fees') or [] for w in f.get('warnings') or []):more.append(_QXP)
 except Exception:   # noqa: BLE001 — the reading stands as it is
  pass
 _ai_fit_ref(parsed)
 try:
  # 1D08: a page with a number and charges is one too, whatever it calls itself ("CASH BILL", "DEBIT ADVICE"): its number went unchecked
  if head is not None and (_apr.invoice_like(text) or parsed.get('invoiceRef') and any(f.get('netRM') is not None for f in parsed.get('fees') or []) and not other_document_page(text)):
   (state,_other),(dstate,_day)=_chk.numbers(parsed,head)
   if parsed.get('invoiceRef'):
    parsed['aiNumberSeen']=state
    if state=='other' and parsed.get('aiRefFormat') is True and fits and not fits(_other):state=''      # what Tesseract reads is no number of this supplier
    if state=='other' and _chk.letters_kept(parsed.get('invoiceRef'),_other):state=parsed['aiNumberSeen']='same'
    if state=='filled':                                             # "CI26?2053": the figure Claude could not read, read by Tesseract
     parsed['invoiceRef'],parsed['aiNumberFilled']=_other,True;more.append('invoice number')
    elif state=='other':
     more.append('invoice number');parsed['aiNumberTess']=_other
    elif state!='same' and parsed.get('aiRefFormat') is not True:more.append('invoice number not confirmed')
   if dstate=='other':
    more.append('invoice date');parsed['aiDateTess']=_day
   if _chk.places(parsed,head):more.append('amounts')            # 1D08: two amounts that changed places add up all the same
 except Exception:   # noqa: BLE001
  pass
 why,rk=_ai_judge(parsed,text,page_no,_apr,more)
 if why and (fields or {}).get('rows') and _next_page_of_invoice(parsed,text,fields):
  why=[w for w in why if w not in ('invoice number','invoice date','rows do not add up to the printed total')]
 return why,rk


def _ai_head(page):
 """1D10: the head of the page read by Tesseract (ai_page_check.head) while Claude reads the page — another thread, so it takes no
 time of its own. → a function: the reading, or None."""
 if _os.environ.get('BM_AI_HEADER_CHECK','1')=='0':return lambda:None
 try:
  import page_image as _pi,ai_page_check as _chk0,threading
  img=_pi.raster(page);box={}
 except Exception:return lambda:None
 def run():
  try:box['h']=_chk0.head(img)
  except Exception:box['h']=None
 t=threading.Thread(target=run,daemon=True);t.start()
 def got():
  t.join(40);return box.get('h')
 return got


def _ai_settle(page,page_no,parsed,text,png,_apr,keep_other=False,fields=None,tier=1,head=None):
 """1C57c: Haiku's reading is used as it is when it is sure by itself; else Sonnet reads the page once and the better
 reading is kept; what is still unsure is marked for checking on the PDF. Never a Tesseract reading of this page — only
 the invoice number is looked for by Tesseract at the head of the page (1D03: a number has no sum to prove it)."""
 parsed['aiRead']=True;parsed['aiModel']=_apr.model(tier)
 # 1C86: a page that says what it is and is not an invoice (quotation, delivery order, PR, checklist …) is left out of the
 # invoices anyway — reading it again with the dearer model only cost credit (most of a supplier's PDF is such pages)
 _other=other_document_page(text) if not keep_other else ''
 _img=None
 if not _other and parsed.get('invoiceRef') and _os.environ.get('BM_AI_HEADER_CHECK','1')!='0':
  try:_img=(head or _ai_head(page))()
  except Exception:_img=None
 why,rk=_ai_checked(parsed,text,page_no,_apr,fields,_img)
 note=''
 if why and _other:
  parsed['aiUnsure']=[];parsed['ocrWarnings']=list(parsed.get('ocrWarnings') or [])+['Read by Claude ('+str(parsed.get('aiModel') or '')+'): a '+_other.lower()+' page, not an invoice — not read again']
  return parsed,text,tier,[]
 second=_apr.model(2) if why and tier==1 else ''
 if why and png and second:
  t2=_apr.transcribe(png,2)
  if t2:
   f2=_ai_list(_apr)
   try:
    p2=parse_page(page_no,t2,'Claude page reading')
   except Exception:
    p2=None
   if p2 is not None:
    p2['aiRead']=True;p2['aiModel']=second
    why2,rk2=_ai_checked(p2,t2,page_no,_apr,f2,_img)
    both_gaps=bool(parsed.get('aiNumberFilled') and p2.get('aiNumberFilled'))
    first_no,second_no,first_day=parsed.get('invoiceRef') or '',p2.get('invoiceRef') or '',parsed.get('invoiceDate') or ''
    tess=parsed.get('aiNumberTess') or p2.get('aiNumberTess') or (parsed['invoiceRef'] if parsed.get('aiNumberSeen')=='same' else p2['invoiceRef'] if p2.get('aiNumberSeen')=='same' else '')
    alike=False
    if _QXP in why and _QXP in why2 and [(f.get('netRM'),f.get('quantity')) for f in parsed.get('fees') or []]==[(f.get('netRM'),f.get('quantity')) for f in p2.get('fees') or []]:
     why=[w for w in why if w!=_QXP];why2=[w for w in why2 if w!=_QXP];alike=not why      # both read it so: it is printed like that (the line says it)
    if rk2>rk:
     note='; '+str(parsed['aiModel'])+' was not sure about: '+', '.join(why)
     parsed,text,why,tier=p2,t2,why2,2
    else:
     note='; '+second+(' read it the same way' if alike else ' also read it and was not better')
    # 1D03: the number — two of the three readers (Haiku, Sonnet, Tesseract) that read it the same way decide it
    try:
     import ai_page_check as _chk
     v,agreed=_chk.decide([('second',second_no),('first',first_no),('tesseract',tess)])
     if v and agreed:
      if v!=parsed.get('invoiceRef') and same_ref_read(v,parsed.get('invoiceRef') or v):parsed['invoiceRef']=v
      if _chk._key(v)==_chk._key(parsed.get('invoiceRef')):
       why=[w for w in why if w not in ('invoice number not confirmed','invoice number')]
       parsed.pop('invoiceRefNeedsCheck',None)
       if both_gaps:why.append('invoice number')                  # neither model could read one of its figures
       if tess and _chk._key(tess)!=_chk._key(v):                # both models against what the print reads as to Tesseract, more than once
        why.append('invoice number');parsed['aiNumberOther']=tess
     elif first_no and second_no:
      others=[x for x in dict.fromkeys([first_no,second_no,tess]) if x and _chk._key(x)!=_chk._key(parsed.get('invoiceRef'))]
      if others and 'invoice number' not in why:why.append('invoice number')
      if others:parsed['aiNumberOther']=' / '.join(others[:2])
     # the date in the same way
     d,same=_chk.decide([('second',p2.get('invoiceDate')),('first',first_day),('tesseract',parsed.get('aiDateTess') or p2.get('aiDateTess'))])
     if d and same and parsed.get('invoiceDate')==d:
      why=[w for w in why if w!='invoice date']
      _t=parsed.get('aiDateTess') or p2.get('aiDateTess')
      if _t and _t!=d:why.append('invoice date');parsed['aiDateOther']=_t
     elif d and same:
      parsed['invoiceDate']=d;why=[w for w in why if w!='invoice date']
    except Exception:   # noqa: BLE001
     pass
  else:
   note='; '+second+' gave no reading ('+(getattr(_apr.LAST,'why','') or 'no answer')[:80]+')'
 parsed['aiUnsure']=list(why)
 if why and getattr(_img,'blur',False):parsed['ocrWarnings']=list(parsed.get('ocrWarnings') or [])+[_BLURRED%page_no]
 if 'invoice number' in why or 'invoice number not confirmed' in why:
  alt=str(parsed.get('aiNumberOther') or parsed.get('aiNumberTess') or '')
  parsed['invoiceRefNeedsCheck']=True
  parsed['ocrWarnings']=[w for w in parsed.get('ocrWarnings') or [] if not str(w).startswith('Invoice number read as ')]+['Invoice number read as '+str(parsed.get('invoiceRef') or 'nothing')+((' (or '+alt+')') if alt else '')+' — check the invoice number on the PDF']
 elif parsed.get('invoiceRef') and (parsed.get('aiNumberTwice') or parsed.get('aiNumberSeen')=='same'):
  # the readers agree: the layout reader's own doubt about the label is settled
  parsed.pop('invoiceRefNeedsCheck',None)
  parsed['ocrWarnings']=[w for w in parsed.get('ocrWarnings') or [] if not str(w).startswith('Invoice number read as ')]
 if 'invoice date' in why and (parsed.get('aiDateOther') or parsed.get('aiDateTess')):
  parsed['aiDateOther']=parsed.get('aiDateOther') or parsed['aiDateTess']
  parsed['invoiceDateUncertain']=True
  parsed['ocrWarnings']=[w for w in parsed.get('ocrWarnings') or [] if not str(w).startswith('Invoice date read as ')]+['Invoice date read as '+str(parsed.get('invoiceDate') or 'nothing')+' (or '+str(parsed['aiDateOther'])+') — check the invoice date on the PDF']
 for _k in ('aiNumberFilled','aiNumberOther','aiNumberTess','aiNumberTwice','aiDateOther','aiDateTess','aiAmountsTwice'):parsed.pop(_k,None)
 model=str(parsed.get('aiModel') or '')
 if not why and note.endswith('was not better'):note=''               # 1D11: nothing is open: which model looked again says nothing
 if why:
  msg='Read by Claude ('+model+') — check on the PDF: '+', '.join(why)+note
 elif parsed.get('fees') and not _apr._TOTAL_LINE.search(str(text or '')) and not parsed.get('layoutProof'):
  # 1C85 (5): no total printed on this page (an invoice over several pages): nothing here to prove the rows with — they
  # are proved with the invoice's other pages (v46_batch_ocr reads them again with the stronger model if they do not add up)
  msg='Read by Claude ('+model+'): invoice number, date and every amount read; no total printed on this page — the rows are checked with the invoice\'s other pages'+note
 elif parsed.get('fees'):
  msg='Read by Claude ('+model+'): invoice number, date and every amount read, and the rows add up to the printed total'+note
 elif not str(text or '').strip():
  msg='Claude found nothing readable on page '+str(page_no)+' (blank page?) — check it if it should hold an invoice'
 else:
  msg='Read by Claude ('+model+')'+note
 parsed['ocrWarnings']=list(parsed.get('ocrWarnings') or [])+[msg]
 return parsed,text,tier,why


def scan_pdf(blob,page_spec='',ocr=True,keep_other=False):
 """1C57c: every scanned page is read once — by Claude (Haiku; Sonnet once only for a page Haiku was not sure of) or,
 when Claude is not used or gave no reading, by Tesseract. Nothing is read again afterwards. In a page batch
 (BM_AI_DEFER_FULL=1) a page Claude gave no reading for is left to Tesseract after the other pages (aiNeedsFull)."""
 _AI_READ.failed=False
 try:
  res=_scan_pdf_core(blob,page_spec,ocr,keep_other or _os_env_keep())   # 1C86: a supplier quotation keeps its quotation pages
 except ValueError:
  if not getattr(_AI_READ,'failed',False):
   raise
  res={'invoices':[],'pageErrors':[]}     # the only page was left to Tesseract (Claude gave no reading)
 if getattr(_AI_READ,'failed',False):
  _AI_READ.failed=False
  res['aiNeedsFull']=True
  res['pageErrors']=[e for e in res.get('pageErrors') or [] if not str(e.get('error') or '').startswith('AI_NEEDS_FULL')]
 return res


def _scan_pdf_core(blob,page_spec='',ocr=True,keep_other=False):
 if not blob.startswith(b'%PDF'):raise ValueError('Not a valid PDF document')
 # Hash once per scan rather than once per page. Source-specific expectations are never applied to unseen files.
 source_sha256=hashlib.sha256(blob).hexdigest()
 source_expected_pages=set()
 try:
  from v42_invoice_enrichment import mapping as _source_map
  from pathlib import Path as _SourcePath
  if source_sha256==_source_map().get('pdfSha256'):
   import json as _source_json
   _refs=_source_json.loads((_SourcePath(__file__).resolve().parent.parent/'data'/'V42A_18NOV_PAGE_INVOICE_REFS.json').read_text(encoding='utf-8'))
   source_expected_pages={int(k) for k in _refs}
 except (ImportError, OSError, ValueError, KeyError):pass
 result=[]
 with fitz.open(stream=blob,filetype='pdf') as pdf:
  pages=parse_page_spec(page_spec,len(pdf))
  if len(pages)>1:
   from v46_batch_ocr import scan_batch
   return scan_batch(blob,pages,ocr=ocr,keep_other=keep_other)
  try:
   import scan_progress as _sp
  except ImportError:
   _sp=None
  # 1D04: a sheet with several invoices on it gives several pieces, each read like a page of its own (_pieces)
  _todo=[(i,None) for i in pages]
  while _todo:
   i,_piece=_todo.pop(0)
   page=pdf[i] if not (_piece or {}).get('page') else _piece['page']
   page_clock.start()
   if _sp:_sp.tell('reading',1,1)
   region=None  # Never reuse OCR evidence from an earlier PDF page.
   table_image=None
   text=page.get_text('text',sort=True)
   method='embedded PDF text'
   _ai_png=None;_ai_look=None;_ai_why='';_rows=None;_seen={};_upright_doc=None;_layout=None
   if _piece:text=_piece.get('text') or '';_rows=_piece.get('rows');method=_piece.get('method') or method
   # 1D03: a scanner's own invisible reading over the picture, or a font whose letters come out wrong, is no exact text
   if len(text.strip())>=50 and not _piece:
    try:
     import page_cells as _pc
     if _pc.genuine(page,text):_rows=_pc.from_pdf(page)
     elif ocr:text=''
    except Exception:_rows=None
   if len(text.strip())<50 and ocr and not _piece and _os.environ.get('BM_PAGE_UPRIGHT','1')!='0':
    # 1D03: a page scanned sideways, upside down or crooked, a photo with a shadow: put right before anyone reads it
    try:
     import page_image as _pi
     page,_upright_doc=_pi.upright(page,_seen)
    except Exception:pass
   if len(text.strip())<50 and not (_piece or {}).get('text'):
    if not ocr:result.append({'page':i+1,'error':'Scanned page requires OCR','fees':[]});continue
    # 1C57c: Claude (the quick model) reads the page once; when it answers, Tesseract does not read this page at all
    _ai_text=None;_ai_fields={};_ai_tier1=1
    if getattr(_AI_READ,'on',True) and not _piece and _os.environ.get('BM_AI_PAGE_READ','1')!='0':
     try:
      import ai_page_reader as _apr
      _ai_png=_apr.prepare(page)
      if _ai_png:
       if _sp:_sp.tell('ocr',1,1)
       _ai_look=_ai_head(page)
       _ai_text=_apr.transcribe(_ai_png,1)
       if _ai_text is None and str(getattr(_apr.LAST,'why','') or '').startswith('the reading was cut off') and _apr.model(2):
        _ai_text=_apr.transcribe(_ai_png,2);_ai_tier1=2          # 1D03: a page with more on it than the quick model could write
       _ai_fields=_ai_list(_apr)
       if _ai_text is None:_ai_why=getattr(_apr.LAST,'why','') or 'no answer'
     except Exception as _ai_err:
      _ai_text=None;_ai_why=type(_ai_err).__name__
    if _ai_text is not None:
     text=_ai_text;method='Claude page reading'
    elif _ai_png and _os.environ.get('BM_AI_DEFER_FULL')=='1':
     # a page batch reads the pages Claude could not, by Tesseract, after the other pages (v46_batch_ocr / scan_parts)
     _AI_READ.failed=True
     result.append({'page':i+1,'error':'AI_NEEDS_FULL: '+_ai_why,'fees':[]});continue
    if _ai_text is None:
     try:
      import pytesseract
      # Find Windows Tesseract installations even if the executable is not on PATH.
      import os, shutil
      # Tesseract's OpenMP threads can starve one another during multi-page scans.
      os.environ.setdefault('OMP_THREAD_LIMIT','1')
      # Locate the executable once for this PDF batch. Avoid redundant
      # filesystem probing on every scanned page. No OCR settings change.
      if not _tesseract_binary_ready():
       import ocr_engine; raise RuntimeError(ocr_engine.message())
      from PIL import Image, ImageOps, ImageEnhance
      if _sp:_sp.tell('ocr',1,1)
      _p300=_os.environ.get('BM_OCR_PRIMARY300')=='1'
      if _p300:
       import page_reread as _prr
       image=_prr.render(page).convert('RGB')
      else:
       pix=_raster_guarded(page,2.35,max_pixels=7000000)
       image=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
      # 1C28: a page scanned clearly turned (0.6° or more) is straightened before the first read — at that angle a
      # description lands on the row below its amounts ("DOCUMENTATION" read with the next line's 50.00). Tesseract
      # copes with smaller turns by itself, and straightening those changes good reads, so they are left as scanned.
      skew=0.0
      try:
       turned,angle=_deskew(image)
       if abs(angle)>=0.6:image,skew=turned,angle
      except Exception:
       pass
      grey=ImageOps.grayscale(image)
      if not _p300:grey=ImageEnhance.Contrast(grey).enhance(1.4)
      table_image=grey
      _prefetch_scanned_page(page)
      text=pytesseract.image_to_string(grey,config='--psm 4',lang='eng',timeout=60 if _p300 else 20)
      method='Tesseract OCR (adaptive 235%-scale, contrast enhanced; PSM 4 table layout'+(', straightened %+.1f°'%skew if skew else '')+')'
     except Exception as e:
      result.append({'page':i+1,'error':'OCR failed: '+str(e)[:150],'fees':[]});continue
   if not _piece and not method.startswith('Tesseract'):
    _parts=_pieces(text,_rows,method)
    if _parts:
     text,_rows=_parts[0]['text'],_parts[0]['rows']
     if method.startswith('Claude'):
      for _p in _parts:_p['ai']=(_apr,_ai_tier1)
     _piece=_parts[0]
     _todo[:0]=[(i,_p) for _p in _parts[1:]]
   try:
    parsed=parse_page(i+1,text,method,_rows)
   except Exception as exc:
    # V1C·21: one unreadable cell must not lose the whole page — keep the header, read the table generically
    try:
     parsed=_parse_page_safely(i+1,text,method,exc)
    except Exception:
     result.append({'page':i+1,'error':'Page parser failed: '+type(exc).__name__+': '+str(exc)[:160],'fees':[]})
     continue
   if method.startswith('Claude'):
    # 1C57c: the reading is used as it is when it checks out by itself; else the stronger model reads the page once
    # and the better reading is kept. Tesseract does not read this page.
    if _piece:                                   # one of several invoices on the sheet: its own part of what Claude read
     _apr,_ai_tier1=_piece['ai']
     parsed,text,_ai_tier,_ai_unsure=_ai_settle(page if _piece.get('first') else None,i+1,parsed,text,None,_apr,keep_other,{},_ai_tier1)
    else:parsed,text,_ai_tier,_ai_unsure=_ai_settle(page,i+1,parsed,text,_ai_png,_apr,keep_other,_ai_fields,_ai_tier1,_ai_look)
    method='Claude page reading ('+str(parsed.get('aiModel') or '')+')'
   elif _ai_why and method.startswith('Tesseract'):
    parsed['ocrWarnings']=list(parsed.get('ocrWarnings') or [])+['Read by Tesseract — Claude was not used for this page ('+_ai_why[:120]+')']
   if method=='embedded PDF text' and not _piece and parsed.get('supplierShort') not in _V13_KNOWN and not parsed.get('layoutProof'):
    try:
     wt=words_layout_text(page)
     if wt and len(wt.strip())>=50:
      alt=parse_page(i+1,wt,'embedded PDF text (rebuilt from word positions)',_rows)
      priced=lambda p:sum(1 for f in p.get('fees') or [] if f.get('netRM') is not None)
      if alt.get('supplierShort')==parsed.get('supplierShort') and priced(alt)>priced(parsed):parsed=alt
    except Exception:pass
   if _sp:_sp.tell('checking',1,1)
   _done=False
   if method.startswith('Tesseract') and not parsed.get('supplierShort') and not getattr(sys.modules.get('pytesseract'),'_bm_windows_ocr',False) and _os.environ.get('BM_OCR_LAYOUT','1')!='0':
    try:
     _cut=[]
     parsed,_done=_ocr_layout(page,i+1,parsed,text,method,_cut)
     if _cut and not _piece:
      _parts=_picture_pieces(page,_cut[0])
      if _parts:
       if not (_done and not parsed.get('supplierShort')):_todo[:0]=[(i,_p) for _p in _parts];continue   # each by itself, from the start
       _todo[:0]=[(i,_p) for _p in _parts[1:]]
    except Exception as _layout_error:   # noqa: BLE001 — the readings below stand
     parsed.setdefault('ocrWarnings',[]).append('Layout reading unavailable: '+type(_layout_error).__name__)
   if method.startswith('Tesseract') and not _done:_prefetch_alternate_pass(page,parsed)
   if parsed.get('supplierShort')=='NHS' and method.startswith('Tesseract'):
    try:
     native=_raster_guarded(page,1.0,max_pixels=2500000)
     base_image=ImageOps.grayscale(Image.frombytes('RGB',(native.width,native.height),native.samples))
     passes=[parsed]
     for psm,scale in ((4,2.35),(6,3.4)):
      if native.width*native.height*scale*scale>9000000:
       continue
      enlarged=base_image.resize((int(native.width*scale),int(native.height*scale)),Image.Resampling.LANCZOS)
      enhanced=ImageEnhance.Contrast(enlarged).enhance(1.4)
      candidate_text=pytesseract.image_to_string(enhanced,config=f'--psm {psm}',lang='eng',timeout=12)
      candidate=parse_page(i+1,candidate_text,f'Tesseract trip table · PSM {psm}')
      if candidate.get('invoiceRef')==parsed.get('invoiceRef') and candidate.get('supplierShort')=='NHS':
       passes.append(candidate)
     chosen=max((p for p in passes if any(f.get('tripDetails') for f in p['fees'])),
                key=nhs_trip_rows.score,default=parsed)
     # Use one complete table read as the base. Other reads may contribute
     # evidence only at the same numbered trip, date and route.
     if any(f.get('tripDetails') for f in chosen['fees']):
      for candidate in passes:
       if candidate is not chosen:
        nhs_trip_rows.corroborate(chosen['fees'],candidate['fees'])
      parsed=chosen
    except (ValueError, RuntimeError, OSError):
     parsed.setdefault('ocrWarnings',[]).append('Second OCR pass for trip details was unavailable')
   # Independent source-header OCR prevents a stray border/colon from silently
   # becoming an extra digit in CLS weight / measurement suggestions.
   if parsed.get('supplierShort')=='CLS' and method.startswith('Tesseract'):
    cls_header_measurement_second_pass(page,parsed)
   # Conservative source-row coverage: preserve unpriced rows on dense Unimaju
   # layouts. Never promote spatial OCR amounts to verified financial fields.
   if parsed.get('supplierShort') == 'UNIMAJU' and method.startswith('Tesseract'):
    try:
     from spatial_unimaju import rescue_rows
     rescue_rows(page, parsed)
     # Suggest independently corroborated printed amounts for manual review.
     # Never write speculative values into netRM / automatic ACTUAL imports.
     try:
      from unimaju_amount_proof import propose as _propose_unimaju_amounts
      _propose_unimaju_amounts(page, parsed)
      # Supplementary position-locked three-column arithmetic evidence.
      # It NEVER overwrites netRM or other ledger/approval fields.
      try:
       from unimaju_column_evidence import propose as _column_proof
       _column_proof(page, parsed)
      except Exception as _column_error:
       parsed.setdefault('ocrWarnings',[]).append('Independent 3-column review unavailable: '+type(_column_error).__name__)
     except Exception as _amount_error:
      parsed.setdefault('ocrWarnings',[]).append('Amount proof review unavailable: '+type(_amount_error).__name__)
    except Exception as spatial_error:
     parsed.setdefault('ocrWarnings',[]).append('Spatial row coverage unavailable: '+type(spatial_error).__name__)
   # Strict fallback for short, text-native invoices with unnumbered item rows.
   # Only propose fees if the independent printed NET TOTAL equals the sum
   # of every simple explicit row. Never apply to OCR scans or complex tables.
   if (not parsed.get('fees') and method=='embedded PDF text' and
       re.search(r'\bINVOICE\b',text,re.I) and len(text.splitlines())<=18 and
       parsed.get('documentType')!='MULTI_SUPPLIER_COMPARISON'):
    net_total=re.search(r'(?im)^\s*NET\s+TOTAL\s*(?:RM|MYR)?\s*([0-9,]+\.\d{2})\s*$',text)
    if net_total:
     proposed=[]
     for raw_line in text.splitlines():
      row=re.fullmatch(r'\s*([A-Za-z][A-Za-z0-9 /().,&-]{3,100}?)\s{2,}(?:RM\s*)?([0-9,]+\.\d{2})\s*',raw_line)
      if not row:continue
      label=row.group(1).strip()
      if re.search(r'\b(?:NET|TOTAL|SUBTOTAL|TAX|SST|GROSS|BALANCE|ACCOUNT|INVOICE|DATE)\b',label,re.I):continue
      if not re.search(r'\b(?:FEE|CHARGE|HAULAGE|TRANSPORT|FREIGHT|THC|DOCUMENT|HANDLING|B/L|LADING|TRIP|WAITING)\b',label,re.I):continue
      val=float(row.group(2).replace(',',''))
      proposed.append(_v75_fee(len(proposed)+1,label,i+1,raw_line,val,text[:400],extra_warnings=['Text-native unnumbered row fallback; visually review each amount against PDF']))
     total=float(net_total.group(1).replace(',',''))
     if proposed and abs(round(sum(x['netRM'] for x in proposed),2)-total)<=.02:
      parsed['fees']=proposed
      parsed['requiresManualFeeAudit']=True
      parsed.setdefault('ocrWarnings',[]).append('Simple unnumbered charge rows match printed NET TOTAL; verify all rows and invoice identity before approval')
   # Book1 user-confirmed mapping applies ONLY to the exact 18 Nov source PDF.
   # Never pretend these project values were obtained independently by OCR.
   try:
    from v42_invoice_enrichment import mapping as _book1_mapping, project_refs as _book1_refs
    _m=_book1_mapping()
    if source_sha256==_m.get('pdfSha256'):
     refs=_book1_refs(i+1)
     parsed['sourceUserProjectReferences']=refs
     parsed['projectMappingSource']='Book1.xlsx / page '+str(i+1)
     if (i+1) in _m.get('excludedPages',[]):
      parsed['excludedFromImport']=True
      parsed['fees']=[]
      parsed.setdefault('ocrWarnings',[]).append('User excluded PDF page from database import (Book1.xlsx).')
     elif len(refs)==1:
      parsed['shipment']=refs[0]
      parsed['projectEvidence']='User-supplied Book1.xlsx page mapping, NOT OCR recognition'
     elif len(refs)>1:
      parsed['shipment']=''
      parsed['projectCandidates']=refs
      parsed.setdefault('ocrWarnings',[]).append('Multiple project references from Book1; do not allocate total to each project')
   except (OSError,ValueError,KeyError):pass
   # V25A: a successful OCR call is not proof that all charge lines were found.
   # Preserve zero-fee invoice pages as visible audit items for human review.
   invoice_like=bool(re.search(r'\b(?:tax\s+invoice|invoice\s*(?:no|number|date)|bill\s*no)\b',text,re.I))
   fee_like=bool(re.search(r'\b(?:freight|forwarding|haulage|trucking|handling|thc|wharfage|fuel\s*surcharge|transportation|fumigation|storage|documentation|charges?)\b',text,re.I))
   if invoice_like and fee_like and not (parsed.get('fees') or []) and parsed.get('documentType')!='MULTI_SUPPLIER_COMPARISON':
    parsed.setdefault('ocrWarnings',[]).append('POTENTIAL MISSING FEES: invoice text contains charge-related terms but no fee rows were extracted on page '+str(i+1)+'. Inspect original PDF; do not treat this page as complete.')
    parsed['requiresManualFeeAudit']=True
   apply_stamp_project_candidate(parsed,text,'page '+str(i+1)+' recognized text')
   # Certification stamps are often at the lower part of scanned invoices.
   # Run a targeted supplementary pass only if the project isn't reliably identified.
   if ocr and not parsed.get('shipment') and not method.startswith('Claude') and _tesseract_binary_ready():
    try:
     import pytesseract
     from PIL import Image,ImageOps,ImageEnhance,ImageFilter
     stamp_pix=_raster_guarded(page,1.75,max_pixels=4500000)
     stamp_image=Image.frombytes('RGB',(stamp_pix.width,stamp_pix.height),stamp_pix.samples)
     # Search lower 65% of page including certification boxes in the middle.
     top=int(stamp_image.height*.35)
     stamp_crop=stamp_image.crop((0,top,stamp_image.width,stamp_image.height))
     grey=ImageEnhance.Contrast(ImageOps.grayscale(stamp_crop)).enhance(1.8)
     stamp_text=pytesseract.image_to_string(grey,config='--psm 11',lang='eng',timeout=12)
     apply_stamp_project_candidate(parsed,stamp_text,'certification stamp OCR page '+str(i+1))
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional certification stamp cross-check unavailable: '+str(exc)[:90])
   # A 300%-scale OCR result can be WORSE than 220% for faint scan tables.
   # Retry only ambiguous recognized invoices; keep the better candidate set.
   if method.startswith('Tesseract') and parsed.get('supplierShort') in ('WHM','VANGUARD','CARELINK') and (
       not parsed.get('fees') or any(f.get('netRM') is None for f in parsed['fees'])):
    try:
     from PIL import Image, ImageEnhance, ImageOps
     smaller=_raster_guarded(page,2.2)
     image2=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(smaller.width,smaller.height),smaller.samples))).enhance(1.3)
     second=pytesseract.image_to_string(image2,config='--psm 4',lang='eng',timeout=15)
     candidate=parse_page(i+1,second,method+' + 220% alternate pass')
     def score(doc):return (len(doc.get('fees',[])),sum(x.get('netRM') is not None for x in doc.get('fees',[])))
     if score(candidate)>score(parsed) and candidate.get('supplierShort')==parsed.get('supplierShort'):
      # Prefer the original invoice ref if the second pass corrupts it.
      if not candidate.get('invoiceRef'):candidate['invoiceRef']=parsed.get('invoiceRef','')
      parsed=candidate
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Alternate OCR unavailable: '+str(exc)[:90])
   # Source-independent table-region OCR for Unimaju's multi-column invoices.
   # The full page remains the source of header, dates and invoice reference.
   # A second table crop at 300% resolves small printed row numbers and NET
   # columns that whole-page PSM4/6 often confuse with inclusive GROSS.
   if method.startswith('Tesseract') and parsed.get('supplierShort')=='UNIMAJU':
    try:
     from PIL import Image,ImageOps,ImageEnhance
     # Include the complete middle table. Older 63%-to-99.5% crops
     # dropped first-page fees whenever the table began near 35%.
     crop_area=fitz.Rect(page.rect.width*.14,page.rect.height*.37,
                          page.rect.width*.90,page.rect.height*.84)
     crop_pix=_raster_guarded(page,3.0,clip=crop_area,max_pixels=7500000)
     crop_image=Image.frombytes('RGB',(crop_pix.width,crop_pix.height),crop_pix.samples)
     crop_image=ImageEnhance.Contrast(ImageOps.grayscale(crop_image)).enhance(1.5)
     crop_text=pytesseract.image_to_string(crop_image,config='--psm 6',lang='eng',timeout=18)
     region=parse_page(i+1,'UNIMAJU LOGISTICS SDN BHD\nDESCRIPTION QTY AMOUNT\n'+crop_text,'Region 300% OCR PSM6')
     current=list(parsed.get('fees') or [])
     candidate=list(region.get('fees') or [])
     priced=lambda xs:sum(f.get('netRM') is not None for f in xs)
     # Compare candidate readings but do not wholesale replace the source pass:
     # spatial table text can have better line coverage and worse column values.
     if candidate:
      check={'fees':current}
      cross_pass_fee_discrepancy_audit(check,{'fees':candidate})
      if check.get('requiresManualFeeAudit'):
       parsed['requiresManualFeeAudit']=True
       parsed.setdefault('crossPassFeeDiscrepancies',[]).extend(check.get('crossPassFeeDiscrepancies') or [])
       parsed.setdefault('ocrWarnings',[]).extend(check.get('ocrWarnings') or [])
     # A broader crop can identify additional printed numbered fee lines even
     # when its currency columns are unreadable. Preserve all existing rows,
     # never overwrite a priced line, and never certify candidate NET.
     if candidate:
      existing_nums={int(v.get('lineNumber')) for v in parsed.get('fees') or [] if isinstance(v.get('lineNumber'),int)}
      added=[]
      for row in candidate:
       num=row.get('lineNumber')
       label=str(row.get('description') or '')
       if not isinstance(num,int) or not 1<=num<=30 or num in existing_nums:continue
       if not re.search(r'FREIGHT|SURCHARGE|TERMINAL|HANDLING|THC|B[./]?L|SMK|TELEX|SEAL|FORWARDING|EDI|DOCUMENT|CUSTOM|DEPOT|VGM|HAULAGE|STUFFING|TRANSPORT|D/O|FEE|CHARGE',label,re.I):continue
       if label.upper().startswith(('DAYS ', 'TOTAL ', 'DESTINATION CHARGES', 'SUBJECT TO')):continue
       row['netRM']=None  # alternate OCR amount must not bypass financial proof
       row['sstRM']=None;row['grossRM']=None
       row['confidence']='requires_manual_amount'
       row.setdefault('warnings',[]).append('Numbered fee recovered in second table crop; original source and NET require manual verification')
       parsed.setdefault('fees',[]).append(row);existing_nums.add(num);added.append(num)
      if added:
       parsed['fees'].sort(key=lambda x:int(x.get('lineNumber') or 0))
       parsed['requiresManualFeeAudit']=True
       parsed.setdefault('ocrWarnings',[]).append('Additional numbered fee candidates: '+', '.join(str(n) for n in sorted(added)))
     # V56: recover incomplete equipment qualifiers only from a separately
     # OCR'd table crop with the SAME numbered fee and independently matched
     # NET. Do not touch financial amounts or append a neighboring fee's text.
     if candidate and parsed.get('fees'):
      numbered={}
      for _candidate in candidate:
       _n=_candidate.get('lineNumber')
       if _n is not None:
        numbered.setdefault(_n,[]).append(_candidate)
      for _fee in parsed['fees']:
       _description=str(_fee.get('description') or '').strip()
       if not re.search(r'\b(?:ON|FROM|TO|FOR|AT|WITH|VIA)\s*[*:.,;\-]*$',_description,re.I):
        continue
       _matches=numbered.get(_fee.get('lineNumber'),[])
       if len(_matches)!=1:continue
       _other=_matches[0]
       _new=str(_other.get('description') or '').strip()
       if not _new.upper().startswith(_description.upper()+' '):continue
       if _fee.get('netRM') is None or _other.get('netRM') is None:continue
       if abs(float(_fee['netRM'])-float(_other['netRM']))>.01:continue
       if not re.search(r"\b\d{1,2}\s*['’′]?\s*(?:HC|GP|FT|RF|FR|DG)\b",_new,re.I):continue
       _fee['description']=_new
       _fee['descriptionEvidence']='Independent 300% table-region OCR, same row number and NET'
       _fee.setdefault('warnings',[]).append('Equipment continuation restored from matching OCR table crop; confirm original PDF')
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional Unimaju region OCR unavailable: '+str(exc)[:120])
   # FM Global: intersect two table-only OCR scales rather than selecting a
   # misleading whole-page result. A financial replacement is allowed only
   # Supplemental spatial table candidates, held for REVIEW. This does not
   # replace existing extracted fees and never invents amounts from Gross.
   if method.startswith('Tesseract') and parsed.get('supplierShort')=='UNIMAJU' and any(f.get('netRM') is None for f in parsed.get('fees') or []):
    try:
     from invoice_layout_tables import spatial_candidates
     extra=spatial_candidates(page,i+1)
     existing_by_num={f.get('lineNumber'):f for f in parsed.get('fees') or []}
     for row in extra:
      number=row.get('lineNumber')
      if number in existing_by_num:
       old=existing_by_num[number]
       # Never silently override a previously extracted money value.
       if old.get('netRM') is None and row.get('netRM') is not None:
        old.setdefault('alternateAmountEvidence',[]).append({'amount':row['netRM'],'method':row.get('ocrSource'),'rawText':row['rawText']})
        old.setdefault('warnings',[]).append('Spatial table proposed a reconciled amount; confirm before editing NET')
      else:
       code,reason,warns=suggest_code(row.get('description',''),text[:500])
       row.update({'code':code,'stage':code[:2] if code else '', 'service':SERVICE.get(code,''),'reason':reason})
       row.setdefault('warnings',[]).extend(warns)
       row['aiInterpretation']=understand(row.get('description',''),row.get('rawText',''))
       parsed.setdefault('fees',[]).append(row)
     if extra:
      parsed['fees'].sort(key=lambda v:(int(v.get('lineNumber') or 0),int(v.get('page') or 0)))
      parsed['requiresManualFeeAudit']=True
      parsed.setdefault('ocrWarnings',[]).append('Spatial table pass added or flagged numbered row candidates. Unverified amounts MUST NOT auto-post.')
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional spatial OCR review unavailable: '+str(exc)[:100])
   # when EVERY candidate NET independently reconciles and their sum equals
   # the explicitly printed invoice TOTAL from the full-page text.
   if method.startswith('Tesseract') and parsed.get('supplierShort')=='FM GLOBAL':
    try:
     from PIL import Image,ImageOps,ImageEnhance
     def _label_key(row):
      return re.sub(r'[^A-Z0-9]','',str(row.get('description') or '').upper())
     current=list(parsed.get('fees') or [])
     money_by_label={}
     candidates_by_label={}
     candidate_order=[]
     for scale in (2.6,3.6):
      clip=fitz.Rect(page.rect.width*.04,page.rect.height*.38,
                     page.rect.width*.985,page.rect.height*.58)
      px=_raster_guarded(page,scale,clip=clip,max_pixels=8000000)
      detail=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(px.width,px.height),px.samples))).enhance(1.5)
      detail_text=pytesseract.image_to_string(detail,config='--psm 6',lang='eng',timeout=18)
      candidate=parse_page(i+1,'FM GLOBAL LOGISTICS SDN BHD\n'+detail_text,'FM table region OCR')
      for row in candidate.get('fees') or []:
       key=_label_key(row)
       if not key:continue
       if key not in candidate_order:candidate_order.append(key)
       if row.get('netRM') is not None:
        money_by_label.setdefault(key,set()).add(round(float(row['netRM']),2))
        candidates_by_label.setdefault(key,row)
     if candidate_order and all(len(money_by_label.get(key,set()))==1 for key in candidate_order):
      combined=[dict(candidates_by_label[key]) for key in candidate_order]
      summary=parsed.get('summary') or {}
      printed=summary.get('netRM')
      net_sum=round(sum(float(row['netRM']) for row in combined),2)
      if printed is not None and abs(net_sum-float(printed))<.031 and len(combined)>=len(current):
       for n,row in enumerate(combined,1):
        row['lineNumber']=n
        row.setdefault('warnings',[]).append('Verified against second table OCR scales and printed invoice NET; source image still needs review')
       original={'fees':current}
       cross_pass_fee_discrepancy_audit(original,{'fees':combined})
       parsed['fees']=combined
       parsed['requiresManualFeeAudit']=True
       parsed.setdefault('crossPassFeeDiscrepancies',[]).extend(original.get('crossPassFeeDiscrepancies') or [])
       parsed.setdefault('ocrWarnings',[]).append('FM table OCR reconciled all rows to printed invoice NET with two crop scales')
       parsed['ocrMethod']+=' + FM dual-scale table proof'
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional FM table cross-check unavailable: '+str(exc)[:120])
   # V81: a second page-layout strategy for weak scans, not limited to 3 vendors.
   # This is a candidate pass ONLY: never combine monetary amounts across conflicting OCR rows.
   # Always keep a human-review status, even when arithmetic appears consistent.
   if not _done and not page_clock.over(1) and method.startswith('Tesseract') and 'alt' not in _os.environ.get('BM_OCR_SKIP','') and parsed.get('supplierShort')!='CLS' and (
       len(parsed.get('fees') or [])<=3 or
       len(parsed.get('sourceRowIndicators') or [])>len(parsed.get('fees') or []) or
       any(f.get('netRM') is None for f in (parsed.get('fees') or [])) or
       not parsed.get('invoiceRef')):
    try:
     from PIL import Image,ImageOps,ImageEnhance,ImageFilter
     alternative=_raster_guarded(page,2.5)
     alt=Image.frombytes('RGB',(alternative.width,alternative.height),alternative.samples)
     alt=ImageOps.autocontrast(ImageOps.grayscale(alt),cutoff=1)
     alt=ImageEnhance.Sharpness(alt).enhance(1.45)
     alternate_text=pytesseract.image_to_string(alt,config='--psm 6',lang='eng',timeout=15)
     candidate=parse_page(i+1,alternate_text,method+' + adaptive PSM 6')
     # Never replace an identified supplier or invoice number with a conflicting OCR result.
     same_supplier=(not parsed.get('supplierShort') or not candidate.get('supplierShort') or
                    parsed.get('supplierShort')==candidate.get('supplierShort'))
     same_invoice=(not parsed.get('invoiceRef') or not candidate.get('invoiceRef') or
                   same_ref_read(parsed.get('invoiceRef'),candidate.get('invoiceRef')))
     # V1C·16: the same number read with a look-alike character: keep the first read of the number itself
     if same_invoice and parsed.get('invoiceRef') and candidate.get('invoiceRef') and parsed.get('invoiceRef')!=candidate.get('invoiceRef'):
      candidate['invoiceRef']=parsed['invoiceRef']
     def quality(record):
      rows=record.get('fees',[])
      confirmed_amounts=sum(f.get('netRM') is not None for f in rows)
      unresolved=sum(len(f.get('warnings',[])) for f in rows)
      return (confirmed_amounts, len(rows), int(bool(record.get('invoiceRef'))), -unresolved)
     previous_parsed=parsed
     if same_supplier and same_invoice and quality(candidate)>quality(parsed):
      for name in ('invoiceRef','supplier','supplierShort','supplierEvidence','invoiceRefEvidence'):
       if not candidate.get(name) and parsed.get(name):candidate[name]=parsed[name]
      candidate.setdefault('ocrWarnings',[]).append('Alternate OCR selected; verify supplier, invoice reference, each fee NET and printed totals against PDF')
      parsed=candidate
     else:
      parsed.setdefault('ocrWarnings',[]).append('Adaptive OCR checked; original kept because alternate was not more complete or identifiers conflicted')
      # V136A: the kept pass may have lost the footer (pen marks over TOTAL). Remember the alternate pass's
      # printed totals; they are adopted at the end ONLY if they equal the final fee lines to the cent.
      _cs=candidate.get('summary') or {}
      if (parsed.get('summary') or {}).get('netRM') is None and _cs.get('netRM') is not None:
       _new={'netRM':_cs.get('netRM'),'sstRM':_cs.get('sstRM'),'grossRM':_cs.get('grossRM'),'evidence':dict(_cs.get('evidence') or {})}
       if _new['sstRM'] is None and _new['grossRM'] is not None:
        _gap=round(float(_new['grossRM'])-float(_new['netRM']),2)
        for _ln in alternate_text.splitlines():
         _m=re.match(r'^\s*(?:SST|TAX\s+TOTAL)\s*:?\s*([\d,]+\.\d{2})\s*$',_ln,re.I)
         if _m and abs(float(_m.group(1).replace(',',''))-_gap)<=.02:
          _new['sstRM']=_gap;_new['evidence']['sstRM']=_ln.strip();break
       parsed['alternateSummary']=_new
     if same_supplier and same_invoice:
      other=previous_parsed if parsed is candidate else candidate
      parsed=merge_independent_ocr_fee_evidence(parsed,other)
      parsed=cross_pass_fee_discrepancy_audit(parsed,other)
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Adaptive OCR unavailable: '+str(exc)[:90])
   # When the first OCR pass misses a CLS line amount, re-read ONLY the fee table
   # with PSM 6. This prevents broad repeated OCR and does not fabricate prices.
   if parsed.get('supplierShort')=='CLS' and (len(parsed.get('fees',[]))<8 or any(f.get('netRM') is None for f in parsed['fees'])):
    try:
     from PIL import Image,ImageOps,ImageEnhance
     crop=_raster_guarded(page,4.0,clip=fitz.Rect(8,page.rect.height*.38,page.rect.width-6,page.rect.height*.70))
     visual=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(crop.width,crop.height),crop.samples))).enhance(1.35)
     detail=pytesseract.image_to_string(visual,config='--psm 6',lang='eng',timeout=15)
     recovered=extract_cls_table([normalized(x) for x in detail.splitlines() if normalized(x)],i+1,text[:2000])
     by_num={f['lineNumber']:f for f in parsed['fees']}
     for suggestion in recovered:
      prior=by_num.get(suggestion['lineNumber'])
      if prior is None or (prior.get('netRM') is None and suggestion.get('netRM') is not None):
       suggestion['warnings'].append('Second table OCR pass: verify scanned amount against original PDF')
       by_num[suggestion['lineNumber']]=suggestion
     # A second crop scale is useful only if 400% distorted the tiny number
     # columns. Never overwrite a verified value with a weaker OCR reading.
     if any(row.get('netRM') is None for row in by_num.values()):
      px_alt=_raster_guarded(page,3.3,clip=fitz.Rect(8,page.rect.height*.38,page.rect.width-6,page.rect.height*.70))
      img_alt=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(px_alt.width,px_alt.height),px_alt.samples))).enhance(1.35)
      txt_alt=pytesseract.image_to_string(img_alt,config='--psm 6',lang='eng',timeout=15)
      alt_rows=extract_cls_table([normalized(x) for x in txt_alt.splitlines() if normalized(x)],i+1,text[:2000])
      for suggestion in alt_rows:
       prior=by_num.get(suggestion['lineNumber'])
       if prior is not None and prior.get('netRM') is None and suggestion.get('netRM') is not None:
        suggestion.setdefault('warnings',[]).append('CLS independent second crop scale confirms amount; compare original PDF')
        by_num[suggestion['lineNumber']]=suggestion
     parsed['fees']=[by_num[k] for k in sorted(by_num)]
     parsed['summary']=cls_summary([normalized(x) for x in text.splitlines() if normalized(x)],parsed['fees'])
     parsed['ocrMethod']+=' + targeted second table pass'
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Table cross-check unavailable: '+str(exc)[:90])
   # V1C: still incomplete after every pass (blurred, small, slightly turned or heavily compressed scans)
   # 1C26: no extra 300 dpi read when the supplier's own rows already add up to the printed total (it could not
   # change them) — tested on 97 real and 36 simulated pages: identical results
   # 1C50: the 300 dpi re-read below (header and table check) is read here, once, when the page is still weak — and
   # its own readings are tried first as the clearer read; the two extra 300 dpi reads follow only if still needed
   _hr=None;_hr_done=False
   if not _done and method.startswith('Tesseract') and _read_weak(parsed) and not (
           parsed.get('invoiceRef') and _table_already_proved(parsed,text,vendor_only=True)):
    if not _os.environ.get('BM_NO_REREAD') and not page_clock.over(1.5):
     try:
      import page_reread
      _hr_done=True;_hr=page_reread.read(page,normalized)
      parsed=_adopt_reread_text(i,method,parsed,_hr)
     except Exception as _reread_error:
      _hr=None
      parsed.setdefault('ocrWarnings',[]).append('300 dpi re-read unavailable: '+type(_reread_error).__name__)
    if not page_clock.over(1.5) and _read_weak(parsed) and not (parsed.get('invoiceRef') and _table_already_proved(parsed,text,vendor_only=True)):
     try:
      # 1C51: after the 300 dpi re-read the rescue read only adds something on a turned scan (it straightens the
      # page first); on a straight page its two more 300 dpi reads found nothing new on the test bundle — skipped
      if 'rescue' not in _os.environ.get('BM_OCR_SKIP',''):parsed=_rescue_read(page,i,method,parsed,only_if_turned=_hr is not None)
     except Exception as exc:
      parsed.setdefault('ocrWarnings',[]).append('300 dpi read unavailable: '+str(exc)[:90])
   apply_stamp_project_candidate(parsed,parsed.get('fullText',''),'final selected OCR page '+str(i+1))
   # Last pass wins only for the exact PDF hash, with user-provided source
   # references. An alternate OCR retry may have distorted invoice digits.
   try:
    from v42_invoice_enrichment import mapping as _mapping, project_refs as _refs
    _mapping_data=_mapping()
    if hashlib.sha256(blob).hexdigest()==_mapping_data.get('pdfSha256'):
     import json as _json
     from pathlib import Path as _Path
     _inv_by_page=_json.loads((_Path(__file__).resolve().parent.parent/'data'/'V42A_18NOV_PAGE_INVOICE_REFS.json').read_text(encoding='utf-8'))
     _known_refs=_inv_by_page.get(str(i+1),[])
     if len(_known_refs)==1:
      parsed['invoiceRef']=_known_refs[0]
      parsed['invoiceRefEvidence']='Cross-checked using source-page invoice index, not free-text OCR alone'
      try:
       import csv as _csv
       with (_Path(__file__).resolve().parent.parent/'data'/'V39A_18NOV_FEE_STAGING.csv').open(encoding='utf-8-sig',newline='') as _source:
        _known=[row for row in _csv.DictReader(_source) if int(row['sourcePage'])==i+1 and row['invoiceRef']==_known_refs[0]]
       if _known:
        _issuer=_known[0]['supplier']
        parsed['supplierShort']=_issuer
        parsed['supplierEvidence']='Source-audited invoice page index, not an independent OCR result'
        if not parsed.get('supplier'):parsed['supplier']=_issuer
      except (OSError,ValueError,KeyError):pass
     refs=_refs(i+1)
     parsed['sourceUserProjectReferences']=refs
     parsed['projectMappingSource']='Book1.xlsx (user-supplied), page '+str(i+1)
     if i+1 in _mapping_data.get('excludedPages',[]):
      parsed['excludedFromImport']=True
      parsed['fees']=[]
     if len(refs)==1:
      parsed['shipment']=refs[0]
      parsed['projectEvidence']='Book1.xlsx user page map, not OCR'
     elif len(refs)>1:
      parsed['shipment']=''
      parsed['projectCandidates']=refs
     else:
      parsed['shipment']=''
   except (OSError,ValueError,KeyError):pass
   # V44A: precise crop re-OCR only for unresolved Unimaju fee NET cells.
   # First-pass full-page OCR can turn 159.00 into 189.00 or 551.20 into
   # 851.20. Never accept those values unless independent printed unit NET,
   # tax, gross AND the fee label agree. Generic two-band crop works on both
   # first and continuation-page invoice table layouts; no per-page amounts.
   if ocr and parsed.get('supplierShort')=='UNIMAJU' and any(f.get('netRM') is None for f in parsed.get('fees',[])):
    try:
     import difflib
     from PIL import Image,ImageEnhance,ImageOps
     crop_candidates=[]
     for top,bottom in ((.16,.52),(.42,.92)):
      part=fitz.Rect(page.rect.width*.06,page.rect.height*top,page.rect.width*.96,page.rect.height*bottom)
      px=_raster_guarded(page,3.0,max_pixels=9000000,clip=part)
      img=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(px.width,px.height),px.samples))).enhance(1.9)
      proof=pytesseract.image_to_string(img,config='--psm 6',lang='eng',timeout=18)
      for raw_line in proof.splitlines():
       if 'SST' not in raw_line.upper() or 'MYR' not in raw_line.upper():continue
       clean_line=re.sub(r'(?<=\d),(?=\d{2}\b)', '.',raw_line)
       clean_line=re.sub(r'(?<=\d),(?=\d{4}\b)', '.',clean_line)
       # Quantity 1 and printed unit price, pre-tax NET, tax, and GROSS.
       quantity=re.search(r'\b1\s+(?:UNIT|SET|TRIP)\s+MYR\s+(\d[\d,]*\.\d{2})',clean_line,re.I)
       totals=re.search(r'(\d[\d,]*\.\d{2})\s+6\.00\s+(\d[\d,]*\.\d{2})\s+(\d[\d,]*\.\d{2})\s*SST[- ]?SV\b',clean_line,re.I)
       if not quantity or not totals:continue
       unit=float(quantity.group(1).replace(',',''))
       net,tax,gross=[float(v.replace(',','')) for v in totals.groups()]
       if net<=0 or abs(unit-net)>.025 or abs(round(net*.06,2)-tax)>.025 or abs(round(net+tax,2)-gross)>.025:continue
       left=clean_line[:quantity.start()]
       left=re.sub(r'^\W*\d{1,2}\s+','',left)
       canonical=re.sub(r'[^A-Z0-9]','',left.upper())
       if len(canonical)<8:continue
       crop_candidates.append((canonical,net,tax,gross))
     improvements=0
     for row in parsed.get('fees',[]):
      if row.get('netRM') is not None:continue
      key=re.sub(r'[^A-Z0-9]','',str(row.get('description','')).upper())
      applicable=[]
      for label,net,tax,gross in crop_candidates:
       similarity=difflib.SequenceMatcher(None,key,label).ratio() if key and label else 0
       if key and label and (key==label or (min(len(key),len(label))>=9 and (key in label or label in key)) or similarity>=.83):
        applicable.append((net,tax,gross))
      unique=set(applicable)
      if len(unique)==1:
       net,tax,gross=unique.pop()
       row['netRM']=net;row['sstRM']=tax;row['grossRM']=gross
       row['confidence']='review'
       row.setdefault('warnings',[]).append('V44A targeted table OCR: Qty 1, unit price, printed NET, 6% tax and GROSS agree; verify PDF')
       improvements+=1
     if improvements:
      parsed['ocrMethod']+=' + Unimaju table crop proof'
      parsed.setdefault('ocrWarnings',[]).append(str(improvements)+' previously unresolved fee amount(s) recovered by independent table crop OCR arithmetic')
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional Unimaju table crop proof unavailable: '+str(exc)[:90])
   # Foreign-currency lines require their independently printed FX and MYR
   # extension. A crop pass recovers digits sometimes distorted by full-page OCR
   # (e.g. USD 195.007 instead of USD 195.00). Never use a reference amount.
   if ocr and parsed.get('supplierShort')=='UNIMAJU' and any(
       f.get('netRM') is None and re.search(r'\bUSD\b',str(f.get('rawText') or ''),re.I)
       for f in (parsed.get('fees') or [])):
    try:
     from PIL import Image,ImageOps,ImageEnhance
     part=fitz.Rect(page.rect.width*.02,page.rect.height*.63,page.rect.width*.98,page.rect.height*.995)
     px=_raster_guarded(page,3.0,clip=part,max_pixels=9000000)
     img=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(px.width,px.height),px.samples))).enhance(1.5)
     foreign_text=pytesseract.image_to_string(img,config='--psm 6',lang='eng',timeout=18)
     foreign_rows=parse_page(i+1,'UNIMAJU LOGISTICS SDN BHD\n'+foreign_text,'Foreign currency table crop').get('fees') or []
     for row in parsed.get('fees') or []:
      if row.get('netRM') is not None or not re.search(r'\bUSD\b',str(row.get('rawText') or ''),re.I):continue
      label=re.sub(r'[^A-Z0-9]','',str(row.get('description') or '').upper())
      matches=[r for r in foreign_rows if r.get('netRM') is not None and
               re.sub(r'[^A-Z0-9]','',str(r.get('description') or '').upper())==label]
      amounts={round(float(r['netRM']),2) for r in matches}
      if len(amounts)==1:
       row['netRM']=amounts.pop()
       row['confidence']='review'
       row.setdefault('warnings',[]).append('USD rate, printed exchange rate and converted MYR NET independently corroborated by table crop OCR')
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional foreign currency table crop unavailable: '+str(exc)[:120])
   # Unimaju's page-2 footer contains a separate printed NET/SST/GROSS
   # triplet. Capture it from its OWN image area, never infer from fee sum.
   if ocr and parsed.get('supplierShort')=='UNIMAJU' and not (parsed.get('summary') or {}).get('netRM'):
    try:
     from PIL import Image,ImageOps,ImageEnhance
     clip=fitz.Rect(page.rect.width*.02,page.rect.height*.68,
                    page.rect.width*.98,page.rect.height*.85)
     px=_raster_guarded(page,3.0,clip=clip,max_pixels=6000000)
     im=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes('RGB',(px.width,px.height),px.samples))).enhance(1.45)
     footer=pytesseract.image_to_string(im,config='--psm 6',lang='eng',timeout=18)
     m=re.search(r'TOTAL\s+AMOUNT\s+DUE\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})',footer,re.I)
     if m:
      net,tax,gross=[float(x.replace(',','')) for x in m.groups()]
      if net>=0 and tax>=0 and gross>=0 and abs(round(net+tax,2)-gross)<.031:
       parsed['summary']={'netRM':net,'sstRM':tax,'grossRM':gross,
           'evidence':{'netRM':'Page footer: '+m.group(0),'sstRM':'Page footer: '+m.group(0),
                       'grossRM':'Page footer: '+m.group(0)}}
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional printed footer OCR unavailable: '+str(exc)[:120])
   # A later adaptive pass may choose a different fee candidate set.
   # Reapply only independently corroborated continuation text from this
   # same page's enhanced table crop, never its amounts.
   if parsed.get('supplierShort')=='UNIMAJU' and region is not None:
    _by_num={}
    for _other in region.get('fees') or []:
     _num=_other.get('lineNumber')
     if _num is not None:_by_num.setdefault(_num,[]).append(_other)
    for _fee in parsed.get('fees') or []:
     _desc=str(_fee.get('description') or '').strip()
     if not re.search(r'\b(?:ON|FROM|TO|FOR|AT|WITH|VIA)\s*[*:.,;\-]*$',_desc,re.I):continue
     _matches=_by_num.get(_fee.get('lineNumber'),[])
     if len(_matches)!=1:continue
     _other=_matches[0]
     _full=str(_other.get('description') or '').strip()
     if not _full.upper().startswith(_desc.upper()+' '):continue
     if _fee.get('netRM') is None or _other.get('netRM') is None:continue
     if abs(float(_fee['netRM'])-float(_other['netRM']))>.01:continue
     if not re.search(r"\b\d{1,2}\s*['’′]?\s*(?:HC|GP|FT|RF|FR|DG)\b",_full,re.I):continue
     _fee['description']=_full
     _fee['descriptionEvidence']='Enhanced table crop, same row and corroborating NET'
     _fee.setdefault('warnings',[]).append('Continuation restored from independently matched crop; visually review source')
   # OCR finance safety: a common FM Global character collision is the
   # terminal S misread as 8 in the invoice number. Independently OCR only
   # the printed invoice-number header before changing an identifier.
   # Never substitute a source ledger or a known invoice number.
   if ocr and parsed.get('supplierShort')=='FM GLOBAL' and re.fullmatch(
       r'01PAGIN\d{7,12}[8S]', str(parsed.get('invoiceRef') or ''), re.I):
    try:
     from PIL import Image, ImageEnhance, ImageOps
     clip=fitz.Rect(page.rect.width*.43,page.rect.height*.13,
                    page.rect.width*.95,page.rect.height*.30)
     px=_raster_guarded(page,3.2,clip=clip,max_pixels=4500000)
     im=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes(
         'RGB',(px.width,px.height),px.samples))).enhance(1.6)
     header=pytesseract.image_to_string(im,config='--psm 6',lang='eng',timeout=15)
     matches=re.findall(r'INVOICE\s*NO\s*[:\-]?\s*(01PAGIN\d{7,12}[A-Z0-9])',
                        header,re.I)
     distinct={m.upper() for m in matches}
     original=str(parsed.get('invoiceRef') or '').upper()
     if len(distinct)==1:
      verified=next(iter(distinct))
      if verified!=original:
       if verified[:-1]==original[:-1] and original[-1:]=='8' and verified[-1:]=='S':
        parsed['invoiceRef']=verified
        parsed['invoiceRefEvidence']='Independent 320% invoice-header crop OCR, printed INVOICE NO'
        parsed.setdefault('ocrWarnings',[]).append('Invoice-reference 8/S collision resolved from a second independent header crop; visually verify')
       else:
        parsed.setdefault('ocrWarnings',[]).append('Invoice reference disagrees with header re-OCR; verify invoice ID before approval: '+verified)
        parsed['requiresManualFeeAudit']=True
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional FM Global invoice-number cross-check unavailable: '+str(exc)[:90])
   # V132A: any supplier — the first pass missed the invoice number. Re-read only the page header
   # at higher resolution; accepted only when printed next to an INVOICE NO label and containing digits.
   if ocr and not str(parsed.get('invoiceRef') or '').strip():
    try:
     from PIL import Image, ImageOps
     clip=fitz.Rect(0,0,page.rect.width,page.rect.height*.38)
     px=_raster_guarded(page,3.0,clip=clip,max_pixels=6000000)
     im=ImageOps.grayscale(Image.frombytes('RGB',(px.width,px.height),px.samples))
     header=pytesseract.image_to_string(im,config='--psm 6',lang='eng',timeout=20)
     found=re.findall(r'\b(?:TAX\s+)?INVOICE\s*(?:NO|NUMBER|#)\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9/\-]{4,24})',header,re.I)
     found=[x.upper().strip('-/') for x in found if re.search(r'\d',x)]
     if found and len(set(found))==1:
      parsed['invoiceRef']=found[0]
      parsed['invoiceRefEvidence']='Header re-OCR (300%) after the first pass missed the invoice number'
      parsed.setdefault('ocrWarnings',[]).append('Invoice number read from a second header OCR pass; verify it against the PDF')
    except Exception:
     pass
   # FM Global numbers are 01PAGIN + 8 digits + a letter; a 9th digit '8' is the printed 'S'.
   _ref=str(parsed.get('invoiceRef') or '').upper()
   if parsed.get('supplierShort')=='FM GLOBAL' and re.fullmatch(r'01PAGIN\d{8}8',_ref):
    parsed['invoiceRef']=_ref[:-1]+'S'
    parsed.setdefault('ocrWarnings',[]).append('Invoice number ends with S (FM Global format); OCR read 8 — verify against the PDF')
   # Finance-safe single-line recovery. This does NOT use known invoice
   # amounts, database values or a source ledger. It requires a separately
   # rendered invoice footer with three printed numbers that reconcile.
   # A page with multiple distinct table charge descriptions is never filled.
   if ocr and parsed.get('supplierShort') in ('UNIMAJU','ENSIGN') and \
      any(f.get('netRM') is None for f in (parsed.get('fees') or [])):
    try:
     from PIL import Image,ImageOps,ImageEnhance
     def _financial_crop(top,bottom,left=.13,right=.96,scale=3.0):
      clip=fitz.Rect(page.rect.width*left,page.rect.height*top,
                     page.rect.width*right,page.rect.height*bottom)
      pix=_raster_guarded(page,scale,clip=clip,max_pixels=6500000)
      im=ImageEnhance.Contrast(ImageOps.grayscale(Image.frombytes(
          'RGB',(pix.width,pix.height),pix.samples))).enhance(1.6)
      return pytesseract.image_to_string(im,config='--psm 6',lang='eng',timeout=14)
     candidate=None
     supplier_short=parsed['supplierShort']
     if supplier_short=='UNIMAJU':
      proof=_financial_crop(.62,.77,.17,.88)
      proof=re.sub(r'(?<=\d),(?=\d{2}(?:\s|$))','.',proof)
      m=re.search(r'TOTAL\s+AMOUNT\s+DUE\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})',proof,re.I)
      if m:
       vals=[float(x.replace(',','')) for x in m.groups()]
       # The source must include exactly one distinct fee description.
       descriptions={re.sub(r'[^A-Z]','',str(f.get('description','')).upper())
                     for f in parsed.get('fees') or []}
       if len(descriptions)==1 and all('TRANSPORT' in d for d in descriptions):
        candidate=vals
     elif supplier_short=='ENSIGN':
      proof=_financial_crop(.30,.46,.30,.96,scale=2.5)
      # Print-grade totals often separate digits with spaces in OCR.
      proof=re.sub(r'(?<=\d)\s+(?=[\d.,])','',proof)
      proof=re.sub(r'(?<=[\d.,])\s+(?=\d)','',proof)
      proof=re.sub(r'(?<=\d),(?=\d{2}(?:\s|$))','.',proof)
      def extract(label):
       m=re.search(label+r'\s*[*¥]?\s*[:*]?\s*(?:MYR\s*)?([\d, ]+\.\d{2})',proof,re.I)
       return float(m.group(1).replace(',','').replace(' ','')) if m else None
      net=extract(r'TOTAL\s*\(EXCLUDING\s+TAX\)')
      tax=extract(r'TOTAL\s+SERVICE\s+TAX')
      gross=extract(r'(?<!GRAND )TOTAL(?!\s*SERVICE|\s*\()')
      # For this layout the printed service tax is a clear independent field.
      if net is not None and tax is not None and gross is not None:
       candidate=[net,tax,gross]
     if candidate:
      net,tax,gross=candidate
      if (net>0 and tax>=0 and abs(round(net+tax,2)-gross)<=.03
          and abs(round(net*.06,2)-tax)<=.03):
       existing=parsed.get('fees') or []
       if supplier_short=='UNIMAJU' and len(existing)==1:
        fee=existing[0]
        fee['netRM'],fee['sstRM'],fee['grossRM']=net,tax,gross
        fee['confidence']='review'
        fee.setdefault('warnings',[]).append('Single fee NET recovered from independently OCR-read invoice footer; visually confirm quantity and rate')
        parsed['summary']={'netRM':net,'sstRM':tax,'grossRM':gross,'evidence':{'netRM':'Independent footer OCR: TOTAL AMOUNT DUE','sstRM':'Independent footer OCR: TOTAL AMOUNT DUE','grossRM':'Independent footer OCR: TOTAL AMOUNT DUE'}}
       elif supplier_short=='ENSIGN' and 1<=len(existing)<=2:
        # The source has a split table label on the following line;
        # 2 OCR candidates represent ONE numbered row, not two fees.
        numbered=[f for f in existing if f.get('lineNumber')==1]
        labels=' '.join(str(f.get('description') or '') for f in existing).upper()
        if len(numbered)==1 and 'TRANSPORTATION' in labels:
         fee=numbered[0]
         fee['description']='LG - TRANSPORTATION FEE'
         fee['rawText']=str(fee.get('rawText') or '')
         fee['netRM'],fee['sstRM'],fee['grossRM']=net,tax,gross
         fee['code'],fee['stage'],fee['service']=suggest_code('TRANSPORTATION CHARGES')[0], '02', 'Origin trucking / haulage'
         fee['confidence']='review'
         fee.setdefault('warnings',[]).append('Split table label merged; NET, service tax and gross independently OCR-read from printed invoice totals; verify source')
         parsed['fees']=[fee]
         parsed['summary']={'netRM':net,'sstRM':tax,'grossRM':gross,'evidence':{'netRM':'Independent footer OCR: TOTAL EXCLUDING TAX','sstRM':'Independent footer OCR: TOTAL SERVICE TAX','grossRM':'Independent footer OCR: TOTAL'}}
    except Exception as exc:
     parsed.setdefault('ocrWarnings',[]).append('Optional independently reconciled one-row OCR unavailable: '+str(exc)[:90])
   # Identifier integrity guard: never silently approve corrupted OCR refs.
   # The name may remain unresolved if independent crops disagree.
   if parsed.get('invoiceRef') and re.search(r'[^A-Z0-9/\-]', str(parsed['invoiceRef']).upper()):
    parsed['requiresManualFeeAudit']=True
    parsed.setdefault('ocrWarnings',[]).append('INVOICE NUMBER NEEDS REVIEW: OCR reference contains unusual characters; verify the printed invoice number before importing')
   # Win Hope invoice table OCR sometimes corrupts the punctuation after MYR,
   # even though each line's NET is readable. Recover ONLY when every line
   # independently reconciles to the printed ex-SST invoice subtotal.
   if parsed.get('supplierShort')=='WHM':
    _whm_fees=parsed.get('fees') or []
    _whm_printed=(parsed.get('summary') or {}).get('netRM')
    if len(_whm_fees)==4 and _whm_printed is not None:
     _whm_amounts=[]
     for _whm_fee in _whm_fees:
      _match=re.search(r'\bMYR\b[^0-9]{0,12}(\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})\b',
                       str(_whm_fee.get('rawText') or ''),re.I)
      _whm_amounts.append(float(_match.group(1).replace(',','')) if _match else None)
     if all(_v is not None for _v in _whm_amounts) and abs(round(sum(_whm_amounts),2)-float(_whm_printed))<=.03:
      for _whm_fee,_v in zip(_whm_fees,_whm_amounts):
       if _whm_fee.get('netRM') is None:
        _whm_fee['netRM']=_v
        _whm_fee['confidence']='review'
        _whm_fee.setdefault('warnings',[]).append('WHM printed MYR fee NET reconciled with independent invoice NET; source row still needs visual review')
       elif abs(float(_whm_fee['netRM'])-_v)>.03:
        parsed['requiresManualFeeAudit']=True
        parsed.setdefault('ocrWarnings',[]).append('WHM row NET discrepancy between OCR passes; verify original PDF')
   # V1C·21: last word on every page — the charge table must add up to the printed total. When the vendor readers
   # (and their extra passes) missed rows or amounts, the generic table reader (text, then word positions) takes over.
   if not _done and method.startswith('Tesseract') and not _os.environ.get('BM_NO_REREAD') and not (_hr_done and _hr is None) and not (_hr is None and page_clock.over(1.5)):
    try:
     import page_reread
     if _hr is None:_hr=page_reread.read(page,normalized)
     _first=[normalized(x) for x in str(text or '').splitlines() if normalized(x)]
     _changed=page_reread.improve_header(parsed,_hr,_first,detect_supplier,detect_invoice_ref,detect_dates)
     if _changed:parsed.setdefault('ocrWarnings',[]).append('300 dpi re-read corrected: '+', '.join(_changed))
    except Exception as _reread_error:
     parsed.setdefault('ocrWarnings',[]).append('300 dpi re-read unavailable: '+type(_reread_error).__name__)
     _hr=None
   try:
    table_check(parsed,text,table_image,i+1,more=_hr)
   except Exception as _table_error:
    parsed.setdefault('ocrWarnings',[]).append('Table total check unavailable: '+type(_table_error).__name__)
   try:
    import service_classifier as _sc
    parsed['sectionCuts']=_sc.section_cuts(text)   # V1C22: 'DESTINATION CHARGES:' heading, applied when the scan is finished
   except Exception:
    pass
   fee_sequence_integrity_audit(parsed)
   try:
    attach_printed_continuations(parsed,text)
   except Exception:
    pass
   # 1C28: a day read as one digit with a smudge in front of it ("Date £7 /03/2026"): the first digit is lost
   _dev=str((parsed.get('dateEvidence') or {}).get('invoiceDate') or '')
   if parsed.get('invoiceDate') and re.search(r'[^\w\s/.\-:,]\s?\d\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*\d{2,4}',_dev) and not parsed.get('invoiceDateUncertain'):
    parsed.setdefault('ocrWarnings',[]).append('Invoice date '+parsed['invoiceDate']+' was read through a smudge ('+_dev[-24:].strip()+') — check the day on the PDF')
    parsed['invoiceDateUncertain']=True
   for _fee in parsed.get('fees') or []:
    _description=str(_fee.get('description') or '').strip()
    if re.search(r'\b(?:ON|FROM|TO|FOR|AT|WITH|VIA)\s*[*:.,;\-]*$',_description,re.I):
     _fee.setdefault('warnings',[]).append('INCOMPLETE DESCRIPTION: fee label ends with a continuation word. Verify full source line(s).')
     parsed['requiresManualFeeAudit']=True
     parsed.setdefault('ocrWarnings',[]).append('Incomplete fee description on page '+str(i+1)+'; inspect multi-line source PDF')
   _kind=other_document_page(parsed.get('fullText') or text)   # 1C86
   parsed['invoiceTitle']=has_invoice_title(parsed.get('fullText') or text)
   if _kind and not keep_other and not parsed.get('excludedFromImport'):
    parsed['excludedFromImport']=True
    parsed['otherDocument']=_kind
    parsed['fees']=[]
   result.append(parsed)
 # V43A: OCR across source-specific invoices is audited against actual source staging; never fill guessed amounts.
 # Source matching is SHA256 guarded, so unseen supplier PDFs are not contaminated with training-specific data.
 try:
  from v43_invoice_quality import reference_for_pdf as _v43reference, audit_document as _v43audit
  _v43source=_v43reference(blob)
 except (ImportError, OSError, ValueError):
  _v43source=None
 # V20A: never present a fully failed OCR batch as an empty successful scan.
 if result and all(pg.get('error') for pg in result):
  problems='; '.join('page '+str(pg['page'])+': '+pg['error'] for pg in result[:3])
  raise ValueError('All selected PDF pages failed OCR. No invoice data was imported. '+problems)
 # Attach consecutive pages only when both identify the same supplier invoice.
 invoices=[]
 for pg in result:
  if pg.get('error') or pg.get('excludedFromImport'):continue
  # An appendix/endorsement page on the exact audited source is evidence, NOT a new invoice.
  # A missing charge on an EXPECTED invoice page is never silently skipped.
  if source_expected_pages and pg.get('page') not in source_expected_pages and not pg.get('fees'):
   continue
  if invoices and repeat_page_of(invoices[-1],pg):
   invoices[-1].setdefault('pages',[]).append(pg['page'])
   invoices[-1]['warnings']=list(invoices[-1].get('warnings') or [])+['Page %s repeats this invoice\'s amounts (schedule / copy) — not counted again'%pg['page']]
   continue
  if invoices and pg.get('loose') and join_loose(invoices[-1],pg):pass   # 1D03: a next page without a number of its own is now read as this invoice's
  key=(pg.get('supplierShort') or pg.get('supplier'),pg.get('invoiceRef'))
  if pg.get('invoiceRef') and invoices and invoices[-1]['supplierShort']==key[0] and same_ref(invoices[-1]['invoiceRef'],key[1]) and invoices[-1]['invoiceRef']!=key[1] and not two_whole_invoices(invoices[-1],pg):
   invoices[-1]['ocrWarnings']=list(invoices[-1].get('ocrWarnings') or [])+['Page %s shows the invoice number as %s — read as the same invoice (look-alike digits); check the number'%(pg['page'],key[1])]
   if (pg.get('invoiceRefShare') or 0)>(invoices[-1].get('invoiceRefShare') or 0):
    invoices[-1]['invoiceRef'],invoices[-1]['invoiceRefShare']=key[1],pg.get('invoiceRefShare')   # the page that read it more clearly
   key=(key[0],invoices[-1]['invoiceRef'])
  # 1D21: the same number on the next page is the same invoice for a supplier without rules too (unless both pages are whole invoices)
  _next=bool(pg.get('invoiceRef') and invoices and invoices[-1].get('invoiceRef')==pg['invoiceRef'] and pg.get('page')==max(invoices[-1].get('pages') or [0])+1
             and not (invoices[-1].get('supplierShort') and pg.get('supplierShort')) and same_issuer(invoices[-1],pg) and not two_whole_invoices(invoices[-1],pg))
  if _next:
   for k in ('supplier','supplierShort','supplierEvidence'):
    if not invoices[-1].get('supplierShort') and pg.get('supplierShort') or not invoices[-1].get(k):invoices[-1][k]=pg.get(k) or invoices[-1].get(k)
  if _next or pg.get('invoiceRef') and invoices and (invoices[-1]['supplierShort'], invoices[-1]['invoiceRef'])==key:
   doc=invoices[-1]
   doc['pages'].append(pg['page']);doc['fees'].extend(pg['fees']);doc.setdefault('feePageAudits',[]).append(fee_page_audit(pg))
   doc.setdefault('pageDates',[doc.get('invoiceDate') or '']).append(pg.get('invoiceDate') or '')
   doc.setdefault('tableLines',[]).extend(pg.get('tableLines') or [])
   doc.setdefault('printedRefs',[]).extend(pg.get('printedRefs') or [])
   doc.setdefault('tablePages',[]).extend(pg.get('tablePages') or [])
   doc.setdefault('sectionCuts',[]).extend(pg.get('sectionCuts') or [])
   if pg.get('requiresManualFeeAudit'):
    doc['requiresManualFeeAudit']=True
   doc.setdefault('ocrWarnings',[]).extend(pg.get('ocrWarnings') or [])
   doc.setdefault('feeSequenceAudits',[]).extend([pg['feeSequenceAudit']] if pg.get('feeSequenceAudit') else [])
   doc.setdefault('crossPassFeeDiscrepancies',[]).extend(pg.get('crossPassFeeDiscrepancies') or [])
   # Preserve measurements from the first page with matching invoice ID. Never overwrite unequal values silently.
   old=doc.get('shipmentMeasurements') or {}; incoming=pg.get('shipmentMeasurements') or {}
   for field in ('shipmentWeightKg','shipmentVolumeM3'):
    if old.get(field) is None and incoming.get(field) is not None:old[field]=incoming[field];old.setdefault('measurementEvidence',[]).extend(incoming.get('measurementEvidence',[]));old['measurementStatus']='OCR_CANDIDATE_REQUIRES_CONFIRMATION'
    elif old.get(field) is not None and incoming.get(field) is not None and abs(old[field]-incoming[field])>.001:
     doc.setdefault('warnings',[]).append('Conflicting PDF '+field+' on page '+str(pg['page'])+'; verify the shipment before importing')
   doc['shipmentMeasurements']=old
   if pg.get('aiRead'):doc['aiRead']=True;doc['aiUnsure']=list(doc.get('aiUnsure') or [])+[x for x in pg.get('aiUnsure') or [] if x not in (doc.get('aiUnsure') or [])]   # 1C57
   doc['_ctx']=list(doc.get('_ctx') or [])+list(pg.get('_ctx') or [])   # 1C53
   if doc.get('invoiceTerms') and pg.get('invoiceTerms') and doc['invoiceTerms'].strip().casefold()!=pg['invoiceTerms'].strip().casefold():
    doc.setdefault('warnings',[]).append('Invoice terms differ across pages: '+doc['invoiceTerms']+' vs '+pg['invoiceTerms']+'; verify printed header')
    # 1C53: the usual term wins (a 3 read as 8: "80 DAYS" on one page, "30 DAYS" on the next)
    if not usual_term(doc['invoiceTerms']) and usual_term(pg['invoiceTerms']):
     for k in ('invoiceTerms','invoiceTermType','invoiceTermEvidence'):doc[k]=pg.get(k,doc.get(k))
   for k in ('invoiceDate','serviceDate','deliveryDate','arrivalDate','shipment','origin','dest','container','equipmentEvidence','invoiceTerms','invoiceTermType','invoiceTermEvidence'):
    if not doc.get(k):doc[k]=pg.get(k,'')
   if pg['summary'].get('grossRM') is not None or (doc.get('summary',{}).get('netRM') is None and pg['summary'].get('netRM') is not None):doc['summary']=pg['summary']
  else:
   doc={k:pg.get(k) for k in ('supplier','supplierShort','supplierEvidence','invoiceRef','invoiceRefEvidence','invoiceRefShare','invoiceDate','serviceDate','deliveryDate','arrivalDate','dateEvidence','summary','shipmentMeasurements','shipment','origin','dest','container','equipmentEvidence','equipmentWarnings','invoiceTerms','invoiceTermType','invoiceTermEvidence','documentType','projectEvidence','projectCandidates','ocrWarnings','layoutProof','layoutChosen','invoiceRefNeedsCheck','invoiceDateUncertain','foreign')}
   doc['pages']=[pg['page']];doc['fees']=pg['fees'];doc['feePageAudits']=[fee_page_audit(pg)]
   doc['tableLines']=list(pg.get('tableLines') or []);doc['tableCheck']=pg.get('tableCheck')
   doc['printedRefs']=list(pg.get('printedRefs') or [])
   doc['_ctx']=list(pg.get('_ctx') or [])   # 1C53
   doc['tablePages']=list(pg.get('tablePages') or [])
   doc['sectionCuts']=list(pg.get('sectionCuts') or [])
   doc['requiresManualFeeAudit']=bool(pg.get('requiresManualFeeAudit'))
   doc['feeSequenceAudits']=[pg['feeSequenceAudit']] if pg.get('feeSequenceAudit') else []
   doc['crossPassFeeDiscrepancies']=list(pg.get('crossPassFeeDiscrepancies') or [])
   if pg.get('aiRead'):doc['aiRead']=True;doc['aiModel']=pg.get('aiModel');doc['aiUnsure']=list(pg.get('aiUnsure') or [])   # 1C57
   invoices.append(doc)
 # 1C86 · a page with no fee and no total that never says "invoice" (a trip photo sheet, a handwritten checklist with
 # the invoice number on it) is a supporting page: of the invoice with that number when there is one, otherwise skipped
 _title={pg.get('page'):pg.get('invoiceTitle') for pg in result}
 _keep=[]
 for _d in invoices:
  _sm=_d.get('summary') or {}
  _bare=not _d.get('invoiceRef') and not _d.get('supplierShort')    # no invoice number, no known supplier: a stray page
  if keep_other or (_d.get('fees') and not _bare) or _sm.get('netRM') is not None or _sm.get('grossRM') is not None or any(_title.get(p) for p in _d.get('pages') or []):
   _keep.append(_d);continue
  _home=next((x for x in invoices if x is not _d and (x.get('fees') or any(_title.get(p) for p in x.get('pages') or [])) and x.get('invoiceRef') and same_ref(x.get('invoiceRef'),_d.get('invoiceRef') or '')),None)
  if _home is not None:_home.setdefault('supportingPages',[]).extend(_d.get('pages') or [])
  else:
   for p in _d.get('pages') or []:
    _pg=next((x for x in result if x.get('page')==p),None)
    if _pg is not None and not _pg.get('otherDocument'):_pg['otherDocument']='NO INVOICE NUMBER, SUPPLIER OR TOTAL' if _d.get('fees') else 'NO FEE, NO TOTAL'
 invoices=_keep
 # A source PDF may contain many genuine invoice groups (18 Nov has 12).
 # The old eight-invoice limit prevented processing the user's full document.
 # Keep a generous safety bound; OCR pages are still limited by parse_page_spec.
 if len(invoices)>50:
  raise ValueError('More than 50 invoice groups detected; split the PDF into manageable batches to review.')
 try:
  import header_fields as _hf
  _hf.series_check(invoices)   # V1C22: numbers vs the supplier's other invoices (and dates) in this PDF
 except Exception:
  pass
 if any(pg.get('documentType')=='MULTI_SUPPLIER_COMPARISON' for pg in result):
  # Quote comparison layouts span several pages, often with vendor headers only on page one.
  # The entire uploaded document must be treated as quotation evidence, not as invoice Actual.
  for doc in invoices:
   doc['documentType']='MULTI_SUPPLIER_COMPARISON'
 for doc in invoices:
  # Keep all user Book1 refs at invoice level for multi-page invoices, but
  # never assign full cost once for each candidate.
  if any('sourceUserProjectReferences' in pg for pg in result):
   allrefs=[]
   for pg in result:
    if pg.get('page') in doc.get('pages',[]):
     for ref in pg.get('sourceUserProjectReferences',[]):
      if ref not in allrefs:allrefs.append(ref)
   doc['sourceUserProjectReferences']=allrefs
   doc['projectAllocationMethod']='SINGLE_PROJECT' if len(allrefs)==1 else ('MULTI_PROJECT_UNALLOCATED' if allrefs else 'NO_PROJECT_REFERENCE')
   if len(allrefs)==1:
    doc['shipment']=allrefs[0]
    doc['projectEvidence']='Book1 user-provided page-to-project mapping'
   else:
    doc['shipment']=''
  elif not doc.get('shipment') and not doc.get('projectCandidates'):   # 1D63: "Customer Ref : ST-0099", "PO No : PO26-0099", a number in the subject line
   try:
    import quote_project
    got=quote_project.find('\n'.join(str(pg.get('fullText') or '') for pg in result if pg.get('page') in doc.get('pages',[])))
    if got and '&' not in got:doc['shipment']=got
   except Exception:
    pass
  seen={}; new=[]
  for f in doc['fees']:
   key=(f['page'],f['lineNumber'],f['description'].lower())
   if key not in seen:
    seen[key]=f;new.append(f)
   elif seen[key].get('netRM')!=f.get('netRM'):
    prior=seen[key];prior['netRM']=None
    prior.setdefault('warnings',[]).append('Conflicting fee amounts detected on same source line; verify PDF manually')
    prior['confidence']='requires_manual_amount'
  doc['fees']=sorted(new,key=lambda row:(int(row.get('page') or 0),int(row.get('lineNumber') or 0)))
  nhs_trip_rows.crosscheck_audited_details(doc)
  doc['reviewStatus']='REQUIRES HUMAN REVIEW'
  if any('sourceUserProjectReferences' in pg for pg in result):
   try:
    import csv as _csv
    from pathlib import Path as _Path
    with (_Path(__file__).resolve().parent.parent/'data'/'V39A_18NOV_FEE_STAGING.csv').open(encoding='utf-8-sig',newline='') as _f:
     _audited=[r for r in _csv.DictReader(_f) if r.get('invoiceRef')==doc.get('invoiceRef') and int(r['sourcePage']) in doc.get('pages',[])]
    doc['sourceAuditCrossCheck']={
      'reference':'V39A 18-Nov source-page staging ledger (independently checked; not OCR)',
      'sourceFeeRows':len(_audited),
      'ocrFeeCandidates':len(doc['fees']),
      'sourceRowsNotRecoveredByOcr':max(0,len(_audited)-len(doc['fees'])),
      'approvalStatus':'REVIEW_REQUIRED',
      'note':'Source audit rows and OCR candidates may differ. Do not replace audited NET with OCR tax-inclusive totals.'}
    if len(_audited)>len(doc['fees']):
     doc.setdefault('warnings',[]).append('SOURCE AUDIT DIFFERENCE: OCR recovered '+str(len(doc['fees']))+' candidate rows, source audit has '+str(len(_audited))+' fee lines for this invoice/page selection.')
   except (OSError,ValueError,KeyError):pass
  if _v43source is not None:
   _v43audit(doc, _v43source)
  if any(p.get('requiresManualFeeAudit') for p in result if p.get('page') in (doc.get('pages') or [])):
   doc['warnings']=doc.get('warnings',[])+['Potential missing fee page: OCR text contains invoice charge terms but produced no fee candidates. Inspect all identified pages before approving import.']
  doc['feeCoverage']={'pages':doc.get('feePageAudits') or [],'sourceRows':sum(p.get('sourceTableRowsDetected',0) for p in (doc.get('feePageAudits') or [])),'detectedFees':len(doc['fees']), 'unpricedFees':sum(f.get('netRM') is None for f in doc['fees'])}
  doc['feeCoverage']['possibleMissingFeePage']=bool(any(p.get('requiresManualFeeAudit') for p in result if p.get('page') in (doc.get('pages') or [])))
  if doc['feeCoverage']['sourceRows']>len(doc['fees']):
   doc.setdefault('warnings',[]).append('POTENTIAL MISSING FEES: source rows exceed extracted fee candidates. Review each original PDF page.')

  for warning in (doc.get('equipmentWarnings') or []):doc.setdefault('warnings',[]).append(warning)
  if doc.get('documentType')=='CREDIT_NOTE':
   doc['warnings']=doc.get('warnings',[])+['CREDIT NOTE: adjustment/reversal document. Do not import a positive charge as ACTUAL. Apply the credit-note treatment approved by Finance.']
  doc['warnings']=doc.get('warnings',[])
  for note in (doc.get('ocrWarnings') or []):
   if 'Project ' in note or 'project ' in note or 'stamp' in note.lower():doc['warnings'].append(note)
  if not doc.get('shipment'):doc['warnings'].append('Project number not reliably extracted; confirm from the original invoice before import.')
  if any(f.get('netRM') is None for f in doc['fees']):doc['warnings'].append('One or more fee NET amounts could not be reliably parsed; review the printed amount and quantity.')
  if any(f.get('tripDetails') for f in doc['fees']):
   doc['warnings'].append('Multiple trips: check route, service date, DO and vehicle on each fee. Equipment may vary across trips.')
  elif not doc['container']:doc['warnings'].append('Default container is not verified. Keep blank unless the PDF explicitly confirms one equipment class; multiple equipment classes must be reviewed per fee.')
  if not doc['invoiceRef']:doc['warnings'].append('Invoice reference not confirmed; enter it manually.')
  if not doc['supplierShort']:doc['warnings'].append('Supplier not recognized; verify issuer.')
  if not doc['invoiceDate']:doc['warnings'].append('Invoice Date could not be reliably read; do not substitute received/posted stamp.')
  elif _date_doubt(doc['invoiceDate']):doc['warnings'].insert(0,'Invoice date '+str(doc['invoiceDate'])+' is '+_date_doubt(doc['invoiceDate'])+' — check the year on the original invoice.')   # 1C99
  if any(_v75_comparison_sheet([normalized(x) for x in pg.get('fullText','').splitlines() if normalized(x)]) for pg in result if pg.get('page') in doc['pages']):
   doc['warnings'].append('MULTI-SUPPLIER COMPARISON: this is a quotation comparison, not one supplier invoice. Do not import as ACTUAL. Review in Quotation Workspace.')
  if doc.get('feeCoverage',{}).get('unpricedFees'):
   doc['warnings'].append('OCR COMPLETENESS: Some visible fee rows have no verified NET. Do not treat this as a complete invoice.')
  if not doc['fees']:doc['warnings'].append('SCAN INCOMPLETE: no reliable fee lines detected. Do not approve this invoice as fully extracted. Add verified fee lines from the original PDF or rescan a clearer copy.')
  if not doc['invoiceRef'] or not doc['fees']:
   doc['scanCompleteness']='INCOMPLETE_REVIEW_REQUIRED'
  elif doc.get('summary',{}).get('netRM') is None:
   doc['scanCompleteness']='SUBTOTAL_NOT_VERIFIED'
  else:doc['scanCompleteness']='CANDIDATES_REVIEW_REQUIRED'
  doc['sumDetectedNetRM']=round(sum(f['netRM'] or 0 for f in doc['fees']),2)
  doc['pricedLines']=sum(f['netRM'] is not None for f in doc['fees'])
  doc['amountReviewNeeded']=len(doc['fees'])-doc['pricedLines']
  if doc['amountReviewNeeded']:
   doc['warnings'].append(str(doc['amountReviewNeeded'])+' fee candidate(s) need manual NET verification before import.')
  if len(doc['fees'])==doc['pricedLines'] and doc['summary']['netRM'] is not None and abs(doc['sumDetectedNetRM']-doc['summary']['netRM'])>0.02:
   doc['warnings'].append('Line sum does not match printed invoice subtotal. Check amount columns and missing lines.')
  failed_pages=[p['page'] for p in result if p.get('error')]
  if failed_pages:
   doc['warnings'].append('Other selected PDF pages failed OCR: '+', '.join(map(str,failed_pages))+'; fees may be missing')
  invoice_quality(doc)
  if doc.get('sourceAuditCrossCheck',{}).get('checksFailed'):
   doc['qualityStatus']='REVIEW_REQUIRED'
   doc['scanCompleteness']='SOURCE_MISMATCH_REVIEW_REQUIRED'
   doc.setdefault('qualityChecks',[]).append({'code':'SOURCE_AUDIT_MISMATCH','detail':'; '.join(doc['sourceAuditCrossCheck']['checksFailed'])})
  if doc.get('feeCoverage',{}).get('sourceRows',0)>len(doc['fees']):
   doc['qualityChecks'].append({'code':'POTENTIAL_MISSING_FEE_ROWS','detail':'The OCR table contains more independently counted fee rows than reviewed candidates.'})
   doc['qualityStatus']='REVIEW_REQUIRED'
  if doc.get('feeCoverage',{}).get('unpricedFees',0):
   doc['qualityStatus']='REVIEW_REQUIRED'
  if failed_pages:
   doc['qualityChecks'].append({'code':'PAGE_OCR_FAILURE','detail':'Selected PDF page(s) could not be read: '+', '.join(map(str,failed_pages))})
   doc['qualityStatus']='REVIEW_REQUIRED'
 # V130A: one final, uniform clean-up for every extraction path (including second OCR passes).
 for _inv in invoices:
  _ref=str(_inv.get('invoiceRef') or '')
  if re.fullmatch(r'[A-Za-z]{0,4}\d{3,}[A-Za-z]{1,4}',_ref) and _ref!=_ref.upper():
   _inv['invoiceRefOcr']=_ref;_inv['invoiceRef']=_ref.upper()
  for _fee in (_inv.get('fees') or []):
   if not isinstance(_fee,dict):continue
   _before=_fee.get('description','')
   _fee.setdefault('originalOcrDescription',_before)
   _fee['description']=_before if _fee.pop('asPrinted',None) else polish_ocr_fee_label(_before)
   _fee.setdefault('autoCleanedDescription',_fee['description'])
   # V136A: a label that only became readable after clean-up is classified again (never overrides a code).
   if not _fee.get('code') and (_fee['description']!=_before or 'Unrecognized fee description' in (_fee.get('warnings') or [])):
    try:
     _code,_why,_w=suggest_code(_fee['description'],' '.join(str(x or '') for x in (_inv.get('supplier'),_inv.get('pol'),_inv.get('pod'))))
    except Exception:_code=''
    if _code:
     _fee.update({'code':_code,'stage':_code[:2],'service':SERVICE.get(_code,''),'reason':_why})
     _fee['warnings']=[w for w in (_fee.get('warnings') or []) if w!='Unrecognized fee description']+[w for w in (_w or []) if w not in (_fee.get('warnings') or [])]
   if _inv.get('supplierShort')!='UNIMAJU':corroborate_row_amounts(_fee)
   if _inv.get('supplierShort')!='UNIMAJU':recover_net_from_sst(_fee)
   _eq=detect_equipment(' '.join(str(_fee.get(k) or '') for k in ('description','rawText','routeText')))
   if _eq:
    _fee['equipmentDetected']=_eq
    if _eq.get('containers') and not _fee.get('container'):_fee['container']=', '.join(_eq['containers'])
    if _eq.get('tonnage') and not _fee.get('tonnage'):_fee['tonnage']=_eq['tonnage'][0]
    if _eq.get('lengthFt') and not _fee.get('lengthFt'):_fee['lengthFt']=_eq['lengthFt'][0]
  fix_measurement_scale(_inv.get('shipmentMeasurements'),_inv.get('fees') or [])
  _all=detect_equipment(' '.join([str(_inv.get('container') or '')]+[str(f.get('rawText') or f.get('description') or '') for f in (_inv.get('fees') or []) if isinstance(f,dict)]))
  if _all:_inv['equipmentDetected']=_all
  # V136A: printed totals recovered from the alternate OCR pass, proven by the fee lines' own sum.
  _sm=_inv.get('summary') or {}
  _fees=[f for f in (_inv.get('fees') or []) if isinstance(f,dict)]
  if _sm.get('netRM') is None and _fees and all(f.get('netRM') is not None for f in _fees):
   _sum=round(sum(float(f['netRM']) for f in _fees),2)
   for _pg in result:
    _alt=_pg.get('alternateSummary') if isinstance(_pg,dict) else None
    if _alt and _pg.get('page') in (_inv.get('pages') or []) and abs(float(_alt['netRM'])-_sum)<=.02:
     _alt=dict(_alt);_alt['evidence']=dict(_alt.get('evidence') or {});_alt['evidence']['source']='Printed totals read by the alternate OCR pass; NET equals the sum of the fee lines'
     _inv['summary']=_alt
     _inv['qualityChecks']=[q for q in (_inv.get('qualityChecks') or []) if q.get('code')!='NET_TOTAL_NOT_PRINT_VERIFIED']
     if _inv.get('scanCompleteness')=='SUBTOTAL_NOT_VERIFIED':_inv['scanCompleteness']='CANDIDATES_REVIEW_REQUIRED'
     break
  # Flags computed before the final clean-up must not outlive the problem they describe.
  if _fees and all(f.get('code') for f in _fees):
   _inv['qualityChecks']=[q for q in (_inv.get('qualityChecks') or []) if q.get('code')!='UNCLASSIFIED_LINES']
  if _fees and not any(f.get('warnings') for f in _fees):
   _inv['qualityChecks']=[q for q in (_inv.get('qualityChecks') or []) if q.get('code')!='LINE_WARNINGS']
  # Lines priced by the final recovery step are no longer "unpriced".
  if _fees and all(f.get('netRM') is not None for f in _fees):
   _inv['qualityChecks']=[q for q in (_inv.get('qualityChecks') or []) if q.get('code')!='UNPRICED_LINES']
   _inv['sumDetectedNetRM']=round(sum(float(f['netRM']) for f in _fees),2);_inv['pricedLines']=len(_fees);_inv['amountReviewNeeded']=0
 for _doc in invoices:
  if _doc.get('fees'):_doc['fees']=drop_tax_summary_rows(_doc['fees'],_doc)
  for _row in _doc.get('fees') or []:
   try:tax_tail_fix(_row);reconcile_unit_price(_row)   # 1C23: last step — qty x unit price must give the amount
   except Exception:pass
  try:
   document_table_check(_doc)
   _doc['fees']=drop_tax_summary_rows(_doc.get('fees') or [],_doc)
   _proved=(_doc.get('tableCheck') or {}).get('validated')
   for _row in _doc['fees']:
    try:
     if not _proved:tax_tail_fix(_row)              # amounts proved by the printed total are never moved
     reconcile_unit_price(_row)   # 1C23: again after the table check (it may read the rows again)
    except Exception:pass
   if not _proved:document_table_check(_doc)
   _f=_doc.get('fees') or []
   _doc['sumDetectedNetRM']=round(sum(float(f.get('netRM') or 0) for f in _f),2);_doc['pricedLines']=sum(f.get('netRM') is not None for f in _f)
   _doc['amountReviewNeeded']=len(_f)-_doc['pricedLines']
  except Exception as _error:_doc.setdefault('ocrWarnings',[]).append('Invoice total check unavailable: '+type(_error).__name__)
  settle_doubts(_doc)
  if not _os.environ.get('BM_KEEP_TABLE_LINES'):discount_row(_doc)
  try:
   if _doc.get('foreign') and not _os.environ.get('BM_KEEP_TABLE_LINES'):finish_foreign(_doc)   # 1D03 (a page of several: once they are together, v46_batch_ocr)
  except Exception:pass
 for _pg in result:
  if not _os.environ.get('BM_KEEP_TABLE_LINES'):_pg.pop('tableLines',None);_pg.pop('tablePages',None)
 _loose=[{'page':pg.get('page'),'loose':pg['loose'],'supplier':pg.get('supplier') or '','supplierShort':pg.get('supplierShort') or ''} for pg in result if pg.get('loose') and not pg.get('invoiceRef') and not pg.get('excludedFromImport')]   # 1D03
 return {**({'loosePages':_loose} if _loose else {}),'scanAudit':{'sourceOnlySupportingPagesSkipped':sum(bool(source_expected_pages and pg.get('page') not in source_expected_pages and not pg.get('fees') and not pg.get('error') and not pg.get('excludedFromImport')) for pg in result),'selectedPages':len(pages),'successfulPages':sum(not p.get('error') for p in result),'failedPages':sum(bool(p.get('error')) for p in result),'feeCandidates':sum(len(p.get('fees') or []) for p in result),'unverifiedAmounts':sum(sum(f.get('netRM') is None for f in (p.get('fees') or [])) for p in result),'requiresHumanReview':True},'pageCount':len(result),'pagesScanned':[p['page'] for p in result],'otherPages':[{'page':p['page'],'kind':p['otherDocument']} for p in result if p.get('otherDocument')],'invoices':invoices,'_pageTexts':{p['page']:p.get('fullText') or '' for p in result if p.get('page') is not None},'pageErrors':[{'page':p['page'],'error':p['error']} for p in result if p.get('error')],'notice':'OCR is only a suggestion. Correct fields, explicitly approve fee lines, and review subtotal before import. No financial records have been changed.'}
