"""1D21 · A workbook that was read in the Excel Import Center waits here until "Import" is pressed: the file, the columns chosen for it and the cells
corrected in the preview. It lay beside the program, one for everybody. On the cloud it was gone when the server had been asleep meanwhile, so whoever
looked at the preview for a while had to start again, and a colleague's workbook took its place. Each person has a place of their own now; on the
cloud it is also kept in the database, with the pieces of big uploads (gone after the import, or an hour after it was touched last)."""
import datetime
import hashlib
import json
import os
import shutil

import hosted_transfer as ht


def _who(user):
    return hashlib.sha256(str((user or {}).get('id') or 'local').encode()).hexdigest()[:24]


def _ref(user):
    return 'land:' + _who(user)          # with a ":" no upload of the browser can ever name it


def _folder(root, user):
    return root / '.land_import_staging' / _who(user)


def _local(root, user):
    d = _folder(root, user)
    try:
        return json.loads((d / 'pending.json').read_text(encoding='utf-8')), (d / 'pending.xlsx').read_bytes()
    except (OSError, ValueError):
        return None, None


def _keep_local(root, user, meta, blob=None):
    d = _folder(root, user)
    d.mkdir(parents=True, exist_ok=True)
    if blob is not None:
        (d / 'pending.xlsx').write_bytes(blob)
    (d / 'pending.json').write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')


def _row(c, user, index, total, data, now):
    c.execute('INSERT INTO bm_upload_parts(ref,idx,total,data,created_at) VALUES(?,?,?,?,?) '
              'ON CONFLICT(ref,idx) DO UPDATE SET total=excluded.total,data=excluded.data,created_at=excluded.created_at',
              (_ref(user), index, total, bytes(data), now))


def put(root, user, name, blob, **more):
    """The workbook just read, in the place of the one before it."""
    meta = {'name': name, 'sha256': hashlib.sha256(blob).hexdigest(), **more}
    if ht.uploads_active():
        now, parts = datetime.datetime.now(datetime.timezone.utc).isoformat(), [blob[i:i + ht.CHUNK] for i in range(0, len(blob), ht.CHUNK)]
        with ht._db() as c:
            c.execute(ht.PARTS_TABLE)
            c.execute('DELETE FROM bm_upload_parts WHERE ref=?', (_ref(user),))
            for n, piece in enumerate([json.dumps(meta, ensure_ascii=False).encode('utf-8')] + parts):
                _row(c, user, n, len(parts), piece, now)
    _keep_local(root, user, meta, blob)
    return meta


def load(root, user):
    """(what is known of it, the file) or (None, None)."""
    meta, blob = _local(root, user)
    if not ht.uploads_active():
        return meta, blob
    with ht._db() as c:
        c.execute(ht.PARTS_TABLE)
        head = c.execute('SELECT data,total FROM bm_upload_parts WHERE ref=? AND idx=0', (_ref(user),)).fetchone()
        if not head:
            return None, None
        meta = json.loads(bytes(head[0]).decode('utf-8'))
        if blob is None or hashlib.sha256(blob).hexdigest() != meta['sha256']:       # another server answers now than the one that read the file
            rows = c.execute('SELECT data FROM bm_upload_parts WHERE ref=? AND idx>0 ORDER BY idx', (_ref(user),)).fetchall()
            blob = b''.join(bytes(r[0]) for r in rows)
            if len(rows) != int(head[1]) or hashlib.sha256(blob).hexdigest() != meta['sha256']:
                return None, None
            _keep_local(root, user, meta, blob)
    return meta, blob


def update(root, user, meta):
    """The columns chosen, a cell corrected."""
    if ht.uploads_active():
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with ht._db() as c:
            total = c.execute('SELECT total FROM bm_upload_parts WHERE ref=? AND idx=0', (_ref(user),)).fetchone()
            if total:
                _row(c, user, 0, int(total[0]), json.dumps(meta, ensure_ascii=False).encode('utf-8'), now)
                c.execute('UPDATE bm_upload_parts SET created_at=? WHERE ref=?', (now, _ref(user)))
    _keep_local(root, user, meta)


def clear(root, user):
    if ht.uploads_active():
        with ht._db() as c:
            c.execute(ht.PARTS_TABLE)
            c.execute('DELETE FROM bm_upload_parts WHERE ref=?', (_ref(user),))
    shutil.rmtree(_folder(root, user), ignore_errors=True)
    for old in ('pending.xlsx', 'pending.json'):                                      # the one place everybody shared before
        try:
            os.remove(root / '.land_import_staging' / old)
        except OSError:
            pass
