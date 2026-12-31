"""1D63 (asked) · the project number on a supplier's quotation, wherever the supplier writes it: beside "Project", "Your ref", "PO No.", in the subject line, in a remark, in the
name of the file. A job finds its quotations by this number, so one that is on the paper must not be missed; and one that is not sure is left for the person to type.

    find(lines, subject='', names=())  ->  'PB0958', 'PB0958 & PB0959', 'PO26-0099' or ''

First what stands beside a word that says it is the number, then the subject, then the name of the file, then the one number the text has anywhere."""
import re

import project_no

_F = re.I
_P = r'(?:PB|MP|ST|PX|SB|BP|HD|PQ|PZ)'                                        # the letters our project numbers begin with
_N = r'[O0-9]\d{2,4}'
_NOT = r'(?![A-Z0-9])(?![.,]\d)(?!\s*(?:KGS?|MT|TONS?|CBM|M3|MM|CM|HP|PCS|UNITS?|HRS?|HOURS?)\b)'
_ONE = _P + r'[\s.\-]{0,3}' + _N + r'T?' + _NOT
_PO = r'P\.?\s?O\.?[\s\-]{0,2}\d{2}[\-/]\d{3,5}' + _NOT
_MORE = r'(?:\s*(?:&|\+|/|\band\b|\bdan\b)\s*(?:' + _P + r'[\s.\-]{0,3})?\d{3,5}T?' + _NOT + r'|\s*,\s*(?:&\s*|and\s+)?' + _P + r'[\s.\-]{0,3}\d{3,5}T?' + _NOT + r')*'
CODE = re.compile(r'(?<![A-Z0-9])(?:' + _ONE + _MORE + r'|' + _PO + r')', _F)
_FOUR = re.compile(r'(?<![A-Z0-9])' + _P + r'[\s.\-]{0,3}[O0-9]\d{3}T?' + _NOT, _F)      # in running text: all four figures
# "Project", "Project No. :", "Proj. Ref", "No. Projek", "Project code"
_KEY = r'(?:\s*(?:no|num|number|code|ref|reference|name|title|id))?'
PROJECT = re.compile(r'\b(?:project|projek|proj)\b\.?' + _KEY + r'\b\s*\.?\s*(?:/\s*p\.?o\.?\s*no\.?)?\s*[:#=\-]*\s*', _F)
BUYER = re.compile(r'\b(?:p\s?/?\.?\s?o\.?|purchase\s+order|order)\s*(?:no|num|number|ref)\b\.?\s*[:#=\-]*\s*|\b(?:p\s?/?\.?\s?o\.?|purchase\s+order)\s*:\s*', _F)
_ANY = re.compile(r'\W*((?!(?:QT|QTN|QUO|RM|USD|MYR|REV|TEL|FAX|SST|NO)\b)[A-Z]{1,5}[\s\-]{0,2}\d{3,6}[A-Z]?)(?![A-Z0-9]|[.,]\d)(?!\s*(?:KGS?|MT|TONS?|CBM|M3)\b)', _F)
_BUYNO = re.compile(r'\W*((?:P\.?\s?O\.?[\s\-]{0,2})?\d{2}[\-/]\d{3,5}|(?:[A-Z]{2,4}[\-]?)?\d{4,10}(?:-\d{1,4})?)(?![A-Z0-9]|[.,]\d)', _F)
# a line that has other numbers in it
_OTHER = re.compile(r'\b(?:account|acc(?:oun)?t?\s*no|a/c|bank|swift|tel|telephone|phone|fax|h/?p|mobile|vessel|voyage|voy|sst\s*(?:no|reg)|reg(?:istration|n)?\s*no|company\s*no|roc|plate|lorry\s*no|truck\s*no|driver|postcode|p\.?\s?o\.?\s*box|jalan|lot)\b', _F)


def _said(text):
    """the number as we write it: 'pb 0958' -> 'PB0958'; the letter O a scan reads for its 0 is a 0"""
    t = re.sub(r'(?i)(?<![A-Z0-9])(' + _P + r')([\s.\-]{0,3})O(?=\d{2,4})', r'\g<1>\g<2>0', re.sub(r'(?i)\s+(?:and|dan)\s+', ' & ', str(text or ''))).upper()
    t = re.sub(r'\s*/\s*(?=(?:' + _P + r')?[\s.\-]{0,3}\d{3,5})', ' & ', t) if not re.match(r'\s*P\.?\s?O', t) else t
    t = re.sub(r'(?<![A-Z0-9])(' + _P + r')[\s.\-]{1,3}(?=\d)', r'\g<1>', t)
    m = re.match(r'\s*P\.?\s?O\.?[\s\-]{0,2}(\d{2})[\-/](\d{3,5})\s*$', t)
    return ('PO%s-%s' % m.groups() if m else project_no.shown(t)).strip()[:60]


def _in(text, rx=CODE):
    return list(dict.fromkeys(_said(m.group(0)) for m in rx.finditer(str(text or ''))))


def _beside(line):
    """what stands beside "Project no." or "PO No." in one line of the paper"""
    for m in PROJECT.finditer(line):
        rest = line[m.end():m.end() + 160]
        got = _in(rest)
        if got:
            return got[0]
        a = _ANY.match(rest)
        if a:
            return _said(a.group(1))
    for m in BUYER.finditer(line):
        rest = line[m.end():m.end() + 80]
        got = _in(rest)
        if got:
            return got[0]
        a = _BUYNO.match(rest)
        if a and not re.match(r'\s*box', line[m.end() - 1:m.end() + 6], _F):
            return _said(a.group(1))
    return ''


def _one_of(found):
    """[numbers] -> the number when they are one project (or one says all of them), '' when they are different ones"""
    if not found:
        return ''
    best = max(found, key=lambda v: len(project_no.keys(v)))
    all_ = set(project_no.keys(best))
    return best if all(set(project_no.keys(v)) <= all_ for v in found) else ''


def find(lines, subject='', names=()):
    lines = [re.sub(r'\s*\|\s*|[ \t]+', ' ', str(x or '')).strip() for x in (lines.split('\n') if isinstance(lines, str) else lines or [])][:600]
    for x in lines:
        got = _beside(x)
        if got:
            return got
    for x in [subject, *names]:
        got = _in(str(x or '').replace('_', ' '))
        if got:
            return _one_of(got) or got[0]
    found = []
    for x in lines:
        if not _OTHER.search(x):
            found += _in(x) if _FOUR.search(x) or re.search(r'(?i)(?<![A-Z0-9])' + _PO, x) else []
    return _one_of(list(dict.fromkeys(found)))
