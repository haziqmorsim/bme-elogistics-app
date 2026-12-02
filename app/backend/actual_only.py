"""V1C: Journey, Data Table, Insights and Ask AI use ACTUAL (invoiced) fees only.

Quotations stay in the Quotation workspace and Supplier Quotes; they are no longer fee records of the Journey.
This module removes the quotation (QUOTED) fee records from the Journey data in the database ONCE, keeping an
exact copy of every removed record in bm_removed_quote_fees (so nothing is lost and it can be restored), and it
provides the filters that keep quotation rows out from then on.

  · baseline_fees      QUOTED rows copied to the archive, then deleted
  · app_state          QUOTED fee overrides / imports copied, then taken out (the full previous state is kept
                       in state_backups as well)
  · land_records       Excel rows marked source_basis QUOTED copied, then set inactive (active = 0)
"""
import datetime
import json

import db_backend as db

MIGRATION = 'v1c_actual_only_journey'


def is_quote(rec):
    return isinstance(rec, dict) and str(rec.get('basis') or rec.get('source_basis') or '').upper() == 'QUOTED'


def actual_only(records):
    return [r for r in records if not is_quote(r)]


def _ensure(conn):
    conn.execute('CREATE TABLE IF NOT EXISTS bm_migrations (id TEXT PRIMARY KEY, done_at TEXT NOT NULL, detail TEXT)')
    conn.execute('CREATE TABLE IF NOT EXISTS bm_removed_quote_fees (source TEXT NOT NULL, ref TEXT NOT NULL, payload TEXT NOT NULL, removed_at TEXT NOT NULL)')


def run(db_path, force=False):
    """Idempotent. Returns a summary dict (also stored with the migration record)."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    summary = {'baseline': 0, 'state': 0, 'land': 0}
    with db.connect(db_path, timeout=30) as conn:
        _ensure(conn)
        if not force and conn.execute('SELECT 1 FROM bm_migrations WHERE id=?', (MIGRATION,)).fetchone():
            return {'already': True}
        # 1. audited baseline fees
        try:
            rows = conn.execute("SELECT id, payload FROM baseline_fees WHERE basis='QUOTED'").fetchall()
        except Exception:
            rows = []
        for rid, payload in rows:
            conn.execute('INSERT INTO bm_removed_quote_fees(source,ref,payload,removed_at) VALUES (?,?,?,?)', ('baseline_fees', str(rid), payload, now))
        if rows:
            conn.execute("DELETE FROM baseline_fees WHERE basis='QUOTED'")
        summary['baseline'] = len(rows)
        # 2. user edits / imports (and supplier quotations that were added to the Journey)
        row = conn.execute('SELECT payload FROM app_state WHERE id=1').fetchone()
        if row:
            try:
                state = json.loads(row[0])
            except ValueError:
                state = None
            if isinstance(state, dict):
                changed = False
                for part in ('overrides', 'archived'):
                    bucket = state.get(part) or {}
                    if not isinstance(bucket, dict):
                        continue
                    for key in [k for k, v in bucket.items() if is_quote(v)]:
                        conn.execute('INSERT INTO bm_removed_quote_fees(source,ref,payload,removed_at) VALUES (?,?,?,?)',
                                     ('app_state.' + part, str(key), json.dumps(bucket[key], ensure_ascii=False), now))
                        del bucket[key]
                        summary['state'] += 1
                        changed = True
                if changed:
                    conn.execute('INSERT INTO state_backups(payload,saved_at) VALUES (?,?)', (row[0], now))
                    conn.execute('UPDATE app_state SET payload=?, saved_at=? WHERE id=1',
                                 (json.dumps(state, ensure_ascii=False, separators=(',', ':')), now))
        # 3. Excel land-transport rows marked as quotations
        try:
            land = conn.execute('SELECT id, payload FROM land_records WHERE active=1').fetchall()
        except Exception:
            land = []
            try:
                conn.rollback()
                _ensure(conn)
            except Exception:
                pass
        for lid, payload in land:
            try:
                rec = json.loads(payload)
            except (TypeError, ValueError):
                continue
            if str(rec.get('source_basis') or '').upper() == 'QUOTED':
                conn.execute('INSERT INTO bm_removed_quote_fees(source,ref,payload,removed_at) VALUES (?,?,?,?)', ('land_records', str(lid), payload, now))
                conn.execute('UPDATE land_records SET active=0 WHERE id=?', (lid,))
                summary['land'] += 1
        conn.execute('INSERT INTO bm_migrations(id,done_at,detail) VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET done_at=excluded.done_at, detail=excluded.detail',
                     (MIGRATION, now, json.dumps(summary)))
        conn.commit()
    return summary


def restore(db_path):
    """Put every archived quotation record back (operator use only)."""
    out = {'baseline': 0, 'state': 0, 'land': 0}
    with db.connect(db_path, timeout=30) as conn:
        _ensure(conn)
        rows = conn.execute('SELECT source, ref, payload FROM bm_removed_quote_fees').fetchall()
        state_row = conn.execute('SELECT payload FROM app_state WHERE id=1').fetchone()
        state = json.loads(state_row[0]) if state_row else None
        for source, ref, payload in rows:
            rec = json.loads(payload)
            if source == 'baseline_fees':
                conn.execute('INSERT INTO baseline_fees(id,shipment,supplier,stage,code,basis,invoice_ref,invoice_date,net_rm,sst_rm,gross_rm,payload) '
                             'VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING',
                             (int(ref), rec.get('shipment'), rec.get('supplier'), rec.get('stage'), rec.get('code'), rec.get('basis'), rec.get('invoiceRef'),
                              rec.get('invoiceDate'), rec.get('netRM'), rec.get('sstRM'), rec.get('grossRM'), payload))
                out['baseline'] += 1
            elif source.startswith('app_state.') and isinstance(state, dict):
                state.setdefault(source.split('.', 1)[1], {})[ref] = rec
                out['state'] += 1
            elif source == 'land_records':
                conn.execute('UPDATE land_records SET active=1 WHERE id=?', (int(ref),))
                out['land'] += 1
        if out['state'] and state_row:
            conn.execute('UPDATE app_state SET payload=? WHERE id=1', (json.dumps(state, ensure_ascii=False, separators=(',', ':')),))
        conn.execute('DELETE FROM bm_removed_quote_fees')
        conn.execute('DELETE FROM bm_migrations WHERE id=?', (MIGRATION,))
        conn.commit()
    return out
