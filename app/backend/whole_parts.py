"""1D30 · a job that takes a whole quotation keeps one price for each kind of fee ("Port & handling RM 1,370.00"), each supplier's own fees of
that kind added up. The invoice, the work order and the price history speak of the fees themselves: here they are given back, from what the
job kept with the price (quote.parts; jobs made before 1D30: the words "THC 1,370.00 · Seal fee 50.00")."""
import re

_ONE = re.compile(r'^(?P<d>.*\S)\s+(?P<a>\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})$')


def _num(v):
    try:
        x = float(str(v).replace(',', '').strip())
        return x if x == x and abs(x) < 1e12 else None
    except (TypeError, ValueError):
        return None


def of(bid):
    """[{'description', 'amount', 'rate', 'qty', 'uom'}] in RM, or [] when the price is not such a sum — or was changed by hand since."""
    if not isinstance(bid, dict) or bid.get('notApplicable'):
        return []
    q = bid.get('quote')
    if not isinstance(q, dict) or q.get('src') not in ('qr', 'file') or str(q.get('per') or '').upper() != 'LOT' or q.get('lineId'):
        return []
    whole, qty = _num(bid.get('rate')), _num(bid.get('qty'))
    if whole is None or whole <= 0 or qty != 1 or str(bid.get('uom') or '').strip().upper() != 'LOT':
        return []
    out = []
    parts = q.get('parts')
    if isinstance(parts, list) and parts:
        for p in parts[:80]:
            if not isinstance(p, dict):
                return []
            d, a, r, n = ' '.join(str(p.get('d') or '').split())[:200], _num(p.get('a')), _num(p.get('r')), _num(p.get('q'))
            if not d or a is None or a < 0:
                return []
            if not (r and n and n > 0 and round(r * n + 1e-9, 2) == round(a, 2)):
                r, n = a, 1.0
            out.append({'description': d, 'amount': round(a, 2), 'rate': r, 'qty': n, 'uom': re.sub(r'[^A-Za-z/%0-9 ]', '', str(p.get('u') or ''))[:12].upper() if n != 1.0 or r == a else 'LOT'})
    else:
        for t in str(q.get('vehicle') or '').split(' · '):
            m = _ONE.match(t.strip())
            if not m:
                return []
            a = _num(m.group('a'))
            out.append({'description': m.group('d')[:200], 'amount': a, 'rate': a, 'qty': 1.0, 'uom': ''})
    return out if out and abs(sum(p['amount'] for p in out) - whole) <= .02 else []


def base(row_id):
    """The job's row a part belongs to ("<row>~2" -> "<row>")."""
    return str(row_id or '').split('~', 1)[0]
