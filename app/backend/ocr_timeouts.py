"""V1C22: Tesseract time limits that fit the computer the system runs on.

The readers give Tesseract short limits (6–25 s per call). On an office laptop reading four pages at once a
300 dpi page can need two or three times that; the call then fails and the reader quietly falls back to a weaker
reading. Every limit is multiplied by BM_OCR_TIMEOUT_FACTOR (3 by default). The whole page still has its own
budget (BM_OCR_PAGE_SECONDS in v46_batch_ocr), so nothing can hang.
"""
import functools
import os
import threading

import pdf_turn

_DONE = []
HALT = threading.local()       # 1D11: HALT.now — this thread's reading is not needed any more (what it was for is settled)


class NotNeeded(RuntimeError):
    """Raised instead of another Tesseract pass once the thread was told to stop."""


# 1C50: Tesseract's second look at a weak line as white-on-black text costs 10–25 % of a read; BM_OCR_NO_INVERT=1 skips
# it. Off by default: on the 43-page test bundle it lost two amounts (98.2 % → 97.2 %) for 5 % less time.
_NO_INVERT = os.environ.get('BM_OCR_NO_INVERT') == '1'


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
            # 1D04: the picture goes to Tesseract as it is, not packed as a PNG first (a sixth of a second a page saved, the same pixels)
            if args and getattr(args[0], 'format', 0) is None and getattr(args[0], 'mode', '') in ('L', 'RGB'):
                pic = args[0].copy()
                pic.format = 'PPM'
                args = (pic,) + tuple(args[1:])
            halt = getattr(HALT, 'now', None)
            if halt is not None and halt.is_set():
                raise NotNeeded('this reading is not needed any more')
            t = kwargs.get('timeout')
            if isinstance(t, (int, float)) and t > 0:
                kwargs['timeout'] = t * k
            if _NO_INVERT and _fn.__name__ != 'image_to_osd':
                cfg = kwargs.get('config', args[1] if len(args) > 1 and isinstance(args[1], str) else '') or ''
                if 'tessedit_do_invert' not in cfg:
                    cfg = (cfg + ' -c tessedit_do_invert=0').strip()
                    if len(args) > 1 and isinstance(args[1], str):
                        args = (args[0], cfg) + tuple(args[2:])
                    else:
                        kwargs['config'] = cfg
            with pdf_turn.away():      # Tesseract is a program of its own: others may read their PDF meanwhile
                return _fn(*args, **kwargs)
        scaled._bm_scaled = True
        setattr(pytesseract, name, scaled)
    _DONE.append(k)
    return True
