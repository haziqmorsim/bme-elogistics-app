"""1D41 · the supplier's own file behind each quotation of Quote Data (Quote records and Lorry Quotes): "View document".

Until 1D40 a scanned quotation was read and let go: only its name stayed. Now the file is kept when the quotation is saved — once,
whatever number of quotations it belongs to (it is stored by its content, supplier_document_import.store_source, in the storage
bucket beside the other files) — and this table says which file belongs to which quotation. A quotation that was replaced keeps the
earlier files as well, the newest first. A quotation saved before that has none: its file can be added at any time.

A PDF or a picture is shown as it is. An e-mail and a workbook cannot be shown by a browser: they are written out as a plain page
(text only — nothing in the file runs, nothing is loaded from outside), with the files attached to the e-mail to open."""
import datetime
import html
import re

import audit_actor
import supplier_document_import as sdi

TABLE = '''CREATE TABLE IF NOT EXISTS bm_quote_files (kind TEXT NOT NULL, owner_id TEXT NOT NULL, sha256 TEXT NOT NULL, ext TEXT NOT NULL,
    name TEXT NOT NULL, size_bytes BIGINT NOT NULL, saved_at TEXT NOT NULL, saved_by TEXT NOT NULL, PRIMARY KEY (kind, owner_id, sha256))'''
KINDS = ('record', 'lorry')
MAX_FILES = 40
_ready = set()


def _conn():
    import quote_records
    c = quote_records._conn()
    key = str(quote_records.DB)
    if key not in _ready:
        c.execute(TABLE)
        c.commit()
        _private(c)
        _ready.add(key)
    return c


def _private(c):
    """Only this app reads the table, not Supabase's own web address for tables."""
    try:
        for role in ('anon', 'authenticated'):
            if c.execute('SELECT 1 FROM pg_roles WHERE rolname=?', (role,)).fetchone():
                c.execute('REVOKE ALL ON TABLE bm_quote_files FROM ' + role)
        c.commit()
    except Exception:  # noqa: BLE001 — another database, or not ours to change: as the other tables
        try:
            c.rollback()
        except Exception:  # noqa: BLE001
            pass


def _one(r):
    return {'sha': r[0], 'ext': r[1], 'name': r[2], 'size': r[3], 'at': r[4], 'by': r[5]}


def of_all(kind):
    """{quotation id: [its files, the newest first]}"""
    with _conn() as c:
        rows = c.execute('SELECT owner_id, sha256, ext, name, size_bytes, saved_at, saved_by FROM bm_quote_files WHERE kind=? ORDER BY saved_at DESC', (kind,)).fetchall()
    out = {}
    for r in rows:
        out.setdefault(r[0], []).append(_one(r[1:]))
    return out


def of(kind, owner):
    with _conn() as c:
        rows = c.execute('SELECT sha256, ext, name, size_bytes, saved_at, saved_by FROM bm_quote_files WHERE kind=? AND owner_id=? ORDER BY saved_at DESC', (kind, owner)).fetchall()
    return [_one(r) for r in rows]


def link(kind, owner, src, actor):
    """A file kept already (store_source) belongs to this quotation too. Added again it comes to the front."""
    now, who = datetime.datetime.now(datetime.timezone.utc).isoformat(), audit_actor.actor_name(actor)
    with _conn() as c:
        c.execute('INSERT INTO bm_quote_files(kind,owner_id,sha256,ext,name,size_bytes,saved_at,saved_by) VALUES(?,?,?,?,?,?,?,?) '
                  'ON CONFLICT(kind,owner_id,sha256) DO UPDATE SET name=excluded.name, saved_at=excluded.saved_at, saved_by=excluded.saved_by',
                  (kind, owner, src['sha256'], src['ext'], src['name'], src['size'], now, who))
        audit_actor.log_event(c, 'quote_file', owner, 'ADD', actor, detail={'kind': kind, 'name': src['name']})
        c.commit()


def add(kind, owner, blob, name, actor):
    if kind not in KINDS:
        raise ValueError('Unknown quotation')
    if not blob:
        raise ValueError('The file is empty')
    if len(blob) > sdi.MAX_BYTES:
        raise ValueError('File must be under 25 MB')
    why = sdi.refuse(blob, name)
    if why:
        raise ValueError(why)
    if kind == 'record':
        import quote_records
        found = quote_records.get(owner)
    else:
        import lorry_quotes
        found = lorry_quotes.get(owner)
    if not found:
        raise KeyError('This quotation was deleted meanwhile')
    if len(of(kind, owner)) >= MAX_FILES:
        raise ValueError(f'At most {MAX_FILES} files for one quotation')
    link(kind, owner, sdi.store_source(blob, name), actor)
    return of(kind, owner)


