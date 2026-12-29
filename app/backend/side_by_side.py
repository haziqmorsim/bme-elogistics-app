"""1D44 · small readings of one page done side by side. A scanned page is read by Tesseract some thirty times (three whole readings, then each
place that is not sure once more on its own), one after another, while the computer's other processors stood idle.

  run([job, …])     each job (a function without arguments) once; [(True, what it gave) or (False, the error)], in the order given
  busy(n)           with busy(n): n processors are taken by something else (pages read next to each other)

There are as many helpers as there are processors to spare, over the whole server: on a computer with one everything goes one after another,
as before. What a reading gives does not depend on it. BM_SIDE=0 turns it off (a page worker beside others)."""
import contextlib
import os
import threading


def _spare():
    if os.environ.get('BM_SIDE') == '0':
        return 0
    try:
        n = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        n = os.cpu_count() or 1
    return max(0, min(6, n) - 1)


_FREE = threading.Semaphore(_spare())


def free():
    """Is there a processor to spare now?"""
    return _FREE._value > 0


@contextlib.contextmanager
def busy(n):
    got = 0
    for _ in range(max(0, int(n))):
        got += bool(_FREE.acquire(blocking=False))
    try:
        yield
    finally:
        for _ in range(got):
            _FREE.release()


def run(jobs):
    jobs = list(jobs)
    out, at, lock = [None] * len(jobs), iter(range(len(jobs))), threading.Lock()

    def work():
        while True:
            with lock:
                k = next(at, None)
            if k is None:
                return
            try:
                out[k] = (True, jobs[k]())
            except Exception as exc:  # noqa: BLE001 — told to the one who asked
                out[k] = (False, exc)
    helpers = []
    if len(jobs) > 1:
        import ocr_timeouts
        import page_clock
        halt, clock = getattr(ocr_timeouts.HALT, 'now', None), getattr(page_clock._OWN, 'at', None)

        def helper():
            ocr_timeouts.HALT.now, page_clock._OWN.at = halt, clock      # what this thread knows, its helper knows
            try:
                work()
            finally:
                _FREE.release()
        while len(helpers) < len(jobs) - 1 and _FREE.acquire(blocking=False):
            t = threading.Thread(target=helper, daemon=True, name='bm-side')
            try:
                t.start()
            except RuntimeError:                                             # no more threads to be had
                _FREE.release()
                break
            helpers.append(t)
    work()
    for t in helpers:
        t.join()
    return out
