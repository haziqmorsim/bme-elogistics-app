"""1C97: the company's invoices (PDF) and Excel workbooks in OneDrive (autopro → Operations Excellence → Logistic Pdf).

How: one Power Automate flow of the autopro account, the same way the e-mails go out — no app registration, no
administrator of Microsoft 365. BoilerMech asks the flow for two things only:
    {"op": "put", "name": "<file name>", "content": "<base64>"}   → {"id": "<the file's id>", "size": <bytes>}
    {"op": "get", "id": "<the file's id>"}                        → {"content": "<base64>"}
The folder is written in the flow, so the address can only add files there; nothing can be deleted through it.

What goes there
  · Invoice PDFs: OneDrive is where they are kept; they are read back from there.
  · Excel workbooks (the Land to Land library): a copy for people to open. BoilerMech goes on reading its own copy in the
    storage bucket, because Microsoft 365 writes its own details into Office files (their content changes a little) and
    the workbook is needed when a server starts.
  · Nothing else: quotations, evidence, signed work orders, delivery papers, photos, the program's data files, caches and
    the weekly database copy stay in the storage bucket (cloud_store.py).

Where the pieces are
  · The flow address holds its own key: kept encrypted in the database (bm_app_settings, like the e-mail flow), so the
    PC and the cloud server both have it. BM_ONEDRIVE_FLOW_URL in the environment wins when it is set.
  · bm_onedrive_files: which file (by the SHA-256 of its content) is which file in OneDrive. Files are read back by their
    id, so renaming one or moving it to another folder of the same OneDrive does not break anything.

Never loses a document: an invoice that OneDrive does not take now goes to the bucket (or the database) as before and is
copied later. An old copy is removed only after the file in OneDrive was read back and is the same, byte for byte.
"""
import base64
import datetime
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY_NAME = 'onedrive'
FOLDER = 'Operations Excellence / Logistic Pdf'
MAX_BYTES = 50 * 1024 ** 2
TABLE = '''CREATE TABLE IF NOT EXISTS bm_onedrive_files (
    sha256 TEXT PRIMARY KEY, kind TEXT NOT NULL, item_id TEXT NOT NULL, name TEXT NOT NULL, size_bytes BIGINT NOT NULL,
    saved_at TEXT NOT NULL, only_copy INTEGER NOT NULL DEFAULT 0)'''
# kind 'pdf' = an invoice, kept in OneDrive · 'copy' = an Excel workbook, a copy for people
# only_copy 1 = no copy in the bucket or the database any more
SCHEMA = {'type': 'object', 'properties': {k: {'type': 'string'} for k in ('op', 'name', 'content', 'id')}}
INVOICE_FOLDERS = ('invoice_pdf_storage', 'invoice_sources_pending_review')
EXCEL_FOLDER = 'excel_source_library'
_cache = {'at': 0.0, 'value': None}
_state = {'lastError': '', 'downUntil': 0.0}
_recent = {}
_bad = {}                      # what could not be copied / checked a moment ago: not tried again for ten minutes
_ready = set()
_lock = threading.Lock()


class OneDriveError(Exception):
    pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def _h(blob):
    return hashlib.sha256(blob).hexdigest()


def is_pdf(blob):
    return b'%PDF-' in bytes(blob[:1024])


# ── settings ──
def settings(max_age=60):
    url = str(os.environ.get('BM_ONEDRIVE_FLOW_URL') or '').strip()
    if url:
        return {'url': url, 'from': 'environment', 'moving': '1'}
    if _cache['value'] is not None and time.monotonic() - _cache['at'] < max_age:
        return dict(_cache['value'])
    import mail_store
    try:
        with mail_store._open() as conn:
            row = conn.execute('SELECT value FROM bm_app_settings WHERE key=?', (KEY_NAME,)).fetchone()
        value = (mail_store.unseal(row[0]) if row else None) or {}
    except Exception:  # noqa: BLE001 — database busy: what was known a moment ago still holds
        return dict(_cache['value'] or {})
    _cache.update(at=time.monotonic(), value=value)
    return dict(value)


def _save(value):
    import mail_store
    sealed = mail_store.seal(value)
    with mail_store._open() as conn:
        conn.execute('''INSERT INTO bm_app_settings(key,value,updated_at) VALUES(?,?,?)
            ON CONFLICT (key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at''', (KEY_NAME, sealed, _now()))
        conn.commit()
    _cache.update(at=time.monotonic(), value=dict(value))


