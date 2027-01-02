#!/usr/bin/env python3
"""BoilerMech local server with logistics AI and optional live web evidence search.

Folders: backend/ = the Python modules, web/ = the pages (the only folder served to the browser), data/ = data files."""
import hashlib
import hmac
import zipfile
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0,str(_P(__file__).resolve().parent/'backend'))
import json, db_backend as db, re, os
from datetime import datetime, timezone
import time, threading, io
import hosted_transfer
_EXCEL_JS_LOCK=threading.Lock()   # 1C42: one build of the Excel register file at a time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, unquote, quote as url_quote, urljoin
import pymupdf as fitz
from assistant_engine import answer, QUERY_ENGINE_VERSION
from invoice_api import scan_pdf, scan_text, validate_and_import
import quotation_portal as quotes
import quotation_board as quotation_board
import job_numbers   # 1C75: J-<n> on screen, Q-<n> in the database
import invoice_verification as verification
import quotation_price_history as quotation_price_history
import outlook_classic
import quotation_excel_export
import access_control as access
import email_delivery
import supabase_auth
import workflow_notify
import invoice_pdf_library as pdf_library
from p1_controls import reconcile, audit_changes, history_view, same_fee, FEE_DERIVED
import audit_actor
from web_answer_synthesis import answer_public_web

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
DB = ROOT / 'postgresql_connection'
# 1C59: a new version comes as program files only (the company data stays in the old folder). Unzipped into a new,
# empty folder there is no data folder: say so plainly instead of a long error.
if os.environ.get('BM_HOSTED')!='1' and not (ROOT/'data'/'Audited_Fee_Data.json').is_file():
    print('\n[Startup] The data folder is missing: '+str(ROOT/'data'))
    print('[Startup] Unzip the new version INTO your existing BoilerMech folder (choose "Replace the files"), so that the')
    print('[Startup] program files are updated and the data folder you already have is kept. Then start again.\n')
    raise SystemExit(3)
PROJECT_MAP = json.loads((ROOT/'data'/'project_number_mapping.json').read_text(encoding='utf-8'))
INVOICE_MAP = json.loads((ROOT/'data'/'invoice_number_mapping.json').read_text(encoding='utf-8'))
import invoice_ref_fixes
MAX_PDF = 25 * 1024 * 1024
MAX_STATE = 8 * 1024 * 1024
def migrate_project_state(state):
    if not isinstance(state,dict): return state
    for record in (state.get('overrides') or {}).values():
        if not isinstance(record,dict):continue
        old=record.get('shipment')
        if old in PROJECT_MAP:
            record['legacyShipment']=record.get('legacyShipment') or old
            record['projectNo']='MP0815' if old.startswith('Q-') else PROJECT_MAP[old]
            record['shipment']=PROJECT_MAP[old]
            if old in INVOICE_MAP and record.get('basis')=='ACTUAL':
                current=str(record.get('invoiceRef') or '').strip()
                official=INVOICE_MAP[old]
                if current and current!=official:
                    record['originalInvoiceRef']=record.get('originalInvoiceRef') or current
                    record['invoiceRef']=official
                    record['invoiceNumberReview']='EXCEL_VS_PREVIOUS_SOURCE_MISMATCH'
        elif record.get('projectNo') and not record.get('shipment'):
            record['shipment']=record['projectNo']
    invoice_ref_fixes.apply_state(state)  # V1C22: invoice numbers checked against the printed supplier PDF
    return state

def _baseline_needed():
    """1C46 · A cloud server does not download the audited fee ledger (≈ 0.5 MB) at every start: only when the bucket
    holds a version whose fingerprint has not been recorded as imported yet. On a PC the file is always read."""
    try:
        import cloud_store
        if not (cloud_store.enabled() and cloud_store.hosted()):
            return True
        sha=cloud_store.bucket_sha('data/Audited_Fee_Data.json',ROOT)
        if not sha:return True
        with db.connect(DB, timeout=15) as c:
            c.execute('CREATE TABLE IF NOT EXISTS bm_migrations (id TEXT PRIMARY KEY, done_at TEXT NOT NULL, detail TEXT)')
            seen=c.execute('SELECT 1 FROM bm_migrations WHERE id=?',('baseline-file:'+sha[:24],)).fetchone()
            c.commit()
        if seen:return False
        cloud_store.ensure_data(ROOT/'data'/'Audited_Fee_Data.json',ROOT)
    except Exception as exc:  # noqa: BLE001 — read the file as before
        print('Ledger check deferred:',type(exc).__name__,str(exc)[:120],flush=True)
    return True

