"""1C58 · Fee name mapping: the names on invoices and quotations, and the standard fee each one is — automatic.

1. fee_map.py knows the usual names of every fee, with their misspellings ("Bill of lading", "B/L fee", "BL",
   "Billing of landing" … are all the B/L fee).
2. A name it does not know is classified by Claude (the quick model) once, in batches, and remembered here
   (bm_fee_aliases, added_by "Auto (AI)") — nobody has to sort fee names by hand.
3. Without Claude, a name nothing recognises is "Other / service charges".
A person may still change a mapping (Master List → Fee Name Mapping); that wins over 1 and 2. Every mapping is used
wherever fee_map is: the service codes of scanned fees, the price history, invoice-against-quotation checks.
"""
import datetime
import re
import threading
import time

import db_backend as db
import fee_map

TABLE = ('CREATE TABLE IF NOT EXISTS bm_fee_aliases (alias TEXT PRIMARY KEY, fee_type TEXT NOT NULL, '
         'added_by TEXT, updated_at TEXT NOT NULL)')
REFRESH = 300            # seconds between checks for mappings made on another server
_STATE = {'at': 0.0, 'sig': None, 'table': False}
_LOCK = threading.Lock()


def _conn():
    from pathlib import Path
    return db.connect(str(Path(__file__).resolve().parent.parent / 'postgresql_connection'), timeout=15)


def _table(c):
    if not _STATE['table']:
        c.execute(TABLE)
        c.commit()
        _STATE['table'] = True


def ensure_loaded(force=False):
    """The mappings in fee_map (one tiny query at most every 5 minutes; the list only when it changed)."""
    now = time.time()
    if not force and now - _STATE['at'] < REFRESH:
        return
    with _LOCK:
        if not force and now - _STATE['at'] < REFRESH:
            return
        _STATE['at'] = now
        try:
            with _conn() as c:
                _table(c)
                row = c.execute('SELECT COUNT(*), MAX(updated_at) FROM bm_fee_aliases').fetchone()
                sig = (int(row[0] or 0), str(row[1] or '')) if row else (0, '')
                if sig == _STATE['sig'] and not force:
                    return
                rows = c.execute('SELECT alias, fee_type FROM bm_fee_aliases').fetchall() if sig[0] else []
            fee_map.set_custom([(r[0], r[1]) for r in rows])
            _STATE['sig'] = sig
        except Exception:  # noqa: BLE001 — the built-in names still work
            pass


def listing():
    ensure_loaded()
    try:
        with _conn() as c:
            _table(c)
            rows = c.execute('SELECT alias, fee_type, added_by, updated_at FROM bm_fee_aliases ORDER BY alias').fetchall()
    except Exception:  # noqa: BLE001
        rows = []
    return [{'alias': r[0], 'type': r[1], 'label': fee_map.LABEL.get(r[1], r[1]), 'by': r[2] or '', 'at': r[3]} for r in rows]


def save(alias, fee_type, user=''):
    alias = ' '.join(str(alias or '').split())[:160]
    if len(alias) < 2:
        raise ValueError('Type the fee name as it appears on the invoice')
    if fee_type not in fee_map.LABEL:
        raise ValueError('Choose a standard fee')
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with _conn() as c:
        _table(c)
        c.execute('INSERT INTO bm_fee_aliases(alias, fee_type, added_by, updated_at) VALUES(?,?,?,?) '
                  'ON CONFLICT(alias) DO UPDATE SET fee_type=excluded.fee_type, added_by=excluded.added_by, '
                  'updated_at=excluded.updated_at', (alias.upper(), fee_type, str(user or '')[:120], now))
        c.commit()
    ensure_loaded(force=True)
    return {'alias': alias.upper(), 'type': fee_type, 'label': fee_map.LABEL[fee_type]}


def delete(alias):
    with _conn() as c:
        _table(c)
        c.execute('DELETE FROM bm_fee_aliases WHERE alias=?', (' '.join(str(alias or '').split()).upper(),))
        c.commit()
    ensure_loaded(force=True)