def enabled():
    import email_delivery
    if not email_delivery.flow_url_ok(settings().get('url')):
        return False
    _table()
    return True


def _table(root=ROOT):
    """Made once, in a connection of its own (never inside somebody's half-finished save)."""
    key = (str(root), os.environ.get('BOILERMECH_DATABASE_URL', ''), os.environ.get('BM_TEST_SQLITE', ''))
    if key not in _ready:
        with _db(root) as c:
            c.execute(TABLE)
            c.commit()
        _ready.add(key)


# ── the flow ──
def _open_url(req, timeout):
    """One request to the flow (tests put a stand-in here)."""
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def _call(body, timeout=60, url=None):
    import email_delivery
    url = url or settings().get('url') or ''
    if not email_delivery.flow_url_ok(url):
        raise OneDriveError('OneDrive is not set up')
    req = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'), method='POST',
                                 headers={'Content-Type': 'application/json'})
    try:
        status, raw = _open_url(req, timeout)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise OneDriveError('The flow refused the request: in its first step set “Who can trigger the flow” to “Anyone”, save, and copy the HTTP URL again.')
        if e.code == 404:
            raise OneDriveError('This flow address no longer exists: copy the HTTP URL from the flow again.')
        if e.code == 429:
            raise OneDriveError('OneDrive is busy (too many files in a minute). Try again in a minute.')
        if e.code in (500, 502, 504):
            raise OneDriveError('The flow could not finish' + (' saving the file' if body.get('op') == 'put' else ' opening the file (deleted from OneDrive, or no access)')
                                + '. Power Automate → the flow → 28-day run history shows the step that failed.')
        raise OneDriveError(f'The flow answered with error {e.code}.')
    except (urllib.error.URLError, OSError) as e:
        why = getattr(e, 'reason', e)
        raise OneDriveError('OneDrive did not answer in time.' if 'timed out' in str(why).lower() else f'Cannot reach Power Automate: {type(e).__name__}')
    if status == 202:
        raise OneDriveError('The flow took the request but sent nothing back: each side of the condition must end with a Response step.')
    try:
        out = json.loads(raw.decode('utf-8-sig') or '{}')
    except (ValueError, UnicodeDecodeError):
        raise OneDriveError('The flow’s Response step does not send the text from the instructions.')
    if not isinstance(out, dict):
        raise OneDriveError('The flow’s Response step does not send the text from the instructions.')
    return out


def file_name(kind, original, sha, ext='.pdf'):
    """“Invoice - <the name it was uploaded with> - 1a2b3c4d.pdf”: readable, and never two different files with one name."""
    stem = re.sub(r'\.(pdf|xlsx|xlsm)$', '', str(original or '').strip(), flags=re.I)
    if re.fullmatch(r'[0-9a-f]{64}', stem):
        stem = ''
    stem = re.sub(r'[\x00-\x1f\\/:*?"<>|#%&~{}]+', ' ', stem)
    stem = re.sub(r'\s+', ' ', stem).strip(' .')[:90].strip(' .')
    return ' - '.join(x for x in (kind or 'Document', stem, sha[:8]) if x) + ext


def _send(blob, name, timeout, url=None, exact=True):
    out = _call({'op': 'put', 'name': name, 'content': base64.b64encode(blob).decode('ascii')}, timeout, url)
    item = str(out.get('id') or '')
    if not item or '@{' in item:
        raise OneDriveError('The flow saved nothing BoilerMech can find again: its Response step must send the file’s Id.')
    try:
        size = int(out.get('size'))
    except (TypeError, ValueError):
        size = None
    if exact and size is not None and size != len(blob):
        raise OneDriveError(f'OneDrive kept {size} bytes instead of {len(blob)}: “File Content” in the flow must be the expression from the instructions.')
    return item


def _fetch(item, timeout=60, url=None):
    out = _call({'op': 'get', 'id': item}, timeout, url)
    try:
        return base64.b64decode(str(out.get('content') or ''), validate=True)
    except ValueError:
        raise OneDriveError('The flow’s second Response step does not send the text from the instructions.')


# ── which PDF is which file ──
def _db(root=ROOT):
    import db_backend
    return db_backend.connect(Path(root) / 'postgresql_connection', timeout=20)


def find(conn, sha):
    """{'id', 'name', 'only'} when this PDF is in OneDrive, else None."""
    row = conn.execute("SELECT item_id,name,only_copy FROM bm_onedrive_files WHERE sha256=? AND kind='pdf'", (sha,)).fetchone()
    return {'id': row[0], 'name': row[1], 'only': bool(row[2])} if row else None


