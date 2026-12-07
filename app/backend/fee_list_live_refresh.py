"""V89: asynchronous, fingerprint-driven materialized fee list maintenance.

This synchronizes the CURRENT runtime PostgreSQL only. It does not mirror changes
between two independent databases. Writes touch only public.fee_data_list.
Confirmed classifications from land_service_classifications are respected;
unknown classifications remain NULL rather than being guessed.
"""
import hashlib
import os
import pathlib
import sys
import threading
import time
import traceback

_ROOT=pathlib.Path(__file__).resolve().parent.parent
_MIGRATION=_ROOT/'SUPABASE_MIGRATION'
_STARTED=False
_LOCK=threading.Lock()
_WAKE=threading.Event()

def notify_change():
    """1C58: the fees changed — public.fee_data_list is rebuilt inside the database at once (fee_list_sql.py: nothing
    downloaded, a fraction of a second). The old background rebuild (BM_FEE_LIST_AUTO_REFRESH) stays off."""
    try:
        import fee_list_sql
        fee_list_sql.refresh()
    except Exception:
        pass
    _WAKE.set()


def _fetch_source_digest(cx):
    # Include full payloads to detect same-length edits, not just row counts.
    parts=[]
    for table,expr in (
        ('app_state', 'payload'),
        ('baseline_fees','payload'),
        ('land_records', "payload || ':' || active::text"),
        ('land_service_classifications',"sheet || '/' || row_key || '/' || service_code"),
    ):
        if not cx.execute("SELECT to_regclass(%s)",(f'public.{table}',)).fetchone()[0]:
            return None
        # Hash in PostgreSQL, send just a fingerprint over the network.
        key= 'id' if table!='land_service_classifications' else 'sheet,row_key'
        digest=cx.execute(
            f"SELECT md5(coalesce(string_agg(md5({expr}), '' ORDER BY {key}),'')) FROM public.{table}"
        ).fetchone()[0]
        parts.append(f'{table}:{digest}')
    return hashlib.sha256('|'.join(parts).encode()).hexdigest()


_DIGEST_KEY='fee_data_list_digest'
def _stored_digest(cx):
    try:
        if not cx.execute("SELECT to_regclass('public.bm_app_settings')").fetchone()[0]:return None
        row=cx.execute('SELECT value FROM bm_app_settings WHERE key=%s',(_DIGEST_KEY,)).fetchone()
        return row[0] if row else None
    except Exception:
        return None


def _store_digest(cx,digest):
    if not cx.execute("SELECT to_regclass('public.bm_app_settings')").fetchone()[0]:return
    cx.execute('INSERT INTO bm_app_settings(key,value,updated_at) VALUES(%s,%s,%s) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at',
               (_DIGEST_KEY,digest,time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())))


def refresh_once(cx):
    sys.path.insert(0,str(_MIGRATION))
    from BUILD_FEE_DATA_LIST import DDL,COLUMNS,read_sources
    from psycopg.types.json import Jsonb
    rows,issues,_,_,_=read_sources(cx)
    try:
        import db_backend
        db_backend.meter_set('fee-list rebuild');db_backend.meter_add('read_sources (all fees, Excel rows, classifications)',sum(len(str(v)) for r in rows for v in r),len(rows))
    except Exception:pass
    if issues:raise RuntimeError(f'Fee List source issues: {issues[:3]}')
    keys=[r[0] for r in rows]
    if len(keys)!=len(set(keys)):raise RuntimeError('Fee List has duplicate source keys')
    cx.execute('SELECT pg_advisory_xact_lock(81724026)')
    for statement in DDL.split(';'):
        if statement.strip():cx.execute(statement)
    # Keep the authenticated application table private from direct Supabase API users.
    for role in ('anon','authenticated'):
        if cx.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(role,)).fetchone():
            cx.execute(f'REVOKE ALL ON TABLE public.fee_data_list FROM {role}')
    cx.execute('DELETE FROM public.fee_data_list')
    colsql=','.join(COLUMNS)
    with cx.cursor() as cur:
        with cur.copy(f'COPY public.fee_data_list ({colsql}) FROM STDIN') as copy:
            for row in rows:
                raw=list(row)
                raw[COLUMNS.index('source_payload')]=Jsonb(__import__('json').loads(raw[COLUMNS.index('source_payload')]))
                copy.write_row(tuple(raw))
    count=cx.execute('SELECT COUNT(*) FROM public.fee_data_list').fetchone()[0]
    if count!=len(rows):raise RuntimeError(f'Fee List count mismatch: {count} != {len(rows)}')
    return count


def _loop():
    import psycopg
    last_success=None
    while True:
        try:
            # 1C35: OFF unless asked for. Nothing in the app reads public.fee_data_list (it is an optional reporting copy),
            # yet every change to the fee ledger made each running server read ALL fees, Excel rows and classifications
            # again to rebuild it — the largest Supabase egress. BM_FEE_LIST_AUTO_REFRESH=1 turns it back on.
            if os.environ.get('BM_FEE_LIST_AUTO_REFRESH','0').lower() not in ('1','yes','true'):
                time.sleep(300);continue
            dsn=os.environ.get('BOILERMECH_DATABASE_URL','')
            if not dsn:time.sleep(30);continue
            import db_backend
            dsn=db_backend.pooler_dsn(dsn)   # 1C26: transaction pooler, like every other connection
            with psycopg.connect(dsn,connect_timeout=8,**({'prepare_threshold':None} if ':6543' in dsn.split('@')[-1] else {})) as cx:
                with cx.transaction():
                    digest=_fetch_source_digest(cx)
                    # 1C33: the last refreshed fingerprint is kept in the database. A new server process (Vercel starts
                    # them all the time) used to rebuild the whole Fee Data List on its first pass — reading every fee,
                    # Excel row and classification (several MB of Supabase egress each time) although nothing changed.
                    if digest and last_success is None:last_success=_stored_digest(cx)
                if digest and digest!=last_success:
                    with cx.transaction():
                        if _stored_digest(cx)==digest:   # another server already rebuilt it
                            last_success=digest;continue
                        amount=refresh_once(cx)
                        _store_digest(cx,digest)
                    last_success=digest
                    print(f'Fee Data List refreshed in background: {amount} source records',flush=True)
                    try:
                        import unified_excel
                        result=unified_excel.make_js(_ROOT)
                        print(f'Excel frontend cache updated: {result["excel"]} records',flush=True)
                    except Exception as excel_exc:
                        print('Excel cache generation deferred:',type(excel_exc).__name__,str(excel_exc)[:120],flush=True)
        except Exception as exc:
            # Never block user login or requests for an optional reporting snapshot.
            print('Fee Data List background refresh deferred:',type(exc).__name__,str(exc)[:160],flush=True)
        _WAKE.wait(timeout=30)
        _WAKE.clear()


def start_background_monitor():
    global _STARTED
    with _LOCK:
        if _STARTED:return
        _STARTED=True
        threading.Thread(target=_loop,name='bm-fee-list-refresh',daemon=True).start()
