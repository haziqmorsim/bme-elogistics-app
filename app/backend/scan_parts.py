"""1C26 — a scanned PDF read page by page in separate requests (cloud host).

On Vercel one request has one CPU and at most 300 s. A 14-page scan in one request reads the pages one after the
other (and a 40-page scan would not even finish). Here the page reads are separate requests:

  1. source  — the PDF is kept for a moment (database), the pages to read are listed;
     look    — 1D81: a PDF of several pages is looked through first (invoice_pages.py), a few pages per request, and
     choose  — only the pages of the invoice are left to read;
  2. page    — one page is read (the same one-page OCR worker as always) and its result kept;
  3. finish  — the page results are put together exactly as a whole-PDF scan does (v46_batch_ocr.scan_batch),
               the source is removed.

The browser sends several page requests at the same time; the cloud host can run them on separate CPUs. The result
is the same as one whole-PDF request: same worker, same page results, same assembly.
"""
import datetime
import json
import os
import re
import secrets
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_BYTES = 50 * 1024 * 1024          # 1D81: a month of papers in one PDF; what is kept of it is cut to the invoice's own pages (invoice_pages.finish)
_REF = re.compile(r'^[A-Za-z0-9_-]{20,64}$')
SOURCES = '''CREATE TABLE IF NOT EXISTS bm_scan_sources (ref TEXT PRIMARY KEY, data BYTEA NOT NULL, name TEXT NOT NULL,
    pages TEXT NOT NULL, created_at TEXT NOT NULL)'''
# 1C33: each page as its own small PDF, so a page request on another server instance downloads one page, not the
# whole PDF (a 20 MB scan read on 4 instances moved 4 × 20 MB — as hex text, twice that — out of Supabase).
PAGE_SOURCES = '''CREATE TABLE IF NOT EXISTS bm_scan_source_pages (ref TEXT NOT NULL, page INTEGER NOT NULL, data BYTEA NOT NULL,
    created_at TEXT NOT NULL, PRIMARY KEY (ref, page))'''
RESULTS = '''CREATE TABLE IF NOT EXISTS bm_scan_page_results (ref TEXT NOT NULL, page INTEGER NOT NULL, result TEXT NOT NULL,
    created_at TEXT NOT NULL, PRIMARY KEY (ref, page))'''


def _db():
    import db_backend
    return db_backend.connect(ROOT / 'postgresql_connection', timeout=20)


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def _check(ref):
    if not _REF.match(str(ref or '')):
        raise ValueError('Bad scan reference')
    return ref


def source(blob, name='', page_spec=''):
    """Keep the PDF (a photo becomes a one-page PDF); returns {ref, pages, pageCount, sourceFile}."""
    if not blob or len(blob) > MAX_BYTES:
        raise ValueError('The PDF must be under 50 MB')
    if not blob.startswith(b'%PDF'):
        import supplier_document_import as sdi
        if not sdi._is_image(blob, str(name or '').lower()):
            raise ValueError('Not a PDF or a picture of the invoice')
        blob = sdi._picture_pdf(blob)
        name = (re.sub(r'\.[A-Za-z0-9]{2,5}$', '', name) or 'invoice-photo') + '.pdf' if name else ''
    import pymupdf as fitz
    import invoice_pages
    from invoice_scanner import parse_page_spec
    looks = []
    with fitz.open(stream=blob, filetype='pdf') as pdf:
        count = len(pdf)
        if str(page_spec or '').strip() or count < 2:
            pages = parse_page_spec(page_spec, count)
        elif count > invoice_pages.MAX_PAGES:
            raise ValueError('This PDF has %d pages. %d pages are the most in one go: split it.' % (count, invoice_pages.MAX_PAGES))
        else:                                                   # 1D81: which pages are the invoice is found first
            pages = list(range(count))
            looks = [f for f in (invoice_pages._own_text(pdf[i], i + 1) for i in pages) if f]
    parts = []
    if len(pages) > 1:
        try:
            parts = list(_single_pages(blob, pages))
        except Exception as exc:              # the whole PDF is kept anyway
            print('Scan pages not split:', type(exc).__name__, str(exc)[:120], flush=True)
            parts = []
    ref = secrets.token_urlsafe(24)
    now = _now()
    with _db() as c:
        c.execute(SOURCES)
        c.execute(RESULTS)
        old = (now - datetime.timedelta(hours=2)).isoformat()
        c.execute('DELETE FROM bm_scan_page_results WHERE created_at<?', (old,))
        c.execute('DELETE FROM bm_scan_sources WHERE created_at<?', (old,))
        c.execute('INSERT INTO bm_scan_sources(ref,data,name,pages,created_at) VALUES(?,?,?,?,?)',
                  (ref, bytes(blob), str(name or '')[:240], json.dumps(pages), now.isoformat()))
        if parts:
            c.execute(PAGE_SOURCES)
            c.execute('DELETE FROM bm_scan_source_pages WHERE created_at<?', (old,))
            for index, part in parts:
                c.execute('INSERT INTO bm_scan_source_pages(ref,page,data,created_at) VALUES(?,?,?,?)',
                          (ref, index, part, now.isoformat()))
        for f in looks:
            _keep_look(c, ref, f)
    _cache_put(ref, bytes(blob))
    out = {'ref': ref, 'pages': [p + 1 for p in pages], 'pageCount': count, 'sourceFile': name}
    if count > 1 and not str(page_spec or '').strip():
        have = {f['page'] for f in looks}
        out.update(pages=[], look=[p + 1 for p in pages if p + 1 not in have])
    return out


