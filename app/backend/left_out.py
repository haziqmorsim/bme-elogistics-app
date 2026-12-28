"""BoilerMech 1D34 · a price in USD (SGD, EUR …) of a quotation that never came into the job: until 1D33 a quotation taken whole left such a price
out when nobody had typed the exchange rate, and the supplier read "every fee priced". Told when such a job is opened; nothing is changed.

    find(doc, get) -> [{'supplierId', 'supplier', 'recordId', 'ref', 'fees': [{'type', 'rate', 'uom', 'currency'}]}]
"""
import re

import quote_kinds


def _n(v):
    try:
        return float(str(v).replace(',', ''))
    except (TypeError, ValueError):
        return 0.0


_key = lambda v: re.sub(r'[^A-Z0-9]+', '', str(v or '').upper())   # noqa: E731


def _priced(b):
    return isinstance(b, dict) and not b.get('notApplicable') and _n(re.sub(r'^[A-Za-z$\s]+', '', str(b.get('rate') or ''))) > 0


def find(doc, get):
    out = []
    rows = [r for s in doc.get('sections') or [] for r in s.get('rows') or [] if isinstance(r, dict)]
    for sup in doc.get('suppliers') or []:
        bids = [(r, (r.get('bids') or {}).get(sup.get('id')) or {}) for r in rows]
        refs = []
        for _, b in bids:
            q = b.get('quote') if isinstance(b.get('quote'), dict) else {}
            if q.get('src') == 'qr' and q.get('id') and q['id'] not in refs:
                refs.append(q['id'])
        for rid in refs[:4]:
            rec = get(rid)
            lines = [l for l in (rec or {}).get('lines') or [] if isinstance(l, dict) and l.get('currency') not in (None, '', 'MYR') and _n(l.get('rate')) > 0
                     and not _n(l.get('fx')) and not l.get('cond') and not l.get('alt') and str(l.get('uom') or '') != '%']
            if not lines:
                continue
            here, kinds = set(), set()        # the fees that are in the job; the kinds of fee somebody priced by hand, or in the supplier's money
            for r, b in bids:
                if not _priced(b):
                    continue
                q = b.get('quote') if isinstance(b.get('quote'), dict) else {}
                here |= {_key(r.get('name')), _key(q.get('vehicle'))} | {_key(p.get('d')) for p in q.get('parts') or [] if isinstance(p, dict)}
                if not q.get('src') or str(b.get('rate') or '').strip()[:1].isalpha() or _n(b.get('fx')) > 1:
                    kinds.add(quote_kinds.kind({'type': r.get('name') or '', 'uom': b.get('uom')}))
            gone = [l for l in lines if _key(l.get('type')) not in here and quote_kinds.kind(l, rec) not in kinds]
            if gone:
                out.append({'supplierId': sup.get('id'), 'supplier': sup.get('name') or '', 'recordId': rid, 'ref': (rec or {}).get('recordNo') or (rec or {}).get('quoteRef') or '',
                            'fees': [{'type': str(l.get('type') or '')[:120], 'rate': l.get('rate'), 'uom': l.get('uom') or '', 'currency': l.get('currency')} for l in gone[:12]]})
    return out
