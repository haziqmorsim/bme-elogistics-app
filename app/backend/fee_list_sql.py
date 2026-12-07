"""1C58 · public.fee_data_list kept up to date inside the database.

fee_data_list is the one table in Supabase that lists every fee: the audited ledger and the fees added or edited in
the app (app_state), and the Excel transport register (land_records). The app itself reads the source tables; this
table is for looking at the data in Supabase. It used to be rebuilt by a background thread that downloaded every
source row and wrote them all back (the largest Supabase egress), so it was switched off in 1C35 and the table went
stale (it still showed 3 December).

Now the whole rebuild runs INSIDE PostgreSQL (the function bm_refresh_fee_data_list): nothing is downloaded, the call
returns one number. It runs after every change to the fees (Journey / Fee Records saves, invoice imports, restores,
Excel imports) and takes a fraction of a second.

As in the app's pages:
  · an archived fee is is_archived = true, is_active = false;
  · an Excel trip that is also on another worksheet (the same invoice, delivery order, amount and delivery date — the
    "Analysis" sheet repeats "Analysis (DAILY UPDATE)") is kept once: the copies are is_active = false and their
    source_payload names the row kept ("_copy_of").
"""
import threading

_STATE = {'ready': False}
_LOCK = threading.Lock()

NUM = r"""
CREATE OR REPLACE FUNCTION public.bm_num(t text) RETURNS numeric LANGUAGE plpgsql IMMUTABLE AS $f$
BEGIN
  IF t IS NULL OR btrim(t) = '' THEN RETURN NULL; END IF;
  RETURN replace(btrim(t), ',', '')::numeric;
EXCEPTION WHEN others THEN RETURN NULL;
END $f$
"""

