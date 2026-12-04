"""1C42 · What the cloud host bills, per page: server CPU time, OCR time and time in flight, counted per hour.

Vercel bills the container by Active CPU (CPU time while code runs), Provisioned Memory (memory × time while a request
is in flight) and invocations (one per request). Here every request adds, under its page / API path:
  · calls, CPU ms of the request's own thread, CPU ms of programs it started (OCR — Tesseract), wall ms in flight,
  · bytes sent back.
The counts are kept in memory and added to the table bm_cpu_stats every two minutes (a few small writes) and when the
host stops the server (SIGTERM). Administrators see them, next to the Supabase traffic, under Users → Server usage.
Never stores who asked or what was asked — only the path (ids replaced by :id).
"""
import os
import re
import threading
import time

try:   # not on Windows — the PC version simply counts no OCR child time
    import resource
except ImportError:   # pragma: no cover
    resource = None

_STATS = {}
_LOCK = threading.Lock()
_STATE = {'thread': None, 'off': os.environ.get('BM_USAGE_METER', '1') == '0'}
_ID = re.compile(r'/(?:[0-9a-fA-F-]{8,}|[A-Za-z0-9_-]{24,}|\d+)(?=/|$)')
TABLE = ('CREATE TABLE IF NOT EXISTS bm_cpu_stats (hour TEXT NOT NULL, label TEXT NOT NULL, host TEXT NOT NULL DEFAULT \'\', '
         'calls BIGINT NOT NULL DEFAULT 0, cpu_ms BIGINT NOT NULL DEFAULT 0, child_ms BIGINT NOT NULL DEFAULT 0, '
         'wall_ms BIGINT NOT NULL DEFAULT 0, bytes BIGINT NOT NULL DEFAULT 0, PRIMARY KEY (hour, label, host))')


def _children():
    if resource is None:
        return 0.0
    try:
        r = resource.getrusage(resource.RUSAGE_CHILDREN)
        return r.ru_utime + r.ru_stime
    except Exception:   # noqa: BLE001
        return 0.0


def label_for(method, path):
    """The page / API a request belongs to. Scripts, styles and pictures are one line together."""
    p = str(path or '').split('?', 1)[0]
    if p.startswith('/api/'):
        return (str(method or '') + ' ' + _ID.sub('/:id', p))[:90]
    low = p.lower()
    if low in ('/', '/index.html', '/login.html', '/admin.html', '/profile.html', '/quotation_workbench.html',
               '/invoice_verification.html', '/supplier_form.html', '/excel_unified_records.js', '/sw.js'):
        return (str(method or '') + ' ' + (low if low != '/' else '/index.html'))[:90]
    return str(method or '') + ' (scripts, styles, pictures)'


def begin():
    return (time.thread_time(), _children(), time.time())


def end(method, path, started, nbytes=0):
    if _STATE['off'] or not started:
        return
    try:
        cpu = max(0.0, time.thread_time() - started[0])
        child = max(0.0, _children() - started[1])
        wall = max(0.0, time.time() - started[2])
        key = (time.strftime('%Y-%m-%dT%H', time.gmtime()), label_for(method, path))
        with _LOCK:
            c, a, b, w, n = _STATS.get(key, (0, 0.0, 0.0, 0.0, 0))
            _STATS[key] = (c + 1, a + cpu, b + child, w + wall, n + int(nbytes or 0))
        if _STATE['thread'] is None:
            _STATE['thread'] = threading.Thread(target=_loop, name='bm-usage-meter', daemon=True)
            _STATE['thread'].start()
    except Exception:   # noqa: BLE001 — counting must never break a request
        pass


def _loop():
    while True:
        time.sleep(120)
        flush()


def flush():
    with _LOCK:
        items = list(_STATS.items())
        _STATS.clear()
    if not items:
        return
    try:
        import db_backend as db
        if not db.is_postgres():
            return
        host = 'cloud' if os.environ.get('BM_HOSTED') == '1' else 'pc'
        with db.connect(timeout=10) as c:
            c.execute(TABLE)
            for (hour, label), (n, cpu, child, wall, nbytes) in items:
                c.execute('INSERT INTO bm_cpu_stats(hour,label,host,calls,cpu_ms,child_ms,wall_ms,bytes) VALUES(?,?,?,?,?,?,?,?) '
                          'ON CONFLICT(hour,label,host) DO UPDATE SET calls=bm_cpu_stats.calls+excluded.calls, '
                          'cpu_ms=bm_cpu_stats.cpu_ms+excluded.cpu_ms, child_ms=bm_cpu_stats.child_ms+excluded.child_ms, '
                          'wall_ms=bm_cpu_stats.wall_ms+excluded.wall_ms, bytes=bm_cpu_stats.bytes+excluded.bytes',
                          (hour, label, host, n, int(cpu * 1000), int(child * 1000), int(wall * 1000), nbytes))
            c.execute('DELETE FROM bm_cpu_stats WHERE hour<?', (time.strftime('%Y-%m-%dT%H', time.gmtime(time.time() - 35 * 86400)),))
            c.commit()
    except Exception as exc:   # noqa: BLE001
        print('Usage meter not saved:', type(exc).__name__, str(exc)[:120], flush=True)


