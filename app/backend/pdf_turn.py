"""1D10 · The PDF library reads one document at a time in this server (1C36), so requests that read PDFs take turns.

Most of such a request is waiting — for Claude, or for the page workers, which are programs of their own. While it waits it now lets
the next request have its turn (away()), so one long scan no longer holds up everybody else's.

  Turn()     the lock: with TURN: …  (or acquire / release, as a threading.Lock)
  away()     with pdf_turn.away(): wait for something that does not touch a PDF. Nothing happens when this thread has no turn."""
import contextlib
import threading


class Turn:
    def __init__(self):
        self._lock = threading.Lock()
        self._owner = None

    def acquire(self, blocking=True, timeout=-1):
        got = self._lock.acquire(blocking, timeout)
        if got:
            self._owner = threading.get_ident()
        return got

    def release(self):
        self._owner = None
        self._lock.release()

    def mine(self):
        return self._owner == threading.get_ident()

    def locked(self):
        return self._lock.locked()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *a):
        self.release()


TURN = Turn()


@contextlib.contextmanager
def away():
    if not TURN.mine():
        yield
        return
    TURN.release()
    try:
        yield
    finally:
        TURN.acquire()