def move(kind, owner, to):
    """1D44 · the files of a quotation saved twice go to the one that stays."""
    with _conn() as c:
        for r in c.execute('SELECT sha256, ext, name, size_bytes, saved_at, saved_by FROM bm_quote_files WHERE kind=? AND owner_id=?', (kind, owner)).fetchall():
            c.execute('INSERT INTO bm_quote_files(kind,owner_id,sha256,ext,name,size_bytes,saved_at,saved_by) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(kind,owner_id,sha256) DO NOTHING', (kind, to) + tuple(r))
        c.execute('DELETE FROM bm_quote_files WHERE kind=? AND owner_id=?', (kind, owner))
        c.commit()


def back(kind, owner, files, source, actor):
    """1D55 · the files of a quotation that was deleted and is there again: as the audit log kept them, else the file it was read from when that is still in the store."""
    now, who = datetime.datetime.now(datetime.timezone.utc).isoformat(), audit_actor.actor_name(actor)
    rows = [(f.get('sha'), f.get('ext'), f.get('name'), f.get('size') or 0, f.get('at') or now, f.get('by') or who) for f in files if isinstance(f, dict) and f.get('sha') and f.get('ext')]
    if not rows and re.fullmatch(r'[0-9a-f]{64}', str((source or {}).get('sha') or '')):
        sha, name = source['sha'], str(source.get('name') or 'quotation')
        ext = ('.' + name.rsplit('.', 1)[-1].lower()) if '.' in name else '.pdf'
        try:
            p = sdi.source_path(sha, '.jpg' if ext == '.jpeg' else ext)
            if p.exists():
                rows = [(sha, '.jpg' if ext == '.jpeg' else ext, name[:160], p.stat().st_size, now, who)]
        except Exception:  # noqa: BLE001 — the file is gone: the quotation is there without it, and it can be added again
            pass
    with _conn() as c:
        for r in rows:
            c.execute('INSERT INTO bm_quote_files(kind,owner_id,sha256,ext,name,size_bytes,saved_at,saved_by) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(kind,owner_id,sha256) DO NOTHING', (kind, owner) + r)
        c.commit()


def forget(kind, owner):
    """The quotation was deleted (the file itself may belong to another one and stays in the store)."""
    with _conn() as c:
        c.execute('DELETE FROM bm_quote_files WHERE kind=? AND owner_id=?', (kind, owner))
        c.commit()


# ── shown ──────────────────────────────────────────────────────────────────────────────────────
_CSS = """body{margin:0;background:#eef1f5;color:#0f1a33;font:15px/1.5 "Segoe UI",system-ui,sans-serif}main{max-width:980px;margin:0 auto;padding:24px 18px 60px}
h1{font-size:19px;margin:0 0 4px;overflow-wrap:anywhere}.meta{color:#5a6478;margin:0 0 16px;overflow-wrap:anywhere}.paper{background:#fff;border:1px solid #dfe3ea;border-radius:10px;padding:18px 20px;margin:0 0 16px}
p{margin:0 0 8px;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;margin:6px 0 12px;font-size:14px}td{border:1px solid #cdd3de;padding:5px 8px;vertical-align:top;overflow-wrap:anywhere}td.w{white-space:nowrap}
h2{font-size:15px;margin:0 0 8px}ul{margin:0;padding:0;list-style:none}li{padding:5px 0}a{color:#1d4fb8;font-weight:600}img{max-width:100%;height:auto;border:1px solid #dfe3ea}.go{margin:0 0 16px}"""


def _page(title, meta, body):
    e = html.escape
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style></head>'
            '<body><main><h1>%s</h1><p class="meta">%s</p>%s</main></body></html>' % (e(title), _CSS, e(title), e(meta), body)).encode('utf-8')


def _rows(rows):
    n = max((len(r) for r in rows), default=0)
    one = lambda c: ' class="w"' if n <= 10 and re.fullmatch(r'\S{1,12}', str(c)) else ''      # noqa: E731 — 1D67: a price or a date is not broken in the middle
    return '<table>' + ''.join('<tr>' + ''.join('<td%s>%s</td>' % (one(c), html.escape(str(c))) for c in list(r) + [''] * (n - len(r))) + '</tr>' for r in rows) + '</table>'


def _written(text, shown=None):
    """The words of an e-mail: a line with tabs is a row of a table. shown (1D43): {content id: address} of the pictures pasted into it."""
    import mail_html
    out, table, put = [], [], set()
    for ln in str(text or '').replace('\r', '').split('\n') + ['']:
        for cid in mail_html.PIC_RX.findall(ln):
            src = (shown or {}).get(cid.lower())
            if src and src not in put:
                put.add(src)
                out.append('<p><img src="%s" alt="Picture in the e-mail"></p>' % html.escape(src))
        ln = mail_html.PIC_RX.sub(' ', ln)
        if '\t' in ln.strip('\t '):
            table.append([c.strip() for c in ln.strip('\n').split('\t')])
            continue
        if table:
            out.append(_rows(table))
            table = []
        if ln.strip():
            out.append('<p>%s</p>' % html.escape(ln.strip()))
    return ''.join(out)


