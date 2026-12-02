#!/usr/bin/env python3
"""Operator-initiated, transactional materialized unified fee ledger.

This creates ONLY public.fee_data_list, never edits the source fee tables.
Run locally first; target is deliberately blocked while migration verification fails.
"""
from __future__ import annotations
import argparse, collections, datetime, hashlib, json, pathlib, sys
from decimal import Decimal

HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(HERE))


class migration:
    """V1B: the old one-off migration helper (supabase_migrate.py) is no longer shipped; the server refreshes
    the Fee Data List itself (fee_list_live_refresh.py). Only the table listing is needed here."""
    @staticmethod
    def table_names(cx):
        return [r[0] for r in cx.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public' ORDER BY tablename")]

DDL='''
CREATE TABLE IF NOT EXISTS public.fee_data_list (
  fee_key text PRIMARY KEY,
  source_type text NOT NULL,
  source_id text NOT NULL,
  source_document text,
  source_location text,
  project_no text,
  invoice_no text,
  supplier text,
  origin text,
  destination text,
  stage text,
  service_code text,
  fee_description text,
  equipment text,
  basis text,
  invoice_date text,
  net_rm numeric,
  sst_rm numeric,
  gross_rm numeric,
  is_active boolean NOT NULL DEFAULT true,
  is_archived boolean NOT NULL DEFAULT false,
  source_payload jsonb NOT NULL,
  refreshed_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(source_type,source_id)
);
CREATE INDEX IF NOT EXISTS fee_data_list_project_idx ON public.fee_data_list(project_no);
CREATE INDEX IF NOT EXISTS fee_data_list_supplier_idx ON public.fee_data_list(supplier);
CREATE INDEX IF NOT EXISTS fee_data_list_invoice_idx ON public.fee_data_list(invoice_no);
CREATE INDEX IF NOT EXISTS fee_data_list_stage_idx ON public.fee_data_list(stage,service_code);
CREATE INDEX IF NOT EXISTS fee_data_list_active_idx ON public.fee_data_list(is_active,is_archived);
ALTER TABLE public.fee_data_list ENABLE ROW LEVEL SECURITY;
'''
COLUMNS=('fee_key','source_type','source_id','source_document','source_location','project_no','invoice_no','supplier',
         'origin','destination','stage','service_code','fee_description','equipment','basis','invoice_date',
         'net_rm','sst_rm','gross_rm','is_active','is_archived','source_payload')

def field(d,*names):
    for name in names:
        v=d.get(name)
        if v is not None and v!='': return v
    return None

def money(v):
    if v is None or v=='': return None
    try: return Decimal(str(v))
    except (ValueError,ArithmeticError): return None

def fee_row(key,typ,source_id,record,active=True,archived=False):
    rec=record if isinstance(record,dict) else {}
    return (key,typ,str(source_id),str(field(rec,'sourceDocument','source_workbook_name','source_file') or ''),
        str(field(rec,'source','sourcePages','source_row') or ''),
        field(rec,'projectNo','shipment','project_no'),field(rec,'invoiceRef','invoice_no'),
        field(rec,'supplier','supplierFull'),field(rec,'origin','sourceFrom'),
        field(rec,'dest','destination','sourceTo'),field(rec,'stage'),field(rec,'code','service_code'),
        field(rec,'description','fee_description','displayDescription'),
        field(rec,'container','equipment','lorry_type'),field(rec,'basis','source_basis'),
        field(rec,'invoiceDate','invoice_date'),money(field(rec,'netRM','invoice_rm')),
        money(field(rec,'sstRM','sst_rm')),money(field(rec,'grossRM','total_rm')),
        bool(active),bool(archived),json.dumps(rec,ensure_ascii=False,default=str))

def read_sources(cx):
    rows=[];issues=[]
    names=set(migration.table_names(cx))
    required={'baseline_fees','land_records','app_state'}
    if not required.issubset(names): raise RuntimeError('Missing required fee source tables: '+', '.join(sorted(required-names)))
    baselines={}
    for ident,payload in cx.execute('SELECT id,payload FROM public.baseline_fees ORDER BY id'):
        try: baselines[str(ident)]=json.loads(payload)
        except (TypeError,ValueError): issues.append('Invalid baseline JSON ID='+str(ident))
    state_row=cx.execute('SELECT payload FROM public.app_state WHERE id=1').fetchone()
    state=json.loads(state_row[0]) if state_row else {}
    overrides=state.get('overrides') or {}
    archives=state.get('archived') or {}
    if not isinstance(overrides,dict) or not isinstance(archives,dict): raise RuntimeError('Invalid app_state overrides/archived schema')
    for ident,record in baselines.items():
        changed=overrides.get(ident)
        if changed is not None and not isinstance(changed,dict):issues.append('Invalid override '+ident)
        result=changed if isinstance(changed,dict) else record
        rows.append(fee_row('LEDGER:'+ident,'LEDGER',ident,result,archived=ident in archives,active=ident not in archives))
    for ident,record in overrides.items():
        if str(ident) in baselines:continue
        if not isinstance(record,dict):issues.append('Invalid new fee '+str(ident));continue
        rows.append(fee_row('LEDGER:'+str(ident),'LEDGER',ident,record,archived=str(ident) in archives,active=str(ident) not in archives))
    # Import source rows 1:1, including inactive records for completeness and provenance.
    # Official operational scope usually excludes inactive land records.
    confirmed={}
    if 'land_service_classifications' in names:
        for sheet_key,row_key_val,code_val in cx.execute(
            'SELECT sheet,row_key,service_code FROM public.land_service_classifications'):
            confirmed[(str(sheet_key),str(row_key_val))]=str(code_val).strip().upper()
    for ident,source_file,sheet,row_key,active,payload in cx.execute(
        'SELECT id,source_file,sheet,row_key,active,payload FROM public.land_records ORDER BY id'):
        try: data=json.loads(payload)
        except (TypeError,ValueError):issues.append('Invalid land JSON ID='+str(ident));continue
        # Stable DB ID; independent of any frontend synthetic ID and schema row order.
        row=list(fee_row('LAND:'+str(ident),'LAND',str(ident),data,active=bool(active)))
        row[COLUMNS.index('source_document')]=str(source_file)
        row[COLUMNS.index('source_location')]=str(sheet)+' / '+str(row_key)
        # Confirmed classifications are authoritative; no default classification guesses.
        code=confirmed.get((str(sheet),str(row_key)))
        if code:
            row[COLUMNS.index('service_code')]=code
            import re
            match=re.match(r'^(0[1-8])(?:[A-Z]|$)',code)
            if match:row[COLUMNS.index('stage')]=match.group(1)
        rows.append(tuple(row))
    return rows,issues,len(baselines),len(overrides),len(archives)

def run(args):
    if args.target=='supabase':
        report=HERE/'exported_sql'/'verification_report.json'
        if not report.exists():raise RuntimeError('No verification_report.json. Do NOT write to Supabase before migration verification.')
        status=json.loads(report.read_text('utf-8'))
        if not status.get('all_tables_and_rows_match'):raise RuntimeError('Migration verification FAILED. Reconcile 20 SST differences before writing Supabase.')
    raise RuntimeError('Run the server instead: it rebuilds the Fee Data List automatically in the background.')
    url=None
    print('Target:',migration.label(url),'(password hidden)')
    with migration.connect(url) as cx:
        rows,issues,baseline_count,override_count,archived_count=read_sources(cx)
        counts=dict(collections.Counter(r[1] for r in rows))
        unique=len(set(r[0] for r in rows))
        if unique!=len(rows):raise RuntimeError('Duplicate fee keys; no changes made')
        if issues: raise RuntimeError('Source parse problems: '+str(issues[:10])+'; no changes made')
        active=sum(1 for r in rows if r[COLUMNS.index('is_active')])
        info={'target':args.target,'baseline_fee_count':baseline_count,'override_keys_count':override_count,
              'archive_keys_count':archived_count,'source_land_rows':counts.get('LAND',0),
              'source_ledger_rows':counts.get('LEDGER',0),'all_source_rows':len(rows),
              'active_rows':active,'inactive_rows':len(rows)-active,
              'unique_fee_keys':unique,
              'warning':'Rows from distinct sources may refer to the same economic charge. Do not SUM as deduplicated spend; reconcile invoices and source overlap.',
              'notes':'Quotation comparison worksheet fees are not counted as Actual fees unless added to ledger. PDF files are evidence and not automatic fee rows.'}
        report=HERE/('fee_data_list_audit_'+args.target+'.json')
        if args.check_only:
            info['operation']='READ_ONLY_CHECK';report.write_text(json.dumps(info,indent=2,ensure_ascii=False),'utf-8')
            print(json.dumps(info,indent=2,ensure_ascii=False));print('Report:',report);return
        print('Creating/rebuilding public.fee_data_list in ONE transaction (source tables untouched)...')
        try:
            cx.execute('SELECT pg_advisory_xact_lock(81724026)')
            for statement in DDL.split(';'):
                if statement.strip():cx.execute(statement)
            # Supabase-specific roles do not normally exist in local PostgreSQL.
            # Revoke only existing roles, while keeping RLS enabled everywhere.
            existing_roles={r[0] for r in cx.execute(
                "SELECT rolname FROM pg_catalog.pg_roles WHERE rolname IN ('anon','authenticated')")}
            for role in ('anon','authenticated'):
                if role in existing_roles:
                    cx.execute('REVOKE ALL ON TABLE public.fee_data_list FROM '+role)
            print('RLS enabled; application API role privileges revoked where roles exist:',
                  ', '.join(sorted(existing_roles)) if existing_roles else '(local roles absent)')
            cx.execute('DELETE FROM public.fee_data_list')
            placeholders=','.join(['%s']*(len(COLUMNS)-1)+['%s::jsonb'])
            sql='INSERT INTO public.fee_data_list ('+','.join(COLUMNS)+') VALUES ('+placeholders+')'
            with cx.cursor() as cur:
                for offset in range(0,len(rows),200):cur.executemany(sql,rows[offset:offset+200])
            actual=cx.execute('SELECT COUNT(*) FROM public.fee_data_list').fetchone()[0]
            if actual!=len(rows):raise RuntimeError(f'Count mismatch expected {len(rows)} got {actual}')
            cx.commit()
        except Exception:cx.rollback();raise
        info['operation']='COMMITTED';info['database_count_check']=actual
        report.write_text(json.dumps(info,indent=2,ensure_ascii=False),'utf-8')
        print('Fee Data List created:',actual,'rows; active:',active)
        print('Report:',report)

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Safe Fee Data List snapshot and source-count audit')
    p.add_argument('--target',choices=('local','supabase'),default='local')
    p.add_argument('--check-only',action='store_true')
    opt=p.parse_args()
    try:run(opt)
    except Exception as e:print('STOPPED:',str(e));sys.exit(1)
