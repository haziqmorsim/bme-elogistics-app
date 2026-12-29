"""1C85 (5) · AI answers kept on this computer / server, so the same question costs no credit twice.

The same supplier quotation scanned again (a second try, Replace, Ask AI with the same file) and the same packing list
checked again give the answer already paid for, at once. The key is the file / the request itself together with the
model and the instructions sent — a new prompt or another model asks again. Only answers that checked out are kept
(a quotation reading that adds up to the supplier's own total, a packing check that answered), so a reading that did
not add up is always asked again. Nothing about a person is kept here: only the AI's answer to a document.

1D35: quotations are kept in the app's own database as well (bm_ai_answers): online every server starts with an empty temporary
folder, and the same quotation scanned an hour later was paid for again.

Kept in the computer's temporary folder (BM_AI_ANSWER_CACHE: another folder, or off). Invoice pages have their own
store (ai_page_reader).
"""
import hashlib
import json
import os
import tempfile
import time

KEEP_DAYS = {'quote': 60, 'quote_lines': 60, 'pack_load': 2, 'pack_combine': 2}
MAX_FILES = 400
SHARED = ('quote', 'quote_lines')
_TABLE = {'ok': False}


def _db():
    """The app's database, with the table made once; None where there is none or it does not answer (then only the folder is used)."""
    if not os.environ.get('BOILERMECH_DATABASE_URL'):
        return None
    import db_backend as db
    c = db.connect(timeout=10)
    if not _TABLE['ok']:
        try:
            c.execute('CREATE TABLE IF NOT EXISTS bm_ai_answers (k TEXT PRIMARY KEY, kind TEXT NOT NULL, at INTEGER NOT NULL, answer TEXT NOT NULL)')
            if not db.is_mssql() and not c.execute("SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass('bm_ai_answers')").fetchone()[0]:
                c.execute('ALTER TABLE bm_ai_answers ENABLE ROW LEVEL SECURITY')      # only this app reads it, not the database's own web address
            c.commit()
            _TABLE['ok'] = True
        except Exception:
            c.close()
            raise
    return c


def _db_get(kind, k):
    try:
        c = _db()
        if c is None:
            return None
        with c:
            row = c.execute('SELECT answer FROM bm_ai_answers WHERE k=? AND kind=? AND at>?', (k, kind, int(time.time()) - KEEP_DAYS.get(kind, 7) * 86400)).fetchone()
        return json.loads(row[0]) if row else None
    except Exception:  # noqa: BLE001 — asked again, as before
        return None


def _db_put(kind, k, value):
    try:
        c = _db()
        if c is None:
            return
        now = int(time.time())
        with c:
            c.execute('DELETE FROM bm_ai_answers WHERE k=? OR at<?', (k, now - max(KEEP_DAYS.values()) * 86400))
            c.execute('INSERT INTO bm_ai_answers(k,kind,at,answer) VALUES(?,?,?,?)', (k, kind, now, json.dumps(value, ensure_ascii=False)))
            c.commit()
    except Exception:  # noqa: BLE001
        pass


def _dir(kind):
    d = str(os.environ.get('BM_AI_ANSWER_CACHE') or '').strip()
    if d.lower() in ('0', 'off', 'no', 'none'):
        return ''
    return os.path.join(d or os.path.join(tempfile.gettempdir(), 'bm_ai_answer_cache'), kind)


def key(*parts):
    """A key for the request: every part (bytes or text) that changes the answer."""
    h = hashlib.sha256()
    for p in parts:
        b = p if isinstance(p, (bytes, bytearray)) else str(p).encode('utf-8', 'replace')
        h.update(hashlib.sha256(b).digest())
    return h.hexdigest()[:48]


def get(kind, k):
    got = _file_get(kind, k)
    if got is None and k and kind in SHARED and _dir(kind):
        got = _db_get(kind, k)
        if got is not None:
            _file_put(kind, k, got)
    return got


def put(kind, k, value):
    _file_put(kind, k, value)
    if k and kind in SHARED and _dir(kind):
        _db_put(kind, k, value)


def _file_get(kind, k):
    d = _dir(kind)
    if not d or not k:
        return None
    p = os.path.join(d, k + '.json')
    try:
        if time.time() - os.path.getmtime(p) > KEEP_DAYS.get(kind, 7) * 86400:
            return None
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _file_put(kind, k, value):
    d = _dir(kind)
    if not d or not k:
        return
    try:
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, k + '.json')
        tmp = p + '.tmp%d' % os.getpid()
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(value, f, ensure_ascii=False)
        os.replace(tmp, p)
        names = [n for n in os.listdir(d) if n.endswith('.json')]
        if len(names) > MAX_FILES:      # the oldest answers go
            for n in sorted(names, key=lambda n: os.path.getmtime(os.path.join(d, n)))[:len(names) - MAX_FILES + 50]:
                try:
                    os.remove(os.path.join(d, n))
                except OSError:
                    pass
    except (OSError, TypeError, ValueError):
        pass
