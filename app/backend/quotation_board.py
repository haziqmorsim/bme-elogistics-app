"""Separate quotation documents stored in BoilerMech PostgreSQL; never touches ACTUAL fee ledger."""
import json,db_backend as db,uuid,datetime,os,hmac,hashlib,base64,re,threading
from pathlib import Path
import audit_actor
DB=Path(__file__).resolve().parent.parent/'postgresql_connection'
MAX_DOCUMENT=8*1024*1024
# 1C23: the manager's approval ends the quotation's own approval ('Manager Approved' — waiting for the invoice). The COO
# does not approve the quotation by itself: when the supplier's invoice has been checked (AI Verification: user → manager
# → COO) and the COO approves it, the quotation is finalized and locked with that supplier (finalize_from_invoice).
# 'COO Review' is kept for quotations that were already waiting for the COO before this version.
STATUSES={'Preparing','Manager Review','Manager Approved','COO Review','Finalized'}

def _review_summary(d):
    import record_review
    return record_review.summary(d)

def current_status(doc):
    # Old approved quotations remain legally frozen; old rejections return for preparation.
    decision=doc.get('managementDecision') or {}
    state=decision.get('status')
    if state in ('Approved','Finalized') or doc.get('finalizedAt'):
        return 'Finalized'
    if state in STATUSES:return state
    return 'Preparing'

def check_manager_credential(credential):
    expected=os.environ.get('BM_GOH_APPROVAL_KEY','')
    if len(expected)<8:
        raise ValueError('COO finalization credential is not configured. Set BM_GOH_APPROVAL_KEY (at least 8 characters).')
    if not isinstance(credential,str) or not hmac.compare_digest(credential,expected):
        raise ValueError('Invalid COO finalization credential')

def _has_final_history(payload):
    return current_status(payload)=='Finalized' or any(
        isinstance(x,dict) and (x.get('status') in ('Approved','Finalized') or x.get('action')=='finalize')
        for x in (payload.get('decisionHistory') or []))

def _sent_back(payload):
    """1D34: the last step was "send back for revision" and nobody sent it to the manager again."""
    last=next((x for x in reversed(payload.get('decisionHistory') or []) if isinstance(x,dict) and x.get('action')),{})
    return current_status(payload)=='Preparing' and last.get('action')=='to_preparing'

def _just(at,seconds=60):
    try:return 0<=(datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(str(at))).total_seconds()<seconds
    except (TypeError,ValueError):return False

