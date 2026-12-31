"""1D44 · is this quotation in Quote Data already? The same rules as web/quote_same.js, asked once more when it is saved: two people can scan the
same e-mail in the same minute, and a page that has been open for an hour does not know what came in since."""
import re

_COMPANY = re.compile(r'\b(?:SDN|BHD|BERHAD|SENDIRIAN|ENTERPRISE|TRADING|PLT|PTE|LTD|LIMITED|M)\b')

_PLAIN = set('PORT KOTA KUALA THE DOOR EAST WEST NORTH SOUTH NEW'.split())
_WIDE = set('SARAWAK SABAH SELANGOR JOHOR PERAK KEDAH PAHANG TERENGGANU KELANTAN PERLIS MELAKA MALACCA NEGERI SEMBILAN MALAYSIA INDON'
            'ESIA THAILAND VIETNAM CHINA INDIA JAPAN KOREA TAIWAN PHILIPPINES AUSTRALIA GERMANY BANGLADESH PAKISTAN'.split())


def _norm(v):
    return re.sub(r'[^A-Z0-9]', '', str(v or '').upper())


def _sup(v):
    return _norm(_COMPANY.sub('', str(v or '').upper()))


def alike(a, b):
    a, b = _sup(a), _sup(b)
    return bool(a and b) and (a == b or min(len(a), len(b)) >= 4 and (a in b or b in a))


def _priced(x, hidden=True):
    out = []
    for l in list(x.get('lines') or []) + (list(x.get('hiddenLines') or []) if hidden else []):
        try:
            r = float(l.get('rate') or 0)
        except (AttributeError, TypeError, ValueError):
            continue
        if r > 0:
            out.append((str(l.get('currency') or 'MYR').upper(), '%.2f' % r, l.get('uom')))
    return out


def _words(v):
    w = [w for w in re.split(r'[^A-Z0-9]+', str(v or '').upper()) if len(w) > 2 and w not in _PLAIN]
    return [x for x in w if x not in _WIDE] or w


def _hits(w, words):
    return any(v.startswith(w) or w.startswith(v) for v in words)


def _away(a, b):
    a, b = _words(a), _words(b)
    return bool(a and b) and not any(_hits(w, b) for w in a)


def _near(a, b):
    if _norm(a) == _norm(b):
        return True
    a, b = _words(a), _words(b)
    return bool(a and b) and (all(_hits(w, b) for w in a) or all(_hits(w, a) for w in b))


def _shas(x):
    return {s for s in [str((x.get('source') or {}).get('sha') or '')] + [str(f.get('sha') or '') for f in x.get('files') or []] if len(s) >= 16}


def _money(x):
    q, out = x.get('quotedTotal') or {}, list(x.get('_money') or [])
    for v in (q.get('total'), q.get('before')):
        try:
            out.append(float(v or 0))
        except (TypeError, ValueError):
            pass
    return [v for v in out if v >= 50]


def _paid(a, b):
    m = _money(b)
    return any(abs(v - w) < .051 for v in _money(a) for w in m)


def of(a, b):
    ra, rb = (a or {}).get('copyOf') or (a or {}).get('id'), (b or {}).get('copyOf') or (b or {}).get('id')
    if ra and ra == rb:                                                     # 1D65: the copy of a quotation for another project is not "saved twice"
        return ''
    if not a or not b or a.get('id') and a.get('id') == b.get('id') or b.get('id') in (a.get('apart') or []) or a.get('id') and a.get('id') in (b.get('apart') or []):
        return ''
    file = bool(_shas(a) & _shas(b))
    if not file and not alike(a.get('supplier'), b.get('supplier')):
        return ''
    ra, rb = [r[:2] for r in _priced(a)], [r[:2] for r in _priced(b)]
    left, n = list(ra), 0
    for r in rb:
        if r in left:
            left.remove(r)
            n += 1
    less, more = min(len(ra), len(rb)), max(len(ra), len(rb))
    top = lambda x: max([0.0] + [float(r) for _c, r, u in _priced(x, False) if u != '%'])      # noqa: E731
    every = more > 0 and n == more
    like = less > 0 and n >= .8 * less and n >= .5 * more and abs(top(a) - top(b)) < .005
    qa, qb = _norm(a.get('quoteRef')), _norm(b.get('quoteRef'))
    one, other = len(qa) >= 3 and qa == qb, len(qa) >= 3 and len(qb) >= 3 and qa != qb
    da, db = a.get('quoteDate') or '', b.get('quoteDate') or ''
    day, days = bool(da) and da == db, bool(da and db) and da != db
    till = bool(a.get('validUntil')) and a.get('validUntil') == b.get('validUntil')
    here = _near(a.get('origin'), b.get('origin')) and _near(a.get('destination'), b.get('destination'))
    far = _away(a.get('origin'), b.get('origin')) or _away(a.get('destination'), b.get('destination'))
    if file and (not less or n >= .5 * less and not far and not other):
        return 'file'
    if one:
        return ('again' if days else 'same') if like else 'number'
    if not like and not days and not other and (day or till) and _paid(a, b):
        return 'like' if far else 'same'
    if not like or more < 3 and not here:
        return ''
    if days:
        return 'again' if every and here and not other else ''
    if other:
        return 'like' if every and day and here else ''
    if far:
        return 'like' if every and day else ''
    return 'same' if day or till or every else ''


def among(x, rows):
    """The quotations kept that are this one: only what is sure ('file', 'same')."""
    import quote_changes

    def with_money(r):
        try:
            e = quote_changes.estimate(r)
            return {**r, '_money': [e['total'], e['fees']]}
        except Exception:                                # a record of long ago without what is needed
            return r
    out, x = [], with_money(x)
    for y in rows:
        if y.get('state') == 'Withdrawn' or y.get('withdrawn'):
            continue
        k = of(x, y) or (alike(x.get('supplier'), y.get('supplier')) and of(x, with_money(y)))
        if k in ('file', 'same'):
            out.append({'id': y.get('id'), 'recordNo': y.get('recordNo'), 'k': k, 'by': y.get('createdBy') or '', 'at': y.get('createdAt') or ''})
    return out[:5]
