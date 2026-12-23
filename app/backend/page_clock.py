"""1D04: how long the page now being read has taken. A page is read in about ten seconds: what more looks would add after that is not
waited for (BM_PAGE_TARGET_SECONDS, 9 by default — the last steps of a reading take the rest). Each reading thread has its own clock."""
import os
import threading
import time

_OWN = threading.local()


def target():
    try:
        return max(3.0, float(os.environ.get('BM_PAGE_TARGET_SECONDS') or 9))
    except ValueError:
        return 9.0


def start():
    _OWN.at = time.monotonic()


def stop():
    _OWN.at = None


def spent():
    at = getattr(_OWN, 'at', None)
    return time.monotonic() - at if at else 0.0


def over(more=0.0):
    """True when the page would take longer than its time with `more` seconds added. Never when no clock runs."""
    return bool(getattr(_OWN, 'at', None)) and spent() + more > target()