def snapshot():
    """What is counted in memory and not saved yet (for tests and the report)."""
    with _LOCK:
        return dict(_STATS)


# Vercel's Hobby plan includes per month: 4 h Active CPU, 360 GB-h Provisioned Memory, 1,000,000 invocations.
# Supabase Free includes 5 GB egress per month. The report compares a month at the measured pace with these.
LIMITS = {'cpuHours': 4.0, 'memoryGbHours': 360.0, 'invocations': 1_000_000, 'egressGb': 5.0, 'memoryGb': 2.0}


def report(rows, egress_rows, hours):
    """rows: (hour, label, host, calls, cpu_ms, child_ms, wall_ms, bytes) of bm_cpu_stats; egress_rows: (hour, label,
    bytes, calls, host) of bm_egress_stats — both for the last `hours`. Cloud rows only when there are any."""
    cloud = [r for r in rows if r[2] == 'cloud']
    use = cloud or list(rows)
    by = {}
    per_day = {}
    for hour, label, _host, n, cpu, child, wall, nbytes in use:
        t = by.setdefault(label, [0, 0, 0, 0, 0])
        t[0] += int(n); t[1] += int(cpu); t[2] += int(child); t[3] += int(wall); t[4] += int(nbytes)
        d = per_day.setdefault(str(hour)[:10], [0, 0, 0, 0])
        d[0] += int(n); d[1] += int(cpu) + int(child); d[2] += int(wall); d[3] += int(nbytes)
    calls = sum(v[0] for v in by.values())
    cpu_ms = sum(v[1] + v[2] for v in by.values())
    wall_ms = sum(v[3] for v in by.values())
    e_cloud = [r for r in egress_rows if (r[4] if len(r) > 4 else '') == 'cloud'] or list(egress_rows)
    egress = sum(int(r[2]) for r in e_cloud)
    # a month at the pace of the hours actually measured (the server counts start with 1C42, the database traffic
    # counts are older — each is projected from its own span; a fresh meter is not a quiet week)
    def _span(rs):
        first = min([str(r[0]) for r in rs] or [''])
        if not first:
            return float(hours)
        try:
            import calendar
            t0 = calendar.timegm(time.strptime(first[:13], '%Y-%m-%dT%H'))
            return max(1.0, min(float(hours), (time.time() - t0) / 3600.0))
        except ValueError:
            return float(hours)
    span = _span(use)
    month = 720.0 / max(1.0, span)
    month_e = 720.0 / max(1.0, _span(e_cloud))
    mem_gbh = wall_ms / 3_600_000.0 * LIMITS['memoryGb']
    est = {'cpuHours': cpu_ms / 3_600_000.0 * month, 'memoryGbHours': mem_gbh * month, 'invocations': calls * month,
           'egressGb': egress / 1_073_741_824.0 * month_e}
    pages = {}
    for r in e_cloud:
        k = str(r[1]).split(' | ')[0]
        pages[k] = pages.get(k, 0) + int(r[2])
    return {
        'hours': hours, 'measuredHours': round(span, 1), 'host': 'cloud' if cloud else ('pc' if rows else ''),
        'measured': {'calls': calls, 'cpuSeconds': round(cpu_ms / 1000.0, 1), 'wallSeconds': round(wall_ms / 1000.0, 1),
                     'egressMB': round(egress / 1_048_576.0, 2)},
        'monthAtThisPace': {k: round(v, 2) for k, v in est.items()},
        'limits': LIMITS,
        'share': {k: round(100.0 * est[k] / LIMITS[k], 1) for k in est},
        'byRoute': [{'what': k, 'calls': v[0], 'cpuS': round(v[1] / 1000.0, 2), 'ocrS': round(v[2] / 1000.0, 2),
                     'wallS': round(v[3] / 1000.0, 1), 'avgMs': round((v[1] + v[2]) / max(1, v[0]), 1), 'MB': round(v[4] / 1_048_576.0, 2)}
                    for k, v in sorted(by.items(), key=lambda kv: -(kv[1][1] + kv[1][2] + kv[1][3] / 20.0))[:40]],
        'perDay': [{'day': k, 'calls': v[0], 'cpuS': round(v[1] / 1000.0, 1), 'wallS': round(v[2] / 1000.0, 1), 'MB': round(v[3] / 1_048_576.0, 2)}
                   for k, v in sorted(per_day.items())],
        'egressByPage': [{'what': k, 'MB': round(v / 1_048_576.0, 3)} for k, v in sorted(pages.items(), key=lambda kv: -kv[1])[:25]],
    }
