"""V164A: learned fee wording for the quotation "Map supplier quote" aligner.

Every supplier words the same charge differently ("Doc fee", "B/L charges", "Telex release"…).
When a reviewer confirms that a supplier's wording belongs to one of the quotation's fee rows,
the pair (supplier wording -> row wording) is remembered here so the next quote that uses the
same wording is matched automatically. Only wording is stored — never prices, never documents.
"""
import re, threading
from datetime import datetime, timezone
from pathlib import Path
import db_backend as db
import audit_actor

DB = Path(__file__).resolve().parent.parent / 'postgresql_connection'
MAX_PAIRS = 200
MAX_ROWS = 4000
_ready = False
_lock = threading.Lock()


class AliasError(ValueError):
    pass


def norm(text):
    """Same normalisation as BMQuoteAligner.norm in quote_aligner.js."""
    s = str(text or '').lower()
    s = re.sub(r"['’`]", '', s)
    s = re.sub(r'[^\w/]+|_', ' ', s)
    return ' '.join(s.split())[:200]


def _connect():
    global _ready
    cx = db.connect(DB, timeout=15)
    if not _ready:
        with _lock:
            if not _ready:
                cx.execute('CREATE TABLE IF NOT EXISTS bm_quote_fee_alias (phrase TEXT NOT NULL, target TEXT NOT NULL, '
                           'label TEXT NOT NULL, supplier TEXT NOT NULL DEFAULT \'\', uses INTEGER NOT NULL DEFAULT 1, '
                           'updated_at TEXT NOT NULL, updated_by TEXT NOT NULL, PRIMARY KEY (phrase, target))')
                cx.commit()
                _ready = True
    return cx


def list_aliases(limit=MAX_ROWS):
    with _connect() as cx:
        rows = cx.execute('SELECT phrase,target,label,supplier,uses FROM bm_quote_fee_alias '
                          'ORDER BY uses DESC, updated_at DESC LIMIT ?', (int(limit),)).fetchall()
    return [{'phrase': p, 'target': t, 'label': l, 'supplier': s, 'uses': u} for p, t, l, s, u in rows]


def _clean_pairs(pairs):
    if not isinstance(pairs, list):
        raise AliasError('pairs must be a list')
    if len(pairs) > MAX_PAIRS:
        raise AliasError('Too many pairs (max %d)' % MAX_PAIRS)
    out, seen = [], set()
    for item in pairs:
        if not isinstance(item, dict):
            continue
        phrase, target = norm(item.get('phrase')), norm(item.get('target'))
        label = ' '.join(str(item.get('label') or item.get('target') or '').split())[:300]
        supplier = ' '.join(str(item.get('supplier') or '').split())[:160]
        if len(phrase) < 2 or len(target) < 2 or phrase == target or (phrase, target) in seen:
            continue
        seen.add((phrase, target))
        out.append((phrase, target, label or target, supplier))
    return out


def learn(pairs, actor=None):
    clean = _clean_pairs(pairs)
    if not clean:
        return {'learned': 0}
    at = datetime.now(timezone.utc).isoformat()
    who = audit_actor.actor_name(actor)
    with _connect() as cx:
        for phrase, target, label, supplier in clean:
            cx.execute('INSERT INTO bm_quote_fee_alias(phrase,target,label,supplier,uses,updated_at,updated_by) VALUES(?,?,?,?,1,?,?) '
                       'ON CONFLICT(phrase,target) DO UPDATE SET uses=bm_quote_fee_alias.uses+1,label=excluded.label,'
                       'supplier=excluded.supplier,updated_at=excluded.updated_at,updated_by=excluded.updated_by',
                       (phrase, target, label, supplier, at, who))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'quote-fee-alias', '', 'learn', actor,
                                  after={'pairs': [{'phrase': p, 'target': t} for p, t, _l, _s in clean[:50]]})
        cx.commit()
    return {'learned': len(clean)}


def forget(phrase, target, actor=None):
    p, t = norm(phrase), norm(target)
    if not p or not t:
        raise AliasError('phrase and target are required')
    with _connect() as cx:
        cx.execute('DELETE FROM bm_quote_fee_alias WHERE phrase=? AND target=?', (p, t))
        if (actor or {}).get('id'):
            audit_actor.log_event(cx, 'quote-fee-alias', '', 'forget', actor, before={'phrase': p, 'target': t})
        cx.commit()
    return {'forgotten': True}