FUNCTION = r"""
CREATE OR REPLACE FUNCTION public.bm_refresh_fee_data_list() RETURNS integer LANGUAGE plpgsql AS $f$
DECLARE
  st jsonb; ov jsonb; ar jsonb; total integer;
BEGIN
  PERFORM pg_advisory_xact_lock(81724026);
  SELECT CASE WHEN payload IS NULL OR payload = '' THEN '{}'::jsonb ELSE payload::jsonb END INTO st
    FROM public.app_state WHERE id = 1;
  st := coalesce(st, '{}'::jsonb);
  ov := CASE WHEN jsonb_typeof(st->'overrides') = 'object' THEN st->'overrides' ELSE '{}'::jsonb END;
  ar := CASE WHEN jsonb_typeof(st->'archived') = 'object' THEN st->'archived' ELSE '{}'::jsonb END;

  DELETE FROM public.fee_data_list;

  -- the ledger: audited fees (as edited) and the fees added in the app
  INSERT INTO public.fee_data_list (fee_key, source_type, source_id, source_document, source_location, project_no,
      invoice_no, supplier, origin, destination, stage, service_code, fee_description, equipment, basis, invoice_date,
      net_rm, sst_rm, gross_rm, is_active, is_archived, source_payload, refreshed_at)
  SELECT 'LEDGER:' || s.id, 'LEDGER', s.id,
         coalesce(nullif(s.r->>'sourceDocument', ''), nullif(s.r->>'source_workbook_name', ''), nullif(s.r->>'source_file', ''), ''),
         coalesce(nullif(s.r->>'source', ''), nullif(s.r->>'sourcePages', ''), nullif(s.r->>'source_row', ''), ''),
         coalesce(nullif(s.r->>'projectNo', ''), nullif(s.r->>'shipment', ''), nullif(s.r->>'project_no', '')),
         coalesce(nullif(s.r->>'invoiceRef', ''), nullif(s.r->>'invoice_no', '')),
         coalesce(nullif(s.r->>'supplier', ''), nullif(s.r->>'supplierFull', '')),
         coalesce(nullif(s.r->>'origin', ''), nullif(s.r->>'sourceFrom', '')),
         coalesce(nullif(s.r->>'dest', ''), nullif(s.r->>'destination', ''), nullif(s.r->>'sourceTo', '')),
         nullif(s.r->>'stage', ''),
         coalesce(nullif(s.r->>'code', ''), nullif(s.r->>'service_code', '')),
         coalesce(nullif(s.r->>'description', ''), nullif(s.r->>'fee_description', ''), nullif(s.r->>'displayDescription', '')),
         coalesce(nullif(s.r->>'container', ''), nullif(s.r->>'equipment', ''), nullif(s.r->>'lorry_type', '')),
         coalesce(nullif(s.r->>'basis', ''), nullif(s.r->>'source_basis', '')),
         coalesce(nullif(s.r->>'invoiceDate', ''), nullif(s.r->>'invoice_date', '')),
         public.bm_num(coalesce(nullif(s.r->>'netRM', ''), s.r->>'invoice_rm')),
         public.bm_num(coalesce(nullif(s.r->>'sstRM', ''), s.r->>'sst_rm')),
         public.bm_num(coalesce(nullif(s.r->>'grossRM', ''), s.r->>'total_rm')),
         (ar -> s.id) IS NULL, (ar -> s.id) IS NOT NULL, s.r, now()
    FROM (
      SELECT b.id::text AS id,
             CASE WHEN jsonb_typeof(ov->(b.id::text)) = 'object' THEN ov->(b.id::text) ELSE b.payload::jsonb END AS r
        FROM public.baseline_fees b
      UNION ALL
      SELECT e.key, e.value FROM jsonb_each(ov) e
       WHERE jsonb_typeof(e.value) = 'object'
         AND NOT EXISTS (SELECT 1 FROM public.baseline_fees b WHERE b.id::text = e.key)
    ) s;

  -- the Excel transport register; a trip repeated on another worksheet is kept once (as on the pages)
  INSERT INTO public.fee_data_list (fee_key, source_type, source_id, source_document, source_location, project_no,
      invoice_no, supplier, origin, destination, stage, service_code, fee_description, equipment, basis, invoice_date,
      net_rm, sst_rm, gross_rm, is_active, is_archived, source_payload, refreshed_at)
  WITH x AS (
    SELECT lr.id, lr.source_file, lr.sheet, lr.row_key, (lr.active::int = 1) AS on_, lr.payload::jsonb AS p,
           regexp_replace(upper(coalesce(lr.payload::jsonb->>'invoice_no', '')), '\s', '', 'g') AS inv,
           regexp_replace(upper(coalesce(lr.payload::jsonb->>'do_no', '')), '\s', '', 'g') AS dno,
           round(public.bm_num(coalesce(nullif(lr.payload::jsonb->>'invoice_rm', ''), lr.payload::jsonb->>'quote_rm')), 2) AS amt
      FROM public.land_records lr
  ), t AS (
    SELECT x.*, CASE WHEN coalesce(btrim(x.p->>'fee_description'), '') = '' AND x.inv <> ''
                       AND x.dno NOT IN ('', '-', 'NA', 'N/A', 'NOTSUPPLIED', 'NIL') AND x.amt IS NOT NULL
                     THEN x.inv || '|' || x.dno || '|' || x.amt::text || '|' || coalesce(x.p->>'delivery_date', '') END AS trip
      FROM x
  ), per_sheet AS (
    SELECT trip, sheet, count(*) AS rows_n FROM t WHERE on_ AND trip IS NOT NULL GROUP BY trip, sheet
  ), keep AS (
    -- the sheet with the most rows of the trip, else the daily update sheet
    SELECT DISTINCT ON (trip) trip, sheet AS keep_sheet
      FROM per_sheet
     WHERE trip IN (SELECT trip FROM per_sheet GROUP BY trip HAVING count(*) > 1)
     ORDER BY trip, rows_n DESC, (CASE WHEN position('DAILY' in upper(sheet)) > 0 THEN 0 ELSE 1 END), sheet
  )
  SELECT 'LAND:' || t.id, 'LAND', t.id::text, t.source_file, t.sheet || ' / ' || t.row_key,
         coalesce(nullif(t.p->>'projectNo', ''), nullif(t.p->>'shipment', ''), nullif(t.p->>'project_no', '')),
         coalesce(nullif(t.p->>'invoiceRef', ''), nullif(t.p->>'invoice_no', '')),
         coalesce(nullif(t.p->>'supplier', ''), nullif(t.p->>'supplierFull', '')),
         coalesce(nullif(t.p->>'origin', ''), nullif(t.p->>'sourceFrom', '')),
         coalesce(nullif(t.p->>'dest', ''), nullif(t.p->>'destination', ''), nullif(t.p->>'sourceTo', '')),
         coalesce(substring(c.service_code from '^(0[1-8])'), nullif(t.p->>'stage', '')),
         coalesce(c.service_code, nullif(t.p->>'code', ''), nullif(t.p->>'service_code', '')),
         coalesce(nullif(t.p->>'description', ''), nullif(t.p->>'fee_description', ''), nullif(t.p->>'displayDescription', ''),
                  concat_ws(' · ', coalesce(nullif(t.p->>'origin_company', ''), nullif(t.p->>'origin', ''), '-') || ' to ' ||
                                   coalesce(nullif(t.p->>'destination_company', ''), nullif(t.p->>'destination', ''), '-'),
                            'Land transport', 'DO ' || nullif(t.p->>'do_no', ''))),
         coalesce(nullif(t.p->>'container', ''), nullif(t.p->>'equipment', ''), nullif(t.p->>'lorry_type', '')),
         coalesce(nullif(t.p->>'basis', ''), nullif(t.p->>'source_basis', '')),
         coalesce(nullif(t.p->>'invoiceDate', ''), nullif(t.p->>'invoice_date', '')),
         public.bm_num(coalesce(nullif(t.p->>'netRM', ''), t.p->>'invoice_rm')),
         public.bm_num(coalesce(nullif(t.p->>'sstRM', ''), t.p->>'sst_rm')),
         public.bm_num(coalesce(nullif(t.p->>'grossRM', ''), t.p->>'total_rm')),
         t.on_ AND (k.keep_sheet IS NULL OR t.sheet = k.keep_sheet),
         false,
         CASE WHEN t.on_ AND k.keep_sheet IS NOT NULL AND t.sheet <> k.keep_sheet
              THEN t.p || jsonb_build_object('_copy_of', k.keep_sheet || ' (same trip, counted once)') ELSE t.p END,
         now()
    FROM t
    LEFT JOIN keep k ON k.trip = t.trip
    LEFT JOIN public.land_service_classifications c ON c.sheet = t.sheet AND c.row_key = t.row_key;

  SELECT count(*) INTO total FROM public.fee_data_list;
  RETURN total;
END $f$
"""


def _postgres(conn):
    try:
        import db_backend
        return db_backend.is_postgres() and type(conn).__name__ != 'Connection'
    except Exception:  # noqa: BLE001
        return False


def refresh(conn=None):
    """Rebuild public.fee_data_list inside the database (Supabase only; the PC test database has no such table)."""
    try:
        import db_backend as db
        if not db.is_postgres():
            return None
        own = conn is None
        if own:
            from pathlib import Path
            conn = db.connect(str(Path(__file__).resolve().parent.parent / 'postgresql_connection'), timeout=30)
        try:
            with _LOCK:
                if not _STATE['ready']:
                    if not conn.execute("SELECT to_regclass('public.fee_data_list')").fetchone()[0]:
                        return None
                    conn.execute(NUM)
                    conn.execute(FUNCTION)
                    conn.commit()
                    _STATE['ready'] = True
            n = conn.execute('SELECT public.bm_refresh_fee_data_list()').fetchone()[0]
            conn.commit()
            return int(n)
        finally:
            if own:
                conn.close()
    except Exception as exc:  # noqa: BLE001 — a reporting table never blocks a save
        print('Fee Data List not refreshed:', type(exc).__name__, str(exc)[:160], flush=True)
        return None