def _note(conn, sha, kind, item, name, size, only):
    conn.execute('INSERT INTO bm_onedrive_files(sha256,kind,item_id,name,size_bytes,saved_at,only_copy) VALUES(?,?,?,?,?,?,?) '
                 'ON CONFLICT(sha256) DO NOTHING', (sha, kind, item, name, size, _now(), 1 if only else 0))


def _known(conn, sha):
    return conn.execute('SELECT 1 FROM bm_onedrive_files WHERE sha256=?', (sha,)).fetchone() is not None


def _keep(conn, sha, blob, name, kind, only, timeout):
    with _lock:
        hit = _recent.get(sha)
        if hit is None:
            if time.monotonic() < _state['downUntil']:
                return False
            try:
                try:
                    item = _send(blob, name, timeout, exact=kind == 'pdf')
                except OneDriveError as first:
                    if 'could not finish' not in str(first):
                        raise
                    # a file of that name is there from a save that was cut off half-way: one more try under a new name
                    stem, ext = os.path.splitext(name)
                    name = stem + '-' + secrets.token_hex(2) + ext
                    item = _send(blob, name, timeout, exact=kind == 'pdf')
            except OneDriveError as exc:
                # the next two minutes go straight to the usual place, so nobody waits for a flow that is down
                _state.update(lastError=str(exc), downUntil=time.monotonic() + 120)
                return False
            hit = (item, name)
            if len(_recent) > 500:
                _recent.clear()
            _recent[sha] = hit
            _state.update(lastError='', downUntil=0.0)
    _note(conn, sha, kind, hit[0], hit[1], len(blob), only)
    return True


def put(conn, sha, blob, original='', only=True, timeout=45):
    """Keep one invoice PDF in OneDrive. True when it is there; False when OneDrive cannot take it now (the caller keeps
    it where it was kept before). only: no other copy is being kept."""
    if not is_pdf(blob) or len(blob) > MAX_BYTES or not enabled():
        return False
    return _known(conn, sha) or _keep(conn, sha, blob, file_name('Invoice', original, sha), 'pdf', only, timeout)


def put_excel(conn, sha, blob, original='', timeout=45):
    """A copy of an Excel workbook for people to open (BoilerMech keeps reading its own)."""
    if not bytes(blob[:2]) == b'PK' or len(blob) > MAX_BYTES or not enabled():
        return False
    return _known(conn, sha) or _keep(conn, sha, blob, file_name('Excel', original, sha, '.xlsx'), 'copy', False, timeout)


def get(row, sha):
    """The PDF, checked against its SHA-256 (one more try after a short wait), or None."""
    for wait in (0, 2):
        if wait:
            time.sleep(wait)
        try:
            blob = _fetch(row['id'])
        except OneDriveError as exc:
            _state['lastError'] = f'{row["name"]}: {exc}'
            continue
        if _h(blob) == sha:
            return blob
        _state['lastError'] = f'{row["name"]}: the file in OneDrive was changed, it is no longer the original'
        return None
    return None


# ── the invoices and workbooks that are still only in the bucket or the database ──
def _known_names(root):
    """SHA-256 → the name it was uploaded with."""
    out = {}
    try:
        with _db(root) as c:
            out.update({str(r[0]): str(r[1]) for r in c.execute('SELECT file_hash,original_name FROM invoice_pdf_library ORDER BY id DESC').fetchall()})
    except Exception:  # noqa: BLE001 — a table this system does not have
        pass
    try:
        import cloud_store
        rel = EXCEL_FOLDER + '/versions/manifest.json'
        p = Path(root) / rel
        text = p.read_bytes() if p.is_file() else (cloud_store.get('files/' + rel) if cloud_store.enabled() else None)
        out.update({str(x.get('sha')): str(x.get('filename') or '') for x in json.loads(text or b'[]')})
    except Exception:  # noqa: BLE001 — only the names are missing then
        pass
    return out


