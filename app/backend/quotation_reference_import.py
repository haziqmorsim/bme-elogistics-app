"""Audited four-source quotation import, authenticated admin-only. No ACTUAL/fee writes.

Only called from authenticated application API. Q-02 must already exist and its
fields are never overwritten. The transaction is all-or-nothing across four docs.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,uuid,copy,re,hashlib
import quotation_board as board
import audit_actor

SOURCE=Path(__file__).resolve().parent.parent/'data'/'quotation_source_payloads.json'
# 1C46: the four source quotations are checked against their audited totals by fingerprint — the project numbers,
# supplier names and totals themselves are company data and are not written in this (public) code
PROJECTS_SHA='aecb979540f29f18f33de0d89e9ebf1e1774cff3572a8fc09bc508733e599eb4'
EXPECTED_KEYS=frozenset(('05043a224928c786', '05b3cec3d8ab4175', '5043acd3c5f6b974', '5fbb969d5543d964', '60ad914982dd12a6', '8c9420d409fb4744', 'adbb7320faa0fedf', 'b14c6ebead00e66d', 'c996229c9be97f04', 'cfe7b165a84211bf', 'd7d9fc887d6e290c', 'e89dde51db8b6f3e'))
EXPECTED_SHA='08bcffaac14a430130ddd035ba80a3aea04382372ee0720311d0d111476f5744'

def _key(project,supplier):
 return hashlib.sha256(('%s|%s'%(project,supplier)).encode('utf-8')).hexdigest()[:16]


def normalized(value):
 return re.sub(r'[^a-z0-9]+','',str(value or '').casefold())

def load_sources():
 try:   # 1C42: a cloud server fetches the payload when it is used (1C46: in place of the repository's placeholder)
  import cloud_store;cloud_store.ensure_data(SOURCE,SOURCE.parent.parent)
 except Exception:pass
 data=json.loads(SOURCE.read_text(encoding='utf-8'))
 assert data['schema']=='boilermech-quotation-source-import-v1'
 docs=data['documents']
 if hashlib.sha256('|'.join(str(d['project']) for d in docs).encode('utf-8')).hexdigest()!=PROJECTS_SHA:raise ValueError('Source catalogue not complete')
 totals=[]
 for item in docs:
  d=item['document'];board.validate(d)
  for supplier in d['suppliers']:
   key=_key(item['project'],supplier['name'])
   if key not in EXPECTED_KEYS:continue # A supplier with no source quotation must not be presented as RM0 quote.
   subtotal=0.
   for section in d['sections']:
    for fee in section['rows']:
     bid=fee['bids'].get(supplier['id'],{})
     try:
      if bid.get('rate')!='' and bid.get('qty')!='':
       subtotal+=float(bid['rate'])*float(bid['qty'])*float(bid.get('fx') or 1)
     except (TypeError,ValueError):pass
   subtotal+=float(supplier.get('sstAmount') or 0)
   totals.append('%s=%.2f'%(key,round(subtotal,2)))
 if len(totals)!=len(EXPECTED_KEYS) or hashlib.sha256('\n'.join(sorted(totals)).encode('utf-8')).hexdigest()!=EXPECTED_SHA:
  raise ValueError('Source totals do not reconcile with the audited source quotations')
 return docs


def _blank_bid(bid):
 return not any(str((bid or {}).get(k) or '').strip() for k in ('rate','qty'))

def merge_existing(existing,incoming):
 """Fill missing data only. Preserve all user-entered values, IDs, workflow and audit."""
 merged=copy.deepcopy(existing);report={'sectionsAdded':0,'feeRowsAdded':0,'bidsAdded':0,'bidsPreserved':0,'metaFilled':[],'sourceConflicts':[]}
 meta=merged.setdefault('meta',{})
 for key,value in incoming.get('meta',{}).items():
  if key in ('notes','preparedBy','managerName','managerEmail','cooEmail'):continue
  if (meta.get(key) is None or str(meta.get(key)).strip()=='') and value:
   meta[key]=value;report['metaFilled'].append(key)
 # Never touch workflow or user-entered metadata. Only add supplier options absent from the existing document.
 supplier_map={}
 for supplier_index,target in enumerate(incoming['suppliers']):
  match=next((x for x in merged.get('suppliers',[]) if normalized(x.get('name'))==normalized(target['name']) and target.get('name')),None)
  if match is None and supplier_index<len(merged.get('suppliers',[])):
   placeholder=merged['suppliers'][supplier_index]
   if not str(placeholder.get('name') or '').strip():
    match=placeholder;match['name']=target['name']
  if match is None:
   if len(merged['suppliers'])>=4:
    report['sourceConflicts'].append('Supplier '+target['name']+' could not be added (4 supplier limit)')
    continue
   match=copy.deepcopy(target);match['id']=str(uuid.uuid4());merged['suppliers'].append(match)
  supplier_map[target['id']]=match['id']
  # SST only when empty; never override a manually filled amount.
  for key in ('sstAmount','sstCalcBase','sstPercent'):
   old=str(match.get(key) or '').strip()
   default_zero=(key=='sstAmount' and old in ('0','0.00') and not str(match.get('sstCalcBase') or '').strip() and not str(match.get('sstPercent') or '').strip())
   if (not old or default_zero) and str(target.get(key) or '').strip():match[key]=target[key]
  if not match.get('equipmentPlan') and target.get('equipmentPlan'):
   match['equipmentPlan']=copy.deepcopy(target['equipmentPlan'])
 for sec in incoming['sections']:
  target_sec=next((x for x in merged['sections'] if normalized(x.get('name'))==normalized(sec['name'])),None)
  if target_sec is None:
   target_sec={'id':str(uuid.uuid4()),'name':sec['name'],'rows':[]};merged['sections'].append(target_sec)
   report['sectionsAdded']+=1
  for fee in sec['rows']:
   key=normalized(fee.get('name'))
   candidates=[r for r in target_sec['rows'] if normalized(r.get('name'))==key]
   existing_row=candidates[0] if len(candidates)==1 else None
   if not existing_row and not candidates:
    # Preserve row evidence; remap imported supplier IDs.
    new_row=copy.deepcopy(fee);new_row['id']=str(uuid.uuid4());new_row['bids']={supplier_map[k]:copy.deepcopy(v) for k,v in fee['bids'].items() if k in supplier_map}
    target_sec['rows'].append(new_row);report['feeRowsAdded']+=1
   elif existing_row:
    existing_row.setdefault('bids',{})
    for oldid,bid in fee['bids'].items():
     newid=supplier_map.get(oldid)
     if newid is None:continue
     previous=existing_row['bids'].get(newid)
     if _blank_bid(bid):continue  # Never repeatedly re-add unquoted source cells.
     if previous is None or _blank_bid(previous):
      # Do not replace a manually declared N/A with source values.
      if isinstance(previous,dict) and previous.get('notApplicable'):
       report['bidsPreserved']+=1;continue
      existing_row['bids'][newid]=copy.deepcopy(bid);report['bidsAdded']+=1
     else:report['bidsPreserved']+=1
   else:report['sourceConflicts'].append(f'Ambiguous duplicate Fee Description: {sec["name"]} / {fee["name"]}')
 return merged,report


def prepare(existing_records):
 """Pure plan, usable in tests without PostgreSQL. No user record overwritten."""
 source=load_sources(); existing_records=[copy.deepcopy(r) for r in existing_records]
 plans=[]
 q02=[d for d in existing_records if d.get('quotationNumber')=='Q-02']
 if len(q02)!=1:raise ValueError('Existing Q-02 must be present exactly once; cannot safely fill MP0815.')
 q02=q02[0]
 if normalized(q02.get('meta',{}).get('project')) not in ('',normalized('MP0815')) and 'mp0815' not in normalized(q02.get('meta',{}).get('project')):
  raise ValueError('Q-02 currently belongs to a different project; import blocked to avoid overwriting your work.')
 for item in source:
  project=item['project']
  if project=='MP0815': match=q02
  else:
   matches=[d for d in existing_records if normalized(d.get('meta',{}).get('project'))==normalized(project)]
   if len(matches)>1:raise ValueError(f'{project} has multiple existing quotations; resolve duplicates before importing')
   match=matches[0] if matches else None
  if match:
   if board.current_status(match)=='Finalized':
    raise ValueError(f'{project} is finalized, cannot safely edit an approved quotation')
   doc,changes=merge_existing(match,item['document'])
   if project=='MP0815' and doc.get('meta',{}).get('project','').strip()=='':doc['meta']['project']='MP0815'
   kind='merge';doc_id=match['id'];doc['id']=doc_id
   # All existing revision, owner & approval records remain intact.
  else:
   doc=copy.deepcopy(item['document']);doc_id=str(uuid.uuid4());doc['id']=doc_id
   changes={'sectionsAdded':len(doc['sections']),'feeRowsAdded':sum(len(s['rows']) for s in doc['sections']),'bidsAdded':0,'bidsPreserved':0,'metaFilled':[],'sourceConflicts':[]};kind='create'
  board.validate(doc)
  plans.append({'project':project,'action':kind,'id':doc_id,'doc':doc,'changes':changes})
 return plans


def run(preview=True,actor=None):
 if not preview and (not actor or actor.get('role')!='admin' or not actor.get('id')):
  raise PermissionError('Only a signed-in Administrator can import historical quotations')
 with board._connect() as conn:
  conn.execute('BEGIN IMMEDIATE')
  if not preview:board._assign_missing_numbers(conn)
  rows=conn.execute('SELECT id,payload,created_at,updated_at FROM quotation_documents').fetchall()
  records=[];stored={}
  for doc_id,body,created,updated in rows:
   d=json.loads(body);d['id']=doc_id;records.append(d);stored[doc_id]=(created,updated,d)
  plans=prepare(records)
  result=[{'project':p['project'],'action':p['action'],'changes':p['changes']} for p in plans]
  if preview:return {'ok':True,'preview':True,'willImport':result,'notes':['The existing Q-02 fields are not overwritten.','Financial source totals have been checked against the four original documents.','The changes are drafts, not approved quotations.']}
  # A consistent backup of all affected records remains durable on disk for recovery.
  # DO NOT copy credentials or sensitive values into the distributable ZIP.
  backup=Path(__file__).resolve().parent.parent/'quotation_import_backups'
  backup.mkdir(exist_ok=True)
  ts=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
  dest=backup/f'quote_pre_import_{ts}.json'
  dest.write_text(json.dumps({'at':ts,'existing':records},ensure_ascii=False,indent=2),encoding='utf-8')
  try:dest.chmod(0o600)
  except OSError:pass
  now=datetime.now(timezone.utc).isoformat(timespec='microseconds')
  for p in plans:
   doc=p['doc'];doc_id=p['id'];previous=stored.get(doc_id)
   # If no new information exists, keep audit clean and do not touch revision.
   if previous and previous[2]==doc:continue
   doc['updatedBy']=audit_actor.actor_name(actor)
   doc['updatedByUserId']=actor['id']
   doc['updatedAt']=now
   if previous:
    old=previous[2]
    doc['quotationNumber']=old['quotationNumber']
    doc['createdBy']=old.get('createdBy','Legacy record (not recorded)')
    doc['createdAt']=old.get('createdAt') or previous[0]
    board.validate(doc)
    audit_actor.log_event(conn,'quotation',doc_id,'SOURCE_IMPORT_MERGE',actor,before=old,after=doc,detail={'sourceProject':p['project']})
    conn.execute('UPDATE quotation_documents SET payload=?,updated_at=? WHERE id=?',(json.dumps(doc,ensure_ascii=False,separators=(',',':')),now,doc_id))
   else:
    doc['quotationNumber']=board._next_quotation_number(conn)
    doc['createdBy']=audit_actor.actor_name(actor);doc['createdByUserId']=actor['id'];doc['createdAt']=now
    board.validate(doc)
    audit_actor.log_event(conn,'quotation',doc_id,'SOURCE_IMPORT_CREATE',actor,after=doc,detail={'sourceProject':p['project']})
    conn.execute('INSERT INTO quotation_documents(id,payload,created_at,updated_at) VALUES(?,?,?,?)',(doc_id,json.dumps(doc,ensure_ascii=False,separators=(',',':')),now,now))
  return {'ok':True,'imported':result,'backupCreated':dest.name,'note':'Drafts created or merged. Verify in the Quotation screen before forwarding for approval.'}