def _keep_look(c, ref, f):
    """What a page is, kept beside the page results under the page's number with a minus before it."""
    c.execute('INSERT INTO bm_scan_page_results(ref,page,result,created_at) VALUES(?,?,?,?) '
              'ON CONFLICT(ref,page) DO UPDATE SET result=excluded.result,created_at=excluded.created_at',
              (ref, -int(f['page']), json.dumps(f, ensure_ascii=False), _now().isoformat()))


def _looks(ref):
    with _db() as c:
        c.execute(RESULTS)
        rows = c.execute('SELECT result FROM bm_scan_page_results WHERE ref=? AND page<0', (_check(ref),)).fetchall()
    return sorted((json.loads(r[0]) for r in rows), key=lambda f: f['page'])


def look(ref, page_numbers):
    """1D81: what a few pages are (invoice_pages.look), kept for choose()."""
    import invoice_pages
    done = []
    for p in [int(p) for p in page_numbers if int(p) > 0][:12]:
        blob = _page_blob(ref, p - 1)
        if blob is None:
            blob = _load(ref)[0]
        done += invoice_pages.look(blob, [p - 1])
    with _db() as c:
        c.execute(RESULTS)
        for f in done:
            _keep_look(c, _check(ref), f)
    return {'done': len(done)}


def choose(ref):
    """1D81: the pages to read in full, from what every page is."""
    import invoice_pages
    got = invoice_pages.choose(_looks(ref))
    with _db() as c:
        c.execute('UPDATE bm_scan_sources SET pages=? WHERE ref=?', (json.dumps([p - 1 for p in got['read']]), _check(ref)))
    return {'pages': got['read']}


def _single_pages(blob, pages):
    """(index, PDF bytes) for each page: blank pages in front, the page itself at its own place — so the one-page OCR
    worker reads it with the same page number as in the whole PDF. Blank pages cost a few hundred bytes each."""
    import pymupdf as fitz
    with fitz.open(stream=blob, filetype='pdf') as src:
        for index in pages:
            with fitz.open() as out:
                rect = src[index].rect
                for _ in range(index):
                    out.new_page(width=rect.width, height=rect.height)
                out.insert_pdf(src, from_page=index, to_page=index)
                yield index, out.tobytes(garbage=3, deflate=True)


def _page_blob(ref, index):
    """The PDF to read page `index` from: the whole PDF on this instance if it is here, else that page alone."""
    try:
        blob = _cache_file(ref).read_bytes()
        if blob.startswith(b'%PDF'):
            with _db() as c:
                meta = c.execute('SELECT LENGTH(data) FROM bm_scan_sources WHERE ref=?', (_check(ref),)).fetchone()
            if meta and len(blob) == int(meta[0] or -1):
                return blob
    except (OSError, ValueError, TypeError):
        pass
    try:
        with _db() as c:
            c.execute(PAGE_SOURCES)
            row = c.execute('SELECT data FROM bm_scan_source_pages WHERE ref=? AND page=?', (_check(ref), int(index))).fetchone()
        if row and row[0]:
            return bytes(row[0])
    except Exception:
        pass
    return None


# 1C30: every page request used to fetch the whole PDF from the database again — a 20 MB, 40-page scan moved about
# 800 MB out of Supabase (the free plan allows 5 GB a month). The PDF is now kept on the server instance that receives it
# (and on any instance after its first fetch), so each instance reads it from the database at most once.
_CACHE = Path(tempfile.gettempdir()) / 'bm_scan_cache'


def _cache_file(ref):
    return _CACHE / (_check(ref) + '.bin')


