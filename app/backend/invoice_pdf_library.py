"""Private, local PDF evidence library. No automatic inference from invoice numbers."""
import hashlib
import json
import os
import re
import uuid
import time
import cloud_store
import db_backend as database_backend
from pathlib import Path
from datetime import datetime, timezone

MAX_FILE_BYTES = 25 * 1024 * 1024


def initialize(root):
    root = Path(root)
    storage = root / 'invoice_pdf_storage'
    storage.mkdir(exist_ok=True)
    database_path = root / 'postgresql_connection'
    with database_backend.connect(database_path, timeout=15) as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS invoice_pdf_library (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_name TEXT NOT NULL,
            file_hash TEXT NOT NULL,
            storage_name TEXT NOT NULL UNIQUE,
            size_bytes INTEGER NOT NULL,
            pages INTEGER NOT NULL,
            uploaded_utc TEXT NOT NULL,
            UNIQUE(original_name, file_hash)
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS invoice_pdf_source_links (
            source_reference TEXT PRIMARY KEY COLLATE NOCASE,
            document_id INTEGER NOT NULL,
            verified_utc TEXT NOT NULL,
            FOREIGN KEY(document_id) REFERENCES invoice_pdf_library(id)
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS bm_private_evidence_blobs (sha256 TEXT PRIMARY KEY, data BYTEA NOT NULL, size_bytes BIGINT NOT NULL, created_at TEXT NOT NULL)''')
        conn.execute('CREATE INDEX IF NOT EXISTS invoice_pdf_name ON invoice_pdf_library(original_name COLLATE NOCASE)')
        conn.commit()
    return storage, database_path


def entries(root):
    _, database_path = initialize(root)
    with database_backend.connect(database_path, timeout=15) as conn:
        conn.row_factory = database_backend.Row
        rows = conn.execute('SELECT id, original_name, size_bytes, pages, uploaded_utc, file_hash FROM invoice_pdf_library ORDER BY id DESC').fetchall()
    return [dict(r) for r in rows]


def store(root, filename, blob):
    import pymupdf as fitz
    filename = str(filename).strip()
    if not filename or len(filename) > 240 or '/' in filename or '\\' in filename or filename in ('.', '..') or not filename.lower().endswith('.pdf'):
        raise ValueError('Use an original PDF filename, without folder paths')
    if not 10 <= len(blob) <= MAX_FILE_BYTES or not blob.startswith(b'%PDF'):
        raise ValueError('The upload must be a PDF under 25 MB')
    with fitz.open(stream=blob, filetype='pdf') as pdf:
        if pdf.is_encrypted:
            raise ValueError('Password-protected PDFs are not supported')
        if not 1 <= pdf.page_count <= 300:
            raise ValueError('Only PDFs of 1 to 300 pages are supported')
        page_count = pdf.page_count
    storage, database_path = initialize(root)
    digest = hashlib.sha256(blob).hexdigest()
    storage_name = digest + '.pdf'
    path = storage / storage_name
    if not path.exists():
        tmp = storage / (storage_name + '.upload')
        tmp.write_bytes(blob)
        tmp.replace(path)
    cloud_store.push_later(path, root, filename)
    with database_backend.connect(database_path, timeout=15) as conn:
        cloud_store.save_blob(conn, digest, blob, datetime.now(timezone.utc).isoformat(), 'Invoice', filename)
        conn.execute('INSERT OR IGNORE INTO invoice_pdf_library(original_name,file_hash,storage_name,size_bytes,pages,uploaded_utc) VALUES(?,?,?,?,?,?)',
                     (filename, digest, storage_name, len(blob), page_count, datetime.now(timezone.utc).isoformat()))
        row = conn.execute('SELECT id FROM invoice_pdf_library WHERE original_name=? AND file_hash=?', (filename, digest)).fetchone()
        stored_name = filename
        if row is None:
            # V130A fix: the same PDF saved under another name (e.g. "Invoice (1).pdf") is the
            # same evidence. Reuse the existing record instead of failing with a None lookup.
            row = conn.execute('SELECT id, original_name FROM invoice_pdf_library WHERE file_hash=? ORDER BY id LIMIT 1', (digest,)).fetchone()
            if row is None:
                raise ValueError('PDF evidence could not be stored; please retry')
            stored_name = row[1]
        conn.commit()
    return {'ok': True, 'id': row[0], 'name': stored_name, 'pages': page_count}


def document(root, document_id):
    storage, database_path = initialize(root)
    with database_backend.connect(database_path, timeout=15) as conn:
        row = conn.execute('SELECT original_name,storage_name FROM invoice_pdf_library WHERE id=?', (document_id,)).fetchone()
    if row is None:
        raise ValueError('PDF not found')
    path = storage / row[1]
    # PostgreSQL is authoritative. Restore a verified local cache if another
    # server uploaded the PDF, or if its local cache was removed.
    digest = str(row[1]).removesuffix('.pdf')
    if not path.is_file():cloud_store.ensure_local(path,root)
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        with database_backend.connect(database_path,timeout=15) as conn:
            saved=cloud_store.load_blob(conn,digest)
        if saved is None:
            raise ValueError('PDF evidence missing from shared storage. Cannot verify invoice')
        blob=saved
        if hashlib.sha256(blob).hexdigest()!=digest:raise ValueError('PDF evidence hash failed')
        tmp=path.with_suffix('.restore')
        tmp.write_bytes(blob);tmp.replace(path)
    return row[0], path


def links(root):
    _, database_path = initialize(root)
    with database_backend.connect(database_path,timeout=15) as conn:
        return {r[0].casefold():r[1] for r in conn.execute('SELECT source_reference,document_id FROM invoice_pdf_source_links').fetchall()}

def set_link(root, source_reference, document_id):
    source_reference=str(source_reference or '').strip()
    if not source_reference or len(source_reference)>240 or '/' in source_reference or "\\" in source_reference or not source_reference.lower().endswith('.pdf'):
        raise ValueError('Invalid source document reference')
    _, database_path=initialize(root)
    with database_backend.connect(database_path,timeout=15) as conn:
        if not conn.execute('SELECT 1 FROM invoice_pdf_library WHERE id=?',(document_id,)).fetchone():
            raise ValueError('PDF not found')
        # SQLite NOCASE primary keys behaved case-insensitively. PostgreSQL's
        # migrated lower(source_reference) unique index does too, but ON CONFLICT
        # (source_reference) alone cannot resolve conflicts against that index.
        old=conn.execute('SELECT source_reference FROM invoice_pdf_source_links WHERE lower(source_reference)=lower(?)', (source_reference,)).fetchone()
        if old:
            conn.execute('UPDATE invoice_pdf_source_links SET document_id=?,verified_utc=? WHERE source_reference=?',
                         (document_id,datetime.now(timezone.utc).isoformat(),old[0]))
        else:
            conn.execute('INSERT INTO invoice_pdf_source_links(source_reference,document_id,verified_utc) VALUES(?,?,?)',
                         (source_reference,document_id,datetime.now(timezone.utc).isoformat()))
        conn.commit()
    return {'ok':True,'source_reference':source_reference,'document_id':document_id}


# A browser scan retains only a temporary private copy. A successful approved import
# promotes that same PDF to the evidence library. Never infer from invoice number alone.
STAGE_SECONDS = 4 * 60 * 60

def canonical_name(value):
    name = str(value or '').strip()
    # Strip ONLY a final Windows duplicate suffix before the extension.
    return re.sub(r'\s*\(\d+\)(?=\.pdf$)', '', name, flags=re.IGNORECASE).casefold()

def clean_display_name(value):
    name = str(value or '').strip()
    return re.sub(r'\s*\(\d+\)(?=\.pdf$)', '', name, flags=re.IGNORECASE)

def stage_scan(root, original_name, blob):
    name = str(original_name or '').strip()
    if not name or len(name) > 240 or '/' in name or '\\' in name or not name.lower().endswith('.pdf'):
        raise ValueError('Valid original PDF filename required')
    if len(blob) > MAX_FILE_BYTES or not blob.startswith(b'%PDF'):
        raise ValueError('Only PDF files up to 25 MB')
    stage_dir = Path(root) / 'invoice_pdf_storage' / '_pending'
    stage_dir.mkdir(parents=True, exist_ok=True)
    for meta in stage_dir.glob('*.json'):
        if time.time() - meta.stat().st_mtime > STAGE_SECONDS:
            try:
                (stage_dir / (meta.stem + '.pdf')).unlink(missing_ok=True)
                meta.unlink()
            except OSError:
                pass
    # Bound temporary storage: only recent scans are useful for approval (1D81: one PDF can hold the invoices of a month, each kept by itself).
    pending = sorted(stage_dir.glob('*.json'), key=lambda x:x.stat().st_mtime, reverse=True)
    room = 400 * 1024 * 1024
    for k, old in enumerate(pending):
        pdf = stage_dir / (old.stem + '.pdf')
        room -= pdf.stat().st_size if pdf.is_file() else 0
        if k >= 120 or room < 0:
            pdf.unlink(missing_ok=True)
            old.unlink(missing_ok=True)
    token = uuid.uuid4().hex
    (stage_dir / (token + '.pdf')).write_bytes(blob)
    (stage_dir / (token + '.json')).write_text(json.dumps({'name': name,'hash':hashlib.sha256(blob).hexdigest()}),encoding='utf8')
    if os.environ.get('BM_HOSTED') == '1':
        # 1D81: on the cloud the next request may be answered by another copy of the server, which has no such file
        try:
            import scan_parts
            scan_parts.keep_staged(token, name, blob)
        except Exception as exc:  # noqa: BLE001 — the file on this copy is still there
            print('Scan not kept for other copies:', type(exc).__name__, str(exc)[:120], flush=True)
    return token

def finalize_scan(root, token, filename):
    if not re.fullmatch(r'[0-9a-f]{32}', str(token or '')):
        raise ValueError('Invalid scan token')
    stage_dir = Path(root) / 'invoice_pdf_storage' / '_pending'
    meta_path, pdf_path = stage_dir / (token + '.json'), stage_dir / (token + '.pdf')
    hosted = os.environ.get('BM_HOSTED') == '1'
    if hosted and not (meta_path.is_file() and pdf_path.is_file()):
        import scan_parts
        kept = scan_parts.staged(token)
        if kept:
            stage_dir.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(kept[0])
            meta_path.write_text(json.dumps({'name': kept[1], 'hash': hashlib.sha256(kept[0]).hexdigest()}), encoding='utf8')
    if not meta_path.is_file() or not pdf_path.is_file():
        raise ValueError('Original scanned PDF unavailable; upload it in the Library manually')
    if time.time() - meta_path.stat().st_mtime > STAGE_SECONDS:
        raise ValueError('Scanned PDF expired; rescan or upload manually')
    meta = json.loads(meta_path.read_text(encoding='utf8'))
    if meta['name'] != filename:
        raise ValueError('Scanned source filename mismatch; no PDF was linked')
    blob = pdf_path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != meta['hash']:
        raise ValueError('Scanned PDF changed; no PDF was linked')
    result = store(root, filename, blob)
    set_link(root, filename, result['id'])
    if hosted:
        import scan_parts
        scan_parts.drop(token)
    return result

def matching_documents(root, source_reference):
    query=canonical_name(source_reference)
    files=entries(root)
    if not query:return []
    matches=[r for r in files if r['original_name'].casefold()==str(source_reference).strip().casefold()]
    if not matches:
        matches=[r for r in files if canonical_name(r['original_name'])==query]
    return matches

def resolve(root, source_reference):
    source=str(source_reference or '').strip()
    if not source:return {'status':'missing','matches':[]}
    linked=links(root).get(source.casefold())
    if linked:
        matches=[x for x in entries(root) if x['id']==linked]
        if matches:return {'status':'linked','document':matches[0], 'matches':matches}
    matches=matching_documents(root,source)
    # Same name may refer to multiple distinct PDFs. Do NOT guess based on upload order.
    distinct={x['file_hash'] for x in matches}
    if len(distinct)==1 and matches:return {'status':'unique','document':matches[0], 'matches':matches}
    return {'status':'ambiguous' if matches else 'missing','matches':matches}


# Verified original PDFs delivered with the V28A package. These bytes already
# existed in the user's V27A evidence storage. Only register a verified SHA256,
# never guess by invoice number or by similar-looking filenames.
_VERIFIED_PDF_NAMES = {
    '2159dc496add2fbcb6813f4247fd82eee01d71d5b843d1f96e77b99da8098cc4': 'Shipping Invoice Dated 18th Nov.pdf',
    '7dfb0006573774683ba48f8fbeff36a079bec629b10cdf7caf4359a88ea42c60': 'Shipping Invoice Dated 17th Nov.pdf',
    '610ca701df1c598a10605da3b53c9e0b403acb8f0e6453391260989b6c60e528': 'Shipping Invoice Dated 13th Nov.pdf',
    '04912ab486e47b8252396a3054dc865fdb269b3decd6b9a0eaebb3c111fe349f': '05112026094938-0001.pdf',
    '4ea34a2f0384185fc8f212a15bf32fb77990919bd08a7f28e111ab46a35819e8': 'MP0815.pdf',
}

def register_existing_verified_pdfs(root):
    """Idempotently restore PDF metadata after a PostgreSQL migration.

    No records are imported or amounts changed. Existing PDFs are only
    registered when the entire content matches the audited SHA256.
    """
    storage, database_path = initialize(root)
    registered=[]
    for digest, name in _VERIFIED_PDF_NAMES.items():
        path=storage/(digest+'.pdf')
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            continue
        import pymupdf
        with pymupdf.open(path) as doc:
            page_count=doc.page_count
        with database_backend.connect(database_path, timeout=15) as conn:
            file_bytes=path.read_bytes()
            if not conn.execute('SELECT 1 FROM invoice_pdf_library WHERE file_hash=?',(digest,)).fetchone():
                cloud_store.save_blob(conn,digest,file_bytes,datetime.now(timezone.utc).isoformat(),'Invoice',name)
            conn.execute("""INSERT INTO invoice_pdf_library
                (original_name,file_hash,storage_name,size_bytes,pages,uploaded_utc)
                VALUES(?,?,?,?,?,?) ON CONFLICT DO NOTHING""",
                (name,digest,digest+'.pdf',path.stat().st_size,page_count,datetime.now(timezone.utc).isoformat()))
            conn.commit()
        registered.append(name)
    return registered
