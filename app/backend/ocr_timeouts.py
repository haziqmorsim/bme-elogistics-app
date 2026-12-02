"""V1C22: Tesseract time limits that fit the computer the system runs on.

The readers give Tesseract short limits (6–25 s per call). On an office laptop reading four pages at once a
300 dpi page can need two or three times that; the call then fails and the reader quietly falls back to a weaker
reading. Every limit is multiplied by BM_OCR_TIMEOUT_FACTOR (3 by default). The whole page still has its own
budget (BM_OCR_PAGE_SECONDS in v46_batch_ocr), so nothing can hang.
"""
import functools
import os

_DONE = []


def factor():
    try:
        return max(1.0, min(10.0, float(os.environ.get('BM_OCR_TIMEOUT_FACTOR') or 3)))
    except ValueError:
        return 3.0


def install():
    """Wrap pytesseract once; safe to call many times."""
    if _DONE:
        return False
    try:
        import pytesseract
    except ImportError:
        return False
    k = factor()
    for name in ('image_to_string', 'image_to_data', 'image_to_boxes', 'image_to_osd'):
        fn = getattr(pytesseract, name, None)
        if fn is None or getattr(fn, '_bm_scaled', False):
            continue

        @functools.wraps(fn)
        def scaled(*args, _fn=fn, **kwargs):
            t = kwargs.get('timeout')
            if isinstance(t, (int, float)) and t > 0:
                kwargs['timeout'] = t * k
            return _fn(*args, **kwargs)
        scaled._bm_scaled = True
        setattr(pytesseract, name, scaled)
    _DONE.append(k)
    return True
