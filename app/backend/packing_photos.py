"""1C77 · Photos of a saved packing list — of single packages, and of the containers / lorries it went in.

A packing list has many packages; a photo shows what a crate really holds, how it was packed, and what the inside of a
container looks like once it is loaded. Photos can be added later, moved to another package or container, renamed,
re-ordered and removed — a list can still be re-packed.

One small JSON record per saved packing list (bm_packing_photo_sets): the containers / lorries named for it (albums)
and the photos, each pointed at what it shows:
    target  'list'           the shipment as a whole
            'pkg:<package>'  one package (its package number on the list, e.g. C-12)
            'box:<album id>' a container or a lorry named for this list
The picture itself goes to the storage bucket (R2) like the delivery photos, with a small preview — never into
Supabase; Supabase keeps only this record. The same picture twice on the same thing is kept once.
"""
import datetime
import hashlib
import io
import json
import os
import re
import threading
import uuid
from pathlib import Path

import audit_actor
import db_backend as db

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
TABLE = ('CREATE TABLE IF NOT EXISTS bm_packing_photo_sets (list_id TEXT PRIMARY KEY, payload TEXT NOT NULL, '
         'updated_at TEXT NOT NULL, updated_by TEXT NOT NULL DEFAULT \'\')')
MAX_FILE = 8 * 1024 * 1024
MAX_PHOTOS = 400          # a whole boiler: a few photos of each of a hundred crates, and the containers
MAX_ALBUMS = 40
ALBUM_KINDS = ('Container', 'Lorry', 'Other')
TYPES = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp'}
UUID = re.compile(r'[a-fA-F0-9-]{36}')
_ready = set()
_lock = threading.Lock()


class PhotoError(ValueError):
    pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def _clean(v, n=200):
    return ' '.join(str(v or '').split())[:n]


def _conn():
    c = db.connect(DB, timeout=15)
    with _lock:
        key = str(DB)
        if key not in _ready:
            c.execute(TABLE)
            c.execute('CREATE TABLE IF NOT EXISTS bm_private_evidence_blobs (sha256 TEXT PRIMARY KEY, data BYTEA NOT NULL, '
                      'size_bytes BIGINT NOT NULL, created_at TEXT NOT NULL)')
            c.commit()
            _ready.add(key)
    return c


def _who(actor):
    a = actor or {}
    return _clean(a.get('display_name') or a.get('username') or a.get('email') or 'Someone', 80)


def _list_id(list_id):
    s = str(list_id or '')
    if not UUID.fullmatch(s):
        raise PhotoError('Unknown packing list')
    return s.lower()


def _empty():
    return {'albums': [], 'photos': []}


def _read(c, lid):
    r = c.execute('SELECT payload, updated_at FROM bm_packing_photo_sets WHERE list_id=?', (lid,)).fetchone()
    if not r:
        return _empty(), ''
    try:
        d = json.loads(r[0] or '{}')
    except ValueError:
        d = {}
    d.setdefault('albums', [])
    d.setdefault('photos', [])
    return d, r[1] or ''


def _write(c, lid, d, who, old_stamp):
    now = _now()
    text = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    if old_stamp:
        n = c.execute('UPDATE bm_packing_photo_sets SET payload=?, updated_at=?, updated_by=? WHERE list_id=? AND updated_at=?',
                      (text, now, who, lid, old_stamp)).rowcount
        if n != 1:
            raise PhotoError('Someone changed these photos at the same moment — open the list again')
    else:
        c.execute('INSERT INTO bm_packing_photo_sets(list_id, payload, updated_at, updated_by) VALUES(?,?,?,?)', (lid, text, now, who))
    return now


def _saved_list(lid):
    """The saved packing list (its packages) — photos belong to a list that is in the library."""
    import packing_history
    for h in packing_history.list_saved(with_packages=True):
        if str(h.get('id') or '').lower() == lid:
            return h
    raise KeyError('Packing list not found — save it to the library first')


def pkg_key(p, i):
    """A package's key on its list: its package number (C-12), or its place on the list (#5) when it has none."""
    return _clean(p.get('id'), 60) or '#%d' % (i + 1)


def _pkg_ids(rec):
    out = []
    for i, p in enumerate(rec.get('packages') or []):
        k = pkg_key(p, i)
        if k not in out:
            out.append(k)
    return out