def _waiting(root):
    """[(sha, where, key)] — invoice PDFs and Excel workbooks that are not in OneDrive yet."""
    out, seen = [], set()
    import cloud_store
    _table(root)
    with _db(root) as c:
        c.execute(cloud_store.TABLE)
        done = {r[0] for r in c.execute('SELECT sha256 FROM bm_onedrive_files').fetchall()}
        rows = c.execute("SELECT path,sha256 FROM bm_cloud_files WHERE deleted_at IS NULL AND (path LIKE 'blobs/%' OR path LIKE 'invoice_%.pdf' "
                         "OR path LIKE 'excel_source_library/%.xlsx') ORDER BY path DESC").fetchall()
        c.commit()
    try:
        with _db(root) as c:
            invoices = {r[0] for r in c.execute('SELECT file_hash FROM invoice_pdf_library').fetchall()}
    except Exception:  # noqa: BLE001 — no invoice library yet
        invoices = set()
    try:
        with _db(root) as c:
            inside = [r[0] for r in c.execute('SELECT sha256 FROM bm_private_evidence_blobs ORDER BY sha256').fetchall()]
    except Exception:  # noqa: BLE001 — no such table: nothing was ever kept in the database
        inside = []
    for path, sha in rows:
        if sha in done or sha in seen or not cloud_store.enabled() or (path.startswith('blobs/') and sha not in invoices):
            continue
        seen.add(sha)
        out.append((sha, 'bucket', path if path.startswith('blobs/') else 'files/' + path))
    for sha in inside:
        if sha in invoices and sha not in done and sha not in seen:
            seen.add(sha)
            out.append((sha, 'database', sha))
    return out


def _read_old(root, where, key):
    import cloud_store
    if where == 'bucket':
        return cloud_store.get(key)
    with _db(root) as c:
        row = c.execute('SELECT data FROM bm_private_evidence_blobs WHERE sha256=?', (key,)).fetchone()
    return bytes(row[0]) if row else None


def move_batch(root=ROOT, seconds=40):
    """Copy the invoices and workbooks that are not in OneDrive yet, for about this long. Nothing is removed."""
    if not enabled():
        raise OneDriveError('OneDrive is not set up yet')
    todo, end = [x for x in _waiting(root) if _bad.get(x[0], 0) < time.monotonic()], time.monotonic() + seconds
    names = _known_names(root) if todo else {}
    copied, failed = 0, []
    for sha, where, key in todo:
        if time.monotonic() > end:
            break
        try:
            blob, why = _read_old(root, where, key), 'missing or damaged where it was kept'
        except Exception as exc:  # noqa: BLE001
            blob, why = None, str(exc)[:160]
        excel = key.endswith('.xlsx')
        if blob is not None and _h(blob) == sha and not excel and not is_pdf(blob):
            why, blob = 'not a PDF', None
        if blob is None or _h(blob) != sha:
            _bad[sha] = time.monotonic() + 600
            failed.append(f'{names.get(sha) or key}: {why}')
            continue
        name = names.get(sha) or Path(key).name
        with _db(root) as c:
            ok = put_excel(c, sha, blob, name, timeout=100) if excel else put(c, sha, blob, name, only=False, timeout=100)
            c.commit()
        if not ok:
            failed.append(_state['lastError'] or 'OneDrive did not take the file')
            break                                   # OneDrive is not taking files now: no use in trying the rest
        copied += 1
    return {'copied': copied, 'failed': failed[:5], 'left': len(_waiting(root))}


def clean_batch(root=ROOT, seconds=40):
    """Remove the old copies (bucket, database) of PDFs that are in OneDrive — each one only after the file in OneDrive
    was read back just now and is the same, byte for byte."""
    import cloud_store
    if not enabled():
        raise OneDriveError('OneDrive is not set up yet')
    end, removed, freed, failed = time.monotonic() + seconds, 0, 0, []
    ask = "SELECT sha256,item_id,name,size_bytes FROM bm_onedrive_files WHERE kind='pdf' AND only_copy=0 ORDER BY saved_at,sha256"
    _table(root)
    with _db(root) as c:
        rows = [r for r in c.execute(ask).fetchall() if _bad.get('clean ' + r[0], 0) < time.monotonic()]
    for sha, item, name, size in rows:
        if time.monotonic() > end or (len(failed) >= 3 and not removed):
            break
        blob = get({'id': item, 'name': name}, sha)
        if blob is None:
            _bad['clean ' + sha] = time.monotonic() + 600
            failed.append(_state['lastError'])
            continue
        try:
            with _db(root) as c:
                paths = [r[0] for r in c.execute('SELECT path FROM bm_cloud_files WHERE sha256=? AND deleted_at IS NULL', (sha,)).fetchall()]
            if cloud_store.enabled():
                for key in {'blobs/' + sha} | {p if p.startswith('blobs/') else 'files/' + p for p in paths}:
                    cloud_store.delete(key)
            elif paths:
                failed.append('The storage bucket is not reachable from here')
                break
            with _db(root) as c:
                # a mirrored file keeps its line: that is how its name leads to the PDF in OneDrive
                c.execute('UPDATE bm_cloud_files SET deleted_at=? WHERE path=?', (_now(), 'blobs/' + sha))
                c.execute('UPDATE bm_onedrive_files SET only_copy=1 WHERE sha256=?', (sha,))
                c.commit()
            try:
                with _db(root) as c:
                    c.execute('DELETE FROM bm_private_evidence_blobs WHERE sha256=?', (sha,))
                    c.commit()
            except Exception:  # noqa: BLE001 — no such table: nothing was kept in the database
                pass
        except Exception as exc:  # noqa: BLE001
            failed.append(f'{name}: {str(exc)[:160]}')
            continue
        removed += 1
        freed += int(size)
    with _db(root) as c:
        left = int(c.execute("SELECT COUNT(*) FROM bm_onedrive_files WHERE kind='pdf' AND only_copy=0").fetchone()[0])
    return {'removed': removed, 'freedBytes': freed, 'failed': failed[:5], 'left': left}


