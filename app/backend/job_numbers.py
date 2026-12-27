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
import datetime
import re

SHOWN, KEPT = 'J-', 'Q-'

# 1C85 · a new job is numbered by the month it is made: J<YYMM>-<nn> — J2612-01, J2612-02 … the first job of the next
# month J2701-01. It is kept as Q-<YYMM><nn> (Q-261201), digits only, so a copy of the app of an earlier version still
# reads it as a job number (and shows J-261201) and never renumbers it. After 99 jobs in a month the number runs on with
# three digits (J2612-100). (A number by the day, J261217-01 / Q-26121701, from the first copy of 1C85, is still read.)
MY_TZ = datetime.timezone(datetime.timedelta(hours=8))   # the day is Malaysia's, also on a server that runs in UTC


def today():
    return datetime.datetime.now(MY_TZ).date()


def my_day(stamp):
    """1D21: a kept time (UTC) as its day in Malaysia — what is done before 8 am there is still yesterday in UTC.
    2026-12-31T23:20:00+00:00 → 2027-01-01; a plain date stays as it is."""
    s = str(stamp or '').strip()
    if len(s) > 10 and s[10] in 'T ':
        try:
            t = datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
            return (t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)).astimezone(MY_TZ).date().isoformat()
        except ValueError:
            pass
    return s[:10]


def day_text(stamp):
    """… written the way the pages write it: 01/01/2027"""
    d = my_day(stamp)
    return '/'.join(reversed(d.split('-'))) if len(d) == 10 else d


def _dated(digits):
    """'261201' → ('2612', '01') when it is a month and a count ('26121701' → ('261217', '01'): a day and a count);
    None for an ordinary number (12, 1234 …)."""
    d = str(digits or '')
    if len(d) not in (6, 7, 8, 9) or not d.isdigit():
        return None
    n = 4 if len(d) <= 7 else 6
    yy, mm, seq = int(d[:2]), int(d[2:4]), d[n:]
    try:
        datetime.date(2000 + yy, mm, int(d[4:6]) if n == 6 else 1)
    except ValueError:
        return None
    if yy < 20 or int(seq) < 1 or (len(seq) == 3 and int(seq) < 100):
        return None
    return d[:n], seq


def monthly(digits):
    """the number is one by the month (J2612-01)"""
    x = _dated(digits)
    return bool(x and len(x[0]) == 4)


def shown_of(digits):
    x = _dated(digits)
    return 'J%s-%s' % x if x else SHOWN + str(digits)


def next_stored(used, day=None):
    """The next number of the month, kept as Q-<digits>: the smallest count not used that month (a deleted job's number
    is given again, as before). used: the numbers already kept, as integers. day: any day of the month."""
    base = int((day or today()).strftime('%y%m'))
    for seq in range(1, 100):
        if base * 100 + seq not in used:
            return '%s%d' % (KEPT, base * 100 + seq)
    for seq in range(100, 1000):
        if base * 1000 + seq not in used:
            return '%s%d' % (KEPT, base * 1000 + seq)
    raise ValueError('More than 999 jobs in one month')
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
    return shown_of(m.group(1)) if m else n


_DATED_RX = re.compile(r'\s*J?\s*-?\s*(\d{4}|\d{6})\s*-\s*(\d{2,3})\s*', re.I)   # Q2612-01 is a quote record, not a job


def stored(n):
    d = _DATED_RX.fullmatch(str(n or ''))
    if d and _dated(d.group(1) + d.group(2)):          # 1C85: J2612-01 → Q-261201 (J261217-01 → Q-26121701)
        return KEPT + d.group(1) + d.group(2)
    m = _ANY_RX.fullmatch(str(n or ''))
    if not m:
        d = str(n or '').strip()
        return KEPT + d if d.isdigit() else ''
    return KEPT + m.group(1)


def same(a, b):
    x, y = stored(a), stored(b)
    return bool(x) and x == y


def text(s):
    return _IN_TEXT.sub(lambda m: shown_of(m.group(1)), s) if isinstance(s, str) and 'Q-' in s else s


def _label(v):
    if not isinstance(v, str) or 'Q-' not in v:
        return v
    m = _LABEL_RX.match(v)
    if m:
        return 'Job ' + shown_of(m.group(1)) + v[m.end():]
    m = _KEPT_RX.match(v)
    if m and (m.end() == len(v) or v[m.end()] == ' '):
        return shown_of(m.group(1)) + v[m.end():]
    return v


def tree(obj, parent=''):
    """A copy of obj (dicts and lists) with the job numbers shown as J- — the rest is returned as it is."""
    if isinstance(obj, dict):
        jobby = parent in _JOB_PARENTS or obj.get('kind') == 'quotation' or obj.get('source') == 'quotation'
        out = {}
        for k, v in obj.items():
            if k == 'formerNumbers' and isinstance(v, list):   # 1C85: the numbers a job had before (J-12)
                out[k] = [display(x) for x in v]
            elif isinstance(v, (dict, list)):
                out[k] = tree(v, k)
            elif k in _KEYS or (jobby and k in ('number', 'ref')):
                out[k] = display(v)
            elif k == 'project' and isinstance(v, str) and _KEPT_RX.fullmatch(v):
                out[k] = display(v)          # an invoice checked against a job carries the job's number as its project
            elif k == 'label' or k in ('headNote', 'notes', 'jobNote') and obj.get('source') and isinstance(obj.get('source'), dict) \
                    and obj['source'].get('kind') == 'quotation':
                out[k] = _label(v) if k == 'label' else _wo_note(v)
            else:
                out[k] = v
        return out
    if isinstance(obj, list):
        return [tree(v, parent) for v in obj]
    return obj


def kept(obj):
    """1D21 · The way back, for what a page returns as a whole (the fee ledger): J2612-03 → Q-261203 under the same keys. It was
    written into the records as it is shown, and every fee with a job counted as changed by whoever saved something."""
    if isinstance(obj, dict):
        return {k: kept(v) if isinstance(v, (dict, list)) else
                (stored(v) or v) if (k in _KEYS or k == 'project') and isinstance(v, str) and _SHOWN_RX.fullmatch(v) else v for k, v in obj.items()}
    if isinstance(obj, list):
        return [kept(v) for v in obj]
    return obj


_SHOWN_RX = re.compile(r'J-\d{1,15}|J\d{4}(?:\d\d)?-\d{2,3}')


# the two sentences a work order gets from its job ("… as quoted in Q-73", "Based on job Q-73 …")
_WO_NOTE = re.compile(r'(as quoted in |Based on job |\(as quoted in )Q-(\d{1,15})\b')


def _wo_note(v):
    return _WO_NOTE.sub(lambda m: m.group(1) + shown_of(m.group(2)), v) if isinstance(v, str) and 'Q-' in v else v