def _target(v, d, pkgs=None):
    t = _clean(v, 80)
    if t == 'list':
        return t
    if t.startswith('box:'):
        if not any(a['id'] == t[4:] for a in d.get('albums') or []):
            raise PhotoError('That container / lorry is not on this list any more')
        return t
    if t.startswith('pkg:') and len(t) > 4:
        if pkgs is not None and t[4:] not in pkgs:
            raise PhotoError('Package %s is not on this packing list' % t[4:])
        return t
    raise PhotoError('Say what the photo shows: the shipment, a package, or a container / lorry')


def _public(d, stamp, lid):
    photos = sorted(d.get('photos') or [], key=lambda p: (p.get('target') or '', p.get('sort') or 0, p.get('at') or ''))
    out = []
    for p in photos:
        x = {k: p.get(k) for k in ('id', 'target', 'type', 'size', 'w', 'h', 'name', 'caption', 'at', 'by', 'sort', 'editedAt', 'editedBy')}
        x['url'] = os.environ.get('BM_BASE_PATH', '') + '/api/quotation-packing-photos/%s/%s' % (lid, p['id'])
        x['thumbUrl'] = x['url'] + '?thumb=1'
        out.append(x)
    return {'listId': lid, 'albums': d.get('albums') or [], 'photos': out, 'stamp': stamp}


def get(list_id):
    lid = _list_id(list_id)
    with _conn() as c:
        d, stamp = _read(c, lid)
    return _public(d, stamp, lid)


def counts():
    """How many photos each saved list has (the Shipments list shows it)."""
    with _conn() as c:
        rows = c.execute('SELECT list_id, payload FROM bm_packing_photo_sets').fetchall()
    out = {}
    for lid, text in rows:
        try:
            n = len(json.loads(text or '{}').get('photos') or [])
        except ValueError:
            n = 0
        if n:
            out[lid] = n
    return out


def _sniff(blob):
    head = bytes(blob[:12])
    if head.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'image/webp'
    return ''


def _thumb(blob):
    try:
        from PIL import Image, ImageOps
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(blob))).convert('RGB')
        w, h = img.size
        img.thumbnail((480, 480))
        out = io.BytesIO()
        img.save(out, format='JPEG', quality=74, optimize=True)
        return out.getvalue(), (w, h)
    except Exception:  # noqa: BLE001
        return None, (None, None)


def _store(c, blob):
    import cloud_store
    digest = hashlib.sha256(blob).hexdigest()
    cloud_store.save_blob(c, digest, blob)
    return digest


def _change(lid, actor, fn, what):
    who = _who(actor)
    with _conn() as c:
        d, stamp = _read(c, lid)
        res = fn(d, _now(), who)
        new = _write(c, lid, d, who, stamp)
        try:
            audit_actor.log_event(c, 'packing_photo', lid, what.upper().replace(' ', '_')[:40], actor, detail={'what': what})
        except Exception:  # noqa: BLE001 — the audit line never stops the change
            pass
        c.commit()
    return _public(d, new, lid), res


def add_photo(list_id, blob, target, filename, caption, actor):
    lid = _list_id(list_id)
    if isinstance(blob, (bytes, bytearray)) and len(blob) > MAX_FILE:
        raise PhotoError('A photo must be under 8 MB')
    blob = bytes(blob) if isinstance(blob, (bytes, bytearray)) else b''
    kind = _sniff(blob)
    if not kind or len(blob) < 200:                        # 1D21: a text file or a broken photo is not "too big"
        raise PhotoError('This file is not a photo. Send a photo (JPG, PNG or WebP)')
    pkgs = _pkg_ids(_saved_list(lid))
    thumb, (w, h) = _thumb(blob)
    with _conn() as c:
        digest = _store(c, blob)
        tdigest = _store(c, thumb) if thumb else ''
        c.commit()

    def go(d, now, who):
        t = _target(target, d, pkgs)
        photos = d['photos']
        same = next((p for p in photos if p.get('sha') == digest and p.get('target') == t), None)
        if same:
            return same
        if len(photos) >= MAX_PHOTOS:
            raise PhotoError('A packing list keeps at most %d photos' % MAX_PHOTOS)
        last = max([p.get('sort') or 0 for p in photos if p.get('target') == t] or [0])
        p = {'id': uuid.uuid4().hex[:12], 'target': t, 'sha': digest, 'thumb': tdigest, 'type': kind, 'size': len(blob), 'w': w, 'h': h,
             'name': re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', _clean(filename, 100)), 'caption': _clean(caption, 200),
             'at': now, 'by': who, 'sort': last + 1}
        photos.append(p)
        return p
    pub, photo = _change(lid, actor, go, 'Photo added')
    return {'set': pub, 'photo': {k: photo.get(k) for k in ('id', 'target')}}


