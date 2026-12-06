"""1C30 — read many JSON payload rows without downloading the unchanged ones again (Supabase egress).

Lists such as the AI Verification overview (refreshed every two minutes in every open tab) read every review's full
payload each time — often several MB per call, which used up the free plan's 5 GB a month. Here only the row keys
(id, updated_at, payload length) are read; a payload is downloaded only when it is new or changed, and kept in this
server process. Each write in the app changes updated_at (or the payload's length), so a changed row is always read again.
"""
import threading

_CACHE = {}          # (table, id) -> (updated_at, length, payload text)
_LISTS = {}          # (table, where, params, order, limit) -> (fingerprint, payload texts)  — 1C54
_LOCK = threading.Lock()
_TABLES = {'bm_invoice_verifications', 'quotation_documents'}


def _fingerprint(conn, table, where, params):
    """1C54: one short text that changes whenever a matching row is added, changed or removed (md5 of every row's id,
    updated_at and payload length, worked out by the database) — about 40 bytes instead of every row's keys."""
    try:
        import snapshots
        # only the app's own PostgreSQL connection (Supabase); any other connection keeps the plain path
        if not snapshots.enabled() or type(conn).__name__ != '_PGConnection':
            return None
        row = conn.execute("SELECT md5(coalesce(string_agg(id || '@' || updated_at || '#' || LENGTH(payload), ',' ORDER BY id), '')) || ':' || COUNT(*) FROM %s"
                           % table + (' WHERE ' + where if where else ''), tuple(params)).fetchone()
    except Exception:   # noqa: BLE001 — the plain path still works
        return None
    return str(row[0]) if row and row[0] else None


def payloads(conn, table, where='', params=(), order='', limit=None):
    """Payload texts of the matching rows, in order — like 'SELECT payload FROM table WHERE … ORDER BY … LIMIT …'.
    1C54: when nothing in those rows changed since this server last read them, not even their keys are read again
    (the lists, the waiting-for-you badge and the overview call this every few minutes in every open tab)."""
    if table not in _TABLES:
        raise ValueError('table')
    key = (table, where, tuple(params), order, limit)
    stamp = _fingerprint(conn, table, where, params)
    if stamp:
        with _LOCK:
            hit = _LISTS.get(key)
            if hit and hit[0] == stamp:
                return list(hit[1])
    out = _payloads(conn, table, where, params, order, limit)
    if stamp:
        with _LOCK:
            _LISTS[key] = (stamp, list(out))
            if len(_LISTS) > 400:      # one entry per list shape — a review's own list (quote_id=…) adds one each
                for k in list(_LISTS)[:100]:
                    _LISTS.pop(k, None)
    return out


def _payloads(conn, table, where='', params=(), order='', limit=None):
    sql = 'SELECT id,updated_at,LENGTH(payload) FROM %s' % table + (' WHERE ' + where if where else '') + \
          (' ORDER BY ' + order if order else '') + (' LIMIT %d' % int(limit) if limit else '')
    keys = conn.execute(sql, tuple(params)).fetchall()
    need = []
    with _LOCK:
        for rid, upd, ln in keys:
            hit = _CACHE.get((table, rid))
            if not hit or hit[0] != upd or hit[1] != ln:
                need.append(rid)
    # 1C33: a new server process (the cloud host starts them all the time) first takes the compressed copy of all
    # payloads kept in bm_snapshots — about 1/8 of the download — and uses every row whose id, updated_at and length
    # still match; only the rest is read from the table.
    fetched = 0
    if len(need) >= 3:
        import snapshots
        loose = snapshots.load_loose(conn, 'payloads:' + table) or {}
        if loose:
            with _LOCK:
                for rid, upd, ln in keys:
                    got = loose.get(str(rid))
                    if got and str(got[0]) == str(upd) and got[1] == ln and _CACHE.get((table, rid), (None, None))[:2] != (upd, ln):
                        _CACHE[(table, rid)] = (upd, ln, got[2])
                need = [rid for rid, upd, ln in keys if _CACHE.get((table, rid), (None, None))[:2] != (upd, ln)]
    for i in range(0, len(need), 100):
        part = need[i:i + 100]
        rows = conn.execute('SELECT id,updated_at,LENGTH(payload),payload FROM %s WHERE id IN (%s)'
                            % (table, ','.join('?' * len(part))), tuple(part)).fetchall()
        with _LOCK:
            for rid, upd, ln, text in rows:
                _CACHE[(table, rid)] = (upd, ln, text)
                fetched += len(text or '')
    out = []
    with _LOCK:
        for rid, upd, ln in keys:
            hit = _CACHE.get((table, rid))
            if hit:
                out.append(hit[2])
        live = {(table, k[0]) for k in keys}
        if not where and not limit:          # a full list: forget rows that were deleted
            for k in [k for k in _CACHE if k[0] == table and k not in live]:
                del _CACHE[k]
        copy = {str(k[1]): [str(v[0]), v[1], v[2]] for k, v in _CACHE.items() if k[0] == table} if fetched > 20000 else None
    if copy:
        import snapshots
        snapshots.save_loose('payloads:' + table, copy)
    return out
