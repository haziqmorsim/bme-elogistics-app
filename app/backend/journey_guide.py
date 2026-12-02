"""V164A: Journey stage guide overrides.

Default, researched guide content ships in journey_guide_data.js (static, works offline).
Managers, the COO and admins (with Journey "edit" access) can override a stage's guide in the app; the
override is stored here, per stage code, and applies to every user. Resetting deletes the
override so the shipped default shows again. Nothing here touches fee records.
"""
import json, re, threading
from datetime import datetime, timezone
from pathlib import Path
import db_backend as db
import audit_actor

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
SCENES = ('factory', 'truck', 'warehouse', 'port', 'ship', 'customs', 'site', 'plane', 'train', 'generic')
LIST_KEYS = ('activities', 'documents', 'parties', 'watch')
TEXT_KEYS = {'tagline': 200, 'summary': 1200, 'duration': 160}
MAX_ITEMS = 24
MAX_ITEM = 500
MAX_SOURCES = 16
EDIT_ROLES = ('admin', 'manager', 'coo')   # plus Journey edit access (checked by the server gate)
_CODE = re.compile(r'^\d{2}$')
_ready = False
_lock = threading.Lock()


class GuideError(ValueError):
    pass


def _connect():
    global _ready
    cx = db.connect(DB, timeout=15)
    if not _ready:
        with _lock:
            if not _ready:
                cx.execute('CREATE TABLE IF NOT EXISTS bm_journey_guide (code TEXT PRIMARY KEY, payload TEXT NOT NULL, '
                           'updated_at TEXT NOT NULL, updated_by TEXT NOT NULL)')
                cx.commit()
                _ready = True
    return cx


def _text(value, limit):
    s = ' '.join(str(value or '').split())
    return s[:limit]


def clean(payload):
    """Validate an override. Unknown keys are dropped; lengths are capped."""
    if not isinstance(payload, dict):
        raise GuideError('Guide must be an object')
    out = {}
    scene = str(payload.get('scene') or '').strip().lower()
    if scene:
        if scene not in SCENES:
            raise GuideError('Unknown scene type')
        out['scene'] = scene
    for key, limit in TEXT_KEYS.items():
        if key in payload:
            out[key] = _text(payload.get(key), limit)
    for key in LIST_KEYS:
        if key in payload:
            items = payload.get(key)
            if not isinstance(items, list):
                raise GuideError(key + ' must be a list')
            out[key] = [t for t in (_text(x, MAX_ITEM) for x in items[:MAX_ITEMS]) if t]
    if 'sources' in payload:
        src = payload.get('sources')
        if not isinstance(src, list):
            raise GuideError('sources must be a list')
        cleaned = []
        for item in src[:MAX_SOURCES]:
            if not isinstance(item, dict):
                continue
            url = _text(item.get('u'), 600)
            title = _text(item.get('t'), 200) or url
            if url and not re.match(r'^https?://', url, re.I):
                raise GuideError('Source links must start with http:// or https://')
            if url or title:
                cleaned.append({'t': title, 'u': url})
        out['sources'] = cleaned
    if not out:
        raise GuideError('Nothing to save')
    return out


def list_overrides():
    with _connect() as cx:
        rows = cx.execute('SELECT code,payload,updated_at,updated_by FROM bm_journey_guide ORDER BY code').fetchall()
    out = {}
    for code, payload, at, by in rows:
        try:
            data = json.loads(payload)
        except (TypeError, ValueError):
            continue
        data['updatedAt'] = at
        data['updatedBy'] = by
        out[code] = data
    return out


def save(code, payload, actor=None):
    if not _CODE.match(str(code or '')):
        raise GuideError('Stage code must be two digits')
    data = clean(payload)
    at = datetime.now(timezone.utc).isoformat()
    who = audit_actor.actor_name(actor)
    with _connect() as cx:
        cx.execute('INSERT INTO bm_journey_guide(code,payload,updated_at,updated_by) VALUES(?,?,?,?) '
                   'ON CONFLICT(code) DO UPDATE SET payload=excluded.payload,updated_at=excluded.updated_at,updated_by=excluded.updated_by',
                   (code, json.dumps(data, ensure_ascii=False), at, who))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'journey-guide', code, 'update', actor, after=data)
        cx.commit()
    data['updatedAt'] = at
    data['updatedBy'] = who
    return data


def reset(code, actor=None):
    if not _CODE.match(str(code or '')):
        raise GuideError('Stage code must be two digits')
    with _connect() as cx:
        cx.execute('DELETE FROM bm_journey_guide WHERE code=?', (code,))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'journey-guide', code, 'reset', actor)
        cx.commit()
    return {'code': code, 'reset': True}
