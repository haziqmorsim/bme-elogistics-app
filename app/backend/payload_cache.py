"""1C30 — read many JSON payload rows without downloading the unchanged ones again (Supabase egress).

Lists such as the AI Verification overview (refreshed every two minutes in every open tab) read every review's full
payload each time — often several MB per call, which used up the free plan's 5 GB a month. Here only the row keys
(id, updated_at, payload length) are read; a payload is downloaded only when it is new or changed, and kept in this
server process. Each write in the app changes updated_at (or the payload's length), so a changed row is always read again.
"""
import threading

_CACHE = {}          # (table, id) -> (updated_at, length, payload text)
_LOCK = threading.Lock()
_TABLES = {'bm_invoice_verifications', 'quotation_documents'}


def payloads(conn, table, where='', params=(), order='', limit=None):
    """Payload texts of the matching rows, in order — like 'SELECT payload FROM table WHERE … ORDER BY … LIMIT …'."""
    if table not in _TABLES:
        raise ValueError('table')
    sql = 'SELECT id,updated_at,LENGTH(payload) FROM %s' % table + (' WHERE ' + where if where else '') + \
          (' ORDER BY ' + order if order else '') + (' LIMIT %d' % int(limit) if limit else '')
    keys = conn.execute(sql, tuple(params)).fetchall()
    need = []
    with _LOCK:
        for rid, upd, ln in keys:
            hit = _CACHE.get((table, rid))
            if not hit or hit[0] != upd or hit[1] != ln:
                need.append(rid)
    for i in range(0, len(need), 100):
        part = need[i:i + 100]
        rows = conn.execute('SELECT id,updated_at,LENGTH(payload),payload FROM %s WHERE id IN (%s)'
                            % (table, ','.join('?' * len(part))), tuple(part)).fetchall()
        with _LOCK:
            for rid, upd, ln, text in rows:
                _CACHE[(table, rid)] = (upd, ln, text)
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
    return out