def _cache_put(ref, blob):
    try:
        _CACHE.mkdir(parents=True, exist_ok=True)
        cutoff = _now().timestamp() - 2 * 3600
        for f in _CACHE.glob('*.bin'):
            try:
                if f.stat().st_mtime < cutoff:
                    f.unlink()
            except OSError:
                pass
        tmp = _cache_file(ref).with_suffix('.part')
        tmp.write_bytes(blob)
        os.replace(tmp, _cache_file(ref))
    except OSError:
        pass


def _load(ref):
    with _db() as c:
        c.execute(SOURCES)
        meta = c.execute('SELECT name,pages,LENGTH(data) FROM bm_scan_sources WHERE ref=?', (_check(ref),)).fetchone()
        if not meta:
            raise KeyError('This scan has expired — please scan the PDF again')
        try:
            blob = _cache_file(ref).read_bytes()
            if len(blob) == int(meta[2] or -1):
                return blob, meta[0], json.loads(meta[1])
        except (OSError, ValueError, TypeError):
            pass
        row = c.execute('SELECT data FROM bm_scan_sources WHERE ref=?', (ref,)).fetchone()
    if not row:
        raise KeyError('This scan has expired — please scan the PDF again')
    blob = bytes(row[0])
    _cache_put(ref, blob)
    return blob, meta[0], json.loads(meta[1])


def page(ref, page_no, ai=False):
    """Read one page (1-based) with the one-page OCR worker and keep the result (1C57: ai — Claude reads it first;
    'needsFull' in the answer: read it again with ai=False)."""
    index = int(page_no) - 1
    blob = _page_blob(ref, index)
    if blob is None:
        blob, _, pages = _load(ref)
        if index not in pages:
            raise ValueError('Page %s is not part of this scan' % page_no)
    else:
        with _db() as c:
            meta = c.execute('SELECT pages FROM bm_scan_sources WHERE ref=?', (_check(ref),)).fetchone()
        if not meta:
            raise KeyError('This scan has expired — please scan the PDF again')
        if index not in json.loads(meta[0]):
            raise ValueError('Page %s is not part of this scan' % page_no)
    import v46_batch_ocr
    fd, temp_name = tempfile.mkstemp(prefix='bm_ocr_', suffix='.pdf')
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(blob)
        result = v46_batch_ocr.run_page(temp_name, index, ai=ai)
    finally:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
    with _db() as c:
        c.execute(RESULTS)
        c.execute('INSERT INTO bm_scan_page_results(ref,page,result,created_at) VALUES(?,?,?,?) '
                  'ON CONFLICT(ref,page) DO UPDATE SET result=excluded.result,created_at=excluded.created_at',
                  (ref, index, json.dumps(result, ensure_ascii=False, default=str), _now().isoformat()))
    return {'page': index + 1, 'invoices': len(result.get('invoices') or []), 'errors': result.get('pageErrors') or [],
            'needsFull': bool(result.get('aiNeedsFull')), **({'took': result['took']} if result.get('took') else {})}


def batch_size():
    """1C57: pages per request on the cloud host — while Claude reads the pages (they are read side by side, four at a time; the
    server mostly waits) 12 (1D10: a new page begins as soon as one is done, not when the slowest of four is), 2 with Tesseract alone (one CPU: side by side would not be quicker)."""
    try:
        import ai_page_reader
        return 12 if ai_page_reader.enabled() else 2
    except Exception:  # noqa: BLE001
        return 2


def pages(ref, page_numbers):
    """Several pages of one scan in one request (see batch_size)."""
    nums = [int(p) for p in page_numbers if int(p) > 0]
    if not nums:
        raise ValueError('No pages')
    use_ai = False
    try:
        import ai_page_reader
        use_ai = ai_page_reader.enabled()
    except Exception:  # noqa: BLE001
        pass
    if not use_ai:
        return [page(ref, p) for p in nums]
    if len(nums) == 1:      # 1C86: a one-page request was read by Tesseract only — Claude never saw a one-page invoice
        out = [page(ref, nums[0], ai=True)]
        return [page(ref, r['page']) if r.get('needsFull') else r for r in out]
    workers = min(4, len(nums))
    from concurrent.futures import ThreadPoolExecutor
    import pdf_turn
    with pdf_turn.away(), ThreadPoolExecutor(max_workers=workers) as pool:
        out = list(pool.map(lambda p: page(ref, p, ai=True), nums))
    # what Claude's reading did not prove complete: the full Tesseract reading, one page after the other (one CPU). 1D10: three here;
    # more of them (Claude away in the middle of a long scan) are asked for by the page one by one, so no request runs into its time limit
    full = [r['page'] for r in out if r.get('needsFull')][:3]
    return [page(ref, r['page']) if r['page'] in full else r for r in out]