def decision_action(doc_id,action,credential='',signature='',reason='',supplier_id='',actor=None):
    # The old approve/reject/signature endpoints are deliberately retired.
    # 1C36: two levels — 1 Prepared By (send to the manager), 2 Approved By (the manager picks the winning supplier,
    # approves, and the quotation is finalized and locked). The COO only marks a finalized quotation as reviewed.
    if action not in ('to_manager','to_coo','to_preparing','finalize','coo_review'):
        raise ValueError('Invalid quotation workflow action')
    if action=='coo_review':
        return coo_review(doc_id,actor,reason)
    # V19A: no separate COO password prompt for finalization. Server still enforces the locked state.
    actor_name=audit_actor.actor_name(actor)
    now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')
    with _connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=conn.execute('SELECT payload,updated_at FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        if not row:raise KeyError('This job no longer exists — it may have been deleted')
        payload=json.loads(row[0]);previous=current_status(payload)
        if action=='to_preparing' and (not isinstance(reason,str) or len(reason.strip())<10):
            raise ValueError('A written return reason of at least 10 characters is required')
        # 1D31: the same step again (a double click, or the answer was lost and it was pressed again): it is already done
        done={'to_preparing':'Preparing','to_manager':'Manager Review'}.get(action)
        last=(payload.get('decisionHistory') or [None])[-1]
        if done==previous and isinstance(last,dict) and last.get('action')==action and str(last.get('byId') or '')==str((actor or {}).get('id') or '') and _just(last.get('at')):
            return {'ok':True,'status':previous,'updatedAt':str(row[1]),'quotation':payload,'again':True}
        if action=='to_manager' and previous not in ('Preparing','Manager Review'):
            raise QuotationConflict('Send the job back to preparing before it goes to the manager again')
        # V164G: a quotation the manager prepared himself goes straight to the COO (no self-review step)
        import access_control   # 1C91: "the manager" here is whoever holds the Approve right
        approver=access_control.can_approve(actor or {})
        manager_direct=action=='to_coo' and previous=='Preparing' and approver
        if action=='to_coo' and previous not in ('Manager Review',) and not manager_direct:
            raise QuotationConflict('Send the job to the manager first' if previous!='Manager Approved' else 'Already approved by the manager — it now waits for the invoice')
        # 1D05: an approved and locked job can be sent back by an approver (a cheaper quotation came in): it is opened again
        reopen=previous=='Finalized' and action=='to_preparing'
        if reopen and not approver:raise PermissionError('Only an approver may send an approved job back')
        if reopen and (payload.get('finalizedBy') or {}).get('kind')=='invoice':
            raise QuotationConflict('This job was locked by its approved invoice. Return that invoice in AI Verification first, then send the job back.')
        if previous=='Finalized' and not reopen:raise QuotationConflict('This job is approved and locked. Ask an approver to send it back, or duplicate it for a new revision.')
        # 1C23: the manager approves; the COO approves the invoice later, which finalizes the quotation
        newstatus={'to_manager':'Manager Review','to_coo':'Manager Approved','to_preparing':'Preparing','finalize':'Finalized'}[action]
        if action=='finalize':
            # 1C36: the manager approves from Manager Review (or a quotation he prepared himself); quotations that were
            # already with the COO or waiting for an invoice under the old flow can be approved as well
            if previous not in ('Manager Review','COO Review','Manager Approved') and not (previous=='Preparing' and approver):
                raise ValueError('Send the job to the manager before approving it')
            suppliers=payload.get('suppliers') or []
            if not supplier_id and direction(payload.get('meta'))=='Local':supplier_id=str((payload.get('meta') or {}).get('pickedSupplierId') or '')   # 1D55: the one its preparer chose
            chosen=next((s for s in suppliers if s.get('id')==supplier_id),None)
            if not chosen or not str(chosen.get('name','')).strip():
                raise ValueError('Select a named winning supplier before finalizing')
            rows=[r for sec in payload.get('sections',[]) for r in sec.get('rows',[])]
            if not rows:raise ValueError('Add fee lines before finalization')
            # 1C79: a supplier rarely prices every fee of the job — the approval no longer asks for every line; it needs
            # one priced line of the chosen supplier (a line with a rate, a quantity and a unit) to mean anything
            if not any(_bid_is_complete(r.get('bids',{}).get(supplier_id)) and not (r.get('bids',{}).get(supplier_id) or {}).get('notApplicable') for r in rows):
                raise ValueError('The chosen supplier has no priced fee line — enter at least one rate before approving')
            payload['selectedSupplierId']=supplier_id
            payload['finalizedAt']=now
        released=''
        if reopen:
            released=next((str(s.get('name') or '') for s in payload.get('suppliers') or [] if s.get('id')==payload.get('selectedSupplierId')),'')
            for k in ('finalizedAt','selectedSupplierId','finalizedBy'):payload.pop(k,None)
            if isinstance(payload.get('meta'),dict):payload['meta'].pop('managerName',None)      # whoever approves next is named anew
        if newstatus=='Preparing':payload.pop('cooReview',None);payload.pop('reviews',None)   # 1C37/1C52: returned — the next version is reviewed again
        payload['managementDecision']={'status':newstatus,'by':actor_name,'at':now}
        payload['status']=newstatus
        history=payload.get('decisionHistory')
        if not isinstance(history,list):history=[]
        if manager_direct and not str(reason or '').strip():
            reason='Prepared and approved by the manager — waits for the invoice'
        history.append({'action':action,'from':previous,'status':newstatus,'at':now,
                        'by':actor_name,'byId':(actor or {}).get('id'),
                        'selectedSupplierId':supplier_id if action=='finalize' else '',
                        **({'releasedSupplier':released[:120]} if released else {}),
                        'reason':str(reason or '').strip()[:2000]})
        payload['decisionHistory']=history[-150:]
        payload['updatedBy']=actor_name
        payload['updatedByUserId']=(actor or {}).get('id')
        payload['updatedAt']=now
        audit_actor.log_event(conn,'quotation',doc_id,action.upper(),actor,before=json.loads(row[0]),after=payload,
                              detail={'status':newstatus})
        conn.execute('UPDATE quotation_documents SET payload=?,updated_at=? WHERE id=?',
                     (json.dumps(payload,ensure_ascii=False,separators=(',',':')),now,doc_id))
    return {'ok':True,'status':newstatus,'updatedAt':now,'quotation':payload}

def step_people(history):
    """1D05 · Who sent the version now on the way and who approved it: {'sender': {'id','name'}, 'approver': {...}} from the
    history of a job or an invoice review (what came before the last return belongs to an older version)."""
    out={}
    rows=[h for h in history or [] if isinstance(h,dict)]
    back=lambda h:str(h.get('action') or '').lower() in ('to_preparing','reopen_by_invoice','return_user','return_manager','return_coo')
    if rows and back(rows[-1]):rows=rows[:-1]                      # the return just made: the version it ends
    for h in reversed(rows):
        if back(h):break
        a=str(h.get('action') or '').lower()
        k='approver' if a in ('finalize','to_coo','coo_finalize') else 'sender' if a in ('to_manager','user_complete','manager_submit') else ''
        if k and k not in out:out[k]={'id':h.get('byId'),'name':str(h.get('by') or '')}
    return out

def coo_review(doc_id,actor,note=''):
    """1C52: anyone with the Review right (not only the COO) marks the quotation as reviewed once it was sent to the
    manager. Nothing else changes; several reviewers may each add their review and everybody sees who reviewed it."""
    import record_review
    actor_name=audit_actor.actor_name(actor)
    with _connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=conn.execute('SELECT payload FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        if not row:raise KeyError('This job no longer exists — it may have been deleted')
        payload=json.loads(row[0])
        # 1C37: as soon as the user has sent it to the manager, or after the manager approved it
        if current_status(payload) not in ('Manager Review','COO Review','Manager Approved','Finalized'):
            raise QuotationConflict('A job is reviewed after it is sent to the manager')
        stage=current_status(payload)
        try:entry=record_review.add(payload,actor,note,stage)
        except record_review.AlreadyReviewed as exc:raise QuotationConflict(str(exc))
        if not (payload.get('cooReview') or {}).get('at'):   # older screens show the first review
            payload['cooReview']={'by':entry['by'],'at':entry['at'],'note':entry['note'],'role':entry['role']}
        history=payload.get('decisionHistory') if isinstance(payload.get('decisionHistory'),list) else []
        history.append({'action':'coo_review','from':stage,'status':stage,'at':entry['at'],'by':actor_name,'role':entry['role'],'reason':entry['note']})
        payload['decisionHistory']=history[-150:]
        audit_actor.log_event(conn,'quotation',doc_id,'REVIEW',actor,detail={'status':'Reviewed','role':entry['role']})
        conn.execute('UPDATE quotation_documents SET payload=?,updated_at=? WHERE id=?',
                     (json.dumps(payload,ensure_ascii=False,separators=(',',':')),entry['at'],doc_id))
    return {'ok':True,'status':'COO Reviewed','review':entry,'reviews':record_review.reviews_of(payload),'updatedAt':entry['at'],'quotation':payload}

def finalize_from_invoice(doc_id, supplier_id, actor, invoices):
    """1C23: the COO approved the invoice(s) of this quotation in AI Verification — the quotation is finalized and
    locked with that supplier. invoices: [{'id','invoiceRef'}]. Returns (payload, previous status) or None when it was
    already finalized."""
    actor_name=audit_actor.actor_name(actor)
    now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')
    with _connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=conn.execute('SELECT payload FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        if not row:raise KeyError('This job no longer exists — it may have been deleted')
        before=json.loads(row[0]);payload=json.loads(row[0]);previous=current_status(payload)
        if previous=='Finalized':return None
        if previous in ('Preparing','Manager Review'):
            # the manager has not approved the quotation yet — it is finalized when he does
            raise QuotationConflict('The job is still in '+previous+' — it is finalized when the manager approves it')
        refs=', '.join(str(x.get('invoiceRef') or '') for x in invoices if x.get('invoiceRef'))
        payload['selectedSupplierId']=supplier_id
        payload['finalizedAt']=now
        payload['finalizedBy']={'kind':'invoice','verificationIds':[x.get('id') for x in invoices],'invoiceRefs':[x.get('invoiceRef') for x in invoices],'at':now,'by':actor_name}
        payload['managementDecision']={'status':'Finalized','by':actor_name,'at':now}
        payload['status']='Finalized'
        history=payload.get('decisionHistory') if isinstance(payload.get('decisionHistory'),list) else []
        history.append({'action':'finalize_by_invoice','from':previous,'status':'Finalized','at':now,'by':actor_name,'selectedSupplierId':supplier_id,
                        'reason':f'Invoice {refs} checked by the user and the manager and approved by the COO in AI Verification — quotation finalized and locked'})
        payload['decisionHistory']=history[-150:]
        payload['updatedBy']=actor_name;payload['updatedByUserId']=(actor or {}).get('id');payload['updatedAt']=now
        audit_actor.log_event(conn,'quotation',doc_id,'FINALIZE_BY_INVOICE',actor,before=before,after=payload,detail={'status':'Finalized','invoices':refs})
        conn.execute('UPDATE quotation_documents SET payload=?,updated_at=? WHERE id=?',(json.dumps(payload,ensure_ascii=False,separators=(',',':')),now,doc_id))
    return payload,previous


def reopen_from_invoice(doc_id, actor, reason=''):
    """1C23: the COO withdrew the invoice approval — a quotation that was finalized by that approval (not by hand) goes
    back to 'Manager Approved' and waits for the invoice again. Returns the payload or None (nothing to do)."""
    actor_name=audit_actor.actor_name(actor)
    now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')
    with _connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=conn.execute('SELECT payload FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        if not row:return None
        before=json.loads(row[0]);payload=json.loads(row[0])
        if current_status(payload)!='Finalized' or (payload.get('finalizedBy') or {}).get('kind')!='invoice':return None
        for k in ('finalizedAt','selectedSupplierId','finalizedBy'):payload.pop(k,None)
        payload['managementDecision']={'status':'Manager Approved','by':actor_name,'at':now}
        payload['status']='Manager Approved'
        history=payload.get('decisionHistory') if isinstance(payload.get('decisionHistory'),list) else []
        history.append({'action':'reopen_by_invoice','from':'Finalized','status':'Manager Approved','at':now,'by':actor_name,
                        'reason':('The COO withdrew the invoice approval — the quotation waits for the invoice again. '+str(reason or '')).strip()[:2000]})
        payload['decisionHistory']=history[-150:]
        payload['updatedBy']=actor_name;payload['updatedAt']=now
        audit_actor.log_event(conn,'quotation',doc_id,'REOPEN_BY_INVOICE',actor,before=before,after=payload,detail={'status':'Manager Approved'})
        conn.execute('UPDATE quotation_documents SET payload=?,updated_at=? WHERE id=?',(json.dumps(payload,ensure_ascii=False,separators=(',',':')),now,doc_id))
    return payload


def _parse_quote_rate(raw):
    text=str(raw if raw is not None else '').strip()
    match=re.fullmatch(r'(?:(RM|MYR|US|USD|SGD|EUR)\s*)?(\d+(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s*(?:/|per)\s*[A-Za-z][A-Za-z0-9 -]{0,20})?',text,re.IGNORECASE)
    if not match:raise ValueError('Invalid quoted rate')
    currency=(match.group(1) or 'MYR').upper()
    if currency=='RM':currency='MYR'
    if currency=='US':currency='USD'
    return float(match.group(2).replace(',','')),currency

def covers(doc, supplier_id):
    """1C79: {row id: [fee names]} — what each inclusive (lump-sum) price of one supplier covers: the contents written on
    the price itself (bid.includes: THC, B/L fee …) and the fees of this job marked "included in" it, each name once."""
    out = {}
    secs = (doc or {}).get('sections') if isinstance(doc, dict) else None
    rows = [r for sec in (secs if isinstance(secs, list) else []) if isinstance(sec, dict)
            for r in (sec.get('rows') if isinstance(sec.get('rows'), list) else []) if isinstance(r, dict)]
    names = {str(r.get('id')): ' '.join(str(r.get('name') or '').split('\n')[0].split())[:120] for r in rows}

    def add(rid, name):
        name = ' '.join(str(name or '').split())[:80]
        if not name:
            return
        lst = out.setdefault(rid, [])
        n = name.lower()   # "THC" and "THC charges" are the same fee: named once
        if not any(n in x.lower() or x.lower() in n for x in lst):
            lst.append(name)
    bid = lambda r: (r.get('bids') if isinstance(r.get('bids'), dict) else {}).get(supplier_id)
    for r in rows:
        b = bid(r)
        if isinstance(b, dict) and not b.get('notApplicable'):
            for x in (b.get('includes') if isinstance(b.get('includes'), list) else [])[:20]:
                if isinstance(x, str):
                    add(str(r.get('id')), x)
    for r in rows:
        b = bid(r)
        host = str((b or {}).get('includedIn') or '') if isinstance(b, dict) and b.get('notApplicable') else ''
        if host and host in names:
            add(host, names.get(str(r.get('id'))))
    return {k: v[:20] for k, v in out.items() if v}


def _bid_is_complete(b):
    # V164E: a charge the supplier covers inside another inclusive price is complete
    if isinstance(b,dict) and b.get('notApplicable') and str(b.get('includedIn') or '').strip():return True
    if not isinstance(b,dict) or not str(b.get('uom') or '').strip():return False
    try:
        rate,currency=_parse_quote_rate(b.get('rate'));qty=float(b.get('qty'));fx=float(b.get('fx') or 1)
        if currency!='MYR' and fx<=1:return False
        return all(map(lambda v:__import__('math').isfinite(v),(rate,qty,fx))) and rate>=0 and qty>0 and fx>0
    except (ValueError,TypeError):return False


class QuotationConflict(Exception):
    pass

_quote_init_lock = threading.Lock()
_quote_tables_initialized = False

def _connect():
    global _quote_tables_initialized
    cx=db.connect(DB,timeout=15)
    if not _quote_tables_initialized:
        try:
            with _quote_init_lock:
                if not _quote_tables_initialized:
                    cx.execute('CREATE TABLE IF NOT EXISTS quotation_documents (id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)')
                    cx.execute('''CREATE TABLE IF NOT EXISTS bm_quotation_presets (
                        user_id BIGINT PRIMARY KEY REFERENCES bm_users(id) ON DELETE CASCADE,
                        payload TEXT NOT NULL)''')
                    cx.commit()
                    _quote_tables_initialized=True
        except BaseException:
            cx.close()
            raise
    return cx

def _used_quotation_numbers(conn):
    """Fetch only Q-numbers, not multi-MB quotation payloads, from Supabase.

    Internal UUID remains the stable identifier. Deleted Q-numbers may be reused
    according to the established application numbering policy.
    """
    rows=conn.execute("SELECT payload::jsonb->>'quotationNumber' FROM quotation_documents").fetchall()
    numbers=set()
    for (num,) in rows:
        if isinstance(num,str) and re.fullmatch(r'Q-\d+',num):
            numbers.add(int(num[2:]))
    return numbers

def _smallest_available(numbers):
    i=1
    while i in numbers:i+=1
    return i

def _assign_missing_numbers(conn):
    """Backfill old documents without rewriting existing nonempty Q numbers.

    V163A: read only the small Q-number column first; full payloads are fetched only for
    the (normally zero) rows that still need a number. Previously every new quotation and
    every Duplicate downloaded every quotation from Supabase, which made them slow."""
    heads=conn.execute("SELECT id,payload::jsonb->>'quotationNumber' FROM quotation_documents ORDER BY created_at,id").fetchall()
    missing=[str(i) for i,num in heads if not (isinstance(num,str) and re.fullmatch(r'Q-\d+',num))]
    if not missing:return
    used={int(num[2:]) for _,num in heads if isinstance(num,str) and re.fullmatch(r'Q-\d+',num)}
    for doc_id in missing:
        body=conn.execute('SELECT payload FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        if not body:continue
        payload=json.loads(body[0])
        next_n=_smallest_available(used)
        payload['quotationNumber']=f'Q-{next_n:02d}'
        used.add(next_n)
        conn.execute('UPDATE quotation_documents SET payload=? WHERE id=?',
                     (json.dumps(payload,ensure_ascii=False,separators=(',',':')),doc_id))


QUOTATION_NUMBER_PATTERN=re.compile(r'Q-\d{1,15}')

def normalize_requested_number(value):
    """Accept J-7, Q-7, q 1234, 1234567 -> Q-1234567 (1C75: shown as J-1234567, kept as Q- — see job_numbers).
    Any 1-15 digit length; no padding imposed. 1C85: J2612-01 (a job of the month) -> Q-261201."""
    import job_numbers
    text=re.sub(r'\s+','',str(value or '')).upper()
    if not text:return ''
    dated=job_numbers.stored(text)
    if dated and job_numbers._dated(dated[2:]):return dated
    if text.isdigit():text='Q-'+text
    elif text[:1] in ('J','Q'):text='Q-'+text[1:].lstrip('-')
    if not QUOTATION_NUMBER_PATTERN.fullmatch(text) or int(text[2:])<1:
        raise ValueError('The job number must be like J2612-01 (the year and month, and a count) or J- followed by 1 to 15 digits, e.g. J-1234')
    return text

def _apply_requested_number(conn,doc,doc_id,current):
    """Allow a preparer to set their own Q-number of any digit length, unique across quotations."""
    requested=normalize_requested_number(doc.pop('requestedQuotationNumber','') or '')
    if not requested or requested==current:return current
    rows=conn.execute("SELECT id,payload::jsonb->>'quotationNumber' FROM quotation_documents").fetchall()
    for other_id,num in rows:
        if str(other_id)!=doc_id and isinstance(num,str) and num.upper()==requested:
            import job_numbers
            raise ValueError(str(job_numbers.display(requested))+' is already used by another job')
    return requested

def _next_quotation_number(conn):
    _assign_missing_numbers(conn)
    # 1C85: numbered by the month it is made — J2612-01, J2612-02 … (kept as Q-261201, see job_numbers)
    import job_numbers
    return job_numbers.next_stored(_used_quotation_numbers(conn))

DIRECTIONS=('Export','Import','Local')


def direction(meta):
    """Export (also every job made before there were types), Import or Local."""
    d=(meta or {}).get('direction')
    return d if d in DIRECTIONS else 'Export'


def validate(doc):
    if not isinstance(doc,dict):raise ValueError('Quotation must be an object')
    if len(json.dumps(doc,ensure_ascii=False))>MAX_DOCUMENT:raise ValueError('Quotation exceeds the 8 MB document safety limit')
    if doc.get('version')!=59:raise ValueError('Unsupported quotation format')
    if not isinstance(doc.get('meta'),dict):raise ValueError('Missing project details')
    meta=doc['meta']
    # 1D14: a job is an Export (goods leave, the default — and every job made before) or an Import (goods come in)
    # 1D17: or a Local job — a lorry inside Malaysia, from one place to another
    if meta.get('direction') not in (None,'')+DIRECTIONS:raise ValueError('A job is an Export, an Import or a Local job')
    for key,size in (('pickupCompany',160),('deliveryDate',40)):   # 1D17: of a Local job
      if meta.get(key) is not None and (not isinstance(meta[key],str) or len(meta[key])>size):raise ValueError('Invalid '+{'pickupCompany':'pick-up company','deliveryDate':'delivery date'}[key])
    typed=meta.get('items')   # 1D14: what was typed as the item quoted — offered again the next time
    if typed is not None and (not isinstance(typed,list) or len(typed)>30 or any(not isinstance(x,str) or len(x)>100 for x in typed)):raise ValueError('Invalid items quoted')
    if meta.get('pickedSupplierId') is not None and (not isinstance(meta['pickedSupplierId'],str) or len(meta['pickedSupplierId'])>100):raise ValueError('Invalid supplier chosen')
    if meta.get('via') is not None:   # 1D55: the stops on the way of a Local job; one still being typed (no place yet) is kept, not a mistake
      via=meta['via']
      if not isinstance(via,list) or len(via)>8 or any(not isinstance(x,dict) or x.get('kind') not in ('pick','drop') or not isinstance(x.get('place',''),str) or len(x.get('place',''))>160 for x in via):raise ValueError('Invalid stops on the way')
      meta['via']=[{'kind':x['kind'],'place':x.get('place',''),**({'own':True} if x.get('own') is True else {})} for x in via]   # own (1D59): a route with a lorry and a price of its own
    if any(k in meta for k in ('jobs','stops','split')):   # 1C64: jobs on the trip and drops (see trip_jobs)
      import trip_jobs
      meta['stops']=trip_jobs.clean_stops(meta.get('stops'))
      jobs=trip_jobs.clean_jobs(meta.get('jobs'),meta['stops'])
      meta['jobs']=jobs if len(jobs)>1 else []
      meta['split']=trip_jobs.clean_split(meta.get('split'))
    if not isinstance(doc.get('sections'),list) or len(doc['sections'])>40:raise ValueError('Invalid sections')
    supp=doc.get('suppliers')
    if not isinstance(supp,list) or not 2<=len(supp)<=6:raise ValueError('2–6 suppliers required')
    if not all(isinstance(s,dict) and isinstance(s.get('id'),str) and len(s['id'])<100 for s in supp):raise ValueError('Invalid supplier')
    # A supplier's offered container arrangement belongs to that supplier,
    # not to the shipment-wide cargo description. Incomplete draft items are
    # permitted, but invalid counts / oversized equipment strings are not.
    # 1C27: quotedEquipmentPlan keeps what the supplier really quoted while the
    # comparison runs at one common quantity; it obeys the same rules.
    for supplier in supp:
      for plan in (supplier.get('equipmentPlan',[]),supplier.get('quotedEquipmentPlan',[])):
        if not isinstance(plan,list) or len(plan)>40:raise ValueError('Invalid supplier equipment plan')
        for item in plan:
            if not isinstance(item,dict):raise ValueError('Invalid equipment item')
            q=str(item.get('qty','')).strip()
            equipment=str(item.get('type','')).strip()
            if len(equipment)>90:raise ValueError('Equipment type too long')
            if q and (not q.isdigit() or int(q)<1 or int(q)>10000):raise ValueError('Invalid equipment quantity')
    ids={s['id'] for s in supp}
    if len(ids)!=len(supp):raise ValueError('Duplicate supplier ID')
    if any(not isinstance(s,dict) or len(s.get('rows',[]))>200 for s in doc['sections']):raise ValueError('Invalid fee sections')
    for sec in doc['sections']:
        if not isinstance(sec.get('rows'),list):raise ValueError('Invalid fee rows')
        for r in sec['rows']:
            if not isinstance(r,dict) or not isinstance(r.get('bids',{}),dict):raise ValueError('Invalid fee')
            r.setdefault('bids',{})   # 1C92: a fee line without prices yet is a fee with no bids (it stopped the save)
            if any(key not in ids for key in r['bids']):raise ValueError('Unknown supplier in fee')
    if sum(len(s['rows']) for s in doc['sections'])>500:raise ValueError('Too many fee lines')
    # 1C83: fumigation & insurance — quoted by their own suppliers, kept beside the comparison (added to every total);
    # 1C89: and a haulier's lorry (Lorry transport) when the forwarders compared do not carry it
    svc=doc.get('services')
    if svc is not None:
        if not isinstance(svc,list) or len(svc)>20:raise ValueError('Up to 20 lines beside the comparison (lorry transport and other services)')
        for x in svc:
            if not isinstance(x,dict):raise ValueError('Invalid line beside the comparison')
            for k,v in x.items():
                if v is not None and not isinstance(v,(str,int,float,bool)):raise ValueError('Invalid line beside the comparison')
                if isinstance(v,str) and len(v)>(800 if k=='note' else 200):raise ValueError('A line beside the comparison is too long')
    for sec in doc['sections']:
        for r in sec['rows']:
            photos=r.get('images') or []
            if not isinstance(photos,list) or len(photos)>3:raise ValueError('Maximum 3 fee evidence images')
            if any(not isinstance(im,dict) or not isinstance(im.get('data'),str) or not im['data'].startswith('data:image/jpeg;base64,') or len(im['data'])>450000 for im in photos):raise ValueError('Invalid evidence image')
    return doc

def _km(v):
    """1C39: the road / road + sea distance kept with a quotation (meta.distanceKm), or None."""
    try:
        v=float(v)
        return round(v,1) if 0<v<60000 else None
    except (TypeError,ValueError):
        return None

def list_docs():
    """Return lightweight, current-user-aware quotation summaries.

    Full quotation payloads can contain many fee rows / image evidence. Do not
    ship them over the remote database connection merely to draw the library.
    Display names are resolved from the authoritative bm_users table at read
    time; the original audit actor strings in stored documents stay intact.
    """
    summary_sql = """
        SELECT q.id, q.created_at, q.updated_at,
               jsonb_build_object(
                 'quotationNumber', q.p->>'quotationNumber',
                 'formerNumbers', q.p->'formerNumbers',
                 'meta', jsonb_build_object('project', q.p->'meta'->>'project',
                                            'destination', q.p->'meta'->>'destination',
                                            'origin', q.p->'meta'->>'origin',
                                            'customer', q.p->'meta'->>'customer',
                                            'direction', q.p->'meta'->>'direction',
                                            'site', q.p->'meta'->>'site',
                                            'via', q.p->'meta'->'via',
                                            'pickupCompany', q.p->'meta'->>'pickupCompany',
                                            'distanceKm', q.p->'meta'->>'distanceKm',
                                            'routeMode', q.p->'meta'->'route'->>'mode'),
                 'managementDecision', q.p->'managementDecision',
                 'decisionHistory', q.p->'decisionHistory',
                 'finalizedAt', q.p->'finalizedAt',
                 'cooReview', q.p->'cooReview',
                 'reviews', q.p->'reviews',
                 'tripId', q.p->'meta'->>'tripId',
                 'selectedSupplierId', q.p->'selectedSupplierId',
                 'createdBy', q.p->>'createdBy',
                 'createdByUserId', q.p->>'createdByUserId',
                 'updatedBy', q.p->>'updatedBy',
                 'updatedByUserId', q.p->>'updatedByUserId',
                 'suppliersCount', CASE WHEN jsonb_typeof(q.p->'suppliers')='array'
                   THEN jsonb_array_length(q.p->'suppliers') ELSE 0 END,
                 'sectionsCount', CASE WHEN jsonb_typeof(q.p->'sections')='array'
                   THEN jsonb_array_length(q.p->'sections') ELSE 0 END
               )::text AS slim_payload,
               creator.display_name, editor.display_name
          FROM (SELECT id,created_at,updated_at,payload::jsonb AS p
                  FROM quotation_documents) q
          LEFT JOIN bm_users creator
            ON creator.id::text=q.p->>'createdByUserId'
              OR ((q.p->>'createdByUserId') IS NULL AND
                  lower(creator.username)=lower(q.p->>'createdBy'))
          LEFT JOIN bm_users editor
            ON editor.id::text=q.p->>'updatedByUserId'
              OR ((q.p->>'updatedByUserId') IS NULL AND
                  lower(editor.username)=lower(q.p->>'updatedBy'))
         ORDER BY q.updated_at DESC
    """
    # 1C33: the library is read through the compressed snapshot (Supabase egress): when no quotation and no user
    # changed, only a fingerprint is read
    import snapshots
    version_sql=("SELECT md5(coalesce((SELECT string_agg(id || '@' || updated_at || '#' || length(payload), ',' ORDER BY id) FROM quotation_documents),'')"
                 " || coalesce((SELECT string_agg(id::text || '@' || coalesce(updated_at::text,'') || display_name, ',' ORDER BY id) FROM bm_users),''))")
    plain=lambda v:v if v is None or isinstance(v,(str,int,float)) else str(v)
    with _connect() as conn:
        rows=snapshots.cached(conn,'quotation_library_1d14',version_sql,(),lambda c:[[plain(v) for v in r] for r in c.execute(summary_sql).fetchall()])
    # Old documents occasionally lack a Q-number. Backfill only when needed,
    # then read the summaries again, with the same single-statement query.
    if any(not re.fullmatch(r'Q-\d+', str((json.loads(r[3]).get('quotationNumber') or ''))) for r in rows):
        with _connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            _assign_missing_numbers(conn)
            rows=conn.execute(summary_sql).fetchall()
    out=[]
    for doc_id,created,updated,body,creator_name,editor_name in rows:
        d=json.loads(body);meta=d.get('meta') or {}
        # Respect user edits and legacy evidence, never mutate stored actor audit.
        out.append({'hasApprovalHistory':_has_final_history(d),
                    'quotationNumber':d.get('quotationNumber',''),
                    'formerNumbers':d.get('formerNumbers') or [],   # 1C85: J-12 before it was numbered by the month
                    'selectedSupplierId':d.get('selectedSupplierId',''),
                    'id':doc_id,'project':meta.get('project',''),
                    'destination':meta.get('destination',''),
                    'origin':meta.get('origin',''),
                    'customer':meta.get('customer',''),   # 1D14: of an Import the shipper
                    'direction':direction(meta),
                    'site':meta.get('site') or '',   # 1C84: the site apart from the customer
                    'stops':list(dict.fromkeys(p for p in [str(x.get('place') or '').strip() for x in (meta.get('via') if isinstance(meta.get('via'),list) else []) if isinstance(x,dict)]+[str(meta.get('pickupCompany') or '').strip()] if p)),   # 1D55: where its lorry stops, to choose from in the next job
                    'distanceKm':_km(meta.get('distanceKm')),
                    'routeMode':meta.get('routeMode') or '',
                    'status':current_status(d),
                    'cooReviewed':bool((d.get('cooReview') or {}).get('at')) if isinstance(d.get('cooReview'),dict) else False,
                    'cooReviewedBy':(d.get('cooReview') or {}).get('by','') if isinstance(d.get('cooReview'),dict) else '',
                    'reviews':_review_summary(d),
                    'tripId':d.get('tripId') or '',
                    # 1D34: whose job it is, sent back to be changed, since when it stands where it stands, when it was approved
                    'createdById':d.get('createdByUserId') or '','returned':_sent_back(d),
                    'statusAt':str(((d.get('decisionHistory') or [{}])[-1] or {}).get('at') or '') if isinstance((d.get('decisionHistory') or [{}])[-1],dict) else '',
                    'approvedAt':(d.get('finalizedAt') or (d.get('managementDecision') or {}).get('at') or '') if current_status(d)=='Finalized' else '',
                    'suppliers':d.get('suppliersCount',0),
                    'sections':d.get('sectionsCount',0),
                    'createdAt':created,'updatedAt':updated,
                    'createdBy':creator_name or d.get('createdBy') or 'Legacy record (not recorded)',
                    'updatedBy':editor_name or d.get('updatedBy') or 'Legacy record (not recorded)'})
    return out

def get_status(doc_id):
    """Workflow status only (no fee rows / images) — used by permission checks on every save."""
    with _connect() as conn:
        row=conn.execute("SELECT payload::jsonb->'managementDecision', payload::jsonb->>'finalizedAt' FROM quotation_documents WHERE id=?",(doc_id,)).fetchone()
    if row is None:raise KeyError('This job no longer exists — it may have been deleted')
    decision=row[0]
    if isinstance(decision,str):
        try:decision=json.loads(decision)
        except ValueError:decision={}
    return current_status({'managementDecision':decision or {},'finalizedAt':row[1] or ''})


def duplicate_doc(doc_id,actor=None):
    """V163A: copy a quotation on the server (one request instead of download + upload)."""
    with _connect() as conn:
        row=conn.execute('SELECT payload FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
    if row is None:raise KeyError('This job no longer exists — it may have been deleted')
    dup=json.loads(row[0])
    dup['id']=str(uuid.uuid4())
    dup.pop('excelSource',None)
    meta=dup.setdefault('meta',{})
    for key in ('sourceImportKey','enteredProjectText','basedOn','deliveryDate','pickedSupplierId'):   # 1D17: another delivery has its own day · lineRounding stays: same arithmetic as the original
        meta.pop(key,None)
    meta['project']=(meta.get('project') or 'Untitled')+' - Copy'
    for key in REVIEW_FIELDS:dup.pop(key,None)   # 1C36 / 1C65: the copy is not reviewed yet
    for key in ('quotationNumber','finalizedAt','selectedSupplierId','_dbRevision','requestedQuotationNumber','createdAt','createdBy','createdByUserId'):
        dup.pop(key,None)
    dup['status']='Preparing';dup['managementDecision']={'status':'Preparing'};dup['approvals']={};dup['decisionHistory']=[]
    return save_doc(dup,actor=actor)


def get_doc(doc_id,include_source=True):
    with _connect() as conn:
        if include_source:
            row=conn.execute('SELECT payload,updated_at FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        else:
            # The editor never needs the original Excel cells (kept for audit); skip them.
            row=conn.execute("SELECT (payload::jsonb - 'excelSource')::text,updated_at FROM quotation_documents WHERE id=?",(doc_id,)).fetchone()
    if row is None:raise KeyError('This job no longer exists — it may have been deleted')
    if not re.fullmatch(r'Q-\d+', str((json.loads(row[0]).get('quotationNumber') or ''))):
        with _connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            _assign_missing_numbers(conn)
            row=conn.execute('SELECT payload,updated_at FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
    result=json.loads(row[0]);
    result['_dbRevision']=row[1];return result

PRESET_FIELDS = {'uoms': 32, 'fees': 100, 'sections': 100, 'items': 100}   # 1D14: items — a lorry, a barge … as typed in Start a job
PRESET_LIMIT = 30


def _preset_values(doc):
    values = {}
    for index, item in enumerate((doc.get('meta') or {}).get('items') or []):
        values[('items', index)] = item
    for section_index, sec in enumerate(doc.get('sections', [])):
        section_id = sec.get('id')
        if not isinstance(section_id, str):
            section_id = section_index
        values[('sections', section_id)] = sec.get('name')
        for row_index, row in enumerate(sec['rows']):
            row_id = row.get('id')
            key = (row_id,) if isinstance(row_id, str) else (section_id, row_index)
            values[('fees', *key)] = row.get('name')
            for supplier, bid in row.get('bids', {}).items():
                if isinstance(bid, dict):
                    values[('uoms', *key, supplier)] = bid.get('uom')
    return values


def _merge_presets(conn, user_id, previous, doc):
    before = _preset_values(previous)
    changes = {key: [] for key in PRESET_FIELDS}
    for identity, raw in _preset_values(doc).items():
        if raw == before.get(identity) or not isinstance(raw, str):
            continue
        group = identity[0]
        value = ' '.join(raw.splitlines()[0].split()) if raw.strip() else ''
        if (value and len(value) <= PRESET_FIELDS[group]
                and not re.search(r'[\x00-\x1f\x7f]', value)
                and (group != 'uoms' or (value.upper() not in ('UNIT', 'EACH', 'EA')
                                         and not re.fullmatch(r'[\d.,%\s]+', value)))):   # "0.08" is a rate, not a UOM
            changes[group].append(value)
    presets = _read_presets(conn, user_id)
    if not any(changes.values()):
        return presets
    for group, values in changes.items():
        merged = {}
        for value in [*reversed(values), *presets[group]]:
            key = value.casefold()
            if group == 'uoms':
                key = re.sub(r'\s+(?=FT\b|T\b)', '', key.upper()).lower()
            merged.setdefault(key, value)
        presets[group] = list(merged.values())[:PRESET_LIMIT]
    conn.execute("""INSERT INTO bm_quotation_presets(user_id,payload) VALUES(?,?)
                    ON CONFLICT(user_id) DO UPDATE SET payload=excluded.payload""",
                 (user_id, json.dumps(presets, ensure_ascii=False)))
    return presets


def _read_presets(conn, user_id):
    row = conn.execute('SELECT payload FROM bm_quotation_presets WHERE user_id=?', (user_id,)).fetchone()
    stored = json.loads(row[0]) if row else {}
    return {key: stored.get(key) or [] for key in PRESET_FIELDS}


def user_presets(user_id):
    with _connect() as conn:
        return _read_presets(conn, user_id)


REVIEW_FIELDS=('reviews','cooReview','cooReviewed','cooReviewedAt','cooReviewedBy','cooReviewedRole',
               'feeChecks')   # 1C69: the manager's / COO's tick per fee — written only by fee_check()

# 1C69 · fee by fee: the manager and the COO each tick the fees they find right (Analysis page). A tick keeps what the
# fee was when it was ticked (name, and per supplier its rate, QTY, UOM, Ex rate or N/A), so a fee changed afterwards
# shows as "changed since ticked". Ticks are not content: they never move the job's revision (an open editor keeps
# saving without a conflict) and an editor's save can neither add nor remove one (REVIEW_FIELDS).
FEE_CHECK_ROLES={'manager':('manager',),'coo':('coo',)}   # 1C79: each only its own tick — nobody ticks for another (an admin neither)


def may_tick(actor,as_):
    """1C91: the manager's column is ticked by whoever holds the Approve right (managers unless an administrator took it
    away, or anyone given it), the COO's by the COO; an administrator ticks for nobody."""
    role=str((actor or {}).get('role') or '')
    if as_ not in FEE_CHECK_ROLES or role=='admin':return False
    if as_=='manager':
        import access_control
        return access_control.can_approve(actor)
    return role in FEE_CHECK_ROLES[as_]


def _fee_snap(row,suppliers):
    bids=row.get('bids') if isinstance(row.get('bids'),dict) else {}
    out={}
    for sp in suppliers or []:
        sid=str((sp or {}).get('id') or '')[:40]
        if not sid:continue
        b=bids.get(sid) if isinstance(bids.get(sid),dict) else {}
        if b.get('notApplicable'):
            out[sid]={'na':True,'in':str(b.get('includedIn') or '')[:80]}
        else:
            val=lambda k,d='':str(b.get(k) if b.get(k) not in (None,'') else d).strip()[:40]
            out[sid]={'r':val('rate'),'q':val('qty'),'u':val('uom').upper(),'x':val('fx','1')}
    return {'n':str(row.get('name') or '').split('\n')[0].strip()[:200],'s':out}


def fee_check(doc_id,row_id,as_,on,actor=None):
    """Tick (on) or untick one fee as the manager or the COO. Returns {'feeChecks': …} — every tick of the job."""
    if as_ not in FEE_CHECK_ROLES:raise ValueError('Unknown check')
    if not may_tick(actor,as_):raise PermissionError('Only the %s can tick this' % ('approver' if as_=='manager' else 'COO'))
    role=str((actor or {}).get('role') or '')   # written with the tick: who ticked, in which role
    row_id=str(row_id or '')[:80]
    now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    with _connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        got=conn.execute('SELECT payload FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        if got is None:raise KeyError('This job no longer exists — it may have been deleted')
        doc=json.loads(got[0])
        rows=[r for sec in doc.get('sections') or [] for r in (sec.get('rows') or []) if isinstance(r,dict)]
        row=next((r for r in rows if str(r.get('id') or '')==row_id),None)
        if row is None:raise ValueError('This fee is not saved in the job yet — save the job, then tick it')
        ids={str(r.get('id') or '') for r in rows}
        checks={k:v for k,v in (doc.get('feeChecks') or {}).items() if k in ids and isinstance(v,dict)} if isinstance(doc.get('feeChecks'),dict) else {}
        entry=dict(checks.get(row_id) or {})
        if on:
            entry[as_]={'by':audit_actor.actor_name(actor),'byId':(actor or {}).get('id'),'role':role,'at':now,'snap':_fee_snap(row,doc.get('suppliers') or [])}
        else:
            entry.pop(as_,None)
        if entry:checks[row_id]=entry
        else:checks.pop(row_id,None)
        doc['feeChecks']=checks
        conn.execute('UPDATE quotation_documents SET payload=? WHERE id=?',(json.dumps(doc,ensure_ascii=False,separators=(',',':')),doc_id))
        audit_actor.log_event(conn,'quotation',doc_id,'FEE_CHECK',actor,
                              detail={'quotationNumber':doc.get('quotationNumber'),'fee':str(row.get('name') or '').split('\n')[0][:120],'as':as_,'on':bool(on)})
    return {'feeChecks':checks,'row':row_id}


def save_doc(doc,actor=None):
    validate(doc)
    doc_id=str(doc.get('id') or uuid.uuid4())
    try:uuid.UUID(doc_id)
    except ValueError:raise ValueError('Invalid quotation ID')
    doc['id']=doc_id
    actor_name=audit_actor.actor_name(actor)
    now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')
    with _connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        previous=conn.execute('SELECT updated_at,payload FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        if previous:
            old=json.loads(previous[1])
            if 'excelSource' not in doc and 'excelSource' in old:
                doc['excelSource']=old['excelSource']   # editor copy is loaded without it
            if doc.get('_dbRevision')!=previous[0]:
                raise QuotationConflict('Quotation changed in another session. Reopen the latest version.')
            if current_status(old)=='Finalized':
                raise QuotationConflict('This job is approved and locked. Duplicate it for a new revision.')
            doc['quotationNumber']=_apply_requested_number(conn,doc,doc_id,old.get('quotationNumber') or _next_quotation_number(conn))
            doc['createdBy']=old.get('createdBy') or 'Legacy record (not recorded)'
            doc['createdByUserId']=old.get('createdByUserId')
            doc['createdAt']=old.get('createdAt') or None
            doc['managementDecision']=old.get('managementDecision') or {'status':'Preparing'}
            if (old.get('managementDecision') or {}).get('status') not in STATUSES:doc['managementDecision']={'status':'Preparing'}
            doc['decisionHistory']=old.get('decisionHistory',[])
            doc['selectedSupplierId']=old.get('selectedSupplierId','')
            doc['finalizedAt']=old.get('finalizedAt','')
            # 1C65: reviews are written only by the Review action — an editor's copy can neither add nor drop one
            for key in REVIEW_FIELDS:
                doc.pop(key,None)
                if key in old:doc[key]=old[key]
        else:
            # 1C99: deleted by someone while this copy was open — the autosave used to bring it back without a word
            gone=conn.execute("SELECT action,actor_name,detail_json FROM bm_change_audit WHERE entity_type='quotation' AND entity_id=? ORDER BY id DESC LIMIT 1",(doc_id,)).fetchone() if doc.get('_dbRevision') else None
            if gone and gone[0]=='DELETE':
                import job_numbers
                number=job_numbers.display((json.loads(gone[2] or '{}') or {}).get('quotationNumber') or doc.get('quotationNumber') or '')
                raise QuotationConflict('Job %s was deleted by %s meanwhile.'%(number,gone[1] or 'someone'))
            doc['quotationNumber']=_apply_requested_number(conn,doc,doc_id,'') or _next_quotation_number(conn)
            doc['createdBy']=actor_name
            doc['createdByUserId']=(actor or {}).get('id')
            doc['createdAt']=now
            doc['managementDecision']={'status':'Preparing'}
            doc['decisionHistory']=[]
            doc['selectedSupplierId']=''
            doc['finalizedAt']=''
            for key in REVIEW_FIELDS:doc.pop(key,None)   # 1C65: a new (or duplicated) quotation is not reviewed yet
        doc['updatedBy']=actor_name
        doc['updatedByUserId']=(actor or {}).get('id')
        doc['updatedAt']=now
        doc['status']=current_status(doc)
        # Legacy signature images are not used in the new process, and incoming editors
        # cannot inject an old approval decision through the JSON payload.
        doc.pop('approvals',None)
        doc.pop('requestedQuotationNumber',None)
        payload=json.dumps(doc,ensure_ascii=False,separators=(',',':'))
        if previous:
            audit_actor.log_event(conn,'quotation',doc_id,'EDIT',actor,before=old,after=doc,
                                  detail={'quotationNumber':doc['quotationNumber']},coalesce_minutes=10)   # 1C43: one event per editing burst
            conn.execute('UPDATE quotation_documents SET payload=?,updated_at=? WHERE id=?',(payload,now,doc_id))
        else:
            audit_actor.log_event(conn,'quotation',doc_id,'CREATE',actor,after=doc,
                                  detail={'quotationNumber':doc['quotationNumber']})
            conn.execute('INSERT INTO quotation_documents (id,payload,created_at,updated_at) VALUES (?,?,?,?)',(doc_id,payload,now,now))
        user_id = (actor or {}).get('id')
        presets = _merge_presets(conn, user_id, old if previous else {}, doc) if user_id else None
    return {'id':doc_id,'quotationNumber':doc['quotationNumber'],'saved':True,'updatedAt':now,'status':current_status(doc),'presets':presets}

def is_mine(doc,actor):
    """1D48: did this account create the job (an old job says only the name)"""
    who=(doc or {}).get('createdByUserId')
    if who not in (None,''):return str(who)==str((actor or {}).get('id'))
    name=str((doc or {}).get('createdBy') or '').strip().lower()
    return bool(name) and not name.startswith('legacy') and name==str((actor or {}).get('username') or '').strip().lower()

def why_not_delete(doc,actor):
    """'' when this account may delete the job, else why not. Asked (1D48): each person only the jobs he created himself; an administrator any"""
    if (actor or {}).get('role')=='admin':return ''
    if not is_mine(doc,actor):
        by=str((doc or {}).get('createdBy') or '').strip()
        return 'Only the person who created this job can delete it'+(': '+by if by and not by.lower().startswith('legacy') else '. Ask an administrator')
    if current_status(doc)=='Finalized' and (actor or {}).get('role') not in ('manager','coo'):return 'This job is approved and locked. Ask an administrator to delete it'
    return ''

def delete_doc(doc_id,actor=None):
    """Explicit permanent deletion requested by operator; applies to finalized too.

    The display number becomes available again. Cannot guarantee uniqueness of old
    externally printed documents; UUID remains primary key within live database.
    """
    with _connect() as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=conn.execute('SELECT payload FROM quotation_documents WHERE id=?',(doc_id,)).fetchone()
        if not row:raise KeyError('This job no longer exists — it may have been deleted')
        # V100A: never orphan invoice verifications or approved Journey ACTUAL lines.
        verification_table=conn.execute("SELECT to_regclass('bm_invoice_verifications')").fetchone()[0]
        if verification_table and conn.execute('SELECT 1 FROM bm_invoice_verifications WHERE quote_id=? LIMIT 1',(doc_id,)).fetchone():
            raise QuotationConflict('An invoice check in AI Verification belongs to this job, so it cannot be deleted. Delete that invoice check first.')
        # 1C65: a work order made from it keeps pointing at it — cancel or delete the work order first
        wo_table=conn.execute("SELECT to_regclass('bm_work_orders')").fetchone()[0]
        if wo_table:
            for (wo_payload,) in conn.execute("SELECT payload FROM bm_work_orders WHERE status<>'Cancelled' AND payload LIKE ?",('%'+doc_id+'%',)).fetchall():
                try:wo=json.loads(wo_payload)
                except ValueError:continue
                if ((wo.get('source') or {}).get('id')==doc_id) and wo.get('status')!='Cancelled':
                    raise QuotationConflict('Work order %s was made from this job. Cancel or delete the work order first.'%(wo.get('woNo') or ''))
        number=json.loads(row[0]).get('quotationNumber','')
        audit_actor.log_event(conn,'quotation',doc_id,'DELETE',actor,before=json.loads(row[0]),
                              detail={'quotationNumber':number})
        import job_budget   # 1D13: budget other jobs moved here goes back to them
        returned=job_budget.give_back(conn,doc_id,job_budget._label(number,(json.loads(row[0]).get('meta') or {}).get('project')),actor)
        conn.execute('DELETE FROM quotation_documents WHERE id=?',(doc_id,))
    return {'deleted':True,'id':doc_id,'quotationNumberReleased':number,'budgetReturned':returned}