def types():
    """Every standard fee: key, name, and the service codes it gets (export side, import side)."""
    try:
        import service_classifier as sc
        codes = sc.TYPE_CODE
    except Exception:  # noqa: BLE001
        codes = {}
    return [{'type': k, 'label': label, 'codes': list(codes.get(k, ()))} for k, label, _ in fee_map.TYPES]


AUTO = 'Auto (AI)'
_PROMPT = """You sort logistics fee names (from Malaysian freight-forwarder, haulage and shipping invoices and quotations)
into standard fee types. Fee names may be misspelled, abbreviated, or include places, containers, trucks and document
numbers. Answer with JSON only: an object whose keys are the fee names exactly as given and whose values are one type
key from this list (use OTHER only when none fits):
%s

Fee names:
%s"""


def _ai_types(names):
    """{name: type} from Claude (the quick model) for names the rules do not know; {} when Claude is not available."""
    try:
        import ai_agent
        if not ai_agent.configured() or ai_agent.provider() != 'claude':
            return {}
        import ai_page_reader
        model = ai_page_reader.model(1)
    except Exception:  # noqa: BLE001
        return {}
    keys = '\n'.join('%s = %s' % (k, label) for k, label, _ in fee_map.TYPES)
    out = {}
    import json
    import re
    for i in range(0, len(names), 80):
        part = names[i:i + 80]
        body = {'model': model, 'max_tokens': 4000, 'messages': [
            {'role': 'user', 'content': _PROMPT % (keys, json.dumps(part, ensure_ascii=False, indent=0))}]}
        try:
            res = ai_agent._post(body, 45)
        except Exception:  # noqa: BLE001 — busy / no key: tried again on a later visit
            break
        text = ''.join(b.get('text') or '' for b in res.get('content') or [] if b.get('type') == 'text')
        m = re.search(r'\{.*\}', text, re.S)
        try:
            got = json.loads(m.group(0)) if m else {}
        except ValueError:
            got = {}
        if not got:
            continue
        for name in part:            # an answer that is not a known type: Other (kept, so it is not asked again)
            t = str(got.get(name) or '').strip().upper()
            out[name] = t if t in fee_map.LABEL else 'OTHER'
    return out


def auto_classify(names, limit=400):
    """Names nothing recognises yet are classified by Claude and remembered (at most `limit` per call)."""
    ensure_loaded()
    unknown = [n for n in dict.fromkeys(names) if n and len(n) >= 2 and not fee_map.classify(n).types][:limit]
    if not unknown:
        return 0
    got = _ai_types(unknown)
    if not got:
        return 0
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        with _conn() as c:
            _table(c)
            for name, t in got.items():
                c.execute('INSERT INTO bm_fee_aliases(alias, fee_type, added_by, updated_at) VALUES(?,?,?,?) '
                          'ON CONFLICT(alias) DO NOTHING', (' '.join(name.split()).upper()[:160], t, AUTO, now))
            c.commit()
    except Exception:  # noqa: BLE001
        return 0
    ensure_loaded(force=True)
    return len(got)


def mapping(names):
    """{name: {'type', 'label', 'how'}} — 'custom' (changed by a person), 'ai' (classified by Claude), 'rule' (the
    built-in names) or 'other' (nothing recognised it and Claude was not available: Other / service charges)."""
    ensure_loaded()
    out = {}
    by = {}
    try:
        by = {a['alias']: a['by'] for a in listing()}
    except Exception:  # noqa: BLE001
        pass
    import fee_names
    custom = list(fee_map._CUSTOM)
    for name in names:
        f = fee_map.classify(name)
        s = fee_names.standard(name)
        hit = next((rx for rx, _ in custom if rx.search(s)), None)
        if hit is not None:
            alias = next((a for a in by if re.fullmatch(hit.pattern, fee_names.standard(a).strip())), '')
            how = 'ai' if by.get(alias) == AUTO else 'custom'
        else:
            how = 'rule' if f.types else 'other'
        t = f.primary or 'OTHER'
        out[name] = {'type': t, 'label': fee_map.LABEL.get(t, ''), 'how': how}
    return out