def state(ref):
    """1D10: how many pages of a scan are read so far (the page that sent it shows "5 of 12 pages read")."""
    with _db() as c:
        c.execute(RESULTS)
        row = c.execute('SELECT COUNT(*) FROM bm_scan_page_results WHERE ref=? AND page>=0', (_check(ref),)).fetchone()
    return {'done': int((row or [0])[0] or 0)}


def finish(ref):
    """Put the page results together like a whole-PDF scan. Returns (scan_result, blob, source_name, what the pages are or None)."""
    blob, name, pages = _load(ref)
    looks = _looks(ref)
    if looks and not pages:
        import invoice_pages
        return invoice_pages.nothing(looks), blob, name, looks
    with _db() as c:
        c.execute(RESULTS)
        rows = c.execute('SELECT page,result FROM bm_scan_page_results WHERE ref=? AND page>=0', (ref,)).fetchall()
    got = {int(r[0]): json.loads(r[1]) for r in rows}
    missing = [p + 1 for p in pages if p not in got]
    if missing:
        raise ValueError('Page(s) %s were not read yet — please try again' % ', '.join(map(str, missing)))
    if len(pages) == 1:
        result = got[pages[0]]          # one page: exactly what the one-page scan answers
    else:
        import v46_batch_ocr
        result = v46_batch_ocr.scan_batch(blob, pages, page_results=got)
    if looks:
        import invoice_pages
        invoice_pages.papers_say(result, looks)
    return result, blob, name, looks or None


def drop(ref):
    with _db() as c:
        c.execute(RESULTS)
        c.execute(SOURCES)
        c.execute('DELETE FROM bm_scan_page_results WHERE ref=?', (ref,))
        c.execute('DELETE FROM bm_scan_sources WHERE ref=?', (ref,))
        try:
            c.execute(PAGE_SOURCES)
            c.execute('DELETE FROM bm_scan_source_pages WHERE ref=?', (ref,))
        except Exception:
            pass
    _give_back()
    try:
        _cache_file(ref).unlink()
    except (OSError, ValueError):
        pass


def _give_back():
    """1D81: a deleted file leaves its space behind in PostgreSQL. When no scan is waiting, the room the PDFs took is given back at once
    (a month of papers is 30 MB, twice); when somebody else is scanning just now, the next one does it."""
    import db_backend
    if getattr(db_backend, '_MSSQL', False):
        return
    try:
        with _db() as c:
            c.execute('LOCK TABLE bm_scan_sources,bm_scan_source_pages IN ACCESS EXCLUSIVE MODE NOWAIT')
            if not c.execute('SELECT 1 FROM bm_scan_sources LIMIT 1').fetchone():
                c.execute('TRUNCATE TABLE bm_scan_sources,bm_scan_source_pages')
    except Exception as exc:  # noqa: BLE001 — only tidying up
        print('Scan space not given back:', type(exc).__name__, str(exc)[:90], flush=True)


def keep_blob(blob, name=''):
    """Keep a file for a moment for a later request (a quotation picture's extra readings)."""
    ref = secrets.token_urlsafe(24)
    now = _now()
    with _db() as c:
        c.execute(SOURCES)
        c.execute('DELETE FROM bm_scan_sources WHERE created_at<?', ((now - datetime.timedelta(hours=2)).isoformat(),))
        c.execute('INSERT INTO bm_scan_sources(ref,data,name,pages,created_at) VALUES(?,?,?,?,?)',
                  (ref, bytes(blob), str(name)[:240], '[]', now.isoformat()))
    _cache_put(ref, bytes(blob))
    return ref


def keep_staged(token, name, blob):
    """1D81: the PDF of a scan, until its review is saved (4 hours; what is older than 2 hours is tidied away, so its time is set ahead)."""
    with _db() as c:
        c.execute(SOURCES)
        c.execute('INSERT INTO bm_scan_sources(ref,data,name,pages,created_at) VALUES(?,?,?,?,?)',
                  (_check(token), bytes(blob), str(name)[:240], '[]', (_now() + datetime.timedelta(hours=2)).isoformat()))


def staged(token):
    """(PDF, name) kept by keep_staged, or None."""
    try:
        blob, name, _ = _load(token)
        return blob, name
    except (KeyError, ValueError):
        return None


def take_blob(ref, with_name=False):
    blob, name, _ = _load(ref)
    return (blob, name) if with_name else blob