def init_db():
    read_ledger=_baseline_needed()
    ledger_sha=''
    with db.connect(DB, timeout=15) as conn:
        # V1C: start-up never waits forever on a lock held by another window (an old server still running)
        try:conn.execute("SET LOCAL lock_timeout = '10s'")
        except Exception:pass
        conn.execute('CREATE TABLE IF NOT EXISTS app_state (id INTEGER PRIMARY KEY CHECK (id=1), payload TEXT NOT NULL, saved_at TEXT NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS state_backups (id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL, saved_at TEXT NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS baseline_fees (id INTEGER PRIMARY KEY, shipment TEXT, supplier TEXT, stage TEXT, code TEXT, basis TEXT, invoice_ref TEXT, invoice_date TEXT, net_rm REAL, sst_rm REAL, gross_rm REAL, payload TEXT NOT NULL)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_fees_shipment ON baseline_fees(shipment)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_fees_stage ON baseline_fees(stage,code)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_fees_basis ON baseline_fees(basis)')
        # Refresh only the 511 immutable source records from the latest project-number source data.
        # User edits/imports live in app_state and are never overwritten here.
        ledger_raw=(ROOT/'data'/'Audited_Fee_Data.json').read_bytes() if read_ledger else b'[]'
        ledger_rows=json.loads(ledger_raw.decode('utf-8')) if read_ledger else []
        ledger_sha=hashlib.sha256(ledger_raw).hexdigest() if ledger_rows else ''   # an empty placeholder is never recorded
        base=[r for r in ledger_rows if str(r.get('basis') or '').upper()!='QUOTED'] if read_ledger else None  # V1C: actual fees only
        # V1C: the audited ledger is written only when this release's copy differs from what the database already
        # holds (one small lookup instead of rewriting every row over the internet at each start)
        conn.execute('CREATE TABLE IF NOT EXISTS bm_migrations (id TEXT PRIMARY KEY, done_at TEXT NOT NULL, detail TEXT)')
        import road_km as _road_km
        _road_km.ensure_table(conn)   # V1C22: road kilometres per origin → destination pair
        if base is not None:
            stamp='baseline:'+hashlib.sha256(json.dumps(base,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()[:24]
            if conn.execute('SELECT 1 FROM bm_migrations WHERE id=?',(stamp,)).fetchone():
                base=None
        if ledger_sha and base is None:   # 1C46: this file version is already in the database
            conn.execute('INSERT INTO bm_migrations(id,done_at,detail) VALUES (?,?,?) ON CONFLICT(id) DO NOTHING',
                         ('baseline-file:'+ledger_sha[:24],datetime.now(timezone.utc).isoformat(),'audited fee ledger file'))
        conn.commit()
    if base is not None:
      with db.connect(DB, timeout=15) as conn:
        try:conn.execute("SET LOCAL lock_timeout = '10s'")
        except Exception:pass
        conn.executemany('INSERT INTO baseline_fees(id,shipment,supplier,stage,code,basis,invoice_ref,invoice_date,net_rm,sst_rm,gross_rm,payload) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET shipment=excluded.shipment,supplier=excluded.supplier,stage=excluded.stage,code=excluded.code,basis=excluded.basis,invoice_ref=excluded.invoice_ref,invoice_date=excluded.invoice_date,net_rm=excluded.net_rm,sst_rm=excluded.sst_rm,gross_rm=excluded.gross_rm,payload=excluded.payload',[
            (r['id'],r.get('shipment'),r.get('supplier'),r.get('stage'),r.get('code'),r.get('basis'),r.get('invoiceRef'),r.get('invoiceDate'),r.get('netRM'),r.get('sstRM'),r.get('grossRM'),json.dumps(r,ensure_ascii=False)) for r in base
        ])
        conn.execute('INSERT INTO bm_migrations(id,done_at,detail) VALUES (?,?,?) ON CONFLICT(id) DO NOTHING',(stamp,datetime.now(timezone.utc).isoformat(),f'{len(base)} audited fee rows'))
        if ledger_sha:
            conn.execute('INSERT INTO bm_migrations(id,done_at,detail) VALUES (?,?,?) ON CONFLICT(id) DO NOTHING',
                         ('baseline-file:'+ledger_sha[:24],datetime.now(timezone.utc).isoformat(),'audited fee ledger file'))
        conn.commit()
    # V1C: quotation rows leave the Journey data once (an exact copy is kept in bm_removed_quote_fees)
    import actual_only
    try:
        done=actual_only.run(DB)
        if not done.get('already'):print('Journey now holds actual fees only - quotation rows moved to bm_removed_quote_fees:',done,flush=True)
    except Exception as exc:
        print('Actual-only clean-up deferred:',type(exc).__name__,str(exc)[:160],flush=True)
    land.ensure_numbers(ROOT)   # 1D18: the two tables of the lorry Excel import number a new row by themselves

_EXCEL_LAND={'at':0.0,'rows':[],'loaded':False,'busy':False}
_EXCEL_LAND_LOCK=threading.Lock()

def _load_excel_land():
    import unified_excel as unified_history
    # the whole register and its classifications in two queries (not page by page)
    return [unified_history.to_fee(r) for r in land.records_for_assistant(ROOT)]

def _refresh_excel_land():
    """Read the register again; on an error the rows already in memory are kept."""
    try:
        rows=_load_excel_land()
        _EXCEL_LAND.update(at=time.time(),rows=rows,loaded=True)
    except Exception as exc:
        print('Excel land history unavailable:',type(exc).__name__,flush=True)
    finally:
        _EXCEL_LAND['busy']=False

def _excel_land_rows(max_age=600):
    """V1C·20: the Excel land-transport register as history rows.
    1C23: kept in memory and read again in the background when older than 10 minutes (a History click never
    waits for that), read at start-up, and read again right after an Excel import or a classification change."""
    if _EXCEL_LAND['loaded']:
        if time.time()-_EXCEL_LAND['at']>=max_age:excel_land_changed()
        return _EXCEL_LAND['rows']
    with _EXCEL_LAND_LOCK:                    # the very first read: one request reads, the others wait for it
        if not _EXCEL_LAND['loaded']:
            _EXCEL_LAND['busy']=True
            _refresh_excel_land()
    return _EXCEL_LAND['rows']

def excel_land_changed():
    """Read the register again in the background (one reader at a time)."""
    with _EXCEL_LAND_LOCK:
        if _EXCEL_LAND['busy']:return
        _EXCEL_LAND['busy']=True
    threading.Thread(target=_refresh_excel_land,name='bm-excel-land',daemon=True).start()

def load_baseline_fees():
    # 1C33: through the compressed snapshot — every invoice scan read the whole audited fee ledger (Supabase egress)
    import snapshots
    with db.connect(DB,timeout=15) as conn:
        texts=snapshots.cached(conn,'baseline_fees',
            "SELECT md5(coalesce(string_agg(md5(payload),'' ORDER BY id),'')) || ':' || count(*) FROM baseline_fees",(),
            lambda c:[x[0] for x in c.execute('SELECT payload FROM baseline_fees ORDER BY id').fetchall()])
    return [json.loads(x) for x in texts]

def get_state():
    with db.connect(DB, timeout=15) as conn:
        row = __import__('snapshots').app_state_row(conn)
    return migrate_project_state(json.loads(row[0])) if row else {'version':2,'overrides':{},'archived':{},'history':[]}

def mail_samples(to,user,base):
    import email_templates,secrets
    name=str(user.get('displayName') or user.get('username') or to.split('@')[0])
    link=((os.environ.get('BM_PUBLIC_URL') or email_delivery.settings().get('BM_PUBLIC_URL') or base or '').rstrip('/'))+'/index.html'
    out=[]
    def go(label,fn):
        try:fn();out.append({'mail':label,'status':'sent'})
        except Exception as exc:out.append({'mail':label,'status':'failed','error':str(exc)[:200]})
    go('Approval step (action needed)',lambda:email_delivery.send_notice(to,'Action needed · Invoice review SAMPLE-0001 — waiting for your check',
        'Hello '+name+',\n\nInvoice review SAMPLE-0001 is waiting for your check.\n\nOpen BoilerMech: '+link,
        email_templates.notice(name,'Invoice review SAMPLE-0001 — waiting for your check','Invoice review: SAMPLE-0001\nStep: Manager Review\nBy: '+name,link),kind='sample · approval'))
    go('Sign-in help number (Forgot password)',lambda:email_delivery.send_code(to,''.join(secrets.choice('0123456789') for _ in range(8)),'reset',name=name,base=base))
    go('Registration number',lambda:email_delivery.send_code(to,''.join(secrets.choice('0123456789') for _ in range(8)),'registration',name=name,base=base))
    go('Account approved',lambda:email_delivery.send_notice(to,'Your BoilerMech account is active','Hello '+name+', your administrator approved your registration.',
        email_templates.account_decision(name,True,role='User',link=link),kind='sample · account'))
    # 1C23: the confirmation the person who pressed the button gets, and the account e-mails
    go('Approval step (your confirmation)',lambda:email_delivery.send_notice(to,'BoilerMech · Quotation SAMPLE-Q1 — sent to the manager',
        'Hello '+name+',\n\nYou sent it to the manager. You will get an e-mail when the manager has reviewed it.\n\nOpen BoilerMech: '+link,
        email_templates.notice(name,'Quotation SAMPLE-Q1 — sent to the manager','Quotation: SAMPLE-Q1\nStep: Manager Review\nBy: '+name,link,
                               todo='You sent it to the manager. You will get an e-mail when the manager has reviewed it.'),kind='sample · approval'))
    for title,intro,rows in (('registration received — waiting for approval','your e-mail address is confirmed and your registration was sent to the administrator.',(('Status','Waiting for administrator approval'),)),
                             ('your account is ready','your BoilerMech account is ready. Sign in with your e-mail address and the password you just chose.',(('Role','User'),)),
                             ('your password was changed','the password of your BoilerMech account was just changed.',(('Account',to),)),
                             ('sign-in blocked for 10 minutes','someone typed a wrong password for your BoilerMech account too many times.',(('Account',to),)),
                             ('your account was changed','an administrator changed your BoilerMech account.',(('Role','User → Manager'),))):
        go(title[0].upper()+title[1:],lambda t=title,i=intro,r=rows:email_delivery.send_notice(to,'BoilerMech · '+t,'Hello '+name+',\n\n'+i,
           email_templates.account(t,name,i,r,link,'Open BoilerMech'),kind='sample · account'))
    return out

def known_projects():
    """Project numbers already in Journey / imports / Excel rows (for the stamp reader).
    1C33: the short list itself is kept as a snapshot keyed by the fingerprints of the three sources, so a scan reads a
    few bytes instead of the whole ledger and Excel register when nothing changed."""
    import snapshots
    try:
        with db.connect(DB,timeout=15) as conn:
            return snapshots.cached(conn,'known_projects',
                "SELECT md5(coalesce((SELECT string_agg(md5(payload),'' ORDER BY id) FROM baseline_fees),'')"
                " || coalesce((SELECT md5(payload) FROM app_state WHERE id=1),'')"
                " || coalesce((SELECT string_agg(md5(payload),'' ORDER BY id) FROM land_records WHERE active=1),''))",(),
                lambda c:_known_projects_now())
    except Exception:
        return _known_projects_now()

def _known_projects_now():
    seen=[]
    try:
        for r in unified_journey_records():
            for k in ('projectNo','shipment'):
                v=re.sub(r'\s+','',str(r.get(k) or '').upper())
                if v and re.match(r'^[A-Z]{1,3}\d{3,5}[A-Z]?(?:[&/][A-Z]{0,3}\d{3,5}[A-Z]?)*$',v) and v not in seen:
                    seen.append(v)
    except Exception:
        pass
    return seen
def known_suppliers():
    """1C54: the supplier codes already used in Journey (CLS, CNC …) — a scanned invoice gets the same code as the
    ledger, so one supplier is not split under two names in Insights and the lists. Kept as a snapshot like
    known_projects() (a few bytes when nothing changed)."""
    import snapshots
    def now(_c=None):
        seen=[]
        try:
            for r in unified_journey_records():
                v=re.sub(r'\s+',' ',str(r.get('supplier') or '').strip().upper())
                if v and len(v)<=40 and v not in seen:seen.append(v)
        except Exception:
            pass
        return seen
    try:
        with db.connect(DB,timeout=15) as conn:
            return snapshots.cached(conn,'known_suppliers',
                "SELECT md5(coalesce((SELECT string_agg(md5(payload),'' ORDER BY id) FROM baseline_fees),'')"
                " || coalesce((SELECT md5(payload) FROM app_state WHERE id=1),'')"
                " || coalesce((SELECT string_agg(md5(payload),'' ORDER BY id) FROM land_records WHERE active=1),''))",(),now)
    except Exception:
        return now()
def _keep_scan(scan_result,looks,blob,name):
    """The PDF a scan came from, kept for the review (1D81: several invoices, or a big file: each invoice's own pages)."""
    import invoice_pages
    invoice_pages.finish(scan_result,looks,blob,name,lambda n,b:pdf_library.stage_scan(ROOT,n,b))


def remember_scan(scan_result,blob):
    """V1C·21: apply what earlier confirmed invoices taught (stamp handwriting, fee names, project keys)."""
    if not os.environ.get('BM_KEEP_TABLE_LINES'):
        for d in scan_result.get('invoices') or []:
            d.pop('tableLines',None);d.pop('tablePages',None)
    try:
        import invoice_memory
        pages=sorted({p for d in scan_result.get('invoices') or [] for p in (d.get('pages') or []) if isinstance(p,int)})
        pictures=invoice_memory.page_pictures(blob,pages) if pages and len(pages)<=60 else None
        invoice_memory.apply(scan_result,pictures,known_projects())
    except Exception as exc:
        scan_result.setdefault('notice','')
        import traceback
        where=traceback.extract_tb(exc.__traceback__)[-1]
        scan_result['memoryWarning']='Learned corrections not applied: %s: %s (%s:%s)'%(type(exc).__name__,str(exc)[:120],Path(where.filename).name,where.lineno)
    try:
        # 1C28: quantity × unit price must give the line amount (OCR slips such as "1.0L0UNIT" or the exchange rate read as the quantity)
        import invoice_qty_price
        invoice_qty_price.fix(scan_result)
    except Exception:
        pass
    try:
        # 1C31: invoices whose OCR lines still do not add up get a second reading by Claude (only with a Claude key;
        # used only when its lines add up to a sub-total printed on the page; BM_AI_OCR_CHECK=0 turns it off)
        import ai_ocr_check,scan_progress
        ai_ocr_check.check(scan_result,blob,lambda stage:scan_progress.tell(stage))
    except Exception:
        pass
    try:
        # 1C86: a lorry trip with no project printed takes the project of its own delivery order in the same PDF
        import load2go_rows
        load2go_rows.link_projects(scan_result)
    except Exception:
        pass
    try:
        # 1C86: a trip already in the Excel land register is marked and not imported again
        import trip_history, land_analysis as _land_h
        if any(f.get('tripDetails') for d in scan_result.get('invoices') or [] for f in d.get('fees') or []):
            scan_result['historyChecked']=trip_history.mark_scan(scan_result,_land_h.records_for_assistant(ROOT))
    except Exception as error:
        scan_result.setdefault('warnings',[]).append('The history check could not run (%s): check the Excel land register by hand before importing.'%type(error).__name__)
    scan_result.pop('_pageTexts',None)
    try:
        import service_classifier
        from invoice_scanner import SERVICE
        service_classifier.fill(scan_result,SERVICE)
    except Exception as exc:
        scan_result['classifierWarning']='Automatic service codes not applied: '+type(exc).__name__
    try:
        # 1C53: key fields read across the whole upload (container type, route, terms, project by shared containers),
        # then the service codes with the whole invoice in view (export / import, destination part, words as scanned)
        import scan_keywords,fee_codes
        from invoice_scanner import SERVICE
        scan_keywords.apply(scan_result,known_suppliers())
        fee_codes.refine(scan_result,SERVICE)
        import journey_suggest                       # 1D29: the same suggestions as for an invoice of a job, with the fees filed before in view
        journey_suggest.apply_scan(scan_result,_filed_fees())
    except Exception as exc:
        scan_result['classifierWarning']='Whole-invoice checks not applied: '+type(exc).__name__
    for d in scan_result.get('invoices') or []:
        d.pop('_ctx',None)
def _filed_fees():
    """The fees in Journey now, as they were filed (without the Excel lorry rows), for the suggestions of a scan."""
    try:
        state=get_state();over,gone=state.get('overrides') or {},state.get('archived') or {}
        return [x for x in [r for r in load_baseline_fees() if str(r.get('id')) not in over]+list(over.values())
                if isinstance(x,dict) and str(x.get('id')) not in gone and str(x.get('basis') or '').upper()!='QUOTED']
    except Exception:   # noqa: BLE001 — a scan is never lost over a suggestion
        return []

def unified_journey_records(unavailable=None):
    """Same fee scope as Journey / Insights / Ask AI: audited ledger + user overrides /
    imports + Excel land-transport rows. Archived rows are kept with _archived=True."""
    baseline=load_baseline_fees()
    user_state=get_state()
    overrides=user_state.get('overrides',{}) or {}
    archived=user_state.get('archived',{}) or {}
    full=[];baseids=set()
    for row in baseline:
        key=str(row.get('id'));baseids.add(key)
        current=overrides.get(key,row)
        if not isinstance(current,dict):current=row
        item=dict(current);item['_archived']=key in archived;full.append(item)
    for key,item in overrides.items():
        if key not in baseids and isinstance(item,dict):
            entry=dict(item);entry['_archived']=key in archived;full.append(entry)
    full=[r for r in full if str(r.get('basis') or '').upper()!='QUOTED']  # V1C: actual fees only
    import land_analysis as _land_u
    import unified_excel as _unified_u
    try:
        full.extend(_unified_u.to_fee(row) for row in _land_u.records_for_assistant(ROOT))
    except (db.OperationalError, db.IntegrityError, ValueError, TypeError, KeyError) as error:
        if unavailable is None:raise
        import logging
        logging.warning('Excel history unavailable: %s', type(error).__name__)
        unavailable.append('Excel land records')
    except Exception as error:
        if unavailable is None or getattr(error,'sqlstate',None)!='42P01':raise
        unavailable.append('Excel land records')
    full=[r for r in full if str(r.get('basis') or '').upper()!='QUOTED']
    import trip_history
    trip_history.count_once(full)   # 1C86: a trip in the Excel register and on an invoice is counted once
    return full

_COST_HISTORY_CACHE={'at':0.0,'entries':None}
def cost_history_entries(unavailable=None):
    """All history sources flattened once and reused for 20 seconds (read-only)."""
    import time as _time
    import cost_history
    now=_time.monotonic()
    if _COST_HISTORY_CACHE['entries'] is not None and now-_COST_HISTORY_CACHE['at']<20:
        return _COST_HISTORY_CACHE['entries']
    # 1C23: after 20 s one small query tells whether anything changed — the full sources (several MB from the
    # database) are read again only then, so price hints stay quick while typing
    sig=_cost_history_signature()
    if sig and _COST_HISTORY_CACHE['entries'] is not None and sig==_COST_HISTORY_CACHE.get('sig'):
        _COST_HISTORY_CACHE['at']=now
        return _COST_HISTORY_CACHE['entries']
    # 1C35: the finished price-history list is kept as a compressed snapshot keyed by a fingerprint of every source, so a
    # new server process does not download every quotation, review and fee again (Supabase egress)
    import snapshots
    missing=[]
    def build(conn):
        quotations=[];reviews=[]
        try:import payload_cache;quotations=[json.loads(t) for t in payload_cache.payloads(conn,'quotation_documents')]
        except Exception:conn.rollback()
        try:import payload_cache;reviews=[json.loads(t) for t in payload_cache.payloads(conn,'bm_invoice_verifications')]
        except Exception:conn.rollback()
        got=cost_history.normalise_sources(unified_journey_records(missing),quotations,reviews,records=_quote_data_records(conn))
        if missing:raise RuntimeError('a history source could not be read')   # never keep an incomplete list
        return got
    try:
        with db.connect(DB,timeout=15) as conn:
            entries=snapshots.cached(conn,'cost_history_entries',_COST_HISTORY_VERSION,(),build)
    except Exception:
        missing.clear()
        with db.connect(DB,timeout=15) as conn:
            quotations=[];reviews=[]
            try:import payload_cache;quotations=[json.loads(t) for t in payload_cache.payloads(conn,'quotation_documents')]
            except Exception:conn.rollback()
            try:import payload_cache;reviews=[json.loads(t) for t in payload_cache.payloads(conn,'bm_invoice_verifications')]
            except Exception:conn.rollback()
            records=_quote_data_records(conn)
        entries=cost_history.normalise_sources(unified_journey_records(unavailable),quotations,reviews,records=records)
        if unavailable:return entries
    _COST_HISTORY_CACHE.update(at=now,entries=entries,sig=sig)
    return entries

def _quote_data_records(conn):
    """1D45: the quotations kept in Quote Data, for the price history of a fee ([] before there is one)"""
    try:return [{**json.loads(r[1]),'id':r[0]} for r in conn.execute('SELECT id,payload FROM bm_quote_records').fetchall()]
    except Exception:conn.rollback();return []

_COST_HISTORY_VERSION=("SELECT md5(coalesce((SELECT string_agg(id || '@' || updated_at || '#' || length(payload), ',' ORDER BY id) FROM quotation_documents),'')"
    " || coalesce((SELECT string_agg(id || '@' || updated_at || '#' || length(payload), ',' ORDER BY id) FROM bm_invoice_verifications),'')"
    " || coalesce((SELECT string_agg(id || '@' || updated_at || '#' || length(payload), ',' ORDER BY id) FROM bm_quote_records),'')"
    " || coalesce((SELECT md5(payload) FROM app_state WHERE id=1),'')"
    " || coalesce((SELECT string_agg(md5(payload),'' ORDER BY id) FROM baseline_fees),'')"
    " || coalesce((SELECT string_agg(md5(payload),'' ORDER BY id) FROM land_records WHERE active=1),'')"
    " || coalesce((SELECT string_agg(sheet || '/' || row_key || '/' || coalesce(service_code,''), ',' ORDER BY sheet, row_key) FROM land_service_classifications),''))")

def _cost_history_signature():
    """Counts and last-change times of every history source, or '' when they cannot be read."""
    parts=[]
    try:
        with db.connect(DB,timeout=15) as conn:
            for sql in ("SELECT COUNT(*), MAX(updated_at) FROM quotation_documents",
                        "SELECT COUNT(*), MAX(updated_at) FROM bm_quote_records",
                        "SELECT COUNT(*), MAX(updated_at) FROM bm_invoice_verifications",
                        "SELECT COUNT(*), MAX(saved_at) FROM app_state",
                        "SELECT COUNT(*), MAX(id) FROM baseline_fees",
                        "SELECT COUNT(*), MAX(id) FROM land_records WHERE active=1",
                        "SELECT COUNT(*), MAX(confirmed_at) FROM land_service_classifications",
                        "SELECT COUNT(*), MAX(imported_at) FROM land_import_history"):
                try:
                    row=conn.execute(sql).fetchone()
                    parts.append('%s|%s'%(row[0],row[1]))
                except Exception:
                    conn.rollback();parts.append('?')
    except Exception:
        return ''
    return ';'.join(parts)

def cost_history_query(query_string, *, quotation=False):
    import cost_history
    args=parse_qs(query_string)
    val=lambda name,limit=200:str(args.get(name,[''])[0])[:limit]
    locks=[x for x in val('locks',120).split(',') if x in cost_history.LOCKABLE]
    try:months=max(0,min(240,int(val('months',4) or 0)))
    except ValueError:months=0
    sources=[x for x in val('sources',80).split(',') if x in ('journey','land','quotation','review')] or ['journey','land','quotation','review']
    exclude=val('exclude',40)
    last_price=quotation and val('purpose',20)=='last-price'
    unavailable=[] if last_price else None
    supplier=val('supplier')
    if last_price and not supplier.strip():
        return {'count':0,'latest':[],'median':None,'unavailable':[]}
    entries=cost_history_entries(unavailable)
    if re.fullmatch(r'[a-fA-F0-9-]{36}',exclude):
        prefixes=('R'+exclude+':','Q'+exclude+':');entries=[e for e in entries if not e['id'].startswith(prefixes)]
    # V132D: never compare an invoice with itself (the same invoice may also be posted in Journey).
    xref=re.sub(r'[^A-Z0-9]','',val('excludeRef',80).upper())
    if xref:entries=[e for e in entries if re.sub(r'[^A-Z0-9]','',str(e.get('ref') or '').upper())!=xref]
    if last_price:
        result=cost_history.last_quote_price(entries, fee=val('fee'), origin=val('origin'),
            destination=val('destination'), equipment=val('equipment',160), uom=val('uom',40), supplier=supplier)
        return dict(result, unavailable=unavailable)
    current=val('current',30)
    return cost_history.search(entries,fee=val('fee'),origin=val('origin'),destination=val('destination'),equipment=val('equipment',80),
        supplier=val('supplier'),uom=val('uom',40),locks=locks,months=months,fee_mode='exact' if val('mode',10)=='exact' else 'similar',
        current=current or None,sources=tuple(sources),reverse=val('reverse',2)=='1',strict=val('strict',2)=='1',trust='recorded' if val('trust',10)=='recorded' else 'verified')

def state_revision():
    with db.connect(DB,timeout=15) as conn:
        row=__import__('snapshots').app_state_row(conn)
    return hashlib.sha256((row[0] if row else '').encode('utf-8')).hexdigest()

# 1C39: which build the browsers' kept scripts belong to (the deployment on Vercel, the start time on a PC)
_SAVED_KM={'at':0.0,'routes':None}
def _saved_road_km():
    """1C40: the road km kept for new routes (bm_road_km), for the history check's km — read at most every 5 minutes."""
    if _SAVED_KM['routes'] is not None and time.time()-_SAVED_KM['at']<300:return _SAVED_KM['routes']
    try:
        import road_km
        with db.connect(DB,timeout=15) as conn:_SAVED_KM['routes']=road_km.load(conn)
    except Exception:
        _SAVED_KM['routes']=_SAVED_KM['routes'] or {}
    _SAVED_KM['at']=time.time();return _SAVED_KM['routes']
# 1C55 · content-addressed scripts and styles. Every page names its .js / .css with "?v=<token>.h<8 hex of the file's
# bytes>", so a file's address changes exactly when the file does. The browser (and the service worker, across
# deployments) keeps such a file for good; a new deployment downloads only the files that really changed instead of
# every file again (each download is a billed call to the cloud server).
_ASSET_HASHES={}
_ASSET_NO_HASH=frozenset(('excel_unified_records.js','bm_company_data.js'))
# 1C96: also when something follows the token ("?v=1C85&amp;b=12") — those six files (the side menu among them) kept one address
# across deployments, so for some minutes after an update a browser showed the old menu script with the new styles
_ASSET_REF=re.compile(r'''(\b(?:src|href)=["'])(/?)([\w.-]+\.(?:js|css))(?:\?v=([\w.-]*)(?:&(?:amp;)?[\w.-]+=[\w.-]*)*)?(["'])''')
def asset_hash(name,web_dir):
    p=Path(web_dir)/name
    try:st=p.stat()
    except OSError:return ''
    key=(name,st.st_mtime_ns,st.st_size)
    h=_ASSET_HASHES.get(key)
    if h is None:
        try:h=hashlib.md5(p.read_bytes()).hexdigest()[:8]
        except OSError:return ''
        if len(_ASSET_HASHES)>2000:_ASSET_HASHES.clear()
        _ASSET_HASHES[key]=h
    return h
def hash_asset_refs(html,web_dir):
    def sub(m):
        if m.group(3) in _ASSET_NO_HASH:return m.group(0)   # 1C56: made by the server per process — keeps its own ETag
        h=asset_hash(m.group(3),web_dir)
        if not h:return m.group(0)
        tok=re.sub(r'(?:^|\.)h[0-9a-f]{8}$','',m.group(4) or '')
        return f'{m.group(1)}{m.group(2)}{m.group(3)}?v={tok+"." if tok else ""}h{h}{m.group(5)}'
    html=_ASSET_REF.sub(sub,html)
    return inject_asset_map(html,web_dir)
# 1C87 · the files a page loads later from a script (request_view.js, packing_view.js, delivery_view.js, workorder_view.js,
# lorry_view.js load their screens' scripts and styles) get their content hash too: the page carries a small map of them, so a new deployment
# is seen at once — before, those files kept one version name across deployments and a browser (or the app's offline
# copy) could keep showing the old screen for a while after an update
_DYN_LOADERS=('request_view.js','packing_view.js','delivery_view.js','workorder_view.js','lorry_view.js')
_DYN_NAMES={}
_DYN_NAME=re.compile(r'''['"]([\w.-]+\.(?:js|css))(?:\?v=[\w.-]*)?['"]''')
def _dyn_names(web_dir):
    names=set()
    for ld in _DYN_LOADERS:
        p=Path(web_dir)/ld
        try:st=p.stat()
        except OSError:continue
        key=(str(p),st.st_mtime_ns,st.st_size)
        got=_DYN_NAMES.get(key)
        if got is None:
            try:got=frozenset(_DYN_NAME.findall(p.read_text(encoding='utf-8')))
            except (OSError,UnicodeDecodeError):got=frozenset()
            _DYN_NAMES[key]=got
        names|=got
    return sorted(n for n in names if n not in _ASSET_NO_HASH and n not in _DYN_LOADERS)
def inject_asset_map(html,web_dir):
    if not any(ld in html for ld in _DYN_LOADERS) or 'window.BM_AH=' in html:return html
    amap={}
    for n in _dyn_names(web_dir):
        h=asset_hash(n,web_dir)
        if h:amap[n]=h
    if not amap:return html
    tag='<script>window.BM_AH='+json.dumps(amap,separators=(',',':'))+';</script>'
    i=html.lower().find('</head>')
    return html[:i]+tag+html[i:] if i>=0 else tag+html
_SW_BUILD=re.sub(r'[^\w.-]','',(os.environ.get('VERCEL_GIT_COMMIT_SHA') or os.environ.get('VERCEL_DEPLOYMENT_ID') or '')[:16]) or ('t%d'%int(time.time()))

class StateConflict(Exception):
    pass

def save_state(obj, expected_revision=None, actor=None):
    obj=migrate_project_state(obj)
    # V1C: the Journey keeps actual (invoiced) fees only — quotation rows are never saved into it
    if isinstance(obj,dict):
        import actual_only
        for part in ('overrides','archived'):
            if isinstance(obj.get(part),dict):obj[part]={k:v for k,v in obj[part].items() if not actual_only.is_quote(v)}
    at = datetime.now(timezone.utc).isoformat()
    with db.connect(DB,timeout=15) as conn:
        conn.execute('BEGIN IMMEDIATE')
        prev = conn.execute('SELECT payload FROM app_state WHERE id=1').fetchone()
        if db.is_postgres():
            if expected_revision is None:
                raise StateConflict('Missing revision. Reload data before saving.')
            actual=hashlib.sha256((prev[0] if prev else '').encode('utf-8')).hexdigest()
            if actual!=expected_revision:
                raise StateConflict('Another user changed the data. Your edits were not overwritten. Export your local changes and reload before retrying.')
        old=json.loads(prev[0]) if prev else {'version':2,'overrides':{},'archived':{},'history':[]}
        # Preserve server audit events if an older browser tab posts a stale history array.
        # Merge previously committed events with browser events; never lose server
        # import or audit events because an older tab posts an out-of-date history.
        merged=[]; seen=set(); was={}
        earlier=list(old.get('history',[]))
        for n,event in enumerate(earlier+list(obj.get('history',[]))):
            if not isinstance(event,dict):continue
            key=json.dumps(job_numbers.kept(event),sort_keys=True,ensure_ascii=False,default=str)   # 1D21: one event, however its job number is written
            if key in seen:continue
            merged.append(event);seen.add(key)
            # 1D21: the first change of a fee of the first ledger or of an Excel import: this state has nothing of it yet, the page sends what it was
            if n>=len(earlier) and event.get('action')=='EDIT' and isinstance(event.get('before'),dict):was[str(event.get('id'))]=event['before']
        # Stamp only changed fee objects, based on server-trusted session identity.
        # Do not allow the browser to claim the author or editor identity.
        who=audit_actor.actor_name(actor)
        who_id=(actor or {}).get('id')
        for area in ('overrides','archived'):
            before_area=old.get(area) if isinstance(old.get(area),dict) else {}
            current_area=obj.get(area) if isinstance(obj.get(area),dict) else {}
            for record_id,item in list(current_area.items()):
                if not isinstance(item,dict):continue
                prior=before_area.get(record_id)
                if prior==item:continue
                if same_fee(prior,item):   # 1D21: not touched by a person: who made it and who changed it last stay
                    current_area[record_id]={**prior,**{k:item[k] for k in FEE_DERIVED if item.get(k) not in (None,'')}};continue
                # Preserve original creator from the persisted record when available.
                if isinstance(prior,dict):
                    item['createdBy']=prior.get('createdBy','Legacy record (not recorded)')
                    item['createdByUserId']=prior.get('createdByUserId')
                    item['createdAt']=prior.get('createdAt')
                else:
                    item['createdBy']=who if area=='overrides' and record_id not in (old.get('archived') or {}) and str(record_id) not in was else 'Legacy record (not recorded)'
                    item['createdByUserId']=who_id if item['createdBy']==who else None
                    item['createdAt']=at if item['createdBy']==who else None
                if area=='archived':
                    item['archivedBy']=who;item['archivedByUserId']=who_id;item['archivedAt']=at
                else:
                    item['updatedBy']=who;item['updatedByUserId']=who_id;item['updatedAt']=at
        server_events=audit_changes(old,obj,at,actor=actor,was=was)
        # Only server-side change-diffs are authoritative identity evidence.
        obj['history']=(merged+server_events)[-3000:]
        for event in server_events:
            action=event.get('changeType') or event.get('action')
            audit_actor.log_event(conn,'fee',event.get('recordId') or event.get('code'),action,actor,
                                  before=event.get('before'),after=event.get('after'),detail={'area':event.get('area')})
        raw=json.dumps(obj,ensure_ascii=False,separators=(',',':'))
        if len(raw.encode('utf-8')) > MAX_STATE:raise ValueError('State exceeds maximum size')
        if prev:conn.execute('INSERT INTO state_backups (payload,saved_at) VALUES (?,?)',(prev[0],at))
        conn.execute('INSERT INTO app_state (id,payload,saved_at) VALUES (1,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,saved_at=excluded.saved_at',(raw,at))
        conn.execute('DELETE FROM state_backups WHERE id NOT IN (SELECT id FROM state_backups ORDER BY id DESC LIMIT 25)')
        conn.commit()
    # Reporting data is a separate materialized snapshot; wake the background
    # updater only after a successful commit. A failure here never loses a save.
    try:
        import fee_list_live_refresh
        fee_list_live_refresh.notify_change()
    except Exception:
        pass
    return state_revision()

def restore_record(history_index, record_id, actor=None):
    """Revert a single record-area change; refuse if record changed since event."""
    with db.connect(DB,timeout=15) as conn:
        conn.execute('BEGIN IMMEDIATE')
        row=__import__('snapshots').app_state_row(conn)
        if not row:raise ValueError('No saved state')
        state=json.loads(row[0]); hist=state.get('history',[])
        if not isinstance(history_index,int) or not 0<=history_index<len(hist):raise ValueError('Invalid history index')
        event=hist[history_index]
        if event.get('action')!='RECORD_CHANGE' or str(event.get('recordId'))!=str(record_id):
            raise ValueError('Only individual record edits can be restored')
        area=event.get('area')
        if area not in ('overrides','archived'):raise ValueError('Unknown record area')
        data=state.setdefault(area,{})
        current=data.get(str(record_id))
        if current != event.get('after'):raise ValueError('Record was changed again; reload audit history before restoring')
        before=event.get('before')
        if before is None:data.pop(str(record_id),None)
        else:data[str(record_id)]=before
        at=datetime.now(timezone.utc).isoformat()
        hist.append({'action':'RESTORE_RECORD','at':at,'recordId':str(record_id),'area':area,
                     'before':current,'after':before,'reason':f'Restored audit event {history_index}',
                     'actor':(actor or {}).get('displayName') or (actor or {}).get('username') or 'Unknown legacy actor',
                     'actorUserId':(actor or {}).get('id')})
        audit_actor.log_event(conn,'fee',record_id,'RESTORE',actor,before=current,after=before,detail={'area':area})
        state['history']=hist[-3000:]
        raw=json.dumps(state,ensure_ascii=False,separators=(',',':'))
        if len(raw.encode('utf-8'))>MAX_STATE:raise ValueError('State too large')
        conn.execute('INSERT INTO state_backups (payload,saved_at) VALUES (?,?)',(row[0],at))
        conn.execute('UPDATE app_state SET payload=?,saved_at=? WHERE id=1',(raw,at))
        conn.commit()
    try:
        import fee_list_live_refresh;fee_list_live_refresh.notify_change()   # 1C58: fee_data_list follows
    except Exception:
        pass
    return {'ok':True,'recordId':str(record_id),'area':area,'notice':'Restored. Reload dashboard to read the saved state.'}

def ai_agent_unavailable():
    try:
        import ai_agent
        return ai_agent.AIUnavailable
    except Exception:
        return RuntimeError

def contextualize(question, history=None, memory=''):
    """Resolve a few explicit follow-up patterns using recent local conversation context.
    This deliberately avoids fabricating details or sending internal records to web search.
    """
    q=question.strip()
    previous=''
    if isinstance(history,list):
        for item in reversed(history[-6:]):
            if isinstance(item,dict) and isinstance(item.get('question'),str) and item['question'].strip():
                previous=item['question'].strip(); break
    if previous:
        # For short natural follow-ups, carry the preceding public-research question.
        # The previous message is limited to questions, never source text or local ledger data.
        if re.fullmatch(r'(why|why is that|how so|explain more|what does this mean|and the impact|what about malaysia|为什么|为什么呢|解释一下|有什么影响|对马来西亚有什么影响)[?？。!！ ]*',q,re.I):
            return previous + '. Follow-up: '+q, True
        follow=re.fullmatch(r'(?:and\s+)?(?:what about|how about|compare with|then for)\s+(S\d{1,2}|Port\s*[AB]|Stage\s*0?[1-8])\??',q,re.I)
        if follow:
            focus=follow.group(1)
            replacement=re.search(r'\bS\d{1,2}\b|\bPort\s*[AB]\b|\bStage\s*0?[1-8]\b',previous,re.I)
            if replacement:
                return previous[:replacement.start()]+focus+previous[replacement.end():], True
            return f'{previous}. For {focus}', True
        if re.fullmatch(r'(?:and\s+)?(?:gross|net|sst)(?:\s+instead)?\??',q,re.I):
            metric=re.search(r'(gross|net|sst)',q,re.I).group(1)
            base=re.sub(r'\b(gross|net|sst)\b','',previous,flags=re.I).strip()
            return f'{base} {metric} amount',True
    if not re.search(r'\b(net|gross|sst|count)\b',q,re.I) and isinstance(memory,str):
        mem=memory.lower()
        if 'prefer gross' in mem or 'use gross' in mem:
            return q+' gross amount',True
        if 'prefer net' in mem or 'use net' in mem:
            return q+' net amount',True
    return q,False

def normalize_web_href(href):
    if not isinstance(href,str) or not href:
        return ''
    if href.startswith('//'):
        href='https:'+href
    if href.startswith('/'):
        href=urljoin('https://html.duckduckgo.com',href)
    u=urlsplit(href)
    if u.netloc.endswith('duckduckgo.com') and 'uddg' in parse_qs(u.query):
        href=unquote(parse_qs(u.query)['uddg'][0]);u=urlsplit(href)
    if u.scheme not in ('http','https') or not u.netloc:
        return ''
    host=(u.hostname or '').lower()
    if host=='localhost' or host.endswith('.local') or host.startswith('127.') or host.startswith('192.168.') or host.startswith('10.'):
        return ''
    return href

def search_web(question, limit=5):
    if os.environ.get('BM_OFFLINE')=='1':   # 1D15: a server without internet
        return {'mode':'web','title':'No internet on this server','answer':'This server has no internet connection, so public web pages cannot be searched. Questions about your own records work as usual.',
                'warnings':[],'sources':[],'engine':'BoilerMech hybrid assistant'}
    try:
        import requests
        from bs4 import BeautifulSoup
    except Exception:
        return {
            'mode':'web',
            'title':'Live web research unavailable',
            'answer':'The web-research feature requires the Python packages "requests" and "beautifulsoup4". Install them and try again.',
            'warnings':['Live web search could not start because a required package is missing.'],
            'sources':[],
            'engine':'BoilerMech hybrid assistant · live web search not yet available'
        }
    headers={'User-Agent':'Mozilla/5.0 BoilerMech-AI/1.0'}
    candidates=[]
    try:
        resp=requests.post('https://html.duckduckgo.com/html/', data={'q':question}, headers=headers, timeout=15)
        resp.raise_for_status()
        soup=BeautifulSoup(resp.text,'html.parser')
        for node in soup.select('.result'):
            a=node.select_one('.result__title a') or node.select_one('a.result__a') or node.find('a', href=True)
            if not a:
                continue
            href=normalize_web_href(a.get('href','').strip())
            title=' '.join(a.get_text(' ', strip=True).split())
            snippet_node=node.select_one('.result__snippet') or node.select_one('.result-snippet')
            snippet=' '.join(snippet_node.get_text(' ', strip=True).split()) if snippet_node else ''
            if href and title:
                candidates.append({'title':title,'url':href,'snippet':snippet})
            if len(candidates)>=limit:
                break
    except Exception as exc:
        first_error=str(exc)[:180]
        # Independent fallback when the first public search source is blocked.
        try:
            from urllib.parse import quote_plus
            resp=requests.get('https://www.bing.com/search?q='+quote_plus(question),headers=headers,timeout=15)
            resp.raise_for_status()
            soup=BeautifulSoup(resp.text,'html.parser')
            for node in soup.select('li.b_algo'):
                a=node.select_one('h2 a[href]')
                if not a:continue
                href=normalize_web_href(a.get('href',''))
                if not href:continue
                text=' '.join(a.get_text(' ',strip=True).split())
                snippet_node=node.select_one('.b_caption p') or node.select_one('p')
                snippet=' '.join(snippet_node.get_text(' ',strip=True).split()) if snippet_node else ''
                candidates.append({'title':text,'url':href,'snippet':snippet})
                if len(candidates)>=limit:break
        except Exception as fallback_exc:
            return {
                'mode':'web',
                'title':'Live web research error',
                'answer':'The assistant could not retrieve current public web results. Check internet access and try again.',
                'warnings':[f'Primary search: {first_error}',f'Fallback search: {str(fallback_exc)[:180]}'],
                'sources':[],
                'engine':'BoilerMech hybrid assistant · live web search'
            }
    enriched=[]
    for item in candidates[:limit]:
        url=item['url']
        title=item['title']
        snippet=item['snippet']
        evidence=''
        published=''
        site=urlsplit(url).netloc.replace('www.','')
        try:
            page=requests.get(url, headers=headers, timeout=12)
            if 'text/html' in page.headers.get('Content-Type',''):
                soup=BeautifulSoup(page.text,'html.parser')
                time_meta=(soup.find('meta',attrs={'property':'article:published_time'}) or
                           soup.find('meta',attrs={'name':'date'}) or
                           soup.find('meta',attrs={'name':'pubdate'}) or
                           soup.find('meta',attrs={'itemprop':'datePublished'}))
                if time_meta and time_meta.get('content'):
                    published=time_meta.get('content','')[:32]
                meta=soup.find('meta', attrs={'name':'description'}) or soup.find('meta', attrs={'property':'og:description'})
                if meta and meta.get('content'):
                    evidence=' '.join(meta.get('content','').split())
                # Prefer relevant substantive passages over the first two boilerplate lines.
                # Only page text is evidence; never infer facts from the user query.
                query_tokens={w for w in re.findall(r'[a-zA-Z]{4,}',question.lower())
                              if w not in {'what','this','that','with','from','about','latest','find','search','please','market'}}
                passages=[]
                for p in soup.find_all(['p','li']):
                    txt=' '.join(p.get_text(' ', strip=True).split())
                    if not 60 <= len(txt) <= 1600:
                        continue
                    lowered=txt.lower()
                    score=sum(1 for token in query_tokens if token in lowered)
                    passages.append((score,len(txt),txt))
                    if len(passages)>=180:
                        break
                passages.sort(key=lambda item:(item[0],item[1]), reverse=True)
                relevant=[txt for score,_,txt in passages if score>0][:3]
                if relevant:
                    evidence=' '.join(relevant)[:1600]
                elif not evidence:
                    evidence=' '.join(txt for _,_,txt in passages[:2])[:900]
                page_title=soup.title.get_text(' ', strip=True) if soup.title else ''
                if page_title:
                    title=page_title
        except Exception:
            pass
        enriched.append({'title':title[:180],'url':url,'site':site,'snippet':snippet[:280],'evidence':evidence[:1600],'published':published})
    synthesis=answer_public_web(question,enriched)
    return {
        'mode':'web',
        'title':'Research answer' if synthesis['researchSynthesis'] else 'Verified source findings',
        'answer':synthesis['answer'],
        'warnings':[] if enriched else ['No verifiable web sources were returned.'],
        'sources':enriched,
        'researchMode':synthesis['researchMode'],
        'researchSynthesis':synthesis['researchSynthesis'],
        'researchNote':synthesis['researchNote'],
        'engine':'BoilerMech public web research · grounded answers'
    }

import land_analysis as land

_HEALTH_LOCK = __import__('threading').Lock()
_HEALTH_CACHE = {'until':0.0,'healthy':False}

# V139B: deployment settings (defaults keep the original local-only behaviour).
BIND_HOST=os.environ.get('BM_HOST','127.0.0.1').strip() or '127.0.0.1'
BIND_PORT=int(os.environ.get('BM_PORT') or os.environ.get('PORT') or 18765)
TRUST_PROXY=os.environ.get('BM_TRUST_PROXY','').strip()=='1'
EXTRA_ORIGINS={o.strip().rstrip('/') for o in os.environ.get('BM_ALLOWED_ORIGINS','').split(',') if o.strip()}

def _same_origin(headers):
    """True when a browser Origin header matches this server (CSRF defence for state changes)."""
    origin=(headers.get('Origin') or '').strip().rstrip('/')
    if not origin:
        return True
    allowed={f'http://127.0.0.1:{BIND_PORT}',f'http://localhost:{BIND_PORT}'}|EXTRA_ORIGINS
    host=(headers.get('X-Forwarded-Host') if TRUST_PROXY else None) or headers.get('Host') or ''
    host=host.split(',')[0].strip()
    if host:
        proto=((headers.get('X-Forwarded-Proto') or '').split(',')[0].strip() if TRUST_PROXY else '') or 'http'
        allowed.add(f'{proto}://{host}')
        if TRUST_PROXY:allowed.add(f'https://{host}')
    return origin in allowed

def _cookie_flags(headers):
    secure=os.environ.get('BM_SECURE_COOKIES','').strip()=='1' or (TRUST_PROXY and (headers.get('X-Forwarded-Proto') or '').lower().startswith('https'))
    return '; HttpOnly; Path=/; SameSite=Strict'+('; Secure' if secure else '')

class _AIContext:
    """1C27: what Ask AI's tools may read for one signed-in person (loaded once per question, only when asked)."""
    def __init__(self,user,classic):
        self.user=user;self._classic=classic;self._cache={};self._lock=threading.Lock()
    def _get(self,key,fn):
        # 1C50: the AI may run two or three look-ups side by side — each source is still loaded once
        with self._lock:
            if key not in self._cache:self._cache[key]=fn()
            return self._cache[key]
    def can(self,module):
        try:return access.allowed(self.user,module,'view')
        except Exception:return False
    def fee_records(self):return self._get('fees',unified_journey_records)
    def history_entries(self):return self._get('history',cost_history_entries)
    def _payloads(self,table):
        def load():
            # 1C56: through payload_cache like the pages — every Ask AI question used to download every quotation and
            # every invoice review in full (Supabase egress); now only rows that changed since this server read them
            try:
                import payload_cache
                with db.connect(DB,timeout=15) as conn:
                    return [json.loads(t) for t in payload_cache.payloads(conn,table)]
            except Exception:
                return []
        return load
    def quotations(self):return self._get('quotes',self._payloads('quotation_documents'))
    def reviews(self):return self._get('reviews',self._payloads('bm_invoice_verifications'))
    def packing_lists(self,with_packages=False):
        import packing_history
        def load():
            try:return packing_history.list_saved(with_packages=with_packages)
            except Exception:return []
        return self._get('packing%d'%bool(with_packages),load)
    def classic(self,question):return self._classic(question)
    # 1C50: work orders and transport requests for the AI (the same lists the pages show)
    def work_orders(self):
        def load():
            try:
                import workorders
                return workorders.list_orders()
            except Exception:return []
        return self._get('workorders',load)
    def work_order(self,wo_id):
        try:
            import workorders
            return workorders.get(wo_id)
        except Exception:return None
    def trips(self):
        def load():
            try:
                import trip_requests
                return trip_requests.list_trips(500)
            except Exception:return []
        return self._get('trips',load)
    def deliveries(self):   # 1C99
        def load():
            try:
                import deliveries
                return deliveries.list_deliveries()
            except Exception:return []
        return self._get('deliveries',load)
    def stage_guide(self):
        def load():
            out={}
            try:
                text=(WEB/'journey_guide_data.js').read_text(encoding='utf-8')
                for m in re.finditer(r"'(\d{2})':\{scene:'[^']*',\s*tagline:'((?:[^'\\]|\\.)*)',\s*summary:'((?:[^'\\]|\\.)*)'",text):
                    out[m.group(1)]={'tagline':m.group(2).replace("\\'","'"),'summary':m.group(3).replace("\\'","'")[:600]}
            except Exception:
                pass
            try:
                import journey_guide
                for code,ov in (journey_guide.list_overrides() or {}).items():
                    if isinstance(ov,dict) and code in out:
                        out[code].update({k:str(v)[:600] for k,v in ov.items() if k in ('tagline','summary') and v})
            except Exception:
                pass
            return out
        return self._get('guide',load)


def _classic_answer(question,ids=None):
    """The built-in (local) Ask AI pipeline for one question — also the fallback when Claude is not available."""
    import cost_history,assistant_plus
    pool=unified_journey_records()
    if ids is not None:
        chosen={str(i) for i in ids};pool=[r for r in pool if str(r.get('id')) in chosen]
    plus=assistant_plus.answer(question,pool)
    if plus:return plus
    if cost_history.parse_question(question) is not None:
        entries=cost_history_entries() if ids is None else cost_history.normalise_sources(pool)
        return cost_history.answer_question(question,entries)
    full=pool
    per=assistant_plus.period(question)
    if per:full=assistant_plus.in_period(full,per)
    res=answer(per[4] if per and per[4] else question,full,selected_ids=ids)
    return assistant_plus.zh_lead(question,res)


def _system_answer(ctx,question,page=None,history=None,ids=None):
    """1C99: one question answered without Claude, from the records this account may see. Never raises."""
    import assistant_local,assistant_plus
    try:q=assistant_plus.to_english(question)
    except Exception:q=question
    if ids is None:
        out=assistant_local.answer(ctx,q,page,history)
        if out:return out
        if not ctx.can('journey'):return assistant_local.nothing_found(ctx,q,page)   # fee records are not for this account
    try:res=_classic_answer(q,ids)
    except Exception as exc:
        print('Built-in fee answer: %s: %s'%(type(exc).__name__,str(exc)[:200]),flush=True);res={}
    if not isinstance(res,dict):res={}
    n=res.get('recordCount') or 0
    whole=ids is None and n>40 and n>=.9*len(ctx.fee_records()) and res.get('intent') in ('lookup','compare','total','count')   # it took every record: not understood
    found=bool((n and not whole) or (res.get('priceHistory') or {}).get('results') or res.get('plusTable'))
    if found or res.get('glossary'):return res
    other=assistant_local.nothing_found(ctx,q,page)
    if other.get('sure') or res.get('intent') not in ('plus','price_history','supplier_list') or not res.get('answer'):return other
    res['followups']=other.get('followups') or [];res['sure']=True   # understood, but nothing is recorded: it says what is missing
    return res


class Handler(SimpleHTTPRequestHandler):
    extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.webmanifest':'application/manifest+json','.js':'text/javascript'}   # 1C32: phone app manifest
    def handle_one_request(self):
        # 1C36: a request that keeps the server busy for long is written to the log (Vercel → Logs), so the time the
        # host bills can be traced to the page that caused it.
        _t=time.time()
        try:
            import fee_aliases;fee_aliases.ensure_loaded()   # 1C58: fee names mapped by a person (one tiny query per 5 min)
        except Exception:pass
        try:return self._bm_handle_one()
        finally:
            _s=time.time()-_t
            if _s>=8 and getattr(self,'path',''):print(f'[slow] {self.command} {urlsplit(self.path).path[:80]} {_s:.1f} s',flush=True)
    def _bm_handle_one(self):
        if hasattr(self, '_bm_request_user'):
            del self._bm_request_user
        if not hosted_transfer.uploads_active():   # 1C26b: BM_HOSTED (gzip needs no bucket)
            return super().handle_one_request()
        # 1C26 cloud host (Vercel): the whole answer is collected first, so an answer over 4.5 MB can be gzipped or
        # moved to the storage bucket (hosted_transfer.shrink) instead of being refused by the host
        real_out,real_in=self.wfile,self.rfile
        self.wfile=io.BytesIO()
        try:
            super().handle_one_request()
        finally:
            raw=self.wfile.getvalue();self.wfile=real_out;self.rfile=real_in
            if raw:
                try:raw=hosted_transfer.shrink(raw,(self.headers.get('Accept-Encoding','') if getattr(self,'headers',None) else ''))
                except Exception as exc:print('Answer not shrunk:',type(exc).__name__,str(exc)[:120])
                try:real_out.write(raw);real_out.flush()
                except OSError:self.close_connection=True
    def parse_request(self):
        if not super().parse_request():return False
        db.meter_set((self.command or '')+' '+re.sub(r'/(?:[0-9a-fA-F-]{8,}|[A-Za-z0-9_-]{24,}|\d+)(?=/|$)','/:id',urlsplit(self.path).path)[:70])   # 1C35: egress meter
        ref=self.headers.get('X-BM-Upload-Ref','')
        if ref and hosted_transfer.uploads_active():
            # 1C26: the file was sent straight to the storage bucket (bm_big_upload.js); read it from there
            try:blob=hosted_transfer.take(ref)
            except Exception as exc:
                self.send_error(400,'Upload not found',str(exc)[:200]);return False
            self.rfile=io.BytesIO(blob)
            del self.headers['Content-Length']
            self.headers['Content-Length']=str(len(blob))
        return True
    def end_headers(self):
        if not getattr(self,'_bm_no_cache_sent',False):
            parts=urlsplit(self.path)
            asset=parts.path.lower().endswith(('.js','.css','.png','.jpg','.jpeg','.svg','.woff2'))
            # V1C·13: scripts and styles are checked with the server on every page load (an unchanged file answers
            # "304 Not Modified" from its date, a few milliseconds on this PC). A file kept for a week under an old
            # "?v=" token could otherwise run last version's code after an update.
            versioned=asset and re.search(r'(?:^|&)v=[\w.-]+',parts.query or '') and getattr(self,'_bm_status',200)==200 and not parts.path.lower().endswith('excel_unified_records.js')  # rebuilt by the server
            code_file=parts.path.lower().endswith(('.js','.css'))
            # 1C36 cloud host: every check is a billed call to the server — a file with a version token is kept by the
            # browser for 10 minutes (an update changes the token), pictures for a day
            hosted_cache=os.environ.get('BM_HOSTED')=='1'
            hashed=versioned and re.search(r'(?:^|&)v=(?:[\w-]+\.)*h[0-9a-f]{8}(?:&|$)',parts.query or '')   # 1C55: content-addressed
            self.send_header('Cache-Control', 'private, max-age=31536000, immutable' if (hosted_cache and hashed) else 'private, max-age=600' if (hosted_cache and versioned) else 'private, no-cache' if (versioned or (asset and code_file)) else ('private, max-age=86400' if (hosted_cache and asset) else 'private, max-age=30' if asset else 'no-store, max-age=0'))
            self._bm_no_cache_sent=True
        # 1C42: every answer — no MIME sniffing, no framing by other sites (the hub frames only its own pages),
        # no full addresses sent to other sites
        try:
            sent=b''.join(getattr(self,'_headers_buffer',None) or []).lower()
            if b'\r\nx-content-type-options:' not in sent:self.send_header('X-Content-Type-Options','nosniff')
            if b'\r\nx-frame-options:' not in sent:self.send_header('X-Frame-Options','SAMEORIGIN')
            if b'\r\nreferrer-policy:' not in sent:self.send_header('Referrer-Policy','same-origin')
            if urlsplit(self.path).path.lower().endswith('.woff2') and b'\r\naccess-control-allow-origin:' not in sent:self.send_header('Access-Control-Allow-Origin','*')   # 1D21: the preview of the supplier's form stands in a closed frame and got no font
        except Exception:pass
        super().end_headers()
    def send_response(self,code,message=None):
        self._bm_status=code
        self._bm_no_cache_sent=False
        self._bm_response_started=True
        return super().send_response(code,message)

    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(WEB),**kwargs)
    def _quotes_used(self):
        """the jobs that took a price of a quotation: {quotation: [{job, project}]}, the newest first"""
        used={}
        _COST_HISTORY_CACHE['at']=-1e9   # 1D49: a job made a moment ago counts (one small query tells whether anything changed)
        for e in cost_history_entries():
            if e.get('source')=='quotation' and e.get('quoteId') and e.get('ref'):used.setdefault(e['quoteId'],{})[e['ref']]=str(e.get('project') or '')
        return {k:[{'job':str(job_numbers.display(n) or n),'project':p} for n,p in sorted(v.items(),reverse=True)][:12] for k,v in used.items()}

    def _tell_replaced(self,kind,rec,user):
        """1C85 · a supplier's quotation was replaced: the managers and the COO get the bell and an e-mail (who, what, why)."""
        try:
            h=(rec.get('history') or [{}])[0]
            day=lambda v:str(v or '')[:10]
            span=lambda f,u:(f'valid {day(f)} – {day(u)}' if f else f'valid until {day(u)}') if u else 'no validity date'
            if kind=='quote':
                info={'label':rec.get('recordNo'),'route':f"{rec.get('origin','')} → {rec.get('destination','')}",'currency':'RM'}   # 1D27: a price in another currency says which itself
                was=' · '.join(x for x in (h.get('quoteRef'),span(h.get('validFrom'),h.get('validUntil'))) if x)
                now_=' · '.join(x for x in (rec.get('quoteRef'),span(rec.get('validFrom'),rec.get('validUntil'))) if x)
            else:
                routes=sorted({' → '.join(x for x in (l.get('from'),l.get('to')) if x) for l in rec.get('lines') or [] if l.get('from') or l.get('to')})
                info={'label':rec.get('ref') or 'Lorry quote','route':', '.join(routes[:4])+(' …' if len(routes)>4 else '') or 'any route','currency':'RM'}
                was=' · '.join(x for x in (h.get('ref'),span(h.get('validFrom'),h.get('validUntil'))) if x)
                now_=' · '.join(x for x in (rec.get('ref'),span(rec.get('validFrom'),rec.get('validUntil'))) if x)
            info.update({'supplier':rec.get('supplier'),'reason':h.get('reason'),'was':was,'now':now_,'changes':h.get('changes') or []})
            t=h.get('totals') or {}
            if t.get('was') or t.get('now'):   # 1C85: the whole quotation, before and after, for the same cargo
                cg=' · '.join(x for x in ((f"{t['cbm']:g} CBM" if t.get('cbm') else ''),(f"{t['kg']:,.0f} kg" if t.get('kg') else '')) if x) or 'one shipment'
                import quote_loads
                def said(x):   # 1D22: load by load when the paper has a price for several ("40HC RM 7,000.00 → RM 7,244.00 (+3.5 %)")
                    w,n=x.get('was'),x.get('now');d=(n or 0)-(w or 0)
                    return (quote_loads.name(x['load'])+' ' if x.get('load') and (t.get('loads') or quote_loads.sized(x['load'])) else '')+(f'RM {w:,.2f}' if w is not None else 'not quoted')+' → '+(f'RM {n:,.2f}' if n is not None else 'not quoted any more')+(f" ({'+' if d>0 else ''}{d/w*100:.1f} %)" if w and n is not None else '')
                info['total']=f"For {cg}: "+'; '.join(said(x) for x in t.get('loads') or [t])
            return workflow_notify.quote_replaced(kind,rec.get('id'),info,user,base_url=self._base_url(),database=DB)
        except Exception:   # noqa: BLE001 — the replacement is saved; telling people never breaks it
            return []

    def _base_url(self):
        """The address people use to reach this server — for the links in notification e-mails."""
        fixed=(os.environ.get('BM_PUBLIC_URL','') or email_delivery.settings().get('BM_PUBLIC_URL','')).strip().rstrip('/')
        if fixed:return fixed
        host=((self.headers.get('X-Forwarded-Host') if TRUST_PROXY else None) or self.headers.get('Host') or '').split(',')[0].strip()
        proto=((self.headers.get('X-Forwarded-Proto') or '').split(',')[0].strip() if TRUST_PROXY else '') or 'http'
        if not re.fullmatch(r'[A-Za-z0-9.\-]+(?::\d{1,5})?',host or ''):return ''
        # V1C·17: each PC normally runs its own BoilerMech (127.0.0.1) — then the link opens the reader's own copy. When this
        # server is shared on the network (BM_HOST=0.0.0.0) and was opened here as 127.0.0.1, the link uses this PC's
        # network address so it works on the other PCs ("Link address in e-mails" on User Management overrides both)
        name,_,port=host.partition(':')
        if name.lower() in ('127.0.0.1','localhost','::1') and BIND_HOST in ('0.0.0.0','::',''):
            try:
                import socket as _so
                with _so.socket(_so.AF_INET,_so.SOCK_DGRAM) as _s:
                    _s.connect(('10.255.255.255',1));lan=_s.getsockname()[0]
                if lan and not lan.startswith('127.'):host=lan+(':'+port if port else '')
            except OSError:pass
        return f'{proto}://{host}'

    def _json_body(self,limit):
        n=int(self.headers.get('Content-Length','0') or 0)
        if not 0<n<=limit:raise ValueError('Request size')
        data=json.loads(self.rfile.read(n).decode('utf-8'))
        if not isinstance(data,dict):raise ValueError('Object expected')
        return data

    def _quotation_follows_invoice(self,rec,before,user):
        """1C23: the quotation follows its invoice. When the COO approves the last open invoice of a quotation in AI
        Verification, the quotation is finalized and locked with that supplier; when the COO withdraws that approval,
        a quotation finalized that way waits for the invoice again. Never stops the verification step itself."""
        try:
            qid=rec.get('quoteId');stage=rec.get('workflowStage')
            if not qid or str(rec.get('supplierId') or '').startswith('svc:'):return None   # 1D79: the invoice of the fumigation does not say who won the job
            if stage=='COO_APPROVED':   # 1D85: after the last approval, the COO's
                linked=verification.records_for_quote(qid)
                if quotation_board.get_status(qid) in ('Preparing','Manager Review'):
                    return {'status':'waiting','message':'Quotation is still in '+quotation_board.get_status(qid)+' — it is finalized as soon as the manager approves it'}
                if not linked or any(r.get('workflowStage')!='COO_APPROVED' for r in linked):
                    open_refs=[r.get('invoiceRef') for r in linked if r.get('workflowStage')!='COO_APPROVED']
                    return {'status':'waiting','message':'Quotation stays open: invoice '+', '.join(x for x in open_refs if x)+' not approved yet'}
                done=quotation_board.finalize_from_invoice(qid,rec.get('supplierId'),user,[{'id':r.get('id'),'invoiceRef':r.get('invoiceRef')} for r in linked])
                if not done:return {'status':'already-finalized'}
                q,previous=done;meta=q.get('meta') or {}
                info={'label':job_numbers.display(q.get('quotationNumber')) or meta.get('project') or 'Job','project':meta.get('project') or '','from':previous,
                      'supplier':next((x.get('name') for x in q.get('suppliers') or [] if x.get('id')==q.get('selectedSupplierId')),''),
                      'reason':'Finalized with invoice '+', '.join(str(r.get('invoiceRef') or '') for r in linked)+' (approved by the COO in AI Verification)'}
                notified=self._notify('quotation',qid,'Finalized',user,info,q.get('createdByUserId'))
                try:   # 1C68: an approved quotation always has its work order (made now if an older approval had none)
                    import workorders
                    wo=workorders.ensure_from_quotation(q,user)
                except Exception as exc:wo={'skipped':str(exc)[:160]}
                return {'status':'finalized','quotationNumber':q.get('quotationNumber'),'notified':notified,'workOrder':wo}
            if before=='COO_APPROVED' and stage!='COO_APPROVED':
                q=quotation_board.reopen_from_invoice(qid,user,'Invoice '+str(rec.get('invoiceRef') or ''))
                if q:return {'status':'reopened','quotationNumber':q.get('quotationNumber')}
        except Exception as exc:
            print('Quotation follow-up deferred:',type(exc).__name__,str(exc)[:160])
            return {'status':'error','message':'The quotation could not be updated automatically: '+str(exc)[:160]}
        return None

    def _notify(self,kind,ref_id,stage,user,info,creator_id):
        # V1C·16: a notification problem never undoes or blocks the approval step itself
        try:return workflow_notify.notify(kind,ref_id,stage,user,info,creator_id=creator_id,base_url=self._base_url(),database=DB)
        except Exception as exc:  # noqa: BLE001
            print('Notification deferred:',type(exc).__name__);return {'stage':stage,'recipients':[],'mail':False,'mailto':'','error':'Notification could not be recorded'}

    def log_message(self, format, *args):
        # 1C63: a driver link's key never goes into the server log
        try:
            msg=format%args
        except Exception:
            msg=format
        msg=re.sub(r'(/(?:api/)?(?:driver|price)/)[A-Za-z0-9_-]{20,}',r'\1•••',msg)   # 1D30: nor a supplier's link
        _sys.stderr.write('%s - - [%s] %s\n'%(self.address_string(),self.log_date_time_string(),msg))

    def respond(self, status, payload):
        if status>=400 and isinstance(payload,dict) and isinstance(payload.get('error'),str) and _SERVER_DETAIL.search(payload['error']):
            # 1C92: an error text that names a server file or an OS error number says nothing useful on the page
            # (and shows the server's folders) — the details stay in the server log
            print('[error text replaced]',self.command,urlsplit(self.path).path[:80],payload['error'][:300],flush=True)
            payload=dict(payload,error='The server could not open a file it needs for this step. Start the step again; if it keeps happening, tell the administrator.')
        elif status>=400 and isinstance(payload,dict) and isinstance(payload.get('error'),str):
            # 1C99: a file that could not be opened — the reason in plain words, whichever reader refused it
            import file_words
            plain=file_words.EMPTY if status==413 and str(self.headers.get('Content-Length') or '0')=='0' else file_words.of_text(payload['error'])
            if plain:
                payload=dict(payload,error=plain)
                if status>=500:status=422
        if status==200 and isinstance(payload,dict) and isinstance(payload.get('record'),dict) and str(getattr(self,'path','')).startswith('/api/invoice-verification'):
            try:payload['record']=verification.annotate_blockers(payload['record'])
            except Exception:pass
        blob=json.dumps(payload,ensure_ascii=False).encode('utf-8')
        if b'"Q-' in blob:   # 1C75: job numbers are shown as J-<n> (kept as Q-<n> in the database — see job_numbers)
            try:blob=json.dumps(job_numbers.tree(payload),ensure_ascii=False).encode('utf-8')
            except Exception:pass
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(blob)))
        self.end_headers()
        try:
            self.wfile.write(blob)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Browser cancelled an obsolete request; DB health itself did not fail.
            pass
    def _no_page(self,name,status=403,title='You cannot open this page',text=''):
        """1D21: a page this person may not open, or that does not exist — in words with a way back (it was a line of code: {"error": …})"""
        esc=lambda t:str(t).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
        text=text or (name+' is not switched on for your account. Ask your administrator if you need it.')
        blob=('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
              '<title>'+esc(title)+' | BoilerMech Energy</title><link rel="icon" type="image/png" href="/favicon.png">'
              '<style>html,body{margin:0;height:100%;font-family:Barlow,"Segoe UI",system-ui,sans-serif;background:#eef1f5;color:#0f1a33}'
              'main{min-height:100%;box-sizing:border-box;display:grid;place-items:center;padding:24px;text-align:center}h1{margin:0 0 8px;font-size:24px}'
              'p{margin:0 0 22px;max-width:420px;font-size:16px;line-height:1.5;color:#2e3a52}a{display:inline-block;padding:12px 22px;border-radius:8px;background:#1d4fb8;color:#fff;font-size:16px;font-weight:600;text-decoration:none}'
              '</style></head><body><main><div><h1>'+esc(title)+'</h1><p>'+esc(text)+'</p><a href="/" target="_top">Back to the workspace</a></div></main></body></html>').encode('utf-8')
        self.send_response(status);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(blob)));self.end_headers()
        try:self.wfile.write(blob)
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
    def _wo_progress(self,orders):
        """1C70 · workorders.progress() with what it reads: the jobs, their totals and the deliveries — each from the copy
        the server keeps until something changes (a tiny check, not every record again: Supabase egress). The supplier's
        invoice is not shown on the work order (taken off on request in 1C66)."""
        import workorders,quotation_templates
        parts={}
        for k,fn in (('quotes',quotation_board.list_docs),('templates',lambda:quotation_templates.template_index().get('templates') or []),
                     ('deliveries',lambda:__import__('deliveries').ref_index())):
            try:parts[k]=fn()
            except Exception:parts[k]=[]
        return workorders.progress(orders,parts['quotes'],parts['templates'],parts['deliveries'])
    def _current_user(self):
        # One DB-backed authentication check per HTTP request; NEVER cache between
        # requests, so account deactivation/permissions take effect on next request.
        if hasattr(self, '_bm_request_user'):
            return self._bm_request_user
        token=access.token_from_cookie(self.headers.get('Cookie',''))
        self._bm_request_user=access.session_user(DB,token)
        if self._bm_request_user:self._bm_request_user['_tab']=str(self.headers.get('X-BM-Tab') or '')[:60]   # 1D21: which open page asks (backend/once.py)
        return self._bm_request_user

    def _auth_gate(self,method,url):
        """Return True after responding with a denial, else False. (1C32: the phone app's manifest, icons, service worker and offline page load before sign-in.)"""
        if url in ('/login.html','/forgot-password.html','/boilermech_energy_logo.png','/favicon.png','/api/health','/api/keepalive','/api/auth/status','/api/auth/login','/api/auth/setup','/api/auth/forgot-password','/api/auth/reset-password','/register.html','/bm_auth_v136.css','/bm_auth_v136.js','/bm3d.js','/bm3d_world.js','/bm3d_cine.js','/bm_login3d.js','/bm_auth_v164.css','/bm_cobalt.css','/barlow-400.woff2','/barlow-500.woff2','/barlow-600.woff2','/barlow-700.woff2','/barlow-ext-400.woff2','/barlow-ext-500.woff2','/barlow-ext-600.woff2','/barlow-ext-700.woff2','/api/auth/register','/api/auth/registration-status','/api/auth/verify-email','/api/auth/resend-verification','/accept-invite.html','/api/auth/invitation-info','/api/auth/accept-invitation','/bm_big_upload.js','/manifest.webmanifest','/sw.js','/bm_pwa.js','/offline.html','/app-icon-192.png','/app-icon-512.png','/app-icon-maskable-192.png','/app-icon-maskable-512.png','/apple-touch-icon.png'):
            return False
        user=self._current_user()
        if not user:
            if url.startswith('/api/'):
                self.respond(401,{'error':'Sign in required'});return True
            self.send_response(302);self.send_header('Location','/login.html');self.send_header('Content-Length','0');self.end_headers();return True
        if url.startswith('/api/auth/'):
            return False
        if method in ('POST','PUT','PATCH','DELETE'):
            if not _same_origin(self.headers):
                self.respond(403,{'error':'Cross-origin changes are not allowed'});return True
            try: access.check_csrf(user,self.headers.get('X-BM-CSRF',''))
            except access.AccessError as e:self.respond(e.status,{'error':str(e)});return True
        module='journey';family=None
        if url.startswith('/api/invoice-verification'):module='verification'
        elif access.modules_for(url,method):family=access.modules_for(url,method);module=family[0]   # 1C95: Quote Data, Work Orders, Packing List, Deliveries
        elif url.startswith('/api/quotation-') or url.startswith('/api/local/outlook-'):module='quotation'
        elif url.startswith('/api/fee-mapping'):module='master' if method!='GET' else 'journey'   # 1C58: Master List → Fee Name Mapping (reading: anyone who sees the fee records)
        elif url.startswith('/api/supplier/'):module='supplier'
        elif url.startswith('/api/invoice/') or url.startswith('/api/pdf-library/'):module='invoice'
        elif url.startswith('/api/land/') or url.startswith('/api/excel-library/'):module='excel'
        elif url.startswith('/api/assistant'):module='assistant'
        elif url.startswith('/api/insights/'):module='insights'
        elif url.startswith('/api/audit/'):module='manage'
        elif url.startswith('/api/extract'):module='invoice'
        elif url.startswith('/api/state'):module='manage' if method!='GET' else 'journey'
        elif url.startswith('/api/') and url not in ('/api/health','/api/supplier/health'):module='journey'
        # 1C26: the big-upload pieces and scan progress belong to whichever page uses them (signed in + CSRF is enough)
        # 1C91: so do your own Approvals notices — reading them and marking them read touch only your own notices
        # (they fell under Journey, and a new User account has Journey "view": the bell could never be cleared)
        if url.startswith('/api/') and url not in ('/api/health','/api/ocr/status','/api/scan/progress','/api/notifications','/api/notifications/read') and not url.startswith('/api/upload/'):
            level='edit' if method in ('POST','PUT','PATCH','DELETE') else 'view'
            # Asking Ask AI a question changes no data; "view" access is enough.
            if module=='assistant' and url in ('/api/assistant','/api/assistant/status'):level='view'
            # V1C22: an automatic road-distance estimate changes no fee; typed distances still need edit (checked below)
            if url=='/api/road-km' and method=='POST':level='view'
            # 1C77: opening a saved packing list reads it (and plans it against the others) — nothing is changed; a reader may open it
            if url=='/api/quotation-board/packing-list/open' and method=='POST':level='view'
            # 1C79: the AI check of which packages can go together changes nothing (the plan is saved on its own)
            if url=='/api/quotation-board/packing-list/combine-ai' and method=='POST':level='view'
            if url=='/api/quotation-board/packing-list/load-ai' and method=='POST':level='view'   # 1C82: reads a plan, saves nothing
            # 1C80: comparing a list just read with a saved one (what changed since that draft) changes nothing
            if url=='/api/quotation-board/packing-list/drafts/diff' and method=='POST':level='view'
            # 1C52: reviewing changes nothing but the review itself — the Review right with view access is enough
            # (the workflow handlers below still ask for edit access for every other step)
            if method=='POST' and access.can_review(user) and (re.fullmatch(r'/api/(?:quotation-workorders|quotation-trips|quote-records)/[a-fA-F0-9-]{36}/review',url)
                    or re.fullmatch(r'/api/quotation-board/[a-fA-F0-9-]{36}/management-decision',url) or re.fullmatch(r'/api/invoice-verification/[a-fA-F0-9-]{36}/workflow',url)):
                level='view'
            if method=='POST' and user.get('role')=='coo' and re.fullmatch(r'/api/invoice-verification/[a-fA-F0-9-]{36}/workflow',url):level='view'   # 1D85: the last approval is the COO's
            # 1C69: a manager's / COO's tick on a fee changes no content — view access is enough (the role is checked there)
            if method=='POST' and re.fullmatch(r'/api/quotation-board/[a-fA-F0-9-]{36}/fee-tick',url):level='view'
            if method=='POST' and url=='/api/quotation-board/fee-kinds':level='view'   # 1C73: reads the sections, saves nothing
            if method=='POST' and url=='/api/quotation-history/batch':level='view'   # 1D21: earlier prices of the fees on screen, saves nothing
            if method=='POST' and url=='/api/quote-data/export':level='view'   # 1D19: lays out what the page shows, saves nothing
            # 1D21: a job as an Excel file, the earlier jobs like a request, saved packing lists side by side: reading, nothing is saved
            if method=='POST' and url in ('/api/quotation-board/export-excel','/api/quotation-trips/similar','/api/quotation-board/packing-list/compare','/api/quotation-board/packing-list/insight'):level='view'
            if not access.allowed_any(user,family or (module,),level):
                name=access.MODULE_NAME.get(module,module)
                self.respond(403,{'error':('Your account can open '+name+' but not change it' if level=='edit' and access.allowed(user,module,'view') else 'Your account is not authorized for '+name+' ('+level+')')});return True
        if url.endswith('/management-decision'):
            # Backend checks actual authenticated actor, not a UI-selected role.
            pass
        return False

    def _auth_api_safe(self, method, url):
        """Return a JSON error rather than dropping the HTTP connection on DB failures.

        Do not expose connection strings, credentials or SQL internals to clients.
        Detailed server exceptions remain in the local console for diagnosis.
        """
        # Auth endpoints bypass the normal application permission gate. Protect
        # public bootstrap/login/reset/verification routes from cross-site form
        # submissions, including when there is no existing login session.
        if method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            fetch_site = self.headers.get('Sec-Fetch-Site', '').lower()
            if not _same_origin(self.headers) or fetch_site == 'cross-site':
                return self.respond(403, {'error': 'Cross-origin account changes are not allowed'})
        try:
            return self._auth_api(method, url)
        except (db.OperationalError, ConnectionError, TimeoutError, OSError) as exc:
            import logging
            logging.exception('Auth backend unavailable: %s %s', method, url)
            return self.respond(503, {'error': 'The database did not answer just now. Nothing was changed — please try again in a moment.'})
        except Exception:
            import logging
            logging.exception('Unexpected auth failure: %s %s', method, url)
            return self.respond(500, {'error': 'The server hit an unexpected error, so this was not confirmed. Please try again; if it happens again, tell the administrator the time it happened.'})

    def _auth_api(self,method,url):
        if url=='/api/auth/status' and method=='GET':
            return self.respond(200,{'setupRequired':access.needs_setup(DB),'mailConfigured':email_delivery.configured(),'signupMail':email_delivery.configured() or supabase_auth.enabled()})
        if url=='/api/auth/setup' and method=='POST':
            if not access.needs_setup(DB):return self.respond(409,{'error':'Setup already completed'})
            # First administrator is bootstrap-only, on localhost and without a default password.
            data=self._read_auth_json()
            if data is None:return
            try:
                access.create_user(DB,data.get('username'),data.get('displayName'),data.get('password'),'admin',bootstrap=True)
                token,csrf=access.authenticate(DB,data['username'],data['password'])
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
            return self._set_session(token,csrf)
        if url=='/api/auth/login' and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:token,csrf=access.authenticate(DB,data.get('username'),data.get('password'))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
            return self._set_session(token,csrf)
        if url=='/api/auth/register' and method=='POST':
            if not _same_origin(self.headers):
                return self.respond(403,{'error':'Cross-origin registration is not allowed'})
            data=self._read_auth_json()
            if data is None:return
            try:return self.respond(201,access.register_request(DB,data.get('email'),data.get('displayName'),data.get('password'),data.get('confirmPassword'),base=self._base_url()))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
            except email_delivery.MailError as e:return self.respond(503,{'error':str(e)})
        if url=='/api/auth/verify-email' and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:return self.respond(200,access.verify_registration_email(DB,data.get('trackingCode'),data.get('code')))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        if url=='/api/auth/resend-verification' and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:return self.respond(200,access.resend_registration_code(DB,data.get('trackingCode')))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
            except email_delivery.MailError as e:return self.respond(503,{'error':str(e)})
        if url=='/api/auth/registration-status' and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:return self.respond(200,access.registration_status(DB,data.get('trackingCode')))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        if url=='/api/auth/forgot-password' and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            # Always respond identically, including when the username does not exist.
            if not access.reset_mail_ready():return self.respond(503,{'error':'Automatic email is not configured. Ask an administrator to configure SMTP.'})
            try:access.request_password_reset(DB,data.get('email'),base=self._base_url())
            except email_delivery.MailError as exc:print('Password reset e-mail not sent:',str(exc)[:200])  # Do not reveal whether this account exists (the reason is in the black window and User Management → Recent e-mails)
            return self.respond(200,{'ok':True,'message':'If this e-mail belongs to an active account, a six-digit code is on its way (subject “BoilerMech · your one-time code”). Nothing after 2 minutes? Look in Junk / Other, or ask your administrator for a code (User Management → Reset code).'})
        if url=='/api/auth/reset-password' and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:access.reset_password_with_code(DB,data.get('email'),data.get('code'),data.get('password'))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
            return self.respond(200,{'ok':True,'message':'Password changed. Sign in with your new password.'})
        # V1C22: the invitation page (public: the link in the e-mail is the proof)
        if url in ('/api/auth/invitation-info','/api/auth/accept-invitation') and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:
                if url=='/api/auth/invitation-info':return self.respond(200,access.invitation_info(DB,data.get('token')))
                return self.respond(201,access.accept_invitation(DB,data.get('token'),data.get('password'),data.get('confirmPassword')))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        user=self._current_user()
        if not user:return self.respond(401,{'error':'Sign in required'})
        if url=='/api/auth/me' and method=='GET':
            return self.respond(200,{'user':{k:v for k,v in user.items() if not k.startswith('_')},'csrf':user['_csrf_hash'],'defaults':access.ROLE_DEFAULTS,'canManageUsers':access.can_manage_users(user)})
        if url=='/api/auth/profile' and method=='GET':
            try:return self.respond(200,{'user':access.get_profile(DB,user['id'])})
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        if url in ('/api/auth/profile','/api/auth/change-password') and method=='POST':
            try:
                access.check_csrf(user,self.headers.get('X-BM-CSRF',''))
                data=self._read_auth_json()
                if data is None:return
                token=access.token_from_cookie(self.headers.get('Cookie',''))
                if url=='/api/auth/profile':
                    return self.respond(200,{'user':access.update_profile(DB,user['id'],token,data)})
                access.change_password(DB,user['id'],token,data)
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
            return self._clear_session_cookie()
        if url=='/api/auth/logout' and method=='POST':
            try:access.check_csrf(user,self.headers.get('X-BM-CSRF',''))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
            access.revoke(DB,access.token_from_cookie(self.headers.get('Cookie','')))
            return self._clear_session_cookie()
        if not access.can_manage_users(user):return self.respond(403,{'error':'User management permission required'})
        if method in ('POST','DELETE'):
            try:access.check_csrf(user,self.headers.get('X-BM-CSRF',''))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        if url=='/api/auth/mail-templates' and method=='GET':
            # V1C·16: the designed e-mails — previews of what the app sends, and the Supabase Authentication templates
            import email_templates
            return self.respond(200,{'supabase':email_templates.supabase_templates(),
                'previews':{'notice':email_templates.notice('Mr Tan','Invoice review INV-2611/045 — waiting for your check',
                    'Invoice review: INV-2611/045\nSupplier: Example Haulage Sdn Bhd\nProject: MP0815\nAmount: RM 4,820.00\nStep: Manager Review\nBy: Aisyah',
                    self._base_url()+'/index.html'),'code':email_templates.code('482913','registration')}})
        if url=='/api/auth/mail-log' and method=='GET':
            return self.respond(200,{'log':email_delivery.mail_log(60)})   # V1C·20: every e-mail sent or failed (no codes, no bodies)
        if url=='/api/auth/mail-settings' and method=='GET':
            import supabase_email_setup
            return self.respond(200,{**email_delivery.public_settings(),'supabaseProject':supabase_email_setup.project_ref()})
        if url=='/api/auth/mail-settings' and method=='POST':
            try:return self.respond(200,email_delivery.save_settings(self._json_body(4096)))
            except email_delivery.MailError as e:return self.respond(422,{'error':str(e)})
            except (ValueError,TypeError,json.JSONDecodeError):return self.respond(400,{'error':'Invalid settings'})
        # 1C97: the company's PDFs in OneDrive (backend/onedrive_store.py) — administrators only
        if url.startswith('/api/auth/storage-'):
            import onedrive_store
            if user.get('role')!='admin':return self.respond(403,{'error':'Only an administrator can change where the PDFs are kept'})
            try:
                if url=='/api/auth/storage-settings' and method=='GET':return self.respond(200,onedrive_store.status(ROOT))
                if url=='/api/auth/storage-settings' and method=='POST':
                    name=onedrive_store.connect(self._json_body(4096).get('flowUrl'))
                    return self.respond(200,dict(onedrive_store.status(ROOT),test=name))
                if url=='/api/auth/storage-move' and method=='POST':
                    self._json_body(256);onedrive_store.start_moving()
                    return self.respond(200,onedrive_store.move_batch(ROOT))
                if url=='/api/auth/storage-clean' and method=='POST':
                    self._json_body(256);return self.respond(200,onedrive_store.clean_batch(ROOT))
            except onedrive_store.OneDriveError as e:return self.respond(422,{'error':str(e)})
            except (ValueError,TypeError,json.JSONDecodeError):return self.respond(400,{'error':'Invalid settings'})
        if url=='/api/auth/mail-test' and method=='POST':
            try:
                to=str(self._json_body(1024).get('to') or user.get('email') or '').strip()
                if not access.valid_email(to,raise_error=False):return self.respond(422,{'error':'Enter the e-mail address to send the test to.'})
                import email_templates
                c=email_delivery.public_settings()
                how='Microsoft 365 (Graph)' if c['mode']=='graph' else 'Power Automate' if c['mode']=='flow' else (c['host']+' : '+c['port'])
                email_delivery.send_notice(to,'BoilerMech · your e-mail works',
                    'This is a test from BoilerMech. Approval notifications for AI Verification and Quotation will arrive like this.\nSent through: '+how+'\nSender: '+c['from'],
                    email_templates.layout('Your BoilerMech e-mail works','Approval notifications for AI Verification and Quotation will arrive like this one.',
                        rows=(('Sent through',how),('Sender',c['from']),('Sent to',to)),
                        button=('Open BoilerMech',(c.get('link') or self._base_url())+'/index.html') if (c.get('link') or self._base_url()) else None,
                        note='Nothing else to do: from now on every approval step is e-mailed to the people who must act.',eyebrow='Test e-mail',preheader='BoilerMech e-mail works'),kind='test')
                return self.respond(200,{'sent':to})
            except email_delivery.MailError as e:return self.respond(503,{'error':str(e)})
            except (ValueError,TypeError,json.JSONDecodeError):return self.respond(400,{'error':'Enter the e-mail address to send the test to.'})
        if url=='/api/auth/mail-samples' and method=='POST':
            # V1C·21: one of every e-mail BoilerMech sends, to one address — which ones arrive shows what a company
            # mail filter holds back. Real layouts and subjects; the number in the sign-in help e-mail opens nothing.
            try:
                to=str(self._json_body(1024).get('to') or user.get('email') or '').strip()
                if not access.valid_email(to,raise_error=False):return self.respond(422,{'error':'Enter the e-mail address to send the samples to.'})
                return self.respond(200,{'to':to,'results':mail_samples(to,user,self._base_url())})
            except (ValueError,TypeError,json.JSONDecodeError):return self.respond(400,{'error':'Enter the e-mail address to send the samples to.'})
        if url=='/api/auth/supabase-email' and method=='POST':
            # V1C·17: Supabase Authentication e-mails set up from here: same mail account, BoilerMech templates, Site URL
            import supabase_email_setup
            try:
                req=self._json_body(2048)
                return self.respond(200,supabase_email_setup.apply(req.get('token'),include_smtp=req.get('smtp',True) is not False))
            except supabase_email_setup.SetupError as e:return self.respond(422,{'error':str(e)})
            except (ValueError,TypeError,json.JSONDecodeError):return self.respond(400,{'error':'Paste the Supabase access token.'})
        # V1C22: invitations — the administrator gives e-mail, name and role; the person chooses the password
        if url=='/api/auth/invitations' and method=='GET':
            return self.respond(200,{'invitations':access.list_invitations(DB)})
        if url=='/api/auth/invitations' and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:return self.respond(201,access.create_invitation(DB,data.get('email'),data.get('displayName'),data.get('role','user'),data.get('permissions'),user['id'],base=self._base_url()))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        inv_action=re.fullmatch(r'/api/auth/invitations/(\d+)/(resend|cancel)',url)
        if inv_action and method=='POST':
            try:
                if inv_action.group(2)=='resend':return self.respond(200,access.resend_invitation(DB,int(inv_action.group(1)),user['id'],base=self._base_url()))
                return self.respond(200,access.cancel_invitation(DB,int(inv_action.group(1)),user['id']))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        # V1C22: Supabase → Authentication → Users kept the same as the BoilerMech accounts
        if url=='/api/auth/supabase-users' and method=='GET':
            import supabase_admin
            pend=[r.get('email') for r in access.list_registration_requests(DB) if r.get('status')=='pending']
            return self.respond(200,supabase_admin.compare(access.list_users(DB),pend))
        if url=='/api/auth/supabase-users/sync' and method=='POST':
            import supabase_admin
            if user.get('role')!='admin':return self.respond(403,{'error':'Only an administrator can synchronise Supabase users'})
            try:
                pend=[r.get('email') for r in access.list_registration_requests(DB) if r.get('status')=='pending']
                return self.respond(200,supabase_admin.sync(access.list_users(DB),pend))
            except supabase_admin.AdminError as e:return self.respond(422,{'error':str(e)})
        if url=='/api/auth/supabase-users/remove' and method=='POST':
            import supabase_admin
            if user.get('role')!='admin':return self.respond(403,{'error':'Only an administrator can remove Supabase users'})
            data=self._read_auth_json()
            if data is None:return
            mail=str(data.get('email') or '').strip().lower()
            if any(str(u.get('email') or u.get('username') or '').lower()==mail for u in access.list_users(DB)):
                return self.respond(409,{'error':'This e-mail has a BoilerMech account — delete the account in BoilerMech instead'})
            try:return self.respond(200,{'ok':True,'result':supabase_admin.delete_user(mail)})
            except supabase_admin.AdminError as e:return self.respond(422,{'error':str(e)})
        if url=='/api/auth/registration-requests' and method=='GET':
            return self.respond(200,{'requests':access.list_registration_requests(DB)})
        registration_action=re.fullmatch(r'/api/auth/registration-requests/(\d+)/(approve|reject)',url)
        if registration_action and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:
                return self.respond(200,access.decide_registration(DB,int(registration_action.group(1)),user['id'],registration_action.group(2),data.get('role','user'),data.get('permissions'),data.get('note',''),identity_confirmed=data.get('identityConfirmed') is True))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        if url=='/api/auth/password-reset-requests' and method=='GET':
            return self.respond(200,{'requests':access.pending_reset_requests(DB)})
        match_reset=re.fullmatch(r'/api/auth/users/(\d+)/reset-code',url)
        if match_reset and method=='POST':
            try:return self.respond(200,access.issue_reset_code(DB,int(match_reset.group(1)),user['id']))
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        if url=='/api/auth/users' and method=='GET':
            return self.respond(200,{'users':access.list_users(DB),'defaults':access.ROLE_DEFAULTS})
        if url=='/api/auth/users' and method=='POST':
            data=self._read_auth_json()
            if data is None:return
            try:
                created=access.create_user(DB,data.get('username') or data.get('email'),data.get('displayName'),data.get('password'),data.get('role','user'),data.get('permissions'),email=data.get('email'),actor_id=user['id'],active=data.get('active',True))
                return self.respond(201,{'user':created})
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        match=re.fullmatch(r'/api/auth/users/(\d+)',url)
        if match:
            try:
                if method=='DELETE':return self.respond(200,access.delete_user(DB,int(match.group(1)),user['id']))
                if method=='POST':
                    data=self._read_auth_json()
                    if data is None:return
                    return self.respond(200,{'user':access.update_user(DB,int(match.group(1)),data,user['id'])})
            except access.AccessError as e:return self.respond(e.status,{'error':str(e)})
        return self.respond(404,{'error':'Unknown authentication route'})

    def _read_auth_json(self):
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=16384:raise ValueError('Invalid JSON request size')
            data=json.loads(self.rfile.read(n).decode('utf-8'))
            if not isinstance(data,dict):raise ValueError('JSON object required')
            return data
        except (ValueError,TypeError,UnicodeDecodeError,json.JSONDecodeError) as e:
            self.respond(400,{'error':str(e)});return None

    def _set_session(self,token,csrf):
        blob=json.dumps({'ok':True}).encode()
        self.send_response(200)
        self.send_header('Set-Cookie','bm_session='+token+_cookie_flags(self.headers)+'; Max-Age='+str(access.SESSION_SECONDS))
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(blob)))
        self.end_headers();return self.wfile.write(blob)

    def _clear_session_cookie(self):
        blob=b'{"ok":true}'
        self.send_response(200)
        self.send_header('Set-Cookie','bm_session='+_cookie_flags(self.headers)+'; Max-Age=0')
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(blob)))
        self.end_headers()
        return self.wfile.write(blob)

    # Public-facing hardening: NEVER serve arbitrary files from the program root.
    # In particular .env.postgres, XLSX evidence, source PDFs, private JSON, and
    # directory listings are not web assets, even for a signed-in account.
    _PUBLIC_STATIC_EXTENSIONS = frozenset(('.html', '.js', '.css', '.png', '.jpg', '.jpeg', '.svg', '.ico', '.woff', '.woff2', '.webmanifest'))

    def send_head(self):
        from urllib.parse import unquote
        requested = unquote(urlsplit(self.path).path)
        if requested == '/':
            requested = '/index.html'
            self.path = '/index.html'
        # Only top-level assets with an explicitly allowed extension may be served.
        # A second layer blocks application data exposed as generated JavaScript.
        if (not requested.startswith('/') or '/' in requested[1:]
                or '\\' in requested or '..' in requested
                or (Path(requested).suffix.lower() not in self._PUBLIC_STATIC_EXTENSIONS
                    and requested != '/BoilerMech_Blank_Supplier_Quotation.xlsx')):   # 1C26: the blank quotation download
            self.send_error(403, 'Private or unsupported file'); return None
        if requested.lower().endswith('.html'):
            # 1C55: the page's scripts and styles get their content hash (see hash_asset_refs)
            fp=self.translate_path(self.path)
            if os.path.isfile(fp):
                try:body=hash_asset_refs(Path(fp).read_text(encoding='utf-8'),os.path.dirname(fp)).encode('utf-8')
                except (OSError,UnicodeDecodeError):body=None
                if body is not None:
                    self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8')
                    self.send_header('Content-Length',str(len(body)));self.end_headers()
                    return io.BytesIO(body)
        return super().send_head()

    def do_HEAD(self):
        if self._auth_gate('GET',urlsplit(self.path).path):return
        return super().do_HEAD()

    def do_DELETE(self):
        url=urlsplit(self.path).path
        if url.startswith('/api/auth/'):return self._auth_api_safe('DELETE',url)
        if self._auth_gate('DELETE',url):return
        wd=re.fullmatch(r'/api/quotation-workorders/([a-fA-F0-9-]{36})',url)
        if wd:
            import workorders
            u=self._current_user()
            if u['role'] not in ('admin','coo') and not access.allowed(u,'workorder','edit'):return self.respond(403,{'error':'Work Orders Edit access is required'})
            try:return self.respond(200,workorders.delete(wd.group(1),u))
            except workorders.Conflict as exc:return self.respond(409,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
        tm=re.fullmatch(r'/api/quotation-trips/([a-fA-F0-9-]{36})',url)
        if tm:
            import trip_requests
            u=self._current_user()
            if u['role'] not in ('admin','coo') and not access.allowed_any(u,('quotation','quotedata'),'edit'):return self.respond(403,{'error':'Quotation Edit access required'})
            try:return self.respond(200,trip_requests.delete(tm.group(1),u))
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
        vm=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})',url)
        if vm:
            try:return self.respond(200,verification.delete_review(vm.group(1),self._current_user()))
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
        gm=re.fullmatch(r'/api/journey-guide/(\d{2})',url)
        if gm:
            # V164A: reset a stage guide override to the shipped default (Journey edit + manager / COO / admin).
            import journey_guide
            if self._current_user().get('role') not in journey_guide.EDIT_ROLES:return self.respond(403,{'error':'Only a manager, COO or administrator can change stage guides'})
            try:return self.respond(200,journey_guide.reset(gm.group(1),actor=self._current_user()))
            except journey_guide.GuideError as exc:return self.respond(400,{'error':str(exc)})
        pm=re.fullmatch(r'/api/quotation-board/packing-list/history/([a-fA-F0-9-]{36})',url)
        if pm:
            import packing_history
            try:
                out=packing_history.delete(pm.group(1),actor=self._current_user())
                try:
                    import packing_photos;packing_photos.drop(pm.group(1))   # 1C77: its photo record goes with it
                except Exception:pass
                return self.respond(200,out)
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
            except packing_history.HistoryError as exc:return self.respond(400,{'error':str(exc)})
        m=re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})',url)
        if not m:return self.respond(404,{'error':'Unknown route'})
        if not access.allowed(self._current_user(),'quotation','edit'):return self.respond(403,{'error':'Your account can look at jobs but not change them'})
        try:
            before=quotation_board.get_doc(m.group(1),include_source=False)
            no=quotation_board.why_not_delete(before,self._current_user())   # 1D48: each person only his own jobs
            if no:return self.respond(403,{'error':no})
            out=quotation_board.delete_doc(m.group(1),actor=self._current_user())
            # 1C65: the request it was made for no longer points to it (to a revision of it when there is one)
            tid=str((before.get('meta') or {}).get('tripId') or '')
            try:
                import trip_requests
                others=[(x['id'],x.get('quotationNumber','')) for x in quotation_board.list_docs() if tid and x.get('tripId')==tid and x['id']!=m.group(1)]
                trip_requests.quotation_deleted(m.group(1),out.get('quotationNumberReleased',''),self._current_user(),others)
            except Exception:pass
            return self.respond(200,out)
        except quotation_board.QuotationConflict as exc:return self.respond(409,{'error':str(exc)})
        except KeyError as exc:return self.respond(404,{'error':str(exc)})
    # 1C63 · the driver link: one delivery's photos and times, without an account, nothing else of the system
    _DRIVER_FILES={'/driver.js':('driver.js','application/javascript; charset=utf-8'),'/driver.css':('driver.css','text/css; charset=utf-8')}
    def _driver(self,method,url):
        """True when this request was the driver page's (answered here, before the sign-in gate)."""
        if not (url.startswith('/driver/') or url.startswith('/api/driver/') or url in self._DRIVER_FILES):return False
        import deliveries
        # 1C63: the phone is known by a random key in a cookie of its own; a link works on the first phone that opens it
        from http.cookies import SimpleCookie
        jar=SimpleCookie()
        try:jar.load(self.headers.get('Cookie','') or '')
        except Exception:pass
        device=jar['bm_drv'].value if 'bm_drv' in jar else ''
        new_device=None
        ua=self.headers.get('User-Agent','')[:300]
        def staff():
            try:return bool(self._current_user())
            except Exception:return False
        def plain(code,body,kind):
            self.send_response(code);self._bm_no_cache_sent=True
            if new_device:
                https=(self.headers.get('X-Forwarded-Proto','').split(',')[0].strip()=='https' and TRUST_PROXY) or os.environ.get('BM_SECURE_COOKIES')=='1'
                self.send_header('Set-Cookie','bm_drv=%s; Path=/; Max-Age=%d; HttpOnly; SameSite=Lax%s'%(new_device,100*86400,'; Secure' if https else ''))
            self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Robots-Tag','noindex, nofollow')
            self.send_header('X-Frame-Options','DENY');self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers();self.wfile.write(body)
        web=Path(__file__).resolve().parent/'web'
        if method=='GET' and url in self._DRIVER_FILES:
            f,kind=self._DRIVER_FILES[url]
            try:return plain(200,(web/f).read_bytes(),kind) or True
            except OSError:return self.respond(404,{'error':'Not found'}) or True
        m=re.fullmatch(r'/driver/([A-Za-z0-9_-]{30,64})/?',url)
        if m and method=='GET':
            if not re.fullmatch(r'[A-Za-z0-9_-]{30,64}',device or ''):
                import secrets as _secrets
                new_device=_secrets.token_urlsafe(32)
            try:return plain(200,(web/'driver.html').read_bytes(),'text/html; charset=utf-8') or True
            except OSError:return self.respond(404,{'error':'Not found'}) or True
        m=re.fullmatch(r'/api/driver/([A-Za-z0-9_-]{30,64})(/.*)?',url)
        if not m:return self.respond(404,{'error':'Not found'}) or True
        tok,rest=m.group(1),m.group(2) or ''
        stopped={'error':'This link is no longer active — ask BoilerMech for a new one.','stopped':True}
        # a signed-in BoilerMech person sees the page as the driver does, without taking the phone's place, and sends nothing
        # 1C63: the link itself always asks the name and phone number — also in a browser signed in to BoilerMech (the
        # office may open it on the driver's phone or hand it on); only "See what the driver sees" (…?preview=1) previews
        preview=staff() and (parse_qs(urlsplit(self.path).query).get('preview') or [''])[0]=='1'
        if preview and method=='POST':return self.respond(403,{'error':'This is a preview of what the driver sees — nothing is sent from here.','preview':True}) or True
        try:
            if method=='GET' and rest=='':
                live=(parse_qs(urlsplit(self.path).query).get('live') or [''])[0]=='1'
                return self.respond(200,deliveries.driver_view(tok,device,ua,preview,touch=not live)) or True
            if method=='GET' and rest=='/probe.css':   # 1C63: the office page checks that this server opens the link (no data)
                deliveries.driver_probe(tok);plain(200,b'/* ok */','text/css; charset=utf-8');return True
            pm=re.fullmatch(r'/photo/([a-f0-9]{12})',rest)
            if method=='GET' and pm:
                q=parse_qs(urlsplit(self.path).query)
                meta,kind,blob=deliveries.driver_photo_bytes(tok,pm.group(1),thumb=(q.get('thumb') or [''])[0]=='1',device=device,ua=ua,preview=preview)
                plain(200,blob,kind);return True
            if method=='POST' and rest=='/photo':
                n=int(self.headers.get('Content-Length','0') or 0)
                if not 0<n<=deliveries.MAX_FILE:return self.respond(413,{'error':'A photo or PDF must be under 8 MB'}) or True
                hd=lambda k:unquote(self.headers.get(k,'') or '')
                return self.respond(200,deliveries.driver_photo(tok,self.rfile.read(n),hd('X-Step'),hd('X-Original-Filename'),hd('X-Taken-At'),self._base_url(),device,ua)) or True
            dm=re.fullmatch(r'/photo/([a-f0-9]{12})/delete',rest)
            if method=='POST' and dm:return self.respond(200,deliveries.driver_remove(tok,dm.group(1),device,ua)) or True
            if method=='POST' and rest=='/sign-in':
                req=self._json_body(2000)
                return self.respond(200,deliveries.driver_sign_in(tok,str(req.get('name') or ''),str(req.get('phone') or ''),device,ua)) or True
            if method=='POST' and rest=='/note':   # 1C64: a note from the driver
                req=self._json_body(8000)
                return self.respond(200,deliveries.driver_note(tok,str(req.get('text') or ''),str(req.get('cid') or ''),self._base_url(),device,ua)) or True
            nm=re.fullmatch(r'/note/([a-f0-9]{12})/delete',rest)
            if method=='POST' and nm:return self.respond(200,deliveries.driver_note_remove(tok,nm.group(1),device,ua)) or True
            if method=='POST' and rest=='/time':
                req=self._json_body(4000)
                return self.respond(200,deliveries.driver_time(tok,str(req.get('key') or ''),req.get('value'),req.get('loc'),self._base_url(),device,ua,off=req.get('off') is True)) or True
            return self.respond(404,{'error':'Not found'}) or True
        except deliveries.LinkOtherPhone as exc:
            if str(exc)=='nocookie':return self.respond(403,{'error':'This page needs cookies to know your phone — allow cookies for this site, then open the link again.','otherPhone':True,'cookies':True}) or True
            return self.respond(403,{'error':'This link is already in use on another phone. Only the driver it was sent to can use it.','otherPhone':True}) or True
        except deliveries.LinkNeedsSignIn:
            return self.respond(401,{'error':'Type your name and phone number to open this delivery.','signIn':True}) or True
        except deliveries.LinkSignInLocked:
            return self.respond(429,{'error':'Too many wrong numbers. Wait 15 minutes, or ask BoilerMech to send the link again.','locked':True}) or True
        except deliveries.LinkStopped:
            if rest=='/probe.css':plain(410,b'/* stopped */','text/css; charset=utf-8');return True
            return self.respond(410,stopped) or True
        except PermissionError as exc:return self.respond(403,{'error':str(exc)[:200]}) or True
        except KeyError:return self.respond(404,{'error':'Not found'}) or True
        except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)[:200]}) or True
        except deliveries.Conflict as exc:return self.respond(409,{'error':str(exc)[:200]}) or True

    # 1D30 · the supplier's link: one form for its prices, without an account, nothing else of the system
    _PRICE_FILES={'/price_form.js':'application/javascript; charset=utf-8','/price_form.css':'text/css; charset=utf-8'}
    def _price_link(self,method,url):
        """True when this request was the supplier form's (answered here, before the sign-in gate)."""
        if not (url.startswith('/price/') or url.startswith('/api/price/') or url in self._PRICE_FILES):return False
        import price_requests
        web=Path(__file__).resolve().parent/'web'
        def plain(code,body,kind):
            self.send_response(code);self._bm_no_cache_sent=True
            self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Robots-Tag','noindex, nofollow')
            self.send_header('X-Frame-Options','DENY');self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers();self.wfile.write(body)
        if url in self._PRICE_FILES and method=='GET':
            try:return plain(200,(web/url[1:]).read_bytes(),self._PRICE_FILES[url]) or True
            except OSError:return self.respond(404,{'error':'Not found'}) or True
        if method=='GET' and re.fullmatch(r'/price/[A-Za-z0-9_-]{30,64}/?',url):
            try:return plain(200,(web/'price_form.html').read_bytes(),'text/html; charset=utf-8') or True
            except OSError:return self.respond(404,{'error':'Not found'}) or True
        m=re.fullmatch(r'/api/price/([A-Za-z0-9_-]{30,64})(/file|/decline)?',url)
        if not m or method not in ('GET','POST'):return self.respond(404,{'error':'Not found'}) or True
        tok=m.group(1)
        try:
            if method=='GET' and not m.group(2):
                try:ours=bool(self._current_user())
                except Exception:ours=False
                return self.respond(200,{**price_requests.public(tok,look=ours),'ours':ours}) or True
            if method!='POST':return self.respond(404,{'error':'Not found'}) or True
            if not _same_origin(self.headers) or self.headers.get('Sec-Fetch-Site','').lower()=='cross-site':return self.respond(403,{'error':'Open the link itself to fill in the form'}) or True
            if m.group(2)=='/decline':
                seen,rec=price_requests.decline(tok,self._json_body(4000))
                if not rec['again']:self._price_news(rec,'declined',None)
                return self.respond(200,seen) or True
            if m.group(2):
                n=int(self.headers.get('Content-Length','0') or 0)
                if not 0<n<=price_requests.MAX_FILE:return self.respond(413,{'error':'The file must be under 4 MB'}) or True
                return self.respond(200,{'file':price_requests.add_file(tok,self.rfile.read(n),unquote(self.headers.get('X-Original-Filename','') or ''))}) or True
            seen,rec=price_requests.answer(tok,self._json_body(120000))
            if not rec['again']:self._price_news(rec,'answered',None)
            return self.respond(200,seen) or True
        except price_requests.LinkClosed as exc:return self.respond(410,{'error':'This link is no longer active. Please ask BoilerMech for a new one.' if str(exc)=='stopped' else 'The last day to answer is over. Please contact BoilerMech.','closed':str(exc)}) or True
        except KeyError:return self.respond(404,{'error':'This link is not right. Please check that you copied all of it.'}) or True
        except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)[:300]}) or True
    def _price_news(self,rec,stage,user):
        import price_requests
        a=rec.get('answer') or {};who=rec.get('supplier') or a.get('company') or 'A supplier';route=f"{rec['origin']} → {rec['destination']}"
        t=price_requests.total(a,rec['load']);money=' + '.join(f"{'RM' if k=='MYR' else k} {f+s:,.2f}" for k,(f,s) in t.items())
        by=str((user or {}).get('displayName') or (user or {}).get('username') or '')
        title={'answered':(f'{who} sent its prices' if rec.get('first') else f'{who} changed its prices'),'approved':f'Prices of {who} approved','rejected':f'Prices of {who} turned down','returned':f'Prices sent back to {who}','declined':f'{who} cannot quote this'}[stage]
        note={'returned':rec.get('note'),'rejected':rec.get('decisionNote'),'declined':rec.get('declineNote')}.get(stage)
        body='\n'.join(x for x in (f"Price request: {rec['no']} · {route}",price_requests.load_words(rec['load']),('Total: '+money if money else '' if stage=='declined' else 'It sent its quotation as a file'),(f"Quotation: {rec.get('recordNo')} in Quote Data" if stage=='approved' and rec.get('recordNo') else ''),(f'By: {by}' if by else ''),(f'Note: {note}' if note else '')) if x)
        workflow_notify.price_event(rec,stage,title,body,actor=user,base_url=self._base_url(),database=DB)
    def _price_requests_api(self,method,url,user):
        """/api/price-requests: ask suppliers for a price, and decide on what they send (Quote Data access; deciding: the Approve right)."""
        import price_requests as pr, quote_records
        edit=access.allowed(user,'quotedata','edit');decide=edit and access.can_approve(user)
        one=lambda r:pr.shown(r,edit)
        try:
            if method=='GET':
                if url=='/api/price-requests':
                    return self.respond(200,{'requests':[one(r) for r in pr.listing()],'canEdit':edit,'canApprove':decide,'path':os.environ.get('BM_BASE_PATH','')+'/price/','base':self._base_url(),
                        'usual':{m+'|'+d:pr.usual_fees(m,d) for m in pr.MODES for d in ('','Export','Import','Domestic')}})
                if url=='/api/price-requests/suppliers':
                    q=parse_qs(urlsplit(self.path).query or '');g=lambda k:(q.get(k) or [''])[0][:160]
                    return self.respond(200,pr.suppliers(g('from'),g('to')))
                m=re.fullmatch(r'/api/price-requests/([a-fA-F0-9-]{36})(/same|/file)?',url)
                if not m:return self.respond(404,{'error':'Not found'})
                rec=pr.get(m.group(1))
                if m.group(2)=='/same':return self.respond(200,{'same':pr.same_before(rec) if rec.get('answer') else [],'known':pr.known(rec)})
                if m.group(2)=='/file':
                    f=(rec.get('answer') or {}).get('file')
                    if not f:return self.respond(404,{'error':'No file was sent'})
                    import supplier_document_import as sdi
                    blob=sdi.source_path(f['sha'],f['ext']).read_bytes()
                    kind={'.pdf':'application/pdf','.png':'image/png','.jpg':'image/jpeg','.xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}.get(f['ext'],'application/octet-stream')
                    self.send_response(200);self._bm_no_cache_sent=True
                    self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(blob)));self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','private, no-store')
                    self.send_header('Content-Disposition',('inline' if f['ext']!='.xlsx' else 'attachment')+"; filename*=UTF-8''"+url_quote(f['name']));self.end_headers()
                    return self.wfile.write(blob)
                return self.respond(200,{'request':one(rec)})
            req=self._json_body(200000)
            if url=='/api/price-requests':return self.respond(200,{'requests':[one(r) for r in pr.create(req,user)]})
            m=re.fullmatch(r'/api/price-requests/([a-fA-F0-9-]{36})/(stop|reopen|send-back|reject|approve|delete|more|change)',url)
            if not m:return self.respond(404,{'error':'Not found'})
            rid,what=m.groups();rid=rid.lower()
            if what in ('send-back','reject','approve') and not decide:return self.respond(403,{'error':'Approving prices needs the Approve right. A manager can do it, or an administrator can give it to you in User Management'})
            if what=='delete':
                if not decide and pr.get(rid).get('answer'):return self.respond(403,{'error':'The supplier has sent its prices. A manager can delete this request'})
                return self.respond(200,pr.remove(rid,user))
            if what=='more':return self.respond(200,{'requests':[one(r) for r in pr.more(rid,req,user)]})
            if what=='change':return self.respond(200,{'requests':[one(r) for r in pr.change(rid,req,user)]})
            if what=='stop':return self.respond(200,{'request':one(pr.stop(rid,user))})
            if what=='reopen':return self.respond(200,{'request':one(pr.reopen(rid,user,req.get('replyBy') or ''))})
            was=pr.get(rid)
            if what=='approve':rec=pr.approve(rid,user,req.get('fx') if isinstance(req.get('fx'),dict) else None,str(req.get('replace') or '')[:40],str(req.get('at') or '')[:40],bool(req.get('byFile')))
            elif what=='reject':rec=pr.reject(rid,req.get('note') or '',user)
            else:rec=pr.send_back(rid,req.get('note') or '',user)
            if was['status']!=rec['status']:
                self._price_news(rec,{'approve':'approved','reject':'rejected'}.get(what,'returned'),user)
                if what=='approve' and rec.get('replaced'):
                    try:self._tell_replaced('quote',quote_records.get(rec['recordId']),user)
                    except Exception:pass
            return self.respond(200,{'request':one(rec)})
        except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'\"")[:200]})
        except quote_records.Conflict as exc:return self.respond(409,{'error':str(exc)[:300]})
        except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)[:300]})

    def _history_ledger(self):
        """The fee ledger the History check compares with: the baseline fees with their overrides (read-only)."""
        baseline=load_baseline_fees();state=get_state()
        overrides=state.get('overrides') or {};archived=state.get('archived') or {}
        full=[];baseids=set()
        for record in baseline:
            key=str(record.get('id'));baseids.add(key)
            entry=overrides.get(key,record)
            if isinstance(entry,dict):full.append({**entry,'_archived':key in archived})
        for key,entry in overrides.items():
            if key not in baseids and isinstance(entry,dict):full.append({**entry,'_archived':key in archived})
        return full

    def do_GET(self):
        url=urlsplit(self.path).path
        if self._driver('GET',url) or self._price_link('GET',url):return
        if url=='/sw.js':
            # 1C39: the service worker carries the build: a new deployment (or a restart here) gives the browsers a new
            # one, which drops the scripts / styles kept from the old build. Until then those come from the browser,
            # without a call to the (billed) cloud server.
            try:
                body=(Path(__file__).resolve().parent/'web'/'sw.js').read_text(encoding='utf-8').replace('__BM_BUILD__',_SW_BUILD).encode('utf-8')
            except OSError:
                return self.respond(404,{'error':'Not found'})
            self.send_response(200);self._bm_no_cache_sent=True
            self.send_header('Content-Type','application/javascript; charset=utf-8');self.send_header('Cache-Control','no-cache')
            self.send_header('Service-Worker-Allowed','/');self.send_header('Content-Length',str(len(body)));self.end_headers()
            self.wfile.write(body);return
        if url=='/sign-in-help.html':
            # V1C·21: the address in the sign-in help e-mail (no 'password' in a link company mail filters read)
            q=urlsplit(self.path).query
            self.send_response(302);self.send_header('Location','/forgot-password.html'+('?'+q if q else ''));self.send_header('Content-Length','0');self.end_headers();return
        if url.startswith('/api/auth/'):return self._auth_api_safe('GET',url)
        if self._auth_gate('GET',url):return
        if url=='/api/upload/mode':
            # 1C26: how this server takes big files and long scans (bm_big_upload.js asks once per page)
            hosted=hosted_transfer.uploads_active()
            # 1C57: pages go in groups, one request after the other (one server copy): with Claude reading 6 at a time
            import scan_parts
            return self.respond(200,{'hosted':hosted,'parallelPages':int(os.environ.get('BM_SCAN_PARALLEL') or 3) if hosted else 0,
                                     'batchPages':scan_parts.batch_size() if hosted else 0})
        if url=='/bm_company_data.js':
            # 1C26: the company fee snapshot for the pages lives in data/ (private), only for signed-in users
            path=ROOT/'data'/'bm_company_data.js'
            try:import cloud_store;cloud_store.ensure_data(path,ROOT)   # 1C46: not downloaded at start on a cloud server
            except Exception:pass
            blob=path.read_bytes() if path.is_file() else b''
            try:
                import cloud_store as _cs
                _ph=not blob or _cs.placeholder(path)
            except Exception:_ph=not blob
            if _ph:
                # 1C58: the file is only the public placeholder here (a code-only copy, or the bucket not reachable) —
                # the audited fee records come from the database instead, so the pages never lose them
                try:recs=load_baseline_fees()
                except Exception:recs=[]
                blob=('/* BoilerMech company data: built from the database (the data file is not on this server) */\n'
                      'window.BM_RECORDS='+json.dumps(recs,ensure_ascii=False,separators=(',',':'))+';\n'
                      'window.BM_INVOICE_LABELS=window.BM_INVOICE_LABELS||{};window.BM_PROJECT_LABELS=window.BM_PROJECT_LABELS||{};'
                      'window.BM_OFFLINE_INVOICE_ADDITIONS=window.BM_OFFLINE_INVOICE_ADDITIONS||{};\n').encode('utf-8')
            self.send_response(200);self.send_header('Content-Type','application/javascript; charset=utf-8')
            self.send_header('Cache-Control','private, no-cache');self.send_header('Content-Length',str(len(blob)));self.end_headers()
            return self.wfile.write(blob)
        # Block serving source code, environment/configuration and invoice sources as static files.
        if url=='/admin.html' and not access.can_manage_users(self._current_user()):return self._no_page('User Management')
        for page,module,name in (('/invoice_verification.html','verification','AI Verification'),('/quotation_workbench.html','quotation','Jobs'),
                                 ('/quotation_packing_list.html','packing','Packing List')):
            if url==page and not access.allowed(self._current_user(),module):return self._no_page(name)
        if url=='/':self.path='/index.html';url='/index.html'
        if url=='/api/quotation-audit':
            if not access.allowed(self._current_user(),'quotation','view'):
                return self.respond(403,{'error':'Quotation permission required'})
            args=parse_qs(urlsplit(self.path).query)
            quote_id=args.get('id',[''])[0]
            return self.respond(200,{'events':audit_actor.list_events(DB,limit=100,
                            entity_type='quotation',entity_id=quote_id if quote_id else None)})
        if url in ('/api/places/search','/api/places/route'):
            # 1C38 · From / To: more places from OpenStreetMap, and the road distance between two picked places
            if not access.allowed_any(self._current_user(),access.modules_for(url,'GET')):
                return self.respond(403,{'error':'Quotation permission required'})
            import places
            q=parse_qs(urlsplit(self.path).query or '')
            g=lambda k:(q.get(k) or [''])[0][:120]
            try:
                if url=='/api/places/search':
                    near=places.point(g('near')) if g('near') else None
                    return self.respond(200,places.search(g('q'),near))
                return self.respond(200,{'route':places.route(places.point(g('from')),places.point(g('to')))})
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)[:200]})
        if url=='/api/quotation-history':
            if not access.allowed(self._current_user(),'quotation','view'):
                return self.respond(403,{'error':'Quotation history permission required'})
            args=parse_qs(urlsplit(self.path).query)
            val=lambda name:args.get(name,[''])[0][:200]
            # Read-only: use the current fee ledger, overrides, and Excel source records.
            full=self._history_ledger()
            # Fast default: in-memory ledger + overrides. The Excel database
            # traversal was performed on EVERY History click and could block for
            # a long time. Extended Excel search is explicitly opt-in.
            # V1C·20: land transport history lives mostly in the Excel transport register — a transport fee always
            # looks there too (kept in memory for 10 minutes, so a click stays quick)
            import fee_map
            transport=fee_map.classify(val('fee')).primary=='TRANSPORT'
            if val('deep')=='1' or transport:
                full.extend(_excel_land_rows())
            # 1C67: the one-line check compares with the suppliers' earlier quotations too, not only invoices (this one left out)
            try:full.extend(quotation_price_history.quote_rows(cost_history_entries(),val('docId')[:80],records=val('reviews')=='1'))
            except Exception:pass
            # 1C71: the Analysis (by km) — the invoices checked in AI Verification but not posted to Journey yet count too
            # (over time shows them), and more of the earlier trips than the one-line check needs
            if val('reviews')=='1':
                try:full.extend(quotation_price_history.review_rows(cost_history_entries()))
                except Exception:pass
            try:limit=max(5,min(int(val('limit') or 25),150))
            except ValueError:limit=25
            answer=quotation_price_history.query(full,fee=val('fee'),origin=val('origin'),destination=val('destination'),supplier=val('supplier'),uom=val('uom'),tonnage=val('tonnage'),length_ft=val('lengthFt'),container=val('container'),saved=_saved_road_km(),any_route=val('anyRoute')=='1',limit=limit)
            if val('deep')!='1' and not transport:answer['note']=str(answer.get('note') or '')+' Quick lookup excludes Excel records; use extended search for those.'
            return self.respond(200,answer)
        if url=='/api/quotation-board/lcl2026-import':
            user=self._current_user()
            if not user or user.get('role')!='admin':
                return self.respond(403,{'error':'Only Administrator may import source quotations'})
            try:
                import quotation_lcl2026_import
                return self.respond(200,quotation_lcl2026_import.status())
            except (ValueError,RuntimeError,OSError) as exc:
                return self.respond(422,{'error':str(exc)})
        if url=='/api/quotation-board/source-import':
            user=self._current_user()
            if not user or user.get('role')!='admin':
                return self.respond(403,{'error':'Only Administrator may import source quotations'})
            try:
                import quotation_reference_import
                return self.respond(200,quotation_reference_import.run(preview=True,actor=user))
            except (ValueError,RuntimeError) as exc:
                return self.respond(422,{'error':str(exc)})
        evidence_match=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})/lines/([a-fA-F0-9-]{36})/support/([a-fA-F0-9-]{36})',url)
        if evidence_match:
            try:
                filename,blob=verification.support_file(*evidence_match.groups())
                import mimetypes
                mime=mimetypes.guess_type(filename)[0] or 'application/octet-stream'
                self.send_response(200)
                self.send_header('Content-Type',mime)
                # 1D81: shown in the page (only PDF, PNG and JPEG are taken, their content is checked when they come in); it was a download without an ending
                shown=mime in ('application/pdf','image/png','image/jpeg')
                self.send_header('Content-Disposition',('inline' if shown else 'attachment')+"; filename*=UTF-8''"+url_quote(filename))
                self.send_header('Cache-Control','private, no-store')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Length',str(len(blob)))
                self.end_headers();return self.wfile.write(blob)
            except KeyError:return self.respond(404,{'error':'Evidence not found'})
            except ValueError as exc:return self.respond(422,{'error':str(exc)})
        if url=='/api/invoice-verification/journey-codes':
            if not verification.can_post_to_journey(self._current_user()):
                return self.respond(403,{'error':'Manager, COO or Admin with Verification and Journey Edit access required'})
            rid=(parse_qs(urlsplit(self.path).query).get('id') or [''])[0]
            if not rid:return self.respond(200,{'codes':verification.journey_codes()})
            try:return self.respond(200,{'codes':verification.journey_codes(),'suggest':verification.journey_suggestions(rid)})
            except KeyError:return self.respond(404,{'error':'Verification not found'})
        vsummary=re.fullmatch(r'/api/invoice-verification/quotation/([a-fA-F0-9-]{36})/(summary|suppliers)',url)
        if vsummary:   # 1D79: suppliers = who can send an invoice for the job, the fumigation's or the insurance's supplier too
            try:return self.respond(200,verification.quotation_reconciliation_summary(vsummary.group(1)) if vsummary.group(2)=='summary' else {'suppliers':verification.suppliers_for_invoice(vsummary.group(1))})
            except KeyError:return self.respond(404,{'error':'This job no longer exists — it may have been deleted'})
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)})
        if url in ('/api/invoice-verification/cost-history','/api/quotation-cost-history'):
            try:
                result=cost_history_query(urlsplit(self.path).query,quotation=url=='/api/quotation-cost-history')
                if url=='/api/quotation-cost-history' and 'latest' in result:
                    viewer=self._current_user()
                    for row in result['latest']:
                        evidence=row.get('evidence') or {}
                        row['evidence']={**evidence,
                            'pdfId':evidence.get('pdfId') if access.allowed(viewer,'invoice','view') else None,
                            'canResolvePdf':access.allowed(viewer,'invoice','view') and str(evidence.get('document','')).lower().endswith('.pdf'),
                            'excel':evidence.get('excel') and access.allowed(viewer,'excel','view')}
                return self.respond(200,result)
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)})
        if url=='/api/admin/egress':
            # 1C35: where the Supabase traffic goes — bytes the database sent back, per page / job and query, per hour
            user=self._current_user()
            if not user or user.get('role')!='admin':return self.respond(403,{'error':'Only an administrator can see the traffic report'})
            db.meter_flush()
            hours=max(1,min(336,int((parse_qs(urlsplit(self.path).query).get('hours') or ['48'])[0] or 48)))
            since=time.strftime('%Y-%m-%dT%H',time.gmtime(time.time()-hours*3600))
            try:
                with db.connect(DB,timeout=15) as conn:
                    rows=conn.execute('SELECT hour,label,bytes,calls,host FROM bm_egress_stats WHERE hour>=? ORDER BY hour',(since,)).fetchall()
            except Exception:rows=[]
            by_label={};by_hour={};by_page={}
            for hour,label,b,n,host in rows:
                k=host+' · '+label;t=by_label.setdefault(k,[0,0]);t[0]+=int(b);t[1]+=int(n)
                by_hour[hour]=by_hour.get(hour,0)+int(b)
                pg=host+' · '+label.split(' | ')[0];by_page[pg]=by_page.get(pg,0)+int(b)
            mb=lambda b:round(b/1048576,3)
            return self.respond(200,{'hours':hours,'totalMB':mb(sum(by_hour.values())),
                'byPageMB':[{'what':k,'MB':mb(v)} for k,v in sorted(by_page.items(),key=lambda x:-x[1])[:30]],
                'topQueriesMB':[{'what':k,'MB':mb(v[0]),'rows':v[1]} for k,v in sorted(by_label.items(),key=lambda x:-x[1][0])[:40]],
                'perHourMB':[{'hourUTC':h,'MB':mb(v)} for h,v in sorted(by_hour.items())]})
        if url=='/api/notifications':
            try:return self.respond(200,workflow_notify.list_for(self._current_user()['id'],database=DB,known=(parse_qs(urlsplit(self.path).query).get('v') or [''])[0][:200]))
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)})
        if url=='/api/invoice-verification/duplicates':
            q=parse_qs(urlsplit(self.path).query or '')
            return self.respond(200,{'duplicates':verification.duplicates((q.get('ref') or [''])[0][:100],(q.get('supplier') or [''])[0][:160])})
        if url=='/api/invoice-verification/queue-count':
            try:return self.respond(200,verification.awaiting_count(self._current_user()))
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)})
        if url=='/api/invoice-verification/overview':
            try:return self.respond(200,verification.overview(self._current_user()))
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)})
        if url=='/api/invoice-verification/jobs':   # 1D85: the jobs to choose from before an invoice is scanned
            import invoice_pick
            return self.respond(200,{'jobs':invoice_pick.jobs()})
        if url=='/api/invoice-verification':
            try:return self.respond(200,{'records':verification.list_records()})
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)})
        vm=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})',url)
        if vm:
            try:return self.respond(200,{'record':verification.get_record(vm.group(1))})
            except KeyError:return self.respond(404,{'error':'Verification not found'})
        if url=='/api/ocr/status':
            import ocr_engine
            st=ocr_engine.status()
            if st['engine']=='windows':ocr_engine.install_fallback()
            # 1C42: on the cloud host the OCR engine is part of the image — the reading test (Tesseract on a picture, CPU
            # the host bills) runs only when asked (?test=1) or already ran in this server process
            q=parse_qs(urlsplit(self.path).query)
            if os.environ.get('BM_HOSTED')=='1' and not st.get('selftest') and (q.get('test') or [''])[0]!='1':
                test={'ok':st['engine']!='none','engine':st['engine'],'text':'','ms':0,'detail':'not tested (cloud host — the engine is installed in the image)','skipped':True}
            else:test=ocr_engine.selftest()
            return self.respond(200,dict(st,message=ocr_engine.message(),selftest=test))
        if url=='/api/scan/progress':
            # V1C·13: where a running invoice scan is (page 3 of 8) — the page that uploaded it asks
            import scan_progress
            job=re.sub(r'[^A-Za-z0-9-]','',(parse_qs(urlsplit(self.path).query).get('job') or [''])[0])[:40]
            return self.respond(200,scan_progress.get(job))
        if url=='/api/quotation-board/packing-list/progress':
            # V1C·9: where a running read of a scanned packing list is (page 7 of 19) — the page that uploaded it asks
            import packing_scan
            job=re.sub(r'[^A-Za-z0-9-]','',(parse_qs(urlsplit(self.path).query).get('job') or [''])[0])[:40]
            return self.respond(200,dict(packing_scan.PROGRESS.get(job) or {}))
        if url=='/api/quotation-board/packing-list/combine-ai':
            import packing_combine_ai
            return self.respond(200,{'on':bool(packing_combine_ai.enabled())})
        if url=='/api/quotation-board/packing-list/load-ai':
            import packing_load_ai
            return self.respond(200,{'on':bool(packing_load_ai.enabled())})
        if url=='/api/quotation-board/lorry-fleet':
            # 1C82: the company's lorry types as their plates say (BDM, BTM, BG1 …) for the load plan
            import lorry_fleet
            return self.respond(200,lorry_fleet.get())
        if url=='/api/quotation-board/packing-list/drafts':
            # 1C80: the drafts of one saved packing list and what changed since the draft before (or since ?against=<no>)
            import packing_drafts
            q=parse_qs(urlsplit(self.path).query)
            try:return self.respond(200,packing_drafts.overview((q.get('id') or [''])[0],(q.get('against') or [''])[0] or None))
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except (packing_drafts.DraftError,ValueError,TypeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
            except Exception as exc:return self.respond(503,{'error':'The drafts are unavailable: '+str(exc)[:160]})
        if url=='/api/quotation-board/packing-list/standards':
            # V1A: smallest packing size already used for every component (all saved packing lists)
            import packing_history, packing_insight
            try:
                saved=packing_history.list_saved(with_packages=True)
                return self.respond(200,{'standards':packing_insight.standards([{'label':h['label'],'packages':h['packages']} for h in saved]),
                                         'suppliers':packing_insight.supplier_scope([{'label':h['label'],'packages':h['packages'],'info':h.get('info') or {}} for h in saved])})
            except Exception as exc:return self.respond(503,{'error':'Saved packing lists unavailable: '+str(exc)[:160]})
        if url=='/api/quotation-board/packing-list/methods':
            # V1C·5: how every component was packed on every saved list, and the list chosen as its standard
            import packing_history, packing_methods, packing_api
            try:
                saved=packing_history.list_saved(with_packages=True)
                pins=packing_api.pinned()
                return self.respond(200,{'components':packing_methods.components([{'label':h['label'],'packages':h['packages']} for h in saved],pins)[:400],
                                         'lists':[h['label'] for h in saved],'pinned':len(pins)})
            except Exception as exc:return self.respond(503,{'error':'Saved packing lists unavailable: '+str(exc)[:160]})
        if url=='/api/quotation-board/packing-list/totals':
            # 1C65: the saved packing lists' totals for the quotation header (CBM, weight, freight tons) — no package rows
            import packing_history
            try:return self.respond(200,{'lists':packing_history.list_totals()})
            except Exception as exc:return self.respond(503,{'error':'Saved packing lists unavailable: '+str(exc)[:160]})
        if url=='/api/quotation-board/packing-list/history':
            # V165B: saved packing lists (parsed package rows only, never the Excel file).
            import packing_history
            try:
                lists=packing_history.list_saved()
                try:
                    import packing_drafts
                    st=packing_drafts.states()                 # 1C80: Draft 3 / Final beside each saved list
                except Exception:st={}
                try:
                    import packing_advice
                    plans=packing_advice.summaries()           # 1D66: which have a saved container or lorry plan
                except Exception:plans={}
                return self.respond(200,{'lists':lists,'drafts':st,'plans':plans})
            except Exception as exc:return self.respond(503,{'error':'Saved packing lists unavailable: '+str(exc)[:160]})
        if url=='/api/quotation-board/presets':
            return self.respond(200,{'presets':quotation_board.user_presets(self._current_user()['id'])})
        if url=='/api/quotation-board/fee-aliases':
            # V164A: learned supplier wording -> quotation fee row (wording only, never prices).
            import quotation_fee_alias
            names=[]   # 1D32: Master List › Fee name mapping counts here too
            try:import fee_aliases;names=[[x['alias'],x['type']] for x in fee_aliases.listing()]
            except Exception:pass
            return self.respond(200,{'aliases':quotation_fee_alias.list_aliases(),'names':names})
        if url.startswith('/api/quotation-lorry-quotes'):
            # 1C77 · Shipping › Lorry Quotes: the hauliers' rate cards (same access as the other Shipping pages)
            import lorry_quotes
            try:
                if url=='/api/quotation-lorry-quotes':
                    import route_side,lorry_use
                    kept=lorry_quotes.list_quotes()
                    try:
                        import quote_documents;docs=quote_documents.of_all('lorry')      # 1D41
                        for k in kept:k['files']=docs.get(k['id']) or []
                    except Exception:pass
                    try:jobs=lorry_use.index()
                    except Exception:jobs={'names':[],'uses':[]}
                    try:used=lorry_use.usage(kept,jobs['uses'])            # 1D25: how many of each haulier's lorries the jobs use
                    except Exception:used={}
                    return self.respond(200,{'quotes':kept,'suppliers':jobs['names'],'used':used,'today':lorry_quotes._today(),'places':route_side.places(v for q in kept for l in (q.get('lines') or []) for v in (l.get('from'),l.get('to')))})
                gm=re.fullmatch(r'/api/quotation-lorry-quotes/([a-fA-F0-9-]{36})',url)
                if gm:return self.respond(200,{'quote':lorry_quotes.get(gm.group(1))})
                return self.respond(404,{'error':'Not found'})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
        if url.startswith('/api/quotation-packing-photos'):
            # 1C77 · photos of a saved packing list: its packages and its containers / lorries (same access as Packing List)
            import packing_photos
            try:
                if url=='/api/quotation-packing-photos/counts':return self.respond(200,{'counts':packing_photos.counts()})
                gm=re.fullmatch(r'/api/quotation-packing-photos/([a-fA-F0-9-]{36})',url)
                if gm:return self.respond(200,packing_photos.get(gm.group(1)))
                pm=re.fullmatch(r'/api/quotation-packing-photos/([a-fA-F0-9-]{36})/([a-f0-9]{12})',url)
                if pm:
                    q=parse_qs(urlsplit(self.path).query)
                    meta,kind,blob=packing_photos.photo_bytes(pm.group(1),pm.group(2),thumb=(q.get('thumb') or [''])[0]=='1')
                    ext=packing_photos.TYPES.get(kind,'.jpg')
                    self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(blob)))
                    self.send_header('Cache-Control','private, max-age=31536000, immutable')   # named by the photo's id, never changes
                    self.send_header('X-Content-Type-Options','nosniff')
                    self.send_header('Content-Disposition','inline; filename="%s"'%re.sub(r'[^A-Za-z0-9._-]+','_','packing_'+pm.group(2)+ext))
                    self.end_headers();return self.wfile.write(blob)
                return self.respond(404,{'error':'Not found'})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)[:200]})
        if url.startswith('/api/deliveries'):
            # 1C59 · Delivery log: lorry details, times and photos of each trip
            import deliveries
            try:
                q=parse_qs(urlsplit(self.path).query)
                if url=='/api/deliveries':
                    st=deliveries.stamp()['stamp']   # taken first: a change made while the list is read shows on the next check
                    return self.respond(200,{'deliveries':deliveries.list_deliveries(),'options':deliveries.options(),'stamp':st})
                if url=='/api/deliveries/packing-lists':return self.respond(200,{'lists':deliveries.packing_lists()})
                if url=='/api/deliveries/stamp':
                    sid=(q.get('id') or [''])[0]
                    if sid and not re.fullmatch(r'[a-fA-F0-9-]{36}',sid):return self.respond(400,{'error':'Bad id'})
                    return self.respond(200,deliveries.stamp(sid or None))
                lm=re.fullmatch(r'/api/deliveries/packing-lists/([A-Za-z0-9-]{1,64})',url)
                if lm:return self.respond(200,deliveries.packing_list(lm.group(1)))
                if url=='/api/deliveries/find':return self.respond(200,{'deliveries':deliveries.find_for_refs((q.get('text') or [''])[0][:2000],(q.get('wo') or [''])[0][:400].split(','))})
                dm=re.fullmatch(r'/api/deliveries/([a-fA-F0-9-]{36})',url)
                if dm:return self.respond(200,{'delivery':deliveries.get_public(dm.group(1)),'options':deliveries.options()})
                pm=re.fullmatch(r'/api/deliveries/([a-fA-F0-9-]{36})/photo/([a-f0-9]{12})',url)
                if pm:
                    meta,kind,blob=deliveries.photo_bytes(pm.group(1),pm.group(2),thumb=(q.get('thumb') or [''])[0]=='1')
                    ext=deliveries.TYPES.get(kind,'')
                    self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(blob)))
                    self.send_header('Cache-Control','private, max-age=31536000, immutable')   # named by the photo's id, never changes
                    self.send_header('Content-Disposition','inline; filename="%s"'%re.sub(r'[^A-Za-z0-9._-]+','_',(meta.get('step') or 'photo')+'_'+pm.group(2)+ext))
                    self.end_headers();return self.wfile.write(blob)
                return self.respond(404,{'error':'Not found'})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)[:200]})
        if url.startswith('/api/quotation-workorders'):
            # 1C37 · Work Orders (same access as Quotation)
            import workorders
            try:
                if url=='/api/quotation-workorders':return self.respond(200,{'orders':workorders.list_orders(),'nextNumber':workorders.next_number()})
                # 1C70: where each work order has got to — its job, the lorry, the supplier's invoice (one small answer)
                if url=='/api/quotation-workorders/progress':
                    return self.respond(200,{'progress':self._wo_progress(workorders.list_orders())})
                if url=='/api/quotation-workorders/settings':return self.respond(200,workorders.get_settings())
                if url=='/api/quotation-workorders/vendors':return self.respond(200,{'vendors':workorders.vendors()})
                # 1C42: a work order from an approved quotation (a draft to check and save — nothing is stored here)
                if url=='/api/quotation-workorders/quotations':return self.respond(200,{'quotations':workorders.quotation_choices()})
                fq=re.fullmatch(r'/api/quotation-workorders/from-quotation/([a-fA-F0-9-]{36})',url)
                if fq:
                    sid=(parse_qs(urlsplit(self.path).query).get('supplier') or [''])[0][:40]
                    return self.respond(200,workorders.from_quotation(quotation_board.get_doc(fq.group(1),include_source=False),self._current_user(),sid))
                wm=re.fullmatch(r'/api/quotation-workorders/([a-fA-F0-9-]{36})',url)
                if wm:
                    order=workorders.get(wm.group(1));out={'order':order}
                    # 1C70: the work order with where it has got to, and what it says against the job it was made from
                    try:
                        summ=next((o for o in workorders.list_orders() if o.get('id')==order.get('id')),None)
                        if summ:out['progress']=self._wo_progress([summ]).get(order['id'])
                    except Exception as exc:print('[workorders] progress:',str(exc)[:160],flush=True)
                    src=order.get('source') or {}
                    if src.get('kind')=='quotation' and re.fullmatch(r'[0-9a-fA-F-]{36}',str(src.get('id') or '')):
                        try:out['jobCheck']=workorders.job_check(order,quotation_board.get_doc(src['id'],include_source=False))
                        except KeyError:out['jobCheck']={'gone':True,'job':{'id':src.get('id'),'number':src.get('number') or ''}}
                        except Exception as exc:print('[workorders] job check:',str(exc)[:160],flush=True)
                    return self.respond(200,out)
                # 1C45: the signed copy of an issued work order (or of an earlier issued revision: ?revision=N)
                sg=re.fullmatch(r'/api/quotation-workorders/([a-fA-F0-9-]{36})/signed-copy',url)
                if sg:
                    rv=(parse_qs(urlsplit(self.path).query).get('revision') or [''])[0]
                    meta,blob=workorders.signed_copy(sg.group(1),int(rv) if rv.isdigit() else None)
                    ext=workorders.SIGNED_TYPES.get(meta['type'],'')
                    fname=re.sub(r'[^A-Za-z0-9._-]+','_','%s R%s signed%s'%(meta.get('woNo') or 'WO',meta.get('revision',0),ext))
                    self.send_response(200)
                    self.send_header('Content-Type',meta['type'])
                    self.send_header('Content-Disposition','inline; filename="%s"'%fname)
                    self.send_header('Cache-Control','private, no-store');self._bm_no_cache_sent=True
                    self.send_header('Content-Length',str(len(blob)))
                    self.end_headers()
                    return self.wfile.write(blob)
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except ValueError as exc:return self.respond(422,{'error':str(exc)[:300]})
            return self.respond(404,{'error':'Not found'})
        if url.startswith('/api/price-requests'):return self._price_requests_api('GET',url,self._current_user())   # 1D30
        fm=re.fullmatch(r'/api/quote-records/files/(record|lorry)/([a-fA-F0-9-]{36})(?:/([0-9a-f]{64}))?',url)
        if fm:   # 1D41 · View document: the supplier's own file of a quotation
            import quote_documents
            try:
                kind,owner,sha=fm.groups()
                have=quote_documents.of(kind,owner)
                if not sha:return self.respond(200,{'files':have})
                f=next((x for x in have if x['sha']==sha),None)
                if not f:return self.respond(404,{'error':'This file is not kept with this quotation'})
                import supplier_document_import as sdi
                q=parse_qs(urlsplit(self.path).query or '');part=(q.get('part') or [''])[0]
                blob,ctype,name,inline=quote_documents.answer(sdi.source_path(sha,f['ext']).read_bytes(),f['ext'],f['name'],os.environ.get('BM_BASE_PATH','')+url,
                    download=(q.get('download') or [''])[0]=='1',part=int(part) if re.fullmatch(r'\d{1,3}',part) else None)
                self.send_response(200);self._bm_no_cache_sent=True
                self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(blob)))
                self.send_header('Content-Disposition',('inline' if inline else 'attachment')+"; filename*=UTF-8''"+url_quote(name))
                self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','private, no-store')
                if ctype.startswith('text/html'):self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; img-src 'self'")
                self.end_headers();self.wfile.write(blob);return
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except ValueError as exc:return self.respond(404,{'error':'The file cannot be opened: '+str(exc)[:160]})
        if url=='/api/quote-records':   # 1C52: supplier rates per From → To route
            import quote_records, route_side
            rows=quote_records.listing()   # 1D20: and the country (in Malaysia the state) of each place, for the list of routes
            return self.respond(200,{'records':rows,'places':route_side.places(v for x in rows for v in (x.get('origin'),x.get('destination')))})
        if url=='/api/quote-records/deleted':   # 1D55: deleted lately, to bring back
            import quote_records
            return self.respond(200,{'records':quote_records.deleted()})
        if url=='/api/quote-records/used':   # 1D48: the jobs that took a price of a quotation, and for which project: {quotation: [{project, job}]}
            import quote_records
            used=self._quotes_used();off={r['id']:r['notForJobs'] for r in quote_records.listing() if r.get('notForJobs')}
            return self.respond(200,{'used':{k:[{**u,'project':''} if u['job'] in off.get(k,()) else u for u in v] for k,v in used.items()}})   # 1D64: its project was deleted from Quote Data
        if url=='/api/quote-records/warm':   # 1D44: the readers loaded before the first quotation comes
            import ai_quote_read
            return self.respond(200,{'seconds':ai_quote_read.warm()})
        if url=='/api/project-numbers':   # 1D44: the numbers used so far, how many quotations and jobs each has
            import project_no
            return self.respond(200,{'projects':project_no.used()})
        if url=='/api/quote-records/compare':
            import quote_records, trip_requests
            tid=(parse_qs(urlsplit(self.path).query).get('tripId') or [''])[0]
            trip=next((t for t in trip_requests.list_trips(1000) if t.get('id')==tid),None)
            if not trip:return self.respond(404,{'error':'Request not found'})
            return self.respond(200,quote_records.compare(trip))
        if url=='/api/quotation-trips':
            import trip_requests
            return self.respond(200,{'trips':trip_requests.list_trips()})
        if url=='/api/quotation-trips/chains':
            # 1C65: each request → its quotation → work order → delivery, in one small answer for the Request page
            import trip_requests,quotation_templates
            parts={}
            for k,fn in (('quotes',quotation_board.list_docs),('templates',lambda:quotation_templates.template_index().get('templates') or []),
                         ('orders',lambda:__import__('workorders').list_orders()),('deliveries',lambda:__import__('deliveries').list_deliveries())):
                try:parts[k]=fn()
                except Exception:parts[k]=[]
            invs=None
            if access.allowed(self._current_user(),'verification','view'):     # 1C66: the supplier's invoice, for those who may see it
                try:invs=verification.invoices_brief()
                except Exception:invs=None
            return self.respond(200,{'chains':trip_requests.chains(trip_requests.list_trips(),parts['quotes'],parts['templates'],parts['orders'],parts['deliveries'],invs)})
        if url=='/api/quotation-trips/fee-history':
            import trip_requests
            q=parse_qs(urlsplit(self.path).query or '')
            g=lambda k:(q.get(k) or [''])[0][:200]
            try:return self.respond(200,trip_requests.fee_history(cost_history_entries(),g('fee'),g('origin'),g('destination'),g('equipment'),g('uom'),g('exclude')[:20],any_route=g('anyRoute')=='1',names=(q.get('also') or [])[:12],size=g('size')[:12]))
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)[:200]})
        if url=='/api/quotation-trips/history':
            # 1C36: price history of one route + lorry type, per supplier (Request page and the quotation's history graph)
            import trip_requests
            q=parse_qs(urlsplit(self.path).query or '')
            g=lambda k:(q.get(k) or [''])[0][:200]
            if not g('lorry').strip():return self.respond(422,{'error':'Choose a lorry type, e.g. 20T 40ft'})
            try:return self.respond(200,trip_requests.history(cost_history_entries(),g('origin'),g('destination'),g('lorry'),g('band') or 0,g('exclude')[:20],any_route=g('anyRoute')=='1',fee=g('fee'),uom=g('uom'),names=(q.get('also') or [])[:12]))
            except (ValueError,TypeError) as exc:return self.respond(422,{'error':str(exc)[:200]})
        if url=='/api/quotation-board':
            docs=quotation_board.list_docs()
            if access.allowed(self._current_user(),'verification','view'):   # 1D34: has the supplier's invoice come, and where is it
                try:
                    import my_work
                    invs=my_work.invoices_of(verification.invoices_brief())
                    for x in docs:x['invoice']=invs.get(x['id'])
                except Exception:pass
            return self.respond(200,{'quotations':docs})
        if url=='/api/my-work':
            import my_work,price_requests,quote_records,workorders
            u=self._current_user()
            return self.respond(200,{'work':my_work.build({'id':u['id'],'approver':access.can_approve(u)},lambda m,l:access.allowed(u,m,l),
                {'jobs':quotation_board.list_docs,'orders':workorders.list_orders,'prices':price_requests.listing,'quotes':quote_records.listing,'invoices':verification.invoices_brief})})
        if url=='/api/quotation-board/templates':
            import quotation_templates
            return self.respond(200,quotation_templates.template_index())
        if url=='/api/quotation-board/scenarios':
            import quotation_templates
            return self.respond(200,quotation_templates.scenario_index())
        if url=='/api/journey-guide':
            # V164A: stage guide overrides written by managers/admins (defaults ship in journey_guide_data.js).
            import journey_guide
            return self.respond(200,{'overrides':journey_guide.list_overrides()})
        # 1D13 · the budget of each job, and what is left of it
        if url=='/api/quotation-board/budgets':
            import job_budget
            return self.respond(200,{'budgets':job_budget.listing()})
        m=re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})/budget',url)
        if m:
            import job_budget
            try:return self.respond(200,{'budget':job_budget.one(m.group(1))})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except ValueError as exc:return self.respond(400,{'error':str(exc)})
        m=re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})/left-out',url)
        if m:                                             # 1D34: prices in USD of its quotations that never came into the job
            import left_out,quote_records
            try:return self.respond(200,{'leftOut':left_out.find(quotation_board.get_doc(m.group(1)),quote_records.get)})
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
        m=re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})',url)
        if m:
            try:return self.respond(200,{'quotation':quotation_board.get_doc(m.group(1),include_source='source=1' in (urlsplit(self.path).query or ''))})
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
        if url == '/api/excel-library/view':
            import html
            from openpyxl import load_workbook
            q=parse_qs(urlsplit(self.path).query)
            sha=q.get('sha',[''])[0]
            sheet=q.get('sheet',[''])[0]
            try:row=int(q.get('row',['0'])[0])
            except ValueError:return self.respond(400,{'error':'Invalid Excel row'})
            if not 1<=row<=1048576 or not sheet or len(sheet)>100:
                return self.respond(400,{'error':'Invalid sheet or row'})
            if sha:
                entry=land.find_workbook(ROOT,sha)
                if not entry:return self.respond(404,{'error':'Workbook version not found'})
                path=entry['path'];fname=entry.get('download_name') or path.name
            else:
                path=ROOT/'excel_source_library'/'Logistic Land to Land Analysis.xlsx'
                if not path.is_file():import cloud_store;cloud_store.ensure_local(path,ROOT)
                if not path.is_file():return self.respond(404,{'error':'Source workbook not found'})
                fname=path.name
            try:
                wb=load_workbook(path,read_only=True,data_only=True)
                matched=next((name for name in wb.sheetnames if name.strip()==sheet.strip()),None)
                if matched is None:
                    wb.close();return self.respond(404,{'error':'Worksheet not found in source workbook'})
                ws=wb[matched]
                if row>ws.max_row:
                    wb.close();return self.respond(404,{'error':'Row not found in source worksheet'})
                # Read only a narrow row window to avoid loading the full sheet into HTML.
                start=max(1,row-3);end=min(ws.max_row,row+3)
                limit=min(ws.max_column,100)
                from openpyxl.utils import get_column_letter
                columns=[get_column_letter(i) for i in range(1,limit+1)]
                rendered=[]
                for idx,values in enumerate(ws.iter_rows(min_row=start,max_row=end,min_col=1,max_col=limit,values_only=True),start):
                    tds=''.join('<td>'+html.escape(str(v) if v is not None else '')+'</td>' for v in values)
                    rendered.append('<tr'+(' class="target" id="source-row"' if idx==row else '')+'><th>'+str(idx)+'</th>'+tds+'</tr>')
                wb.close()
                cells=''.join('<th>'+html.escape(x)+'</th>' for x in columns)
                title=html.escape(f'{fname} · {sheet} · Row {row}')
                page='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Excel Source Row</title><style>body{font:14px system-ui,sans-serif;background:#0c1d2b;color:#e9f5fc;margin:0;padding:24px}h1{font-size:22px}p{color:#bad0de}main{overflow:auto;border:1px solid #527286;border-radius:12px}table{border-collapse:collapse;min-width:100%}th,td{border:1px solid #385266;padding:9px 12px;white-space:pre-wrap;min-width:85px}thead th{position:sticky;top:0;background:#183b4d}tbody th{background:#204255}.target td,.target th{background:#175f60!important;color:white;font-weight:700}a{color:#8ce9d6}</style></head><body><h1>Source Excel · Exact Worksheet Row</h1><p>Read-only view of the original workbook. Highlighted row is the cited evidence. Nearby rows are shown for context.</p><h2>{title}</h2><main><table><thead><tr><th>Row</th>{cells}</tr></thead><tbody>{rows}</tbody></table></main><p>View preserves raw cell values without changing the original Excel. Formula cells display their cached results when available.</p><script>document.getElementById(\'source-row\')?.scrollIntoView({block:\'center\'});</script></body></html>'.replace('{title}',title).replace('{cells}',cells).replace('{rows}',''.join(rendered))
                blob=page.encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type','text/html; charset=utf-8')
                self.send_header('Cache-Control','no-store')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Length',str(len(blob)))
                self.end_headers();return self.wfile.write(blob)
            except (OSError,ValueError,KeyError) as exc:
                return self.respond(400,{'error':'Could not view workbook row: '+str(exc)})
        if url == '/api/excel-library/files':
            return self.respond(200, {'ok': True, 'files': land.list_workbooks(ROOT)})
        if url == '/api/excel-library/file':
            sha=parse_qs(urlsplit(self.path).query).get('sha',[''])[0]
            entry=land.find_workbook(ROOT,sha)
            if not entry:return self.respond(404, {'error':'Workbook not found'})
            blob=entry['path'].read_bytes()
            self.send_response(200)
            self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            self.send_header('Content-Disposition','attachment; filename="'+entry['download_name']+'"')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(blob)))
            self.end_headers()
            return self.wfile.write(blob)
        if url == '/api/excel-library/workbook':
            workbook=ROOT/'excel_source_library'/'Logistic Land to Land Analysis.xlsx'
            if not workbook.is_file():import cloud_store;cloud_store.ensure_local(workbook,ROOT)
            if not workbook.is_file():
                return self.respond(404,{'error':'Source workbook is not available on this installation'})
            blob=workbook.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            self.send_header('Content-Disposition','attachment; filename="Logistic_Land_to_Land_Analysis.xlsx"')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(blob)))
            self.end_headers()
            return self.wfile.write(blob)
        if url.startswith('/excel_source_library/') or url == '/excel_source_library':
            return self.respond(403,{'error':'Use the Excel Library download endpoint'})
        if url.startswith('/.land_import_staging') or url.startswith('/land_transport.db'):
            return self.respond(403,{'error':'Private import data'})
        if url.startswith('/invoice_pdf_storage/') or url == '/invoice_pdf_storage':
            return self.respond(403,{'error':'Private PDF storage'})
        if url == '/api/pdf-library/files':
            return self.respond(200, {'files':pdf_library.entries(ROOT),'links':pdf_library.links(ROOT)})
        if url == '/api/pdf-library/resolve':
            source=parse_qs(urlsplit(self.path).query).get('source',[''])[0]
            return self.respond(200,pdf_library.resolve(ROOT,source))
        if url == '/api/pdf-library/open-source':
            args=parse_qs(urlsplit(self.path).query)
            source=args.get('source',[''])[0][:180]
            page=args.get('page',[''])[0]
            document=pdf_library.resolve(ROOT,source).get('document') or {}
            document_id=document.get('id')
            if not isinstance(document_id,int) or document_id<1:
                return self.respond(404,{'error':'A unique source PDF is not linked in the library.'})
            self.send_response(302)
            fragment='#page='+page if re.fullmatch(r'[1-9][0-9]{0,3}',page) else ''
            self.send_header('Location',f'/api/pdf-library/document/{document_id}'+fragment)
            self.send_header('Content-Length','0')
            self.end_headers()
            return
        match_pdf = re.fullmatch(r'/api/pdf-library/document/(\d+)', url)
        if match_pdf:
            try:
                name, path = pdf_library.document(ROOT, int(match_pdf.group(1)))
            except ValueError as exc:
                return self.respond(404, {'error':str(exc)})
            blob = path.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type','application/pdf')
            self.send_header('Content-Disposition','inline')
            self.send_header('Cache-Control','private, no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(blob)))
            self.end_headers(); self.wfile.write(blob)
            return
        m=re.fullmatch(r'/api/supplier/source/([0-9a-f]{64})(\.pdf|\.xlsx|\.xlsm|\.csv|\.xls|\.msg|\.eml|\.png|\.jpg|\.gif|\.bmp|\.tiff?|\.webp)',url)
        if m:
            if not access.allowed(self._current_user(),'supplier','view'):return self.respond(403,{'error':'Supplier Quotes access required'})
            import supplier_document_import as sdi
            try:path=sdi.source_path(m.group(1),m.group(2))
            except ValueError as exc:return self.respond(404,{'error':str(exc)})
            blob=path.read_bytes()
            ctype=sdi.SOURCE_TYPES.get(m.group(2),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            self.send_response(200)
            self.send_header('Content-Type',ctype)
            self.send_header('Content-Disposition',('inline' if m.group(2) in ('.pdf','.png','.jpg','.gif','.webp') else 'attachment')+'; filename="supplier_quotation'+m.group(2)+'"')
            self.send_header('Content-Length',str(len(blob)))
            self.send_header('Cache-Control','private, no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers();self.wfile.write(blob)
            return
        # Prevent reading environment secrets, backups and documents via static paths.
        # Authorized source PDF/Excel downloads are handled by explicit API endpoints above.
        if (any(part.startswith('.') for part in unquote(url).split('/') if part) or
            url.lower().endswith(('.env','.json','.txt','.bat','.ps1','.bak','.log','.zip','.xlsx','.pdf'))):
            return self.respond(403,{'error':'Private server file'})
        if url.lower().endswith(('.db','.db-wal','.db-shm','.py','.pyc','.sqlite','.sqlite3','.csv','.xlsm','.xls')) or '/__pycache__/' in url or url.lower().startswith(('/supplier_quote_sources/','/invoice_pdf_storage/','/quotation_source_evidence/','/excel_source_library/')):
            return self.respond(403,{'error':'Private server file'})
        if url=='/api/assistant/status':
            cloud_enabled=os.environ.get('BOILERMECH_ENABLE_CLOUD_WEB_AI','').strip()=='1'
            key_present=bool(os.environ.get('OPENAI_API_KEY','').strip())
            reason=('AI model ready to attempt' if cloud_enabled and key_present else
                    'Enable BOILERMECH_ENABLE_CLOUD_WEB_AI=1 and set OPENAI_API_KEY in the Python Server environment' if not cloud_enabled and not key_present else
                    'Set OPENAI_API_KEY in the Python Server environment' if not key_present else
                    'Set BOILERMECH_ENABLE_CLOUD_WEB_AI=1 to enable cloud synthesis')
            import ai_agent
            return self.respond(200,{'ok':True,'cloudEnabled':cloud_enabled,**ai_agent.status(),
                                      'apiKeyConfigured':key_present,'synthesisAvailable':cloud_enabled and key_present,
                                      'model':os.environ.get('BOILERMECH_WEB_AI_MODEL','gpt-4.1-mini'),
                                      'queryEngineVersion':QUERY_ENGINE_VERSION,
                                      'message':reason})
        if url=='/api/land/summary':
            sheet=parse_qs(urlsplit(self.path).query).get('sheet',[''])[0]
            return self.respond(200,land.summary(ROOT,sheet))
        if url=='/api/fee-mapping':
            # 1C58: every fee name in the records, the standard fee it is, and the names a person mapped
            import fee_aliases,collections
            counts=collections.Counter()
            amounts=collections.defaultdict(float)
            for r in unified_journey_records([]):
                if r.get('_archived'):continue
                name=' '.join(str(r.get('description') or '').split())[:200]
                if not name:continue
                counts[name]+=1
                try:amounts[name]+=float(r.get('netRM') or 0)
                except (TypeError,ValueError):pass
            # 1C73: the fee names written in the jobs too (the suppliers' quotes) — the same sorting puts a job's fees in its
            # sections, so a name mapped here moves there as well
            import fee_sections
            jobs=collections.defaultdict(set)
            try:
                for e in cost_history_entries():
                    if e.get('source')!='quotation':continue
                    name=' '.join(str(e.get('fee') or '').split('\n')[0].split())[:200]
                    if name:jobs[name].add(str(e.get('id') or '')[1:].split(':')[0])
            except Exception:pass
            every=list(dict.fromkeys([*counts,*jobs]))
            # names nothing recognises yet are classified automatically (Claude, once) — nobody sorts fee names by hand
            try:fee_aliases.auto_classify(every)
            except Exception:pass
            m=fee_aliases.mapping(every);k=fee_sections.kinds(every)   # the standard fee (the history checks) · its section (the jobs)
            names=[{'name':n,'count':counts.get(n,0),'jobs':len(jobs.get(n,())),'netRM':round(amounts.get(n,0),2),**m[n],'section':(k.get(n) or {}).get('section','Other charges')} for n in every]
            names.sort(key=lambda x:(fee_sections.ORDER.index(x['section']) if x['section'] in fee_sections.ORDER else 99,x['label'],-x['count']-x['jobs'],x['name']))
            types=[{**t,'section':fee_sections.section_for(t.get('type'))} for t in fee_aliases.types()]
            return self.respond(200,{'types':types,'sections':fee_sections.ORDER,'aliases':fee_aliases.listing(),'names':names,
                                     'canEdit':access.allowed(self._current_user(),'master','edit')})
        if url=='/api/road-km':
            import road_km
            with db.connect(DB,timeout=15) as conn:routes=road_km.listed(conn)   # 1C44: fingerprinted snapshot
            return self.respond(200,{'routes':routes})
        if url=='/api/land/records':
            args=parse_qs(urlsplit(self.path).query)
            try:return self.respond(200,land.records(ROOT,args.get('sheet',[''])[0],args.get('q',[''])[0],int(args.get('limit',['100'])[0]),int(args.get('offset',['0'])[0])))
            except ValueError as exc:return self.respond(400,{'error':str(exc)})
        if url=='/api/keepalive':
            # 1C53: the host's daily scheduled call (vercel.json "crons") — one tiny write, so a free Supabase project
            # never counts as inactive for a week (it would be paused) when nobody signs in, e.g. over a holiday.
            # With CRON_SECRET set on the host only that call is accepted; nothing is read or sent back.
            secret=os.environ.get('CRON_SECRET','')
            sent=self.headers.get('Authorization','')
            if (secret and not hmac.compare_digest(sent,'Bearer '+secret)) or (not secret and not self.headers.get('User-Agent','').startswith('vercel-cron/')):
                return self.respond(403,{'error':'Not allowed'})
            try:
                stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
                with db.connect(DB,timeout=10) as _kc:
                    _kc.execute('CREATE TABLE IF NOT EXISTS bm_heartbeat (id INTEGER PRIMARY KEY, at TEXT NOT NULL)')
                    _kc.execute('INSERT INTO bm_heartbeat(id,at) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET at=excluded.at',(stamp,))
                # 1C56: the weekly database copy runs here on the cloud host — one server, at most one try a day
                copied=None
                if os.environ.get('BM_HOSTED')=='1':
                    try:
                        import cloud_store
                        r=cloud_store.weekly_backup(ROOT)
                        copied=r and {'date':r['date'],'tables':r['tables']}
                    except Exception as exc:copied={'error':type(exc).__name__}
                    try:   # 1C97: PDFs that OneDrive could not take when they were saved
                        import onedrive_store
                        onedrive_store.daily(ROOT)
                    except Exception as exc:print('[OneDrive] daily copy:',type(exc).__name__,flush=True)
                return self.respond(200,{'ok':True,'at':stamp,'backup':copied})
            except Exception as exc:
                return self.respond(503,{'ok':False,'error':type(exc).__name__})
        if url=='/api/health':
            # Burst health probes should not open dozens of remote TLS sessions.
            with _HEALTH_LOCK:
                if time.monotonic() < _HEALTH_CACHE['until']:
                    healthy=_HEALTH_CACHE['healthy']
                    return self.respond(200 if healthy else 503,
                                        {'ok':healthy,'mode':'postgresql','db':healthy})
            try:
                with db.connect(DB,timeout=5) as _health_conn:
                    _health_conn.execute('SELECT 1').fetchone()
                with _HEALTH_LOCK:
                    _HEALTH_CACHE.update(until=time.monotonic()+3.0,healthy=True)
                return self.respond(200,{'ok':True,'mode':'postgresql','db':True,'baselineFees':511})
            except Exception:
                with _HEALTH_LOCK:
                    _HEALTH_CACHE.update(until=time.monotonic()+1.0,healthy=False)
                return self.respond(503,{'ok':False,'mode':'postgresql','db':False,'error':'Database not available'})
        if url=='/api/state':
            with db.connect(DB,timeout=15) as conn:
                row=__import__('snapshots').app_state_row(conn)
            payload=row[0] if row else ''
            state=migrate_project_state(json.loads(payload)) if row else {'version':2,'overrides':{},'archived':{},'history':[]}
            revision=hashlib.sha256(payload.encode('utf-8')).hexdigest()
            return self.respond(200,{'state':state,'stateRevision':revision,'database':'PostgreSQL'})
        if url=='/api/insights/source-coverage':
            import source_coverage_v86
            return self.respond(200,source_coverage_v86.coverage(ROOT,get_state()))
        if url=='/api/audit/history':
            return self.respond(200,{'events':audit_actor.list_events(DB,limit=400,entity_type='fee'),
                                     'legacyEvents':history_view(get_state(),limit=100),
                                     'authenticated':True,'actor':self._current_user()['username']})
        if url=='/api/supplier/health':
            return self.respond(200,{'ok':True,'supplierQuotes':True,'apiVersion':1})
        if url=='/api/supplier/submissions':
            return self.respond(200,{'submissions':quotes.all_submissions()})
        if url=='/api/supplier/comparison/excel':
            try:
                project=parse_qs(urlsplit(self.path).query).get('project',[''])[0]
                blob=quotes.comparison_xlsx_bytes(project)
                self.send_response(200)
                self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                self.send_header('Content-Disposition','attachment; filename="BoilerMech_Supplier_Comparison.xlsx"')
                self.send_header('Content-Length',str(len(blob)))
                self.send_header('Cache-Control','no-store')
                self.end_headers();self.wfile.write(blob)
            except ValueError as e:self.respond(404,{'error':str(e)})
            return
        m=re.fullmatch(r'/api/supplier/(\d+)/excel',url)
        if m:
            try:
                blob=quotes.xlsx_bytes(int(m.group(1)))
                self.send_response(200)
                self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                self.send_header('Content-Disposition',f'attachment; filename="BoilerMech_Supplier_Approval_{m.group(1)}.xlsx"')
                self.send_header('Content-Length',str(len(blob)))
                self.send_header('Cache-Control','no-store')
                self.end_headers();self.wfile.write(blob)
            except ValueError as e:self.respond(404,{'error':str(e)})
            return
        if url=='/excel_unified_records.js':return self._serve_excel_js()
        if url=='/':
            self.path='/index.html'
        if url.endswith(('.py','.pyc','.bat','.ps1','.env','.db','.sqlite','.sqlite3','.json','.zip','.md','.txt','.log','.csv')) or url.startswith(('/excel_source_library/','/invoice_pdf_storage/','/.','/ocr_')):
            return self.respond(403,{'error':'Private system file'})
        return super().do_GET()
    def _serve_excel_js(self):
        """1C42 · The Excel register the hub loads (about 2 MB). Its tag comes from the database's fingerprints, the same
        on every server process: a browser that has this version gets "304 not modified" without the file being built
        or sent — on the cloud host a new process used to build it at start and send it in full to every browser."""
        import unified_excel
        path=WEB/'excel_unified_records.js'
        tag=unified_excel.current_tag(ROOT)
        inm=(self.headers.get('If-None-Match') or '').replace('W/','').strip().strip('"')
        if tag and inm==tag:
            self.send_response(304);self.send_header('ETag','"'+tag+'"');self.end_headers();return
        with _EXCEL_JS_LOCK:
            if not (path.exists() and unified_excel.is_current(path) and (not tag or unified_excel.file_tag(path)==tag)):
                try:unified_excel.make_js(ROOT,tag=tag)
                except Exception as exc:
                    print('Excel cache generation deferred:',type(exc).__name__,str(exc)[:120],flush=True)
                    if not path.exists():return self.respond(503,{'error':'The Excel register is not ready yet — reload in a moment'})
        try:body=path.read_bytes()
        except OSError:return self.respond(503,{'error':'The Excel register is not ready yet — reload in a moment'})
        self.send_response(200)
        self.send_header('Content-Type','text/javascript; charset=utf-8')
        if tag and unified_excel.file_tag(path)==tag:self.send_header('ETag','"'+tag+'"')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        if self.command!='HEAD':self.wfile.write(body)
    def do_POST(self):
        url=urlsplit(self.path).path
        if self._driver('POST',url) or self._price_link('POST',url):return
        if url.startswith('/api/auth/'):return self._auth_api_safe('POST',url)
        if self._auth_gate('POST',url):return
        user=self._current_user()
        if url=='/api/upload/slot':
            # 1C26: a file over 4 MB is sent in pieces on a cloud host (Vercel takes 4.5 MB per request; hosted_transfer.py)
            if not hosted_transfer.uploads_active():return self.respond(200,{'active':False})
            try:
                req=self._json_body(4096)
                return self.respond(200,dict(hosted_transfer.upload_slot(req.get('size')),active=True))
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(413,{'error':str(exc)[:200]})
        if url=='/api/upload/chunk':
            if not hosted_transfer.uploads_active():return self.respond(404,{'error':'Only on the cloud host'})
            try:
                q=parse_qs(urlsplit(self.path).query)
                n=int(self.headers.get('Content-Length','0') or 0)
                if not 0<n<=hosted_transfer.CHUNK:return self.respond(413,{'error':'Upload piece too large'})
                return self.respond(200,hosted_transfer.put_chunk((q.get('ref') or [''])[0],(q.get('i') or ['-1'])[0],(q.get('n') or ['0'])[0],self.rfile.read(n)))
            except (ValueError,TypeError) as exc:return self.respond(400,{'error':str(exc)[:200]})
            except Exception as exc:return self.respond(503,{'error':'Database: '+str(exc)[:200]})
        if url.endswith('/management-decision'):
            pass
        if url in ('/api/fee-mapping','/api/fee-mapping/delete'):
            # 1C58: map a fee name to a standard fee (or remove that mapping); master edit is checked by the gate
            import fee_aliases
            try:
                req=self._json_body(8192)
                if url.endswith('/delete'):
                    fee_aliases.delete(req.get('alias'))
                    return self.respond(200,{'ok':True})
                who=str((user or {}).get('displayName') or (user or {}).get('username') or '')
                return self.respond(200,{'ok':True,'alias':fee_aliases.save(req.get('alias'),req.get('type'),who)})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:200]})
        if url in ('/api/road-km','/api/road-km/forget'):
            import road_km
            try:
                req=self._json_body(512*1024)
                with db.connect(DB,timeout=15) as conn:
                    if url=='/api/road-km/forget':
                        if not access.allowed(user,'journey','edit'):return self.respond(403,{'error':'Journey edit permission required'})
                        road_km.forget(conn,req.get('origin'),req.get('dest'))
                        return self.respond(200,{'ok':True})
                    routes=req.get('routes')
                    if not isinstance(routes,list):return self.respond(400,{'error':'routes must be a list'})
                    if any(isinstance(r,dict) and r.get('status')=='manual' for r in routes) and not access.allowed(user,'journey','edit'):
                        return self.respond(403,{'error':'Journey edit permission required to type a distance'})
                    saved=road_km.save(conn,routes,user.get('email') or user.get('username') or '')
                return self.respond(200,{'ok':True,'saved':saved})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:200]})
        if url=='/api/notifications/read':
            try:
                n=int(self.headers.get('Content-Length','0') or 0)
                if n>16384:return self.respond(413,{'error':'Request too large'})
                req=json.loads(self.rfile.read(n).decode('utf8')) if n else {}
                ids=req.get('ids') if isinstance(req,dict) else None
                if ids is not None and (not isinstance(ids,list) or not all(isinstance(i,int) for i in ids)):return self.respond(400,{'error':'ids must be numbers'})
                return self.respond(200,workflow_notify.mark_read(user['id'],ids,database=DB))
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:200]})
        if url=='/api/invoice-verification/suggest-quotation':
            if not access.allowed(user,'verification','edit'):return self.respond(403,{'error':'Verification edit permission required'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=512*1024:return self.respond(413,{'error':'Request too large'})
                req=json.loads(self.rfile.read(n).decode('utf8'))
                return self.respond(200,verification.suggest_quotations(req.get('invoice') if isinstance(req,dict) else None))
            except (ValueError,json.JSONDecodeError) as e:return self.respond(400,{'error':str(e)[:200]})
        match_route=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})/lines/([a-fA-F0-9-]{36})/match',url)   # 1D24
        if match_route:
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=2048:return self.respond(413,{'error':'Request too large'})
                return self.respond(200,{'record':verification.choose_match(match_route.group(1),match_route.group(2),json.loads(self.rfile.read(n).decode('utf8')),user)})
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc.args[0])})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)})
        explain_route=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})/lines/([a-fA-F0-9-]{36})/explain',url)
        if explain_route:
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=8192:return self.respond(413,{'error':'Explanation too large'})
                req=json.loads(self.rfile.read(n).decode('utf8'))
                return self.respond(200,{'record':verification.explain_fee(explain_route.group(1),explain_route.group(2),req,user)})
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)})
        post_route=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})/journey',url)
        if post_route:
            try:
                if not verification.can_post_to_journey(user):
                    return self.respond(403,{'error':'Manager, COO or Admin with Verification and Journey Edit access required'})
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=256*1024:return self.respond(413,{'error':'Journey posting request too large'})
                req=json.loads(self.rfile.read(n).decode('utf8'))
                if not isinstance(req,dict):raise ValueError('Invalid Journey posting request')
                record=verification.post_to_journey(post_route.group(1),req,user)
                _COST_HISTORY_CACHE['at']=0;_COST_HISTORY_CACHE['sig']=None
                try:
                    import fee_list_live_refresh
                    fee_list_live_refresh.notify_change()
                except Exception as exc:print('Fee list refresh deferred:',type(exc).__name__)
                return self.respond(200,{'record':record})
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)})
        workflow_route=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})/workflow',url)
        if workflow_route:
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=8192:return self.respond(413,{'error':'Workflow request too large'})
                req=json.loads(self.rfile.read(n).decode('utf8'))
                if str(req.get('action') or '') not in ('coo_review','coo_approve','return_coo') and not access.allowed(user,'verification','edit'):   # 1C52: see the gate
                    return self.respond(403,{'error':'Your account is not authorized for verification (edit)'})
                try:before=verification.get_record(workflow_route.group(1)).get('workflowStage') or 'USER_REVIEW'   # V1C·19: reject vs. normal step
                except Exception:before=''
                rec=verification.transition_review(workflow_route.group(1),str(req.get('action') or ''),req,user)
                tot=sum(float(x.get('netRM') or 0) for x in rec.get('lines') or [] if isinstance(x.get('netRM'),(int,float)))
                info={'label':rec.get('invoiceRef') or '','supplier':rec.get('supplier') or rec.get('supplierName') or '',
                      'project':rec.get('project') or '','amount':('RM {:,.2f}'.format(tot) if tot else ''),'reason':str(req.get('reason') or '')[:500],'from':before}
                step_stage='COO_REVIEWED' if str(req.get('action') or '')=='coo_review' else rec.get('workflowStage')   # 1C36
                info.update(quotation_board.step_people(rec.get('workflowHistory')))   # 1D05
                notified=self._notify('verification',rec.get('id') or workflow_route.group(1),step_stage,user,info,rec.get('createdByUserId'))
                quote_step=self._quotation_follows_invoice(rec,before,user) if str(req.get('action') or '')!='coo_review' else None
                return self.respond(200,{'record':rec,'notified':notified,'quotation':quote_step})
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
            except verification.Moved as exc:return self.respond(409,{'error':str(exc),'moved':True})   # 1D31
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)})
        if url in ('/api/invoice-verification','/api/invoice-verification/evidence','/api/invoice-verification/parts','/api/invoice-verification/parts/undo') or re.fullmatch(r'/api/invoice-verification/[a-fA-F0-9-]{36}/(?:rematch|confirm-clean|lines/[a-fA-F0-9-]{36}(?:/support|/flag)?)',url):
            try:
                n=int(self.headers.get('Content-Length','0'))
                limit=12*1024*1024 if url.endswith('/support') else 256*1024
                if not 0<n<=limit:return self.respond(413,{'error':'Verification request exceeds size limit'})
                req=json.loads(self.rfile.read(n).decode('utf8'))
                if url=='/api/invoice-verification/evidence':
                    # PDF is promoted to the private evidence library, not the public static root.
                    token=req.get('pdfScanToken');filename=req.get('sourceFile')
                    return self.respond(200,{'evidence':pdf_library.finalize_scan(ROOT,token,filename)})
                if url=='/api/invoice-verification':
                    return self.respond(200,{'record':verification.create(req,user)})
                if url.startswith('/api/invoice-verification/parts'):   # 1D80: one invoice for several jobs
                    import invoice_parts
                    return self.respond(200,invoice_parts.undo(req.get('group'),user) if url.endswith('/undo') else invoice_parts.create(req,user))
                rematch=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})/rematch',url)
                if rematch:return self.respond(200,verification.rematch_review(rematch.group(1),user))
                bulk=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})/confirm-clean',url)
                if bulk:return self.respond(200,verification.confirm_clean_matches(bulk.group(1),user))
                m=re.fullmatch(r'/api/invoice-verification/([a-fA-F0-9-]{36})/lines/([a-fA-F0-9-]{36})(?:/support|/flag)?',url)
                if not m:return self.respond(404,{'error':'Unknown verification route'})
                if url.endswith('/support'):
                    return self.respond(200,(verification.add_invoice_page if 'invoicePage' in req else verification.add_support)(m.group(1),m.group(2),req,user))
                if url.endswith('/flag'):
                    return self.respond(200,{'record':verification.flag_line(m.group(1),m.group(2),req,user)})
                # V118: remove the old confirmation path that wrote ACTUAL to Journey.
                # All review confirmations are reconciliation-only by explicit API action.
                if req.get('confirm') is True:
                    return self.respond(409,{'error':'Direct Journey posting has been disabled. Use reconciliation confirmation only.'})
                if req.get('confirmReconciliation') is True:
                    return self.respond(200,{'record':verification.confirm_quote_fee(m.group(1),m.group(2),req,user)})
                if req.get('reopenReconciliation') is True:
                    return self.respond(200,{'record':verification.reopen_quote_fee(m.group(1),m.group(2),req,user)})
                return self.respond(200,{'record':verification.update_line(m.group(1),m.group(2),req,user)})
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)})
        if url=='/api/quotation-board/parse-excel':
            # V132D: read a supplier comparison workbook; nothing is saved here (the worksheet applies it).
            if not access.allowed(user,'quotation','edit'):return self.respond(403,{'error':'Quotation Edit access required'})
            try:
                import quotation_excel_import
                n=int(self.headers.get('Content-Length','0') or 0)
                if not 0<n<=quotation_excel_import.MAX_BYTES:return self.respond(413,{'error':'Excel file must be under 12 MB'})
                import urllib.parse as _bm_up2
                wanted=_bm_up2.unquote(self.headers.get('X-BM-Sheet','') or '')[:200] or None
                return self.respond(200,quotation_excel_import.parse(self.rfile.read(n),wanted))
            except ValueError as exc:return self.respond(422,{'error':str(exc)})
        if url in ('/api/quotation-board/workbook-import/preview','/api/quotation-board/workbook-import/commit'):
            # V157A: one quotation per sheet from a supplier-comparison workbook. Preview saves nothing.
            if not access.allowed(user,'quotation','edit'):return self.respond(403,{'error':'Quotation Edit access required'})
            import quotation_workbook_import as wbi
            n=int(self.headers.get('Content-Length','0') or 0)
            try:
                if url.endswith('/preview'):
                    if not 0<n<=wbi.MAX_BYTES:return self.respond(413,{'error':'Excel file must be under 12 MB'})
                    import urllib.parse as _bm_up
                    name=_bm_up.unquote(self.headers.get('X-BM-File-Name','') or 'workbook.xlsx')
                    return self.respond(200,wbi.preview(self.rfile.read(n),name,user))
                if not 0<n<=200000:return self.respond(413,{'error':'Import request too large'})
                req=json.loads(self.rfile.read(n).decode('utf-8'))
                return self.respond(200,wbi.commit(req.get('token'),req.get('sheets') or [],user))
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)})
        if url=='/api/quotation-board/lcl2026-import':
            n=int(self.headers.get('Content-Length','0') or 0)
            if n>2048:return self.respond(413,{'error':'Import confirmation too large'})
            if n>0:self.rfile.read(n)
            if not user or user.get('role')!='admin':
                return self.respond(403,{'error':'Only Administrator may import source quotations'})
            try:
                import quotation_lcl2026_import
                return self.respond(200,quotation_lcl2026_import.run(actor=user))
            except PermissionError as exc:
                return self.respond(403,{'error':str(exc)})
            except (ValueError,RuntimeError,OSError) as exc:
                return self.respond(422,{'error':str(exc)})
        if url=='/api/quotation-board/source-import':
            n=int(self.headers.get('Content-Length','0'))
            if n>2048:return self.respond(413,{'error':'Import confirmation too large'})
            if n>0:self.rfile.read(n)
            if not user or user.get('role')!='admin':
                return self.respond(403,{'error':'Only Administrator may import source quotations'})
            try:
                import quotation_reference_import
                result=quotation_reference_import.run(preview=False,actor=user)
                return self.respond(200,result)
            except (ValueError,RuntimeError) as exc:
                return self.respond(422,{'error':str(exc)})
            except PermissionError as exc:
                return self.respond(403,{'error':str(exc)})
        if url=='/api/quotation-board/export-excel':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=quotation_board.MAX_DOCUMENT:return self.respond(413,{'error':'Quotation export too large'})
                data=json.loads(self.rfile.read(n).decode('utf-8'))
                blob=quotation_excel_export.make_excel(data)
                self.send_response(200)
                self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                self.send_header('Content-Disposition','attachment; filename="BoilerMech_Job_Comparison.xlsx"')
                self.send_header('Content-Length',str(len(blob)))
                self.send_header('Cache-Control','no-store')
                self.end_headers();self.wfile.write(blob)
            except (ValueError,TypeError) as exc:self.respond(400,{'error':str(exc)})
            return
        if url=='/api/local/outlook-classic/draft':
            # Local desktop integration only. Other websites and LAN clients are excluded.
            host=self.headers.get('Host','').lower()
            origin=self.headers.get('Origin','')
            target=urlsplit('http://'+host)
            source=urlsplit(origin)
            loopback=self.client_address[0] in ('127.0.0.1','::1')
            if not loopback or target.hostname not in ('127.0.0.1','localhost') or source.scheme!='http' or source.hostname!=target.hostname or source.port!=target.port:
                return self.respond(403,{'error':'Classic Outlook integration is only available from the local BoilerMech browser.'})
            try:
                size=int(self.headers.get('Content-Length','0'))
                if size < 1 or size > 12000:return self.respond(413,{'error':'Email draft exceeds size limit.'})
                values=json.loads(self.rfile.read(size).decode('utf-8'))
                if not isinstance(values,dict):raise ValueError('Invalid draft content')
                outcome=outlook_classic.open_draft(values.get('to'),values.get('subject'),values.get('body'))
                return self.respond(200,outcome)
            except (ValueError,RuntimeError,TypeError) as exc:
                return self.respond(422,{'error':str(exc)})
        m=re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})/duplicate',url)
        if m:
            # V163A: Duplicate in one request on the server (no full download/upload in the browser).
            n=int(self.headers.get('Content-Length','0') or 0)
            if n>4096:return self.respond(413,{'error':'Duplicate request too large'})
            if n:self.rfile.read(n)
            if user['role'] not in ('admin','coo') and not access.allowed(user,'quotation','edit'):
                return self.respond(403,{'error':'Quotation Edit access required'})
            try:return self.respond(200,quotation_board.duplicate_doc(m.group(1),actor=user))
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
            except (ValueError,TypeError) as exc:return self.respond(400,{'error':str(exc)})
        m=re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})/budget(/move)?',url)
        if m:
            # 1D13 · set the budget of a job / move what is left to another job (Jobs edit access; an approved job too)
            import job_budget
            if not access.allowed(user,'quotation','edit'):return self.respond(403,{'error':'Your account can open jobs but not change their budget'})
            try:
                req=self._json_body(8192)
                if m.group(2):return self.respond(200,job_budget.move(m.group(1),req.get('to'),req.get('amount'),req.get('note'),actor=user,key=__import__('once').new_id(req)))
                return self.respond(200,{'budget':job_budget.set_budget(m.group(1),req.get('amount'),req.get('note'),actor=user,was=req.get('was'))})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except ValueError as exc:return self.respond(400,{'error':str(exc)})
        m=re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})/fee-tick',url)
        if m:
            # 1C69 · the manager's / the COO's tick on one fee (Analysis page) — each role ticks only its own
            n=int(self.headers.get('Content-Length','0') or 0)
            if not 0<n<=4096:return self.respond(413,{'error':'Tick request too large'})
            try:req=json.loads(self.rfile.read(n).decode('utf-8'))
            except (ValueError,UnicodeDecodeError):return self.respond(400,{'error':'Invalid tick request'})
            if not isinstance(req,dict):return self.respond(400,{'error':'Invalid tick request'})
            if not access.allowed(user,'quotation','view'):return self.respond(403,{'error':'Your account cannot open jobs'})
            as_=str(req.get('as') or '')
            if as_ not in quotation_board.FEE_CHECK_ROLES:return self.respond(400,{'error':'Tick as the manager or as the COO'})
            if not quotation_board.may_tick(user,as_):   # 1C91: the manager's tick goes with the Approve right
                return self.respond(403,{'error':'Only the %s can tick this' % ('approver' if as_=='manager' else 'COO')})
            try:return self.respond(200,quotation_board.fee_check(m.group(1),str(req.get('rowId') or ''),as_,bool(req.get('on')),actor=user))
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except ValueError as exc:return self.respond(400,{'error':str(exc)})
        m=re.fullmatch(r'/api/quotation-board/([a-fA-F0-9-]{36})/management-decision',url)
        if m:
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=500000:return self.respond(413,{'error':'Approval request too large'})
                req=json.loads(self.rfile.read(n).decode('utf-8'))
                if not isinstance(req,dict):raise ValueError('Invalid management decision')
                action=req.get('action')
                if action!='coo_review' and not access.allowed(user,'quotation','edit'):   # 1C52: see the gate
                    return self.respond(403,{'error':'Your account is not authorized for quotation (edit)'})
                # 1C36: two levels — the manager approves (finalize); the COO only reviews afterwards
                # 1C91: approving, returning and sending on to the COO go with the Approve right (managers unless an
                # administrator took it away, or anyone an administrator gave it to) — the approver need not be a manager
                approver=access.can_approve(user)
                expected={'to_manager':('user','manager','coo','admin'),'coo_review':('user','manager','coo','admin')}
                if action in ('to_coo','to_preparing','finalize'):
                    if not approver:return self.respond(403,{'error':'Approving needs the Approve right (User Management → Approve)'})
                elif action not in expected or user['role'] not in expected[action]:
                    return self.respond(403,{'error':'This workflow action requires the correct approval role'})
                if action=='coo_review' and not access.can_review(user):   # 1C52: the Review right, set per account
                    import record_review
                    return self.respond(403,{'error':record_review.NO_RIGHT})
                if user['role']=='coo' and action=='to_preparing' and quotation_board.get_status(m.group(1))=='Manager Approved':
                    # 1C23: the COO decides on the invoice, not on a quotation waiting for it
                    return self.respond(403,{'error':'The manager approved this quotation — it waits for the invoice. The COO approves it through AI Verification.'})
                if user['role'] not in ('admin','coo') and action=='to_preparing':
                    current=quotation_board.current_status(quotation_board.get_doc(m.group(1)))
                    if current=='Manager Review' and not approver:
                        return self.respond(403,{'error':'Only an approver may return a quotation under review'})
                try:before=quotation_board.get_status(m.group(1))   # V1C·19: rejected by the COO vs. returned by the manager
                except Exception:before=''
                if action=='to_preparing' and before=='Finalized':
                    # 1D05: the approved job is opened again — not while an invoice of it is approved (that invoice was checked
                    # against these very prices)
                    held=[str(r.get('invoiceRef') or '') for r in verification.records_for_quote(m.group(1)) if r.get('workflowStage') in ('WITH_COO','COO_APPROVED')]
                    if held:return self.respond(409,{'error':'Invoice '+', '.join(held[:5])+' of this job is already approved in AI Verification. Return that invoice to the user first, then send the job back.'})
                result=quotation_board.decision_action(m.group(1),action,req.get('credential'),req.get('signature',''),req.get('reason',''),req.get('supplier_id',''),actor=user)
                if result.get('again'):return self.respond(200,{**result,'notified':{}})   # 1D31: already done — nobody is told twice
                q=result.get('quotation') or {};meta=q.get('meta') or {}
                info={'label':job_numbers.display(q.get('quotationNumber')) or meta.get('project') or 'New job','project':meta.get('project') or '','reason':str(req.get('reason') or '')[:500],'from':before,
                      'supplier':next((x.get('name') for x in q.get('suppliers') or [] if x.get('id')==q.get('selectedSupplierId')),'') if result.get('status')=='Finalized' else ''}
                info.update(quotation_board.step_people(q.get('decisionHistory')))   # 1D05: who sent it, who approved it
                # 1C68: approved → its work order is there at once (a Draft to check and issue); never stops the approval
                import workorders
                # 1C91: decided by where the job really is after the action — the COO's "Mark as reviewed" answers "COO
                # Reviewed" while the job stays approved, and that label was taken for a withdrawn approval: the work
                # order made at the approval was deleted
                try:after=quotation_board.current_status(result.get('quotation') or quotation_board.get_doc(m.group(1)))
                except Exception:after=result.get('status')
                if after in workorders.FROM_STATUSES and before not in workorders.FROM_STATUSES:
                    try:result['workOrder']=workorders.ensure_from_quotation(quotation_board.get_doc(m.group(1)),user)
                    except Exception as exc:result['workOrder']={'skipped':str(exc)[:200]}
                elif before in workorders.FROM_STATUSES and after not in workorders.FROM_STATUSES:
                    try:result['workOrderRemoved']=workorders.drop_auto_drafts(m.group(1),user)
                    except Exception:pass
                    try:   # 1D05: a work order that was issued, or changed by hand, stays: said, so nobody forgets it
                        left=workorders.live_for(m.group(1))
                        result['workOrdersLeft']=left[:10]
                        if left:info['left']='; '.join(' '.join(filter(None,(x['woNo'],x['supplier'],'('+x['status']+')'))) for x in left[:5])
                    except Exception:pass
                result['notified']=self._notify('quotation',m.group(1),result.get('status'),user,info,q.get('createdByUserId'))
                if result.get('status')=='Manager Approved':
                    # 1C23: the invoice may already have been approved by the COO — then the quotation is finalized now
                    linked=[r for r in verification.records_for_quote(m.group(1))]
                    if linked and all(r.get('workflowStage')=='COO_APPROVED' for r in linked):
                        last=linked[-1]
                        result['invoiceFinalize']=self._quotation_follows_invoice({'quoteId':m.group(1),'workflowStage':'COO_APPROVED','supplierId':last.get('supplierId'),'invoiceRef':last.get('invoiceRef')},'',user)
                        try:
                            fresh=quotation_board.get_doc(m.group(1));result['quotation']=fresh;result['status']=quotation_board.current_status(fresh)
                        except Exception:pass
                return self.respond(200,result)
            except quotation_board.QuotationConflict as exc:return self.respond(409,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc)})
            except (ValueError,TypeError,PermissionError) as exc:return self.respond(403,{'error':str(exc)})
        if url=='/api/quotation-board':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=quotation_board.MAX_DOCUMENT:return self.respond(413,{'error':'Quotation too large'})
                doc=json.loads(self.rfile.read(n).decode('utf-8'))
                if user['role']=='coo':
                    try:now_status=quotation_board.get_status(str(doc.get('id') or ''))
                    except (KeyError,ValueError,TypeError):now_status=None
                    if now_status=='Manager Approved':   # 1C23: locked while it waits for the invoice
                        return self.respond(403,{'error':'This job is approved by the manager and waits for the invoice — it cannot be changed'})
                if user['role'] not in ('admin','coo'):
                    # Never trust client-provided status: fetch current database status.
                    existing=None
                    try:existing=quotation_board.get_status(str(doc.get('id') or ''))   # status only, not the whole quotation
                    except (KeyError,ValueError,TypeError):pass
                    stage=existing or 'Preparing'
                    # V164G: a manager may prepare a quotation himself; 1C23: nobody edits a 'Manager Approved' quotation
                    # 1C91: an approver amends it under review as a manager does; a manager without the right prepares only
                    may=('Preparing','Manager Review') if access.can_approve(user) else ('Preparing',)
                    if not (existing is None and user['role']=='coo') and stage not in may:
                        return self.respond(403,{'error':{'Manager Review':'This job is with the manager. It can be changed again when it is sent back.','COO Review':'This job is with the COO. It can be changed again when it is sent back.','Manager Approved':'This job is approved by the manager and waits for the invoice — it cannot be changed'}.get(stage,'This job is approved and locked')})
                return self.respond(200,quotation_board.save_doc(doc,actor=user))
            except quotation_board.QuotationConflict as exc:return self.respond(409,{'error':str(exc),'conflict':True})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)})
        if url=='/api/supplier/quotation/excel':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=256*1024:return self.respond(413,{'error':'Supplier quotation exceeds export limit'})
                data=json.loads(self.rfile.read(n).decode('utf-8'))
                blob=quotes.draft_xlsx_bytes(data)
                self.send_response(200)
                self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                self.send_header('Content-Disposition','attachment; filename="BoilerMech_Supplier_Quotation.xlsx"')
                self.send_header('Content-Length',str(len(blob)))
                self.end_headers();self.wfile.write(blob)
            except (ValueError,TypeError,json.JSONDecodeError) as ex:self.respond(400,{'error':str(ex)})
            return
        if url=='/api/land/preview':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=land.MAX_BYTES:return self.respond(413,{'error':'Excel file must be under 24 MB'})
                name=unquote(self.headers.get('X-Original-Filename','')).strip()
                if not name.lower().endswith('.xlsx') or '/' in name or '\\' in name:return self.respond(400,{'error':'Use a named .xlsx workbook'})
                blob=self.rfile.read(n)
                result=land.preview(blob,name)
                import land_waiting;land_waiting.put(ROOT,user,name,blob)   # the import is a second step, confirmed by the person
                return self.respond(200,result)
            except (ValueError,KeyError,zipfile.BadZipFile) as exc:return self.respond(400,{'error':str(exc)})
        if url=='/api/land/inspect':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=land.MAX_BYTES:return self.respond(413,{'error':'Excel file exceeds limit'})
                name=unquote(self.headers.get('X-Original-Filename','')).strip()
                if not name.lower().endswith('.xlsx') or '/' in name or '\\' in name:raise ValueError('Use an XLSX workbook')
                blob=self.rfile.read(n)
                import generic_excel
                specs=generic_excel.detect(blob)
                if not specs:raise ValueError('This workbook has no table with headings.')
                import land_waiting;sha=land_waiting.put(ROOT,user,name,blob)['sha256']
                return self.respond(200,{'ok':True,'sha256':sha,'filename':name,'mapping_mode':'needs-manual-mapping','mapping_specs':specs,'sheets':{}})
            except (ValueError,KeyError,zipfile.BadZipFile) as exc:return self.respond(400,{'error':str(exc)})
        if url=='/api/land/remap':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=100000:return self.respond(413,{'error':'Mapping too large'})
                data=json.loads(self.rfile.read(n).decode('utf-8'))
                import land_waiting;meta,blob=land_waiting.load(ROOT,user)
                if not blob:   # 1C92: plain words, not a server path
                    return self.respond(409,{'error':'No land file is waiting to be imported any more — upload it again to see the preview.'})
                if data.get('sha256')!=meta['sha256'] or hashlib.sha256(blob).hexdigest()!=meta['sha256']:raise ValueError('Preview expired')
                import generic_excel
                specs=data.get('mapping')
                if not isinstance(specs,dict):raise ValueError('Missing mapping specification')
                # Restrict to visible worksheets and discovered headers; never accept arbitrary SQL fields/columns.
                original=generic_excel.detect(blob)
                if not set(specs).issubset(original) or not specs:raise ValueError('Invalid worksheet names')
                mapped={}
                for name,item in specs.items():
                    if not isinstance(item,dict):raise ValueError('Invalid worksheet definition')
                    base=original[name]
                    if item.get('header_row')!=base['header_row']:raise ValueError('Header row changed: '+name)
                    columns=item.get('mapping')
                    if not isinstance(columns,dict) or not set(columns).issubset(generic_excel.ALIASES):raise ValueError('Unsupported field mapping')
                    mapped[name]={'header_row':base['header_row'],'headers':base['headers'],'mapping':columns}
                generic_excel.validate(mapped)
                result=land.preview(blob,meta['name'],mapping=mapped)
                meta['mapping']=mapped;meta['corrections']=[]
                land_waiting.update(ROOT,user,meta)
                return self.respond(200,result)
            except (ValueError,KeyError,OSError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)})
        if url=='/api/land/edit-preview':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=4096: return self.respond(413,{'error':'Correction request too large'})
                change=json.loads(self.rfile.read(n).decode('utf-8'))
                import land_waiting;meta,blob=land_waiting.load(ROOT,user)
                if not blob:   # 1C92: plain words, not a server path
                    return self.respond(409,{'error':'No land file is waiting to be imported any more — upload it again to see the preview.'})
                if change.get('sha256')!=meta.get('sha256') or hashlib.sha256(blob).hexdigest()!=meta['sha256']:
                    raise ValueError('Excel preview expired. Analyze workbook again.')
                sh=change.get('sheet');row=change.get('row');field=change.get('field')
                # Only rows already identified in the verified workbook may be edited.
                parsed=land.preview(blob,meta['name'],mapping=meta.get('mapping'))
                if not any(int(r['source_row'])==row for r in parsed['sheets'].get(sh,{}).get('records',[])):
                    raise ValueError('Source row not found in the preview')
                value=land.normalize_correction(sh,row,field,change.get('value'),allowed_sheets=parsed['sheets'])
                corrections=[x for x in meta.get('corrections',[]) if not (x['sheet']==sh and x['row']==row and x['field']==field)]
                corrections.append({'sheet':sh,'row':row,'field':field,'value':value})
                if len(corrections)>5000:raise ValueError('Too many corrections')
                meta['corrections']=corrections
                land_waiting.update(ROOT,user,meta)
                return self.respond(200,{'ok':True,'sheet':sh,'row':row,'field':field,'value':value,'count':len(corrections)})
            except (ValueError,KeyError,OSError,json.JSONDecodeError) as exc:
                return self.respond(400,{'error':str(exc)})
        if url=='/api/land/classify':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<2048:return self.respond(413,{'error':'Invalid classification request'})
                obj=json.loads(self.rfile.read(n).decode('utf-8'))
                result=land.classify(ROOT,obj.get('sheet'),obj.get('row_key'),obj.get('service_code'))
                excel_land_changed()
                import fee_list_live_refresh
                fee_list_live_refresh.notify_change()
                import unified_excel
                unified_excel.make_js(ROOT)
                return self.respond(200,result)
            except (ValueError,KeyError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)})
        if url=='/api/land/import':
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<4096:return self.respond(413,{'error':'Invalid import confirmation'})
                data=json.loads(self.rfile.read(n).decode('utf-8'))
                if data.get('reviewed') is not True:raise ValueError('Import blocked: review and confirm the workbook first')
                import land_waiting;meta,blob=land_waiting.load(ROOT,user)
                if not blob:   # 1C92: plain words, not a server path
                    return self.respond(409,{'error':'No land file is waiting to be imported any more — upload it again to see the preview.'})
                if data.get('sha256')!=meta['sha256'] or hashlib.sha256(blob).hexdigest()!=meta['sha256']:raise ValueError('Preview expired: please upload workbook again')
                result=land.import_file(ROOT,blob,meta['name'],corrections=meta.get('corrections',[]),mapping=meta.get('mapping'))
                land.auto_classify_unassigned(ROOT)
                excel_land_changed()
                import fee_list_live_refresh
                fee_list_live_refresh.notify_change()
                import unified_excel
                unified_excel.make_js(ROOT)
                # Keep the original workbook for source trace and human verification.
                library=ROOT/'excel_source_library';library.mkdir(exist_ok=True)
                if meta['name']=='Logistic Land to Land Analysis.xlsx':
                    temporary=library/'_incoming.xlsx';temporary.write_bytes(blob)
                    temporary.replace(library/'Logistic Land to Land Analysis.xlsx')
                    import cloud_store;cloud_store.push_later(library/'Logistic Land to Land Analysis.xlsx',ROOT)
                land_waiting.clear(ROOT,user)
                return self.respond(200,result)
            except (ValueError,KeyError,OSError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)})
        if url == '/api/pdf-library/link':
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=4096: return self.respond(413, {'error':'Invalid link request size'})
                obj=json.loads(self.rfile.read(length).decode('utf-8'))
                return self.respond(200,pdf_library.set_link(ROOT,obj.get('source_reference'),int(obj.get('document_id',0))))
            except (ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:
                return self.respond(400, {'error':str(exc)})
        if url == '/api/pdf-library/upload':
            try:
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= pdf_library.MAX_FILE_BYTES:
                    return self.respond(413, {'error':'PDF must be under 25 MB'})
                if self.headers.get('Content-Type','').split(';')[0].strip().lower() != 'application/pdf':
                    return self.respond(415, {'error':'PDF file required'})
                name = unquote(self.headers.get('X-Original-Filename',''))
                return self.respond(200, pdf_library.store(ROOT, name, self.rfile.read(length)))
            except (ValueError,RuntimeError) as exc:
                return self.respond(400, {'error':str(exc)})
        gm=re.fullmatch(r'/api/journey-guide/(\d{2})',url)
        if gm:
            # V164A: save a stage guide override (Journey edit via the gate + manager / COO / admin role).
            import journey_guide
            if self._current_user().get('role') not in journey_guide.EDIT_ROLES:return self.respond(403,{'error':'Only a manager, COO or administrator can change stage guides'})
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=64*1024:return self.respond(413,{'error':'Guide too large'})
                data=json.loads(self.rfile.read(length).decode('utf-8'))
                return self.respond(200,journey_guide.save(gm.group(1),(data or {}).get('guide'),actor=self._current_user()))
            except (journey_guide.GuideError,ValueError,TypeError,json.JSONDecodeError) as exc:
                return self.respond(400,{'error':str(exc)})
        if url in ('/api/quotation-board/fee-aliases','/api/quotation-board/fee-aliases/forget'):
            # V164A: the quotation aligner remembers confirmed wording (Quotation edit access via the gate).
            import quotation_fee_alias
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=256*1024:return self.respond(413,{'error':'Request too large'})
                data=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                if url.endswith('/forget'):return self.respond(200,quotation_fee_alias.forget(data.get('phrase'),data.get('target'),actor=self._current_user()))
                return self.respond(200,quotation_fee_alias.learn(data.get('pairs'),actor=self._current_user()))
            except (quotation_fee_alias.AliasError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:
                return self.respond(400,{'error':str(exc)})
        if url=='/api/quotation-board/packing-list/analyze':
            # V165A: packing lists (.xls / .xlsx) -> packages, arithmetic checks and a volume comparison. Nothing is saved.
            try:
                import base64, packing_list
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=90*1024*1024:return self.respond(413,{'error':'Packing lists must be under 60 MB together'})
                req=json.loads(self.rfile.read(length).decode('utf-8'))
                files=[(str(f.get('name') or 'packing list.xlsx')[:160],base64.b64decode(f.get('data') or '')) for f in (req.get('files') or [])[:10] if isinstance(f,dict)]
                if not files:return self.respond(400,{'error':'Choose one or more packing lists'})
                job=re.sub(r'[^A-Za-z0-9-]','',str(req.get('job') or ''))[:40]
                if job:
                    import packing_scan
                    packing_scan.follow(job)                # a scan takes minutes: the page asks /progress where it is
                history,warn=[],''
                try:
                    import packing_history
                    history=packing_history.list_saved(with_packages=True)
                except Exception as exc:warn='Saved packing lists unavailable: '+str(exc)[:160]
                import packing_api
                pins=packing_api.pinned()
                out=packing_list.analyze(files,history=history,standards=pins)
                out['historyWarning']=warn
                return self.respond(200,packing_api.decorate(out,history,pins))
            except (ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
            finally:
                try:
                    import packing_scan
                    packing_scan.PROGRESS.pop(packing_scan._job.__dict__.get('id'),None);packing_scan.follow(None)
                except Exception:pass
        if url=='/api/quotation-board/packing-list/open':
            # V165B: open a saved packing list again (no upload) and plan it against the other saved lists.
            import packing_history, packing_list
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=4096:return self.respond(413,{'error':'Request too large'})
                body=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                rid=str(body.get('id') or '')
                saved=packing_history.list_saved(with_packages=True)
                cur=next((h for h in saved if h['id']==rid),None)
                if not cur:return self.respond(404,{'error':'Packing list not found'})
                import packing_api
                pins=packing_api.pinned()
                out=packing_api.decorate(packing_list.analyze_saved(cur,saved,str(body.get('ref') or '')[:80] or None,pins),saved,pins)
                try:                                                                 # 1D66: the plans saved for it; without them the list still opens
                    import packing_advice
                    out['advice']={cur['label']:{'id':rid,**packing_advice.of(rid)}}
                except Exception as exc:print('saved packing plans: '+str(exc)[:200],flush=True)
                return self.respond(200,out)
            except (ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/packing-list/advice':
            # 1D66: the plan of a list saved for everybody (containers or lorries); plan null takes it off again
            import packing_advice
            try:
                req=self._json_body(3*1024*1024)
                if req.get('plan') is None:return self.respond(200,packing_advice.drop(req.get('id'),req.get('kind'),actor=self._current_user()))
                return self.respond(200,{'saved':packing_advice.put(req.get('id'),req.get('kind'),req.get('plan'),actor=self._current_user())})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except (packing_advice.AdviceError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url in ('/api/quotation-board/packing-list/drafts/diff','/api/quotation-board/packing-list/drafts/status','/api/quotation-board/packing-list/drafts/restore'):
            # 1C80: a list read from a file against the saved list it is the next draft of · mark a list final (or a
            # draft again) · bring an earlier draft back (the current rows are kept as a draft first)
            import packing_drafts,packing_history
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=8*1024*1024:return self.respond(413,{'error':'Request too large'})
                req=json.loads(self.rfile.read(length).decode('utf-8'))
                if not isinstance(req,dict):return self.respond(400,{'error':'Nothing to do'})
                kind=url.rsplit('/',1)[1]
                if kind=='diff':
                    lst=req.get('list') if isinstance(req.get('list'),dict) else {}
                    return self.respond(200,packing_drafts.compare_upload(req.get('id'),lst.get('packages')))
                if kind=='status':return self.respond(200,packing_drafts.set_status(req.get('id'),req.get('status'),actor=self._current_user()))
                return self.respond(200,packing_drafts.restore(req.get('id'),req.get('no'),actor=self._current_user()))
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except (packing_drafts.DraftError,packing_history.HistoryError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/packing-list/load-ai':
            # 1C82: Claude checks a lorry load plan (packing_load_ai.py): stacking rules per package, and tips — nothing is saved
            import packing_load_ai,ai_agent
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=600*1024:return self.respond(413,{'error':'Request too large'})
                body=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                if not packing_load_ai.enabled():return self.respond(200,{'off':True,'error':'The AI check needs Claude (ANTHROPIC_API_KEY in the .env file)'})
                return self.respond(200,packing_load_ai.review(body))
            except (packing_load_ai.LoadAIError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
            except ai_agent.AIUnavailable as exc:      # 1C99: Claude used up or away — the system's own plan stands
                print('Packing AI: '+str(exc)[:200],flush=True)
                return self.respond(200,{'off':True,'error':'Claude is not available right now. The plan on this page was worked out by the system and can be used as it is — try the check again later.'})
            except Exception as exc:
                return self.respond(200,{'error':'The AI check did not answer — try again in a minute ('+type(exc).__name__+')'})
        if url=='/api/quotation-board/lorry-fleet':
            # 1C82: save the lorry types (every figure checked; edit access on the quotation board)
            import lorry_fleet
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=200*1024:return self.respond(413,{'error':'Request too large'})
                body=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                return self.respond(200,lorry_fleet.save(body.get('fleet') if isinstance(body,dict) else None,actor=self._current_user()))
            except (lorry_fleet.FleetError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/packing-list/combine-ai':
            # 1C79: Claude checks the combine steps of a draft list and adds ideas (packing_combine_ai.py) — nothing is saved
            import packing_combine_ai,ai_agent
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=400*1024:return self.respond(413,{'error':'Request too large'})
                body=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                if not packing_combine_ai.enabled():return self.respond(200,{'off':True,'error':'The AI check needs Claude (ANTHROPIC_API_KEY in the .env file)'})
                return self.respond(200,packing_combine_ai.review(body))
            except (packing_combine_ai.CombineError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
            except ai_agent.AIUnavailable as exc:      # 1C99: Claude used up or away — the system's own plan stands
                print('Packing AI: '+str(exc)[:200],flush=True)
                return self.respond(200,{'off':True,'error':'Claude is not available right now. The plan on this page was worked out by the system and can be used as it is — try the check again later.'})
            except Exception as exc:
                return self.respond(502,{'error':'The AI check did not answer — try again in a minute ('+type(exc).__name__+')'})
        if url in ('/api/quotation-board/packing-list/insight','/api/quotation-board/packing-list/compare'):
            # V1A: explain a list against another saved list / compare saved lists side by side (nothing is saved)
            import packing_history, packing_list, packing_insight
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=8*1024*1024:return self.respond(413,{'error':'Request too large'})
                body=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                saved=packing_history.list_saved(with_packages=True)
                if url.endswith('/compare'):
                    ids=[str(i) for i in (body.get('ids') or [])][:8]
                    pick=[h for h in saved if h['id'] in ids]
                    if len(pick)<2:return self.respond(400,{'error':'Choose two or more saved packing lists'})
                    out=packing_list.compare([{'label':h['label'],'packages':h['packages']} for h in pick])
                    out['totals']={h['label']:h.get('totals') or {} for h in pick}
                    out['deep']=packing_insight.deep_compare([{'label':h['label'],'packages':h['packages'],'info':h.get('info') or {}} for h in pick])
                    a,b=pick[0],min(pick[1:],key=lambda h:(h.get('totals') or {}).get('cbm') or 9e9)
                    out['bridge']=packing_insight.bridge({'label':a['label'],'packages':a['packages']},{'label':b['label'],'packages':b['packages']})
                    return self.respond(200,out)
                item=packing_history.clean_list(body.get('list'))
                others=[h for h in saved if h['label']!=item['label']]
                for e in (body.get('extra') or [])[:9]:
                    e=packing_history.clean_list(e)
                    if e['label']==item['label']:continue
                    # V1C·7: a list uploaded together with this one stands in for its saved copy of the same name
                    others=[h for h in others if h['label']!=e['label']]+[e]
                import packing_api
                plan=packing_list.reduction_plan(item,others,packing_api.pinned()) if others else None
                return self.respond(200,packing_insight.insight(item,others,plan,body.get('issues') or [],str(body.get('ref') or '')[:80] or None))
            except (packing_history.HistoryError,ValueError,TypeError,AttributeError,KeyError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/packing-list/complete':
            # V1C·7: a package on the sheet without weight / size gets them by hand; the list is read again as a whole
            # (nothing is saved here — the page saves the completed list like any other).
            import packing_history, packing_list, packing_api
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=8*1024*1024:return self.respond(413,{'error':'Request too large'})
                body=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                done=packing_history.measure(packing_history.clean_list(body.get('list')),body.get('sizes'))
                saved=packing_history.list_saved(with_packages=True)
                others=[h for h in saved if h['label']!=done['label']]
                for e in (body.get('extra') or [])[:9]:
                    e=packing_history.clean_list(e)
                    if e['label']==done['label']:continue
                    e['unmeasured']=(e.get('info') or {}).get('unmeasured') or []
                    others=[h for h in others if h['label']!=e['label']]+[e]
                pins=packing_api.pinned()
                out=packing_list.analyze_saved(done,[done]+others,str(body.get('ref') or '')[:80] or None,pins)
                return self.respond(200,packing_api.decorate(out,others,pins))
            except (packing_history.HistoryError,ValueError,TypeError,AttributeError,KeyError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/packing-list/correct':
            # V1C·9: a list corrected by hand — a value the scan could not prove, a typing slip, a missing package. The list
            # is worked out again as a whole (nothing is saved here — the page saves it like any other list).
            import packing_history, packing_list, packing_api
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=8*1024*1024:return self.respond(413,{'error':'Request too large'})
                body=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                done=packing_history.correct(packing_history.clean_list(body.get('list')),body.get('edits'))
                saved=packing_history.list_saved(with_packages=True)
                others=[h for h in saved if h['label']!=done['label']]
                for e in (body.get('extra') or [])[:9]:
                    e=packing_history.clean_list(e)
                    if e['label']==done['label']:continue
                    e['unmeasured']=(e.get('info') or {}).get('unmeasured') or []
                    others=[h for h in others if h['label']!=e['label']]+[e]
                pins=packing_api.pinned()
                out=packing_list.analyze_saved(done,[done]+others,str(body.get('ref') or '')[:80] or None,pins)
                return self.respond(200,packing_api.decorate(out,others,pins))
            except (packing_history.HistoryError,ValueError,TypeError,AttributeError,KeyError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url in ('/api/quotation-board/packing-list/standard','/api/quotation-board/packing-list/size','/api/quotation-board/packing-list/plan'):
            # V1C·5: decisions from the packing pages — the standard packing of a component, the real size of an item,
            # a packing plan worked out in the 3D view. Small JSON documents; value null removes the entry.
            import packing_store, packing_api
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=600*1024:return self.respond(413,{'error':'Request too large'})
                body=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                kind=url.rsplit('/',1)[1]
                key=str(body.get('key') or body.get('label') or '')[:200]
                if kind=='plan':key=packing_store.plan_key(key)
                value=body.get('value')
                if value is None:return self.respond(200,packing_store.delete(kind,key,actor=self._current_user()))
                if kind=='standard':
                    value={'list':' '.join(str((value or {}).get('list') or '').split())[:80]}
                    if len(value['list'])<2:return self.respond(400,{'error':'Choose the packing list to use as the standard'})
                if kind=='plan':value=packing_api.clean_plan(value)
                return self.respond(200,packing_store.put(kind,key,value,actor=self._current_user()))
            except (packing_store.StoreError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        em=re.fullmatch(r'/api/quotation-board/packing-list/history/([a-fA-F0-9-]{36})/edit',url)
        if em:
            # V1C·8: correct a saved list by hand — name, customer, serial no., date, boiler model (packages untouched).
            import packing_history
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=20*1024:return self.respond(413,{'error':'Request too large'})
                req=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                return self.respond(200,packing_history.edit(em.group(1),req.get('fields'),actor=self._current_user()))
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except (packing_history.HistoryError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/packing-list/history':
            # V165B: save a checked packing list for later comparison (same name replaces the earlier copy).
            import packing_history
            try:
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=8*1024*1024:return self.respond(413,{'error':'Packing list too large'})
                req=json.loads(self.rfile.read(length).decode('utf-8')) or {}
                as_label=req.get('as') if isinstance(req.get('as'),str) and 2<=len(req.get('as').strip())<=80 else None   # 1C80: the next draft of this saved list
                return self.respond(200,packing_history.save(req.get('list'),actor=self._current_user(),as_label=as_label))
            except (packing_history.HistoryError,ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(400,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/supplier-quote/alternates':
            # 1C26 cloud: the extra readings of a quotation picture, made only when the normal reading does not add up
            try:
                import quote_pages
                req=self._json_body(4096)
                return self.respond(200,{'alternates':quote_pages.alternates_for(req.get('ref'))})
            except KeyError as exc:return self.respond(410,{'error':str(exc).strip("'")})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:200]})
        if url.startswith('/api/quotation-lorry-quotes'):
            # 1C77 · Shipping › Lorry Quotes (Quotation edit — the gate checked it)
            import lorry_quotes
            try:
                req=self._json_body(200000)
                if url=='/api/quotation-lorry-quotes':return self.respond(200,{'quote':lorry_quotes.create(req.get('quote'),user)})
                rq=re.fullmatch(r'/api/quotation-lorry-quotes/([a-fA-F0-9-]{36})/replace',url)   # 1C85: a new quotation replaces it (reason required)
                if rq:
                    q=lorry_quotes.replace(rq.group(1),req.get('quote'),req.get('reason'),user)
                    return self.respond(200,{'quote':q,'told':[] if q.pop('again',None) else self._tell_replaced('lorryquote',q,user)})
                um=re.fullmatch(r'/api/quotation-lorry-quotes/([a-fA-F0-9-]{36})(/delete)?',url)
                if um:
                    if um.group(2):
                        gone=lorry_quotes.delete(um.group(1),user)
                        try:import quote_documents;quote_documents.forget('lorry',um.group(1))
                        except Exception:pass
                        return self.respond(200,gone)
                    return self.respond(200,{'quote':lorry_quotes.update(um.group(1),req.get('quote'),user,req.get('reason'))})
                return self.respond(404,{'error':'Not found'})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except lorry_quotes.QuoteError as exc:return self.respond(409 if 'a moment ago' in str(exc) else 422,{'error':str(exc)[:300]})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url.startswith('/api/quotation-packing-photos'):
            # 1C77 · photos of a saved packing list (Quotation edit, like the Packing List — the gate checked it)
            import packing_photos
            try:
                ph=re.fullmatch(r'/api/quotation-packing-photos/([a-fA-F0-9-]{36})/photo',url)
                if ph:
                    n=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<n<=packing_photos.MAX_FILE:return self.respond(413,{'error':'A photo must be under 8 MB'})
                    hd=lambda k:unquote(self.headers.get(k,'') or '')
                    return self.respond(200,packing_photos.add_photo(ph.group(1),self.rfile.read(n),hd('X-Target'),hd('X-Original-Filename'),hd('X-Caption'),user))
                req=self._json_body(60000)
                am=re.fullmatch(r'/api/quotation-packing-photos/([a-fA-F0-9-]{36})/albums',url)
                if am:return self.respond(200,packing_photos.save_albums(am.group(1),req.get('albums'),user))
                pm=re.fullmatch(r'/api/quotation-packing-photos/([a-fA-F0-9-]{36})/([a-f0-9]{12})/(edit|delete)',url)
                if pm:
                    if pm.group(3)=='delete':return self.respond(200,packing_photos.remove_photo(pm.group(1),pm.group(2),user))
                    return self.respond(200,packing_photos.edit_photo(pm.group(1),pm.group(2),req,user))
                return self.respond(404,{'error':'Not found'})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except packing_photos.PhotoError as exc:return self.respond(409 if 'same moment' in str(exc) else 422,{'error':str(exc)[:300]})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url.startswith('/api/deliveries'):
            # 1C59 · Delivery log (Quotation edit, like Request / Work Orders — the gate checked it)
            import deliveries
            try:
                ph=re.fullmatch(r'/api/deliveries/([a-fA-F0-9-]{36})/photo',url)
                if ph:
                    n=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<n<=deliveries.MAX_FILE:return self.respond(413,{'error':'A photo or PDF must be under 8 MB'})
                    hd=lambda k:unquote(self.headers.get(k,'') or '')
                    return self.respond(200,deliveries.add_photo(ph.group(1),self.rfile.read(n),hd('X-Step'),hd('X-Original-Filename'),
                                                                 hd('X-Taken-At'),hd('X-Note'),user))
                req=self._json_body(200000)
                if url=='/api/deliveries':return self.respond(200,{'delivery':deliveries.save(req,user)})
                # 1C63: the standard photo / document list for new deliveries (managers and admins)
                dk=re.fullmatch(r'/api/deliveries/([a-fA-F0-9-]{36})/driver-link(/stop|/release)?',url)
                if dk:   # 1C63: a link for the driver (photos and times of this delivery only), or stop it
                    if dk.group(2)=='/stop':return self.respond(200,{'delivery':deliveries.driver_link_stop(dk.group(1),user)})
                    if dk.group(2)=='/release':return self.respond(200,{'delivery':deliveries.driver_link_release(dk.group(1),user)})
                    out=deliveries.driver_link_make(dk.group(1),user,req.get('label') or '',req.get('days') or 7,req.get('autoStop',True)!=False,req.get('phone'))
                    base=self._base_url()
                    if base:out['url']=base.rstrip('/')+out['path']   # the address phones can reach (BM_PUBLIC_URL), else this one
                    return self.respond(200,out)
                if url=='/api/deliveries/steps':return self.respond(200,{'teamSteps':deliveries.set_team_steps(None if req.get('reset') else req.get('steps'),user)})
                # 1C63: the part of the delivery number before the dash (managers and admins); the number after it runs on
                if url=='/api/deliveries/numbering':return self.respond(200,deliveries.set_number_prefix(None if req.get('reset') else req.get('prefix'),user))
                pm=re.fullmatch(r'/api/deliveries/([a-fA-F0-9-]{36})/photo/([a-f0-9]{12})/(delete|read)',url)
                if pm:
                    if pm.group(3)=='delete':return self.respond(200,{'delivery':deliveries.remove_photo(pm.group(1),pm.group(2),user)})
                    return self.respond(200,deliveries.ai_read(pm.group(1),pm.group(2),user,auto=bool(req.get('auto'))))
                dm=re.fullmatch(r'/api/deliveries/([a-fA-F0-9-]{36})/delete',url)
                if dm:return self.respond(200,deliveries.delete(dm.group(1),user))
                return self.respond(404,{'error':'Not found'})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except deliveries.Conflict as exc:return self.respond(409,{'error':str(exc)})
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except ai_agent_unavailable() as exc:return self.respond(503,{'error':str(exc)[:200]})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url.startswith('/api/quotation-workorders'):
            # 1C37 · Work Orders: save / issue / revise / cancel, the letterhead & terms, and the Excel import
            import workorders
            rv=re.fullmatch(r'/api/quotation-workorders/([a-fA-F0-9-]{36})/review',url)
            if rv:   # 1C52: the Review right is enough — no edit access needed to review
                try:
                    if not access.allowed(user,'workorder','view'):return self.respond(403,{'error':'Work Orders access is required'})
                    return self.respond(200,{'order':workorders.review(rv.group(1),self._json_body(20000).get('note'),user)})
                except PermissionError as exc:return self.respond(403,{'error':str(exc)})
                except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
                except workorders.Conflict as exc:return self.respond(409,{'error':str(exc)})
                except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
            if user['role'] not in ('admin','coo') and not access.allowed(user,'workorder','edit'):
                return self.respond(403,{'error':'Work Orders Edit access is required'})
            try:
                if url=='/api/quotation-workorders/import-items':   # 1C63: items from an Excel, CSV or PDF
                    n=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<n<=15*1024*1024:return self.respond(413,{'error':'The file must be under 15 MB'})
                    return self.respond(200,workorders.import_items(self.rfile.read(n),unquote(self.headers.get('X-Original-Filename',''))))
                if url=='/api/quotation-workorders/import':
                    n=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<n<=15*1024*1024:return self.respond(413,{'error':'The Excel file must be under 15 MB'})
                    blob,fname=self.rfile.read(n),unquote(self.headers.get('X-Original-Filename',''))
                    try:return self.respond(200,workorders.import_excel(blob,fname))
                    except ValueError as exc:   # 1C63b: not a work order form — the page reads its items instead (no error)
                        if re.search(r'not look like a work order|blocks of the work order were not found',str(exc),re.I):return self.respond(200,{'notWorkOrder':True,'error':str(exc)[:300]})
                        raise
                sc=re.fullmatch(r'/api/quotation-workorders/([a-fA-F0-9-]{36})/signed-copy',url)
                if sc:
                    n=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<n<=workorders.SIGNED_MAX:return self.respond(413,{'error':'The signed copy must be a PDF or a photo under 15 MB'})
                    return self.respond(200,{'order':workorders.attach_signed(sc.group(1),self.rfile.read(n),unquote(self.headers.get('X-Original-Filename','')),user)})
                req=self._json_body(2000000)
                if url=='/api/quotation-workorders':return self.respond(200,{'order':workorders.save(req,user)})
                if url=='/api/quotation-workorders/settings':return self.respond(200,workorders.save_settings(req,user))
                wm=re.fullmatch(r'/api/quotation-workorders/([a-fA-F0-9-]{36})/(issue|revise|cancel)',url)
                if wm:
                    wid,act=wm.groups()
                    if act=='issue':return self.respond(200,{'order':workorders.issue(wid,user)})
                    if act=='revise':return self.respond(200,{'order':workorders.revise(wid,req.get('reason'),user)})
                    return self.respond(200,{'order':workorders.cancel(wid,req.get('reason'),user)})
                return self.respond(404,{'error':'Not found'})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except workorders.Conflict as exc:return self.respond(409,{'error':str(exc)})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url=='/api/quote-data/export':
            # 1D19 · Quote Data in Excel: the page's own tables laid out with the logo and lines (nothing is stored)
            try:
                import quote_data_export
                req=self._json_body(4000000)
                blob=quote_data_export.make(req)
                self.send_response(200)
                self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                self.send_header('Content-Disposition','attachment; filename="'+quote_data_export.file_name(req.get('file'))+'"')
                self.send_header('Content-Length',str(len(blob)));self.send_header('Cache-Control','no-store')
                self.end_headers();self.wfile.write(blob);return
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url.startswith('/api/price-requests'):return self._price_requests_api('POST',url,user)   # 1D30
        if url.startswith('/api/quote-records'):
            # 1C52 · quote records: supplier + From → To (master list) + the scanned quotation's rates
            import quote_records
            if url=='/api/quote-records/read-text':
                # 1C87: the supplier's quotation read from its own text on the server, without AI — the fee tables, fees written
                # as text, included / at cost / if incurred, charges in the terms, percentages, the printed totals (nothing is stored)
                try:
                    import quote_text_read,supplier_document_import as sdi
                    length=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<length<=sdi.MAX_BYTES:return self.respond(413,{'error':'File must be under 25 MB'})
                    name=unquote(self.headers.get('X-Original-Filename','')).strip()
                    blob=self.rfile.read(length)
                    with _PDF_TURN:got=quote_text_read.read(blob,name)
                    import route_side
                    return self.respond(200,route_side.fill_direction(got))   # 1D19
                except ValueError as exc:return self.respond(422,{'error':str(exc)})
                except Exception as exc:return self.respond(500,{'error':'This file could not be read: '+type(exc).__name__})
            if url=='/api/quote-records/second-look':
                # 1D37: a scan read by AI is compared with a second, slower reading after it is on the page (nothing is stored, no credit)
                try:
                    import ai_quote_read
                    length=int(self.headers.get('Content-Length','0') or 0);n=int(self.headers.get('X-Record-Bytes','0') or 0)
                    if not 0<length<=ai_quote_read.MAX_FILE+400000 or not 0<n<=400000 or n>=length:return self.respond(413,{'error':'File must be under 12 MB'})
                    rec=json.loads(self.rfile.read(n));blob=self.rfile.read(length-n)
                    return self.respond(200,ai_quote_read.check_again(blob,unquote(self.headers.get('X-Original-Filename','')).strip(),rec))
                except ValueError as exc:return self.respond(422,{'error':str(exc)[:200]})
                except Exception as exc:return self.respond(500,{'error':'Not checked: '+type(exc).__name__})
            if url=='/api/quote-records/read':
                # 1C85: the supplier's quotation file → a quote record draft read by Claude (nothing is stored)
                try:
                    import ai_quote_read
                    length=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<length<=ai_quote_read.MAX_FILE:return self.respond(413,{'error':'File must be under 12 MB for the AI reading'})
                    name=unquote(self.headers.get('X-Original-Filename','')).strip()
                    import route_side                    # 1D36: the system when it can prove its reading (no credit), else the strong model at once
                    blob=self.rfile.read(length);part=self.headers.get('X-Mail-Part','')
                    if re.fullmatch(r'\d',part):          # 1D43: one of the several quotations in this e-mail, as the file it is
                        import eml_files,mail_parts
                        data,_=mail_parts.part(eml_files.read(blob,name),int(part))
                        self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(len(data)));self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store')
                        self.end_headers();self.wfile.write(data);return
                    got=ai_quote_read.read_saving(blob,name,later=self.headers.get('X-Check-Later')=='1',split=self.headers.get('X-Mail-Split')=='1')
                    got.pop('cost',None)                 # 1D45 (asked): what a reading costs is not for the people who use the page
                    return self.respond(200,route_side.fill_direction(got))   # 1D19
                except ValueError as exc:return self.respond(422,{'error':str(exc)})
                except Exception as exc:return self.respond(502,{'error':'AI reading not available: '+type(exc).__name__})
            fm=re.fullmatch(r'/api/quote-records/files/(record|lorry)/([a-fA-F0-9-]{36})',url)
            if fm:   # 1D41: the supplier's file kept with the quotation
                if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                try:
                    import quote_documents,supplier_document_import as sdi
                    length=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<length<=sdi.MAX_BYTES:return self.respond(413,{'error':'File must be under 25 MB'})
                    return self.respond(200,{'files':quote_documents.add(fm.group(1),fm.group(2),self.rfile.read(length),unquote(self.headers.get('X-Original-Filename','')).strip(),user)})
                except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
                except ValueError as exc:return self.respond(422,{'error':str(exc)[:200]})
            try:
                req=self._json_body(400000)
                if url=='/api/quote-records':
                    swapped=[];rec=quote_records.save(req,user,swapped=swapped)
                    for sw in swapped:self._tell_replaced('quote',sw,user)   # 1D55: the managers and the COO are told, as for a whole quotation
                    return self.respond(200,{'record':rec,**({'swapped':[{'id':sw['id'],'recordNo':sw['recordNo'],'fees':len(sw['history'][0]['changes']),'out':bool(sw.get('withdrawn'))} for sw in swapped]} if swapped else {})})
                rm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/replace',url)   # 1C83: a new quotation replaces the rates (reason required)
                if rm:
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    rec=quote_records.replace(rm.group(1),req.get('record'),req.get('reason'),user)
                    return self.respond(200,{'record':rec,'told':[] if rec.pop('again',None) else self._tell_replaced('quote',rec,user)})   # 1C85: the managers and the COO are told
                hm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/(hide|show)',url)   # 1D41: a fee that is not needed for now
                if hm:
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    at=req.get('at');at='all' if at=='all' and hm.group(2)=='show' else [a for a in (at if isinstance(at,list) else [at]) if isinstance(a,int) and not isinstance(a,bool)]
                    return self.respond(200,{'record':quote_records.hide(hm.group(1),at,hm.group(2)=='hide',req.get('rev'),user)})
                nm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/project',url)   # 1D41: the number of a quotation saved without one
                if nm:
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    return self.respond(200,{'record':quote_records.set_project(nm.group(1),req.get('project'),req.get('rev'),user)})
                if url=='/api/quote-records/also':   # 1D49: the quotations of an earlier project used for another project number too
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    return self.respond(200,{'records':quote_records.share(req.get('ids'),req.get('project'),req.get('on') is not False,user)})
                bm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/(undelete|putback)',url)   # 1D55: a deleted quotation, or a replaced price, is there again
                if bm:
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    return self.respond(200,{'record':quote_records.undelete(bm.group(1),user) if bm.group(2)=='undelete' else quote_records.put_back(bm.group(1),req.get('at'),req.get('rev'),user)})
                if url=='/api/quote-records/purge':   # 1D65 (asked): deleted ones out of the list for good
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    return self.respond(200,quote_records.purge(req.get('ids'),user))
                if url=='/api/quote-records/delete-project':   # 1D64 (asked): a project number out of Quote Data; asked first (ask: true) what that does
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    used=self._quotes_used()
                    return self.respond(200,quote_records.project_plan(req.get('project'),used) if req.get('ask') else quote_records.delete_project(req.get('project'),req.get('ids'),user,used))
                fm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/deletefee',url)   # 1D57: one fee, or some, out of a quotation
                if fm:
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    return self.respond(200,{'record':quote_records.drop_fees(fm.group(1),req.get('at') if isinstance(req.get('at'),list) else [req.get('at')],req.get('rev'),user)})
                dm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/delete',url)   # 1C85: deleted for good (edit access)
                if dm:   # a manager, the COO or an administrator only
                    if str((user or {}).get('role') or '').lower() not in ('admin','manager','coo'):return self.respond(403,{'error':'Only a manager, the COO or an administrator can delete a quote record'})
                    if req.get('for'):return self.respond(200,{'record':quote_records.delete_for(dm.group(1),str(req['for']),user)})   # 1D65: for one of its projects only
                    return self.respond(200,quote_records.delete(dm.group(1),user))
                am=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/(apart|merge)',url)   # 1D44: one quotation saved twice: two after all, or made one
                if am:
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    other=str(req.get('other') or '')
                    if am.group(2)=='apart':return self.respond(200,{'record':quote_records.set_apart(am.group(1),other,user)})
                    if str((user or {}).get('role') or '').lower() not in ('admin','manager','coo'):return self.respond(403,{'error':'Only a manager, the COO or an administrator can delete a quote record'})
                    return self.respond(200,{'record':quote_records.merge(am.group(1),other,user)})
                qm=re.fullmatch(r'/api/quote-records/([a-fA-F0-9-]{36})/(withdraw|restore|review)',url)
                if qm:
                    rid,act=qm.groups()
                    if act=='review':return self.respond(200,{'record':quote_records.review(rid,req.get('note'),user)})
                    if not access.allowed(user,'quotedata','edit'):return self.respond(403,{'error':'Quote Data Edit access required'})
                    return self.respond(200,{'record':quote_records.withdraw(rid,user,back=act=='restore')})
                return self.respond(404,{'error':'Not found'})
            except quote_records.SavedAlready as exc:return self.respond(409,{'error':str(exc),'same':exc.same})   # 1D44
            except quote_records.Conflict as exc:return self.respond(409,{'error':str(exc),'conflict':exc.info})   # 1C93: changed by someone else meanwhile
            except PermissionError as exc:return self.respond(403,{'error':str(exc)})
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/fee-kinds':
            # 1C73 · the section of each fee name, for reading (the Analysis "By kind", a fee typed into a sorted job) —
            # the rules and the names people mapped; no Claude call, nothing saved
            try:
                req=self._json_body(200000)
                import fee_sections
                names=[str(x)[:200] for x in (req.get('names') or []) if isinstance(x,str)][:400]
                return self.respond(200,{'map':fee_sections.kinds(names),'order':fee_sections.ORDER})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/arrange-fees':
            # 1C69 · the worksheet's fees sorted into sections (rules, the Master List mapping, Claude for unknown names)
            if not access.allowed(user,'quotation','edit'):return self.respond(403,{'error':'Job edit access is required'})
            try:
                req=self._json_body(200000)
                import fee_sections
                names=[str(x)[:200] for x in (req.get('names') or []) if isinstance(x,str)][:400]
                return self.respond(200,fee_sections.arrange(names,use_ai=req.get('ai') is not False))
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url=='/api/quotation-history/batch':
            # 1C64 · Price change vs earlier invoices: the History check's strict rule, every fee line at once (read-only)
            if not access.allowed(user,'quotation','view'):return self.respond(403,{'error':'Quotation history permission required'})
            try:
                req=self._json_body(200000)
                lines=[l for l in (req.get('lines') or []) if isinstance(l,dict)][:40]
                import fee_map
                full=self._history_ledger()
                if any(fee_map.classify(str(l.get('fee') or '')).primary=='TRANSPORT' for l in lines):full.extend(_excel_land_rows())
                # 1C64c: the suppliers' earlier quotations count too (each supplier against its own), this one left out
                try:full.extend(quotation_price_history.quote_rows(cost_history_entries(),str(req.get('docId') or '')[:80]))
                except Exception:pass
                return self.respond(200,quotation_price_history.batch(full,origin=str(req.get('origin') or '')[:200],
                    destination=str(req.get('destination') or '')[:200],lines=lines,saved=_saved_road_km(),any_route=req.get('anyRoute') is True))
            except (ValueError,TypeError,AttributeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url.startswith('/api/quotation-trips'):
            # 1C36 · Request (trips) + the register of supplier quotations already used
            import trip_requests
            rv=re.fullmatch(r'/api/quotation-trips/([a-fA-F0-9-]{36})/review',url)
            if rv:   # 1C52: the Review right is enough — no edit access needed to review
                try:
                    if not access.allowed_any(user,('quotation','quotedata'),'view'):return self.respond(403,{'error':'Quotation access is required'})
                    return self.respond(200,{'trip':trip_requests.review(rv.group(1),self._json_body(20000).get('note'),user)})
                except PermissionError as exc:return self.respond(403,{'error':str(exc)})
                except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
                except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(409,{'error':str(exc)[:300]})
            if user['role'] not in ('admin','coo') and not access.allowed_any(user,('quotation','quotedata'),'view' if url=='/api/quotation-trips/similar' else 'edit'):
                return self.respond(403,{'error':'Quotation Edit access required'})
            try:
                req=self._json_body(200000)
                if url=='/api/quotation-trips':return self.respond(200,{'trip':trip_requests.save(req,user)})
                if url=='/api/quotation-trips/similar':return self.respond(200,trip_requests.similar(req))
                if url=='/api/quotation-trips/link':
                    return self.respond(200,{'trip':trip_requests.link_quotation(str(req.get('tripId') or ''),req.get('quotationId'),req.get('quotationNumber'),req.get('how'),user)})
                if url=='/api/quotation-trips/check-content':
                    return self.respond(200,trip_requests.check_content(req.get('supplier'),req.get('lines'),str(req.get('quotationId') or '')))
                if url=='/api/quotation-trips/check-used':
                    return self.respond(200,{'used':trip_requests.check_used(str(req.get('sha') or ''),req.get('supplier'),req.get('ref'),str(req.get('quotationId') or ''))})
                if url=='/api/quotation-trips/register':
                    done=[]
                    for x in (req.get('quotes') or [])[:20]:
                        if isinstance(x,dict):
                            trip_requests.register(str(x.get('sha') or ''),x.get('supplier'),x.get('ref'),str(req.get('quotationId') or ''),str(req.get('tripId') or ''),user)
                            done.append(x.get('ref') or x.get('supplier') or '')
                    return self.respond(200,{'ok':True,'registered':done})
                return self.respond(404,{'error':'Not found'})
            except trip_requests.Conflict as exc:return self.respond(409,{'error':str(exc),'conflict':exc.info})   # 1C93: changed by someone else meanwhile
            except KeyError as exc:return self.respond(404,{'error':str(exc).strip("'")})
            except PermissionError as exc:return self.respond(409,{'error':str(exc)})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url=='/api/quotation-board/supplier-quote/extract':
            # V164A: a supplier's own quotation (PDF / Excel) -> lines for the aligner. Preview only:
            # nothing is saved and the file is not kept (Quotation edit access via the gate).
            try:
                import supplier_document_import as sdi
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=sdi.MAX_BYTES:return self.respond(413,{'error':'File must be under 25 MB'})
                name=unquote(self.headers.get('X-Original-Filename','')).strip()
                import scan_progress as _sp
                _sp.follow(re.sub(r'[^A-Za-z0-9-]','',self.headers.get('X-Scan-Job',''))[:40] or None)
                blob=self.rfile.read(length)
                try:
                    out=sdi.extract(blob,name,store=False,with_pages=True)
                    for p in list(out.get('pages') or [])+[p for s in out.get('sources') or [] for p in s.get('pages') or []]:p.pop('ruled',None);p.pop('near',None)      # 1D43: the server's own second ways to read a table
                finally:_sp.follow(None)
                try:
                    # 1C36: one supplier quotation is used for one quotation only — say where it was used before
                    import trip_requests
                    text=trip_requests.document_text(out)
                    out['sha']=trip_requests.file_sha(blob)
                    out['quoteRef']=trip_requests.quote_ref(text)
                    out['usedBefore']=trip_requests.check_used(out['sha'],'',out['quoteRef'],re.sub(r'[^a-fA-F0-9-]','',self.headers.get('X-Quotation-Id',''))[:36])
                except Exception:pass
                try:
                    import ocr_engine
                    st=ocr_engine.status();out['ocr']={'engine':st['engine'],'message':ocr_engine.message()}
                except Exception:pass
                return self.respond(200,out)
            except ValueError as exc:return self.respond(422,{'error':str(exc)})
        if url=='/api/quotation-board/supplier-quote/text-read':
            # 1D00: a quotation written in sentences, or one price for the whole job (pasted text, or a file whose fees prove
            # nothing) — read by the system, and by Claude when a price is left over; nothing is stored
            try:
                import quote_text_read,supplier_document_import as sdi
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=sdi.MAX_BYTES:return self.respond(413,{'error':'File must be under 25 MB'})
                name=unquote(self.headers.get('X-Original-Filename','')).strip() or 'pasted.txt'
                blob=self.rfile.read(length)
                if name.lower().endswith('.txt') and len(blob)>200000:return self.respond(413,{'error':'The text is too long — paste the quotation only'})
                return self.respond(200,quote_text_read.best(blob,name,ai=self.headers.get('X-Without-AI','')!='1'))
            except ValueError as exc:return self.respond(422,{'error':str(exc)})
            except Exception as exc:return self.respond(500,{'error':'This quotation could not be read: '+type(exc).__name__})
        if url=='/api/quotation-board/supplier-quote/ai-read':
            # 1C33: Claude reads the supplier's quotation when the normal reading does not add up (nothing is stored)
            try:
                import ai_quote_read
                if not ai_quote_read.enabled():return self.respond(409,{'error':'The AI reading needs Claude (ANTHROPIC_API_KEY)'})
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=ai_quote_read.MAX_FILE:return self.respond(413,{'error':'File must be under 12 MB for the AI reading'})
                name=unquote(self.headers.get('X-Original-Filename','')).strip()
                import ai_agent
                if ai_agent.paused():
                    self.rfile.read(length);return self.respond(409,{'error':'Claude is not available right now — the lines read by the system are kept','system':True})   # 1C99
                return self.respond(200,ai_quote_read.read(self.rfile.read(length),name))
            except ValueError as exc:return self.respond(422,{'error':str(exc)})
            except Exception as exc:return self.respond(502,{'error':'AI reading not available: '+type(exc).__name__})
        if url=='/api/supplier/extract':
            # V139B: supplier quotation PDF / Excel -> editable draft (nothing is submitted here).
            try:
                import supplier_document_import as sdi
                length=int(self.headers.get('Content-Length','0') or 0)
                if not 0<length<=sdi.MAX_BYTES:return self.respond(413,{'error':'File must be under 25 MB'})
                name=unquote(self.headers.get('X-Original-Filename','')).strip()
                return self.respond(200,sdi.extract(self.rfile.read(length),name))
            except ValueError as exc:return self.respond(422,{'error':str(exc)})
        sp=re.fullmatch(r'/api/(?:invoice|invoice-verification)/scan-parts/(source|look|choose|pages|page|state|finish)',url)
        if sp:
            # 1C26: a scan read page by page in separate requests (bm_big_upload.js, cloud host) — same result
            import scan_parts
            try:
                if sp.group(1)=='source':
                    n=int(self.headers.get('Content-Length','0') or 0)
                    if not 0<n<=scan_parts.MAX_BYTES:return self.respond(413,{'error':'The PDF must be under 50 MB'})
                    return self.respond(200,scan_parts.source(self.rfile.read(n),unquote(self.headers.get('X-Original-Filename','')).strip(),self.headers.get('X-Pages','')))
                req=self._json_body(4096)
                if sp.group(1)=='state':return self.respond(200,scan_parts.state(req.get('ref')))   # 1D10
                if sp.group(1)=='look':return self.respond(200,scan_parts.look(req.get('ref'),req.get('pages') or []))   # 1D81
                if sp.group(1)=='choose':return self.respond(200,scan_parts.choose(req.get('ref')))
                if sp.group(1)=='page':
                    return self.respond(200,scan_parts.page(req.get('ref'),int(req.get('page') or 0)))
                if sp.group(1)=='pages':
                    # 1C57: several pages in one request, read side by side (Claude reading: the server mostly waits)
                    pages=[int(p) for p in (req.get('pages') or [])][:12]
                    return self.respond(200,{'pages':scan_parts.pages(req.get('ref'),pages)})
                scan_result,blob,name,looks=scan_parts.finish(req.get('ref'))
                remember_scan(scan_result,blob)
                _keep_scan(scan_result,looks,blob,name)
                scan_parts.drop(req.get('ref'))
                return self.respond(200,scan_result)
            except KeyError as exc:return self.respond(410,{'error':str(exc).strip("'")})
            except (ValueError,TypeError,json.JSONDecodeError) as exc:return self.respond(422,{'error':str(exc)[:300]})
        if url not in ('/api/audit/restore','/api/invoice/reconcile','/api/state','/api/extract','/api/assistant','/api/invoice/scan','/api/invoice-verification/scan','/api/invoice/text','/api/invoice/import','/api/supplier/submit','/api/supplier/review'):
            return self.respond(404,{'error':'Unknown route'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            limit=MAX_STATE if url in ('/api/state','/api/invoice/import') else (512*1024 if url in ('/api/invoice/text','/api/supplier/submit','/api/supplier/review') else 4700*1024 if url=='/api/assistant' else 2*MAX_PDF if url.endswith('/scan') else MAX_PDF)
            if not 0<n<=limit:
                return self.respond(413,{'error':'Request too large'})
            body=self.rfile.read(n)
            if url=='/api/audit/restore':
                data=json.loads(body.decode('utf-8'))
                return self.respond(200,restore_record(int(data.get('historyIndex',-1)),str(data.get('recordId','')),actor=user))
            if url=='/api/invoice/reconcile':
                return self.respond(200,reconcile(json.loads(body.decode('utf-8'))))
            if url=='/api/supplier/submit':
                return self.respond(200,quotes.submit(json.loads(body.decode('utf-8'))))
            if url=='/api/supplier/review':
                data=json.loads(body.decode('utf-8'))
                return self.respond(200,quotes.review(int(data.get('id',0)),data))
            if url=='/api/state':
                data=job_numbers.kept(json.loads(body.decode('utf-8')))
                if (not isinstance(data,dict) or data.get('version')!=2 or
                    not isinstance(data.get('overrides'),dict) or not isinstance(data.get('archived'),dict) or
                    not isinstance(data.get('history'),list)):
                    return self.respond(400,{'error':'Invalid state schema'})
                for d in (data['overrides'],data['archived']):
                    if len(d)>50000:
                        return self.respond(413,{'error':'Too many records'})
                    for item in d.values():
                        if not isinstance(item,dict):
                            return self.respond(400,{'error':'Record must be an object'})
                try:
                    new_revision=save_state(data,self.headers.get('X-State-Revision'),actor=user)
                except StateConflict as exc:
                    return self.respond(409,{'error':str(exc),'conflict':True})
                return self.respond(200,{'ok':True,'count':len(data['overrides']),'archived':len(data['archived']),'stateRevision':new_revision})
            if url=='/api/invoice/text':
                return self.respond(200,scan_text(json.loads(body.decode('utf-8'))))
            if url=='/api/invoice/import':
                request=json.loads(body.decode('utf-8'))
                checks=reconcile(request)
                if not checks['ok']:
                    return self.respond(409,{'error':'Reconciliation failed. Correct the source lines before import.','reconciliation':checks})
                try:import cloud_store;cloud_store.ensure_data(ROOT/'data'/'Audited_Fee_Data.json',ROOT)   # 1C46
                except Exception:pass
                result=validate_and_import(DB,ROOT/'data'/'Audited_Fee_Data.json',request)
                import invoice_memory
                result['learned']=invoice_memory.learn(request)   # project, stamp handwriting, fee names (never amounts)
                # The financial import is already committed. A storage issue is disclosed,
                # never reported as if the whole import failed (which would invite duplicates).
                token=request.get('pdfScanToken')
                if token:
                    try:
                        original=request.get('sourceFile','')
                        pdf=pdf_library.finalize_scan(ROOT,token,original)
                        result['pdfEvidence']={'status':'linked','id':pdf['id'],'name':pdf['name']}
                    except (ValueError,RuntimeError,OSError) as exc:
                        result['pdfEvidence']={'status':'not_linked','error':str(exc)}
                else:
                    result['pdfEvidence']={'status':'not_scanned','note':'No scanned PDF available: upload the source PDF manually in Invoice PDF Library.'}
                try:
                    audit_actor.write_event(DB,'invoice',str(request.get('invoiceRef') or request.get('sourceFile') or 'unknown'),
                                            'IMPORT',user,detail={'result':{'imported':result.get('imported'),
                                                                           'pdfEvidence':result.get('pdfEvidence')}})
                except Exception as audit_exc:
                    # Do not conceal a committed invoice import; warn clients if the audit write fails.
                    result['auditWarning']='Fee import committed but action audit could not be recorded: '+type(audit_exc).__name__
                return self.respond(200,result)
            if url in ('/api/invoice/scan','/api/invoice-verification/scan'):
                original_name=unquote(self.headers.get('X-Original-Filename','')).strip()
                use_ocr=self.headers.get('X-OCR','1')=='1'
                if not body.startswith(b'%PDF'):
                    # V1C: a photo / screenshot of the invoice is read like a scanned page (kept as a one-page PDF)
                    import supplier_document_import as sdi
                    if not sdi._is_image(body,original_name.lower()):
                        return self.respond(400,{'error':'Not a PDF or a picture of the invoice'})
                    try:body=sdi._picture_pdf(body)
                    except ValueError as exc:return self.respond(422,{'error':str(exc)})
                    except Exception:return self.respond(400,{'error':'This picture could not be opened'})
                    original_name=(re.sub(r'\.[A-Za-z0-9]{2,5}$','',original_name) or 'invoice-photo')+'.pdf' if original_name else ''
                    use_ocr=True
                import scan_progress as _sp
                _sp.follow(re.sub(r'[^A-Za-z0-9-]','',self.headers.get('X-Scan-Job',''))[:40] or None)
                import invoice_pages                         # 1D81: a PDF of many pages: the invoice in it is found first, the rest is left alone
                try:scan_result,looks=invoice_pages.scan(body,self.headers.get('X-Pages',''),use_ocr)
                finally:_sp.follow(None)
                remember_scan(scan_result,body)
                _keep_scan(scan_result,looks,body,original_name)   # the name the evidence is kept under (a photo is kept as .pdf)
                return self.respond(200,scan_result)
            if url=='/api/assistant':
                req=json.loads(body.decode('utf-8'))
                if not isinstance(req,dict):
                    return self.respond(400,{'error':'JSON object required'})
                question=req.get('question','')
                if not isinstance(question,str) or not 1<=len(question.strip())<=1000:
                    return self.respond(400,{'error':'Please provide a question under 1000 characters'})
                history=req.get('history',[])
                if not isinstance(history,list) or len(history)>10:
                    history=[]
                memory=req.get('memory','')
                if not isinstance(memory,str) or len(memory)>1500:
                    memory=''
                # 1C49: what the person's page shows (the chat on every page sends it); at most ~16 KB, else ignored
                page=req.get('page')
                if not isinstance(page,dict) or len(json.dumps(page,ensure_ascii=False,default=str))>16000:
                    page=None
                resolved_question,used_context=contextualize(question, history, memory)
                scope=req.get('scope','auto')
                if scope not in ('auto','local','web'):
                    scope='auto'
                ids=req.get('recordIds')
                if ids is not None and (not isinstance(ids,list) or len(ids)>3000 or any(not isinstance(x,(str,int)) for x in ids)):
                    return self.respond(400,{'error':'Invalid record IDs'})
                # 1C27: Claude answers when an AI key is set (any question: records, logistics knowledge, advice);
                # without a key, or when the AI service cannot be reached, the local engine below answers as before
                ai_notice='';ctx=None
                import ai_agent
                # 1C63: files attached in the chat (a PDF, a photo, a sheet) — read by the AI with this question only
                files=[]
                if req.get('files'):
                    import ai_files
                    try:files=ai_files.clean(req.get('files'))
                    except ai_files.FileRefused as exc:return self.respond(422,{'error':str(exc)[:240]})
                    if not ai_agent.configured():return self.respond(200,ai_files.system_answer(files,question))
                elif len(body)>64*1024:
                    return self.respond(413,{'error':'The question is too long.'})
                if ai_agent.configured() and req.get('engine')!='local':
                    import scan_progress as _sp
                    job=re.sub(r'[^A-Za-z0-9-]','',self.headers.get('X-Scan-Job',''))[:40] or None
                    _sp.follow(job)
                    try:
                        user=self._current_user()
                        ctx=_AIContext(user,lambda q:_classic_answer(q))
                        hist=[h for h in history if isinstance(h,dict)]
                        res=ai_agent.ask(ctx,question,hist,memory,user,progress=lambda stage:_sp.tell('ai:'+stage[:36]),page=page,files=files)
                        res['usedConversationContext']=bool(hist)
                        return self.respond(200,res)
                    except ai_agent.AIUnavailable as exc:
                        print('Ask AI: '+str(exc)[:240],flush=True)   # the exact reason is for the admin (server log)
                        ai_notice=ai_agent.plain_notice(exc)
                    except Exception as exc:
                        print('Ask AI: %s: %s'%(type(exc).__name__,str(exc)[:200]),flush=True)
                        ai_notice=ai_agent.plain_notice('')
                    finally:
                        _sp.follow(None)
                    if files:   # 1C99: the system reads what is written in the file itself; a photo needs Claude or a scan
                        return self.respond(200,dict(ai_files.system_answer(files,question),aiNotice=ai_notice))
                # 1C99: the system answers by itself (jobs, invoices, work orders, packing lists, deliveries, how-to, terms,
                # sums — then the fee engine); 'web' is only searched when it is asked for
                if scope=='web':
                    web_answer=search_web(resolved_question)
                    web_answer['usedConversationContext']=used_context
                    return self.respond(200,web_answer)
                if ctx is None:ctx=_AIContext(self._current_user(),lambda q:_classic_answer(q))
                local_answer=_system_answer(ctx,resolved_question,page,[h for h in history if isinstance(h,dict)],ids)
                local_answer['usedConversationContext']=used_context
                if ai_notice:local_answer['aiNotice']=ai_notice
                return self.respond(200,local_answer)
            if not body.startswith(b'%PDF'):
                return self.respond(400,{'error':'Not a PDF'})
            do_ocr=self.headers.get('X-OCR','0')=='1'
            pages=[]; scanned=[]; ocr_pages=[]
            with fitz.open(stream=body,filetype='pdf') as doc:
                if doc.page_count>300:
                    return self.respond(413,{'error':'Maximum 300 pages'})
                for i,page in enumerate(doc):
                    text=page.get_text('text',sort=True)
                    pages.append({'page':i+1,'text':text[:250000]})
                    if len(text.strip())<30:
                        scanned.append(i+1)
                        if do_ocr:
                            try:
                                from PIL import Image
                                import pytesseract
                                pix=page.get_pixmap(matrix=fitz.Matrix(1.7,1.7),alpha=False)
                                img=Image.frombytes('RGB',[pix.width,pix.height],pix.samples)
                                ocr_text=pytesseract.image_to_string(img,lang='eng')
                                pages[-1]['text']=ocr_text[:250000]
                                ocr_pages.append(i+1)
                            except Exception as exc:
                                pages[-1]['ocrError']=str(exc)[:160]
            return self.respond(200,{'pages':pages,'scannedPages':[x for x in scanned if x not in ocr_pages],'ocrPages':ocr_pages,'pageCount':len(pages)})
        except Exception as exc:
            return self.respond(422,{'error':str(exc)[:300]})

# V130A safety net: an unexpected exception must return a JSON error, never a dropped
# connection ("Remote end closed connection") that the browser shows as a network failure.
# 1C36: the PDF library (PyMuPDF) must not read two documents at the same time in one process — two scans sent at once
# (several supplier quotations dropped together, or two users) could crash the whole server. Requests that read PDFs
# take turns; everything else runs side by side as before.
import pdf_turn as _pdf_turn
_PDF_TURN=_pdf_turn.TURN   # 1D10: given back while a request only waits (for Claude, for the page workers)
try:
    import quote_text_read as _qtr;_qtr.PDF_TURN=_PDF_TURN   # 1D00: the quotation reader takes the same turns
except Exception:pass
_PDF_ROUTE=re.compile(r'/(?:extract|scan|scan-parts|analy[sz]e|ai-read|alternates|reread|text|import|correct|submit|reconcile)(?:/|$)')
def _bm_safe_route(fn):
    def wrapped(self,*a,**k):
        self._bm_response_started=False
        if fn.__name__=='do_POST' and _PDF_ROUTE.search(urlsplit(self.path).path or ''):
            with _PDF_TURN:return _bm_run(self,fn,a,k)
        return _bm_run(self,fn,a,k)
    wrapped.__name__=fn.__name__;return wrapped
_SERVER_DETAIL=re.compile(r"\[Errno \d+\]|/home/|/var/task|/tmp/|/usr/lib|site-packages|[A-Za-z]:\\(?:Users|Program)")
_JSON_OBJECT_MAX=64*1024*1024
def _bm_json_object_first(self):
    """1C92: every page sends its details as one JSON object. Anything else (a list, a bare value, broken JSON) gets a plain
    400 answer here instead of an unexpected-error 500 deep inside a route. The body is read once and given back as is."""
    if self.command not in ('POST','PUT','PATCH','DELETE') or 'application/json' not in (self.headers.get('Content-Type') or '').lower():
        return False
    if self.headers.get('X-Original-Filename'):return False   # a file being uploaded (even a .json one) is the route's to read
    try:n=int(self.headers.get('Content-Length','0') or 0)
    except ValueError:n=0
    if not 0<n<=_JSON_OBJECT_MAX:return False
    raw=self.rfile.read(n);self.rfile=io.BytesIO(raw)
    try:ok=isinstance(json.loads(raw.decode('utf-8')),dict)
    except (UnicodeDecodeError,ValueError):
        self.respond(400,{'error':'The request was not valid JSON — nothing was changed.'});return True
    if not ok:
        self.respond(400,{'error':'Send the details as one JSON object — nothing was changed.'});return True
    return False
def _bm_run(self,fn,a,k):
        try:
            if _bm_json_object_first(self):return None
            return fn(self,*a,**k)
        except (BrokenPipeError,ConnectionResetError):raise
        except Exception as exc:
            import logging
            logging.exception('Unhandled server error on %s %s',self.command,self.path)
            if not getattr(self,'_bm_response_started',False):
                # 1C92: the database not answering (a dropped connection, a time-out) is said as such — try again later
                busy=isinstance(exc,(db.OperationalError,ConnectionError,TimeoutError))
                import file_words
                plain='' if busy else file_words.of(exc)
                if plain:                      # 1C99: the uploaded file could not be opened — not a fault of the server
                    try:return self.respond(422,{'error':plain})
                    except Exception:return None
                try:return self.respond(503 if busy else 500,{'error':'The database did not answer, so this was not confirmed — try again in a moment.' if busy else
                                                              'The server hit an unexpected error and nothing was saved. Please try again; if it happens again, tell the administrator the time it happened.'})
                except Exception:pass
for _name in ('do_GET','do_POST','do_DELETE','do_PUT','do_PATCH'):
    if hasattr(Handler,_name):setattr(Handler,_name,_bm_safe_route(getattr(Handler,_name)))

def bm_startup(serverless=False,_t0=None):
    """Everything a new server does before it answers (1C58: also the serverless entry, ../index.py)."""
    _t0=_t0 or time.time()
    print('[Startup] Connecting to Supabase…',flush=True)
    # Fail closed on a missing or incomplete PostgreSQL schema.
    with db.connect(DB,timeout=10) as _ready:
        required=['app_state','baseline_fees','land_records','invoice_pdf_library']
        found={row[0] for row in _ready.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema=current_schema() AND table_name=ANY(?)",
            (required,)).fetchall()}
        if not set(required).issubset(found):
            raise RuntimeError('PostgreSQL schema incomplete. Restore/verify the existing database; do not start a blank instance.')
    print(f'[Startup] Database reachable ({time.time()-_t0:.1f} s). Checking tables…',flush=True)
    try:
        # 1C57: the tables are only checked again when the program or the ledger file changed since the last start
        # (about 30 table checks, each a round trip to Tokyo: 10–15 s at every start of a PC or cloud server)
        _stamp=None
        try:
            import inspect as _insp
            _h=hashlib.sha256(_insp.getsource(init_db).encode())
            for _f in (Path(access.__file__),Path(audit_actor.__file__),Path(__file__).resolve().parent/'backend'/'cloud_store.py'):
                _h.update(_f.read_bytes())
            for _f in sorted((ROOT/'data').glob('*.json')):
                try:_st=_f.stat();_h.update(f'{_f.name}:{_st.st_size}:{int(_st.st_mtime)}'.encode())
                except OSError:pass
            _stamp=_h.hexdigest()[:32]
            with db.connect(DB,timeout=10) as _c:
                _c.execute('CREATE TABLE IF NOT EXISTS bm_schema_stamp (id INTEGER PRIMARY KEY, stamp TEXT NOT NULL)')
                _row=_c.execute('SELECT stamp FROM bm_schema_stamp WHERE id=1').fetchone()
            _same=bool(_row and _row[0]==_stamp)
        except Exception:
            _same=False
        if _same:
            print('[Startup] Tables checked at an earlier start of this version — skipped.',flush=True)
        else:
            init_db()
            access.initialize(DB)
            audit_actor.initialize(DB)
            if _stamp:
                try:
                    with db.connect(DB,timeout=10) as _c:
                        _c.execute('INSERT INTO bm_schema_stamp(id,stamp) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET stamp=excluded.stamp',(_stamp,))
                except Exception:
                    pass
    except Exception as _exc:
        if 'lock' in str(_exc).lower() or type(_exc).__name__ in ('LockNotAvailable','QueryCanceled'):
            print('\n[Startup] The database is busy with another BoilerMech window (a table is locked).',flush=True)
            print('          Close every other BoilerMech black window, wait 10 seconds, then start again.\n',flush=True)
            raise SystemExit(1)
        raise
    print(f'[Startup] Database ready ({time.time()-_t0:.1f} s).',flush=True)
    # V1C23: files live in the cloud bucket; a new PC / server downloads what it is missing, then a sync every 10 min
    try:
        import cloud_store
        if cloud_store.enabled():
            cloud_store.ensure_table(ROOT)
            _h=cloud_store.hydrate_now(ROOT)
            print(f'[Startup] Cloud files ({cloud_store.provider()}): '+(f"{_h.get('downloaded',0)} downloaded, {_h.get('uploaded',0)} sent" if _h else 'not reachable now — using the files on this PC')+f' ({time.time()-_t0:.1f} s).',flush=True)
            if not serverless:cloud_store.start_background(ROOT)
        else:print('[Startup] Cloud files: not set up — files stay on this PC (add SUPABASE_SECRET_KEY to .env.supabase.postgres, or to the Environment Variables on a cloud host).',flush=True)
    except Exception as _exc:print('[Startup] Cloud files skipped:',type(_exc).__name__,flush=True)
    try:   # V1C·20: the e-mail account follows every new version (kept in the database, or taken from the older folder)
        import mail_store
        print('[Startup] '+mail_store.sync_on_start(email_delivery.MAIL_FILE,DB),flush=True)
    except Exception as _exc:
        print('[Startup] E-mail settings check skipped:',type(_exc).__name__,flush=True)
    # V63A: NEVER auto-import historical invoices on application startup.
    # Source reconciliation is a deliberate, offline, read-only operator workflow.
    # No fee import / migration / mutation is triggered by launching the web server.
    # Restore the metadata index for source PDFs already present in this release.
    # Each file is registered only after a SHA256 check; no fee data is changed.
    # Source registration reads/hashes old large PDFs and writes evidence blobs.
    # This maintenance operation must not delay every normal startup.
    # Existing PostgreSQL evidence remains accessible without re-registration.
    if os.environ.get('BM_REGISTER_SOURCE_PDFS_ON_START') == '1':
        try:
            print('Verified source PDFs registered:', ', '.join(pdf_library.register_existing_verified_pdfs(ROOT)), flush=True)
        except Exception as exc:
            print('PDF Library source registration failed:', type(exc).__name__, str(exc)[:240], flush=True)
    else:
        print('[Startup] Skipping optional historical PDF registration; shared evidence is unchanged.', flush=True)
    # PostgreSQL-only runtime. Legacy migration backups remain outside this release.
    # This matters when an operator retains a newer database while replacing program files.
    import unified_excel
    # Avoid reparsing Excel source at every launch if generated JS is already present.
    # 1C42: on the cloud host it is made when a browser first asks for it (_serve_excel_js) — a new server process
    # that only answers a few clicks never reads the register; here (PC) it is made at once, as before
    if os.environ.get('BM_HOSTED')!='1' and (not (WEB/'excel_unified_records.js').exists() or not unified_excel.is_current(WEB/'excel_unified_records.js')):
        try:unified_excel.make_js(ROOT)       # 1C40: also when it was made by older rules (a trip counted twice)
        except Exception as exc:print('Excel cache generation deferred:',type(exc).__name__,str(exc)[:120],flush=True)
    import fee_list_live_refresh
    if not serverless:fee_list_live_refresh.start_background_monitor()
    quotes.initialize()
    # 1C85: the work done once (the LCL 2026 Excel jobs, the company's supplier quotations, the numbers by the month) —
    # when it is done already each step only reads one small setting (well under a second); the first time it runs
    # before the server answers (never beside it: the database would be changed under the first requests), and a step
    # that takes a while says how long.
    def _once():
        import time as _tm
        def step(label,fn):
            t=_tm.time()
            try:fn()
            except Exception as exc:print(f'[Startup] {label} skipped:',type(exc).__name__,str(exc)[:160],flush=True)
            if _tm.time()-t>=2:print(f'[Startup] {label}: {_tm.time()-t:.1f} s',flush=True)
        import quotation_lcl2026_import, quote_records, job_renumber
        step('LCL 2026 Excel check',quotation_lcl2026_import.auto_import_on_start)   # V157A: create-only, never overwrites
        step('Supplier quotations',quote_records.auto_import_on_start)
        def _renumber():
            _rn=job_renumber.run()
            if _rn['jobs'] or _rn['quotes']:print(f"[Startup] Numbers by the month: {len(_rn['jobs'])} job(s) and {len(_rn['quotes'])} quote record(s) renumbered — once (the old numbers still find them).",flush=True)
        step('Numbers by the month',_renumber)
    _once()
    # V1C: find the OCR engine (Tesseract, else Windows' built-in OCR) in the background — never delays start-up
    def _ocr_probe():
        try:
            import ocr_engine
            st=ocr_engine.status()
            if st['engine']=='windows':ocr_engine.install_fallback()
            ocr_engine.selftest()
            print('OCR:',ocr_engine.message(),flush=True)
        except Exception as exc:print('OCR check unavailable:',type(exc).__name__,flush=True)
    import threading as _threading
    # 1C42: not on the cloud host — every new server process there ran Tesseract once (CPU the host bills); the
    # engine is part of the image, and the reading test runs when an OCR page asks for it
    if os.environ.get('BM_HOSTED')!='1':_threading.Thread(target=_ocr_probe,name='bm-ocr-probe',daemon=True).start()
    # 1C23: History is quick from the first click. 1C33: not on the cloud host — it starts new processes all the time and
    # each one read the whole Excel register (Supabase egress); there it is read when first needed.
    if os.environ.get('BM_HOSTED')!='1':_threading.Thread(target=_excel_land_rows,name='bm-excel-land-warm',daemon=True).start()
    # 1C42: the host stops an idle server with SIGTERM (30 s grace) — keep the counts of the last minutes
    def _bm_sigterm(signum,frame):
        # save the counts (at most 8 s), then stop at once — a normal exit waits for every open browser connection
        t=threading.Thread(target=db.meter_flush,daemon=True,name='bm-final-flush')
        t.start();t.join(8)
        os._exit(0)
    if not serverless:
        try:
            import signal as _signal
            _signal.signal(_signal.SIGTERM,_bm_sigterm)
        except Exception:pass
    return _t0


if __name__=='__main__':
    import socket as _socket
    _t0=time.time()
    # V1C: an old server window still running would answer the browser (old version) and hold database
    # connections / locks — say so at once instead of waiting.
    try:
        with _socket.create_connection(('127.0.0.1',BIND_PORT),timeout=1.0):
            print(f'\n[Startup] Another BoilerMech server is already running on port {BIND_PORT}.',flush=True)
            print('          Close the old black window (or restart the PC), then double-click START_HERE_WINDOWS.bat again.\n',flush=True)
            raise SystemExit(1)
    except OSError:
        pass
    bm_startup(False,_t0)
    with ThreadingHTTPServer((BIND_HOST,BIND_PORT),Handler) as http:
        print(f'[Startup] Ready in {time.time()-_t0:.1f} s.',flush=True)
        print(f'BoilerMech Logistics AI running at http://{"127.0.0.1" if BIND_HOST in ("0.0.0.0","") else BIND_HOST}:{BIND_PORT}')
        print('Database backend: PostgreSQL')
        print('Close with Ctrl+C; do not share this local development server publicly.')
        http.serve_forever()