def edit_photo(list_id, photo_id, fields, actor):
    """Rename (caption), move it to another package / container, or move it left / right among its neighbours."""
    lid = _list_id(list_id)
    fields = fields if isinstance(fields, dict) else {}
    pkgs = _pkg_ids(_saved_list(lid)) if 'target' in fields else None

    def go(d, now, who):
        p = next((x for x in d['photos'] if x.get('id') == photo_id), None)
        if not p:
            raise KeyError('Photo not found')
        if 'caption' in fields:
            p['caption'] = _clean(fields.get('caption'), 200)
        if 'target' in fields:
            t = _target(fields.get('target'), d, pkgs)
            if t != p.get('target'):
                p['target'] = t
                p['sort'] = max([x.get('sort') or 0 for x in d['photos'] if x.get('target') == t and x is not p] or [0]) + 1
        if fields.get('move') in ('left', 'right', 'first'):
            same = sorted([x for x in d['photos'] if x.get('target') == p.get('target')], key=lambda x: (x.get('sort') or 0, x.get('at') or ''))
            i = same.index(p)
            if fields['move'] == 'first':
                same.insert(0, same.pop(i))
            else:
                j = i - 1 if fields['move'] == 'left' else i + 1
                if 0 <= j < len(same):
                    same[i], same[j] = same[j], same[i]
            for k, x in enumerate(same):
                x['sort'] = k + 1
        p['editedAt'], p['editedBy'] = now, who
        return p
    pub, _ = _change(lid, actor, go, 'Photo changed')
    return pub


def remove_photo(list_id, photo_id, actor):
    lid = _list_id(list_id)

    def go(d, now, who):
        p = next((x for x in d['photos'] if x.get('id') == photo_id), None)
        if not p:
            raise KeyError('Photo not found')
        d['photos'] = [x for x in d['photos'] if x.get('id') != photo_id]
        d['removed'] = ((d.get('removed') or []) + [dict(p, removedAt=now, removedBy=who)])[-60:]
        return p
    pub, _ = _change(lid, actor, go, 'Photo removed')
    return pub


def save_albums(list_id, albums, actor):
    """The containers / lorries of this list: [{id?, name, kind, note}] — a new one gets an id; one taken off the list
    keeps no photos (they move to the shipment as a whole, nothing is lost)."""
    lid = _list_id(list_id)
    if not isinstance(albums, list) or len(albums) > MAX_ALBUMS:
        raise PhotoError('At most %d containers / lorries' % MAX_ALBUMS)
    clean, seen = [], set()
    for a in albums:
        if not isinstance(a, dict):
            raise PhotoError('Invalid container')
        name = _clean(a.get('name'), 60)
        if not name:
            raise PhotoError('Give each container / lorry a name (e.g. "Container 1 — 40HC" or "Lorry WXY 1234")')
        if name.lower() in seen:
            raise PhotoError('Two containers are called "%s"' % name)
        seen.add(name.lower())
        aid = str(a.get('id') or '')
        if not re.fullmatch(r'[a-f0-9]{10}', aid):
            aid = uuid.uuid4().hex[:10]
        kind = a.get('kind') if a.get('kind') in ALBUM_KINDS else 'Container'
        clean.append({'id': aid, 'name': name, 'kind': kind, 'note': _clean(a.get('note'), 200)})

    def go(d, now, who):
        keep = {a['id'] for a in clean}
        for p in d['photos']:
            if str(p.get('target') or '').startswith('box:') and p['target'][4:] not in keep:
                p['target'] = 'list'
        d['albums'] = clean
        return None
    pub, _ = _change(lid, actor, go, 'Containers changed')
    return pub


def photo_bytes(list_id, photo_id, thumb=False):
    lid = _list_id(list_id)
    with _conn() as c:
        d, _ = _read(c, lid)
        p = next((x for x in d['photos'] if x.get('id') == photo_id), None)
        if not p:
            raise KeyError('Photo not found')
        sha = p.get('thumb') if thumb and p.get('thumb') else p.get('sha')
        import cloud_store
        blob = cloud_store.load_blob(c, sha)
    if blob is None:
        raise KeyError('The photo could not be found in the storage')
    kind = 'image/jpeg' if (thumb and p.get('thumb')) else p.get('type')
    return p, kind, blob


def drop(list_id):
    """The packing list was deleted: its photo record goes too (the pictures in the bucket are shared by hash)."""
    try:
        lid = _list_id(list_id)
    except PhotoError:
        return
    with _conn() as c:
        c.execute('DELETE FROM bm_packing_photo_sets WHERE list_id=?', (lid,))
        c.commit()
