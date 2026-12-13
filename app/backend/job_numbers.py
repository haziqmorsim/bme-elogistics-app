"""1C75 · Job numbers are shown as J-<n> (they were Q-<n> when the module was called Quotation).

The database keeps the number as it always did (Q-<n>), so a copy of the app of an earlier version working on the same
database (the web copy and a PC, say) never sees a number it does not know — an earlier version gives a new number to
any job whose number is not Q-<n>. What changes is what people see and type:

  · display(n)   Q-12 → J-12 (anything else unchanged)
  · stored(n)    J-12 / j 12 / Q12 / 12 → Q-12 — for an input or a comparison ('' when it is not a job number)
  · same(a, b)   both are the same job number
  · text(s)      the job numbers in a sentence the app wrote itself (an e-mail line, a label) → J-
  · tree(obj)    an answer of the server (JSON) with every job number in it shown as J- — by its key only
                 (quotationNumber, the number of a job / a quotation / a work order's source …), never a supplier's
                 reference that happens to look like Q-123
"""
import re

SHOWN, KEPT = 'J-', 'Q-'
_KEPT_RX = re.compile(r'Q-(\d{1,15})')
_ANY_RX = re.compile(r'\s*[JQ]\s*-?\s*(\d{1,15})\s*', re.I)
_IN_TEXT = re.compile(r'(?<![\w/-])Q-(\d{1,15})(?![\w-])')
# keys that always hold a job number
_KEYS = frozenset(('quotationNumber', 'quotationNumberReleased', 'jobNumber', 'jobNo'))
# a dict under one of these keys, or with kind 'quotation', holds the job's number in 'number'
_JOB_PARENTS = frozenset(('job', 'quotation', 'source', 'revisions', 'basedOn', 'jobs_of', 'quote'))
# labels the server makes from a job number ("Quotation Q-12 · selected", "Q-12 PB1409 …")
_LABEL_RX = re.compile(r'^(?:Quotation|Job)\s+Q-(\d{1,15})\b')


def display(n):
    s = n if isinstance(n, str) else ('' if n is None else str(n))
    m = _KEPT_RX.fullmatch(s.strip())
    return SHOWN + m.group(1) if m else n


def stored(n):
    m = _ANY_RX.fullmatch(str(n or ''))
    if not m:
        d = str(n or '').strip()
        return KEPT + d if d.isdigit() else ''
    return KEPT + m.group(1)


def same(a, b):
    x, y = stored(a), stored(b)
    return bool(x) and x == y


def text(s):
    return _IN_TEXT.sub(lambda m: SHOWN + m.group(1), s) if isinstance(s, str) and 'Q-' in s else s


def _label(v):
    if not isinstance(v, str) or 'Q-' not in v:
        return v
    m = _LABEL_RX.match(v)
    if m:
        return 'Job ' + SHOWN + m.group(1) + v[m.end():]
    m = _KEPT_RX.match(v)
    if m and (m.end() == len(v) or v[m.end()] == ' '):
        return SHOWN + m.group(1) + v[m.end():]
    return v


def tree(obj, parent=''):
    """A copy of obj (dicts and lists) with the job numbers shown as J- — the rest is returned as it is."""
    if isinstance(obj, dict):
        jobby = parent in _JOB_PARENTS or obj.get('kind') == 'quotation' or obj.get('source') == 'quotation'
        out = {}
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                out[k] = tree(v, k)
            elif k in _KEYS or (jobby and k in ('number', 'ref')):
                out[k] = display(v)
            elif k == 'project' and isinstance(v, str) and _KEPT_RX.fullmatch(v):
                out[k] = display(v)          # an invoice checked against a job carries the job's number as its project
            elif k == 'label' or (k == 'headNote' or k == 'notes') and obj.get('source') and isinstance(obj.get('source'), dict) \
                    and obj['source'].get('kind') == 'quotation':
                out[k] = _label(v) if k == 'label' else _wo_note(v)
            else:
                out[k] = v
        return out
    if isinstance(obj, list):
        return [tree(v, parent) for v in obj]
    return obj


# the two sentences a work order gets from its job ("… as quoted in Q-73", "Based on job Q-73 …")
_WO_NOTE = re.compile(r'(as quoted in |Based on job |\(as quoted in )Q-(\d{1,15})\b')


def _wo_note(v):
    return _WO_NOTE.sub(lambda m: m.group(1) + SHOWN + m.group(2), v) if isinstance(v, str) and 'Q-' in v else v