def _kind(name, blob):
    ext = '.' + str(name or '').lower().rsplit('.', 1)[-1] if '.' in str(name or '') else ''
    if blob[:4] == b'%PDF':
        return '.pdf'
    if blob[:8] == b'\x89PNG\r\n\x1a\n':
        return '.png'
    if blob[:3] == b'\xff\xd8\xff':
        return '.jpg'
    return ext if ext in sdi.SOURCE_EXT else ''


SHOWN = ('.pdf', '.png', '.jpg', '.gif', '.webp')


def answer(blob, ext, name, base, download=False, part=None):
    """(bytes, content type, file name, inline?) for the browser. base: the address of this file, for the files inside an e-mail."""
    if part is not None:
        import eml_files
        atts = eml_files.read(blob, name).get('attachments') or [] if ext in ('.msg', '.eml') else []
        if not 0 <= part < len(atts):
            raise KeyError('That file is not in the e-mail')
        blob, name = atts[part].get('data') or b'', str(atts[part].get('name') or 'attachment')
        ext = _kind(name, blob)
        if not download and ext in ('.xlsx', '.xlsm', '.xls', '.csv'):
            return _sheet(blob, ext, name, base + '?part=%d&download=1' % part)
        return blob, sdi.SOURCE_TYPES.get(ext, 'application/octet-stream'), name, ext in SHOWN and not download
    if download or ext in SHOWN:
        return blob, sdi.SOURCE_TYPES.get(ext, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'), name, not download
    if ext in ('.tif', '.tiff', '.bmp'):
        try:
            return sdi.tiff_pdf(blob), 'application/pdf', re.sub(r'\.\w+$', '', name) + '.pdf', True
        except Exception:  # noqa: BLE001 — as a file then
            return blob, sdi.SOURCE_TYPES.get(ext, 'application/octet-stream'), name, False
    if ext in ('.msg', '.eml'):
        import eml_files
        m = eml_files.read(blob, name)
        items, shown = [], {}
        for i, a in enumerate(m.get('attachments') or []):
            data = a.get('data') or b''
            if a.get('cid') and sdi._is_image(data, str(a.get('name') or '').lower()):
                if sdi._worth_reading(a, True):
                    shown[str(a['cid']).lower()] = '%s?part=%d' % (base, i)
                continue                                              # it stands in the message itself
            if len(data) < 6000 and _kind(a.get('name'), data) in ('.png', '.jpg', '.gif'):
                continue                                              # the logo and the icons of a signature
            items.append('<li><a href="%s?part=%d">%s</a> <span class="meta">%s KB</span></li>' % (html.escape(base), i, html.escape(str(a.get('name') or 'attachment')), format(max(1, round(len(data) / 1024)), ',d')))
        body = ('<div class="paper"><h2>Attached files</h2><ul>%s</ul></div>' % ''.join(items) if items else '') + '<div class="paper">%s</div>' % _written(m.get('marked') or m.get('body') or m.get('plainBody'), shown)
        meta = 'From %s%s%s' % (m.get('from') or '', ' <%s>' % m['fromEmail'] if m.get('fromEmail') else '', ', ' + m['sent'] if m.get('sent') else '')
        return _page(m.get('subject') or name, meta, '<p class="go"><a href="%s?download=1">Download the e-mail</a></p>' % html.escape(base) + body), 'text/html; charset=utf-8', name, True
    return _sheet(blob, ext, name, base + '?download=1')


def _sheet(blob, ext, name, get):
    parts = []
    try:
        for p in (sdi.extract(blob, name, store=False, with_pages=True, ai=False).get('pages') or [])[:30]:
            rows = [[c.get('t', '') for c in ln.get('cells') or []] for ln in (p.get('lines') or [])[:1500]]
            if rows:
                parts.append('<div class="paper"><h2>%s</h2>%s</div>' % (html.escape(str(p.get('sheet') or '')), _rows(rows)))
    except Exception:  # noqa: BLE001 — it can still be downloaded
        parts = []
    return _page(name, 'The words and figures of the workbook. Download it to see its own layout.', '<p class="go"><a href="%s">Download the file</a></p>' % html.escape(get) + (''.join(parts) or '<div class="paper"><p>This file cannot be shown here.</p></div>')), \
        'text/html; charset=utf-8', name, True
