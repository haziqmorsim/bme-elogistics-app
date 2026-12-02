"""V1C·13 — where a running invoice / quotation scan is, so the page that uploaded it can show "page 3 of 8".

The request that scans calls follow(job) on its own thread; the scanner calls tell(...) as it goes; the page asks
GET /api/scan/progress?job=... every second. Nothing is stored beyond the last 200 jobs; nothing about the document."""
import threading

PROGRESS = {}
_job = threading.local()


def follow(job):
    _job.id = str(job)[:40] if job else None
    if job and len(PROGRESS) > 200:
        PROGRESS.clear()


def tell(stage, page=0, pages=0):
    job = getattr(_job, 'id', None)
    if job:
        PROGRESS[job] = {'stage': str(stage)[:40], 'page': int(page or 0), 'pages': int(pages or 0)}


def current():
    """The job of this request thread — hand it to worker threads, which call tell_job(job, ...)."""
    return getattr(_job, 'id', None)


def tell_job(job, stage, page=0, pages=0):
    if job:
        PROGRESS[str(job)[:40]] = {'stage': str(stage)[:40], 'page': int(page or 0), 'pages': int(pages or 0)}


def get(job):
    return dict(PROGRESS.get(str(job or '')[:40]) or {})
