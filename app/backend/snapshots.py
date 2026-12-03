"""1C33 · Read big, rarely-changing data from Supabase cheaply (egress).

The cloud host (Vercel) starts new server processes all the time, and each one used to download the full fee ledger
(app_state), the Excel land register and the quotation summaries again. Here every such read:

  1. asks the database only for a fingerprint of the data (md5, computed inside Postgres — a few bytes),
  2. uses the copy this process already holds when the fingerprint is the same,
  3. else uses a gzip-compressed copy kept in the table bm_snapshots (typically 8–15 × smaller) when its
     fingerprint matches,
  4. else reads the real data once and stores the compressed copy for the next process.

The result is always the current data: a copy is only used when its fingerprint equals the live one. On a PC
(SQLite / no md5) the data is simply read as before.
"""
import base64
import gzip
import sqlite3
import json
import threading

import db_backend as db

TABLE = 'CREATE TABLE IF NOT EXISTS bm_snapshots (key TEXT PRIMARY KEY, version TEXT NOT NULL, data TEXT NOT NULL, updated_at TEXT NOT NULL)'
_MEM = {}
_LOCK = threading.Lock()
_READY = {'table': False, 'off': False}


def _pack(value):
    raw = json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return base64.b64encode(gzip.compress(raw, 6)).decode('ascii')


def _unpack(text):
    return json.loads(gzip.decompress(base64.b64decode(text)).decode('utf-8'))


def _now():
    import time
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def _ensure_table():
    if _READY['table']:
        return True
    try:
        with db.connect() as c:
            c.execute(TABLE)
            c.commit()
        _READY['table'] = True
    except Exception:
        _READY['off'] = True
    return _READY['table']


def _store(key, version, value):
    """Kept in its own short connection, so a caller's transaction is never touched."""
    if not _ensure_table():
        return
    try:
        with db.connect() as c:
            c.execute('INSERT INTO bm_snapshots(key, version, data, updated_at) VALUES(?,?,?,?) '
                      'ON CONFLICT(key) DO UPDATE SET version=excluded.version, data=excluded.data, updated_at=excluded.updated_at',
                      (key, version, _pack(value), _now()))
            c.commit()
    except Exception:
        pass


def enabled():
    return db.is_postgres() and not _READY['off']


def cached(conn, key, version_sql, params, build):
    """`version_sql` returns one short text (a fingerprint) of the data; `build(conn)` reads the data itself and
    returns something JSON-serialisable. Callers must not change what they get back."""
    if not enabled() or isinstance(conn, sqlite3.Connection) or isinstance(getattr(conn, '_conn', None), sqlite3.Connection):
        return build(conn)
    # an error here (e.g. the table does not exist yet) is the caller's to handle, exactly as with the plain read
    row = conn.execute(version_sql, params).fetchone()
    version = str(row[0]) if row and row[0] is not None else ''
    if not version:
        return build(conn)
    with _LOCK:
        hit = _MEM.get(key)
    if hit and hit[0] == version:
        return hit[1]
    value = None
    if _ensure_table():
        try:
            row = conn.execute('SELECT version, data FROM bm_snapshots WHERE key=?', (key,)).fetchone()
            if row and row[0] == version:
                value = _unpack(row[1])
        except Exception:
            value = None
    if value is None:
        value = build(conn)
        threading.Thread(target=_store, args=(key, version, value), daemon=True, name='bm-snapshot-store').start()
    with _LOCK:
        _MEM[key] = (version, value)
    return value


# ── the fee ledger (app_state) ───────────────────────────────────────────────────────────────────────────────────
def app_state_text(conn):
    """The ledger JSON text, exactly as stored (None when there is none yet)."""
    def build(c):
        row = c.execute('SELECT payload FROM app_state WHERE id=1').fetchone()
        return row[0] if row else None
    return cached(conn, 'app_state', "SELECT md5(payload) || ':' || length(payload) FROM app_state WHERE id=1", (), build)


def app_state_row(conn):
    """Drop-in for conn.execute('SELECT payload FROM app_state WHERE id=1').fetchone()."""
    text = app_state_text(conn)
    return (text,) if text is not None else None


# ── loose copies: each entry is checked by the caller (row id + updated_at + length), so any age is safe ─────────
def load_loose(conn, key):
    if not enabled() or not _ensure_table():
        return None
    try:
        row = conn.execute('SELECT data FROM bm_snapshots WHERE key=?', (key,)).fetchone()
        return _unpack(row[0]) if row else None
    except Exception:
        return None


def save_loose(key, value):
    if enabled():
        threading.Thread(target=_store, args=(key, 'loose', value), daemon=True, name='bm-snapshot-store').start()