def daily(root=ROOT):
    """The cloud host's daily call: files that OneDrive could not take when they were saved. Only once the move was started."""
    if not enabled() or settings().get('moving') != '1':
        return None
    return move_batch(root, seconds=60)


# ── the administrator page ──
def status(root=ROOT):
    s = settings()
    import email_delivery
    ok = email_delivery.flow_url_ok(s.get('url'))
    out = {'configured': ok, 'folder': FOLDER, 'host': urllib.parse.urlsplit(s['url']).hostname if ok else '',
           'fixed': s.get('from') == 'environment', 'schema': json.dumps(SCHEMA), 'lastError': _state['lastError'] if ok else '',
           'files': 0, 'excel': 0, 'bytes': 0, 'waiting': 0, 'oldCopies': 0}
    _table(root)
    with _db(root) as c:
        for kind, n, size, old in c.execute('SELECT kind,COUNT(*),COALESCE(SUM(size_bytes),0),COALESCE(SUM(1-only_copy),0) FROM bm_onedrive_files GROUP BY kind').fetchall():
            out['bytes'] += int(size)
            if kind == 'pdf':
                out['files'], out['oldCopies'] = int(n), int(old)
            else:
                out['excel'] = int(n)
    if ok:
        out['waiting'] = len(_waiting(root))
    return out


_TEST_PDF = (b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n'
             b'3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 420 120]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n'
             b'4 0 obj<</Length 74>>stream\nBT /F1 14 Tf 24 56 Td (BoilerMech test file - you can delete this.) Tj ET\n     \nendstream endobj\n'
             b'5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n')


def connect(url):
    """Try the flow with a small PDF (saved, then read back). The address is kept only when both work."""
    import email_delivery
    if os.environ.get('BM_ONEDRIVE_FLOW_URL'):
        raise OneDriveError('The address is set by BM_ONEDRIVE_FLOW_URL on this server: change it there.')
    url = str(url or '').strip() or settings(max_age=0).get('url') or ''
    if not url:
        raise OneDriveError('Paste the flow’s HTTP URL first.')
    if not email_delivery.flow_url_ok(url):
        raise OneDriveError('This is not a Power Automate address. Copy the HTTP URL from the flow’s first step.')
    if url == email_delivery.settings().get('PA_FLOW_URL'):
        raise OneDriveError('This is the address of the e-mail flow. OneDrive needs its own flow (steps below).')
    blob = _TEST_PDF + b'%' + secrets.token_hex(8).encode() + b'\n'
    name = 'BoilerMech test ' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d') + ' ' + secrets.token_hex(2) + '.pdf'
    item = _send(blob, name, 60, url)
    if _fetch(item, 60, url) != blob:
        raise OneDriveError('The test file came back different: “Infer Content Type” must be No, and the Response text must be the one from the instructions.')
    keep = settings(max_age=0)
    _table()
    _save({'url': url, 'moving': keep.get('moving', '')})
    _state.update(lastError='', downUntil=0.0)
    return name


def start_moving():
    s = settings(max_age=0)
    if s.get('url') and s.get('moving') != '1' and s.get('from') != 'environment':
        _save({'url': s['url'], 'moving': '1'})

