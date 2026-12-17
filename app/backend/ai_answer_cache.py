"""1C85 (5) · AI answers kept on this computer / server, so the same question costs no credit twice.

The same supplier quotation scanned again (a second try, Replace, Ask AI with the same file) and the same packing list
checked again give the answer already paid for, at once. The key is the file / the request itself together with the
model and the instructions sent — a new prompt or another model asks again. Only answers that checked out are kept
(a quotation reading that adds up to the supplier's own total, a packing check that answered), so a reading that did
not add up is always asked again. Nothing about a person is kept here: only the AI's answer to a document.

Kept in the computer's temporary folder (BM_AI_ANSWER_CACHE: another folder, or off). Invoice pages have their own
store (ai_page_reader).
"""
import hashlib
import json
import os
import tempfile
import time

KEEP_DAYS = {'quote': 60, 'quote_lines': 60, 'pack_load': 2, 'pack_combine': 2}
MAX_FILES = 400


def _dir(kind):
    d = str(os.environ.get('BM_AI_ANSWER_CACHE') or '').strip()
    if d.lower() in ('0', 'off', 'no', 'none'):
        return ''
    return os.path.join(d or os.path.join(tempfile.gettempdir(), 'bm_ai_answer_cache'), kind)


def key(*parts):
    """A key for the request: every part (bytes or text) that changes the answer."""
    h = hashlib.sha256()
    for p in parts:
        b = p if isinstance(p, (bytes, bytearray)) else str(p).encode('utf-8', 'replace')
        h.update(hashlib.sha256(b).digest())
    return h.hexdigest()[:48]


def get(kind, k):
    d = _dir(kind)
    if not d or not k:
        return None
    p = os.path.join(d, k + '.json')
    try:
        if time.time() - os.path.getmtime(p) > KEEP_DAYS.get(kind, 7) * 86400:
            return None
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def put(kind, k, value):
    d = _dir(kind)
    if not d or not k:
        return
    try:
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, k + '.json')
        tmp = p + '.tmp%d' % os.getpid()
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(value, f, ensure_ascii=False)
        os.replace(tmp, p)
        names = [n for n in os.listdir(d) if n.endswith('.json')]
        if len(names) > MAX_FILES:      # the oldest answers go
            for n in sorted(names, key=lambda n: os.path.getmtime(os.path.join(d, n)))[:len(names) - MAX_FILES + 50]:
                try:
                    os.remove(os.path.join(d, n))
                except OSError:
                    pass
    except (OSError, TypeError, ValueError):
        pass
