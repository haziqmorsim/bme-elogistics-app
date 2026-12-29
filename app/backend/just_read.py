"""1D44 · the file at hand is opened by several steps of one reading (what the e-mail holds, what is sent to Claude, the system's own reading, the
checks): what the last two files gave is kept for a minute, in this server's memory, and given again.

  again(kind, blob, extra, make)   what make() gives; the same kind, bytes and extra within a minute: a copy of what it gave before."""
import hashlib
import pickle
import threading
import time

_KEPT, _LOCK, KEEP, FOR = {}, threading.Lock(), 4, 60.0


def again(kind, blob, extra, make):
    key = (kind, hashlib.sha256(blob).digest(), extra)
    now = time.monotonic()
    with _LOCK:
        for k in [k for k, v in _KEPT.items() if now - v[0] > FOR]:
            del _KEPT[k]
        hit = _KEPT.get(key)
    if hit:
        return pickle.loads(hit[1])
    out = make()                                                        # an error is not kept: it is raised again the next time
    import ocr_timeouts
    halt = getattr(ocr_timeouts.HALT, 'now', None)
    if halt is not None and halt.is_set():                                # stopped half way: not the whole of it
        return out
    try:
        packed = pickle.dumps(out, pickle.HIGHEST_PROTOCOL)
    except Exception:  # noqa: BLE001 — something that cannot be copied: made each time, as before
        return out
    if len(packed) <= 30_000_000:
        with _LOCK:
            _KEPT[key] = (time.monotonic(), packed)
            while len(_KEPT) > KEEP:
                del _KEPT[min(_KEPT, key=lambda k: _KEPT[k][0])]
    return out
